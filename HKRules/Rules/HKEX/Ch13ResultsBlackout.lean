/-
  HKRules.Rules.HKEX.Ch13ResultsBlackout
  Clean-room formalization of HKEX Main Board Listing Rules Chapter 13 periodic
  financial reporting deadlines and Appendix C3 (formerly Appendix 10) Model Code
  r. A.3 director dealing blackout periods:
  - MB LR 13.49(1): preliminary annual results <= 3 calendar months after FYE.
  - MB LR 13.46(1) / 13.46(2)(a): annual report <= 4 calendar months after FYE.
  - MB LR 13.49(6): preliminary interim results <= 2 calendar months after 6m end.
  - MB LR 13.48(1): interim report <= 3 calendar months after 6m end.
  - MB LR 13.50: trading suspension risk on late publication/despatch.
  - App. C3 (formerly App. 10, renumbered 2023-12-31) r. A.3(a): 60 days before
    annual results, 30 days before half-year/quarterly results (or shorter period
    from the day after period_end_date (clamped to publication_date if same-day)
    up to and including publication_date), plus exchange advance notice under r. A.3(b).
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.HKEX.Ch13ResultsBlackout

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Regulatory Constants -/

def firstAllowedDate : YMD := { year := 1990, month := 1, day := 1 }
def lastAllowedDate : YMD := { year := 2099, month := 12, day := 31 }
def appC3RenumberingCutoff : YMD := { year := 2023, month := 12, day := 31 }

def annualResultsMonths : Nat := 3
def annualReportMonths : Nat := 4
def interimResultsMonths : Nat := 2
def interimReportMonths : Nat := 3

def annualBlackoutDays : Nat := 60
def halfYearBlackoutDays : Nat := 30
def quarterlyBlackoutDays : Nat := 30

def reportingDeadlineTheorems : List String := [
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.reportingDeadlineMonths_bounds",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.reportingDeadlineMonths_report_gt_results",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalReportingDeadline_status_partition",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalReportingDeadline_ruleRef_domicile",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.addMonthsEom_valid_and_preserves_eom",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.ch13_statutory_constants_verified"
]

def blackoutWindowTheorems : List String := [
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.blackoutWindowDays_annual_eq_double_interim",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_prePub_bounded",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_pub_day_prohibited",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_shorter_starts_day_after_period_end",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_same_day_clamped",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_period_end_outside_when_later_pub",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_regime_cutoff_routing",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_dealing_permitted_iff",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.ch13_statutory_constants_verified"
]

def resultsCalendarTheorems : List String := [
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalResultsCalendar_report_after_results_months",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalResultsCalendar_domicile_and_cutoff_routing",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.addMonthsEom_valid_and_preserves_eom",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.blackoutWindowDays_annual_eq_double_interim",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.reportingDeadlineMonths_report_gt_results",
  "HKRules.Rules.HKEX.Ch13ResultsBlackout.ch13_statutory_constants_verified"
]

/-! ## Domain Types -/

inductive FilingKind where
  | annualResults
  | annualReport
  | interimResults
  | interimReport
  deriving Repr, DecidableEq

def FilingKind.toSlug : FilingKind → String
  | .annualResults => "annual_results"
  | .annualReport => "annual_report"
  | .interimResults => "interim_results"
  | .interimReport => "interim_report"

inductive IssuerDomicile where
  | hongKong
  | overseasOrPrc
  deriving Repr, DecidableEq

def IssuerDomicile.toSlug : IssuerDomicile → String
  | .hongKong => "hong_kong"
  | .overseasOrPrc => "overseas_or_prc"

inductive ResultKind where
  | annual
  | halfYear
  | quarterly
  deriving Repr, DecidableEq

def ResultKind.toSlug : ResultKind → String
  | .annual => "annual"
  | .halfYear => "half_year"
  | .quarterly => "quarterly"

inductive CycleKind where
  | annual
  | interim
  deriving Repr, DecidableEq

def CycleKind.toSlug : CycleKind → String
  | .annual => "annual"
  | .interim => "interim"

/-! ## Calendar & Parameter Helpers -/

/-- Add `months` calendar months preserving end-of-month dates (e.g. Jun 30 + 2m = Aug 31). -/
def addMonthsEom (d : YMD) (months : Nat) : YMD :=
  let curLast := daysInMonth d.year d.month
  let isEom := d.day == curLast
  let index := d.year * 12 + (d.month - 1) + months
  let year := index / 12
  let month := index % 12 + 1
  let targetLast := daysInMonth year month
  let targetDay := if isEom then targetLast else min d.day targetLast
  { year := year, month := month, day := targetDay }

def subDays (d : YMD) (n : Nat) : YMD :=
  fromDayNum (toDayNum d - n)

def reportingDeadlineMonths : FilingKind → Nat
  | .annualResults => annualResultsMonths
  | .annualReport => annualReportMonths
  | .interimResults => interimResultsMonths
  | .interimReport => interimReportMonths

def reportingRuleRef (fk : FilingKind) (dom : IssuerDomicile) : String :=
  match fk, dom with
  | .annualResults, _ => "MB LR 13.49(1)"
  | .annualReport, .hongKong => "MB LR 13.46(1)"
  | .annualReport, .overseasOrPrc => "MB LR 13.46(2)(a)"
  | .interimResults, _ => "MB LR 13.49(6)"
  | .interimReport, _ => "MB LR 13.48(1)"

def blackoutWindowDays : ResultKind → Nat
  | .annual => annualBlackoutDays
  | .halfYear => halfYearBlackoutDays
  | .quarterly => quarterlyBlackoutDays

def blackoutRuleRef (rk : ResultKind) (useAppC3 : Bool) : String :=
  match rk, useAppC3 with
  | .annual, true => "App. C3 r. A.3(a)(i)"
  | .annual, false => "App. 10 r. A.3(a)(i)"
  | .halfYear, true => "App. C3 r. A.3(a)(ii)"
  | .halfYear, false => "App. 10 r. A.3(a)(ii)"
  | .quarterly, true => "App. C3 r. A.3(a)(ii)"
  | .quarterly, false => "App. 10 r. A.3(a)(ii)"

def isAppC3Effective (d : YMD) : Bool :=
  decide (d.toKey ≥ appC3RenumberingCutoff.toKey)

/-! ## Pure Evaluators -/

structure ReportingDeadlineResult where
  filingKind : FilingKind
  issuerDomicile : IssuerDomicile
  periodEndDate : YMD
  actionDate : YMD
  deadlineMonths : Nat
  deadlineDate : YMD
  daysUntilDeadline : Nat
  daysOverdue : Nat
  isOnTime : Bool
  status : String
  tradingSuspensionRisk : Bool
  ruleRef : String
  deriving Repr, DecidableEq

def evalReportingDeadline
    (fk : FilingKind) (dom : IssuerDomicile) (periodEnd actionDate : YMD) :
    ReportingDeadlineResult :=
  let months := reportingDeadlineMonths fk
  let deadline := addMonthsEom periodEnd months
  let actionKey := toDayNum actionDate
  let deadlineKey := toDayNum deadline
  let onTime := decide (actionKey ≤ deadlineKey)
  let daysUntil := if onTime then deadlineKey - actionKey else 0
  let daysLate := if onTime then 0 else actionKey - deadlineKey
  {
    filingKind := fk
    issuerDomicile := dom
    periodEndDate := periodEnd
    actionDate := actionDate
    deadlineMonths := months
    deadlineDate := deadline
    daysUntilDeadline := daysUntil
    daysOverdue := daysLate
    isOnTime := onTime
    status := if onTime then "on_time" else "overdue"
    tradingSuspensionRisk := !onTime
    ruleRef := reportingRuleRef fk dom
  }

structure BlackoutWindowResult where
  regimeApplied : String
  resultKind : ResultKind
  periodEndDate : YMD
  publicationDate : YMD
  dealingDate : YMD
  standardBlackoutDays : Nat
  daysPeriodEndToPublication : Nat
  shorterWindowApplied : Bool
  blackoutStartDate : YMD
  blackoutEndDate : YMD
  prePublicationBlackoutDays : Nat
  isPublicationDay : Bool
  inBlackoutPeriod : Bool
  dealingPermitted : Bool
  exchangeNoticeRequired : Bool
  status : String
  ruleRef : String
  noticeRef : String
  deriving Repr, DecidableEq

def evalBlackoutWindow
    (rk : ResultKind) (periodEnd publication dealing : YMD) :
    BlackoutWindowResult :=
  let useAppC3 := isAppC3Effective publication
  let stdDays := blackoutWindowDays rk
  let pubDay := toDayNum publication
  let peDay := toDayNum periodEnd
  let dealDay := toDayNum dealing
  let spanDays := pubDay - peDay
  let shorterPrePub := spanDays - 1
  let shorter := decide (shorterPrePub < stdDays)
  let startDay := if shorter then min (peDay + 1) pubDay else pubDay - stdDays
  let startDate :=
    if shorter then
      if peDay < pubDay then fromDayNum (peDay + 1) else publication
    else
      fromDayNum (pubDay - stdDays)
  let prePubDays := if shorter then shorterPrePub else stdDays
  let isPubDay := decide (dealDay == pubDay)
  let inBlackout := decide (startDay ≤ dealDay && dealDay ≤ pubDay)
  let status :=
    if isPubDay then "prohibited_publication_day"
    else if inBlackout then "prohibited_blackout"
    else "outside_blackout"
  {
    regimeApplied := if useAppC3 then "hkex_app_c3_model_code_r_a3" else "hkex_app10_model_code_r_a3"
    resultKind := rk
    periodEndDate := periodEnd
    publicationDate := publication
    dealingDate := dealing
    standardBlackoutDays := stdDays
    daysPeriodEndToPublication := spanDays
    shorterWindowApplied := shorter
    blackoutStartDate := startDate
    blackoutEndDate := publication
    prePublicationBlackoutDays := prePubDays
    isPublicationDay := isPubDay
    inBlackoutPeriod := inBlackout
    dealingPermitted := !inBlackout
    exchangeNoticeRequired := true
    status := status
    ruleRef := blackoutRuleRef rk useAppC3
    noticeRef := if useAppC3 then "App. C3 r. A.3(b)" else "App. 10 r. A.3(b)"
  }

structure ResultsCalendarResult where
  regimeApplied : String
  cycleKind : CycleKind
  issuerDomicile : IssuerDomicile
  periodEndDate : YMD
  resultsDeadlineMonths : Nat
  resultsDeadlineDate : YMD
  resultsRuleRef : String
  reportDeadlineMonths : Nat
  reportDeadlineDate : YMD
  reportRuleRef : String
  standardBlackoutDays : Nat
  blackoutStartIfOnDeadline : YMD
  blackoutRegimeRef : String
  deriving Repr, DecidableEq

def evalResultsCalendar
    (ck : CycleKind) (dom : IssuerDomicile) (periodEnd : YMD) :
    ResultsCalendarResult :=
  let resMonths := match ck with | .annual => annualResultsMonths | .interim => interimResultsMonths
  let repMonths := match ck with | .annual => annualReportMonths | .interim => interimReportMonths
  let resRef := match ck with | .annual => "MB LR 13.49(1)" | .interim => "MB LR 13.49(6)"
  let repRef := match ck with
    | .annual =>
      match dom with
      | .hongKong => "MB LR 13.46(1)"
      | .overseasOrPrc => "MB LR 13.46(2)(a)"
    | .interim => "MB LR 13.48(1)"
  let blackoutDays := match ck with | .annual => annualBlackoutDays | .interim => halfYearBlackoutDays
  let resDeadline := addMonthsEom periodEnd resMonths
  let repDeadline := addMonthsEom periodEnd repMonths
  let dayAfterPe := fromDayNum (toDayNum periodEnd + 1)
  let fullStart := subDays resDeadline blackoutDays
  let blackoutStart := if fullStart.toKey < dayAfterPe.toKey then dayAfterPe else fullStart
  let useAppC3 := isAppC3Effective resDeadline
  {
    regimeApplied := if useAppC3 then "hkex_mb_ch13_and_app_c3_calendar" else "hkex_mb_ch13_and_app10_calendar"
    cycleKind := ck
    issuerDomicile := dom
    periodEndDate := periodEnd
    resultsDeadlineMonths := resMonths
    resultsDeadlineDate := resDeadline
    resultsRuleRef := resRef
    reportDeadlineMonths := repMonths
    reportDeadlineDate := repDeadline
    reportRuleRef := repRef
    standardBlackoutDays := blackoutDays
    blackoutStartIfOnDeadline := blackoutStart
    blackoutRegimeRef := if useAppC3 then "App. C3 r. A.3" else "App. 10 r. A.3"
  }

/-! ## Universal Kernel Theorems -/

theorem reportingDeadlineMonths_bounds (fk : FilingKind) :
    2 ≤ reportingDeadlineMonths fk ∧ reportingDeadlineMonths fk ≤ 4 := by
  cases fk <;> decide

theorem reportingDeadlineMonths_report_gt_results :
    reportingDeadlineMonths .annualReport > reportingDeadlineMonths .annualResults ∧
      reportingDeadlineMonths .interimReport > reportingDeadlineMonths .interimResults := by
  decide

theorem blackoutWindowDays_annual_eq_double_interim :
    blackoutWindowDays .annual = 2 * blackoutWindowDays .halfYear ∧
      blackoutWindowDays .annual = 2 * blackoutWindowDays .quarterly := by
  decide

theorem evalReportingDeadline_status_partition
    (fk : FilingKind) (dom : IssuerDomicile) (pe act : YMD) :
    let r := evalReportingDeadline fk dom pe act
    ((r.isOnTime = true) ↔ r.status = "on_time") ∧
      r.tradingSuspensionRisk = !r.isOnTime ∧
      (r.daysUntilDeadline = 0 ∨ r.daysOverdue = 0) := by
  simp only [evalReportingDeadline]
  by_cases h : toDayNum act ≤ toDayNum (addMonthsEom pe (reportingDeadlineMonths fk))
  · simp [h]
  · simp [h]

theorem evalReportingDeadline_ruleRef_domicile (pe act : YMD) :
    (evalReportingDeadline .annualReport .hongKong pe act).ruleRef = "MB LR 13.46(1)" ∧
      (evalReportingDeadline .annualReport .overseasOrPrc pe act).ruleRef = "MB LR 13.46(2)(a)" := by
  simp [evalReportingDeadline, reportingRuleRef]

private theorem daysInMonth_bounds (y m : Nat) (hLo : 1 ≤ m) (hHi : m ≤ 12) :
    28 ≤ daysInMonth y m ∧ daysInMonth y m ≤ 31 := by
  have hm :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
        m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  all_goals
    simp [daysInMonth]
    try (split <;> omega)

theorem addMonthsEom_valid_and_preserves_eom
    (d : YMD) (months : Nat) (hDay : 1 ≤ d.day) :
    let r := addMonthsEom d months
    (1 ≤ r.month ∧ r.month ≤ 12) ∧
      (1 ≤ r.day ∧ r.day ≤ daysInMonth r.year r.month) ∧
      (d.day = daysInMonth d.year d.month → r.day = daysInMonth r.year r.month) := by
  simp only [addMonthsEom]
  let index := d.year * 12 + (d.month - 1) + months
  have hmLo : 1 ≤ index % 12 + 1 := by omega
  have hmHi : index % 12 + 1 ≤ 12 := by omega
  have hBounds := daysInMonth_bounds (index / 12) (index % 12 + 1) hmLo hmHi
  dsimp only [index] at hBounds
  refine ⟨⟨hmLo, hmHi⟩, ?_, ?_⟩
  · by_cases hEom : (d.day == daysInMonth d.year d.month) = true
    · simp [hEom]
      omega
    · simp [hEom]
      omega
  · intro hEq
    simp [hEq]

theorem evalBlackoutWindow_prePub_bounded
    (rk : ResultKind) (pe pub deal : YMD) :
    let r := evalBlackoutWindow rk pe pub deal
    r.prePublicationBlackoutDays ≤ r.standardBlackoutDays ∧
      r.prePublicationBlackoutDays = min r.standardBlackoutDays (toDayNum pub - toDayNum pe - 1) := by
  simp only [evalBlackoutWindow]
  by_cases h : toDayNum pub - toDayNum pe - 1 < blackoutWindowDays rk
  · simp [h]
    omega
  · simp [h]
    omega

theorem evalBlackoutWindow_pub_day_prohibited
    (rk : ResultKind) (pe pub : YMD) (_hOrder : toDayNum pe ≤ toDayNum pub) :
    let r := evalBlackoutWindow rk pe pub pub
    r.isPublicationDay = true ∧
      r.inBlackoutPeriod = true ∧
      r.dealingPermitted = false ∧
      r.status = "prohibited_publication_day" := by
  simp only [evalBlackoutWindow]
  by_cases h : toDayNum pub - toDayNum pe - 1 < blackoutWindowDays rk
  · have hStart : min (toDayNum pe + 1) (toDayNum pub) ≤ toDayNum pub := Nat.min_le_right _ _
    simp [h, hStart]
  · simp [h]

theorem evalBlackoutWindow_shorter_starts_day_after_period_end
    (rk : ResultKind) (pe pub deal : YMD)
    (hStrict : toDayNum pe < toDayNum pub)
    (hShort : toDayNum pub - toDayNum pe - 1 < blackoutWindowDays rk) :
    let r := evalBlackoutWindow rk pe pub deal
    r.shorterWindowApplied = true ∧
      r.blackoutStartDate = fromDayNum (toDayNum pe + 1) ∧
      r.prePublicationBlackoutDays = toDayNum pub - toDayNum pe - 1 := by
  simp [evalBlackoutWindow, hStrict, hShort]

theorem evalBlackoutWindow_same_day_clamped
    (rk : ResultKind) (pe deal : YMD) :
    let r := evalBlackoutWindow rk pe pe deal
    r.shorterWindowApplied = true ∧
      r.blackoutStartDate = pe ∧
      r.prePublicationBlackoutDays = 0 := by
  have hPos : 0 < blackoutWindowDays rk := by cases rk <;> decide
  simp [evalBlackoutWindow, hPos]

theorem evalBlackoutWindow_period_end_outside_when_later_pub
    (rk : ResultKind) (pe pub : YMD)
    (hStrict : toDayNum pe < toDayNum pub) :
    let r := evalBlackoutWindow rk pe pub pe
    r.inBlackoutPeriod = false ∧ r.dealingPermitted = true := by
  simp only [evalBlackoutWindow]
  by_cases h : toDayNum pub - toDayNum pe - 1 < blackoutWindowDays rk
  · have hNotLe : ¬ (min (toDayNum pe + 1) (toDayNum pub) ≤ toDayNum pe) := by omega
    simp [h, hNotLe]
  · have hNotLe : ¬ (toDayNum pub - blackoutWindowDays rk ≤ toDayNum pe) := by omega
    simp [h, hNotLe]

theorem evalBlackoutWindow_regime_cutoff_routing
    (rk : ResultKind) (pe pub deal : YMD) :
    let r := evalBlackoutWindow rk pe pub deal
    (pub.toKey < appC3RenumberingCutoff.toKey) ↔ r.regimeApplied = "hkex_app10_model_code_r_a3" := by
  simp only [evalBlackoutWindow, isAppC3Effective]
  by_cases h : pub.toKey < appC3RenumberingCutoff.toKey
  · have hge : ¬ (pub.toKey ≥ appC3RenumberingCutoff.toKey) := by omega
    simp [h, hge]
  · have hge : pub.toKey ≥ appC3RenumberingCutoff.toKey := by omega
    simp [h, hge]

theorem evalBlackoutWindow_dealing_permitted_iff
    (rk : ResultKind) (pe pub deal : YMD) :
    let r := evalBlackoutWindow rk pe pub deal
    r.dealingPermitted = !r.inBlackoutPeriod ∧ r.exchangeNoticeRequired = true := by
  simp [evalBlackoutWindow]

theorem evalResultsCalendar_report_after_results_months
    (ck : CycleKind) (dom : IssuerDomicile) (pe : YMD) :
    let r := evalResultsCalendar ck dom pe
    r.reportDeadlineMonths = r.resultsDeadlineMonths + 1 := by
  cases ck <;> rfl

theorem evalResultsCalendar_domicile_and_cutoff_routing
    (ck : CycleKind) (dom : IssuerDomicile) (pe : YMD) :
    let r := evalResultsCalendar ck dom pe
    (ck = .annual → dom = .hongKong → r.reportRuleRef = "MB LR 13.46(1)") ∧
      (ck = .annual → dom = .overseasOrPrc → r.reportRuleRef = "MB LR 13.46(2)(a)") ∧
      (ck = .interim → r.reportRuleRef = "MB LR 13.48(1)") ∧
      (r.resultsDeadlineDate.toKey < appC3RenumberingCutoff.toKey ↔
        r.regimeApplied = "hkex_mb_ch13_and_app10_calendar") ∧
      r.blackoutStartIfOnDeadline.toKey ≥ (fromDayNum (toDayNum pe + 1)).toKey := by
  cases ck <;> simp only [evalResultsCalendar, isAppC3Effective]
  · refine ⟨?_, ?_, by simp, ?_, ?_⟩
    · intro _ hDom; subst hDom; rfl
    · intro _ hDom; subst hDom; rfl
    · by_cases h : (addMonthsEom pe annualResultsMonths).toKey < appC3RenumberingCutoff.toKey
      · simp [h]
      · simp [h]
    · split <;> omega
  · refine ⟨by simp, by simp, by simp, ?_, ?_⟩
    · by_cases h : (addMonthsEom pe interimResultsMonths).toKey < appC3RenumberingCutoff.toKey
      · simp [h]
      · simp [h]
    · split <;> omega

theorem ch13_statutory_constants_verified :
    annualResultsMonths = 3 ∧
      annualReportMonths = 4 ∧
      interimResultsMonths = 2 ∧
      interimReportMonths = 3 ∧
      annualBlackoutDays = 60 ∧
      halfYearBlackoutDays = 30 ∧
      quarterlyBlackoutDays = 30 ∧
      appC3RenumberingCutoff.toISO = "2023-12-31" := by
  decide

/-! ## Strict CLI Parsers -/

private def parseIsoStrict (field raw : String) : Except String YMD := do
  if raw.length != 10 then
    throw s!"Invalid ISO date for {field}: {raw}"
  match parseISO raw with
  | none => throw s!"Invalid calendar date for {field}: {raw}"
  | some d =>
    if d.toISO != raw then
      throw s!"Non-canonical ISO date for {field}: {raw}"
    if d.toKey < firstAllowedDate.toKey || d.toKey > lastAllowedDate.toKey then
      throw s!"{field} out of supported range: {raw}"
    .ok d

private def parseFilingKind : String → Option FilingKind
  | "annual_results" => some .annualResults
  | "annual_report" => some .annualReport
  | "interim_results" => some .interimResults
  | "interim_report" => some .interimReport
  | _ => none

private def parseDomicile : String → Option IssuerDomicile
  | "hong_kong" => some .hongKong
  | "overseas_or_prc" => some .overseasOrPrc
  | _ => none

private def parseResultKind : String → Option ResultKind
  | "annual" => some .annual
  | "half_year" => some .halfYear
  | "quarterly" => some .quarterly
  | _ => none

private def parseCycleKind : String → Option CycleKind
  | "annual" => some .annual
  | "interim" => some .interim
  | _ => none

/-! ## CLI Evaluators & Registry Export -/

private def evalReportingDeadlineCli (args : List String) : Except String String :=
  match args with
  | [fkStr, domStr, peStr, actStr] => do
    let fk ← match parseFilingKind fkStr with
      | some v => .ok v
      | none => .error s!"Invalid filing_kind: {fkStr}"
    let dom ← match parseDomicile domStr with
      | some v => .ok v
      | none => .error s!"Invalid issuer_domicile: {domStr}"
    let pe ← parseIsoStrict "period_end_date" peStr
    let act ← parseIsoStrict "action_date" actStr
    if act.toKey < pe.toKey then
      throw "action_date must not precede period_end_date."
    let r := evalReportingDeadline fk dom pe act
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "reporting_deadline"),
      ("rule_id", jStr "hkex.mb_ch13_reporting_deadline"),
      ("regime_applied", jStr "hkex_mb_ch13_periodic_reporting"),
      ("filing_kind", jStr r.filingKind.toSlug),
      ("issuer_domicile", jStr r.issuerDomicile.toSlug),
      ("period_end_date", jStr r.periodEndDate.toISO),
      ("action_date", jStr r.actionDate.toISO),
      ("deadline_months", jNat r.deadlineMonths),
      ("deadline_date", jStr r.deadlineDate.toISO),
      ("days_until_deadline", jNat r.daysUntilDeadline),
      ("days_overdue", jNat r.daysOverdue),
      ("is_on_time", jBool r.isOnTime),
      ("status", jStr r.status),
      ("trading_suspension_risk", jBool r.tradingSuspensionRisk),
      ("rule_ref", jStr r.ruleRef),
      ("enforcement_ref", jStr "MB LR 13.50"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (reportingDeadlineTheorems.map jStr))
    ])
  | _ => .error "Usage: hkex-ch13-results-blackout reporting_deadline <filing_kind> <issuer_domicile> <period_end_date> <action_date>"

private def evalBlackoutWindowCli (args : List String) : Except String String :=
  match args with
  | [rkStr, peStr, pubStr, dealStr] => do
    let rk ← match parseResultKind rkStr with
      | some v => .ok v
      | none => .error s!"Invalid result_kind: {rkStr}"
    let pe ← parseIsoStrict "period_end_date" peStr
    let pub ← parseIsoStrict "publication_date" pubStr
    let deal ← parseIsoStrict "dealing_date" dealStr
    if pub.toKey < pe.toKey then
      throw "publication_date must not precede period_end_date."
    let r := evalBlackoutWindow rk pe pub deal
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "blackout_window"),
      ("rule_id", jStr "hkex.app_c3_blackout_window"),
      ("regime_applied", jStr r.regimeApplied),
      ("result_kind", jStr r.resultKind.toSlug),
      ("period_end_date", jStr r.periodEndDate.toISO),
      ("publication_date", jStr r.publicationDate.toISO),
      ("dealing_date", jStr r.dealingDate.toISO),
      ("standard_blackout_days", jNat r.standardBlackoutDays),
      ("days_period_end_to_publication", jNat r.daysPeriodEndToPublication),
      ("shorter_window_applied", jBool r.shorterWindowApplied),
      ("blackout_start_date", jStr r.blackoutStartDate.toISO),
      ("blackout_end_date", jStr r.blackoutEndDate.toISO),
      ("pre_publication_blackout_days", jNat r.prePublicationBlackoutDays),
      ("shorter_window_inclusive_anchor", jStr "day_after_period_end"),
      ("is_publication_day", jBool r.isPublicationDay),
      ("in_blackout_period", jBool r.inBlackoutPeriod),
      ("dealing_permitted", jBool r.dealingPermitted),
      ("exchange_notice_required", jBool r.exchangeNoticeRequired),
      ("status", jStr r.status),
      ("rule_ref", jStr r.ruleRef),
      ("notice_ref", jStr r.noticeRef),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (blackoutWindowTheorems.map jStr))
    ])
  | _ => .error "Usage: hkex-ch13-results-blackout blackout_window <result_kind> <period_end_date> <publication_date> <dealing_date>"

private def evalResultsCalendarCli (args : List String) : Except String String :=
  match args with
  | [ckStr, domStr, peStr] => do
    let ck ← match parseCycleKind ckStr with
      | some v => .ok v
      | none => .error s!"Invalid cycle_kind: {ckStr}"
    let dom ← match parseDomicile domStr with
      | some v => .ok v
      | none => .error s!"Invalid issuer_domicile: {domStr}"
    let pe ← parseIsoStrict "period_end_date" peStr
    let r := evalResultsCalendar ck dom pe
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "results_calendar"),
      ("rule_id", jStr "hkex.mb_ch13_results_calendar"),
      ("regime_applied", jStr r.regimeApplied),
      ("cycle_kind", jStr r.cycleKind.toSlug),
      ("issuer_domicile", jStr r.issuerDomicile.toSlug),
      ("period_end_date", jStr r.periodEndDate.toISO),
      ("results_deadline_months", jNat r.resultsDeadlineMonths),
      ("results_deadline_date", jStr r.resultsDeadlineDate.toISO),
      ("results_rule_ref", jStr r.resultsRuleRef),
      ("report_deadline_months", jNat r.reportDeadlineMonths),
      ("report_deadline_date", jStr r.reportDeadlineDate.toISO),
      ("report_rule_ref", jStr r.reportRuleRef),
      ("standard_blackout_days", jNat r.standardBlackoutDays),
      ("blackout_start_if_on_deadline", jStr r.blackoutStartIfOnDeadline.toISO),
      ("blackout_regime_ref", jStr r.blackoutRegimeRef),
      ("enforcement_ref", jStr "MB LR 13.50"),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (resultsCalendarTheorems.map jStr))
    ])
  | _ => .error "Usage: hkex-ch13-results-blackout results_calendar <cycle_kind> <issuer_domicile> <period_end_date>"

def evalCh13Cli (args : List String) : Except String String :=
  match args with
  | "reporting_deadline" :: rest => evalReportingDeadlineCli rest
  | "blackout_window" :: rest => evalBlackoutWindowCli rest
  | "results_calendar" :: rest => evalResultsCalendarCli rest
  | _ => .error "Usage: hk-rules hkex-ch13-results-blackout <reporting_deadline|blackout_window|results_calendar> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runCh13Cli (args : List String) : IO UInt32 :=
  runCli (evalCh13Cli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("hkex-ch13-results-blackout", runCh13Cli)
]

end HKRules.Rules.HKEX.Ch13ResultsBlackout
