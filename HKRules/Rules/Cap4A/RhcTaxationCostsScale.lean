/-
  HKRules.Rules.Cap4A.RhcTaxationCostsScale
  Clean-room formalization of:
  - Rules of the High Court (Cap. 4A) Order 62 (post-2009-04-02 Civil Justice Reform):
    * rr. 21(2), 21A(2), 21B(3), 21C(2), 21D, 22(1), 22(7), 9D: taxation & payment deadlines
      (with O. 3 r. 2(5) short-period <= 7d exclusion & O. 3 r. 4 Registry closure rollover)
    * rr. 33(2), 34(4), 35(1)-(2): 14-day review clocks & mandatory prerequisites
    * r. 13(1A): HK$200,000 Chief Judicial Clerk provisional taxation ceiling (pre-CJR HK$100,000)
    * r. 28A(1)-(5): litigant in person costs (2/3 solicitor cap with loss; min(HK$200/hr, 2/3 equiv) without loss; Sch. 2 excluded)
    * r. 32 & Sch. 2 Pt. II: HK$10,000 fixed default judgment costs (represented plaintiff, O. 13/O. 19 HC scope)
  - Rules of the High Court (Cap. 4A) Order 62A (post-2009-04-02):
    * rr. 8-10, 18-20: 14-day acceptance window, trigger rules (r. 18 <=, r. 19(1) strict >) & 10% enhanced interest uplift
  - District Court Ordinance (Cap. 336) s. 32(1) (L.N. 131/2018) & RDC (Cap. 336H) O. 62 r. 32(1A):
    * HK$1M pre-2018-12-03 vs HK$3M post-2018-12-03 general civil limit & 2/3 scale cap
  - Non-statutory Judiciary Practice Direction 14.3 reference fields (separate fact pin)

  Exact integer arithmetic; pure Lean 4.36.0 formalization with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap4A.RhcTaxationCostsScale

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum addDays isSaturdayDay isSundayDay)

def ruleId : String :=
  "litigation.cap4a.rhc_taxation_costs_scale"

def tier3 : String :=
  "tier3_lean4_proved"

def tier1 : String :=
  "tier1_official_vectors"

def cjrCutoff : YMD := { year := 2009, month := 4, day := 2 }
def dc3mCutoff : YMD := { year := 2018, month := 12, day := 3 }

def noctServiceDays : Nat := 7
def noctCommencementMonths : Nat := 3
def noctOuterBarYears : Nat := 2
def setDownServiceDays : Nat := 7
def provisionalOrderNisiDays : Nat := 14
def oralHearingNoticeDays : Nat := 7
def withdrawalFeeRefundDays : Nat := 7
def summaryAssessmentPaymentDays : Nat := 14

def o62aAcceptanceWindowDays : Nat := 14
def o62aEnhancedInterestUpliftBps : Nat := 1000
def basisDaysPerYear : Nat := 365
def bpsDenominator : Nat := 10000

def reviewClockDays : Nat := 14

def cjcLimitPost2009Cents : Nat := 20000000
def cjcLimitPre2009Cents : Nat := 10000000
def dcLimitPre2018Cents : Nat := 100000000
def dcLimitPost2018Cents : Nat := 300000000
def dcScaleNum : Nat := 2
def dcScaleDen : Nat := 3
def lipNoLossHourlyCapCents : Nat := 20000
def lipLossNum : Nat := 2
def lipLossDen : Nat := 3
def sch2DefaultRepresentedCents : Nat := 1000000

def pd143CallOverReturnDays : Nat := 28
def pd143ObjectionsClearDays : Nat := 3
def pd143Appendix : String := "Appendix A"
def pd143Note : String :=
  "Non-statutory practice guide; distinct from Cap. 4A O. 62 r. 13(1A) HK$200k clerk cap."

def maxCentsBound : Nat := 100000000000000
def maxDaysBound : Nat := 36500
def maxRateBpsBound : Nat := 5000
def maxHourTenthsBound : Nat := 100000

def deadlineLeanTheorems : List String := [
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.add_months_day_within_month",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.deadline_within_time_iff_le",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.outer_bar_leave_overrides_deadline",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.r22_3m_delay_does_not_bar_commencement",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o3_r4_non_filing_never_rolls"
]

def o62aLeanTheorems : List String := [
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o62a_paying_trigger_iff_le",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o62a_receiving_trigger_iff_gt",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o62a_untriggered_zero_enhanced_interest",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o62a_enhanced_interest_monotone_amount",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o3_r4_non_filing_never_rolls"
]

def reviewLeanTheorems : List String := [
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.deadline_within_time_iff_le",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.r33_signed_certificate_blocks_review",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.r35_missing_reasons_blocks_judge_review",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o3_r4_non_filing_never_rolls"
]

def scaleLeanTheorems : List String := [
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.cjc_200k_threshold_boundary",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.dc_limit_date_routing",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.dc_two_thirds_le_hc_costs",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.lip_loss_cap_and_sch2_exclusion",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.lip_no_loss_bounds",
  "HKRules.Rules.Cap4A.RhcTaxationCostsScale.sch2_default_fixed_costs_rule"
]

inductive Mode where
  | taxationDeadlines
  | costsOfferO62a
  | reviewClocks
  | courtScaleAndThresholds
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .taxationDeadlines => "taxation_deadlines"
  | .costsOfferO62a => "costs_offer_o62a"
  | .reviewClocks => "review_clocks"
  | .courtScaleAndThresholds => "court_scale_and_thresholds"

def parseMode : String → Option Mode
  | "taxation_deadlines" => some .taxationDeadlines
  | "costs_offer_o62a" => some .costsOfferO62a
  | "review_clocks" => some .reviewClocks
  | "court_scale_and_thresholds" => some .courtScaleAndThresholds
  | _ => none

inductive DeadlineAction where
  | noctService
  | noctCommencement3m
  | noctOuterBar2y
  | setDownService
  | provisionalOrderNisi
  | oralHearingNotice
  | withdrawalFeeRefund
  | summaryAssessmentPayment
  deriving Repr, DecidableEq

def DeadlineAction.toSlug : DeadlineAction → String
  | .noctService => "noct_service"
  | .noctCommencement3m => "noct_commencement_3m"
  | .noctOuterBar2y => "noct_outer_bar_2y"
  | .setDownService => "set_down_service"
  | .provisionalOrderNisi => "provisional_order_nisi"
  | .oralHearingNotice => "oral_hearing_notice"
  | .withdrawalFeeRefund => "withdrawal_fee_refund"
  | .summaryAssessmentPayment => "summary_assessment_payment"

def parseDeadlineAction : String → Option DeadlineAction
  | "noct_service" => some .noctService
  | "noct_commencement_3m" => some .noctCommencement3m
  | "noct_outer_bar_2y" => some .noctOuterBar2y
  | "set_down_service" => some .setDownService
  | "provisional_order_nisi" => some .provisionalOrderNisi
  | "oral_hearing_notice" => some .oralHearingNotice
  | "withdrawal_fee_refund" => some .withdrawalFeeRefund
  | "summary_assessment_payment" => some .summaryAssessmentPayment
  | _ => none

def deadlineSpec : DeadlineAction → Nat × String × String
  | .noctService => (noctServiceDays, "days", "Cap. 4A O. 62 r. 21(2)")
  | .noctCommencement3m => (noctCommencementMonths, "months", "Cap. 4A O. 62 r. 22(1)")
  | .noctOuterBar2y => (noctOuterBarYears, "years", "Cap. 4A O. 62 r. 22(7)")
  | .setDownService => (setDownServiceDays, "days", "Cap. 4A O. 62 r. 21A(2)")
  | .provisionalOrderNisi => (provisionalOrderNisiDays, "days", "Cap. 4A O. 62 r. 21B(3)")
  | .oralHearingNotice => (oralHearingNoticeDays, "days", "Cap. 4A O. 62 r. 21C(2)")
  | .withdrawalFeeRefund => (withdrawalFeeRefundDays, "days", "Cap. 4A O. 62 r. 21D")
  | .summaryAssessmentPayment => (summaryAssessmentPaymentDays, "days", "Cap. 4A O. 62 r. 9D")

def isShortPeriodAction : DeadlineAction → Bool
  | .noctService | .setDownService | .oralHearingNotice | .withdrawalFeeRefund => true
  | _ => false

def isCourtOfficeFilingAction : DeadlineAction → Bool
  | .noctCommencement3m | .noctOuterBar2y | .provisionalOrderNisi | .withdrawalFeeRefund => true
  | _ => false

inductive O62aOfferor where
  | payingPartyPayment
  | receivingPartyOffer
  deriving Repr, DecidableEq

def O62aOfferor.toSlug : O62aOfferor → String
  | .payingPartyPayment => "paying_party_payment"
  | .receivingPartyOffer => "receiving_party_offer"

def parseOfferor : String → Option O62aOfferor
  | "paying_party_payment" => some .payingPartyPayment
  | "receiving_party_offer" => some .receivingPartyOffer
  | _ => none

inductive ReviewStage where
  | r33MasterReview
  | r34WrittenReasons
  | r35JudgeReview
  deriving Repr, DecidableEq

def ReviewStage.toSlug : ReviewStage → String
  | .r33MasterReview => "r33_master_review"
  | .r34WrittenReasons => "r34_written_reasons"
  | .r35JudgeReview => "r35_judge_review"

def parseReviewStage : String → Option ReviewStage
  | "r33_master_review" => some .r33MasterReview
  | "r34_written_reasons" => some .r34WrittenReasons
  | "r35_judge_review" => some .r35JudgeReview
  | _ => none

inductive ScaleCheck where
  | chiefJudicialClerk200k
  | hcVsDcCostsPenalty
  | litigantInPersonR28a
  | defaultJudgmentSch2Fixed
  deriving Repr, DecidableEq

def ScaleCheck.toSlug : ScaleCheck → String
  | .chiefJudicialClerk200k => "chief_judicial_clerk_200k"
  | .hcVsDcCostsPenalty => "hc_vs_dc_costs_penalty"
  | .litigantInPersonR28a => "litigant_in_person_r28a"
  | .defaultJudgmentSch2Fixed => "default_judgment_sch2_fixed"

def parseScaleCheck : String → Option ScaleCheck
  | "chief_judicial_clerk_200k" => some .chiefJudicialClerk200k
  | "hc_vs_dc_costs_penalty" => some .hcVsDcCostsPenalty
  | "litigant_in_person_r28a" => some .litigantInPersonR28a
  | "default_judgment_sch2_fixed" => some .defaultJudgmentSch2Fixed
  | _ => none

inductive CourtKind where
  | highCourt
  | districtCourt
  deriving Repr, DecidableEq

def CourtKind.toSlug : CourtKind → String
  | .highCourt => "high_court"
  | .districtCourt => "district_court"

def parseCourt : String → Option CourtKind
  | "high_court" => some .highCourt
  | "district_court" => some .districtCourt
  | _ => none

/-- Cap. 4A O. 3 r. 2(5): for periods <= 7 days, Sundays and general holidays are excluded. -/
def isShortPeriodExcludedDayNum (holDays : List Nat) (z : Nat) : Bool :=
  isSundayDay z || holDays.contains z

def addShortDaysLoop (holDays : List Nat) : Nat → Nat → Nat → Option Nat
  | _, cur, 0 => some cur
  | 0, _, _ + 1 => none
  | fuel + 1, cur, remaining + 1 =>
    let nxt := cur + 1
    if isShortPeriodExcludedDayNum holDays nxt then
      addShortDaysLoop holDays fuel nxt (remaining + 1)
    else
      addShortDaysLoop holDays fuel nxt remaining

/-- Cap. 4A O. 3 r. 4: Registry offices are closed on Saturdays, Sundays & general holidays. -/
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

def rollCourtDay (holDays : List Nat) (isFiling : Bool) (raw : YMD) : Option (YMD × Nat) :=
  if isFiling then
    (rollCourtDayNum holDays 400 (toDayNum raw)).map (fun (z, s) => (fromDayNum z, s))
  else
    some (raw, 0)

/-- Add `deltaMonths` calendar months to `d`, clamping day to end of target month. -/
def addMonthsClamped (d : YMD) (deltaMonths : Nat) : YMD :=
  let total := (d.year * 12 + (d.month - 1)) + deltaMonths
  let targetYear := total / 12
  let targetMonth := (total % 12) + 1
  let lastDay := daysInMonth targetYear targetMonth
  { year := targetYear, month := targetMonth, day := Nat.min d.day lastDay }

def computeRawActionDeadline (holDays : List Nat) (action : DeadlineAction) (eventDate : YMD) : Option YMD :=
  let (val, unit, _) := deadlineSpec action
  if unit == "days" then
    if isShortPeriodAction action then
      (addShortDaysLoop holDays 400 (toDayNum eventDate) val).map fromDayNum
    else
      some (addDays eventDate val)
  else if unit == "months" then
    some (addMonthsClamped eventDate val)
  else
    some (addMonthsClamped eventDate (val * 12))

def evalTimeliness (filingDate deadlineDate : YMD) : Bool × Nat :=
  let fk := toDayNum filingDate
  let dk := toDayNum deadlineDate
  let within := decide (fk ≤ dk)
  let overdue := if within then 0 else fk - dk
  (within, overdue)

def evalOuterBarProceed (within leaveGranted : Bool) : Bool :=
  within || leaveGranted

def deadlineMayProceed (action : DeadlineAction) (within leaveGranted : Bool) : Bool :=
  match action with
  | .noctOuterBar2y => evalOuterBarProceed within leaveGranted
  | .noctCommencement3m => true
  | _ => within

/-- HK Cap. 4A O. 62A r. 18(1) paying-party payment (<=) vs r. 19(1) receiving-party offer (strict >). -/
def o62aConsequencesTriggered (offeror : O62aOfferor) (offeredCents allowedCents : Nat) : Bool :=
  match offeror with
  | .payingPartyPayment => decide (allowedCents ≤ offeredCents)
  | .receivingPartyOffer => decide (allowedCents > offeredCents)

def o62aEnhancedInterestCents
    (offeror : O62aOfferor) (triggered : Bool) (allowedCents jrateBps daysPost : Nat) : Nat :=
  if triggered then
    match offeror with
    | .receivingPartyOffer =>
      (allowedCents * (jrateBps + o62aEnhancedInterestUpliftBps) * daysPost) /
        (bpsDenominator * basisDaysPerYear)
    | .payingPartyPayment => 0
  else
    0

def r33CanProceed (within certSigned : Bool) : Bool :=
  within && (!certSigned)

def r35CanProceed (within reasonsRequested : Bool) : Bool :=
  within && reasonsRequested

def isCjcEligible (billAmountCents : Nat) : Bool :=
  decide (billAmountCents ≤ cjcLimitPost2009Cents)

def dcLimitForDate (govDate : YMD) : Nat :=
  if govDate.toKey < dc3mCutoff.toKey then dcLimitPre2018Cents else dcLimitPost2018Cents

def twoThirdsCap (hcCostsCents : Nat) : Nat :=
  (dcScaleNum * hcCostsCents) / dcScaleDen

def lipWithLossAllowed (actualLossCents solEquivCents : Nat) : Nat × Nat × Bool :=
  let cap := (lipLossNum * solEquivCents) / lipLossDen
  (cap, Nat.min actualLossCents cap, false)

def lipNoLossAllowed (hoursTenths : Nat) (solEquiv? : Option Nat) : Nat × Nat × Bool :=
  let hoursCap := (lipNoLossHourlyCapCents * hoursTenths) / 10
  let cap := match solEquiv? with
    | some se => Nat.min hoursCap ((lipLossNum * se) / lipLossDen)
    | none => hoursCap
  (cap, cap, false)

def sch2FixedDefaultProfit (legallyRep : Bool) : Nat :=
  if legallyRep then sch2DefaultRepresentedCents else 0

/-! ## Universal `general_property` Theorems (Lean 4.36.0) -/

theorem add_months_day_within_month (d : YMD) (deltaMonths : Nat) :
    let r := addMonthsClamped d deltaMonths
    r.day ≤ daysInMonth r.year r.month := by
  simp [addMonthsClamped, Nat.min_le_right]

theorem deadline_within_time_iff_le (filingDate deadlineDate : YMD) :
    (evalTimeliness filingDate deadlineDate).1 = true ↔
      toDayNum filingDate ≤ toDayNum deadlineDate := by
  simp [evalTimeliness]

theorem outer_bar_leave_overrides_deadline (within leave : Bool) :
    evalOuterBarProceed within leave = true ↔ within = true ∨ leave = true := by
  cases within <;> cases leave <;> simp [evalOuterBarProceed]

theorem r22_3m_delay_does_not_bar_commencement (within leave : Bool) :
    deadlineMayProceed .noctCommencement3m within leave = true := by
  simp [deadlineMayProceed]

theorem o3_r4_non_filing_never_rolls (holDays : List Nat) (raw : YMD) :
    rollCourtDay holDays false raw = some (raw, 0) := by
  simp [rollCourtDay]

theorem o62a_paying_trigger_iff_le (offered allowed : Nat) :
    o62aConsequencesTriggered .payingPartyPayment offered allowed = true ↔ allowed ≤ offered := by
  simp [o62aConsequencesTriggered]

theorem o62a_receiving_trigger_iff_gt (offered allowed : Nat) :
    o62aConsequencesTriggered .receivingPartyOffer offered allowed = true ↔ allowed > offered := by
  simp [o62aConsequencesTriggered]

theorem o62a_untriggered_zero_enhanced_interest
    (offeror : O62aOfferor) (allowed jrate daysPost : Nat) :
    o62aEnhancedInterestCents offeror false allowed jrate daysPost = 0 := by
  simp [o62aEnhancedInterestCents]

theorem o62a_enhanced_interest_monotone_amount
    (offeror : O62aOfferor) (triggered : Bool) (a1 a2 jrate daysPost : Nat) (h : a1 ≤ a2) :
    o62aEnhancedInterestCents offeror triggered a1 jrate daysPost ≤
      o62aEnhancedInterestCents offeror triggered a2 jrate daysPost := by
  cases triggered <;> cases offeror <;> simp [o62aEnhancedInterestCents]
  exact Nat.div_le_div_right (Nat.mul_le_mul_right daysPost (Nat.mul_le_mul_right _ h))

theorem r33_signed_certificate_blocks_review (within : Bool) :
    r33CanProceed within true = false := by
  cases within <;> simp [r33CanProceed]

theorem r35_missing_reasons_blocks_judge_review (within : Bool) :
    r35CanProceed within false = false := by
  cases within <;> simp [r35CanProceed]

theorem cjc_200k_threshold_boundary (b : Nat) :
    (isCjcEligible b = true ↔ b ≤ cjcLimitPost2009Cents) ∧
    (isCjcEligible cjcLimitPost2009Cents = true) ∧
    (isCjcEligible (cjcLimitPost2009Cents + 1) = false) := by
  refine ⟨by simp [isCjcEligible], ?_, ?_⟩ <;> simp [isCjcEligible, cjcLimitPost2009Cents]

theorem dc_limit_date_routing (govDate : YMD) :
    (govDate.toKey < dc3mCutoff.toKey → dcLimitForDate govDate = dcLimitPre2018Cents) ∧
    (govDate.toKey ≥ dc3mCutoff.toKey → dcLimitForDate govDate = dcLimitPost2018Cents) := by
  constructor
  · intro h; simp [dcLimitForDate, h]
  · intro h
    have hnot : ¬ govDate.toKey < dc3mCutoff.toKey := Nat.not_lt_of_ge h
    simp [dcLimitForDate, hnot]

theorem dc_two_thirds_le_hc_costs (hcCosts : Nat) :
    twoThirdsCap hcCosts ≤ hcCosts := by
  simp [twoThirdsCap, dcScaleNum, dcScaleDen]
  omega

theorem lip_loss_cap_and_sch2_exclusion (actualLoss solEquiv : Nat) :
    let res := lipWithLossAllowed actualLoss solEquiv
    res.2.1 ≤ actualLoss ∧ res.2.1 ≤ solEquiv ∧ res.2.2 = false := by
  simp [lipWithLossAllowed, lipLossNum, lipLossDen]
  refine ⟨Nat.min_le_left _ _, ?_⟩
  have hcap : 2 * solEquiv / 3 ≤ solEquiv := by omega
  exact Nat.le_trans (Nat.min_le_right _ _) hcap

theorem lip_no_loss_bounds (hoursTenths : Nat) (solEquiv? : Option Nat) :
    let res := lipNoLossAllowed hoursTenths solEquiv?
    res.2.1 ≤ (lipNoLossHourlyCapCents * hoursTenths) / 10 ∧
    (match solEquiv? with | some se => res.2.1 ≤ (lipLossNum * se) / lipLossDen | none => True) ∧
    res.2.2 = false := by
  cases solEquiv? with
  | none =>
    simp [lipNoLossAllowed]
  | some se =>
    simp [lipNoLossAllowed, Nat.min_le_left, Nat.min_le_right]

theorem sch2_default_fixed_costs_rule (legallyRep : Bool) :
    (legallyRep = true → sch2FixedDefaultProfit legallyRep = sch2DefaultRepresentedCents) ∧
    (legallyRep = false → sch2FixedDefaultProfit legallyRep = 0) := by
  cases legallyRep <;> simp [sch2FixedDefaultProfit]

/-! ## Strict Receipt JSON & CLI Adapter -/

structure ReceiptData where
  mode : Mode
  verificationTier : String := tier3
  regimeApplied : String
  governingDate : YMD
  statutoryCitation : String
  leanTheorems : List String
  deadlineAction : Option String := none
  deadlineLimitValue : Option Nat := none
  deadlineLimitUnit : Option String := none
  shortPeriodO3R25 : Option Bool := none
  courtOfficeFiling : Option Bool := none
  eventDate : Option String := none
  rawDeadlineDate : Option String := none
  deadlineDate : Option String := none
  rolloverDays : Option Nat := none
  filingDate : Option String := none
  withinTime : Option Bool := none
  daysOverdue : Option Nat := none
  delayPenaltyRisk : Option Bool := none
  courtLeaveGranted : Option Bool := none
  applicationMayProceed : Option Bool := none
  offeror : Option String := none
  acceptanceWindowDays : Option Nat := none
  acceptanceDeadlineDate : Option String := none
  acceptedWithinWindow : Option Bool := none
  leaveRequiredForAcceptance : Option Bool := none
  otherPartyAgreedCosts : Option Bool := none
  acceptanceEffective : Option Bool := none
  offeredAmountCents : Option Nat := none
  taxedAllowedCents : Option Nat := none
  offerConsequencesTriggered : Option Bool := none
  indemnityCostsTriggered : Option Bool := none
  enhancedInterestUpliftBps : Option Nat := none
  maxEnhancedRateBps : Option Nat := none
  daysPostDeadline : Option Nat := none
  enhancedInterestCents : Option Nat := none
  reviewStage : Option String := none
  prerequisiteSatisfied : Option Bool := none
  certificateSigned : Option Bool := none
  writtenReasonsRequested : Option Bool := none
  scaleCheck : Option String := none
  billAmountCents : Option Nat := none
  cjcLimitCents : Option Nat := none
  preCjrCjcLimitCents : Option Nat := none
  cjcProvisionalTaxationEligible : Option Bool := none
  requiresTaxingMaster : Option Bool := none
  commencedInCourt : Option String := none
  dcJurisdictionLimitCents : Option Nat := none
  judgmentAmountCents : Option Nat := none
  sufficientReasonForHc : Option Bool := none
  dcScalePenaltyTriggered : Option Bool := none
  applicableScale : Option String := none
  hcEquivalentCostsCents : Option Nat := none
  maxAllowedCostsCents : Option Nat := none
  pecuniaryLossProved : Option Bool := none
  timeCapCents : Option Nat := none
  timeAllowedCents : Option Nat := none
  disbursementsCents : Option Nat := none
  totalAllowedCents : Option Nat := none
  sch2FixedCostsApplicable : Option Bool := none
  legallyRepresented : Option Bool := none
  fixedProfitCostsCents : Option Nat := none
  courtFeesCents : Option Nat := none
  totalFixedCostsCents : Option Nat := none
  scopeNote : Option String := none
  pd143CallOverReturnDays? : Option Nat := none
  pd143ObjectionsClearDays? : Option Nat := none
  pd143SummaryAppendix? : Option String := none
  pd143ReferenceNote? : Option String := none

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

def renderReceiptJson (r : ReceiptData) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr r.verificationTier),
    ("regime_applied", jStr r.regimeApplied),
    ("mode", jStr r.mode.toSlug),
    ("governing_date", jStr r.governingDate.toISO),
    ("statutory_citation", jStr r.statutoryCitation),
    ("deadline_action", jOptStr r.deadlineAction),
    ("deadline_limit_value", jOptNat r.deadlineLimitValue),
    ("deadline_limit_unit", jOptStr r.deadlineLimitUnit),
    ("short_period_o3_r2_5", jOptBool r.shortPeriodO3R25),
    ("court_office_filing", jOptBool r.courtOfficeFiling),
    ("event_date", jOptStr r.eventDate),
    ("raw_deadline_date", jOptStr r.rawDeadlineDate),
    ("deadline_date", jOptStr r.deadlineDate),
    ("rollover_days", jOptNat r.rolloverDays),
    ("filing_date", jOptStr r.filingDate),
    ("within_time", jOptBool r.withinTime),
    ("days_overdue", jOptNat r.daysOverdue),
    ("delay_penalty_risk", jOptBool r.delayPenaltyRisk),
    ("court_leave_granted", jOptBool r.courtLeaveGranted),
    ("application_may_proceed", jOptBool r.applicationMayProceed),
    ("offeror", jOptStr r.offeror),
    ("acceptance_window_days", jOptNat r.acceptanceWindowDays),
    ("acceptance_deadline_date", jOptStr r.acceptanceDeadlineDate),
    ("accepted_within_window", jOptBool r.acceptedWithinWindow),
    ("leave_required_for_acceptance", jOptBool r.leaveRequiredForAcceptance),
    ("other_party_agreed_costs", jOptBool r.otherPartyAgreedCosts),
    ("acceptance_effective", jOptBool r.acceptanceEffective),
    ("offered_amount_cents", jOptNat r.offeredAmountCents),
    ("taxed_allowed_cents", jOptNat r.taxedAllowedCents),
    ("offer_consequences_triggered", jOptBool r.offerConsequencesTriggered),
    ("indemnity_costs_triggered", jOptBool r.indemnityCostsTriggered),
    ("enhanced_interest_uplift_bps", jOptNat r.enhancedInterestUpliftBps),
    ("max_enhanced_rate_bps", jOptNat r.maxEnhancedRateBps),
    ("days_post_deadline", jOptNat r.daysPostDeadline),
    ("enhanced_interest_cents", jOptNat r.enhancedInterestCents),
    ("review_stage", jOptStr r.reviewStage),
    ("prerequisite_satisfied", jOptBool r.prerequisiteSatisfied),
    ("certificate_signed", jOptBool r.certificateSigned),
    ("written_reasons_requested", jOptBool r.writtenReasonsRequested),
    ("scale_check", jOptStr r.scaleCheck),
    ("bill_amount_cents", jOptNat r.billAmountCents),
    ("cjc_limit_cents", jOptNat r.cjcLimitCents),
    ("pre_cjr_cjc_limit_cents", jOptNat r.preCjrCjcLimitCents),
    ("cjc_provisional_taxation_eligible", jOptBool r.cjcProvisionalTaxationEligible),
    ("requires_taxing_master", jOptBool r.requiresTaxingMaster),
    ("commenced_in_court", jOptStr r.commencedInCourt),
    ("dc_jurisdiction_limit_cents", jOptNat r.dcJurisdictionLimitCents),
    ("judgment_amount_cents", jOptNat r.judgmentAmountCents),
    ("sufficient_reason_for_hc", jOptBool r.sufficientReasonForHc),
    ("dc_scale_penalty_triggered", jOptBool r.dcScalePenaltyTriggered),
    ("applicable_scale", jOptStr r.applicableScale),
    ("hc_equivalent_costs_cents", jOptNat r.hcEquivalentCostsCents),
    ("max_allowed_costs_cents", jOptNat r.maxAllowedCostsCents),
    ("pecuniary_loss_proved", jOptBool r.pecuniaryLossProved),
    ("time_cap_cents", jOptNat r.timeCapCents),
    ("time_allowed_cents", jOptNat r.timeAllowedCents),
    ("disbursements_cents", jOptNat r.disbursementsCents),
    ("total_allowed_cents", jOptNat r.totalAllowedCents),
    ("sch2_fixed_costs_applicable", jOptBool r.sch2FixedCostsApplicable),
    ("legally_represented", jOptBool r.legallyRepresented),
    ("fixed_profit_costs_cents", jOptNat r.fixedProfitCostsCents),
    ("court_fees_cents", jOptNat r.courtFeesCents),
    ("total_fixed_costs_cents", jOptNat r.totalFixedCostsCents),
    ("scope_note", jOptStr r.scopeNote),
    ("pd14_3_call_over_return_days", jOptNat r.pd143CallOverReturnDays?),
    ("pd14_3_list_of_objections_clear_days", jOptNat r.pd143ObjectionsClearDays?),
    ("pd14_3_summary_assessment_appendix", jOptStr r.pd143SummaryAppendix?),
    ("pd14_3_reference_note", jOptStr r.pd143ReferenceNote?),
    ("lean_theorems", jArr (r.leanTheorems.map jStr))
  ]

private def parseAsciiDigits (s : String) : Option Nat :=
  if s.isEmpty then none
  else
    let cs := s.toList
    if cs.all (fun c => '0' ≤ c && c ≤ '9') then
      s.toNat?
    else none

private def parseIsoStrict (field s : String) : Except String YMD :=
  let cs := s.toList
  if cs.length != 10 then
    .error s!"{field} must match canonical YYYY-MM-DD"
  else
    let yStr := String.ofList (cs.take 4)
    let d1 := cs[4]!
    let mStr := String.ofList ((cs.drop 5).take 2)
    let d2 := cs[7]!
    let dayStr := String.ofList (cs.drop 8)
    if d1 != '-' || d2 != '-' then
      .error s!"{field} must match canonical YYYY-MM-DD"
    else
      match parseAsciiDigits yStr, parseAsciiDigits mStr, parseAsciiDigits dayStr with
      | some y, some m, some d =>
        if y < 1900 || y > 2100 then
          .error s!"{field} year must be within 1900..2100"
        else if m < 1 || m > 12 then
          .error s!"{field} month must be within 1..12"
        else if d < 1 || d > daysInMonth y m then
          .error s!"{field} day out of range"
        else
          .ok { year := y, month := m, day := d }
      | _, _, _ => .error s!"{field} must contain ASCII digits"

private def parseIsoCjrOpt (field s : String) : Except String (Option YMD) :=
  if s == "" then .ok none
  else
    match parseIsoStrict field s with
    | .error e => .error e
    | .ok d =>
      if d.toKey < cjrCutoff.toKey then
        .error s!"{field} {d.toISO} precedes CJR commencement {cjrCutoff.toISO}"
      else
        .ok (some d)

private def parseIsoCjrStrict (field s : String) : Except String YMD := do
  let d ← parseIsoStrict field s
  if d.toKey < cjrCutoff.toKey then
    .error s!"{field} {d.toISO} precedes CJR commencement {cjrCutoff.toISO}"
  .ok d

private def parseHolidayCsv (s : String) : Except String (List Nat) :=
  if s == "" || s == "-" then .ok []
  else
    let parts := s.splitOn ","
    parts.foldlM
      (fun acc tok => do
        let d ← parseIsoStrict "holiday" tok
        .ok (toDayNum d :: acc))
      []

private def parseNatOpt (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "" then .ok none
  else
    match parseAsciiDigits s with
    | some n =>
      if n < lo || n > hi then
        .error s!"{field} must be between {lo} and {hi}"
      else
        .ok (some n)
    | none => .error s!"{field} must be a non-negative integer"

private def parseBoolOpt (field s : String) : Except String (Option Bool) :=
  match s with
  | "" => .ok none
  | "true" => .ok (some true)
  | "false" => .ok (some false)
  | _ => .error s!"{field} must be 'true' or 'false'"

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{field} is required ('true' or 'false')"

private def rejectNonEmpty (pairs : List (String × String)) : Except String Unit := do
  for (name, val) in pairs do
    if val != "" then
      .error s!"Unexpected cross-mode or inactive field: {name}"

def runCli (args : List String) : IO UInt32 := do
  if let [
    modeStr, govStr, actionStr, eventStr, filingStr, leaveStr,
    offerorStr, offerDtStr, acceptDtStr, agreedStr, offeredStr, allowedStr, jrateStr, daysPostStr,
    stageStr, triggerStr, certSignedStr, reasonsReqStr,
    scaleStr, billStr, courtStr, judgmentStr, suffHcStr, hcCostsStr,
    lossProvedStr, actualLossStr, solEquivStr, hoursTenthsStr, disbStr,
    legallyRepStr, courtFeesStr, holCsvStr
  ] := args then
    let res : Except String String := do
      let mode ← match parseMode modeStr with
        | some m => .ok m
        | none => .error s!"Invalid mode: {modeStr}"
      let govDt ← parseIsoCjrStrict "governing_date" govStr
      let holDays ← parseHolidayCsv holCsvStr
      match mode with
      | .taxationDeadlines =>
        rejectNonEmpty [
          ("offeror", offerorStr), ("offer_date", offerDtStr), ("acceptance_date", acceptDtStr),
          ("other_party_agreed_costs", agreedStr), ("offered_amount_cents", offeredStr),
          ("taxed_allowed_cents", allowedStr), ("judgment_rate_bps", jrateStr),
          ("days_post_deadline", daysPostStr), ("review_stage", stageStr),
          ("trigger_date", triggerStr), ("certificate_signed", certSignedStr),
          ("written_reasons_requested", reasonsReqStr), ("scale_check", scaleStr),
          ("bill_amount_cents", billStr), ("commenced_in_court", courtStr),
          ("judgment_amount_cents", judgmentStr), ("sufficient_reason_for_hc", suffHcStr),
          ("hc_equivalent_costs_cents", hcCostsStr), ("pecuniary_loss_proved", lossProvedStr),
          ("actual_loss_cents", actualLossStr), ("solicitor_equivalent_cents", solEquivStr),
          ("hours_tenths", hoursTenthsStr), ("disbursements_cents", disbStr),
          ("legally_represented", legallyRepStr), ("court_fees_cents", courtFeesStr)
        ]
        let action ← match parseDeadlineAction actionStr with
          | some a => .ok a
          | none => .error s!"Invalid deadline_action: {actionStr}"
        let eventOpt ← parseIsoCjrOpt "event_date" eventStr
        let filingOpt ← parseIsoCjrOpt "filing_date" filingStr
        let leaveOpt ← parseBoolOpt "court_leave_granted" leaveStr
        if leaveOpt.isSome && action != .noctOuterBar2y then
          .error "court_leave_granted is only allowed for deadline_action='noct_outer_bar_2y'"
        if filingOpt.isSome && eventOpt.isNone then
          .error "filing_date requires event_date"
        let (limitVal, limitUnit, citation) := deadlineSpec action
        let shortPeriod := isShortPeriodAction action
        let courtFiling := isCourtOfficeFilingAction action
        let isSummary := decide (action == .summaryAssessmentPayment)
        let appOpt := if isSummary then some pd143Appendix else none
        let noteOpt := if isSummary then some pd143Note else none
        match eventOpt with
        | none =>
          if leaveOpt.isSome then
            .error "court_leave_granted requires event_date and filing_date"
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := "cap4a_o62_cjr_post_2009"
            governingDate := govDt
            statutoryCitation := citation
            leanTheorems := deadlineLeanTheorems
            deadlineAction := some action.toSlug
            deadlineLimitValue := some limitVal
            deadlineLimitUnit := some limitUnit
            shortPeriodO3R25 := some shortPeriod
            courtOfficeFiling := some courtFiling
            pd143SummaryAppendix? := appOpt
            pd143ReferenceNote? := noteOpt
          })
        | some evDt =>
          let rawDl ← match computeRawActionDeadline holDays action evDt with
            | some d => .ok d
            | none => .error "Holiday rollover fuel exhausted computing short deadline"
          let (dlDt, rollDays) ← match rollCourtDay holDays courtFiling rawDl with
            | some pair => .ok pair
            | none => .error "Holiday rollover fuel exhausted rolling court deadline"
          match filingOpt with
          | none =>
            if leaveOpt.isSome then
              .error "court_leave_granted requires filing_date"
            .ok (renderReceiptJson {
              mode := mode
              regimeApplied := "cap4a_o62_cjr_post_2009"
              governingDate := govDt
              statutoryCitation := citation
              leanTheorems := deadlineLeanTheorems
              deadlineAction := some action.toSlug
              deadlineLimitValue := some limitVal
              deadlineLimitUnit := some limitUnit
              shortPeriodO3R25 := some shortPeriod
              courtOfficeFiling := some courtFiling
              eventDate := some evDt.toISO
              rawDeadlineDate := some rawDl.toISO
              deadlineDate := some dlDt.toISO
              rolloverDays := some rollDays
              pd143SummaryAppendix? := appOpt
              pd143ReferenceNote? := noteOpt
            })
          | some filDt =>
            if filDt.toKey < evDt.toKey then
              .error "filing_date cannot precede event_date"
            let (within, overdue) := evalTimeliness filDt dlDt
            let (leaveOut, riskOut, proceed) :=
              match action with
              | .noctOuterBar2y =>
                let lv := leaveOpt.getD false
                (some lv, some (!within), deadlineMayProceed action within lv)
              | .noctCommencement3m =>
                (none, some (!within), deadlineMayProceed action within false)
              | _ =>
                (none, none, deadlineMayProceed action within false)
            .ok (renderReceiptJson {
              mode := mode
              regimeApplied := "cap4a_o62_cjr_post_2009"
              governingDate := govDt
              statutoryCitation := citation
              leanTheorems := deadlineLeanTheorems
              deadlineAction := some action.toSlug
              deadlineLimitValue := some limitVal
              deadlineLimitUnit := some limitUnit
              shortPeriodO3R25 := some shortPeriod
              courtOfficeFiling := some courtFiling
              eventDate := some evDt.toISO
              rawDeadlineDate := some rawDl.toISO
              deadlineDate := some dlDt.toISO
              rolloverDays := some rollDays
              filingDate := some filDt.toISO
              withinTime := some within
              daysOverdue := some overdue
              delayPenaltyRisk := riskOut
              courtLeaveGranted := leaveOut
              applicationMayProceed := some proceed
              pd143SummaryAppendix? := appOpt
              pd143ReferenceNote? := noteOpt
            })
      | .costsOfferO62a =>
        rejectNonEmpty [
          ("deadline_action", actionStr), ("event_date", eventStr), ("filing_date", filingStr),
          ("review_stage", stageStr), ("trigger_date", triggerStr),
          ("certificate_signed", certSignedStr), ("written_reasons_requested", reasonsReqStr),
          ("scale_check", scaleStr), ("bill_amount_cents", billStr),
          ("commenced_in_court", courtStr), ("judgment_amount_cents", judgmentStr),
          ("sufficient_reason_for_hc", suffHcStr), ("hc_equivalent_costs_cents", hcCostsStr),
          ("pecuniary_loss_proved", lossProvedStr), ("actual_loss_cents", actualLossStr),
          ("solicitor_equivalent_cents", solEquivStr), ("hours_tenths", hoursTenthsStr),
          ("disbursements_cents", disbStr), ("legally_represented", legallyRepStr),
          ("court_fees_cents", courtFeesStr)
        ]
        let offeror ← match parseOfferor offerorStr with
          | some o => .ok o
          | none => .error s!"Invalid offeror: {offerorStr}"
        let offerDt ← parseIsoCjrStrict "offer_date" offerDtStr
        let acceptOpt ← parseIsoCjrOpt "acceptance_date" acceptDtStr
        let leaveOpt ← parseBoolOpt "court_leave_granted" leaveStr
        let agreedOpt ← parseBoolOpt "other_party_agreed_costs" agreedStr
        let offeredOpt ← parseNatOpt "offered_amount_cents" offeredStr 0 maxCentsBound
        let allowedOpt ← parseNatOpt "taxed_allowed_cents" allowedStr 0 maxCentsBound
        let jrateOpt ← parseNatOpt "judgment_rate_bps" jrateStr 0 maxRateBpsBound
        let daysPostOpt ← parseNatOpt "days_post_deadline" daysPostStr 0 maxDaysBound
        if acceptOpt.isNone && (leaveOpt.isSome || agreedOpt.isSome) then
          .error "court_leave_granted and other_party_agreed_costs require acceptance_date"
        if offeredOpt.isSome != allowedOpt.isSome then
          .error "offered_amount_cents and taxed_allowed_cents must be supplied together"
        if offeredOpt.isNone && (jrateOpt.isSome || daysPostOpt.isSome) then
          .error "judgment_rate_bps and days_post_deadline require offered_amount_cents and taxed_allowed_cents"
        if jrateOpt.isSome != daysPostOpt.isSome then
          .error "judgment_rate_bps and days_post_deadline must be supplied together"
        let rawAccDl := addDays offerDt o62aAcceptanceWindowDays
        let (accDeadline, rollDays) ← match rollCourtDay holDays true rawAccDl with
          | some pair => .ok pair
          | none => .error "Holiday rollover fuel exhausted rolling acceptance deadline"
        let citation := match offeror with
          | .payingPartyPayment => "Cap. 4A O. 62A rr. 8, 10 & 18"
          | .receivingPartyOffer => "Cap. 4A O. 62A rr. 9 & 19-20"
        let (accFil, accWithin, leaveReq, leaveOut, agreedOut, accEff) ← match acceptOpt with
          | none => .ok (none, none, none, none, none, none)
          | some aDt =>
            if aDt.toKey < offerDt.toKey then
              .error "acceptance_date cannot precede offer_date"
            let w := decide (toDayNum aDt ≤ toDayNum accDeadline)
            let lv := leaveOpt.getD false
            let ag := agreedOpt.getD false
            .ok (some aDt.toISO, some w, some (!w), some lv, some ag, some (w || lv || ag))
        let (trigOpt, indOpt, daysOut, maxRateOut, intOut) :=
          match offeredOpt, allowedOpt with
          | some offC, some allC =>
            let trig := o62aConsequencesTriggered offeror offC allC
            match jrateOpt, daysPostOpt with
            | some jr, some dp =>
              let effRate := if trig then jr + o62aEnhancedInterestUpliftBps else 0
              let intr := o62aEnhancedInterestCents offeror trig allC jr dp
              (some trig, some trig, some dp, some effRate, some intr)
            | _, _ => (some trig, some trig, none, none, none)
          | _, _ => (none, none, none, none, none)
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := "cap4a_o62a_cjr_post_2009"
          governingDate := govDt
          statutoryCitation := citation
          leanTheorems := o62aLeanTheorems
          shortPeriodO3R25 := some false
          courtOfficeFiling := some true
          eventDate := some offerDt.toISO
          rawDeadlineDate := some rawAccDl.toISO
          deadlineDate := some accDeadline.toISO
          rolloverDays := some rollDays
          filingDate := accFil
          offeror := some offeror.toSlug
          acceptanceWindowDays := some o62aAcceptanceWindowDays
          acceptanceDeadlineDate := some accDeadline.toISO
          acceptedWithinWindow := accWithin
          leaveRequiredForAcceptance := leaveReq
          courtLeaveGranted := leaveOut
          otherPartyAgreedCosts := agreedOut
          acceptanceEffective := accEff
          offeredAmountCents := offeredOpt
          taxedAllowedCents := allowedOpt
          offerConsequencesTriggered := trigOpt
          indemnityCostsTriggered := indOpt
          enhancedInterestUpliftBps := some o62aEnhancedInterestUpliftBps
          maxEnhancedRateBps := maxRateOut
          daysPostDeadline := daysOut
          enhancedInterestCents := intOut
        })
      | .reviewClocks =>
        rejectNonEmpty [
          ("deadline_action", actionStr), ("event_date", eventStr), ("court_leave_granted", leaveStr),
          ("offeror", offerorStr), ("offer_date", offerDtStr), ("acceptance_date", acceptDtStr),
          ("other_party_agreed_costs", agreedStr), ("offered_amount_cents", offeredStr),
          ("taxed_allowed_cents", allowedStr), ("judgment_rate_bps", jrateStr),
          ("days_post_deadline", daysPostStr), ("scale_check", scaleStr),
          ("bill_amount_cents", billStr), ("commenced_in_court", courtStr),
          ("judgment_amount_cents", judgmentStr), ("sufficient_reason_for_hc", suffHcStr),
          ("hc_equivalent_costs_cents", hcCostsStr), ("pecuniary_loss_proved", lossProvedStr),
          ("actual_loss_cents", actualLossStr), ("solicitor_equivalent_cents", solEquivStr),
          ("hours_tenths", hoursTenthsStr), ("disbursements_cents", disbStr),
          ("legally_represented", legallyRepStr), ("court_fees_cents", courtFeesStr)
        ]
        let stage ← match parseReviewStage stageStr with
          | some s => .ok s
          | none => .error s!"Invalid review_stage: {stageStr}"
        let trigDt ← parseIsoCjrStrict "trigger_date" triggerStr
        let filOpt ← parseIsoCjrOpt "filing_date" filingStr
        let certOpt ← parseBoolOpt "certificate_signed" certSignedStr
        let reasonsOpt ← parseBoolOpt "written_reasons_requested" reasonsReqStr
        let (citation, certOut, reasonsOut, prereqOk) ← match stage with
          | .r33MasterReview =>
            if reasonsOpt.isSome then
              .error "written_reasons_requested is only allowed for review_stage='r35_judge_review'"
            let c := certOpt.getD false
            .ok ("Cap. 4A O. 62 r. 33(2)", some c, none, !c)
          | .r34WrittenReasons =>
            if certOpt.isSome || reasonsOpt.isSome then
              .error "certificate_signed and written_reasons_requested are not allowed for r34_written_reasons"
            .ok ("Cap. 4A O. 62 r. 34(4)", none, none, true)
          | .r35JudgeReview =>
            if certOpt.isSome then
              .error "certificate_signed is only allowed for review_stage='r33_master_review'"
            let rr := reasonsOpt.getD false
            .ok ("Cap. 4A O. 62 r. 35(1)-(2)", none, some rr, rr)
        let rawDl := addDays trigDt reviewClockDays
        let (dlDt, rollDays) ← match rollCourtDay holDays true rawDl with
          | some pair => .ok pair
          | none => .error "Holiday rollover fuel exhausted rolling review deadline"
        let (filOut, withinOut, overdueOut, proceedOut) ← match filOpt with
          | none => .ok (none, none, none, none)
          | some fDt =>
            if fDt.toKey < trigDt.toKey then
              .error "filing_date cannot precede trigger_date"
            let (w, ov) := evalTimeliness fDt dlDt
            let proc := match stage with
              | .r33MasterReview => r33CanProceed w (certOut.getD false)
              | .r34WrittenReasons => w
              | .r35JudgeReview => r35CanProceed w (reasonsOut.getD false)
            .ok (some fDt.toISO, some w, some ov, some proc)
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := "cap4a_o62_cjr_post_2009"
          governingDate := govDt
          statutoryCitation := citation
          leanTheorems := reviewLeanTheorems
          reviewStage := some stage.toSlug
          deadlineLimitValue := some reviewClockDays
          deadlineLimitUnit := some "days"
          shortPeriodO3R25 := some false
          courtOfficeFiling := some true
          eventDate := some trigDt.toISO
          rawDeadlineDate := some rawDl.toISO
          deadlineDate := some dlDt.toISO
          rolloverDays := some rollDays
          filingDate := filOut
          withinTime := withinOut
          daysOverdue := overdueOut
          certificateSigned := certOut
          writtenReasonsRequested := reasonsOut
          prerequisiteSatisfied := some prereqOk
          applicationMayProceed := proceedOut
        })
      | .courtScaleAndThresholds =>
        rejectNonEmpty [
          ("deadline_action", actionStr), ("event_date", eventStr), ("filing_date", filingStr),
          ("court_leave_granted", leaveStr), ("offeror", offerorStr), ("offer_date", offerDtStr),
          ("acceptance_date", acceptDtStr), ("other_party_agreed_costs", agreedStr),
          ("offered_amount_cents", offeredStr), ("taxed_allowed_cents", allowedStr),
          ("judgment_rate_bps", jrateStr), ("days_post_deadline", daysPostStr),
          ("review_stage", stageStr), ("trigger_date", triggerStr),
          ("certificate_signed", certSignedStr), ("written_reasons_requested", reasonsReqStr)
        ]
        let sc ← match parseScaleCheck scaleStr with
          | some s => .ok s
          | none => .error s!"Invalid scale_check: {scaleStr}"
        match sc with
        | .chiefJudicialClerk200k =>
          rejectNonEmpty [
            ("commenced_in_court", courtStr), ("judgment_amount_cents", judgmentStr),
            ("sufficient_reason_for_hc", suffHcStr), ("hc_equivalent_costs_cents", hcCostsStr),
            ("pecuniary_loss_proved", lossProvedStr), ("actual_loss_cents", actualLossStr),
            ("solicitor_equivalent_cents", solEquivStr), ("hours_tenths", hoursTenthsStr),
            ("disbursements_cents", disbStr), ("legally_represented", legallyRepStr),
            ("court_fees_cents", courtFeesStr)
          ]
          let billOpt ← parseNatOpt "bill_amount_cents" billStr 0 maxCentsBound
          let bill ← match billOpt with
            | some n => .ok n
            | none => .error "bill_amount_cents is required"
          let elig := isCjcEligible bill
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := "cap4a_o62_cjr_post_2009"
            governingDate := govDt
            statutoryCitation := "Cap. 4A O. 62 r. 13(1A)"
            leanTheorems := scaleLeanTheorems
            scaleCheck := some sc.toSlug
            billAmountCents := some bill
            cjcLimitCents := some cjcLimitPost2009Cents
            preCjrCjcLimitCents := some cjcLimitPre2009Cents
            cjcProvisionalTaxationEligible := some elig
            requiresTaxingMaster := some (!elig)
            pd143CallOverReturnDays? := some pd143CallOverReturnDays
            pd143ObjectionsClearDays? := some pd143ObjectionsClearDays
            pd143SummaryAppendix? := some pd143Appendix
            pd143ReferenceNote? := some pd143Note
          })
        | .hcVsDcCostsPenalty =>
          rejectNonEmpty [
            ("bill_amount_cents", billStr), ("pecuniary_loss_proved", lossProvedStr),
            ("actual_loss_cents", actualLossStr), ("solicitor_equivalent_cents", solEquivStr),
            ("hours_tenths", hoursTenthsStr), ("disbursements_cents", disbStr),
            ("legally_represented", legallyRepStr), ("court_fees_cents", courtFeesStr)
          ]
          let court ← match parseCourt courtStr with
            | some c => .ok c
            | none => .error s!"Invalid commenced_in_court: {courtStr}"
          let judgOpt ← parseNatOpt "judgment_amount_cents" judgmentStr 0 maxCentsBound
          let judg ← match judgOpt with
            | some n => .ok n
            | none => .error "judgment_amount_cents is required"
          let suffOpt ← parseBoolOpt "sufficient_reason_for_hc" suffHcStr
          let hcCostsOpt ← parseNatOpt "hc_equivalent_costs_cents" hcCostsStr 0 maxCentsBound
          let dcLimit := dcLimitForDate govDt
          let (regime, citation) :=
            if govDt.toKey < dc3mCutoff.toKey then
              ("cap336_dc_limit_1m_pre_2018_12_03", "Cap. 336 s. 32(1) (pre-2018); Cap. 336H O. 62 r. 32(1A)")
            else
              ("cap336_dc_limit_3m_post_2018_12_03", "Cap. 336 s. 32(1) (L.N. 131/2018); Cap. 336H O. 62 r. 32(1A)")
          let (suffOut, penalty, scaleSlug) ← match court with
            | .districtCourt =>
              if suffOpt.isSome then
                .error "sufficient_reason_for_hc is only allowed when commenced_in_court='high_court'"
              .ok (none, false, "district_court_two_thirds")
            | .highCourt =>
              let sv := suffOpt.getD false
              let pen := decide (judg ≤ dcLimit) && (!sv)
              let ss := if pen then "district_court_two_thirds" else "high_court_full"
              .ok (some sv, pen, ss)
          let maxAllowedOpt := hcCostsOpt.map (fun hc =>
            if scaleSlug == "district_court_two_thirds" then twoThirdsCap hc else hc)
          .ok (renderReceiptJson {
            mode := mode
            regimeApplied := regime
            governingDate := govDt
            statutoryCitation := citation
            leanTheorems := scaleLeanTheorems
            scaleCheck := some sc.toSlug
            commencedInCourt := some court.toSlug
            dcJurisdictionLimitCents := some dcLimit
            judgmentAmountCents := some judg
            sufficientReasonForHc := suffOut
            dcScalePenaltyTriggered := some penalty
            applicableScale := some scaleSlug
            hcEquivalentCostsCents := hcCostsOpt
            maxAllowedCostsCents := maxAllowedOpt
          })
        | .litigantInPersonR28a =>
          rejectNonEmpty [
            ("bill_amount_cents", billStr), ("commenced_in_court", courtStr),
            ("judgment_amount_cents", judgmentStr), ("sufficient_reason_for_hc", suffHcStr),
            ("hc_equivalent_costs_cents", hcCostsStr), ("legally_represented", legallyRepStr),
            ("court_fees_cents", courtFeesStr)
          ]
          let lossProved ← parseBoolStrict "pecuniary_loss_proved" lossProvedStr
          let disbOpt ← parseNatOpt "disbursements_cents" disbStr 0 maxCentsBound
          let disbVal := disbOpt.getD 0
          let (tCap, tAllowed, sch2App, tier, noteOpt) ←
            if lossProved then
              if hoursTenthsStr != "" then
                .error "hours_tenths is only allowed when pecuniary_loss_proved=false"
              let alOpt ← parseNatOpt "actual_loss_cents" actualLossStr 0 maxCentsBound
              let seOpt ← parseNatOpt "solicitor_equivalent_cents" solEquivStr 0 maxCentsBound
              let al ← match alOpt with
                | some n => .ok n
                | none => .error "actual_loss_cents is required"
              let se ← match seOpt with
                | some n => .ok n
                | none => .error "solicitor_equivalent_cents is required"
              let (c, a, s2) := lipWithLossAllowed al se
              .ok (c, a, s2, tier3, none)
            else
              if actualLossStr != "" then
                .error "actual_loss_cents requires pecuniary_loss_proved=true"
              let htOpt ← parseNatOpt "hours_tenths" hoursTenthsStr 0 maxHourTenthsBound
              let ht ← match htOpt with
                | some n => .ok n
                | none => .error "hours_tenths is required"
              let seOpt ← parseNatOpt "solicitor_equivalent_cents" solEquivStr 0 maxCentsBound
              let (c, a, s2) := lipNoLossAllowed ht seOpt
              let (t, nOpt) := match seOpt with
                | some _ => (tier3, none)
                | none => (
                    tier1,
                    some "O. 62 r. 28A(2) 2/3 solicitor-equivalent cap was not verified because solicitor_equivalent_cents was omitted."
                  )
              .ok (c, a, s2, t, nOpt)
          .ok (renderReceiptJson {
            mode := mode
            verificationTier := tier
            regimeApplied := "cap4a_o62_r28a_lip"
            governingDate := govDt
            statutoryCitation := "Cap. 4A O. 62 r. 28A(1)-(5)"
            leanTheorems := scaleLeanTheorems
            scaleCheck := some sc.toSlug
            pecuniaryLossProved := some lossProved
            timeCapCents := some tCap
            timeAllowedCents := some tAllowed
            disbursementsCents := some disbVal
            totalAllowedCents := some (tAllowed + disbVal)
            sch2FixedCostsApplicable := some sch2App
            scopeNote := noteOpt
          })
        | .defaultJudgmentSch2Fixed =>
          rejectNonEmpty [
            ("bill_amount_cents", billStr), ("commenced_in_court", courtStr),
            ("sufficient_reason_for_hc", suffHcStr), ("hc_equivalent_costs_cents", hcCostsStr),
            ("pecuniary_loss_proved", lossProvedStr), ("actual_loss_cents", actualLossStr),
            ("solicitor_equivalent_cents", solEquivStr), ("hours_tenths", hoursTenthsStr),
            ("disbursements_cents", disbStr)
          ]
          let legallyRep ← parseBoolStrict "legally_represented" legallyRepStr
          let feesOpt ← parseNatOpt "court_fees_cents" courtFeesStr 0 maxCentsBound
          let feesVal := feesOpt.getD 0
          let judgOpt ← parseNatOpt "judgment_amount_cents" judgmentStr 0 maxCentsBound
          let dcLimit := dcLimitForDate govDt
          let fixedProfit := sch2FixedDefaultProfit legallyRep
          let (tier, scopeNote) :=
            if !legallyRep then
              (tier3, "Cap. 4A O. 62 r. 28A(5) excludes Sch. 2 fixed costs for litigants in person.")
            else
              match judgOpt with
              | none => (
                  tier1,
                  "Single-defendant ordinary-service O. 13/O. 19 HC scope; judgment_amount_cents omitted so District Court threshold eligibility is unverified."
                )
              | some j =>
                if j ≤ dcLimit then
                  (
                    tier1,
                    "Single-defendant ordinary-service O. 13/O. 19 HC scope; judgment_amount_cents is within the District Court limit so reduced/DC-scale fixed costs may apply."
                  )
                else
                  (tier3, "Single-defendant ordinary-service O. 13/O. 19 High Court default judgment scope.")
          let citation :=
            if legallyRep then "Cap. 4A O. 62 r. 32 & Sch. 2 Pt. II"
            else "Cap. 4A O. 62 r. 28A(5) (Sch. 2 excluded for LIP)"
          .ok (renderReceiptJson {
            mode := mode
            verificationTier := tier
            regimeApplied := "cap4a_o62_sch2_post_2009"
            governingDate := govDt
            statutoryCitation := citation
            leanTheorems := scaleLeanTheorems
            scaleCheck := some sc.toSlug
            dcJurisdictionLimitCents := some dcLimit
            judgmentAmountCents := judgOpt
            legallyRepresented := some legallyRep
            sch2FixedCostsApplicable := some legallyRep
            fixedProfitCostsCents := some fixedProfit
            courtFeesCents := some feesVal
            totalFixedCostsCents := some (fixedProfit + feesVal)
            scopeNote := some scopeNote
          })
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  else
    IO.eprintln "Usage: hk-rules cap4a-taxation-costs <32 positional args>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap4a-taxation-costs", runCli)
]

end HKRules.Rules.Cap4A.RhcTaxationCostsScale
