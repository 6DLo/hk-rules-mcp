/-
  HKRules.Rules.Cap159.BarristersPupillageAdmission
  Clean-room formalization of the Legal Practitioners Ordinance (Cap. 159 ss. 27, 27AA, 27B-27F,
  29(2B), 30, 31, 31A, 31C), Barristers (Qualification for Admission and Pupillage) Rules
  (Cap. 159AC ss. 4-18, eff. 2003-03-28), Barristers (Admission) Rules (Cap. 159AA s. 2, with
  L.N. 168 of 2005 eff. 2005-12-09 cutting s. 2(2)(a) general notice from 30d to 14d),
  Barristers (Advanced Legal Education Requirement) Rules (Cap. 159AB ss. 4, 7-8),
  Practising Certificate (Barristers) Rules (Cap. 159K rr. 2-3), and non-statutory HKBA Code
  of Conduct Chapter 11 guidelines (intake dates eff. 2018-11-15; para. 11.9A HK$6,000/month
  honorarium eff. 2019-09-01).

  Pure Lean 4.36.0 using exact integer arithmetic only (no Mathlib, integer-only).
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap159.BarristersPupillageAdmission

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum addDays)

/-! ## Statutory & Non-Statutory Constants -/

def ruleId : String := "professions.cap159.barristers_pupillage_admission"

def s31aBaselineFrom : YMD := { year := 1997, month := 7, day := 1 }
def cap159acEffectiveCutoff : YMD := { year := 2003, month := 3, day := 28 }
def cap159aaLn168Cutoff : YMD := { year := 2005, month := 12, day := 9 }
def hkbaIntakeRuleCutoff : YMD := { year := 2018, month := 11, day := 15 }
def hkbaHonorariumCutoff : YMD := { year := 2019, month := 9, day := 1 }
def s31aOrd24Cutoff : YMD := { year := 2021, month := 9, day := 3 }
def s27bOrd7Cutoff : YMD := { year := 2023, month := 5, day := 12 }
def lastAllowedDate : YMD := { year := 2099, month := 12, day := 31 }

def solicitorTransferMinMonths : Nat := 36
def solicitorTransferMinActiveMonths : Nat := 36
def solicitorTransferMaxGapMonths : Nat := 12
def overseasMinPracticeMonths : Nat := 36
def bqeTotalPapers : Nat := 5
def bqeMaxPartialResitFails : Nat := 2
def bqeWindowMonths : Nat := 36
def preAdmissionPupillageMinMonths : Nat := 6
def hkConsecResidenceMinMonths : Nat := 3
def hkOrdinaryResidenceMinYears : Nat := 7
def hkPresenceMinYearsIn10 : Nat := 7
def hkPresenceMinDaysPerYear : Nat := 180
def certQualValidityMonths : Nat := 12
def certQualExtLeadMonths : Nat := 2
def motionNoticePre2005Days : Nat := 30
def motionMinNoticeDays : Nat := 14

def standardPupillageMonths : Nat := 12
def pupilMasterMinStandingMonths : Nat := 60
def dojMinMonths : Nat := 9
def ladMaxSecondmentMonths : Nat := 3
def dojMinChambersMonths : Nat := 3
def marshallMaxMonths : Nat := 1
def s11MinLeadDays : Nat := 21
def s12CertValidityMonths : Nat := 12
def s12CertExtLeadMonths : Nat := 2
def s16ReducedFloorMonths : Nat := 3
def s16MaxReductionMonths : Nat := 9
def s14NotificationDays : Nat := 28
def s18ReviewWindowMonths : Nat := 1

def limitedPracticeMinPupillageMonths : Nat := 6
def aleRequiredPoints : Nat := 14
def employedBarristerMinMonths : Nat := 12

def scMinAggregateMonths : Nat := 120
def scMinAggregateYears : Nat := 10

-- Non-statutory HKBA Code of Conduct Ch. 11 constants
def hkbaMinHonorariumCents : Nat := 600000
def hkbaMaxPupillageFeeCents : Nat := 0
def hkbaMaxScPupillageMonths : Nat := 3
def hkbaMinSingleMasterMonths : Nat := 3
def hkbaMinCivilMonths : Nat := 3
def hkbaMinCriminalMonths : Nat := 3

def admissionTheorems : List String := [
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s16_reduced_pupillage_floor_3m",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s4_3_pre_admission_pupillage_bounds",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s27_2a_active_solicitor_blocks_all_admission_routes",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s27_2b_hk_connection_three_branches_iff",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s27b_ns_ad_hoc_cutoff_and_dual_ce_gate",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s2_2a_motion_notice_ln168_2005_cutoff",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s4_1b_solicitor_transfer_requires_36m_active_and_le12m_gap",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s7_bqe_resit_afresh_and_full_exemption"
]

def pupillageTheorems : List String := [
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s16_reduced_pupillage_floor_3m",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_5_pre_certificate_work_zero_credit",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_1b_lad_secondment_capped_at_3m",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_1b_2_doj_marshall_combined_iff",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_2_judges_marshall_capped_at_1m",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s11_1_three_week_lead_time_iff",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_1a_pupil_master_5y_standing_required",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.hkba_11_9a_honorarium_cutoff_and_doj_carveout",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.pupillage_discretionary_exception_steps_down_tier"
]

def pcTheorems : List String := [
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s16_reduced_pupillage_floor_3m",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31_2_limited_practice_window_6m_to_required",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31_1_full_practice_requires_pupillage_and_14_ale",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31_1_disqualifications_block_practice",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31_1ba_ad_hoc_ns_requires_ce_cert_from_2023_05_12",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31c_employed_barrister_12m_and_pii_carveout"
]

def seniorCounselTheorems : List String := [
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_3_ten_year_aggregate_floor_120m",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_1_ord24_2021_cutoff_routing_legal_officer",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_1_other_non_barrister_always_ineligible",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_3a_title_restricted_iff_eligible_non_barrister_lo",
  "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_4_5_honorary_sc_barrister_only_no_precedence"
]

/-! ## Domain Enums -/

inductive AdmissionRoute where
  | pcll
  | hkSolicitorTransfer
  | overseasLawyer
  | adHocOverseas
  deriving Repr, DecidableEq

def AdmissionRoute.toSlug : AdmissionRoute → String
  | .pcll => "pcll"
  | .hkSolicitorTransfer => "hk_solicitor_transfer"
  | .overseasLawyer => "overseas_lawyer"
  | .adHocOverseas => "ad_hoc_overseas"

inductive PupillageTrack where
  | privateChambers
  | dojCombined
  deriving Repr, DecidableEq

def PupillageTrack.toSlug : PupillageTrack → String
  | .privateChambers => "private_chambers"
  | .dojCombined => "doj_combined"

inductive CertificateType where
  | fullPractice
  | limitedPractice
  | adHocCase
  | employedBarrister
  deriving Repr, DecidableEq

def CertificateType.toSlug : CertificateType → String
  | .fullPractice => "full_practice"
  | .limitedPractice => "limited_practice"
  | .adHocCase => "ad_hoc_case"
  | .employedBarrister => "employed_barrister"

inductive ScApplicantCategory where
  | barrister
  | nonBarristerCap87LegalOfficer
  | otherNonBarrister
  deriving Repr, DecidableEq

def ScApplicantCategory.toSlug : ScApplicantCategory → String
  | .barrister => "barrister"
  | .nonBarristerCap87LegalOfficer => "non_barrister_cap87_legal_officer"
  | .otherNonBarrister => "other_non_barrister"

inductive HonoraryScOffice where
  | hkUniversityLawFaculty
  | legalAidDirectorate
  | officialReceiverCap6
  | intellectualPropertyCap412
  | none
  deriving Repr, DecidableEq

/-! ## Core Statutory & Regulatory Evaluators -/

def effectiveCjReduction (requested : Nat) : Nat :=
  min requested s16MaxReductionMonths

def requiredTotalPupillageMonths (requestedReduction : Nat) : Nat :=
  max s16ReducedFloorMonths (standardPupillageMonths - effectiveCjReduction requestedReduction)

def requiredPreAdmissionMonths (requestedReduction : Nat) : Nat :=
  min preAdmissionPupillageMinMonths (requiredTotalPupillageMonths requestedReduction)

def motionNoticeDays (route : AdmissionRoute) (appDate : YMD) : Nat :=
  match route with
  | .adHocOverseas => motionMinNoticeDays
  | _ =>
    if cap159aaLn168Cutoff.toKey ≤ appDate.toKey then
      motionMinNoticeDays
    else
      motionNoticePre2005Days

def satisfiesHkConnection (consecM ordY presY minDays : Nat) : Bool :=
  decide (consecM ≥ hkConsecResidenceMinMonths) ||
    decide (ordY ≥ hkOrdinaryResidenceMinYears) ||
    (decide (presY ≥ hkPresenceMinYearsIn10) && decide (minDays ≥ hkPresenceMinDaysPerYear))

def solicitorTransferQualified (admittedMonths activePracticeMonths gapMonths : Nat) : Bool :=
  decide (admittedMonths ≥ solicitorTransferMinMonths) &&
    decide (activePracticeMonths ≥ solicitorTransferMinActiveMonths) &&
    decide (gapMonths ≤ solicitorTransferMaxGapMonths)

def bqePapersRequired (exempt : Nat) : Nat :=
  bqeTotalPapers - min exempt bqeTotalPapers

def bqeResitAfreshRequired (exempt failedSitting elapsedM : Nat) : Bool :=
  if bqePapersRequired exempt == 0 then
    false
  else
    decide (failedSitting > bqeMaxPartialResitFails) || decide (elapsedM > bqeWindowMonths)

def bqeSatisfied (exempt passed failedSitting elapsedM : Nat) : Bool :=
  let req := bqePapersRequired exempt
  if req == 0 then
    true
  else
    decide (passed = req) && !(bqeResitAfreshRequired exempt failedSitting elapsedM)

def nsAdHocRegimeInForce (appDate : YMD) : Bool :=
  decide (s27bOrd7Cutoff.toKey ≤ appDate.toKey)

def adHocAdmissionEligible
    (appDate : YMD)
    (activeSolicitor equivQual substAdv nsCase ceNotice ceCert : Bool) : Bool :=
  let nsGateApplies := nsAdHocRegimeInForce appDate && nsCase
  let nsGateSat := (!nsGateApplies) || (ceNotice && ceCert)
  (!activeSolicitor) && equivQual && substAdv && nsGateSat

def generalAdmissionEligible
    (activeSolicitor hkConnMet preAdmMet routeQualMet : Bool) : Bool :=
  (!activeSolicitor) && hkConnMet && preAdmMet && routeQualMet

def s11NoticeMet (appDate startDate : YMD) : Bool :=
  decide (toDayNum appDate + s11MinLeadDays ≤ toDayNum startDate)

def creditedMarshallMonths (marshallMonths : Nat) (approved : Bool) : Nat :=
  if approved then min marshallMonths marshallMaxMonths else 0

def qualifyingChambersMonths
    (holdsCert pmApproved : Bool)
    (pmStanding chambersMonths : Nat) : Nat :=
  if holdsCert && pmApproved && decide (pmStanding ≥ pupilMasterMinStandingMonths) then
    chambersMonths
  else
    0

def creditedDojMonths (dojMonths ladMonths : Nat) : Nat :=
  (dojMonths - ladMonths) + min ladMonths ladMaxSecondmentMonths

def creditedStatutoryMonths
    (track : PupillageTrack)
    (holdsCert pmApproved : Bool)
    (pmStanding chambersMonths dojMonths ladMonths : Nat)
    (marshallApproved : Bool)
    (marshallMonths : Nat) : Nat :=
  if !holdsCert then
    0
  else
    let qCh := qualifyingChambersMonths true pmApproved pmStanding chambersMonths
    let qMar := creditedMarshallMonths marshallMonths marshallApproved
    match track with
    | .privateChambers => qCh + qMar
    | .dojCombined => qCh + creditedDojMonths dojMonths ladMonths + qMar

def dojCombinedStructureMet (qualChambers creditedDoj creditedMarshall : Nat) : Bool :=
  decide (creditedDoj + creditedMarshall ≥ dojMinMonths) &&
    decide (qualChambers ≥ dojMinChambersMonths) &&
    decide (qualChambers + creditedDoj + creditedMarshall ≥ standardPupillageMonths)

def isStandardHkbaIntake (d : YMD) : Bool :=
  (d.month == 4 && d.day == 1) ||
    (d.month == 7 && d.day == 2) ||
    (d.month == 9 && d.day == 1) ||
    (d.month == 12 && d.day == 1)

def hkbaIntakeRuleApplies (startDate : YMD) : Bool :=
  decide (hkbaIntakeRuleCutoff.toKey ≤ startDate.toKey)

def pupillageDiscretionaryStepdown (requestedReduction : Nat) (startDate : YMD) (intakeExemption : Bool) : Bool :=
  decide (effectiveCjReduction requestedReduction > 0) ||
    (hkbaIntakeRuleApplies startDate && !(isStandardHkbaIntake startDate) && intakeExemption)

def pupillageVerificationTier (requestedReduction : Nat) (startDate : YMD) (intakeExemption : Bool) : VerificationTier :=
  if pupillageDiscretionaryStepdown requestedReduction startDate intakeExemption then
    .tier1OfficialVectors
  else
    .tier3Lean4Proved

def hkbaHonorariumApplies (track : PupillageTrack) (startDate : YMD) : Bool :=
  decide (hkbaHonorariumCutoff.toKey ≤ startDate.toKey) && decide (track = .privateChambers)

def hkbaHonorariumShortfall (track : PupillageTrack) (startDate : YMD) (honCents : Nat) : Nat :=
  if hkbaHonorariumApplies track startDate then hkbaMinHonorariumCents - honCents else 0

def limitedPracticeWindowActive (completedMonths requestedReduction : Nat) : Bool :=
  decide (completedMonths ≥ limitedPracticeMinPupillageMonths) &&
    decide (completedMonths < requiredTotalPupillageMonths requestedReduction)

def fullPracticeEligible
    (admitted finOk suspended onSolRoll isEmp : Bool)
    (completedMonths requestedReduction alePoints : Nat)
    (aleExempt : Bool) : Bool :=
  let pupDone := decide (completedMonths ≥ requiredTotalPupillageMonths requestedReduction)
  let aleOk := aleExempt || decide (alePoints ≥ aleRequiredPoints)
  let noDisq := (!suspended) && (!onSolRoll) && (!isEmp)
  admitted && pupDone && aleOk && finOk && noDisq

def limitedPracticeEligible
    (admitted finOk suspended onSolRoll isEmp pmConsent : Bool)
    (completedMonths requestedReduction : Nat) : Bool :=
  let win := limitedPracticeWindowActive completedMonths requestedReduction
  let noDisq := (!suspended) && (!onSolRoll) && (!isEmp)
  admitted && win && pmConsent && finOk && noDisq

def adHocPcEligible
    (appDate : YMD)
    (admitted finOk suspended onSolRoll nsCase ceCertInEffect : Bool) : Bool :=
  let nsApplies := nsAdHocRegimeInForce appDate && nsCase
  let nsOk := (!nsApplies) || ceCertInEffect
  admitted && finOk && (!suspended) && (!onSolRoll) && nsOk

def employedBarristerEligible
    (admitted subPaid suspended onSolRoll prevPc completedPup : Bool)
    (empMonths : Nat) : Bool :=
  let pathway := prevPc || completedPup || decide (empMonths ≥ employedBarristerMinMonths)
  admitted && pathway && subPaid && (!suspended) && (!onSolRoll)

def tenYearStandingMet (barMonths legalOfficerMonths : Nat) : Bool :=
  decide (barMonths + legalOfficerMonths ≥ scMinAggregateMonths)

def scCategoryEligible (cat : ScApplicantCategory) (appDate : YMD) : Bool :=
  match cat with
  | .barrister => true
  | .nonBarristerCap87LegalOfficer => decide (s31aOrd24Cutoff.toKey ≤ appDate.toKey)
  | .otherNonBarrister => false

def substantiveScEligible
    (cat : ScApplicantCategory)
    (appDate : YMD)
    (barMonths loMonths : Nat)
    (active cjOk : Bool) : Bool :=
  scCategoryEligible cat appDate && tenYearStandingMet barMonths loMonths && active && cjOk

def scTitleRestrictedToOffice
    (cat : ScApplicantCategory)
    (appDate : YMD)
    (barMonths loMonths : Nat)
    (active cjOk : Bool) : Bool :=
  substantiveScEligible cat appDate barMonths loMonths active cjOk &&
    decide (cat = .nonBarristerCap87LegalOfficer)

def honoraryScEligible
    (cat : ScApplicantCategory)
    (office : HonoraryScOffice)
    (distinguished : Bool) : Bool :=
  decide (cat = .barrister) && decide (office ≠ .none) && distinguished

def honoraryScConfersPrecedence : Bool := false

/-! ## Formal Proofs (26 universal general_property theorems) -/

theorem s16_reduced_pupillage_floor_3m (r : Nat) :
    3 ≤ requiredTotalPupillageMonths r ∧
    requiredTotalPupillageMonths r ≤ 12 ∧
    (r ≤ 9 → requiredTotalPupillageMonths r + r = 12) := by
  unfold requiredTotalPupillageMonths effectiveCjReduction
  unfold s16ReducedFloorMonths standardPupillageMonths s16MaxReductionMonths
  omega

theorem s4_3_pre_admission_pupillage_bounds (r : Nat) :
    3 ≤ requiredPreAdmissionMonths r ∧
    requiredPreAdmissionMonths r ≤ 6 ∧
    requiredPreAdmissionMonths r ≤ requiredTotalPupillageMonths r := by
  have h := s16_reduced_pupillage_floor_3m r
  unfold requiredPreAdmissionMonths preAdmissionPupillageMinMonths
  omega

theorem s27_2a_active_solicitor_blocks_all_admission_routes
    (appDate : YMD)
    (hkConnMet preAdmMet routeQualMet equivQual substAdv nsCase ceNotice ceCert : Bool) :
    generalAdmissionEligible true hkConnMet preAdmMet routeQualMet = false ∧
    adHocAdmissionEligible appDate true equivQual substAdv nsCase ceNotice ceCert = false := by
  simp [generalAdmissionEligible, adHocAdmissionEligible]

theorem s27_2b_hk_connection_three_branches_iff (consecM ordY presY minDays : Nat) :
    satisfiesHkConnection consecM ordY presY minDays = true ↔
      (consecM ≥ 3 ∨ ordY ≥ 7 ∨ (presY ≥ 7 ∧ minDays ≥ 180)) := by
  unfold satisfiesHkConnection hkConsecResidenceMinMonths hkOrdinaryResidenceMinYears
  unfold hkPresenceMinYearsIn10 hkPresenceMinDaysPerYear
  simp [Bool.or_eq_true, Bool.and_eq_true, or_assoc]

theorem s27b_ns_ad_hoc_cutoff_and_dual_ce_gate
    (appDate : YMD)
    (equivQual substAdv ceNotice ceCert : Bool) :
    (appDate.toKey < s27bOrd7Cutoff.toKey →
      adHocAdmissionEligible appDate false equivQual substAdv true ceNotice ceCert =
        (equivQual && substAdv)) ∧
    (s27bOrd7Cutoff.toKey ≤ appDate.toKey →
      adHocAdmissionEligible appDate false equivQual substAdv true ceNotice ceCert =
        (equivQual && substAdv && ceNotice && ceCert)) := by
  unfold adHocAdmissionEligible nsAdHocRegimeInForce
  constructor
  · intro hlt
    have hnot : ¬(s27bOrd7Cutoff.toKey ≤ appDate.toKey) := by omega
    simp [hnot]
  · intro hge
    simp [hge, Bool.and_assoc]

theorem s2_2a_motion_notice_ln168_2005_cutoff (route : AdmissionRoute) (appDate : YMD) :
    (route = .adHocOverseas → motionNoticeDays route appDate = 14) ∧
    (route ≠ .adHocOverseas → appDate.toKey < cap159aaLn168Cutoff.toKey → motionNoticeDays route appDate = 30) ∧
    (route ≠ .adHocOverseas → cap159aaLn168Cutoff.toKey ≤ appDate.toKey → motionNoticeDays route appDate = 14) := by
  unfold motionNoticeDays motionMinNoticeDays motionNoticePre2005Days
  refine ⟨?_, ?_, ?_⟩
  · intro h; subst h; rfl
  · intro hne hlt
    have hnot : ¬(cap159aaLn168Cutoff.toKey ≤ appDate.toKey) := by omega
    cases route with
    | adHocOverseas => exact absurd rfl hne
    | pcll | hkSolicitorTransfer | overseasLawyer => simp [hnot]
  · intro hne hge
    cases route with
    | adHocOverseas => exact absurd rfl hne
    | pcll | hkSolicitorTransfer | overseasLawyer => simp [hge]

theorem s4_1b_solicitor_transfer_requires_36m_active_and_le12m_gap
    (admittedMonths activePracticeMonths gapMonths : Nat) :
    solicitorTransferQualified admittedMonths activePracticeMonths gapMonths = true ↔
      (admittedMonths ≥ 36 ∧ activePracticeMonths ≥ 36 ∧ gapMonths ≤ 12) := by
  unfold solicitorTransferQualified solicitorTransferMinMonths solicitorTransferMinActiveMonths solicitorTransferMaxGapMonths
  simp [Bool.and_eq_true, and_assoc]

theorem s7_bqe_resit_afresh_and_full_exemption (exempt passed failedSitting elapsedM : Nat) :
    (exempt ≥ 5 → bqeSatisfied exempt passed failedSitting elapsedM = true ∧
      bqeResitAfreshRequired exempt failedSitting elapsedM = false) ∧
    (exempt < 5 → (failedSitting > 2 ∨ elapsedM > 36) →
      bqeResitAfreshRequired exempt failedSitting elapsedM = true ∧
      bqeSatisfied exempt passed failedSitting elapsedM = false) := by
  unfold bqeSatisfied bqeResitAfreshRequired bqePapersRequired bqeTotalPapers
  unfold bqeMaxPartialResitFails bqeWindowMonths
  constructor
  · intro hge
    have hz : 5 - min exempt 5 = 0 := by omega
    simp [hz]
  · intro hlt hfail
    have hnz : 5 - min exempt 5 ≠ 0 := by omega
    have hbeq : (5 - min exempt 5 == 0) = false := by
      cases h : (5 - min exempt 5 == 0)
      · rfl
      · exfalso; exact hnz (beq_iff_eq.mp h)
    cases hfail with
    | inl hf =>
      have hgt : 2 < failedSitting := by omega
      simp [hbeq, hgt]
    | inr he =>
      have hgt : 36 < elapsedM := by omega
      simp [hbeq, hgt]

theorem s10_5_pre_certificate_work_zero_credit
    (track : PupillageTrack)
    (pmApproved marshallApproved : Bool)
    (pmStanding chambersMonths dojMonths ladMonths marshallMonths : Nat) :
    creditedStatutoryMonths track false pmApproved pmStanding chambersMonths dojMonths ladMonths marshallApproved marshallMonths = 0 := by
  simp [creditedStatutoryMonths]

theorem s10_1b_lad_secondment_capped_at_3m (dojMonths ladMonths : Nat) (h : ladMonths ≤ dojMonths) :
    creditedDojMonths dojMonths ladMonths ≤ dojMonths ∧
    creditedDojMonths dojMonths ladMonths = (dojMonths - ladMonths) + min ladMonths 3 := by
  unfold creditedDojMonths ladMaxSecondmentMonths
  omega

theorem s10_1b_2_doj_marshall_combined_iff (qualChambers creditedDoj creditedMarshall : Nat) :
    (dojCombinedStructureMet qualChambers creditedDoj creditedMarshall = true ↔
      (creditedDoj + creditedMarshall ≥ 9 ∧ qualChambers ≥ 3 ∧
        qualChambers + creditedDoj + creditedMarshall ≥ 12)) ∧
    (creditedMarshall ≤ 1 → dojCombinedStructureMet qualChambers creditedDoj creditedMarshall = true →
      creditedDoj ≥ 8) := by
  unfold dojCombinedStructureMet dojMinMonths dojMinChambersMonths standardPupillageMonths
  constructor
  · simp [Bool.and_eq_true, and_assoc]
  · intro hmar hok
    simp only [Bool.and_eq_true, decide_eq_true_eq] at hok
    omega

theorem s10_2_judges_marshall_capped_at_1m (marshallMonths : Nat) (approved : Bool) :
    creditedMarshallMonths marshallMonths approved ≤ 1 ∧
    (approved = false → creditedMarshallMonths marshallMonths approved = 0) := by
  unfold creditedMarshallMonths marshallMaxMonths
  cases approved <;> simp <;> omega

theorem s11_1_three_week_lead_time_iff (appDate startDate : YMD) :
    s11NoticeMet appDate startDate = true ↔ toDayNum appDate + 21 ≤ toDayNum startDate := by
  unfold s11NoticeMet s11MinLeadDays
  simp

theorem s10_1a_pupil_master_5y_standing_required
    (holdsCert pmApproved : Bool)
    (pmStanding chambersMonths : Nat)
    (hlt : pmStanding < 60) :
    qualifyingChambersMonths holdsCert pmApproved pmStanding chambersMonths = 0 := by
  unfold qualifyingChambersMonths pupilMasterMinStandingMonths
  have hnot : ¬(pmStanding ≥ 60) := by omega
  simp [hnot]

theorem hkba_11_9a_honorarium_cutoff_and_doj_carveout
    (track : PupillageTrack)
    (startDate : YMD)
    (honCents : Nat) :
    (hkbaHonorariumApplies .dojCombined startDate = false) ∧
    (hkbaHonorariumApplies track startDate = true ↔
      (track = .privateChambers ∧ hkbaHonorariumCutoff.toKey ≤ startDate.toKey)) ∧
    (hkbaHonorariumShortfall track startDate honCents = 0 ↔
      (hkbaHonorariumApplies track startDate = false ∨ honCents ≥ 600000)) := by
  refine ⟨?_, ?_, ?_⟩
  · simp [hkbaHonorariumApplies]
  · unfold hkbaHonorariumApplies
    simp [Bool.and_eq_true, and_comm]
  · unfold hkbaHonorariumShortfall hkbaMinHonorariumCents
    cases h : hkbaHonorariumApplies track startDate
    · simp
    · simp; omega

theorem pupillage_discretionary_exception_steps_down_tier
    (r : Nat) (startDate : YMD) (intakeExemption : Bool) :
    (r > 0 → pupillageVerificationTier r startDate intakeExemption = .tier1OfficialVectors) ∧
    (hkbaIntakeRuleApplies startDate = true → isStandardHkbaIntake startDate = false → intakeExemption = true →
      pupillageVerificationTier r startDate intakeExemption = .tier1OfficialVectors) := by
  unfold pupillageVerificationTier pupillageDiscretionaryStepdown effectiveCjReduction s16MaxReductionMonths
  constructor
  · intro hpos
    have hm : min r 9 > 0 := by omega
    simp [hm]
  · intro happ hnot hex
    simp [happ, hnot, hex]

theorem s31_2_limited_practice_window_6m_to_required (completedMonths requestedReduction : Nat) :
    limitedPracticeWindowActive completedMonths requestedReduction = true ↔
      (6 ≤ completedMonths ∧ completedMonths < requiredTotalPupillageMonths requestedReduction) := by
  unfold limitedPracticeWindowActive limitedPracticeMinPupillageMonths
  simp [Bool.and_eq_true]

theorem s31_1_full_practice_requires_pupillage_and_14_ale
    (admitted finOk suspended onSolRoll isEmp aleExempt : Bool)
    (completedMonths requestedReduction alePoints : Nat)
    (h : fullPracticeEligible admitted finOk suspended onSolRoll isEmp completedMonths requestedReduction alePoints aleExempt = true) :
    completedMonths ≥ requiredTotalPupillageMonths requestedReduction ∧
    (alePoints ≥ 14 ∨ aleExempt = true) := by
  unfold fullPracticeEligible aleRequiredPoints at h
  simp only [Bool.and_eq_true, Bool.or_eq_true, decide_eq_true_eq] at h
  exact ⟨h.1.1.1.2, by cases h.1.1.2 with | inl he => exact Or.inr he | inr hp => exact Or.inl hp⟩

theorem s31_1_disqualifications_block_practice
    (admitted finOk suspended onSolRoll isEmp pmConsent aleExempt : Bool)
    (completedMonths requestedReduction alePoints : Nat)
    (h : suspended = true ∨ onSolRoll = true ∨ isEmp = true) :
    fullPracticeEligible admitted finOk suspended onSolRoll isEmp completedMonths requestedReduction alePoints aleExempt = false ∧
    limitedPracticeEligible admitted finOk suspended onSolRoll isEmp pmConsent completedMonths requestedReduction = false := by
  unfold fullPracticeEligible limitedPracticeEligible
  rcases h with hs | hsol | hemp
  · simp [hs]
  · simp [hsol]
  · simp [hemp]

theorem s31_1ba_ad_hoc_ns_requires_ce_cert_from_2023_05_12
    (appDate : YMD)
    (admitted finOk suspended onSolRoll : Bool)
    (hge : s27bOrd7Cutoff.toKey ≤ appDate.toKey) :
    adHocPcEligible appDate admitted finOk suspended onSolRoll true false = false := by
  unfold adHocPcEligible nsAdHocRegimeInForce
  simp [hge]

theorem s31c_employed_barrister_12m_and_pii_carveout
    (admitted subPaid suspended onSolRoll prevPc completedPup : Bool)
    (empMonths : Nat) :
    employedBarristerEligible admitted subPaid suspended onSolRoll prevPc completedPup empMonths = true ↔
      (admitted = true ∧ subPaid = true ∧ suspended = false ∧ onSolRoll = false ∧
        (prevPc = true ∨ completedPup = true ∨ empMonths ≥ 12)) := by
  unfold employedBarristerEligible employedBarristerMinMonths
  cases admitted <;> cases subPaid <;> cases suspended <;> cases onSolRoll <;>
    simp [Bool.or_eq_true, or_assoc]

theorem s31a_3_ten_year_aggregate_floor_120m (barMonths loMonths : Nat) :
    tenYearStandingMet barMonths loMonths = true ↔ barMonths + loMonths ≥ 120 := by
  unfold tenYearStandingMet scMinAggregateMonths
  simp

theorem s31a_1_ord24_2021_cutoff_routing_legal_officer (appDate : YMD) :
    scCategoryEligible .nonBarristerCap87LegalOfficer appDate =
      decide (s31aOrd24Cutoff.toKey ≤ appDate.toKey) := by
  rfl

theorem s31a_1_other_non_barrister_always_ineligible
    (appDate : YMD) (barMonths loMonths : Nat) (active cjOk : Bool) :
    substantiveScEligible .otherNonBarrister appDate barMonths loMonths active cjOk = false := by
  simp [substantiveScEligible, scCategoryEligible]

theorem s31a_3a_title_restricted_iff_eligible_non_barrister_lo
    (cat : ScApplicantCategory) (appDate : YMD) (barMonths loMonths : Nat) (active cjOk : Bool) :
    scTitleRestrictedToOffice cat appDate barMonths loMonths active cjOk = true ↔
      (substantiveScEligible cat appDate barMonths loMonths active cjOk = true ∧
        cat = .nonBarristerCap87LegalOfficer) := by
  unfold scTitleRestrictedToOffice
  simp [Bool.and_eq_true]

theorem s31a_4_5_honorary_sc_barrister_only_no_precedence
    (cat : ScApplicantCategory) (office : HonoraryScOffice) (distinguished : Bool) :
    (honoraryScEligible cat office distinguished = true → cat = .barrister ∧ office ≠ .none) ∧
    honoraryScConfersPrecedence = false := by
  constructor
  · intro h
    unfold honoraryScEligible at h
    simp only [Bool.and_eq_true, decide_eq_true_eq] at h
    exact ⟨h.1.1, h.1.2⟩
  · rfl

/-! ## Strict Parsers & JSON Helpers -/

private def isAsciiDigit (c : Char) : Bool :=
  '0' ≤ c && c ≤ '9'

private def parseNatStrict (s : String) : Option Nat :=
  if s.isEmpty || !(s.all isAsciiDigit) then none else s.toNat?

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  match parseNatStrict s with
  | some n =>
    if lo ≤ n && n ≤ hi then .ok n
    else .error s!"{field} out of bounds [{lo}, {hi}]: {s}"
  | none => .error s!"Invalid integer for {field}: {s}"

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseIsoStrict (field s : String) (minD maxD : YMD) : Except String YMD :=
  if s.length != 10 then
    .error s!"Invalid strict ISO date for {field}: {s}"
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
          yStr.all isAsciiDigit && mStr.all isAsciiDigit && dStr.all isAsciiDigit then
        match yStr.toNat?, mStr.toNat?, dStr.toNat? with
        | some y, some m, some d =>
          let maxDay := daysInMonth y m
          if 1900 ≤ y && y ≤ 2100 && 1 ≤ m && m ≤ 12 && 1 ≤ d && d ≤ maxDay then
            let ymd : YMD := { year := y, month := m, day := d }
            if minD.toKey ≤ ymd.toKey && ymd.toKey ≤ maxD.toKey then .ok ymd
            else .error s!"{field} out of range [{minD.toISO}, {maxD.toISO}]: {s}"
          else
            .error s!"Invalid calendar date for {field}: {s}"
        | _, _, _ => .error s!"Invalid numeric date for {field}: {s}"
      else
        .error s!"Invalid strict ISO date format for {field}: {s}"
    | _ => .error s!"Invalid strict ISO date for {field}: {s}"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jStrList (xs : List String) : String :=
  jArr (xs.map jStr)

private def parseScCategory (s : String) : Except String ScApplicantCategory :=
  match s with
  | "barrister" => .ok .barrister
  | "non_barrister_cap87_legal_officer" => .ok .nonBarristerCap87LegalOfficer
  | "other_non_barrister" => .ok .otherNonBarrister
  | _ => .error s!"Invalid applicant_category: {s}"

private def parseHonoraryOffice (s : String) : Except String HonoraryScOffice :=
  match s with
  | "hk_university_law_faculty" => .ok .hkUniversityLawFaculty
  | "legal_aid_directorate" => .ok .legalAidDirectorate
  | "official_receiver_cap6" => .ok .officialReceiverCap6
  | "intellectual_property_cap412" => .ok .intellectualPropertyCap412
  | "none" => .ok .none
  | _ => .error s!"Invalid honorary_qualifying_office: {s}"

/-! ## CLI Command Dispatcher -/

private def evalAdmissionCli (args : List String) : Except String String :=
  match args with
  | "ad_hoc_overseas" :: [appStr, activeSolStr, equivStr, advStr, nsStr, noticeStr, certStr] => do
    let appDate ← parseIsoStrict "application_date" appStr cap159acEffectiveCutoff lastAllowedDate
    let activeSol ← parseBoolStrict "currently_practising_as_hk_solicitor" activeSolStr
    let equiv ← parseBoolStrict "equivalent_overseas_advocacy_qualification" equivStr
    let adv ← parseBoolStrict "substantial_court_advocacy_experience" advStr
    let nsCase ← parseBoolStrict "case_concerns_national_security" nsStr
    let ceNotice ← parseBoolStrict "ce_notice_of_permission_to_proceed" noticeStr
    let ceCert ← parseBoolStrict "ce_art47_certificate_granted" certStr
    let nsInForce := nsAdHocRegimeInForce appDate
    let nsGateApplies := nsInForce && nsCase
    let nsGateSat := (!nsGateApplies) || (ceNotice && ceCert)
    let eligible := adHocAdmissionEligible appDate activeSol equiv adv nsCase ceNotice ceCert
    let noticeDays := motionNoticeDays .adHocOverseas appDate
    let earliest := (addDays appDate noticeDays).toISO
    let regime :=
      if nsGateApplies then "cap159_s27_4_ad_hoc_ns_s27b_post_2023_05_12"
      else if nsInForce then "cap159_s27_4_ad_hoc_post_2023_05_12"
      else "cap159_s27_4_ad_hoc_pre_2023_05_12"
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "admission_eligibility"),
      ("admission_route", jStr "ad_hoc_overseas"),
      ("regime_applied", jStr regime),
      ("application_date", jStr appDate.toISO),
      ("currently_practising_as_hk_solicitor", jBool activeSol),
      ("s27_2a_not_practising_solicitor_met", jBool (!activeSol)),
      ("s27_2b_hk_connection_required", jBool false),
      ("s27_2b_hk_connection_met", jOptBool none),
      ("effective_approved_pupillage_months", jOptNat none),
      ("required_pre_admission_pupillage_months", jOptNat none),
      ("pre_admission_pupillage_met", jOptBool none),
      ("route_qualification_met", jBool (equiv && adv)),
      ("roll_of_solicitors_removal_required_s27_3", jBool false),
      ("deemed_removed_from_roll_on_case_completion_s29_2b", jBool true),
      ("bqe_papers_required", jOptNat none),
      ("bqe_resit_all_afresh_required", jOptBool none),
      ("bqe_partial_resit_permitted", jOptBool none),
      ("ns_s27b_cutoff_date", jStr s27bOrd7Cutoff.toISO),
      ("ns_s27b_regime_in_force", jBool nsInForce),
      ("ns_gate_applies", jBool nsGateApplies),
      ("ns_gate_satisfied", jBool nsGateSat),
      ("cert_qualification_validity_months", jOptNat none),
      ("cert_extension_lead_months", jOptNat none),
      ("motion_hearing_min_notice_days", jNat noticeDays),
      ("earliest_motion_hearing_date", jStr earliest),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList admissionTheorems),
      ("statutory_citation", jStr "Cap. 159 ss. 27(2)(a), 27(4), 27(4A), 27AA, 27B-27D, 29(2B) (Ord. No. 7 of 2023 eff. 2023-05-12; old s. 27A repealed by Ord. No. 42 of 2000 s. 8) & Cap. 159AA s. 2(2)(b),(4)")
    ]
  | "pcll" :: [appStr, activeSolStr, compPupStr, cjRedStr, consecStr, ordStr, presStr, minDaysStr, pcllStr] => do
    let appDate ← parseIsoStrict "application_date" appStr cap159acEffectiveCutoff lastAllowedDate
    let activeSol ← parseBoolStrict "currently_practising_as_hk_solicitor" activeSolStr
    let compPup ← parseNatBounded "completed_approved_pupillage_months" compPupStr 0 60
    let cjRed ← parseNatBounded "cj_pupillage_reduction_months" cjRedStr 0 12
    let consecM ← parseNatBounded "hk_consecutive_residence_months" consecStr 0 600
    let ordY ← parseNatBounded "hk_ordinary_residence_years" ordStr 0 100
    let presY ← parseNatBounded "hk_180d_presence_years_in_last_10" presStr 0 10
    let minDays ← parseNatBounded "hk_min_days_per_qualifying_year" minDaysStr 0 366
    let holdsPcll ← parseBoolStrict "holds_pcll" pcllStr
    let effPup := requiredTotalPupillageMonths cjRed
    let reqPre := requiredPreAdmissionMonths cjRed
    let preMet := decide (compPup ≥ reqPre)
    let hkConn := satisfiesHkConnection consecM ordY presY minDays
    let eligible := generalAdmissionEligible activeSol hkConn preMet holdsPcll
    let noticeDays := motionNoticeDays .pcll appDate
    let earliest := (addDays appDate noticeDays).toISO
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "admission_eligibility"),
      ("admission_route", jStr "pcll"),
      ("regime_applied", jStr "cap159ac_general_admission_pcll"),
      ("application_date", jStr appDate.toISO),
      ("currently_practising_as_hk_solicitor", jBool activeSol),
      ("s27_2a_not_practising_solicitor_met", jBool (!activeSol)),
      ("s27_2b_hk_connection_required", jBool true),
      ("s27_2b_hk_connection_met", jOptBool (some hkConn)),
      ("effective_approved_pupillage_months", jOptNat (some effPup)),
      ("required_pre_admission_pupillage_months", jOptNat (some reqPre)),
      ("pre_admission_pupillage_met", jOptBool (some preMet)),
      ("route_qualification_met", jBool holdsPcll),
      ("roll_of_solicitors_removal_required_s27_3", jBool false),
      ("deemed_removed_from_roll_on_case_completion_s29_2b", jBool false),
      ("bqe_papers_required", jOptNat none),
      ("bqe_resit_all_afresh_required", jOptBool none),
      ("bqe_partial_resit_permitted", jOptBool none),
      ("ns_s27b_cutoff_date", jStr s27bOrd7Cutoff.toISO),
      ("ns_s27b_regime_in_force", jBool (nsAdHocRegimeInForce appDate)),
      ("ns_gate_applies", jBool false),
      ("ns_gate_satisfied", jBool true),
      ("cert_qualification_validity_months", jOptNat (some certQualValidityMonths)),
      ("cert_extension_lead_months", jOptNat (some certQualExtLeadMonths)),
      ("motion_hearing_min_notice_days", jNat noticeDays),
      ("earliest_motion_hearing_date", jStr earliest),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList admissionTheorems),
      ("statutory_citation", jStr "Cap. 159 s. 27(1)-(2), Cap. 159AC ss. 4(1)(a), 4(3), 8(4)-(6), 16(1) & Cap. 159AA s. 2(2)(a),(3) (L.N. 168 of 2005 eff. 2005-12-09)")
    ]
  | "hk_solicitor_transfer" :: [appStr, activeSolStr, compPupStr, cjRedStr, consecStr, ordStr, presStr, minDaysStr, admMStr, actMStr, gapMStr] => do
    let appDate ← parseIsoStrict "application_date" appStr cap159acEffectiveCutoff lastAllowedDate
    let activeSol ← parseBoolStrict "currently_practising_as_hk_solicitor" activeSolStr
    let compPup ← parseNatBounded "completed_approved_pupillage_months" compPupStr 0 60
    let cjRed ← parseNatBounded "cj_pupillage_reduction_months" cjRedStr 0 12
    let consecM ← parseNatBounded "hk_consecutive_residence_months" consecStr 0 600
    let ordY ← parseNatBounded "hk_ordinary_residence_years" ordStr 0 100
    let presY ← parseNatBounded "hk_180d_presence_years_in_last_10" presStr 0 10
    let minDays ← parseNatBounded "hk_min_days_per_qualifying_year" minDaysStr 0 366
    let admM ← parseNatBounded "hk_solicitor_admitted_months" admMStr 0 600
    let actM ← parseNatBounded "hk_solicitor_active_practice_or_doj_months" actMStr 0 600
    let gapM ← parseNatBounded "months_since_last_solicitor_practice_or_doj" gapMStr 0 120
    if actM + gapM > admM then
      throw "hk_solicitor_active_practice_or_doj_months + months_since_last_solicitor_practice_or_doj cannot exceed hk_solicitor_admitted_months"
    let effPup := requiredTotalPupillageMonths cjRed
    let reqPre := requiredPreAdmissionMonths cjRed
    let preMet := decide (compPup ≥ reqPre)
    let hkConn := satisfiesHkConnection consecM ordY presY minDays
    let routeQual := solicitorTransferQualified admM actM gapM
    let eligible := generalAdmissionEligible activeSol hkConn preMet routeQual
    let noticeDays := motionNoticeDays .hkSolicitorTransfer appDate
    let earliest := (addDays appDate noticeDays).toISO
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "admission_eligibility"),
      ("admission_route", jStr "hk_solicitor_transfer"),
      ("regime_applied", jStr "cap159ac_general_admission_hk_solicitor_transfer"),
      ("application_date", jStr appDate.toISO),
      ("currently_practising_as_hk_solicitor", jBool activeSol),
      ("s27_2a_not_practising_solicitor_met", jBool (!activeSol)),
      ("s27_2b_hk_connection_required", jBool true),
      ("s27_2b_hk_connection_met", jOptBool (some hkConn)),
      ("effective_approved_pupillage_months", jOptNat (some effPup)),
      ("required_pre_admission_pupillage_months", jOptNat (some reqPre)),
      ("pre_admission_pupillage_met", jOptBool (some preMet)),
      ("route_qualification_met", jBool routeQual),
      ("roll_of_solicitors_removal_required_s27_3", jBool true),
      ("deemed_removed_from_roll_on_case_completion_s29_2b", jBool false),
      ("bqe_papers_required", jOptNat none),
      ("bqe_resit_all_afresh_required", jOptBool none),
      ("bqe_partial_resit_permitted", jOptBool none),
      ("ns_s27b_cutoff_date", jStr s27bOrd7Cutoff.toISO),
      ("ns_s27b_regime_in_force", jBool (nsAdHocRegimeInForce appDate)),
      ("ns_gate_applies", jBool false),
      ("ns_gate_satisfied", jBool true),
      ("cert_qualification_validity_months", jOptNat (some certQualValidityMonths)),
      ("cert_extension_lead_months", jOptNat (some certQualExtLeadMonths)),
      ("motion_hearing_min_notice_days", jNat noticeDays),
      ("earliest_motion_hearing_date", jStr earliest),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList admissionTheorems),
      ("statutory_citation", jStr "Cap. 159 s. 27(1)-(3), Cap. 159AC ss. 4(1)(b), 4(3), 8(4)-(6), 16(1) & Cap. 159AA s. 2(2)(a),(3) (L.N. 168 of 2005 eff. 2005-12-09)")
    ]
  | "overseas_lawyer" :: [appStr, activeSolStr, compPupStr, cjRedStr, consecStr, ordStr, presStr, minDaysStr, validCertStr, osMStr, goodStr, exStr, passStr, failStr, elapStr] => do
    let appDate ← parseIsoStrict "application_date" appStr cap159acEffectiveCutoff lastAllowedDate
    let activeSol ← parseBoolStrict "currently_practising_as_hk_solicitor" activeSolStr
    let compPup ← parseNatBounded "completed_approved_pupillage_months" compPupStr 0 60
    let cjRed ← parseNatBounded "cj_pupillage_reduction_months" cjRedStr 0 12
    let consecM ← parseNatBounded "hk_consecutive_residence_months" consecStr 0 600
    let ordY ← parseNatBounded "hk_ordinary_residence_years" ordStr 0 100
    let presY ← parseNatBounded "hk_180d_presence_years_in_last_10" presStr 0 10
    let minDays ← parseNatBounded "hk_min_days_per_qualifying_year" minDaysStr 0 366
    let validCert ← parseBoolStrict "valid_overseas_admission_certificate" validCertStr
    let osM ← parseNatBounded "overseas_practice_months" osMStr 0 600
    let goodSt ← parseBoolStrict "overseas_good_standing" goodStr
    let exempt ← parseNatBounded "bqe_exempt_papers" exStr 0 bqeTotalPapers
    let passed ← parseNatBounded "bqe_passed_papers" passStr 0 bqeTotalPapers
    if passed + exempt > bqeTotalPapers then
      throw s!"bqe_passed_papers + bqe_exempt_papers cannot exceed {bqeTotalPapers}"
    let papersReq := bqePapersRequired exempt
    let failed ← parseNatBounded "bqe_failed_papers_in_single_sitting" failStr 0 bqeTotalPapers
    if failed > papersReq then
      throw s!"bqe_failed_papers_in_single_sitting ({failed}) cannot exceed non-exempt BQE papers required ({papersReq})"
    let elapsed ← parseNatBounded "bqe_elapsed_months_since_first_sitting" elapStr 0 120
    let effPup := requiredTotalPupillageMonths cjRed
    let reqPre := requiredPreAdmissionMonths cjRed
    let preMet := decide (compPup ≥ reqPre)
    let hkConn := satisfiesHkConnection consecM ordY presY minDays
    let bqeAfresh := bqeResitAfreshRequired exempt failed elapsed
    let bqePartial :=
      if papersReq == 0 then false
      else (!(decide (passed = papersReq))) && (!bqeAfresh)
    let bqeSat := bqeSatisfied exempt passed failed elapsed
    let routeQual := validCert && decide (osM ≥ overseasMinPracticeMonths) && goodSt && bqeSat
    let eligible := generalAdmissionEligible activeSol hkConn preMet routeQual
    let noticeDays := motionNoticeDays .overseasLawyer appDate
    let earliest := (addDays appDate noticeDays).toISO
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "admission_eligibility"),
      ("admission_route", jStr "overseas_lawyer"),
      ("regime_applied", jStr "cap159ac_general_admission_overseas_lawyer"),
      ("application_date", jStr appDate.toISO),
      ("currently_practising_as_hk_solicitor", jBool activeSol),
      ("s27_2a_not_practising_solicitor_met", jBool (!activeSol)),
      ("s27_2b_hk_connection_required", jBool true),
      ("s27_2b_hk_connection_met", jOptBool (some hkConn)),
      ("effective_approved_pupillage_months", jOptNat (some effPup)),
      ("required_pre_admission_pupillage_months", jOptNat (some reqPre)),
      ("pre_admission_pupillage_met", jOptBool (some preMet)),
      ("route_qualification_met", jBool routeQual),
      ("roll_of_solicitors_removal_required_s27_3", jBool false),
      ("deemed_removed_from_roll_on_case_completion_s29_2b", jBool false),
      ("bqe_papers_required", jOptNat (some papersReq)),
      ("bqe_resit_all_afresh_required", jOptBool (some bqeAfresh)),
      ("bqe_partial_resit_permitted", jOptBool (some bqePartial)),
      ("ns_s27b_cutoff_date", jStr s27bOrd7Cutoff.toISO),
      ("ns_s27b_regime_in_force", jBool (nsAdHocRegimeInForce appDate)),
      ("ns_gate_applies", jBool false),
      ("ns_gate_satisfied", jBool true),
      ("cert_qualification_validity_months", jOptNat (some certQualValidityMonths)),
      ("cert_extension_lead_months", jOptNat (some certQualExtLeadMonths)),
      ("motion_hearing_min_notice_days", jNat noticeDays),
      ("earliest_motion_hearing_date", jStr earliest),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList admissionTheorems),
      ("statutory_citation", jStr "Cap. 159 s. 27(1)-(2), Cap. 159AC ss. 4(1)(c), 4(2)-(5), 5, 7, 8(4)-(6), 16(1) & Cap. 159AA s. 2(2)(a),(3) (L.N. 168 of 2005 eff. 2005-12-09)")
    ]
  | _ => .error "Unsupported route or wrong argument count for admission_eligibility"

private def evalPupillageCli (args : List String) : Except String String :=
  match args with
  | [trackStr, appStr, startStr, certStr, pmAppStr, pmStandStr, chStr, dojStr, ladStr, marStr, marAppStr, cjRedStr, disqStr, certsStr, scStr, minMStr, civStr, crimStr, feeStr, honStr, intakeExStr] => do
    let track ← match trackStr with
      | "private_chambers" => .ok PupillageTrack.privateChambers
      | "doj_combined" => .ok PupillageTrack.dojCombined
      | _ => .error s!"Invalid pupillage_track: {trackStr}"
    let appDate ← parseIsoStrict "application_date" appStr cap159acEffectiveCutoff lastAllowedDate
    let startDate ← parseIsoStrict "pupillage_start_date" startStr cap159acEffectiveCutoff lastAllowedDate
    if startDate.toKey < appDate.toKey then
      throw "pupillage_start_date cannot precede application_date"
    let holdsCert ← parseBoolStrict "holds_valid_pupillage_eligibility_cert" certStr
    let pmApp ← parseBoolStrict "bar_council_approved_pupil_master" pmAppStr
    let pmStand ← parseNatBounded "pupil_master_standing_months" pmStandStr 0 600
    let chM ← parseNatBounded "chambers_months" chStr 0 60
    let dojM ← parseNatBounded "doj_months" dojStr 0 60
    let ladM ← parseNatBounded "lad_secondment_months" ladStr 0 60
    if track == .privateChambers && (dojM > 0 || ladM > 0) then
      throw "doj_months and lad_secondment_months are only applicable to doj_combined"
    if ladM > dojM then
      throw "lad_secondment_months cannot exceed doj_months"
    let marM ← parseNatBounded "judges_marshall_months" marStr 0 12
    let marApp ← parseBoolStrict "marshall_bar_council_approved" marAppStr
    let cjRed ← parseNatBounded "cj_pupillage_reduction_months" cjRedStr 0 12
    let s14Disq ← parseBoolStrict "s14_disqualified" disqStr
    let pmCerts ← parseBoolStrict "pupil_master_certificates_obtained" certsStr
    let scM ← parseNatBounded "senior_counsel_pupillage_months" scStr 0 12
    if scM > chM then
      throw "senior_counsel_pupillage_months cannot exceed chambers_months"
    let minMM ← parseNatBounded "min_single_master_months" minMStr 0 12
    if minMM > chM then
      throw "min_single_master_months cannot exceed chambers_months"
    let totalRawM := chM + dojM + marM
    let civM ← parseNatBounded "civil_work_months" civStr 0 12
    let crimM ← parseNatBounded "criminal_work_months" crimStr 0 12
    if civM + crimM > totalRawM then
      throw "civil_work_months + criminal_work_months cannot exceed total pupillage months"
    let feeCents ← parseNatBounded "pupillage_fee_charged_cents" feeStr 0 100000000
    let honCents ← parseNatBounded "monthly_honorarium_cents" honStr 0 100000000
    let intakeEx ← parseBoolStrict "bar_council_intake_exemption" intakeExStr

    let leadDays := toDayNum startDate - toDayNum appDate
    let noticeMet := s11NoticeMet appDate startDate
    let earliestStart := (addDays appDate s11MinLeadDays).toISO
    let effRed := effectiveCjReduction cjRed
    let redCapped := decide (cjRed > s16MaxReductionMonths)
    let reqTotal := requiredTotalPupillageMonths cjRed
    let pmStandMet := decide (pmStand ≥ pupilMasterMinStandingMonths)
    let qCh := qualifyingChambersMonths holdsCert pmApp pmStand chM
    let qMar := if holdsCert then creditedMarshallMonths marM marApp else 0
    let qDoj := match track with
      | .dojCombined => if holdsCert then creditedDojMonths dojM ladM else 0
      | .privateChambers => 0
    let excessLad := match track with
      | .dojCombined => ladM - min ladM ladMaxSecondmentMonths
      | .privateChambers => 0
    let creditedTotal := creditedStatutoryMonths track holdsCert pmApp pmStand chM dojM ladM marApp marM
    let trackStructMet := match track with
      | .privateChambers => decide (creditedTotal ≥ reqTotal)
      | .dojCombined =>
        if effRed > 0 then decide (creditedTotal ≥ reqTotal)
        else dojCombinedStructureMet qCh qDoj qMar
    let statCompliant := holdsCert && pmApp && pmStandMet && noticeMet && (!s14Disq) && pmCerts && trackStructMet

    let intakeApplies := hkbaIntakeRuleApplies startDate
    let intakeStd := isStandardHkbaIntake startDate
    let intakeOk := (!intakeApplies) || intakeStd || intakeEx
    let honApplies := hkbaHonorariumApplies track startDate
    let honShortfall := hkbaHonorariumShortfall track startDate honCents
    let honOk := (!honApplies) || decide (honCents ≥ hkbaMinHonorariumCents)
    let scOk := decide (scM ≤ hkbaMaxScPupillageMonths)
    let singleOk := decide (minMM ≥ hkbaMinSingleMasterMonths)
    let civCrimOk :=
      if reqTotal < hkbaMinCivilMonths + hkbaMinCriminalMonths then
        true
      else
        decide (civM ≥ hkbaMinCivilMonths) && decide (crimM ≥ hkbaMinCriminalMonths)
    let zeroFeeOk := decide (feeCents ≤ hkbaMaxPupillageFeeCents)
    let hkbaCompliant := scOk && singleOk && civCrimOk && zeroFeeOk && honOk && intakeOk
    let discStepdown := pupillageDiscretionaryStepdown cjRed startDate intakeEx
    let tier := pupillageVerificationTier cjRed startDate intakeEx
    let thms := if discStepdown then [] else pupillageTheorems
    let regime := s!"cap159ac_pupillage_{track.toSlug}" ++ (if discStepdown then "_discretionary_stepdown" else "")

    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "pupillage_compliance"),
      ("pupillage_track", jStr track.toSlug),
      ("regime_applied", jStr regime),
      ("application_date", jStr appDate.toISO),
      ("pupillage_start_date", jStr startDate.toISO),
      ("application_lead_days", jNat leadDays),
      ("s11_min_lead_days", jNat s11MinLeadDays),
      ("s11_three_week_notice_met", jBool noticeMet),
      ("earliest_compliant_start_date", jStr earliestStart),
      ("holds_valid_pupillage_eligibility_cert", jBool holdsCert),
      ("bar_council_approved_pupil_master", jBool pmApp),
      ("pupil_master_min_standing_months", jNat pupilMasterMinStandingMonths),
      ("pupil_master_standing_met", jBool pmStandMet),
      ("effective_cj_reduction_months", jNat effRed),
      ("reduction_capped_by_s16_3m_floor", jBool redCapped),
      ("required_total_pupillage_months", jNat reqTotal),
      ("qualifying_chambers_months", jNat qCh),
      ("credited_doj_months", jNat qDoj),
      ("excess_lad_secondment_months", jNat excessLad),
      ("credited_marshall_months", jNat qMar),
      ("credited_statutory_months", jNat creditedTotal),
      ("track_structure_met", jBool trackStructMet),
      ("s14_disqualified", jBool s14Disq),
      ("pupil_master_certificates_obtained", jBool pmCerts),
      ("s12_cert_validity_months", jNat s12CertValidityMonths),
      ("s12_cert_extension_lead_months", jNat s12CertExtLeadMonths),
      ("s14_15_17_notification_days", jNat s14NotificationDays),
      ("s18_review_and_appeal_window_months", jNat s18ReviewWindowMonths),
      ("statutory_pupillage_compliant", jBool statCompliant),
      ("hkba_honorarium_effective_date", jStr hkbaHonorariumCutoff.toISO),
      ("hkba_honorarium_mandate_applies", jBool honApplies),
      ("hkba_min_monthly_honorarium_cents", jNat hkbaMinHonorariumCents),
      ("hkba_honorarium_shortfall_cents", jNat honShortfall),
      ("hkba_honorarium_compliant", jBool honOk),
      ("hkba_sc_cap_compliant", jBool scOk),
      ("hkba_single_master_3m_compliant", jBool singleOk),
      ("hkba_civil_criminal_balance_compliant", jBool civCrimOk),
      ("hkba_zero_pupillage_fee_compliant", jBool zeroFeeOk),
      ("hkba_intake_rule_applies", jBool intakeApplies),
      ("starts_on_standard_hkba_intake_date", jBool intakeStd),
      ("bar_council_intake_exemption", jBool intakeEx),
      ("hkba_intake_date_compliant", jBool intakeOk),
      ("hkba_code_guidelines_compliant", jBool hkbaCompliant),
      ("overall_compliant", jBool (statCompliant && hkbaCompliant)),
      ("stepped_down_for_discretionary_exception", jBool discStepdown),
      ("verification_tier", jStr tier.toSlug),
      ("lean_theorems", jStrList thms),
      ("statutory_citation", jStr "Cap. 159AC ss. 9-18 (L.N. 92 of 2003 eff. 2003-03-28); non-statutory guidance: Non-statutory HKBA Code Ch. 11 guidelines (not Cap. 159AC text); para. 11.9A HK$6,000/m honorarium from 2019-09-01 excludes DoJ pupil masters.")
    ]
  | _ => .error "Expected 21 arguments for pupillage_compliance"

private def evalPcCli (args : List String) : Except String String :=
  match args with
  | "full_practice" :: [appStr, admStr, subStr, piiStr, suspStr, solStr, nextStr, compStr, cjRedStr, alePtsStr, aleExStr, isEmpStr] => do
    let appDate ← parseIsoStrict "application_date" appStr cap159acEffectiveCutoff lastAllowedDate
    let admitted ← parseBoolStrict "admitted_as_barrister" admStr
    let subPaid ← parseBoolStrict "membership_subscription_paid_or_exempt" subStr
    let piiPaid ← parseBoolStrict "pii_master_policy_paid_or_exempt" piiStr
    let suspended ← parseBoolStrict "suspended_under_s37" suspStr
    let onSol ← parseBoolStrict "on_roll_of_solicitors" solStr
    let nextYr ← parseBoolStrict "for_next_calendar_year" nextStr
    let compPup ← parseNatBounded "completed_approved_pupillage_months" compStr 0 60
    let cjRed ← parseNatBounded "cj_pupillage_reduction_months" cjRedStr 0 12
    let alePts ← parseNatBounded "ale_points_earned" alePtsStr 0 100
    let aleEx ← parseBoolStrict "ale_exempted_by_bar_council" aleExStr
    let isEmp ← parseBoolStrict "is_employed_barrister" isEmpStr
    let expYear := appDate.year + (if nextYr then 1 else 0)
    let expDate := s!"{expYear}-12-31"
    let reqFull := requiredTotalPupillageMonths cjRed
    let aleRem := if aleEx then 0 else aleRequiredPoints - alePts
    let aleMet := aleEx || decide (alePts ≥ aleRequiredPoints)
    let eligible := fullPracticeEligible admitted (subPaid && piiPaid) suspended onSol isEmp compPup cjRed alePts aleEx
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "practising_certificate"),
      ("certificate_type", jStr "full_practice"),
      ("regime_applied", jStr "cap159_s30_s31_1_full_practice"),
      ("application_date", jStr appDate.toISO),
      ("certificate_expiry_date", jStr expDate),
      ("application_form", jStr "Form 1"),
      ("certificate_form", jStr "Form 2"),
      ("required_full_pupillage_months", jOptNat (some reqFull)),
      ("limited_practice_min_pupillage_months", jOptNat (some limitedPracticeMinPupillageMonths)),
      ("limited_practice_window_active", jBool false),
      ("ready_for_full_practice_instead", jBool false),
      ("ale_required_points", jOptNat (some aleRequiredPoints)),
      ("ale_required_at_this_stage", jBool true),
      ("ale_points_remaining", jOptNat (some aleRem)),
      ("ale_satisfied", jOptBool (some aleMet)),
      ("pii_exempt_under_s31c_3", jBool false),
      ("direct_brief_opinion_only_s31c_5", jBool false),
      ("ns_s31_1ba_applies", jBool false),
      ("ns_cert_satisfied", jBool true),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList pcTheorems),
      ("statutory_citation", jStr "Cap. 159 ss. 30(1),(3), 31(1)(a),(b),(d)-(f), Cap. 159AB ss. 4, 7-8, Cap. 159AC ss. 9-10, 16 & Cap. 159K rr. 2(1)(a), 3(1)")
    ]
  | "limited_practice" :: [appStr, admStr, subStr, piiStr, suspStr, solStr, nextStr, compStr, cjRedStr, alePtsStr, aleExStr, isEmpStr, consentStr] => do
    let appDate ← parseIsoStrict "application_date" appStr cap159acEffectiveCutoff lastAllowedDate
    let admitted ← parseBoolStrict "admitted_as_barrister" admStr
    let subPaid ← parseBoolStrict "membership_subscription_paid_or_exempt" subStr
    let piiPaid ← parseBoolStrict "pii_master_policy_paid_or_exempt" piiStr
    let suspended ← parseBoolStrict "suspended_under_s37" suspStr
    let onSol ← parseBoolStrict "on_roll_of_solicitors" solStr
    let nextYr ← parseBoolStrict "for_next_calendar_year" nextStr
    let compPup ← parseNatBounded "completed_approved_pupillage_months" compStr 0 60
    let cjRed ← parseNatBounded "cj_pupillage_reduction_months" cjRedStr 0 12
    let alePts ← parseNatBounded "ale_points_earned" alePtsStr 0 100
    let aleEx ← parseBoolStrict "ale_exempted_by_bar_council" aleExStr
    let isEmp ← parseBoolStrict "is_employed_barrister" isEmpStr
    let consent ← parseBoolStrict "has_pupil_master_consent" consentStr
    let expYear := appDate.year + (if nextYr then 1 else 0)
    let expDate := s!"{expYear}-12-31"
    let reqFull := requiredTotalPupillageMonths cjRed
    let winAct := limitedPracticeWindowActive compPup cjRed
    let readyFull := decide (compPup ≥ reqFull)
    let aleRem := if aleEx then 0 else aleRequiredPoints - alePts
    let aleMet := aleEx || decide (alePts ≥ aleRequiredPoints)
    let eligible := limitedPracticeEligible admitted (subPaid && piiPaid) suspended onSol isEmp consent compPup cjRed
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "practising_certificate"),
      ("certificate_type", jStr "limited_practice"),
      ("regime_applied", jStr "cap159_s30_s31_2_limited_practice"),
      ("application_date", jStr appDate.toISO),
      ("certificate_expiry_date", jStr expDate),
      ("application_form", jStr "Form 1A"),
      ("certificate_form", jStr "Form 3"),
      ("required_full_pupillage_months", jOptNat (some reqFull)),
      ("limited_practice_min_pupillage_months", jOptNat (some limitedPracticeMinPupillageMonths)),
      ("limited_practice_window_active", jBool winAct),
      ("ready_for_full_practice_instead", jBool readyFull),
      ("ale_required_points", jOptNat (some aleRequiredPoints)),
      ("ale_required_at_this_stage", jBool false),
      ("ale_points_remaining", jOptNat (some aleRem)),
      ("ale_satisfied", jOptBool (some aleMet)),
      ("pii_exempt_under_s31c_3", jBool false),
      ("direct_brief_opinion_only_s31c_5", jBool false),
      ("ns_s31_1ba_applies", jBool false),
      ("ns_cert_satisfied", jBool true),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList pcTheorems),
      ("statutory_citation", jStr "Cap. 159 ss. 30(1),(3), 31(1)(d)-(f), 31(2), Cap. 159AB ss. 4(2), 7(1), Cap. 159AC ss. 9-10, 16 & Cap. 159K rr. 2(1)(b), 3(2)")
    ]
  | "ad_hoc_case" :: [appStr, admStr, subStr, piiStr, suspStr, solStr, nextStr, nsStr, ceEffStr] => do
    let appDate ← parseIsoStrict "application_date" appStr cap159acEffectiveCutoff lastAllowedDate
    let admitted ← parseBoolStrict "admitted_as_barrister" admStr
    let subPaid ← parseBoolStrict "membership_subscription_paid_or_exempt" subStr
    let piiPaid ← parseBoolStrict "pii_master_policy_paid_or_exempt" piiStr
    let suspended ← parseBoolStrict "suspended_under_s37" suspStr
    let onSol ← parseBoolStrict "on_roll_of_solicitors" solStr
    let nextYr ← parseBoolStrict "for_next_calendar_year" nextStr
    let nsCase ← parseBoolStrict "case_concerns_national_security" nsStr
    let ceEff ← parseBoolStrict "ce_art47_certificate_in_effect" ceEffStr
    let expYear := appDate.year + (if nextYr then 1 else 0)
    let expDate := s!"{expYear}-12-31"
    let nsApplies := nsAdHocRegimeInForce appDate && nsCase
    let nsOk := (!nsApplies) || ceEff
    let eligible := adHocPcEligible appDate admitted (subPaid && piiPaid) suspended onSol nsCase ceEff
    let regime := if nsApplies then "cap159_s30_s31_1ba_ad_hoc_ns" else "cap159_s30_s27_4_ad_hoc"
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "practising_certificate"),
      ("certificate_type", jStr "ad_hoc_case"),
      ("regime_applied", jStr regime),
      ("application_date", jStr appDate.toISO),
      ("certificate_expiry_date", jStr expDate),
      ("application_form", jStr "Form 1B"),
      ("certificate_form", jStr "Form 4"),
      ("required_full_pupillage_months", jOptNat none),
      ("limited_practice_min_pupillage_months", jOptNat none),
      ("limited_practice_window_active", jBool false),
      ("ready_for_full_practice_instead", jBool false),
      ("ale_required_points", jOptNat none),
      ("ale_required_at_this_stage", jBool false),
      ("ale_points_remaining", jOptNat none),
      ("ale_satisfied", jOptBool none),
      ("pii_exempt_under_s31c_3", jBool false),
      ("direct_brief_opinion_only_s31c_5", jBool false),
      ("ns_s31_1ba_applies", jBool nsApplies),
      ("ns_cert_satisfied", jBool nsOk),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList pcTheorems),
      ("statutory_citation", jStr "Cap. 159 ss. 27(4), 30(1),(3),(3A), 31(1)(ba),(d)-(e) (Ord. No. 7 of 2023 eff. 2023-05-12) & Cap. 159K rr. 2(1)(c), 3(3)")
    ]
  | "employed_barrister" :: [appStr, admStr, subStr, suspStr, solStr, nextStr, prevStr, compStr, empMStr] => do
    let appDate ← parseIsoStrict "application_date" appStr cap159acEffectiveCutoff lastAllowedDate
    let admitted ← parseBoolStrict "admitted_as_barrister" admStr
    let subPaid ← parseBoolStrict "membership_subscription_paid_or_exempt" subStr
    let suspended ← parseBoolStrict "suspended_under_s37" suspStr
    let onSol ← parseBoolStrict "on_roll_of_solicitors" solStr
    let nextYr ← parseBoolStrict "for_next_calendar_year" nextStr
    let prevPc ← parseBoolStrict "previously_held_s30_pc" prevStr
    let compPup ← parseBoolStrict "completed_approved_pupillage" compStr
    let empM ← parseNatBounded "employed_barrister_hk_months" empMStr 0 600
    let expYear := appDate.year + (if nextYr then 1 else 0)
    let expDate := s!"{expYear}-12-31"
    let eligible := employedBarristerEligible admitted subPaid suspended onSol prevPc compPup empM
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "practising_certificate"),
      ("certificate_type", jStr "employed_barrister"),
      ("regime_applied", jStr "cap159_s31c_employed_barrister"),
      ("application_date", jStr appDate.toISO),
      ("certificate_expiry_date", jStr expDate),
      ("application_form", jStr "Form 1C"),
      ("certificate_form", jStr "Form 5"),
      ("required_full_pupillage_months", jOptNat none),
      ("limited_practice_min_pupillage_months", jOptNat none),
      ("limited_practice_window_active", jBool false),
      ("ready_for_full_practice_instead", jBool false),
      ("ale_required_points", jOptNat none),
      ("ale_required_at_this_stage", jBool false),
      ("ale_points_remaining", jOptNat none),
      ("ale_satisfied", jOptBool none),
      ("pii_exempt_under_s31c_3", jBool true),
      ("direct_brief_opinion_only_s31c_5", jBool eligible),
      ("ns_s31_1ba_applies", jBool false),
      ("ns_cert_satisfied", jBool true),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList pcTheorems),
      ("statutory_citation", jStr "Cap. 159 ss. 30(1),(3)(a), 31C(1)-(5) (exempt from s. 30(3)(b) PII) & Cap. 159K rr. 2(1A), 3(4)")
    ]
  | _ => .error "Unsupported certificate_type or wrong argument count for practising_certificate"

private def evalSeniorCounselCli (args : List String) : Except String String :=
  match args with
  | "substantive_sc" :: [appStr, catStr, barMStr, loMStr, activeStr, cjOkStr] => do
    let appDate ← parseIsoStrict "appointment_date" appStr s31aBaselineFrom lastAllowedDate
    let cat ← parseScCategory catStr
    let barM ← parseNatBounded "hk_bar_practice_months" barMStr 0 720
    let loM ← parseNatBounded "cap87_legal_officer_advocate_months" loMStr 0 720
    let active ← parseBoolStrict "currently_practising_hk_bar_or_legal_officer_advocate" activeStr
    let cjOk ← parseBoolStrict "cj_ability_standing_knowledge_satisfied" cjOkStr
    let ord24InForce := decide (s31aOrd24Cutoff.toKey ≤ appDate.toKey)
    let catOk := scCategoryEligible cat appDate
    let aggM := barM + loM
    let tenYr := tenYearStandingMet barM loM
    let eligible := substantiveScEligible cat appDate barM loM active cjOk
    let restricted := scTitleRestrictedToOffice cat appDate barM loM active cjOk
    let regime := if ord24InForce then "cap159_s31a_post_2021_09_03_ord24" else "cap159_s31a_pre_2021_09_03_barrister_only"
    let citation :=
      if ord24InForce then
        "Cap. 159 s. 31A(1)-(3A),(6) (as amended by Legal Practitioners (Amendment) Ordinance 2021, Ord. No. 24 of 2021 s. 3, eff. 2021-09-03) & Cap. 87 s. 2"
      else
        "Cap. 159 s. 31A(1)-(3) (pre-2021-09-03 barrister-only regime; Ord. No. 94 of 1997 s. 7)"
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "senior_counsel"),
      ("appointment_kind", jStr "substantive_sc"),
      ("regime_applied", jStr regime),
      ("appointment_date", jStr appDate.toISO),
      ("applicant_category", jStr cat.toSlug),
      ("ord24_2021_effective_date", jStr s31aOrd24Cutoff.toISO),
      ("ord24_2021_in_force", jBool ord24InForce),
      ("category_eligible", jBool catOk),
      ("min_aggregate_standing_years", jNat scMinAggregateYears),
      ("min_aggregate_standing_months", jNat scMinAggregateMonths),
      ("aggregate_qualifying_months", jOptNat (some aggM)),
      ("ten_year_standing_met", jOptBool (some tenYr)),
      ("title_restricted_to_legal_officer_tenure_s31a_3a", jBool restricted),
      ("conveys_court_precedence_and_advocacy_status", jBool eligible),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList seniorCounselTheorems),
      ("statutory_citation", jStr citation)
    ]
  | "honorary_sc" :: [appStr, catStr, offStr, distStr] => do
    let appDate ← parseIsoStrict "appointment_date" appStr s31aBaselineFrom lastAllowedDate
    let cat ← parseScCategory catStr
    let off ← parseHonoraryOffice offStr
    let dist ← parseBoolStrict "distinguished_service_satisfied" distStr
    let ord24InForce := decide (s31aOrd24Cutoff.toKey ≤ appDate.toKey)
    let catOk := decide (cat = .barrister)
    let eligible := honoraryScEligible cat off dist
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "senior_counsel"),
      ("appointment_kind", jStr "honorary_sc"),
      ("regime_applied", jStr "cap159_s31a_4_honorary_sc_barrister_only"),
      ("appointment_date", jStr appDate.toISO),
      ("applicant_category", jStr cat.toSlug),
      ("ord24_2021_effective_date", jStr s31aOrd24Cutoff.toISO),
      ("ord24_2021_in_force", jBool ord24InForce),
      ("category_eligible", jBool catOk),
      ("min_aggregate_standing_years", jNat scMinAggregateYears),
      ("min_aggregate_standing_months", jNat scMinAggregateMonths),
      ("aggregate_qualifying_months", jOptNat none),
      ("ten_year_standing_met", jOptBool none),
      ("title_restricted_to_legal_officer_tenure_s31a_3a", jBool false),
      ("conveys_court_precedence_and_advocacy_status", jBool honoraryScConfersPrecedence),
      ("eligible", jBool eligible),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jStrList seniorCounselTheorems),
      ("statutory_citation", jStr "Cap. 159 s. 31A(4)-(5) (Honorary SC restricted to barristers; confers no right of audience or court precedence)")
    ]
  | _ => .error "Unsupported appointment_kind or wrong argument count for senior_counsel"

private def evalBarristersCli (args : List String) : Except String String :=
  match args with
  | "admission_eligibility" :: rest => evalAdmissionCli rest
  | "pupillage_compliance" :: rest => evalPupillageCli rest
  | "practising_certificate" :: rest => evalPcCli rest
  | "senior_counsel" :: rest => evalSeniorCounselCli rest
  | _ => .error "Usage: hk-rules cap159-barristers <admission_eligibility|pupillage_compliance|practising_certificate|senior_counsel> <args...>"

private def runBarristersCli (args : List String) : IO UInt32 := do
  match evalBarristersCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap159-barristers", runBarristersCli)
]

end HKRules.Rules.Cap159.BarristersPupillageAdmission
