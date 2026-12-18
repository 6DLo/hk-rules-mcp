/-
  HKRules.Rules.Cap485.MpfContribution
  Clean-room formalization of Mandatory Provident Fund Schemes Ordinance (Cap. 485)
  s.7A(7) (enrolled regular employees), s.7AA(7)(a) (unenrolled employees), and Schedules 2 & 3:
  - HK$7,100 monthly minimum relevant income (employee HK$0, employer 5%)
  - HK$7,100 to HK$30,000 monthly relevant income (5% each, half-up to nearest HK cent)
  - Above HK$30,000 monthly relevant income (capped at HK$1,500 each)
  - 30-day employee-only new-hire contribution holiday across calendar-month wage periods
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap485.MpfContribution

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Rules.Cap117.StampingRollover

def minRi : Cents := 710000
def maxRi : Cents := 3000000
def maxCap : Cents := 150000

/-- Normalize a calendar date to the first day of its calendar-month wage period. -/
def periodMonthStart (d : YMD) : YMD :=
  { year := d.year, month := d.month, day := 1 }

/-- First day of the next Gregorian calendar month. -/
def nextMonthFirst (d : YMD) : YMD :=
  if d.month == 12 then
    { year := d.year + 1, month := 1, day := 1 }
  else
    { year := d.year, month := d.month + 1, day := 1 }

/-- 5% mandatory contribution rounded half-up to the nearest Hong Kong cent. -/
def pctHalfUp5 (c : Nat) : Nat :=
  (c * 5 + 50) / 100

/--
  Cap. 485 s.7A(7) / s.7AA(7)(a) 30-day employee-only contribution holiday check:
  exempts the first 30 days of employment and any calendar-month wage period commencing
  on or before the 30th day of employment (`addDays startDt 29`).
-/
def isEmployeeOnHoliday (contributionPeriodStartDate : YMD) (employmentStartDate : Option YMD) : Bool :=
  let pStart := periodMonthStart contributionPeriodStartDate
  match employmentStartDate with
  | none => false
  | some startDt =>
    let thirtiethDay := addDays startDt 29
    YMD.le pStart thirtiethDay

/-- First calendar-month wage period on which employee mandatory contributions commence. -/
def evalResumeDate (employmentStartDate : Option YMD) : Option YMD :=
  match employmentStartDate with
  | none => none
  | some startDt =>
    let thirtiethDay := addDays startDt 29
    some (nextMonthFirst { year := thirtiethDay.year, month := thirtiethDay.month, day := 1 })

/-- Employer mandatory contribution in exact HK cents (payable from day 1 with no minimum RI floor). -/
def evalEmployerMandatoryCents (monthlyRelevantIncomeCents : Cents) : Cents :=
  if monthlyRelevantIncomeCents < minRi then
    pctHalfUp5 monthlyRelevantIncomeCents
  else if monthlyRelevantIncomeCents ≤ maxRi then
    pctHalfUp5 monthlyRelevantIncomeCents
  else
    maxCap

/-- Employee mandatory contribution in exact HK cents (subject to HK$7,100 floor and 30-day holiday). -/
def evalEmployeeMandatoryCents (monthlyRelevantIncomeCents : Cents) (employeeOnHoliday : Bool) : Cents :=
  if employeeOnHoliday then
    0
  else if monthlyRelevantIncomeCents < minRi then
    0
  else if monthlyRelevantIncomeCents ≤ maxRi then
    pctHalfUp5 monthlyRelevantIncomeCents
  else
    maxCap

def mpfRegimeApplied : String :=
  "Cap. 485 MPFSO Mandatory Contributions for Regular Employees (aged 18-64, calendar-month " ++
    "wage period: HK$7,100 min / HK$30,000 max RI, 5% each capped at HK$1,500; s.7A(7) (enrolled) " ++
    "& s.7AA(7)(a) (unenrolled) 30-day employee-only new-hire holiday)"

def holidayStaleWeightWarning : String :=
  "Cap. 485 s.7A(7) (enrolled regular employees) and s.7AA(7) (unenrolled employees) exempt " ++
    "the employee (not the employer) from mandatory MPF for the first 30 days of employment " ++
    "and any calendar-month wage period commencing on or before day 30."

def belowMinStaleWeightWarning : String :=
  "Monthly relevant income below HK$7,100 (Cap. 485 Schedule 2) exempts the employee " ++
    "from mandatory MPF while the employer must still contribute 5%."

structure MpfResult where
  relevantIncomeCents : Cents
  employmentStartDate : Option YMD
  contributionPeriod : YMD
  employeeContributionHoliday : Bool
  employeeContributionsResume : Option YMD
  employeeMandatoryContributionCents : Cents
  employerMandatoryContributionCents : Cents
  totalMandatoryContributionCents : Cents
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-- Evaluate monthly mandatory MPF contributions for a regular employee aged 18-64 on a calendar-month wage period. -/
def evalMpf
    (monthlyRelevantIncomeCents : Cents)
    (contributionPeriodStartDate : YMD)
    (employmentStartDate : Option YMD := none) : MpfResult :=
  let pStart := periodMonthStart contributionPeriodStartDate
  let employeeOnHoliday := isEmployeeOnHoliday contributionPeriodStartDate employmentStartDate
  let resumeDate := evalResumeDate employmentStartDate
  let employerCents := evalEmployerMandatoryCents monthlyRelevantIncomeCents
  let employeeCents := evalEmployeeMandatoryCents monthlyRelevantIncomeCents employeeOnHoliday
  let warning :=
    if employeeOnHoliday && decide (monthlyRelevantIncomeCents ≥ minRi) then
      some holidayStaleWeightWarning
    else if decide (0 < monthlyRelevantIncomeCents && monthlyRelevantIncomeCents < minRi) then
      some belowMinStaleWeightWarning
    else
      none
  {
    relevantIncomeCents := monthlyRelevantIncomeCents
    employmentStartDate := employmentStartDate
    contributionPeriod := pStart
    employeeContributionHoliday := employeeOnHoliday
    employeeContributionsResume := resumeDate
    employeeMandatoryContributionCents := employeeCents
    employerMandatoryContributionCents := employerCents
    totalMandatoryContributionCents := employeeCents + employerCents
    staleWeightWarning := warning
  }

private theorem pctHalfUp5_monotone {a b : Nat} (h : a ≤ b) :
    pctHalfUp5 a ≤ pctHalfUp5 b := by
  unfold pctHalfUp5
  have hAdd : a * 5 + 50 ≤ b * 5 + 50 := by omega
  exact Nat.div_le_div_right hAdd

private theorem pctHalfUp5_le_maxCap {c : Nat} (h : c ≤ maxRi) :
    pctHalfUp5 c ≤ maxCap := by
  have hMono : pctHalfUp5 c ≤ pctHalfUp5 maxRi := pctHalfUp5_monotone h
  have hAtMax : pctHalfUp5 maxRi = maxCap := by decide
  rw [hAtMax] at hMono
  exact hMono

private theorem evalEmployerMandatoryCents_le_maxCap (c : Cents) :
    evalEmployerMandatoryCents c ≤ maxCap := by
  unfold evalEmployerMandatoryCents
  by_cases h1 : c < minRi
  · simp only [h1, ↓reduceIte]
    have hLe : c ≤ maxRi := by unfold minRi maxRi Cents at *; omega
    exact pctHalfUp5_le_maxCap hLe
  · simp only [h1, ↓reduceIte]
    by_cases h2 : c ≤ maxRi
    · simp only [h2, ↓reduceIte]
      exact pctHalfUp5_le_maxCap h2
    · simp only [h2, ↓reduceIte]
      exact Nat.le_refl maxCap

private theorem evalEmployee_le_evalEmployer (c : Cents) (hol : Bool) :
    evalEmployeeMandatoryCents c hol ≤ evalEmployerMandatoryCents c := by
  unfold evalEmployeeMandatoryCents evalEmployerMandatoryCents
  cases hol with
  | true =>
    simp
  | false =>
    dsimp
    by_cases h1 : c < minRi
    · simp [h1]
    · simp only [h1, ↓reduceIte]
      by_cases h2 : c ≤ maxRi <;> simp [h2]

private theorem evalEmployerMandatoryCents_monotone {a b : Cents} (h : a ≤ b) :
    evalEmployerMandatoryCents a ≤ evalEmployerMandatoryCents b := by
  have hCollapse (x : Cents) :
      evalEmployerMandatoryCents x = if x ≤ maxRi then pctHalfUp5 x else maxCap := by
    unfold evalEmployerMandatoryCents
    by_cases hx1 : x < minRi
    · have hx2 : x ≤ maxRi := by unfold minRi maxRi Cents at *; omega
      simp [hx1, hx2]
    · simp [hx1]
  rw [hCollapse a, hCollapse b]
  by_cases ha : a ≤ maxRi
  · simp only [ha, ↓reduceIte]
    by_cases hb : b ≤ maxRi
    · simp only [hb, ↓reduceIte]
      exact pctHalfUp5_monotone h
    · simp only [hb, ↓reduceIte]
      exact pctHalfUp5_le_maxCap ha
  · have hb : ¬ (b ≤ maxRi) := by unfold maxRi Cents at *; omega
    simp [ha, hb]

private theorem evalEmployeeMandatoryCents_monotone {a b : Cents} (hol : Bool) (h : a ≤ b) :
    evalEmployeeMandatoryCents a hol ≤ evalEmployeeMandatoryCents b hol := by
  unfold evalEmployeeMandatoryCents
  cases hol with
  | true =>
    simp
  | false =>
    dsimp
    by_cases ha1 : a < minRi
    · simp [ha1]
    · have hb1 : ¬ (b < minRi) := by unfold minRi Cents at *; omega
      simp only [ha1, hb1, ↓reduceIte]
      by_cases ha2 : a ≤ maxRi
      · simp only [ha2, ↓reduceIte]
        by_cases hb2 : b ≤ maxRi
        · simp only [hb2, ↓reduceIte]
          exact pctHalfUp5_monotone h
        · simp only [hb2, ↓reduceIte]
          exact pctHalfUp5_le_maxCap ha2
      · have hb2 : ¬ (b ≤ maxRi) := by unfold maxRi Cents at *; omega
        simp [ha2, hb2]

/-- Theorem 1: Both employee and employer mandatory contributions never exceed HK$1,500 (`150000` cents). -/
theorem mpf_contributions_bounded_by_1500_hkd
    (monthlyRelevantIncomeCents : Cents)
    (contributionPeriodStartDate : YMD)
    (employmentStartDate : Option YMD) :
    let r := evalMpf monthlyRelevantIncomeCents contributionPeriodStartDate employmentStartDate
    r.employeeMandatoryContributionCents ≤ 150000 ∧
      r.employerMandatoryContributionCents ≤ 150000 := by
  dsimp [evalMpf]
  have hEr : evalEmployerMandatoryCents monthlyRelevantIncomeCents ≤ 150000 :=
    evalEmployerMandatoryCents_le_maxCap monthlyRelevantIncomeCents
  have hEeLeEr :
      evalEmployeeMandatoryCents
        monthlyRelevantIncomeCents
        (isEmployeeOnHoliday contributionPeriodStartDate employmentStartDate) ≤
      evalEmployerMandatoryCents monthlyRelevantIncomeCents :=
    evalEmployee_le_evalEmployer
      monthlyRelevantIncomeCents
      (isEmployeeOnHoliday contributionPeriodStartDate employmentStartDate)
  exact ⟨Nat.le_trans hEeLeEr hEr, hEr⟩

/--
  Theorem 2: For fixed dates, both employer and employee mandatory contributions are monotonically
  non-decreasing in `monthlyRelevantIncomeCents`, and employee mandatory contribution never exceeds
  employer mandatory contribution.
-/
theorem mpf_employer_and_employee_monotone_in_income
    {inc1 inc2 : Cents}
    (contributionPeriodStartDate : YMD)
    (employmentStartDate : Option YMD)
    (hLe : inc1 ≤ inc2) :
    let r1 := evalMpf inc1 contributionPeriodStartDate employmentStartDate
    let r2 := evalMpf inc2 contributionPeriodStartDate employmentStartDate
    r1.employerMandatoryContributionCents ≤ r2.employerMandatoryContributionCents ∧
      r1.employeeMandatoryContributionCents ≤ r2.employeeMandatoryContributionCents ∧
      r1.employeeMandatoryContributionCents ≤ r1.employerMandatoryContributionCents ∧
      r2.employeeMandatoryContributionCents ≤ r2.employerMandatoryContributionCents := by
  dsimp [evalMpf]
  exact ⟨
    evalEmployerMandatoryCents_monotone hLe,
    evalEmployeeMandatoryCents_monotone (isEmployeeOnHoliday contributionPeriodStartDate employmentStartDate) hLe,
    evalEmployee_le_evalEmployer inc1 (isEmployeeOnHoliday contributionPeriodStartDate employmentStartDate),
    evalEmployee_le_evalEmployer inc2 (isEmployeeOnHoliday contributionPeriodStartDate employmentStartDate)
  ⟩

/--
  Theorem 3: Under Cap. 485 Schedule 2, monthly relevant income below HK$7,100 (`710000` cents)
  exempts the employee (`0` cents) while the employer still contributes 5% rounded half-up.
-/
theorem mpf_below_7100_exempts_employee_not_employer
    (monthlyRelevantIncomeCents : Cents)
    (contributionPeriodStartDate : YMD)
    (employmentStartDate : Option YMD)
    (hBelow : monthlyRelevantIncomeCents < 710000) :
    let r := evalMpf monthlyRelevantIncomeCents contributionPeriodStartDate employmentStartDate
    r.employeeMandatoryContributionCents = 0 ∧
      r.employerMandatoryContributionCents = (monthlyRelevantIncomeCents * 5 + 50) / 100 := by
  have hMin : monthlyRelevantIncomeCents < minRi := hBelow
  dsimp [evalMpf]
  unfold evalEmployeeMandatoryCents evalEmployerMandatoryCents pctHalfUp5
  cases isEmployeeOnHoliday contributionPeriodStartDate employmentStartDate <;> simp [hMin]

/--
  Theorem 4: Under Cap. 485 s.7A(7) / s.7AA(7)(a), the 30-day new-hire contribution holiday
  asymmetrically zeroes the employee's mandatory contribution while leaving the employer's
  mandatory contribution identical to the established-employee (`employmentStartDate = none`) amount.
-/
theorem s7a7_30day_holiday_asymmetrical_employer_unaffected
    (monthlyRelevantIncomeCents : Cents)
    (contributionPeriodStartDate : YMD)
    (employmentStartDate : Option YMD)
    (hHol :
      (evalMpf monthlyRelevantIncomeCents contributionPeriodStartDate employmentStartDate).employeeContributionHoliday =
        true) :
    let rHol := evalMpf monthlyRelevantIncomeCents contributionPeriodStartDate employmentStartDate
    let rEst := evalMpf monthlyRelevantIncomeCents contributionPeriodStartDate none
    rHol.employeeMandatoryContributionCents = 0 ∧
      rHol.employerMandatoryContributionCents = rEst.employerMandatoryContributionCents := by
  dsimp [evalMpf] at hHol ⊢
  unfold evalEmployeeMandatoryCents
  rw [hHol]
  exact ⟨rfl, rfl⟩

/--
  Theorem 5: MPFA calendar-month wage-period boundary contrast:
  - Starting `2026-01-16` (30th day = `2026-02-14`) exempts BOTH Jan 2026 and Feb 2026
    (`employeeContributionsResume = some 2026-03-01`), resuming in Mar 2026.
  - Starting `2026-01-02` (30th day = `2026-01-31`) exempts Jan 2026 (`employeeContributionHoliday = true`)
    but NOT Feb 2026 (`employeeContributionHoliday = false`, `employeeContributionsResume = some 2026-02-01`).
-/
theorem mpfa_jan16_vs_jan02_calendar_month_boundary
    (monthlyRelevantIncomeCents : Cents)
    (janDay febDay marDay : Nat) :
    let startJan16 := some ({ year := 2026, month := 1, day := 16 } : YMD)
    let startJan02 := some ({ year := 2026, month := 1, day := 2 } : YMD)
    let r16Jan := evalMpf monthlyRelevantIncomeCents { year := 2026, month := 1, day := janDay } startJan16
    let r16Feb := evalMpf monthlyRelevantIncomeCents { year := 2026, month := 2, day := febDay } startJan16
    let r16Mar := evalMpf monthlyRelevantIncomeCents { year := 2026, month := 3, day := marDay } startJan16
    let r02Jan := evalMpf monthlyRelevantIncomeCents { year := 2026, month := 1, day := janDay } startJan02
    let r02Feb := evalMpf monthlyRelevantIncomeCents { year := 2026, month := 2, day := febDay } startJan02
    r16Jan.employeeContributionHoliday = true ∧
      r16Jan.employeeMandatoryContributionCents = 0 ∧
      r16Feb.employeeContributionHoliday = true ∧
      r16Feb.employeeMandatoryContributionCents = 0 ∧
      r16Feb.employeeContributionsResume = some { year := 2026, month := 3, day := 1 } ∧
      r16Mar.employeeContributionHoliday = false ∧
      r02Jan.employeeContributionHoliday = true ∧
      r02Jan.employeeMandatoryContributionCents = 0 ∧
      r02Feb.employeeContributionHoliday = false ∧
      r02Feb.employeeContributionsResume = some { year := 2026, month := 2, day := 1 } ∧
      (monthlyRelevantIncomeCents ≥ 710000 →
        r02Feb.employeeMandatoryContributionCents = r02Feb.employerMandatoryContributionCents) := by
  have h16Jan :
      isEmployeeOnHoliday { year := 2026, month := 1, day := janDay }
        (some { year := 2026, month := 1, day := 16 }) = true := by
    dsimp [isEmployeeOnHoliday, periodMonthStart]
    decide
  have h16Feb :
      isEmployeeOnHoliday { year := 2026, month := 2, day := febDay }
        (some { year := 2026, month := 1, day := 16 }) = true := by
    dsimp [isEmployeeOnHoliday, periodMonthStart]
    decide
  have h16Mar :
      isEmployeeOnHoliday { year := 2026, month := 3, day := marDay }
        (some { year := 2026, month := 1, day := 16 }) = false := by
    dsimp [isEmployeeOnHoliday, periodMonthStart]
    decide
  have h16Res :
      evalResumeDate (some { year := 2026, month := 1, day := 16 }) =
        some { year := 2026, month := 3, day := 1 } := by
    decide
  have h02Jan :
      isEmployeeOnHoliday { year := 2026, month := 1, day := janDay }
        (some { year := 2026, month := 1, day := 2 }) = true := by
    dsimp [isEmployeeOnHoliday, periodMonthStart]
    decide
  have h02Feb :
      isEmployeeOnHoliday { year := 2026, month := 2, day := febDay }
        (some { year := 2026, month := 1, day := 2 }) = false := by
    dsimp [isEmployeeOnHoliday, periodMonthStart]
    decide
  have h02Res :
      evalResumeDate (some { year := 2026, month := 1, day := 2 }) =
        some { year := 2026, month := 2, day := 1 } := by
    decide
  dsimp [evalMpf]
  refine ⟨h16Jan, ?_, h16Feb, ?_, h16Res, h16Mar, h02Jan, ?_, h02Feb, h02Res, ?_⟩
  · unfold evalEmployeeMandatoryCents; rw [h16Jan]; rfl
  · unfold evalEmployeeMandatoryCents; rw [h16Feb]; rfl
  · unfold evalEmployeeMandatoryCents; rw [h02Jan]; rfl
  · intro hGe
    unfold evalEmployeeMandatoryCents evalEmployerMandatoryCents
    rw [h02Feb]
    have hNotLt : ¬ (monthlyRelevantIncomeCents < minRi) := by
      unfold minRi Cents at *
      omega
    simp [hNotLt]

end HKRules.Rules.Cap485.MpfContribution
