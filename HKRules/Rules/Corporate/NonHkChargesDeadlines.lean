/-
  HKRules.Rules.Corporate.NonHkChargesDeadlines
  Clean-room formalization of Hong Kong Companies Ordinance (Cap. 622) & Cap. 1 s. 71(1)(b):
  - Part 8 charge registration (ss. 335, 337, 346; Form NM1; Cap. 622K HK$340):
    exact 1-calendar-month deadline with month-end clamping (not +30 days) and
    Cap. 1 s. 71(1)(b) rollover across Sundays, gazetted public holidays, and
    severe-weather days (non-holiday Saturday does NOT extend). Late registration
    renders the security void against liquidator and creditors, makes secured debt
    immediately payable at lender's option (s. 337(6)), and requires a Court order (s. 346).
  - Part 16 non-Hong Kong company initial registration (s. 776; Form NN1):
    exact 1-calendar-month deadline + Cap. 1 s. 71(1)(b) rollover;
    HK$1,545 electronic / HK$1,720 hard-copy Cap. 622K fee;
    Level 5 HK$50,000 max fine + HK$1,000/day default fine.
  - Part 16 non-Hong Kong company annual return (s. 788; Form NN3; Cap. 622K):
    42-day deadline + Cap. 1 s. 71(1)(b) rollover (non-holiday Saturday does NOT extend);
    unrolled 3/6/9-month late-fee cutoffs (HK$180 <=42d, HK$1,200 >42d..<=3m,
    HK$2,400 >3m..<=6m, HK$3,600 >6m..<=9m, HK$4,800 >9m); no Registrar waiver;
    Level 5 HK$50,000 max fine + HK$1,000/day default fine.
  - Part 16 non-Hong Kong company change notices (s. 791; Forms NN6/NN7/NN8/NN9):
    exact 1-calendar-month deadline + Cap. 1 s. 71(1)(b) rollover;
    NN6/NN7/NN8 (s. 791(6)): Level 4 HK$25,000 max fine + HK$700/day default fine;
    NN9 (s. 791(7)): Level 5 HK$50,000 max fine + HK$1,000/day default fine.

  Exact integer arithmetic; pure Lean 4.36.0 kernel formalization with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap622.AgmDeadline

namespace HKRules.Rules.Corporate.NonHkChargesDeadlines

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum addDays dayOfWeek isSundayDay isSaturdayDay isBlockedDay
  rolloverDayNum rollover_some_iff_next_eligible_within_fuel rollover_monotone_in_raw)
open HKRules.Rules.Cap622.AgmDeadline (addCalendarMonthsClamped ValidYMD)

/-! ## Statutory Constants -/

def ruleId : String :=
  "companies.cap622.nonhk_charges_deadlines"

def verificationTier : String :=
  "tier3_lean4_proved"

def cap622Commencement : YMD :=
  { year := 2014, month := 3, day := 3 }

def maxRolloverDays : Nat := 90

def nm1FeeCents : Nat := 34000
def nn1ElectronicFeeCents : Nat := 154500
def nn1HardCopyFeeCents : Nat := 172000
def nn3OnTimeDays : Nat := 42
def nn3FeeBand0Cents : Nat := 18000
def nn3FeeBand1Cents : Nat := 120000
def nn3FeeBand2Cents : Nat := 240000
def nn3FeeBand3Cents : Nat := 360000
def nn3FeeBand4Cents : Nat := 480000

/-- Level 5 (ss. 776, 788, 791(7)): HK$50,000 max fine, HK$1,000/day default fine. -/
def level5MaxFineCents : Nat := 5000000
def level5DailyDefaultFineCents : Nat := 100000

/-- Level 4 (s. 791(6) — Forms NN6, NN7, NN8): HK$25,000 max fine, HK$700/day default fine. -/
def level4MaxFineCents : Nat := 2500000
def level4DailyDefaultFineCents : Nat := 70000

def leanTheorems : List String := [
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.nm1_on_time_iff_le_effective_deadline",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.nm1_late_triggers_void_and_s346",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.nm1_fee_constant_34000",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.one_month_deadline_eq_add_months_clamped",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.deadline_rollover_unblocked_and_monotone",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.saturday_deadline_does_not_extend",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.sunday_or_holiday_deadline_rolls_forward",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_band_index_monotone",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_fee_monotone",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_fee_bounds",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_on_time_iff_fee_18000",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_registrar_waiver_never_permitted",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.part16_default_fines_exact",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.days_late_zero_iff_on_time",
  "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn1_electronic_cheaper_than_hard_copy"
]

/-! ## Domain Types -/

inductive EvalMode where
  | chargeRegistrationNm1
  | nonhkInitialRegistrationNn1
  | nonhkAnnualReturnNn3
  | nonhkChangeNotice
  deriving Repr, DecidableEq

def EvalMode.toSlug : EvalMode → String
  | .chargeRegistrationNm1 => "charge_registration_nm1"
  | .nonhkInitialRegistrationNn1 => "nonhk_initial_registration_nn1"
  | .nonhkAnnualReturnNn3 => "nonhk_annual_return_nn3"
  | .nonhkChangeNotice => "nonhk_change_notice"

inductive DeliveryChannel where
  | electronic
  | hardCopy
  deriving Repr, DecidableEq

def nn1FeeCents : DeliveryChannel → Nat
  | .electronic => nn1ElectronicFeeCents
  | .hardCopy => nn1HardCopyFeeCents

def nn1FeeBand : DeliveryChannel → String
  | .electronic => "nn1_electronic"
  | .hardCopy => "nn1_hard_copy"

inductive ChangeForm where
  | nn6
  | nn7
  | nn8
  | nn9
  deriving Repr, DecidableEq

def ChangeForm.toSlug : ChangeForm → String
  | .nn6 => "NN6"
  | .nn7 => "NN7"
  | .nn8 => "NN8"
  | .nn9 => "NN9"

def ChangeForm.statutorySection : ChangeForm → String
  | .nn6 => "Cap. 622 s. 791 (s. 791(6) [s. 791(2)(b)])"
  | .nn7 => "Cap. 622 s. 791 (s. 791(6) [s. 791(2)(c)])"
  | .nn8 => "Cap. 622 s. 791 (s. 791(6) [s. 791(2)(b)/(c)])"
  | .nn9 => "Cap. 622 s. 791 (s. 791(7) [s. 791(2)(d)])"

def ChangeForm.subsectionLabel : ChangeForm → String
  | .nn6 => "s. 791(6) [s. 791(2)(b)]"
  | .nn7 => "s. 791(6) [s. 791(2)(c)]"
  | .nn8 => "s. 791(6) [s. 791(2)(b)/(c)]"
  | .nn9 => "s. 791(7) [s. 791(2)(d)]"

def ChangeForm.fineLevel : ChangeForm → Nat
  | .nn9 => 5
  | _ => 4

def ChangeForm.maxFineCents : ChangeForm → Nat
  | .nn9 => level5MaxFineCents
  | _ => level4MaxFineCents

def ChangeForm.dailyDefaultFineCents : ChangeForm → Nat
  | .nn9 => level5DailyDefaultFineCents
  | _ => level4DailyDefaultFineCents

private def fmtThousands : Nat → String
  | 50000 => "50,000"
  | 25000 => "25,000"
  | 1000 => "1,000"
  | 700 => "700"
  | n => toString n

structure EvalInput where
  mode : EvalMode
  anchorDate : YMD
  filingDate : YMD
  deliveryChannel : DeliveryChannel := .hardCopy
  changeForm : ChangeForm := .nn6
  holidays : List YMD := []
  severeWeather : List YMD := []
  deriving Repr, DecidableEq

structure EvalResult where
  mode : EvalMode
  form : String
  statutorySection : String
  anchorDate : YMD
  filingDate : YMD
  rawDeadlineDate : YMD
  deadlineDate : YMD
  rolloverDays : Nat
  rawDueIsNonHolidaySaturday : Bool
  month3CutoffDate : Option YMD
  month6CutoffDate : Option YMD
  month9CutoffDate : Option YMD
  daysFromAnchor : Nat
  daysLate : Nat
  isOnTime : Bool
  delayBandIndex : Option Nat
  feeBand : String
  feeCents : Nat
  voidAgainstLiquidatorAndCreditors : Bool
  debtImmediatelyPayableLenderOption : Bool
  courtExtensionRequiredS346 : Bool
  registrarWaiverPermitted : Bool
  maxFineCents : Option Nat
  dailyDefaultFineCents : Option Nat
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-! ## Pure Statutory Helpers -/

def deadlineForOneMonth (anchor : YMD) : YMD :=
  addCalendarMonthsClamped anchor 1

def rawDeadlineForMode (mode : EvalMode) (anchor : YMD) : YMD :=
  match mode with
  | .nonhkAnnualReturnNn3 => addDays anchor nn3OnTimeDays
  | _ => deadlineForOneMonth anchor

def nn3BandIndex (filingDay d42Day m3Day m6Day m9Day : Nat) : Nat :=
  if filingDay ≤ d42Day then 0
  else if filingDay ≤ m3Day then 1
  else if filingDay ≤ m6Day then 2
  else if filingDay ≤ m9Day then 3
  else 4

def nn3FeeCents : Nat → Nat
  | 0 => nn3FeeBand0Cents
  | 1 => nn3FeeBand1Cents
  | 2 => nn3FeeBand2Cents
  | 3 => nn3FeeBand3Cents
  | _ => nn3FeeBand4Cents

def nn3FeeBand : Nat → String
  | 0 => "within_42_days"
  | 1 => "over_42_days_to_3_months"
  | 2 => "over_3_months_to_6_months"
  | 3 => "over_6_months_to_9_months"
  | _ => "over_9_months"

/-! ## Main Evaluator (Option-returning for `rolloverDayNum` fuel bound) -/

def evalChargesNonHkOf (inp : EvalInput) (holDays weathDays : List Nat) (effDay steps : Nat) : EvalResult :=
  let anchorDay := toDayNum inp.anchorDate
  let filingDay := toDayNum inp.filingDate
  let daysFromAnchor := filingDay - anchorDay
  let rawDeadline := rawDeadlineForMode inp.mode inp.anchorDate
  let rawDay := toDayNum rawDeadline
  let effDeadline := fromDayNum effDay
  let rawIsNonHolSat :=
    isSaturdayDay rawDay && !holDays.contains rawDay && !weathDays.contains rawDay
  let daysLate := filingDay - effDay
  match inp.mode with
  | .chargeRegistrationNm1 =>
    let onTime := decide (filingDay ≤ effDay)
    let warn :=
      if onTime then none
      else some "Late Form NM1 under Cap. 622 ss. 335/337: security is void against liquidator and creditors, debt becomes immediately payable at lender's option (s. 337(6)), and a Court order under s. 346 is required."
    {
      mode := .chargeRegistrationNm1
      form := "NM1"
      statutorySection := "Cap. 622 ss. 335, 337, 346; Cap. 622K"
      anchorDate := inp.anchorDate
      filingDate := inp.filingDate
      rawDeadlineDate := rawDeadline
      deadlineDate := effDeadline
      rolloverDays := steps
      rawDueIsNonHolidaySaturday := rawIsNonHolSat
      month3CutoffDate := none
      month6CutoffDate := none
      month9CutoffDate := none
      daysFromAnchor := daysFromAnchor
      daysLate := daysLate
      isOnTime := onTime
      delayBandIndex := none
      feeBand := "nm1_standard"
      feeCents := nm1FeeCents
      voidAgainstLiquidatorAndCreditors := !onTime
      debtImmediatelyPayableLenderOption := !onTime
      courtExtensionRequiredS346 := !onTime
      registrarWaiverPermitted := false
      maxFineCents := none
      dailyDefaultFineCents := none
      staleWeightWarning := warn
    }
  | .nonhkInitialRegistrationNn1 =>
    let onTime := decide (filingDay ≤ effDay)
    let warn :=
      if onTime then none
      else some "Late Form NN1 under Cap. 622 s. 776: 1-calendar-month deadline from place of business establishment has passed; Level 5 maximum fine HK$50,000 plus HK$1,000/day default fine applies."
    {
      mode := .nonhkInitialRegistrationNn1
      form := "NN1"
      statutorySection := "Cap. 622 s. 776; Cap. 622K"
      anchorDate := inp.anchorDate
      filingDate := inp.filingDate
      rawDeadlineDate := rawDeadline
      deadlineDate := effDeadline
      rolloverDays := steps
      rawDueIsNonHolidaySaturday := rawIsNonHolSat
      month3CutoffDate := none
      month6CutoffDate := none
      month9CutoffDate := none
      daysFromAnchor := daysFromAnchor
      daysLate := daysLate
      isOnTime := onTime
      delayBandIndex := none
      feeBand := nn1FeeBand inp.deliveryChannel
      feeCents := nn1FeeCents inp.deliveryChannel
      voidAgainstLiquidatorAndCreditors := false
      debtImmediatelyPayableLenderOption := false
      courtExtensionRequiredS346 := false
      registrarWaiverPermitted := false
      maxFineCents := some level5MaxFineCents
      dailyDefaultFineCents := some level5DailyDefaultFineCents
      staleWeightWarning := warn
    }
  | .nonhkAnnualReturnNn3 =>
    let m3 := addCalendarMonthsClamped inp.anchorDate 3
    let m6 := addCalendarMonthsClamped inp.anchorDate 6
    let m9 := addCalendarMonthsClamped inp.anchorDate 9
    let idx := nn3BandIndex filingDay effDay (toDayNum m3) (toDayNum m6) (toDayNum m9)
    let onTime := idx == 0
    let warn :=
      if onTime then none
      else some "Late Form NN3 under Cap. 622 s. 788 & Cap. 622K: escalated registration fee applies, Registrar waiver is not permitted, and Level 5 fine HK$50,000 plus HK$1,000/day default fine applies."
    {
      mode := .nonhkAnnualReturnNn3
      form := "NN3"
      statutorySection := "Cap. 622 s. 788; Cap. 622K"
      anchorDate := inp.anchorDate
      filingDate := inp.filingDate
      rawDeadlineDate := rawDeadline
      deadlineDate := effDeadline
      rolloverDays := steps
      rawDueIsNonHolidaySaturday := rawIsNonHolSat
      month3CutoffDate := some m3
      month6CutoffDate := some m6
      month9CutoffDate := some m9
      daysFromAnchor := daysFromAnchor
      daysLate := daysLate
      isOnTime := onTime
      delayBandIndex := some idx
      feeBand := nn3FeeBand idx
      feeCents := nn3FeeCents idx
      voidAgainstLiquidatorAndCreditors := false
      debtImmediatelyPayableLenderOption := false
      courtExtensionRequiredS346 := false
      registrarWaiverPermitted := false
      maxFineCents := some level5MaxFineCents
      dailyDefaultFineCents := some level5DailyDefaultFineCents
      staleWeightWarning := warn
    }
  | .nonhkChangeNotice =>
    let onTime := decide (filingDay ≤ effDay)
    let maxF := inp.changeForm.maxFineCents
    let dailyF := inp.changeForm.dailyDefaultFineCents
    let lvl := inp.changeForm.fineLevel
    let warn :=
      if onTime then none
      else some s!"Late {inp.changeForm.toSlug} change notice under Cap. 622 {inp.changeForm.subsectionLabel}: 1-calendar-month deadline from change_date has passed; Level {lvl} maximum fine HK${fmtThousands (maxF / 100)} plus HK${fmtThousands (dailyF / 100)}/day default fine applies."
    {
      mode := .nonhkChangeNotice
      form := inp.changeForm.toSlug
      statutorySection := inp.changeForm.statutorySection
      anchorDate := inp.anchorDate
      filingDate := inp.filingDate
      rawDeadlineDate := rawDeadline
      deadlineDate := effDeadline
      rolloverDays := steps
      rawDueIsNonHolidaySaturday := rawIsNonHolSat
      month3CutoffDate := none
      month6CutoffDate := none
      month9CutoffDate := none
      daysFromAnchor := daysFromAnchor
      daysLate := daysLate
      isOnTime := onTime
      delayBandIndex := none
      feeBand := "statutory_notice_no_fee"
      feeCents := 0
      voidAgainstLiquidatorAndCreditors := false
      debtImmediatelyPayableLenderOption := false
      courtExtensionRequiredS346 := false
      registrarWaiverPermitted := false
      maxFineCents := some maxF
      dailyDefaultFineCents := some dailyF
      staleWeightWarning := warn
    }

def evalChargesNonHk? (inp : EvalInput) (fuel : Nat := maxRolloverDays) : Option EvalResult :=
  let holDays := inp.holidays.map toDayNum
  let weathDays := inp.severeWeather.map toDayNum
  let rawDay := toDayNum (rawDeadlineForMode inp.mode inp.anchorDate)
  match rolloverDayNum holDays weathDays fuel rawDay with
  | some (effDay, steps) => some (evalChargesNonHkOf inp holDays weathDays effDay steps)
  | none => none

/-! ## General Property Theorems (Pure Kernel Proofs) -/

/-- Theorem 1: Form NM1 is on time iff filing day ≤ rolled effective deadline day. -/
theorem nm1_on_time_iff_le_effective_deadline
    (creation filing : YMD) (holDays weathDays : List Nat) (effDay steps : Nat) :
    (evalChargesNonHkOf { mode := .chargeRegistrationNm1, anchorDate := creation, filingDate := filing }
        holDays weathDays effDay steps).isOnTime = true ↔
      toDayNum filing ≤ effDay := by
  simp [evalChargesNonHkOf]

/-- Theorem 2: Late Form NM1 triggers s. 337 voidness, lender-option acceleration, and s. 346 court requirement. -/
theorem nm1_late_triggers_void_and_s346
    (creation filing : YMD) (holDays weathDays : List Nat) (effDay steps : Nat) :
    let r := evalChargesNonHkOf { mode := .chargeRegistrationNm1, anchorDate := creation, filingDate := filing }
      holDays weathDays effDay steps
    r.voidAgainstLiquidatorAndCreditors = !r.isOnTime ∧
      r.debtImmediatelyPayableLenderOption = !r.isOnTime ∧
      r.courtExtensionRequiredS346 = !r.isOnTime := by
  simp [evalChargesNonHkOf]

/-- Theorem 3: Form NM1 Cap. 622K fee is constant at 34,000 cents (HK$340) regardless of filing date or rollover. -/
theorem nm1_fee_constant_34000
    (creation filing : YMD) (holDays weathDays : List Nat) (effDay steps : Nat) :
    (evalChargesNonHkOf { mode := .chargeRegistrationNm1, anchorDate := creation, filingDate := filing }
        holDays weathDays effDay steps).feeCents = 34000 := by
  rfl

/-- Theorem 4: One-month deadline equals `addCalendarMonthsClamped d 1` with valid month (1..12) and day (1..daysInMonth). -/
theorem one_month_deadline_eq_add_months_clamped (d : YMD) (hDay : 1 ≤ d.day) :
    deadlineForOneMonth d = addCalendarMonthsClamped d 1 ∧
      1 ≤ (deadlineForOneMonth d).month ∧
      (deadlineForOneMonth d).month ≤ 12 ∧
      1 ≤ (deadlineForOneMonth d).day ∧
      (deadlineForOneMonth d).day ≤ daysInMonth (deadlineForOneMonth d).year (deadlineForOneMonth d).month := by
  refine ⟨rfl, ?_, ?_, ?_, ?_⟩
  · unfold deadlineForOneMonth addCalendarMonthsClamped; dsimp; omega
  · unfold deadlineForOneMonth addCalendarMonthsClamped; dsimp; omega
  · unfold deadlineForOneMonth addCalendarMonthsClamped; dsimp
    have hGe : 1 ≤ daysInMonth (d.year + (d.month - 1 + 1) / 12) ((d.month - 1 + 1) % 12 + 1) := by
      have hMod : (d.month - 1 + 1) % 12 < 12 := Nat.mod_lt _ (by decide)
      generalize (d.month - 1 + 1) % 12 = r at hMod ⊢
      match r with
      | 0 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 => simp [daysInMonth]
      | 1 => simp [daysInMonth]; cases isLeapYear (d.year + (d.month - 1 + 1) / 12) <;> decide
      | _ + 12 => omega
    exact Nat.le_min.mpr ⟨hDay, hGe⟩
  · unfold deadlineForOneMonth addCalendarMonthsClamped; dsimp
    exact Nat.min_le_right _ _

/-- Theorem 5: Rollover never moves a deadline backward, always lands on an unblocked day, and is monotone in raw day. -/
theorem deadline_rollover_unblocked_and_monotone
    (holDays weathDays : List Nat) (fuel raw1 raw2 eff1 steps1 eff2 steps2 : Nat)
    (h1 : rolloverDayNum holDays weathDays fuel raw1 = some (eff1, steps1))
    (h2 : rolloverDayNum holDays weathDays fuel raw2 = some (eff2, steps2))
    (hle : raw1 ≤ raw2) :
    raw1 ≤ eff1 ∧
      eff1 = raw1 + steps1 ∧
      isBlockedDay holDays weathDays eff1 = false ∧
      eff1 ≤ eff2 := by
  have ⟨hStep, _, hUnblk, _⟩ := (rollover_some_iff_next_eligible_within_fuel holDays weathDays fuel raw1 eff1 steps1).mp h1
  have hMono := rollover_monotone_in_raw holDays weathDays fuel fuel raw1 raw2 eff1 eff2 steps1 steps2 hle h1 h2
  exact ⟨by omega, hStep, hUnblk, hMono⟩

/-- Theorem 6: A non-holiday, non-severe-weather Saturday raw deadline does NOT extend under Cap. 622 / Cap. 1 s. 71. -/
theorem saturday_deadline_does_not_extend
    (holDays weathDays : List Nat) (fuel rawDay : Nat)
    (hSat : isSaturdayDay rawDay = true)
    (hNoHol : holDays.contains rawDay = false)
    (hNoWeath : weathDays.contains rawDay = false) :
    rolloverDayNum holDays weathDays fuel rawDay = some (rawDay, 0) := by
  have hSun : isSundayDay rawDay = false := by
    unfold isSaturdayDay dayOfWeek at hSat
    unfold isSundayDay dayOfWeek
    simp only [beq_iff_eq] at hSat
    simp only [beq_eq_false_iff_ne]
    omega
  have hUnblk : isBlockedDay holDays weathDays rawDay = false := by
    simp only [isBlockedDay, hSun, hNoHol, hNoWeath]
    rfl
  cases fuel <;> simp [rolloverDayNum, hUnblk]

/-- Theorem 7: A Sunday, public holiday, or severe-weather raw deadline strictly rolls forward (steps ≥ 1). -/
theorem sunday_or_holiday_deadline_rolls_forward
    (holDays weathDays : List Nat) (fuel rawDay effDay steps : Nat)
    (hBlk : isBlockedDay holDays weathDays rawDay = true)
    (hRes : rolloverDayNum holDays weathDays fuel rawDay = some (effDay, steps)) :
    rawDay < effDay ∧ 1 ≤ steps := by
  have ⟨hEq, _, hUnblk, _⟩ := (rollover_some_iff_next_eligible_within_fuel holDays weathDays fuel rawDay effDay steps).mp hRes
  have hNe : rawDay ≠ effDay := by
    intro hSame
    subst hSame
    simp [hBlk] at hUnblk
  exact ⟨by omega, by omega⟩

/-- Theorem 8: NN3 delay band index is monotone in filing day for fixed cutoffs. -/
theorem nn3_band_index_monotone (f1 f2 d42 m3 m6 m9 : Nat) (h : f1 ≤ f2) :
    nn3BandIndex f1 d42 m3 m6 m9 ≤ nn3BandIndex f2 d42 m3 m6 m9 := by
  unfold nn3BandIndex
  by_cases h1 : f1 ≤ d42
  · simp [h1]
  · have h1' : ¬f2 ≤ d42 := by omega
    by_cases h2 : f1 ≤ m3
    · have : 1 ≤ (if f2 ≤ m3 then 1 else if f2 ≤ m6 then 2 else if f2 ≤ m9 then 3 else 4) := by
        by_cases k2 : f2 ≤ m3 <;> by_cases k3 : f2 ≤ m6 <;> by_cases k4 : f2 ≤ m9 <;> simp [k2, k3, k4]
      simpa [h1, h1', h2] using this
    · have h2' : ¬f2 ≤ m3 := by omega
      by_cases h3 : f1 ≤ m6
      · have : 2 ≤ (if f2 ≤ m6 then 2 else if f2 ≤ m9 then 3 else 4) := by
          by_cases k3 : f2 ≤ m6 <;> by_cases k4 : f2 ≤ m9 <;> simp [k3, k4]
        simpa [h1, h1', h2, h2', h3] using this
      · have h3' : ¬f2 ≤ m6 := by omega
        by_cases h4 : f1 ≤ m9
        · have : 3 ≤ (if f2 ≤ m9 then 3 else 4) := by
            by_cases k4 : f2 ≤ m9 <;> simp [k4]
          simpa [h1, h1', h2, h2', h3, h3', h4] using this
        · have h4' : ¬f2 ≤ m9 := by omega
          simp [h1, h1', h2, h2', h3, h3', h4, h4']

/-- Theorem 9: NN3 Cap. 622K fee is monotone in filing day for fixed cutoffs. -/
theorem nn3_fee_monotone (f1 f2 d42 m3 m6 m9 : Nat) (h : f1 ≤ f2) :
    nn3FeeCents (nn3BandIndex f1 d42 m3 m6 m9) ≤ nn3FeeCents (nn3BandIndex f2 d42 m3 m6 m9) := by
  have hle := nn3_band_index_monotone f1 f2 d42 m3 m6 m9 h
  have hmono : ∀ a b : Nat, a ≤ b → nn3FeeCents a ≤ nn3FeeCents b := by
    intro a b hab
    match a, b with
    | 0, 0 | 0, 1 | 0, 2 | 0, 3 | 0, _ + 4
    | 1, 1 | 1, 2 | 1, 3 | 1, _ + 4
    | 2, 2 | 2, 3 | 2, _ + 4
    | 3, 3 | 3, _ + 4
    | _ + 4, _ + 4 =>
      simp [nn3FeeCents, nn3FeeBand0Cents, nn3FeeBand1Cents, nn3FeeBand2Cents, nn3FeeBand3Cents, nn3FeeBand4Cents]
    | 1, 0 | 2, 0 | 2, 1 | 3, 0 | 3, 1 | 3, 2
    | _ + 4, 0 | _ + 4, 1 | _ + 4, 2 | _ + 4, 3 => omega
  exact hmono _ _ hle

/-- Theorem 10: Every NN3 fee is bounded between HK$180 (18,000 cents) and HK$4,800 (480,000 cents). -/
theorem nn3_fee_bounds (f d42 m3 m6 m9 : Nat) :
    18000 ≤ nn3FeeCents (nn3BandIndex f d42 m3 m6 m9) ∧
      nn3FeeCents (nn3BandIndex f d42 m3 m6 m9) ≤ 480000 := by
  have hb : ∀ i : Nat, 18000 ≤ nn3FeeCents i ∧ nn3FeeCents i ≤ 480000 := by
    intro i
    match i with
    | 0 | 1 | 2 | 3 | _ + 4 =>
      simp [nn3FeeCents, nn3FeeBand0Cents, nn3FeeBand1Cents, nn3FeeBand2Cents, nn3FeeBand3Cents, nn3FeeBand4Cents]
  exact hb _

/-- Theorem 11: NN3 on-time band 0 holds iff filing day ≤ effective 42-day cutoff, and fee is HK$180 iff band 0. -/
theorem nn3_on_time_iff_fee_18000 (f d42 m3 m6 m9 : Nat) :
    (nn3BandIndex f d42 m3 m6 m9 = 0 ↔ f ≤ d42) ∧
      (nn3FeeCents (nn3BandIndex f d42 m3 m6 m9) = 18000 ↔ nn3BandIndex f d42 m3 m6 m9 = 0) := by
  have h1 : nn3BandIndex f d42 m3 m6 m9 = 0 ↔ f ≤ d42 := by
    unfold nn3BandIndex
    by_cases a : f ≤ d42 <;> by_cases b : f ≤ m3 <;> by_cases c : f ≤ m6 <;> by_cases d : f ≤ m9 <;>
      simp [a, b, c, d]
  have h2 : ∀ i : Nat, nn3FeeCents i = 18000 ↔ i = 0 := by
    intro i
    match i with
    | 0 | 1 | 2 | 3 | _ + 4 =>
      simp [nn3FeeCents, nn3FeeBand0Cents, nn3FeeBand1Cents, nn3FeeBand2Cents, nn3FeeBand3Cents, nn3FeeBand4Cents]
  exact ⟨h1, h2 _⟩

/-- Theorem 12: Registrar waiver is never permitted across all four Cap. 622 Part 8 / Part 16 modes. -/
theorem nn3_registrar_waiver_never_permitted
    (inp : EvalInput) (holDays weathDays : List Nat) (effDay steps : Nat) :
    (evalChargesNonHkOf inp holDays weathDays effDay steps).registrarWaiverPermitted = false := by
  cases h : inp.mode <;> simp [evalChargesNonHkOf, h]

/-- Theorem 13: Exact Part 16 statutory penalties:
    NN1/NN3/NN9 (ss. 776, 788, 791(7)) = Level 5 (HK$50,000 + HK$1,000/day);
    NN6/NN7/NN8 (s. 791(6)) = Level 4 (HK$25,000 + HK$700/day). -/
theorem part16_default_fines_exact
    (anchor filing : YMD) (ch : DeliveryChannel) (holDays weathDays : List Nat) (effDay steps : Nat) :
    let nn1 := evalChargesNonHkOf { mode := .nonhkInitialRegistrationNn1, anchorDate := anchor, filingDate := filing, deliveryChannel := ch } holDays weathDays effDay steps
    let nn3 := evalChargesNonHkOf { mode := .nonhkAnnualReturnNn3, anchorDate := anchor, filingDate := filing } holDays weathDays effDay steps
    let nn6 := evalChargesNonHkOf { mode := .nonhkChangeNotice, anchorDate := anchor, filingDate := filing, changeForm := .nn6 } holDays weathDays effDay steps
    let nn7 := evalChargesNonHkOf { mode := .nonhkChangeNotice, anchorDate := anchor, filingDate := filing, changeForm := .nn7 } holDays weathDays effDay steps
    let nn8 := evalChargesNonHkOf { mode := .nonhkChangeNotice, anchorDate := anchor, filingDate := filing, changeForm := .nn8 } holDays weathDays effDay steps
    let nn9 := evalChargesNonHkOf { mode := .nonhkChangeNotice, anchorDate := anchor, filingDate := filing, changeForm := .nn9 } holDays weathDays effDay steps
    nn1.maxFineCents = some 5000000 ∧ nn1.dailyDefaultFineCents = some 100000 ∧
      nn3.maxFineCents = some 5000000 ∧ nn3.dailyDefaultFineCents = some 100000 ∧
      nn6.maxFineCents = some 2500000 ∧ nn6.dailyDefaultFineCents = some 70000 ∧
      nn7.maxFineCents = some 2500000 ∧ nn7.dailyDefaultFineCents = some 70000 ∧
      nn8.maxFineCents = some 2500000 ∧ nn8.dailyDefaultFineCents = some 70000 ∧
      nn9.maxFineCents = some 5000000 ∧ nn9.dailyDefaultFineCents = some 100000 := by
  dsimp only [evalChargesNonHkOf]
  exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩

/-- Theorem 14: Natural-number `daysLate` is zero iff filing day ≤ deadline day. -/
theorem days_late_zero_iff_on_time (filingDay deadlineDay : Nat) :
    filingDay - deadlineDay = 0 ↔ filingDay ≤ deadlineDay := by
  omega

/-- Theorem 15: Electronic NN1 fee (HK$1,545) is strictly less than hard-copy NN1 fee (HK$1,720). -/
theorem nn1_electronic_cheaper_than_hard_copy :
    nn1FeeCents .electronic < nn1FeeCents .hardCopy := by
  decide

/-! ## Kernel-Checked Month-End Clamping & Rollover Examples -/

theorem nm1_jan31_2026_clamps_to_feb28_not_mar02 :
    (evalChargesNonHk? {
      mode := .chargeRegistrationNm1
      anchorDate := { year := 2026, month := 1, day := 31 }
      filingDate := { year := 2026, month := 3, day := 1 }
    }).map (fun r => (r.rawDeadlineDate, r.deadlineDate, r.rawDueIsNonHolidaySaturday, r.isOnTime, r.daysLate, r.voidAgainstLiquidatorAndCreditors)) =
      some ({ year := 2026, month := 2, day := 28 }, { year := 2026, month := 2, day := 28 }, true, false, 1, true) := by
  decide +kernel

theorem nm1_jan31_2024_leap_clamps_to_feb29 :
    (evalChargesNonHk? {
      mode := .chargeRegistrationNm1
      anchorDate := { year := 2024, month := 1, day := 31 }
      filingDate := { year := 2024, month := 2, day := 29 }
    }).map (fun r => (r.deadlineDate, r.isOnTime, r.daysLate, r.voidAgainstLiquidatorAndCreditors)) =
      some ({ year := 2024, month := 2, day := 29 }, true, 0, false) := by
  decide +kernel

theorem nm1_sunday_2026_02_01_rolls_to_monday_02_02 :
    (evalChargesNonHk? {
      mode := .chargeRegistrationNm1
      anchorDate := { year := 2026, month := 1, day := 1 }
      filingDate := { year := 2026, month := 2, day := 2 }
    }).map (fun r => (r.rawDeadlineDate, r.deadlineDate, r.rolloverDays, r.isOnTime)) =
      some ({ year := 2026, month := 2, day := 1 }, { year := 2026, month := 2, day := 2 }, 1, true) := by
  decide +kernel

theorem nn3_sunday_2026_02_15_rolls_to_monday_02_16 :
    (evalChargesNonHk? {
      mode := .nonhkAnnualReturnNn3
      anchorDate := { year := 2026, month := 1, day := 4 }
      filingDate := { year := 2026, month := 2, day := 16 }
    }).map (fun r => (r.rawDeadlineDate, r.deadlineDate, r.rolloverDays, r.isOnTime, r.delayBandIndex.getD 99, r.feeCents)) =
      some ({ year := 2026, month := 2, day := 15 }, { year := 2026, month := 2, day := 16 }, 1, true, 0, 18000) := by
  decide +kernel

/-! ## Strict CLI Parser & JSON Output (`cap622-charges-nonhk`) -/

private def isAsciiDigit (c : Char) : Bool :=
  c.val.toNat ≥ 48 && c.val.toNat ≤ 57

private def allAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all isAsciiDigit

private def parseStrictIsoDate (field s : String) : Except String YMD :=
  if s.length != 10 then
    .error s!"Invalid strict ISO date for {field}: {s}"
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         allAsciiDigits yStr && allAsciiDigits mStr && allAsciiDigits dStr then
        match yStr.toNat?, mStr.toNat?, dStr.toNat? with
        | some y, some m, some d =>
          let maxDay := daysInMonth y m
          if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
            .ok { year := y, month := m, day := d }
          else
            .error s!"Calendar-invalid ISO date for {field}: {s}"
        | _, _, _ => .error s!"Unparseable ISO date for {field}: {s}"
      else
        .error s!"Invalid strict ISO date for {field}: {s}"
    | _ => .error s!"Invalid strict ISO date for {field}: {s}"

private def parseStrictIsoCsv (field s : String) : Except String (List YMD) :=
  if s == "-" || s == "" then
    .ok []
  else
    (s.splitOn ",").mapM (parseStrictIsoDate field)

private def parseStrictMode (s : String) : Except String EvalMode :=
  match s with
  | "charge_registration_nm1" => .ok .chargeRegistrationNm1
  | "nonhk_initial_registration_nn1" => .ok .nonhkInitialRegistrationNn1
  | "nonhk_annual_return_nn3" => .ok .nonhkAnnualReturnNn3
  | "nonhk_change_notice" => .ok .nonhkChangeNotice
  | _ => .error s!"Invalid mode: {s}"

private def parseStrictChannel (s : String) : Except String DeliveryChannel :=
  match s with
  | "electronic" => .ok .electronic
  | "hard_copy" => .ok .hardCopy
  | _ => .error s!"Invalid delivery_channel: {s}"

private def parseStrictChangeForm (s : String) : Except String ChangeForm :=
  match s with
  | "NN6" => .ok .nn6
  | "NN7" => .ok .nn7
  | "NN8" => .ok .nn8
  | "NN9" => .ok .nn9
  | _ => .error s!"Invalid change_form: {s}"

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def renderResultJson (r : EvalResult) : String :=
  let base : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr verificationTier),
    ("mode", jStr r.mode.toSlug),
    ("form", jStr r.form),
    ("statutory_section", jStr r.statutorySection),
    ("anchor_date", jStr r.anchorDate.toISO),
    ("filing_date", jStr r.filingDate.toISO),
    ("raw_deadline_date", jStr r.rawDeadlineDate.toISO),
    ("deadline_date", jStr r.deadlineDate.toISO),
    ("rollover_days", jNat r.rolloverDays),
    ("raw_due_is_non_holiday_saturday", jBool r.rawDueIsNonHolidaySaturday),
    ("month3_cutoff_date", jOptYmd r.month3CutoffDate),
    ("month6_cutoff_date", jOptYmd r.month6CutoffDate),
    ("month9_cutoff_date", jOptYmd r.month9CutoffDate),
    ("days_from_anchor", jNat r.daysFromAnchor),
    ("days_late", jNat r.daysLate),
    ("is_on_time", jBool r.isOnTime),
    ("delay_band_index", jOptNat r.delayBandIndex),
    ("fee_band", jStr r.feeBand),
    ("fee_cents", jNat r.feeCents),
    ("void_against_liquidator_and_creditors", jBool r.voidAgainstLiquidatorAndCreditors),
    ("debt_immediately_payable_lender_option", jBool r.debtImmediatelyPayableLenderOption),
    ("court_extension_required_s346", jBool r.courtExtensionRequiredS346),
    ("registrar_waiver_permitted", jBool r.registrarWaiverPermitted),
    ("max_fine_cents", jOptNat r.maxFineCents),
    ("daily_default_fine_cents", jOptNat r.dailyDefaultFineCents),
    ("lean_theorems", jArr (leanTheorems.map jStr))
  ]
  match r.staleWeightWarning with
  | some w => jObj (base ++ [("stale_weight_warning", jStr w)])
  | none => jObj base

private def runChargesNonHkCli (args : List String) : IO UInt32 := do
  match args with
  | [modeStr, anchorStr, filingStr, channelStr, changeFormStr, holidaysCsv, weatherCsv] =>
    let res : Except String String := do
      let mode ← parseStrictMode modeStr
      let anchorDt ← parseStrictIsoDate "anchor_date" anchorStr
      let filingDt ← parseStrictIsoDate "filing_date" filingStr
      if anchorDt.toKey < cap622Commencement.toKey then
        .error s!"anchor_date precedes {cap622Commencement.toISO}"
      if toDayNum filingDt < toDayNum anchorDt then
        .error "filing_date cannot precede anchor_date"
      let channel ←
        if channelStr == "-" then .ok .hardCopy
        else parseStrictChannel channelStr
      let cf ←
        if changeFormStr == "-" then .ok .nn6
        else parseStrictChangeForm changeFormStr
      if mode != .nonhkInitialRegistrationNn1 && channelStr != "-" then
        .error "delivery_channel is only valid for nonhk_initial_registration_nn1"
      if mode != .nonhkChangeNotice && changeFormStr != "-" then
        .error "change_form is only valid for nonhk_change_notice"
      let hols ← parseStrictIsoCsv "holidays_csv" holidaysCsv
      let weath ← parseStrictIsoCsv "weather_csv" weatherCsv
      let inp : EvalInput := {
        mode := mode
        anchorDate := anchorDt
        filingDate := filingDt
        deliveryChannel := channel
        changeForm := cf
        holidays := hols
        severeWeather := weath
      }
      match evalChargesNonHk? inp with
      | some r => .ok (renderResultJson r)
      | none => .error s!"Deadline rollover exceeded {maxRolloverDays} days."
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap622-charges-nonhk <mode> <anchor_date> <filing_date> <delivery_channel|-> <change_form|-> <holidays_csv|-> <weather_csv|->"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap622-charges-nonhk", runChargesNonHkCli)
]

end HKRules.Rules.Corporate.NonHkChargesDeadlines
