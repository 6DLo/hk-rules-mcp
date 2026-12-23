/-
  HKRules.Rules.IRD.RdPatentBox
  Clean-room formalization of the Cap. 112 R&D deduction and patent box concession, mirroring
  `eval_rd_patent_box` in `hk_rules_mcp/rules/cap112_rd_patent_box.py`:
  - Schedule 45 s.13: Type A expenditure at 100%; Type B at 300% for the first HK$2M and 200% above it
  - Schedule 17FD ss.3-4, 10 and 12: the concessionary portion P = I x F of the profits from an eligible
    intellectual property is charged at 5% once an election is made, where F = 130% x EE / (EE + NE),
    capped at 100%
  - s.40AY(2): Schedule 17FD applies from the year of assessment 2023/24
  - s.14(5): a corporation that elects under Schedule 17FD loses the two-tiered rates on its other profits.
    The subsection names only corporations: anyone else stays under s.14(2) and Schedule 8A for the profits
    outside Schedule 17FD

  F stays an exact fraction. P is rounded down to a cent, the rest of the IP profits is the balance, and each
  tax figure is rounded down once. The caller must already have checked that the intellectual property is
  eligible and the election valid, including Schedule 17FD ss.6 and 8 for filing dates from 5 July 2026.
  Every exported theorem is stated about `evalRdPatentBox`, the function the `hk-rules rd-patent-box` CLI
  calls.
-/

import HKRules.Kernel.Json

namespace HKRules.Rules.IRD.RdPatentBox

open HKRules.Kernel.Json

/-! ## Parameters -/

/-- Schedule 45 s.13: Type B expenditure deducted at 300%, HK$2,000,000 in cents. -/
def typeBTier1CapCents : Nat := 200000000

/-- First HK$2,000,000 of assessable profits under the two-tiered rates, in cents. -/
def twoTierBandCents : Nat := 200000000

/-- First year of assessment (2023/24) to which Schedule 17FD applies. -/
def patentBoxFirstYear : Nat := 2023

/-- Schedule 17FD s.3(3): 5%. -/
def concessionaryRateBps : Nat := 500

def bpsDenominator : Nat := 10000

/-! ## Inputs -/

inductive EntityType where
  | corporation
  | unincorporated
  deriving Repr, DecidableEq

def EntityType.toSlug : EntityType → String
  | .corporation => "corporation"
  | .unincorporated => "unincorporated"

/-- Standard profits tax rate. -/
def standardRateBps : EntityType → Nat
  | .corporation => 1650
  | .unincorporated => 1500

/-- Two-tiered rate on the first HK$2,000,000. -/
def halfRateBps : EntityType → Nat
  | .corporation => 825
  | .unincorporated => 750

inductive IpAsset where
  | patent
  | plantVarietyRight
  | copyrightedSoftware
  | trademark
  | otherIneligible
  deriving Repr, DecidableEq

def IpAsset.toSlug : IpAsset → String
  | .patent => "patent"
  | .plantVarietyRight => "plant_variety_right"
  | .copyrightedSoftware => "copyrighted_software"
  | .trademark => "trademark"
  | .otherIneligible => "other_ineligible_ip"

/-- Schedule 17FD s.1(1) classes of eligible intellectual property. -/
def IpAsset.eligible : IpAsset → Bool
  | .patent | .plantVarietyRight | .copyrightedSoftware => true
  | .trademark | .otherIneligible => false

structure RdPatentBoxInput where
  /-- Year in which the year of assessment starts (2025 for 2025/26). -/
  yearStart : Nat
  entity : EntityType := .corporation
  typeBCents : Nat := 0
  typeACents : Nat := 0
  /-- Subsidised or non-qualifying spending; reported, never deducted. -/
  nonQualifyingCents : Nat := 0
  elected : Bool := false
  ipAsset : IpAsset := .patent
  /-- `I`: assessable profits from the eligible IP income. -/
  ipProfitsCents : Nat := 0
  /-- `EE`: eligible R&D expenditure. -/
  eligibleRdCents : Nat := 0
  /-- `NE`: non-eligible expenditure. -/
  nonEligibleCents : Nat := 0
  otherProfitsCents : Nat := 0
  twoTieredOtherwiseAvailable : Bool := true
  deriving Repr, DecidableEq

/-! ## Evaluator -/

def typeBTier1Cents (typeB : Nat) : Nat := min typeB typeBTier1CapCents

def typeBExcessCents (typeB : Nat) : Nat := typeB - typeBTier1Cents typeB

/-- Schedule 45 s.13 deduction for Type B expenditure. -/
def typeBDeductionCents (typeB : Nat) : Nat :=
  typeBTier1Cents typeB * 3 + typeBExcessCents typeB * 2

/-- Numerator of the R&D fraction over `fractionDen`: 130% of EE, capped at EE + NE. -/
def fractionNum (ee ne : Nat) : Nat := min ((ee + ne) * 100) (ee * 130)

/-- Denominator of the R&D fraction. With no expenditure it is 0 and the fraction counts as 0, because
    natural-number division by 0 gives 0. -/
def fractionDen (ee ne : Nat) : Nat := (ee + ne) * 100

/-- Schedule 17FD s.10: P = I x F, rounded down to a cent. -/
def concessionaryPortionCents (profits ee ne : Nat) : Nat :=
  profits * fractionNum ee ne / fractionDen ee ne

/-- The election has effect: it was made, for 2023/24 or later, for eligible intellectual property. -/
def patentBoxActive (inp : RdPatentBoxInput) : Bool :=
  inp.elected && decide (patentBoxFirstYear ≤ inp.yearStart) && inp.ipAsset.eligible

/-- s.14(5) names only corporations. -/
def losesTwoTieredRates (inp : RdPatentBoxInput) : Bool :=
  patentBoxActive inp && decide (inp.entity = .corporation)

/-- Tax on s.14 profits in cents times `bpsDenominator`, before rounding (Schedules 8, 8A and 8B). -/
def section14Tax (entity : EntityType) (twoTiered : Bool) (profits : Nat) : Nat :=
  if twoTiered then
    min profits twoTierBandCents * halfRateBps entity +
      (profits - min profits twoTierBandCents) * standardRateBps entity
  else profits * standardRateBps entity

structure RdPatentBoxResult where
  typeBTier1Cents : Nat
  typeBExcessCents : Nat
  typeBDeductionCents : Nat
  typeBExtraCents : Nat
  typeADeductionCents : Nat
  totalDeductionCents : Nat
  patentBoxInForce : Bool
  ipQualifies : Bool
  patentBoxActive : Bool
  totalExpenditureCents : Nat
  fractionCapped : Bool
  fractionBps : Nat
  concessionaryCents : Nat
  standardRateIpCents : Nat
  totalProfitsCents : Nat
  twoTieredDisqualified : Bool
  baselineTaxCents : Nat
  effectiveTaxCents : Nat
  /-- Negative when the election costs more than it saves. -/
  savingCents : Int
  deriving Repr, DecidableEq

def evalRdPatentBox (inp : RdPatentBoxInput) : RdPatentBoxResult :=
  let active := patentBoxActive inp
  let te := inp.eligibleRdCents + inp.nonEligibleCents
  let concessionary :=
    if active then concessionaryPortionCents inp.ipProfitsCents inp.eligibleRdCents inp.nonEligibleCents else 0
  let standardIp := inp.ipProfitsCents - concessionary
  let total := inp.ipProfitsCents + inp.otherProfitsCents
  let baseline := section14Tax inp.entity inp.twoTieredOtherwiseAvailable total / bpsDenominator
  let effective :=
    if active then
      (concessionary * concessionaryRateBps +
        section14Tax inp.entity (inp.twoTieredOtherwiseAvailable && !losesTwoTieredRates inp)
          (standardIp + inp.otherProfitsCents)) / bpsDenominator
    else baseline
  {
    typeBTier1Cents := typeBTier1Cents inp.typeBCents
    typeBExcessCents := typeBExcessCents inp.typeBCents
    typeBDeductionCents := typeBDeductionCents inp.typeBCents
    typeBExtraCents := typeBTier1Cents inp.typeBCents * 2 + typeBExcessCents inp.typeBCents
    typeADeductionCents := inp.typeACents
    totalDeductionCents := inp.typeACents + typeBDeductionCents inp.typeBCents
    patentBoxInForce := decide (patentBoxFirstYear ≤ inp.yearStart)
    ipQualifies := inp.ipAsset.eligible
    patentBoxActive := active
    totalExpenditureCents := te
    fractionCapped := decide (0 < te ∧ te * 100 ≤ inp.eligibleRdCents * 130)
    fractionBps := fractionNum inp.eligibleRdCents inp.nonEligibleCents * bpsDenominator /
      fractionDen inp.eligibleRdCents inp.nonEligibleCents
    concessionaryCents := concessionary
    standardRateIpCents := standardIp
    totalProfitsCents := total
    twoTieredDisqualified := losesTwoTieredRates inp
    baselineTaxCents := baseline
    effectiveTaxCents := effective
    savingCents := (baseline : Int) - (effective : Int)
  }

/-! ## Private lemmas -/

/-- Comparing two fractions by cross-multiplication also orders their whole parts. -/
private theorem div_le_div_of_cross {a b c d : Nat} (hb : 0 < b) (hd : 0 < d) (h : a * d ≤ c * b) :
    a / b ≤ c / d := by
  rw [Nat.le_div_iff_mul_le hd]
  apply Nat.le_of_mul_le_mul_right _ hb
  calc a / b * d * b = a / b * b * d := by rw [Nat.mul_right_comm]
    _ ≤ a * d := Nat.mul_le_mul_right d (Nat.div_mul_le_self a b)
    _ ≤ c * b := h

private theorem fraction_le_one (ee ne : Nat) : fractionNum ee ne ≤ fractionDen ee ne :=
  Nat.min_le_left _ _

private theorem concessionary_le (profits ee ne : Nat) :
    concessionaryPortionCents profits ee ne ≤ profits :=
  Nat.div_le_of_le_mul (by
    rw [Nat.mul_comm (fractionDen ee ne)]
    exact Nat.mul_le_mul_left profits (fraction_le_one ee ne))

/-- More eligible and no more non-eligible expenditure never lowers the R&D fraction. -/
private theorem fraction_cross {e1 e2 n1 n2 : Nat} (he : e1 ≤ e2) (hn : n2 ≤ n1) :
    fractionNum e1 n1 * fractionDen e2 n2 ≤ fractionNum e2 n2 * fractionDen e1 n1 := by
  have hx : e1 * n2 ≤ e2 * n1 := Nat.mul_le_mul he hn
  have hUplift : e1 * 130 * ((e2 + n2) * 100) ≤ e2 * 130 * ((e1 + n1) * 100) := by
    have e : e1 * 130 * ((e2 + n2) * 100) = 13000 * (e1 * e2 + e1 * n2) := by
      rw [← Nat.mul_add]; simp only [Nat.mul_comm, Nat.mul_left_comm, Nat.mul_assoc]
    have f : e2 * 130 * ((e1 + n1) * 100) = 13000 * (e1 * e2 + e2 * n1) := by
      rw [Nat.mul_comm e1 e2, ← Nat.mul_add]; simp only [Nat.mul_comm, Nat.mul_left_comm, Nat.mul_assoc]
    rw [e, f]
    omega
  unfold fractionNum fractionDen
  rcases Nat.le_total ((e2 + n2) * 100) (e2 * 130) with h2 | h2
  · rw [Nat.min_eq_left h2, Nat.mul_comm ((e2 + n2) * 100)]
    exact Nat.mul_le_mul_right _ (Nat.min_le_left _ _)
  · rw [Nat.min_eq_right h2]
    exact Nat.le_trans (Nat.mul_le_mul_right _ (Nat.min_le_right _ _)) hUplift

private theorem scaled_fraction_monotone (scale : Nat) {e1 e2 n1 n2 : Nat} (he : e1 ≤ e2) (hn : n2 ≤ n1) :
    scale * fractionNum e1 n1 / fractionDen e1 n1 ≤ scale * fractionNum e2 n2 / fractionDen e2 n2 := by
  rcases Nat.eq_zero_or_pos e1 with h0 | h1
  · have : fractionNum e1 n1 = 0 := by simp [fractionNum, h0]
    rw [this, Nat.mul_zero, Nat.zero_div]
    exact Nat.zero_le _
  · refine div_le_div_of_cross (by unfold fractionDen; omega) (by unfold fractionDen; omega) ?_
    rw [Nat.mul_assoc, Nat.mul_assoc]
    exact Nat.mul_le_mul_left scale (fraction_cross he hn)

private theorem active_of_expenditure (inp : RdPatentBoxInput) (ee ne : Nat) :
    patentBoxActive { inp with eligibleRdCents := ee, nonEligibleCents := ne } = patentBoxActive inp := rfl

private theorem exclusion_of_expenditure (inp : RdPatentBoxInput) (ee ne : Nat) :
    losesTwoTieredRates { inp with eligibleRdCents := ee, nonEligibleCents := ne } = losesTwoTieredRates inp :=
  rfl

/-- Moving profits from any s.14 rate to 5% never raises the tax: the lowest s.14 rate is 7.5%. -/
private theorem concession_tax_antitone (entity : EntityType) (twoTiered : Bool) (other : Nat)
    {profits c1 c2 : Nat} (h : c1 ≤ c2) (hMax : c2 ≤ profits) :
    (c2 * concessionaryRateBps + section14Tax entity twoTiered (profits - c2 + other)) / bpsDenominator ≤
      (c1 * concessionaryRateBps + section14Tax entity twoTiered (profits - c1 + other)) / bpsDenominator := by
  apply Nat.div_le_div_right
  cases entity <;> cases twoTiered <;>
    simp only [section14Tax, concessionaryRateBps, standardRateBps, halfRateBps, twoTierBandCents, ite_true,
      Bool.false_eq_true, ite_false] <;> omega

/-! ## Exported theorems (cited by `hk_rd_patent_box_eval`) -/

/--
  Schedule 45: more Type B expenditure never lowers the deduction, and the same amount is always deducted
  at 200% to 300% as Type B, against 100% as Type A. The reported extra deduction is exactly the part
  above the amount spent.
-/
theorem type_b_deduction_monotone_and_at_least_twice_type_a (inp : RdPatentBoxInput) {lower higher : Nat}
    (h : lower ≤ higher) :
    let r1 := evalRdPatentBox { inp with typeBCents := lower }
    let r2 := evalRdPatentBox { inp with typeBCents := higher }
    let asTypeA := evalRdPatentBox { inp with typeACents := higher }
    r1.typeBDeductionCents ≤ r2.typeBDeductionCents ∧
      r1.totalDeductionCents ≤ r2.totalDeductionCents ∧
      2 * asTypeA.typeADeductionCents ≤ r2.typeBDeductionCents ∧
      r2.typeBDeductionCents ≤ 3 * asTypeA.typeADeductionCents ∧
      r2.typeBDeductionCents = higher + r2.typeBExtraCents := by
  simp only [evalRdPatentBox, typeBDeductionCents, typeBExcessCents, typeBTier1Cents, typeBTier1CapCents]
  omega

/--
  Schedule 17FD s.12: the R&D fraction is never above 100%. The cap flag (at or above 100% before capping)
  is set exactly when eligible expenditure is positive and non-eligible expenditure is at most 30% of it.
  With no eligible expenditure the fraction is 0; the Schedule does not define it when nothing was spent.
-/
theorem rd_fraction_at_most_one_and_capped_iff_non_eligible_within_30pct (inp : RdPatentBoxInput) :
    let r := evalRdPatentBox inp
    r.fractionBps ≤ 10000 ∧
      (r.fractionCapped = true ↔
        0 < inp.eligibleRdCents ∧ 10 * inp.nonEligibleCents ≤ 3 * inp.eligibleRdCents) ∧
      (r.fractionCapped = true → r.fractionBps = 10000) ∧
      (inp.eligibleRdCents = 0 → r.fractionBps = 0 ∧ r.concessionaryCents = 0) := by
  simp only [evalRdPatentBox, decide_eq_true_eq]
  refine ⟨?_, by omega, ?_, ?_⟩
  · exact Nat.div_le_of_le_mul (Nat.mul_le_mul_right _ (fraction_le_one _ _))
  · rintro ⟨hPos, hCap⟩
    have hNum : fractionNum inp.eligibleRdCents inp.nonEligibleCents =
        fractionDen inp.eligibleRdCents inp.nonEligibleCents := Nat.min_eq_left hCap
    rw [hNum, Nat.mul_div_cancel_left _ (by unfold fractionDen; omega)]
    rfl
  · intro h0
    have hNum : fractionNum inp.eligibleRdCents inp.nonEligibleCents = 0 := by simp [fractionNum, h0]
    simp [concessionaryPortionCents, hNum]

/--
  Schedule 17FD s.10 without division: while the election has effect and something was spent, P is the
  largest whole number of cents with P x (EE + NE) at most I x 130% of EE, or all of I once the fraction
  is capped. The IP profits always split exactly into the concessionary and standard-rate parts.
-/
theorem concessionary_portion_is_exact_fraction_of_ip_profits (inp : RdPatentBoxInput) :
    let r := evalRdPatentBox inp
    let te := inp.eligibleRdCents + inp.nonEligibleCents
    r.concessionaryCents + r.standardRateIpCents = inp.ipProfitsCents ∧
      100 * (r.concessionaryCents * te) ≤ 130 * (inp.ipProfitsCents * inp.eligibleRdCents) ∧
      (r.patentBoxActive = true → r.fractionCapped = true → r.concessionaryCents = inp.ipProfitsCents) ∧
      (r.patentBoxActive = true → r.fractionCapped = false → 0 < te →
        130 * (inp.ipProfitsCents * inp.eligibleRdCents) < 100 * ((r.concessionaryCents + 1) * te)) := by
  have hLe := concessionary_le inp.ipProfitsCents inp.eligibleRdCents inp.nonEligibleCents
  simp only [evalRdPatentBox, decide_eq_true_eq, decide_eq_false_iff_not]
  refine ⟨?_, ?_, ?_, ?_⟩
  · split <;> omega
  · split
    · have h1 : concessionaryPortionCents inp.ipProfitsCents inp.eligibleRdCents inp.nonEligibleCents *
          fractionDen inp.eligibleRdCents inp.nonEligibleCents ≤
            inp.ipProfitsCents * (inp.eligibleRdCents * 130) :=
        Nat.le_trans (Nat.div_mul_le_self _ _) (Nat.mul_le_mul_left _ (Nat.min_le_right _ _))
      rw [fractionDen, ← Nat.mul_assoc, ← Nat.mul_assoc] at h1
      omega
    · simp
  · rintro hActive ⟨hPos, hCap⟩
    have hNum : fractionNum inp.eligibleRdCents inp.nonEligibleCents =
        fractionDen inp.eligibleRdCents inp.nonEligibleCents := Nat.min_eq_left hCap
    simp only [hActive, ite_true, concessionaryPortionCents, hNum]
    exact Nat.mul_div_cancel _ (by unfold fractionDen; omega)
  · intro hActive hNotCapped hPos
    have hNum : fractionNum inp.eligibleRdCents inp.nonEligibleCents = inp.eligibleRdCents * 130 :=
      Nat.min_eq_right (by omega)
    have hDen : 0 < fractionDen inp.eligibleRdCents inp.nonEligibleCents := by unfold fractionDen; omega
    have h1 := Nat.lt_mul_of_div_lt (Nat.lt_succ_self
      (concessionaryPortionCents inp.ipProfitsCents inp.eligibleRdCents inp.nonEligibleCents)) hDen
    simp only [hActive, ite_true]
    rw [hNum, fractionDen, ← Nat.mul_assoc, ← Nat.mul_assoc, Nat.succ_eq_add_one] at h1
    omega

/--
  The incentive points the right way: with more eligible and no more non-eligible expenditure, the R&D
  fraction and the concessionary portion never fall and the tax never rises.
-/
theorem more_eligible_rd_never_lowers_concession_or_raises_tax (inp : RdPatentBoxInput) {e1 e2 n1 n2 : Nat}
    (he : e1 ≤ e2) (hn : n2 ≤ n1) :
    let r1 := evalRdPatentBox { inp with eligibleRdCents := e1, nonEligibleCents := n1 }
    let r2 := evalRdPatentBox { inp with eligibleRdCents := e2, nonEligibleCents := n2 }
    r1.fractionBps ≤ r2.fractionBps ∧
      r1.concessionaryCents ≤ r2.concessionaryCents ∧
      r2.effectiveTaxCents ≤ r1.effectiveTaxCents := by
  have hPortion := scaled_fraction_monotone inp.ipProfitsCents he hn
  have hBps := scaled_fraction_monotone bpsDenominator he hn
  simp only [Nat.mul_comm bpsDenominator] at hBps
  simp only [evalRdPatentBox, active_of_expenditure, exclusion_of_expenditure]
  refine ⟨hBps, ?_⟩
  rcases Bool.eq_false_or_eq_true (patentBoxActive inp) with hActive | hActive <;>
    simp only [hActive, Bool.false_eq_true, ite_true, ite_false]
  · exact ⟨hPortion,
      concession_tax_antitone inp.entity _ inp.otherProfitsCents hPortion (concessionary_le _ _ _)⟩
  · exact ⟨Nat.le_refl _, Nat.le_refl _⟩

/--
  The concession needs an election, a year of assessment from 2023/24 and eligible intellectual property.
  Otherwise (a trademark, for example) no profits are charged at 5%, the two-tiered rates are kept, and
  the tax is the same as without Schedule 17FD.
-/
theorem no_concession_without_election_in_force_for_eligible_ip (inp : RdPatentBoxInput) :
    let r := evalRdPatentBox inp
    (r.patentBoxActive = true ↔
      inp.elected = true ∧ 2023 ≤ inp.yearStart ∧ inp.ipAsset ≠ .trademark ∧ inp.ipAsset ≠ .otherIneligible) ∧
      (r.patentBoxActive = false →
        r.concessionaryCents = 0 ∧ r.standardRateIpCents = inp.ipProfitsCents ∧
          r.twoTieredDisqualified = false ∧ r.effectiveTaxCents = r.baselineTaxCents ∧ r.savingCents = 0) := by
  refine ⟨?_, ?_⟩
  · simp only [evalRdPatentBox, patentBoxActive, Bool.and_eq_true, decide_eq_true_eq, and_assoc]
    cases inp.ipAsset <;> simp [IpAsset.eligible, patentBoxFirstYear]
  · intro h
    have h' : patentBoxActive inp = false := h
    simp [evalRdPatentBox, losesTwoTieredRates, h']

/--
  s.14(5): only a corporation with an effective election loses the two-tiered rates. Its tax is then 5% of the
  concessionary portion plus the full standard rate on all other profits, whether or not the two-tiered rates
  would otherwise be available. Anyone else pays 5% plus the ordinary s.14 tax on the other profits.
-/
theorem s14_5_excludes_two_tiered_rates_only_for_electing_corporations (inp : RdPatentBoxInput) :
    let r := evalRdPatentBox inp
    let rest := r.totalProfitsCents - r.concessionaryCents
    (r.twoTieredDisqualified = true ↔ r.patentBoxActive = true ∧ inp.entity = .corporation) ∧
      (r.twoTieredDisqualified = true →
        r.effectiveTaxCents = (r.concessionaryCents * 500 + rest * 1650) / 10000 ∧
        ∀ available : Bool,
          (evalRdPatentBox { inp with twoTieredOtherwiseAvailable := available }).effectiveTaxCents =
            r.effectiveTaxCents) ∧
      (r.patentBoxActive = true → inp.entity = .unincorporated →
        r.effectiveTaxCents =
          (r.concessionaryCents * 500 +
            section14Tax .unincorporated inp.twoTieredOtherwiseAvailable rest) / 10000) := by
  have hLe := concessionary_le inp.ipProfitsCents inp.eligibleRdCents inp.nonEligibleCents
  have hRest : inp.ipProfitsCents -
        concessionaryPortionCents inp.ipProfitsCents inp.eligibleRdCents inp.nonEligibleCents +
          inp.otherProfitsCents =
      inp.ipProfitsCents + inp.otherProfitsCents -
        concessionaryPortionCents inp.ipProfitsCents inp.eligibleRdCents inp.nonEligibleCents := by omega
  refine ⟨by simp [evalRdPatentBox, losesTwoTieredRates], ?_, ?_⟩
  · intro h
    have hLoses : losesTwoTieredRates inp = true := h
    have hBoth : patentBoxActive inp = true ∧ inp.entity = .corporation := by
      simpa [losesTwoTieredRates] using hLoses
    refine ⟨?_, ?_⟩
    · simp [evalRdPatentBox, hLoses, hBoth.1, hBoth.2, section14Tax, standardRateBps, concessionaryRateBps,
        bpsDenominator, hRest]
    · intro available
      have hA : patentBoxActive { inp with twoTieredOtherwiseAvailable := available } = true := hBoth.1
      have hL : losesTwoTieredRates { inp with twoTieredOtherwiseAvailable := available } = true := hLoses
      simp [evalRdPatentBox, hBoth.1, hLoses, hA, hL]
  · intro hActive hEntity
    have hA : patentBoxActive inp = true := hActive
    have hL : losesTwoTieredRates inp = false := by simp [losesTwoTieredRates, hEntity]
    simp [evalRdPatentBox, hA, hL, hEntity, concessionaryRateBps, bpsDenominator, hRest]

/--
  Within this model an election never costs an unincorporated business tax, nor a corporation without access to
  the two-tiered rates. For a corporation with access, the most it can cost is the benefit given up on the first
  HK$2M, HK$165,000.
-/
theorem election_costs_only_corporations_and_at_most_hk165000 (inp : RdPatentBoxInput) :
    let r := evalRdPatentBox inp
    (inp.entity = .unincorporated ∨ inp.twoTieredOtherwiseAvailable = false → 0 ≤ r.savingCents) ∧
      -16500000 ≤ r.savingCents := by
  have hLe := concessionary_le inp.ipProfitsCents inp.eligibleRdCents inp.nonEligibleCents
  simp only [evalRdPatentBox, losesTwoTieredRates, section14Tax, concessionaryRateBps, bpsDenominator,
    twoTierBandCents]
  generalize concessionaryPortionCents inp.ipProfitsCents inp.eligibleRdCents inp.nonEligibleCents = p at hLe ⊢
  have hEntity : inp.entity = .corporation ∨ inp.entity = .unincorporated := by cases inp.entity <;> simp
  rcases Bool.eq_false_or_eq_true (patentBoxActive inp) with hA | hA <;>
    rcases Bool.eq_false_or_eq_true inp.twoTieredOtherwiseAvailable with hT | hT <;>
      rcases hEntity with hE | hE <;> simp [hA, hT, hE, standardRateBps, halfRateBps] <;> omega

/-! ## CLI (`hk-rules rd-patent-box ...`) -/

def rdPatentBoxLeanTheorems : List String := [
  "HKRules.Rules.IRD.RdPatentBox.type_b_deduction_monotone_and_at_least_twice_type_a",
  "HKRules.Rules.IRD.RdPatentBox.rd_fraction_at_most_one_and_capped_iff_non_eligible_within_30pct",
  "HKRules.Rules.IRD.RdPatentBox.concessionary_portion_is_exact_fraction_of_ip_profits",
  "HKRules.Rules.IRD.RdPatentBox.more_eligible_rd_never_lowers_concession_or_raises_tax",
  "HKRules.Rules.IRD.RdPatentBox.no_concession_without_election_in_force_for_eligible_ip",
  "HKRules.Rules.IRD.RdPatentBox.s14_5_excludes_two_tiered_rates_only_for_electing_corporations",
  "HKRules.Rules.IRD.RdPatentBox.election_costs_only_corporations_and_at_most_hk165000"
]

/-- Same bounds as `MIN_YOA_START`, `MAX_YOA_START` and `MAX_CENTS_BOUND` in the Python rule. -/
private def minYear : Nat := 2018
private def maxYear : Nat := 2100
private def maxAmountCents : Nat := 10000000000000000

def parseEntity? (s : String) : Option EntityType :=
  [EntityType.corporation, .unincorporated].find? (·.toSlug == s)

def parseIpAsset? (s : String) : Option IpAsset :=
  [IpAsset.patent, .plantVarietyRight, .copyrightedSoftware, .trademark, .otherIneligible].find?
    (·.toSlug == s)

/-- ASCII digits only: `String.toNat?` alone would also accept `1_000`. -/
private def parseNatIn (label : String) (lo hi : Nat) (s : String) : Except String Nat :=
  match (if s.all Char.isDigit then s.toNat? else none) with
  | some n => if lo ≤ n ∧ n ≤ hi then .ok n else .error s!"{label} out of range ({lo}..{hi}): {s}"
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseCents (label s : String) : Except String Nat := parseNatIn label 0 maxAmountCents s

private def parseFlag (label s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

/--
  `hk-rules rd-patent-box <year_of_assessment_start> <entity_type> <type_b_cents> <type_a_cents>
  <non_qualifying_cents> <patent_box_elected 0|1> <ip_asset_type> <ip_profits_cents> <ee_cents> <ne_cents>
  <other_profits_cents> <two_tiered_otherwise_available 0|1>`.
  Malformed or out-of-range input is rejected, never defaulted. The covered-until date is in the fact file, so
  the Python tool layer applies the Tier 1 step-down after it.
-/
def evalRdPatentBoxCli
    (yearStr entityStr typeBStr typeAStr nonQualStr electedStr assetStr ipProfitsStr eeStr neStr otherStr
      twoTierStr : String) : Except String String := do
  let year ← parseNatIn "year_of_assessment_start" minYear maxYear yearStr
  let some entity := parseEntity? entityStr
    | throw s!"Unsupported entity_type: {entityStr}"
  let some asset := parseIpAsset? assetStr
    | throw s!"Unsupported ip_asset_type: {assetStr}"
  let inp : RdPatentBoxInput := {
    yearStart := year
    entity := entity
    typeBCents := ← parseCents "type_b_hk_direct_or_dlri_rd_cents" typeBStr
    typeACents := ← parseCents "type_a_other_qualifying_rd_cents" typeAStr
    nonQualifyingCents := ← parseCents "non_qualifying_or_subsidised_rd_cents" nonQualStr
    elected := ← parseFlag "patent_box_elected" electedStr
    ipAsset := asset
    ipProfitsCents := ← parseCents "eligible_ip_assessable_profits_cents" ipProfitsStr
    eligibleRdCents := ← parseCents "nexus_eligible_rd_expenditure_cents" eeStr
    nonEligibleCents := ← parseCents "nexus_non_eligible_expenditure_cents" neStr
    otherProfitsCents := ← parseCents "other_non_ip_assessable_profits_cents" otherStr
    twoTieredOtherwiseAvailable := ← parseFlag "two_tiered_otherwise_available" twoTierStr
  }
  let r := evalRdPatentBox inp
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr "ird.cap112.sch45_rd_and_sch17fd_patent_box"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("year_of_assessment_start", jNat year),
    ("entity_type", jStr entity.toSlug),
    ("standard_tax_rate_bps", jNat (standardRateBps entity)),
    ("two_tiered_half_rate_bps", jNat (halfRateBps entity)),
    ("patent_box_concessionary_rate_bps", jNat concessionaryRateBps),
    ("type_b_tier1_cents", jNat r.typeBTier1Cents),
    ("type_b_excess_cents", jNat r.typeBExcessCents),
    ("type_b_deduction_cents", jNat r.typeBDeductionCents),
    ("type_b_extra_super_deduction_cents", jNat r.typeBExtraCents),
    ("type_a_deduction_cents", jNat r.typeADeductionCents),
    ("non_qualifying_excluded_rd_cents", jNat inp.nonQualifyingCents),
    ("total_sch45_rd_deduction_cents", jNat r.totalDeductionCents),
    ("yoa_patent_box_in_force", jBool r.patentBoxInForce),
    ("ip_asset_type", jStr asset.toSlug),
    ("ip_asset_qualifies", jBool r.ipQualifies),
    ("trademark_or_ineligible_ip_excluded", jBool (!r.ipQualifies)),
    ("patent_box_elected", jBool inp.elected),
    ("patent_box_active", jBool r.patentBoxActive),
    ("nexus_total_expenditure_cents", jNat r.totalExpenditureCents),
    ("nexus_uplift_capped_at_100pct", jBool r.fractionCapped),
    ("nexus_ratio_bps", jNat r.fractionBps),
    ("concessionary_ip_profits_cents", jNat r.concessionaryCents),
    ("standard_rate_ip_profits_cents", jNat r.standardRateIpCents),
    ("total_assessable_profits_cents", jNat r.totalProfitsCents),
    ("two_tiered_disqualified_by_s14_5", jBool r.twoTieredDisqualified),
    ("baseline_no_patent_box_tax_cents", jNat r.baselineTaxCents),
    ("effective_profits_tax_cents", jNat r.effectiveTaxCents),
    ("patent_box_net_tax_saving_vs_baseline_cents", toString r.savingCents),
    ("lean_theorems", jArr (rdPatentBoxLeanTheorems.map jStr))
  ]

private def runRdPatentBoxCli (args : List String) : IO UInt32 := do
  match args with
  | [year, entity, typeB, typeA, nonQual, elected, asset, ipProfits, ee, ne, other, twoTier] =>
    match evalRdPatentBoxCli year entity typeB typeA nonQual elected asset ipProfits ee ne other twoTier with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules rd-patent-box <year_of_assessment_start> <entity_type> <type_b_cents> <type_a_cents> <non_qualifying_cents> <patent_box_elected 0|1> <ip_asset_type> <ip_profits_cents> <ee_cents> <ne_cents> <other_profits_cents> <two_tiered_otherwise_available 0|1>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("rd-patent-box", runRdPatentBoxCli)
]

end HKRules.Rules.IRD.RdPatentBox
