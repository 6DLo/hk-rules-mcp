/-
  HKRules.Rules.Cap57.LeaveAndSmw
  Clean-room formalization of Employment Ordinance (Cap. 57) s.39, s.41AA & s.49A
  and Minimum Wage Ordinance (Cap. 608) Schedule 3 (Issue #87):
  - Phased statutory holiday schedule reaching 17 days by 2030 (Cap. 57 s.39)
  - Paid annual leave entitlement 7 to 14 days by completed years of service (Cap. 57 s.41AA)
  - Pinned Cap. 608 SMW hourly rates and Cap. 57 s.49A monthly hours-recording caps:
    * 2023-05-01 .. 2025-04-30: HK$40/hr (4000 cents), HK$16,300/mo cap (1630000 cents)
    * 2025-05-01 .. 2026-04-30: HK$42.10/hr (4210 cents), HK$17,200/mo cap (1720000 cents)
    * >= 2026-05-01:            HK$43.10/hr (4310 cents), HK$17,600/mo cap (1760000 cents)
  - Exact integer tenth-hour SMW floor rounding `(countableHoursTenths * smwRateCents + 5) / 10`
  - Cap. 57 s.49A(3A) non-monthly pro-rata recording cap and cross-multiplied threshold test
  - Cap. 608 s.7 statutory exemptions (live-in domestic workers and specified student interns)
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap57.LeaveAndSmw

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Earliest evaluation date supported by the pinned Cap. 608 SMW schedule: 1 May 2023. -/
def cap608ScheduleStartCutoff : YMD :=
  { year := 2023, month := 5, day := 1 }

/-- Cap. 608 SMW HK$42.10/hr & Cap. 57 s.49A HK$17,200/mo recording cap effective date: 1 May 2025. -/
def cap608May2025Cutoff : YMD :=
  { year := 2025, month := 5, day := 1 }

/-- Cap. 608 SMW HK$43.10/hr & Cap. 57 s.49A HK$17,600/mo recording cap effective date: 1 May 2026. -/
def cap608May2026Cutoff : YMD :=
  { year := 2026, month := 5, day := 1 }

/-- Cap. 608 s.7 statutory exemption categories for SMW & s.49A hours recording. -/
inductive ExemptionType where
  | none
  | liveInDomesticWorker
  | specifiedStudentIntern
  deriving Repr, DecidableEq

/-- Canonical wire slug matching `LEAVE_SMW_EXEMPTIONS` in `hk_rules_mcp/engine.py`. -/
def ExemptionType.toSlug : ExemptionType → String
  | .none => "none"
  | .liveInDomesticWorker => "live_in_domestic_worker"
  | .specifiedStudentIntern => "specified_student_intern"

/-- Parse a canonical wire slug into an `ExemptionType`. -/
def parseExemptionType (s : String) : Option ExemptionType :=
  match s.trimAscii.toString with
  | "none" => some .none
  | "live_in_domestic_worker" => some .liveInDomesticWorker
  | "specified_student_intern" => some .specifiedStudentIntern
  | _ => Option.none

/--
  Cap. 57 s.39 & Employment (Amendment) Ordinance 2021 phased statutory holiday count by year:
  12 (< 2022), 13 (2022-2023), 14 (2024-2025), 15 (2026-2027), 16 (2028-2029), 17 (>= 2030).
-/
def cap57StatutoryHolidayCount (year : Nat) : Nat :=
  if year < 2022 then
    12
  else if year ≤ 2023 then
    13
  else if year ≤ 2025 then
    14
  else if year ≤ 2027 then
    15
  else if year ≤ 2029 then
    16
  else
    17

/--
  Cap. 57 s.41AA statutory paid annual leave days by completed years of continuous service:
  0 (< 1 yr), 7 (1-2 yrs), 8..13 (3..8 yrs), 14 (>= 9 yrs).
-/
def cap57AnnualLeaveDays (completedYears : Nat) : Nat :=
  if completedYears < 1 then
    0
  else if completedYears ≤ 2 then
    7
  else if completedYears ≥ 9 then
    14
  else
    5 + completedYears

/-- Cap. 608 Schedule 3 SMW hourly rate in exact HK cents for `evalDate >= 2023-05-01`. -/
def evalSmwHourlyRateCents (evalDate : YMD) : Cents :=
  let dKey := evalDate.toKey
  if dKey < 20250501 then
    4000
  else if dKey < 20260501 then
    4210
  else
    4310

/-- Cap. 57 s.49A Ninth Schedule monthly hours-recording exemption cap in exact HK cents. -/
def evalHoursRecordingMonthlyCapCents (evalDate : YMD) : Cents :=
  let dKey := evalDate.toKey
  if dKey < 20250501 then
    1630000
  else if dKey < 20260501 then
    1720000
  else
    1760000

/-- Input parameters for Cap. 57 holidays/annual leave & Cap. 608 SMW evaluation. -/
structure LeaveSmwInput where
  evaluationDate : YMD
  dutyHoursTenths : Nat
  wagesPayableForPeriodCents : Cents
  completedYearsOfService : Nat := 0
  mealBreakHoursTenths : Nat := 0
  mealBreakOnDutyOrContractual : Bool := false
  isMonthlyWagePeriod : Bool := true
  wagePeriodDays : Option Nat := Option.none
  exemptionType : ExemptionType := .none
  deriving Repr, DecidableEq

/-- Verified evaluation verdict mirroring `eval_leave_smw` in `hk_rules_mcp/engine.py`. -/
structure LeaveSmwResult where
  evaluationDateUsed : YMD
  regimeApplied : String
  exemptionType : ExemptionType
  statutoryHolidayCount : Nat
  annualLeaveDays : Nat
  smwHourlyRateCents : Cents
  smwHourlyRateHkd : String
  countableHoursTenths : Nat
  smwMinimumWageFloorCents : Cents
  smwMinimumWageFloorHkd : String
  wagesPayableForPeriodCents : Cents
  smwTopUpRequiredCents : Cents
  isSmwCompliant : Bool
  isMonthlyWagePeriod : Bool
  wagePeriodDays : Option Nat
  hoursRecordingMonthlyCapCents : Cents
  recordingCapEffectiveCents : Cents
  employerMustRecordHours : Bool
  deriving Repr, DecidableEq

/-- Validate domain boundaries matching `eval_leave_smw` in `hk_rules_mcp/engine.py`. -/
def validateLeaveSmwInput (inp : LeaveSmwInput) : Except String Unit := do
  match inp.wagePeriodDays with
  | some d =>
    if d < 1 || d > 31 then
      .error "wage_period_days must be an integer between 1 and 31."
  | Option.none =>
    if !inp.isMonthlyWagePeriod then
      .error "wage_period_days (1-31) is required when is_monthly_wage_period is False (Cap. 57 s.49A(3A) pro-rata recording cap)"
  if inp.evaluationDate.toKey < 20230501 then
    .error "Pinned Cap. 608 SMW schedule requires evaluation_date >= 2023-05-01."
  .ok ()

/-- Full deterministic evaluator for Cap. 57 s.39 / s.41AA / s.49A & Cap. 608 SMW. -/
def evalLeaveSmw (inp : LeaveSmwInput) : LeaveSmwResult :=
  let year := inp.evaluationDate.year
  let smwRateCents := evalSmwHourlyRateCents inp.evaluationDate
  let recCapCents := evalHoursRecordingMonthlyCapCents inp.evaluationDate
  let daysInEvalMonth := daysInMonth inp.evaluationDate.year inp.evaluationDate.month
  let wDays := inp.wagePeriodDays.getD 0
  let proRataCapCents :=
    if inp.isMonthlyWagePeriod then
      recCapCents
    else
      (recCapCents * wDays) / daysInEvalMonth
  let holidayCount := cap57StatutoryHolidayCount year
  let annualLeaveDays := cap57AnnualLeaveDays inp.completedYearsOfService
  let countableHoursTenths :=
    inp.dutyHoursTenths +
      (if inp.mealBreakOnDutyOrContractual then inp.mealBreakHoursTenths else 0)
  let (smwFloorCents, topUpCents, isCompliant, mustRecord) :=
    match inp.exemptionType with
    | .liveInDomesticWorker | .specifiedStudentIntern =>
      (0, 0, true, false)
    | .none =>
      let floorCents := (countableHoursTenths * smwRateCents + 5) / 10
      let topUp := floorCents - inp.wagesPayableForPeriodCents
      let compliant := decide (inp.wagesPayableForPeriodCents ≥ floorCents)
      let recReq :=
        if inp.isMonthlyWagePeriod then
          decide (inp.wagesPayableForPeriodCents < recCapCents)
        else
          decide (inp.wagesPayableForPeriodCents * daysInEvalMonth < recCapCents * wDays)
      (floorCents, topUp, compliant, recReq)
  let regime :=
    s!"Cap. 57 s.39 ({holidayCount} statutory holidays in {year}), s.41AA Annual Leave & " ++
      s!"Cap. 608 SMW ({formatHKD smwRateCents}/hr; s.49A {formatHKD recCapCents}/mo recording cap)"
  {
    evaluationDateUsed := inp.evaluationDate
    regimeApplied := regime
    exemptionType := inp.exemptionType
    statutoryHolidayCount := holidayCount
    annualLeaveDays := annualLeaveDays
    smwHourlyRateCents := smwRateCents
    smwHourlyRateHkd := formatHKD smwRateCents
    countableHoursTenths := countableHoursTenths
    smwMinimumWageFloorCents := smwFloorCents
    smwMinimumWageFloorHkd := formatHKD smwFloorCents
    wagesPayableForPeriodCents := inp.wagesPayableForPeriodCents
    smwTopUpRequiredCents := topUpCents
    isSmwCompliant := isCompliant
    isMonthlyWagePeriod := inp.isMonthlyWagePeriod
    wagePeriodDays := inp.wagePeriodDays
    hoursRecordingMonthlyCapCents := recCapCents
    recordingCapEffectiveCents := proRataCapCents
    employerMustRecordHours := mustRecord
  }

/--
  Theorem 1 (Cap. 57 s.39 phased statutory holiday monotonicity and 2030 convergence):
  `cap57StatutoryHolidayCount` is monotonically non-decreasing in calendar year, bounded
  within `[12, 17]`, and reaches `17` statutory holidays for every year `>= 2030`.
-/
theorem statutory_holidays_monotone_and_reaches_17_by_2030 (y1 y2 y : Nat) :
    (y1 ≤ y2 → cap57StatutoryHolidayCount y1 ≤ cap57StatutoryHolidayCount y2) ∧
      (12 ≤ cap57StatutoryHolidayCount y ∧ cap57StatutoryHolidayCount y ≤ 17) ∧
      (y ≥ 2030 → cap57StatutoryHolidayCount y = 17) := by
  unfold cap57StatutoryHolidayCount
  refine ⟨?_, ?_, ?_⟩
  · intro h
    by_cases ha1 : y1 < 2022 <;> by_cases ha2 : y1 ≤ 2023 <;> by_cases ha3 : y1 ≤ 2025 <;>
      by_cases ha4 : y1 ≤ 2027 <;> by_cases ha5 : y1 ≤ 2029 <;>
    by_cases hb1 : y2 < 2022 <;> by_cases hb2 : y2 ≤ 2023 <;> by_cases hb3 : y2 ≤ 2025 <;>
      by_cases hb4 : y2 ≤ 2027 <;> by_cases hb5 : y2 ≤ 2029 <;>
    simp only [ha1, ha2, ha3, ha4, ha5, hb1, hb2, hb3, hb4, hb5, ↓reduceIte] <;> omega
  · by_cases hy1 : y < 2022 <;> by_cases hy2 : y ≤ 2023 <;> by_cases hy3 : y ≤ 2025 <;>
      by_cases hy4 : y ≤ 2027 <;> by_cases hy5 : y ≤ 2029 <;>
    simp only [hy1, hy2, hy3, hy4, hy5, ↓reduceIte] <;> omega
  · intro h
    have hy1 : ¬ (y < 2022) := by omega
    have hy2 : ¬ (y ≤ 2023) := by omega
    have hy3 : ¬ (y ≤ 2025) := by omega
    have hy4 : ¬ (y ≤ 2027) := by omega
    have hy5 : ¬ (y ≤ 2029) := by omega
    simp only [hy1, hy2, hy3, hy4, hy5, ↓reduceIte]

/--
  Theorem 2 (Cap. 57 s.41AA annual leave monotonicity and 7-to-14-day bounds):
  `cap57AnnualLeaveDays` is monotonically non-decreasing in completed years of service,
  equals `0` at `0` completed years, and stays within `[7, 14]` for all `c >= 1`.
-/
theorem annual_leave_monotone_and_bounded_7_to_14 (c1 c2 c : Nat) :
    (c1 ≤ c2 → cap57AnnualLeaveDays c1 ≤ cap57AnnualLeaveDays c2) ∧
      cap57AnnualLeaveDays 0 = 0 ∧
      (c ≥ 1 → 7 ≤ cap57AnnualLeaveDays c ∧ cap57AnnualLeaveDays c ≤ 14) := by
  unfold cap57AnnualLeaveDays
  refine ⟨?_, rfl, ?_⟩
  · intro h
    by_cases ha1 : c1 < 1 <;> by_cases ha2 : c1 ≤ 2 <;> by_cases ha3 : c1 ≥ 9 <;>
    by_cases hb1 : c2 < 1 <;> by_cases hb2 : c2 ≤ 2 <;> by_cases hb3 : c2 ≥ 9 <;>
    simp only [ha1, ha2, ha3, hb1, hb2, hb3, ↓reduceIte] <;> omega
  · intro h
    by_cases hc1 : c < 1 <;> by_cases hc2 : c ≤ 2 <;> by_cases hc3 : c ≥ 9 <;>
    simp only [hc1, hc2, hc3, ↓reduceIte] <;> omega

/--
  Theorem 3 (Cap. 608 SMW top-up floor restoration & compliance equivalence):
  For non-exempt employees (`exemptionType = .none`), adding `smwTopUpRequiredCents` to
  `wagesPayableForPeriodCents` always reaches at least `smwMinimumWageFloorCents`, and
  `smwTopUpRequiredCents = 0` holds if and only if `isSmwCompliant = true`.
-/
theorem smw_top_up_restores_exact_floor
    (inp : LeaveSmwInput)
    (hEx : inp.exemptionType = .none) :
    let r := evalLeaveSmw inp
    inp.wagesPayableForPeriodCents + r.smwTopUpRequiredCents ≥ r.smwMinimumWageFloorCents ∧
      (r.smwTopUpRequiredCents = 0 ↔ r.isSmwCompliant = true) := by
  dsimp only [evalLeaveSmw]
  rw [hEx]
  dsimp only []
  simp only [decide_eq_true_eq]
  unfold Cents at *
  constructor
  · omega
  · constructor <;> intro h <;> omega

/--
  Theorem 4 (Cap. 57 s.49A(3A) non-monthly cross-multiplication soundness & floor-truncation witness):
  For non-exempt employees on a non-monthly wage period (`isMonthlyWagePeriod = false`),
  `employerMustRecordHours = true` iff `wagesPayableCents * daysInEvalMonth < recCap * wagePeriodDays`,
  together with a concrete May 2026 14-day biweekly witness (`wages = 794838` cents, `recCap = 1760000`,
  `31` days in May 2026) where naive floor truncation `(1760000 * 14) / 31 = 794838` falsely yields
  `794838 < 794838 = false` while exact cross-multiplication (`24639978 < 24640000`) requires recording.
-/
theorem s49a_non_monthly_cross_multiplication_sound
    (inp : LeaveSmwInput)
    (wagePeriodDays : Nat)
    (hEx : inp.exemptionType = .none)
    (hNonMonthly : inp.isMonthlyWagePeriod = false)
    (hDays : inp.wagePeriodDays = some wagePeriodDays) :
    let r := evalLeaveSmw inp
    let daysInEvalMonth := daysInMonth inp.evaluationDate.year inp.evaluationDate.month
    let witness : LeaveSmwInput := {
      evaluationDate := { year := 2026, month := 5, day := 15 }
      dutyHoursTenths := 1000
      wagesPayableForPeriodCents := 794838
      isMonthlyWagePeriod := false
      wagePeriodDays := some 14
      exemptionType := .none
    }
    let rw := evalLeaveSmw witness
    (r.employerMustRecordHours = true ↔
      inp.wagesPayableForPeriodCents * daysInEvalMonth <
        r.hoursRecordingMonthlyCapCents * wagePeriodDays) ∧
      (rw.employerMustRecordHours = true ∧
        decide (witness.wagesPayableForPeriodCents <
          (rw.hoursRecordingMonthlyCapCents * 14) / daysInMonth 2026 5) = false) := by
  refine ⟨?_, ?_⟩
  · unfold evalLeaveSmw
    rw [hEx, hNonMonthly, hDays]
    dsimp [Option.getD]
    exact decide_eq_true_iff
  · decide

/--
  Theorem 5 (Cap. 608 s.7 statutory exemptions zero floor and hours-recording relief):
  Whenever `exemptionType ≠ .none` (`liveInDomesticWorker` or `specifiedStudentIntern`),
  the SMW floor and top-up are identically `0`, `isSmwCompliant = true`, and
  `employerMustRecordHours = false`.
-/
theorem smw_exempt_categories_zero_floor_and_no_recording
    (inp : LeaveSmwInput)
    (hExempt : inp.exemptionType ≠ .none) :
    let r := evalLeaveSmw inp
    r.smwMinimumWageFloorCents = 0 ∧
      r.smwTopUpRequiredCents = 0 ∧
      r.isSmwCompliant = true ∧
      r.employerMustRecordHours = false := by
  unfold evalLeaveSmw
  cases h : inp.exemptionType with
  | none =>
    exact False.elim (hExempt h)
  | liveInDomesticWorker =>
    exact ⟨rfl, rfl, rfl, rfl⟩
  | specifiedStudentIntern =>
    exact ⟨rfl, rfl, rfl, rfl⟩

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | Option.none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBool01Strict (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | Option.none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def jOptNat (opt : Option Nat) : String :=
  match opt with
  | some n => jNat n
  | Option.none => "null"

/-- Exported theorem identifiers for Proof-Carrying JSON receipts. -/
def leaveSmwLeanTheorems : List String := [
  "HKRules.Rules.Cap57.LeaveAndSmw.statutory_holidays_monotone_and_reaches_17_by_2030",
  "HKRules.Rules.Cap57.LeaveAndSmw.annual_leave_monotone_and_bounded_7_to_14",
  "HKRules.Rules.Cap57.LeaveAndSmw.smw_top_up_restores_exact_floor",
  "HKRules.Rules.Cap57.LeaveAndSmw.s49a_non_monthly_cross_multiplication_sound",
  "HKRules.Rules.Cap57.LeaveAndSmw.smw_exempt_categories_zero_floor_and_no_recording"
]

/--
  CLI handler matching:
  `hk-rules leave-smw <eval_date> <service_years> <duty_tenths> <meal_tenths> <meal_counted_0_or_1> <wages_cents> <is_monthly_0_or_1> <wage_days_or_0> <exemption_type>`
-/
def evalLeaveSmwCli
    (evalDateStr serviceYearsStr dutyTenthsStr mealTenthsStr mealCountedStr
      wagesCentsStr isMonthlyStr wageDaysStr exemptionStr : String) :
    Except String String := do
  let evalDt ← parseIsoStrict "evaluation_date" evalDateStr
  let serviceYears ← parseNatStrict "completed_years_of_service" serviceYearsStr
  let dutyTenths ← parseNatStrict "duty_hours_tenths" dutyTenthsStr
  let mealTenths ← parseNatStrict "meal_break_hours_tenths" mealTenthsStr
  let mealCounted ← parseBool01Strict "meal_break_on_duty_or_contractual" mealCountedStr
  let wagesCents ← parseNatStrict "wages_payable_for_period_cents" wagesCentsStr
  let isMonthly ← parseBool01Strict "is_monthly_wage_period" isMonthlyStr
  let trimmedWageDays := wageDaysStr.trimAscii.toString
  let wageDaysOpt ←
    if trimmedWageDays.isEmpty || trimmedWageDays == "0" || trimmedWageDays == "none" || trimmedWageDays == "null" then
      if isMonthly then
        .ok Option.none
      else
        .error "wage_period_days (1-31) is required when is_monthly_wage_period is False (Cap. 57 s.49A(3A) pro-rata recording cap)"
    else do
      let d ← parseNatStrict "wage_period_days" trimmedWageDays
      if d ≥ 1 && d ≤ 31 then
        .ok (some d)
      else
        .error "wage_period_days must be an integer between 1 and 31."
  let exemption ←
    match parseExemptionType exemptionStr with
    | some ex => .ok ex
    | Option.none => .error s!"Unsupported exemption_type: {exemptionStr}"
  let inp : LeaveSmwInput := {
    evaluationDate := evalDt
    dutyHoursTenths := dutyTenths
    wagesPayableForPeriodCents := wagesCents
    completedYearsOfService := serviceYears
    mealBreakHoursTenths := mealTenths
    mealBreakOnDutyOrContractual := mealCounted
    isMonthlyWagePeriod := isMonthly
    wagePeriodDays := wageDaysOpt
    exemptionType := exemption
  }
  validateLeaveSmwInput inp
  let r := evalLeaveSmw inp
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "cap57_cap608.holidays_leave_smw"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("evaluation_date_used", jStr r.evaluationDateUsed.toISO),
    ("regime_applied", jStr r.regimeApplied),
    ("exemption_type", jStr r.exemptionType.toSlug),
    ("statutory_holiday_count", jNat r.statutoryHolidayCount),
    ("annual_leave_days", jNat r.annualLeaveDays),
    ("smw_hourly_rate_cents", jNat r.smwHourlyRateCents),
    ("smw_hourly_rate_hkd", jStr r.smwHourlyRateHkd),
    ("countable_hours_tenths", jNat r.countableHoursTenths),
    ("smw_minimum_wage_floor_cents", jNat r.smwMinimumWageFloorCents),
    ("smw_minimum_wage_floor_hkd", jStr r.smwMinimumWageFloorHkd),
    ("wages_payable_for_period_cents", jNat r.wagesPayableForPeriodCents),
    ("smw_top_up_required_cents", jNat r.smwTopUpRequiredCents),
    ("is_smw_compliant", jBool r.isSmwCompliant),
    ("is_monthly_wage_period", jBool r.isMonthlyWagePeriod),
    ("wage_period_days", jOptNat r.wagePeriodDays),
    ("hours_recording_monthly_cap_cents", jNat r.hoursRecordingMonthlyCapCents),
    ("recording_cap_effective_cents", jNat r.recordingCapEffectiveCents),
    ("employer_must_record_hours", jBool r.employerMustRecordHours),
    ("lean_theorems", jArr (leaveSmwLeanTheorems.map jStr))
  ])

end HKRules.Rules.Cap57.LeaveAndSmw
