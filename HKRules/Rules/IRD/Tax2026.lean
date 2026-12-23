/-
  HKRules.Rules.IRD.Tax2026
  Clean-room formalization of published Hong Kong Inland Revenue Department (IRD)
  2025/26 & 2026/27 Salaries Tax and Two-Tiered Profits Tax rate tables, plus
  Cap. 112 s.26O / s.26S shared HK$60,000 QDAP + TVC deduction cap, s.10(2)
  married-couple joint vs. separate Salaries Tax election optimality, and
  s.12B(2)(b) unabsorbed-deduction joint aggregation.
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.IRD.Tax2026

open HKRules.Kernel.Money

def mpfAnnualDeductionCapCents : Nat := 1800000
def qdapTvcSharedCapCents : Nat := 6000000
def basicAllowance2025Cents : Nat := 13200000
def marriedAllowance2025Cents : Nat := 26400000
def basicAllowance2026Cents : Nat := 14500000
def marriedAllowance2026Cents : Nat := 29000000
def sB1 : Nat := 5000000
def sB2 : Nat := 10000000
def sB3 : Nat := 15000000
def sB4 : Nat := 20000000
def corpCap : Nat := 200000000
def halfCorpCap : Nat := 100000000
def baseCorpTax : Nat := 16500000

def evalSalariesProgressiveCents (nci : Nat) : Nat :=
  if nci ≤ sB1 then
    (nci * 2) / 100
  else if nci ≤ sB2 then
    100000 + ((nci - sB1) * 6) / 100
  else if nci ≤ sB3 then
    400000 + ((nci - sB2) * 10) / 100
  else if nci ≤ sB4 then
    900000 + ((nci - sB3) * 14) / 100
  else
    1600000 + ((nci - sB4) * 17) / 100

def evalSalariesStandardCents (netIncome : Nat) : Nat :=
  if netIncome ≤ 500000000 then
    (netIncome * 15) / 100
  else
    75000000 + ((netIncome - 500000000) * 16) / 100

def evalSalariesTaxPayableCents (grossIncomeCents mpfPaidCents otherDeductionsCents allowancesCents : Nat) :
    Nat × Nat × Nat :=
  let mpfDed := if mpfPaidCents ≤ mpfAnnualDeductionCapCents then mpfPaidCents else mpfAnnualDeductionCapCents
  let netIncome := grossIncomeCents - (mpfDed + otherDeductionsCents)
  let nci := netIncome - allowancesCents
  let prog := evalSalariesProgressiveCents nci
  let std := evalSalariesStandardCents netIncome
  let chosen := if prog ≤ std then prog else std
  (chosen, prog, std)

def evalCorpProfitsTaxCents (assessableProfitsCents : Nat) (twoTierElected : Bool := true) : Nat :=
  if !twoTierElected then
    (assessableProfitsCents * 165) / 1000
  else if assessableProfitsCents ≤ corpCap then
    (assessableProfitsCents * 825) / 10000
  else
    baseCorpTax + ((assessableProfitsCents - corpCap) * 165) / 1000

/-- Cap. 112 s.26O / s.26S aggregate per-taxpayer HK$60,000 deduction ceiling across QDAP + TVC. -/
def evalCappedQdapTvcCents (qdapCents tvcCents : Nat) : Nat :=
  let raw := qdapCents + tvcCents
  if raw ≤ qdapTvcSharedCapCents then raw else qdapTvcSharedCapCents

structure SpouseSalariesProfile where
  grossIncomeCents : Nat
  mpfPaidCents : Nat := 0
  qdapCents : Nat := 0
  tvcCents : Nat := 0
  otherDeductionsCents : Nat := 0
  extraAllowancesCents : Nat := 0
  deriving Repr, DecidableEq

structure MarriedSalariesElectionResult where
  spouse1CappedQdapTvcCents : Nat
  spouse2CappedQdapTvcCents : Nat
  spouse1SeparateTaxCents : Nat
  spouse2SeparateTaxCents : Nat
  separateTotalTaxCents : Nat
  jointNetIncomeCents : Nat
  jointProgressiveTaxCents : Nat
  jointStandardTaxCents : Nat
  jointTotalTaxCents : Nat
  optimalTaxCents : Nat
  jointAssessmentRecommended : Bool
  electionSavingsCents : Nat
  deriving Repr, DecidableEq

/-- Total allowable deductions per spouse: MPF (`HK$18,000` cap), shared `QDAP + TVC` (`HK$60,000` cap), and other deductions. -/
def evalSpouseDeductionsCents (p : SpouseSalariesProfile) : Nat :=
  let mpfDed := if p.mpfPaidCents ≤ mpfAnnualDeductionCapCents then p.mpfPaidCents else mpfAnnualDeductionCapCents
  let qdapTvcDed := evalCappedQdapTvcCents p.qdapCents p.tvcCents
  mpfDed + qdapTvcDed + p.otherDeductionsCents

/-- Net income after mandatory MPF (`HK$18,000` cap), shared `QDAP + TVC` (`HK$60,000` cap), and other deductions. -/
def evalSpouseNetIncomeCents (p : SpouseSalariesProfile) : Nat :=
  p.grossIncomeCents - evalSpouseDeductionsCents p

/--
  Compare Cap. 112 s.10(1) separate taxation vs. s.10(2) / s.12B(2)(b) married joint assessment election,
  parameterized by the year-of-assessment `basicAllowanceCents` (`13,200,000` for `2025/26`;
  `14,500,000` for `2026/27`; married allowance = `2 * basicAllowanceCents`).
  Under Cap. 112 s.12B(2)(b), joint net income aggregates both spouses' assessable incomes before
  subtracting combined deductions so unabsorbed deductions of one spouse offset the other's income.
  Under separate taxation (Cap. 112 s.29(1)(b), YA 2018/19+) the earning spouse claims the married
  person's allowance when the other spouse has no salaries income and did not elect personal
  assessment separately (`spouseSeparatePA = false`).
-/
def evalMarriedSalariesElection
    (basicAllowanceCents : Nat) (s1 s2 : SpouseSalariesProfile) (spouseSeparatePA : Bool := false) :
    MarriedSalariesElectionResult :=
  let q1 := evalCappedQdapTvcCents s1.qdapCents s1.tvcCents
  let q2 := evalCappedQdapTvcCents s2.qdapCents s2.tvcCents
  let d1 := evalSpouseDeductionsCents s1
  let d2 := evalSpouseDeductionsCents s2
  let net1 := s1.grossIncomeCents - d1
  let net2 := s2.grossIncomeCents - d2
  let marriedAllowanceCents := 2 * basicAllowanceCents
  let s1MarriedAlone := s2.grossIncomeCents == 0 && s1.grossIncomeCents != 0 && !spouseSeparatePA
  let s2MarriedAlone := s1.grossIncomeCents == 0 && s2.grossIncomeCents != 0 && !spouseSeparatePA
  let allow1 := (if s1MarriedAlone then marriedAllowanceCents else basicAllowanceCents) + s1.extraAllowancesCents
  let allow2 := (if s2MarriedAlone then marriedAllowanceCents else basicAllowanceCents) + s2.extraAllowancesCents
  let prog1 := evalSalariesProgressiveCents (net1 - allow1)
  let std1 := evalSalariesStandardCents net1
  let tax1 := if prog1 ≤ std1 then prog1 else std1
  let prog2 := evalSalariesProgressiveCents (net2 - allow2)
  let std2 := evalSalariesStandardCents net2
  let tax2 := if prog2 ≤ std2 then prog2 else std2
  let sepTotal := tax1 + tax2
  let jointNet := (s1.grossIncomeCents + s2.grossIncomeCents) - (d1 + d2)
  let jointAllow := marriedAllowanceCents + s1.extraAllowancesCents + s2.extraAllowancesCents
  let jointProg := evalSalariesProgressiveCents (jointNet - jointAllow)
  let jointStd := evalSalariesStandardCents jointNet
  let jointTotal := if jointProg ≤ jointStd then jointProg else jointStd
  let useJoint := decide (jointTotal < sepTotal)
  let optTax := if jointTotal < sepTotal then jointTotal else sepTotal
  let savings := if jointTotal < sepTotal then sepTotal - jointTotal else jointTotal - sepTotal
  {
    spouse1CappedQdapTvcCents := q1
    spouse2CappedQdapTvcCents := q2
    spouse1SeparateTaxCents := tax1
    spouse2SeparateTaxCents := tax2
    separateTotalTaxCents := sepTotal
    jointNetIncomeCents := jointNet
    jointProgressiveTaxCents := jointProg
    jointStandardTaxCents := jointStd
    jointTotalTaxCents := jointTotal
    optimalTaxCents := optTax
    jointAssessmentRecommended := useJoint
    electionSavingsCents := savings
  }

private theorem min_le_right_nat (a b : Nat) : (if a ≤ b then a else b) ≤ b := by
  by_cases h : a ≤ b
  · simp [h]
  · simp [h]

theorem salaries_tax_never_exceeds_standard_rate (g m d a : Nat) :
    (evalSalariesTaxPayableCents g m d a).1 ≤ (evalSalariesTaxPayableCents g m d a).2.2 := by
  unfold evalSalariesTaxPayableCents
  exact min_le_right_nat _ _

private theorem mono_of_step_tax (f : Nat → Nat) (hStep : ∀ n : Nat, f n ≤ f (n + 1)) :
    ∀ {a b : Nat}, a ≤ b → f a ≤ f b := by
  intro a b hab
  induction b with
  | zero =>
    have ha : a = 0 := Nat.eq_zero_of_le_zero hab
    subst ha
    exact Nat.le_refl (f 0)
  | succ k ih =>
    cases Nat.eq_or_lt_of_le hab with
    | inl heq =>
      subst heq
      exact Nat.le_refl (f (k + 1))
    | inr hlt =>
      exact Nat.le_trans (ih (Nat.le_of_lt_succ hlt)) (hStep k)

private theorem eq_of_le_not_succ_le {n B : Nat} (h1 : n ≤ B) (h2 : ¬(n + 1 ≤ B)) : n = B :=
  Nat.le_antisymm h1 (Nat.le_of_lt_succ (Nat.lt_of_not_ge h2))

private theorem add_mul_div_mono {base sub k d n : Nat} :
    base + ((n - sub) * k) / d ≤ base + ((n + 1 - sub) * k) / d := by
  have hSub : n - sub ≤ n + 1 - sub := Nat.sub_le_sub_right (Nat.le_succ n) sub
  have hMul : (n - sub) * k ≤ (n + 1 - sub) * k := Nat.mul_le_mul_right k hSub
  exact Nat.add_le_add_left (Nat.div_le_div_right hMul) base

private theorem salaries_prog_step (n : Nat) :
    evalSalariesProgressiveCents n ≤ evalSalariesProgressiveCents (n + 1) := by
  by_cases h1 : n ≤ sB1
  · by_cases h1' : n + 1 ≤ sB1
    · simp only [evalSalariesProgressiveCents, h1, h1', ↓reduceIte]
      exact Nat.div_le_div_right (Nat.mul_le_mul_right 2 (Nat.le_succ n))
    · have hn := eq_of_le_not_succ_le h1 h1'
      subst hn; decide
  · have h1' : ¬(n + 1 ≤ sB1) := fun hc => h1 (Nat.le_trans (Nat.le_succ n) hc)
    by_cases h2 : n ≤ sB2
    · by_cases h2' : n + 1 ≤ sB2
      · simp only [evalSalariesProgressiveCents, h1, h1', h2, h2', ↓reduceIte]; exact add_mul_div_mono
      · have hn := eq_of_le_not_succ_le h2 h2'
        subst hn; decide
    · have h2' : ¬(n + 1 ≤ sB2) := fun hc => h2 (Nat.le_trans (Nat.le_succ n) hc)
      by_cases h3 : n ≤ sB3
      · by_cases h3' : n + 1 ≤ sB3
        · simp only [evalSalariesProgressiveCents, h1, h1', h2, h2', h3, h3', ↓reduceIte]; exact add_mul_div_mono
        · have hn := eq_of_le_not_succ_le h3 h3'
          subst hn; decide
      · have h3' : ¬(n + 1 ≤ sB3) := fun hc => h3 (Nat.le_trans (Nat.le_succ n) hc)
        by_cases h4 : n ≤ sB4
        · by_cases h4' : n + 1 ≤ sB4
          · simp only [evalSalariesProgressiveCents, h1, h1', h2, h2', h3, h3', h4, h4', ↓reduceIte]; exact add_mul_div_mono
          · have hn := eq_of_le_not_succ_le h4 h4'
            subst hn; decide
        · have h4' : ¬(n + 1 ≤ sB4) := fun hc => h4 (Nat.le_trans (Nat.le_succ n) hc)
          simp only [evalSalariesProgressiveCents, h1, h1', h2, h2', h3, h3', h4, h4', ↓reduceIte]; exact add_mul_div_mono

theorem salaries_progressive_monotone {a b : Nat} (h : a ≤ b) :
    evalSalariesProgressiveCents a ≤ evalSalariesProgressiveCents b :=
  mono_of_step_tax evalSalariesProgressiveCents salaries_prog_step h

theorem corp_profits_two_tier_le_flat (p : Nat) :
    evalCorpProfitsTaxCents p true ≤ evalCorpProfitsTaxCents p false := by
  by_cases hCap : p ≤ corpCap
  · simp [evalCorpProfitsTaxCents, hCap]
    have hMul : p * 825 ≤ p * (165 * 10) := Nat.mul_le_mul_left p (by decide)
    rw [← Nat.mul_assoc] at hMul
    have hDiv := Nat.div_le_div_right (c := 10000) hMul
    have h10 : (10000 : Nat) = 1000 * 10 := by decide
    rw [h10, Nat.mul_div_mul_right _ _ (by decide)] at hDiv
    exact hDiv
  · simp [evalCorpProfitsTaxCents, hCap]
    have hp : corpCap ≤ p := Nat.le_of_not_ge hCap
    have h1 : baseCorpTax + ((p - corpCap) * 165) / 1000 = (1000 * baseCorpTax + (p - corpCap) * 165) / 1000 := by
      rw [Nat.mul_add_div (by decide : 1000 > 0)]
    rw [h1]
    apply Nat.div_le_div_right
    have h2 : 1000 * baseCorpTax = halfCorpCap * 165 := by decide
    rw [h2, ← Nat.add_mul]
    apply Nat.mul_le_mul_right
    have h3 : halfCorpCap + (p - corpCap) ≤ corpCap + (p - corpCap) :=
      Nat.add_le_add_right (by decide : halfCorpCap ≤ corpCap) _
    rw [Nat.add_sub_of_le hp] at h3
    exact h3

/-- Shared `HK$60,000` `QDAP + TVC` cap-preservation and raw-sum upper bound theorem. -/
theorem qdap_tvc_shared_cap_bounded (qdapCents tvcCents : Nat) :
    evalCappedQdapTvcCents qdapCents tvcCents ≤ qdapTvcSharedCapCents ∧
      evalCappedQdapTvcCents qdapCents tvcCents ≤ qdapCents + tvcCents := by
  unfold evalCappedQdapTvcCents
  dsimp
  by_cases h : qdapCents + tvcCents ≤ qdapTvcSharedCapCents
  · simp [h]
  · simp [h]; omega

/-- Monotonicity of the shared `QDAP + TVC` deduction in both components. -/
theorem qdap_tvc_shared_cap_monotone {q1 q2 t1 t2 : Nat} (hq : q1 ≤ q2) (ht : t1 ≤ t2) :
    evalCappedQdapTvcCents q1 t1 ≤ evalCappedQdapTvcCents q2 t2 := by
  unfold evalCappedQdapTvcCents
  dsimp
  by_cases h1 : q1 + t1 ≤ qdapTvcSharedCapCents <;>
    by_cases h2 : q2 + t2 ≤ qdapTvcSharedCapCents
  · simp [h1, h2]; omega
  · simp [h1, h2]
  · exfalso; omega
  · simp [h1, h2]

/-- Two-spouse aggregate `QDAP + TVC` ceiling (`<= HK$120,000` across both spouses). -/
theorem married_couple_combined_qdap_tvc_le_120k (q1 t1 q2 t2 : Nat) :
    evalCappedQdapTvcCents q1 t1 + evalCappedQdapTvcCents q2 t2 ≤ 2 * qdapTvcSharedCapCents := by
  have h1 := (qdap_tvc_shared_cap_bounded q1 t1).1
  have h2 := (qdap_tvc_shared_cap_bounded q2 t2).1
  omega

/--
  Cap. 112 s.10(3) married election optimality theorem:
  Selecting the recommended joint vs. separate Salaries Tax assessment never exceeds
  separate taxation (preventing joint-assessment backfire when both spouses earn full incomes)
  and never exceeds joint taxation.
-/
private theorem min_lt_bounds (j s : Nat) :
    (if j < s then j else s) ≤ s ∧ (if j < s then j else s) ≤ j := by
  by_cases h : j < s
  · simp only [h, ↓reduceIte]; omega
  · simp only [h, ↓reduceIte]; omega

theorem optimal_joint_or_separate_le_separate
    (basicAllowanceCents : Nat) (s1 s2 : SpouseSalariesProfile) (spouseSeparatePA : Bool) :
    let r := evalMarriedSalariesElection basicAllowanceCents s1 s2 spouseSeparatePA
    r.optimalTaxCents ≤ r.separateTotalTaxCents ∧
      r.optimalTaxCents ≤ r.jointTotalTaxCents := by
  unfold evalMarriedSalariesElection
  exact min_lt_bounds _ _

private theorem nat_sub_add_le (g1 g2 d1 d2 : Nat) :
    (g1 + g2) - (d1 + d2) ≤ (g1 - d1) + (g2 - d2) := by
  by_cases h1 : d1 ≤ g1 <;> by_cases h2 : d2 ≤ g2 <;> omega

/--
  Cap. 112 s.12B(2)(b) unabsorbed-deduction aggregation theorem:
  Aggregating both spouses' assessable incomes before subtracting total deductions yields
  joint net income no greater than summing separately floored net incomes for any
  year-of-assessment `basicAllowanceCents`.
-/
theorem joint_net_le_sum_separate_nets
    (basicAllowanceCents : Nat) (s1 s2 : SpouseSalariesProfile) (spouseSeparatePA : Bool) :
    (evalMarriedSalariesElection basicAllowanceCents s1 s2 spouseSeparatePA).jointNetIncomeCents ≤
      evalSpouseNetIncomeCents s1 + evalSpouseNetIncomeCents s2 := by
  unfold evalMarriedSalariesElection evalSpouseNetIncomeCents
  dsimp only
  exact nat_sub_add_le s1.grossIncomeCents s2.grossIncomeCents
    (evalSpouseDeductionsCents s1) (evalSpouseDeductionsCents s2)

/--
  Issue #106 repro (YA 2026/27): a single-earner couple (HK$600,000 / HK$0) pays the same tax under
  separate taxation (married person's allowance) as under joint assessment, so joint assessment is not
  recommended; if the non-earning spouse elects personal assessment separately, joint assessment saves
  HK$24,650.
-/
theorem single_earner_separate_married_allowance_example :
    let s1 : SpouseSalariesProfile := { grossIncomeCents := 60000000 }
    let s2 : SpouseSalariesProfile := { grossIncomeCents := 0 }
    (evalMarriedSalariesElection basicAllowance2026Cents s1 s2).separateTotalTaxCents = 3470000 ∧
      (evalMarriedSalariesElection basicAllowance2026Cents s1 s2).jointAssessmentRecommended = false ∧
      (evalMarriedSalariesElection basicAllowance2026Cents s1 s2).electionSavingsCents = 0 ∧
      (evalMarriedSalariesElection basicAllowance2026Cents s1 s2 true).electionSavingsCents = 2465000 := by
  decide

/-- YA 2025/26 one-off 100% tax reduction, maximum HK$3,000 per case (gov.hk salaries tax rates page). -/
def taxReduction2025MaxPerCaseCents : Nat := 300000

/-- 100% one-off reduction of a single tax bill (case), capped at `maxPerCaseCents`. -/
def evalOneOffReductionCents (taxCents maxPerCaseCents : Nat) : Nat :=
  if taxCents ≤ maxPerCaseCents then taxCents else maxPerCaseCents

/--
  Maximum one-off reduction per case for a year of assessment: HK$3,000 for `2025/26`, none for
  `2026/27` (`none` for any other year, so callers fail closed).
-/
def taxReductionMaxPerCaseForYear? (year : String) : Option Nat :=
  match year with
  | "2025/26" => some taxReduction2025MaxPerCaseCents
  | "2026/27" => some 0
  | _ => none

/-- Final tax of a single case after the one-off reduction. -/
def evalTaxAfterReductionCents (taxCents maxPerCaseCents : Nat) : Nat :=
  taxCents - evalOneOffReductionCents taxCents maxPerCaseCents

/--
  The one-off reduction never exceeds its per-case maximum, the reduction and the final tax add
  back to the assessed tax, and a higher assessed tax never gives a lower final tax.
-/
theorem one_off_reduction_capped_and_final_tax_monotone
    (maxPerCaseCents : Nat) {a b : Nat} (h : a ≤ b) :
    evalOneOffReductionCents a maxPerCaseCents ≤ maxPerCaseCents ∧
      evalTaxAfterReductionCents a maxPerCaseCents + evalOneOffReductionCents a maxPerCaseCents = a ∧
      evalTaxAfterReductionCents a maxPerCaseCents ≤ evalTaxAfterReductionCents b maxPerCaseCents := by
  unfold evalTaxAfterReductionCents evalOneOffReductionCents
  split <;> split <;> omega

structure ReducedMarriedSalariesElectionResult where
  base : MarriedSalariesElectionResult
  spouse1TaxReductionCents : Nat
  spouse2TaxReductionCents : Nat
  jointTaxReductionCents : Nat
  separateTotalTaxPayableCents : Nat
  jointTotalTaxPayableCents : Nat
  optimalTaxCents : Nat
  jointAssessmentRecommended : Bool
  electionSavingsCents : Nat
  taxReductionCents : Nat
  deriving Repr, DecidableEq

/--
  Married election after a one-off 100% tax reduction capped at `maxPerCaseCents` per case:
  one case per spouse under separate assessment, a single case for the couple under joint
  assessment (`maxPerCaseCents = 0` reproduces `evalMarriedSalariesElection`).
-/
def evalMarriedSalariesElectionReduced
    (basicAllowanceCents maxPerCaseCents : Nat) (s1 s2 : SpouseSalariesProfile)
    (spouseSeparatePA : Bool := false) : ReducedMarriedSalariesElectionResult :=
  let r := evalMarriedSalariesElection basicAllowanceCents s1 s2 spouseSeparatePA
  let red1 := evalOneOffReductionCents r.spouse1SeparateTaxCents maxPerCaseCents
  let red2 := evalOneOffReductionCents r.spouse2SeparateTaxCents maxPerCaseCents
  let redJ := evalOneOffReductionCents r.jointTotalTaxCents maxPerCaseCents
  let sepPay := (r.spouse1SeparateTaxCents - red1) + (r.spouse2SeparateTaxCents - red2)
  let jointPay := r.jointTotalTaxCents - redJ
  {
    base := r
    spouse1TaxReductionCents := red1
    spouse2TaxReductionCents := red2
    jointTaxReductionCents := redJ
    separateTotalTaxPayableCents := sepPay
    jointTotalTaxPayableCents := jointPay
    optimalTaxCents := if jointPay < sepPay then jointPay else sepPay
    jointAssessmentRecommended := decide (jointPay < sepPay)
    electionSavingsCents := if jointPay < sepPay then sepPay - jointPay else jointPay - sepPay
    taxReductionCents := if jointPay < sepPay then redJ else red1 + red2
  }

/--
  After the one-off reduction, the recommended assessment never exceeds either the separate or the
  joint tax payable.
-/
theorem reduced_optimal_le_reduced_separate_and_joint
    (basicAllowanceCents maxPerCaseCents : Nat) (s1 s2 : SpouseSalariesProfile) (spouseSeparatePA : Bool) :
    let r := evalMarriedSalariesElectionReduced basicAllowanceCents maxPerCaseCents s1 s2 spouseSeparatePA
    r.optimalTaxCents ≤ r.separateTotalTaxPayableCents ∧
      r.optimalTaxCents ≤ r.jointTotalTaxPayableCents := by
  unfold evalMarriedSalariesElectionReduced
  exact min_lt_bounds _ _

end HKRules.Rules.IRD.Tax2026
