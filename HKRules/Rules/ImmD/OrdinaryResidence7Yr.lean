/-
  HKRules.Rules.ImmD.OrdinaryResidence7Yr
  Immigration Ordinance (Cap. 115) Schedule 1 Para. 2(b) & Para. 2(d) and s.2(4):
  7-year continuous ordinary residence permanent-residency (Right of Abode) evaluator,
  s.2(4) excluded stay categories, Form ROP145 >180-day single-absence flag, and
  ImmD 3-month Talent Scheme (post-2024-11-01) vs 28-day standard extension filing windows.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.ImmD.OrdinaryResidence7Yr

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-- Canonical rule identifier matching `engine.eval_pr_7yr`. -/
def pr7YrRuleId : String :=
  "cap115.sch1.ordinary_residence_7yr"

/-- Effective cutoff `2024-11-01` (`20241101`) for ImmD's 3-month talent extension filing window. -/
def talentExtension3mCutoffKey : Nat :=
  20241101

/-- Cap. 115 Schedule 1 paragraph mode: Para. 2(b) (Chinese citizen) vs Para. 2(d) (non-Chinese national). -/
inductive ParagraphMode where
  | para2bChineseCitizen
  | para2dNonChinese
  deriving Repr, DecidableEq

def ParagraphMode.toSlug : ParagraphMode → String
  | .para2bChineseCitizen => "para_2b_chinese_citizen"
  | .para2dNonChinese => "para_2d_non_chinese"

def ParagraphMode.toLabel : ParagraphMode → String
  | .para2bChineseCitizen => "Para. 2(b) (Chinese Citizen)"
  | .para2dNonChinese => "Para. 2(d) (Non-Chinese National)"

def parseParagraphMode (s : String) : Option ParagraphMode :=
  match s.trimAscii.toString with
  | "para_2b_chinese_citizen" => some .para2bChineseCitizen
  | "para_2d_non_chinese" => some .para2dNonChinese
  | _ => none

/-- All 11 qualifying ordinary-residence stay categories and 7 Cap. 115 s.2(4) excluded categories. -/
inductive StayCategory where
  -- 11 qualifying categories
  | talentOrEmployment
  | employment
  | ttps
  | qmas
  | iang
  | gep
  | asmtp
  | dependant
  | student
  | capitalInvestment
  | ordinaryResidence
  -- 7 Cap. 115 s.2(4) excluded categories
  | foreignDomesticHelper
  | importedWorker
  | importedWorkerSls
  | visitor
  | detentionOrImprisonment
  | garrison
  | consular
  deriving Repr, DecidableEq

/-- True iff the stay category is excluded from ordinary residence under Cap. 115 s.2(4). -/
def StayCategory.isExcludedS2_4 : StayCategory → Bool
  | .foreignDomesticHelper
  | .importedWorker
  | .importedWorkerSls
  | .visitor
  | .detentionOrImprisonment
  | .garrison
  | .consular => true
  | .talentOrEmployment
  | .employment
  | .ttps
  | .qmas
  | .iang
  | .gep
  | .asmtp
  | .dependant
  | .student
  | .capitalInvestment
  | .ordinaryResidence => false

/-- True iff the stay category qualifies for the post-2024-11-01 3-month talent extension filing window. -/
def StayCategory.isTalentExtensionCategory : StayCategory → Bool
  | .ttps
  | .qmas
  | .gep
  | .asmtp
  | .iang => true
  | _ => false

def StayCategory.toSlug : StayCategory → String
  | .talentOrEmployment => "talent_or_employment"
  | .employment => "employment"
  | .ttps => "ttps"
  | .qmas => "qmas"
  | .iang => "iang"
  | .gep => "gep"
  | .asmtp => "asmtp"
  | .dependant => "dependant"
  | .student => "student"
  | .capitalInvestment => "capital_investment"
  | .ordinaryResidence => "ordinary_residence"
  | .foreignDomesticHelper => "foreign_domestic_helper"
  | .importedWorker => "imported_worker"
  | .importedWorkerSls => "imported_worker_sls"
  | .visitor => "visitor"
  | .detentionOrImprisonment => "detention_or_imprisonment"
  | .garrison => "garrison"
  | .consular => "consular"

def parseStayCategory (s : String) : Option StayCategory :=
  match s.trimAscii.toString with
  | "talent_or_employment" => some .talentOrEmployment
  | "employment" => some .employment
  | "ttps" => some .ttps
  | "qmas" => some .qmas
  | "iang" => some .iang
  | "gep" => some .gep
  | "asmtp" => some .asmtp
  | "dependant" => some .dependant
  | "student" => some .student
  | "capital_investment" => some .capitalInvestment
  | "ordinary_residence" => some .ordinaryResidence
  | "foreign_domestic_helper" => some .foreignDomesticHelper
  | "imported_worker" => some .importedWorker
  | "imported_worker_sls" => some .importedWorkerSls
  | "visitor" => some .visitor
  | "detention_or_imprisonment" => some .detentionOrImprisonment
  | "garrison" => some .garrison
  | "consular" => some .consular
  | _ => none

/-- Residence span record mirroring `{start_date, end_date, stay_category}`. -/
structure ResidencePeriod where
  startDate : YMD
  endDate : YMD
  stayCategory : StayCategory
  deriving Repr, DecidableEq

/-- Absence span record mirroring `{departure_date, return_date}`. -/
structure AbsencePeriod where
  departureDate : YMD
  returnDate : YMD
  deriving Repr, DecidableEq

/-- Gregorian `years`-anniversary clamping `Feb 29 -> Feb 28` in non-leap target years. -/
def gregorianAnniversary (start : YMD) (years : Nat) : YMD :=
  let targetYear := start.year + years
  if start.month == 2 && start.day == 29 && !isLeapYear targetYear then
    { year := targetYear, month := 2, day := 28 }
  else
    { year := targetYear, month := start.month, day := start.day }

/-- Signed Gregorian month addition with month-end clamping matching Python `_gregorian_add_months`. -/
def gregorianAddMonths (d : YMD) (months : Int) : YMD :=
  let month0 : Int := (d.month : Int) - 1 + months
  let year : Nat := ((d.year : Int) + Int.fdiv month0 12).toNat
  let month : Nat := (Int.fmod month0 12).toNat + 1
  let maxDay := daysInMonth year month
  { year := year, month := month, day := if d.day ≤ maxDay then d.day else maxDay }

/-- Exact 3-month subtraction with month-end clamping matching `_gregorian_add_months(d, -3)`. -/
def gregorianSub3Months (d : YMD) : YMD :=
  let year := if d.month ≤ 3 then d.year - 1 else d.year
  let month := if d.month ≤ 3 then d.month + 9 else d.month - 3
  let maxDay := daysInMonth year month
  { year := year, month := month, day := if d.day ≤ maxDay then d.day else maxDay }

/-- Strict lexicographic `<` on `(toDayNum s, toDayNum e)` for stable span sorting. -/
def dateSpanLt (a b : YMD × YMD) : Bool :=
  if toDayNum a.1 == toDayNum b.1 then
    decide (toDayNum a.2 < toDayNum b.2)
  else
    decide (toDayNum a.1 < toDayNum b.1)

private def insertDateSpan (x : YMD × YMD) : List (YMD × YMD) → List (YMD × YMD)
  | [] => [x]
  | y :: ys =>
    if dateSpanLt x y then
      x :: y :: ys
    else
      y :: insertDateSpan x ys

/-- Stable ascending sort by `(toDayNum s, toDayNum e)`. -/
def sortDateSpans (spans : List (YMD × YMD)) : List (YMD × YMD) :=
  spans.foldl (fun acc x => insertDateSpan x acc) []

private def mergeOrderedSpansAux (curS curE : YMD) : List (YMD × YMD) → List (YMD × YMD)
  | [] => [(curS, curE)]
  | (s, e) :: rest =>
    if toDayNum s ≤ toDayNum curE + 1 then
      let nextE := if toDayNum curE ≤ toDayNum e then e else curE
      mergeOrderedSpansAux curS nextE rest
    else
      (curS, curE) :: mergeOrderedSpansAux s e rest

/-- Sort date spans by `(toDayNum s, toDayNum e)` and merge whenever `toDayNum s ≤ toDayNum prev_e + 1`. -/
def mergeDateSpans (spans : List (YMD × YMD)) : List (YMD × YMD) :=
  match sortDateSpans spans with
  | [] => []
  | (s0, e0) :: rest => mergeOrderedSpansAux s0 e0 rest

/-- Clamp period end date to `evalDt`. -/
def clampEndToEval (endDt evalDt : YMD) : YMD :=
  if toDayNum endDt ≤ toDayNum evalDt then endDt else evalDt

/-- Active residence periods (`startDate ≤ evalDt`) with `endDate` clamped to `evalDt`. -/
def activeResidencePeriods (residencePeriods : List ResidencePeriod) (evalDt : YMD) :
    List (YMD × YMD × StayCategory) :=
  residencePeriods.filterMap fun p =>
    if toDayNum p.startDate ≤ toDayNum evalDt then
      some (p.startDate, clampEndToEval p.endDate evalDt, p.stayCategory)
    else
      none

/-- Active non-excluded qualifying spans clamped to `evalDt`. -/
def qualifyingSpans (residencePeriods : List ResidencePeriod) (evalDt : YMD) :
    List (YMD × YMD) :=
  residencePeriods.filterMap fun p =>
    if toDayNum p.startDate ≤ toDayNum evalDt && !p.stayCategory.isExcludedS2_4 then
      some (p.startDate, clampEndToEval p.endDate evalDt)
    else
      none

/-- Active Cap. 115 s.2(4) excluded spans clamped to `evalDt`. -/
def excludedSpans (residencePeriods : List ResidencePeriod) (evalDt : YMD) :
    List (YMD × YMD) :=
  residencePeriods.filterMap fun p =>
    if toDayNum p.startDate ≤ toDayNum evalDt && p.stayCategory.isExcludedS2_4 then
      some (p.startDate, clampEndToEval p.endDate evalDt)
    else
      none

/-- Merged continuous qualifying ordinary-residence streaks up to `evalDt`. -/
def mergedQualifyingStreaks (residencePeriods : List ResidencePeriod) (evalDt : YMD) :
    List (YMD × YMD) :=
  mergeDateSpans (qualifyingSpans residencePeriods evalDt)

/-- Merged Cap. 115 s.2(4) excluded spans up to `evalDt`. -/
def mergedExcludedSpans (residencePeriods : List ResidencePeriod) (evalDt : YMD) :
    List (YMD × YMD) :=
  mergeDateSpans (excludedSpans residencePeriods evalDt)

private def activeKeyStrictlyGreater (cand best : YMD × YMD) : Bool :=
  if toDayNum cand.2 == toDayNum best.2 then
    decide (toDayNum best.1 < toDayNum cand.1)
  else
    decide (toDayNum best.2 < toDayNum cand.2)

/--
  Select the `stayCategory` of the active period maximizing `(toDayNum clampedEnd, toDayNum startDate)`,
  returning the FIRST element achieving the maximum key when keys tie (matching Python `max(..., key=...)`).
-/
def latestStayCategory (residencePeriods : List ResidencePeriod) (evalDt : YMD) :
    Option StayCategory :=
  match activeResidencePeriods residencePeriods evalDt with
  | [] => none
  | (s0, e0, c0) :: rest =>
    let (_, _, bestCat) :=
      rest.foldl
        (fun (bS, bE, bC) (s, e, c) =>
          if activeKeyStrictlyGreater (s, e) (bS, bE) then
            (s, e, c)
          else
            (bS, bE, bC))
        (s0, e0, c0)
    some bestCat

/-- Select the governing streak `(streakStart, streakEnd)` and `hasCompleted7Years` verdict for `paragraphMode`. -/
def selectQualifyingStreak (paragraphMode : ParagraphMode) (mergedStreaks : List (YMD × YMD))
    (evalDt : YMD) : Option (YMD × YMD × Bool) :=
  match mergedStreaks.getLast? with
  | none => none
  | some (lastS, lastE) =>
    match paragraphMode with
    | .para2bChineseCitizen =>
      let qualifyingMatches :=
        mergedStreaks.filter fun (s, e) =>
          decide (toDayNum (gregorianAnniversary s 7) ≤ toDayNum e)
      match qualifyingMatches.getLast? with
      | some (qS, qE) => some (qS, qE, true)
      | none => some (lastS, lastE, false)
    | .para2dNonChinese =>
      let anniv7Yr := gregorianAnniversary lastS 7
      let has7Yr :=
        decide (toDayNum lastE = toDayNum evalDt) &&
          decide (toDayNum anniv7Yr ≤ toDayNum lastE)
      some (lastS, lastE, has7Yr)

/-- Clamped single-absence duration in days within `[streakStart, windowEnd]`. -/
def clampedAbsenceDays (streakStart windowEnd : YMD) (ab : AbsencePeriod) : Nat :=
  let clampedDep := if toDayNum streakStart ≤ toDayNum ab.departureDate then ab.departureDate else streakStart
  let clampedRet := if toDayNum ab.returnDate ≤ toDayNum windowEnd then ab.returnDate else windowEnd
  toDayNum clampedRet - toDayNum clampedDep

/-- Absences overlapping `[streakStart, windowEnd]`. -/
def overlappingAbsences (streakStart windowEnd : YMD) (absencePeriods : List AbsencePeriod) :
    List AbsencePeriod :=
  absencePeriods.filter fun ab =>
    decide (toDayNum streakStart ≤ toDayNum ab.returnDate) &&
      decide (toDayNum ab.departureDate ≤ toDayNum windowEnd)

/-- Verified output structure mirroring every field of Python `engine.eval_pr_7yr`. -/
structure Pr7YrResult where
  ruleId : String
  evaluationDateUsed : YMD
  paragraphMode : ParagraphMode
  regimeApplied : String
  qualifyingStreakStartDate : Option YMD
  qualifyingStreakEndDate : Option YMD
  sevenYearAnniversaryDate : Option YMD
  hasCompleted7Years : Bool
  qualifyingCalendarDaysElapsed : Nat
  excludedS2_4Days : Nat
  maxSingleAbsenceDays : Nat
  absencesOver180dCount : Nat
  requiresAbsenceExplanationRop145 : Bool
  extensionWindowOpenDate : Option YMD
  extensionWindowRule : Option String
  isWithinExtensionWindow : Bool
  staleWeightWarning : Option String
  deriving Repr, DecidableEq

/-- Pure-Lean evaluator mirroring `engine.eval_pr_7yr`. -/
def evalPr7Yr
    (paragraphMode : ParagraphMode)
    (residencePeriods : List ResidencePeriod)
    (absencePeriods : List AbsencePeriod)
    (evalDt : YMD)
    (currentLimitOfStayExpiry : Option YMD) : Pr7YrResult :=
  let mergedExcluded := mergedExcludedSpans residencePeriods evalDt
  let excludedS2_4Days :=
    mergedExcluded.foldl (fun acc (s, e) => acc + ((toDayNum e - toDayNum s) + 1)) 0
  let mergedStreaks := mergedQualifyingStreaks residencePeriods evalDt
  let latestCat := latestStayCategory residencePeriods evalDt
  let streakOpt := selectQualifyingStreak paragraphMode mergedStreaks evalDt
  let (streakStartOpt, streakEndOpt, anniv7YrOpt, has7Yr, elapsedDays) :=
    match streakOpt with
    | some (s, e, ok7) =>
      let anniv := gregorianAnniversary s 7
      (some s, some e, some anniv, ok7, toDayNum e - toDayNum s)
    | none =>
      (none, none, none, false, 0)
  let (maxSingleAbsenceDays, absencesOver180dCount) :=
    match streakStartOpt, streakEndOpt with
    | some streakStart, some streakEnd =>
      let windowEnd := if toDayNum streakEnd ≤ toDayNum evalDt then streakEnd else evalDt
      let activeAbs := overlappingAbsences streakStart windowEnd absencePeriods
      let maxDays :=
        activeAbs.foldl
          (fun acc ab => Nat.max acc (clampedAbsenceDays streakStart windowEnd ab))
          0
      let over180 :=
        (activeAbs.filter fun ab => decide (clampedAbsenceDays streakStart windowEnd ab > 180)).length
      (maxDays, over180)
    | _, _ => (0, 0)
  let requiresRop145 := decide (absencesOver180dCount > 0)
  let (extOpenOpt, extWindowRule, withinExt) :=
    match currentLimitOfStayExpiry with
    | none => (none, none, false)
    | some expDt =>
      let useTalent3m :=
        decide (talentExtension3mCutoffKey ≤ evalDt.toKey) &&
          match latestCat with
          | some c => c.isTalentExtensionCategory
          | none => false
      if useTalent3m then
        let openDt := gregorianSub3Months expDt
        let inside :=
          decide (toDayNum openDt ≤ toDayNum evalDt ∧ toDayNum evalDt ≤ toDayNum expDt)
        (some openDt, some "3_months_talent_post_2024_11_01", inside)
      else
        let openDay := toDayNum expDt - 28
        let openDt := fromDayNum openDay
        let inside :=
          decide (openDay ≤ toDayNum evalDt ∧ toDayNum evalDt ≤ toDayNum expDt)
        (some openDt, some "28_days_standard", inside)
  let paraLabel := paragraphMode.toLabel
  let extLabel :=
    if extWindowRule == some "3_months_talent_post_2024_11_01" then
      "ImmD 3-Month Talent Extension Filing Window (post-2024-11-01)"
    else
      "ImmD 28-Day Extension Filing Window"
  let regimeApplied :=
    s!"Cap. 115 Schedule 1 {paraLabel} 7-Year Continuous Ordinary Residence, s.2(4) Excluded Categories & {extLabel}"
  let staleWarning : Option String :=
    if excludedS2_4Days > 0 then
      some
        "Cap. 115 s.2(4) excludes stay as a foreign domestic helper, imported worker, or visitor from continuous ordinary residence; prior s.2(4) periods cannot merge into the 7-year streak."
    else if
      paragraphMode == .para2dNonChinese &&
        match streakEndOpt, anniv7YrOpt with
        | some streakEnd, some anniv7Yr =>
          decide (toDayNum streakEnd < toDayNum evalDt) &&
            decide (toDayNum anniv7Yr ≤ toDayNum streakEnd)
        | _, _ => false
    then
      some
        "Cap. 115 Schedule 1 Para. 2(d) requires the 7-year continuous ordinary residence streak to immediately precede the evaluation date; a historical 7-year streak separated by a gap or excluded s.2(4) stay does not qualify under Para. 2(d)."
    else if elapsedDays == 2555 && !has7Yr then
      some
        "Exact Gregorian 7-year anniversary requires 2,556 or 2,557 days across leap years; 2,555 days (7 * 365) falls short of 7 full calendar years."
    else if absencesOver180dCount > 0 then
      some
        "Single absence exceeding 180 continuous days triggers Form ROP145 documentary explanation of habitual residence and principal home ties."
    else
      none
  {
    ruleId := pr7YrRuleId
    evaluationDateUsed := evalDt
    paragraphMode := paragraphMode
    regimeApplied := regimeApplied
    qualifyingStreakStartDate := streakStartOpt
    qualifyingStreakEndDate := streakEndOpt
    sevenYearAnniversaryDate := anniv7YrOpt
    hasCompleted7Years := has7Yr
    qualifyingCalendarDaysElapsed := elapsedDays
    excludedS2_4Days := excludedS2_4Days
    maxSingleAbsenceDays := maxSingleAbsenceDays
    absencesOver180dCount := absencesOver180dCount
    requiresAbsenceExplanationRop145 := requiresRop145
    extensionWindowOpenDate := extOpenOpt
    extensionWindowRule := extWindowRule
    isWithinExtensionWindow := withinExt
    staleWeightWarning := staleWarning
  }

/-! ## Private Helper Lemmas -/

/--
  Closed-form linear reduction of Hinnant `toDayNum` across `1996 ≤ y ≤ 2097`
  (works seamlessly across the `1999 -> 2000` 400-year leap century boundary).
-/
private theorem toDayNum_linear_1996_2097
    (d : YMD)
    (hD1 : 1 ≤ d.day)
    (hY1 : 1996 ≤ (if d.month ≤ 2 then d.year - 1 else d.year))
    (hY2 : (if d.month ≤ 2 then d.year - 1 else d.year) ≤ 2097) :
    let y := if d.month ≤ 2 then d.year - 1 else d.year
    let mp := if d.month > 2 then d.month - 3 else d.month + 9
    toDayNum d = 365 * y + y / 4 - 15 + ((153 * mp + 2) / 5 + d.day - 1) := by
  unfold toDayNum
  dsimp
  omega

private theorem isLeapYear_1996_2097_iff
    (y : Nat) (h1 : 1996 ≤ y) (h2 : y ≤ 2097) :
    isLeapYear y = true ↔ y % 4 = 0 := by
  unfold isLeapYear
  by_cases h2000 : y = 2000
  · subst h2000
    decide
  · have hNot400 : (y % 400 == 0) = false := by
      cases hEq : (y % 400 == 0) with
      | false => rfl
      | true =>
        have hMod : y % 400 = 0 := eq_of_beq hEq
        omega
    have hNot100 : (y % 100 != 0) = true := by
      cases hEq : (y % 100 == 0) with
      | false =>
        simp [bne, hEq]
      | true =>
        have hMod : y % 100 = 0 := eq_of_beq hEq
        omega
    rw [hNot400, hNot100]
    simp

private theorem filterMap_insert_none
    {α β : Type} (f : α → Option β) (before after : List α) (p : α)
    (hNone : f p = none) :
    (before ++ p :: after).filterMap f = (before ++ after).filterMap f := by
  induction before with
  | nil =>
    simp [hNone]
  | cons x xs ih =>
    simp only [List.cons_append, List.filterMap_cons]
    cases f x with
    | none => exact ih
    | some y => exact congrArg (y :: ·) ih

private theorem getLast?_mem {α : Type} :
    ∀ {l : List α} {x : α}, l.getLast? = some x → x ∈ l
  | [], _, h => by simp at h
  | [a], x, h => by
    simp at h
    subst h
    exact List.Mem.head []
  | a :: b :: rest, x, h => by
    have hTail : (b :: rest).getLast? = some x := by
      simpa [List.getLast?] using h
    exact List.Mem.tail a (getLast?_mem hTail)

private theorem getLast?_isSome_of_ne_nil {α : Type} :
    ∀ {l : List α}, l ≠ [] → ∃ x, l.getLast? = some x
  | [], h => False.elim (h rfl)
  | [a], _ => ⟨a, rfl⟩
  | a :: b :: rest, _ => by
    have hSub : b :: rest ≠ [] := List.cons_ne_nil b rest
    rcases getLast?_isSome_of_ne_nil hSub with ⟨x, hx⟩
    refine ⟨x, ?_⟩
    simpa [List.getLast?] using hx

private theorem filter_length_pos_iff {α : Type} (p : α → Bool) (l : List α) :
    0 < (l.filter p).length ↔ ∃ x ∈ l, p x = true := by
  induction l with
  | nil =>
    simp
  | cons a rest ih =>
    cases hp : p a with
    | true =>
      simp only [List.filter, hp, List.length_cons]
      constructor
      · intro _
        exact ⟨a, List.Mem.head rest, hp⟩
      · intro _
        exact Nat.succ_pos _
    | false =>
      simp only [List.filter, hp, ih]
      constructor
      · rintro ⟨x, hxMem, hxP⟩
        exact ⟨x, List.Mem.tail a hxMem, hxP⟩
      · rintro ⟨x, hxMem, hxP⟩
        cases hxMem with
        | head =>
          rw [hxP] at hp
          contradiction
        | tail _ hTail =>
          exact ⟨x, hTail, hxP⟩

/-! ## The 5 Public Theorems -/

/--
  Theorem 1 (`seven_year_anniversary_exceeds_2555_days`):
  For every valid Gregorian start date `s` in `1997..2090`, the exact 7-year Gregorian
  anniversary (including `Feb 29 -> Feb 28` clamping) spans `2556` or `2557` calendar days —
  never `2555` (`7 * 365`).
-/
theorem seven_year_anniversary_exceeds_2555_days
    (s : YMD)
    (hValid :
      1997 ≤ s.year ∧ s.year ≤ 2090 ∧
        1 ≤ s.month ∧ s.month ≤ 12 ∧
        1 ≤ s.day ∧ s.day ≤ daysInMonth s.year s.month) :
    let diff := toDayNum (gregorianAnniversary s 7) - toDayNum s
    diff = 2556 ∨ diff = 2557 := by
  rcases s with ⟨y, m, d⟩
  rcases hValid with ⟨hY1, hY2, hM1, hM2, hD1, hD2⟩
  dsimp only at hY1 hY2 hM1 hM2 hD1 hD2 ⊢
  have hYs1 : 1996 ≤ (if m ≤ 2 then y - 1 else y) := by
    by_cases h : m ≤ 2 <;> simp [h] <;> omega
  have hYs2 : (if m ≤ 2 then y - 1 else y) ≤ 2097 := by
    by_cases h : m ≤ 2 <;> simp [h] <;> omega
  by_cases hFeb29 : m = 2 ∧ d = 29
  · rcases hFeb29 with ⟨rfl, rfl⟩
    have hLeapS : isLeapYear y = true := by
      unfold daysInMonth at hD2
      cases hL : isLeapYear y with
      | true => rfl
      | false =>
        simp [hL] at hD2
    have hMod4 : y % 4 = 0 :=
      (isLeapYear_1996_2097_iff y (by omega) (by omega)).mp hLeapS
    have hNotLeapTarget : isLeapYear (y + 7) = false := by
      cases hLT : isLeapYear (y + 7) with
      | false => rfl
      | true =>
        have hModT : (y + 7) % 4 = 0 :=
          (isLeapYear_1996_2097_iff (y + 7) (by omega) (by omega)).mp hLT
        omega
    have hAnniv :
        gregorianAnniversary { year := y, month := 2, day := 29 } 7 =
          { year := y + 7, month := 2, day := 28 } := by
      unfold gregorianAnniversary
      simp [hNotLeapTarget]
    rw [hAnniv]
    have hLinS := toDayNum_linear_1996_2097 { year := y, month := 2, day := 29 } hD1 hYs1 hYs2
    have hLinT :=
      toDayNum_linear_1996_2097
        { year := y + 7, month := 2, day := 28 }
        (by dsimp; omega)
        (by dsimp; omega)
        (by dsimp; omega)
    simp at hLinS hLinT
    rw [hLinT, hLinS]
    left
    omega
  · have hCondFalse : (m == 2 && d == 29 && !isLeapYear (y + 7)) = false := by
      cases hM : (m == 2) with
      | false => simp
      | true =>
        cases hD : (d == 29) with
        | false => simp
        | true =>
          exfalso
          exact hFeb29 ⟨eq_of_beq hM, eq_of_beq hD⟩
    have hAnniv :
        gregorianAnniversary { year := y, month := m, day := d } 7 =
          { year := y + 7, month := m, day := d } := by
      unfold gregorianAnniversary
      dsimp only
      rw [hCondFalse]
      rfl
    rw [hAnniv]
    have hYt1 : 1996 ≤ (if m ≤ 2 then y + 7 - 1 else y + 7) := by
      by_cases h : m ≤ 2 <;> simp [h] <;> omega
    have hYt2 : (if m ≤ 2 then y + 7 - 1 else y + 7) ≤ 2097 := by
      by_cases h : m ≤ 2 <;> simp [h] <;> omega
    have hLinS := toDayNum_linear_1996_2097 { year := y, month := m, day := d } hD1 hYs1 hYs2
    have hLinT := toDayNum_linear_1996_2097 { year := y + 7, month := m, day := d } hD1 hYt1 hYt2
    dsimp only at hLinS hLinT
    rw [hLinT, hLinS]
    by_cases hLe2 : m ≤ 2
    · have hNotGt2 : ¬ (m > 2) := by omega
      simp only [hLe2, hNotGt2, ↓reduceIte]
      generalize (153 * (m + 9) + 2) / 5 = k
      omega
    · have hGt2 : m > 2 := by omega
      simp only [hLe2, hGt2, ↓reduceIte]
      generalize (153 * (m - 3) + 2) / 5 = k
      omega

/--
  Theorem 2 (`s2_4_excluded_stays_never_contribute_or_bridge`):
  Inserting or appending any residence period `p` whose `p.stayCategory.isExcludedS2_4 = true`
  leaves `qualifyingSpans`, `mergedQualifyingStreaks`, `hasCompleted7Years`, and
  `qualifyingCalendarDaysElapsed` strictly unchanged (so an `s.2(4)` stay never contributes
  qualifying days and never bridges a `≥ 2`-day gap between qualifying spans).
-/
theorem s2_4_excluded_stays_never_contribute_or_bridge
    (mode : ParagraphMode)
    (before after : List ResidencePeriod)
    (p : ResidencePeriod)
    (abs : List AbsencePeriod)
    (evalDt : YMD)
    (expOpt : Option YMD)
    (hExcl : p.stayCategory.isExcludedS2_4 = true) :
    qualifyingSpans (before ++ p :: after) evalDt = qualifyingSpans (before ++ after) evalDt ∧
      qualifyingSpans ((before ++ after) ++ [p]) evalDt = qualifyingSpans (before ++ after) evalDt ∧
      mergedQualifyingStreaks (before ++ p :: after) evalDt =
        mergedQualifyingStreaks (before ++ after) evalDt ∧
      mergedQualifyingStreaks ((before ++ after) ++ [p]) evalDt =
        mergedQualifyingStreaks (before ++ after) evalDt ∧
      (evalPr7Yr mode (before ++ p :: after) abs evalDt expOpt).qualifyingStreakStartDate =
        (evalPr7Yr mode (before ++ after) abs evalDt expOpt).qualifyingStreakStartDate ∧
      (evalPr7Yr mode (before ++ p :: after) abs evalDt expOpt).hasCompleted7Years =
        (evalPr7Yr mode (before ++ after) abs evalDt expOpt).hasCompleted7Years ∧
      (evalPr7Yr mode (before ++ p :: after) abs evalDt expOpt).qualifyingCalendarDaysElapsed =
        (evalPr7Yr mode (before ++ after) abs evalDt expOpt).qualifyingCalendarDaysElapsed := by
  have hDrop :
      (if toDayNum p.startDate ≤ toDayNum evalDt && !p.stayCategory.isExcludedS2_4 then
        some (p.startDate, clampEndToEval p.endDate evalDt)
      else
        none) = none := by
    simp [hExcl]
  have hQualInsert :
      qualifyingSpans (before ++ p :: after) evalDt = qualifyingSpans (before ++ after) evalDt := by
    unfold qualifyingSpans
    exact filterMap_insert_none _ before after p hDrop
  have hQualAppend :
      qualifyingSpans ((before ++ after) ++ [p]) evalDt = qualifyingSpans (before ++ after) evalDt := by
    have h1 := filterMap_insert_none
      (fun q : ResidencePeriod =>
        if toDayNum q.startDate ≤ toDayNum evalDt && !q.stayCategory.isExcludedS2_4 then
          some (q.startDate, clampEndToEval q.endDate evalDt)
        else
          none)
      (before ++ after) [] p hDrop
    simpa [qualifyingSpans] using h1
  have hMergedInsert :
      mergedQualifyingStreaks (before ++ p :: after) evalDt =
        mergedQualifyingStreaks (before ++ after) evalDt := by
    unfold mergedQualifyingStreaks
    rw [hQualInsert]
  have hMergedAppend :
      mergedQualifyingStreaks ((before ++ after) ++ [p]) evalDt =
        mergedQualifyingStreaks (before ++ after) evalDt := by
    unfold mergedQualifyingStreaks
    rw [hQualAppend]
  refine ⟨hQualInsert, hQualAppend, hMergedInsert, hMergedAppend, ?_, ?_, ?_⟩
  · unfold evalPr7Yr
    dsimp only
    rw [hMergedInsert]
  · unfold evalPr7Yr
    dsimp only
    rw [hMergedInsert]
  · unfold evalPr7Yr
    dsimp only
    rw [hMergedInsert]

/--
  Theorem 3 (`para_2d_implies_para_2b_and_requires_immediate_precedence`):
  1. Completion of 7 years under Para. 2(d) implies completion under Para. 2(b).
  2. Whenever the final merged qualifying streak ends strictly before `evalDt`
     (`toDayNum streakEnd < toDayNum evalDt`), Para. 2(d) evaluates `hasCompleted7Years = false`
     even if an earlier historical `≥ 7`-year streak makes Para. 2(b) `true`.
-/
theorem para_2d_implies_para_2b_and_requires_immediate_precedence
    (res : List ResidencePeriod)
    (abs : List AbsencePeriod)
    (evalDt : YMD)
    (expOpt : Option YMD) :
    ((evalPr7Yr .para2dNonChinese res abs evalDt expOpt).hasCompleted7Years = true →
      (evalPr7Yr .para2bChineseCitizen res abs evalDt expOpt).hasCompleted7Years = true) ∧
    (∀ streakStart streakEnd,
      (mergedQualifyingStreaks res evalDt).getLast? = some (streakStart, streakEnd) →
      toDayNum streakEnd < toDayNum evalDt →
      (evalPr7Yr .para2dNonChinese res abs evalDt expOpt).hasCompleted7Years = false ∧
        ((∃ hist ∈ mergedQualifyingStreaks res evalDt,
            toDayNum (gregorianAnniversary hist.1 7) ≤ toDayNum hist.2) →
          (evalPr7Yr .para2bChineseCitizen res abs evalDt expOpt).hasCompleted7Years = true)) := by
  constructor
  · intro h2d
    unfold evalPr7Yr selectQualifyingStreak at h2d ⊢
    dsimp only at h2d ⊢
    cases hLast : (mergedQualifyingStreaks res evalDt).getLast? with
    | none =>
      rw [hLast] at h2d
      simp at h2d
    | some lastPair =>
      rcases lastPair with ⟨lastS, lastE⟩
      rw [hLast] at h2d
      dsimp only at h2d ⊢
      rw [Bool.and_eq_true] at h2d
      have hAnnivLe : toDayNum (gregorianAnniversary lastS 7) ≤ toDayNum lastE :=
        of_decide_eq_true h2d.2
      have hMem : (lastS, lastE) ∈ mergedQualifyingStreaks res evalDt :=
        getLast?_mem hLast
      let pred : YMD × YMD → Bool := fun (s, e) =>
        decide (toDayNum (gregorianAnniversary s 7) ≤ toDayNum e)
      have hInFilter : (lastS, lastE) ∈ (mergedQualifyingStreaks res evalDt).filter pred := by
        rw [List.mem_filter]
        exact ⟨hMem, decide_eq_true hAnnivLe⟩
      have hNonEmpty : (mergedQualifyingStreaks res evalDt).filter pred ≠ [] := by
        intro hNil
        rw [hNil] at hInFilter
        cases hInFilter
      rcases getLast?_isSome_of_ne_nil hNonEmpty with ⟨⟨qS, qE⟩, hQLast⟩
      change
        (match
          (match ((mergedQualifyingStreaks res evalDt).filter pred).getLast? with
          | some (qS, qE) => some (qS, qE, true)
          | none => some (lastS, lastE, false))
        with
        | some (s, e, ok7) => (some s, some e, some (gregorianAnniversary s 7), ok7, toDayNum e - toDayNum s)
        | none => (none, none, none, false, 0)).2.2.2.1 = true
      rw [hQLast]
  · intro streakStart streakEnd hLast hStrictLt
    constructor
    · unfold evalPr7Yr selectQualifyingStreak
      dsimp only
      rw [hLast]
      dsimp only
      have hNe : ¬ (toDayNum streakEnd = toDayNum evalDt) := by omega
      simp [hNe]
    · rintro ⟨⟨hS, hE⟩, hMem, hGe7⟩
      unfold evalPr7Yr selectQualifyingStreak
      dsimp only
      rw [hLast]
      dsimp only
      let pred : YMD × YMD → Bool := fun (s, e) =>
        decide (toDayNum (gregorianAnniversary s 7) ≤ toDayNum e)
      have hInFilter : (hS, hE) ∈ (mergedQualifyingStreaks res evalDt).filter pred := by
        rw [List.mem_filter]
        exact ⟨hMem, decide_eq_true hGe7⟩
      have hNonEmpty : (mergedQualifyingStreaks res evalDt).filter pred ≠ [] := by
        intro hNil
        rw [hNil] at hInFilter
        cases hInFilter
      rcases getLast?_isSome_of_ne_nil hNonEmpty with ⟨⟨qS, qE⟩, hQLast⟩
      change
        (match
          (match ((mergedQualifyingStreaks res evalDt).filter pred).getLast? with
          | some (qS, qE) => some (qS, qE, true)
          | none => some (streakStart, streakEnd, false))
        with
        | some (s, e, ok7) => (some s, some e, some (gregorianAnniversary s 7), ok7, toDayNum e - toDayNum s)
        | none => (none, none, none, false, 0)).2.2.2.1 = true
      rw [hQLast]

/--
  Theorem 4 (`rop145_flag_iff_clamped_absence_gt_180`):
  When `mergedQualifyingStreaks` is non-empty with selected streak `(streakStart, streakEnd)` and
  `windowEnd := if toDayNum streakEnd ≤ toDayNum evalDt then streakEnd else evalDt`,
  `requiresAbsenceExplanationRop145 = true` iff there exists an absence period overlapping
  `[streakStart, windowEnd]` whose clamped duration strictly exceeds `180` days
  (`180` days evaluates to `false`; `181` days evaluates to `true`).
-/
theorem rop145_flag_iff_clamped_absence_gt_180
    (mode : ParagraphMode)
    (res : List ResidencePeriod)
    (absencePeriods : List AbsencePeriod)
    (evalDt : YMD)
    (expOpt : Option YMD)
    (streakStart streakEnd : YMD)
    (ok7 : Bool)
    (hSel :
      selectQualifyingStreak mode (mergedQualifyingStreaks res evalDt) evalDt =
        some (streakStart, streakEnd, ok7)) :
    let windowEnd := if toDayNum streakEnd ≤ toDayNum evalDt then streakEnd else evalDt
    ((evalPr7Yr mode res absencePeriods evalDt expOpt).requiresAbsenceExplanationRop145 = true ↔
      ∃ ab ∈ absencePeriods,
        toDayNum streakStart ≤ toDayNum ab.returnDate ∧
          toDayNum ab.departureDate ≤ toDayNum windowEnd ∧
          clampedAbsenceDays streakStart windowEnd ab > 180) ∧
    (evalPr7Yr
      .para2dNonChinese
      [{ startDate := { year := 2020, month := 1, day := 1 },
         endDate := { year := 2026, month := 12, day := 13 },
         stayCategory := .qmas }]
      [{ departureDate := { year := 2024, month := 1, day := 1 },
         returnDate := { year := 2024, month := 6, day := 29 } }]
      { year := 2026, month := 12, day := 13 }
      none).requiresAbsenceExplanationRop145 = false ∧
    (evalPr7Yr
      .para2dNonChinese
      [{ startDate := { year := 2020, month := 1, day := 1 },
         endDate := { year := 2026, month := 12, day := 13 },
         stayCategory := .qmas }]
      [{ departureDate := { year := 2024, month := 1, day := 1 },
         returnDate := { year := 2024, month := 6, day := 30 } }]
      { year := 2026, month := 12, day := 13 }
      none).requiresAbsenceExplanationRop145 = true := by
  dsimp only
  refine ⟨?_, by decide, by decide⟩
  let windowEnd := if toDayNum streakEnd ≤ toDayNum evalDt then streakEnd else evalDt
  have hLhs :
      (evalPr7Yr mode res absencePeriods evalDt expOpt).requiresAbsenceExplanationRop145 =
        decide
          (0 <
            ((overlappingAbsences streakStart windowEnd absencePeriods).filter
              (fun ab => decide (clampedAbsenceDays streakStart windowEnd ab > 180))).length) := by
    unfold evalPr7Yr
    dsimp only
    rw [hSel]
  rw [hLhs, decide_eq_true_iff, filter_length_pos_iff]
  unfold overlappingAbsences
  constructor
  · rintro ⟨ab, hInOverlap, hGt180⟩
    rw [List.mem_filter] at hInOverlap
    rcases hInOverlap with ⟨hMem, hOverlapBool⟩
    rw [Bool.and_eq_true] at hOverlapBool
    exact ⟨
      ab,
      hMem,
      of_decide_eq_true hOverlapBool.1,
      of_decide_eq_true hOverlapBool.2,
      of_decide_eq_true hGt180
    ⟩
  · rintro ⟨ab, hMem, hRet, hDep, hGt180⟩
    refine ⟨ab, ?_, decide_eq_true hGt180⟩
    rw [List.mem_filter]
    refine ⟨hMem, ?_⟩
    rw [Bool.and_eq_true]
    exact ⟨decide_eq_true hRet, decide_eq_true hDep⟩

/--
  Theorem 5 (`talent_3m_window_strictly_wider_than_28d_standard`):
  For every valid Gregorian `expiryDate` in `1997..2095`,
  `toDayNum (gregorianSub3Months expiryDate) < toDayNum expiryDate - 28` (strictly earlier by at
  least 61 extra days), so whenever `evalDt.toKey ≥ 20241101` and `latestStayCategory` is a
  talent extension category, every `evalDt` inside the standard 28-day window is also inside
  the 3-month talent extension window (`isWithinExtensionWindow = true`).
-/
theorem talent_3m_window_strictly_wider_than_28d_standard
    (expiryDate : YMD)
    (hValid :
      1997 ≤ expiryDate.year ∧ expiryDate.year ≤ 2095 ∧
        1 ≤ expiryDate.month ∧ expiryDate.month ≤ 12 ∧
        1 ≤ expiryDate.day ∧ expiryDate.day ≤ daysInMonth expiryDate.year expiryDate.month) :
    toDayNum (gregorianSub3Months expiryDate) < toDayNum expiryDate - 28 ∧
      (∀ (mode : ParagraphMode) (res : List ResidencePeriod) (abs : List AbsencePeriod)
         (evalDt : YMD) (cat : StayCategory),
        20241101 ≤ evalDt.toKey →
        latestStayCategory res evalDt = some cat →
        cat.isTalentExtensionCategory = true →
        toDayNum expiryDate - 28 ≤ toDayNum evalDt →
        toDayNum evalDt ≤ toDayNum expiryDate →
        (evalPr7Yr mode res abs evalDt (some expiryDate)).isWithinExtensionWindow = true) := by
  have hStrict : toDayNum (gregorianSub3Months expiryDate) < toDayNum expiryDate - 28 := by
    rcases expiryDate with ⟨y, m, d⟩
    rcases hValid with ⟨hY1, hY2, hM1, hM2, hD1, hD2⟩
    dsimp only at hY1 hY2 hM1 hM2 hD1 hD2 ⊢
    have hM12 :
        m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
        m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
    rcases hM12 with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
    · simp only [daysInMonth] at hD2
      have hSub : gregorianSub3Months { year := y, month := 1, day := d } = { year := y - 1, month := 10, day := d } := by
        unfold gregorianSub3Months
        simp [daysInMonth, hD2]
      rw [hSub]
      have h1 := toDayNum_linear_1996_2097 { year := y - 1, month := 10, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 1, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · unfold daysInMonth at hD2
      have hDLe30 : d ≤ 30 := by
        cases hL : isLeapYear y <;> (rw [hL] at hD2; simp at hD2; omega)
      have hSub : gregorianSub3Months { year := y, month := 2, day := d } = { year := y - 1, month := 11, day := d } := by
        unfold gregorianSub3Months
        simp [daysInMonth, hDLe30]
      rw [hSub]
      have h1 := toDayNum_linear_1996_2097 { year := y - 1, month := 11, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 2, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hSub : gregorianSub3Months { year := y, month := 3, day := d } = { year := y - 1, month := 12, day := d } := by
        unfold gregorianSub3Months
        simp [daysInMonth, hD2]
      rw [hSub]
      have h1 := toDayNum_linear_1996_2097 { year := y - 1, month := 12, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 3, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hDLe31 : d ≤ 31 := by omega
      have hSub : gregorianSub3Months { year := y, month := 4, day := d } = { year := y, month := 1, day := d } := by
        unfold gregorianSub3Months
        simp [daysInMonth, hDLe31]
      rw [hSub]
      have h1 := toDayNum_linear_1996_2097 { year := y, month := 1, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 4, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hSub :
          gregorianSub3Months { year := y, month := 5, day := d } =
            { year := y, month := 2, day := if d ≤ daysInMonth y 2 then d else daysInMonth y 2 } := rfl
      rw [hSub]
      have hDim2 : 28 ≤ daysInMonth y 2 ∧ daysInMonth y 2 ≤ 29 := by
        unfold daysInMonth
        cases isLeapYear y <;> simp
      have hClampPos : 1 ≤ (if d ≤ daysInMonth y 2 then d else daysInMonth y 2) := by
        by_cases hC : d ≤ daysInMonth y 2 <;> simp [hC] <;> omega
      have hClampLe : (if d ≤ daysInMonth y 2 then d else daysInMonth y 2) ≤ 29 := by
        by_cases hC : d ≤ daysInMonth y 2 <;> simp [hC] <;> omega
      have h1 :=
        toDayNum_linear_1996_2097
          { year := y, month := 2, day := if d ≤ daysInMonth y 2 then d else daysInMonth y 2 }
          hClampPos
          (by dsimp; omega)
          (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 5, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hDLe31 : d ≤ 31 := by omega
      have hSub : gregorianSub3Months { year := y, month := 6, day := d } = { year := y, month := 3, day := d } := by
        unfold gregorianSub3Months
        simp [daysInMonth, hDLe31]
      rw [hSub]
      have h1 := toDayNum_linear_1996_2097 { year := y, month := 3, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 6, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hSub :
          gregorianSub3Months { year := y, month := 7, day := d } =
            { year := y, month := 4, day := if d ≤ 30 then d else 30 } := rfl
      rw [hSub]
      have hClampPos : 1 ≤ (if d ≤ 30 then d else 30) := by
        by_cases hC : d ≤ 30 <;> simp [hC] <;> omega
      have hClampLe : (if d ≤ 30 then d else 30) ≤ 30 := by
        by_cases hC : d ≤ 30 <;> simp [hC] <;> omega
      have h1 := toDayNum_linear_1996_2097 { year := y, month := 4, day := if d ≤ 30 then d else 30 } hClampPos (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 7, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hSub : gregorianSub3Months { year := y, month := 8, day := d } = { year := y, month := 5, day := d } := by
        unfold gregorianSub3Months
        simp [daysInMonth, hD2]
      rw [hSub]
      have h1 := toDayNum_linear_1996_2097 { year := y, month := 5, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 8, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hSub : gregorianSub3Months { year := y, month := 9, day := d } = { year := y, month := 6, day := d } := by
        unfold gregorianSub3Months
        simp [daysInMonth, hD2]
      rw [hSub]
      have h1 := toDayNum_linear_1996_2097 { year := y, month := 6, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 9, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hSub : gregorianSub3Months { year := y, month := 10, day := d } = { year := y, month := 7, day := d } := by
        unfold gregorianSub3Months
        simp [daysInMonth, hD2]
      rw [hSub]
      have h1 := toDayNum_linear_1996_2097 { year := y, month := 7, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 10, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hDLe31 : d ≤ 31 := by omega
      have hSub : gregorianSub3Months { year := y, month := 11, day := d } = { year := y, month := 8, day := d } := by
        unfold gregorianSub3Months
        simp [daysInMonth, hDLe31]
      rw [hSub]
      have h1 := toDayNum_linear_1996_2097 { year := y, month := 8, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 11, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
    · simp only [daysInMonth] at hD2
      have hSub :
          gregorianSub3Months { year := y, month := 12, day := d } =
            { year := y, month := 9, day := if d ≤ 30 then d else 30 } := rfl
      rw [hSub]
      have hClampPos : 1 ≤ (if d ≤ 30 then d else 30) := by
        by_cases hC : d ≤ 30 <;> simp [hC] <;> omega
      have hClampLe : (if d ≤ 30 then d else 30) ≤ 30 := by
        by_cases hC : d ≤ 30 <;> simp [hC] <;> omega
      have h1 := toDayNum_linear_1996_2097 { year := y, month := 9, day := if d ≤ 30 then d else 30 } hClampPos (by dsimp; omega) (by dsimp; omega)
      have h2 := toDayNum_linear_1996_2097 { year := y, month := 12, day := d } hD1 (by dsimp; omega) (by dsimp; omega)
      simp at h1 h2; rw [h1, h2]; try (split <;> omega)
      try omega
  refine ⟨hStrict, ?_⟩
  intro mode res abs evalDt cat hKey hLatest hTalent hLo hHi
  unfold evalPr7Yr
  dsimp only
  have hPost : decide (talentExtension3mCutoffKey ≤ evalDt.toKey) = true :=
    decide_eq_true hKey
  simp only [hPost, hLatest, hTalent, Bool.true_and, ↓reduceIte]
  apply decide_eq_true
  exact ⟨Nat.le_of_lt (Nat.lt_of_lt_of_le hStrict hLo), hHi⟩

/-! ## CLI Parser and Proof-Carrying JSON Receipt Emitter -/

/-- Canonical full Lean theorem names emitted in Proof-Carrying JSON receipts. -/
def pr7YrLeanTheorems : List String := [
  "HKRules.Rules.ImmD.OrdinaryResidence7Yr.seven_year_anniversary_exceeds_2555_days",
  "HKRules.Rules.ImmD.OrdinaryResidence7Yr.s2_4_excluded_stays_never_contribute_or_bridge",
  "HKRules.Rules.ImmD.OrdinaryResidence7Yr.para_2d_implies_para_2b_and_requires_immediate_precedence",
  "HKRules.Rules.ImmD.OrdinaryResidence7Yr.rop145_flag_iff_clamped_absence_gt_180",
  "HKRules.Rules.ImmD.OrdinaryResidence7Yr.talent_3m_window_strictly_wider_than_28d_standard"
]

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptYmd (opt : Option YMD) : String :=
  jOptStr (opt.map YMD.toISO)

private def parseResidenceTriple (idx : Nat) (raw : String) : Except String ResidencePeriod := do
  match raw.trimAscii.toString.splitOn ":" with
  | [sStr, eStr, catStr] =>
    let sDt ← parseIsoStrict s!"residence_periods[{idx}].start_date" sStr
    let eDt ← parseIsoStrict s!"residence_periods[{idx}].end_date" eStr
    if toDayNum eDt < toDayNum sDt then
      .error s!"residence_periods[{idx}].end_date cannot precede start_date."
    let cat ←
      match parseStayCategory catStr with
      | some c => .ok c
      | none => .error s!"residence_periods[{idx}].stay_category invalid: {catStr}"
    .ok { startDate := sDt, endDate := eDt, stayCategory := cat }
  | _ =>
    .error s!"residence_periods[{idx}] must be formatted as start_iso:end_iso:stay_category, got: {raw}"

private def parseResidencesCsv (csv : String) : Except String (List ResidencePeriod) := do
  let s := csv.trimAscii.toString
  if s.isEmpty || s == "none" || s == "-" then
    .error "residence_periods must be a list of 1..64 period objects."
  let items := s.splitOn ","
  if items.isEmpty || items.length > 64 then
    .error "residence_periods must be a list of 1..64 period objects."
  let rec loop (idx : Nat) : List String → Except String (List ResidencePeriod)
    | [] => .ok []
    | x :: xs => do
      let p ← parseResidenceTriple idx x
      let rest ← loop (idx + 1) xs
      .ok (p :: rest)
  loop 0 items

private def parseAbsencePair (idx : Nat) (raw : String) : Except String AbsencePeriod := do
  match raw.trimAscii.toString.splitOn ":" with
  | [depStr, retStr] =>
    let depDt ← parseIsoStrict s!"absence_periods[{idx}].departure_date" depStr
    let retDt ← parseIsoStrict s!"absence_periods[{idx}].return_date" retStr
    if toDayNum retDt < toDayNum depDt then
      .error s!"absence_periods[{idx}].return_date cannot precede departure_date."
    .ok { departureDate := depDt, returnDate := retDt }
  | _ =>
    .error s!"absence_periods[{idx}] must be formatted as dep_iso:ret_iso, got: {raw}"

private def parseAbsencesCsv (csv : String) : Except String (List AbsencePeriod) := do
  let s := csv.trimAscii.toString
  if s.isEmpty || s == "none" || s == "-" then
    .ok []
  else
    let items := s.splitOn ","
    if items.length > 128 then
      .error "absence_periods must be a list of at most 128 period objects."
    let rec loop (idx : Nat) : List String → Except String (List AbsencePeriod)
      | [] => .ok []
      | x :: xs => do
        let ab ← parseAbsencePair idx x
        let rest ← loop (idx + 1) xs
        .ok (ab :: rest)
    loop 0 items

private def parseOptionalExpiry (s : String) : Except String (Option YMD) := do
  let trimmed := s.trimAscii.toString
  if trimmed.isEmpty || trimmed == "none" || trimmed == "-" then
    .ok none
  else
    let d ← parseIsoStrict "current_limit_of_stay_expiry" trimmed
    .ok (some d)

/--
  CLI entry point matching:
  `hk-rules pr7yr <paragraph_mode> <eval_iso> <residences_csv> <absences_csv_or_none> <expiry_iso_or_none>`
-/
def evalPr7YrCli
    (paraModeStr evalIso residencesCsv absencesCsv expiryStr : String) :
    Except String String := do
  let paraMode ←
    match parseParagraphMode paraModeStr with
    | some m => .ok m
    | none =>
      .error "paragraph_mode must be 'para_2b_chinese_citizen' or 'para_2d_non_chinese'."
  let evalDt ← parseIsoStrict "evaluation_date" evalIso
  let residences ← parseResidencesCsv residencesCsv
  let absences ← parseAbsencesCsv absencesCsv
  let expiryOpt ← parseOptionalExpiry expiryStr
  let r := evalPr7Yr paraMode residences absences evalDt expiryOpt
  let baseFields : List (String × String) := [
    ("ok", jBool true),
    ("rule_id", jStr r.ruleId),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (pr7YrLeanTheorems.map jStr)),
    ("evaluation_date_used", jStr r.evaluationDateUsed.toISO),
    ("paragraph_mode", jStr r.paragraphMode.toSlug),
    ("regime_applied", jStr r.regimeApplied),
    ("qualifying_streak_start_date", jOptYmd r.qualifyingStreakStartDate),
    ("seven_year_anniversary_date", jOptYmd r.sevenYearAnniversaryDate),
    ("has_completed_7_years", jBool r.hasCompleted7Years),
    ("qualifying_calendar_days_elapsed", jNat r.qualifyingCalendarDaysElapsed),
    ("excluded_s2_4_days", jNat r.excludedS2_4Days),
    ("max_single_absence_days", jNat r.maxSingleAbsenceDays),
    ("absences_over_180d_count", jNat r.absencesOver180dCount),
    ("requires_absence_explanation_rop145", jBool r.requiresAbsenceExplanationRop145),
    ("extension_window_open_date", jOptYmd r.extensionWindowOpenDate),
    ("extension_window_rule", jOptStr r.extensionWindowRule),
    ("is_within_extension_window", jBool r.isWithinExtensionWindow)
  ]
  let allFields :=
    match r.staleWeightWarning with
    | some w => baseFields ++ [("stale_weight_warning", jStr w)]
    | none => baseFields
  .ok (jObj allFields)

end HKRules.Rules.ImmD.OrdinaryResidence7Yr
