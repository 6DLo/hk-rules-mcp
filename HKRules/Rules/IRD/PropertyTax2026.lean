/-
  HKRules.Rules.IRD.PropertyTax2026
  Clean-room formalization of Hong Kong Inland Revenue Ordinance (Cap. 112)
  Part 2 (ss.5, 5B) standalone Property Tax (15% flat rate on 80% Net Assessable Value
  after irrecoverable rent and owner-paid rates, zero mortgage-interest deduction) vs.
  Part 7 (s.42(1) proviso) Personal Assessment election (YoA 2025/26 & YoA 2026/27;
  let-property mortgage interest clamped to that property's NAV, personal allowances,
  and Schedule 2 progressive bands vs. Schedule 1 two-tiered 15% / 16% standard rate
  above HK$5,000,000). The YA 2025/26 one-off 100% reduction (maximum HK$3,000 per case)
  applies to Salaries Tax and to tax under Personal Assessment, never to Property Tax.
-/

import HKRules.Kernel.Money
import HKRules.Kernel.Json
import HKRules.Rules.IRD.Tax2026

namespace HKRules.Rules.IRD.PropertyTax2026

open HKRules.Kernel.Money
open HKRules.Kernel.Json
open HKRules.Rules.IRD.Tax2026

/-- Canonical rule identifier matching `eval_property_tax` in `hk_rules_mcp/engine.py`. -/
def propertyTaxRuleId : String := "ird.property_tax.vs_pa_2026"

/-- Verification tier emitted by the Lean 4 proved engine. -/
def propertyTaxVerificationTier : String := "tier3_lean4_proved"

/-- Cap. 112 s.5B(1)(c) statutory repairs and outgoings allowance percentage (`20%`). -/
def statutoryRepairsAllowancePct : Nat := 20

/-- Cap. 112 s.5(1) / Schedule 1 standalone Property Tax flat rate (`15%`). -/
def propertyTaxFlatRatePct : Nat := 15

/-- Cap. 112 Schedule 1 two-tiered standard-rate threshold (`HK$5,000,000` = `500,000,000` cents). -/
def standardRateTwoTierThresholdCents : Cents := 500000000

/-- Exported Lean 4 theorem names embedded in proof-carrying JSON receipts. -/
def propertyTaxLeanTheorems : List String := [
  "HKRules.Rules.IRD.PropertyTax2026.s42_1_pa_mortgage_interest_clamped_to_nav",
  "HKRules.Rules.IRD.PropertyTax2026.property_vs_pa_recommended_election_optimal",
  "HKRules.Rules.IRD.PropertyTax2026.s5b_nav_and_standalone_property_tax_monotone",
  "HKRules.Rules.IRD.PropertyTax2026.high_earner_5m_standard_rate_separate_dominates_zero_interest",
  "HKRules.Rules.IRD.Tax2026.one_off_reduction_capped_and_final_tax_monotone"
]

/-- Supported Years of Assessment for Cap. 112 Property Tax vs. Personal Assessment (`2025/26`, `2026/27`). -/
inductive PropertyTaxYoa where
  | yoa2025_26
  | yoa2026_27
  deriving Repr, DecidableEq

/-- Canonical wire string (`"2025/26"` or `"2026/27"`). -/
def PropertyTaxYoa.toSlug : PropertyTaxYoa → String
  | .yoa2025_26 => "2025/26"
  | .yoa2026_27 => "2026/27"

/-- Default Schedule 4 basic personal allowance (`HK$132,000` in `2025/26`; `HK$145,000` in `2026/27`). -/
def PropertyTaxYoa.defaultBasicAllowanceCents : PropertyTaxYoa → Cents
  | .yoa2025_26 => basicAllowance2025Cents
  | .yoa2026_27 => basicAllowance2026Cents

/-- One-off reduction maximum per case (`HK$3,000` in `2025/26`; none in `2026/27`). -/
def PropertyTaxYoa.taxReductionMaxPerCaseCents : PropertyTaxYoa → Cents
  | .yoa2025_26 => taxReduction2025MaxPerCaseCents
  | .yoa2026_27 => 0

/-- Parse `"2025/26"` or `"2026/27"` into `Option PropertyTaxYoa`. -/
def parsePropertyTaxYoa (s : String) : Option PropertyTaxYoa :=
  match s.trimAscii.toString with
  | "2025/26" => some .yoa2025_26
  | "2026/27" => some .yoa2026_27
  | _ => none

/-- Recommended assessment route (`personal_assessment` vs. `separate_assessments`). -/
inductive PropertyTaxElection where
  | personalAssessment
  | separateAssessments
  deriving Repr, DecidableEq

/-- Canonical wire slug matching `eval_property_tax` in `hk_rules_mcp/engine.py`. -/
def PropertyTaxElection.toSlug : PropertyTaxElection → String
  | .personalAssessment => "personal_assessment"
  | .separateAssessments => "separate_assessments"

/-- Input record for Cap. 112 Property Tax vs. Part 7 Personal Assessment comparison. -/
structure PropertyTaxInput where
  grossRentalIncomeCents : Cents
  irrecoverableRentCents : Cents := 0
  ownerPaidRatesCents : Cents := 0
  rentalMortgageInterestCents : Cents := 0
  salariesNetIncomeBeforeAllowancesCents : Cents := 0
  personalAllowancesCents : Option Cents := none
  yearOfAssessment : PropertyTaxYoa := .yoa2026_27
  deriving Repr, DecidableEq

/-- Resolve `personalAllowancesCents`, falling back to the YoA Schedule 4 basic allowance when `none`. -/
def resolvePersonalAllowancesCents (inp : PropertyTaxInput) : Cents :=
  match inp.personalAllowancesCents with
  | some a => a
  | none => inp.yearOfAssessment.defaultBasicAllowanceCents

/-- Result record mirroring `eval_property_tax` in `hk_rules_mcp/engine.py`. -/
structure PropertyTaxResult where
  ruleId : String
  verificationTier : String
  yearOfAssessment : PropertyTaxYoa
  personalAllowancesCents : Cents
  regimeApplied : String
  grossRentalIncomeCents : Cents
  assessableValueAfterIrrecoverableCents : Cents
  assessableValueAfterRatesCents : Cents
  statutory20pctRepairsAllowanceCents : Cents
  netAssessableValueCents : Cents
  netAssessableValueHkd : String
  standalonePropertyTaxCents : Cents
  standalonePropertyTaxHkd : String
  standaloneSalariesTaxCents : Cents
  standaloneSalariesTaxReductionCents : Cents
  standaloneSalariesTaxPayableCents : Cents
  separateTotalTaxCents : Cents
  separateTotalTaxHkd : String
  paDeductibleMortgageInterestCents : Cents
  paTotalIncomeCents : Cents
  paProgressiveTaxCents : Cents
  paStandardRateTaxCents : Cents
  paTaxBeforeReductionCents : Cents
  paTaxReductionCents : Cents
  personalAssessmentTotalTaxCents : Cents
  personalAssessmentTotalTaxHkd : String
  recommendedElection : PropertyTaxElection
  electionSavingsCents : Cents
  electionSavingsHkd : String
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/--
  Compute `(chosen, prog, std)` for Salaries Tax or Personal Assessment under Cap. 112
  Schedule 2 progressive bands vs. Schedule 1 two-tiered standard rate (`15%` up to `HK$5M`,
  `16%` above `HK$5M`), reusing `evalSalariesProgressiveCents` and `evalSalariesStandardCents`
  from `HKRules.Rules.IRD.Tax2026`.
-/
def irdProgressiveAndStdTaxCents (netInc allow : Nat) : Nat × Nat × Nat :=
  let nci := netInc - allow
  let prog := evalSalariesProgressiveCents nci
  let std := evalSalariesStandardCents netInc
  let chosen := if prog ≤ std then prog else std
  (chosen, prog, std)

/-- Cap. 112 s.5B assessable value after irrecoverable rent and owner-paid rates. -/
def evalAssessableValueAfterRatesCents (grossRent irrecRent ownerRates : Cents) : Cents :=
  (grossRent - irrecRent) - ownerRates

/-- Cap. 112 s.5B(1)(c) statutory 20% notional allowance for repairs and outgoings. -/
def evalRepairs20pctCents (afterRates : Cents) : Cents :=
  (afterRates * statutoryRepairsAllowancePct) / 100

/-- Cap. 112 s.5B Net Assessable Value (`afterRates - (afterRates * 20) / 100`). -/
def evalNetAssessableValueCents (grossRent irrecRent ownerRates : Cents) : Cents :=
  let afterRates := evalAssessableValueAfterRatesCents grossRent irrecRent ownerRates
  afterRates - evalRepairs20pctCents afterRates

/-- Cap. 112 s.5(1) standalone Property Tax at flat 15% on Net Assessable Value. -/
def evalStandalonePropertyTaxCents (navCents : Cents) : Cents :=
  (navCents * propertyTaxFlatRatePct) / 100

/-- Priority-ordered statutory trap / guidance warning mirroring `eval_property_tax` (`L1380-1400`). -/
def evalPropertyTaxStaleWeightWarning
    (mortInterest navCents paTotalIncomeCents paProgCents paStdCents paTotalTaxCents separateTotalTaxCents : Cents)
    (recommended : PropertyTaxElection) : Option String :=
  if mortInterest > navCents then
    some "Cap. 112 s.42(1) proviso clamps Personal Assessment let-property mortgage interest to that property's Net Assessable Value (NAV); excess interest cannot offset Salaries Tax."
  else if recommended == .separateAssessments && paTotalTaxCents > separateTotalTaxCents then
    if paTotalIncomeCents > standardRateTwoTierThresholdCents && paStdCents ≤ paProgCents then
      some "High-income Personal Assessment 16% standard-rate trap (>HK$5M net income): electing PA taxes rental NAV at 16% instead of standalone Property Tax's flat 15%."
    else
      some "Personal Assessment backfires at progressive rates: the 17% top progressive marginal bracket under Personal Assessment exceeds 15% flat Property Tax."
  else if mortInterest > 0 && recommended == .personalAssessment then
    some "Cap. 112 s.5B standalone Property Tax allows zero mortgage-interest deduction; electing Personal Assessment unlocks let-property interest and personal allowances."
  else
    none

/--
  Evaluate Cap. 112 s.5 & s.5B standalone Property Tax + separate Salaries Tax vs.
  Part 7 s.42(1) Personal Assessment election, mirroring `eval_property_tax` in `hk_rules_mcp/engine.py`.
  Both totals are after the one-off reduction, so the recommendation compares final tax.
-/
def evalPropertyTax (inp : PropertyTaxInput) : PropertyTaxResult :=
  let resolvedAllowances := resolvePersonalAllowancesCents inp
  let afterIrrec := inp.grossRentalIncomeCents - inp.irrecoverableRentCents
  let afterRates := evalAssessableValueAfterRatesCents
    inp.grossRentalIncomeCents inp.irrecoverableRentCents inp.ownerPaidRatesCents
  let repairs20pct := evalRepairs20pctCents afterRates
  let navCents := afterRates - repairs20pct
  let standalonePropTaxCents := evalStandalonePropertyTaxCents navCents
  let (standaloneSalTaxCents, _, _) :=
    irdProgressiveAndStdTaxCents inp.salariesNetIncomeBeforeAllowancesCents resolvedAllowances
  let maxReduction := inp.yearOfAssessment.taxReductionMaxPerCaseCents
  let salPayableCents := evalTaxAfterReductionCents standaloneSalTaxCents maxReduction
  let separateTotalTaxCents := standalonePropTaxCents + salPayableCents
  let paDeductibleInterestCents := min inp.rentalMortgageInterestCents navCents
  let paTotalIncomeCents :=
    inp.salariesNetIncomeBeforeAllowancesCents + (navCents - paDeductibleInterestCents)
  let (paAssessedTaxCents, paProgCents, paStdCents) :=
    irdProgressiveAndStdTaxCents paTotalIncomeCents resolvedAllowances
  let paTotalTaxCents := evalTaxAfterReductionCents paAssessedTaxCents maxReduction
  let recommended :=
    if paTotalTaxCents < separateTotalTaxCents then
      PropertyTaxElection.personalAssessment
    else
      PropertyTaxElection.separateAssessments
  let electionSavingsCents :=
    if paTotalTaxCents < separateTotalTaxCents then
      separateTotalTaxCents - paTotalTaxCents
    else
      paTotalTaxCents - separateTotalTaxCents
  let regime :=
    s!"Cap. 112 s.5 & s.5B Property Tax (15% on 80% NAV after owner-paid rates) vs. Part 7 s.42(1) Personal Assessment Election ({inp.yearOfAssessment.toSlug}; let-property mortgage interest clamped to NAV)"
  let warning := evalPropertyTaxStaleWeightWarning
    inp.rentalMortgageInterestCents navCents paTotalIncomeCents
    paProgCents paStdCents paTotalTaxCents separateTotalTaxCents recommended
  {
    ruleId := propertyTaxRuleId
    verificationTier := propertyTaxVerificationTier
    yearOfAssessment := inp.yearOfAssessment
    personalAllowancesCents := resolvedAllowances
    regimeApplied := regime
    grossRentalIncomeCents := inp.grossRentalIncomeCents
    assessableValueAfterIrrecoverableCents := afterIrrec
    assessableValueAfterRatesCents := afterRates
    statutory20pctRepairsAllowanceCents := repairs20pct
    netAssessableValueCents := navCents
    netAssessableValueHkd := formatHKD navCents
    standalonePropertyTaxCents := standalonePropTaxCents
    standalonePropertyTaxHkd := formatHKD standalonePropTaxCents
    standaloneSalariesTaxCents := standaloneSalTaxCents
    standaloneSalariesTaxReductionCents := evalOneOffReductionCents standaloneSalTaxCents maxReduction
    standaloneSalariesTaxPayableCents := salPayableCents
    separateTotalTaxCents := separateTotalTaxCents
    separateTotalTaxHkd := formatHKD separateTotalTaxCents
    paDeductibleMortgageInterestCents := paDeductibleInterestCents
    paTotalIncomeCents := paTotalIncomeCents
    paProgressiveTaxCents := paProgCents
    paStandardRateTaxCents := paStdCents
    paTaxBeforeReductionCents := paAssessedTaxCents
    paTaxReductionCents := evalOneOffReductionCents paAssessedTaxCents maxReduction
    personalAssessmentTotalTaxCents := paTotalTaxCents
    personalAssessmentTotalTaxHkd := formatHKD paTotalTaxCents
    recommendedElection := recommended
    electionSavingsCents := electionSavingsCents
    electionSavingsHkd := formatHKD electionSavingsCents
    staleWeightWarning := warning
  }

private theorem min_le_right_and_add_ge (mort nav sal : Nat) :
    min mort nav ≤ nav ∧ sal + (nav - min mort nav) ≥ sal := by
  simp only [Nat.min_def]
  split <;> omega

/--
  Theorem 1 (Cap. 112 s.42(1) proviso):
  Under Personal Assessment, deductible let-property mortgage interest is clamped to that
  property's Net Assessable Value (`NAV`), so excess rental mortgage interest never spills
  over to reduce employment (`Salaries Tax`) net income.
-/
theorem s42_1_pa_mortgage_interest_clamped_to_nav (inp : PropertyTaxInput) :
    let r := evalPropertyTax inp
    r.paDeductibleMortgageInterestCents ≤ r.netAssessableValueCents ∧
      r.paTotalIncomeCents ≥ inp.salariesNetIncomeBeforeAllowancesCents := by
  dsimp only [evalPropertyTax]
  exact min_le_right_and_add_ge inp.rentalMortgageInterestCents _ inp.salariesNetIncomeBeforeAllowancesCents

private theorem election_optimal_of_lt_branch (pa sep : Nat) :
    let recEl :=
      if pa < sep then PropertyTaxElection.personalAssessment else PropertyTaxElection.separateAssessments
    let sav := if pa < sep then sep - pa else pa - sep
    let chosen := if recEl == .personalAssessment then pa else sep
    chosen = min pa sep ∧ chosen + sav = max pa sep := by
  have hPaEq : (PropertyTaxElection.personalAssessment == .personalAssessment) = true := rfl
  have hSepNe : (PropertyTaxElection.separateAssessments == .personalAssessment) = false := rfl
  dsimp only
  by_cases h : pa < sep
  · simp only [h, ↓reduceIte, hPaEq]
    have hle : pa ≤ sep := Nat.le_of_lt h
    rw [Nat.min_eq_left hle, Nat.max_eq_right hle]
    omega
  · simp only [h, ↓reduceIte, hSepNe, Bool.false_eq_true]
    have hge : sep ≤ pa := Nat.le_of_not_lt h
    rw [Nat.min_eq_right hge, Nat.max_eq_left hge]
    omega

/--
  Theorem 2 (Personal Assessment vs. Separate Assessments election optimality):
  Following `recommendedElection` always achieves `min(PA, Separate)`, and adding
  `electionSavingsCents` recovers `max(PA, Separate)` (with ties defaulting conservatively
  to `separate_assessments` at zero savings).
-/
theorem property_vs_pa_recommended_election_optimal (inp : PropertyTaxInput) :
    let r := evalPropertyTax inp
    let chosenTax :=
      if r.recommendedElection == .personalAssessment then
        r.personalAssessmentTotalTaxCents
      else
        r.separateTotalTaxCents
    chosenTax = min r.personalAssessmentTotalTaxCents r.separateTotalTaxCents ∧
      chosenTax + r.electionSavingsCents =
        max r.personalAssessmentTotalTaxCents r.separateTotalTaxCents := by
  dsimp only [evalPropertyTax]
  exact election_optimal_of_lt_branch _ _

private theorem nav_after_20pct_monotone {a1 a2 : Nat} (ha : a1 ≤ a2) :
    a1 - (a1 * 20) / 100 ≤ a2 - (a2 * 20) / 100 := by
  omega

private theorem prop_tax_15pct_monotone {n1 n2 : Nat} (hn : n1 ≤ n2) :
    (n1 * 15) / 100 ≤ (n2 * 15) / 100 :=
  Nat.div_le_div_right (Nat.mul_le_mul_right 15 hn)

/--
  Theorem 3 (Cap. 112 s.5 & s.5B NAV and standalone Property Tax monotonicity & 15%-of-pre-repairs bound):
  Holding irrecoverable rent, owner-paid rates, and other parameters fixed, increasing gross
  rental income `g1 ≤ g2` monotonically increases both Net Assessable Value and standalone
  Property Tax, and standalone Property Tax never exceeds 15% of assessable value after rates.
-/
theorem s5b_nav_and_standalone_property_tax_monotone
    (inp : PropertyTaxInput) {g1 g2 : Cents} (hg : g1 ≤ g2) :
    let r1 := evalPropertyTax { inp with grossRentalIncomeCents := g1 }
    let r2 := evalPropertyTax { inp with grossRentalIncomeCents := g2 }
    let r := evalPropertyTax inp
    r1.netAssessableValueCents ≤ r2.netAssessableValueCents ∧
      r1.standalonePropertyTaxCents ≤ r2.standalonePropertyTaxCents ∧
      r.standalonePropertyTaxCents ≤ (r.assessableValueAfterRatesCents * 15) / 100 := by
  dsimp only [evalPropertyTax, evalAssessableValueAfterRatesCents, evalRepairs20pctCents,
    evalStandalonePropertyTaxCents, statutoryRepairsAllowancePct, propertyTaxFlatRatePct]
  have hAfter : (g1 - inp.irrecoverableRentCents) - inp.ownerPaidRatesCents ≤
      (g2 - inp.irrecoverableRentCents) - inp.ownerPaidRatesCents :=
    Nat.sub_le_sub_right (Nat.sub_le_sub_right hg inp.irrecoverableRentCents) inp.ownerPaidRatesCents
  have hNav := nav_after_20pct_monotone hAfter
  have hTax := prop_tax_15pct_monotone hNav
  have hBound :
      let ar := (inp.grossRentalIncomeCents - inp.irrecoverableRentCents) - inp.ownerPaidRatesCents
      ar - (ar * 20) / 100 ≤ ar := by
    intro ar
    exact Nat.sub_le ar ((ar * 20) / 100)
  exact ⟨hNav, hTax, prop_tax_15pct_monotone hBound⟩

private theorem std_tax_above_5m_eq (x : Nat) (hx : x ≥ 500000000) :
    evalSalariesStandardCents x = 75000000 + ((x - 500000000) * 16) / 100 := by
  unfold evalSalariesStandardCents
  by_cases hle : x ≤ 500000000
  · have hEq : x = 500000000 := Nat.le_antisymm hle hx
    subst hEq
    decide
  · simp only [hle, ↓reduceIte]

private theorem prog_tax_at_452m_plus_eq (d : Nat) :
    evalSalariesProgressiveCents (452000000 + d) = 1600000 + ((432000000 + d) * 17) / 100 := by
  have h1 : ¬(452000000 + d ≤ sB1) := by unfold sB1; omega
  have h2 : ¬(452000000 + d ≤ sB2) := by unfold sB2; omega
  have h3 : ¬(452000000 + d ≤ sB3) := by unfold sB3; omega
  have h4 : ¬(452000000 + d ≤ sB4) := by unfold sB4; omega
  simp only [evalSalariesProgressiveCents, h1, h2, h3, h4, ↓reduceIte]
  have hSub : (452000000 + d) - sB4 = 432000000 + d := by unfold sB4; omega
  rw [hSub]

private theorem std_le_prog_above_5m (x allow : Nat)
    (hx : x ≥ 500000000) (hAllow : allow ≤ 48000000) :
    evalSalariesStandardCents x ≤ evalSalariesProgressiveCents (x - allow) := by
  have hNciLb : 452000000 + (x - 500000000) ≤ x - allow := by omega
  have hMono : evalSalariesProgressiveCents (452000000 + (x - 500000000)) ≤
      evalSalariesProgressiveCents (x - allow) :=
    salaries_progressive_monotone hNciLb
  rw [std_tax_above_5m_eq x hx]
  rw [prog_tax_at_452m_plus_eq (x - 500000000)] at hMono
  have hCmp : 75000000 + ((x - 500000000) * 16) / 100 ≤
      1600000 + ((432000000 + (x - 500000000)) * 17) / 100 := by
    omega
  exact Nat.le_trans hCmp hMono

private theorem chosen_eq_right_of_le {prog std : Nat} (h : std ≤ prog) :
    (if prog ≤ std then prog else std) = std := by
  by_cases hps : prog ≤ std
  · simp only [hps, ↓reduceIte]
    exact Nat.le_antisymm hps h
  · simp only [hps, ↓reduceIte]

private theorem ird_chosen_eq_std_above_5m (x allow : Nat)
    (hx : x ≥ 500000000) (hAllow : allow ≤ 48000000) :
    (irdProgressiveAndStdTaxCents x allow).1 = 75000000 + ((x - 500000000) * 16) / 100 := by
  unfold irdProgressiveAndStdTaxCents
  dsimp only
  rw [chosen_eq_right_of_le (std_le_prog_above_5m x allow hx hAllow)]
  exact std_tax_above_5m_eq x hx

private theorem tax_reduction_max_le_3000 (y : PropertyTaxYoa) :
    y.taxReductionMaxPerCaseCents ≤ 300000 := by
  cases y <;> decide

/-- Above the per-case maximum the final tax is the assessed tax less exactly that maximum. -/
private theorem tax_after_reduction_above_max {t m : Nat} (h : m < t) :
    evalTaxAfterReductionCents t m = t - m := by
  have hNot : ¬(t ≤ m) := Nat.not_le.mpr h
  simp only [evalTaxAfterReductionCents, evalOneOffReductionCents, hNot, ↓reduceIte]

private theorem separate_15pct_le_pa_16pct_above_5m (d nav m : Nat) (hm : m ≤ 300000) :
    (nav * 15) / 100 + (75000000 + (d * 16) / 100 - m) ≤
      75000000 + ((d + nav) * 16) / 100 - m ∧
      (nav ≥ 100 →
        (nav * 15) / 100 + (75000000 + (d * 16) / 100 - m) <
          75000000 + ((d + nav) * 16) / 100 - m) := by
  omega

private theorem add_sub_500m_assoc {s n : Nat} (hs : s ≥ 500000000) :
    s + n ≥ 500000000 ∧ (s + n) - 500000000 = (s - 500000000) + n := by
  omega

/--
  Theorem 4 (Two-tiered 16% standard-rate trap above `HK$5,000,000` with zero mortgage interest):
  Whenever employment net income before allowances is at least `HK$5,000,000` (`500,000,000` cents),
  let-property mortgage interest is `0`, and personal allowances are at most `HK$480,000`
  (`48,000,000` cents, covering both YoA `2025/26` and `2026/27` basic and married allowances),
  the standard-rate ceiling binds on both standalone Salaries Tax and Personal Assessment, so
  separate assessment (`15%` flat Property Tax on NAV) never exceeds Personal Assessment (`16%`
  marginal standard rate on NAV), `separate_assessments` is always recommended, and separate
  assessment is strictly cheaper whenever `NAV ≥ HK$1.00` (`100` cents). The one-off reduction
  takes the same maximum off both routes at this income, so it does not change the result.
-/
theorem high_earner_5m_standard_rate_separate_dominates_zero_interest
    (inp : PropertyTaxInput)
    (hSal : inp.salariesNetIncomeBeforeAllowancesCents ≥ 500000000)
    (hMort : inp.rentalMortgageInterestCents = 0)
    (hAllow : resolvePersonalAllowancesCents inp ≤ 48000000) :
    let r := evalPropertyTax inp
    r.separateTotalTaxCents ≤ r.personalAssessmentTotalTaxCents ∧
      r.recommendedElection = .separateAssessments ∧
      (r.netAssessableValueCents ≥ 100 →
        r.separateTotalTaxCents < r.personalAssessmentTotalTaxCents) := by
  let allow := resolvePersonalAllowancesCents inp
  let afterRates := evalAssessableValueAfterRatesCents
    inp.grossRentalIncomeCents inp.irrecoverableRentCents inp.ownerPaidRatesCents
  let nav := afterRates - evalRepairs20pctCents afterRates
  have hSalTax : (irdProgressiveAndStdTaxCents inp.salariesNetIncomeBeforeAllowancesCents allow).1 =
      75000000 + ((inp.salariesNetIncomeBeforeAllowancesCents - 500000000) * 16) / 100 :=
    ird_chosen_eq_std_above_5m inp.salariesNetIncomeBeforeAllowancesCents allow hSal hAllow
  have hMinZero : min inp.rentalMortgageInterestCents nav = 0 := by
    rw [hMort]; exact Nat.zero_min nav
  have hPaInc :
      inp.salariesNetIncomeBeforeAllowancesCents + (nav - min inp.rentalMortgageInterestCents nav) =
        inp.salariesNetIncomeBeforeAllowancesCents + nav := by
    rw [hMinZero, Nat.sub_zero]
  have hAssoc := add_sub_500m_assoc (n := nav) hSal
  have hPaTax :
      (irdProgressiveAndStdTaxCents
          (inp.salariesNetIncomeBeforeAllowancesCents + (nav - min inp.rentalMortgageInterestCents nav))
          allow).1 =
        75000000 + (((inp.salariesNetIncomeBeforeAllowancesCents - 500000000) + nav) * 16) / 100 := by
    rw [hPaInc,
      ird_chosen_eq_std_above_5m (inp.salariesNetIncomeBeforeAllowancesCents + nav) allow hAssoc.1 hAllow,
      hAssoc.2]
  let maxRed := inp.yearOfAssessment.taxReductionMaxPerCaseCents
  have hMax : maxRed ≤ 300000 := tax_reduction_max_le_3000 inp.yearOfAssessment
  have hBelow : ∀ extra : Nat, maxRed < 75000000 + extra := fun extra =>
    Nat.lt_of_le_of_lt hMax (Nat.lt_of_lt_of_le (by decide) (Nat.le_add_right 75000000 extra))
  have hCmp := separate_15pct_le_pa_16pct_above_5m
    (inp.salariesNetIncomeBeforeAllowancesCents - 500000000) nav maxRed hMax
  have hSepEq : (evalPropertyTax inp).separateTotalTaxCents =
      (nav * 15) / 100 +
        (75000000 + ((inp.salariesNetIncomeBeforeAllowancesCents - 500000000) * 16) / 100 - maxRed) := by
    show evalStandalonePropertyTaxCents nav + evalTaxAfterReductionCents
      (irdProgressiveAndStdTaxCents inp.salariesNetIncomeBeforeAllowancesCents allow).1 maxRed = _
    rw [hSalTax, tax_after_reduction_above_max (hBelow _)]
    rfl
  have hPaEq : (evalPropertyTax inp).personalAssessmentTotalTaxCents =
      75000000 + (((inp.salariesNetIncomeBeforeAllowancesCents - 500000000) + nav) * 16) / 100 -
        maxRed := by
    show evalTaxAfterReductionCents (irdProgressiveAndStdTaxCents
      (inp.salariesNetIncomeBeforeAllowancesCents + (nav - min inp.rentalMortgageInterestCents nav))
      allow).1 maxRed = _
    rw [hPaTax, tax_after_reduction_above_max (hBelow _)]
  have hNavEq : (evalPropertyTax inp).netAssessableValueCents = nav := rfl
  have hLe : (evalPropertyTax inp).separateTotalTaxCents ≤
      (evalPropertyTax inp).personalAssessmentTotalTaxCents := by
    rw [hSepEq, hPaEq]
    exact hCmp.1
  have hNotLt : ¬((evalPropertyTax inp).personalAssessmentTotalTaxCents <
      (evalPropertyTax inp).separateTotalTaxCents) :=
    Nat.not_lt.mpr hLe
  have hRec : (evalPropertyTax inp).recommendedElection = .separateAssessments := by
    show (if (evalPropertyTax inp).personalAssessmentTotalTaxCents <
        (evalPropertyTax inp).separateTotalTaxCents then
      PropertyTaxElection.personalAssessment
    else
      PropertyTaxElection.separateAssessments) = .separateAssessments
    simp only [hNotLt, ↓reduceIte]
  have hStrict : (evalPropertyTax inp).netAssessableValueCents ≥ 100 →
      (evalPropertyTax inp).separateTotalTaxCents <
        (evalPropertyTax inp).personalAssessmentTotalTaxCents := by
    rw [hNavEq, hSepEq, hPaEq]
    exact hCmp.2
  exact ⟨hLe, hRec, hStrict⟩

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseOptionalAllowancesStrict (s : String) : Except String (Option Cents) :=
  let t := s.trimAscii.toString
  if t == "default" || t == "none" then
    .ok none
  else do
    let n ← parseNatStrict "personal_allowances_cents" s
    .ok (some n)

/--
  CLI adapter matching `hk-rules property-tax <ya> <gross_rent> <irrec_rent> <owner_rates> <mort_interest> <sal_net> <allow_or_default>`.
  When `allowStr` is `"default"` or `"none"`, resolves `personal_allowances_cents` to the YoA
  Schedule 4 basic allowance (`13,200,000` for `2025/26`, `14,500,000` for `2026/27`).
-/
def evalPropertyTaxCli
    (yaStr grossRentStr irrecRentStr ownerRatesStr mortIntStr salNetStr allowStr : String) :
    Except String String := do
  let ya ←
    match parsePropertyTaxYoa yaStr with
    | some y => .ok y
    | none => .error s!"Unsupported year_of_assessment: {yaStr} (expected one of ('2025/26', '2026/27'))."
  let grossRent ← parseNatStrict "gross_rental_income_cents" grossRentStr
  let irrecRent ← parseNatStrict "irrecoverable_rent_cents" irrecRentStr
  let ownerRates ← parseNatStrict "owner_paid_rates_cents" ownerRatesStr
  let mortInt ← parseNatStrict "rental_mortgage_interest_cents" mortIntStr
  let salNet ← parseNatStrict "salaries_net_income_before_allowances_cents" salNetStr
  let allowOpt ← parseOptionalAllowancesStrict allowStr
  let inp : PropertyTaxInput := {
    grossRentalIncomeCents := grossRent
    irrecoverableRentCents := irrecRent
    ownerPaidRatesCents := ownerRates
    rentalMortgageInterestCents := mortInt
    salariesNetIncomeBeforeAllowancesCents := salNet
    personalAllowancesCents := allowOpt
    yearOfAssessment := ya
  }
  let r := evalPropertyTax inp
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr r.ruleId),
    ("verification_tier", jStr r.verificationTier),
    ("lean_theorems", jArr (propertyTaxLeanTheorems.map jStr)),
    ("year_of_assessment", jStr r.yearOfAssessment.toSlug),
    ("personal_allowances_cents", jNat r.personalAllowancesCents),
    ("regime_applied", jStr r.regimeApplied),
    ("gross_rental_income_cents", jNat r.grossRentalIncomeCents),
    ("assessable_value_after_rates_cents", jNat r.assessableValueAfterRatesCents),
    ("statutory_20pct_repairs_allowance_cents", jNat r.statutory20pctRepairsAllowanceCents),
    ("net_assessable_value_cents", jNat r.netAssessableValueCents),
    ("net_assessable_value_hkd", jStr r.netAssessableValueHkd),
    ("standalone_property_tax_cents", jNat r.standalonePropertyTaxCents),
    ("standalone_property_tax_hkd", jStr r.standalonePropertyTaxHkd),
    ("standalone_salaries_tax_cents", jNat r.standaloneSalariesTaxCents),
    ("standalone_salaries_tax_before_reduction_cents", jNat r.standaloneSalariesTaxCents),
    ("standalone_salaries_tax_reduction_cents", jNat r.standaloneSalariesTaxReductionCents),
    ("standalone_salaries_tax_payable_cents", jNat r.standaloneSalariesTaxPayableCents),
    ("separate_total_tax_before_reduction_cents", jNat (r.standalonePropertyTaxCents + r.standaloneSalariesTaxCents)),
    ("separate_total_tax_payable_cents", jNat r.separateTotalTaxCents),
    ("separate_total_tax_cents", jNat r.separateTotalTaxCents),
    ("separate_total_tax_hkd", jStr r.separateTotalTaxHkd),
    ("pa_deductible_mortgage_interest_cents", jNat r.paDeductibleMortgageInterestCents),
    ("pa_progressive_tax_cents", jNat r.paProgressiveTaxCents),
    ("pa_standard_rate_tax_cents", jNat r.paStandardRateTaxCents),
    ("pa_tax_before_reduction_cents", jNat r.paTaxBeforeReductionCents),
    ("pa_tax_reduction_cents", jNat r.paTaxReductionCents),
    ("pa_tax_payable_cents", jNat r.personalAssessmentTotalTaxCents),
    ("tax_reduction_maximum_per_case_cents", jNat r.yearOfAssessment.taxReductionMaxPerCaseCents),
    ("personal_assessment_total_tax_cents", jNat r.personalAssessmentTotalTaxCents),
    ("personal_assessment_total_tax_hkd", jStr r.personalAssessmentTotalTaxHkd),
    ("recommended_election", jStr r.recommendedElection.toSlug),
    ("election_savings_cents", jNat r.electionSavingsCents),
    ("election_savings_hkd", jStr r.electionSavingsHkd)
  ]
  let allFields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj allFields)

end HKRules.Rules.IRD.PropertyTax2026
