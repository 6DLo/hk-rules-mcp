/-
  HKRules.Rules.Cap485.MpfaIntermediaryRegistration
  Clean-room formalization of Hong Kong Mandatory Provident Fund Schemes Ordinance
  (Cap. 485) Part IVA (Ord. No. 16 of 2012, eff. 2012-11-01; Ord. No. 12 of 2015 IA
  reforms eff. 2017-06-26 & 2019-09-23), Mandatory Provident Fund Schemes (Fees)
  Regulation (Cap. 485C Sch. 1, eff. 2018-01-01), Mandatory Provident Fund Schemes
  (General) Regulation (Cap. 485A s. 204 2-month appeal window), and non-statutory
  MPFA Guidelines VI.4 on Continuing Training for Subsidiary Intermediaries
  (v1 eff. 2013-01-01: 10h/2h core; v2 eff. 2024-01-01: 15h/4h core).

  Every exported theorem is universally quantified over `evalMpfaIntermediary` or
  its exact helper definitions invoked by `hk-rules cap485-mpfa-intermediary`.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap485.MpfaIntermediaryRegistration

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory & Guideline Constants -/

def ruleId : String := "hk_statutes.cap485.part_iva_mpfa_intermediary_registration"

def partIvaCutoff : YMD := { year := 2012, month := 11, day := 1 }
def cpdV1Cutoff : YMD := { year := 2013, month := 1, day := 1 }
def iaInsurerCutoff : YMD := { year := 2017, month := 6, day := 26 }
def feesCutoff : YMD := { year := 2018, month := 1, day := 1 }
def iaIntermediaryCutoff : YMD := { year := 2019, month := 9, day := 23 }
def cpdV2Cutoff : YMD := { year := 2024, month := 1, day := 1 }

def minRosPerPi : Nat := 1
def disciplinaryLookbackYears : Nat := 1
def siExamValidityYears : Nat := 1
def siPriorRegExemptionYears : Nat := 3
def piWithoutRoGraceDays : Nat := 90
def siUnattachedGraceDays : Nat := 90

def s34nGenIndFineCents : Nat := 500000000
def s34nGenIndJailMonths : Nat := 84
def s34nGenIndDailyCents : Nat := 10000000
def s34nGenSumFineCents : Nat := 50000000
def s34nGenSumJailMonths : Nat := 24
def s34nGenSumDailyCents : Nat := 1000000

def s34nEmpIndFineCents : Nat := 100000000
def s34nEmpIndJailMonths : Nat := 24
def s34nEmpIndDailyCents : Nat := 2000000
def s34nEmpSumFineCents : Nat := 10000000
def s34nEmpSumJailMonths : Nat := 6
def s34nEmpSumDailyCents : Nat := 200000

def s34nTitleFineCents : Nat := 10000000
def s34nTitleDailyCents : Nat := 200000

def s34zwFixedCeilingCents : Nat := 1000000000
def s34zwProfitLossMultiplier : Nat := 3

def s34zpNoticeMinDays : Nat := 30
def s34zpPostSuspRevocationDays : Nat := 30

def annualReturnDueMonths : Nat := 1
def annualFeeDueMonths : Nat := 1
def annualFeeLateSurchargeBps : Nat := 1000
def suspensionOverdueMonths : Nat := 3
def suspensionPriorNoticeWd : Nat := 15
def annualPostSuspRevocationDays : Nat := 30

def piAppFeeCents : Nat := 234000
def siAppFeeCents : Nat := 29000
def siAttachFeeCents : Nat := 13000
def roAppFeeCents : Nat := 66000
def piAnnualFeeCents : Nat := 143000
def siAnnualFeeCents : Nat := 18000

def enactedAppealMonths : Nat := 2
def unenacted2026BillAppealDays : Nat := 21

def vi4V1FullTotal : Nat := 100
def vi4V1FullCore : Nat := 20
def vi4V1Q2Total : Nat := 80
def vi4V1Q2Core : Nat := 20
def vi4V1Q3Total : Nat := 60
def vi4V1Q3Core : Nat := 20
def vi4V1Q4Total : Nat := 0
def vi4V1Q4Core : Nat := 0

def vi4V2FullTotal : Nat := 150
def vi4V2FullCore : Nat := 40
def vi4V2Q2Total : Nat := 120
def vi4V2Q2Core : Nat := 40
def vi4V2Q3Total : Nat := 80
def vi4V2Q3Core : Nat := 40
def vi4V2Q4Total : Nat := 0
def vi4V2Q4Core : Nat := 0

def vi4ReportingMonth : Nat := 1
def vi4ReportingDay : Nat := 31
def vi4RecordRetentionYears : Nat := 3

def maxAmountCents : Nat := 100000000000000
def maxRoCount : Nat := 500
def maxContinuingDays : Nat := 3650
def maxCpdHoursTenths : Nat := 10000

def leanTheorems : List String := [
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_part_iva_inactive_before_2012_11_01",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34z_hkma_default_priority",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34z_ia_beats_sfc_without_hkma",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34z_majority_override_hkma",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34u_type_a_disqualifies_si",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34u5_cpd_revocation_strips_exam_exemption",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34t_pi_requires_type_a_and_ro",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zw6_ceiling_ge_10m_and_3x",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zw6_ceiling_monotone",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zw6_exact_crossover_333333333_vs_333333334",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zw2_conviction_blocks_pecuniary_penalty",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zz_required_on_s34zw2_conviction_order",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34w_ro_authority_failure_not_s34l_crime",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34n_general_strictly_exceeds_employee_penalties",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34m4_6_advice_only_does_not_exempt_inducement",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_vi4_v2_2024_ge_v1_and_q4_exempt",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_vi4_cpd_shortfall_conservation",
  "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_cap485c_fees_zero_before_2018_and_overall_compliant_iff"
]

/-! ## Domain Types -/

inductive ApplicantRole where
  | principalIntermediary
  | subsidiaryIntermediary
  | responsibleOfficer
  | unregisteredPerson
  deriving Repr, DecidableEq

def ApplicantRole.toSlug : ApplicantRole → String
  | .principalIntermediary => "principal_intermediary"
  | .subsidiaryIntermediary => "subsidiary_intermediary"
  | .responsibleOfficer => "responsible_officer"
  | .unregisteredPerson => "unregistered_person"

def ApplicantRole.ofSlug? : String → Option ApplicantRole
  | "principal_intermediary" => some .principalIntermediary
  | "subsidiary_intermediary" => some .subsidiaryIntermediary
  | "responsible_officer" => some .responsibleOfficer
  | "unregistered_person" => some .unregisteredPerson
  | _ => Option.none

inductive IndustryRegulator where
  | none
  | hkma
  | ia
  | sfc
  deriving Repr, DecidableEq

def IndustryRegulator.toSlug : IndustryRegulator → String
  | .none => "none"
  | .hkma => "hkma"
  | .ia => "ia"
  | .sfc => "sfc"

def IndustryRegulator.ofSlug? : String → Option IndustryRegulator
  | "none" => some .none
  | "hkma" => some .hkma
  | "ia" => some .ia
  | "sfc" => some .sfc
  | _ => Option.none

inductive ActivityConduct where
  | none
  | regulatedActivityInducement
  | regulatedAdviceOnly
  | holdingOutBusinessOrReward
  | restrictedTitleOnly
  deriving Repr, DecidableEq

def ActivityConduct.toSlug : ActivityConduct → String
  | .none => "none"
  | .regulatedActivityInducement => "regulated_activity_inducement"
  | .regulatedAdviceOnly => "regulated_advice_only"
  | .holdingOutBusinessOrReward => "holding_out_business_or_reward"
  | .restrictedTitleOnly => "restricted_title_only"

def ActivityConduct.ofSlug? : String → Option ActivityConduct
  | "none" => some .none
  | "regulated_activity_inducement" => some .regulatedActivityInducement
  | "regulated_advice_only" => some .regulatedAdviceOnly
  | "holding_out_business_or_reward" => some .holdingOutBusinessOrReward
  | "restricted_title_only" => some .restrictedTitleOnly
  | _ => Option.none

inductive StatutoryExemption where
  | none
  | trusteeEmployerServiceProviderStatutoryDuty
  | mpfaStatutoryFunction
  | solicitorCounselCpaTrustCompanyWhollyIncidental
  | publicMediaOrBroadcast
  | intraGroupWhollyOwnedCompany
  | sfcS105AuthorizedAd
  deriving Repr, DecidableEq

def StatutoryExemption.toSlug : StatutoryExemption → String
  | .none => "none"
  | .trusteeEmployerServiceProviderStatutoryDuty => "trustee_employer_service_provider_statutory_duty"
  | .mpfaStatutoryFunction => "mpfa_statutory_function"
  | .solicitorCounselCpaTrustCompanyWhollyIncidental => "solicitor_counsel_cpa_trust_company_wholly_incidental"
  | .publicMediaOrBroadcast => "public_media_or_broadcast"
  | .intraGroupWhollyOwnedCompany => "intra_group_wholly_owned_company"
  | .sfcS105AuthorizedAd => "sfc_s105_authorized_ad"

def StatutoryExemption.ofSlug? : String → Option StatutoryExemption
  | "none" => some .none
  | "trustee_employer_service_provider_statutory_duty" => some .trusteeEmployerServiceProviderStatutoryDuty
  | "mpfa_statutory_function" => some .mpfaStatutoryFunction
  | "solicitor_counsel_cpa_trust_company_wholly_incidental" => some .solicitorCounselCpaTrustCompanyWhollyIncidental
  | "public_media_or_broadcast" => some .publicMediaOrBroadcast
  | "intra_group_wholly_owned_company" => some .intraGroupWhollyOwnedCompany
  | "sfc_s105_authorized_ad" => some .sfcS105AuthorizedAd
  | _ => Option.none

inductive CpdQuarter where
  | existingOrQ1
  | newQ2AprJun
  | newQ3JulSep
  | newQ4OctDec
  deriving Repr, DecidableEq

def CpdQuarter.toSlug : CpdQuarter → String
  | .existingOrQ1 => "existing_or_q1"
  | .newQ2AprJun => "new_q2_apr_jun"
  | .newQ3JulSep => "new_q3_jul_sep"
  | .newQ4OctDec => "new_q4_oct_dec"

def CpdQuarter.ofSlug? : String → Option CpdQuarter
  | "existing_or_q1" => some .existingOrQ1
  | "new_q2_apr_jun" => some .newQ2AprJun
  | "new_q3_jul_sep" => some .newQ3JulSep
  | "new_q4_oct_dec" => some .newQ4OctDec
  | _ => Option.none

inductive DisciplinaryBasis where
  | none
  | performanceRequirementBreach
  | criminalConvictionUnderCap485
  deriving Repr, DecidableEq

def DisciplinaryBasis.toSlug : DisciplinaryBasis → String
  | .none => "none"
  | .performanceRequirementBreach => "performance_requirement_breach"
  | .criminalConvictionUnderCap485 => "criminal_conviction_under_cap485"

def DisciplinaryBasis.ofSlug? : String → Option DisciplinaryBasis
  | "none" => some .none
  | "performance_requirement_breach" => some .performanceRequirementBreach
  | "criminal_conviction_under_cap485" => some .criminalConvictionUnderCap485
  | _ => Option.none

structure MpfaIntermediaryInput where
  evaluationDate : YMD
  applicantRole : ApplicantRole
  typeAHkma : Bool
  typeAIa : Bool
  typeASfc : Bool
  majorityBusinessRegulator : IndustryRegulator
  typeBHkma : Bool
  typeBIa : Bool
  typeBSfc : Bool
  isIndividual : Bool
  isLicensedInsuranceAgency : Bool
  approvedRoCount : Nat
  attachedToActivePi : Bool
  piFrontlineRegulator : IndustryRegulator
  industryQualRevokedWithin1y : Bool
  industryQualSuspended : Bool
  mpfRegOrRoRevokedWithin1y : Bool
  mpfDisqualified : Bool
  examPassedWithin1y : Bool
  priorSiRevokedWithin3y : Bool
  priorRevocationUnderS34zpCpd : Bool
  roHasSufficientAuthorityAndResources : Bool
  registrationOrAttachmentSuspended : Bool
  activityConduct : ActivityConduct
  statutoryExemption : StatutoryExemption
  actingAsEmployeeAgentOrRep : Bool
  continuingOffenceDays : Nat
  evaluateCpd : Bool
  cpdRegistrationQuarter : CpdQuarter
  cpdCoreHoursTenths : Nat
  cpdNonCoreHoursTenths : Nat
  cpdPriorYearRemedialCoreTenths : Nat
  cpdPriorYearRemedialNonCoreTenths : Nat
  disciplinaryBasis : DisciplinaryBasis
  profitGainedOrLossAvoidedCents : Nat
  proposedPecuniaryPenaltyCents : Nat
  frontlineRegulatorInvestigatedS34zu : Bool
  s34zzNoticeAndRepresentationGiven : Bool
  decisionNoticeDate? : Option YMD
  annualFeeLate : Bool
  deriving Repr, DecidableEq

structure RegimeOutcome where
  partIvaActive : Bool
  regimePhase : String
  iaRegulatoryPhase : String
  feesRegimeActive : Bool
  deriving Repr, DecidableEq

structure RegistrationOutcome where
  assignedFrontlineRegulator : IndustryRegulator
  frontlineRegulatorBasis : String
  registrationEligible : Bool
  siExamExemptS34u5 : Bool
  siExamGateOk : Bool
  reasons : List String
  deriving Repr, DecidableEq

structure S34nExposure where
  breach : Bool
  exemptionApplied : String
  offenceProvision : String
  indictmentMaxFineCents : Nat
  indictmentMaxImprisonmentMonths : Nat
  indictmentDailyFineCents : Nat
  indictmentTotalMonetaryCents : Nat
  summaryMaxFineCents : Nat
  summaryMaxImprisonmentMonths : Nat
  summaryDailyFineCents : Nat
  summaryTotalMonetaryCents : Nat
  reason? : Option String
  deriving Repr, DecidableEq

structure CpdOutcome where
  applicable : Bool
  regime : String
  requiredTotalTenths : Nat
  requiredCoreTenths : Nat
  qualifyingCoreTenths : Nat
  qualifyingNonCoreTenths : Nat
  qualifyingTotalTenths : Nat
  totalShortfallTenths : Nat
  coreShortfallTenths : Nat
  compliant : Bool
  completionDeadline? : Option String
  annualReturnDeadline? : Option String
  reasons : List String
  deriving Repr, DecidableEq

structure DisciplinaryOutcome where
  threeTimesProfitLossCents : Nat
  penaltyCeilingCents : Nat
  bindingLimb : String
  pecuniaryPenaltyEmpowered : Bool
  proceduralPrerequisitesMet : Bool
  proposedWithinCeiling : Bool
  proposedExcessCents : Nat
  reasons : List String
  deriving Repr, DecidableEq

structure FeeSchedule where
  applicationFeeCents : Nat
  attachmentFeeCents : Nat
  annualFeeCents : Nat
  annualFeeLateSurchargeCents : Nat
  totalAnnualFeePayableCents : Nat
  deriving Repr, DecidableEq

structure MpfaIntermediaryResult where
  regime : RegimeOutcome
  registration : RegistrationOutcome
  prohibition : S34nExposure
  cpd : CpdOutcome
  disciplinary : DisciplinaryOutcome
  fees : FeeSchedule
  appealDeadlineDate? : Option YMD
  overallCompliant : Bool
  nonComplianceReasons : List String
  deriving Repr, DecidableEq

/-! ## Core Statutory Helpers -/

private def pad2 (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

private def pad4 (n : Nat) : String :=
  if n < 10 then s!"000{n}"
  else if n < 100 then s!"00{n}"
  else if n < 1000 then s!"0{n}"
  else toString n

def formatYmdIso (d : YMD) : String :=
  s!"{pad4 d.year}-{pad2 d.month}-{pad2 d.day}"

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let totalM0 := d.year * 12 + (d.month - 1) + months
  let ny := totalM0 / 12
  let nm := (totalM0 % 12) + 1
  let nd := Nat.min d.day (daysInMonth ny nm)
  { year := ny, month := nm, day := nd }

def appendIf (cond : Bool) (item : String) (acc : List String) : List String :=
  if cond then acc ++ [item] else acc

private theorem appendIf_ne_nil_of_ne_nil {xs : List String} {c : Bool} {s : String}
    (h : xs ≠ []) : appendIf c s xs ≠ [] := by
  unfold appendIf
  cases c <;> simp [h]

private theorem appendIf_true_ne_nil (xs : List String) (s : String) :
    appendIf true s xs ≠ [] := by
  simp [appendIf]

def assignPiFrontlineRegulator
    (typeAHkma typeAIa typeASfc : Bool)
    (majorityReg : IndustryRegulator) : IndustryRegulator × String :=
  let c : Nat := (if typeAHkma then 1 else 0) + (if typeAIa then 1 else 0) + (if typeASfc then 1 else 0)
  if c == 0 then
    (.none, "none")
  else if c == 1 then
    if typeAHkma then (.hkma, "s34z_4_sole_type_a_regulator")
    else if typeAIa then (.ia, "s34z_4_sole_type_a_regulator")
    else (.sfc, "s34z_4_sole_type_a_regulator")
  else if typeAHkma then
    if majorityReg == .ia && typeAIa then (.ia, "s34z_5b_majority_business_override")
    else if majorityReg == .sfc && typeASfc then (.sfc, "s34z_5b_majority_business_override")
    else (.hkma, "s34z_5a_hkma_default_priority")
  else
    if majorityReg == .sfc then (.sfc, "s34z_6b_majority_business_override")
    else (.ia, "s34z_6a_ia_default_priority")

def hasTypeBForRegulator (reg : IndustryRegulator) (typeBHkma typeBIa typeBSfc : Bool) : Bool :=
  match reg with
  | .hkma => typeBHkma
  | .ia => typeBIa
  | .sfc => typeBSfc
  | .none => false

def calcS34zwCeilingCents (profitLossCents : Nat) : Nat :=
  if s34zwProfitLossMultiplier * profitLossCents > s34zwFixedCeilingCents then
    s34zwProfitLossMultiplier * profitLossCents
  else
    s34zwFixedCeilingCents

def calcS34zwBindingLimb (profitLossCents : Nat) : String :=
  if s34zwProfitLossMultiplier * profitLossCents > s34zwFixedCeilingCents then
    "three_times_profit_or_loss_avoided"
  else
    "fixed_10m_hkd"

def requiredVi4CpdTenths (evalDate : YMD) (q : CpdQuarter) : String × Nat × Nat :=
  if evalDate.toKey < cpdV1Cutoff.toKey then
    ("pre_vi4_guidelines", 0, 0)
  else if evalDate.toKey < cpdV2Cutoff.toKey then
    match q with
    | .existingOrQ1 => ("vi4_v1_2013_to_2023", vi4V1FullTotal, vi4V1FullCore)
    | .newQ2AprJun => ("vi4_v1_2013_to_2023", vi4V1Q2Total, vi4V1Q2Core)
    | .newQ3JulSep => ("vi4_v1_2013_to_2023", vi4V1Q3Total, vi4V1Q3Core)
    | .newQ4OctDec => ("vi4_v1_2013_to_2023", vi4V1Q4Total, vi4V1Q4Core)
  else
    match q with
    | .existingOrQ1 => ("vi4_v2_2024_onwards", vi4V2FullTotal, vi4V2FullCore)
    | .newQ2AprJun => ("vi4_v2_2024_onwards", vi4V2Q2Total, vi4V2Q2Core)
    | .newQ3JulSep => ("vi4_v2_2024_onwards", vi4V2Q3Total, vi4V2Q3Core)
    | .newQ4OctDec => ("vi4_v2_2024_onwards", vi4V2Q4Total, vi4V2Q4Core)

def evalRegimeOutcome (evalDate : YMD) : RegimeOutcome :=
  let evalKey := evalDate.toKey
  let partIvaActive := decide (partIvaCutoff.toKey ≤ evalKey)
  let feesActive := decide (feesCutoff.toKey ≤ evalKey)
  let (regimePhase, iaPhase) :=
    if !partIvaActive then ("pre_part_iva", "legacy_oci_sro")
    else if evalKey < iaInsurerCutoff.toKey then ("part_iva_legacy_oci_sro", "legacy_oci_sro")
    else if evalKey < feesCutoff.toKey then ("part_iva_ia_insurer_nil_fees", "ia_insurer_sro_intermediary")
    else if evalKey < iaIntermediaryCutoff.toKey then ("part_iva_ia_insurer_fees_active", "ia_insurer_sro_intermediary")
    else if evalKey < cpdV2Cutoff.toKey then ("part_iva_ia_direct_cpd_v1", "ia_direct_licensing")
    else ("part_iva_ia_direct_cpd_v2", "ia_direct_licensing")
  { partIvaActive := partIvaActive
    regimePhase := regimePhase
    iaRegulatoryPhase := iaPhase
    feesRegimeActive := feesActive }

def evalRegReasons (partIvaActive : Bool) (inp : MpfaIntermediaryInput) : List String :=
  if !partIvaActive then []
  else
    let hasTypeA := inp.typeAHkma || inp.typeAIa || inp.typeASfc
    let hasTypeB := inp.typeBHkma || inp.typeBIa || inp.typeBSfc
    let siMatchesPiFr :=
      inp.attachedToActivePi &&
      inp.piFrontlineRegulator != .none &&
      hasTypeBForRegulator inp.piFrontlineRegulator inp.typeBHkma inp.typeBIa inp.typeBSfc
    let siExamExempt := inp.priorSiRevokedWithin3y && !inp.priorRevocationUnderS34zpCpd
    let siExamGateOk := !inp.isIndividual || inp.examPassedWithin1y || siExamExempt
    match inp.applicantRole with
    | .principalIntermediary =>
      [] |> appendIf (inp.isLicensedInsuranceAgency && !hasTypeA) "cap485_s34e_insurance_agency_is_type_b_not_type_a"
         |> appendIf (!hasTypeA) "s34t_missing_type_a_regulatee_qualification"
         |> appendIf inp.industryQualRevokedWithin1y "s34t_type_a_revoked_within_1y"
         |> appendIf inp.industryQualSuspended "s34t_type_a_suspended"
         |> appendIf inp.mpfRegOrRoRevokedWithin1y "s34t_mpf_registration_revoked_within_1y"
         |> appendIf inp.mpfDisqualified "s34t_mpf_disqualified"
         |> appendIf (inp.approvedRoCount < minRosPerPi) "s34t_missing_responsible_officer_min_1"
    | .subsidiaryIntermediary =>
      let r0 :=
        [] |> appendIf hasTypeA "s34u_applicant_cannot_be_type_a_regulatee"
           |> appendIf (!hasTypeB) "s34u_missing_type_b_regulatee_qualification"
           |> appendIf inp.industryQualRevokedWithin1y "s34u_type_b_revoked_within_1y"
           |> appendIf inp.industryQualSuspended "s34u_type_b_suspended"
           |> appendIf inp.mpfRegOrRoRevokedWithin1y "s34u_mpf_registration_revoked_within_1y"
           |> appendIf inp.mpfDisqualified "s34u_mpf_disqualified"
      let r1 :=
        if !siExamGateOk then
          if inp.priorSiRevokedWithin3y && inp.priorRevocationUnderS34zpCpd then
            r0 ++ ["s34u_exam_required_cpd_revocation_forfeited_exemption"]
          else
            r0 ++ ["s34u_missing_qualifying_exam_within_1y"]
        else r0
      if !inp.attachedToActivePi then
        r1 ++ ["s34u_not_attached_to_active_pi"]
      else if !siMatchesPiFr then
        r1 ++ ["s34v_type_b_mismatch_with_pi_frontline_regulator"]
      else r1
    | .responsibleOfficer =>
      [] |> appendIf (!inp.isIndividual) "s34w_ro_must_be_individual"
         |> appendIf hasTypeA "s34w_applicant_cannot_be_type_a_regulatee"
         |> appendIf (!inp.attachedToActivePi) "s34w_not_attached_si_of_pi"
         |> appendIf inp.registrationOrAttachmentSuspended "s34w_si_registration_or_attachment_suspended"
         |> appendIf (inp.attachedToActivePi && !siMatchesPiFr) "s34w_type_b_mismatch_with_pi_frontline_regulator"
         |> appendIf (inp.industryQualRevokedWithin1y || inp.industryQualSuspended) "s34w_industry_qual_not_in_good_standing"
         |> appendIf (!inp.roHasSufficientAuthorityAndResources) "s34w_insufficient_authority_resources_or_support"
         |> appendIf inp.mpfRegOrRoRevokedWithin1y "s34w_ro_approval_revoked_within_1y"
         |> appendIf inp.mpfDisqualified "s34w_ro_disqualified"
    | .unregisteredPerson => []

def evalRegistrationSection (partIvaActive : Bool) (inp : MpfaIntermediaryInput) : RegistrationOutcome :=
  let (assignedFr, frBasis) :=
    if !partIvaActive then (.none, "not_applicable_pre_part_iva")
    else match inp.applicantRole with
      | .principalIntermediary =>
        assignPiFrontlineRegulator inp.typeAHkma inp.typeAIa inp.typeASfc inp.majorityBusinessRegulator
      | .subsidiaryIntermediary =>
        if inp.attachedToActivePi && inp.piFrontlineRegulator != .none then
          (inp.piFrontlineRegulator, "s34za_1_inherits_pi_frontline_regulator")
        else (.none, "none")
      | .responsibleOfficer =>
        if inp.attachedToActivePi && inp.piFrontlineRegulator != .none then
          (inp.piFrontlineRegulator, "s34zb_1_inherits_pi_frontline_regulator")
        else (.none, "none")
      | .unregisteredPerson => (.none, "none")
  let siExamExempt := inp.priorSiRevokedWithin3y && !inp.priorRevocationUnderS34zpCpd
  let siExamGateOk := !inp.isIndividual || inp.examPassedWithin1y || siExamExempt
  let regReasons := evalRegReasons partIvaActive inp
  let eligible : Bool :=
    if !partIvaActive then false
    else match inp.applicantRole with
      | .unregisteredPerson => false
      | _ => regReasons.isEmpty
  { assignedFrontlineRegulator := assignedFr
    frontlineRegulatorBasis := frBasis
    registrationEligible := eligible
    siExamExemptS34u5 := siExamExempt
    siExamGateOk := siExamGateOk
    reasons := regReasons }

private def mkS34nExposure
    (continuingDays : Nat) (br : Bool) (exTag prov : String)
    (iF iJ iD sF sJ sD : Nat) (r? : Option String) : S34nExposure :=
  { breach := br
    exemptionApplied := exTag
    offenceProvision := prov
    indictmentMaxFineCents := iF
    indictmentMaxImprisonmentMonths := iJ
    indictmentDailyFineCents := iD
    indictmentTotalMonetaryCents := iF + continuingDays * iD
    summaryMaxFineCents := sF
    summaryMaxImprisonmentMonths := sJ
    summaryDailyFineCents := sD
    summaryTotalMonetaryCents := sF + continuingDays * sD
    reason? := r? }

def calcS34nExposure
    (partIvaActive : Bool)
    (role : ApplicantRole)
    (registrationEligible : Bool)
    (roUnderlyingAttachedSiOk : Bool)
    (attachedToActivePi : Bool)
    (regOrAttachSuspended : Bool)
    (conduct : ActivityConduct)
    (exemption : StatutoryExemption)
    (actingAsEmpRep : Bool)
    (continuingDays : Nat) : S34nExposure :=
  let activeIntermediaryExempt : Bool :=
    match role with
    | .principalIntermediary => registrationEligible && !regOrAttachSuspended
    | .subsidiaryIntermediary => registrationEligible && attachedToActivePi && !regOrAttachSuspended
    | .responsibleOfficer => roUnderlyingAttachedSiOk && !regOrAttachSuspended
    | .unregisteredPerson => false
  let titleIntermediaryExempt : Bool :=
    match role with
    | .principalIntermediary => registrationEligible
    | .subsidiaryIntermediary => registrationEligible
    | .responsibleOfficer => roUnderlyingAttachedSiOk
    | .unregisteredPerson => false
  if !partIvaActive || conduct == .none then
    mkS34nExposure continuingDays false "not_applicable" "none" 0 0 0 0 0 0 Option.none
  else if conduct == .restrictedTitleOnly then
    if titleIntermediaryExempt then
      mkS34nExposure continuingDays false "s34m_2_registered_intermediary_title" "none" 0 0 0 0 0 0 Option.none
    else
      mkS34nExposure continuingDays true "none" "s34n_4_restricted_title" 0 0 0 s34nTitleFineCents 0 s34nTitleDailyCents
        (some "s34l3_unauthorized_restricted_title")
  else
    let broadExempt : Bool :=
      exemption == .trusteeEmployerServiceProviderStatutoryDuty ||
      exemption == .mpfaStatutoryFunction ||
      exemption == .sfcS105AuthorizedAd
    let adviceOnlyExempt : Bool :=
      conduct == .regulatedAdviceOnly &&
      (exemption == .solicitorCounselCpaTrustCompanyWhollyIncidental ||
       exemption == .publicMediaOrBroadcast ||
       exemption == .intraGroupWhollyOwnedCompany)
    if activeIntermediaryExempt then
      mkS34nExposure continuingDays false "s34m_1_active_registered_intermediary" "none" 0 0 0 0 0 0 Option.none
    else if broadExempt then
      let tag :=
        if exemption == .sfcS105AuthorizedAd then "s34f_2_sfc_s105_authorized_ad"
        else s!"s34m_3_{exemption.toSlug}"
      mkS34nExposure continuingDays false tag "none" 0 0 0 0 0 0 Option.none
    else if adviceOnlyExempt then
      mkS34nExposure continuingDays false s!"s34m_4_to_6_{exemption.toSlug}" "none" 0 0 0 0 0 0 Option.none
    else if actingAsEmpRep then
      mkS34nExposure continuingDays true "none" "s34n_3_employee_agent_or_rep"
        s34nEmpIndFineCents s34nEmpIndJailMonths s34nEmpIndDailyCents
        s34nEmpSumFineCents s34nEmpSumJailMonths s34nEmpSumDailyCents
        (some "s34l_prohibited_unregistered_or_suspended_regulated_activity")
    else
      mkS34nExposure continuingDays true "none" "s34n_2_general_prohibition"
        s34nGenIndFineCents s34nGenIndJailMonths s34nGenIndDailyCents
        s34nGenSumFineCents s34nGenSumJailMonths s34nGenSumDailyCents
        (some "s34l_prohibited_unregistered_or_suspended_regulated_activity")

private def cpdDeadlinesForYear (y : Nat) : String × String :=
  (s!"{pad4 y}-12-31", s!"{pad4 (y + 1)}-{pad2 vi4ReportingMonth}-{pad2 vi4ReportingDay}")

def evalCpdSection (partIvaActive : Bool) (inp : MpfaIntermediaryInput) : CpdOutcome :=
  let req := requiredVi4CpdTenths inp.evaluationDate inp.cpdRegistrationQuarter
  let cpdRegime := req.1
  let rawReqTotal := req.2.1
  let rawReqCore := req.2.2
  let isSiOrRo :=
    inp.applicantRole == .subsidiaryIntermediary || inp.applicantRole == .responsibleOfficer
  let cpdApplicable :=
    partIvaActive && inp.evaluateCpd && decide (cpdV1Cutoff.toKey ≤ inp.evaluationDate.toKey) &&
    inp.isIndividual && isSiOrRo
  let qualCore := inp.cpdCoreHoursTenths - inp.cpdPriorYearRemedialCoreTenths
  let qualNonCore := inp.cpdNonCoreHoursTenths - inp.cpdPriorYearRemedialNonCoreTenths
  let qualTotal := qualCore + qualNonCore
  if cpdApplicable then
    let ts := rawReqTotal - qualTotal
    let cs := rawReqCore - qualCore
    let dl := cpdDeadlinesForYear inp.evaluationDate.year
    let rs :=
      [] |> appendIf (ts > 0) "vi4_cpd_total_hours_shortfall"
         |> appendIf (cs > 0) "vi4_cpd_core_hours_shortfall"
    { applicable := true
      regime := cpdRegime
      requiredTotalTenths := rawReqTotal
      requiredCoreTenths := rawReqCore
      qualifyingCoreTenths := qualCore
      qualifyingNonCoreTenths := qualNonCore
      qualifyingTotalTenths := qualTotal
      totalShortfallTenths := ts
      coreShortfallTenths := cs
      compliant := ts == 0 && cs == 0
      completionDeadline? := some dl.1
      annualReturnDeadline? := some dl.2
      reasons := rs }
  else
    { applicable := false
      regime := cpdRegime
      requiredTotalTenths := 0
      requiredCoreTenths := 0
      qualifyingCoreTenths := qualCore
      qualifyingNonCoreTenths := qualNonCore
      qualifyingTotalTenths := qualTotal
      totalShortfallTenths := 0
      coreShortfallTenths := 0
      compliant := true
      completionDeadline? := Option.none
      annualReturnDeadline? := Option.none
      reasons := [] }

def evalDisciplinarySection (partIvaActive : Bool) (inp : MpfaIntermediaryInput) : DisciplinaryOutcome :=
  let threeX := s34zwProfitLossMultiplier * inp.profitGainedOrLossAvoidedCents
  if !partIvaActive then
    { threeTimesProfitLossCents := threeX
      penaltyCeilingCents := 0
      bindingLimb := "not_applicable_pre_part_iva"
      pecuniaryPenaltyEmpowered := false
      proceduralPrerequisitesMet := true
      proposedWithinCeiling := true
      proposedExcessCents := 0
      reasons := [] }
  else
    let ceil := calcS34zwCeilingCents inp.profitGainedOrLossAvoidedCents
    let limb := calcS34zwBindingLimb inp.profitGainedOrLossAvoidedCents
    match inp.disciplinaryBasis with
    | .performanceRequirementBreach =>
      let procMet := inp.frontlineRegulatorInvestigatedS34zu && inp.s34zzNoticeAndRepresentationGiven
      let within := decide (inp.proposedPecuniaryPenaltyCents ≤ ceil)
      let excess := inp.proposedPecuniaryPenaltyCents - ceil
      let rs :=
        [] |> appendIf (!inp.frontlineRegulatorInvestigatedS34zu) "s34zw7_missing_frontline_regulator_s34zu_investigation"
           |> appendIf (!inp.s34zzNoticeAndRepresentationGiven) "s34zw7_missing_s34zz_notice_and_representations"
           |> appendIf (!within) "s34zw6_penalty_exceeds_statutory_ceiling"
      { threeTimesProfitLossCents := threeX
        penaltyCeilingCents := ceil
        bindingLimb := limb
        pecuniaryPenaltyEmpowered := true
        proceduralPrerequisitesMet := procMet
        proposedWithinCeiling := within
        proposedExcessCents := excess
        reasons := rs }
    | .criminalConvictionUnderCap485 =>
      let within := inp.proposedPecuniaryPenaltyCents == 0
      let rs :=
        [] |> appendIf (!inp.s34zzNoticeAndRepresentationGiven) "s34zz_missing_notice_and_representations"
           |> appendIf (inp.proposedPecuniaryPenaltyCents > 0) "s34zw2_pecuniary_penalty_not_empowered_on_conviction"
      { threeTimesProfitLossCents := threeX
        penaltyCeilingCents := ceil
        bindingLimb := limb
        pecuniaryPenaltyEmpowered := false
        proceduralPrerequisitesMet := inp.s34zzNoticeAndRepresentationGiven
        proposedWithinCeiling := within
        proposedExcessCents := inp.proposedPecuniaryPenaltyCents
        reasons := rs }
    | .none =>
      let within := decide (inp.proposedPecuniaryPenaltyCents ≤ ceil)
      let excess := inp.proposedPecuniaryPenaltyCents - ceil
      let rs :=
        [] |> appendIf (!within) "s34zw6_penalty_exceeds_statutory_ceiling"
      { threeTimesProfitLossCents := threeX
        penaltyCeilingCents := ceil
        bindingLimb := limb
        pecuniaryPenaltyEmpowered := false
        proceduralPrerequisitesMet := true
        proposedWithinCeiling := within
        proposedExcessCents := excess
        reasons := rs }

def calcFeeSchedule (feesActive : Bool) (role : ApplicantRole) (annualFeeLate : Bool) : FeeSchedule :=
  let (appFee, attFee, annFee) :=
    if !feesActive then (0, 0, 0)
    else match role with
      | .unregisteredPerson => (0, 0, 0)
      | .principalIntermediary => (piAppFeeCents, 0, piAnnualFeeCents)
      | .subsidiaryIntermediary => (siAppFeeCents, siAttachFeeCents, siAnnualFeeCents)
      | .responsibleOfficer => (roAppFeeCents, 0, siAnnualFeeCents)
  let lateSur :=
    if annualFeeLate && annFee > 0 then (annFee * annualFeeLateSurchargeBps) / 10000 else 0
  { applicationFeeCents := appFee
    attachmentFeeCents := attFee
    annualFeeCents := annFee
    annualFeeLateSurchargeCents := lateSur
    totalAnnualFeePayableCents := annFee + lateSur }

def roUnderlyingAttachedSiOk (inp : MpfaIntermediaryInput) : Bool :=
  let hasTypeA := inp.typeAHkma || inp.typeAIa || inp.typeASfc
  let hasTypeB := inp.typeBHkma || inp.typeBIa || inp.typeBSfc
  let siMatchesPiFr :=
    inp.attachedToActivePi &&
    inp.piFrontlineRegulator != .none &&
    hasTypeBForRegulator inp.piFrontlineRegulator inp.typeBHkma inp.typeBIa inp.typeBSfc
  inp.isIndividual && !hasTypeA && hasTypeB && inp.attachedToActivePi && siMatchesPiFr &&
  !inp.industryQualRevokedWithin1y && !inp.industryQualSuspended

def evalMpfaIntermediary (inp : MpfaIntermediaryInput) : MpfaIntermediaryResult :=
  let reg := evalRegimeOutcome inp.evaluationDate
  let regn := evalRegistrationSection reg.partIvaActive inp
  let roSiOk := roUnderlyingAttachedSiOk inp
  let s34n :=
    calcS34nExposure reg.partIvaActive inp.applicantRole regn.registrationEligible roSiOk inp.attachedToActivePi
      inp.registrationOrAttachmentSuspended inp.activityConduct inp.statutoryExemption
      inp.actingAsEmployeeAgentOrRep inp.continuingOffenceDays
  let s34nReasons : List String :=
    match s34n.reason? with
    | some r => [r]
    | Option.none => []
  let cpd := evalCpdSection reg.partIvaActive inp
  let disc := evalDisciplinarySection reg.partIvaActive inp
  let fees := calcFeeSchedule reg.feesRegimeActive inp.applicantRole inp.annualFeeLate
  let feeReasons : List String :=
    if inp.annualFeeLate && fees.annualFeeCents > 0 then ["s34zn_annual_fee_overdue_10pct_surcharge"] else []
  let finalReasons := regn.reasons ++ s34nReasons ++ cpd.reasons ++ disc.reasons ++ feeReasons
  let appealDeadline? : Option YMD :=
    if reg.partIvaActive then
      inp.decisionNoticeDate?.map (fun d => addMonthsClamped d enactedAppealMonths)
    else
      Option.none
  { regime := reg
    registration := regn
    prohibition := s34n
    cpd := cpd
    disciplinary := disc
    fees := fees
    appealDeadlineDate? := appealDeadline?
    overallCompliant := finalReasons.isEmpty
    nonComplianceReasons := finalReasons }

/-! ## Universal General-Property Theorems -/

/-- 1. Before 2012-11-01 (Part IVA commencement), statutory Part IVA gates, registration eligibility, CPD, s. 34ZW ceiling, and fees are all inactive/false/zero. -/
theorem cap485_part_iva_inactive_before_2012_11_01
    (inp : MpfaIntermediaryInput)
    (hPre : inp.evaluationDate.toKey < partIvaCutoff.toKey) :
    (evalMpfaIntermediary inp).regime.partIvaActive = false ∧
    (evalMpfaIntermediary inp).registration.registrationEligible = false ∧
    (evalMpfaIntermediary inp).prohibition.breach = false ∧
    (evalMpfaIntermediary inp).cpd.applicable = false ∧
    (evalMpfaIntermediary inp).disciplinary.penaltyCeilingCents = 0 ∧
    (evalMpfaIntermediary inp).fees.applicationFeeCents = 0 ∧
    (evalMpfaIntermediary inp).fees.annualFeeCents = 0 := by
  have hPart : decide (partIvaCutoff.toKey ≤ inp.evaluationDate.toKey) = false := by
    simp only [decide_eq_false_iff_not]; omega
  have hOrder : partIvaCutoff.toKey < feesCutoff.toKey := by
    simp [partIvaCutoff, feesCutoff, YMD.toKey]
  have hFees : decide (feesCutoff.toKey ≤ inp.evaluationDate.toKey) = false := by
    simp only [decide_eq_false_iff_not]; omega
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · unfold evalMpfaIntermediary evalRegimeOutcome; simp only [hPart]
  · unfold evalMpfaIntermediary evalRegimeOutcome evalRegistrationSection
    simp only [hPart, Bool.not_false, ↓reduceIte]
  · unfold evalMpfaIntermediary evalRegimeOutcome calcS34nExposure mkS34nExposure
    simp only [hPart, Bool.not_false, Bool.true_or, ↓reduceIte]
  · unfold evalMpfaIntermediary evalRegimeOutcome evalCpdSection
    simp only [hPart, Bool.false_and, Bool.false_eq_true, ↓reduceIte]
  · unfold evalMpfaIntermediary evalRegimeOutcome evalDisciplinarySection
    simp only [hPart, Bool.not_false, ↓reduceIte]
  · unfold evalMpfaIntermediary evalRegimeOutcome calcFeeSchedule
    simp only [hFees, Bool.not_false, ↓reduceIte]
  · unfold evalMpfaIntermediary evalRegimeOutcome calcFeeSchedule
    simp only [hFees, Bool.not_false, ↓reduceIte]

/-- 2. Under s. 34Z(5)(a), a PI holding HKMA Type A status defaults to HKMA as frontline regulator unless overridden by majority business. -/
theorem cap485_s34z_hkma_default_priority
    (typeAIa typeASfc : Bool) :
    (assignPiFrontlineRegulator true typeAIa typeASfc .none).1 = .hkma := by
  cases typeAIa <;> cases typeASfc <;> decide

/-- 3. Under s. 34Z(6), IA takes priority over SFC when HKMA is absent, unless MPFA is satisfied majority business is under SFC. -/
theorem cap485_s34z_ia_beats_sfc_without_hkma (maj : IndustryRegulator) :
    (assignPiFrontlineRegulator false true true maj).1 =
      (if maj == .sfc then .sfc else .ia) := by
  cases maj <;> decide

/-- 4. Under s. 34Z(5)(b), majority business under IA or SFC overrides HKMA default priority when both qualifications are held. -/
theorem cap485_s34z_majority_override_hkma (other : Bool) :
    (assignPiFrontlineRegulator true true other .ia).1 = .ia ∧
    (assignPiFrontlineRegulator true other true .sfc).1 = .sfc := by
  cases other <;> decide

/-- 5. Under s. 34U(4)(a), holding any Type A regulatee qualification disqualifies an SI applicant. -/
theorem cap485_s34u_type_a_disqualifies_si
    (inp : MpfaIntermediaryInput)
    (hAct : partIvaCutoff.toKey ≤ inp.evaluationDate.toKey)
    (hRole : inp.applicantRole = .subsidiaryIntermediary)
    (hTypeA : inp.typeAHkma = true ∨ inp.typeAIa = true ∨ inp.typeASfc = true) :
    (evalMpfaIntermediary inp).registration.registrationEligible = false := by
  have hPart : decide (partIvaCutoff.toKey ≤ inp.evaluationDate.toKey) = true := by
    simp [hAct]
  have hOr : (inp.typeAHkma || inp.typeAIa || inp.typeASfc) = true := by
    rcases hTypeA with h | h | h <;> simp [h]
  have hNe : evalRegReasons true inp ≠ [] := by
    unfold evalRegReasons
    simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte, hRole, hOr]
    split
    · simp
    · split
      · simp
      · split
        · split <;> simp
        · apply appendIf_ne_nil_of_ne_nil
          apply appendIf_ne_nil_of_ne_nil
          apply appendIf_ne_nil_of_ne_nil
          apply appendIf_ne_nil_of_ne_nil
          apply appendIf_ne_nil_of_ne_nil
          exact appendIf_true_ne_nil _ _
  have hEmptyFalse : (evalRegReasons true inp).isEmpty = false := by
    cases hList : evalRegReasons true inp with
    | nil => exact absurd hList hNe
    | cons _ _ => rfl
  simp [evalMpfaIntermediary, evalRegimeOutcome, evalRegistrationSection, hPart, hRole, hEmptyFalse]

/-- 6. Under s. 34U(5)(b), a prior SI revocation under s. 34ZP(4) for CPD non-compliance strips the 3-year exam exemption. -/
theorem cap485_s34u5_cpd_revocation_strips_exam_exemption
    (inp : MpfaIntermediaryInput)
    (hInd : inp.isIndividual = true)
    (hNoExam : inp.examPassedWithin1y = false)
    (hCpdRev : inp.priorRevocationUnderS34zpCpd = true) :
    (evalMpfaIntermediary inp).registration.siExamExemptS34u5 = false ∧
    (evalMpfaIntermediary inp).registration.siExamGateOk = false := by
  simp [evalMpfaIntermediary, evalRegistrationSection, hInd, hNoExam, hCpdRev]

/-- 7. Under s. 34T(4), a PI applicant with zero approved ROs or zero Type A qualifications cannot be registered. -/
theorem cap485_s34t_pi_requires_type_a_and_ro
    (inp : MpfaIntermediaryInput)
    (hAct : partIvaCutoff.toKey ≤ inp.evaluationDate.toKey)
    (hRole : inp.applicantRole = .principalIntermediary)
    (hFail : (inp.typeAHkma = false ∧ inp.typeAIa = false ∧ inp.typeASfc = false) ∨ inp.approvedRoCount = 0) :
    (evalMpfaIntermediary inp).registration.registrationEligible = false := by
  have hPart : decide (partIvaCutoff.toKey ≤ inp.evaluationDate.toKey) = true := by
    simp [hAct]
  have hNe : evalRegReasons true inp ≠ [] := by
    unfold evalRegReasons
    simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte, hRole]
    rcases hFail with ⟨h1, h2, h3⟩ | hRo
    · simp only [h1, h2, h3, Bool.or_self, Bool.not_false]
      apply appendIf_ne_nil_of_ne_nil
      apply appendIf_ne_nil_of_ne_nil
      apply appendIf_ne_nil_of_ne_nil
      apply appendIf_ne_nil_of_ne_nil
      apply appendIf_ne_nil_of_ne_nil
      exact appendIf_true_ne_nil _ _
    · have hLt : decide (inp.approvedRoCount < minRosPerPi) = true := by
        simp [hRo, minRosPerPi]
      simp only [hLt]
      exact appendIf_true_ne_nil _ _
  have hEmptyFalse : (evalRegReasons true inp).isEmpty = false := by
    cases hList : evalRegReasons true inp with
    | nil => exact absurd hList hNe
    | cons _ _ => rfl
  simp [evalMpfaIntermediary, evalRegimeOutcome, evalRegistrationSection, hPart, hRole, hEmptyFalse]

/-- 8. Under s. 34ZW(6), the pecuniary penalty ceiling is always ≥ HK$10,000,000 and ≥ 3x profit/loss avoided. -/
theorem cap485_s34zw6_ceiling_ge_10m_and_3x (profitLossCents : Nat) :
    s34zwFixedCeilingCents ≤ calcS34zwCeilingCents profitLossCents ∧
    s34zwProfitLossMultiplier * profitLossCents ≤ calcS34zwCeilingCents profitLossCents := by
  unfold calcS34zwCeilingCents
  by_cases h : s34zwProfitLossMultiplier * profitLossCents > s34zwFixedCeilingCents
  · simp [h]; omega
  · simp [h]; omega

/-- 9. Under s. 34ZW(6), the statutory pecuniary penalty ceiling is monotone non-decreasing in profit/loss avoided. -/
theorem cap485_s34zw6_ceiling_monotone (a b : Nat) (h : a ≤ b) :
    calcS34zwCeilingCents a ≤ calcS34zwCeilingCents b := by
  unfold calcS34zwCeilingCents s34zwProfitLossMultiplier
  by_cases ha : 3 * a > s34zwFixedCeilingCents <;>
    by_cases hb : 3 * b > s34zwFixedCeilingCents <;>
    simp [ha, hb] <;> omega

/-- 10. Exact integer-cent crossover for s. 34ZW(6): ≤ 333,333,333 cents binds HK$10M; ≥ 333,333,334 cents binds 3x. -/
theorem cap485_s34zw6_exact_crossover_333333333_vs_333333334 (p : Nat) :
    (p ≤ 333333333 →
      calcS34zwCeilingCents p = s34zwFixedCeilingCents ∧
      calcS34zwBindingLimb p = "fixed_10m_hkd") ∧
    (333333334 ≤ p →
      calcS34zwCeilingCents p = s34zwProfitLossMultiplier * p ∧
      calcS34zwBindingLimb p = "three_times_profit_or_loss_avoided") := by
  unfold calcS34zwCeilingCents calcS34zwBindingLimb s34zwFixedCeilingCents s34zwProfitLossMultiplier
  constructor
  · intro hp
    have h1 : ¬ (3 * p > 1000000000) := by omega
    simp [h1]
  · intro hp
    have h2 : 3 * p > 1000000000 := by omega
    simp [h2]

/-- 11. Under s. 34ZW(2), a Cap. 485 criminal conviction empowers only s. 34ZW(3)/(4) sanctions, never a s. 34ZW(6) pecuniary penalty. -/
theorem cap485_s34zw2_conviction_blocks_pecuniary_penalty
    (inp : MpfaIntermediaryInput)
    (hAct : partIvaCutoff.toKey ≤ inp.evaluationDate.toKey)
    (hBasis : inp.disciplinaryBasis = .criminalConvictionUnderCap485)
    (hPos : 0 < inp.proposedPecuniaryPenaltyCents) :
    let r := evalMpfaIntermediary inp
    r.disciplinary.pecuniaryPenaltyEmpowered = false ∧
    r.disciplinary.proposedWithinCeiling = false ∧
    r.disciplinary.proposedExcessCents = inp.proposedPecuniaryPenaltyCents := by
  have hPart : decide (partIvaCutoff.toKey ≤ inp.evaluationDate.toKey) = true := by
    simp [hAct]
  have hNe : (inp.proposedPecuniaryPenaltyCents == 0) = false := by
    simp only [beq_eq_false_iff_ne]; omega
  simp [evalMpfaIntermediary, evalRegimeOutcome, evalDisciplinarySection, hPart, hBasis, hNe]

/-- 11b. Under s. 34ZZ(1)-(2), written preliminary notice and opportunity to make representations are mandatory even on s. 34ZW(2) conviction-based disciplinary orders. -/
theorem cap485_s34zz_required_on_s34zw2_conviction_order
    (inp : MpfaIntermediaryInput)
    (hAct : partIvaCutoff.toKey ≤ inp.evaluationDate.toKey)
    (hBasis : inp.disciplinaryBasis = .criminalConvictionUnderCap485)
    (hNoNotice : inp.s34zzNoticeAndRepresentationGiven = false) :
    (evalMpfaIntermediary inp).disciplinary.proceduralPrerequisitesMet = false ∧
    (evalMpfaIntermediary inp).overallCompliant = false := by
  have hPart : decide (partIvaCutoff.toKey ≤ inp.evaluationDate.toKey) = true := by
    simp [hAct]
  have hDiscNe : (evalDisciplinarySection true inp).reasons ≠ [] := by
    unfold evalDisciplinarySection
    simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte, hBasis, hNoNotice, Bool.not_false]
    apply appendIf_ne_nil_of_ne_nil
    exact appendIf_true_ne_nil _ _
  refine ⟨?_, ?_⟩
  · unfold evalMpfaIntermediary evalRegimeOutcome evalDisciplinarySection
    simp only [hPart, Bool.not_true, Bool.false_eq_true, ↓reduceIte, hBasis, hNoNotice]
  · unfold evalMpfaIntermediary evalRegimeOutcome
    simp only [hPart]
    rw [List.isEmpty_eq_false_iff]
    intro hAll
    have h4 := (List.append_eq_nil_iff.mp hAll).1
    have h3 := (List.append_eq_nil_iff.mp h4).2
    exact hDiscNe h3

/-- 11c. Under s. 34M(1)(b)/(2)(b), an active non-suspended attached SI failing RO-only management authority (s. 34W(4)(b)) fails RO approval without triggering s. 34L/s. 34N criminal liability. -/
theorem cap485_s34w_ro_authority_failure_not_s34l_crime
    (inp : MpfaIntermediaryInput)
    (hAct : partIvaCutoff.toKey ≤ inp.evaluationDate.toKey)
    (hRole : inp.applicantRole = .responsibleOfficer)
    (hSiOk : roUnderlyingAttachedSiOk inp = true)
    (hNotSusp : inp.registrationOrAttachmentSuspended = false)
    (hNoAuth : inp.roHasSufficientAuthorityAndResources = false) :
    (evalMpfaIntermediary inp).registration.registrationEligible = false ∧
    (evalMpfaIntermediary inp).prohibition.breach = false := by
  have hPart : decide (partIvaCutoff.toKey ≤ inp.evaluationDate.toKey) = true := by
    simp [hAct]
  have hRegNe : evalRegReasons true inp ≠ [] := by
    unfold evalRegReasons
    simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte, hRole, hNoAuth, Bool.not_false]
    apply appendIf_ne_nil_of_ne_nil
    apply appendIf_ne_nil_of_ne_nil
    exact appendIf_true_ne_nil _ _
  have hEmptyFalse : (evalRegReasons true inp).isEmpty = false := by
    cases hList : evalRegReasons true inp with
    | nil => exact absurd hList hRegNe
    | cons _ _ => rfl
  refine ⟨?_, ?_⟩
  · unfold evalMpfaIntermediary evalRegimeOutcome evalRegistrationSection
    simp only [hPart, Bool.not_true, Bool.false_eq_true, ↓reduceIte, hRole, hEmptyFalse]
  · unfold evalMpfaIntermediary evalRegimeOutcome calcS34nExposure mkS34nExposure
    cases inp.activityConduct <;>
      simp [hPart, hRole, hSiOk, hNotSusp]

/-- 12. Under s. 34N, general business contravention (s. 34N(2)) strictly exceeds employee/agent contravention (s. 34N(3)) for all continuing days. -/
theorem cap485_s34n_general_strictly_exceeds_employee_penalties (days : Nat) :
    s34nEmpIndFineCents + days * s34nEmpIndDailyCents < s34nGenIndFineCents + days * s34nGenIndDailyCents ∧
    s34nEmpSumFineCents + days * s34nEmpSumDailyCents < s34nGenSumFineCents + days * s34nGenSumDailyCents ∧
    s34nGenSumFineCents + days * s34nGenSumDailyCents < s34nGenIndFineCents + days * s34nGenIndDailyCents ∧
    s34nEmpSumFineCents + days * s34nEmpSumDailyCents < s34nEmpIndFineCents + days * s34nEmpIndDailyCents := by
  unfold s34nGenIndFineCents s34nGenIndDailyCents s34nGenSumFineCents s34nGenSumDailyCents
  unfold s34nEmpIndFineCents s34nEmpIndDailyCents s34nEmpSumFineCents s34nEmpSumDailyCents
  omega

/-- 13. Under s. 34M(4)-(6), professional/media/intra-group exemptions cover regulated advice only, never regulated inducement. -/
theorem cap485_s34m4_6_advice_only_does_not_exempt_inducement
    (ex : StatutoryExemption)
    (hEx : ex = .solicitorCounselCpaTrustCompanyWhollyIncidental ∨
           ex = .publicMediaOrBroadcast ∨
           ex = .intraGroupWhollyOwnedCompany)
    (empRep : Bool) (days : Nat) :
    (calcS34nExposure true .unregisteredPerson false false false false .regulatedAdviceOnly ex empRep days).breach = false ∧
    (calcS34nExposure true .unregisteredPerson false false false false .regulatedActivityInducement ex empRep days).breach = true := by
  rcases hEx with rfl | rfl | rfl <;> cases empRep <;> simp [calcS34nExposure, mkS34nExposure]

/-- 14. MPFA Guidelines VI.4 v2 (eff. 2024-01-01) required total and core hours ≥ v1 (2013-2023) for every quarter, Q4 is exempt, and core ≤ total. -/
theorem cap485_vi4_v2_2024_ge_v1_and_q4_exempt
    (d1 d2 : YMD)
    (h1Lo : cpdV1Cutoff.toKey ≤ d1.toKey)
    (h1Hi : d1.toKey < cpdV2Cutoff.toKey)
    (h2Lo : cpdV2Cutoff.toKey ≤ d2.toKey)
    (q : CpdQuarter) :
    (requiredVi4CpdTenths d1 q).2.1 ≤ (requiredVi4CpdTenths d2 q).2.1 ∧
    (requiredVi4CpdTenths d1 q).2.2 ≤ (requiredVi4CpdTenths d2 q).2.2 ∧
    (requiredVi4CpdTenths d1 q).2.2 ≤ (requiredVi4CpdTenths d1 q).2.1 ∧
    (requiredVi4CpdTenths d2 q).2.2 ≤ (requiredVi4CpdTenths d2 q).2.1 ∧
    (requiredVi4CpdTenths d1 .newQ4OctDec).2 = (0, 0) ∧
    (requiredVi4CpdTenths d2 .newQ4OctDec).2 = (0, 0) := by
  have hV1Lt : ¬ (d1.toKey < cpdV1Cutoff.toKey) := Nat.not_lt.mpr h1Lo
  have hOrd : cpdV1Cutoff.toKey < cpdV2Cutoff.toKey := by
    simp [cpdV1Cutoff, cpdV2Cutoff, YMD.toKey]
  have hV2NotLt1 : ¬ (d2.toKey < cpdV1Cutoff.toKey) :=
    Nat.not_lt.mpr (Nat.le_trans (Nat.le_of_lt hOrd) h2Lo)
  have hV2NotLt2 : ¬ (d2.toKey < cpdV2Cutoff.toKey) := Nat.not_lt.mpr h2Lo
  unfold requiredVi4CpdTenths
  simp only [hV1Lt, h1Hi, hV2NotLt1, hV2NotLt2, ↓reduceIte]
  cases q <;> decide

/-- 15. Guidelines VI.4 CPD shortfall conservation: compliant iff both shortfalls are zero, and disregarding prior-year s. 34ZP(2) remedial hours never decreases shortfall. -/
theorem cap485_vi4_cpd_shortfall_conservation
    (reqTotal reqCore core nonCore remCore remNonCore : Nat)
    (hRemC : remCore ≤ core)
    (hRemN : remNonCore ≤ nonCore) :
    let qCore := core - remCore
    let qTotal := (core - remCore) + (nonCore - remNonCore)
    ((reqTotal - qTotal == 0 && reqCore - qCore == 0) = true ↔ reqTotal ≤ qTotal ∧ reqCore ≤ qCore) ∧
    reqCore - core ≤ reqCore - qCore ∧
    reqTotal - (core + nonCore) ≤ reqTotal - qTotal := by
  constructor
  · simp only [Bool.and_eq_true, beq_iff_eq]
    omega
  · omega

/-- 16. Cap. 485C fees are zero before 2018-01-01, s. 34ZN(2) late surcharge is exact 10% on/after 2018-01-01, and overallCompliant ↔ nonComplianceReasons = []. -/
theorem cap485_cap485c_fees_zero_before_2018_and_overall_compliant_iff
    (inp : MpfaIntermediaryInput) (role : ApplicantRole) (late : Bool) :
    let fPre := calcFeeSchedule false role late
    let fPost := calcFeeSchedule true role true
    fPre.applicationFeeCents = 0 ∧
    fPre.attachmentFeeCents = 0 ∧
    fPre.annualFeeCents = 0 ∧
    fPre.annualFeeLateSurchargeCents = 0 ∧
    fPost.annualFeeLateSurchargeCents * 10 = fPost.annualFeeCents ∧
    ((evalMpfaIntermediary inp).overallCompliant = true ↔ (evalMpfaIntermediary inp).nonComplianceReasons = []) := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
  · cases role <;> cases late <;> decide
  · cases role <;> cases late <;> decide
  · cases role <;> cases late <;> decide
  · cases role <;> cases late <;> decide
  · cases role <;> decide
  · unfold evalMpfaIntermediary
    exact List.isEmpty_iff

/-! ## Strict CLI Parsers & JSON Renderer -/

private def isAsciiDigit (c : Char) : Bool :=
  '0' ≤ c && c ≤ '9'

private def parseStrictNat? (s : String) : Option Nat :=
  if s.isEmpty then Option.none
  else if s.toList.all isAsciiDigit then s.toNat?
  else Option.none

private def parseStrictBool? : String → Option Bool
  | "true" => some true
  | "false" => some false
  | _ => Option.none

private def parseStrictISO? (s : String) : Option YMD :=
  if s.length != 10 then Option.none
  else if s.trimAscii.toString != s then Option.none
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         yStr.toList.all isAsciiDigit && mStr.toList.all isAsciiDigit && dStr.toList.all isAsciiDigit then
        parseISO s
      else Option.none
    | _ => Option.none

private def parseOptStrictISO? (s : String) : Option (Option YMD) :=
  if s == "none" then some Option.none
  else match parseStrictISO? s with
    | some d => some (some d)
    | Option.none => Option.none

private def jOptStr : Option String → String
  | some s => jStr s
  | Option.none => "null"

def evalMpfaIntermediaryCli (args : List String) : Except String String := do
  let a := args.toArray
  if h : a.size = 40 then
    let evalDate ← match parseStrictISO? a[0] with
      | some d => .ok d
      | Option.none => .error s!"Invalid evaluation_date: {a[0]}"
    let role ← match ApplicantRole.ofSlug? a[1] with
      | some v => .ok v
      | Option.none => .error s!"Invalid applicant_role: {a[1]}"
    let typeAHkma ← match parseStrictBool? a[2] with
      | some b => .ok b | Option.none => .error s!"Invalid type_a_hkma: {a[2]}"
    let typeAIa ← match parseStrictBool? a[3] with
      | some b => .ok b | Option.none => .error s!"Invalid type_a_ia: {a[3]}"
    let typeASfc ← match parseStrictBool? a[4] with
      | some b => .ok b | Option.none => .error s!"Invalid type_a_sfc: {a[4]}"
    let majReg ← match IndustryRegulator.ofSlug? a[5] with
      | some v => .ok v | Option.none => .error s!"Invalid majority_business_regulator: {a[5]}"
    let typeBHkma ← match parseStrictBool? a[6] with
      | some b => .ok b | Option.none => .error s!"Invalid type_b_hkma: {a[6]}"
    let typeBIa ← match parseStrictBool? a[7] with
      | some b => .ok b | Option.none => .error s!"Invalid type_b_ia: {a[7]}"
    let typeBSfc ← match parseStrictBool? a[8] with
      | some b => .ok b | Option.none => .error s!"Invalid type_b_sfc: {a[8]}"
    let isInd ← match parseStrictBool? a[9] with
      | some b => .ok b | Option.none => .error s!"Invalid is_individual: {a[9]}"
    let isInsAgency ← match parseStrictBool? a[10] with
      | some b => .ok b | Option.none => .error s!"Invalid is_licensed_insurance_agency: {a[10]}"
    let roCount ← match parseStrictNat? a[11] with
      | some n => if n ≤ maxRoCount then .ok n else .error s!"approved_ro_count out of range: {n}"
      | Option.none => .error s!"Invalid approved_ro_count: {a[11]}"
    let attached ← match parseStrictBool? a[12] with
      | some b => .ok b | Option.none => .error s!"Invalid attached_to_active_pi: {a[12]}"
    let piFr ← match IndustryRegulator.ofSlug? a[13] with
      | some v => .ok v | Option.none => .error s!"Invalid pi_frontline_regulator: {a[13]}"
    let qualRev ← match parseStrictBool? a[14] with
      | some b => .ok b | Option.none => .error s!"Invalid industry_qual_revoked_within_1y: {a[14]}"
    let qualSusp ← match parseStrictBool? a[15] with
      | some b => .ok b | Option.none => .error s!"Invalid industry_qual_suspended: {a[15]}"
    let mpfRev ← match parseStrictBool? a[16] with
      | some b => .ok b | Option.none => .error s!"Invalid mpf_reg_or_ro_revoked_within_1y: {a[16]}"
    let mpfDisq ← match parseStrictBool? a[17] with
      | some b => .ok b | Option.none => .error s!"Invalid mpf_disqualified: {a[17]}"
    let examOk ← match parseStrictBool? a[18] with
      | some b => .ok b | Option.none => .error s!"Invalid exam_passed_within_1y: {a[18]}"
    let prior3y ← match parseStrictBool? a[19] with
      | some b => .ok b | Option.none => .error s!"Invalid prior_si_revoked_within_3y: {a[19]}"
    let priorCpd ← match parseStrictBool? a[20] with
      | some b => .ok b | Option.none => .error s!"Invalid prior_revocation_under_s34zp_cpd: {a[20]}"
    let roAuth ← match parseStrictBool? a[21] with
      | some b => .ok b | Option.none => .error s!"Invalid ro_has_sufficient_authority_and_resources: {a[21]}"
    let regSusp ← match parseStrictBool? a[22] with
      | some b => .ok b | Option.none => .error s!"Invalid registration_or_attachment_suspended: {a[22]}"
    let conduct ← match ActivityConduct.ofSlug? a[23] with
      | some v => .ok v | Option.none => .error s!"Invalid activity_conduct: {a[23]}"
    let exemption ← match StatutoryExemption.ofSlug? a[24] with
      | some v => .ok v | Option.none => .error s!"Invalid statutory_exemption: {a[24]}"
    let empRep ← match parseStrictBool? a[25] with
      | some b => .ok b | Option.none => .error s!"Invalid acting_as_employee_agent_or_rep: {a[25]}"
    let contDays ← match parseStrictNat? a[26] with
      | some n => if n ≤ maxContinuingDays then .ok n else .error s!"continuing_offence_days out of range: {n}"
      | Option.none => .error s!"Invalid continuing_offence_days: {a[26]}"
    let evalCpd ← match parseStrictBool? a[27] with
      | some b => .ok b | Option.none => .error s!"Invalid evaluate_cpd: {a[27]}"
    let cpdQtr ← match CpdQuarter.ofSlug? a[28] with
      | some v => .ok v | Option.none => .error s!"Invalid cpd_registration_quarter: {a[28]}"
    let cpdCore ← match parseStrictNat? a[29] with
      | some n => if n ≤ maxCpdHoursTenths then .ok n else .error s!"cpd_core_hours_tenths out of range: {n}"
      | Option.none => .error s!"Invalid cpd_core_hours_tenths: {a[29]}"
    let cpdNonCore ← match parseStrictNat? a[30] with
      | some n => if n ≤ maxCpdHoursTenths then .ok n else .error s!"cpd_non_core_hours_tenths out of range: {n}"
      | Option.none => .error s!"Invalid cpd_non_core_hours_tenths: {a[30]}"
    let cpdRemCore ← match parseStrictNat? a[31] with
      | some n => if n ≤ maxCpdHoursTenths then .ok n else .error s!"cpd_prior_year_remedial_core_tenths out of range: {n}"
      | Option.none => .error s!"Invalid cpd_prior_year_remedial_core_tenths: {a[31]}"
    let cpdRemNonCore ← match parseStrictNat? a[32] with
      | some n => if n ≤ maxCpdHoursTenths then .ok n else .error s!"cpd_prior_year_remedial_non_core_tenths out of range: {n}"
      | Option.none => .error s!"Invalid cpd_prior_year_remedial_non_core_tenths: {a[32]}"
    let discBasis ← match DisciplinaryBasis.ofSlug? a[33] with
      | some v => .ok v | Option.none => .error s!"Invalid disciplinary_basis: {a[33]}"
    let profitLoss ← match parseStrictNat? a[34] with
      | some n => if n ≤ maxAmountCents then .ok n else .error s!"profit_gained_or_loss_avoided_cents out of range: {n}"
      | Option.none => .error s!"Invalid profit_gained_or_loss_avoided_cents: {a[34]}"
    let proposedPen ← match parseStrictNat? a[35] with
      | some n => if n ≤ maxAmountCents then .ok n else .error s!"proposed_pecuniary_penalty_cents out of range: {n}"
      | Option.none => .error s!"Invalid proposed_pecuniary_penalty_cents: {a[35]}"
    let frInv ← match parseStrictBool? a[36] with
      | some b => .ok b | Option.none => .error s!"Invalid frontline_regulator_investigated_s34zu: {a[36]}"
    let s34zzOk ← match parseStrictBool? a[37] with
      | some b => .ok b | Option.none => .error s!"Invalid s34zz_notice_and_representation_given: {a[37]}"
    let noticeDate? ← match parseOptStrictISO? a[38] with
      | some d => .ok d | Option.none => .error s!"Invalid decision_notice_date: {a[38]}"
    let feeLate ← match parseStrictBool? a[39] with
      | some b => .ok b | Option.none => .error s!"Invalid annual_fee_late: {a[39]}"

    -- Cross-field domain invariants matching Python
    if isInd && role == .principalIntermediary then
      throw "A principal_intermediary must be a body corporate (is_individual=false); natural persons cannot be Type A regulatees under Cap. 485 s. 34E."
    if isInd && (typeAHkma || typeAIa || typeASfc) then
      throw "Natural persons (is_individual=true) cannot hold Type A regulatee qualifications under Cap. 485 s. 34E."
    match noticeDate? with
    | some nd =>
      if nd.toKey < partIvaCutoff.toKey then
        throw "decision_notice_date must be on or after Part IVA commencement (2012-11-01)."
      if nd.toKey > evalDate.toKey then
        throw "decision_notice_date cannot be after evaluation_date."
    | Option.none => pure ()
    if majReg != .none then
      if role != .principalIntermediary then
        throw "majority_business_regulator is valid only when applicant_role is principal_intermediary."
      if (majReg == .hkma && !typeAHkma) || (majReg == .ia && !typeAIa) || (majReg == .sfc && !typeASfc) then
        throw "majority_business_regulator must correspond to a held type_a_* qualification."
    if role == .principalIntermediary && piFr != .none then
      throw "pi_frontline_regulator applies only to subsidiary_intermediary or responsible_officer."
    if priorCpd && !prior3y then
      throw "prior_revocation_under_s34zp_cpd requires prior_si_revoked_within_3y to be true."
    if cpdRemCore > cpdCore then
      throw "cpd_prior_year_remedial_core_tenths cannot exceed cpd_core_hours_tenths."
    if cpdRemNonCore > cpdNonCore then
      throw "cpd_prior_year_remedial_non_core_tenths cannot exceed cpd_non_core_hours_tenths."

    let inp : MpfaIntermediaryInput := {
      evaluationDate := evalDate
      applicantRole := role
      typeAHkma := typeAHkma
      typeAIa := typeAIa
      typeASfc := typeASfc
      majorityBusinessRegulator := majReg
      typeBHkma := typeBHkma
      typeBIa := typeBIa
      typeBSfc := typeBSfc
      isIndividual := isInd
      isLicensedInsuranceAgency := isInsAgency
      approvedRoCount := roCount
      attachedToActivePi := attached
      piFrontlineRegulator := piFr
      industryQualRevokedWithin1y := qualRev
      industryQualSuspended := qualSusp
      mpfRegOrRoRevokedWithin1y := mpfRev
      mpfDisqualified := mpfDisq
      examPassedWithin1y := examOk
      priorSiRevokedWithin3y := prior3y
      priorRevocationUnderS34zpCpd := priorCpd
      roHasSufficientAuthorityAndResources := roAuth
      registrationOrAttachmentSuspended := regSusp
      activityConduct := conduct
      statutoryExemption := exemption
      actingAsEmployeeAgentOrRep := empRep
      continuingOffenceDays := contDays
      evaluateCpd := evalCpd
      cpdRegistrationQuarter := cpdQtr
      cpdCoreHoursTenths := cpdCore
      cpdNonCoreHoursTenths := cpdNonCore
      cpdPriorYearRemedialCoreTenths := cpdRemCore
      cpdPriorYearRemedialNonCoreTenths := cpdRemNonCore
      disciplinaryBasis := discBasis
      profitGainedOrLossAvoidedCents := profitLoss
      proposedPecuniaryPenaltyCents := proposedPen
      frontlineRegulatorInvestigatedS34zu := frInv
      s34zzNoticeAndRepresentationGiven := s34zzOk
      decisionNoticeDate? := noticeDate?
      annualFeeLate := feeLate
    }
    let r := evalMpfaIntermediary inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("evaluation_date", jStr (formatYmdIso evalDate)),
      ("part_iva_active", jBool r.regime.partIvaActive),
      ("regime_phase", jStr r.regime.regimePhase),
      ("ia_regulatory_phase", jStr r.regime.iaRegulatoryPhase),
      ("fees_regime_active", jBool r.regime.feesRegimeActive),
      ("applicant_role", jStr role.toSlug),
      ("is_individual", jBool isInd),
      ("is_licensed_insurance_agency", jBool isInsAgency),
      ("assigned_frontline_regulator", jStr r.registration.assignedFrontlineRegulator.toSlug),
      ("frontline_regulator_basis", jStr r.registration.frontlineRegulatorBasis),
      ("registration_eligible", jBool r.registration.registrationEligible),
      ("si_exam_exempt_s34u5", jBool r.registration.siExamExemptS34u5),
      ("si_exam_gate_ok", jBool r.registration.siExamGateOk),
      ("min_responsible_officers_per_pi", jNat minRosPerPi),
      ("disciplinary_revocation_lookback_years", jNat disciplinaryLookbackYears),
      ("si_exam_validity_years", jNat siExamValidityYears),
      ("si_prior_registration_exam_exemption_years", jNat siPriorRegExemptionYears),
      ("pi_without_ro_revocation_grace_days", jNat piWithoutRoGraceDays),
      ("si_unattached_revocation_grace_days", jNat siUnattachedGraceDays),
      ("activity_conduct", jStr conduct.toSlug),
      ("statutory_exemption", jStr exemption.toSlug),
      ("s34l_breach", jBool r.prohibition.breach),
      ("s34m_exemption_applied", jStr r.prohibition.exemptionApplied),
      ("s34n_offence_provision", jStr r.prohibition.offenceProvision),
      ("continuing_offence_days", jNat contDays),
      ("s34n_indictment_max_fine_cents", jNat r.prohibition.indictmentMaxFineCents),
      ("s34n_indictment_max_imprisonment_months", jNat r.prohibition.indictmentMaxImprisonmentMonths),
      ("s34n_indictment_daily_fine_cents", jNat r.prohibition.indictmentDailyFineCents),
      ("s34n_indictment_total_monetary_cents", jNat r.prohibition.indictmentTotalMonetaryCents),
      ("s34n_summary_max_fine_cents", jNat r.prohibition.summaryMaxFineCents),
      ("s34n_summary_max_imprisonment_months", jNat r.prohibition.summaryMaxImprisonmentMonths),
      ("s34n_summary_daily_fine_cents", jNat r.prohibition.summaryDailyFineCents),
      ("s34n_summary_total_monetary_cents", jNat r.prohibition.summaryTotalMonetaryCents),
      ("cpd_applicable", jBool r.cpd.applicable),
      ("cpd_regime", jStr r.cpd.regime),
      ("cpd_registration_quarter", jStr cpdQtr.toSlug),
      ("cpd_required_total_tenths", jNat r.cpd.requiredTotalTenths),
      ("cpd_required_core_tenths", jNat r.cpd.requiredCoreTenths),
      ("cpd_qualifying_core_tenths", jNat r.cpd.qualifyingCoreTenths),
      ("cpd_qualifying_non_core_tenths", jNat r.cpd.qualifyingNonCoreTenths),
      ("cpd_qualifying_total_tenths", jNat r.cpd.qualifyingTotalTenths),
      ("cpd_total_shortfall_tenths", jNat r.cpd.totalShortfallTenths),
      ("cpd_core_shortfall_tenths", jNat r.cpd.coreShortfallTenths),
      ("cpd_compliant", jBool r.cpd.compliant),
      ("cpd_completion_deadline", jOptStr r.cpd.completionDeadline?),
      ("cpd_annual_return_deadline", jOptStr r.cpd.annualReturnDeadline?),
      ("cpd_record_retention_years", jNat vi4RecordRetentionYears),
      ("s34zp_remedial_notice_min_days", jNat s34zpNoticeMinDays),
      ("s34zp_post_suspension_revocation_days", jNat s34zpPostSuspRevocationDays),
      ("annual_return_due_months", jNat annualReturnDueMonths),
      ("annual_fee_due_months", jNat annualFeeDueMonths),
      ("annual_suspension_overdue_months", jNat suspensionOverdueMonths),
      ("annual_suspension_prior_notice_working_days", jNat suspensionPriorNoticeWd),
      ("annual_post_suspension_revocation_days", jNat annualPostSuspRevocationDays),
      ("disciplinary_basis", jStr discBasis.toSlug),
      ("profit_gained_or_loss_avoided_cents", jNat profitLoss),
      ("three_times_profit_loss_cents", jNat r.disciplinary.threeTimesProfitLossCents),
      ("s34zw_penalty_ceiling_cents", jNat r.disciplinary.penaltyCeilingCents),
      ("s34zw_binding_limb", jStr r.disciplinary.bindingLimb),
      ("s34zw_pecuniary_penalty_empowered", jBool r.disciplinary.pecuniaryPenaltyEmpowered),
      ("s34zw_procedural_prerequisites_met", jBool r.disciplinary.proceduralPrerequisitesMet),
      ("proposed_pecuniary_penalty_cents", jNat proposedPen),
      ("proposed_penalty_within_ceiling", jBool r.disciplinary.proposedWithinCeiling),
      ("proposed_penalty_excess_cents", jNat r.disciplinary.proposedExcessCents),
      ("application_fee_cents", jNat r.fees.applicationFeeCents),
      ("attachment_fee_cents", jNat r.fees.attachmentFeeCents),
      ("annual_fee_cents", jNat r.fees.annualFeeCents),
      ("annual_fee_late_surcharge_cents", jNat r.fees.annualFeeLateSurchargeCents),
      ("total_annual_fee_payable_cents", jNat r.fees.totalAnnualFeePayableCents),
      ("decision_notice_date", jOptStr (noticeDate?.map formatYmdIso)),
      ("enacted_appeal_window_months", jNat enactedAppealMonths),
      ("appeal_deadline_date", jOptStr (r.appealDeadlineDate?.map formatYmdIso)),
      ("unenacted_2026_bill_appeal_days", jNat unenacted2026BillAppealDays),
      ("overall_compliant", jBool r.overallCompliant),
      ("non_compliance_reasons", jArr (r.nonComplianceReasons.map jStr)),
      ("lean_theorems", jArr (leanTheorems.map jStr))
    ]
  else
    .error "Usage: hk-rules cap485-mpfa-intermediary <40 positional args>"

private def runMpfaIntermediaryCli (args : List String) : IO UInt32 := do
  match evalMpfaIntermediaryCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap485-mpfa-intermediary", runMpfaIntermediaryCli)
]

end HKRules.Rules.Cap485.MpfaIntermediaryRegistration
