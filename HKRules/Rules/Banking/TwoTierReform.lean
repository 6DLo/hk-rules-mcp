/-
  HKRules.Rules.Banking.TwoTierReform
  Clean-room formalization of the Hong Kong Banking Legislation (Miscellaneous
  Amendments) Ordinance 2026 (Ord. No. 12 of 2026 Part 5, inserting Cap. 155
  Part IVA ss. 21A-21J), mirroring `hk_cap155_two_tier_banking_eval` in
  `hk_rules_mcp/rules/cap155_two_tier_banking_reform.py`:
  - Effective-date routing across three regimes:
    pre-2027-01-01 (`legacy_three_tier`),
    2027-01-01 to 2031-12-31 (`transitional_two_tier_window`),
    2032-01-01 onward (`two_tier_post_sunset`)
  - Cap. 155 Sch. 7 para. 6 paid-up share capital floors
    (Licensed Bank HK$300M, RLB HK$100M, DTC HK$25M)
  - Part IVA s. 21B streamlined DTC-to-RLB conversion gate
  - Part IVA s. 21J automatic revocation of unconverted DTCs on 2032-01-01
  - Part IVA ss. 21D-21F legacy pre-transition deposit grandfathering
    (HK$100k / 3 months, renewal below HK$500k maturing strictly before 2032-01-01;
    renewals of HK$500k+ satisfy the standard RLB floor)
    and s. 21G designated suspense account handling
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Banking.TwoTierReform

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

def passedDate : YMD := { year := 2026, month := 11, day := 18 }
def gazettedDate : YMD := { year := 2026, month := 11, day := 27 }
def reformCommencementDate : YMD := { year := 2027, month := 1, day := 1 }
def dtcSunsetDate : YMD := { year := 2032, month := 1, day := 1 }

def legacyTierCount : Nat := 3
def twoTierCount : Nat := 2

def licensedBankMinCapitalCents : Nat := 30000000000
def rlbMinCapitalCents : Nat := 10000000000
def dtcMinCapitalCents : Nat := 2500000000

def rlbMinDepositCents : Nat := 50000000
def dtcMinDepositCents : Nat := 10000000
def dtcMinMaturityMonths : Nat := 3

def maxAmountCents : Nat := 1000000000000000
def maxMonths : Nat := 1200

/-! ## Types -/

inductive InstitutionTier where
  | licensedBank
  | restrictedLicenceBank
  | depositTakingCompany
  deriving Repr, DecidableEq

def InstitutionTier.toSlug : InstitutionTier → String
  | .licensedBank => "licensed_bank"
  | .restrictedLicenceBank => "restricted_licence_bank"
  | .depositTakingCompany => "deposit_taking_company"

def InstitutionTier.minCapitalCents : InstitutionTier → Nat
  | .licensedBank => licensedBankMinCapitalCents
  | .restrictedLicenceBank => rlbMinCapitalCents
  | .depositTakingCompany => dtcMinCapitalCents

structure TwoTierReformInput where
  assessmentDate : YMD
  institutionTier : InstitutionTier
  isAuthorizationSuspended : Bool
  paidUpCapitalCents : Nat := 0
  isExistingPre2027Dtc : Bool := false
  isConvertedRlb : Bool := false
  hasGivenTransitionNotice : Bool := false
  transitionNoticeDate : Option YMD := none
  transitionEffectiveDate : Option YMD := none
  depositAmountCents : Nat := 0
  depositMaturityMonths : Nat := 0
  isLegacyPreTransitionDeposit : Bool := false
  isRenewalOrRollover : Bool := false
  depositMaturityDate : Option YMD := none
  isDesignatedSuspenseAccount : Bool := false
  deriving Repr, DecidableEq

structure TwoTierReformResult where
  assessmentDate : YMD
  institutionTier : InstitutionTier
  bankingRegime : String
  activeTierCount : Nat
  reformCommenced : Bool
  inTransitionWindow : Bool
  dtcTierAbolished : Bool
  daysUntilDtcSunset : Nat
  tierExistsInRegime : Bool
  s21jAutoRevocationTriggered : Bool
  authorizationActive : Bool
  requiredCapitalFloorCents : Nat
  capitalCompliant : Bool
  capitalShortfallCents : Nat
  rlbConversionCapitalRequiredCents : Nat
  rlbConversionCapitalMet : Bool
  rlbConversionCapitalShortfallCents : Nat
  transitionNoticeTimely : Bool
  dtcConversionEligible : Bool
  dtcConversionStatus : String
  depositHandlingRegime : String
  legacyGrandfatheringApplied : Bool
  effectiveMinDepositCents : Nat
  effectiveMinMaturityMonths : Nat
  depositSizeCompliant : Bool
  depositMaturityCompliant : Bool
  depositAmountShortfallCents : Nat
  depositMaturityShortfallMonths : Nat
  depositGateCompliant : Bool
  legacyRepaymentOrSuspenseRequired : Bool
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Pure Calendar Day Difference (Gregorian 1900..2100) -/

/-- Days count for proleptic Gregorian date `d` (valid for all `year >= 1`). -/
def civilDayNumber (d : YMD) : Nat :=
  let y2 := if d.month ≤ 2 then d.year - 1 else d.year
  let era := y2 / 400
  let yoe := y2 - era * 400
  let mp := if d.month > 2 then d.month - 3 else d.month + 9
  let doy := (153 * mp + 2) / 5 + (d.day - 1)
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

def daysUntilSunset (assessmentDate : YMD) : Nat :=
  if decide (dtcSunsetDate.toKey ≤ assessmentDate.toKey) then
    0
  else
    civilDayNumber dtcSunsetDate - civilDayNumber assessmentDate

/-! ## Core Evaluator -/

def isValidDate (d : YMD) : Bool :=
  d.year ≥ 1900 && d.year ≤ 2100 && d.month ≥ 1 && d.month ≤ 12 &&
  d.day ≥ 1 && d.day ≤ daysInMonth d.year d.month

private def validateInputPre (inp : TwoTierReformInput) : Except String Unit := do
  if !isValidDate inp.assessmentDate then
    throw "assessment_date must be between 1900-01-01 and 2100-12-31."
  if inp.paidUpCapitalCents > maxAmountCents then
    throw "paid_up_capital_cents exceeds maximum bound."
  if inp.depositAmountCents > maxAmountCents then
    throw "deposit_amount_cents exceeds maximum bound."
  if inp.depositMaturityMonths > maxMonths then
    throw "deposit_maturity_months exceeds maximum bound."
  match inp.transitionNoticeDate with
  | some d =>
    if !isValidDate d then throw "transition_notice_date must be between 1900-01-01 and 2100-12-31."
  | none => pure ()
  match inp.transitionEffectiveDate with
  | some d =>
    if !isValidDate d then throw "transition_effective_date must be between 1900-01-01 and 2100-12-31."
  | none => pure ()
  match inp.depositMaturityDate with
  | some d =>
    if !isValidDate d then throw "deposit_maturity_date must be between 1900-01-01 and 2100-12-31."
  | none => pure ()
  if inp.isExistingPre2027Dtc && inp.institutionTier == .licensedBank then
    throw "is_existing_pre_2027_dtc cannot be true for institution_tier 'licensed_bank'."
  if inp.isExistingPre2027Dtc && inp.institutionTier == .restrictedLicenceBank && !inp.isConvertedRlb then
    throw "is_existing_pre_2027_dtc requires is_converted_rlb=true when institution_tier is 'restricted_licence_bank'."
  if inp.hasGivenTransitionNotice && inp.transitionNoticeDate.isNone then
    throw "transition_notice_date is required when has_given_transition_notice is true."
  if !inp.hasGivenTransitionNotice && inp.transitionNoticeDate.isSome then
    throw "transition_notice_date must be null when has_given_transition_notice is false."
  match inp.transitionNoticeDate with
  | some nDt =>
    if nDt.toKey > inp.assessmentDate.toKey then
      throw "transition_notice_date cannot be after assessment_date."
  | none => pure ()

private def validateInputConvertedRlbRest (inp : TwoTierReformInput) : Except String Unit := do
  match inp.transitionEffectiveDate with
  | none => throw "transition_effective_date is required when is_converted_rlb is true."
  | some effDt =>
    if effDt.toKey < reformCommencementDate.toKey || effDt.toKey ≥ dtcSunsetDate.toKey then
      throw "transition_effective_date must be within 2027-01-01 to 2031-12-31."
    if effDt.toKey > inp.assessmentDate.toKey then
      throw "transition_effective_date cannot be after assessment_date."
    match inp.transitionNoticeDate with
    | some nDt =>
      if nDt.toKey < reformCommencementDate.toKey then
        throw "transition_notice_date must be on or after 2027-01-01 when is_converted_rlb is true."
      if nDt.toKey > effDt.toKey then
        throw "transition_notice_date cannot be after transition_effective_date."
    | none => pure ()

private def validateInputDepositChecks (inp : TwoTierReformInput) : Except String Unit := do
  if inp.isLegacyPreTransitionDeposit && !inp.isConvertedRlb then
    throw "is_legacy_pre_transition_deposit requires is_converted_rlb to be true."
  if !inp.isLegacyPreTransitionDeposit then
    if inp.isRenewalOrRollover then
      throw "is_renewal_or_rollover requires is_legacy_pre_transition_deposit to be true."
    if inp.isDesignatedSuspenseAccount then
      throw "is_designated_suspense_account requires is_legacy_pre_transition_deposit to be true."
  if inp.isRenewalOrRollover && inp.isDesignatedSuspenseAccount then
    throw "is_renewal_or_rollover and is_designated_suspense_account cannot both be true."
  if inp.isRenewalOrRollover then
    match inp.depositMaturityDate with
    | none => throw "deposit_maturity_date is required when is_renewal_or_rollover is true."
    | some matDt =>
      if matDt.toKey < inp.assessmentDate.toKey then
        throw "deposit_maturity_date cannot be before assessment_date for a renewal or rollover."
  else
    if inp.depositMaturityDate.isSome then
      throw "deposit_maturity_date must be null when is_renewal_or_rollover is false."

def validateInput (inp : TwoTierReformInput) : Except String Unit := do
  validateInputPre inp
  if inp.isConvertedRlb then
    if inp.institutionTier != .restrictedLicenceBank then
      throw "is_converted_rlb requires institution_tier to be 'restricted_licence_bank'."
    validateInputConvertedRlbRest inp
  else
    if inp.transitionEffectiveDate.isSome then
      throw "transition_effective_date must be null when is_converted_rlb is false."
  validateInputDepositChecks inp

def evalTwoTierReformCore (inp : TwoTierReformInput) : TwoTierReformResult :=
  let reformCommenced := decide (reformCommencementDate.toKey ≤ inp.assessmentDate.toKey)
  let dtcTierAbolished := decide (dtcSunsetDate.toKey ≤ inp.assessmentDate.toKey)
  let inTransitionWindow := reformCommenced && !dtcTierAbolished
  let bankingRegime :=
    if !reformCommenced then "legacy_three_tier"
    else if inTransitionWindow then "transitional_two_tier_window"
    else "two_tier_post_sunset"
  let activeTierCount := if dtcTierAbolished then twoTierCount else legacyTierCount
  let daysLeft := daysUntilSunset inp.assessmentDate

  let s21jTriggered :=
    (inp.institutionTier == .depositTakingCompany) && dtcTierAbolished
  let tierExists := !s21jTriggered
  let authActive := tierExists && !inp.isAuthorizationSuspended

  let reqCap := inp.institutionTier.minCapitalCents
  let capCompliant := decide (reqCap ≤ inp.paidUpCapitalCents)
  let capShortfall := reqCap - inp.paidUpCapitalCents

  let convCapReq := rlbMinCapitalCents
  let convCapMet := decide (convCapReq ≤ inp.paidUpCapitalCents)
  let convCapShortfall := convCapReq - inp.paidUpCapitalCents

  let noticeTimely :=
    inp.hasGivenTransitionNotice &&
    match inp.transitionNoticeDate with
    | some nDt =>
      decide (reformCommencementDate.toKey ≤ nDt.toKey) &&
      decide (nDt.toKey < dtcSunsetDate.toKey)
    | none => false

  let convEligible :=
    (inp.institutionTier == .depositTakingCompany) &&
    inp.isExistingPre2027Dtc &&
    inTransitionWindow &&
    !inp.isAuthorizationSuspended &&
    convCapMet &&
    noticeTimely

  let convStatus :=
    match inp.institutionTier with
    | .licensedBank => "not_applicable_licensed_bank"
    | .restrictedLicenceBank =>
      if inp.isConvertedRlb then "converted_rlb" else "not_applicable_rlb"
    | .depositTakingCompany =>
      if !reformCommenced then "window_not_open"
      else if dtcTierAbolished then "revoked_s21j_sunset"
      else if inp.isAuthorizationSuspended then "ineligible_suspended"
      else if !inp.isExistingPre2027Dtc then "ineligible_not_existing_dtc"
      else if !inp.hasGivenTransitionNotice then "awaiting_s21b_notice"
      else if !noticeTimely then "ineligible_notice_outside_window"
      else if !convCapMet then "ineligible_capital_shortfall"
      else "eligible_streamlined_conversion"

  let matPastSunset :=
    match inp.depositMaturityDate with
    | some mDt => decide (dtcSunsetDate.toKey ≤ mDt.toKey)
    | none => false

  let depTuple : String × Bool × Nat × Nat × Bool × Bool × Bool × Bool :=
    match inp.institutionTier with
    | .licensedBank =>
      ("lb_unrestricted", false, 0, 0, true, true, true, false)
    | .depositTakingCompany =>
      let szOk := decide (dtcMinDepositCents ≤ inp.depositAmountCents)
      let matOk := decide (dtcMinMaturityMonths ≤ inp.depositMaturityMonths)
      if dtcTierAbolished then
        ("dtc_revoked_post_sunset", false, dtcMinDepositCents, dtcMinMaturityMonths, szOk, matOk, false, false)
      else
        ("dtc_legacy_floor", false, dtcMinDepositCents, dtcMinMaturityMonths, szOk, matOk, szOk && matOk, false)
    | .restrictedLicenceBank =>
      if inp.isConvertedRlb && inp.isLegacyPreTransitionDeposit then
        if inp.isDesignatedSuspenseAccount then
          ("suspense_account_ss21fg", false, 0, 0, true, true, true, false)
        else if decide (rlbMinDepositCents ≤ inp.depositAmountCents) then
          ("rlb_standard_floor", false, rlbMinDepositCents, 0, true, true, true, false)
        else if dtcTierAbolished then
          ("grandfathering_expired_repay_or_suspense", false, rlbMinDepositCents, 0, false, true, false, true)
        else if inp.isRenewalOrRollover && matPastSunset then
          ("renewal_past_sunset_barred", false, rlbMinDepositCents, 0, false, true, false, true)
        else
          let szOk := decide (dtcMinDepositCents ≤ inp.depositAmountCents)
          let matOk := decide (dtcMinMaturityMonths ≤ inp.depositMaturityMonths)
          ("grandfathered_dtc_floor_ss21de", true, dtcMinDepositCents, dtcMinMaturityMonths, szOk, matOk, szOk && matOk, false)
      else
        let szOk := decide (rlbMinDepositCents ≤ inp.depositAmountCents)
        ("rlb_standard_floor", false, rlbMinDepositCents, 0, szOk, true, szOk, false)

  let (depRegime, gfApplied, effMinDep, effMinMat, depSizeOk, depMatOk, depGateOk, repayReq) := depTuple
  let depAmtShortfall := effMinDep - inp.depositAmountCents
  let depMatShortfall := effMinMat - inp.depositMaturityMonths
  let overallOk := authActive && capCompliant && depGateOk

  {
    assessmentDate := inp.assessmentDate
    institutionTier := inp.institutionTier
    bankingRegime := bankingRegime
    activeTierCount := activeTierCount
    reformCommenced := reformCommenced
    inTransitionWindow := inTransitionWindow
    dtcTierAbolished := dtcTierAbolished
    daysUntilDtcSunset := daysLeft
    tierExistsInRegime := tierExists
    s21jAutoRevocationTriggered := s21jTriggered
    authorizationActive := authActive
    requiredCapitalFloorCents := reqCap
    capitalCompliant := capCompliant
    capitalShortfallCents := capShortfall
    rlbConversionCapitalRequiredCents := convCapReq
    rlbConversionCapitalMet := convCapMet
    rlbConversionCapitalShortfallCents := convCapShortfall
    transitionNoticeTimely := noticeTimely
    dtcConversionEligible := convEligible
    dtcConversionStatus := convStatus
    depositHandlingRegime := depRegime
    legacyGrandfatheringApplied := gfApplied
    effectiveMinDepositCents := effMinDep
    effectiveMinMaturityMonths := effMinMat
    depositSizeCompliant := depSizeOk
    depositMaturityCompliant := depMatOk
    depositAmountShortfallCents := depAmtShortfall
    depositMaturityShortfallMonths := depMatShortfall
    depositGateCompliant := depGateOk
    legacyRepaymentOrSuspenseRequired := repayReq
    overallCompliant := overallOk
  }

def evalTwoTierReform (inp : TwoTierReformInput) : Except String TwoTierReformResult := do
  validateInput inp
  return evalTwoTierReformCore inp

/-! ## General Property Theorems -/

theorem cap155_two_tier_effective_date_routing
    (inp : TwoTierReformInput) (res : TwoTierReformResult)
    (h : evalTwoTierReform inp = .ok res) :
    (inp.assessmentDate.toKey < reformCommencementDate.toKey →
      res.bankingRegime = "legacy_three_tier" ∧
      res.activeTierCount = 3 ∧
      res.reformCommenced = false ∧
      res.inTransitionWindow = false ∧
      res.dtcTierAbolished = false) ∧
    (reformCommencementDate.toKey ≤ inp.assessmentDate.toKey →
      inp.assessmentDate.toKey < dtcSunsetDate.toKey →
      res.bankingRegime = "transitional_two_tier_window" ∧
      res.activeTierCount = 3 ∧
      res.reformCommenced = true ∧
      res.inTransitionWindow = true ∧
      res.dtcTierAbolished = false) ∧
    (dtcSunsetDate.toKey ≤ inp.assessmentDate.toKey →
      res.bankingRegime = "two_tier_post_sunset" ∧
      res.activeTierCount = 2 ∧
      res.reformCommenced = true ∧
      res.inTransitionWindow = false ∧
      res.dtcTierAbolished = true ∧
      res.daysUntilDtcSunset = 0) := by
  simp only [evalTwoTierReform, bind, Except.bind] at h
  split at h
  · contradiction
  · injection h with hEq
    subst hEq
    refine ⟨?_, ?_, ?_⟩
    · intro hPre
      have hNotC : ¬ (reformCommencementDate.toKey ≤ inp.assessmentDate.toKey) := by omega
      have hNotS : ¬ (dtcSunsetDate.toKey ≤ inp.assessmentDate.toKey) := by
        simp [reformCommencementDate, dtcSunsetDate, YMD.toKey] at hPre ⊢; omega
      simp [evalTwoTierReformCore, hNotC, hNotS, legacyTierCount]
    · intro hGeC hLtS
      have hNotS : ¬ (dtcSunsetDate.toKey ≤ inp.assessmentDate.toKey) := by omega
      simp [evalTwoTierReformCore, hGeC, hNotS, legacyTierCount]
    · intro hGeS
      have hGeC : reformCommencementDate.toKey ≤ inp.assessmentDate.toKey := by
        simp [reformCommencementDate, dtcSunsetDate, YMD.toKey] at hGeS ⊢; omega
      simp [evalTwoTierReformCore, hGeC, hGeS, twoTierCount, daysUntilSunset]

theorem cap155_s21j_dtc_auto_revocation_post_sunset
    (inp : TwoTierReformInput) (res : TwoTierReformResult)
    (h : evalTwoTierReform inp = .ok res) :
    (res.s21jAutoRevocationTriggered = true ↔
      inp.institutionTier = .depositTakingCompany ∧
      dtcSunsetDate.toKey ≤ inp.assessmentDate.toKey) ∧
    (res.s21jAutoRevocationTriggered = true →
      res.tierExistsInRegime = false ∧
      res.authorizationActive = false ∧
      res.depositGateCompliant = false ∧
      res.dtcConversionEligible = false ∧
      res.dtcConversionStatus = "revoked_s21j_sunset" ∧
      res.overallCompliant = false) := by
  simp only [evalTwoTierReform, bind, Except.bind] at h
  split at h
  · contradiction
  · injection h with hEq
    subst hEq
    constructor
    · simp only [evalTwoTierReformCore, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq]
    · intro hTrig
      simp only [evalTwoTierReformCore, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hTrig
      rcases hTrig with ⟨hTier, hGeS⟩
      have hGeC : reformCommencementDate.toKey ≤ inp.assessmentDate.toKey := by
        simp [reformCommencementDate, dtcSunsetDate, YMD.toKey] at hGeS ⊢; omega
      simp [evalTwoTierReformCore, hTier, hGeS, hGeC]

theorem cap155_s21b_dtc_conversion_eligibility_exact
    (inp : TwoTierReformInput) (res : TwoTierReformResult)
    (h : evalTwoTierReform inp = .ok res) :
    res.dtcConversionEligible = true ↔
      inp.institutionTier = .depositTakingCompany ∧
      inp.isExistingPre2027Dtc = true ∧
      reformCommencementDate.toKey ≤ inp.assessmentDate.toKey ∧
      inp.assessmentDate.toKey < dtcSunsetDate.toKey ∧
      inp.isAuthorizationSuspended = false ∧
      rlbMinCapitalCents ≤ inp.paidUpCapitalCents ∧
      res.transitionNoticeTimely = true := by
  simp only [evalTwoTierReform, bind, Except.bind] at h
  split at h
  · contradiction
  · injection h with hEq
    subst hEq
    simp only [evalTwoTierReformCore, Bool.and_eq_true, Bool.not_eq_true', beq_iff_eq,
      decide_eq_true_eq, decide_eq_false_iff_not, Nat.not_le, and_assoc]

theorem cap155_sch7_capital_floor_and_shortfall_exact
    (inp : TwoTierReformInput) (res : TwoTierReformResult)
    (h : evalTwoTierReform inp = .ok res) :
    res.requiredCapitalFloorCents = inp.institutionTier.minCapitalCents ∧
    res.capitalCompliant = decide (res.requiredCapitalFloorCents ≤ inp.paidUpCapitalCents) ∧
    res.capitalShortfallCents = res.requiredCapitalFloorCents - inp.paidUpCapitalCents ∧
    res.rlbConversionCapitalRequiredCents = rlbMinCapitalCents ∧
    res.rlbConversionCapitalMet = decide (rlbMinCapitalCents ≤ inp.paidUpCapitalCents) ∧
    res.rlbConversionCapitalShortfallCents = rlbMinCapitalCents - inp.paidUpCapitalCents := by
  simp only [evalTwoTierReform, bind, Except.bind] at h
  split at h
  · contradiction
  · injection h with hEq
    subst hEq
    simp [evalTwoTierReformCore]

theorem cap155_deposit_tier_and_grandfathering_gates
    (inp : TwoTierReformInput) (res : TwoTierReformResult)
    (h : evalTwoTierReform inp = .ok res) :
    (inp.institutionTier = .licensedBank →
      res.depositHandlingRegime = "lb_unrestricted" ∧
      res.effectiveMinDepositCents = 0 ∧
      res.effectiveMinMaturityMonths = 0 ∧
      res.depositGateCompliant = true) ∧
    (inp.institutionTier = .depositTakingCompany →
      inp.assessmentDate.toKey < dtcSunsetDate.toKey →
      res.depositHandlingRegime = "dtc_legacy_floor" ∧
      res.effectiveMinDepositCents = dtcMinDepositCents ∧
      res.effectiveMinMaturityMonths = dtcMinMaturityMonths ∧
      res.depositGateCompliant =
        (decide (dtcMinDepositCents ≤ inp.depositAmountCents) &&
         decide (dtcMinMaturityMonths ≤ inp.depositMaturityMonths))) ∧
    (inp.institutionTier = .restrictedLicenceBank →
      !(inp.isConvertedRlb && inp.isLegacyPreTransitionDeposit) →
      res.depositHandlingRegime = "rlb_standard_floor" ∧
      res.legacyGrandfatheringApplied = false ∧
      res.effectiveMinDepositCents = rlbMinDepositCents ∧
      res.effectiveMinMaturityMonths = 0 ∧
      res.depositGateCompliant = decide (rlbMinDepositCents ≤ inp.depositAmountCents)) := by
  simp only [evalTwoTierReform, bind, Except.bind] at h
  split at h
  · contradiction
  · injection h with hEq
    subst hEq
    refine ⟨?_, ?_, ?_⟩
    · intro hLB
      simp [evalTwoTierReformCore, hLB]
    · intro hDTC hLtS
      have hNotS : ¬ (dtcSunsetDate.toKey ≤ inp.assessmentDate.toKey) := by omega
      simp [evalTwoTierReformCore, hDTC, hNotS]
    · intro hRLB hNotLeg
      simp only [evalTwoTierReformCore, hRLB]
      cases hConv : inp.isConvertedRlb <;> cases hLeg : inp.isLegacyPreTransitionDeposit <;>
        simp [hConv, hLeg] at hNotLeg ⊢

private theorem validateInput_converted_rlb_tier
    (inp : TwoTierReformInput) (hVal : validateInput inp = .ok ())
    (hConv : inp.isConvertedRlb = true) :
    inp.institutionTier = .restrictedLicenceBank := by
  unfold validateInput at hVal
  cases hPre : validateInputPre inp with
  | error e =>
    simp [hPre, bind, Except.bind] at hVal
  | ok u =>
    cases u
    cases hT : inp.institutionTier <;>
      simp [hPre, hConv, hT, bind, Except.bind, throw, throwThe, MonadExceptOf.throw] at hVal ⊢

theorem cap155_renewal_past_sunset_always_barred
    (inp : TwoTierReformInput) (res : TwoTierReformResult)
    (matDt : YMD)
    (h : evalTwoTierReform inp = .ok res)
    (hConv : inp.isConvertedRlb = true)
    (hLeg : inp.isLegacyPreTransitionDeposit = true)
    (hRen : inp.isRenewalOrRollover = true)
    (hSusp : inp.isDesignatedSuspenseAccount = false)
    (hLtS : inp.assessmentDate.toKey < dtcSunsetDate.toKey)
    (hMat : inp.depositMaturityDate = some matDt)
    (hPast : dtcSunsetDate.toKey ≤ matDt.toKey)
    (hBelowRlb : inp.depositAmountCents < rlbMinDepositCents) :
    res.depositHandlingRegime = "renewal_past_sunset_barred" ∧
    res.legacyGrandfatheringApplied = false ∧
    res.effectiveMinDepositCents = rlbMinDepositCents ∧
    res.effectiveMinMaturityMonths = 0 ∧
    res.depositSizeCompliant = false ∧
    res.depositAmountShortfallCents = rlbMinDepositCents - inp.depositAmountCents ∧
    res.depositGateCompliant = false ∧
    res.legacyRepaymentOrSuspenseRequired = true ∧
    res.overallCompliant = false := by
  unfold evalTwoTierReform at h
  cases hVal : validateInput inp with
  | error e =>
    simp [hVal, bind, Except.bind] at h
  | ok u =>
    cases u
    simp only [hVal, bind, Except.bind, pure, Except.pure] at h
    injection h with hEq
    subst hEq
    have hTier : inp.institutionTier = .restrictedLicenceBank :=
      validateInput_converted_rlb_tier inp hVal hConv
    have hNotS : ¬ (dtcSunsetDate.toKey ≤ inp.assessmentDate.toKey) := by omega
    have hNotRlb : ¬ (rlbMinDepositCents ≤ inp.depositAmountCents) := by omega
    simp [evalTwoTierReformCore, hTier, hConv, hLeg, hRen, hSusp, hNotS, hNotRlb, hMat, hPast]

theorem cap155_rlb_500k_always_standard_floor
    (inp : TwoTierReformInput) (res : TwoTierReformResult)
    (h : evalTwoTierReform inp = .ok res)
    (hTier : inp.institutionTier = .restrictedLicenceBank)
    (hNotSusp : inp.isDesignatedSuspenseAccount = false)
    (hGeRlb : rlbMinDepositCents ≤ inp.depositAmountCents) :
    res.depositHandlingRegime = "rlb_standard_floor" ∧
    res.legacyGrandfatheringApplied = false ∧
    res.effectiveMinDepositCents = rlbMinDepositCents ∧
    res.effectiveMinMaturityMonths = 0 ∧
    res.depositGateCompliant = true ∧
    res.legacyRepaymentOrSuspenseRequired = false := by
  simp only [evalTwoTierReform, bind, Except.bind] at h
  split at h
  · contradiction
  · injection h with hEq
    subst hEq
    simp only [evalTwoTierReformCore, hTier, hNotSusp, hGeRlb]
    cases hConv : inp.isConvertedRlb <;> cases hLeg : inp.isLegacyPreTransitionDeposit <;>
      simp [hConv, hLeg, hGeRlb]

theorem cap155_suspense_account_preserves_compliance
    (inp : TwoTierReformInput) (res : TwoTierReformResult)
    (h : evalTwoTierReform inp = .ok res)
    (hConv : inp.isConvertedRlb = true)
    (hLeg : inp.isLegacyPreTransitionDeposit = true)
    (hSusp : inp.isDesignatedSuspenseAccount = true) :
    res.depositHandlingRegime = "suspense_account_ss21fg" ∧
    res.legacyGrandfatheringApplied = false ∧
    res.effectiveMinDepositCents = 0 ∧
    res.effectiveMinMaturityMonths = 0 ∧
    res.depositGateCompliant = true ∧
    res.legacyRepaymentOrSuspenseRequired = false := by
  unfold evalTwoTierReform at h
  cases hVal : validateInput inp with
  | error e =>
    simp [hVal, bind, Except.bind] at h
  | ok u =>
    cases u
    simp only [hVal, bind, Except.bind, pure, Except.pure] at h
    injection h with hEq
    subst hEq
    have hTier : inp.institutionTier = .restrictedLicenceBank :=
      validateInput_converted_rlb_tier inp hVal hConv
    simp [evalTwoTierReformCore, hTier, hConv, hLeg, hSusp]

theorem cap155_paid_up_capital_monotonic
    (inp : TwoTierReformInput) (c1 c2 : Nat)
    (res1 res2 : TwoTierReformResult)
    (h1 : evalTwoTierReform { inp with paidUpCapitalCents := c1 } = .ok res1)
    (h2 : evalTwoTierReform { inp with paidUpCapitalCents := c2 } = .ok res2)
    (hLe : c1 ≤ c2) :
    (res1.capitalCompliant = true → res2.capitalCompliant = true) ∧
    res2.capitalShortfallCents ≤ res1.capitalShortfallCents ∧
    (res1.rlbConversionCapitalMet = true → res2.rlbConversionCapitalMet = true) ∧
    res2.rlbConversionCapitalShortfallCents ≤ res1.rlbConversionCapitalShortfallCents ∧
    (res1.dtcConversionEligible = true → res2.dtcConversionEligible = true) ∧
    (res1.overallCompliant = true → res2.overallCompliant = true) := by
  simp only [evalTwoTierReform, bind, Except.bind] at h1 h2
  split at h1
  · contradiction
  · split at h2
    · contradiction
    · injection h1 with hEq1
      injection h2 with hEq2
      subst hEq1; subst hEq2
      simp only [evalTwoTierReformCore]
      refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
      · intro hC
        simp only [decide_eq_true_eq] at hC ⊢
        omega
      · omega
      · intro hM
        simp only [decide_eq_true_eq] at hM ⊢
        omega
      · omega
      · intro hElig
        simp only [Bool.and_eq_true, decide_eq_true_eq] at hElig ⊢
        refine ⟨⟨⟨⟨⟨hElig.1.1.1.1.1, hElig.1.1.1.1.2⟩, hElig.1.1.1.2⟩, hElig.1.1.2⟩, ?_⟩, hElig.2⟩
        omega
      · intro hAll
        simp only [Bool.and_eq_true, decide_eq_true_eq] at hAll ⊢
        refine ⟨⟨hAll.1.1, ?_⟩, hAll.2⟩
        omega

/-! ## CLI -/

def twoTierReformLeanTheorems : List String := [
  "HKRules.Rules.Banking.TwoTierReform.cap155_two_tier_effective_date_routing",
  "HKRules.Rules.Banking.TwoTierReform.cap155_s21j_dtc_auto_revocation_post_sunset",
  "HKRules.Rules.Banking.TwoTierReform.cap155_s21b_dtc_conversion_eligibility_exact",
  "HKRules.Rules.Banking.TwoTierReform.cap155_sch7_capital_floor_and_shortfall_exact",
  "HKRules.Rules.Banking.TwoTierReform.cap155_deposit_tier_and_grandfathering_gates",
  "HKRules.Rules.Banking.TwoTierReform.cap155_renewal_past_sunset_always_barred",
  "HKRules.Rules.Banking.TwoTierReform.cap155_suspense_account_preserves_compliance",
  "HKRules.Rules.Banking.TwoTierReform.cap155_rlb_500k_always_standard_floor",
  "HKRules.Rules.Banking.TwoTierReform.cap155_paid_up_capital_monotonic"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros are not allowed for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  if s.length != 10 then
    .error s!"{label} must use strict YYYY-MM-DD format."
  else
    match parseISO s with
    | some d =>
      if d.toISO == s then .ok d else .error s!"{label} must use strict YYYY-MM-DD format."
    | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  if s == "null" then .ok none
  else
    match parseIsoStrict label s with
    | .ok d => .ok (some d)
    | .error e => .error e

private def parseInstitutionTier (s : String) : Except String InstitutionTier :=
  if s == "licensed_bank" then .ok .licensedBank
  else if s == "restricted_licence_bank" then .ok .restrictedLicenceBank
  else if s == "deposit_taking_company" then .ok .depositTakingCompany
  else .error s!"Unsupported institution_tier: {s}"

/--
  `hk-rules cap155-two-tier-banking <assessment_date> <institution_tier>
  <is_authorization_suspended> <paid_up_capital_cents> <is_existing_pre_2027_dtc>
  <is_converted_rlb> <has_given_transition_notice> <transition_notice_date|null>
  <transition_effective_date|null> <deposit_amount_cents> <deposit_maturity_months>
  <is_legacy_pre_transition_deposit> <is_renewal_or_rollover>
  <deposit_maturity_date|null> <is_designated_suspense_account>`.
-/
def evalTwoTierReformCli (args : List String) : Except String String := do
  match args with
  | [dateStr, tierStr, suspStr, paidStr, existDtcStr, convRlbStr, hasNoticeStr, noticeDateStr,
     effDateStr, depAmtStr, depMatStr, legDepStr, renStr, matDateStr, suspAccStr] =>
    let inp : TwoTierReformInput := {
      assessmentDate := ← parseIsoStrict "assessment_date" dateStr
      institutionTier := ← parseInstitutionTier tierStr
      isAuthorizationSuspended := ← parseBoolStrict "is_authorization_suspended" suspStr
      paidUpCapitalCents := ← parseNatStrict "paid_up_capital_cents" paidStr
      isExistingPre2027Dtc := ← parseBoolStrict "is_existing_pre_2027_dtc" existDtcStr
      isConvertedRlb := ← parseBoolStrict "is_converted_rlb" convRlbStr
      hasGivenTransitionNotice := ← parseBoolStrict "has_given_transition_notice" hasNoticeStr
      transitionNoticeDate := ← parseOptIsoStrict "transition_notice_date" noticeDateStr
      transitionEffectiveDate := ← parseOptIsoStrict "transition_effective_date" effDateStr
      depositAmountCents := ← parseNatStrict "deposit_amount_cents" depAmtStr
      depositMaturityMonths := ← parseNatStrict "deposit_maturity_months" depMatStr
      isLegacyPreTransitionDeposit := ← parseBoolStrict "is_legacy_pre_transition_deposit" legDepStr
      isRenewalOrRollover := ← parseBoolStrict "is_renewal_or_rollover" renStr
      depositMaturityDate := ← parseOptIsoStrict "deposit_maturity_date" matDateStr
      isDesignatedSuspenseAccount := ← parseBoolStrict "is_designated_suspense_account" suspAccStr
    }
    let r ← evalTwoTierReform inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "hkma.cap155.two_tier_banking_reform"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("assessment_date", jStr r.assessmentDate.toISO),
      ("institution_tier", jStr r.institutionTier.toSlug),
      ("passed_date", jStr passedDate.toISO),
      ("gazetted_date", jStr gazettedDate.toISO),
      ("reform_commencement_date", jStr reformCommencementDate.toISO),
      ("dtc_sunset_date", jStr dtcSunsetDate.toISO),
      ("banking_regime", jStr r.bankingRegime),
      ("active_tier_count", jNat r.activeTierCount),
      ("reform_commenced", jBool r.reformCommenced),
      ("in_transition_window", jBool r.inTransitionWindow),
      ("dtc_tier_abolished", jBool r.dtcTierAbolished),
      ("days_until_dtc_sunset", jNat r.daysUntilDtcSunset),
      ("tier_exists_in_regime", jBool r.tierExistsInRegime),
      ("s21j_auto_revocation_triggered", jBool r.s21jAutoRevocationTriggered),
      ("authorization_active", jBool r.authorizationActive),
      ("required_capital_floor_cents", jNat r.requiredCapitalFloorCents),
      ("capital_compliant", jBool r.capitalCompliant),
      ("capital_shortfall_cents", jNat r.capitalShortfallCents),
      ("rlb_conversion_capital_required_cents", jNat r.rlbConversionCapitalRequiredCents),
      ("rlb_conversion_capital_met", jBool r.rlbConversionCapitalMet),
      ("rlb_conversion_capital_shortfall_cents", jNat r.rlbConversionCapitalShortfallCents),
      ("transition_notice_timely", jBool r.transitionNoticeTimely),
      ("dtc_conversion_eligible", jBool r.dtcConversionEligible),
      ("dtc_conversion_status", jStr r.dtcConversionStatus),
      ("deposit_handling_regime", jStr r.depositHandlingRegime),
      ("legacy_grandfathering_applied", jBool r.legacyGrandfatheringApplied),
      ("effective_min_deposit_cents", jNat r.effectiveMinDepositCents),
      ("effective_min_maturity_months", jNat r.effectiveMinMaturityMonths),
      ("deposit_size_compliant", jBool r.depositSizeCompliant),
      ("deposit_maturity_compliant", jBool r.depositMaturityCompliant),
      ("deposit_amount_shortfall_cents", jNat r.depositAmountShortfallCents),
      ("deposit_maturity_shortfall_months", jNat r.depositMaturityShortfallMonths),
      ("deposit_gate_compliant", jBool r.depositGateCompliant),
      ("legacy_repayment_or_suspense_required", jBool r.legacyRepaymentOrSuspenseRequired),
      ("overall_compliant", jBool r.overallCompliant),
      ("lean_theorems", jArr (twoTierReformLeanTheorems.map jStr))
    ]
  | _ => .error "expected 15 arguments"

private def runTwoTierReformCli (args : List String) : IO UInt32 := do
  if args.length != 15 then
    IO.eprintln "Usage: hk-rules cap155-two-tier-banking <assessment_date> <institution_tier> <is_authorization_suspended> <paid_up_capital_cents> <is_existing_pre_2027_dtc> <is_converted_rlb> <has_given_transition_notice> <transition_notice_date|null> <transition_effective_date|null> <deposit_amount_cents> <deposit_maturity_months> <is_legacy_pre_transition_deposit> <is_renewal_or_rollover> <deposit_maturity_date|null> <is_designated_suspense_account>"
    return 1
  match evalTwoTierReformCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap155-two-tier-banking", runTwoTierReformCli)
]

end HKRules.Rules.Banking.TwoTierReform
