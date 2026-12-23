/-
  HKRules.Rules.Cap622.Nar1Deadline
  Companies Ordinance (Cap. 622 s.662), Companies (Fees) Regulation (Cap. 622K) and Interpretation and
  General Clauses Ordinance (Cap. 1 s.71(1)(b)): Form NAR1 annual return calendar model (issue #143).

  - Raw due date: return date (`anchor`) + 42 days (Cap. 622 s.662).
  - A non-holiday, non-severe-weather Saturday does NOT extend the 42-day period (Companies Registry rule).
  - Consecutive Sundays, gazetted public holidays and severe-weather days (Gale T8+ / Black Rainstorm) roll
    the due date forward to the next unblocked day, reusing `rolloverDayNum` from
    `HKRules.Rules.Cap117.StampingRollover` with `fuel := 90` (`MAX_ROLLOVER_DAYS` in `hk_rules_mcp/mcp_server.py`).
  - Late-delivery bands use the 3 / 6 / 9 calendar-month cutoffs from `addCalendarMonthsClamped`
    (`HKRules.Rules.Cap622.AgmDeadline`, same formula as `add_months_approx_calendar`), and these cutoffs
    are NOT rolled forward: Cap. 1 s.71(1)(b) only extends the 42-day prescribed time (maintainer decision
    on #143). Return date 2026-09-25 delivered on Monday 2026-12-28 stays in band 2 (HK$1,740) although
    the 3-month cutoff 2026-12-25 is Christmas Day.

  Every date comparison uses Hinnant day numbers (`toDayNum`), never `YMD.toKey`.

  After the examples come general theorems for every input: the effective due date is the next eligible
  filing day, a non-holiday Saturday on day 42 does not extend, a Sunday / holiday / severe-weather day 42
  rolls forward, the effective due date is monotone in the return date, and `none` means 91 consecutive
  blocked days (fuel 90). Then the band and fee theorems: on time iff band 0, late days clamped at zero,
  band and fee (all three company categories) monotone in the delivery date, and the unrolled 3 / 6 / 9-month
  cutoffs (a late delivery's band and fee do not depend on the holiday or severe-weather lists), with a
  kernel-checked boundary sweep around each cutoff.

  The closed examples use `decide +kernel`: plain `decide` first reduces the instance in the elaborator,
  which hits `maxRecDepth` on the 10-field verdict, while the kernel checks the same `Decidable` instance
  directly: the proof term is the same, no compiled code is trusted (no `Lean.ofReduceBool`), and
  `#print axioms` lists no axioms.
-/

import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap622.AgmDeadline
import HKRules.Rules.Cap622.AnnualReturn

namespace HKRules.Rules.Cap622.Nar1Deadline

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum dayOfWeek isSundayDay isSaturdayDay isBlockedDay
  rolloverDayNum stamping_rollover_idempotent_unblocked rollover_some_iff_next_eligible_within_fuel
  rollover_first_eligible_day rollover_monotone_in_raw rollover_none_iff_all_blocked_within_fuel)
open HKRules.Rules.Cap622.AgmDeadline (addCalendarMonthsClamped)
open HKRules.Rules.Cap622.AnnualReturn (CompanyCategory DeliveryBand evalNar1FeeCents
  nar1_private_fee_monotone nar1_guarantee_fee_monotone nar1_public_fee_monotone)

/-- Cap. 622 s.662: a Form NAR1 annual return is due within 42 days after the company's return date. -/
def nar1PrescribedDays : Nat := 42

/--
  Rollover fuel mirroring `MAX_ROLLOVER_DAYS = 90` in `hk_rules_mcp/mcp_server.py`: at most 90 rollover steps;
  a 91st consecutive blocked day is an error in Python and `none` here.
-/
def nar1MaxRolloverDays : Nat := 90

/--
  Late-delivery band once the 42-day effective due date has passed, compared against the UNROLLED
  3 / 6 / 9 calendar-month cutoffs (as day numbers). Holidays and severe weather play no part here.
-/
def lateDeliveryBand (subDay m3Day m6Day m9Day : Nat) : DeliveryBand :=
  if subDay ≤ m3Day then .over42DaysTo3Months
  else if subDay ≤ m6Day then .over3MonthsTo6Months
  else if subDay ≤ m9Day then .over6MonthsTo9Months
  else .over9Months

/--
  Delivery band, in the same order as the Python `if` chain: band 0 is tested first against the rolled
  effective due date, then the unrolled 3 / 6 / 9-month cutoffs.
-/
def selectDeliveryBand (subDay effDay m3Day m6Day m9Day : Nat) : DeliveryBand :=
  if subDay ≤ effDay then .within42Days else lateDeliveryBand subDay m3Day m6Day m9Day

/-- Verified verdict for a Form NAR1 delivery (the calendar and fee fields of `hk_deadline_penalty_eval`). -/
structure Nar1DeadlineVerdict where
  /-- `raw_42d_due_date`: return date + 42 days. -/
  rawDue : YMD
  /-- `effective_on_time_due_date`: first unblocked day on or after `rawDue`. -/
  effectiveDue : YMD
  /-- Number of blocked days skipped (`effectiveDue = rawDue + rolloverDays`). -/
  rolloverDays : Nat
  /-- The raw due date is a Saturday that is neither a holiday nor a severe-weather day, so it does not extend. -/
  rawDueIsNonHolidaySaturday : Bool
  /-- Unrolled return date + 3 calendar months (month-end clamped). -/
  month3Cutoff : YMD
  /-- Unrolled return date + 6 calendar months (month-end clamped). -/
  month6Cutoff : YMD
  /-- Unrolled return date + 9 calendar months (month-end clamped). -/
  month9Cutoff : YMD
  /-- `is_on_time`: delivered on or before `effectiveDue`. -/
  isOnTime : Bool
  /--
    Days late, clamped at zero: delivery day minus effective due day in `Nat`, so `0` for any delivery on
    or before `effectiveDue`. Lean-only (the receipt has no such field).
  -/
  lateDays : Nat
  /-- `delay_band_index` is `band.rank`. -/
  band : DeliveryBand
  /-- `fee_cents`: Cap. 622K registration fee for the company category and `band`. -/
  feeCents : Cents
  deriving Repr, DecidableEq

def nar1EarlyDeliveryMessage : String :=
  "Form NAR1 cannot be delivered before the return date (anchor_date)."

/--
  The Companies Registry does not accept a return delivered before its made-up date, so the CLI, like the
  Python tool, rejects such a delivery before evaluating it. Delivery on the return date itself is accepted.
-/
def validateNar1Delivery (anchor sub : YMD) : Except String Unit :=
  if toDayNum sub < toDayNum anchor then .error nar1EarlyDeliveryMessage else .ok ()

/-- Assemble the verdict from the rollover result (`effDay`, `steps`), all comparisons on day numbers. -/
def nar1VerdictOf (cat : CompanyCategory) (anchor sub : YMD) (holDays weathDays : List Nat)
    (effDay steps : Nat) : Nar1DeadlineVerdict :=
  let rawDay := toDayNum anchor + nar1PrescribedDays
  let subDay := toDayNum sub
  let m3 := addCalendarMonthsClamped anchor 3
  let m6 := addCalendarMonthsClamped anchor 6
  let m9 := addCalendarMonthsClamped anchor 9
  let band := selectDeliveryBand subDay effDay (toDayNum m3) (toDayNum m6) (toDayNum m9)
  {
    rawDue := fromDayNum rawDay
    effectiveDue := fromDayNum effDay
    rolloverDays := steps
    rawDueIsNonHolidaySaturday :=
      isSaturdayDay rawDay && !holDays.contains rawDay && !weathDays.contains rawDay
    month3Cutoff := m3
    month6Cutoff := m6
    month9Cutoff := m9
    isOnTime := decide (subDay ≤ effDay)
    lateDays := subDay - effDay
    band := band
    feeCents := evalNar1FeeCents cat band
  }

/--
  Option-returning Form NAR1 deadline evaluator mirroring the `cap622_nar1` branch of
  `hk_deadline_penalty_eval` in `hk_rules_mcp/mcp_server.py`. Returns `none` exactly when the rollover needs
  more than `fuel` steps (Python raises `ValueError` past `MAX_ROLLOVER_DAYS`).
-/
def evalNar1Deadline? (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather : List YMD)
    (fuel : Nat := nar1MaxRolloverDays) : Option Nar1DeadlineVerdict :=
  let holDays := holidays.map toDayNum
  let weathDays := severeWeather.map toDayNum
  let rawDay := toDayNum anchor + nar1PrescribedDays
  match rolloverDayNum holDays weathDays fuel rawDay with
  | some (effDay, steps) => some (nar1VerdictOf cat anchor sub holDays weathDays effDay steps)
  | none => none

/--
  Total Form NAR1 deadline evaluator (`fuel := 90`). If the rollover would need more than `fuel` steps
  (an error for `evalNar1Deadline?`, Python and the CLI), it falls back to the raw due date with `0`
  rollover days, as `evalStamping30d` does.
-/
def evalNar1Deadline (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather : List YMD)
    (fuel : Nat := nar1MaxRolloverDays) : Nar1DeadlineVerdict :=
  let holDays := holidays.map toDayNum
  let weathDays := severeWeather.map toDayNum
  let rawDay := toDayNum anchor + nar1PrescribedDays
  match rolloverDayNum holDays weathDays fuel rawDay with
  | some (effDay, steps) => nar1VerdictOf cat anchor sub holDays weathDays effDay steps
  | none => nar1VerdictOf cat anchor sub holDays weathDays rawDay 0

/--
  Kernel-checked example (#143), Saturday trap: return date 2026-05-02 puts day 42 on Saturday 2026-06-13,
  which is not a holiday, so the deadline does not extend. Delivery that Saturday is on time (HK$105);
  delivery on Monday 2026-06-15 is late, band 1 (HK$870 for a private company). The Tuen Ng Festival
  (2026-06-19) is in the holiday list and plays no part.
-/
theorem nar1_saturday_trap_2026_06_13_example :
    evalNar1Deadline? .privateWithShareCapital
      { year := 2026, month := 5, day := 2 }
      { year := 2026, month := 6, day := 15 }
      [{ year := 2026, month := 6, day := 19 }]
      [] =
      some {
        rawDue := { year := 2026, month := 6, day := 13 }
        effectiveDue := { year := 2026, month := 6, day := 13 }
        rolloverDays := 0
        rawDueIsNonHolidaySaturday := true
        month3Cutoff := { year := 2026, month := 8, day := 2 }
        month6Cutoff := { year := 2026, month := 11, day := 2 }
        month9Cutoff := { year := 2027, month := 2, day := 2 }
        isOnTime := false
        lateDays := 2
        band := .over42DaysTo3Months
        feeCents := hkd 870
      } ∧
    (evalNar1Deadline? .privateWithShareCapital
      { year := 2026, month := 5, day := 2 }
      { year := 2026, month := 6, day := 13 }
      [{ year := 2026, month := 6, day := 19 }]
      []).map (fun v => (v.isOnTime, v.band, v.feeCents)) =
      some (true, .within42Days, hkd 105) := by
  decide +kernel

/--
  Kernel-checked example (#143), Christmas rollover: return date 2026-11-13 puts day 42 on Christmas Day
  (Friday 2026-12-25); the first weekday after Christmas Day (Saturday 2026-12-26, gazetted) and Sunday
  2026-12-27 are also blocked, so the due date rolls 3 days to Monday 2026-12-28. Delivery that Monday is
  on time (HK$105 for a private company); a public company delivering on 2026-12-29 is late, band 1
  (HK$1,200).
-/
theorem nar1_christmas_2026_rollover_example :
    evalNar1Deadline? .privateWithShareCapital
      { year := 2026, month := 11, day := 13 }
      { year := 2026, month := 12, day := 28 }
      [{ year := 2026, month := 12, day := 25 }, { year := 2026, month := 12, day := 26 }]
      [] =
      some {
        rawDue := { year := 2026, month := 12, day := 25 }
        effectiveDue := { year := 2026, month := 12, day := 28 }
        rolloverDays := 3
        rawDueIsNonHolidaySaturday := false
        month3Cutoff := { year := 2027, month := 2, day := 13 }
        month6Cutoff := { year := 2027, month := 5, day := 13 }
        month9Cutoff := { year := 2027, month := 8, day := 13 }
        isOnTime := true
        lateDays := 0
        band := .within42Days
        feeCents := hkd 105
      } ∧
    (evalNar1Deadline? .publicWithShareCapital
      { year := 2026, month := 11, day := 13 }
      { year := 2026, month := 12, day := 29 }
      [{ year := 2026, month := 12, day := 25 }, { year := 2026, month := 12, day := 26 }]
      []).map (fun v => (v.effectiveDue, v.isOnTime, v.band, v.feeCents)) =
      some ({ year := 2026, month := 12, day := 28 }, false, .over42DaysTo3Months, hkd 1200) := by
  decide +kernel

/--
  Kernel-checked example (#143), unrolled 3-month cutoff (maintainer decision): return date 2026-09-25
  gives the 3-month cutoff 2026-12-25 (Christmas Day, Friday). The cutoff is NOT rolled across Christmas,
  the first weekday after Christmas Day and Sunday 2026-12-27, so delivery on Monday 2026-12-28 is band 2
  (HK$1,740, not HK$870) for a private company and for a company limited by guarantee. Delivery on the
  cutoff day itself is still band 1 (HK$870).
-/
theorem nar1_2026_09_25_month3_cutoff_not_rolled_example :
    evalNar1Deadline? .privateWithShareCapital
      { year := 2026, month := 9, day := 25 }
      { year := 2026, month := 12, day := 28 }
      [{ year := 2026, month := 12, day := 25 }, { year := 2026, month := 12, day := 26 }]
      [] =
      some {
        rawDue := { year := 2026, month := 11, day := 6 }
        effectiveDue := { year := 2026, month := 11, day := 6 }
        rolloverDays := 0
        rawDueIsNonHolidaySaturday := false
        month3Cutoff := { year := 2026, month := 12, day := 25 }
        month6Cutoff := { year := 2027, month := 3, day := 25 }
        month9Cutoff := { year := 2027, month := 6, day := 25 }
        isOnTime := false
        lateDays := 52
        band := .over3MonthsTo6Months
        feeCents := hkd 1740
      } ∧
    (evalNar1Deadline? .companyLimitedByGuarantee
      { year := 2026, month := 9, day := 25 }
      { year := 2026, month := 12, day := 28 }
      [{ year := 2026, month := 12, day := 25 }, { year := 2026, month := 12, day := 26 }]
      []).map (fun v => (v.band, v.feeCents)) =
      some (.over3MonthsTo6Months, hkd 1740) ∧
    (evalNar1Deadline? .privateWithShareCapital
      { year := 2026, month := 9, day := 25 }
      { year := 2026, month := 12, day := 25 }
      [{ year := 2026, month := 12, day := 25 }, { year := 2026, month := 12, day := 26 }]
      []).map (fun v => (v.band, v.feeCents)) =
      some (.over42DaysTo3Months, hkd 870) := by
  decide +kernel

/-
  General Form NAR1 42-day theorems (#143). They hold for every company category, return date, delivery
  date, holiday list, severe-weather list and fuel, and rest on the shared rollover theorems in
  `HKRules.Rules.Cap117.StampingRollover`. Dates are compared as Hinnant day numbers (`toDayNum`); the
  verdict's `YMD` fields are `fromDayNum` of those day numbers.
-/

/--
  A day on which the 42-day period cannot end: a Sunday, a gazetted public holiday or a severe-weather
  day (Gale Warning No. 8 or above / Black Rainstorm), as `isBlockedDay` sees the date lists that
  `evalNar1Deadline?` is given. A non-holiday Saturday is not blocked.
-/
def nar1BlockedDay (holidays severeWeather : List YMD) (z : Nat) : Bool :=
  isBlockedDay (holidays.map toDayNum) (severeWeather.map toDayNum) z

/-- `nar1BlockedDay` in words: the day is a Sunday, one of the holidays, or one of the severe-weather days. -/
theorem nar1_blocked_day_iff (holidays severeWeather : List YMD) (z : Nat) :
    nar1BlockedDay holidays severeWeather z = true ↔
      isSundayDay z = true ∨ (∃ h ∈ holidays, toDayNum h = z) ∨ (∃ w ∈ severeWeather, toDayNum w = z) := by
  simp only [nar1BlockedDay, isBlockedDay, List.contains_eq_mem, List.mem_map, Bool.or_eq_true,
    decide_eq_true_eq, or_assoc]

private theorem lateDeliveryBand_ne_within42Days (subDay m3Day m6Day m9Day : Nat) :
    lateDeliveryBand subDay m3Day m6Day m9Day ≠ .within42Days := by
  unfold lateDeliveryBand
  repeat' split
  all_goals exact fun h => DeliveryBand.noConfusion h

private theorem selectDeliveryBand_eq_within42Days_iff (subDay effDay m3Day m6Day m9Day : Nat) :
    selectDeliveryBand subDay effDay m3Day m6Day m9Day = .within42Days ↔ subDay ≤ effDay := by
  unfold selectDeliveryBand
  split
  · exact ⟨fun _ => by assumption, fun _ => rfl⟩
  · exact ⟨fun h => absurd h (lateDeliveryBand_ne_within42Days _ _ _ _), fun h => absurd h (by assumption)⟩

private theorem evalNar1Deadline?_eq_some_iff (cat : CompanyCategory) (anchor sub : YMD)
    (holidays severeWeather : List YMD) (fuel : Nat) (v : Nar1DeadlineVerdict) :
    evalNar1Deadline? cat anchor sub holidays severeWeather fuel = some v ↔
      ∃ effDay steps,
        rolloverDayNum (holidays.map toDayNum) (severeWeather.map toDayNum) fuel
            (toDayNum anchor + nar1PrescribedDays) = some (effDay, steps) ∧
          nar1VerdictOf cat anchor sub (holidays.map toDayNum) (severeWeather.map toDayNum) effDay steps = v := by
  unfold evalNar1Deadline?
  dsimp only
  cases hRoll : rolloverDayNum (holidays.map toDayNum) (severeWeather.map toDayNum) fuel
      (toDayNum anchor + nar1PrescribedDays) with
  | none => simp
  | some pair =>
    rcases pair with ⟨effDay, steps⟩
    simp only [Option.some.injEq, Prod.mk.injEq]
    constructor
    · intro h
      exact ⟨effDay, steps, ⟨rfl, rfl⟩, h⟩
    · rintro ⟨_, _, ⟨rfl, rfl⟩, h⟩
      exact h

/--
  The effective 42-day due date is the next eligible filing day: the first day on or after
  `return date + 42 days` that is not a Sunday, holiday or severe-weather day. Every day skipped is
  blocked, the rollover count is the number of days skipped (at most `fuel`), and the delivery is on time,
  and in band 0 (`within42Days`), exactly when it is on or before that day.
-/
theorem nar1_effective_due_is_first_eligible_day
    (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat)
    (v : Nar1DeadlineVerdict)
    (hEval : evalNar1Deadline? cat anchor sub holidays severeWeather fuel = some v) :
    ∃ effDay,
      v.rawDue = fromDayNum (toDayNum anchor + nar1PrescribedDays) ∧
      v.effectiveDue = fromDayNum effDay ∧
      toDayNum anchor + nar1PrescribedDays ≤ effDay ∧
      v.rolloverDays = effDay - (toDayNum anchor + nar1PrescribedDays) ∧
      v.rolloverDays ≤ fuel ∧
      nar1BlockedDay holidays severeWeather effDay = false ∧
      (∀ d, toDayNum anchor + nar1PrescribedDays ≤ d → d < effDay →
        nar1BlockedDay holidays severeWeather d = true) ∧
      (v.isOnTime = true ↔ toDayNum sub ≤ effDay) ∧
      (v.band = .within42Days ↔ toDayNum sub ≤ effDay) := by
  obtain ⟨effDay, steps, hRoll, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub holidays severeWeather fuel v).mp hEval
  obtain ⟨hEff, hSteps, hUnb, -⟩ := (rollover_some_iff_next_eligible_within_fuel _ _ _ _ _ _).mp hRoll
  obtain ⟨hLe, -, hBetween, -⟩ := rollover_first_eligible_day _ _ _ _ _ _ hRoll
  refine ⟨effDay, rfl, rfl, hLe, ?_, hSteps, hUnb, hBetween, decide_eq_true_iff,
    selectDeliveryBand_eq_within42Days_iff _ _ _ _ _⟩
  show steps = effDay - (toDayNum anchor + nar1PrescribedDays)
  omega

/--
  Saturday trap (Companies Registry rule): if day 42 is a Saturday that is neither a holiday nor a
  severe-weather day, the deadline does not extend to Monday. The evaluation succeeds for any fuel, the
  effective due date is the raw due date with `0` rollover days, the Saturday flag is set, and only a
  delivery on or before that Saturday is on time and in band 0; a Monday delivery is late.
-/
theorem nar1_saturday_day42_does_not_extend
    (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat)
    (hSat : isSaturdayDay (toDayNum anchor + nar1PrescribedDays) = true)
    (hNotHoliday : ∀ h ∈ holidays, toDayNum h ≠ toDayNum anchor + nar1PrescribedDays)
    (hNotWeather : ∀ w ∈ severeWeather, toDayNum w ≠ toDayNum anchor + nar1PrescribedDays) :
    ∃ v, evalNar1Deadline? cat anchor sub holidays severeWeather fuel = some v ∧
      v.effectiveDue = v.rawDue ∧
      v.rolloverDays = 0 ∧
      v.rawDueIsNonHolidaySaturday = true ∧
      (v.isOnTime = true ↔ toDayNum sub ≤ toDayNum anchor + nar1PrescribedDays) ∧
      (v.band = .within42Days ↔ toDayNum sub ≤ toDayNum anchor + nar1PrescribedDays) := by
  have hNotSun : isSundayDay (toDayNum anchor + nar1PrescribedDays) = false := by
    unfold isSaturdayDay at hSat
    unfold isSundayDay
    rw [Nat.eq_of_beq_eq_true hSat]
    rfl
  have hHol : (holidays.map toDayNum).contains (toDayNum anchor + nar1PrescribedDays) = false := by
    simpa [List.contains_eq_mem, List.mem_map] using hNotHoliday
  have hWeath : (severeWeather.map toDayNum).contains (toDayNum anchor + nar1PrescribedDays) = false := by
    simpa [List.contains_eq_mem, List.mem_map] using hNotWeather
  have hUnb : isBlockedDay (holidays.map toDayNum) (severeWeather.map toDayNum)
      (toDayNum anchor + nar1PrescribedDays) = false := by
    unfold isBlockedDay
    rw [hNotSun, hHol, hWeath]
    rfl
  have hRoll := stamping_rollover_idempotent_unblocked _ _ fuel _ hUnb
  refine ⟨_, (evalNar1Deadline?_eq_some_iff cat anchor sub holidays severeWeather fuel _).mpr
    ⟨_, 0, hRoll, rfl⟩, rfl, rfl, ?_, decide_eq_true_iff, selectDeliveryBand_eq_within42Days_iff _ _ _ _ _⟩
  show (isSaturdayDay (toDayNum anchor + nar1PrescribedDays) &&
      !(holidays.map toDayNum).contains (toDayNum anchor + nar1PrescribedDays) &&
      !(severeWeather.map toDayNum).contains (toDayNum anchor + nar1PrescribedDays)) = true
  rw [hSat, hHol, hWeath]
  rfl

/--
  If day 42 is a Sunday, a gazetted public holiday or a severe-weather day (`nar1_blocked_day_iff`), the
  due date rolls strictly forward (at least one rollover day) to the next eligible filing day; every day
  in between is blocked, the Saturday flag is not set, and a delivery on that next eligible day is still on
  time and in band 0.
-/
theorem nar1_sunday_or_holiday_day42_rolls_to_next_eligible_day
    (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat)
    (v : Nar1DeadlineVerdict)
    (hBlocked : nar1BlockedDay holidays severeWeather (toDayNum anchor + nar1PrescribedDays) = true)
    (hEval : evalNar1Deadline? cat anchor sub holidays severeWeather fuel = some v) :
    ∃ effDay,
      v.effectiveDue = fromDayNum effDay ∧
      toDayNum anchor + nar1PrescribedDays < effDay ∧
      v.rolloverDays = effDay - (toDayNum anchor + nar1PrescribedDays) ∧
      0 < v.rolloverDays ∧
      v.rawDueIsNonHolidaySaturday = false ∧
      nar1BlockedDay holidays severeWeather effDay = false ∧
      (∀ d, toDayNum anchor + nar1PrescribedDays ≤ d → d < effDay →
        nar1BlockedDay holidays severeWeather d = true) ∧
      (v.isOnTime = true ↔ toDayNum sub ≤ effDay) ∧
      (v.band = .within42Days ↔ toDayNum sub ≤ effDay) := by
  obtain ⟨effDay, -, hEffDue, hLe, hDays, -, hUnb, hBetween, hOnTime, hBand⟩ :=
    nar1_effective_due_is_first_eligible_day cat anchor sub holidays severeWeather fuel v hEval
  have hLt : toDayNum anchor + nar1PrescribedDays < effDay := by
    apply Nat.lt_of_le_of_ne hLe
    intro hEq
    rw [← hEq, hBlocked] at hUnb
    exact Bool.noConfusion hUnb
  obtain ⟨_, _, -, rfl⟩ := (evalNar1Deadline?_eq_some_iff cat anchor sub holidays severeWeather fuel v).mp hEval
  refine ⟨effDay, hEffDue, hLt, hDays, by omega, ?_, hUnb, hBetween, hOnTime, hBand⟩
  show (isSaturdayDay (toDayNum anchor + nar1PrescribedDays) &&
      !(holidays.map toDayNum).contains (toDayNum anchor + nar1PrescribedDays) &&
      !(severeWeather.map toDayNum).contains (toDayNum anchor + nar1PrescribedDays)) = false
  unfold nar1BlockedDay isBlockedDay isSundayDay at hBlocked
  unfold isSaturdayDay
  revert hBlocked
  generalize dayOfWeek (toDayNum anchor + nar1PrescribedDays) = dow
  cases (holidays.map toDayNum).contains (toDayNum anchor + nar1PrescribedDays) <;>
    cases (severeWeather.map toDayNum).contains (toDayNum anchor + nar1PrescribedDays) <;>
    simp only [Bool.or_false, Bool.or_true, Bool.not_false, Bool.not_true, Bool.and_true, Bool.and_false,
      beq_iff_eq, beq_eq_false_iff_ne, imp_self] <;>
    intro h <;> omega

/--
  Rollover monotonicity for Form NAR1: with the same holiday and severe-weather lists, a later (or equal)
  return date never gives an earlier effective due date (as day numbers), whatever the company category or
  fuel, so a delivery that is on time for the earlier return date is also on time for the later one.
-/
theorem nar1_effective_due_monotone_in_anchor
    (cat₁ cat₂ : CompanyCategory) (anchor₁ anchor₂ sub : YMD) (holidays severeWeather : List YMD)
    (fuel₁ fuel₂ : Nat) (v₁ v₂ : Nar1DeadlineVerdict)
    (hAnchor : toDayNum anchor₁ ≤ toDayNum anchor₂)
    (hEval₁ : evalNar1Deadline? cat₁ anchor₁ sub holidays severeWeather fuel₁ = some v₁)
    (hEval₂ : evalNar1Deadline? cat₂ anchor₂ sub holidays severeWeather fuel₂ = some v₂) :
    ∃ effDay₁ effDay₂,
      v₁.effectiveDue = fromDayNum effDay₁ ∧
      v₂.effectiveDue = fromDayNum effDay₂ ∧
      effDay₁ ≤ effDay₂ ∧
      (v₁.isOnTime = true → v₂.isOnTime = true) := by
  obtain ⟨effDay₁, steps₁, hRoll₁, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat₁ anchor₁ sub holidays severeWeather fuel₁ v₁).mp hEval₁
  obtain ⟨effDay₂, steps₂, hRoll₂, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat₂ anchor₂ sub holidays severeWeather fuel₂ v₂).mp hEval₂
  have hMono := rollover_monotone_in_raw _ _ fuel₁ fuel₂ _ _ effDay₁ effDay₂ steps₁ steps₂
    (Nat.add_le_add_right hAnchor nar1PrescribedDays) hRoll₁ hRoll₂
  refine ⟨effDay₁, effDay₂, rfl, rfl, hMono, fun h₁ => ?_⟩
  have h₁' : toDayNum sub ≤ effDay₁ := of_decide_eq_true h₁
  exact decide_eq_true (Nat.le_trans h₁' hMono)

/--
  `evalNar1Deadline?` returns `none` (Python raises `ValueError`, `MAX_ROLLOVER_DAYS = 90`) exactly when
  every day from the raw due date to `fuel` days after it is blocked: 91 consecutive blocked days for the
  default fuel 90.
-/
theorem nar1_rollover_error_iff_all_blocked_within_fuel
    (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat) :
    evalNar1Deadline? cat anchor sub holidays severeWeather fuel = none ↔
      ∀ j, j ≤ fuel →
        nar1BlockedDay holidays severeWeather (toDayNum anchor + nar1PrescribedDays + j) = true := by
  show _ ↔ ∀ j, j ≤ fuel → isBlockedDay (holidays.map toDayNum) (severeWeather.map toDayNum)
    (toDayNum anchor + nar1PrescribedDays + j) = true
  rw [← rollover_none_iff_all_blocked_within_fuel]
  unfold evalNar1Deadline?
  dsimp only
  cases rolloverDayNum (holidays.map toDayNum) (severeWeather.map toDayNum) fuel
      (toDayNum anchor + nar1PrescribedDays) <;> simp

/-
  Form NAR1 delivery-band and fee theorems (#143). Once the 42-day effective due date has passed, the band
  comes from the 3 / 6 / 9 calendar-month cutoffs of the return date, which are NOT rolled over Sundays,
  holidays or severe-weather days (maintainer decision on #143: Cap. 1 s.71(1)(b) extends only the 42-day
  prescribed time; Cap. 622K Schedule 1 Part 2 prices late delivery by elapsed calendar windows).
-/

private theorem rollover_same_raw_same_result {hols weath : List Nat} {fuel₁ fuel₂ raw eff₁ steps₁ eff₂ steps₂ : Nat}
    (hRoll₁ : rolloverDayNum hols weath fuel₁ raw = some (eff₁, steps₁))
    (hRoll₂ : rolloverDayNum hols weath fuel₂ raw = some (eff₂, steps₂)) :
    eff₁ = eff₂ ∧ steps₁ = steps₂ := by
  have h₁₂ := rollover_monotone_in_raw _ _ _ _ _ _ _ _ _ _ (Nat.le_refl raw) hRoll₁ hRoll₂
  have h₂₁ := rollover_monotone_in_raw _ _ _ _ _ _ _ _ _ _ (Nat.le_refl raw) hRoll₂ hRoll₁
  have hE₁ := ((rollover_some_iff_next_eligible_within_fuel _ _ _ _ _ _).mp hRoll₁).1
  have hE₂ := ((rollover_some_iff_next_eligible_within_fuel _ _ _ _ _ _).mp hRoll₂).1
  exact ⟨by omega, by omega⟩

private theorem selectDeliveryBand_rank_monotone (subDay₁ subDay₂ effDay m3Day m6Day m9Day : Nat)
    (hSub : subDay₁ ≤ subDay₂) :
    (selectDeliveryBand subDay₁ effDay m3Day m6Day m9Day).rank ≤
      (selectDeliveryBand subDay₂ effDay m3Day m6Day m9Day).rank := by
  unfold selectDeliveryBand lateDeliveryBand
  repeat' split
  all_goals simp only [DeliveryBand.rank]
  all_goals omega

private theorem fee_monotone_in_rank (cat : CompanyCategory) (b₁ b₂ : DeliveryBand) (h : b₁.rank ≤ b₂.rank) :
    evalNar1FeeCents cat b₁ ≤ evalNar1FeeCents cat b₂ := by
  cases cat
  · exact nar1_private_fee_monotone b₁ b₂ h
  · exact nar1_guarantee_fee_monotone b₁ b₂ h
  · exact nar1_public_fee_monotone b₁ b₂ h

private theorem fee_on_time_lt_late (cat : CompanyCategory) (b : DeliveryBand) (h : b ≠ .within42Days) :
    evalNar1FeeCents cat .within42Days < evalNar1FeeCents cat b := by
  cases cat <;> cases b <;> simp_all [evalNar1FeeCents, hkd]

/--
  On time exactly in band 0, and lateness always costs more: a delivery is on time iff its band is
  `within42Days` (rank 0), an on-time delivery pays the band-0 fee (HK$105 private / guarantee, HK$140
  public), and a late delivery is in band 1 or above and pays strictly more than the band-0 fee.
-/
theorem nar1_on_time_iff_band_zero
    (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat)
    (v : Nar1DeadlineVerdict)
    (hEval : evalNar1Deadline? cat anchor sub holidays severeWeather fuel = some v) :
    (v.isOnTime = true ↔ v.band = .within42Days) ∧
      (v.isOnTime = true ↔ v.band.rank = 0) ∧
      (v.isOnTime = true → v.feeCents = evalNar1FeeCents cat .within42Days) ∧
      (v.isOnTime = false → 1 ≤ v.band.rank ∧ evalNar1FeeCents cat .within42Days < v.feeCents) := by
  obtain ⟨effDay, steps, -, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub holidays severeWeather fuel v).mp hEval
  have hBand := selectDeliveryBand_eq_within42Days_iff (toDayNum sub) effDay
    (toDayNum (addCalendarMonthsClamped anchor 3)) (toDayNum (addCalendarMonthsClamped anchor 6))
    (toDayNum (addCalendarMonthsClamped anchor 9))
  have hRank : ∀ b : DeliveryBand, b.rank = 0 ↔ b = .within42Days := by
    intro b
    cases b <;> simp [DeliveryBand.rank]
  simp only [nar1VerdictOf, decide_eq_true_iff, decide_eq_false_iff_not]
  refine ⟨hBand.symm, ?_, fun h => by rw [hBand.mpr h], fun h => ?_⟩
  · rw [hRank]
    exact hBand.symm
  · have hNe : selectDeliveryBand (toDayNum sub) effDay (toDayNum (addCalendarMonthsClamped anchor 3))
        (toDayNum (addCalendarMonthsClamped anchor 6)) (toDayNum (addCalendarMonthsClamped anchor 9)) ≠
        .within42Days := fun hEq => h (hBand.mp hEq)
    refine ⟨?_, fee_on_time_lt_late cat _ hNe⟩
    apply Nat.pos_of_ne_zero
    exact fun h0 => hNe ((hRank _).mp h0)

/--
  Non-negative late-day clamping: `lateDays` is the delivery day minus the effective due day, clamped at
  zero. It is `0` exactly when the delivery is on time (an early delivery never gives a negative count),
  and for a late delivery it is the exact number of days after the effective due date.
-/
theorem nar1_late_days_clamped
    (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat)
    (v : Nar1DeadlineVerdict)
    (hEval : evalNar1Deadline? cat anchor sub holidays severeWeather fuel = some v) :
    ∃ effDay,
      v.effectiveDue = fromDayNum effDay ∧
      v.lateDays = toDayNum sub - effDay ∧
      (v.lateDays = 0 ↔ v.isOnTime = true) ∧
      (v.isOnTime = false → 0 < v.lateDays ∧ effDay + v.lateDays = toDayNum sub) := by
  obtain ⟨effDay, steps, -, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub holidays severeWeather fuel v).mp hEval
  refine ⟨effDay, rfl, rfl, ?_, ?_⟩
  · simp only [nar1VerdictOf, decide_eq_true_iff]
    omega
  · simp only [nar1VerdictOf, decide_eq_false_iff_not]
    omega

/--
  Band and fee are monotone in the delivery date: for the same company category, return date, holidays and
  severe-weather days, the effective due date does not depend on the delivery date (or the fuel), and a
  later (or equal) delivery is never in a lower band, never has fewer late days, and is on time only if
  every earlier delivery is. The `if` chain picks the first cutoff the delivery day does not pass, so this
  holds without assuming that the cutoffs are in order.
-/
theorem nar1_band_monotone_in_submission
    (cat : CompanyCategory) (anchor sub₁ sub₂ : YMD) (holidays severeWeather : List YMD) (fuel₁ fuel₂ : Nat)
    (v₁ v₂ : Nar1DeadlineVerdict)
    (hSub : toDayNum sub₁ ≤ toDayNum sub₂)
    (hEval₁ : evalNar1Deadline? cat anchor sub₁ holidays severeWeather fuel₁ = some v₁)
    (hEval₂ : evalNar1Deadline? cat anchor sub₂ holidays severeWeather fuel₂ = some v₂) :
    v₁.effectiveDue = v₂.effectiveDue ∧
      v₁.band.rank ≤ v₂.band.rank ∧
      v₁.lateDays ≤ v₂.lateDays ∧
      (v₂.isOnTime = true → v₁.isOnTime = true) := by
  obtain ⟨effDay₁, steps₁, hRoll₁, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub₁ holidays severeWeather fuel₁ v₁).mp hEval₁
  obtain ⟨effDay₂, steps₂, hRoll₂, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub₂ holidays severeWeather fuel₂ v₂).mp hEval₂
  obtain ⟨rfl, rfl⟩ := rollover_same_raw_same_result hRoll₁ hRoll₂
  refine ⟨rfl, selectDeliveryBand_rank_monotone _ _ _ _ _ _ hSub, ?_, fun h => ?_⟩
  · show toDayNum sub₁ - effDay₁ ≤ toDayNum sub₂ - effDay₁
    omega
  · have h' : toDayNum sub₂ ≤ effDay₁ := of_decide_eq_true h
    exact decide_eq_true (Nat.le_trans hSub h')

/--
  Five-band fee monotonicity in the delivery date, for every company category (private, limited by
  guarantee, public): a later (or equal) delivery never pays a lower Cap. 622K registration fee.
-/
theorem nar1_fee_monotone_in_submission
    (cat : CompanyCategory) (anchor sub₁ sub₂ : YMD) (holidays severeWeather : List YMD) (fuel₁ fuel₂ : Nat)
    (v₁ v₂ : Nar1DeadlineVerdict)
    (hSub : toDayNum sub₁ ≤ toDayNum sub₂)
    (hEval₁ : evalNar1Deadline? cat anchor sub₁ holidays severeWeather fuel₁ = some v₁)
    (hEval₂ : evalNar1Deadline? cat anchor sub₂ holidays severeWeather fuel₂ = some v₂) :
    v₁.feeCents ≤ v₂.feeCents := by
  have hRank := (nar1_band_monotone_in_submission cat anchor sub₁ sub₂ holidays severeWeather fuel₁ fuel₂
    v₁ v₂ hSub hEval₁ hEval₂).2.1
  obtain ⟨_, _, -, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub₁ holidays severeWeather fuel₁ v₁).mp hEval₁
  obtain ⟨_, _, -, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub₂ holidays severeWeather fuel₂ v₂).mp hEval₂
  exact fee_monotone_in_rank cat _ _ hRank

/--
  The 3 / 6 / 9-month cutoffs are not rolled (maintainer decision on #143): they are the return date plus
  3, 6 and 9 calendar months with month-end clamping, whatever the holidays and severe-weather days, and a
  late delivery's band and fee are read off those unrolled cutoffs alone. A cutoff that falls on a Sunday,
  a holiday or a severe-weather day therefore stays on that day.
-/
theorem nar1_month_cutoffs_not_rolled
    (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat)
    (v : Nar1DeadlineVerdict)
    (hEval : evalNar1Deadline? cat anchor sub holidays severeWeather fuel = some v) :
    v.month3Cutoff = addCalendarMonthsClamped anchor 3 ∧
      v.month6Cutoff = addCalendarMonthsClamped anchor 6 ∧
      v.month9Cutoff = addCalendarMonthsClamped anchor 9 ∧
      (v.isOnTime = false →
        v.band = lateDeliveryBand (toDayNum sub) (toDayNum (addCalendarMonthsClamped anchor 3))
          (toDayNum (addCalendarMonthsClamped anchor 6)) (toDayNum (addCalendarMonthsClamped anchor 9)) ∧
        v.feeCents = evalNar1FeeCents cat (lateDeliveryBand (toDayNum sub)
          (toDayNum (addCalendarMonthsClamped anchor 3)) (toDayNum (addCalendarMonthsClamped anchor 6))
          (toDayNum (addCalendarMonthsClamped anchor 9)))) := by
  obtain ⟨effDay, steps, -, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub holidays severeWeather fuel v).mp hEval
  refine ⟨rfl, rfl, rfl, fun hLate => ?_⟩
  simp only [nar1VerdictOf, decide_eq_false_iff_not] at hLate ⊢
  simp only [selectDeliveryBand, hLate, ite_false]
  exact ⟨trivial, trivial⟩

/--
  Holidays and severe weather only move the 42-day date: two evaluations of the same company category,
  return date and delivery date, with any holiday lists, severe-weather lists and fuels, that are both late
  give the same band and the same fee. So return date 2026-09-25 delivered on Monday 2026-12-28 pays the
  same band-2 fee (HK$1,740 private / guarantee) whether or not Christmas 2026 is in the holiday list.
-/
theorem nar1_late_band_independent_of_holidays_and_weather
    (cat : CompanyCategory) (anchor sub : YMD) (holidays₁ severeWeather₁ holidays₂ severeWeather₂ : List YMD)
    (fuel₁ fuel₂ : Nat) (v₁ v₂ : Nar1DeadlineVerdict)
    (hEval₁ : evalNar1Deadline? cat anchor sub holidays₁ severeWeather₁ fuel₁ = some v₁)
    (hEval₂ : evalNar1Deadline? cat anchor sub holidays₂ severeWeather₂ fuel₂ = some v₂)
    (hLate₁ : v₁.isOnTime = false) (hLate₂ : v₂.isOnTime = false) :
    v₁.band = v₂.band ∧ v₁.feeCents = v₂.feeCents := by
  obtain ⟨-, -, -, h₁⟩ := nar1_month_cutoffs_not_rolled cat anchor sub holidays₁ severeWeather₁ fuel₁ v₁ hEval₁
  obtain ⟨-, -, -, h₂⟩ := nar1_month_cutoffs_not_rolled cat anchor sub holidays₂ severeWeather₂ fuel₂ v₂ hEval₂
  obtain ⟨hB₁, hF₁⟩ := h₁ hLate₁
  obtain ⟨hB₂, hF₂⟩ := h₂ hLate₂
  exact ⟨hB₁.trans hB₂.symm, hF₁.trans hF₂.symm⟩

/--
  More severe-weather days only help: with a longer severe-weather list (any fuel) the effective due date is
  the same or later, a delivery that was on time stays on time, and the band and fee do not rise. So only a
  late result can depend on a warning that the caller left out.
-/
theorem nar1_more_severe_weather_never_makes_a_delivery_late
    (cat : CompanyCategory) (anchor sub : YMD) (holidays severeWeather₁ severeWeather₂ : List YMD)
    (fuel₁ fuel₂ : Nat) (v₁ v₂ : Nar1DeadlineVerdict)
    (hWeather : ∀ d ∈ severeWeather₁, d ∈ severeWeather₂)
    (hEval₁ : evalNar1Deadline? cat anchor sub holidays severeWeather₁ fuel₁ = some v₁)
    (hEval₂ : evalNar1Deadline? cat anchor sub holidays severeWeather₂ fuel₂ = some v₂) :
    v₁.rolloverDays ≤ v₂.rolloverDays ∧
      (v₁.isOnTime = true → v₂.isOnTime = true) ∧
      v₂.band.rank ≤ v₁.band.rank ∧
      v₂.feeCents ≤ v₁.feeCents := by
  obtain ⟨eff₁, steps₁, hRoll₁, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub holidays severeWeather₁ fuel₁ v₁).mp hEval₁
  obtain ⟨eff₂, steps₂, hRoll₂, rfl⟩ :=
    (evalNar1Deadline?_eq_some_iff cat anchor sub holidays severeWeather₂ fuel₂ v₂).mp hEval₂
  obtain ⟨hE₁, -, -, -⟩ := (rollover_some_iff_next_eligible_within_fuel _ _ _ _ _ _).mp hRoll₁
  obtain ⟨hE₂, -, hFree₂, -⟩ := (rollover_some_iff_next_eligible_within_fuel _ _ _ _ _ _).mp hRoll₂
  obtain ⟨-, -, hSkipped₁, -⟩ := rollover_first_eligible_day _ _ _ _ _ _ hRoll₁
  have hLe : eff₁ ≤ eff₂ := by
    apply Nat.le_of_not_lt
    intro hLt
    have hBlocked₁ : nar1BlockedDay holidays severeWeather₁ eff₂ = true := hSkipped₁ eff₂ (by omega) hLt
    have hBlocked₂ : nar1BlockedDay holidays severeWeather₂ eff₂ = true := by
      rw [nar1_blocked_day_iff] at hBlocked₁ ⊢
      rcases hBlocked₁ with h | h | ⟨w, hw, h⟩
      · exact Or.inl h
      · exact Or.inr (Or.inl h)
      · exact Or.inr (Or.inr ⟨w, hWeather w hw, h⟩)
    have hFree : nar1BlockedDay holidays severeWeather₂ eff₂ = false := hFree₂
    rw [hBlocked₂] at hFree
    exact Bool.noConfusion hFree
  have hRank : ∀ a b c : Nat, (selectDeliveryBand (toDayNum sub) eff₂ a b c).rank ≤
      (selectDeliveryBand (toDayNum sub) eff₁ a b c).rank := by
    intro a b c
    unfold selectDeliveryBand
    split <;> split <;> first
      | exact Nat.le_refl _
      | (simp only [DeliveryBand.rank]; omega)
  refine ⟨?_, ?_, hRank _ _ _, fee_monotone_in_rank cat _ _ (hRank _ _ _)⟩
  · show steps₁ ≤ steps₂
    omega
  · simp only [nar1VerdictOf, decide_eq_true_iff]
    omega

/--
  Kernel-checked boundary sweep (#143): return date 2026-08-31 (private company, Christmas and Boxing Day
  2026 in the holiday list). Day 42 is Monday 2026-10-12; the month-end-clamped cutoffs are 2026-11-30,
  2027-02-28 (a Sunday, not rolled) and 2027-05-31. Delivery the day before, on, and the day after each
  boundary gives bands 0 0 1, 1 1 2, 2 2 3 and 3 3 4: delivery on Monday 2027-03-01 is already band 3.
-/
theorem nar1_band_cutoff_boundaries_2026_08_31_example :
    ([{ year := 2026, month := 10, day := 11 }, { year := 2026, month := 10, day := 12 },
      { year := 2026, month := 10, day := 13 }, { year := 2026, month := 11, day := 29 },
      { year := 2026, month := 11, day := 30 }, { year := 2026, month := 12, day := 1 },
      { year := 2027, month := 2, day := 27 }, { year := 2027, month := 2, day := 28 },
      { year := 2027, month := 3, day := 1 }, { year := 2027, month := 5, day := 30 },
      { year := 2027, month := 5, day := 31 }, { year := 2027, month := 6, day := 1 }] : List YMD).map
      (fun sub => (evalNar1Deadline? .privateWithShareCapital { year := 2026, month := 8, day := 31 } sub
        [{ year := 2026, month := 12, day := 25 }, { year := 2026, month := 12, day := 26 }] []).map
          (fun v => (v.band.rank, v.feeCents))) =
      [some (0, hkd 105), some (0, hkd 105), some (1, hkd 870), some (1, hkd 870), some (1, hkd 870),
        some (2, hkd 1740), some (2, hkd 1740), some (2, hkd 1740), some (3, hkd 2610), some (3, hkd 2610),
        some (3, hkd 2610), some (4, hkd 3480)] := by
  decide +kernel

/-! ### CLI subcommand -/

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseIsoCsv (label csv : String) : Except String (List YMD) :=
  let trimmed := csv.trimAscii.toString
  if trimmed.isEmpty || trimmed == "-" || trimmed == "none" then
    .ok []
  else
    (trimmed.splitOn ",").mapM (fun tok => parseIsoStrict label tok)

/--
  Issue #143: the theorems cited by the Form NAR1 calendar receipt (`engine.NAR1_DEADLINE_LEAN_THEOREMS`
  in Python). They are about `evalNar1Deadline?`, which computes every field of the receipt below.
-/
private def nar1DeadlineLeanTheorems : List String := [
  "HKRules.Rules.Cap622.Nar1Deadline.nar1_effective_due_is_first_eligible_day",
  "HKRules.Rules.Cap622.Nar1Deadline.nar1_saturday_day42_does_not_extend",
  "HKRules.Rules.Cap622.Nar1Deadline.nar1_sunday_or_holiday_day42_rolls_to_next_eligible_day",
  "HKRules.Rules.Cap622.Nar1Deadline.nar1_on_time_iff_band_zero",
  "HKRules.Rules.Cap622.Nar1Deadline.nar1_band_monotone_in_submission",
  "HKRules.Rules.Cap622.Nar1Deadline.nar1_fee_monotone_in_submission",
  "HKRules.Rules.Cap622.Nar1Deadline.nar1_month_cutoffs_not_rolled",
  "HKRules.Rules.Cap622.Nar1Deadline.nar1_2026_09_25_month3_cutoff_not_rolled_example"
]

/--
  Issue #143: the `cap622_nar1` receipt of `hk_deadline_penalty_eval`. The 42-day due date, the Saturday
  non-extension rule, the Sunday / holiday / severe-weather rollover (at most 90 days, `MAX_ROLLOVER_DAYS`),
  the unrolled 3 / 6 / 9-month bands and the Cap. 622K fee all come from `evalNar1Deadline?`. Python alone
  adds `rollover_trace` (it names the 1823 holidays), `fact_provenance`, the holiday-coverage guard and
  `severe_weather_note`, which says that a late result with no severe-weather list assumes no warning.
-/
private def evalNar1DeadlineCli (catStr anchorStr subStr holCsv weatherCsv : String) : Except String String := do
  let cat ←
    if catStr == "public" then .ok CompanyCategory.publicWithShareCapital
    else if catStr == "guarantee" then .ok CompanyCategory.companyLimitedByGuarantee
    else if catStr == "private" then .ok CompanyCategory.privateWithShareCapital
    else .error s!"Invalid NAR1 company category: {catStr}"
  let anchor ← parseIsoStrict "anchor_date" anchorStr
  let sub ← parseIsoStrict "submission_date" subStr
  let hols ← parseIsoCsv "holidays_csv" holCsv
  let weath ← parseIsoCsv "weather_csv" weatherCsv
  validateNar1Delivery anchor sub
  match evalNar1Deadline? cat anchor sub hols weath with
  | some v =>
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr "cap622k.nar1.annual_return_fee"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("regime_applied", jStr "Cap. 622 s.662 & Cap. 622K Form NAR1 escalating registration fee"),
      ("fee_cents", jNat v.feeCents),
      ("fee_hkd", jStr (formatHKD v.feeCents)),
      ("saturday_deadline_extends", jBool false),
      ("lean_theorems", jArr (nar1DeadlineLeanTheorems.map jStr)),
      ("anchor_date", jStr anchor.toISO),
      ("submission_date", jStr sub.toISO),
      ("raw_42d_due_date", jStr v.rawDue.toISO),
      ("effective_on_time_due_date", jStr v.effectiveDue.toISO),
      ("is_on_time", jBool v.isOnTime),
      ("delay_band_index", jNat v.band.rank)
    ])
  | none =>
    .error s!"Deadline rollover exceeded {nar1MaxRolloverDays} days."

private def runNar1DeadlineCli (args : List String) : IO UInt32 := do
  match args with
  | [cat, anchor, sub, holidays, weather] =>
    match evalNar1DeadlineCli cat anchor sub holidays weather with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules nar1-deadline <private|guarantee|public> <return_date> <delivery_date> <holidays_csv> <weather_csv>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("nar1-deadline", runNar1DeadlineCli)
]

end HKRules.Rules.Cap622.Nar1Deadline
