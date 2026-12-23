/-
  HKRules.Rules.Cap380.PwifExGratia
  Clean-room formalization of Hong Kong Protection of Wages on Insolvency Ordinance (Cap. 380)
  ss. 15, 16, 18 4-head ex-gratia payout evaluator and residual liquidation proof-of-debt claim:
  - Statutory schedule regimes routed by `termination_date`:
    * `2025-03-21_current` (>= 2025-03-21): HK$80,000 4-month wage arrears cap,
      min(1-month wages, HK$45,000) WILON cap, HK$200,000 + 50% excess Severance Payment cap
      (up to HK$295,000 on the Cap. 57 HK$390,000 SP statutory ceiling), and HK$26,000 combined
      untaken statutory annual leave + statutory holiday pay cap
    * `2022-06-17_to_2025-03-20` (2022-06-17..2025-03-20): HK$80,000 arrears, HK$45,000 WILON,
      HK$100,000 + 50% excess SP, HK$26,000 leave + holiday
    * `pre_2022-06-17` (<= 2022-06-16): HK$36,000 arrears, HK$22,500 WILON,
      HK$50,000 + 50% excess SP, HK$10,500 leave + holiday
  - Long Service Payment (`long_service_payment`) and >4-month wage arrears strictly excluded
    from PWIF ex-gratia payout (preserved in residual liquidation proof-of-debt claim)
  - Cap. 380 s.16(2)(f) leap-aware clamped 6-calendar-month application time bar split across
    `last_day_of_service + 6m` (arrears + statutory holidays) and `termination_date + 6m`
    (WILON + severance payment + untaken annual leave)
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap380.PwifExGratia

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Effective cutoff for the HK$200,000 + 50% excess PWIF severance payment schedule (`2025-03-21`). -/
def cutoff2025_03_21 : YMD :=
  { year := 2025, month := 3, day := 21 }

/-- Effective cutoff for the 17 June 2022 4-head PWIF cap schedule (`2022-06-17`). -/
def cutoff2022_06_17 : YMD :=
  { year := 2022, month := 6, day := 17 }

/-- Cap. 57 Schedule 11 aggregate statutory Severance Payment ceiling (`HK$390,000 = 39,000,000` cents). -/
def cap57SeveranceStatutoryCeilingCents : Cents :=
  39000000

/-- Statutory PWIF excess severance payment rate numerator (`1`, i.e. 50% of excess over base cap). -/
def severanceExcessRateNumerator : Nat :=
  1

/-- Statutory PWIF excess severance payment rate denominator (`2`, i.e. 50% of excess over base cap). -/
def severanceExcessRateDenominator : Nat :=
  2

/-- Maximum PWIF severance payment payout under the `2025-03-21` schedule (`HK$295,000 = 29,500,000` cents). -/
def maxPwifSeverance2025Cents : Cents :=
  29500000

/-- Boolean Gregorian calendar validity check (`1 <= month <= 12` and `1 <= day <= daysInMonth year month`). -/
def isValidYmd (d : YMD) : Bool :=
  decide (1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month)

/--
  Return exact Gregorian calendar date 6 months after `d`, clamping month-end days
  (e.g. `Aug 31 -> Feb 28` or `Feb 29`), mirroring `add_6_calendar_months` in
  `hk_rules_mcp/rules/cap380_pwif_exgratia.py`.
-/
def add6CalendarMonths (d : YMD) : YMD :=
  let targetMonth0 := (d.month - 1) + 6
  let year := d.year + targetMonth0 / 12
  let month := targetMonth0 % 12 + 1
  let day := Nat.min d.day (daysInMonth year month)
  { year := year, month := month, day := day }

/-- Statutory termination entitlement category under Cap. 57 / Cap. 380. -/
inductive TerminationEntitlementType where
  | severancePayment
  | longServicePayment
  | none
  deriving Repr, DecidableEq

def TerminationEntitlementType.toSlug : TerminationEntitlementType → String
  | .severancePayment => "severance_payment"
  | .longServicePayment => "long_service_payment"
  | .none => "none"

def parseTerminationEntitlementType (s : String) : Option TerminationEntitlementType :=
  match s.trimAscii.toString with
  | "severance_payment" => some .severancePayment
  | "long_service_payment" => some .longServicePayment
  | "none" => some .none
  | _ => Option.none

/-- Cap. 380 PWIF statutory schedule window routed by `terminationDate`. -/
inductive ScheduleRegime where
  | pre2022
  | mid2022To2025
  | current2025
  deriving Repr, DecidableEq

def ScheduleRegime.toSlug : ScheduleRegime → String
  | .pre2022 => "pre_2022-06-17"
  | .mid2022To2025 => "2022-06-17_to_2025-03-20"
  | .current2025 => "2025-03-21_current"

/-- 4-head statutory PWIF caps (in exact HK cents) for a schedule regime. -/
structure ScheduleCaps where
  arrearsCapCents : Cents
  wilonCapCents : Cents
  severanceBaseCapCents : Cents
  leaveHolidayCapCents : Cents
  deriving Repr, DecidableEq

/-- Route `terminationDate` across `2025-03-21_current`, `2022-06-17_to_2025-03-20`, and `pre_2022-06-17`. -/
def scheduleRegimeFor (termDate : YMD) : ScheduleRegime :=
  if YMD.le cutoff2025_03_21 termDate then
    .current2025
  else if YMD.le cutoff2022_06_17 termDate then
    .mid2022To2025
  else
    .pre2022

/-- Look up the 4-head PWIF caps matching `facts/cap380_pwif_exgratia.json`. -/
def scheduleCaps : ScheduleRegime → ScheduleCaps
  | .current2025 => {
      arrearsCapCents := 8000000
      wilonCapCents := 4500000
      severanceBaseCapCents := 20000000
      leaveHolidayCapCents := 2600000
    }
  | .mid2022To2025 => {
      arrearsCapCents := 8000000
      wilonCapCents := 4500000
      severanceBaseCapCents := 10000000
      leaveHolidayCapCents := 2600000
    }
  | .pre2022 => {
      arrearsCapCents := 3600000
      wilonCapCents := 2250000
      severanceBaseCapCents := 5000000
      leaveHolidayCapCents := 1050000
    }

/--
  Evaluate the Cap. 380 s.16 PWIF Severance Payment head for `regime` and statutory SP owed `spOwedCents`:
  clamps `spOwedCents` at the Cap. 57 `HK$390,000` (`39,000,000` cents) ceiling, pays 100% up to
  `severanceBaseCapCents`, and pays `50%` (`// 2`) of any excess above `severanceBaseCapCents`.
-/
def evalPwifSeveranceForRegime (regime : ScheduleRegime) (spOwedCents : Cents) : Cents :=
  let baseCap := (scheduleCaps regime).severanceBaseCapCents
  let boundedSp := Nat.min spOwedCents cap57SeveranceStatutoryCeilingCents
  if boundedSp ≤ baseCap then
    boundedSp
  else
    baseCap + ((boundedSp - baseCap) * severanceExcessRateNumerator) / severanceExcessRateDenominator

/-- Structured input for Cap. 380 PWIF 4-head ex-gratia & residual liquidation evaluation. -/
structure PwifInput where
  lastDayOfService : YMD
  terminationDate : YMD
  applicationDate : YMD
  oneMonthWagesCents : Cents
  arrearsWithin4mPriorLastDayCents : Cents := 0
  arrearsOlderThan4mCents : Cents := 0
  wilonOwedCents : Cents := 0
  terminationEntitlementType : TerminationEntitlementType := .none
  terminationEntitlementOwedCents : Cents := 0
  eligibleUntakenAnnualLeaveCents : Cents := 0
  untakenStatutoryHolidaysWithin4mCents : Cents := 0
  deriving Repr, DecidableEq

/-- Structured output receipt mirroring `eval_pwif_insolvency` in `hk_rules_mcp/rules/cap380_pwif_exgratia.py`. -/
structure PwifResult where
  scheduleRegime : ScheduleRegime
  lastDayDeadline6mDate : YMD
  terminationDeadline6mDate : YMD
  applicationDeadline6mDate : YMD
  arrearsAndStatHolidaysTimeBarred : Bool
  terminationHeadsTimeBarred : Bool
  s16_2_fTimeBarred : Bool
  lspExcludedFromPwif : Bool
  severanceBaseCapCents : Cents
  pwifArrearsOfWagesCents : Cents
  pwifWilonCents : Cents
  pwifSeverancePaymentCents : Cents
  pwifLeaveAndHolidayCents : Cents
  totalPwifExgratiaCents : Cents
  totalGrossOwedCents : Cents
  residualLiquidationClaimCents : Cents
  deriving Repr, DecidableEq

/-- Validate domain invariants matching `eval_pwif_insolvency` in `hk_rules_mcp/rules/cap380_pwif_exgratia.py`. -/
def validatePwifInput (inp : PwifInput) : Except String Unit := do
  if !isValidYmd inp.lastDayOfService then
    .error s!"Invalid last_day_of_service: {inp.lastDayOfService.toISO}"
  if !isValidYmd inp.terminationDate then
    .error s!"Invalid termination_date: {inp.terminationDate.toISO}"
  if !isValidYmd inp.applicationDate then
    .error s!"Invalid application_date: {inp.applicationDate.toISO}"
  if decide (inp.terminationDate.toKey < inp.lastDayOfService.toKey) then
    .error "termination_date must be on or after last_day_of_service."
  if decide (inp.applicationDate.toKey < inp.lastDayOfService.toKey) then
    .error "application_date must be on or after last_day_of_service."
  if decide (inp.applicationDate.toKey < inp.terminationDate.toKey) then
    .error "application_date must be on or after termination_date."
  if inp.terminationEntitlementType == .none && inp.terminationEntitlementOwedCents > 0 then
    .error "termination_entitlement_owed_cents must be 0 when termination_entitlement_type is 'none'."
  .ok ()

/--
  Deterministic Cap. 380 PWIF 4-head ex-gratia payout and residual liquidation claim evaluator,
  mirroring `eval_pwif_insolvency` in `hk_rules_mcp/rules/cap380_pwif_exgratia.py`.
-/
def evalPwifInsolvency (inp : PwifInput) : PwifResult :=
  let regime := scheduleRegimeFor inp.terminationDate
  let sched := scheduleCaps regime
  let lastDayDeadline := add6CalendarMonths inp.lastDayOfService
  let termDeadline := add6CalendarMonths inp.terminationDate
  let arrearsBarred := decide (lastDayDeadline.toKey < inp.applicationDate.toKey)
  let termBarred := decide (termDeadline.toKey < inp.applicationDate.toKey)
  let allBarred := arrearsBarred && termBarred
  let lspExcluded := inp.terminationEntitlementType == .longServicePayment
  let totalGrossOwed :=
    inp.arrearsWithin4mPriorLastDayCents
      + inp.arrearsOlderThan4mCents
      + inp.wilonOwedCents
      + inp.terminationEntitlementOwedCents
      + inp.eligibleUntakenAnnualLeaveCents
      + inp.untakenStatutoryHolidaysWithin4mCents
  let pwifArrears :=
    if arrearsBarred then
      0
    else
      Nat.min inp.arrearsWithin4mPriorLastDayCents sched.arrearsCapCents
  let effectiveStatHols :=
    if arrearsBarred then
      0
    else
      inp.untakenStatutoryHolidaysWithin4mCents
  let pwifWilon :=
    if termBarred then
      0
    else
      Nat.min inp.wilonOwedCents (Nat.min inp.oneMonthWagesCents sched.wilonCapCents)
  let pwifSeverance :=
    if termBarred then
      0
    else if inp.terminationEntitlementType == .severancePayment then
      evalPwifSeveranceForRegime regime inp.terminationEntitlementOwedCents
    else
      0
  let effectiveAnnualLeave :=
    if termBarred then
      0
    else
      inp.eligibleUntakenAnnualLeaveCents
  let pwifLeaveHoliday :=
    Nat.min (effectiveAnnualLeave + effectiveStatHols) sched.leaveHolidayCapCents
  let totalPwif :=
    pwifArrears + pwifWilon + pwifSeverance + pwifLeaveHoliday
  let residualClaim := totalGrossOwed - totalPwif
  {
    scheduleRegime := regime
    lastDayDeadline6mDate := lastDayDeadline
    terminationDeadline6mDate := termDeadline
    applicationDeadline6mDate := termDeadline
    arrearsAndStatHolidaysTimeBarred := arrearsBarred
    terminationHeadsTimeBarred := termBarred
    s16_2_fTimeBarred := allBarred
    lspExcludedFromPwif := lspExcluded
    severanceBaseCapCents := sched.severanceBaseCapCents
    pwifArrearsOfWagesCents := pwifArrears
    pwifWilonCents := pwifWilon
    pwifSeverancePaymentCents := pwifSeverance
    pwifLeaveAndHolidayCents := pwifLeaveHoliday
    totalPwifExgratiaCents := totalPwif
    totalGrossOwedCents := totalGrossOwed
    residualLiquidationClaimCents := residualClaim
  }

/-! ## Private Arithmetic & Calendar Helpers -/

private theorem daysInMonth_ge_28 (y m : Nat) (hm1 : 1 ≤ m) (hm2 : m ≤ 12) :
    28 ≤ daysInMonth y m := by
  have hm :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
      m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by
    omega
  rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    first | decide | (unfold daysInMonth; cases isLeapYear y <;> decide)

private theorem daysInMonth_le_31 (y m : Nat) :
    daysInMonth y m ≤ 31 := by
  unfold daysInMonth
  split <;> first | decide | (cases isLeapYear y <;> decide)

private theorem add6CalendarMonths_preserves_valid (d : YMD) (hd : isValidYmd d = true) :
    isValidYmd (add6CalendarMonths d) = true := by
  unfold isValidYmd at hd ⊢
  simp only [decide_eq_true_eq] at hd ⊢
  rcases hd with ⟨_, _, hd1, _⟩
  unfold add6CalendarMonths
  dsimp
  have hm1 : 1 ≤ ((d.month - 1) + 6) % 12 + 1 := by omega
  have hm2 : ((d.month - 1) + 6) % 12 + 1 ≤ 12 := by omega
  have h28 :
      28 ≤ daysInMonth (d.year + ((d.month - 1) + 6) / 12) (((d.month - 1) + 6) % 12 + 1) :=
    daysInMonth_ge_28 _ _ hm1 hm2
  refine ⟨hm1, hm2, ?_, Nat.min_le_right _ _⟩
  simp only [Nat.min_def]
  split
  · exact hd1
  · exact Nat.le_trans (by decide : 1 ≤ 28) h28

private theorem add6CalendarMonths_year_month_index (d : YMD) :
    (add6CalendarMonths d).year * 12 + ((add6CalendarMonths d).month - 1) =
      d.year * 12 + (d.month - 1) + 6 := by
  unfold add6CalendarMonths
  dsimp
  omega

private theorem ymd_key_split
    (ya ma da yb mb db : Nat)
    (hma1 : 1 ≤ ma) (hma2 : ma ≤ 12) (hda1 : 1 ≤ da) (hda2 : da ≤ 31)
    (hmb1 : 1 ≤ mb) (hmb2 : mb ≤ 12) (hdb1 : 1 ≤ db) (hdb2 : db ≤ 31)
    (hLe : ya * 10000 + ma * 100 + da ≤ yb * 10000 + mb * 100 + db) :
    (ya = yb ∧ ma = mb ∧ da ≤ db) ∨ ya * 12 + (ma - 1) < yb * 12 + (mb - 1) := by
  omega

private theorem ymd_key_le_of_ym_lt
    (ya ma da yb mb db : Nat)
    (hma1 : 1 ≤ ma) (hma2 : ma ≤ 12) (hda1 : 1 ≤ da) (hda2 : da ≤ 31)
    (hmb1 : 1 ≤ mb) (hmb2 : mb ≤ 12) (hdb1 : 1 ≤ db) (hdb2 : db ≤ 31)
    (hLt : ya * 12 + (ma - 1) < yb * 12 + (mb - 1)) :
    ya * 10000 + ma * 100 + da ≤ yb * 10000 + mb * 100 + db := by
  omega

private theorem nat_min_mono_left {a b c : Nat} (h : a ≤ b) :
    Nat.min a c ≤ Nat.min b c := by
  simp only [Nat.min_def]
  split
  · next hac =>
    split
    · exact h
    · exact hac
  · next hac =>
    split
    · next hbc => exact False.elim (hac (Nat.le_trans h hbc))
    · exact Nat.le_refl c

private theorem add6CalendarMonths_monotone (a b : YMD)
    (ha : isValidYmd a = true) (hb : isValidYmd b = true)
    (hLe : a.toKey ≤ b.toKey) :
    (add6CalendarMonths a).toKey ≤ (add6CalendarMonths b).toKey := by
  have ha' := add6CalendarMonths_preserves_valid a ha
  have hb' := add6CalendarMonths_preserves_valid b hb
  unfold isValidYmd at ha hb ha' hb'
  simp only [decide_eq_true_eq] at ha hb ha' hb'
  rcases ha with ⟨ham1, ham2, had1, had2⟩
  rcases hb with ⟨hbm1, hbm2, hbd1, hbd2⟩
  rcases ha' with ⟨ham1', ham2', had1', had2'⟩
  rcases hb' with ⟨hbm1', hbm2', hbd1', hbd2'⟩
  have had31 : a.day ≤ 31 := Nat.le_trans had2 (daysInMonth_le_31 _ _)
  have hbd31 : b.day ≤ 31 := Nat.le_trans hbd2 (daysInMonth_le_31 _ _)
  have had31' : (add6CalendarMonths a).day ≤ 31 := Nat.le_trans had2' (daysInMonth_le_31 _ _)
  have hbd31' : (add6CalendarMonths b).day ≤ 31 := Nat.le_trans hbd2' (daysInMonth_le_31 _ _)
  have hSplit :=
    ymd_key_split a.year a.month a.day b.year b.month b.day
      ham1 ham2 had1 had31 hbm1 hbm2 hbd1 hbd31 hLe
  rcases hSplit with ⟨hYr, hMo, hDay⟩ | hYmLt
  · unfold YMD.toKey add6CalendarMonths
    dsimp
    rw [hYr, hMo]
    exact Nat.add_le_add_left (nat_min_mono_left hDay) _
  · have hIdxA := add6CalendarMonths_year_month_index a
    have hIdxB := add6CalendarMonths_year_month_index b
    have hYmLt' :
        (add6CalendarMonths a).year * 12 + ((add6CalendarMonths a).month - 1) <
          (add6CalendarMonths b).year * 12 + ((add6CalendarMonths b).month - 1) := by
      rw [hIdxA, hIdxB]
      exact Nat.add_lt_add_right hYmLt 6
    exact ymd_key_le_of_ym_lt
      (add6CalendarMonths a).year (add6CalendarMonths a).month (add6CalendarMonths a).day
      (add6CalendarMonths b).year (add6CalendarMonths b).month (add6CalendarMonths b).day
      ham1' ham2' had1' had31' hbm1' hbm2' hbd1' hbd31' hYmLt'

private theorem half_excess_le_bounded (base x : Nat) :
    (if x ≤ base then x else base + ((x - base) * 1) / 2) ≤ x := by
  split
  · exact Nat.le_refl x
  · next hNotLe =>
    have hDiv : ((x - base) * 1) / 2 ≤ x - base := by
      rw [Nat.mul_one]
      exact Nat.div_le_self (x - base) 2
    have hAdd : base + ((x - base) * 1) / 2 ≤ base + (x - base) := Nat.add_le_add_left hDiv base
    have hCancel : base + (x - base) = x := Nat.add_sub_of_le (Nat.le_of_not_le hNotLe)
    rw [hCancel] at hAdd
    exact hAdd

private theorem evalPwifSeveranceForRegime_le_owed (regime : ScheduleRegime) (sp : Nat) :
    evalPwifSeveranceForRegime regime sp ≤ sp := by
  unfold evalPwifSeveranceForRegime severanceExcessRateNumerator severanceExcessRateDenominator
  dsimp
  exact Nat.le_trans
    (half_excess_le_bounded (scheduleCaps regime).severanceBaseCapCents
      (Nat.min sp cap57SeveranceStatutoryCeilingCents))
    (Nat.min_le_left sp cap57SeveranceStatutoryCeilingCents)

private theorem half_excess_mono_x (base : Nat) {x1 x2 : Nat} (h : x1 ≤ x2) :
    (if x1 ≤ base then x1 else base + ((x1 - base) * 1) / 2) ≤
      (if x2 ≤ base then x2 else base + ((x2 - base) * 1) / 2) := by
  rw [Nat.mul_one, Nat.mul_one]
  split
  · next hx1 =>
    split
    · exact h
    · exact Nat.le_trans hx1 (Nat.le_add_right base ((x2 - base) / 2))
  · next hx1 =>
    split
    · next hx2 => exact False.elim (hx1 (Nat.le_trans h hx2))
    · exact Nat.add_le_add_left (Nat.div_le_div_right (Nat.sub_le_sub_right h base)) base

private theorem half_excess_mono_even_base {b1 b2 : Nat} (x : Nat)
    (hb : b1 ≤ b2) (he1 : b1 % 2 = 0) (he2 : b2 % 2 = 0) :
    (if x ≤ b1 then x else b1 + ((x - b1) * 1) / 2) ≤
      (if x ≤ b2 then x else b2 + ((x - b2) * 1) / 2) := by
  split <;> split <;> omega

private theorem add_sub_cancel_of_le (a b : Nat) (h : a ≤ b) :
    a + (b - a) = b :=
  Nat.add_sub_of_le h

/-! ## Public Exported Statutory Theorems (Exact 5) -/

/--
  Theorem 1: Gross owed conservation, bounded PWIF ex-gratia payout, residual liquidation claim
  partition (`totalPwifExgratiaCents + residualLiquidationClaimCents = totalGrossOwedCents`), and
  complete invariance of `totalPwifExgratiaCents` with respect to wage arrears older than 4 months
  prior to `lastDayOfService` (`arrearsOlderThan4mCents`).
-/
theorem pwif_gross_owed_and_residual_liquidation_conservation
    (inp : PwifInput) :
    let r := evalPwifInsolvency inp
    r.totalPwifExgratiaCents ≤ r.totalGrossOwedCents ∧
      r.totalPwifExgratiaCents + r.residualLiquidationClaimCents = r.totalGrossOwedCents ∧
      (∀ old2 : Nat,
        (evalPwifInsolvency { inp with arrearsOlderThan4mCents := old2 }).totalPwifExgratiaCents =
          r.totalPwifExgratiaCents) := by
  dsimp
  have hSpLe :
      evalPwifSeveranceForRegime (scheduleRegimeFor inp.terminationDate)
        inp.terminationEntitlementOwedCents ≤ inp.terminationEntitlementOwedCents :=
    evalPwifSeveranceForRegime_le_owed _ inp.terminationEntitlementOwedCents
  have hArrearsLe :
      (evalPwifInsolvency inp).pwifArrearsOfWagesCents ≤ inp.arrearsWithin4mPriorLastDayCents := by
    unfold evalPwifInsolvency
    dsimp
    split
    · exact Nat.zero_le _
    · exact Nat.min_le_left _ _
  have hWilonLe :
      (evalPwifInsolvency inp).pwifWilonCents ≤ inp.wilonOwedCents := by
    unfold evalPwifInsolvency
    dsimp
    split
    · exact Nat.zero_le _
    · exact Nat.min_le_left _ _
  have hSeveranceLe :
      (evalPwifInsolvency inp).pwifSeverancePaymentCents ≤ inp.terminationEntitlementOwedCents := by
    unfold evalPwifInsolvency
    dsimp
    split
    · exact Nat.zero_le _
    · split
      · exact hSpLe
      · exact Nat.zero_le _
  have hLeaveLe :
      (evalPwifInsolvency inp).pwifLeaveAndHolidayCents ≤
        inp.eligibleUntakenAnnualLeaveCents + inp.untakenStatutoryHolidaysWithin4mCents := by
    unfold evalPwifInsolvency
    dsimp
    have hAl :
        (if decide ((add6CalendarMonths inp.terminationDate).toKey < inp.applicationDate.toKey) = true then
          0
        else
          inp.eligibleUntakenAnnualLeaveCents) ≤ inp.eligibleUntakenAnnualLeaveCents := by
      split
      · exact Nat.zero_le _
      · exact Nat.le_refl _
    have hSh :
        (if decide ((add6CalendarMonths inp.lastDayOfService).toKey < inp.applicationDate.toKey) = true then
          0
        else
          inp.untakenStatutoryHolidaysWithin4mCents) ≤ inp.untakenStatutoryHolidaysWithin4mCents := by
      split
      · exact Nat.zero_le _
      · exact Nat.le_refl _
    exact Nat.le_trans (Nat.min_le_left _ _) (Nat.add_le_add hAl hSh)
  have hSum4 :
      (evalPwifInsolvency inp).totalPwifExgratiaCents ≤
        inp.arrearsWithin4mPriorLastDayCents +
          inp.wilonOwedCents +
          inp.terminationEntitlementOwedCents +
          (inp.eligibleUntakenAnnualLeaveCents + inp.untakenStatutoryHolidaysWithin4mCents) :=
    Nat.add_le_add (Nat.add_le_add (Nat.add_le_add hArrearsLe hWilonLe) hSeveranceLe) hLeaveLe
  have hGrossGe :
      inp.arrearsWithin4mPriorLastDayCents +
          inp.wilonOwedCents +
          inp.terminationEntitlementOwedCents +
          (inp.eligibleUntakenAnnualLeaveCents + inp.untakenStatutoryHolidaysWithin4mCents) ≤
        (evalPwifInsolvency inp).totalGrossOwedCents := by
    change
      inp.arrearsWithin4mPriorLastDayCents +
          inp.wilonOwedCents +
          inp.terminationEntitlementOwedCents +
          (inp.eligibleUntakenAnnualLeaveCents + inp.untakenStatutoryHolidaysWithin4mCents) ≤
        inp.arrearsWithin4mPriorLastDayCents +
          inp.arrearsOlderThan4mCents +
          inp.wilonOwedCents +
          inp.terminationEntitlementOwedCents +
          inp.eligibleUntakenAnnualLeaveCents +
          inp.untakenStatutoryHolidaysWithin4mCents
    unfold Cents
    generalize (inp.arrearsWithin4mPriorLastDayCents : Nat) = a1
    generalize (inp.arrearsOlderThan4mCents : Nat) = a2
    generalize (inp.wilonOwedCents : Nat) = w
    generalize (inp.terminationEntitlementOwedCents : Nat) = t
    generalize (inp.eligibleUntakenAnnualLeaveCents : Nat) = al
    generalize (inp.untakenStatutoryHolidaysWithin4mCents : Nat) = sh
    omega
  have hBound : (evalPwifInsolvency inp).totalPwifExgratiaCents ≤ (evalPwifInsolvency inp).totalGrossOwedCents :=
    Nat.le_trans hSum4 hGrossGe
  refine ⟨hBound, ?_, ?_⟩
  · exact add_sub_cancel_of_le _ _ hBound
  · intro _old2
    rfl

/--
  Theorem 2: Under the 21 March 2025 PWIF Severance Payment cap (`HK$200,000 + 50%` excess over
  `HK$200,000` on the Cap. 57 `HK$390,000` statutory SP ceiling), `evalPwifSeveranceForRegime .current2025`
  is monotone in `sp`, dominates both prior statutory regimes (`.pre2022 <= .mid2022To2025 <= .current2025`),
  and is bounded above by `HK$295,000` (`29,500,000` cents).
-/
theorem pwif_2025_03_21_severance_200k_plus_50pct_bounded_at_295k
    (sp sp1 sp2 : Nat) (hLe : sp1 ≤ sp2) :
    evalPwifSeveranceForRegime .current2025 sp1 ≤ evalPwifSeveranceForRegime .current2025 sp2 ∧
      evalPwifSeveranceForRegime .pre2022 sp ≤ evalPwifSeveranceForRegime .mid2022To2025 sp ∧
      evalPwifSeveranceForRegime .mid2022To2025 sp ≤ evalPwifSeveranceForRegime .current2025 sp ∧
      evalPwifSeveranceForRegime .current2025 sp ≤ 29500000 := by
  unfold evalPwifSeveranceForRegime scheduleCaps severanceExcessRateNumerator severanceExcessRateDenominator
  dsimp
  refine ⟨?_, ?_, ?_, ?_⟩
  · exact half_excess_mono_x 20000000 (nat_min_mono_left hLe)
  · exact half_excess_mono_even_base (Nat.min sp cap57SeveranceStatutoryCeilingCents)
      (by decide) (by decide) (by decide)
  · exact half_excess_mono_even_base (Nat.min sp cap57SeveranceStatutoryCeilingCents)
      (by decide) (by decide) (by decide)
  · have hLe390 :
        (let x := Nat.min sp cap57SeveranceStatutoryCeilingCents
          if x ≤ 20000000 then x else 20000000 + ((x - 20000000) * 1) / 2) ≤
        (if cap57SeveranceStatutoryCeilingCents ≤ 20000000 then
          cap57SeveranceStatutoryCeilingCents
        else
          20000000 + ((cap57SeveranceStatutoryCeilingCents - 20000000) * 1) / 2) :=
      half_excess_mono_x 20000000 (Nat.min_le_right sp cap57SeveranceStatutoryCeilingCents)
    have hAt390 :
        (if cap57SeveranceStatutoryCeilingCents ≤ 20000000 then
          cap57SeveranceStatutoryCeilingCents
        else
          20000000 + ((cap57SeveranceStatutoryCeilingCents - 20000000) * 1) / 2) = 29500000 := by
      decide
    rw [hAt390] at hLe390
    exact hLe390

/--
  Theorem 3: Under Cap. 380 s.16, Long Service Payment (`terminationEntitlementType = .longServicePayment`)
  is strictly excluded from PWIF ex-gratia coverage (`lspExcludedFromPwif = true` and
  `pwifSeverancePaymentCents = 0`).
-/
theorem lsp_strictly_excluded_from_pwif_exgratia
    (inp : PwifInput)
    (hLsp : inp.terminationEntitlementType = .longServicePayment) :
    (evalPwifInsolvency inp).lspExcludedFromPwif = true ∧
      (evalPwifInsolvency inp).pwifSeverancePaymentCents = 0 := by
  unfold evalPwifInsolvency
  rw [hLsp]
  dsimp
  refine ⟨rfl, ?_⟩
  split <;> rfl

/--
  Theorem 4: Under Cap. 380 s.16, PWIF wages in lieu of notice (`pwifWilonCents`) never exceeds
  any of the three statutory ceilings: `wilonOwedCents`, `oneMonthWagesCents`, and the active
  schedule's `wilonCapCents`.
-/
theorem wilon_triple_min_one_month_wage_and_schedule_cap
    (inp : PwifInput) :
    let r := evalPwifInsolvency inp
    r.pwifWilonCents ≤ inp.wilonOwedCents ∧
      r.pwifWilonCents ≤ inp.oneMonthWagesCents ∧
      r.pwifWilonCents ≤ (scheduleCaps (scheduleRegimeFor inp.terminationDate)).wilonCapCents := by
  dsimp
  unfold evalPwifInsolvency
  dsimp
  split
  · exact ⟨Nat.zero_le _, Nat.zero_le _, Nat.zero_le _⟩
  · refine ⟨Nat.min_le_left _ _, ?_, ?_⟩
    · exact Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_left _ _)
    · exact Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_right _ _)

/--
  Theorem 5: Under Cap. 380 s.16(2)(f), `add6CalendarMonths` preserves Gregorian calendar validity
  across leap and month-end clamping; filing after `terminationDate + 6m` bars all 4 PWIF heads
  (`s16_2_fTimeBarred = true` and `totalPwifExgratiaCents = 0`); and filing in the split window
  `(lastDayOfService + 6m, terminationDate + 6m]` bars wage arrears and statutory holidays while
  keeping termination heads active (`arrearsAndStatHolidaysTimeBarred = true`,
  `terminationHeadsTimeBarred = false`, and `pwifArrearsOfWagesCents = 0`).
-/
theorem s16_2_f_six_month_clamped_time_bar_split_heads
    (d : YMD)
    (hd : isValidYmd d = true)
    (inp : PwifInput)
    (hValidLast : isValidYmd inp.lastDayOfService = true)
    (hValidTerm : isValidYmd inp.terminationDate = true)
    (hOrder : inp.lastDayOfService.toKey ≤ inp.terminationDate.toKey) :
    isValidYmd (add6CalendarMonths d) = true ∧
      (inp.applicationDate.toKey > (add6CalendarMonths inp.terminationDate).toKey →
        (evalPwifInsolvency inp).s16_2_fTimeBarred = true ∧
          (evalPwifInsolvency inp).totalPwifExgratiaCents = 0) ∧
      ((add6CalendarMonths inp.lastDayOfService).toKey < inp.applicationDate.toKey ∧
          inp.applicationDate.toKey ≤ (add6CalendarMonths inp.terminationDate).toKey →
        (evalPwifInsolvency inp).arrearsAndStatHolidaysTimeBarred = true ∧
          (evalPwifInsolvency inp).terminationHeadsTimeBarred = false ∧
          (evalPwifInsolvency inp).pwifArrearsOfWagesCents = 0) := by
  have hDeadlineMono :
      (add6CalendarMonths inp.lastDayOfService).toKey ≤
        (add6CalendarMonths inp.terminationDate).toKey :=
    add6CalendarMonths_monotone inp.lastDayOfService inp.terminationDate hValidLast hValidTerm hOrder
  refine ⟨add6CalendarMonths_preserves_valid d hd, ?_, ?_⟩
  · intro hAppGtTerm
    have hAppGtLast : (add6CalendarMonths inp.lastDayOfService).toKey < inp.applicationDate.toKey :=
      Nat.lt_of_le_of_lt hDeadlineMono hAppGtTerm
    have hArrDec : decide ((add6CalendarMonths inp.lastDayOfService).toKey < inp.applicationDate.toKey) = true :=
      decide_eq_true hAppGtLast
    have hTermDec : decide ((add6CalendarMonths inp.terminationDate).toKey < inp.applicationDate.toKey) = true :=
      decide_eq_true hAppGtTerm
    unfold evalPwifInsolvency
    dsimp
    rw [hArrDec, hTermDec]
    simp
  · rintro ⟨hAppGtLast, hAppLeTerm⟩
    have hNotGtTerm : ¬ ((add6CalendarMonths inp.terminationDate).toKey < inp.applicationDate.toKey) :=
      Nat.not_lt.mpr hAppLeTerm
    have hArrDec : decide ((add6CalendarMonths inp.lastDayOfService).toKey < inp.applicationDate.toKey) = true :=
      decide_eq_true hAppGtLast
    have hTermDec : decide ((add6CalendarMonths inp.terminationDate).toKey < inp.applicationDate.toKey) = false :=
      decide_eq_false hNotGtTerm
    unfold evalPwifInsolvency
    dsimp
    rw [hArrDec, hTermDec]
    simp

/-! ## CLI JSON Evaluator (`hk-rules pwif ...`) -/

/-- Canonical list of the 5 exported Tier 3 Lean theorem names for `hk_pwif_insolvency_eval`. -/
def pwifLeanTheorems : List String := [
  "HKRules.Rules.Cap380.PwifExGratia.pwif_gross_owed_and_residual_liquidation_conservation",
  "HKRules.Rules.Cap380.PwifExGratia.pwif_2025_03_21_severance_200k_plus_50pct_bounded_at_295k",
  "HKRules.Rules.Cap380.PwifExGratia.lsp_strictly_excluded_from_pwif_exgratia",
  "HKRules.Rules.Cap380.PwifExGratia.wilon_triple_min_one_month_wage_and_schedule_cap",
  "HKRules.Rules.Cap380.PwifExGratia.s16_2_f_six_month_clamped_time_bar_split_heads"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | Option.none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | Option.none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

/--
  CLI entrypoint matching:
  `hk-rules pwif <last_day_iso> <term_iso_or_none> <app_iso> <one_month_wages_cents> <arrears_4m_cents> <arrears_old_cents> <wilon_owed_cents> <ent_type> <ent_owed_cents> <annual_leave_cents> <stat_hols_cents>`
  where `termIsoOrNone` defaults to `lastDayIso` when `"none"` or `"-"`.
-/
def evalPwifCli
    (lastDayIso termIsoOrNone appIso oneMonthWagesStr arrears4mStr arrearsOldStr
      wilonOwedStr entTypeStr entOwedStr annualLeaveStr statHolsStr : String) :
    Except String String := do
  let lastDayDate ← parseIsoStrict "last_day_of_service" lastDayIso
  let termTrim := termIsoOrNone.trimAscii.toString
  let termDate ←
    if termTrim.isEmpty || termTrim == "none" || termTrim == "None" || termTrim == "null" || termTrim == "-" then
      .ok lastDayDate
    else
      parseIsoStrict "termination_date" termTrim
  let appDate ← parseIsoStrict "application_date" appIso
  let oneMonthWages ← parseNatStrict "one_month_wages_cents" oneMonthWagesStr
  let arrears4m ← parseNatStrict "arrears_within_4m_prior_last_day_cents" arrears4mStr
  let arrearsOld ← parseNatStrict "arrears_older_than_4m_cents" arrearsOldStr
  let wilonOwed ← parseNatStrict "wilon_owed_cents" wilonOwedStr
  let entType ←
    match parseTerminationEntitlementType entTypeStr with
    | some et => .ok et
    | Option.none => .error s!"Unsupported termination_entitlement_type: {entTypeStr}"
  let entOwed ← parseNatStrict "termination_entitlement_owed_cents" entOwedStr
  let annualLeave ← parseNatStrict "eligible_untaken_annual_leave_cents" annualLeaveStr
  let statHols ← parseNatStrict "untaken_statutory_holidays_within_4m_cents" statHolsStr
  let inp : PwifInput := {
    lastDayOfService := lastDayDate
    terminationDate := termDate
    applicationDate := appDate
    oneMonthWagesCents := oneMonthWages
    arrearsWithin4mPriorLastDayCents := arrears4m
    arrearsOlderThan4mCents := arrearsOld
    wilonOwedCents := wilonOwed
    terminationEntitlementType := entType
    terminationEntitlementOwedCents := entOwed
    eligibleUntakenAnnualLeaveCents := annualLeave
    untakenStatutoryHolidaysWithin4mCents := statHols
  }
  validatePwifInput inp
  let r := evalPwifInsolvency inp
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "labour.cap380.pwif_exgratia_caps"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("schedule_regime", jStr r.scheduleRegime.toSlug),
    ("last_day_deadline_6m_date", jStr r.lastDayDeadline6mDate.toISO),
    ("termination_deadline_6m_date", jStr r.terminationDeadline6mDate.toISO),
    ("application_deadline_6m_date", jStr r.applicationDeadline6mDate.toISO),
    ("arrears_and_stat_holidays_time_barred", jBool r.arrearsAndStatHolidaysTimeBarred),
    ("termination_heads_time_barred", jBool r.terminationHeadsTimeBarred),
    ("s16_2_f_time_barred", jBool r.s16_2_fTimeBarred),
    ("lsp_excluded_from_pwif", jBool r.lspExcludedFromPwif),
    ("severance_base_cap_cents", jNat r.severanceBaseCapCents),
    ("pwif_arrears_of_wages_cents", jNat r.pwifArrearsOfWagesCents),
    ("pwif_wilon_cents", jNat r.pwifWilonCents),
    ("pwif_severance_payment_cents", jNat r.pwifSeverancePaymentCents),
    ("pwif_leave_and_holiday_cents", jNat r.pwifLeaveAndHolidayCents),
    ("total_pwif_exgratia_cents", jNat r.totalPwifExgratiaCents),
    ("total_gross_owed_cents", jNat r.totalGrossOwedCents),
    ("residual_liquidation_claim_cents", jNat r.residualLiquidationClaimCents),
    ("lean_theorems", jArr (pwifLeanTheorems.map jStr))
  ])

end HKRules.Rules.Cap380.PwifExGratia
