/-
  HKRules.Rules.Securities.VatpLicensingCustody
  Clean-room formalization of Cap. 615 Part 5B (ss. 53ZRD-53ZRK, eff. 2023-06-01;
  transitional window ended 2024-05-31) and SFC VATP Guidelines numeric thresholds,
  mirroring `hk_cap615_vatp_eval` in `hk_rules_mcp/rules/cap615_vatp_licensing_custody.py`:
  - Commencement (2023-06-01) and pre-existing transitional window (through 2024-05-31)
  - Financial resources: HK$5M paid-up capital, HK$3M liquid capital floor vs variable RLC,
    12-month operating-expense liquid-asset reserve (excluding virtual assets)
  - Custody: >= 98% cold storage / <= 2% hot and other storage (exact cross-multiplication)
  - Compensation: >= 50% cold + 100% hot (exact ceiling division equivalence)
  - Token admission: non-security large-cap retail gate (>= 12m track record, >= 2 acceptable
    indices from >= 2 separate independent providers) vs professional investor route
  - Criminal penalty ceilings: s. 53ZRD(5) summary/indictment + daily fines, s. 53ZRE advertising
  - Schedule coverage tier step-down past 2027-03-31 via `HKRules.Kernel.EffectiveDate`

  Every exported theorem is stated about `evalVatp`, the function the
  `hk-rules cap615-vatp` CLI calls.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Securities.VatpLicensingCustody

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.ClaimAudit

/-! ## Parameters -/

def commencementDate : YMD := { year := 2023, month := 6, day := 1 }
def transitionalWindowEndDate : YMD := { year := 2024, month := 5, day := 31 }
def sch3gDeemedLicensedDate : YMD := { year := 2024, month := 6, day := 1 }
def piTrackRecordWaiverDate : YMD := { year := 2025, month := 11, day := 3 }
def coveredUntilDate : YMD := { year := 2027, month := 3, day := 31 }

def vatpSchedule : DatedSchedule := {
  coveredFrom? := none
  coveredUntil := coveredUntilDate
  coverageKind := .annualReview
}

def bpsDenom : Nat := 10000
def minPaidUpCapitalCents : Nat := 500000000
def minLiquidCapitalFloorCents : Nat := 300000000
def opexReserveMonths : Nat := 12
def minColdStorageBps : Nat := 9800
def maxHotStorageBps : Nat := 200
def compColdStorageBps : Nat := 5000
def compHotStorageBps : Nat := 10000
def retailMinTrackRecordMonths : Nat := 12
def retailMinAcceptableIndices : Nat := 2
def retailMinIndependentProviders : Nat := 2

def summaryMaxFineCents : Nat := 50000000
def summaryMaxImprisonmentMonths : Nat := 24
def summaryDailyFineCents : Nat := 1000000
def indictmentMaxFineCents : Nat := 500000000
def indictmentMaxImprisonmentMonths : Nat := 84
def indictmentDailyFineCents : Nat := 10000000
def advertisingMaxFineCents : Nat := 5000000
def advertisingMaxImprisonmentMonths : Nat := 6

def maxAmountCents : Nat := 1000000000000000
def maxMonths : Nat := 1200
def maxCount : Nat := 100
def maxDays : Nat := 3650

/-! ## Types -/

inductive InvestorClass where
  | retail
  | professionalInvestor
  deriving Repr, DecidableEq

def InvestorClass.toSlug : InvestorClass → String
  | .retail => "retail"
  | .professionalInvestor => "professional_investor"

structure VatpInput where
  assessmentDate : YMD
  carriesOnVaServiceInHk : Bool
  activelyMarketsToHk : Bool := false
  isSfcLicensedVatp : Bool := false
  isPreExistingTransitionalApplicant : Bool := false
  appliedBy20240229Sch3gPending : Bool := false
  paidUpShareCapitalCents : Nat := 0
  liquidCapitalCents : Nat := 0
  variableRequiredLiquidCapitalCents : Nat := 0
  monthlyOperatingExpensesCents : Nat := 0
  hkLiquidAssetsExVaCents : Nat := 0
  coldStorageClientVaCents : Nat := 0
  hotStorageClientVaCents : Nat := 0
  compensationCoverageCents : Nat := 0
  tokenInvestorClass : InvestorClass := .retail
  tokenIsSecurity : Bool := false
  tokenTrackRecordMonths : Nat := 0
  tokenAcceptableIndicesCount : Nat := 0
  tokenIndependentIndexProvidersCount : Nat := 0
  unauthorizedAdvertising : Bool := false
  continuingOffenceDays : Nat := 0
  deriving Repr, DecidableEq

structure VatpResult where
  assessmentDate : YMD
  verificationTier : VerificationTier
  inForce : Bool
  inTransitionalWindow : Bool
  sfcLicenceRequired : Bool
  transitionalReliefActive : Bool
  sch3gDeemedLicensedActive : Bool
  unlicensedOperationOffence : Bool
  advertisingOffenceExposed : Bool
  requiredPaidUpCapitalCents : Nat
  paidUpCapitalCompliant : Bool
  paidUpCapitalShortfallCents : Nat
  requiredLiquidCapitalCents : Nat
  liquidCapitalCompliant : Bool
  liquidCapitalShortfallCents : Nat
  requiredOpexReserveCents : Nat
  opexReserveCompliant : Bool
  opexReserveShortfallCents : Nat
  financialResourcesCompliant : Bool
  totalClientVaCents : Nat
  minColdStorageCents : Nat
  coldStorageCompliant : Bool
  hotStorageWithinCap : Bool
  coldStorageShortfallCents : Nat
  custodyCompliant : Bool
  requiredCompensationCents : Nat
  compensationCompliant : Bool
  compensationShortfallCents : Nat
  custodyAndCompensationCompliant : Bool
  tokenInvestorClass : InvestorClass
  nonSecurityVaForPart5b : Bool
  piTrackRecordWaived : Bool
  trackRecordCompliant : Bool
  indicesCompliant : Bool
  tokenAdmissionEligible : Bool
  tokenAdmissionReason : String
  maxSummaryFineCents : Nat
  maxSummaryImprisonmentMonths : Nat
  maxIndictmentFineCents : Nat
  maxIndictmentImprisonmentMonths : Nat
  maxAdvertisingFineCents : Nat
  maxAdvertisingImprisonmentMonths : Nat
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Validation & Evaluator -/

def VatpInput.firstError (inp : VatpInput) : Option String :=
  if inp.assessmentDate.year < 1900 || inp.assessmentDate.year > 2100 then
    some "assessment_date must be between 1900-01-01 and 2100-12-31."
  else if inp.assessmentDate.month < 1 || inp.assessmentDate.month > 12 then
    some "assessment_date month must be in 1..12."
  else if inp.assessmentDate.day < 1 || inp.assessmentDate.day > daysInMonth inp.assessmentDate.year inp.assessmentDate.month then
    some "assessment_date day is out of range for month."
  else if maxAmountCents < inp.paidUpShareCapitalCents then
    some s!"Field 'paid_up_share_capital_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.liquidCapitalCents then
    some s!"Field 'liquid_capital_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.variableRequiredLiquidCapitalCents then
    some s!"Field 'variable_required_liquid_capital_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.monthlyOperatingExpensesCents then
    some s!"Field 'monthly_operating_expenses_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.hkLiquidAssetsExVaCents then
    some s!"Field 'hk_liquid_assets_ex_va_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.coldStorageClientVaCents then
    some s!"Field 'cold_storage_client_va_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.hotStorageClientVaCents then
    some s!"Field 'hot_storage_client_va_cents' out of range (0..{maxAmountCents})."
  else if maxAmountCents < inp.compensationCoverageCents then
    some s!"Field 'compensation_coverage_cents' out of range (0..{maxAmountCents})."
  else if maxMonths < inp.tokenTrackRecordMonths then
    some s!"Field 'token_track_record_months' out of range (0..{maxMonths})."
  else if maxCount < inp.tokenAcceptableIndicesCount then
    some s!"Field 'token_acceptable_indices_count' out of range (0..{maxCount})."
  else if maxCount < inp.tokenIndependentIndexProvidersCount then
    some s!"Field 'token_independent_index_providers_count' out of range (0..{maxCount})."
  else if inp.tokenAcceptableIndicesCount < inp.tokenIndependentIndexProvidersCount then
    some "token_independent_index_providers_count cannot exceed token_acceptable_indices_count."
  else if maxDays < inp.continuingOffenceDays then
    some s!"Field 'continuing_offence_days' out of range (0..{maxDays})."
  else
    none

def VatpInput.receipt (inp : VatpInput) : VatpResult :=
  let inForce := decide (commencementDate.toKey ≤ inp.assessmentDate.toKey)
  let inTransWindow := inForce && decide (inp.assessmentDate.toKey ≤ transitionalWindowEndDate.toKey)
  let licenceReq := inForce && (inp.carriesOnVaServiceInHk || inp.activelyMarketsToHk)
  let transRelief := licenceReq && inTransWindow && inp.isPreExistingTransitionalApplicant
  let sch3gDeemed :=
    licenceReq && decide (sch3gDeemedLicensedDate.toKey ≤ inp.assessmentDate.toKey) &&
      inp.appliedBy20240229Sch3gPending && !inp.isSfcLicensedVatp
  let licOrDeemed := inp.isSfcLicensedVatp || sch3gDeemed
  let unlicOffence := licenceReq && !licOrDeemed && !transRelief
  let advOffence := inForce && inp.unauthorizedAdvertising && !licOrDeemed

  let paidUpOk := decide (minPaidUpCapitalCents ≤ inp.paidUpShareCapitalCents)
  let paidUpShort := if paidUpOk then 0 else minPaidUpCapitalCents - inp.paidUpShareCapitalCents

  let reqLiquid :=
    if inp.variableRequiredLiquidCapitalCents ≤ minLiquidCapitalFloorCents
    then minLiquidCapitalFloorCents
    else inp.variableRequiredLiquidCapitalCents
  let liquidOk := decide (reqLiquid ≤ inp.liquidCapitalCents)
  let liquidShort := if liquidOk then 0 else reqLiquid - inp.liquidCapitalCents

  let reqOpex := inp.monthlyOperatingExpensesCents * opexReserveMonths
  let opexOk := decide (reqOpex ≤ inp.hkLiquidAssetsExVaCents)
  let opexShort := if opexOk then 0 else reqOpex - inp.hkLiquidAssetsExVaCents
  let finOk := paidUpOk && liquidOk && opexOk

  let totalVa := inp.coldStorageClientVaCents + inp.hotStorageClientVaCents
  let coldOk := decide (totalVa * minColdStorageBps ≤ inp.coldStorageClientVaCents * bpsDenom)
  let hotOk := decide (inp.hotStorageClientVaCents * bpsDenom ≤ totalVa * maxHotStorageBps)
  let minCold := (totalVa * minColdStorageBps + (bpsDenom - 1)) / bpsDenom
  let coldShort := if minCold ≤ inp.coldStorageClientVaCents then 0 else minCold - inp.coldStorageClientVaCents
  let custodyOk := coldOk && hotOk

  let reqCompTimesBps :=
    inp.coldStorageClientVaCents * compColdStorageBps + inp.hotStorageClientVaCents * compHotStorageBps
  let reqComp := (reqCompTimesBps + (bpsDenom - 1)) / bpsDenom
  let compOk := decide (reqComp ≤ inp.compensationCoverageCents)
  let compShort := if compOk then 0 else reqComp - inp.compensationCoverageCents
  let custodyAndCompOk := custodyOk && compOk

  let nonSec := !inp.tokenIsSecurity
  let isPi := inp.tokenInvestorClass == .professionalInvestor
  let piTrackWaived := isPi && decide (piTrackRecordWaiverDate.toKey ≤ inp.assessmentDate.toKey)
  let trackOk := piTrackWaived || decide (retailMinTrackRecordMonths ≤ inp.tokenTrackRecordMonths)
  let indicesOk := isPi ||
    (decide (retailMinAcceptableIndices ≤ inp.tokenAcceptableIndicesCount) &&
     decide (retailMinIndependentProviders ≤ inp.tokenIndependentIndexProvidersCount))
  let tokenOk := nonSec && trackOk && indicesOk
  let tokenReason :=
    if inp.tokenIsSecurity then "security_token_sfo_regime_required"
    else if isPi then
      if trackOk then "pi_non_security_eligible" else "pi_track_record_below_12m_pre_2025_11_03"
    else if !trackOk then "retail_track_record_below_12m"
    else if inp.tokenAcceptableIndicesCount < retailMinAcceptableIndices then "retail_insufficient_acceptable_indices"
    else if inp.tokenIndependentIndexProvidersCount < retailMinIndependentProviders then "retail_insufficient_independent_providers"
    else "retail_large_cap_eligible"

  let sumFine := if unlicOffence then summaryMaxFineCents + inp.continuingOffenceDays * summaryDailyFineCents else 0
  let sumPrison := if unlicOffence then summaryMaxImprisonmentMonths else 0
  let indFine := if unlicOffence then indictmentMaxFineCents + inp.continuingOffenceDays * indictmentDailyFineCents else 0
  let indPrison := if unlicOffence then indictmentMaxImprisonmentMonths else 0
  let advFine := if advOffence then advertisingMaxFineCents else 0
  let advPrison := if advOffence then advertisingMaxImprisonmentMonths else 0

  let overallOk :=
    !inForce || (!unlicOffence && !advOffence && (!licOrDeemed || (finOk && custodyAndCompOk && tokenOk)))

  let tier := stepDownIfPast vatpSchedule inp.assessmentDate .tier3Lean4Proved

  {
    assessmentDate := inp.assessmentDate
    verificationTier := tier
    inForce := inForce
    inTransitionalWindow := inTransWindow
    sfcLicenceRequired := licenceReq
    transitionalReliefActive := transRelief
    sch3gDeemedLicensedActive := sch3gDeemed
    unlicensedOperationOffence := unlicOffence
    advertisingOffenceExposed := advOffence
    requiredPaidUpCapitalCents := minPaidUpCapitalCents
    paidUpCapitalCompliant := paidUpOk
    paidUpCapitalShortfallCents := paidUpShort
    requiredLiquidCapitalCents := reqLiquid
    liquidCapitalCompliant := liquidOk
    liquidCapitalShortfallCents := liquidShort
    requiredOpexReserveCents := reqOpex
    opexReserveCompliant := opexOk
    opexReserveShortfallCents := opexShort
    financialResourcesCompliant := finOk
    totalClientVaCents := totalVa
    minColdStorageCents := minCold
    coldStorageCompliant := coldOk
    hotStorageWithinCap := hotOk
    coldStorageShortfallCents := coldShort
    custodyCompliant := custodyOk
    requiredCompensationCents := reqComp
    compensationCompliant := compOk
    compensationShortfallCents := compShort
    custodyAndCompensationCompliant := custodyAndCompOk
    tokenInvestorClass := inp.tokenInvestorClass
    nonSecurityVaForPart5b := nonSec
    piTrackRecordWaived := piTrackWaived
    trackRecordCompliant := trackOk
    indicesCompliant := indicesOk
    tokenAdmissionEligible := tokenOk
    tokenAdmissionReason := tokenReason
    maxSummaryFineCents := sumFine
    maxSummaryImprisonmentMonths := sumPrison
    maxIndictmentFineCents := indFine
    maxIndictmentImprisonmentMonths := indPrison
    maxAdvertisingFineCents := advFine
    maxAdvertisingImprisonmentMonths := advPrison
    overallCompliant := overallOk
  }

def evalVatp (inp : VatpInput) : Except String VatpResult :=
  match inp.firstError with
  | some err => .error err
  | none => .ok inp.receipt

private theorem eval_ok_iff (inp : VatpInput) (r : VatpResult) :
    evalVatp inp = .ok r ↔ inp.firstError = none ∧ r = inp.receipt := by
  unfold evalVatp
  cases inp.firstError with
  | none =>
    simp [eq_comm]
  | some err =>
    simp

/-! ## Helper Arithmetic Lemmas -/

private theorem ceil_div_le_iff (a b c : Nat) (hb : 0 < b) :
    (a + (b - 1)) / b ≤ c ↔ a ≤ c * b := by
  constructor
  · intro h
    have h1 : a + (b - 1) < (c + 1) * b := by
      have hmul : (a + (b - 1)) / b * b + (a + (b - 1)) % b = a + (b - 1) := by
        simpa [Nat.mul_comm] using Nat.div_add_mod (a + (b - 1)) b
      have hmod : (a + (b - 1)) % b < b := Nat.mod_lt _ hb
      have hstep : (a + (b - 1)) / b * b ≤ c * b := Nat.mul_le_mul_right b h
      have h2 : (c + 1) * b = c * b + b := by
        rw [Nat.add_mul, Nat.one_mul]
      omega
    have h2 : (c + 1) * b = c * b + b := by
      rw [Nat.add_mul, Nat.one_mul]
    omega
  · intro h
    have hle : a + (b - 1) ≤ c * b + (b - 1) := Nat.add_le_add_right h (b - 1)
    have hdiv_le : (a + (b - 1)) / b ≤ (c * b + (b - 1)) / b := Nat.div_le_div_right hle
    have hlt : b - 1 < b := by omega
    have hexact : (c * b + (b - 1)) / b = c := by
      have hcomm : c * b + (b - 1) = (b - 1) + b * c := by
        rw [Nat.mul_comm b c, Nat.add_comm]
      rw [hcomm, Nat.add_mul_div_left _ _ hb, Nat.div_eq_of_lt hlt, Nat.zero_add]
    omega

/-! ## Exported Theorems -/

/-- Commencement (2023-06-01), transitional window (through 2024-05-31), Sch. 3G deeming (from 2024-06-01), and s. 53ZRD offence routing. -/
theorem cap615_commencement_and_transitional_window
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r) :
    (r.inForce = true ↔ commencementDate.toKey ≤ inp.assessmentDate.toKey) ∧
      (r.inTransitionalWindow = true ↔
        commencementDate.toKey ≤ inp.assessmentDate.toKey ∧
          inp.assessmentDate.toKey ≤ transitionalWindowEndDate.toKey) ∧
      (r.sfcLicenceRequired = true ↔
        r.inForce = true ∧ (inp.carriesOnVaServiceInHk = true ∨ inp.activelyMarketsToHk = true)) ∧
      (r.transitionalReliefActive = true ↔
        r.sfcLicenceRequired = true ∧ r.inTransitionalWindow = true ∧
          inp.isPreExistingTransitionalApplicant = true) ∧
      (r.sch3gDeemedLicensedActive = true ↔
        r.sfcLicenceRequired = true ∧ sch3gDeemedLicensedDate.toKey ≤ inp.assessmentDate.toKey ∧
          inp.appliedBy20240229Sch3gPending = true ∧ inp.isSfcLicensedVatp = false) ∧
      (r.unlicensedOperationOffence = true ↔
        r.sfcLicenceRequired = true ∧ inp.isSfcLicensedVatp = false ∧
          r.sch3gDeemedLicensedActive = false ∧ r.transitionalReliefActive = false) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.receipt
  dsimp only
  cases hIn : decide (commencementDate.toKey ≤ inp.assessmentDate.toKey) <;>
    cases hC : inp.carriesOnVaServiceInHk <;>
    cases hM : inp.activelyMarketsToHk <;>
    cases hT : decide (inp.assessmentDate.toKey ≤ transitionalWindowEndDate.toKey) <;>
    cases hA : inp.isPreExistingTransitionalApplicant <;>
    cases hD : decide (sch3gDeemedLicensedDate.toKey ≤ inp.assessmentDate.toKey) <;>
    cases hS : inp.appliedBy20240229Sch3gPending <;>
    cases hL : inp.isSfcLicensedVatp <;>
    simp_all

/-- Financial resources gates: HK$5M paid-up capital, max(HK$3M, variable RLC), and 12m opex reserve. -/
theorem cap615_financial_resources_gates
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r) :
    (r.paidUpCapitalCompliant = true ↔ minPaidUpCapitalCents ≤ inp.paidUpShareCapitalCents) ∧
      r.paidUpCapitalShortfallCents = minPaidUpCapitalCents - inp.paidUpShareCapitalCents ∧
      r.requiredLiquidCapitalCents = max minLiquidCapitalFloorCents inp.variableRequiredLiquidCapitalCents ∧
      (r.liquidCapitalCompliant = true ↔ r.requiredLiquidCapitalCents ≤ inp.liquidCapitalCents) ∧
      r.liquidCapitalShortfallCents = r.requiredLiquidCapitalCents - inp.liquidCapitalCents ∧
      r.requiredOpexReserveCents = inp.monthlyOperatingExpensesCents * opexReserveMonths ∧
      (r.opexReserveCompliant = true ↔ r.requiredOpexReserveCents ≤ inp.hkLiquidAssetsExVaCents) ∧
      r.opexReserveShortfallCents = r.requiredOpexReserveCents - inp.hkLiquidAssetsExVaCents := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.receipt
  dsimp only
  refine ⟨by simp, ?_, ?_, by simp, ?_, rfl, by simp, ?_⟩
  · by_cases hp : minPaidUpCapitalCents ≤ inp.paidUpShareCapitalCents <;>
      simp [hp] <;> omega
  · by_cases hl : inp.variableRequiredLiquidCapitalCents ≤ minLiquidCapitalFloorCents <;>
      simp [hl] <;> omega
  · by_cases hl : inp.variableRequiredLiquidCapitalCents ≤ minLiquidCapitalFloorCents <;>
      simp only [hl, ↓reduceIte]
    · by_cases hq : minLiquidCapitalFloorCents ≤ inp.liquidCapitalCents <;> simp [hq] <;> omega
    · by_cases hq : inp.variableRequiredLiquidCapitalCents ≤ inp.liquidCapitalCents <;> simp [hq] <;> omega
  · by_cases ho : inp.monthlyOperatingExpensesCents * opexReserveMonths ≤ inp.hkLiquidAssetsExVaCents <;>
      simp [ho] <;> omega

/-- Exact equivalence between >= 98% cold storage and <= 2% hot/other storage for all VA balances. -/
theorem cap615_cold_storage_iff_hot_cap
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r) :
    r.coldStorageCompliant = r.hotStorageWithinCap ∧
      r.custodyCompliant = r.coldStorageCompliant := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.receipt
  dsimp only
  have hiff :
      (inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps ≤
          inp.coldStorageClientVaCents * bpsDenom ↔
        inp.hotStorageClientVaCents * bpsDenom ≤
          (inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * maxHotStorageBps := by
    have h1 : (inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps =
        inp.coldStorageClientVaCents * 9800 + inp.hotStorageClientVaCents * 9800 := Nat.add_mul _ _ _
    have h2 : inp.coldStorageClientVaCents * bpsDenom =
        inp.coldStorageClientVaCents * 9800 + inp.coldStorageClientVaCents * 200 := by
      show inp.coldStorageClientVaCents * (9800 + 200) = _
      exact Nat.mul_add _ _ _
    have h3 : inp.hotStorageClientVaCents * bpsDenom =
        inp.hotStorageClientVaCents * 9800 + inp.hotStorageClientVaCents * 200 := by
      show inp.hotStorageClientVaCents * (9800 + 200) = _
      exact Nat.mul_add _ _ _
    have h4 : (inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * maxHotStorageBps =
        inp.coldStorageClientVaCents * 200 + inp.hotStorageClientVaCents * 200 := Nat.add_mul _ _ _
    rw [h1, h2, h3, h4]
    exact (Nat.add_le_add_iff_left).trans (Nat.add_le_add_iff_right).symm
  have heq :
      decide ((inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps ≤
          inp.coldStorageClientVaCents * bpsDenom) =
        decide (inp.hotStorageClientVaCents * bpsDenom ≤
          (inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * maxHotStorageBps) :=
    Bool.eq_iff_iff.mpr (by simpa only [decide_eq_true_eq] using hiff)
  refine ⟨heq, ?_⟩
  rw [← heq, Bool.and_self]

/-- Cold-storage ceiling division equivalence and sufficiency of shifting the exact shortfall from hot to cold. -/
theorem cap615_cold_storage_ceil_shortfall_exact
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r) :
    (r.coldStorageCompliant = true ↔ r.minColdStorageCents ≤ inp.coldStorageClientVaCents) ∧
      (r.coldStorageShortfallCents = 0 ↔ r.coldStorageCompliant = true) ∧
      r.coldStorageShortfallCents ≤ inp.hotStorageClientVaCents ∧
      (r.minColdStorageCents * bpsDenom ≥ r.totalClientVaCents * minColdStorageBps) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.receipt
  dsimp only
  have hceil :
      ((inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps + (bpsDenom - 1)) / bpsDenom ≤
          inp.coldStorageClientVaCents ↔
        (inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps ≤
          inp.coldStorageClientVaCents * bpsDenom :=
    ceil_div_le_iff _ bpsDenom _ (by decide)
  have hminGe :
      (inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps ≤
        ((inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps + (bpsDenom - 1)) /
          bpsDenom * bpsDenom :=
    (ceil_div_le_iff _ bpsDenom _ (by decide)).mp (Nat.le_refl _)
  have hminLeTotal :
      ((inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps + (bpsDenom - 1)) /
          bpsDenom ≤
        inp.coldStorageClientVaCents + inp.hotStorageClientVaCents := by
    apply (ceil_div_le_iff _ bpsDenom _ (by decide)).mpr
    simp only [minColdStorageBps, bpsDenom]
    omega
  refine ⟨?_, ?_, ?_, hminGe⟩
  · simp only [decide_eq_true_eq]
    exact hceil.symm
  · by_cases hle :
        ((inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps + (bpsDenom - 1)) /
          bpsDenom ≤ inp.coldStorageClientVaCents
    · simp [hle, decide_eq_true (hceil.mp hle)]
    · have hfalse : ¬((inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps ≤
          inp.coldStorageClientVaCents * bpsDenom) := fun hc => hle (hceil.mpr hc)
      simp [hle, decide_eq_false hfalse]
      omega
  · by_cases hle :
        ((inp.coldStorageClientVaCents + inp.hotStorageClientVaCents) * minColdStorageBps + (bpsDenom - 1)) /
          bpsDenom ≤ inp.coldStorageClientVaCents
    · simp [hle]
    · simp only [hle, ↓reduceIte]
      omega

/-- Compensation arrangement ceiling division matches exact 50% cold + 100% hot cross-multiplication. -/
theorem cap615_compensation_ceil_iff_cross_mult
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r) :
    (r.compensationCompliant = true ↔
        inp.coldStorageClientVaCents * compColdStorageBps + inp.hotStorageClientVaCents * compHotStorageBps ≤
          inp.compensationCoverageCents * bpsDenom) ∧
      (r.compensationShortfallCents = 0 ↔ r.compensationCompliant = true) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.receipt
  dsimp only
  have hceil :
      ((inp.coldStorageClientVaCents * compColdStorageBps + inp.hotStorageClientVaCents * compHotStorageBps) +
            (bpsDenom - 1)) / bpsDenom ≤ inp.compensationCoverageCents ↔
        inp.coldStorageClientVaCents * compColdStorageBps + inp.hotStorageClientVaCents * compHotStorageBps ≤
          inp.compensationCoverageCents * bpsDenom :=
    ceil_div_le_iff _ bpsDenom _ (by decide)
  refine ⟨?_, ?_⟩
  · simp only [decide_eq_true_eq]
    exact hceil
  · by_cases hle :
        ((inp.coldStorageClientVaCents * compColdStorageBps + inp.hotStorageClientVaCents * compHotStorageBps) +
            (bpsDenom - 1)) / bpsDenom ≤ inp.compensationCoverageCents
    · simp [hle]
    · simp [hle]
      omega

/-- Moving client VA from cold to hot never decreases required compensation backing. -/
theorem cap615_compensation_hot_costs_double_cold
    (inp₁ inp₂ : VatpInput) (r₁ r₂ : VatpResult)
    (h₁ : evalVatp inp₁ = .ok r₁) (h₂ : evalVatp inp₂ = .ok r₂)
    (hTotal : inp₁.coldStorageClientVaCents + inp₁.hotStorageClientVaCents =
      inp₂.coldStorageClientVaCents + inp₂.hotStorageClientVaCents)
    (hMoreHot : inp₁.hotStorageClientVaCents ≤ inp₂.hotStorageClientVaCents) :
    r₁.requiredCompensationCents ≤ r₂.requiredCompensationCents := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₁ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₂ r₂).mp h₂
  unfold VatpInput.receipt
  dsimp only
  apply Nat.div_le_div_right
  simp only [compColdStorageBps, compHotStorageBps, bpsDenom]
  omega

/-- Retail token admission requires non-security, >= 12m track record, >= 2 acceptable indices, >= 2 independent providers; PI 12m track record waived from 2025-11-03. -/
theorem cap615_token_admission_retail_vs_pi
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r) :
    (inp.tokenIsSecurity = true → r.tokenAdmissionEligible = false) ∧
      (inp.tokenInvestorClass = .professionalInvestor →
        piTrackRecordWaiverDate.toKey ≤ inp.assessmentDate.toKey →
        (r.tokenAdmissionEligible = true ↔ inp.tokenIsSecurity = false)) ∧
      (inp.tokenInvestorClass = .professionalInvestor →
        inp.assessmentDate.toKey < piTrackRecordWaiverDate.toKey →
        (r.tokenAdmissionEligible = true ↔
          inp.tokenIsSecurity = false ∧ retailMinTrackRecordMonths ≤ inp.tokenTrackRecordMonths)) ∧
      (inp.tokenInvestorClass = .retail →
        (r.tokenAdmissionEligible = true ↔
          inp.tokenIsSecurity = false ∧
            retailMinTrackRecordMonths ≤ inp.tokenTrackRecordMonths ∧
            retailMinAcceptableIndices ≤ inp.tokenAcceptableIndicesCount ∧
            retailMinIndependentProviders ≤ inp.tokenIndependentIndexProvidersCount)) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.receipt
  dsimp only
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hs
    simp [hs]
  · intro hpi hge
    cases hs : inp.tokenIsSecurity <;> simp [hpi, hge]
  · intro hpi hlt
    have hnot : ¬(piTrackRecordWaiverDate.toKey ≤ inp.assessmentDate.toKey) := Nat.not_le_of_gt hlt
    cases hs : inp.tokenIsSecurity <;> simp [hpi, hnot]
  · intro hret
    cases hs : inp.tokenIsSecurity <;> simp [hret]

/-- ss. 53ZRD(5) and 53ZRE criminal penalty ceilings match statutory amounts and daily continuing-offence rates. -/
theorem cap615_penalty_ceilings_exact
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r) :
    (r.unlicensedOperationOffence = true →
      r.maxSummaryFineCents = summaryMaxFineCents + inp.continuingOffenceDays * summaryDailyFineCents ∧
        r.maxSummaryImprisonmentMonths = summaryMaxImprisonmentMonths ∧
        r.maxIndictmentFineCents = indictmentMaxFineCents + inp.continuingOffenceDays * indictmentDailyFineCents ∧
        r.maxIndictmentImprisonmentMonths = indictmentMaxImprisonmentMonths) ∧
      (r.unlicensedOperationOffence = false →
        r.maxSummaryFineCents = 0 ∧
          r.maxSummaryImprisonmentMonths = 0 ∧
          r.maxIndictmentFineCents = 0 ∧
          r.maxIndictmentImprisonmentMonths = 0) ∧
      (r.advertisingOffenceExposed = true →
        r.maxAdvertisingFineCents = advertisingMaxFineCents ∧
          r.maxAdvertisingImprisonmentMonths = advertisingMaxImprisonmentMonths) ∧
      (r.advertisingOffenceExposed = false →
        r.maxAdvertisingFineCents = 0 ∧ r.maxAdvertisingImprisonmentMonths = 0) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.receipt
  dsimp only
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hu; simp only [hu, ↓reduceIte, and_self]
  · intro hu; simp only [hu, Bool.false_eq_true, ↓reduceIte, and_self]
  · intro ha; simp only [ha, ↓reduceIte, and_self]
  · intro ha; simp only [ha, Bool.false_eq_true, ↓reduceIte, and_self]

/-- Monotonicity of financial resources and compensation compliance and shortfalls. -/
theorem cap615_financial_and_compensation_monotonic
    (inp₁ inp₂ : VatpInput) (r₁ r₂ : VatpResult)
    (h₁ : evalVatp inp₁ = .ok r₁) (h₂ : evalVatp inp₂ = .ok r₂)
    (hPaid : inp₁.paidUpShareCapitalCents ≤ inp₂.paidUpShareCapitalCents)
    (hLiq : inp₁.liquidCapitalCents ≤ inp₂.liquidCapitalCents)
    (hVar : inp₂.variableRequiredLiquidCapitalCents ≤ inp₁.variableRequiredLiquidCapitalCents)
    (hOpex : inp₂.monthlyOperatingExpensesCents ≤ inp₁.monthlyOperatingExpensesCents)
    (hHkLiq : inp₁.hkLiquidAssetsExVaCents ≤ inp₂.hkLiquidAssetsExVaCents)
    (hColdEq : inp₁.coldStorageClientVaCents = inp₂.coldStorageClientVaCents)
    (hHotEq : inp₁.hotStorageClientVaCents = inp₂.hotStorageClientVaCents)
    (hComp : inp₁.compensationCoverageCents ≤ inp₂.compensationCoverageCents) :
    (r₁.financialResourcesCompliant = true → r₂.financialResourcesCompliant = true) ∧
      r₂.paidUpCapitalShortfallCents ≤ r₁.paidUpCapitalShortfallCents ∧
      r₂.liquidCapitalShortfallCents ≤ r₁.liquidCapitalShortfallCents ∧
      r₂.opexReserveShortfallCents ≤ r₁.opexReserveShortfallCents ∧
      (r₁.compensationCompliant = true → r₂.compensationCompliant = true) ∧
      r₂.compensationShortfallCents ≤ r₁.compensationShortfallCents := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₁ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp₂ r₂).mp h₂
  unfold VatpInput.receipt
  dsimp only
  have hReqLiqLe :
      (if inp₂.variableRequiredLiquidCapitalCents ≤ minLiquidCapitalFloorCents
        then minLiquidCapitalFloorCents else inp₂.variableRequiredLiquidCapitalCents) ≤
      (if inp₁.variableRequiredLiquidCapitalCents ≤ minLiquidCapitalFloorCents
        then minLiquidCapitalFloorCents else inp₁.variableRequiredLiquidCapitalCents) := by
    by_cases h1 : inp₁.variableRequiredLiquidCapitalCents ≤ minLiquidCapitalFloorCents <;>
      by_cases h2 : inp₂.variableRequiredLiquidCapitalCents ≤ minLiquidCapitalFloorCents <;>
      simp [h1, h2] <;> omega
  have hReqOpexLe :
      inp₂.monthlyOperatingExpensesCents * opexReserveMonths ≤
        inp₁.monthlyOperatingExpensesCents * opexReserveMonths :=
    Nat.mul_le_mul_right opexReserveMonths hOpex
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro hf
    simp only [Bool.and_eq_true, decide_eq_true_eq] at hf ⊢
    exact ⟨⟨by omega, by omega⟩, by omega⟩
  · by_cases p1 : minPaidUpCapitalCents ≤ inp₁.paidUpShareCapitalCents <;>
      by_cases p2 : minPaidUpCapitalCents ≤ inp₂.paidUpShareCapitalCents <;>
      simp [p1, p2] <;> omega
  · by_cases l1 : (if inp₁.variableRequiredLiquidCapitalCents ≤ minLiquidCapitalFloorCents
        then minLiquidCapitalFloorCents else inp₁.variableRequiredLiquidCapitalCents) ≤ inp₁.liquidCapitalCents <;>
      by_cases l2 : (if inp₂.variableRequiredLiquidCapitalCents ≤ minLiquidCapitalFloorCents
        then minLiquidCapitalFloorCents else inp₂.variableRequiredLiquidCapitalCents) ≤ inp₂.liquidCapitalCents <;>
      simp only [l1, l2, decide_true, decide_false, ↓reduceIte, Bool.false_eq_true] <;> omega
  · by_cases o1 : inp₁.monthlyOperatingExpensesCents * opexReserveMonths ≤ inp₁.hkLiquidAssetsExVaCents <;>
      by_cases o2 : inp₂.monthlyOperatingExpensesCents * opexReserveMonths ≤ inp₂.hkLiquidAssetsExVaCents <;>
      simp [o1, o2] <;> omega
  · intro hc
    rw [hColdEq, hHotEq] at hc
    simp only [decide_eq_true_eq] at hc ⊢
    omega
  · rw [hColdEq, hHotEq]
    by_cases c1 :
        (inp₂.coldStorageClientVaCents * compColdStorageBps + inp₂.hotStorageClientVaCents * compHotStorageBps +
          (bpsDenom - 1)) / bpsDenom ≤ inp₁.compensationCoverageCents <;>
      by_cases c2 :
        (inp₂.coldStorageClientVaCents * compColdStorageBps + inp₂.hotStorageClientVaCents * compHotStorageBps +
          (bpsDenom - 1)) / bpsDenom ≤ inp₂.compensationCoverageCents <;>
      simp [c1, c2] <;> omega

/-- Schedule coverage guard steps verification_tier down to Tier 1 strictly after 2027-03-31. -/
theorem cap615_coverage_guard_step_down
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r) :
    (inp.assessmentDate.toKey ≤ coveredUntilDate.toKey → r.verificationTier = .tier3Lean4Proved) ∧
      (coveredUntilDate.toKey < inp.assessmentDate.toKey → r.verificationTier = .tier1OfficialVectors) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.receipt stepDownIfPast vatpSchedule DatedSchedule.inCoverage DatedSchedule.beforeStart DatedSchedule.afterEnd
  dsimp only
  refine ⟨?_, ?_⟩
  · intro hle
    have hnot : ¬(coveredUntilDate.toKey < inp.assessmentDate.toKey) := by omega
    simp [decide_eq_false hnot]
  · intro hgt
    simp [decide_eq_true hgt]

/-- Soundness of overall compliance once Part 5B is in force. -/
theorem cap615_overall_compliant_soundness
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r)
    (hIn : r.inForce = true) (hOk : r.overallCompliant = true) :
    r.unlicensedOperationOffence = false ∧
      r.advertisingOffenceExposed = false ∧
      ((inp.isSfcLicensedVatp = true ∨ r.sch3gDeemedLicensedActive = true) →
        r.financialResourcesCompliant = true ∧
          r.custodyAndCompensationCompliant = true ∧
          r.tokenAdmissionEligible = true) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.receipt at hIn hOk ⊢
  dsimp only at hIn hOk ⊢
  have hbool : ∀ (inF unlic adv lic deem fin cc tok : Bool),
      inF = true →
      (!inF || (!unlic && !adv && (!(lic || deem) || (fin && cc && tok)))) = true →
      unlic = false ∧ adv = false ∧ ((lic = true ∨ deem = true) → fin = true ∧ cc = true ∧ tok = true) := by
    intro inF unlic adv lic deem fin cc tok h1 h2
    subst h1
    cases unlic <;> cases adv <;> cases lic <;> cases deem <;> cases fin <;> cases cc <;> cases tok <;> simp_all
  exact hbool _ _ _ _ _ _ _ _ hIn hOk

/-- Validated inputs satisfy calendar bounds, amount bounds, provider/index bound, and strict chronological cutoff ordering. -/
theorem cap615_eval_ok_bounds
    (inp : VatpInput) (r : VatpResult) (h : evalVatp inp = .ok r) :
    commencementDate.toKey < transitionalWindowEndDate.toKey ∧
      transitionalWindowEndDate.toKey < sch3gDeemedLicensedDate.toKey ∧
      sch3gDeemedLicensedDate.toKey < piTrackRecordWaiverDate.toKey ∧
      piTrackRecordWaiverDate.toKey < coveredUntilDate.toKey ∧
      1900 ≤ inp.assessmentDate.year ∧ inp.assessmentDate.year ≤ 2100 ∧
      1 ≤ inp.assessmentDate.month ∧ inp.assessmentDate.month ≤ 12 ∧
      1 ≤ inp.assessmentDate.day ∧
      inp.assessmentDate.day ≤ daysInMonth inp.assessmentDate.year inp.assessmentDate.month ∧
      inp.paidUpShareCapitalCents ≤ maxAmountCents ∧
      inp.liquidCapitalCents ≤ maxAmountCents ∧
      inp.variableRequiredLiquidCapitalCents ≤ maxAmountCents ∧
      inp.monthlyOperatingExpensesCents ≤ maxAmountCents ∧
      inp.hkLiquidAssetsExVaCents ≤ maxAmountCents ∧
      inp.coldStorageClientVaCents ≤ maxAmountCents ∧
      inp.hotStorageClientVaCents ≤ maxAmountCents ∧
      inp.compensationCoverageCents ≤ maxAmountCents ∧
      inp.tokenTrackRecordMonths ≤ maxMonths ∧
      inp.tokenAcceptableIndicesCount ≤ maxCount ∧
      inp.tokenIndependentIndexProvidersCount ≤ maxCount ∧
      inp.tokenIndependentIndexProvidersCount ≤ inp.tokenAcceptableIndicesCount ∧
      inp.continuingOffenceDays ≤ maxDays := by
  obtain ⟨herr, -⟩ := (eval_ok_iff inp r).mp h
  unfold VatpInput.firstError at herr
  have hcut : commencementDate.toKey < transitionalWindowEndDate.toKey ∧
      transitionalWindowEndDate.toKey < sch3gDeemedLicensedDate.toKey ∧
      sch3gDeemedLicensedDate.toKey < piTrackRecordWaiverDate.toKey ∧
      piTrackRecordWaiverDate.toKey < coveredUntilDate.toKey := by decide
  refine ⟨hcut.1, hcut.2.1, hcut.2.2.1, hcut.2.2.2, ?_⟩
  have hifp : ∀ (c : Prop) [Decidable c] (a : String) (b : Option String),
      (if c then some a else b) = none → ¬c ∧ b = none := by
    intro c _ a b hb
    by_cases hc : c
    · rw [ite_eq_left hc] at hb; cases hb
    · rw [ite_eq_right hc] at hb; exact ⟨hc, hb⟩
  obtain ⟨hy, herr⟩ := hifp _ _ _ herr
  obtain ⟨hm, herr⟩ := hifp _ _ _ herr
  obtain ⟨hd, herr⟩ := hifp _ _ _ herr
  obtain ⟨hpaid, herr⟩ := hifp _ _ _ herr
  obtain ⟨hliq, herr⟩ := hifp _ _ _ herr
  obtain ⟨hvar, herr⟩ := hifp _ _ _ herr
  obtain ⟨hopex, herr⟩ := hifp _ _ _ herr
  obtain ⟨hhkliq, herr⟩ := hifp _ _ _ herr
  obtain ⟨hcold, herr⟩ := hifp _ _ _ herr
  obtain ⟨hhot, herr⟩ := hifp _ _ _ herr
  obtain ⟨hcomp, herr⟩ := hifp _ _ _ herr
  obtain ⟨htrack, herr⟩ := hifp _ _ _ herr
  obtain ⟨hidx, herr⟩ := hifp _ _ _ herr
  obtain ⟨hprov, herr⟩ := hifp _ _ _ herr
  obtain ⟨hprovle, herr⟩ := hifp _ _ _ herr
  obtain ⟨hdays, -⟩ := hifp _ _ _ herr
  have hfalse : ∀ (a b : Prop) [Decidable a] [Decidable b],
      ¬((decide a || decide b) = true) → ¬a ∧ ¬b := by
    intro a b _ _ hne
    exact ⟨fun ha => hne (by rw [decide_eq_true ha]; rfl),
           fun hb => hne (by rw [decide_eq_true hb, Bool.or_true])⟩
  have ⟨hy1, hy2⟩ := hfalse _ _ hy
  have ⟨hm1, hm2⟩ := hfalse _ _ hm
  have ⟨hd1, hd2⟩ := hfalse _ _ hd
  exact ⟨Nat.le_of_not_lt hy1, Nat.le_of_not_lt hy2,
    Nat.le_of_not_lt hm1, Nat.le_of_not_lt hm2,
    Nat.le_of_not_lt hd1, Nat.le_of_not_lt hd2,
    Nat.le_of_not_lt hpaid, Nat.le_of_not_lt hliq, Nat.le_of_not_lt hvar, Nat.le_of_not_lt hopex,
    Nat.le_of_not_lt hhkliq, Nat.le_of_not_lt hcold, Nat.le_of_not_lt hhot, Nat.le_of_not_lt hcomp,
    Nat.le_of_not_lt htrack, Nat.le_of_not_lt hidx, Nat.le_of_not_lt hprov,
    Nat.le_of_not_lt hprovle, Nat.le_of_not_lt hdays⟩

/-! ## CLI -/

def cap615VatpLeanTheorems : List String := [
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_commencement_and_transitional_window",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_financial_resources_gates",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_cold_storage_iff_hot_cap",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_cold_storage_ceil_shortfall_exact",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_compensation_ceil_iff_cross_mult",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_compensation_hot_costs_double_cold",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_token_admission_retail_vs_pi",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_penalty_ceilings_exact",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_financial_and_compensation_monotonic",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_coverage_guard_step_down",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_overall_compliant_soundness",
  "HKRules.Rules.Securities.VatpLicensingCustody.cap615_eval_ok_bounds"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  if s != s.trimAscii.toString then
    .error s!"{label} must use strict YYYY-MM-DD with no surrounding whitespace."
  else
    match parseISO s with
    | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
    | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseInvestorClass (s : String) : Except String InvestorClass :=
  if s == "retail" then .ok .retail
  else if s == "professional_investor" then .ok .professionalInvestor
  else .error s!"Unsupported token_investor_class: {s}"

/--
  `hk-rules cap615-vatp <assessment_date> <carries_on_va_service_in_hk> <actively_markets_to_hk>
  <is_sfc_licensed_vatp> <is_pre_existing_transitional_applicant> <applied_by_2024_02_29_sch3g_pending>
  <paid_up_share_capital_cents> <liquid_capital_cents> <variable_required_liquid_capital_cents>
  <monthly_operating_expenses_cents> <hk_liquid_assets_ex_va_cents> <cold_storage_client_va_cents>
  <hot_storage_client_va_cents> <compensation_coverage_cents> <token_investor_class>
  <token_is_security> <token_track_record_months> <token_acceptable_indices_count>
  <token_independent_index_providers_count> <unauthorized_advertising> <continuing_offence_days>`.
-/
def evalVatpCli (args : List String) : Except String String := do
  match args with
  | [dateStr, carriesStr, marketsStr, licStr, transStr, sch3gStr, paidStr, liqStr, varRlcStr,
     opexStr, hkLiqStr, coldStr, hotStr, compStr, invStr, secStr, trackStr, idxStr,
     provStr, advStr, contStr] =>
    let inp : VatpInput := {
      assessmentDate := ← parseIsoStrict "assessment_date" dateStr
      carriesOnVaServiceInHk := ← parseBoolStrict "carries_on_va_service_in_hk" carriesStr
      activelyMarketsToHk := ← parseBoolStrict "actively_markets_to_hk" marketsStr
      isSfcLicensedVatp := ← parseBoolStrict "is_sfc_licensed_vatp" licStr
      isPreExistingTransitionalApplicant := ← parseBoolStrict "is_pre_existing_transitional_applicant" transStr
      appliedBy20240229Sch3gPending := ← parseBoolStrict "applied_by_2024_02_29_sch3g_pending" sch3gStr
      paidUpShareCapitalCents := ← parseNatStrict "paid_up_share_capital_cents" paidStr
      liquidCapitalCents := ← parseNatStrict "liquid_capital_cents" liqStr
      variableRequiredLiquidCapitalCents := ← parseNatStrict "variable_required_liquid_capital_cents" varRlcStr
      monthlyOperatingExpensesCents := ← parseNatStrict "monthly_operating_expenses_cents" opexStr
      hkLiquidAssetsExVaCents := ← parseNatStrict "hk_liquid_assets_ex_va_cents" hkLiqStr
      coldStorageClientVaCents := ← parseNatStrict "cold_storage_client_va_cents" coldStr
      hotStorageClientVaCents := ← parseNatStrict "hot_storage_client_va_cents" hotStr
      compensationCoverageCents := ← parseNatStrict "compensation_coverage_cents" compStr
      tokenInvestorClass := ← parseInvestorClass invStr
      tokenIsSecurity := ← parseBoolStrict "token_is_security" secStr
      tokenTrackRecordMonths := ← parseNatStrict "token_track_record_months" trackStr
      tokenAcceptableIndicesCount := ← parseNatStrict "token_acceptable_indices_count" idxStr
      tokenIndependentIndexProvidersCount := ← parseNatStrict "token_independent_index_providers_count" provStr
      unauthorizedAdvertising := ← parseBoolStrict "unauthorized_advertising" advStr
      continuingOffenceDays := ← parseNatStrict "continuing_offence_days" contStr
    }
    let r ← evalVatp inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "sfc.cap615_part5b.vatp_licensing_custody"),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("assessment_date", jStr r.assessmentDate.toISO),
      ("in_force", jBool r.inForce),
      ("in_transitional_window", jBool r.inTransitionalWindow),
      ("sfc_licence_required", jBool r.sfcLicenceRequired),
      ("transitional_relief_active", jBool r.transitionalReliefActive),
      ("sch3g_deemed_licensed_active", jBool r.sch3gDeemedLicensedActive),
      ("unlicensed_operation_offence", jBool r.unlicensedOperationOffence),
      ("advertising_offence_exposed", jBool r.advertisingOffenceExposed),
      ("required_paid_up_capital_cents", jNat r.requiredPaidUpCapitalCents),
      ("paid_up_capital_compliant", jBool r.paidUpCapitalCompliant),
      ("paid_up_capital_shortfall_cents", jNat r.paidUpCapitalShortfallCents),
      ("required_liquid_capital_cents", jNat r.requiredLiquidCapitalCents),
      ("liquid_capital_compliant", jBool r.liquidCapitalCompliant),
      ("liquid_capital_shortfall_cents", jNat r.liquidCapitalShortfallCents),
      ("required_opex_reserve_cents", jNat r.requiredOpexReserveCents),
      ("opex_reserve_compliant", jBool r.opexReserveCompliant),
      ("opex_reserve_shortfall_cents", jNat r.opexReserveShortfallCents),
      ("financial_resources_compliant", jBool r.financialResourcesCompliant),
      ("total_client_va_cents", jNat r.totalClientVaCents),
      ("min_cold_storage_cents", jNat r.minColdStorageCents),
      ("cold_storage_compliant", jBool r.coldStorageCompliant),
      ("hot_storage_within_cap", jBool r.hotStorageWithinCap),
      ("cold_storage_shortfall_cents", jNat r.coldStorageShortfallCents),
      ("custody_compliant", jBool r.custodyCompliant),
      ("required_compensation_cents", jNat r.requiredCompensationCents),
      ("compensation_compliant", jBool r.compensationCompliant),
      ("compensation_shortfall_cents", jNat r.compensationShortfallCents),
      ("custody_and_compensation_compliant", jBool r.custodyAndCompensationCompliant),
      ("token_investor_class", jStr r.tokenInvestorClass.toSlug),
      ("non_security_va_for_part5b", jBool r.nonSecurityVaForPart5b),
      ("pi_track_record_waived", jBool r.piTrackRecordWaived),
      ("track_record_compliant", jBool r.trackRecordCompliant),
      ("indices_compliant", jBool r.indicesCompliant),
      ("token_admission_eligible", jBool r.tokenAdmissionEligible),
      ("token_admission_reason", jStr r.tokenAdmissionReason),
      ("max_summary_fine_cents", jNat r.maxSummaryFineCents),
      ("max_summary_imprisonment_months", jNat r.maxSummaryImprisonmentMonths),
      ("max_indictment_fine_cents", jNat r.maxIndictmentFineCents),
      ("max_indictment_imprisonment_months", jNat r.maxIndictmentImprisonmentMonths),
      ("max_advertising_fine_cents", jNat r.maxAdvertisingFineCents),
      ("max_advertising_imprisonment_months", jNat r.maxAdvertisingImprisonmentMonths),
      ("overall_compliant", jBool r.overallCompliant),
      ("lean_theorems", jArr (cap615VatpLeanTheorems.map jStr))
    ]
  | _ => .error "expected 21 arguments"

private def runVatpCli (args : List String) : IO UInt32 := do
  if args.length != 21 then
    IO.eprintln "Usage: hk-rules cap615-vatp <assessment_date> <carries_on_va_service_in_hk> <actively_markets_to_hk> <is_sfc_licensed_vatp> <is_pre_existing_transitional_applicant> <applied_by_2024_02_29_sch3g_pending> <paid_up_share_capital_cents> <liquid_capital_cents> <variable_required_liquid_capital_cents> <monthly_operating_expenses_cents> <hk_liquid_assets_ex_va_cents> <cold_storage_client_va_cents> <hot_storage_client_va_cents> <compensation_coverage_cents> <token_investor_class> <token_is_security> <token_track_record_months> <token_acceptable_indices_count> <token_independent_index_providers_count> <unauthorized_advertising> <continuing_offence_days>"
    return 1
  match evalVatpCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap615-vatp", runVatpCli)
]

end HKRules.Rules.Securities.VatpLicensingCustody
