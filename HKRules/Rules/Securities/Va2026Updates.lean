/-
  HKRules.Rules.Securities.Va2026Updates
  Clean-room formalization of 2026 HKMA/SFC non-statutory VA circular gates,
  mirroring `hk_cap656_cap615_va_2026_eval` in
  `hk_rules_mcp/rules/cap656_cap615_va_2026_updates.py`:
  - HKMA/SFC Joint Circular 26EC26 (2026-05-27) following first HKMA Cap. 656
    licences (2026-04-10): Relevant Stablecoins retail exemptions
  - SFC Circular on unauthorised VA withdrawals (2026-12-21): control gates &
    orderly wind-down trigger
  - SFC Client Data Breach (2026-12-15) & Cybersecurity Incident Reporting
    (2026-12-21): phased 12h / 24h / 30d SLAs, never exempt
  - SFC VA Licensing Examination Circular (2026-12-23): 2-RO mandate, 6-month
    transition through 2027-06-23, and new-applicant scale-up gate
  - Watch metadata only for uncommenced Virtual Asset Services Legislation
    (Amendment) Bill 2026 (gazetted 2026-11-20, First Reading 2026-12-02)
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Securities.Va2026Updates

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters & Cutoffs -/

def ruleId : String := "hkma_sfc.cap656_cap615.va_2026_updates"
def coveredUntilDate : YMD := { year := 2027, month := 12, day := 31 }

def firstHkmaFrsLicenceDate : YMD := { year := 2026, month := 4, day := 10 }
def jointCircularEffectiveDate : YMD := { year := 2026, month := 5, day := 27 }
def dataBreachCircularDate : YMD := { year := 2026, month := 12, day := 15 }
def cyberWithdrawalCircularDate : YMD := { year := 2026, month := 12, day := 21 }
def vaExamCircularDate : YMD := { year := 2026, month := 12, day := 23 }
def vaExamTransitionEndDate : YMD := { year := 2027, month := 6, day := 23 }

def stdMinTrackRecordMonths : Nat := 12
def stdMinIndices : Nat := 2
def stdMinIndependentProviders : Nat := 2

def cyberInitialNoticeMaxHours : Nat := 12
def cyberWrittenReportMaxHours : Nat := 24
def cyberFinalReportMaxDays : Nat := 30

def vaExamRequiredRoCount : Nat := 2
def vaExamNewApplicantInitialRoCount : Nat := 1
def vaExamTransitionMonths : Nat := 6

def maxMonths : Nat := 1200
def maxCount : Nat := 1000
def maxIndexCount : Nat := 100
def maxHours : Nat := 8760
def maxDays : Nat := 3650

def vaBillStatus : String := "bill_first_reading_uncommenced"
def vaBillGazetteDate : String := "2026-11-20"
def vaBillFirstReadingDate : String := "2026-12-02"
def vaBillCategories : String :=
  "Type A Dealing, Type B Advising, Type C Exchanges, Type D Management, Type E Custody"

def va2026LeanTheorems : List String := [
  "HKRules.Rules.Securities.Va2026Updates.relevant_stablecoin_exemption_cutoff_and_criteria",
  "HKRules.Rules.Securities.Va2026Updates.relevant_stablecoin_pi_only_vatp_and_ri_gates",
  "HKRules.Rules.Securities.Va2026Updates.withdrawal_controls_wind_down_gate",
  "HKRules.Rules.Securities.Va2026Updates.withdrawal_third_party_verification_required",
  "HKRules.Rules.Securities.Va2026Updates.cyber_reporting_never_exempt_and_phased_sla",
  "HKRules.Rules.Securities.Va2026Updates.data_breach_and_withdrawal_containment_gates",
  "HKRules.Rules.Securities.Va2026Updates.va_exam_two_ro_transition_and_new_applicant_gates",
  "HKRules.Rules.Securities.Va2026Updates.va_exam_monotonic_in_ro_count"
]

/-! ## Local JSON Helpers -/

private def jNull : String := "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => jNull

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => jNull

private def jOptStr : Option String → String
  | some s => jStr s
  | none => jNull

/-! ## Types -/

inductive InvestorClass where
  | retail
  | professionalInvestor
  deriving Repr, DecidableEq

inductive IncidentKind where
  | cybersecurityIncident
  | clientDataBreach
  | unauthorisedVaWithdrawal
  deriving Repr, DecidableEq

def IncidentKind.toSlug : IncidentKind → String
  | .cybersecurityIncident => "cybersecurity_incident"
  | .clientDataBreach => "client_data_breach"
  | .unauthorisedVaWithdrawal => "unauthorised_va_withdrawal"

inductive FirmStatus where
  | existingApproved
  | newOrPendingApplicant
  deriving Repr, DecidableEq

def FirmStatus.toSlug : FirmStatus → String
  | .existingApproved => "existing_approved"
  | .newOrPendingApplicant => "new_or_pending_applicant"

inductive VaActivityRole where
  | responsibleOfficer
  | licensedRepresentative
  deriving Repr, DecidableEq

def VaActivityRole.toSlug : VaActivityRole → String
  | .responsibleOfficer => "responsible_officer"
  | .licensedRepresentative => "licensed_representative"

inductive ExamPathway where
  | none
  | hksiCvapCore
  | hksiVaFoundational
  deriving Repr, DecidableEq

/-! ## Input & Output Structures -/

structure StablecoinExemptionInput where
  assessmentDate : YMD
  isCap656SpecifiedStablecoin : Bool
  isHkmaLicensedIssuer : Bool
  investorClass : InvestorClass
  trackRecordMonths : Nat
  acceptableIndexCount : Nat
  independentIndexProviderCount : Nat
  servicesLimitedToRelevantStablecoins : Bool
  vatpPiOnlyCondition : Bool
  tokenClearedRetailReview : Bool
  isRiOrAiIntermediary : Bool
  priorHkmaConsultationCompleted : Bool
  deriving Repr, DecidableEq

structure StablecoinExemptionResult where
  assessmentDate : YMD
  regimeStage : String
  inForce : Bool
  isRelevantStablecoin : Bool
  exemptionActive : Bool
  trackRecordExempt : Bool
  twoIndicesExempt : Bool
  notAutomaticallyComplex : Bool
  knowledgeAssessmentWaivable : Bool
  piOnlyVatpPartnershipPermitted : Bool
  retailLiquidityIndexMet : Bool
  retailAccessPermitted : Bool
  exemptionReason : String
  overallCompliant : Bool
  deriving Repr, DecidableEq

structure WithdrawalControlsInput where
  assessmentDate : YMD
  endToEndProcessSafeguarded : Bool
  leastPrivilegeCredentialsEnforced : Bool
  walletWhitelistControlsEnforced : Bool
  automatedTransferLimitsEnforced : Bool
  independentTxVerificationEnforced : Bool
  realtimeMonitoringAndFreeze : Bool
  usesThirdPartyInfra : Bool
  thirdPartyControlsVerified : Bool
  deriving Repr, DecidableEq

structure WithdrawalControlsResult where
  assessmentDate : YMD
  regimeStage : String
  inForce : Bool
  allWithdrawalControlsMet : Bool
  failedControlCount : Nat
  orderlyWindDownRequired : Bool
  withdrawalServicePermitted : Bool
  overallCompliant : Bool
  deriving Repr, DecidableEq

structure CyberReportingInput where
  assessmentDate : YMD
  incidentKind : IncidentKind
  incidentIdentifiedDate : YMD
  initialNoticeSubmitted : Bool
  initialNoticeHours : Nat
  wingsWrittenReportSubmitted : Bool
  wingsWrittenReportHours : Nat
  finalReportSubmitted : Bool
  finalReportDays : Nat
  bcpActivated : Bool
  noServiceDisruption : Bool
  affectedClientsNotifiedAsap : Bool
  compromisedChannelSuspended : Bool
  deriving Repr, DecidableEq

structure CyberReportingResult where
  assessmentDate : YMD
  regimeStage : String
  inForce : Bool
  incidentKind : IncidentKind
  incidentIdentifiedDate : YMD
  reportingExempt : Bool
  initialNoticeTimely : Bool
  writtenReportTimely : Bool
  finalReportTimely : Bool
  clientNoticeCompliant : Bool
  channelContainmentCompliant : Bool
  reportingCompliant : Bool
  overallCompliant : Bool
  deriving Repr, DecidableEq

structure VaExamInput where
  assessmentDate : YMD
  firmStatus : FirmStatus
  vaActivityRole : VaActivityRole
  examPassedRoCount : Nat
  individualExamPassed : Bool
  examPathway : ExamPathway
  monthsSinceApproval : Nat
  deriving Repr, DecidableEq

structure VaExamResult where
  assessmentDate : YMD
  regimeStage : String
  inForce : Bool
  firmStatus : FirmStatus
  vaActivityRole : VaActivityRole
  requiredRoCount : Nat
  targetFullRoCount : Nat
  inTransitionWindow : Bool
  transitionDeadlineDate : Option String
  twoRoRequirementMet : Bool
  firmRoCompliantNow : Bool
  individualExamCompliant : Bool
  expeditedRouteEligible : Bool
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Mode 1: Relevant Stablecoins Retail Exemption (2026-05-27) -/

def StablecoinExemptionInput.firstError (inp : StablecoinExemptionInput) : Option String :=
  if inp.trackRecordMonths > maxMonths then
    some s!"track_record_months exceeds max {maxMonths}"
  else if inp.acceptableIndexCount > maxIndexCount then
    some s!"acceptable_index_count exceeds max {maxIndexCount}"
  else if inp.independentIndexProviderCount > maxIndexCount then
    some s!"independent_index_provider_count exceeds max {maxIndexCount}"
  else
    none

def StablecoinExemptionInput.receipt (inp : StablecoinExemptionInput) : StablecoinExemptionResult :=
  let key := inp.assessmentDate.toKey
  let firstLic := decide (firstHkmaFrsLicenceDate.toKey ≤ key)
  let inForce := decide (jointCircularEffectiveDate.toKey ≤ key)
  let regimeStage :=
    if !firstLic then "pre_first_hkma_licence"
    else if !inForce then "post_first_licence_pre_joint_circular"
    else "relevant_stablecoin_exemption_in_force"
  let isRelevant := inp.isCap656SpecifiedStablecoin && inp.isHkmaLicensedIssuer && firstLic
  let exemptionActive := isRelevant && inForce
  let stdMet :=
    decide (stdMinTrackRecordMonths ≤ inp.trackRecordMonths) &&
    decide (stdMinIndices ≤ inp.acceptableIndexCount) &&
    decide (stdMinIndependentProviders ≤ inp.independentIndexProviderCount)
  let knowledgeWaivable := exemptionActive && inp.servicesLimitedToRelevantStablecoins
  let piVatpOk := exemptionActive && (!inp.vatpPiOnlyCondition || inp.tokenClearedRetailReview)
  let (liqMet, accessOk, reason) :=
    match inp.investorClass with
    | .professionalInvestor => (true, true, "professional_investor_exempt")
    | .retail =>
      if exemptionActive then
        if inp.vatpPiOnlyCondition && !inp.tokenClearedRetailReview then
          (true, false, "relevant_stablecoin_pi_vatp_needs_retail_review")
        else if inp.isRiOrAiIntermediary && !inp.priorHkmaConsultationCompleted then
          (true, false, "relevant_stablecoin_needs_hkma_consultation")
        else
          (true, true, "relevant_stablecoin_exempt")
      else
        if inp.vatpPiOnlyCondition then
          (stdMet, false, "pi_only_vatp_blocks_retail")
        else if !inForce then
          (stdMet, stdMet, "pre_joint_circular_standard_criteria")
        else
          (stdMet, stdMet, "non_relevant_stablecoin_standard_criteria")
  {
    assessmentDate := inp.assessmentDate
    regimeStage := regimeStage
    inForce := inForce
    isRelevantStablecoin := isRelevant
    exemptionActive := exemptionActive
    trackRecordExempt := exemptionActive
    twoIndicesExempt := exemptionActive
    notAutomaticallyComplex := exemptionActive
    knowledgeAssessmentWaivable := knowledgeWaivable
    piOnlyVatpPartnershipPermitted := piVatpOk
    retailLiquidityIndexMet := liqMet
    retailAccessPermitted := accessOk
    exemptionReason := reason
    overallCompliant := accessOk
  }

def evalStablecoinExemption (inp : StablecoinExemptionInput) : Except String StablecoinExemptionResult :=
  match inp.firstError with
  | some err => .error err
  | none => .ok inp.receipt

/-! ## Mode 2: Unauthorised VA Withdrawal Controls (2026-12-21) -/

private def countFailedCore (inp : WithdrawalControlsInput) : Nat :=
  (if inp.endToEndProcessSafeguarded then 0 else 1) +
  (if inp.leastPrivilegeCredentialsEnforced then 0 else 1) +
  (if inp.walletWhitelistControlsEnforced then 0 else 1) +
  (if inp.automatedTransferLimitsEnforced then 0 else 1) +
  (if inp.independentTxVerificationEnforced then 0 else 1) +
  (if inp.realtimeMonitoringAndFreeze then 0 else 1)

def WithdrawalControlsInput.firstError (inp : WithdrawalControlsInput) : Option String :=
  if !inp.usesThirdPartyInfra && inp.thirdPartyControlsVerified then
    some "third_party_controls_verified must be false when uses_third_party_infra is false"
  else
    none

def WithdrawalControlsInput.receipt (inp : WithdrawalControlsInput) : WithdrawalControlsResult :=
  let inForce := decide (cyberWithdrawalCircularDate.toKey ≤ inp.assessmentDate.toKey)
  let regimeStage := if inForce then "withdrawal_circular_in_force" else "pre_withdrawal_circular"
  let tpFail := if inp.usesThirdPartyInfra && !inp.thirdPartyControlsVerified then 1 else 0
  let failed := countFailedCore inp + tpFail
  let allMet := decide (failed = 0)
  let windDown := inForce && !allMet
  let permitted := !windDown
  {
    assessmentDate := inp.assessmentDate
    regimeStage := regimeStage
    inForce := inForce
    allWithdrawalControlsMet := allMet
    failedControlCount := failed
    orderlyWindDownRequired := windDown
    withdrawalServicePermitted := permitted
    overallCompliant := permitted
  }

def evalWithdrawalControls (inp : WithdrawalControlsInput) : Except String WithdrawalControlsResult :=
  match inp.firstError with
  | some err => .error err
  | none => .ok inp.receipt

/-! ## Mode 3: Client Data Breach & Cybersecurity Incident Reporting (2026-12-15 / 2026-12-21) -/

private def ymdToDayNum (d : YMD) : Nat :=
  let yDays := (List.range (d.year - 1900)).foldl (fun acc i => acc + if isLeapYear (1900 + i) then 366 else 365) 0
  let mDays := (List.range (d.month - 1)).foldl (fun acc i => acc + daysInMonth d.year (1 + i)) 0
  yDays + mDays + (d.day - 1)

def CyberReportingInput.firstError (inp : CyberReportingInput) : Option String :=
  let spanDays := ymdToDayNum inp.assessmentDate - ymdToDayNum inp.incidentIdentifiedDate
  let maxSpanHours := (spanDays + 1) * 24
  if inp.incidentIdentifiedDate.toKey > inp.assessmentDate.toKey then
    some "incident_identified_date cannot be after assessment_date"
  else if inp.initialNoticeHours > maxHours then
    some s!"initial_notice_hours exceeds max {maxHours}"
  else if inp.wingsWrittenReportHours > maxHours then
    some s!"wings_written_report_hours exceeds max {maxHours}"
  else if inp.finalReportDays > maxDays then
    some s!"final_report_days exceeds max {maxDays}"
  else if !inp.initialNoticeSubmitted && inp.initialNoticeHours != 0 then
    some "initial_notice_hours must be 0 when initial_notice_submitted is false"
  else if !inp.wingsWrittenReportSubmitted && inp.wingsWrittenReportHours != 0 then
    some "wings_written_report_hours must be 0 when wings_written_report_submitted is false"
  else if !inp.finalReportSubmitted && inp.finalReportDays != 0 then
    some "final_report_days must be 0 when final_report_submitted is false"
  else if inp.initialNoticeSubmitted && inp.wingsWrittenReportSubmitted &&
      inp.wingsWrittenReportHours < inp.initialNoticeHours then
    some "wings_written_report_hours cannot be less than initial_notice_hours"
  else if inp.finalReportSubmitted && inp.wingsWrittenReportSubmitted &&
      inp.finalReportDays * 24 < inp.wingsWrittenReportHours then
    some "final_report_days * 24 cannot be less than wings_written_report_hours"
  else if inp.initialNoticeSubmitted && inp.initialNoticeHours > maxSpanHours then
    some "initial_notice_hours exceeds calendar span from incident_identified_date to assessment_date"
  else if inp.wingsWrittenReportSubmitted && inp.wingsWrittenReportHours > maxSpanHours then
    some "wings_written_report_hours exceeds calendar span from incident_identified_date to assessment_date"
  else if inp.finalReportSubmitted && inp.finalReportDays > spanDays + 1 then
    some "final_report_days exceeds calendar span from incident_identified_date to assessment_date"
  else
    none

def CyberReportingInput.receipt (inp : CyberReportingInput) : CyberReportingResult :=
  let key := inp.assessmentDate.toKey
  let isBreachPeriod := decide (dataBreachCircularDate.toKey ≤ key)
  let isCyberPeriod := decide (cyberWithdrawalCircularDate.toKey ≤ key)
  let (stage, inForce, initOk, writtenOk, finalOk, clientOk, chanOk) :=
    if !isBreachPeriod then
      ("pre_dec2026_circulars", false, true, true, true, true, true)
    else if !isCyberPeriod then
      let active := decide (inp.incidentKind = .clientDataBreach)
      (
        "data_breach_circular_in_force",
        active,
        if active then inp.initialNoticeSubmitted else true,
        true,
        true,
        if active then inp.affectedClientsNotifiedAsap else true,
        true
      )
    else
      let iOk := inp.initialNoticeSubmitted && decide (inp.initialNoticeHours ≤ cyberInitialNoticeMaxHours)
      let wOk := inp.wingsWrittenReportSubmitted && decide (inp.wingsWrittenReportHours ≤ cyberWrittenReportMaxHours)
      let fOk := inp.finalReportSubmitted && decide (inp.finalReportDays ≤ cyberFinalReportMaxDays)
      let cOk := if inp.incidentKind == .clientDataBreach then inp.affectedClientsNotifiedAsap else true
      let sOk := if inp.incidentKind == .unauthorisedVaWithdrawal then inp.compromisedChannelSuspended else true
      ("dec2026_cyber_reporting_in_force", true, iOk, wOk, fOk, cOk, sOk)
  let compliant := initOk && writtenOk && finalOk && clientOk && chanOk
  {
    assessmentDate := inp.assessmentDate
    regimeStage := stage
    inForce := inForce
    incidentKind := inp.incidentKind
    incidentIdentifiedDate := inp.incidentIdentifiedDate
    reportingExempt := false
    initialNoticeTimely := initOk
    writtenReportTimely := writtenOk
    finalReportTimely := finalOk
    clientNoticeCompliant := clientOk
    channelContainmentCompliant := chanOk
    reportingCompliant := compliant
    overallCompliant := compliant
  }

def evalCyberReporting (inp : CyberReportingInput) : Except String CyberReportingResult :=
  match inp.firstError with
  | some err => .error err
  | none => .ok inp.receipt

/-! ## Mode 4: VA Licensing Examination Routing (2026-12-23) -/

def VaExamInput.firstError (inp : VaExamInput) : Option String :=
  if inp.examPassedRoCount > maxCount then
    some s!"exam_passed_ro_count exceeds max {maxCount}"
  else if inp.monthsSinceApproval > maxMonths then
    some s!"months_since_approval exceeds max {maxMonths}"
  else if inp.individualExamPassed && inp.examPathway == .none then
    some "exam_pathway must be hksi_cvap_core or hksi_va_foundational when individual_exam_passed is true"
  else if !inp.individualExamPassed && inp.examPathway != .none then
    some "exam_pathway must be 'none' when individual_exam_passed is false"
  else if inp.firmStatus == .existingApproved && inp.monthsSinceApproval != 0 then
    some "months_since_approval must be 0 for existing_approved firms"
  else
    none

def VaExamInput.receipt (inp : VaExamInput) : VaExamResult :=
  let key := inp.assessmentDate.toKey
  let inForce := decide (vaExamCircularDate.toKey ≤ key)
  let twoRoMet := decide (vaExamRequiredRoCount ≤ inp.examPassedRoCount)
  let (stage, reqRo, inTrans, firmOk, indivOk, expOk) :=
    if !inForce then
      ("pre_exam_circular", 0, false, true, true, false)
    else
      match inp.firmStatus with
      | .existingApproved =>
        if decide (key ≤ vaExamTransitionEndDate.toKey) then
          ("in_six_month_transition", vaExamRequiredRoCount, true, true, true,
            twoRoMet && inp.individualExamPassed)
        else
          ("post_transition_deadline", vaExamRequiredRoCount, false, twoRoMet,
            inp.individualExamPassed, twoRoMet && inp.individualExamPassed)
      | .newOrPendingApplicant =>
        if decide (inp.monthsSinceApproval ≤ vaExamTransitionMonths) then
          ("new_applicant_scaleup_window", vaExamNewApplicantInitialRoCount, true,
            decide (vaExamNewApplicantInitialRoCount ≤ inp.examPassedRoCount),
            inp.individualExamPassed, twoRoMet && inp.individualExamPassed)
        else
          ("new_applicant_post_scaleup", vaExamRequiredRoCount, false, twoRoMet,
            inp.individualExamPassed, twoRoMet && inp.individualExamPassed)
  let deadlineOpt :=
    if inForce && inp.firmStatus == .existingApproved then some vaExamTransitionEndDate.toISO else none
  {
    assessmentDate := inp.assessmentDate
    regimeStage := stage
    inForce := inForce
    firmStatus := inp.firmStatus
    vaActivityRole := inp.vaActivityRole
    requiredRoCount := reqRo
    targetFullRoCount := if inForce then vaExamRequiredRoCount else 0
    inTransitionWindow := inTrans
    transitionDeadlineDate := deadlineOpt
    twoRoRequirementMet := twoRoMet
    firmRoCompliantNow := firmOk
    individualExamCompliant := indivOk
    expeditedRouteEligible := expOk
    overallCompliant := firmOk && indivOk
  }

def evalVaExam (inp : VaExamInput) : Except String VaExamResult :=
  match inp.firstError with
  | some err => .error err
  | none => .ok inp.receipt

/-! ## Helper Lemmas -/

private theorem stablecoin_ok_iff (inp : StablecoinExemptionInput) (r : StablecoinExemptionResult)
    (h : evalStablecoinExemption inp = .ok r) : r = inp.receipt := by
  unfold evalStablecoinExemption at h
  cases hErr : inp.firstError with
  | some _ => simp [hErr] at h
  | none =>
    simp [hErr] at h
    exact h.symm

private theorem withdrawal_ok_iff (inp : WithdrawalControlsInput) (r : WithdrawalControlsResult)
    (h : evalWithdrawalControls inp = .ok r) : r = inp.receipt := by
  unfold evalWithdrawalControls at h
  cases hErr : inp.firstError with
  | some _ => simp [hErr] at h
  | none =>
    simp [hErr] at h
    exact h.symm

private theorem cyber_ok_iff (inp : CyberReportingInput) (r : CyberReportingResult)
    (h : evalCyberReporting inp = .ok r) : r = inp.receipt := by
  unfold evalCyberReporting at h
  cases hErr : inp.firstError with
  | some _ => simp [hErr] at h
  | none =>
    simp [hErr] at h
    exact h.symm

private theorem exam_ok_iff (inp : VaExamInput) (r : VaExamResult)
    (h : evalVaExam inp = .ok r) : r = inp.receipt := by
  unfold evalVaExam at h
  cases hErr : inp.firstError with
  | some _ => simp [hErr] at h
  | none =>
    simp [hErr] at h
    exact h.symm

/-! ## Exported General-Property Theorems -/

/-- Joint Circular 26EC26 effective-date routing (`2026-05-27` after `2026-04-10` HKMA licences)
    and waiver of the 12-month track record and 2-index rules for Relevant Stablecoins. -/
theorem relevant_stablecoin_exemption_cutoff_and_criteria
    (inp : StablecoinExemptionInput) (r : StablecoinExemptionResult)
    (h : evalStablecoinExemption inp = .ok r) :
    (r.exemptionActive = true →
      jointCircularEffectiveDate.toKey ≤ inp.assessmentDate.toKey ∧
      inp.isCap656SpecifiedStablecoin = true ∧
      inp.isHkmaLicensedIssuer = true ∧
      r.trackRecordExempt = true ∧
      r.twoIndicesExempt = true ∧
      r.notAutomaticallyComplex = true ∧
      r.retailLiquidityIndexMet = true) ∧
    (inp.assessmentDate.toKey < jointCircularEffectiveDate.toKey →
      r.inForce = false ∧ r.exemptionActive = false) := by
  have hr := stablecoin_ok_iff inp r h
  subst hr
  unfold StablecoinExemptionInput.receipt
  constructor
  · intro hEx
    simp only [Bool.and_eq_true, decide_eq_true_eq] at hEx
    obtain ⟨⟨⟨hSpec, hLic⟩, hFirst⟩, hJoint⟩ := hEx
    cases hInv : inp.investorClass
    · simp [hSpec, hLic, hFirst, hJoint]
      by_cases h1 : inp.vatpPiOnlyCondition = true ∧ inp.tokenClearedRetailReview = false
      · simp [h1]
      · by_cases h2 : inp.isRiOrAiIntermediary = true ∧ inp.priorHkmaConsultationCompleted = false
        · simp [h1, h2]
        · simp [h1, h2]
    · simp [hSpec, hLic, hFirst, hJoint]
  · intro hLt
    have hNotJoint : ¬(jointCircularEffectiveDate.toKey ≤ inp.assessmentDate.toKey) := by omega
    simp [hNotJoint]

/-- Under Joint Circular 26EC26, PI-only VATP partnerships require retail token review and
    RI/AI intermediaries require prior HKMA consultation for retail Relevant Stablecoin access. -/
theorem relevant_stablecoin_pi_only_vatp_and_ri_gates
    (inp : StablecoinExemptionInput) (r : StablecoinExemptionResult)
    (h : evalStablecoinExemption inp = .ok r) :
    (r.exemptionActive = true → inp.investorClass = .retail →
      (r.retailAccessPermitted = true ↔
        (!inp.vatpPiOnlyCondition || inp.tokenClearedRetailReview) = true ∧
        (!inp.isRiOrAiIntermediary || inp.priorHkmaConsultationCompleted) = true)) := by
  have hr := stablecoin_ok_iff inp r h
  subst hr
  unfold StablecoinExemptionInput.receipt
  intro hEx hInv
  simp only [Bool.and_eq_true, decide_eq_true_eq] at hEx
  obtain ⟨⟨⟨hSpec, hLic⟩, hFirst⟩, hJoint⟩ := hEx
  cases hPi : inp.vatpPiOnlyCondition <;>
    cases hRev : inp.tokenClearedRetailReview <;>
    cases hRi : inp.isRiOrAiIntermediary <;>
    cases hCon : inp.priorHkmaConsultationCompleted <;>
    simp [hSpec, hLic, hFirst, hJoint, hInv]

/-- SFC Dec 21, 2026 withdrawal circular: orderly wind-down is required iff in force
    and at least one required control fails (`failedControlCount > 0`). -/
theorem withdrawal_controls_wind_down_gate
    (inp : WithdrawalControlsInput) (r : WithdrawalControlsResult)
    (h : evalWithdrawalControls inp = .ok r) :
    (r.allWithdrawalControlsMet = true ↔ r.failedControlCount = 0) ∧
    (r.orderlyWindDownRequired = true ↔
      cyberWithdrawalCircularDate.toKey ≤ inp.assessmentDate.toKey ∧ 0 < r.failedControlCount) ∧
    r.withdrawalServicePermitted = !r.orderlyWindDownRequired := by
  have hr := withdrawal_ok_iff inp r h
  rw [hr]
  refine ⟨?_, ?_, ?_⟩
  · simp only [WithdrawalControlsInput.receipt, decide_eq_true_eq]
  · simp only [WithdrawalControlsInput.receipt, Bool.and_eq_true, Bool.not_eq_true',
      decide_eq_true_eq, decide_eq_false_iff_not]
    exact ⟨fun ⟨hIn, hNe⟩ => ⟨hIn, Nat.pos_of_ne_zero hNe⟩,
           fun ⟨hIn, hPos⟩ => ⟨hIn, Nat.ne_of_gt hPos⟩⟩
  · simp only [WithdrawalControlsInput.receipt]

/-- Third-party infrastructure requires independent verification of third-party controls
    under the Dec 21, 2026 withdrawal circular. -/
theorem withdrawal_third_party_verification_required
    (inp : WithdrawalControlsInput) (r : WithdrawalControlsResult)
    (h : evalWithdrawalControls inp = .ok r) :
    inp.usesThirdPartyInfra = true →
    inp.thirdPartyControlsVerified = false →
    1 ≤ r.failedControlCount ∧ r.allWithdrawalControlsMet = false := by
  have hr := withdrawal_ok_iff inp r h
  subst hr
  unfold WithdrawalControlsInput.receipt
  intro hUse hUnver
  simp only [hUse, hUnver, Bool.not_false, Bool.and_self, ↓reduceIte, decide_eq_false_iff_not]
  omega

/-- Dec 21, 2026 cybersecurity incident reporting is never exempt (regardless of BCP or
    absence of service disruption) and enforces 12h / 24h / 30d phased SLAs. -/
theorem cyber_reporting_never_exempt_and_phased_sla
    (inp : CyberReportingInput) (r : CyberReportingResult)
    (h : evalCyberReporting inp = .ok r) :
    r.reportingExempt = false ∧
    (cyberWithdrawalCircularDate.toKey ≤ inp.assessmentDate.toKey →
      (r.initialNoticeTimely = true ↔
        inp.initialNoticeSubmitted = true ∧ inp.initialNoticeHours ≤ cyberInitialNoticeMaxHours) ∧
      (r.writtenReportTimely = true ↔
        inp.wingsWrittenReportSubmitted = true ∧ inp.wingsWrittenReportHours ≤ cyberWrittenReportMaxHours) ∧
      (r.finalReportTimely = true ↔
        inp.finalReportSubmitted = true ∧ inp.finalReportDays ≤ cyberFinalReportMaxDays)) := by
  have hr := cyber_ok_iff inp r h
  subst hr
  unfold CyberReportingInput.receipt
  have hOrder : dataBreachCircularDate.toKey ≤ cyberWithdrawalCircularDate.toKey := by decide
  refine ⟨rfl, ?_⟩
  intro hCyber
  have hBreach : dataBreachCircularDate.toKey ≤ inp.assessmentDate.toKey := by omega
  simp [hBreach, hCyber, Bool.and_eq_true, decide_eq_true_eq]

/-- Client data breach incidents require prompt client notification once Dec 15, 2026 is in force,
    and unauthorised VA withdrawal incidents require compromised channel suspension from Dec 21, 2026. -/
theorem data_breach_and_withdrawal_containment_gates
    (inp : CyberReportingInput) (r : CyberReportingResult)
    (h : evalCyberReporting inp = .ok r) :
    (dataBreachCircularDate.toKey ≤ inp.assessmentDate.toKey →
      inp.incidentKind = .clientDataBreach →
      r.clientNoticeCompliant = inp.affectedClientsNotifiedAsap) ∧
    (cyberWithdrawalCircularDate.toKey ≤ inp.assessmentDate.toKey →
      inp.incidentKind = .unauthorisedVaWithdrawal →
      r.channelContainmentCompliant = inp.compromisedChannelSuspended) := by
  have hr := cyber_ok_iff inp r h
  subst hr
  unfold CyberReportingInput.receipt
  have hOrder : dataBreachCircularDate.toKey ≤ cyberWithdrawalCircularDate.toKey := by decide
  constructor
  · intro hBreach hKind
    by_cases hCyber : cyberWithdrawalCircularDate.toKey ≤ inp.assessmentDate.toKey
    · simp [hBreach, hCyber, hKind]
    · simp [hBreach, hCyber, hKind]
  · intro hCyber hKind
    have hBreach : dataBreachCircularDate.toKey ≤ inp.assessmentDate.toKey := by omega
    simp [hBreach, hCyber, hKind]

/-- SFC Dec 23, 2026 VA examination circular: existing approved firms have a 6-month
    transition through 2027-06-23 before the 2-RO mandate binds, while new applicants
    need at least 1 RO during the 6-month scale-up window and 2 ROs thereafter. -/
theorem va_exam_two_ro_transition_and_new_applicant_gates
    (inp : VaExamInput) (r : VaExamResult)
    (h : evalVaExam inp = .ok r) :
    (vaExamCircularDate.toKey ≤ inp.assessmentDate.toKey →
      inp.firmStatus = .existingApproved →
      vaExamTransitionEndDate.toKey < inp.assessmentDate.toKey →
      r.requiredRoCount = vaExamRequiredRoCount ∧
      (r.firmRoCompliantNow = true ↔ vaExamRequiredRoCount ≤ inp.examPassedRoCount) ∧
      r.individualExamCompliant = inp.individualExamPassed) ∧
    (vaExamCircularDate.toKey ≤ inp.assessmentDate.toKey →
      inp.firmStatus = .newOrPendingApplicant →
      (inp.monthsSinceApproval ≤ vaExamTransitionMonths →
        r.requiredRoCount = vaExamNewApplicantInitialRoCount ∧
        (r.firmRoCompliantNow = true ↔ vaExamNewApplicantInitialRoCount ≤ inp.examPassedRoCount)) ∧
      (vaExamTransitionMonths < inp.monthsSinceApproval →
        r.requiredRoCount = vaExamRequiredRoCount ∧
        (r.firmRoCompliantNow = true ↔ vaExamRequiredRoCount ≤ inp.examPassedRoCount))) := by
  have hr := exam_ok_iff inp r h
  subst hr
  unfold VaExamInput.receipt
  constructor
  · intro hIn hStat hPast
    have hNotTrans : ¬(inp.assessmentDate.toKey ≤ vaExamTransitionEndDate.toKey) := by omega
    simp [hIn, hStat, hNotTrans, decide_eq_true_eq]
  · intro hIn hStat
    constructor
    · intro hWin
      simp [hIn, hStat, hWin, decide_eq_true_eq]
    · intro hAfter
      have hNotWin : ¬(inp.monthsSinceApproval ≤ vaExamTransitionMonths) := by omega
      simp [hIn, hStat, hNotWin, decide_eq_true_eq]

/-- Adding more exam-passed Responsible Officers never worsens firm compliance or
    expedited-route eligibility. -/
theorem va_exam_monotonic_in_ro_count
    (inp1 inp2 : VaExamInput) (r1 r2 : VaExamResult)
    (h1 : evalVaExam inp1 = .ok r1) (h2 : evalVaExam inp2 = .ok r2)
    (hSameDate : inp2.assessmentDate = inp1.assessmentDate)
    (hSameStatus : inp2.firmStatus = inp1.firmStatus)
    (hSamePassed : inp2.individualExamPassed = inp1.individualExamPassed)
    (hSameMonths : inp2.monthsSinceApproval = inp1.monthsSinceApproval)
    (hLe : inp1.examPassedRoCount ≤ inp2.examPassedRoCount) :
    (r1.twoRoRequirementMet = true → r2.twoRoRequirementMet = true) ∧
    (r1.firmRoCompliantNow = true → r2.firmRoCompliantNow = true) ∧
    (r1.expeditedRouteEligible = true → r2.expeditedRouteEligible = true) := by
  have hr1 := exam_ok_iff inp1 r1 h1
  have hr2 := exam_ok_iff inp2 r2 h2
  subst hr1; subst hr2
  unfold VaExamInput.receipt
  simp only [hSameDate, hSameStatus, hSamePassed, hSameMonths]
  refine ⟨?_, ?_, ?_⟩
  · intro ht; simp only [decide_eq_true_eq] at ht ⊢; omega
  · intro hf
    by_cases hIn : vaExamCircularDate.toKey ≤ inp1.assessmentDate.toKey
    · cases hStat : inp1.firmStatus
      · by_cases hTrans : inp1.assessmentDate.toKey ≤ vaExamTransitionEndDate.toKey
        · simp [hIn, hTrans]
        · simp [hIn, hStat, hTrans, decide_eq_true_eq] at hf ⊢; omega
      · by_cases hWin : inp1.monthsSinceApproval ≤ vaExamTransitionMonths
        · simp [hIn, hStat, hWin, decide_eq_true_eq] at hf ⊢; omega
        · simp [hIn, hStat, hWin, decide_eq_true_eq] at hf ⊢; omega
    · simp [hIn]
  · intro he
    by_cases hIn : vaExamCircularDate.toKey ≤ inp1.assessmentDate.toKey
    · cases hStat : inp1.firmStatus
      · by_cases hTrans : inp1.assessmentDate.toKey ≤ vaExamTransitionEndDate.toKey
        · simp [hIn, hStat, hTrans, Bool.and_eq_true, decide_eq_true_eq] at he ⊢; exact ⟨by omega, he.2⟩
        · simp [hIn, hStat, hTrans, Bool.and_eq_true, decide_eq_true_eq] at he ⊢; exact ⟨by omega, he.2⟩
      · by_cases hWin : inp1.monthsSinceApproval ≤ vaExamTransitionMonths
        · simp [hIn, hStat, hWin, Bool.and_eq_true, decide_eq_true_eq] at he ⊢; exact ⟨by omega, he.2⟩
        · simp [hIn, hStat, hWin, Bool.and_eq_true, decide_eq_true_eq] at he ⊢; exact ⟨by omega, he.2⟩
    · simp [hIn] at he

/-! ## Strict CLI Parsers & JSON Serialization -/

private def isAsciiDigit (c : Char) : Bool :=
  '0' ≤ c && c ≤ '9'

private def parseStrictNat (label s : String) : Except String Nat :=
  if s == "0" then
    .ok 0
  else
    let chars := s.toList
    match chars with
    | [] => .error s!"Invalid non-negative integer for {label}: {s}"
    | c0 :: _ =>
      if c0 == '0' then
        .error s!"Leading zero not permitted for {label}: {s}"
      else if chars.all isAsciiDigit then
        match String.toNat? s with
        | some n => .ok n
        | none => .error s!"Invalid non-negative integer for {label}: {s}"
      else
        .error s!"Invalid non-negative integer for {label}: {s}"

private def parseStrictBool (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseStrictISO (label s : String) : Except String YMD :=
  if s.length != 10 then
    .error s!"{label} must be exactly YYYY-MM-DD: {s}"
  else
    match parseISO s with
    | some d => if d.toISO == s then .ok d else .error s!"{label} must be strict YYYY-MM-DD: {s}"
    | none => .error s!"Invalid calendar date for {label}: {s}"

private def parseInvestorClass (s : String) : Except String InvestorClass :=
  if s == "retail" then .ok .retail
  else if s == "professional_investor" then .ok .professionalInvestor
  else .error s!"Unsupported investor_class: {s}"

private def parseIncidentKind (s : String) : Except String IncidentKind :=
  if s == "cybersecurity_incident" then .ok .cybersecurityIncident
  else if s == "client_data_breach" then .ok .clientDataBreach
  else if s == "unauthorised_va_withdrawal" then .ok .unauthorisedVaWithdrawal
  else .error s!"Unsupported incident_kind: {s}"

private def parseFirmStatus (s : String) : Except String FirmStatus :=
  if s == "existing_approved" then .ok .existingApproved
  else if s == "new_or_pending_applicant" then .ok .newOrPendingApplicant
  else .error s!"Unsupported firm_status: {s}"

private def parseRole (s : String) : Except String VaActivityRole :=
  if s == "responsible_officer" then .ok .responsibleOfficer
  else if s == "licensed_representative" then .ok .licensedRepresentative
  else .error s!"Unsupported va_activity_role: {s}"

private def parseExamPathway (s : String) : Except String ExamPathway :=
  if s == "none" then .ok .none
  else if s == "hksi_cvap_core" then .ok .hksiCvapCore
  else if s == "hksi_va_foundational" then .ok .hksiVaFoundational
  else .error s!"Unsupported exam_pathway: {s}"

private def coverageFields (assessmentDate : YMD) : List (String × String) × String × List String :=
  let complete := decide (assessmentDate.toKey ≤ coveredUntilDate.toKey)
  let tier := if complete then "tier3_lean4_proved" else "tier1_official_vectors"
  let thms := if complete then va2026LeanTheorems else []
  let cov := [
    ("schedule_coverage_complete", jBool complete),
    ("schedule_covered_until", jStr coveredUntilDate.toISO)
  ]
  (cov, tier, thms)

private def watchFields : List (String × String) := [
  ("va_bill_2026_status", jStr vaBillStatus),
  ("va_bill_2026_gazette_date", jStr vaBillGazetteDate),
  ("va_bill_2026_first_reading_date", jStr vaBillFirstReadingDate),
  ("va_bill_2026_categories", jStr vaBillCategories),
  ("va_bill_2026_parameters_hardcoded", jBool false)
]

private def serializeStablecoin (r : StablecoinExemptionResult) : String :=
  let (cov, tier, thms) := coverageFields r.assessmentDate
  jObj ([
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr tier),
    ("gate_mode", jStr "relevant_stablecoin_exemption"),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("regime_stage", jStr r.regimeStage),
    ("in_force", jBool r.inForce),
    ("overall_compliant", jBool r.overallCompliant),
    ("is_relevant_stablecoin", jOptBool (some r.isRelevantStablecoin)),
    ("exemption_active", jOptBool (some r.exemptionActive)),
    ("track_record_exempt", jOptBool (some r.trackRecordExempt)),
    ("two_indices_exempt", jOptBool (some r.twoIndicesExempt)),
    ("not_automatically_complex", jOptBool (some r.notAutomaticallyComplex)),
    ("knowledge_assessment_waivable", jOptBool (some r.knowledgeAssessmentWaivable)),
    ("pi_only_vatp_partnership_permitted", jOptBool (some r.piOnlyVatpPartnershipPermitted)),
    ("retail_liquidity_index_met", jOptBool (some r.retailLiquidityIndexMet)),
    ("retail_access_permitted", jOptBool (some r.retailAccessPermitted)),
    ("exemption_reason", jOptStr (some r.exemptionReason)),
    ("all_withdrawal_controls_met", jNull),
    ("failed_control_count", jNull),
    ("orderly_wind_down_required", jNull),
    ("withdrawal_service_permitted", jNull),
    ("incident_kind", jNull),
    ("incident_identified_date", jNull),
    ("reporting_exempt", jNull),
    ("initial_notice_timely", jNull),
    ("written_report_timely", jNull),
    ("final_report_timely", jNull),
    ("client_notice_compliant", jNull),
    ("channel_containment_compliant", jNull),
    ("reporting_compliant", jNull),
    ("firm_status", jNull),
    ("va_activity_role", jNull),
    ("required_ro_count", jNull),
    ("target_full_ro_count", jNull),
    ("in_transition_window", jNull),
    ("transition_deadline_date", jNull),
    ("two_ro_requirement_met", jNull),
    ("firm_ro_compliant_now", jNull),
    ("individual_exam_compliant", jNull),
    ("expedited_route_eligible", jNull)
  ] ++ watchFields ++ [("lean_theorems", jArr (thms.map jStr))] ++ cov)

private def serializeWithdrawal (r : WithdrawalControlsResult) : String :=
  let (cov, tier, thms) := coverageFields r.assessmentDate
  jObj ([
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr tier),
    ("gate_mode", jStr "va_withdrawal_controls"),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("regime_stage", jStr r.regimeStage),
    ("in_force", jBool r.inForce),
    ("overall_compliant", jBool r.overallCompliant),
    ("is_relevant_stablecoin", jNull),
    ("exemption_active", jNull),
    ("track_record_exempt", jNull),
    ("two_indices_exempt", jNull),
    ("not_automatically_complex", jNull),
    ("knowledge_assessment_waivable", jNull),
    ("pi_only_vatp_partnership_permitted", jNull),
    ("retail_liquidity_index_met", jNull),
    ("retail_access_permitted", jNull),
    ("exemption_reason", jNull),
    ("all_withdrawal_controls_met", jOptBool (some r.allWithdrawalControlsMet)),
    ("failed_control_count", jOptNat (some r.failedControlCount)),
    ("orderly_wind_down_required", jOptBool (some r.orderlyWindDownRequired)),
    ("withdrawal_service_permitted", jOptBool (some r.withdrawalServicePermitted)),
    ("incident_kind", jNull),
    ("incident_identified_date", jNull),
    ("reporting_exempt", jNull),
    ("initial_notice_timely", jNull),
    ("written_report_timely", jNull),
    ("final_report_timely", jNull),
    ("client_notice_compliant", jNull),
    ("channel_containment_compliant", jNull),
    ("reporting_compliant", jNull),
    ("firm_status", jNull),
    ("va_activity_role", jNull),
    ("required_ro_count", jNull),
    ("target_full_ro_count", jNull),
    ("in_transition_window", jNull),
    ("transition_deadline_date", jNull),
    ("two_ro_requirement_met", jNull),
    ("firm_ro_compliant_now", jNull),
    ("individual_exam_compliant", jNull),
    ("expedited_route_eligible", jNull)
  ] ++ watchFields ++ [("lean_theorems", jArr (thms.map jStr))] ++ cov)

private def serializeCyber (r : CyberReportingResult) : String :=
  let (cov, tier, thms) := coverageFields r.assessmentDate
  jObj ([
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr tier),
    ("gate_mode", jStr "cyber_incident_reporting"),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("regime_stage", jStr r.regimeStage),
    ("in_force", jBool r.inForce),
    ("overall_compliant", jBool r.overallCompliant),
    ("is_relevant_stablecoin", jNull),
    ("exemption_active", jNull),
    ("track_record_exempt", jNull),
    ("two_indices_exempt", jNull),
    ("not_automatically_complex", jNull),
    ("knowledge_assessment_waivable", jNull),
    ("pi_only_vatp_partnership_permitted", jNull),
    ("retail_liquidity_index_met", jNull),
    ("retail_access_permitted", jNull),
    ("exemption_reason", jNull),
    ("all_withdrawal_controls_met", jNull),
    ("failed_control_count", jNull),
    ("orderly_wind_down_required", jNull),
    ("withdrawal_service_permitted", jNull),
    ("incident_kind", jOptStr (some r.incidentKind.toSlug)),
    ("incident_identified_date", jOptStr (some r.incidentIdentifiedDate.toISO)),
    ("reporting_exempt", jOptBool (some r.reportingExempt)),
    ("initial_notice_timely", jOptBool (some r.initialNoticeTimely)),
    ("written_report_timely", jOptBool (some r.writtenReportTimely)),
    ("final_report_timely", jOptBool (some r.finalReportTimely)),
    ("client_notice_compliant", jOptBool (some r.clientNoticeCompliant)),
    ("channel_containment_compliant", jOptBool (some r.channelContainmentCompliant)),
    ("reporting_compliant", jOptBool (some r.reportingCompliant)),
    ("firm_status", jNull),
    ("va_activity_role", jNull),
    ("required_ro_count", jNull),
    ("target_full_ro_count", jNull),
    ("in_transition_window", jNull),
    ("transition_deadline_date", jNull),
    ("two_ro_requirement_met", jNull),
    ("firm_ro_compliant_now", jNull),
    ("individual_exam_compliant", jNull),
    ("expedited_route_eligible", jNull)
  ] ++ watchFields ++ [("lean_theorems", jArr (thms.map jStr))] ++ cov)

private def serializeExam (r : VaExamResult) : String :=
  let (cov, tier, thms) := coverageFields r.assessmentDate
  jObj ([
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr tier),
    ("gate_mode", jStr "va_exam_routing"),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("regime_stage", jStr r.regimeStage),
    ("in_force", jBool r.inForce),
    ("overall_compliant", jBool r.overallCompliant),
    ("is_relevant_stablecoin", jNull),
    ("exemption_active", jNull),
    ("track_record_exempt", jNull),
    ("two_indices_exempt", jNull),
    ("not_automatically_complex", jNull),
    ("knowledge_assessment_waivable", jNull),
    ("pi_only_vatp_partnership_permitted", jNull),
    ("retail_liquidity_index_met", jNull),
    ("retail_access_permitted", jNull),
    ("exemption_reason", jNull),
    ("all_withdrawal_controls_met", jNull),
    ("failed_control_count", jNull),
    ("orderly_wind_down_required", jNull),
    ("withdrawal_service_permitted", jNull),
    ("incident_kind", jNull),
    ("incident_identified_date", jNull),
    ("reporting_exempt", jNull),
    ("initial_notice_timely", jNull),
    ("written_report_timely", jNull),
    ("final_report_timely", jNull),
    ("client_notice_compliant", jNull),
    ("channel_containment_compliant", jNull),
    ("reporting_compliant", jNull),
    ("firm_status", jOptStr (some r.firmStatus.toSlug)),
    ("va_activity_role", jOptStr (some r.vaActivityRole.toSlug)),
    ("required_ro_count", jOptNat (some r.requiredRoCount)),
    ("target_full_ro_count", jOptNat (some r.targetFullRoCount)),
    ("in_transition_window", jOptBool (some r.inTransitionWindow)),
    ("transition_deadline_date", jOptStr r.transitionDeadlineDate),
    ("two_ro_requirement_met", jOptBool (some r.twoRoRequirementMet)),
    ("firm_ro_compliant_now", jOptBool (some r.firmRoCompliantNow)),
    ("individual_exam_compliant", jOptBool (some r.individualExamCompliant)),
    ("expedited_route_eligible", jOptBool (some r.expeditedRouteEligible))
  ] ++ watchFields ++ [("lean_theorems", jArr (thms.map jStr))] ++ cov)

def evalVa2026UpdatesCli (args : List String) : Except String String := do
  match args with
  | "relevant_stablecoin_exemption" :: [dateStr, specStr, licStr, invStr, trkStr, idxStr, provStr,
      limStr, piStr, revStr, riStr, conStr] =>
    let inp : StablecoinExemptionInput := {
      assessmentDate := ← parseStrictISO "assessment_date" dateStr
      isCap656SpecifiedStablecoin := ← parseStrictBool "is_cap656_specified_stablecoin" specStr
      isHkmaLicensedIssuer := ← parseStrictBool "is_hkma_licensed_issuer" licStr
      investorClass := ← parseInvestorClass invStr
      trackRecordMonths := ← parseStrictNat "track_record_months" trkStr
      acceptableIndexCount := ← parseStrictNat "acceptable_index_count" idxStr
      independentIndexProviderCount := ← parseStrictNat "independent_index_provider_count" provStr
      servicesLimitedToRelevantStablecoins := ← parseStrictBool "services_limited_to_relevant_stablecoins" limStr
      vatpPiOnlyCondition := ← parseStrictBool "vatp_pi_only_condition" piStr
      tokenClearedRetailReview := ← parseStrictBool "token_cleared_retail_review" revStr
      isRiOrAiIntermediary := ← parseStrictBool "is_ri_or_ai_intermediary" riStr
      priorHkmaConsultationCompleted := ← parseStrictBool "prior_hkma_consultation_completed" conStr
    }
    return serializeStablecoin (← evalStablecoinExemption inp)
  | "va_withdrawal_controls" :: [dateStr, e2eStr, lpStr, wlStr, limStr, ivStr, rtStr, tpStr, tpvStr] =>
    let inp : WithdrawalControlsInput := {
      assessmentDate := ← parseStrictISO "assessment_date" dateStr
      endToEndProcessSafeguarded := ← parseStrictBool "end_to_end_process_safeguarded" e2eStr
      leastPrivilegeCredentialsEnforced := ← parseStrictBool "least_privilege_credentials_enforced" lpStr
      walletWhitelistControlsEnforced := ← parseStrictBool "wallet_whitelist_controls_enforced" wlStr
      automatedTransferLimitsEnforced := ← parseStrictBool "automated_transfer_limits_enforced" limStr
      independentTxVerificationEnforced := ← parseStrictBool "independent_tx_verification_enforced" ivStr
      realtimeMonitoringAndFreeze := ← parseStrictBool "realtime_monitoring_and_freeze" rtStr
      usesThirdPartyInfra := ← parseStrictBool "uses_third_party_infra" tpStr
      thirdPartyControlsVerified := ← parseStrictBool "third_party_controls_verified" tpvStr
    }
    return serializeWithdrawal (← evalWithdrawalControls inp)
  | "cyber_incident_reporting" :: [dateStr, kindStr, idDateStr, initSubStr, initHStr,
      wSubStr, wHStr, fSubStr, fDStr, bcpStr, noDisStr, cliStr, suspStr] =>
    let inp : CyberReportingInput := {
      assessmentDate := ← parseStrictISO "assessment_date" dateStr
      incidentKind := ← parseIncidentKind kindStr
      incidentIdentifiedDate := ← parseStrictISO "incident_identified_date" idDateStr
      initialNoticeSubmitted := ← parseStrictBool "initial_notice_submitted" initSubStr
      initialNoticeHours := ← parseStrictNat "initial_notice_hours" initHStr
      wingsWrittenReportSubmitted := ← parseStrictBool "wings_written_report_submitted" wSubStr
      wingsWrittenReportHours := ← parseStrictNat "wings_written_report_hours" wHStr
      finalReportSubmitted := ← parseStrictBool "final_report_submitted" fSubStr
      finalReportDays := ← parseStrictNat "final_report_days" fDStr
      bcpActivated := ← parseStrictBool "bcp_activated" bcpStr
      noServiceDisruption := ← parseStrictBool "no_service_disruption" noDisStr
      affectedClientsNotifiedAsap := ← parseStrictBool "affected_clients_notified_asap" cliStr
      compromisedChannelSuspended := ← parseStrictBool "compromised_channel_suspended" suspStr
    }
    return serializeCyber (← evalCyberReporting inp)
  | "va_exam_routing" :: [dateStr, statusStr, roleStr, roStr, passedStr, pathStr, mosStr] =>
    let inp : VaExamInput := {
      assessmentDate := ← parseStrictISO "assessment_date" dateStr
      firmStatus := ← parseFirmStatus statusStr
      vaActivityRole := ← parseRole roleStr
      examPassedRoCount := ← parseStrictNat "exam_passed_ro_count" roStr
      individualExamPassed := ← parseStrictBool "individual_exam_passed" passedStr
      examPathway := ← parseExamPathway pathStr
      monthsSinceApproval := ← parseStrictNat "months_since_approval" mosStr
    }
    return serializeExam (← evalVaExam inp)
  | _ =>
    .error "expected gate_mode (relevant_stablecoin_exemption|va_withdrawal_controls|cyber_incident_reporting|va_exam_routing) with exact mode arguments"

private def runVa2026UpdatesCli (args : List String) : IO UInt32 := do
  match evalVa2026UpdatesCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("va-2026-updates", runVa2026UpdatesCli)
]

end HKRules.Rules.Securities.Va2026Updates
