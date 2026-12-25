/-
  HKRules.Rules.Cap192.MaintenanceEnforcement
  Clean-room formalization of Hong Kong Cap. 192 maintenance enforcement:
  - s. 28AA piecewise simple judgment interest & s. 28AA(6) payment allocation order
  - s. 12 12-month leave gate & leave_from_date handling
  - s. 28AB 100% arrears surcharge ceiling
  - s. 28 & Cap. 13A r. 7 attachment of income (Cap. 57 s. 32 priority & HK$500 admin charge)
  - Cap. 13A rr. 4, 5, 7, 8 statutory deadlines
  - s. 10 & Cap. 410 s. 5(2) child order term past 18
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap192.MaintenanceEnforcement

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json

/-! ## Statutory Constants & Pinned Schedule -/

def maxCents : Nat := 10000000000000
def maxRows : Nat := 400
def maxRatePerMillion : Nat := 1000000
def maxAdminChargeCents : Nat := 50000
def attachmentComplyDays : Nat := 14
def childAgeYears : Nat := 18
def interestUnit : Nat := 1000000 * 365 * 366

def lastAllowedDate : YMD := { year := 2099, month := 12, day := 31 }
def interestFromDate : YMD := { year := 2005, month := 5, day := 1 }
def scheduleCoveredUntil : YMD := { year := 2027, month := 3, day := 31 }

def judgmentRateSchedule : DatedSchedule := {
  coveredFrom? := none
  coveredUntil := scheduleCoveredUntil
  coverageKind := .finitePublishedTable
}

def judgmentRatesPerMillion : List (YMD × Nat) := [
  ({ year := 2005, month := 4, day := 1 }, 80000),
  ({ year := 2005, month := 7, day := 1 }, 82450),
  ({ year := 2005, month := 10, day := 1 }, 92340),
  ({ year := 2006, month := 1, day := 1 }, 100880),
  ({ year := 2006, month := 4, day := 1 }, 107110),
  ({ year := 2006, month := 7, day := 1 }, 109210),
  ({ year := 2006, month := 10, day := 1 }, 110000),
  ({ year := 2007, month := 1, day := 1 }, 109340),
  ({ year := 2007, month := 4, day := 1 }, 107500),
  ({ year := 2008, month := 1, day := 1 }, 104200),
  ({ year := 2008, month := 4, day := 1 }, 93980),
  ({ year := 2008, month := 7, day := 1 }, 83530),
  ({ year := 2008, month := 10, day := 1 }, 82500),
  ({ year := 2009, month := 1, day := 1 }, 81920),
  ({ year := 2009, month := 4, day := 1 }, 80000),
  ({ year := 2019, month := 1, day := 1 }, 80880),
  ({ year := 2019, month := 4, day := 1 }, 81250),
  ({ year := 2020, month := 1, day := 1 }, 80840),
  ({ year := 2020, month := 4, day := 1 }, 80000),
  ({ year := 2023, month := 1, day := 1 }, 81690),
  ({ year := 2023, month := 4, day := 1 }, 85830),
  ({ year := 2023, month := 7, day := 1 }, 86620),
  ({ year := 2023, month := 10, day := 1 }, 87980),
  ({ year := 2024, month := 1, day := 1 }, 88750),
  ({ year := 2025, month := 1, day := 1 }, 86220),
  ({ year := 2025, month := 4, day := 1 }, 82760),
  ({ year := 2025, month := 7, day := 1 }, 82500),
  ({ year := 2026, month := 1, day := 1 }, 81070),
  ({ year := 2026, month := 4, day := 1 }, 80000)
]

def arrearsLeanTheorems : List String := [
  "HKRules.Rules.Cap192.MaintenanceEnforcement.stepInterest_mono_rate",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.stepInterest_zero_rate",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.stepInterest_leap_lt_common",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.interestOnOneCent_zero_of_le",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.interestOnOneCent_zero_rate",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.takeParts_conservation",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.payMaintenanceRows_conservation",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.discharge_step_conservation",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.pre_cutoff_instalment_no_interest",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.surcharge_ceiling_le_maintenance_unpaid",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.later_only_ceiling_le_surcharge_ceiling",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.arrears_total_owed_decomposition",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.arrears_total_without_leave_conservation",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.arrears_schedule_coverage_step_down"
]

def attachmentLeanTheorems : List String := [
  "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_conservation",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_shortfall_conservation",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_priority_wages_deductions",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_admin_charge_capped",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_pay_mono_in_attached",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_pay_antitone_in_deductions",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_comply_from_ge_14_days"
]

def deadlineLeanTheorems : List String := [
  "HKRules.Rules.Cap192.MaintenanceEnforcement.deadline_days_bounds",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.deadline_court_7day_iff",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.deadline_last_date_exact_offset"
]

def childOrderLeanTheorems : List String := [
  "HKRules.Rules.Cap192.MaintenanceEnforcement.child_order_turns18_valid_and_leap_day",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.child_order_possible_iff",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.child_order_past18_iff_ground",
  "HKRules.Rules.Cap192.MaintenanceEnforcement.child_order_grounds_monotone"
]

/-! ## Calendar Helpers & Ordinal Proofs -/

def isValidCap192Ymd (d : YMD) : Bool :=
  decide (1900 ≤ d.year ∧ d.year ≤ 2099 ∧ 1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month)

def ymdLt (a b : YMD) : Bool :=
  decide (a.toKey < b.toKey)

def maxYmd (a b : YMD) : YMD :=
  if a.toKey ≤ b.toKey then b else a

def minYmd (a b : YMD) : YMD :=
  if a.toKey ≤ b.toKey then a else b

def daysBeforeYear (y : Nat) : Nat :=
  if y == 0 then 0
  else
    let p := y - 1
    p * 365 + p / 4 - p / 100 + p / 400

def daysBeforeMonth (y m : Nat) : Nat :=
  let feb := if isLeapYear y then 29 else 28
  match m with
  | 1 => 0
  | 2 => 31
  | 3 => 31 + feb
  | 4 => 62 + feb
  | 5 => 92 + feb
  | 6 => 123 + feb
  | 7 => 153 + feb
  | 8 => 184 + feb
  | 9 => 215 + feb
  | 10 => 245 + feb
  | 11 => 276 + feb
  | 12 => 306 + feb
  | _ => 0

def toOrdinal (d : YMD) : Nat :=
  daysBeforeYear d.year + daysBeforeMonth d.year d.month + d.day

def prevDay (d : YMD) : YMD :=
  if d.day > 1 then
    { year := d.year, month := d.month, day := d.day - 1 }
  else if d.month > 1 then
    let pm := d.month - 1
    { year := d.year, month := pm, day := daysInMonth d.year pm }
  else
    { year := d.year - 1, month := 12, day := 31 }

def addOneDay (d : YMD) : YMD :=
  if d.day < daysInMonth d.year d.month then
    { year := d.year, month := d.month, day := d.day + 1 }
  else if d.month < 12 then
    { year := d.year, month := d.month + 1, day := 1 }
  else
    { year := d.year + 1, month := 1, day := 1 }

def addDays (d : YMD) : Nat → YMD
  | 0 => d
  | n + 1 => addDays (addOneDay d) n

def addYearsWithLeap (d : YMD) (years leapMonth leapDay : Nat) : YMD :=
  let ty := d.year + years
  if d.month == 2 && d.day == 29 && !isLeapYear ty then
    { year := ty, month := leapMonth, day := leapDay }
  else
    { year := ty, month := d.month, day := d.day }

private theorem div_succ_eq (a k : Nat) (hk : 0 < k) :
    (a + 1) / k = a / k + if (a + 1) % k = 0 then 1 else 0 := by
  have hrew : a + 1 = (a % k + 1) + k * (a / k) := by
    have := Nat.div_add_mod a k
    omega
  rw [hrew, Nat.add_mul_div_left _ _ hk, Nat.add_mul_mod_self_left]
  by_cases h : a % k + 1 = k
  · rw [h, Nat.div_self hk, Nat.mod_self]
    simp only [↓reduceIte]
    omega
  · have hlt : a % k + 1 < k := by
      have := Nat.mod_lt a hk
      omega
    rw [Nat.div_eq_of_lt hlt, Nat.mod_eq_of_lt hlt]
    simp

private theorem daysBeforeYear_succ (y : Nat) (hy : 1 ≤ y) :
    daysBeforeYear (y + 1) = daysBeforeYear y + (if isLeapYear y then 366 else 365) := by
  unfold daysBeforeYear isLeapYear
  have h1 : (y + 1 == 0) = false := by
    have : y + 1 ≠ 0 := by omega
    simp
  have h2 : (y == 0) = false := by
    have : y ≠ 0 := by omega
    simp [this]
  simp only [h1, h2, Bool.false_eq_true, ↓reduceIte, Nat.add_sub_cancel]
  have hp : (y - 1) + 1 = y := by omega
  have hd4 : y / 4 = (y - 1) / 4 + if y % 4 = 0 then 1 else 0 := by
    have := div_succ_eq (y - 1) 4 (by decide)
    rwa [hp] at this
  have hd100 : y / 100 = (y - 1) / 100 + if y % 100 = 0 then 1 else 0 := by
    have := div_succ_eq (y - 1) 100 (by decide)
    rwa [hp] at this
  have hd400 : y / 400 = (y - 1) / 400 + if y % 400 = 0 then 1 else 0 := by
    have := div_succ_eq (y - 1) 400 (by decide)
    rwa [hp] at this
  have hle100 : (y - 1) / 100 ≤ (y - 1) / 4 := by omega
  rw [hd4, hd100, hd400]
  by_cases h400 : y % 400 = 0
  · have h100 : y % 100 = 0 := by omega
    have h4 : y % 4 = 0 := by omega
    simp [h4, h100, h400]
    omega
  · by_cases h100 : y % 100 = 0
    · have h4 : y % 4 = 0 := by omega
      simp [h4, h100, h400]
      omega
    · by_cases h4 : y % 4 = 0
      · simp [h4, h100, h400]
        omega
      · simp [h4, h100, h400]
        omega

private theorem toOrdinal_addOneDay (d : YMD)
    (hy : 1 ≤ d.year) (hm1 : 1 ≤ d.month) (hm2 : d.month ≤ 12)
    (hd : d.day ≤ daysInMonth d.year d.month) :
    toOrdinal (addOneDay d) = toOrdinal d + 1 := by
  unfold addOneDay toOrdinal
  by_cases hlt : d.day < daysInMonth d.year d.month
  · simp [hlt]; omega
  · have heq : d.day = daysInMonth d.year d.month := by omega
    simp only [hlt, ↓reduceIte]
    by_cases hmlt : d.month < 12
    · simp only [hmlt, ↓reduceIte]
      have hm :
          d.month = 1 ∨ d.month = 2 ∨ d.month = 3 ∨ d.month = 4 ∨
          d.month = 5 ∨ d.month = 6 ∨ d.month = 7 ∨ d.month = 8 ∨
          d.month = 9 ∨ d.month = 10 ∨ d.month = 11 := by omega
      rcases hm with h | h | h | h | h | h | h | h | h | h | h <;>
        cases hl : isLeapYear d.year <;>
        simp [h, daysBeforeMonth, daysInMonth, heq, hl] <;>
        omega
    · have hm12 : d.month = 12 := by omega
      have hdy := daysBeforeYear_succ d.year hy
      cases hl : isLeapYear d.year <;>
        simp [hm12, daysBeforeMonth, daysInMonth, heq, hl] at hdy ⊢ <;>
        omega

private theorem addOneDay_valid (d : YMD)
    (hy : 1 ≤ d.year) (hm1 : 1 ≤ d.month) (hm2 : d.month ≤ 12)
    (_hd1 : 1 ≤ d.day) (_hd2 : d.day ≤ daysInMonth d.year d.month) :
    let d' := addOneDay d
    1 ≤ d'.year ∧ 1 ≤ d'.month ∧ d'.month ≤ 12 ∧ 1 ≤ d'.day ∧ d'.day ≤ daysInMonth d'.year d'.month := by
  unfold addOneDay
  by_cases hlt : d.day < daysInMonth d.year d.month
  · simp [hlt]; omega
  · simp only [hlt, ↓reduceIte]
    by_cases hmlt : d.month < 12
    · simp only [hmlt, ↓reduceIte]
      refine ⟨hy, by omega, by omega, Nat.le_refl 1, ?_⟩
      have hm :
          d.month + 1 = 2 ∨ d.month + 1 = 3 ∨ d.month + 1 = 4 ∨ d.month + 1 = 5 ∨
          d.month + 1 = 6 ∨ d.month + 1 = 7 ∨ d.month + 1 = 8 ∨ d.month + 1 = 9 ∨
          d.month + 1 = 10 ∨ d.month + 1 = 11 ∨ d.month + 1 = 12 := by omega
      rcases hm with h | h | h | h | h | h | h | h | h | h | h <;>
        cases hl : isLeapYear d.year <;>
        simp [h, daysInMonth, hl]
    · simp [hmlt, daysInMonth]

private theorem toOrdinal_addDays (d : YMD) (n : Nat)
    (hy : 1 ≤ d.year) (hm1 : 1 ≤ d.month) (hm2 : d.month ≤ 12)
    (hd1 : 1 ≤ d.day) (hd2 : d.day ≤ daysInMonth d.year d.month) :
    toOrdinal (addDays d n) = toOrdinal d + n := by
  induction n generalizing d with
  | zero => simp [addDays]
  | succ k ih =>
    have hv := addOneDay_valid d hy hm1 hm2 hd1 hd2
    dsimp at hv
    have hstep := toOrdinal_addOneDay d hy hm1 hm2 hd2
    rw [addDays, ih (addOneDay d) hv.1 hv.2.1 hv.2.2.1 hv.2.2.2.1 hv.2.2.2.2, hstep]
    omega

/-! ## Mode 1: Maintenance Arrears, Interest (s. 28AA), Leave (s. 12) & Surcharge Cap (s. 28AB) -/

inductive OrderKind where
  | interest
  | surcharge
  | costs
  | arrears
  deriving Repr, DecidableEq

def OrderKind.toSlug : OrderKind → String
  | .interest => "interest"
  | .surcharge => "surcharge"
  | .costs => "costs"
  | .arrears => "arrears"

def parseOrderKind (s : String) : Option OrderKind :=
  match s with
  | "interest" => some .interest
  | "surcharge" => some .surcharge
  | "costs" => some .costs
  | "arrears" => some .arrears
  | _ => none

structure InstalmentInput where
  dueDate : YMD
  amountCents : Cents
  deriving Repr, DecidableEq

structure PaymentInput where
  paidDate : YMD
  amountCents : Cents
  deriving Repr, DecidableEq

structure CourtOrderInput where
  kind : OrderKind
  payableDate : YMD
  amountCents : Cents
  deriving Repr, DecidableEq

structure LedgerRow where
  key : Nat
  due : YMD
  left : Nat
  interestParts : Nat
  interestFrom? : Option YMD
  deriving Repr, DecidableEq

structure AppliedPayment where
  day : YMD
  interestCents : Nat
  surchargeCents : Nat
  costsCents : Nat
  maintenanceCents : Nat
  orderedArrearsCents : Nat
  deriving Repr, DecidableEq

structure OrderedBalances where
  interest : Nat
  surcharge : Nat
  costs : Nat
  arrears : Nat
  deriving Repr, DecidableEq

def OrderedBalances.get (o : OrderedBalances) : OrderKind → Nat
  | .interest => o.interest
  | .surcharge => o.surcharge
  | .costs => o.costs
  | .arrears => o.arrears

def OrderedBalances.add (o : OrderedBalances) (k : OrderKind) (amt : Nat) : OrderedBalances :=
  match k with
  | .interest => { o with interest := o.interest + amt }
  | .surcharge => { o with surcharge := o.surcharge + amt }
  | .costs => { o with costs := o.costs + amt }
  | .arrears => { o with arrears := o.arrears + amt }

structure LedgerState where
  ordered : OrderedBalances
  credit : Nat
  rows : List LedgerRow
  applied : List AppliedPayment
  interestPartPaid : Bool
  deriving Repr, DecidableEq

def stepInterest (ratePerMillion days : Nat) (leapYear : Bool) : Nat :=
  ratePerMillion * days * (if leapYear then 365 else 366)

def lookupRateAndNext (rates : List (YMD × Nat)) (start : YMD) : Nat × Option YMD :=
  let rec go (cur : Nat) : List (YMD × Nat) → Nat × Option YMD
    | [] => (cur, none)
    | (d, r) :: rest =>
      if d.toKey ≤ start.toKey then
        go r rest
      else
        (cur, some d)
  go 0 rates

-- Clean fuel-bounded implementation so Lean termination needs zero calendar inequalities inside recursive step.
def interestOnOneCentFuel (fuel : Nat) (start finish : YMD) (rates : List (YMD × Nat)) : Nat :=
  match fuel with
  | 0 => 0
  | f + 1 =>
    if start.toKey < finish.toKey then
      let (rate, nextOpt) := lookupRateAndNext rates start
      let byRate := match nextOpt with
        | some nd => minYmd finish nd
        | none => finish
      let segEnd := if start.year < byRate.year then { year := start.year + 1, month := 1, day := 1 } else byRate
      let sOrd := toOrdinal start
      let eOrd := toOrdinal segEnd
      if sOrd < eOrd then
        stepInterest rate (eOrd - sOrd) (isLeapYear start.year) + interestOnOneCentFuel f segEnd finish rates
      else
        0
    else
      0

def interestOnOneCent (start finish : YMD) (rates : List (YMD × Nat)) : Nat :=
  interestOnOneCentFuel (toOrdinal finish - toOrdinal start) start finish rates

def totalRowInterestPartsRec : List LedgerRow → Nat
  | [] => 0
  | r :: rs => r.interestParts + totalRowInterestPartsRec rs

def totalRowLeftRec : List LedgerRow → Nat
  | [] => 0
  | r :: rs => r.left + totalRowLeftRec rs

def ledgerInterestCents (st : LedgerState) : Nat :=
  st.ordered.interest + totalRowInterestPartsRec st.rows / interestUnit

def accrueRows (start finish : YMD) (rates : List (YMD × Nat)) (rows : List LedgerRow) : List LedgerRow :=
  rows.map fun r =>
    match r.interestFrom? with
    | none => r
    | some fr =>
      if r.left > 0 && fr.toKey < finish.toKey then
        let begin := maxYmd start fr
        let factor := interestOnOneCent begin finish rates
        { r with interestParts := r.interestParts + r.left * factor }
      else
        r

def takeInterestParts (rows : List LedgerRow) (parts : Nat) : List LedgerRow × Nat :=
  match rows with
  | [] => ([], parts)
  | r :: rs =>
    let take := Nat.min parts r.interestParts
    let (rs', rem) := takeInterestParts rs (parts - take)
    ({ r with interestParts := r.interestParts - take } :: rs', rem)

def payMaintenanceRows (rows : List LedgerRow) (day : YMD) (credit : Nat) : List LedgerRow × Nat :=
  match rows with
  | [] => ([], credit)
  | r :: rs =>
    if r.due.toKey ≤ day.toKey then
      let take := Nat.min credit r.left
      let (rs', rem) := payMaintenanceRows rs day (credit - take)
      ({ r with left := r.left - take } :: rs', rem)
    else
      let (rs', rem) := payMaintenanceRows rs day credit
      (r :: rs', rem)

def dischargeStep (st : LedgerState) (day : YMD) : LedgerState :=
  let intBefore := ledgerInterestCents st
  let intPaid := Nat.min st.credit intBefore
  let fromOrder := Nat.min intPaid st.ordered.interest
  let ordInt1 := st.ordered.interest - fromOrder
  let partsToTake := (intPaid - fromOrder) * interestUnit
  let (rows1, _) := takeInterestParts st.rows partsToTake
  let credit1 := st.credit - intPaid
  let intAfter := ordInt1 + totalRowInterestPartsRec rows1 / interestUnit
  let partPaid := st.interestPartPaid || decide (intAfter > 0)
  let sPaid := Nat.min credit1 st.ordered.surcharge
  let ordSur1 := st.ordered.surcharge - sPaid
  let credit2 := credit1 - sPaid
  let cPaid := Nat.min credit2 st.ordered.costs
  let ordCost1 := st.ordered.costs - cPaid
  let credit3 := credit2 - cPaid
  let (rows2, credit4) := payMaintenanceRows rows1 day credit3
  let mPaid := credit3 - credit4
  let aPaid := Nat.min credit4 st.ordered.arrears
  let ordArr1 := st.ordered.arrears - aPaid
  let credit5 := credit4 - aPaid
  let anyPaid := intPaid > 0 || sPaid > 0 || cPaid > 0 || mPaid > 0 || aPaid > 0
  let applied1 :=
    if anyPaid then
      st.applied ++ [{
        day := day
        interestCents := intPaid
        surchargeCents := sPaid
        costsCents := cPaid
        maintenanceCents := mPaid
        orderedArrearsCents := aPaid
      }]
    else
      st.applied
  {
    ordered := { interest := ordInt1, surcharge := ordSur1, costs := ordCost1, arrears := ordArr1 }
    credit := credit5
    rows := rows2
    applied := applied1
    interestPartPaid := partPaid
  }

def insertRowDesc (x : LedgerRow) : List LedgerRow → List LedgerRow
  | [] => [x]
  | y :: ys =>
    if x.due.toKey > y.due.toKey then x :: y :: ys
    else y :: insertRowDesc x ys

def insertYmdAscUnique (d : YMD) : List YMD → List YMD
  | [] => [d]
  | y :: ys =>
    if d.toKey < y.toKey then d :: y :: ys
    else if d.toKey == y.toKey then y :: ys
    else y :: insertYmdAscUnique d ys

def lookupLeave (leave : List (Nat × YMD)) (key : Nat) : Option YMD :=
  match leave.find? (fun p => p.1 == key) with
  | some p => some p.2
  | none => none

def buildInitialRows (instalments : List InstalmentInput) (endDate : YMD) (leave : List (Nat × YMD)) : List LedgerRow :=
  let rec go (idx : Nat) (acc : List LedgerRow) : List InstalmentInput → List LedgerRow
    | [] => acc
    | inst :: rest =>
      let acc' :=
        if inst.dueDate.toKey ≤ endDate.toKey then
          let fr :=
            if inst.dueDate.toKey ≥ interestFromDate.toKey then
              match lookupLeave leave idx with
              | some lf => some (maxYmd inst.dueDate lf)
              | none => some inst.dueDate
            else
              none
          insertRowDesc { key := idx, due := inst.dueDate, left := inst.amountCents, interestParts := 0, interestFrom? := fr } acc
        else
          acc
      go (idx + 1) acc' rest
  go 0 [] instalments

def collectEventDays (instalments : List InstalmentInput) (payments : List PaymentInput)
    (orders : List CourtOrderInput) (endDate : YMD) : List YMD :=
  let ds0 : List YMD := []
  let ds1 := instalments.foldl (fun acc r => if r.dueDate.toKey < endDate.toKey then insertYmdAscUnique r.dueDate acc else acc) ds0
  let ds2 := payments.foldl (fun acc r => if r.paidDate.toKey < endDate.toKey then insertYmdAscUnique r.paidDate acc else acc) ds1
  let ds3 := orders.foldl (fun acc r => if r.payableDate.toKey < endDate.toKey then insertYmdAscUnique r.payableDate acc else acc) ds2
  ds3 ++ [endDate]

def runLedger (instalments : List InstalmentInput) (payments : List PaymentInput)
    (orders : List CourtOrderInput) (rates : List (YMD × Nat)) (endDate : YMD)
    (leave : List (Nat × YMD)) : LedgerState :=
  let initRows := buildInitialRows instalments endDate leave
  let days := collectEventDays instalments payments orders endDate
  let initState : LedgerState := {
    ordered := { interest := 0, surcharge := 0, costs := 0, arrears := 0 }
    credit := 0
    rows := initRows
    applied := []
    interestPartPaid := false
  }
  let rec step (prev : Option YMD) (st : LedgerState) : List YMD → LedgerState
    | [] => st
    | d :: rest =>
      let rows1 := match prev with
        | some p => accrueRows p d rates st.rows
        | none => st.rows
      let ord1 := orders.foldl (fun o r => if r.payableDate.toKey == d.toKey then o.add r.kind r.amountCents else o) st.ordered
      let payAdd := payments.foldl (fun acc r => if r.paidDate.toKey == d.toKey then acc + r.amountCents else acc) 0
      let cred1 := st.credit + payAdd
      let st1 : LedgerState := { st with ordered := ord1, credit := cred1, rows := rows1 }
      let st2 := if cred1 > 0 then dischargeStep st1 d else st1
      step (some d) st2 rest
  step none initState days

def keyInList (keys : List Nat) (k : Nat) : Bool :=
  keys.any (fun x => x == k)

structure ArrearsInput where
  calculationDate : YMD
  instalments : List InstalmentInput
  payments : List PaymentInput
  courtOrders : List CourtOrderInput
  courtRatePerMillion? : Option Nat
  proceedingsBegunDate : YMD
  leaveFromDate? : Option YMD
  deriving Repr, DecidableEq

structure UnpaidInstalmentView where
  dueDate : YMD
  unpaidCents : Nat
  over12Months : Bool
  deriving Repr, DecidableEq

structure ArrearsResult where
  calculationDate : YMD
  usesJudgmentRate : Bool
  maintenanceUnpaidCents : Nat
  interestUnpaidCents : Nat
  surchargeUnpaidCents : Nat
  costsUnpaidCents : Nat
  orderedArrearsUnpaidCents : Nat
  totalOwedCents : Nat
  creditCents : Nat
  leaveStatus : String
  needsLeaveCents : Nat
  needsLeaveInterestCents : Nat
  totalWithoutLeaveCents : Nat
  surchargeCeilingCents : Nat
  surchargeCeilingLaterOnlyCents : Nat
  unpaidInstalments : List UnpaidInstalmentView
  paymentsApplied : List AppliedPayment
  hasAmbiguityNote : Bool
  notes : List String
  scheduleCovered : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def computeOldRows (instalments : List InstalmentInput) (payments : List PaymentInput)
    (orders : List CourtOrderInput) (rates : List (YMD × Nat)) (begun : YMD) : List (Nat × YMD) :=
  let st := runLedger instalments payments orders rates begun []
  st.rows.filterMap fun r =>
    if r.left > 0 && (addYearsWithLeap r.due 1 2 28).toKey < begun.toKey then
      some (r.key, r.due)
    else
      none

def evalArrearsCore (inp : ArrearsInput) : ArrearsResult :=
  let rates := match inp.courtRatePerMillion? with
    | some cr => [({ year := 1, month := 1, day := 1 }, cr)]
    | none => judgmentRatesPerMillion
  let old := computeOldRows inp.instalments inp.payments inp.courtOrders rates inp.proceedingsBegunDate
  let oldKeys := old.map (·.1)
  let leaveMap := match inp.leaveFromDate? with
    | some lf => oldKeys.map (fun k => (k, lf))
    | none => []
  let st := runLedger inp.instalments inp.payments inp.courtOrders rates inp.calculationDate leaveMap
  let unpaid := st.rows.filter (fun r => r.left > 0)
  let barred := match inp.leaveFromDate? with
    | some _ => []
    | none => unpaid.filter (fun r => keyInList oldKeys r.key)
  let barredIntParts := totalRowInterestPartsRec (st.rows.filter (fun r => keyInList oldKeys r.key))
  let barredInterest := if barred.isEmpty then 0 else barredIntParts / interestUnit
  let maintenance := totalRowLeftRec unpaid
  let interest := ledgerInterestCents st
  let total := maintenance + interest + st.ordered.surcharge + st.ordered.costs + st.ordered.arrears
  let needingLeave := totalRowLeftRec barred + barredInterest
  let counted := unpaid.filter fun r =>
    r.due.toKey ≥ interestFromDate.toKey &&
    (inp.leaveFromDate?.isSome || !(keyInList oldKeys r.key))
  let ceiling := totalRowLeftRec counted
  let laterOnly := totalRowLeftRec (counted.filter fun r =>
    !(keyInList oldKeys r.key) ||
    match inp.leaveFromDate? with
    | some lf => r.due.toKey ≥ lf.toKey
    | none => false)
  let note1 :=
    match inp.leaveFromDate?, old with
    | some lf, p0 :: rest =>
      let minOld := rest.foldl (fun acc p => minYmd acc p.2) p0.2
      let anyEarly := inp.payments.any (fun p => minOld.toKey ≤ p.paidDate.toKey && p.paidDate.toKey < lf.toKey)
      if anyEarly then
        ["Payments made before leave_from_date are applied as if the arrears that needed leave had earned no interest until then. s. 28AA(5) does not say how to treat interest already paid."]
      else []
    | _, _ => []
  let note2 :=
    if !barred.isEmpty && st.interestPartPaid then
      ["A payment covered only part of the interest. It is taken to have paid the interest on the latest instalments first, which affects how much of the rest needs leave. s. 28AA(6) does not say."]
    else []
  let note3 :=
    if laterOnly != ceiling then
      ["The surcharge ceiling counts the arrears that the court gave leave to enforce. s. 28AB(13) says that the surcharge is calculated from leave_from_date. If that leaves out arrears due before it, the ceiling is surcharge_ceiling_later_arrears_only_cents. We found no judgment on this."]
    else []
  let notes := note1 ++ note2 ++ note3
  let usesJudgment := inp.courtRatePerMillion?.isNone
  let schedCovered :=
    if usesJudgment then
      judgmentRateSchedule.inCoverage (prevDay inp.calculationDate)
    else
      true
  let baseTier := if notes.isEmpty then VerificationTier.tier3Lean4Proved else VerificationTier.tier1OfficialVectors
  let tier := if usesJudgment then stepDownIfPast judgmentRateSchedule (prevDay inp.calculationDate) baseTier else baseTier
  let leaveStatus :=
    if inp.leaveFromDate?.isSome then "granted"
    else if !barred.isEmpty then "needed"
    else "not_needed"
  {
    calculationDate := inp.calculationDate
    usesJudgmentRate := usesJudgment
    maintenanceUnpaidCents := maintenance
    interestUnpaidCents := interest
    surchargeUnpaidCents := st.ordered.surcharge
    costsUnpaidCents := st.ordered.costs
    orderedArrearsUnpaidCents := st.ordered.arrears
    totalOwedCents := total
    creditCents := st.credit
    leaveStatus := leaveStatus
    needsLeaveCents := needingLeave
    needsLeaveInterestCents := barredInterest
    totalWithoutLeaveCents := total - needingLeave
    surchargeCeilingCents := ceiling
    surchargeCeilingLaterOnlyCents := laterOnly
    unpaidInstalments := (unpaid.map fun r => {
      dueDate := r.due
      unpaidCents := r.left
      over12Months := keyInList oldKeys r.key
    }).reverse
    paymentsApplied := st.applied
    hasAmbiguityNote := !notes.isEmpty
    notes := notes
    scheduleCovered := schedCovered
    verificationTier := tier
  }

/-! ### Arrears Theorems -/

theorem stepInterest_mono_rate {r1 r2 : Nat} (days : Nat) (leapYear : Bool) (h : r1 ≤ r2) :
    stepInterest r1 days leapYear ≤ stepInterest r2 days leapYear := by
  unfold stepInterest
  exact Nat.mul_le_mul_right _ (Nat.mul_le_mul_right _ h)

theorem stepInterest_zero_rate (days : Nat) (leapYear : Bool) :
    stepInterest 0 days leapYear = 0 := by
  simp [stepInterest]

theorem stepInterest_leap_lt_common {rate days : Nat} (hr : rate > 0) (hd : days > 0) :
    stepInterest rate days true < stepInterest rate days false := by
  unfold stepInterest
  dsimp
  have hprod : rate * days > 0 := Nat.mul_pos hr hd
  exact Nat.mul_lt_mul_of_pos_left (by decide) hprod

private theorem lookupRateAndNext_zero_rate (d start : YMD) :
    (lookupRateAndNext [(d, 0)] start).1 = 0 := by
  unfold lookupRateAndNext
  dsimp [lookupRateAndNext.go]
  split <;> rfl

private theorem interestOnOneCentFuel_zero_of_le (fuel : Nat) (start finish : YMD)
    (rates : List (YMD × Nat)) (h : finish.toKey ≤ start.toKey) :
    interestOnOneCentFuel fuel start finish rates = 0 := by
  cases fuel with
  | zero => rfl
  | succ f =>
    unfold interestOnOneCentFuel
    have hnot : ¬ (start.toKey < finish.toKey) := by omega
    simp [hnot]

theorem interestOnOneCent_zero_of_le (start finish : YMD)
    (rates : List (YMD × Nat)) (h : finish.toKey ≤ start.toKey) :
    interestOnOneCent start finish rates = 0 := by
  exact interestOnOneCentFuel_zero_of_le _ start finish rates h

private theorem interestOnOneCentFuel_zero_rate (fuel : Nat) (start finish : YMD) (d : YMD) :
    interestOnOneCentFuel fuel start finish [(d, 0)] = 0 := by
  induction fuel generalizing start with
  | zero => rfl
  | succ f ih =>
    unfold interestOnOneCentFuel
    dsimp
    by_cases hlt : start.toKey < finish.toKey
    · simp only [hlt, ↓reduceIte]
      have hr : (lookupRateAndNext [(d, 0)] start).1 = 0 := lookupRateAndNext_zero_rate d start
      split <;> simp [hr, stepInterest_zero_rate, ih]
    · simp [hlt]

theorem interestOnOneCent_zero_rate (start finish : YMD) (d : YMD) :
    interestOnOneCent start finish [(d, 0)] = 0 := by
  exact interestOnOneCentFuel_zero_rate _ start finish d

theorem takeParts_conservation (rows : List LedgerRow) (parts : Nat) :
    let (rows', rem) := takeInterestParts rows parts
    totalRowInterestPartsRec rows' + (parts - rem) = totalRowInterestPartsRec rows ∧
      rem ≤ parts := by
  induction rows generalizing parts with
  | nil =>
    simp [takeInterestParts, totalRowInterestPartsRec]
  | cons r rs ih =>
    unfold takeInterestParts
    dsimp
    have hih := ih (parts - Nat.min parts r.interestParts)
    cases hres : takeInterestParts rs (parts - Nat.min parts r.interestParts) with
    | mk rs' rem =>
      rw [hres] at hih
      dsimp at hih
      simp only [totalRowInterestPartsRec]
      have hmin1 : Nat.min parts r.interestParts ≤ parts := Nat.min_le_left _ _
      have hmin2 : Nat.min parts r.interestParts ≤ r.interestParts := Nat.min_le_right _ _
      omega

theorem payMaintenanceRows_conservation (rows : List LedgerRow) (day : YMD) (credit : Nat) :
    let (rows', rem) := payMaintenanceRows rows day credit
    totalRowLeftRec rows' + (credit - rem) = totalRowLeftRec rows ∧ rem ≤ credit := by
  induction rows generalizing credit with
  | nil =>
    simp [payMaintenanceRows, totalRowLeftRec]
  | cons r rs ih =>
    simp only [payMaintenanceRows]
    split
    · have hih := ih (credit - Nat.min credit r.left)
      cases hres : payMaintenanceRows rs day (credit - Nat.min credit r.left) with
      | mk rs' rem =>
        rw [hres] at hih
        dsimp only at hih ⊢
        simp only [totalRowLeftRec]
        have hmin1 : credit.min r.left ≤ credit := Nat.min_le_left _ _
        have hmin2 : credit.min r.left ≤ r.left := Nat.min_le_right _ _
        exact ⟨by omega, by omega⟩
    · have hih := ih credit
      cases hres : payMaintenanceRows rs day credit with
      | mk rs' rem =>
        rw [hres] at hih
        dsimp only at hih ⊢
        simp only [totalRowLeftRec]
        exact ⟨by omega, hih.2⟩

private theorem takeInterestParts_left (rows : List LedgerRow) (parts : Nat) :
    totalRowLeftRec (takeInterestParts rows parts).1 = totalRowLeftRec rows := by
  induction rows generalizing parts with
  | nil => rfl
  | cons r rs ih =>
    simp only [takeInterestParts]
    have hih := ih (parts - Nat.min parts r.interestParts)
    simp only [totalRowLeftRec, hih]

private theorem payMaintenanceRows_interestParts (rows : List LedgerRow) (day : YMD) (credit : Nat) :
    totalRowInterestPartsRec (payMaintenanceRows rows day credit).1 = totalRowInterestPartsRec rows := by
  induction rows generalizing credit with
  | nil => rfl
  | cons r rs ih =>
    simp only [payMaintenanceRows]
    split
    · dsimp only
      have hih := ih (credit - Nat.min credit r.left)
      simp only [totalRowInterestPartsRec, hih]
    · dsimp only
      have hih := ih credit
      simp only [totalRowInterestPartsRec, hih]

private theorem div_unit_sub_mul (total q : Nat) (hq : q * interestUnit ≤ total) :
    (total - q * interestUnit) / interestUnit = total / interestUnit - q := by
  have hu : 0 < interestUnit := by decide
  have h1 : total / interestUnit = ((total - q * interestUnit) + q * interestUnit) / interestUnit := by
    congr 1; omega
  rw [h1, Nat.add_mul_div_right _ _ hu]
  exact (Nat.add_sub_cancel ((total - q * interestUnit) / interestUnit) q).symm

private theorem takeInterestParts_rem_zero (rs : List LedgerRow) (p : Nat)
    (hp : p ≤ totalRowInterestPartsRec rs) :
    (takeInterestParts rs p).2 = 0 := by
  induction rs generalizing p with
  | nil =>
    simp [totalRowInterestPartsRec] at hp
    simp [takeInterestParts, hp]
  | cons r rs' ih =>
    unfold takeInterestParts
    dsimp
    simp only [totalRowInterestPartsRec] at hp
    have hsub : p - p.min r.interestParts ≤ totalRowInterestPartsRec rs' := by
      by_cases hcmp : p ≤ r.interestParts
      · have hmin : p.min r.interestParts = p := Nat.min_eq_left hcmp
        rw [hmin]; omega
      · have hmin : p.min r.interestParts = r.interestParts := Nat.min_eq_right (Nat.le_of_not_le hcmp)
        rw [hmin]; omega
    exact ih (p - p.min r.interestParts) hsub

theorem discharge_step_conservation (st : LedgerState) (day : YMD) :
    let st' := dischargeStep st day
    totalRowLeftRec st'.rows + ledgerInterestCents st' +
        st'.ordered.surcharge + st'.ordered.costs + st'.ordered.arrears + st.credit =
      totalRowLeftRec st.rows + ledgerInterestCents st +
        st.ordered.surcharge + st.ordered.costs + st.ordered.arrears + st'.credit ∧
      st'.credit ≤ st.credit := by
  unfold dischargeStep ledgerInterestCents
  dsimp
  generalize hintB : st.ordered.interest + totalRowInterestPartsRec st.rows / interestUnit = intBefore
  generalize hintP : Nat.min st.credit intBefore = intPaid
  generalize hfr : Nat.min intPaid st.ordered.interest = fromOrder
  generalize hq : intPaid - fromOrder = q
  have hIntPLeB : intPaid ≤ intBefore := by rw [← hintP]; exact Nat.min_le_right _ _
  have hIntPLeC : intPaid ≤ st.credit := by rw [← hintP]; exact Nat.min_le_left _ _
  have hFrLeP : fromOrder ≤ intPaid := by rw [← hfr]; exact Nat.min_le_left _ _
  have hFrLeO : fromOrder ≤ st.ordered.interest := by rw [← hfr]; exact Nat.min_le_right _ _
  have hqLe : q ≤ totalRowInterestPartsRec st.rows / interestUnit := by
    by_cases hcmp : intPaid ≤ st.ordered.interest
    · have hmin : intPaid.min st.ordered.interest = intPaid := Nat.min_eq_left hcmp
      have hfeq : fromOrder = intPaid := by rw [← hfr]; exact hmin
      have hq0 : q = 0 := by rw [← hq, hfeq, Nat.sub_self]
      rw [hq0]
      exact Nat.zero_le _
    · have hmin : intPaid.min st.ordered.interest = st.ordered.interest := Nat.min_eq_right (Nat.le_of_not_le hcmp)
      have hfeq : fromOrder = st.ordered.interest := by rw [← hfr]; exact hmin
      omega
  have hqBound : q * interestUnit ≤ totalRowInterestPartsRec st.rows :=
    Nat.le_trans (Nat.mul_le_mul_right _ hqLe) (Nat.div_mul_le_self _ _)
  have htp := takeParts_conservation st.rows (q * interestUnit)
  have hrem0 : (takeInterestParts st.rows (q * interestUnit)).2 = 0 :=
    takeInterestParts_rem_zero st.rows (q * interestUnit) hqBound
  have hLeft1 : totalRowLeftRec (takeInterestParts st.rows (q * interestUnit)).1 = totalRowLeftRec st.rows :=
    takeInterestParts_left st.rows (q * interestUnit)
  cases h1 : takeInterestParts st.rows (q * interestUnit) with
  | mk rows1 rem1 =>
    rw [h1] at htp hrem0 hLeft1
    dsimp at htp hrem0 hLeft1 ⊢
    have hSumRows1 : totalRowInterestPartsRec rows1 = totalRowInterestPartsRec st.rows - q * interestUnit := by
      omega
    have hDivAfter : totalRowInterestPartsRec rows1 / interestUnit = totalRowInterestPartsRec st.rows / interestUnit - q := by
      rw [hSumRows1]
      exact div_unit_sub_mul _ q hqBound
    generalize hcr1 : st.credit - intPaid = credit1
    generalize hsP : Nat.min credit1 st.ordered.surcharge = sPaid
    have hsC : sPaid ≤ credit1 := by rw [← hsP]; exact Nat.min_le_left _ _
    have hsO : sPaid ≤ st.ordered.surcharge := by rw [← hsP]; exact Nat.min_le_right _ _
    generalize hcr2 : credit1 - sPaid = credit2
    generalize hcP : Nat.min credit2 st.ordered.costs = cPaid
    have hcC : cPaid ≤ credit2 := by rw [← hcP]; exact Nat.min_le_left _ _
    have hcO : cPaid ≤ st.ordered.costs := by rw [← hcP]; exact Nat.min_le_right _ _
    generalize hcr3 : credit2 - cPaid = credit3
    have hpm := payMaintenanceRows_conservation rows1 day credit3
    have hInt2 : totalRowInterestPartsRec (payMaintenanceRows rows1 day credit3).1 = totalRowInterestPartsRec rows1 :=
      payMaintenanceRows_interestParts rows1 day credit3
    cases h2 : payMaintenanceRows rows1 day credit3 with
    | mk rows2 credit4 =>
      rw [h2] at hpm hInt2
      dsimp at hpm hInt2 ⊢
      generalize haP : Nat.min credit4 st.ordered.arrears = aPaid
      have haC : aPaid ≤ credit4 := by rw [← haP]; exact Nat.min_le_left _ _
      have haO : aPaid ≤ st.ordered.arrears := by rw [← haP]; exact Nat.min_le_right _ _
      have hLeftEq : totalRowLeftRec rows2 + (credit3 - credit4) = totalRowLeftRec st.rows := by
        rw [← hLeft1]; exact hpm.1
      have hIntEq : (st.ordered.interest - fromOrder) + (totalRowInterestPartsRec st.rows / interestUnit - q) = intBefore - intPaid := by
        omega
      have hCredSum : intPaid + sPaid + cPaid + (credit3 - credit4) + aPaid + (credit4 - aPaid) = st.credit := by
        have := hpm.2; omega
      rw [hInt2, hDivAfter]
      exact ⟨by omega, by omega⟩

theorem pre_cutoff_instalment_no_interest (r : LedgerRow) (start finish : YMD) (rates : List (YMD × Nat))
    (hNone : r.interestFrom? = none) :
    accrueRows start finish rates [r] = [r] := by
  simp [accrueRows, hNone]

private theorem totalRowLeftRec_filter_le (rows : List LedgerRow) (p : LedgerRow → Bool) :
    totalRowLeftRec (rows.filter p) ≤ totalRowLeftRec rows := by
  induction rows with
  | nil => simp [totalRowLeftRec]
  | cons r rs ih =>
    simp only [List.filter_cons]
    cases p r <;> simp [totalRowLeftRec] <;> omega

private theorem filter_filter_sublist_le (rows : List LedgerRow) (p q : LedgerRow → Bool) :
    totalRowLeftRec ((rows.filter p).filter q) ≤ totalRowLeftRec (rows.filter p) :=
  totalRowLeftRec_filter_le (rows.filter p) q

theorem surcharge_ceiling_le_maintenance_unpaid (inp : ArrearsInput) :
    (evalArrearsCore inp).surchargeCeilingCents ≤ (evalArrearsCore inp).maintenanceUnpaidCents := by
  unfold evalArrearsCore
  dsimp
  exact totalRowLeftRec_filter_le _ _

theorem later_only_ceiling_le_surcharge_ceiling (inp : ArrearsInput) :
    (evalArrearsCore inp).surchargeCeilingLaterOnlyCents ≤ (evalArrearsCore inp).surchargeCeilingCents := by
  unfold evalArrearsCore
  dsimp
  exact filter_filter_sublist_le _ _ _

theorem arrears_total_owed_decomposition (inp : ArrearsInput) :
    let r := evalArrearsCore inp
    r.totalOwedCents = r.maintenanceUnpaidCents + r.interestUnpaidCents +
      r.surchargeUnpaidCents + r.costsUnpaidCents + r.orderedArrearsUnpaidCents := by
  unfold evalArrearsCore
  rfl

private theorem totalRowInterestPartsRec_filter_le (rows : List LedgerRow) (p : LedgerRow → Bool) :
    totalRowInterestPartsRec (rows.filter p) ≤ totalRowInterestPartsRec rows := by
  induction rows with
  | nil => simp [totalRowInterestPartsRec]
  | cons r rs ih =>
    simp only [List.filter_cons]
    cases p r <;> simp [totalRowInterestPartsRec] <;> omega

theorem arrears_total_without_leave_conservation (inp : ArrearsInput) :
    let r := evalArrearsCore inp
    r.needsLeaveCents + r.totalWithoutLeaveCents = r.totalOwedCents := by
  unfold evalArrearsCore
  dsimp only
  let rates : List (YMD × Nat) := match inp.courtRatePerMillion? with
    | some cr => [({ year := 1, month := 1, day := 1 }, cr)]
    | none => judgmentRatesPerMillion
  let old : List (Nat × YMD) := computeOldRows inp.instalments inp.payments inp.courtOrders rates inp.proceedingsBegunDate
  let oldKeys : List Nat := old.map (·.1)
  let leaveMap : List (Nat × YMD) := match inp.leaveFromDate? with
    | some lf => oldKeys.map (fun k => (k, lf))
    | none => []
  let st : LedgerState := runLedger inp.instalments inp.payments inp.courtOrders rates inp.calculationDate leaveMap
  let unpaid : List LedgerRow := st.rows.filter (fun r => r.left > 0)
  let barred : List LedgerRow := match inp.leaveFromDate? with
    | some _ => []
    | none => unpaid.filter (fun r => keyInList oldKeys r.key)
  have hLe : totalRowLeftRec barred ≤ totalRowLeftRec unpaid := by
    change totalRowLeftRec (match inp.leaveFromDate? with
      | some _ => []
      | none => unpaid.filter (fun r => keyInList oldKeys r.key)) ≤ totalRowLeftRec unpaid
    cases inp.leaveFromDate? with
    | some _ => simp [totalRowLeftRec]
    | none => exact totalRowLeftRec_filter_le unpaid _
  have hIntBound : totalRowInterestPartsRec (st.rows.filter (fun r => keyInList oldKeys r.key)) ≤ totalRowInterestPartsRec st.rows :=
    totalRowInterestPartsRec_filter_le st.rows _
  have hDivBound : totalRowInterestPartsRec (st.rows.filter (fun r => keyInList oldKeys r.key)) / interestUnit ≤
      totalRowInterestPartsRec st.rows / interestUnit := Nat.div_le_div_right hIntBound
  have hBarIntLe : (if barred.isEmpty then 0 else totalRowInterestPartsRec (st.rows.filter (fun r => keyInList oldKeys r.key)) / interestUnit) ≤
      ledgerInterestCents st := by
    unfold ledgerInterestCents
    by_cases hE : barred.isEmpty = true
    · simp [hE]
    · simp [hE]; omega
  change (totalRowLeftRec barred + (if barred.isEmpty then 0 else totalRowInterestPartsRec (st.rows.filter (fun r => keyInList oldKeys r.key)) / interestUnit)) +
      ((totalRowLeftRec unpaid + ledgerInterestCents st + st.ordered.surcharge + st.ordered.costs + st.ordered.arrears) -
       (totalRowLeftRec barred + (if barred.isEmpty then 0 else totalRowInterestPartsRec (st.rows.filter (fun r => keyInList oldKeys r.key)) / interestUnit))) =
      totalRowLeftRec unpaid + ledgerInterestCents st + st.ordered.surcharge + st.ordered.costs + st.ordered.arrears
  omega

theorem arrears_schedule_coverage_step_down (lastInterestDay : YMD) (base : VerificationTier) :
    (lastInterestDay.toKey ≤ scheduleCoveredUntil.toKey →
      stepDownIfPast judgmentRateSchedule lastInterestDay base = base) ∧
    (scheduleCoveredUntil.toKey < lastInterestDay.toKey →
      stepDownIfPast judgmentRateSchedule lastInterestDay base = .tier1OfficialVectors) := by
  constructor
  · intro hLe
    exact stepDownIfPast_preserves_in_coverage judgmentRateSchedule lastInterestDay base (by intro _ h; cases h) hLe
  · intro hGt
    exact stepDownIfPast_tier1_when_outside_coverage judgmentRateSchedule lastInterestDay base (Or.inl hGt)

/-! ## Mode 2: Attachment of Income (s. 28 & Cap. 13A r. 7) -/

structure AttachmentInput where
  orderServedDate : YMD
  orderStartDate? : Option YMD
  attachedAmountCents : Cents
  incomeCents : Cents
  incomeIsWages : Bool
  section32DeductionsCents : Cents
  administrativeChargeCents : Cents
  deriving Repr, DecidableEq

structure AttachmentResult where
  complyFromDate : YMD
  payToPayeeCents : Cents
  shortfallCents : Cents
  administrativeChargeCents : Cents
  section32DeductionsCents : Cents
  incomeLeftCents : Cents
  deriving Repr, DecidableEq

def evalAttachmentCore (inp : AttachmentInput) : AttachmentResult :=
  let baseComply := addDays inp.orderServedDate attachmentComplyDays
  let comply := match inp.orderStartDate? with
    | some sd => maxYmd baseComply sd
    | none => baseComply
  let others := if inp.incomeIsWages then inp.section32DeductionsCents else 0
  let avail := inp.incomeCents - others
  let paid := Nat.min inp.attachedAmountCents avail
  let charged := Nat.min inp.administrativeChargeCents (avail - paid)
  {
    complyFromDate := comply
    payToPayeeCents := paid
    shortfallCents := inp.attachedAmountCents - paid
    administrativeChargeCents := charged
    section32DeductionsCents := others
    incomeLeftCents := avail - paid - charged
  }

theorem attachment_conservation (inp : AttachmentInput)
    (hOthers : inp.section32DeductionsCents ≤ inp.incomeCents) :
    let r := evalAttachmentCore inp
    r.payToPayeeCents + r.administrativeChargeCents + r.section32DeductionsCents + r.incomeLeftCents = inp.incomeCents := by
  unfold evalAttachmentCore Cents at *
  dsimp only
  cases hw : inp.incomeIsWages
  · simp only [Bool.false_eq_true, ↓reduceIte, Nat.sub_zero]
    have hp : Nat.min inp.attachedAmountCents inp.incomeCents ≤ inp.incomeCents := Nat.min_le_right _ _
    have hc : Nat.min inp.administrativeChargeCents (inp.incomeCents - Nat.min inp.attachedAmountCents inp.incomeCents) ≤
        inp.incomeCents - Nat.min inp.attachedAmountCents inp.incomeCents := Nat.min_le_right _ _
    omega
  · simp only [↓reduceIte]
    have hp : Nat.min inp.attachedAmountCents (inp.incomeCents - inp.section32DeductionsCents) ≤
        inp.incomeCents - inp.section32DeductionsCents := Nat.min_le_right _ _
    have hc : Nat.min inp.administrativeChargeCents ((inp.incomeCents - inp.section32DeductionsCents) -
        Nat.min inp.attachedAmountCents (inp.incomeCents - inp.section32DeductionsCents)) ≤
        (inp.incomeCents - inp.section32DeductionsCents) -
        Nat.min inp.attachedAmountCents (inp.incomeCents - inp.section32DeductionsCents) := Nat.min_le_right _ _
    omega

theorem attachment_shortfall_conservation (inp : AttachmentInput) :
    let r := evalAttachmentCore inp
    r.payToPayeeCents + r.shortfallCents = inp.attachedAmountCents := by
  unfold evalAttachmentCore Cents at *
  dsimp only
  have hp : Nat.min inp.attachedAmountCents (inp.incomeCents - if inp.incomeIsWages then inp.section32DeductionsCents else 0) ≤
      inp.attachedAmountCents := Nat.min_le_left _ _
  exact Nat.add_sub_of_le hp

theorem attachment_priority_wages_deductions (inp : AttachmentInput) :
    let r := evalAttachmentCore inp
    r.payToPayeeCents ≤ inp.incomeCents - r.section32DeductionsCents ∧
      r.administrativeChargeCents ≤ inp.incomeCents - r.section32DeductionsCents - r.payToPayeeCents := by
  unfold evalAttachmentCore Cents at *
  exact ⟨Nat.min_le_right _ _, Nat.min_le_right _ _⟩

theorem attachment_admin_charge_capped (inp : AttachmentInput)
    (hCap : inp.administrativeChargeCents ≤ maxAdminChargeCents) :
    (evalAttachmentCore inp).administrativeChargeCents ≤ maxAdminChargeCents := by
  unfold evalAttachmentCore Cents at *
  exact Nat.le_trans (Nat.min_le_left _ _) hCap

private theorem min_mono_left {a1 a2 b : Nat} (h : a1 ≤ a2) : Nat.min a1 b ≤ Nat.min a2 b := by
  by_cases h1 : a1 ≤ b <;> by_cases h2 : a2 ≤ b <;>
    simp [Nat.min_def, h1, h2] <;> omega

private theorem min_mono_right {a b1 b2 : Nat} (h : b1 ≤ b2) : Nat.min a b1 ≤ Nat.min a b2 := by
  by_cases h1 : a ≤ b1 <;> by_cases h2 : a ≤ b2 <;>
    simp [Nat.min_def, h1, h2] <;> omega

theorem attachment_pay_mono_in_attached (inp : AttachmentInput) {a1 a2 : Cents} (h : a1 ≤ a2) :
    (evalAttachmentCore { inp with attachedAmountCents := a1 }).payToPayeeCents ≤
      (evalAttachmentCore { inp with attachedAmountCents := a2 }).payToPayeeCents ∧
    (evalAttachmentCore { inp with attachedAmountCents := a1 }).shortfallCents ≤
      (evalAttachmentCore { inp with attachedAmountCents := a2 }).shortfallCents := by
  unfold evalAttachmentCore Cents at *
  dsimp only
  constructor
  · exact min_mono_left h
  · by_cases h1 : a1 ≤ inp.incomeCents - if inp.incomeIsWages then inp.section32DeductionsCents else 0 <;>
    by_cases h2 : a2 ≤ inp.incomeCents - if inp.incomeIsWages then inp.section32DeductionsCents else 0 <;>
      simp [Nat.min_def, h1, h2] <;> omega

theorem attachment_pay_antitone_in_deductions (inp : AttachmentInput) {o1 o2 : Cents} (h : o1 ≤ o2) :
    (evalAttachmentCore { inp with section32DeductionsCents := o2 }).payToPayeeCents ≤
      (evalAttachmentCore { inp with section32DeductionsCents := o1 }).payToPayeeCents := by
  unfold evalAttachmentCore Cents at *
  dsimp only
  cases inp.incomeIsWages
  · simp
  · simp only [↓reduceIte]
    exact min_mono_right (by omega)

private theorem daysInMonth_le_31 (y m : Nat) : daysInMonth y m ≤ 31 := by
  unfold daysInMonth
  split <;> try decide
  cases isLeapYear y <;> decide

private theorem toOrdinal_mono_of_toKey_le {a b : YMD}
    (hva : 1 ≤ a.year ∧ 1 ≤ a.month ∧ a.month ≤ 12 ∧ 1 ≤ a.day ∧ a.day ≤ daysInMonth a.year a.month)
    (hvb : 1 ≤ b.year ∧ 1 ≤ b.month ∧ b.month ≤ 12 ∧ 1 ≤ b.day ∧ b.day ≤ daysInMonth b.year b.month)
    (h : a.toKey ≤ b.toKey) :
    toOrdinal a ≤ toOrdinal b := by
  unfold YMD.toKey at h
  unfold toOrdinal
  have had31 : a.day ≤ 31 := Nat.le_trans hva.2.2.2.2 (daysInMonth_le_31 _ _)
  have hbd31 : b.day ≤ 31 := Nat.le_trans hvb.2.2.2.2 (daysInMonth_le_31 _ _)
  have hyle : a.year ≤ b.year := by omega
  by_cases hyeq : a.year = b.year
  · rw [hyeq]
    have hmle : a.month ≤ b.month := by omega
    by_cases hmeq : a.month = b.month
    · rw [hmeq]; omega
    · have hdm_step : ∀ y m, 1 ≤ m → m < 12 →
          daysBeforeMonth y m + daysInMonth y m ≤ daysBeforeMonth y (m + 1) := by
        intro y m hm1 hm2
        have hm : m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
                  m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 := by omega
        rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
          cases hl : isLeapYear y <;> simp [daysBeforeMonth, daysInMonth, hl] <;> omega
      have hdm_lt : ∀ y m1 m2, 1 ≤ m1 → m1 < m2 → m2 ≤ 12 →
          daysBeforeMonth y m1 + daysInMonth y m1 ≤ daysBeforeMonth y m2 := by
        intro y m1 m2 h1 hlt h2
        induction m2 with
        | zero => omega
        | succ k ih =>
          by_cases hk : m1 = k
          · subst hk; exact hdm_step y m1 h1 (by omega)
          · have hp := ih (by omega) (by omega)
            have hs := hdm_step y k (by omega) (by omega)
            omega
      have hstep := hdm_lt b.year a.month b.month hva.2.1 (by omega) hvb.2.2.1
      have hda := hva.2.2.2.2
      rw [hyeq] at hda
      omega
  · have hdy_lt : ∀ y1 y2, 1 ≤ y1 → y1 < y2 →
        daysBeforeYear y1 + (if isLeapYear y1 then 366 else 365) ≤ daysBeforeYear y2 := by
      intro y1 y2 h1 hlt
      induction y2 with
      | zero => omega
      | succ k ih =>
        by_cases hk : y1 = k
        · subst hk; rw [daysBeforeYear_succ y1 h1]; exact Nat.le_refl _
        · have hprev := ih (by omega)
          have hstep := daysBeforeYear_succ k (by omega)
          cases hl : isLeapYear k <;> simp only [hl] at hstep <;> omega
    have hdm_bound : ∀ y m, 1 ≤ m → m ≤ 12 →
        daysBeforeMonth y m + daysInMonth y m ≤ (if isLeapYear y then 366 else 365) := by
      intro y m hm1 hm2
      have hm : m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
                m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
      rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
        (cases hl : isLeapYear y <;> simp [daysBeforeMonth, daysInMonth, hl] <;> omega)
    have h1 := hdy_lt a.year b.year hva.1 (by omega)
    have h2 := hdm_bound a.year a.month hva.2.1 hva.2.2.1
    omega

private theorem addDays_valid (d : YMD) (n : Nat)
    (hy : 1 ≤ d.year) (hm1 : 1 ≤ d.month) (hm2 : d.month ≤ 12)
    (hd1 : 1 ≤ d.day) (hd2 : d.day ≤ daysInMonth d.year d.month) :
    let d' := addDays d n
    1 ≤ d'.year ∧ 1 ≤ d'.month ∧ d'.month ≤ 12 ∧ 1 ≤ d'.day ∧ d'.day ≤ daysInMonth d'.year d'.month := by
  induction n generalizing d with
  | zero => exact ⟨hy, hm1, hm2, hd1, hd2⟩
  | succ k ih =>
    have hv := addOneDay_valid d hy hm1 hm2 hd1 hd2
    dsimp at hv
    exact ih (addOneDay d) hv.1 hv.2.1 hv.2.2.1 hv.2.2.2.1 hv.2.2.2.2

theorem attachment_comply_from_ge_14_days (inp : AttachmentInput)
    (hServed : isValidCap192Ymd inp.orderServedDate = true)
    (hStart : ∀ sd, inp.orderStartDate? = some sd → isValidCap192Ymd sd = true) :
    let r := evalAttachmentCore inp
    toOrdinal inp.orderServedDate + 14 ≤ toOrdinal r.complyFromDate ∧
      (∀ sd, inp.orderStartDate? = some sd → toOrdinal sd ≤ toOrdinal r.complyFromDate) := by
  unfold isValidCap192Ymd at hServed
  simp only [decide_eq_true_eq] at hServed
  have hBaseOrd := toOrdinal_addDays inp.orderServedDate attachmentComplyDays
    (by omega) hServed.2.2.1 hServed.2.2.2.1 hServed.2.2.2.2.1 hServed.2.2.2.2.2
  have hBaseValid := addDays_valid inp.orderServedDate attachmentComplyDays
    (by omega) hServed.2.2.1 hServed.2.2.2.1 hServed.2.2.2.2.1 hServed.2.2.2.2.2
  unfold evalAttachmentCore attachmentComplyDays at hBaseOrd hBaseValid ⊢
  dsimp at hBaseOrd hBaseValid ⊢
  cases hs : inp.orderStartDate? with
  | none =>
    simp [hBaseOrd]
  | some sd =>
    have hsd := hStart sd hs
    unfold isValidCap192Ymd at hsd
    simp only [decide_eq_true_eq] at hsd
    have hsdV : 1 ≤ sd.year ∧ 1 ≤ sd.month ∧ sd.month ≤ 12 ∧ 1 ≤ sd.day ∧ sd.day ≤ daysInMonth sd.year sd.month :=
      ⟨by omega, hsd.2.2.1, hsd.2.2.2.1, hsd.2.2.2.2.1, hsd.2.2.2.2.2⟩
    unfold maxYmd
    dsimp
    by_cases hle : (addDays inp.orderServedDate 14).toKey ≤ sd.toKey
    · simp only [hle, ↓reduceIte]
      have hmo := toOrdinal_mono_of_toKey_le hBaseValid hsdV hle
      constructor
      · omega
      · intro sd' heq; cases heq; exact Nat.le_refl _
    · simp only [hle, ↓reduceIte]
      have hmo := toOrdinal_mono_of_toKey_le hsdV hBaseValid (by omega)
      constructor
      · omega
      · intro sd' heq; cases heq; exact hmo

/-! ## Mode 3: Cap. 13A Attachment Deadlines -/

inductive DeadlineEvent where
  | verificationOrderMade
  | verificationOrderButNotIncomeSource
  | attachmentOrderReceivedButNotIncomeSource
  | incomeSourceCeased
  | applicationServedOnPayer
  | payerIncomeIncreased
  | payerLeftIncomeSource
  | payerEntitledToNewIncome
  deriving Repr, DecidableEq

def DeadlineEvent.toSlug : DeadlineEvent → String
  | .verificationOrderMade => "verification_order_made"
  | .verificationOrderButNotIncomeSource => "verification_order_but_not_income_source"
  | .attachmentOrderReceivedButNotIncomeSource => "attachment_order_received_but_not_income_source"
  | .incomeSourceCeased => "income_source_ceased"
  | .applicationServedOnPayer => "application_served_on_payer"
  | .payerIncomeIncreased => "payer_income_increased"
  | .payerLeftIncomeSource => "payer_left_income_source"
  | .payerEntitledToNewIncome => "payer_entitled_to_new_income"

def parseDeadlineEvent (s : String) : Option DeadlineEvent :=
  match s with
  | "verification_order_made" => some .verificationOrderMade
  | "verification_order_but_not_income_source" => some .verificationOrderButNotIncomeSource
  | "attachment_order_received_but_not_income_source" => some .attachmentOrderReceivedButNotIncomeSource
  | "income_source_ceased" => some .incomeSourceCeased
  | "application_served_on_payer" => some .applicationServedOnPayer
  | "payer_income_increased" => some .payerIncomeIncreased
  | "payer_left_income_source" => some .payerLeftIncomeSource
  | "payer_entitled_to_new_income" => some .payerEntitledToNewIncome
  | _ => none

def deadlineDays : DeadlineEvent → Nat
  | .verificationOrderMade => 14
  | .verificationOrderButNotIncomeSource => 7
  | .attachmentOrderReceivedButNotIncomeSource => 7
  | .incomeSourceCeased => 7
  | .applicationServedOnPayer => 14
  | .payerIncomeIncreased => 7
  | .payerLeftIncomeSource => 21
  | .payerEntitledToNewIncome => 21

def deadlineRule : DeadlineEvent → String
  | .verificationOrderMade => "5(2)(a)"
  | .verificationOrderButNotIncomeSource => "5(2)(b)"
  | .attachmentOrderReceivedButNotIncomeSource => "7(4)"
  | .incomeSourceCeased => "7(4)"
  | .applicationServedOnPayer => "4(1)"
  | .payerIncomeIncreased => "8(3)"
  | .payerLeftIncomeSource => "8(4) and (6)"
  | .payerEntitledToNewIncome => "8(5) and (6)"

def deadlineWho : DeadlineEvent → String
  | .verificationOrderMade => "income source"
  | .verificationOrderButNotIncomeSource => "person named as income source"
  | .attachmentOrderReceivedButNotIncomeSource => "person named as income source"
  | .incomeSourceCeased => "income source"
  | .applicationServedOnPayer => "payer"
  | .payerIncomeIncreased => "payer"
  | .payerLeftIncomeSource => "payer"
  | .payerEntitledToNewIncome => "payer"

def deadlineAction : DeadlineEvent → String
  | .verificationOrderMade => "file the signed statement of verification"
  | .verificationOrderButNotIncomeSource => "notify the court (Form 5)"
  | .attachmentOrderReceivedButNotIncomeSource => "notify the court and the specified payee (Form 5)"
  | .incomeSourceCeased => "notify the court and the specified payee (Form 5)"
  | .applicationServedOnPayer => "file a statement of means, then serve a copy on the designated payee at once"
  | .payerIncomeIncreased => "notify the payee in writing of the increase or the new income source, if the amount attached is less than the maintenance ordered"
  | .payerLeftIncomeSource => "notify the court and the payee in writing. With a new income source, name it, and apply for a new attachment order or say why not. Without one, state that there is no income that can be attached"
  | .payerEntitledToNewIncome => "notify the court and the payee in writing, and apply for a new attachment order or say why not"

def isCourtWithin7Days : DeadlineEvent → Bool
  | .verificationOrderButNotIncomeSource => true
  | .attachmentOrderReceivedButNotIncomeSource => true
  | .incomeSourceCeased => true
  | _ => false

structure DeadlineResult where
  event : DeadlineEvent
  days : Nat
  lastDate : YMD
  deriving Repr, DecidableEq

def evalDeadlineCore (event : DeadlineEvent) (eventDate : YMD) : DeadlineResult :=
  let d := deadlineDays event
  { event := event, days := d, lastDate := addDays eventDate d }

theorem deadline_days_bounds (e : DeadlineEvent) :
    deadlineDays e = 7 ∨ deadlineDays e = 14 ∨ deadlineDays e = 21 := by
  cases e <;> decide

theorem deadline_court_7day_iff (e : DeadlineEvent) :
    isCourtWithin7Days e = true ↔
      (e = .verificationOrderButNotIncomeSource ∨
       e = .attachmentOrderReceivedButNotIncomeSource ∨
       e = .incomeSourceCeased) ∧ deadlineDays e = 7 := by
  cases e <;> decide

theorem deadline_last_date_exact_offset (e : DeadlineEvent) (d : YMD)
    (hValid : isValidCap192Ymd d = true) :
    toOrdinal (evalDeadlineCore e d).lastDate = toOrdinal d + deadlineDays e := by
  unfold isValidCap192Ymd at hValid
  simp only [decide_eq_true_eq] at hValid
  exact toOrdinal_addDays d (deadlineDays e) (by omega) hValid.2.2.1 hValid.2.2.2.1 hValid.2.2.2.2.1 hValid.2.2.2.2.2

/-! ## Mode 4: Child Orders Past Age 18 (s. 10 & Cap. 410 s. 5(2)) -/

structure ChildOrderInput where
  birthDate : YMD
  orderDate : YMD
  educationOrTraining : Bool
  specialCircumstances : Bool
  deriving Repr, DecidableEq

structure ChildOrderResult where
  turns18On : YMD
  under18OnOrderDate : Bool
  orderPossible : Bool
  canRunPast18 : Bool
  grounds : List String
  deriving Repr, DecidableEq

def evalChildOrderCore (inp : ChildOrderInput) : ChildOrderResult :=
  let turns18 := addYearsWithLeap inp.birthDate childAgeYears 3 1
  let under18 := ymdLt inp.orderDate turns18
  let g1 := if inp.educationOrTraining then ["education_or_training"] else []
  let g2 := if inp.specialCircumstances then ["special_circumstances"] else []
  let grounds := g1 ++ g2
  let past18 := !grounds.isEmpty
  {
    turns18On := turns18
    under18OnOrderDate := under18
    orderPossible := under18 || past18
    canRunPast18 := past18
    grounds := grounds
  }

theorem child_order_turns18_valid_and_leap_day (d : YMD)
    (_hd : isValidCap192Ymd d = true)
    (hLeap : d.month = 2 ∧ d.day = 29 ∧ isLeapYear (d.year + childAgeYears) = false) :
    let t := addYearsWithLeap d childAgeYears 3 1
    t.year = d.year + 18 ∧ t.month = 3 ∧ t.day = 1 ∧
      1 ≤ t.month ∧ t.month ≤ 12 ∧ 1 ≤ t.day ∧ t.day ≤ daysInMonth t.year t.month := by
  unfold childAgeYears at hLeap ⊢
  unfold addYearsWithLeap
  rcases hLeap with ⟨hm, hday, hnl⟩
  simp [hm, hday, hnl, daysInMonth]

theorem child_order_possible_iff (inp : ChildOrderInput) :
    let r := evalChildOrderCore inp
    r.orderPossible = true ↔
      (inp.orderDate.toKey < r.turns18On.toKey ∨
       inp.educationOrTraining = true ∨
       inp.specialCircumstances = true) := by
  cases inp with
  | mk bd od edu spec =>
    unfold evalChildOrderCore ymdLt
    cases edu <;> cases spec <;> simp [decide_eq_true_eq]

theorem child_order_past18_iff_ground (inp : ChildOrderInput) :
    (evalChildOrderCore inp).canRunPast18 = true ↔
      (inp.educationOrTraining = true ∨ inp.specialCircumstances = true) := by
  cases inp with
  | mk bd od edu spec =>
    cases edu <;> cases spec <;> simp [evalChildOrderCore]

theorem child_order_grounds_monotone (bd od : YMD) (e1 e2 s1 s2 : Bool)
    (he : e1 = true → e2 = true) (hs : s1 = true → s2 = true) :
    (evalChildOrderCore { birthDate := bd, orderDate := od, educationOrTraining := e1, specialCircumstances := s1 }).orderPossible = true →
    (evalChildOrderCore { birthDate := bd, orderDate := od, educationOrTraining := e2, specialCircumstances := s2 }).orderPossible = true := by
  cases e1 <;> cases e2 <;> cases s1 <;> cases s2 <;>
    simp_all [evalChildOrderCore]

/-! ## Strict CLI Parsing & JSON Serialization -/

private def parseNatStrict (label s : String) (hi : Nat) : Except String Nat :=
  match String.toNat? s with
  | some n =>
    if n ≤ hi then .ok n
    else .error s!"{label} must be <= {hi}."
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseFlagStrict (label s : String) : Except String Bool :=
  match s with
  | "1" | "true" => .ok true
  | "0" | "false" => .ok false
  | _ => .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if d.toISO != s then
      .error s!"Invalid canonical YYYY-MM-DD date for {label}: {s}"
    else if d.toKey ≤ lastAllowedDate.toKey then .ok d
    else .error s!"{label} must be no later than 2099-12-31."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseInstalments (s : String) (endDate : YMD) : Except String (List InstalmentInput) := do
  if s == "-" then return []
  let parts := s.splitOn ","
  if parts.length > maxRows then .error s!"instalments must have at most {maxRows} rows."
  let mut out : List InstalmentInput := []
  for row in parts do
    match row.splitOn ":" with
    | [dStr, cStr] =>
      let d ← parseIsoStrict "due_date" dStr
      if d.toKey > endDate.toKey then .error s!"due_date in instalments is after calculation_date: {d.toISO}."
      let c ← parseNatStrict "amount_cents" cStr maxCents
      out := out ++ [{ dueDate := d, amountCents := c }]
    | _ => .error s!"Invalid instalment row: {row}"
  return out

private def parsePayments (s : String) (endDate : YMD) : Except String (List PaymentInput) := do
  if s == "-" then return []
  let parts := s.splitOn ","
  if parts.length > maxRows then .error s!"payments must have at most {maxRows} rows."
  let mut out : List PaymentInput := []
  for row in parts do
    match row.splitOn ":" with
    | [dStr, cStr] =>
      let d ← parseIsoStrict "paid_date" dStr
      if d.toKey > endDate.toKey then .error s!"paid_date in payments is after calculation_date: {d.toISO}."
      let c ← parseNatStrict "amount_cents" cStr maxCents
      out := out ++ [{ paidDate := d, amountCents := c }]
    | _ => .error s!"Invalid payment row: {row}"
  return out

private def parseOrders (s : String) (endDate : YMD) : Except String (List CourtOrderInput) := do
  if s == "-" then return []
  let parts := s.splitOn ","
  if parts.length > maxRows then .error s!"court_orders must have at most {maxRows} rows."
  let mut out : List CourtOrderInput := []
  for row in parts do
    match row.splitOn ":" with
    | [kStr, dStr, cStr] =>
      let k ← match parseOrderKind kStr with
        | some v => .ok v
        | none => .error s!"Unsupported court order kind: {kStr}"
      let d ← parseIsoStrict "payable_date" dStr
      if d.toKey > endDate.toKey then .error s!"payable_date in court_orders is after calculation_date: {d.toISO}."
      let c ← parseNatStrict "amount_cents" cStr maxCents
      out := out ++ [{ kind := k, payableDate := d, amountCents := c }]
    | _ => .error s!"Invalid court_order row: {row}"
  return out

private def encodeUnpaid (u : UnpaidInstalmentView) : String :=
  jObj [
    ("due_date", jStr u.dueDate.toISO),
    ("unpaid_cents", jNat u.unpaidCents),
    ("over_12_months", jBool u.over12Months)
  ]

private def encodeApplied (a : AppliedPayment) : String :=
  jObj [
    ("date", jStr a.day.toISO),
    ("interest_cents", jNat a.interestCents),
    ("surcharge_cents", jNat a.surchargeCents),
    ("costs_cents", jNat a.costsCents),
    ("maintenance_cents", jNat a.maintenanceCents),
    ("ordered_arrears_cents", jNat a.orderedArrearsCents)
  ]

private def evalArrearsCli (args : List String) : Except String String := do
  match args with
  | [calcStr, instStr, payStr, ordStr, rateStr, begunStr, leaveStr] =>
    let endDate ← parseIsoStrict "calculation_date" calcStr
    if endDate.toKey < interestFromDate.toKey then
      .error "calculation_date must be on or after 2005-05-01."
    let instalments ← parseInstalments instStr endDate
    let payments ← parsePayments payStr endDate
    let orders ← parseOrders ordStr endDate
    if instalments.isEmpty && orders.isEmpty then
      .error "Supply instalments. They can be empty only if court_orders covers everything that is owed."
    let begun ← if begunStr == "-" then .ok endDate else parseIsoStrict "proceedings_begun_date" begunStr
    if begun.toKey > endDate.toKey then
      .error "proceedings_begun_date is after calculation_date."
    let courtRate? ← if rateStr == "-" then .ok none else do
      let cr ← parseNatStrict "court_rate_per_million" rateStr maxRatePerMillion
      .ok (some cr)
    let leaveFrom? ← if leaveStr == "-" then .ok none else do
      let lf ← parseIsoStrict "leave_from_date" leaveStr
      .ok (some lf)
    let rates := match courtRate? with
      | some cr => [({ year := 1, month := 1, day := 1 }, cr)]
      | none => judgmentRatesPerMillion
    match leaveFrom? with
    | some lf =>
      if lf.toKey > endDate.toKey then
        .error "leave_from_date is after calculation_date."
      let old := computeOldRows instalments payments orders rates begun
      if old.isEmpty then
        .error "leave_from_date has no effect: no unpaid instalment had been due for more than 12 months."
    | none => pure ()
    let r := evalArrearsCore {
      calculationDate := endDate
      instalments := instalments
      payments := payments
      courtOrders := orders
      courtRatePerMillion? := courtRate?
      proceedingsBegunDate := begun
      leaveFromDate? := leaveFrom?
    }
    let tierTheorems := if r.verificationTier == .tier3Lean4Proved then arrearsLeanTheorems else []
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("mode", jStr "arrears"),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (tierTheorems.map jStr))
    ]
    let scopeField :=
      if r.notes.isEmpty then []
      else [("verification_scope_note", jStr (String.intercalate " " r.notes))]
    let midFields : List (String × String) := [
      ("rule_id", jStr "cap192.maintenance_arrears"),
      ("section", jStr "12, 28AA and 28AB"),
      ("calculation_date", jStr r.calculationDate.toISO),
      ("interest_rate_basis", jStr (if r.usesJudgmentRate then "judgment_rate" else "court_order")),
      ("maintenance_unpaid_cents", jNat r.maintenanceUnpaidCents),
      ("interest_unpaid_cents", jNat r.interestUnpaidCents),
      ("surcharge_unpaid_cents", jNat r.surchargeUnpaidCents),
      ("costs_unpaid_cents", jNat r.costsUnpaidCents),
      ("ordered_arrears_unpaid_cents", jNat r.orderedArrearsUnpaidCents),
      ("total_owed_cents", jNat r.totalOwedCents),
      ("credit_cents", jNat r.creditCents),
      ("leave", jStr r.leaveStatus),
      ("needs_leave_cents", jNat r.needsLeaveCents),
      ("needs_leave_interest_cents", jNat r.needsLeaveInterestCents),
      ("total_without_leave_cents", jNat r.totalWithoutLeaveCents),
      ("surcharge_ceiling_cents", jNat r.surchargeCeilingCents)
    ]
    let laterField :=
      if r.surchargeCeilingLaterOnlyCents != r.surchargeCeilingCents then
        [("surcharge_ceiling_later_arrears_only_cents", jNat r.surchargeCeilingLaterOnlyCents)]
      else []
    let tailFields : List (String × String) := [
      ("unpaid_instalments", jArr (r.unpaidInstalments.map encodeUnpaid)),
      ("payments_applied", jArr (r.paymentsApplied.map encodeApplied))
    ]
    let covFields :=
      if r.usesJudgmentRate then
        [("schedule_covered_until", jStr scheduleCoveredUntil.toISO), ("schedule_coverage_complete", jBool r.scheduleCovered)]
      else []
    return jObj (baseFields ++ scopeField ++ midFields ++ laterField ++ tailFields ++ covFields)
  | _ => .error "Usage: hk-rules cap192-maintenance arrears <calc_date> <instalments|-> <payments|-> <orders|-> <court_rate|-> <begun|-> <leave_from|->"

private def evalAttachmentCli (args : List String) : Except String String := do
  match args with
  | [servedStr, startStr, attachedStr, incomeStr, isWagesStr, s32Str, chargeStr] =>
    let served ← parseIsoStrict "order_served_date" servedStr
    let start? ← if startStr == "-" then .ok none else do
      let sd ← parseIsoStrict "order_start_date" startStr
      .ok (some sd)
    let attached ← parseNatStrict "attached_amount_cents" attachedStr maxCents
    let income ← parseNatStrict "income_cents" incomeStr maxCents
    let isWages ← parseFlagStrict "income_is_wages" isWagesStr
    if isWages != (s32Str != "-") then
      .error "Supply section_32_deductions_cents exactly if the income is wages."
    let others ← if s32Str == "-" then .ok 0 else parseNatStrict "section_32_deductions_cents" s32Str maxCents
    if others > income then
      .error "section_32_deductions_cents cannot exceed the wages."
    let charge ← if chargeStr == "-" then .ok 0 else parseNatStrict "administrative_charge_cents" chargeStr maxAdminChargeCents
    let r := evalAttachmentCore {
      orderServedDate := served
      orderStartDate? := start?
      attachedAmountCents := attached
      incomeCents := income
      incomeIsWages := isWages
      section32DeductionsCents := others
      administrativeChargeCents := charge
    }
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "attachment"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (attachmentLeanTheorems.map jStr)),
      ("rule_id", jStr "cap192.attachment_of_income"),
      ("section", jStr "28 and Cap. 13A r. 7"),
      ("comply_from_date", jStr r.complyFromDate.toISO),
      ("pay_to_payee_cents", jNat r.payToPayeeCents),
      ("shortfall_cents", jNat r.shortfallCents),
      ("administrative_charge_cents", jNat r.administrativeChargeCents),
      ("section_32_deductions_cents", jNat r.section32DeductionsCents),
      ("income_left_cents", jNat r.incomeLeftCents)
    ]
  | _ => .error "Usage: hk-rules cap192-maintenance attachment <served_date> <start_date|-> <attached> <income> <is_wages> <s32|-> <charge|->"

private def evalDeadlineCli (args : List String) : Except String String := do
  match args with
  | [eventStr, dateStr] =>
    let event ← match parseDeadlineEvent eventStr with
      | some e => .ok e
      | none => .error s!"Unsupported deadline event: {eventStr}"
    let day ← parseIsoStrict "event_date" dateStr
    let r := evalDeadlineCore event day
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "deadline"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (deadlineLeanTheorems.map jStr)),
      ("rule_id", jStr "cap13a.attachment_deadline"),
      ("section", jStr s!"Cap. 13A r. {deadlineRule event}"),
      ("event", jStr event.toSlug),
      ("who", jStr (deadlineWho event)),
      ("action", jStr (deadlineAction event)),
      ("days", jNat r.days),
      ("last_date", jStr r.lastDate.toISO)
    ]
  | _ => .error "Usage: hk-rules cap192-maintenance deadline <event> <event_date>"

private def evalChildOrderCli (args : List String) : Except String String := do
  match args with
  | [birthStr, orderStr, eduStr, specStr] =>
    let bd ← parseIsoStrict "birth_date" birthStr
    let od ← parseIsoStrict "order_date" orderStr
    if bd.toKey > od.toKey then
      .error "birth_date is after order_date."
    let edu ← parseFlagStrict "education_or_training" eduStr
    let spec ← parseFlagStrict "special_circumstances" specStr
    let r := evalChildOrderCore {
      birthDate := bd
      orderDate := od
      educationOrTraining := edu
      specialCircumstances := spec
    }
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "child_order"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (childOrderLeanTheorems.map jStr)),
      ("rule_id", jStr "cap192.child_order_term"),
      ("section", jStr "10"),
      ("turns_18_on", jStr r.turns18On.toISO),
      ("under_18_on_order_date", jBool r.under18OnOrderDate),
      ("order_possible", jBool r.orderPossible),
      ("can_run_past_18", jBool r.canRunPast18),
      ("grounds", jArr (r.grounds.map jStr))
    ]
  | _ => .error "Usage: hk-rules cap192-maintenance child_order <birth_date> <order_date> <edu> <special>"

def evalMaintenanceCli (args : List String) : Except String String :=
  match args with
  | "arrears" :: rest => evalArrearsCli rest
  | "attachment" :: rest => evalAttachmentCli rest
  | "deadline" :: rest => evalDeadlineCli rest
  | "child_order" :: rest => evalChildOrderCli rest
  | _ => .error "Usage: hk-rules cap192-maintenance <arrears|attachment|deadline|child_order> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runMaintenanceCli (args : List String) : IO UInt32 :=
  runCli (evalMaintenanceCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap192-maintenance", runMaintenanceCli)
]

end HKRules.Rules.Cap192.MaintenanceEnforcement
