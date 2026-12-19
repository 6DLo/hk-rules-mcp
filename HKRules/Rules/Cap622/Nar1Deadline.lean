/-
  HKRules.Rules.Cap622.Nar1Deadline
  Companies Ordinance (Cap. 622 s.662), Companies (Fees) Regulation (Cap. 622K) and Interpretation and
  General Clauses Ordinance (Cap. 1 s.71(1)(b)): Form NAR1 annual return calendar model (issue #143).

  - Raw due date: return date (`anchor`) + 42 days (Cap. 622 s.662).
  - A non-holiday, non-severe-weather Saturday does NOT extend the 42-day period (Companies Registry rule).
  - Consecutive Sundays, gazetted public holidays and severe-weather days (Gale T8+ / Black Rainstorm) roll
    the due date forward to the next unblocked day, reusing `rolloverDayNum` from
    `HKRules.Rules.Cap117.StampingRollover` with `fuel := 90` (`MAX_ROLLOVER_DAYS` in `server/mcp_server.py`).
  - Late-delivery bands use the 3 / 6 / 9 calendar-month cutoffs from `addCalendarMonthsClamped`
    (`HKRules.Rules.Cap622.AgmDeadline`, same formula as `add_months_approx_calendar`), and these cutoffs
    are NOT rolled forward: Cap. 1 s.71(1)(b) only extends the 42-day prescribed time (maintainer decision
    on #143). Return date 2026-09-25 delivered on Monday 2026-12-28 stays in band 2 (HK$1,740) although
    the 3-month cutoff 2026-12-25 is Christmas Day.

  Every date comparison uses Hinnant day numbers (`toDayNum`), never `YMD.toKey`.

  The closed examples use `decide +kernel`: plain `decide` first reduces the instance in the elaborator,
  which hits `maxRecDepth` on the 10-field verdict, while the kernel checks the same `Decidable` instance
  directly: the proof term is the same, no compiled code is trusted (no `Lean.ofReduceBool`), and
  `#print axioms` lists no axioms.
-/

import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap622.AgmDeadline
import HKRules.Rules.Cap622.AnnualReturn

namespace HKRules.Rules.Cap622.Nar1Deadline

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Money
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum isSaturdayDay rolloverDayNum)
open HKRules.Rules.Cap622.AgmDeadline (addCalendarMonthsClamped)
open HKRules.Rules.Cap622.AnnualReturn (CompanyCategory DeliveryBand evalNar1FeeCents)

/-- Cap. 622 s.662: a Form NAR1 annual return is due within 42 days after the company's return date. -/
def nar1PrescribedDays : Nat := 42

/--
  Rollover fuel mirroring `MAX_ROLLOVER_DAYS = 90` in `server/mcp_server.py`: at most 90 rollover steps;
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
  /-- `delay_band_index` is `band.rank`. -/
  band : DeliveryBand
  /-- `fee_cents`: Cap. 622K registration fee for the company category and `band`. -/
  feeCents : Cents
  deriving Repr, DecidableEq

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
    band := band
    feeCents := evalNar1FeeCents cat band
  }

/--
  Option-returning Form NAR1 deadline evaluator mirroring the `cap622_nar1` branch of
  `hk_deadline_penalty_eval` in `server/mcp_server.py`. Returns `none` exactly when the rollover needs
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

end HKRules.Rules.Cap622.Nar1Deadline
