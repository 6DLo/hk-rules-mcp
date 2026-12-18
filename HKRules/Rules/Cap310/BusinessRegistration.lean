/-
  HKRules.Rules.Cap310.BusinessRegistration
  Clean-room formalization of Business Registration Ordinance (Cap. 310) Schedules 1 & 2,
  Revenue (Increase of Business Registration Fees) Order 2024, and Protection of Wages on
  Insolvency Fund (PWIF) levy waiver & 1 April 2026 restoration rules:
  - Four statutory governing-date windows from 1 April 2023 onwards (`2023/24`, `2024/25`,
    `2025/26`, and `post-2026-04-01` restored PWIF levy schedule)
  - 1-year and 3-year main business vs branch certificate fee & PWIF levy cells
  - One-stop Companies Registry (`simultaneous_cr_incorporation`) submission-date routing
    versus `renewal_or_non_cr_new` commencement-date routing
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate

namespace HKRules.Rules.Cap310.BusinessRegistration

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate

/-- Earliest governing date covered by the pinned Cap. 310 fee & PWIF levy table: 1 April 2023. -/
def cap310ScheduleStartCutoff : YMD :=
  { year := 2023, month := 4, day := 1 }

/-- Revenue (Increase of Business Registration Fees) Order 2024 & 2-year PWIF waiver start: 1 April 2024. -/
def cap310FeeIncrease2024Cutoff : YMD :=
  { year := 2024, month := 4, day := 1 }

/-- Second year of the 2-year PWIF levy waiver window (affecting 3-year certificates): 1 April 2025. -/
def cap310WaiverYear2Cutoff : YMD :=
  { year := 2025, month := 4, day := 1 }

/-- Expiry of the 2-year PWIF levy waiver and restoration of HK$150/yr PWIF levy: 1 April 2026. -/
def cap310PwifRestored2026Cutoff : YMD :=
  { year := 2026, month := 4, day := 1 }

/-- Cap. 310 certificate scope: main business certificate (`main`) or branch certificate (`branch`). -/
inductive CertificateScope where
  | main
  | branch
  deriving Repr, DecidableEq

def CertificateScope.toSlug : CertificateScope → String
  | .main => "main"
  | .branch => "branch"

/-- Cap. 310 certificate validity term: 1 year or 3 years. -/
inductive ValidityTerm where
  | oneYear
  | threeYears
  deriving Repr, DecidableEq

def ValidityTerm.toYears : ValidityTerm → Nat
  | .oneYear => 1
  | .threeYears => 3

/-- Governing-date determination mode under IRD Cap. 310 / CR one-stop incorporation rules. -/
inductive ApplicationMode where
  | renewalOrNonCrNew
  | simultaneousCrIncorporation
  deriving Repr, DecidableEq

def ApplicationMode.toSlug : ApplicationMode → String
  | .renewalOrNonCrNew => "renewal_or_non_cr_new"
  | .simultaneousCrIncorporation => "simultaneous_cr_incorporation"

/-- Statutory Cap. 310 BR fee & PWIF levy fiscal windows (>= 2023-04-01). -/
inductive BrFiscalWindow where
  | fy2023_24
  | fy2024_25
  | fy2025_26
  | post20260401
  deriving Repr, DecidableEq

/-- Classify a governing date (`govDate.toKey ≥ 20230401`) into its Cap. 310 fiscal window. -/
def classifyBrWindow (govDate : YMD) : BrFiscalWindow :=
  if govDate.toKey ≥ 20260401 then
    .post20260401
  else if govDate.toKey ≥ 20250401 then
    .fy2025_26
  else if govDate.toKey ≥ 20240401 then
    .fy2024_25
  else
    .fy2023_24

/-- Exact IRD schedule label corresponding to `facts/cap310_br.json`. -/
def BrFiscalWindow.regimeLabel : BrFiscalWindow → String
  | .fy2023_24 =>
    "2023/24 BR Fee & PWIF Levy Schedule (01.04.2023 - 31.03.2024)"
  | .fy2024_25 =>
    "2024/25 BR Fee Increase & 2-Year PWIF Levy Waiver Year 1 (01.04.2024 - 31.03.2025)"
  | .fy2025_26 =>
    "2025/26 BR Fee & 2-Year PWIF Levy Waiver Year 2 (01.04.2025 - 31.03.2026)"
  | .post20260401 =>
    "Post-1 April 2026 BR Fee & Restored PWIF Levy Schedule (effective >= 01.04.2026)"

/-- Base Cap. 310 Schedule 1 / Schedule 2 registration fee in exact cents (excluding PWIF levy). -/
def evalBrFeeCents (w : BrFiscalWindow) (scope : CertificateScope) (term : ValidityTerm) : Cents :=
  match w, scope, term with
  | .fy2023_24, .main, .oneYear => hkd 2000
  | .fy2023_24, .main, .threeYears => hkd 5200
  | .fy2023_24, .branch, .oneYear => hkd 73
  | .fy2023_24, .branch, .threeYears => hkd 189
  | _, .main, .oneYear => hkd 2200
  | _, .main, .threeYears => hkd 5720
  | _, .branch, .oneYear => hkd 80
  | _, .branch, .threeYears => hkd 208

/-- Protection of Wages on Insolvency Fund (PWIF) levy in exact cents across the 2023-2026+ windows. -/
def evalPwifLevyCents (w : BrFiscalWindow) (term : ValidityTerm) : Cents :=
  match w, term with
  | .fy2023_24, .oneYear => hkd 150
  | .fy2023_24, .threeYears => hkd 450
  | .fy2024_25, .oneYear => 0
  | .fy2024_25, .threeYears => hkd 150
  | .fy2025_26, .oneYear => 0
  | .fy2025_26, .threeYears => hkd 300
  | .post20260401, .oneYear => hkd 150
  | .post20260401, .threeYears => hkd 450

/-- Route the governing date: CR submission date for one-stop incorporation, else commencement date. -/
def resolveGoverningDate
    (mode : ApplicationMode)
    (commencementDate : YMD)
    (crSubmissionDate : Option YMD := none) : YMD :=
  match mode, crSubmissionDate with
  | .simultaneousCrIncorporation, some subDate => subDate
  | _, _ => commencementDate

/-- Emit statutory stale-weight warning for post-April-2026 levy restoration or April-2026 CR straddles. -/
def evalStaleWeightWarning
    (mode : ApplicationMode)
    (commencementDate govDate : YMD) : Option String :=
  if govDate.toKey ≥ 20260401 then
    some "The 2-year PWIF levy waiver expired on 31 March 2026; certificates governed on or after 1 April 2026 include restored HK$150/yr PWIF levy (HK$2,350 1-yr main / HK$6,170 3-yr main)."
  else if mode == .simultaneousCrIncorporation && decide (commencementDate.toKey ≥ 20260401) then
    some "Simultaneous CR one-stop incorporation uses the CR submission date rather than the later incorporation date to determine the Cap. 310 fee and PWIF levy window."
  else
    none

/-- Full deterministic evaluation result for Cap. 310 Business Registration fee and PWIF levy. -/
structure BrEvalResult where
  window : BrFiscalWindow
  regimeApplied : String
  certificateScope : CertificateScope
  validityTerm : ValidityTerm
  applicationMode : ApplicationMode
  governingDateUsed : YMD
  feeCents : Cents
  pwifLevyCents : Cents
  totalPayableCents : Cents
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-- Evaluate Cap. 310 Business Registration fee, PWIF levy, total payable, and warning metadata. -/
def evalBusinessReg
    (scope : CertificateScope)
    (term : ValidityTerm)
    (mode : ApplicationMode)
    (commencementDate : YMD)
    (crSubmissionDate : Option YMD := none) : BrEvalResult :=
  let gov := resolveGoverningDate mode commencementDate crSubmissionDate
  let w := classifyBrWindow gov
  let fee := evalBrFeeCents w scope term
  let levy := evalPwifLevyCents w term
  let total := fee + levy
  {
    window := w
    regimeApplied := w.regimeLabel
    certificateScope := scope
    validityTerm := term
    applicationMode := mode
    governingDateUsed := gov
    feeCents := fee
    pwifLevyCents := levy
    totalPayableCents := total
    staleWeightWarning := evalStaleWeightWarning mode commencementDate gov
  }

/-- Evaluate Cap. 310 Business Registration fee & PWIF levy directly at governing date `govDate`. -/
def evalBrByGoverningDate
    (scope : CertificateScope)
    (term : ValidityTerm)
    (govDate : YMD) : BrEvalResult :=
  evalBusinessReg scope term .renewalOrNonCrNew govDate none

private theorem classifyBrWindow_eq_post20260401 (d : YMD) (h : d.toKey ≥ 20260401) :
    classifyBrWindow d = .post20260401 := by
  unfold classifyBrWindow
  rw [ite_eq_left h]

private theorem classifyBrWindow_eq_fy2025_26
    (d : YMD) (hLo : 20250401 ≤ d.toKey) (hHi : d.toKey ≤ 20260331) :
    classifyBrWindow d = .fy2025_26 := by
  have hNot2026 : ¬ (d.toKey ≥ 20260401) :=
    Nat.not_le_of_gt (Nat.lt_of_le_of_lt hHi (by decide))
  unfold classifyBrWindow
  rw [ite_eq_right hNot2026, ite_eq_left hLo]

private theorem classifyBrWindow_eq_fy2024_25
    (d : YMD) (hLo : 20240401 ≤ d.toKey) (hHi : d.toKey ≤ 20250331) :
    classifyBrWindow d = .fy2024_25 := by
  have hNot2026 : ¬ (d.toKey ≥ 20260401) :=
    Nat.not_le_of_gt (Nat.lt_of_le_of_lt hHi (by decide))
  have hNot2025 : ¬ (d.toKey ≥ 20250401) :=
    Nat.not_le_of_gt (Nat.lt_of_le_of_lt hHi (by decide))
  unfold classifyBrWindow
  rw [ite_eq_right hNot2026, ite_eq_right hNot2025, ite_eq_left hLo]

private theorem br_window_conservation_and_branch_lt_main
    (w : BrFiscalWindow) (scope : CertificateScope) (term : ValidityTerm) :
    let fee := evalBrFeeCents w scope term
    let levy := evalPwifLevyCents w term
    let total := fee + levy
    let branchTotal := evalBrFeeCents w .branch term + evalPwifLevyCents w term
    let mainTotal := evalBrFeeCents w .main term + evalPwifLevyCents w term
    fee % 100 = 0 ∧
      levy % 100 = 0 ∧
      total % 100 = 0 ∧
      branchTotal < mainTotal := by
  cases w <;> cases scope <;> cases term <;> decide

/--
  For every governing date `d` (`d.toKey ≥ 20230401`), scope (`main` vs `branch`), and validity
  term (`1` or `3` years), `totalPayableCents = feeCents + pwifLevyCents`, every fee and levy
  component is whole-dollar (`% 100 = 0`), and `branch` total payable is strictly less than
  `main` total payable.
-/
theorem br_total_payable_conservation_and_branch_le_main
    (d : YMD) (hd : d.toKey ≥ 20230401)
    (scope : CertificateScope) (term : ValidityTerm) :
    let r := evalBrByGoverningDate scope term d
    let rBranch := evalBrByGoverningDate .branch term d
    let rMain := evalBrByGoverningDate .main term d
    r.totalPayableCents = r.feeCents + r.pwifLevyCents ∧
      r.feeCents % 100 = 0 ∧
      r.pwifLevyCents % 100 = 0 ∧
      r.totalPayableCents % 100 = 0 ∧
      rBranch.totalPayableCents < rMain.totalPayableCents := by
  have _ : d.toKey ≥ cap310ScheduleStartCutoff.toKey := hd
  have hWin := br_window_conservation_and_branch_lt_main (classifyBrWindow d) scope term
  exact ⟨rfl, hWin.1, hWin.2.1, hWin.2.2.1, hWin.2.2.2⟩

/--
  Under `renewal_or_non_cr_new`, advancing `commencement_date` from `2026-03-31` to `2026-04-01`
  increases `pwifLevyCents` by `15000` cents (`HK$150`), moving `main` 1-year total from
  `220000` to `235000` and `main` 3-year total from `602000` to `617000`.
-/
theorem pwif_levy_restored_2026_04_01_step
    (scope : CertificateScope) (term : ValidityTerm) :
    let dMar31 : YMD := { year := 2026, month := 3, day := 31 }
    let dApr01 : YMD := { year := 2026, month := 4, day := 1 }
    let rPre := evalBusinessReg scope term .renewalOrNonCrNew dMar31 none
    let rPost := evalBusinessReg scope term .renewalOrNonCrNew dApr01 none
    rPost.pwifLevyCents = rPre.pwifLevyCents + 15000 ∧
      rPost.totalPayableCents = rPre.totalPayableCents + 15000 ∧
      (evalBusinessReg .main .oneYear .renewalOrNonCrNew dMar31 none).totalPayableCents = 220000 ∧
      (evalBusinessReg .main .oneYear .renewalOrNonCrNew dApr01 none).totalPayableCents = 235000 ∧
      (evalBusinessReg .main .threeYears .renewalOrNonCrNew dMar31 none).totalPayableCents = 602000 ∧
      (evalBusinessReg .main .threeYears .renewalOrNonCrNew dApr01 none).totalPayableCents = 617000 := by
  cases scope <;> cases term <;> decide

/--
  Across the three post-increase fiscal windows (`2024/25 -> 2025/26 -> 2026/27+`), 3-year
  certificate `pwifLevyCents` steps monotonically `15000 ≤ 30000 ≤ 45000` while base 3-year
  `feeCents` stays invariant (`572000` main / `20800` branch).
-/
theorem pwif_3yr_waiver_step_monotonicity
    (d2425 d2526 d2627 : YMD)
    (h24Lo : 20240401 ≤ d2425.toKey) (h24Hi : d2425.toKey ≤ 20250331)
    (h25Lo : 20250401 ≤ d2526.toKey) (h25Hi : d2526.toKey ≤ 20260331)
    (h26Lo : 20260401 ≤ d2627.toKey)
    (scope : CertificateScope) :
    let r24 := evalBrByGoverningDate scope .threeYears d2425
    let r25 := evalBrByGoverningDate scope .threeYears d2526
    let r26 := evalBrByGoverningDate scope .threeYears d2627
    r24.pwifLevyCents = 15000 ∧
      r25.pwifLevyCents = 30000 ∧
      r26.pwifLevyCents = 45000 ∧
      r24.pwifLevyCents ≤ r25.pwifLevyCents ∧
      r25.pwifLevyCents ≤ r26.pwifLevyCents ∧
      r24.feeCents = r25.feeCents ∧
      r25.feeCents = r26.feeCents ∧
      (evalBrByGoverningDate .main .threeYears d2425).feeCents = 572000 ∧
      (evalBrByGoverningDate .branch .threeYears d2425).feeCents = 20800 := by
  have hw24 : classifyBrWindow d2425 = .fy2024_25 :=
    classifyBrWindow_eq_fy2024_25 d2425 h24Lo h24Hi
  have hw25 : classifyBrWindow d2526 = .fy2025_26 :=
    classifyBrWindow_eq_fy2025_26 d2526 h25Lo h25Hi
  have hw26 : classifyBrWindow d2627 = .post20260401 :=
    classifyBrWindow_eq_post20260401 d2627 h26Lo
  unfold evalBrByGoverningDate evalBusinessReg resolveGoverningDate
  dsimp
  rw [hw24, hw25, hw26]
  cases scope <;> decide

/--
  Under `simultaneous_cr_incorporation` with `20250401 ≤ crSubmissionDate.toKey ∧
  crSubmissionDate.toKey ≤ 20260331` and `commencementDate.toKey ≥ 20260401`,
  `governingDateUsed = crSubmissionDate` selects the pre-April-2026 PWIF waiver window
  (`15000` cents lower than a renewal commencing on `commencementDate`).
-/
theorem one_stop_cr_submission_date_straddle
    (scope : CertificateScope) (term : ValidityTerm)
    (crSubmissionDate commencementDate : YMD)
    (hSubLo : 20250401 ≤ crSubmissionDate.toKey)
    (hSubHi : crSubmissionDate.toKey ≤ 20260331)
    (hComm : commencementDate.toKey ≥ 20260401) :
    let rOneStop :=
      evalBusinessReg scope term .simultaneousCrIncorporation commencementDate (some crSubmissionDate)
    let rRenewal :=
      evalBusinessReg scope term .renewalOrNonCrNew commencementDate none
    rOneStop.governingDateUsed = crSubmissionDate ∧
      rOneStop.window = .fy2025_26 ∧
      rRenewal.window = .post20260401 ∧
      rOneStop.pwifLevyCents + 15000 = rRenewal.pwifLevyCents ∧
      rOneStop.totalPayableCents + 15000 = rRenewal.totalPayableCents := by
  have hwSub : classifyBrWindow crSubmissionDate = .fy2025_26 :=
    classifyBrWindow_eq_fy2025_26 crSubmissionDate hSubLo hSubHi
  have hwComm : classifyBrWindow commencementDate = .post20260401 :=
    classifyBrWindow_eq_post20260401 commencementDate hComm
  unfold evalBusinessReg resolveGoverningDate
  dsimp
  rw [hwSub, hwComm]
  refine ⟨rfl, rfl, rfl, ?_⟩
  cases scope <;> cases term <;> decide

/--
  For all governing dates `d.toKey ≥ 20260401`, a 3-year certificate (`617000` main / `65800`
  branch) costs strictly less than three 1-year certificates (`3 * 235000 = 705000` main /
  `3 * 23000 = 69000` branch).
-/
theorem three_year_certificate_strict_savings_vs_3x_one_year
    (d : YMD) (hd : d.toKey ≥ 20260401) (scope : CertificateScope) :
    let r1 := evalBrByGoverningDate scope .oneYear d
    let r3 := evalBrByGoverningDate scope .threeYears d
    r3.totalPayableCents < 3 * r1.totalPayableCents ∧
      (evalBrByGoverningDate .main .threeYears d).totalPayableCents = 617000 ∧
      3 * (evalBrByGoverningDate .main .oneYear d).totalPayableCents = 705000 ∧
      (evalBrByGoverningDate .branch .threeYears d).totalPayableCents = 65800 ∧
      3 * (evalBrByGoverningDate .branch .oneYear d).totalPayableCents = 69000 := by
  have hw : classifyBrWindow d = .post20260401 :=
    classifyBrWindow_eq_post20260401 d hd
  unfold evalBrByGoverningDate evalBusinessReg resolveGoverningDate
  dsimp
  rw [hw]
  cases scope <;> decide

end HKRules.Rules.Cap310.BusinessRegistration
