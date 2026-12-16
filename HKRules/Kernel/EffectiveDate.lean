/-
  HKRules.Kernel.EffectiveDate
  Deterministic ISO-8601 date representation and statutory regime cutoffs.
-/

namespace HKRules.Kernel.EffectiveDate

/-- Calendar date in Gregorian YYYY-MM-DD order. -/
structure YMD where
  year : Nat
  month : Nat
  day : Nat
  deriving Repr, DecidableEq

/-- Monotone integer date key `YYYYMMDD` for exact chronological ordering. -/
def YMD.toKey (d : YMD) : Nat :=
  d.year * 10000 + d.month * 100 + d.day

def YMD.le (a b : YMD) : Bool :=
  decide (a.toKey ≤ b.toKey)

private def pad2 (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

def YMD.toISO (d : YMD) : String :=
  s!"{d.year}-{pad2 d.month}-{pad2 d.day}"

/-- Leap year rule in the proleptic Gregorian calendar. -/
def isLeapYear (y : Nat) : Bool :=
  (y % 4 == 0 && y % 100 != 0) || (y % 400 == 0)

/-- Exact calendar day count for month `m` in year `y`. -/
def daysInMonth (y m : Nat) : Nat :=
  match m with
  | 1 | 3 | 5 | 7 | 8 | 10 | 12 => 31
  | 4 | 6 | 9 | 11 => 30
  | 2 => if isLeapYear y then 29 else 28
  | _ => 0

/-- Parse strict `YYYY-MM-DD` (calendar-valid, 1900..2100) into `Option YMD`. -/
def parseISO (s : String) : Option YMD :=
  match s.trimAscii.toString.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 then
      match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
      | some y, some m, some d =>
        let maxDay := daysInMonth y m
        if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
          some { year := y, month := m, day := d }
        else
          none
      | _, _, _ => none
    else
      none
  | _ => none

/-- Employment (Amendment) Ordinance 2025 ("468" rule) effective cutoff: 18 January 2026. -/
def cap57Rule468Cutoff : YMD :=
  { year := 2026, month := 1, day := 18 }

/-- Stamp Duty (Amendment) 2026-27 Budget Scale 1/2 & Scale 3 cutoff: 26 February 2026. -/
def cap117Budget2026Cutoff : YMD :=
  { year := 2026, month := 2, day := 26 }

/-- Prior Stamp Duty HK$4M HK$100 band cutoff: 26 February 2025. -/
def cap117Budget2025Cutoff : YMD :=
  { year := 2025, month := 2, day := 26 }

theorem cutoff_order_2025_2026 :
    cap117Budget2025Cutoff.toKey < cap57Rule468Cutoff.toKey ∧
      cap57Rule468Cutoff.toKey < cap117Budget2026Cutoff.toKey := by
  decide

/-- Deposit Protection Scheme (Amendment) Ordinance 2024 HK$800,000 limit cutoff: 1 October 2024. -/
def cap581Dps800kCutoff : YMD :=
  { year := 2024, month := 10, day := 1 }

end HKRules.Kernel.EffectiveDate
