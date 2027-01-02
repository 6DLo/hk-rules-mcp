/-
  HKRules.Rules.Cap123.BuildingsMinorWorksPenalties
  Clean-room formalization of Hong Kong Buildings Ordinance (Cap. 123),
  Building (Minor Works) Regulation (Cap. 123N), and Building (Appeal) Regulation (Cap. 123L):
  - Mode 1 (`minor_works_simplified`): Cap. 123 ss. 4A, 9AA, 14(1), 14AA & Cap. 123N ss. 27-36, 58
    (L.N. 51 of 2009; commenced 2010-12-31 via Ord. No. 20 of 2008 / L.N. 118 of 2010 & L.N. 119 of 2010).
    Class I & Class II BOTH require >= 7 calendar days' prior commencement notice (MW01 s. 30;
    MW03 s. 33); Class III requires no prior notice; ALL three classes require 14-day post-completion
    certification (MW02 ss. 31/32, MW04 ss. 34/35, MW05 s. 36) with Cap. 1 s. 71(1)(b) rollover
    and holiday-coverage tier step-down. PBP is mandatory for Class I only; PRC is mandatory for all
    three classes. Separate contravention counts tracked under s. 40(1AB) and Cap. 123N s. 58.
  - Mode 2 (`s40_penalty_ceiling`): Cap. 123 ss. 40(1AA), 40(1BA), 40(1B), 40(1BB), 40(1AB),
    40(2E), 40(2G) and Cap. 123N s. 58 maximum fines, imprisonment, and daily continuing fines,
    with effective-date routing (2004-12-31 Ord. No. 15 of 2004; 2010-12-31 L.N. 118/119 of 2010)
    and honest tier step-down for pre-2004-12-31 historical dates.
  - Mode 3 (`appeal_window_s47`): Cap. 123 ss. 44(1)-(4) & 47 strict non-extendable 21-day Notice
    of Appeal deadline after notification is sent (stay applies only where the decision requires
    works under s. 44(2)(a) and no s. 44(3) emergency notice is served), plus Cap. 123L ss. 4(1),
    11 & 13 Statement of Particulars within 28 days beginning on the date Notice of Appeal is given
    (day 1 inclusive, extendable by Chairman/Tribunal), with Cap. 1 s. 71(1)(b) rollover and
    holiday-coverage tier step-down.

  Exact integer arithmetic; pure Lean 4.36.0 with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap123.BuildingsMinorWorksPenalties

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover
  (toDayNum fromDayNum isSaturdayDay isBlockedDay rolloverDayNum)

/-! ## Statutory Constants & Cutoffs -/

def ruleId : String :=
  "property.cap123.buildings_minor_works_penalties"

def ord15_2004CutoffDate : YMD :=
  { year := 2004, month := 12, day := 31 }

def mwcsCommencementDate : YMD :=
  { year := 2010, month := 12, day := 31 }

def minSupportedYear : Nat := 1900
def maxSupportedYear : Nat := 2100
def maxContinuingDays : Nat := 36500
def maxSopExtensionDays : Nat := 3650
def maxWeatherDates : Nat := 62
def rolloverFuel : Nat := 366

def priorNoticeMinDaysConst : Nat := 7
def completionWindowDaysConst : Nat := 14
def s47AppealDaysConst : Nat := 21
def cap123lSopDaysInclusiveConst : Nat := 28

def level5FineCents : Nat := 5000000
def level6FineCents : Nat := 10000000
def s40_1aaPrincipalFineCents : Nat := 40000000
def s40_1aaDailyFineCents : Nat := 2000000
def s40_1baPrincipalFineCents : Nat := 20000000
def s40_1baDailyFineCents : Nat := 2000000
def s40_Daily5kFineCents : Nat := 500000

def mode1Theorems : List String := [
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_pre_2010_requires_s14_approval",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_class1_and_class2_require_7d_prior_notice",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_class3_no_prior_notice_and_all_classes_14d_completion",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_class1_requires_pbp_and_all_classes_require_prc",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_commencement_notice_timely_iff_7d_lead",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_completion_days_remaining_overdue_partition",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_contravention_count_fine_conservation"
]

def mode2Theorems : List String := [
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_mwcs_offences_inactive_before_2010",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_pre_2004_legacy_steps_down_tier1",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_total_fine_conservation_and_monotone",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_reasonable_excuse_zeros_applicable_not_knowingly",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_1aa_and_1ba_strictly_dominate_1b_and_1bb",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_non_continuing_offences_ignore_continuing_days"
]

def mode3Theorems : List String := [
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_appeal_window_never_extendable",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s44_2_3_suspension_requires_timely_works_and_no_emergency",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_appeal_timely_iff_le_effective_deadline",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_appeal_days_remaining_overdue_partition",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_late_appeal_bars_sop",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.cap123l_s4_sop_inclusive_28d_and_extension_monotone",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_non_holiday_saturday_does_not_roll",
  "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.holiday_coverage_stepdown_honesty"
]

/-! ## Domain Enums -/

inductive MinorWorksClass where
  | classI
  | classII
  | classIII
  deriving Repr, DecidableEq

def MinorWorksClass.toSlug : MinorWorksClass → String
  | .classI => "class_i"
  | .classII => "class_ii"
  | .classIII => "class_iii"

def parseMinorWorksClass (s : String) : Option MinorWorksClass :=
  match s with
  | "class_i" => some .classI
  | "class_ii" => some .classII
  | "class_iii" => some .classIII
  | _ => none

def MinorWorksClass.pbpRequired : MinorWorksClass → Bool
  | .classI => true
  | .classII => false
  | .classIII => false

def MinorWorksClass.pbpRoles : MinorWorksClass → List String
  | .classI => ["AP", "RSE_if_structural", "RGE_if_geotechnical"]
  | .classII => []
  | .classIII => []

def MinorWorksClass.prcRoles : MinorWorksClass → List String
  | .classI => ["RGBC", "RSC_applicable", "RMWC_Co_Class_I"]
  | .classII => ["RGBC", "RSC_applicable", "RMWC_Co_Class_I_or_II"]
  | .classIII => ["RGBC", "RSC_applicable", "RMWC_Co_Class_I_II_or_III", "RMWC_Ind_Class_III"]

def MinorWorksClass.commencementNoticeRequired : MinorWorksClass → Bool
  | .classI => true
  | .classII => true
  | .classIII => false

def MinorWorksClass.priorNoticeMinDays : MinorWorksClass → Nat
  | .classI => priorNoticeMinDaysConst
  | .classII => priorNoticeMinDaysConst
  | .classIII => 0

def MinorWorksClass.commencementForm : MinorWorksClass → Option String
  | .classI => some "MW01"
  | .classII => some "MW03"
  | .classIII => none

def MinorWorksClass.commencementSection : MinorWorksClass → Option String
  | .classI => some "Cap. 123N s. 30"
  | .classII => some "Cap. 123N s. 33"
  | .classIII => none

def MinorWorksClass.completionForm : MinorWorksClass → String
  | .classI => "MW02"
  | .classII => "MW04"
  | .classIII => "MW05"

def MinorWorksClass.completionSection (cls : MinorWorksClass) (isDem : Bool) : String :=
  match cls, isDem with
  | .classI, false => "Cap. 123N s. 31"
  | .classI, true => "Cap. 123N s. 32"
  | .classII, false => "Cap. 123N s. 34"
  | .classII, true => "Cap. 123N s. 35"
  | .classIII, _ => "Cap. 123N s. 36"

inductive OffenceCategory where
  | s40_1aaUbwNoApproval
  | s40_1baS24RemovalOrder
  | s40_1bS26S27aS28Order
  | s40_1bbS24aaMinorWorksOrder
  | s40_1abMwcsFailureToAppoint
  | s40_2eMwcsOutsideRegistration
  | s40_2gMwcsUnregisteredExecution
  | cap123nS58SubmissionDefault
  deriving Repr, DecidableEq

def OffenceCategory.toSlug : OffenceCategory → String
  | .s40_1aaUbwNoApproval => "s40_1aa_ubw_no_approval"
  | .s40_1baS24RemovalOrder => "s40_1ba_s24_removal_order"
  | .s40_1bS26S27aS28Order => "s40_1b_s26_s27a_s28_order"
  | .s40_1bbS24aaMinorWorksOrder => "s40_1bb_s24aa_minor_works_order"
  | .s40_1abMwcsFailureToAppoint => "s40_1ab_mwcs_failure_to_appoint"
  | .s40_2eMwcsOutsideRegistration => "s40_2e_mwcs_outside_registration"
  | .s40_2gMwcsUnregisteredExecution => "s40_2g_mwcs_unregistered_execution"
  | .cap123nS58SubmissionDefault => "cap123n_s58_submission_default"

def parseOffenceCategory (s : String) : Option OffenceCategory :=
  match s with
  | "s40_1aa_ubw_no_approval" => some .s40_1aaUbwNoApproval
  | "s40_1ba_s24_removal_order" => some .s40_1baS24RemovalOrder
  | "s40_1b_s26_s27a_s28_order" => some .s40_1bS26S27aS28Order
  | "s40_1bb_s24aa_minor_works_order" => some .s40_1bbS24aaMinorWorksOrder
  | "s40_1ab_mwcs_failure_to_appoint" => some .s40_1abMwcsFailureToAppoint
  | "s40_2e_mwcs_outside_registration" => some .s40_2eMwcsOutsideRegistration
  | "s40_2g_mwcs_unregistered_execution" => some .s40_2gMwcsUnregisteredExecution
  | "cap123n_s58_submission_default" => some .cap123nS58SubmissionDefault
  | _ => none

def OffenceCategory.isMwcs2010 : OffenceCategory → Bool
  | .s40_1aaUbwNoApproval => false
  | .s40_1baS24RemovalOrder => false
  | .s40_1bS26S27aS28Order => false
  | .s40_1bbS24aaMinorWorksOrder => true
  | .s40_1abMwcsFailureToAppoint => true
  | .s40_2eMwcsOutsideRegistration => true
  | .s40_2gMwcsUnregisteredExecution => true
  | .cap123nS58SubmissionDefault => true

def OffenceCategory.effectiveFrom : OffenceCategory → YMD
  | c => if c.isMwcs2010 then mwcsCommencementDate else ord15_2004CutoffDate

def OffenceCategory.basePrincipalFineCents : OffenceCategory → Nat
  | .s40_1aaUbwNoApproval => s40_1aaPrincipalFineCents
  | .s40_1baS24RemovalOrder => s40_1baPrincipalFineCents
  | .s40_1bS26S27aS28Order => level5FineCents
  | .s40_1bbS24aaMinorWorksOrder => level5FineCents
  | .s40_1abMwcsFailureToAppoint => level6FineCents
  | .s40_2eMwcsOutsideRegistration => level6FineCents
  | .s40_2gMwcsUnregisteredExecution => level6FineCents
  | .cap123nS58SubmissionDefault => level5FineCents

def OffenceCategory.baseDailyFineCents : OffenceCategory → Nat
  | .s40_1aaUbwNoApproval => s40_1aaDailyFineCents
  | .s40_1baS24RemovalOrder => s40_1baDailyFineCents
  | .s40_1bS26S27aS28Order => s40_Daily5kFineCents
  | .s40_1bbS24aaMinorWorksOrder => s40_Daily5kFineCents
  | .s40_1abMwcsFailureToAppoint => 0
  | .s40_2eMwcsOutsideRegistration => s40_Daily5kFineCents
  | .s40_2gMwcsUnregisteredExecution => s40_Daily5kFineCents
  | .cap123nS58SubmissionDefault => 0

def OffenceCategory.baseImprisonmentMonths : OffenceCategory → Nat
  | .s40_1aaUbwNoApproval => 24
  | .s40_1baS24RemovalOrder => 12
  | .s40_1bS26S27aS28Order => 12
  | .s40_1bbS24aaMinorWorksOrder => 3
  | .s40_1abMwcsFailureToAppoint => 0
  | .s40_2eMwcsOutsideRegistration => 6
  | .s40_2gMwcsUnregisteredExecution => 6
  | .cap123nS58SubmissionDefault => 0

def OffenceCategory.hasReasonableExcuseDefence : OffenceCategory → Bool
  | .s40_1aaUbwNoApproval => false
  | .s40_1baS24RemovalOrder => true
  | .s40_1bS26S27aS28Order => true
  | .s40_1bbS24aaMinorWorksOrder => true
  | .s40_1abMwcsFailureToAppoint => false
  | .s40_2eMwcsOutsideRegistration => false
  | .s40_2gMwcsUnregisteredExecution => true
  | .cap123nS58SubmissionDefault => true

def OffenceCategory.statutorySection : OffenceCategory → String
  | .s40_1aaUbwNoApproval => "Cap. 123 ss. 14(1) & 40(1AA)"
  | .s40_1baS24RemovalOrder => "Cap. 123 ss. 24(1) & 40(1BA)"
  | .s40_1bS26S27aS28Order => "Cap. 123 ss. 26(1), 27A, 28(3) & 40(1B); Cap. 221 Sch. 8"
  | .s40_1bbS24aaMinorWorksOrder => "Cap. 123 ss. 24AA(1) & 40(1BB); Cap. 221 Sch. 8"
  | .s40_1abMwcsFailureToAppoint => "Cap. 123 ss. 4A(2), 9AA(2) & 40(1AB); Cap. 221 Sch. 8"
  | .s40_2eMwcsOutsideRegistration => "Cap. 123 s. 40(2E); Cap. 221 Sch. 8"
  | .s40_2gMwcsUnregisteredExecution => "Cap. 123 s. 40(2G); Cap. 221 Sch. 8"
  | .cap123nS58SubmissionDefault => "Cap. 123N ss. 30-36 & 58; Cap. 221 Sch. 8"

/-! ## Cap. 1 s. 71(1)(b) Rollover & Holiday Coverage Helpers -/

def rolloverDay (hol weath : List Nat) (rawDay : Nat) : Nat :=
  match rolloverDayNum hol weath rolloverFuel rawDay with
  | some (effDay, _) => effDay
  | none => rawDay

def insertSortedUnique (x : Nat) : List Nat → List Nat
  | [] => [x]
  | y :: ys =>
    if x < y then x :: y :: ys
    else if x == y then y :: ys
    else y :: insertSortedUnique x ys

def distinctSortedNats (xs : List Nat) : List Nat :=
  xs.foldl (fun acc x => insertSortedUnique x acc) []

def yearsCovered (checked covYears : List Nat) : Bool :=
  checked.all (fun y => covYears.contains y)

def tierForHolidayCoverage (complete : Bool) : VerificationTier :=
  if complete then .tier3Lean4Proved else .tier1OfficialVectors

/-! ## Mode 1: Minor Works Simplified Requirements (`minor_works_simplified`) -/

def boolToNat (b : Bool) : Nat :=
  if b then 1 else 0

structure MinorWorksResult where
  regimeApplied : String
  mwcsInForce : Bool
  s14aaSimplifiedRouteAvailable : Bool
  requiresS14_1PriorApproval : Bool
  pbpRequired : Bool
  prcRequired : Bool
  pbpRolesEligible : List String
  prcRolesEligible : List String
  appointmentCompliant : Option Bool
  commencementNoticeRequired : Bool
  priorNoticeMinDays : Nat
  commencementForm : Option String
  commencementSection : Option String
  latestCommencementNoticeDate : Option YMD
  earliestLawfulCommencementDate : Option YMD
  commencementNoticeTimely : Option Bool
  commencementNoticeDaysBefore : Nat
  commencementNoticeDaysShort : Nat
  completionSubmissionRequired : Bool
  completionSubmissionWindowDays : Nat
  completionForm : Option String
  completionSection : Option String
  rawCompletionDeadline : Option YMD
  effectiveCompletionDeadline : Option YMD
  completionRolloverApplied : Bool
  completionSubmissionTimely : Option Bool
  completionDaysRemaining : Nat
  completionDaysOverdue : Nat
  s40_1abContraventionCount : Nat
  s40_1abAppointmentOffenceRisk : Bool
  s40_1abMaxFineCents : Nat
  s58ContraventionCount : Nat
  s58ProceduralOffenceRisk : Bool
  s58MaxFineCents : Nat
  holidayCoverageYears : Option (List Nat)
  holidayCoverageComplete : Option Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalMinorWorks
    (cls : MinorWorksClass)
    (isDem : Bool)
    (commDate : YMD)
    (pbpAppointed prcAppointed : Bool)
    (commNoticeDate? compDate? compSubDate? : Option YMD)
    (holidays weather covYears : List Nat) : MinorWorksResult :=
  if commDate.toKey < mwcsCommencementDate.toKey then
    {
      regimeApplied := "pre_mwcs_before_2010_12_31"
      mwcsInForce := false
      s14aaSimplifiedRouteAvailable := false
      requiresS14_1PriorApproval := true
      pbpRequired := false
      prcRequired := false
      pbpRolesEligible := []
      prcRolesEligible := []
      appointmentCompliant := none
      commencementNoticeRequired := false
      priorNoticeMinDays := 0
      commencementForm := none
      commencementSection := none
      latestCommencementNoticeDate := none
      earliestLawfulCommencementDate := none
      commencementNoticeTimely := none
      commencementNoticeDaysBefore := 0
      commencementNoticeDaysShort := 0
      completionSubmissionRequired := false
      completionSubmissionWindowDays := 0
      completionForm := none
      completionSection := none
      rawCompletionDeadline := none
      effectiveCompletionDeadline := none
      completionRolloverApplied := false
      completionSubmissionTimely := none
      completionDaysRemaining := 0
      completionDaysOverdue := 0
      s40_1abContraventionCount := 0
      s40_1abAppointmentOffenceRisk := false
      s40_1abMaxFineCents := 0
      s58ContraventionCount := 0
      s58ProceduralOffenceRisk := false
      s58MaxFineCents := 0
      holidayCoverageYears := none
      holidayCoverageComplete := none
      verificationTier := .tier3Lean4Proved
    }
  else
    let pbpReq := cls.pbpRequired
    let s40_1abCount := boolToNat (pbpReq && !pbpAppointed) + boolToNat (!prcAppointed)
    let apptOk := s40_1abCount == 0
    let s40_1abRisk := s40_1abCount > 0
    let s40_1abFine := s40_1abCount * level6FineCents
    let commReq := cls.commencementNoticeRequired
    let priorMin := cls.priorNoticeMinDays
    let commDay := toDayNum commDate
    let latestNotice? := if commReq then some (fromDayNum (commDay - priorMin)) else none
    let (earliestComm?, commTimely?, daysBefore, daysShort) :=
      if commReq then
        match commNoticeDate? with
        | some nDate =>
          let nDay := toDayNum nDate
          let earliest := fromDayNum (nDay + priorMin)
          let timely := decide (nDay + priorMin ≤ commDay)
          let before := if nDay < commDay then commDay - nDay else 0
          let short := if commDay < nDay + priorMin then (nDay + priorMin) - commDay else 0
          (some earliest, some timely, before, short)
        | none => (none, none, 0, 0)
      else
        (none, none, 0, 0)
    let covSorted := distinctSortedNats covYears
    let (rawComp?, effComp?, compRoll, compTimely?, compRem, compOver, holCovYrs?, holCovOk?, tier) :=
      match compDate? with
      | some cDate =>
        let rawDay := toDayNum cDate + completionWindowDaysConst
        let effDay := rolloverDay holidays weather rawDay
        let rawYmd := fromDayNum rawDay
        let effYmd := fromDayNum effDay
        let rolled := decide (rawDay < effDay)
        let covOk := yearsCovered [rawYmd.year, effYmd.year] covSorted
        let vTier := tierForHolidayCoverage covOk
        match compSubDate? with
        | some sDate =>
          let sDay := toDayNum sDate
          let timely := decide (sDay ≤ effDay)
          let rem := if sDay ≤ effDay then effDay - sDay else 0
          let over := if effDay < sDay then sDay - effDay else 0
          (some rawYmd, some effYmd, rolled, some timely, rem, over, some covSorted, some covOk, vTier)
        | none =>
          (some rawYmd, some effYmd, rolled, none, 0, 0, some covSorted, some covOk, vTier)
      | none =>
        (none, none, false, none, 0, 0, none, none, .tier3Lean4Proved)
    let s58Count := boolToNat (commTimely? == some false) + boolToNat (compTimely? == some false)
    let s58Risk := s58Count > 0
    let s58Fine := s58Count * level5FineCents
    {
      regimeApplied := "mwcs_cap123n_in_force"
      mwcsInForce := true
      s14aaSimplifiedRouteAvailable := true
      requiresS14_1PriorApproval := false
      pbpRequired := pbpReq
      prcRequired := true
      pbpRolesEligible := cls.pbpRoles
      prcRolesEligible := cls.prcRoles
      appointmentCompliant := some apptOk
      commencementNoticeRequired := commReq
      priorNoticeMinDays := priorMin
      commencementForm := cls.commencementForm
      commencementSection := cls.commencementSection
      latestCommencementNoticeDate := latestNotice?
      earliestLawfulCommencementDate := earliestComm?
      commencementNoticeTimely := commTimely?
      commencementNoticeDaysBefore := daysBefore
      commencementNoticeDaysShort := daysShort
      completionSubmissionRequired := true
      completionSubmissionWindowDays := completionWindowDaysConst
      completionForm := some cls.completionForm
      completionSection := some (cls.completionSection isDem)
      rawCompletionDeadline := rawComp?
      effectiveCompletionDeadline := effComp?
      completionRolloverApplied := compRoll
      completionSubmissionTimely := compTimely?
      completionDaysRemaining := compRem
      completionDaysOverdue := compOver
      s40_1abContraventionCount := s40_1abCount
      s40_1abAppointmentOffenceRisk := s40_1abRisk
      s40_1abMaxFineCents := s40_1abFine
      s58ContraventionCount := s58Count
      s58ProceduralOffenceRisk := s58Risk
      s58MaxFineCents := s58Fine
      holidayCoverageYears := holCovYrs?
      holidayCoverageComplete := holCovOk?
      verificationTier := tier
    }

/-! ## Mode 1 Universal General-Property Theorems -/

private theorem boolToNat_le_one (b : Bool) : boolToNat b ≤ 1 := by
  cases b <;> decide

theorem mwcs_pre_2010_requires_s14_approval
    (cls : MinorWorksClass) (isDem : Bool) (comm : YMD) (pbp prc : Bool)
    (n? c? s? : Option YMD) (hol weath cov : List Nat)
    (hPre : comm.toKey < mwcsCommencementDate.toKey) :
    let r := evalMinorWorks cls isDem comm pbp prc n? c? s? hol weath cov
    r.mwcsInForce = false ∧
      r.s14aaSimplifiedRouteAvailable = false ∧
      r.requiresS14_1PriorApproval = true ∧
      r.s40_1abContraventionCount = 0 ∧
      r.s40_1abMaxFineCents = 0 ∧
      r.s58ContraventionCount = 0 ∧
      r.s58MaxFineCents = 0 := by
  simp [evalMinorWorks, hPre]

theorem mwcs_class1_and_class2_require_7d_prior_notice
    (cls : MinorWorksClass) (isDem : Bool) (comm : YMD) (pbp prc : Bool)
    (n? c? s? : Option YMD) (hol weath cov : List Nat)
    (hInForce : ¬ comm.toKey < mwcsCommencementDate.toKey)
    (hCls : cls = .classI ∨ cls = .classII) :
    let r := evalMinorWorks cls isDem comm pbp prc n? c? s? hol weath cov
    r.commencementNoticeRequired = true ∧ r.priorNoticeMinDays = 7 := by
  rcases hCls with rfl | rfl <;>
    simp [evalMinorWorks, hInForce, MinorWorksClass.commencementNoticeRequired,
          MinorWorksClass.priorNoticeMinDays, priorNoticeMinDaysConst]

theorem mwcs_class3_no_prior_notice_and_all_classes_14d_completion
    (cls : MinorWorksClass) (isDem : Bool) (comm : YMD) (pbp prc : Bool)
    (n? c? s? : Option YMD) (hol weath cov : List Nat)
    (hInForce : ¬ comm.toKey < mwcsCommencementDate.toKey) :
    let r3 := evalMinorWorks .classIII isDem comm pbp prc n? c? s? hol weath cov
    let rAll := evalMinorWorks cls isDem comm pbp prc n? c? s? hol weath cov
    r3.commencementNoticeRequired = false ∧
      r3.priorNoticeMinDays = 0 ∧
      rAll.completionSubmissionRequired = true ∧
      rAll.completionSubmissionWindowDays = 14 := by
  simp [evalMinorWorks, hInForce, MinorWorksClass.commencementNoticeRequired,
        MinorWorksClass.priorNoticeMinDays, completionWindowDaysConst]

theorem mwcs_class1_requires_pbp_and_all_classes_require_prc
    (cls : MinorWorksClass) (isDem : Bool) (comm : YMD) (pbp : Bool)
    (n? c? s? : Option YMD) (hol weath cov : List Nat)
    (hInForce : ¬ comm.toKey < mwcsCommencementDate.toKey) :
    let rNoPrc := evalMinorWorks cls isDem comm pbp false n? c? s? hol weath cov
    let rCls := evalMinorWorks cls isDem comm pbp true n? c? s? hol weath cov
    let rDual := evalMinorWorks .classI isDem comm false false n? c? s? hol weath cov
    rNoPrc.prcRequired = true ∧
      rNoPrc.s40_1abContraventionCount ≥ 1 ∧
      rCls.pbpRequired = decide (cls = .classI) ∧
      rDual.s40_1abContraventionCount = 2 ∧
      rDual.s40_1abMaxFineCents = 2 * level6FineCents := by
  cases cls <;> cases pbp <;>
    simp [evalMinorWorks, hInForce, MinorWorksClass.pbpRequired, boolToNat, level6FineCents]

theorem mwcs_commencement_notice_timely_iff_7d_lead
    (cls : MinorWorksClass) (isDem : Bool) (comm nDate : YMD) (pbp prc : Bool)
    (c? s? : Option YMD) (hol weath cov : List Nat)
    (hInForce : ¬ comm.toKey < mwcsCommencementDate.toKey)
    (hCls : cls = .classI ∨ cls = .classII) :
    (evalMinorWorks cls isDem comm pbp prc (some nDate) c? s? hol weath cov).commencementNoticeTimely = some true ↔
      toDayNum nDate + 7 ≤ toDayNum comm := by
  rcases hCls with rfl | rfl <;>
    (simp [evalMinorWorks, hInForce, MinorWorksClass.commencementNoticeRequired,
           MinorWorksClass.priorNoticeMinDays, priorNoticeMinDaysConst];
     exact decide_eq_true_iff)

theorem mwcs_completion_days_remaining_overdue_partition
    (cls : MinorWorksClass) (isDem : Bool) (comm : YMD) (pbp prc : Bool)
    (n? c? s? : Option YMD) (hol weath cov : List Nat) :
    let r := evalMinorWorks cls isDem comm pbp prc n? c? s? hol weath cov
    r.completionDaysRemaining = 0 ∨ r.completionDaysOverdue = 0 := by
  dsimp [evalMinorWorks]
  by_cases hPre : comm.toKey < mwcsCommencementDate.toKey
  · simp [hPre]
  · simp only [hPre, ↓reduceIte]
    cases c? with
    | none => left; rfl
    | some cDate =>
      cases s? with
      | none => left; rfl
      | some sDate =>
        dsimp
        by_cases hLe : toDayNum sDate ≤ rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst)
        · right
          have hNotLt : ¬ (rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst) < toDayNum sDate) :=
            Nat.not_lt_of_ge hLe
          simp [hNotLt]
        · left
          simp [hLe]

theorem mwcs_contravention_count_fine_conservation
    (cls : MinorWorksClass) (isDem : Bool) (comm : YMD) (pbp prc : Bool)
    (n? c? s? : Option YMD) (hol weath cov : List Nat) :
    let r := evalMinorWorks cls isDem comm pbp prc n? c? s? hol weath cov
    r.s40_1abContraventionCount ≤ 2 ∧
      r.s40_1abMaxFineCents = r.s40_1abContraventionCount * level6FineCents ∧
      r.s58ContraventionCount ≤ 2 ∧
      r.s58MaxFineCents = r.s58ContraventionCount * level5FineCents := by
  dsimp [evalMinorWorks]
  by_cases hPre : comm.toKey < mwcsCommencementDate.toKey
  · simp [hPre]
  · simp only [hPre, ↓reduceIte]
    have h1 := boolToNat_le_one (cls.pbpRequired && !pbp)
    have h2 := boolToNat_le_one (!prc)
    have h3 := boolToNat_le_one
      ((if cls.commencementNoticeRequired = true then
          match n? with
          | some nDate =>
            (some (fromDayNum (toDayNum nDate + cls.priorNoticeMinDays)),
              some (decide (toDayNum nDate + cls.priorNoticeMinDays ≤ toDayNum comm)),
              if toDayNum nDate < toDayNum comm then toDayNum comm - toDayNum nDate else 0,
              if toDayNum comm < toDayNum nDate + cls.priorNoticeMinDays then
                toDayNum nDate + cls.priorNoticeMinDays - toDayNum comm
              else 0)
          | none => (none, none, 0, 0)
        else (none, none, 0, 0)).2.fst == some false)
    have h4 := boolToNat_le_one
      ((match c? with
        | some cDate =>
          match s? with
          | some sDate =>
            (some (fromDayNum (toDayNum cDate + completionWindowDaysConst)),
              some (fromDayNum (rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst))),
              decide (toDayNum cDate + completionWindowDaysConst <
                rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst)),
              some (decide (toDayNum sDate ≤ rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst))),
              if toDayNum sDate ≤ rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst) then
                rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst) - toDayNum sDate
              else 0,
              if rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst) < toDayNum sDate then
                toDayNum sDate - rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst)
              else 0,
              some (distinctSortedNats cov),
              some (yearsCovered
                [(fromDayNum (toDayNum cDate + completionWindowDaysConst)).year,
                 (fromDayNum (rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst))).year]
                (distinctSortedNats cov)),
              tierForHolidayCoverage (yearsCovered
                [(fromDayNum (toDayNum cDate + completionWindowDaysConst)).year,
                 (fromDayNum (rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst))).year]
                (distinctSortedNats cov)))
          | none =>
            (some (fromDayNum (toDayNum cDate + completionWindowDaysConst)),
              some (fromDayNum (rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst))),
              decide (toDayNum cDate + completionWindowDaysConst <
                rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst)),
              none, 0, 0,
              some (distinctSortedNats cov),
              some (yearsCovered
                [(fromDayNum (toDayNum cDate + completionWindowDaysConst)).year,
                 (fromDayNum (rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst))).year]
                (distinctSortedNats cov)),
              tierForHolidayCoverage (yearsCovered
                [(fromDayNum (toDayNum cDate + completionWindowDaysConst)).year,
                 (fromDayNum (rolloverDay hol weath (toDayNum cDate + completionWindowDaysConst))).year]
                (distinctSortedNats cov)))
        | none => (none, none, false, none, 0, 0, none, none, VerificationTier.tier3Lean4Proved)).2.2.2.fst == some false)
    exact ⟨Nat.add_le_add h1 h2, trivial, Nat.add_le_add h3 h4, trivial⟩

/-! ## Mode 2: Section 40 & Cap. 123N s. 58 Penalty Ceilings (`s40_penalty_ceiling`) -/

structure S40PenaltyResult where
  regimeApplied : String
  offenceInForce : Option Bool
  effectiveFrom : YMD
  reasonableExcuseDefence : Bool
  penaltyApplicable : Option Bool
  maxPrincipalFineCents : Option Nat
  maxDailyFineCents : Option Nat
  maxContinuingFineCents : Option Nat
  maxTotalFineCents : Option Nat
  maxImprisonmentMonths : Option Nat
  statutorySection : String
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalS40Penalty
    (cat : OffenceCategory)
    (offenceDate : YMD)
    (continuingDays : Nat)
    (hasReasonableExcuse : Bool) : S40PenaltyResult :=
  let effFrom := cat.effectiveFrom
  let reDef := cat.hasReasonableExcuseDefence
  let secRef := cat.statutorySection
  if cat.isMwcs2010 && decide (offenceDate.toKey < mwcsCommencementDate.toKey) then
    {
      regimeApplied := "pre_mwcs_offence_not_in_force"
      offenceInForce := some false
      effectiveFrom := effFrom
      reasonableExcuseDefence := reDef
      penaltyApplicable := some false
      maxPrincipalFineCents := some 0
      maxDailyFineCents := some 0
      maxContinuingFineCents := some 0
      maxTotalFineCents := some 0
      maxImprisonmentMonths := some 0
      statutorySection := secRef
      verificationTier := .tier3Lean4Proved
    }
  else if (!cat.isMwcs2010) && decide (offenceDate.toKey < ord15_2004CutoffDate.toKey) then
    {
      regimeApplied := "pre_2004_12_31_historical_out_of_scope"
      offenceInForce := none
      effectiveFrom := effFrom
      reasonableExcuseDefence := reDef
      penaltyApplicable := none
      maxPrincipalFineCents := none
      maxDailyFineCents := none
      maxContinuingFineCents := none
      maxTotalFineCents := none
      maxImprisonmentMonths := none
      statutorySection := secRef
      verificationTier := .tier1OfficialVectors
    }
  else
    let excused := reDef && hasReasonableExcuse
    let regime :=
      if cat.isMwcs2010 then "post_2010_12_31_mwcs_cap123n"
      else "post_2004_12_31_ord15_2004"
    if excused then
      {
        regimeApplied := regime
        offenceInForce := some true
        effectiveFrom := effFrom
        reasonableExcuseDefence := reDef
        penaltyApplicable := some false
        maxPrincipalFineCents := some 0
        maxDailyFineCents := some 0
        maxContinuingFineCents := some 0
        maxTotalFineCents := some 0
        maxImprisonmentMonths := some 0
        statutorySection := secRef
        verificationTier := .tier3Lean4Proved
      }
    else
      let principal := cat.basePrincipalFineCents
      let daily := cat.baseDailyFineCents
      let contFine := daily * continuingDays
      {
        regimeApplied := regime
        offenceInForce := some true
        effectiveFrom := effFrom
        reasonableExcuseDefence := reDef
        penaltyApplicable := some true
        maxPrincipalFineCents := some principal
        maxDailyFineCents := some daily
        maxContinuingFineCents := some contFine
        maxTotalFineCents := some (principal + contFine)
        maxImprisonmentMonths := some cat.baseImprisonmentMonths
        statutorySection := secRef
        verificationTier := .tier3Lean4Proved
      }

/-! ## Mode 2 Universal General-Property Theorems -/

theorem s40_mwcs_offences_inactive_before_2010
    (cat : OffenceCategory) (d : YMD) (days : Nat) (exc : Bool)
    (hMwcs : cat.isMwcs2010 = true)
    (hPre : d.toKey < mwcsCommencementDate.toKey) :
    let r := evalS40Penalty cat d days exc
    r.offenceInForce = some false ∧
      r.maxTotalFineCents = some 0 ∧
      r.maxImprisonmentMonths = some 0 := by
  have hDec : decide (d.toKey < mwcsCommencementDate.toKey) = true := decide_eq_true hPre
  simp [evalS40Penalty, hMwcs, hDec]

theorem s40_pre_2004_legacy_steps_down_tier1
    (cat : OffenceCategory) (d : YMD) (days : Nat) (exc : Bool)
    (hNonMwcs : cat.isMwcs2010 = false)
    (hPre : d.toKey < ord15_2004CutoffDate.toKey) :
    let r := evalS40Penalty cat d days exc
    r.verificationTier = .tier1OfficialVectors ∧ r.maxTotalFineCents = none := by
  have hDec : decide (d.toKey < ord15_2004CutoffDate.toKey) = true := decide_eq_true hPre
  simp [evalS40Penalty, hNonMwcs, hDec]

theorem s40_total_fine_conservation_and_monotone
    (cat : OffenceCategory) (d : YMD) (days1 days2 : Nat) (exc : Bool)
    (hOrd : days1 ≤ days2) :
    let r1 := evalS40Penalty cat d days1 exc
    let r2 := evalS40Penalty cat d days2 exc
    (match r1.maxPrincipalFineCents, r1.maxDailyFineCents, r1.maxContinuingFineCents, r1.maxTotalFineCents with
     | some p, some dy, some cf, some tot => cf = dy * days1 ∧ tot = p + cf
     | _, _, _, _ => True) ∧
    (match r1.maxTotalFineCents, r2.maxTotalFineCents with
     | some t1, some t2 => t1 ≤ t2
     | none, none => True
     | _, _ => False) := by
  dsimp [evalS40Penalty]
  by_cases h1 : (cat.isMwcs2010 && decide (d.toKey < mwcsCommencementDate.toKey)) = true
  · simp [h1]
  · simp only [h1]
    by_cases h2 : ((!cat.isMwcs2010) && decide (d.toKey < ord15_2004CutoffDate.toKey)) = true
    · simp [h2]
    · simp only [h2]
      by_cases hExc : (cat.hasReasonableExcuseDefence && exc) = true
      · simp [hExc]
      · simp only [hExc]
        constructor
        · exact ⟨rfl, rfl⟩
        · exact Nat.add_le_add_left (Nat.mul_le_mul_left _ hOrd) _

theorem s40_reasonable_excuse_zeros_applicable_not_knowingly
    (cat : OffenceCategory) (d : YMD) (days : Nat)
    (hInForce : d.toKey ≥ mwcsCommencementDate.toKey) :
    (cat.hasReasonableExcuseDefence = true →
      (evalS40Penalty cat d days true).maxTotalFineCents = some 0 ∧
      (evalS40Penalty cat d days true).maxImprisonmentMonths = some 0) ∧
    (evalS40Penalty .s40_1aaUbwNoApproval d days true).maxPrincipalFineCents = some s40_1aaPrincipalFineCents := by
  have hNotLt2010 : decide (d.toKey < mwcsCommencementDate.toKey) = false := by
    simp only [decide_eq_false_iff_not]
    omega
  have hNotLt2004 : decide (d.toKey < ord15_2004CutoffDate.toKey) = false := by
    simp only [decide_eq_false_iff_not]
    have hCut : ord15_2004CutoffDate.toKey < mwcsCommencementDate.toKey := by decide
    omega
  constructor
  · intro hRe
    simp [evalS40Penalty, hNotLt2010, hNotLt2004, hRe]
  · simp [evalS40Penalty, OffenceCategory.isMwcs2010, OffenceCategory.hasReasonableExcuseDefence,
          OffenceCategory.basePrincipalFineCents, hNotLt2004]

theorem s40_1aa_and_1ba_strictly_dominate_1b_and_1bb
    (d : YMD) (days : Nat)
    (hInForce : d.toKey ≥ mwcsCommencementDate.toKey) :
    let r1aa := evalS40Penalty .s40_1aaUbwNoApproval d days false
    let r1ba := evalS40Penalty .s40_1baS24RemovalOrder d days false
    let r1b  := evalS40Penalty .s40_1bS26S27aS28Order d days false
    let r1bb := evalS40Penalty .s40_1bbS24aaMinorWorksOrder d days false
    (match r1ba.maxTotalFineCents, r1aa.maxTotalFineCents with
     | some t1ba, some t1aa => t1ba < t1aa
     | _, _ => False) ∧
    (match r1b.maxTotalFineCents, r1ba.maxTotalFineCents with
     | some t1b, some t1ba => t1b < t1ba
     | _, _ => False) ∧
    (match r1bb.maxTotalFineCents, r1ba.maxTotalFineCents with
     | some t1bb, some t1ba => t1bb < t1ba
     | _, _ => False) := by
  have hNotLt2010 : decide (d.toKey < mwcsCommencementDate.toKey) = false := by
    simp only [decide_eq_false_iff_not]
    omega
  have hNotLt2004 : decide (d.toKey < ord15_2004CutoffDate.toKey) = false := by
    simp only [decide_eq_false_iff_not]
    have hCut : ord15_2004CutoffDate.toKey < mwcsCommencementDate.toKey := by decide
    omega
  simp [evalS40Penalty, OffenceCategory.isMwcs2010, OffenceCategory.hasReasonableExcuseDefence,
        OffenceCategory.basePrincipalFineCents, OffenceCategory.baseDailyFineCents,
        hNotLt2010, hNotLt2004,
        s40_1aaPrincipalFineCents, s40_1aaDailyFineCents,
        s40_1baPrincipalFineCents, s40_1baDailyFineCents,
        level5FineCents, s40_Daily5kFineCents]
  omega

theorem s40_non_continuing_offences_ignore_continuing_days
    (cat : OffenceCategory) (d : YMD) (days1 days2 : Nat) (exc : Bool)
    (hNonCont : cat = .s40_1abMwcsFailureToAppoint ∨ cat = .cap123nS58SubmissionDefault) :
    (evalS40Penalty cat d days1 exc).maxTotalFineCents =
      (evalS40Penalty cat d days2 exc).maxTotalFineCents ∧
    (evalS40Penalty cat d days1 exc).maxDailyFineCents = some 0 := by
  rcases hNonCont with rfl | rfl <;>
    (dsimp [evalS40Penalty, OffenceCategory.isMwcs2010, OffenceCategory.hasReasonableExcuseDefence,
            OffenceCategory.baseDailyFineCents];
     by_cases hPre : decide (d.toKey < mwcsCommencementDate.toKey) = true
     · simp [hPre]
     · cases exc <;> simp [hPre])

/-! ## Mode 3: Section 47 Appeal Window & Cap. 123L Statement of Particulars (`appeal_window_s47`) -/

def rawSopDayNum (noticeDate : YMD) (extDays : Nat) : Nat :=
  toDayNum noticeDate + (cap123lSopDaysInclusiveConst - 1) + extDays

structure AppealWindowResult where
  decisionRequiresWorks : Bool
  s44_3EmergencyNoticeServed : Bool
  rawAppealDeadline : YMD
  effectiveAppealDeadline : YMD
  effectiveAppealDayNum : Nat
  appealRolloverApplied : Bool
  appealTimely : Bool
  appealDaysRemaining : Nat
  appealDaysLate : Nat
  tribunalCanExtendS47Window : Bool
  orderEnforcementSuspended : Bool
  sopRequired : Bool
  rawSopDeadline : Option YMD
  effectiveSopDeadline : Option YMD
  sopRolloverApplied : Bool
  sopExtendableByChairman : Bool
  sopTimely : Option Bool
  sopDaysRemaining : Nat
  sopDaysLate : Nat
  sopDismissalRiskS11 : Bool
  holidayCoverageYears : List Nat
  holidayCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalAppealWindow
    (sentDate appealDate : YMD)
    (decisionRequiresWorks emergencyNoticeServed : Bool)
    (sopDate? : Option YMD)
    (extDays : Nat)
    (holidays weather covYears : List Nat) : AppealWindowResult :=
  let rawAppDay := toDayNum sentDate + s47AppealDaysConst
  let effAppDay := rolloverDay holidays weather rawAppDay
  let rawAppYmd := fromDayNum rawAppDay
  let effAppYmd := fromDayNum effAppDay
  let appDay := toDayNum appealDate
  let appTimely := decide (appDay ≤ effAppDay)
  let appRem := if appDay ≤ effAppDay then effAppDay - appDay else 0
  let appLate := if effAppDay < appDay then appDay - effAppDay else 0
  let suspended := appTimely && decisionRequiresWorks && !emergencyNoticeServed
  let (rawSop?, effSop?, sopRoll, sopTimely?, sopRem, sopLate, sopRisk, checkedYrs) :=
    if appTimely then
      let rawSDay := rawSopDayNum appealDate extDays
      let effSDay := rolloverDay holidays weather rawSDay
      let rawSYmd := fromDayNum rawSDay
      let effSYmd := fromDayNum effSDay
      let rolled := decide (rawSDay < effSDay)
      let yrs := [rawAppYmd.year, effAppYmd.year, rawSYmd.year, effSYmd.year]
      match sopDate? with
      | some sd =>
        let sDay := toDayNum sd
        let timely := decide (sDay ≤ effSDay)
        let rem := if sDay ≤ effSDay then effSDay - sDay else 0
        let late := if effSDay < sDay then sDay - effSDay else 0
        (some rawSYmd, some effSYmd, rolled, some timely, rem, late, !timely, yrs)
      | none =>
        (some rawSYmd, some effSYmd, rolled, none, 0, 0, false, yrs)
    else
      (none, none, false, none, 0, 0, false, [rawAppYmd.year, effAppYmd.year])
  let covSorted := distinctSortedNats covYears
  let covOk := yearsCovered checkedYrs covSorted
  {
    decisionRequiresWorks := decisionRequiresWorks
    s44_3EmergencyNoticeServed := emergencyNoticeServed
    rawAppealDeadline := rawAppYmd
    effectiveAppealDeadline := effAppYmd
    effectiveAppealDayNum := effAppDay
    appealRolloverApplied := decide (rawAppDay < effAppDay)
    appealTimely := appTimely
    appealDaysRemaining := appRem
    appealDaysLate := appLate
    tribunalCanExtendS47Window := false
    orderEnforcementSuspended := suspended
    sopRequired := appTimely
    rawSopDeadline := rawSop?
    effectiveSopDeadline := effSop?
    sopRolloverApplied := sopRoll
    sopExtendableByChairman := true
    sopTimely := sopTimely?
    sopDaysRemaining := sopRem
    sopDaysLate := sopLate
    sopDismissalRiskS11 := sopRisk
    holidayCoverageYears := covSorted
    holidayCoverageComplete := covOk
    verificationTier := tierForHolidayCoverage covOk
  }

/-! ## Mode 3 Universal General-Property Theorems -/

theorem s47_appeal_window_never_extendable
    (sentDate appealDate : YMD) (reqWorks emerg : Bool)
    (sopDate? : Option YMD) (ext : Nat) (hol weath cov : List Nat) :
    let r := evalAppealWindow sentDate appealDate reqWorks emerg sopDate? ext hol weath cov
    r.tribunalCanExtendS47Window = false ∧
      (r.orderEnforcementSuspended = true → r.appealTimely = true) := by
  dsimp [evalAppealWindow]
  constructor
  · rfl
  · intro h
    cases hT : decide (toDayNum appealDate ≤ rolloverDay hol weath (toDayNum sentDate + s47AppealDaysConst)) <;>
      simp [hT] at h ⊢

theorem s44_2_3_suspension_requires_timely_works_and_no_emergency
    (sentDate appealDate : YMD) (reqWorks emerg : Bool)
    (sopDate? : Option YMD) (ext : Nat) (hol weath cov : List Nat) :
    let r := evalAppealWindow sentDate appealDate reqWorks emerg sopDate? ext hol weath cov
    r.orderEnforcementSuspended = true ↔
      (r.appealTimely = true ∧ reqWorks = true ∧ emerg = false) := by
  dsimp [evalAppealWindow]
  cases reqWorks <;> cases emerg <;>
    cases decide (toDayNum appealDate ≤ rolloverDay hol weath (toDayNum sentDate + s47AppealDaysConst)) <;>
    simp

theorem s47_appeal_timely_iff_le_effective_deadline
    (sentDate appealDate : YMD) (reqWorks emerg : Bool)
    (sopDate? : Option YMD) (ext : Nat) (hol weath cov : List Nat) :
    let r := evalAppealWindow sentDate appealDate reqWorks emerg sopDate? ext hol weath cov
    r.appealTimely = true ↔ toDayNum appealDate ≤ r.effectiveAppealDayNum := by
  simp [evalAppealWindow]

theorem s47_appeal_days_remaining_overdue_partition
    (sentDate appealDate : YMD) (reqWorks emerg : Bool)
    (sopDate? : Option YMD) (ext : Nat) (hol weath cov : List Nat) :
    let r := evalAppealWindow sentDate appealDate reqWorks emerg sopDate? ext hol weath cov
    r.appealDaysRemaining = 0 ∨ r.appealDaysLate = 0 := by
  dsimp [evalAppealWindow]
  by_cases h : toDayNum appealDate ≤ rolloverDay hol weath (toDayNum sentDate + s47AppealDaysConst)
  · right
    have hNotLt : ¬ (rolloverDay hol weath (toDayNum sentDate + s47AppealDaysConst) < toDayNum appealDate) :=
      Nat.not_lt_of_ge h
    simp [hNotLt]
  · left
    simp [h]

theorem s47_late_appeal_bars_sop
    (sentDate appealDate : YMD) (reqWorks emerg : Bool)
    (sopDate? : Option YMD) (ext : Nat) (hol weath cov : List Nat)
    (hLate : (evalAppealWindow sentDate appealDate reqWorks emerg sopDate? ext hol weath cov).appealTimely = false) :
    let r := evalAppealWindow sentDate appealDate reqWorks emerg sopDate? ext hol weath cov
    r.sopRequired = false ∧
      r.effectiveSopDeadline = none ∧
      r.sopTimely = none ∧
      r.sopDismissalRiskS11 = false := by
  simp only [evalAppealWindow] at hLate ⊢
  simp [hLate]

theorem cap123l_s4_sop_inclusive_28d_and_extension_monotone
    (noticeDate : YMD) (ext1 ext2 : Nat) (hOrd : ext1 ≤ ext2) :
    rawSopDayNum noticeDate 0 = toDayNum noticeDate + 27 ∧
      rawSopDayNum noticeDate ext1 ≤ rawSopDayNum noticeDate ext2 := by
  unfold rawSopDayNum cap123lSopDaysInclusiveConst
  omega

theorem s47_non_holiday_saturday_does_not_roll
    (hol weath : List Nat) (z : Nat)
    (hSat : isSaturdayDay z = true)
    (hNotHol : hol.contains z = false)
    (hNotWeath : weath.contains z = false) :
    rolloverDay hol weath z = z := by
  have hRoll := (HKRules.Rules.Cap117.StampingRollover.stamping_saturday_non_holiday_does_not_roll
    hol weath rolloverFuel z hSat hNotHol hNotWeath).2.1
  simp [rolloverDay, hRoll]

theorem holiday_coverage_stepdown_honesty
    (sentDate appealDate : YMD) (reqWorks emerg : Bool)
    (sopDate? : Option YMD) (ext : Nat) (hol weath cov : List Nat)
    (hGap : (evalAppealWindow sentDate appealDate reqWorks emerg sopDate? ext hol weath cov).holidayCoverageComplete = false) :
    (evalAppealWindow sentDate appealDate reqWorks emerg sopDate? ext hol weath cov).verificationTier =
      .tier1OfficialVectors := by
  dsimp only [evalAppealWindow] at hGap ⊢
  rw [hGap]
  rfl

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

private def parseDateCsv (s label : String) : Except String (List Nat) :=
  if s.isEmpty then .ok []
  else
    (s.splitOn ",").foldrM
      (fun part acc =>
        match parseISOStrict part with
        | some d => .ok (toDayNum d :: acc)
        | none => .error s!"Invalid ISO date in {label}: {part}")
      []

private def parseNatStrict (s : String) : Option Nat :=
  if s.isEmpty then none
  else if s.toList.all Char.isDigit then s.toNat?
  else none

private def parseYearCsv (s label : String) : Except String (List Nat) :=
  if s.isEmpty then .ok []
  else
    (s.splitOn ",").foldrM
      (fun part acc =>
        match parseNatStrict part with
        | some y =>
          if y ≥ minSupportedYear && y ≤ maxSupportedYear then .ok (y :: acc)
          else .error s!"Year out of range in {label}: {part}"
        | none => .error s!"Invalid year in {label}: {part}")
      []

private def parseNatBounded (s : String) (lo hi : Nat) (label : String) : Except String Nat :=
  match parseNatStrict s with
  | some n =>
    if n ≥ lo && n ≤ hi then .ok n
    else .error s!"Field {label} out of range ({lo}..{hi}): {s}"
  | none => .error s!"Invalid integer for {label}: {s}"

private def parseBoolStrict (s label : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {label}: {s}"

private def mode1SectionRefs (cls : MinorWorksClass) (isDem : Bool) (inForce : Bool) (hasComp : Bool) : List String :=
  if !inForce then
    [
      "Cap. 123 s. 14(1)",
      "Cap. 123N (L.N. 51 of 2009; commenced 2010-12-31)",
      "Ord. No. 20 of 2008",
      "L.N. 118 of 2010; L.N. 119 of 2010"
    ]
  else
    let base := ["Cap. 123 s. 14AA"]
    let withPbp := if cls.pbpRequired then base ++ ["Cap. 123 s. 4A(2)", "Cap. 123N s. 27"] else base
    let withPrc := withPbp ++ ["Cap. 123 s. 9AA(2)", "Cap. 123N s. 28"]
    let withComm :=
      match cls.commencementSection with
      | some sec => withPrc ++ [sec]
      | none => withPrc
    let withComp := withComm ++ [cls.completionSection isDem, "Cap. 123 s. 40(1AB)", "Cap. 123N s. 58", "Cap. 221 Sch. 8"]
    if hasComp then withComp ++ ["Cap. 1 s. 71(1)(b)"] else withComp

private def evalMinorWorksCli (args : List String) : Except String String :=
  match args with
  | [clsStr, demStr, commStr, pbpStr, prcStr, noticeStr, compStr, compSubStr, holCsv, covCsv, weatherCsv] => do
    let cls ←
      match parseMinorWorksClass clsStr with
      | some c => .ok c
      | none => .error s!"Invalid minor_works_class: {clsStr}"
    let isDem ← parseBoolStrict demStr "is_demolition"
    let commDate ← parseReqISOStrict commStr "commencement_date"
    let pbp ← parseBoolStrict pbpStr "pbp_appointed"
    let prc ← parseBoolStrict prcStr "prc_appointed"
    let noticeOpt ← parseOptISOStrict noticeStr "commencement_notice_date"
    if cls == .classIII && noticeOpt.isSome then
      throw "commencement_notice_date is not applicable to class_iii minor works."
    let compOpt ← parseOptISOStrict compStr "completion_date"
    match compOpt with
    | some cd =>
      if cd.toKey < commDate.toKey then
        throw "completion_date cannot precede commencement_date."
    | none => pure ()
    let compSubOpt ← parseOptISOStrict compSubStr "completion_submission_date"
    match compOpt, compSubOpt with
    | none, some _ => throw "completion_submission_date requires completion_date."
    | some cd, some sd =>
      if sd.toKey < cd.toKey then
        throw "completion_submission_date cannot precede completion_date."
    | _, _ => pure ()
    if !weatherCsv.isEmpty && compOpt.isNone then
      throw "severe_weather_dates requires completion_date in minor_works_simplified mode."
    let weatherDays ← parseDateCsv weatherCsv "severe_weather_dates"
    if weatherDays.length > maxWeatherDates then
      throw "severe_weather_dates cannot exceed 62 items."
    let holDays ← parseDateCsv holCsv "holidays"
    let covYears ← parseYearCsv covCsv "holiday_coverage_years"
    let r := evalMinorWorks cls isDem commDate pbp prc noticeOpt compOpt compSubOpt holDays weatherDays covYears
    let refs := mode1SectionRefs cls isDem r.mwcsInForce compOpt.isSome
    let thms := if r.verificationTier == .tier3Lean4Proved then mode1Theorems else []
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "minor_works_simplified"),
      ("regime_applied", jStr r.regimeApplied),
      ("minor_works_class", jStr cls.toSlug),
      ("is_demolition", jBool isDem),
      ("commencement_date", jStr commDate.toISO),
      ("mwcs_in_force", jBool r.mwcsInForce),
      ("s14aa_simplified_route_available", jBool r.s14aaSimplifiedRouteAvailable),
      ("requires_s14_1_prior_approval_and_consent", jBool r.requiresS14_1PriorApproval),
      ("pbp_required", jBool r.pbpRequired),
      ("prc_required", jBool r.prcRequired),
      ("pbp_roles_eligible", jArr (r.pbpRolesEligible.map jStr)),
      ("prc_roles_eligible", jArr (r.prcRolesEligible.map jStr)),
      ("appointment_compliant", jOptBool r.appointmentCompliant),
      ("commencement_notice_required", jBool r.commencementNoticeRequired),
      ("prior_notice_min_days", jNat r.priorNoticeMinDays),
      ("commencement_form", jOptStr r.commencementForm),
      ("commencement_section", jOptStr r.commencementSection),
      ("latest_commencement_notice_date", jOptYmd r.latestCommencementNoticeDate),
      ("earliest_lawful_commencement_date", jOptYmd r.earliestLawfulCommencementDate),
      ("commencement_notice_timely", jOptBool r.commencementNoticeTimely),
      ("commencement_notice_days_before", jNat r.commencementNoticeDaysBefore),
      ("commencement_notice_days_short", jNat r.commencementNoticeDaysShort),
      ("completion_submission_required", jBool r.completionSubmissionRequired),
      ("completion_submission_window_days", jNat r.completionSubmissionWindowDays),
      ("completion_form", jOptStr r.completionForm),
      ("completion_section", jOptStr r.completionSection),
      ("raw_completion_deadline", jOptYmd r.rawCompletionDeadline),
      ("effective_completion_deadline", jOptYmd r.effectiveCompletionDeadline),
      ("completion_rollover_applied", jBool r.completionRolloverApplied),
      ("completion_submission_timely", jOptBool r.completionSubmissionTimely),
      ("completion_days_remaining", jNat r.completionDaysRemaining),
      ("completion_days_overdue", jNat r.completionDaysOverdue),
      ("s40_1ab_contravention_count", jNat r.s40_1abContraventionCount),
      ("s40_1ab_appointment_offence_risk", jBool r.s40_1abAppointmentOffenceRisk),
      ("s40_1ab_max_fine_cents", jNat r.s40_1abMaxFineCents),
      ("s58_contravention_count", jNat r.s58ContraventionCount),
      ("s58_procedural_offence_risk", jBool r.s58ProceduralOffenceRisk),
      ("s58_max_fine_cents", jNat r.s58MaxFineCents),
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
  | _ => .error "Usage: hk-rules cap123-minor-works minor_works_simplified <cls> <is_dem> <comm> <pbp> <prc> <notice> <comp> <comp_sub> <hol_csv> <cov_csv> <weather_csv>"

private def evalS40PenaltyCli (args : List String) : Except String String :=
  match args with
  | [catStr, dateStr, daysStr, excStr] => do
    let cat ←
      match parseOffenceCategory catStr with
      | some c => .ok c
      | none => .error s!"Invalid offence_category: {catStr}"
    let offDate ← parseReqISOStrict dateStr "offence_date"
    let days ← parseNatBounded daysStr 0 maxContinuingDays "continuing_days"
    let hasExc ← parseBoolStrict excStr "has_reasonable_excuse"
    let r := evalS40Penalty cat offDate days hasExc
    let refs : List String :=
      if r.regimeApplied == "pre_mwcs_offence_not_in_force" then
        [r.statutorySection, "Ord. No. 20 of 2008", "L.N. 118 of 2010; L.N. 119 of 2010 (commenced 2010-12-31)"]
      else if r.regimeApplied == "pre_2004_12_31_historical_out_of_scope" then
        [r.statutorySection, "Ord. No. 15 of 2004", "L.N. 172 of 2004 (commenced 2004-12-31)"]
      else if cat.isMwcs2010 then
        [r.statutorySection, "Ord. No. 20 of 2008; L.N. 118 of 2010; L.N. 119 of 2010"]
      else
        [r.statutorySection, "Ord. No. 15 of 2004; L.N. 172 of 2004"]
    let thms := if r.verificationTier == .tier3Lean4Proved then mode2Theorems else []
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "s40_penalty_ceiling"),
      ("offence_category", jStr cat.toSlug),
      ("offence_date", jStr offDate.toISO),
      ("continuing_days", jNat days),
      ("has_reasonable_excuse", jBool hasExc),
      ("regime_applied", jStr r.regimeApplied),
      ("offence_in_force", jOptBool r.offenceInForce),
      ("effective_from", jStr r.effectiveFrom.toISO),
      ("reasonable_excuse_statutory_defence", jBool r.reasonableExcuseDefence),
      ("penalty_applicable", jOptBool r.penaltyApplicable),
      ("max_principal_fine_cents", jOptNat r.maxPrincipalFineCents),
      ("max_daily_fine_cents", jOptNat r.maxDailyFineCents),
      ("max_continuing_fine_cents", jOptNat r.maxContinuingFineCents),
      ("max_total_fine_cents", jOptNat r.maxTotalFineCents),
      ("max_imprisonment_months", jOptNat r.maxImprisonmentMonths),
      ("statutory_section", jStr r.statutorySection),
      ("section_references", jArr (refs.map jStr)),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (thms.map jStr))
    ])
  | _ => .error "Usage: hk-rules cap123-minor-works s40_penalty_ceiling <offence_category> <offence_date> <continuing_days> <has_reasonable_excuse>"

private def evalAppealWindowCli (args : List String) : Except String String :=
  match args with
  | [sentStr, appealStr, reqWorksStr, emergStr, sopStr, extStr, holCsv, covCsv, weatherCsv] => do
    let sentDate ← parseReqISOStrict sentStr "notification_sent_date"
    let appealDate ← parseReqISOStrict appealStr "notice_of_appeal_received_date"
    if appealDate.toKey < sentDate.toKey then
      throw "notice_of_appeal_received_date cannot precede notification_sent_date."
    let reqWorks ← parseBoolStrict reqWorksStr "decision_requires_works"
    let emerg ← parseBoolStrict emergStr "s44_3_emergency_notice_served"
    let sopOpt ← parseOptISOStrict sopStr "statement_of_particulars_date"
    match sopOpt with
    | some sd =>
      if sd.toKey < appealDate.toKey then
        throw "statement_of_particulars_date cannot precede notice_of_appeal_received_date."
    | none => pure ()
    let extDays ← parseNatBounded extStr 0 maxSopExtensionDays "chairman_sop_extension_days"
    let weatherDays ← parseDateCsv weatherCsv "severe_weather_dates"
    if weatherDays.length > maxWeatherDates then
      throw "severe_weather_dates cannot exceed 62 items."
    let holDays ← parseDateCsv holCsv "holidays"
    let covYears ← parseYearCsv covCsv "holiday_coverage_years"
    let r := evalAppealWindow sentDate appealDate reqWorks emerg sopOpt extDays holDays weatherDays covYears
    let refs : List String := [
      "Cap. 123 s. 44(1)",
      "Cap. 123 s. 44(2)-(3)",
      "Cap. 123 s. 47",
      "Cap. 123L s. 4(1)",
      "Cap. 123L s. 11",
      "Cap. 123L s. 13",
      "Cap. 1 s. 71(1)(a)-(b)"
    ]
    let thms := if r.verificationTier == .tier3Lean4Proved then mode3Theorems else []
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("mode", jStr "appeal_window_s47"),
      ("notification_sent_date", jStr sentDate.toISO),
      ("notice_of_appeal_received_date", jStr appealDate.toISO),
      ("decision_requires_works", jBool r.decisionRequiresWorks),
      ("s44_3_emergency_notice_served", jBool r.s44_3EmergencyNoticeServed),
      ("s47_window_days", jNat s47AppealDaysConst),
      ("raw_appeal_deadline", jStr r.rawAppealDeadline.toISO),
      ("effective_appeal_deadline", jStr r.effectiveAppealDeadline.toISO),
      ("appeal_rollover_applied", jBool r.appealRolloverApplied),
      ("appeal_timely", jBool r.appealTimely),
      ("appeal_days_remaining", jNat r.appealDaysRemaining),
      ("appeal_days_late", jNat r.appealDaysLate),
      ("tribunal_can_extend_s47_window", jBool r.tribunalCanExtendS47Window),
      ("order_enforcement_suspended_pending_appeal", jBool r.orderEnforcementSuspended),
      ("sop_required", jBool r.sopRequired),
      ("sop_statutory_days_inclusive", jNat cap123lSopDaysInclusiveConst),
      ("chairman_sop_extension_days", jNat extDays),
      ("raw_sop_deadline", jOptYmd r.rawSopDeadline),
      ("effective_sop_deadline", jOptYmd r.effectiveSopDeadline),
      ("sop_rollover_applied", jBool r.sopRolloverApplied),
      ("sop_extendable_by_chairman", jBool r.sopExtendableByChairman),
      ("sop_timely", jOptBool r.sopTimely),
      ("sop_days_remaining", jNat r.sopDaysRemaining),
      ("sop_days_late", jNat r.sopDaysLate),
      ("sop_dismissal_risk_s11", jBool r.sopDismissalRiskS11),
      ("section_references", jArr (refs.map jStr)),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (thms.map jStr)),
      ("holiday_coverage_years", jArr (r.holidayCoverageYears.map jNat)),
      ("holiday_coverage_complete", jBool r.holidayCoverageComplete)
    ])
  | _ => .error "Usage: hk-rules cap123-minor-works appeal_window_s47 <sent_date> <appeal_date> <req_works> <emerg> <sop_date> <ext_days> <hol_csv> <cov_csv> <weather_csv>"

def evalCap123MinorWorksCli (args : List String) : Except String String :=
  match args with
  | "minor_works_simplified" :: rest => evalMinorWorksCli rest
  | "s40_penalty_ceiling" :: rest => evalS40PenaltyCli rest
  | "appeal_window_s47" :: rest => evalAppealWindowCli rest
  | _ => .error "Usage: hk-rules cap123-minor-works <minor_works_simplified|s40_penalty_ceiling|appeal_window_s47> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runCap123MinorWorksCli (args : List String) : IO UInt32 :=
  runCli (evalCap123MinorWorksCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap123-minor-works", runCap123MinorWorksCli)
]

end HKRules.Rules.Cap123.BuildingsMinorWorksPenalties
