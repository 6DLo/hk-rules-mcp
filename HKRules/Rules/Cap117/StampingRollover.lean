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

/-
  General properties of the shared rollover loop (#143). `rolloverDayNum` is used by the Cap. 117 30-day
  stamping deadline (fuel 366) and by the Cap. 622 Form NAR1 42-day deadline
  (`HKRules.Rules.Cap622.Nar1Deadline`, fuel 90 = `MAX_ROLLOVER_DAYS`), so these theorems hold for any
  holiday list, any severe-weather list and any fuel.
-/

/--
  Theorem 6 (specification of the rollover loop): `rolloverDayNum` returns `(eff, steps)` exactly when
  `eff = raw + steps`, `steps ≤ fuel`, `eff` is not blocked, and every one of the `steps` days skipped
  (`raw`, `raw + 1`, ..., `eff - 1`) is blocked (a Sunday, a gazetted holiday or a severe-weather day).
  So the result is the next eligible day on or after `raw`, and it does not depend on the fuel as long as
  the fuel covers the run of blocked days.
-/
theorem rollover_some_iff_next_eligible_within_fuel
    (hols weath : List Nat) (fuel raw eff steps : Nat) :
    rolloverDayNum hols weath fuel raw = some (eff, steps) ↔
      eff = raw + steps ∧ steps ≤ fuel ∧ isBlockedDay hols weath eff = false ∧
        ∀ k, k < steps → isBlockedDay hols weath (raw + k) = true := by
  induction fuel generalizing raw eff steps with
  | zero =>
    unfold rolloverDayNum
    cases hB : isBlockedDay hols weath raw with
    | true =>
      simp only [ite_true, reduceCtorEq, false_iff]
      rintro ⟨hEff, hSteps, hUnb, -⟩
      have : steps = 0 := Nat.le_zero.mp hSteps
      subst this
      rw [Nat.add_zero] at hEff
      subst hEff
      rw [hB] at hUnb
      exact Bool.noConfusion hUnb
    | false =>
      simp only [Bool.false_eq_true, ite_false, Option.some.injEq, Prod.mk.injEq]
      constructor
      · rintro ⟨rfl, rfl⟩
        exact ⟨rfl, Nat.le_refl 0, hB, fun k hk => absurd hk (Nat.not_lt_zero k)⟩
      · rintro ⟨hEff, hSteps, -, -⟩
        have : steps = 0 := Nat.le_zero.mp hSteps
        subst this
        exact ⟨by omega, rfl⟩
  | succ n ih =>
    unfold rolloverDayNum
    cases hB : isBlockedDay hols weath raw with
    | false =>
      simp only [Bool.false_eq_true, ite_false, Option.some.injEq, Prod.mk.injEq]
      constructor
      · rintro ⟨rfl, rfl⟩
        exact ⟨rfl, Nat.zero_le _, hB, fun k hk => absurd hk (Nat.not_lt_zero k)⟩
      · rintro ⟨hEff, -, -, hSkip⟩
        cases steps with
        | zero => exact ⟨by omega, rfl⟩
        | succ s =>
          have h0 := hSkip 0 (Nat.succ_pos s)
          rw [Nat.add_zero, hB] at h0
          exact Bool.noConfusion h0
    | true =>
      simp only [ite_true]
      cases hRec : rolloverDayNum hols weath n (raw + 1) with
      | none =>
        simp only [reduceCtorEq, false_iff]
        rintro ⟨hEff, hSteps, hUnb, hSkip⟩
        cases steps with
        | zero =>
          rw [Nat.add_zero] at hEff
          subst hEff
          rw [hB] at hUnb
          exact Bool.noConfusion hUnb
        | succ s =>
          have hSome : rolloverDayNum hols weath n (raw + 1) = some (eff, s) := by
            refine (ih (raw + 1) eff s).mpr ⟨by omega, by omega, hUnb, fun k hk => ?_⟩
            have := hSkip (k + 1) (Nat.succ_lt_succ hk)
            rwa [Nat.add_assoc, Nat.add_comm 1 k]
          rw [hRec] at hSome
          cases hSome
      | some pair =>
        rcases pair with ⟨e', s'⟩
        simp only [Option.some.injEq, Prod.mk.injEq]
        have hIH := (ih (raw + 1) e' s').mp hRec
        constructor
        · rintro ⟨rfl, rfl⟩
          refine ⟨by omega, by omega, hIH.2.2.1, fun k hk => ?_⟩
          cases k with
          | zero => rw [Nat.add_zero]; exact hB
          | succ j =>
            have := hIH.2.2.2 j (by omega)
            rwa [Nat.add_assoc, Nat.add_comm 1 j] at this
        · rintro ⟨hEff, hSteps, hUnb, hSkip⟩
          cases steps with
          | zero =>
            rw [Nat.add_zero] at hEff
            subst hEff
            rw [hB] at hUnb
            exact Bool.noConfusion hUnb
          | succ s =>
            have hSome : rolloverDayNum hols weath n (raw + 1) = some (eff, s) := by
              refine (ih (raw + 1) eff s).mpr ⟨by omega, by omega, hUnb, fun k hk => ?_⟩
              have := hSkip (k + 1) (Nat.succ_lt_succ hk)
              rwa [Nat.add_assoc, Nat.add_comm 1 k]
            rw [hRec] at hSome
            simp only [Option.some.injEq, Prod.mk.injEq] at hSome
            exact ⟨hSome.1, by omega⟩

/--
  Theorem 7 (next eligible day): a terminating rollover lands on the FIRST unblocked day on or after `raw`.
  Every day from `raw` up to (but excluding) `eff` is blocked, and `eff` is no later than any unblocked
  day on or after `raw`.
-/
theorem rollover_first_eligible_day
    (hols weath : List Nat) (fuel raw eff steps : Nat)
    (hRoll : rolloverDayNum hols weath fuel raw = some (eff, steps)) :
    raw ≤ eff ∧ isBlockedDay hols weath eff = false ∧
      (∀ d, raw ≤ d → d < eff → isBlockedDay hols weath d = true) ∧
      (∀ d, raw ≤ d → isBlockedDay hols weath d = false → eff ≤ d) := by
  obtain ⟨hEff, -, hUnb, hSkip⟩ := (rollover_some_iff_next_eligible_within_fuel hols weath fuel raw eff steps).mp hRoll
  have hBetween : ∀ d, raw ≤ d → d < eff → isBlockedDay hols weath d = true := by
    intro d hLo hHi
    have := hSkip (d - raw) (by omega)
    rwa [Nat.add_sub_cancel' hLo] at this
  refine ⟨by omega, hUnb, hBetween, fun d hLo hUnbD => ?_⟩
  apply Nat.le_of_not_lt
  intro hLt
  rw [hBetween d hLo hLt] at hUnbD
  exact Bool.noConfusion hUnbD

/--
  Theorem 8 (monotonicity): a later (or equal) raw due date never gives an earlier effective due date,
  for any fuel on either side.
-/
theorem rollover_monotone_in_raw
    (hols weath : List Nat) (fuel₁ fuel₂ raw₁ raw₂ eff₁ eff₂ steps₁ steps₂ : Nat)
    (hRaw : raw₁ ≤ raw₂)
    (hRoll₁ : rolloverDayNum hols weath fuel₁ raw₁ = some (eff₁, steps₁))
    (hRoll₂ : rolloverDayNum hols weath fuel₂ raw₂ = some (eff₂, steps₂)) :
    eff₁ ≤ eff₂ := by
  have h₁ := rollover_first_eligible_day hols weath fuel₁ raw₁ eff₁ steps₁ hRoll₁
  have h₂ := rollover_first_eligible_day hols weath fuel₂ raw₂ eff₂ steps₂ hRoll₂
  exact h₁.2.2.2 eff₂ (Nat.le_trans hRaw h₂.1) h₂.2.1

/--
  Theorem 9 (idempotence): rolling the effective due date over again, with any fuel, leaves it unchanged
  with `0` further steps.
-/
theorem rollover_idempotent
    (hols weath : List Nat) (fuel fuel' raw eff steps : Nat)
    (hRoll : rolloverDayNum hols weath fuel raw = some (eff, steps)) :
    rolloverDayNum hols weath fuel' eff = some (eff, 0) :=
  stamping_rollover_idempotent_unblocked hols weath fuel' eff
    (stamping_rollover_lands_on_unblocked_day hols weath fuel raw eff steps hRoll).1

/--
  Theorem 10 (fuel only bounds the loop): a rollover that succeeds within `fuel` steps returns the same day
  and step count with any larger fuel. A 90-step result (`MAX_ROLLOVER_DAYS` in `hk_rules_mcp/mcp_server.py`)
  is therefore also the 366-step result used by the `stamping30d` CLI.
-/
theorem rollover_fuel_monotone
    (hols weath : List Nat) (fuel fuel' raw eff steps : Nat)
    (hFuel : fuel ≤ fuel')
    (hRoll : rolloverDayNum hols weath fuel raw = some (eff, steps)) :
    rolloverDayNum hols weath fuel' raw = some (eff, steps) := by
  obtain ⟨hEff, hSteps, hUnb, hSkip⟩ := (rollover_some_iff_next_eligible_within_fuel hols weath fuel raw eff steps).mp hRoll
  exact (rollover_some_iff_next_eligible_within_fuel hols weath fuel' raw eff steps).mpr
    ⟨hEff, Nat.le_trans hSteps hFuel, hUnb, hSkip⟩

/--
  Theorem 11 (fuel exhaustion): the loop returns `none` exactly when `raw`, `raw + 1`, ..., `raw + fuel`
  are all blocked, i.e. `fuel + 1` consecutive blocked days (91 for `fuel = 90`, where Python raises
  `ValueError`).
-/
theorem rollover_none_iff_all_blocked_within_fuel
    (hols weath : List Nat) (fuel raw : Nat) :
    rolloverDayNum hols weath fuel raw = none ↔
      ∀ j, j ≤ fuel → isBlockedDay hols weath (raw + j) = true := by
  induction fuel generalizing raw with
  | zero =>
    unfold rolloverDayNum
    cases hB : isBlockedDay hols weath raw with
    | true =>
      simp only [ite_true, true_iff]
      intro j hj
      rw [Nat.le_zero.mp hj, Nat.add_zero]
      exact hB
    | false =>
      simp only [Bool.false_eq_true, ite_false, reduceCtorEq, false_iff]
      intro hAll
      have := hAll 0 (Nat.le_refl 0)
      rw [Nat.add_zero, hB] at this
      exact Bool.noConfusion this
  | succ n ih =>
    unfold rolloverDayNum
    cases hB : isBlockedDay hols weath raw with
    | false =>
      simp only [Bool.false_eq_true, ite_false, reduceCtorEq, false_iff]
      intro hAll
      have := hAll 0 (Nat.zero_le _)
      rw [Nat.add_zero, hB] at this
      exact Bool.noConfusion this
    | true =>
      simp only [ite_true]
      have hIH := ih (raw + 1)
      constructor
      · intro hNone j hj
        cases j with
        | zero => rw [Nat.add_zero]; exact hB
        | succ i =>
          cases hRec : rolloverDayNum hols weath n (raw + 1) with
          | some pair => rw [hRec] at hNone; cases hNone
          | none =>
            have := hIH.mp hRec i (by omega)
            rwa [Nat.add_assoc, Nat.add_comm 1 i] at this
      · intro hAll
        have hRec : rolloverDayNum hols weath n (raw + 1) = none := by
          refine hIH.mpr fun i hi => ?_
          have := hAll (i + 1) (by omega)
          rwa [Nat.add_assoc, Nat.add_comm 1 i]
        rw [hRec]

/-
  General Cap. 117 30-day stamping theorems (#143). They hold for every instrument date, submission date,
  holiday list, severe-weather list and fuel (366 in the `stamping30d` CLI, `MAX_ROLLOVER_DAYS = 90` in
  `hk_deadline_penalty_eval`), and rest on Theorems 6-11 above. Dates are compared as Hinnant day numbers
  (`toDayNum`); the verdict's `YMD` fields are `fromDayNum` of those day numbers.
-/

private theorem evalStamping30d?_eq_some_iff (anchor sub : YMD) (holidays severeWeather : List YMD)
    (fuel : Nat) (v : Stamping30dVerdict) :
    evalStamping30d? anchor sub holidays severeWeather fuel = some v ↔
      ∃ effDay steps,
        rolloverDayNum (holidays.map toDayNum) (severeWeather.map toDayNum) fuel (toDayNum anchor + 30) =
            some (effDay, steps) ∧
          ({ rawDue := fromDayNum (toDayNum anchor + 30)
             effectiveDue := fromDayNum effDay
             rolloverDays := steps
             isOnTime := decide (toDayNum sub ≤ effDay) } : Stamping30dVerdict) = v := by
  unfold evalStamping30d?
  dsimp only
  cases hRoll : rolloverDayNum (holidays.map toDayNum) (severeWeather.map toDayNum) fuel
      (toDayNum anchor + 30) with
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
  Theorem 12 (the 30-day stamping due date is the next eligible day): for every successful evaluation the
  raw due date is the instrument date + 30 days, and the effective due date is the first day on or after it
  that is not a Sunday, a gazetted public holiday or a severe-weather day. Every day skipped is blocked, the
  effective due date is no later than any unblocked day on or after the raw due date, the rollover count is
  the number of days skipped (at most `fuel`), and the instrument is on time exactly when it is submitted on
  or before the effective due date.
-/
theorem stamping_effective_due_is_first_eligible_day
    (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat) (v : Stamping30dVerdict)
    (hEval : evalStamping30d? anchor sub holidays severeWeather fuel = some v) :
    ∃ effDay,
      v.rawDue = fromDayNum (toDayNum anchor + 30) ∧
      v.effectiveDue = fromDayNum effDay ∧
      toDayNum anchor + 30 ≤ effDay ∧
      v.rolloverDays = effDay - (toDayNum anchor + 30) ∧
      v.rolloverDays ≤ fuel ∧
      isBlockedDay (holidays.map toDayNum) (severeWeather.map toDayNum) effDay = false ∧
      (∀ d, toDayNum anchor + 30 ≤ d → d < effDay →
        isBlockedDay (holidays.map toDayNum) (severeWeather.map toDayNum) d = true) ∧
      (∀ d, toDayNum anchor + 30 ≤ d →
        isBlockedDay (holidays.map toDayNum) (severeWeather.map toDayNum) d = false → effDay ≤ d) ∧
      (v.isOnTime = true ↔ toDayNum sub ≤ effDay) := by
  obtain ⟨effDay, steps, hRoll, rfl⟩ :=
    (evalStamping30d?_eq_some_iff anchor sub holidays severeWeather fuel v).mp hEval
  obtain ⟨hEff, hSteps, -, -⟩ := (rollover_some_iff_next_eligible_within_fuel _ _ _ _ _ _).mp hRoll
  obtain ⟨hLe, hUnb, hBetween, hFirst⟩ := rollover_first_eligible_day _ _ _ _ _ _ hRoll
  refine ⟨effDay, rfl, rfl, hLe, ?_, hSteps, hUnb, hBetween, hFirst, decide_eq_true_iff⟩
  show steps = effDay - (toDayNum anchor + 30)
  omega

/--
  Theorem 13 (only the submission date decides lateness): for the same instrument date, holidays and
  severe-weather days, the raw due date, effective due date and rollover count do not depend on the
  submission date or on the fuel, and an earlier (or equal) submission is on time whenever a later one is.
-/
theorem stamping_on_time_antitone_in_submission
    (anchor sub₁ sub₂ : YMD) (holidays severeWeather : List YMD) (fuel₁ fuel₂ : Nat)
    (v₁ v₂ : Stamping30dVerdict)
    (hSub : toDayNum sub₁ ≤ toDayNum sub₂)
    (hEval₁ : evalStamping30d? anchor sub₁ holidays severeWeather fuel₁ = some v₁)
    (hEval₂ : evalStamping30d? anchor sub₂ holidays severeWeather fuel₂ = some v₂) :
    v₁.rawDue = v₂.rawDue ∧ v₁.effectiveDue = v₂.effectiveDue ∧ v₁.rolloverDays = v₂.rolloverDays ∧
      (v₂.isOnTime = true → v₁.isOnTime = true) := by
  obtain ⟨effDay₁, steps₁, hRoll₁, rfl⟩ :=
    (evalStamping30d?_eq_some_iff anchor sub₁ holidays severeWeather fuel₁ v₁).mp hEval₁
  obtain ⟨effDay₂, steps₂, hRoll₂, rfl⟩ :=
    (evalStamping30d?_eq_some_iff anchor sub₂ holidays severeWeather fuel₂ v₂).mp hEval₂
  have h₁₂ := rollover_monotone_in_raw _ _ fuel₁ fuel₂ _ _ effDay₁ effDay₂ steps₁ steps₂
    (Nat.le_refl _) hRoll₁ hRoll₂
  have h₂₁ := rollover_monotone_in_raw _ _ fuel₂ fuel₁ _ _ effDay₂ effDay₁ steps₂ steps₁
    (Nat.le_refl _) hRoll₂ hRoll₁
  have hE₁ := ((rollover_some_iff_next_eligible_within_fuel _ _ _ _ _ _).mp hRoll₁).1
  have hE₂ := ((rollover_some_iff_next_eligible_within_fuel _ _ _ _ _ _).mp hRoll₂).1
  have hEq : effDay₂ = effDay₁ := Nat.le_antisymm h₂₁ h₁₂
  subst hEq
  have hSteps : steps₂ = steps₁ := by omega
  subst hSteps
  refine ⟨rfl, rfl, rfl, fun h₂ => ?_⟩
  have h₂' : toDayNum sub₂ ≤ effDay₂ := of_decide_eq_true h₂
  exact decide_eq_true (Nat.le_trans hSub h₂')

/--
  Theorem 14 (monotone in the instrument date): with the same holidays and severe-weather days, a later
  (or equal) instrument date never gives an earlier effective due date (as day numbers), whatever the fuel,
  so a submission that is on time for the earlier instrument date is also on time for the later one.
-/
theorem stamping_effective_due_monotone_in_anchor
    (anchor₁ anchor₂ sub : YMD) (holidays severeWeather : List YMD) (fuel₁ fuel₂ : Nat)
    (v₁ v₂ : Stamping30dVerdict)
    (hAnchor : toDayNum anchor₁ ≤ toDayNum anchor₂)
    (hEval₁ : evalStamping30d? anchor₁ sub holidays severeWeather fuel₁ = some v₁)
    (hEval₂ : evalStamping30d? anchor₂ sub holidays severeWeather fuel₂ = some v₂) :
    ∃ effDay₁ effDay₂,
      v₁.effectiveDue = fromDayNum effDay₁ ∧
      v₂.effectiveDue = fromDayNum effDay₂ ∧
      effDay₁ ≤ effDay₂ ∧
      (v₁.isOnTime = true → v₂.isOnTime = true) := by
  obtain ⟨effDay₁, steps₁, hRoll₁, rfl⟩ :=
    (evalStamping30d?_eq_some_iff anchor₁ sub holidays severeWeather fuel₁ v₁).mp hEval₁
  obtain ⟨effDay₂, steps₂, hRoll₂, rfl⟩ :=
    (evalStamping30d?_eq_some_iff anchor₂ sub holidays severeWeather fuel₂ v₂).mp hEval₂
  have hMono := rollover_monotone_in_raw _ _ fuel₁ fuel₂ _ _ effDay₁ effDay₂ steps₁ steps₂
    (Nat.add_le_add_right hAnchor 30) hRoll₁ hRoll₂
  refine ⟨effDay₁, effDay₂, rfl, rfl, hMono, fun h₁ => ?_⟩
  have h₁' : toDayNum sub ≤ effDay₁ := of_decide_eq_true h₁
  exact decide_eq_true (Nat.le_trans h₁' hMono)

/--
  Theorem 15 (rollover error): `evalStamping30d?` returns `none` (the `stamping30d` CLI error, Python's
  `ValueError` past `max_rollover_days`) exactly when every day from the raw due date to `fuel` days after
  it is blocked.
-/
theorem stamping_rollover_error_iff_all_blocked_within_fuel
    (anchor sub : YMD) (holidays severeWeather : List YMD) (fuel : Nat) :
    evalStamping30d? anchor sub holidays severeWeather fuel = none ↔
      ∀ j, j ≤ fuel →
        isBlockedDay (holidays.map toDayNum) (severeWeather.map toDayNum) (toDayNum anchor + 30 + j) = true := by
  rw [← rollover_none_iff_all_blocked_within_fuel]
  unfold evalStamping30d?
  dsimp only
  cases rolloverDayNum (holidays.map toDayNum) (severeWeather.map toDayNum) fuel
      (toDayNum anchor + 30) <;> simp

end HKRules.Rules.Cap117.StampingRollover
