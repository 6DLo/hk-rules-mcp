/-
  HKRules.Rules.IRD.ProvisionalSurcharge
  Clean-room formalization of Hong Kong Cap. 112 provisional tax and late tax:
  - Holdover of provisional salaries/profits/property tax (ss. 63E, 63J, 63O):
    90% reduction cliff (exact integer ceiling), cessation comparisons,
    later-of (28 days before due date) and (14 days after notice date rolled over
    Sundays / public holidays / severe weather days under Cap. 1 s. 71(1)(b)),
    Commissioner extension power limited to higher_deductions, and holiday-coverage
    honest Tier 1 step-down.
  - Late tax surcharges (s. 71(1), (5), (5A)):
    up to 5% on tax in default (missed first instalment accelerates the second),
    plus up to 10% after 6 calendar months on the combined unpaid balance
    (including the first surcharge), exact payment conservation.
  - Additional tax ceilings (s. 82A):
    3x vs 1x statutory multiples, effective-date routing of sub-provisions,
    reasonable excuse / prosecution / reasonable efforts bars, and indeterminate
    liability when some sub-provision was not yet in force.

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.IRD.ProvisionalSurcharge

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum isBlockedDay rolloverDayNum rollover_some_iff_next_eligible_within_fuel)

/-! ## Statutory Constants -/

def holdoverFromDate : YMD := { year := 2025, month := 2, day := 28 }
def surchargeFromDate : YMD := { year := 2012, month := 2, day := 9 }
def lastAllowedDate : YMD := { year := 2099, month := 12, day := 31 }

def daysBeforeDueDate : Nat := 28
def daysAfterNoticeDate : Nat := 14
def reducedIncomeBelowPercent : Nat := 90
def firstSurchargeMaxPercent : Nat := 5
def furtherSurchargeMaxPercent : Nat := 10
def furtherAfterMonths : Nat := 6

def maxCents : Cents := 1000000000000000
def maxWeatherDates : Nat := 60
def maxPayments : Nat := 60
def rolloverFuel : Nat := 366

def ruleIdHoldover : String := "cap112.holdover"
def ruleIdSurcharge : String := "cap112.surcharge"
def ruleIdAdditionalTax : String := "cap112.additional_tax"

/-! ## Exported Theorem Lists -/

def holdoverLeanTheorems : List String := [
  "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_ceil_div_100_iff",
  "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_compare_monotone_current",
  "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_compare_strict_at_threshold",
  "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_deadline_ge_both_limits",
  "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_after_notice_ge_day14_and_unblocked",
  "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_extendable_iff_higher_deductions",
  "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_holiday_coverage_stepdown_honesty"
]

def surchargeLeanTheorems : List String := [
  "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_paid_up_to_monotone",
  "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_first_cap_exact",
  "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_further_cap_exact",
  "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_missed_first_puts_total_in_default",
  "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_missed_second_only_defaults_remainder",
  "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_balance_overpaid_conservation",
  "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_unpaid_after_6m_equiv"
]

def additionalTaxLeanTheorems : List String := [
  "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_multiple_is_one_or_three",
  "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_ceiling_bounds",
  "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_barred_zero_ceiling",
  "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_unbarred_ceiling_exact",
  "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_provisions_partition",
  "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_monotone_in_tax"
]

/-! ## Shared Arithmetic & Calendar Helpers -/

/-- Ceiling of `n / 100` using exact integer division. -/
def ceilDiv100 (n : Nat) : Nat :=
  (n + 99) / 100

/-- Add `months` calendar months, clamping the day of month to the target month's length. -/
def addMonths (d : YMD) (months : Nat) : YMD :=
  let index := d.year * 12 + (d.month - 1) + months
  let year := index / 12
  let month := index % 12 + 1
  { year := year, month := month, day := min d.day (daysInMonth year month) }

/-- Subtract `days` calendar days from `d` via day-number arithmetic. -/
def subDays (d : YMD) (days : Nat) : YMD :=
  fromDayNum (toDayNum d - days)

private def distinctSortedNats (xs : List Nat) : List Nat :=
  let dedup := xs.foldl (fun acc x => if acc.contains x then acc else x :: acc) []
  dedup.mergeSort (fun a b => decide (a ≤ b))

/-! ## Mode 1: Holdover (`cap112.holdover`) -/

inductive TaxType where
  | salaries
  | profits
  | property
  deriving Repr, DecidableEq

def TaxType.toSlug : TaxType → String
  | .salaries => "salaries"
  | .profits => "profits"
  | .property => "property"

def TaxType.sectionNum : TaxType → String
  | .salaries => "63E"
  | .profits => "63J"
  | .property => "63O"

def TaxType.figureCompared : TaxType → String
  | .salaries => "net chargeable income"
  | .profits => "assessable profits"
  | .property => "assessable value"

def parseTaxType : String → Option TaxType
  | "salaries" => some .salaries
  | "profits" => some .profits
  | "property" => some .property
  | _ => none

inductive Ground where
  | reducedIncome
  | newAllowance
  | higherDeductions
  | lossBroughtForward
  | ceased
  | personalAssessment
  | objection
  deriving Repr, DecidableEq

def Ground.toSlug : Ground → String
  | .reducedIncome => "reduced_income"
  | .newAllowance => "new_allowance"
  | .higherDeductions => "higher_deductions"
  | .lossBroughtForward => "loss_brought_forward"
  | .ceased => "ceased"
  | .personalAssessment => "personal_assessment"
  | .objection => "objection"

def parseGround : String → Option Ground
  | "reduced_income" => some .reducedIncome
  | "new_allowance" => some .newAllowance
  | "higher_deductions" => some .higherDeductions
  | "loss_brought_forward" => some .lossBroughtForward
  | "ceased" => some .ceased
  | "personal_assessment" => some .personalAssessment
  | "objection" => some .objection
  | _ => none

def groundParagraph : Ground → TaxType → Option String
  | .reducedIncome, .salaries => some "(b)"
  | .reducedIncome, .profits => some "(a)"
  | .reducedIncome, .property => some "(a)"
  | .newAllowance, .salaries => some "(a)"
  | .higherDeductions, .salaries => some "(ba)-(bh)"
  | .higherDeductions, .profits => some "(ab)"
  | .lossBroughtForward, .profits => some "(b)"
  | .ceased, .salaries => some "(c)"
  | .ceased, .profits => some "(c)"
  | .ceased, .property => some "(b)"
  | .personalAssessment, .profits => some "(d)"
  | .personalAssessment, .property => some "(c)"
  | .objection, .salaries => some "(d)"
  | .objection, .profits => some "(e)"
  | .objection, .property => some "(d)"
  | _, _ => none

def groundCompares (g : Ground) (t : TaxType) : Bool :=
  g == .reducedIncome || (g == .ceased && t != .salaries)

structure ComparisonRow where
  comparedWith : String
  baseCents : Nat
  mustBeBelowCents : Nat
  isBelow : Bool
  deriving Repr, DecidableEq

def compareRow (comparedWith : String) (current base percent : Nat) : ComparisonRow :=
  {
    comparedWith := comparedWith
    baseCents := base
    mustBeBelowCents := ceilDiv100 (base * percent)
    isBelow := decide (current * 100 < base * percent)
  }

structure InstalmentRow where
  instalment : Nat
  dueDate : YMD
  limitFromDueDate : YMD
  lastDayToApply : YMD
  inTime : Option Bool
  deriving Repr, DecidableEq

def buildInstalmentRow (num : Nat) (due afterNotice : YMD) (applied? : Option YMD) : InstalmentRow :=
  let beforeDue := subDays due daysBeforeDueDate
  let last := if toDayNum beforeDue ≥ toDayNum afterNotice then beforeDue else afterNotice
  let inTime? := applied?.map (fun a => decide (toDayNum a ≤ toDayNum last))
  {
    instalment := num
    dueDate := due
    limitFromDueDate := beforeDue
    lastDayToApply := last
    inTime := inTime?
  }

def tierForHolidayCoverage (complete : Bool) : VerificationTier :=
  if complete then .tier3Lean4Proved else .tier1OfficialVectors

structure HoldoverInput where
  taxType : TaxType
  ground : Ground
  paragraph : String
  noticeDate : YMD
  dueDate : YMD
  secondDueDate? : Option YMD
  applicationDate? : Option YMD
  currentYearCents? : Option Nat
  priorYearCents? : Option Nat
  estimatedSumCents? : Option Nat
  weatherProvided : Bool
  severeWeatherDates : List YMD
  deriving Repr, DecidableEq

structure HoldoverResult where
  sectionStr : String
  taxType : TaxType
  ground : Ground
  figureCompared? : Option String
  groundMet? : Option Bool
  comparisons : List ComparisonRow
  noticeDate : YMD
  limitFromNoticeDate : YMD
  instalments : List InstalmentRow
  timeMayBeExtended : Bool
  holidayCoverageYears : List Nat
  holidayCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalHoldoverCore (inp : HoldoverInput) (holidayDays coverageYears : List Nat) :
    Except String HoldoverResult := do
  let percent := if inp.ground == .reducedIncome then reducedIncomeBelowPercent else 100
  let compares := groundCompares inp.ground inp.taxType
  let rows : List ComparisonRow :=
    if compares then
      match inp.currentYearCents? with
      | none => []
      | some cur =>
        (match inp.priorYearCents? with
          | some p => [compareRow "preceding_year" cur p percent]
          | none => []) ++
        (match inp.estimatedSumCents? with
          | some e => [compareRow "estimated_sum" cur e percent]
          | none => [])
    else []
  let met? : Option Bool :=
    if compares then some (rows.any (fun r => r.isBelow)) else none
  let weatherDays := inp.severeWeatherDates.map toDayNum
  let fourteenthDay := toDayNum inp.noticeDate + daysAfterNoticeDate
  let fourteenth := fromDayNum fourteenthDay
  let (afterNoticeDay, _) ← match rolloverDayNum holidayDays weatherDays rolloverFuel fourteenthDay with
    | some pair => .ok pair
    | none => .error "Holiday/weather rollover exceeded fuel limit."
  let afterNotice := fromDayNum afterNoticeDay
  let inst1 := buildInstalmentRow 1 inp.dueDate afterNotice inp.applicationDate?
  let insts :=
    match inp.secondDueDate? with
    | some d2 => [inst1, buildInstalmentRow 2 d2 afterNotice inp.applicationDate?]
    | none => [inst1]
  let dueBefore := toDayNum inp.dueDate - daysBeforeDueDate
  let assumesNoWarning := !inp.weatherProvided && decide (dueBefore ≤ afterNoticeDay + 7)
  let baseYears := [fourteenth.year, afterNotice.year] ++ insts.map (fun r => r.lastDayToApply.year)
  let yearsChecked :=
    if assumesNoWarning then baseYears ++ [(fromDayNum (afterNoticeDay + 1)).year]
    else baseYears
  let sortedCov := distinctSortedNats coverageYears
  let complete := yearsChecked.all (fun y => sortedCov.contains y)
  .ok {
    sectionStr := s!"{inp.taxType.sectionNum}(1) and (2){inp.paragraph}"
    taxType := inp.taxType
    ground := inp.ground
    figureCompared? := if compares then some inp.taxType.figureCompared else none
    groundMet? := met?
    comparisons := rows
    noticeDate := inp.noticeDate
    limitFromNoticeDate := afterNotice
    instalments := insts
    timeMayBeExtended := inp.ground == .higherDeductions
    holidayCoverageYears := sortedCov
    holidayCoverageComplete := complete
    verificationTier := tierForHolidayCoverage complete
  }

/-! ## Mode 2: Surcharge (`cap112.surcharge`) -/

structure Payment where
  date : YMD
  amountCents : Nat
  deriving Repr, DecidableEq

def paidUpTo (payments : List Payment) (untilDay : Nat) : Nat :=
  match payments with
  | [] => 0
  | p :: rest =>
    (if toDayNum p.date ≤ untilDay then p.amountCents else 0) + paidUpTo rest untilDay

inductive SurchargeStatus where
  | paidLate
  | inDefault
  | inDefaultOver6Months
  | upToDate
  | paidInTime
  deriving Repr, DecidableEq

def SurchargeStatus.toSlug : SurchargeStatus → String
  | .paidLate => "paid_late"
  | .inDefault => "in_default"
  | .inDefaultOver6Months => "in_default_over_6_months"
  | .upToDate => "up_to_date"
  | .paidInTime => "paid_in_time"

structure SurchargeInput where
  dueDate : YMD
  amountDueCents : Nat
  asOfDate : YMD
  secondDueDate? : Option YMD
  secondAmountCents? : Option Nat
  payments : List Payment
  deriving Repr, DecidableEq

structure SurchargeResult where
  asOfDate : YMD
  status : SurchargeStatus
  totalTaxCents : Nat
  paidCents : Nat
  inDefaultFromDueDate? : Option YMD
  taxInDefaultCents : Nat
  firstSurchargeMaxCents : Nat
  sixMonthsEnd? : Option YMD
  unpaidAfter6MonthsCents : Nat
  furtherSurchargeMaxCents : Nat
  totalSurchargeMaxCents : Nat
  balanceMaxCents : Nat
  overpaidCents : Nat
  nextDueDate? : Option YMD
  nextDueCents : Nat
  furtherSurchargeIfStillUnpaidCents : Nat
  deriving Repr, DecidableEq

private def findMissedStep (payments : List Payment) (asOfDay : Nat) :
    List (YMD × Nat) → Option YMD
  | [] => none
  | (day, needed) :: rest =>
    if toDayNum day < asOfDay && paidUpTo payments (toDayNum day) < needed then
      some day
    else
      findMissedStep payments asOfDay rest

private def findPendingStep (payments : List Payment) (asOfDay : Nat) :
    List (YMD × Nat) → Option (YMD × Nat)
  | [] => none
  | (day, needed) :: rest =>
    let pNow := paidUpTo payments asOfDay
    if asOfDay ≤ toDayNum day && pNow < needed then
      some (day, needed - pNow)
    else
      findPendingStep payments asOfDay rest

def evalSurchargeCore (inp : SurchargeInput) : SurchargeResult :=
  let total := inp.amountDueCents + inp.secondAmountCents?.getD 0
  let asOfDay := toDayNum inp.asOfDate
  let paidNow := paidUpTo inp.payments asOfDay
  let steps : List (YMD × Nat) :=
    match inp.secondDueDate? with
    | some d2 => [(inp.dueDate, inp.amountDueCents), (d2, total)]
    | none => [(inp.dueDate, inp.amountDueCents)]
  let missed? := findMissedStep inp.payments asOfDay steps
  let pending? := findPendingStep inp.payments asOfDay steps
  let (defaultCents, firstCents, ends?, unpaidThen, furtherCents) :=
    match missed? with
    | none => (0, 0, none, 0, 0)
    | some m =>
      let mDay := toDayNum m
      let paidM := paidUpTo inp.payments mDay
      let defC := total - paidM
      let fC := (defC * firstSurchargeMaxPercent) / 100
      let ends := addMonths m furtherAfterMonths
      let endsDay := toDayNum ends
      if endsDay < asOfDay then
        let paidEnds := paidUpTo inp.payments endsDay
        let unp := (defC + fC) - (paidEnds - paidM)
        let fur := (unp * furtherSurchargeMaxPercent) / 100
        (defC, fC, some ends, unp, fur)
      else
        (defC, fC, some ends, 0, 0)
  let totalSurcharge := firstCents + furtherCents
  let owedTotal := total + totalSurcharge
  let balance := owedTotal - paidNow
  let overpaid := paidNow - owedTotal
  let status : SurchargeStatus :=
    match missed?, ends? with
    | some _, some ends =>
      if paidNow ≥ total then .paidLate
      else if asOfDay ≤ toDayNum ends then .inDefault
      else .inDefaultOver6Months
    | _, _ =>
      if owedTotal > paidNow then .upToDate else .paidInTime
  let forecast :=
    match missed?, ends? with
    | some _, some ends => if asOfDay ≤ toDayNum ends then balance else 0
    | _, _ => 0
  let (nextDue?, nextAmt) :=
    match missed?, pending? with
    | none, some (d, a) => (some d, a)
    | _, _ => (none, 0)
  {
    asOfDate := inp.asOfDate
    status := status
    totalTaxCents := total
    paidCents := paidNow
    inDefaultFromDueDate? := missed?
    taxInDefaultCents := defaultCents
    firstSurchargeMaxCents := firstCents
    sixMonthsEnd? := ends?
    unpaidAfter6MonthsCents := unpaidThen
    furtherSurchargeMaxCents := furtherCents
    totalSurchargeMaxCents := totalSurcharge
    balanceMaxCents := balance
    overpaidCents := overpaid
    nextDueDate? := nextDue?
    nextDueCents := nextAmt
    furtherSurchargeIfStillUnpaidCents := (forecast * furtherSurchargeMaxPercent) / 100
  }

/-! ## Mode 3: Additional Tax (`cap112.additional_tax`) -/

inductive Breach where
  | incorrectReturnOrInformation
  | refundNotNotified
  | returnNotFiledInTime
  | chargeabilityNotNotified
  | foreignTaxChangeNotNotified
  | mutualAgreementInformation
  | transferPricingAdjustment
  | correspondingReliefOrAdvancePricing
  | section15jOrSchedules17fc17fd
  | topUpTaxReturn
  deriving Repr, DecidableEq

def Breach.toSlug : Breach → String
  | .incorrectReturnOrInformation => "incorrect_return_or_information"
  | .refundNotNotified => "refund_not_notified"
  | .returnNotFiledInTime => "return_not_filed_in_time"
  | .chargeabilityNotNotified => "chargeability_not_notified"
  | .foreignTaxChangeNotNotified => "foreign_tax_change_not_notified"
  | .mutualAgreementInformation => "mutual_agreement_information"
  | .transferPricingAdjustment => "transfer_pricing_adjustment"
  | .correspondingReliefOrAdvancePricing => "corresponding_relief_or_advance_pricing"
  | .section15jOrSchedules17fc17fd => "section_15j_or_schedules_17fc_17fd"
  | .topUpTaxReturn => "top_up_tax_return"

def Breach.sectionStr : Breach → String
  | .incorrectReturnOrInformation => "82A(1)(a)-(c)"
  | .refundNotNotified => "82A(1)(ca)-(cd)"
  | .returnNotFiledInTime => "82A(1)(d)"
  | .chargeabilityNotNotified => "82A(1)(e)"
  | .foreignTaxChangeNotNotified => "82A(1A)"
  | .mutualAgreementInformation => "82A(1B)"
  | .transferPricingAdjustment => "82A(1D) and (1F)"
  | .correspondingReliefOrAdvancePricing => "82A(1H)"
  | .section15jOrSchedules17fc17fd => "82A(1I)-(1K)"
  | .topUpTaxReturn => "82A(1L)"

def Breach.maxMultiple : Breach → Nat
  | .foreignTaxChangeNotNotified => 1
  | .transferPricingAdjustment => 1
  | .correspondingReliefOrAdvancePricing => 1
  | _ => 3

def Breach.inForceFrom : Breach → List (String × YMD)
  | .incorrectReturnOrInformation => [("82A(1)(a)-(c)", { year := 2010, month := 3, day := 12 })]
  | .refundNotNotified => [
      ("82A(1)(ca) VHIS premiums", { year := 2019, month := 4, day := 1 }),
      ("82A(1)(cb) annuity premiums", { year := 2019, month := 4, day := 1 }),
      ("82A(1)(cc) rent for 2024/25 or later", { year := 2024, month := 5, day := 31 }),
      ("82A(1)(cd) assisted reproduction costs", { year := 2025, month := 2, day := 28 })
    ]
  | .returnNotFiledInTime => [("82A(1)(d)", { year := 2010, month := 3, day := 12 })]
  | .chargeabilityNotNotified => [("82A(1)(e)", { year := 2010, month := 3, day := 12 })]
  | .foreignTaxChangeNotNotified => [("82A(1A)", { year := 2018, month := 7, day := 13 })]
  | .mutualAgreementInformation => [("82A(1B)", { year := 2018, month := 7, day := 13 })]
  | .transferPricingAdjustment => [
      ("82A(1D) and (1F) for s. 50AAF(5)", { year := 2018, month := 7, day := 13 }),
      ("82A(1D) and (1F) for s. 50AAK(9)", { year := 2019, month := 4, day := 1 })
    ]
  | .correspondingReliefOrAdvancePricing => [("82A(1H)", { year := 2018, month := 7, day := 13 })]
  | .section15jOrSchedules17fc17fd => [
      ("82A(1I) s. 15J", { year := 2023, month := 1, day := 1 }),
      ("82A(1J) Sch. 17FC", { year := 2023, month := 1, day := 1 }),
      ("82A(1K) Sch. 17FD", { year := 2024, month := 7, day := 5 })
    ]
  | .topUpTaxReturn => [("82A(1L)", { year := 2025, month := 6, day := 6 })]

def Breach.earliestDate (b : Breach) : YMD :=
  match b.inForceFrom with
  | [] => { year := 2010, month := 3, day := 12 }
  | (_, d) :: rest => rest.foldl (fun acc (_, x) => if x.toKey < acc.toKey then x else acc) d

def parseBreach : String → Option Breach
  | "incorrect_return_or_information" => some .incorrectReturnOrInformation
  | "refund_not_notified" => some .refundNotNotified
  | "return_not_filed_in_time" => some .returnNotFiledInTime
  | "chargeability_not_notified" => some .chargeabilityNotNotified
  | "foreign_tax_change_not_notified" => some .foreignTaxChangeNotNotified
  | "mutual_agreement_information" => some .mutualAgreementInformation
  | "transfer_pricing_adjustment" => some .transferPricingAdjustment
  | "corresponding_relief_or_advance_pricing" => some .correspondingReliefOrAdvancePricing
  | "section_15j_or_schedules_17fc_17fd" => some .section15jOrSchedules17fc17fd
  | "top_up_tax_return" => some .topUpTaxReturn
  | _ => none

def firstBarredReason (reasonableExcuse prosecuted reasonableEfforts : Bool) : Option String :=
  if reasonableExcuse then some "reasonable_excuse"
  else if prosecuted then some "prosecuted"
  else if reasonableEfforts then some "reasonable_efforts"
  else none

def provisionsInForceAt (starts : List (String × YMD)) (day : YMD) : List (String × YMD) :=
  starts.filter (fun (_, start) => decide (start.toKey ≤ day.toKey))

def provisionsLaterAt (starts : List (String × YMD)) (day : YMD) : List (String × YMD) :=
  starts.filter (fun (_, start) => decide (day.toKey < start.toKey))

structure AdditionalTaxInput where
  breach : Breach
  underchargedTaxCents : Nat
  breachDate? : Option YMD
  reasonableExcuse : Bool
  prosecuted : Bool
  reasonableEfforts : Bool
  deriving Repr, DecidableEq

structure AdditionalTaxResult where
  sectionStr : String
  breach : Breach
  breachDate? : Option YMD
  provisionsInForce : List String
  hasLaterProvisions : Bool
  liable? : Option Bool
  notLiableBecause? : Option String
  underchargedTaxCents : Nat
  maxMultiple : Nat
  additionalTaxMaxCents : Nat
  taxAndAdditionalTaxMaxCents : Nat
  deriving Repr, DecidableEq

def evalAdditionalTaxCore (inp : AdditionalTaxInput) : AdditionalTaxResult :=
  let barred? := firstBarredReason inp.reasonableExcuse inp.prosecuted inp.reasonableEfforts
  let multiple := inp.breach.maxMultiple
  let ceiling := if barred?.isSome then 0 else inp.underchargedTaxCents * multiple
  let (covered, laterEmpty) :=
    match inp.breachDate? with
    | none => ([], true)
    | some day =>
      let cov := provisionsInForceAt inp.breach.inForceFrom day
      let lat := provisionsLaterAt inp.breach.inForceFrom day
      (cov.map Prod.fst, lat.isEmpty)
  let unsure := !laterEmpty && barred?.isNone
  let liable? : Option Bool := if unsure then none else some barred?.isNone
  {
    sectionStr := inp.breach.sectionStr
    breach := inp.breach
    breachDate? := inp.breachDate?
    provisionsInForce := covered
    hasLaterProvisions := !laterEmpty
    liable? := liable?
    notLiableBecause? := barred?
    underchargedTaxCents := inp.underchargedTaxCents
    maxMultiple := multiple
    additionalTaxMaxCents := ceiling
    taxAndAdditionalTaxMaxCents := inp.underchargedTaxCents + ceiling
  }

/-! ## Constructive Kernel Theorems -/

/-- Exact integer ceiling test for strict `"below"` comparison:
    `current < ceilDiv100 (base * percent) ↔ current * 100 < base * percent`. -/
theorem holdover_ceil_div_100_iff (current base percent : Nat) :
    current < ceilDiv100 (base * percent) ↔ current * 100 < base * percent := by
  unfold ceilDiv100
  omega

/-- Lowering `current` never turns a passing holdover comparison into a failing one. -/
theorem holdover_compare_monotone_current (label : String) (c₁ c₂ base percent : Nat)
    (hLe : c₁ ≤ c₂) (hPass : (compareRow label c₂ base percent).isBelow = true) :
    (compareRow label c₁ base percent).isBelow = true := by
  unfold compareRow at hPass ⊢
  simp only [decide_eq_true_eq] at hPass ⊢
  have hMul : c₁ * 100 ≤ c₂ * 100 := Nat.mul_le_mul_right 100 hLe
  omega

/-- For the 90% holdover test on a positive base divisible by 100, exact 90% fails
    while one cent below passes. -/
theorem holdover_compare_strict_at_threshold (label : String) (k : Nat) (hk : 0 < k) :
    let base := k * 100
    let threshold := k * 90
    (compareRow label threshold base 90).isBelow = false ∧
      (compareRow label (threshold - 1) base 90).isBelow = true ∧
      (compareRow label threshold base 90).mustBeBelowCents = threshold := by
  unfold compareRow ceilDiv100
  simp only [decide_eq_false_iff_not, decide_eq_true_eq]
  refine ⟨?_, ?_, ?_⟩
  · omega
  · omega
  · omega

/-- The holdover filing deadline is the exact maximum of (due date - 28 days) and
    the rolled-over 14th day after the notice date. -/
theorem holdover_deadline_ge_both_limits (num : Nat) (due afterNotice : YMD) (applied? : Option YMD) :
    let row := buildInstalmentRow num due afterNotice applied?
    toDayNum row.limitFromDueDate ≤ toDayNum row.lastDayToApply ∧
      toDayNum afterNotice ≤ toDayNum row.lastDayToApply ∧
      toDayNum row.lastDayToApply = max (toDayNum row.limitFromDueDate) (toDayNum afterNotice) := by
  unfold buildInstalmentRow
  dsimp only
  split
  · rename_i hGe
    have hGeNat : toDayNum afterNotice ≤ toDayNum (subDays due daysBeforeDueDate) := hGe
    exact ⟨Nat.le_refl _, hGeNat, (Nat.max_eq_left hGeNat).symm⟩
  · rename_i hNotGe
    have hLeNat : toDayNum (subDays due daysBeforeDueDate) ≤ toDayNum afterNotice := by omega
    exact ⟨hLeNat, Nat.le_refl _, (Nat.max_eq_right hLeNat).symm⟩

/-- When forward rollover succeeds from `toDayNum notice + 14`, the resulting notice-based
    deadline is at least day 14, is not blocked (Sunday/holiday/severe weather), and every
    day skipped strictly before it is blocked. -/
theorem holdover_after_notice_ge_day14_and_unblocked
    (notice : YMD) (holDays weatherDays : List Nat) (fuel eff steps : Nat)
    (hRoll : rolloverDayNum holDays weatherDays fuel (toDayNum notice + daysAfterNoticeDate) = some (eff, steps)) :
    toDayNum notice + daysAfterNoticeDate ≤ eff ∧
      isBlockedDay holDays weatherDays eff = false ∧
      ∀ k, k < steps → isBlockedDay holDays weatherDays (toDayNum notice + daysAfterNoticeDate + k) = true := by
  have ⟨hEff, _, hUnb, hPrev⟩ :=
    (rollover_some_iff_next_eligible_within_fuel
      holDays weatherDays fuel (toDayNum notice + daysAfterNoticeDate) eff steps).mp hRoll
  refine ⟨?_, hUnb, hPrev⟩
  omega

/-- Only `higher_deductions` gives the Commissioner power to extend the holdover deadline. -/
theorem holdover_extendable_iff_higher_deductions
    (inp : HoldoverInput) (holidayDays coverageYears : List Nat) (res : HoldoverResult)
    (hEval : evalHoldoverCore inp holidayDays coverageYears = .ok res) :
    res.timeMayBeExtended = true ↔ inp.ground = .higherDeductions := by
  unfold evalHoldoverCore at hEval
  simp only [Bind.bind, Except.bind] at hEval
  cases hRoll : rolloverDayNum holidayDays (inp.severeWeatherDates.map toDayNum) rolloverFuel
      (toDayNum inp.noticeDate + daysAfterNoticeDate) with
  | none =>
    simp [hRoll] at hEval
  | some pair =>
    simp only [hRoll, Except.ok.injEq] at hEval
    subst hEval
    simp

/-- Honest Tier step-down for holiday coverage: Tier 3 iff coverage is complete, else Tier 1. -/
theorem holdover_holiday_coverage_stepdown_honesty (complete : Bool) :
    (tierForHolidayCoverage complete = .tier1OfficialVectors ↔ complete = false) ∧
      (tierForHolidayCoverage complete = .tier3Lean4Proved ↔ complete = true) := by
  cases complete <;> simp [tierForHolidayCoverage]

/-- Cumulative payments up to a date are monotonically non-decreasing in date order. -/
theorem surcharge_paid_up_to_monotone (payments : List Payment) (d₁ d₂ : Nat) (hLe : d₁ ≤ d₂) :
    paidUpTo payments d₁ ≤ paidUpTo payments d₂ := by
  induction payments with
  | nil => simp [paidUpTo]
  | cons p rest ih =>
    simp only [paidUpTo]
    by_cases h1 : toDayNum p.date ≤ d₁
    · have h2 : toDayNum p.date ≤ d₂ := Nat.le_trans h1 hLe
      simp only [h1, h2, ↓reduceIte]
      omega
    · simp only [h1, ↓reduceIte, Nat.zero_add]
      by_cases h2 : toDayNum p.date ≤ d₂
      · simp only [h2, ↓reduceIte]; omega
      · simp only [h2, ↓reduceIte]; omega

/-- First surcharge is exact integer floor of 5% of `taxInDefaultCents`, never exceeding 5%. -/
theorem surcharge_first_cap_exact (inp : SurchargeInput) :
    let r := evalSurchargeCore inp
    r.firstSurchargeMaxCents = (r.taxInDefaultCents * firstSurchargeMaxPercent) / 100 ∧
      r.firstSurchargeMaxCents * 100 ≤ r.taxInDefaultCents * firstSurchargeMaxPercent := by
  unfold evalSurchargeCore
  dsimp only
  cases hMiss : findMissedStep inp.payments (toDayNum inp.asOfDate)
      (match inp.secondDueDate? with
       | some d2 => [(inp.dueDate, inp.amountDueCents), (d2, inp.amountDueCents + inp.secondAmountCents?.getD 0)]
       | none => [(inp.dueDate, inp.amountDueCents)]) with
  | none =>
    simp
  | some m =>
    dsimp only
    split <;> exact ⟨rfl, Nat.div_mul_le_self _ 100⟩

/-- Further surcharge is exact integer floor of 10% of `unpaidAfter6MonthsCents`, and is zero
    whenever there is no default or 6 calendar months have not yet expired. -/
theorem surcharge_further_cap_exact (inp : SurchargeInput) :
    let r := evalSurchargeCore inp
    r.furtherSurchargeMaxCents = (r.unpaidAfter6MonthsCents * furtherSurchargeMaxPercent) / 100 ∧
      (match r.sixMonthsEnd? with
       | none => r.furtherSurchargeMaxCents = 0
       | some ends => toDayNum inp.asOfDate ≤ toDayNum ends → r.furtherSurchargeMaxCents = 0) := by
  unfold evalSurchargeCore
  dsimp only
  cases hMiss : findMissedStep inp.payments (toDayNum inp.asOfDate)
      (match inp.secondDueDate? with
       | some d2 => [(inp.dueDate, inp.amountDueCents), (d2, inp.amountDueCents + inp.secondAmountCents?.getD 0)]
       | none => [(inp.dueDate, inp.amountDueCents)]) with
  | none =>
    simp
  | some m =>
    dsimp only
    split
    · rename_i hAfter
      refine ⟨rfl, ?_⟩
      intro hLe
      omega
    · exact ⟨rfl, fun _ => rfl⟩

/-- Missing the first instalment puts the entire unpaid tax balance (including any second instalment)
    into default from `dueDate`. -/
theorem surcharge_missed_first_puts_total_in_default (inp : SurchargeInput)
    (hPast : toDayNum inp.dueDate < toDayNum inp.asOfDate)
    (hShort : paidUpTo inp.payments (toDayNum inp.dueDate) < inp.amountDueCents) :
    let r := evalSurchargeCore inp
    r.inDefaultFromDueDate? = some inp.dueDate ∧
      r.taxInDefaultCents = r.totalTaxCents - paidUpTo inp.payments (toDayNum inp.dueDate) := by
  unfold evalSurchargeCore
  dsimp only
  have hMiss :
      findMissedStep inp.payments (toDayNum inp.asOfDate)
        (match inp.secondDueDate? with
         | some d2 => [(inp.dueDate, inp.amountDueCents), (d2, inp.amountDueCents + inp.secondAmountCents?.getD 0)]
         | none => [(inp.dueDate, inp.amountDueCents)]) = some inp.dueDate := by
    cases inp.secondDueDate? <;> simp [findMissedStep, hPast, hShort]
  rw [hMiss]
  dsimp only
  split <;> exact ⟨rfl, rfl⟩

/-- When the first instalment is paid on time and the second instalment is missed, only the
    remaining balance after payments up to `secondDueDate` is put into default from `secondDueDate`. -/
theorem surcharge_missed_second_only_defaults_remainder (inp : SurchargeInput) (d2 : YMD)
    (hHas2 : inp.secondDueDate? = some d2)
    (hFirstPaid : inp.amountDueCents ≤ paidUpTo inp.payments (toDayNum inp.dueDate))
    (hPast2 : toDayNum d2 < toDayNum inp.asOfDate)
    (hShort2 : paidUpTo inp.payments (toDayNum d2) < inp.amountDueCents + inp.secondAmountCents?.getD 0) :
    let r := evalSurchargeCore inp
    r.inDefaultFromDueDate? = some d2 ∧
      r.taxInDefaultCents = r.totalTaxCents - paidUpTo inp.payments (toDayNum d2) := by
  unfold evalSurchargeCore
  simp only [hHas2]
  have hNotFirst : ¬ (toDayNum inp.dueDate < toDayNum inp.asOfDate ∧
      paidUpTo inp.payments (toDayNum inp.dueDate) < inp.amountDueCents) := by omega
  have hMiss :
      findMissedStep inp.payments (toDayNum inp.asOfDate)
        [(inp.dueDate, inp.amountDueCents), (d2, inp.amountDueCents + inp.secondAmountCents?.getD 0)] =
      some d2 := by
    unfold findMissedStep
    have h1 : (decide (toDayNum inp.dueDate < toDayNum inp.asOfDate) &&
        decide (paidUpTo inp.payments (toDayNum inp.dueDate) < inp.amountDueCents)) = false := by
      simp only [Bool.and_eq_false_iff, decide_eq_false_iff_not]
      omega
    simp only [h1, Bool.false_eq_true, ↓reduceIte]
    unfold findMissedStep
    simp [hPast2, hShort2]
  rw [hMiss]
  dsimp only
  split <;> exact ⟨rfl, rfl⟩

/-- Exact ledger conservation: `balance + paid = totalTax + totalSurcharge + overpaid`,
    and at most one of `balance` and `overpaid` is positive. -/
theorem surcharge_balance_overpaid_conservation (inp : SurchargeInput) :
    let r := evalSurchargeCore inp
    r.balanceMaxCents + r.paidCents = r.totalTaxCents + r.totalSurchargeMaxCents + r.overpaidCents ∧
      (r.balanceMaxCents = 0 ∨ r.overpaidCents = 0) := by
  unfold evalSurchargeCore
  dsimp only
  omega

/-- Given `hLe : toDayNum m ≤ toDayNum ends`, `hPaidMLtTotal : paidUpTo inp.payments (toDayNum m) ≤ total`,
    and `hAfter : toDayNum ends < toDayNum inp.asOfDate`, cumulative monotonicity of payments implies
    `default + first - (paid(ends) - paid(m)) = total + first - paid(ends)` in `Nat`. -/
theorem surcharge_unpaid_after_6m_equiv (inp : SurchargeInput) (m ends : YMD)
    (hMiss : (evalSurchargeCore inp).inDefaultFromDueDate? = some m)
    (hEnds : (evalSurchargeCore inp).sixMonthsEnd? = some ends)
    (hLe : toDayNum m ≤ toDayNum ends)
    (hPaidMLtTotal : paidUpTo inp.payments (toDayNum m) ≤ inp.amountDueCents + inp.secondAmountCents?.getD 0)
    (hAfter : toDayNum ends < toDayNum inp.asOfDate) :
    (evalSurchargeCore inp).unpaidAfter6MonthsCents =
      ((evalSurchargeCore inp).totalTaxCents + (evalSurchargeCore inp).firstSurchargeMaxCents) -
        paidUpTo inp.payments (toDayNum ends) := by
  have hPaidMono : paidUpTo inp.payments (toDayNum m) ≤ paidUpTo inp.payments (toDayNum ends) :=
    surcharge_paid_up_to_monotone inp.payments (toDayNum m) (toDayNum ends) hLe
  unfold evalSurchargeCore at hMiss hEnds ⊢
  dsimp only at hMiss hEnds ⊢
  cases hM : findMissedStep inp.payments (toDayNum inp.asOfDate)
      (match inp.secondDueDate? with
       | some d2 => [(inp.dueDate, inp.amountDueCents), (d2, inp.amountDueCents + inp.secondAmountCents?.getD 0)]
       | none => [(inp.dueDate, inp.amountDueCents)]) with
  | none =>
    simp [hM] at hMiss
  | some m0 =>
    simp only [hM, Option.some.injEq] at hMiss
    subst hMiss
    simp only [hM] at hEnds ⊢
    split at hEnds
    · simp only [Option.some.injEq] at hEnds
      subst hEnds
      simp only [hAfter, ↓reduceIte]
      omega
    · simp only [Option.some.injEq] at hEnds
      subst hEnds
      omega

/-- Every s. 82A breach has maximum multiple `1` or `3`, with `1` strictly on the three
    1x subsections (`82A(1A)`, `82A(1D)/(1F)`, `82A(1H)`). -/
theorem additional_tax_multiple_is_one_or_three (b : Breach) :
    (b.maxMultiple = 1 ∨ b.maxMultiple = 3) ∧
      (b.maxMultiple = 1 ↔
        b = .foreignTaxChangeNotNotified ∨
        b = .transferPricingAdjustment ∨
        b = .correspondingReliefOrAdvancePricing) := by
  cases b <;> decide

/-- Additional tax ceiling never exceeds `undercharged * maxMultiple`, and total liability
    is the exact sum of the tax undercharged and the additional tax ceiling. -/
theorem additional_tax_ceiling_bounds (inp : AdditionalTaxInput) :
    let r := evalAdditionalTaxCore inp
    r.additionalTaxMaxCents ≤ r.underchargedTaxCents * r.maxMultiple ∧
      r.taxAndAdditionalTaxMaxCents = r.underchargedTaxCents + r.additionalTaxMaxCents := by
  unfold evalAdditionalTaxCore
  dsimp only
  cases (firstBarredReason inp.reasonableExcuse inp.prosecuted inp.reasonableEfforts).isSome <;> simp

/-- When any statutory bar applies (`reasonable_excuse`, `prosecuted`, or `reasonable_efforts`),
    `liable` is `some false`, the additional tax ceiling is `0`, and total equals the tax itself. -/
theorem additional_tax_barred_zero_ceiling (inp : AdditionalTaxInput)
    (hBar : (firstBarredReason inp.reasonableExcuse inp.prosecuted inp.reasonableEfforts).isSome = true) :
    let r := evalAdditionalTaxCore inp
    r.liable? = some false ∧
      r.notLiableBecause?.isSome = true ∧
      r.additionalTaxMaxCents = 0 ∧
      r.taxAndAdditionalTaxMaxCents = r.underchargedTaxCents := by
  unfold evalAdditionalTaxCore
  dsimp only
  cases hB : firstBarredReason inp.reasonableExcuse inp.prosecuted inp.reasonableEfforts with
  | none =>
    simp [hB] at hBar
  | some reason =>
    simp

/-- When no statutory bar applies, the ceiling equals `undercharged * maxMultiple`, and `liable`
    is `none` (indeterminate) iff `breachDate` precedes at least one sub-provision start date. -/
theorem additional_tax_unbarred_ceiling_exact (inp : AdditionalTaxInput)
    (hNoBar : firstBarredReason inp.reasonableExcuse inp.prosecuted inp.reasonableEfforts = none) :
    let r := evalAdditionalTaxCore inp
    r.additionalTaxMaxCents = r.underchargedTaxCents * r.maxMultiple ∧
      (r.liable? = none ↔ r.hasLaterProvisions = true) ∧
      (r.liable? = some true ↔ r.hasLaterProvisions = false) := by
  unfold evalAdditionalTaxCore
  simp only [hNoBar, Option.isSome_none, Option.isNone_none, Bool.false_eq_true, ↓reduceIte,
    Bool.and_true]
  cases hLat : (match inp.breachDate? with
    | none => ([], true)
    | some day =>
      ((provisionsInForceAt inp.breach.inForceFrom day).map Prod.fst,
       (provisionsLaterAt inp.breach.inForceFrom day).isEmpty)).2 <;> simp

private theorem filter_partition_length {α : Type} (p : α → Bool) (xs : List α) :
    (xs.filter p).length + (xs.filter (fun x => !p x)).length = xs.length := by
  induction xs with
  | nil => rfl
  | cons x rest ih =>
    cases h : p x <;> simp [List.filter, h] <;> omega

/-- At any `breachDate`, `provisionsInForceAt` and `provisionsLaterAt` partition the breach's
    sub-provisions cleanly with zero overlap and zero loss. -/
theorem additional_tax_provisions_partition (starts : List (String × YMD)) (day : YMD) :
    (∀ entry ∈ provisionsInForceAt starts day, entry.2.toKey ≤ day.toKey) ∧
      (∀ entry ∈ provisionsLaterAt starts day, day.toKey < entry.2.toKey) ∧
      (provisionsInForceAt starts day).length + (provisionsLaterAt starts day).length = starts.length := by
  unfold provisionsInForceAt provisionsLaterAt
  refine ⟨?_, ?_, ?_⟩
  · intro entry hMem
    have hPred := (List.mem_filter.mp hMem).2
    exact of_decide_eq_true hPred
  · intro entry hMem
    have hPred := (List.mem_filter.mp hMem).2
    exact of_decide_eq_true hPred
  · have hEq :
        starts.filter (fun (_, start) => decide (day.toKey < start.toKey)) =
        starts.filter (fun entry => !(decide (entry.2.toKey ≤ day.toKey))) := by
      apply List.filter_congr
      intro entry _
      by_cases h : entry.2.toKey ≤ day.toKey
      · have hNot : ¬ day.toKey < entry.2.toKey := by omega
        simp [h, hNot]
      · have hLt : day.toKey < entry.2.toKey := by omega
        simp [h, hLt]
    rw [hEq]
    exact filter_partition_length (fun entry => decide (entry.2.toKey ≤ day.toKey)) starts

/-- For fixed breach, date, and bar flags, additional tax ceiling is monotone in undercharged tax. -/
theorem additional_tax_monotone_in_tax (inp : AdditionalTaxInput) (t₁ t₂ : Nat) (hLe : t₁ ≤ t₂) :
    (evalAdditionalTaxCore { inp with underchargedTaxCents := t₁ }).additionalTaxMaxCents ≤
      (evalAdditionalTaxCore { inp with underchargedTaxCents := t₂ }).additionalTaxMaxCents := by
  unfold evalAdditionalTaxCore
  dsimp only
  cases (firstBarredReason inp.reasonableExcuse inp.prosecuted inp.reasonableEfforts).isSome
  · simp only [Bool.false_eq_true, ↓reduceIte]
    exact Nat.mul_le_mul_right inp.breach.maxMultiple hLe
  · simp

/-! ## Strict CLI Input Parsers -/

private def jNull : String := "null"

private def jOpt (f : α → String) : Option α → String
  | some v => f v
  | none => jNull

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if s.isEmpty || !s.all Char.isDigit || (s.length > 1 && s.startsWith "0") then
    .error s!"Invalid integer for {field}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{field} out of range [{lo}, {hi}]: {n}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseIsoStrict (field s : String) (earliest? : Option YMD := none) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then
      .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else if d.toKey > lastAllowedDate.toKey then
      .error s!"{field} must be no later than {lastAllowedDate.toISO}."
    else
      match earliest? with
      | some lo =>
        if d.toKey < lo.toKey then
          .error s!"{field} must be on or after {lo.toISO}."
        else .ok d
      | none => .ok d

private def parseOptIsoStrict (field s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseIsoStrict field s
    .ok (some d)

private def parseOptNatBounded (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else do
    let n ← parseNatBounded field s lo hi
    .ok (some n)

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseOptBoolStrict (field s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none
  else do
    let b ← parseBoolStrict field s
    .ok (some b)

private def parseDateCsvStrict (field s : String) : Except String (List YMD) := do
  if s == "-" then return []
  if s.isEmpty then throw s!"Invalid date CSV for {field}."
  (s.splitOn ",").mapM (fun tok => parseIsoStrict field tok)

private def parseYearCsvStrict (field s : String) : Except String (List Nat) := do
  if s == "-" then return []
  if s.isEmpty then throw s!"Invalid year CSV for {field}."
  (s.splitOn ",").mapM (fun tok => parseNatBounded field tok 1900 2100)

private def parsePaymentPairs : Nat → List String → Except String (List Payment)
  | 0, [] => .ok []
  | 0, _ => .error "Too many payment arguments."
  | _ + 1, [] | _ + 1, [_] => .error "Each payment requires date and amount_cents."
  | k + 1, dStr :: aStr :: rest => do
    let day ← parseIsoStrict "payments.date" dStr
    let amt ← parseNatBounded "payments.amount_cents" aStr 1 maxCents
    let tail ← parsePaymentPairs k rest
    .ok ({ date := day, amountCents := amt } :: tail)

/-! ## JSON Encoding -/

private def encodeComparisonRow (r : ComparisonRow) : String :=
  jObj [
    ("compared_with", jStr r.comparedWith),
    ("base_cents", jNat r.baseCents),
    ("must_be_below_cents", jNat r.mustBeBelowCents),
    ("is_below", jBool r.isBelow)
  ]

private def encodeInstalmentRow (r : InstalmentRow) : String :=
  jObj [
    ("instalment", jNat r.instalment),
    ("due_date", jStr r.dueDate.toISO),
    ("limit_from_due_date", jStr r.limitFromDueDate.toISO),
    ("last_day_to_apply", jStr r.lastDayToApply.toISO),
    ("in_time", jOpt jBool r.inTime)
  ]

private def encodeHoldoverResult (r : HoldoverResult) : String :=
  let thms := if r.verificationTier == .tier3Lean4Proved then holdoverLeanTheorems else []
  jObj [
    ("ok", jBool true),
    ("mode", jStr "holdover"),
    ("verification_tier", jStr r.verificationTier.toSlug),
    ("lean_theorems", jArr (thms.map jStr)),
    ("rule_id", jStr ruleIdHoldover),
    ("section", jStr r.sectionStr),
    ("tax_type", jStr r.taxType.toSlug),
    ("ground", jStr r.ground.toSlug),
    ("figure_compared", jOpt jStr r.figureCompared?),
    ("ground_met", jOpt jBool r.groundMet?),
    ("comparisons", jArr (r.comparisons.map encodeComparisonRow)),
    ("notice_date", jStr r.noticeDate.toISO),
    ("limit_from_notice_date", jStr r.limitFromNoticeDate.toISO),
    ("instalments", jArr (r.instalments.map encodeInstalmentRow)),
    ("time_may_be_extended", jBool r.timeMayBeExtended),
    ("holiday_coverage_years", jArr (r.holidayCoverageYears.map jNat)),
    ("holiday_coverage_complete", jBool r.holidayCoverageComplete)
  ]

private def encodeSurchargeResult (r : SurchargeResult) : String :=
  jObj [
    ("ok", jBool true),
    ("mode", jStr "surcharge"),
    ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
    ("lean_theorems", jArr (surchargeLeanTheorems.map jStr)),
    ("rule_id", jStr ruleIdSurcharge),
    ("section", jStr "71(1), (5) and (5A)"),
    ("as_of_date", jStr r.asOfDate.toISO),
    ("status", jStr r.status.toSlug),
    ("total_tax_cents", jNat r.totalTaxCents),
    ("paid_cents", jNat r.paidCents),
    ("in_default_from_due_date", jOpt (fun d => jStr d.toISO) r.inDefaultFromDueDate?),
    ("tax_in_default_cents", jNat r.taxInDefaultCents),
    ("first_surcharge_max_cents", jNat r.firstSurchargeMaxCents),
    ("six_months_end", jOpt (fun d => jStr d.toISO) r.sixMonthsEnd?),
    ("unpaid_after_6_months_cents", jNat r.unpaidAfter6MonthsCents),
    ("further_surcharge_max_cents", jNat r.furtherSurchargeMaxCents),
    ("total_surcharge_max_cents", jNat r.totalSurchargeMaxCents),
    ("balance_max_cents", jNat r.balanceMaxCents),
    ("overpaid_cents", jNat r.overpaidCents),
    ("next_due_date", jOpt (fun d => jStr d.toISO) r.nextDueDate?),
    ("next_due_cents", jNat r.nextDueCents),
    ("further_surcharge_if_still_unpaid_cents", jNat r.furtherSurchargeIfStillUnpaidCents)
  ]

private def encodeAdditionalTaxResult (r : AdditionalTaxResult) : String :=
  let datedFields : List (String × String) :=
    match r.breachDate? with
    | none => []
    | some day => [
        ("breach_date", jStr day.toISO),
        ("provisions_in_force", jArr (r.provisionsInForce.map jStr))
      ]
  jObj ([
    ("ok", jBool true),
    ("mode", jStr "additional_tax"),
    ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
    ("lean_theorems", jArr (additionalTaxLeanTheorems.map jStr)),
    ("rule_id", jStr ruleIdAdditionalTax),
    ("section", jStr r.sectionStr),
    ("breach", jStr r.breach.toSlug)
  ] ++ datedFields ++ [
    ("liable", jOpt jBool r.liable?),
    ("not_liable_because", jOpt jStr r.notLiableBecause?),
    ("undercharged_tax_cents", jNat r.underchargedTaxCents),
    ("max_multiple", jNat r.maxMultiple),
    ("additional_tax_max_cents", jNat r.additionalTaxMaxCents),
    ("tax_and_additional_tax_max_cents", jNat r.taxAndAdditionalTaxMaxCents)
  ])

/-! ## CLI Dispatch -/

private def evalHoldoverCli : List String → Except String String
  | taxStr :: groundStr :: noticeStr :: dueStr :: secondStr :: appStr ::
    curStr :: priorStr :: estStr :: holsStr :: covStr :: weatherCountStr :: weatherRest => do
    let tax ← match parseTaxType taxStr with
      | some t => .ok t
      | none => .error s!"Invalid tax_type: {taxStr}"
    let ground ← match parseGround groundStr with
      | some g => .ok g
      | none => .error s!"Invalid ground: {groundStr}"
    let para ← match groundParagraph ground tax with
      | some p => .ok p
      | none => .error s!"{ground.toSlug} is not a ground for provisional {tax.toSlug} tax."
    let notice ← parseIsoStrict "notice_date" noticeStr (some holdoverFromDate)
    let due ← parseIsoStrict "due_date" dueStr
    if due.toKey < notice.toKey then
      throw "due_date is before notice_date."
    let second? ← parseOptIsoStrict "second_due_date" secondStr
    match second? with
    | some s =>
      if s.toKey ≤ due.toKey then throw "second_due_date must be after due_date."
    | none => pure ()
    let app? ← parseOptIsoStrict "application_date" appStr
    match app? with
    | some a =>
      if a.toKey < notice.toKey then throw "application_date is before notice_date."
    | none => pure ()
    let cur? ← parseOptNatBounded "current_year_cents" curStr 0 maxCents
    let prior? ← parseOptNatBounded "prior_year_cents" priorStr 1 maxCents
    let est? ← parseOptNatBounded "estimated_sum_cents" estStr 1 maxCents
    let compares := groundCompares ground tax
    if compares then
      if cur?.isNone || (prior?.isNone && est?.isNone) then
        throw s!"{ground.toSlug} for {tax.toSlug} tax needs current_year_cents, and prior_year_cents or estimated_sum_cents."
    else
      if cur?.isSome || prior?.isSome || est?.isSome then
        throw s!"{ground.toSlug} for {tax.toSlug} tax does not compare figures."
    let holDates ← parseDateCsvStrict "holidays" holsStr
    let covYears ← parseYearCsvStrict "holiday_coverage_years" covStr
    let (weatherProvided, weatherDates) ←
      if weatherCountStr == "-" then
        if !weatherRest.isEmpty then throw "Unexpected severe_weather_dates after '-' sentinel."
        else .ok (false, [])
      else do
        let wCount ← parseNatBounded "severe_weather_dates_count" weatherCountStr 0 maxWeatherDates
        if weatherRest.length != wCount then
          throw s!"Expected {wCount} severe_weather_dates, got {weatherRest.length}."
        let ws ← weatherRest.mapM (fun d => parseIsoStrict "severe_weather_dates" d)
        .ok (true, ws)
    let res ← evalHoldoverCore {
      taxType := tax
      ground := ground
      paragraph := para
      noticeDate := notice
      dueDate := due
      secondDueDate? := second?
      applicationDate? := app?
      currentYearCents? := cur?
      priorYearCents? := prior?
      estimatedSumCents? := est?
      weatherProvided := weatherProvided
      severeWeatherDates := weatherDates
    } (holDates.map toDayNum) covYears
    .ok (encodeHoldoverResult res)
  | _ => .error "Invalid holdover argument count."

private def evalSurchargeCli : List String → Except String String
  | dueStr :: amtStr :: asOfStr :: secondDueStr :: secondAmtStr :: payCountStr :: payRest => do
    let due ← parseIsoStrict "due_date" dueStr (some surchargeFromDate)
    let amt ← parseNatBounded "amount_due_cents" amtStr 1 maxCents
    let asOf ← parseIsoStrict "as_of_date" asOfStr
    let secondDue? ← parseOptIsoStrict "second_due_date" secondDueStr
    match secondDue? with
    | some s =>
      if s.toKey ≤ due.toKey then throw "second_due_date must be after due_date."
    | none => pure ()
    let secondAmt? ← parseOptNatBounded "second_amount_cents" secondAmtStr 1 maxCents
    if secondDue?.isNone != secondAmt?.isNone then
      throw "Supply second_due_date and second_amount_cents together."
    let payCount ← parseNatBounded "payments_count" payCountStr 0 maxPayments
    let payments ← parsePaymentPairs payCount payRest
    for p in payments do
      if p.date.toKey > asOf.toKey then
        throw "A payment is dated after as_of_date."
    let res := evalSurchargeCore {
      dueDate := due
      amountDueCents := amt
      asOfDate := asOf
      secondDueDate? := secondDue?
      secondAmountCents? := secondAmt?
      payments := payments
    }
    .ok (encodeSurchargeResult res)
  | _ => .error "Invalid surcharge argument count."

private def evalAdditionalTaxCli : List String → Except String String
  | [breachStr, taxStr, breachDateStr, excuseStr, prosStr, effortsStr] => do
    let breach ← match parseBreach breachStr with
      | some b => .ok b
      | none => .error s!"Invalid breach: {breachStr}"
    let tax ← parseNatBounded "undercharged_tax_cents" taxStr 0 maxCents
    let breachDate? ← parseOptIsoStrict "breach_date" breachDateStr
    match breachDate? with
    | some day =>
      if day.toKey < breach.earliestDate.toKey then
        throw s!"There is no liability under s. {breach.sectionStr} before {breach.earliestDate.toISO}."
    | none => pure ()
    let excuse? ← parseOptBoolStrict "reasonable_excuse" excuseStr
    let pros? ← parseOptBoolStrict "prosecuted" prosStr
    let efforts? ← parseOptBoolStrict "reasonable_efforts" effortsStr
    if breach == .transferPricingAdjustment then
      if excuse?.isSome || pros?.isSome then
        throw "reasonable_excuse/prosecuted does not apply to transfer_pricing_adjustment."
    else
      if efforts?.isSome then
        throw s!"reasonable_efforts does not apply to {breach.toSlug}."
    let res := evalAdditionalTaxCore {
      breach := breach
      underchargedTaxCents := tax
      breachDate? := breachDate?
      reasonableExcuse := excuse?.getD false
      prosecuted := pros?.getD false
      reasonableEfforts := efforts?.getD false
    }
    .ok (encodeAdditionalTaxResult res)
  | _ => .error "Invalid additional_tax argument count."

/--
  CLI:
  `hk-rules cap112-provisional-surcharge <holdover|surcharge|additional_tax> ...`
-/
def evalProvisionalSurchargeCli : List String → Except String String
  | "holdover" :: rest => evalHoldoverCli rest
  | "surcharge" :: rest => evalSurchargeCli rest
  | "additional_tax" :: rest => evalAdditionalTaxCli rest
  | _ => .error "Usage: hk-rules cap112-provisional-surcharge <holdover|surcharge|additional_tax> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runProvisionalSurchargeCli (args : List String) : IO UInt32 :=
  runCli (evalProvisionalSurchargeCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap112-provisional-surcharge", runProvisionalSurchargeCli)
]

end HKRules.Rules.IRD.ProvisionalSurcharge
