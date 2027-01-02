/-
  HKRules.Rules.IRD.ObjectionAppealS64S66
  Clean-room formalization of Hong Kong Inland Revenue Ordinance (Cap. 112) dispute procedure:
  - s. 64(1): 1-month assessment objection window with Cap. 1 s. 71(1)(b) rollover
  - s. 66(1)-(2), 67, 68(9), 69, Sch. 5 Pt. 1 & Sch. 35 ss. 2-3: 1-month Board of Review
    appeal, 21-day CFI transfer notice, 1994 HK$5k floor, and 2016-04-01 Ord. No. 17 of 2015
    HK$25k costs cap & leave-to-appeal transition
  - s. 70A(1)-(2): error-or-omission / arithmetical error claim (later of 6 years after YoA end
    or 6 months after notice served); prevailing-practice proviso inapplicable to arithmetical error
  - s. 82A(4)-(4A) & s. 82B(1)-(3): 21-calendar-day notice check (separate from Cap. 1 s. 71(1)(b)
    taxpayer rollover), imminent-departure carve-out, mandatory assessment copy, and direct
    1-month Board of Review appeal

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.IRD.ObjectionAppealS64S66

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum isBlockedDay rolloverDayNum rollover_some_iff_next_eligible_within_fuel)

/-! ## Statutory Constants -/

def costsCap5kFloorDate : YMD := { year := 1994, month := 1, day := 1 }
def borReformCutoff : YMD := { year := 2016, month := 4, day := 1 }
def lastAllowedDate : YMD := { year := 2099, month := 12, day := 31 }

def s64WindowMonths : Nat := 1
def s66WindowMonths : Nat := 1
def s67TransferNoticeDays : Nat := 21
def costsCapPre2016Cents : Cents := 500000
def costsCapPost2016Cents : Cents := 2500000
def s69CaRefusalWindowDays : Nat := 14
def s70aAfterYoaYears : Nat := 6
def s70aAfterNoticeMonths : Nat := 6
def s70aRefusalObjMonths : Nat := 1
def s82aMinRepDays : Nat := 21
def s82bAppealMonths : Nat := 1
def maxWeatherDates : Nat := 60
def rolloverFuel : Nat := 366

/-! ## Exported Theorem Lists -/

def s64LeanTheorems : List String := [
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s64_rollover_ge_raw_and_unblocked",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s64_valid_without_extension_iff",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s64_estimated_without_return_never_valid",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s64_missing_year_steps_down_tier1"
]

def s66LeanTheorems : List String := [
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s66_appeal_on_or_after_2016_reform_gets_25k_leave",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s66_pre_2016_missing_decision_date_fails_closed",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s66_valid_in_time_iff",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s66_missing_enclosure_or_service_invalid"
]

def s70aLeanTheorems : List String := [
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s70a_raw_deadline_is_max_of_limbs",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s70a_eligible_iff_all_gates",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s70a_arithmetical_error_ignores_prevailing_practice"
]

def s82bLeanTheorems : List String := [
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s82b_under_21d_notice_defective_while_21d_valid",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s82b_missing_assessment_copy_or_enclosure_invalid",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s82b_imminent_departure_bypasses_s82a_4_notice",
  "HKRules.Rules.IRD.ObjectionAppealS64S66.s82b_valid_in_time_iff"
]

/-! ## Shared Calendar, Coverage & Sch. 35 Reform Helpers -/

def addMonths (d : YMD) (months : Nat) : YMD :=
  let idx := d.year * 12 + (d.month - 1) + months
  let y := idx / 12
  let m := idx % 12 + 1
  { year := y, month := m, day := min d.day (daysInMonth y m) }

def tierForFlags (holidayComplete stepDown : Bool) : VerificationTier :=
  if holidayComplete && !stepDown then .tier3Lean4Proved else .tier1OfficialVectors

def spanYears (lo hi : Nat) : List Nat :=
  if hi < lo then [] else (List.range (hi - lo + 1)).map (fun k => lo + k)

def distinctSortedNats (xs : List Nat) : List Nat :=
  let dedup := xs.foldl (fun acc x => if acc.contains x then acc else x :: acc) []
  dedup.mergeSort (fun a b => decide (a ≤ b))

def nextOpenDay (holDays weatherDays : List Nat) (d : YMD) : Except String (YMD × Nat) :=
  match rolloverDayNum holDays weatherDays rolloverFuel (toDayNum d) with
  | some (eff, steps) => .ok (fromDayNum eff, steps)
  | none => .error "Rollover fuel exhausted."

structure BorReformInfo where
  post2016 : Option Bool
  costsCapCents? : Option Cents
  s69Regime : String
  caRefusalDays? : Option Nat
  stepDown : Bool
  deriving Repr, DecidableEq

/-- Resolve Cap. 112 Ord. No. 17 of 2015 / L.N. 6 of 2016 / Sch. 35 ss. 2-3 & 1994 HK$5k costs floor. -/
def borReformInfo (appealDt : YMD) (decDt? : Option YMD) (csPre2016 : Bool) : BorReformInfo :=
  let decPost := match decDt? with
    | some d => decide (borReformCutoff.toKey ≤ d.toKey)
    | none => false
  if decide (borReformCutoff.toKey ≤ appealDt.toKey) || decPost then
    {
      post2016 := some true
      costsCapCents? := some costsCapPost2016Cents
      s69Regime := "leave_to_appeal_cfi_1m_ca_14d"
      caRefusalDays? := some s69CaRefusalWindowDays
      stepDown := false
    }
  else
    match decDt? with
    | none =>
      {
        post2016 := none
        costsCapCents? := none
        s69Regime := "indeterminate_missing_bor_decision_date"
        caRefusalDays? := none
        stepDown := true
      }
    | some decDt =>
      let regime := if csPre2016 then "case_stated_pre_2016" else "leave_to_appeal_sch35_transitional"
      let caWin := if csPre2016 then none else some s69CaRefusalWindowDays
      if decide (costsCap5kFloorDate.toKey ≤ decDt.toKey) then
        {
          post2016 := some false
          costsCapCents? := some costsCapPre2016Cents
          s69Regime := regime
          caRefusalDays? := caWin
          stepDown := false
        }
      else
        {
          post2016 := some false
          costsCapCents? := none
          s69Regime := regime
          caRefusalDays? := caWin
          stepDown := true
        }

/-! ## Mode 1: Cap. 112 s. 64(1) Objection -/

def s64EstOk (isEst retEnc : Bool) : Bool :=
  (!isEst) || retEnc

def s64ValidWithoutExt (grounds isEst retEnc inTime : Bool) : Bool :=
  grounds && s64EstOk isEst retEnc && inTime

def s64Outcome (grounds estOk inTime reason : Bool) : String :=
  if !grounds then "invalid_missing_precise_grounds"
  else if !estOk then "invalid_missing_return_s59_3"
  else if inTime then "valid_in_time"
  else if reason then "late_extension_discretionary"
  else "out_of_time_final_s70"

structure S64Result where
  noticeDate : YMD
  filingDate : YMD
  rawDeadline : YMD
  effectiveDeadline : YMD
  rolloverDays : Nat
  inTime : Bool
  estimatedReturnOk : Bool
  validWithoutExtension : Bool
  outcome : String
  s70Final : Bool
  holidayCoverageYears : List Nat
  holidayCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalS64Core
    (notice filing : YMD)
    (isEst retEnc grounds reason : Bool)
    (holDays weatherDays covYears : List Nat) : Except String S64Result := do
  let rawDue := addMonths notice s64WindowMonths
  let (effDue, steps) ← nextOpenDay holDays weatherDays rawDue
  let inTime := decide (toDayNum filing ≤ toDayNum effDue)
  let estOk := s64EstOk isEst retEnc
  let out := s64Outcome grounds estOk inTime reason
  let checked := spanYears rawDue.year effDue.year
  let covSorted := distinctSortedNats covYears
  let complete := checked.all (fun y => covSorted.contains y)
  .ok {
    noticeDate := notice
    filingDate := filing
    rawDeadline := rawDue
    effectiveDeadline := effDue
    rolloverDays := steps
    inTime := inTime
    estimatedReturnOk := estOk
    validWithoutExtension := s64ValidWithoutExt grounds isEst retEnc inTime
    outcome := out
    s70Final := out == "out_of_time_final_s70"
    holidayCoverageYears := covSorted
    holidayCoverageComplete := complete
    verificationTier := tierForFlags complete false
  }

/-! ## Mode 2: Cap. 112 s. 66 Board of Review Appeal -/

def s66Outcome (enclosuresOk served inTime reason : Bool) : String :=
  if !enclosuresOk then "invalid_missing_enclosures_s66_1"
  else if !served then "invalid_not_served_s66_2"
  else if inTime then "valid_in_time"
  else if reason then "late_extension_discretionary_s66_1a"
  else "out_of_time_barred"

structure S66Result where
  determinationDate : YMD
  appealDate : YMD
  rawDeadline : YMD
  effectiveDeadline : YMD
  rolloverDays : Nat
  inTime : Bool
  enclosuresComplete : Bool
  outcome : String
  reform : BorReformInfo
  holidayCoverageYears : List Nat
  holidayCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalS66Core
    (det app : YMD)
    (hasDet hasRf hasGr served reason : Bool)
    (decDt? : Option YMD) (csPre2016 : Bool)
    (holDays weatherDays covYears : List Nat) : Except String S66Result := do
  let rawDue := addMonths det s66WindowMonths
  let (effDue, steps) ← nextOpenDay holDays weatherDays rawDue
  let inTime := decide (toDayNum app ≤ toDayNum effDue)
  let encl := hasDet && hasRf && hasGr
  let out := s66Outcome encl served inTime reason
  let ref := borReformInfo app decDt? csPre2016
  let checked := spanYears rawDue.year effDue.year
  let covSorted := distinctSortedNats covYears
  let complete := checked.all (fun y => covSorted.contains y)
  .ok {
    determinationDate := det
    appealDate := app
    rawDeadline := rawDue
    effectiveDeadline := effDue
    rolloverDays := steps
    inTime := inTime
    enclosuresComplete := encl
    outcome := out
    reform := ref
    holidayCoverageYears := covSorted
    holidayCoverageComplete := complete
    verificationTier := tierForFlags complete ref.stepDown
  }

/-! ## Mode 3: Cap. 112 s. 70A Error-or-Omission Claim -/

inductive ErrorKind where
  | returnErrorOrOmission
  | arithmeticalError
  | legalInterpretationOnly
  deriving Repr, DecidableEq

def ErrorKind.toSlug : ErrorKind → String
  | .returnErrorOrOmission => "return_error_or_omission"
  | .arithmeticalError => "arithmetical_error"
  | .legalInterpretationOnly => "legal_interpretation_only"

def parseErrorKind : String → Option ErrorKind
  | "return_error_or_omission" => some .returnErrorOrOmission
  | "arithmetical_error" => some .arithmeticalError
  | "legal_interpretation_only" => some .legalInterpretationOnly
  | _ => none

def s70aRawDeadline (sixYearRaw sixMonthRaw : YMD) : YMD × String :=
  if sixMonthRaw.toKey ≤ sixYearRaw.toKey then
    (sixYearRaw, "six_years_after_yoa_end")
  else
    (sixMonthRaw, "six_months_after_notice_served")

def s70aPrevailingBars (k : ErrorKind) (matchesPrevailing : Bool) : Bool :=
  (k == .returnErrorOrOmission) && matchesPrevailing

def s70aEffectiveOutcome (inTime : Bool) (k : ErrorKind) (matchesPrevailing : Bool) : String :=
  if !inTime then "out_of_time_s70a_barred"
  else if k == .legalInterpretationOnly then "ineligible_not_error_or_omission"
  else if s70aPrevailingBars k matchesPrevailing then "barred_prevailing_practice_proviso"
  else "eligible_s70a_correction"

structure S70aResult where
  yoa : String
  yoaEndDate : YMD
  sixYearRaw : YMD
  sixMonthRaw : YMD
  governingLimb : String
  rawDeadline : YMD
  effectiveDeadline : YMD
  rolloverDays : Nat
  inTime : Bool
  errorKind : ErrorKind
  eligibleErrorKind : Bool
  prevailingPracticeBars : Bool
  outcome : String
  holidayCoverageYears : List Nat
  holidayCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalS70aCore
    (startYear : Nat) (yoa : String) (served claim : YMD)
    (errKind : ErrorKind) (prevailing : Bool)
    (holDays weatherDays covYears : List Nat) : Except String S70aResult := do
  let yoaEnd : YMD := { year := startYear + 1, month := 3, day := 31 }
  let sixYearRaw : YMD := { year := startYear + 1 + s70aAfterYoaYears, month := 3, day := 31 }
  let sixMonthRaw := addMonths served s70aAfterNoticeMonths
  let (rawDue, limb) := s70aRawDeadline sixYearRaw sixMonthRaw
  let (effDue, steps) ← nextOpenDay holDays weatherDays rawDue
  let inTime := decide (toDayNum claim ≤ toDayNum effDue)
  let elig := errKind != .legalInterpretationOnly
  let pBars := s70aPrevailingBars errKind prevailing
  let out := s70aEffectiveOutcome inTime errKind prevailing
  let checked := spanYears rawDue.year effDue.year
  let covSorted := distinctSortedNats covYears
  let complete := checked.all (fun y => covSorted.contains y)
  .ok {
    yoa := yoa
    yoaEndDate := yoaEnd
    sixYearRaw := sixYearRaw
    sixMonthRaw := sixMonthRaw
    governingLimb := limb
    rawDeadline := rawDue
    effectiveDeadline := effDue
    rolloverDays := steps
    inTime := inTime
    errorKind := errKind
    eligibleErrorKind := elig
    prevailingPracticeBars := pBars
    outcome := out
    holidayCoverageYears := covSorted
    holidayCoverageComplete := complete
    verificationTier := tierForFlags complete false
  }

/-! ## Mode 4: Cap. 112 s. 82A(4)/(4A) Notice & s. 82B Direct BoR Penalty Appeal -/

def s82aNoticeWindowValid (imminent : Bool) (repWindowDays : Nat) : Bool :=
  imminent || decide (s82aMinRepDays ≤ repWindowDays)

def s82bEnclosuresComplete (hasAssessCopy hasGrounds imminent hasNoiCopy submittedReps hasRepsCopy : Bool) : Bool :=
  hasAssessCopy && hasGrounds && (imminent || hasNoiCopy) && ((!submittedReps) || hasRepsCopy)

def s82bOutcome (repValid hasAssessCopy enclosuresOk served appInTime reason : Bool) : String :=
  if !repValid then "procedural_defect_s82a_4_under_21d"
  else if !hasAssessCopy then "appeal_invalid_missing_assessment_copy_s82b_1a"
  else if !enclosuresOk then "appeal_invalid_missing_enclosures_s82b_1"
  else if !served then "appeal_invalid_not_served_s82b_2"
  else if appInTime then "appeal_valid_direct_bor_s82b"
  else if reason then "late_extension_discretionary_s82b_1a"
  else "appeal_out_of_time_s82b_barred"

structure S82bResult where
  imminentDeparture : Bool
  minRepRawDate? : Option YMD
  taxpayerEffRepDeadline? : Option YMD
  repWindowDays? : Option Nat
  repNoticeValid : Bool
  appealRawDeadline : YMD
  appealEffDeadline : YMD
  appealRolloverDays : Nat
  appealInTime : Bool
  enclosuresComplete : Bool
  outcome : String
  reform : BorReformInfo
  holidayCoverageYears : List Nat
  holidayCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalS82bCore
    (imminent : Bool) (noiDt? repDue? : Option YMD) (hasNoiCopy : Bool)
    (submittedReps hasRepsCopy : Bool)
    (atDt appDt : YMD) (hasAssessCopy hasGrounds served reason : Bool)
    (decDt? : Option YMD) (csPre2016 : Bool)
    (holDays weatherDays covYears : List Nat) : Except String S82bResult := do
  let (minRep?, effRep?, repDays?, repValid, effectiveNoiCopy, repYears) ←
    if imminent then
      .ok (none, none, none, true, true, [])
    else
      match noiDt?, repDue? with
      | some noiDt, some repDue => do
        let rawMin := fromDayNum (toDayNum noiDt + s82aMinRepDays)
        let (effRep, _) ← nextOpenDay holDays weatherDays repDue
        let days := toDayNum repDue - toDayNum noiDt
        .ok (some rawMin, some effRep, some days, s82aNoticeWindowValid false days, hasNoiCopy, spanYears repDue.year effRep.year)
      | _, _ => .error "Missing s. 82A(4) notice dates."
  let effectiveRepsCopy := if submittedReps then hasRepsCopy else true
  let appRaw := addMonths atDt s82bAppealMonths
  let (appEff, appSteps) ← nextOpenDay holDays weatherDays appRaw
  let appInTime := decide (toDayNum appDt ≤ toDayNum appEff)
  let encl := s82bEnclosuresComplete hasAssessCopy hasGrounds imminent effectiveNoiCopy submittedReps effectiveRepsCopy
  let out := s82bOutcome repValid hasAssessCopy encl served appInTime reason
  let ref := borReformInfo appDt decDt? csPre2016
  let checked := repYears ++ spanYears appRaw.year appEff.year
  let covSorted := distinctSortedNats covYears
  let complete := checked.all (fun y => covSorted.contains y)
  .ok {
    imminentDeparture := imminent
    minRepRawDate? := minRep?
    taxpayerEffRepDeadline? := effRep?
    repWindowDays? := repDays?
    repNoticeValid := repValid
    appealRawDeadline := appRaw
    appealEffDeadline := appEff
    appealRolloverDays := appSteps
    appealInTime := appInTime
    enclosuresComplete := encl
    outcome := out
    reform := ref
    holidayCoverageYears := covSorted
    holidayCoverageComplete := complete
    verificationTier := tierForFlags complete ref.stepDown
  }

/-! ## Universal Kernel-Proved Theorems -/

/-- Whenever Cap. 1 s. 71(1)(b) rollover succeeds, the rolled day is at least the raw day and unblocked. -/
theorem s64_rollover_ge_raw_and_unblocked
    (hols weath : List Nat) (fuel raw eff steps : Nat)
    (h : rolloverDayNum hols weath fuel raw = some (eff, steps)) :
    raw ≤ eff ∧ eff = raw + steps ∧ isBlockedDay hols weath eff = false := by
  have hProp := (rollover_some_iff_next_eligible_within_fuel hols weath fuel raw eff steps).mp h
  have hEq : eff = raw + steps := hProp.1
  exact ⟨by omega, hEq, hProp.2.2.1⟩

theorem s64_valid_without_extension_iff (grounds isEst retEnc inTime : Bool) :
    s64ValidWithoutExt grounds isEst retEnc inTime = true ↔
      grounds = true ∧ (isEst = false ∨ retEnc = true) ∧ inTime = true := by
  cases grounds <;> cases isEst <;> cases retEnc <;> cases inTime <;> simp [s64ValidWithoutExt, s64EstOk]

theorem s64_estimated_without_return_never_valid (grounds inTime reason : Bool) :
    s64Outcome grounds (s64EstOk true false) inTime reason ≠ "valid_in_time" := by
  cases grounds <;> cases inTime <;> cases reason <;> simp [s64Outcome, s64EstOk]

theorem s64_missing_year_steps_down_tier1
    (notice filing : YMD) (isEst retEnc grounds reason : Bool)
    (holDays weatherDays covYears : List Nat)
    (effDay steps : Nat) (res : S64Result) (yMissing : Nat)
    (hRoll : rolloverDayNum holDays weatherDays rolloverFuel (toDayNum (addMonths notice s64WindowMonths)) = some (effDay, steps))
    (hEval : evalS64Core notice filing isEst retEnc grounds reason holDays weatherDays covYears = .ok res)
    (hIn : yMissing ∈ spanYears (addMonths notice s64WindowMonths).year (fromDayNum effDay).year)
    (hNotCov : (distinctSortedNats covYears).contains yMissing = false) :
    res.holidayCoverageComplete = false ∧ res.verificationTier = .tier1OfficialVectors := by
  unfold evalS64Core nextOpenDay at hEval
  simp only [hRoll, bind, Except.bind, Except.ok.injEq] at hEval
  subst hEval
  have hAllFalse :
      (spanYears (addMonths notice s64WindowMonths).year (fromDayNum effDay).year).all
        (fun y => (distinctSortedNats covYears).contains y) = false := by
    rw [List.all_eq_false]
    exact ⟨yMissing, hIn, by simp only [hNotCov, Bool.false_eq_true, not_false_eq_true]⟩
  constructor
  · exact hAllFalse
  · dsimp only [tierForFlags]
    rw [hAllFalse]
    rfl

theorem s66_appeal_on_or_after_2016_reform_gets_25k_leave
    (appealDt : YMD) (decDt? : Option YMD) (csPre2016 : Bool)
    (hGe : borReformCutoff.toKey ≤ appealDt.toKey) :
    let info := borReformInfo appealDt decDt? csPre2016
    info.post2016 = some true ∧
      info.costsCapCents? = some costsCapPost2016Cents ∧
      info.s69Regime = "leave_to_appeal_cfi_1m_ca_14d" ∧
      info.caRefusalDays? = some s69CaRefusalWindowDays := by
  unfold borReformInfo
  have hT : decide (borReformCutoff.toKey ≤ appealDt.toKey) = true := decide_eq_true hGe
  simp [hT]

theorem s66_pre_2016_missing_decision_date_fails_closed
    (appealDt : YMD) (csPre2016 : Bool)
    (hLt : appealDt.toKey < borReformCutoff.toKey) :
    let info := borReformInfo appealDt none csPre2016
    info.post2016 = none ∧
      info.costsCapCents? = none ∧
      info.s69Regime = "indeterminate_missing_bor_decision_date" ∧
      info.stepDown = true := by
  unfold borReformInfo
  have hF : decide (borReformCutoff.toKey ≤ appealDt.toKey) = false := decide_eq_false (by omega)
  simp [hF]

theorem s66_valid_in_time_iff (enclosuresOk served inTime reason : Bool) :
    s66Outcome enclosuresOk served inTime reason = "valid_in_time" ↔
      enclosuresOk = true ∧ served = true ∧ inTime = true := by
  cases enclosuresOk <;> cases served <;> cases inTime <;> cases reason <;> simp [s66Outcome]

theorem s66_missing_enclosure_or_service_invalid (inTime reason : Bool) :
    s66Outcome false true inTime reason = "invalid_missing_enclosures_s66_1" ∧
      s66Outcome true false inTime reason = "invalid_not_served_s66_2" := by
  cases inTime <;> cases reason <;> simp [s66Outcome]

theorem s70a_raw_deadline_is_max_of_limbs (sixYearRaw sixMonthRaw : YMD) :
    let res := s70aRawDeadline sixYearRaw sixMonthRaw
    sixYearRaw.toKey ≤ res.1.toKey ∧ sixMonthRaw.toKey ≤ res.1.toKey ∧
      (res.1 = sixYearRaw ∨ res.1 = sixMonthRaw) := by
  unfold s70aRawDeadline
  by_cases h : sixMonthRaw.toKey ≤ sixYearRaw.toKey
  · simp [h]
  · simp [h]; omega

theorem s70a_eligible_iff_all_gates (inTime : Bool) (k : ErrorKind) (prevailing : Bool) :
    s70aEffectiveOutcome inTime k prevailing = "eligible_s70a_correction" ↔
      inTime = true ∧ k ≠ .legalInterpretationOnly ∧ (k = .returnErrorOrOmission → prevailing = false) := by
  cases inTime <;> cases k <;> cases prevailing <;> simp [s70aEffectiveOutcome, s70aPrevailingBars]

theorem s70a_arithmetical_error_ignores_prevailing_practice (inTime prevailing : Bool) :
    s70aPrevailingBars .arithmeticalError prevailing = false ∧
      s70aEffectiveOutcome inTime .arithmeticalError prevailing = s70aEffectiveOutcome inTime .arithmeticalError false := by
  cases inTime <;> cases prevailing <;> simp [s70aPrevailingBars, s70aEffectiveOutcome]

theorem s82b_under_21d_notice_defective_while_21d_valid (days : Nat) :
    (days < s82aMinRepDays → s82aNoticeWindowValid false days = false) ∧
      (s82aMinRepDays ≤ days → s82aNoticeWindowValid false days = true) := by
  constructor
  · intro hLt; simp [s82aNoticeWindowValid, show ¬ s82aMinRepDays ≤ days by omega]
  · intro hGe; simp [s82aNoticeWindowValid, hGe]

theorem s82b_missing_assessment_copy_or_enclosure_invalid
    (hasGrounds imminent hasNoiCopy submittedReps hasRepsCopy served appInTime reason : Bool) :
    s82bOutcome true false (s82bEnclosuresComplete false hasGrounds imminent hasNoiCopy submittedReps hasRepsCopy) served appInTime reason =
        "appeal_invalid_missing_assessment_copy_s82b_1a" ∧
      s82bOutcome true true false served appInTime reason = "appeal_invalid_missing_enclosures_s82b_1" ∧
      s82bOutcome true true true false appInTime reason = "appeal_invalid_not_served_s82b_2" := by
  cases served <;> cases appInTime <;> cases reason <;> simp [s82bOutcome]

theorem s82b_imminent_departure_bypasses_s82a_4_notice
    (hasAssessCopy hasGrounds hasNoiCopy submittedReps hasRepsCopy : Bool) (days : Nat) :
    s82aNoticeWindowValid true days = true ∧
      s82bEnclosuresComplete hasAssessCopy hasGrounds true hasNoiCopy submittedReps hasRepsCopy =
        s82bEnclosuresComplete hasAssessCopy hasGrounds true true submittedReps hasRepsCopy := by
  simp [s82aNoticeWindowValid, s82bEnclosuresComplete]

theorem s82b_valid_in_time_iff (repValid hasAssessCopy enclosuresOk served appInTime reason : Bool) :
    s82bOutcome repValid hasAssessCopy enclosuresOk served appInTime reason = "appeal_valid_direct_bor_s82b" ↔
      repValid = true ∧ hasAssessCopy = true ∧ enclosuresOk = true ∧ served = true ∧ appInTime = true := by
  cases repValid <;> cases hasAssessCopy <;> cases enclosuresOk <;> cases served <;> cases appInTime <;> cases reason <;> simp [s82bOutcome]

/-! ## Strict CLI Parsers & JSON Encoders -/

private def jNull : String := "null"

private def jOpt (f : α → String) : Option α → String
  | some v => f v
  | none => jNull

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if s.isEmpty || !s.all Char.isDigit || (s.length > 1 && s.startsWith "0") then
    .error s!"Invalid integer for {field}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{field} out of range [{lo}, {hi}]: {n}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseOptBoolStrict (field s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none
  else do
    let b ← parseBoolStrict field s
    .ok (some b)

private def parseIsoStrict (field s : String) : Except String YMD :=
  if s.isEmpty || !s.all (fun c => c.isDigit || c == '-') then
    .error s!"Invalid ISO date for {field}: {s}"
  else
    match parseISO s with
    | none => .error s!"Invalid ISO date for {field}: {s}"
    | some d =>
      if d.toISO != s then
        .error s!"{field} must use canonical YYYY-MM-DD: {s}"
      else if d.toKey > lastAllowedDate.toKey then
        .error s!"{field} must be no later than {lastAllowedDate.toISO}."
      else .ok d

private def parseOptIsoStrict (field s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseIsoStrict field s
    .ok (some d)

private def parseYoaStrict (s : String) : Except String (Nat × String) :=
  if s.length != 7 then
    .error "year_of_assessment must use exact 'YYYY/YY' format."
  else
    match s.splitOn "/" with
    | [p1, p2] =>
      if p1.length != 4 || p2.length != 2 || !p1.all Char.isDigit || !p2.all Char.isDigit then
        .error "year_of_assessment must use ASCII digits in 'YYYY/YY' format."
      else
        match p1.toNat?, p2.toNat? with
        | some sy, some ey =>
          if sy < 1990 || sy > 2090 || ey != (sy + 1) % 100 then
            .error "year_of_assessment must span 1990/91..2090/91 with consistent YY suffix."
          else .ok (sy, s)
        | _, _ => .error "year_of_assessment invalid digits."
    | _ => .error "year_of_assessment must use exact 'YYYY/YY' format."

private def parseDateCsvStrict (field s : String) : Except String (List YMD) :=
  if s == "-" || s.isEmpty then .ok []
  else (s.splitOn ",").mapM (fun item => parseIsoStrict field item)

private def parseYearCsvStrict (field s : String) : Except String (List Nat) :=
  if s == "-" || s.isEmpty then .ok []
  else (s.splitOn ",").mapM (fun item => parseNatBounded field item 1900 2100)

private def parseWeatherArgs (countStr : String) (rest : List String) : Except String (List YMD) := do
  let cnt ← parseNatBounded "severe_weather_dates_count" countStr 0 maxWeatherDates
  if rest.length != cnt then
    throw s!"Expected {cnt} severe_weather_dates, got {rest.length}."
  rest.mapM (fun d => parseIsoStrict "severe_weather_dates" d)

private def borReformFields (ref : BorReformInfo) : List (String × String) := [
  ("post_2016_bor_reform", jOpt jBool ref.post2016),
  ("bor_costs_cap_cents", jOpt jNat ref.costsCapCents?),
  ("s69_appeal_regime", jStr ref.s69Regime),
  ("s69_ca_refusal_window_days", jOpt jNat ref.caRefusalDays?)
]

private def encodeS64 (r : S64Result) : String :=
  let thms := if r.verificationTier == .tier3Lean4Proved then s64LeanTheorems else []
  jObj [
    ("ok", jBool true),
    ("mode", jStr "s64_objection"),
    ("verification_tier", jStr r.verificationTier.toSlug),
    ("lean_theorems", jArr (thms.map jStr)),
    ("rule_id", jStr "cap112.s64_objection"),
    ("section", jStr "Cap. 112 s. 64(1)"),
    ("notice_date", jStr r.noticeDate.toISO),
    ("filing_date", jStr r.filingDate.toISO),
    ("raw_deadline", jStr r.rawDeadline.toISO),
    ("effective_deadline", jStr r.effectiveDeadline.toISO),
    ("rollover_days", jNat r.rolloverDays),
    ("in_time", jBool r.inTime),
    ("estimated_return_ok", jBool r.estimatedReturnOk),
    ("valid_without_extension", jBool r.validWithoutExtension),
    ("outcome", jStr r.outcome),
    ("tax_payable_despite_objection", jBool true),
    ("holdover_requires_s71_2_order", jBool true),
    ("s70_final_if_unaccepted", jBool r.s70Final),
    ("related_tool", jStr "hk_provisional_tax_holdover_eval"),
    ("holiday_coverage_years", jArr (r.holidayCoverageYears.map jNat)),
    ("holiday_coverage_complete", jBool r.holidayCoverageComplete)
  ]

private def encodeS66 (r : S66Result) : String :=
  let thms := if r.verificationTier == .tier3Lean4Proved then s66LeanTheorems else []
  jObj ([
    ("ok", jBool true),
    ("mode", jStr "s66_bor_appeal"),
    ("verification_tier", jStr r.verificationTier.toSlug),
    ("lean_theorems", jArr (thms.map jStr)),
    ("rule_id", jStr "cap112.s66_bor_appeal"),
    ("section", jStr "Cap. 112 ss. 66(1)-(2), 67, 68(9), 69, Sch. 5 Pt. 1 & Sch. 35 ss. 2-3"),
    ("determination_date", jStr r.determinationDate.toISO),
    ("appeal_date", jStr r.appealDate.toISO),
    ("raw_deadline", jStr r.rawDeadline.toISO),
    ("effective_deadline", jStr r.effectiveDeadline.toISO),
    ("rollover_days", jNat r.rolloverDays),
    ("in_time", jBool r.inTime),
    ("enclosures_complete", jBool r.enclosuresComplete),
    ("outcome", jStr r.outcome),
    ("s67_transfer_notice_days", jNat s67TransferNoticeDays)
  ] ++ borReformFields r.reform ++ [
    ("holiday_coverage_years", jArr (r.holidayCoverageYears.map jNat)),
    ("holiday_coverage_complete", jBool r.holidayCoverageComplete)
  ])

private def encodeS70a (r : S70aResult) : String :=
  let thms := if r.verificationTier == .tier3Lean4Proved then s70aLeanTheorems else []
  jObj [
    ("ok", jBool true),
    ("mode", jStr "s70a_error_claim"),
    ("verification_tier", jStr r.verificationTier.toSlug),
    ("lean_theorems", jArr (thms.map jStr)),
    ("rule_id", jStr "cap112.s70a_error_claim"),
    ("section", jStr "Cap. 112 s. 70A(1)-(2)"),
    ("year_of_assessment", jStr r.yoa),
    ("yoa_end_date", jStr r.yoaEndDate.toISO),
    ("six_year_raw_deadline", jStr r.sixYearRaw.toISO),
    ("six_month_raw_deadline", jStr r.sixMonthRaw.toISO),
    ("governing_limb", jStr r.governingLimb),
    ("raw_deadline", jStr r.rawDeadline.toISO),
    ("effective_deadline", jStr r.effectiveDeadline.toISO),
    ("rollover_days", jNat r.rolloverDays),
    ("in_time", jBool r.inTime),
    ("error_kind", jStr r.errorKind.toSlug),
    ("eligible_error_kind", jBool r.eligibleErrorKind),
    ("prevailing_practice_bars", jBool r.prevailingPracticeBars),
    ("outcome", jStr r.outcome),
    ("refusal_objection_window_months", jNat s70aRefusalObjMonths),
    ("holiday_coverage_years", jArr (r.holidayCoverageYears.map jNat)),
    ("holiday_coverage_complete", jBool r.holidayCoverageComplete)
  ]

private def encodeS82b (r : S82bResult) : String :=
  let thms := if r.verificationTier == .tier3Lean4Proved then s82bLeanTheorems else []
  jObj ([
    ("ok", jBool true),
    ("mode", jStr "s82b_penalty_appeal"),
    ("verification_tier", jStr r.verificationTier.toSlug),
    ("lean_theorems", jArr (thms.map jStr)),
    ("rule_id", jStr "cap112.s82b_penalty_appeal"),
    ("section", jStr "Cap. 112 ss. 82A(4)-(4A), 82B(1)-(3), 68(9), 69, Sch. 5 Pt. 1 & Sch. 35 ss. 2-3"),
    ("imminent_departure_s82a_4a", jBool r.imminentDeparture),
    ("min_representation_raw_date", jOpt (fun d => jStr d.toISO) r.minRepRawDate?),
    ("taxpayer_effective_rep_deadline", jOpt (fun d => jStr d.toISO) r.taxpayerEffRepDeadline?),
    ("representation_window_days", jOpt jNat r.repWindowDays?),
    ("representation_notice_valid", jBool r.repNoticeValid),
    ("appeal_raw_deadline", jStr r.appealRawDeadline.toISO),
    ("appeal_effective_deadline", jStr r.appealEffDeadline.toISO),
    ("appeal_rollover_days", jNat r.appealRolloverDays),
    ("appeal_in_time", jBool r.appealInTime),
    ("enclosures_complete", jBool r.enclosuresComplete),
    ("outcome", jStr r.outcome),
    ("related_tool", jStr "hk_provisional_tax_holdover_eval")
  ] ++ borReformFields r.reform ++ [
    ("holiday_coverage_years", jArr (r.holidayCoverageYears.map jNat)),
    ("holiday_coverage_complete", jBool r.holidayCoverageComplete)
  ])

private def evalS64Cli : List String → Except String String
  | noticeStr :: filingStr :: isEstStr :: retEncStr :: groundsStr :: reasonStr ::
    holsStr :: covStr :: wCountStr :: wRest => do
    let notice ← parseIsoStrict "notice_date" noticeStr
    let filing ← parseIsoStrict "filing_date" filingStr
    if filing.toKey < notice.toKey then throw "filing_date must be on or after notice_date."
    let isEst ← parseBoolStrict "is_estimated_s59_3" isEstStr
    let retEnc ← parseBoolStrict "return_enclosed" retEncStr
    let grounds ← parseBoolStrict "grounds_stated_precisely" groundsStr
    let reason ← parseBoolStrict "reasonable_cause" reasonStr
    let holDates ← parseDateCsvStrict "holidays" holsStr
    let covYears ← parseYearCsvStrict "holiday_coverage_years" covStr
    let weather ← parseWeatherArgs wCountStr wRest
    let res ← evalS64Core notice filing isEst retEnc grounds reason (holDates.map toDayNum) (weather.map toDayNum) covYears
    .ok (encodeS64 res)
  | _ => .error "Invalid s64_objection argument count."

private def evalS66Cli : List String → Except String String
  | detStr :: appStr :: hasDetStr :: hasRfStr :: hasGrStr :: servedStr :: reasonStr ::
    decStr :: csPreStr :: holsStr :: covStr :: wCountStr :: wRest => do
    let det ← parseIsoStrict "determination_date" detStr
    let app ← parseIsoStrict "appeal_date" appStr
    if app.toKey < det.toKey then throw "appeal_date must be on or after determination_date."
    let hasDet ← parseBoolStrict "has_determination_copy" hasDetStr
    let hasRf ← parseBoolStrict "has_reasons_and_facts" hasRfStr
    let hasGr ← parseBoolStrict "has_grounds_statement" hasGrStr
    let served ← parseBoolStrict "served_on_commissioner" servedStr
    let reason ← parseBoolStrict "reasonable_cause" reasonStr
    let decDt? ← parseOptIsoStrict "bor_decision_date" decStr
    match decDt? with
    | some d => if d.toKey < app.toKey then throw "bor_decision_date must be on or after appeal_date."
    | none => pure ()
    let csPre? ← parseOptBoolStrict "case_stated_applied_before_2016_04_01" csPreStr
    if csPre?.isSome then
      match decDt? with
      | some d => if borReformCutoff.toKey ≤ d.toKey then throw "case_stated_applied_before_2016_04_01 only valid before 2016-04-01."
      | none => throw "case_stated_applied_before_2016_04_01 requires bor_decision_date."
    let holDates ← parseDateCsvStrict "holidays" holsStr
    let covYears ← parseYearCsvStrict "holiday_coverage_years" covStr
    let weather ← parseWeatherArgs wCountStr wRest
    let res ← evalS66Core det app hasDet hasRf hasGr served reason decDt? (csPre?.getD false)
      (holDates.map toDayNum) (weather.map toDayNum) covYears
    .ok (encodeS66 res)
  | _ => .error "Invalid s66_bor_appeal argument count."

private def evalS70aCli : List String → Except String String
  | yoaStr :: servedStr :: claimStr :: errStr :: prevStr ::
    holsStr :: covStr :: wCountStr :: wRest => do
    let (sy, yoa) ← parseYoaStrict yoaStr
    let served ← parseIsoStrict "notice_served_date" servedStr
    let yoaStart : YMD := { year := sy, month := 4, day := 1 }
    if served.toKey < yoaStart.toKey then throw "notice_served_date must be on or after YoA start (YYYY-04-01)."
    let claim ← parseIsoStrict "claim_date" claimStr
    if claim.toKey < served.toKey then throw "claim_date must be on or after notice_served_date."
    let errKind ← match parseErrorKind errStr with
      | some k => .ok k
      | none => .error s!"Invalid error_kind: {errStr}"
    let prev ← parseBoolStrict "matches_prevailing_practice" prevStr
    let holDates ← parseDateCsvStrict "holidays" holsStr
    let covYears ← parseYearCsvStrict "holiday_coverage_years" covStr
    let weather ← parseWeatherArgs wCountStr wRest
    let res ← evalS70aCore sy yoa served claim errKind prev (holDates.map toDayNum) (weather.map toDayNum) covYears
    .ok (encodeS70a res)
  | _ => .error "Invalid s70a_error_claim argument count."

private def evalS82bCli : List String → Except String String
  | immStr :: noiStr :: repStr :: hasNoiStr :: subRepsStr :: hasRepsStr ::
    atStr :: appStr :: hasAssessStr :: hasGrStr :: servedStr :: reasonStr ::
    decStr :: csPreStr :: holsStr :: covStr :: wCountStr :: wRest => do
    let imminent ← parseBoolStrict "imminent_departure_s82a_4a" immStr
    let noiDt? ← parseOptIsoStrict "notice_of_intention_date" noiStr
    let repDue? ← parseOptIsoStrict "representation_due_date" repStr
    let hasNoi? ← parseOptBoolStrict "has_intention_notice_copy" hasNoiStr
    let subReps ← parseBoolStrict "submitted_representations" subRepsStr
    let hasReps? ← parseOptBoolStrict "has_written_reps_copy" hasRepsStr
    let atDt ← parseIsoStrict "additional_tax_notice_date" atStr
    let appDt ← parseIsoStrict "appeal_date" appStr
    if appDt.toKey < atDt.toKey then throw "appeal_date must be on or after additional_tax_notice_date."
    if imminent then
      if noiDt?.isSome || repDue?.isSome || hasNoi?.isSome then
        throw "Omit s. 82A(4) notice fields when imminent_departure_s82a_4a is true."
    else
      match noiDt?, repDue?, hasNoi? with
      | some n, some r, some _ =>
        if r.toKey < n.toKey then throw "representation_due_date must be on or after notice_of_intention_date."
        if atDt.toKey < n.toKey then throw "additional_tax_notice_date must be on or after notice_of_intention_date."
      | _, _, _ => throw "Missing s. 82A(4) notice fields."
    if subReps && hasReps?.isNone then throw "Missing has_written_reps_copy when submitted_representations is true."
    if !subReps && hasReps?.isSome then throw "Omit has_written_reps_copy when submitted_representations is false."
    let hasAssess ← parseBoolStrict "has_assessment_notice_copy" hasAssessStr
    let hasGr ← parseBoolStrict "has_grounds_statement" hasGrStr
    let served ← parseBoolStrict "served_on_commissioner" servedStr
    let reason ← parseBoolStrict "reasonable_cause" reasonStr
    let decDt? ← parseOptIsoStrict "bor_decision_date" decStr
    match decDt? with
    | some d => if d.toKey < appDt.toKey then throw "bor_decision_date must be on or after appeal_date."
    | none => pure ()
    let csPre? ← parseOptBoolStrict "case_stated_applied_before_2016_04_01" csPreStr
    if csPre?.isSome then
      match decDt? with
      | some d => if borReformCutoff.toKey ≤ d.toKey then throw "case_stated_applied_before_2016_04_01 only valid before 2016-04-01."
      | none => throw "case_stated_applied_before_2016_04_01 requires bor_decision_date."
    let holDates ← parseDateCsvStrict "holidays" holsStr
    let covYears ← parseYearCsvStrict "holiday_coverage_years" covStr
    let weather ← parseWeatherArgs wCountStr wRest
    let res ← evalS82bCore imminent noiDt? repDue? (hasNoi?.getD false) subReps (hasReps?.getD false)
      atDt appDt hasAssess hasGr served reason decDt? (csPre?.getD false)
      (holDates.map toDayNum) (weather.map toDayNum) covYears
    .ok (encodeS82b res)
  | _ => .error "Invalid s82b_penalty_appeal argument count."

def evalObjectionAppealCli : List String → Except String String
  | "s64_objection" :: rest => evalS64Cli rest
  | "s66_bor_appeal" :: rest => evalS66Cli rest
  | "s70a_error_claim" :: rest => evalS70aCli rest
  | "s82b_penalty_appeal" :: rest => evalS82bCli rest
  | _ => .error "Usage: hk-rules cap112-objection-appeal <s64_objection|s66_bor_appeal|s70a_error_claim|s82b_penalty_appeal> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap112-objection-appeal", fun args => runCli (evalObjectionAppealCli args))
]

end HKRules.Rules.IRD.ObjectionAppealS64S66
