/-
  HKRules.Rules.Cap161.MedicalRegistrationCpd
  Clean-room formalization of the Hong Kong Medical Registration Ordinance (Cap. 161):
  - Mode `special_registration_pathway`: Ord. No. 15 of 2018 (eff. 2018-04-06) s. 14A 3y
    Limited Registration; Ord. No. 37 of 2021 (eff. 2021-10-29) ss. 14C-14F Special
    Registration (Schedule 1A RMQ & Schedule 1B specified institutions), s. 14C(10)(c)
    5-year Limited Registration bridging route, and s. 8(1)(ba) 5-year post-specialist
    Special Registration transition to Full Registration without Licensing Examination;
    Ord. No. 18 of 2026 (eff. 2026-12-18) repealing non-HKPR disparity on s. 14C(10)(a)
    RMQ direct (while retaining HKPR on s. 7A(1)(b)(ii) / s. 14C(10)(b) after withdrawal
    of Bill Clause 11) and adding HKUST to Schedule 1 / Schedule 1B.
  - Mode `cme_cycle_compliance`: 3-year 90-point CME/CPD cycle for MCHK non-specialists
    (30/y annual cert, max 20/y self-study, zero carry-forward, Ord. No. 18 of 2026
    s. 20A(2A)(d) Mandatory CME PC-renewal rollout from 2028-01-01) and HKAM specialists
    (Cap. 161 ss. 20K, 20L, 20N; max 75 passive pts/cycle; zero carry-forward), with
    Issue #142 `covered_until: 2027-12-31` guard and HKAM self-study Tier-1 step-down.
  - Mode `disciplinary_and_appeal`: Cap. 161 s. 21 disciplinary powers (zero statutory
    monetary fine ceiling; no civil compensation power; s. 21(1)(iv) max 36m suspended
    order; Ord. No. 18 of 2026 Medical Tribunal Panel, practice conditions & immediate
    suspension) and s. 26(3)/(3A) 1-month Court of Appeal window (s. 25 service / s. 21(4B)
    review anchor, Cap. 4A O. 3 r. 4 High Court Registry rollover with 1823 holiday
    coverage guard, and s. 26(1B) Secretary for Health standing precondition).
  - Mode `criminal_offence_s28`: Cap. 161 s. 28(1) title misuse (Level 6 HK$100,000 + 3y
    summary only; s. 28(3) inapplicable), s. 28(2)(a) unlicensed practice (Level 6 + 3y
    summary / 5y indictment), s. 28(2)(b) personal injury (HK$200,000 + 3y summary / 7y
    indictment), and s. 28(3) statutory exemptions.

  Pure Lean 4.36.0 formalization with zero external dependencies and exact Nat arithmetic.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap161.MedicalRegistrationCpd

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum isSaturdayDay isSundayDay)

def cap161RuleId : String :=
  "statutes.cap161.medical_registration_cpd_ethics"

def cap161VerificationTier : String :=
  "tier3_lean4_proved"

def cap161TierStepDown : String :=
  "tier1_official_vectors"

def cutoff2018 : YMD := { year := 2018, month := 4, day := 6 }
def cutoff2021 : YMD := { year := 2021, month := 10, day := 29 }
def cutoff2026 : YMD := { year := 2026, month := 12, day := 18 }
def cutoff2028 : YMD := { year := 2028, month := 1, day := 1 }
def cmeCoveredUntilDate : YMD := { year := 2027, month := 12, day := 31 }
def cmeCoveredUntilStr : String := "2027-12-31"

def limitedRegPre2018MaxYears : Nat := 1
def limitedRegPost2018MaxYears : Nat := 3
def specialRegMaxValidityYears : Nat := 3
def limitedRegBridgeMinMonths : Nat := 60
def specialRegPostSpecialistMinMonths : Nat := 60
def maxServiceMonths : Nat := 600

def cmeCycleYears : Nat := 3
def cmeCycleMinPoints : Nat := 90
def mchkAnnualCertMinPoints : Nat := 30
def mchkAnnualSelfStudyCap : Nat := 20
def hkamCyclePassiveCap : Nat := 75
def maxCmePointsPerBucket : Nat := 1000

def s21MonetaryFineCeilingCents : Nat := 0
def s21SuspendedOrderMaxMonths : Nat := 36
def s26AppealWindowMonths : Nat := 1
def maxSuspensionMonths : Nat := 120
def rolloverFuel : Nat := 366

def level6FineCents : Nat := 10000000
def s28InjurySummaryFineCents : Nat := 20000000
def summaryMaxImprisonmentMonths : Nat := 36
def s28IndictmentNoInjuryMonths : Nat := 60
def s28IndictmentInjuryMonths : Nat := 84
def maxFineCents : Nat := 100000000000
def maxImprisonmentMonths : Nat := 1200

def specialRegTheorems : List String := [
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.pre_2021_never_special_or_full_reg_eligible",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.limited_reg_validity_jumps_1y_to_3y_at_2018",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.non_specified_institution_never_special_reg_eligible",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.hkust_specified_institution_only_from_2026_12_18",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.non_hkpr_non_specialist_rmq_blocked_under_2021_allowed_from_2026",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s14c_10_b_retains_hkpr_after_2026",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.limited_reg_bridge_requires_60_months_and_specialist_cme",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.full_reg_s8_1_ba_requires_60_post_specialist_months_independent_of_pre_months"
]

def cmeTheorems : List String := [
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.cme_prior_cycle_excess_never_changes_countable_points",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.mchk_self_study_capped_at_20_per_year",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.hkam_passive_capped_at_75_per_cycle",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.cme_shortfall_conservation_and_monotonicity",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.non_specialist_pc_renewal_mandatory_from_2028_unless_first_time",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.hkam_positive_self_study_or_post_2027_steps_down_tier1"
]

def disciplinaryTheorems : List String := [
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s21_monetary_fine_always_ultra_vires",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s21_suspended_order_capped_at_36_months",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.ord18_2026_orders_only_available_from_2026_12_18",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s26_secretary_for_health_standing_requires_2026_and_council_finding",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s26_appeal_deadline_monotone_after_order",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s26_registry_rollover_never_earlier_and_avoids_weekend",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s26_holiday_coverage_stepdown_honesty"
]

def offenceTheorems : List String := [
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_1_title_misuse_never_exempt_and_summary_only",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_2_exempt_practitioner_zero_liability",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_2_injury_strictly_dominates_non_injury_ceilings",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_sentence_excess_conservation",
  "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_summary_fine_never_exceeds_200k_ceiling"
]

def hkamSelfStudyStepdownNote : String :=
  "Constituent HKAM College self-study sub-caps vary by College and are not parameterized; " ++
  "verification_tier stepped down to tier1_official_vectors."

def scopeSpecialReg : String :=
  "Cap. 161 ss. 7A(1)(b)(ii), 8(1)(ba), 14A, 14C-14F & Schedules 1, 1A & 1B across Ord. No. 15 of 2018 " ++
  "(eff. 2018-04-06), Ord. No. 37 of 2021 (eff. 2021-10-29), and Ord. No. 18 of 2026 (eff. 2026-12-18: " ++
  "repeals non-HKPR bar on s. 14C(10)(a) RMQ direct only while retaining HKPR on s. 14C(10)(b) after " ++
  "Committee Stage withdrawal of Bill Clause 11; adds HKUST to Schedule 1/1B). " ++
  "Full registration under s. 8(1)(ba) requires >=60 months full-time Special Registration service " ++
  "after obtaining recognized specialist status; prior Limited Registration and pre-specialist months do not count."

def scopeCme : String :=
  "Non-statutory MCHK non-specialist CME (3y cycle, 90 pts, 30/y annual cert, max 20/y self-study) and " ++
  "HKAM Specialist CME/CPD (3y cycle, 90 pts, max 75 passive pts/cycle; statutory hook Cap. 161 ss. 20K, 20L, 20N) " ++
  "plus Ord. No. 18 of 2026 s. 20A(2A)(d) Mandatory CME PC-renewal rollout from 2028-01-01. " ++
  "Pinned with covered_until 2027-12-31 (annual_review); positive HKAM specialist self-study points and " ++
  "post-2027 dates step verification_tier down to tier1_official_vectors."

def scopeDisciplinary : String :=
  "Cap. 161 s. 21 disciplinary orders (zero statutory monetary fine ceiling; no complainant compensation power; " ++
  "s. 21(1)(iv) suspended execution max 36 months) and s. 26(3)/(3A) 1-month Court of Appeal window anchored " ++
  "on the later of s. 25(1)/(1A) order service and s. 21(4B) review determination, with High Court Registry " ++
  "Saturday/Sunday/holiday rollover (Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b)). Ord. No. 18 of 2026 (eff. 2026-12-18) " ++
  "introduces Medical Tribunal Panels, s. 21(1)(iia)/(iib) practice conditions, immediate suspension, and " ++
  "s. 26(1B) Secretary for Health appeal standing where the Council considers an order/decision insufficient " ++
  "for public protection."

def scopeOffence : String :=
  "Cap. 161 s. 28 criminal offence ceilings: s. 28(1) title misuse (Level 6 HK$100,000 + 3y summary only; " ++
  "s. 28(3) practice exemption inapplicable), s. 28(2)(a) unlicensed practice (Level 6 + 3y summary / 5y indictment), " ++
  "and s. 28(2)(b) unlicensed practice causing personal injury (HK$200,000 + 3y summary / 7y indictment). " ++
  "On indictment s. 28(2) fixes maximum imprisonment terms without a separate statutory fine cap."

/-! ## Strict Date, Registry Rollover & Parsing Helpers -/

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let totalM := (d.year * 12 + (d.month - 1)) + months
  let y := totalM / 12
  let m := (totalM % 12) + 1
  let maxD := daysInMonth y m
  let day := if d.day ≤ maxD then d.day else maxD
  { year := y, month := m, day := day }

/-- Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b): High Court Registry closed Sat/Sun/general holidays. -/
def isRegistryClosedDayNum (holDays : List Nat) (z : Nat) : Bool :=
  isSaturdayDay z || isSundayDay z || holDays.contains z

def rollRegistryDayNum (holDays : List Nat) : Nat → Nat → Nat
  | 0, cur => cur
  | fuel + 1, cur =>
    if isRegistryClosedDayNum holDays cur then
      rollRegistryDayNum holDays fuel (cur + 1)
    else
      cur

def rollRegistryOpenDay (holDays : List Nat) (raw : YMD) : YMD :=
  fromDayNum (rollRegistryDayNum holDays rolloverFuel (toDayNum raw))

private def pad4 (n : Nat) : String :=
  if n < 10 then s!"000{n}"
  else if n < 100 then s!"00{n}"
  else if n < 1000 then s!"0{n}"
  else toString n

private def pad2 (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

def formatDate (d : YMD) : String :=
  s!"{pad4 d.year}-{pad2 d.month}-{pad2 d.day}"

private def isAsciiDigit (c : Char) : Bool :=
  c.val ≥ 48 && c.val ≤ 57

def parseNatStrict (s : String) : Option Nat :=
  let cs := s.toList
  if cs.isEmpty then
    none
  else if cs.all isAsciiDigit then
    some (cs.foldl (fun acc c => acc * 10 + (c.val.toNat - 48)) 0)
  else
    none

def parseBoolStrict : String → Option Bool
  | "true" => some true
  | "false" => some false
  | _ => none

def parseIsoStrict (s : String) : Option YMD :=
  let cs := s.toList
  if cs.length != 10 then
    none
  else
    match cs with
    | [y1, y2, y3, y4, h1, m1, m2, h2, d1, d2] =>
      if h1 == '-' && h2 == '-' &&
         [y1, y2, y3, y4, m1, m2, d1, d2].all isAsciiDigit then
        let y := (y1.val.toNat - 48) * 1000 + (y2.val.toNat - 48) * 100 +
                 (y3.val.toNat - 48) * 10 + (y4.val.toNat - 48)
        let m := (m1.val.toNat - 48) * 10 + (m2.val.toNat - 48)
        let d := (d1.val.toNat - 48) * 10 + (d2.val.toNat - 48)
        if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ daysInMonth y m then
          some { year := y, month := m, day := d }
        else
          none
      else
        none
    | _ => none

private def parseDateCsvDayNums (csv : String) : Except String (List Nat) :=
  if csv.isEmpty then
    .ok []
  else
    (csv.splitOn ",").mapM fun tok =>
      match parseIsoStrict tok with
      | some d => .ok (toDayNum d)
      | none => .error s!"Invalid holiday date in CSV: {tok}"

private def parseNatCsv (csv : String) : Except String (List Nat) :=
  if csv.isEmpty then
    .ok []
  else
    (csv.splitOn ",").mapM fun tok =>
      match parseNatStrict tok with
      | some n => .ok n
      | none => .error s!"Invalid coverage year in CSV: {tok}"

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

private def jNatList (xs : List Nat) : String :=
  jArr (xs.map jNat)

/-! ## Domain Enumerations -/

inductive ApplicantPathway where
  | rmqDirect
  | licensingExamAssessment
  | limitedRegBridge
  | limitedRegistrationOnly
  deriving Repr, DecidableEq

def ApplicantPathway.toSlug : ApplicantPathway → String
  | .rmqDirect => "rmq_direct"
  | .licensingExamAssessment => "licensing_exam_assessment"
  | .limitedRegBridge => "limited_reg_bridge"
  | .limitedRegistrationOnly => "limited_registration_only"

def parseApplicantPathway : String → Option ApplicantPathway
  | "rmq_direct" => some .rmqDirect
  | "licensing_exam_assessment" => some .licensingExamAssessment
  | "limited_reg_bridge" => some .limitedRegBridge
  | "limited_registration_only" => some .limitedRegistrationOnly
  | _ => none

inductive EmployingInstitution where
  | hospitalAuthority
  | departmentOfHealth
  | hku
  | cuhk
  | hkust
  | privateOrOtherInstitution
  deriving Repr, DecidableEq

def EmployingInstitution.toSlug : EmployingInstitution → String
  | .hospitalAuthority => "hospital_authority"
  | .departmentOfHealth => "department_of_health"
  | .hku => "hku"
  | .cuhk => "cuhk"
  | .hkust => "hkust"
  | .privateOrOtherInstitution => "private_or_other_institution"

def EmployingInstitution.isSpecifiedOn (inst : EmployingInstitution) (evalDate : YMD) : Bool :=
  match inst with
  | .hospitalAuthority | .departmentOfHealth | .hku | .cuhk => true
  | .hkust => decide (cutoff2026.toKey ≤ evalDate.toKey)
  | .privateOrOtherInstitution => false

def parseEmployingInstitution : String → Option EmployingInstitution
  | "hospital_authority" => some .hospitalAuthority
  | "department_of_health" => some .departmentOfHealth
  | "hku" => some .hku
  | "cuhk" => some .cuhk
  | "hkust" => some .hkust
  | "private_or_other_institution" => some .privateOrOtherInstitution
  | _ => none

inductive CmeTrack where
  | nonSpecialistMchk
  | specialistHkam
  deriving Repr, DecidableEq

def CmeTrack.toSlug : CmeTrack → String
  | .nonSpecialistMchk => "non_specialist_mchk"
  | .specialistHkam => "specialist_hkam"

def parseCmeTrack : String → Option CmeTrack
  | "non_specialist_mchk" => some .nonSpecialistMchk
  | "specialist_hkam" => some .specialistHkam
  | _ => none

inductive ProposedOrderKind where
  | permanentRemoval
  | specifiedPeriodRemoval
  | reprimand
  | suspendedOrder
  | warningLetter
  | healthCommitteeReferral
  | practiceConditionsOrder
  | immediateSuspensionOrder
  | noS21OrderDecision
  | monetaryFine
  | complainantCompensation
  deriving Repr, DecidableEq

def ProposedOrderKind.toSlug : ProposedOrderKind → String
  | .permanentRemoval => "permanent_removal"
  | .specifiedPeriodRemoval => "specified_period_removal"
  | .reprimand => "reprimand"
  | .suspendedOrder => "suspended_order"
  | .warningLetter => "warning_letter"
  | .healthCommitteeReferral => "health_committee_referral"
  | .practiceConditionsOrder => "practice_conditions_order"
  | .immediateSuspensionOrder => "immediate_suspension_order"
  | .noS21OrderDecision => "no_s21_order_decision"
  | .monetaryFine => "monetary_fine"
  | .complainantCompensation => "complainant_compensation"

def parseProposedOrderKind : String → Option ProposedOrderKind
  | "permanent_removal" => some .permanentRemoval
  | "specified_period_removal" => some .specifiedPeriodRemoval
  | "reprimand" => some .reprimand
  | "suspended_order" => some .suspendedOrder
  | "warning_letter" => some .warningLetter
  | "health_committee_referral" => some .healthCommitteeReferral
  | "practice_conditions_order" => some .practiceConditionsOrder
  | "immediate_suspension_order" => some .immediateSuspensionOrder
  | "no_s21_order_decision" => some .noS21OrderDecision
  | "monetary_fine" => some .monetaryFine
  | "complainant_compensation" => some .complainantCompensation
  | _ => none

inductive AppellantRole where
  | registeredMedicalPractitioner
  | secretaryForHealth
  | complainantPatient
  deriving Repr, DecidableEq

def AppellantRole.toSlug : AppellantRole → String
  | .registeredMedicalPractitioner => "registered_medical_practitioner"
  | .secretaryForHealth => "secretary_for_health"
  | .complainantPatient => "complainant_patient"

def parseAppellantRole : String → Option AppellantRole
  | "registered_medical_practitioner" => some .registeredMedicalPractitioner
  | "secretary_for_health" => some .secretaryForHealth
  | "complainant_patient" => some .complainantPatient
  | _ => none

inductive OffenceKind where
  | unlawfulUseOfTitleS28_1
  | unlicensedPracticeS28_2_a
  | unlicensedPracticePersonalInjuryS28_2_b
  deriving Repr, DecidableEq

def OffenceKind.toSlug : OffenceKind → String
  | .unlawfulUseOfTitleS28_1 => "unlawful_use_of_title_s28_1"
  | .unlicensedPracticeS28_2_a => "unlicensed_practice_s28_2_a"
  | .unlicensedPracticePersonalInjuryS28_2_b => "unlicensed_practice_personal_injury_s28_2_b"

def parseOffenceKind : String → Option OffenceKind
  | "unlawful_use_of_title_s28_1" => some .unlawfulUseOfTitleS28_1
  | "unlicensed_practice_s28_2_a" => some .unlicensedPracticeS28_2_a
  | "unlicensed_practice_personal_injury_s28_2_b" => some .unlicensedPracticePersonalInjuryS28_2_b
  | _ => none

inductive ConvictionMode where
  | summary
  | indictment
  deriving Repr, DecidableEq

def ConvictionMode.toSlug : ConvictionMode → String
  | .summary => "summary"
  | .indictment => "indictment"

def parseConvictionMode : String → Option ConvictionMode
  | "summary" => some .summary
  | "indictment" => some .indictment
  | _ => none

/-! ## Mode 1: Special Registration & Full Registration Pathway -/

structure SpecialRegResult where
  registrationRegime : String
  specialRegInForce : Bool
  hkprRestrictionActive : Bool
  limitedRegMaxValidityYears : Nat
  specialRegMaxValidityYears : Option Nat
  isSpecifiedInstitution : Bool
  limitedRegBridgeShortfallMonths : Nat
  nonQualifyingPriorMonths : Nat
  fullRegPostSpecialistShortfallMonths : Nat
  specialRegEligible : Bool
  fullRegEligible : Bool
  exemptFromLicensingExam : Bool
  blockingReasons : List String
  citation : String
  deriving Repr, DecidableEq

def evalSpecialRegistration
    (evalDate : YMD)
    (pathway : ApplicantPathway)
    (institution : EmployingInstitution)
    (isHkpr : Bool)
    (holdsRmq : Bool)
    (regInQualPlace : Bool)
    (holdsSpecialist : Bool)
    (hkamCmeCompliant : Bool)
    (limitedRegMonths : Nat)
    (postSpecialistMonths : Nat)
    (preSpecialistMonths : Nat)
    (satisfactoryCertified : Bool) : SpecialRegResult :=
  let evalKey := evalDate.toKey
  let isPre2018 := evalKey < cutoff2018.toKey
  let isPre2021 := evalKey < cutoff2021.toKey
  let isPre2026 := evalKey < cutoff2026.toKey
  let regime :=
    if isPre2018 then "pre_2018_limited_reg_1y_only"
    else if isPre2021 then "ord15_2018_limited_reg_3y_no_special_reg"
    else if isPre2026 then "ord37_2021_special_reg_hkpr_tiered"
    else "ord18_2026_special_reg_hkpr_removed_s14c_10_a"
  let srInForce := !isPre2021
  let hkprActive := srInForce && isPre2026
  let lrMaxYears := if isPre2018 then limitedRegPre2018MaxYears else limitedRegPost2018MaxYears
  let srMaxYears := if srInForce then some specialRegMaxValidityYears else none
  let isSpecInst := institution.isSpecifiedOn evalDate
  let bridgeShortfall :=
    match pathway with
    | .limitedRegBridge => limitedRegBridgeMinMonths - limitedRegMonths
    | _ => 0
  let nonQualPrior := limitedRegMonths + preSpecialistMonths
  let fullRegShortfall := specialRegPostSpecialistMinMonths - postSpecialistMonths

  let r0 : List String :=
    (if !srInForce then ["special_registration_not_in_force_before_2021_10_29"] else []) ++
    (match pathway with
     | .limitedRegistrationOnly => ["limited_registration_s14a_only_no_direct_full_reg"]
     | _ => []) ++
    (if !isSpecInst then ["employer_not_schedule_1b_specified_institution"] else [])

  let (pathwayOk, r1) : Bool × List String :=
    match pathway with
    | .rmqDirect =>
      let missRmq := if !holdsRmq then ["missing_schedule_1a_recognized_medical_qualification"] else []
      let missQual := if !regInQualPlace then ["not_registered_in_qualifying_place"] else []
      let nonHkprNeedSpec := hkprActive && !isHkpr
      let missSpec := if nonHkprNeedSpec && !holdsSpecialist then ["non_hkpr_rmq_requires_specialist_before_2026_12_18"] else []
      let missCme := if nonHkprNeedSpec && !hkamCmeCompliant then ["non_hkpr_rmq_requires_hkam_cme_before_2026_12_18"] else []
      let ok := holdsRmq && regInQualPlace && (!nonHkprNeedSpec || (holdsSpecialist && hkamCmeCompliant))
      (ok, r0 ++ missRmq ++ missQual ++ missSpec ++ missCme)
    | .licensingExamAssessment =>
      let missRmq := if !holdsRmq then ["missing_schedule_1a_recognized_medical_qualification"] else []
      let missHkpr := if !isHkpr then ["s14c_10_b_requires_hkpr"] else []
      let ok := holdsRmq && isHkpr
      (ok, r0 ++ missRmq ++ missHkpr)
    | .limitedRegBridge =>
      let missMonths := if limitedRegMonths < limitedRegBridgeMinMonths then ["limited_reg_bridge_below_60_months"] else []
      let missSpec := if !holdsSpecialist then ["limited_reg_bridge_missing_hkam_specialist"] else []
      let missCme := if !hkamCmeCompliant then ["limited_reg_bridge_missing_hkam_cme"] else []
      let ok := decide (limitedRegMonths ≥ limitedRegBridgeMinMonths) && holdsSpecialist && hkamCmeCompliant
      (ok, r0 ++ missMonths ++ missSpec ++ missCme)
    | .limitedRegistrationOnly =>
      (false, r0)

  let srEligible :=
    srInForce && isSpecInst && decide (pathway ≠ .limitedRegistrationOnly) && pathwayOk

  let (fullRegOk, r2) : Bool × List String :=
    if srInForce && decide (pathway ≠ .limitedRegistrationOnly) then
      let mSpec := if !holdsSpecialist then ["full_reg_missing_hkam_specialist"] else []
      let mCme := if !hkamCmeCompliant then ["full_reg_missing_hkam_cme"] else []
      let mMonths := if postSpecialistMonths < specialRegPostSpecialistMinMonths then ["full_reg_post_specialist_service_below_60_months"] else []
      let mCert := if !satisfactoryCertified then ["full_reg_missing_satisfactory_and_competent_certification"] else []
      let ok := srEligible && holdsSpecialist && hkamCmeCompliant &&
                decide (postSpecialistMonths ≥ specialRegPostSpecialistMinMonths) && satisfactoryCertified
      (ok, r1 ++ mSpec ++ mCme ++ mMonths ++ mCert)
    else
      (false, r1)

  let citation :=
    if !srInForce then
      if isPre2018 then
        "Cap. 161 s. 14A (pre-2018 1y max limited registration)"
      else
        "Cap. 161 s. 14A as amended by Ord. No. 15 of 2018 (eff. 2018-04-06: 3y max limited registration)"
    else
      match pathway with
      | .limitedRegistrationOnly =>
        "Cap. 161 s. 14A (Ord. No. 15 of 2018: limited registration up to 3 years, renewable)"
      | _ =>
        if isPre2026 then
          "Cap. 161 ss. 7A(1)(b)(ii), 8(1)(ba), 14C, 14D, 14E, 14F, Schedules 1A & 1B (Ord. No. 37 of 2021, eff. 2021-10-29)"
        else
          "Cap. 161 ss. 7A(1)(b)(ii), 8(1)(ba), 14C(10)(a)-(c), 14D-14F, Schedules 1, 1A & 1B (as amended by Ord. No. 18 of 2026, eff. 2026-12-18)"

  {
    registrationRegime := regime
    specialRegInForce := srInForce
    hkprRestrictionActive := hkprActive
    limitedRegMaxValidityYears := lrMaxYears
    specialRegMaxValidityYears := srMaxYears
    isSpecifiedInstitution := isSpecInst
    limitedRegBridgeShortfallMonths := bridgeShortfall
    nonQualifyingPriorMonths := nonQualPrior
    fullRegPostSpecialistShortfallMonths := fullRegShortfall
    specialRegEligible := srEligible
    fullRegEligible := fullRegOk
    exemptFromLicensingExam := fullRegOk
    blockingReasons := r2
    citation := citation
  }

/-! ## Mode 2: 3-Year 90-Point CME/CPD Cycle Compliance -/

structure CmeResult where
  cmeLegalStatus : String
  priorCycleExcessForfeited : Nat
  year1Countable : Option Nat
  year2Countable : Option Nat
  year3Countable : Option Nat
  selfStudyCapPerYear : Option Nat
  selfStudyCounted : Nat
  selfStudyExcess : Nat
  selfStudyCapApplied : Bool
  passiveCapPerCycle : Option Nat
  passiveCounted : Nat
  passiveExcess : Nat
  passiveCapApplied : Bool
  cycleCountable : Nat
  cycleShortfall : Nat
  cycle90Met : Bool
  annualCertMin : Option Nat
  annualCertsEarned : Option Nat
  allThreeYearsMet30 : Option Bool
  cmeCertifiedTitleEligible : Option Bool
  specialistRegisterCmeSatisfied : Option Bool
  pcRenewalCmeGateSatisfied : Bool
  hkamSelfStudyStepdown : Bool
  tierStepdownNote : Option String
  scheduleCoverageComplete : Bool
  verificationTier : String
  theorems : List String
  citation : String
  deriving Repr, DecidableEq

def evalCmeCycle
    (evalDate : YMD)
    (track : CmeTrack)
    (isFirstTimePc : Bool)
    (y1Act y1Pas y1Ss : Nat)
    (y2Act y2Pas y2Ss : Nat)
    (y3Act y3Pas y3Ss : Nat)
    (priorExcess : Nat) : CmeResult :=
  let evalKey := evalDate.toKey
  let covComplete := decide (evalKey ≤ cmeCoveredUntilDate.toKey)
  let totalAct := y1Act + y2Act + y3Act
  let totalPas := y1Pas + y2Pas + y3Pas
  let totalSs := y1Ss + y2Ss + y3Ss
  match track with
  | .nonSpecialistMchk =>
    let c1Ss := min y1Ss mchkAnnualSelfStudyCap
    let c2Ss := min y2Ss mchkAnnualSelfStudyCap
    let c3Ss := min y3Ss mchkAnnualSelfStudyCap
    let ssCounted := c1Ss + c2Ss + c3Ss
    let ssExcess := totalSs - ssCounted
    let y1Count := y1Act + y1Pas + c1Ss
    let y2Count := y2Act + y2Pas + c2Ss
    let y3Count := y3Act + y3Pas + c3Ss
    let cycleCount := y1Count + y2Count + y3Count
    let shortfall := cmeCycleMinPoints - cycleCount
    let met := decide (cycleCount ≥ cmeCycleMinPoints)
    let certs :=
      (if y1Count ≥ mchkAnnualCertMinPoints then 1 else 0) +
      (if y2Count ≥ mchkAnnualCertMinPoints then 1 else 0) +
      (if y3Count ≥ mchkAnnualCertMinPoints then 1 else 0)
    let (status, pcOk, citation) :=
      if evalKey < cutoff2026.toKey then
        ("voluntary_mchk_programme", true,
         "MCHK CME Programme for Practising Doctors (non-statutory; voluntary prior to Ord. No. 18 of 2026)")
      else if evalKey < cutoff2028.toKey then
        ("ord18_2026_transitional_waiver", true,
         "Cap. 161 s. 20A(2A)(d) (Ord. No. 18 of 2026, eff. 2026-12-18; transitional waiver until 2028-01-01 renewals) & MCHK CME Programme")
      else if isFirstTimePc then
        ("exempt_first_time_pc_applicant", true,
         "Cap. 161 s. 20A(2A)(d) (Ord. No. 18 of 2026: first-time PC applicant exempt from Mandatory CME)")
      else
        ("mandatory_pc_renewal_s20a_2a_d", met,
         "Cap. 161 s. 20A(2A)(d) (Ord. No. 18 of 2026 Mandatory CME from 2028-01-01) & MCHK CME Programme")
    let tier := if covComplete then cap161VerificationTier else cap161TierStepDown
    let thms := if covComplete then cmeTheorems else []
    {
      cmeLegalStatus := status
      priorCycleExcessForfeited := priorExcess
      year1Countable := some y1Count
      year2Countable := some y2Count
      year3Countable := some y3Count
      selfStudyCapPerYear := some mchkAnnualSelfStudyCap
      selfStudyCounted := ssCounted
      selfStudyExcess := ssExcess
      selfStudyCapApplied := decide (ssExcess > 0)
      passiveCapPerCycle := none
      passiveCounted := totalPas
      passiveExcess := 0
      passiveCapApplied := false
      cycleCountable := cycleCount
      cycleShortfall := shortfall
      cycle90Met := met
      annualCertMin := some mchkAnnualCertMinPoints
      annualCertsEarned := some certs
      allThreeYearsMet30 := some (decide (certs == 3))
      cmeCertifiedTitleEligible := some met
      specialistRegisterCmeSatisfied := none
      pcRenewalCmeGateSatisfied := pcOk
      hkamSelfStudyStepdown := false
      tierStepdownNote := none
      scheduleCoverageComplete := covComplete
      verificationTier := tier
      theorems := thms
      citation := citation
    }
  | .specialistHkam =>
    let pasCounted := min totalPas hkamCyclePassiveCap
    let pasExcess := totalPas - pasCounted
    let cycleCount := totalAct + totalSs + pasCounted
    let shortfall := cmeCycleMinPoints - cycleCount
    let met := decide (cycleCount ≥ cmeCycleMinPoints)
    let pcOk := if evalKey < cutoff2028.toKey || isFirstTimePc then true else met
    let ssStepdown := decide (totalSs > 0)
    let fullProved := covComplete && !ssStepdown
    let tier := if fullProved then cap161VerificationTier else cap161TierStepDown
    let thms := if fullProved then cmeTheorems else []
    let note := if ssStepdown then some hkamSelfStudyStepdownNote else none
    {
      cmeLegalStatus := "mandatory_specialist_register_s20l"
      priorCycleExcessForfeited := priorExcess
      year1Countable := none
      year2Countable := none
      year3Countable := none
      selfStudyCapPerYear := none
      selfStudyCounted := totalSs
      selfStudyExcess := 0
      selfStudyCapApplied := false
      passiveCapPerCycle := some hkamCyclePassiveCap
      passiveCounted := pasCounted
      passiveExcess := pasExcess
      passiveCapApplied := decide (pasExcess > 0)
      cycleCountable := cycleCount
      cycleShortfall := shortfall
      cycle90Met := met
      annualCertMin := none
      annualCertsEarned := none
      allThreeYearsMet30 := none
      cmeCertifiedTitleEligible := none
      specialistRegisterCmeSatisfied := some met
      pcRenewalCmeGateSatisfied := pcOk
      hkamSelfStudyStepdown := ssStepdown
      tierStepdownNote := note
      scheduleCoverageComplete := covComplete
      verificationTier := tier
      theorems := thms
      citation :=
        "Cap. 161 ss. 20K, 20L, 20N, 20O (Specialist Register mandatory CME) & " ++
        "HKAM Principles and Guidelines on CME/CPD (90 pts/3y; max 75 passive pts)"
    }

/-! ## Mode 3: Section 21 Disciplinary Orders & Section 26 Appeal Window -/

structure DisciplinaryResult where
  anchorDate : YMD
  disciplinaryBody : String
  ord18InForce : Bool
  orderWithinS21Powers : Bool
  invalidityReasons : List String
  rawAppealDeadline : YMD
  appealDeadline : YMD
  rolloverApplied : Bool
  appellantHasStanding : Bool
  appealWithin1m : Option Bool
  appealCompetentAndTimely : Option Bool
  holidayCoverageComplete : Bool
  verificationTier : String
  theorems : List String
  citation : String
  deriving Repr, DecidableEq

def evalDisciplinaryAndAppeal
    (orderDate : YMD)
    (reviewDate : Option YMD)
    (orderKind : ProposedOrderKind)
    (proposedFineCents : Nat)
    (suspensionMonths : Nat)
    (appellantRole : AppellantRole)
    (councilInsufficient : Bool)
    (appealFilingDate : Option YMD)
    (holDays : List Nat)
    (coverageYears : List Nat) : DisciplinaryResult :=
  let oKey := orderDate.toKey
  let isPre2018 := oKey < cutoff2018.toKey
  let ord18Active := decide (oKey ≥ cutoff2026.toKey)
  let anchor :=
    match reviewDate with
    | some rd => rd
    | none => orderDate
  let body :=
    if isPre2018 then "medical_council_full"
    else if !ord18Active then "inquiry_panel"
    else "medical_tribunal_panel"
  let kindReasons : List String :=
    match orderKind with
    | .monetaryFine => ["s21_confers_no_monetary_fine_power"]
    | .complainantCompensation => ["s21_confers_no_civil_compensation_power"]
    | .practiceConditionsOrder | .immediateSuspensionOrder =>
      if !ord18Active then ["order_requires_ord18_2026_on_or_after_2026_12_18"] else []
    | .suspendedOrder =>
      if suspensionMonths < 1 then ["suspended_order_requires_positive_period"]
      else if suspensionMonths > s21SuspendedOrderMaxMonths then ["suspended_order_exceeds_36_month_s21_1_iv_ceiling"]
      else []
    | .specifiedPeriodRemoval =>
      if suspensionMonths < 1 then ["specified_period_removal_requires_positive_period"] else []
    | _ => []
  let fineReasons : List String :=
    if proposedFineCents > s21MonetaryFineCeilingCents then ["proposed_fine_exceeds_zero_s21_ceiling"] else []
  let allReasons := kindReasons ++ fineReasons
  let valid := allReasons.isEmpty
  let rawDeadline := addMonthsClamped anchor s26AppealWindowMonths
  let effDeadline := rollRegistryOpenDay holDays rawDeadline
  let rolled := decide (rawDeadline.toKey < effDeadline.toKey)
  let holCovComplete :=
    coverageYears.contains rawDeadline.year && coverageYears.contains effDeadline.year
  let tier := if holCovComplete then cap161VerificationTier else cap161TierStepDown
  let thms := if holCovComplete then disciplinaryTheorems else []
  let standing :=
    match appellantRole with
    | .registeredMedicalPractitioner => true
    | .secretaryForHealth => ord18Active && councilInsufficient
    | .complainantPatient => false
  let (within1m, compTimely) :=
    match appealFilingDate with
    | some fd =>
      let w := decide (fd.toKey ≤ effDeadline.toKey)
      (some w, some (standing && w))
    | none => (none, none)
  let citation :=
    if ord18Active then
      "Cap. 161 ss. 21(1), 21(1)(iia)-(iib), 21(4B), 25, 26(1B), 26(3)-(3A) as amended by Ord. No. 18 of 2026 " ++
      "(eff. 2026-12-18: Medical Tribunal Panel, conditions/immediate suspension, s. 26(1B) Secretary for Health " ++
      "appeal); Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b)"
    else if !isPre2018 then
      "Cap. 161 ss. 21(1), 21(1A), 21(4B), 25, 26(3)-(3A) as amended by Ord. No. 15 of 2018 " ++
      "(eff. 2018-04-06: Inquiry Panel; no s. 21 monetary fine; 1-month s. 26 Court of Appeal window); " ++
      "Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b)"
    else
      "Cap. 161 ss. 21(1), 25, 26 (pre-2018 Medical Council disciplinary powers; " ++
      "no s. 21 monetary fine; 1-month s. 26 Court of Appeal window); " ++
      "Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b)"
  {
    anchorDate := anchor
    disciplinaryBody := body
    ord18InForce := ord18Active
    orderWithinS21Powers := valid
    invalidityReasons := allReasons
    rawAppealDeadline := rawDeadline
    appealDeadline := effDeadline
    rolloverApplied := rolled
    appellantHasStanding := standing
    appealWithin1m := within1m
    appealCompetentAndTimely := compTimely
    holidayCoverageComplete := holCovComplete
    verificationTier := tier
    theorems := thms
    citation := citation
  }

/-! ## Mode 4: Section 28 Criminal Offences & Ceilings -/

structure OffenceResult where
  exemptionApplies : Bool
  offenceCommitted : Bool
  indictmentRouteAvailable : Bool
  convictionModeValid : Bool
  fineCapApplicable : Bool
  maxFineCents : Option Nat
  maxImprisonmentMonths : Option Nat
  fineWithinCeiling : Bool
  fineExcessCents : Nat
  imprisonmentWithinCeiling : Bool
  imprisonmentExcessMonths : Nat
  sentenceWithinCeilings : Bool
  citation : String
  deriving Repr, DecidableEq

def evalCriminalOffenceS28
    (kind : OffenceKind)
    (cmode : ConvictionMode)
    (exemptS28_3 : Bool)
    (proposedFineCents : Nat)
    (proposedImprMonths : Nat) : OffenceResult :=
  let (exApplies, committed, indAvail, modeValid, fineCapAppl, maxFine, maxImpr, citation) :=
    match kind with
    | .unlawfulUseOfTitleS28_1 =>
      let cit := "Cap. 161 s. 28(1) & Cap. 221 Sch. 8 Level 6 (HK$100,000 + 3y imprisonment; s. 28(3) inapplicable)"
      match cmode with
      | .summary => (false, true, false, true, true, some level6FineCents, some summaryMaxImprisonmentMonths, cit)
      | .indictment => (false, true, false, false, false, none, none, cit)
    | .unlicensedPracticeS28_2_a =>
      if exemptS28_3 then
        (true, false, true, true, true, some 0, some 0, "Cap. 161 s. 28(2)(a) & s. 28(3) (exempt under s. 28(3))")
      else
        let cit := "Cap. 161 s. 28(2)(a) & Cap. 221 Sch. 8 Level 6 (summary: HK$100,000 + 3y; indictment: 5y)"
        match cmode with
        | .summary => (false, true, true, true, true, some level6FineCents, some summaryMaxImprisonmentMonths, cit)
        | .indictment => (false, true, true, true, false, none, some s28IndictmentNoInjuryMonths, cit)
    | .unlicensedPracticePersonalInjuryS28_2_b =>
      if exemptS28_3 then
        (true, false, true, true, true, some 0, some 0, "Cap. 161 s. 28(2)(b) & s. 28(3) (exempt under s. 28(3))")
      else
        let cit := "Cap. 161 s. 28(2)(b) (personal injury — summary: HK$200,000 + 3y; indictment: 7y)"
        match cmode with
        | .summary => (false, true, true, true, true, some s28InjurySummaryFineCents, some summaryMaxImprisonmentMonths, cit)
        | .indictment => (false, true, true, true, false, none, some s28IndictmentInjuryMonths, cit)
  let (fineOk, fineExcess, imprOk, imprExcess, sentOk) :=
    if !modeValid then
      (false, 0, false, 0, false)
    else
      let (fOk, fEx) :=
        match maxFine with
        | some cap => (decide (proposedFineCents ≤ cap), proposedFineCents - cap)
        | none => (true, 0)
      let (iOk, iEx) :=
        match maxImpr with
        | some cap => (decide (proposedImprMonths ≤ cap), proposedImprMonths - cap)
        | none => (true, 0)
      (fOk, fEx, iOk, iEx, fOk && iOk)
  {
    exemptionApplies := exApplies
    offenceCommitted := committed
    indictmentRouteAvailable := indAvail
    convictionModeValid := modeValid
    fineCapApplicable := fineCapAppl
    maxFineCents := maxFine
    maxImprisonmentMonths := maxImpr
    fineWithinCeiling := fineOk
    fineExcessCents := fineExcess
    imprisonmentWithinCeiling := imprOk
    imprisonmentExcessMonths := imprExcess
    sentenceWithinCeilings := sentOk
    citation := citation
  }

/-! ## Universal Kernel-Proved Statutory Properties (`general_property`) -/

private theorem append_singleton_isEmpty_false (xs : List String) (x : String) :
    (xs ++ [x]).isEmpty = false := by
  cases xs <;> rfl

private theorem rollRegistryDayNum_ge (holDays : List Nat) :
    ∀ fuel z, z ≤ rollRegistryDayNum holDays fuel z
  | 0, z => Nat.le_refl z
  | fuel + 1, z => by
    unfold rollRegistryDayNum
    by_cases h : isRegistryClosedDayNum holDays z = true
    · simp only [h, ite_true]
      exact Nat.le_trans (Nat.le_succ z) (rollRegistryDayNum_ge holDays fuel (z + 1))
    · simp only [h, Bool.false_eq_true, ite_false]
      exact Nat.le_refl z

private theorem rollRegistryDayNum_open_when_open (holDays : List Nat) (fuel z : Nat)
    (hOpen : isRegistryClosedDayNum holDays z = false) :
    rollRegistryDayNum holDays (fuel + 1) z = z := by
  simp [rollRegistryDayNum, hOpen]

theorem pre_2021_never_special_or_full_reg_eligible
    (d : YMD) (hPre : d.toKey < cutoff2021.toKey)
    (p : ApplicantPathway) (inst : EmployingInstitution)
    (isHkpr holdsRmq regQual holdsSpec cmeOk satCert : Bool)
    (lrM postM preM : Nat) :
    let r := evalSpecialRegistration d p inst isHkpr holdsRmq regQual holdsSpec cmeOk lrM postM preM satCert
    r.specialRegInForce = false ∧ r.specialRegEligible = false ∧ r.fullRegEligible = false := by
  have h1 : decide (d.toKey < cutoff2021.toKey) = true := decide_eq_true hPre
  dsimp only [evalSpecialRegistration]
  simp [h1]

theorem limited_reg_validity_jumps_1y_to_3y_at_2018
    (d : YMD) (p : ApplicantPathway) (inst : EmployingInstitution)
    (isHkpr holdsRmq regQual holdsSpec cmeOk satCert : Bool)
    (lrM postM preM : Nat) :
    let r := evalSpecialRegistration d p inst isHkpr holdsRmq regQual holdsSpec cmeOk lrM postM preM satCert
    (d.toKey < cutoff2018.toKey → r.limitedRegMaxValidityYears = 1) ∧
    (cutoff2018.toKey ≤ d.toKey → r.limitedRegMaxValidityYears = 3) := by
  constructor
  · intro hLt
    dsimp only [evalSpecialRegistration, limitedRegPre2018MaxYears]
    simp [hLt]
  · intro hGe
    have hNot : ¬ (d.toKey < cutoff2018.toKey) := Nat.not_lt.mpr hGe
    dsimp only [evalSpecialRegistration, limitedRegPost2018MaxYears]
    simp [hNot]

theorem non_specified_institution_never_special_reg_eligible
    (d : YMD) (p : ApplicantPathway)
    (isHkpr holdsRmq regQual holdsSpec cmeOk satCert : Bool)
    (lrM postM preM : Nat) :
    let r := evalSpecialRegistration d p .privateOrOtherInstitution isHkpr holdsRmq regQual holdsSpec cmeOk lrM postM preM satCert
    r.isSpecifiedInstitution = false ∧ r.specialRegEligible = false ∧ r.fullRegEligible = false := by
  cases p <;> dsimp only [evalSpecialRegistration, EmployingInstitution.isSpecifiedOn] <;> simp <;> split <;> rfl

theorem hkust_specified_institution_only_from_2026_12_18
    (d : YMD) (p : ApplicantPathway)
    (isHkpr holdsRmq regQual holdsSpec cmeOk satCert : Bool)
    (lrM postM preM : Nat) :
    let r := evalSpecialRegistration d p .hkust isHkpr holdsRmq regQual holdsSpec cmeOk lrM postM preM satCert
    (r.isSpecifiedInstitution = true ↔ cutoff2026.toKey ≤ d.toKey) ∧
    (d.toKey < cutoff2026.toKey → r.specialRegEligible = false) := by
  constructor
  · dsimp only [evalSpecialRegistration, EmployingInstitution.isSpecifiedOn]
    simp [decide_eq_true_eq]
  · intro hLt26
    have hF : decide (cutoff2026.toKey ≤ d.toKey) = false := decide_eq_false (Nat.not_le.mpr hLt26)
    cases p <;> dsimp only [evalSpecialRegistration, EmployingInstitution.isSpecifiedOn] <;> simp [hF]

theorem non_hkpr_non_specialist_rmq_blocked_under_2021_allowed_from_2026
    (d : YMD) (inst : EmployingInstitution) (hInst : inst.isSpecifiedOn d = true)
    (cmeOk satCert : Bool) (lrM postM preM : Nat) :
    let r := evalSpecialRegistration d .rmqDirect inst false true true false cmeOk lrM postM preM satCert
    (cutoff2021.toKey ≤ d.toKey ∧ d.toKey < cutoff2026.toKey → r.specialRegEligible = false) ∧
    (cutoff2026.toKey ≤ d.toKey → r.specialRegEligible = true) := by
  constructor
  · rintro ⟨hGe21, hLt26⟩
    have hNot21 : decide (d.toKey < cutoff2021.toKey) = false := decide_eq_false (Nat.not_lt.mpr hGe21)
    have h26 : decide (d.toKey < cutoff2026.toKey) = true := decide_eq_true hLt26
    dsimp only [evalSpecialRegistration]
    simp [hInst, hNot21, h26]
  · intro hGe26
    have hGe21 : cutoff2021.toKey ≤ d.toKey := Nat.le_trans (by decide) hGe26
    have hNot21 : decide (d.toKey < cutoff2021.toKey) = false := decide_eq_false (Nat.not_lt.mpr hGe21)
    have hNot26 : decide (d.toKey < cutoff2026.toKey) = false := decide_eq_false (Nat.not_lt.mpr hGe26)
    dsimp only [evalSpecialRegistration]
    simp [hInst, hNot21, hNot26]

theorem s14c_10_b_retains_hkpr_after_2026
    (d : YMD) (inst : EmployingInstitution)
    (holdsRmq regQual holdsSpec cmeOk satCert : Bool)
    (lrM postM preM : Nat) :
    let r := evalSpecialRegistration d .licensingExamAssessment inst false holdsRmq regQual holdsSpec cmeOk lrM postM preM satCert
    r.specialRegEligible = false ∧ r.fullRegEligible = false := by
  dsimp only [evalSpecialRegistration]
  simp
  split <;> rfl

theorem limited_reg_bridge_requires_60_months_and_specialist_cme
    (d : YMD) (hGe21 : cutoff2021.toKey ≤ d.toKey)
    (inst : EmployingInstitution) (hInst : inst.isSpecifiedOn d = true)
    (isHkpr holdsRmq regQual holdsSpec cmeOk satCert : Bool)
    (lrM postM preM : Nat) :
    (evalSpecialRegistration d .limitedRegBridge inst isHkpr holdsRmq regQual holdsSpec cmeOk lrM postM preM satCert).specialRegEligible = true ↔
      (lrM ≥ 60 ∧ holdsSpec = true ∧ cmeOk = true) := by
  have hNot21 : decide (d.toKey < cutoff2021.toKey) = false := decide_eq_false (Nat.not_lt.mpr hGe21)
  dsimp only [evalSpecialRegistration, limitedRegBridgeMinMonths]
  simp [hNot21, hInst, Bool.and_eq_true, and_assoc]

theorem full_reg_s8_1_ba_requires_60_post_specialist_months_independent_of_pre_months
    (d : YMD) (p : ApplicantPathway) (inst : EmployingInstitution)
    (isHkpr holdsRmq regQual holdsSpec cmeOk satCert : Bool)
    (lrM postM preM1 preM2 : Nat) :
    let r1 := evalSpecialRegistration d p inst isHkpr holdsRmq regQual holdsSpec cmeOk lrM postM preM1 satCert
    let r2 := evalSpecialRegistration d p inst isHkpr holdsRmq regQual holdsSpec cmeOk lrM postM preM2 satCert
    r1.fullRegEligible = r2.fullRegEligible ∧
    (r1.fullRegEligible = true →
      r1.specialRegEligible = true ∧ postM ≥ 60 ∧ holdsSpec = true ∧ cmeOk = true ∧ satCert = true) := by
  constructor
  · cases p <;> dsimp only [evalSpecialRegistration] <;> split <;> rfl
  · intro hFull
    cases p <;> dsimp only [evalSpecialRegistration] at hFull ⊢
    · split at hFull
      · simp only [Bool.and_eq_true] at hFull
        rcases hFull with ⟨⟨⟨⟨hSr, hSp⟩, hCm⟩, hPm⟩, hSat⟩
        refine ⟨by simp only [Bool.and_eq_true]; exact hSr, of_decide_eq_true hPm, hSp, hCm, hSat⟩
      · cases hFull
    · split at hFull
      · simp only [Bool.and_eq_true] at hFull
        rcases hFull with ⟨⟨⟨⟨hSr, hSp⟩, hCm⟩, hPm⟩, hSat⟩
        refine ⟨by simp only [Bool.and_eq_true]; exact hSr, of_decide_eq_true hPm, hSp, hCm, hSat⟩
      · cases hFull
    · split at hFull
      · simp only [Bool.and_eq_true] at hFull
        rcases hFull with ⟨⟨⟨⟨hSr, hSp⟩, hCm⟩, hPm⟩, hSat⟩
        refine ⟨by simp only [Bool.and_eq_true]; exact hSr, of_decide_eq_true hPm, hSp, hCm, hSat⟩
      · cases hFull
    · simp at hFull

theorem cme_prior_cycle_excess_never_changes_countable_points
    (d : YMD) (track : CmeTrack) (firstPc : Bool)
    (a1 p1 s1 a2 p2 s2 a3 p3 s3 e1 e2 : Nat) :
    (evalCmeCycle d track firstPc a1 p1 s1 a2 p2 s2 a3 p3 s3 e1).cycleCountable =
      (evalCmeCycle d track firstPc a1 p1 s1 a2 p2 s2 a3 p3 s3 e2).cycleCountable := by
  cases track <;> rfl

theorem mchk_self_study_capped_at_20_per_year
    (d : YMD) (firstPc : Bool) (a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx : Nat) :
    let r := evalCmeCycle d .nonSpecialistMchk firstPc a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx
    r.selfStudyCounted ≤ 60 ∧
    r.selfStudyCounted + r.selfStudyExcess = s1 + s2 + s3 := by
  dsimp only [evalCmeCycle, mchkAnnualSelfStudyCap]
  omega

theorem hkam_passive_capped_at_75_per_cycle
    (d : YMD) (firstPc : Bool) (a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx : Nat) :
    let r := evalCmeCycle d .specialistHkam firstPc a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx
    r.passiveCounted ≤ 75 ∧
    r.passiveCounted + r.passiveExcess = p1 + p2 + p3 ∧
    (a1 + a2 + a3 + s1 + s2 + s3 = 0 → r.cycle90Met = false) := by
  dsimp only [evalCmeCycle, hkamCyclePassiveCap, cmeCycleMinPoints]
  refine ⟨by omega, by omega, ?_⟩
  intro hZero
  have hLe : a1 + a2 + a3 + (s1 + s2 + s3) + min (p1 + p2 + p3) 75 < 90 := by omega
  exact decide_eq_false (Nat.not_le.mpr hLe)

theorem cme_shortfall_conservation_and_monotonicity
    (d : YMD) (track : CmeTrack) (firstPc : Bool)
    (a1 a1' p1 s1 a2 p2 s2 a3 p3 s3 priorEx : Nat) (hLe : a1 ≤ a1') :
    let r := evalCmeCycle d track firstPc a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx
    let r' := evalCmeCycle d track firstPc a1' p1 s1 a2 p2 s2 a3 p3 s3 priorEx
    r.cycleCountable + r.cycleShortfall ≥ 90 ∧
    (r.cycleShortfall = 0 ↔ r.cycle90Met = true) ∧
    r.cycleCountable ≤ r'.cycleCountable := by
  cases track <;> dsimp only [evalCmeCycle]
  · refine ⟨by simp only [cmeCycleMinPoints]; omega, ?_, by omega⟩
    rw [decide_eq_true_eq]
    simp only [cmeCycleMinPoints]
    omega
  · refine ⟨by simp only [cmeCycleMinPoints]; omega, ?_, by omega⟩
    rw [decide_eq_true_eq]
    simp only [cmeCycleMinPoints]
    omega

theorem non_specialist_pc_renewal_mandatory_from_2028_unless_first_time
    (d : YMD) (firstPc : Bool) (a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx : Nat) :
    let r := evalCmeCycle d .nonSpecialistMchk firstPc a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx
    (d.toKey < cutoff2028.toKey → r.pcRenewalCmeGateSatisfied = true) ∧
    (cutoff2028.toKey ≤ d.toKey →
      (r.pcRenewalCmeGateSatisfied = true ↔ firstPc = true ∨ r.cycle90Met = true)) := by
  constructor
  · intro hLt28
    dsimp only [evalCmeCycle]
    by_cases hLt26 : d.toKey < cutoff2026.toKey
    · simp [hLt26]
    · simp [hLt26, hLt28]
  · intro hGe28
    have hNot26 : ¬ (d.toKey < cutoff2026.toKey) := by
      have : cutoff2026.toKey ≤ cutoff2028.toKey := by decide
      omega
    have hNot28 : ¬ (d.toKey < cutoff2028.toKey) := Nat.not_lt.mpr hGe28
    dsimp only [evalCmeCycle]
    cases firstPc <;> simp [hNot26, hNot28]

theorem hkam_positive_self_study_or_post_2027_steps_down_tier1
    (d : YMD) (track : CmeTrack) (firstPc : Bool)
    (a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx : Nat) :
    (cmeCoveredUntilDate.toKey < d.toKey →
      let r := evalCmeCycle d track firstPc a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx
      r.scheduleCoverageComplete = false ∧ r.verificationTier = cap161TierStepDown ∧ r.theorems = []) ∧
    (s1 + s2 + s3 > 0 →
      let r := evalCmeCycle d .specialistHkam firstPc a1 p1 s1 a2 p2 s2 a3 p3 s3 priorEx
      r.hkamSelfStudyStepdown = true ∧ r.verificationTier = cap161TierStepDown ∧ r.theorems = []) := by
  constructor
  · intro hPast
    have hCovF : decide (d.toKey ≤ cmeCoveredUntilDate.toKey) = false :=
      decide_eq_false (Nat.not_le.mpr hPast)
    cases track <;> dsimp only [evalCmeCycle] <;> simp [hCovF]
  · intro hPos
    have hSsT : decide (s1 + s2 + s3 > 0) = true := decide_eq_true hPos
    dsimp only [evalCmeCycle]
    simp [hSsT]

theorem s21_monetary_fine_always_ultra_vires
    (d : YMD) (rev : Option YMD) (kind : ProposedOrderKind) (fine : Nat) (hFine : fine > 0)
    (suspM : Nat) (role : AppellantRole) (councilInsuff : Bool) (filing : Option YMD)
    (holDays covYears : List Nat) :
    (evalDisciplinaryAndAppeal d rev kind fine suspM role councilInsuff filing holDays covYears).orderWithinS21Powers = false := by
  have hGt : fine > s21MonetaryFineCeilingCents := hFine
  dsimp only [evalDisciplinaryAndAppeal]
  simp only [hGt, ite_true]
  exact append_singleton_isEmpty_false _ _

theorem s21_suspended_order_capped_at_36_months
    (d : YMD) (rev : Option YMD) (suspM : Nat) (role : AppellantRole) (councilInsuff : Bool)
    (filing : Option YMD) (holDays covYears : List Nat) :
    (evalDisciplinaryAndAppeal d rev .suspendedOrder 0 suspM role councilInsuff filing holDays covYears).orderWithinS21Powers = true ↔
      (1 ≤ suspM ∧ suspM ≤ 36) := by
  dsimp only [evalDisciplinaryAndAppeal, s21SuspendedOrderMaxMonths, s21MonetaryFineCeilingCents]
  by_cases h1 : suspM < 1
  · simp [h1]
    omega
  · by_cases h2 : suspM > 36
    · simp [h1, h2]
    · simp [h1, h2]
      omega

theorem ord18_2026_orders_only_available_from_2026_12_18
    (d : YMD) (rev : Option YMD) (suspM : Nat) (role : AppellantRole) (councilInsuff : Bool)
    (filing : Option YMD) (holDays covYears : List Nat) :
    ((evalDisciplinaryAndAppeal d rev .practiceConditionsOrder 0 suspM role councilInsuff filing holDays covYears).orderWithinS21Powers = true ↔
      cutoff2026.toKey ≤ d.toKey) ∧
    ((evalDisciplinaryAndAppeal d rev .immediateSuspensionOrder 0 suspM role councilInsuff filing holDays covYears).orderWithinS21Powers = true ↔
      cutoff2026.toKey ≤ d.toKey) := by
  constructor
  · dsimp only [evalDisciplinaryAndAppeal, s21MonetaryFineCeilingCents]
    by_cases h : cutoff2026.toKey ≤ d.toKey <;> simp [h]
  · dsimp only [evalDisciplinaryAndAppeal, s21MonetaryFineCeilingCents]
    by_cases h : cutoff2026.toKey ≤ d.toKey <;> simp [h]

theorem s26_secretary_for_health_standing_requires_2026_and_council_finding
    (d : YMD) (rev : Option YMD) (kind : ProposedOrderKind) (fine suspM : Nat)
    (councilInsuff : Bool) (filing : Option YMD) (holDays covYears : List Nat) :
    ((evalDisciplinaryAndAppeal d rev kind fine suspM .secretaryForHealth councilInsuff filing holDays covYears).appellantHasStanding = true ↔
      cutoff2026.toKey ≤ d.toKey ∧ councilInsuff = true) ∧
    (evalDisciplinaryAndAppeal d rev kind fine suspM .registeredMedicalPractitioner councilInsuff filing holDays covYears).appellantHasStanding = true ∧
    (evalDisciplinaryAndAppeal d rev kind fine suspM .complainantPatient councilInsuff filing holDays covYears).appellantHasStanding = false := by
  refine ⟨?_, rfl, rfl⟩
  dsimp only [evalDisciplinaryAndAppeal]
  simp [Bool.and_eq_true, decide_eq_true_eq]

theorem s26_appeal_deadline_monotone_after_order
    (d : YMD) (hMonth : 1 ≤ d.month ∧ d.month ≤ 12) (hDay : 1 ≤ d.day ∧ d.day ≤ 31) :
    d.toKey < (addMonthsClamped d 1).toKey := by
  cases d with
  | mk y m day =>
    dsimp only [addMonthsClamped, YMD.toKey] at *
    rcases hMonth with ⟨hm1, hm12⟩
    rcases hDay with ⟨hd1, hd31⟩
    by_cases hLe11 : m ≤ 11
    · have hDiv : (y * 12 + (m - 1) + 1) / 12 = y := by omega
      have hRem : (y * 12 + (m - 1) + 1) % 12 + 1 = m + 1 := by omega
      simp only [hDiv, hRem]
      split <;> omega
    · have hEq12 : m = 12 := by omega
      subst hEq12
      have hDiv : (y * 12 + (12 - 1) + 1) / 12 = y + 1 := by omega
      have hRem : (y * 12 + (12 - 1) + 1) % 12 + 1 = 1 := by omega
      simp only [hDiv, hRem]
      split <;> omega

theorem s26_registry_rollover_never_earlier_and_avoids_weekend
    (holDays : List Nat) (z : Nat) :
    z ≤ rollRegistryDayNum holDays rolloverFuel z ∧
    (isSaturdayDay z = false ∧ isSundayDay z = false ∧ holDays.contains z = false →
      rollRegistryDayNum holDays rolloverFuel z = z) := by
  constructor
  · exact rollRegistryDayNum_ge holDays rolloverFuel z
  · rintro ⟨hSat, hSun, hHol⟩
    have hOpen : isRegistryClosedDayNum holDays z = false := by
      simp only [isRegistryClosedDayNum, hSat, hSun, hHol]
      rfl
    exact rollRegistryDayNum_open_when_open holDays 365 z hOpen

theorem s26_holiday_coverage_stepdown_honesty
    (d : YMD) (rev : Option YMD) (kind : ProposedOrderKind) (fine suspM : Nat)
    (role : AppellantRole) (councilInsuff : Bool) (filing : Option YMD)
    (holDays covYears : List Nat) :
    (evalDisciplinaryAndAppeal d rev kind fine suspM role councilInsuff filing holDays covYears).holidayCoverageComplete = false →
      (evalDisciplinaryAndAppeal d rev kind fine suspM role councilInsuff filing holDays covYears).verificationTier = cap161TierStepDown ∧
      (evalDisciplinaryAndAppeal d rev kind fine suspM role councilInsuff filing holDays covYears).theorems = [] := by
  intro hInc
  dsimp only [evalDisciplinaryAndAppeal] at hInc ⊢
  simp only [hInc, Bool.false_eq_true, ite_false]
  exact ⟨trivial, trivial⟩

theorem s28_1_title_misuse_never_exempt_and_summary_only
    (exempt : Bool) (fine impr : Nat) :
    let rSum := evalCriminalOffenceS28 .unlawfulUseOfTitleS28_1 .summary exempt fine impr
    let rInd := evalCriminalOffenceS28 .unlawfulUseOfTitleS28_1 .indictment exempt fine impr
    rSum.exemptionApplies = false ∧ rSum.offenceCommitted = true ∧
    rSum.indictmentRouteAvailable = false ∧ rSum.maxFineCents = some 10000000 ∧
    rSum.maxImprisonmentMonths = some 36 ∧
    rInd.convictionModeValid = false ∧ rInd.sentenceWithinCeilings = false := by
  dsimp only [evalCriminalOffenceS28, level6FineCents, summaryMaxImprisonmentMonths]
  simp

theorem s28_2_exempt_practitioner_zero_liability
    (cmode : ConvictionMode) (fine impr : Nat) :
    let rA := evalCriminalOffenceS28 .unlicensedPracticeS28_2_a cmode true fine impr
    let rB := evalCriminalOffenceS28 .unlicensedPracticePersonalInjuryS28_2_b cmode true fine impr
    rA.offenceCommitted = false ∧ rA.maxFineCents = some 0 ∧ rA.maxImprisonmentMonths = some 0 ∧
    rB.offenceCommitted = false ∧ rB.maxFineCents = some 0 ∧ rB.maxImprisonmentMonths = some 0 := by
  cases cmode <;> dsimp only [evalCriminalOffenceS28] <;> simp

theorem s28_2_injury_strictly_dominates_non_injury_ceilings
    (fine impr : Nat) :
    let rASum := evalCriminalOffenceS28 .unlicensedPracticeS28_2_a .summary false fine impr
    let rBSum := evalCriminalOffenceS28 .unlicensedPracticePersonalInjuryS28_2_b .summary false fine impr
    let rAInd := evalCriminalOffenceS28 .unlicensedPracticeS28_2_a .indictment false fine impr
    let rBInd := evalCriminalOffenceS28 .unlicensedPracticePersonalInjuryS28_2_b .indictment false fine impr
    rASum.maxFineCents = some 10000000 ∧ rBSum.maxFineCents = some 20000000 ∧
    rASum.maxImprisonmentMonths = some 36 ∧
    rAInd.maxImprisonmentMonths = some 60 ∧
    rBInd.maxImprisonmentMonths = some 84 := by
  dsimp only [evalCriminalOffenceS28, level6FineCents, s28InjurySummaryFineCents,
              summaryMaxImprisonmentMonths, s28IndictmentNoInjuryMonths, s28IndictmentInjuryMonths]
  simp

theorem s28_sentence_excess_conservation
    (kind : OffenceKind) (cmode : ConvictionMode) (exempt : Bool) (fine impr : Nat) :
    let r := evalCriminalOffenceS28 kind cmode exempt fine impr
    (∀ cap, r.maxFineCents = some cap →
      (r.fineWithinCeiling = true ↔ fine ≤ cap) ∧ min fine cap + r.fineExcessCents = fine) ∧
    (∀ cap, r.maxImprisonmentMonths = some cap →
      (r.imprisonmentWithinCeiling = true ↔ impr ≤ cap) ∧ min impr cap + r.imprisonmentExcessMonths = impr) := by
  cases kind <;> cases cmode <;> cases exempt <;>
    dsimp only [evalCriminalOffenceS28, level6FineCents, s28InjurySummaryFineCents,
                summaryMaxImprisonmentMonths, s28IndictmentNoInjuryMonths, s28IndictmentInjuryMonths] <;>
    simp [Nat.min_def] <;>
    (try (constructor <;> (split <;> omega))) <;>
    (try (split <;> omega))

theorem s28_summary_fine_never_exceeds_200k_ceiling
    (kind : OffenceKind) (exempt : Bool) (fine impr : Nat) :
    ∃ cap, (evalCriminalOffenceS28 kind .summary exempt fine impr).maxFineCents = some cap ∧ cap ≤ 20000000 := by
  cases kind <;> cases exempt <;>
    dsimp only [evalCriminalOffenceS28, level6FineCents, s28InjurySummaryFineCents] <;>
    simp

/-! ## CLI Command Handler (`hk-rules cap161-medical ...`) -/

private def parseBoundedNat (name s : String) (maxVal : Nat) : Except String Nat :=
  match parseNatStrict s with
  | some n =>
    if n ≤ maxVal then .ok n else .error s!"{name} exceeds maximum {maxVal}: {s}"
  | none => .error s!"Invalid {name}: {s}"

private def parseReqBool (name s : String) : Except String Bool :=
  match parseBoolStrict s with
  | some b => .ok b
  | none => .error s!"Invalid {name}: {s}"

private def parseReqDate (name s : String) : Except String YMD :=
  match parseIsoStrict s with
  | some d => .ok d
  | none => .error s!"Invalid {name}: {s}"

def runCap161Cli (args : List String) : IO UInt32 := do
  let res : Except String String :=
    match args with
    | ["special_registration_pathway", evalDateStr, pathwayStr, instStr, hkprStr, rmqStr,
       qualStr, specStr, cmeStr, lrMStr, postMStr, preMStr, satStr] => do
      let evalDate ← parseReqDate "evaluation_date" evalDateStr
      let pathway ← match parseApplicantPathway pathwayStr with
        | some p => .ok p
        | none => .error s!"Invalid applicant_pathway: {pathwayStr}"
      let inst ← match parseEmployingInstitution instStr with
        | some i => .ok i
        | none => .error s!"Invalid employing_institution: {instStr}"
      let isHkpr ← parseReqBool "is_hk_permanent_resident" hkprStr
      let holdsRmq ← parseReqBool "holds_recognized_medical_qualification" rmqStr
      let regQual ← parseReqBool "registered_in_qualifying_place" qualStr
      let holdsSpec ← parseReqBool "holds_hkam_specialist_or_comparable" specStr
      let cmeOk ← parseReqBool "hkam_cme_compliant" cmeStr
      let lrM ← parseBoundedNat "limited_reg_full_time_months" lrMStr maxServiceMonths
      let postM ← parseBoundedNat "special_reg_post_specialist_months" postMStr maxServiceMonths
      let preM ← parseBoundedNat "special_reg_pre_specialist_months" preMStr maxServiceMonths
      let satCert ← parseReqBool "satisfactory_and_competent_certified" satStr
      let r := evalSpecialRegistration evalDate pathway inst isHkpr holdsRmq regQual holdsSpec cmeOk lrM postM preM satCert
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap161RuleId),
        ("mode", jStr "special_registration_pathway"),
        ("verification_tier", jStr cap161VerificationTier),
        ("evaluation_date", jStr (formatDate evalDate)),
        ("registration_regime", jStr r.registrationRegime),
        ("special_registration_in_force", jBool r.specialRegInForce),
        ("hkpr_restriction_active", jBool r.hkprRestrictionActive),
        ("limited_reg_max_validity_years", jNat r.limitedRegMaxValidityYears),
        ("special_reg_max_validity_years", jOptNat r.specialRegMaxValidityYears),
        ("applicant_pathway", jStr pathway.toSlug),
        ("employing_institution", jStr inst.toSlug),
        ("is_specified_institution_sch1b", jBool r.isSpecifiedInstitution),
        ("is_hk_permanent_resident", jBool isHkpr),
        ("holds_recognized_medical_qualification", jBool holdsRmq),
        ("registered_in_qualifying_place", jBool regQual),
        ("holds_hkam_specialist_or_comparable", jBool holdsSpec),
        ("hkam_cme_compliant", jBool cmeOk),
        ("limited_reg_full_time_months", jNat lrM),
        ("limited_reg_bridge_min_months", jNat limitedRegBridgeMinMonths),
        ("limited_reg_bridge_shortfall_months", jNat r.limitedRegBridgeShortfallMonths),
        ("special_reg_post_specialist_months", jNat postM),
        ("special_reg_pre_specialist_months", jNat preM),
        ("non_qualifying_prior_months", jNat r.nonQualifyingPriorMonths),
        ("full_reg_post_specialist_min_months", jNat specialRegPostSpecialistMinMonths),
        ("full_reg_post_specialist_shortfall_months", jNat r.fullRegPostSpecialistShortfallMonths),
        ("satisfactory_and_competent_certified", jBool satCert),
        ("special_registration_eligible", jBool r.specialRegEligible),
        ("full_registration_eligible", jBool r.fullRegEligible),
        ("exempt_from_licensing_exam_for_full_reg", jBool r.exemptFromLicensingExam),
        ("blocking_reasons", jStrList r.blockingReasons),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList specialRegTheorems),
        ("scope_note", jStr scopeSpecialReg)
      ])
    | ["cme_cycle_compliance", evalDateStr, trackStr, firstPcStr,
       y1aStr, y1pStr, y1sStr, y2aStr, y2pStr, y2sStr, y3aStr, y3pStr, y3sStr, priorStr] => do
      let evalDate ← parseReqDate "evaluation_date" evalDateStr
      let track ← match parseCmeTrack trackStr with
        | some t => .ok t
        | none => .error s!"Invalid cme_track: {trackStr}"
      let firstPc ← parseReqBool "is_first_time_pc_applicant" firstPcStr
      let y1a ← parseBoundedNat "year1_active_points" y1aStr maxCmePointsPerBucket
      let y1p ← parseBoundedNat "year1_passive_points" y1pStr maxCmePointsPerBucket
      let y1s ← parseBoundedNat "year1_self_study_points" y1sStr maxCmePointsPerBucket
      let y2a ← parseBoundedNat "year2_active_points" y2aStr maxCmePointsPerBucket
      let y2p ← parseBoundedNat "year2_passive_points" y2pStr maxCmePointsPerBucket
      let y2s ← parseBoundedNat "year2_self_study_points" y2sStr maxCmePointsPerBucket
      let y3a ← parseBoundedNat "year3_active_points" y3aStr maxCmePointsPerBucket
      let y3p ← parseBoundedNat "year3_passive_points" y3pStr maxCmePointsPerBucket
      let y3s ← parseBoundedNat "year3_self_study_points" y3sStr maxCmePointsPerBucket
      let prior ← parseBoundedNat "prior_cycle_excess_points" priorStr maxCmePointsPerBucket
      let r := evalCmeCycle evalDate track firstPc y1a y1p y1s y2a y2p y2s y3a y3p y3s prior
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap161RuleId),
        ("mode", jStr "cme_cycle_compliance"),
        ("verification_tier", jStr r.verificationTier),
        ("evaluation_date", jStr (formatDate evalDate)),
        ("cme_track", jStr track.toSlug),
        ("cme_legal_status", jStr r.cmeLegalStatus),
        ("is_first_time_pc_applicant", jBool firstPc),
        ("cycle_years", jNat cmeCycleYears),
        ("cycle_min_points", jNat cmeCycleMinPoints),
        ("carry_forward_allowed", jBool false),
        ("prior_cycle_excess_forfeited", jNat r.priorCycleExcessForfeited),
        ("year1_countable_points", jOptNat r.year1Countable),
        ("year2_countable_points", jOptNat r.year2Countable),
        ("year3_countable_points", jOptNat r.year3Countable),
        ("self_study_cap_per_year", jOptNat r.selfStudyCapPerYear),
        ("self_study_points_counted", jNat r.selfStudyCounted),
        ("self_study_points_excess", jNat r.selfStudyExcess),
        ("self_study_cap_applied", jBool r.selfStudyCapApplied),
        ("passive_cap_per_cycle", jOptNat r.passiveCapPerCycle),
        ("passive_points_counted", jNat r.passiveCounted),
        ("passive_points_excess", jNat r.passiveExcess),
        ("passive_cap_applied", jBool r.passiveCapApplied),
        ("cycle_countable_points", jNat r.cycleCountable),
        ("cycle_shortfall_points", jNat r.cycleShortfall),
        ("cycle_90_point_met", jBool r.cycle90Met),
        ("annual_certificate_min_points", jOptNat r.annualCertMin),
        ("annual_certificates_earned_count", jOptNat r.annualCertsEarned),
        ("all_three_years_met_30_point_benchmark", jOptBool r.allThreeYearsMet30),
        ("cme_certified_title_eligible", jOptBool r.cmeCertifiedTitleEligible),
        ("specialist_register_cme_satisfied", jOptBool r.specialistRegisterCmeSatisfied),
        ("pc_renewal_cme_gate_satisfied", jBool r.pcRenewalCmeGateSatisfied),
        ("hkam_college_self_study_stepdown_applied", jBool r.hkamSelfStudyStepdown),
        ("tier_stepdown_note", jOptStr r.tierStepdownNote),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList r.theorems),
        ("scope_note", jStr scopeCme),
        ("schedule_covered_until", jStr cmeCoveredUntilStr),
        ("schedule_coverage_complete", jBool r.scheduleCoverageComplete)
      ])
    | ["disciplinary_and_appeal", orderDateStr, reviewDateStr, kindStr, fineStr, suspStr,
       roleStr, councilInsuffStr, filingStr, holidaysCsv, covYearsCsv] => do
      let orderDate ← parseReqDate "order_date" orderDateStr
      let reviewOpt ←
        if reviewDateStr.isEmpty then
          .ok none
        else do
          let rd ← parseReqDate "review_determination_date" reviewDateStr
          if rd.toKey < orderDate.toKey then
            .error "review_determination_date cannot precede order_date."
          else
            .ok (some rd)
      let anchor := match reviewOpt with | some rd => rd | none => orderDate
      let kind ← match parseProposedOrderKind kindStr with
        | some k => .ok k
        | none => .error s!"Invalid proposed_order_kind: {kindStr}"
      let fine ← parseBoundedNat "proposed_fine_cents" fineStr maxFineCents
      let susp ← parseBoundedNat "suspension_period_months" suspStr maxSuspensionMonths
      let role ← match parseAppellantRole roleStr with
        | some r => .ok r
        | none => .error s!"Invalid appellant_role: {roleStr}"
      let councilInsuff ← parseReqBool "council_considers_insufficient_for_public_protection" councilInsuffStr
      let filingOpt ←
        if filingStr.isEmpty then
          .ok none
        else do
          let fd ← parseReqDate "appeal_filing_date" filingStr
          if fd.toKey < anchor.toKey then
            .error "appeal_filing_date cannot precede the s. 26(3)/(3A) appeal clock anchor date."
          else
            .ok (some fd)
      let holDays ← parseDateCsvDayNums holidaysCsv
      let covYears ← parseNatCsv covYearsCsv
      let r := evalDisciplinaryAndAppeal orderDate reviewOpt kind fine susp role councilInsuff filingOpt holDays covYears
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap161RuleId),
        ("mode", jStr "disciplinary_and_appeal"),
        ("verification_tier", jStr r.verificationTier),
        ("order_date", jStr (formatDate orderDate)),
        ("review_determination_date", jOptStr (reviewOpt.map formatDate)),
        ("appeal_clock_anchor_date", jStr (formatDate r.anchorDate)),
        ("disciplinary_body", jStr r.disciplinaryBody),
        ("ord18_2026_in_force", jBool r.ord18InForce),
        ("proposed_order_kind", jStr kind.toSlug),
        ("proposed_fine_cents", jNat fine),
        ("statutory_s21_fine_ceiling_cents", jNat s21MonetaryFineCeilingCents),
        ("monetary_fine_power_exists", jBool false),
        ("compensation_power_exists", jBool false),
        ("suspension_period_months", jNat susp),
        ("s21_suspended_order_max_months", jNat s21SuspendedOrderMaxMonths),
        ("order_within_s21_powers", jBool r.orderWithinS21Powers),
        ("invalidity_reasons", jStrList r.invalidityReasons),
        ("appeal_window_months", jNat s26AppealWindowMonths),
        ("raw_appeal_deadline_date", jStr (formatDate r.rawAppealDeadline)),
        ("appeal_deadline_date", jStr (formatDate r.appealDeadline)),
        ("appeal_deadline_rollover_applied", jBool r.rolloverApplied),
        ("appellant_role", jStr role.toSlug),
        ("council_considers_insufficient_for_public_protection", jBool councilInsuff),
        ("appellant_has_s26_standing", jBool r.appellantHasStanding),
        ("appeal_filing_date", jOptStr (filingOpt.map formatDate)),
        ("appeal_within_1m_window", jOptBool r.appealWithin1m),
        ("appeal_competent_and_timely", jOptBool r.appealCompetentAndTimely),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList r.theorems),
        ("scope_note", jStr scopeDisciplinary),
        ("holiday_coverage_years", jNatList covYears),
        ("holiday_coverage_complete", jBool r.holidayCoverageComplete)
      ])
    | ["criminal_offence_s28", kindStr, cmodeStr, exemptStr, fineStr, imprStr] => do
      let kind ← match parseOffenceKind kindStr with
        | some k => .ok k
        | none => .error s!"Invalid offence_kind: {kindStr}"
      let cmode ← match parseConvictionMode cmodeStr with
        | some m => .ok m
        | none => .error s!"Invalid conviction_mode: {cmodeStr}"
      let exempt ← parseReqBool "exempt_under_s28_3" exemptStr
      let fine ← parseBoundedNat "proposed_fine_cents" fineStr maxFineCents
      let impr ← parseBoundedNat "proposed_imprisonment_months" imprStr maxImprisonmentMonths
      let r := evalCriminalOffenceS28 kind cmode exempt fine impr
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap161RuleId),
        ("mode", jStr "criminal_offence_s28"),
        ("verification_tier", jStr cap161VerificationTier),
        ("offence_kind", jStr kind.toSlug),
        ("conviction_mode", jStr cmode.toSlug),
        ("exempt_under_s28_3", jBool exempt),
        ("exemption_applies", jBool r.exemptionApplies),
        ("offence_committed", jBool r.offenceCommitted),
        ("indictment_route_available", jBool r.indictmentRouteAvailable),
        ("conviction_mode_valid", jBool r.convictionModeValid),
        ("fine_cap_applicable", jBool r.fineCapApplicable),
        ("max_statutory_fine_cents", jOptNat r.maxFineCents),
        ("max_imprisonment_months", jOptNat r.maxImprisonmentMonths),
        ("proposed_fine_cents", jNat fine),
        ("proposed_imprisonment_months", jNat impr),
        ("fine_within_ceiling", jBool r.fineWithinCeiling),
        ("fine_excess_cents", jNat r.fineExcessCents),
        ("imprisonment_within_ceiling", jBool r.imprisonmentWithinCeiling),
        ("imprisonment_excess_months", jNat r.imprisonmentExcessMonths),
        ("sentence_within_statutory_ceilings", jBool r.sentenceWithinCeilings),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList offenceTheorems),
        ("scope_note", jStr scopeOffence)
      ])
    | _ =>
      .error "Usage: hk-rules cap161-medical <special_registration_pathway|cme_cycle_compliance|disciplinary_and_appeal|criminal_offence_s28> <args...>"
  match res with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap161-medical", runCap161Cli)
]

end HKRules.Rules.Cap161.MedicalRegistrationCpd
