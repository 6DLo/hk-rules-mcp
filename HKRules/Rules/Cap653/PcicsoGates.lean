/-
  HKRules.Rules.Cap653.PcicsoGates
  Clean-room formalization of Hong Kong Protection of Critical Infrastructures
  (Computer Systems) Ordinance (Cap. 653, PCICSO; Ord. No. 4 of 2025;
  L.N. 144 of 2025; commenced 2026-01-01).

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap653.PcicsoGates

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Constants -/

def ruleIdCap653 : String := "hk_statutes.cap653.pcicso_gates"

def commencementDate : YMD := { year := 2026, month := 1, day := 1 }
def commencementKey : Nat := 20260101

def minYear : Nat := 1900
def maxYear : Nat := 2100
def maxHours : Nat := 87_600
def maxDefaultDays : Nat := 3_650

def officeNotifyMonths : Nat := 1
def securityPlanSubmitMonths : Nat := 3
def riskAssessmentIntervalMonths : Nat := 12
def riskAssessmentReportMonths : Nat := 3
def securityAuditIntervalMonths : Nat := 24
def securityAuditReportMonths : Nat := 3

def coreDisruptionNotifyHours : Nat := 12
def otherIncidentNotifyHours : Nat := 48
def writtenFollowupNotifyHours : Nat := 48
def writtenReportDays : Nat := 14
def writtenReportHours : Nat := 336

def highSummaryBaseCents : Nat := 300_000_000
def highSummaryDailyCents : Nat := 6_000_000
def highIndictmentBaseCents : Nat := 500_000_000
def highIndictmentDailyCents : Nat := 10_000_000

def standardSummaryBaseCents : Nat := 30_000_000
def standardSummaryDailyCents : Nat := 3_000_000
def standardIndictmentBaseCents : Nat := 50_000_000
def standardIndictmentDailyCents : Nat := 5_000_000

def s58SummaryBaseCents : Nat := 10_000_000
def s58SummaryImprisonmentMonths : Nat := 6
def s58IndictmentBaseCents : Nat := 100_000_000
def s58IndictmentImprisonmentMonths : Nat := 24

def schedule1Sectors : List String := [
  "energy",
  "information_technology",
  "banking_and_financial_services",
  "air_transport",
  "land_transport",
  "maritime_transport",
  "healthcare_services",
  "telecommunications_and_broadcasting"
]

def cap653LeanTheorems : List String := [
  "HKRules.Rules.Cap653.PcicsoGates.commencement_routing_before_and_on_20260101",
  "HKRules.Rules.Cap653.PcicsoGates.schedule1_sector_count_and_scope_iff",
  "HKRules.Rules.Cap653.PcicsoGates.local_unit_requires_unit_and_employee_supervisor",
  "HKRules.Rules.Cap653.PcicsoGates.add_calendar_months_valid_and_clamped",
  "HKRules.Rules.Cap653.PcicsoGates.periodic_assurance_interval_boundaries",
  "HKRules.Rules.Cap653.PcicsoGates.incident_initial_deadline_12h_or_48h",
  "HKRules.Rules.Cap653.PcicsoGates.incident_followup_and_14d_report_boundaries",
  "HKRules.Rules.Cap653.PcicsoGates.penalty_total_exact_and_monotone_in_days",
  "HKRules.Rules.Cap653.PcicsoGates.indictment_dominates_summary_and_high_dominates_standard",
  "HKRules.Rules.Cap653.PcicsoGates.s58_confidentiality_applies_to_non_operators"
]

/-! ## Domain Types & Pure Evaluators -/

inductive EvalMode where
  | designationAndGovernance
  | periodicAssurance
  | incidentReporting
  | penaltyCeiling
  deriving Repr, DecidableEq

def EvalMode.toSlug : EvalMode → String
  | .designationAndGovernance => "designation_and_governance"
  | .periodicAssurance => "periodic_assurance"
  | .incidentReporting => "incident_reporting"
  | .penaltyCeiling => "penalty_ceiling"

inductive Sector where
  | energy
  | informationTechnology
  | bankingAndFinancialServices
  | airTransport
  | landTransport
  | maritimeTransport
  | healthcareServices
  | telecommunicationsAndBroadcasting
  | nonSchedule1Other
  deriving Repr, DecidableEq

def Sector.toSlug : Sector → String
  | .energy => "energy"
  | .informationTechnology => "information_technology"
  | .bankingAndFinancialServices => "banking_and_financial_services"
  | .airTransport => "air_transport"
  | .landTransport => "land_transport"
  | .maritimeTransport => "maritime_transport"
  | .healthcareServices => "healthcare_services"
  | .telecommunicationsAndBroadcasting => "telecommunications_and_broadcasting"
  | .nonSchedule1Other => "non_schedule1_other"

def Sector.inSchedule1 : Sector → Bool
  | .nonSchedule1Other => false
  | _ => true

inductive ProsecutionTrack where
  | summary
  | indictment
  deriving Repr, DecidableEq

def ProsecutionTrack.toSlug : ProsecutionTrack → String
  | .summary => "summary"
  | .indictment => "indictment"

inductive OffenceCategory where
  | s18InfoNotice
  | s19HkOffice
  | s20OperatorChange
  | s21SecurityUnit
  | s22MaterialChange
  | s23SecurityPlan
  | s24RiskAssessment
  | s25SecurityAudit
  | s26SecurityDrill
  | s27EmergencyPlan
  | s28IncidentNotification
  | s58Confidentiality
  deriving Repr, DecidableEq

def OffenceCategory.toSlug : OffenceCategory → String
  | .s18InfoNotice => "s18_info_notice_noncompliance"
  | .s19HkOffice => "s19_hk_office_noncompliance"
  | .s20OperatorChange => "s20_operator_change_notice"
  | .s21SecurityUnit => "s21_security_unit_noncompliance"
  | .s22MaterialChange => "s22_material_change_notice"
  | .s23SecurityPlan => "s23_security_plan_noncompliance"
  | .s24RiskAssessment => "s24_risk_assessment_noncompliance"
  | .s25SecurityAudit => "s25_security_audit_noncompliance"
  | .s26SecurityDrill => "s26_security_drill_nonparticipation"
  | .s27EmergencyPlan => "s27_emergency_plan_noncompliance"
  | .s28IncidentNotification => "s28_incident_notification"
  | .s58Confidentiality => "s58_confidentiality_disclosure"

def OffenceCategory.toCitation : OffenceCategory → String
  | .s18InfoNotice => "Cap. 653 s. 18(2)(a)"
  | .s19HkOffice => "Cap. 653 s. 19"
  | .s20OperatorChange => "Cap. 653 s. 20"
  | .s21SecurityUnit => "Cap. 653 s. 21"
  | .s22MaterialChange => "Cap. 653 s. 22"
  | .s23SecurityPlan => "Cap. 653 s. 23"
  | .s24RiskAssessment => "Cap. 653 s. 24"
  | .s25SecurityAudit => "Cap. 653 s. 25"
  | .s26SecurityDrill => "Cap. 653 s. 26"
  | .s27EmergencyPlan => "Cap. 653 s. 27"
  | .s28IncidentNotification => "Cap. 653 s. 28"
  | .s58Confidentiality => "Cap. 653 s. 58"

def OffenceCategory.isHighTier : OffenceCategory → Bool
  | .s18InfoNotice | .s20OperatorChange | .s26SecurityDrill | .s28IncidentNotification => true
  | _ => false

def OffenceCategory.hasDailyFine : OffenceCategory → Bool
  | .s26SecurityDrill | .s28IncidentNotification | .s58Confidentiality => false
  | _ => true

def OffenceCategory.appliesToNonOperator : OffenceCategory → Bool
  | .s18InfoNotice | .s58Confidentiality => true
  | _ => false

def OffenceCategory.toTierSlug : OffenceCategory → String
  | .s58Confidentiality => "confidentiality_s58"
  | .s18InfoNotice | .s20OperatorChange | .s26SecurityDrill | .s28IncidentNotification =>
    "high_tier_operator"
  | _ => "standard_tier_operator"

def isInForce (assessDate : YMD) : Bool :=
  decide (commencementKey ≤ assessDate.toKey)

def operatorInScope (assessDate : YMD) (isDesignated : Bool) : Bool :=
  isInForce assessDate && isDesignated

def penaltyInScope (assessDate : YMD) (isDesignated : Bool)
    (offence : OffenceCategory) : Bool :=
  isInForce assessDate && (offence.appliesToNonOperator || isDesignated)

def s18NonOperatorBaseCents (track : ProsecutionTrack) : Nat :=
  match track with
  | .summary => standardSummaryBaseCents
  | .indictment => standardIndictmentBaseCents

def s18NonOperatorDailyCents (track : ProsecutionTrack) : Nat :=
  match track with
  | .summary => standardSummaryDailyCents
  | .indictment => standardIndictmentDailyCents

def localUnitCompliant (hasUnit supervisedByEmployee : Bool) : Bool :=
  hasUnit && supervisedByEmployee

def governanceOverallCompliant (hasOffice hasUnit supervisedByEmployee : Bool) : Bool :=
  hasOffice && localUnitCompliant hasUnit supervisedByEmployee

def addCalendarMonths (d : YMD) (months : Nat) : YMD :=
  let total := (d.month - 1) + months
  let year := d.year + total / 12
  let month := (total % 12) + 1
  let maxDay := daysInMonth year month
  { year := year, month := month, day := min d.day maxDay }

def periodExpiryAux (desig completed : YMD) (interval k fuel : Nat) : YMD :=
  let expiry := addCalendarMonths desig (k * interval)
  match fuel with
  | 0 => expiry
  | f + 1 =>
    if completed.toKey ≤ expiry.toKey then expiry
    else periodExpiryAux desig completed interval (k + 1) f

def periodExpiryFor (desig completed : YMD) (interval : Nat) : YMD :=
  periodExpiryAux desig completed interval 1 199

def dateOverdue (current due : YMD) : Bool :=
  decide (due.toKey < current.toKey)

def reportOverdue (lastCompleted? lastReport? : Option YMD) (assessDate reportDue : YMD) : Bool :=
  match lastCompleted?, lastReport? with
  | none, _ => false
  | some _, none => dateOverdue assessDate reportDue
  | some _, some rep => dateOverdue rep reportDue

def initialNotifyDeadlineHours (coreDisrupted : Bool) : Nat :=
  if coreDisrupted then coreDisruptionNotifyHours else otherIncidentNotifyHours

def initialNotifyOverdue (coreDisrupted initialSubmitted : Bool) (hoursElapsed : Nat) : Bool :=
  (!initialSubmitted) && decide (hoursElapsed > initialNotifyDeadlineHours coreDisrupted)

def followupRequired (initialSubmitted initialInForm : Bool) : Bool :=
  initialSubmitted && (!initialInForm)

def followupOverdue (initialSubmitted initialInForm followupSubmitted : Bool)
    (hoursSincePrelim : Nat) : Bool :=
  followupRequired initialSubmitted initialInForm &&
    (!followupSubmitted) &&
    decide (hoursSincePrelim > writtenFollowupNotifyHours)

def writtenReportOverdue (reportSubmitted : Bool) (hoursElapsed : Nat) : Bool :=
  (!reportSubmitted) && decide (hoursElapsed > writtenReportHours)

def baseMaxFineCents (offence : OffenceCategory) (track : ProsecutionTrack) : Nat :=
  match offence, track with
  | .s58Confidentiality, .summary => s58SummaryBaseCents
  | .s58Confidentiality, .indictment => s58IndictmentBaseCents
  | o, .summary => if o.isHighTier then highSummaryBaseCents else standardSummaryBaseCents
  | o, .indictment => if o.isHighTier then highIndictmentBaseCents else standardIndictmentBaseCents

def dailyMaxFineCents (offence : OffenceCategory) (track : ProsecutionTrack) : Nat :=
  if !offence.hasDailyFine then 0
  else
    match track with
    | .summary => if offence.isHighTier then highSummaryDailyCents else standardSummaryDailyCents
    | .indictment => if offence.isHighTier then highIndictmentDailyCents else standardIndictmentDailyCents

def totalMaxFineCents (offence : OffenceCategory) (track : ProsecutionTrack) (days : Nat) : Nat :=
  baseMaxFineCents offence track + dailyMaxFineCents offence track * days

def maxImprisonmentMonths (offence : OffenceCategory) (track : ProsecutionTrack) : Nat :=
  match offence, track with
  | .s58Confidentiality, .summary => s58SummaryImprisonmentMonths
  | .s58Confidentiality, .indictment => s58IndictmentImprisonmentMonths
  | _, _ => 0

/-! ## Constructive Kernel Theorems -/

/-- Cap. 653 commencement routing: `2026-01-01` (Ord. No. 4 of 2025, L.N. 144 of 2025). -/
theorem commencement_routing_before_and_on_20260101 (d : YMD) :
    (isInForce d = true ↔ 20260101 ≤ d.toKey) ∧
      (d.toKey < 20260101 → isInForce d = false) ∧
      (isInForce commencementDate = true) := by
  refine ⟨?_, ?_, ?_⟩
  · simp only [isInForce, commencementKey]
    exact ⟨of_decide_eq_true, decide_eq_true⟩
  · intro hLt
    simp only [isInForce, commencementKey]
    exact decide_eq_false (by omega)
  · decide

/-- Schedule 1 contains 8 essential sectors; Cap. 653 scope covers both Category 1 (Schedule 1)
    and Category 2 (other designated vital infrastructures) when in force and designated. -/
theorem schedule1_sector_count_and_scope_iff (d : YMD) (isDesig : Bool) :
    schedule1Sectors.length = 8 ∧
      (operatorInScope d isDesig = true ↔ isInForce d = true ∧ isDesig = true) ∧
      (Sector.nonSchedule1Other.inSchedule1 = false) ∧
      (operatorInScope d true = isInForce d) := by
  refine ⟨by decide, ?_, rfl, ?_⟩
  · simp [operatorInScope, Bool.and_eq_true]
  · simp [operatorInScope]

/-- Category 1 s. 21 unit compliance requires both unit presence and direct employee supervision. -/
theorem local_unit_requires_unit_and_employee_supervisor
    (hasOffice hasUnit supervisedByEmp : Bool) :
    (localUnitCompliant hasUnit supervisedByEmp = true ↔
      hasUnit = true ∧ supervisedByEmp = true) ∧
    (governanceOverallCompliant hasOffice hasUnit supervisedByEmp = true ↔
      hasOffice = true ∧ hasUnit = true ∧ supervisedByEmp = true) := by
  constructor
  · simp [localUnitCompliant, Bool.and_eq_true]
  · simp [governanceOverallCompliant, localUnitCompliant, Bool.and_eq_true]

/-- Calendar-month addition preserves valid Gregorian month (1..12) and clamps day to month length. -/
theorem add_calendar_months_valid_and_clamped (d : YMD) (months : Nat) :
    let res := addCalendarMonths d months
    1 ≤ res.month ∧ res.month ≤ 12 ∧ res.day ≤ daysInMonth res.year res.month ∧
      res.day ≤ d.day := by
  dsimp [addCalendarMonths]
  refine ⟨by omega, by omega, Nat.min_le_right _ _, Nat.min_le_left _ _⟩

/-- Category 2 s. 24 (12m + 3m) and s. 25 (24m + 3m) overdue predicates are strict after due date. -/
theorem periodic_assurance_interval_boundaries
    (assessDate due completed rep repDue : YMD) :
    riskAssessmentIntervalMonths = 12 ∧
      riskAssessmentReportMonths = 3 ∧
      securityAuditIntervalMonths = 24 ∧
      securityAuditReportMonths = 3 ∧
      (dateOverdue assessDate due = true ↔ due.toKey < assessDate.toKey) ∧
      (dateOverdue due due = false) ∧
      (reportOverdue none none assessDate repDue = false) ∧
      (reportOverdue (some completed) none assessDate repDue = dateOverdue assessDate repDue) ∧
      (reportOverdue (some completed) (some rep) assessDate repDue = dateOverdue rep repDue) := by
  refine ⟨rfl, rfl, rfl, rfl, ?_, ?_, rfl, rfl, rfl⟩
  · simp [dateOverdue]
  · simp [dateOverdue]

/-- Schedule 6 item 1: initial incident notification deadline is 12h (core disrupted) or 48h (other). -/
theorem incident_initial_deadline_12h_or_48h
    (coreDisrupted : Bool) (h : Nat) :
    initialNotifyDeadlineHours true = 12 ∧
      initialNotifyDeadlineHours false = 48 ∧
      (initialNotifyOverdue coreDisrupted true h = false) ∧
      (initialNotifyOverdue true false h = true ↔ h > 12) ∧
      (initialNotifyOverdue false false h = true ↔ h > 48) := by
  refine ⟨rfl, rfl, ?_, ?_, ?_⟩
  · simp [initialNotifyOverdue]
  · simp [initialNotifyOverdue, initialNotifyDeadlineHours, coreDisruptionNotifyHours]
  · simp [initialNotifyOverdue, initialNotifyDeadlineHours, otherIncidentNotifyHours]

/-- Schedule 6 items 2 & 3: non-form follow-up deadline is 48h; full written report is 14d (336h). -/
theorem incident_followup_and_14d_report_boundaries
    (initSub inForm followSub repSub : Bool) (hPrelim hAware : Nat) :
    writtenFollowupNotifyHours = 48 ∧
      writtenReportDays = 14 ∧
      writtenReportHours = writtenReportDays * 24 ∧
      (followupRequired initSub inForm = true ↔ initSub = true ∧ inForm = false) ∧
      (followupOverdue initSub inForm followSub hPrelim = true ↔
        initSub = true ∧ inForm = false ∧ followSub = false ∧ hPrelim > 48) ∧
      (writtenReportOverdue repSub hAware = true ↔ repSub = false ∧ hAware > 336) := by
  refine ⟨rfl, rfl, by decide, ?_, ?_, ?_⟩
  · simp [followupRequired, Bool.and_eq_true]
  · simp [followupOverdue, followupRequired, writtenFollowupNotifyHours, Bool.and_eq_true, and_assoc]
  · simp [writtenReportOverdue, writtenReportHours, Bool.and_eq_true]

/-- Total statutory fine ceiling equals base + daily * days and is monotone in continuing default days. -/
theorem penalty_total_exact_and_monotone_in_days
    (offence : OffenceCategory) (track : ProsecutionTrack) (d₁ d₂ : Nat)
    (hOrd : d₁ ≤ d₂) :
    totalMaxFineCents offence track d₁ =
      baseMaxFineCents offence track + dailyMaxFineCents offence track * d₁ ∧
    totalMaxFineCents offence track d₁ ≤ totalMaxFineCents offence track d₂ := by
  refine ⟨rfl, ?_⟩
  unfold totalMaxFineCents
  have hMul : dailyMaxFineCents offence track * d₁ ≤ dailyMaxFineCents offence track * d₂ :=
    Nat.mul_le_mul_left _ hOrd
  omega

/-- Indictment ceilings strictly exceed summary ceilings; high-tier operator fines dominate standard-tier. -/
theorem indictment_dominates_summary_and_high_dominates_standard
    (offence : OffenceCategory) (days : Nat) :
    totalMaxFineCents offence .summary days ≤ totalMaxFineCents offence .indictment days ∧
      baseMaxFineCents offence .summary < baseMaxFineCents offence .indictment ∧
      highIndictmentBaseCents = 500_000_000 ∧
      standardIndictmentBaseCents = 50_000_000 ∧
      (offence ≠ .s58Confidentiality → offence.isHighTier = true →
        standardIndictmentBaseCents < baseMaxFineCents offence .indictment) := by
  cases offence <;> simp [totalMaxFineCents, baseMaxFineCents, dailyMaxFineCents,
    OffenceCategory.isHighTier, OffenceCategory.hasDailyFine,
    highSummaryBaseCents, highSummaryDailyCents, highIndictmentBaseCents, highIndictmentDailyCents,
    standardSummaryBaseCents, standardSummaryDailyCents, standardIndictmentBaseCents, standardIndictmentDailyCents,
    s58SummaryBaseCents, s58IndictmentBaseCents] <;> omega

/-- Section 58 confidentiality breach and s. 18(2)(b) non-operator information-notice failure apply
    even to non-CI operators and outside Schedule 1; s. 18(2)(b) uses the lower fine tier. -/
theorem s58_confidentiality_applies_to_non_operators
    (d : YMD) :
    (penaltyInScope d false .s58Confidentiality = isInForce d) ∧
      (penaltyInScope d false .s18InfoNotice = isInForce d) ∧
      (penaltyInScope d false .s28IncidentNotification = false) ∧
      (s18NonOperatorBaseCents .summary = 30_000_000) ∧
      (s18NonOperatorDailyCents .summary = 3_000_000) ∧
      (s18NonOperatorBaseCents .indictment = 50_000_000) ∧
      (s18NonOperatorDailyCents .indictment = 5_000_000) ∧
      (maxImprisonmentMonths .s58Confidentiality .summary = 6) ∧
      (maxImprisonmentMonths .s58Confidentiality .indictment = 24) ∧
      (dailyMaxFineCents .s58Confidentiality .indictment = 0) := by
  refine ⟨?_, ?_, ?_, rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩
  · simp [penaltyInScope, OffenceCategory.appliesToNonOperator]
  · simp [penaltyInScope, OffenceCategory.appliesToNonOperator]
  · simp [penaltyInScope, OffenceCategory.appliesToNonOperator]

/-! ## Strict CLI Parsers & JSON Helpers -/

private def jOptStr : Option String → String
  | none => "null"
  | some s => jStr s

private def jOptBool : Option Bool → String
  | none => "null"
  | some b => jBool b

private def jOptNat : Option Nat → String
  | none => "null"
  | some n => jNat n

private def isAsciiDigit (c : Char) : Bool :=
  c ≥ '0' && c ≤ '9'

private def parseStrictNat (field raw : String) (lo hi : Nat) : Except String Nat :=
  if raw.isEmpty then
    .error s!"Empty integer for {field}"
  else if raw.length > 1 && raw.startsWith "0" then
    .error s!"Leading zero rejected for {field}: {raw}"
  else if !raw.toList.all isAsciiDigit then
    .error s!"Non-digit integer for {field}: {raw}"
  else
    match raw.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"Integer out of range for {field}: {raw}"
    | none => .error s!"Invalid integer for {field}: {raw}"

private def parseFixedDigits (raw : String) (width : Nat) : Option Nat :=
  if raw.length == width && raw.toList.all isAsciiDigit then raw.toNat? else none

private def parseISOStrict (field raw : String) : Except String YMD :=
  if raw.length != 10 then
    .error s!"Invalid ISO date length for {field}: {raw}"
  else
    match raw.splitOn "-" with
    | [ys, ms, ds] =>
      match parseFixedDigits ys 4, parseFixedDigits ms 2, parseFixedDigits ds 2 with
      | some y, some m, some d =>
        let maxDay := daysInMonth y m
        if y ≥ minYear && y ≤ maxYear && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
          .ok { year := y, month := m, day := d }
        else
          .error s!"Out-of-range calendar date for {field}: {raw}"
      | _, _, _ => .error s!"Invalid ISO date digits for {field}: {raw}"
    | _ => .error s!"Invalid ISO date format for {field}: {raw}"

private def parseOptISOStrict (field raw : String) : Except String (Option YMD) :=
  if raw == "-" then .ok none else (parseISOStrict field raw).map some

private def parseBoolStrict (field raw : String) : Except String Bool :=
  match raw with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {raw}"

private def parseModeStrict (raw : String) : Except String EvalMode :=
  match raw with
  | "designation_and_governance" => .ok .designationAndGovernance
  | "periodic_assurance" => .ok .periodicAssurance
  | "incident_reporting" => .ok .incidentReporting
  | "penalty_ceiling" => .ok .penaltyCeiling
  | _ => .error s!"Invalid mode: {raw}"

private def parseSectorStrict (raw : String) : Except String Sector :=
  match raw with
  | "energy" => .ok .energy
  | "information_technology" => .ok .informationTechnology
  | "banking_and_financial_services" => .ok .bankingAndFinancialServices
  | "air_transport" => .ok .airTransport
  | "land_transport" => .ok .landTransport
  | "maritime_transport" => .ok .maritimeTransport
  | "healthcare_services" => .ok .healthcareServices
  | "telecommunications_and_broadcasting" => .ok .telecommunicationsAndBroadcasting
  | "non_schedule1_other" => .ok .nonSchedule1Other
  | _ => .error s!"Invalid sector: {raw}"

private def parseTrackStrict (raw : String) : Except String ProsecutionTrack :=
  match raw with
  | "summary" => .ok .summary
  | "indictment" => .ok .indictment
  | _ => .error s!"Invalid prosecution_track: {raw}"

private def parseOffenceStrict (raw : String) : Except String OffenceCategory :=
  match raw with
  | "s18_info_notice_noncompliance" => .ok .s18InfoNotice
  | "s19_hk_office_noncompliance" => .ok .s19HkOffice
  | "s20_operator_change_notice" => .ok .s20OperatorChange
  | "s21_security_unit_noncompliance" => .ok .s21SecurityUnit
  | "s22_material_change_notice" => .ok .s22MaterialChange
  | "s23_security_plan_noncompliance" => .ok .s23SecurityPlan
  | "s24_risk_assessment_noncompliance" => .ok .s24RiskAssessment
  | "s25_security_audit_noncompliance" => .ok .s25SecurityAudit
  | "s26_security_drill_nonparticipation" => .ok .s26SecurityDrill
  | "s27_emergency_plan_noncompliance" => .ok .s27EmergencyPlan
  | "s28_incident_notification" => .ok .s28IncidentNotification
  | "s58_confidentiality_disclosure" => .ok .s58Confidentiality
  | _ => .error s!"Invalid offence_category: {raw}"

private def renderReceipt
    (mode : EvalMode)
    (assessDate : YMD)
    (sector : Sector)
    (isDesig inForce inScope : Bool)
    (regime : String)
    (desigDate? officeDue? planDue? erpDue? : Option YMD := none)
    (hasOffice? hasUnit? empSup? localUnitOk? : Option Bool := none)
    (raDue? : Option YMD := none)
    (raOverdue? : Option Bool := none)
    (raRepDue? : Option YMD := none)
    (raRepOverdue? annualOk? : Option Bool := none)
    (auditDue? : Option YMD := none)
    (auditOverdue? : Option Bool := none)
    (auditRepDue? : Option YMD := none)
    (auditRepOverdue? biennialOk? : Option Bool := none)
    (coreDisrupted? : Option Bool := none)
    (initDl? : Option Nat := none)
    (initOverdue? followReq? : Option Bool := none)
    (followDl? : Option Nat := none)
    (followOverdue? : Option Bool := none)
    (repDlDays? repDlHrs? : Option Nat := none)
    (repOverdue? : Option Bool := none)
    (offenceSlug? trackSlug? : Option String := none)
    (contDays? : Option Nat := none)
    (penTier? citation? : Option String := none)
    (appliesNonOp? hasDaily? : Option Bool := none)
    (baseFine? dailyFine? totalFine? imprisonMonths? : Option Nat := none)
    (overall? : Option Bool := none) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleIdCap653),
    ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
    ("lean_theorems", jArr (cap653LeanTheorems.map jStr)),
    ("mode", jStr mode.toSlug),
    ("assessment_date", jStr assessDate.toISO),
    ("commencement_date", jStr commencementDate.toISO),
    ("statute_in_force", jBool inForce),
    ("regime_applied", jStr regime),
    ("sector", jStr sector.toSlug),
    ("in_schedule1_sector", jBool sector.inSchedule1),
    ("is_designated_operator", jBool isDesig),
    ("in_scope", jBool inScope),
    ("designation_date", jOptStr (desigDate?.map YMD.toISO)),
    ("office_address_notify_due_date", jOptStr (officeDue?.map YMD.toISO)),
    ("security_plan_due_date", jOptStr (planDue?.map YMD.toISO)),
    ("emergency_response_plan_due_date", jOptStr (erpDue?.map YMD.toISO)),
    ("has_hk_office", jOptBool hasOffice?),
    ("has_security_management_unit", jOptBool hasUnit?),
    ("unit_supervised_by_employee", jOptBool empSup?),
    ("local_unit_compliant", jOptBool localUnitOk?),
    ("risk_assessment_due_date", jOptStr (raDue?.map YMD.toISO)),
    ("risk_assessment_overdue", jOptBool raOverdue?),
    ("risk_assessment_report_due_date", jOptStr (raRepDue?.map YMD.toISO)),
    ("risk_assessment_report_overdue", jOptBool raRepOverdue?),
    ("annual_cadence_compliant", jOptBool annualOk?),
    ("security_audit_due_date", jOptStr (auditDue?.map YMD.toISO)),
    ("security_audit_overdue", jOptBool auditOverdue?),
    ("security_audit_report_due_date", jOptStr (auditRepDue?.map YMD.toISO)),
    ("security_audit_report_overdue", jOptBool auditRepOverdue?),
    ("biennial_cadence_compliant", jOptBool biennialOk?),
    ("core_function_disrupted", jOptBool coreDisrupted?),
    ("initial_notify_deadline_hours", jOptNat initDl?),
    ("initial_notify_overdue", jOptBool initOverdue?),
    ("written_followup_required", jOptBool followReq?),
    ("written_followup_deadline_hours", jOptNat followDl?),
    ("written_followup_overdue", jOptBool followOverdue?),
    ("written_report_deadline_days", jOptNat repDlDays?),
    ("written_report_deadline_hours", jOptNat repDlHrs?),
    ("written_report_overdue", jOptBool repOverdue?),
    ("offence_category", jOptStr offenceSlug?),
    ("prosecution_track", jOptStr trackSlug?),
    ("continuing_default_days", jOptNat contDays?),
    ("penalty_tier", jOptStr penTier?),
    ("statutory_citation", jOptStr citation?),
    ("applies_to_non_operator", jOptBool appliesNonOp?),
    ("has_daily_default_fine", jOptBool hasDaily?),
    ("base_max_fine_cents", jOptNat baseFine?),
    ("daily_max_fine_cents", jOptNat dailyFine?),
    ("total_max_fine_cents", jOptNat totalFine?),
    ("max_imprisonment_months", jOptNat imprisonMonths?),
    ("overall_compliant", jOptBool overall?)
  ]

def evalCap653Cli (args : List String) : Except String String :=
  match args with
  | modeStr :: assessStr :: sectorStr :: isDesigStr :: rest => do
    let mode ← parseModeStrict modeStr
    let assessDate ← parseISOStrict "assessment_date" assessStr
    let sector ← parseSectorStrict sectorStr
    let isDesig ← parseBoolStrict "is_designated_operator" isDesigStr
    let inForce := isInForce assessDate
    match mode with
    | .designationAndGovernance =>
      let inScope := operatorInScope assessDate isDesig
      let regime :=
        if !inForce then "pre_commencement"
        else if inScope then "designated_operator_in_scope"
        else "out_of_scope"
      if !isDesig then
        if !rest.isEmpty then .error "Unexpected extra args for non-designated governance mode"
        else .ok (renderReceipt mode assessDate sector isDesig inForce inScope regime)
      else
        match rest with
        | [desigStr, hasOfficeStr, hasUnitStr, empSupStr] => do
          let desigDate ← parseISOStrict "designation_date" desigStr
          if desigDate.toKey > assessDate.toKey then
            .error "designation_date must be on or before assessment_date"
          if inForce && desigDate.toKey < commencementKey then
            .error "designation_date cannot precede commencement date 2026-01-01 when statute is in force"
          let hasOffice ← parseBoolStrict "has_hk_office" hasOfficeStr
          let hasUnit ← parseBoolStrict "has_security_management_unit" hasUnitStr
          let empSup ← parseBoolStrict "unit_supervised_by_employee" empSupStr
          if !inScope then
            return renderReceipt mode assessDate sector isDesig inForce inScope regime
              (desigDate? := some desigDate)
              (hasOffice? := some hasOffice)
              (hasUnit? := some hasUnit)
              (empSup? := some empSup)
          else
            let officeDue := addCalendarMonths desigDate officeNotifyMonths
            let planDue := addCalendarMonths desigDate securityPlanSubmitMonths
            let unitOk := localUnitCompliant hasUnit empSup
            let overall := governanceOverallCompliant hasOffice hasUnit empSup
            return renderReceipt mode assessDate sector isDesig inForce inScope regime
              (desigDate? := some desigDate)
              (officeDue? := some officeDue)
              (planDue? := some planDue)
              (erpDue? := some planDue)
              (hasOffice? := some hasOffice)
              (hasUnit? := some hasUnit)
              (empSup? := some empSup)
              (localUnitOk? := some unitOk)
              (overall? := some overall)
        | _ => .error "designation_and_governance requires 4 args when is_designated_operator=true"
    | .periodicAssurance =>
      let inScope := operatorInScope assessDate isDesig
      let regime :=
        if !inForce then "pre_commencement"
        else if inScope then "designated_operator_in_scope"
        else "out_of_scope"
      if !isDesig then
        if !rest.isEmpty then .error "Unexpected extra args for non-designated assurance mode"
        else .ok (renderReceipt mode assessDate sector isDesig inForce inScope regime)
      else
        match rest with
        | [desigStr, lastRaStr, lastRaRepStr, lastAuditStr, lastAuditRepStr] => do
          let desigDate ← parseISOStrict "designation_date" desigStr
          if desigDate.toKey > assessDate.toKey then
            .error "designation_date must be on or before assessment_date"
          if inForce && desigDate.toKey < commencementKey then
            .error "designation_date cannot precede commencement date 2026-01-01 when statute is in force"
          let lastRa? ← parseOptISOStrict "last_risk_assessment_date" lastRaStr
          let lastRaRep? ← parseOptISOStrict "last_risk_assessment_report_date" lastRaRepStr
          let lastAudit? ← parseOptISOStrict "last_security_audit_date" lastAuditStr
          let lastAuditRep? ← parseOptISOStrict "last_security_audit_report_date" lastAuditRepStr
          match lastRa? with
          | some d =>
            if d.toKey < desigDate.toKey || d.toKey > assessDate.toKey then
              .error "last_risk_assessment_date out of chronological bounds"
          | none => pure ()
          match lastRaRep? with
          | some rep =>
            match lastRa? with
            | none => .error "last_risk_assessment_report_date requires last_risk_assessment_date"
            | some d =>
              if rep.toKey < d.toKey || rep.toKey > assessDate.toKey then
                .error "last_risk_assessment_report_date out of chronological bounds"
          | none => pure ()
          match lastAudit? with
          | some d =>
            if d.toKey < desigDate.toKey || d.toKey > assessDate.toKey then
              .error "last_security_audit_date out of chronological bounds"
          | none => pure ()
          match lastAuditRep? with
          | some rep =>
            match lastAudit? with
            | none => .error "last_security_audit_report_date requires last_security_audit_date"
            | some d =>
              if rep.toKey < d.toKey || rep.toKey > assessDate.toKey then
                .error "last_security_audit_report_date out of chronological bounds"
          | none => pure ()
          if !inScope then
            return renderReceipt mode assessDate sector isDesig inForce inScope regime
              (desigDate? := some desigDate)
          else
            let (raDue, raRepDue, raRepOv) :=
              match lastRa? with
              | none =>
                let due := addCalendarMonths desigDate riskAssessmentIntervalMonths
                (due, addCalendarMonths due riskAssessmentReportMonths, false)
              | some completed =>
                let exp := periodExpiryFor desigDate completed riskAssessmentIntervalMonths
                let repDue := addCalendarMonths exp riskAssessmentReportMonths
                let nextDue := addCalendarMonths exp riskAssessmentIntervalMonths
                (nextDue, repDue, reportOverdue lastRa? lastRaRep? assessDate repDue)
            let raOv := dateOverdue assessDate raDue
            let annualOk := (!raOv) && (!raRepOv)
            let (auditDue, auditRepDue, auditRepOv) :=
              match lastAudit? with
              | none =>
                let due := addCalendarMonths desigDate securityAuditIntervalMonths
                (due, addCalendarMonths due securityAuditReportMonths, false)
              | some completed =>
                let exp := periodExpiryFor desigDate completed securityAuditIntervalMonths
                let repDue := addCalendarMonths exp securityAuditReportMonths
                let nextDue := addCalendarMonths exp securityAuditIntervalMonths
                (nextDue, repDue, reportOverdue lastAudit? lastAuditRep? assessDate repDue)
            let auditOv := dateOverdue assessDate auditDue
            let biennialOk := (!auditOv) && (!auditRepOv)
            return renderReceipt mode assessDate sector isDesig inForce inScope regime
              (desigDate? := some desigDate)
              (raDue? := some raDue)
              (raOverdue? := some raOv)
              (raRepDue? := some raRepDue)
              (raRepOverdue? := some raRepOv)
              (annualOk? := some annualOk)
              (auditDue? := some auditDue)
              (auditOverdue? := some auditOv)
              (auditRepDue? := some auditRepDue)
              (auditRepOverdue? := some auditRepOv)
              (biennialOk? := some biennialOk)
              (overall? := some (annualOk && biennialOk))
        | _ => .error "periodic_assurance requires 5 args when is_designated_operator=true"
    | .incidentReporting =>
      match rest with
      | [coreStr, hrsStr, initSubStr, inFormStr, hPrelimStr, followSubStr, repSubStr] => do
        let core ← parseBoolStrict "core_function_disrupted" coreStr
        let hrs ← parseStrictNat "hours_since_awareness" hrsStr 0 maxHours
        let initSub ← parseBoolStrict "initial_notice_submitted" initSubStr
        let inForm ← parseBoolStrict "initial_notice_in_specified_form" inFormStr
        if (!initSub) && inForm then
          .error "initial_notice_in_specified_form cannot be true when initial_notice_submitted is false"
        let fReq := followupRequired initSub inForm
        let hPrelim ←
          if fReq then
            let p ← parseStrictNat "hours_since_preliminary_notice" hPrelimStr 0 maxHours
            if p > hrs then .error "hours_since_preliminary_notice cannot exceed hours_since_awareness"
            pure p
          else
            if hPrelimStr != "-" then .error "Unexpected hours_since_preliminary_notice"
            pure 0
        let fSub ←
          if fReq then parseBoolStrict "written_followup_submitted" followSubStr
          else
            if followSubStr != "-" then .error "Unexpected written_followup_submitted"
            pure false
        let repSub ← parseBoolStrict "written_report_submitted" repSubStr
        let inScope := operatorInScope assessDate isDesig
        let regime :=
          if !inForce then "pre_commencement"
          else if inScope then "designated_operator_in_scope"
          else "out_of_scope"
        if !inScope then
          return renderReceipt mode assessDate sector isDesig inForce inScope regime
            (coreDisrupted? := some core)
        else
          let initDl := initialNotifyDeadlineHours core
          let initOv := initialNotifyOverdue core initSub hrs
          let fOv := followupOverdue initSub inForm fSub hPrelim
          let repOv := writtenReportOverdue repSub hrs
          return renderReceipt mode assessDate sector isDesig inForce inScope regime
            (coreDisrupted? := some core)
            (initDl? := some initDl)
            (initOverdue? := some initOv)
            (followReq? := some fReq)
            (followDl? := if fReq then some writtenFollowupNotifyHours else none)
            (followOverdue? := some fOv)
            (repDlDays? := some writtenReportDays)
            (repDlHrs? := some writtenReportHours)
            (repOverdue? := some repOv)
            (overall? := some ((!initOv) && (!fOv) && (!repOv)))
      | _ => .error "incident_reporting requires 7 args"
    | .penaltyCeiling =>
      match rest with
      | [offenceStr, trackStr, daysStr] => do
        let offence ← parseOffenceStrict offenceStr
        let track ← parseTrackStrict trackStr
        let days ← parseStrictNat "continuing_default_days" daysStr 0 maxDefaultDays
        let nonOp := offence.appliesToNonOperator
        let isS18NonOp := offence == .s18InfoNotice && (!isDesig)
        let inScope := penaltyInScope assessDate isDesig offence
        let regime :=
          if !inForce then "pre_commencement"
          else if offence == .s58Confidentiality then "s58_general_confidentiality"
          else if isS18NonOp then "s18_non_operator_info_notice"
          else if inScope then "designated_operator_in_scope"
          else "out_of_scope"
        if !inScope then
          return renderReceipt mode assessDate sector isDesig inForce inScope regime
            (offenceSlug? := some offence.toSlug)
            (trackSlug? := some track.toSlug)
            (contDays? := some days)
            (penTier? := some "not_applicable")
            (citation? := none)
            (appliesNonOp? := some nonOp)
            (hasDaily? := some false)
            (baseFine? := some 0)
            (dailyFine? := some 0)
            (totalFine? := some 0)
            (imprisonMonths? := some 0)
        else if isS18NonOp then
          let base := s18NonOperatorBaseCents track
          let daily := s18NonOperatorDailyCents track
          let total := base + daily * days
          return renderReceipt mode assessDate sector isDesig inForce inScope regime
            (offenceSlug? := some offence.toSlug)
            (trackSlug? := some track.toSlug)
            (contDays? := some days)
            (penTier? := some "s18_non_operator")
            (citation? := some "Cap. 653 s. 18(2)(b)")
            (appliesNonOp? := some nonOp)
            (hasDaily? := some true)
            (baseFine? := some base)
            (dailyFine? := some daily)
            (totalFine? := some total)
            (imprisonMonths? := some 0)
        else
          let base := baseMaxFineCents offence track
          let daily := dailyMaxFineCents offence track
          let total := totalMaxFineCents offence track days
          let impr := maxImprisonmentMonths offence track
          return renderReceipt mode assessDate sector isDesig inForce inScope regime
            (offenceSlug? := some offence.toSlug)
            (trackSlug? := some track.toSlug)
            (contDays? := some days)
            (penTier? := some offence.toTierSlug)
            (citation? := some offence.toCitation)
            (appliesNonOp? := some nonOp)
            (hasDaily? := some offence.hasDailyFine)
            (baseFine? := some base)
            (dailyFine? := some daily)
            (totalFine? := some total)
            (imprisonMonths? := some impr)
      | _ => .error "penalty_ceiling requires 3 args"
  | _ => .error "Usage: hk-rules cap653-pcicso <mode> <assessment_date> <sector> <is_designated> ..."

private def runCap653Cli (args : List String) : IO UInt32 := do
  match evalCap653Cli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap653-pcicso", runCap653Cli)
]

end HKRules.Rules.Cap653.PcicsoGates
