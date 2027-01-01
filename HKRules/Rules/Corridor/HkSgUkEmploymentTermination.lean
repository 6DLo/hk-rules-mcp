/-
  HKRules.Rules.Corridor.HkSgUkEmploymentTermination
  Clean-room Lean 4.36.0 formalization of the cross-border HK-SG-UK employment
  termination notice and statutory redundancy corridor (`hk_corridor_employment_termination_eval`):
  - Delegates HK leg directly to `HKRules.Rules.Cap57.NoticeLayoff` (`requiredNotice`, `noticeEnds`)
    and `HKRules.Rules.Cap57.SeveranceLsp` (`evalSeveranceLsp`, `splitServiceYearsDays`, `anniversaryDate`)
  - Singapore Employment Act 1968: s. 10(3) notice ladder (1d, 1w, 2w, 4w) and s. 45 2-year
    retrenchment benefit eligibility gate (no statutory formula amount)
  - UK Employment Rights Act 1996: s. 86 notice ladder (0w, 1w..12w; employee 1w floor; contractual
    floor under s. 86(3)), s. 155 2-year redundancy gate, s. 162 age-tiered 20-year backwards
    reckoning formula (0.5w / 1w / 1.5w), and s. 227(1) dated week's pay cap
    (S.I. 2023/318 GBP 643, S.I. 2024/213 GBP 700, S.I. 2025/348 GBP 719, S.I. 2026/310 GBP 751)
  - Native minor units only (HK cents, GBP pence; zero FX conversion)
  - Schedule coverage guard (`covered_from = 2023-04-06`, `covered_until = 2027-04-05`,
    `annual_review`) and honest Tier 1 step-down predicate

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap57.NoticeLayoff
import HKRules.Rules.Cap57.SeveranceLsp

namespace HKRules.Rules.Corridor.HkSgUkEmploymentTermination

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum addDays)
open HKRules.Rules.Cap57.NoticeLayoff
  (ContractTerm NoticeUnit RequiredNotice minimumNoticeDays defaultNoticeMonths
   probationFreeMonths extendedEnd noticeEnds requiredNotice)
open HKRules.Rules.Cap57.SeveranceLsp
  (PaymentType SeveranceLspInput SeveranceLspResult anniversaryDate evalSeveranceLsp
   parsePaymentType splitServiceYearsDays validateSeveranceLspInput)

/-! ## Statutory Constants -/

def ruleIdCorridor : String := "corridor.hk_sg_uk.employment_termination"

def hkNoticeMinDateKey : Nat := 20070713
def maxCents : Nat := 1000000000000000
def maxNoticeDays : Nat := 366
def maxNoticeWeeks : Nat := 104
def maxNoticeMonths : Nat := 24
def maxAgeYears : Nat := 120

-- Singapore Employment Act 1968
def sgWeek26Days : Nat := 182
def sgUnder26wDays : Nat := 1
def sg26wTo2yDays : Nat := 7
def sg2yTo5yDays : Nat := 14
def sg5yPlusDays : Nat := 28
def sgTier2y : Nat := 2
def sgTier5y : Nat := 5
def sgRetrenchmentMinYears : Nat := 2

-- UK Employment Rights Act 1996
def ukNoticeMinMonths : Nat := 1
def ukNoticeTier2y : Nat := 2
def ukNoticeCapYears : Nat := 12
def ukNoticeEmployeeWeeks : Nat := 1
def ukRedundancyMinYears : Nat := 2
def ukRedundancyMaxYears : Nat := 20
def ukAge22 : Nat := 22
def ukAge41 : Nat := 41
def ukHalfUnder22 : Nat := 1
def ukHalf22To40 : Nat := 2
def ukHalf41Plus : Nat := 3

-- Dated UK week's pay caps (GBP pence)
def ukCapSchedule : DatedSchedule := {
  coveredFrom? := some { year := 2023, month := 4, day := 6 }
  coveredUntil := { year := 2027, month := 4, day := 5 }
  coverageKind := .annualReview
}

structure UkCapEntry where
  effectiveFromKey : Nat
  effectiveFromIso : String
  siRef : String
  capPence : Nat
  deriving Repr, DecidableEq

def ukCap2023 : UkCapEntry := {
  effectiveFromKey := 20230406
  effectiveFromIso := "2023-04-06"
  siRef := "S.I. 2023/318"
  capPence := 64300
}

def ukCap2024 : UkCapEntry := {
  effectiveFromKey := 20240406
  effectiveFromIso := "2024-04-06"
  siRef := "S.I. 2024/213"
  capPence := 70000
}

def ukCap2025 : UkCapEntry := {
  effectiveFromKey := 20250406
  effectiveFromIso := "2025-04-06"
  siRef := "S.I. 2025/348"
  capPence := 71900
}

def ukCap2026 : UkCapEntry := {
  effectiveFromKey := 20260406
  effectiveFromIso := "2026-04-06"
  siRef := "S.I. 2026/310"
  capPence := 75100
}

def selectUkWeekPayCap (termDateKey : Nat) : UkCapEntry :=
  if termDateKey ≥ ukCap2026.effectiveFromKey then ukCap2026
  else if termDateKey ≥ ukCap2025.effectiveFromKey then ukCap2025
  else if termDateKey ≥ ukCap2024.effectiveFromKey then ukCap2024
  else ukCap2023

/-! ## Exported Theorem List -/

def corridorLeanTheorems : List String := [
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.sg_notice_ladder_monotone_and_bounded",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.sg_notice_exact_boundaries",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.sg_retrenchment_2y_gate_iff",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_employer_notice_ladder_bounds",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_employee_notice_at_most_one_week",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_contractual_notice_floor",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_redundancy_2y_gate_and_cap_20y",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_redundancy_pay_max_30_weeks_cap",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_week_pay_cap_routing_exact",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.corridor_hk_leg_delegation_exact",
  "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.corridor_tier_stepdown_honesty"
]

/-! ## Domain Types -/

inductive TerminatingParty where
  | employer
  | employee
  deriving Repr, DecidableEq

def TerminatingParty.toSlug : TerminatingParty → String
  | .employer => "employer"
  | .employee => "employee"

inductive DismissalReason where
  | redundancy
  | dismissalOther
  | resignation
  deriving Repr, DecidableEq

def DismissalReason.toSlug : DismissalReason → String
  | .redundancy => "redundancy"
  | .dismissalOther => "dismissal_other"
  | .resignation => "resignation"

/-! ## Calendar & Service Helpers -/

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let idx := d.year * 12 + (d.month - 1) + months
  let year := idx / 12
  let month := (idx % 12) + 1
  let lastDay := daysInMonth year month
  { year := year, month := month, day := min d.day lastDay }

/-- Subtract `yearsBack` calendar years from `d`, clamping `Feb 29` to `Feb 28` in non-leap years. -/
def anniversaryBack (d : YMD) (yearsBack : Nat) : YMD :=
  let targetYear := d.year - yearsBack
  if d.month == 2 && d.day == 29 && !isLeapYear targetYear then
    { year := targetYear, month := 2, day := 28 }
  else
    { year := targetYear, month := d.month, day := d.day }

def completeYearsBetween (start endExcl : YMD) : Nat :=
  (splitServiceYearsDays start endExcl).1

/-! ## Singapore Leg (EA 1968 ss. 10 & 45) -/

def sgDefaultNoticeDays (serviceDays completeYears : Nat) : Nat :=
  if serviceDays < sgWeek26Days then sgUnder26wDays
  else if completeYears < sgTier2y then sg26wTo2yDays
  else if completeYears < sgTier5y then sg2yTo5yDays
  else sg5yPlusDays

def sgDefaultNoticeSection (serviceDays completeYears : Nat) : String :=
  if serviceDays < sgWeek26Days then "s.10(3)(a)"
  else if completeYears < sgTier2y then "s.10(3)(b)"
  else if completeYears < sgTier5y then "s.10(3)(c)"
  else "s.10(3)(d)"

def sgRetrenchmentEligible (reason : DismissalReason) (completeYears : Nat) : Bool :=
  (reason == .redundancy) && decide (completeYears ≥ sgRetrenchmentMinYears)

structure SgResult where
  continuousServiceDays : Nat
  completeServiceYears : Nat
  requiredNoticeDays : Nat
  noticeBasis : String
  noticeSection : String
  retrenchmentQualifyingMet : Bool
  retrenchmentEligible : Bool
  deriving Repr, DecidableEq

def evalSgLeg
    (serviceDays completeYears : Nat)
    (reason : DismissalReason)
    (contractualNoticeDays? : Option Nat) : SgResult :=
  let (noticeDays, noticeBasis, noticeSec) :=
    match contractualNoticeDays? with
    | some cd => (cd, "contract", "s.10(1)/(2)")
    | none => (sgDefaultNoticeDays serviceDays completeYears, "statutory_default", sgDefaultNoticeSection serviceDays completeYears)
  {
    continuousServiceDays := serviceDays
    completeServiceYears := completeYears
    requiredNoticeDays := noticeDays
    noticeBasis := noticeBasis
    noticeSection := noticeSec
    retrenchmentQualifyingMet := decide (completeYears ≥ sgRetrenchmentMinYears)
    retrenchmentEligible := sgRetrenchmentEligible reason completeYears
  }

/-! ## UK Leg (ERA 1996 ss. 86, 155, 162, 227(1)) -/

def ukStatutoryNoticeWeeks (party : TerminatingParty) (hasOneMonth : Bool) (completeYears : Nat) : Nat :=
  if !hasOneMonth then 0
  else match party with
    | .employee => ukNoticeEmployeeWeeks
    | .employer =>
      if completeYears < ukNoticeTier2y then 1
      else if completeYears < ukNoticeCapYears then completeYears
      else ukNoticeCapYears

def ukStatutoryNoticeSection (party : TerminatingParty) (hasOneMonth : Bool) (completeYears : Nat) : String :=
  if !hasOneMonth then
    match party with
    | .employer => "s.86(1)"
    | .employee => "s.86(2)"
  else match party with
    | .employee => "s.86(2)"
    | .employer =>
      if completeYears < ukNoticeTier2y then "s.86(1)(a)"
      else if completeYears < ukNoticeCapYears then "s.86(1)(b)"
      else "s.86(1)(c)"

def ukEffectiveNoticeWeeks (statutoryWeeks : Nat) (contractualWeeks? : Option Nat) : Nat × String :=
  match contractualWeeks? with
  | none => (statutoryWeeks, "statutory_minimum")
  | some cw =>
    if cw < statutoryWeeks then (statutoryWeeks, "statutory_floor_overrides_contract")
    else (cw, "contract")

def ukRedundancyEligible (reason : DismissalReason) (completeYears : Nat) : Bool :=
  (reason == .redundancy) && decide (completeYears ≥ ukRedundancyMinYears)

def ukReckonableYears (completeYears : Nat) : Nat :=
  min completeYears ukRedundancyMaxYears

/-- Start of the `yearsBack`-th complete year backwards from `termEndExcl` (leap Feb 28 -> Mar 1). -/
def ukYearStart (termEndExcl : YMD) (yearsBack : Nat) : YMD :=
  let targetYear := termEndExcl.year - yearsBack
  if termEndExcl.month == 2 && termEndExcl.day == 29 && daysInMonth targetYear 2 != 29 then
    { year := targetYear, month := 3, day := 1 }
  else
    anniversaryBack termEndExcl yearsBack

/-- Attained age under UK Family Law Reform Act 1969 s. 9 (Feb 29 -> Mar 1 in non-leap years). -/
def ukAgeAt (dob asOf : YMD) : Nat :=
  if asOf.toKey ≤ dob.toKey then 0
  else
    let years := asOf.year - dob.year
    let bday : YMD :=
      if dob.month == 2 && dob.day == 29 && daysInMonth asOf.year 2 != 29 then
        { year := asOf.year, month := 3, day := 1 }
      else
        { year := asOf.year, month := dob.month, day := dob.day }
    if bday.toKey > asOf.toKey then years - 1 else years

/-- Tally `(yearsUnder22, years22To40, years41Plus)` counting backwards from `termEndExcl`. -/
def tallyUkAgeBands (dob termEndExcl : YMD) (reckonYears : Nat) : Nat × Nat × Nat :=
  let rec go (i u22 b2240 p41 : Nat) : Nat × Nat × Nat :=
    if h : i < reckonYears then
      let yearStart := ukYearStart termEndExcl (i + 1)
      let ageAtStart := ukAgeAt dob yearStart
      if ageAtStart ≥ ukAge41 then
        go (i + 1) u22 b2240 (p41 + 1)
      else if ageAtStart ≥ ukAge22 then
        go (i + 1) u22 (b2240 + 1) p41
      else
        go (i + 1) (u22 + 1) b2240 p41
    else
      (u22, b2240, p41)
  termination_by reckonYears - i
  go 0 0 0 0

def ukTotalHalfWeeks (u22 b2240 p41 : Nat) : Nat :=
  u22 * ukHalfUnder22 + b2240 * ukHalf22To40 + p41 * ukHalf41Plus

def ukRedundancyPayPence (totalHalfWeeks cappedWeeklyPayPence : Nat) : Nat :=
  (totalHalfWeeks * cappedWeeklyPayPence) / 2

structure UkResult where
  completeServiceYears : Nat
  hasOneMonthService : Bool
  statutoryNoticeWeeks : Nat
  effectiveNoticeWeeks : Nat
  noticeBasis : String
  noticeSection : String
  redundancyQualifyingMet : Bool
  redundancyEligible : Bool
  reckonableYears : Nat
  yearsUnder22 : Nat
  years22To40 : Nat
  years41Plus : Nat
  totalHalfWeeks : Nat
  capEntry : UkCapEntry
  cappedWeeklyPayPence : Nat
  formulaRedundancyPayPence : Nat
  statutoryRedundancyPayPence : Nat
  deriving Repr, DecidableEq

def evalUkLeg
    (commDt termDt termEndExcl dobDt : YMD)
    (completeYears : Nat)
    (party : TerminatingParty)
    (reason : DismissalReason)
    (weeklyPayPence : Nat)
    (contractualWeeks? : Option Nat) : UkResult :=
  let hasOneMonth := decide ((addMonthsClamped commDt ukNoticeMinMonths).toKey ≤ termEndExcl.toKey)
  let statWeeks := ukStatutoryNoticeWeeks party hasOneMonth completeYears
  let statSec := ukStatutoryNoticeSection party hasOneMonth completeYears
  let (effWeeks, noticeBasis) := ukEffectiveNoticeWeeks statWeeks contractualWeeks?
  let qualMet := decide (completeYears ≥ ukRedundancyMinYears)
  let eligible := ukRedundancyEligible reason completeYears
  let reckonYears := ukReckonableYears completeYears
  let (u22, b2240, p41) := tallyUkAgeBands dobDt termEndExcl reckonYears
  let halfWeeks := ukTotalHalfWeeks u22 b2240 p41
  let capEntry := selectUkWeekPayCap termDt.toKey
  let cappedWeekly := min weeklyPayPence capEntry.capPence
  let formulaPay := ukRedundancyPayPence halfWeeks cappedWeekly
  let statPay := if eligible then formulaPay else 0
  {
    completeServiceYears := completeYears
    hasOneMonthService := hasOneMonth
    statutoryNoticeWeeks := statWeeks
    effectiveNoticeWeeks := effWeeks
    noticeBasis := noticeBasis
    noticeSection := statSec
    redundancyQualifyingMet := qualMet
    redundancyEligible := eligible
    reckonableYears := reckonYears
    yearsUnder22 := u22
    years22To40 := b2240
    years41Plus := p41
    totalHalfWeeks := halfWeeks
    capEntry := capEntry
    cappedWeeklyPayPence := cappedWeekly
    formulaRedundancyPayPence := formulaPay
    statutoryRedundancyPayPence := statPay
  }

/-! ## Corridor Evaluation & Tier Honesty -/

def corridorVerificationTier (hkAllTier3 : Bool) (termDate : YMD) : VerificationTier :=
  if hkAllTier3 then
    stepDownIfPast ukCapSchedule termDate .tier3Lean4Proved
  else
    .tier1OfficialVectors

structure CorridorInput where
  commencementDate : YMD
  noticeDate : YMD
  terminationDate : YMD
  employeeDob : YMD
  terminatingParty : TerminatingParty
  onProbation : Bool
  hasContinuousContract : Bool
  contractTerm : ContractTerm
  agreedNotice? : Option (Nat × NoticeUnit)
  dismissalReason : DismissalReason
  hkPaymentType : PaymentType
  hkTermWageCents : Nat
  hkPreWageCents? : Option Nat
  hkErmcCents : Nat
  hkErvcCents : Nat
  sgContractualNoticeDays? : Option Nat
  ukWeeklyPayPence : Nat
  ukContractualNoticeWeeks? : Option Nat
  holidays : List Nat := []
  holidayCoveredYears : List Nat := []
  deriving Repr, DecidableEq

def hkHolidayYearCovered (coveredYears : List Nat) (y : Nat) : Bool :=
  coveredYears.contains y

def ukScheduleWarning (termDate : YMD) : Option String :=
  let iso := termDate.toISO
  if ukCapSchedule.beforeStart termDate then
    some (iso ++ " is before 2023-04-06, the first date covered by the pinned UK ERA 1996 s. 227(1) statutory week's pay cap. The earliest pinned schedule was used, but a different one may have applied on that date; check the figures for that date with the official source (facts/corridor_hk_sg_uk_employment_termination.json).")
  else if ukCapSchedule.afterEnd termDate then
    some (iso ++ " is after 2027-04-05, the last date the pinned UK ERA 1996 s. 227(1) statutory week's pay cap are taken to cover. The latest pinned schedule was used and may have been updated since; check the current figures with the official source (facts/corridor_hk_sg_uk_employment_termination.json).")
  else
    none

structure CorridorResult where
  serviceDays : Nat
  completeYears : Nat
  hkNotice : RequiredNotice
  hkNoticeEnd? : Option YMD
  hkExtendedEnd? : Option YMD
  hkByDays : Bool
  hkHolidayCovComplete : Bool
  hkProbCrossBoundary : Bool
  hkMultiMonthDiff : Bool
  hkHolidayExtended : Bool
  hkNoticeTier3 : Bool
  hkSev : SeveranceLspResult
  sg : SgResult
  uk : UkResult
  hkRedundancyEligible : Bool
  hkLspEligible : Bool
  hkPaymentEligible : Bool
  inCoverage : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalCorridorEnacted (inp : CorridorInput) : CorridorResult :=
  let termEndExcl := addDays inp.terminationDate 1
  let serviceDays := toDayNum termEndExcl - toDayNum inp.commencementDate
  let completeYears := completeYearsBetween inp.commencementDate termEndExcl
  let freeUntil := (noticeEnds inp.commencementDate probationFreeMonths .months).1
  let hkProbCrossBoundary :=
    inp.onProbation && decide (inp.noticeDate.toKey ≤ freeUntil.toKey) && decide (freeUntil.toKey < inp.terminationDate.toKey)
  let free := inp.onProbation && decide (inp.terminationDate.toKey ≤ freeUntil.toKey)
  let hkNotice :=
    requiredNotice inp.hasContinuousContract inp.onProbation free inp.agreedNotice? inp.contractTerm
  let hkNoticePair? :=
    match hkNotice.length?, hkNotice.unit? with
    | some len, some unit => some (noticeEnds inp.noticeDate len unit)
    | _, _ => none
  let hkNoticeEnd? := hkNoticePair?.map (·.1)
  let hkMultiMonthDiff :=
    match hkNotice.unit?, hkNoticePair? with
    | some .months, some (seqEnd, togEnd) => decide (seqEnd != togEnd)
    | _, _ => false
  let hkByDays :=
    match hkNotice.length?, hkNotice.unit? with
    | some len, some unit => decide (len > 0) && (unit != .months)
    | _, _ => false
  let hkExtendedEnd? :=
    match hkByDays, hkNoticeEnd? with
    | true, some e =>
      let ext := extendedEnd inp.noticeDate e inp.holidays
      if ext != e then some ext else none
    | _, _ => none
  let hkHolidayExtended := hkExtendedEnd?.isSome
  let hkHolidayCovComplete :=
    if !hkByDays then true
    else
      let endCovered :=
        match hkNoticeEnd? with
        | some d => hkHolidayYearCovered inp.holidayCoveredYears d.year
        | none => true
      let extCovered :=
        match hkExtendedEnd? with
        | some d => hkHolidayYearCovered inp.holidayCoveredYears d.year
        | none => true
      let shortStartCovered :=
        match hkNotice.length?, hkNotice.unit? with
        | some len, some .days =>
          if len ≤ 6 then hkHolidayYearCovered inp.holidayCoveredYears (addDays inp.noticeDate 1).year else true
        | _, _ => true
      endCovered && extCovered && shortStartCovered
  let hkSevInp : SeveranceLspInput := {
    paymentType := inp.hkPaymentType
    terminationDate := inp.terminationDate
    commencementDate := some inp.commencementDate
    preTransitionMonthlyWageCents := inp.hkPreWageCents?
    terminationMonthlyWageCents := inp.hkTermWageCents
    employerMandatoryMpfCents := inp.hkErmcCents
    employerVoluntaryMpfOrGratuityCents := inp.hkErvcCents
  }
  let hkSev := evalSeveranceLsp hkSevInp
  let sg := evalSgLeg serviceDays completeYears inp.dismissalReason inp.sgContractualNoticeDays?
  let uk :=
    evalUkLeg
      inp.commencementDate inp.terminationDate termEndExcl inp.employeeDob completeYears
      inp.terminatingParty inp.dismissalReason inp.ukWeeklyPayPence inp.ukContractualNoticeWeeks?
  let hkRedundancyEligible :=
    inp.hasContinuousContract && (inp.dismissalReason == .redundancy) && decide (completeYears ≥ 2)
  let hkLspEligible :=
    inp.hasContinuousContract && (inp.dismissalReason == .dismissalOther) && decide (completeYears ≥ 5)
  let hkPaymentEligible :=
    ((inp.hkPaymentType == .sp) && hkRedundancyEligible) ||
    ((inp.hkPaymentType == .lsp) && hkLspEligible)
  let hkNoticeTier3 :=
    hkNotice.notes.isEmpty && !hkProbCrossBoundary && !hkMultiMonthDiff && !hkHolidayExtended && hkHolidayCovComplete
  let tier := corridorVerificationTier hkNoticeTier3 inp.terminationDate
  {
    serviceDays := serviceDays
    completeYears := completeYears
    hkNotice := hkNotice
    hkNoticeEnd? := hkNoticeEnd?
    hkExtendedEnd? := hkExtendedEnd?
    hkByDays := hkByDays
    hkHolidayCovComplete := hkHolidayCovComplete
    hkProbCrossBoundary := hkProbCrossBoundary
    hkMultiMonthDiff := hkMultiMonthDiff
    hkHolidayExtended := hkHolidayExtended
    hkNoticeTier3 := hkNoticeTier3
    hkSev := hkSev
    sg := sg
    uk := uk
    hkRedundancyEligible := hkRedundancyEligible
    hkLspEligible := hkLspEligible
    hkPaymentEligible := hkPaymentEligible
    inCoverage := ukCapSchedule.inCoverage inp.terminationDate
    verificationTier := tier
  }

/-! ## Universal General-Property Theorems -/

theorem sg_notice_ladder_monotone_and_bounded (s1 y1 s2 y2 : Nat)
    (hs : s1 ≤ s2) (hy : y1 ≤ y2) :
    1 ≤ sgDefaultNoticeDays s1 y1 ∧
      sgDefaultNoticeDays s1 y1 ≤ sgDefaultNoticeDays s2 y2 ∧
      sgDefaultNoticeDays s2 y2 ≤ 28 := by
  unfold sgDefaultNoticeDays sgWeek26Days sgUnder26wDays sgTier2y sg26wTo2yDays sgTier5y sg2yTo5yDays sg5yPlusDays
  by_cases h1s : s1 < 182 <;> by_cases h2s : s2 < 182 <;>
    by_cases h1y2 : y1 < 2 <;> by_cases h2y2 : y2 < 2 <;>
    by_cases h1y5 : y1 < 5 <;> by_cases h2y5 : y2 < 5 <;>
    simp [h1s, h2s, h1y2, h2y2, h1y5, h2y5] <;> omega

theorem sg_notice_exact_boundaries :
    sgDefaultNoticeDays 181 0 = 1 ∧
      sgDefaultNoticeDays 182 0 = 7 ∧
      sgDefaultNoticeDays 729 1 = 7 ∧
      sgDefaultNoticeDays 730 2 = 14 ∧
      sgDefaultNoticeDays 1824 4 = 14 ∧
      sgDefaultNoticeDays 1825 5 = 28 := by
  decide

theorem sg_retrenchment_2y_gate_iff (reason : DismissalReason) (years : Nat) :
    sgRetrenchmentEligible reason years = true ↔ reason = .redundancy ∧ years ≥ 2 := by
  unfold sgRetrenchmentEligible sgRetrenchmentMinYears
  simp [Bool.and_eq_true, beq_iff_eq]

theorem uk_employer_notice_ladder_bounds (hasOneMonth : Bool) (years : Nat) :
    ukStatutoryNoticeWeeks .employer hasOneMonth years ≤ 12 ∧
      (hasOneMonth = true → 1 ≤ ukStatutoryNoticeWeeks .employer hasOneMonth years) ∧
      (hasOneMonth = false → ukStatutoryNoticeWeeks .employer hasOneMonth years = 0) := by
  cases hasOneMonth <;> simp [ukStatutoryNoticeWeeks, ukNoticeTier2y, ukNoticeCapYears]
  by_cases h2 : years < 2
  · simp [h2]
  · by_cases h12 : years < 12 <;> simp [h2, h12] <;> omega

theorem uk_employee_notice_at_most_one_week (hasOneMonth : Bool) (years : Nat) :
    ukStatutoryNoticeWeeks .employee hasOneMonth years ≤ 1 ∧
      (hasOneMonth = true → ukStatutoryNoticeWeeks .employee hasOneMonth years = 1) := by
  cases hasOneMonth <;> simp [ukStatutoryNoticeWeeks, ukNoticeEmployeeWeeks]

theorem uk_contractual_notice_floor (statWeeks cw : Nat) :
    statWeeks ≤ (ukEffectiveNoticeWeeks statWeeks (some cw)).1 ∧
      cw ≤ (ukEffectiveNoticeWeeks statWeeks (some cw)).1 := by
  by_cases h : cw < statWeeks <;> simp [ukEffectiveNoticeWeeks, h] <;> omega

theorem uk_redundancy_2y_gate_and_cap_20y (reason : DismissalReason) (years : Nat) :
    (ukRedundancyEligible reason years = true ↔ reason = .redundancy ∧ years ≥ 2) ∧
      ukReckonableYears years ≤ 20 := by
  constructor
  · unfold ukRedundancyEligible ukRedundancyMinYears
    simp [Bool.and_eq_true, beq_iff_eq]
  · unfold ukReckonableYears ukRedundancyMaxYears
    omega

theorem uk_redundancy_pay_max_30_weeks_cap (u22 b2240 p41 cappedWeekly : Nat)
    (hSum : u22 + b2240 + p41 ≤ 20) :
    ukRedundancyPayPence (ukTotalHalfWeeks u22 b2240 p41) cappedWeekly ≤ 30 * cappedWeekly := by
  unfold ukRedundancyPayPence ukTotalHalfWeeks ukHalfUnder22 ukHalf22To40 ukHalf41Plus
  have hHalf : u22 * 1 + b2240 * 2 + p41 * 3 ≤ 60 := by omega
  have hMul : (u22 * 1 + b2240 * 2 + p41 * 3) * cappedWeekly ≤ 60 * cappedWeekly :=
    Nat.mul_le_mul_right cappedWeekly hHalf
  have hDiv := Nat.div_le_div_right (c := 2) hMul
  omega

private theorem tallyUkAgeBands_go_sum (dob termEndExcl : YMD) (reckonYears i u22 b2240 p41 : Nat) :
    let r := tallyUkAgeBands.go dob termEndExcl reckonYears i u22 b2240 p41
    r.1 + r.2.1 + r.2.2 = u22 + b2240 + p41 + (reckonYears - i) := by
  unfold tallyUkAgeBands.go
  split
  · next h =>
    dsimp only
    split
    · have ih := tallyUkAgeBands_go_sum dob termEndExcl reckonYears (i + 1) u22 b2240 (p41 + 1)
      dsimp only at ih
      omega
    · split
      · have ih := tallyUkAgeBands_go_sum dob termEndExcl reckonYears (i + 1) u22 (b2240 + 1) p41
        dsimp only at ih
        omega
      · have ih := tallyUkAgeBands_go_sum dob termEndExcl reckonYears (i + 1) (u22 + 1) b2240 p41
        dsimp only at ih
        omega
  · next h =>
    dsimp only
    omega
termination_by reckonYears - i

theorem tallyUkAgeBands_sum (dob termEndExcl : YMD) (reckonYears : Nat) :
    let r := tallyUkAgeBands dob termEndExcl reckonYears
    r.1 + r.2.1 + r.2.2 = reckonYears := by
  unfold tallyUkAgeBands
  have h := tallyUkAgeBands_go_sum dob termEndExcl reckonYears 0 0 0 0
  dsimp only at h
  omega

theorem uk_eval_redundancy_pay_le_30_weeks (dob termEndExcl : YMD) (completeYears cappedWeekly : Nat) :
    let r := tallyUkAgeBands dob termEndExcl (ukReckonableYears completeYears)
    ukRedundancyPayPence (ukTotalHalfWeeks r.1 r.2.1 r.2.2) cappedWeekly ≤ 30 * cappedWeekly := by
  dsimp only
  have hSumEq := tallyUkAgeBands_sum dob termEndExcl (ukReckonableYears completeYears)
  dsimp only at hSumEq
  have hCap : ukReckonableYears completeYears ≤ 20 := by
    unfold ukReckonableYears ukRedundancyMaxYears
    omega
  exact uk_redundancy_pay_max_30_weeks_cap _ _ _ cappedWeekly (by omega)

theorem uk_week_pay_cap_routing_exact :
    (selectUkWeekPayCap 20230405).capPence = 64300 ∧
      (selectUkWeekPayCap 20230406).capPence = 64300 ∧
      (selectUkWeekPayCap 20240405).capPence = 64300 ∧
      (selectUkWeekPayCap 20240406).capPence = 70000 ∧
      (selectUkWeekPayCap 20250405).capPence = 70000 ∧
      (selectUkWeekPayCap 20250406).capPence = 71900 ∧
      (selectUkWeekPayCap 20260405).capPence = 71900 ∧
      (selectUkWeekPayCap 20260406).capPence = 75100 := by
  decide

theorem corridor_hk_leg_delegation_exact (inp : CorridorInput) :
    let res := evalCorridorEnacted inp
    res.hkSev = evalSeveranceLsp {
      paymentType := inp.hkPaymentType
      terminationDate := inp.terminationDate
      commencementDate := some inp.commencementDate
      preTransitionMonthlyWageCents := inp.hkPreWageCents?
      terminationMonthlyWageCents := inp.hkTermWageCents
      employerMandatoryMpfCents := inp.hkErmcCents
      employerVoluntaryMpfOrGratuityCents := inp.hkErvcCents
    } := by
  rfl

theorem corridor_tier_stepdown_honesty (hkAllTier3 : Bool) (termDate : YMD) :
    (hkAllTier3 = false → corridorVerificationTier hkAllTier3 termDate = .tier1OfficialVectors) ∧
      (ukCapSchedule.inCoverage termDate = false →
        corridorVerificationTier hkAllTier3 termDate = .tier1OfficialVectors) := by
  cases hkAllTier3 <;> simp [corridorVerificationTier, stepDownIfPast]

/-! ## Strict CLI Parser & JSON Renderer -/

private def parseIsoCanonical (field s : String) : Except String YMD :=
  if s.length != 10 || s.toList.any (fun c => !(c.isDigit || c == '-')) then
    .error s!"Field '{field}' must be a canonical YYYY-MM-DD string with no whitespace."
  else
    match parseISO s with
    | some d => .ok d
    | none => .error s!"Field '{field}' is not a valid calendar date: {s}"

private def parseOptIsoCanonical (field s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none else some <$> parseIsoCanonical field s

private def parseNatStrict (field s : String) (maxVal : Nat) : Except String Nat :=
  if s.isEmpty || s.toList.any (fun c => !c.isDigit) then
    .error s!"Field '{field}' must be a non-negative ASCII integer."
  else
    match s.toNat? with
    | some n =>
      if n ≤ maxVal then .ok n
      else .error s!"Field '{field}' exceeds maximum {maxVal}."
    | none => .error s!"Field '{field}' must be a non-negative ASCII integer."

private def parseOptNatStrict (field s : String) (maxVal : Nat) : Except String (Option Nat) :=
  if s == "-" then .ok none else some <$> parseNatStrict field s maxVal

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Field '{field}' must be 'true' or 'false'."

private def parsePartyStrict : String → Except String TerminatingParty
  | "employer" => .ok .employer
  | "employee" => .ok .employee
  | other => .error s!"Invalid terminating_party: {other}"

private def parseReasonStrict : String → Except String DismissalReason
  | "redundancy" => .ok .redundancy
  | "dismissal_other" => .ok .dismissalOther
  | "resignation" => .ok .resignation
  | other => .error s!"Invalid dismissal_reason: {other}"

private def parseContractTermStrict : String → Except String ContractTerm
  | "open_ended" => .ok .openEnded
  | "fixed_term" => .ok .fixedTerm
  | "fixed_term_treated_as_monthly" => .ok .fixedTermTreatedAsMonthly
  | other => .error s!"Invalid contract_term: {other}"

private def parseNoticeUnitStrict : String → Except String NoticeUnit
  | "days" => .ok .days
  | "weeks" => .ok .weeks
  | "months" => .ok .months
  | other => .error s!"Invalid agreed_notice_unit: {other}"

private def renderJsonReceipt (inp : CorridorInput) (res : CorridorResult) : String :=
  let hkNoticeLenJson :=
    match res.hkNotice.length? with
    | some n => jNat n
    | none => "null"
  let hkNoticeUnitJson :=
    match res.hkNotice.unit? with
    | some u => jStr u.toSlug
    | none => "null"
  let hkNoticeEndJson :=
    match res.hkNoticeEnd? with
    | some d => jStr d.toISO
    | none => "null"
  let hkNoticeTier := if res.hkNoticeTier3 then "tier3_lean4_proved" else "tier1_official_vectors"
  let hkNoticeBaseFields := [
    ("section", jStr res.hkNotice.sectionStr),
    ("notice_basis", jStr res.hkNotice.basis),
    ("required_notice_length", hkNoticeLenJson),
    ("required_notice_unit", hkNoticeUnitJson),
    ("earliest_last_day_with_notice", hkNoticeEndJson),
    ("verification_tier", jStr hkNoticeTier)
  ]
  let hkExtFields :=
    match res.hkExtendedEnd? with
    | some d => [("last_day_if_extended", jStr d.toISO)]
    | none => []
  let hkNoticeFields :=
    if res.hkByDays then
      hkNoticeBaseFields ++ hkExtFields ++ [("holiday_coverage_complete", jBool res.hkHolidayCovComplete)]
    else hkNoticeBaseFields
  let hkTotalPayable := if res.hkPaymentEligible then res.hkSev.totalSpLspCents else 0
  let hkPreTrans := if res.hkPaymentEligible then res.hkSev.preTransitionCents else 0
  let hkPostTrans := if res.hkPaymentEligible then res.hkSev.postTransitionCents else 0
  let hkErmcOff := if res.hkPaymentEligible then res.hkSev.ermcOffsetCents else 0
  let hkErvcOff := if res.hkPaymentEligible then res.hkSev.ervcOffsetCents else 0
  let hkNetPayable := if res.hkPaymentEligible then res.hkSev.netEmployerCashPayableCents else 0
  let hkErmcRet := if res.hkPaymentEligible then res.hkSev.ermcRetainedByEmployeeCents else inp.hkErmcCents
  let hkCap390 := if res.hkPaymentEligible then res.hkSev.cap390kApplied else false
  let hkObj := jObj [
    ("currency", jStr "HKD"),
    ("minor_unit", jStr "hk_cents"),
    ("notice", jObj hkNoticeFields),
    ("severance_lsp", jObj [
      ("payment_type", jStr res.hkSev.paymentType.toSlug),
      ("qualifying_service_met", jBool res.hkSev.qualifyingServiceMet),
      ("payment_eligible", jBool res.hkPaymentEligible),
      ("total_sp_lsp_cents", jNat hkTotalPayable),
      ("formula_total_sp_lsp_cents", jNat res.hkSev.totalSpLspCents),
      ("pre_transition_cents", jNat hkPreTrans),
      ("post_transition_cents", jNat hkPostTrans),
      ("ermc_offset_cents", jNat hkErmcOff),
      ("ervc_offset_cents", jNat hkErvcOff),
      ("net_employer_cash_payable_cents", jNat hkNetPayable),
      ("formula_net_employer_cash_payable_cents", jNat res.hkSev.netEmployerCashPayableCents),
      ("ermc_retained_by_employee_cents", jNat hkErmcRet),
      ("cap_390k_applied", jBool hkCap390)
    ])
  ]
  let sgObj := jObj [
    ("currency", jStr "SGD"),
    ("minor_unit", jStr "sgd_cents"),
    ("continuous_service_days", jNat res.sg.continuousServiceDays),
    ("complete_service_years", jNat res.sg.completeServiceYears),
    ("required_notice_days", jNat res.sg.requiredNoticeDays),
    ("notice_basis", jStr res.sg.noticeBasis),
    ("notice_section", jStr res.sg.noticeSection),
    ("retrenchment_qualifying_service_met", jBool res.sg.retrenchmentQualifyingMet),
    ("retrenchment_eligible", jBool res.sg.retrenchmentEligible),
    ("retrenchment_statute_prescribes_amount", jBool false)
  ]
  let ukObj := jObj [
    ("currency", jStr "GBP"),
    ("minor_unit", jStr "gbp_pence"),
    ("complete_service_years", jNat res.uk.completeServiceYears),
    ("has_one_month_service", jBool res.uk.hasOneMonthService),
    ("statutory_notice_weeks", jNat res.uk.statutoryNoticeWeeks),
    ("effective_notice_weeks", jNat res.uk.effectiveNoticeWeeks),
    ("notice_basis", jStr res.uk.noticeBasis),
    ("notice_section", jStr res.uk.noticeSection),
    ("redundancy_qualifying_service_met", jBool res.uk.redundancyQualifyingMet),
    ("redundancy_eligible", jBool res.uk.redundancyEligible),
    ("reckonable_years", jNat res.uk.reckonableYears),
    ("years_under_22", jNat res.uk.yearsUnder22),
    ("years_22_to_40", jNat res.uk.years22To40),
    ("years_41_plus", jNat res.uk.years41Plus),
    ("total_half_weeks", jNat res.uk.totalHalfWeeks),
    ("week_pay_cap_si_ref", jStr res.uk.capEntry.siRef),
    ("week_pay_cap_effective_from", jStr res.uk.capEntry.effectiveFromIso),
    ("week_pay_cap_pence", jNat res.uk.capEntry.capPence),
    ("capped_weekly_pay_pence", jNat res.uk.cappedWeeklyPayPence),
    ("statutory_redundancy_pay_pence", jNat res.uk.statutoryRedundancyPayPence),
    ("formula_redundancy_pay_pence", jNat res.uk.formulaRedundancyPayPence)
  ]
  let tierStr := res.verificationTier.toSlug
  let thms := if res.verificationTier == .tier3Lean4Proved then corridorLeanTheorems else []
  let baseFields := [
    ("ok", jBool true),
    ("rule_id", jStr ruleIdCorridor),
    ("verification_tier", jStr tierStr),
    ("lean_theorems", jArr (thms.map jStr)),
    ("schedule_covered_from", jStr "2023-04-06"),
    ("schedule_covered_until", jStr "2027-04-05"),
    ("schedule_coverage_complete", jBool res.inCoverage)
  ]
  let covWarnFields :=
    match ukScheduleWarning inp.terminationDate with
    | some w => [("schedule_coverage_warning", jStr w)]
    | none => []
  let holFields :=
    if res.hkByDays then [("holiday_coverage_complete", jBool res.hkHolidayCovComplete)]
    else []
  jObj (baseFields ++ covWarnFields ++ holFields ++ [
    ("commencement_date", jStr inp.commencementDate.toISO),
    ("notice_date", jStr inp.noticeDate.toISO),
    ("termination_date", jStr inp.terminationDate.toISO),
    ("continuous_service_days", jNat res.serviceDays),
    ("complete_service_years", jNat res.completeYears),
    ("hk", hkObj),
    ("sg", sgObj),
    ("uk", ukObj),
    ("hk_redundancy_eligible", jBool res.hkRedundancyEligible),
    ("hk_lsp_eligible", jBool res.hkLspEligible)
  ])

private def parseHolidayCsv (s : String) : Except String (List Nat) :=
  if s == "-" || s.isEmpty then .ok []
  else
    let rec go : List String → Except String (List Nat)
      | [] => .ok []
      | tok :: rest => do
        let d ← parseIsoCanonical "holidays" tok
        let tail ← go rest
        .ok (toDayNum d :: tail)
    go (s.splitOn ",")

private def parseYearCsv (s : String) : Except String (List Nat) :=
  if s == "-" || s.isEmpty then .ok []
  else
    let rec go : List String → Except String (List Nat)
      | [] => .ok []
      | tok :: rest => do
        let y ← parseNatStrict "holiday_covered_years" tok 9999
        let tail ← go rest
        .ok (y :: tail)
    go (s.splitOn ",")

def evalCorridorCli : List String → Except String String
  | [commStr, noticeStr, termStr, dobStr, partyStr, probStr, contStr, termKindStr,
     agreedLenStr, agreedUnitStr, reasonStr, hkPayTypeStr, hkTermWageStr, hkPreWageStr,
     hkErmcStr, hkErvcStr, sgContractStr, ukWeeklyStr, ukContractStr, holsStr, covYearsStr] => do
    let commDt ← parseIsoCanonical "commencement_date" commStr
    let termDt ← parseIsoCanonical "termination_date" termStr
    let noticeDt ←
      match ← parseOptIsoCanonical "notice_date" noticeStr with
      | some d => .ok d
      | none => .ok termDt
    let dobDt ← parseIsoCanonical "employee_dob" dobStr
    if dobDt.toKey ≥ commDt.toKey then
      .error "employee_dob must be strictly before commencement_date."
    if commDt.toKey > noticeDt.toKey || noticeDt.toKey > termDt.toKey then
      .error "Dates must satisfy commencement_date <= notice_date <= termination_date."
    if noticeDt.toKey < hkNoticeMinDateKey then
      .error "notice_date before 2007-07-13 is not supported by HK Cap. 57 notice rules."
    if completeYearsBetween dobDt termDt > maxAgeYears then
      .error "Employee age at termination exceeds supported maximum (120)."
    let party ← parsePartyStrict partyStr
    let prob ← parseBoolStrict "on_probation" probStr
    let cont ← parseBoolStrict "has_continuous_contract" contStr
    let contractTerm ← parseContractTermStrict termKindStr
    let agreedLen? ← parseOptNatStrict "agreed_notice_length" agreedLenStr maxNoticeDays
    let agreedUnit? ←
      if agreedUnitStr == "-" then .ok none else some <$> parseNoticeUnitStrict agreedUnitStr
    let agreed? ←
      match agreedLen?, agreedUnit? with
      | none, none => .ok none
      | some l, some u =>
        match u with
        | .days =>
          if l ≤ maxNoticeDays then .ok (some (l, u))
          else .error s!"Field 'agreed_notice_length' exceeds maximum {maxNoticeDays} for days."
        | .weeks =>
          if 1 ≤ l && l ≤ maxNoticeWeeks then .ok (some (l, u))
          else .error s!"Field 'agreed_notice_length' must be in 1..{maxNoticeWeeks} for weeks."
        | .months =>
          if 1 ≤ l && l ≤ maxNoticeMonths then .ok (some (l, u))
          else .error s!"Field 'agreed_notice_length' must be in 1..{maxNoticeMonths} for months."
      | _, _ => .error "Supply agreed_notice_length and agreed_notice_unit together."
    let reason ← parseReasonStrict reasonStr
    if party == .employee && reason != .resignation then
      .error "terminating_party='employee' requires dismissal_reason='resignation'."
    if party == .employer && reason == .resignation then
      .error "terminating_party='employer' cannot use dismissal_reason='resignation'."
    let hkPayType ←
      match parsePaymentType hkPayTypeStr with
      | some pt => .ok pt
      | none => .error s!"Invalid hk_payment_type: {hkPayTypeStr}"
    let hkTermWage ← parseNatStrict "hk_termination_monthly_wage_cents" hkTermWageStr maxCents
    let hkPreWage? ← parseOptNatStrict "hk_pre_transition_monthly_wage_cents" hkPreWageStr maxCents
    let hkErmc ← parseNatStrict "hk_employer_mandatory_mpf_cents" hkErmcStr maxCents
    let hkErvc ← parseNatStrict "hk_employer_voluntary_mpf_or_gratuity_cents" hkErvcStr maxCents
    let sgContract? ← parseOptNatStrict "sg_contractual_notice_days" sgContractStr maxNoticeDays
    let ukWeekly ← parseNatStrict "uk_weekly_pay_pence" ukWeeklyStr maxCents
    let ukContract? ← parseOptNatStrict "uk_contractual_notice_weeks" ukContractStr maxNoticeWeeks
    let hols ← parseHolidayCsv holsStr
    let covYears ← parseYearCsv covYearsStr
    let inp : CorridorInput := {
      commencementDate := commDt
      noticeDate := noticeDt
      terminationDate := termDt
      employeeDob := dobDt
      terminatingParty := party
      onProbation := prob
      hasContinuousContract := cont
      contractTerm := contractTerm
      agreedNotice? := agreed?
      dismissalReason := reason
      hkPaymentType := hkPayType
      hkTermWageCents := hkTermWage
      hkPreWageCents? := hkPreWage?
      hkErmcCents := hkErmc
      hkErvcCents := hkErvc
      sgContractualNoticeDays? := sgContract?
      ukWeeklyPayPence := ukWeekly
      ukContractualNoticeWeeks? := ukContract?
      holidays := hols
      holidayCoveredYears := covYears
    }
    let hkSevInp : SeveranceLspInput := {
      paymentType := hkPayType
      terminationDate := termDt
      commencementDate := some commDt
      preTransitionMonthlyWageCents := hkPreWage?
      terminationMonthlyWageCents := hkTermWage
      employerMandatoryMpfCents := hkErmc
      employerVoluntaryMpfOrGratuityCents := hkErvc
    }
    validateSeveranceLspInput hkSevInp
    .ok (renderJsonReceipt inp (evalCorridorEnacted inp))
  | _ =>
    .error "Usage: hk-rules corridor-hk-sg-uk-employment-termination <21 args>"

private def runCorridorCli (args : List String) : IO UInt32 := do
  match evalCorridorCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("corridor-hk-sg-uk-employment-termination", runCorridorCli)
]

end HKRules.Rules.Corridor.HkSgUkEmploymentTermination
