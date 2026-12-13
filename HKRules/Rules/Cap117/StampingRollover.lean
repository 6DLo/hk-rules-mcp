/-
  HKRules.Rules.Cap117.StampingRollover
  Stamp Duty Ordinance (Cap. 117 s.4), Interpretation and General Clauses Ordinance (Cap. 1 s.71(1)(b)),
  and IRD Stamping Circular No. 02/2024:
  30-day stamping deadline arithmetic, non-holiday Saturday non-extension rule, and consecutive
  Sunday / gazetted public holiday / severe-weather (Gale T8+ or Black Rainstorm) rollover loop.
-/

import HKRules.Kernel.EffectiveDate

namespace HKRules.Rules.Cap117.StampingRollover

open HKRules.Kernel.EffectiveDate

/-- Convert Gregorian `YMD` (`year ≥ 1900`) to days since proleptic `0000-03-01` (Hinnant 400-year era algorithm). -/
def toDayNum (d : YMD) : Nat :=
  let y := if d.month ≤ 2 then d.year - 1 else d.year
  let era := y / 400
  let yoe := y - era * 400
  let mp := if d.month > 2 then d.month - 3 else d.month + 9
  let doy := (153 * mp + 2) / 5 + d.day - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

/-- Inverse conversion from days since proleptic `0000-03-01` back to Gregorian `YMD`. -/
def fromDayNum (z : Nat) : YMD :=
  let era := z / 146097
  let doe := z - era * 146097
  let yoe := (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
  let y := yoe + era * 400
  let doy := doe - (365 * yoe + yoe / 4 - yoe / 100)
  let mp := (5 * doy + 2) / 153
  let day := doy - (153 * mp + 2) / 5 + 1
  let month := if mp < 10 then mp + 3 else mp - 9
  let year := if month ≤ 2 then y + 1 else y
  { year := year, month := month, day := day }

/-- Day of week (`0 = Sunday`, `1 = Monday`, ..., `5 = Friday`, `6 = Saturday`). -/
def dayOfWeek (z : Nat) : Nat :=
  (z + 3) % 7

/-- Add `n` calendar days to `d`. -/
def addDays (d : YMD) (n : Nat) : YMD :=
  fromDayNum (toDayNum d + n)

def isSundayDay (z : Nat) : Bool :=
  dayOfWeek z == 0

def isSaturdayDay (z : Nat) : Bool :=
  dayOfWeek z == 6

/-- A day is a dies non for Cap. 117 stamping iff it is Sunday, a gazetted public holiday, or a severe-weather day. -/
def isBlockedDay (holidayDays weatherDays : List Nat) (z : Nat) : Bool :=
  isSundayDay z || holidayDays.contains z || weatherDays.contains z

/-- Fuel-bounded forward rollover loop returning `some (effectiveDayNum, rolloverSteps)` or `none` if fuel is exhausted. -/
def rolloverDayNum (holidayDays weatherDays : List Nat) : Nat → Nat → Option (Nat × Nat)
  | 0, cur =>
    if isBlockedDay holidayDays weatherDays cur then none else some (cur, 0)
  | fuel + 1, cur =>
    if isBlockedDay holidayDays weatherDays cur then
      match rolloverDayNum holidayDays weatherDays fuel (cur + 1) with
      | some (finalDay, steps) => some (finalDay, steps + 1)
      | none => none
    else
      some (cur, 0)

/-- Verified verdict for Cap. 117 s.4 30-day stamping deadline evaluation. -/
structure Stamping30dVerdict where
  rawDue : YMD
  effectiveDue : YMD
  rolloverDays : Nat
  isOnTime : Bool
  deriving Repr, DecidableEq

/-- Total Option-returning evaluator for Cap. 117 30-day stamping time limit. -/
def evalStamping30d? (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat := 366) :
    Option Stamping30dVerdict :=
  let holDays := holidays.map toDayNum
  let weathDays := severeWeather.map toDayNum
  let rawDay := toDayNum anchor + 30
  let subDay := toDayNum sub
  match rolloverDayNum holDays weathDays fuel rawDay with
  | some (effDay, steps) =>
    some {
      rawDue := fromDayNum rawDay
      effectiveDue := fromDayNum effDay
      rolloverDays := steps
      isOnTime := decide (subDay ≤ effDay)
    }
  | none => none

/-- High-level evaluator for Cap. 117 30-day stamping time limit (`fuel := 366`). -/
def evalStamping30d (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat := 366) :
    Stamping30dVerdict :=
  let rawDay := toDayNum anchor + 30
  let rawYmd := fromDayNum rawDay
  match evalStamping30d? anchor sub holidays severeWeather fuel with
  | some v => v
  | none =>
    {
      rawDue := rawYmd
      effectiveDue := rawYmd
      rolloverDays := 0
      isOnTime := decide (toDayNum sub ≤ rawDay)
    }

/-- Kernel-checked bijection and weekday anchor verification across 2024-2027 (including leap day 2024-02-29). -/
theorem hinnant_calendar_anchors_verified :
    fromDayNum (toDayNum { year := 2024, month := 2, day := 29 }) = { year := 2024, month := 2, day := 29 } ∧
      addDays { year := 2024, month := 2, day := 29 } 1 = { year := 2024, month := 3, day := 1 } ∧
      addDays { year := 2024, month := 1, day := 30 } 30 = { year := 2024, month := 2, day := 29 } ∧
      addDays { year := 2025, month := 1, day := 30 } 30 = { year := 2025, month := 3, day := 1 } ∧
      addDays { year := 2026, month := 11, day := 25 } 30 = { year := 2026, month := 12, day := 25 } ∧
      addDays { year := 2026, month := 12, day := 15 } 30 = { year := 2027, month := 1, day := 14 } ∧
      dayOfWeek (toDayNum { year := 2026, month := 12, day := 25 }) = 5 ∧
      dayOfWeek (toDayNum { year := 2026, month := 12, day := 26 }) = 6 ∧
      dayOfWeek (toDayNum { year := 2026, month := 12, day := 27 }) = 0 ∧
      dayOfWeek (toDayNum { year := 2026, month := 6, day := 6 }) = 6 := by
  decide

/-- Theorem 1: Unblocked days (non-Sunday, non-holiday, non-severe-weather) never roll forward (`0` steps). -/
theorem stamping_rollover_idempotent_unblocked
    (hols weath : List Nat) (fuel z : Nat)
    (hUnblocked : isBlockedDay hols weath z = false) :
    rolloverDayNum hols weath fuel z = some (z, 0) := by
  cases fuel with
  | zero =>
    simp [rolloverDayNum, hUnblocked]
  | succ n =>
    simp [rolloverDayNum, hUnblocked]

/-- Theorem 2: Under Cap. 117 s.4 / Cap. 1 s.71(1)(b), a non-holiday, non-severe-weather Saturday does NOT roll over. -/
theorem stamping_saturday_non_holiday_does_not_roll
    (hols weath : List Nat) (fuel z : Nat)
    (hSat : isSaturdayDay z = true)
    (hNotHol : hols.contains z = false)
    (hNotWeath : weath.contains z = false) :
    isBlockedDay hols weath z = false ∧
      rolloverDayNum hols weath fuel z = some (z, 0) ∧
      (evalStamping30d
        { year := 2026, month := 5, day := 7 }
        { year := 2026, month := 6, day := 8 }
        [{ year := 2026, month := 6, day := 19 }]
        []).effectiveDue = { year := 2026, month := 6, day := 6 } ∧
      (evalStamping30d
        { year := 2026, month := 5, day := 7 }
        { year := 2026, month := 6, day := 8 }
        [{ year := 2026, month := 6, day := 19 }]
        []).isOnTime = false := by
  have hDow : dayOfWeek z = 6 := Nat.eq_of_beq_eq_true hSat
  have hNotSun : isSundayDay z = false := by
    unfold isSundayDay
    rw [hDow]
    rfl
  have hUnblocked : isBlockedDay hols weath z = false := by
    unfold isBlockedDay
    rw [hNotSun, hNotHol, hNotWeath]
    rfl
  refine ⟨hUnblocked, stamping_rollover_idempotent_unblocked hols weath fuel z hUnblocked, ?_, ?_⟩
  · decide
  · decide

/-- Theorem 3: Any terminating rollover advances monotonically by exact `steps` and is bounded by `fuel`. -/
theorem stamping_rollover_non_regressing_and_bounded
    (hols weath : List Nat) (fuel raw eff steps : Nat)
    (hRoll : rolloverDayNum hols weath fuel raw = some (eff, steps)) :
    eff = raw + steps ∧ raw ≤ eff ∧ steps ≤ fuel := by
  induction fuel generalizing raw steps with
  | zero =>
    unfold rolloverDayNum at hRoll
    cases hB : isBlockedDay hols weath raw with
    | true =>
      simp [hB] at hRoll
    | false =>
      simp [hB] at hRoll
      rcases hRoll with ⟨rfl, rfl⟩
      exact ⟨Nat.add_zero raw |>.symm, Nat.le_refl raw, Nat.le_refl 0⟩
  | succ n ih =>
    unfold rolloverDayNum at hRoll
    cases hB : isBlockedDay hols weath raw with
    | false =>
      simp [hB] at hRoll
      rcases hRoll with ⟨rfl, rfl⟩
      exact ⟨Nat.add_zero raw |>.symm, Nat.le_refl raw, Nat.zero_le (n + 1)⟩
    | true =>
      simp [hB] at hRoll
      cases hRec : rolloverDayNum hols weath n (raw + 1) with
      | none =>
        simp [hRec] at hRoll
      | some pair =>
        rcases pair with ⟨finalDay, innerSteps⟩
        simp [hRec] at hRoll
        rcases hRoll with ⟨rfl, rfl⟩
        have ⟨hEq, hLe, hFuel⟩ := ih (raw + 1) innerSteps hRec
        refine ⟨?_, ?_, Nat.succ_le_succ hFuel⟩
        · rw [hEq, Nat.add_right_comm, Nat.add_assoc]
        · exact Nat.le_trans (Nat.le_succ raw) hLe

/-- Theorem 4: Any terminating rollover lands strictly on an unblocked day (not Sunday, not holiday, not severe weather). -/
theorem stamping_rollover_lands_on_unblocked_day
    (hols weath : List Nat) (fuel raw eff steps : Nat)
    (hRoll : rolloverDayNum hols weath fuel raw = some (eff, steps)) :
    isBlockedDay hols weath eff = false ∧
      isSundayDay eff = false ∧
      hols.contains eff = false ∧
      weath.contains eff = false := by
  have hUnblocked : isBlockedDay hols weath eff = false := by
    induction fuel generalizing raw steps with
    | zero =>
      unfold rolloverDayNum at hRoll
      cases hB : isBlockedDay hols weath raw with
      | true =>
        simp [hB] at hRoll
      | false =>
        simp [hB] at hRoll
        rcases hRoll with ⟨rfl, _⟩
        exact hB
    | succ n ih =>
      unfold rolloverDayNum at hRoll
      cases hB : isBlockedDay hols weath raw with
      | false =>
        simp [hB] at hRoll
        rcases hRoll with ⟨rfl, _⟩
        exact hB
      | true =>
        simp [hB] at hRoll
        cases hRec : rolloverDayNum hols weath n (raw + 1) with
        | none =>
          simp [hRec] at hRoll
        | some pair =>
          rcases pair with ⟨finalDay, innerSteps⟩
          simp [hRec] at hRoll
          rcases hRoll with ⟨hFinal, _⟩
          subst hFinal
          exact ih (raw + 1) innerSteps hRec
  have hParts : (isSundayDay eff || hols.contains eff || weath.contains eff) = false := hUnblocked
  rw [Bool.or_eq_false_iff, Bool.or_eq_false_iff] at hParts
  exact ⟨hUnblocked, hParts.1.1, hParts.1.2, hParts.2⟩

/--
  Theorem 5: IRD Stamping Circular No. 02/2024 multi-day consecutive holiday + Sunday + severe-weather chain:
  Anchor `2026-11-25` + 30 days = raw due `2026-12-25` (Christmas Friday), rolling across `2026-12-25` (holiday),
  `2026-12-26` (Boxing Day Saturday holiday), `2026-12-27` (Sunday), and `2026-12-28` (T8 / Black Rainstorm)
  to effective due `2026-12-29` (`4` rollover steps).
-/
theorem ird_circular_02_2024_christmas_weather_chain :
    evalStamping30d
      { year := 2026, month := 11, day := 25 }
      { year := 2026, month := 12, day := 29 }
      [{ year := 2026, month := 12, day := 25 }, { year := 2026, month := 12, day := 26 }]
      [{ year := 2026, month := 12, day := 28 }] =
      {
        rawDue := { year := 2026, month := 12, day := 25 }
        effectiveDue := { year := 2026, month := 12, day := 29 }
        rolloverDays := 4
        isOnTime := true
      } ∧
    (evalStamping30d
      { year := 2026, month := 11, day := 25 }
      { year := 2026, month := 12, day := 30 }
      [{ year := 2026, month := 12, day := 25 }, { year := 2026, month := 12, day := 26 }]
      [{ year := 2026, month := 12, day := 28 }]).isOnTime = false := by
  decide

end HKRules.Rules.Cap117.StampingRollover
