/-
  HKRules.Rules.Cap57.Continuous468
  Employment Ordinance (Cap. 57) First Schedule "Continuous Contract" evaluator,
  implementing the Employment (Amendment) Ordinance 2025 ("468" Rule) effective 18 January 2026.
-/

import HKRules.Kernel.EffectiveDate

namespace HKRules.Rules.Cap57.Continuous468

open HKRules.Kernel.EffectiveDate

structure WeekRecord where
  weekEndDate : YMD
  tenths : Nat
  deriving Repr, DecidableEq

def legacy18h : Nat := 180
def post2026_17h : Nat := 170
def post2026_68h : Nat := 680

/-- Sum of the last `n` entries of `xs` (all of `xs` when `n ≥ xs.size`). -/
def sumLastN (xs : Array Nat) (n : Nat) : Nat :=
  (xs.toList.drop (xs.size - n)).foldl (· + ·) 0

/-- Sum of the first `n` weekly hours of `weeks`. -/
def sumFirstNTenths (weeks : Array WeekRecord) (n : Nat) : Nat :=
  ((weeks.toList.take n).map (·.tenths)).foldl (· + ·) 0

/--
  `priorWeekHours` holds the hours of up to 3 weeks immediately before `weeks[0]` (oldest first).
  For `idx < 3`, the 68-hour four-week window reaches back into those weeks; if they are not supplied
  the week is treated as not qualifying (the Python receipt reports it as `undetermined`).
-/
def weekQualifies (weeks : Array WeekRecord) (idx : Nat) (priorEmploymentWeeks : Nat := 0)
    (priorWeekHours : Array Nat := #[]) : Bool :=
  if h : idx < weeks.size then
    let rec_i := weeks[idx]
    let isPost2026 := YMD.le cap57Rule468Cutoff rec_i.weekEndDate
    if !isPost2026 then
      rec_i.tenths ≥ legacy18h
    else
      if rec_i.tenths ≥ post2026_17h then
        true
      else
        let totalTenureIdx := priorEmploymentWeeks + idx
        if totalTenureIdx < 3 then
          false
        else if idx ≥ 3 then
          let w0 := weeks[idx - 3].tenths
          let w1 := weeks[idx - 2].tenths
          let w2 := weeks[idx - 1].tenths
          let w3 := rec_i.tenths
          w0 + w1 + w2 + w3 ≥ post2026_68h
        else if 3 - idx ≤ priorWeekHours.size then
          sumLastN priorWeekHours (3 - idx) + sumFirstNTenths weeks idx + rec_i.tenths ≥ post2026_68h
        else
          false
  else
    false

structure EvalSummary where
  weekVerdicts : List Bool
  longestConsecutiveStreak : Nat
  currentConsecutiveStreak : Nat
  isContinuousContract : Bool
  deriving Repr, DecidableEq

def evaluateSchedule (weeks : List WeekRecord) (priorEmploymentWeeks : Nat := 0)
    (priorWeekHours : Array Nat := #[]) : EvalSummary :=
  let arr := weeks.toArray
  let indices := List.range arr.size
  let verdicts := indices.map (fun i => weekQualifies arr i priorEmploymentWeeks priorWeekHours)
  let (cur, best) :=
    verdicts.foldl
      (fun (cur, best) ok =>
        if ok then
          let cur' := cur + 1
          (cur', if cur' > best then cur' else best)
        else
          (0, best))
      (0, 0)
  {
    weekVerdicts := verdicts
    longestConsecutiveStreak := best
    currentConsecutiveStreak := cur
    isContinuousContract := best ≥ 4
  }

def evaluateLegacy418 (weeks : List WeekRecord) : Bool :=
  let (_, best) :=
    weeks.foldl
      (fun (cur, best) w =>
        if w.tenths ≥ legacy18h then
          let cur' := cur + 1
          (cur', if cur' > best then cur' else best)
        else
          (0, best))
      (0, 0)
  best ≥ 4

theorem legacy18h_implies_post2026_17h (t : Nat) (h : t ≥ legacy18h) :
    t ≥ post2026_17h := by
  unfold legacy18h post2026_17h at *
  omega

theorem note1_first_three_weeks_exclusion_trap :
    let d1 : YMD := { year := 2026, month := 1, day := 31 }
    let d2 : YMD := { year := 2026, month := 2, day := 7 }
    let d3 : YMD := { year := 2026, month := 2, day := 14 }
    let d4 : YMD := { year := 2026, month := 2, day := 21 }
    let sched : List WeekRecord := [
      { weekEndDate := d1, tenths := 100 },
      { weekEndDate := d2, tenths := 100 },
      { weekEndDate := d3, tenths := 500 },
      { weekEndDate := d4, tenths := 200 }
    ]
    (evaluateSchedule sched 0).isContinuousContract = false := by
  decide

theorem rule468_rescues_week4_dip :
    let d1 : YMD := { year := 2026, month := 1, day := 31 }
    let d2 : YMD := { year := 2026, month := 2, day := 7 }
    let d3 : YMD := { year := 2026, month := 2, day := 14 }
    let d4 : YMD := { year := 2026, month := 2, day := 21 }
    let sched : List WeekRecord := [
      { weekEndDate := d1, tenths := 200 },
      { weekEndDate := d2, tenths := 200 },
      { weekEndDate := d3, tenths := 180 },
      { weekEndDate := d4, tenths := 100 }
    ]
    (evaluateSchedule sched 0).isContinuousContract = true ∧
      evaluateLegacy418 sched = false := by
  decide

theorem straddle_cutoff_jan_18_2026 :
    let pre : List WeekRecord := [{ weekEndDate := { year := 2026, month := 1, day := 17 }, tenths := 175 }]
    let post : List WeekRecord := [{ weekEndDate := { year := 2026, month := 1, day := 24 }, tenths := 175 }]
    (evaluateSchedule pre 0).weekVerdicts = [false] ∧
      (evaluateSchedule post 0).weekVerdicts = [true] := by
  decide

theorem prior_week_hours_resolve_first_week_68h_window :
    let sched : List WeekRecord := [{ weekEndDate := { year := 2026, month := 2, day := 7 }, tenths := 100 }]
    (evaluateSchedule sched 52 #[200, 200, 180]).weekVerdicts = [true] ∧
      (evaluateSchedule sched 52 #[200, 200, 170]).weekVerdicts = [false] ∧
      (evaluateSchedule sched 52).weekVerdicts = [false] := by
  decide

end HKRules.Rules.Cap57.Continuous468
