/-
  HKRules.Rules.Cap91.LegalAidMeans
  Clean-room formalization of the civil legal aid means test and contributions, mirroring
  `eval_legal_aid_means` in `hk_rules_mcp/rules/cap91_legal_aid_means.py`:
  - Cap. 91 s.5(1) Ordinary Legal Aid Scheme (OLAS) and s.5A Supplementary Legal Aid Scheme
    (SLAS) limits, routed by application date (2026-12-04 and 2026-03-27 schedules)
  - Cap. 91B reg. 2A financial resources: monthly disposable income x 12 + disposable capital
  - Cap. 91B reg. 7 spouse aggregation, except for a contrary interest or living apart
  - Cap. 91B Schedule 2 rule 8(1) main dwelling exclusion and rule 14 age-60 capital
    disregard equal to the OLAS limit
  - Cap. 91B Schedule 3 Part 1 OLAS maximum contribution (HK$0 at or below 12.5% of the OLAS
    limit, then 2% to 25% of all financial resources) and reg. 14 SLAS interim contributions

  Every exported theorem is stated about `evalLegalAidMeans`, the function the
  `hk-rules legal-aid` CLI calls.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap91.LegalAidMeans

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Schedules -/

/-- First application date with a pinned schedule (OLAS HK$452,320 / SLAS HK$2,261,600). -/
def minSupportedDate : YMD := { year := 2026, month := 3, day := 27 }

/-- Commencement of the OLAS HK$461,370 / SLAS HK$2,306,830 limits. -/
def upgradeDate : YMD := { year := 2026, month := 12, day := 4 }

inductive ScheduleRegime where
  | from20260327
  | from20261204
  deriving Repr, DecidableEq

def ScheduleRegime.toSlug : ScheduleRegime → String
  | .from20260327 => "2026-03-27_to_2026-12-03"
  | .from20261204 => "2026-12-04_current"

/-- Cap. 91 s.5(1) limit on financial resources, in cents. -/
def olasLimitCents : ScheduleRegime → Nat
  | .from20260327 => 45232000
  | .from20261204 => 46137000

/-- Cap. 91 s.5A(b) upper limit on financial resources, in cents. -/
def slasLimitCents : ScheduleRegime → Nat
  | .from20260327 => 226160000
  | .from20261204 => 230683000

def regimeFor (applicationDate : YMD) : ScheduleRegime :=
  if upgradeDate.toKey ≤ applicationDate.toKey then .from20261204 else .from20260327

/-! ## Inputs -/

inductive Forum where
  | courtOfFirstInstance
  | courtOfAppeal
  | courtOfFinalAppeal
  | districtCourt
  | familyCourt
  | landsTribunal
  | labourTribunalAppealCfi
  | smallClaimsTribunal
  | labourTribunal
  deriving Repr, DecidableEq

def parseForum? : String → Option Forum
  | "court_of_first_instance" => some .courtOfFirstInstance
  | "court_of_appeal" => some .courtOfAppeal
  | "court_of_final_appeal" => some .courtOfFinalAppeal
  | "district_court" => some .districtCourt
  | "family_court" => some .familyCourt
  | "lands_tribunal" => some .landsTribunal
  | "labour_tribunal_appeal_cfi" => some .labourTribunalAppealCfi
  | "small_claims_tribunal" => some .smallClaimsTribunal
  | "labour_tribunal" => some .labourTribunal
  | _ => none

/-- Cap. 91 Schedule 2 Part 2 paras 9-10 except the Small Claims Tribunal and Labour Tribunal. -/
def forumEligible : Forum → Bool
  | .smallClaimsTribunal | .labourTribunal => false
  | _ => true

/-- Means-test inputs. Monthly disposable incomes are signed; capital excludes the main dwelling. -/
structure LegalAidInput where
  applicationDate : YMD
  applicantAge : Nat
  forum : Forum
  isSlasCoveredProceeding : Bool := false
  isHkResident : Bool := true
  primaryDwellingEquityCents : Nat := 0
  applicantMonthlyIncomeCents : Int
  applicantCapitalCents : Nat
  hasSpouse : Bool := false
  spouseHasContraryInterest : Bool := false
  livingSeparateAndApart : Bool := false
  spouseMonthlyIncomeCents : Int := 0
  spouseCapitalCents : Nat := 0
  deriving Repr, DecidableEq

/-! ## Financial resources -/

/-- Cap. 91B Schedule 2 rule 14 minimum age. -/
def elderDisregardMinAge : Nat := 60

/-- Cap. 91B reg. 2A annual multiplier for monthly disposable income. -/
def annualIncomeMonths : Nat := 12

/-- Cap. 91B reg. 7: a spouse counts unless interests conflict or the couple live apart. -/
def spouseAggregated (inp : LegalAidInput) : Bool :=
  inp.hasSpouse && !inp.spouseHasContraryInterest && !inp.livingSeparateAndApart

/-- Rule 14 disregards an amount equal to the OLAS limit once the applicant is 60 or over. -/
def elderDisregardCents (regime : ScheduleRegime) (age : Nat) : Nat :=
  if elderDisregardMinAge ≤ age then olasLimitCents regime else 0

/-- Negative disposable income counts as zero for each person (`Int.toNat`). -/
def countedMonthlyIncomeCents (inp : LegalAidInput) : Nat :=
  inp.applicantMonthlyIncomeCents.toNat +
    (if spouseAggregated inp then inp.spouseMonthlyIncomeCents.toNat else 0)

def grossCapitalCents (inp : LegalAidInput) : Nat :=
  inp.applicantCapitalCents + (if spouseAggregated inp then inp.spouseCapitalCents else 0)

/-- Capital after the age-60 disregard; natural subtraction stops at zero. -/
def countedCapitalCents (inp : LegalAidInput) : Nat :=
  grossCapitalCents inp - elderDisregardCents (regimeFor inp.applicationDate) inp.applicantAge

/-- Cap. 91B reg. 2A financial resources. -/
def assessedResourcesCents (inp : LegalAidInput) : Nat :=
  annualIncomeMonths * countedMonthlyIncomeCents inp + countedCapitalCents inp

/-! ## Contributions -/

/-- Cap. 91B Schedule 3 Part 1 Table 1: rate in basis points, by eighths (12.5%) of the OLAS limit. -/
def olasRateBps (olasLimit resources : Nat) : Nat :=
  if 8 * resources ≤ olasLimit then 0
  else if 8 * resources ≤ 2 * olasLimit then 200
  else if 8 * resources ≤ 3 * olasLimit then 250
  else if 8 * resources ≤ 4 * olasLimit then 500
  else if 8 * resources ≤ 5 * olasLimit then 1000
  else if 8 * resources ≤ 6 * olasLimit then 1500
  else if 8 * resources ≤ 7 * olasLimit then 2000
  else 2500

/--
  A percentage of all financial resources, rounded half up to a whole dollar. Schedule 3 gives
  only the percentage; the rounding is the one in the Legal Aid Department's published tables.
-/
def contributionCents (resources rateBps : Nat) : Nat :=
  (resources * rateBps + 500000) / 1000000 * 100

def olasContributionCents (olasLimit resources : Nat) : Nat :=
  contributionCents resources (olasRateBps olasLimit resources)

/-- Reg. 14(1)(a) (Type I): the OLAS maximum for resources equal to the OLAS limit. -/
def slasType1InterimCents (olasLimit : Nat) : Nat :=
  olasContributionCents olasLimit olasLimit

/-- Reg. 14(2)(a) (Type II): 10% of the resources, or the Type I amount if higher. -/
def slasType2InterimCents (olasLimit resources : Nat) : Nat :=
  max (slasType1InterimCents olasLimit) (contributionCents resources 1000)

/-! ## Evaluator -/

inductive EligibleScheme where
  | olas
  | slas
  | ineligible
  deriving Repr, DecidableEq

def EligibleScheme.toSlug : EligibleScheme → String
  | .olas => "olas"
  | .slas => "slas"
  | .ineligible => "ineligible"

structure LegalAidResult where
  scheduleRegime : ScheduleRegime
  forumEligible : Bool
  spouseResourcesAggregated : Bool
  olasLimitCents : Nat
  slasLimitCents : Nat
  elderCapitalDisregardCents : Nat
  countedMonthlyIncomeCents : Nat
  countedCapitalCents : Nat
  assessedResourcesCents : Nat
  olasMeansPass : Bool
  slasMeansPass : Bool
  olasEligible : Bool
  slasEligible : Bool
  eligibleScheme : EligibleScheme
  olasZeroContributionBand : Bool
  olasContributionRateBps : Option Nat
  olasMaxContributionCents : Option Nat
  slasType1InterimCents : Option Nat
  slasType2InterimCents : Option Nat
  deriving Repr, DecidableEq

def evalLegalAidMeans (inp : LegalAidInput) : LegalAidResult :=
  let regime := regimeFor inp.applicationDate
  let olasLimit := olasLimitCents regime
  let slasLimit := slasLimitCents regime
  let resources := assessedResourcesCents inp
  let forumOk := forumEligible inp.forum
  let olasPass := decide (resources ≤ olasLimit)
  let slasPass := decide (olasLimit < resources ∧ resources ≤ slasLimit)
  let olasOk := forumOk && olasPass
  let slasOk := forumOk && inp.isSlasCoveredProceeding && slasPass
  {
    scheduleRegime := regime
    forumEligible := forumOk
    spouseResourcesAggregated := spouseAggregated inp
    olasLimitCents := olasLimit
    slasLimitCents := slasLimit
    elderCapitalDisregardCents := elderDisregardCents regime inp.applicantAge
    countedMonthlyIncomeCents := countedMonthlyIncomeCents inp
    countedCapitalCents := countedCapitalCents inp
    assessedResourcesCents := resources
    olasMeansPass := olasPass
    slasMeansPass := slasPass
    olasEligible := olasOk
    slasEligible := slasOk
    eligibleScheme := if olasOk then .olas else if slasOk then .slas else .ineligible
    olasZeroContributionBand := olasOk && decide (8 * resources ≤ olasLimit)
    olasContributionRateBps := if olasOk then some (olasRateBps olasLimit resources) else none
    olasMaxContributionCents := if olasOk then some (olasContributionCents olasLimit resources) else none
    slasType1InterimCents := if slasOk then some (slasType1InterimCents olasLimit) else none
    slasType2InterimCents := if slasOk then some (slasType2InterimCents olasLimit resources) else none
  }

/-! ## Private lemmas -/

private theorem olas_le_slas (regime : ScheduleRegime) :
    olasLimitCents regime ≤ slasLimitCents regime := by
  cases regime <;> decide

private theorem regime_limits_monotone {d1 d2 : YMD} (h : d1.toKey ≤ d2.toKey) :
    olasLimitCents (regimeFor d1) ≤ olasLimitCents (regimeFor d2) ∧
      slasLimitCents (regimeFor d1) ≤ slasLimitCents (regimeFor d2) := by
  unfold regimeFor
  split <;> split
  · decide
  · omega
  · decide
  · decide

-- Keep definitional unfolding from evaluating the `20261204 ≤ YYYYMMDD` date comparison below.
seal regimeFor

private theorem add_if_le (counted : Bool) {a1 a2 x1 x2 : Nat} (ha : a1 ≤ a2) (hx : x1 ≤ x2) :
    a1 + (if counted then x1 else 0) ≤ a2 + (if counted then x2 else 0) := by
  cases counted
  · exact ha
  · exact Nat.add_le_add ha hx

private theorem elder_disregard_le_limit (regime : ScheduleRegime) (age : Nat) :
    elderDisregardCents regime age ≤ olasLimitCents regime := by
  unfold elderDisregardCents
  split
  · exact Nat.le_refl _
  · exact Nat.zero_le _

private theorem elder_disregard_monotone {r1 r2 : ScheduleRegime} {a1 a2 : Nat}
    (hLimit : olasLimitCents r1 ≤ olasLimitCents r2) (hAge : a1 ≤ a2) :
    elderDisregardCents r1 a1 ≤ elderDisregardCents r2 a2 := by
  unfold elderDisregardCents
  by_cases h1 : elderDisregardMinAge ≤ a1
  · simp only [h1, Nat.le_trans h1 hAge, ite_true]
    exact hLimit
  · simp only [h1, ite_false]
    exact Nat.zero_le _

private theorem assessed_le {a b : LegalAidInput}
    (hIncome : countedMonthlyIncomeCents a ≤ countedMonthlyIncomeCents b)
    (hCapital : countedCapitalCents a ≤ countedCapitalCents b) :
    assessedResourcesCents a ≤ assessedResourcesCents b :=
  Nat.add_le_add (Nat.mul_le_mul_left _ hIncome) hCapital

private theorem scheme_ineligible_iff (inp : LegalAidInput) :
    (evalLegalAidMeans inp).eligibleScheme = .ineligible ↔
      (evalLegalAidMeans inp).olasEligible = false ∧ (evalLegalAidMeans inp).slasEligible = false := by
  show (if (evalLegalAidMeans inp).olasEligible then EligibleScheme.olas
      else if (evalLegalAidMeans inp).slasEligible then .slas else .ineligible) = .ineligible ↔ _
  cases (evalLegalAidMeans inp).olasEligible <;> cases (evalLegalAidMeans inp).slasEligible <;> simp

/-- Some scheme is available exactly when the forum qualifies and the resources fit a scheme. -/
private theorem scheme_available_iff (inp : LegalAidInput) :
    (evalLegalAidMeans inp).eligibleScheme ≠ .ineligible ↔
      forumEligible inp.forum = true ∧
        (assessedResourcesCents inp ≤ olasLimitCents (regimeFor inp.applicationDate) ∨
          (inp.isSlasCoveredProceeding = true ∧
            assessedResourcesCents inp ≤ slasLimitCents (regimeFor inp.applicationDate))) := by
  rw [Ne, scheme_ineligible_iff]
  simp only [evalLegalAidMeans]
  cases forumEligible inp.forum <;> cases inp.isSlasCoveredProceeding <;> simp <;> omega

/-- Same case, no higher resources and no lower limits: eligibility under some scheme is kept. -/
private theorem scheme_carries_over {a b : LegalAidInput}
    (hForum : b.forum = a.forum) (hCovered : b.isSlasCoveredProceeding = a.isSlasCoveredProceeding)
    (hOlas : olasLimitCents (regimeFor a.applicationDate) ≤ olasLimitCents (regimeFor b.applicationDate))
    (hSlas : slasLimitCents (regimeFor a.applicationDate) ≤ slasLimitCents (regimeFor b.applicationDate))
    (hResources : assessedResourcesCents b ≤ assessedResourcesCents a) :
    (evalLegalAidMeans a).eligibleScheme ≠ .ineligible →
      (evalLegalAidMeans b).eligibleScheme ≠ .ineligible := by
  rw [scheme_available_iff, scheme_available_iff, hForum, hCovered]
  rintro ⟨hOk, hFits⟩
  refine ⟨hOk, ?_⟩
  rcases hFits with hWithin | ⟨hCov, hWithin⟩
  · exact Or.inl (Nat.le_trans hResources (Nat.le_trans hWithin hOlas))
  · exact Or.inr ⟨hCov, Nat.le_trans hResources (Nat.le_trans hWithin hSlas)⟩

/-- OLAS eligibility and the HK$0 contribution band carry over in the same way. -/
private theorem olas_carries_over {a b : LegalAidInput}
    (hForum : b.forum = a.forum)
    (hOlas : olasLimitCents (regimeFor a.applicationDate) ≤ olasLimitCents (regimeFor b.applicationDate))
    (hResources : assessedResourcesCents b ≤ assessedResourcesCents a) :
    ((evalLegalAidMeans a).olasEligible = true → (evalLegalAidMeans b).olasEligible = true) ∧
      ((evalLegalAidMeans a).olasZeroContributionBand = true →
        (evalLegalAidMeans b).olasZeroContributionBand = true) := by
  simp only [evalLegalAidMeans, Bool.and_eq_true, decide_eq_true_eq, hForum]
  constructor
  · rintro ⟨hOk, hWithin⟩
    exact ⟨hOk, Nat.le_trans hResources (Nat.le_trans hWithin hOlas)⟩
  · rintro ⟨⟨hOk, hWithin⟩, hBand⟩
    exact ⟨⟨hOk, Nat.le_trans hResources (Nat.le_trans hWithin hOlas)⟩,
      Nat.le_trans (Nat.mul_le_mul_left 8 hResources) (Nat.le_trans hBand hOlas)⟩

/-- Higher resources never lower the rate, and a higher limit never raises it. -/
private theorem olas_rate_monotone {l1 l2 r1 r2 : Nat} (hLimit : l2 ≤ l1) (h : r1 ≤ r2) :
    olasRateBps l1 r1 ≤ olasRateBps l2 r2 := by
  unfold olasRateBps
  repeat' split
  all_goals omega

private theorem contribution_monotone {r1 r2 b1 b2 : Nat} (hr : r1 ≤ r2) (hb : b1 ≤ b2) :
    contributionCents r1 b1 ≤ contributionCents r2 b2 :=
  Nat.mul_le_mul_right 100
    (Nat.div_le_div_right (Nat.add_le_add_right (Nat.mul_le_mul hr hb) 500000))

private theorem olas_contribution_monotone {l1 l2 r1 r2 : Nat} (hLimit : l2 ≤ l1) (h : r1 ≤ r2) :
    olasContributionCents l1 r1 ≤ olasContributionCents l2 r2 :=
  contribution_monotone h (olas_rate_monotone hLimit h)

/-- Within a pinned schedule the OLAS contribution is HK$0 exactly at or below 12.5% of the limit. -/
private theorem olas_contribution_zero_iff (regime : ScheduleRegime) (resources : Nat) :
    olasContributionCents (olasLimitCents regime) resources = 0 ↔
      8 * resources ≤ olasLimitCents regime := by
  constructor
  · intro hZero
    apply Decidable.byContradiction
    intro hAbove
    have hResources : 5654001 ≤ resources := by
      cases regime <;> simp only [olasLimitCents] at hAbove <;> omega
    have hRate : 200 ≤ olasRateBps (olasLimitCents regime) resources := by
      unfold olasRateBps
      repeat' split
      all_goals omega
    have hPositive : 113100 ≤ olasContributionCents (olasLimitCents regime) resources :=
      Nat.le_trans (by decide) (contribution_monotone hResources hRate)
    omega
  · intro hBand
    simp only [olasContributionCents, olasRateBps, hBand, ite_true, contributionCents, Nat.mul_zero]

private theorem isSome_iff_flag (ok : Bool) (amount : Nat) :
    (if ok then some amount else none).isSome = ok := by
  cases ok <;> rfl

private theorem some_zero_iff_band (ok : Bool) {amount : Nat} {band : Prop} [Decidable band]
    (h : amount = 0 ↔ band) :
    (if ok then some amount else none) = some 0 ↔ (ok && decide band) = true := by
  cases ok <;> simp [h]

/-! ## Exported theorems (cited by `hk_legal_aid_means_eval`) -/

/--
  Anyone within the OLAS limit is also within the SLAS ceiling, the two means tests never both
  pass, together they cover everything up to the SLAS ceiling, and `ineligible` is reported
  exactly when neither scheme is available.
-/
theorem olas_limit_nested_in_slas_ceiling_and_schemes_exclusive (inp : LegalAidInput) :
    let r := evalLegalAidMeans inp
    (r.olasMeansPass = true → r.assessedResourcesCents ≤ r.slasLimitCents) ∧
      ¬(r.olasMeansPass = true ∧ r.slasMeansPass = true) ∧
      (r.assessedResourcesCents ≤ r.slasLimitCents ↔
        r.olasMeansPass = true ∨ r.slasMeansPass = true) ∧
      (r.eligibleScheme = .ineligible ↔ r.olasEligible = false ∧ r.slasEligible = false) := by
  have hLe := olas_le_slas (regimeFor inp.applicationDate)
  refine ⟨?_, ?_, ?_, scheme_ineligible_iff inp⟩ <;>
    simp only [evalLegalAidMeans, decide_eq_true_eq] <;> omega

/--
  Financial resources are 12 x counted income + counted capital. Raising the applicant's or the
  spouse's income or capital never lowers them, never turns a failed OLAS means test into a pass,
  and never makes an ineligible applicant eligible.
-/
theorem assessed_resources_monotone_in_income_and_capital
    (inp : LegalAidInput) {i1 i2 s1 s2 : Int} {c1 c2 k1 k2 : Nat}
    (hi : i1 ≤ i2) (hs : s1 ≤ s2) (hc : c1 ≤ c2) (hk : k1 ≤ k2) :
    let lower := evalLegalAidMeans { inp with
      applicantMonthlyIncomeCents := i1, spouseMonthlyIncomeCents := s1
      applicantCapitalCents := c1, spouseCapitalCents := k1 }
    let higher := evalLegalAidMeans { inp with
      applicantMonthlyIncomeCents := i2, spouseMonthlyIncomeCents := s2
      applicantCapitalCents := c2, spouseCapitalCents := k2 }
    lower.assessedResourcesCents = 12 * lower.countedMonthlyIncomeCents + lower.countedCapitalCents ∧
      lower.assessedResourcesCents ≤ higher.assessedResourcesCents ∧
      (higher.olasMeansPass = true → lower.olasMeansPass = true) ∧
      (higher.eligibleScheme ≠ .ineligible → lower.eligibleScheme ≠ .ineligible) := by
  have hResources :
      assessedResourcesCents { inp with
          applicantMonthlyIncomeCents := i1, spouseMonthlyIncomeCents := s1
          applicantCapitalCents := c1, spouseCapitalCents := k1 } ≤
        assessedResourcesCents { inp with
          applicantMonthlyIncomeCents := i2, spouseMonthlyIncomeCents := s2
          applicantCapitalCents := c2, spouseCapitalCents := k2 } :=
    assessed_le
      (add_if_le (spouseAggregated inp) (Int.toNat_le_toNat hi) (Int.toNat_le_toNat hs))
      (Nat.sub_le_sub_right (add_if_le (spouseAggregated inp) hc hk) _)
  refine ⟨rfl, hResources, ?_, ?_⟩
  · simp only [evalLegalAidMeans, decide_eq_true_eq]
    exact fun hHigher => Nat.le_trans hResources hHigher
  · exact scheme_carries_over rfl rfl (Nat.le_refl _) (Nat.le_refl _) hResources

/--
  The age-60 disregard only helps: for an older applicant with the same finances, counted capital
  and financial resources are never higher, they fall by at most the OLAS limit, and no
  eligibility is lost.
-/
theorem elder_capital_disregard_never_increases_countable_resources
    (inp : LegalAidInput) {younger older : Nat} (h : younger ≤ older) :
    let rY := evalLegalAidMeans { inp with applicantAge := younger }
    let rO := evalLegalAidMeans { inp with applicantAge := older }
    rO.countedCapitalCents ≤ rY.countedCapitalCents ∧
      rO.assessedResourcesCents ≤ rY.assessedResourcesCents ∧
      rY.assessedResourcesCents ≤ rO.assessedResourcesCents + rO.olasLimitCents ∧
      (rY.olasEligible = true → rO.olasEligible = true) ∧
      (rY.eligibleScheme ≠ .ineligible → rO.eligibleScheme ≠ .ineligible) := by
  have hDisregard := elder_disregard_monotone (Nat.le_refl (olasLimitCents (regimeFor inp.applicationDate))) h
  have hBound := elder_disregard_le_limit (regimeFor inp.applicationDate) older
  have hCapital :
      countedCapitalCents { inp with applicantAge := older } ≤
        countedCapitalCents { inp with applicantAge := younger } :=
    Nat.sub_le_sub_left hDisregard _
  have hResources :
      assessedResourcesCents { inp with applicantAge := older } ≤
        assessedResourcesCents { inp with applicantAge := younger } :=
    assessed_le (Nat.le_refl _) hCapital
  refine ⟨hCapital, hResources, ?_, ?_, ?_⟩
  · show 12 * countedMonthlyIncomeCents inp +
          (grossCapitalCents inp - elderDisregardCents (regimeFor inp.applicationDate) younger) ≤
        12 * countedMonthlyIncomeCents inp +
          (grossCapitalCents inp - elderDisregardCents (regimeFor inp.applicationDate) older) +
            olasLimitCents (regimeFor inp.applicationDate)
    omega
  · exact (olas_carries_over (a := { inp with applicantAge := younger })
      (b := { inp with applicantAge := older }) rfl (Nat.le_refl _) hResources).1
  · exact scheme_carries_over rfl rfl (Nat.le_refl _) (Nat.le_refl _) hResources

/--
  Excluded matters never change any part of the result: the value of the main dwelling, Hong Kong
  residency, and the income and capital of a spouse who is not aggregated under reg. 7.
-/
theorem excluded_dwelling_residency_and_carved_out_spouse_never_change_result (inp : LegalAidInput) :
    (∀ (home : Nat) (resident : Bool),
      evalLegalAidMeans { inp with primaryDwellingEquityCents := home, isHkResident := resident } =
        evalLegalAidMeans inp) ∧
      ((inp.hasSpouse = false ∨ inp.spouseHasContraryInterest = true ∨
          inp.livingSeparateAndApart = true) →
        ∀ (income : Int) (capital : Nat),
          evalLegalAidMeans { inp with
            spouseMonthlyIncomeCents := income, spouseCapitalCents := capital } =
            evalLegalAidMeans inp) := by
  refine ⟨fun _ _ => rfl, ?_⟩
  intro hCarveOut income capital
  have hNot : (inp.hasSpouse && !inp.spouseHasContraryInterest && !inp.livingSeparateAndApart) = false := by
    rcases hCarveOut with h | h | h <;> simp [h]
  simp only [evalLegalAidMeans, assessedResourcesCents, countedMonthlyIncomeCents,
    countedCapitalCents, grossCapitalCents, spouseAggregated, hNot, Bool.false_eq_true, ite_false]

/--
  A later application date never hurts: both limits are at least as high from 2026-12-04, the
  pegged age-60 disregard never raises financial resources, and OLAS eligibility, the HK$0
  contribution band and eligibility under some scheme all carry over.
-/
theorem limit_increase_2026_12_04_only_expands_eligibility
    (inp : LegalAidInput) {d1 d2 : YMD} (h : d1.toKey ≤ d2.toKey) :
    let before := evalLegalAidMeans { inp with applicationDate := d1 }
    let after := evalLegalAidMeans { inp with applicationDate := d2 }
    before.olasLimitCents ≤ after.olasLimitCents ∧
      before.slasLimitCents ≤ after.slasLimitCents ∧
      after.assessedResourcesCents ≤ before.assessedResourcesCents ∧
      (before.olasEligible = true → after.olasEligible = true) ∧
      (before.olasZeroContributionBand = true → after.olasZeroContributionBand = true) ∧
      (before.eligibleScheme ≠ .ineligible → after.eligibleScheme ≠ .ineligible) := by
  have hLimits := regime_limits_monotone h
  have hResources :
      assessedResourcesCents { inp with applicationDate := d2 } ≤
        assessedResourcesCents { inp with applicationDate := d1 } :=
    assessed_le (Nat.le_refl _)
      (Nat.sub_le_sub_left (elder_disregard_monotone hLimits.1 (Nat.le_refl inp.applicantAge)) _)
  have hOlas := olas_carries_over (a := { inp with applicationDate := d1 })
    (b := { inp with applicationDate := d2 }) rfl hLimits.1 hResources
  exact ⟨hLimits.1, hLimits.2, hResources, hOlas.1, hOlas.2,
    scheme_carries_over rfl rfl hLimits.1 hLimits.2 hResources⟩

/--
  An OLAS maximum contribution is reported exactly for OLAS-eligible applicants, and it is HK$0
  exactly in the nil band. If `a` has no more resources than `b` and no lower an OLAS limit, `a`
  pays no more than `b`: contributions never fall as resources rise, and the higher limits from
  2026-12-04 never raise a contribution.
-/
theorem olas_contribution_monotone_and_zero_exactly_in_nil_band (a b : LegalAidInput) :
    let ra := evalLegalAidMeans a
    let rb := evalLegalAidMeans b
    ra.olasMaxContributionCents.isSome = ra.olasEligible ∧
      (ra.olasMaxContributionCents = some 0 ↔ ra.olasZeroContributionBand = true) ∧
      (rb.olasLimitCents ≤ ra.olasLimitCents →
        ra.assessedResourcesCents ≤ rb.assessedResourcesCents →
        ∀ ca cb, ra.olasMaxContributionCents = some ca → rb.olasMaxContributionCents = some cb →
          ca ≤ cb) := by
  refine ⟨isSome_iff_flag _ _, some_zero_iff_band _ (olas_contribution_zero_iff _ _), ?_⟩
  intro hLimit hResources ca cb ha hb
  simp only [evalLegalAidMeans, Option.ite_none_right_eq_some, Option.some.injEq] at ha hb
  rw [← ha.2, ← hb.2]
  exact olas_contribution_monotone hLimit hResources

/--
  Under the same schedule no OLAS maximum exceeds the Type I SLAS interim contribution, Type II is
  never below Type I, and Type II never falls as resources rise. Both are reported exactly for
  SLAS-eligible applicants.
-/
theorem slas_interim_contributions_monotone_and_never_below_olas_maximum (a b : LegalAidInput) :
    let ra := evalLegalAidMeans a
    let rb := evalLegalAidMeans b
    ra.slasType1InterimCents.isSome = ra.slasEligible ∧
      ra.slasType2InterimCents.isSome = ra.slasEligible ∧
      (∀ t1 t2, ra.slasType1InterimCents = some t1 → ra.slasType2InterimCents = some t2 → t1 ≤ t2) ∧
      (ra.scheduleRegime = rb.scheduleRegime →
        (∀ c t1, ra.olasMaxContributionCents = some c → rb.slasType1InterimCents = some t1 → c ≤ t1) ∧
          (ra.assessedResourcesCents ≤ rb.assessedResourcesCents →
            ∀ ta tb, ra.slasType2InterimCents = some ta → rb.slasType2InterimCents = some tb →
              ta ≤ tb)) := by
  refine ⟨isSome_iff_flag _ _, isSome_iff_flag _ _, ?_⟩
  simp only [evalLegalAidMeans, Option.ite_none_right_eq_some, Option.some.injEq]
  refine ⟨?_, ?_⟩
  · rintro t1 t2 ⟨_, rfl⟩ ⟨_, rfl⟩
    exact Nat.le_max_left _ _
  · intro hRegime
    rw [hRegime]
    refine ⟨?_, ?_⟩
    · rintro c t1 ⟨hOlas, rfl⟩ ⟨_, rfl⟩
      simp only [Bool.and_eq_true, decide_eq_true_eq] at hOlas
      exact olas_contribution_monotone (Nat.le_refl _) hOlas.2
    · rintro hResources ta tb ⟨_, rfl⟩ ⟨_, rfl⟩
      have hTen := contribution_monotone hResources (Nat.le_refl 1000)
      simp only [slasType2InterimCents]
      omega

/-! ## CLI (`hk-rules legal-aid ...`) -/

def legalAidLeanTheorems : List String := [
  "HKRules.Rules.Cap91.LegalAidMeans.olas_limit_nested_in_slas_ceiling_and_schemes_exclusive",
  "HKRules.Rules.Cap91.LegalAidMeans.assessed_resources_monotone_in_income_and_capital",
  "HKRules.Rules.Cap91.LegalAidMeans.elder_capital_disregard_never_increases_countable_resources",
  "HKRules.Rules.Cap91.LegalAidMeans.excluded_dwelling_residency_and_carved_out_spouse_never_change_result",
  "HKRules.Rules.Cap91.LegalAidMeans.limit_increase_2026_12_04_only_expands_eligibility",
  "HKRules.Rules.Cap91.LegalAidMeans.olas_contribution_monotone_and_zero_exactly_in_nil_band",
  "HKRules.Rules.Cap91.LegalAidMeans.slas_interim_contributions_monotone_and_never_below_olas_maximum"
]

/-- Same bounds as `MAX_AGE`, `MAX_CAPITAL_BOUND` and `SIGNED_INCOME_BOUND` in the Python rule. -/
private def maxAge : Nat := 150
private def maxAmountCents : Nat := 1000000000000000

/-- ASCII digits only, at most `bound`. -/
private def parseNatUpTo (label : String) (bound : Nat) (s : String) : Except String Nat :=
  match (if s.all Char.isDigit then s.toNat? else none) with
  | some n => if n ≤ bound then .ok n else .error s!"{label} out of range (0..{bound}): {s}"
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseIntWithin (label : String) (bound : Nat) (s : String) : Except String Int :=
  match s.toList with
  | '-' :: digits => (parseNatUpTo label bound (String.ofList digits)).map (fun n => -Int.ofNat n)
  | _ => (parseNatUpTo label bound s).map Int.ofNat

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def parseFlag (label s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

/--
  `hk-rules legal-aid <application_date> <applicant_age> <forum> <is_slas_covered 0|1>
  <is_hk_resident 0|1> <primary_dwelling_equity_cents> <applicant_monthly_income_cents>
  <applicant_capital_cents> <has_spouse 0|1> <spouse_contrary_interest 0|1>
  <living_separate_and_apart 0|1> <spouse_monthly_income_cents> <spouse_capital_cents>`.
  Monthly incomes may be negative. Fails closed on malformed or out-of-range input.
-/
def evalLegalAidCli
    (dateStr ageStr forumStr slasStr residentStr homeStr incomeStr capitalStr spouseStr contraryStr
      apartStr spouseIncomeStr spouseCapitalStr : String) : Except String String := do
  let some date := parseISO dateStr
    | throw s!"Invalid YYYY-MM-DD date for application_date: {dateStr}"
  if date.toKey < minSupportedDate.toKey then
    throw s!"Unsupported application_date {date.toISO}: must be on or after {minSupportedDate.toISO}."
  let some forum := parseForum? forumStr
    | throw s!"Unsupported forum: {forumStr}"
  let inp : LegalAidInput := {
    applicationDate := date
    applicantAge := ← parseNatUpTo "applicant_age" maxAge ageStr
    forum := forum
    isSlasCoveredProceeding := ← parseFlag "is_slas_covered_proceeding" slasStr
    isHkResident := ← parseFlag "is_hk_resident" residentStr
    primaryDwellingEquityCents := ← parseNatUpTo "primary_dwelling_equity_cents" maxAmountCents homeStr
    applicantMonthlyIncomeCents :=
      ← parseIntWithin "applicant_monthly_disposable_income_cents" maxAmountCents incomeStr
    applicantCapitalCents :=
      ← parseNatUpTo "applicant_disposable_capital_excl_primary_home_cents" maxAmountCents capitalStr
    hasSpouse := ← parseFlag "has_spouse" spouseStr
    spouseHasContraryInterest := ← parseFlag "spouse_has_contrary_interest" contraryStr
    livingSeparateAndApart := ← parseFlag "living_separate_and_apart" apartStr
    spouseMonthlyIncomeCents :=
      ← parseIntWithin "spouse_monthly_disposable_income_cents" maxAmountCents spouseIncomeStr
    spouseCapitalCents :=
      ← parseNatUpTo "spouse_disposable_capital_excl_primary_home_cents" maxAmountCents spouseCapitalStr
  }
  let r := evalLegalAidMeans inp
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr "lad.cap91_91b.means_eligibility"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("schedule_regime", jStr r.scheduleRegime.toSlug),
    ("residency_gate_applied", jBool false),
    ("forum_eligible", jBool r.forumEligible),
    ("primary_dwelling_excluded", jBool true),
    ("spouse_resources_aggregated", jBool r.spouseResourcesAggregated),
    ("olas_limit_cents", jNat r.olasLimitCents),
    ("slas_limit_cents", jNat r.slasLimitCents),
    ("elder_capital_disregard_cents", jNat r.elderCapitalDisregardCents),
    ("counted_monthly_disposable_income_cents", jNat r.countedMonthlyIncomeCents),
    ("counted_disposable_capital_cents", jNat r.countedCapitalCents),
    ("assessed_financial_resources_cents", jNat r.assessedResourcesCents),
    ("olas_means_pass", jBool r.olasMeansPass),
    ("slas_means_pass", jBool r.slasMeansPass),
    ("olas_eligible", jBool r.olasEligible),
    ("slas_eligible", jBool r.slasEligible),
    ("eligible_scheme", jStr r.eligibleScheme.toSlug),
    ("olas_zero_contribution_band", jBool r.olasZeroContributionBand),
    ("olas_contribution_rate_bps", jOptNat r.olasContributionRateBps),
    ("olas_max_contribution_cents", jOptNat r.olasMaxContributionCents),
    ("slas_type_1_interim_contribution_cents", jOptNat r.slasType1InterimCents),
    ("slas_type_2_interim_contribution_cents", jOptNat r.slasType2InterimCents),
    ("lean_theorems", jArr (legalAidLeanTheorems.map jStr))
  ]

end HKRules.Rules.Cap91.LegalAidMeans
