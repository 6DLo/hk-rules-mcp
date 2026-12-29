/-
  HKRules.Rules.Cap480.EocDiscriminationClaims
  Clean-room formalization of Hong Kong EOC anti-discrimination ordinances:
  - Sex Discrimination Ordinance (Cap. 480, comm. 1996-12-20)
  - Disability Discrimination Ordinance (Cap. 487, comm. 1996-12-20)
  - Family Status Discrimination Ordinance (Cap. 527, comm. 1997-11-21)
  - Race Discrimination Ordinance (Cap. 602, comm. 2009-07-10)
  Including Ord. 8 of 2020 amendments (2020-06-19 workplace-participant harassment),
  SDO breastfeeding discrimination protection (2021-06-19), expired RDO 5-employee grace period
  (Cap. 602 s. 10(3)/(8): 3rd anniversary of 2008-07-17 assent, ended 2011-07-17), 12-month EOC complaint window, 24-month District Court
  limitation with EOC conciliation disregard tolling, statutory exemptions, and
  reasonable-steps vicarious liability defence gating.

  Core policy/gating/tolling theorems are stated about `evalEocClaim`, the function
  the `hk-rules cap480-eoc` CLI calls; `eoc_deadlines_monotone_in_act_end_date` and
  `eoc_civil_days_roundtrip_key_dates` are helper lemmas on calendar arithmetic.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap480.EocDiscriminationClaims

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

def eocComplaintWindowMonths : Nat := 12
def districtCourtLimitationMonths : Nat := 24
def rdoSmallEmployerThreshold : Nat := 5
def rdoSmallEmployerGraceYears : Nat := 3
def maxEmployees : Nat := 10000000

def cap480Commencement : YMD := { year := 1996, month := 12, day := 20 }
def cap487Commencement : YMD := { year := 1996, month := 12, day := 20 }
def cap527Commencement : YMD := { year := 1997, month := 11, day := 21 }
def cap602Commencement : YMD := { year := 2009, month := 7, day := 10 }
def cap602Enactment : YMD := { year := 2008, month := 7, day := 17 }
def amendment2020Effective : YMD := { year := 2020, month := 6, day := 19 }
def sdoBreastfeedingEffective : YMD := { year := 2021, month := 6, day := 19 }

/-! ## Types -/

inductive Ordinance where
  | sdoCap480
  | ddoCap487
  | fsdoCap527
  | rdoCap602
  deriving Repr, DecidableEq

def Ordinance.toSlug : Ordinance → String
  | .sdoCap480 => "sdo_cap480"
  | .ddoCap487 => "ddo_cap487"
  | .fsdoCap527 => "fsdo_cap527"
  | .rdoCap602 => "rdo_cap602"

def Ordinance.chapter : Ordinance → String
  | .sdoCap480 => "Cap. 480"
  | .ddoCap487 => "Cap. 487"
  | .fsdoCap527 => "Cap. 527"
  | .rdoCap602 => "Cap. 602"

def Ordinance.commencementDate : Ordinance → YMD
  | .sdoCap480 => cap480Commencement
  | .ddoCap487 => cap487Commencement
  | .fsdoCap527 => cap527Commencement
  | .rdoCap602 => cap602Commencement

def Ordinance.vicariousSection : Ordinance → String
  | .sdoCap480 => "s. 46"
  | .ddoCap487 => "s. 48"
  | .fsdoCap527 => "s. 34"
  | .rdoCap602 => "s. 47"

def Ordinance.eocComplaintSection : Ordinance → String
  | .sdoCap480 => "s. 84(4)(c)"
  | .ddoCap487 => "s. 80(4)(c)"
  | .fsdoCap527 => "s. 62(4)(c)"
  | .rdoCap602 => "s. 78(4)(c)"

def Ordinance.courtLimitationSection : Ordinance → String
  | .sdoCap480 => "s. 86(1)"
  | .ddoCap487 => "s. 82(1)"
  | .fsdoCap527 => "s. 64(1)"
  | .rdoCap602 => "s. 80(1)"

def Ordinance.eocDisregardSection : Ordinance → String
  | .sdoCap480 => "s. 86(2A)"
  | .ddoCap487 => "s. 82(2A)"
  | .fsdoCap527 => "s. 64(3)"
  | .rdoCap602 => "s. 80(3)"

def Ordinance.specialMeasuresSection : Ordinance → String
  | .sdoCap480 => "s. 48"
  | .ddoCap487 => "s. 50"
  | .fsdoCap527 => "s. 36"
  | .rdoCap602 => "s. 49"

inductive ClaimBasis where
  | directDiscrimination
  | indirectDiscrimination
  | harassment
  | victimisation
  | vilification
  | breastfeeding
  | workplaceParticipantHarassment
  deriving Repr, DecidableEq

def ClaimBasis.toSlug : ClaimBasis → String
  | .directDiscrimination => "direct_discrimination"
  | .indirectDiscrimination => "indirect_discrimination"
  | .harassment => "harassment"
  | .victimisation => "victimisation"
  | .vilification => "vilification"
  | .breastfeeding => "breastfeeding"
  | .workplaceParticipantHarassment => "workplace_participant_harassment"

inductive Exemption where
  | none
  | goq
  | inherentRequirementsOrHardship
  | specialMeasures
  | rdoSpecialSkillsOverseas
  | rdoExistingOverseasTerms
  | rdoSmallEmployerTransitional
  deriving Repr, DecidableEq

def Exemption.toSlug : Exemption → String
  | .none => "none"
  | .goq => "goq"
  | .inherentRequirementsOrHardship => "inherent_requirements_or_hardship"
  | .specialMeasures => "special_measures"
  | .rdoSpecialSkillsOverseas => "rdo_special_skills_overseas"
  | .rdoExistingOverseasTerms => "rdo_existing_overseas_terms"
  | .rdoSmallEmployerTransitional => "rdo_small_employer_transitional"

structure EocClaimInput where
  ordinance : Ordinance
  claimBasis : ClaimBasis
  assessmentDate : YMD
  actDate : YMD
  actEndDate : YMD
  employeeCount : Nat
  exemptionClaimed : Exemption
  eocComplaintFiled : Bool
  eocComplaintDate : Option YMD
  eocDisposed : Bool
  eocDisposalDate : Option YMD
  courtProceedingsFiled : Bool
  courtFilingDate : Option YMD
  actedInCourseOfEmployment : Bool
  hasWrittenPolicy : Bool
  hasStaffTraining : Bool
  hasGrievanceMechanism : Bool
  tookPromptRemedialAction : Bool
  deriving Repr, DecidableEq

structure EocClaimResult where
  ordinance : Ordinance
  claimBasis : ClaimBasis
  assessmentDate : YMD
  actDate : YMD
  effectiveActDate : YMD
  isContinuingAct : Bool
  employeeCount : Nat
  ordinanceInForce : Bool
  claimBasisCovered : Bool
  rdoSmallEmployerGraceYears : Nat
  rdoSmallEmployerGraceActive : Bool
  exemptionClaimed : Exemption
  exemptionIsCallerAsserted : Bool
  exemptionValid : Bool
  substantiveClaimActionable : Bool
  eocComplaintFiled : Bool
  eocComplaintPending : Bool
  eocDisposed : Bool
  eocTollEligible : Bool
  eocComplaintDeadlineDate : YMD
  eocWithin12mWindow : Bool
  eocDaysRemaining : Nat
  eocDaysOverdue : Nat
  eocDisregardedDays : Nat
  courtProceedingsFiled : Bool
  baseCourtDeadlineDate : YMD
  adjustedCourtDeadlineDate : YMD
  courtWithin24mUnadjustedLimit : Bool
  courtWithin24mAdjustedLimit : Bool
  eocTollSavedClaim : Bool
  courtDaysRemaining : Nat
  courtDaysOverdue : Nat
  timelyForDistrictCourt : Bool
  actedInCourseOfEmployment : Bool
  reasonableStepsMetCount : Nat
  reasonableStepsDefenceAvailable : Bool
  employerVicariouslyLiable : Bool
  deriving Repr, DecidableEq

/-! ## Pure Integer Calendar Arithmetic (0000-03-01 epoch, zero signed or floating-point) -/

/-- Exact proleptic Gregorian day count since 0000-03-01 (exact for `year ≥ 1900`). -/
def toCivilDays (d : YMD) : Nat :=
  let y0 := if d.month ≤ 2 then d.year - 1 else d.year
  let era := y0 / 400
  let yoe := y0 - era * 400
  let mp := if d.month ≤ 2 then d.month + 9 else d.month - 3
  let doy := (153 * mp + 2) / 5 + d.day - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

/-- Exact inverse of `toCivilDays`. -/
def fromCivilDays (z : Nat) : YMD :=
  let era := z / 146097
  let doe := z - era * 146097
  let yoe := (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
  let y0 := yoe + era * 400
  let doy := doe - (365 * yoe + yoe / 4 - yoe / 100)
  let mp := (5 * doy + 2) / 153
  let day := doy - (153 * mp + 2) / 5 + 1
  let month := if mp < 10 then mp + 3 else mp - 9
  let year := if month ≤ 2 then y0 + 1 else y0
  { year := year, month := month, day := day }

/-- Add `months` calendar months, clamping day to month-end (e.g. Feb 29 + 12m → Feb 28). -/
def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let total := d.year * 12 + (d.month - 1) + months
  let ny := total / 12
  let nm := (total % 12) + 1
  let nd := Nat.min d.day (daysInMonth ny nm)
  { year := ny, month := nm, day := nd }

/-- Derived RDO 5-employee grace period end date: enactment/assent + 3 years (`2011-07-17`, Cap. 602 s. 10(8)). -/
def rdoSmallEmployerGraceEnd : YMD :=
  addMonthsClamped cap602Enactment (rdoSmallEmployerGraceYears * 12)

/-- Strict calendar validation matching Python's YYYY-MM-DD bounds (`1900-01-01`..`2100-12-31`). -/
def isValidYMD (d : YMD) : Bool :=
  decide (1900 ≤ d.year ∧ d.year ≤ 2100 ∧ 1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month)

/-! ## Core Evaluator -/

private def evalEocClaimCore
    (inp : EocClaimInput)
    (eocComplaintDays eocDisposalDays courtFilingDays : Nat) : EocClaimResult :=
  let assessmentDays := toCivilDays inp.assessmentDate
  let actDays := toCivilDays inp.actDate
  let actEndDays := toCivilDays inp.actEndDate
  let effectiveActYmd := inp.actEndDate
  let effectiveActDays := actEndDays
  let isContinuingAct := decide (actEndDays > actDays)
  let commencementDays := toCivilDays inp.ordinance.commencementDate
  let amendment2020Days := toCivilDays amendment2020Effective
  let breastfeedingDays := toCivilDays sdoBreastfeedingEffective
  let rdoGraceEndDays := toCivilDays rdoSmallEmployerGraceEnd
  let ordinanceInForce := decide (effectiveActDays ≥ commencementDays)
  let claimBasisCovered : Bool :=
    if !ordinanceInForce then false
    else match inp.claimBasis with
      | .directDiscrimination | .indirectDiscrimination | .victimisation => true
      | .harassment =>
        match inp.ordinance with
        | .fsdoCap527 => false
        | _ => true
      | .vilification =>
        match inp.ordinance with
        | .ddoCap487 | .rdoCap602 => true
        | _ => false
      | .breastfeeding =>
        decide (inp.ordinance = .sdoCap480) && decide (effectiveActDays ≥ breastfeedingDays)
      | .workplaceParticipantHarassment =>
        (match inp.ordinance with
         | .fsdoCap527 => false
         | _ => true) && decide (effectiveActDays ≥ amendment2020Days)
  let isDiscrimBasis : Bool :=
    match inp.claimBasis with
    | .directDiscrimination | .indirectDiscrimination => true
    | _ => false
  let isDiscrimOrBreastfeeding : Bool :=
    isDiscrimBasis || decide (inp.claimBasis = .breastfeeding)
  let rdoSmallEmployerGraceActive : Bool :=
    ordinanceInForce
      && decide (inp.ordinance = .rdoCap602)
      && decide (inp.employeeCount ≤ rdoSmallEmployerThreshold)
      && decide (effectiveActDays < rdoGraceEndDays)
  let exemptionIsCallerAsserted : Bool :=
    match inp.exemptionClaimed with
    | .goq | .inherentRequirementsOrHardship | .specialMeasures
    | .rdoSpecialSkillsOverseas | .rdoExistingOverseasTerms => true
    | _ => false
  let exemptionValid : Bool :=
    if !(ordinanceInForce && claimBasisCovered) then false
    else match inp.exemptionClaimed with
      | .none => false
      | .goq =>
        (match inp.ordinance with
         | .sdoCap480 | .rdoCap602 => true
         | _ => false) && isDiscrimBasis
      | .inherentRequirementsOrHardship =>
        decide (inp.ordinance = .ddoCap487) && isDiscrimBasis
      | .specialMeasures => isDiscrimOrBreastfeeding
      | .rdoSpecialSkillsOverseas => decide (inp.ordinance = .rdoCap602) && isDiscrimBasis
      | .rdoExistingOverseasTerms => decide (inp.ordinance = .rdoCap602) && isDiscrimBasis
      | .rdoSmallEmployerTransitional => rdoSmallEmployerGraceActive && isDiscrimBasis
  let eocDeadlineYmd := addMonthsClamped effectiveActYmd eocComplaintWindowMonths
  let eocDeadlineDays := toCivilDays eocDeadlineYmd
  let baseCourtDeadlineYmd := addMonthsClamped effectiveActYmd districtCourtLimitationMonths
  let baseCourtDeadlineDays := toCivilDays baseCourtDeadlineYmd
  let eocTollEligible := inp.eocComplaintFiled && decide (eocComplaintDays ≤ baseCourtDeadlineDays)
  let eocCheckDays := if inp.eocComplaintFiled then eocComplaintDays else assessmentDays
  let eocComplaintPending := inp.eocComplaintFiled && !inp.eocDisposed
  let eocDisregardedDays :=
    if eocTollEligible then
      let tollRawEnd := if inp.eocDisposed then eocDisposalDays else assessmentDays
      let tollEndDays := if inp.courtProceedingsFiled then Nat.min tollRawEnd courtFilingDays else tollRawEnd
      tollEndDays - eocComplaintDays
    else 0
  let eocWithin12m := decide (eocCheckDays ≤ eocDeadlineDays)
  let eocDaysRemaining := if eocWithin12m then eocDeadlineDays - eocCheckDays else 0
  let eocDaysOverdue := if eocWithin12m then 0 else eocCheckDays - eocDeadlineDays
  let adjustedCourtDeadlineDays := baseCourtDeadlineDays + eocDisregardedDays
  let adjustedCourtDeadlineYmd := fromCivilDays adjustedCourtDeadlineDays
  let courtCheckDays := if inp.courtProceedingsFiled then courtFilingDays else assessmentDays
  let courtWithinUnadj := decide (courtCheckDays ≤ baseCourtDeadlineDays)
  let courtWithinAdj := decide (courtCheckDays ≤ adjustedCourtDeadlineDays)
  let eocTollSaved := courtWithinAdj && !courtWithinUnadj
  let courtDaysRemaining := if courtWithinAdj then adjustedCourtDeadlineDays - courtCheckDays else 0
  let courtDaysOverdue := if courtWithinAdj then 0 else courtCheckDays - adjustedCourtDeadlineDays
  let stepsMet :=
    (if inp.hasWrittenPolicy then 1 else 0)
      + (if inp.hasStaffTraining then 1 else 0)
      + (if inp.hasGrievanceMechanism then 1 else 0)
      + (if inp.tookPromptRemedialAction then 1 else 0)
  let reasonableStepsDefence := inp.actedInCourseOfEmployment && decide (stepsMet = 4)
  let substantiveActionable := claimBasisCovered && !exemptionValid
  let vicariouslyLiable :=
    inp.actedInCourseOfEmployment && substantiveActionable && !reasonableStepsDefence
  let timelyForCourt := substantiveActionable && courtWithinAdj
  {
    ordinance := inp.ordinance
    claimBasis := inp.claimBasis
    assessmentDate := inp.assessmentDate
    actDate := inp.actDate
    effectiveActDate := effectiveActYmd
    isContinuingAct := isContinuingAct
    employeeCount := inp.employeeCount
    ordinanceInForce := ordinanceInForce
    claimBasisCovered := claimBasisCovered
    rdoSmallEmployerGraceYears := rdoSmallEmployerGraceYears
    rdoSmallEmployerGraceActive := rdoSmallEmployerGraceActive
    exemptionClaimed := inp.exemptionClaimed
    exemptionIsCallerAsserted := exemptionIsCallerAsserted
    exemptionValid := exemptionValid
    substantiveClaimActionable := substantiveActionable
    eocComplaintFiled := inp.eocComplaintFiled
    eocComplaintPending := eocComplaintPending
    eocDisposed := inp.eocDisposed
    eocTollEligible := eocTollEligible
    eocComplaintDeadlineDate := eocDeadlineYmd
    eocWithin12mWindow := eocWithin12m
    eocDaysRemaining := eocDaysRemaining
    eocDaysOverdue := eocDaysOverdue
    eocDisregardedDays := eocDisregardedDays
    courtProceedingsFiled := inp.courtProceedingsFiled
    baseCourtDeadlineDate := baseCourtDeadlineYmd
    adjustedCourtDeadlineDate := adjustedCourtDeadlineYmd
    courtWithin24mUnadjustedLimit := courtWithinUnadj
    courtWithin24mAdjustedLimit := courtWithinAdj
    eocTollSavedClaim := eocTollSaved
    courtDaysRemaining := courtDaysRemaining
    courtDaysOverdue := courtDaysOverdue
    timelyForDistrictCourt := timelyForCourt
    actedInCourseOfEmployment := inp.actedInCourseOfEmployment
    reasonableStepsMetCount := stepsMet
    reasonableStepsDefenceAvailable := reasonableStepsDefence
    employerVicariouslyLiable := vicariouslyLiable
  }

private def optCivilDays (d : Option YMD) : Nat :=
  match d with | some x => toCivilDays x | none => 0

private def optDateValid (d : Option YMD) : Bool :=
  match d with | some x => isValidYMD x | none => true

private def validateEocClaim (inp : EocClaimInput) : Option String :=
  let assessmentDays := toCivilDays inp.assessmentDate
  let actDays := toCivilDays inp.actDate
  let actEndDays := toCivilDays inp.actEndDate
  let eocComplaintDays := optCivilDays inp.eocComplaintDate
  let eocDisposalDays := optCivilDays inp.eocDisposalDate
  let courtFilingDays := optCivilDays inp.courtFilingDate
  if !isValidYMD inp.assessmentDate || !isValidYMD inp.actDate || !isValidYMD inp.actEndDate then
    some "Dates must be valid YYYY-MM-DD between 1900-01-01 and 2100-12-31."
  else if !optDateValid inp.eocComplaintDate || !optDateValid inp.eocDisposalDate || !optDateValid inp.courtFilingDate then
    some "Optional dates must be valid YYYY-MM-DD between 1900-01-01 and 2100-12-31."
  else if inp.employeeCount > maxEmployees then
    some s!"employee_count exceeds maximum {maxEmployees}"
  else if actEndDays < actDays then
    some "act_end_date must be on or after act_date."
  else if actEndDays > assessmentDays then
    some "act_end_date (and act_date) must be on or before assessment_date."
  else if inp.eocComplaintFiled && inp.eocComplaintDate.isNone then
    some "eoc_complaint_date is required when eoc_complaint_filed is true."
  else if !inp.eocComplaintFiled && inp.eocComplaintDate.isSome then
    some "eoc_complaint_date is forbidden when eoc_complaint_filed is false."
  else if inp.eocComplaintFiled && eocComplaintDays < actEndDays then
    some "eoc_complaint_date must be on or after effective act date."
  else if inp.eocComplaintFiled && eocComplaintDays > assessmentDays then
    some "eoc_complaint_date must be on or before assessment_date."
  else if !inp.eocComplaintFiled && inp.eocDisposed then
    some "eoc_disposed cannot be true when eoc_complaint_filed is false."
  else if inp.eocDisposed && inp.eocDisposalDate.isNone then
    some "eoc_disposal_date is required when eoc_disposed is true."
  else if !inp.eocDisposed && inp.eocDisposalDate.isSome then
    some "eoc_disposal_date is forbidden when eoc_disposed is false."
  else if inp.eocDisposed && eocDisposalDays < eocComplaintDays then
    some "eoc_disposal_date must be on or after eoc_complaint_date."
  else if inp.eocDisposed && eocDisposalDays > assessmentDays then
    some "eoc_disposal_date must be on or before assessment_date."
  else if inp.courtProceedingsFiled && inp.courtFilingDate.isNone then
    some "court_filing_date is required when court_proceedings_filed is true."
  else if !inp.courtProceedingsFiled && inp.courtFilingDate.isSome then
    some "court_filing_date is forbidden when court_proceedings_filed is false."
  else if inp.courtProceedingsFiled && courtFilingDays < actEndDays then
    some "court_filing_date must be on or after effective act date."
  else if inp.courtProceedingsFiled && courtFilingDays > assessmentDays then
    some "court_filing_date must be on or before assessment_date."
  else if inp.courtProceedingsFiled && inp.eocComplaintFiled && eocComplaintDays > courtFilingDays then
    some "eoc_complaint_date must be on or before court_filing_date."
  else
    none

def evalEocClaim (inp : EocClaimInput) : Except String EocClaimResult :=
  match validateEocClaim inp with
  | some err => .error err
  | none =>
    .ok (evalEocClaimCore inp
      (optCivilDays inp.eocComplaintDate)
      (optCivilDays inp.eocDisposalDate)
      (optCivilDays inp.courtFilingDate))

/-! ## General Property Theorems on `evalEocClaim` -/

private theorem evalEocClaim_ok_core
    (inp : EocClaimInput) (r : EocClaimResult)
    (h : evalEocClaim inp = .ok r) :
    r = evalEocClaimCore inp
      (optCivilDays inp.eocComplaintDate)
      (optCivilDays inp.eocDisposalDate)
      (optCivilDays inp.courtFilingDate) := by
  unfold evalEocClaim at h
  cases hv : validateEocClaim inp with
  | some err => rw [hv] at h; contradiction
  | none => rw [hv] at h; cases h; rfl

theorem eoc_effective_act_date_and_commencement
    (inp : EocClaimInput) (r : EocClaimResult)
    (h : evalEocClaim inp = .ok r) :
    r.effectiveActDate = inp.actEndDate ∧
    r.isContinuingAct = decide (toCivilDays inp.actEndDate > toCivilDays inp.actDate) ∧
    r.ordinanceInForce = decide (toCivilDays inp.actEndDate ≥ toCivilDays inp.ordinance.commencementDate) ∧
    (r.ordinanceInForce = false → r.claimBasisCovered = false) := by
  have hr := evalEocClaim_ok_core inp r h
  subst hr
  unfold evalEocClaimCore
  refine ⟨rfl, rfl, rfl, ?_⟩
  intro hFalse
  dsimp only at hFalse ⊢
  rw [hFalse]
  rfl

theorem eoc_2020_and_2021_amendment_routing
    (inp : EocClaimInput) (r : EocClaimResult)
    (h : evalEocClaim inp = .ok r) :
    (inp.claimBasis = .breastfeeding → r.claimBasisCovered = true →
      inp.ordinance = .sdoCap480 ∧ toCivilDays inp.actEndDate ≥ toCivilDays sdoBreastfeedingEffective) ∧
    (inp.claimBasis = .workplaceParticipantHarassment → r.claimBasisCovered = true →
      inp.ordinance ≠ .fsdoCap527 ∧ toCivilDays inp.actEndDate ≥ toCivilDays amendment2020Effective) ∧
    (inp.ordinance = .fsdoCap527 →
      (inp.claimBasis = .harassment ∨ inp.claimBasis = .vilification ∨
       inp.claimBasis = .workplaceParticipantHarassment ∨ inp.claimBasis = .breastfeeding) →
      r.claimBasisCovered = false) := by
  have hr := evalEocClaim_ok_core inp r h
  subst hr
  unfold evalEocClaimCore
  refine ⟨?_, ?_, ?_⟩
  · intro hb hcov
    dsimp only at hcov
    split at hcov
    · contradiction
    · rw [hb] at hcov
      cases ho : inp.ordinance <;> simp [ho] at hcov ⊢
      exact hcov
  · intro hw hcov
    dsimp only at hcov
    split at hcov
    · contradiction
    · rw [hw] at hcov
      cases ho : inp.ordinance <;> simp [ho] at hcov ⊢
      all_goals exact hcov
  · intro hfs hbas
    dsimp only
    split
    · rfl
    · rcases hbas with hb | hb | hb | hb <;> rw [hb, hfs] <;> simp

theorem eoc_rdo_small_employer_grace_expired
    (inp : EocClaimInput) (r : EocClaimResult)
    (h : evalEocClaim inp = .ok r) :
    (toCivilDays inp.actEndDate ≥ toCivilDays rdoSmallEmployerGraceEnd →
      r.rdoSmallEmployerGraceActive = false) ∧
    (inp.exemptionClaimed = .rdoSmallEmployerTransitional →
      toCivilDays inp.actEndDate ≥ toCivilDays rdoSmallEmployerGraceEnd →
      r.exemptionValid = false) ∧
    (inp.employeeCount > rdoSmallEmployerThreshold →
      r.rdoSmallEmployerGraceActive = false) := by
  have hr := evalEocClaim_ok_core inp r h
  subst hr
  unfold evalEocClaimCore
  refine ⟨?_, ?_, ?_⟩
  · intro hge
    dsimp only
    simp [Nat.not_lt_of_ge hge]
  · intro hex hge
    dsimp only
    rw [hex]
    simp [Nat.not_lt_of_ge hge]
  · intro hgt
    dsimp only
    simp [Nat.not_le_of_gt hgt]

theorem eoc_exemption_requires_covered_in_force
    (inp : EocClaimInput) (r : EocClaimResult)
    (h : evalEocClaim inp = .ok r) :
    r.exemptionValid = true → r.ordinanceInForce = true ∧ r.claimBasisCovered = true := by
  have hr := evalEocClaim_ok_core inp r h
  subst hr
  unfold evalEocClaimCore
  intro hv
  dsimp only at hv ⊢
  cases h1 : decide (toCivilDays inp.actEndDate ≥ toCivilDays inp.ordinance.commencementDate) <;>
    cases h2 : (if !decide (toCivilDays inp.actEndDate ≥ toCivilDays inp.ordinance.commencementDate) then false
                else match inp.claimBasis with
                  | .directDiscrimination | .indirectDiscrimination | .victimisation => true
                  | .harassment => match inp.ordinance with | .fsdoCap527 => false | _ => true
                  | .vilification => match inp.ordinance with | .ddoCap487 | .rdoCap602 => true | _ => false
                  | .breastfeeding => decide (inp.ordinance = .sdoCap480) && decide (toCivilDays inp.actEndDate ≥ toCivilDays sdoBreastfeedingEffective)
                  | .workplaceParticipantHarassment => (match inp.ordinance with | .fsdoCap527 => false | _ => true) && decide (toCivilDays inp.actEndDate ≥ toCivilDays amendment2020Effective)) <;>
    simp_all

theorem eoc_deadlines_monotone_in_act_end_date
    (d₁ d₂ : YMD) (n : Nat)
    (hYM : d₁.year * 12 + d₁.month ≤ d₂.year * 12 + d₂.month)
    (hm₁ : 1 ≤ d₁.month ∧ d₁.month ≤ 12)
    (hm₂ : 1 ≤ d₂.month ∧ d₂.month ≤ 12) :
    (addMonthsClamped d₁ n).year * 12 + (addMonthsClamped d₁ n).month ≤
      (addMonthsClamped d₂ n).year * 12 + (addMonthsClamped d₂ n).month := by
  unfold addMonthsClamped
  dsimp only
  omega

theorem eoc_toll_bounded_and_eligible
    (inp : EocClaimInput) (r : EocClaimResult)
    (h : evalEocClaim inp = .ok r) :
    (r.eocTollEligible = false → r.eocDisregardedDays = 0) ∧
    (inp.eocComplaintFiled = true →
      toCivilDays r.baseCourtDeadlineDate < optCivilDays inp.eocComplaintDate →
      r.eocTollEligible = false ∧ r.eocDisregardedDays = 0 ∧ r.eocTollSavedClaim = false) ∧
    (r.eocTollEligible = true →
      r.eocDisregardedDays ≤
        (if inp.courtProceedingsFiled then
          Nat.min (if inp.eocDisposed then optCivilDays inp.eocDisposalDate else toCivilDays inp.assessmentDate)
            (optCivilDays inp.courtFilingDate)
         else
          (if inp.eocDisposed then optCivilDays inp.eocDisposalDate else toCivilDays inp.assessmentDate)) -
        optCivilDays inp.eocComplaintDate) ∧
    (r.eocWithin12mWindow = true → r.eocDaysOverdue = 0) ∧
    (r.eocWithin12mWindow = false → r.eocDaysRemaining = 0) ∧
    (r.courtWithin24mAdjustedLimit = true → r.courtDaysOverdue = 0) ∧
    (r.courtWithin24mAdjustedLimit = false → r.courtDaysRemaining = 0) := by
  have hr := evalEocClaim_ok_core inp r h
  subst hr
  unfold evalEocClaimCore
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro he; dsimp only at he ⊢; simp [he]
  · intro _ hlate
    dsimp only at hlate ⊢
    have hnot : ¬ (optCivilDays inp.eocComplaintDate ≤ toCivilDays (addMonthsClamped inp.actEndDate districtCourtLimitationMonths)) :=
      Nat.not_le_of_gt hlate
    have hf : (inp.eocComplaintFiled && decide (optCivilDays inp.eocComplaintDate ≤ toCivilDays (addMonthsClamped inp.actEndDate districtCourtLimitationMonths))) = false := by
      simp [hnot]
    refine ⟨hf, ?_, ?_⟩
    · simp [hf]
    · simp [hf]
  · intro he
    dsimp only at he ⊢
    simp [he]
  · intro hw; dsimp only at hw ⊢; rw [hw]; simp
  · intro hw; dsimp only at hw ⊢; rw [hw]; simp
  · intro hw; dsimp only at hw ⊢; rw [hw]; simp
  · intro hw; dsimp only at hw ⊢; rw [hw]; simp

theorem eoc_toll_preserves_unadjusted_timeliness
    (inp : EocClaimInput) (r : EocClaimResult)
    (h : evalEocClaim inp = .ok r) :
    (r.courtWithin24mUnadjustedLimit = true → r.courtWithin24mAdjustedLimit = true) ∧
    (r.eocTollSavedClaim = true →
      r.courtWithin24mAdjustedLimit = true ∧ r.courtWithin24mUnadjustedLimit = false ∧ r.eocDisregardedDays > 0) := by
  have hr := evalEocClaim_ok_core inp r h
  subst hr
  unfold evalEocClaimCore
  refine ⟨?_, ?_⟩
  · intro hun
    dsimp only at hun ⊢
    simp only [decide_eq_true_eq] at hun ⊢
    omega
  · intro hs
    dsimp only at hs ⊢
    simp only [Bool.and_eq_true, Bool.not_eq_true', decide_eq_true_eq, decide_eq_false_iff_not] at hs ⊢
    omega

theorem eoc_vicarious_liability_defence_gate
    (inp : EocClaimInput) (r : EocClaimResult)
    (h : evalEocClaim inp = .ok r) :
    r.reasonableStepsMetCount ≤ 4 ∧
    (r.reasonableStepsDefenceAvailable = true → r.employerVicariouslyLiable = false) ∧
    (r.actedInCourseOfEmployment = false → r.employerVicariouslyLiable = false) ∧
    (r.substantiveClaimActionable = false → r.employerVicariouslyLiable = false) ∧
    (r.timelyForDistrictCourt = (r.substantiveClaimActionable && r.courtWithin24mAdjustedLimit)) := by
  have hr := evalEocClaim_ok_core inp r h
  subst hr
  unfold evalEocClaimCore
  refine ⟨?_, ?_, ?_, ?_, rfl⟩
  · dsimp only
    cases inp.hasWrittenPolicy <;> cases inp.hasStaffTraining <;>
      cases inp.hasGrievanceMechanism <;> cases inp.tookPromptRemedialAction <;> decide
  · intro hd
    dsimp only at hd ⊢
    rw [hd]
    simp
  · intro hc
    dsimp only at hc ⊢
    simp [hc]
  · intro hs
    dsimp only at hs ⊢
    rw [hs]
    simp

theorem eoc_exemption_never_excuses_harassment_or_vilification
    (inp : EocClaimInput) (r : EocClaimResult)
    (h : evalEocClaim inp = .ok r) :
    (inp.claimBasis = .harassment ∨ inp.claimBasis = .victimisation ∨
     inp.claimBasis = .vilification ∨ inp.claimBasis = .workplaceParticipantHarassment) →
    r.exemptionValid = false := by
  have hr := evalEocClaim_ok_core inp r h
  subst hr
  unfold evalEocClaimCore
  intro hb
  dsimp only
  rcases hb with hb | hb | hb | hb <;>
    rw [hb] <;> cases inp.exemptionClaimed <;> cases inp.ordinance <;> simp

theorem eoc_civil_days_roundtrip_key_dates :
    fromCivilDays (toCivilDays { year := 1900, month := 2, day := 28 }) = { year := 1900, month := 2, day := 28 } ∧
    fromCivilDays (toCivilDays { year := 1900, month := 3, day := 1 }) = { year := 1900, month := 3, day := 1 } ∧
    fromCivilDays (toCivilDays { year := 2000, month := 2, day := 29 }) = { year := 2000, month := 2, day := 29 } ∧
    fromCivilDays (toCivilDays { year := 2024, month := 2, day := 29 }) = { year := 2024, month := 2, day := 29 } ∧
    addMonthsClamped { year := 2024, month := 2, day := 29 } 12 = { year := 2025, month := 2, day := 28 } ∧
    addMonthsClamped { year := 2024, month := 2, day := 29 } 24 = { year := 2026, month := 2, day := 28 } ∧
    fromCivilDays (toCivilDays { year := 2100, month := 2, day := 28 }) = { year := 2100, month := 2, day := 28 } ∧
    fromCivilDays (toCivilDays { year := 2100, month := 3, day := 1 }) = { year := 2100, month := 3, day := 1 } := by
  decide

/-! ## CLI -/

def eocLeanTheorems : List String := [
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_effective_act_date_and_commencement",
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_2020_and_2021_amendment_routing",
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_rdo_small_employer_grace_expired",
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_exemption_requires_covered_in_force",
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_deadlines_monotone_in_act_end_date",
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_toll_bounded_and_eligible",
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_toll_preserves_unadjusted_timeliness",
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_vicarious_liability_defence_gate",
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_exemption_never_excuses_harassment_or_vilification",
  "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_civil_days_roundtrip_key_dates"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros not permitted for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseIsoStrict label s
    .ok (some d)

private def parseOrdinance (s : String) : Except String Ordinance :=
  if s == "sdo_cap480" then .ok .sdoCap480
  else if s == "ddo_cap487" then .ok .ddoCap487
  else if s == "fsdo_cap527" then .ok .fsdoCap527
  else if s == "rdo_cap602" then .ok .rdoCap602
  else .error s!"Unsupported ordinance: {s}"

private def parseClaimBasis (s : String) : Except String ClaimBasis :=
  if s == "direct_discrimination" then .ok .directDiscrimination
  else if s == "indirect_discrimination" then .ok .indirectDiscrimination
  else if s == "harassment" then .ok .harassment
  else if s == "victimisation" then .ok .victimisation
  else if s == "vilification" then .ok .vilification
  else if s == "breastfeeding" then .ok .breastfeeding
  else if s == "workplace_participant_harassment" then .ok .workplaceParticipantHarassment
  else .error s!"Unsupported claim_basis: {s}"

private def parseExemption (s : String) : Except String Exemption :=
  if s == "none" then .ok .none
  else if s == "goq" then .ok .goq
  else if s == "inherent_requirements_or_hardship" then .ok .inherentRequirementsOrHardship
  else if s == "special_measures" then .ok .specialMeasures
  else if s == "rdo_special_skills_overseas" then .ok .rdoSpecialSkillsOverseas
  else if s == "rdo_existing_overseas_terms" then .ok .rdoExistingOverseasTerms
  else if s == "rdo_small_employer_transitional" then .ok .rdoSmallEmployerTransitional
  else .error s!"Unsupported exemption_claimed: {s}"

/--
  `hk-rules cap480-eoc <ordinance> <claim_basis> <assessment_date> <act_date>
  <act_end_date_or_dash> <employee_count> <exemption_claimed>
  <eoc_complaint_filed> <eoc_complaint_date_or_dash> <eoc_disposed> <eoc_disposal_date_or_dash>
  <court_proceedings_filed> <court_filing_date_or_dash>
  <acted_in_course_of_employment> <has_written_policy> <has_staff_training>
  <has_grievance_mechanism> <took_prompt_remedial_action>`.
-/
def evalEocClaimCli (args : List String) : Except String String := do
  match args with
  | [ordStr, basisStr, assessStr, actStr, actEndStr, empStr, exStr,
     eocFiledStr, eocDateStr, eocDispStr, eocDispDateStr,
     courtFiledStr, courtDateStr,
     courseStr, polStr, trainStr, grievStr, remStr] =>
    let actD ← parseIsoStrict "act_date" actStr
    let actEndD ← match ← parseOptIsoStrict "act_end_date" actEndStr with
      | some d => pure d
      | none => pure actD
    let inp : EocClaimInput := {
      ordinance := ← parseOrdinance ordStr
      claimBasis := ← parseClaimBasis basisStr
      assessmentDate := ← parseIsoStrict "assessment_date" assessStr
      actDate := actD
      actEndDate := actEndD
      employeeCount := ← parseNatStrict "employee_count" empStr
      exemptionClaimed := ← parseExemption exStr
      eocComplaintFiled := ← parseBoolStrict "eoc_complaint_filed" eocFiledStr
      eocComplaintDate := ← parseOptIsoStrict "eoc_complaint_date" eocDateStr
      eocDisposed := ← parseBoolStrict "eoc_disposed" eocDispStr
      eocDisposalDate := ← parseOptIsoStrict "eoc_disposal_date" eocDispDateStr
      courtProceedingsFiled := ← parseBoolStrict "court_proceedings_filed" courtFiledStr
      courtFilingDate := ← parseOptIsoStrict "court_filing_date" courtDateStr
      actedInCourseOfEmployment := ← parseBoolStrict "acted_in_course_of_employment" courseStr
      hasWrittenPolicy := ← parseBoolStrict "has_written_policy" polStr
      hasStaffTraining := ← parseBoolStrict "has_staff_training" trainStr
      hasGrievanceMechanism := ← parseBoolStrict "has_grievance_mechanism" grievStr
      tookPromptRemedialAction := ← parseBoolStrict "took_prompt_remedial_action" remStr
    }
    let r ← evalEocClaim inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr "eoc.cap480_cap487_cap527_cap602.discrimination_claims"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("ordinance", jStr r.ordinance.toSlug),
      ("ordinance_chapter", jStr r.ordinance.chapter),
      ("claim_basis", jStr r.claimBasis.toSlug),
      ("assessment_date", jStr r.assessmentDate.toISO),
      ("act_date", jStr r.actDate.toISO),
      ("effective_act_date", jStr r.effectiveActDate.toISO),
      ("is_continuing_act", jBool r.isContinuingAct),
      ("employee_count", jNat r.employeeCount),
      ("ordinance_in_force", jBool r.ordinanceInForce),
      ("claim_basis_covered", jBool r.claimBasisCovered),
      ("rdo_small_employer_grace_years", jNat r.rdoSmallEmployerGraceYears),
      ("rdo_small_employer_grace_active", jBool r.rdoSmallEmployerGraceActive),
      ("exemption_claimed", jStr r.exemptionClaimed.toSlug),
      ("exemption_is_caller_asserted", jBool r.exemptionIsCallerAsserted),
      ("exemption_valid", jBool r.exemptionValid),
      ("substantive_claim_actionable", jBool r.substantiveClaimActionable),
      ("eoc_complaint_filed", jBool r.eocComplaintFiled),
      ("eoc_complaint_pending", jBool r.eocComplaintPending),
      ("eoc_disposed", jBool r.eocDisposed),
      ("eoc_toll_eligible", jBool r.eocTollEligible),
      ("eoc_complaint_deadline_date", jStr r.eocComplaintDeadlineDate.toISO),
      ("eoc_within_12m_window", jBool r.eocWithin12mWindow),
      ("eoc_days_remaining", jNat r.eocDaysRemaining),
      ("eoc_days_overdue", jNat r.eocDaysOverdue),
      ("eoc_disregarded_days", jNat r.eocDisregardedDays),
      ("court_proceedings_filed", jBool r.courtProceedingsFiled),
      ("base_court_deadline_date", jStr r.baseCourtDeadlineDate.toISO),
      ("adjusted_court_deadline_date", jStr r.adjustedCourtDeadlineDate.toISO),
      ("court_within_24m_unadjusted_limit", jBool r.courtWithin24mUnadjustedLimit),
      ("court_within_24m_adjusted_limit", jBool r.courtWithin24mAdjustedLimit),
      ("eoc_toll_saved_claim", jBool r.eocTollSavedClaim),
      ("court_days_remaining", jNat r.courtDaysRemaining),
      ("court_days_overdue", jNat r.courtDaysOverdue),
      ("timely_for_district_court", jBool r.timelyForDistrictCourt),
      ("acted_in_course_of_employment", jBool r.actedInCourseOfEmployment),
      ("reasonable_steps_met_count", jNat r.reasonableStepsMetCount),
      ("reasonable_steps_defence_available", jBool r.reasonableStepsDefenceAvailable),
      ("employer_vicariously_liable", jBool r.employerVicariouslyLiable),
      ("vicarious_liability_section", jStr r.ordinance.vicariousSection),
      ("eoc_complaint_section", jStr r.ordinance.eocComplaintSection),
      ("court_limitation_section", jStr r.ordinance.courtLimitationSection),
      ("eoc_disregard_section", jStr r.ordinance.eocDisregardSection),
      ("special_measures_section", jStr r.ordinance.specialMeasuresSection),
      ("lean_theorems", jArr (eocLeanTheorems.map jStr))
    ]
  | _ => .error "expected 18 arguments"

private def runEocClaimCli (args : List String) : IO UInt32 := do
  if args.length != 18 then
    IO.eprintln "Usage: hk-rules cap480-eoc <ordinance> <claim_basis> <assessment_date> <act_date> <act_end_date|-> <employee_count> <exemption_claimed> <eoc_complaint_filed> <eoc_complaint_date|-> <eoc_disposed> <eoc_disposal_date|-> <court_proceedings_filed> <court_filing_date|-> <acted_in_course_of_employment> <has_written_policy> <has_staff_training> <has_grievance_mechanism> <took_prompt_remedial_action>"
    return 1
  match evalEocClaimCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap480-eoc", runEocClaimCli)
]

end HKRules.Rules.Cap480.EocDiscriminationClaims
