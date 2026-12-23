/-
  HKRules.Rules.Cap619.CompetitionSmeGates
  Clean-room formalization of the Competition Ordinance (Cap. 619) turnover exclusions and penalty
  ceiling, mirroring `eval_cap619_competition` in `hk_rules_mcp/rules/cap619_competition_sme_gates.py`:
  - Schedule 1 s.5: agreements of lesser significance (combined turnover of at most HK$200M), not
    available for serious anti-competitive conduct (s.2(1))
  - Schedule 1 s.6: conduct of lesser significance (turnover of at most HK$40M)
  - s.93(3)-(4): penalty ceiling of 10% of Hong Kong turnover for each year of the contravention, or for
    the 3 years with the highest turnover if there are more than 3

  Every exported theorem is stated about `evalCompetition`, the function the `hk-rules cap619-competition`
  CLI calls.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap619.CompetitionSmeGates

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

/-- Commencement of the conduct rules. -/
def commencementDate : YMD := { year := 2015, month := 12, day := 14 }

/-- Schedule 1 s.5(1) ceiling on combined turnover, HK$200,000,000 in cents. -/
def fcrCeilingCents : Nat := 20000000000

/-- Schedule 1 s.6(1) ceiling on turnover, HK$40,000,000 in cents. -/
def scrCeilingCents : Nat := 4000000000

/-- s.93(3)(b): the number of years that count towards the ceiling. -/
def maxPenaltyYears : Nat := 3

/-! ## Inputs -/

inductive ConductRule where
  | first
  | second
  | both
  deriving Repr, DecidableEq

def ConductRule.toSlug : ConductRule → String
  | .first => "first_conduct_rule"
  | .second => "second_conduct_rule"
  | .both => "both"

/-- s.2(1) categories of serious anti-competitive conduct, or `none`. -/
inductive SeriousConduct where
  | none
  | priceFixing
  | marketSharing
  | outputRestriction
  | bidRigging
  deriving Repr, DecidableEq

def SeriousConduct.toSlug : SeriousConduct → String
  | .none => "none"
  | .priceFixing => "price_fixing"
  | .marketSharing => "market_sharing"
  | .outputRestriction => "output_restriction"
  | .bidRigging => "bid_rigging"

structure CompetitionInput where
  conductDate : YMD
  conductRule : ConductRule
  seriousConduct : SeriousConduct
  /-- Worldwide turnover of the undertaking being assessed. -/
  subjectTurnoverCents : Nat
  /-- Worldwide turnover of each other party to the agreement. -/
  otherTurnoversCents : List Nat
  /-- Hong Kong turnover for each financial year of the contravention. -/
  hkTurnoversCents : List Nat
  deriving Repr, DecidableEq

/-! ## Evaluator -/

/-- 10% of one year's turnover, rounded down to a cent. -/
def tenPercent (turnoverCents : Nat) : Nat := turnoverCents * 10 / 100

def insertDesc (x : Nat) : List Nat → List Nat
  | [] => [x]
  | y :: ys => if y ≤ x then x :: y :: ys else y :: insertDesc x ys

/-- Highest turnover first. -/
def sortDesc : List Nat → List Nat
  | [] => []
  | x :: xs => insertDesc x (sortDesc xs)

/-- s.93(3): every year if there are at most 3 (in the order given), otherwise the 3 highest. -/
def selectedYears (turnovers : List Nat) : List Nat :=
  if turnovers.length ≤ maxPenaltyYears then turnovers else (sortDesc turnovers).take maxPenaltyYears

structure CompetitionResult where
  inForce : Bool
  combinedTurnoverCents : Nat
  fcrWithinCeiling : Bool
  fcrExcluded : Bool
  scrWithinCeiling : Bool
  scrExcluded : Bool
  selectedYears : List Nat
  penaltyPerYearCents : List Nat
  rawCeilingCents : Nat
  maxPenaltyCents : Nat
  deriving Repr, DecidableEq

/-- Whether the exclusions leave nothing to penalize under the rule or rules being assessed. -/
def fullyExcluded (rule : ConductRule) (fcrExcluded scrExcluded : Bool) : Bool :=
  match rule with
  | .first => fcrExcluded
  | .second => scrExcluded
  | .both => fcrExcluded && scrExcluded

def evalCompetition (inp : CompetitionInput) : CompetitionResult :=
  let inForce := decide (commencementDate.toKey ≤ inp.conductDate.toKey)
  let combined := inp.subjectTurnoverCents + inp.otherTurnoversCents.sum
  let fcrWithin := decide (combined ≤ fcrCeilingCents)
  let fcrExcluded := inForce && fcrWithin && decide (inp.seriousConduct = .none)
  let scrWithin := decide (inp.subjectTurnoverCents ≤ scrCeilingCents)
  let scrExcluded := inForce && scrWithin
  let years := selectedYears inp.hkTurnoversCents
  let perYear := years.map tenPercent
  let raw := perYear.sum
  {
    inForce := inForce
    combinedTurnoverCents := combined
    fcrWithinCeiling := fcrWithin
    fcrExcluded := fcrExcluded
    scrWithinCeiling := scrWithin
    scrExcluded := scrExcluded
    selectedYears := years
    penaltyPerYearCents := perYear
    rawCeilingCents := raw
    maxPenaltyCents :=
      if inForce && !(fullyExcluded inp.conductRule fcrExcluded scrExcluded) then raw else 0
  }

/-! ## Sorting and top-3 lemmas -/

private theorem tenPercent_mono {a b : Nat} (h : a ≤ b) : tenPercent a ≤ tenPercent b := by
  unfold tenPercent
  omega

private theorem insertDesc_perm (x : Nat) (l : List Nat) : (insertDesc x l).Perm (x :: l) := by
  induction l with
  | nil => exact List.Perm.refl _
  | cons y ys ih =>
    unfold insertDesc
    split
    · exact List.Perm.refl _
    · exact (List.Perm.cons y ih).trans (List.Perm.swap x y ys)

private theorem sortDesc_perm (l : List Nat) : (sortDesc l).Perm l := by
  induction l with
  | nil => exact List.Perm.refl _
  | cons x xs ih => exact (insertDesc_perm x (sortDesc xs)).trans (List.Perm.cons x ih)

private theorem insertDesc_comm (a b : Nat) (l : List Nat) :
    insertDesc a (insertDesc b l) = insertDesc b (insertDesc a l) := by
  induction l with
  | nil =>
    simp only [insertDesc]
    by_cases h1 : b ≤ a <;> by_cases h2 : a ≤ b <;> simp [h1, h2] <;> omega
  | cons y ys ih =>
    by_cases ha : y ≤ a <;> by_cases hb : y ≤ b
    · by_cases h1 : b ≤ a <;> by_cases h2 : a ≤ b <;> simp [insertDesc, ha, hb, h1, h2] <;> omega
    · have h1 : ¬ a ≤ b := by omega
      simp [insertDesc, ha, hb, h1]
    · have h1 : ¬ b ≤ a := by omega
      simp [insertDesc, ha, hb, h1]
    · simp [insertDesc, ha, hb, ih]

private theorem sortDesc_eq_of_perm {l₁ l₂ : List Nat} (h : l₁.Perm l₂) : sortDesc l₁ = sortDesc l₂ := by
  induction h with
  | nil => rfl
  | cons x _ ih => simp only [sortDesc, ih]
  | swap x y l => simp only [sortDesc, insertDesc_comm]
  | trans _ _ ih₁ ih₂ => exact ih₁.trans ih₂

private theorem sortDesc_pairwise (l : List Nat) : (sortDesc l).Pairwise (fun a b => b ≤ a) := by
  induction l with
  | nil => exact List.Pairwise.nil
  | cons x xs ih =>
    show (insertDesc x (sortDesc xs)).Pairwise _
    generalize sortDesc xs = s at ih
    induction s with
    | nil => simp [insertDesc]
    | cons y ys ihs =>
      have hy := List.pairwise_cons.mp ih
      unfold insertDesc
      split
      · rename_i hle
        refine List.pairwise_cons.mpr ⟨?_, ih⟩
        intro z hz
        rcases List.mem_cons.mp hz with rfl | hz
        · exact hle
        · exact Nat.le_trans (hy.1 z hz) hle
      · rename_i hgt
        refine List.pairwise_cons.mpr ⟨?_, ihs hy.2⟩
        intro z hz
        rcases List.mem_cons.mp ((insertDesc_perm x ys).mem_iff.mp hz) with rfl | hz
        · omega
        · exact hy.1 z hz

/-- Total of the per-year 10% amounts over the first `k` entries. -/
private def topSum (k : Nat) (l : List Nat) : Nat := ((l.take k).map tenPercent).sum

private theorem topSum_succ_le (x : Nat) (k : Nat) (l : List Nat) (h : ∀ y ∈ l, y ≤ x) :
    topSum (k + 1) l ≤ tenPercent x + topSum k l := by
  induction l generalizing k with
  | nil => simp [topSum]
  | cons y ys ih =>
    have hy : tenPercent y ≤ tenPercent x := tenPercent_mono (h y List.mem_cons_self)
    cases k with
    | zero => simpa [topSum] using hy
    | succ k =>
      have := ih k (fun z hz => h z (List.mem_cons_of_mem y hz))
      simp only [topSum, List.take_succ_cons, List.map_cons, List.sum_cons] at this ⊢
      omega

private theorem topSum_le_insert (x k : Nat) (s : List Nat) (hs : s.Pairwise (fun a b => b ≤ a)) :
    topSum k s ≤ topSum k (insertDesc x s) := by
  induction s generalizing k with
  | nil => simp [topSum]
  | cons y ys ih =>
    have hy := List.pairwise_cons.mp hs
    cases k with
    | zero => simp [topSum]
    | succ k =>
      unfold insertDesc
      split
      · rename_i hle
        have := topSum_succ_le x k (y :: ys) (by
          intro z hz
          rcases List.mem_cons.mp hz with rfl | hz
          · exact hle
          · exact Nat.le_trans (hy.1 z hz) hle)
        simpa [topSum] using this
      · have := ih k hy.2
        simp only [topSum, List.take_succ_cons, List.map_cons, List.sum_cons] at this ⊢
        omega

private theorem add_topSum_le_insert (x k : Nat) (s : List Nat) :
    tenPercent x + topSum k s ≤ topSum (k + 1) (insertDesc x s) := by
  induction s generalizing k with
  | nil => simp [topSum, insertDesc]
  | cons y ys ih =>
    unfold insertDesc
    split
    · simp [topSum]
    · rename_i hgt
      have hxy : tenPercent x ≤ tenPercent y := tenPercent_mono (by omega)
      cases k with
      | zero => simp only [topSum, List.take_succ_cons, List.map_cons, List.sum_cons, List.take_zero,
          List.map_nil, List.sum_nil]; omega
      | succ k =>
        have := ih k
        simp only [topSum, List.take_succ_cons, List.map_cons, List.sum_cons] at this ⊢
        omega

private theorem sublist_le_topSum {ys xs : List Nat} (h : ys.Sublist xs) :
    ∀ k, ys.length ≤ k → (ys.map tenPercent).sum ≤ topSum k (sortDesc xs) := by
  induction h with
  | slnil => intro k _; simp
  | cons x _ ih =>
    intro k hk
    exact Nat.le_trans (ih k hk) (topSum_le_insert x k _ (sortDesc_pairwise _))
  | cons_cons x _ ih =>
    intro k hk
    cases k with
    | zero => simp at hk
    | succ k =>
      have h1 := ih k (by simpa using hk)
      simp only [List.map_cons, List.sum_cons]
      exact Nat.le_trans (Nat.add_le_add_left h1 _) (add_topSum_le_insert x k _)

private theorem perm_sum_eq {l₁ l₂ : List Nat} (h : l₁.Perm l₂) : l₁.sum = l₂.sum := by
  induction h with
  | nil => rfl
  | cons x _ ih => simp only [List.sum_cons, ih]
  | swap x y l => simp only [List.sum_cons]; omega
  | trans _ _ ih₁ ih₂ => exact ih₁.trans ih₂

/-- The two branches of `selectedYears` have the same total as the 3 highest years. -/
private theorem selected_sum_eq_topSum (xs : List Nat) :
    ((selectedYears xs).map tenPercent).sum = topSum maxPenaltyYears (sortDesc xs) := by
  unfold selectedYears
  split
  · rename_i hle
    have hp := sortDesc_perm xs
    have hlen : (sortDesc xs).length ≤ maxPenaltyYears := by rw [hp.length_eq]; exact hle
    unfold topSum
    rw [List.take_of_length_le hlen]
    exact (perm_sum_eq (hp.map tenPercent)).symm
  · rfl

private theorem selected_mem {xs : List Nat} {t : Nat} (h : t ∈ selectedYears xs) : t ∈ xs := by
  unfold selectedYears at h
  split at h
  · exact h
  · exact (sortDesc_perm xs).mem_iff.mp (List.mem_of_mem_take h)

private theorem selected_length (xs : List Nat) : (selectedYears xs).length ≤ 3 := by
  unfold selectedYears
  split
  · assumption
  · exact List.length_take_le _ _

/-! ## Theorems -/

/-- Schedule 1 s.5: the first conduct rule exclusion applies exactly when the conduct rules are in force,
    the combined turnover is at most HK$200M and the conduct is not serious anti-competitive conduct. -/
theorem fcr_excluded_iff_within_200m_and_not_serious (inp : CompetitionInput) :
    (evalCompetition inp).fcrExcluded = true ↔
      commencementDate.toKey ≤ inp.conductDate.toKey ∧
        inp.subjectTurnoverCents + inp.otherTurnoversCents.sum ≤ 20000000000 ∧
        inp.seriousConduct = .none := by
  simp only [evalCompetition, Bool.and_eq_true, decide_eq_true_eq, and_assoc]
  exact Iff.rfl

/-- Schedule 1 s.6: the second conduct rule exclusion depends only on the date and on the undertaking's own
    turnover (at most HK$40M). Other parties and the type of conduct do not matter. -/
theorem scr_excluded_iff_own_turnover_within_40m (inp : CompetitionInput) :
    (evalCompetition inp).scrExcluded = true ↔
      commencementDate.toKey ≤ inp.conductDate.toKey ∧ inp.subjectTurnoverCents ≤ 4000000000 := by
  simp only [evalCompetition, Bool.and_eq_true, decide_eq_true_eq]
  exact Iff.rfl

/-- Schedule 1 s.5(2): serious anti-competitive conduct is never excluded from the first conduct rule,
    whatever the turnover. Once the rules are in force and the first conduct rule is being assessed (alone or
    with the second), the maximum penalty is then the whole s.93 ceiling. -/
theorem serious_conduct_never_fcr_excluded_and_ceiling_applies (inp : CompetitionInput)
    (hSerious : inp.seriousConduct ≠ .none) :
    (evalCompetition inp).fcrExcluded = false ∧
      (commencementDate.toKey ≤ inp.conductDate.toKey → inp.conductRule ≠ .second →
        (evalCompetition inp).maxPenaltyCents = (evalCompetition inp).rawCeilingCents) := by
  refine ⟨by simp [evalCompetition, hSerious], ?_⟩
  intro hDate hRule
  cases hR : inp.conductRule with
  | first => simp [evalCompetition, hSerious, hDate, hR, fullyExcluded]
  | second => exact absurd hR hRule
  | both => simp [evalCompetition, hSerious, hDate, hR, fullyExcluded]

/-- Lower combined turnover never loses the first conduct rule exclusion, all else being equal. -/
theorem fcr_exclusion_antitone_in_combined_turnover (a b : CompetitionInput)
    (hDate : a.conductDate = b.conductDate) (hSerious : a.seriousConduct = b.seriousConduct)
    (hLe : a.subjectTurnoverCents + a.otherTurnoversCents.sum ≤
      b.subjectTurnoverCents + b.otherTurnoversCents.sum)
    (hb : (evalCompetition b).fcrExcluded = true) : (evalCompetition a).fcrExcluded = true := by
  rw [fcr_excluded_iff_within_200m_and_not_serious] at hb ⊢
  exact ⟨hDate ▸ hb.1, Nat.le_trans hLe hb.2.1, hSerious.trans hb.2.2⟩

/-- s.93(3): listing the same years in another order changes neither the ceiling nor the maximum penalty. -/
theorem s93_ceiling_invariant_under_year_order (inp : CompetitionInput) (ys : List Nat)
    (hPerm : ys.Perm inp.hkTurnoversCents) :
    (evalCompetition { inp with hkTurnoversCents := ys }).rawCeilingCents =
        (evalCompetition inp).rawCeilingCents ∧
      (evalCompetition { inp with hkTurnoversCents := ys }).maxPenaltyCents =
        (evalCompetition inp).maxPenaltyCents := by
  have h : ((selectedYears ys).map tenPercent).sum =
      ((selectedYears inp.hkTurnoversCents).map tenPercent).sum := by
    rw [selected_sum_eq_topSum, selected_sum_eq_topSum, sortDesc_eq_of_perm hPerm]
  simp only [evalCompetition, h, and_self]

/-- s.93(3)(b): no choice of up to 3 years of the contravention (such as the first 3 or the last 3) gives a
    higher total than the ceiling. -/
theorem s93_ceiling_dominates_any_three_years (inp : CompetitionInput) (ys : List Nat)
    (hSub : ys.Sublist inp.hkTurnoversCents) (hLen : ys.length ≤ 3) :
    (ys.map tenPercent).sum ≤ (evalCompetition inp).rawCeilingCents := by
  show _ ≤ ((selectedYears inp.hkTurnoversCents).map tenPercent).sum
  rw [selected_sum_eq_topSum]
  exact sublist_le_topSum hSub maxPenaltyYears hLen

/-- The maximum penalty never exceeds 30% of the highest year's Hong Kong turnover. -/
theorem s93_max_penalty_at_most_30pct_of_peak_year (inp : CompetitionInput) (peak : Nat)
    (hPeak : ∀ t ∈ inp.hkTurnoversCents, t ≤ peak) :
    (evalCompetition inp).maxPenaltyCents ≤ (evalCompetition inp).rawCeilingCents ∧
      100 * (evalCompetition inp).rawCeilingCents ≤ 30 * peak := by
  refine ⟨?_, ?_⟩
  · simp only [evalCompetition]
    split <;> simp
  · show 100 * ((selectedYears inp.hkTurnoversCents).map tenPercent).sum ≤ 30 * peak
    have hMem : ∀ t ∈ selectedYears inp.hkTurnoversCents, t ≤ peak := fun t ht => hPeak t (selected_mem ht)
    have hLen := selected_length inp.hkTurnoversCents
    have key : ∀ l : List Nat, (∀ t ∈ l, t ≤ peak) →
        100 * (l.map tenPercent).sum ≤ l.length * (10 * peak) := by
      intro l
      induction l with
      | nil => intro _; simp
      | cons x xs ih =>
        intro h
        have h1 : 100 * tenPercent x ≤ 10 * peak := by
          have := h x List.mem_cons_self
          unfold tenPercent
          omega
        have h2 := ih (fun t ht => h t (List.mem_cons_of_mem x ht))
        simp only [List.map_cons, List.sum_cons, List.length_cons, Nat.add_mul, Nat.mul_add, Nat.one_mul]
          at h2 ⊢
        omega
    have h1 := key _ hMem
    have h2 := Nat.mul_le_mul_right (10 * peak) hLen
    omega

/-- Rounding each year down to a cent never puts the ceiling above 10% of the selected years' turnover, and
    leaves it less than 3 cents below. -/
theorem s93_rounding_below_statutory_10pct_by_under_3_cents (inp : CompetitionInput) :
    10 * (evalCompetition inp).rawCeilingCents ≤ (evalCompetition inp).selectedYears.sum ∧
      (evalCompetition inp).selectedYears.sum < 10 * ((evalCompetition inp).rawCeilingCents + 3) := by
  show 10 * ((selectedYears inp.hkTurnoversCents).map tenPercent).sum ≤ (selectedYears inp.hkTurnoversCents).sum ∧
    (selectedYears inp.hkTurnoversCents).sum <
      10 * (((selectedYears inp.hkTurnoversCents).map tenPercent).sum + 3)
  have key : ∀ l : List Nat, 10 * (l.map tenPercent).sum ≤ l.sum ∧
      l.sum ≤ 10 * (l.map tenPercent).sum + 9 * l.length := by
    intro l
    induction l with
    | nil => simp
    | cons x xs ih =>
      have hx : 10 * tenPercent x ≤ x ∧ x ≤ 10 * tenPercent x + 9 := by unfold tenPercent; omega
      simp only [List.map_cons, List.sum_cons, List.length_cons]
      omega
  have h := key (selectedYears inp.hkTurnoversCents)
  have hLen := selected_length inp.hkTurnoversCents
  omega

/-! ## CLI -/

def competitionLeanTheorems : List String := [
  "HKRules.Rules.Cap619.CompetitionSmeGates.fcr_excluded_iff_within_200m_and_not_serious",
  "HKRules.Rules.Cap619.CompetitionSmeGates.scr_excluded_iff_own_turnover_within_40m",
  "HKRules.Rules.Cap619.CompetitionSmeGates.serious_conduct_never_fcr_excluded_and_ceiling_applies",
  "HKRules.Rules.Cap619.CompetitionSmeGates.fcr_exclusion_antitone_in_combined_turnover",
  "HKRules.Rules.Cap619.CompetitionSmeGates.s93_ceiling_invariant_under_year_order",
  "HKRules.Rules.Cap619.CompetitionSmeGates.s93_ceiling_dominates_any_three_years",
  "HKRules.Rules.Cap619.CompetitionSmeGates.s93_max_penalty_at_most_30pct_of_peak_year",
  "HKRules.Rules.Cap619.CompetitionSmeGates.s93_rounding_below_statutory_10pct_by_under_3_cents"
]

def parseConductRule? (s : String) : Option ConductRule :=
  [ConductRule.first, .second, .both].find? (·.toSlug == s)

def parseSeriousConduct? (s : String) : Option SeriousConduct :=
  [SeriousConduct.none, .priceFixing, .marketSharing, .outputRestriction, .bidRigging].find? (·.toSlug == s)

/-- Largest turnover accepted, as in the Python tool. -/
def maxTurnoverCents : Nat := 10000000000000000

private def parseTurnover (field s : String) : Except String Nat := do
  -- Plain digits only: `String.toNat?` alone would also accept `1_000`.
  if s.isEmpty || !(s.all Char.isDigit) then
    throw s!"{field} must contain whole numbers of cents: {s}"
  let some n := s.toNat?
    | throw s!"{field} must contain whole numbers of cents: {s}"
  if n > maxTurnoverCents then
    throw s!"{field} must be at most {maxTurnoverCents} per entry."
  return n

private def parseTurnovers (field : String) (maxItems : Nat) (csv : String) : Except String (List Nat) := do
  if csv == "none" then
    return []
  let parts := csv.splitOn ","
  if parts.length > maxItems then
    throw s!"{field} accepts at most {maxItems} entries."
  parts.mapM (parseTurnover field)

/-- `hk-rules cap619-competition <conduct_date> <conduct_rule> <serious_conduct> <global_csv> <hk_csv|none>`.
    Malformed input is rejected, never defaulted. The covered-until date is in the fact file, so the Python tool
    layer applies the Tier 1 step-down after it. -/
def evalCompetitionCli (dateStr ruleStr seriousStr globalCsv hkCsv : String) : Except String String := do
  let some date := parseISO dateStr
    | throw s!"Invalid YYYY-MM-DD date for conduct_date: {dateStr}"
  let some rule := parseConductRule? ruleStr
    | throw s!"Unsupported conduct_rule: {ruleStr}"
  let some serious := parseSeriousConduct? seriousStr
    | throw s!"Unsupported serious_anti_competitive_conduct: {seriousStr}"
  let subject :: others ← parseTurnovers "undertaking_global_turnovers_cents" 50 globalCsv
    | throw "undertaking_global_turnovers_cents needs at least 1 entry."
  let hk ← parseTurnovers "hk_local_annual_turnovers_cents" 15 hkCsv
  let r := evalCompetition {
    conductDate := date
    conductRule := rule
    seriousConduct := serious
    subjectTurnoverCents := subject
    otherTurnoversCents := others
    hkTurnoversCents := hk
  }
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr "compcomm.cap619.conduct_safe_harbours_and_s93_cap"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("conduct_date", jStr date.toISO),
    ("in_force", jBool r.inForce),
    ("conduct_rules_in_force", jBool r.inForce),
    ("conduct_rule", jStr rule.toSlug),
    ("serious_anti_competitive_conduct", jStr serious.toSlug),
    ("is_serious_anti_competitive_conduct", jBool (serious != .none)),
    ("undertaking_count", jNat (others.length + 1)),
    ("combined_global_turnover_cents", jNat r.combinedTurnoverCents),
    ("subject_global_turnover_cents", jNat subject),
    ("sch1_s5_fcr_ceiling_cents", jNat fcrCeilingCents),
    ("sch1_s6_scr_ceiling_cents", jNat scrCeilingCents),
    ("fcr_turnover_within_200m", jBool r.fcrWithinCeiling),
    ("fcr_sacc_disqualified", jBool (serious != .none)),
    ("fcr_excluded_by_sch1_s5", jBool r.fcrExcluded),
    ("scr_turnover_within_40m", jBool r.scrWithinCeiling),
    ("scr_excluded_by_sch1_s6", jBool r.scrExcluded),
    ("infringement_years_count", jNat hk.length),
    ("s93_selected_hk_turnovers_cents", jArr (r.selectedYears.map jNat)),
    ("s93_max_penalty_per_selected_year_cents", jArr (r.penaltyPerYearCents.map jNat)),
    ("s93_raw_10pct_3yr_ceiling_cents", jNat r.rawCeilingCents),
    ("s93_max_pecuniary_penalty_cents", jNat r.maxPenaltyCents),
    ("lean_theorems", jArr (competitionLeanTheorems.map jStr))
  ]

private def runCompetitionCli (args : List String) : IO UInt32 := do
  match args with
  | [dateStr, ruleStr, seriousStr, globalCsv, hkCsv] =>
    match evalCompetitionCli dateStr ruleStr seriousStr globalCsv hkCsv with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap619-competition <conduct_date> <conduct_rule> <serious_conduct> <global_csv> <hk_csv|none>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap619-competition", runCompetitionCli)
]

end HKRules.Rules.Cap619.CompetitionSmeGates
