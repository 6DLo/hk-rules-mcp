/-
  HKRules.Rules.IRD.FundTransition2026
  Inland Revenue Ordinance (Cap. 112) 2026 Fund, FIHV & Carried Interest Amendment
  Ordinance transitional filing, substance gate, and s.64(1) / s.70A routing rules:
  - Retroactive Year of Assessment 2025/26 commencement and strict pre-1 April 2025
    accrual exclusion on enhanced Schedule 16D carried interest
  - 9 Dec 2026 CSA deferral of the Unified Fund Regime (UFR) fund-level 2-FTE /
    HK$2,000,000 OPEX substance gate until YoA 2027/28 (active from YoA 2025/26
    for Schedule 16D carried interest managers and Schedule 16E FIHVs/SFOs)
  - Cap. 112 s.64(1) 1-calendar-month month-end-clamped objection deadline vs.
    s.64(1) proviso / s.70A 6-year revision routing
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate

namespace HKRules.Rules.IRD.FundTransition2026

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate

/-- Minimum average full-time qualified Hong Kong employees (`2` FTEs). -/
def substanceMinEmployees : Nat := 2

/-- Minimum annual Hong Kong operating expenditure (`HK$2,000,000` = `200,000,000` cents). -/
def substanceMinOpexCents : Cents := 200000000

/-- Enhanced Schedule 16D carried interest retroactive accrual cutoff key (`2025-04-01`). -/
def retroactiveCutoffKey : Nat := 20250401

/-- Canonical regime label matching `cap112_fund_transition_2026.py`. -/
def fundTransitionRegimeApplied : String :=
  "Cap. 112 2026 Fund, FIHV & Carried Interest Amendment Ordinance Transitional Rules " ++
    "(retroactive from YoA 2025/26 / 2025-04-01; UFR fund-level substance deferred to YoA 2027/28; " ++
    "Cap. 112 s.64(1) 1-month objection & s.70A 6-year revision)"

/-- Stale-weight warning for YoA >= 2025/26 pre-1 April 2025 Schedule 16D carry accruals. -/
def preApril2025StaleWeightWarning : String :=
  "Amounts accrued prior to 1 April 2025 remain subject to pre-2026 Cap. 112 rules even if " ++
    "distributed during YoA 2025/26; enhanced Schedule 16D hedge-fund carry requires accrual >= 2025-04-01."

/-- Stale-weight warning for YoA 2025/26 & 2026/27 UFR fund-level substance deferral. -/
def ufeDeferredSubstanceStaleWeightWarning : String :=
  "9 Dec 2026 Committee Stage Amendments deferred the UFR fund-level 2-FTE / HK$2M OPEX " ++
    "substantial activities gate until YoA 2027/28 (whereas Schedule 16D carry managers and " ++
    "Schedule 16E SFOs require substance from YoA 2025/26)."

/-- Stale-weight warning when an IRD Notice of Assessment has already been issued. -/
def s64ObjectionStaleWeightWarning : String :=
  "Where IRD has already issued a YoA 2025/26 assessment before gazettal, retroactive relief " ++
    "requires a formal Cap. 112 s.64(1) objection within 1 calendar month of the assessment notice " ++
    "(or s.64(1) proviso / s.70A revision if past 1 month)."

/-- Preferential Cap. 112 tax regime covered by the 2026 Amendment Ordinance. -/
inductive TransitionRegime where
  | ufe
  | carriedInterest
  | fihv
  deriving Repr, DecidableEq

def TransitionRegime.toSlug : TransitionRegime → String
  | .ufe => "ufe"
  | .carriedInterest => "carried_interest"
  | .fihv => "fihv"

def parseTransitionRegime (s : String) : Option TransitionRegime :=
  match s.trimAscii.toString with
  | "ufe" => some .ufe
  | "carried_interest" => some .carriedInterest
  | "fihv" => some .fihv
  | _ => none

/-- Deterministic procedural action recommended for the transitional YoA claim. -/
inductive TransitionAction where
  | ineligiblePre20250401Accrual
  | ineligibleSubstanceShortfall
  | fileReturnUnderEnhancedRegime
  | amendUnassessedReturn
  | lodgeS64Objection
  | evaluateS64LateOrS70aRevision
  deriving Repr, DecidableEq

def TransitionAction.toSlug : TransitionAction → String
  | .ineligiblePre20250401Accrual => "ineligible_pre_2025_04_01_accrual"
  | .ineligibleSubstanceShortfall => "ineligible_substance_shortfall"
  | .fileReturnUnderEnhancedRegime => "file_return_under_enhanced_regime"
  | .amendUnassessedReturn => "amend_unassessed_return"
  | .lodgeS64Objection => "lodge_s64_objection"
  | .evaluateS64LateOrS70aRevision => "evaluate_s64_late_or_s70a_revision"

/--
  Parse strict Hong Kong Year of Assessment `'YYYY/YY'` (`2020 ≤ y ≤ 2100`,
  ASCII digits only, `yy == (y + 1) % 100`), mirroring `_parse_yoa_start_year`.
-/
def parseYoaStartYear (s : String) : Option (Nat × String) :=
  let cleaned := s.trimAscii.toString
  match cleaned.splitOn "/" with
  | [yStr, yyStr] =>
    if yStr.length == 4 && yyStr.length == 2 &&
        yStr.toList.all Char.isDigit && yyStr.toList.all Char.isDigit then
      match String.toNat? yStr, String.toNat? yyStr with
      | some y, some yy =>
        if decide (2020 ≤ y ∧ y ≤ 2100) && yy == (y + 1) % 100 then
          some (y, cleaned)
        else
          none
      | _, _ => none
    else
      none
  | _ => none

/--
  Add 1 calendar month with Gregorian month-end clamping (Cap. 112 s.64(1)
  1-month objection deadline), mirroring `_add_one_calendar_month`.
-/
def addOneCalendarMonth (d : YMD) : YMD :=
  let (ny, nm) := if d.month == 12 then (d.year + 1, 1) else (d.year, d.month + 1)
  let maxDay := daysInMonth ny nm
  { year := ny, month := nm, day := Nat.min d.day maxDay }

/-- Input parameters for `evalFundTransition2026`. -/
structure FundTransitionInput where
  regime : TransitionRegime
  yoaStart : Nat
  yoaStr : String
  accrualDate : YMD
  returnFiled : Bool
  assessmentIssued : Bool
  assessmentNoticeDate : Option YMD := none
  evaluationDate : YMD
  hkQualifiedEmployees : Nat := 0
  hkAnnualOpexCents : Cents := 0
  deriving Repr, DecidableEq

/-- Complete deterministic evaluation output mirroring `eval_fund_2526_transition`. -/
structure FundTransitionResult where
  regimeApplied : String
  regime : TransitionRegime
  yearOfAssessment : String
  accrualDate : YMD
  evaluationDate : YMD
  preCommencementExcluded : Bool
  substanceEnforcedForYoa : Bool
  substanceSatisfied : Bool
  hkQualifiedEmployees : Nat
  hkAnnualOpexCents : Cents
  hkAnnualOpexHkd : String
  irdReportingRequired : Bool
  s64ObjectionDeadlineDate : Option YMD
  withinS64ObjectionWindow : Bool
  recommendedAction : TransitionAction
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-- Evaluate Cap. 112 2026 fund / FIHV / carried interest transitional claim and s.64 routing. -/
def evalFundTransition2026 (inp : FundTransitionInput) : FundTransitionResult :=
  let (s64Deadline, withinWindow) : Option YMD × Bool :=
    match inp.assessmentIssued, inp.assessmentNoticeDate with
    | true, some noticeDt =>
      let deadlineDt := addOneCalendarMonth noticeDt
      (some deadlineDt, YMD.le inp.evaluationDate deadlineDt)
    | _, _ => (none, false)
  let preCommencementExcluded : Bool :=
    decide (inp.yoaStart < 2025) ||
      (inp.regime == .carriedInterest && decide (inp.accrualDate.toKey < retroactiveCutoffKey))
  let substanceEnforcedForYoa : Bool :=
    match inp.regime with
    | .ufe => decide (2027 ≤ inp.yoaStart)
    | .carriedInterest | .fihv => decide (2025 ≤ inp.yoaStart)
  let rawSubstanceMet : Bool :=
    decide (substanceMinEmployees ≤ inp.hkQualifiedEmployees) &&
      decide (substanceMinOpexCents ≤ inp.hkAnnualOpexCents)
  let substanceSatisfied : Bool := (!substanceEnforcedForYoa) || rawSubstanceMet
  let irdReportingRequired : Bool := decide (2025 ≤ inp.yoaStart)
  let recommendedAction : TransitionAction :=
    if preCommencementExcluded then
      .ineligiblePre20250401Accrual
    else if !substanceSatisfied then
      .ineligibleSubstanceShortfall
    else if !inp.returnFiled then
      .fileReturnUnderEnhancedRegime
    else if !inp.assessmentIssued then
      .amendUnassessedReturn
    else if withinWindow then
      .lodgeS64Objection
    else
      .evaluateS64LateOrS70aRevision
  let staleWeightWarning : Option String :=
    if preCommencementExcluded && decide (2025 ≤ inp.yoaStart) then
      some preApril2025StaleWeightWarning
    else if inp.regime == .ufe && decide (2025 ≤ inp.yoaStart ∧ inp.yoaStart < 2027) && (!rawSubstanceMet) then
      some ufeDeferredSubstanceStaleWeightWarning
    else if inp.assessmentIssued then
      some s64ObjectionStaleWeightWarning
    else
      none
  {
    regimeApplied := fundTransitionRegimeApplied
    regime := inp.regime
    yearOfAssessment := inp.yoaStr
    accrualDate := inp.accrualDate
    evaluationDate := inp.evaluationDate
    preCommencementExcluded := preCommencementExcluded
    substanceEnforcedForYoa := substanceEnforcedForYoa
    substanceSatisfied := substanceSatisfied
    hkQualifiedEmployees := inp.hkQualifiedEmployees
    hkAnnualOpexCents := inp.hkAnnualOpexCents
    hkAnnualOpexHkd := formatHKD inp.hkAnnualOpexCents
    irdReportingRequired := irdReportingRequired
    s64ObjectionDeadlineDate := s64Deadline
    withinS64ObjectionWindow := withinWindow
    recommendedAction := recommendedAction
    staleWeightWarning := staleWeightWarning
  }

/--
  1. Pre-commencement exclusion theorem:
  Any carried interest accrued strictly before `2025-04-01`, or any claim for a
  Year of Assessment prior to `2025/26`, is excluded as pre-commencement and
  routed to `.ineligiblePre20250401Accrual`.
-/
theorem pre_april_2025_carry_accrual_excluded
    (inp : FundTransitionInput)
    (hExcl :
      (inp.regime = .carriedInterest ∧ inp.accrualDate.toKey < retroactiveCutoffKey) ∨
        inp.yoaStart < 2025) :
    (evalFundTransition2026 inp).preCommencementExcluded = true ∧
      (evalFundTransition2026 inp).recommendedAction = .ineligiblePre20250401Accrual := by
  have hPre :
      (decide (inp.yoaStart < 2025) ||
        (inp.regime == .carriedInterest && decide (inp.accrualDate.toKey < retroactiveCutoffKey))) = true := by
    rcases hExcl with ⟨hReg, hKey⟩ | hYoa
    · simp [hReg, hKey]
    · simp [hYoa]
  unfold evalFundTransition2026
  dsimp
  simp [hPre]

/--
  2. UFR fund-level substance deferral theorem (9 Dec 2026 CSA):
  Under the Unified Fund Exemption (`inp.regime = .ufe`), the 2-FTE / HK$2M OPEX
  substantial activities gate is not enforced in YoA `2025/26` or `2026/27`
  (`2025 ≤ yoaStart < 2027`), and becomes strictly active from YoA `2027/28` (`2027 ≤ yoaStart`).
-/
theorem ufe_substance_deferred_until_yoa_2027_28
    (inp : FundTransitionInput)
    (hUfe : inp.regime = .ufe) :
    (2025 ≤ inp.yoaStart ∧ inp.yoaStart < 2027 →
      (evalFundTransition2026 inp).substanceEnforcedForYoa = false ∧
        (evalFundTransition2026 inp).substanceSatisfied = true) ∧
    (2027 ≤ inp.yoaStart →
      (evalFundTransition2026 inp).substanceEnforcedForYoa = true ∧
        ((evalFundTransition2026 inp).substanceSatisfied = true ↔
          (substanceMinEmployees ≤ inp.hkQualifiedEmployees ∧
            substanceMinOpexCents ≤ inp.hkAnnualOpexCents))) := by
  constructor
  · intro ⟨_, hLt⟩
    have hNot2027 : ¬ (2027 ≤ inp.yoaStart) := Nat.not_le_of_gt hLt
    unfold evalFundTransition2026
    dsimp
    simp [hUfe, hNot2027]
  · intro hGe
    unfold evalFundTransition2026
    dsimp
    simp [hUfe, hGe]

/--
  3. Schedule 16D carried interest & Schedule 16E FIHV immediate substance theorem:
  For carried interest and FIHV claims in YoA `2025/26` onwards (`2025 ≤ yoaStart`),
  the 2-FTE and HK$2,000,000 annual HK OPEX substance gate is immediately enforced.
-/
theorem carry_and_fihv_substance_active_from_yoa_2025_26
    (inp : FundTransitionInput)
    (hReg : inp.regime = .carriedInterest ∨ inp.regime = .fihv)
    (hYoa : 2025 ≤ inp.yoaStart) :
    (evalFundTransition2026 inp).substanceEnforcedForYoa = true ∧
      ((evalFundTransition2026 inp).substanceSatisfied = true ↔
        (substanceMinEmployees ≤ inp.hkQualifiedEmployees ∧
          substanceMinOpexCents ≤ inp.hkAnnualOpexCents)) := by
  unfold evalFundTransition2026
  dsimp
  rcases hReg with h | h <;> simp [h, hYoa]

/--
  4. Cap. 112 s.64(1) 1-calendar-month clamped deadline & objection routing theorem:
  Verifies Gregorian non-leap Feb 28, leap-year Feb 29, and Dec-to-Jan year-rollover
  1-month clamping benchmarks alongside exact s.64(1) vs. s.70A procedural routing.
-/
theorem s64_one_month_clamped_deadline_routing :
    (addOneCalendarMonth { year := 2026, month := 1, day := 31 } = { year := 2026, month := 2, day := 28 } ∧
      addOneCalendarMonth { year := 2028, month := 1, day := 31 } = { year := 2028, month := 2, day := 29 } ∧
      addOneCalendarMonth { year := 2026, month := 12, day := 15 } = { year := 2027, month := 1, day := 15 }) ∧
    (∀ (inp : FundTransitionInput) (noticeDt : YMD),
      (evalFundTransition2026 inp).preCommencementExcluded = false →
      (evalFundTransition2026 inp).substanceSatisfied = true →
      inp.returnFiled = true →
      inp.assessmentIssued = true →
      inp.assessmentNoticeDate = some noticeDt →
      (evalFundTransition2026 inp).s64ObjectionDeadlineDate = some (addOneCalendarMonth noticeDt) ∧
        (evalFundTransition2026 inp).withinS64ObjectionWindow =
          YMD.le inp.evaluationDate (addOneCalendarMonth noticeDt) ∧
        (if YMD.le inp.evaluationDate (addOneCalendarMonth noticeDt) then
          (evalFundTransition2026 inp).recommendedAction = .lodgeS64Objection
        else
          (evalFundTransition2026 inp).recommendedAction = .evaluateS64LateOrS70aRevision)) := by
  constructor
  · exact ⟨rfl, rfl, rfl⟩
  · intro inp noticeDt hPre hSub hFiled hAssessed hNotice
    have hPreRaw :
        (decide (inp.yoaStart < 2025) ||
          (inp.regime == .carriedInterest && decide (inp.accrualDate.toKey < retroactiveCutoffKey))) = false := by
      simpa [evalFundTransition2026] using hPre
    have hSubRaw : (evalFundTransition2026 inp).substanceSatisfied = true := hSub
    unfold evalFundTransition2026 at hSubRaw ⊢
    dsimp at hSubRaw ⊢
    rw [hAssessed, hNotice, hPreRaw, hSubRaw, hFiled]
    dsimp
    refine ⟨rfl, rfl, ?_⟩
    split <;> rfl

private theorem action_partition_bools
    (pre sub filed assessed win : Bool)
    (hValid : assessed = true → filed = true) :
    let act : TransitionAction :=
      if pre then
        .ineligiblePre20250401Accrual
      else if !sub then
        .ineligibleSubstanceShortfall
      else if !filed then
        .fileReturnUnderEnhancedRegime
      else if !assessed then
        .amendUnassessedReturn
      else if win then
        .lodgeS64Objection
      else
        .evaluateS64LateOrS70aRevision
    (act = .ineligiblePre20250401Accrual ↔ pre = true) ∧
    (act = .ineligibleSubstanceShortfall ↔ (pre = false ∧ sub = false)) ∧
    (act = .fileReturnUnderEnhancedRegime ↔
      (pre = false ∧ sub = true ∧ filed = false ∧ assessed = false)) ∧
    (act = .amendUnassessedReturn ↔
      (pre = false ∧ sub = true ∧ filed = true ∧ assessed = false)) ∧
    (act = .lodgeS64Objection ↔
      (pre = false ∧ sub = true ∧ filed = true ∧ assessed = true ∧ win = true)) ∧
    (act = .evaluateS64LateOrS70aRevision ↔
      (pre = false ∧ sub = true ∧ filed = true ∧ assessed = true ∧ win = false)) := by
  cases pre <;> cases sub <;> cases filed <;> cases assessed <;> cases win <;> simp_all

/--
  5. Exhaustive & mutually exclusive 6-way `TransitionAction` partition theorem:
  For every domain-valid filing state (`inp.assessmentIssued = true → inp.returnFiled = true`),
  each of the 6 `TransitionAction` outcomes holds if and only if its exact mutually exclusive
  statutory guard conjunction holds.
-/
theorem transition_action_partition_exhaustive
    (inp : FundTransitionInput)
    (hValid : inp.assessmentIssued = true → inp.returnFiled = true) :
    let r := evalFundTransition2026 inp
    (r.recommendedAction = .ineligiblePre20250401Accrual ↔
      r.preCommencementExcluded = true) ∧
    (r.recommendedAction = .ineligibleSubstanceShortfall ↔
      (r.preCommencementExcluded = false ∧ r.substanceSatisfied = false)) ∧
    (r.recommendedAction = .fileReturnUnderEnhancedRegime ↔
      (r.preCommencementExcluded = false ∧ r.substanceSatisfied = true ∧
        inp.returnFiled = false ∧ inp.assessmentIssued = false)) ∧
    (r.recommendedAction = .amendUnassessedReturn ↔
      (r.preCommencementExcluded = false ∧ r.substanceSatisfied = true ∧
        inp.returnFiled = true ∧ inp.assessmentIssued = false)) ∧
    (r.recommendedAction = .lodgeS64Objection ↔
      (r.preCommencementExcluded = false ∧ r.substanceSatisfied = true ∧
        inp.returnFiled = true ∧ inp.assessmentIssued = true ∧
        r.withinS64ObjectionWindow = true)) ∧
    (r.recommendedAction = .evaluateS64LateOrS70aRevision ↔
      (r.preCommencementExcluded = false ∧ r.substanceSatisfied = true ∧
        inp.returnFiled = true ∧ inp.assessmentIssued = true ∧
        r.withinS64ObjectionWindow = false)) := by
  exact action_partition_bools
    (evalFundTransition2026 inp).preCommencementExcluded
    (evalFundTransition2026 inp).substanceSatisfied
    inp.returnFiled
    inp.assessmentIssued
    (evalFundTransition2026 inp).withinS64ObjectionWindow
    hValid

end HKRules.Rules.IRD.FundTransition2026
