/-
  HKRules.Rules.HKMA.MortgageLtvDsr
  Clean-room formalization of Hong Kong Monetary Authority (HKMA) macroprudential
  property mortgage LTV, DSR, and tenor gates together with HKMC Insurance Limited
  Mortgage Insurance Programme (MIP) high-LTV overlays (`hkma_mortgage_ltv_dsr.py`):
  - Minimum supported application cutoff `2024-02-28` (+200 bps stress-test suspension)
  - `2024-10-16` uniform `70%` (`7000` bps) LTV and `50%` (`5000` bps) DSR regime across
    residential, non-residential, net-worth, and multiple-mortgage applications (0 haircut)
  - `2024-02-28..2024-10-15` pre-uniform tiered residential transitional caps
    (single-mortgage `HK$30M -> HK$35M` capped at `HK$21M`; multi-mortgage `HK$30M -> HK$36M`
    capped at `HK$18M`), `1000` bps multiple-mortgage haircut, non-residential `70%` base,
    net-worth `60%` base, and `50%` / `40%` DSR split
  - HKMC MIP completed self-occupied residential overlays (`mip_90pct` up to `HK$10M` with
    `HK$9M` notch cap to `HK$11.25M` for first-time salaried owners; `mip_80pct` up to `HK$15M`
    with `max(HK$12M, base_bank_max_loan)` notch cap to `HK$17.15M`)
  - Exact integer cent arithmetic and cross-multiplied DSR gate (`180`m standalone car-park
    vs `360`m standard repayment tenor ceiling)
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.HKMA.MortgageLtvDsr

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `eval_hk_mortgage_ltv_dsr` in `hkma_mortgage_ltv_dsr.py`. -/
def mortgageRuleId : String := "hkma.prudential.mortgage_ltv_dsr"

/-- Verification tier emitted by the Lean 4 kernel-verified evaluator. -/
def mortgageVerificationTier : String := "tier3_lean4_proved"

/-- Minimum supported application date key (`2024-02-28`, HKMA +200 bps stress-test suspension). -/
def minSupportedDateKey : Nat := 20240228

/-- Effective date key for HKMA uniform `70%` LTV and `50%` DSR regime (`2024-10-16`). -/
def uniformRegimeDateKey : Nat := 20241016

/-- Basis-point denominator representing `100%` (`10000` bps). -/
def bpsDenominator : Nat := 10000

/-- Upper integer bound enforced at the CLI boundary (`10^15`). -/
def maxCentBound : Nat := 1000000000000000

/-- Standard maximum mortgage repayment tenor in months (`360` months = 30 years). -/
def standardMaxTenorMonths : Nat := 360

/-- Standalone car-park maximum mortgage repayment tenor in months (`180` months = 15 years). -/
def carParkMaxTenorMonths : Nat := 180

/-- Pre-uniform self-occupied residential `70%` LTV threshold (`HK$30M` = `3,000,000,000` cents). -/
def preRes70MaxValCents : Nat := 3000000000

/-- Pre-uniform single-mortgage self-occupied transitional ceiling (`HK$35M` = `3,500,000,000` cents). -/
def preResTransMaxValCents : Nat := 3500000000

/-- Pre-uniform single-mortgage self-occupied transitional loan cap (`HK$21M` = `2,100,000,000` cents). -/
def preResTransLoanCapCents : Nat := 2100000000

/-- Pre-uniform multi-mortgage self-occupied transitional ceiling (`HK$36M` = `3,600,000,000` cents). -/
def preResMultiTransMaxValCents : Nat := 3600000000

/-- Pre-uniform multi-mortgage self-occupied transitional loan cap (`HK$18M` = `1,800,000,000` cents). -/
def preResMultiTransLoanCapCents : Nat := 1800000000

/-- HKMC MIP first-time salaried `90%` LTV property value ceiling (`HK$10M` = `1,000,000,000` cents). -/
def mip90MaxValCents : Nat := 1000000000

/-- HKMC MIP first-time salaried `HK$9M` notch property value ceiling (`HK$11.25M` = `1,125,000,000` cents). -/
def mip9mNotchMaxValCents : Nat := 1125000000

/-- HKMC MIP first-time salaried `HK$9M` notch loan cap (`900,000,000` cents). -/
def mip9mNotchLoanCapCents : Nat := 900000000

/-- HKMC MIP general `80%` LTV property value ceiling (`HK$15M` = `1,500,000,000` cents). -/
def mip80MaxValCents : Nat := 1500000000

/-- HKMC MIP general `HK$12M` notch property value ceiling (`HK$17.15M` = `1,715,000,000` cents). -/
def mip12mNotchMaxValCents : Nat := 1715000000

/-- HKMC MIP general `HK$12M` notch loan cap (`1,200,000,000` cents). -/
def mip12mNotchLoanCapCents : Nat := 1200000000

/-- Property categories covered by HKMA macroprudential mortgage rules. -/
inductive PropertyType where
  | residentialCompleted
  | residentialUncompleted
  | commercial
  | industrial
  | standaloneCarPark
  deriving Repr, DecidableEq

/-- Canonical JSON wire slug for `PropertyType`. -/
def PropertyType.toSlug : PropertyType → String
  | .residentialCompleted => "residential_completed"
  | .residentialUncompleted => "residential_uncompleted"
  | .commercial => "commercial"
  | .industrial => "industrial"
  | .standaloneCarPark => "standalone_car_park"

/-- Whether a `PropertyType` belongs to `RESIDENTIAL_TYPES`. -/
def PropertyType.isResidential : PropertyType → Bool
  | .residentialCompleted => true
  | .residentialUncompleted => true
  | _ => false

/-- Parse wire string into `PropertyType`. -/
def parsePropertyType (s : String) : Option PropertyType :=
  match s.trimAscii.toString with
  | "residential_completed" => some .residentialCompleted
  | "residential_uncompleted" => some .residentialUncompleted
  | "commercial" => some .commercial
  | "industrial" => some .industrial
  | "standalone_car_park" => some .standaloneCarPark
  | _ => none

/-- HKMA mortgage underwriting assessment basis. -/
inductive AssessmentBasis where
  | incomeDsr
  | netWorth
  deriving Repr, DecidableEq

/-- Canonical JSON wire slug for `AssessmentBasis`. -/
def AssessmentBasis.toSlug : AssessmentBasis → String
  | .incomeDsr => "income_dsr"
  | .netWorth => "net_worth"

/-- Parse wire string into `AssessmentBasis`. -/
def parseAssessmentBasis (s : String) : Option AssessmentBasis :=
  match s.trimAscii.toString with
  | "income_dsr" => some .incomeDsr
  | "net_worth" => some .netWorth
  | _ => none

/-- Structured input for HKMA macroprudential LTV / DSR / tenor & HKMC MIP evaluation. -/
structure MortgageInput where
  appDate : YMD
  propertyType : PropertyType
  propertyValueCents : Nat
  requestedLoanCents : Nat
  requestedTenorMonths : Nat := 360
  isSelfOccupied : Bool
  assessmentBasis : AssessmentBasis := .incomeDsr
  existingMortgagesCount : Nat := 0
  isMipRequested : Bool := false
  isFirstTimeHkOwner : Bool := false
  hasRegularSalariedIncome : Bool := false
  grossMonthlyIncomeCents : Nat := 0
  newMortgageMonthlyPaymentCents : Nat := 0
  otherMonthlyDebtServiceCents : Nat := 0

/-- Deterministic output record mirroring `eval_hk_mortgage_ltv_dsr` in `hkma_mortgage_ltv_dsr.py`. -/
structure MortgageResult where
  ruleId : String
  verificationTier : String
  applicationDate : String
  propertyType : PropertyType
  assessmentBasis : AssessmentBasis
  regimeApplied : String
  stressTest200bpsRequired : Bool
  multipleMortgageHaircutApplied : Bool
  mipTierApplied : String
  mipNotchCapApplied : Bool
  baseBankMaxLtvBps : Nat
  effectiveMaxLtvBpsFloor : Nat
  maxLoanCents : Nat
  ltvPass : Bool
  maxDsrBps : Option Nat
  actualDsrBpsFloor : Option Nat
  dsrPass : Bool
  maxTenorMonths : Nat
  tenorPass : Bool
  eligible : Bool

/-- Maximum mortgage tenor in months (`180` for standalone car parks, `360` otherwise). -/
def evalMaxTenorMonths : PropertyType → Nat
  | .standaloneCarPark => 180
  | _ => 360

/-- Pre-uniform single-mortgage self-occupied residential max loan curve (`HK$30M -> HK$35M @ HK$21M`). -/
def evalPreSingleResLoanCents (v : Nat) : Nat :=
  if decide (v ≤ preRes70MaxValCents) then
    (v * 7000) / bpsDenominator
  else if decide (v ≤ preResTransMaxValCents) then
    preResTransLoanCapCents
  else
    (v * 6000) / bpsDenominator

/-- Pre-uniform multi-mortgage self-occupied residential max loan curve (`HK$30M -> HK$36M @ HK$18M`). -/
def evalPreMultiResLoanCents (v : Nat) : Nat :=
  if decide (v ≤ preRes70MaxValCents) then
    (v * 6000) / bpsDenominator
  else if decide (v ≤ preResMultiTransMaxValCents) then
    preResMultiTransLoanCapCents
  else
    (v * 5000) / bpsDenominator

/-- Evaluate `baseBankMaxLtvBps` across uniform (`>= 2024-10-16`) and pre-uniform tiered schedules. -/
def evalBaseBankLtvBps
    (isUniform : Bool) (pt : PropertyType) (basis : AssessmentBasis)
    (isSelf multiHaircut : Bool) (v : Nat) : Nat :=
  if isUniform then
    7000
  else
    match basis with
    | .netWorth => if multiHaircut then 5000 else 6000
    | .incomeDsr =>
      if pt.isResidential then
        if isSelf then
          if multiHaircut then
            if decide (v ≤ preRes70MaxValCents) then
              6000
            else if decide (v ≤ preResMultiTransMaxValCents) then
              (preResMultiTransLoanCapCents * bpsDenominator) / v
            else
              5000
          else
            if decide (v ≤ preRes70MaxValCents) then
              7000
            else if decide (v ≤ preResTransMaxValCents) then
              (preResTransLoanCapCents * bpsDenominator) / v
            else
              6000
        else
          if multiHaircut then 5000 else 6000
      else
        if multiHaircut then 6000 else 7000

/-- Evaluate `baseBankMaxLoanCents` across uniform (`>= 2024-10-16`) and pre-uniform tiered schedules. -/
def evalBaseBankLoanCents
    (isUniform : Bool) (pt : PropertyType) (basis : AssessmentBasis)
    (isSelf multiHaircut : Bool) (v : Nat) : Nat :=
  if isUniform then
    (v * 7000) / bpsDenominator
  else
    match basis with
    | .netWorth =>
      (v * (if multiHaircut then 5000 else 6000)) / bpsDenominator
    | .incomeDsr =>
      if pt.isResidential then
        if isSelf then
          if multiHaircut then
            evalPreMultiResLoanCents v
          else
            evalPreSingleResLoanCents v
        else
          (v * (if multiHaircut then 5000 else 6000)) / bpsDenominator
      else
        (v * (if multiHaircut then 6000 else 7000)) / bpsDenominator

/-- Base HKMC MIP eligibility gate excluding property value ceiling. -/
def isMipGateEligible
    (isMipReq : Bool) (pt : PropertyType) (isSelf : Bool)
    (basis : AssessmentBasis) (existingCnt : Nat) : Bool :=
  isMipReq && (pt == .residentialCompleted) && isSelf &&
    (basis == .incomeDsr) && (existingCnt == 0)

/-- Evaluate `mipTierApplied` string slug (`none`, `mip_90pct`, `mip_9m_notch`, `mip_80pct`, `mip_12m_notch`). -/
def evalMipTierApplied
    (mipGate isFirstTime hasSalaried : Bool) (v : Nat) : String :=
  if mipGate && decide (v ≤ mip12mNotchMaxValCents) then
    if isFirstTime && hasSalaried && decide (v ≤ mip9mNotchMaxValCents) then
      if decide (v ≤ mip90MaxValCents) then
        "mip_90pct"
      else
        "mip_9m_notch"
    else if decide (v ≤ mip80MaxValCents) then
      "mip_80pct"
    else
      "mip_12m_notch"
  else
    "none"

/-- Evaluate `mipNotchCapApplied` boolean flag. -/
def evalMipNotchCapApplied
    (mipGate isFirstTime hasSalaried : Bool) (v : Nat) : Bool :=
  if mipGate && decide (v ≤ mip12mNotchMaxValCents) then
    if isFirstTime && hasSalaried && decide (v ≤ mip9mNotchMaxValCents) then
      if decide (v ≤ mip90MaxValCents) then
        false
      else
        true
    else if decide (v ≤ mip80MaxValCents) then
      false
    else
      true
  else
    false

/-- Active HKMC MIP first-time salaried max loan curve (`<= 17.15M`). -/
def evalMipFirstTimeLoanCents (v baseLoan : Nat) : Nat :=
  if decide (v ≤ mip9mNotchMaxValCents) then
    if decide (v ≤ mip90MaxValCents) then
      (v * 9000) / bpsDenominator
    else
      mip9mNotchLoanCapCents
  else if decide (v ≤ mip80MaxValCents) then
    (v * 8000) / bpsDenominator
  else
    Nat.max mip12mNotchLoanCapCents baseLoan

/-- Active HKMC MIP general max loan curve (`<= 17.15M`). -/
def evalMipGeneralLoanCents (v baseLoan : Nat) : Nat :=
  if decide (v ≤ mip80MaxValCents) then
    (v * 8000) / bpsDenominator
  else
    Nat.max mip12mNotchLoanCapCents baseLoan

/-- Evaluate final `maxLoanCents` combining `baseLoan` with any active HKMC MIP overlay. -/
def evalMaxLoanCents
    (mipGate isFirstTime hasSalaried : Bool) (v baseLoan : Nat) : Nat :=
  if mipGate && decide (v ≤ mip12mNotchMaxValCents) then
    if isFirstTime && hasSalaried then
      evalMipFirstTimeLoanCents v baseLoan
    else
      evalMipGeneralLoanCents v baseLoan
  else
    baseLoan

/-- Direct `maxLoanCents` evaluator from `MortgageInput`. -/
def evalInputMaxLoanCents (inp : MortgageInput) : Nat :=
  let isUniform := decide (inp.appDate.toKey ≥ 20241016)
  let multiHaircut := if isUniform then false else decide (inp.existingMortgagesCount > 0)
  let baseLoan :=
    evalBaseBankLoanCents isUniform inp.propertyType inp.assessmentBasis
      inp.isSelfOccupied multiHaircut inp.propertyValueCents
  let mipGate :=
    isMipGateEligible inp.isMipRequested inp.propertyType inp.isSelfOccupied
      inp.assessmentBasis inp.existingMortgagesCount
  evalMaxLoanCents mipGate inp.isFirstTimeHkOwner inp.hasRegularSalariedIncome
    inp.propertyValueCents baseLoan

/-- Evaluate `maxDsrBps` (`none` under `net_worth`; `some 5000` or `some 4000` under `income_dsr`). -/
def evalMaxDsrBps
    (isUniform nonSelfOrMulti : Bool) : AssessmentBasis → Option Nat
  | .netWorth => none
  | .incomeDsr =>
    some (if isUniform then 5000 else if nonSelfOrMulti then 4000 else 5000)

/-- Evaluate `actualDsrBpsFloor` (`none` under `net_worth`; floored bps under `income_dsr`). -/
def evalActualDsrBpsFloor
    (totalDebt grossInc : Nat) : AssessmentBasis → Option Nat
  | .netWorth => none
  | .incomeDsr => some ((totalDebt * bpsDenominator) / grossInc)

/-- Evaluate cross-multiplied `dsrPass` (`true` under `net_worth`). -/
def evalDsrPass
    (isUniform nonSelfOrMulti : Bool) (totalDebt grossInc : Nat) : AssessmentBasis → Bool
  | .netWorth => true
  | .incomeDsr =>
    let maxDsr := if isUniform then 5000 else if nonSelfOrMulti then 4000 else 5000
    decide (totalDebt * 10000 ≤ maxDsr * grossInc)

/--
  Deterministic HKMA macroprudential LTV / DSR / tenor & HKMC MIP evaluator,
  mirroring `eval_hk_mortgage_ltv_dsr` in `hk_rules_mcp/rules/hkma_mortgage_ltv_dsr.py`.
-/
def evalMortgageLtvDsr (inp : MortgageInput) : MortgageResult :=
  let maxTenor := evalMaxTenorMonths inp.propertyType
  let tenorPass := decide (inp.requestedTenorMonths ≤ maxTenor)
  let isUniform := decide (inp.appDate.toKey ≥ 20241016)
  let regimeApplied :=
    if isUniform then
      "2024-10-16_uniform_70_50"
    else
      "2024-02-28_to_2024-10-15_tiered"
  let multiHaircut :=
    if isUniform then
      false
    else
      decide (inp.existingMortgagesCount > 0)
  let nonSelfOrMulti := (!inp.isSelfOccupied) || multiHaircut
  let baseBankMaxLtvBps :=
    evalBaseBankLtvBps isUniform inp.propertyType inp.assessmentBasis
      inp.isSelfOccupied multiHaircut inp.propertyValueCents
  let mipGate :=
    isMipGateEligible inp.isMipRequested inp.propertyType inp.isSelfOccupied
      inp.assessmentBasis inp.existingMortgagesCount
  let mipTierApplied :=
    evalMipTierApplied mipGate inp.isFirstTimeHkOwner inp.hasRegularSalariedIncome
      inp.propertyValueCents
  let mipNotchCapApplied :=
    evalMipNotchCapApplied mipGate inp.isFirstTimeHkOwner inp.hasRegularSalariedIncome
      inp.propertyValueCents
  let maxLoanCents := evalInputMaxLoanCents inp
  let effectiveMaxLtvBpsFloor := (maxLoanCents * bpsDenominator) / inp.propertyValueCents
  let ltvPass := decide (inp.requestedLoanCents ≤ maxLoanCents)
  let totalDebt := inp.newMortgageMonthlyPaymentCents + inp.otherMonthlyDebtServiceCents
  let maxDsrBps := evalMaxDsrBps isUniform nonSelfOrMulti inp.assessmentBasis
  let actualDsrBpsFloor := evalActualDsrBpsFloor totalDebt inp.grossMonthlyIncomeCents inp.assessmentBasis
  let dsrPass := evalDsrPass isUniform nonSelfOrMulti totalDebt inp.grossMonthlyIncomeCents inp.assessmentBasis
  let eligible := ltvPass && dsrPass && tenorPass
  {
    ruleId := mortgageRuleId
    verificationTier := mortgageVerificationTier
    applicationDate := inp.appDate.toISO
    propertyType := inp.propertyType
    assessmentBasis := inp.assessmentBasis
    regimeApplied := regimeApplied
    stressTest200bpsRequired := false
    multipleMortgageHaircutApplied := multiHaircut
    mipTierApplied := mipTierApplied
    mipNotchCapApplied := mipNotchCapApplied
    baseBankMaxLtvBps := baseBankMaxLtvBps
    effectiveMaxLtvBpsFloor := effectiveMaxLtvBpsFloor
    maxLoanCents := maxLoanCents
    ltvPass := ltvPass
    maxDsrBps := maxDsrBps
    actualDsrBpsFloor := actualDsrBpsFloor
    dsrPass := dsrPass
    maxTenorMonths := maxTenor
    tenorPass := tenorPass
    eligible := eligible
  }

/-! ## Private O(1) Field Projection Lemmas -/

private theorem res_regimeApplied (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).regimeApplied =
      (if decide (inp.appDate.toKey ≥ 20241016) then "2024-10-16_uniform_70_50"
       else "2024-02-28_to_2024-10-15_tiered") := rfl

private theorem res_stressTest (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).stressTest200bpsRequired = false := rfl

private theorem res_multiHaircut (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).multipleMortgageHaircutApplied =
      (if decide (inp.appDate.toKey ≥ 20241016) then false
       else decide (inp.existingMortgagesCount > 0)) := rfl

private theorem res_baseBankLtv (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).baseBankMaxLtvBps =
      evalBaseBankLtvBps (decide (inp.appDate.toKey ≥ 20241016)) inp.propertyType
        inp.assessmentBasis inp.isSelfOccupied
        (if decide (inp.appDate.toKey ≥ 20241016) then false else decide (inp.existingMortgagesCount > 0))
        inp.propertyValueCents := rfl

private theorem res_maxLoanCents (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).maxLoanCents = evalInputMaxLoanCents inp := rfl

private theorem res_mipTierApplied (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).mipTierApplied =
      evalMipTierApplied
        (isMipGateEligible inp.isMipRequested inp.propertyType inp.isSelfOccupied
          inp.assessmentBasis inp.existingMortgagesCount)
        inp.isFirstTimeHkOwner inp.hasRegularSalariedIncome inp.propertyValueCents := rfl

private theorem res_maxDsrBps (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).maxDsrBps =
      evalMaxDsrBps (decide (inp.appDate.toKey ≥ 20241016))
        ((!inp.isSelfOccupied) || (if decide (inp.appDate.toKey ≥ 20241016) then false else decide (inp.existingMortgagesCount > 0)))
        inp.assessmentBasis := rfl

private theorem res_actualDsrFloor (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).actualDsrBpsFloor =
      evalActualDsrBpsFloor (inp.newMortgageMonthlyPaymentCents + inp.otherMonthlyDebtServiceCents)
        inp.grossMonthlyIncomeCents inp.assessmentBasis := rfl

private theorem res_dsrPass (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).dsrPass =
      evalDsrPass (decide (inp.appDate.toKey ≥ 20241016))
        ((!inp.isSelfOccupied) || (if decide (inp.appDate.toKey ≥ 20241016) then false else decide (inp.existingMortgagesCount > 0)))
        (inp.newMortgageMonthlyPaymentCents + inp.otherMonthlyDebtServiceCents)
        inp.grossMonthlyIncomeCents inp.assessmentBasis := rfl

private theorem res_maxTenor (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).maxTenorMonths = evalMaxTenorMonths inp.propertyType := rfl

private theorem res_tenorPass (inp : MortgageInput) :
    (evalMortgageLtvDsr inp).tenorPass =
      decide (inp.requestedTenorMonths ≤ evalMaxTenorMonths inp.propertyType) := rfl

/-! ## Private O(1) Structural Division & Monotonicity Helpers -/

private theorem if_t {α : Type} (a b : α) : (if (true = true) then a else b) = a := rfl

private theorem if_f {α : Type} (a b : α) : (if (false = true) then a else b) = b := rfl

private theorem gt_to_succ_le {v b : Nat} (h : ¬ (v ≤ b)) : b + 1 ≤ v :=
  Nat.succ_le_of_lt (Nat.lt_of_not_ge h)

private theorem div_bps_mono {v1 v2 bps1 bps2 : Nat}
    (hv : v1 ≤ v2) (hbps : bps1 ≤ bps2) :
    (v1 * bps1) / bpsDenominator ≤ (v2 * bps2) / bpsDenominator :=
  Nat.div_le_div_right (Nat.mul_le_mul hv hbps)

private theorem div_bps_le_of_le {v k bps cap : Nat}
    (hv : v ≤ k) (hCap : (k * bps) / bpsDenominator ≤ cap) :
    (v * bps) / bpsDenominator ≤ cap :=
  Nat.le_trans (Nat.div_le_div_right (Nat.mul_le_mul_right bps hv)) hCap

private theorem le_div_bps_of_le {k v bps cap : Nat}
    (hv : k ≤ v) (hCap : cap ≤ (k * bps) / bpsDenominator) :
    cap ≤ (v * bps) / bpsDenominator :=
  Nat.le_trans hCap (Nat.div_le_div_right (Nat.mul_le_mul_right bps hv))

private theorem preSingleRes_monotone {v1 v2 : Nat} (hLe : v1 ≤ v2) :
    evalPreSingleResLoanCents v1 ≤ evalPreSingleResLoanCents v2 := by
  unfold evalPreSingleResLoanCents
  by_cases h1_30 : v1 ≤ preRes70MaxValCents
  · rw [decide_eq_true h1_30, if_t]
    have hCap1 : (v1 * 7000) / bpsDenominator ≤ preResTransLoanCapCents :=
      div_bps_le_of_le h1_30 (by decide)
    by_cases h2_30 : v2 ≤ preRes70MaxValCents
    · rw [decide_eq_true h2_30, if_t]
      exact div_bps_mono hLe (Nat.le_refl 7000)
    · rw [decide_eq_false h2_30, if_f]
      by_cases h2_35 : v2 ≤ preResTransMaxValCents
      · rw [decide_eq_true h2_35, if_t]
        exact hCap1
      · rw [decide_eq_false h2_35, if_f]
        exact Nat.le_trans hCap1 (le_div_bps_of_le (gt_to_succ_le h2_35) (by decide))
  · have h2_not30 : ¬ (v2 ≤ preRes70MaxValCents) := fun h2 => h1_30 (Nat.le_trans hLe h2)
    rw [decide_eq_false h1_30, if_f, decide_eq_false h2_not30, if_f]
    by_cases h1_35 : v1 ≤ preResTransMaxValCents
    · rw [decide_eq_true h1_35, if_t]
      by_cases h2_35 : v2 ≤ preResTransMaxValCents
      · rw [decide_eq_true h2_35, if_t]
        exact Nat.le_refl _
      · rw [decide_eq_false h2_35, if_f]
        exact le_div_bps_of_le (gt_to_succ_le h2_35) (by decide)
    · have h2_not35 : ¬ (v2 ≤ preResTransMaxValCents) := fun h2 => h1_35 (Nat.le_trans hLe h2)
      rw [decide_eq_false h1_35, if_f, decide_eq_false h2_not35, if_f]
      exact div_bps_mono hLe (Nat.le_refl 6000)

private theorem preMultiRes_monotone {v1 v2 : Nat} (hLe : v1 ≤ v2) :
    evalPreMultiResLoanCents v1 ≤ evalPreMultiResLoanCents v2 := by
  unfold evalPreMultiResLoanCents
  by_cases h1_30 : v1 ≤ preRes70MaxValCents
  · rw [decide_eq_true h1_30, if_t]
    have hCap1 : (v1 * 6000) / bpsDenominator ≤ preResMultiTransLoanCapCents :=
      div_bps_le_of_le h1_30 (by decide)
    by_cases h2_30 : v2 ≤ preRes70MaxValCents
    · rw [decide_eq_true h2_30, if_t]
      exact div_bps_mono hLe (Nat.le_refl 6000)
    · rw [decide_eq_false h2_30, if_f]
      by_cases h2_36 : v2 ≤ preResMultiTransMaxValCents
      · rw [decide_eq_true h2_36, if_t]
        exact hCap1
      · rw [decide_eq_false h2_36, if_f]
        exact Nat.le_trans hCap1 (le_div_bps_of_le (gt_to_succ_le h2_36) (by decide))
  · have h2_not30 : ¬ (v2 ≤ preRes70MaxValCents) := fun h2 => h1_30 (Nat.le_trans hLe h2)
    rw [decide_eq_false h1_30, if_f, decide_eq_false h2_not30, if_f]
    by_cases h1_36 : v1 ≤ preResMultiTransMaxValCents
    · rw [decide_eq_true h1_36, if_t]
      by_cases h2_36 : v2 ≤ preResMultiTransMaxValCents
      · rw [decide_eq_true h2_36, if_t]
        exact Nat.le_refl _
      · rw [decide_eq_false h2_36, if_f]
        exact le_div_bps_of_le (gt_to_succ_le h2_36) (by decide)
    · have h2_not36 : ¬ (v2 ≤ preResMultiTransMaxValCents) := fun h2 => h1_36 (Nat.le_trans hLe h2)
      rw [decide_eq_false h1_36, if_f, decide_eq_false h2_not36, if_f]
      exact div_bps_mono hLe (Nat.le_refl 5000)

private theorem baseBankLoan_monotone
    (isUniform : Bool) (pt : PropertyType) (basis : AssessmentBasis)
    (isSelf multiHaircut : Bool) {v1 v2 : Nat} (hLe : v1 ≤ v2) :
    evalBaseBankLoanCents isUniform pt basis isSelf multiHaircut v1 ≤
      evalBaseBankLoanCents isUniform pt basis isSelf multiHaircut v2 := by
  cases isUniform
  · cases basis
    · cases hRes : pt.isResidential
      · cases multiHaircut <;>
          simp only [evalBaseBankLoanCents, hRes, Bool.false_eq_true, ↓reduceIte] <;>
          exact div_bps_mono hLe (Nat.le_refl _)
      · cases isSelf
        · cases multiHaircut <;>
            simp only [evalBaseBankLoanCents, hRes, Bool.false_eq_true, ↓reduceIte] <;>
            exact div_bps_mono hLe (Nat.le_refl _)
        · cases multiHaircut
          · simp only [evalBaseBankLoanCents, hRes, Bool.false_eq_true, ↓reduceIte]
            exact preSingleRes_monotone hLe
          · simp only [evalBaseBankLoanCents, hRes, Bool.false_eq_true, ↓reduceIte]
            exact preMultiRes_monotone hLe
    · cases multiHaircut <;>
        simp only [evalBaseBankLoanCents, Bool.false_eq_true, ↓reduceIte] <;>
        exact div_bps_mono hLe (Nat.le_refl _)
  · simp only [evalBaseBankLoanCents, ↓reduceIte]
    exact div_bps_mono hLe (Nat.le_refl 7000)

private theorem baseBankLoan_completed_self_single_le_1715m
    (isUniform : Bool) {v : Nat} (hv : v ≤ mip12mNotchMaxValCents) :
    evalBaseBankLoanCents isUniform .residentialCompleted .incomeDsr true false v =
      (v * 7000) / bpsDenominator := by
  cases isUniform
  · simp only [evalBaseBankLoanCents, PropertyType.isResidential, Bool.false_eq_true, ↓reduceIte]
    unfold evalPreSingleResLoanCents
    have hv30 : decide (v ≤ preRes70MaxValCents) = true :=
      decide_eq_true (Nat.le_trans hv (by decide))
    rw [hv30, if_t]
  · rfl

private theorem baseBankLoan_completed_self_single_gt_1715m
    (isUniform : Bool) {v : Nat} (hv : ¬ (v ≤ mip12mNotchMaxValCents)) :
    mip12mNotchLoanCapCents ≤
      evalBaseBankLoanCents isUniform .residentialCompleted .incomeDsr true false v := by
  have hvMin : mip12mNotchMaxValCents + 1 ≤ v := gt_to_succ_le hv
  cases isUniform
  · simp only [evalBaseBankLoanCents, PropertyType.isResidential, Bool.false_eq_true, ↓reduceIte]
    unfold evalPreSingleResLoanCents
    by_cases h30 : v ≤ preRes70MaxValCents
    · rw [decide_eq_true h30, if_t]
      exact le_div_bps_of_le hvMin (by decide)
    · rw [decide_eq_false h30, if_f]
      by_cases h35 : v ≤ preResTransMaxValCents
      · rw [decide_eq_true h35, if_t]
        decide
      · rw [decide_eq_false h35, if_f]
        exact le_div_bps_of_le (gt_to_succ_le h35) (by decide)
  · simp only [evalBaseBankLoanCents, ↓reduceIte]
    exact le_div_bps_of_le hvMin (by decide)

private theorem mipGeneral_monotone {v1 v2 : Nat} (hLe : v1 ≤ v2) :
    evalMipGeneralLoanCents v1 ((v1 * 7000) / bpsDenominator) ≤
      evalMipGeneralLoanCents v2 ((v2 * 7000) / bpsDenominator) := by
  unfold evalMipGeneralLoanCents
  by_cases h1_1500 : v1 ≤ mip80MaxValCents
  · rw [decide_eq_true h1_1500, if_t]
    by_cases h2_1500 : v2 ≤ mip80MaxValCents
    · rw [decide_eq_true h2_1500, if_t]
      exact div_bps_mono hLe (Nat.le_refl 8000)
    · rw [decide_eq_false h2_1500, if_f]
      exact Nat.le_trans
        (div_bps_le_of_le h1_1500 (by decide))
        (Nat.le_max_left _ _)
  · have h2_not1500 : ¬ (v2 ≤ mip80MaxValCents) := fun h2 => h1_1500 (Nat.le_trans hLe h2)
    rw [decide_eq_false h1_1500, if_f, decide_eq_false h2_not1500, if_f]
    exact Nat.max_le.mpr
      ⟨Nat.le_max_left _ _,
        Nat.le_trans (div_bps_mono hLe (Nat.le_refl 7000)) (Nat.le_max_right _ _)⟩

private theorem mipFirstTime_monotone {v1 v2 : Nat} (hLe : v1 ≤ v2) :
    evalMipFirstTimeLoanCents v1 ((v1 * 7000) / bpsDenominator) ≤
      evalMipFirstTimeLoanCents v2 ((v2 * 7000) / bpsDenominator) := by
  unfold evalMipFirstTimeLoanCents
  by_cases h1_1125 : v1 ≤ mip9mNotchMaxValCents
  · rw [decide_eq_true h1_1125, if_t]
    have hLhsLe9m :
        (if decide (v1 ≤ mip90MaxValCents) = true then
          (v1 * 9000) / bpsDenominator
        else
          mip9mNotchLoanCapCents) ≤ mip9mNotchLoanCapCents := by
      by_cases h1_1000 : v1 ≤ mip90MaxValCents
      · rw [decide_eq_true h1_1000, if_t]; exact div_bps_le_of_le h1_1000 (by decide)
      · rw [decide_eq_false h1_1000, if_f]; exact Nat.le_refl _
    by_cases h2_1125 : v2 ≤ mip9mNotchMaxValCents
    · rw [decide_eq_true h2_1125, if_t]
      by_cases h2_1000 : v2 ≤ mip90MaxValCents
      · have h1_1000 : v1 ≤ mip90MaxValCents := Nat.le_trans hLe h2_1000
        rw [decide_eq_true h1_1000, if_t, decide_eq_true h2_1000, if_t]
        exact div_bps_mono hLe (Nat.le_refl 9000)
      · rw [decide_eq_false h2_1000, if_f]
        exact hLhsLe9m
    · rw [decide_eq_false h2_1125, if_f]
      by_cases h2_1500 : v2 ≤ mip80MaxValCents
      · rw [decide_eq_true h2_1500, if_t]
        exact Nat.le_trans hLhsLe9m (le_div_bps_of_le (gt_to_succ_le h2_1125) (by decide))
      · rw [decide_eq_false h2_1500, if_f]
        exact Nat.le_trans hLhsLe9m
          (Nat.le_trans (by decide : mip9mNotchLoanCapCents ≤ mip12mNotchLoanCapCents)
            (Nat.le_max_left _ _))
  · have h2_not1125 : ¬ (v2 ≤ mip9mNotchMaxValCents) := fun h2 => h1_1125 (Nat.le_trans hLe h2)
    rw [decide_eq_false h1_1125, if_f, decide_eq_false h2_not1125, if_f]
    exact mipGeneral_monotone hLe

private theorem mipActive_le_cap_or_base
    (isFirstTime hasSalaried : Bool) {v : Nat} (hv : v ≤ mip12mNotchMaxValCents) :
    evalMaxLoanCents true isFirstTime hasSalaried v ((v * 7000) / bpsDenominator) ≤
      Nat.max mip12mNotchLoanCapCents ((v * 7000) / bpsDenominator) := by
  unfold evalMaxLoanCents
  rw [decide_eq_true hv, Bool.true_and, if_t]
  have hGen :
      evalMipGeneralLoanCents v ((v * 7000) / bpsDenominator) ≤
        Nat.max mip12mNotchLoanCapCents ((v * 7000) / bpsDenominator) := by
    unfold evalMipGeneralLoanCents
    by_cases hv1500 : v ≤ mip80MaxValCents
    · rw [decide_eq_true hv1500, if_t]
      exact Nat.le_trans (div_bps_le_of_le hv1500 (by decide)) (Nat.le_max_left _ _)
    · rw [decide_eq_false hv1500, if_f]
      exact Nat.le_refl _
  by_cases hFt : (isFirstTime && hasSalaried) = true
  · rw [hFt, if_t]
    unfold evalMipFirstTimeLoanCents
    by_cases h1125 : v ≤ mip9mNotchMaxValCents
    · rw [decide_eq_true h1125, if_t]
      by_cases hv1000 : v ≤ mip90MaxValCents
      · rw [decide_eq_true hv1000, if_t]
        exact Nat.le_trans (div_bps_le_of_le hv1000 (by decide)) (Nat.le_max_left _ _)
      · rw [decide_eq_false hv1000, if_f]
        exact Nat.le_trans (by decide : mip9mNotchLoanCapCents ≤ mip12mNotchLoanCapCents)
          (Nat.le_max_left _ _)
    · rw [decide_eq_false h1125, if_f]
      exact hGen
  · have hFtF : (isFirstTime && hasSalaried) = false := Bool.eq_false_iff.mpr hFt
    rw [hFtF, if_f]
    exact hGen

private theorem maxLoan_monotone_params
    (isUniform : Bool) (pt : PropertyType) (basis : AssessmentBasis)
    (isSelf : Bool) (existingCnt : Nat) (isMipReq isFirstTime hasSalaried : Bool)
    {v1 v2 : Nat} (hLe : v1 ≤ v2) :
    let multiHaircut := if isUniform then false else decide (existingCnt > 0)
    let mipGate := isMipGateEligible isMipReq pt isSelf basis existingCnt
    evalMaxLoanCents mipGate isFirstTime hasSalaried v1
        (evalBaseBankLoanCents isUniform pt basis isSelf multiHaircut v1) ≤
      evalMaxLoanCents mipGate isFirstTime hasSalaried v2
        (evalBaseBankLoanCents isUniform pt basis isSelf multiHaircut v2) := by
  intro multiHaircut mipGate
  have hBaseMono :
      evalBaseBankLoanCents isUniform pt basis isSelf multiHaircut v1 ≤
        evalBaseBankLoanCents isUniform pt basis isSelf multiHaircut v2 :=
    baseBankLoan_monotone isUniform pt basis isSelf multiHaircut hLe
  cases hGate : mipGate
  · exact hBaseMono
  · have hGateParts : isMipGateEligible isMipReq pt isSelf basis existingCnt = true := hGate
    unfold isMipGateEligible at hGateParts
    simp only [Bool.and_eq_true, beq_iff_eq] at hGateParts
    rcases hGateParts with ⟨⟨⟨⟨_, rfl⟩, rfl⟩, rfl⟩, rfl⟩
    have hMultiFalse : multiHaircut = false := by
      dsimp [multiHaircut]; cases isUniform <;> rfl
    rw [hMultiFalse] at hBaseMono ⊢
    by_cases hv1 : v1 ≤ mip12mNotchMaxValCents
    · have hBase1 := baseBankLoan_completed_self_single_le_1715m isUniform hv1
      by_cases hv2 : v2 ≤ mip12mNotchMaxValCents
      · have hBase2 := baseBankLoan_completed_self_single_le_1715m isUniform hv2
        rw [hBase1, hBase2]
        unfold evalMaxLoanCents
        rw [decide_eq_true hv1, decide_eq_true hv2]
        cases isFirstTime && hasSalaried
        · exact mipGeneral_monotone hLe
        · exact mipFirstTime_monotone hLe
      · rw [hBase1]
        have hUpper1 := mipActive_le_cap_or_base isFirstTime hasSalaried hv1
        have hRhs :
            evalMaxLoanCents true isFirstTime hasSalaried v2
              (evalBaseBankLoanCents isUniform .residentialCompleted .incomeDsr true false v2) =
            evalBaseBankLoanCents isUniform .residentialCompleted .incomeDsr true false v2 := by
          unfold evalMaxLoanCents
          rw [decide_eq_false hv2]
          rfl
        rw [hRhs]
        have hCapLeBase2 := baseBankLoan_completed_self_single_gt_1715m isUniform hv2
        rw [hBase1] at hBaseMono
        exact Nat.le_trans hUpper1 (Nat.max_le.mpr ⟨hCapLeBase2, hBaseMono⟩)
    · have hv2 : ¬ (v2 ≤ mip12mNotchMaxValCents) := fun h2 => hv1 (Nat.le_trans hLe h2)
      unfold evalMaxLoanCents
      rw [decide_eq_false hv1, decide_eq_false hv2]
      exact hBaseMono

private theorem maxLoan_monotone_in_value
    (inp : MortgageInput) {v1 v2 : Nat} (hLe : v1 ≤ v2) :
    evalInputMaxLoanCents { inp with propertyValueCents := v1 } ≤
      evalInputMaxLoanCents { inp with propertyValueCents := v2 } :=
  maxLoan_monotone_params
    (decide (inp.appDate.toKey ≥ 20241016)) inp.propertyType inp.assessmentBasis
    inp.isSelfOccupied inp.existingMortgagesCount inp.isMipRequested
    inp.isFirstTimeHkOwner inp.hasRegularSalariedIncome hLe

private theorem maxLoan_ge_base
    (inp : MortgageInput) :
    evalInputMaxLoanCents { inp with isMipRequested := false } ≤
      evalInputMaxLoanCents inp := by
  let isUniform := decide (inp.appDate.toKey ≥ 20241016)
  let multiHaircut := if isUniform then false else decide (inp.existingMortgagesCount > 0)
  dsimp only [evalInputMaxLoanCents]
  have hFalseGate :
      isMipGateEligible false inp.propertyType inp.isSelfOccupied
        inp.assessmentBasis inp.existingMortgagesCount = false := rfl
  rw [hFalseGate]
  have hLhs :
      evalMaxLoanCents false inp.isFirstTimeHkOwner inp.hasRegularSalariedIncome
        inp.propertyValueCents
        (evalBaseBankLoanCents isUniform inp.propertyType inp.assessmentBasis
          inp.isSelfOccupied multiHaircut inp.propertyValueCents) =
      evalBaseBankLoanCents isUniform inp.propertyType inp.assessmentBasis
        inp.isSelfOccupied multiHaircut inp.propertyValueCents := rfl
  rw [hLhs]
  cases hGate :
      isMipGateEligible inp.isMipRequested inp.propertyType inp.isSelfOccupied
        inp.assessmentBasis inp.existingMortgagesCount
  · exact Nat.le_refl _
  · by_cases hv : inp.propertyValueCents ≤ mip12mNotchMaxValCents
    · unfold isMipGateEligible at hGate
      simp only [Bool.and_eq_true, beq_iff_eq] at hGate
      rcases hGate with ⟨⟨⟨⟨_, hPt⟩, hSelf⟩, hBasis⟩, hCnt⟩
      have hMultiFalse : multiHaircut = false := by
        dsimp [multiHaircut]; rw [hCnt]; cases isUniform <;> rfl
      have hBase :
          evalBaseBankLoanCents isUniform inp.propertyType inp.assessmentBasis
            inp.isSelfOccupied multiHaircut inp.propertyValueCents =
          (inp.propertyValueCents * 7000) / bpsDenominator := by
        rw [hPt, hBasis, hSelf, hMultiFalse]
        exact baseBankLoan_completed_self_single_le_1715m isUniform hv
      change
        evalBaseBankLoanCents isUniform inp.propertyType inp.assessmentBasis
          inp.isSelfOccupied multiHaircut inp.propertyValueCents ≤
        evalMaxLoanCents true inp.isFirstTimeHkOwner inp.hasRegularSalariedIncome
          inp.propertyValueCents
          (evalBaseBankLoanCents isUniform inp.propertyType inp.assessmentBasis
            inp.isSelfOccupied multiHaircut inp.propertyValueCents)
      rw [hBase]
      unfold evalMaxLoanCents
      rw [decide_eq_true hv]
      have hGenGe :
          (inp.propertyValueCents * 7000) / bpsDenominator ≤
            evalMipGeneralLoanCents inp.propertyValueCents
              ((inp.propertyValueCents * 7000) / bpsDenominator) := by
        unfold evalMipGeneralLoanCents
        by_cases hv1500 : inp.propertyValueCents ≤ mip80MaxValCents
        · rw [decide_eq_true hv1500, if_t]; exact div_bps_mono (Nat.le_refl _) (by decide)
        · rw [decide_eq_false hv1500, if_f]; exact Nat.le_max_right _ _
      cases inp.isFirstTimeHkOwner && inp.hasRegularSalariedIncome
      · exact hGenGe
      · dsimp
        unfold evalMipFirstTimeLoanCents
        by_cases h1125 : inp.propertyValueCents ≤ mip9mNotchMaxValCents
        · rw [decide_eq_true h1125, if_t]
          by_cases hv1000 : inp.propertyValueCents ≤ mip90MaxValCents
          · rw [decide_eq_true hv1000, if_t]; exact div_bps_mono (Nat.le_refl _) (by decide)
          · rw [decide_eq_false hv1000, if_f]; exact div_bps_le_of_le h1125 (by decide)
        · rw [decide_eq_false h1125, if_f]
          exact hGenGe
    · unfold evalMaxLoanCents
      rw [decide_eq_false hv]
      exact Nat.le_refl _

/-! ## Public Exported Statutory Theorems (Exact 5) -/

private theorem mip_9m_notch_eval
    (inp : MortgageInput)
    (hMip : inp.isMipRequested = true)
    (hPt : inp.propertyType = .residentialCompleted)
    (hSelf : inp.isSelfOccupied = true)
    (hBasis : inp.assessmentBasis = .incomeDsr)
    (hCnt : inp.existingMortgagesCount = 0)
    (hFt : inp.isFirstTimeHkOwner = true)
    (hSal : inp.hasRegularSalariedIncome = true)
    (hGt10m : 1_000_000_000 < inp.propertyValueCents)
    (hLe1125m : inp.propertyValueCents ≤ 1_125_000_000) :
    (evalMortgageLtvDsr inp).mipTierApplied = "mip_9m_notch" ∧
      evalInputMaxLoanCents inp = 900_000_000 := by
  rw [res_mipTierApplied]
  dsimp only [evalInputMaxLoanCents]
  have hGateTrue :
      isMipGateEligible inp.isMipRequested inp.propertyType inp.isSelfOccupied
        inp.assessmentBasis inp.existingMortgagesCount = true := by
    unfold isMipGateEligible
    rw [hMip, hPt, hSelf, hBasis, hCnt]
    rfl
  have h1125C : inp.propertyValueCents ≤ mip9mNotchMaxValCents := hLe1125m
  have h1000C : mip90MaxValCents < inp.propertyValueCents := hGt10m
  have hLe1715Dec : decide (inp.propertyValueCents ≤ mip12mNotchMaxValCents) = true :=
    decide_eq_true (Nat.le_trans h1125C (by decide))
  have hLe1125Dec : decide (inp.propertyValueCents ≤ mip9mNotchMaxValCents) = true :=
    decide_eq_true h1125C
  have hNotLe10mDec : decide (inp.propertyValueCents ≤ mip90MaxValCents) = false :=
    decide_eq_false (Nat.not_le.mpr h1000C)
  rw [hGateTrue]
  unfold evalMipTierApplied evalMaxLoanCents evalMipFirstTimeLoanCents
  rw [hFt, hSal, hLe1715Dec, hLe1125Dec, hNotLe10mDec]
  exact ⟨rfl, rfl⟩

/--
  Theorem 1 (HKMA 16 Oct 2024 uniform `70%` LTV / `50%` DSR macroprudential regime):
  For any mortgage application on or after `2024-10-16` (`appDate.toKey ≥ 20241016`), the
  evaluator routes `2024-10-16_uniform_70_50`, suspends the +200 bps interest-rate stress test,
  eliminates the multiple-mortgage LTV haircut, sets base bank LTV to `7000` bps (`70%`), and
  makes non-MIP maximum loan principal completely invariant to `existingMortgagesCount`.
-/
theorem post_2024_10_16_uniform_70pct_ltv_50pct_dsr_eliminates_multi_haircut
    (inp : MortgageInput) (hDate : inp.appDate.toKey ≥ 20241016) :
    (evalMortgageLtvDsr inp).regimeApplied = "2024-10-16_uniform_70_50" ∧
      (evalMortgageLtvDsr inp).stressTest200bpsRequired = false ∧
      (evalMortgageLtvDsr inp).multipleMortgageHaircutApplied = false ∧
      (evalMortgageLtvDsr inp).baseBankMaxLtvBps = 7000 ∧
      (inp.isMipRequested = false →
        ∀ m2 : Nat,
          (evalMortgageLtvDsr { inp with existingMortgagesCount := m2 }).maxLoanCents =
            (evalMortgageLtvDsr inp).maxLoanCents) := by
  have hUnif : decide (inp.appDate.toKey ≥ 20241016) = true := decide_eq_true hDate
  rw [res_regimeApplied, res_stressTest, res_multiHaircut, res_baseBankLtv]
  rw [hUnif]
  refine ⟨rfl, rfl, rfl, rfl, ?_⟩
  intro hNoMip m2
  rw [res_maxLoanCents, res_maxLoanCents]
  dsimp only [evalInputMaxLoanCents]
  rw [hNoMip, hUnif]
  rfl

/--
  Theorem 2 (HKMC MIP `HK$9M` & `HK$12M` notch continuity, MIP dominance, and loan monotonicity):
  Across all property valuations `1 ≤ v1 ≤ v2`, maximum loan principal `maxLoanCents` is
  monotonically non-decreasing in `propertyValueCents` (with zero cliff drops across the HK$10M,
  HK$11.25M, HK$15M, HK$17.15M, HK$30M, HK$35M, and HK$36M handoffs); requesting HKMC MIP never
  reduces `maxLoanCents` below the base bank ceiling; and qualifying first-time salaried
  self-occupied completed residential buyers in `(HK$10M, HK$11.25M]` receive `mip_9m_notch`
  capped at `HK$9,000,000` (`900,000,000` cents).
-/
theorem hkmc_mip_9m_and_12m_notch_continuity_and_loan_monotonicity
    (inp : MortgageInput) (v1 v2 : Nat) (hv : 1 ≤ v1 ∧ v1 ≤ v2) :
    (evalMortgageLtvDsr { inp with propertyValueCents := v1 }).maxLoanCents ≤
        (evalMortgageLtvDsr { inp with propertyValueCents := v2 }).maxLoanCents ∧
      (evalMortgageLtvDsr { inp with isMipRequested := false }).maxLoanCents ≤
        (evalMortgageLtvDsr inp).maxLoanCents ∧
      (inp.isMipRequested = true ∧
          inp.propertyType = .residentialCompleted ∧
          inp.isSelfOccupied = true ∧
          inp.assessmentBasis = .incomeDsr ∧
          inp.existingMortgagesCount = 0 ∧
          inp.isFirstTimeHkOwner = true ∧
          inp.hasRegularSalariedIncome = true ∧
          1_000_000_000 < inp.propertyValueCents ∧
          inp.propertyValueCents ≤ 1_125_000_000 →
        (evalMortgageLtvDsr inp).mipTierApplied = "mip_9m_notch" ∧
          (evalMortgageLtvDsr inp).maxLoanCents = 900_000_000) := by
  rw [res_maxLoanCents, res_maxLoanCents, res_maxLoanCents]
  refine ⟨maxLoan_monotone_in_value inp hv.2, maxLoan_ge_base inp, ?_⟩
  rintro ⟨hMip, hPt, hSelf, hBasis, hCnt, hFt, hSal, hGt10m, hLe1125m⟩
  exact mip_9m_notch_eval inp hMip hPt hSelf hBasis hCnt hFt hSal hGt10m hLe1125m

/--
  Theorem 3 (Cross-multiplied DSR soundness with zero basis-point truncation false passes):
  Under `income_dsr` assessment with positive monthly income, `dsrPass = true` holds if and
  only if exact cross-multiplied total monthly debt `debt * 10000` is within `5000 * income`
  (post-`2024-10-16`, or pre-uniform self-occupied single-mortgage) or `4000 * income`
  (pre-uniform non-self-occupied or multi-mortgage); any 1-cent breach above `50%` post-`2024-10-16`
  strictly fails (`dsrPass = false`) even when floored basis points equal `5000`.
-/
theorem dsr_cross_mult_sound_no_bps_floor_false_pass
    (inp : MortgageInput)
    (hBasis : inp.assessmentBasis = .incomeDsr)
    (hInc : inp.grossMonthlyIncomeCents > 0) :
    let r := evalMortgageLtvDsr inp
    let debt := inp.newMortgageMonthlyPaymentCents + inp.otherMonthlyDebtServiceCents
    (r.dsrPass = true ↔
        debt * 10000 ≤
          (if inp.appDate.toKey ≥ 20241016 ∨ (inp.isSelfOccupied && inp.existingMortgagesCount == 0) then
            5000
          else
            4000) * inp.grossMonthlyIncomeCents) ∧
      (inp.appDate.toKey ≥ 20241016 ∧ debt * 10000 > 5000 * inp.grossMonthlyIncomeCents →
        r.dsrPass = false) := by
  let _ := hInc
  dsimp only
  rw [res_dsrPass, hBasis]
  dsimp only [evalDsrPass]
  have hCapEq :
      (if decide (inp.appDate.toKey ≥ 20241016) = true then
        5000
      else if ((!inp.isSelfOccupied) ||
          (if decide (inp.appDate.toKey ≥ 20241016) = true then false
            else decide (inp.existingMortgagesCount > 0))) = true then
        4000
      else
        5000) =
      (if inp.appDate.toKey ≥ 20241016 ∨ (inp.isSelfOccupied && inp.existingMortgagesCount == 0) then
        5000
      else
        4000) := by
    by_cases hD : inp.appDate.toKey ≥ 20241016
    · simp [hD]
    · cases inp.isSelfOccupied <;> cases inp.existingMortgagesCount <;> simp [hD]
  constructor
  · rw [hCapEq]
    simp only [decide_eq_true_eq]
  · rintro ⟨hD, hGt⟩
    rw [decide_eq_true hD]
    exact decide_eq_false (Nat.not_le.mpr hGt)

/--
  Theorem 4 (Standalone car-park `180`-month vs standard `360`-month repayment tenor gate):
  Standalone car parks are capped at `180` months (`15` years), all other property types are
  capped at `360` months (`30` years), and `tenorPass = true` holds iff `requestedTenorMonths ≤ maxTenorMonths`.
-/
theorem standalone_car_park_180m_vs_standard_360m_tenor_gate
    (inp : MortgageInput) :
    ((inp.propertyType = .standaloneCarPark → (evalMortgageLtvDsr inp).maxTenorMonths = 180) ∧
      (inp.propertyType ≠ .standaloneCarPark → (evalMortgageLtvDsr inp).maxTenorMonths = 360)) ∧
      ((evalMortgageLtvDsr inp).tenorPass = true ↔
        inp.requestedTenorMonths ≤ (evalMortgageLtvDsr inp).maxTenorMonths) := by
  rw [res_maxTenor, res_tenorPass]
  refine ⟨⟨?_, ?_⟩, ?_⟩
  · intro hCp; rw [hCp]; rfl
  · intro hNotCp; cases hPt : inp.propertyType <;> simp_all [evalMaxTenorMonths]
  · simp only [decide_eq_true_eq]

/--
  Theorem 5 (Net-worth assessment basis DSR bypass and HKMC MIP exclusion):
  Under `net_worth` underwriting (`assessmentBasis = .netWorth`), both `maxDsrBps` and
  `actualDsrBpsFloor` are `none` (`null` in JSON), `dsrPass = true` unconditionally, and
  HKMC MIP high-LTV overlays are ineligible (`mipTierApplied = "none"`).
-/
theorem net_worth_basis_bypasses_dsr_and_blocks_mip
    (inp : MortgageInput)
    (hBasis : inp.assessmentBasis = .netWorth) :
    (evalMortgageLtvDsr inp).maxDsrBps = none ∧
      (evalMortgageLtvDsr inp).actualDsrBpsFloor = none ∧
      (evalMortgageLtvDsr inp).dsrPass = true ∧
      (evalMortgageLtvDsr inp).mipTierApplied = "none" := by
  rw [res_maxDsrBps, res_actualDsrFloor, res_dsrPass, res_mipTierApplied, hBasis]
  have hGateFalse :
      isMipGateEligible inp.isMipRequested inp.propertyType inp.isSelfOccupied
        AssessmentBasis.netWorth inp.existingMortgagesCount = false := by
    unfold isMipGateEligible
    simp
  rw [hGateFalse]
  exact ⟨rfl, rfl, rfl, rfl⟩

/-! ## Theorem List & CLI JSON Evaluator (`evalMortgageLtvCli`) -/

/-- Canonical list of the 5 exported Tier 3 Lean theorem names for `hk_mortgage_ltv_dsr_eval`. -/
def mortgageLtvLeanTheorems : List String := [
  "HKRules.Rules.HKMA.MortgageLtvDsr.post_2024_10_16_uniform_70pct_ltv_50pct_dsr_eliminates_multi_haircut",
  "HKRules.Rules.HKMA.MortgageLtvDsr.hkmc_mip_9m_and_12m_notch_continuity_and_loan_monotonicity",
  "HKRules.Rules.HKMA.MortgageLtvDsr.dsr_cross_mult_sound_no_bps_floor_false_pass",
  "HKRules.Rules.HKMA.MortgageLtvDsr.standalone_car_park_180m_vs_standard_360m_tenor_gate",
  "HKRules.Rules.HKMA.MortgageLtvDsr.net_worth_basis_bypasses_dsr_and_blocks_mip"
]

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def parseBoundedNat (label : String) (minVal : Nat) (s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n =>
    if minVal ≤ n && n ≤ maxCentBound then
      .ok n
    else
      .error s!"Field '{label}' out of range ({minVal}..{maxCentBound})."
  | none =>
    .error s!"Field '{label}' must be an integer (no booleans or non-integers)."

private def parseIsoDateStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseFlagsMask4Bit (s : String) : Except String (Bool × Bool × Bool × Bool) :=
  match String.toNat? s.trimAscii.toString with
  | some flags =>
    if flags > 15 then
      .error s!"flags_mask out of range (expected 0..15): {flags}"
    else
      let isSelf := (flags &&& 1) != 0
      let isMip := (flags &&& 2) != 0
      let isFirstTime := (flags &&& 4) != 0
      let hasSalaried := (flags &&& 8) != 0
      .ok (isSelf, isMip, isFirstTime, hasSalaried)
  | none =>
    .error s!"Invalid non-negative integer for flags_mask: {s}"

/-- Serialize a `MortgageResult` into its canonical Proof-Carrying JSON receipt. -/
def renderMortgageJsonReceipt (r : MortgageResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr r.ruleId),
    ("verification_tier", jStr r.verificationTier),
    ("application_date", jStr r.applicationDate),
    ("property_type", jStr r.propertyType.toSlug),
    ("assessment_basis", jStr r.assessmentBasis.toSlug),
    ("regime_applied", jStr r.regimeApplied),
    ("stress_test_200bps_required", jBool r.stressTest200bpsRequired),
    ("multiple_mortgage_haircut_applied", jBool r.multipleMortgageHaircutApplied),
    ("mip_tier_applied", jStr r.mipTierApplied),
    ("mip_notch_cap_applied", jBool r.mipNotchCapApplied),
    ("base_bank_max_ltv_bps", jNat r.baseBankMaxLtvBps),
    ("effective_max_ltv_bps_floor", jNat r.effectiveMaxLtvBpsFloor),
    ("max_loan_cents", jNat r.maxLoanCents),
    ("ltv_pass", jBool r.ltvPass),
    ("max_dsr_bps", jOptNat r.maxDsrBps),
    ("actual_dsr_bps_floor", jOptNat r.actualDsrBpsFloor),
    ("dsr_pass", jBool r.dsrPass),
    ("max_tenor_months", jNat r.maxTenorMonths),
    ("tenor_pass", jBool r.tenorPass),
    ("eligible", jBool r.eligible),
    ("lean_theorems", jArr (mortgageLtvLeanTheorems.map jStr))
  ]

/--
  CLI entrypoint for HKMA 16 Oct 2024 Uniform 70% LTV / 50% DSR Gate & HKMC MIP:
  `flagsStr` is a 4-bit `Nat` mask (`0..15`):
  - bit 0 (`1`): `is_self_occupied`
  - bit 1 (`2`): `is_mip_requested`
  - bit 2 (`4`): `is_first_time_hk_owner`
  - bit 3 (`8`): `has_regular_salaried_income`
-/
def evalMortgageLtvCli
    (appDateIso propTypeStr assessBasisStr flagsStr propValStr reqLoanStr reqTenorStr
      existCntStr grossIncStr newPmtStr otherDebtStr : String) :
    Except String String := do
  let appDate ← parseIsoDateStrict "application_date" appDateIso
  if appDate.toKey < minSupportedDateKey then
    throw "application_date must be >= 2024-02-28 (HKMA +200 bps stress-test suspension cutoff)."
  let propType ←
    match parsePropertyType propTypeStr with
    | some pt => .ok pt
    | none => .error s!"Unsupported property_type: {propTypeStr}"
  let assessBasis ←
    match parseAssessmentBasis assessBasisStr with
    | some ab => .ok ab
    | none => .error s!"Unsupported assessment_basis: {assessBasisStr}"
  let (isSelf, isMip, isFirstTime, hasSalaried) ← parseFlagsMask4Bit flagsStr
  let propVal ← parseBoundedNat "property_value_cents" 1 propValStr
  let reqLoan ← parseBoundedNat "requested_loan_cents" 0 reqLoanStr
  let reqTenor ← parseBoundedNat "requested_tenor_months" 1 reqTenorStr
  let existCnt ← parseBoundedNat "existing_or_guaranteed_mortgages_count" 0 existCntStr
  let grossInc ← parseBoundedNat "gross_monthly_income_cents" 0 grossIncStr
  let newPmt ← parseBoundedNat "new_mortgage_monthly_payment_cents" 0 newPmtStr
  let otherDebt ← parseBoundedNat "other_monthly_debt_service_cents" 0 otherDebtStr
  if (assessBasis == .incomeDsr && decide (grossInc < 1)) = true then
    throw "gross_monthly_income_cents must be >= 1 when assessment_basis is 'income_dsr'."
  let r := evalMortgageLtvDsr {
    appDate := appDate
    propertyType := propType
    propertyValueCents := propVal
    requestedLoanCents := reqLoan
    requestedTenorMonths := reqTenor
    isSelfOccupied := isSelf
    assessmentBasis := assessBasis
    existingMortgagesCount := existCnt
    isMipRequested := isMip
    isFirstTimeHkOwner := isFirstTime
    hasRegularSalariedIncome := hasSalaried
    grossMonthlyIncomeCents := grossInc
    newMortgageMonthlyPaymentCents := newPmt
    otherMonthlyDebtServiceCents := otherDebt
  }
  .ok (renderMortgageJsonReceipt r)

end HKRules.Rules.HKMA.MortgageLtvDsr
