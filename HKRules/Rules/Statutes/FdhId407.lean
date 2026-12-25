/-
  HKRules.Rules.Statutes.FdhId407
  Clean-room formalization of Hong Kong Foreign Domestic Helpers (ID 407 standard contract):
  - Five dated Minimum Allowable Wage (MAW) and food allowance schedules (2022-10-01 to 2026-10-03),
    ImmD grace-period submission routing, Cap. 608 s. 7(3) SMW exemption (live-in only),
    Cap. 485 Sch. 1 Part 2 item 1 MPF exemption, and dated-schedule coverage guard (covered_until 2027-09-27).
  - End-of-contract entitlements across all 9 statutory reasons: Cap. 57 s. 6(4) month-of-notice end date,
    s. 7 half-up payment in lieu of notice, single-tranche SP/LSP with zero May 2025 split (s. 31ZEA(2)(c))
    and zero MPF offset, HK$100/day travel allowance (Clause 7), Clause 14 death exception, and 7-day / 14-day
    immigration notice / stay deadlines (Clause 12).
  - Cap. 57 s. 57 and Cap. 57A Sch. 2 Part II 10% employment-agency commission ceiling.
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap57.SeveranceLsp

namespace HKRules.Rules.Statutes.FdhId407

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover
open HKRules.Rules.Cap57.SeveranceLsp

/-! ## Statutory Constants & Dated Schedules -/

def maxCents : Cents := 1000000000
def minEmploymentDateKey : Nat := 19700101
def maxDateKey : Nat := 20991231
def minScheduleDateKey : Nat := 20221001
def coveredUntilDate : YMD := { year := 2027, month := 9, day := 27 }
def fdhDatedSchedule : DatedSchedule := {
  coveredFrom? := none
  coveredUntil := coveredUntilDate
  coverageKind := .annualReview
}

def dailyTravelAllowanceCents : Cents := 10000
def immigrationNoticeDays : Nat := 7
def stayAfterTerminationDays : Nat := 14
def agencyCommissionPercent : Nat := 10
def minTravelDays : Nat := 1
def maxTravelDays : Nat := 30

structure FdhScheduleRow where
  signedFrom : YMD
  monthlyWageCents : Cents
  monthlyFoodAllowanceCents : Cents
  earlierContractsReceivedBy : YMD
  deriving Repr, DecidableEq

def sched2022 : FdhScheduleRow :=
  { signedFrom := { year := 2022, month := 10, day := 1 },
    monthlyWageCents := 473000,
    monthlyFoodAllowanceCents := 119600,
    earlierContractsReceivedBy := { year := 2022, month := 10, day := 28 } }

def sched2023 : FdhScheduleRow :=
  { signedFrom := { year := 2023, month := 9, day := 30 },
    monthlyWageCents := 487000,
    monthlyFoodAllowanceCents := 123600,
    earlierContractsReceivedBy := { year := 2023, month := 10, day := 27 } }

def sched2024 : FdhScheduleRow :=
  { signedFrom := { year := 2024, month := 9, day := 28 },
    monthlyWageCents := 499000,
    monthlyFoodAllowanceCents := 123600,
    earlierContractsReceivedBy := { year := 2024, month := 10, day := 25 } }

def sched2025 : FdhScheduleRow :=
  { signedFrom := { year := 2025, month := 9, day := 30 },
    monthlyWageCents := 510000,
    monthlyFoodAllowanceCents := 123600,
    earlierContractsReceivedBy := { year := 2025, month := 10, day := 27 } }

def sched2026 : FdhScheduleRow :=
  { signedFrom := { year := 2026, month := 10, day := 3 },
    monthlyWageCents := 522000,
    monthlyFoodAllowanceCents := 123600,
    earlierContractsReceivedBy := { year := 2026, month := 10, day := 30 } }

def ruleIdContractCheck : String := "fdh.id407_contract_check"
def ruleIdEndOfContract : String := "fdh.id407_end_of_contract"
def ruleIdAgencyFee : String := "cap57a.agency_commission"

def sectionContractCheck : String := "ID 407 clauses 3 and 5"
def sectionEndOfContract : String := "ID 407 clauses 7, 10 to 12 and 14, Cap. 57 ss. 6 to 8A, 31B and 31R"
def sectionAgencyFee : String := "Cap. 57 s. 57 and Cap. 57A Sch. 2 Part II"

def contractLeanTheorems : List String := [
  "HKRules.Rules.Statutes.FdhId407.fdh_schedule_on_monotone_wage",
  "HKRules.Rules.Statutes.FdhId407.fdh_schedule_on_monotone_food",
  "HKRules.Rules.Statutes.FdhId407.fdh_contract_meets_minimums_iff",
  "HKRules.Rules.Statutes.FdhId407.fdh_contract_exemptions_live_in_and_mpf",
  "HKRules.Rules.Statutes.FdhId407.fdh_contract_late_only_when_below_current_minimums",
  "HKRules.Rules.Statutes.FdhId407.fdh_contract_tier_stepdown_honesty"
]

def endLeanTheorems : List String := [
  "HKRules.Rules.Statutes.FdhId407.fdh_month_of_notice_ends_strictly_after_given",
  "HKRules.Rules.Statutes.FdhId407.fdh_pay_in_lieu_bounds_and_served",
  "HKRules.Rules.Statutes.FdhId407.fdh_cap57_payment_zero_offset_and_390k_cap",
  "HKRules.Rules.Statutes.FdhId407.fdh_cap57_payment_monotone_in_wages",
  "HKRules.Rules.Statutes.FdhId407.fdh_employer_pays_conservation",
  "HKRules.Rules.Statutes.FdhId407.fdh_helper_died_clause14_zero_travel",
  "HKRules.Rules.Statutes.FdhId407.fdh_early_termination_notice_deadlines",
  "HKRules.Rules.Statutes.FdhId407.fdh_end_tier_stepdown_honesty"
]

def agencyLeanTheorems : List String := [
  "HKRules.Rules.Statutes.FdhId407.fdh_agency_commission_cap_and_conservation",
  "HKRules.Rules.Statutes.FdhId407.fdh_agency_commission_monotone_in_wages"
]

/-! ## Mode 1: Contract Check (MAW, Food Allowance, ImmD Cutoff & Exemptions) -/

/-- Latest schedule whose `signedFrom` is on or before `d` (clamped at `sched2022` for earlier keys). -/
def scheduleOn (d : YMD) : FdhScheduleRow :=
  let k := d.toKey
  if k ≥ 20261003 then sched2026
  else if k ≥ 20250930 then sched2025
  else if k ≥ 20240928 then sched2024
  else if k ≥ 20230930 then sched2023
  else sched2022

/-- First schedule strictly after `signed`, if any. -/
def nextScheduleAfter (signed : YMD) : Option FdhScheduleRow :=
  let k := signed.toKey
  if k < 20230930 then some sched2023
  else if k < 20240928 then some sched2024
  else if k < 20250930 then some sched2025
  else if k < 20261003 then some sched2026
  else none

inductive SubmissionStatus where
  | noDeadline
  | inTime
  | lateButMeetsCurrentMinimums
  | late
  deriving Repr, DecidableEq

def SubmissionStatus.toSlug : SubmissionStatus → String
  | .noDeadline => "no_deadline"
  | .inTime => "in_time"
  | .lateButMeetsCurrentMinimums => "late_but_meets_current_minimums"
  | .late => "late"

structure ContractCheckInput where
  signedDate : YMD
  contractWagesCents : Cents
  foodProvided : Bool
  foodAllowanceCents : Option Cents
  livesInFreeOfCharge : Bool
  immigrationReceivedDate : Option YMD
  deriving Repr, DecidableEq

structure ContractCheckResult where
  signedDate : YMD
  minimumWageCents : Cents
  wageShortfallCents : Cents
  minimumFoodAllowanceCents : Cents
  foodAllowanceShortfallCents : Cents
  meetsMinimums : Bool
  statutoryMinimumWageApplies : Bool
  mpfContributionsRequired : Bool
  submissionStatus : Option SubmissionStatus
  submissionDeadline : Option YMD
  currentMinimumWageCents : Option Cents
  checkedDate : YMD
  scheduleCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def shortfallsFor (row : FdhScheduleRow) (wages : Cents) (allowance : Option Cents) : Cents × Cents :=
  let wageShort := row.monthlyWageCents - wages
  let foodShort :=
    match allowance with
    | none => 0
    | some a => row.monthlyFoodAllowanceCents - a
  (wageShort, foodShort)

def contractVerificationTier (subStatus : Option SubmissionStatus) (checkedDate : YMD) :
    VerificationTier :=
  let baseTier : VerificationTier :=
    match subStatus with
    | some .late => .tier1OfficialVectors
    | _ => .tier3Lean4Proved
  stepDownIfPast fdhDatedSchedule checkedDate baseTier

def evalContractCheckCore (inp : ContractCheckInput) : ContractCheckResult :=
  let row := scheduleOn inp.signedDate
  let (wageShort, foodShort) := shortfallsFor row inp.contractWagesCents inp.foodAllowanceCents
  let meets := (wageShort == 0) && (foodShort == 0)
  let smwApplies := !inp.livesInFreeOfCharge
  let checked :=
    match inp.immigrationReceivedDate with
    | some r => r
    | none => inp.signedDate
  let (subStatus, subDeadline, curMinWage) :=
    match inp.immigrationReceivedDate with
    | none => (none, none, none)
    | some received =>
      let curRow := scheduleOn received
      let (curWageShort, curFoodShort) :=
        shortfallsFor curRow inp.contractWagesCents inp.foodAllowanceCents
      match nextScheduleAfter inp.signedDate with
      | none => (some .noDeadline, none, some curRow.monthlyWageCents)
      | some later =>
        if received.toKey < later.signedFrom.toKey then
          (some .noDeadline, none, some curRow.monthlyWageCents)
        else if received.toKey ≤ later.earlierContractsReceivedBy.toKey then
          (some .inTime, some later.earlierContractsReceivedBy, some curRow.monthlyWageCents)
        else if curWageShort == 0 && curFoodShort == 0 then
          (some .lateButMeetsCurrentMinimums,
            some later.earlierContractsReceivedBy,
            some curRow.monthlyWageCents)
        else
          (some .late,
            some later.earlierContractsReceivedBy,
            some curRow.monthlyWageCents)
  let covComplete := fdhDatedSchedule.inCoverage checked
  let tier := contractVerificationTier subStatus checked
  {
    signedDate := inp.signedDate
    minimumWageCents := row.monthlyWageCents
    wageShortfallCents := wageShort
    minimumFoodAllowanceCents := row.monthlyFoodAllowanceCents
    foodAllowanceShortfallCents := foodShort
    meetsMinimums := meets
    statutoryMinimumWageApplies := smwApplies
    mpfContributionsRequired := false
    submissionStatus := subStatus
    submissionDeadline := subDeadline
    currentMinimumWageCents := curMinWage
    checkedDate := checked
    scheduleCoverageComplete := covComplete
    verificationTier := tier
  }

/-! ## Mode 2: End of Contract (Notice, SP/LSP Zero Offset, Travel & ImmD Deadlines) -/

inductive EndReason where
  | expiredNotRenewed
  | renewalOfferUnreasonablyRefused
  | endedByEmployer
  | dismissedForSeriousMisconduct
  | endedByHelper
  | helperLeftOverEmployerConduct
  | helperCertifiedPermanentlyUnfit
  | endedByHelperAged65
  | helperDied
  deriving Repr, DecidableEq

def EndReason.toSlug : EndReason → String
  | .expiredNotRenewed => "expired_not_renewed"
  | .renewalOfferUnreasonablyRefused => "renewal_offer_unreasonably_refused"
  | .endedByEmployer => "ended_by_employer"
  | .dismissedForSeriousMisconduct => "dismissed_for_serious_misconduct"
  | .endedByHelper => "ended_by_helper"
  | .helperLeftOverEmployerConduct => "helper_left_over_employer_conduct"
  | .helperCertifiedPermanentlyUnfit => "helper_certified_permanently_unfit"
  | .endedByHelperAged65 => "ended_by_helper_aged_65"
  | .helperDied => "helper_died"

def parseEndReason (s : String) : Option EndReason :=
  match s with
  | "expired_not_renewed" => some .expiredNotRenewed
  | "renewal_offer_unreasonably_refused" => some .renewalOfferUnreasonablyRefused
  | "ended_by_employer" => some .endedByEmployer
  | "dismissed_for_serious_misconduct" => some .dismissedForSeriousMisconduct
  | "ended_by_helper" => some .endedByHelper
  | "helper_left_over_employer_conduct" => some .helperLeftOverEmployerConduct
  | "helper_certified_permanently_unfit" => some .helperCertifiedPermanentlyUnfit
  | "ended_by_helper_aged_65" => some .endedByHelperAged65
  | "helper_died" => some .helperDied
  | _ => none

inductive PaymentClass where
  | none
  | dismissed
  | ownRight
  deriving Repr, DecidableEq

inductive NoticeParty where
  | employer
  | helper
  deriving Repr, DecidableEq

def NoticeParty.toSlug : NoticeParty → String
  | .employer => "employer"
  | .helper => "helper"

def EndReason.paymentClass : EndReason → PaymentClass
  | .expiredNotRenewed => .dismissed
  | .renewalOfferUnreasonablyRefused => .none
  | .endedByEmployer => .dismissed
  | .dismissedForSeriousMisconduct => .none
  | .endedByHelper => .none
  | .helperLeftOverEmployerConduct => .dismissed
  | .helperCertifiedPermanentlyUnfit => .ownRight
  | .endedByHelperAged65 => .ownRight
  | .helperDied => .ownRight

def EndReason.noticeParty : EndReason → Option NoticeParty
  | .endedByEmployer => some .employer
  | .endedByHelper => some .helper
  | .endedByHelperAged65 => some .helper
  | _ => none

def EndReason.isEarly : EndReason → Bool
  | .expiredNotRenewed => false
  | .renewalOfferUnreasonablyRefused => false
  | _ => true

def EndReason.asksRedundancy : EndReason → Bool
  | .expiredNotRenewed => true
  | .endedByEmployer => true
  | .helperLeftOverEmployerConduct => true
  | _ => false

inductive Cap57PaymentKind where
  | none
  | severancePayment
  | longServicePayment
  deriving Repr, DecidableEq

def Cap57PaymentKind.toSlug : Cap57PaymentKind → String
  | .none => "none"
  | .severancePayment => "severance_payment"
  | .longServicePayment => "long_service_payment"

/-- Cap. 57 s. 6(4): day before the same date next month, or the last day of next month
    if no such date exists or if notice was given on the last day of a month. -/
def monthOfNoticeEnds (noticeDt : YMD) : YMD :=
  let nextYear := if noticeDt.month == 12 then noticeDt.year + 1 else noticeDt.year
  let nextMonth := if noticeDt.month == 12 then 1 else noticeDt.month + 1
  let lastDayNext := daysInMonth nextYear nextMonth
  if noticeDt.day > lastDayNext || noticeDt.day == daysInMonth noticeDt.year noticeDt.month then
    { year := nextYear, month := nextMonth, day := lastDayNext }
  else if noticeDt.day == 1 then
    { year := noticeDt.year, month := noticeDt.month, day := daysInMonth noticeDt.year noticeDt.month }
  else
    { year := nextYear, month := nextMonth, day := noticeDt.day - 1 }

/-- Half-up rounding for s. 7 payment in lieu of unexpired notice. -/
def payInLieuHalfUp (averageMonthlyWagesCents unexpiredDays totalNoticeDays : Nat) : Cents :=
  if totalNoticeDays == 0 then
    0
  else
    (2 * averageMonthlyWagesCents * unexpiredDays + totalNoticeDays) / (2 * totalNoticeDays)

/-- Single-tranche FDH SP/LSP formula with zero May 2025 split (Cap. 57 s. 31ZEA(2)(c))
    and HK$390,000 aggregate ceiling (Seventh Schedule Table A). -/
def fdhCap57AmountCents (monthlyWageCents : Cents) (since lastDay : YMD) : Cents :=
  let svc := splitServiceYearsDays since (addDays lastDay 1)
  min (trancheSpLspCents monthlyWageCents svc.1 svc.2.1 svc.2.2) spLspMaxTotalCents

structure EndOfContractInput where
  reason : EndReason
  redundancy : Bool
  aged65OrCertifiedUnfit : Bool
  employedSince : YMD
  lastDay : YMD
  lastMonthWagesCents : Cents
  averageMonthlyWagesCents : Cents
  noticeGivenDate : Option YMD
  travelDays : Nat
  deriving Repr, DecidableEq

structure EndOfContractResult where
  reason : EndReason
  noticeRequiredFrom : Option NoticeParty
  noticeEnds : Option YMD
  payInsteadOfNoticeCents : Cents
  payInsteadOfNoticeFrom : Option NoticeParty
  cap57Payment : Cap57PaymentKind
  cap57PaymentCents : Cents
  mpfOffsetCents : Cents
  returnPassageDue : Bool
  travelAllowanceCents : Cents
  employerPaysCents : Cents
  notifyImmigrationBy : Option YMD
  helperMayStayUntil : Option YMD
  deriving Repr, DecidableEq

private def cap57PairFor (since lastDay : YMD) (redundancy : Bool) (wages : Cents) :
    Cap57PaymentKind × Cents :=
  let serviceYears := (splitServiceYearsDays since (addDays lastDay 1)).1
  let reqYears := if redundancy then 2 else 5
  if serviceYears ≥ reqYears then
    let kind := if redundancy then Cap57PaymentKind.severancePayment
                else Cap57PaymentKind.longServicePayment
    (kind, fdhCap57AmountCents wages since lastDay)
  else
    (Cap57PaymentKind.none, 0)

def evalEndOfContractCore (inp : EndOfContractInput) : EndOfContractResult :=
  let party := inp.reason.noticeParty
  let (noticeEnds, inLieu) :=
    match inp.noticeGivenDate with
    | some noticeDt =>
      let ends := monthOfNoticeEnds noticeDt
      let unexpired := toDayNum ends - toDayNum inp.lastDay
      let days := (toDayNum ends - toDayNum noticeDt) + 1
      (some ends, payInLieuHalfUp inp.averageMonthlyWagesCents unexpired days)
    | none =>
      match party with
      | some _ => (none, inp.averageMonthlyWagesCents)
      | none => (none, 0)
  let inLieuFrom := if inLieu == 0 then none else party
  let ownRight := (inp.reason.paymentClass == PaymentClass.ownRight) || inp.aged65OrCertifiedUnfit
  let (payment, amount) :=
    if inp.reason.paymentClass != PaymentClass.none || ownRight then
      cap57PairFor inp.employedSince inp.lastDay inp.redundancy inp.lastMonthWagesCents
    else
      (Cap57PaymentKind.none, 0)
  let died := inp.reason == EndReason.helperDied
  let travel := if died then 0 else inp.travelDays * dailyTravelAllowanceCents
  let byEmployer :=
    match party with
    | some .employer => inLieu
    | _ => 0
  let notifyBy :=
    if inp.reason.isEarly then some (addDays inp.lastDay immigrationNoticeDays) else none
  let stayUntil :=
    if inp.reason.isEarly && !died then some (addDays inp.lastDay stayAfterTerminationDays) else none
  {
    reason := inp.reason
    noticeRequiredFrom := party
    noticeEnds := noticeEnds
    payInsteadOfNoticeCents := inLieu
    payInsteadOfNoticeFrom := inLieuFrom
    cap57Payment := payment
    cap57PaymentCents := amount
    mpfOffsetCents := 0
    returnPassageDue := !died
    travelAllowanceCents := travel
    employerPaysCents := byEmployer + amount + travel
    notifyImmigrationBy := notifyBy
    helperMayStayUntil := stayUntil
  }

/-- Notice was given, and the employment ended before a month of notice would have. The result assumes a full month (s. 7(2)),
    but shorter notice may cost a full month's wages (s. 8A(1)). -/
def endedWithinMonthOfNotice (inp : EndOfContractInput) : Bool :=
  match inp.noticeGivenDate with
  | some noticeDt => decide (inp.lastDay.toKey < (monthOfNoticeEnds noticeDt).toKey)
  | none => false

/-- The model does not take the length of the notice as it was given. The result fits exactly a month of notice, so it is Tier 3
    only if the employment ended on the last day of that month, or if no notice was given. -/
def endVerificationTier (inp : EndOfContractInput) : VerificationTier :=
  match inp.noticeGivenDate with
  | some noticeDt =>
    if inp.lastDay.toKey == (monthOfNoticeEnds noticeDt).toKey then .tier3Lean4Proved else .tier1OfficialVectors
  | none => .tier3Lean4Proved

/-! ## Mode 3: Agency Commission (Cap. 57 s. 57 / Cap. 57A Sch. 2 Part II) -/

structure AgencyFeeResult where
  maximumCommissionCents : Cents
  excessCents : Cents
  withinLimit : Bool
  deriving Repr, DecidableEq

def evalAgencyFeeCore (firstMonthWagesCents chargedToHelperCents : Cents) : AgencyFeeResult :=
  let limit := firstMonthWagesCents * agencyCommissionPercent / 100
  {
    maximumCommissionCents := limit
    excessCents := chargedToHelperCents - limit
    withinLimit := decide (chargedToHelperCents ≤ limit)
  }

/-! ## Constructive Kernel Theorems -/

/-- Wage floor across the 5 dated schedules is monotonically non-decreasing in date order. -/
theorem fdh_schedule_on_monotone_wage (d₁ d₂ : YMD) (h : d₁.toKey ≤ d₂.toKey) :
    (scheduleOn d₁).monthlyWageCents ≤ (scheduleOn d₂).monthlyWageCents := by
  unfold scheduleOn
  dsimp only
  by_cases a1 : d₁.toKey ≥ 20261003
  · simp [a1, show d₂.toKey ≥ 20261003 by omega]
  · by_cases a2 : d₂.toKey ≥ 20261003
    · simp only [a1, a2, ↓reduceIte]; split <;> (try split) <;> (try split) <;> decide
    · by_cases b1 : d₁.toKey ≥ 20250930
      · simp [a1, a2, b1, show d₂.toKey ≥ 20250930 by omega]
      · by_cases b2 : d₂.toKey ≥ 20250930
        · simp only [a1, a2, b1, b2, ↓reduceIte]; split <;> (try split) <;> decide
        · by_cases c1 : d₁.toKey ≥ 20240928
          · simp [a1, a2, b1, b2, c1, show d₂.toKey ≥ 20240928 by omega]
          · by_cases c2 : d₂.toKey ≥ 20240928
            · simp only [a1, a2, b1, b2, c1, c2, ↓reduceIte]; split <;> decide
            · by_cases e1 : d₁.toKey ≥ 20230930
              · simp [a1, a2, b1, b2, c1, c2, e1, show d₂.toKey ≥ 20230930 by omega]
              · simp only [a1, a2, b1, b2, c1, c2, e1, ↓reduceIte]; split <;> decide

/-- Food allowance floor across the 5 dated schedules is monotonically non-decreasing in date order. -/
theorem fdh_schedule_on_monotone_food (d₁ d₂ : YMD) (h : d₁.toKey ≤ d₂.toKey) :
    (scheduleOn d₁).monthlyFoodAllowanceCents ≤ (scheduleOn d₂).monthlyFoodAllowanceCents := by
  unfold scheduleOn
  dsimp only
  by_cases a1 : d₁.toKey ≥ 20261003
  · simp [a1, show d₂.toKey ≥ 20261003 by omega]
  · by_cases a2 : d₂.toKey ≥ 20261003
    · simp only [a1, a2, ↓reduceIte]; split <;> (try split) <;> (try split) <;> decide
    · by_cases b1 : d₁.toKey ≥ 20250930
      · simp [a1, a2, b1, show d₂.toKey ≥ 20250930 by omega]
      · by_cases b2 : d₂.toKey ≥ 20250930
        · simp only [a1, a2, b1, b2, ↓reduceIte]; split <;> (try split) <;> decide
        · by_cases c1 : d₁.toKey ≥ 20240928
          · simp [a1, a2, b1, b2, c1, show d₂.toKey ≥ 20240928 by omega]
          · by_cases c2 : d₂.toKey ≥ 20240928
            · simp only [a1, a2, b1, b2, c1, c2, ↓reduceIte]; split <;> decide
            · by_cases e1 : d₁.toKey ≥ 20230930
              · simp [a1, a2, b1, b2, c1, c2, e1, show d₂.toKey ≥ 20230930 by omega]
              · simp only [a1, a2, b1, b2, c1, c2, e1, ↓reduceIte]; split <;> decide

/-- `meetsMinimums` holds iff contract wages meet the floor and any stated food allowance meets its floor. -/
theorem fdh_contract_meets_minimums_iff (inp : ContractCheckInput) :
    (evalContractCheckCore inp).meetsMinimums = true ↔
      (scheduleOn inp.signedDate).monthlyWageCents ≤ inp.contractWagesCents ∧
        (∀ a, inp.foodAllowanceCents = some a →
          (scheduleOn inp.signedDate).monthlyFoodAllowanceCents ≤ a) := by
  unfold evalContractCheckCore shortfallsFor
  cases hFood : inp.foodAllowanceCents with
  | none =>
    simp only [Bool.and_eq_true, beq_iff_eq, and_true, Nat.sub_eq_zero_iff_le]
    constructor
    · intro hw
      exact ⟨hw, fun _ ha => by cases ha⟩
    · intro ⟨hw, _⟩
      exact hw
  | some a =>
    simp only [Bool.and_eq_true, beq_iff_eq, Nat.sub_eq_zero_iff_le]
    constructor
    · intro ⟨hw, hf⟩
      exact ⟨hw, fun a' ha' => by cases ha'; exact hf⟩
    · intro ⟨hw, hf⟩
      exact ⟨hw, hf a rfl⟩

/-- MPF is never required for domestic employees (Cap. 485 Sch. 1 Part 2 item 1), while Cap. 608
    SMW applies iff the helper does not live in free of charge (s. 7(3)). -/
theorem fdh_contract_exemptions_live_in_and_mpf (inp : ContractCheckInput) :
    (evalContractCheckCore inp).mpfContributionsRequired = false ∧
      ((evalContractCheckCore inp).statutoryMinimumWageApplies = true ↔
        inp.livesInFreeOfCharge = false) := by
  unfold evalContractCheckCore
  dsimp only
  constructor
  · rfl
  · cases inp.livesInFreeOfCharge <;> simp

/-- `submissionStatus = late` occurs only when the contract falls short of the minimums at receipt,
    while `lateButMeetsCurrentMinimums` guarantees both shortfalls at receipt are zero. -/
theorem fdh_contract_late_only_when_below_current_minimums
    (inp : ContractCheckInput) (received : YMD)
    (hRecv : inp.immigrationReceivedDate = some received) :
    ((evalContractCheckCore inp).submissionStatus = some .late →
      let (ws, fs) := shortfallsFor (scheduleOn received) inp.contractWagesCents inp.foodAllowanceCents
      0 < ws ∨ 0 < fs) ∧
    ((evalContractCheckCore inp).submissionStatus = some .lateButMeetsCurrentMinimums →
      shortfallsFor (scheduleOn received) inp.contractWagesCents inp.foodAllowanceCents = (0, 0)) := by
  unfold evalContractCheckCore
  dsimp only
  rw [hRecv]
  dsimp only
  cases nextScheduleAfter inp.signedDate with
  | none =>
    simp
  | some later =>
    dsimp only
    by_cases h1 : received.toKey < later.signedFrom.toKey
    · simp [h1]
    · by_cases h2 : received.toKey ≤ later.earlierContractsReceivedBy.toKey
      · simp [h1, h2]
      · cases hS : shortfallsFor (scheduleOn received) inp.contractWagesCents inp.foodAllowanceCents with
        | mk ws fs =>
          by_cases hZ : (ws == 0 && fs == 0) = true
          · rw [ite_eq_right h1, ite_eq_right h2, ite_eq_left hZ]
            simp only [Bool.and_eq_true, beq_iff_eq] at hZ
            constructor
            · intro h; cases h
            · intro _; exact Prod.ext hZ.1 hZ.2
          · rw [ite_eq_right h1, ite_eq_right h2, ite_eq_right hZ]
            constructor
            · intro _
              by_cases hw : ws = 0
              · by_cases hf : fs = 0
                · simp [hw, hf] at hZ
                · exact Or.inr (Nat.pos_of_ne_zero hf)
              · exact Or.inl (Nat.pos_of_ne_zero hw)
            · intro h; cases h

/-- `contractVerificationTier` steps down to `tier1OfficialVectors` whenever the submission is late
    or the checked date lies past `2027-09-27`, and never exceeds `tier3Lean4Proved`. -/
theorem fdh_contract_tier_stepdown_honesty (subStatus : Option SubmissionStatus) (checked : YMD) :
    (subStatus = some .late → contractVerificationTier subStatus checked = .tier1OfficialVectors) ∧
    (coveredUntilDate.toKey < checked.toKey →
      contractVerificationTier subStatus checked = .tier1OfficialVectors) ∧
    (contractVerificationTier subStatus checked).rank ≤ VerificationTier.tier3Lean4Proved.rank := by
  unfold contractVerificationTier
  refine ⟨?_, ?_, ?_⟩
  · intro hLate
    rw [hLate]
    unfold stepDownIfPast
    cases fdhDatedSchedule.inCoverage checked <;> rfl
  · intro hPast
    exact stepDownIfPast_tier1_when_outside_coverage fdhDatedSchedule checked _ (Or.inl hPast)
  · have hStep := stepDownIfPast_never_upgrades fdhDatedSchedule checked
      (match subStatus with | some .late => .tier1OfficialVectors | _ => .tier3Lean4Proved)
    cases subStatus with
    | none => exact hStep
    | some s =>
      cases s <;> exact Nat.le_trans hStep (by decide)

/-- `endVerificationTier` stays at `tier3Lean4Proved` exactly when no notice was given or `lastDay` is the last day of a month of
    notice. Otherwise it is `tier1OfficialVectors`, so every case that `endedWithinMonthOfNotice` flags steps down. -/
theorem fdh_end_tier_stepdown_honesty (inp : EndOfContractInput) :
    (endVerificationTier inp = .tier3Lean4Proved ↔
      ∀ noticeDt, inp.noticeGivenDate = some noticeDt →
        inp.lastDay.toKey = (monthOfNoticeEnds noticeDt).toKey) ∧
    (endVerificationTier inp ≠ .tier3Lean4Proved →
      endVerificationTier inp = .tier1OfficialVectors) ∧
    (endedWithinMonthOfNotice inp = true →
      endVerificationTier inp = .tier1OfficialVectors) := by
  unfold endVerificationTier endedWithinMonthOfNotice
  cases inp.noticeGivenDate with
  | none => simp
  | some noticeDt =>
    by_cases h : inp.lastDay.toKey = (monthOfNoticeEnds noticeDt).toKey
    · simp [h]
    · simp [h]

private theorem toDayNum_day_offset (y m d : Nat) (hd : 1 ≤ d) :
    toDayNum { year := y, month := m, day := d } =
      toDayNum { year := y, month := m, day := 1 } + (d - 1) := by
  unfold toDayNum
  dsimp only
  omega

private theorem toDayNum_next_month_diff (y m : Nat) (hy : 1900 ≤ y) (hm1 : 1 ≤ m) (hm2 : m ≤ 12) :
    let nextYear := if m == 12 then y + 1 else y
    let nextMonth := if m == 12 then 1 else m + 1
    toDayNum { year := nextYear, month := nextMonth, day := 1 } =
      toDayNum { year := y, month := m, day := 1 } + daysInMonth y m := by
  have hm :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
      m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  · simp [toDayNum, daysInMonth]; omega
  · simp [toDayNum, daysInMonth, isLeapYear]
    by_cases h400 : y % 400 = 0
    · have h4 : y % 4 = 0 := by omega
      have h100 : y % 100 = 0 := by omega
      simp [h4, h100, h400]; omega
    · by_cases h100 : y % 100 = 0
      · have h4 : y % 4 = 0 := by omega
        simp [h4, h100, h400]; omega
      · by_cases h4 : y % 4 = 0
        · simp [h4, h100, h400]; omega
        · simp [h4, h100, h400]; omega
  all_goals (simp [toDayNum, daysInMonth]; omega)

private theorem daysInMonth_ge_28_local (y m : Nat) (hm1 : 1 ≤ m) (hm2 : m ≤ 12) :
    28 ≤ daysInMonth y m := by
  have hm :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
      m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  · simp [daysInMonth]
  · simp [daysInMonth]; cases isLeapYear y <;> simp
  all_goals simp [daysInMonth]

/-- Under Cap. 57 s. 6(4), `monthOfNoticeEnds noticeDt` always falls strictly after `noticeDt`. -/
theorem fdh_month_of_notice_ends_strictly_after_given
    (noticeDt : YMD) (hy : 1900 ≤ noticeDt.year) (hm1 : 1 ≤ noticeDt.month) (hm2 : noticeDt.month ≤ 12)
    (hd1 : 1 ≤ noticeDt.day) (hd2 : noticeDt.day ≤ daysInMonth noticeDt.year noticeDt.month) :
    toDayNum noticeDt < toDayNum (monthOfNoticeEnds noticeDt) := by
  rcases noticeDt with ⟨y, m, d⟩
  dsimp only at hy hm1 hm2 hd1 hd2
  have hDiff := toDayNum_next_month_diff y m hy hm1 hm2
  have hCurOff := toDayNum_day_offset y m d hd1
  have hCurDim := daysInMonth_ge_28_local y m hm1 hm2
  by_cases hDec : m = 12
  · subst hDec
    have hLastGe28 : 28 ≤ daysInMonth (y + 1) 1 := by simp [daysInMonth]
    simp only [beq_self_eq_true, ↓reduceIte] at hDiff
    unfold monthOfNoticeEnds
    simp only [beq_self_eq_true, ↓reduceIte]
    split
    · have hEndOff := toDayNum_day_offset (y + 1) 1 (daysInMonth (y + 1) 1) (by omega)
      omega
    · split
      · have hEndCur := toDayNum_day_offset y 12 (daysInMonth y 12) (by omega)
        rename_i hOne
        have hOneEq : d = 1 := Nat.eq_of_beq_eq_true hOne
        omega
      · rename_i _ hNotOne
        have hDayNe1 : d ≠ 1 := by intro hEq; simp [hEq] at hNotOne
        have hPredOff := toDayNum_day_offset (y + 1) 1 (d - 1) (by omega)
        omega
  · have hBeq : (m == 12) = false := beq_false_of_ne hDec
    have hLastGe28 : 28 ≤ daysInMonth y (m + 1) :=
      daysInMonth_ge_28_local y (m + 1) (by omega) (by omega)
    simp only [hBeq, Bool.false_eq_true, ↓reduceIte] at hDiff
    unfold monthOfNoticeEnds
    simp only [hBeq, Bool.false_eq_true, ↓reduceIte]
    split
    · have hEndOff := toDayNum_day_offset y (m + 1) (daysInMonth y (m + 1)) (by omega)
      omega
    · split
      · have hEndCur := toDayNum_day_offset y m (daysInMonth y m) (by omega)
        rename_i hOne
        have hOneEq : d = 1 := Nat.eq_of_beq_eq_true hOne
        omega
      · rename_i _ hNotOne
        have hDayNe1 : d ≠ 1 := by intro hEq; simp [hEq] at hNotOne
        have hPredOff := toDayNum_day_offset y (m + 1) (d - 1) (by omega)
        omega

/-- Half-up payment in lieu of notice is 0 when no days remain unexpired and never exceeds
    one full average month's wages when `unexpiredDays ≤ totalNoticeDays`. -/
theorem fdh_pay_in_lieu_bounds_and_served
    (avg unexpired days : Nat) (hLe : unexpired ≤ days) :
    payInLieuHalfUp avg 0 days = 0 ∧ payInLieuHalfUp avg unexpired days ≤ avg := by
  constructor
  · unfold payInLieuHalfUp
    split
    · rfl
    · rename_i hNe
      have hPos : 0 < days := by
        cases days with
        | zero => simp at hNe
        | succ n => omega
      apply Nat.le_antisymm
      · apply Nat.le_of_lt_succ
        rw [Nat.div_lt_iff_lt_mul (by omega)]
        omega
      · exact Nat.zero_le _
  · unfold payInLieuHalfUp
    split
    · exact Nat.zero_le _
    · rename_i hNe
      have hPos : 0 < days := by
        cases days with
        | zero => simp at hNe
        | succ n => omega
      apply Nat.le_of_lt_succ
      rw [Nat.div_lt_iff_lt_mul (by omega)]
      have hMul : avg * unexpired ≤ avg * days := Nat.mul_le_mul_left avg hLe
      have hMul2 : 2 * (avg * unexpired) ≤ 2 * (avg * days) := Nat.mul_le_mul_left 2 hMul
      have hA1 : 2 * avg * unexpired = 2 * (avg * unexpired) := Nat.mul_assoc 2 avg unexpired
      have hA2 : (avg + 1) * (2 * days) = 2 * (avg * days) + 2 * days := by
        calc (avg + 1) * (2 * days)
            = avg * (2 * days) + 1 * (2 * days) := Nat.add_mul avg 1 (2 * days)
          _ = 2 * (avg * days) + 2 * days := by rw [Nat.one_mul, Nat.mul_left_comm]
      rw [hA1, hA2]
      exact Nat.lt_of_le_of_lt (Nat.add_le_add_right hMul2 days) (by omega)

private theorem cap57PairFor_bounds (since lastDay : YMD) (redundancy : Bool) (wages : Cents) :
    (cap57PairFor since lastDay redundancy wages).2 ≤ spLspMaxTotalCents ∧
      ((cap57PairFor since lastDay redundancy wages).1 = Cap57PaymentKind.none →
        (cap57PairFor since lastDay redundancy wages).2 = 0) := by
  unfold cap57PairFor fdhCap57AmountCents
  dsimp only
  by_cases hYrs : (splitServiceYearsDays since (addDays lastDay 1)).1 ≥ (if redundancy then 2 else 5)
  · rw [ite_eq_left hYrs]
    refine ⟨Nat.min_le_right _ _, ?_⟩
    intro hNone
    cases redundancy <;> cases hNone
  · rw [ite_eq_right hYrs]
    exact ⟨Nat.zero_le _, fun _ => rfl⟩

/-- For every FDH end-of-contract case, MPF offset is strictly zero (Cap. 485 Sch. 1 Part 2 item 1),
    the Cap. 57 payment never exceeds the HK$390,000 Table A ceiling, and `payment = none` pays 0. -/
theorem fdh_cap57_payment_zero_offset_and_390k_cap (inp : EndOfContractInput) :
    (evalEndOfContractCore inp).mpfOffsetCents = 0 ∧
      (evalEndOfContractCore inp).cap57PaymentCents ≤ spLspMaxTotalCents ∧
      ((evalEndOfContractCore inp).cap57Payment = .none →
        (evalEndOfContractCore inp).cap57PaymentCents = 0) := by
  unfold evalEndOfContractCore
  dsimp only
  by_cases hQual : (inp.reason.paymentClass != PaymentClass.none ||
      ((inp.reason.paymentClass == PaymentClass.ownRight) || inp.aged65OrCertifiedUnfit)) = true
  · rw [ite_eq_left hQual]
    have hb := cap57PairFor_bounds inp.employedSince inp.lastDay inp.redundancy inp.lastMonthWagesCents
    exact ⟨rfl, hb.1, hb.2⟩
  · rw [ite_eq_right hQual]
    exact ⟨rfl, Nat.zero_le _, fun _ => rfl⟩

private theorem tranche_cap_monotone_in_wages (w₁ w₂ : Cents) (sy sd sden : Nat) (h : w₁ ≤ w₂) :
    min (trancheSpLspCents w₁ sy sd sden) spLspMaxTotalCents ≤
      min (trancheSpLspCents w₂ sy sd sden) spLspMaxTotalCents := by
  unfold trancheSpLspCents
  dsimp only
  have hCap : min w₁ spLspMonthlyWageCapCents ≤ min w₂ spLspMonthlyWageCapCents :=
    Nat.le_min.mpr ⟨Nat.le_trans (Nat.min_le_left _ _) h, Nat.min_le_right _ _⟩
  have hMul1 : min w₁ spLspMonthlyWageCapCents * 2 ≤ min w₂ spLspMonthlyWageCapCents * 2 :=
    Nat.mul_le_mul_right 2 hCap
  have hMul2 := Nat.mul_le_mul_right (sy * sden + sd) hMul1
  have hMul3 := Nat.mul_le_mul_right 2 hMul2
  have hAdd := Nat.add_le_add_right hMul3 (3 * sden)
  have hDiv := Nat.div_le_div_right (c := 6 * sden) hAdd
  exact Nat.le_min.mpr ⟨Nat.le_trans (Nat.min_le_left _ _) hDiv, Nat.min_le_right _ _⟩

/-- Single-tranche FDH SP/LSP calculation (no May 2025 split under Cap. 57 s. 31ZEA(2)(c))
    is monotonically non-decreasing in the last month's wages. -/
theorem fdh_cap57_payment_monotone_in_wages
    (w₁ w₂ : Cents) (since lastDay : YMD) (h : w₁ ≤ w₂) :
    fdhCap57AmountCents w₁ since lastDay ≤ fdhCap57AmountCents w₂ since lastDay := by
  unfold fdhCap57AmountCents
  let s := splitServiceYearsDays since (addDays lastDay 1)
  exact tranche_cap_monotone_in_wages w₁ w₂ s.1 s.2.1 s.2.2 h

/-- Employer cash outflow equals employer-borne pay in lieu + Cap. 57 payment + travel allowance;
    pay in lieu owed by the helper never inflates `employerPaysCents`. -/
theorem fdh_employer_pays_conservation (inp : EndOfContractInput) :
    let r := evalEndOfContractCore inp
    r.employerPaysCents =
      (match inp.reason.noticeParty with | some .employer => r.payInsteadOfNoticeCents | _ => 0) +
        r.cap57PaymentCents + r.travelAllowanceCents := by
  unfold evalEndOfContractCore
  dsimp only

/-- Under ID 407 Clause 14, if the helper died, no return passage, travel allowance, or post-termination
    stay limit applies. -/
theorem fdh_helper_died_clause14_zero_travel (inp : EndOfContractInput)
    (hDied : inp.reason = .helperDied) :
    let r := evalEndOfContractCore inp
    r.returnPassageDue = false ∧ r.travelAllowanceCents = 0 ∧ r.helperMayStayUntil = none := by
  unfold evalEndOfContractCore
  simp [hDied]

/-- Under ID 407 Clause 12, the 7-day ImmD notification deadline applies iff the contract ended early,
    and the 14-day stay ceiling applies iff it ended early and the helper did not die. -/
theorem fdh_early_termination_notice_deadlines (inp : EndOfContractInput) :
    let r := evalEndOfContractCore inp
    (r.notifyImmigrationBy = some (addDays inp.lastDay immigrationNoticeDays) ↔
      inp.reason.isEarly = true) ∧
    (r.helperMayStayUntil = some (addDays inp.lastDay stayAfterTerminationDays) ↔
      inp.reason.isEarly = true ∧ inp.reason ≠ .helperDied) := by
  unfold evalEndOfContractCore
  cases hR : inp.reason <;> simp [EndReason.isEarly]

/-- Under Cap. 57 s. 57 and Cap. 57A Sch. 2 Part II, maximum commission never exceeds 10% of
    first-month wages received, and `limit + excess = max charged limit`. -/
theorem fdh_agency_commission_cap_and_conservation (wages charged : Cents) :
    let r := evalAgencyFeeCore wages charged
    r.maximumCommissionCents * 10 ≤ wages ∧
      (r.withinLimit = true ↔ charged ≤ r.maximumCommissionCents) ∧
      r.maximumCommissionCents + r.excessCents = max charged r.maximumCommissionCents := by
  unfold evalAgencyFeeCore agencyCommissionPercent
  dsimp only
  have hBound : wages * 10 / 100 * 10 ≤ wages := by
    have hDiv : wages * 10 / 100 * 100 ≤ wages * 10 := Nat.div_mul_le_self (wages * 10) 100
    exact Nat.le_of_mul_le_mul_right (c := 10) (by
      have hAssoc : wages * 10 / 100 * 10 * 10 = wages * 10 / 100 * 100 := Nat.mul_assoc _ 10 10
      rw [hAssoc]; exact hDiv) (by decide)
  refine ⟨hBound, decide_eq_true_iff, ?_⟩
  rw [Nat.max_def]
  by_cases hLe : charged ≤ wages * 10 / 100
  · simp [hLe]
  · simp [hLe]; exact Nat.add_sub_cancel' (Nat.le_of_not_le hLe)

/-- Increasing first-month wages weakly increases the agency commission cap and weakly reduces
    any overcharge excess. -/
theorem fdh_agency_commission_monotone_in_wages (w₁ w₂ charged : Cents) (h : w₁ ≤ w₂) :
    (evalAgencyFeeCore w₁ charged).maximumCommissionCents ≤
      (evalAgencyFeeCore w₂ charged).maximumCommissionCents ∧
    (evalAgencyFeeCore w₂ charged).excessCents ≤
      (evalAgencyFeeCore w₁ charged).excessCents := by
  unfold evalAgencyFeeCore agencyCommissionPercent
  dsimp only
  have hMul : w₁ * 10 ≤ w₂ * 10 := Nat.mul_le_mul_right 10 h
  have hDiv : w₁ * 10 / 100 ≤ w₂ * 10 / 100 := Nat.div_le_div_right hMul
  exact ⟨hDiv, Nat.sub_le_sub_left hDiv charged⟩

/-! ## Strict Input Parsers & CLI Surface -/

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "1" | "true" => .ok true
  | "0" | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if s.isEmpty || !s.all Char.isDigit then
    .error s!"Invalid integer for {field}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{field} out of range [{lo}, {hi}]: {n}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseOptNatBounded (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else do
    let n ← parseNatBounded field s lo hi
    .ok (some n)

private def parseOptBoolStrict (field s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none
  else do
    let b ← parseBoolStrict field s
    .ok (some b)

private def parseDateBounded (field s : String) (loKey hiKey : Nat) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else if d.toKey < loKey || d.toKey > hiKey then
      .error s!"{field} out of allowed date range: {s}"
    else .ok d

private def parseOptDateBounded (field s : String) (loKey hiKey : Nat) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseDateBounded field s loKey hiKey
    .ok (some d)

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

/--
  CLI:
  `hk-rules fdh-id407 contract_check <signed_date> <wages_cents> <food_provided> <food_allowance_or_-> <lives_in> <immd_received_or_->`
-/
private def evalContractCheckCli (args : List String) : Except String String :=
  match args with
  | [signedStr, wagesStr, fedStr, allowanceStr, livesInStr, recvStr] => do
    let signed ← parseDateBounded "signed_date" signedStr minScheduleDateKey maxDateKey
    let wages ← parseNatBounded "contract_wages_cents" wagesStr 0 maxCents
    let fed ← parseBoolStrict "food_provided" fedStr
    let allowanceOpt ← parseOptNatBounded "food_allowance_cents" allowanceStr 0 maxCents
    if !fed && allowanceOpt.isNone then
      throw "Supply food_allowance_cents if food_provided is false. Use 0 if there is no allowance."
    let livesIn ← parseBoolStrict "lives_in_free_of_charge" livesInStr
    let recvOpt ← parseOptDateBounded "immigration_received_date" recvStr minScheduleDateKey maxDateKey
    match recvOpt with
    | some recv =>
      if recv.toKey < signed.toKey then
        throw "immigration_received_date is before signed_date."
    | none => pure ()
    let r := evalContractCheckCore {
      signedDate := signed
      contractWagesCents := wages
      foodProvided := fed
      foodAllowanceCents := allowanceOpt
      livesInFreeOfCharge := livesIn
      immigrationReceivedDate := recvOpt
    }
    let theorems := if r.verificationTier == .tier3Lean4Proved then contractLeanTheorems else []
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("mode", jStr "contract_check"),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr ruleIdContractCheck),
      ("section", jStr sectionContractCheck),
      ("signed_date", jStr r.signedDate.toISO),
      ("minimum_wage_cents", jNat r.minimumWageCents),
      ("wage_shortfall_cents", jNat r.wageShortfallCents),
      ("minimum_food_allowance_cents", jNat r.minimumFoodAllowanceCents),
      ("food_allowance_shortfall_cents", jNat r.foodAllowanceShortfallCents),
      ("meets_minimums", jBool r.meetsMinimums),
      ("statutory_minimum_wage_applies", jBool r.statutoryMinimumWageApplies),
      ("mpf_contributions_required", jBool r.mpfContributionsRequired),
      ("schedule_coverage_complete", jBool r.scheduleCoverageComplete),
      ("schedule_covered_until", jStr coveredUntilDate.toISO)
    ]
    let allFields :=
      match r.submissionStatus, r.currentMinimumWageCents with
      | some st, some curWage =>
        baseFields ++ [
          ("submission_status", jStr st.toSlug),
          ("submission_deadline", jOptYmd r.submissionDeadline),
          ("current_minimum_wage_cents", jNat curWage)
        ]
      | _, _ => baseFields
    .ok (jObj allFields)
  | _ => .error "Usage: hk-rules fdh-id407 contract_check <signed_date> <wages> <food_provided> <food_allowance|-> <lives_in> <immd_received|->"

/--
  CLI:
  `hk-rules fdh-id407 end_of_contract <reason> <redundancy|-> <aged65|-> <since> <last_day> <last_wages> <avg_wages|-> <notice_given|-> <travel_days|->`
-/
private def evalEndOfContractCli (args : List String) : Except String String :=
  match args with
  | [reasonStr, redStr, agedStr, sinceStr, lastStr, wagesStr, avgStr, noticeStr, travelStr] => do
    let reason ←
      match parseEndReason reasonStr with
      | some r => .ok r
      | none => .error s!"Invalid reason: {reasonStr}"
    let since ← parseDateBounded "employed_since" sinceStr minEmploymentDateKey maxDateKey
    let lastDay ← parseDateBounded "last_day" lastStr minEmploymentDateKey maxDateKey
    if since.toKey > lastDay.toKey then
      throw "employed_since is after last_day."
    let redOpt ← parseOptBoolStrict "redundancy" redStr
    if reason.asksRedundancy != redOpt.isSome then
      throw "Supply redundancy exactly if reason is expired_not_renewed, ended_by_employer, or helper_left_over_employer_conduct."
    let agedOpt ← parseOptBoolStrict "aged_65_or_certified_unfit" agedStr
    if (reason == .renewalOfferUnreasonablyRefused) != agedOpt.isSome then
      throw "Supply aged_65_or_certified_unfit exactly if reason is renewal_offer_unreasonably_refused."
    let travelOpt ← parseOptNatBounded "travel_days" travelStr minTravelDays maxTravelDays
    if (reason != .helperDied) != travelOpt.isSome then
      throw "Supply travel_days exactly if the helper did not die."
    let wages ← parseNatBounded "last_month_wages_cents" wagesStr 0 maxCents
    let avgOpt ← parseOptNatBounded "average_monthly_wages_cents" avgStr 0 maxCents
    let avg := avgOpt.getD wages
    let noticeOpt ← parseOptDateBounded "notice_given_date" noticeStr minEmploymentDateKey maxDateKey
    match noticeOpt with
    | some noticeDt =>
      if reason.noticeParty.isNone then
        throw s!"notice_given_date does not apply to {reason.toSlug}."
      if noticeDt.toKey < since.toKey || noticeDt.toKey > lastDay.toKey then
        throw "notice_given_date must fall within the employment."
    | none => pure ()
    if reason == .helperCertifiedPermanentlyUnfit then
      let (sy, _, _) := splitServiceYearsDays since (addDays lastDay 1)
      if sy < 5 then
        throw "s. 10(aa) needs 5 years of service. Use ended_by_helper."
    let inp : EndOfContractInput := {
      reason := reason
      redundancy := redOpt.getD false
      aged65OrCertifiedUnfit := agedOpt.getD false
      employedSince := since
      lastDay := lastDay
      lastMonthWagesCents := wages
      averageMonthlyWagesCents := avg
      noticeGivenDate := noticeOpt
      travelDays := travelOpt.getD 0
    }
    let r := evalEndOfContractCore inp
    let tier := endVerificationTier inp
    let theorems := if tier == .tier3Lean4Proved then endLeanTheorems else []
    let ifTooShort :=
      if endedWithinMonthOfNotice inp then [("payment_if_notice_too_short_cents", jNat inp.averageMonthlyWagesCents)] else []
    .ok (jObj ([
      ("ok", jBool true),
      ("mode", jStr "end_of_contract"),
      ("verification_tier", jStr tier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr ruleIdEndOfContract),
      ("section", jStr sectionEndOfContract),
      ("reason", jStr r.reason.toSlug),
      ("notice_required_from", jOptStr (r.noticeRequiredFrom.map NoticeParty.toSlug)),
      ("notice_ends", jOptYmd r.noticeEnds),
      ("pay_instead_of_notice_cents", jNat r.payInsteadOfNoticeCents),
      ("pay_instead_of_notice_from", jOptStr (r.payInsteadOfNoticeFrom.map NoticeParty.toSlug)),
      ("cap57_payment", jStr r.cap57Payment.toSlug),
      ("cap57_payment_cents", jNat r.cap57PaymentCents),
      ("mpf_offset_cents", jNat r.mpfOffsetCents),
      ("return_passage_due", jBool r.returnPassageDue),
      ("travel_allowance_cents", jNat r.travelAllowanceCents),
      ("employer_pays_cents", jNat r.employerPaysCents),
      ("notify_immigration_by", jOptYmd r.notifyImmigrationBy),
      ("helper_may_stay_until", jOptYmd r.helperMayStayUntil)
    ] ++ ifTooShort))
  | _ => .error "Usage: hk-rules fdh-id407 end_of_contract <reason> <redundancy|-> <aged65|-> <since> <last_day> <last_wages> <avg_wages|-> <notice_given|-> <travel_days|->"

/--
  CLI:
  `hk-rules fdh-id407 agency_fee <first_month_wages_cents> <charged_to_helper_cents>`
-/
private def evalAgencyFeeCli (args : List String) : Except String String :=
  match args with
  | [wagesStr, chargedStr] => do
    let wages ← parseNatBounded "first_month_wages_cents" wagesStr 0 maxCents
    let charged ← parseNatBounded "charged_to_helper_cents" chargedStr 0 maxCents
    let r := evalAgencyFeeCore wages charged
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "agency_fee"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (agencyLeanTheorems.map jStr)),
      ("rule_id", jStr ruleIdAgencyFee),
      ("section", jStr sectionAgencyFee),
      ("maximum_commission_cents", jNat r.maximumCommissionCents),
      ("excess_cents", jNat r.excessCents),
      ("within_limit", jBool r.withinLimit)
    ])
  | _ => .error "Usage: hk-rules fdh-id407 agency_fee <first_month_wages_cents> <charged_to_helper_cents>"

def evalFdhCli (args : List String) : Except String String :=
  match args with
  | "contract_check" :: rest => evalContractCheckCli rest
  | "end_of_contract" :: rest => evalEndOfContractCli rest
  | "agency_fee" :: rest => evalAgencyFeeCli rest
  | _ => .error "Usage: hk-rules fdh-id407 <contract_check|end_of_contract|agency_fee> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runFdhCli (args : List String) : IO UInt32 :=
  runCli (evalFdhCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("fdh-id407", runFdhCli)
]

end HKRules.Rules.Statutes.FdhId407
