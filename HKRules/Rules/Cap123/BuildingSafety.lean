/-
  HKRules.Rules.Cap123.BuildingSafety
  Clean-room formalization of Hong Kong building safety rules:
  - Cap. 123 Part 2A (ss. 30A, 30B, 30C, 33(1), 39B(1A), 40(1BC)-(1BF), 41(1), Sch. 7):
    Mandatory Building Inspection Scheme (MBIS: >=30y age, 10y cycle after complied notice,
    usual 5/9/24m common-parts and 3/6/12m individual-premises limits) and Mandatory Window
    Inspection Scheme (MWIS: >=10y age, 5y cycle after complied notice, usual 6m/9m limits,
    HK$1,500 / 21-day fixed penalty), with <=3-storey domestic and Cap. 121/41 exemptions.
  - Cap. 572 (ss. 3, 4, 5, 6 and Schs. 1-3, Ord. No. 32 of 2024):
    Fire safety directions scope for composite and >3-storey domestic buildings with plans
    first submitted or construction completed on or before 1987-03-01, and maximum penalties
    before and from 2024-12-13.
  - Dated-schedule coverage guard (`covered_until = 2027-03-31`, `annual_review`) and strict
    tier step-down honesty.
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap123.BuildingSafety

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants & Dated Schedule -/

def minGeneralDateKey : Nat := 19000101
def lastDate : YMD := { year := 2099, month := 12, day := 31 }
def lastDateKey : Nat := 20991231

def schemesInFullOpFrom : YMD := { year := 2012, month := 6, day := 30 }
def timeLimitsCheckedFrom : YMD := { year := 2024, month := 6, day := 1 }
def coveredUntilDate : YMD := { year := 2027, month := 3, day := 31 }

def buildingSafetySchedule : DatedSchedule := {
  coveredFrom? := none
  coveredUntil := coveredUntilDate
  coverageKind := .annualReview
}

def maxStoreys : Nat := 200
def maxDays : Nat := 36500
def exemptDomesticMaxStoreys : Nat := 3
def certOfExemptionMaxStoreys : Nat := 3

def buildingMinAgeYears : Nat := 30
def buildingCycleYears : Nat := 10
def windowMinAgeYears : Nat := 10
def windowCycleYears : Nat := 5

def buildingMaxFineCents : Cents := 5000000
def buildingMaxDailyFineCents : Cents := 500000
def buildingMaxImprisonmentMonths : Nat := 12

def windowMaxFineCents : Cents := 2500000
def windowMaxDailyFineCents : Cents := 200000
def windowMaxImprisonmentMonths : Nat := 3

def windowFixedPenaltyCents : Cents := 150000
def windowFixedPenaltyDays : Nat := 21

def fireSafetyCutoff : YMD := { year := 1987, month := 3, day := 1 }
def fireSafetyInOpFrom : YMD := { year := 2007, month := 7, day := 1 }
def fireSafetyPenaltyCutoff : YMD := { year := 2024, month := 12, day := 13 }

def dirOldFineCents : Cents := 2500000
def dirOldDailyCents : Cents := 250000
def dirNewFineCents : Cents := 10000000
def dirNewDailyCents : Cents := 1000000

def ordOldFineCents : Cents := 5000000
def ordOldDailyCents : Cents := 500000
def ordNewFineCents : Cents := 20000000
def ordNewDailyCents : Cents := 2000000

def ruleIdInspection : String := "cap123.inspection_notice"
def sectionInspection : String := "30A, 30B and 30C"
def ruleIdFireSafety : String := "cap572.fire_safety_scope"
def sectionFireSafety : String := "3, 4, 5 and 6"

def inspectionLeanTheorems : List String := [
  "HKRules.Rules.Cap123.BuildingSafety.cap123_exempt_blocks_both_notices",
  "HKRules.Rules.Cap123.BuildingSafety.cap123_three_storey_domestic_exempt_not_composite",
  "HKRules.Rules.Cap123.BuildingSafety.cap123_notice_possible_from_floor",
  "HKRules.Rules.Cap123.BuildingSafety.cap123_complied_notice_extends_possible_from",
  "HKRules.Rules.Cap123.BuildingSafety.cap123_inspection_tier_stepdown_honesty"
]

def noticeLeanTheorems : List String := [
  "HKRules.Rules.Cap123.BuildingSafety.cap123_add_months_valid_and_clamped",
  "HKRules.Rules.Cap123.BuildingSafety.cap123_notice_total_fine_conservation_and_mono",
  "HKRules.Rules.Cap123.BuildingSafety.cap123_window_fixed_penalty_iff",
  "HKRules.Rules.Cap123.BuildingSafety.cap123_notice_time_limits_monotone",
  "HKRules.Rules.Cap123.BuildingSafety.cap123_notice_tier_stepdown_honesty"
]

def fireSafetyLeanTheorems : List String := [
  "HKRules.Rules.Cap123.BuildingSafety.cap572_exclusions_out_of_scope",
  "HKRules.Rules.Cap123.BuildingSafety.cap572_cutoff_plans_or_built_in_scope",
  "HKRules.Rules.Cap123.BuildingSafety.cap572_cutoff_after_1987_03_01",
  "HKRules.Rules.Cap123.BuildingSafety.cap572_fire_penalty_regime_routing",
  "HKRules.Rules.Cap123.BuildingSafety.cap572_fire_total_fine_decomposition_and_order",
  "HKRules.Rules.Cap123.BuildingSafety.cap572_fire_tier_stepdown_honesty"
]

/-! ## Domain Enums & Calendar Arithmetic -/

inductive BuildingUse where
  | domestic
  | composite
  | nonDomestic
  deriving Repr, DecidableEq

def parseBuildingUse (s : String) : Option BuildingUse :=
  match s with
  | "domestic" => some .domestic
  | "composite" => some .composite
  | "non_domestic" => some .nonDomestic
  | _ => none

inductive ExemptionKind where
  | ntCertificateOfExemption
  | government
  | housingAuthorityUnsold
  | hongKongGarrison
  deriving Repr, DecidableEq

def ExemptionKind.reasonText : ExemptionKind → String
  | .ntCertificateOfExemption => "Cap. 121 s. 7(1)(a): a certificate of exemption covers the building."
  | .government => "Cap. 123 s. 41(1)(a): the building belongs to the Government."
  | .housingAuthorityUnsold => "Cap. 283 s. 18(2) and Cap. 123 s. 41(1)(aa): a Housing Authority building, no part sold."
  | .hongKongGarrison => "Cap. 123 s. 41(1)(b): the land is vested on behalf of the Hong Kong Garrison."

def parseExemption (s : String) : Option ExemptionKind :=
  match s with
  | "nt_certificate_of_exemption" => some .ntCertificateOfExemption
  | "government" => some .government
  | "housing_authority_unsold" => some .housingAuthorityUnsold
  | "hong_kong_garrison" => some .hongKongGarrison
  | _ => none

inductive NoticeKind where
  | buildingCommonParts
  | buildingIndividualPremises
  | windowIndividualPremises
  | windowCommonParts
  deriving Repr, DecidableEq

def NoticeKind.toSlug : NoticeKind → String
  | .buildingCommonParts => "building_common_parts"
  | .buildingIndividualPremises => "building_individual_premises"
  | .windowIndividualPremises => "window_individual_premises"
  | .windowCommonParts => "window_common_parts"

def NoticeKind.isWindow : NoticeKind → Bool
  | .windowIndividualPremises => true
  | .windowCommonParts => true
  | _ => false

def NoticeKind.timeLimitSpec : NoticeKind → List (String × Nat)
  | .buildingCommonParts =>
    [("appoint_inspector", 5), ("finish_inspection", 9), ("finish_repair", 24)]
  | .buildingIndividualPremises =>
    [("appoint_inspector", 3), ("finish_inspection", 6), ("finish_repair", 12)]
  | .windowIndividualPremises =>
    [("finish_inspection_and_repair", 6)]
  | .windowCommonParts =>
    [("finish_inspection_and_repair", 9)]

def parseNoticeKind (s : String) : Option NoticeKind :=
  match s with
  | "building_common_parts" => some .buildingCommonParts
  | "building_individual_premises" => some .buildingIndividualPremises
  | "window_individual_premises" => some .windowIndividualPremises
  | "window_common_parts" => some .windowCommonParts
  | _ => none

inductive BreachKind where
  | direction
  | complianceOrder
  deriving Repr, DecidableEq

def BreachKind.toSlug : BreachKind → String
  | .direction => "direction"
  | .complianceOrder => "compliance_order"

def BreachKind.oldFineCents : BreachKind → Cents
  | .direction => dirOldFineCents
  | .complianceOrder => ordOldFineCents

def BreachKind.oldDailyCents : BreachKind → Cents
  | .direction => dirOldDailyCents
  | .complianceOrder => ordOldDailyCents

def BreachKind.newFineCents : BreachKind → Cents
  | .direction => dirNewFineCents
  | .complianceOrder => ordNewFineCents

def BreachKind.newDailyCents : BreachKind → Cents
  | .direction => dirNewDailyCents
  | .complianceOrder => ordNewDailyCents

def parseBreachKind (s : String) : Option BreachKind :=
  match s with
  | "direction" => some .direction
  | "compliance_order" => some .complianceOrder
  | _ => none

def maxYmd (a b : YMD) : YMD :=
  if a.toKey ≤ b.toKey then b else a

def addYearsWithLeap (d : YMD) (years leapMonth leapDay : Nat) : YMD :=
  let ty := d.year + years
  if d.month == 2 && d.day == 29 && !isLeapYear ty then
    { year := ty, month := leapMonth, day := leapDay }
  else
    { year := ty, month := d.month, day := d.day }

def addMonths (d : YMD) (months : Nat) : YMD :=
  let idx := d.year * 12 + (d.month - 1) + months
  let y := idx / 12
  let m := idx % 12 + 1
  { year := y, month := m, day := min d.day (daysInMonth y m) }

/-! ## Mode 1: Inspection Notices (Cap. 123 ss. 30A, 30B, 30C) -/

inductive PreviousNotice where
  | none
  | complied
  | outstanding
  deriving Repr, DecidableEq

def PreviousNotice.toSlug : PreviousNotice → String
  | .none => "none"
  | .complied => "complied"
  | .outstanding => "outstanding"

structure SchemeResult where
  scheme : String
  sectionRef : String
  minimumAgeYears : Nat
  reachesMinimumAgeOn : YMD
  oldEnough : Bool
  previousNotice : PreviousNotice
  noticePossible : Bool
  noticePossibleFrom : Option YMD
  deriving Repr, DecidableEq

structure InspectionInput where
  assessmentDate : YMD
  buildingUse : BuildingUse
  storeys : Nat
  completedDate : YMD
  hasOccupationPermit : Bool
  exemption? : Option ExemptionKind
  lastBuildingNotice? : Option (YMD × Bool)
  lastWindowNotice? : Option (YMD × Bool)
  deriving Repr, DecidableEq

structure InspectionResult where
  assessmentDate : YMD
  exempt : Bool
  exemptReason : Option String
  hasCompositeLowNote : Bool
  buildingInspection : SchemeResult
  windowInspection : SchemeResult
  hasNoPermitNote : Bool
  hasLeapDayNote : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalScheme
    (schemeName sectionBase cycleSub : String)
    (minAgeYears cycleYears : Nat)
    (assessmentDate completedDate : YMD)
    (isExempt : Bool)
    (lastNotice? : Option (YMD × Bool)) : SchemeResult :=
  let oldEnoughOn := addYearsWithLeap completedDate minAgeYears 3 1
  let baseFrom := maxYmd oldEnoughOn schemesInFullOpFrom
  let (possibleFrom, prev) :=
    match lastNotice? with
    | none => (baseFrom, PreviousNotice.none)
    | some (lastDt, complied) =>
      if complied then
        let gapEnd := addDays (addYearsWithLeap lastDt cycleYears 2 28) 1
        (maxYmd baseFrom gapEnd, PreviousNotice.complied)
      else
        (baseFrom, PreviousNotice.outstanding)
  let sectionRef :=
    if prev == PreviousNotice.complied then s!"{sectionBase}({cycleSub})"
    else s!"{sectionBase}(1)"
  {
    scheme := schemeName
    sectionRef := sectionRef
    minimumAgeYears := minAgeYears
    reachesMinimumAgeOn := oldEnoughOn
    oldEnough := decide (oldEnoughOn.toKey ≤ assessmentDate.toKey)
    previousNotice := prev
    noticePossible := !isExempt && decide (possibleFrom.toKey ≤ assessmentDate.toKey)
    noticePossibleFrom := if isExempt then none else some possibleFrom
  }

def evalInspectionCore (inp : InspectionInput) : InspectionResult :=
  let low := inp.storeys ≤ exemptDomesticMaxStoreys
  let exemptReason :=
    match inp.exemption? with
    | some ex => some ex.reasonText
    | none =>
      if inp.buildingUse == .domestic && low then
        some "Cap. 123 s. 30A: a domestic building not exceeding 3 storeys."
      else
        none
  let isExempt := exemptReason.isSome
  let hasCompositeLowNote := inp.buildingUse == .composite && low && !isExempt
  let hasNoPermitNote := !isExempt && !inp.hasOccupationPermit
  let hasLeapDayNote := !isExempt && inp.completedDate.month == 2 && inp.completedDate.day == 29
  let tier : VerificationTier :=
    if hasNoPermitNote || hasLeapDayNote then .tier1OfficialVectors else .tier3Lean4Proved
  {
    assessmentDate := inp.assessmentDate
    exempt := isExempt
    exemptReason := exemptReason
    hasCompositeLowNote := hasCompositeLowNote
    buildingInspection :=
      evalScheme "MBIS" "30B" "12" buildingMinAgeYears buildingCycleYears
        inp.assessmentDate inp.completedDate isExempt inp.lastBuildingNotice?
    windowInspection :=
      evalScheme "MWIS" "30C" "10" windowMinAgeYears windowCycleYears
        inp.assessmentDate inp.completedDate isExempt inp.lastWindowNotice?
    hasNoPermitNote := hasNoPermitNote
    hasLeapDayNote := hasLeapDayNote
    verificationTier := tier
  }

/-! ## Mode 2: Served Notices (Cap. 123 ss. 30B, 30C, 40(1BC)-(1BF), Sch. 7) -/

structure NoticeInput where
  noticeKind : NoticeKind
  noticeDate : YMD
  offence? : Option (Nat × YMD) -- (offenceDays, offenceStartDate)
  penaltyNoticeDate? : Option YMD
  deriving Repr, DecidableEq

structure NoticeResult where
  ruleId : String
  sectionRef : String
  noticeKind : NoticeKind
  noticeDate : YMD
  usualTimeLimits : List (String × Nat × YMD)
  whoInspects : String
  maxFineCents : Cents
  maxDailyFineCents : Cents
  maxImprisonmentMonths : Nat
  maxTotalFineCents : Option Cents
  fixedPenaltyCents : Option Cents
  fixedPenaltyPayOrDisputeBy : Option YMD
  governingDate : YMD
  scheduleCoverageComplete : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def noticeVerificationTier (noticeDate governingDate : YMD) : VerificationTier :=
  let baseTier : VerificationTier :=
    if noticeDate.toKey < timeLimitsCheckedFrom.toKey then .tier1OfficialVectors
    else .tier3Lean4Proved
  stepDownIfPast buildingSafetySchedule governingDate baseTier

def evalNoticeCore (inp : NoticeInput) : NoticeResult :=
  let isWin := inp.noticeKind.isWindow
  let baseFine := if isWin then windowMaxFineCents else buildingMaxFineCents
  let dailyFine := if isWin then windowMaxDailyFineCents else buildingMaxDailyFineCents
  let maxImp := if isWin then windowMaxImprisonmentMonths else buildingMaxImprisonmentMonths
  let limits := inp.noticeKind.timeLimitSpec.map fun (step, m) => (step, m, addMonths inp.noticeDate m)
  let (gov1, totalFine?) :=
    match inp.offence? with
    | none => (inp.noticeDate, none)
    | some (days, startDt) =>
      let endDt := addDays startDt (max days 1 - 1)
      (endDt, some (baseFine + days * dailyFine))
  let (gov2, payBy?) :=
    match inp.penaltyNoticeDate? with
    | none => (gov1, none)
    | some served =>
      (maxYmd gov1 served, some (addDays served windowFixedPenaltyDays))
  let covComplete := buildingSafetySchedule.inCoverage gov2
  let tier := noticeVerificationTier inp.noticeDate gov2
  {
    ruleId := if isWin then "cap123.window_notice" else "cap123.building_notice"
    sectionRef := if isWin then "30C, 40(1BD)-(1BF) and Sch. 7" else "30B and 40(1BC)"
    noticeKind := inp.noticeKind
    noticeDate := inp.noticeDate
    usualTimeLimits := limits
    whoInspects := if isWin then "qualified person" else "registered inspector"
    maxFineCents := baseFine
    maxDailyFineCents := dailyFine
    maxImprisonmentMonths := maxImp
    maxTotalFineCents := totalFine?
    fixedPenaltyCents := if isWin then some windowFixedPenaltyCents else none
    fixedPenaltyPayOrDisputeBy := payBy?
    governingDate := gov2
    scheduleCoverageComplete := covComplete
    verificationTier := tier
  }

/-! ## Mode 3: Fire Safety Directions (Cap. 572 ss. 3-6, Ord. No. 32 of 2024) -/

inductive FireSafetyStatus where
  | inScope
  | outOfScope
  | plansDateNeeded
  deriving Repr, DecidableEq

def FireSafetyStatus.toSlug : FireSafetyStatus → String
  | .inScope => "in_scope"
  | .outOfScope => "out_of_scope"
  | .plansDateNeeded => "plans_date_needed"

structure RequirementRow where
  part : String
  who : String
  schedule : String
  deriving Repr, DecidableEq

structure FireSafetyBreachInput where
  breach : BreachKind
  failureStartDate : YMD
  failureDays : Nat
  deriving Repr, DecidableEq

structure FireSafetyBreachResult where
  breach : BreachKind
  lastDayOfFailure : YMD
  oldDays : Nat
  maxFineCents : Cents
  maxDailyFineCents : Cents
  maxTotalFineCents : Cents
  hasTransitionNote : Bool
  deriving Repr, DecidableEq

structure FireSafetyInput where
  buildingUse : BuildingUse
  domesticStoreys? : Option Nat
  nonDomesticPartAllIndustrial? : Option Bool
  builtUnderCap121 : Bool
  plansFirstSubmittedDate? : Option YMD
  constructedDate? : Option YMD
  breach? : Option FireSafetyBreachInput
  deriving Repr, DecidableEq

structure FireSafetyResult where
  status : FireSafetyStatus
  directionsPossible : Option Bool
  reason : String
  requirements : List RequirementRow
  breachResult : Option FireSafetyBreachResult
  scheduleCoverageComplete : Option Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalFireScope (inp : FireSafetyInput) : FireSafetyStatus × Option Bool × String :=
  if inp.buildingUse == .nonDomestic then
    (.outOfScope, some false, "Cap. 572 covers only composite and domestic buildings (s. 4).")
  else if inp.builtUnderCap121 then
    (.outOfScope, some false, "The building was constructed in accordance with Cap. 121 (s. 4).")
  else if inp.buildingUse == .domestic &&
      (match inp.domesticStoreys? with | some s => decide (s ≤ exemptDomesticMaxStoreys) | none => false) then
    (.outOfScope, some false,
      "A domestic building needs more than 3 storeys used principally for domestic purposes (s. 3(1)).")
  else if inp.buildingUse == .composite && inp.nonDomesticPartAllIndustrial?.getD false then
    (.outOfScope, some false,
      "The non-domestic part is wholly industrial or storage (s. 3(1), composite building).")
  else
    match inp.plansFirstSubmittedDate? with
    | some plans =>
      if plans.toKey ≤ fireSafetyCutoff.toKey then
        (.inScope, some true,
          "Plans were first submitted on or before 1 March 1987 (s. 3(1), paragraph (a)).")
      else
        match inp.constructedDate? with
        | some built =>
          if built.toKey ≤ fireSafetyCutoff.toKey then
            (.inScope, some true,
              "Constructed on or before 1 March 1987, with no plans submitted by then (s. 3(1), paragraph (b)).")
          else
            (.outOfScope, some false,
              "Plans were first submitted, and the building was constructed, after 1 March 1987 (s. 3(1)).")
        | none =>
          (.plansDateNeeded, none,
            "Constructed after 1 March 1987. Supply plans_first_submitted_date: plans submitted by then bring it in. If no plans were submitted by then, the building is out of scope.")
    | none =>
      match inp.constructedDate? with
      | some built =>
        if built.toKey ≤ fireSafetyCutoff.toKey then
          (.inScope, some true,
            "Constructed on or before 1 March 1987, with no plans submitted by then (s. 3(1), paragraph (b)).")
        else
          (.plansDateNeeded, none,
            "Constructed after 1 March 1987. Supply plans_first_submitted_date: plans submitted by then bring it in. If no plans were submitted by then, the building is out of scope.")
      | none =>
        (.plansDateNeeded, none,
          "Constructed after 1 March 1987. Supply plans_first_submitted_date: plans submitted by then bring it in. If no plans were submitted by then, the building is out of scope.")

def fireSafetyRequirements (use : BuildingUse) (applies : Option Bool) : List RequirementRow :=
  if applies == some true then
    let nonDom :=
      if use == .composite then
        [{ part := "non_domestic", who := "owner", schedule := "1" },
         { part := "non_domestic", who := "occupier", schedule := "3" }]
      else []
    nonDom ++ [{ part := "domestic", who := "owner", schedule := "2" }]
  else []

def evalFireBreach (b : FireSafetyBreachInput) : FireSafetyBreachResult :=
  let last := addDays b.failureStartDate (b.failureDays - 1)
  let changeNum := toDayNum fireSafetyPenaltyCutoff
  let startNum := toDayNum b.failureStartDate
  let oldDays := min b.failureDays (changeNum - startNum)
  let maxFine := if oldDays > 0 then b.breach.oldFineCents else b.breach.newFineCents
  let maxDaily :=
    if oldDays < b.failureDays then b.breach.newDailyCents
    else b.breach.oldDailyCents
  let total := maxFine + oldDays * b.breach.oldDailyCents + (b.failureDays - oldDays) * b.breach.newDailyCents
  let transNote := decide (0 < oldDays ∧ oldDays < b.failureDays)
  {
    breach := b.breach
    lastDayOfFailure := last
    oldDays := oldDays
    maxFineCents := maxFine
    maxDailyFineCents := maxDaily
    maxTotalFineCents := total
    hasTransitionNote := transNote
  }

def evalFireSafetyCore (inp : FireSafetyInput) : FireSafetyResult :=
  let (status, applies, reason) := evalFireScope inp
  let reqs := fireSafetyRequirements inp.buildingUse applies
  match inp.breach? with
  | none =>
    {
      status := status
      directionsPossible := applies
      reason := reason
      requirements := reqs
      breachResult := none
      scheduleCoverageComplete := none
      verificationTier := .tier3Lean4Proved
    }
  | some b =>
    let br := evalFireBreach b
    let covComplete := buildingSafetySchedule.inCoverage br.lastDayOfFailure
    let baseTier : VerificationTier :=
      if br.hasTransitionNote then .tier1OfficialVectors else .tier3Lean4Proved
    let tier := stepDownIfPast buildingSafetySchedule br.lastDayOfFailure baseTier
    {
      status := status
      directionsPossible := applies
      reason := reason
      requirements := reqs
      breachResult := some br
      scheduleCoverageComplete := some covComplete
      verificationTier := tier
    }

/-! ## Constructive Kernel Theorems -/

/-- Any exemption (s. 30A, Cap. 121, or Cap. 123 s. 41) blocks both MBIS and MWIS notices
    and keeps inspection verification at Tier 3. -/
theorem cap123_exempt_blocks_both_notices (inp : InspectionInput)
    (hEx : (evalInspectionCore inp).exempt = true) :
    let r := evalInspectionCore inp
    r.buildingInspection.noticePossible = false ∧
      r.buildingInspection.noticePossibleFrom = none ∧
      r.windowInspection.noticePossible = false ∧
      r.windowInspection.noticePossibleFrom = none ∧
      r.verificationTier = .tier3Lean4Proved := by
  unfold evalInspectionCore at hEx ⊢
  dsimp only at hEx ⊢
  simp only [hEx, evalScheme, Bool.not_true, Bool.false_and, ↓reduceIte, Bool.false_or]
  exact ⟨trivial, trivial, trivial, trivial, rfl⟩

/-- With no statutory exemption and `storeys ≤ 3`, domestic buildings are exempt under s. 30A
    whereas composite and non-domestic buildings remain in scope. -/
theorem cap123_three_storey_domestic_exempt_not_composite (inp : InspectionInput)
    (hNoEx : inp.exemption? = none) (hLow : inp.storeys ≤ exemptDomesticMaxStoreys) :
    (inp.buildingUse = .domestic →
      (evalInspectionCore inp).exempt = true ∧
      (evalInspectionCore inp).hasCompositeLowNote = false) ∧
    (inp.buildingUse = .composite →
      (evalInspectionCore inp).exempt = false ∧
      (evalInspectionCore inp).hasCompositeLowNote = true) ∧
    (inp.buildingUse = .nonDomestic →
      (evalInspectionCore inp).exempt = false ∧
      (evalInspectionCore inp).hasCompositeLowNote = false) := by
  unfold evalInspectionCore
  dsimp only
  simp only [hNoEx, hLow, decide_true, Bool.and_true]
  refine ⟨?_, ?_, ?_⟩
  · intro hUse; simp [hUse]
  · intro hUse; simp [hUse]
  · intro hUse; simp [hUse]

private theorem evalScheme_floor_and_iff
    (name secBase cycSub : String) (minAge cycYrs : Nat)
    (today completed : YMD) (last? : Option (YMD × Bool)) :
    let s := evalScheme name secBase cycSub minAge cycYrs today completed false last?
    ∃ pf, s.noticePossibleFrom = some pf ∧
      s.reachesMinimumAgeOn.toKey ≤ pf.toKey ∧
      schemesInFullOpFrom.toKey ≤ pf.toKey ∧
      (s.noticePossible = true ↔ pf.toKey ≤ today.toKey) := by
  unfold evalScheme
  dsimp only
  simp only [Bool.not_false, Bool.true_and, Bool.false_eq_true, ↓reduceIte]
  have hMaxGe : ∀ a b : YMD, a.toKey ≤ (maxYmd a b).toKey ∧ b.toKey ≤ (maxYmd a b).toKey := by
    intro a b
    unfold maxYmd
    split
    · exact ⟨by assumption, Nat.le_refl _⟩
    · exact ⟨Nat.le_refl _, Nat.le_of_not_le (by assumption)⟩
  let baseFrom := maxYmd (addYearsWithLeap completed minAge 3 1) schemesInFullOpFrom
  have hBase := hMaxGe (addYearsWithLeap completed minAge 3 1) schemesInFullOpFrom
  cases last? with
  | none =>
    exact ⟨baseFrom, rfl, hBase.1, hBase.2, decide_eq_true_iff⟩
  | some p =>
    rcases p with ⟨lastDt, complied⟩
    cases complied
    · exact ⟨baseFrom, rfl, hBase.1, hBase.2, decide_eq_true_iff⟩
    · let gapEnd := addDays (addYearsWithLeap lastDt cycYrs 2 28) 1
      have hStep := hMaxGe baseFrom gapEnd
      exact ⟨maxYmd baseFrom gapEnd, rfl, Nat.le_trans hBase.1 hStep.1,
        Nat.le_trans hBase.2 hStep.1, decide_eq_true_iff⟩

/-- For any non-exempt building, both MBIS and MWIS earliest notice dates are bounded below
    by both `reachesMinimumAgeOn` and `2012-06-30`, and `noticePossible` holds iff `assessmentDate`
    reaches `noticePossibleFrom`. -/
theorem cap123_notice_possible_from_floor (inp : InspectionInput)
    (hNotEx : (evalInspectionCore inp).exempt = false) :
    let r := evalInspectionCore inp
    (∃ pf, r.buildingInspection.noticePossibleFrom = some pf ∧
      r.buildingInspection.reachesMinimumAgeOn.toKey ≤ pf.toKey ∧
      schemesInFullOpFrom.toKey ≤ pf.toKey ∧
      (r.buildingInspection.noticePossible = true ↔ pf.toKey ≤ inp.assessmentDate.toKey)) ∧
    (∃ pf, r.windowInspection.noticePossibleFrom = some pf ∧
      r.windowInspection.reachesMinimumAgeOn.toKey ≤ pf.toKey ∧
      schemesInFullOpFrom.toKey ≤ pf.toKey ∧
      (r.windowInspection.noticePossible = true ↔ pf.toKey ≤ inp.assessmentDate.toKey)) := by
  unfold evalInspectionCore at hNotEx ⊢
  dsimp only at hNotEx ⊢
  rw [hNotEx]
  exact ⟨evalScheme_floor_and_iff "MBIS" "30B" "12" buildingMinAgeYears buildingCycleYears
            inp.assessmentDate inp.completedDate inp.lastBuildingNotice?,
         evalScheme_floor_and_iff "MWIS" "30C" "10" windowMinAgeYears windowCycleYears
            inp.assessmentDate inp.completedDate inp.lastWindowNotice?⟩

/-- A complied prior notice weakly extends `noticePossibleFrom` and cites the cycle subsection;
    an outstanding notice leaves `noticePossibleFrom` unchanged and cites `(1)`. -/
theorem cap123_complied_notice_extends_possible_from
    (name secBase cycSub : String) (minAge cycYrs : Nat)
    (today completed lastDt : YMD) :
    let sNone := evalScheme name secBase cycSub minAge cycYrs today completed false none
    let sComp := evalScheme name secBase cycSub minAge cycYrs today completed false (some (lastDt, true))
    let sOut := evalScheme name secBase cycSub minAge cycYrs today completed false (some (lastDt, false))
    sComp.sectionRef = s!"{secBase}({cycSub})" ∧
      sOut.sectionRef = s!"{secBase}(1)" ∧
      sOut.noticePossibleFrom = sNone.noticePossibleFrom ∧
      (∃ p0 p1, sNone.noticePossibleFrom = some p0 ∧
        sComp.noticePossibleFrom = some p1 ∧ p0.toKey ≤ p1.toKey) := by
  unfold evalScheme
  dsimp only
  simp only [↓reduceIte, beq_self_eq_true]
  refine ⟨trivial, ?_, rfl, ?_⟩
  · simp
  · refine ⟨maxYmd (addYearsWithLeap completed minAge 3 1) schemesInFullOpFrom,
      maxYmd (maxYmd (addYearsWithLeap completed minAge 3 1) schemesInFullOpFrom)
        (addDays (addYearsWithLeap lastDt cycYrs 2 28) 1), rfl, rfl, ?_⟩
    let a := maxYmd (addYearsWithLeap completed minAge 3 1) schemesInFullOpFrom
    let b := addDays (addYearsWithLeap lastDt cycYrs 2 28) 1
    change a.toKey ≤ (maxYmd a b).toKey
    unfold maxYmd
    by_cases hLe : a.toKey ≤ b.toKey
    · rw [ite_eq_left hLe]; exact hLe
    · rw [ite_eq_right hLe]; exact Nat.le_refl _

/-- Inspection mode steps down to `tier1OfficialVectors` whenever a non-exempt building lacks an
    occupation permit or was completed on 29 February, and never exceeds `tier3Lean4Proved`. -/
theorem cap123_inspection_tier_stepdown_honesty (inp : InspectionInput) :
    let r := evalInspectionCore inp
    ((r.exempt = false ∧ inp.hasOccupationPermit = false) → r.verificationTier = .tier1OfficialVectors) ∧
    ((r.exempt = false ∧ inp.completedDate.month = 2 ∧ inp.completedDate.day = 29) →
      r.verificationTier = .tier1OfficialVectors) ∧
    ((r.hasNoPermitNote = false ∧ r.hasLeapDayNote = false) →
      r.verificationTier = .tier3Lean4Proved) ∧
    r.verificationTier.rank ≤ VerificationTier.tier3Lean4Proved.rank := by
  unfold evalInspectionCore
  dsimp only
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro ⟨hNotEx, hNoPerm⟩
    simp only [hNotEx, hNoPerm, Bool.not_false, Bool.true_and, Bool.true_or, ↓reduceIte]
  · intro ⟨hNotEx, hm, hd⟩
    simp only [hNotEx, hm, hd, Bool.not_false, Bool.true_and, beq_self_eq_true, Bool.or_true, ↓reduceIte]
  · intro ⟨h1, h2⟩
    simp only [h1, h2, Bool.false_or, Bool.false_eq_true, ↓reduceIte]
  · by_cases h : ((!((match inp.exemption? with
        | some ex => some ex.reasonText
        | none =>
          if inp.buildingUse == BuildingUse.domestic && decide (inp.storeys ≤ exemptDomesticMaxStoreys) then
            some "Cap. 123 s. 30A: a domestic building not exceeding 3 storeys."
          else none).isSome) && !inp.hasOccupationPermit) ||
        (!((match inp.exemption? with
        | some ex => some ex.reasonText
        | none =>
          if inp.buildingUse == BuildingUse.domestic && decide (inp.storeys ≤ exemptDomesticMaxStoreys) then
            some "Cap. 123 s. 30A: a domestic building not exceeding 3 storeys."
          else none).isSome) && inp.completedDate.month == 2 && inp.completedDate.day == 29)) = true
    · rw [ite_eq_left h]; decide
    · rw [ite_eq_right h]; decide

/-- `addMonths` always yields a calendar-valid date with exact month index and day clamped to `d.day`. -/
theorem cap123_add_months_valid_and_clamped (d : YMD) (months : Nat) :
    let r := addMonths d months
    r.year * 12 + (r.month - 1) = d.year * 12 + (d.month - 1) + months ∧
      1 ≤ r.month ∧ r.month ≤ 12 ∧
      r.day ≤ d.day ∧
      r.day ≤ daysInMonth r.year r.month := by
  unfold addMonths
  dsimp only
  have hMod : (d.year * 12 + (d.month - 1) + months) % 12 < 12 := Nat.mod_lt _ (by decide)
  have hDiv := Nat.div_add_mod (d.year * 12 + (d.month - 1) + months) 12
  refine ⟨by omega, by omega, by omega, Nat.min_le_left _ _, Nat.min_le_right _ _⟩

/-- In notice mode, `maxTotalFineCents = maxFineCents + days * maxDailyFineCents`, is monotone
    in `offenceDays`, and MBIS penalties strictly exceed MWIS penalties. -/
theorem cap123_notice_total_fine_conservation_and_mono
    (kind : NoticeKind) (noticeDate startDt : YMD) (d₁ d₂ : Nat) (hLe : d₁ ≤ d₂) :
    let r₁ := evalNoticeCore { noticeKind := kind, noticeDate := noticeDate, offence? := some (d₁, startDt), penaltyNoticeDate? := none }
    let r₂ := evalNoticeCore { noticeKind := kind, noticeDate := noticeDate, offence? := some (d₂, startDt), penaltyNoticeDate? := none }
    (∃ t₁ t₂, r₁.maxTotalFineCents = some t₁ ∧ r₂.maxTotalFineCents = some t₂ ∧
      t₁ = r₁.maxFineCents + d₁ * r₁.maxDailyFineCents ∧
      t₂ = r₂.maxFineCents + d₂ * r₂.maxDailyFineCents ∧
      t₁ ≤ t₂) ∧
    windowMaxFineCents < buildingMaxFineCents ∧
    windowMaxDailyFineCents < buildingMaxDailyFineCents := by
  unfold evalNoticeCore
  dsimp only
  refine ⟨⟨_, _, rfl, rfl, rfl, rfl, ?_⟩, by decide, by decide⟩
  exact Nat.add_le_add_left (Nat.mul_le_mul_right _ hLe) _

/-- Window fixed penalty (HK$1,500) applies iff `noticeKind` is a window notice, and the 21-day
    payment/dispute deadline equals `addDays served 21` whenever `penaltyNoticeDate? = some served`. -/
theorem cap123_window_fixed_penalty_iff (inp : NoticeInput) :
    let r := evalNoticeCore inp
    (r.fixedPenaltyCents = some windowFixedPenaltyCents ↔ inp.noticeKind.isWindow = true) ∧
    (∀ served, inp.penaltyNoticeDate? = some served →
      r.fixedPenaltyPayOrDisputeBy = some (addDays served windowFixedPenaltyDays)) := by
  unfold evalNoticeCore
  dsimp only
  constructor
  · cases inp.noticeKind <;> simp [NoticeKind.isWindow]
  · intro served hSrv
    simp [hSrv]

/-- Usual time-limit schedules are non-empty and strictly increasing in months within each notice kind. -/
theorem cap123_notice_time_limits_monotone :
    ∀ k : NoticeKind,
      k.timeLimitSpec ≠ [] ∧
      k.timeLimitSpec.Pairwise (fun a b => a.2 < b.2) := by
  intro k
  cases k <;> decide

/-- Notice mode steps down to `tier1OfficialVectors` for pre-`2024-06-01` notices or when
    `governingDate` exceeds `2027-03-31`, preserves `tier3Lean4Proved` inside `[2024-06-01, 2027-03-31]`,
    and never upgrades above `tier3Lean4Proved`. -/
theorem cap123_notice_tier_stepdown_honesty (noticeDate governingDate : YMD) :
    (noticeDate.toKey < timeLimitsCheckedFrom.toKey →
      noticeVerificationTier noticeDate governingDate = .tier1OfficialVectors) ∧
    (coveredUntilDate.toKey < governingDate.toKey →
      noticeVerificationTier noticeDate governingDate = .tier1OfficialVectors) ∧
    ((timeLimitsCheckedFrom.toKey ≤ noticeDate.toKey ∧ governingDate.toKey ≤ coveredUntilDate.toKey) →
      noticeVerificationTier noticeDate governingDate = .tier3Lean4Proved) ∧
    (noticeVerificationTier noticeDate governingDate).rank ≤ VerificationTier.tier3Lean4Proved.rank := by
  unfold noticeVerificationTier
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hEarly
    rw [ite_eq_left hEarly]
    unfold stepDownIfPast
    cases buildingSafetySchedule.inCoverage governingDate <;> rfl
  · intro hPast
    exact stepDownIfPast_tier1_when_outside_coverage buildingSafetySchedule governingDate _ (Or.inl hPast)
  · intro ⟨hLo, hHi⟩
    rw [ite_eq_right (Nat.not_lt.mpr hLo)]
    exact stepDownIfPast_preserves_in_coverage buildingSafetySchedule governingDate .tier3Lean4Proved
      (fun _ h => by cases h) hHi
  · by_cases hEarly : noticeDate.toKey < timeLimitsCheckedFrom.toKey
    · rw [ite_eq_left hEarly]
      exact Nat.le_trans (stepDownIfPast_never_upgrades buildingSafetySchedule governingDate .tier1OfficialVectors) (by decide)
    · rw [ite_eq_right hEarly]
      exact stepDownIfPast_never_upgrades buildingSafetySchedule governingDate .tier3Lean4Proved

/-- Under Cap. 572 ss. 3-4, non-domestic buildings, Cap. 121 buildings, domestic buildings with
    at most 3 domestic storeys, and composite buildings whose non-domestic part is wholly industrial
    or storage are all out of scope with empty requirements. -/
theorem cap572_exclusions_out_of_scope (inp : FireSafetyInput) :
    (inp.buildingUse = .nonDomestic ∨
      inp.builtUnderCap121 = true ∨
      (inp.buildingUse = .domestic ∧ ∃ s, inp.domesticStoreys? = some s ∧ s ≤ exemptDomesticMaxStoreys) ∨
      (inp.buildingUse = .composite ∧ inp.nonDomesticPartAllIndustrial? = some true)) →
    let r := evalFireSafetyCore inp
    r.status = .outOfScope ∧ r.directionsPossible = some false ∧ r.requirements = [] := by
  intro hExcl
  have hScope : (evalFireScope inp).1 = .outOfScope ∧ (evalFireScope inp).2.1 = some false := by
    unfold evalFireScope
    rcases hExcl with hND | h121 | ⟨hDom, s, hs, hsLe⟩ | ⟨hComp, hInd⟩
    · simp [hND]
    · by_cases hND : inp.buildingUse = .nonDomestic
      · simp [hND]
      · simp [hND, h121]
    · by_cases h121 : inp.builtUnderCap121 = true
      · simp [hDom, h121]
      · simp [hDom, h121, hs, hsLe]
    · by_cases h121 : inp.builtUnderCap121 = true
      · simp [hComp, h121]
      · simp [hComp, h121, hInd]
  unfold evalFireSafetyCore
  cases hB : inp.breach? <;> simp [hScope.1, hScope.2, fireSafetyRequirements]

/-- For an eligible Cap. 572 building, either plans first submitted on or before `1987-03-01`
    or construction completed on or before `1987-03-01` brings the building in scope with non-empty
    schedule requirements. -/
theorem cap572_cutoff_plans_or_built_in_scope (inp : FireSafetyInput)
    (hUse : inp.buildingUse ≠ .nonDomestic)
    (h121 : inp.builtUnderCap121 = false)
    (hDomOk : ∀ s, inp.buildingUse = .domestic → inp.domesticStoreys? = some s → exemptDomesticMaxStoreys < s)
    (hCompOk : inp.buildingUse = .composite → inp.nonDomesticPartAllIndustrial? ≠ some true)
    (hIn : (∃ p, inp.plansFirstSubmittedDate? = some p ∧ p.toKey ≤ fireSafetyCutoff.toKey) ∨
           (∃ b, inp.constructedDate? = some b ∧ b.toKey ≤ fireSafetyCutoff.toKey)) :
    let r := evalFireSafetyCore inp
    r.status = .inScope ∧ r.directionsPossible = some true ∧ r.requirements ≠ [] := by
  have hDomF : (inp.buildingUse == .domestic &&
      (match inp.domesticStoreys? with | some s => decide (s ≤ exemptDomesticMaxStoreys) | none => false)) = false := by
    cases hU : inp.buildingUse
    · simp only [beq_self_eq_true, Bool.true_and]
      cases hS : inp.domesticStoreys? with
      | none => rfl
      | some s =>
        have hGt := hDomOk s hU hS
        exact decide_eq_false (Nat.not_le.mpr hGt)
    · rfl
    · rfl
  have hCompF : (inp.buildingUse == .composite && inp.nonDomesticPartAllIndustrial?.getD false) = false := by
    cases hU : inp.buildingUse
    · rfl
    · simp only [beq_self_eq_true, Bool.true_and]
      cases hI : inp.nonDomesticPartAllIndustrial? with
      | none => rfl
      | some b =>
        cases b
        · rfl
        · exact absurd hI (hCompOk hU)
    · rfl
  have hScope : (evalFireScope inp).1 = .inScope ∧ (evalFireScope inp).2.1 = some true := by
    unfold evalFireScope
    have hBeqND : (inp.buildingUse == .nonDomestic) = false := beq_false_of_ne hUse
    simp only [hBeqND, Bool.false_eq_true, ↓reduceIte, h121, hDomF, hCompF]
    rcases hIn with ⟨p, hp, hpLe⟩ | ⟨b, hb, hbLe⟩
    · simp [hp, hpLe]
    · cases hP : inp.plansFirstSubmittedDate? with
      | none => simp [hb, hbLe]
      | some p =>
        by_cases hpLe : p.toKey ≤ fireSafetyCutoff.toKey
        · simp [hpLe]
        · simp [hpLe, hb, hbLe]
  have hReqs : fireSafetyRequirements inp.buildingUse (some true) ≠ [] := by
    unfold fireSafetyRequirements
    cases inp.buildingUse <;> simp
  unfold evalFireSafetyCore
  cases hB : inp.breach? <;> simp [hScope.1, hScope.2, hReqs]

/-- For an eligible Cap. 572 building constructed strictly after `1987-03-01`, omitting plans
    yields `plansDateNeeded` while plans submitted strictly after `1987-03-01` yield `outOfScope`. -/
theorem cap572_cutoff_after_1987_03_01 (inp : FireSafetyInput) (built : YMD)
    (hUse : inp.buildingUse ≠ .nonDomestic)
    (h121 : inp.builtUnderCap121 = false)
    (hDomOk : ∀ s, inp.buildingUse = .domestic → inp.domesticStoreys? = some s → exemptDomesticMaxStoreys < s)
    (hCompOk : inp.buildingUse = .composite → inp.nonDomesticPartAllIndustrial? ≠ some true)
    (hBuilt : inp.constructedDate? = some built)
    (hAfter : fireSafetyCutoff.toKey < built.toKey) :
    (inp.plansFirstSubmittedDate? = none →
      (evalFireSafetyCore inp).status = .plansDateNeeded ∧
      (evalFireSafetyCore inp).directionsPossible = none ∧
      (evalFireSafetyCore inp).requirements = []) ∧
    (∀ p, inp.plansFirstSubmittedDate? = some p → fireSafetyCutoff.toKey < p.toKey →
      (evalFireSafetyCore inp).status = .outOfScope ∧
      (evalFireSafetyCore inp).directionsPossible = some false ∧
      (evalFireSafetyCore inp).requirements = []) := by
  have hDomF : (inp.buildingUse == .domestic &&
      (match inp.domesticStoreys? with | some s => decide (s ≤ exemptDomesticMaxStoreys) | none => false)) = false := by
    cases hU : inp.buildingUse
    · simp only [beq_self_eq_true, Bool.true_and]
      cases hS : inp.domesticStoreys? with
      | none => rfl
      | some s => exact decide_eq_false (Nat.not_le.mpr (hDomOk s hU hS))
    · rfl
    · rfl
  have hCompF : (inp.buildingUse == .composite && inp.nonDomesticPartAllIndustrial?.getD false) = false := by
    cases hU : inp.buildingUse
    · rfl
    · simp only [beq_self_eq_true, Bool.true_and]
      cases hI : inp.nonDomesticPartAllIndustrial? with
      | none => rfl
      | some b =>
        cases b
        · rfl
        · exact absurd hI (hCompOk hU)
    · rfl
  have hBeqND : (inp.buildingUse == .nonDomestic) = false := beq_false_of_ne hUse
  have hNotBuiltLe : ¬ (built.toKey ≤ fireSafetyCutoff.toKey) := Nat.not_le.mpr hAfter
  constructor
  · intro hNoPlans
    have hScope : (evalFireScope inp).1 = .plansDateNeeded ∧ (evalFireScope inp).2.1 = none := by
      unfold evalFireScope
      simp [hBeqND, h121, hDomF, hCompF, hNoPlans, hBuilt, hNotBuiltLe]
    unfold evalFireSafetyCore
    cases inp.breach? <;> simp [hScope.1, hScope.2, fireSafetyRequirements]
  · intro p hPlans hpAfter
    have hNotPlanLe : ¬ (p.toKey ≤ fireSafetyCutoff.toKey) := Nat.not_le.mpr hpAfter
    have hScope : (evalFireScope inp).1 = .outOfScope ∧ (evalFireScope inp).2.1 = some false := by
      unfold evalFireScope
      simp [hBeqND, h121, hDomF, hCompF, hPlans, hBuilt, hNotPlanLe, hNotBuiltLe]
    unfold evalFireSafetyCore
    cases inp.breach? <;> simp [hScope.1, hScope.2, fireSafetyRequirements]

/-- Cap. 572 penalty regime routing around `2024-12-13` (Ord. No. 32 of 2024):
    pure pre-cutoff failures use old rates, pure post-cutoff failures use new rates,
    and spanning failures mix old base fine with new daily rate and raise `hasTransitionNote`. -/
theorem cap572_fire_penalty_regime_routing (b : FireSafetyBreachInput) (hPos : 0 < b.failureDays) :
    let r := evalFireBreach b
    (toDayNum b.failureStartDate + (b.failureDays - 1) < toDayNum fireSafetyPenaltyCutoff →
      r.oldDays = b.failureDays ∧
      r.maxFineCents = b.breach.oldFineCents ∧
      r.maxDailyFineCents = b.breach.oldDailyCents ∧
      r.hasTransitionNote = false) ∧
    (toDayNum fireSafetyPenaltyCutoff ≤ toDayNum b.failureStartDate →
      r.oldDays = 0 ∧
      r.maxFineCents = b.breach.newFineCents ∧
      r.maxDailyFineCents = b.breach.newDailyCents ∧
      r.hasTransitionNote = false) ∧
    ((0 < r.oldDays ∧ r.oldDays < b.failureDays) →
      r.maxFineCents = b.breach.oldFineCents ∧
      r.maxDailyFineCents = b.breach.newDailyCents ∧
      r.hasTransitionNote = true) := by
  unfold evalFireBreach
  dsimp only
  refine ⟨?_, ?_, ?_⟩
  · intro hPre
    have hOldEq : min b.failureDays (toDayNum fireSafetyPenaltyCutoff - toDayNum b.failureStartDate) = b.failureDays := by
      omega
    simp [hOldEq, hPos]
  · intro hPost
    have hDiffZero : toDayNum fireSafetyPenaltyCutoff - toDayNum b.failureStartDate = 0 := by
      omega
    simp [hDiffZero, hPos]
  · intro ⟨hOldPos, hOldLt⟩
    simp [hOldPos, hOldLt]

/-- Cap. 572 total fine decomposes exactly as `maxFine + oldDays * oldDaily + newDays * newDaily`,
    is monotonically non-decreasing in `failureDays`, and compliance orders strictly double
    direction penalties at every regime. -/
theorem cap572_fire_total_fine_decomposition_and_order
    (breach : BreachKind) (startDt : YMD) (d₁ d₂ : Nat) (hPos : 0 < d₁) (hLe : d₁ ≤ d₂) :
    let r₁ := evalFireBreach { breach := breach, failureStartDate := startDt, failureDays := d₁ }
    let r₂ := evalFireBreach { breach := breach, failureStartDate := startDt, failureDays := d₂ }
    r₁.maxTotalFineCents =
      r₁.maxFineCents + r₁.oldDays * breach.oldDailyCents + (d₁ - r₁.oldDays) * breach.newDailyCents ∧
    r₁.maxTotalFineCents ≤ r₂.maxTotalFineCents ∧
    BreachKind.complianceOrder.oldFineCents = 2 * BreachKind.direction.oldFineCents ∧
    BreachKind.complianceOrder.oldDailyCents = 2 * BreachKind.direction.oldDailyCents ∧
    BreachKind.complianceOrder.newFineCents = 2 * BreachKind.direction.newFineCents ∧
    BreachKind.complianceOrder.newDailyCents = 2 * BreachKind.direction.newDailyCents := by
  unfold evalFireBreach
  dsimp only
  refine ⟨rfl, ?_, by decide, by decide, by decide, by decide⟩
  let c := toDayNum fireSafetyPenaltyCutoff - toDayNum startDt
  change (if min d₁ c > 0 then breach.oldFineCents else breach.newFineCents) +
      min d₁ c * breach.oldDailyCents + (d₁ - min d₁ c) * breach.newDailyCents ≤
    (if min d₂ c > 0 then breach.oldFineCents else breach.newFineCents) +
      min d₂ c * breach.oldDailyCents + (d₂ - min d₂ c) * breach.newDailyCents
  have hFineEq : (if min d₁ c > 0 then breach.oldFineCents else breach.newFineCents) =
      (if min d₂ c > 0 then breach.oldFineCents else breach.newFineCents) := by
    by_cases hc : c > 0
    · simp [show min d₁ c > 0 by omega, show min d₂ c > 0 by omega]
    · simp [show ¬(min d₁ c > 0) by omega, show ¬(min d₂ c > 0) by omega]
  rw [hFineEq]
  have hStep : min d₁ c * breach.oldDailyCents + (d₁ - min d₁ c) * breach.newDailyCents ≤
      min d₂ c * breach.oldDailyCents + (d₂ - min d₂ c) * breach.newDailyCents := by
    by_cases h1 : d₁ ≤ c
    · rw [Nat.min_eq_left h1]
      simp only [Nat.sub_self, Nat.zero_mul, Nat.add_zero]
      by_cases h2 : d₂ ≤ c
      · rw [Nat.min_eq_left h2]
        simp only [Nat.sub_self, Nat.zero_mul, Nat.add_zero]
        exact Nat.mul_le_mul_right _ hLe
      · rw [Nat.min_eq_right (Nat.le_of_not_le h2)]
        exact Nat.le_trans (Nat.mul_le_mul_right _ h1) (Nat.le_add_right _ _)
    · have h1gt : c ≤ d₁ := Nat.le_of_not_le h1
      have h2gt : c ≤ d₂ := Nat.le_trans h1gt hLe
      rw [Nat.min_eq_right h1gt, Nat.min_eq_right h2gt]
      exact Nat.add_le_add_left (Nat.mul_le_mul_right _ (Nat.sub_le_sub_right hLe c)) _
  rw [Nat.add_assoc, Nat.add_assoc]
  exact Nat.add_le_add_left hStep _

/-- Cap. 572 steps down to `tier1OfficialVectors` whenever a breach spans `2024-12-13` or ends
    after `2027-03-31`, stays at `tier3Lean4Proved` without a breach, and never upgrades above Tier 3. -/
theorem cap572_fire_tier_stepdown_honesty (inp : FireSafetyInput) :
    let r := evalFireSafetyCore inp
    (inp.breach? = none →
      r.verificationTier = .tier3Lean4Proved ∧ r.scheduleCoverageComplete = none) ∧
    (∀ b, inp.breach? = some b →
      ((evalFireBreach b).hasTransitionNote = true ∨
        coveredUntilDate.toKey < (evalFireBreach b).lastDayOfFailure.toKey) →
      r.verificationTier = .tier1OfficialVectors) ∧
    r.verificationTier.rank ≤ VerificationTier.tier3Lean4Proved.rank := by
  unfold evalFireSafetyCore
  cases hB : inp.breach? with
  | none =>
    dsimp only
    exact ⟨fun _ => ⟨rfl, rfl⟩, ⟨fun _ h _ => (nomatch h), Nat.le_refl _⟩⟩
  | some b =>
    dsimp only
    refine ⟨fun h => (nomatch h), ⟨?_, ?_⟩⟩
    · intro b' hb' hStep
      cases hb'
      rcases hStep with hTrans | hPast
      · rw [ite_eq_left hTrans]
        unfold stepDownIfPast
        cases buildingSafetySchedule.inCoverage (evalFireBreach b).lastDayOfFailure <;> rfl
      · exact stepDownIfPast_tier1_when_outside_coverage buildingSafetySchedule
          (evalFireBreach b).lastDayOfFailure _ (Or.inl hPast)
    · by_cases hTrans : (evalFireBreach b).hasTransitionNote = true
      · rw [ite_eq_left hTrans]
        exact Nat.le_trans (stepDownIfPast_never_upgrades buildingSafetySchedule
          (evalFireBreach b).lastDayOfFailure .tier1OfficialVectors) (by decide)
      · rw [ite_eq_right hTrans]
        exact stepDownIfPast_never_upgrades buildingSafetySchedule
          (evalFireBreach b).lastDayOfFailure .tier3Lean4Proved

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

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jScheme (s : SchemeResult) : String :=
  jObj [
    ("scheme", jStr s.scheme),
    ("section", jStr s.sectionRef),
    ("minimum_age_years", jNat s.minimumAgeYears),
    ("reaches_minimum_age_on", jStr s.reachesMinimumAgeOn.toISO),
    ("old_enough", jBool s.oldEnough),
    ("previous_notice", jStr s.previousNotice.toSlug),
    ("notice_possible", jBool s.noticePossible),
    ("notice_possible_from", jOptYmd s.noticePossibleFrom)
  ]

private def parseLastNoticePair
    (label : String)
    (dateStr compliedStr : String)
    (assessmentDate completedDate : YMD)
    (hasPermit : Bool)
    (isExempt : Bool)
    (minAgeYears : Nat) : Except String (Option (YMD × Bool)) := do
  let dateOpt ← parseOptDateBounded s!"last_{label}_notice_date" dateStr schemesInFullOpFrom.toKey lastDateKey
  let compOpt ← parseOptBoolStrict s!"last_{label}_notice_complied" compliedStr
  if dateOpt.isSome != compOpt.isSome then
    throw s!"Supply last_{label}_notice_date and last_{label}_notice_complied together."
  match dateOpt, compOpt with
  | none, none => .ok none
  | some lastDt, some complied =>
    if lastDt.toKey > assessmentDate.toKey then
      throw s!"last_{label}_notice_date is after assessment_date."
    if isExempt then
      throw s!"last_{label}_notice_date does not fit a building outside Part 2A."
    let oldEnoughOn := addYearsWithLeap completedDate minAgeYears 3 1
    if hasPermit && lastDt.toKey < oldEnoughOn.toKey then
      throw s!"last_{label}_notice_date is before the building was {minAgeYears} years old."
    .ok (some (lastDt, complied))
  | _, _ => throw s!"Supply last_{label}_notice_date and last_{label}_notice_complied together."

/--
  CLI:
  `hk-rules cap123-safety inspection <assessment_date> <building_use> <storeys> <completed_date> <has_op> <exemption|-> <last_b_date|-> <last_b_comp|-> <last_w_date|-> <last_w_comp|->`
-/
private def evalInspectionCli (args : List String) : Except String String :=
  match args with
  | [assessStr, useStr, storeysStr, compStr, permitStr, exStr, lbDateStr, lbCompStr, lwDateStr, lwCompStr] => do
    let assess ← parseDateBounded "assessment_date" assessStr schemesInFullOpFrom.toKey lastDateKey
    let use ←
      match parseBuildingUse useStr with
      | some u => .ok u
      | none => .error s!"Invalid building_use: {useStr}"
    let storeys ← parseNatBounded "storeys" storeysStr 1 maxStoreys
    let comp ← parseDateBounded "completed_date" compStr minGeneralDateKey lastDateKey
    let permit ← parseBoolStrict "has_occupation_permit" permitStr
    if comp.toKey > assess.toKey then
      throw "completed_date is after assessment_date."
    let exOpt ←
      if exStr == "-" then .ok none
      else
        match parseExemption exStr with
        | some e =>
          if e == .ntCertificateOfExemption && storeys > certOfExemptionMaxStoreys then
            throw "A certificate of exemption does not count for a building of more than 3 storeys."
          .ok (some e)
        | none => .error s!"Invalid exemption: {exStr}"
    let isExempt := exOpt.isSome || (use == .domestic && storeys ≤ exemptDomesticMaxStoreys)
    let lbOpt ← parseLastNoticePair "building" lbDateStr lbCompStr assess comp permit isExempt buildingMinAgeYears
    let lwOpt ← parseLastNoticePair "window" lwDateStr lwCompStr assess comp permit isExempt windowMinAgeYears
    let r := evalInspectionCore {
      assessmentDate := assess
      buildingUse := use
      storeys := storeys
      completedDate := comp
      hasOccupationPermit := permit
      exemption? := exOpt
      lastBuildingNotice? := lbOpt
      lastWindowNotice? := lwOpt
    }
    let theorems := if r.verificationTier == .tier3Lean4Proved then inspectionLeanTheorems else []
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "inspection"),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr ruleIdInspection),
      ("section", jStr sectionInspection),
      ("assessment_date", jStr r.assessmentDate.toISO),
      ("exempt", jBool r.exempt),
      ("exempt_reason", jOptStr r.exemptReason),
      ("building_inspection", jScheme r.buildingInspection),
      ("window_inspection", jScheme r.windowInspection)
    ])
  | _ => .error "Usage: hk-rules cap123-safety inspection <assessment_date> <building_use> <storeys> <completed_date> <has_op> <exemption|-> <last_b_date|-> <last_b_comp|-> <last_w_date|-> <last_w_comp|->"

/--
  CLI:
  `hk-rules cap123-safety notice <notice_kind> <notice_date> <offence_days|-> <offence_start_date|-> <penalty_notice_date|->`
-/
private def evalNoticeCli (args : List String) : Except String String :=
  match args with
  | [kindStr, dateStr, offDaysStr, offStartStr, penDateStr] => do
    let kind ←
      match parseNoticeKind kindStr with
      | some k => .ok k
      | none => .error s!"Invalid notice_kind: {kindStr}"
    let nDate ← parseDateBounded "notice_date" dateStr schemesInFullOpFrom.toKey lastDateKey
    let offDaysOpt ← parseOptNatBounded "offence_days" offDaysStr 0 maxDays
    let offStartOpt ← parseOptDateBounded "offence_start_date" offStartStr minGeneralDateKey lastDateKey
    if offDaysOpt.isSome != offStartOpt.isSome then
      throw "Supply offence_days and offence_start_date together."
    let offOpt ←
      match offDaysOpt, offStartOpt with
      | none, none => .ok none
      | some d, some s =>
        if s.toKey ≤ nDate.toKey then
          throw "offence_start_date must be after notice_date."
        let endDt := addDays s (max d 1 - 1)
        if endDt.toKey > lastDateKey then
          throw "The offence must end by 2099-12-31."
        .ok (some (d, s))
      | _, _ => throw "Supply offence_days and offence_start_date together."
    let penOpt ← parseOptDateBounded "penalty_notice_date" penDateStr minGeneralDateKey lastDateKey
    match penOpt with
    | none => pure ()
    | some served =>
      if !kind.isWindow then
        throw "penalty_notice_date applies only to a window notice."
      if served.toKey ≤ nDate.toKey then
        throw "penalty_notice_date must be after notice_date."
    let r := evalNoticeCore {
      noticeKind := kind
      noticeDate := nDate
      offence? := offOpt
      penaltyNoticeDate? := penOpt
    }
    let theorems := if r.verificationTier == .tier3Lean4Proved then noticeLeanTheorems else []
    let limitsJson := jObj (r.usualTimeLimits.map fun (step, m, dt) =>
      (step, jObj [("months", jNat m), ("last_date", jStr dt.toISO)]))
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("mode", jStr "notice"),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr r.ruleId),
      ("section", jStr r.sectionRef),
      ("notice_kind", jStr r.noticeKind.toSlug),
      ("notice_date", jStr r.noticeDate.toISO),
      ("usual_time_limits", limitsJson),
      ("who_inspects", jStr r.whoInspects),
      ("max_fine_cents", jNat r.maxFineCents),
      ("max_daily_fine_cents", jNat r.maxDailyFineCents),
      ("max_imprisonment_months", jNat r.maxImprisonmentMonths),
      ("schedule_coverage_complete", jBool r.scheduleCoverageComplete),
      ("schedule_covered_until", jStr coveredUntilDate.toISO)
    ]
    let withTotal :=
      match r.maxTotalFineCents with
      | some tf => baseFields ++ [("max_total_fine_cents", jNat tf)]
      | none => baseFields
    let withFixed :=
      match r.fixedPenaltyCents with
      | some fp => withTotal ++ [("fixed_penalty_cents", jNat fp)]
      | none => withTotal
    let withPayBy :=
      match r.fixedPenaltyPayOrDisputeBy with
      | some pb => withFixed ++ [("fixed_penalty_pay_or_dispute_by", jStr pb.toISO)]
      | none => withFixed
    .ok (jObj withPayBy)
  | _ => .error "Usage: hk-rules cap123-safety notice <notice_kind> <notice_date> <offence_days|-> <offence_start_date|-> <penalty_notice_date|->"

/--
  CLI:
  `hk-rules cap123-safety fire_safety <building_use> <domestic_storeys|-> <all_industrial|-> <built_under_cap121> <plans_date|-> <constructed_date|-> <breach|-> <failure_start|-> <failure_days|->`
-/
private def evalFireSafetyCli (args : List String) : Except String String :=
  match args with
  | [useStr, domStStr, indStr, cap121Str, plansStr, builtStr, breachStr, failStartStr, failDaysStr] => do
    let use ←
      match parseBuildingUse useStr with
      | some u => .ok u
      | none => .error s!"Invalid building_use: {useStr}"
    let domStOpt ← parseOptNatBounded "domestic_storeys" domStStr 0 maxStoreys
    let indOpt ← parseOptBoolStrict "non_domestic_part_all_industrial" indStr
    if domStOpt.isSome != (use == .domestic) then
      throw "Supply domestic_storeys for a domestic building, and only then."
    if indOpt.isSome != (use == .composite) then
      throw "Supply non_domestic_part_all_industrial for a composite building, and only then."
    let cap121 ← parseBoolStrict "built_under_cap121" cap121Str
    let plansOpt ← parseOptDateBounded "plans_first_submitted_date" plansStr minGeneralDateKey lastDateKey
    let builtOpt ← parseOptDateBounded "constructed_date" builtStr minGeneralDateKey lastDateKey
    let eligibleForCutoff :=
      use != .nonDomestic && !cap121 &&
      !(use == .domestic && match domStOpt with | some s => s ≤ exemptDomesticMaxStoreys | none => false) &&
      !(use == .composite && indOpt.getD false)
    let plansByCutoff :=
      match plansOpt with
      | some p => p.toKey ≤ fireSafetyCutoff.toKey
      | none => false
    if eligibleForCutoff && !plansByCutoff && builtOpt.isNone then
      throw "constructed_date is required unless plans were first submitted on or before 1987-03-01."
    let breachEnumOpt ←
      if breachStr == "-" then .ok none
      else
        match parseBreachKind breachStr with
        | some bk => .ok (some bk)
        | none => .error s!"Invalid breach: {breachStr}"
    let failStartOpt ← parseOptDateBounded "failure_start_date" failStartStr fireSafetyInOpFrom.toKey lastDateKey
    let failDaysOpt ← parseOptNatBounded "failure_days" failDaysStr 1 maxDays
    let presentCount :=
      (if breachEnumOpt.isSome then 1 else 0) +
      (if failStartOpt.isSome then 1 else 0) +
      (if failDaysOpt.isSome then 1 else 0)
    if presentCount != 0 && presentCount != 3 then
      throw "Supply breach, failure_start_date and failure_days together."
    let scopeInp : FireSafetyInput := {
      buildingUse := use
      domesticStoreys? := domStOpt
      nonDomesticPartAllIndustrial? := indOpt
      builtUnderCap121 := cap121
      plansFirstSubmittedDate? := plansOpt
      constructedDate? := builtOpt
      breach? := none
    }
    let (_, applies, _) := evalFireScope scopeInp
    let breachInpOpt ←
      match breachEnumOpt, failStartOpt, failDaysOpt with
      | none, none, none => .ok none
      | some bk, some fs, some fd =>
        if applies != some true then
          throw "breach applies only to a building within Cap. 572."
        let last := addDays fs (fd - 1)
        if last.toKey > lastDateKey then
          throw "The failure must end by 2099-12-31."
        .ok (some { breach := bk, failureStartDate := fs, failureDays := fd })
      | _, _, _ => throw "Supply breach, failure_start_date and failure_days together."
    let r := evalFireSafetyCore { scopeInp with breach? := breachInpOpt }
    let theorems := if r.verificationTier == .tier3Lean4Proved then fireSafetyLeanTheorems else []
    let reqsJson := jArr (r.requirements.map fun row =>
      jObj [("part", jStr row.part), ("who", jStr row.who), ("schedule", jStr row.schedule)])
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("mode", jStr "fire_safety"),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (theorems.map jStr)),
      ("rule_id", jStr ruleIdFireSafety),
      ("section", jStr sectionFireSafety),
      ("status", jStr r.status.toSlug),
      ("directions_possible", jOptBool r.directionsPossible),
      ("reason", jStr r.reason),
      ("requirements", reqsJson)
    ]
    let allFields :=
      match r.breachResult, r.scheduleCoverageComplete with
      | some br, some cov =>
        baseFields ++ [
          ("breach", jStr br.breach.toSlug),
          ("last_day_of_failure", jStr br.lastDayOfFailure.toISO),
          ("max_fine_cents", jNat br.maxFineCents),
          ("max_daily_fine_cents", jNat br.maxDailyFineCents),
          ("max_total_fine_cents", jNat br.maxTotalFineCents),
          ("schedule_coverage_complete", jBool cov),
          ("schedule_covered_until", jStr coveredUntilDate.toISO)
        ]
      | _, _ => baseFields
    .ok (jObj allFields)
  | _ => .error "Usage: hk-rules cap123-safety fire_safety <building_use> <domestic_storeys|-> <all_industrial|-> <built_under_cap121> <plans_date|-> <constructed_date|-> <breach|-> <failure_start|-> <failure_days|->"

def evalCap123Cli (args : List String) : Except String String :=
  match args with
  | "inspection" :: rest => evalInspectionCli rest
  | "notice" :: rest => evalNoticeCli rest
  | "fire_safety" :: rest => evalFireSafetyCli rest
  | _ => .error "Usage: hk-rules cap123-safety <inspection|notice|fire_safety> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runCap123Cli (args : List String) : IO UInt32 :=
  runCli (evalCap123Cli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap123-safety", runCap123Cli)
]

end HKRules.Rules.Cap123.BuildingSafety
