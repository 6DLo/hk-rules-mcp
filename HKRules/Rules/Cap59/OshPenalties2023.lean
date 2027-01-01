/-
  HKRules.Rules.Cap59.OshPenalties2023
  Clean-room formalization of Hong Kong Cap. 59 FIUO & Cap. 509 OSH 2023 Penalty
  Overhaul (Ord. No. 5 of 2023, effective 2023-04-28), 9-month summary prosecution
  limitation bar, and Cap. 282 s. 15 accident reporting windows:
  - Effective-date routing on 2023-04-28 (no retrospective effect)
  - Employer general duty (Cap. 59 s. 6A(3)-(4) / Cap. 509 s. 6(3)-(4)):
    HK$10M indictment (0m non-wilful / 24m wilful) with mandatory turnover consideration
    vs HK$3M summary (pre-2023: HK$500k Cap. 59 vs HK$200k Cap. 509, summary only)
  - Employee general duty (Cap. 59 s. 6B(2)-(3) / Cap. 509 s. 8):
    HK$150k post-2023 vs pre-2023 HK$25k non-wilful / HK$50k wilful (Cap. 59) or HK$50k (Cap. 509),
    summary only, 6m if wilful/reckless
  - Improvement notice (Cap. 509 s. 9(5)): HK$400k vs HK$200k, 12m
  - Suspension notice (Cap. 509 s. 10(6)): HK$1M + HK$100k/day vs HK$500k + HK$50k/day, 12m
  - Summary prosecution bar: 9m post-2023 vs 6m pre-2023 (calendar month clamping)
  - Cap. 282 s. 15 reporting: 7d fatal (Form 2), 14d non-fatal (Form 2 / 2B), HK$50k Level 5
  - Strict CLI parser rejecting leading zeros, whitespace, invalid dates, and `-0`
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap59.OshPenalties2023

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants -/

def ruleId : String := "cap59_cap509.osh_penalties_2023"
def cutoff20230428 : YMD := { year := 2023, month := 4, day := 28 }
def firstAllowedDate : YMD := { year := 1900, month := 1, day := 1 }
def lastAllowedDate : YMD := { year := 2100, month := 12, day := 31 }
def maxContinuingBreachDays : Nat := 3650

def cap59OshLeanTheorems : List String := [
  "HKRules.Rules.Cap59.OshPenalties2023.osh_regime_routes_by_cutoff",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_summary_limitation_months_by_regime",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_pre2023_indictment_unavailable_and_downgraded",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_indictment_effective_iff_post2023_employer_gd",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_post2023_employer_gd_indictment_10m_turnover_wilful_24m",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_post2023_employer_gd_summary_3m",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_pre2023_employer_gd_cap59_vs_cap509_distinction",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_employee_gd_summary_only_and_fine_jump",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_notice_penalties_and_daily_fine_exact",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_post2023_fine_strictly_dominates_pre2023",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_continuing_fine_total_exact",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_prosecution_time_barred_iff",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_prosecution_days_exact_when_not_barred",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_cap282_reporting_window_exact",
  "HKRules.Rules.Cap59.OshPenalties2023.osh_cap282_late_penalty_level5_iff"
]

/-! ## Domain Types -/

inductive Ordinance where
  | cap59Fiuo
  | cap509Osho
  deriving Repr, DecidableEq

def Ordinance.toSlug : Ordinance → String
  | .cap59Fiuo => "cap59_fiuo"
  | .cap509Osho => "cap509_osho"

def parseOrdinance : String → Option Ordinance
  | "cap59_fiuo" => some .cap59Fiuo
  | "cap509_osho" => some .cap509Osho
  | _ => none

inductive OffenceCategory where
  | employerGeneralDuty
  | employeeGeneralDuty
  | improvementNotice
  | suspensionNotice
  deriving Repr, DecidableEq

def OffenceCategory.toSlug : OffenceCategory → String
  | .employerGeneralDuty => "employer_general_duty"
  | .employeeGeneralDuty => "employee_general_duty"
  | .improvementNotice => "improvement_notice"
  | .suspensionNotice => "suspension_notice"

def parseOffenceCategory : String → Option OffenceCategory
  | "employer_general_duty" => some .employerGeneralDuty
  | "employee_general_duty" => some .employeeGeneralDuty
  | "improvement_notice" => some .improvementNotice
  | "suspension_notice" => some .suspensionNotice
  | _ => none

inductive ProsecutionMode where
  | summary
  | indictment
  deriving Repr, DecidableEq

def ProsecutionMode.toSlug : ProsecutionMode → String
  | .summary => "summary"
  | .indictment => "indictment"

def parseProsecutionMode : String → Option ProsecutionMode
  | "summary" => some .summary
  | "indictment" => some .indictment
  | _ => none

inductive AccidentSeverity where
  | none
  | nonFatalLe3Days
  | nonFatalGt3Days
  | fatal
  deriving Repr, DecidableEq

def AccidentSeverity.toSlug : AccidentSeverity → String
  | .none => "none"
  | .nonFatalLe3Days => "non_fatal_le_3_days"
  | .nonFatalGt3Days => "non_fatal_gt_3_days"
  | .fatal => "fatal"

def parseAccidentSeverity : String → Option AccidentSeverity
  | "none" => some .none
  | "non_fatal_le_3_days" => some .nonFatalLe3Days
  | "non_fatal_gt_3_days" => some .nonFatalGt3Days
  | "fatal" => some .fatal
  | _ => none

/-! ## Statutory Helpers -/

def isPost2023 (d : YMD) : Bool :=
  decide (d.toKey ≥ cutoff20230428.toKey)

def regimeSlug (d : YMD) : String :=
  if isPost2023 d then "post_2023_overhaul_regime" else "pre_2023_legacy_regime"

def statutoryCitation (ord : Ordinance) (cat : OffenceCategory) : String :=
  match cat, ord with
  | .employerGeneralDuty, .cap59Fiuo => "Cap. 59 s. 6A(3)-(4)"
  | .employerGeneralDuty, .cap509Osho => "Cap. 509 s. 6(3)-(4)"
  | .employeeGeneralDuty, .cap59Fiuo => "Cap. 59 s. 6B(2)-(3)"
  | .employeeGeneralDuty, .cap509Osho => "Cap. 509 s. 8"
  | .improvementNotice, _ => "Cap. 509 s. 9(5)"
  | .suspensionNotice, _ => "Cap. 509 s. 10(6)"

def summaryLimitationMonths (d : YMD) : Nat :=
  if d.toKey ≥ cutoff20230428.toKey then 9 else 6

def addMonths (d : YMD) (months : Nat) : YMD :=
  let total := (d.month - 1) + months
  let targetYear := d.year + (total / 12)
  let targetMonth := (total % 12) + 1
  let targetDay := min d.day (daysInMonth targetYear targetMonth)
  { year := targetYear, month := targetMonth, day := targetDay }

def indictmentAvailableFor (post2023 : Bool) (cat : OffenceCategory) : Bool :=
  post2023 && (cat == .employerGeneralDuty)

def effectiveModeFor (post2023 : Bool) (cat : OffenceCategory) (req : ProsecutionMode) : ProsecutionMode :=
  if req == .indictment && indictmentAvailableFor post2023 cat then .indictment else .summary

def maxFineCentsFor (ord : Ordinance) (cat : OffenceCategory) (req : ProsecutionMode) (wilful : Bool) (post2023 : Bool) : Nat :=
  match post2023, cat, req, ord, wilful with
  | true, .employerGeneralDuty, .indictment, _, _ => 1000000000
  | true, .employerGeneralDuty, .summary, _, _ => 300000000
  | false, .employerGeneralDuty, _, .cap59Fiuo, _ => 50000000
  | false, .employerGeneralDuty, _, .cap509Osho, _ => 20000000
  | true, .employeeGeneralDuty, _, _, _ => 15000000
  | false, .employeeGeneralDuty, _, .cap59Fiuo, false => 2500000
  | false, .employeeGeneralDuty, _, .cap59Fiuo, true => 5000000
  | false, .employeeGeneralDuty, _, .cap509Osho, _ => 5000000
  | true, .improvementNotice, _, _, _ => 40000000
  | false, .improvementNotice, _, _, _ => 20000000
  | true, .suspensionNotice, _, _, _ => 100000000
  | false, .suspensionNotice, _, _, _ => 50000000

def maxImprisonmentMonthsFor (cat : OffenceCategory) (req : ProsecutionMode) (wilful : Bool) (post2023 : Bool) : Nat :=
  match cat with
  | .employerGeneralDuty =>
    if post2023 && req == .indictment then (if wilful then 24 else 0) else if wilful then 6 else 0
  | .employeeGeneralDuty =>
    if wilful then 6 else 0
  | .improvementNotice => 12
  | .suspensionNotice => 12

def dailyContinuingFineCentsFor (cat : OffenceCategory) (post2023 : Bool) : Nat :=
  match cat with
  | .suspensionNotice => if post2023 then 10000000 else 5000000
  | _ => 0

def cap282WindowDays : AccidentSeverity → Nat
  | .none => 0
  | .fatal => 7
  | .nonFatalLe3Days => 14
  | .nonFatalGt3Days => 14

def cap282RequiredForm : AccidentSeverity → Option String
  | .none => none
  | .fatal => some "Form 2"
  | .nonFatalGt3Days => some "Form 2"
  | .nonFatalLe3Days => some "Form 2B"

def cap282MaxFineCents : AccidentSeverity → Nat
  | .none => 0
  | _ => 5000000

/-! ## Evaluator Core -/

structure EvalInput where
  ordinance : Ordinance
  offenceCategory : OffenceCategory
  offenceDate : YMD
  requestedMode : ProsecutionMode
  wilfulOrReckless : Bool
  continuingBreachDays : Nat
  prosecutionCommencedDate : Option YMD
  accidentSeverity : AccidentSeverity
  accidentDate : Option YMD
  noticeFiledDate : Option YMD
  deriving Repr, DecidableEq

structure EvalResult where
  regimeApplied : String
  ordinance : Ordinance
  offenceCategory : OffenceCategory
  statutoryCitation : String
  offenceDate : YMD
  requestedMode : ProsecutionMode
  effectiveMode : ProsecutionMode
  indictmentAvailable : Bool
  indictmentDowngraded : Bool
  wilfulOrReckless : Bool
  maxFineCents : Nat
  maxImprisonmentMonths : Nat
  dailyContinuingFineCents : Nat
  continuingBreachDays : Nat
  continuingFineAccruedCents : Nat
  totalMaxFineCents : Nat
  turnoverConsiderationRequired : Bool
  summaryLimitationMonths : Nat
  summaryProsecutionDeadline : YMD
  summaryTimeBarApplies : Bool
  prosecutionCommencedDate : Option YMD
  prosecutionTimeBarred : Bool
  daysRemainingToProsecute : Nat
  daysOverdueToProsecute : Nat
  accidentSeverity : AccidentSeverity
  accidentDate : Option YMD
  cap282WindowDays : Nat
  cap282RequiredForm : Option String
  cap282ReportingDeadline : Option YMD
  noticeFiledDate : Option YMD
  cap282ReportingLate : Bool
  cap282DaysRemaining : Nat
  cap282DaysOverdue : Nat
  cap282MaxFineCents : Nat
  deriving Repr, DecidableEq

def evalCore (inp : EvalInput) : EvalResult :=
  let post := isPost2023 inp.offenceDate
  let indAvail := indictmentAvailableFor post inp.offenceCategory
  let effMode := effectiveModeFor post inp.offenceCategory inp.requestedMode
  let downgraded := (inp.requestedMode == .indictment) && !indAvail
  let maxFine := maxFineCentsFor inp.ordinance inp.offenceCategory inp.requestedMode inp.wilfulOrReckless post
  let maxImpr := maxImprisonmentMonthsFor inp.offenceCategory inp.requestedMode inp.wilfulOrReckless post
  let dailyFine := dailyContinuingFineCentsFor inp.offenceCategory post
  let accrued := dailyFine * inp.continuingBreachDays
  let totalFine := maxFine + accrued
  let turnoverReq := effMode == .indictment
  let limMonths := summaryLimitationMonths inp.offenceDate
  let sumDeadline := addMonths inp.offenceDate limMonths
  let timeBarApplies := effMode == .summary
  let (timeBarred, remPros, ovdPros) :=
    match inp.prosecutionCommencedDate with
    | none => (false, 0, 0)
    | some p =>
      if !timeBarApplies then
        (false, 0, 0)
      else if p.toKey > sumDeadline.toKey then
        (true, 0, toDayNum p - toDayNum sumDeadline)
      else
        (false, toDayNum sumDeadline - toDayNum p, 0)
  let anchor? : Option YMD :=
    if inp.accidentSeverity == .none then none
    else some (inp.accidentDate.getD inp.offenceDate)
  let winDays := cap282WindowDays inp.accidentSeverity
  let reqForm := cap282RequiredForm inp.accidentSeverity
  let repDeadline? := anchor?.map (fun a => addDays a winDays)
  let c282Fine := cap282MaxFineCents inp.accidentSeverity
  let (c282Late, c282Rem, c282Ovd) :=
    match repDeadline?, inp.noticeFiledDate with
    | some dl, some nf =>
      if nf.toKey > dl.toKey then
        (true, 0, toDayNum nf - toDayNum dl)
      else
        (false, toDayNum dl - toDayNum nf, 0)
    | _, _ => (false, 0, 0)
  {
    regimeApplied := regimeSlug inp.offenceDate
    ordinance := inp.ordinance
    offenceCategory := inp.offenceCategory
    statutoryCitation := statutoryCitation inp.ordinance inp.offenceCategory
    offenceDate := inp.offenceDate
    requestedMode := inp.requestedMode
    effectiveMode := effMode
    indictmentAvailable := indAvail
    indictmentDowngraded := downgraded
    wilfulOrReckless := inp.wilfulOrReckless
    maxFineCents := maxFine
    maxImprisonmentMonths := maxImpr
    dailyContinuingFineCents := dailyFine
    continuingBreachDays := inp.continuingBreachDays
    continuingFineAccruedCents := accrued
    totalMaxFineCents := totalFine
    turnoverConsiderationRequired := turnoverReq
    summaryLimitationMonths := limMonths
    summaryProsecutionDeadline := sumDeadline
    summaryTimeBarApplies := timeBarApplies
    prosecutionCommencedDate := inp.prosecutionCommencedDate
    prosecutionTimeBarred := timeBarred
    daysRemainingToProsecute := remPros
    daysOverdueToProsecute := ovdPros
    accidentSeverity := inp.accidentSeverity
    accidentDate := anchor?
    cap282WindowDays := winDays
    cap282RequiredForm := reqForm
    cap282ReportingDeadline := repDeadline?
    noticeFiledDate := inp.noticeFiledDate
    cap282ReportingLate := c282Late
    cap282DaysRemaining := c282Rem
    cap282DaysOverdue := c282Ovd
    cap282MaxFineCents := c282Fine
  }

/-! ## General Property Theorems -/

theorem osh_regime_routes_by_cutoff (d : YMD) :
    isPost2023 d = true ↔ d.toKey ≥ cutoff20230428.toKey := by
  simp [isPost2023]

theorem osh_summary_limitation_months_by_regime (d : YMD) :
    summaryLimitationMonths d = if d.toKey ≥ cutoff20230428.toKey then 9 else 6 := by
  rfl

theorem osh_pre2023_indictment_unavailable_and_downgraded (inp : EvalInput)
    (hpre : inp.offenceDate.toKey < cutoff20230428.toKey) :
    (evalCore inp).indictmentAvailable = false ∧
      (evalCore inp).effectiveMode = .summary := by
  have hfalse : isPost2023 inp.offenceDate = false := by
    simp [isPost2023]
    omega
  simp [evalCore, hfalse, indictmentAvailableFor, effectiveModeFor]

theorem osh_indictment_effective_iff_post2023_employer_gd (inp : EvalInput) :
    (evalCore inp).effectiveMode = .indictment ↔
      inp.offenceDate.toKey ≥ cutoff20230428.toKey ∧
        inp.offenceCategory = .employerGeneralDuty ∧
        inp.requestedMode = .indictment := by
  cases hcat : inp.offenceCategory <;> cases hmode : inp.requestedMode <;>
    by_cases hdate : inp.offenceDate.toKey ≥ cutoff20230428.toKey <;>
    simp [evalCore, isPost2023, indictmentAvailableFor, effectiveModeFor, hcat, hmode, hdate]

theorem osh_post2023_employer_gd_indictment_10m_turnover_wilful_24m (inp : EvalInput)
    (hpost : inp.offenceDate.toKey ≥ cutoff20230428.toKey)
    (hcat : inp.offenceCategory = .employerGeneralDuty)
    (hmode : inp.requestedMode = .indictment) :
    (evalCore inp).effectiveMode = .indictment ∧
      (evalCore inp).maxFineCents = 1000000000 ∧
      (evalCore inp).maxImprisonmentMonths = (if inp.wilfulOrReckless then 24 else 0) ∧
      (evalCore inp).turnoverConsiderationRequired = true ∧
      (evalCore inp).summaryTimeBarApplies = false := by
  have htrue : isPost2023 inp.offenceDate = true := by simp [isPost2023, hpost]
  simp [evalCore, htrue, hcat, hmode, indictmentAvailableFor, effectiveModeFor,
    maxFineCentsFor, maxImprisonmentMonthsFor]

theorem osh_post2023_employer_gd_summary_3m (inp : EvalInput)
    (hpost : inp.offenceDate.toKey ≥ cutoff20230428.toKey)
    (hcat : inp.offenceCategory = .employerGeneralDuty)
    (hmode : inp.requestedMode = .summary) :
    (evalCore inp).maxFineCents = 300000000 ∧
      (evalCore inp).maxImprisonmentMonths = (if inp.wilfulOrReckless then 6 else 0) := by
  have htrue : isPost2023 inp.offenceDate = true := by simp [isPost2023, hpost]
  simp [evalCore, htrue, hcat, hmode, maxFineCentsFor, maxImprisonmentMonthsFor]

theorem osh_pre2023_employer_gd_cap59_vs_cap509_distinction (inp : EvalInput)
    (hpre : inp.offenceDate.toKey < cutoff20230428.toKey)
    (hcat : inp.offenceCategory = .employerGeneralDuty) :
    (evalCore inp).maxFineCents =
      (match inp.ordinance with
      | .cap59Fiuo => 50000000
      | .cap509Osho => 20000000) := by
  have hfalse : isPost2023 inp.offenceDate = false := by
    simp [isPost2023]
    omega
  cases hord : inp.ordinance <;> cases hmode : inp.requestedMode <;>
    simp [evalCore, hfalse, hcat, hord, hmode, maxFineCentsFor]

theorem osh_employee_gd_summary_only_and_fine_jump (inp : EvalInput)
    (hcat : inp.offenceCategory = .employeeGeneralDuty) :
    (evalCore inp).indictmentAvailable = false ∧
      (evalCore inp).effectiveMode = .summary ∧
      (evalCore inp).maxFineCents =
        (if inp.offenceDate.toKey ≥ cutoff20230428.toKey then 15000000
         else if inp.ordinance == .cap59Fiuo && !inp.wilfulOrReckless then 2500000
         else 5000000) := by
  by_cases hdate : inp.offenceDate.toKey ≥ cutoff20230428.toKey <;>
    cases hmode : inp.requestedMode <;> cases hord : inp.ordinance <;>
    cases hwil : inp.wilfulOrReckless <;>
    simp [evalCore, isPost2023, hdate, hcat, hmode, hord, hwil, indictmentAvailableFor,
      effectiveModeFor, maxFineCentsFor]

theorem osh_notice_penalties_and_daily_fine_exact (inp : EvalInput)
    (hnotice : inp.offenceCategory = .improvementNotice ∨ inp.offenceCategory = .suspensionNotice) :
    (evalCore inp).maxImprisonmentMonths = 12 ∧
      (evalCore inp).indictmentAvailable = false ∧
      (match inp.offenceCategory with
      | .improvementNotice => (evalCore inp).dailyContinuingFineCents = 0
      | .suspensionNotice =>
        (evalCore inp).dailyContinuingFineCents =
          (if inp.offenceDate.toKey ≥ cutoff20230428.toKey then 10000000 else 5000000)
      | _ => True) := by
  rcases hnotice with hcat | hcat <;>
    by_cases hdate : inp.offenceDate.toKey ≥ cutoff20230428.toKey <;>
    cases hmode : inp.requestedMode <;>
    simp [evalCore, isPost2023, hdate, hcat, hmode, indictmentAvailableFor,
      maxImprisonmentMonthsFor, dailyContinuingFineCentsFor]

theorem osh_post2023_fine_strictly_dominates_pre2023
    (ord : Ordinance) (cat : OffenceCategory) (req : ProsecutionMode) (wilful : Bool) :
    maxFineCentsFor ord cat req wilful true > maxFineCentsFor ord cat req wilful false := by
  cases ord <;> cases cat <;> cases req <;> cases wilful <;> decide

theorem osh_continuing_fine_total_exact (inp : EvalInput) :
    (evalCore inp).totalMaxFineCents =
      (evalCore inp).maxFineCents + (evalCore inp).dailyContinuingFineCents * inp.continuingBreachDays := by
  simp [evalCore]

theorem osh_prosecution_time_barred_iff (inp : EvalInput) :
    (evalCore inp).prosecutionTimeBarred =
      (match inp.prosecutionCommencedDate with
      | some p =>
        (evalCore inp).summaryTimeBarApplies &&
          decide (p.toKey > (evalCore inp).summaryProsecutionDeadline.toKey)
      | none => false) := by
  cases hp : inp.prosecutionCommencedDate with
  | none => simp [evalCore, hp]
  | some p =>
    simp only [evalCore, hp]
    split
    · simp_all
    · split <;> simp_all

theorem osh_prosecution_days_exact_when_not_barred (inp : EvalInput) (p : YMD)
    (hp : inp.prosecutionCommencedDate = some p)
    (hsum : (evalCore inp).summaryTimeBarApplies = true)
    (hnb : (evalCore inp).prosecutionTimeBarred = false) :
    (evalCore inp).daysRemainingToProsecute =
      toDayNum (evalCore inp).summaryProsecutionDeadline - toDayNum p ∧
      (evalCore inp).daysOverdueToProsecute = 0 := by
  have heff : effectiveModeFor (isPost2023 inp.offenceDate) inp.offenceCategory inp.requestedMode = .summary := by
    simp [evalCore] at hsum
    exact hsum
  have hle : ¬ (p.toKey > (addMonths inp.offenceDate (summaryLimitationMonths inp.offenceDate)).toKey) := by
    intro hgt
    simp [evalCore, hp, heff, hgt] at hnb
  simp [evalCore, hp, heff, hle]

theorem osh_cap282_reporting_window_exact (sev : AccidentSeverity) :
    cap282WindowDays sev =
      match sev with
      | .none => 0
      | .fatal => 7
      | .nonFatalLe3Days => 14
      | .nonFatalGt3Days => 14 := by
  cases sev <;> rfl

theorem osh_cap282_late_penalty_level5_iff (inp : EvalInput) :
    (evalCore inp).cap282MaxFineCents = if inp.accidentSeverity == .none then 0 else 5000000 := by
  cases hsev : inp.accidentSeverity <;> simp [evalCore, hsev, cap282MaxFineCents]

/-! ## Strict CLI Parsing & JSON Serialization -/

private def isAsciiDigit (c : Char) : Bool :=
  c ≥ '0' && c ≤ '9'

private def parseNatBounded (field : String) (s : String) (lo hi : Nat) : Except String Nat := do
  if s.isEmpty || !(s.toList.all isAsciiDigit) then
    throw s!"{field} must be a non-negative ASCII integer without whitespace."
  if s.length > 1 && s.startsWith "0" then
    throw s!"{field} must not have leading zeros."
  match s.toNat? with
  | some n =>
    if n < lo || n > hi then
      throw s!"{field} must be between {lo} and {hi}."
    return n
  | none => throw s!"{field} could not be parsed as integer."

private def parseBoolStrict (field : String) (s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{field} must be 'true' or 'false'."

private def parseIsoStrict (field : String) (s : String) : Except String YMD := do
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length != 4 || mStr.length != 2 || dStr.length != 2 then
      throw s!"{field} must use strict YYYY-MM-DD."
    if !(yStr.toList.all isAsciiDigit) || !(mStr.toList.all isAsciiDigit) || !(dStr.toList.all isAsciiDigit) then
      throw s!"{field} must contain digits only."
    match yStr.toNat?, mStr.toNat?, dStr.toNat? with
    | some y, some m, some d =>
      let maxDay := daysInMonth y m
      if y < 1900 || y > 2100 || m < 1 || m > 12 || d < 1 || d > maxDay then
        throw s!"{field} is not a valid date in 1900..2100."
      let res : YMD := { year := y, month := m, day := d }
      if res.toISO != s then
        throw s!"{field} must be canonical YYYY-MM-DD."
      return res
    | _, _, _ => throw s!"{field} could not be parsed."
  | _ => throw s!"{field} must use strict YYYY-MM-DD."

private def parseOptIsoStrict (field : String) (s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none else (parseIsoStrict field s).map some

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

def resultToJson (r : EvalResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("regime_applied", jStr r.regimeApplied),
    ("ordinance", jStr r.ordinance.toSlug),
    ("offence_category", jStr r.offenceCategory.toSlug),
    ("statutory_citation", jStr r.statutoryCitation),
    ("offence_date", jStr r.offenceDate.toISO),
    ("requested_mode", jStr r.requestedMode.toSlug),
    ("effective_mode", jStr r.effectiveMode.toSlug),
    ("indictment_available", jBool r.indictmentAvailable),
    ("indictment_downgraded", jBool r.indictmentDowngraded),
    ("wilful_or_reckless", jBool r.wilfulOrReckless),
    ("max_fine_cents", jNat r.maxFineCents),
    ("max_imprisonment_months", jNat r.maxImprisonmentMonths),
    ("daily_continuing_fine_cents", jNat r.dailyContinuingFineCents),
    ("continuing_breach_days", jNat r.continuingBreachDays),
    ("continuing_fine_accrued_cents", jNat r.continuingFineAccruedCents),
    ("total_max_fine_cents", jNat r.totalMaxFineCents),
    ("turnover_consideration_required", jBool r.turnoverConsiderationRequired),
    ("summary_limitation_months", jNat r.summaryLimitationMonths),
    ("summary_prosecution_deadline", jStr r.summaryProsecutionDeadline.toISO),
    ("summary_time_bar_applies", jBool r.summaryTimeBarApplies),
    ("prosecution_commenced_date", jOptYmd r.prosecutionCommencedDate),
    ("prosecution_time_barred", jBool r.prosecutionTimeBarred),
    ("days_remaining_to_prosecute", jNat r.daysRemainingToProsecute),
    ("days_overdue_to_prosecute", jNat r.daysOverdueToProsecute),
    ("accident_severity", jStr r.accidentSeverity.toSlug),
    ("accident_date", jOptYmd r.accidentDate),
    ("cap282_window_days", jNat r.cap282WindowDays),
    ("cap282_required_form", jOptStr r.cap282RequiredForm),
    ("cap282_reporting_deadline", jOptYmd r.cap282ReportingDeadline),
    ("notice_filed_date", jOptYmd r.noticeFiledDate),
    ("cap282_reporting_late", jBool r.cap282ReportingLate),
    ("cap282_days_remaining", jNat r.cap282DaysRemaining),
    ("cap282_days_overdue", jNat r.cap282DaysOverdue),
    ("cap282_max_fine_cents", jNat r.cap282MaxFineCents),
    ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
    ("lean_theorems", jArr (cap59OshLeanTheorems.map jStr))
  ]

def evalCap59OshCli (args : List String) : Except String String :=
  match args with
  | [ordStr, catStr, offDateStr, modeStr, wilfulStr, contDaysStr, prosDateStr, sevStr, accDateStr, filedDateStr] => do
    let ord ← match parseOrdinance ordStr with
      | some o => .ok o
      | none => .error s!"Invalid ordinance: {ordStr}"
    let cat ← match parseOffenceCategory catStr with
      | some c => .ok c
      | none => .error s!"Invalid offence_category: {catStr}"
    let offDate ← parseIsoStrict "offence_date" offDateStr
    let mode ← match parseProsecutionMode modeStr with
      | some m => .ok m
      | none => .error s!"Invalid prosecution_mode: {modeStr}"
    let wilful ← parseBoolStrict "wilful_or_reckless" wilfulStr
    let contDays ← parseNatBounded "continuing_breach_days" contDaysStr 0 maxContinuingBreachDays
    let prosDate? ← parseOptIsoStrict "prosecution_commenced_date" prosDateStr
    let sev ← match parseAccidentSeverity sevStr with
      | some s => .ok s
      | none => .error s!"Invalid accident_severity: {sevStr}"
    let accDate? ← parseOptIsoStrict "accident_date" accDateStr
    let filedDate? ← parseOptIsoStrict "notice_filed_date" filedDateStr
    match prosDate? with
    | some p =>
      if p.toKey < offDate.toKey then
        throw "prosecution_commenced_date cannot precede offence_date."
    | none => pure ()
    if sev == .none then
      if accDate?.isSome then
        throw "accident_date requires accident_severity other than 'none'."
      if filedDate?.isSome then
        throw "notice_filed_date requires accident_severity other than 'none'."
    else
      let anchor := accDate?.getD offDate
      match filedDate? with
      | some nf =>
        if nf.toKey < anchor.toKey then
          throw "notice_filed_date cannot precede accident_date (or offence_date when omitted)."
      | none => pure ()
    let r := evalCore {
      ordinance := ord
      offenceCategory := cat
      offenceDate := offDate
      requestedMode := mode
      wilfulOrReckless := wilful
      continuingBreachDays := contDays
      prosecutionCommencedDate := prosDate?
      accidentSeverity := sev
      accidentDate := accDate?
      noticeFiledDate := filedDate?
    }
    return resultToJson r
  | _ =>
    .error "Usage: hk-rules cap59-osh-penalties <ordinance> <offence_category> <offence_date> <prosecution_mode> <wilful_or_reckless> <continuing_breach_days> <prosecution_commenced_date|-> <accident_severity> <accident_date|-> <notice_filed_date|->"

private def runCap59OshCli (args : List String) : IO UInt32 := do
  match evalCap59OshCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap59-osh-penalties", runCap59OshCli)
]

end HKRules.Rules.Cap59.OshPenalties2023
