/-
  HKRules.Rules.SFC.OtcDerivativesReportingClearing
  Clean-room formalization of Hong Kong OTC derivatives subsidiary legislation under SFO (Cap. 571):
  - Cap. 571AL (Reporting and Record Keeping Obligations Rules):
    Rule 3 US$30M exempt person (per product class before 2017-07-01 Phase 2 cutoff; aggregate
    across all specified product classes from 2017-07-01; permanent loss and 3-month backloading
    grace period on any disqualifier: US$30M breach, prior report, or HK-conducted non-exempt trade),
    T+2 business-day reporting deadline, Rule 27 5-year post-maturity / termination retention, and
    2025-09-29 Gazette rewrite (UTI, UPI ISO 4914, CDE & ISO 20022 XML) routed by report_date.
  - Cap. 571AN (Clearing and Record Keeping Obligations and Designation of Central Counterparties Rules):
    Rule 6(1) T+1 business-day mandatory clearing with a designated CCP, Rule 6 & Schedule 2
    US$20B clearing threshold over 3-month calculation periods (effective from prescribed day),
    Rule 6(3)-(4) US$14B exit threshold across 12 consecutive month-ends with exit notice,
    Rule 8 affiliate notice, Rule 9 exempt-jurisdiction notice + 5%/10% caps, Rule 10 multilateral
    portfolio compression (>=3 participants, independent operator), and 5-year post-maturity/termination
    retention (SFO s. 101E).
  - Cap. 571AO (OTC Derivative Transactions Reporting Obligation—Fees Rules):
    HK$4.50 per outstanding reportable transaction per month-end from 2016-05-01;
    HK$1,500,000 per-calendar-year cap removed from 2017-07-01; multi-month billing windows split
    pre-commencement, 2016 capped, 2017 capped, and uncapped months ending at governing_date's month.

  Exact integer arithmetic; pure Lean 4.36.0 formalization with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap622.AgmDeadline

namespace HKRules.Rules.SFC.OtcDerivativesReportingClearing

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum dayOfWeek)
open HKRules.Rules.Cap622.AgmDeadline (addCalendarMonthsClamped)

def otcRuleId : String :=
  "sfc.cap571.otc_derivatives_reporting_clearing"

def otcVerificationTier : String :=
  "tier3_lean4_proved"

def cap571AoCommencement : YMD := { year := 2016, month := 5, day := 1 }
def cap571AnFirstCalcStart : YMD := { year := 2016, month := 9, day := 1 }
def cap571AoCapRemoved : YMD := { year := 2017, month := 7, day := 1 }
def cap571AlPhase2AggregateCutoff : YMD := { year := 2017, month := 7, day := 1 }
def cap571AlRewriteCutoff : YMD := { year := 2025, month := 9, day := 29 }
def cap571AnFormulaicStart : YMD := { year := 2027, month := 3, day := 1 }

def cap571AoStartYm : Nat := 2016 * 12 + 4
def cap571Ao2017StartYm : Nat := 2017 * 12
def cap571AoCapRemovedYm : Nat := 2017 * 12 + 6

def reportingThresholdUsdCents : Nat := 3000000000
def reportingDeadlineBizDays : Nat := 2
def reportingGraceMonths : Nat := 3
def recordRetentionYears : Nat := 5

def clearingThresholdUsdCents : Nat := 2000000000000
def clearingExitThresholdUsdCents : Nat := 1400000000000
def clearingExitConsecMonths : Nat := 12
def clearingDeadlineBizDays : Nat := 1
def r9SingleJurisdictionCapBps : Nat := 500
def r9AggregateJurisdictionsCapBps : Nat := 1000
def r10MinParticipants : Nat := 3

def feePerTxnMonthHkCents : Nat := 450
def priorAnnualCapHkCents : Nat := 150000000

def maxAmountBound : Nat := 1000000000000000000
def maxCountBound : Nat := 1000000000000
def maxDaysBound : Nat := 36500
def maxMonthsBelowBound : Nat := 1200
def maxBpsBound : Nat := 10000

def otcLeanTheorems : List String := [
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.reporting_threshold_exact_boundary",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.exempt_person_permanent_loss",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.reporting_deadline_t2_exact",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.reporting_rewrite_cutoff_routing",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.clearing_threshold_20b_and_sticky",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.clearing_exit_14b_12m_strict",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.clearing_exemption_rules_r8_r9_r10",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.clearing_deadline_t1_and_exempt_relief",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.schedule2_prescribed_day_mapping",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.hktr_fee_regimes_and_cap_monotone",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.evalOtc_reporting_exemption_permanent_loss",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.evalOtc_clearing_exit_strict",
  "HKRules.Rules.SFC.OtcDerivativesReportingClearing.evalOtc_tr_fee_capped_before_2017_07_01"
]

inductive Mode where
  | reportingExemption
  | reportingDeadline
  | clearingObligation
  | hktrReportingFee
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .reportingExemption => "reporting_exemption"
  | .reportingDeadline => "reporting_deadline"
  | .clearingObligation => "clearing_obligation"
  | .hktrReportingFee => "hktr_reporting_fee"

def parseMode (s : String) : Option Mode :=
  match s with
  | "reporting_exemption" => some .reportingExemption
  | "reporting_deadline" => some .reportingDeadline
  | "clearing_obligation" => some .clearingObligation
  | "hktr_reporting_fee" => some .hktrReportingFee
  | _ => Option.none

inductive ProductClass where
  | interestRate
  | fx
  | credit
  | equity
  | commodity
  deriving Repr, DecidableEq

def ProductClass.toSlug : ProductClass → String
  | .interestRate => "interest_rate"
  | .fx => "fx"
  | .credit => "credit"
  | .equity => "equity"
  | .commodity => "commodity"

def parseProductClass (s : String) : Option ProductClass :=
  match s with
  | "interest_rate" => some .interestRate
  | "fx" => some .fx
  | "credit" => some .credit
  | "equity" => some .equity
  | "commodity" => some .commodity
  | _ => Option.none

inductive EventType where
  | newTransaction
  | subsequentEvent
  | valuation
  deriving Repr, DecidableEq

def EventType.toSlug : EventType → String
  | .newTransaction => "new_transaction"
  | .subsequentEvent => "subsequent_event"
  | .valuation => "valuation"

def parseEventType (s : String) : Option EventType :=
  match s with
  | "new_transaction" => some .newTransaction
  | "subsequent_event" => some .subsequentEvent
  | "valuation" => some .valuation
  | _ => Option.none

inductive CalcWindow where
  | marchMay
  | sepNov
  deriving Repr, DecidableEq

def parseCalcWindow (s : String) : Option CalcWindow :=
  match s with
  | "march_may" => some .marchMay
  | "sep_nov" => some .sepNov
  | _ => Option.none

inductive ClearingExemption where
  | none
  | exemptAffiliateR8
  | designatedJurisdictionR9
  | portfolioCompressionR10
  deriving Repr, DecidableEq

def parseClearingExemption (s : String) : Option ClearingExemption :=
  match s with
  | "none" => some .none
  | "exempt_affiliate_r8" => some .exemptAffiliateR8
  | "designated_jurisdiction_r9" => some .designatedJurisdictionR9
  | "portfolio_compression_r10" => some .portfolioCompressionR10
  | _ => Option.none

/-- Core predicate: Cap. 571AL Rule 3 notional threshold strictly exceeds US$30M. -/
def reportingThresholdExceeded (notionalUsdCents : Nat) : Bool :=
  decide (notionalUsdCents > reportingThresholdUsdCents)

/-- Core predicate: Cap. 571AL Rule 3 exempt person eligibility (permanent loss on threshold breach). -/
def isExemptPersonEligible
    (notionalUsdCents : Nat)
    (everExceeded everReported conductedHkNonExempt : Bool) : Bool :=
  !everExceeded && !reportingThresholdExceeded notionalUsdCents && !everReported && !conductedHkNonExempt

/-- Core predicate: Cap. 571AL T+2 business-day reporting deadline. -/
def reportingDeadlineOk (bizDaysElapsed : Nat) : Bool :=
  decide (bizDaysElapsed ≤ reportingDeadlineBizDays)

def reportingOverdueDays (bizDaysElapsed : Nat) : Nat :=
  if bizDaysElapsed ≤ reportingDeadlineBizDays then 0 else bizDaysElapsed - reportingDeadlineBizDays

/-- Core predicate: Cap. 571AL 2025-09-29 ISO 20022 / UTI / UPI / CDE rewrite cutoff. -/
def rewriteFieldsRequired (govDt : YMD) : Bool :=
  decide (govDt.toKey ≥ cap571AlRewriteCutoff.toKey)

def rewriteFieldsOk (required hasUti hasUpi hasCde isIsoXml : Bool) : Bool :=
  if required then hasUti && hasUpi && hasCde && isIsoXml else true

/-- Core predicate: Cap. 571AN Rule 6 US$20B clearing threshold (inclusive). -/
def clearingThresholdReached (avgPosUsdCents : Nat) : Bool :=
  decide (avgPosUsdCents ≥ clearingThresholdUsdCents)

/-- Core predicate: Cap. 571AN Rule 6(3)-(4) exit eligibility (< US$14B for 12 consecutive month-ends). -/
def clearingExitEligible
    (alreadyTriggered : Bool)
    (avgPosUsdCents : Nat)
    (monthsBelow : Nat)
    (stayedBelow : Bool) : Bool :=
  alreadyTriggered && decide (avgPosUsdCents < clearingExitThresholdUsdCents)
    && decide (monthsBelow ≥ clearingExitConsecMonths) && stayedBelow

/-- Cap. 571AL Rule 3 threshold scope: per product class before Phase 2 (2017-07-01), aggregate thereafter. -/
def reportingThresholdScope (govDt : YMD) : String :=
  if govDt.toKey ≥ cap571AlPhase2AggregateCutoff.toKey then
    "aggregate_all_product_classes"
  else
    "per_product_class"

/-- Core predicate: Cap. 571AN Rules 8/9/10 exemption satisfaction. -/
def clearingExemptionApplied
    (ex : ClearingExemption)
    (noticeFiled : Bool)
    (r9SingleBps r9AggBps r10Participants : Option Nat)
    (r10IndepOp : Option Bool) : Bool :=
  match ex with
  | .none => false
  | .exemptAffiliateR8 => noticeFiled
  | .designatedJurisdictionR9 =>
    match r9SingleBps, r9AggBps with
    | some s, some a =>
      noticeFiled && decide (s ≤ r9SingleJurisdictionCapBps) && decide (a ≤ r9AggregateJurisdictionsCapBps)
    | _, _ => false
  | .portfolioCompressionR10 =>
    match r10Participants, r10IndepOp with
    | some p, some indep =>
      decide (p ≥ r10MinParticipants) && indep
    | _, _ => false

/-- Core predicate: Cap. 571AN Rule 6(1) T+1 CCP clearing deadline. -/
def clearingDeadlineOk (required : Bool) (bizDaysElapsed : Nat) : Bool :=
  if required then decide (bizDaysElapsed ≤ clearingDeadlineBizDays) else true

def clearingOverdueDays (required : Bool) (bizDaysElapsed : Nat) : Nat :=
  if required then
    if bizDaysElapsed ≤ clearingDeadlineBizDays then 0 else bizDaysElapsed - clearingDeadlineBizDays
  else 0

/-- Schedule 2 calculation period -> (start, end, prescribedDay). -/
def schedule2Dates (w : CalcWindow) (y : Nat) : YMD × YMD × YMD :=
  match w with
  | .marchMay =>
    ({ year := y, month := 3, day := 1 },
     { year := y, month := 5, day := 31 },
     { year := y + 1, month := 1, day := 1 })
  | .sepNov =>
    ({ year := y, month := 9, day := 1 },
     { year := y, month := 11, day := 30 },
     { year := y + 1, month := 7, day := 1 })

/-- Closed-form O(1) Mon-Fri weekday count in (startNum, endNum]. -/
def countWeekdaysAfter (startNum endNum : Nat) : Nat :=
  if endNum ≤ startNum then 0
  else
    let total := endNum - startNum
    let fullWeeks := total / 7
    let rem := total % 7
    let tail := (List.range rem).foldl (fun acc i =>
      let dow := dayOfWeek (startNum + i + 1)
      if dow ≥ 1 && dow ≤ 5 then acc + 1 else acc) 0
    fullWeeks * 5 + tail

/-- 0-indexed calendar month serial. -/
def ymSerial (d : YMD) : Nat :=
  d.year * 12 + (d.month - 1)

/-- Overlap count between closed integer month intervals `[lo1, hi1]` and `[lo2, hi2]`. -/
private def intervalOverlap (lo1 hi1 lo2 hi2 : Nat) : Nat :=
  let lo := Nat.max lo1 lo2
  let hi := Nat.min hi1 hi2
  if lo ≤ hi then hi - lo + 1 else 0

/-- Exact split of `months` ending at `govDt`'s month into `(preMonths, cap2016Months, cap2017Months, uncappedMonths)`. -/
def splitBillingMonthsByYear (govDt : YMD) (months : Nat) : Nat × Nat × Nat × Nat :=
  if months == 0 then (0, 0, 0, 0)
  else
    let endYm := ymSerial govDt
    let startYm := endYm + 1 - months
    let preM := intervalOverlap startYm endYm 0 (cap571AoStartYm - 1)
    let cap2016M := intervalOverlap startYm endYm cap571AoStartYm (cap571Ao2017StartYm - 1)
    let cap2017M := intervalOverlap startYm endYm cap571Ao2017StartYm (cap571AoCapRemovedYm - 1)
    let uncappedM := intervalOverlap startYm endYm cap571AoCapRemovedYm endYm
    (preM, cap2016M, cap2017M, uncappedM)

/-- Exact split of `months` ending at `govDt`'s month into `(preMonths, cappedMonths, uncappedMonths)`. -/
def splitBillingMonths (govDt : YMD) (months : Nat) : Nat × Nat × Nat :=
  let (preM, c16, c17, uM) := splitBillingMonthsByYear govDt months
  (preM, c16 + c17, uM)

/-- Cap. 571AO fee calculation splitting pre-commencement, 2016/2017 per-calendar-year capped, and uncapped months. -/
def calcHktrFee (govDt : YMD) (txns months priorYtdPaid : Nat) :
    Nat × Nat × Nat × Nat × Bool × Bool × Nat × Nat :=
  let (preM, c16, c17, uncappedM) := splitBillingMonthsByYear govDt months
  let cappedM := c16 + c17
  let active := decide (cappedM + uncappedM > 0)
  let gross2016 := txns * c16 * feePerTxnMonthHkCents
  let gross2017 := txns * c17 * feePerTxnMonthHkCents
  let uncappedGross := txns * uncappedM * feePerTxnMonthHkCents
  let gross := gross2016 + gross2017 + uncappedGross
  let capApp := decide (cappedM > 0)
  let capCents := if capApp then priorAnnualCapHkCents else 0
  let remFirstCap := priorAnnualCapHkCents - priorYtdPaid
  let pay2016 := if c16 > 0 then Nat.min gross2016 remFirstCap else 0
  let pay2017 := if c17 > 0 then
    Nat.min gross2017 (if c16 > 0 then priorAnnualCapHkCents else remFirstCap)
    else 0
  let payable := pay2016 + pay2017 + uncappedGross
  (preM, cappedM, uncappedM, gross, active, capApp, capCents, payable)

structure OtcInput where
  mode : Mode
  governingDate : YMD
  productClass? : Option ProductClass
  notionalUsdCents : Nat
  everExceeded : Bool
  everReported : Bool
  conductedHkNonExempt : Bool
  startingDate? : Option YMD
  eventType? : Option EventType
  eventDate? : Option YMD
  reportDate? : Option YMD
  reportingBizDays : Nat
  hasUti : Bool
  hasUpi : Bool
  hasCde : Bool
  isIso20022Xml : Bool
  maturityDate? : Option YMD
  calcWindow : CalcWindow
  calcYear : Nat
  avgPosUsdCents : Nat
  clearingAlreadyTriggered : Bool
  monthsBelowExit : Nat
  stayedBelowExit : Bool
  exitNoticeSubmitted : Bool
  clearingExemption : ClearingExemption
  exemptionNoticeFiled : Bool
  clearingBizDays : Nat
  monthEndTxns : Nat
  monthsBilled : Nat
  exitCheckMaxPosUsdCents? : Option Nat
  priorYtdFeePaidHkCents : Nat
  r9SingleBps? : Option Nat
  r9AggBps? : Option Nat
  r10Participants? : Option Nat
  r10IndepOp? : Option Bool
  deriving Repr, DecidableEq

structure OtcOutput where
  regimeApplied : String
  mode : Mode
  governingDate : YMD
  productClass? : Option ProductClass
  eventType? : Option EventType
  reportingRewriteRegime : String
  reportingThresholdScope? : Option String
  reportingThresholdExceeded? : Option Bool
  exemptPersonEligible? : Option Bool
  exemptionPermanentlyLost? : Option Bool
  gracePeriodMonths : Nat
  gracePeriodDeadline? : Option YMD
  reportingDeadlineOk? : Option Bool
  reportingBizDaysOverdue : Nat
  rewriteFieldsRequired? : Option Bool
  rewriteFieldsOk? : Option Bool
  calcPeriodStart? : Option YMD
  calcPeriodEnd? : Option YMD
  prescribedDay? : Option YMD
  clearingThresholdReached? : Option Bool
  exitEligible? : Option Bool
  exitedClearing? : Option Bool
  prescribedPersonSubjectToClearing? : Option Bool
  exemptionApplied? : Option Bool
  clearingRequired? : Option Bool
  clearingDeadlineOk? : Option Bool
  clearingBizDaysOverdue : Nat
  retentionEarliestDestruction? : Option YMD
  trFeeRegimeActive? : Option Bool
  preCommencementMonths : Nat
  cappedMonths : Nat
  uncappedMonths : Nat
  grossFeeHkCents : Nat
  annualCapApplies? : Option Bool
  annualCapHkCents : Nat
  payableFeeHkCents : Nat
  allGatesPassed : Bool
  deriving Repr, DecidableEq

def evalOtc (inp : OtcInput) : OtcOutput :=
  let rwReq := rewriteFieldsRequired inp.governingDate
  let rwRegime := if rwReq then "iso20022_uti_upi_cde" else "legacy_hktr"
  match inp.mode with
  | .reportingExemption =>
    let exceeded := reportingThresholdExceeded inp.notionalUsdCents
    let permLost := inp.everExceeded || exceeded || inp.everReported || inp.conductedHkNonExempt
    let exemptOk := isExemptPersonEligible inp.notionalUsdCents inp.everExceeded inp.everReported inp.conductedHkNonExempt
    let graceM := if permLost then reportingGraceMonths else 0
    let graceDt? := match inp.startingDate? with
      | some d => if permLost then some (addCalendarMonthsClamped d graceM) else Option.none
      | Option.none => Option.none
    { regimeApplied := s!"cap571al_{rwRegime}"
      mode := inp.mode
      governingDate := inp.governingDate
      productClass? := inp.productClass?
      eventType? := Option.none
      reportingRewriteRegime := rwRegime
      reportingThresholdScope? := some (reportingThresholdScope inp.governingDate)
      reportingThresholdExceeded? := some exceeded
      exemptPersonEligible? := some exemptOk
      exemptionPermanentlyLost? := some permLost
      gracePeriodMonths := graceM
      gracePeriodDeadline? := graceDt?
      reportingDeadlineOk? := Option.none
      reportingBizDaysOverdue := 0
      rewriteFieldsRequired? := Option.none
      rewriteFieldsOk? := Option.none
      calcPeriodStart? := Option.none
      calcPeriodEnd? := Option.none
      prescribedDay? := Option.none
      clearingThresholdReached? := Option.none
      exitEligible? := Option.none
      exitedClearing? := Option.none
      prescribedPersonSubjectToClearing? := Option.none
      exemptionApplied? := Option.none
      clearingRequired? := Option.none
      clearingDeadlineOk? := Option.none
      clearingBizDaysOverdue := 0
      retentionEarliestDestruction? := Option.none
      trFeeRegimeActive? := Option.none
      preCommencementMonths := 0
      cappedMonths := 0
      uncappedMonths := 0
      grossFeeHkCents := 0
      annualCapApplies? := Option.none
      annualCapHkCents := 0
      payableFeeHkCents := 0
      allGatesPassed := exemptOk }
  | .reportingDeadline =>
    let dOk := reportingDeadlineOk inp.reportingBizDays
    let overdue := reportingOverdueDays inp.reportingBizDays
    let effDt := inp.reportDate?.getD inp.governingDate
    let repRwReq := rewriteFieldsRequired effDt
    let repRwRegime := if repRwReq then "iso20022_uti_upi_cde" else "legacy_hktr"
    let rwOk := rewriteFieldsOk repRwReq inp.hasUti inp.hasUpi inp.hasCde inp.isIso20022Xml
    let retDt? := inp.maturityDate?.map (fun d => addCalendarMonthsClamped d (recordRetentionYears * 12))
    { regimeApplied := s!"cap571al_{repRwRegime}"
      mode := inp.mode
      governingDate := inp.governingDate
      productClass? := Option.none
      eventType? := inp.eventType?
      reportingRewriteRegime := repRwRegime
      reportingThresholdScope? := Option.none
      reportingThresholdExceeded? := Option.none
      exemptPersonEligible? := Option.none
      exemptionPermanentlyLost? := Option.none
      gracePeriodMonths := 0
      gracePeriodDeadline? := Option.none
      reportingDeadlineOk? := some dOk
      reportingBizDaysOverdue := overdue
      rewriteFieldsRequired? := some repRwReq
      rewriteFieldsOk? := some rwOk
      calcPeriodStart? := Option.none
      calcPeriodEnd? := Option.none
      prescribedDay? := Option.none
      clearingThresholdReached? := Option.none
      exitEligible? := Option.none
      exitedClearing? := Option.none
      prescribedPersonSubjectToClearing? := Option.none
      exemptionApplied? := Option.none
      clearingRequired? := Option.none
      clearingDeadlineOk? := Option.none
      clearingBizDaysOverdue := 0
      retentionEarliestDestruction? := retDt?
      trFeeRegimeActive? := Option.none
      preCommencementMonths := 0
      cappedMonths := 0
      uncappedMonths := 0
      grossFeeHkCents := 0
      annualCapApplies? := Option.none
      annualCapHkCents := 0
      payableFeeHkCents := 0
      allGatesPassed := dOk && rwOk }
  | .clearingObligation =>
    let (cpStart, cpEnd, pDay) := schedule2Dates inp.calcWindow inp.calcYear
    let reached := clearingThresholdReached inp.avgPosUsdCents
    let exitPos := inp.exitCheckMaxPosUsdCents?.getD inp.avgPosUsdCents
    let exElig := clearingExitEligible inp.clearingAlreadyTriggered exitPos inp.monthsBelowExit inp.stayedBelowExit
    let exited := exElig && inp.exitNoticeSubmitted
    let obligationInForce := inp.clearingAlreadyTriggered || (reached && decide (inp.governingDate.toKey ≥ pDay.toKey))
    let subject := obligationInForce && !exited
    let exApplied := clearingExemptionApplied
      inp.clearingExemption inp.exemptionNoticeFiled
      inp.r9SingleBps? inp.r9AggBps? inp.r10Participants? inp.r10IndepOp?
    let clrReq := subject && !exApplied
    let cOk := clearingDeadlineOk clrReq inp.clearingBizDays
    let cOver := clearingOverdueDays clrReq inp.clearingBizDays
    let retDt? := inp.maturityDate?.map (fun d => addCalendarMonthsClamped d (recordRetentionYears * 12))
    let regime := if cpStart.toKey < cap571AnFormulaicStart.toKey then "cap571an_fixed_schedule_2" else "cap571an_formulaic_recurring"
    { regimeApplied := regime
      mode := inp.mode
      governingDate := inp.governingDate
      productClass? := Option.none
      eventType? := Option.none
      reportingRewriteRegime := rwRegime
      reportingThresholdScope? := Option.none
      reportingThresholdExceeded? := Option.none
      exemptPersonEligible? := Option.none
      exemptionPermanentlyLost? := Option.none
      gracePeriodMonths := 0
      gracePeriodDeadline? := Option.none
      reportingDeadlineOk? := Option.none
      reportingBizDaysOverdue := 0
      rewriteFieldsRequired? := Option.none
      rewriteFieldsOk? := Option.none
      calcPeriodStart? := some cpStart
      calcPeriodEnd? := some cpEnd
      prescribedDay? := some pDay
      clearingThresholdReached? := some reached
      exitEligible? := some exElig
      exitedClearing? := some exited
      prescribedPersonSubjectToClearing? := some subject
      exemptionApplied? := some exApplied
      clearingRequired? := some clrReq
      clearingDeadlineOk? := some cOk
      clearingBizDaysOverdue := cOver
      retentionEarliestDestruction? := retDt?
      trFeeRegimeActive? := Option.none
      preCommencementMonths := 0
      cappedMonths := 0
      uncappedMonths := 0
      grossFeeHkCents := 0
      annualCapApplies? := Option.none
      annualCapHkCents := 0
      payableFeeHkCents := 0
      allGatesPassed := cOk }
  | .hktrReportingFee =>
    let (preM, cappedM, uncappedM, gross, active, capApp, capCents, payable) :=
      calcHktrFee inp.governingDate inp.monthEndTxns inp.monthsBilled inp.priorYtdFeePaidHkCents
    let regime :=
      if !active then "pre_cap571ao"
      else if cappedM > 0 && uncappedM == 0 then "cap571ao_capped_1_5m"
      else if cappedM > 0 && uncappedM > 0 then "cap571ao_mixed_cap_transition"
      else "cap571ao_uncapped"
    { regimeApplied := regime
      mode := inp.mode
      governingDate := inp.governingDate
      productClass? := Option.none
      eventType? := Option.none
      reportingRewriteRegime := rwRegime
      reportingThresholdScope? := Option.none
      reportingThresholdExceeded? := Option.none
      exemptPersonEligible? := Option.none
      exemptionPermanentlyLost? := Option.none
      gracePeriodMonths := 0
      gracePeriodDeadline? := Option.none
      reportingDeadlineOk? := Option.none
      reportingBizDaysOverdue := 0
      rewriteFieldsRequired? := Option.none
      rewriteFieldsOk? := Option.none
      calcPeriodStart? := Option.none
      calcPeriodEnd? := Option.none
      prescribedDay? := Option.none
      clearingThresholdReached? := Option.none
      exitEligible? := Option.none
      exitedClearing? := Option.none
      prescribedPersonSubjectToClearing? := Option.none
      exemptionApplied? := Option.none
      clearingRequired? := Option.none
      clearingDeadlineOk? := Option.none
      clearingBizDaysOverdue := 0
      retentionEarliestDestruction? := Option.none
      trFeeRegimeActive? := some active
      preCommencementMonths := preM
      cappedMonths := cappedM
      uncappedMonths := uncappedM
      grossFeeHkCents := gross
      annualCapApplies? := some capApp
      annualCapHkCents := capCents
      payableFeeHkCents := payable
      allGatesPassed := true }

/-! ## Universal Statutory Theorems (Pure Lean 4.36.0) -/

theorem reporting_threshold_exact_boundary (notional : Nat) :
    (reportingThresholdExceeded notional = true ↔ notional > reportingThresholdUsdCents) ∧
    reportingThresholdExceeded reportingThresholdUsdCents = false := by
  constructor
  · simp [reportingThresholdExceeded]
  · decide

theorem exempt_person_permanent_loss
    (notional : Nat) (everExceeded everReported conductedHk : Bool) :
    (everExceeded = true →
      isExemptPersonEligible notional true everReported conductedHk = false) ∧
    (everReported = true →
      isExemptPersonEligible notional everExceeded true conductedHk = false) ∧
    (conductedHk = true →
      isExemptPersonEligible notional everExceeded everReported true = false) ∧
    (notional > reportingThresholdUsdCents →
      isExemptPersonEligible notional everExceeded everReported conductedHk = false) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro _; simp [isExemptPersonEligible]
  · intro _; simp [isExemptPersonEligible]
  · intro _; simp [isExemptPersonEligible]
  · intro h
    simp [isExemptPersonEligible, reportingThresholdExceeded, h]

theorem reporting_deadline_t2_exact (bizDays : Nat) :
    (reportingDeadlineOk bizDays = true ↔ bizDays ≤ reportingDeadlineBizDays) ∧
    (reportingOverdueDays bizDays = 0 ↔ bizDays ≤ reportingDeadlineBizDays) := by
  constructor
  · simp [reportingDeadlineOk]
  · unfold reportingOverdueDays
    split <;> omega

theorem reporting_rewrite_cutoff_routing
    (govDt : YMD) (hasUti hasUpi hasCde isIsoXml : Bool) :
    (rewriteFieldsRequired govDt = true ↔ govDt.toKey ≥ 20250929) ∧
    (govDt.toKey ≥ 20250929 →
      (rewriteFieldsOk (rewriteFieldsRequired govDt) hasUti hasUpi hasCde isIsoXml = true ↔
        hasUti = true ∧ hasUpi = true ∧ hasCde = true ∧ isIsoXml = true)) ∧
    (govDt.toKey < 20250929 →
      rewriteFieldsOk (rewriteFieldsRequired govDt) hasUti hasUpi hasCde isIsoXml = true) := by
  have hc : cap571AlRewriteCutoff.toKey = 20250929 := rfl
  refine ⟨?_, ?_, ?_⟩
  · simp [rewriteFieldsRequired, hc]
  · intro h
    have hrw : rewriteFieldsRequired govDt = true := by
      simp [rewriteFieldsRequired, hc]
      exact h
    simp [hrw, rewriteFieldsOk, Bool.and_eq_true, and_assoc]
  · intro h
    have hrw : rewriteFieldsRequired govDt = false := by
      simp [rewriteFieldsRequired, hc]
      exact h
    simp [hrw, rewriteFieldsOk]

theorem clearing_threshold_20b_and_sticky (avgPos : Nat) :
    (clearingThresholdReached avgPos = true ↔ avgPos ≥ clearingThresholdUsdCents) ∧
    clearingThresholdReached clearingThresholdUsdCents = true := by
  constructor
  · simp [clearingThresholdReached]
  · decide

theorem clearing_exit_14b_12m_strict
    (alreadyTriggered : Bool) (avgPos monthsBelow : Nat) (stayedBelow : Bool) :
    (clearingExitEligible alreadyTriggered avgPos monthsBelow stayedBelow = true ↔
      alreadyTriggered = true ∧
      avgPos < clearingExitThresholdUsdCents ∧
      monthsBelow ≥ clearingExitConsecMonths ∧
      stayedBelow = true) ∧
    clearingExitEligible alreadyTriggered clearingExitThresholdUsdCents monthsBelow stayedBelow = false := by
  constructor
  · simp [clearingExitEligible, Bool.and_eq_true, and_assoc]
  · simp [clearingExitEligible]

theorem clearing_exemption_rules_r8_r9_r10
    (noticeFiled indep : Bool) (s a p : Nat) :
    clearingExemptionApplied .none noticeFiled (some s) (some a) (some p) (some indep) = false ∧
    clearingExemptionApplied .exemptAffiliateR8 noticeFiled Option.none Option.none Option.none Option.none = noticeFiled ∧
    (clearingExemptionApplied .designatedJurisdictionR9 noticeFiled (some s) (some a) Option.none Option.none = true ↔
      noticeFiled = true ∧ s ≤ r9SingleJurisdictionCapBps ∧ a ≤ r9AggregateJurisdictionsCapBps) ∧
    clearingExemptionApplied .designatedJurisdictionR9 false (some s) (some a) Option.none Option.none = false ∧
    (clearingExemptionApplied .portfolioCompressionR10 false Option.none Option.none (some p) (some indep) = true ↔
      p ≥ r10MinParticipants ∧ indep = true) ∧
    clearingExemptionApplied .portfolioCompressionR10 false Option.none Option.none (some 2) (some true) = false := by
  refine ⟨by rfl, by rfl, ?_, by simp [clearingExemptionApplied], ?_, by decide⟩
  · simp [clearingExemptionApplied, Bool.and_eq_true, and_assoc]
  · simp [clearingExemptionApplied, Bool.and_eq_true]

theorem clearing_deadline_t1_and_exempt_relief (required : Bool) (bizDays : Nat) :
    (required = false → clearingDeadlineOk false bizDays = true ∧ clearingOverdueDays false bizDays = 0) ∧
    (required = true → (clearingDeadlineOk true bizDays = true ↔ bizDays ≤ clearingDeadlineBizDays)) := by
  constructor
  · intro _; simp [clearingDeadlineOk, clearingOverdueDays]
  · intro _; simp [clearingDeadlineOk]

theorem schedule2_prescribed_day_mapping (y : Nat) :
    schedule2Dates .marchMay y =
      ({ year := y, month := 3, day := 1 },
       { year := y, month := 5, day := 31 },
       { year := y + 1, month := 1, day := 1 }) ∧
    schedule2Dates .sepNov y =
      ({ year := y, month := 9, day := 1 },
       { year := y, month := 11, day := 30 },
       { year := y + 1, month := 7, day := 1 }) := by
  simp [schedule2Dates]

private theorem intervalOverlap_mono_left {a1 a2 hi lo2 hi2 : Nat} (h : a2 ≤ a1) :
    intervalOverlap a1 hi lo2 hi2 ≤ intervalOverlap a2 hi lo2 hi2 := by
  unfold intervalOverlap
  have hmax : Nat.max a2 lo2 ≤ Nat.max a1 lo2 := by
    simp only [Nat.max_def]; split <;> split <;> omega
  dsimp only
  split <;> split <;> omega

private theorem min_le_min {a b c d : Nat} (h1 : a ≤ b) (h2 : c ≤ d) :
    Nat.min a c ≤ Nat.min b d :=
  Nat.le_min.mpr ⟨Nat.le_trans (Nat.min_le_left _ _) h1, Nat.le_trans (Nat.min_le_right _ _) h2⟩

private theorem intervalOverlap_zero_of_lt {lo1 hi1 lo2 hi2 : Nat} (h : hi1 < lo2) :
    intervalOverlap lo1 hi1 lo2 hi2 = 0 := by
  unfold intervalOverlap; dsimp only
  have h1 : lo2 ≤ Nat.max lo1 lo2 := Nat.le_max_right _ _
  have h2 : Nat.min hi1 hi2 ≤ hi1 := Nat.min_le_left _ _
  split <;> omega

theorem hktr_fee_regimes_and_cap_monotone
    (govDt : YMD) (t1 t2 m1 m2 priorYtd : Nat) :
    (ymSerial govDt < cap571AoStartYm → (calcHktrFee govDt t1 m1 priorYtd).2.2.2.2.2.2.2 = 0) ∧
    (let r := calcHktrFee govDt t1 m1 priorYtd
     r.2.2.2.2.2.2.2 ≤ 2 * priorAnnualCapHkCents + t1 * r.2.2.1 * feePerTxnMonthHkCents) ∧
    (t1 ≤ t2 →
      (calcHktrFee govDt t1 m1 priorYtd).2.2.2.2.2.2.2 ≤ (calcHktrFee govDt t2 m1 priorYtd).2.2.2.2.2.2.2) ∧
    (m1 ≤ m2 →
      (calcHktrFee govDt t1 m1 priorYtd).2.2.2.2.2.2.2 ≤ (calcHktrFee govDt t1 m2 priorYtd).2.2.2.2.2.2.2) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hlt
    by_cases hm : m1 == 0
    · simp [calcHktrFee, splitBillingMonthsByYear, hm]
    · have hc16 : intervalOverlap (ymSerial govDt + 1 - m1) (ymSerial govDt) cap571AoStartYm (cap571Ao2017StartYm - 1) = 0 :=
        intervalOverlap_zero_of_lt hlt
      have h16 : cap571AoStartYm < cap571Ao2017StartYm := by decide
      have hc17 : intervalOverlap (ymSerial govDt + 1 - m1) (ymSerial govDt) cap571Ao2017StartYm (cap571AoCapRemovedYm - 1) = 0 :=
        intervalOverlap_zero_of_lt (Nat.lt_trans hlt h16)
      have hr : cap571AoStartYm < cap571AoCapRemovedYm := by decide
      have hum : intervalOverlap (ymSerial govDt + 1 - m1) (ymSerial govDt) cap571AoCapRemovedYm (ymSerial govDt) = 0 :=
        intervalOverlap_zero_of_lt (Nat.lt_trans hlt hr)
      simp [calcHktrFee, splitBillingMonthsByYear, hm, hc16, hc17, hum]
  · dsimp only
    unfold calcHktrFee
    dsimp only
    have hp16 : (if (splitBillingMonthsByYear govDt m1).2.1 > 0 then
        Nat.min (t1 * (splitBillingMonthsByYear govDt m1).2.1 * feePerTxnMonthHkCents) (priorAnnualCapHkCents - priorYtd)
        else 0) ≤ priorAnnualCapHkCents := by
      split
      · exact Nat.le_trans (Nat.min_le_right _ _) (Nat.sub_le _ _)
      · exact Nat.zero_le _
    have hp17 : (if (splitBillingMonthsByYear govDt m1).2.2.1 > 0 then
        Nat.min (t1 * (splitBillingMonthsByYear govDt m1).2.2.1 * feePerTxnMonthHkCents)
          (if (splitBillingMonthsByYear govDt m1).2.1 > 0 then priorAnnualCapHkCents else priorAnnualCapHkCents - priorYtd)
        else 0) ≤ priorAnnualCapHkCents := by
      split
      · apply Nat.le_trans (Nat.min_le_right _ _)
        split
        · exact Nat.le_refl _
        · exact Nat.sub_le _ _
      · exact Nat.zero_le _
    exact Nat.add_le_add_right (by simpa [Nat.two_mul] using Nat.add_le_add hp16 hp17) _
  · intro ht
    unfold calcHktrFee
    dsimp only
    have hc16 : t1 * (splitBillingMonthsByYear govDt m1).2.1 * feePerTxnMonthHkCents ≤
        t2 * (splitBillingMonthsByYear govDt m1).2.1 * feePerTxnMonthHkCents :=
      Nat.mul_le_mul_right _ (Nat.mul_le_mul_right _ ht)
    have hc17 : t1 * (splitBillingMonthsByYear govDt m1).2.2.1 * feePerTxnMonthHkCents ≤
        t2 * (splitBillingMonthsByYear govDt m1).2.2.1 * feePerTxnMonthHkCents :=
      Nat.mul_le_mul_right _ (Nat.mul_le_mul_right _ ht)
    have hu : t1 * (splitBillingMonthsByYear govDt m1).2.2.2 * feePerTxnMonthHkCents ≤
        t2 * (splitBillingMonthsByYear govDt m1).2.2.2 * feePerTxnMonthHkCents :=
      Nat.mul_le_mul_right _ (Nat.mul_le_mul_right _ ht)
    have hp16 : (if (splitBillingMonthsByYear govDt m1).2.1 > 0 then
        Nat.min (t1 * (splitBillingMonthsByYear govDt m1).2.1 * feePerTxnMonthHkCents) (priorAnnualCapHkCents - priorYtd)
        else 0) ≤
        (if (splitBillingMonthsByYear govDt m1).2.1 > 0 then
        Nat.min (t2 * (splitBillingMonthsByYear govDt m1).2.1 * feePerTxnMonthHkCents) (priorAnnualCapHkCents - priorYtd)
        else 0) := by
      split
      · exact min_le_min hc16 (Nat.le_refl _)
      · exact Nat.le_refl _
    have hp17 : (if (splitBillingMonthsByYear govDt m1).2.2.1 > 0 then
        Nat.min (t1 * (splitBillingMonthsByYear govDt m1).2.2.1 * feePerTxnMonthHkCents)
          (if (splitBillingMonthsByYear govDt m1).2.1 > 0 then priorAnnualCapHkCents else priorAnnualCapHkCents - priorYtd)
        else 0) ≤
        (if (splitBillingMonthsByYear govDt m1).2.2.1 > 0 then
        Nat.min (t2 * (splitBillingMonthsByYear govDt m1).2.2.1 * feePerTxnMonthHkCents)
          (if (splitBillingMonthsByYear govDt m1).2.1 > 0 then priorAnnualCapHkCents else priorAnnualCapHkCents - priorYtd)
        else 0) := by
      split
      · exact min_le_min hc17 (Nat.le_refl _)
      · exact Nat.le_refl _
    exact Nat.add_le_add (Nat.add_le_add hp16 hp17) hu
  · intro hm
    have hsplit :
        (splitBillingMonthsByYear govDt m1).2.1 ≤ (splitBillingMonthsByYear govDt m2).2.1 ∧
        (splitBillingMonthsByYear govDt m1).2.2.1 ≤ (splitBillingMonthsByYear govDt m2).2.2.1 ∧
        (splitBillingMonthsByYear govDt m1).2.2.2 ≤ (splitBillingMonthsByYear govDt m2).2.2.2 := by
      by_cases h1 : m1 == 0
      · have h1z : m1 = 0 := eq_of_beq h1
        subst h1z
        simp [splitBillingMonthsByYear]
      · have h2 : (m2 == 0) = false := by
          have : m1 ≠ 0 := by intro hz; simp [hz] at h1
          exact beq_false_of_ne (by omega)
        simp only [splitBillingMonthsByYear, h1, h2, Bool.false_eq_true, ↓reduceIte]
        have hstart : ymSerial govDt + 1 - m2 ≤ ymSerial govDt + 1 - m1 := by omega
        exact ⟨intervalOverlap_mono_left hstart,
               intervalOverlap_mono_left hstart,
               intervalOverlap_mono_left hstart⟩
    unfold calcHktrFee
    dsimp only
    have hc16 : t1 * (splitBillingMonthsByYear govDt m1).2.1 * feePerTxnMonthHkCents ≤
        t1 * (splitBillingMonthsByYear govDt m2).2.1 * feePerTxnMonthHkCents :=
      Nat.mul_le_mul_right _ (Nat.mul_le_mul_left _ hsplit.1)
    have hc17 : t1 * (splitBillingMonthsByYear govDt m1).2.2.1 * feePerTxnMonthHkCents ≤
        t1 * (splitBillingMonthsByYear govDt m2).2.2.1 * feePerTxnMonthHkCents :=
      Nat.mul_le_mul_right _ (Nat.mul_le_mul_left _ hsplit.2.1)
    have hu : t1 * (splitBillingMonthsByYear govDt m1).2.2.2 * feePerTxnMonthHkCents ≤
        t1 * (splitBillingMonthsByYear govDt m2).2.2.2 * feePerTxnMonthHkCents :=
      Nat.mul_le_mul_right _ (Nat.mul_le_mul_left _ hsplit.2.2)
    have hp16 : (if (splitBillingMonthsByYear govDt m1).2.1 > 0 then
        Nat.min (t1 * (splitBillingMonthsByYear govDt m1).2.1 * feePerTxnMonthHkCents) (priorAnnualCapHkCents - priorYtd)
        else 0) ≤
        (if (splitBillingMonthsByYear govDt m2).2.1 > 0 then
        Nat.min (t1 * (splitBillingMonthsByYear govDt m2).2.1 * feePerTxnMonthHkCents) (priorAnnualCapHkCents - priorYtd)
        else 0) := by
      split
      · split
        · exact min_le_min hc16 (Nat.le_refl _)
        · omega
      · exact Nat.zero_le _
    have hcap17 : (if (splitBillingMonthsByYear govDt m1).2.1 > 0 then priorAnnualCapHkCents else priorAnnualCapHkCents - priorYtd) ≤
        (if (splitBillingMonthsByYear govDt m2).2.1 > 0 then priorAnnualCapHkCents else priorAnnualCapHkCents - priorYtd) := by
      split
      · split
        · exact Nat.le_refl _
        · omega
      · split
        · exact Nat.sub_le _ _
        · exact Nat.le_refl _
    have hp17 : (if (splitBillingMonthsByYear govDt m1).2.2.1 > 0 then
        Nat.min (t1 * (splitBillingMonthsByYear govDt m1).2.2.1 * feePerTxnMonthHkCents)
          (if (splitBillingMonthsByYear govDt m1).2.1 > 0 then priorAnnualCapHkCents else priorAnnualCapHkCents - priorYtd)
        else 0) ≤
        (if (splitBillingMonthsByYear govDt m2).2.2.1 > 0 then
        Nat.min (t1 * (splitBillingMonthsByYear govDt m2).2.2.1 * feePerTxnMonthHkCents)
          (if (splitBillingMonthsByYear govDt m2).2.1 > 0 then priorAnnualCapHkCents else priorAnnualCapHkCents - priorYtd)
        else 0) := by
      by_cases h1 : (splitBillingMonthsByYear govDt m1).2.2.1 > 0
      · have h2 : (splitBillingMonthsByYear govDt m2).2.2.1 > 0 := Nat.lt_of_lt_of_le h1 hsplit.2.1
        simp only [h1, h2, ↓reduceIte]
        exact min_le_min hc17 hcap17
      · simp only [h1, ↓reduceIte]
        exact Nat.zero_le _
    exact Nat.add_le_add (Nat.add_le_add hp16 hp17) hu

theorem evalOtc_reporting_exemption_permanent_loss
    (inp : OtcInput) (hm : inp.mode = .reportingExemption)
    (hloss : inp.everExceeded = true ∨ inp.notionalUsdCents > reportingThresholdUsdCents ∨
      inp.everReported = true ∨ inp.conductedHkNonExempt = true) :
    (evalOtc inp).exemptPersonEligible? = some false ∧
    (evalOtc inp).exemptionPermanentlyLost? = some true ∧
    (evalOtc inp).gracePeriodMonths = reportingGraceMonths := by
  rcases hloss with he | hn | hr | hk
  · simp [evalOtc, hm, he, isExemptPersonEligible]
  · simp [evalOtc, hm, isExemptPersonEligible, reportingThresholdExceeded, hn]
  · simp [evalOtc, hm, hr, isExemptPersonEligible]
  · simp [evalOtc, hm, hk, isExemptPersonEligible]

theorem evalOtc_clearing_exit_strict
    (inp : OtcInput) (hm : inp.mode = .clearingObligation)
    (hfail : inp.clearingAlreadyTriggered = false ∨
      inp.exitCheckMaxPosUsdCents?.getD inp.avgPosUsdCents ≥ clearingExitThresholdUsdCents ∨
      inp.monthsBelowExit < clearingExitConsecMonths ∨
      inp.stayedBelowExit = false ∨
      inp.exitNoticeSubmitted = false) :
    (evalOtc inp).exitedClearing? = some false := by
  rcases hfail with htrig | hpos | hmon | hstay | hno
  · simp [evalOtc, hm, clearingExitEligible, htrig]
  · simp [evalOtc, hm, clearingExitEligible]; intro _ _ hlt; omega
  · simp [evalOtc, hm, clearingExitEligible]; intro _ _ _ hge; omega
  · simp [evalOtc, hm, clearingExitEligible, hstay]
  · simp [evalOtc, hm, hno]

theorem evalOtc_tr_fee_capped_before_2017_07_01
    (inp : OtcInput) (hm : inp.mode = .hktrReportingFee)
    (hlo : ymSerial inp.governingDate ≥ cap571AoStartYm)
    (hhi : ymSerial inp.governingDate < cap571AoCapRemovedYm)
    (hpos : inp.monthsBilled > 0) :
    (evalOtc inp).payableFeeHkCents ≤ 2 * priorAnnualCapHkCents ∧
    ((ymSerial inp.governingDate < cap571Ao2017StartYm ∨
        ymSerial inp.governingDate + 1 - inp.monthsBilled ≥ cap571Ao2017StartYm) →
      (evalOtc inp).payableFeeHkCents ≤ priorAnnualCapHkCents) ∧
    (evalOtc inp).annualCapApplies? = some true := by
  have hmne : (inp.monthsBilled == 0) = false := beq_false_of_ne (by omega)
  have hum_zero : intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571AoCapRemovedYm (ymSerial inp.governingDate) = 0 :=
    intervalOverlap_zero_of_lt hhi
  have hcm_pos : 0 < intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571AoStartYm (cap571Ao2017StartYm - 1) +
      intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571Ao2017StartYm (cap571AoCapRemovedYm - 1) := by
    by_cases h16 : ymSerial inp.governingDate < cap571Ao2017StartYm
    · have hp : 0 < intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571AoStartYm (cap571Ao2017StartYm - 1) := by
        unfold intervalOverlap; dsimp only
        have h1 : Nat.max (ymSerial inp.governingDate + 1 - inp.monthsBilled) cap571AoStartYm ≤ ymSerial inp.governingDate :=
          Nat.max_le.mpr ⟨by omega, hlo⟩
        have h2 : Nat.min (ymSerial inp.governingDate) (cap571Ao2017StartYm - 1) = ymSerial inp.governingDate :=
          Nat.min_eq_left (by omega)
        rw [h2]; split <;> omega
      omega
    · have hp : 0 < intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571Ao2017StartYm (cap571AoCapRemovedYm - 1) := by
        unfold intervalOverlap; dsimp only
        have h1 : Nat.max (ymSerial inp.governingDate + 1 - inp.monthsBilled) cap571Ao2017StartYm ≤ ymSerial inp.governingDate :=
          Nat.max_le.mpr ⟨by omega, by omega⟩
        have h2 : Nat.min (ymSerial inp.governingDate) (cap571AoCapRemovedYm - 1) = ymSerial inp.governingDate :=
          Nat.min_eq_left (by omega)
        rw [h2]; split <;> omega
      omega
  refine ⟨?_, ?_, ?_⟩
  · simp only [evalOtc, hm, calcHktrFee, splitBillingMonthsByYear, hmne, Bool.false_eq_true, ↓reduceIte, hum_zero]
    have hp16 : (if intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571AoStartYm (cap571Ao2017StartYm - 1) > 0 then
        Nat.min (inp.monthEndTxns * intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571AoStartYm (cap571Ao2017StartYm - 1) * feePerTxnMonthHkCents) (priorAnnualCapHkCents - inp.priorYtdFeePaidHkCents)
        else 0) ≤ priorAnnualCapHkCents := by
      split
      · exact Nat.le_trans (Nat.min_le_right _ _) (Nat.sub_le _ _)
      · exact Nat.zero_le _
    have hp17 : (if intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571Ao2017StartYm (cap571AoCapRemovedYm - 1) > 0 then
        Nat.min (inp.monthEndTxns * intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571Ao2017StartYm (cap571AoCapRemovedYm - 1) * feePerTxnMonthHkCents)
          (if intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571AoStartYm (cap571Ao2017StartYm - 1) > 0 then priorAnnualCapHkCents else priorAnnualCapHkCents - inp.priorYtdFeePaidHkCents)
        else 0) ≤ priorAnnualCapHkCents := by
      split
      · apply Nat.le_trans (Nat.min_le_right _ _)
        split
        · exact Nat.le_refl _
        · exact Nat.sub_le _ _
      · exact Nat.zero_le _
    omega
  · intro hsingle
    simp only [evalOtc, hm, calcHktrFee, splitBillingMonthsByYear, hmne, Bool.false_eq_true, ↓reduceIte, hum_zero]
    rcases hsingle with hend16 | hstart17
    · have hc17_zero : intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571Ao2017StartYm (cap571AoCapRemovedYm - 1) = 0 :=
        intervalOverlap_zero_of_lt hend16
      simp only [hc17_zero]
      split
      · simp only [Nat.lt_irrefl, ↓reduceIte, Nat.mul_zero, Nat.add_zero]
        exact Nat.le_trans (Nat.min_le_right _ _) (Nat.sub_le _ _)
      · simp
    · have hc16_zero : intervalOverlap (ymSerial inp.governingDate + 1 - inp.monthsBilled) (ymSerial inp.governingDate) cap571AoStartYm (cap571Ao2017StartYm - 1) = 0 := by
        unfold intervalOverlap; dsimp only
        have h1 : ymSerial inp.governingDate + 1 - inp.monthsBilled ≤ Nat.max (ymSerial inp.governingDate + 1 - inp.monthsBilled) cap571AoStartYm := Nat.le_max_left _ _
        have h2 : Nat.min (ymSerial inp.governingDate) (cap571Ao2017StartYm - 1) ≤ cap571Ao2017StartYm - 1 := Nat.min_le_right _ _
        have hc : 0 < cap571Ao2017StartYm := by decide
        split <;> omega
      simp only [hc16_zero, Nat.lt_irrefl, ↓reduceIte, Nat.zero_add, Nat.mul_zero]
      split
      · exact Nat.le_trans (Nat.min_le_right _ _) (Nat.sub_le _ _)
      · exact Nat.zero_le _
  · simp [evalOtc, hm, calcHktrFee, splitBillingMonthsByYear, hmne, hcm_pos]

/-! ## Strict CLI Parsing & JSON Rendering -/

private def isAllDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all (fun c => c ≥ '0' && c ≤ '9')

private def parseStrictNat (s : String) : Option Nat :=
  if !isAllDigits s then Option.none
  else if s.length > 1 && s.startsWith "0" then Option.none
  else s.toNat?

private def parseNatCli (field s : String) : Except String Nat :=
  match parseStrictNat s with
  | some n => .ok n
  | Option.none => .error s!"Invalid strict non-negative integer for {field}: {s}"

private def parseNatOpt (field s : String) : Except String (Option Nat) :=
  if s == "-" then .ok Option.none
  else
    match parseStrictNat s with
    | some n => .ok (some n)
    | Option.none => .error s!"Invalid strict non-negative integer for {field}: {s}"

private def parseBoolCli (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseBoolOpt (field s : String) : Except String (Option Bool) :=
  if s == "-" then .ok Option.none
  else match s with
    | "true" => .ok (some true)
    | "false" => .ok (some false)
    | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseISOStrict (s : String) : Option YMD :=
  if s.length != 10 then Option.none
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
          isAllDigits yStr && isAllDigits mStr && isAllDigits dStr then
        match yStr.toNat?, mStr.toNat?, dStr.toNat? with
        | some y, some m, some d =>
          let maxDay := daysInMonth y m
          if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
            some { year := y, month := m, day := d }
          else Option.none
        | _, _, _ => Option.none
      else Option.none
    | _ => Option.none

private def parseIsoReq (field s : String) : Except String YMD :=
  match parseISOStrict s with
  | some d => .ok d
  | Option.none => .error s!"Invalid canonical ISO date for {field}: {s}"

private def parseIsoOpt (field s : String) : Except String (Option YMD) :=
  if s == "-" then .ok Option.none
  else
    match parseISOStrict s with
    | some d => .ok (some d)
    | Option.none => .error s!"Invalid canonical ISO date for {field}: {s}"

private def jOptDate : Option YMD → String
  | some d => jStr d.toISO
  | Option.none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | Option.none => "null"

private def jOptStr : Option String → String
  | some s => jStr s
  | Option.none => "null"

def renderOtcJson (r : OtcOutput) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr otcRuleId),
    ("verification_tier", jStr otcVerificationTier),
    ("regime_applied", jStr r.regimeApplied),
    ("mode", jStr r.mode.toSlug),
    ("governing_date", jStr r.governingDate.toISO),
    ("product_class", jOptStr (r.productClass?.map ProductClass.toSlug)),
    ("event_type", jOptStr (r.eventType?.map EventType.toSlug)),
    ("reporting_rewrite_regime", jStr r.reportingRewriteRegime),
    ("reporting_threshold_scope", jOptStr r.reportingThresholdScope?),
    ("reporting_threshold_usd_cents", jNat reportingThresholdUsdCents),
    ("reporting_threshold_exceeded", jOptBool r.reportingThresholdExceeded?),
    ("exempt_person_eligible", jOptBool r.exemptPersonEligible?),
    ("exemption_permanently_lost", jOptBool r.exemptionPermanentlyLost?),
    ("grace_period_months", jNat r.gracePeriodMonths),
    ("grace_period_deadline", jOptDate r.gracePeriodDeadline?),
    ("reporting_deadline_business_days", jNat reportingDeadlineBizDays),
    ("reporting_deadline_ok", jOptBool r.reportingDeadlineOk?),
    ("reporting_business_days_overdue", jNat r.reportingBizDaysOverdue),
    ("rewrite_fields_required", jOptBool r.rewriteFieldsRequired?),
    ("rewrite_fields_ok", jOptBool r.rewriteFieldsOk?),
    ("clearing_threshold_usd_cents", jNat clearingThresholdUsdCents),
    ("clearing_exit_threshold_usd_cents", jNat clearingExitThresholdUsdCents),
    ("calc_period_start_date", jOptDate r.calcPeriodStart?),
    ("calc_period_end_date", jOptDate r.calcPeriodEnd?),
    ("prescribed_day", jOptDate r.prescribedDay?),
    ("clearing_threshold_reached", jOptBool r.clearingThresholdReached?),
    ("exit_eligible", jOptBool r.exitEligible?),
    ("exited_clearing", jOptBool r.exitedClearing?),
    ("prescribed_person_subject_to_clearing", jOptBool r.prescribedPersonSubjectToClearing?),
    ("exemption_applied", jOptBool r.exemptionApplied?),
    ("clearing_required", jOptBool r.clearingRequired?),
    ("clearing_deadline_business_days", jNat clearingDeadlineBizDays),
    ("clearing_deadline_ok", jOptBool r.clearingDeadlineOk?),
    ("clearing_business_days_overdue", jNat r.clearingBizDaysOverdue),
    ("record_retention_years", jNat recordRetentionYears),
    ("record_retention_earliest_destruction_date", jOptDate r.retentionEarliestDestruction?),
    ("tr_fee_regime_active", jOptBool r.trFeeRegimeActive?),
    ("fee_per_txn_month_hk_cents", jNat feePerTxnMonthHkCents),
    ("pre_commencement_months", jNat r.preCommencementMonths),
    ("capped_months", jNat r.cappedMonths),
    ("uncapped_months", jNat r.uncappedMonths),
    ("gross_fee_hk_cents", jNat r.grossFeeHkCents),
    ("annual_cap_applies", jOptBool r.annualCapApplies?),
    ("annual_cap_hk_cents", jNat r.annualCapHkCents),
    ("payable_fee_hk_cents", jNat r.payableFeeHkCents),
    ("all_gates_passed", jBool r.allGatesPassed),
    ("lean_theorems", jArr (otcLeanTheorems.map jStr))
  ]

def runOtcCli (args : List String) : IO UInt32 := do
  match args.take 20, args.drop 20 with
  | [modeStr, govStr, prodStr, notionalStr, everExcStr, everRepStr, condHkStr, startStr,
     evtTypeStr, evtDtStr, repDtStr, repBdStr, utiStr, upiStr, cdeStr, isoXmlStr, matStr,
     cpWinStr, cpYearStr, avgPosStr],
    [alreadyTrigStr, monthsBelowStr, stayedStr,
     exitSubStr, exStr, exNotStr, clrBdStr, txnsStr, monthsBillStr, exitPosStr, priorYtdStr,
     r9SingleStr, r9AggStr, r10PartStr, r10IndepStr] =>
    let res : Except String String := do
      let mode ← match parseMode modeStr with
        | some m => .ok m
        | Option.none => .error s!"Invalid mode: {modeStr}"
      let govDt ← parseIsoReq "governing_date" govStr
      let prod? ← if prodStr == "-" then .ok Option.none
        else match parseProductClass prodStr with
          | some p => .ok (some p)
          | Option.none => .error s!"Invalid product_class: {prodStr}"
      let notional ← parseNatCli "aggregate_outstanding_notional_usd_cents" notionalStr
      if notional > maxAmountBound then .error "aggregate_outstanding_notional_usd_cents out of range"
      let everExc ← parseBoolCli "ever_exceeded_threshold" everExcStr
      let everRep ← parseBoolCli "ever_previously_reported" everRepStr
      let condHk ← parseBoolCli "conducted_in_hk_non_exempt" condHkStr
      let startDt? ← parseIsoOpt "starting_date" startStr
      if mode == .reportingExemption then
        if prod?.isNone then .error "product_class is required for mode='reporting_exemption'"
        match startDt? with
        | some sd => if sd.toKey > govDt.toKey then .error "starting_date must be on or before governing_date"
        | Option.none => pure ()
      let evtType? ← if evtTypeStr == "-" then .ok Option.none
        else match parseEventType evtTypeStr with
          | some e => .ok (some e)
          | Option.none => .error s!"Invalid event_type: {evtTypeStr}"
      let evtDt? ← parseIsoOpt "event_date" evtDtStr
      let repDt? ← parseIsoOpt "report_date" repDtStr
      let repBd ← parseNatCli "business_days_elapsed" repBdStr
      if repBd > maxDaysBound then .error "business_days_elapsed out of range"
      let uti ← parseBoolCli "has_uti" utiStr
      let upi ← parseBoolCli "has_upi" upiStr
      let cde ← parseBoolCli "has_cde" cdeStr
      let isoXml ← parseBoolCli "is_iso20022_xml" isoXmlStr
      let matDt? ← parseIsoOpt "maturity_or_termination_date" matStr
      if mode == .reportingDeadline then
        if evtType?.isNone then .error "event_type is required for mode='reporting_deadline'"
        match evtDt?, repDt? with
        | some ed, some rd =>
          if govDt.toKey < ed.toKey then .error "governing_date must be on or after event_date"
          let edNum := toDayNum ed
          let rdNum := toDayNum rd
          if rdNum < edNum then .error "report_date must be on or after event_date"
          if govDt.toKey < rd.toKey then .error "governing_date must be on or after report_date"
          let maxWd := countWeekdaysAfter edNum rdNum
          if repBd > maxWd then .error s!"business_days_elapsed ({repBd}) cannot exceed weekdays elapsed ({maxWd})"
          match matDt? with
          | some md => if toDayNum md < edNum then .error "maturity_or_termination_date must be on or after event_date"
          | Option.none => pure ()
        | _, _ => .error "event_date and report_date are required for mode='reporting_deadline'"
      let cpWin ← match parseCalcWindow cpWinStr with
        | some w => .ok w
        | Option.none => .error s!"Invalid calc_period_window: {cpWinStr}"
      let cpYear ← parseNatCli "calc_period_year" cpYearStr
      if cpYear < 2016 || cpYear > 2099 then .error "calc_period_year out of range (2016..2099)"
      let avgPos ← parseNatCli "calc_period_avg_position_usd_cents" avgPosStr
      if avgPos > maxAmountBound then .error "calc_period_avg_position_usd_cents out of range"
      let alreadyTrig ← parseBoolCli "clearing_already_triggered" alreadyTrigStr
      let monthsBelow ← parseNatCli "consecutive_months_below_exit_threshold" monthsBelowStr
      if monthsBelow > maxMonthsBelowBound then .error "consecutive_months_below_exit_threshold out of range"
      let stayed ← parseBoolCli "position_stayed_below_exit_since_period" stayedStr
      let exitSub ← parseBoolCli "exit_notice_submitted" exitSubStr
      let exitPos? ← parseNatOpt "exit_check_max_position_usd_cents" exitPosStr
      match exitPos? with
      | some ep => if ep > maxAmountBound then .error "exit_check_max_position_usd_cents out of range"
      | Option.none => pure ()
      let ex ← match parseClearingExemption exStr with
        | some e => .ok e
        | Option.none => .error s!"Invalid clearing_exemption: {exStr}"
      let exNot ← parseBoolCli "exemption_notice_filed" exNotStr
      let clrBd ← parseNatCli "clearing_business_days_elapsed" clrBdStr
      if clrBd > maxDaysBound then .error "clearing_business_days_elapsed out of range"
      let r9Single? ← parseNatOpt "r9_max_single_jurisdiction_share_bps" r9SingleStr
      match r9Single? with
      | some v => if v > maxBpsBound then .error "r9_max_single_jurisdiction_share_bps out of range"
      | Option.none => pure ()
      let r9Agg? ← parseNatOpt "r9_aggregate_jurisdictions_share_bps" r9AggStr
      match r9Agg? with
      | some v => if v > maxBpsBound then .error "r9_aggregate_jurisdictions_share_bps out of range"
      | Option.none => pure ()
      let r10Part? ← parseNatOpt "r10_compression_participants" r10PartStr
      match r10Part? with
      | some v => if v > maxCountBound then .error "r10_compression_participants out of range"
      | Option.none => pure ()
      let r10Indep? ← parseBoolOpt "r10_independent_operator" r10IndepStr
      if mode == .clearingObligation then
        let (cpStart, _, _) := schedule2Dates cpWin cpYear
        if cpStart.toKey < cap571AnFirstCalcStart.toKey then
          .error "First Cap. 571AN Schedule 2 calculation period started 2016-09-01"
        if govDt.toKey < cpStart.toKey then
          .error "governing_date must be on or after calc_period_start_date"
        if !alreadyTrig && (monthsBelow > 0 || stayed || exitSub || exitPos?.isSome) then
          .error "Exit fields require clearing_already_triggered=true"
        if ex != .exemptAffiliateR8 && ex != .designatedJurisdictionR9 && exNot then
          .error "exemption_notice_filed=true is only valid for clearing_exemption='exempt_affiliate_r8' or 'designated_jurisdiction_r9'"
        if (r9Single?.isSome || r9Agg?.isSome) && ex != .designatedJurisdictionR9 then
          .error "Rule 9 share fields are only valid for clearing_exemption='designated_jurisdiction_r9'"
        if ex == .designatedJurisdictionR9 then
          match r9Single?, r9Agg? with
          | some s, some a =>
            if a < s then .error "r9_aggregate_jurisdictions_share_bps must be >= r9_max_single_jurisdiction_share_bps"
          | Option.none, Option.none =>
            if exNot then .error "designated_jurisdiction_r9 with exemption_notice_filed=true requires r9_max_single_jurisdiction_share_bps and r9_aggregate_jurisdictions_share_bps"
          | _, _ =>
            .error "r9_max_single_jurisdiction_share_bps and r9_aggregate_jurisdictions_share_bps must be supplied together"
        if (r10Part?.isSome || r10Indep?.isSome) && ex != .portfolioCompressionR10 then
          .error "Rule 10 compression fields are only valid for clearing_exemption='portfolio_compression_r10'"
        if ex == .portfolioCompressionR10 && (r10Part?.isNone || r10Indep?.isNone) then
          .error "portfolio_compression_r10 requires r10_compression_participants and r10_independent_operator"
        match matDt? with
        | some md => if md.toKey < cpStart.toKey then .error "maturity_or_termination_date must be on or after calc_period_start_date"
        | Option.none => pure ()
      let txns ← parseNatCli "month_end_outstanding_transactions" txnsStr
      if txns > maxCountBound then .error "month_end_outstanding_transactions out of range"
      let monthsBill ← parseNatCli "months_billed" monthsBillStr
      if monthsBill < 1 || monthsBill > 12 then .error "months_billed out of range (1..12)"
      let priorYtd ← parseNatCli "prior_ytd_fee_paid_hk_cents" priorYtdStr
      if priorYtd > maxAmountBound then .error "prior_ytd_fee_paid_hk_cents out of range"
      if mode == .hktrReportingFee then
        let (_, c16, c17, _) := splitBillingMonthsByYear govDt monthsBill
        if c16 + c17 == 0 && priorYtd > 0 then
          .error "prior_ytd_fee_paid_hk_cents > 0 is only valid when the billing window includes capped months (2016-05..2017-06)"
      .ok (renderOtcJson (evalOtc {
        mode := mode
        governingDate := govDt
        productClass? := prod?
        notionalUsdCents := notional
        everExceeded := everExc
        everReported := everRep
        conductedHkNonExempt := condHk
        startingDate? := startDt?
        eventType? := evtType?
        eventDate? := evtDt?
        reportDate? := repDt?
        reportingBizDays := repBd
        hasUti := uti
        hasUpi := upi
        hasCde := cde
        isIso20022Xml := isoXml
        maturityDate? := matDt?
        calcWindow := cpWin
        calcYear := cpYear
        avgPosUsdCents := avgPos
        clearingAlreadyTriggered := alreadyTrig
        monthsBelowExit := monthsBelow
        stayedBelowExit := stayed
        exitNoticeSubmitted := exitSub
        clearingExemption := ex
        exemptionNoticeFiled := exNot
        clearingBizDays := clrBd
        monthEndTxns := txns
        monthsBilled := monthsBill
        exitCheckMaxPosUsdCents? := exitPos?
        priorYtdFeePaidHkCents := priorYtd
        r9SingleBps? := r9Single?
        r9AggBps? := r9Agg?
        r10Participants? := r10Part?
        r10IndepOp? := r10Indep?
      }))
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _, _ =>
    IO.eprintln "Usage: hk-rules cap571-otc-derivatives <35 positional args>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap571-otc-derivatives", runOtcCli)
]

end HKRules.Rules.SFC.OtcDerivativesReportingClearing
