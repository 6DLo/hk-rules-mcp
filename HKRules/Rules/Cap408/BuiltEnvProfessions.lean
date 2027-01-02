/-
  HKRules.Rules.Cap408.BuiltEnvProfessions
  Clean-room formalization of Hong Kong built-environment professional registration statutes:
  - Architects Registration Ordinance (Cap. 408; commenced 1990-05-04; +1 section shift due to s. 3)
  - Engineers Registration Ordinance (Cap. 409; commenced 1990-05-04; discipline-specific)
  - Surveyors Registration Ordinance (Cap. 417; commenced 1991-07-19; division-specific)
  Together with Ord. No. 33 of 1997 (eff. 1997-05-02), Ord. No. 10 of 2005 (eff. 2005-07-08),
  Ord. No. 25 of 2008 (eff. 2008-07-11), Cap. 1 s. 71(1)(a)-(b), Cap. 221 Sch. 8, and Cap. 484 s. 24.

  Four disjoint statutory modes:
  1. `registration_eligibility` — Cap. 408 s. 13 / Cap. 409 s. 12 / Cap. 417 s. 12 six cumulative
     criteria (HKIA/HKIE/HKIS or equivalent body / exam + Registration Committee under 408 s. 17 /
     409,417 s. 16; 12m relevant HK experience; ordinary residence overridden by >= 24m absence
     under 408 s. 20(2) / 409,417 s. 19(2); non-preclusion; competence declaration; fit & proper;
     branch requirement for Cap. 409/417 only; disclosure shield under 408 s. 21(2) / 409,417 s. 20(2)).
  2. `renewal_lapse_and_removal` — 12m validity, [expiry - 3m, expiry - 28d] renewal window,
     automatic deemed removal from register on expiry, non-curative extension under 408 s. 16(7) /
     409,417 s. 15(7), leaving-HK notice (> 6m), 28d particulars change notice (zero fee), and
     28d prepaid registered-post pre-removal notice with remedy bar and zero fee refund.
  3. `disciplinary_inquiry_and_appeal` — >= 3 inquiry committee members, >= 28d hearing notice,
     non-overlapping review committee, zero statutory fine ceiling (costs order only from 1997-05-02
     on unjust-and-inequitable finding as civil debt), <= 24m suspended order cap, mandatory newspaper
     publication for (a)-(e) only (excluding oral admonition (f) and costs (g)), 3-month Court of Appeal
     appeal window & removal stay, and post-2005-07-08 28-day CFA leave finality window.
  4. `title_and_criminal_offence` — Cap. 408 ss. 3, 30, 31 vs Cap. 409/417 ss. 20(1)(e), 29, 30
     protected title asymmetry (bare "architect" protected subject to non-building & overseas-member
     carve-outs vs bare "engineer"/"surveyor" unrestricted; mandatory qualifying branch for R.P.E./R.P.S.;
     corporate supervision rules; Level 5 HK$50,000 fine + 12m imprisonment criminal ceiling).

  Exact integer arithmetic; pure Lean 4.36.0 with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap408.BuiltEnvProfessions

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover
  (toDayNum fromDayNum isSaturdayDay isBlockedDay rolloverDayNum)

/-! ## Statutory Constants & Cutoffs -/

def ruleId : String :=
  "public_gates.cap408.built_env_professions"

def cap408Cap409Commencement : YMD :=
  { year := 1990, month := 5, day := 4 }

def cap417Commencement : YMD :=
  { year := 1991, month := 7, day := 19 }

def ord33_1997Cutoff : YMD :=
  { year := 1997, month := 5, day := 2 }

def ord10_2005Cutoff : YMD :=
  { year := 2005, month := 7, day := 8 }

def ord25_2008Cutoff : YMD :=
  { year := 2008, month := 7, day := 11 }

def ord18_2016JudiciaryCutoff : YMD :=
  { year := 2017, month := 1, day := 3 }

def ord18_2016JudiciaryCutoffDay : Nat :=
  toDayNum ord18_2016JudiciaryCutoff

def minSupportedYear : Nat := 1900
def maxSupportedYear : Nat := 2100
def maxExperienceMonths : Nat := 1200
def maxAbsenceMonths : Nat := 1200
def maxInquiryCommitteeSize : Nat := 50
def maxSuspensionMonths : Nat := 120
def maxCfaLeaveExtensionDays : Nat := 3650
def maxWeatherDates : Nat := 62
def rolloverFuel : Nat := 366

def hkExperienceMinMonthsConst : Nat := 12
def registrationValidityMonthsConst : Nat := 12
def renewalEarliestMonthsPriorConst : Nat := 3
def renewalLatestDaysPriorConst : Nat := 28
def leavingHkNoticeOverMonthsConst : Nat := 6
def nonOrdinaryResidenceAbsenceMonthsConst : Nat := 24
def particularsChangeNoticeDaysConst : Nat := 28
def preRemovalNoticeDaysConst : Nat := 28
def inquiryCommitteeMinMembersConst : Nat := 3
def inquiryHearingNoticeMinDaysConst : Nat := 28
def suspendedOrderMaxMonthsConst : Nat := 24
def disciplinaryMaxFineCentsConst : Nat := 0
def appealWindowMonthsConst : Nat := 3
def cfaLeaveSpecifiedPeriodDaysConst : Nat := 28
def criminalMaxFineCentsConst : Nat := 5000000
def criminalMaxImprisonmentMonthsConst : Nat := 12

def mode1Theorems : List String := [
  "HKRules.Rules.Cap408.BuiltEnvProfessions.cap408_sections_shift_plus_one_over_409_and_417",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_pre_commencement_always_ineligible",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_hk_experience_below_12m_ineligible",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_two_year_absence_overrides_ordinary_residence",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_committee_required_iff_non_institute_pathway_and_nonbinding",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_cap409_cap417_require_branch_cap408_does_not"
]

def mode2Theorems : List String := [
  "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_expiry_is_12m_and_latest_is_28d_before",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_no_pre_expiry_application_deemed_off_register",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_late_pre_expiry_lapses_unless_extended_and_paid",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_extension_never_cures_other_ordinance_offence",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.leaving_hk_notice_strictly_over_6m_and_removal_bar_at_24m",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.removal_remedy_always_blocks_and_no_fee_refund",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_holiday_coverage_stepdown_honesty"
]

def mode3Theorems : List String := [
  "HKRules.Rules.Cap408.BuiltEnvProfessions.disciplinary_zero_statutory_fine_always",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.disciplinary_inquiry_requires_28d_notice_3_members_and_independent_review",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.disciplinary_suspension_capped_at_24m_and_costs_requires_1997_and_unjust_finding",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.disciplinary_publication_excludes_oral_admonition_and_costs",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.appeal_window_is_3_months_and_jurisdiction_bar_iff_timely",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.cfa_further_appeal_available_iff_post_2005_and_28d_specified_period",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.appeal_post_2017_saturday_rolls_court_office_and_coverage_stepdown"
]

def mode4Theorems : List String := [
  "HKRules.Rules.Cap408.BuiltEnvProfessions.offence_pre_commencement_zero_penalty",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.offence_criminal_penalty_always_level5_and_12m",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.cap408_bare_architect_protected_cap409_417_bare_generic_not_restricted",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.cap408_non_building_and_overseas_exemptions_prevent_title_offence",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.cap408_carveouts_never_exempt_registered_titles_or_advertising",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.corporate_supervision_conjunctive_and_multidisciplinary_requires_full_time_control",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.cap409_417_wrong_or_missing_branch_triggers_restraint_and_disciplinary_risk",
  "HKRules.Rules.Cap408.BuiltEnvProfessions.witness_reasonable_excuse_defeats_criminal_liability_only"
]

/-! ## Domain Enums & Exact Section-Number Routing -/

inductive BuiltEnvOrdinance where
  | cap408Arb
  | cap409Erb
  | cap417Srb
  deriving Repr, DecidableEq

def BuiltEnvOrdinance.toSlug : BuiltEnvOrdinance → String
  | .cap408Arb => "cap408_arb"
  | .cap409Erb => "cap409_erb"
  | .cap417Srb => "cap417_srb"

def parseOrdinance : String → Option BuiltEnvOrdinance
  | "cap408_arb" => some .cap408Arb
  | "cap409_erb" => some .cap409Erb
  | "cap417_srb" => some .cap417Srb
  | _ => none

def BuiltEnvOrdinance.cap : BuiltEnvOrdinance → String
  | .cap408Arb => "Cap. 408"
  | .cap409Erb => "Cap. 409"
  | .cap417Srb => "Cap. 417"

def BuiltEnvOrdinance.commencementDate : BuiltEnvOrdinance → YMD
  | .cap408Arb => cap408Cap409Commencement
  | .cap409Erb => cap408Cap409Commencement
  | .cap417Srb => cap417Commencement

def BuiltEnvOrdinance.sectionShift : BuiltEnvOrdinance → Nat
  | .cap408Arb => 1
  | .cap409Erb => 0
  | .cap417Srb => 0

def BuiltEnvOrdinance.requiresBranch : BuiltEnvOrdinance → Bool
  | .cap408Arb => false
  | .cap409Erb => true
  | .cap417Srb => true

def BuiltEnvOrdinance.bareGenericTitleProtected : BuiltEnvOrdinance → Bool
  | .cap408Arb => true
  | .cap409Erb => false
  | .cap417Srb => false

def BuiltEnvOrdinance.protectedTitles : BuiltEnvOrdinance → List String
  | .cap408Arb => ["architect", "registered architect", "R.A."]
  | .cap409Erb => ["registered professional engineer", "R.P.E."]
  | .cap417Srb => ["registered professional surveyor", "R.P.S."]

inductive SectionTopic where
  | register
  | qualifications
  | acceptanceRefusal
  | expiryRenewal
  | registrationCommittee
  | leavingHk
  | removal
  | disciplinaryOffences
  | inquiryCommittee
  | disciplinaryOrders
  | reviewCommittee
  | serviceOfOrders
  | publication
  | appeal
  | useOfTitle
  | offences
  deriving Repr, DecidableEq

def SectionTopic.baseSectionNum : SectionTopic → Nat
  | .register => 11
  | .qualifications => 12
  | .acceptanceRefusal => 14
  | .expiryRenewal => 15
  | .registrationCommittee => 16
  | .leavingHk => 18
  | .removal => 19
  | .disciplinaryOffences => 20
  | .inquiryCommittee => 21
  | .disciplinaryOrders => 23
  | .reviewCommittee => 25
  | .serviceOfOrders => 26
  | .publication => 27
  | .appeal => 28
  | .useOfTitle => 29
  | .offences => 30

def sectionNumFor (ord : BuiltEnvOrdinance) (topic : SectionTopic) : Nat :=
  topic.baseSectionNum + ord.sectionShift

def sectionRefFor (ord : BuiltEnvOrdinance) (topic : SectionTopic) : String :=
  s!"{ord.cap} s. {sectionNumFor ord topic}"

inductive QualificationPathway where
  | hkInstituteMember
  | acceptedEquivalentBody
  | acceptedExamTrainingExperience
  | unqualified
  deriving Repr, DecidableEq

def QualificationPathway.toSlug : QualificationPathway → String
  | .hkInstituteMember => "hk_institute_member"
  | .acceptedEquivalentBody => "accepted_equivalent_body"
  | .acceptedExamTrainingExperience => "accepted_exam_training_experience"
  | .unqualified => "unqualified"

def parseQualificationPathway : String → Option QualificationPathway
  | "hk_institute_member" => some .hkInstituteMember
  | "accepted_equivalent_body" => some .acceptedEquivalentBody
  | "accepted_exam_training_experience" => some .acceptedExamTrainingExperience
  | "unqualified" => some .unqualified
  | _ => none

inductive ActionKind where
  | disciplinaryOrder
  | refusalOfRegistration
  | refusalOfRenewal
  deriving Repr, DecidableEq

def ActionKind.toSlug : ActionKind → String
  | .disciplinaryOrder => "disciplinary_order"
  | .refusalOfRegistration => "refusal_of_registration"
  | .refusalOfRenewal => "refusal_of_renewal"

def parseActionKind : String → Option ActionKind
  | "disciplinary_order" => some .disciplinaryOrder
  | "refusal_of_registration" => some .refusalOfRegistration
  | "refusal_of_renewal" => some .refusalOfRenewal
  | _ => none

inductive DisciplinaryOrderType where
  | removePermanent
  | removeFixedPeriod
  | writtenReprimand
  | suspendedOrder
  | reapplicationBar
  | oralAdmonition
  | costsOrder
  | monetaryFine
  deriving Repr, DecidableEq

def DisciplinaryOrderType.toSlug : DisciplinaryOrderType → String
  | .removePermanent => "remove_permanent"
  | .removeFixedPeriod => "remove_fixed_period"
  | .writtenReprimand => "written_reprimand"
  | .suspendedOrder => "suspended_order"
  | .reapplicationBar => "reapplication_bar"
  | .oralAdmonition => "oral_admonition"
  | .costsOrder => "costs_order"
  | .monetaryFine => "monetary_fine"

def parseDisciplinaryOrderType : String → Option DisciplinaryOrderType
  | "remove_permanent" => some .removePermanent
  | "remove_fixed_period" => some .removeFixedPeriod
  | "written_reprimand" => some .writtenReprimand
  | "suspended_order" => some .suspendedOrder
  | "reapplication_bar" => some .reapplicationBar
  | "oral_admonition" => some .oralAdmonition
  | "costs_order" => some .costsOrder
  | "monetary_fine" => some .monetaryFine
  | _ => none

def DisciplinaryOrderType.isPublishableUnderS28OrS27 : DisciplinaryOrderType → Bool
  | .removePermanent => true
  | .removeFixedPeriod => true
  | .writtenReprimand => true
  | .suspendedOrder => true
  | .reapplicationBar => true
  | .oralAdmonition => false
  | .costsOrder => false
  | .monetaryFine => false

inductive OffenceConduct where
  | useBareGenericTitle
  | useRegisteredTitleOrInitials
  | useRegisteredTitleMissingOrWrongBranch
  | firmOrCompanyTitleUse
  | advertisingAsRegistered
  | fraudulentOrFalseRegistration
  | falsificationOrImpersonation
  | falseHkOrdinaryResidenceClaim
  | inquiryWitnessDefaultOrRefusal
  deriving Repr, DecidableEq

def OffenceConduct.toSlug : OffenceConduct → String
  | .useBareGenericTitle => "use_bare_generic_title"
  | .useRegisteredTitleOrInitials => "use_registered_title_or_initials"
  | .useRegisteredTitleMissingOrWrongBranch => "use_registered_title_missing_or_wrong_branch"
  | .firmOrCompanyTitleUse => "firm_or_company_title_use"
  | .advertisingAsRegistered => "advertising_as_registered"
  | .fraudulentOrFalseRegistration => "fraudulent_or_false_registration"
  | .falsificationOrImpersonation => "falsification_or_impersonation"
  | .falseHkOrdinaryResidenceClaim => "false_hk_ordinary_residence_claim"
  | .inquiryWitnessDefaultOrRefusal => "inquiry_witness_default_or_refusal"

def parseOffenceConduct : String → Option OffenceConduct
  | "use_bare_generic_title" => some .useBareGenericTitle
  | "use_registered_title_or_initials" => some .useRegisteredTitleOrInitials
  | "use_registered_title_missing_or_wrong_branch" => some .useRegisteredTitleMissingOrWrongBranch
  | "firm_or_company_title_use" => some .firmOrCompanyTitleUse
  | "advertising_as_registered" => some .advertisingAsRegistered
  | "fraudulent_or_false_registration" => some .fraudulentOrFalseRegistration
  | "falsification_or_impersonation" => some .falsificationOrImpersonation
  | "false_hk_ordinary_residence_claim" => some .falseHkOrdinaryResidenceClaim
  | "inquiry_witness_default_or_refusal" => some .inquiryWitnessDefaultOrRefusal
  | _ => none

/-! ## Pure Calendar & Holiday Helpers -/

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let totalM := d.year * 12 + (d.month - 1) + months
  let ny := totalM / 12
  let nm := totalM % 12 + 1
  { year := ny, month := nm, day := min d.day (daysInMonth ny nm) }

def subMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let totalM := d.year * 12 + (d.month - 1) - months
  let ny := totalM / 12
  let nm := totalM % 12 + 1
  { year := ny, month := nm, day := min d.day (daysInMonth ny nm) }

def rolloverDay (holDays weatherDays : List Nat) (rawDay : Nat) : Nat :=
  match rolloverDayNum holDays weatherDays rolloverFuel rawDay with
  | some (eff, _) => eff
  | none => rawDay

/-- Court Registry closure day: on/after 2017-01-03 (Ord. No. 18 of 2016; Cap. 4A O. 3 r. 4;
    Cap. 1 s. 71(1A) & (2)), High Court & CFA Registries are closed on Saturdays in addition to
    Sundays, general holidays, and gale/black-rainstorm warning days. -/
def isCourtClosedDay (holDays weatherDays : List Nat) (z : Nat) : Bool :=
  isBlockedDay holDays weatherDays z ||
    (decide (z ≥ ord18_2016JudiciaryCutoffDay) && isSaturdayDay z)

def rolloverCourtDayNum (holDays weatherDays : List Nat) : Nat → Nat → Option (Nat × Nat)
  | 0, cur =>
    if isCourtClosedDay holDays weatherDays cur then none else some (cur, 0)
  | fuel + 1, cur =>
    if isCourtClosedDay holDays weatherDays cur then
      match rolloverCourtDayNum holDays weatherDays fuel (cur + 1) with
      | some (finalDay, steps) => some (finalDay, steps + 1)
      | none => none
    else
      some (cur, 0)

def rolloverCourtDay (holDays weatherDays : List Nat) (rawDay : Nat) : Nat :=
  match rolloverCourtDayNum holDays weatherDays rolloverFuel rawDay with
  | some (eff, _) => eff
  | none => rawDay

def insertSortedUnique (x : Nat) : List Nat → List Nat
  | [] => [x]
  | h :: t =>
    if x < h then x :: h :: t
    else if x == h then h :: t
    else h :: insertSortedUnique x t

def sortUniqueNats (xs : List Nat) : List Nat :=
  xs.foldl (fun acc x => insertSortedUnique x acc) []

def yearsCovered (checkedYears covYears : List Nat) : Bool :=
  checkedYears.all (fun y => covYears.contains y)

def coverageGuardTriple (checkedYears covYears : List Nat) :
    Option (List Nat) × Option Bool × VerificationTier :=
  if checkedYears.isEmpty then
    (none, none, .tier3Lean4Proved)
  else
    let ok := yearsCovered checkedYears covYears
    (some (sortUniqueNats covYears), some ok, if ok then .tier3Lean4Proved else .tier1OfficialVectors)

def tierFromCovOk (covOk : Bool) : VerificationTier :=
  if covOk then .tier3Lean4Proved else .tier1OfficialVectors

/-! ## Mode 1: Registration Eligibility (`Cap. 408 s. 13`, `Cap. 409 s. 12`, `Cap. 417 s. 12`) -/

structure RegistrationEligibilityResult where
  ordinanceInForce : Bool
  qualificationMet : Bool
  registrationCommitteeReviewRequired : Bool
  boardBoundByCommitteeRecommendation : Bool
  hkExperienceMet : Bool
  hkExperienceMonthsShort : Nat
  twoYearAbsenceBarTriggered : Bool
  ordinaryResidenceEffective : Bool
  disciplineOrDivisionRequirementApplicable : Bool
  disciplineOrDivisionMet : Bool
  statutoryMinimumCriteriaMet : Bool
  discretionaryRefusalGroundPresent : Bool
  disclosureShieldAvailable : Bool
  eligibleForRegistration : Bool
  reasonsRequiredIfRejected : Bool
  refusalAppealWindowMonths : Nat
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalRegistrationEligibility
    (ord : BuiltEnvOrdinance)
    (appDate : YMD)
    (pathway : QualificationPathway)
    (hkExpMonths : Nat)
    (ordinarilyResidentHk : Bool)
    (absenceMonths : Nat)
    (precludedByPartIV : Bool)
    (competenceDeclSigned : Bool)
    (fitAndProper : Bool)
    (disreputeConvictionImprisonment : Bool)
    (priorMisconductOrNeglect : Bool)
    (disclosedAdverseHistory : Bool)
    (branchSpecified : Bool) : RegistrationEligibilityResult :=
  let inForce := decide (appDate.toKey ≥ ord.commencementDate.toKey)
  let qualMet :=
    match pathway with
    | .unqualified => false
    | _ => true
  let commReq :=
    match pathway with
    | .acceptedEquivalentBody | .acceptedExamTrainingExperience => true
    | _ => false
  let expMet := decide (hkExpMonths ≥ hkExperienceMinMonthsConst)
  let expShort := if hkExpMonths < hkExperienceMinMonthsConst then hkExperienceMinMonthsConst - hkExpMonths else 0
  let twoYrBar := decide (absenceMonths ≥ nonOrdinaryResidenceAbsenceMonthsConst)
  let effRes := ordinarilyResidentHk && !twoYrBar
  let branchApp := ord.requiresBranch
  let branchMet := if branchApp then branchSpecified else true
  let minCriteria :=
    inForce && qualMet && expMet && effRes && (!precludedByPartIV) &&
      competenceDeclSigned && fitAndProper && branchMet
  let discGround := disreputeConvictionImprisonment || priorMisconductOrNeglect
  let shield := inForce && discGround && disclosedAdverseHistory
  {
    ordinanceInForce := inForce
    qualificationMet := qualMet
    registrationCommitteeReviewRequired := commReq
    boardBoundByCommitteeRecommendation := false
    hkExperienceMet := expMet
    hkExperienceMonthsShort := expShort
    twoYearAbsenceBarTriggered := twoYrBar
    ordinaryResidenceEffective := effRes
    disciplineOrDivisionRequirementApplicable := branchApp
    disciplineOrDivisionMet := branchMet
    statutoryMinimumCriteriaMet := minCriteria
    discretionaryRefusalGroundPresent := discGround
    disclosureShieldAvailable := shield
    eligibleForRegistration := minCriteria
    reasonsRequiredIfRejected := inForce
    refusalAppealWindowMonths := if inForce then appealWindowMonthsConst else 0
    verificationTier := .tier3Lean4Proved
  }

/-! ## Mode 2: Renewal, Lapse & Removal (`Cap. 408 ss. 12, 16, 19, 20`; `Cap. 409/417 ss. 11, 15, 18, 19`) -/

structure RenewalLapseRemovalResult where
  ordinanceInForce : Bool
  expiryDate : Option YMD
  renewalWindowEarliestDate : Option YMD
  renewalWindowLatestDate : Option YMD
  renewalStatus : String
  renewalTimely : Option Bool
  deemedNotOnRegisterFromExpiry : Bool
  boardMayExtendTimeWithFee : Bool
  otherOrdinanceOffenceCuredByExtension : Bool
  boardMayRequireReapplication : Bool
  leavingHkNoticeRequired : Bool
  twoYearAbsenceRemovalGround : Bool
  amendmentFeeProhibited : Bool
  rawParticularsDeadline : Option YMD
  effectiveParticularsDeadline : Option YMD
  particularsRolloverApplied : Bool
  particularsNotifiedTimely : Option Bool
  particularsDaysRemaining : Nat
  particularsDaysLate : Nat
  rawRemovalNoticeExpiry : Option YMD
  effectiveRemovalNoticeExpiry : Option YMD
  removalNoticeRolloverApplied : Bool
  earliestLawfulRemovalDate : Option YMD
  removalBlockedByRemedy : Bool
  removalPermittedOnEvalDate : Bool
  feeRefundEntitled : Bool
  holidayCoverageYears : Option (List Nat)
  holidayCoverageComplete : Option Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalRenewalLapseRemoval
    (ord : BuiltEnvOrdinance)
    (regStartDate evalDate : YMD)
    (renewalAppDate? : Option YMD)
    (renewalFeePaid : Bool)
    (extensionGranted : Bool)
    (absenceMonths : Nat)
    (particularsChangeDate? : Option YMD)
    (particularsNotifiedDate? : Option YMD)
    (removalNoticePostedDate? : Option YMD)
    (defectRemedied : Bool)
    (holDays weatherDays covYears : List Nat) : RenewalLapseRemovalResult :=
  let inForce := decide (regStartDate.toKey ≥ ord.commencementDate.toKey)
  if !inForce then
    {
      ordinanceInForce := false
      expiryDate := none
      renewalWindowEarliestDate := none
      renewalWindowLatestDate := none
      renewalStatus := "ordinance_not_in_force"
      renewalTimely := none
      deemedNotOnRegisterFromExpiry := false
      boardMayExtendTimeWithFee := false
      otherOrdinanceOffenceCuredByExtension := false
      boardMayRequireReapplication := false
      leavingHkNoticeRequired := false
      twoYearAbsenceRemovalGround := false
      amendmentFeeProhibited := false
      rawParticularsDeadline := none
      effectiveParticularsDeadline := none
      particularsRolloverApplied := false
      particularsNotifiedTimely := none
      particularsDaysRemaining := 0
      particularsDaysLate := 0
      rawRemovalNoticeExpiry := none
      effectiveRemovalNoticeExpiry := none
      removalNoticeRolloverApplied := false
      earliestLawfulRemovalDate := none
      removalBlockedByRemedy := false
      removalPermittedOnEvalDate := false
      feeRefundEntitled := false
      holidayCoverageYears := none
      holidayCoverageComplete := none
      verificationTier := .tier3Lean4Proved
    }
  else
    let expDate := addMonthsClamped regStartDate registrationValidityMonthsConst
    let expDay := toDayNum expDate
    let earliestDate := subMonthsClamped expDate renewalEarliestMonthsPriorConst
    let earliestDay := toDayNum earliestDate
    let latestDay := expDay - renewalLatestDaysPriorConst
    let latestDate := fromDayNum latestDay
    let evalDay := toDayNum evalDate
    let (status, timely?, deemedOff, mayExtend) : String × Option Bool × Bool × Bool :=
      match renewalAppDate? with
      | some appD =>
        let appDay := toDayNum appD
        if appDay < earliestDay then
          ("too_early", some false, decide (evalDay ≥ expDay), false)
        else if appDay ≤ latestDay then
          if renewalFeePaid then
            ("timely_in_window", some true, false, false)
          else
            ("fee_unpaid_incomplete", some false, decide (evalDay ≥ expDay), decide (evalDay > latestDay))
        else if appDay < expDay then
          if extensionGranted && renewalFeePaid then
            ("late_before_expiry_extended_by_board", some false, false, true)
          else
            ("late_before_expiry_needs_extension", some false, decide (evalDay ≥ expDay), true)
        else
          ("post_expiry_lapsed", some false, decide (evalDay ≥ expDay), true)
      | none =>
        if evalDay ≥ expDay then
          ("lapsed_not_on_register", none, true, true)
        else if evalDay > latestDay then
          ("missed_28d_cutoff_pre_expiry", none, false, true)
        else if evalDay ≥ earliestDay then
          ("window_open", none, false, false)
        else
          ("active_pre_window", none, false, false)
    let leavingReq := decide (absenceMonths > leavingHkNoticeOverMonthsConst)
    let twoYrRem := decide (absenceMonths ≥ nonOrdinaryResidenceAbsenceMonthsConst)
    let (rawPart?, effPart?, partRoll, partTimely?, partRem, partLate, partYears) :
        Option YMD × Option YMD × Bool × Option Bool × Nat × Nat × List Nat :=
      match particularsChangeDate? with
      | some chgD =>
        let rawDay := toDayNum chgD + particularsChangeNoticeDaysConst
        let rawYmd := fromDayNum rawDay
        let effDay := rolloverDay holDays weatherDays rawDay
        let effYmd := fromDayNum effDay
        let roll := decide (effDay > rawDay)
        let (t?, rem, late) :=
          match particularsNotifiedDate? with
          | some nD =>
            let nDay := toDayNum nD
            if nDay ≤ effDay then
              (some true, effDay - nDay, 0)
            else
              (some false, 0, nDay - effDay)
          | none => (none, 0, 0)
        (some rawYmd, some effYmd, roll, t?, rem, late, [rawYmd.year, effYmd.year])
      | none =>
        (none, none, false, none, 0, 0, [])
    let (rawRem?, effRem?, remRoll, earliestRem?, remBlocked, remPermitted, remYears) :
        Option YMD × Option YMD × Bool × Option YMD × Bool × Bool × List Nat :=
      match removalNoticePostedDate? with
      | some postD =>
        let rawDay := toDayNum postD + preRemovalNoticeDaysConst
        let rawYmd := fromDayNum rawDay
        let effDay := rolloverDay holDays weatherDays rawDay
        let effYmd := fromDayNum effDay
        let roll := decide (effDay > rawDay)
        let earliestLawfulDay := effDay + 1
        let earliestLawfulYmd := fromDayNum earliestLawfulDay
        let permitted := decide (evalDay ≥ earliestLawfulDay) && !defectRemedied
        (some rawYmd, some effYmd, roll, some earliestLawfulYmd, defectRemedied, permitted,
          [rawYmd.year, effYmd.year])
      | none =>
        (none, none, false, none, false, false, [])
    let allChecked := sortUniqueNats (partYears ++ remYears)
    let (covYrs?, covOk?, tier) := coverageGuardTriple allChecked covYears
    {
      ordinanceInForce := true
      expiryDate := some expDate
      renewalWindowEarliestDate := some earliestDate
      renewalWindowLatestDate := some latestDate
      renewalStatus := status
      renewalTimely := timely?
      deemedNotOnRegisterFromExpiry := deemedOff
      boardMayExtendTimeWithFee := mayExtend
      otherOrdinanceOffenceCuredByExtension := false
      boardMayRequireReapplication := deemedOff
      leavingHkNoticeRequired := leavingReq
      twoYearAbsenceRemovalGround := twoYrRem
      amendmentFeeProhibited := true
      rawParticularsDeadline := rawPart?
      effectiveParticularsDeadline := effPart?
      particularsRolloverApplied := partRoll
      particularsNotifiedTimely := partTimely?
      particularsDaysRemaining := partRem
      particularsDaysLate := partLate
      rawRemovalNoticeExpiry := rawRem?
      effectiveRemovalNoticeExpiry := effRem?
      removalNoticeRolloverApplied := remRoll
      earliestLawfulRemovalDate := earliestRem?
      removalBlockedByRemedy := remBlocked
      removalPermittedOnEvalDate := remPermitted
      feeRefundEntitled := false
      holidayCoverageYears := covYrs?
      holidayCoverageComplete := covOk?
      verificationTier := tier
    }

/-! ## Mode 3: Disciplinary Inquiry & Court of Appeal / CFA Appeal (`Cap. 408 ss. 21-29`; `Cap. 409/417 ss. 20-28`) -/

structure DisciplinaryAppealResult where
  ordinanceInForce : Bool
  disciplinaryMaxFineCents : Nat
  inquiryCommitteeSizeValid : Option Bool
  reviewCommitteeIndependent : Option Bool
  hearingNoticeDaysGiven : Option Nat
  hearingNoticeValid : Option Bool
  orderStatutorilyAuthorized : Option Bool
  costsRecoverableAsCivilDebt : Bool
  costsTaxationScaleRegime : Option String
  mandatoryNewspaperPublication : Bool
  rawAppealDeadline : Option YMD
  effectiveAppealDeadline : Option YMD
  appealRolloverApplied : Bool
  appealTimely : Option Bool
  appealDaysRemaining : Nat
  appealDaysLate : Nat
  courtOfAppealHasPowerToHear : Option Bool
  removalStayEndDateNoAppeal : Option YMD
  cfaFurtherAppealAvailable : Bool
  cfaLeaveSpecifiedPeriodDays : Option Nat
  rawCfaLeaveDeadline : Option YMD
  effectiveCfaLeaveDeadline : Option YMD
  cfaLeaveRolloverApplied : Bool
  cfaLeaveTimely : Option Bool
  cfaLeaveDaysRemaining : Nat
  cfaLeaveDaysLate : Nat
  holidayCoverageYears : Option (List Nat)
  holidayCoverageComplete : Option Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalDisciplinaryAppeal
    (ord : BuiltEnvOrdinance)
    (actionKind : ActionKind)
    (orderType? : Option DisciplinaryOrderType)
    (noticeOrServiceDate : YMD)
    (hearingNoticeDate? : Option YMD)
    (hearingDate? : Option YMD)
    (inquirySize : Nat)
    (reviewOverlaps : Bool)
    (suspensionMonths : Nat)
    (unjustAndInequitable : Bool)
    (appealNoticeDate? : Option YMD)
    (caJudgmentDate? : Option YMD)
    (cfaLeaveAppDate? : Option YMD)
    (cfaLeaveExtDays : Nat)
    (holDays weatherDays covYears : List Nat) : DisciplinaryAppealResult :=
  let inForce := decide (noticeOrServiceDate.toKey ≥ ord.commencementDate.toKey)
  let isDisc := actionKind == .disciplinaryOrder
  let inqSizeValid? := if isDisc then some (decide (inquirySize ≥ inquiryCommitteeMinMembersConst)) else none
  let revIndep? := if isDisc then some (!reviewOverlaps) else none
  let (hDays?, hValid?) : Option Nat × Option Bool :=
    match isDisc, hearingNoticeDate?, hearingDate? with
    | true, some nD, some hD =>
      let nDay := toDayNum nD
      let hDay := toDayNum hD
      let given := if hDay ≥ nDay then hDay - nDay else 0
      (some given, some (decide (hDay ≥ nDay + inquiryHearingNoticeMinDaysConst)))
    | _, _, _ => (none, none)
  if !inForce then
    {
      ordinanceInForce := false
      disciplinaryMaxFineCents := disciplinaryMaxFineCentsConst
      inquiryCommitteeSizeValid := inqSizeValid?
      reviewCommitteeIndependent := revIndep?
      hearingNoticeDaysGiven := hDays?
      hearingNoticeValid := hValid?
      orderStatutorilyAuthorized := if isDisc then some false else none
      costsRecoverableAsCivilDebt := false
      costsTaxationScaleRegime := none
      mandatoryNewspaperPublication := false
      rawAppealDeadline := none
      effectiveAppealDeadline := none
      appealRolloverApplied := false
      appealTimely := none
      appealDaysRemaining := 0
      appealDaysLate := 0
      courtOfAppealHasPowerToHear := none
      removalStayEndDateNoAppeal := none
      cfaFurtherAppealAvailable := false
      cfaLeaveSpecifiedPeriodDays := none
      rawCfaLeaveDeadline := none
      effectiveCfaLeaveDeadline := none
      cfaLeaveRolloverApplied := false
      cfaLeaveTimely := none
      cfaLeaveDaysRemaining := 0
      cfaLeaveDaysLate := 0
      holidayCoverageYears := none
      holidayCoverageComplete := none
      verificationTier := .tier3Lean4Proved
    }
  else
    let (orderAuth?, costsDebt, costsScale?, mandPub) : Option Bool × Bool × Option String × Bool :=
      match isDisc, orderType? with
      | true, some ot =>
        match ot with
        | .monetaryFine => (some false, false, none, false)
        | .suspendedOrder =>
          let ok := decide (1 ≤ suspensionMonths && suspensionMonths ≤ suspendedOrderMaxMonthsConst)
          (some ok, false, none, ok)
        | .costsOrder =>
          let post1997 := decide (noticeOrServiceDate.toKey ≥ ord33_1997Cutoff.toKey)
          let ok := post1997 && unjustAndInequitable
          let scale? :=
            if !ok then none
            else if noticeOrServiceDate.toKey ≥ ord25_2008Cutoff.toKey then some "cap336h_o62_sch1_pt1"
            else some "cap336b_legacy_costs_rules"
          (some ok, ok, scale?, false)
        | .oralAdmonition => (some true, false, none, false)
        | _ => (some true, false, none, ot.isPublishableUnderS28OrS27)
      | _, _ => (none, false, none, false)
    let rawAppYmd := addMonthsClamped noticeOrServiceDate appealWindowMonthsConst
    let rawAppDay := toDayNum rawAppYmd
    let effAppDay := rolloverCourtDay holDays weatherDays rawAppDay
    let effAppYmd := fromDayNum effAppDay
    let appRoll := decide (effAppDay > rawAppDay)
    let (appTimely?, appRem, appLate) : Option Bool × Nat × Nat :=
      match appealNoticeDate? with
      | some aD =>
        let aDay := toDayNum aD
        if aDay ≤ effAppDay then
          (some true, effAppDay - aDay, 0)
        else
          (some false, 0, aDay - effAppDay)
      | none => (none, 0, 0)
    let remStay? := if isDisc then some effAppYmd else none
    let cfaAnchorDate :=
      match caJudgmentDate? with
      | some jD => jD
      | none => noticeOrServiceDate
    let cfaAvail := decide (cfaAnchorDate.toKey ≥ ord10_2005Cutoff.toKey)
    let cfaPeriod? := if cfaAvail then some cfaLeaveSpecifiedPeriodDaysConst else none
    let (rawCfa?, effCfa?, cfaRoll, cfaTimely?, cfaRem, cfaLate, cfaYears) :
        Option YMD × Option YMD × Bool × Option Bool × Nat × Nat × List Nat :=
      match cfaAvail, appTimely?, caJudgmentDate? with
      | true, some true, some jD =>
        let rawDay := toDayNum jD + cfaLeaveSpecifiedPeriodDaysConst + cfaLeaveExtDays
        let rawYmd := fromDayNum rawDay
        let effDay := rolloverCourtDay holDays weatherDays rawDay
        let effYmd := fromDayNum effDay
        let roll := decide (effDay > rawDay)
        let (ct?, crem, clate) :=
          match cfaLeaveAppDate? with
          | some lD =>
            let lDay := toDayNum lD
            if lDay ≤ effDay then
              (some true, effDay - lDay, 0)
            else
              (some false, 0, lDay - effDay)
          | none => (none, 0, 0)
        (some rawYmd, some effYmd, roll, ct?, crem, clate, [rawYmd.year, effYmd.year])
      | _, _, _ =>
        (none, none, false, none, 0, 0, [])
    let checked := sortUniqueNats ([rawAppYmd.year, effAppYmd.year] ++ cfaYears)
    let covOk := yearsCovered checked covYears
    let tier := tierFromCovOk covOk
    {
      ordinanceInForce := true
      disciplinaryMaxFineCents := disciplinaryMaxFineCentsConst
      inquiryCommitteeSizeValid := inqSizeValid?
      reviewCommitteeIndependent := revIndep?
      hearingNoticeDaysGiven := hDays?
      hearingNoticeValid := hValid?
      orderStatutorilyAuthorized := orderAuth?
      costsRecoverableAsCivilDebt := costsDebt
      costsTaxationScaleRegime := costsScale?
      mandatoryNewspaperPublication := mandPub
      rawAppealDeadline := some rawAppYmd
      effectiveAppealDeadline := some effAppYmd
      appealRolloverApplied := appRoll
      appealTimely := appTimely?
      appealDaysRemaining := appRem
      appealDaysLate := appLate
      courtOfAppealHasPowerToHear := appTimely?
      removalStayEndDateNoAppeal := remStay?
      cfaFurtherAppealAvailable := cfaAvail
      cfaLeaveSpecifiedPeriodDays := cfaPeriod?
      rawCfaLeaveDeadline := rawCfa?
      effectiveCfaLeaveDeadline := effCfa?
      cfaLeaveRolloverApplied := cfaRoll
      cfaLeaveTimely := cfaTimely?
      cfaLeaveDaysRemaining := cfaRem
      cfaLeaveDaysLate := cfaLate
      holidayCoverageYears := some (sortUniqueNats covYears)
      holidayCoverageComplete := some covOk
      verificationTier := tier
    }

/-! ## Mode 4: Protected Titles, Corporate Supervision & Criminal Offences (`Cap. 408 ss. 3, 30, 31`; `Cap. 409/417 ss. 20(1)(e), 29, 30`) -/

structure TitleCriminalOffenceResult where
  ordinanceInForce : Bool
  cap408NonBuildingExemptionApplied : Bool
  cap408OverseasMemberExemptionApplied : Bool
  titleUseLawful : Bool
  civilRestraintOrderAvailable : Bool
  disciplinaryOffenceWrongBranchRisk : Bool
  criminalOffenceCommitted : Bool
  criminalOffenceParagraph : Option String
  fineLevel : Option String
  maxFineCents : Nat
  maxImprisonmentMonths : Nat
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

private def offenceSub (ord : BuiltEnvOrdinance) (para : String) : String :=
  match ord with
  | .cap408Arb => s!"Cap. 408 s. 31(1)({para})"
  | .cap409Erb => s!"Cap. 409 s. 30({para})"
  | .cap417Srb => s!"Cap. 417 s. 30({para})"

def evalTitleCriminalOffence
    (ord : BuiltEnvOrdinance)
    (conductDate : YMD)
    (conduct : OffenceConduct)
    (currentlyOnRegister : Bool)
    (registeredInClaimedBranch : Bool)
    (qualifyingBranchIncluded : Bool)
    (relatedToBuildings : Bool)
    (overseasNonMisleading : Bool)
    (isMultidisciplinary : Bool)
    (supervisedAtEachPlace : Bool)
    (fullTimeControlAndManagement : Bool)
    (supervisorActsConcurrentlyUnrelated : Bool)
    (hasReasonableOrLawfulExcuse : Bool) : TitleCriminalOffenceResult :=
  let inForce := decide (conductDate.toKey ≥ ord.commencementDate.toKey)
  if !inForce then
    {
      ordinanceInForce := false
      cap408NonBuildingExemptionApplied := false
      cap408OverseasMemberExemptionApplied := false
      titleUseLawful := true
      civilRestraintOrderAvailable := false
      disciplinaryOffenceWrongBranchRisk := false
      criminalOffenceCommitted := false
      criminalOffenceParagraph := none
      fineLevel := none
      maxFineCents := 0
      maxImprisonmentMonths := 0
      verificationTier := .tier3Lean4Proved
    }
  else
    let nonBldgEx := ord == .cap408Arb && !relatedToBuildings
    let overseasEx := ord == .cap408Arb && overseasNonMisleading
    let (lawful, restraint, discWrongBranch, crim, para?, usedNonBldg, usedOverseas) :
        Bool × Bool × Bool × Bool × Option String × Bool × Bool :=
      match conduct with
      | .useBareGenericTitle =>
        if ord == .cap408Arb then
          if currentlyOnRegister then
            (true, false, false, false, none, false, false)
          else if nonBldgEx then
            (true, false, false, false, none, true, false)
          else if overseasEx then
            (true, false, false, false, none, false, true)
          else
            (false, true, false, true, some (offenceSub ord "h)(i"), false, false)
        else
          -- Cap. 409 & Cap. 417 do not restrict the bare generic words "engineer" or "surveyor".
          (true, false, false, false, none, false, false)
      | .useRegisteredTitleOrInitials =>
        if currentlyOnRegister then
          if ord.requiresBranch then
            let branchOk := registeredInClaimedBranch && qualifyingBranchIncluded
            (branchOk, !branchOk, !registeredInClaimedBranch, false, none, false, false)
          else
            (true, false, false, false, none, false, false)
        else
          -- Cap. 408 s. 30(3)(a)-(b) & s. 31(2) never exempt "registered architect" or "R.A.".
          let p :=
            match ord with
            | .cap408Arb => "Cap. 408 s. 31(1)(h)(ii)-(iii)"
            | .cap409Erb => "Cap. 409 s. 30(h)(i)-(iv)"
            | .cap417Srb => "Cap. 417 s. 30(h)(i)-(iv)"
          (false, true, false, true, some p, false, false)
      | .useRegisteredTitleMissingOrWrongBranch =>
        if currentlyOnRegister then
          if ord.requiresBranch then
            let branchOk := registeredInClaimedBranch && qualifyingBranchIncluded
            (branchOk, !branchOk, !registeredInClaimedBranch, false, none, false, false)
          else
            (true, false, false, false, none, false, false)
        else
          let p :=
            match ord with
            | .cap408Arb => "Cap. 408 s. 31(1)(h)(ii)-(iii)"
            | .cap409Erb => "Cap. 409 s. 30(h)(ii)-(iv)"
            | .cap417Srb => "Cap. 417 s. 30(h)(ii)-(iv)"
          (false, true, false, true, some p, false, false)
      | .firmOrCompanyTitleUse =>
        let branchOk := if ord.requiresBranch then registeredInClaimedBranch && qualifyingBranchIncluded else true
        let multiOk := (!isMultidisciplinary) || fullTimeControlAndManagement
        let supOk := supervisedAtEachPlace && multiOk && !supervisorActsConcurrentlyUnrelated && branchOk
        if supOk then
          (true, false, false, false, none, false, false)
        else
          let p :=
            match ord with
            | .cap408Arb => "Cap. 408 s. 31(1)(h)"
            | .cap409Erb => "Cap. 409 s. 30(h)"
            | .cap417Srb => "Cap. 417 s. 30(h)"
          (false, true, false, true, some p, false, false)
      | .advertisingAsRegistered =>
        if currentlyOnRegister then
          (true, false, false, false, none, false, false)
        else
          -- Cap. 408 s. 31(2) never exempts advertising or representing oneself as a registered architect.
          (false, true, false, true, some (offenceSub ord "i"), false, false)
      | .fraudulentOrFalseRegistration =>
        let p :=
          match ord with
          | .cap408Arb => "Cap. 408 s. 31(1)(c)-(d)"
          | .cap409Erb => "Cap. 409 s. 30(c)-(d)"
          | .cap417Srb => "Cap. 417 s. 30(c)-(d)"
        (false, false, false, true, some p, false, false)
      | .falsificationOrImpersonation =>
        let p :=
          match ord with
          | .cap408Arb => "Cap. 408 s. 31(1)(e)-(f)"
          | .cap409Erb => "Cap. 409 s. 30(e)-(f)"
          | .cap417Srb => "Cap. 417 s. 30(e)-(f)"
        (false, false, false, true, some p, false, false)
      | .falseHkOrdinaryResidenceClaim =>
        (false, false, false, true, some (offenceSub ord "j"), false, false)
      | .inquiryWitnessDefaultOrRefusal =>
        if hasReasonableOrLawfulExcuse then
          (true, false, false, false, none, false, false)
        else
          let p :=
            match ord with
            | .cap408Arb => "Cap. 408 s. 31(1)(a)-(b)"
            | .cap409Erb => "Cap. 409 s. 30(a)-(b)"
            | .cap417Srb => "Cap. 417 s. 30(a)-(b)"
          (false, false, false, true, some p, false, false)
    {
      ordinanceInForce := true
      cap408NonBuildingExemptionApplied := usedNonBldg
      cap408OverseasMemberExemptionApplied := usedOverseas
      titleUseLawful := lawful
      civilRestraintOrderAvailable := restraint
      disciplinaryOffenceWrongBranchRisk := discWrongBranch
      criminalOffenceCommitted := crim
      criminalOffenceParagraph := para?
      fineLevel := if crim then some "level_5" else none
      maxFineCents := if crim then criminalMaxFineCentsConst else 0
      maxImprisonmentMonths := if crim then criminalMaxImprisonmentMonthsConst else 0
      verificationTier := .tier3Lean4Proved
    }

/-! ## Universal General-Property Theorems (25 Kernel-Checked Invariants) -/

-- Mode 1 Theorems (6)

theorem cap408_sections_shift_plus_one_over_409_and_417 (topic : SectionTopic) :
    sectionNumFor .cap408Arb topic = sectionNumFor .cap409Erb topic + 1 ∧
      sectionNumFor .cap409Erb topic = sectionNumFor .cap417Srb topic := by
  simp [sectionNumFor, BuiltEnvOrdinance.sectionShift]

theorem reg_pre_commencement_always_ineligible
    (ord : BuiltEnvOrdinance) (appDate : YMD) (pathway : QualificationPathway)
    (hkExp : Nat) (ordRes : Bool) (absM : Nat) (prec comp fit conv misc disc branch : Bool)
    (hPre : appDate.toKey < ord.commencementDate.toKey) :
    let r := evalRegistrationEligibility ord appDate pathway hkExp ordRes absM prec comp fit conv misc disc branch
    r.ordinanceInForce = false ∧ r.eligibleForRegistration = false := by
  have hNotGe : ¬ (appDate.toKey ≥ ord.commencementDate.toKey) := Nat.not_le_of_gt hPre
  simp [evalRegistrationEligibility, hNotGe]

theorem reg_hk_experience_below_12m_ineligible
    (ord : BuiltEnvOrdinance) (appDate : YMD) (pathway : QualificationPathway)
    (hkExp : Nat) (ordRes : Bool) (absM : Nat) (prec comp fit conv misc disc branch : Bool)
    (hLt : hkExp < hkExperienceMinMonthsConst) :
    let r := evalRegistrationEligibility ord appDate pathway hkExp ordRes absM prec comp fit conv misc disc branch
    r.hkExperienceMet = false ∧
      r.hkExperienceMonthsShort = hkExperienceMinMonthsConst - hkExp ∧
      r.eligibleForRegistration = false := by
  have hNotGe : ¬ (hkExp ≥ hkExperienceMinMonthsConst) := Nat.not_le_of_gt hLt
  simp [evalRegistrationEligibility, hLt, hNotGe]

theorem reg_two_year_absence_overrides_ordinary_residence
    (ord : BuiltEnvOrdinance) (appDate : YMD) (pathway : QualificationPathway)
    (hkExp : Nat) (ordRes : Bool) (absM : Nat) (prec comp fit conv misc disc branch : Bool)
    (hAbs : absM ≥ nonOrdinaryResidenceAbsenceMonthsConst) :
    let r := evalRegistrationEligibility ord appDate pathway hkExp ordRes absM prec comp fit conv misc disc branch
    r.twoYearAbsenceBarTriggered = true ∧
      r.ordinaryResidenceEffective = false ∧
      r.eligibleForRegistration = false := by
  simp [evalRegistrationEligibility, hAbs]

theorem reg_committee_required_iff_non_institute_pathway_and_nonbinding
    (ord : BuiltEnvOrdinance) (appDate : YMD) (pathway : QualificationPathway)
    (hkExp : Nat) (ordRes : Bool) (absM : Nat) (prec comp fit conv misc disc branch : Bool) :
    let r := evalRegistrationEligibility ord appDate pathway hkExp ordRes absM prec comp fit conv misc disc branch
    (r.registrationCommitteeReviewRequired = true ↔
      (pathway = .acceptedEquivalentBody ∨ pathway = .acceptedExamTrainingExperience)) ∧
      r.boardBoundByCommitteeRecommendation = false := by
  cases pathway <;> simp [evalRegistrationEligibility]

theorem reg_cap409_cap417_require_branch_cap408_does_not
    (appDate : YMD) (pathway : QualificationPathway)
    (hkExp : Nat) (ordRes : Bool) (absM : Nat) (prec comp fit conv misc disc branch : Bool) :
    (evalRegistrationEligibility .cap408Arb appDate pathway hkExp ordRes absM prec comp fit conv misc disc branch).disciplineOrDivisionRequirementApplicable = false ∧
      (evalRegistrationEligibility .cap408Arb appDate pathway hkExp ordRes absM prec comp fit conv misc disc branch).disciplineOrDivisionMet = true ∧
      (evalRegistrationEligibility .cap409Erb appDate pathway hkExp ordRes absM prec comp fit conv misc disc false).eligibleForRegistration = false ∧
      (evalRegistrationEligibility .cap417Srb appDate pathway hkExp ordRes absM prec comp fit conv misc disc false).eligibleForRegistration = false := by
  simp [evalRegistrationEligibility, BuiltEnvOrdinance.requiresBranch]

-- Mode 2 Theorems (6)

theorem renewal_expiry_is_12m_and_latest_is_28d_before
    (ord : BuiltEnvOrdinance) (regStart evalDate : YMD)
    (appDate? : Option YMD) (feePaid ext : Bool) (absM : Nat)
    (partChg? partNot? remPost? : Option YMD) (remedied : Bool)
    (hol weath cov : List Nat)
    (hIn : regStart.toKey ≥ ord.commencementDate.toKey) :
    let r := evalRenewalLapseRemoval ord regStart evalDate appDate? feePaid ext absM
               partChg? partNot? remPost? remedied hol weath cov
    let expDate := addMonthsClamped regStart 12
    r.expiryDate = some expDate ∧
      r.renewalWindowEarliestDate = some (subMonthsClamped expDate 3) ∧
      r.renewalWindowLatestDate = some (fromDayNum (toDayNum expDate - 28)) := by
  simp [evalRenewalLapseRemoval, hIn, registrationValidityMonthsConst,
    renewalEarliestMonthsPriorConst, renewalLatestDaysPriorConst]

theorem renewal_no_pre_expiry_application_deemed_off_register
    (ord : BuiltEnvOrdinance) (regStart evalDate : YMD)
    (feePaid ext : Bool) (absM : Nat)
    (partChg? partNot? remPost? : Option YMD) (remedied : Bool)
    (hol weath cov : List Nat)
    (hIn : regStart.toKey ≥ ord.commencementDate.toKey)
    (hExp : toDayNum evalDate ≥ toDayNum (addMonthsClamped regStart 12)) :
    let r := evalRenewalLapseRemoval ord regStart evalDate none feePaid ext absM
               partChg? partNot? remPost? remedied hol weath cov
    r.deemedNotOnRegisterFromExpiry = true ∧
      r.boardMayRequireReapplication = true ∧
      r.renewalStatus = "lapsed_not_on_register" := by
  simp [evalRenewalLapseRemoval, hIn, hExp, registrationValidityMonthsConst]

theorem renewal_late_pre_expiry_lapses_unless_extended_and_paid
    (ord : BuiltEnvOrdinance) (regStart evalDate appDate : YMD)
    (feePaid ext : Bool) (absM : Nat)
    (partChg? partNot? remPost? : Option YMD) (remedied : Bool)
    (hol weath cov : List Nat)
    (hIn : regStart.toKey ≥ ord.commencementDate.toKey)
    (hNotEarly : ¬ (toDayNum appDate < toDayNum (subMonthsClamped (addMonthsClamped regStart 12) 3)))
    (hAfterLatest : ¬ (toDayNum appDate ≤ toDayNum (addMonthsClamped regStart 12) - 28))
    (hBeforeExp : toDayNum appDate < toDayNum (addMonthsClamped regStart 12)) :
    let r := evalRenewalLapseRemoval ord regStart evalDate (some appDate) feePaid ext absM
               partChg? partNot? remPost? remedied hol weath cov
    (ext = true ∧ feePaid = true →
      r.renewalStatus = "late_before_expiry_extended_by_board" ∧
        r.deemedNotOnRegisterFromExpiry = false ∧
        r.boardMayRequireReapplication = false) ∧
      ((ext = false ∨ feePaid = false) ∧ toDayNum evalDate ≥ toDayNum (addMonthsClamped regStart 12) →
        r.renewalStatus = "late_before_expiry_needs_extension" ∧
          r.deemedNotOnRegisterFromExpiry = true ∧
          r.boardMayRequireReapplication = true) := by
  dsimp only [evalRenewalLapseRemoval]
  simp only [hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
    registrationValidityMonthsConst, renewalEarliestMonthsPriorConst, renewalLatestDaysPriorConst,
    hNotEarly, hAfterLatest, hBeforeExp]
  constructor
  · rintro ⟨rfl, rfl⟩
    simp
  · rintro ⟨hFail, hExp⟩
    rcases hFail with rfl | rfl <;> simp [hExp]

theorem renewal_extension_never_cures_other_ordinance_offence
    (ord : BuiltEnvOrdinance) (regStart evalDate : YMD)
    (appDate? : Option YMD) (feePaid ext : Bool) (absM : Nat)
    (partChg? partNot? remPost? : Option YMD) (remedied : Bool)
    (hol weath cov : List Nat) :
    (evalRenewalLapseRemoval ord regStart evalDate appDate? feePaid ext absM
      partChg? partNot? remPost? remedied hol weath cov).otherOrdinanceOffenceCuredByExtension = false := by
  unfold evalRenewalLapseRemoval
  by_cases hIn : regStart.toKey ≥ ord.commencementDate.toKey
  · simp [hIn]
  · simp [hIn]

theorem leaving_hk_notice_strictly_over_6m_and_removal_bar_at_24m
    (ord : BuiltEnvOrdinance) (regStart evalDate : YMD)
    (appDate? : Option YMD) (feePaid ext : Bool) (absM : Nat)
    (partChg? partNot? remPost? : Option YMD) (remedied : Bool)
    (hol weath cov : List Nat)
    (hIn : regStart.toKey ≥ ord.commencementDate.toKey) :
    let r := evalRenewalLapseRemoval ord regStart evalDate appDate? feePaid ext absM
               partChg? partNot? remPost? remedied hol weath cov
    (r.leavingHkNoticeRequired = true ↔ absM > 6) ∧
      (r.twoYearAbsenceRemovalGround = true ↔ absM ≥ 24) ∧
      (r.twoYearAbsenceRemovalGround = true → r.leavingHkNoticeRequired = true) := by
  dsimp only [evalRenewalLapseRemoval]
  simp only [hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
    leavingHkNoticeOverMonthsConst, nonOrdinaryResidenceAbsenceMonthsConst]
  exact ⟨decide_eq_true_iff, decide_eq_true_iff, fun h => decide_eq_true (by have := of_decide_eq_true h; omega)⟩

theorem removal_remedy_always_blocks_and_no_fee_refund
    (ord : BuiltEnvOrdinance) (regStart evalDate : YMD)
    (appDate? : Option YMD) (feePaid ext : Bool) (absM : Nat)
    (partChg? partNot? remPost? : Option YMD)
    (hol weath cov : List Nat) :
    (evalRenewalLapseRemoval ord regStart evalDate appDate? feePaid ext absM
      partChg? partNot? remPost? true hol weath cov).removalPermittedOnEvalDate = false ∧
      (evalRenewalLapseRemoval ord regStart evalDate appDate? feePaid ext absM
        partChg? partNot? remPost? false hol weath cov).feeRefundEntitled = false ∧
      (evalRenewalLapseRemoval ord regStart evalDate appDate? feePaid ext absM
        partChg? partNot? remPost? true hol weath cov).feeRefundEntitled = false := by
  unfold evalRenewalLapseRemoval
  by_cases hIn : regStart.toKey ≥ ord.commencementDate.toKey
  · cases remPost? <;> simp [hIn]
  · simp [hIn]

private theorem coverageGuardTriple_stepdown (xs cov : List Nat)
    (hGap : (coverageGuardTriple xs cov).2.1 = some false) :
    (coverageGuardTriple xs cov).2.2 = .tier1OfficialVectors := by
  unfold coverageGuardTriple at hGap ⊢
  cases hE : xs.isEmpty
  · simp only [hE, Bool.false_eq_true, ↓reduceIte, Option.some.injEq] at hGap ⊢
    rw [hGap]
    rfl
  · simp [hE] at hGap

theorem renewal_holiday_coverage_stepdown_honesty
    (ord : BuiltEnvOrdinance) (regStart evalDate : YMD)
    (appDate? : Option YMD) (feePaid ext : Bool) (absM : Nat)
    (partChg? partNot? remPost? : Option YMD) (remedied : Bool)
    (hol weath cov : List Nat)
    (hGap : (evalRenewalLapseRemoval ord regStart evalDate appDate? feePaid ext absM
      partChg? partNot? remPost? remedied hol weath cov).holidayCoverageComplete = some false) :
    (evalRenewalLapseRemoval ord regStart evalDate appDate? feePaid ext absM
      partChg? partNot? remPost? remedied hol weath cov).verificationTier = .tier1OfficialVectors := by
  dsimp only [evalRenewalLapseRemoval] at hGap ⊢
  by_cases hIn : regStart.toKey ≥ ord.commencementDate.toKey
  · simp only [hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte] at hGap ⊢
    exact coverageGuardTriple_stepdown _ cov hGap
  · simp only [hIn, decide_false, Bool.not_false, ↓reduceIte] at hGap
    cases hGap

-- Mode 3 Theorems (7)

theorem disciplinary_zero_statutory_fine_always
    (ord : BuiltEnvOrdinance) (actionKind : ActionKind) (ot? : Option DisciplinaryOrderType)
    (serviceDate : YMD) (hNot? hDate? : Option YMD) (inqSize : Nat) (revOv : Bool)
    (suspM : Nat) (unjust : Bool) (appD? caJ? cfaD? : Option YMD) (cfaExt : Nat)
    (hol weath cov : List Nat) :
    (evalDisciplinaryAppeal ord actionKind ot? serviceDate hNot? hDate? inqSize revOv
      suspM unjust appD? caJ? cfaD? cfaExt hol weath cov).disciplinaryMaxFineCents = 0 ∧
      (evalDisciplinaryAppeal ord .disciplinaryOrder (some .monetaryFine) serviceDate hNot? hDate?
        inqSize revOv suspM unjust appD? caJ? cfaD? cfaExt hol weath cov).orderStatutorilyAuthorized = some false := by
  constructor
  · unfold evalDisciplinaryAppeal
    by_cases hIn : serviceDate.toKey ≥ ord.commencementDate.toKey
    · simp [hIn, disciplinaryMaxFineCentsConst]
    · simp [hIn, disciplinaryMaxFineCentsConst]
  · unfold evalDisciplinaryAppeal
    by_cases hIn : serviceDate.toKey ≥ ord.commencementDate.toKey
    · simp [hIn]
    · simp [hIn]

theorem disciplinary_inquiry_requires_28d_notice_3_members_and_independent_review
    (ord : BuiltEnvOrdinance) (ot? : Option DisciplinaryOrderType)
    (serviceDate hNot hDate : YMD) (inqSize : Nat) (revOv : Bool)
    (suspM : Nat) (unjust : Bool) (appD? caJ? cfaD? : Option YMD) (cfaExt : Nat)
    (hol weath cov : List Nat) :
    let r := evalDisciplinaryAppeal ord .disciplinaryOrder ot? serviceDate (some hNot) (some hDate)
               inqSize revOv suspM unjust appD? caJ? cfaD? cfaExt hol weath cov
    (r.inquiryCommitteeSizeValid = some true ↔ inqSize ≥ 3) ∧
      r.reviewCommitteeIndependent = some (!revOv) ∧
      (r.hearingNoticeValid = some true ↔ toDayNum hDate ≥ toDayNum hNot + 28) := by
  unfold evalDisciplinaryAppeal
  by_cases hIn : serviceDate.toKey ≥ ord.commencementDate.toKey
  · simp [hIn, inquiryCommitteeMinMembersConst, inquiryHearingNoticeMinDaysConst]
  · simp [hIn, inquiryCommitteeMinMembersConst, inquiryHearingNoticeMinDaysConst]

theorem disciplinary_suspension_capped_at_24m_and_costs_requires_1997_and_unjust_finding
    (ord : BuiltEnvOrdinance) (serviceDate : YMD) (hNot? hDate? : Option YMD)
    (inqSize : Nat) (revOv : Bool) (suspM : Nat) (unjust : Bool)
    (appD? caJ? cfaD? : Option YMD) (cfaExt : Nat) (hol weath cov : List Nat) :
    ((evalDisciplinaryAppeal ord .disciplinaryOrder (some .suspendedOrder) serviceDate hNot? hDate?
      inqSize revOv suspM unjust appD? caJ? cfaD? cfaExt hol weath cov).orderStatutorilyAuthorized = some true →
        1 ≤ suspM ∧ suspM ≤ 24) ∧
      ((evalDisciplinaryAppeal ord .disciplinaryOrder (some .costsOrder) serviceDate hNot? hDate?
        inqSize revOv suspM unjust appD? caJ? cfaD? cfaExt hol weath cov).orderStatutorilyAuthorized = some true →
          serviceDate.toKey ≥ ord33_1997Cutoff.toKey ∧ unjust = true) := by
  constructor
  · intro hOk
    unfold evalDisciplinaryAppeal at hOk
    by_cases hIn : serviceDate.toKey ≥ ord.commencementDate.toKey
    · simp only [hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte, beq_self_eq_true,
        Option.some.injEq, suspendedOrderMaxMonthsConst, Bool.and_eq_true, decide_eq_true_eq] at hOk
      exact ⟨hOk.1, of_decide_eq_true hOk.2⟩
    · simp [hIn] at hOk
  · intro hOk
    unfold evalDisciplinaryAppeal at hOk
    by_cases hIn : serviceDate.toKey ≥ ord.commencementDate.toKey
    · simp only [hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte, beq_self_eq_true,
        Option.some.injEq, Bool.and_eq_true, decide_eq_true_eq] at hOk
      exact hOk
    · simp [hIn] at hOk

theorem disciplinary_publication_excludes_oral_admonition_and_costs
    (ord : BuiltEnvOrdinance) (serviceDate : YMD) (hNot? hDate? : Option YMD)
    (inqSize : Nat) (revOv : Bool) (suspM : Nat) (unjust : Bool)
    (appD? caJ? cfaD? : Option YMD) (cfaExt : Nat) (hol weath cov : List Nat) :
    (evalDisciplinaryAppeal ord .disciplinaryOrder (some .oralAdmonition) serviceDate hNot? hDate?
      inqSize revOv suspM unjust appD? caJ? cfaD? cfaExt hol weath cov).mandatoryNewspaperPublication = false ∧
      (evalDisciplinaryAppeal ord .disciplinaryOrder (some .costsOrder) serviceDate hNot? hDate?
        inqSize revOv suspM unjust appD? caJ? cfaD? cfaExt hol weath cov).mandatoryNewspaperPublication = false := by
  constructor <;> (unfold evalDisciplinaryAppeal; by_cases hIn : serviceDate.toKey ≥ ord.commencementDate.toKey <;> simp [hIn])

theorem appeal_window_is_3_months_and_jurisdiction_bar_iff_timely
    (ord : BuiltEnvOrdinance) (actionKind : ActionKind) (ot? : Option DisciplinaryOrderType)
    (serviceDate : YMD) (hNot? hDate? : Option YMD) (inqSize : Nat) (revOv : Bool)
    (suspM : Nat) (unjust : Bool) (appD? caJ? cfaD? : Option YMD) (cfaExt : Nat)
    (hol weath cov : List Nat) :
    let r := evalDisciplinaryAppeal ord actionKind ot? serviceDate hNot? hDate? inqSize revOv
               suspM unjust appD? caJ? cfaD? cfaExt hol weath cov
    appealWindowMonthsConst = 3 ∧
      r.courtOfAppealHasPowerToHear = r.appealTimely ∧
      (r.appealDaysRemaining = 0 ∨ r.appealDaysLate = 0) := by
  unfold evalDisciplinaryAppeal
  by_cases hIn : serviceDate.toKey ≥ ord.commencementDate.toKey
  · simp only [hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
      appealWindowMonthsConst, true_and]
    cases appD? with
    | none => simp
    | some aD =>
      by_cases hTim : toDayNum aD ≤ rolloverCourtDay hol weath (toDayNum (addMonthsClamped serviceDate 3))
      · simp [hTim]
      · simp [hTim]
  · simp [hIn, appealWindowMonthsConst]

theorem cfa_further_appeal_available_iff_post_2005_and_28d_specified_period
    (ord : BuiltEnvOrdinance) (actionKind : ActionKind) (ot? : Option DisciplinaryOrderType)
    (serviceDate : YMD) (hNot? hDate? : Option YMD) (inqSize : Nat) (revOv : Bool)
    (suspM : Nat) (unjust : Bool) (appD? caJ? cfaD? : Option YMD) (cfaExt : Nat)
    (hol weath cov : List Nat)
    (hIn : serviceDate.toKey ≥ ord.commencementDate.toKey) :
    let r := evalDisciplinaryAppeal ord actionKind ot? serviceDate hNot? hDate? inqSize revOv
               suspM unjust appD? caJ? cfaD? cfaExt hol weath cov
    let anchor := match caJ? with | some jD => jD | none => serviceDate
    (r.cfaFurtherAppealAvailable = true ↔ anchor.toKey ≥ ord10_2005Cutoff.toKey) ∧
      (r.cfaFurtherAppealAvailable = true → r.cfaLeaveSpecifiedPeriodDays = some 28) := by
  dsimp only [evalDisciplinaryAppeal]
  simp only [hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
    cfaLeaveSpecifiedPeriodDaysConst, decide_eq_true_eq]
  cases caJ? <;> exact ⟨trivial, fun hPost => by simp [hPost]⟩

private theorem rolloverCourtDayNum_ge_start (hol weath : List Nat) :
    ∀ (fuel cur eff steps : Nat), rolloverCourtDayNum hol weath fuel cur = some (eff, steps) → cur ≤ eff
  | 0, cur, eff, steps, h => by
    unfold rolloverCourtDayNum at h
    split at h
    · cases h
    · cases h; omega
  | fuel + 1, cur, eff, steps, h => by
    unfold rolloverCourtDayNum at h
    split at h
    · cases hRec : rolloverCourtDayNum hol weath fuel (cur + 1) with
      | none => simp [hRec] at h
      | some p =>
        simp [hRec] at h
        rcases h with ⟨rfl, _⟩
        have hSub := rolloverCourtDayNum_ge_start hol weath fuel (cur + 1) p.1 p.2 hRec
        omega
    · cases h; omega

theorem appeal_post_2017_saturday_rolls_court_office_and_coverage_stepdown
    (ord : BuiltEnvOrdinance) (actionKind : ActionKind) (ot? : Option DisciplinaryOrderType)
    (serviceDate : YMD) (hNot? hDate? : Option YMD) (inqSize : Nat) (revOv : Bool)
    (suspM : Nat) (unjust : Bool) (appD? caJ? cfaD? : Option YMD) (cfaExt : Nat)
    (hol weath cov : List Nat) (z : Nat)
    (hPost2017 : z ≥ ord18_2016JudiciaryCutoffDay)
    (hSat : isSaturdayDay z = true) :
    isCourtClosedDay hol weath z = true ∧
      (∀ eff steps, rolloverCourtDayNum hol weath rolloverFuel z = some (eff, steps) → z + 1 ≤ eff) ∧
      ((evalDisciplinaryAppeal ord actionKind ot? serviceDate hNot? hDate? inqSize revOv
        suspM unjust appD? caJ? cfaD? cfaExt hol weath cov).holidayCoverageComplete = some false →
        (evalDisciplinaryAppeal ord actionKind ot? serviceDate hNot? hDate? inqSize revOv
          suspM unjust appD? caJ? cfaD? cfaExt hol weath cov).verificationTier = .tier1OfficialVectors) := by
  have hClosed : isCourtClosedDay hol weath z = true := by
    simp [isCourtClosedDay, hPost2017, hSat]
  refine ⟨hClosed, ?_, ?_⟩
  · intro eff steps hRoll
    unfold rolloverFuel at hRoll
    unfold rolloverCourtDayNum at hRoll
    simp only [hClosed, ↓reduceIte] at hRoll
    cases hRec : rolloverCourtDayNum hol weath 365 (z + 1) with
    | none => simp [hRec] at hRoll
    | some p =>
      simp [hRec] at hRoll
      rcases hRoll with ⟨rfl, _⟩
      exact rolloverCourtDayNum_ge_start hol weath 365 (z + 1) p.1 p.2 hRec
  · intro hGap
    dsimp only [evalDisciplinaryAppeal] at hGap ⊢
    by_cases hIn : serviceDate.toKey ≥ ord.commencementDate.toKey
    · simp only [hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte, Option.some.injEq] at hGap ⊢
      rw [hGap]
      rfl
    · simp only [hIn, decide_false, Bool.not_false, ↓reduceIte] at hGap
      cases hGap

-- Mode 4 Theorems (8)

theorem offence_pre_commencement_zero_penalty
    (ord : BuiltEnvOrdinance) (conductDate : YMD) (conduct : OffenceConduct)
    (onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc : Bool)
    (hPre : conductDate.toKey < ord.commencementDate.toKey) :
    let r := evalTitleCriminalOffence ord conductDate conduct onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc
    r.ordinanceInForce = false ∧
      r.criminalOffenceCommitted = false ∧
      r.maxFineCents = 0 ∧
      r.maxImprisonmentMonths = 0 := by
  have hNotGe : ¬ (conductDate.toKey ≥ ord.commencementDate.toKey) := Nat.not_le_of_gt hPre
  simp [evalTitleCriminalOffence, hNotGe]

theorem offence_criminal_penalty_always_level5_and_12m
    (ord : BuiltEnvOrdinance) (conductDate : YMD) (conduct : OffenceConduct)
    (onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc : Bool) :
    let r := evalTitleCriminalOffence ord conductDate conduct onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc
    (r.criminalOffenceCommitted = true → r.maxFineCents = 5000000 ∧ r.maxImprisonmentMonths = 12) ∧
      (r.criminalOffenceCommitted = false → r.maxFineCents = 0 ∧ r.maxImprisonmentMonths = 0) := by
  dsimp only [evalTitleCriminalOffence]
  by_cases hIn : conductDate.toKey ≥ ord.commencementDate.toKey
  · simp only [hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte,
      criminalMaxFineCentsConst, criminalMaxImprisonmentMonthsConst]
    constructor
    · intro hT; rw [hT]; exact ⟨rfl, rfl⟩
    · intro hF; rw [hF]; exact ⟨rfl, rfl⟩
  · simp [hIn]

theorem cap408_bare_architect_protected_cap409_417_bare_generic_not_restricted
    (conductDate : YMD) (regBranch incBranch multi sup fullCtrl conc exc : Bool)
    (h408In : conductDate.toKey ≥ cap408Cap409Commencement.toKey)
    (h417In : conductDate.toKey ≥ cap417Commencement.toKey) :
    (evalTitleCriminalOffence .cap408Arb conductDate .useBareGenericTitle false regBranch incBranch true false multi sup fullCtrl conc exc).criminalOffenceCommitted = true ∧
      (evalTitleCriminalOffence .cap409Erb conductDate .useBareGenericTitle false regBranch incBranch true false multi sup fullCtrl conc exc).criminalOffenceCommitted = false ∧
      (evalTitleCriminalOffence .cap409Erb conductDate .useBareGenericTitle false regBranch incBranch true false multi sup fullCtrl conc exc).titleUseLawful = true ∧
      (evalTitleCriminalOffence .cap417Srb conductDate .useBareGenericTitle false regBranch incBranch true false multi sup fullCtrl conc exc).criminalOffenceCommitted = false ∧
      (evalTitleCriminalOffence .cap417Srb conductDate .useBareGenericTitle false regBranch incBranch true false multi sup fullCtrl conc exc).titleUseLawful = true := by
  simp [evalTitleCriminalOffence, BuiltEnvOrdinance.commencementDate, h408In, h417In]

theorem cap408_non_building_and_overseas_exemptions_prevent_title_offence
    (conductDate : YMD) (onReg regBranch incBranch overseas bldg multi sup fullCtrl conc exc : Bool)
    (hIn : conductDate.toKey ≥ cap408Cap409Commencement.toKey) :
    (evalTitleCriminalOffence .cap408Arb conductDate .useBareGenericTitle onReg regBranch incBranch false overseas multi sup fullCtrl conc exc).criminalOffenceCommitted = false ∧
      (evalTitleCriminalOffence .cap408Arb conductDate .useBareGenericTitle onReg regBranch incBranch false overseas multi sup fullCtrl conc exc).titleUseLawful = true ∧
      (evalTitleCriminalOffence .cap408Arb conductDate .useBareGenericTitle onReg regBranch incBranch bldg true multi sup fullCtrl conc exc).criminalOffenceCommitted = false ∧
      (evalTitleCriminalOffence .cap408Arb conductDate .useBareGenericTitle onReg regBranch incBranch bldg true multi sup fullCtrl conc exc).titleUseLawful = true := by
  cases onReg <;> cases bldg <;> cases overseas <;>
    simp [evalTitleCriminalOffence, BuiltEnvOrdinance.commencementDate, hIn]

theorem cap408_carveouts_never_exempt_registered_titles_or_advertising
    (conductDate : YMD) (regBranch incBranch bldg overseas multi sup fullCtrl conc exc : Bool)
    (hIn : conductDate.toKey ≥ cap408Cap409Commencement.toKey) :
    let r1 := evalTitleCriminalOffence .cap408Arb conductDate .useRegisteredTitleOrInitials false regBranch incBranch bldg overseas multi sup fullCtrl conc exc
    let r2 := evalTitleCriminalOffence .cap408Arb conductDate .useRegisteredTitleMissingOrWrongBranch false regBranch incBranch bldg overseas multi sup fullCtrl conc exc
    let r3 := evalTitleCriminalOffence .cap408Arb conductDate .advertisingAsRegistered false regBranch incBranch bldg overseas multi sup fullCtrl conc exc
    (r1.criminalOffenceCommitted = true ∧ r1.civilRestraintOrderAvailable = true ∧
      r1.cap408OverseasMemberExemptionApplied = false ∧ r1.cap408NonBuildingExemptionApplied = false) ∧
    (r2.criminalOffenceCommitted = true ∧ r2.civilRestraintOrderAvailable = true ∧
      r2.cap408OverseasMemberExemptionApplied = false ∧ r2.cap408NonBuildingExemptionApplied = false) ∧
    (r3.criminalOffenceCommitted = true ∧ r3.civilRestraintOrderAvailable = true ∧
      r3.cap408OverseasMemberExemptionApplied = false ∧ r3.cap408NonBuildingExemptionApplied = false) := by
  simp [evalTitleCriminalOffence, BuiltEnvOrdinance.commencementDate, hIn]

theorem corporate_supervision_conjunctive_and_multidisciplinary_requires_full_time_control
    (ord : BuiltEnvOrdinance) (conductDate : YMD)
    (onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc : Bool)
    (hIn : conductDate.toKey ≥ ord.commencementDate.toKey) :
    (evalTitleCriminalOffence ord conductDate .firmOrCompanyTitleUse onReg regBranch incBranch bldg overseas true sup false conc exc).criminalOffenceCommitted = true ∧
      (evalTitleCriminalOffence ord conductDate .firmOrCompanyTitleUse onReg regBranch incBranch bldg overseas true sup false conc exc).titleUseLawful = false ∧
      (evalTitleCriminalOffence ord conductDate .firmOrCompanyTitleUse onReg regBranch incBranch bldg overseas multi false fullCtrl conc exc).criminalOffenceCommitted = true ∧
      (evalTitleCriminalOffence ord conductDate .firmOrCompanyTitleUse onReg regBranch incBranch bldg overseas multi sup fullCtrl true exc).criminalOffenceCommitted = true := by
  simp only [evalTitleCriminalOffence, hIn, decide_true, Bool.not_true, Bool.false_eq_true, ↓reduceIte]
  cases ord <;> cases sup <;> cases fullCtrl <;> cases multi <;> cases conc <;> cases regBranch <;> cases incBranch <;>
    simp [BuiltEnvOrdinance.requiresBranch]

theorem cap409_417_wrong_or_missing_branch_triggers_restraint_and_disciplinary_risk
    (conductDate : YMD) (incBranch regBranch bldg overseas multi sup fullCtrl conc exc : Bool)
    (h409In : conductDate.toKey ≥ cap408Cap409Commencement.toKey)
    (h417In : conductDate.toKey ≥ cap417Commencement.toKey) :
    (evalTitleCriminalOffence .cap409Erb conductDate .useRegisteredTitleMissingOrWrongBranch true false incBranch bldg overseas multi sup fullCtrl conc exc).civilRestraintOrderAvailable = true ∧
      (evalTitleCriminalOffence .cap409Erb conductDate .useRegisteredTitleMissingOrWrongBranch true false incBranch bldg overseas multi sup fullCtrl conc exc).disciplinaryOffenceWrongBranchRisk = true ∧
      (evalTitleCriminalOffence .cap409Erb conductDate .useRegisteredTitleMissingOrWrongBranch true regBranch false bldg overseas multi sup fullCtrl conc exc).titleUseLawful = false ∧
      (evalTitleCriminalOffence .cap417Srb conductDate .useRegisteredTitleMissingOrWrongBranch true false incBranch bldg overseas multi sup fullCtrl conc exc).civilRestraintOrderAvailable = true ∧
      (evalTitleCriminalOffence .cap417Srb conductDate .useRegisteredTitleMissingOrWrongBranch true false incBranch bldg overseas multi sup fullCtrl conc exc).disciplinaryOffenceWrongBranchRisk = true ∧
      (evalTitleCriminalOffence .cap417Srb conductDate .useRegisteredTitleMissingOrWrongBranch true regBranch false bldg overseas multi sup fullCtrl conc exc).titleUseLawful = false := by
  cases regBranch <;> cases incBranch <;>
    simp [evalTitleCriminalOffence, BuiltEnvOrdinance.commencementDate, BuiltEnvOrdinance.requiresBranch, h409In, h417In]

theorem witness_reasonable_excuse_defeats_criminal_liability_only
    (ord : BuiltEnvOrdinance) (conductDate : YMD)
    (onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc : Bool)
    (hIn : conductDate.toKey ≥ ord.commencementDate.toKey) :
    (evalTitleCriminalOffence ord conductDate .inquiryWitnessDefaultOrRefusal onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc).criminalOffenceCommitted = !exc ∧
      (evalTitleCriminalOffence ord conductDate .fraudulentOrFalseRegistration onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc).criminalOffenceCommitted = true ∧
      (evalTitleCriminalOffence ord conductDate .falsificationOrImpersonation onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc).criminalOffenceCommitted = true ∧
      (evalTitleCriminalOffence ord conductDate .falseHkOrdinaryResidenceClaim onReg regBranch incBranch bldg overseas multi sup fullCtrl conc exc).criminalOffenceCommitted = true := by
  cases exc <;> simp [evalTitleCriminalOffence, hIn]

/-! ## Strict CLI Parsers & JSON Formatting -/

private def jNull : String := "null"

private def jOptStr (o : Option String) : String :=
  match o with
  | some s => jStr s
  | none => jNull

private def jOptBool (o : Option Bool) : String :=
  match o with
  | some b => jBool b
  | none => jNull

private def jOptNat (o : Option Nat) : String :=
  match o with
  | some n => jNat n
  | none => jNull

private def jOptYmd (o : Option YMD) : String :=
  match o with
  | some d => jStr d.toISO
  | none => jNull

private def parseISOStrict (s : String) : Option YMD :=
  if s.length != 10 then none
  else
    match s.toList with
    | [y1, y2, y3, y4, '-', m1, m2, '-', d1, d2] =>
      if [y1, y2, y3, y4, m1, m2, d1, d2].all Char.isDigit then
        match parseISO s with
        | some d =>
          if d.year ≥ minSupportedYear && d.year ≤ maxSupportedYear then some d else none
        | none => none
      else none
    | _ => none

private def parseReqISOStrict (s label : String) : Except String YMD :=
  match parseISOStrict s with
  | some d => .ok d
  | none => .error s!"Invalid ISO date for {label}: {s}"

private def parseOptISOStrict (s label : String) : Except String (Option YMD) :=
  if s.isEmpty then .ok none
  else
    match parseISOStrict s with
    | some d => .ok (some d)
    | none => .error s!"Invalid ISO date for {label}: {s}"

private def parseBoolStrict (s label : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {label}: {s}"

private def parseNatBounded (s : String) (lo hi : Nat) (label : String) : Except String Nat :=
  if s.isEmpty || !s.toList.all Char.isDigit then
    .error s!"Invalid integer for {label}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"Integer out of range [{lo}, {hi}] for {label}: {s}"
    | none => .error s!"Invalid integer for {label}: {s}"

private def parseDateCsv (s label : String) : Except String (List Nat) :=
  if s.isEmpty then .ok []
  else
    (s.splitOn ",").foldrM
      (fun part acc =>
        match parseISOStrict part with
        | some d => .ok (toDayNum d :: acc)
        | none => .error s!"Invalid ISO date in {label}: {part}")
      []

private def parseYearCsv (s label : String) : Except String (List Nat) :=
  if s.isEmpty then .ok []
  else
    (s.splitOn ",").foldrM
      (fun part acc =>
        match parseNatBounded part minSupportedYear maxSupportedYear label with
        | .ok y => .ok (y :: acc)
        | .error e => .error e)
      []

private def evalMode1Cli (args : List String) : Except String String :=
  match args with
  | [ordStr, appDateStr, pathwayStr, expStr, ordResStr, absStr, precStr, compStr, fitStr, convStr, miscStr, discStr, branchStr] => do
    let ord ← match parseOrdinance ordStr with | some o => .ok o | none => .error s!"Invalid ordinance: {ordStr}"
    let appDate ← parseReqISOStrict appDateStr "application_date"
    let pathway ← match parseQualificationPathway pathwayStr with | some p => .ok p | none => .error s!"Invalid qualification_pathway: {pathwayStr}"
    let hkExp ← parseNatBounded expStr 0 maxExperienceMonths "hk_relevant_experience_months"
    let ordRes ← parseBoolStrict ordResStr "ordinarily_resident_hk"
    let absM ← parseNatBounded absStr 0 maxAbsenceMonths "continuous_absence_from_hk_months"
    let prec ← parseBoolStrict precStr "precluded_by_inquiry_or_disciplinary_order"
    let comp ← parseBoolStrict compStr "written_competence_declaration_signed"
    let fit ← parseBoolStrict fitStr "fit_and_proper"
    let conv ← parseBoolStrict convStr "disrepute_conviction_with_imprisonment"
    let misc ← parseBoolStrict miscStr "prior_professional_misconduct_or_neglect"
    let disc ← parseBoolStrict discStr "disclosed_adverse_history_in_application"
    let branch ← parseBoolStrict branchStr "discipline_or_division_specified"
    let r := evalRegistrationEligibility ord appDate pathway hkExp ordRes absM prec comp fit conv misc disc branch
    let refs : List String := [
      sectionRefFor ord .qualifications,
      sectionRefFor ord .acceptanceRefusal,
      sectionRefFor ord .registrationCommittee,
      s!"{sectionRefFor ord .removal}(2)",
      s!"{sectionRefFor ord .disciplinaryOffences}(2)",
      s!"{sectionRefFor ord .appeal}(7)(a)"
    ]
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "registration_eligibility"),
      ("ordinance", jStr ord.toSlug),
      ("cap", jStr ord.cap),
      ("application_date", jStr appDate.toISO),
      ("ordinance_in_force", jBool r.ordinanceInForce),
      ("section_shift_over_cap409_cap417", jNat ord.sectionShift),
      ("registration_section", jStr (sectionRefFor ord .qualifications)),
      ("acceptance_refusal_section", jStr (sectionRefFor ord .acceptanceRefusal)),
      ("registration_committee_section", jStr (sectionRefFor ord .registrationCommittee)),
      ("qualification_pathway", jStr pathway.toSlug),
      ("qualification_met", jBool r.qualificationMet),
      ("registration_committee_review_required", jBool r.registrationCommitteeReviewRequired),
      ("board_bound_by_committee_recommendation", jBool r.boardBoundByCommitteeRecommendation),
      ("hk_experience_min_months", jNat hkExperienceMinMonthsConst),
      ("hk_relevant_experience_months", jNat hkExp),
      ("hk_experience_met", jBool r.hkExperienceMet),
      ("hk_experience_months_short", jNat r.hkExperienceMonthsShort),
      ("ordinarily_resident_hk", jBool ordRes),
      ("continuous_absence_from_hk_months", jNat absM),
      ("two_year_absence_bar_triggered", jBool r.twoYearAbsenceBarTriggered),
      ("ordinary_residence_effective", jBool r.ordinaryResidenceEffective),
      ("precluded_by_inquiry_or_disciplinary_order", jBool prec),
      ("written_competence_declaration_signed", jBool comp),
      ("fit_and_proper", jBool fit),
      ("discipline_or_division_requirement_applicable", jBool r.disciplineOrDivisionRequirementApplicable),
      ("discipline_or_division_met", jBool r.disciplineOrDivisionMet),
      ("statutory_minimum_criteria_met", jBool r.statutoryMinimumCriteriaMet),
      ("discretionary_refusal_ground_present", jBool r.discretionaryRefusalGroundPresent),
      ("disclosure_shield_available", jBool r.disclosureShieldAvailable),
      ("eligible_for_registration", jBool r.eligibleForRegistration),
      ("reasons_required_if_rejected", jBool r.reasonsRequiredIfRejected),
      ("refusal_appeal_window_months", jNat r.refusalAppealWindowMonths),
      ("section_references", jArr (refs.map jStr)),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (mode1Theorems.map jStr))
    ])
  | _ => .error "Usage: hk-rules cap408-builtenv registration_eligibility <13 args>"

private def evalMode2Cli (args : List String) : Except String String :=
  match args with
  | [ordStr, regStartStr, evalStr, appStr, feeStr, extStr, absStr, pChgStr, pNotStr, remPostStr, remMedStr, holCsv, covCsv, weathCsv] => do
    let ord ← match parseOrdinance ordStr with | some o => .ok o | none => .error s!"Invalid ordinance: {ordStr}"
    let regStart ← parseReqISOStrict regStartStr "registration_start_date"
    let evalDate ← parseReqISOStrict evalStr "evaluation_date"
    if evalDate.toKey < regStart.toKey then
      throw "evaluation_date cannot precede registration_start_date."
    let appOpt ← parseOptISOStrict appStr "renewal_application_date"
    match appOpt with
    | some ad =>
      if ad.toKey < regStart.toKey then
        throw "renewal_application_date cannot precede registration_start_date."
    | none => pure ()
    let feePaid ← parseBoolStrict feeStr "renewal_fee_paid"
    let extGranted ← parseBoolStrict extStr "extension_granted_by_board"
    let absM ← parseNatBounded absStr 0 maxAbsenceMonths "continuous_absence_from_hk_months"
    let pChgOpt ← parseOptISOStrict pChgStr "particulars_change_date"
    match pChgOpt with
    | some cD =>
      if cD.toKey < regStart.toKey then
        throw "particulars_change_date cannot precede registration_start_date."
      if cD.toKey > evalDate.toKey then
        throw "particulars_change_date cannot exceed evaluation_date."
    | none => pure ()
    let pNotOpt ← parseOptISOStrict pNotStr "particulars_notified_date"
    match pChgOpt, pNotOpt with
    | none, some _ => throw "particulars_notified_date requires particulars_change_date."
    | some cD, some nD =>
      if nD.toKey < cD.toKey then
        throw "particulars_notified_date cannot precede particulars_change_date."
    | _, _ => pure ()
    let remPostOpt ← parseOptISOStrict remPostStr "removal_notice_posted_date"
    match remPostOpt with
    | some pD =>
      if pD.toKey < regStart.toKey then
        throw "removal_notice_posted_date cannot precede registration_start_date."
      if pD.toKey > evalDate.toKey then
        throw "removal_notice_posted_date cannot exceed evaluation_date."
    | none => pure ()
    let remMed ← parseBoolStrict remMedStr "defect_remedied_before_removal"
    let weathDays ← parseDateCsv weathCsv "severe_weather_dates"
    if weathDays.length > maxWeatherDates then
      throw "severe_weather_dates cannot exceed 62 items."
    let holDays ← parseDateCsv holCsv "holidays"
    let covYears ← parseYearCsv covCsv "holiday_coverage_years"
    let r := evalRenewalLapseRemoval ord regStart evalDate appOpt feePaid extGranted absM
               pChgOpt pNotOpt remPostOpt remMed holDays weathDays covYears
    let refs : List String := [
      s!"{sectionRefFor ord .register}(3)-(4)",
      sectionRefFor ord .expiryRenewal,
      sectionRefFor ord .leavingHk,
      sectionRefFor ord .removal,
      "Cap. 1 s. 71(1)(a)-(b)"
    ]
    let thms := if r.verificationTier == .tier3Lean4Proved then mode2Theorems else []
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "renewal_lapse_and_removal"),
      ("ordinance", jStr ord.toSlug),
      ("cap", jStr ord.cap),
      ("registration_start_date", jStr regStart.toISO),
      ("evaluation_date", jStr evalDate.toISO),
      ("ordinance_in_force", jBool r.ordinanceInForce),
      ("expiry_renewal_section", jStr (sectionRefFor ord .expiryRenewal)),
      ("leaving_hk_section", jStr (sectionRefFor ord .leavingHk)),
      ("removal_section", jStr (sectionRefFor ord .removal)),
      ("register_section", jStr (sectionRefFor ord .register)),
      ("registration_validity_months", jNat registrationValidityMonthsConst),
      ("expiry_date", jOptYmd r.expiryDate),
      ("renewal_window_earliest_date", jOptYmd r.renewalWindowEarliestDate),
      ("renewal_window_latest_date", jOptYmd r.renewalWindowLatestDate),
      ("renewal_status", jStr r.renewalStatus),
      ("renewal_timely", jOptBool r.renewalTimely),
      ("deemed_not_on_register_from_expiry", jBool r.deemedNotOnRegisterFromExpiry),
      ("board_may_extend_time_with_fee", jBool r.boardMayExtendTimeWithFee),
      ("other_ordinance_offence_cured_by_extension", jBool r.otherOrdinanceOffenceCuredByExtension),
      ("board_may_require_reapplication", jBool r.boardMayRequireReapplication),
      ("leaving_hk_notice_required", jBool r.leavingHkNoticeRequired),
      ("two_year_absence_removal_ground", jBool r.twoYearAbsenceRemovalGround),
      ("amendment_fee_prohibited", jBool r.amendmentFeeProhibited),
      ("raw_particulars_deadline", jOptYmd r.rawParticularsDeadline),
      ("effective_particulars_deadline", jOptYmd r.effectiveParticularsDeadline),
      ("particulars_rollover_applied", jBool r.particularsRolloverApplied),
      ("particulars_notified_timely", jOptBool r.particularsNotifiedTimely),
      ("particulars_days_remaining", jNat r.particularsDaysRemaining),
      ("particulars_days_late", jNat r.particularsDaysLate),
      ("raw_removal_notice_expiry", jOptYmd r.rawRemovalNoticeExpiry),
      ("effective_removal_notice_expiry", jOptYmd r.effectiveRemovalNoticeExpiry),
      ("removal_notice_rollover_applied", jBool r.removalNoticeRolloverApplied),
      ("earliest_lawful_removal_date", jOptYmd r.earliestLawfulRemovalDate),
      ("removal_blocked_by_remedy", jBool r.removalBlockedByRemedy),
      ("removal_permitted_on_evaluation_date", jBool r.removalPermittedOnEvalDate),
      ("fee_refund_entitled", jBool r.feeRefundEntitled),
      ("section_references", jArr (refs.map jStr)),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (thms.map jStr))
    ]
    let allFields :=
      match r.holidayCoverageYears, r.holidayCoverageComplete with
      | some yrs, some ok =>
        baseFields ++ [
          ("holiday_coverage_years", jArr (yrs.map jNat)),
          ("holiday_coverage_complete", jBool ok)
        ]
      | _, _ => baseFields
    .ok (jObj allFields)
  | _ => .error "Usage: hk-rules cap408-builtenv renewal_lapse_and_removal <14 args>"

private def evalMode3Cli (args : List String) : Except String String :=
  match args with
  | [ordStr, actStr, otStr, srvStr, hNotStr, hDateStr, inqSzStr, revOvStr, suspStr, unjustStr, appStr, caJStr, cfaAppStr, cfaExtStr, holCsv, covCsv, weathCsv] => do
    let ord ← match parseOrdinance ordStr with | some o => .ok o | none => .error s!"Invalid ordinance: {ordStr}"
    let act ← match parseActionKind actStr with | some a => .ok a | none => .error s!"Invalid action_kind: {actStr}"
    let otOpt ←
      if otStr.isEmpty then .ok none
      else
        match parseDisciplinaryOrderType otStr with
        | some ot => .ok (some ot)
        | none => .error s!"Invalid order_type: {otStr}"
    if act == .disciplinaryOrder && otOpt.isNone then
      throw "order_type is required when action_kind is disciplinary_order."
    if act != .disciplinaryOrder && otOpt.isSome then
      throw "order_type is only permitted when action_kind is disciplinary_order."
    let srvDate ← parseReqISOStrict srvStr "notice_or_service_date"
    let hNotOpt ← parseOptISOStrict hNotStr "hearing_notice_date"
    let hDateOpt ← parseOptISOStrict hDateStr "hearing_date"
    match hNotOpt, hDateOpt with
    | none, some _ => throw "hearing_date requires hearing_notice_date."
    | some nD, some hD =>
      if hD.toKey < nD.toKey then
        throw "hearing_date cannot precede hearing_notice_date."
    | _, _ => pure ()
    let inqSz ← parseNatBounded inqSzStr 0 maxInquiryCommitteeSize "inquiry_committee_size"
    let revOv ← parseBoolStrict revOvStr "review_committee_overlaps_inquiry"
    let suspM ← parseNatBounded suspStr 0 maxSuspensionMonths "suspension_period_months"
    let unjust ← parseBoolStrict unjustStr "unjust_and_inequitable_finding"
    let appOpt ← parseOptISOStrict appStr "appeal_notice_date"
    match appOpt with
    | some aD =>
      if aD.toKey < srvDate.toKey then
        throw "appeal_notice_date cannot precede notice_or_service_date."
    | none => pure ()
    let caJOpt ← parseOptISOStrict caJStr "ca_judgment_date"
    match appOpt, caJOpt with
    | none, some _ => throw "ca_judgment_date requires appeal_notice_date."
    | some aD, some jD =>
      if jD.toKey < aD.toKey then
        throw "ca_judgment_date cannot precede appeal_notice_date."
    | _, _ => pure ()
    let cfaAppOpt ← parseOptISOStrict cfaAppStr "cfa_leave_application_date"
    match caJOpt, cfaAppOpt with
    | none, some _ => throw "cfa_leave_application_date requires ca_judgment_date."
    | some jD, some lD =>
      if lD.toKey < jD.toKey then
        throw "cfa_leave_application_date cannot precede ca_judgment_date."
    | _, _ => pure ()
    let cfaExt ← parseNatBounded cfaExtStr 0 maxCfaLeaveExtensionDays "cfa_leave_extension_days"
    let weathDays ← parseDateCsv weathCsv "severe_weather_dates"
    if weathDays.length > maxWeatherDates then
      throw "severe_weather_dates cannot exceed 62 items."
    let holDays ← parseDateCsv holCsv "holidays"
    let covYears ← parseYearCsv covCsv "holiday_coverage_years"
    let r := evalDisciplinaryAppeal ord act otOpt srvDate hNotOpt hDateOpt inqSz revOv suspM unjust
               appOpt caJOpt cfaAppOpt cfaExt holDays weathDays covYears
    let refs : List String :=
      match act with
      | .disciplinaryOrder =>
        [
          s!"{ord.cap} s. 2(2)-(3)",
          sectionRefFor ord .disciplinaryOffences,
          sectionRefFor ord .inquiryCommittee,
          sectionRefFor ord .disciplinaryOrders,
          sectionRefFor ord .reviewCommittee,
          sectionRefFor ord .serviceOfOrders,
          sectionRefFor ord .publication,
          sectionRefFor ord .appeal,
          "Ord. No. 33 of 1997",
          "Ord. No. 10 of 2005",
          "Ord. No. 25 of 2008",
          "Ord. No. 18 of 2016",
          "Cap. 484 s. 24",
          "Cap. 4A O. 3 r. 4",
          "Cap. 1 s. 71(1A) & (2)"
        ]
      | .refusalOfRegistration =>
        [
          s!"{ord.cap} s. 2(2)-(3)",
          sectionRefFor ord .acceptanceRefusal,
          sectionRefFor ord .appeal,
          "Ord. No. 33 of 1997",
          "Ord. No. 10 of 2005",
          "Ord. No. 18 of 2016",
          "Cap. 484 s. 24",
          "Cap. 4A O. 3 r. 4",
          "Cap. 1 s. 71(1A) & (2)"
        ]
      | .refusalOfRenewal =>
        [
          s!"{ord.cap} s. 2(2)-(3)",
          s!"{sectionRefFor ord .expiryRenewal}(5)",
          sectionRefFor ord .appeal,
          "Ord. No. 33 of 1997",
          "Ord. No. 10 of 2005",
          "Ord. No. 18 of 2016",
          "Cap. 484 s. 24",
          "Cap. 4A O. 3 r. 4",
          "Cap. 1 s. 71(1A) & (2)"
        ]
    let thms := if r.verificationTier == .tier3Lean4Proved then mode3Theorems else []
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "disciplinary_inquiry_and_appeal"),
      ("ordinance", jStr ord.toSlug),
      ("cap", jStr ord.cap),
      ("action_kind", jStr act.toSlug),
      ("order_type", jOptStr (otOpt.map DisciplinaryOrderType.toSlug)),
      ("notice_or_service_date", jStr srvDate.toISO),
      ("ordinance_in_force", jBool r.ordinanceInForce),
      ("inquiry_section", jStr (sectionRefFor ord .inquiryCommittee)),
      ("disciplinary_order_section", jStr (sectionRefFor ord .disciplinaryOrders)),
      ("review_section", jStr (sectionRefFor ord .reviewCommittee)),
      ("service_section", jStr (sectionRefFor ord .serviceOfOrders)),
      ("publication_section", jStr (sectionRefFor ord .publication)),
      ("appeal_section", jStr (sectionRefFor ord .appeal)),
      ("disciplinary_max_fine_cents", jNat r.disciplinaryMaxFineCents),
      ("inquiry_committee_min_members", jNat inquiryCommitteeMinMembersConst),
      ("inquiry_committee_size_valid", jOptBool r.inquiryCommitteeSizeValid),
      ("review_committee_independent", jOptBool r.reviewCommitteeIndependent),
      ("hearing_notice_min_days", jNat inquiryHearingNoticeMinDaysConst),
      ("hearing_notice_days_given", jOptNat r.hearingNoticeDaysGiven),
      ("hearing_notice_valid", jOptBool r.hearingNoticeValid),
      ("suspended_order_max_months", jNat suspendedOrderMaxMonthsConst),
      ("order_statutorily_authorized", jOptBool r.orderStatutorilyAuthorized),
      ("costs_recoverable_as_civil_debt", jBool r.costsRecoverableAsCivilDebt),
      ("costs_taxation_scale_regime", jOptStr r.costsTaxationScaleRegime),
      ("mandatory_newspaper_publication", jBool r.mandatoryNewspaperPublication),
      ("appeal_forum", jStr "Court of Appeal"),
      ("appeal_window_months", jNat appealWindowMonthsConst),
      ("raw_appeal_deadline", jOptYmd r.rawAppealDeadline),
      ("effective_appeal_deadline", jOptYmd r.effectiveAppealDeadline),
      ("appeal_rollover_applied", jBool r.appealRolloverApplied),
      ("appeal_timely", jOptBool r.appealTimely),
      ("appeal_days_remaining", jNat r.appealDaysRemaining),
      ("appeal_days_late", jNat r.appealDaysLate),
      ("court_of_appeal_has_power_to_hear", jOptBool r.courtOfAppealHasPowerToHear),
      ("removal_stay_end_date_no_appeal", jOptYmd r.removalStayEndDateNoAppeal),
      ("cfa_further_appeal_available", jBool r.cfaFurtherAppealAvailable),
      ("cfa_leave_specified_period_days", jOptNat r.cfaLeaveSpecifiedPeriodDays),
      ("raw_cfa_leave_deadline", jOptYmd r.rawCfaLeaveDeadline),
      ("effective_cfa_leave_deadline", jOptYmd r.effectiveCfaLeaveDeadline),
      ("cfa_leave_rollover_applied", jBool r.cfaLeaveRolloverApplied),
      ("cfa_leave_timely", jOptBool r.cfaLeaveTimely),
      ("cfa_leave_days_remaining", jNat r.cfaLeaveDaysRemaining),
      ("cfa_leave_days_late", jNat r.cfaLeaveDaysLate),
      ("section_references", jArr (refs.map jStr)),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (thms.map jStr))
    ]
    let allFields :=
      match r.holidayCoverageYears, r.holidayCoverageComplete with
      | some yrs, some ok =>
        baseFields ++ [
          ("holiday_coverage_years", jArr (yrs.map jNat)),
          ("holiday_coverage_complete", jBool ok)
        ]
      | _, _ => baseFields
    .ok (jObj allFields)
  | _ => .error "Usage: hk-rules cap408-builtenv disciplinary_inquiry_and_appeal <17 args>"

private def evalMode4Cli (args : List String) : Except String String :=
  match args with
  | [ordStr, dateStr, condStr, onRegStr, regBrStr, incBrStr, bldgStr, ovStr, multiStr, supStr, fullCtrlStr, concStr, excStr] => do
    let ord ← match parseOrdinance ordStr with | some o => .ok o | none => .error s!"Invalid ordinance: {ordStr}"
    let condDate ← parseReqISOStrict dateStr "conduct_date"
    let cond ← match parseOffenceConduct condStr with | some c => .ok c | none => .error s!"Invalid offence_conduct: {condStr}"
    let onReg ← parseBoolStrict onRegStr "currently_on_register"
    let regBr ← parseBoolStrict regBrStr "registered_in_claimed_branch"
    let incBr ← parseBoolStrict incBrStr "qualifying_branch_included_in_title"
    let bldg ← parseBoolStrict bldgStr "related_to_buildings_design_construction_fitting_out"
    let ov ← parseBoolStrict ovStr "overseas_institute_member_non_misleading"
    let multi ← parseBoolStrict multiStr "is_multidisciplinary_practice"
    let sup ← parseBoolStrict supStr "supervised_at_each_place_of_business"
    let fullCtrl ← parseBoolStrict fullCtrlStr "full_time_control_and_management"
    let conc ← parseBoolStrict concStr "supervisor_acts_concurrently_unrelated_entity"
    let exc ← parseBoolStrict excStr "has_reasonable_or_lawful_excuse"
    let r := evalTitleCriminalOffence ord condDate cond onReg regBr incBr bldg ov multi sup fullCtrl conc exc
    let refs : List String :=
      match ord with
      | .cap408Arb => ["Cap. 408 s. 3", "Cap. 408 s. 30", "Cap. 408 s. 31", "Cap. 221 Sch. 8"]
      | .cap409Erb => ["Cap. 409 s. 20(1)(e)", "Cap. 409 s. 29", "Cap. 409 s. 30", "Cap. 221 Sch. 8"]
      | .cap417Srb => ["Cap. 417 s. 20(1)(e)", "Cap. 417 s. 29", "Cap. 417 s. 30", "Cap. 221 Sch. 8"]
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "title_and_criminal_offence"),
      ("ordinance", jStr ord.toSlug),
      ("cap", jStr ord.cap),
      ("conduct_date", jStr condDate.toISO),
      ("offence_conduct", jStr cond.toSlug),
      ("ordinance_in_force", jBool r.ordinanceInForce),
      ("title_section", jStr (sectionRefFor ord .useOfTitle)),
      ("offence_section", jStr (sectionRefFor ord .offences)),
      ("protected_titles", jArr (ord.protectedTitles.map jStr)),
      ("bare_generic_title_protected", jBool ord.bareGenericTitleProtected),
      ("cap408_non_building_exemption_applied", jBool r.cap408NonBuildingExemptionApplied),
      ("cap408_overseas_member_exemption_applied", jBool r.cap408OverseasMemberExemptionApplied),
      ("title_use_lawful", jBool r.titleUseLawful),
      ("civil_restraint_order_available", jBool r.civilRestraintOrderAvailable),
      ("disciplinary_offence_wrong_branch_risk", jBool r.disciplinaryOffenceWrongBranchRisk),
      ("criminal_offence_committed", jBool r.criminalOffenceCommitted),
      ("criminal_offence_paragraph", jOptStr r.criminalOffenceParagraph),
      ("fine_level", jOptStr r.fineLevel),
      ("max_fine_cents", jNat r.maxFineCents),
      ("max_imprisonment_months", jNat r.maxImprisonmentMonths),
      ("section_references", jArr (refs.map jStr)),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (mode4Theorems.map jStr))
    ])
  | _ => .error "Usage: hk-rules cap408-builtenv title_and_criminal_offence <13 args>"

def evalCap408BuiltEnvCli (args : List String) : Except String String :=
  match args with
  | "registration_eligibility" :: rest => evalMode1Cli rest
  | "renewal_lapse_and_removal" :: rest => evalMode2Cli rest
  | "disciplinary_inquiry_and_appeal" :: rest => evalMode3Cli rest
  | "title_and_criminal_offence" :: rest => evalMode4Cli rest
  | _ => .error "Usage: hk-rules cap408-builtenv <registration_eligibility|renewal_lapse_and_removal|disciplinary_inquiry_and_appeal|title_and_criminal_offence> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runCap408BuiltEnvCli (args : List String) : IO UInt32 :=
  runCli (evalCap408BuiltEnvCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap408-builtenv", runCap408BuiltEnvCli)
]

end HKRules.Rules.Cap408.BuiltEnvProfessions
