/-
  HKRules.Rules.Cap57.SicknessParentalLeave
  Clean-room formalization of Employment Ordinance (Cap. 57) Part V sickness allowance, Part III
  maternity leave pay and Part IIIA paternity leave pay (Issue #161), mirroring the sickness,
  maternity and paternity branches of `hk_sickness_parental_leave_eval` in
  `hk_rules_mcp/rules/cap57_sickness_maternity_paternity.py`
  (paired Python Issue #151):
  - 12-month 4/5ths average daily wage (ADW) kernel shared by the sickness, maternity and paternity
    leave pay evaluators: counted wages and counted days exclude statutory excluded periods, and
    `n` days of 4/5ths ADW pay are computed in one exact integer division
    `countedWages * 4 * n / (countedDays * 5)` (no per-day truncation loss).
  - Paid sickness day accrual: 2 days per completed month for months 1 to 12, 4 days per completed
    month thereafter, up to 120 days (category 1 up to 36, category 2 up to 84). No sickness allowance
    is payable before one completed month of service (s.33(1)).
  - The employer's s.37 record as a list of entries. Totals are enough to work out the balance unless
    some, but not all, days were used and more than 120 had accrued, and enough for the category split unless
    more than 36 had. In those cases the receipt steps down and asks for the record. Figures that no record
    could contain are rejected.
  - 4-consecutive-day gate for sickness allowance, with the pregnancy-related carve-out
    (pregnancy checkup, post-confinement or miscarriage sickness days are payable from day 1).
  - Maternity leave pay routed by the actual date of confinement (Schedule 10 s.2): 14 weeks (98 days)
    from 11 December 2020, 10 weeks (70 days) before. Weeks 1 to 10 are paid at uncapped 4/5ths ADW and
    borne by the employer; weeks 11 to 14 are paid at 4/5ths ADW capped at HK$80,000. The employer can
    claim that part back from the Government under the Reimbursement of Maternity Leave Pay (RMLP)
    Scheme. The employer's net cost here assumes that the claim is approved.
  - 40-week continuous-service gate for statutory maternity leave pay (leave without pay is still
    preserved for an employee under a continuous contract).
  - Paternity leave pay routed by the child's date of birth (s.15E(2)(b)): 5 days from 18 January 2019,
    3 days from 27 February 2015 to 17 January 2019 (earlier births are rejected by validation). Paid
    days are paid at uncapped 4/5ths ADW and borne by the employer, behind the same 40-week
    continuous-service gate as maternity leave pay.
  - Unified `hk_sickness_parental_leave_eval` receipt routing the leave type to the three verified
    evaluators, and the `sickness-parental-leave` CLI subcommand used by the
    Python-vs-Lean parity tests. The 40-week service flag is reported for every leave type but gates only
    maternity and paternity leave pay, and the calculated fields depend on the service weeks only through it.
    The tier and note also look at whether 39 weeks are complete.
  - With no actual date, the first day of leave stands in for it. The receipt then steps down to
    `tier1_official_vectors` for all paternity leave, and for maternity leave if the regime could be the wrong
    one. It also does so if later paternity days may pass the 40-week test, if an early confinement may explain
    a shortfall in service, or if paternity leave runs past the period in s.15E(3).
  - The expected date of confinement (Issue #305) is optional and not for sickness allowance. With it, the first day of
    maternity leave must be one that ss.12(2)(a) and 12AA allow, and the receipt adds the unpaid days for a late
    confinement (s.12(2)(b)). No input says whether the employer agreed to a start later than 4 weeks before. Paternity
    leave before the birth must start no more than 4 weeks before the expected date (s.15E(3)(a)). After an early birth,
    a start before then is in doubt instead. For both, the receipt steps down if the confinement came so early that it
    may have been a miscarriage (s.2), or so late that a date is probably wrong.
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap622.AgmDeadline
import HKRules.Rules.ImmD.SpecifiedSchemeFees

namespace HKRules.Rules.Cap57.SicknessParentalLeave

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum)
open HKRules.Rules.Cap622.AgmDeadline (ValidYMD)
open HKRules.Rules.ImmD.SpecifiedSchemeFees (date_keys_and_day_numbers_have_the_same_order)

/-! ### 12-month 4/5ths average daily wage kernel -/

/-- Numerator of the statutory 4/5ths daily pay fraction. -/
def dailyPayFractionNumerator : Nat := 4

/-- Denominator of the statutory 4/5ths daily pay fraction. -/
def dailyPayFractionDenominator : Nat := 5

/-- 12-month reference period wages and days used to derive the average daily wage. -/
structure AdwInput where
  totalWages12mCents : Cents
  excludedWages12mCents : Cents := 0
  periodCalendarDays : Nat := 365
  excludedDays12m : Nat := 0
  deriving Repr, DecidableEq

/-- Wages earned in the reference period less wages paid for statutory excluded periods. -/
def AdwInput.countedWagesCents (a : AdwInput) : Cents :=
  a.totalWages12mCents - a.excludedWages12mCents

/-- Calendar days in the reference period less statutory excluded days. -/
def AdwInput.countedDays (a : AdwInput) : Nat :=
  a.periodCalendarDays - a.excludedDays12m

/-- Average daily wage in exact HK cents (floor). -/
def AdwInput.averageDailyWageCents (a : AdwInput) : Cents :=
  a.countedWagesCents / a.countedDays

/-- One day of 4/5ths ADW pay in exact HK cents (floor). -/
def AdwInput.dailyFourFifthsAdwCents (a : AdwInput) : Cents :=
  (a.countedWagesCents * dailyPayFractionNumerator) / (a.countedDays * dailyPayFractionDenominator)

/-- `days` days of 4/5ths ADW pay in one exact floor division (matches `four_fifths_pay_for_days`). -/
def AdwInput.fourFifthsPayForDays (a : AdwInput) (days : Nat) : Cents :=
  (a.countedWagesCents * dailyPayFractionNumerator * days) /
    (a.countedDays * dailyPayFractionDenominator)

/-- Largest accepted wage input in HK cents (`MAX_WAGE_CENTS = 10**15` in the Python plugin). -/
def maxWageCents : Nat := 1000000000000000

/-- Per-field range checks of the ADW inputs (the Python plugin's `_check_bounded_int` calls). -/
def validateAdwBounds (a : AdwInput) : Except String Unit := do
  if a.totalWages12mCents > maxWageCents then
    .error "Field 'total_wages_12m_cents' out of range (0..1000000000000000)."
  if a.excludedWages12mCents > maxWageCents then
    .error "Field 'excluded_wages_12m_cents' out of range (0..1000000000000000)."
  if a.periodCalendarDays < 1 || a.periodCalendarDays > 366 then
    .error "Field 'period_calendar_days' out of range (1..366)."
  if a.excludedDays12m > 365 then
    .error "Field 'excluded_days_12m' out of range (0..365)."
  .ok ()

/-- Cross-field checks of the ADW inputs (run by the Python plugin after every range check). -/
def validateAdwCrossFields (a : AdwInput) : Except String Unit := do
  if a.excludedWages12mCents > a.totalWages12mCents then
    .error "excluded_wages_12m_cents cannot exceed total_wages_12m_cents."
  if a.excludedDays12m ≥ a.periodCalendarDays then
    .error "excluded_days_12m must be strictly less than period_calendar_days."
  .ok ()

/-! ### Cap. 57 Part V sickness allowance -/

/-- Completed months of service accrued at the initial tier rate. -/
def accrualInitialTierMonths : Nat := 12

/-- Paid sickness days accrued per completed month during months 1 to 12. -/
def accrualFirstTierDaysPerMonth : Nat := 2

/-- Paid sickness days accrued per completed month after month 12. -/
def accrualAfterTierDaysPerMonth : Nat := 4

/-- Category 1 paid sickness day ceiling. -/
def category1MaxDays : Nat := 36

/-- Category 2 paid sickness day ceiling. -/
def category2MaxDays : Nat := 84

/-- Total accumulated paid sickness day ceiling (category 1 + category 2). -/
def totalAccumulationCapDays : Nat := 120

/-- Minimum consecutive sick days for sickness allowance outside the pregnancy carve-out. -/
def minConsecutiveSicknessDays : Nat := 4

/-- Minimum sick days for pregnancy-related sickness (checkup, post-confinement, miscarriage). -/
def pregnancyExceptionMinDays : Nat := 1

/-- Gross paid sickness days accrued after `months` completed months of continuous service. -/
def grossAccruedSicknessDays (months : Nat) : Nat :=
  min months accrualInitialTierMonths * accrualFirstTierDaysPerMonth +
    (months - accrualInitialTierMonths) * accrualAfterTierDaysPerMonth

/-- Inputs of the sickness branch of `hk_sickness_parental_leave_eval`. -/
structure SicknessInput where
  adw : AdwInput
  hasContinuousContract : Bool := true
  completedContinuousMonths : Nat := 12
  /-- Whether the caller supplied the months, or they are only the default. -/
  monthsSupplied : Bool := true
  priorUsedPaidSicknessDays : Nat := 0
  accumulatedPaidSicknessDaysOverride : Option Nat := none
  category1SicknessDaysOverride : Option Nat := none
  leaveDaysRequested : Option Nat := none
  hasMedicalCertificate : Bool := true
  isPregnancyRelatedSickness : Bool := false
  deriving Repr, DecidableEq

/-- Sick days requested (defaults to the 4-day gate, as in the Python plugin). -/
def SicknessInput.daysRequested (inp : SicknessInput) : Nat :=
  inp.leaveDaysRequested.getD minConsecutiveSicknessDays

/-- Accumulated paid sickness day balance available at the start of the sick leave. -/
def SicknessInput.availableBalance (inp : SicknessInput) : Nat :=
  match inp.accumulatedPaidSicknessDaysOverride with
  | some o => min totalAccumulationCapDays o
  | none =>
    min totalAccumulationCapDays
      (grossAccruedSicknessDays inp.completedContinuousMonths - inp.priorUsedPaidSicknessDays)

/-- Category 1 part of the balance: the recorded figure, or as many days as category 1 can hold. -/
def SicknessInput.category1Balance (inp : SicknessInput) : Nat :=
  inp.category1SicknessDaysOverride.getD (min category1MaxDays inp.availableBalance)

/-- Whether some, but not all, accrued days were used. Otherwise every record gives the same balances. -/
def SicknessInput.someDaysUsed (inp : SicknessInput) : Bool :=
  decide (0 < inp.priorUsedPaidSicknessDays) &&
    decide (inp.priorUsedPaidSicknessDays < grossAccruedSicknessDays inp.completedContinuousMonths)

/--
  Totals alone do not fix the balance once more than 120 days have accrued and some were used: days
  used before the cap leave room to accrue again, days used after it do not (s.33(2), (4) and (4A)).
-/
def SicknessInput.balanceNeedsRecord (inp : SicknessInput) : Bool :=
  match inp.accumulatedPaidSicknessDaysOverride with
  | some _ => false
  | none =>
    inp.someDaysUsed &&
      decide (totalAccumulationCapDays < grossAccruedSicknessDays inp.completedContinuousMonths)

/-- The most days category 2 can hold: 84, or the days accrued beyond 36 if that is less. -/
def SicknessInput.category2Room (inp : SicknessInput) : Nat :=
  if inp.monthsSupplied then
    min category2MaxDays (grossAccruedSicknessDays inp.completedContinuousMonths - category1MaxDays)
  else category2MaxDays

/--
  Used days come out of category 1 first and later months refill it (s.37(1A) and (1B)), so the split
  also depends on when days were used. A recorded total fixes it only if category 1 can hold just one number
  of days: at most 36, and at least what category 2 has no room for.
-/
def SicknessInput.splitNeedsRecord (inp : SicknessInput) : Bool :=
  match inp.accumulatedPaidSicknessDaysOverride with
  | some _ =>
    inp.category1SicknessDaysOverride.isNone &&
      decide (inp.availableBalance - inp.category2Room < min category1MaxDays inp.availableBalance)
  | none =>
    inp.someDaysUsed &&
      decide (category1MaxDays < grossAccruedSicknessDays inp.completedContinuousMonths)

/-- s.33(1): completed months of service needed before any sickness allowance is payable. -/
def minSicknessServiceMonths : Nat := 1

/-- 4-consecutive-day gate with the pregnancy-related carve-out. -/
def fourDayGateSatisfied (daysRequested : Nat) (isPregnancyRelated : Bool) : Bool :=
  decide (daysRequested ≥ minConsecutiveSicknessDays) ||
    (isPregnancyRelated && decide (daysRequested ≥ pregnancyExceptionMinDays))

/-- Verified sickness allowance verdict mirroring the Python receipt fields. -/
structure SicknessResult where
  countedWagesCents : Cents
  countedDays : Nat
  averageDailyWageCents : Cents
  dailyFourFifthsAdwCents : Cents
  statutoryMaxDays : Nat
  leaveDaysRequested : Nat
  grossAccruedSicknessDays : Nat
  availableSicknessBalance : Nat
  cat1BalanceDays : Nat
  cat2BalanceDays : Nat
  remainingSicknessBalanceDays : Nat
  fourDayGateSatisfied : Bool
  paidLeaveEligible : Bool
  paidDays : Nat
  totalStatutoryPayCents : Cents
  employerNetCostCents : Cents
  deriving Repr, DecidableEq

/-- Deterministic evaluator for the sickness branch of `eval_sickness_parental_leave`. -/
def evalSickness (inp : SicknessInput) : SicknessResult :=
  let daysReq := inp.daysRequested
  let available := inp.availableBalance
  let gate := fourDayGateSatisfied daysReq inp.isPregnancyRelatedSickness
  let eligible :=
    inp.hasContinuousContract && inp.hasMedicalCertificate && gate &&
      decide (minSicknessServiceMonths ≤ inp.completedContinuousMonths) && decide (available > 0)
  let paidDays := if eligible then min daysReq available else 0
  let pay := inp.adw.fourFifthsPayForDays paidDays
  {
    countedWagesCents := inp.adw.countedWagesCents
    countedDays := inp.adw.countedDays
    averageDailyWageCents := inp.adw.averageDailyWageCents
    dailyFourFifthsAdwCents := inp.adw.dailyFourFifthsAdwCents
    statutoryMaxDays := totalAccumulationCapDays
    leaveDaysRequested := daysReq
    grossAccruedSicknessDays := grossAccruedSicknessDays inp.completedContinuousMonths
    availableSicknessBalance := available
    cat1BalanceDays := inp.category1Balance
    cat2BalanceDays := available - inp.category1Balance
    remainingSicknessBalanceDays := available - paidDays
    fourDayGateSatisfied := gate
    paidLeaveEligible := eligible
    paidDays := paidDays
    totalStatutoryPayCents := pay
    employerNetCostCents := pay
  }

/-- Range check of a recorded category 1 figure, with the Python plugin's message. -/
def validateCategory1Bounds (category1 : Option Nat) : Except String Unit :=
  match category1 with
  | some c =>
    if c > 36 then .error "Field 'category_1_sickness_days_override' out of range (0..36)." else .ok ()
  | none => .ok ()

/-- A recorded category 1 figure must come with the total and leave 0 to 84 category 2 days. -/
def validateCategory1Cross (total category1 : Option Nat) : Except String Unit :=
  match category1, total with
  | none, _ => .ok ()
  | some _, none =>
    .error "category_1_sickness_days_override needs accumulated_paid_sickness_days_override."
  | some c, some t =>
    if c ≤ t ∧ t - c ≤ category2MaxDays then .ok ()
    else .error "The sickness day overrides must leave 0..84 category 2 days."

/--
  Reject figures that no s.37 record could contain (s.33(2) and s.37(1A)), with the Python plugin's messages.
  A recorded balance is already net of the days used, so the two are not accepted together.
-/
def validateSicknessRecord (inp : SicknessInput) : Except String Unit :=
  let gross := grossAccruedSicknessDays inp.completedContinuousMonths
  match inp.accumulatedPaidSicknessDaysOverride with
  | none =>
    if gross < inp.priorUsedPaidSicknessDays then
      .error "prior_used_paid_sickness_days exceeds the days accrued in completed_continuous_months."
    else .ok ()
  | some t =>
    if 0 < inp.priorUsedPaidSicknessDays then
      .error ("Supply accumulated_paid_sickness_days_override or prior_used_paid_sickness_days, not both: " ++
        "a recorded balance is already net of days used.")
    else if inp.monthsSupplied = false then .ok ()
    else if gross < t then
      .error ("accumulated_paid_sickness_days_override exceeds the days accrued in " ++
        "completed_continuous_months.")
    else if gross - category1MaxDays < t - inp.category1SicknessDaysOverride.getD t then
      .error "The sickness day overrides leave more category 2 days than could have accrued."
    else .ok ()

/-! ### Theorems -/

/--
  Theorem 1 (Cap. 57 s.33 paid sickness day accrual: 2 then 4 days per month, monotone):
  gross accrual is non-decreasing in completed months, equals `2 * m` for `m ≤ 12`,
  equals `24 + 4 * (m - 12)` for `m ≥ 12`, and first reaches the 120-day ceiling at 36 months.
-/
theorem sickness_accrual_monotone_two_then_four_per_month (m1 m2 m : Nat) :
    (m1 ≤ m2 → grossAccruedSicknessDays m1 ≤ grossAccruedSicknessDays m2) ∧
      (m ≤ 12 → grossAccruedSicknessDays m = 2 * m) ∧
      (12 ≤ m → grossAccruedSicknessDays m = 24 + 4 * (m - 12)) ∧
      grossAccruedSicknessDays 35 < totalAccumulationCapDays ∧
      grossAccruedSicknessDays 36 = totalAccumulationCapDays := by
  unfold grossAccruedSicknessDays accrualInitialTierMonths accrualFirstTierDaysPerMonth
    accrualAfterTierDaysPerMonth totalAccumulationCapDays
  refine ⟨?_, ?_, ?_, by decide, by decide⟩ <;> intro h <;> omega

/--
  Theorem 2 (120-day accumulation ceiling and accrual monotonicity of the available balance):
  the available paid sickness day balance never exceeds 120 days for any input; without an
  explicit override it is non-decreasing in completed months and non-increasing in days already
  used; and with no days used it equals the full 120-day ceiling from 36 completed months on.
-/
theorem sickness_balance_capped_at_120_and_monotone (inp : SicknessInput) (m1 m2 u1 u2 : Nat) :
    inp.availableBalance ≤ totalAccumulationCapDays ∧
      (inp.accumulatedPaidSicknessDaysOverride = none → m1 ≤ m2 → u2 ≤ u1 →
        ({ inp with completedContinuousMonths := m1, priorUsedPaidSicknessDays := u1 } :
            SicknessInput).availableBalance ≤
          ({ inp with completedContinuousMonths := m2, priorUsedPaidSicknessDays := u2 } :
            SicknessInput).availableBalance) ∧
      (inp.accumulatedPaidSicknessDaysOverride = none → 36 ≤ inp.completedContinuousMonths →
        inp.priorUsedPaidSicknessDays = 0 → inp.availableBalance = totalAccumulationCapDays) := by
  have hMono := fun a b (h : a ≤ b) =>
    (sickness_accrual_monotone_two_then_four_per_month a b 0).1 h
  have h36 := (sickness_accrual_monotone_two_then_four_per_month 0 0 0).2.2.2.2
  refine ⟨?_, ?_, ?_⟩
  · unfold SicknessInput.availableBalance
    cases inp.accumulatedPaidSicknessDaysOverride <;> simp only [] <;> omega
  · intro hNone hm hu
    have := hMono m1 m2 hm
    unfold SicknessInput.availableBalance
    simp only [hNone]
    omega
  · intro hNone hm hu
    have := hMono 36 _ hm
    unfold SicknessInput.availableBalance
    simp only [hNone, hu]
    unfold totalAccumulationCapDays at *
    omega

/-- Characterization of the 4-consecutive-day gate with the pregnancy-related carve-out. -/
private theorem fourDayGate_iff (d : Nat) (p : Bool) :
    fourDayGateSatisfied d p = true ↔ d ≥ 4 ∨ (p = true ∧ d ≥ 1) := by
  simp [fourDayGateSatisfied, minConsecutiveSicknessDays, pregnancyExceptionMinDays]

/--
  Theorem 3 (4-consecutive-day gate with the pregnancy-related carve-out):
  any paid sickness day implies at least 4 days requested, or a pregnancy-related sickness of at
  least 1 day; outside the carve-out a request of fewer than 4 days pays nothing; and inside the
  carve-out, with a continuous contract, a completed month of service, a certificate and a
  sufficient balance, every requested
  day from day 1 is paid at 4/5ths ADW.
-/
theorem sickness_four_day_gate_with_pregnancy_carve_out (inp : SicknessInput) :
    let r := evalSickness inp
    (r.paidDays > 0 →
        r.leaveDaysRequested ≥ 4 ∨
          (inp.isPregnancyRelatedSickness = true ∧ r.leaveDaysRequested ≥ 1)) ∧
      (inp.isPregnancyRelatedSickness = false → r.leaveDaysRequested < 4 →
        r.paidDays = 0 ∧ r.totalStatutoryPayCents = 0) ∧
      (inp.isPregnancyRelatedSickness = true → inp.hasContinuousContract = true →
        inp.hasMedicalCertificate = true → 1 ≤ inp.completedContinuousMonths →
        1 ≤ r.leaveDaysRequested →
        r.leaveDaysRequested ≤ r.availableSicknessBalance →
        r.paidDays = r.leaveDaysRequested ∧
          r.totalStatutoryPayCents = inp.adw.fourFifthsPayForDays r.leaveDaysRequested) := by
  have hG := fourDayGate_iff inp.daysRequested inp.isPregnancyRelatedSickness
  dsimp only [evalSickness]
  refine ⟨?_, ?_, ?_⟩
  · intro h
    cases hg : fourDayGateSatisfied inp.daysRequested inp.isPregnancyRelatedSickness
    · simp [hg] at h
    · exact hG.mp hg
  · intro hp hlt
    have hg : fourDayGateSatisfied inp.daysRequested inp.isPregnancyRelatedSickness = false := by
      cases h : fourDayGateSatisfied inp.daysRequested inp.isPregnancyRelatedSickness
      · rfl
      · have := hG.mp h
        simp only [hp, Bool.false_eq_true, false_and, or_false] at this
        omega
    simp [hg, AdwInput.fourFifthsPayForDays]
  · intro hp hc hm hs h1 hle
    have hg : fourDayGateSatisfied inp.daysRequested inp.isPregnancyRelatedSickness = true :=
      hG.mpr (Or.inr ⟨hp, h1⟩)
    have hpos : 0 < inp.availableBalance := by omega
    have hmin : min inp.daysRequested inp.availableBalance = inp.daysRequested := by omega
    simp [hc, hm, hg, hpos, hmin, minSicknessServiceMonths, hs]

/--
  Theorem 4 (category 1 / category 2 partition and balance conservation):
  for a recorded category 1 figure that passes validation, or none, the
  category 1 and category 2 balances partition the available balance within their 36-day and
  84-day ceilings, paid days never exceed the days requested or the available balance, and paid
  days plus the remaining balance always equal the available balance.
-/
theorem sickness_categories_partition_and_balance_conservation (inp : SicknessInput)
    (hRecord : ∀ c, inp.category1SicknessDaysOverride = some c →
      c ≤ category1MaxDays ∧ c ≤ inp.availableBalance ∧
        inp.availableBalance ≤ c + category2MaxDays) :
    let r := evalSickness inp
    r.cat1BalanceDays + r.cat2BalanceDays = r.availableSicknessBalance ∧
      r.cat1BalanceDays ≤ category1MaxDays ∧
      r.cat2BalanceDays ≤ category2MaxDays ∧
      r.paidDays ≤ r.leaveDaysRequested ∧
      r.paidDays ≤ r.availableSicknessBalance ∧
      r.paidDays + r.remainingSicknessBalanceDays = r.availableSicknessBalance := by
  have hcap := (sickness_balance_capped_at_120_and_monotone inp 0 0 0 0).1
  have hCat : inp.category1Balance ≤ category1MaxDays ∧ inp.category1Balance ≤ inp.availableBalance ∧
      inp.availableBalance ≤ inp.category1Balance + category2MaxDays := by
    unfold SicknessInput.category1Balance
    cases h : inp.category1SicknessDaysOverride with
    | some c => exact hRecord c h
    | none =>
      unfold category1MaxDays category2MaxDays totalAccumulationCapDays at *
      simp only [Option.getD]
      omega
  dsimp only [evalSickness]
  unfold category1MaxDays category2MaxDays totalAccumulationCapDays at *
  split <;> omega

/-! ### The s.37 record: when totals are enough -/

/-- An entry in the employer's s.37 record. -/
inductive RecordEntry where
  /-- Paid sickness days accrued for a completed month. -/
  | accrued (days : Nat)
  /-- Paid sickness days taken. -/
  | used (days : Nat)
  deriving Repr, DecidableEq

/-- Category 1 and category 2 balances. -/
structure RecordBalance where
  cat1 : Nat
  cat2 : Nat
  deriving Repr, DecidableEq

/--
  The balances after the entries, latest entry first. New days fill category 1 up to 36 and then
  category 2 up to 84; used days come out of category 1 first (s.37(1A) and (1B)).
-/
def recordBalance : List RecordEntry → RecordBalance
  | [] => { cat1 := 0, cat2 := 0 }
  | .accrued d :: older =>
    let b := recordBalance older
    { cat1 := min category1MaxDays (b.cat1 + d)
      cat2 := min category2MaxDays (b.cat2 + (b.cat1 + d - category1MaxDays)) }
  | .used d :: older =>
    let b := recordBalance older
    { cat1 := b.cat1 - d, cat2 := b.cat2 - (d - b.cat1) }

def recordAccrued : List RecordEntry → Nat
  | [] => 0
  | .accrued d :: older => recordAccrued older + d
  | .used _ :: older => recordAccrued older

def recordUsed : List RecordEntry → Nat
  | [] => 0
  | .accrued _ :: older => recordUsed older
  | .used d :: older => recordUsed older + d

/-- No entry pays more days than the balance at the time (s.33(4)). -/
def recordValid : List RecordEntry → Prop
  | [] => True
  | .accrued _ :: older => recordValid older
  | .used d :: older =>
    d ≤ (recordBalance older).cat1 + (recordBalance older).cat2 ∧ recordValid older

/--
  The record agrees with the figures the caller supplied. The months of service count unless they are only the
  default beside a recorded balance. Days used count only without one, as validation does not accept both.
  Entries are not checked month by month, so this covers every real record and some that could not occur.
-/
def SicknessInput.ConsistentRecord (inp : SicknessInput) (es : List RecordEntry) : Prop :=
  recordValid es ∧
    (inp.monthsSupplied = true ∨ inp.accumulatedPaidSicknessDaysOverride = none →
      recordAccrued es = grossAccruedSicknessDays inp.completedContinuousMonths) ∧
    (inp.accumulatedPaidSicknessDaysOverride = none → recordUsed es = inp.priorUsedPaidSicknessDays) ∧
    (∀ t, inp.accumulatedPaidSicknessDaysOverride = some t →
      (recordBalance es).cat1 + (recordBalance es).cat2 = t) ∧
    (∀ c, inp.category1SicknessDaysOverride = some c → (recordBalance es).cat1 = c)

private theorem record_invariant (es : List RecordEntry) (h : recordValid es) :
    let b := recordBalance es
    b.cat1 ≤ 36 ∧ b.cat2 ≤ 84 ∧ b.cat1 + b.cat2 + recordUsed es ≤ recordAccrued es ∧
      min 120 (recordAccrued es) ≤ b.cat1 + b.cat2 + recordUsed es ∧
      b.cat2 ≤ recordAccrued es - 36 ∧
      (recordUsed es = 0 → b.cat1 = min 36 (recordAccrued es)) := by
  induction es with
  | nil => simp [recordBalance, recordUsed, recordAccrued]
  | cons e older ih =>
    cases e with
    | accrued d =>
      have i := ih h
      simp only [recordBalance, recordUsed, recordAccrued, category1MaxDays, category2MaxDays] at i ⊢
      omega
    | used d =>
      have i := ih h.2
      have hd := h.1
      simp only [recordBalance, recordUsed, recordAccrued] at i ⊢
      omega

/--
  The balances reported are right for every s.37 record that agrees with the figures supplied, unless the
  evaluator says it needs the record. When it does, the total reported is an upper bound, and the true balance
  is short of it by at most the days already used.
-/
theorem sickness_balance_matches_every_consistent_s37_record (inp : SicknessInput)
    (es : List RecordEntry) (h : inp.ConsistentRecord es) :
    let r := evalSickness inp
    let b := recordBalance es
    b.cat1 + b.cat2 ≤ r.availableSicknessBalance ∧
      r.availableSicknessBalance ≤ b.cat1 + b.cat2 + recordUsed es ∧
      (inp.balanceNeedsRecord = false → r.availableSicknessBalance = b.cat1 + b.cat2) ∧
      (inp.balanceNeedsRecord = false → inp.splitNeedsRecord = false →
        r.cat1BalanceDays = b.cat1 ∧ r.cat2BalanceDays = b.cat2) := by
  obtain ⟨hValid, hAccrued, hUsed, hTotal, hCat1⟩ := h
  have i := record_invariant es hValid
  have hA : (evalSickness inp).availableSicknessBalance = inp.availableBalance := rfl
  have h1 : (evalSickness inp).cat1BalanceDays = inp.category1Balance := rfl
  have h2 : (evalSickness inp).cat2BalanceDays = inp.availableBalance - inp.category1Balance := rfl
  simp only [hA, h1, h2]
  generalize recordBalance es = b at *
  generalize recordUsed es = u at *
  generalize recordAccrued es = a at *
  unfold SicknessInput.category1Balance SicknessInput.balanceNeedsRecord SicknessInput.splitNeedsRecord
    SicknessInput.someDaysUsed SicknessInput.category2Room SicknessInput.availableBalance category1MaxDays
    category2MaxDays totalAccumulationCapDays
  generalize grossAccruedSicknessDays inp.completedContinuousMonths = g at *
  cases hT : inp.accumulatedPaidSicknessDaysOverride with
  | none =>
    have q := hUsed hT
    have ha := hAccrued (Or.inr hT)
    cases hC : inp.category1SicknessDaysOverride with
    | none =>
      simp only [Option.getD, Bool.and_eq_false_iff, decide_eq_false_iff_not]
      omega
    | some c =>
      have k := hCat1 c hC
      simp only [Option.getD, Bool.and_eq_false_iff, decide_eq_false_iff_not]
      omega
  | some t =>
    have q := hTotal t hT
    have ht : min 120 t = t := by omega
    cases hC : inp.category1SicknessDaysOverride with
    | none =>
      cases hM : inp.monthsSupplied with
      | true =>
        have ha := hAccrued (Or.inl hM)
        simp only [ht, Option.getD, Option.isNone, Bool.true_and, decide_eq_false_iff_not, ite_true]
        omega
      | false =>
        simp only [ht, Option.getD, Option.isNone, Bool.true_and, decide_eq_false_iff_not,
          Bool.false_eq_true, ite_false]
        omega
    | some c =>
      have k := hCat1 c hC
      simp only [ht, Option.getD]
      omega

/--
  Validation never turns away a real record: if some s.37 record agrees with the figures, and the days used are
  not supplied beside a recorded balance, the figures pass the record check.
-/
theorem sickness_record_check_accepts_every_consistent_record (inp : SicknessInput)
    (es : List RecordEntry) (h : inp.ConsistentRecord es)
    (hForm : inp.accumulatedPaidSicknessDaysOverride = none ∨ inp.priorUsedPaidSicknessDays = 0) :
    validateSicknessRecord inp = .ok () := by
  obtain ⟨hValid, hAccrued, hUsed, hTotal, hCat1⟩ := h
  have i := record_invariant es hValid
  generalize recordBalance es = b at *
  generalize recordUsed es = u at *
  generalize recordAccrued es = a at *
  unfold validateSicknessRecord category1MaxDays
  generalize grossAccruedSicknessDays inp.completedContinuousMonths = g at *
  cases hT : inp.accumulatedPaidSicknessDaysOverride with
  | none =>
    have q := hUsed hT
    have ha := hAccrued (Or.inr hT)
    have hn : ¬ g < inp.priorUsedPaidSicknessDays := by omega
    simp [hn]
  | some t =>
    have hu : inp.priorUsedPaidSicknessDays = 0 := by
      rcases hForm with h | h
      · rw [hT] at h; cases h
      · exact h
    have q := hTotal t hT
    cases hM : inp.monthsSupplied with
    | false => simp [hu]
    | true =>
      have ha := hAccrued (Or.inl hM)
      have hn : ¬ g < t := by omega
      cases hC : inp.category1SicknessDaysOverride with
      | none => simp [hu, hn]
      | some c =>
        have k := hCat1 c hC
        have hc : ¬ g - 36 < t - c := by omega
        simp [hu, hn, hc]

/--
  Examples of why totals can leave a doubt. After 37 months with 4 days used, the balance is 116 if they were used
  after the last month accrued and 120 if they were used at the start of month 37 (kernel-checked). After 16
  months with 4 days used, the split is 32 + 4 or 36 + 0.
-/
theorem sickness_same_totals_can_give_different_balances :
    let months (n d : Nat) := List.replicate n (RecordEntry.accrued d)
    let late37 := RecordEntry.used 4 :: (months 25 4 ++ months 12 2)
    let early37 := months 1 4 ++ RecordEntry.used 4 :: (months 24 4 ++ months 12 2)
    let late16 := RecordEntry.used 4 :: (months 4 4 ++ months 12 2)
    let early16 := months 4 4 ++ RecordEntry.used 4 :: months 12 2
    recordAccrued late37 = 124 ∧ recordAccrued early37 = 124 ∧
      recordUsed late37 = 4 ∧ recordUsed early37 = 4 ∧
      recordBalance late37 = { cat1 := 32, cat2 := 84 } ∧
      recordBalance early37 = { cat1 := 36, cat2 := 84 } ∧
      recordAccrued late16 = 40 ∧ recordAccrued early16 = 40 ∧
      recordUsed late16 = 4 ∧ recordUsed early16 = 4 ∧
      recordBalance late16 = { cat1 := 32, cat2 := 4 } ∧
      recordBalance early16 = { cat1 := 36, cat2 := 0 } := by
  decide

/--
  Theorem 5 (4/5ths ADW pay: monotone in days, never below the day-by-day sum, at most full ADW):
  pay for `d` days is non-decreasing in `d`, one day of pay equals the daily 4/5ths ADW, the
  single-division pay for `d` days is never less than `d` times the truncated daily rate, and it
  never exceeds `d` days of full (5/5ths) average daily wage.
-/
theorem four_fifths_pay_monotone_exact_and_le_full_adw (a : AdwInput) (d1 d2 d : Nat) :
    (d1 ≤ d2 → a.fourFifthsPayForDays d1 ≤ a.fourFifthsPayForDays d2) ∧
      a.fourFifthsPayForDays 1 = a.dailyFourFifthsAdwCents ∧
      d * a.dailyFourFifthsAdwCents ≤ a.fourFifthsPayForDays d ∧
      a.fourFifthsPayForDays d ≤ (a.countedWagesCents * d) / a.countedDays := by
  unfold AdwInput.fourFifthsPayForDays AdwInput.dailyFourFifthsAdwCents
    dailyPayFractionNumerator dailyPayFractionDenominator
  refine ⟨?_, by rw [Nat.mul_one], ?_, ?_⟩
  · intro h
    exact Nat.div_le_div_right (Nat.mul_le_mul_left _ h)
  · rcases Nat.eq_zero_or_pos a.countedDays with h0 | hpos
    · simp [h0]
    · have hden : 0 < a.countedDays * 5 := by omega
      rw [Nat.le_div_iff_mul_le hden]
      have hq := Nat.div_mul_le_self (a.countedWagesCents * 4) (a.countedDays * 5)
      calc d * (a.countedWagesCents * 4 / (a.countedDays * 5)) * (a.countedDays * 5)
          = d * (a.countedWagesCents * 4 / (a.countedDays * 5) * (a.countedDays * 5)) := by
            rw [Nat.mul_assoc]
        _ ≤ d * (a.countedWagesCents * 4) := Nat.mul_le_mul_left _ hq
        _ = a.countedWagesCents * 4 * d := by rw [Nat.mul_comm]
  · rcases Nat.eq_zero_or_pos a.countedDays with h0 | hpos
    · simp [h0]
    · rw [Nat.le_div_iff_mul_le hpos]
      have hq := Nat.div_mul_le_self (a.countedWagesCents * 4 * d) (a.countedDays * 5)
      generalize a.countedWagesCents * 4 * d / (a.countedDays * 5) = q at hq
      have hx : a.countedWagesCents * 4 * d = 4 * (a.countedWagesCents * d) := by
        rw [Nat.mul_right_comm, Nat.mul_comm]
      have hy : q * (a.countedDays * 5) = 5 * (q * a.countedDays) := by
        rw [← Nat.mul_assoc, Nat.mul_comm]
      rw [hx, hy] at hq
      omega

/--
  Theorem 6 (Python Tier 2 sickness worked vectors, kernel-checked):
  the three clean-room sickness vectors in `vectors/suites/cap57_sickness_maternity_paternity.json`
  (3 non-pregnancy days below the gate, 2 pregnancy-checkup days, and a 6-day claim with excluded
  wages, excluded days and 4 previously used days) evaluate to the same receipt fields.
-/
theorem sickness_python_tier2_vectors_kernel_checked :
    let v2a : SicknessInput := {
      adw := { totalWages12mCents := 36500000 }
      completedContinuousMonths := 18
      leaveDaysRequested := some 3
    }
    let v2b : SicknessInput := {
      adw := { totalWages12mCents := 36500000 }
      completedContinuousMonths := 18
      leaveDaysRequested := some 2
      isPregnancyRelatedSickness := true
    }
    let v3 : SicknessInput := {
      adw := { totalWages12mCents := 34100000, excludedWages12mCents := 600000,
               excludedDays12m := 30 }
      completedContinuousMonths := 10
      priorUsedPaidSicknessDays := 4
      leaveDaysRequested := some 6
    }
    let r2a := evalSickness v2a
    let r2b := evalSickness v2b
    let r3 := evalSickness v3
    (r2a.averageDailyWageCents = 100000 ∧ r2a.dailyFourFifthsAdwCents = 80000 ∧
      r2a.grossAccruedSicknessDays = 48 ∧ r2a.availableSicknessBalance = 48 ∧
      r2a.cat1BalanceDays = 36 ∧ r2a.cat2BalanceDays = 12 ∧
      r2a.fourDayGateSatisfied = false ∧ r2a.paidDays = 0 ∧
      r2a.remainingSicknessBalanceDays = 48 ∧ r2a.totalStatutoryPayCents = 0) ∧
    (r2b.fourDayGateSatisfied = true ∧ r2b.paidDays = 2 ∧
      r2b.remainingSicknessBalanceDays = 46 ∧ r2b.totalStatutoryPayCents = 160000) ∧
    (r3.availableSicknessBalance = 16 ∧ r3.paidDays = 6 ∧
      r3.remainingSicknessBalanceDays = 10 ∧ r3.totalStatutoryPayCents = 480000) := by
  decide

/-! ### Cap. 57 Part III maternity leave pay -/

/-- Continuous weeks of service required for statutory maternity and paternity leave pay. -/
def paidServiceGateWeeks : Nat := 40

/-- 40-week continuous-service gate for statutory maternity and paternity leave pay. -/
def serviceGateSatisfied (continuousEmploymentWeeks : Nat) : Bool :=
  decide (continuousEmploymentWeeks ≥ paidServiceGateWeeks)

/-- Calendar days in one statutory week. -/
def daysPerWeek : Nat := 7

/-- Employment (Amendment) Ordinance 2020 14-week maternity leave cutoff: 11 December 2020. -/
def maternity14WeekCutoff : YMD :=
  { year := 2020, month := 12, day := 11 }

/-- Statutory maternity leave days on or after 11 December 2020 (14 weeks). -/
def maternityTotalDaysPost20201211 : Nat := 98

/-- Statutory maternity leave days before 11 December 2020 (10 weeks). -/
def maternityTotalDaysPre20201211 : Nat := 70

/-- Days of weeks 1 to 10, paid at uncapped 4/5ths ADW and borne by the employer. -/
def maternityWeeks1To10Days : Nat := 70

/-- Weeks 11 to 14 maternity leave pay ceiling: HK$80,000 (reimbursable under the RMLP Scheme). -/
def maternityWeeks11To14CapCents : Cents := hkd 80000

/-- Statutory maternity leave schedule regime selected by the actual date of confinement. -/
inductive MaternityRegime where
  /-- Confinement before 11 December 2020: 10 weeks, no weeks 11 to 14. -/
  | pre20201211TenWeeks
  /-- Confinement on or after 11 December 2020: 14 weeks, weeks 11 to 14 capped. -/
  | post20201211FourteenWeeks
  deriving Repr, DecidableEq

/-- Receipt label of a maternity regime (the `schedule_regime` field of the Python plugin). -/
def MaternityRegime.label : MaternityRegime → String
  | .pre20201211TenWeeks => "pre_2020-12-11_10_weeks"
  | .post20201211FourteenWeeks => "post_2020-12-11_14_weeks"

/-- Statutory maternity leave days of a regime. -/
def MaternityRegime.totalDays : MaternityRegime → Nat
  | .pre20201211TenWeeks => maternityTotalDaysPre20201211
  | .post20201211FourteenWeeks => maternityTotalDaysPost20201211

/-- Weeks 11 to 14 pay ceiling of a regime (the 10-week regime has no weeks 11 to 14). -/
def MaternityRegime.weeks11To14CapCents : MaternityRegime → Cents
  | .pre20201211TenWeeks => 0
  | .post20201211FourteenWeeks => maternityWeeks11To14CapCents

/-- Whether a confinement on `confinement` falls under the 14-week regime. -/
def isMaternity14WeekRegime (confinement : YMD) : Bool :=
  YMD.le maternity14WeekCutoff confinement

/-- Route a date of confinement to its statutory schedule regime. -/
def maternityRegimeFor (confinement : YMD) : MaternityRegime :=
  if isMaternity14WeekRegime confinement then .post20201211FourteenWeeks else .pre20201211TenWeeks

/--
  Inputs of the maternity branch of `hk_sickness_parental_leave_eval`
  (`hasMedicalCertificate` is `has_medical_or_statutory_certificate`).
-/
structure MaternityInput where
  adw : AdwInput
  confinementDate : YMD
  hasContinuousContract : Bool := true
  continuousEmploymentWeeks : Nat := 52
  leaveDaysRequested : Option Nat := none
  hasMedicalCertificate : Bool := true
  deriving Repr, DecidableEq

/-- Statutory schedule regime of the leave. -/
def MaternityInput.regime (inp : MaternityInput) : MaternityRegime :=
  maternityRegimeFor inp.confinementDate

/-- Maternity leave days requested (defaults to the full statutory entitlement). -/
def MaternityInput.daysRequested (inp : MaternityInput) : Nat :=
  inp.leaveDaysRequested.getD inp.regime.totalDays

/-- Requested days within the statutory entitlement. -/
def MaternityInput.effectiveDays (inp : MaternityInput) : Nat :=
  min inp.daysRequested inp.regime.totalDays

/-- Continuous contract, certificate and 40-week service gate for statutory maternity leave pay. -/
def MaternityInput.paidLeaveEligible (inp : MaternityInput) : Bool :=
  inp.hasContinuousContract && inp.hasMedicalCertificate &&
    serviceGateSatisfied inp.continuousEmploymentWeeks

/-- Maternity leave days paid at 4/5ths ADW. -/
def MaternityInput.paidDays (inp : MaternityInput) : Nat :=
  if inp.paidLeaveEligible then inp.effectiveDays else 0

/-- Verified maternity leave pay verdict mirroring the Python receipt fields. -/
structure MaternityResult where
  scheduleRegime : MaternityRegime
  isFourteenWeekRegime : Bool
  countedWagesCents : Cents
  countedDays : Nat
  averageDailyWageCents : Cents
  dailyFourFifthsAdwCents : Cents
  statutoryMaxDays : Nat
  leaveDaysRequested : Nat
  service40wSatisfied : Bool
  paidLeaveEligible : Bool
  paidDays : Nat
  unpaidLeaveEntitlementDays : Nat
  weeks1To10Days : Nat
  weeks11To14Days : Nat
  weeks1To10PayCents : Cents
  weeks11To14UncappedCents : Cents
  weeks11To14CappedPayCents : Cents
  weeks11To14CapApplied : Bool
  totalStatutoryPayCents : Cents
  employerNetCostCents : Cents
  rmlpGovernmentReimbursementCents : Cents
  deriving Repr, DecidableEq

/-- Deterministic evaluator for the maternity branch of `eval_sickness_parental_leave`. -/
def evalMaternity (inp : MaternityInput) : MaternityResult :=
  let daysW1To10 := min inp.paidDays maternityWeeks1To10Days
  let daysW11To14 := inp.paidDays - maternityWeeks1To10Days
  let payW1To10 := inp.adw.fourFifthsPayForDays daysW1To10
  let uncappedW11To14 := inp.adw.fourFifthsPayForDays daysW11To14
  let cap := inp.regime.weeks11To14CapCents
  let cappedW11To14 := min uncappedW11To14 cap
  {
    scheduleRegime := inp.regime
    isFourteenWeekRegime := isMaternity14WeekRegime inp.confinementDate
    countedWagesCents := inp.adw.countedWagesCents
    countedDays := inp.adw.countedDays
    averageDailyWageCents := inp.adw.averageDailyWageCents
    dailyFourFifthsAdwCents := inp.adw.dailyFourFifthsAdwCents
    statutoryMaxDays := inp.regime.totalDays
    leaveDaysRequested := inp.daysRequested
    service40wSatisfied := serviceGateSatisfied inp.continuousEmploymentWeeks
    paidLeaveEligible := inp.paidLeaveEligible
    paidDays := inp.paidDays
    unpaidLeaveEntitlementDays :=
      if inp.paidLeaveEligible then 0
      else if inp.hasContinuousContract then inp.effectiveDays
      else 0
    weeks1To10Days := daysW1To10
    weeks11To14Days := daysW11To14
    weeks1To10PayCents := payW1To10
    weeks11To14UncappedCents := uncappedW11To14
    weeks11To14CappedPayCents := cappedW11To14
    weeks11To14CapApplied := decide (cap < uncappedW11To14)
    totalStatutoryPayCents := payW1To10 + cappedW11To14
    employerNetCostCents := payW1To10
    rmlpGovernmentReimbursementCents := cappedW11To14
  }

/-! ### Maternity theorems -/

private theorem fourFifthsPayForDays_zero (a : AdwInput) : a.fourFifthsPayForDays 0 = 0 := by
  simp [AdwInput.fourFifthsPayForDays]

/-- Splitting paid days into two blocks never pays more than one exact division over all days. -/
private theorem fourFifthsPayForDays_add_le (a : AdwInput) (d1 d2 : Nat) :
    a.fourFifthsPayForDays d1 + a.fourFifthsPayForDays d2 ≤ a.fourFifthsPayForDays (d1 + d2) := by
  unfold AdwInput.fourFifthsPayForDays
  rw [Nat.mul_add]
  exact Nat.div_add_div_le_add_div

/-- 4/5ths ADW pay is non-decreasing in the 12-month wages, other ADW inputs fixed. -/
private theorem fourFifthsPayForDays_mono_wages (a : AdwInput) (w1 w2 d : Nat) (h : w1 ≤ w2) :
    ({ a with totalWages12mCents := w1 } : AdwInput).fourFifthsPayForDays d ≤
      ({ a with totalWages12mCents := w2 } : AdwInput).fourFifthsPayForDays d := by
  unfold AdwInput.fourFifthsPayForDays AdwInput.countedWagesCents AdwInput.countedDays
  dsimp only
  apply Nat.div_le_div_right
  apply Nat.mul_le_mul_right
  apply Nat.mul_le_mul_right
  exact Nat.sub_le_sub_right h _

private theorem maternityRegimeFor_post {d : YMD} (h : maternity14WeekCutoff.toKey ≤ d.toKey) :
    maternityRegimeFor d = .post20201211FourteenWeeks ∧ isMaternity14WeekRegime d = true := by
  simp [maternityRegimeFor, isMaternity14WeekRegime, YMD.le, h]

private theorem maternityRegimeFor_pre {d : YMD} (h : d.toKey < maternity14WeekCutoff.toKey) :
    maternityRegimeFor d = .pre20201211TenWeeks ∧ isMaternity14WeekRegime d = false := by
  have hn : ¬ maternity14WeekCutoff.toKey ≤ d.toKey := by omega
  simp [maternityRegimeFor, isMaternity14WeekRegime, YMD.le, hn]

private theorem MaternityRegime.weeks1To10_le_totalDays (g : MaternityRegime) :
    maternityWeeks1To10Days ≤ g.totalDays ∧ g.totalDays ≤ maternityTotalDaysPost20201211 := by
  cases g <;> decide

private theorem MaternityInput.paidDays_le (inp : MaternityInput) :
    inp.paidDays ≤ inp.effectiveDays ∧ inp.effectiveDays ≤ inp.regime.totalDays := by
  unfold MaternityInput.paidDays MaternityInput.effectiveDays
  split <;> omega

/-- Weeks 1 to 10 days do not depend on the regime (both regimes grant at least 70 days). -/
private theorem MaternityInput.weeks1To10Days_eq (inp : MaternityInput) :
    min inp.paidDays maternityWeeks1To10Days =
      if inp.paidLeaveEligible then
        min (inp.leaveDaysRequested.getD maternityWeeks1To10Days) maternityWeeks1To10Days
      else 0 := by
  have hb := (MaternityRegime.weeks1To10_le_totalDays inp.regime).1
  unfold MaternityInput.paidDays MaternityInput.effectiveDays MaternityInput.daysRequested
  generalize inp.regime.totalDays = m at *
  cases inp.leaveDaysRequested <;> simp only [Option.getD] <;> split <;> omega

/--
  Theorem 7 (Cap. 57 Part III 14-week maternity leave from 11 December 2020, date routing):
  a confinement on or after 11 December 2020 is routed to the 14-week (98-day) schedule, with at
  most 98 paid days and at most 4 weeks (28 days) in the weeks 11 to 14 block; an
  earlier one is routed to the 10-week (70-day) schedule, where no weeks 11 to 14 pay, HK$80,000 cap
  flag or RMLP reimbursement can arise and the total equals the weeks 1 to 10 pay.
-/
theorem maternity_14_week_regime_cutoff_2020_12_11 (inp : MaternityInput) :
    let r := evalMaternity inp
    (maternity14WeekCutoff.toKey ≤ inp.confinementDate.toKey →
        r.scheduleRegime = .post20201211FourteenWeeks ∧ r.isFourteenWeekRegime = true ∧
          r.statutoryMaxDays = 14 * daysPerWeek ∧ r.paidDays ≤ 14 * daysPerWeek ∧
          r.weeks11To14Days ≤ 4 * daysPerWeek) ∧
      (inp.confinementDate.toKey < maternity14WeekCutoff.toKey →
        r.scheduleRegime = .pre20201211TenWeeks ∧ r.isFourteenWeekRegime = false ∧
          r.statutoryMaxDays = 10 * daysPerWeek ∧ r.paidDays ≤ 10 * daysPerWeek ∧
          r.weeks11To14Days = 0 ∧ r.weeks11To14UncappedCents = 0 ∧
          r.weeks11To14CappedPayCents = 0 ∧ r.weeks11To14CapApplied = false ∧
          r.rmlpGovernmentReimbursementCents = 0 ∧
          r.totalStatutoryPayCents = r.weeks1To10PayCents) := by
  have hp := MaternityInput.paidDays_le inp
  dsimp only [evalMaternity]
  refine ⟨fun h => ?_, fun h => ?_⟩
  · obtain ⟨h1, h2⟩ := maternityRegimeFor_post h
    have hg : inp.regime = .post20201211FourteenWeeks := h1
    rw [hg] at hp
    simp only [MaternityRegime.totalDays, maternityTotalDaysPost20201211] at hp
    simp only [hg, h2, MaternityRegime.totalDays, maternityTotalDaysPost20201211,
      maternityWeeks1To10Days, daysPerWeek]
    refine ⟨?_, ?_, ?_, ?_, ?_⟩ <;> first | omega | trivial
  · obtain ⟨h1, h2⟩ := maternityRegimeFor_pre h
    have hg : inp.regime = .pre20201211TenWeeks := h1
    rw [hg] at hp
    simp only [MaternityRegime.totalDays, maternityTotalDaysPre20201211] at hp
    have hz : inp.paidDays - maternityWeeks1To10Days = 0 := by
      unfold maternityWeeks1To10Days; omega
    simp only [hg, h2, hz, fourFifthsPayForDays_zero, MaternityRegime.totalDays,
      MaternityRegime.weeks11To14CapCents, maternityTotalDaysPre20201211, daysPerWeek,
      Nat.min_self, Nat.lt_irrefl, decide_false, Nat.add_zero]
    refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩ <;> first | omega | trivial

/--
  Theorem 8 (weeks 11 to 14 HK$80,000 cap and RMLP reimbursement):
  the weeks 11 to 14 pay never exceeds HK$80,000 nor its uncapped 4/5ths ADW amount; the cap flag
  is raised exactly when the uncapped amount exceeds HK$80,000, in which case the capped pay is
  exactly HK$80,000 and otherwise the uncapped amount is paid in full; the RMLP reimbursement, if the
  employer's claim is approved, equals the capped weeks 11 to 14 pay (so at most HK$80,000); and the total
  statutory pay never exceeds the weeks 1 to 10 pay plus HK$80,000.
-/
theorem maternity_weeks_11_to_14_capped_at_80k_and_rmlp_reimbursed (inp : MaternityInput) :
    let r := evalMaternity inp
    r.weeks11To14CappedPayCents ≤ maternityWeeks11To14CapCents ∧
      r.weeks11To14CappedPayCents ≤ r.weeks11To14UncappedCents ∧
      (r.weeks11To14CapApplied = true ↔
        maternityWeeks11To14CapCents < r.weeks11To14UncappedCents) ∧
      (r.weeks11To14CapApplied = false →
        r.weeks11To14CappedPayCents = r.weeks11To14UncappedCents) ∧
      (r.weeks11To14CapApplied = true →
        r.weeks11To14CappedPayCents = maternityWeeks11To14CapCents) ∧
      r.rmlpGovernmentReimbursementCents = r.weeks11To14CappedPayCents ∧
      r.rmlpGovernmentReimbursementCents ≤ maternityWeeks11To14CapCents ∧
      r.totalStatutoryPayCents ≤ r.weeks1To10PayCents + maternityWeeks11To14CapCents := by
  have hp := MaternityInput.paidDays_le inp
  dsimp only [evalMaternity]
  cases hg : inp.regime with
  | pre20201211TenWeeks =>
    rw [hg] at hp
    simp only [MaternityRegime.totalDays, maternityTotalDaysPre20201211] at hp
    have hz : inp.paidDays - maternityWeeks1To10Days = 0 := by
      unfold maternityWeeks1To10Days; omega
    simp only [hz, fourFifthsPayForDays_zero, MaternityRegime.weeks11To14CapCents,
      maternityWeeks11To14CapCents, hkd]
    unfold Cents at *
    simp
  | post20201211FourteenWeeks =>
    simp only [MaternityRegime.weeks11To14CapCents]
    generalize inp.adw.fourFifthsPayForDays (inp.paidDays - maternityWeeks1To10Days) = u
    generalize inp.adw.fourFifthsPayForDays (min inp.paidDays maternityWeeks1To10Days) = w
    unfold Cents at *
    refine ⟨by omega, by omega, ?_, ?_, ?_, by first | rfl | trivial, by omega, by omega⟩
    · exact ⟨of_decide_eq_true, decide_eq_true⟩
    · intro h
      have h' := of_decide_eq_false h
      unfold Cents at *
      omega
    · intro h
      have h' := of_decide_eq_true h
      unfold Cents at *
      omega

/--
  Theorem 9 (weeks 1 to 10 uncapped at 4/5ths ADW, cap isolation and pay split conservation):
  the paid days split into a weeks 1 to 10 block of at most 70 days and a weeks 11 to 14 block of
  at most 28 days that only starts once all 70 weeks 1 to 10 days are paid; the weeks 1 to 10 pay
  is the exact uncapped 4/5ths ADW pay for its days and is the employer's whole net cost once an
  RMLP claim is approved; employer
  net cost plus RMLP reimbursement equals the total statutory pay; and the split total never
  exceeds the single-division 4/5ths ADW pay for all paid days.
-/
theorem maternity_weeks_1_to_10_uncapped_and_pay_split_conserved (inp : MaternityInput) :
    let r := evalMaternity inp
    r.weeks1To10Days + r.weeks11To14Days = r.paidDays ∧
      r.weeks1To10Days ≤ 10 * daysPerWeek ∧
      r.weeks11To14Days ≤ 4 * daysPerWeek ∧
      (0 < r.weeks11To14Days → r.weeks1To10Days = 10 * daysPerWeek) ∧
      r.weeks1To10PayCents = inp.adw.fourFifthsPayForDays r.weeks1To10Days ∧
      r.weeks11To14UncappedCents = inp.adw.fourFifthsPayForDays r.weeks11To14Days ∧
      r.employerNetCostCents = r.weeks1To10PayCents ∧
      r.totalStatutoryPayCents = r.employerNetCostCents + r.rmlpGovernmentReimbursementCents ∧
      r.totalStatutoryPayCents ≤ inp.adw.fourFifthsPayForDays r.paidDays := by
  have hp := MaternityInput.paidDays_le inp
  have hb := (MaternityRegime.weeks1To10_le_totalDays inp.regime).2
  dsimp only [evalMaternity]
  unfold maternityTotalDaysPost20201211 at hb
  unfold maternityWeeks1To10Days daysPerWeek
  refine ⟨by omega, by omega, by omega, fun _ => by omega, rfl, rfl, rfl, rfl, ?_⟩
  have hsplit := fourFifthsPayForDays_add_le inp.adw (min inp.paidDays 70) (inp.paidDays - 70)
  have hsum : min inp.paidDays 70 + (inp.paidDays - 70) = inp.paidDays := by omega
  rw [hsum] at hsplit
  have hmin := Nat.min_le_left (inp.adw.fourFifthsPayForDays (inp.paidDays - 70))
    inp.regime.weeks11To14CapCents
  exact Nat.le_trans (Nat.add_le_add_left hmin _) hsplit

/--
  Theorem 10 (the 2020 amendment leaves weeks 1 to 10 and the employer's cost unchanged):
  moving the date of confinement across the 11 December 2020 cutoff (or anywhere else)
  never changes paid-leave eligibility, the weeks 1 to 10 days and pay, or the employer's net
  cost; and the 14-week total exceeds the 10-week total for the same leave by exactly the RMLP
  reimbursement, so the extra 4 weeks cost the employer nothing once its claim is approved.
-/
theorem maternity_2020_amendment_keeps_weeks_1_to_10_and_employer_cost (inp : MaternityInput)
    (d : YMD) :
    let r := evalMaternity inp
    let r' := evalMaternity { inp with confinementDate := d }
    r.paidLeaveEligible = r'.paidLeaveEligible ∧
      r.weeks1To10Days = r'.weeks1To10Days ∧
      r.weeks1To10PayCents = r'.weeks1To10PayCents ∧
      r.employerNetCostCents = r'.employerNetCostCents ∧
      (maternity14WeekCutoff.toKey ≤ inp.confinementDate.toKey →
        d.toKey < maternity14WeekCutoff.toKey →
        r.totalStatutoryPayCents =
          r'.totalStatutoryPayCents + r.rmlpGovernmentReimbursementCents) := by
  have hw : min inp.paidDays maternityWeeks1To10Days =
      min ({ inp with confinementDate := d } : MaternityInput).paidDays
        maternityWeeks1To10Days := by
    rw [MaternityInput.weeks1To10Days_eq, MaternityInput.weeks1To10Days_eq]
    rfl
  dsimp only [evalMaternity]
  refine ⟨rfl, hw, by rw [hw], by rw [hw], fun _ h2 => ?_⟩
  have hg' : ({ inp with confinementDate := d } : MaternityInput).regime =
      .pre20201211TenWeeks := (maternityRegimeFor_pre h2).1
  have hp' := MaternityInput.paidDays_le { inp with confinementDate := d }
  rw [hg'] at hp'
  simp only [MaternityRegime.totalDays, maternityTotalDaysPre20201211] at hp'
  have hz : ({ inp with confinementDate := d } : MaternityInput).paidDays -
      maternityWeeks1To10Days = 0 := by
    unfold maternityWeeks1To10Days; omega
  rw [hz, hg', fourFifthsPayForDays_zero, hw]
  simp [MaternityRegime.weeks11To14CapCents]

/--
  Theorem 11 (40-week continuous-service gate and preserved unpaid maternity leave):
  the service flag is exactly `40 ≤ continuousEmploymentWeeks`; any paid day requires 40 weeks of
  service, a continuous contract and a certificate; with fewer than 40 weeks nothing is paid
  (no employer cost, no RMLP reimbursement); under a continuous contract paid plus unpaid leave
  days always equal the requested days within the statutory entitlement, and without one no
  statutory leave day (paid or unpaid) arises; and an eligible employee is paid for every such day
  with no unpaid days.
-/
theorem maternity_40_week_service_gate_and_unpaid_leave_entitlement (inp : MaternityInput) :
    let r := evalMaternity inp
    r.service40wSatisfied = decide (40 ≤ inp.continuousEmploymentWeeks) ∧
      (0 < r.paidDays → 40 ≤ inp.continuousEmploymentWeeks ∧
        inp.hasContinuousContract = true ∧ inp.hasMedicalCertificate = true) ∧
      (inp.continuousEmploymentWeeks < 40 →
        r.paidLeaveEligible = false ∧ r.paidDays = 0 ∧ r.totalStatutoryPayCents = 0 ∧
          r.employerNetCostCents = 0 ∧ r.rmlpGovernmentReimbursementCents = 0) ∧
      (inp.hasContinuousContract = true →
        r.paidDays + r.unpaidLeaveEntitlementDays = min r.leaveDaysRequested r.statutoryMaxDays) ∧
      (inp.hasContinuousContract = false →
        r.paidDays = 0 ∧ r.unpaidLeaveEntitlementDays = 0) ∧
      (inp.hasContinuousContract = true → inp.hasMedicalCertificate = true →
        40 ≤ inp.continuousEmploymentWeeks →
        r.paidLeaveEligible = true ∧ r.paidDays = min r.leaveDaysRequested r.statutoryMaxDays ∧
          r.unpaidLeaveEntitlementDays = 0) := by
  have hElig : inp.paidLeaveEligible = true ↔ inp.hasContinuousContract = true ∧
      inp.hasMedicalCertificate = true ∧ 40 ≤ inp.continuousEmploymentWeeks := by
    simp [MaternityInput.paidLeaveEligible, serviceGateSatisfied, paidServiceGateWeeks,
      Bool.and_eq_true, and_assoc]
  have hPaid : inp.paidDays = if inp.paidLeaveEligible then inp.effectiveDays else 0 := rfl
  dsimp only [evalMaternity]
  refine ⟨by simp [serviceGateSatisfied, paidServiceGateWeeks], ?_, ?_, ?_, ?_, ?_⟩
  · intro h
    cases he : inp.paidLeaveEligible
    · simp [hPaid, he] at h
    · exact ⟨(hElig.mp he).2.2, (hElig.mp he).1, (hElig.mp he).2.1⟩
  · intro hw
    have he : inp.paidLeaveEligible = false := by
      cases he : inp.paidLeaveEligible
      · rfl
      · have := (hElig.mp he).2.2; omega
    have h0 : inp.paidDays = 0 := by simp [hPaid, he]
    simp [he, h0, fourFifthsPayForDays_zero]
  · intro hc
    cases he : inp.paidLeaveEligible <;> simp [hPaid, he, hc, MaternityInput.effectiveDays]
  · intro hc
    have he : inp.paidLeaveEligible = false := by
      cases he : inp.paidLeaveEligible
      · rfl
      · have := (hElig.mp he).1; simp [hc] at this
    simp [hPaid, he, hc]
  · intro hc hm hw
    have he : inp.paidLeaveEligible = true := hElig.mpr ⟨hc, hm, hw⟩
    simp [hPaid, he, MaternityInput.effectiveDays]

/--
  Theorem 12 (maternity leave pay monotone in wages and in days requested):
  with all other inputs fixed, higher 12-month wages never lower the weeks 1 to 10 pay, the RMLP
  reimbursement or the total statutory maternity pay; and requesting more leave days never lowers
  the paid days, the weeks 1 to 10 pay, the RMLP reimbursement or the total statutory pay.
-/
theorem maternity_pay_monotone_in_wages_and_days_requested (inp : MaternityInput)
    (w1 w2 n1 n2 : Nat) :
    (w1 ≤ w2 →
      let r1 := evalMaternity { inp with adw := { inp.adw with totalWages12mCents := w1 } }
      let r2 := evalMaternity { inp with adw := { inp.adw with totalWages12mCents := w2 } }
      r1.weeks1To10PayCents ≤ r2.weeks1To10PayCents ∧
        r1.rmlpGovernmentReimbursementCents ≤ r2.rmlpGovernmentReimbursementCents ∧
        r1.totalStatutoryPayCents ≤ r2.totalStatutoryPayCents) ∧
    (n1 ≤ n2 →
      let r1 := evalMaternity { inp with leaveDaysRequested := some n1 }
      let r2 := evalMaternity { inp with leaveDaysRequested := some n2 }
      r1.paidDays ≤ r2.paidDays ∧
        r1.weeks1To10PayCents ≤ r2.weeks1To10PayCents ∧
        r1.rmlpGovernmentReimbursementCents ≤ r2.rmlpGovernmentReimbursementCents ∧
        r1.totalStatutoryPayCents ≤ r2.totalStatutoryPayCents) := by
  refine ⟨fun hw => ?_, fun hn => ?_⟩
  · have hA := fourFifthsPayForDays_mono_wages inp.adw w1 w2
      (min inp.paidDays maternityWeeks1To10Days) hw
    have hB := fourFifthsPayForDays_mono_wages inp.adw w1 w2
      (inp.paidDays - maternityWeeks1To10Days) hw
    have hP : ∀ x : AdwInput, ({ inp with adw := x } : MaternityInput).paidDays = inp.paidDays :=
      fun _ => rfl
    have hR : ∀ x : AdwInput, ({ inp with adw := x } : MaternityInput).regime = inp.regime :=
      fun _ => rfl
    dsimp only [evalMaternity]
    simp only [hP, hR]
    unfold Cents at *
    omega
  · have hD : ∀ n : Nat, ({ inp with leaveDaysRequested := some n } : MaternityInput).paidDays =
        if inp.paidLeaveEligible then min n inp.regime.totalDays else 0 := fun _ => rfl
    have hR : ∀ o : Option Nat,
        ({ inp with leaveDaysRequested := o } : MaternityInput).regime = inp.regime := fun _ => rfl
    have hMono := fun x y (h : x ≤ y) =>
      (four_fifths_pay_monotone_exact_and_le_full_adw inp.adw x y 0).1 h
    dsimp only [evalMaternity]
    simp only [hD, hR]
    have hle : (if inp.paidLeaveEligible = true then min n1 inp.regime.totalDays else 0) ≤
        (if inp.paidLeaveEligible = true then min n2 inp.regime.totalDays else 0) := by
      split <;> omega
    generalize (if inp.paidLeaveEligible = true then min n1 inp.regime.totalDays else 0) = p1
      at hle ⊢
    generalize (if inp.paidLeaveEligible = true then min n2 inp.regime.totalDays else 0) = p2
      at hle ⊢
    have hA := hMono (min p1 maternityWeeks1To10Days) (min p2 maternityWeeks1To10Days) (by omega)
    have hB := hMono (p1 - maternityWeeks1To10Days) (p2 - maternityWeeks1To10Days) (by omega)
    unfold Cents at *
    exact ⟨hle, hA, by omega, by omega⟩

/--
  Theorem 13 (Python Tier 2 maternity worked vectors and boundary probes, kernel-checked):
  the clean-room maternity vectors in `vectors/suites/cap57_sickness_maternity_paternity.json`
  (a HK$1.8M earner on 14-week leave hitting the HK$80,000 weeks 11 to 14 cap, and 39 weeks of
  service leaving 98 unpaid days), the 39-week versus 40-week service probes, the 2020-12-10
  versus 2020-12-11 regime probes and the HK$79,999.99 / HK$80,000 / HK$80,000.01 cap cliff
  probes of the Python boundary suite evaluate to the same receipt fields.
-/
theorem maternity_python_tier2_vectors_kernel_checked :
    let v1 : MaternityInput := {
      adw := { totalWages12mCents := 180000000 }
      confinementDate := { year := 2026, month := 5, day := 1 }
      continuousEmploymentWeeks := 104
    }
    let v4 : MaternityInput := {
      adw := { totalWages12mCents := 48000000 }
      confinementDate := { year := 2026, month := 9, day := 1 }
      continuousEmploymentWeeks := 39
    }
    let m40 : MaternityInput := {
      adw := { totalWages12mCents := 36500000 }
      confinementDate := { year := 2026, month := 4, day := 1 }
      continuousEmploymentWeeks := 40
    }
    let m39NoCc : MaternityInput := { m40 with
      continuousEmploymentWeeks := 39, hasContinuousContract := false }
    let pre : MaternityInput := {
      adw := { totalWages12mCents := 180000000 }
      confinementDate := { year := 2020, month := 12, day := 10 }
    }
    let post : MaternityInput := { pre with
      confinementDate := { year := 2020, month := 12, day := 11 } }
    let cliff (w : Nat) : MaternityResult := evalMaternity {
      adw := { totalWages12mCents := w }
      confinementDate := { year := 2026, month := 5, day := 1 }
    }
    let r1 := evalMaternity v1
    let r4 := evalMaternity v4
    let r40 := evalMaternity m40
    let r39 := evalMaternity { m40 with continuousEmploymentWeeks := 39 }
    let r39NoCc := evalMaternity m39NoCc
    let rPre := evalMaternity pre
    let rPost := evalMaternity post
    let c1 := cliff 130357127
    let c2 := cliff 130357143
    let c3 := cliff 130357160
    (r1.scheduleRegime = .post20201211FourteenWeeks ∧
      r1.averageDailyWageCents = 493150 ∧ r1.dailyFourFifthsAdwCents = 394520 ∧
      r1.isFourteenWeekRegime = true ∧ r1.service40wSatisfied = true ∧
      r1.paidLeaveEligible = true ∧ r1.paidDays = 98 ∧ r1.unpaidLeaveEntitlementDays = 0 ∧
      r1.weeks1To10Days = 70 ∧ r1.weeks11To14Days = 28 ∧
      r1.weeks1To10PayCents = 27616438 ∧ r1.weeks11To14UncappedCents = 11046575 ∧
      r1.weeks11To14CappedPayCents = 8000000 ∧ r1.weeks11To14CapApplied = true ∧
      r1.totalStatutoryPayCents = 35616438 ∧ r1.employerNetCostCents = 27616438 ∧
      r1.rmlpGovernmentReimbursementCents = 8000000) ∧
    (r4.scheduleRegime = .post20201211FourteenWeeks ∧
      r4.service40wSatisfied = false ∧ r4.paidLeaveEligible = false ∧ r4.paidDays = 0 ∧
      r4.unpaidLeaveEntitlementDays = 98 ∧ r4.weeks1To10PayCents = 0 ∧
      r4.weeks11To14UncappedCents = 0 ∧ r4.weeks11To14CappedPayCents = 0 ∧
      r4.weeks11To14CapApplied = false ∧ r4.totalStatutoryPayCents = 0 ∧
      r4.employerNetCostCents = 0 ∧ r4.rmlpGovernmentReimbursementCents = 0) ∧
    (r40.service40wSatisfied = true ∧ r40.paidDays = 98 ∧ r40.unpaidLeaveEntitlementDays = 0 ∧
      r40.weeks1To10PayCents = 5600000 ∧ r40.weeks11To14CappedPayCents = 2240000 ∧
      r40.totalStatutoryPayCents = 7840000 ∧ r40.employerNetCostCents = 5600000 ∧
      r40.rmlpGovernmentReimbursementCents = 2240000) ∧
    (r39.service40wSatisfied = false ∧ r39.paidLeaveEligible = false ∧ r39.paidDays = 0 ∧
      r39.unpaidLeaveEntitlementDays = 98 ∧ r39.totalStatutoryPayCents = 0) ∧
    r39NoCc.unpaidLeaveEntitlementDays = 0 ∧
    (rPre.isFourteenWeekRegime = false ∧ rPre.scheduleRegime = .pre20201211TenWeeks ∧
      rPre.statutoryMaxDays = 70 ∧ rPre.paidDays = 70 ∧ rPre.weeks1To10PayCents = 27616438 ∧
      rPre.weeks11To14CappedPayCents = 0 ∧ rPre.rmlpGovernmentReimbursementCents = 0 ∧
      rPre.totalStatutoryPayCents = 27616438) ∧
    (rPost.isFourteenWeekRegime = true ∧ rPost.statutoryMaxDays = 98 ∧ rPost.paidDays = 98 ∧
      rPost.weeks1To10PayCents = 27616438 ∧ rPost.weeks11To14UncappedCents = 11046575 ∧
      rPost.weeks11To14CappedPayCents = 8000000 ∧ rPost.weeks11To14CapApplied = true ∧
      rPost.rmlpGovernmentReimbursementCents = 8000000 ∧
      rPost.employerNetCostCents = 27616438 ∧ rPost.totalStatutoryPayCents = 35616438) ∧
    (c1.weeks11To14UncappedCents = 7999999 ∧ c1.weeks11To14CappedPayCents = 7999999 ∧
      c1.weeks11To14CapApplied = false ∧
      c1.weeks1To10PayCents = 130357127 * 4 * 70 / (365 * 5) ∧
      c1.rmlpGovernmentReimbursementCents = 7999999) ∧
    (c2.weeks11To14UncappedCents = 8000000 ∧ c2.weeks11To14CappedPayCents = 8000000 ∧
      c2.weeks11To14CapApplied = false ∧
      c2.weeks1To10PayCents = 130357143 * 4 * 70 / (365 * 5) ∧
      c2.rmlpGovernmentReimbursementCents = 8000000) ∧
    (c3.weeks11To14UncappedCents = 8000001 ∧ c3.weeks11To14CappedPayCents = 8000000 ∧
      c3.weeks11To14CapApplied = true ∧
      c3.weeks1To10PayCents = 130357160 * 4 * 70 / (365 * 5) ∧
      c3.employerNetCostCents = c3.weeks1To10PayCents ∧
      c3.rmlpGovernmentReimbursementCents = 8000000 ∧
      c3.totalStatutoryPayCents = c3.weeks1To10PayCents + 8000000) := by
  dsimp only
  repeat' apply And.intro
  all_goals decide

/-! ### Cap. 57 Part IIIA paternity leave pay -/

/-- Statutory paternity leave under Cap. 57 Part IIIA commenced on 27 February 2015. -/
def paternityCommencementFloor : YMD :=
  { year := 2015, month := 2, day := 27 }

/-- Employment (Amendment) Ordinance 2018 5-day paternity leave cutoff: 18 January 2019. -/
def paternity5DayCutoff : YMD :=
  { year := 2019, month := 1, day := 18 }

/-- Statutory paternity leave days on or after 18 January 2019. -/
def paternityDaysPost20190118 : Nat := 5

/-- Statutory paternity leave days from 27 February 2015 to 17 January 2019. -/
def paternityDays20150227To20190117 : Nat := 3

/-- Statutory paternity leave schedule regime selected by the child's date of birth. -/
inductive PaternityRegime where
  /-- Birth from 27 February 2015 to 17 January 2019: 3 days. -/
  | from20150227ThreeDays
  /-- Birth on or after 18 January 2019: 5 days. -/
  | post20190118FiveDays
  deriving Repr, DecidableEq

/-- Receipt label of a paternity regime (the `schedule_regime` field of the Python plugin). -/
def PaternityRegime.label : PaternityRegime → String
  | .from20150227ThreeDays => "2015-02-27_to_2019-01-17_3_days"
  | .post20190118FiveDays => "post_2019-01-18_5_days"

/-- Statutory paternity leave days of a regime. -/
def PaternityRegime.totalDays : PaternityRegime → Nat
  | .from20150227ThreeDays => paternityDays20150227To20190117
  | .post20190118FiveDays => paternityDaysPost20190118

/-- Whether a birth on `birth` falls under the 5-day regime. -/
def isPaternity5DayRegime (birth : YMD) : Bool :=
  YMD.le paternity5DayCutoff birth

/-- Route a date of birth to its statutory schedule regime. -/
def paternityRegimeFor (birth : YMD) : PaternityRegime :=
  if isPaternity5DayRegime birth then .post20190118FiveDays else .from20150227ThreeDays

/--
  Inputs of the paternity branch of `hk_sickness_parental_leave_eval`
  (`hasMedicalCertificate` is `has_medical_or_statutory_certificate`).
-/
structure PaternityInput where
  adw : AdwInput
  birthDate : YMD
  hasContinuousContract : Bool := true
  continuousEmploymentWeeks : Nat := 52
  leaveDaysRequested : Option Nat := none
  hasMedicalCertificate : Bool := true
  deriving Repr, DecidableEq

/-- Statutory schedule regime of the leave. -/
def PaternityInput.regime (inp : PaternityInput) : PaternityRegime :=
  paternityRegimeFor inp.birthDate

/-- Paternity leave days requested (defaults to the full statutory entitlement). -/
def PaternityInput.daysRequested (inp : PaternityInput) : Nat :=
  inp.leaveDaysRequested.getD inp.regime.totalDays

/-- Requested days within the statutory entitlement. -/
def PaternityInput.effectiveDays (inp : PaternityInput) : Nat :=
  min inp.daysRequested inp.regime.totalDays

/-- Continuous contract, certificate and 40-week service gate for statutory paternity leave pay. -/
def PaternityInput.paidLeaveEligible (inp : PaternityInput) : Bool :=
  inp.hasContinuousContract && inp.hasMedicalCertificate &&
    serviceGateSatisfied inp.continuousEmploymentWeeks

/-- Paternity leave days paid at 4/5ths ADW. -/
def PaternityInput.paidDays (inp : PaternityInput) : Nat :=
  if inp.paidLeaveEligible then inp.effectiveDays else 0

/-- The maternity input with the same ADW, date, contract, service, request and certificate. -/
def PaternityInput.toMaternityInput (inp : PaternityInput) : MaternityInput :=
  { adw := inp.adw
    confinementDate := inp.birthDate
    hasContinuousContract := inp.hasContinuousContract
    continuousEmploymentWeeks := inp.continuousEmploymentWeeks
    leaveDaysRequested := inp.leaveDaysRequested
    hasMedicalCertificate := inp.hasMedicalCertificate }

/-- Verified paternity leave pay verdict mirroring the Python receipt fields. -/
structure PaternityResult where
  scheduleRegime : PaternityRegime
  isFiveDayRegime : Bool
  countedWagesCents : Cents
  countedDays : Nat
  averageDailyWageCents : Cents
  dailyFourFifthsAdwCents : Cents
  statutoryMaxDays : Nat
  leaveDaysRequested : Nat
  service40wSatisfied : Bool
  paidLeaveEligible : Bool
  paidDays : Nat
  unpaidLeaveEntitlementDays : Nat
  totalStatutoryPayCents : Cents
  employerNetCostCents : Cents
  rmlpGovernmentReimbursementCents : Cents
  deriving Repr, DecidableEq

/-- Deterministic evaluator for the paternity branch of `eval_sickness_parental_leave`. -/
def evalPaternity (inp : PaternityInput) : PaternityResult :=
  let pay := inp.adw.fourFifthsPayForDays inp.paidDays
  {
    scheduleRegime := inp.regime
    isFiveDayRegime := isPaternity5DayRegime inp.birthDate
    countedWagesCents := inp.adw.countedWagesCents
    countedDays := inp.adw.countedDays
    averageDailyWageCents := inp.adw.averageDailyWageCents
    dailyFourFifthsAdwCents := inp.adw.dailyFourFifthsAdwCents
    statutoryMaxDays := inp.regime.totalDays
    leaveDaysRequested := inp.daysRequested
    service40wSatisfied := serviceGateSatisfied inp.continuousEmploymentWeeks
    paidLeaveEligible := inp.paidLeaveEligible
    paidDays := inp.paidDays
    unpaidLeaveEntitlementDays :=
      if inp.paidLeaveEligible then 0
      else if inp.hasContinuousContract then inp.effectiveDays
      else 0
    totalStatutoryPayCents := pay
    employerNetCostCents := pay
    rmlpGovernmentReimbursementCents := 0
  }

/-- Rejection message for paternity leave for a child born before 27 February 2015. -/
def paternityFloorMessage : String :=
  "Statutory paternity leave under Cap. 57 Part IIIA commenced on 2015-02-27."

/-! ### Paternity theorems -/

private theorem paternityRegimeFor_post {d : YMD} (h : paternity5DayCutoff.toKey ≤ d.toKey) :
    paternityRegimeFor d = .post20190118FiveDays ∧ isPaternity5DayRegime d = true := by
  simp [paternityRegimeFor, isPaternity5DayRegime, YMD.le, h]

private theorem paternityRegimeFor_pre {d : YMD} (h : d.toKey < paternity5DayCutoff.toKey) :
    paternityRegimeFor d = .from20150227ThreeDays ∧ isPaternity5DayRegime d = false := by
  have hn : ¬ paternity5DayCutoff.toKey ≤ d.toKey := by omega
  simp [paternityRegimeFor, isPaternity5DayRegime, YMD.le, hn]

private theorem PaternityRegime.totalDays_le_five (g : PaternityRegime) :
    3 ≤ g.totalDays ∧ g.totalDays ≤ 5 := by
  cases g <;> decide

private theorem PaternityInput.paidDays_le (inp : PaternityInput) :
    inp.paidDays ≤ inp.effectiveDays ∧ inp.effectiveDays ≤ inp.regime.totalDays := by
  unfold PaternityInput.paidDays PaternityInput.effectiveDays
  split <;> omega

/--
  Theorem 14 (Cap. 57 Part IIIA 5-day paternity leave from 18 January 2019, date routing):
  a birth on or after 18 January 2019 is routed to the 5-day schedule with at most 5
  paid days; an earlier one is routed to the 3-day schedule with at most 3 paid days;
  and in every case the paid days stay within the statutory entitlement, which is 3 or 5 days.
-/
theorem paternity_5_day_regime_cutoff_2019_01_18 (inp : PaternityInput) :
    let r := evalPaternity inp
    (paternity5DayCutoff.toKey ≤ inp.birthDate.toKey →
        r.scheduleRegime = .post20190118FiveDays ∧ r.isFiveDayRegime = true ∧
          r.statutoryMaxDays = 5 ∧ r.paidDays ≤ 5) ∧
      (inp.birthDate.toKey < paternity5DayCutoff.toKey →
        r.scheduleRegime = .from20150227ThreeDays ∧ r.isFiveDayRegime = false ∧
          r.statutoryMaxDays = 3 ∧ r.paidDays ≤ 3) ∧
      r.paidDays ≤ r.statutoryMaxDays ∧
      3 ≤ r.statutoryMaxDays ∧ r.statutoryMaxDays ≤ 5 := by
  have hp := PaternityInput.paidDays_le inp
  have hb := PaternityRegime.totalDays_le_five inp.regime
  dsimp only [evalPaternity]
  refine ⟨fun h => ?_, fun h => ?_, by omega, hb.1, hb.2⟩
  · obtain ⟨h1, h2⟩ := paternityRegimeFor_post h
    have hg : inp.regime = .post20190118FiveDays := h1
    rw [hg] at hp
    simp only [hg, h2, PaternityRegime.totalDays, paternityDaysPost20190118] at hp ⊢
    exact ⟨trivial, trivial, trivial, by omega⟩
  · obtain ⟨h1, h2⟩ := paternityRegimeFor_pre h
    have hg : inp.regime = .from20150227ThreeDays := h1
    rw [hg] at hp
    simp only [hg, h2, PaternityRegime.totalDays, paternityDays20150227To20190117] at hp ⊢
    exact ⟨trivial, trivial, trivial, by omega⟩

/--
  Theorem 15 (the 2018 amendment extends paternity leave from 3 to 5 days without moving the gate):
  moving the date of birth (across 18 January 2019 or anywhere else) never changes
  paid-leave eligibility or the 40-week service flag; leave on or after the cutoff is never paid
  fewer days or less pay than the same leave before it; and for an eligible employee taking the
  default full entitlement, the post-cutoff leave pays exactly 5 days and the pre-cutoff leave
  exactly 3 days of 4/5ths ADW.
-/
theorem paternity_2019_amendment_extends_3_to_5_days_same_gate (inp : PaternityInput) (d : YMD) :
    let r := evalPaternity inp
    let r' := evalPaternity { inp with birthDate := d }
    r.paidLeaveEligible = r'.paidLeaveEligible ∧
      r.service40wSatisfied = r'.service40wSatisfied ∧
      (paternity5DayCutoff.toKey ≤ inp.birthDate.toKey →
        d.toKey < paternity5DayCutoff.toKey →
        r'.paidDays ≤ r.paidDays ∧
          r'.totalStatutoryPayCents ≤ r.totalStatutoryPayCents ∧
          (inp.leaveDaysRequested = none → r.paidLeaveEligible = true →
            r.paidDays = 5 ∧ r'.paidDays = 3 ∧
              r.totalStatutoryPayCents = inp.adw.fourFifthsPayForDays 5 ∧
              r'.totalStatutoryPayCents = inp.adw.fourFifthsPayForDays 3)) := by
  dsimp only [evalPaternity]
  refine ⟨rfl, rfl, fun h1 h2 => ?_⟩
  have hg : inp.regime = .post20190118FiveDays := (paternityRegimeFor_post h1).1
  have hg' : ({ inp with birthDate := d } : PaternityInput).regime =
      .from20150227ThreeDays := (paternityRegimeFor_pre h2).1
  have hE : ({ inp with birthDate := d } : PaternityInput).paidLeaveEligible =
      inp.paidLeaveEligible := rfl
  have hR : ({ inp with birthDate := d } : PaternityInput).leaveDaysRequested =
      inp.leaveDaysRequested := rfl
  have hA : ({ inp with birthDate := d } : PaternityInput).adw = inp.adw := rfl
  unfold PaternityInput.paidDays PaternityInput.effectiveDays PaternityInput.daysRequested
  rw [hg, hg', hE, hR, hA]
  simp only [PaternityRegime.totalDays, paternityDaysPost20190118,
    paternityDays20150227To20190117]
  have hMono := fun x y (h : x ≤ y) =>
    (four_fifths_pay_monotone_exact_and_le_full_adw inp.adw x y 0).1 h
  have hle : (if inp.paidLeaveEligible = true then min (inp.leaveDaysRequested.getD 3) 3 else 0) ≤
      (if inp.paidLeaveEligible = true then min (inp.leaveDaysRequested.getD 5) 5 else 0) := by
    cases inp.leaveDaysRequested <;> simp only [Option.getD] <;> split <;> omega
  refine ⟨hle, hMono _ _ hle, fun hn he => ?_⟩
  simp [hn, he]

/--
  Theorem 16 (paternity side of the 40-week continuous-service gate, shared with maternity):
  the paternity service flag is exactly `40 ≤ continuousEmploymentWeeks` and coincides with the
  maternity service flag and paid-leave eligibility for the same contract, service and
  certificate; any paid day requires 40 weeks of service, a continuous contract and a
  certificate; with fewer than 40 weeks nothing is paid; under a continuous contract paid plus
  unpaid leave days always equal the requested days within the statutory entitlement, and without
  one no statutory leave day arises; and an eligible employee is paid for every such day.
-/
theorem paternity_40_week_service_gate_shared_with_maternity (inp : PaternityInput) :
    let r := evalPaternity inp
    let m := evalMaternity inp.toMaternityInput
    r.service40wSatisfied = decide (40 ≤ inp.continuousEmploymentWeeks) ∧
      r.service40wSatisfied = m.service40wSatisfied ∧
      r.paidLeaveEligible = m.paidLeaveEligible ∧
      (0 < r.paidDays → 40 ≤ inp.continuousEmploymentWeeks ∧
        inp.hasContinuousContract = true ∧ inp.hasMedicalCertificate = true) ∧
      (inp.continuousEmploymentWeeks < 40 →
        r.paidLeaveEligible = false ∧ r.paidDays = 0 ∧ r.totalStatutoryPayCents = 0 ∧
          r.employerNetCostCents = 0) ∧
      (inp.hasContinuousContract = true →
        r.paidDays + r.unpaidLeaveEntitlementDays = min r.leaveDaysRequested r.statutoryMaxDays) ∧
      (inp.hasContinuousContract = false →
        r.paidDays = 0 ∧ r.unpaidLeaveEntitlementDays = 0) ∧
      (inp.hasContinuousContract = true → inp.hasMedicalCertificate = true →
        40 ≤ inp.continuousEmploymentWeeks →
        r.paidLeaveEligible = true ∧ r.paidDays = min r.leaveDaysRequested r.statutoryMaxDays ∧
          r.unpaidLeaveEntitlementDays = 0) := by
  have hElig : inp.paidLeaveEligible = true ↔ inp.hasContinuousContract = true ∧
      inp.hasMedicalCertificate = true ∧ 40 ≤ inp.continuousEmploymentWeeks := by
    simp [PaternityInput.paidLeaveEligible, serviceGateSatisfied, paidServiceGateWeeks,
      Bool.and_eq_true, and_assoc]
  have hPaid : inp.paidDays = if inp.paidLeaveEligible then inp.effectiveDays else 0 := rfl
  dsimp only [evalPaternity, evalMaternity]
  refine ⟨by simp [serviceGateSatisfied, paidServiceGateWeeks], rfl, rfl, ?_, ?_, ?_, ?_, ?_⟩
  · intro h
    cases he : inp.paidLeaveEligible
    · simp [hPaid, he] at h
    · exact ⟨(hElig.mp he).2.2, (hElig.mp he).1, (hElig.mp he).2.1⟩
  · intro hw
    have he : inp.paidLeaveEligible = false := by
      cases he : inp.paidLeaveEligible
      · rfl
      · have := (hElig.mp he).2.2; omega
    have h0 : inp.paidDays = 0 := by simp [hPaid, he]
    simp [he, h0, fourFifthsPayForDays_zero]
  · intro hc
    cases he : inp.paidLeaveEligible <;> simp [hPaid, he, hc, PaternityInput.effectiveDays]
  · intro hc
    have he : inp.paidLeaveEligible = false := by
      cases he : inp.paidLeaveEligible
      · rfl
      · have := (hElig.mp he).1; simp [hc] at this
    simp [hPaid, he, hc]
  · intro hc hm hw
    have he : inp.paidLeaveEligible = true := hElig.mpr ⟨hc, hm, hw⟩
    simp [hPaid, he, PaternityInput.effectiveDays]

/--
  Theorem 17 (paternity leave pay: uncapped 4/5ths ADW, borne by the employer, bounded):
  the total statutory paternity pay is the exact single-division 4/5ths ADW pay for the paid days
  (no ceiling and no weeks split); it is wholly the employer's net cost with no RMLP
  reimbursement; it is never less than the paid days times the truncated daily 4/5ths ADW; it
  never exceeds 5 days of 4/5ths ADW; and it never exceeds the paid days of full average daily
  wage.
-/
theorem paternity_pay_uncapped_employer_borne_and_bounded (inp : PaternityInput) :
    let r := evalPaternity inp
    r.totalStatutoryPayCents = inp.adw.fourFifthsPayForDays r.paidDays ∧
      r.employerNetCostCents = r.totalStatutoryPayCents ∧
      r.rmlpGovernmentReimbursementCents = 0 ∧
      r.paidDays * r.dailyFourFifthsAdwCents ≤ r.totalStatutoryPayCents ∧
      r.totalStatutoryPayCents ≤ inp.adw.fourFifthsPayForDays paternityDaysPost20190118 ∧
      r.totalStatutoryPayCents ≤ (r.countedWagesCents * r.paidDays) / r.countedDays := by
  have hp := PaternityInput.paidDays_le inp
  have hb := PaternityRegime.totalDays_le_five inp.regime
  have hK := four_fifths_pay_monotone_exact_and_le_full_adw inp.adw inp.paidDays
    paternityDaysPost20190118 inp.paidDays
  dsimp only [evalPaternity]
  unfold paternityDaysPost20190118 at hK ⊢
  exact ⟨rfl, rfl, rfl, hK.2.2.1, hK.1 (by omega), hK.2.2.2⟩

/--
  Theorem 18 (paternity leave pay monotone in wages and in days requested):
  with all other inputs fixed, higher 12-month wages never lower the statutory paternity pay;
  and requesting more leave days never lowers the paid days or the statutory paternity pay.
-/
theorem paternity_pay_monotone_in_wages_and_days_requested (inp : PaternityInput)
    (w1 w2 n1 n2 : Nat) :
    (w1 ≤ w2 →
      (evalPaternity { inp with adw := { inp.adw with totalWages12mCents := w1 } }
          ).totalStatutoryPayCents ≤
        (evalPaternity { inp with adw := { inp.adw with totalWages12mCents := w2 } }
          ).totalStatutoryPayCents) ∧
    (n1 ≤ n2 →
      let r1 := evalPaternity { inp with leaveDaysRequested := some n1 }
      let r2 := evalPaternity { inp with leaveDaysRequested := some n2 }
      r1.paidDays ≤ r2.paidDays ∧ r1.totalStatutoryPayCents ≤ r2.totalStatutoryPayCents) := by
  refine ⟨fun hw => ?_, fun hn => ?_⟩
  · dsimp only [evalPaternity]
    exact fourFifthsPayForDays_mono_wages inp.adw w1 w2 inp.paidDays hw
  · have hD : ∀ n : Nat, ({ inp with leaveDaysRequested := some n } : PaternityInput).paidDays =
        if inp.paidLeaveEligible then min n inp.regime.totalDays else 0 := fun _ => rfl
    have hMono := fun x y (h : x ≤ y) =>
      (four_fifths_pay_monotone_exact_and_le_full_adw inp.adw x y 0).1 h
    dsimp only [evalPaternity]
    simp only [hD]
    have hle : (if inp.paidLeaveEligible = true then min n1 inp.regime.totalDays else 0) ≤
        (if inp.paidLeaveEligible = true then min n2 inp.regime.totalDays else 0) := by
      split <;> omega
    exact ⟨hle, hMono _ _ hle⟩

/--
  Theorem 20 (Python Tier 2 paternity worked vector and boundary probes, kernel-checked):
  the clean-room 5-day paternity vector in `vectors/suites/cap57_sickness_maternity_paternity.json`
  (ADW HK$1,500, 60 weeks of service), the 2015-02-27 / 2019-01-17 / 2019-01-18 / 2026-12-18
  regime probes at exactly 40 weeks of service and the 39-week probe leaving 5 unpaid days evaluate to the
  same receipt fields.
-/
theorem paternity_python_tier2_vectors_kernel_checked :
    let v5 : PaternityInput := {
      adw := { totalWages12mCents := 54750000 }
      birthDate := { year := 2026, month := 10, day := 12 }
      continuousEmploymentWeeks := 60
    }
    let probe (y m d : Nat) (weeks : Nat) : PaternityInput := {
      adw := { totalWages12mCents := 36500000 }
      birthDate := { year := y, month := m, day := d }
      continuousEmploymentWeeks := weeks
    }
    let r5 := evalPaternity v5
    let p1 := evalPaternity (probe 2015 2 27 40)
    let p2 := evalPaternity (probe 2019 1 17 40)
    let p3 := evalPaternity (probe 2019 1 18 40)
    let p4 := evalPaternity (probe 2026 12 18 40)
    let p39 := evalPaternity (probe 2026 12 18 39)
    (r5.scheduleRegime.label = "post_2019-01-18_5_days" ∧ r5.isFiveDayRegime = true ∧
      r5.averageDailyWageCents = 150000 ∧ r5.dailyFourFifthsAdwCents = 120000 ∧
      r5.statutoryMaxDays = 5 ∧ r5.service40wSatisfied = true ∧
      r5.paidLeaveEligible = true ∧ r5.paidDays = 5 ∧ r5.unpaidLeaveEntitlementDays = 0 ∧
      r5.totalStatutoryPayCents = 600000 ∧ r5.employerNetCostCents = 600000 ∧
      r5.rmlpGovernmentReimbursementCents = 0) ∧
    (p1.scheduleRegime.label = "2015-02-27_to_2019-01-17_3_days" ∧ p1.statutoryMaxDays = 3 ∧
      p1.paidDays = 3 ∧ p1.totalStatutoryPayCents = 3 * 80000) ∧
    (p2.scheduleRegime.label = "2015-02-27_to_2019-01-17_3_days" ∧ p2.statutoryMaxDays = 3 ∧
      p2.paidDays = 3 ∧ p2.totalStatutoryPayCents = 3 * 80000) ∧
    (p3.scheduleRegime.label = "post_2019-01-18_5_days" ∧ p3.statutoryMaxDays = 5 ∧
      p3.paidDays = 5 ∧ p3.totalStatutoryPayCents = 5 * 80000) ∧
    (p4.statutoryMaxDays = 5 ∧ p4.paidDays = 5 ∧ p4.totalStatutoryPayCents = 5 * 80000) ∧
    (p39.service40wSatisfied = false ∧ p39.paidLeaveEligible = false ∧ p39.paidDays = 0 ∧
      p39.unpaidLeaveEntitlementDays = 5 ∧ p39.totalStatutoryPayCents = 0) := by
  dsimp only
  exact ⟨by decide, by decide, by decide, by decide, by decide, by decide⟩

/-! ### Unified `hk_sickness_parental_leave_eval` receipt -/

/-- Statutory leave category of `hk_sickness_parental_leave_eval` (the `leave_type` field). -/
inductive LeaveType where
  | sickness
  | maternity
  | paternity
  deriving Repr, DecidableEq

/-- Receipt slug of a leave category (the `leave_type` field of the Python plugin). -/
def LeaveType.toSlug : LeaveType → String
  | .sickness => "sickness"
  | .maternity => "maternity"
  | .paternity => "paternity"

/-- Parse the `leave_type` field exactly as the Python plugin accepts it. -/
def parseLeaveType : String → Option LeaveType
  | "sickness" => some .sickness
  | "maternity" => some .maternity
  | "paternity" => some .paternity
  | _ => none

/-- Rejection message for an unsupported `leave_type` (the Python plugin's message). -/
def leaveTypeErrorMessage : String :=
  "Field 'leave_type' must be one of ('sickness', 'maternity', 'paternity')."

/--
  Every input of `hk_sickness_parental_leave_eval`, with the Python plugin's defaults
  (`hasMedicalCertificate` is `has_medical_or_statutory_certificate`).
-/
structure LeaveInput where
  leaveType : LeaveType
  leaveCommencementDate : YMD
  confinementOrBirthDate : Option YMD := none
  /-- For maternity or paternity leave only. -/
  expectedDateOfConfinement : Option YMD := none
  adw : AdwInput
  hasContinuousContract : Bool := true
  continuousEmploymentWeeks : Nat := 52
  completedContinuousMonths : Nat := 12
  /-- Whether the caller supplied the months, or they are only the default. -/
  monthsSupplied : Bool := true
  priorUsedPaidSicknessDays : Nat := 0
  accumulatedPaidSicknessDaysOverride : Option Nat := none
  category1SicknessDaysOverride : Option Nat := none
  leaveDaysRequested : Option Nat := none
  hasMedicalCertificate : Bool := true
  isPregnancyRelatedSickness : Bool := false
  deriving Repr, DecidableEq

/-- The date that decides the maternity or paternity regime: the actual date, or the first day of leave. -/
def LeaveInput.routingDate (inp : LeaveInput) : YMD :=
  inp.confinementOrBirthDate.getD inp.leaveCommencementDate

/-- The sickness branch inputs of a unified leave input. -/
def LeaveInput.toSicknessInput (inp : LeaveInput) : SicknessInput :=
  { adw := inp.adw
    hasContinuousContract := inp.hasContinuousContract
    completedContinuousMonths := inp.completedContinuousMonths
    monthsSupplied := inp.monthsSupplied
    priorUsedPaidSicknessDays := inp.priorUsedPaidSicknessDays
    accumulatedPaidSicknessDaysOverride := inp.accumulatedPaidSicknessDaysOverride
    category1SicknessDaysOverride := inp.category1SicknessDaysOverride
    leaveDaysRequested := inp.leaveDaysRequested
    hasMedicalCertificate := inp.hasMedicalCertificate
    isPregnancyRelatedSickness := inp.isPregnancyRelatedSickness }

/-- The maternity branch inputs of a unified leave input. -/
def LeaveInput.toMaternityInput (inp : LeaveInput) : MaternityInput :=
  { adw := inp.adw
    confinementDate := inp.routingDate
    hasContinuousContract := inp.hasContinuousContract
    continuousEmploymentWeeks := inp.continuousEmploymentWeeks
    leaveDaysRequested := inp.leaveDaysRequested
    hasMedicalCertificate := inp.hasMedicalCertificate }

/-- The paternity branch inputs of a unified leave input. -/
def LeaveInput.toPaternityInput (inp : LeaveInput) : PaternityInput :=
  { adw := inp.adw
    birthDate := inp.routingDate
    hasContinuousContract := inp.hasContinuousContract
    continuousEmploymentWeeks := inp.continuousEmploymentWeeks
    leaveDaysRequested := inp.leaveDaysRequested
    hasMedicalCertificate := inp.hasMedicalCertificate }

/-- Maternity leave recorded as starting after the confinement. -/
def LeaveInput.startsAfterConfinement (inp : LeaveInput) : Bool :=
  match inp.confinementOrBirthDate with
  | some d => decide (d.toKey < inp.leaveCommencementDate.toKey)
  | none => false

/-- s.12AA(1): the employer may agree to a start as late as 2 weeks before the expected date of confinement. -/
def maternityStartMinDaysBefore : Nat := 2 * daysPerWeek

/-- s.12AA: 4 weeks before the expected date is the earliest start, and the start if no other date is agreed. -/
def maternityStartMaxDaysBefore : Nat := 4 * daysPerWeek

/-- Maternity leave starting on the day of a known confinement. -/
def LeaveInput.startsOnConfinement (inp : LeaveInput) : Bool :=
  match inp.confinementOrBirthDate with
  | some d => toDayNum d == toDayNum inp.leaveCommencementDate
  | none => false

/-- With an expected date, a start less than 2 weeks before it. No confinement can move the start to that day. -/
def LeaveInput.startsTooLate (inp : LeaveInput) : Bool :=
  match inp.expectedDateOfConfinement with
  | some expected => decide (toDayNum expected < toDayNum inp.leaveCommencementDate + maternityStartMinDaysBefore)
  | none => false

/--
  With an expected date, a start more than 4 weeks before it, unless the leave began with a confinement that early
  (s.12(2)(a)(ii)).
-/
def LeaveInput.startsTooEarly (inp : LeaveInput) : Bool :=
  match inp.expectedDateOfConfinement with
  | some expected =>
    decide (toDayNum inp.leaveCommencementDate + maternityStartMaxDaysBefore < toDayNum expected) &&
      !inp.startsOnConfinement
  | none => false

/-- Rejection message for a start that is too late (the Python plugin's message). -/
def maternityTooLateMessage : String :=
  "Basic maternity leave starts 4 weeks before expected_date_of_confinement, or by agreement as late as 2 weeks " ++
  "before it (s.12AA). A confinement after that does not move the start (s.12(2)(a)(ii))."

/-- Rejection message for a start that is too early (the Python plugin's message). -/
def maternityTooEarlyMessage : String :=
  "Basic maternity leave starts at most 4 weeks before expected_date_of_confinement (s.12AA). If the confinement " ++
  "came before the start date set under s.12AA, give it as confinement_or_birth_date and start on that day " ++
  "(s.12(2)(a)(ii))."

/-- s.15E(3)(a): the period for paternity leave begins 4 weeks before the expected date of delivery. -/
def paternityStartMaxDaysBefore : Nat := 4 * daysPerWeek

/-- Leave starting on or after the day of a known birth. -/
def LeaveInput.startsAfterBirth (inp : LeaveInput) : Bool :=
  match inp.confinementOrBirthDate with
  | some d => decide (toDayNum d ≤ toDayNum inp.leaveCommencementDate)
  | none => false

/-- With an expected date, paternity leave before the birth that starts more than 4 weeks before that date. -/
def LeaveInput.paternityStartsTooEarly (inp : LeaveInput) : Bool :=
  match inp.expectedDateOfConfinement with
  | some expected =>
    decide (toDayNum inp.leaveCommencementDate + paternityStartMaxDaysBefore < toDayNum expected) &&
      !inp.startsAfterBirth
  | none => false

/-- Rejection message for paternity leave that starts too early (the Python plugin's message). -/
def paternityTooEarlyMessage : String :=
  "Paternity leave before the birth starts at most 4 weeks before expected_date_of_confinement (s.15E(3)(a)). " ++
  "Leave out any earlier days, and count wages and service up to the new first day (ss.15H, 15I). " ++
  "If the child was already born when the leave started, give the birth as confinement_or_birth_date."

/-- The expected date of confinement is accepted for maternity and paternity leave only. -/
def validateExpectedDateLeaveType (leaveType : LeaveType) (expected : Option YMD) : Except String Unit :=
  match leaveType, expected with
  | .sickness, some _ => .error "expected_date_of_confinement is only for maternity or paternity leave."
  | _, _ => .ok ()

/-- Every range check, in the Python plugin's field order, then the cross-field checks. -/
def validateLeaveFields (inp : LeaveInput) : Except String Unit := do
  validateAdwBounds inp.adw
  if inp.continuousEmploymentWeeks > 5000 then
    .error "Field 'continuous_employment_weeks' out of range (0..5000)."
  if inp.completedContinuousMonths > 1200 then
    .error "Field 'completed_continuous_months' out of range (0..1200)."
  if inp.priorUsedPaidSicknessDays > 10000 then
    .error "Field 'prior_used_paid_sickness_days' out of range (0..10000)."
  if let some o := inp.accumulatedPaidSicknessDaysOverride then
    if o > 120 then
      .error "Field 'accumulated_paid_sickness_days_override' out of range (0..120)."
  validateCategory1Bounds inp.category1SicknessDaysOverride
  if let some d := inp.leaveDaysRequested then
    if d > 120 then
      .error "Field 'leave_days_requested' out of range (0..120)."
  validateAdwCrossFields inp.adw
  validateCategory1Cross inp.accumulatedPaidSicknessDaysOverride inp.category1SicknessDaysOverride
  validateExpectedDateLeaveType inp.leaveType inp.expectedDateOfConfinement

/--
  The check for the leave type: a possible s.37 record; maternity leave starting no later than the confinement
  (s.12(2)(a)) and, with an expected date, on a day that s.12AA allows; a birth (s.15E(5)(b)) and a first day of
  paternity leave on or after 27 February 2015, when Part IIIA commenced, and, with an expected date, no leave before
  the birth that starts more than 4 weeks before that date (s.15E(3)(a)).
-/
def validateLeaveFacts (inp : LeaveInput) : Except String Unit :=
  match inp.leaveType with
  | .sickness => validateSicknessRecord inp.toSicknessInput
  | .maternity =>
    if inp.startsAfterConfinement then
      .error ("Basic maternity leave starts no later than the confinement (s.12(2)(a)). " ++
        "Check leave_commencement_date and confinement_or_birth_date.")
    else if inp.startsTooLate then .error maternityTooLateMessage
    else if inp.startsTooEarly then .error maternityTooEarlyMessage
    else .ok ()
  | .paternity =>
    if inp.routingDate.toKey < paternityCommencementFloor.toKey ∨
        inp.leaveCommencementDate.toKey < paternityCommencementFloor.toKey then .error paternityFloorMessage
    else if inp.paternityStartsTooEarly then .error paternityTooEarlyMessage
    else .ok ()

/-- Validation of `hk_sickness_parental_leave_eval`, called by the CLI, in the Python plugin's order. -/
def validateLeaveInput (inp : LeaveInput) : Except String Unit := do
  validateLeaveFields inp
  validateLeaveFacts inp

/-- Receipt label of the sickness branch (the `schedule_regime` field of the Python plugin). -/
def sicknessScheduleRegimeLabel : String := "cap57_part_v_sickness"

/--
  The calculated fields of the `hk_sickness_parental_leave_eval` receipt (fields that do not apply to the leave
  type are `0` / `false`, as in the plugin). The tier, theorem list and note come from `LeaveInput.stepDown`. The
  CLI prints `null`, not `grossAccruedSicknessDays`, for a recorded balance without the months of service.
-/
structure LeaveReceipt where
  leaveType : LeaveType
  leaveCommencementDate : YMD
  scheduleRegime : String
  countedWagesCents : Cents
  countedDays : Nat
  averageDailyWageCents : Cents
  dailyFourFifthsAdwCents : Cents
  statutoryMaxDays : Nat
  leaveDaysRequested : Nat
  paidLeaveEligible : Bool
  paidDays : Nat
  unpaidLeaveEntitlementDays : Nat
  grossAccruedSicknessDays : Nat
  availableSicknessBalance : Nat
  cat1BalanceDays : Nat
  cat2BalanceDays : Nat
  cat2HospitalCertificateRequired : Bool
  remainingSicknessBalanceDays : Nat
  fourDayGateSatisfied : Bool
  service40wSatisfied : Bool
  isFourteenWeekRegime : Bool
  weeks1To10Days : Nat
  weeks11To14Days : Nat
  weeks1To10PayCents : Cents
  weeks11To14UncappedCents : Cents
  weeks11To14CappedPayCents : Cents
  weeks11To14CapApplied : Bool
  totalStatutoryPayCents : Cents
  employerNetCostCents : Cents
  rmlpGovernmentReimbursementCents : Cents
  deriving Repr, DecidableEq

/--
  Deterministic evaluator for `eval_sickness_parental_leave`: routes the leave type to the
  verified sickness, maternity or paternity evaluator and fills the receipt. As in the Python
  plugin, `service_40w_satisfied` reports the 40-week continuous-service flag for every leave type,
  but only maternity and paternity leave pay are gated by it.
-/
def evalLeave (inp : LeaveInput) : LeaveReceipt :=
  match inp.leaveType with
  | .sickness =>
    let r := evalSickness inp.toSicknessInput
    { leaveType := .sickness
      leaveCommencementDate := inp.leaveCommencementDate
      scheduleRegime := sicknessScheduleRegimeLabel
      countedWagesCents := r.countedWagesCents
      countedDays := r.countedDays
      averageDailyWageCents := r.averageDailyWageCents
      dailyFourFifthsAdwCents := r.dailyFourFifthsAdwCents
      statutoryMaxDays := r.statutoryMaxDays
      leaveDaysRequested := r.leaveDaysRequested
      paidLeaveEligible := r.paidLeaveEligible
      paidDays := r.paidDays
      unpaidLeaveEntitlementDays := 0
      grossAccruedSicknessDays := r.grossAccruedSicknessDays
      availableSicknessBalance := r.availableSicknessBalance
      cat1BalanceDays := r.cat1BalanceDays
      cat2BalanceDays := r.cat2BalanceDays
      cat2HospitalCertificateRequired := decide (r.cat1BalanceDays < r.paidDays)
      remainingSicknessBalanceDays := r.remainingSicknessBalanceDays
      fourDayGateSatisfied := r.fourDayGateSatisfied
      service40wSatisfied := serviceGateSatisfied inp.continuousEmploymentWeeks
      isFourteenWeekRegime := false
      weeks1To10Days := 0
      weeks11To14Days := 0
      weeks1To10PayCents := 0
      weeks11To14UncappedCents := 0
      weeks11To14CappedPayCents := 0
      weeks11To14CapApplied := false
      totalStatutoryPayCents := r.totalStatutoryPayCents
      employerNetCostCents := r.employerNetCostCents
      rmlpGovernmentReimbursementCents := 0 }
  | .maternity =>
    let r := evalMaternity inp.toMaternityInput
    { leaveType := .maternity
      leaveCommencementDate := inp.leaveCommencementDate
      scheduleRegime := r.scheduleRegime.label
      countedWagesCents := r.countedWagesCents
      countedDays := r.countedDays
      averageDailyWageCents := r.averageDailyWageCents
      dailyFourFifthsAdwCents := r.dailyFourFifthsAdwCents
      statutoryMaxDays := r.statutoryMaxDays
      leaveDaysRequested := r.leaveDaysRequested
      paidLeaveEligible := r.paidLeaveEligible
      paidDays := r.paidDays
      unpaidLeaveEntitlementDays := r.unpaidLeaveEntitlementDays
      grossAccruedSicknessDays := 0
      availableSicknessBalance := 0
      cat1BalanceDays := 0
      cat2BalanceDays := 0
      cat2HospitalCertificateRequired := false
      remainingSicknessBalanceDays := 0
      fourDayGateSatisfied := false
      service40wSatisfied := r.service40wSatisfied
      isFourteenWeekRegime := r.isFourteenWeekRegime
      weeks1To10Days := r.weeks1To10Days
      weeks11To14Days := r.weeks11To14Days
      weeks1To10PayCents := r.weeks1To10PayCents
      weeks11To14UncappedCents := r.weeks11To14UncappedCents
      weeks11To14CappedPayCents := r.weeks11To14CappedPayCents
      weeks11To14CapApplied := r.weeks11To14CapApplied
      totalStatutoryPayCents := r.totalStatutoryPayCents
      employerNetCostCents := r.employerNetCostCents
      rmlpGovernmentReimbursementCents := r.rmlpGovernmentReimbursementCents }
  | .paternity =>
    let r := evalPaternity inp.toPaternityInput
    { leaveType := .paternity
      leaveCommencementDate := inp.leaveCommencementDate
      scheduleRegime := r.scheduleRegime.label
      countedWagesCents := r.countedWagesCents
      countedDays := r.countedDays
      averageDailyWageCents := r.averageDailyWageCents
      dailyFourFifthsAdwCents := r.dailyFourFifthsAdwCents
      statutoryMaxDays := r.statutoryMaxDays
      leaveDaysRequested := r.leaveDaysRequested
      paidLeaveEligible := r.paidLeaveEligible
      paidDays := r.paidDays
      unpaidLeaveEntitlementDays := r.unpaidLeaveEntitlementDays
      grossAccruedSicknessDays := 0
      availableSicknessBalance := 0
      cat1BalanceDays := 0
      cat2BalanceDays := 0
      cat2HospitalCertificateRequired := false
      remainingSicknessBalanceDays := 0
      fourDayGateSatisfied := false
      service40wSatisfied := r.service40wSatisfied
      isFourteenWeekRegime := false
      weeks1To10Days := 0
      weeks11To14Days := 0
      weeks1To10PayCents := 0
      weeks11To14UncappedCents := 0
      weeks11To14CappedPayCents := 0
      weeks11To14CapApplied := false
      totalStatutoryPayCents := r.totalStatutoryPayCents
      employerNetCostCents := r.employerNetCostCents
      rmlpGovernmentReimbursementCents := r.rmlpGovernmentReimbursementCents }

/-! ### Unified receipt and 40-week threshold theorems -/

/--
  Theorem 21 (the unified receipt is the verified branch evaluators' verdict):
  for each leave type every pay, day and eligibility field of the unified receipt is the field
  of the sickness, maternity or paternity evaluator proved above, so Theorems 1 to 20 hold for these
  calculated fields. The JSON text, the tier and the note are not covered.
-/
theorem leave_receipt_routes_to_verified_branch_evaluators (inp : LeaveInput) :
    (inp.leaveType = .sickness →
      let r := evalLeave inp
      let s := evalSickness inp.toSicknessInput
      r.scheduleRegime = sicknessScheduleRegimeLabel ∧ r.statutoryMaxDays = s.statutoryMaxDays ∧
        r.leaveDaysRequested = s.leaveDaysRequested ∧
        r.grossAccruedSicknessDays = s.grossAccruedSicknessDays ∧
        r.availableSicknessBalance = s.availableSicknessBalance ∧
        r.cat1BalanceDays = s.cat1BalanceDays ∧ r.cat2BalanceDays = s.cat2BalanceDays ∧
        r.cat2HospitalCertificateRequired = decide (s.cat1BalanceDays < s.paidDays) ∧
        r.remainingSicknessBalanceDays = s.remainingSicknessBalanceDays ∧
        r.fourDayGateSatisfied = s.fourDayGateSatisfied ∧
        r.paidLeaveEligible = s.paidLeaveEligible ∧ r.paidDays = s.paidDays ∧
        r.totalStatutoryPayCents = s.totalStatutoryPayCents ∧
        r.employerNetCostCents = s.employerNetCostCents ∧
        r.unpaidLeaveEntitlementDays = 0 ∧ r.rmlpGovernmentReimbursementCents = 0) ∧
    (inp.leaveType = .maternity →
      let r := evalLeave inp
      let m := evalMaternity inp.toMaternityInput
      r.scheduleRegime = m.scheduleRegime.label ∧ r.isFourteenWeekRegime = m.isFourteenWeekRegime ∧
        r.statutoryMaxDays = m.statutoryMaxDays ∧ r.leaveDaysRequested = m.leaveDaysRequested ∧
        r.service40wSatisfied = m.service40wSatisfied ∧
        r.paidLeaveEligible = m.paidLeaveEligible ∧ r.paidDays = m.paidDays ∧
        r.unpaidLeaveEntitlementDays = m.unpaidLeaveEntitlementDays ∧
        r.weeks1To10Days = m.weeks1To10Days ∧ r.weeks11To14Days = m.weeks11To14Days ∧
        r.weeks1To10PayCents = m.weeks1To10PayCents ∧
        r.weeks11To14UncappedCents = m.weeks11To14UncappedCents ∧
        r.weeks11To14CappedPayCents = m.weeks11To14CappedPayCents ∧
        r.weeks11To14CapApplied = m.weeks11To14CapApplied ∧
        r.totalStatutoryPayCents = m.totalStatutoryPayCents ∧
        r.employerNetCostCents = m.employerNetCostCents ∧
        r.rmlpGovernmentReimbursementCents = m.rmlpGovernmentReimbursementCents ∧
        r.cat2HospitalCertificateRequired = false) ∧
    (inp.leaveType = .paternity →
      let r := evalLeave inp
      let p := evalPaternity inp.toPaternityInput
      r.scheduleRegime = p.scheduleRegime.label ∧ r.statutoryMaxDays = p.statutoryMaxDays ∧
        r.leaveDaysRequested = p.leaveDaysRequested ∧
        r.service40wSatisfied = p.service40wSatisfied ∧
        r.paidLeaveEligible = p.paidLeaveEligible ∧ r.paidDays = p.paidDays ∧
        r.unpaidLeaveEntitlementDays = p.unpaidLeaveEntitlementDays ∧
        r.totalStatutoryPayCents = p.totalStatutoryPayCents ∧
        r.employerNetCostCents = p.employerNetCostCents ∧
        r.rmlpGovernmentReimbursementCents = p.rmlpGovernmentReimbursementCents ∧
        r.isFourteenWeekRegime = false ∧ r.cat2HospitalCertificateRequired = false) ∧
    (evalLeave inp).leaveType = inp.leaveType ∧
    (evalLeave inp).countedWagesCents = inp.adw.countedWagesCents ∧
    (evalLeave inp).countedDays = inp.adw.countedDays ∧
    (evalLeave inp).averageDailyWageCents = inp.adw.averageDailyWageCents ∧
    (evalLeave inp).dailyFourFifthsAdwCents = inp.adw.dailyFourFifthsAdwCents := by
  cases h : inp.leaveType <;>
    simp [evalLeave, h, evalSickness, evalMaternity, evalPaternity,
      LeaveInput.toSicknessInput, LeaveInput.toMaternityInput, LeaveInput.toPaternityInput]

/--
  Theorem 22 (the calculated fields depend on the service weeks only through the 40-week flag):
  for every leave type, two inputs that differ only in `continuous_employment_weeks` and fall on
  the same side of the 40-week threshold produce identical calculated fields. The threshold is a pure
  gate: service beyond 40 weeks never changes any pay, day or eligibility field. The tier and note can
  still differ below it: at 39 weeks a run of paternity leave may reach 40 (`LeaveInput.paternityServiceDoubt`).
-/
theorem leave_receipt_depends_on_service_weeks_only_through_40_week_flag
    (inp : LeaveInput) (w1 w2 : Nat) :
    decide (40 ≤ w1) = decide (40 ≤ w2) →
      evalLeave { inp with continuousEmploymentWeeks := w1 } =
        evalLeave { inp with continuousEmploymentWeeks := w2 } := by
  intro h
  have hg : serviceGateSatisfied w1 = serviceGateSatisfied w2 := by
    simpa [serviceGateSatisfied, paidServiceGateWeeks] using h
  cases inp with
  | mk lt d cb ed adw c wk mo ms pr ov c1 dr ce pg =>
    cases h1 : serviceGateSatisfied w1 <;> cases h2 : serviceGateSatisfied w2 <;>
      simp only [h1, h2, Bool.false_eq_true, Bool.true_eq_false] at hg <;>
      cases lt <;>
      simp [evalLeave, LeaveInput.toSicknessInput, LeaveInput.toMaternityInput,
        LeaveInput.toPaternityInput, evalMaternity, evalPaternity, MaternityInput.paidDays,
        MaternityInput.paidLeaveEligible, PaternityInput.paidDays, PaternityInput.paidLeaveEligible,
        MaternityInput.effectiveDays, MaternityInput.daysRequested, MaternityInput.regime,
        PaternityInput.effectiveDays, PaternityInput.daysRequested, PaternityInput.regime,
        LeaveInput.routingDate, h1, h2] <;>
      rfl

/--
  Theorem 23 (40-week continuous-service threshold, shared by every leave type):
  the gate fails at 39 weeks and holds from 40 weeks (the `threshold - 1 / threshold /
  threshold + 1` cliff) and is monotone in service; the receipt's `service_40w_satisfied` flag is
  exactly `40 ≤ continuous_employment_weeks` for sickness, maternity and paternity alike; maternity
  and paternity pay eligibility is exactly continuous contract, certificate and the 40-week flag,
  and below 40 weeks no maternity or paternity day is paid and no pay, employer cost or RMLP
  reimbursement arises; while the sickness allowance is exempt from the gate (its eligibility,
  paid days and pay never depend on the service weeks).
-/
theorem service_40_week_threshold_cliff_shared_by_all_leave_types
    (inp : LeaveInput) (w1 w2 : Nat) :
    serviceGateSatisfied 39 = false ∧ serviceGateSatisfied 40 = true ∧
      serviceGateSatisfied 41 = true ∧
      (w1 ≤ w2 → serviceGateSatisfied w1 = true → serviceGateSatisfied w2 = true) ∧
      (evalLeave inp).service40wSatisfied = decide (40 ≤ inp.continuousEmploymentWeeks) ∧
      (inp.leaveType ≠ .sickness →
        (evalLeave inp).paidLeaveEligible =
          (inp.hasContinuousContract && inp.hasMedicalCertificate &&
            decide (40 ≤ inp.continuousEmploymentWeeks))) ∧
      (inp.leaveType ≠ .sickness → inp.continuousEmploymentWeeks < 40 →
        (evalLeave inp).paidDays = 0 ∧ (evalLeave inp).totalStatutoryPayCents = 0 ∧
          (evalLeave inp).employerNetCostCents = 0 ∧
          (evalLeave inp).rmlpGovernmentReimbursementCents = 0) ∧
      (inp.leaveType = .sickness →
        let r1 := evalLeave { inp with continuousEmploymentWeeks := w1 }
        let r2 := evalLeave { inp with continuousEmploymentWeeks := w2 }
        r1.paidLeaveEligible = r2.paidLeaveEligible ∧ r1.paidDays = r2.paidDays ∧
          r1.totalStatutoryPayCents = r2.totalStatutoryPayCents ∧
          r1.employerNetCostCents = r2.employerNetCostCents) := by
  refine ⟨by decide, by decide, by decide, ?_, ?_, ?_, ?_, ?_⟩
  · intro hle hw
    simp [serviceGateSatisfied, paidServiceGateWeeks] at hw ⊢
    omega
  · cases hl : inp.leaveType <;>
      simp [evalLeave, hl, evalMaternity, evalPaternity, LeaveInput.toMaternityInput,
        LeaveInput.toPaternityInput, serviceGateSatisfied, paidServiceGateWeeks]
  · intro hs
    cases hl : inp.leaveType
    · exact absurd hl hs
    all_goals
      simp [evalLeave, hl, evalMaternity, evalPaternity, LeaveInput.toMaternityInput,
        LeaveInput.toPaternityInput, MaternityInput.paidLeaveEligible,
        PaternityInput.paidLeaveEligible, serviceGateSatisfied, paidServiceGateWeeks]
  · intro hs hw
    have hg : serviceGateSatisfied inp.continuousEmploymentWeeks = false := by
      simp [serviceGateSatisfied, paidServiceGateWeeks]; omega
    cases hl : inp.leaveType
    · exact absurd hl hs
    all_goals
      simp [evalLeave, hl, evalMaternity, evalPaternity, LeaveInput.toMaternityInput,
        LeaveInput.toPaternityInput, MaternityInput.paidDays, MaternityInput.paidLeaveEligible,
        PaternityInput.paidDays, PaternityInput.paidLeaveEligible, hg, fourFifthsPayForDays_zero]
  · intro hs
    simp [evalLeave, hs, LeaveInput.toSicknessInput]

/--
  Theorem 19 (the check for the leave type is exact): once the field checks pass, the CLI's validation accepts
  maternity leave without an expected date exactly when it does not start after a known confinement, and paternity
  leave without one exactly when the first day of leave and any known birth are both on or after 27 February 2015.
  Theorems 28 and 33 cover leave with an expected date.
-/
theorem leave_dates_accepted_iff_statute_allows_them (inp : LeaveInput)
    (hFields : validateLeaveFields inp = .ok ()) :
    (inp.leaveType = .maternity → inp.expectedDateOfConfinement = none →
        (validateLeaveInput inp = .ok () ↔
          ∀ d, inp.confinementOrBirthDate = some d → inp.leaveCommencementDate.toKey ≤ d.toKey)) ∧
      (inp.leaveType = .paternity → inp.expectedDateOfConfinement = none →
        (validateLeaveInput inp = .ok () ↔
          paternityCommencementFloor.toKey ≤ inp.leaveCommencementDate.toKey ∧
            ∀ d, inp.confinementOrBirthDate = some d → paternityCommencementFloor.toKey ≤ d.toKey)) := by
  have hv : validateLeaveInput inp = validateLeaveFacts inp := by
    simp [validateLeaveInput, hFields, bind, Except.bind]
  rw [hv]
  refine ⟨fun hl he => ?_, fun hl he => ?_⟩
  · have hLate : inp.startsTooLate = false := by simp [LeaveInput.startsTooLate, he]
    have hEarly : inp.startsTooEarly = false := by simp [LeaveInput.startsTooEarly, he]
    cases hc : inp.confinementOrBirthDate with
    | none => simp [validateLeaveFacts, hl, LeaveInput.startsAfterConfinement, hc, hLate, hEarly]
    | some d =>
      by_cases h : d.toKey < inp.leaveCommencementDate.toKey <;>
        simp [validateLeaveFacts, hl, LeaveInput.startsAfterConfinement, hc, h, hLate, hEarly] <;> omega
  · have hEarly : inp.paternityStartsTooEarly = false := by simp [LeaveInput.paternityStartsTooEarly, he]
    by_cases hs : inp.leaveCommencementDate.toKey < paternityCommencementFloor.toKey <;>
      cases hc : inp.confinementOrBirthDate with
      | none => simp [validateLeaveFacts, hl, LeaveInput.routingDate, hc, hs, hEarly] <;> omega
      | some d =>
        by_cases h : d.toKey < paternityCommencementFloor.toKey <;>
          simp [validateLeaveFacts, hl, LeaveInput.routingDate, hc, hs, h, hEarly] <;> omega

/--
  Theorem 24 (fixed cases of the Python check order, kernel-checked):
  These are examples for inputs that have already been parsed. The CLI parses its arguments first, so it can
  name a different field than the Python tool when several are malformed.
  With several invalid fields the validator reports the Python plugin's first error: a range error (completed months, service weeks) before the
  excluded-wages cross-field error, the service-weeks range error before the requested-days range
  error, the cross-field error before the paternity commencement floor; and in-range inputs on
  either side of the 27 February 2015 floor are accepted or rejected as in Python.
-/
theorem leave_validation_follows_python_check_order :
    let bad : LeaveInput := {
      leaveType := .sickness
      leaveCommencementDate := { year := 2026, month := 12, day := 18 }
      adw := { totalWages12mCents := 100, excludedWages12mCents := 200 }
      completedContinuousMonths := 1300
    }
    let pat (y m d : Nat) (exclDays : Nat) : LeaveInput := {
      leaveType := .paternity
      leaveCommencementDate := { year := y, month := m, day := d }
      adw := { totalWages12mCents := 36500000, excludedDays12m := exclDays }
    }
    validateLeaveInput bad = .error "Field 'completed_continuous_months' out of range (0..1200)." ∧
      validateLeaveInput { bad with completedContinuousMonths := 12 } =
        .error "excluded_wages_12m_cents cannot exceed total_wages_12m_cents." ∧
      validateLeaveInput { bad with continuousEmploymentWeeks := 5001 } =
        .error "Field 'continuous_employment_weeks' out of range (0..5000)." ∧
      validateLeaveInput
          { bad with completedContinuousMonths := 12, adw := { totalWages12mCents := 100 },
                     continuousEmploymentWeeks := 5001, leaveDaysRequested := some 121 } =
        .error "Field 'continuous_employment_weeks' out of range (0..5000)." ∧
      validateLeaveInput (pat 2015 1 1 365) =
        .error "excluded_days_12m must be strictly less than period_calendar_days." ∧
      validateLeaveInput (pat 2015 2 26 0) = .error paternityFloorMessage ∧
      validateLeaveInput (pat 2015 2 27 0) = .ok () ∧
      validateLeaveInput { pat 2015 2 26 0 with
        confinementOrBirthDate := some { year := 2015, month := 2, day := 27 } } = .error paternityFloorMessage ∧
      validateLeaveInput { pat 2015 2 26 0 with leaveType := .maternity } = .ok () := by
  dsimp only
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩ <;>
    (set_option maxRecDepth 100000 in rfl)

/--
  Theorem 25 (category 2 hospital-certificate flag):
  `cat2_hospital_certificate_required` is raised exactly when more sickness days are paid than the category 1
  balance holds, and never for maternity or paternity leave. It means the employer may ask for a hospital
  certificate for those days (s.33(5A)), not that one is always needed. With no recorded category 1 figure,
  more than 36 paid days always raise it. Category 2 then covers every paid day beyond category 1.
-/
theorem sickness_cat2_flag_iff_paid_days_exceed_category_1_balance (inp : LeaveInput) :
    let r := evalLeave inp
    (r.cat2HospitalCertificateRequired = true ↔
        inp.leaveType = .sickness ∧ r.cat1BalanceDays < r.paidDays) ∧
      (r.cat2HospitalCertificateRequired = true →
        r.paidDays - r.cat1BalanceDays ≤ r.cat2BalanceDays) ∧
      (inp.category1SicknessDaysOverride = none →
        (r.cat2HospitalCertificateRequired = true ↔
          inp.leaveType = .sickness ∧ category1MaxDays < r.paidDays)) := by
  cases hl : inp.leaveType with
  | sickness =>
    have hPaid : (evalSickness inp.toSicknessInput).paidDays ≤
        inp.toSicknessInput.availableBalance := by
      dsimp only [evalSickness]
      split <;> omega
    have h1 : (evalSickness inp.toSicknessInput).cat1BalanceDays =
        inp.toSicknessInput.category1Balance := rfl
    have h2 : (evalSickness inp.toSicknessInput).cat2BalanceDays =
        inp.toSicknessInput.availableBalance - inp.toSicknessInput.category1Balance := rfl
    have hNone : inp.category1SicknessDaysOverride = none → inp.toSicknessInput.category1Balance =
        min category1MaxDays inp.toSicknessInput.availableBalance := by
      intro h
      simp [SicknessInput.category1Balance, LeaveInput.toSicknessInput, h]
    simp only [evalLeave, hl, h1, h2, decide_eq_true_eq, true_and]
    refine ⟨fun _ => by omega, fun h => ?_⟩
    rw [hNone h]
    omega
  | maternity => simp [evalLeave, hl]
  | paternity => simp [evalLeave, hl]

/-! ### CLI subcommand -/

/-- Exported theorem identifiers for Proof-Carrying JSON receipts. -/
def sicknessParentalLeaveLeanTheorems : List String := [
  "HKRules.Rules.Cap57.SicknessParentalLeave.sickness_balance_capped_at_120_and_monotone",
  "HKRules.Rules.Cap57.SicknessParentalLeave.sickness_balance_matches_every_consistent_s37_record",
  "HKRules.Rules.Cap57.SicknessParentalLeave.sickness_four_day_gate_with_pregnancy_carve_out",
  "HKRules.Rules.Cap57.SicknessParentalLeave.four_fifths_pay_monotone_exact_and_le_full_adw",
  "HKRules.Rules.Cap57.SicknessParentalLeave.maternity_14_week_regime_cutoff_2020_12_11",
  "HKRules.Rules.Cap57.SicknessParentalLeave.maternity_weeks_11_to_14_capped_at_80k_and_rmlp_reimbursed",
  "HKRules.Rules.Cap57.SicknessParentalLeave.paternity_5_day_regime_cutoff_2019_01_18",
  "HKRules.Rules.Cap57.SicknessParentalLeave.service_40_week_threshold_cliff_shared_by_all_leave_types",
  "HKRules.Rules.Cap57.SicknessParentalLeave.leave_receipt_routes_to_verified_branch_evaluators",
  "HKRules.Rules.Cap57.SicknessParentalLeave.sickness_cat2_flag_iff_paid_days_exceed_category_1_balance"
]

/-- Cited as well when an expected date of confinement is given for maternity leave. -/
def expectedDateLeanTheorems : List String := [
  "HKRules.Rules.Cap57.SicknessParentalLeave.maternity_start_accepted_iff_s12_gives_it_for_a_s12AA_date",
  "HKRules.Rules.Cap57.SicknessParentalLeave.late_confinement_extends_leave_by_the_days_late_without_pay"
]

/-- Cited as well when an expected date of delivery is given for paternity leave. -/
def paternityExpectedDateLeanTheorems : List String := [
  "HKRules.Rules.Cap57.SicknessParentalLeave.paternity_start_accepted_iff_in_the_4_weeks_or_after_the_birth",
  "HKRules.Rules.Cap57.SicknessParentalLeave.paternity_days_in_doubt_iff_one_is_outside_the_s15E_period"
]

/--
  Whether a missing actual date leaves the result in doubt. Maternity leave starts no later than the
  confinement (s.12(2)(a)), so only leave starting in the 14 weeks before 11 December 2020 may fall under the
  other regime. The 14 weeks are a cautious margin, not a statutory limit. For paternity leave the birth decides
  both the number of days and the period for taking them (s.15E(2) and (3)), so it always matters.
-/
def LeaveInput.dateNeedsConfirming (inp : LeaveInput) : Bool :=
  let within (first last : Nat) :=
    decide (first ≤ inp.leaveCommencementDate.toKey) && decide (inp.leaveCommencementDate.toKey ≤ last)
  inp.confinementOrBirthDate.isNone &&
    match inp.leaveType with
    | .sickness => false
    | .maternity => within 20200905 20201210
    | .paternity => true

def assumedDateNote : String :=
  "No confinement_or_birth_date was given and the actual date may fall on the other side of a change in " ++
  "the law. This assumes leave_commencement_date; supply the actual date."

def assumedBirthNote : String :=
  "No confinement_or_birth_date was given, so this assumes a birth on leave_commencement_date. The birth " ++
  "sets the number of days and when they must be taken (s.15E(2)-(3)); supply the actual date."

def unknownBirthNote : String :=
  "No confinement_or_birth_date was given, so this assumes a birth on leave_commencement_date. The birth " ++
  "sets the number of days and when the period for them ends (s.15E(2)-(3)). If the child has been born, supply " ++
  "the actual date. If not, check again after the birth."

def balanceNeedsRecordNote : String :=
  "Totals cannot show whether days were used after the balance reached 120. This is the highest possible " ++
  "balance; supply both sickness day overrides from the s.37 record."

def splitNeedsRecordNote : String :=
  "The pay does not change, but the category 1 and 2 split depends on when earlier days were used. " ++
  "Supply both sickness day overrides from the s.37 record."

def before24WeeksNote : String :=
  "By a 40-week count, this is before 24 weeks of pregnancy (28 until 10 December 2020). Unless the child was " ++
  "born alive, it is a miscarriage: sickness days, not maternity leave (ss.2, 33(3B))."

def paternityBefore24WeeksNote : String :=
  "By a 40-week count, this birth was before 24 weeks of pregnancy (28 until 10 December 2020). Unless the child " ++
  "was born alive, it is a miscarriage, which gives no paternity leave (ss.2, 15E(5)(a))."

def lateConfinementNote : String :=
  "This confinement is more than 6 weeks after the expected date. The Ordinance sets no limit, but check both " ++
  "dates."

def maternityServiceNote : String :=
  "If this leave began with an early confinement, count the 40 weeks to the start date set under s.12AA " ++
  "instead (s.14(2)(a)), if not already done: 40 weeks by that date makes the leave paid."

def paternityServiceNote : String :=
  "The 40 weeks are tested for each day (s.15H). Evaluate the days from the first one with 40 full weeks " ++
  "before it separately, with wages and days counted up to the start of the whole run (s.15I)."

def paternityEarlyNote : String :=
  "This leave starts before the birth. Paternity leave counts only from 4 weeks before the expected date of " ++
  "delivery (s.15E(3)(a)). Supply expected_date_of_confinement."

def paternityEarlyBirthNote : String :=
  "The child was already born, but this leave starts more than 4 weeks before the expected date. By its words, " ++
  "the period begins 4 weeks before that date even after an early birth (s.15E(3)(a)), so days before then may " ++
  "not count. If they do not, leave them out and count wages and service up to the new first day (ss.15H, 15I)."

def paternityPeriodNote : String :=
  "The days after the period in s.15E(3) are in doubt. They count only if notified under s.15F(1) for " ++
  "a rest day, holiday or annual leave, so that s.15G(4) allows the day right after it. Check them."

/-- Leave that is unpaid only because the 40 weeks of service are not complete. -/
def LeaveInput.shortOnlyOfService (inp : LeaveInput) : Bool :=
  inp.hasContinuousContract && inp.hasMedicalCertificate &&
    !serviceGateSatisfied inp.continuousEmploymentWeeks

/-- Days from a point in the pregnancy, in weeks, to an expected date at 40 weeks. -/
def daysLeftAtWeek (week : Nat) : Nat := (40 - week) * daysPerWeek

/--
  The most days that a confinement can come before the expected date without being before 24 weeks of pregnancy, or
  28 weeks until 10 December 2020 (the meaning of miscarriage in s.2). The Ordinance does not say how to count the
  weeks. An expected date at 40 weeks is the usual medical count.
-/
def miscarriageDaysBeforeExpected (day : YMD) : Nat :=
  if maternity14WeekCutoff.toKey ≤ day.toKey then daysLeftAtWeek 24 else daysLeftAtWeek 28

/--
  Maternity leave that began with a confinement so early that it may have been a miscarriage. Leave this early can
  only have started on the confinement, or validation would have rejected it.
-/
def LeaveInput.before24WeeksDoubt (inp : LeaveInput) : Bool :=
  match inp.expectedDateOfConfinement with
  | some expected =>
    decide (toDayNum inp.leaveCommencementDate + miscarriageDaysBeforeExpected inp.leaveCommencementDate <
      toDayNum expected)
  | none => false

/-- A confinement later than this is probably a mistyped date. A cautious margin, not a statutory limit. -/
def lateConfinementCheckDays : Nat := 6 * daysPerWeek

/-- Leave with a known confinement or birth more than 6 weeks after the expected date. -/
def LeaveInput.lateConfinementDoubt (inp : LeaveInput) : Bool :=
  match inp.expectedDateOfConfinement, inp.confinementOrBirthDate with
  | some expected, some actual => decide (toDayNum expected + lateConfinementCheckDays < toDayNum actual)
  | _, _ => false

/-- Maternity leave starting on the last day that s.12AA allows, so the start cannot have been set for a later one. -/
def LeaveInput.startsOnLastStatutoryDay (inp : LeaveInput) : Bool :=
  match inp.expectedDateOfConfinement with
  | some expected => toDayNum expected == toDayNum inp.leaveCommencementDate + maternityStartMinDaysBefore
  | none => false

/-- Unpaid maternity leave starting on the confinement, known or assumed, which may be before the s.12AA date. -/
def LeaveInput.maternityServiceDoubt (inp : LeaveInput) : Bool :=
  inp.shortOnlyOfService && inp.routingDate == inp.leaveCommencementDate && !inp.startsOnLastStatutoryDay

/-- Paternity leave of 2 to 5 days during which the 40th week may be completed. -/
def LeaveInput.paternityServiceDoubt (inp : LeaveInput) : Bool :=
  inp.shortOnlyOfService && decide (inp.continuousEmploymentWeeks + 1 = paidServiceGateWeeks) &&
    decide (1 < inp.toPaternityInput.effectiveDays)

/--
  Days in the period for paternity leave from the birth, which counts as day 1: 14 weeks, or 10 weeks for a
  birth before 11 December 2020 (s.15E(3)(b) and Schedule 10 s.4).
-/
def paternityPeriodDays (birth : YMD) : Nat :=
  if maternity14WeekCutoff.toKey ≤ birth.toKey then 98 else 70

/--
  Paternity leave starting before the birth, without the expected date of delivery. The period begins 4 weeks before
  that date (s.15E(3)(a)).
-/
def LeaveInput.paternityEarlyDoubt (inp : LeaveInput) : Bool :=
  decide (0 < inp.toPaternityInput.effectiveDays) && inp.expectedDateOfConfinement.isNone &&
    decide (inp.leaveCommencementDate.toKey < inp.routingDate.toKey)

/--
  Paternity leave after an early birth, but starting more than 4 weeks before the expected date. By the words of
  s.15E(3)(a) the period has not begun. Validation rejects such a start before the birth.
-/
def LeaveInput.paternityEarlyBirthDoubt (inp : LeaveInput) : Bool :=
  match inp.expectedDateOfConfinement with
  | some expected =>
    decide (0 < inp.toPaternityInput.effectiveDays) &&
      decide (toDayNum inp.leaveCommencementDate + paternityStartMaxDaysBefore < toDayNum expected)
  | none => false

/-- Paternity leave for a birth so early that it may have been a miscarriage, which gives none (s.15E(5)(a)). -/
def LeaveInput.paternityBefore24WeeksDoubt (inp : LeaveInput) : Bool :=
  match inp.expectedDateOfConfinement, inp.confinementOrBirthDate with
  | some expected, some birth => decide (toDayNum birth + miscarriageDaysBeforeExpected birth < toDayNum expected)
  | _, _ => false

/-- Paternity leave with a day after the end of that period. -/
def LeaveInput.paternityPeriodDoubt (inp : LeaveInput) : Bool :=
  let days := inp.toPaternityInput.effectiveDays
  decide (0 < days) &&
    decide (Cap117.StampingRollover.toDayNum inp.routingDate + paternityPeriodDays inp.routingDate <
      Cap117.StampingRollover.toDayNum inp.leaveCommencementDate + days)

/-- The reasons to doubt maternity or paternity leave pay, in the Python plugin's order. -/
def LeaveInput.leaveNotes (inp : LeaveInput) : List String :=
  (if inp.dateNeedsConfirming then
    [if inp.leaveType = .paternity then
        if inp.expectedDateOfConfinement.isNone then assumedBirthNote else unknownBirthNote
      else assumedDateNote] else []) ++
    match inp.leaveType with
    | .sickness => []
    | .maternity =>
      (if inp.before24WeeksDoubt then [before24WeeksNote] else []) ++
        (if inp.lateConfinementDoubt then [lateConfinementNote] else []) ++
        (if inp.maternityServiceDoubt then [maternityServiceNote] else [])
    | .paternity =>
      (if inp.paternityBefore24WeeksDoubt then [paternityBefore24WeeksNote] else []) ++
        (if inp.lateConfinementDoubt then [lateConfinementNote] else []) ++
        (if inp.paternityServiceDoubt then [paternityServiceNote] else []) ++
        (if inp.paternityEarlyDoubt then [paternityEarlyNote] else []) ++
        (if inp.paternityEarlyBirthDoubt then [paternityEarlyBirthNote] else []) ++
        (if inp.paternityPeriodDoubt then [paternityPeriodNote] else [])

/-- The tier and note for an input whose figures leave the result in doubt, as in the Python plugin. -/
def LeaveInput.stepDown (inp : LeaveInput) : Option (String × String) :=
  if inp.leaveType = .sickness then
    if inp.toSicknessInput.balanceNeedsRecord then
      some ("tier1_official_vectors", balanceNeedsRecordNote)
    else if inp.toSicknessInput.splitNeedsRecord then
      some ("tier2_boundary_swept", splitNeedsRecordNote)
    else none
  else
    match inp.leaveNotes with
    | [] => none
    | notes => some ("tier1_official_vectors", " ".intercalate notes)

private theorem maternity_doubt (inp : LeaveInput) (hl : inp.leaveType = .maternity) :
    inp.stepDown.isSome = (inp.dateNeedsConfirming || inp.before24WeeksDoubt || inp.maternityServiceDoubt ||
      inp.lateConfinementDoubt) := by
  simp only [LeaveInput.stepDown, LeaveInput.leaveNotes, hl]
  cases inp.dateNeedsConfirming <;> cases inp.before24WeeksDoubt <;> cases inp.maternityServiceDoubt <;>
    cases inp.lateConfinementDoubt <;> simp

/--
  Theorem 26 (leaving out the actual date never makes a receipt look more certain):
  if maternity or paternity leave is in doubt with the actual date, it is still in doubt without it. The one
  exception is a doubt about that date itself, because it is more than 6 weeks after the expected one.
-/
theorem leave_without_the_actual_date_is_never_more_certain (inp : LeaveInput)
    (h : inp.leaveType ≠ .sickness) (hDoubt : inp.stepDown.isSome = true)
    (hDate : inp.lateConfinementDoubt = false) :
    ({ inp with confinementOrBirthDate := none } : LeaveInput).stepDown.isSome = true := by
  cases hl : inp.leaveType with
  | sickness => exact absurd hl h
  | paternity => simp [LeaveInput.stepDown, LeaveInput.leaveNotes, LeaveInput.dateNeedsConfirming]
  | maternity =>
    rw [maternity_doubt inp hl] at hDoubt
    rw [← hl, maternity_doubt { inp with confinementOrBirthDate := none } hl]
    simp only [hDate, Bool.or_false, Bool.or_eq_true] at hDoubt ⊢
    refine Or.inl (hDoubt.imp (Or.imp (fun h1 => ?_) (fun h1 => h1)) (fun h1 => ?_))
    · simp_all [LeaveInput.dateNeedsConfirming]
    · simp_all [LeaveInput.maternityServiceDoubt, LeaveInput.shortOnlyOfService, LeaveInput.routingDate,
        LeaveInput.startsOnLastStatutoryDay]

/--
  Theorem 27 (paternity leave raises no doubt only inside the part of the s.15E(3) period that the inputs show):
  the birth is known and, if any day is taken, the first day is on or after the birth or, if the expected date is given,
  no more than 4 weeks before that date. The last day is within the 14 weeks from the birth (10 weeks for a birth before
  11 December 2020).
-/
theorem paternity_leave_without_doubt_is_within_the_statutory_period (inp : LeaveInput)
    (hl : inp.leaveType = .paternity) (h : inp.stepDown = none) :
    ∃ birth, inp.confinementOrBirthDate = some birth ∧
      (0 < inp.toPaternityInput.effectiveDays →
        (match inp.expectedDateOfConfinement with
          | none => birth.toKey ≤ inp.leaveCommencementDate.toKey
          | some expected => toDayNum expected ≤ toDayNum inp.leaveCommencementDate + 28) ∧
          Cap117.StampingRollover.toDayNum inp.leaveCommencementDate + inp.toPaternityInput.effectiveDays ≤
            Cap117.StampingRollover.toDayNum birth +
              (if 20201211 ≤ birth.toKey then 98 else 70)) := by
  have hNotes : inp.leaveNotes = [] := by
    cases hn : inp.leaveNotes with
    | nil => rfl
    | cons a as => simp [LeaveInput.stepDown, hl, hn] at h
  cases hc : inp.confinementOrBirthDate with
  | none => simp [LeaveInput.leaveNotes, LeaveInput.dateNeedsConfirming, hl, hc] at hNotes
  | some birth =>
    refine ⟨birth, rfl, fun hDays => ?_⟩
    have hr : inp.routingDate = birth := by simp [LeaveInput.routingDate, hc]
    have hEarly : inp.paternityEarlyDoubt = false := by
      cases he : inp.paternityEarlyDoubt with
      | false => rfl
      | true => simp [LeaveInput.leaveNotes, hl, he] at hNotes
    have hLate : inp.paternityPeriodDoubt = false := by
      cases he : inp.paternityPeriodDoubt with
      | false => rfl
      | true => simp [LeaveInput.leaveNotes, hl, he] at hNotes
    have hEarlyBirth : inp.paternityEarlyBirthDoubt = false := by
      cases he : inp.paternityEarlyBirthDoubt with
      | false => rfl
      | true => simp [LeaveInput.leaveNotes, hl, he] at hNotes
    have hKey : maternity14WeekCutoff.toKey = 20201211 := by decide
    simp only [LeaveInput.paternityPeriodDoubt, hr, hDays, decide_true, Bool.true_and,
      decide_eq_false_iff_not, paternityPeriodDays, hKey] at hLate
    refine ⟨?_, by omega⟩
    cases hE : inp.expectedDateOfConfinement with
    | none =>
      simp only [LeaveInput.paternityEarlyDoubt, hE, hr, hDays, decide_true, Bool.true_and, Option.isNone_none,
        decide_eq_false_iff_not] at hEarly
      simpa using hEarly
    | some expected =>
      simp only [LeaveInput.paternityEarlyBirthDoubt, hE, hDays, decide_true, Bool.true_and,
        decide_eq_false_iff_not] at hEarlyBirth
      simp only [paternityStartMaxDaysBefore, daysPerWeek] at hEarlyBirth
      simpa using hEarlyBirth

/-! ### Maternity leave with an expected date of confinement -/

/--
  Further leave after a confinement later than expected (s.12(2)(b)): the days after the expected date, up to and
  including the confinement. No statutory leave arises without a continuous contract (s.12(1)). Otherwise the
  number is unknown until both dates are given.
-/
def LeaveInput.lateConfinementDays (inp : LeaveInput) : Option Nat :=
  if inp.hasContinuousContract then
    match inp.expectedDateOfConfinement, inp.confinementOrBirthDate with
    | some expected, some actual => some (toDayNum actual - toDayNum expected)
    | _, _ => none
  else some 0

/--
  s.12(2)(a), in day numbers: the first day of the basic leave is the start set under s.12AA, or the day of a
  confinement before it.
-/
def firstDayOfBasicLeave (planned : Nat) : Option Nat → Nat
  | some confinement => if confinement < planned then confinement else planned
  | none => planned

/-- The first day of leave and any confinement are real dates. The CLI does not read any others. -/
def LeaveInput.DatesAreReal (inp : LeaveInput) : Prop :=
  (ValidYMD inp.leaveCommencementDate ∧ 0 < inp.leaveCommencementDate.year) ∧
    ∀ d, inp.confinementOrBirthDate = some d → ValidYMD d ∧ 0 < d.year

/-- For real dates, the check against a known confinement can be read in day numbers. -/
private theorem starts_after_confinement_iff (inp : LeaveInput) (actual : YMD) (hReal : inp.DatesAreReal)
    (hA : inp.confinementOrBirthDate = some actual) :
    inp.startsAfterConfinement = true ↔ toDayNum actual < toDayNum inp.leaveCommencementDate := by
  obtain ⟨hStart, hActual⟩ := hReal
  have hA' := hActual actual hA
  simp only [LeaveInput.startsAfterConfinement, hA, decide_eq_true_eq]
  exact date_keys_and_day_numbers_have_the_same_order _ _ hA'.2 hStart.2 hA'.1 hStart.1

private theorem maternity_accepted_iff (inp : LeaveInput) (hFields : validateLeaveFields inp = .ok ())
    (hl : inp.leaveType = .maternity) :
    validateLeaveInput inp = .ok () ↔
      inp.startsAfterConfinement = false ∧ inp.startsTooLate = false ∧ inp.startsTooEarly = false := by
  have hv : validateLeaveInput inp = validateLeaveFacts inp := by
    simp [validateLeaveInput, hFields, bind, Except.bind]
  rw [hv]
  cases h1 : inp.startsAfterConfinement <;> cases h2 : inp.startsTooLate <;> cases h3 : inp.startsTooEarly <;>
    simp [validateLeaveFacts, hl, h1, h2, h3]

/--
  Theorem 28 (with an expected date, a start is accepted exactly when the Ordinance gives it): once the field checks
  pass, the first day of maternity leave is accepted exactly when s.12(2)(a) gives it for some start date that s.12AA
  allows, 2 to 4 weeks before the expected date of confinement. Any but the first of those dates needs the employer's
  agreement, which is not an input.
-/
theorem maternity_start_accepted_iff_s12_gives_it_for_a_s12AA_date (inp : LeaveInput) (expected : YMD)
    (hFields : validateLeaveFields inp = .ok ()) (hReal : inp.DatesAreReal) (hl : inp.leaveType = .maternity)
    (hE : inp.expectedDateOfConfinement = some expected) :
    validateLeaveInput inp = .ok () ↔
      ∃ planned, planned + 14 ≤ toDayNum expected ∧ toDayNum expected ≤ planned + 28 ∧
        toDayNum inp.leaveCommencementDate =
          firstDayOfBasicLeave planned (inp.confinementOrBirthDate.map toDayNum) := by
  rw [maternity_accepted_iff inp hFields hl]
  cases hA : inp.confinementOrBirthDate with
  | none =>
    simp only [LeaveInput.startsAfterConfinement, LeaveInput.startsTooLate, LeaveInput.startsTooEarly,
      LeaveInput.startsOnConfinement, hA, hE, Option.map_none, firstDayOfBasicLeave, Bool.not_false, Bool.and_true,
      decide_eq_false_iff_not, true_and]
    simp only [maternityStartMinDaysBefore, maternityStartMaxDaysBefore, daysPerWeek]
    constructor
    · intro h
      exact ⟨toDayNum inp.leaveCommencementDate, by omega, by omega, rfl⟩
    · rintro ⟨planned, h1, h2, h3⟩
      omega
  | some actual =>
    have hAfter := starts_after_confinement_iff inp actual hReal hA
    have hOn : inp.startsOnConfinement = true ↔ toDayNum actual = toDayNum inp.leaveCommencementDate := by
      simp [LeaveInput.startsOnConfinement, hA]
    simp only [LeaveInput.startsTooLate, LeaveInput.startsTooEarly, hE, Option.map_some, firstDayOfBasicLeave,
      Bool.and_eq_false_iff, decide_eq_false_iff_not, Bool.not_eq_eq_eq_not, Bool.not_false]
    rw [hOn, ← Bool.not_eq_true, hAfter]
    simp only [maternityStartMinDaysBefore, maternityStartMaxDaysBefore, daysPerWeek]
    generalize toDayNum inp.leaveCommencementDate = s
    generalize toDayNum actual = a
    generalize toDayNum expected = e
    constructor
    · rintro ⟨h1, h2, h3⟩
      by_cases hEarly : s + 28 < e
      · exact ⟨e - 14, by omega, by omega, by split <;> omega⟩
      · exact ⟨s, by omega, by omega, by split <;> omega⟩
    · rintro ⟨planned, h1, h2, h3⟩
      split at h3 <;> omega

/--
  Theorem 29 (a late confinement adds unpaid leave and changes nothing else): under a continuous contract, the further
  leave of s.12(2)(b) runs from the day after the expected date to the confinement, and there is none if the
  confinement is not late. Without a continuous contract there is none. The expected date never changes a
  calculated field, and at most the 14 weeks of s.12(2)(a) are paid, however late the confinement is (s.14(2)). Under a
  continuous contract, the dates are in doubt exactly when there are more than 42 extra days. That is this tool's margin,
  not a legal limit.
-/
theorem late_confinement_extends_leave_by_the_days_late_without_pay (inp : LeaveInput) :
    (∀ expected actual, inp.expectedDateOfConfinement = some expected →
        inp.confinementOrBirthDate = some actual → inp.hasContinuousContract = true →
        ∃ days, inp.lateConfinementDays = some days ∧
          (toDayNum actual ≤ toDayNum expected → days = 0) ∧
          (toDayNum expected < toDayNum actual → toDayNum expected + days = toDayNum actual) ∧
          (inp.lateConfinementDoubt = true ↔ 42 < days)) ∧
      (inp.leaveType = .maternity → inp.lateConfinementDoubt = true → inp.stepDown.isSome = true) ∧
      (inp.confinementOrBirthDate = none → inp.hasContinuousContract = true → inp.lateConfinementDays = none) ∧
      (inp.hasContinuousContract = false → inp.lateConfinementDays = some 0) ∧
      (∀ other, evalLeave { inp with expectedDateOfConfinement := other } = evalLeave inp) ∧
      (inp.leaveType = .maternity → (evalLeave inp).paidDays ≤ 14 * 7) := by
  refine ⟨fun expected actual hE hA hc => ?_, fun hl h => by simp [maternity_doubt inp hl, h], fun hA hc => ?_,
    fun hc => ?_, fun _ => rfl, fun hl => ?_⟩
  · refine ⟨toDayNum actual - toDayNum expected, by simp [LeaveInput.lateConfinementDays, hc, hE, hA],
      by omega, by omega, ?_⟩
    simp only [LeaveInput.lateConfinementDoubt, hE, hA, decide_eq_true_eq]
    simp only [lateConfinementCheckDays, daysPerWeek]
    omega
  · cases hE : inp.expectedDateOfConfinement <;> simp [LeaveInput.lateConfinementDays, hc, hE, hA]
  · simp [LeaveInput.lateConfinementDays, hc]
  · have hPaid := MaternityInput.paidDays_le inp.toMaternityInput
    have hMax := (MaternityRegime.weeks1To10_le_totalDays inp.toMaternityInput.regime).2
    have hEval : (evalLeave inp).paidDays = inp.toMaternityInput.paidDays := by
      simp [evalLeave, hl, evalMaternity]
    unfold maternityTotalDaysPost20201211 at hMax
    omega

private theorem days_in_month_le_31 (y m : Nat) : daysInMonth y m ≤ 31 := by
  unfold daysInMonth
  split <;> first | omega | (split <;> omega)

private theorem real_dates_with_the_same_day_number_are_equal (a b : YMD) (hA : ValidYMD a ∧ 0 < a.year)
    (hB : ValidYMD b ∧ 0 < b.year) (h : toDayNum a = toDayNum b) : a = b := by
  have h1 := date_keys_and_day_numbers_have_the_same_order a b hA.2 hB.2 hA.1 hB.1
  have h2 := date_keys_and_day_numbers_have_the_same_order b a hB.2 hA.2 hB.1 hA.1
  rcases a with ⟨y₁, m₁, d₁⟩
  rcases b with ⟨y₂, m₂, d₂⟩
  obtain ⟨⟨a1, a2, a3, a4⟩, -⟩ := hA
  obtain ⟨⟨b1, b2, b3, b4⟩, -⟩ := hB
  have hLen₁ := days_in_month_le_31 y₁ m₁
  have hLen₂ := days_in_month_le_31 y₂ m₂
  simp only [YMD.toKey] at h1 h2 a1 a2 a3 a4 b1 b2 b3 b4
  have hKeys : y₁ * 10000 + m₁ * 100 + d₁ = y₂ * 10000 + m₂ * 100 + d₂ := by omega
  have hy : y₁ = y₂ := by omega
  have hm : m₁ = m₂ := by omega
  have hd : d₁ = d₂ := by omega
  rw [hy, hm, hd]

/--
  Theorem 30 (the 24-week note appears exactly when it should): for accepted maternity leave with both dates, the
  receipt raises this doubt exactly when the confinement was before 24 weeks of pregnancy (28 until 10 December 2020),
  counting 40 weeks to the expected date. It may then have been a miscarriage (s.2), so the result is never certain.
-/
theorem confinement_before_24_weeks_is_in_doubt_exactly (inp : LeaveInput) (expected actual : YMD)
    (hFields : validateLeaveFields inp = .ok ()) (hAccepted : validateLeaveInput inp = .ok ())
    (hReal : inp.DatesAreReal) (hl : inp.leaveType = .maternity)
    (hE : inp.expectedDateOfConfinement = some expected) (hA : inp.confinementOrBirthDate = some actual) :
    (inp.before24WeeksDoubt = true ↔
        toDayNum actual + (if 20201211 ≤ actual.toKey then 16 * 7 else 12 * 7) < toDayNum expected) ∧
      (inp.before24WeeksDoubt = true → inp.stepDown.isSome = true) := by
  refine ⟨?_, fun h => by simp [maternity_doubt inp hl, h]⟩
  obtain ⟨hAfter, -, hWindow⟩ := (maternity_accepted_iff inp hFields hl).mp hAccepted
  have hDays := starts_after_confinement_iff inp actual hReal hA
  have hKey : maternity14WeekCutoff.toKey = 20201211 := by decide
  have hOn : inp.startsOnConfinement = true → actual = inp.leaveCommencementDate := by
    intro h
    simp only [LeaveInput.startsOnConfinement, hA, beq_iff_eq] at h
    exact real_dates_with_the_same_day_number_are_equal _ _ (hReal.2 actual hA) hReal.1 h
  simp only [hAfter, Bool.false_eq_true, false_iff] at hDays
  simp only [LeaveInput.startsAfterConfinement, hA, decide_eq_false_iff_not] at hAfter
  simp only [LeaveInput.startsTooEarly, hE, Bool.and_eq_false_iff, decide_eq_false_iff_not,
    Bool.not_eq_eq_eq_not, Bool.not_false] at hWindow
  simp only [LeaveInput.before24WeeksDoubt, hE, decide_eq_true_eq]
  simp only [miscarriageDaysBeforeExpected, hKey, daysLeftAtWeek, daysPerWeek, maternityStartMaxDaysBefore]
    at hWindow ⊢
  constructor
  · intro h
    have hSame : actual = inp.leaveCommencementDate := by
      rcases hWindow with hNear | hStart
      · split at h <;> omega
      · exact hOn hStart
    rw [hSame]
    exact h
  · intro h
    split at h <;> split <;> omega

/--
  Theorem 31 (the 40-week note appears exactly when a later s.12AA date is possible): with an expected date, accepted
  maternity leave that falls short only of the 40 weeks is in doubt exactly when s.12AA allows a later start date for
  which the confinement, known or assumed, still gives the same first day. The 40 weeks count to that later date
  (s.14(2)(a)). The note does not look at whether the few extra weeks would be enough.
-/
theorem maternity_service_doubt_iff_a_later_s12AA_date_gives_the_same_start (inp : LeaveInput) (expected : YMD)
    (hFields : validateLeaveFields inp = .ok ()) (hAccepted : validateLeaveInput inp = .ok ())
    (hReal : inp.DatesAreReal) (hl : inp.leaveType = .maternity)
    (hE : inp.expectedDateOfConfinement = some expected) :
    inp.maternityServiceDoubt = true ↔
      inp.shortOnlyOfService = true ∧
        ∃ planned, toDayNum inp.leaveCommencementDate < planned ∧
          planned + 14 ≤ toDayNum expected ∧ toDayNum expected ≤ planned + 28 ∧
            toDayNum inp.leaveCommencementDate =
              firstDayOfBasicLeave planned (some (toDayNum inp.routingDate)) := by
  have hLatest := ((maternity_accepted_iff inp hFields hl).mp hAccepted).2.1
  simp only [LeaveInput.startsTooLate, hE, decide_eq_false_iff_not] at hLatest
  have hLast : inp.startsOnLastStatutoryDay = false ↔
      toDayNum expected ≠ toDayNum inp.leaveCommencementDate + maternityStartMinDaysBefore := by
    simp [LeaveInput.startsOnLastStatutoryDay, hE]
  simp only [LeaveInput.maternityServiceDoubt, Bool.and_eq_true, Bool.not_eq_eq_eq_not, Bool.not_true, hLast,
    beq_iff_eq, and_assoc, firstDayOfBasicLeave]
  simp only [maternityStartMinDaysBefore, daysPerWeek] at hLatest ⊢
  refine and_congr_right fun _ => ?_
  constructor
  · rintro ⟨hSame, hNot⟩
    rw [hSame]
    exact ⟨toDayNum expected - 14, by omega, by omega, by omega, by split <;> omega⟩
  · rintro ⟨planned, h1, h2, h3, h4⟩
    refine ⟨?_, by omega⟩
    split at h4
    · cases hA : inp.confinementOrBirthDate with
      | none => simp [LeaveInput.routingDate, hA]
      | some actual =>
        have hR : inp.routingDate = actual := by simp [LeaveInput.routingDate, hA]
        rw [hR] at h4 ⊢
        exact real_dates_with_the_same_day_number_are_equal _ _ (hReal.2 actual hA) hReal.1 h4.symm
    · omega

/--
  Theorem 32 (examples for an expected date of 1 June 2026, kernel-checked): a start is accepted from 4 to 18 May, or
  on an earlier confinement that is given. A confinement on 8 June adds 7 unpaid days to the 98 paid ones, and one
  after 13 July, more than 6 weeks late, puts the dates in doubt. The first confinement that is not before 24 weeks is
  9 February. Sickness allowance does not take an expected date.
-/
theorem expected_date_examples_kernel_checked :
    let day (month day : Nat) : YMD := { year := 2026, month := month, day := day }
    let leave (start : YMD) (confinement : Option YMD) : LeaveInput := {
      leaveType := .maternity
      leaveCommencementDate := start
      confinementOrBirthDate := confinement
      expectedDateOfConfinement := some (day 6 1)
      adw := { totalWages12mCents := 36500000 }
    }
    let late := leave (day 5 4) (some (day 6 8))
    let early := leave (day 4 20) (some (day 4 20))
    validateLeaveInput (leave (day 5 3) none) = .error maternityTooEarlyMessage ∧
      validateLeaveInput (leave (day 5 4) none) = .ok () ∧
      validateLeaveInput (leave (day 5 18) none) = .ok () ∧
      validateLeaveInput (leave (day 5 19) none) = .error maternityTooLateMessage ∧
      validateLeaveInput (leave (day 5 19) (some (day 5 19))) = .error maternityTooLateMessage ∧
      validateLeaveInput (leave (day 4 20) none) = .error maternityTooEarlyMessage ∧
      validateLeaveInput early = .ok () ∧ early.lateConfinementDays = some 0 ∧ early.stepDown = none ∧
      validateLeaveInput late = .ok () ∧ late.lateConfinementDays = some 7 ∧ late.stepDown = none ∧
      (evalLeave late).paidDays = 98 ∧ (evalLeave late).totalStatutoryPayCents = 7840000 ∧
      (leave (day 5 4) (some (day 7 13))).stepDown = none ∧
      (leave (day 5 4) (some (day 7 14))).stepDown = some ("tier1_official_vectors", lateConfinementNote) ∧
      (leave (day 2 9) (some (day 2 9))).stepDown = none ∧
      (leave (day 2 8) (some (day 2 8))).stepDown = some ("tier1_official_vectors", before24WeeksNote) ∧
      validateLeaveInput { early with leaveType := .sickness } =
        .error "expected_date_of_confinement is only for maternity or paternity leave." := by
  dsimp only
  repeat' apply And.intro
  all_goals (set_option maxRecDepth 100000 in rfl)

/-! ### Paternity leave with an expected date of delivery -/

/--
  Theorem 33 (with an expected date, which starts of paternity leave are accepted): once the field checks pass, a start
  from 27 February 2015 for a birth from then on is accepted exactly when it is no more than 4 weeks before the expected
  date (s.15E(3)(a)), or the child is known to have been born by then.
-/
theorem paternity_start_accepted_iff_in_the_4_weeks_or_after_the_birth (inp : LeaveInput) (expected : YMD)
    (hFields : validateLeaveFields inp = .ok ()) (hl : inp.leaveType = .paternity)
    (hE : inp.expectedDateOfConfinement = some expected) :
    validateLeaveInput inp = .ok () ↔
      (20150227 ≤ inp.leaveCommencementDate.toKey ∧
          ∀ birth, inp.confinementOrBirthDate = some birth → 20150227 ≤ birth.toKey) ∧
        (toDayNum expected ≤ toDayNum inp.leaveCommencementDate + 28 ∨
          ∃ birth, inp.confinementOrBirthDate = some birth ∧
            toDayNum birth ≤ toDayNum inp.leaveCommencementDate) := by
  have hv : validateLeaveInput inp = validateLeaveFacts inp := by
    simp [validateLeaveInput, hFields, bind, Except.bind]
  have hKey : paternityCommencementFloor.toKey = 20150227 := by decide
  have hEarly : inp.paternityStartsTooEarly = true ↔
      toDayNum inp.leaveCommencementDate + 28 < toDayNum expected ∧
        ¬ ∃ birth, inp.confinementOrBirthDate = some birth ∧
          toDayNum birth ≤ toDayNum inp.leaveCommencementDate := by
    have hWeeks : paternityStartMaxDaysBefore = 28 := by decide
    rw [← hWeeks]
    cases hc : inp.confinementOrBirthDate <;>
      simp [LeaveInput.paternityStartsTooEarly, LeaveInput.startsAfterBirth, hE, hc]
  have hFloor : (inp.routingDate.toKey < 20150227 ∨ inp.leaveCommencementDate.toKey < 20150227) ↔
      ¬ (20150227 ≤ inp.leaveCommencementDate.toKey ∧
          ∀ birth, inp.confinementOrBirthDate = some birth → 20150227 ≤ birth.toKey) := by
    cases hc : inp.confinementOrBirthDate <;> simp [LeaveInput.routingDate, hc] <;> omega
  rw [hv]
  by_cases h1 : 20150227 ≤ inp.leaveCommencementDate.toKey ∧
      ∀ birth, inp.confinementOrBirthDate = some birth → 20150227 ≤ birth.toKey
  · have hs : validateLeaveFacts inp =
        if inp.paternityStartsTooEarly then .error paternityTooEarlyMessage else .ok () := by
      simp only [validateLeaveFacts, hl, hKey]
      rw [ite_eq_right fun h => hFloor.mp h h1]
    rw [hs]
    cases h2 : inp.paternityStartsTooEarly with
    | true =>
      obtain ⟨h3, h4⟩ := hEarly.mp h2
      refine ⟨fun h => (by cases h), fun h => ?_⟩
      rcases h.2 with h5 | h5
      · omega
      · exact absurd h5 h4
    | false =>
      refine ⟨fun _ => ⟨h1, ?_⟩, fun _ => rfl⟩
      by_cases h4 : ∃ birth, inp.confinementOrBirthDate = some birth ∧
          toDayNum birth ≤ toDayNum inp.leaveCommencementDate
      · exact Or.inr h4
      · refine Or.inl (Nat.le_of_not_lt fun h => ?_)
        rw [hEarly.mpr ⟨h, h4⟩] at h2
        cases h2
  · have hs : validateLeaveFacts inp = .error paternityFloorMessage := by
      simp only [validateLeaveFacts, hl, hKey]
      rw [ite_eq_left (hFloor.mpr h1)]
    rw [hs]
    exact ⟨fun h => (by cases h), fun h => absurd h.1 h1⟩

/--
  Theorem 34 (with both dates, paternity leave is certain exactly when it should be): the receipt raises no doubt exactly
  when every day taken is in the period of s.15E(3), from 4 weeks before the expected date to 14 weeks from the birth (10
  weeks for a birth before 11 December 2020), and three other checks pass. The birth was not before 24 weeks of
  pregnancy (28 until 10 December 2020) by a 40-week count, it was not more than 6 weeks after the expected date, and no
  later day of the run may reach the 40 weeks of service.
-/
theorem paternity_days_in_doubt_iff_one_is_outside_the_s15E_period (inp : LeaveInput) (expected birth : YMD)
    (hl : inp.leaveType = .paternity) (hE : inp.expectedDateOfConfinement = some expected)
    (hB : inp.confinementOrBirthDate = some birth) :
    inp.stepDown = none ↔
      (∀ n, n < inp.toPaternityInput.effectiveDays →
        toDayNum expected ≤ toDayNum inp.leaveCommencementDate + n + 28 ∧
          toDayNum inp.leaveCommencementDate + n <
            toDayNum birth + (if 20201211 ≤ birth.toKey then 14 * 7 else 10 * 7)) ∧
      toDayNum expected ≤ toDayNum birth + (if 20201211 ≤ birth.toKey then 16 * 7 else 12 * 7) ∧
      toDayNum birth ≤ toDayNum expected + 6 * 7 ∧
      inp.paternityServiceDoubt = false := by
  have hKey : maternity14WeekCutoff.toKey = 20201211 := by decide
  have hr : inp.routingDate = birth := by simp [LeaveInput.routingDate, hB]
  have hNone : inp.stepDown = none ↔
      inp.paternityBefore24WeeksDoubt = false ∧ inp.lateConfinementDoubt = false ∧
        inp.paternityServiceDoubt = false ∧ inp.paternityEarlyBirthDoubt = false ∧
          inp.paternityPeriodDoubt = false := by
    have hDate : inp.dateNeedsConfirming = false := by simp [LeaveInput.dateNeedsConfirming, hB]
    have hEarly : inp.paternityEarlyDoubt = false := by simp [LeaveInput.paternityEarlyDoubt, hE]
    simp only [LeaveInput.stepDown, LeaveInput.leaveNotes, hl, hDate, hEarly]
    cases inp.paternityBefore24WeeksDoubt <;> cases inp.lateConfinementDoubt <;>
      cases inp.paternityServiceDoubt <;> cases inp.paternityEarlyBirthDoubt <;>
        cases inp.paternityPeriodDoubt <;> simp
  rw [hNone]
  simp only [LeaveInput.paternityBefore24WeeksDoubt, LeaveInput.lateConfinementDoubt,
    LeaveInput.paternityEarlyBirthDoubt, LeaveInput.paternityPeriodDoubt, hE, hB, hr, Bool.and_eq_false_iff,
    decide_eq_false_iff_not]
  simp only [miscarriageDaysBeforeExpected, paternityPeriodDays, hKey, daysLeftAtWeek, daysPerWeek,
    lateConfinementCheckDays, paternityStartMaxDaysBefore]
  generalize inp.toPaternityInput.effectiveDays = days
  generalize toDayNum inp.leaveCommencementDate = s
  generalize toDayNum expected = e
  generalize toDayNum birth = b
  constructor
  · rintro ⟨h1, h2, h3, h4, h5⟩
    refine ⟨fun n hn => ⟨by omega, ?_⟩, ?_, by omega, h3⟩
    · split at h5 <;> split <;> omega
    · split at h1 <;> split <;> omega
  · rintro ⟨h1, h2, h3, h4⟩
    refine ⟨?_, by omega, h4, ?_, ?_⟩
    · split at h2 <;> split <;> omega
    · rcases Nat.eq_zero_or_pos days with h0 | h0
      · exact Or.inl (by omega)
      · have := (h1 0 h0).1
        exact Or.inr (by omega)
    · rcases Nat.eq_zero_or_pos days with h0 | h0
      · exact Or.inl (by omega)
      · have := (h1 (days - 1) (by omega)).2
        refine Or.inr ?_
        split at this <;> split <;> omega

/--
  Theorem 35 (examples for an expected date of 1 June 2026, kernel-checked): paternity leave before the birth is accepted
  from 4 May, and is certain once the birth is known. After a birth on 20 April, leave on that day is in doubt and leave
  from 4 May is not. For a birth on 1 June the last day is 6 September.
-/
theorem paternity_expected_date_examples_kernel_checked :
    let day (month day : Nat) : YMD := { year := 2026, month := month, day := day }
    let leave (start : YMD) (birth : Option YMD) : LeaveInput := {
      leaveType := .paternity
      leaveCommencementDate := start
      confinementOrBirthDate := birth
      expectedDateOfConfinement := some (day 6 1)
      adw := { totalWages12mCents := 36500000 }
    }
    let first := leave (day 5 4) (some (day 6 1))
    let early := leave (day 4 20) (some (day 4 20))
    validateLeaveInput first = .ok () ∧ first.stepDown = none ∧
      (evalLeave first).paidDays = 5 ∧ (evalLeave first).totalStatutoryPayCents = 400000 ∧
      validateLeaveInput (leave (day 5 3) (some (day 6 1))) = .error paternityTooEarlyMessage ∧
      validateLeaveInput (leave (day 5 3) none) = .error paternityTooEarlyMessage ∧
      validateLeaveInput (leave (day 5 4) none) = .ok () ∧
      (leave (day 5 4) none).stepDown = some ("tier1_official_vectors", unknownBirthNote) ∧
      validateLeaveInput early = .ok () ∧
      early.stepDown = some ("tier1_official_vectors", paternityEarlyBirthNote) ∧
      validateLeaveInput (leave (day 4 19) (some (day 4 20))) = .error paternityTooEarlyMessage ∧
      (leave (day 5 4) (some (day 4 20))).stepDown = none ∧
      (leave (day 9 2) (some (day 6 1))).stepDown = none ∧
      (leave (day 9 3) (some (day 6 1))).stepDown = some ("tier1_official_vectors", paternityPeriodNote) ∧
      (leave (day 5 4) (some (day 2 9))).stepDown = none ∧
      (leave (day 5 4) (some (day 2 8))).stepDown = some ("tier1_official_vectors", paternityBefore24WeeksNote) ∧
      (leave (day 5 10) (some (day 7 13))).stepDown = none ∧
      (leave (day 5 10) (some (day 7 14))).stepDown = some ("tier1_official_vectors", lateConfinementNote) := by
  dsimp only
  repeat' apply And.intro
  all_goals (set_option maxRecDepth 100000 in rfl)

/-- Tier fields. The dates the pinned facts cover are checked only in the Python tool layer. -/
def leaveReceiptTierFields (inp : LeaveInput) : List (String × String) :=
  match inp.stepDown with
  | some (tier, note) =>
    [("verification_tier", jStr tier), ("lean_theorems", jArr ([] : List String)),
      ("verification_scope_note", jStr note)]
  | none =>
    [("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr ((sicknessParentalLeaveLeanTheorems ++
        if inp.expectedDateOfConfinement.isNone then []
        else if inp.leaveType = .paternity then paternityExpectedDateLeanTheorems
        else expectedDateLeanTheorems).map jStr))]

/-- Fields that the receipt has only when an expected date of confinement is given. -/
def expectedDateFields (inp : LeaveInput) : List (String × String) :=
  match inp.expectedDateOfConfinement with
  | some expected =>
    ("expected_date_of_confinement", jStr expected.toISO) ::
      if inp.leaveType = .maternity then
        [("late_confinement_extra_unpaid_days",
          match inp.lateConfinementDays with
          | some days => jNat days
          | none => "null")]
      else []
  | none => []

/-- ASCII digits only: `String.toNat?` alone would also accept `1_000`. -/
private def parseNatStrict (label s : String) : Except String Nat :=
  match (if s.all Char.isDigit then s.toNat? else none) with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseOptNatStrict (label s : String) : Except String (Option Nat) :=
  if s == "none" then .ok none else (parseNatStrict label s).map some

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  if s == "none" then .ok none else (parseIsoStrict label s).map some

/--
  CLI handler matching:
  `hk-rules sickness-parental-leave <leave_type> <leave_commencement_date>
  <confinement_or_birth_date|none> <expected_date_of_confinement|none> <total_wages_12m_cents>
  <excluded_wages_12m_cents> <period_calendar_days> <excluded_days_12m>
  <continuous_employment_weeks> <completed_continuous_months|none> <prior_used_paid_sickness_days>
  <accumulated_paid_sickness_days_override|none> <category_1_sickness_days_override|none>
  <leave_days_requested|none> <flags>`
  where `flags` is a bitmask: `1` has_continuous_contract, `2`
  has_medical_or_statutory_certificate, `4` is_pregnancy_related_sickness.
-/
def evalSicknessParentalLeaveCli
    (leaveTypeStr dateStr actualDateStr expectedDateStr totalWagesStr exclWagesStr periodDaysStr exclDaysStr
      weeksStr monthsStr priorUsedStr overrideStr category1Str daysReqStr flagsStr : String) :
    Except String String := do
  let leaveType ←
    match parseLeaveType leaveTypeStr with
    | some t => .ok t
    | none => .error leaveTypeErrorMessage
  let commencement ← parseIsoStrict "leave_commencement_date" dateStr
  let actualDate ← parseOptIsoStrict "confinement_or_birth_date" actualDateStr
  let expectedDate ← parseOptIsoStrict "expected_date_of_confinement" expectedDateStr
  let totalWages ← parseNatStrict "total_wages_12m_cents" totalWagesStr
  let exclWages ← parseNatStrict "excluded_wages_12m_cents" exclWagesStr
  let periodDays ← parseNatStrict "period_calendar_days" periodDaysStr
  let exclDays ← parseNatStrict "excluded_days_12m" exclDaysStr
  let weeks ← parseNatStrict "continuous_employment_weeks" weeksStr
  let months ← parseOptNatStrict "completed_continuous_months" monthsStr
  let priorUsed ← parseNatStrict "prior_used_paid_sickness_days" priorUsedStr
  let override ← parseOptNatStrict "accumulated_paid_sickness_days_override" overrideStr
  let category1 ← parseOptNatStrict "category_1_sickness_days_override" category1Str
  let daysReq ← parseOptNatStrict "leave_days_requested" daysReqStr
  let flags ← parseNatStrict "flags" flagsStr
  if flags > 7 then
    .error s!"Invalid flags bitmask (0..7): {flagsStr}"
  let inp : LeaveInput := {
    leaveType := leaveType
    leaveCommencementDate := commencement
    confinementOrBirthDate := actualDate
    expectedDateOfConfinement := expectedDate
    adw := {
      totalWages12mCents := totalWages
      excludedWages12mCents := exclWages
      periodCalendarDays := periodDays
      excludedDays12m := exclDays
    }
    hasContinuousContract := flags % 2 == 1
    continuousEmploymentWeeks := weeks
    completedContinuousMonths := months.getD 12
    monthsSupplied := months.isSome
    priorUsedPaidSicknessDays := priorUsed
    accumulatedPaidSicknessDaysOverride := override
    category1SicknessDaysOverride := category1
    leaveDaysRequested := daysReq
    hasMedicalCertificate := (flags / 2) % 2 == 1
    isPregnancyRelatedSickness := (flags / 4) % 2 == 1
  }
  validateLeaveInput inp
  let r := evalLeave inp
  .ok (jObj ([
    ("ok", jBool true),
    ("rule_id", jStr "labour.cap57.sickness_maternity_paternity_pay")] ++
    leaveReceiptTierFields inp ++ [
    ("leave_type", jStr r.leaveType.toSlug),
    ("leave_commencement_date", jStr r.leaveCommencementDate.toISO),
    ("schedule_regime", jStr r.scheduleRegime),
    ("counted_wages_cents", jNat r.countedWagesCents),
    ("counted_days", jNat r.countedDays),
    ("average_daily_wage_cents", jNat r.averageDailyWageCents),
    ("daily_four_fifths_adw_cents", jNat r.dailyFourFifthsAdwCents),
    ("statutory_max_days", jNat r.statutoryMaxDays),
    ("leave_days_requested", jNat r.leaveDaysRequested),
    ("paid_leave_eligible", jBool r.paidLeaveEligible),
    ("paid_days", jNat r.paidDays),
    ("unpaid_leave_entitlement_days", jNat r.unpaidLeaveEntitlementDays),
    -- A balance recorded without the months of service says nothing about gross accrual.
    ("gross_accrued_sickness_days",
      if r.leaveType = .sickness ∧ months.isNone ∧ override.isSome then "null"
      else jNat r.grossAccruedSicknessDays),
    ("available_sickness_balance", jNat r.availableSicknessBalance),
    ("cat1_balance_days", jNat r.cat1BalanceDays),
    ("cat2_balance_days", jNat r.cat2BalanceDays),
    ("cat2_hospital_certificate_required", jBool r.cat2HospitalCertificateRequired),
    ("remaining_sickness_balance_days", jNat r.remainingSicknessBalanceDays),
    ("four_day_gate_satisfied", jBool r.fourDayGateSatisfied),
    ("service_40w_satisfied", jBool r.service40wSatisfied),
    ("is_14_week_regime", jBool r.isFourteenWeekRegime),
    ("weeks_1_to_10_days", jNat r.weeks1To10Days),
    ("weeks_11_to_14_days", jNat r.weeks11To14Days),
    ("weeks_1_to_10_pay_cents", jNat r.weeks1To10PayCents),
    ("weeks_11_to_14_uncapped_cents", jNat r.weeks11To14UncappedCents),
    ("weeks_11_to_14_capped_pay_cents", jNat r.weeks11To14CappedPayCents),
    ("weeks_11_to_14_80k_cap_applied", jBool r.weeks11To14CapApplied),
    ("total_statutory_pay_cents", jNat r.totalStatutoryPayCents),
    ("employer_net_cost_cents", jNat r.employerNetCostCents),
    ("rmlp_government_reimbursement_cents", jNat r.rmlpGovernmentReimbursementCents)
  ] ++ expectedDateFields inp))

private def runSicknessParentalLeaveCli (args : List String) : IO UInt32 := do
  let result := match args with
    | [leaveType, date, actualDate, expectedDate, totalWages, exclWages, periodDays, exclDays, weeks, months,
        priorUsed, override, category1, daysReq, flags] =>
      evalSicknessParentalLeaveCli leaveType date actualDate expectedDate totalWages exclWages periodDays exclDays
        weeks months priorUsed override category1 daysReq flags
    | _ => .error "sickness-parental-leave needs 15 arguments."
  match result with
  | .ok receipt =>
    IO.println receipt
    return 0
  | .error message =>
    IO.println (jObj [("ok", jBool false), ("error", jStr message)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("sickness-parental-leave", runSicknessParentalLeaveCli)
]

end HKRules.Rules.Cap57.SicknessParentalLeave
