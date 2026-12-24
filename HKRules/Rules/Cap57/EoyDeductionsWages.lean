/-
  HKRules.Rules.Cap57.EoyDeductionsWages
  Clean-room Lean 4.36.0 formalization of all three modes of `hk_cap57_eoy_deductions_eval` in
  `hk_rules_mcp/rules/cap57_eoy_deductions_wages.py` (issue #289):

  1. `end_of_year_payment`: Part IIA end of year payment (Cap. 57 ss. 11A-11F)
     - Coverage, continuous contract, written/unwritten/unclear discretion terms and the
       27 June 1997 s. 11AA presumption cutoff.
     - >=3-month post-probation qualification (excluding at most the first 3 months of
       probation), counting full service in the payment period (including probation) once
       qualified, and s. 11F(1B) termination bars.
     - Full-period (s. 11D) and pro-rata (s. 11F(2)) payment calculation using exact rational
       12-month (or shorter whole-month) average wages with disregarded days/wages.
     - Due-date routing across ss. 11E(1)-(2), 11F(3)(a)-(b) and 11F(4), plus 7-day pay-by
       rollover over Sundays, public holidays and severe-weather days (Cap. 1 s. 71(1)).

  2. `wage_deductions`: Wage deduction limits for one wage period (Cap. 57 s. 32)
     - Per-case damage/loss ceiling `min(loss, HK$300)` across wage periods (`already_deducted`).
     - Per-head ceilings `base / 4` (25%) for aggregate damage and advance recovery.
     - Aggregate 50% ceiling `base / 2` unless Commissioner approval (`over_half_approved`).
     - Absence deduction and maintenance attachment orders outside the 50% limit (Cap. 13 s. 20(5),
       Cap. 16 s. 9A(5), Cap. 192 s. 28(5)), with shortfall tracking.
     - Both `base = wages` and `base = wages - absence` breakdowns.

  3. `late_wages`: Late payment of wages (Cap. 57 ss. 10A, 23-25A)
     - 7-day payment window from due date (not before 27 June 1997), rolled forward past
       Sundays, public holidays and severe-weather days.
     - s. 25A interest gate (`day > pay_by_date`) with interest running from the due date.
     - s. 10A one-month deemed-termination boundary (and holiday-extended comparison date per
       Li Tat Kong v Official Receiver, CACV 220/2000, para. 29).

  Zero Mathlib, zero floating-point types, zero axioms.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap57.EoyDeductionsWages

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money
open HKRules.Rules.Cap117.StampingRollover (
  toDayNum fromDayNum addDays isSundayDay isBlockedDay rolloverDayNum
  stamping_rollover_idempotent_unblocked stamping_rollover_non_regressing_and_bounded
)

/-! ## Statutory constants and input guards (`facts/cap57_eoy_deductions_wages.json`) -/

def presumptionFrom : YMD := { year := 1997, month := 6, day := 27 }
def averageWagesFrom : YMD := { year := 2007, month := 7, day := 13 }

def qualifyingMonths : Nat := 3
def probationExcludedMonthsMax : Nat := 3
def paymentDays : Nat := 7
def lateWagesTerminationMonths : Nat := 1

def damagePerCaseCents : Cents := 30000
def damageWageDivisor : Nat := 4
def advanceWageDivisor : Nat := 4
def aggregateWageDivisor : Nat := 2

def maxCents : Nat := 1000000000000000
def maxCases : Nat := 200
def maxPeriodDays : Nat := 400
def maxWeatherDates : Nat := 64

/-! ## Shared calendar and rollover helpers -/

/-- Add `delta` calendar months to `(y, m)` (1-indexed month `m`). -/
def addMonthsYM (y m delta : Nat) : Nat × Nat :=
  let idx := y * 12 + (m - 1) + delta
  (idx / 12, idx % 12 + 1)

/-- Subtract 12 calendar months from `(y, m)` (for `y ≥ 1`). -/
def sub12YM (y m : Nat) : Nat × Nat :=
  (y - 1, m)

/-- Last day of a period of `months` calendar months starting on `start` (inclusive). -/
def lastDayOfMonths (start : YMD) (months : Nat) (clamp : Bool := false) : YMD :=
  let (y, m) := addMonthsYM start.year start.month months
  let len := daysInMonth y m
  if start.day ≤ len then
    fromDayNum (toDayNum { year := y, month := m, day := start.day } - 1)
  else
    { year := y, month := m, day := len - (if clamp then 1 else 0) }

/-- Same day number `delta` months later, clamped to the end of that month. -/
def addMonthsClamped (due : YMD) (delta : Nat) : YMD :=
  let (y, m) := addMonthsYM due.year due.month delta
  let len := daysInMonth y m
  { year := y, month := m, day := min due.day len }

/-- The day number of the first day from `raw` on that is neither Sunday nor in `closed`. -/
def moveOnDayNum (closed : List Nat) (raw : Nat) : Nat :=
  match rolloverDayNum closed [] (2 * closed.length + 2) raw with
  | some (eff, _) => eff
  | none => raw

/-- The first calendar day from `d` on that is neither Sunday nor in `closed`. -/
def moveOn (closed : List Nat) (d : YMD) : YMD :=
  fromDayNum (moveOnDayNum closed (toDayNum d))

/-- The 7-day pay-by date under Cap. 1 s. 71(1)(a) and (b). -/
def payByDate (closed : List Nat) (due : YMD) : YMD :=
  moveOn closed (addDays due paymentDays)

/-- `moveOnDayNum` never moves a date backward. -/
theorem moveOnDayNum_ge_raw (closed : List Nat) (raw : Nat) :
    raw ≤ moveOnDayNum closed raw := by
  unfold moveOnDayNum
  cases h : rolloverDayNum closed [] (2 * closed.length + 2) raw with
  | none => exact Nat.le_refl raw
  | some pair =>
    rcases pair with ⟨eff, steps⟩
    exact (stamping_rollover_non_regressing_and_bounded closed [] (2 * closed.length + 2) raw eff steps h).2.1

/-- An unblocked day (not Sunday and not in `closed`) is a fixed point of `moveOnDayNum`. -/
theorem moveOnDayNum_unblocked_fixed (closed : List Nat) (raw : Nat)
    (hNotSun : isSundayDay raw = false)
    (hNotClosed : closed.contains raw = false) :
    moveOnDayNum closed raw = raw := by
  have hUnblocked : isBlockedDay closed [] raw = false := by
    unfold isBlockedDay
    rw [hNotSun, hNotClosed]
    rfl
  unfold moveOnDayNum
  rw [stamping_rollover_idempotent_unblocked closed [] (2 * closed.length + 2) raw hUnblocked]

/-- If `payByDate` is computed from an unblocked 7th day, it equals that 7th day. -/
theorem payByDate_unblocked_eq_seventh_day (closed : List Nat) (due : YMD)
    (hNotSun : isSundayDay (toDayNum (addDays due paymentDays)) = false)
    (hNotClosed : closed.contains (toDayNum (addDays due paymentDays)) = false) :
    payByDate closed due = fromDayNum (toDayNum (addDays due paymentDays)) := by
  unfold payByDate moveOn
  rw [moveOnDayNum_unblocked_fixed closed (toDayNum (addDays due paymentDays)) hNotSun hNotClosed]

/-! ## Part IIA: End of year payment (`ss. 11A-11F`) -/

inductive Termination where
  | employer
  | employerSummaryS9
  | employee
  | employeeS10
  | employeeS10a
  deriving Repr, DecidableEq

def Termination.toSlug : Termination → String
  | .employer => "employer"
  | .employerSummaryS9 => "employer_summary_s9"
  | .employee => "employee"
  | .employeeS10 => "employee_s10"
  | .employeeS10a => "employee_s10a"

def Termination.all : List Termination :=
  [.employer, .employerSummaryS9, .employee, .employeeS10, .employeeS10a]

def Termination.barsPartPeriod : Termination → Bool
  | .employee | .employerSummaryS9 => true
  | .employer | .employeeS10 | .employeeS10a => false

inductive DiscretionTerm where
  | none
  | written
  | unwritten
  | unclear
  deriving Repr, DecidableEq

def DiscretionTerm.toSlug : DiscretionTerm → String
  | .none => "none"
  | .written => "written"
  | .unwritten => "unwritten"
  | .unclear => "unclear"

def DiscretionTerm.all : List DiscretionTerm :=
  [.none, .written, .unwritten, .unclear]

/-- Exact positive rational number `num / den` (`den > 0`). -/
structure PosRat where
  num : Nat
  den : Nat
  deriving Repr, DecidableEq

/-- Full month's wages truncated down to cents. -/
def PosRat.floorDiv (r : PosRat) : Nat :=
  r.num / r.den

/-- Pro-rata end of year payment truncated once down to cents (s. 11F(2)(b)). -/
def proRataAmount (r : PosRat) (serviceDays periodDays : Nat) : Nat :=
  (r.num * serviceDays) / (r.den * periodDays)

/-- Qualifying service start and 3-month completion date (s. 11F(1) and (1A)). -/
def qualifyingGate (first hired : YMD) (probation : Option YMD) (clamp : Bool := false) : YMD × YMD :=
  let counted :=
    match probation with
    | none => first
    | some p =>
      let capEnd := lastDayOfMonths hired probationExcludedMonthsMax clamp
      let cappedProb := if p.toKey < capEnd.toKey then p else capEnd
      let afterProb := fromDayNum (toDayNum cappedProb + 1)
      if first.toKey ≤ afterProb.toKey then afterProb else first
  (counted, lastDayOfMonths counted qualifyingMonths clamp)

/-- Reference periods matching `_reference_periods(hired, due)` in Python. -/
def referencePeriodMonths (hired due : YMD) : List ((YMD × YMD) × Option Nat) :=
  let afters : List YMD :=
    let firstOfMonth : YMD := { year := due.year, month := due.month, day := 1 }
    if firstOfMonth == due then [due] else [due, firstOfMonth]
  afters.filterMap fun after =>
    let (sy, sm) := sub12YM after.year after.month
    let slen := daysInMonth sy sm
    let start : YMD :=
      if after.day ≤ slen then { year := sy, month := sm, day := after.day }
      else { year := sy, month := sm + 1, day := 1 }
    let endDay : YMD := fromDayNum (toDayNum after - 1)
    if hired.toKey ≤ start.toKey then
      some ((start, endDay), some 12)
    else if hired.toKey ≤ endDay.toKey then
      let whole := after.day == hired.day
      let months? :=
        if whole then
          some ((after.year - hired.year) * 12 + after.month - hired.month)
        else
          none
      some ((hired, endDay), months?)
    else
      none

/-- Resolve due date and governing section (ss. 11E(1)-(2), 11F(3)(a)-(b), 11F(4)). -/
def resolveEoyDue (periodEnd : YMD) (whole : Bool) (left : Option YMD)
    (contractDue profits : Option YMD) : YMD × String :=
  let leftInPeriod := match left with
    | some l => decide (l.toKey ≤ periodEnd.toKey)
    | none => false
  match left with
  | some l =>
    if leftInPeriod && !whole then
      (profits.getD l, "11F(3)(a)")
    else
      match contractDue with
      | some d =>
        if !leftInPeriod && decide (l.toKey < d.toKey) then
          (profits.getD l, if whole then "11E(2)" else "11F(4)")
        else
          (d, if whole then "11E(1)" else "11F(3)(b)")
      | none =>
        (periodEnd, if whole then "11E(1)" else "11F(3)(b)")
  | none =>
    (contractDue.getD periodEnd, if whole then "11E(1)" else "11F(3)(b)")

/-- Statutory inputs for `mode = "end_of_year_payment"`. -/
structure EoyInput where
  periodStart : YMD
  periodEnd : YMD
  hired : YMD
  left : Option YMD := none
  termination : Option Termination := none
  probation : Option YMD := none
  continuous : Bool
  agreed : Bool
  discretion : DiscretionTerm
  contractDate : Option YMD := none
  contractAmount : Option Nat := none
  contractProRata : Option Nat := none
  fullMonthWages : Option Nat := none
  referenceWages : Option Nat := none
  referenceStart : Option YMD := none
  referenceEnd : Option YMD := none
  disregardedDays : Option Nat := none
  disregardedWages : Option Nat := none
  contractDue : Option YMD := none
  profitsDate : Option YMD := none
  severeWeatherProvided : Bool := false
  severeWeather : List YMD := []
  holidays : List YMD := []
  deriving Repr

/-- Evaluated outcome of `end_of_year_payment`. -/
structure EoyResult where
  periodStart : YMD
  periodEnd : YMD
  periodDays : Nat
  serviceDays : Nat
  wholePeriod : Bool
  result : String
  sectionRef : String
  reason : Option String := none
  contractNote : Option String := none
  contractAmountsNotUsed : List String := []
  qualifyingFrom : Option YMD := none
  qualifyingMetOn : Option YMD := none
  threeMonthGateMet : Option Bool := none
  contractAmountProRata : Option Nat := none
  fullMonthWagesCents : Option Nat := none
  paymentBasis : Option String := none
  paymentCents : Option Nat := none
  dueDate : Option YMD := none
  dueSection : Option String := none
  seventhDay : Option YMD := none
  payByDate : Option YMD := none
  showSevereWeatherNote : Bool := false
  showEmploymentNote : Bool := false
  notes : List String := []
  deriving Repr

private def formatExpectedPeriods (periods : List ((YMD × YMD) × Option Nat)) : String :=
  if periods.isEmpty then "none before the due day"
  else String.intercalate " or " (periods.map (fun ((a, b), _) => s!"{a.toISO} to {b.toISO}"))

private def resolveFullMonth (inp : EoyInput) (due : YMD) : Except String (Option PosRat) := do
  let hasDates := inp.referenceStart.isSome || inp.referenceEnd.isSome
  let hasOff := inp.disregardedDays.isSome || inp.disregardedWages.isSome
  match inp.fullMonthWages with
  | some w =>
    if hasDates || hasOff || inp.referenceWages.isSome then
      throw "Supply full_month_wages_cents or the reference wages, not both."
    else
      return some { num := w, den := 1 }
  | none =>
    match inp.referenceWages with
    | none =>
      if hasDates || hasOff then
        throw "Reference period fields need reference_wages_cents."
      else
        return none
    | some wages =>
      match inp.referenceStart, inp.referenceEnd with
      | some rStart, some rEnd =>
        if inp.disregardedDays.isSome != inp.disregardedWages.isSome then
          throw "reference_wages_cents needs reference_period_start and reference_period_end. disregarded_days and disregarded_wages_cents go together."
        else
          let periods := referencePeriodMonths inp.hired due
          match periods.find? (fun ((a, b), _) => a == rStart && b == rEnd) with
          | none =>
            throw s!"The reference period does not fit the due day {due.toISO}. Expected: {formatExpectedPeriods periods}."
          | some (_, none) =>
            throw "The reference period is not clearly a whole number of calendar months, and neither the Ordinance nor the Concise Guide says how to count the rest. Supply full_month_wages_cents instead."
          | some (_, some months) =>
            let days := toDayNum rEnd - toDayNum rStart + 1
            let offDays := inp.disregardedDays.getD 0
            let offWages := inp.disregardedWages.getD 0
            if offDays ≥ days || offWages > wages || (offWages > 0 && offDays == 0) then
              throw "The disregarded days and wages must be part of the reference period."
            else
              return some { num := (wages - offWages) * days, den := months * (days - offDays) }
      | _, _ =>
        throw "reference_wages_cents needs reference_period_start and reference_period_end. disregarded_days and disregarded_wages_cents go together."

/-- Deterministic evaluator for Cap. 57 Part IIA (`end_of_year_payment`). -/
def evalEoy (inp : EoyInput) : Except String EoyResult := do
  let pStartN := toDayNum inp.periodStart
  let pEndN := toDayNum inp.periodEnd
  if pEndN < pStartN || pEndN - pStartN ≥ maxPeriodDays then
    throw s!"The payment period must be 1 to {maxPeriodDays} days."
  if inp.left.isSome != inp.termination.isSome then
    throw "Supply employment_end_date and termination together."
  if inp.periodEnd.toKey < inp.hired.toKey then
    throw "The employment must overlap the payment period."
  match inp.left with
  | some l =>
    if l.toKey < inp.periodStart.toKey || l.toKey < inp.hired.toKey then
      throw "The employment must overlap the payment period."
  | none => pure ()
  match inp.probation with
  | some p =>
    if p.toKey < inp.hired.toKey then
      throw "probation_end_date is before employment_start_date."
  | none => pure ()
  let made := inp.contractDate.getD inp.hired
  if inp.hired.toKey < made.toKey then
    throw "contract_date is after employment_start_date. Give the date the contract was first made."
  let first := if inp.periodStart.toKey ≥ inp.hired.toKey then inp.periodStart else inp.hired
  let last := match inp.left with
    | some l => if l.toKey ≤ inp.periodEnd.toKey then l else inp.periodEnd
    | none => inp.periodEnd
  let service := toDayNum last - toDayNum first + 1
  let period := pEndN - pStartN + 1
  let whole := service == period
  if inp.contractAmount == some 0 then
    throw "contract_amount_cents must be at least 1."
  if inp.contractProRata == some 0 then
    throw "contract_pro_rata_cents must be at least 1."
  if whole && inp.contractProRata.isSome then
    throw "contract_pro_rata_cents is only for part of a payment period."
  match inp.contractDue with
  | some d =>
    if d.toKey < first.toKey then
      throw "contract_due_date is before the payment period or the employment starts."
  | none => pure ()
  let (due, dueSection) := resolveEoyDue inp.periodEnd whole inp.left inp.contractDue inp.profitsDate
  if due.toKey < averageWagesFrom.toKey then
    throw "Payments due before 2007-07-13 are not supported."
  match inp.profitsDate with
  | some pr =>
    match inp.left with
    | none =>
      throw "profits_ascertained_date only matters if the contract ended before the payment was due."
    | some l =>
      if dueSection == "11E(1)" || dueSection == "11F(3)(b)" then
        throw "profits_ascertained_date only matters if the contract ended before the payment was due."
      let hasProfitAmt := if whole then inp.contractAmount.isSome else inp.contractProRata.isSome
      if !hasProfitAmt then
        throw "profits_ascertained_date needs an amount worked out from the profits: contract_amount_cents, or contract_pro_rata_cents for part of a period. A full month's wages is not one."
      if pr.toKey < l.toKey then
        throw "Profits ascertained before the contract ended are not supported."
  | none => pure ()
  let month? ← resolveFullMonth inp due
  let unused :=
    (if inp.contractAmount.isSome then ["contract_amount_cents"] else []) ++
    (if inp.contractProRata.isSome then ["contract_pro_rata_cents"] else [])
  let mkNo (res sec rsn : String) (notes : List String := [])
      (qFrom qMet : Option YMD := none) (met? : Option Bool := none) : EoyResult :=
    { periodStart := inp.periodStart, periodEnd := inp.periodEnd, periodDays := period,
      serviceDays := service, wholePeriod := whole, result := res, sectionRef := sec,
      reason := some rsn,
      contractNote := some "This is about the statutory payment only. The contract may give more.",
      contractAmountsNotUsed := unused,
      qualifyingFrom := qFrom, qualifyingMetOn := qMet, threeMonthGateMet := met?,
      notes := notes }
  if !inp.agreed then
    return mkNo "not_covered" "11A(1)" "No annual payment is agreed, and the Ordinance does not require one."
  if !inp.continuous then
    return mkNo "not_covered" "11B(1)" "Part IIA needs a continuous contract."
  if inp.discretion == .written then
    return mkNo "not_covered" "11A(1) and 11AA(1)"
      "A written term makes the whole payment gratuitous or discretionary, so it is not an end of year payment."
  if inp.discretion == .unclear then
    return mkNo "undetermined" "11A(1) and 11AA(1)"
      "A guaranteed part can be tested alone, with discretion_term none."
      ["Whether the payment is contractual turns on the terms and the evidence."]
  if inp.discretion == .unwritten && made.toKey < presumptionFrom.toKey then
    return mkNo "undetermined" "11AA(2)"
      "Whether the payment is contractual has to be shown by evidence."
      ["The s. 11AA presumption does not apply to a contract made before 27 June 1997."]
  let leftInPeriod := match inp.left with
    | some l => decide (l.toKey ≤ inp.periodEnd.toKey)
    | none => false
  let mut notes : List String := []
  let mut qFrom? : Option YMD := none
  let mut qMet? : Option YMD := none
  let mut gateMet? : Option Bool := none
  if !whole then
    let (countedFrom, needed) := qualifyingGate first inp.hired inp.probation false
    let qualifies := decide (last.toKey ≥ needed.toKey)
    qFrom? := some countedFrom
    qMet? := some needed
    gateMet? := some qualifies
    match inp.termination with
    | some k =>
      if leftInPeriod && k.barsPartPeriod then
        let why := if k == .employee then "The employee ended the contract, not under s. 10." else "Dismissal under s. 9."
        return mkNo "not_payable" "11F(1B)" why [] qFrom? qMet? gateMet?
    | none => pure ()
    let (_, neededClamp) := qualifyingGate first inp.hired inp.probation true
    if qualifies != decide (last.toKey ≥ neededClamp.toKey) then
      notes := notes ++ ["The 3 months run from a day that the last month does not have, and the result depends on how they are counted. This takes the stricter count."]
    let (_, neededFromFirst) := qualifyingGate first first inp.probation false
    if qualifies != decide (last.toKey ≥ neededFromFirst.toKey) then
      notes := notes ++ ["Probation started before the payment period. This leaves out at most the first 3 months of the employment. Leaving out up to 3 months of probation in the payment period gives a different result."]
    if !qualifies then
      return mkNo "not_payable" "11F(1) and (1A)" "Under 3 months of service in the period after probation."
        notes qFrom? qMet? gateMet?
  let mut contractAmountProRata? : Option Nat := none
  let (pay, basis, resStr, secStr) ←
    if whole then
      match inp.contractAmount, month? with
      | some amt, _ => pure (amt, "contract_amount", "full", "11D")
      | none, some m => pure (m.floorDiv, "full_month_wages", "full", "11D")
      | none, none => throw "Supply contract_amount_cents, or the wages for a full month's wages (s. 11D)."
    else
      match inp.contractProRata, month? with
      | some partAmt, _ => pure (partAmt, "contract_proportion", "pro_rata", "11F(2)")
      | none, some m =>
        match inp.contractAmount with
        | some amt =>
          contractAmountProRata? := some (amt * service / period)
          notes := notes ++ ["The contract states the whole payment but not the part payment, so s. 11F(2)(b) uses a full month's wages. contract_amount_pro_rata_cents is only what a term for the same proportion of the whole payment would give."]
        | none => pure ()
        pure (proRataAmount m service period, "full_month_wages_pro_rata", "pro_rata", "11F(2)")
      | none, none => throw "Supply contract_pro_rata_cents, or the wages for a full month's wages (s. 11F(2)(b))."
  let closed := (inp.holidays ++ inp.severeWeather).map toDayNum
  let seventh := addDays due paymentDays
  let payBy := moveOn closed seventh
  return {
    periodStart := inp.periodStart, periodEnd := inp.periodEnd,
    periodDays := period, serviceDays := service, wholePeriod := whole,
    result := resStr, sectionRef := secStr,
    qualifyingFrom := qFrom?, qualifyingMetOn := qMet?, threeMonthGateMet := gateMet?,
    contractAmountProRata := contractAmountProRata?,
    fullMonthWagesCents := month?.map PosRat.floorDiv,
    paymentBasis := some basis,
    paymentCents := some pay,
    dueDate := some due,
    dueSection := some dueSection,
    seventhDay := some seventh,
    payByDate := some payBy,
    showSevereWeatherNote := !inp.severeWeatherProvided,
    showEmploymentNote := inp.left.isNone && decide (due.toKey > inp.periodEnd.toKey),
    notes := notes
  }

/-! ## Part IIA general-property theorems -/

/--
  Extending `probation_end_date` past the 3-month cap from `hired` never changes the
  qualifying service start or the 3-month completion date (s. 11F(1A)).
-/
theorem eoy_probation_exclusion_capped_at_3_months
    (first hired p : YMD) (clamp : Bool)
    (hPastCap : (lastDayOfMonths hired probationExcludedMonthsMax clamp).toKey ≤ p.toKey) :
    qualifyingGate first hired (some p) clamp =
      qualifyingGate first hired (some (lastDayOfMonths hired probationExcludedMonthsMax clamp)) clamp := by
  unfold qualifyingGate
  simp [Nat.not_lt_of_ge hPastCap]

/--
  Pro-rata payment under s. 11F(2)(b) is bounded above by the full month's wages
  whenever `serviceDays ≤ periodDays` and `periodDays > 0`.
-/
theorem eoy_pro_rata_bounded_by_full_month
    (r : PosRat) (serviceDays periodDays : Nat)
    (hLe : serviceDays ≤ periodDays) (hPos : 0 < periodDays) :
    proRataAmount r serviceDays periodDays ≤ r.floorDiv := by
  unfold proRataAmount PosRat.floorDiv
  have hMul : r.num * serviceDays ≤ r.num * periodDays := Nat.mul_le_mul_left r.num hLe
  have hStep : (r.num * serviceDays) / (r.den * periodDays) ≤ (r.num * periodDays) / (r.den * periodDays) :=
    Nat.div_le_div_right hMul
  have hCancel : (r.num * periodDays) / (r.den * periodDays) = r.num / r.den :=
    Nat.mul_div_mul_right r.num r.den hPos
  exact hCancel ▸ hStep

/--
  Pro-rata payment for a full period (`serviceDays = periodDays > 0`) equals the full month's wages.
-/
theorem eoy_pro_rata_full_service_equals_full_month
    (r : PosRat) (periodDays : Nat) (hPos : 0 < periodDays) :
    proRataAmount r periodDays periodDays = r.floorDiv := by
  unfold proRataAmount PosRat.floorDiv
  exact Nat.mul_div_mul_right r.num r.den hPos

/-- Pro-rata payment is monotone in `serviceDays`. -/
theorem eoy_pro_rata_monotone_in_service
    (r : PosRat) {s1 s2 : Nat} (periodDays : Nat) (hLe : s1 ≤ s2) :
    proRataAmount r s1 periodDays ≤ proRataAmount r s2 periodDays := by
  unfold proRataAmount
  exact Nat.div_le_div_right (Nat.mul_le_mul_left r.num hLe)

/-- Pro-rata payment is monotone in the numerator (e.g. reference wages). -/
theorem eoy_pro_rata_monotone_in_wages
    {n1 n2 : Nat} (den serviceDays periodDays : Nat) (hLe : n1 ≤ n2) :
    proRataAmount { num := n1, den := den } serviceDays periodDays ≤
      proRataAmount { num := n2, den := den } serviceDays periodDays := by
  unfold proRataAmount
  exact Nat.div_le_div_right (Nat.mul_le_mul_right serviceDays hLe)

/--
  Full month's average wages under s. 11A(3)-(5) is monotone in `reference_wages_cents`
  holding `disregarded_wages_cents`, `days`, `disregarded_days` and `months` fixed.
-/
theorem eoy_full_month_wages_monotone_in_reference_wages
    {w1 w2 : Nat} (offWages days months offDays : Nat) (hLe : w1 ≤ w2) :
    PosRat.floorDiv { num := (w1 - offWages) * days, den := months * (days - offDays) } ≤
      PosRat.floorDiv { num := (w2 - offWages) * days, den := months * (days - offDays) } := by
  unfold PosRat.floorDiv
  exact Nat.div_le_div_right (Nat.mul_le_mul_right days (Nat.sub_le_sub_right hLe offWages))

/--
  When employment terminates after the payment period and strictly before `contract_due_date`
  (with no profits date), `resolveEoyDue` accelerates the due date to `employment_end_date`
  under s. 11E(2) (whole period) or s. 11F(4) (part period).
-/
theorem eoy_due_date_after_period_accelerates
    (periodEnd l d : YMD) (whole : Bool)
    (hAfter : periodEnd.toKey < l.toKey) (hBefore : l.toKey < d.toKey) :
    resolveEoyDue periodEnd whole (some l) (some d) none =
      (l, if whole then "11E(2)" else "11F(4)") := by
  unfold resolveEoyDue
  have hNotIn : decide (l.toKey ≤ periodEnd.toKey) = false :=
    decide_eq_false (Nat.not_le_of_lt hAfter)
  have hLt : decide (l.toKey < d.toKey) = true := decide_eq_true hBefore
  simp [hNotIn, hLt]

/--
  For any part-period termination in the payment period, `employee` and `employer_summary_s9`
  trigger the s. 11F(1B) bar.
-/
theorem eoy_termination_bar_exact (k : Termination) :
    k.barsPartPeriod = true ↔ (k = .employee ∨ k = .employerSummaryS9) := by
  cases k <;> simp [Termination.barsPartPeriod]

/-! ## Wage deduction limits (`s. 32`) -/

/-- One case of damage or loss directly due to the employee's neglect or default (s. 32(2)(b)). -/
structure DamageCase where
  lossCents : Nat
  alreadyDeductedCents : Nat := 0
  claimedCents : Option Nat := none
  deriving Repr, DecidableEq

/-- Effective claimed amount for this period (`loss - already_deducted` if omitted). -/
def DamageCase.effectiveClaim (c : DamageCase) : Nat :=
  c.claimedCents.getD (c.lossCents - c.alreadyDeductedCents)

/-- Remaining per-case statutory ceiling: `max(0, min(loss, HK$300) - already_deducted)`. -/
def damageCaseLimit (loss alreadyDeducted : Nat) : Nat :=
  min loss damagePerCaseCents - alreadyDeducted

/-- Permitted deduction for a single damage case before period-wide wage caps. -/
def damageCasePermitted (c : DamageCase) : Nat :=
  min c.effectiveClaim (damageCaseLimit c.lossCents c.alreadyDeductedCents)

/-- Amount already deducted in earlier periods exceeding `min(loss, HK$300)`. -/
def damageCaseOverDeducted (c : DamageCase) : Nat :=
  c.alreadyDeductedCents - min c.lossCents damagePerCaseCents

/-- Aggregate damage totals across all cases in the wage period. -/
structure DamageSummary where
  claimedTotal : Nat
  damageTotal : Nat
  perCaseLimits : List Nat
  overDeductedTotal : Nat
  deriving Repr, DecidableEq

def aggregateDamage (cases : List DamageCase) : DamageSummary :=
  { claimedTotal := (cases.map DamageCase.effectiveClaim).sum
    damageTotal := (cases.map damageCasePermitted).sum
    perCaseLimits := cases.map (fun c => damageCaseLimit c.lossCents c.alreadyDeductedCents)
    overDeductedTotal := (cases.map damageCaseOverDeducted).sum }

/-- Inputs for `mode = "wage_deductions"`. -/
structure DeductionsInput where
  wagesPayable : Nat
  absence : Nat := 0
  damageCases : List DamageCase := []
  advanceRecovery : Nat := 0
  otherHeads : Nat := 0
  maintenanceOrder : Nat := 0
  overHalfApproved : Bool := false
  deriving Repr, DecidableEq

/-- One `limits(base)` breakdown (computed for `base = wages` and `base = wages - absence`). -/
structure LimitBreakdown where
  damagePermitted : Nat
  advancePermitted : Nat
  permittedDeductions : Nat
  excessDeductions : Nat
  withinLimits : Bool
  maintenancePayable : Nat
  maintenanceShortfall : Nat
  wagesAfterDeductions : Nat
  deriving Repr, DecidableEq

/-- Exact s. 32 limits evaluated against `base` wages payable. -/
def computeLimits (available asked damage advance others order : Nat)
    (approved : Bool) (base : Nat) : LimitBreakdown :=
  let damageOk := min damage (min (base / damageWageDivisor) available)
  let advanceOk := min advance (min (base / advanceWageDivisor) available)
  let permitted0 := min (damageOk + advanceOk + others) available
  let permitted := if approved then permitted0 else min permitted0 (base / aggregateWageDivisor)
  let left := available - permitted
  let orderPayable := min order left
  { damagePermitted := damageOk
    advancePermitted := advanceOk
    permittedDeductions := permitted
    excessDeductions := asked - permitted
    withinLimits := asked == permitted
    maintenancePayable := orderPayable
    maintenanceShortfall := order - orderPayable
    wagesAfterDeductions := left - orderPayable }

/-- Complete result for `mode = "wage_deductions"`. -/
structure DeductionsResult where
  perCaseLimits : List Nat
  overDeductedEarlier : Nat
  otherHeads : Nat
  halfWagesLimit : Option Nat
  absence : Nat
  main : LimitBreakdown
  afterAbsence : LimitBreakdown
  hasAbsenceDiff : Bool
  hasMaintenanceOrder : Bool
  deriving Repr, DecidableEq

def evalDeductions (inp : DeductionsInput) : Except String DeductionsResult := do
  if inp.absence > inp.wagesPayable then
    throw "absence_cents cannot exceed wages_payable_cents."
  if inp.damageCases.length > maxCases then
    throw s!"damage_cases must contain 1 to {maxCases} cases."
  let dmg := aggregateDamage inp.damageCases
  let asked := dmg.claimedTotal + inp.advanceRecovery + inp.otherHeads
  let available := inp.wagesPayable - inp.absence
  let main := computeLimits available asked dmg.damageTotal inp.advanceRecovery inp.otherHeads
    inp.maintenanceOrder inp.overHalfApproved inp.wagesPayable
  let after := computeLimits available asked dmg.damageTotal inp.advanceRecovery inp.otherHeads
    inp.maintenanceOrder inp.overHalfApproved available
  return {
    perCaseLimits := dmg.perCaseLimits
    overDeductedEarlier := dmg.overDeductedTotal
    otherHeads := inp.otherHeads
    halfWagesLimit := if inp.overHalfApproved then none else some (inp.wagesPayable / aggregateWageDivisor)
    absence := inp.absence
    main := main
    afterAbsence := after
    hasAbsenceDiff := main != after
    hasMaintenanceOrder := inp.maintenanceOrder > 0
  }

/-! ## Section 32 general-property theorems -/

/-- Every damage case's remaining limit is capped by both HK$300 (30,000 cents) and the loss itself. -/
theorem damage_case_limit_le_300_and_loss (loss alreadyDeducted : Nat) :
    damageCaseLimit loss alreadyDeducted ≤ damagePerCaseCents ∧
      damageCaseLimit loss alreadyDeducted ≤ loss := by
  unfold damageCaseLimit
  constructor <;> omega

/-- `damageCaseLimit` is monotone in `loss` and antitone in `alreadyDeducted`. -/
theorem damage_case_limit_monotone_and_antitone
    {l1 l2 e1 e2 : Nat} (hL : l1 ≤ l2) (hE : e1 ≤ e2) :
    damageCaseLimit l1 e2 ≤ damageCaseLimit l2 e1 := by
  unfold damageCaseLimit
  omega

/-- Every single damage case's permitted deduction is bounded by HK$300, the loss, and the claim. -/
theorem damage_case_permitted_bounds (c : DamageCase) :
    damageCasePermitted c ≤ damagePerCaseCents ∧
      damageCasePermitted c ≤ c.lossCents ∧
      damageCasePermitted c ≤ c.effectiveClaim := by
  unfold damageCasePermitted
  have ⟨hCap, hLoss⟩ := damage_case_limit_le_300_and_loss c.lossCents c.alreadyDeductedCents
  omega

/-- The sum of permitted damage across all cases never exceeds the sum of effective claims. -/
theorem aggregate_damage_le_claimed (cases : List DamageCase) :
    (aggregateDamage cases).damageTotal ≤ (aggregateDamage cases).claimedTotal := by
  induction cases with
  | nil => simp [aggregateDamage]
  | cons c cs ih =>
    simp only [aggregateDamage, List.map_cons, List.sum_cons] at ih ⊢
    have hHead : damageCasePermitted c ≤ c.effectiveClaim := (damage_case_permitted_bounds c).2.2
    omega

/-- Per-head s. 32(2)(b) damage and s. 32(2)(e) advance ceilings are each at most `base / 4` and `available`. -/
theorem deductions_quarter_caps_and_available
    (available asked damage advance others order : Nat) (approved : Bool) (base : Nat) :
    let r := computeLimits available asked damage advance others order approved base
    r.damagePermitted ≤ base / damageWageDivisor ∧
      r.damagePermitted ≤ available ∧
      r.advancePermitted ≤ base / advanceWageDivisor ∧
      r.advancePermitted ≤ available ∧
      r.permittedDeductions ≤ available := by
  unfold computeLimits
  cases approved <;> dsimp <;> omega

/-- Without Commissioner approval, total permitted deductions under s. 32(3) never exceed `base / 2`. -/
theorem permitted_deductions_le_half_unless_approved
    (available asked damage advance others order base : Nat) :
    (computeLimits available asked damage advance others order false base).permittedDeductions ≤
      base / aggregateWageDivisor := by
  unfold computeLimits
  dsimp
  omega

/-- Permitted deductions never exceed the total amount asked (when `damage ≤ claimed`). -/
theorem permitted_deductions_le_asked
    (available claimed damage advance others order : Nat) (approved : Bool) (base : Nat)
    (hDmg : damage ≤ claimed) :
    (computeLimits available (claimed + advance + others) damage advance others order approved base).permittedDeductions ≤
      claimed + advance + others := by
  unfold computeLimits
  cases approved <;> dsimp <;> omega

/--
  Conservation law for s. 32 wage deductions and maintenance attachment orders:
  - `absence + permitted + maintenancePayable + wagesAfter = wages`
  - `permitted + excess = asked`
  - `maintenancePayable + maintenanceShortfall = order`
-/
theorem deductions_conservation_law
    (wages absence claimed damage advance others order : Nat) (approved : Bool) (base : Nat)
    (hAbs : absence ≤ wages) (hDmg : damage ≤ claimed) :
    let asked := claimed + advance + others
    let r := computeLimits (wages - absence) asked damage advance others order approved base
    absence + r.permittedDeductions + r.maintenancePayable + r.wagesAfterDeductions = wages ∧
      r.permittedDeductions + r.excessDeductions = asked ∧
      r.maintenancePayable + r.maintenanceShortfall = order := by
  have hPermLeAvail : (computeLimits (wages - absence) (claimed + advance + others)
      damage advance others order approved base).permittedDeductions ≤ wages - absence :=
    (deductions_quarter_caps_and_available (wages - absence) (claimed + advance + others)
      damage advance others order approved base).2.2.2.2
  have hPermLeAsked := permitted_deductions_le_asked (wages - absence) claimed damage advance others
    order approved base hDmg
  unfold computeLimits at hPermLeAvail hPermLeAsked ⊢
  cases approved <;> dsimp at hPermLeAvail hPermLeAsked ⊢ <;> omega

/-- Commissioner approval under s. 32(3) never lowers permitted deductions and never raises excess. -/
theorem approval_never_lowers_permitted_deductions
    (available asked damage advance others order base : Nat) :
    let noAppr := computeLimits available asked damage advance others order false base
    let appr := computeLimits available asked damage advance others order true base
    noAppr.permittedDeductions ≤ appr.permittedDeductions ∧
      appr.excessDeductions ≤ noAppr.excessDeductions := by
  unfold computeLimits
  dsimp
  omega

/-- Increasing the wage base never lowers damage, advance, or aggregate permitted deductions. -/
theorem deductions_limits_monotone_in_base
    (available asked damage advance others order : Nat) (approved : Bool) {b1 b2 : Nat}
    (hLe : b1 ≤ b2) :
    let r1 := computeLimits available asked damage advance others order approved b1
    let r2 := computeLimits available asked damage advance others order approved b2
    r1.damagePermitted ≤ r2.damagePermitted ∧
      r1.advancePermitted ≤ r2.advancePermitted ∧
      r1.permittedDeductions ≤ r2.permittedDeductions := by
  have hD : b1 / damageWageDivisor ≤ b2 / damageWageDivisor := Nat.div_le_div_right hLe
  have hA : b1 / advanceWageDivisor ≤ b2 / advanceWageDivisor := Nat.div_le_div_right hLe
  have hH : b1 / aggregateWageDivisor ≤ b2 / aggregateWageDivisor := Nat.div_le_div_right hLe
  unfold computeLimits
  cases approved <;> dsimp <;> omega

/-! ## Late wages (`ss. 10A, 23-25A`) -/

inductive WageBasis where
  | wagePeriodEnd
  | contractEnd
  deriving Repr, DecidableEq

def WageBasis.toSlug : WageBasis → String
  | .wagePeriodEnd => "wage_period_end"
  | .contractEnd => "contract_end"

def WageBasis.all : List WageBasis := [.wagePeriodEnd, .contractEnd]

structure LateWagesInput where
  basis : WageBasis
  dueDate : YMD
  paid : Bool
  testDate : YMD
  severeWeatherProvided : Bool := false
  severeWeather : List YMD := []
  holidays : List YMD := []
  deriving Repr

structure LateWagesResult where
  sectionRef : String
  dueDate : YMD
  seventhDay : YMD
  payByDate : YMD
  showSevereWeatherNote : Bool
  paid : Bool
  interestPayable : Bool
  interestFrom : Option YMD
  interestDaysSoFar : Nat
  lastDayWithinOneMonth : Option YMD := none
  unpaidAfterOneMonth : Option Bool := none
  lastDayIfMonthExtended : Option YMD := none
  monthExtendedNote : Bool := false
  deriving Repr

def evalLateWages (inp : LateWagesInput) : Except String LateWagesResult := do
  if inp.dueDate.toKey < presumptionFrom.toKey then
    throw "Wages due before 1997-06-27, when s. 25A began, are not supported."
  let closed := (inp.holidays ++ inp.severeWeather).map toDayNum
  let seventh := addDays inp.dueDate paymentDays
  let payBy := moveOn closed seventh
  let late := decide (payBy.toKey < inp.testDate.toKey)
  let interestDays := if late then toDayNum inp.testDate - toDayNum inp.dueDate else 0
  let sectionRef := if inp.basis == .wagePeriodEnd then "23 and 25A" else "24, 25 and 25A"
  if inp.basis == .wagePeriodEnd then
    let monthEnd := addMonthsClamped inp.dueDate lateWagesTerminationMonths
    let extended := moveOn closed monthEnd
    let hasExt := extended != monthEnd
    return {
      sectionRef := sectionRef
      dueDate := inp.dueDate
      seventhDay := seventh
      payByDate := payBy
      showSevereWeatherNote := late && !inp.severeWeatherProvided
      paid := inp.paid
      interestPayable := late
      interestFrom := if late then some inp.dueDate else none
      interestDaysSoFar := interestDays
      lastDayWithinOneMonth := some monthEnd
      unpaidAfterOneMonth := some (decide (monthEnd.toKey < inp.testDate.toKey))
      lastDayIfMonthExtended := if hasExt then some extended else none
      monthExtendedNote := hasExt
    }
  else
    return {
      sectionRef := sectionRef
      dueDate := inp.dueDate
      seventhDay := seventh
      payByDate := payBy
      showSevereWeatherNote := late && !inp.severeWeatherProvided
      paid := inp.paid
      interestPayable := late
      interestFrom := if late then some inp.dueDate else none
      interestDaysSoFar := interestDays
    }

/-! ## Late wages general-property theorems -/

/-- `payByDate` is always at least 7 calendar days after `due`. -/
theorem late_wages_pay_by_ge_seventh_day (closed : List Nat) (due : YMD) :
    toDayNum due + paymentDays ≤ moveOnDayNum closed (toDayNum due + paymentDays) :=
  moveOnDayNum_ge_raw closed (toDayNum due + paymentDays)

/-- Interest under s. 25A is payable in `evalLateWages` iff `testDate` is strictly after `payByDate`. -/
theorem late_wages_interest_iff_strictly_after_pay_by
    (inp : LateWagesInput) (r : LateWagesResult) (hOk : evalLateWages inp = .ok r) :
    r.interestPayable = true ↔ r.payByDate.toKey < inp.testDate.toKey := by
  unfold evalLateWages at hOk
  by_cases hOld : inp.dueDate.toKey < presumptionFrom.toKey
  · simp [hOld, bind, Except.bind, throw, throwThe, MonadExceptOf.throw] at hOk
  · simp only [hOld, ↓reduceIte, bind, Except.bind, pure, Except.pure] at hOk
    by_cases hBasis : (inp.basis == WageBasis.wagePeriodEnd) = true
    · simp only [hBasis, ↓reduceIte] at hOk
      injection hOk with hEq
      subst hEq
      exact decide_eq_true_iff
    · simp only [hBasis, ↓reduceIte] at hOk
      injection hOk with hEq
      subst hEq
      exact decide_eq_true_iff

/--
  When payment is tested on a day strictly after the rolled-over 7th day (by day number),
  interest runs from the due date and counts at least 8 days.
-/
theorem late_wages_interest_days_at_least_8_when_late
    (closed : List Nat) (due testDay : Nat)
    (hLate : moveOnDayNum closed (due + paymentDays) < testDay) :
    8 ≤ testDay - due := by
  have hGe := moveOnDayNum_ge_raw closed (due + paymentDays)
  unfold paymentDays at hGe hLate
  omega

/-- Interest-day count is monotone in the test/payment day. -/
theorem late_wages_interest_days_monotone (due payBy d1 d2 : Nat) (hLe : d1 ≤ d2) :
    (if payBy < d1 then d1 - due else 0) ≤ (if payBy < d2 then d2 - due else 0) := by
  by_cases h1 : payBy < d1
  · have h2 : payBy < d2 := Nat.lt_of_lt_of_le h1 hLe
    simp only [h1, h2, ↓reduceIte]
    omega
  · simp only [h1, ↓reduceIte]
    exact Nat.zero_le _

/-- Moving a s. 10A month-end past Sundays/holidays/severe-weather days never moves it backward. -/
theorem late_wages_one_month_extended_ge_month_end (closed : List Nat) (monthEnd : YMD) :
    toDayNum monthEnd ≤ moveOnDayNum closed (toDayNum monthEnd) :=
  moveOnDayNum_ge_raw closed (toDayNum monthEnd)

/-- In `wage_period_end` mode, `evalLateWages` reports `unpaidAfterOneMonth = some true` iff `testDate` is strictly after the one-month boundary. -/
theorem late_wages_unpaid_after_one_month_iff_strictly_after
    (inp : LateWagesInput) (r : LateWagesResult)
    (hBasis : inp.basis = .wagePeriodEnd) (hOk : evalLateWages inp = .ok r) :
    r.unpaidAfterOneMonth = some true ↔
      (addMonthsClamped inp.dueDate lateWagesTerminationMonths).toKey < inp.testDate.toKey := by
  unfold evalLateWages at hOk
  by_cases hOld : inp.dueDate.toKey < presumptionFrom.toKey
  · simp [hOld, bind, Except.bind, throw, throwThe, MonadExceptOf.throw] at hOk
  · simp only [hOld, hBasis, beq_self_eq_true, ↓reduceIte, bind, Except.bind, pure, Except.pure] at hOk
    injection hOk with hEq
    subst hEq
    simp only [Option.some.injEq, decide_eq_true_iff]

/-! ## Worked boundary examples (kernel-checked) -/

theorem s32_damage_300_boundary_example :
    damageCaseLimit 29999 0 = 29999 ∧
      damageCaseLimit 30000 0 = 30000 ∧
      damageCaseLimit 30001 0 = 30000 ∧
      damageCaseLimit 500000 10000 = 20000 ∧
      damageCaseLimit 500000 30000 = 0 := by
  decide

private theorem lastDayOfMonths_2026_03_01_3 :
    lastDayOfMonths { year := 2026, month := 3, day := 1 } 3 false =
      { year := 2026, month := 5, day := 31 } := by
  unfold lastDayOfMonths addMonthsYM
  have hDays : daysInMonth 2026 6 = 30 := by decide
  have hTo : toDayNum { year := 2026, month := 6, day := 1 } = 740073 := by decide
  have hFrom : fromDayNum (740073 - 1) = { year := 2026, month := 5, day := 31 } := by decide
  simp [hDays, hTo, hFrom]

private theorem lastDayOfMonths_2026_06_01_3 :
    lastDayOfMonths { year := 2026, month := 6, day := 1 } 3 false =
      { year := 2026, month := 8, day := 31 } := by
  unfold lastDayOfMonths addMonthsYM
  have hDays : daysInMonth 2026 9 = 30 := by decide
  have hTo : toDayNum { year := 2026, month := 9, day := 1 } = 740165 := by decide
  have hFrom : fromDayNum (740165 - 1) = { year := 2026, month := 8, day := 31 } := by decide
  simp [hDays, hTo, hFrom]

theorem eoy_three_month_gate_boundary_example :
    (qualifyingGate { year := 2026, month := 3, day := 1 } { year := 2026, month := 3, day := 1 } none).2 =
      { year := 2026, month := 5, day := 31 } ∧
    (qualifyingGate { year := 2026, month := 3, day := 1 } { year := 2026, month := 3, day := 1 }
      (some { year := 2026, month := 7, day := 31 })).2 =
      { year := 2026, month := 8, day := 31 } := by
  constructor
  · simp only [qualifyingGate, qualifyingMonths]
    exact lastDayOfMonths_2026_03_01_3
  · simp only [qualifyingGate, probationExcludedMonthsMax, qualifyingMonths,
      lastDayOfMonths_2026_03_01_3]
    have hAfter : fromDayNum (toDayNum { year := 2026, month := 5, day := 31 } + 1) =
        { year := 2026, month := 6, day := 1 } := by decide
    have hCmp : ¬ (YMD.toKey { year := 2026, month := 7, day := 31 } <
        YMD.toKey { year := 2026, month := 5, day := 31 }) := by decide
    have hFirst : YMD.toKey { year := 2026, month := 3, day := 1 } ≤
        YMD.toKey { year := 2026, month := 6, day := 1 } := by decide
    simp only [hCmp, ↓reduceIte, hAfter, hFirst]
    exact lastDayOfMonths_2026_06_01_3

/-! ## Theorem lists cited by Python receipts -/

def eoyLeanTheorems : List String := [
  "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_probation_exclusion_capped_at_3_months",
  "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_pro_rata_bounded_by_full_month",
  "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_pro_rata_full_service_equals_full_month",
  "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_pro_rata_monotone_in_service",
  "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_pro_rata_monotone_in_wages",
  "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_full_month_wages_monotone_in_reference_wages",
  "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_due_date_after_period_accelerates",
  "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_termination_bar_exact",
  "HKRules.Rules.Cap57.EoyDeductionsWages.payByDate_unblocked_eq_seventh_day"
]

def deductionsLeanTheorems : List String := [
  "HKRules.Rules.Cap57.EoyDeductionsWages.damage_case_limit_le_300_and_loss",
  "HKRules.Rules.Cap57.EoyDeductionsWages.damage_case_limit_monotone_and_antitone",
  "HKRules.Rules.Cap57.EoyDeductionsWages.damage_case_permitted_bounds",
  "HKRules.Rules.Cap57.EoyDeductionsWages.aggregate_damage_le_claimed",
  "HKRules.Rules.Cap57.EoyDeductionsWages.deductions_quarter_caps_and_available",
  "HKRules.Rules.Cap57.EoyDeductionsWages.permitted_deductions_le_half_unless_approved",
  "HKRules.Rules.Cap57.EoyDeductionsWages.permitted_deductions_le_asked",
  "HKRules.Rules.Cap57.EoyDeductionsWages.deductions_conservation_law",
  "HKRules.Rules.Cap57.EoyDeductionsWages.approval_never_lowers_permitted_deductions",
  "HKRules.Rules.Cap57.EoyDeductionsWages.deductions_limits_monotone_in_base"
]

def lateWagesLeanTheorems : List String := [
  "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_pay_by_ge_seventh_day",
  "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_interest_iff_strictly_after_pay_by",
  "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_interest_days_at_least_8_when_late",
  "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_interest_days_monotone",
  "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_one_month_extended_ge_month_end",
  "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_unpaid_after_one_month_iff_strictly_after"
]

/-! ## CLI parsing helpers -/

private def parseNatStrict (label s : String) : Except String Nat :=
  let t := s.trimAscii.toString
  if t.isEmpty then .error s!"Invalid non-negative integer for {label}: {s}"
  else match String.toNat? t with
    | some n => if n ≤ maxCents then .ok n else .error s!"Field '{label}' exceeds maximum."
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parsePosNatStrict (label s : String) : Except String Nat := do
  let n ← parseNatStrict label s
  if n ≥ 1 then .ok n else .error s!"Field '{label}' must be at least 1."

private def parseFlag (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if d.toISO == s.trimAscii.toString then .ok d
    else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOpt {α : Type} (p : String → Except String α) (s : String) : Except String (Option α) :=
  if s == "none" then .ok none else some <$> p s

private def parseSlug {α : Type} (label : String) (items : List α) (slug : α → String) (s : String) :
    Except String α :=
  match items.find? (fun x => slug x == s) with
  | some x => .ok x
  | none => .error s!"Invalid {label}: {s}"

private def parseDateList (label s : String) (maxLen : Option Nat := none) : Except String (Bool × List YMD) :=
  if s == "none" then .ok (false, [])
  else if s == "empty" then .ok (true, [])
  else do
    let parts := s.splitOn ","
    match maxLen with
    | some cap =>
      if parts.length > cap then
        .error s!"{label} must be a list of at most {cap} dates."
      else do
        let dates ← parts.mapM (parseIsoStrict label)
        .ok (true, dates)
    | none => do
      let dates ← parts.mapM (parseIsoStrict label)
      .ok (true, dates)

private def parseDamageCase (s : String) : Except String DamageCase :=
  match s.splitOn ":" with
  | [lossS, earlierS, claimS] => do
    let loss ← parseNatStrict "loss_cents" lossS
    let earlier ← parseNatStrict "already_deducted_cents" earlierS
    let claim ← parseOpt (parseNatStrict "claimed_cents") claimS
    .ok { lossCents := loss, alreadyDeductedCents := earlier, claimedCents := claim }
  | _ => .error s!"Invalid damage case spec: {s}"

private def parseDamageCases (s : String) : Except String (List DamageCase) :=
  if s == "none" then .ok []
  else (s.splitOn ";").mapM parseDamageCase

private def optField {α : Type} (k : String) (f : α → String) : Option α → List (String × String)
  | some v => [(k, f v)]
  | none => []

private def runCli (result : Except String String) : IO UInt32 := do
  match result with
  | .ok json =>
    IO.println json
    return 0
  | .error msg =>
    IO.println (jObj [("ok", jBool false), ("error", jStr msg)])
    return 1

/-! ## CLI JSON formatters -/

private def limitFields (b : LimitBreakdown) : List (String × String) := [
  ("damage_permitted_cents", jNat b.damagePermitted),
  ("advance_recovery_permitted_cents", jNat b.advancePermitted),
  ("permitted_deductions_cents", jNat b.permittedDeductions),
  ("excess_deductions_cents", jNat b.excessDeductions),
  ("within_limits", jBool b.withinLimits),
  ("maintenance_order_payable_cents", jNat b.maintenancePayable),
  ("maintenance_order_shortfall_cents", jNat b.maintenanceShortfall),
  ("wages_after_deductions_cents", jNat b.wagesAfterDeductions)
]

def evalEoyCli (pStartS pEndS hiredS leftS termS probS contS agreedS discS madeS amtS partAmtS
    fullMonthS refWagesS refStartS refEndS disDaysS disWagesS dueS profitsS weatherS holsS : String) :
    Except String String := do
  let (weatherProvided, weather) ← parseDateList "severe_weather_dates" weatherS (some maxWeatherDates)
  let (_, hols) ← parseDateList "holidays" holsS
  let inp : EoyInput := {
    periodStart := ← parseIsoStrict "payment_period_start" pStartS
    periodEnd := ← parseIsoStrict "payment_period_end" pEndS
    hired := ← parseIsoStrict "employment_start_date" hiredS
    left := ← parseOpt (parseIsoStrict "employment_end_date") leftS
    termination := ← parseOpt (parseSlug "termination" Termination.all Termination.toSlug) termS
    probation := ← parseOpt (parseIsoStrict "probation_end_date") probS
    continuous := ← parseFlag "has_continuous_contract" contS
    agreed := ← parseFlag "annual_payment_agreed" agreedS
    discretion := ← parseSlug "discretion_term" DiscretionTerm.all DiscretionTerm.toSlug discS
    contractDate := ← parseOpt (parseIsoStrict "contract_date") madeS
    contractAmount := ← parseOpt (parsePosNatStrict "contract_amount_cents") amtS
    contractProRata := ← parseOpt (parsePosNatStrict "contract_pro_rata_cents") partAmtS
    fullMonthWages := ← parseOpt (parseNatStrict "full_month_wages_cents") fullMonthS
    referenceWages := ← parseOpt (parseNatStrict "reference_wages_cents") refWagesS
    referenceStart := ← parseOpt (parseIsoStrict "reference_period_start") refStartS
    referenceEnd := ← parseOpt (parseIsoStrict "reference_period_end") refEndS
    disregardedDays := ← parseOpt (parseNatStrict "disregarded_days") disDaysS
    disregardedWages := ← parseOpt (parseNatStrict "disregarded_wages_cents") disWagesS
    contractDue := ← parseOpt (parseIsoStrict "contract_due_date") dueS
    profitsDate := ← parseOpt (parseIsoStrict "profits_ascertained_date") profitsS
    severeWeatherProvided := weatherProvided
    severeWeather := weather
    holidays := hols
  }
  let r ← evalEoy inp
  let tier := if r.notes.isEmpty then "tier3_lean4_proved" else "tier1_official_vectors"
  let core : List (String × String) := [
    ("ok", jBool true),
    ("mode", jStr "end_of_year_payment"),
    ("verification_tier", jStr tier)
  ] ++
    (if r.notes.isEmpty then [("lean_theorems", jArr (eoyLeanTheorems.map jStr))] else []) ++
    (if r.notes.isEmpty then [] else [("verification_scope_note", jStr (String.intercalate " " r.notes))]) ++
    [
      ("rule_id", jStr "labour.cap57.end_of_year_payment"),
      ("payment_period_start", jStr r.periodStart.toISO),
      ("payment_period_end", jStr r.periodEnd.toISO),
      ("payment_period_days", jNat r.periodDays),
      ("service_days", jNat r.serviceDays),
      ("whole_period_employed", jBool r.wholePeriod)
    ] ++
    optField "qualifying_service_from" (fun d => jStr d.toISO) r.qualifyingFrom ++
    optField "qualifying_service_met_on" (fun d => jStr d.toISO) r.qualifyingMetOn ++
    optField "three_month_gate_met" jBool r.threeMonthGateMet ++
    optField "contract_amount_pro_rata_cents" jNat r.contractAmountProRata ++
    optField "full_month_wages_cents" jNat r.fullMonthWagesCents ++
    (if r.showEmploymentNote then [
      ("employment_note", jStr "Assumes the contract does not end before the due date. If it does, the due date is earlier.")
    ] else []) ++
    [("result", jStr r.result), ("section", jStr r.sectionRef)] ++
    optField "reason" jStr r.reason ++
    optField "contract_note" jStr r.contractNote ++
    (if r.contractAmountsNotUsed.isEmpty then [] else [
      ("contract_amounts_not_used", jArr (r.contractAmountsNotUsed.map jStr))
    ]) ++
    optField "payment_basis" jStr r.paymentBasis ++
    optField "end_of_year_payment_cents" jNat r.paymentCents ++
    optField "due_date" (fun d => jStr d.toISO) r.dueDate ++
    optField "due_section" jStr r.dueSection ++
    optField "seventh_day" (fun d => jStr d.toISO) r.seventhDay ++
    optField "pay_by_date" (fun d => jStr d.toISO) r.payByDate ++
    (match r.payByDate with
      | some pb =>
        (if r.showSevereWeatherNote then [
          ("severe_weather_note",
           jStr s!"Assumes no gale (No. 8 or above) or black rainstorm warning on {pb.toISO}. A warning on any part of that day extends the deadline (Cap. 1 s. 71(1)(b)); list such dates in severe_weather_dates.")
        ] else []) ++
        [
          ("late_interest_under_s25a", jBool false),
          ("rounding_note", jStr "Rounded down to a cent. The Ordinance does not say how to round.")
        ]
      | none => [])
  return jObj core

def evalDeductionsCli (wagesS absenceS casesS advanceS othersS orderS approvedS : String) :
    Except String String := do
  let inp : DeductionsInput := {
    wagesPayable := ← parseNatStrict "wages_payable_cents" wagesS
    absence := ← parseNatStrict "absence_cents" absenceS
    damageCases := ← parseDamageCases casesS
    advanceRecovery := ← parseNatStrict "advance_recovery_cents" advanceS
    otherHeads := ← parseNatStrict "other_heads_cents" othersS
    maintenanceOrder := ← parseNatStrict "maintenance_order_cents" orderS
    overHalfApproved := ← parseFlag "over_half_approved" approvedS
  }
  let r ← evalDeductions inp
  let tier := if r.hasAbsenceDiff then "tier1_official_vectors" else "tier3_lean4_proved"
  let halfField := match r.halfWagesLimit with
    | some h => jNat h
    | none => "null"
  let core : List (String × String) := [
    ("ok", jBool true),
    ("mode", jStr "wage_deductions"),
    ("verification_tier", jStr tier)
  ] ++
    (if r.hasAbsenceDiff then [
      ("verification_scope_note",
       jStr "The limits here use wages before the absence deduction. If wages payable means wages after it, the limits are lower; see limits_after_absence.")
    ] else [
      ("lean_theorems", jArr (deductionsLeanTheorems.map jStr))
    ]) ++
    [
      ("rule_id", jStr "labour.cap57.wage_deductions"),
      ("section", jStr "32"),
      ("damage_per_case_limits_cents", jArr (r.perCaseLimits.map jNat)),
      ("damage_over_deducted_earlier_cents", jNat r.overDeductedEarlier),
      ("other_heads_cents", jNat r.otherHeads),
      ("half_wages_limit_cents", halfField),
      ("absence_cents", jNat r.absence)
    ] ++
    limitFields r.main ++
    [
      ("scope_note", jStr ("within_limits tests the amounts for this wage period, not whether each deduction is lawful. The figures " ++
        "for damage and advances are the most each could take alone. If the one-half limit bites, s. 32 does " ++
        "not say which deduction gives way; deductions such as MPF contributions are also required by their own " ++
        "Ordinance.")),
      ("final_pay_note", jStr ("Not included: a deduction for notice not given (s. 25(3)), and wages already paid early for work " ++
        "done (s. 32(4))."))
    ] ++
    (if r.hasMaintenanceOrder then [
      ("maintenance_order_note", jStr ("An attachment order is outside the one-half limit (s. 32(3)). It is reduced if it and the other deductions exceed " ++
        "the wages (Cap. 13 s. 20(5), Cap. 16 s. 9A(5), Cap. 192 s. 28(5)). The employee still owes the shortfall."))
    ] else []) ++
    (if r.hasAbsenceDiff then [("limits_after_absence", jObj (limitFields r.afterAbsence))] else [])
  return jObj core

def evalLateWagesCli (basisS dueS paidS asOfS weatherS holsS : String) :
    Except String String := do
  let basis ← parseSlug "wages_basis" WageBasis.all WageBasis.toSlug basisS
  let due ← parseIsoStrict "due_date" dueS
  let paid? ← parseOpt (parseIsoStrict "paid_date") paidS
  let asOf? ← parseOpt (parseIsoStrict "as_of_date") asOfS
  if paid?.isSome == asOf?.isSome then
    throw "Supply either paid_date or as_of_date."
  let (paid, testDate) := match paid?, asOf? with
    | some p, none => (true, p)
    | none, some a => (false, a)
    | _, _ => (false, due)
  let (weatherProvided, weather) ← parseDateList "severe_weather_dates" weatherS (some maxWeatherDates)
  let (_, hols) ← parseDateList "holidays" holsS
  let r ← evalLateWages {
    basis := basis, dueDate := due, paid := paid, testDate := testDate,
    severeWeatherProvided := weatherProvided, severeWeather := weather, holidays := hols
  }
  let tier := if r.monthExtendedNote then "tier1_official_vectors" else "tier3_lean4_proved"
  let fromField := match r.interestFrom with
    | some d => jStr d.toISO
    | none => "null"
  let core : List (String × String) := [
    ("ok", jBool true),
    ("mode", jStr "late_wages"),
    ("verification_tier", jStr tier)
  ] ++
    (if r.monthExtendedNote then [
      ("verification_scope_note",
       jStr ("The month in s. 10A ends on a holiday or severe weather day. It is not extended here: the Court of " ++
         "Appeal has said that Cap. 1 s. 71(1)(b) extends periods of days, not months (Li Tat Kong v Official " ++
         "Receiver, CACV 220/2000, para. 29). That view was not needed for its decision. After " ++
         "last_day_if_month_is_extended the month has ended on either view."))
    ] else [
      ("lean_theorems", jArr (lateWagesLeanTheorems.map jStr))
    ]) ++
    [
      ("rule_id", jStr "labour.cap57.late_wages"),
      ("section", jStr r.sectionRef),
      ("due_date", jStr r.dueDate.toISO),
      ("seventh_day", jStr r.seventhDay.toISO),
      ("pay_by_date", jStr r.payByDate.toISO)
    ] ++
    (if r.showSevereWeatherNote then [
      ("severe_weather_note",
       jStr s!"Assumes no gale (No. 8 or above) or black rainstorm warning on {r.payByDate.toISO}. A warning on any part of that day extends the deadline (Cap. 1 s. 71(1)(b)); list such dates in severe_weather_dates.")
    ] else []) ++
    [
      ("paid", jBool r.paid),
      ("interest_payable", jBool r.interestPayable),
      ("interest_from", fromField),
      ("interest_days_so_far", jNat r.interestDaysSoFar),
      ("interest_note", jStr ("Interest runs from the due date, not from the end of the 7 days, at the rate fixed under s. 50 of " ++
        "the District Court Ordinance (Cap. 336). The rate is not included here. It covers wages and the " ++
        "sum in s. 25(2)(a) only, not other termination payments."))
    ] ++
    (match r.lastDayWithinOneMonth, r.unpaidAfterOneMonth with
      | some mEnd, some unpaid => [
          ("deemed_termination_section", jStr "10A"),
          ("last_day_within_one_month", jStr mEnd.toISO),
          ("unpaid_after_one_month", jBool unpaid),
          ("deemed_termination_note", jStr ("If wages are still unpaid after that day, the employee may end the contract without " ++
            "notice, and the employer is treated as ending it with payment in lieu (s. 10A). The " ++
            "contract does not end by itself."))
        ] ++ optField "last_day_if_month_is_extended" (fun d => jStr d.toISO) r.lastDayIfMonthExtended
      | _, _ => [])
  return jObj core

private def runEoyCli : List String → IO UInt32
  | [pStart, pEnd, hired, left, term, prob, cont, agreed, disc, made, amt, partAmt,
     fullMonth, refWages, refStart, refEnd, disDays, disWages, due, profits, weather, hols] =>
    runCli (evalEoyCli pStart pEnd hired left term prob cont agreed disc made amt partAmt
      fullMonth refWages refStart refEnd disDays disWages due profits weather hols)
  | _ => do
    IO.eprintln "Usage: hk-rules cap57-eoy <period_start> <period_end> <hired> <left|none> <termination|none> <probation|none> <continuous> <agreed> <discretion> <contract_date|none> <contract_amount|none> <contract_pro_rata|none> <full_month|none> <ref_wages|none> <ref_start|none> <ref_end|none> <dis_days|none> <dis_wages|none> <contract_due|none> <profits|none> <weather|empty|none> <holidays|empty|none>"
    return 1

private def runDeductionsCli : List String → IO UInt32
  | [wages, absence, cases, advance, others, order, approved] =>
    runCli (evalDeductionsCli wages absence cases advance others order approved)
  | _ => do
    IO.eprintln "Usage: hk-rules cap57-deductions <wages> <absence> <cases|none> <advance> <others> <maintenance_order> <over_half_approved>"
    return 1

private def runLateWagesCli : List String → IO UInt32
  | [basis, due, paid, asOf, weather, hols] =>
    runCli (evalLateWagesCli basis due paid asOf weather hols)
  | _ => do
    IO.eprintln "Usage: hk-rules cap57-late-wages <wage_period_end|contract_end> <due_date> <paid_date|none> <as_of_date|none> <weather|empty|none> <holidays|empty|none>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap57-eoy", runEoyCli),
  ("cap57-deductions", runDeductionsCli),
  ("cap57-late-wages", runLateWagesCli)
]

end HKRules.Rules.Cap57.EoyDeductionsWages
