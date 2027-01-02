/-
  HKRules.Rules.Cap131.TownPlanningReform2023
  Clean-room Lean 4.36.0 formalization of Hong Kong Town Planning Ordinance (Cap. 131)
  as amended by Ord. No. 25 of 2004 (eff. 2005-06-10) and the Development (Town Planning,
  Lands and Works) (Miscellaneous Amendments) Ordinance 2023 (Ord. No. 25 of 2023,
  eff. 2023-09-01), together with Cap. 1 s. 71(1)(b) holiday/Sunday/weather rollover:
  - OZP / DPA plan-making clocks (ss. 5, 6, 6A repealed, 6C-6D, 7, 8, 20(5), 29(1)-(12))
  - Planning applications, reviews, and appeals (ss. 12A, 16, 16A, 17, 17B, 29(15)-(22))
  - Unauthorized development & s. 23 enforcement fines (ss. 1A(1), 17C, 20(8), 21(2),
    21A-21F, 22(8), 23(1)-(6)/(9), 24(1)/(4))
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap131.TownPlanningReform2023

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Cutoffs and Constants -/

def ord25_2004Cutoff : YMD := { year := 2005, month := 6, day := 10 }
def regulatedAreaMaterialDate : YMD := { year := 2022, month := 12, day := 9 }
def reform2023Cutoff : YMD := { year := 2023, month := 9, day := 1 }

def ruleId : String := "property.cap131.town_planning_reform_2023"
def tierProved : String := "tier3_lean4_proved"
def tierStepDown : String := "tier1_official_vectors"

def minYear : Nat := 1900
def maxYear : Nat := 2100
def maxWeatherDates : Nat := 64
def maxContinuingDays : Nat := 36500

def exhibitionMonths : Nat := 2
def s6dFurtherRepDays : Nat := 21
def pre2023BaseSubmissionMonths : Nat := 9
def pre2023CeMaxExtMonths : Nat := 6
def post2023BaseSubmissionMonths : Nat := 5
def sdevExtTrancheMonths : Nat := 2
def sdevMaxExtTranches : Nat := 3
def dpaBaseEffectiveMonths : Nat := 36
def dpaMaxExtMonths : Nat := 12

def s12aPre2023Months : Nat := 3
def s12aPost2023Months : Nat := 2
def s16Months : Nat := 2
def s16aMonths : Nat := 2
def publicCommentDaysCfg : Nat := 21
def s17ReviewApplyDays : Nat := 21
def s17ReviewHearingMonths : Nat := 3
def s17HearingNoticeDays : Nat := 14
def s17bAppealDays : Nat := 60

def firstConvictionFineCents : Nat := 50000000
def firstConvictionDailyFineCents : Nat := 5000000
def subsequentConvictionFineCents : Nat := 100000000
def subsequentConvictionDailyFineCents : Nat := 10000000
def s22_8Level6FineCents : Nat := 10000000
def s17cLevel5FineCents : Nat := 5000000
def s23_3ReinstatementMinDays : Nat := 30
def s24_1ReinstatementReviewDays : Nat := 30

/-! ## Theorem Inventories -/

def ozpTheorems : List String := [
  "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_post_2023_base_is_5m_and_7m_total",
  "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_post_2023_strictly_shorter_than_pre_2023",
  "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_sdev_extensions_exact_and_bounded",
  "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_post_2023_max_window_11m_post_13m_total",
  "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_transitional_s29_preserves_9m_and_sdev_authority",
  "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_ura_cap563_partial_submission_always_barred",
  "HKRules.Rules.Cap131.TownPlanningReform2023.cap131_holiday_tier_stepdown_honesty"
]

def appTheorems : List String := [
  "HKRules.Rules.Cap131.TownPlanningReform2023.s12a_post_2023_shortens_3m_to_2m",
  "HKRules.Rules.Cap131.TownPlanningReform2023.s12a_post_2023_ineligible_non_owner_barred",
  "HKRules.Rules.Cap131.TownPlanningReform2023.s12a_all_five_statutory_categories_eligible",
  "HKRules.Rules.Cap131.TownPlanningReform2023.s12a_pre_2023_any_person_eligible",
  "HKRules.Rules.Cap131.TownPlanningReform2023.s17_post_2023_no_grounds_mandatory_refusal",
  "HKRules.Rules.Cap131.TownPlanningReform2023.s17_21d_strictly_shorter_than_s17b_60d_and_rollover_non_regressing",
  "HKRules.Rules.Cap131.TownPlanningReform2023.cap131_holiday_tier_stepdown_honesty"
]

def enfTheorems : List String := [
  "HKRules.Rules.Cap131.TownPlanningReform2023.s23_subsequent_conviction_exactly_doubles_first",
  "HKRules.Rules.Cap131.TownPlanningReform2023.s23_max_fine_monotone_in_continuing_days",
  "HKRules.Rules.Cap131.TownPlanningReform2023.s23_zero_continuing_days_equals_base_fine",
  "HKRules.Rules.Cap131.TownPlanningReform2023.direct_ud_offences_never_add_daily_fine",
  "HKRules.Rules.Cap131.TownPlanningReform2023.regulated_area_pre_2023_offence_always_zero_fine",
  "HKRules.Rules.Cap131.TownPlanningReform2023.pre_material_date_use_defence_exact_cutoff",
  "HKRules.Rules.Cap131.TownPlanningReform2023.cap131_holiday_tier_stepdown_honesty"
]

/-! ## Domain Enumerations -/

inductive ExtensionAuthority where
  | chiefExecutive
  | secretaryForDevelopment
  deriving Repr, DecidableEq

def ExtensionAuthority.toSlug : ExtensionAuthority → String
  | .chiefExecutive => "chief_executive"
  | .secretaryForDevelopment => "secretary_for_development"

inductive SubmissionScope where
  | wholePlan
  | partialPlan
  deriving Repr, DecidableEq

def SubmissionScope.toSlug : SubmissionScope → String
  | .wholePlan => "whole_plan"
  | .partialPlan => "partial_plan"

def parseSubmissionScope : String → Option SubmissionScope
  | "whole_plan" | "" => some .wholePlan
  | "partial_plan" => some .partialPlan
  | _ => none

inductive Procedure where
  | s12aPlanAmendment
  | s16PlanningPermission
  | s16aClassBAmendment
  | s17ReviewApply
  | s17ReviewHearing
  | s17bAppeal
  deriving Repr, DecidableEq

def Procedure.toSlug : Procedure → String
  | .s12aPlanAmendment => "s12a_plan_amendment"
  | .s16PlanningPermission => "s16_planning_permission"
  | .s16aClassBAmendment => "s16a_class_b_amendment"
  | .s17ReviewApply => "s17_review_apply"
  | .s17ReviewHearing => "s17_review_hearing"
  | .s17bAppeal => "s17b_appeal"

def parseProcedure : String → Option Procedure
  | "s12a_plan_amendment" => some .s12aPlanAmendment
  | "s16_planning_permission" => some .s16PlanningPermission
  | "s16a_class_b_amendment" => some .s16aClassBAmendment
  | "s17_review_apply" => some .s17ReviewApply
  | "s17_review_hearing" => some .s17ReviewHearing
  | "s17b_appeal" => some .s17bAppeal
  | _ => none

inductive S12aApplicantCategory where
  | registeredNonGovLandOwner
  | writtenConsentFromNonGovOwner
  | writtenConsentFromDirectorOfLands
  | publicOfficer
  | publicBodyCap201
  | otherNonOwnerWithoutConsent
  deriving Repr, DecidableEq

def S12aApplicantCategory.toSlug : S12aApplicantCategory → String
  | .registeredNonGovLandOwner => "registered_non_gov_land_owner"
  | .writtenConsentFromNonGovOwner => "written_consent_from_non_gov_owner"
  | .writtenConsentFromDirectorOfLands => "written_consent_from_director_of_lands"
  | .publicOfficer => "public_officer"
  | .publicBodyCap201 => "public_body_cap201"
  | .otherNonOwnerWithoutConsent => "other_non_owner_without_consent"

def parseS12aCategory : String → Option S12aApplicantCategory
  | "registered_non_gov_land_owner" => some .registeredNonGovLandOwner
  | "written_consent_from_non_gov_owner" => some .writtenConsentFromNonGovOwner
  | "written_consent_from_director_of_lands" => some .writtenConsentFromDirectorOfLands
  | "public_officer" => some .publicOfficer
  | "public_body_cap201" => some .publicBodyCap201
  | "other_non_owner_without_consent" => some .otherNonOwnerWithoutConsent
  | _ => none

inductive OffenceKind where
  | s23EnforcementNotice
  | s23StopNotice
  | s23ReinstatementNotice
  | s20_8FormerDpaOzpUd
  | s21_2DpaUd
  | s21f_2RegulatedAreaUd
  | s22_8InfoNoticeOffence
  | s17cAppealBoardContempt
  deriving Repr, DecidableEq

def OffenceKind.toSlug : OffenceKind → String
  | .s23EnforcementNotice => "s23_enforcement_notice"
  | .s23StopNotice => "s23_stop_notice"
  | .s23ReinstatementNotice => "s23_reinstatement_notice"
  | .s20_8FormerDpaOzpUd => "s20_8_former_dpa_ozp_ud"
  | .s21_2DpaUd => "s21_2_dpa_ud"
  | .s21f_2RegulatedAreaUd => "s21f_2_regulated_area_ud"
  | .s22_8InfoNoticeOffence => "s22_8_info_notice_offence"
  | .s17cAppealBoardContempt => "s17c_appeal_board_contempt"

def OffenceKind.isS23 : OffenceKind → Bool
  | .s23EnforcementNotice | .s23StopNotice | .s23ReinstatementNotice => true
  | _ => false

def OffenceKind.isDirectUd : OffenceKind → Bool
  | .s20_8FormerDpaOzpUd | .s21_2DpaUd | .s21f_2RegulatedAreaUd => true
  | _ => false

def parseOffenceKind : String → Option OffenceKind
  | "s23_enforcement_notice" => some .s23EnforcementNotice
  | "s23_stop_notice" => some .s23StopNotice
  | "s23_reinstatement_notice" => some .s23ReinstatementNotice
  | "s20_8_former_dpa_ozp_ud" => some .s20_8FormerDpaOzpUd
  | "s21_2_dpa_ud" => some .s21_2DpaUd
  | "s21f_2_regulated_area_ud" => some .s21f_2RegulatedAreaUd
  | "s22_8_info_notice_offence" => some .s22_8InfoNoticeOffence
  | "s17c_appeal_board_contempt" => some .s17cAppealBoardContempt
  | _ => none

inductive AreaKind where
  | dpaOrS20_7
  | regulatedAreaNt
  | urbanHkKlnNewKln
  deriving Repr, DecidableEq

def AreaKind.toSlug : AreaKind → String
  | .dpaOrS20_7 => "dpa_or_s20_7"
  | .regulatedAreaNt => "regulated_area_nt"
  | .urbanHkKlnNewKln => "urban_hk_kln_new_kln"

def parseAreaKind : String → Option AreaKind
  | "dpa_or_s20_7" | "" => some .dpaOrS20_7
  | "regulated_area_nt" => some .regulatedAreaNt
  | "urban_hk_kln_new_kln" => some .urbanHkKlnNewKln
  | _ => none

inductive ConvictionTier where
  | first
  | subsequent
  deriving Repr, DecidableEq

def ConvictionTier.toSlug : ConvictionTier → String
  | .first => "first"
  | .subsequent => "subsequent"

def parseConvictionTier : String → Option ConvictionTier
  | "first" => some .first
  | "subsequent" => some .subsequent
  | _ => none

/-! ## Pure Statutory Functions -/

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let totalM := d.year * 12 + (d.month - 1) + months
  let ny := totalM / 12
  let nm := totalM % 12 + 1
  { year := ny, month := nm, day := min d.day (daysInMonth ny nm) }

def rolloverOpenDayNum (holDays weatherDays : List Nat) (rawDay : Nat) : Nat :=
  let fuel := 2 * (holDays.length + weatherDays.length) + 14
  match rolloverDayNum holDays weatherDays fuel rawDay with
  | some (eff, _) => eff
  | none => rawDay

def rolloverOpenDay (holDays weatherDays : List Nat) (d : YMD) : YMD :=
  fromDayNum (rolloverOpenDayNum holDays weatherDays (toDayNum d))

def sdevExtensionMonths (tranches : Nat) : Nat :=
  tranches * sdevExtTrancheMonths

def ozpBaseSubmissionMonths (firstExh : YMD) (submittedPre2023 : Bool) : Nat :=
  if firstExh.toKey ≥ reform2023Cutoff.toKey then
    post2023BaseSubmissionMonths
  else if submittedPre2023 then
    pre2023BaseSubmissionMonths
  else
    pre2023BaseSubmissionMonths

def ozpExtensionAuthority (firstExh : YMD) (submittedPre2023 : Bool) : ExtensionAuthority :=
  if firstExh.toKey ≥ reform2023Cutoff.toKey then
    .secretaryForDevelopment
  else if submittedPre2023 then
    .chiefExecutive
  else
    .secretaryForDevelopment

def ozpExtensionMonthsApplied (firstExh : YMD) (submittedPre2023 : Bool) (sdevTranches ceExtMonths : Nat) : Nat :=
  if firstExh.toKey ≥ reform2023Cutoff.toKey then
    sdevExtensionMonths sdevTranches
  else if submittedPre2023 then
    ceExtMonths
  else
    sdevExtensionMonths sdevTranches

def ozpPostExhibitionMonths (firstExh : YMD) (submittedPre2023 : Bool) (sdevTranches ceExtMonths : Nat) : Nat :=
  ozpBaseSubmissionMonths firstExh submittedPre2023 +
    ozpExtensionMonthsApplied firstExh submittedPre2023 sdevTranches ceExtMonths

def ozpTotalPlanMakingMonths (firstExh : YMD) (submittedPre2023 : Bool) (sdevTranches ceExtMonths : Nat) : Nat :=
  exhibitionMonths + ozpPostExhibitionMonths firstExh submittedPre2023 sdevTranches ceExtMonths

def ozpPartialSubmissionPermitted (firstExh : YMD) (submittedPre2023 isUraCap563 : Bool) : Bool :=
  if isUraCap563 then
    false
  else if firstExh.toKey ≥ reform2023Cutoff.toKey then
    true
  else if submittedPre2023 then
    false
  else
    true

def s12aConsiderationMonths (receiptDate : YMD) : Nat :=
  if receiptDate.toKey ≥ reform2023Cutoff.toKey then
    s12aPost2023Months
  else
    s12aPre2023Months

def s12aApplicantEligible (receiptDate : YMD) (cat : S12aApplicantCategory) : Bool :=
  if receiptDate.toKey < reform2023Cutoff.toKey then
    true
  else
    match cat with
    | .otherNonOwnerWithoutConsent => false
    | _ => true

def s17MandatoryRefusalNoGrounds (governingDate : YMD) (groundsSetOut : Bool) : Bool :=
  decide (governingDate.toKey ≥ reform2023Cutoff.toKey) && !groundsSetOut

def udBaseFineCents : ConvictionTier → Nat
  | .first => firstConvictionFineCents
  | .subsequent => subsequentConvictionFineCents

def s23DailyFineRateCents : ConvictionTier → Nat
  | .first => firstConvictionDailyFineCents
  | .subsequent => subsequentConvictionDailyFineCents

def s23MaxFineCents (tier : ConvictionTier) (continuingDays : Nat) : Nat :=
  udBaseFineCents tier + s23DailyFineRateCents tier * continuingDays

def directUdMaxFineCents (tier : ConvictionTier) : Nat :=
  udBaseFineCents tier

def regulatedAreaEffective (offenceDate : YMD) : Bool :=
  decide (offenceDate.toKey ≥ reform2023Cutoff.toKey)

def isPreMaterialDateUse (useCommenced : YMD) : Bool :=
  decide (useCommenced.toKey < regulatedAreaMaterialDate.toKey)

def effectiveVerificationTier (inScope holidayComplete : Bool) : VerificationTier :=
  if inScope && holidayComplete then .tier3Lean4Proved else .tier1OfficialVectors

/-! ## Universal Statutory Invariants (`general_property` Theorems) -/

/-- Theorem 1: Post-2023-09-01 s. 8(4)/(5) base submission period is 5 months (2 + 5 = 7 months total). -/
theorem ozp_post_2023_base_is_5m_and_7m_total (d : YMD)
    (hPost : d.toKey ≥ reform2023Cutoff.toKey) :
    ozpBaseSubmissionMonths d false = 5 ∧ ozpTotalPlanMakingMonths d false 0 0 = 7 := by
  simp [ozpBaseSubmissionMonths, ozpTotalPlanMakingMonths, ozpPostExhibitionMonths,
    ozpExtensionMonthsApplied, sdevExtensionMonths, post2023BaseSubmissionMonths,
    exhibitionMonths, hPost]

/-- Theorem 2: Post-2023-09-01 base submission clock compresses pre-2023 9 months by exactly 4 months to 5 months. -/
theorem ozp_post_2023_strictly_shorter_than_pre_2023 (dPre dPost : YMD) (subPre : Bool)
    (hPreLo : ord25_2004Cutoff.toKey ≤ dPre.toKey)
    (hPreHi : dPre.toKey < reform2023Cutoff.toKey)
    (hPost : reform2023Cutoff.toKey ≤ dPost.toKey) :
    ozpBaseSubmissionMonths dPost false + 4 = ozpBaseSubmissionMonths dPre subPre := by
  have _ := hPreLo
  have hNotPost : ¬ (dPre.toKey ≥ reform2023Cutoff.toKey) := by omega
  cases subPre <;>
    simp [ozpBaseSubmissionMonths, hPost, hNotPost, post2023BaseSubmissionMonths,
      pre2023BaseSubmissionMonths]

/-- Theorem 3: SDEV extensions under s. 8(7)-(8) / s. 29(11)-(12) are exact 2-month tranches capped at 6 months. -/
theorem ozp_sdev_extensions_exact_and_bounded (tranches : Nat) (hLe : tranches ≤ 3) :
    sdevExtensionMonths tranches = 2 * tranches ∧ sdevExtensionMonths tranches ≤ 6 := by
  unfold sdevExtensionMonths sdevExtTrancheMonths
  omega

/-- Theorem 4: Post-2023-09-01 s. 8(4)-(8) window never exceeds 11m post-exhibition (13m total from anchor). -/
theorem ozp_post_2023_max_window_11m_post_13m_total (d : YMD) (tranches : Nat)
    (hPost : reform2023Cutoff.toKey ≤ d.toKey) (hLe : tranches ≤ 3) :
    ozpPostExhibitionMonths d false tranches 0 ≤ 11 ∧
      ozpTotalPlanMakingMonths d false tranches 0 ≤ 13 := by
  simp only [ozpTotalPlanMakingMonths, ozpPostExhibitionMonths, ozpBaseSubmissionMonths,
    ozpExtensionMonthsApplied, sdevExtensionMonths, hPost, ↓reduceIte,
    post2023BaseSubmissionMonths, sdevExtTrancheMonths, exhibitionMonths]
  omega

/-- Theorem 5: s. 29(8)-(12) transitional plans preserve the 9m base while shifting extensions to SDEV (cap 15m). -/
theorem ozp_transitional_s29_preserves_9m_and_sdev_authority (d : YMD) (tranches : Nat)
    (hLo : ord25_2004Cutoff.toKey ≤ d.toKey)
    (hPre : d.toKey < reform2023Cutoff.toKey)
    (hLe : tranches ≤ 3) :
    ozpBaseSubmissionMonths d false = 9 ∧
      ozpExtensionAuthority d false = .secretaryForDevelopment ∧
      ozpPostExhibitionMonths d false tranches 0 ≤ 15 := by
  have _ := hLo
  have hNotPost : ¬ (d.toKey ≥ reform2023Cutoff.toKey) := by omega
  simp only [ozpBaseSubmissionMonths, ozpExtensionAuthority, ozpPostExhibitionMonths,
    ozpExtensionMonthsApplied, sdevExtensionMonths, hNotPost, ↓reduceIte, Bool.false_eq_true,
    pre2023BaseSubmissionMonths, sdevExtTrancheMonths]
  refine ⟨trivial, trivial, ?_⟩
  omega

/-- Theorem 6: Cap. 131 s. 8(2) unconditionally bars s. 8(1)(b) part-plan submission for Cap. 563 s. 25(7) URA plans. -/
theorem ozp_ura_cap563_partial_submission_always_barred (d : YMD) (subPre : Bool) :
    ozpPartialSubmissionPermitted d subPre true = false := by
  simp [ozpPartialSubmissionPermitted]

/-- Theorem 7: Ord. No. 25 of 2023 s. 60 shortens s. 12A(16) consideration clock from 3 months to 2 months. -/
theorem s12a_post_2023_shortens_3m_to_2m (dPre dPost : YMD)
    (hLo : ord25_2004Cutoff.toKey ≤ dPre.toKey)
    (hPre : dPre.toKey < reform2023Cutoff.toKey)
    (hPost : reform2023Cutoff.toKey ≤ dPost.toKey) :
    s12aConsiderationMonths dPre = 3 ∧ s12aConsiderationMonths dPost = 2 := by
  have _ := hLo
  have hNotPost : ¬ (dPre.toKey ≥ reform2023Cutoff.toKey) := by omega
  simp [s12aConsiderationMonths, hNotPost, hPost, s12aPre2023Months, s12aPost2023Months]

/-- Theorem 8: Post-2023-09-01 s. 12A(1)/(25) bars non-owners without written owner/Director of Lands consent. -/
theorem s12a_post_2023_ineligible_non_owner_barred (d : YMD)
    (hPost : reform2023Cutoff.toKey ≤ d.toKey) :
    s12aApplicantEligible d .otherNonOwnerWithoutConsent = false := by
  have hNotPre : ¬ (d.toKey < reform2023Cutoff.toKey) := by omega
  unfold s12aApplicantEligible
  simp only [hNotPre, ↓reduceIte]

/-- Theorem 9: All five statutory categories under s. 12A(25)(a)-(e) are always eligible persons. -/
theorem s12a_all_five_statutory_categories_eligible (d : YMD) (cat : S12aApplicantCategory)
    (hNotOther : cat ≠ .otherNonOwnerWithoutConsent) :
    s12aApplicantEligible d cat = true := by
  cases cat with
  | otherNonOwnerWithoutConsent => exact absurd rfl hNotOther
  | _ =>
    unfold s12aApplicantEligible
    by_cases hPre : d.toKey < reform2023Cutoff.toKey
    · simp only [hPre, ↓reduceIte]
    · simp only [hPre, ↓reduceIte]

/-- Theorem 10: Pre-2023-09-01 s. 12A applications (saved by s. 29(15)) allow any person to apply. -/
theorem s12a_pre_2023_any_person_eligible (d : YMD) (cat : S12aApplicantCategory)
    (hPre : d.toKey < reform2023Cutoff.toKey) :
    s12aApplicantEligible d cat = true := by
  unfold s12aApplicantEligible
  simp only [hPre, ↓reduceIte]

/-- Theorem 11: Post-2023-09-01 s. 17(1A)-(1B) mandates refusal of a review application without grounds. -/
theorem s17_post_2023_no_grounds_mandatory_refusal (d : YMD)
    (hPost : reform2023Cutoff.toKey ≤ d.toKey) :
    s17MandatoryRefusalNoGrounds d false = true ∧ s17MandatoryRefusalNoGrounds d true = false := by
  have hDec : decide (d.toKey ≥ reform2023Cutoff.toKey) = true := decide_eq_true hPost
  simp [s17MandatoryRefusalNoGrounds, hDec]

/-- Theorem 12: s. 17(1) 21-day review window is strictly shorter than s. 17B(1) 60-day appeal window, and Cap. 1 s. 71(1)(b) rollover never regresses. -/
theorem s17_21d_strictly_shorter_than_s17b_60d_and_rollover_non_regressing
    (hols weath : List Nat) (rawDay : Nat) :
    rawDay + s17ReviewApplyDays < rawDay + s17bAppealDays ∧
      rawDay ≤ rolloverOpenDayNum hols weath rawDay := by
  refine ⟨by unfold s17ReviewApplyDays s17bAppealDays; omega, ?_⟩
  unfold rolloverOpenDayNum
  dsimp only
  cases h : rolloverDayNum hols weath (2 * (hols.length + weath.length) + 14) rawDay with
  | none => exact Nat.le_refl rawDay
  | some p =>
    exact (stamping_rollover_non_regressing_and_bounded hols weath
      (2 * (hols.length + weath.length) + 14) rawDay p.1 p.2 h).2.1

/-- Theorem 13: Under s. 23(6)(ii), subsequent-conviction max fine is exactly double first-conviction max fine for all day counts. -/
theorem s23_subsequent_conviction_exactly_doubles_first (days : Nat) :
    s23MaxFineCents .subsequent days = 2 * s23MaxFineCents .first days := by
  simp only [s23MaxFineCents, udBaseFineCents, s23DailyFineRateCents,
    firstConvictionFineCents, firstConvictionDailyFineCents,
    subsequentConvictionFineCents, subsequentConvictionDailyFineCents]
  omega

/-- Theorem 14: s. 23(6) statutory maximum fine is monotone in continuing non-compliance days. -/
theorem s23_max_fine_monotone_in_continuing_days (tier : ConvictionTier) (d1 d2 : Nat)
    (hLe : d1 ≤ d2) :
    s23MaxFineCents tier d1 ≤ s23MaxFineCents tier d2 := by
  cases tier <;>
    simp only [s23MaxFineCents, udBaseFineCents, s23DailyFineRateCents,
      firstConvictionFineCents, firstConvictionDailyFineCents,
      subsequentConvictionFineCents, subsequentConvictionDailyFineCents] <;>
    omega

/-- Theorem 15: With zero continuing non-compliance days, s. 23(6) max fine equals the base fine. -/
theorem s23_zero_continuing_days_equals_base_fine (tier : ConvictionTier) :
    s23MaxFineCents tier 0 = udBaseFineCents tier := by
  cases tier <;> simp [s23MaxFineCents]

/-- Theorem 16: Direct unauthorized development offences (ss. 20(8), 21(2), 21F(2)) carry no daily fine and never exceed s. 23(6). -/
theorem direct_ud_offences_never_add_daily_fine (tier : ConvictionTier) (days : Nat) :
    directUdMaxFineCents tier = udBaseFineCents tier ∧
      directUdMaxFineCents tier ≤ s23MaxFineCents tier days := by
  refine ⟨rfl, ?_⟩
  unfold directUdMaxFineCents s23MaxFineCents
  exact Nat.le_add_right _ _

/-- Theorem 17: Regulated-area enforcement (ss. 21A-21F) is inactive before 2023-09-01 and yields zero fine. -/
theorem regulated_area_pre_2023_offence_always_zero_fine
    (offDate : YMD) (tier : ConvictionTier) (days : Nat)
    (hPre : offDate.toKey < reform2023Cutoff.toKey) :
    regulatedAreaEffective offDate = false ∧
      (if regulatedAreaEffective offDate then s23MaxFineCents tier days else 0) = 0 := by
  have hNotPost : ¬ (offDate.toKey ≥ reform2023Cutoff.toKey) := by omega
  have hFalse : regulatedAreaEffective offDate = false := by
    unfold regulatedAreaEffective
    exact decide_eq_false hNotPost
  simp [hFalse]

/-- Theorem 18: Pre-material-date use defence (s. 1A(1), s. 21F(1)(a), s. 23(9)(ba)) holds iff use commenced strictly before 2022-12-09. -/
theorem pre_material_date_use_defence_exact_cutoff (u : YMD) :
    isPreMaterialDateUse u = true ↔ u.toKey < regulatedAreaMaterialDate.toKey := by
  unfold isPreMaterialDateUse
  exact decide_eq_true_iff

/-- Theorem 19: Honest Tier 3 to Tier 1 step-down whenever out of 2005-06-10+ scope or outside pinned holiday years. -/
theorem cap131_holiday_tier_stepdown_honesty (inScope holComplete : Bool)
    (hFail : !(inScope && holComplete) = true) :
    effectiveVerificationTier inScope holComplete = .tier1OfficialVectors := by
  cases inScope <;> cases holComplete <;> simp [effectiveVerificationTier] at hFail ⊢

/-! ## Strict Parsing and JSON Helpers for Differential CLI Parity -/

private def isAsciiDigit (c : Char) : Bool :=
  c.val ≥ 48 && c.val ≤ 57

private def allAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all isAsciiDigit

def parseIsoStrict (s : String) : Option YMD :=
  if s.length != 10 then
    none
  else
    let parts := s.splitOn "-"
    match parts with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
          allAsciiDigits yStr && allAsciiDigits mStr && allAsciiDigits dStr then
        match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
        | some y, some m, some d =>
          let maxD := daysInMonth y m
          if y ≥ minYear && y ≤ maxYear && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxD then
            some { year := y, month := m, day := d }
          else
            none
        | _, _, _ => none
      else
        none
    | _ => none

private def parseOptIso (s : String) (field : String) : Except String (Option YMD) :=
  if s.isEmpty then
    .ok none
  else
    match parseIsoStrict s with
    | some d => .ok (some d)
    | none => .error s!"Invalid strict ISO date for {field}: {s}"

private def parseReqIso (s : String) (field : String) : Except String YMD :=
  match parseIsoStrict s with
  | some d => .ok d
  | none => .error s!"Invalid strict ISO date for {field}: {s}"

private def parseBoolStr (s : String) (default : Bool) (field : String) : Except String Bool :=
  match s with
  | "" => .ok default
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseNatRange (s : String) (default lo hi : Nat) (field : String) : Except String Nat :=
  if s.isEmpty then
    .ok default
  else if !allAsciiDigits s then
    .error s!"Invalid integer for {field}: {s}"
  else
    match String.toNat? s with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"Out-of-range integer for {field}: {s}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseDateCsv (csv : String) (maxItems : Option Nat) (field : String) : Except String (List Nat) :=
  if csv.isEmpty then
    .ok []
  else
    let items := csv.splitOn ","
    match maxItems with
    | some lim =>
      if items.length > lim then
        .error s!"{field} exceeds maxItems {lim}"
      else
        items.mapM (fun raw => do
          let d ← parseReqIso raw field
          pure (toDayNum d))
    | none =>
      items.mapM (fun raw => do
        let d ← parseReqIso raw field
        pure (toDayNum d))

private def parseYearCsv (csv : String) : Except String (List Nat) :=
  if csv.isEmpty then
    .ok []
  else
    (csv.splitOn ",").mapM (fun raw =>
      if !allAsciiDigits raw then
        .error s!"Invalid year: {raw}"
      else
        match String.toNat? raw with
        | some y => .ok y
        | none => .error s!"Invalid year: {raw}")

private def allYearsCovered (checked covered : List Nat) : Bool :=
  checked.all (fun y => covered.contains y)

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

private def jOptDate : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

/-! ## Citations (exact match to facts/cap131_town_planning_s12a_s16_s17.json) -/

private def citePre2005 : String :=
  "Cap. 131 (pre-2005-06-10 Ord. No. 25 of 2004 framework outside verification scope)"
private def citeOzpPre2023 : String :=
  "Cap. 131 ss. 5, 6, 6A, 6C-6D, 7, pre-amended s. 8 & s. 29(6); Cap. 1 s. 71(1)(b)"
private def citeOzpTransitional : String :=
  "Cap. 131 ss. 5, 6-6H, 7, 8(1)-(2) & 29(1), (8)-(12) (Ord. No. 25 of 2023); Cap. 1 s. 71(1)(b)"
private def citeOzpPost2023 : String :=
  "Cap. 131 ss. 5, 6, 6C-6D, 7 & 8(1)-(8) (Ord. No. 25 of 2023 ss. 45-56); Cap. 1 s. 71(1)(b)"
private def citeS12aPre2023 : String :=
  "Cap. 131 pre-amended s. 12A & s. 29(15)-(16); Cap. 1 s. 71(1)(b)"
private def citeS12aPost2023 : String :=
  "Cap. 131 s. 12A(1)-(2), (13)-(16), (24A) & (25) (Ord. No. 25 of 2023 s. 60); Cap. 1 s. 71(1)(b)"
private def citeS16 : String :=
  "Cap. 131 s. 16(2C)-(3), (7A) & s. 29(17) (Ord. No. 25 of 2023 s. 62); Cap. 1 s. 71(1)(b)"
private def citeS16a : String :=
  "Cap. 131 s. 16A(2)-(5) & s. 29(18); Cap. 1 s. 71(1)(b)"
private def citeS17Apply : String :=
  "Cap. 131 s. 17(1)-(1B) & s. 29(19) (Ord. No. 25 of 2023 s. 63); Cap. 1 s. 71(1)(b)"
private def citeS17Hearing : String :=
  "Cap. 131 s. 17(2)-(2J), (8) & s. 29(19) (Ord. No. 25 of 2023 s. 63); Cap. 1 s. 71(1)(b)"
private def citeS17b : String :=
  "Cap. 131 s. 17B(1) & s. 29(22); Cap. 1 s. 71(1)(b)"
private def citeS23 : String :=
  "Cap. 131 ss. 23(1)-(3), (6), (9), 21A & 24(1)/(4) (Ord. No. 25 of 2023 ss. 72, 74)"
private def citeS20_8 : String := "Cap. 131 s. 20(7)-(8)"
private def citeS21_2 : String := "Cap. 131 s. 21(1)-(2)"
private def citeS21f_2 : String := "Cap. 131 ss. 1A(1), 21A-21F (Ord. No. 25 of 2023 ss. 68, 72)"
private def citeS22_8 : String := "Cap. 131 s. 22(7)-(8); Cap. 221 Sch. 8 (Level 6)"
private def citeS17c : String := "Cap. 131 s. 17C; Cap. 221 Sch. 8 (Level 5)"

/-! ## Mode Evaluators for CLI Parity -/

private def evalOzpCli
    (firstStr lastS7Str scopeStr uraStr dpaStr dpaExtStr subPreStr sdevStr ceStr s6cStr actualStr holCsv weathCsv covCsv : String) :
    Except String String := do
  let firstExh ← parseReqIso firstStr "first_exhibition_date"
  let lastS7 ← parseOptIso lastS7Str "last_s7_amendment_exhibition_date"
  if let some s7 := lastS7 then
    if s7.toKey < firstExh.toKey then
      throw "last_s7_amendment_exhibition_date must be >= first_exhibition_date"
  let scope ← match parseSubmissionScope scopeStr with
    | some sc => .ok sc
    | none => .error s!"Invalid submission_scope: {scopeStr}"
  let isUra ← parseBoolStr uraStr false "is_ura_cap563_s25_7_plan"
  let isDpa ← parseBoolStr dpaStr false "is_dpa_plan"
  let dpaExt ← parseNatRange dpaExtStr 0 0 dpaMaxExtMonths "dpa_extension_months"
  if dpaExt > 0 && !isDpa then
    throw "dpa_extension_months requires is_dpa_plan=true"
  let anchorExh := lastS7.getD firstExh
  let subPre ← parseBoolStr subPreStr false "submitted_before_2023_reform"
  if subPre && anchorExh.toKey ≥ reform2023Cutoff.toKey then
    throw "submitted_before_2023_reform cannot be true when first_exhibition_date or last_s7_amendment_exhibition_date >= 2023-09-01"
  let sdevTr ← parseNatRange sdevStr 0 0 sdevMaxExtTranches "sdev_extension_tranches"
  let ceExt ← parseNatRange ceStr 0 0 pre2023CeMaxExtMonths "ce_extension_months"
  if subPre && sdevTr > 0 then
    throw "sdev_extension_tranches cannot be > 0 when submitted_before_2023_reform=true"
  if !subPre && ceExt > 0 then
    throw "ce_extension_months is only allowed when submitted_before_2023_reform=true"
  let rawExhExp := addMonthsClamped anchorExh exhibitionMonths
  let s6cStart ← parseOptIso s6cStr "s6c_proposed_amendment_inspection_start_date"
  if let some sc := s6cStart then
    if sc.toKey < rawExhExp.toKey then
      throw "s6c_proposed_amendment_inspection_start_date must be >= raw exhibition expiry date"
    if subPre && sc.toKey ≥ reform2023Cutoff.toKey then
      throw "s6c_proposed_amendment_inspection_start_date must be < 2023-09-01 when submitted_before_2023_reform=true"
  let actualSub ← parseOptIso actualStr "actual_submission_date"
  if let some act := actualSub then
    if act.toKey < anchorExh.toKey then
      throw "actual_submission_date must be >= anchor exhibition date"
    if subPre && act.toKey ≥ reform2023Cutoff.toKey then
      throw "actual_submission_date must be < 2023-09-01 when submitted_before_2023_reform=true"
    if !subPre && act.toKey < reform2023Cutoff.toKey then
      throw "actual_submission_date < 2023-09-01 requires submitted_before_2023_reform=true under Cap. 131 s. 29(6)"
  let holDays ← parseDateCsv holCsv none "holidays"
  let weathDays ← parseDateCsv weathCsv (some maxWeatherDates) "severe_weather_dates"
  let covYears ← parseYearCsv covCsv

  if firstExh.toKey < ord25_2004Cutoff.toKey then
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "ozp_plan_making"),
      ("verification_tier", jStr tierStepDown),
      ("regime_applied", jStr "pre_2005_ord25_2004_out_of_scope"),
      ("in_scope", jBool false),
      ("first_exhibition_date", jStr firstExh.toISO),
      ("last_s7_amendment_exhibition_date", jOptDate lastS7),
      ("anchor_exhibition_date", jStr anchorExh.toISO),
      ("exhibition_months", jNat exhibitionMonths),
      ("raw_exhibition_expiry_date", "null"),
      ("effective_s6_representation_deadline", "null"),
      ("s6_representation_rollover_applied", "null"),
      ("s6a_comment_stage_applies", "null"),
      ("s6_3a_compensation_filter_applies", "null"),
      ("submission_scope", jStr scope.toSlug),
      ("is_ura_cap563_s25_7_plan", jBool isUra),
      ("partial_submission_permitted", "null"),
      ("partial_submission_valid", "null"),
      ("scope_bar_reason", "null"),
      ("base_submission_months", "null"),
      ("extension_authority", "null"),
      ("extension_months_applied", "null"),
      ("max_extension_months", "null"),
      ("total_post_exhibition_months", "null"),
      ("total_plan_making_months_from_anchor", "null"),
      ("raw_submission_deadline", "null"),
      ("effective_submission_deadline", "null"),
      ("submission_rollover_applied", "null"),
      ("actual_submission_date", jOptDate actualSub),
      ("submission_timely", "null"),
      ("days_remaining_to_submit", "null"),
      ("days_overdue_to_submit", "null"),
      ("s6c_proposed_amendment_inspection_start_date", jOptDate s6cStart),
      ("raw_s6d_further_rep_deadline", "null"),
      ("effective_s6d_further_rep_deadline", "null"),
      ("s6d_rollover_applied", "null"),
      ("is_dpa_plan", jBool isDpa),
      ("dpa_extension_months", jNat dpaExt),
      ("dpa_base_expiry_date", "null"),
      ("dpa_effective_expiry_date", "null"),
      ("statutory_citation", jStr citePre2005),
      ("lean_theorems", jStrList [])
    ]

  let effS6 := rolloverOpenDay holDays weathDays rawExhExp
  let isPost := firstExh.toKey ≥ reform2023Cutoff.toKey
  let regime :=
    if isPost then "post_2023_reform_s8_5m_plus_sdev_2_2_2m"
    else if subPre then "pre_2023_s8_ce_9m_plus_6m"
    else "transitional_2023_s29_9m_plus_sdev_2_2_2m"
  let baseM := ozpBaseSubmissionMonths firstExh subPre
  let extAuth := ozpExtensionAuthority firstExh subPre
  let extM := ozpExtensionMonthsApplied firstExh subPre sdevTr ceExt
  let maxExtM := if !isPost && subPre then pre2023CeMaxExtMonths else sdevMaxExtTranches * sdevExtTrancheMonths
  let partialPermitted := ozpPartialSubmissionPermitted firstExh subPre isUra
  let s6aApplies := !isPost
  let s6_3aApplies := isPost
  let citation :=
    if isPost then citeOzpPost2023
    else if subPre then citeOzpPre2023
    else citeOzpTransitional

  let (partialValid, scopeBarReason) : Bool × Option String :=
    match scope with
    | .wholePlan => (true, none)
    | .partialPlan =>
      if partialPermitted then (true, none)
      else if subPre then (false, some "pre_2023_no_partial_submission")
      else (false, some "cap563_s25_7_ura_plan_excluded_s8_2")

  let totalPostM := ozpPostExhibitionMonths firstExh subPre sdevTr ceExt
  let totalFromAnchorM := ozpTotalPlanMakingMonths firstExh subPre sdevTr ceExt
  let rawSub := addMonthsClamped rawExhExp totalPostM
  let effSub := rolloverOpenDay holDays weathDays rawSub

  let (subTimely, daysRem, daysOver) : Option Bool × Option Nat × Option Nat :=
    match actualSub with
    | none => (none, none, none)
    | some act =>
      let actNum := toDayNum act
      let effNum := toDayNum effSub
      if actNum ≤ effNum then
        (some true, some (effNum - actNum), some 0)
      else
        (some false, some 0, some (actNum - effNum))

  let (rawS6d, effS6d, s6dRoll) : Option YMD × Option YMD × Option Bool :=
    match s6cStart with
    | none => (none, none, none)
    | some sc =>
      let r := addDays sc s6dFurtherRepDays
      let e := rolloverOpenDay holDays weathDays r
      (some r, some e, some (e.toKey > r.toKey))

  let (dpaBaseExp, dpaEffExp) : Option YMD × Option YMD :=
    if isDpa then
      (some (addMonthsClamped firstExh dpaBaseEffectiveMonths),
       some (addMonthsClamped firstExh (dpaBaseEffectiveMonths + dpaExt)))
    else
      (none, none)

  let baseYears := [rawExhExp.year, effS6.year, rawSub.year, effSub.year]
  let checkedYears :=
    match rawS6d, effS6d with
    | some r, some e => baseYears ++ [r.year, e.year]
    | _, _ => baseYears
  let holComplete := allYearsCovered checkedYears covYears
  let tierStr := if holComplete then tierProved else tierStepDown
  let thms := if holComplete then ozpTheorems else []

  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("mode", jStr "ozp_plan_making"),
    ("verification_tier", jStr tierStr),
    ("regime_applied", jStr regime),
    ("in_scope", jBool true),
    ("first_exhibition_date", jStr firstExh.toISO),
    ("last_s7_amendment_exhibition_date", jOptDate lastS7),
    ("anchor_exhibition_date", jStr anchorExh.toISO),
    ("exhibition_months", jNat exhibitionMonths),
    ("raw_exhibition_expiry_date", jStr rawExhExp.toISO),
    ("effective_s6_representation_deadline", jStr effS6.toISO),
    ("s6_representation_rollover_applied", jBool (effS6.toKey > rawExhExp.toKey)),
    ("s6a_comment_stage_applies", jBool s6aApplies),
    ("s6_3a_compensation_filter_applies", jBool s6_3aApplies),
    ("submission_scope", jStr scope.toSlug),
    ("is_ura_cap563_s25_7_plan", jBool isUra),
    ("partial_submission_permitted", jBool partialPermitted),
    ("partial_submission_valid", jBool partialValid),
    ("scope_bar_reason", jOptStr scopeBarReason),
    ("base_submission_months", jNat baseM),
    ("extension_authority", jStr extAuth.toSlug),
    ("extension_months_applied", jNat extM),
    ("max_extension_months", jNat maxExtM),
    ("total_post_exhibition_months", jNat totalPostM),
    ("total_plan_making_months_from_anchor", jNat totalFromAnchorM),
    ("raw_submission_deadline", jStr rawSub.toISO),
    ("effective_submission_deadline", jStr effSub.toISO),
    ("submission_rollover_applied", jBool (effSub.toKey > rawSub.toKey)),
    ("actual_submission_date", jOptDate actualSub),
    ("submission_timely", jOptBool subTimely),
    ("days_remaining_to_submit", jOptNat daysRem),
    ("days_overdue_to_submit", jOptNat daysOver),
    ("s6c_proposed_amendment_inspection_start_date", jOptDate s6cStart),
    ("raw_s6d_further_rep_deadline", jOptDate rawS6d),
    ("effective_s6d_further_rep_deadline", jOptDate effS6d),
    ("s6d_rollover_applied", jOptBool s6dRoll),
    ("is_dpa_plan", jBool isDpa),
    ("dpa_extension_months", jNat dpaExt),
    ("dpa_base_expiry_date", jOptDate dpaBaseExp),
    ("dpa_effective_expiry_date", jOptDate dpaEffExp),
    ("statutory_citation", jStr citation),
    ("lean_theorems", jStrList thms)
  ]

private def evalAppCli
    (procStr anchorStr actionStr catStr overlapStr fiDateStr fiExemptStr fiInPeriodStr underDateStr underTypeStr groundsStr noticeStr holCsv weathCsv covCsv : String) :
    Except String String := do
  let proc ← match parseProcedure procStr with
    | some p => .ok p
    | none => .error s!"Invalid procedure: {procStr}"
  let anchor ← parseReqIso anchorStr "anchor_date"
  let action ← parseOptIso actionStr "action_date"
  if let some act := action then
    if act.toKey < anchor.toKey then
      throw "action_date must be >= anchor_date"

  let (appCat, overlapsDraft) : Option S12aApplicantCategory × Option Bool ←
    if proc == .s12aPlanAmendment then do
      let c ← match parseS12aCategory catStr with
        | some v => .ok v
        | none => .error s!"Invalid applicant_category: {catStr}"
      let ov ← parseBoolStr overlapStr false "overlaps_relevant_draft_plan_amendment"
      pure (some c, some ov)
    else do
      if !catStr.isEmpty || !overlapStr.isEmpty then
        throw "applicant_category/overlaps_relevant_draft_plan_amendment only allowed for s12a_plan_amendment"
      pure (none, none)

  let fiAllowed := proc == .s12aPlanAmendment || proc == .s16PlanningPermission || proc == .s17ReviewHearing
  if !fiAllowed && (!fiDateStr.isEmpty || !fiExemptStr.isEmpty || !fiInPeriodStr.isEmpty) then
    throw s!"Further information fields not allowed for procedure={proc.toSlug}"
  if fiDateStr.isEmpty && (!fiExemptStr.isEmpty || !fiInPeriodStr.isEmpty) then
    throw "further_info_exempted/further_info_within_specified_period require further_info_received_date"

  let fiDate ← parseOptIso fiDateStr "further_info_received_date"
  if let some fd := fiDate then
    if fd.toKey < anchor.toKey then
      throw "further_info_received_date must be >= anchor_date"
    if let some act := action then
      if fd.toKey > act.toKey then
        throw "further_info_received_date must be <= action_date"
  let fiExempt ← parseBoolStr fiExemptStr false "further_info_exempted"
  let fiInPeriod ← parseBoolStr fiInPeriodStr true "further_info_within_specified_period"

  let s17Proc := proc == .s17ReviewApply || proc == .s17ReviewHearing
  if !s17Proc && (!underDateStr.isEmpty || !underTypeStr.isEmpty) then
    throw s!"underlying_application fields not allowed for procedure={proc.toSlug}"
  let underDate ← parseOptIso underDateStr "underlying_application_date"
  if let some ud := underDate then
    if ud.toKey > anchor.toKey then
      throw "underlying_application_date must be <= anchor_date"
  let underType ← match underTypeStr with
    | "" | "s16" => .ok "s16"
    | "s16a" => .ok "s16a"
    | _ => .error s!"Invalid underlying_application_type: {underTypeStr}"

  let groundsAllowed := proc == .s17ReviewApply || proc == .s17bAppeal
  if !groundsAllowed && !groundsStr.isEmpty then
    throw s!"grounds_set_out not allowed for procedure={proc.toSlug}"
  let groundsOpt : Option Bool ←
    if groundsAllowed then do
      let g ← parseBoolStr groundsStr true "grounds_set_out"
      pure (some g)
    else
      pure none

  if proc != .s17ReviewHearing && !noticeStr.isEmpty then
    throw "hearing_notice_given_date only allowed for s17_review_hearing"
  let noticeGiven ← parseOptIso noticeStr "hearing_notice_given_date"
  if let some ng := noticeGiven then
    match action with
    | none => throw "hearing_notice_given_date requires action_date"
    | some act =>
      if ng.toKey > act.toKey then
        throw "hearing_notice_given_date must be <= action_date"

  let holDays ← parseDateCsv holCsv none "holidays"
  let weathDays ← parseDateCsv weathCsv (some maxWeatherDates) "severe_weather_dates"
  let covYears ← parseYearCsv covCsv

  let governing := underDate.getD anchor
  if anchor.toKey < ord25_2004Cutoff.toKey || governing.toKey < ord25_2004Cutoff.toKey then
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "application_review_appeal"),
      ("procedure", jStr proc.toSlug),
      ("verification_tier", jStr tierStepDown),
      ("regime_applied", jStr "pre_2005_ord25_2004_out_of_scope"),
      ("in_scope", jBool false),
      ("anchor_date", jStr anchor.toISO),
      ("governing_cutoff_date", jStr governing.toISO),
      ("effective_clock_anchor_date", "null"),
      ("further_info_received_date", jOptDate fiDate),
      ("further_info_accepted", "null"),
      ("further_info_clock_reset_applied", jBool false),
      ("fi_specified_period_bar_applies", "null"),
      ("statutory_period_unit", "null"),
      ("statutory_period_value", "null"),
      ("public_comment_days", "null"),
      ("applicant_category", jOptStr (appCat.map S12aApplicantCategory.toSlug)),
      ("eligible_person_restriction_applies", "null"),
      ("applicant_eligible", "null"),
      ("overlaps_relevant_draft_plan_amendment", jOptBool overlapsDraft),
      ("grounds_set_out", jOptBool groundsOpt),
      ("mandatory_refusal_no_grounds", "null"),
      ("application_admissible", "null"),
      ("bar_reason", "null"),
      ("raw_deadline_date", "null"),
      ("effective_deadline_date", "null"),
      ("rollover_applied", "null"),
      ("action_date", jOptDate action),
      ("action_timely", "null"),
      ("days_remaining", "null"),
      ("days_overdue", "null"),
      ("hearing_notice_given_date", jOptDate noticeGiven),
      ("hearing_notice_days_given", "null"),
      ("hearing_notice_14d_compliant", "null"),
      ("statutory_citation", jStr citePre2005),
      ("lean_theorems", jStrList [])
    ]

  let post2023 := governing.toKey ≥ reform2023Cutoff.toKey
  let regime := if post2023 then "post_2023_reform_cap131" else "pre_2023_pre_amended_cap131"
  let fiBarApplies : Option Bool := if fiAllowed then some post2023 else none
  let (fiAccepted, fiReset, effAnchor) : Option Bool × Bool × YMD :=
    if fiAllowed then
      match fiDate with
      | none => (none, false, anchor)
      | some fd =>
        let acc := (!post2023) || fiInPeriod
        if acc && !fiExempt then (some acc, true, fd) else (some acc, false, anchor)
    else
      (none, false, anchor)

  let (periodUnit, periodVal, pubDays, eligRestr, appElig, mandRef, admissible, barReason, rawDl, citation) :
      String × Nat × Nat × Option Bool × Option Bool × Option Bool × Bool × Option String × YMD × String :=
    match proc with
    | .s12aPlanAmendment =>
      let m := s12aConsiderationMonths governing
      let pub := if post2023 then 0 else publicCommentDaysCfg
      let cat := appCat.getD .otherNonOwnerWithoutConsent
      let elig := s12aApplicantEligible governing cat
      let ov := overlapsDraft.getD false
      let (adm, bar) :=
        if !elig then (false, some "ineligible_applicant_s12a_1_25")
        else if ov then (false, some "overlaps_relevant_draft_plan_s12a_2")
        else (true, none)
      let c := if post2023 then citeS12aPost2023 else citeS12aPre2023
      ("months", m, pub, some post2023, some elig, none, adm, bar, addMonthsClamped effAnchor m, c)
    | .s16PlanningPermission =>
      ("months", s16Months, publicCommentDaysCfg, none, none, none, true, none, addMonthsClamped effAnchor s16Months, citeS16)
    | .s16aClassBAmendment =>
      ("months", s16aMonths, 0, none, none, none, true, none, addMonthsClamped effAnchor s16aMonths, citeS16a)
    | .s17ReviewApply =>
      let g := groundsOpt.getD true
      let mr := s17MandatoryRefusalNoGrounds governing g
      let (adm, bar) := if mr then (false, some "missing_review_grounds_s17_1b") else (true, none)
      ("days", s17ReviewApplyDays, 0, none, none, some mr, adm, bar, addDays effAnchor s17ReviewApplyDays, citeS17Apply)
    | .s17ReviewHearing =>
      let pub := if underType == "s16" then publicCommentDaysCfg else 0
      ("months", s17ReviewHearingMonths, pub, none, none, none, true, none, addMonthsClamped effAnchor s17ReviewHearingMonths, citeS17Hearing)
    | .s17bAppeal =>
      let g := groundsOpt.getD true
      let (adm, bar) := if !g then (false, some "missing_appeal_grounds_s17b_1") else (true, none)
      ("days", s17bAppealDays, 0, none, none, none, adm, bar, addDays effAnchor s17bAppealDays, citeS17b)

  let effDl := rolloverOpenDay holDays weathDays rawDl
  let (actTimely, daysRem, daysOver) : Option Bool × Option Nat × Option Nat :=
    match action with
    | none => (none, none, none)
    | some act =>
      let actNum := toDayNum act
      let effNum := toDayNum effDl
      if actNum ≤ effNum then
        (some true, some (effNum - actNum), some 0)
      else
        (some false, some 0, some (actNum - effNum))

  let (noticeDays, noticeOk) : Option Nat × Option Bool :=
    match noticeGiven, action with
    | some ng, some act =>
      let d := toDayNum act - toDayNum ng
      (some d, some (d ≥ s17HearingNoticeDays))
    | _, _ => (none, none)

  let holComplete := allYearsCovered [rawDl.year, effDl.year] covYears
  let tierStr := if holComplete then tierProved else tierStepDown
  let thms := if holComplete then appTheorems else []

  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("mode", jStr "application_review_appeal"),
    ("procedure", jStr proc.toSlug),
    ("verification_tier", jStr tierStr),
    ("regime_applied", jStr regime),
    ("in_scope", jBool true),
    ("anchor_date", jStr anchor.toISO),
    ("governing_cutoff_date", jStr governing.toISO),
    ("effective_clock_anchor_date", jStr effAnchor.toISO),
    ("further_info_received_date", jOptDate fiDate),
    ("further_info_accepted", jOptBool fiAccepted),
    ("further_info_clock_reset_applied", jBool fiReset),
    ("fi_specified_period_bar_applies", jOptBool fiBarApplies),
    ("statutory_period_unit", jStr periodUnit),
    ("statutory_period_value", jNat periodVal),
    ("public_comment_days", jNat pubDays),
    ("applicant_category", jOptStr (appCat.map S12aApplicantCategory.toSlug)),
    ("eligible_person_restriction_applies", jOptBool eligRestr),
    ("applicant_eligible", jOptBool appElig),
    ("overlaps_relevant_draft_plan_amendment", jOptBool overlapsDraft),
    ("grounds_set_out", jOptBool groundsOpt),
    ("mandatory_refusal_no_grounds", jOptBool mandRef),
    ("application_admissible", jBool admissible),
    ("bar_reason", jOptStr barReason),
    ("raw_deadline_date", jStr rawDl.toISO),
    ("effective_deadline_date", jStr effDl.toISO),
    ("rollover_applied", jBool (effDl.toKey > rawDl.toKey)),
    ("action_date", jOptDate action),
    ("action_timely", jOptBool actTimely),
    ("days_remaining", jOptNat daysRem),
    ("days_overdue", jOptNat daysOver),
    ("hearing_notice_given_date", jOptDate noticeGiven),
    ("hearing_notice_days_given", jOptNat noticeDays),
    ("hearing_notice_14d_compliant", jOptBool noticeOk),
    ("statutory_citation", jStr citation),
    ("lean_theorems", jStrList thms)
  ]

private def evalEnfCli
    (offDateStr kindStr areaStr tierStr contDaysStr ncdStr ccdStr servedStr s24Str useStr holCsv weathCsv covCsv : String) :
    Except String String := do
  let kind ← match parseOffenceKind kindStr with
    | some k => .ok k
    | none => .error s!"Invalid offence_kind: {kindStr}"
  let isS23 := kind.isS23
  let isFlat := kind == .s22_8InfoNoticeOffence || kind == .s17cAppealBoardContempt

  if !isS23 && (!areaStr.isEmpty || !contDaysStr.isEmpty || !ncdStr.isEmpty || !ccdStr.isEmpty) then
    throw "area_kind/continuing_non_compliance_days/notice_compliance_date/compliance_or_charge_date only allowed for s23_*"
  if isFlat && !tierStr.isEmpty then
    throw s!"conviction_tier not allowed for offence_kind={kind.toSlug}"
  if !isFlat && tierStr.isEmpty then
    throw s!"Missing required conviction_tier for offence_kind={kind.toSlug}"
  if kind != .s23ReinstatementNotice && (!servedStr.isEmpty || !s24Str.isEmpty) then
    throw "notice_served_date/s24_review_applied only allowed for s23_reinstatement_notice"
  if servedStr.isEmpty && !weathCsv.isEmpty then
    throw "severe_weather_dates in enforcement_fines requires notice_served_date"
  if ncdStr.isEmpty != ccdStr.isEmpty then
    throw "notice_compliance_date and compliance_or_charge_date must be supplied together"
  if !ncdStr.isEmpty && !contDaysStr.isEmpty then
    throw "continuing_non_compliance_days cannot be combined with notice_compliance_date/compliance_or_charge_date"

  let offDate ← parseReqIso offDateStr "offence_date"
  let areaOpt : Option AreaKind ←
    if isS23 then
      match parseAreaKind areaStr with
      | some a => .ok (some a)
      | none => .error s!"Invalid area_kind: {areaStr}"
    else
      .ok none

  let isRegCtx := (kind == .s21f_2RegulatedAreaUd) || (isS23 && areaOpt == some .regulatedAreaNt)
  if !useStr.isEmpty && !isRegCtx then
    throw "use_commenced_date only allowed for s21f_2_regulated_area_ud or s23_* in regulated_area_nt"
  let useCommenced ← parseOptIso useStr "use_commenced_date"
  if let some u := useCommenced then
    if u.toKey > offDate.toKey then
      throw "use_commenced_date must be <= offence_date"

  let tierOpt : Option ConvictionTier ←
    if isFlat then
      .ok none
    else
      match parseConvictionTier tierStr with
      | some t => .ok (some t)
      | none => .error s!"Invalid conviction_tier: {tierStr}"

  let noticeServed ← parseOptIso servedStr "notice_served_date"
  let s24Applied ← parseBoolStr s24Str false "s24_review_applied"

  let (noticeComp, compOrCharge, contDays, noticeBreached) :
      Option YMD × Option YMD × Nat × Option Bool ←
    if isS23 then
      if !ncdStr.isEmpty then do
        let ncd ← parseReqIso ncdStr "notice_compliance_date"
        let ccd ← parseReqIso ccdStr "compliance_or_charge_date"
        if let some srv := noticeServed then
          if ncd.toKey < srv.toKey then
            throw "notice_compliance_date must be >= notice_served_date"
          if ccd.toKey < srv.toKey then
            throw "compliance_or_charge_date must be >= notice_served_date"
        if ccd.toKey > ncd.toKey then
          let d := toDayNum ccd - toDayNum ncd
          if d > maxContinuingDays then
            throw s!"Derived continuing non-compliance days exceeds maximum {maxContinuingDays}"
          pure (some ncd, some ccd, d, some true)
        else
          pure (some ncd, some ccd, 0, some false)
      else do
        let d ← parseNatRange contDaysStr 0 0 maxContinuingDays "continuing_non_compliance_days"
        pure (none, none, d, some true)
    else
      pure (none, none, 0, none)

  let holDays ← parseDateCsv holCsv none "holidays"
  let weathDays ← parseDateCsv weathCsv (some maxWeatherDates) "severe_weather_dates"
  let covYears ← parseYearCsv covCsv
  let earliestEnfDate : YMD :=
    let d1 := match noticeServed with
      | some s => if s.toKey < offDate.toKey then s else offDate
      | none => offDate
    let d2 := match noticeComp with
      | some c => if c.toKey < d1.toKey then c else d1
      | none => d1
    match compOrCharge with
    | some cc => if cc.toKey < d2.toKey then cc else d2
    | none => d2
  let regInForce := regulatedAreaEffective earliestEnfDate

  if earliestEnfDate.toKey < ord25_2004Cutoff.toKey then
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "enforcement_fines"),
      ("offence_kind", jStr kind.toSlug),
      ("verification_tier", jStr tierStepDown),
      ("regime_applied", jStr "pre_2005_ord25_2004_out_of_scope"),
      ("in_scope", jBool false),
      ("offence_date", jStr offDate.toISO),
      ("area_kind", jOptStr (areaOpt.map AreaKind.toSlug)),
      ("regulated_area_regime_in_force", jBool false),
      ("conviction_tier", jOptStr (tierOpt.map ConvictionTier.toSlug)),
      ("enforcement_applicable", "null"),
      ("inapplicability_reason", "null"),
      ("use_commenced_date", jOptDate useCommenced),
      ("pre_material_date_use_defence", "null"),
      ("notice_served_date", jOptDate noticeServed),
      ("s23_3_earliest_valid_compliance_date", "null"),
      ("notice_compliance_date", jOptDate noticeComp),
      ("compliance_or_charge_date", jOptDate compOrCharge),
      ("reinstatement_notice_period_valid", "null"),
      ("s24_1_review_raw_deadline", "null"),
      ("s24_1_review_effective_deadline", "null"),
      ("s24_1_review_rollover_applied", "null"),
      ("notice_suspended_under_s24_4", jBool s24Applied),
      ("notice_breached", jOptBool noticeBreached),
      ("daily_fine_applicable", jBool isS23),
      ("continuing_non_compliance_days", jNat contDays),
      ("base_fine_cents", "null"),
      ("daily_fine_rate_cents", "null"),
      ("daily_fine_total_cents", "null"),
      ("max_total_fine_cents", "null"),
      ("statutory_citation", jStr citePre2005),
      ("lean_theorems", jStrList [])
    ]

  let regime :=
    if regInForce then "post_2023_dpa_and_regulated_area_enforcement"
    else "pre_2023_dpa_enforcement"
  let preMatDef : Option Bool :=
    if isRegCtx then useCommenced.map isPreMaterialDateUse else none

  let (s23_3Earliest, reinValid, s24Raw, s24Eff, s24Roll, usesHol) :
      Option YMD × Option Bool × Option YMD × Option YMD × Option Bool × Bool :=
    match noticeServed with
    | none => (none, none, none, none, none, false)
    | some srv =>
      let ear := addDays srv s23_3ReinstatementMinDays
      let rv := noticeComp.map (fun ncd => decide (ncd.toKey ≥ ear.toKey))
      let r := addDays srv s24_1ReinstatementReviewDays
      let e := rolloverOpenDay holDays weathDays r
      (some ear, rv, some r, some e, some (e.toKey > r.toKey), true)

  let (enfApp, inappReason) : Bool × Option String :=
    if isS23 && areaOpt == some .urbanHkKlnNewKln then
      (false, some "urban_hk_kln_new_kln_excluded_s21a_2_a")
    else if isRegCtx && !regInForce then
      (false, some "regulated_area_not_in_force_pre_2023_09_01")
    else if preMatDef == some true then
      (false, some "pre_material_date_use_defence_s1a_s21f_s23_9_ba")
    else if reinValid == some false then
      (false, some "invalid_reinstatement_notice_under_30_days_s23_3")
    else if s24Applied then
      (false, some "reinstatement_notice_suspended_pending_s24_review")
    else
      (true, none)

  let (baseFine, dailyRate, dailyTotal, maxTotal) : Nat × Nat × Nat × Nat :=
    if !enfApp then
      (0, 0, 0, 0)
    else if kind == .s22_8InfoNoticeOffence then
      (s22_8Level6FineCents, 0, 0, s22_8Level6FineCents)
    else if kind == .s17cAppealBoardContempt then
      (s17cLevel5FineCents, 0, 0, s17cLevel5FineCents)
    else if kind.isDirectUd then
      let b := directUdMaxFineCents (tierOpt.getD .first)
      (b, 0, 0, b)
    else if noticeBreached == some false then
      (0, 0, 0, 0)
    else
      let t := tierOpt.getD .first
      let b := udBaseFineCents t
      let dr := s23DailyFineRateCents t
      let dt := dr * contDays
      (b, dr, dt, s23MaxFineCents t contDays)

  let citation :=
    if isS23 then citeS23
    else match kind with
      | .s20_8FormerDpaOzpUd => citeS20_8
      | .s21_2DpaUd => citeS21_2
      | .s21f_2RegulatedAreaUd => citeS21f_2
      | .s22_8InfoNoticeOffence => citeS22_8
      | _ => citeS17c

  let holComplete :=
    if usesHol then
      match s24Raw, s24Eff with
      | some r, some e => allYearsCovered [r.year, e.year] covYears
      | _, _ => true
    else
      true
  let tierStr := if holComplete then tierProved else tierStepDown
  let thms := if holComplete then enfTheorems else []

  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("mode", jStr "enforcement_fines"),
    ("offence_kind", jStr kind.toSlug),
    ("verification_tier", jStr tierStr),
    ("regime_applied", jStr regime),
    ("in_scope", jBool true),
    ("offence_date", jStr offDate.toISO),
    ("area_kind", jOptStr (areaOpt.map AreaKind.toSlug)),
    ("regulated_area_regime_in_force", jBool regInForce),
    ("conviction_tier", jOptStr (tierOpt.map ConvictionTier.toSlug)),
    ("enforcement_applicable", jBool enfApp),
    ("inapplicability_reason", jOptStr inappReason),
    ("use_commenced_date", jOptDate useCommenced),
    ("pre_material_date_use_defence", jOptBool preMatDef),
    ("notice_served_date", jOptDate noticeServed),
    ("s23_3_earliest_valid_compliance_date", jOptDate s23_3Earliest),
    ("notice_compliance_date", jOptDate noticeComp),
    ("compliance_or_charge_date", jOptDate compOrCharge),
    ("reinstatement_notice_period_valid", jOptBool reinValid),
    ("s24_1_review_raw_deadline", jOptDate s24Raw),
    ("s24_1_review_effective_deadline", jOptDate s24Eff),
    ("s24_1_review_rollover_applied", jOptBool s24Roll),
    ("notice_suspended_under_s24_4", jBool s24Applied),
    ("notice_breached", jOptBool noticeBreached),
    ("daily_fine_applicable", jBool isS23),
    ("continuing_non_compliance_days", jNat contDays),
    ("base_fine_cents", jNat baseFine),
    ("daily_fine_rate_cents", jNat dailyRate),
    ("daily_fine_total_cents", jNat dailyTotal),
    ("max_total_fine_cents", jNat maxTotal),
    ("statutory_citation", jStr citation),
    ("lean_theorems", jStrList thms)
  ]

def runCap131TownPlanningCli (args : List String) : IO UInt32 := do
  let res : Except String String :=
    match args with
    | ["ozp_plan_making", firstStr, lastS7Str, scopeStr, uraStr, dpaStr, dpaExtStr, subPreStr,
       sdevStr, ceStr, s6cStr, actualStr, holCsv, weathCsv, covCsv] =>
      evalOzpCli firstStr lastS7Str scopeStr uraStr dpaStr dpaExtStr subPreStr
        sdevStr ceStr s6cStr actualStr holCsv weathCsv covCsv
    | ["application_review_appeal", procStr, anchorStr, actionStr, catStr, overlapStr, fiDateStr,
       fiExemptStr, fiInPeriodStr, underDateStr, underTypeStr, groundsStr, noticeStr,
       holCsv, weathCsv, covCsv] =>
      evalAppCli procStr anchorStr actionStr catStr overlapStr fiDateStr
        fiExemptStr fiInPeriodStr underDateStr underTypeStr groundsStr noticeStr
        holCsv weathCsv covCsv
    | ["enforcement_fines", offDateStr, kindStr, areaStr, tierStr, contDaysStr, ncdStr, ccdStr,
       servedStr, s24Str, useStr, holCsv, weathCsv, covCsv] =>
      evalEnfCli offDateStr kindStr areaStr tierStr contDaysStr ncdStr ccdStr
        servedStr s24Str useStr holCsv weathCsv covCsv
    | _ =>
      .error "Usage: hk-rules cap131-town-planning <mode> <args...>"
  match res with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap131-town-planning", runCap131TownPlanningCli)
]

end HKRules.Rules.Cap131.TownPlanningReform2023
