/-
  HKRules.Rules.Cap622.DirectorsDisqualificationBooks
  Clean-room formalization of:
  - Companies (Winding Up and Miscellaneous Provisions) Ordinance (Cap. 32) Part IVA:
    * s. 168E(3): indictable offence — CFI 15y (180m), District Court 10y (120m), Magistrate 5y (60m)
    * s. 168F(1)-(2): persistent default — 3+ defaults in 5-year lookback, max 5y (60m)
    * s. 168G: fraud in winding up — max 15y (180m)
    * s. 168H(2): unfit directors of insolvent companies — min 1y (12m), max 15y (180m)
    * s. 168I(2)(a): s. 168H application deadline — 4y from winding-up commencement unless court leave
    * s. 168J: after investigation — max 15y (180m)
    * s. 168L: fraudulent trading (s. 275) — max 15y (180m)
    * s. 168M & Sch. 12: contravention — indictment level 6 (HK$100,000) + 24m / summary level 4 (HK$25,000) + 6m
    * s. 168O: personal liability for relevant company debts while disqualified without leave
  - Companies Ordinance (Cap. 622) Part 9 (commenced 2014-03-03):
    * s. 373(5)-(7): keeping proper accounting records
    * s. 374(2), (4)-(6): overseas location & 6-month return interval
    * s. 377(2)-(5): 7-year preservation after FY end, HK$300,000 fine & 12m wilful imprisonment ceiling

  Exact integer arithmetic; pure Lean 4.36.0 formalization with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap622.DirectorsDisqualificationBooks

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum)

def dqbRuleId : String :=
  "companies.cap622.directors_disqualification_books"

def dqbVerificationTier : String :=
  "tier3_lean4_proved"

def commencementCutoff : YMD := { year := 2014, month := 3, day := 3 }

def s168eCfiMaxMonths : Nat := 180
def s168eDcMaxMonths : Nat := 120
def s168eMagistrateMaxMonths : Nat := 60
def s168fMaxMonths : Nat := 60
def s168fLookbackYears : Nat := 5
def s168fDefaultTriggerCount : Nat := 3
def s168gMaxMonths : Nat := 180
def s168hMinMonths : Nat := 12
def s168hMaxMonths : Nat := 180
def s168iApplicationLimitYears : Nat := 4
def s168jMaxMonths : Nat := 180
def s168lMaxMonths : Nat := 180

def indictmentLevel6FineCents : Nat := 10000000
def indictmentMaxImprMonths : Nat := 24
def summaryLevel4FineCents : Nat := 2500000
def summaryMaxImprMonths : Nat := 6

def s374OverseasMaxReturnMonths : Nat := 6
def s377RetentionYears : Nat := 7
def accountingMaxFineCents : Nat := 30000000
def accountingWilfulImprMonths : Nat := 12
def accountingNonWilfulImprMonths : Nat := 0

def maxPeriodMonthsBound : Nat := 360
def maxDefaultDatesBound : Nat := 50
def maxDebtsCentsBound : Nat := 100000000000000
def maxReturnMonthsBound : Nat := 120

def dqbLeanTheorems : List String := [
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168e_court_tier_ceiling_order",
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168h_minimum_one_year_and_bounds",
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168i_four_year_application_gate",
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168f_persistent_default_threshold_and_monotone",
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168f_window_count_conservation",
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168m_contravention_penalty_hierarchy",
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s374_overseas_six_month_boundary",
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s377_retention_shortfall_zero_iff_after_end",
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.accounting_penalty_wilful_blocks_defence",
  "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.accounting_penalty_non_wilful_defence_clears"
]

inductive Mode where
  | disqualificationCeiling
  | persistentDefaultTrigger
  | dqContraventionPenalty
  | accountingRecords
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .disqualificationCeiling => "disqualification_ceiling"
  | .persistentDefaultTrigger => "persistent_default_trigger"
  | .dqContraventionPenalty => "dq_contravention_penalty"
  | .accountingRecords => "accounting_records"

def parseMode (s : String) : Option Mode :=
  match s with
  | "disqualification_ceiling" => some .disqualificationCeiling
  | "persistent_default_trigger" => some .persistentDefaultTrigger
  | "dq_contravention_penalty" => some .dqContraventionPenalty
  | "accounting_records" => some .accountingRecords
  | _ => none

inductive DqGround where
  | s168eIndictable
  | s168fPersistent
  | s168gFraudWindingUp
  | s168hUnfitInsolvent
  | s168jInvestigation
  | s168lFraudulentTrading
  deriving Repr, DecidableEq

def DqGround.toSlug : DqGround → String
  | .s168eIndictable => "s168e_indictable_offence"
  | .s168fPersistent => "s168f_persistent_default"
  | .s168gFraudWindingUp => "s168g_fraud_winding_up"
  | .s168hUnfitInsolvent => "s168h_unfit_insolvent"
  | .s168jInvestigation => "s168j_investigation"
  | .s168lFraudulentTrading => "s168l_fraudulent_trading"

def parseDqGround (s : String) : Option DqGround :=
  match s with
  | "s168e_indictable_offence" => some .s168eIndictable
  | "s168f_persistent_default" => some .s168fPersistent
  | "s168g_fraud_winding_up" => some .s168gFraudWindingUp
  | "s168h_unfit_insolvent" => some .s168hUnfitInsolvent
  | "s168j_investigation" => some .s168jInvestigation
  | "s168l_fraudulent_trading" => some .s168lFraudulentTrading
  | _ => none

inductive CourtTier where
  | courtOfFirstInstance
  | districtCourt
  | magistrate
  deriving Repr, DecidableEq

def CourtTier.toSlug : CourtTier → String
  | .courtOfFirstInstance => "court_of_first_instance"
  | .districtCourt => "district_court"
  | .magistrate => "magistrate"

def parseCourtTier (s : String) : Option CourtTier :=
  match s with
  | "court_of_first_instance" => some .courtOfFirstInstance
  | "district_court" => some .districtCourt
  | "magistrate" => some .magistrate
  | _ => none

inductive ProsecutionMode where
  | indictment
  | summary
  deriving Repr, DecidableEq

def ProsecutionMode.toSlug : ProsecutionMode → String
  | .indictment => "indictment"
  | .summary => "summary"

def parseProsecutionMode (s : String) : Option ProsecutionMode :=
  match s with
  | "indictment" => some .indictment
  | "summary" => some .summary
  | _ => none

inductive RecordsObligation where
  | s373Keep
  | s374LocationOverseas
  | s377Preservation7y
  deriving Repr, DecidableEq

def RecordsObligation.toSlug : RecordsObligation → String
  | .s373Keep => "s373_keep_records"
  | .s374LocationOverseas => "s374_location_overseas"
  | .s377Preservation7y => "s377_preservation_7y"

def parseRecordsObligation (s : String) : Option RecordsObligation :=
  match s with
  | "s373_keep_records" => some .s373Keep
  | "s374_location_overseas" => some .s374LocationOverseas
  | "s377_preservation_7y" => some .s377Preservation7y
  | _ => none

/-- Add `deltaYears` to `d`, clamping Feb 29 to Feb 28 in non-leap years. -/
def addYearsClamped (d : YMD) (deltaYears : Nat) : YMD :=
  let y := d.year + deltaYears
  let maxDay := daysInMonth y d.month
  { year := y, month := d.month, day := Nat.min d.day maxDay }

/-- Subtract `deltaYears` from `d`, clamping Feb 29 to Feb 28 in non-leap years. -/
def subYearsClamped (d : YMD) (deltaYears : Nat) : YMD :=
  let y := d.year - deltaYears
  let maxDay := daysInMonth y d.month
  { year := y, month := d.month, day := Nat.min d.day maxDay }

/-- Minimum and maximum disqualification months for a given ground and court tier. -/
def dqBoundsMonths (ground : DqGround) (tier : CourtTier) : Nat × Nat :=
  match ground with
  | .s168eIndictable =>
    match tier with
    | .courtOfFirstInstance => (0, s168eCfiMaxMonths)
    | .districtCourt => (0, s168eDcMaxMonths)
    | .magistrate => (0, s168eMagistrateMaxMonths)
  | .s168fPersistent => (0, s168fMaxMonths)
  | .s168gFraudWindingUp => (0, s168gMaxMonths)
  | .s168hUnfitInsolvent => (s168hMinMonths, s168hMaxMonths)
  | .s168jInvestigation => (0, s168jMaxMonths)
  | .s168lFraudulentTrading => (0, s168lMaxMonths)

def dqCitation (ground : DqGround) (tier : CourtTier) : String :=
  match ground with
  | .s168eIndictable =>
    match tier with
    | .courtOfFirstInstance => "Cap. 32 s. 168E(3)(a)"
    | .districtCourt => "Cap. 32 s. 168E(3)(b)"
    | .magistrate => "Cap. 32 s. 168E(3)(c)"
  | .s168fPersistent => "Cap. 32 s. 168F"
  | .s168gFraudWindingUp => "Cap. 32 s. 168G"
  | .s168hUnfitInsolvent => "Cap. 32 ss. 168H(2), 168I(2)(a), 168K & Sch. 15"
  | .s168jInvestigation => "Cap. 32 s. 168J"
  | .s168lFraudulentTrading => "Cap. 32 s. 168L"

def checkPeriodRange (minM maxM proposed : Nat) : Bool × Bool × Bool :=
  let below := decide (proposed < minM)
  let exceeds := decide (proposed > maxM)
  let within := (!below) && (!exceeds)
  (within, below, exceeds)

/-- Cap. 32 s. 168I(2)(a) 4-year application window "beginning ... with the day" (inclusive of start day). -/
def s168iDeadlineDate (wuDate : YMD) : YMD :=
  fromDayNum (toDayNum (addYearsClamped wuDate s168iApplicationLimitYears) - 1)

def evalS168iApplication (wuDate appDate : YMD) (leaveGranted : Bool) : YMD × Bool × Bool :=
  let deadline := s168iDeadlineDate wuDate
  let withinTime := decide (appDate.toKey ≤ deadline.toKey)
  let mayProceed := withinTime || leaveGranted
  (deadline, withinTime, mayProceed)

/-- Cap. 32 s. 168F(2) persistent default trigger: 3 or more defaults within 5-year lookback. -/
def isPersistentDefaultTriggered (withinCount : Nat) : Bool :=
  decide (withinCount ≥ s168fDefaultTriggerCount)

/-- Cap. 32 s. 168F(2) 5-year lookback start (inclusive of `govDate`: day after 5y prior anniversary). -/
def s168fLookbackStart (govDate : YMD) : YMD :=
  fromDayNum (toDayNum (subYearsClamped govDate s168fLookbackYears) + 1)

def countDefaultsWithinWindow (govDate : YMD) (dates : List YMD) : Nat × Nat :=
  let startKey := (s168fLookbackStart govDate).toKey
  let endKey := govDate.toKey
  dates.foldl
    (fun (acc : Nat × Nat) d =>
      let k := d.toKey
      if startKey ≤ k && k ≤ endKey then (acc.1 + 1, acc.2) else (acc.1, acc.2 + 1))
    (0, 0)

/-- Cap. 32 s. 168M & Sch. 12 contravention ceiling + s. 168O personal liability. -/
def evalContraventionPenalty (pm : ProsecutionMode) (actingWithoutLeave : Bool) (debts : Nat) :
    Nat × Nat × Nat × Nat × Nat :=
  let (statFine, statImpr) :=
    match pm with
    | .indictment => (indictmentLevel6FineCents, indictmentMaxImprMonths)
    | .summary => (summaryLevel4FineCents, summaryMaxImprMonths)
  let maxFine := if actingWithoutLeave then statFine else 0
  let maxImpr := if actingWithoutLeave then statImpr else 0
  let personalDebt := if actingWithoutLeave then debts else 0
  (statFine, statImpr, maxFine, maxImpr, personalDebt)

/-- Cap. 622 s. 374(2) overseas location rule: returns must be sent at intervals <= 6 months. -/
def isOverseasReturnCompliant (monthsBetween : Nat) : Bool :=
  decide (monthsBetween ≤ s374OverseasMaxReturnMonths)

/-- Cap. 622 s. 377(2) exact retention shortfall in days relative to earliest lawful disposal date. -/
def retentionShortfallDays (fyEnd disposal : YMD) : Nat :=
  let retEnd := addYearsClamped fyEnd s377RetentionYears
  let earliestDisposal := toDayNum retEnd + 1
  let dispDay := toDayNum disposal
  if dispDay ≥ earliestDisposal then 0 else earliestDisposal - dispDay

/-- Cap. 622 ss. 373/374/377 offence & statutory defence resolution.
    Returns `(defAvail, defApplied, offence, maxFine, maxImpr)`. -/
def evalAccountingPenalty (compliant wilful defenceOpt : Bool) : Bool × Bool × Bool × Nat × Nat :=
  if compliant then
    (false, false, false, 0, 0)
  else if wilful then
    (false, false, true, accountingMaxFineCents, accountingWilfulImprMonths)
  else
    let offence := !defenceOpt
    let maxFine := if defenceOpt then 0 else accountingMaxFineCents
    (true, defenceOpt, offence, maxFine, accountingNonWilfulImprMonths)

/-! ## Universal `general_property` Theorems (Lean 4.36.0) -/

theorem s168e_court_tier_ceiling_order :
    (dqBoundsMonths .s168eIndictable .magistrate).2 = 60 ∧
    (dqBoundsMonths .s168eIndictable .districtCourt).2 = 120 ∧
    (dqBoundsMonths .s168eIndictable .courtOfFirstInstance).2 = 180 ∧
    (dqBoundsMonths .s168eIndictable .magistrate).2 < (dqBoundsMonths .s168eIndictable .districtCourt).2 ∧
    (dqBoundsMonths .s168eIndictable .districtCourt).2 < (dqBoundsMonths .s168eIndictable .courtOfFirstInstance).2 := by
  decide

theorem s168h_minimum_one_year_and_bounds (tier : CourtTier) (proposed : Nat) :
    dqBoundsMonths .s168hUnfitInsolvent tier = (12, 180) ∧
    ((checkPeriodRange (dqBoundsMonths .s168hUnfitInsolvent tier).1
                       (dqBoundsMonths .s168hUnfitInsolvent tier).2 proposed).1 = true
      ↔ (12 ≤ proposed ∧ proposed ≤ 180)) := by
  refine ⟨rfl, ?_⟩
  by_cases h1 : proposed < 12 <;> by_cases h2 : proposed > 180 <;>
    simp [dqBoundsMonths, checkPeriodRange, s168hMinMonths, s168hMaxMonths, h1, h2] <;>
    omega

theorem s168i_four_year_application_gate (wuDate appDate : YMD) (leave : Bool) :
    (evalS168iApplication wuDate appDate leave).1 = s168iDeadlineDate wuDate ∧
    (evalS168iApplication wuDate appDate leave).2.1 = decide (appDate.toKey ≤ (s168iDeadlineDate wuDate).toKey) ∧
    ((evalS168iApplication wuDate appDate leave).2.2 = true ↔
      (evalS168iApplication wuDate appDate leave).2.1 = true ∨ leave = true) := by
  refine ⟨rfl, rfl, ?_⟩
  cases leave <;> simp [evalS168iApplication]

theorem s168f_persistent_default_threshold_and_monotone (c1 c2 : Nat) (h : c1 ≤ c2) :
    (isPersistentDefaultTriggered c1 = true ↔ c1 ≥ 3) ∧
    (isPersistentDefaultTriggered c1 = true → isPersistentDefaultTriggered c2 = true) ∧
    isPersistentDefaultTriggered 2 = false ∧
    isPersistentDefaultTriggered 3 = true ∧
    (dqBoundsMonths .s168fPersistent .magistrate).2 = 60 := by
  refine ⟨?_, ?_, by decide, by decide, rfl⟩
  · simp [isPersistentDefaultTriggered, s168fDefaultTriggerCount]
  · simp [isPersistentDefaultTriggered, s168fDefaultTriggerCount]
    omega

private theorem countDefaults_fold_conservation (startKey endKey : Nat) (dates : List YMD) (acc : Nat × Nat) :
    (dates.foldl (fun (a : Nat × Nat) d =>
      if startKey ≤ d.toKey && d.toKey ≤ endKey then (a.1 + 1, a.2) else (a.1, a.2 + 1)) acc).1 +
    (dates.foldl (fun (a : Nat × Nat) d =>
      if startKey ≤ d.toKey && d.toKey ≤ endKey then (a.1 + 1, a.2) else (a.1, a.2 + 1)) acc).2 =
    acc.1 + acc.2 + dates.length := by
  induction dates generalizing acc with
  | nil => simp
  | cons d ds ih =>
    simp only [List.foldl_cons, List.length_cons]
    split
    · rw [ih]; omega
    · rw [ih]; omega

theorem s168f_window_count_conservation (govDate : YMD) (dates : List YMD) :
    (countDefaultsWithinWindow govDate dates).1 + (countDefaultsWithinWindow govDate dates).2 = dates.length := by
  have h := countDefaults_fold_conservation (s168fLookbackStart govDate).toKey govDate.toKey dates (0, 0)
  simpa [countDefaultsWithinWindow] using h

theorem s168m_contravention_penalty_hierarchy (debts : Nat) :
    let indT := evalContraventionPenalty .indictment true debts
    let sumT := evalContraventionPenalty .summary true debts
    let indF := evalContraventionPenalty .indictment false debts
    let sumF := evalContraventionPenalty .summary false debts
    indT.2.2.1 > sumT.2.2.1 ∧
    indT.2.2.2.1 > sumT.2.2.2.1 ∧
    indT.2.2.2.2 = debts ∧
    sumT.2.2.2.2 = debts ∧
    indF.2.2.1 = 0 ∧ indF.2.2.2.1 = 0 ∧ indF.2.2.2.2 = 0 ∧
    sumF.2.2.1 = 0 ∧ sumF.2.2.2.1 = 0 ∧ sumF.2.2.2.2 = 0 := by
  simp [evalContraventionPenalty, indictmentLevel6FineCents, summaryLevel4FineCents,
        indictmentMaxImprMonths, summaryMaxImprMonths]

theorem s374_overseas_six_month_boundary (m1 m2 : Nat) (h : m1 ≤ m2) :
    (isOverseasReturnCompliant m1 = true ↔ m1 ≤ 6) ∧
    (isOverseasReturnCompliant m2 = true → isOverseasReturnCompliant m1 = true) ∧
    isOverseasReturnCompliant 6 = true ∧
    isOverseasReturnCompliant 7 = false := by
  refine ⟨?_, ?_, by decide, by decide⟩
  · unfold isOverseasReturnCompliant s374OverseasMaxReturnMonths
    exact decide_eq_true_iff
  · intro h2
    unfold isOverseasReturnCompliant s374OverseasMaxReturnMonths at h2 ⊢
    exact decide_eq_true_iff.mpr (Nat.le_trans h (decide_eq_true_iff.mp h2))

theorem s377_retention_shortfall_zero_iff_after_end (fyEnd disposal : YMD) :
    retentionShortfallDays fyEnd disposal = 0 ↔
      toDayNum (addYearsClamped fyEnd 7) < toDayNum disposal := by
  simp [retentionShortfallDays, s377RetentionYears]
  omega

theorem accounting_penalty_wilful_blocks_defence (defenceOpt : Bool) :
    evalAccountingPenalty true true defenceOpt = (false, false, false, 0, 0) ∧
    evalAccountingPenalty true false defenceOpt = (false, false, false, 0, 0) ∧
    evalAccountingPenalty false true defenceOpt = (false, false, true, 30000000, 12) := by
  simp [evalAccountingPenalty, accountingMaxFineCents, accountingWilfulImprMonths]

theorem accounting_penalty_non_wilful_defence_clears :
    evalAccountingPenalty false false false = (true, false, true, 30000000, 0) ∧
    evalAccountingPenalty false false true = (true, true, false, 0, 0) := by
  simp [evalAccountingPenalty, accountingMaxFineCents, accountingNonWilfulImprMonths]

/-! ## Strict CLI Input Parsing (No Whitespace, No Leading Zeros) -/

private def isAsciiDigit (c : Char) : Bool :=
  c.val.toNat ≥ 48 && c.val.toNat ≤ 57

private def allAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all isAsciiDigit

private def parseStrictNat (s : String) : Option Nat :=
  if !allAsciiDigits s then none
  else if s.length > 1 && s.startsWith "0" then none
  else String.toNat? s

private def parseISOStrict (s : String) : Option YMD :=
  if s.length != 10 then none
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         allAsciiDigits yStr && allAsciiDigits mStr && allAsciiDigits dStr then
        match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
        | some y, some m, some d =>
          let maxDay := daysInMonth y m
          if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
            some { year := y, month := m, day := d }
          else none
        | _, _, _ => none
      else none
    | _ => none

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{field} must be 'true' or 'false'"

private def parseIsoReq (field s : String) : Except String YMD :=
  match parseISOStrict s with
  | some d => .ok d
  | none => .error s!"{field} must be a valid canonical YYYY-MM-DD date"

private def parseIsoOpt (field s : String) : Except String (Option YMD) :=
  if s == "" then .ok none
  else match parseISOStrict s with
    | some d => .ok (some d)
    | none => .error s!"{field} must be a valid canonical YYYY-MM-DD date or empty"

private def parseNatOpt (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "" then .ok none
  else match parseStrictNat s with
    | some n => if lo ≤ n && n ≤ hi then .ok (some n) else .error s!"{field} out of range"
    | none => .error s!"{field} must be a strict non-negative integer"

private def parseBoolOpt (field s : String) : Except String (Option Bool) :=
  if s == "" then .ok none
  else match s with
    | "true" => .ok (some true)
    | "false" => .ok (some false)
    | _ => .error s!"{field} must be 'true', 'false', or empty"

private def parseDateList (s : String) : Except String (List YMD) :=
  if s == "" then .ok []
  else
    let parts := s.splitOn ","
    if parts.length > MAX_LEN_DEFAULT then
      .error "default_dates exceeds maximum of 50 entries"
    else
      parts.foldlM
        (fun acc item =>
          match parseISOStrict item with
          | some d => .ok (acc ++ [d])
          | none => .error s!"Invalid date in default_dates: {item}")
        []
where
  MAX_LEN_DEFAULT : Nat := maxDefaultDatesBound

/-! ## Deterministic JSON Rendering -/

private def jOptStr (o : Option String) : String :=
  match o with
  | some s => jStr s
  | none => "null"

private def jOptNat (o : Option Nat) : String :=
  match o with
  | some n => jNat n
  | none => "null"

private def jOptBool (o : Option Bool) : String :=
  match o with
  | some b => jBool b
  | none => "null"

private structure Receipt where
  mode : Mode
  regimeApplied : String
  governingDate : YMD
  statutoryCitation : String
  disqualificationGround : Option String := none
  courtTier : Option String := none
  minPeriodMonths : Option Nat := none
  maxPeriodMonths : Option Nat := none
  maxPeriodYears : Option Nat := none
  proposedPeriodMonths : Option Nat := none
  periodWithinRange : Option Bool := none
  periodBelowMin : Option Bool := none
  periodExceedsCeiling : Option Bool := none
  windingUpDate : Option String := none
  appDeadlineDate : Option String := none
  appDate : Option String := none
  appWithinTime : Option Bool := none
  courtLeaveGranted : Option Bool := none
  appMayProceed : Option Bool := none
  lookbackYears : Option Nat := none
  lookbackStartDate : Option String := none
  defaultTriggerThreshold : Option Nat := none
  defaultsWithinWindow : Option Nat := none
  defaultsOutsideWindow : Option Nat := none
  persistentDefaultTriggered : Option Bool := none
  prosecutionMode : Option String := none
  actingWithoutLeave : Option Bool := none
  relevantDebtsCents : Option Nat := none
  personalLiabilityTriggered : Option Bool := none
  personalDebtLiabilityCents : Option Nat := none
  recordsObligation : Option String := none
  fyEndDate : Option String := none
  retentionYears : Option Nat := none
  retentionEndDate : Option String := none
  earliestDisposalDate : Option String := none
  disposalDate : Option String := none
  retentionShortfallDays? : Option Nat := none
  monthsBetweenHkReturns : Option Nat := none
  maxReturnIntervalMonths : Option Nat := none
  obligationCompliant : Option Bool := none
  wilfulDefault : Option Bool := none
  statutoryDefenceAvailable : Option Bool := none
  statutoryDefenceApplied : Option Bool := none
  offenceCommitted : Option Bool := none
  statutoryMaxFineCents : Option Nat := none
  statutoryMaxImprMonths : Option Nat := none
  maxFineCents : Option Nat := none
  maxImprMonths : Option Nat := none

private def renderReceiptJson (r : Receipt) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr dqbRuleId),
    ("verification_tier", jStr dqbVerificationTier),
    ("regime_applied", jStr r.regimeApplied),
    ("mode", jStr r.mode.toSlug),
    ("governing_date", jStr r.governingDate.toISO),
    ("statutory_citation", jStr r.statutoryCitation),
    ("disqualification_ground", jOptStr r.disqualificationGround),
    ("court_tier", jOptStr r.courtTier),
    ("min_period_months", jOptNat r.minPeriodMonths),
    ("max_period_months", jOptNat r.maxPeriodMonths),
    ("max_period_years", jOptNat r.maxPeriodYears),
    ("proposed_period_months", jOptNat r.proposedPeriodMonths),
    ("period_within_statutory_range", jOptBool r.periodWithinRange),
    ("period_below_minimum", jOptBool r.periodBelowMin),
    ("period_exceeds_ceiling", jOptBool r.periodExceedsCeiling),
    ("winding_up_commencement_date", jOptStr r.windingUpDate),
    ("application_deadline_date", jOptStr r.appDeadlineDate),
    ("application_date", jOptStr r.appDate),
    ("application_within_time", jOptBool r.appWithinTime),
    ("court_leave_granted", jOptBool r.courtLeaveGranted),
    ("application_may_proceed", jOptBool r.appMayProceed),
    ("lookback_window_years", jOptNat r.lookbackYears),
    ("lookback_start_date", jOptStr r.lookbackStartDate),
    ("default_trigger_threshold", jOptNat r.defaultTriggerThreshold),
    ("defaults_within_window", jOptNat r.defaultsWithinWindow),
    ("defaults_outside_window", jOptNat r.defaultsOutsideWindow),
    ("persistent_default_triggered", jOptBool r.persistentDefaultTriggered),
    ("prosecution_mode", jOptStr r.prosecutionMode),
    ("acting_without_leave", jOptBool r.actingWithoutLeave),
    ("relevant_debts_cents", jOptNat r.relevantDebtsCents),
    ("personal_liability_triggered", jOptBool r.personalLiabilityTriggered),
    ("personal_debt_liability_cents", jOptNat r.personalDebtLiabilityCents),
    ("records_obligation", jOptStr r.recordsObligation),
    ("fy_end_date", jOptStr r.fyEndDate),
    ("retention_years", jOptNat r.retentionYears),
    ("retention_end_date", jOptStr r.retentionEndDate),
    ("earliest_lawful_disposal_date", jOptStr r.earliestDisposalDate),
    ("disposal_date", jOptStr r.disposalDate),
    ("retention_shortfall_days", jOptNat r.retentionShortfallDays?),
    ("months_between_hk_returns", jOptNat r.monthsBetweenHkReturns),
    ("max_return_interval_months", jOptNat r.maxReturnIntervalMonths),
    ("obligation_compliant", jOptBool r.obligationCompliant),
    ("wilful_default", jOptBool r.wilfulDefault),
    ("statutory_defence_available", jOptBool r.statutoryDefenceAvailable),
    ("statutory_defence_applied", jOptBool r.statutoryDefenceApplied),
    ("offence_committed", jOptBool r.offenceCommitted),
    ("statutory_max_fine_cents", jOptNat r.statutoryMaxFineCents),
    ("statutory_max_imprisonment_months", jOptNat r.statutoryMaxImprMonths),
    ("max_fine_cents", jOptNat r.maxFineCents),
    ("max_imprisonment_months", jOptNat r.maxImprMonths),
    ("lean_theorems", jArr (dqbLeanTheorems.map jStr))
  ]

/-! ## CLI Entrypoint (19 positional args after subcommand) -/

def runDqbCli (args : List String) : IO UInt32 := do
  if h19 : args.length = 19 then
    let arr := args.toArray
    have hArr : arr.size = 19 := by simp [arr, h19]
    let modeStr := arr[0]'(by omega)
    let govStr := arr[1]'(by omega)
    let groundStr := arr[2]'(by omega)
    let courtStr := arr[3]'(by omega)
    let proposedStr := arr[4]'(by omega)
    let wuStr := arr[5]'(by omega)
    let appStr := arr[6]'(by omega)
    let leaveStr := arr[7]'(by omega)
    let defaultDatesStr := arr[8]'(by omega)
    let prosStr := arr[9]'(by omega)
    let withoutLeaveStr := arr[10]'(by omega)
    let debtsStr := arr[11]'(by omega)
    let obligStr := arr[12]'(by omega)
    let fyEndStr := arr[13]'(by omega)
    let dispStr := arr[14]'(by omega)
    let retMonthsStr := arr[15]'(by omega)
    let keptStr := arr[16]'(by omega)
    let wilfulStr := arr[17]'(by omega)
    let defStr := arr[18]'(by omega)
    let res : Except String String := do
      let mode ← match parseMode modeStr with
        | some m => .ok m
        | none => .error s!"Invalid mode: {modeStr}"
      let govDt ← parseIsoReq "governing_date" govStr
      if govDt.toKey < commencementCutoff.toKey then
        .error s!"governing_date precedes {commencementCutoff.toISO}"
      match mode with
      | .disqualificationCeiling =>
        for (name, val) in [
          ("default_dates", defaultDatesStr),
          ("prosecution_mode", prosStr),
          ("acting_without_leave", withoutLeaveStr),
          ("relevant_debts_cents", debtsStr),
          ("records_obligation", obligStr),
          ("fy_end_date", fyEndStr),
          ("disposal_date", dispStr),
          ("months_between_hk_returns", retMonthsStr),
          ("records_kept_compliant", keptStr),
          ("wilful_default", wilfulStr),
          ("competent_person_defence", defStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode or inactive field: {name}"
        let ground ← match parseDqGround groundStr with
          | some g => .ok g
          | none => .error s!"Invalid disqualification_ground: {groundStr}"
        let tier ←
          if ground == .s168eIndictable then
            match parseCourtTier courtStr with
            | some t => .ok t
            | none => .error s!"Invalid court_tier: {courtStr}"
          else
            if courtStr != "" then .error "court_tier only valid for s168e_indictable_offence"
            else .ok .courtOfFirstInstance
        let proposed? ← parseNatOpt "proposed_period_months" proposedStr 0 maxPeriodMonthsBound
        let wu? ← parseIsoOpt "winding_up_commencement_date" wuStr
        let app? ← parseIsoOpt "application_date" appStr
        let leave? ← parseBoolOpt "court_leave_granted" leaveStr
        if ground != .s168hUnfitInsolvent && (wu?.isSome || app?.isSome || leave?.isSome) then
          .error "winding_up/application/leave fields only valid for s168h_unfit_insolvent"
        if app?.isSome && wu?.isNone then
          .error "application_date requires winding_up_commencement_date"
        if leave?.isSome && app?.isNone then
          .error "court_leave_granted requires application_date"
        let (minM, maxM) := dqBoundsMonths ground tier
        let (pWithin, pBelow, pExceeds) :=
          match proposed? with
          | some p =>
            let (w, b, e) := checkPeriodRange minM maxM p
            (some w, some b, some e)
          | none => (none, none, none)
        let (dlStr, aWithin, aLeave, aProceed) ←
          match wu?, app? with
          | some w, some a =>
            if w.toKey > govDt.toKey then .error "winding_up_commencement_date cannot be after governing_date"
            if a.toKey < w.toKey then .error "application_date cannot precede winding_up_commencement_date"
            if a.toKey > govDt.toKey then .error "application_date cannot be after governing_date"
            let lv := leave?.getD false
            let (dl, wt, mp) := evalS168iApplication w a lv
            .ok (some dl.toISO, some wt, some lv, some mp)
          | some w, none =>
            if w.toKey > govDt.toKey then .error "winding_up_commencement_date cannot be after governing_date"
            let dl := s168iDeadlineDate w
            .ok (some dl.toISO, none, none, none)
          | none, _ => .ok (none, none, none, none)
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := "cwumpo_cap32_part_iva_post_2014"
          governingDate := govDt
          statutoryCitation := dqCitation ground tier
          disqualificationGround := some ground.toSlug
          courtTier := if ground == .s168eIndictable then some tier.toSlug else none
          minPeriodMonths := some minM
          maxPeriodMonths := some maxM
          maxPeriodYears := some (maxM / 12)
          proposedPeriodMonths := proposed?
          periodWithinRange := pWithin
          periodBelowMin := pBelow
          periodExceedsCeiling := pExceeds
          windingUpDate := wu?.map YMD.toISO
          appDeadlineDate := dlStr
          appDate := app?.map YMD.toISO
          appWithinTime := aWithin
          courtLeaveGranted := aLeave
          appMayProceed := aProceed
        })
      | .persistentDefaultTrigger =>
        for (name, val) in [
          ("disqualification_ground", groundStr),
          ("court_tier", courtStr),
          ("winding_up_commencement_date", wuStr),
          ("application_date", appStr),
          ("court_leave_granted", leaveStr),
          ("prosecution_mode", prosStr),
          ("acting_without_leave", withoutLeaveStr),
          ("relevant_debts_cents", debtsStr),
          ("records_obligation", obligStr),
          ("fy_end_date", fyEndStr),
          ("disposal_date", dispStr),
          ("months_between_hk_returns", retMonthsStr),
          ("records_kept_compliant", keptStr),
          ("wilful_default", wilfulStr),
          ("competent_person_defence", defStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode or inactive field: {name}"
        let dates ← parseDateList defaultDatesStr
        if dates.any (fun d => d.toKey > govDt.toKey) then
          .error "default_dates entries cannot be after governing_date"
        let (within, outside) := countDefaultsWithinWindow govDt dates
        let triggered := isPersistentDefaultTriggered within
        let lookbackStart := s168fLookbackStart govDt
        let proposed? ← parseNatOpt "proposed_period_months" proposedStr 0 maxPeriodMonthsBound
        let (pWithin, pBelow, pExceeds) :=
          match proposed? with
          | some p =>
            let (w, b, e) := checkPeriodRange 0 s168fMaxMonths p
            (some w, some b, some e)
          | none => (none, none, none)
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := "cwumpo_cap32_part_iva_post_2014"
          governingDate := govDt
          statutoryCitation := "Cap. 32 s. 168F(1)-(2)"
          disqualificationGround := some "s168f_persistent_default"
          minPeriodMonths := some 0
          maxPeriodMonths := some s168fMaxMonths
          maxPeriodYears := some (s168fMaxMonths / 12)
          proposedPeriodMonths := proposed?
          periodWithinRange := pWithin
          periodBelowMin := pBelow
          periodExceedsCeiling := pExceeds
          lookbackYears := some s168fLookbackYears
          lookbackStartDate := some lookbackStart.toISO
          defaultTriggerThreshold := some s168fDefaultTriggerCount
          defaultsWithinWindow := some within
          defaultsOutsideWindow := some outside
          persistentDefaultTriggered := some triggered
        })
      | .dqContraventionPenalty =>
        for (name, val) in [
          ("disqualification_ground", groundStr),
          ("court_tier", courtStr),
          ("proposed_period_months", proposedStr),
          ("winding_up_commencement_date", wuStr),
          ("application_date", appStr),
          ("court_leave_granted", leaveStr),
          ("default_dates", defaultDatesStr),
          ("records_obligation", obligStr),
          ("fy_end_date", fyEndStr),
          ("disposal_date", dispStr),
          ("months_between_hk_returns", retMonthsStr),
          ("records_kept_compliant", keptStr),
          ("wilful_default", wilfulStr),
          ("competent_person_defence", defStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode or inactive field: {name}"
        let pm ← match parseProsecutionMode prosStr with
          | some p => .ok p
          | none => .error s!"Invalid prosecution_mode: {prosStr}"
        let withoutLeave ← parseBoolStrict "acting_without_leave" withoutLeaveStr
        let debts? ← parseNatOpt "relevant_debts_cents" debtsStr 0 maxDebtsCentsBound
        let (statFine, statImpr, maxFine, maxImpr, pDebt) :=
          evalContraventionPenalty pm withoutLeave (debts?.getD 0)
        let citation := match pm with
          | .indictment => "Cap. 32 ss. 168M, 168O & Sch. 12 (indictment)"
          | .summary => "Cap. 32 ss. 168M, 168O & Sch. 12 (summary)"
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := "cwumpo_cap32_part_iva_post_2014"
          governingDate := govDt
          statutoryCitation := citation
          prosecutionMode := some pm.toSlug
          actingWithoutLeave := some withoutLeave
          relevantDebtsCents := debts?
          personalLiabilityTriggered := some withoutLeave
          personalDebtLiabilityCents := debts?.map (fun _ => pDebt)
          offenceCommitted := some withoutLeave
          statutoryMaxFineCents := some statFine
          statutoryMaxImprMonths := some statImpr
          maxFineCents := some maxFine
          maxImprMonths := some maxImpr
        })
      | .accountingRecords =>
        for (name, val) in [
          ("disqualification_ground", groundStr),
          ("court_tier", courtStr),
          ("proposed_period_months", proposedStr),
          ("winding_up_commencement_date", wuStr),
          ("application_date", appStr),
          ("court_leave_granted", leaveStr),
          ("default_dates", defaultDatesStr),
          ("prosecution_mode", prosStr),
          ("acting_without_leave", withoutLeaveStr),
          ("relevant_debts_cents", debtsStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode or inactive field: {name}"
        let oblig ← match parseRecordsObligation obligStr with
          | some o => .ok o
          | none => .error s!"Invalid records_obligation: {obligStr}"
        let wilful ← parseBoolStrict "wilful_default" wilfulStr
        let defOpt? ← parseBoolOpt "competent_person_defence" defStr
        let statFine := accountingMaxFineCents
        let statImpr := if wilful then accountingWilfulImprMonths else accountingNonWilfulImprMonths
        match oblig with
        | .s373Keep =>
          for (name, val) in [
            ("fy_end_date", fyEndStr),
            ("disposal_date", dispStr),
            ("months_between_hk_returns", retMonthsStr)
          ] do
            if val != "" then
              .error s!"Unexpected cross-obligation field: {name}"
          let kept? ← parseBoolOpt "records_kept_compliant" keptStr
          let kept ← match kept? with
            | some b => .ok b
            | none => .error "records_kept_compliant is required for s373_keep_records"
          let (dAvail, dApplied, off, mFine, mImpr) :=
            evalAccountingPenalty kept wilful (defOpt?.getD false)
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := "cap622_part9_accounting_records_post_2014"
            governingDate := govDt
            statutoryCitation := "Cap. 622 s. 373(5)-(7)"
            recordsObligation := some oblig.toSlug
            obligationCompliant := some kept
            wilfulDefault := some wilful
            statutoryDefenceAvailable := some dAvail
            statutoryDefenceApplied := some dApplied
            offenceCommitted := some off
            statutoryMaxFineCents := some statFine
            statutoryMaxImprMonths := some statImpr
            maxFineCents := some mFine
            maxImprMonths := some mImpr
          })
        | .s374LocationOverseas =>
          for (name, val) in [
            ("fy_end_date", fyEndStr),
            ("disposal_date", dispStr),
            ("records_kept_compliant", keptStr)
          ] do
            if val != "" then
              .error s!"Unexpected cross-obligation field: {name}"
          let mRet? ← parseNatOpt "months_between_hk_returns" retMonthsStr 0 maxReturnMonthsBound
          let mRet ← match mRet? with
            | some n => .ok n
            | none => .error "months_between_hk_returns is required for s374_location_overseas"
          let ok := isOverseasReturnCompliant mRet
          let (dAvail, dApplied, off, mFine, mImpr) :=
            evalAccountingPenalty ok wilful (defOpt?.getD false)
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := "cap622_part9_accounting_records_post_2014"
            governingDate := govDt
            statutoryCitation := "Cap. 622 s. 374(2), (4)-(6)"
            recordsObligation := some oblig.toSlug
            monthsBetweenHkReturns := some mRet
            maxReturnIntervalMonths := some s374OverseasMaxReturnMonths
            obligationCompliant := some ok
            wilfulDefault := some wilful
            statutoryDefenceAvailable := some dAvail
            statutoryDefenceApplied := some dApplied
            offenceCommitted := some off
            statutoryMaxFineCents := some statFine
            statutoryMaxImprMonths := some statImpr
            maxFineCents := some mFine
            maxImprMonths := some mImpr
          })
        | .s377Preservation7y =>
          for (name, val) in [
            ("months_between_hk_returns", retMonthsStr),
            ("records_kept_compliant", keptStr)
          ] do
            if val != "" then
              .error s!"Unexpected cross-obligation field: {name}"
          let fyEnd? ← parseIsoOpt "fy_end_date" fyEndStr
          let fyEnd ← match fyEnd? with
            | some d => .ok d
            | none => .error "fy_end_date is required for s377_preservation_7y"
          let disp? ← parseIsoOpt "disposal_date" dispStr
          let retEnd := addYearsClamped fyEnd s377RetentionYears
          let earliestDisp := fromDayNum (toDayNum retEnd + 1)
          match disp? with
          | none =>
            if defOpt?.isSome then
              .error "competent_person_defence requires disposal_date when checking s377_preservation_7y"
            .ok (renderReceiptJson {
              mode := mode
              regimeApplied := "cap622_part9_accounting_records_post_2014"
              governingDate := govDt
              statutoryCitation := "Cap. 622 s. 377(2)-(5)"
              recordsObligation := some oblig.toSlug
              fyEndDate := some fyEnd.toISO
              retentionYears := some s377RetentionYears
              retentionEndDate := some retEnd.toISO
              earliestDisposalDate := some earliestDisp.toISO
              wilfulDefault := some wilful
              statutoryMaxFineCents := some statFine
              statutoryMaxImprMonths := some statImpr
            })
          | some disp =>
            if disp.toKey < fyEnd.toKey then
              .error "disposal_date cannot precede fy_end_date"
            let sf := retentionShortfallDays fyEnd disp
            let ok := decide (sf = 0)
            let (dAvail, dApplied, off, mFine, mImpr) :=
              evalAccountingPenalty ok wilful (defOpt?.getD false)
            .ok (renderReceiptJson {
              mode := mode
              regimeApplied := "cap622_part9_accounting_records_post_2014"
              governingDate := govDt
              statutoryCitation := "Cap. 622 s. 377(2)-(5)"
              recordsObligation := some oblig.toSlug
              fyEndDate := some fyEnd.toISO
              retentionYears := some s377RetentionYears
              retentionEndDate := some retEnd.toISO
              earliestDisposalDate := some earliestDisp.toISO
              disposalDate := some disp.toISO
              retentionShortfallDays? := some sf
              obligationCompliant := some ok
              wilfulDefault := some wilful
              statutoryDefenceAvailable := some dAvail
              statutoryDefenceApplied := some dApplied
              offenceCommitted := some off
              statutoryMaxFineCents := some statFine
              statutoryMaxImprMonths := some statImpr
              maxFineCents := some mFine
              maxImprMonths := some mImpr
            })
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  else
    IO.eprintln "Usage: hk-rules cap622-dq-books <19 positional args>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap622-dq-books", runDqbCli)
]

end HKRules.Rules.Cap622.DirectorsDisqualificationBooks
