/-
  HKRules.Rules.IRD.BepsHkmtt2025
  Clean-room formalization of Hong Kong Inland Revenue Ordinance (Cap. 112)
  Part 4AA & Schedules 61-64 BEPS 2.0 Pillar Two Hong Kong Minimum Top-Up Tax
  (15% HKMTT) and HKAS 12 current top-up tax provisioning (`cap112_beps_hkmtt_2025.py`):
  - 2025-01-01 commencement cutoff & EUR 750M 2-of-4 preceding fiscal years scope gate
  - Schedule 61 Part 3 Transitional CbCR Safe Harbours (De Minimis, 2025 16% -> 2026 17%
    Simplified ETR step-up, and Routine Profits; stateless per call — does not track OECD
    "once out, always out" prior-year non-election or failure)
  - 2025-2033+ transitional Substance-Based Income Exclusion (SBIE) payroll & tangible
    asset carve-out ladder (`960/760` bps in 2025 stepping down to permanent `500/500` bps
    from 2033+, `0/0` pre-commencement)
  - Exact zero-float ceiling HKMTT top-up tax in HKD cents and HKAS 12 current provision
  - Mandatory IRD BEPS Portal filing deadlines (6m Top-Up Tax Notification and 18m
    transition-year / 15m standard Top-Up Tax Return) even when HKMTT top-up tax is zero
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.IRD.BepsHkmtt2025

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `eval_hkmtt_pillar2` in `hk_rules_mcp/rules/cap112_beps_hkmtt_2025.py`. -/
def hkmttRuleId : String := "ird.cap112.part4aa_hkmtt_pillar2"

/-- Verification tier emitted by the Lean 4 kernel-verified evaluator. -/
def hkmttVerificationTier : String := "tier3_lean4_proved"

/-- Cap. 112 Part 4AA BEPS 2.0 Pillar Two HKMTT commencement date (`2025-01-01`, key `20250101`). -/
def hkmttCommencementCutoff : YMD :=
  { year := 2025, month := 1, day := 1 }

/-- Monotone integer date key `20250101` for `2025-01-01` commencement gate. -/
def hkmttCommencementDateKey : Nat := 20250101

/-- Number of immediately preceding fiscal years tested for consolidated MNE revenue (`4`). -/
def precedingWindowYears : Nat := 4

/-- Minimum number of preceding fiscal years meeting EUR 750M required for Part 4AA scope (`2`). -/
def minQualifyingYears : Nat := 2

/-- Consolidated annual MNE group revenue threshold in EUR cents (`EUR 750,000,000` = `75,000,000,000` cents). -/
def consolidatedRevenueThresholdEurCents : Nat := 75000000000

/-- Signed/unsigned cent magnitude bound (`10^15` cents) enforced at the CLI/API boundary. -/
def signedCentsBound : Nat := 1000000000000000

/-- Pillar Two GloBE / HKMTT minimum Effective Tax Rate (`15%` = `1500` bps). -/
def minimumEtrPct : Nat := 15

/-- Basis-point denominator representing `100%` (`10000` bps). -/
def bpsDenominator : Nat := 10000

/-- Schedule 61 Part 3 CbCR De Minimis revenue upper bound (`< EUR 10,000,000` = `1,000,000,000` EUR cents). -/
def cbcrDeMinimisRevenueLtEurCents : Nat := 1000000000

/-- Schedule 61 Part 3 CbCR De Minimis profit-before-tax upper bound (`< EUR 1,000,000` = `100,000,000` EUR cents). -/
def cbcrDeMinimisPbtLtEurCents : Int := 100000000

/-- Top-Up Tax Notification due months after fiscal year-end (`6` months). -/
def notificationDueMonthsAfterFye : Nat := 6

/-- Standard Top-Up Tax Return due months after fiscal year-end (`15` months). -/
def returnStandardDueMonthsAfterFye : Nat := 15

/-- Transition-year Top-Up Tax Return due months after fiscal year-end (`18` months). -/
def returnTransitionYearDueMonthsAfterFye : Nat := 18

/-- Undertaxed Profits Rule (UTPR) status in Hong Kong (`false` under current commencement). -/
def hkmttUtprInForce : Bool := false

/-- Exported Lean 4 theorem names embedded in Proof-Carrying JSON receipts. -/
def hkmttPillar2LeanTheorems : List String := [
  "HKRules.Rules.IRD.BepsHkmtt2025.eur750m_2_of_4_and_2025_commencement_scope_gate",
  "HKRules.Rules.IRD.BepsHkmtt2025.cbcr_simplified_etr_2025_16pct_to_2026_17pct_step_up",
  "HKRules.Rules.IRD.BepsHkmtt2025.sbie_transitional_ladder_antitone_2025_to_2033",
  "HKRules.Rules.IRD.BepsHkmtt2025.hkmtt_ceil_topup_zero_above_15pct_and_antitone_in_covered_taxes",
  "HKRules.Rules.IRD.BepsHkmtt2025.in_scope_portal_filing_mandatory_even_at_zero_topup"
]

/-- Schedule 61 Part 3 Transitional CbCR Safe Harbour qualification basis. -/
inductive SafeHarbourBasis where
  | none
  | deMinimis
  | simplifiedEtr
  | routineProfits
  deriving Repr, DecidableEq

/-- Canonical JSON wire slug for `SafeHarbourBasis`. -/
def SafeHarbourBasis.toSlug : SafeHarbourBasis → String
  | .none => "none"
  | .deMinimis => "de_minimis"
  | .simplifiedEtr => "simplified_etr"
  | .routineProfits => "routine_profits"

/-- Whether a `SafeHarbourBasis` qualifies for the Transitional CbCR Safe Harbour. -/
def SafeHarbourBasis.isQualified : SafeHarbourBasis → Bool
  | .none => false
  | _ => true

/-- Input bundle for Cap. 112 Part 4AA HKMTT & Transitional CbCR Safe Harbour evaluation. -/
structure HkmttInput where
  fyStartDate : YMD
  preceding4YrConsolidatedRevenuesEurCents : List Nat
  isTransitionYear : Bool := false
  cbcrSafeHarbourElected : Bool := false
  cbcrRevenueEurCents : Option Nat := none
  cbcrProfitBeforeTaxEurCents : Option Int := none
  cbcrProfitBeforeTaxHkdCents : Option Int := none
  cbcrSimplifiedCoveredTaxesHkdCents : Option Nat := none
  netGlobeIncomeHkdCents : Int
  adjustedCoveredTaxesHkdCents : Nat
  eligiblePayrollHkdCents : Nat := 0
  eligibleTangibleAssetsHkdCents : Nat := 0
  deriving Repr, DecidableEq

/-- Deterministic output record mirroring `eval_hkmtt_pillar2` in `cap112_beps_hkmtt_2025.py`. -/
structure HkmttResult where
  ruleId : String
  verificationTier : String
  fiscalYear : Nat
  yearsMeeting750mEurThreshold : Nat
  inPillar2Scope : Bool
  sbiePayrollRateBps : Nat
  sbieTangibleAssetRateBps : Nat
  sbiePayrollHkdCents : Nat
  sbieTangibleAssetsHkdCents : Nat
  sbieTotalHkdCents : Nat
  cbcrSimplifiedEtrThresholdBps : Option Nat
  safeHarbourQualified : Bool
  safeHarbourBasis : SafeHarbourBasis
  fullGlobeCalculationRequired : Bool
  globeEtrFloorBps : Option Nat
  excessProfitHkdCents : Nat
  hkmttTopupTaxHkdCents : Nat
  hkas12CurrentTopupProvisionHkdCents : Nat
  utprInForce : Bool
  portalFilingMandatory : Bool
  topupTaxNotificationDueMonthsAfterFye : Option Nat
  topupTaxReturnDueMonthsAfterFye : Option Nat
  deriving Repr, DecidableEq

/-- Count how many preceding fiscal years meet or exceed EUR 750,000,000 (`75,000,000,000` EUR cents). -/
def countYearsMeeting750mEur (revs : List Nat) : Nat :=
  (revs.filter (fun r => decide (r ≥ consolidatedRevenueThresholdEurCents))).length

/--
  Cap. 112 Schedule 62 transitional Substance-Based Income Exclusion (SBIE) eligible payroll
  carve-out rate in basis points (`0` pre-2025, `960..580` across `2025..2032`, `500` for `2033+`).
-/
def sbiePayrollRateBpsForYear (year : Nat) : Nat :=
  if year < 2025 then 0
  else if year = 2025 then 960
  else if year = 2026 then 940
  else if year = 2027 then 920
  else if year = 2028 then 900
  else if year = 2029 then 820
  else if year = 2030 then 740
  else if year = 2031 then 660
  else if year = 2032 then 580
  else 500

/--
  Cap. 112 Schedule 62 transitional Substance-Based Income Exclusion (SBIE) eligible tangible
  asset carve-out rate in basis points (`0` pre-2025, `760..540` across `2025..2032`, `500` for `2033+`).
-/
def sbieAssetRateBpsForYear (year : Nat) : Nat :=
  if year < 2025 then 0
  else if year = 2025 then 760
  else if year = 2026 then 740
  else if year = 2027 then 720
  else if year = 2028 then 700
  else if year = 2029 then 660
  else if year = 2030 then 620
  else if year = 2031 then 580
  else if year = 2032 then 540
  else 500

/-- Floored SBIE payroll exclusion in HKD cents for a given fiscal year (`(payroll * rateBps) / 10000`). -/
def evalSbiePayrollCents (year payroll : Nat) : Nat :=
  (payroll * sbiePayrollRateBpsForYear year) / bpsDenominator

/-- Floored SBIE tangible asset exclusion in HKD cents for a given fiscal year (`(assets * rateBps) / 10000`). -/
def evalSbieAssetCents (year assets : Nat) : Nat :=
  (assets * sbieAssetRateBpsForYear year) / bpsDenominator

/-- Total SBIE exclusion in HKD cents for a given fiscal year (`payrollCarveOut + assetCarveOut`). -/
def evalSbieTotalCents (year payroll assets : Nat) : Nat :=
  evalSbiePayrollCents year payroll + evalSbieAssetCents year assets

/-- Schedule 61 Part 3 Transitional CbCR Simplified ETR threshold in basis points (`1600` in 2025, `1700` in 2026). -/
def cbcrSimplifiedEtrThresholdBpsForYear (year : Nat) : Option Nat :=
  if year = 2025 then some 1600
  else if year = 2026 then some 1700
  else none

/--
  Schedule 61 Part 3 Transitional CbCR Simplified ETR Safe Harbour predicate:
  requires strictly positive CbCR Profit Before Tax (`pbtHkd > 0`), an active transitional
  CbCR window (`2025` at `1600` bps or `2026` at `1700` bps), and cross-multiplied
  `taxHkd * 10000 ≥ thresholdBps * pbtHkd`.
-/
def satisfiesSimplifiedEtr (year : Nat) (pbtHkd : Int) (taxHkd : Nat) : Bool :=
  match cbcrSimplifiedEtrThresholdBpsForYear year with
  | some threshBps =>
    decide (pbtHkd > 0) && decide ((taxHkd : Int) * 10000 ≥ (threshBps : Int) * pbtHkd)
  | none => false

/--
  Priority-ordered Schedule 61 Part 3 Transitional CbCR Safe Harbour basis (`de_minimis` ->
  `simplified_etr` -> `routine_profits`) when in Pillar Two scope, elected, and inside an
  active transitional CbCR window (`2025` or `2026`).
-/
def evalSafeHarbourBasis
    (inScope cbcrElected : Bool) (fiscalYear : Nat) (cbcrThreshOpt : Option Nat)
    (cbcrRevOpt : Option Nat) (cbcrPbtEurOpt cbcrPbtHkdOpt : Option Int) (cbcrTaxOpt : Option Nat)
    (sbieTotalHkdCents : Nat) : SafeHarbourBasis :=
  if inScope && cbcrElected && cbcrThreshOpt.isSome then
    match cbcrRevOpt, cbcrPbtEurOpt, cbcrPbtHkdOpt, cbcrTaxOpt with
    | some cbcrRevEur, some cbcrPbtEur, some cbcrPbtHkd, some cbcrTaxHkd =>
      if decide (cbcrRevEur < cbcrDeMinimisRevenueLtEurCents) &&
          decide (cbcrPbtEur < cbcrDeMinimisPbtLtEurCents) then
        .deMinimis
      else if satisfiesSimplifiedEtr fiscalYear cbcrPbtHkd cbcrTaxHkd then
        .simplifiedEtr
      else if decide (cbcrPbtHkd ≤ (sbieTotalHkdCents : Int)) then
        .routineProfits
      else
        .none
    | _, _, _, _ => .none
  else
    .none

/--
  Exact zero-float ceiling HKMTT top-up tax in HKD cents:
  when `globeIncome > 0`, `excessProfit > 0`, and `15 * globeIncome > 100 * coveredTaxes`,
  computes `ceil(((15 * globeIncome - 100 * coveredTaxes) * excessProfit) / (100 * globeIncome))`
  via `((15 * gNat - 100 * coveredTaxes) * excessProfit + 100 * gNat - 1) / (100 * gNat)`,
  and `0` otherwise.
-/
def evalCeilHkmttTopupCents (globeIncome : Int) (excessProfit coveredTaxes : Nat) : Nat :=
  if decide (globeIncome > 0) && decide (excessProfit > 0) &&
      decide (15 * globeIncome > 100 * (coveredTaxes : Int)) then
    let gNat : Nat := globeIncome.toNat
    let numer : Nat := (15 * gNat - 100 * coveredTaxes) * excessProfit
    let denom : Nat := 100 * gNat
    (numer + denom - 1) / denom
  else
    0

/--
  Evaluate Cap. 112 Part 4AA BEPS 2.0 Pillar Two 15% HKMTT, Schedule 61 Transitional
  CbCR Safe Harbours (`de_minimis` -> `simplified_etr` -> `routine_profits`), Schedule 62
  2025-2033+ SBIE carve-outs, HKAS 12 current top-up tax provision, and mandatory IRD
  portal filing deadlines.
-/
def evalHkmttPillar2 (inp : HkmttInput) : HkmttResult :=
  let fiscalYear : Nat := inp.fyStartDate.year
  let yearsMeeting : Nat := countYearsMeeting750mEur inp.preceding4YrConsolidatedRevenuesEurCents
  let commenced : Bool := decide (inp.fyStartDate.toKey ≥ hkmttCommencementDateKey)
  let inScope : Bool := commenced && decide (yearsMeeting ≥ minQualifyingYears)
  let sbiePayrollRateBps : Nat := if commenced then sbiePayrollRateBpsForYear fiscalYear else 0
  let sbieTangibleAssetRateBps : Nat := if commenced then sbieAssetRateBpsForYear fiscalYear else 0
  let sbiePayrollHkdCents : Nat := (inp.eligiblePayrollHkdCents * sbiePayrollRateBps) / bpsDenominator
  let sbieTangibleAssetsHkdCents : Nat :=
    (inp.eligibleTangibleAssetsHkdCents * sbieTangibleAssetRateBps) / bpsDenominator
  let sbieTotalHkdCents : Nat := sbiePayrollHkdCents + sbieTangibleAssetsHkdCents
  let cbcrThreshOpt : Option Nat :=
    if commenced then cbcrSimplifiedEtrThresholdBpsForYear fiscalYear else none
  let globeEtrFloorBps : Option Nat :=
    if decide (inp.netGlobeIncomeHkdCents > 0) then
      some ((inp.adjustedCoveredTaxesHkdCents * bpsDenominator) / inp.netGlobeIncomeHkdCents.toNat)
    else
      none
  let shBasis : SafeHarbourBasis :=
    evalSafeHarbourBasis inScope inp.cbcrSafeHarbourElected fiscalYear cbcrThreshOpt
      inp.cbcrRevenueEurCents inp.cbcrProfitBeforeTaxEurCents
      inp.cbcrProfitBeforeTaxHkdCents inp.cbcrSimplifiedCoveredTaxesHkdCents
      sbieTotalHkdCents
  let shQualified : Bool := shBasis.isQualified
  let fullGlobeReq : Bool := inScope && !shQualified
  let rawExcessProfit : Nat := (inp.netGlobeIncomeHkdCents - (sbieTotalHkdCents : Int)).toNat
  let excessProfit : Nat := if fullGlobeReq then rawExcessProfit else 0
  let topupTax : Nat :=
    if fullGlobeReq then
      evalCeilHkmttTopupCents inp.netGlobeIncomeHkdCents rawExcessProfit inp.adjustedCoveredTaxesHkdCents
    else
      0
  let notifDue : Option Nat :=
    if inScope then some notificationDueMonthsAfterFye else none
  let returnDue : Option Nat :=
    if inScope then
      some (if inp.isTransitionYear then returnTransitionYearDueMonthsAfterFye else returnStandardDueMonthsAfterFye)
    else
      none
  {
    ruleId := hkmttRuleId
    verificationTier := hkmttVerificationTier
    fiscalYear := fiscalYear
    yearsMeeting750mEurThreshold := yearsMeeting
    inPillar2Scope := inScope
    sbiePayrollRateBps := sbiePayrollRateBps
    sbieTangibleAssetRateBps := sbieTangibleAssetRateBps
    sbiePayrollHkdCents := sbiePayrollHkdCents
    sbieTangibleAssetsHkdCents := sbieTangibleAssetsHkdCents
    sbieTotalHkdCents := sbieTotalHkdCents
    cbcrSimplifiedEtrThresholdBps := cbcrThreshOpt
    safeHarbourQualified := shQualified
    safeHarbourBasis := shBasis
    fullGlobeCalculationRequired := fullGlobeReq
    globeEtrFloorBps := globeEtrFloorBps
    excessProfitHkdCents := excessProfit
    hkmttTopupTaxHkdCents := topupTax
    hkas12CurrentTopupProvisionHkdCents := topupTax
    utprInForce := hkmttUtprInForce
    portalFilingMandatory := inScope
    topupTaxNotificationDueMonthsAfterFye := notifDue
    topupTaxReturnDueMonthsAfterFye := returnDue
  }

private theorem ite_false_and {a b : Bool} {v : Nat} (ha : a = false) :
    (if (a && b) = true then v else 0) = 0 := by
  cases a
  · rfl
  · cases ha

/--
  Theorem 1 (Cap. 112 Part 4AA commencement & EUR 750M 2-of-4 scope gate):
  An MNE group enters Hong Kong Pillar Two / HKMTT scope if and only if its fiscal year starts
  on or after `2025-01-01` (`toKey ≥ 20250101`) and at least `2` of the `4` preceding fiscal
  years met the `EUR 750M` consolidated revenue threshold; whenever out of scope, both HKMTT
  top-up tax and mandatory IRD BEPS portal filing vanish.
-/
theorem eur750m_2_of_4_and_2025_commencement_scope_gate (inp : HkmttInput) :
    ((evalHkmttPillar2 inp).inPillar2Scope = true ↔
      (inp.fyStartDate.toKey ≥ 20250101 ∧
        (evalHkmttPillar2 inp).yearsMeeting750mEurThreshold ≥ 2)) ∧
    ((evalHkmttPillar2 inp).inPillar2Scope = false →
      (evalHkmttPillar2 inp).hkmttTopupTaxHkdCents = 0 ∧
        (evalHkmttPillar2 inp).portalFilingMandatory = false) := by
  constructor
  · dsimp [evalHkmttPillar2, hkmttCommencementDateKey, minQualifyingYears]
    simp [Bool.and_eq_true, decide_eq_true_eq]
  · intro hOut
    dsimp [evalHkmttPillar2] at hOut ⊢
    exact ⟨ite_false_and hOut, hOut⟩

/--
  Theorem 2 (Schedule 61 Part 3 Transitional CbCR Simplified ETR 2025 16% -> 2026 17% step-up):
  Meeting the 2026 `17%` (`1700` bps) Simplified ETR threshold strictly implies meeting the 2025
  `16%` (`1600` bps) threshold; any positive-PBT taxpayer in the `[16%, 17%)` corridor passes the
  2025 Simplified ETR Safe Harbour (`true`) while failing the 2026 step-up (`false`); and any
  MNE qualifying under a Transitional CbCR Safe Harbour incurs zero HKMTT top-up tax without
  requiring a full GloBE calculation.
-/
theorem cbcr_simplified_etr_2025_16pct_to_2026_17pct_step_up
    (pbtHkd taxHkd : Nat) (hPbtPos : pbtHkd > 0) (inp : HkmttInput) :
    (taxHkd * 10000 ≥ 1700 * pbtHkd → taxHkd * 10000 ≥ 1600 * pbtHkd) ∧
    (1600 * pbtHkd ≤ taxHkd * 10000 ∧ taxHkd * 10000 < 1700 * pbtHkd →
      satisfiesSimplifiedEtr 2025 (pbtHkd : Int) taxHkd = true ∧
        satisfiesSimplifiedEtr 2026 (pbtHkd : Int) taxHkd = false) ∧
    ((evalHkmttPillar2 inp).safeHarbourQualified = true →
      (evalHkmttPillar2 inp).hkmttTopupTaxHkdCents = 0 ∧
        (evalHkmttPillar2 inp).fullGlobeCalculationRequired = false) := by
  refine ⟨?_, ?_, ?_⟩
  · intro h17
    omega
  · rintro ⟨hGe16, hLt17⟩
    unfold satisfiesSimplifiedEtr cbcrSimplifiedEtrThresholdBpsForYear
    dsimp
    constructor
    · simp [Bool.and_eq_true, decide_eq_true_eq]
      omega
    · simp [decide_eq_false_iff_not]
      intro _
      omega
  · intro hSh
    dsimp [evalHkmttPillar2] at hSh ⊢
    rw [hSh]
    simp

private theorem sbieRates_permanent_2033 {y : Nat} (h2033 : y ≥ 2033) :
    sbiePayrollRateBpsForYear y = 500 ∧ sbieAssetRateBpsForYear y = 500 := by
  have h0 : ¬ (y < 2025) := by omega
  have h1 : y ≠ 2025 := by omega
  have h2 : y ≠ 2026 := by omega
  have h3 : y ≠ 2027 := by omega
  have h4 : y ≠ 2028 := by omega
  have h5 : y ≠ 2029 := by omega
  have h6 : y ≠ 2030 := by omega
  have h7 : y ≠ 2031 := by omega
  have h8 : y ≠ 2032 := by omega
  unfold sbiePayrollRateBpsForYear sbieAssetRateBpsForYear
  simp [h0, h1, h2, h3, h4, h5, h6, h7, h8]

private theorem sbiePayrollRate_step {y : Nat} (hy : 2025 ≤ y) :
    sbiePayrollRateBpsForYear (y + 1) ≤ sbiePayrollRateBpsForYear y := by
  have hCases :
      y = 2025 ∨ y = 2026 ∨ y = 2027 ∨ y = 2028 ∨
        y = 2029 ∨ y = 2030 ∨ y = 2031 ∨ y = 2032 ∨ y ≥ 2033 := by
    omega
  rcases hCases with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | h2033
  · decide
  · decide
  · decide
  · decide
  · decide
  · decide
  · decide
  · decide
  · rw [(sbieRates_permanent_2033 (by omega : y + 1 ≥ 2033)).1, (sbieRates_permanent_2033 h2033).1]
    exact Nat.le_refl 500

private theorem sbieAssetRate_step {y : Nat} (hy : 2025 ≤ y) :
    sbieAssetRateBpsForYear (y + 1) ≤ sbieAssetRateBpsForYear y := by
  have hCases :
      y = 2025 ∨ y = 2026 ∨ y = 2027 ∨ y = 2028 ∨
        y = 2029 ∨ y = 2030 ∨ y = 2031 ∨ y = 2032 ∨ y ≥ 2033 := by
    omega
  rcases hCases with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | h2033
  · decide
  · decide
  · decide
  · decide
  · decide
  · decide
  · decide
  · decide
  · rw [(sbieRates_permanent_2033 (by omega : y + 1 ≥ 2033)).2, (sbieRates_permanent_2033 h2033).2]
    exact Nat.le_refl 500

private theorem sbiePayrollRate_add_antitone {y : Nat} (hy : 2025 ≤ y) (d : Nat) :
    sbiePayrollRateBpsForYear (y + d) ≤ sbiePayrollRateBpsForYear y := by
  induction d with
  | zero => exact Nat.le_refl _
  | succ k ih =>
    exact Nat.le_trans (sbiePayrollRate_step (by omega : 2025 ≤ y + k)) ih

private theorem sbieAssetRate_add_antitone {y : Nat} (hy : 2025 ≤ y) (d : Nat) :
    sbieAssetRateBpsForYear (y + d) ≤ sbieAssetRateBpsForYear y := by
  induction d with
  | zero => exact Nat.le_refl _
  | succ k ih =>
    exact Nat.le_trans (sbieAssetRate_step (by omega : 2025 ≤ y + k)) ih

/--
  Theorem 3 (Schedule 62 SBIE 2025-2033+ transitional carve-out ladder antitonicity):
  Across all commenced fiscal years `2025 ≤ y1 ≤ y2`, both the payroll SBIE rate (`960 -> 500` bps)
  and tangible asset SBIE rate (`760 -> 500` bps) step down monotonically, stabilize at `500` bps
  (`5%`) from `2033` onwards, and produce an antitone total SBIE carve-out in HKD cents.
-/
theorem sbie_transitional_ladder_antitone_2025_to_2033
    (y1 y2 payroll assets : Nat) (h2025 : 2025 ≤ y1) (hLe : y1 ≤ y2) :
    sbiePayrollRateBpsForYear y2 ≤ sbiePayrollRateBpsForYear y1 ∧
      sbieAssetRateBpsForYear y2 ≤ sbieAssetRateBpsForYear y1 ∧
      (y1 ≥ 2033 →
        sbiePayrollRateBpsForYear y1 = 500 ∧ sbieAssetRateBpsForYear y1 = 500) ∧
      evalSbieTotalCents y2 payroll assets ≤ evalSbieTotalCents y1 payroll assets := by
  have hEq : y2 = y1 + (y2 - y1) := by omega
  have hPayRate : sbiePayrollRateBpsForYear y2 ≤ sbiePayrollRateBpsForYear y1 := by
    rw [hEq]
    exact sbiePayrollRate_add_antitone h2025 (y2 - y1)
  have hAstRate : sbieAssetRateBpsForYear y2 ≤ sbieAssetRateBpsForYear y1 := by
    rw [hEq]
    exact sbieAssetRate_add_antitone h2025 (y2 - y1)
  refine ⟨hPayRate, hAstRate, fun h2033 => sbieRates_permanent_2033 h2033, ?_⟩
  unfold evalSbieTotalCents evalSbiePayrollCents evalSbieAssetCents
  have hPayDiv :
      (payroll * sbiePayrollRateBpsForYear y2) / bpsDenominator ≤
        (payroll * sbiePayrollRateBpsForYear y1) / bpsDenominator :=
    Nat.div_le_div_right (Nat.mul_le_mul_left payroll hPayRate)
  have hAstDiv :
      (assets * sbieAssetRateBpsForYear y2) / bpsDenominator ≤
        (assets * sbieAssetRateBpsForYear y1) / bpsDenominator :=
    Nat.div_le_div_right (Nat.mul_le_mul_left assets hAstRate)
  exact Nat.add_le_add hPayDiv hAstDiv

private theorem evalCeilHkmttTopupCents_eq_unified
    (globeIncome : Int) (excessProfit coveredTaxes : Nat) :
    evalCeilHkmttTopupCents globeIncome excessProfit coveredTaxes =
      if globeIncome ≤ 0 then 0
      else
        let gNat := globeIncome.toNat
        ((15 * gNat - 100 * coveredTaxes) * excessProfit + 100 * gNat - 1) / (100 * gNat) := by
  unfold evalCeilHkmttTopupCents
  by_cases hG : globeIncome ≤ 0
  · have hNotPos : decide (globeIncome > 0) = false := by
      simp [decide_eq_false_iff_not]
      omega
    simp [hG, hNotPos]
  · have hPos : globeIncome > 0 := by omega
    have hDecPos : decide (globeIncome > 0) = true := decide_eq_true hPos
    have hGNatPos : globeIncome.toNat ≥ 1 := by omega
    simp only [hG, ↓reduceIte, hDecPos, Bool.true_and]
    by_cases hCond : decide (excessProfit > 0) && decide (15 * globeIncome > 100 * (coveredTaxes : Int))
    · simp [hCond]
    · simp only [hCond, Bool.false_eq_true, ↓reduceIte]
      have hZeroNumer : (15 * globeIncome.toNat - 100 * coveredTaxes) * excessProfit = 0 := by
        cases hEx : excessProfit with
        | zero => simp
        | succ k =>
          have hExDec : decide (Nat.succ k > 0) = true := decide_eq_true (Nat.succ_pos k)
          rw [hEx, hExDec, Bool.true_and] at hCond
          have hNotTax : ¬ (15 * globeIncome > 100 * (coveredTaxes : Int)) := by
            simpa [decide_eq_true_eq] using hCond
          have hSubZero : 15 * globeIncome.toNat - 100 * coveredTaxes = 0 := by omega
          rw [hSubZero, Nat.zero_mul]
      rw [hZeroNumer, Nat.zero_add]
      symm
      apply Nat.div_eq_of_lt
      omega

private theorem evalCeilHkmttTopupCents_zero_of_nonpos_or_ge_15pct
    (globeIncome : Int) (excessProfit coveredTaxes : Nat)
    (h : globeIncome ≤ 0 ∨ 15 * globeIncome ≤ 100 * (coveredTaxes : Int)) :
    evalCeilHkmttTopupCents globeIncome excessProfit coveredTaxes = 0 := by
  unfold evalCeilHkmttTopupCents
  rcases h with hNonPos | hGe15
  · have hFalse : decide (globeIncome > 0) = false := by
      simp [decide_eq_false_iff_not]
      omega
    simp [hFalse]
  · have hFalse : decide (15 * globeIncome > 100 * (coveredTaxes : Int)) = false := by
      simp [decide_eq_false_iff_not]
      omega
    simp [hFalse]

private theorem evalCeilHkmttTopupCents_antitone_taxes
    (globeIncome : Int) (excessProfit : Nat) {t1 t2 : Nat} (hLe : t1 ≤ t2) :
    evalCeilHkmttTopupCents globeIncome excessProfit t2 ≤
      evalCeilHkmttTopupCents globeIncome excessProfit t1 := by
  rw [evalCeilHkmttTopupCents_eq_unified, evalCeilHkmttTopupCents_eq_unified]
  split
  · exact Nat.le_refl 0
  · dsimp
    have hGap : 15 * globeIncome.toNat - 100 * t2 ≤ 15 * globeIncome.toNat - 100 * t1 := by
      omega
    have hMul :
        (15 * globeIncome.toNat - 100 * t2) * excessProfit ≤
          (15 * globeIncome.toNat - 100 * t1) * excessProfit :=
      Nat.mul_le_mul_right excessProfit hGap
    have hNumer :
        (15 * globeIncome.toNat - 100 * t2) * excessProfit + 100 * globeIncome.toNat - 1 ≤
          (15 * globeIncome.toNat - 100 * t1) * excessProfit + 100 * globeIncome.toNat - 1 := by
      omega
    exact Nat.div_le_div_right hNumer

private theorem ite_zero_of_zero {c : Bool} {v : Nat} (hv : v = 0) :
    (if c = true then v else 0) = 0 := by
  cases c <;> simp [hv]

private theorem ite_le_ite_of_le (c : Bool) {a b : Nat} (h : a ≤ b) :
    (if c = true then a else 0) ≤ (if c = true then b else 0) := by
  cases c
  · exact Nat.le_refl 0
  · exact h

/--
  Theorem 4 (Cap. 112 Part 4AA & HKAS 12 ceiling top-up tax properties):
  - HKAS 12 current top-up tax provision equals HKMTT top-up tax cent-for-cent;
  - HKMTT top-up tax is zero whenever Net GloBE Income is non-positive (`≤ 0`) or Adjusted
    Covered Taxes achieve at least the `15%` GloBE minimum ETR (`15 * globeIncome ≤ 100 * taxes`);
  - HKMTT top-up tax is antitone (monotonically non-increasing) in Adjusted Covered Taxes.
-/
theorem hkmtt_ceil_topup_zero_above_15pct_and_antitone_in_covered_taxes
    (inp : HkmttInput) (t1 t2 : Nat) (hTaxLe : t1 ≤ t2) :
    (evalHkmttPillar2 inp).hkas12CurrentTopupProvisionHkdCents =
      (evalHkmttPillar2 inp).hkmttTopupTaxHkdCents ∧
    ((inp.netGlobeIncomeHkdCents ≤ 0 ∨
        15 * inp.netGlobeIncomeHkdCents ≤ 100 * (inp.adjustedCoveredTaxesHkdCents : Int)) →
      (evalHkmttPillar2 inp).hkmttTopupTaxHkdCents = 0) ∧
    (evalHkmttPillar2 { inp with adjustedCoveredTaxesHkdCents := t2 }).hkmttTopupTaxHkdCents ≤
      (evalHkmttPillar2 { inp with adjustedCoveredTaxesHkdCents := t1 }).hkmttTopupTaxHkdCents := by
  refine ⟨rfl, ?_, ?_⟩
  · intro hZeroCond
    dsimp [evalHkmttPillar2]
    exact ite_zero_of_zero
      (evalCeilHkmttTopupCents_zero_of_nonpos_or_ge_15pct
        inp.netGlobeIncomeHkdCents _ inp.adjustedCoveredTaxesHkdCents hZeroCond)
  · dsimp [evalHkmttPillar2]
    exact ite_le_ite_of_le _ (evalCeilHkmttTopupCents_antitone_taxes inp.netGlobeIncomeHkdCents _ hTaxLe)

/--
  Theorem 5 (Cap. 112 Part 4AA mandatory IRD BEPS Portal filing deadlines):
  Every in-scope MNE group (`inPillar2Scope = true`) must file via the IRD BEPS Portal—even
  when HKMTT top-up tax is zero under a CbCR Safe Harbour or `≥ 15%` GloBE ETR—with Top-Up Tax
  Notification due `6` months after fiscal year-end and Top-Up Tax Return due `18` months after
  fiscal year-end in a transition year (`15` months otherwise).
-/
theorem in_scope_portal_filing_mandatory_even_at_zero_topup (inp : HkmttInput) :
    (evalHkmttPillar2 inp).inPillar2Scope = true →
      (evalHkmttPillar2 inp).portalFilingMandatory = true ∧
        (evalHkmttPillar2 inp).topupTaxNotificationDueMonthsAfterFye = some 6 ∧
        (evalHkmttPillar2 inp).topupTaxReturnDueMonthsAfterFye =
          some (if inp.isTransitionYear then 18 else 15) := by
  intro hIn
  dsimp [evalHkmttPillar2, notificationDueMonthsAfterFye,
    returnTransitionYearDueMonthsAfterFye, returnStandardDueMonthsAfterFye] at hIn ⊢
  rw [hIn]
  simp

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def isNoneSentinel (s : String) : Bool :=
  let t := s.trimAscii.toString
  t == "none" || t == "None" || t == "null"

private def parseBoundedNat (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n =>
    if n ≤ signedCentsBound then
      .ok n
    else
      .error s!"Field '{label}' must be an integer in 0..{signedCentsBound}."
  | none =>
    .error s!"Field '{label}' must be an integer in 0..{signedCentsBound}."

private def parseBoundedSignedInt (label s : String) : Except String Int :=
  match String.toInt? s.trimAscii.toString with
  | some z =>
    let bound : Int := (signedCentsBound : Int)
    if -bound ≤ z && z ≤ bound then
      .ok z
    else
      .error s!"Field '{label}' must be a signed integer in -{signedCentsBound}..{signedCentsBound}."
  | none =>
    .error s!"Field '{label}' must be a signed integer in -{signedCentsBound}..{signedCentsBound}."

private def parseOptBoundedNat (label s : String) : Except String (Option Nat) :=
  if isNoneSentinel s then
    .ok none
  else
    (parseBoundedNat label s).map some

private def parseOptBoundedSignedInt (label s : String) : Except String (Option Int) :=
  if isNoneSentinel s then
    .ok none
  else
    (parseBoundedSignedInt label s).map some

private def parseIsoDateStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseRev4CsvStrict (rev4Csv : String) : Except String (List Nat) := do
  let trimmed := rev4Csv.trimAscii.toString
  if trimmed.isEmpty then
    .error "Field 'preceding_4yr_consolidated_revenues_eur_cents' must be a list of exactly 4 integers."
  else
    let parts := trimmed.splitOn ","
    if parts.length != precedingWindowYears then
      .error "Field 'preceding_4yr_consolidated_revenues_eur_cents' must be a list of exactly 4 integers."
    else
      parts.mapM (parseBoundedNat "preceding_4yr_consolidated_revenues_eur_cents")

private def parseFlagsMask2Bit (s : String) : Except String (Bool × Bool) :=
  match String.toNat? s.trimAscii.toString with
  | some flags =>
    if flags > 3 then
      .error s!"flags_mask out of range (expected 0..3): {flags}"
    else
      let isTrans := (flags &&& 1) != 0
      let cbcrElected := (flags &&& 2) != 0
      .ok (isTrans, cbcrElected)
  | none =>
    .error s!"Invalid non-negative integer for flags_mask: {s}"

/-- Serialize an `HkmttResult` into its canonical Proof-Carrying JSON receipt. -/
def renderHkmttJsonReceipt (r : HkmttResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr r.ruleId),
    ("verification_tier", jStr r.verificationTier),
    ("fiscal_year", jNat r.fiscalYear),
    ("years_meeting_750m_eur_threshold", jNat r.yearsMeeting750mEurThreshold),
    ("in_pillar2_scope", jBool r.inPillar2Scope),
    ("sbie_payroll_rate_bps", jNat r.sbiePayrollRateBps),
    ("sbie_tangible_asset_rate_bps", jNat r.sbieTangibleAssetRateBps),
    ("sbie_payroll_hkd_cents", jNat r.sbiePayrollHkdCents),
    ("sbie_tangible_assets_hkd_cents", jNat r.sbieTangibleAssetsHkdCents),
    ("sbie_total_hkd_cents", jNat r.sbieTotalHkdCents),
    ("cbcr_simplified_etr_threshold_bps", jOptNat r.cbcrSimplifiedEtrThresholdBps),
    ("safe_harbour_qualified", jBool r.safeHarbourQualified),
    ("safe_harbour_basis", jStr r.safeHarbourBasis.toSlug),
    ("full_globe_calculation_required", jBool r.fullGlobeCalculationRequired),
    ("globe_etr_floor_bps", jOptNat r.globeEtrFloorBps),
    ("excess_profit_hkd_cents", jNat r.excessProfitHkdCents),
    ("hkmtt_topup_tax_hkd_cents", jNat r.hkmttTopupTaxHkdCents),
    ("hkas12_current_topup_provision_hkd_cents", jNat r.hkas12CurrentTopupProvisionHkdCents),
    ("utpr_in_force", jBool r.utprInForce),
    ("portal_filing_mandatory", jBool r.portalFilingMandatory),
    ("topup_tax_notification_due_months_after_fye", jOptNat r.topupTaxNotificationDueMonthsAfterFye),
    ("topup_tax_return_due_months_after_fye", jOptNat r.topupTaxReturnDueMonthsAfterFye),
    ("lean_theorems", jArr (hkmttPillar2LeanTheorems.map jStr))
  ]

/--
  CLI entrypoint for Cap. 112 Part 4AA BEPS 2.0 Pillar Two 15% HKMTT:
  - `fyStartIso`: `YYYY-MM-DD`
  - `rev4Csv`: 4 `,`-separated `Nat` EUR cent amounts (`0..10^15`)
  - `flagsStr`: 2-bit `Nat` mask (`bit 0`: `is_transition_year`, `bit 1`: `cbcr_safe_harbour_elected`)
  - `cbcrRevStr`, `cbcrPbtEurStr`, `cbcrPbtHkdStr`, `cbcrTaxHkdStr`: `"none"` or integer cent values
    (enforces mandatory CbCR fields when `cbcr_safe_harbour_elected = true` in FY `2025` or `2026`)
  - `globeIncHkdStr`: signed HKD cents (`-10^15..10^15`)
  - `covTaxHkdStr`, `payrollHkdStr`, `assetsHkdStr`: non-negative HKD cents (`0..10^15`)
-/
def evalHkmttPillar2Cli
    (fyStartIso rev4Csv flagsStr cbcrRevStr cbcrPbtEurStr cbcrPbtHkdStr cbcrTaxHkdStr
      globeIncHkdStr covTaxHkdStr payrollHkdStr assetsHkdStr : String) :
    Except String String := do
  let fyStart ← parseIsoDateStrict "fiscal_year_start_date" fyStartIso
  let revs ← parseRev4CsvStrict rev4Csv
  let (isTrans, cbcrElected) ← parseFlagsMask2Bit flagsStr
  let cbcrRevOpt ← parseOptBoundedNat "cbcr_revenue_eur_cents" cbcrRevStr
  let cbcrPbtEurOpt ← parseOptBoundedSignedInt "cbcr_profit_before_tax_eur_cents" cbcrPbtEurStr
  let cbcrPbtHkdOpt ← parseOptBoundedSignedInt "cbcr_profit_before_tax_hkd_cents" cbcrPbtHkdStr
  let cbcrTaxHkdOpt ← parseOptBoundedNat "cbcr_simplified_covered_taxes_hkd_cents" cbcrTaxHkdStr
  let globeInc ← parseBoundedSignedInt "net_globe_income_hkd_cents" globeIncHkdStr
  let covTax ← parseBoundedNat "adjusted_covered_taxes_hkd_cents" covTaxHkdStr
  let payroll ← parseBoundedNat "eligible_payroll_hkd_cents" payrollHkdStr
  let assets ← parseBoundedNat "eligible_tangible_assets_hkd_cents" assetsHkdStr
  let commenced : Bool := decide (fyStart.toKey ≥ hkmttCommencementDateKey)
  let cbcrThreshOpt : Option Nat :=
    if commenced then cbcrSimplifiedEtrThresholdBpsForYear fyStart.year else none
  if cbcrElected && cbcrThreshOpt.isSome then
    let missing0 : List String :=
      if cbcrRevOpt.isNone then ["cbcr_revenue_eur_cents"] else []
    let missing1 : List String :=
      missing0 ++ (if cbcrPbtEurOpt.isNone then ["cbcr_profit_before_tax_eur_cents"] else [])
    let missing2 : List String :=
      missing1 ++ (if cbcrPbtHkdOpt.isNone then ["cbcr_profit_before_tax_hkd_cents"] else [])
    let missingFields : List String :=
      missing2 ++ (if cbcrTaxHkdOpt.isNone then ["cbcr_simplified_covered_taxes_hkd_cents"] else [])
    if !missingFields.isEmpty then
      throw ("Missing required CbCR Safe Harbour field(s) for active Transitional CbCR window: " ++
        String.intercalate ", " missingFields)
  let r := evalHkmttPillar2 {
    fyStartDate := fyStart
    preceding4YrConsolidatedRevenuesEurCents := revs
    isTransitionYear := isTrans
    cbcrSafeHarbourElected := cbcrElected
    cbcrRevenueEurCents := cbcrRevOpt
    cbcrProfitBeforeTaxEurCents := cbcrPbtEurOpt
    cbcrProfitBeforeTaxHkdCents := cbcrPbtHkdOpt
    cbcrSimplifiedCoveredTaxesHkdCents := cbcrTaxHkdOpt
    netGlobeIncomeHkdCents := globeInc
    adjustedCoveredTaxesHkdCents := covTax
    eligiblePayrollHkdCents := payroll
    eligibleTangibleAssetsHkdCents := assets
  }
  .ok (renderHkmttJsonReceipt r)

end HKRules.Rules.IRD.BepsHkmtt2025
