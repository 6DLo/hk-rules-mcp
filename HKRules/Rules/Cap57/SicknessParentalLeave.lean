/-
  HKRules.Rules.Cap57.SicknessParentalLeave
  Clean-room formalization of Employment Ordinance (Cap. 57) Part V sickness allowance (Issue #161),
  mirroring the sickness branch of `hk_sickness_parental_leave_eval` in
  `server/rules/cap57_sickness_maternity_paternity.py` (paired Python Issue #151):
  - 12-month 4/5ths average daily wage (ADW) kernel shared by the sickness, maternity and paternity
    leave pay evaluators: counted wages and counted days exclude statutory excluded periods, and
    `n` days of 4/5ths ADW pay are computed in one exact integer division
    `countedWages * 4 * n / (countedDays * 5)` (no per-day truncation loss).
  - Paid sickness day accrual: 2 days per completed month for months 1 to 12, 4 days per completed
    month thereafter, net of days already used, capped at a 120-day accumulated balance
    (category 1 up to 36 days, category 2 up to 84 days).
  - 4-consecutive-day gate for sickness allowance, with the pregnancy-related carve-out
    (pregnancy checkup, post-confinement or miscarriage sickness days are payable from day 1).

  Maternity (14-week HK$80,000 weeks 11 to 14 cap / RMLP) and paternity (5-day / 3-day) branches,
  the 40-week service gate and the CLI subcommand are left for follow-up work on Issue #161.
-/

import HKRules.Kernel.Money

namespace HKRules.Rules.Cap57.SicknessParentalLeave

open HKRules.Kernel.Money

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

/-- Validate the ADW inputs with the same bounds and messages as the Python plugin. -/
def validateAdwInput (a : AdwInput) : Except String Unit := do
  if a.totalWages12mCents > maxWageCents then
    .error "Field 'total_wages_12m_cents' out of range (0..1000000000000000)."
  if a.excludedWages12mCents > maxWageCents then
    .error "Field 'excluded_wages_12m_cents' out of range (0..1000000000000000)."
  if a.periodCalendarDays < 1 || a.periodCalendarDays > 366 then
    .error "Field 'period_calendar_days' out of range (1..366)."
  if a.excludedDays12m > 365 then
    .error "Field 'excluded_days_12m' out of range (0..365)."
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
  priorUsedPaidSicknessDays : Nat := 0
  accumulatedPaidSicknessDaysOverride : Option Nat := none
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
    inp.hasContinuousContract && inp.hasMedicalCertificate && gate && decide (available > 0)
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
    cat1BalanceDays := min category1MaxDays available
    cat2BalanceDays := available - category1MaxDays
    remainingSicknessBalanceDays := available - paidDays
    fourDayGateSatisfied := gate
    paidLeaveEligible := eligible
    paidDays := paidDays
    totalStatutoryPayCents := pay
    employerNetCostCents := pay
  }

/-- Validate sickness inputs with the same bounds and messages as the Python plugin. -/
def validateSicknessInput (inp : SicknessInput) : Except String Unit := do
  validateAdwInput inp.adw
  if inp.completedContinuousMonths > 1200 then
    .error "Field 'completed_continuous_months' out of range (0..1200)."
  if inp.priorUsedPaidSicknessDays > 10000 then
    .error "Field 'prior_used_paid_sickness_days' out of range (0..10000)."
  if let some o := inp.accumulatedPaidSicknessDaysOverride then
    if o > 120 then
      .error "Field 'accumulated_paid_sickness_days_override' out of range (0..120)."
  if let some d := inp.leaveDaysRequested then
    if d > 120 then
      .error "Field 'leave_days_requested' out of range (0..120)."
  .ok ()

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
  carve-out, with a continuous contract, a certificate and a sufficient balance, every requested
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
        inp.hasMedicalCertificate = true → 1 ≤ r.leaveDaysRequested →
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
  · intro hp hc hm h1 hle
    have hg : fourDayGateSatisfied inp.daysRequested inp.isPregnancyRelatedSickness = true :=
      hG.mpr (Or.inr ⟨hp, h1⟩)
    have hpos : 0 < inp.availableBalance := by omega
    have hmin : min inp.daysRequested inp.availableBalance = inp.daysRequested := by omega
    simp [hc, hm, hg, hpos, hmin]

/--
  Theorem 4 (category 1 / category 2 partition and balance conservation):
  category 1 and category 2 balances partition the available balance within their 36-day and
  84-day ceilings, paid days never exceed the days requested or the available balance, and paid
  days plus the remaining balance always equal the available balance.
-/
theorem sickness_categories_partition_and_balance_conservation (inp : SicknessInput) :
    let r := evalSickness inp
    r.cat1BalanceDays + r.cat2BalanceDays = r.availableSicknessBalance ∧
      r.cat1BalanceDays ≤ category1MaxDays ∧
      r.cat2BalanceDays ≤ category2MaxDays ∧
      r.paidDays ≤ r.leaveDaysRequested ∧
      r.paidDays ≤ r.availableSicknessBalance ∧
      r.paidDays + r.remainingSicknessBalanceDays = r.availableSicknessBalance := by
  have hcap := (sickness_balance_capped_at_120_and_monotone inp 0 0 0 0).1
  dsimp only [evalSickness]
  unfold category1MaxDays category2MaxDays totalAccumulationCapDays at *
  split <;> omega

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

end HKRules.Rules.Cap57.SicknessParentalLeave
