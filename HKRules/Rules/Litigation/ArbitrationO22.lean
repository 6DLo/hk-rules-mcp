/-
  HKRules.Rules.Litigation.ArbitrationO22
  Clean-room formalization of Hong Kong Arbitration Ordinance (Cap. 609)
  procedural deadlines (with Cap. 4A O. 3 r. 4 / Cap. 1 s. 71(1A) court-office
  Saturday/Sunday/holiday rollover and Art. 34(3) disposal clock),
  RHC Cap. 4A O. 73 r. 10(6) enforcement set-aside, and RHC/RDC Order 22
  rr. 23-24 sanctioned offer windows, trigger rules (r. 24 strict >, r. 23 <=),
  and integer-cent ACT/365 enhanced-interest ceilings.
  Pure integer arithmetic only; zero non-integer numeric types or unproven assumptions.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Litigation.ArbitrationO22

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants -/

def cap609Cutoff : YMD := { year := 2011, month := 6, day := 1 }
def o22CjrCutoff : YMD := { year := 2009, month := 4, day := 2 }
def lastAllowedDate : YMD := { year := 2099, month := 12, day := 31 }

def maxCents : Nat := 100000000000000
def maxDays : Nat := 36500
def maxRateBps : Nat := 5000
def defaultJudgmentRateBps : Nat := 800
def enhancedUpliftBps : Nat := 1000
def acceptanceWindowDays : Nat := 28
def bpsDenominator : Nat := 10000
def daysPerYear : Nat := 365

def ruleIdArb : String := "cap609.arbitration_deadlines"
def ruleIdO22 : String := "rhc_rdc_o22.sanctioned_offer"

/-! ## Theorem Name Lists -/

def arbLeanTheorems : List String := [
  "HKRules.Rules.Litigation.ArbitrationO22.cap609_add_months_day_le_days_in_month",
  "HKRules.Rules.Litigation.ArbitrationO22.cap609_add_months_year_month_exact",
  "HKRules.Rules.Litigation.ArbitrationO22.cap609_action_deadline_positive",
  "HKRules.Rules.Litigation.ArbitrationO22.cap609_set_aside_uses_three_months",
  "HKRules.Rules.Litigation.ArbitrationO22.cap609_sch2_requires_opt_in",
  "HKRules.Rules.Litigation.ArbitrationO22.cap609_on_time_iff_filing_le_deadline",
  "HKRules.Rules.Litigation.ArbitrationO22.cap609_limit_values_exact",
  "HKRules.Rules.Litigation.ArbitrationO22.cap609_tribunal_never_rolls"
]

def o22LeanTheorems : List String := [
  "HKRules.Rules.Litigation.ArbitrationO22.o22_leave_required_iff_lt_28",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_no_latest_acceptance_when_lt_28",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_plaintiff_trigger_iff_gt",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_defendant_trigger_iff_le",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_defendant_never_gets_judgment_interest",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_untriggered_zero_interest",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_enhanced_interest_monotone_principal",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_enhanced_interest_monotone_days",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_enhanced_interest_monotone_rate",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_enhanced_rate_cap_when_triggered",
  "HKRules.Rules.Litigation.ArbitrationO22.o22_comparison_includes_interest_r24_excludes_it"
]

/-! ## Calendar & Court-Office Rollover Helpers -/

def addMonths (d : YMD) (months : Nat) : YMD :=
  let idx := d.year * 12 + (d.month - 1) + months
  let year := idx / 12
  let month := idx % 12 + 1
  { year := year, month := month, day := min d.day (daysInMonth year month) }

/-- Court offices are closed on Saturdays, Sundays, and gazetted general holidays (O. 3 r. 4; Cap. 1 s. 71(1A)). -/
def isCourtClosedDayNum (holDays : List Nat) (z : Nat) : Bool :=
  isSaturdayDay z || isSundayDay z || holDays.contains z

def rollCourtDayNum (holDays : List Nat) : Nat → Nat → Option (Nat × Nat)
  | 0, cur => if isCourtClosedDayNum holDays cur then none else some (cur, 0)
  | fuel + 1, cur =>
    if isCourtClosedDayNum holDays cur then
      match rollCourtDayNum holDays fuel (cur + 1) with
      | some (finalDay, steps) => some (finalDay, steps + 1)
      | none => none
    else
      some (cur, 0)

/-! ## Cap. 609 / RHC O. 73 Procedural Deadlines -/

inductive ActionType where
  | challengeArbitratorTribunal
  | challengeArbitratorCourt
  | challengeJurisdictionCourt
  | awardCorrectionAdditional
  | setAsideAward
  | setAsideEnforcementOrder
  | sch2QuestionOfLawAppeal
  deriving Repr, DecidableEq

def ActionType.toSlug : ActionType → String
  | .challengeArbitratorTribunal => "challenge_arbitrator_tribunal"
  | .challengeArbitratorCourt => "challenge_arbitrator_court"
  | .challengeJurisdictionCourt => "challenge_jurisdiction_court"
  | .awardCorrectionAdditional => "award_correction_additional"
  | .setAsideAward => "set_aside_award"
  | .setAsideEnforcementOrder => "set_aside_enforcement_order"
  | .sch2QuestionOfLawAppeal => "sch2_question_of_law_appeal"

def parseActionType : String → Option ActionType
  | "challenge_arbitrator_tribunal" => some .challengeArbitratorTribunal
  | "challenge_arbitrator_court" => some .challengeArbitratorCourt
  | "challenge_jurisdiction_court" => some .challengeJurisdictionCourt
  | "award_correction_additional" => some .awardCorrectionAdditional
  | "set_aside_award" => some .setAsideAward
  | "set_aside_enforcement_order" => some .setAsideEnforcementOrder
  | "sch2_question_of_law_appeal" => some .sch2QuestionOfLawAppeal
  | _ => none

def isCourtFiling : ActionType → Bool
  | .challengeArbitratorTribunal => false
  | .awardCorrectionAdditional => false
  | _ => true

def actionLimitValue : ActionType → Nat
  | .challengeArbitratorTribunal => 15
  | .challengeArbitratorCourt => 30
  | .challengeJurisdictionCourt => 30
  | .awardCorrectionAdditional => 30
  | .setAsideAward => 3
  | .setAsideEnforcementOrder => 14
  | .sch2QuestionOfLawAppeal => 30

def actionLimitUnit : ActionType → String
  | .setAsideAward => "months"
  | _ => "days"

def actionStatutoryRef : ActionType → String
  | .challengeArbitratorTribunal => "Cap. 609 s. 26 (Art. 13(2))"
  | .challengeArbitratorCourt => "Cap. 609 s. 26 (Art. 13(3))"
  | .challengeJurisdictionCourt => "Cap. 609 s. 34 (Art. 16(3))"
  | .awardCorrectionAdditional => "Cap. 609 s. 69 (Art. 33)"
  | .setAsideAward => "Cap. 609 s. 81 (Art. 34(3))"
  | .setAsideEnforcementOrder => "Cap. 4A O. 73 r. 10(6)"
  | .sch2QuestionOfLawAppeal => "Cap. 609 Sch. 2 s. 6; Cap. 4A O. 73 r. 5(2)"

def actionAvailable (a : ActionType) (sch2OptedIn : Bool) : Bool :=
  match a with
  | .sch2QuestionOfLawAppeal => sch2OptedIn
  | _ => true

def deadlineForAction (a : ActionType) (anchorDate : YMD) : YMD :=
  match a with
  | .setAsideAward => addMonths anchorDate 3
  | other => addDays anchorDate (actionLimitValue other)

def effectiveCourtDeadline (holDays : List Nat) (a : ActionType) (raw : YMD) : YMD × Nat :=
  if !isCourtFiling a then
    (raw, 0)
  else
    let fuel := 2 * holDays.length + 14
    match rollCourtDayNum holDays fuel (toDayNum raw) with
    | some (effNum, steps) => (fromDayNum effNum, steps)
    | none => (raw, 0)

structure ArbDeadlineResult where
  actionType : ActionType
  statutoryRef : String
  courtFiling : Bool
  eventDate : YMD
  art33DisposalDate? : Option YMD
  anchorDate : YMD
  filingDate? : Option YMD
  sch2OptedIn : Bool
  available : Bool
  limitValue : Nat
  limitUnit : String
  rawDeadlineDate? : Option YMD
  deadlineDate? : Option YMD
  rolloverDays : Nat
  onTime? : Option Bool
  daysRemainingOrOverdue? : Option Int
  reasonCode : String
  deriving Repr, DecidableEq

def evalArbDeadlinesCore
    (a : ActionType)
    (eventDate : YMD)
    (filingDate? : Option YMD)
    (sch2OptedIn : Bool)
    (art33DisposalDate? : Option YMD := none)
    (holDays : List Nat := []) : ArbDeadlineResult :=
  let courtFiling := isCourtFiling a
  let anchor := art33DisposalDate?.getD eventDate
  let avail := actionAvailable a sch2OptedIn
  if !avail then
    {
      actionType := a
      statutoryRef := actionStatutoryRef a
      courtFiling := courtFiling
      eventDate := eventDate
      art33DisposalDate? := art33DisposalDate?
      anchorDate := anchor
      filingDate? := filingDate?
      sch2OptedIn := sch2OptedIn
      available := false
      limitValue := actionLimitValue a
      limitUnit := actionLimitUnit a
      rawDeadlineDate? := none
      deadlineDate? := none
      rolloverDays := 0
      onTime? := none
      daysRemainingOrOverdue? := none
      reasonCode := "sch2_not_opted_in"
    }
  else
    let rawDl := deadlineForAction a anchor
    let (dl, steps) := effectiveCourtDeadline holDays a rawDl
    let (onTime?, delta?) :=
      match filingDate? with
      | none => (none, none)
      | some f =>
        let dlNum := toDayNum dl
        let fNum := toDayNum f
        let diff : Int := Int.ofNat dlNum - Int.ofNat fNum
        (some (decide (fNum ≤ dlNum)), some diff)
    {
      actionType := a
      statutoryRef := actionStatutoryRef a
      courtFiling := courtFiling
      eventDate := eventDate
      art33DisposalDate? := art33DisposalDate?
      anchorDate := anchor
      filingDate? := filingDate?
      sch2OptedIn := sch2OptedIn
      available := true
      limitValue := actionLimitValue a
      limitUnit := actionLimitUnit a
      rawDeadlineDate? := some rawDl
      deadlineDate? := some dl
      rolloverDays := steps
      onTime? := onTime?
      daysRemainingOrOverdue? := delta?
      reasonCode := "eligible"
    }

/-! ## RHC / RDC Order 22 Sanctioned Offers -/

inductive CourtKind where
  | highCourt
  | districtCourt
  deriving Repr, DecidableEq

def CourtKind.toSlug : CourtKind → String
  | .highCourt => "high_court"
  | .districtCourt => "district_court"

def parseCourtKind : String → Option CourtKind
  | "high_court" => some .highCourt
  | "district_court" => some .districtCourt
  | _ => none

inductive OfferorKind where
  | plaintiffOffer
  | defendantOffer
  deriving Repr, DecidableEq

def OfferorKind.toSlug : OfferorKind → String
  | .plaintiffOffer => "plaintiff_offer"
  | .defendantOffer => "defendant_offer"

def parseOfferorKind : String → Option OfferorKind
  | "plaintiff_offer" => some .plaintiffOffer
  | "defendant_offer" => some .defendantOffer
  | _ => none

def o22StatutoryRef (court : CourtKind) (offeror : OfferorKind) : String :=
  match court, offeror with
  | .highCourt, .plaintiffOffer => "Cap. 4A O. 22 r. 24"
  | .highCourt, .defendantOffer => "Cap. 4A O. 22 r. 23"
  | .districtCourt, .plaintiffOffer => "Cap. 336H O. 22 r. 24"
  | .districtCourt, .defendantOffer => "Cap. 336H O. 22 r. 23"

def courtLeaveRequired (daysBeforeTrial : Nat) : Bool :=
  decide (daysBeforeTrial < acceptanceWindowDays)

/-- HK O. 22 r. 24(1) requires strictly greater (`>`); r. 23(1) requires `≤`. -/
def offerTriggered (offeror : OfferorKind) (offerCents comparisonJudgmentCents : Nat) : Bool :=
  match offeror with
  | .plaintiffOffer => decide (comparisonJudgmentCents > offerCents)
  | .defendantOffer => decide (comparisonJudgmentCents ≤ offerCents)

def enhancedRateBpsCap (triggered : Bool) (judgmentRateBps : Nat) : Nat :=
  if triggered then judgmentRateBps + enhancedUpliftBps else 0

def enhancedInterestCeilingCents (principalCents judgmentRateBps daysPostExpiry : Nat) : Nat :=
  (principalCents * (judgmentRateBps + enhancedUpliftBps) * daysPostExpiry) / (bpsDenominator * daysPerYear)

structure O22Result where
  court : CourtKind
  offeror : OfferorKind
  statutoryRef : String
  sanctionedPaymentRequired : Bool
  offerDate : YMD
  latestAcceptanceDate? : Option YMD
  daysBeforeTrial : Nat
  courtLeaveRequiredToAccept : Bool
  offerCents : Nat
  judgmentCents : Nat
  judgmentInterestCents : Nat
  comparisonJudgmentCents : Nat
  triggered : Bool
  indemnityCostsEligible : Bool
  judgmentRateBps : Nat
  enhancedRateBpsCap : Nat
  daysPostExpiry : Nat
  costsPrincipalCents : Nat
  enhancedInterestOnJudgmentCents : Nat
  enhancedInterestOnCostsCents : Nat
  totalEnhancedInterestCeilingCents : Nat
  deriving Repr, DecidableEq

def evalO22Core
    (court : CourtKind)
    (offeror : OfferorKind)
    (offerDate : YMD)
    (offerCents judgmentCents judgmentInterestCents daysBeforeTrial judgmentRateBps daysPostExpiry costsPrincipalCents : Nat) :
    O22Result :=
  let leaveReq := courtLeaveRequired daysBeforeTrial
  let latestAcc? := if leaveReq then none else some (addDays offerDate acceptanceWindowDays)
  let compCents := judgmentCents + judgmentInterestCents
  let trig := offerTriggered offeror offerCents compCents
  let rateCap := enhancedRateBpsCap trig judgmentRateBps
  let intJudgment :=
    match offeror with
    | .plaintiffOffer =>
      if trig then enhancedInterestCeilingCents judgmentCents judgmentRateBps daysPostExpiry else 0
    | .defendantOffer => 0
  let intCosts :=
    if trig then enhancedInterestCeilingCents costsPrincipalCents judgmentRateBps daysPostExpiry else 0
  {
    court := court
    offeror := offeror
    statutoryRef := o22StatutoryRef court offeror
    sanctionedPaymentRequired := offeror == .defendantOffer
    offerDate := offerDate
    latestAcceptanceDate? := latestAcc?
    daysBeforeTrial := daysBeforeTrial
    courtLeaveRequiredToAccept := leaveReq
    offerCents := offerCents
    judgmentCents := judgmentCents
    judgmentInterestCents := judgmentInterestCents
    comparisonJudgmentCents := compCents
    triggered := trig
    indemnityCostsEligible := trig
    judgmentRateBps := judgmentRateBps
    enhancedRateBpsCap := rateCap
    daysPostExpiry := daysPostExpiry
    costsPrincipalCents := costsPrincipalCents
    enhancedInterestOnJudgmentCents := intJudgment
    enhancedInterestOnCostsCents := intCosts
    totalEnhancedInterestCeilingCents := intJudgment + intCosts
  }

/-! ## General Property & Statutory Constant Theorems -/

theorem cap609_cutoff_order : o22CjrCutoff.toKey < cap609Cutoff.toKey := by
  decide

theorem cap609_limit_values_exact :
    actionLimitValue .challengeArbitratorTribunal = 15 ∧
    actionLimitValue .challengeArbitratorCourt = 30 ∧
    actionLimitValue .challengeJurisdictionCourt = 30 ∧
    actionLimitValue .awardCorrectionAdditional = 30 ∧
    actionLimitValue .setAsideAward = 3 ∧
    actionLimitValue .setAsideEnforcementOrder = 14 ∧
    actionLimitValue .sch2QuestionOfLawAppeal = 30 := by
  decide

private theorem daysInMonth_pos (y m : Nat) (h1 : 1 ≤ m) (h2 : m ≤ 12) :
    1 ≤ daysInMonth y m := by
  have hm : m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
            m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  all_goals simp only [daysInMonth]
  all_goals try omega
  split <;> omega

theorem cap609_add_months_day_le_days_in_month (d : YMD) (months : Nat) (hd : 1 ≤ d.day) :
    1 ≤ (addMonths d months).day ∧
      1 ≤ (addMonths d months).month ∧
      (addMonths d months).month ≤ 12 ∧
      (addMonths d months).day ≤ daysInMonth (addMonths d months).year (addMonths d months).month := by
  simp only [addMonths]
  have hm1 : 1 ≤ (d.year * 12 + (d.month - 1) + months) % 12 + 1 := by omega
  have hm2 : (d.year * 12 + (d.month - 1) + months) % 12 + 1 ≤ 12 := by omega
  refine ⟨?_, hm1, hm2, Nat.min_le_right _ _⟩
  exact Nat.le_min.mpr ⟨hd, daysInMonth_pos _ _ hm1 hm2⟩

theorem cap609_add_months_year_month_exact (d : YMD) (months : Nat) (hm : 1 ≤ d.month) :
    (addMonths d months).year * 12 + ((addMonths d months).month - 1) =
      d.year * 12 + (d.month - 1) + months := by
  simp only [addMonths]
  omega

theorem cap609_action_deadline_positive (a : ActionType) :
    0 < actionLimitValue a := by
  cases a <;> decide

theorem cap609_set_aside_uses_three_months (d : YMD) :
    deadlineForAction .setAsideAward d = addMonths d 3 := by
  rfl

theorem cap609_sch2_requires_opt_in (d : YMD) (f : Option YMD) :
    (evalArbDeadlinesCore .sch2QuestionOfLawAppeal d f false).available = false ∧
      (evalArbDeadlinesCore .sch2QuestionOfLawAppeal d f false).deadlineDate? = none := by
  simp [evalArbDeadlinesCore, actionAvailable]

theorem cap609_tribunal_never_rolls (holDays : List Nat) (a : ActionType) (raw : YMD)
    (h : isCourtFiling a = false) :
    effectiveCourtDeadline holDays a raw = (raw, 0) := by
  simp [effectiveCourtDeadline, h]

theorem cap609_on_time_iff_filing_le_deadline
    (a : ActionType) (e f : YMD) (optIn : Bool) (art33? : Option YMD) (holDays : List Nat)
    (h : actionAvailable a optIn = true) :
    let r := evalArbDeadlinesCore a e (some f) optIn art33? holDays
    let dl := (effectiveCourtDeadline holDays a (deadlineForAction a (art33?.getD e))).1
    r.onTime? = some (decide (toDayNum f ≤ toDayNum dl)) ∧
    r.daysRemainingOrOverdue? = some (Int.ofNat (toDayNum dl) - Int.ofNat (toDayNum f)) := by
  simp [evalArbDeadlinesCore, h]

theorem o22_leave_required_iff_lt_28 (daysBeforeTrial : Nat) :
    courtLeaveRequired daysBeforeTrial = decide (daysBeforeTrial < 28) := by
  rfl

theorem o22_no_latest_acceptance_when_lt_28
    (court : CourtKind) (offeror : OfferorKind) (offerDate : YMD)
    (offerCents judgmentCents interestCents daysBeforeTrial rateBps daysPost costsCents : Nat)
    (h : daysBeforeTrial < 28) :
    (evalO22Core court offeror offerDate offerCents judgmentCents interestCents
      daysBeforeTrial rateBps daysPost costsCents).latestAcceptanceDate? = none := by
  simp [evalO22Core, courtLeaveRequired, acceptanceWindowDays, h]

theorem o22_plaintiff_trigger_iff_gt (offerCents comparisonJudgmentCents : Nat) :
    offerTriggered .plaintiffOffer offerCents comparisonJudgmentCents =
      decide (comparisonJudgmentCents > offerCents) := by
  rfl

theorem o22_defendant_trigger_iff_le (offerCents comparisonJudgmentCents : Nat) :
    offerTriggered .defendantOffer offerCents comparisonJudgmentCents =
      decide (comparisonJudgmentCents ≤ offerCents) := by
  rfl

theorem o22_defendant_never_gets_judgment_interest
    (court : CourtKind) (offerDate : YMD)
    (offerCents judgmentCents interestCents daysBeforeTrial rateBps daysPost costsCents : Nat) :
    (evalO22Core court .defendantOffer offerDate offerCents judgmentCents interestCents
      daysBeforeTrial rateBps daysPost costsCents).enhancedInterestOnJudgmentCents = 0 := by
  rfl

theorem o22_untriggered_zero_interest
    (court : CourtKind) (offeror : OfferorKind) (offerDate : YMD)
    (offerCents judgmentCents interestCents daysBeforeTrial rateBps daysPost costsCents : Nat)
    (h : offerTriggered offeror offerCents (judgmentCents + interestCents) = false) :
    let r := evalO22Core court offeror offerDate offerCents judgmentCents interestCents
      daysBeforeTrial rateBps daysPost costsCents
    r.totalEnhancedInterestCeilingCents = 0 ∧
      r.enhancedRateBpsCap = 0 ∧
      r.indemnityCostsEligible = false := by
  cases offeror <;> simp [evalO22Core, enhancedRateBpsCap, h]

theorem o22_comparison_includes_interest_r24_excludes_it
    (court : CourtKind) (offerDate : YMD)
    (offerCents judgmentCents interestCents daysBeforeTrial rateBps daysPost costsCents : Nat)
    (h : offerTriggered .plaintiffOffer offerCents (judgmentCents + interestCents) = true) :
    let r := evalO22Core court .plaintiffOffer offerDate offerCents judgmentCents interestCents
      daysBeforeTrial rateBps daysPost costsCents
    r.comparisonJudgmentCents = judgmentCents + interestCents ∧
      r.enhancedInterestOnJudgmentCents = enhancedInterestCeilingCents judgmentCents rateBps daysPost := by
  simp [evalO22Core, h]

theorem o22_enhanced_interest_monotone_principal
    (p1 p2 rateBps days : Nat) (h : p1 ≤ p2) :
    enhancedInterestCeilingCents p1 rateBps days ≤ enhancedInterestCeilingCents p2 rateBps days := by
  unfold enhancedInterestCeilingCents
  apply Nat.div_le_div_right
  apply Nat.mul_le_mul_right
  exact Nat.mul_le_mul_right _ h

theorem o22_enhanced_interest_monotone_days
    (p rateBps d1 d2 : Nat) (h : d1 ≤ d2) :
    enhancedInterestCeilingCents p rateBps d1 ≤ enhancedInterestCeilingCents p rateBps d2 := by
  unfold enhancedInterestCeilingCents
  apply Nat.div_le_div_right
  exact Nat.mul_le_mul_left _ h

theorem o22_enhanced_interest_monotone_rate
    (p r1 r2 days : Nat) (h : r1 ≤ r2) :
    enhancedInterestCeilingCents p r1 days ≤ enhancedInterestCeilingCents p r2 days := by
  unfold enhancedInterestCeilingCents
  apply Nat.div_le_div_right
  apply Nat.mul_le_mul_right
  apply Nat.mul_le_mul_left
  omega

theorem o22_enhanced_rate_cap_when_triggered (rateBps : Nat) :
    enhancedRateBpsCap true rateBps = rateBps + 1000 := by
  rfl

/-! ## Strict CLI Parsers & JSON Helpers -/

private def jInt (n : Int) : String :=
  toString n

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jOptInt : Option Int → String
  | some n => jInt n
  | none => "null"

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

private def isAllDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all Char.isDigit

private def parseNatStrict (field s : String) (lo hi : Nat) : Except String Nat :=
  if !isAllDigits s then
    .error s!"Invalid integer for {field}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros disallowed for {field}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{field} out of range [{lo}, {hi}]: {n}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseOptNatStrict (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else do
    let n ← parseNatStrict field s lo hi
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

private def parseIsoStrict (field s : String) (loKey hiKey : Nat) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then
      .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else if d.toKey < loKey || d.toKey > hiKey then
      .error s!"{field} out of range: {s}"
    else
      .ok d

private def parseOptIsoStrict (field s : String) (loKey hiKey : Nat) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseIsoStrict field s loKey hiKey
    .ok (some d)

private def parseHolidaysCsvStrict (s : String) : Except String (List Nat) :=
  if s == "-" then .ok []
  else do
    let parts := s.splitOn ","
    if parts.length > 2000 then
      throw "holidays must be a list of at most 2000 dates."
    let dates ← parts.mapM (fun tok => parseIsoStrict "holidays" tok 19000101 21001231)
    .ok (dates.map toDayNum)

/--
  CLI (arbitration_deadlines):
  `hk-rules cap609-arb-o22 arbitration_deadlines <action_type> <event_date> <filing_date|-> <sch2_opted_in|-> <art33_disposal_date|-> <holidays_csv|->`
-/
private def evalArbCli (args : List String) : Except String String :=
  match args with
  | [actionStr, eventStr, filingStr, optInStr, art33Str, holCsv] => do
    let action ←
      match parseActionType actionStr with
      | some v => .ok v
      | none => .error s!"Invalid action_type: {actionStr}"
    let eventDate ← parseIsoStrict "event_date" eventStr cap609Cutoff.toKey lastAllowedDate.toKey
    let filingDate? ← parseOptIsoStrict "filing_date" filingStr cap609Cutoff.toKey lastAllowedDate.toKey
    match filingDate? with
    | some f =>
      if f.toKey < eventDate.toKey then
        throw "filing_date must be on or after event_date."
    | none => pure ()
    let art33? ← parseOptIsoStrict "art33_disposal_date" art33Str cap609Cutoff.toKey lastAllowedDate.toKey
    match art33? with
    | some disp =>
      if action != .setAsideAward then
        throw "art33_disposal_date is only valid for action_type 'set_aside_award'."
      if disp.toKey < eventDate.toKey then
        throw "art33_disposal_date must be on or after event_date."
    | none => pure ()
    let optIn? ← parseOptBoolStrict "sch2_opted_in" optInStr
    let holDays ← parseHolidaysCsvStrict holCsv
    let r := evalArbDeadlinesCore action eventDate filingDate? (optIn?.getD false) art33? holDays
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "arbitration_deadlines"),
      ("rule_id", jStr ruleIdArb),
      ("action_type", jStr r.actionType.toSlug),
      ("statutory_ref", jStr r.statutoryRef),
      ("court_filing", jBool r.courtFiling),
      ("event_date", jStr r.eventDate.toISO),
      ("art33_disposal_date", jOptYmd r.art33DisposalDate?),
      ("anchor_date", jStr r.anchorDate.toISO),
      ("filing_date", jOptYmd r.filingDate?),
      ("sch2_opted_in", jBool r.sch2OptedIn),
      ("available", jBool r.available),
      ("limit_value", jNat r.limitValue),
      ("limit_unit", jStr r.limitUnit),
      ("raw_deadline_date", jOptYmd r.rawDeadlineDate?),
      ("deadline_date", jOptYmd r.deadlineDate?),
      ("rollover_days", jNat r.rolloverDays),
      ("on_time", jOptBool r.onTime?),
      ("days_remaining_or_overdue", jOptInt r.daysRemainingOrOverdue?),
      ("reason_code", jStr r.reasonCode),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jArr (arbLeanTheorems.map jStr))
    ])
  | _ => .error "Usage: hk-rules cap609-arb-o22 arbitration_deadlines <action_type> <event_date> <filing_date|-> <sch2_opted_in|-> <art33_disposal_date|-> <holidays_csv|->"

/--
  CLI (sanctioned_offer_o22):
  `hk-rules cap609-arb-o22 sanctioned_offer_o22 <offeror> <court|-> <offer_date> <offer_cents> <judgment_cents> <days_before_trial> <judgment_rate_bps|-> <days_post_expiry|-> <costs_principal_cents|-> <judgment_interest_cents|->`
-/
private def evalO22Cli (args : List String) : Except String String :=
  match args with
  | [offerorStr, courtStr, offerDateStr, offerCentsStr, judgCentsStr, daysBeforeStr, rateBpsStr, daysPostStr, costsStr, interestStr] => do
    let offeror ←
      match parseOfferorKind offerorStr with
      | some v => .ok v
      | none => .error s!"Invalid offeror: {offerorStr}"
    let court ←
      if courtStr == "-" then .ok CourtKind.highCourt
      else
        match parseCourtKind courtStr with
        | some v => .ok v
        | none => .error s!"Invalid court: {courtStr}"
    let offerDate ← parseIsoStrict "offer_date" offerDateStr o22CjrCutoff.toKey lastAllowedDate.toKey
    let offerCents ← parseNatStrict "offer_cents" offerCentsStr 0 maxCents
    let judgCents ← parseNatStrict "judgment_cents" judgCentsStr 0 maxCents
    let daysBefore ← parseNatStrict "days_before_trial" daysBeforeStr 0 maxDays
    let rateBps? ← parseOptNatStrict "judgment_rate_bps" rateBpsStr 0 maxRateBps
    let daysPost? ← parseOptNatStrict "days_post_expiry" daysPostStr 0 maxDays
    let costs? ← parseOptNatStrict "costs_principal_cents" costsStr 0 maxCents
    let interest? ← parseOptNatStrict "judgment_interest_cents" interestStr 0 maxCents
    let r := evalO22Core court offeror offerDate offerCents judgCents (interest?.getD 0) daysBefore
      (rateBps?.getD defaultJudgmentRateBps) (daysPost?.getD 0) (costs?.getD 0)
    .ok (jObj [
      ("ok", jBool true),
      ("mode", jStr "sanctioned_offer_o22"),
      ("rule_id", jStr ruleIdO22),
      ("court", jStr r.court.toSlug),
      ("offeror", jStr r.offeror.toSlug),
      ("statutory_ref", jStr r.statutoryRef),
      ("sanctioned_payment_required", jBool r.sanctionedPaymentRequired),
      ("offer_date", jStr r.offerDate.toISO),
      ("latest_acceptance_date", jOptYmd r.latestAcceptanceDate?),
      ("acceptance_window_days", jNat acceptanceWindowDays),
      ("days_before_trial", jNat r.daysBeforeTrial),
      ("court_leave_required_to_accept", jBool r.courtLeaveRequiredToAccept),
      ("offer_cents", jNat r.offerCents),
      ("judgment_cents", jNat r.judgmentCents),
      ("judgment_interest_cents", jNat r.judgmentInterestCents),
      ("comparison_judgment_cents", jNat r.comparisonJudgmentCents),
      ("triggered", jBool r.triggered),
      ("indemnity_costs_eligible", jBool r.indemnityCostsEligible),
      ("judgment_rate_bps", jNat r.judgmentRateBps),
      ("enhanced_rate_bps_cap", jNat r.enhancedRateBpsCap),
      ("days_post_expiry", jNat r.daysPostExpiry),
      ("costs_principal_cents", jNat r.costsPrincipalCents),
      ("enhanced_interest_on_judgment_cents", jNat r.enhancedInterestOnJudgmentCents),
      ("enhanced_interest_on_costs_cents", jNat r.enhancedInterestOnCostsCents),
      ("total_enhanced_interest_ceiling_cents", jNat r.totalEnhancedInterestCeilingCents),
      ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
      ("lean_theorems", jArr (o22LeanTheorems.map jStr))
    ])
  | _ => .error "Usage: hk-rules cap609-arb-o22 sanctioned_offer_o22 <offeror> <court|-> <offer_date> <offer_cents> <judgment_cents> <days_before_trial> <judgment_rate_bps|-> <days_post_expiry|-> <costs_principal_cents|-> <judgment_interest_cents|->"

def evalCap609ArbO22Cli (args : List String) : Except String String :=
  match args with
  | "arbitration_deadlines" :: rest => evalArbCli rest
  | "sanctioned_offer_o22" :: rest => evalO22Cli rest
  | _ => .error "Usage: hk-rules cap609-arb-o22 <arbitration_deadlines|sanctioned_offer_o22> ..."

private def runCap609ArbO22Cli (args : List String) : IO UInt32 := do
  match evalCap609ArbO22Cli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap609-arb-o22", runCap609ArbO22Cli)
]

end HKRules.Rules.Litigation.ArbitrationO22
