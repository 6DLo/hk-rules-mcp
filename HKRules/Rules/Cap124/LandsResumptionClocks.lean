/-
  HKRules.Rules.Cap124.LandsResumptionClocks
  Clean-room formalization of the Hong Kong Lands Resumption Ordinance (Cap. 124)
  pre- and post-2023-09-01 (Ord. No. 25 of 2023) statutory clocks, valuation rules,
  exclusions, and daily statutory interest:
  - Mode 1 (`proposal_objection_clock`): Part 2 (ss. 2A-2G) & Part 4 (ss. 5A-5H)
    * 60-day objection windows (ss. 2B(1), 2D(1), 5C(1)), standing & formal validity,
      and invalidity of compensation/assistance grounds (ss. 2E(2)-(3), 5C(4)-(5))
    * 14-day objector reply-response window (ss. 2E(4)-(6), 5D(1)-(3)) vs mere
      unwithdrawn submission notice (ss. 2E(5), 5D(2))
    * CE in Council submission clocks: 5m (s. 2G(2)(a)), later of 5m/3m (s. 2G(2)(b)),
      3m objected boundary adjustment (s. 5G(1)) vs Secretary s. 5F(1) no-objection route,
      Secretary 2m extensions capped at 3x2m = 6m (ss. 2G(3), 5G(2)), parallel Cap. 131
      pending-approval hold, and s. 23(1)-(2) legacy-boundary carve-out
  - Mode 2 (`reversion_and_claim_clocks`): ss. 4, 4A, 5, 6, 8, 17(5)-(6), 18 & 18A
    * s. 4(3) & s. 5: 1-month statutory minimum notice period (standard CE-authorized
      practice is 3 months; s. 4(3A) publicity eff. 2023-09-01); FSI vs Government
      vesting; s. 4A purchase-by-agreement exclusion
    * s. 6(1) 28-day offer/notice clock & s. 6(3)(a) 28-day offer acceptance clock
    * s. 8(3) 1-year unnotified claim clock (+ CE extension)
    * s. 18A(2) 1-year contiguous/adjacent land application (eff. 2023-09-01; s. 23(4)(a))
    * s. 17(5) 5-year Treasury claim clock & s. 18 6-month absent-owner clock
  - Mode 3 (`valuation_and_exclusions`): ss. 6(2A), 8(4), 10(2), 11, 12 & 17(3)
    * 1984-01-13 Ord. No. 5 of 1984 cutoff on s. 10(2)(e) moving expenses & professional costs
    * Strict disallowance of s. 12(a) compulsory allowance, s. 12(b) lease-breaching use,
      s. 11(2)(a)/(3)(a) illegal rental enhancement, non-enforceable s. 12(c) expectancy,
      and non-repair s. 11(1)(b) post-s. 4(1) improvements; s. 12(aa) Cap. 131 blight
      add-back; s. 11(3)(b) repair abatement; s. 11(3)(c) unfit habitation site+materials
  - Mode 4 (`statutory_interest`): ss. 2(1), 16A(1)-(4), 17(3)-(3A) & 23(3)
    * Transitional split at reversion_date 2023-09-01: legacy Ord. No. 6 of 2001 lowest
      24-hour call rate floor vs reformed HKAB 1-month HKD Interest Settlement Rate
    * Exact integer Actual/365 daily simple interest, two-segment s. 16A provisional
      payment interest stop & s. 16A(4) civil-debt overpayment, and zero interest on
      professional costs/remuneration (s. 17(3))

  Pure Lean 4.36.0 formalization with zero external dependencies and exact Nat arithmetic.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap124.LandsResumptionClocks

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum rolloverDayNum)

/-! ## Statutory Constants & Cutoffs -/

def cap124RuleId : String :=
  "property.cap124.lands_resumption_clocks"

def cap124TierProved : String :=
  "tier3_lean4_proved"

def cap124TierStepDown : String :=
  "tier1_official_vectors"

def ord5_1984Cutoff : YMD := { year := 1984, month := 1, day := 13 }
def ord25_2023Cutoff : YMD := { year := 2023, month := 9, day := 1 }

def objectionWindowDays : Nat := 60
def replyResponseWindowDays : Nat := 14
def s2gInitialSubmissionMonths : Nat := 5
def s2gAmendmentSubmissionMonths : Nat := 3
def s5gAdjustmentSubmissionMonths : Nat := 3
def secretaryExtensionStepMonths : Nat := 2
def secretaryMaxExtensions : Nat := 3
def s4MinNoticeMonths : Nat := 1
def s4StandardPracticeMonths : Nat := 3
def s6AuthorityDays : Nat := 28
def s6OfferAcceptanceDays : Nat := 28
def s8UnnotifiedClaimMonths : Nat := 12
def s18aContiguousAppMonths : Nat := 12
def s17_5TreasuryMonths : Nat := 60
def s18AbsentOwnerMonths : Nat := 6

def minSupportedYear : Nat := 1900
def maxSupportedYear : Nat := 2100
def maxNoticeMonths : Nat := 120
def maxStipulatedDays : Nat := 365
def maxAmountCents : Nat := 1000000000000000
def maxRateBps : Nat := 100000
def bpsDenominator : Nat := 10000
def dayCountBasisDays : Nat := 365
def maxWeatherDates : Nat := 62
def maxNonPubCarryforwardDays : Nat := 4

def mode1Theorems : List String := [
  "HKRules.Rules.Cap124.LandsResumptionClocks.pre_2023_09_01_no_statutory_objection_regime",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s2e_compensation_only_objection_always_invalid",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s2b_non_interest_holder_objection_always_invalid",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s2e_withdrawn_objection_always_invalid",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s2g_secretary_extensions_bounded_by_6_months",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s2g_amendment_submission_never_earlier_than_proposal_5m",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s5f_no_objection_routes_to_secretary",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s2e_mere_unwithdrawn_notice_not_reply",
  "HKRules.Rules.Cap124.LandsResumptionClocks.no_delivered_objection_never_valid",
  "HKRules.Rules.Cap124.LandsResumptionClocks.invalid_or_absent_objection_never_triggers_14d_reply"
]

def mode2Theorems : List String := [
  "HKRules.Rules.Cap124.LandsResumptionClocks.s4_3_statutory_floor_le_standard_practice",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s5_undivided_share_vests_in_fsi",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s4a_purchase_by_agreement_prevents_reversion",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s6_3a_unaccepted_offer_opens_tribunal",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s18a_not_in_force_before_2023_09_01",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s18a_ce_extension_never_shortens_deadline"
]

def mode3Theorems : List String := [
  "HKRules.Rules.Cap124.LandsResumptionClocks.s12a_compulsory_allowance_always_zero_allowed",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s12b_illegal_lease_use_always_excluded",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s11_3a_illegal_rental_always_excluded",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s12c_expectancy_allowed_iff_enforceable_as_of_right",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s11_1b_post_notice_improvement_allowed_iff_repair",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s10_2e_pre_1984_excluded",
  "HKRules.Rules.Cap124.LandsResumptionClocks.valuation_conservation_when_fit_for_habitation",
  "HKRules.Rules.Cap124.LandsResumptionClocks.valuation_interest_bearing_split_exact"
]

def mode4Theorems : List String := [
  "HKRules.Rules.Cap124.LandsResumptionClocks.s23_3_interest_regime_partition",
  "HKRules.Rules.Cap124.LandsResumptionClocks.legacy_24h_call_floor_always_enforced",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s17_3_costs_always_zero_interest",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s16a_segment_days_partition",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s16a_principal_and_overpayment_conservation",
  "HKRules.Rules.Cap124.LandsResumptionClocks.s16a_overpayment_zero_segment2_interest",
  "HKRules.Rules.Cap124.LandsResumptionClocks.daily_simple_interest_monotone_principal",
  "HKRules.Rules.Cap124.LandsResumptionClocks.daily_simple_interest_zero_when_zero",
  "HKRules.Rules.Cap124.LandsResumptionClocks.post_2023_multiday_scalar_rate_steps_down_to_tier1",
  "HKRules.Rules.Cap124.LandsResumptionClocks.mode4_pre_1984_order_excludes_professional_costs"
]

/-! ## Domain Enumerations -/

inductive NoticeKind where
  | proposalS2a
  | amendmentS2c
  | boundaryAdjustmentS5b
  deriving Repr, DecidableEq

def NoticeKind.toSlug : NoticeKind → String
  | .proposalS2a => "proposal_s2a"
  | .amendmentS2c => "amendment_s2c"
  | .boundaryAdjustmentS5b => "boundary_adjustment_s5b"

def parseNoticeKind : String → Option NoticeKind
  | "proposal_s2a" => some .proposalS2a
  | "amendment_s2c" => some .amendmentS2c
  | "boundary_adjustment_s5b" => some .boundaryAdjustmentS5b
  | _ => none

inductive ObjectorStanding where
  | owner
  | occupier
  | rightHolder
  | generalPublicNoInterest
  deriving Repr, DecidableEq

def parseObjectorStanding : String → Option ObjectorStanding
  | "owner" => some .owner
  | "occupier" => some .occupier
  | "right_holder" => some .rightHolder
  | "general_public_no_interest" => some .generalPublicNoInterest
  | _ => none

def ObjectorStanding.hasStanding : ObjectorStanding → Bool
  | .generalPublicNoInterest => false
  | _ => true

inductive ObjectionGroundKind where
  | nonCompensationMerits
  | compensationOrAssistanceOnly
  | mixedMeritsAndCompensation
  deriving Repr, DecidableEq

def parseObjectionGroundKind : String → Option ObjectionGroundKind
  | "non_compensation_merits" => some .nonCompensationMerits
  | "compensation_or_assistance_only" => some .compensationOrAssistanceOnly
  | "mixed_merits_and_compensation" => some .mixedMeritsAndCompensation
  | _ => none

inductive LandInterestKind where
  | wholeLotOrSection
  | undividedShare
  deriving Repr, DecidableEq

def parseLandInterestKind : String → Option LandInterestKind
  | "whole_lot_or_section" => some .wholeLotOrSection
  | "undivided_share" => some .undividedShare
  | _ => none

inductive S6ActionKind where
  | noneNotifiedS8Route
  | offerS6_1a
  | claimNoticeS6_1b
  deriving Repr, DecidableEq

def S6ActionKind.toSlug : S6ActionKind → String
  | .noneNotifiedS8Route => "none_notified_s8_route"
  | .offerS6_1a => "offer_s6_1_a"
  | .claimNoticeS6_1b => "claim_notice_s6_1_b"

def parseS6ActionKind : String → Option S6ActionKind
  | "none_notified_s8_route" => some .noneNotifiedS8Route
  | "offer_s6_1_a" => some .offerS6_1a
  | "claim_notice_s6_1_b" => some .claimNoticeS6_1b
  | _ => none

/-! ## Exact Calendar, Month-Clamping & Rollover Helpers -/

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let totalM := (d.year * 12 + (d.month - 1)) + months
  let ny := totalM / 12
  let nm := (totalM % 12) + 1
  let maxD := daysInMonth ny nm
  let nd := if d.day ≤ maxD then d.day else maxD
  { year := ny, month := nm, day := nd }

def addDaysYmd (d : YMD) (n : Nat) : YMD :=
  fromDayNum (toDayNum d + n)

def rolloverOpenDay (holidayDays weatherDays : List Nat) (d : YMD) : YMD :=
  let raw := toDayNum d
  match rolloverDayNum holidayDays weatherDays 366 raw with
  | some (eff, _) => fromDayNum eff
  | none => d

def ymdMax (a b : YMD) : YMD :=
  if a.toKey ≥ b.toKey then a else b

def pad4 (n : Nat) : String :=
  if n < 10 then s!"000{n}"
  else if n < 100 then s!"00{n}"
  else if n < 1000 then s!"0{n}"
  else toString n

def pad2Nat (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

def formatYmd (d : YMD) : String :=
  s!"{pad4 d.year}-{pad2Nat d.month}-{pad2Nat d.day}"

private def isAsciiDigit (c : Char) : Bool :=
  c ≥ '0' && c ≤ '9'

private def parseAsciiNat (s : String) : Option Nat :=
  if s.isEmpty then none
  else if s.toList.all isAsciiDigit then s.toNat?
  else none

/-- Strict canonical ASCII `YYYY-MM-DD` parser rejecting whitespace and non-ASCII digits. -/
def parseIsoStrict (s : String) : Option YMD :=
  let cs := s.toList
  if cs.length != 10 then none
  else
    match cs with
    | [y1, y2, y3, y4, '-', m1, m2, '-', d1, d2] =>
      let yStr := String.ofList [y1, y2, y3, y4]
      let mStr := String.ofList [m1, m2]
      let dStr := String.ofList [d1, d2]
      match parseAsciiNat yStr, parseAsciiNat mStr, parseAsciiNat dStr with
      | some y, some m, some d =>
        let maxDay := daysInMonth y m
        if y ≥ minSupportedYear && y ≤ maxSupportedYear && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
          some { year := y, month := m, day := d }
        else
          none
      | _, _, _ => none
    | _ => none

/-! ## Mode 1 Core Logic: Proposal / Amendment / Boundary Adjustment Clocks -/

def extensionMonthsFor (extGranted : Nat) : Nat :=
  secretaryExtensionStepMonths * extGranted

def isReform2023InForce (d : YMD) : Bool :=
  decide (ord25_2023Cutoff.toKey ≤ d.toKey)

def proposalObjectionInvalidityReason
    (standing : ObjectorStanding)
    (identifies : Bool)
    (groundKind : ObjectionGroundKind)
    (withdrawn : Bool)
    (timelyOpt : Option Bool) : Option String :=
  if !standing.hasStanding then
    some "no_statutory_standing_must_be_owner_occupier_or_right_holder"
  else if !identifies then
    some "missing_standing_or_alleged_effect_particulars"
  else if groundKind == .compensationOrAssistanceOnly then
    some "compensation_or_assistance_ground_invalid_s2e_2_s5c_4"
  else if withdrawn then
    some "objection_withdrawn_treated_as_not_made"
  else if timelyOpt == some false then
    some "delivered_after_60_day_objection_deadline"
  else
    none

def evalReplyTriggers14d (hasReply : Bool) (replyIsMereUnwithdrawn : Bool) (objValidOpt : Option Bool) : Bool :=
  hasReply && !replyIsMereUnwithdrawn && (objValidOpt == some true)

def evalPart4Routing (noticeKind : NoticeKind) (hasValidUnwithdrawn : Bool) : String × Bool :=
  match noticeKind with
  | .boundaryAdjustmentS5b =>
    if !hasValidUnwithdrawn then
      ("secretary_for_development_s5f", false)
    else
      ("chief_executive_in_council", true)
  | _ => ("chief_executive_in_council", true)

def s2gAmendmentBaseEnd (effInitObj effAmendObj : YMD) : YMD :=
  let limbA := addMonthsClamped effInitObj s2gInitialSubmissionMonths
  let limbB := addMonthsClamped effAmendObj s2gAmendmentSubmissionMonths
  ymdMax limbA limbB

def proposalProcedureApplies
    (noticeKind : NoticeKind)
    (pubDate : YMD)
    (legacyS23 : Bool)
    (s5bBarred : Bool) : Bool :=
  if !isReform2023InForce pubDate then false
  else if legacyS23 then false
  else if noticeKind == .boundaryAdjustmentS5b && s5bBarred then false
  else true

def evalProposalObjectionValid
    (noticeKind : NoticeKind)
    (pubDate : YMD)
    (legacyS23 : Bool)
    (s5bBarred : Bool)
    (standing : ObjectorStanding)
    (identifies : Bool)
    (groundKind : ObjectionGroundKind)
    (withdrawn : Bool)
    (timelyOpt : Option Bool) : Bool :=
  if !proposalProcedureApplies noticeKind pubDate legacyS23 s5bBarred then false
  else (proposalObjectionInvalidityReason standing identifies groundKind withdrawn timelyOpt).isNone

def evalProposalObjectionValidOpt
    (noticeKind : NoticeKind)
    (pubDate : YMD)
    (legacyS23 : Bool)
    (s5bBarred : Bool)
    (hasDeliveredObj : Bool)
    (standing : ObjectorStanding)
    (identifies : Bool)
    (groundKind : ObjectionGroundKind)
    (withdrawn : Bool)
    (timelyOpt : Option Bool) : Option Bool :=
  if !proposalProcedureApplies noticeKind pubDate legacyS23 s5bBarred then some false
  else if !hasDeliveredObj then none
  else some (proposalObjectionInvalidityReason standing identifies groundKind withdrawn timelyOpt).isNone

/-! ## Mode 2 Core Logic: Reversion & Claim Clocks -/

def ceLongerPeriodAuthorized (noticeMonths : Nat) : Bool :=
  decide (s4MinNoticeMonths < noticeMonths)

def evalReversionVesting (purchasedS4a : Bool) (interestKind : LandInterestKind) : Bool × String :=
  if purchasedS4a then
    (false, "none_purchased_under_s4a")
  else
    match interestKind with
    | .undividedShare => (true, "The_Financial_Secretary_Incorporated")
    | .wholeLotOrSection => (true, "HKSAR_Government")

def evalS6OfferTribunalOpen (acceptedInTime : Bool) : Bool :=
  !acceptedInTime

def s18aGoverningDeadline (eff1y : YMD) (ceExtEffOpt : Option YMD) : YMD :=
  match ceExtEffOpt with
  | none => eff1y
  | some ce => ymdMax eff1y ce

def evalS18aTimely (appDate effDeadline : YMD) : Bool :=
  isReform2023InForce appDate && decide (appDate.toKey ≤ effDeadline.toKey)

/-! ## Mode 3 Core Logic: Valuation & Statutory Exclusions -/

structure ValuationInput where
  orderDate : YMD
  openMarketValueCents : Nat
  cap131BlightAddbackCents : Nat
  easementValueCents : Nat
  severanceLossCents : Nat
  businessRemovalLossCents : Nat
  movingExpensesCents : Nat
  professionalCostsCents : Nat
  compulsoryAllowanceClaimedCents : Nat
  illegalLeaseUseUpliftCents : Nat
  illegalRentalEnhancementCents : Nat
  discretionaryExpectancyClaimedCents : Nat
  expectancyEnforceableAsOfRight : Bool
  postS4NoticeImprovementCents : Nat
  improvementNecessaryForRepair : Bool
  nuisanceAbatementCostCents : Nat
  unfitForHabitation : Bool
  siteAndMaterialsValueCents : Nat
  deriving Repr, DecidableEq

structure ValuationOutput where
  ord5InForce : Bool
  grossClaimedCents : Nat
  assessedLandAndBuildingCents : Nat
  blightAddbackAppliedCents : Nat
  s11_3bAbatementDeductionCents : Nat
  allowedExpectancyCents : Nat
  allowedPostS4RepairCents : Nat
  allowedMovingExpensesCents : Nat
  disallowedS12aCents : Nat
  disallowedS12bCents : Nat
  disallowedS11_3aCents : Nat
  disallowedS12cCents : Nat
  disallowedS11_1bCents : Nat
  disallowedPre1984Cents : Nat
  totalDisallowedCents : Nat
  interestBearingCompensationCents : Nat
  nonInterestBearingCostsCents : Nat
  totalStatutoryCompensationCents : Nat
  deriving Repr, DecidableEq

def evalValuation (inp : ValuationInput) : ValuationOutput :=
  let ord5InForce := decide (ord5_1984Cutoff.toKey ≤ inp.orderDate.toKey)
  let disallowedS12a := inp.compulsoryAllowanceClaimedCents
  let disallowedS12b := inp.illegalLeaseUseUpliftCents
  let disallowedS11_3a := inp.illegalRentalEnhancementCents
  let rawAllowedExp := if inp.expectancyEnforceableAsOfRight then inp.discretionaryExpectancyClaimedCents else 0
  let disallowedS12c := if inp.expectancyEnforceableAsOfRight then 0 else inp.discretionaryExpectancyClaimedCents
  let rawAllowedImp := if inp.improvementNecessaryForRepair then inp.postS4NoticeImprovementCents else 0
  let disallowedS11_1b := if inp.improvementNecessaryForRepair then 0 else inp.postS4NoticeImprovementCents
  let allowedMoving := if ord5InForce then inp.movingExpensesCents else 0
  let allowedProf := if ord5InForce then inp.professionalCostsCents else 0
  let disallowedPre1984 := if ord5InForce then 0 else inp.movingExpensesCents + inp.professionalCostsCents
  let grossClaimed :=
    inp.openMarketValueCents + inp.cap131BlightAddbackCents + inp.compulsoryAllowanceClaimedCents +
    inp.illegalLeaseUseUpliftCents + inp.illegalRentalEnhancementCents +
    inp.discretionaryExpectancyClaimedCents + inp.postS4NoticeImprovementCents +
    inp.easementValueCents + inp.severanceLossCents + inp.businessRemovalLossCents +
    inp.movingExpensesCents + inp.professionalCostsCents
  let (assessedLand, abatementDed) :=
    if inp.unfitForHabitation then
      (inp.siteAndMaterialsValueCents, 0)
    else
      let preAbate := inp.openMarketValueCents + inp.cap131BlightAddbackCents + rawAllowedExp + rawAllowedImp
      let ded := if inp.nuisanceAbatementCostCents ≤ preAbate then inp.nuisanceAbatementCostCents else preAbate
      (preAbate - ded, ded)
  let interestBearing := assessedLand + inp.easementValueCents + inp.severanceLossCents + inp.businessRemovalLossCents + allowedMoving
  let totalComp := interestBearing + allowedProf
  let totalDisallowed :=
    disallowedS12a + disallowedS12b + disallowedS11_3a + disallowedS12c + disallowedS11_1b + disallowedPre1984
  {
    ord5InForce := ord5InForce
    grossClaimedCents := grossClaimed
    assessedLandAndBuildingCents := assessedLand
    blightAddbackAppliedCents := if inp.unfitForHabitation then 0 else inp.cap131BlightAddbackCents
    s11_3bAbatementDeductionCents := abatementDed
    allowedExpectancyCents := if inp.unfitForHabitation then 0 else rawAllowedExp
    allowedPostS4RepairCents := if inp.unfitForHabitation then 0 else rawAllowedImp
    allowedMovingExpensesCents := allowedMoving
    disallowedS12aCents := disallowedS12a
    disallowedS12bCents := disallowedS12b
    disallowedS11_3aCents := disallowedS11_3a
    disallowedS12cCents := disallowedS12c
    disallowedS11_1bCents := disallowedS11_1b
    disallowedPre1984Cents := disallowedPre1984
    totalDisallowedCents := totalDisallowed
    interestBearingCompensationCents := interestBearing
    nonInterestBearingCostsCents := allowedProf
    totalStatutoryCompensationCents := totalComp
  }

/-! ## Mode 4 Core Logic: Daily Statutory Interest & Provisional Payment -/

def dailySimpleInterest (principalCents rateBps days : Nat) : Nat :=
  (principalCents * rateBps * days) / (bpsDenominator * dayCountBasisDays)

def effectiveLegacyRateBps (awardedBps floorBps : Nat) : Nat :=
  if awardedBps < floorBps then floorBps else awardedBps

def interestRegimeIsReformed (reversionDate : YMD) : Bool :=
  decide (ord25_2023Cutoff.toKey ≤ reversionDate.toKey)

def mode4EffectiveTier (reversionDate : YMD) (totalDays : Nat) : String :=
  if interestRegimeIsReformed reversionDate && decide (1 < totalDays) then
    cap124TierStepDown
  else
    cap124TierProved

def recoverableProfCostsMode4 (effectiveOrderDate : YMD) (profCostsCents : Nat) : Nat :=
  if decide (ord5_1984Cutoff.toKey ≤ effectiveOrderDate.toKey) then
    profCostsCents
  else
    0

structure InterestEvalResult where
  segment1Days : Nat
  segment2Days : Nat
  totalDays : Nat
  provisionalInterestCents : Nat
  reducedPrincipalCents : Nat
  overpaymentRecoverableCents : Nat
  balanceInterestSegment1Cents : Nat
  balanceInterestSegment2Cents : Nat
  totalInterestCents : Nat
  interestOnCostsCents : Nat
  netFinalSettlementCents : Nat
  deriving Repr, DecidableEq

def evalStatutoryInterestCore
    (principalCents profCostsCents rate1Bps rate2Bps : Nat)
    (revDay endDay : Nat)
    (provDayOpt : Option Nat)
    (provCents : Nat) : InterestEvalResult :=
  let totalDays := endDay - revDay
  match provDayOpt with
  | none =>
    let int1 := dailySimpleInterest principalCents rate1Bps totalDays
    {
      segment1Days := totalDays
      segment2Days := 0
      totalDays := totalDays
      provisionalInterestCents := 0
      reducedPrincipalCents := principalCents
      overpaymentRecoverableCents := 0
      balanceInterestSegment1Cents := int1
      balanceInterestSegment2Cents := 0
      totalInterestCents := int1
      interestOnCostsCents := 0
      netFinalSettlementCents := principalCents + int1 + profCostsCents
    }
  | some provDay =>
    let seg1Days := provDay - revDay
    let seg2Days := endDay - provDay
    let provInt := dailySimpleInterest provCents rate1Bps seg1Days
    if provCents ≤ principalCents then
      let red := principalCents - provCents
      let bal1 := dailySimpleInterest red rate1Bps seg1Days
      let bal2 := dailySimpleInterest red rate2Bps seg2Days
      {
        segment1Days := seg1Days
        segment2Days := seg2Days
        totalDays := totalDays
        provisionalInterestCents := provInt
        reducedPrincipalCents := red
        overpaymentRecoverableCents := 0
        balanceInterestSegment1Cents := bal1
        balanceInterestSegment2Cents := bal2
        totalInterestCents := provInt + bal1 + bal2
        interestOnCostsCents := 0
        netFinalSettlementCents := red + bal1 + bal2 + profCostsCents
      }
    else
      let overpay := provCents - principalCents
      let awardInt := dailySimpleInterest principalCents rate1Bps seg1Days
      {
        segment1Days := seg1Days
        segment2Days := seg2Days
        totalDays := totalDays
        provisionalInterestCents := provInt
        reducedPrincipalCents := 0
        overpaymentRecoverableCents := overpay
        balanceInterestSegment1Cents := 0
        balanceInterestSegment2Cents := 0
        totalInterestCents := awardInt
        interestOnCostsCents := 0
        netFinalSettlementCents := profCostsCents
      }

/-! ## Universal General-Property Theorems (29 Kernel-Verified Invariants) -/

-- Mode 1 Theorems

theorem pre_2023_09_01_no_statutory_objection_regime
    (nk : NoticeKind) (d : YMD) (legacyS23 s5bBarred identifies withdrawn : Bool)
    (st : ObjectorStanding) (gk : ObjectionGroundKind) (timely : Option Bool)
    (hPre : d.toKey < ord25_2023Cutoff.toKey) :
    proposalProcedureApplies nk d legacyS23 s5bBarred = false ∧
      evalProposalObjectionValid nk d legacyS23 s5bBarred st identifies gk withdrawn timely = false := by
  have hNotInForce : isReform2023InForce d = false := by
    unfold isReform2023InForce
    simp only [decide_eq_false_iff_not]
    omega
  simp [proposalProcedureApplies, evalProposalObjectionValid, hNotInForce]

theorem s2e_compensation_only_objection_always_invalid
    (nk : NoticeKind) (d : YMD) (legacyS23 s5bBarred identifies withdrawn : Bool)
    (st : ObjectorStanding) (timely : Option Bool) :
    evalProposalObjectionValid nk d legacyS23 s5bBarred st identifies .compensationOrAssistanceOnly withdrawn timely = false := by
  unfold evalProposalObjectionValid proposalObjectionInvalidityReason
  cases proposalProcedureApplies nk d legacyS23 s5bBarred
  · rfl
  · cases st <;> cases identifies <;> simp [ObjectorStanding.hasStanding]

theorem s2b_non_interest_holder_objection_always_invalid
    (nk : NoticeKind) (d : YMD) (legacyS23 s5bBarred identifies withdrawn : Bool)
    (gk : ObjectionGroundKind) (timely : Option Bool) :
    evalProposalObjectionValid nk d legacyS23 s5bBarred .generalPublicNoInterest identifies gk withdrawn timely = false := by
  unfold evalProposalObjectionValid proposalObjectionInvalidityReason
  cases proposalProcedureApplies nk d legacyS23 s5bBarred <;> simp [ObjectorStanding.hasStanding]

theorem s2e_withdrawn_objection_always_invalid
    (nk : NoticeKind) (d : YMD) (legacyS23 s5bBarred identifies : Bool)
    (st : ObjectorStanding) (gk : ObjectionGroundKind) (timely : Option Bool) :
    evalProposalObjectionValid nk d legacyS23 s5bBarred st identifies gk true timely = false := by
  unfold evalProposalObjectionValid proposalObjectionInvalidityReason
  cases proposalProcedureApplies nk d legacyS23 s5bBarred
  · rfl
  · cases st <;> cases identifies <;> cases gk <;> simp [ObjectorStanding.hasStanding]

theorem s2g_secretary_extensions_bounded_by_6_months (ext : Nat) (h : ext ≤ secretaryMaxExtensions) :
    extensionMonthsFor ext ≤ 6 := by
  unfold extensionMonthsFor secretaryExtensionStepMonths secretaryMaxExtensions at *
  omega

theorem s2g_amendment_submission_never_earlier_than_proposal_5m (effInit effAmend : YMD) :
    (addMonthsClamped effInit s2gInitialSubmissionMonths).toKey ≤
      (s2gAmendmentBaseEnd effInit effAmend).toKey := by
  unfold s2gAmendmentBaseEnd ymdMax
  dsimp only
  split
  · exact Nat.le_refl _
  · next h => omega

theorem s5f_no_objection_routes_to_secretary :
    ∀ (hasObj : Bool),
      hasObj = false →
        evalPart4Routing .boundaryAdjustmentS5b hasObj = ("secretary_for_development_s5f", false) := by
  intro hasObj h
  subst h
  rfl

theorem s2e_mere_unwithdrawn_notice_not_reply (hasReply : Bool) (objValidOpt : Option Bool) :
    evalReplyTriggers14d hasReply true objValidOpt = false := by
  unfold evalReplyTriggers14d
  cases hasReply <;> rfl

theorem no_delivered_objection_never_valid
    (nk : NoticeKind) (d : YMD) (legacyS23 s5bBarred identifies withdrawn : Bool)
    (st : ObjectorStanding) (gk : ObjectionGroundKind) (timely : Option Bool)
    (hActive : proposalProcedureApplies nk d legacyS23 s5bBarred = true) :
    evalProposalObjectionValidOpt nk d legacyS23 s5bBarred false st identifies gk withdrawn timely = none := by
  simp [evalProposalObjectionValidOpt, hActive]

theorem invalid_or_absent_objection_never_triggers_14d_reply
    (hasReply replyMere : Bool) (objValidOpt : Option Bool)
    (hNotTrue : objValidOpt ≠ some true) :
    evalReplyTriggers14d hasReply replyMere objValidOpt = false := by
  unfold evalReplyTriggers14d
  cases objValidOpt with
  | none => cases hasReply <;> cases replyMere <;> rfl
  | some b =>
    cases b
    · cases hasReply <;> cases replyMere <;> rfl
    · exact absurd rfl hNotTrue

-- Mode 2 Theorems

theorem s4_3_statutory_floor_le_standard_practice (months : Nat) :
    s4MinNoticeMonths ≤ s4StandardPracticeMonths ∧
      (ceLongerPeriodAuthorized months = true ↔ s4MinNoticeMonths < months) := by
  constructor
  · decide
  · unfold ceLongerPeriodAuthorized
    simp

theorem s5_undivided_share_vests_in_fsi (ik : LandInterestKind) :
    (ik = .undividedShare → evalReversionVesting false ik = (true, "The_Financial_Secretary_Incorporated")) ∧
      (ik = .wholeLotOrSection → evalReversionVesting false ik = (true, "HKSAR_Government")) := by
  cases ik <;> simp [evalReversionVesting]

theorem s4a_purchase_by_agreement_prevents_reversion (ik : LandInterestKind) :
    (evalReversionVesting true ik).1 = false ∧
      (evalReversionVesting true ik).2 = "none_purchased_under_s4a" := by
  cases ik <;> simp [evalReversionVesting]

theorem s6_3a_unaccepted_offer_opens_tribunal (accepted : Bool) :
    accepted = false → evalS6OfferTribunalOpen accepted = true := by
  intro h
  subst h
  rfl

theorem s18a_not_in_force_before_2023_09_01 (appDate ddl : YMD)
    (hPre : appDate.toKey < ord25_2023Cutoff.toKey) :
    evalS18aTimely appDate ddl = false := by
  have hNot : isReform2023InForce appDate = false := by
    unfold isReform2023InForce
    simp only [decide_eq_false_iff_not]
    omega
  simp [evalS18aTimely, hNot]

theorem s18a_ce_extension_never_shortens_deadline (eff1y : YMD) (ceExtEffOpt : Option YMD) :
    eff1y.toKey ≤ (s18aGoverningDeadline eff1y ceExtEffOpt).toKey := by
  unfold s18aGoverningDeadline ymdMax
  cases ceExtEffOpt with
  | none => exact Nat.le_refl _
  | some ce =>
    dsimp only
    split
    · exact Nat.le_refl _
    · next h => omega

-- Mode 3 Theorems

theorem s12a_compulsory_allowance_always_zero_allowed (inp : ValuationInput) (extra : Nat) :
    (evalValuation inp).disallowedS12aCents = inp.compulsoryAllowanceClaimedCents ∧
      (evalValuation { inp with compulsoryAllowanceClaimedCents := extra }).totalStatutoryCompensationCents =
        (evalValuation inp).totalStatutoryCompensationCents := by
  unfold evalValuation
  constructor
  · rfl
  · cases inp.unfitForHabitation <;> rfl

theorem s12b_illegal_lease_use_always_excluded (inp : ValuationInput) (extra : Nat) :
    (evalValuation inp).disallowedS12bCents = inp.illegalLeaseUseUpliftCents ∧
      (evalValuation { inp with illegalLeaseUseUpliftCents := extra }).totalStatutoryCompensationCents =
        (evalValuation inp).totalStatutoryCompensationCents := by
  unfold evalValuation
  constructor
  · rfl
  · cases inp.unfitForHabitation <;> rfl

theorem s11_3a_illegal_rental_always_excluded (inp : ValuationInput) (extra : Nat) :
    (evalValuation inp).disallowedS11_3aCents = inp.illegalRentalEnhancementCents ∧
      (evalValuation { inp with illegalRentalEnhancementCents := extra }).totalStatutoryCompensationCents =
        (evalValuation inp).totalStatutoryCompensationCents := by
  unfold evalValuation
  constructor
  · rfl
  · cases inp.unfitForHabitation <;> rfl

theorem s12c_expectancy_allowed_iff_enforceable_as_of_right (inp : ValuationInput)
    (hFit : inp.unfitForHabitation = false) :
    (evalValuation inp).allowedExpectancyCents =
        (if inp.expectancyEnforceableAsOfRight then inp.discretionaryExpectancyClaimedCents else 0) ∧
      (evalValuation inp).disallowedS12cCents =
        (if inp.expectancyEnforceableAsOfRight then 0 else inp.discretionaryExpectancyClaimedCents) := by
  simp [evalValuation, hFit]

theorem s11_1b_post_notice_improvement_allowed_iff_repair (inp : ValuationInput)
    (hFit : inp.unfitForHabitation = false) :
    (evalValuation inp).allowedPostS4RepairCents =
        (if inp.improvementNecessaryForRepair then inp.postS4NoticeImprovementCents else 0) ∧
      (evalValuation inp).disallowedS11_1bCents =
        (if inp.improvementNecessaryForRepair then 0 else inp.postS4NoticeImprovementCents) := by
  simp [evalValuation, hFit]

theorem s10_2e_pre_1984_excluded (inp : ValuationInput)
    (hPre : inp.orderDate.toKey < ord5_1984Cutoff.toKey) :
    (evalValuation inp).allowedMovingExpensesCents = 0 ∧
      (evalValuation inp).nonInterestBearingCostsCents = 0 ∧
      (evalValuation inp).disallowedPre1984Cents = inp.movingExpensesCents + inp.professionalCostsCents := by
  have hFalse : decide (ord5_1984Cutoff.toKey ≤ inp.orderDate.toKey) = false := by
    simp only [decide_eq_false_iff_not]
    omega
  simp [evalValuation, hFalse]

theorem valuation_conservation_when_fit_for_habitation (inp : ValuationInput)
    (hFit : inp.unfitForHabitation = false) :
    (evalValuation inp).totalStatutoryCompensationCents +
      (evalValuation inp).totalDisallowedCents +
      (evalValuation inp).s11_3bAbatementDeductionCents =
      (evalValuation inp).grossClaimedCents := by
  simp only [evalValuation, hFit, Bool.false_eq_true, ↓reduceIte]
  split <;> split <;> split <;> split <;> omega

theorem valuation_interest_bearing_split_exact (inp : ValuationInput) :
    (evalValuation inp).interestBearingCompensationCents +
      (evalValuation inp).nonInterestBearingCostsCents =
      (evalValuation inp).totalStatutoryCompensationCents := by
  unfold evalValuation
  rfl

-- Mode 4 Theorems

theorem s23_3_interest_regime_partition (d : YMD) :
    (interestRegimeIsReformed d = true ↔ ord25_2023Cutoff.toKey ≤ d.toKey) ∧
      (interestRegimeIsReformed d = false ↔ d.toKey < ord25_2023Cutoff.toKey) := by
  unfold interestRegimeIsReformed
  constructor
  · simp
  · simp [Nat.not_le]

theorem legacy_24h_call_floor_always_enforced (awardedBps floorBps : Nat) :
    floorBps ≤ effectiveLegacyRateBps awardedBps floorBps ∧
      awardedBps ≤ effectiveLegacyRateBps awardedBps floorBps := by
  unfold effectiveLegacyRateBps
  split <;> omega

theorem s17_3_costs_always_zero_interest
    (principal profCosts r1 r2 revDay endDay provCents : Nat) (provOpt : Option Nat) :
    (evalStatutoryInterestCore principal profCosts r1 r2 revDay endDay provOpt provCents).interestOnCostsCents = 0 := by
  unfold evalStatutoryInterestCore
  cases provOpt with
  | none => rfl
  | some _ =>
    dsimp only
    split <;> rfl

theorem s16a_segment_days_partition
    (principal profCosts r1 r2 revDay provDay endDay provCents : Nat)
    (h1 : revDay ≤ provDay) (h2 : provDay ≤ endDay) :
    let res := evalStatutoryInterestCore principal profCosts r1 r2 revDay endDay (some provDay) provCents
    res.segment1Days + res.segment2Days = res.totalDays := by
  simp only [evalStatutoryInterestCore]
  split <;> dsimp <;> omega

theorem s16a_principal_and_overpayment_conservation
    (principal profCosts r1 r2 revDay provDay endDay provCents : Nat) :
    let res := evalStatutoryInterestCore principal profCosts r1 r2 revDay endDay (some provDay) provCents
    (provCents ≤ principal →
        res.reducedPrincipalCents = principal - provCents ∧ res.overpaymentRecoverableCents = 0) ∧
      (principal < provCents →
        res.reducedPrincipalCents = 0 ∧ res.overpaymentRecoverableCents = provCents - principal) := by
  simp only [evalStatutoryInterestCore]
  split
  · next hLe =>
    constructor
    · intro _; exact ⟨rfl, rfl⟩
    · intro hLt; omega
  · next hNotLe =>
    constructor
    · intro hLe; omega
    · intro _; exact ⟨rfl, rfl⟩

theorem s16a_overpayment_zero_segment2_interest
    (principal profCosts r1 r2 revDay provDay endDay provCents : Nat)
    (hGe : principal ≤ provCents) :
    (evalStatutoryInterestCore principal profCosts r1 r2 revDay endDay (some provDay) provCents).balanceInterestSegment2Cents = 0 := by
  simp only [evalStatutoryInterestCore]
  split
  · next hLe =>
    have hEq : principal - provCents = 0 := by omega
    simp [hEq, dailySimpleInterest]
  · rfl

theorem daily_simple_interest_monotone_principal (p1 p2 r d : Nat) (h : p1 ≤ p2) :
    dailySimpleInterest p1 r d ≤ dailySimpleInterest p2 r d := by
  unfold dailySimpleInterest
  apply Nat.div_le_div_right
  exact Nat.mul_le_mul_right d (Nat.mul_le_mul_right r h)

theorem daily_simple_interest_zero_when_zero (p r d : Nat) :
    dailySimpleInterest 0 r d = 0 ∧
      dailySimpleInterest p r 0 = 0 ∧
      dailySimpleInterest p 0 d = 0 := by
  unfold dailySimpleInterest
  simp

theorem post_2023_multiday_scalar_rate_steps_down_to_tier1
    (revDate : YMD) (totalDays : Nat)
    (hPost : ord25_2023Cutoff.toKey ≤ revDate.toKey)
    (hMulti : 1 < totalDays) :
    mode4EffectiveTier revDate totalDays = cap124TierStepDown := by
  unfold mode4EffectiveTier interestRegimeIsReformed
  simp [hPost, hMulti]

theorem mode4_pre_1984_order_excludes_professional_costs
    (orderDate : YMD) (profCosts : Nat)
    (hPre : orderDate.toKey < ord5_1984Cutoff.toKey) :
    recoverableProfCostsMode4 orderDate profCosts = 0 := by
  unfold recoverableProfCostsMode4
  have hNot : ¬ (ord5_1984Cutoff.toKey ≤ orderDate.toKey) := by omega
  simp [hNot]

/-! ## JSON Encoding & CLI Helpers -/

private def jOptStr : Option String → String
  | none => "null"
  | some s => jStr s

private def jOptNat : Option Nat → String
  | none => "null"
  | some n => jNat n

private def jOptBool : Option Bool → String
  | none => "null"
  | some b => jBool b

private def jStrList (xs : List String) : String :=
  jArr (xs.map jStr)

private def parseBoolStrict (s : String) : Option Bool :=
  match s with
  | "true" => some true
  | "false" => some false
  | _ => none

private def parseOptBool (s : String) : Except String (Option Bool) :=
  if s.isEmpty then .ok none
  else match parseBoolStrict s with
    | some b => .ok (some b)
    | none => .error s!"Invalid boolean: {s}"

private def parseBoundedNat (s : String) (lo hi : Nat) (field : String) : Except String Nat :=
  match parseAsciiNat s with
  | some n =>
    if n ≥ lo && n ≤ hi then .ok n
    else .error s!"Field '{field}' out of range [{lo}, {hi}]: {s}"
  | none => .error s!"Field '{field}' must be a non-negative integer: {s}"

private def parseDateListCsv (csv : String) (field : String) (maxLen : Option Nat) : Except String (List Nat) :=
  if csv.isEmpty then .ok []
  else
    let parts := csv.splitOn ","
    match maxLen with
    | some cap =>
      if parts.length > cap then
        .error s!"Field '{field}' exceeds max length {cap}"
      else
        parts.mapM fun item =>
          match parseIsoStrict item with
          | some d => .ok (toDayNum d)
          | none => .error s!"Invalid date in {field}: {item}"
    | none =>
      parts.mapM fun item =>
        match parseIsoStrict item with
        | some d => .ok (toDayNum d)
        | none => .error s!"Invalid date in {field}: {item}"

private def parseYearListCsv (csv : String) : Except String (List Nat) :=
  if csv.isEmpty then .ok []
  else
    (csv.splitOn ",").mapM fun item =>
      match parseAsciiNat item with
      | some y => .ok y
      | none => .error s!"Invalid coverage year: {item}"

private def allYearsCovered (checked coverage : List Nat) : Bool :=
  checked.all fun y => coverage.contains y

/-! ## CLI Subcommand Implementation (`cap124-lands-resumption`) -/

private def runMode1Cli (args : List String) : Except String String :=
  match args with
  | [nkStr, pubStr, initPubStr, legS23Str, standStr, identStr, groundStr, withdStr,
     delivStr, replyStr, mereStr, respStr, hasValidStr, s5bBarStr, par131Str, extStr,
     subStr, holCsv, weatherCsv, covCsv] => do
    let holDays ← parseDateListCsv holCsv "holidays" none
    let weatherDays ← parseDateListCsv weatherCsv "severe_weather_dates" (some maxWeatherDates)
    let covYears ← parseYearListCsv covCsv
    let nk ← match parseNoticeKind nkStr with
      | some k => .ok k
      | none => .error s!"Invalid notice_kind: {nkStr}"
    let pubDate ← match parseIsoStrict pubStr with
      | some d => .ok d
      | none => .error s!"Invalid notice_publication_date: {pubStr}"
    let initPubOpt : Option YMD ←
      if nk == .amendmentS2c then
        if initPubStr.isEmpty then
          .error "Field 'initial_proposal_notice_date' is required for notice_kind='amendment_s2c'."
        else match parseIsoStrict initPubStr with
          | some d =>
            if d.toKey > pubDate.toKey then
              .error "initial_proposal_notice_date must be <= notice_publication_date."
            else if isReform2023InForce pubDate && !isReform2023InForce d then
              .error "initial_proposal_notice_date cannot precede 2023-09-01 when notice_publication_date >= 2023-09-01."
            else .ok (some d)
          | none => .error s!"Invalid initial_proposal_notice_date: {initPubStr}"
      else
        if !initPubStr.isEmpty then
          .error s!"Field 'initial_proposal_notice_date' is only allowed for notice_kind='amendment_s2c'."
        else .ok none
    let legS23Opt ← parseOptBool legS23Str
    let hasValidOpt ← parseOptBool hasValidStr
    let s5bBarOpt ← parseOptBool s5bBarStr
    let (legacyS23, hasValidUnwithdrawn, s5bBarred) ←
      if nk == .boundaryAdjustmentS5b then
        if legS23Opt.isSome then
          .error "Field 'legacy_s23_specified_project' applies only to Part 2 notices."
        else
          .ok (false, hasValidOpt.getD true, s5bBarOpt.getD false)
      else
        if hasValidOpt.isSome then
          .error "Field 'has_valid_unwithdrawn_objections' is only allowed for boundary_adjustment_s5b."
        else if s5bBarOpt.isSome then
          .error "Field 's5b_affects_s4_notified_or_s5_reverted_land' is only allowed for boundary_adjustment_s5b."
        else
          .ok (legS23Opt.getD false, true, false)
    let standing ← match parseObjectorStanding (if standStr.isEmpty then "owner" else standStr) with
      | some s => .ok s
      | none => .error s!"Invalid objector_standing: {standStr}"
    let identifies ← (parseOptBool identStr).map (fun o => o.getD true)
    let groundKind ← match parseObjectionGroundKind (if groundStr.isEmpty then "non_compensation_merits" else groundStr) with
      | some g => .ok g
      | none => .error s!"Invalid objection_ground_kind: {groundStr}"
    let withdrawn ← (parseOptBool withdStr).map (fun o => o.getD false)
    let delivOpt : Option YMD ←
      if delivStr.isEmpty then .ok none
      else match parseIsoStrict delivStr with
        | some d =>
          if d.toKey < pubDate.toKey then .error "objection_delivery_date must be >= notice_publication_date."
          else .ok (some d)
        | none => .error s!"Invalid objection_delivery_date: {delivStr}"
    let replyOpt : Option YMD ←
      if replyStr.isEmpty then .ok none
      else match parseIsoStrict replyStr with
        | some d =>
          if d.toKey < pubDate.toKey then .error "authority_reply_date must be >= notice_publication_date."
          else match delivOpt with
            | some dv =>
              if d.toKey < dv.toKey then .error "authority_reply_date must be >= objection_delivery_date."
              else .ok (some d)
            | none => .ok (some d)
        | none => .error s!"Invalid authority_reply_date: {replyStr}"
    let mereOpt ← parseOptBool mereStr
    let replyMere ←
      match replyOpt with
      | some _ => .ok (mereOpt.getD false)
      | none =>
        if mereOpt.isSome then .error "Field 'reply_is_mere_unwithdrawn_notice' requires 'authority_reply_date'."
        else if !respStr.isEmpty then .error "Field 'objector_response_date' requires 'authority_reply_date'."
        else .ok false
    let respOpt : Option YMD ←
      if respStr.isEmpty then .ok none
      else match parseIsoStrict respStr, replyOpt with
        | some d, some rd =>
          if d.toKey < rd.toKey then .error "objector_response_date must be >= authority_reply_date."
          else .ok (some d)
        | _, _ => .error s!"Invalid objector_response_date: {respStr}"
    let par131 ← (parseOptBool par131Str).map (fun o => o.getD false)
    let extGranted ← parseBoundedNat (if extStr.isEmpty then "0" else extStr) 0 secretaryMaxExtensions "secretary_extensions_granted"
    let subOpt : Option YMD ←
      if subStr.isEmpty then .ok none
      else match parseIsoStrict subStr with
        | some d =>
          if d.toKey < pubDate.toKey then .error "ce_in_council_submission_date must be >= notice_publication_date."
          else .ok (some d)
        | none => .error s!"Invalid ce_in_council_submission_date: {subStr}"
    let maxExtMonths := secretaryExtensionStepMonths * secretaryMaxExtensions
    -- Short-circuit inactive regimes
    if !isReform2023InForce pubDate then
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap124RuleId),
        ("mode", jStr "proposal_objection_clock"),
        ("verification_tier", jStr cap124TierProved),
        ("notice_kind", jStr nk.toSlug),
        ("notice_publication_date", jStr (formatYmd pubDate)),
        ("regime_applied", jStr "pre_2023_09_01_no_statutory_objection_regime"),
        ("statutory_procedure_applies", jBool false),
        ("objection_window_days", "null"),
        ("raw_objection_deadline", "null"),
        ("effective_objection_deadline", "null"),
        ("objection_rollover_applied", jBool false),
        ("objection_timely", "null"),
        ("objection_valid", jBool false),
        ("compensation_ground_severed_invalid", jBool false),
        ("invalidity_reason", jStr "part2_and_part4_not_in_force_before_2023_09_01"),
        ("reply_triggers_14d_window", jBool false),
        ("reply_response_window_days", "null"),
        ("raw_reply_response_deadline", "null"),
        ("effective_reply_response_deadline", "null"),
        ("response_treated_as_given", "null"),
        ("authorization_authority", jStr "chief_executive_in_council_pre_2023_s3"),
        ("ce_submission_required", jBool false),
        ("cap131_submission_hold_active", jBool false),
        ("cap131_authorization_hold_active", jBool false),
        ("base_submission_months", "null"),
        ("extension_months_added", jNat 0),
        ("max_extension_months", jNat maxExtMonths),
        ("raw_submission_deadline", "null"),
        ("effective_submission_deadline", "null"),
        ("submission_timely", "null"),
        ("statutory_citation", jStr "Cap. 124 s. 3 (pre-2023-09-01; no Part 2/Part 4 statutory objection regime)"),
        ("lean_theorems", jStrList mode1Theorems)
      ])
    else if legacyS23 then
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap124RuleId),
        ("mode", jStr "proposal_objection_clock"),
        ("verification_tier", jStr cap124TierProved),
        ("notice_kind", jStr nk.toSlug),
        ("notice_publication_date", jStr (formatYmd pubDate)),
        ("regime_applied", jStr "post_2023_s23_legacy_project_exempt_from_part2"),
        ("statutory_procedure_applies", jBool false),
        ("objection_window_days", "null"),
        ("raw_objection_deadline", "null"),
        ("effective_objection_deadline", "null"),
        ("objection_rollover_applied", jBool false),
        ("objection_timely", "null"),
        ("objection_valid", jBool false),
        ("compensation_ground_severed_invalid", jBool false),
        ("invalidity_reason", jStr "exempted_by_s23_1_2_legacy_project_notice"),
        ("reply_triggers_14d_window", jBool false),
        ("reply_response_window_days", "null"),
        ("raw_reply_response_deadline", "null"),
        ("effective_reply_response_deadline", "null"),
        ("response_treated_as_given", "null"),
        ("authorization_authority", jStr "chief_executive_in_council_pre_2023_s3"),
        ("ce_submission_required", jBool false),
        ("cap131_submission_hold_active", jBool false),
        ("cap131_authorization_hold_active", jBool false),
        ("base_submission_months", "null"),
        ("extension_months_added", jNat 0),
        ("max_extension_months", jNat maxExtMonths),
        ("raw_submission_deadline", "null"),
        ("effective_submission_deadline", "null"),
        ("submission_timely", "null"),
        ("statutory_citation", jStr "Cap. 124 s. 23(1)-(2) (Ord. No. 25 of 2023 s. 22; legacy pre-2023-09-01 project)"),
        ("lean_theorems", jStrList mode1Theorems)
      ])
    else if nk == .boundaryAdjustmentS5b && s5bBarred then
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap124RuleId),
        ("mode", jStr "proposal_objection_clock"),
        ("verification_tier", jStr cap124TierProved),
        ("notice_kind", jStr nk.toSlug),
        ("notice_publication_date", jStr (formatYmd pubDate)),
        ("regime_applied", jStr "part4_s5b_barred_s4_or_s5_land"),
        ("statutory_procedure_applies", jBool false),
        ("objection_window_days", "null"),
        ("raw_objection_deadline", "null"),
        ("effective_objection_deadline", "null"),
        ("objection_rollover_applied", jBool false),
        ("objection_timely", "null"),
        ("objection_valid", jBool false),
        ("compensation_ground_severed_invalid", jBool false),
        ("invalidity_reason", jStr "s5b_2_prohibits_adjustment_of_s4_notified_or_s5_reverted_land"),
        ("reply_triggers_14d_window", jBool false),
        ("reply_response_window_days", "null"),
        ("raw_reply_response_deadline", "null"),
        ("effective_reply_response_deadline", "null"),
        ("response_treated_as_given", "null"),
        ("authorization_authority", jStr "barred_s5b_2"),
        ("ce_submission_required", jBool false),
        ("cap131_submission_hold_active", jBool false),
        ("cap131_authorization_hold_active", jBool false),
        ("base_submission_months", "null"),
        ("extension_months_added", jNat 0),
        ("max_extension_months", jNat maxExtMonths),
        ("raw_submission_deadline", "null"),
        ("effective_submission_deadline", "null"),
        ("submission_timely", "null"),
        ("statutory_citation", jStr "Cap. 124 s. 5B(2) (adjustment barred on s. 4 notified or s. 5 reverted land)"),
        ("lean_theorems", jStrList mode1Theorems)
      ])
    else do
      let rawObj := addDaysYmd pubDate objectionWindowDays
      let effObj := rolloverOpenDay holDays weatherDays rawObj
      let checked0 : List Nat := [rawObj.year, effObj.year]
      let (objTimelyOpt, objValidOpt, compSevered, invReason, replyTriggers, rawRespOpt, effRespOpt, respGivenOpt, checked1) ←
        match delivOpt with
        | none =>
          .ok (none, none, false, none, false, none, none, none, checked0)
        | some dv => do
          let ot := decide (dv.toKey ≤ effObj.toKey)
          let cs :=
            groundKind == .compensationOrAssistanceOnly || groundKind == .mixedMeritsAndCompensation
          let ir := proposalObjectionInvalidityReason standing identifies groundKind withdrawn (some ot)
          let ov := ir.isNone
          if nk == .boundaryAdjustmentS5b && ov && !hasValidUnwithdrawn then
            .error "Contradictory inputs: delivered s. 5C objection is timely, valid, and unwithdrawn, so has_valid_unwithdrawn_objections cannot be false."
          let rt := evalReplyTriggers14d replyOpt.isSome replyMere (some ov)
          let (rrOpt, erOpt, rgOpt, chk1) :=
            if rt then
              match replyOpt with
              | some rd =>
                let rr := addDaysYmd rd replyResponseWindowDays
                let er := rolloverOpenDay holDays weatherDays rr
                let rg := respOpt.map (fun (d : YMD) => decide (d.toKey ≤ er.toKey))
                (some rr, some er, rg, checked0 ++ [rr.year, er.year])
              | none => (none, none, none, checked0)
            else
              let rg := respOpt.map (fun _ => false)
              (none, none, rg, checked0)
          .ok (some ot, some ov, cs, ir, rt, rrOpt, erOpt, rgOpt, chk1)
      let extMonths := extensionMonthsFor extGranted
      let (authAuthority, ceSubReq) := evalPart4Routing nk hasValidUnwithdrawn
      let (regimeSlug, cite, baseSubMOpt, rawSubOpt, checked2) :=
        if !ceSubReq then
          ("part4_boundary_adjustment_s5f_no_objections",
           "Cap. 124 ss. 5A-5F & 5H (Ord. No. 25 of 2023); Cap. 1 s. 71(1)(b)",
           none, none, checked1)
        else
          match nk with
          | .proposalS2a =>
            let rs := "part2_proposal_s2a_s2g"
            let c := "Cap. 124 ss. 2A, 2B, 2E, 2G & 3 (Ord. No. 25 of 2023); Cap. 1 s. 71(1)(b)"
            if par131 then (rs, c, none, none, checked1)
            else
              let baseEnd := addMonthsClamped effObj s2gInitialSubmissionMonths
              (rs, c, some s2gInitialSubmissionMonths, some (addMonthsClamped baseEnd extMonths), checked1)
          | .amendmentS2c =>
            let rs := "part2_amendment_s2c_s2g"
            let c := "Cap. 124 ss. 2A-2G & 3 (Ord. No. 25 of 2023); Cap. 1 s. 71(1)(b)"
            if par131 then (rs, c, none, none, checked1)
            else
              let initPub := initPubOpt.getD pubDate
              let rawInit := addDaysYmd initPub objectionWindowDays
              let effInit := rolloverOpenDay holDays weatherDays rawInit
              let limbA := addMonthsClamped effInit s2gInitialSubmissionMonths
              let limbB := addMonthsClamped effObj s2gAmendmentSubmissionMonths
              let (bm, laterBase) :=
                if limbA.toKey ≥ limbB.toKey then (s2gInitialSubmissionMonths, limbA)
                else (s2gAmendmentSubmissionMonths, limbB)
              (rs, c, some bm, some (addMonthsClamped laterBase extMonths), checked1 ++ [rawInit.year, effInit.year])
          | .boundaryAdjustmentS5b =>
            let rs := "part4_boundary_adjustment_s5g_with_objections"
            let c := "Cap. 124 ss. 5A-5E, 5G & 5H (Ord. No. 25 of 2023); Cap. 1 s. 71(1)(b)"
            if par131 then (rs, c, none, none, checked1)
            else
              let baseEnd := addMonthsClamped effObj s5gAdjustmentSubmissionMonths
              (rs, c, some s5gAdjustmentSubmissionMonths, some (addMonthsClamped baseEnd extMonths), checked1)
      let (effSubOpt, subTimelyOpt, checkedFinal) :=
        match rawSubOpt with
        | some rs =>
          let es := rolloverOpenDay holDays weatherDays rs
          let st := subOpt.map (fun (d : YMD) => decide (d.toKey ≤ es.toKey))
          (some es, st, checked2 ++ [rs.year, es.year])
        | none => (none, none, checked2)
      let covOk := allYearsCovered checkedFinal covYears
      let tier := if covOk then cap124TierProved else cap124TierStepDown
      let thms := if covOk then mode1Theorems else []
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap124RuleId),
        ("mode", jStr "proposal_objection_clock"),
        ("verification_tier", jStr tier),
        ("notice_kind", jStr nk.toSlug),
        ("notice_publication_date", jStr (formatYmd pubDate)),
        ("regime_applied", jStr regimeSlug),
        ("statutory_procedure_applies", jBool true),
        ("objection_window_days", jNat objectionWindowDays),
        ("raw_objection_deadline", jStr (formatYmd rawObj)),
        ("effective_objection_deadline", jStr (formatYmd effObj)),
        ("objection_rollover_applied", jBool (decide (effObj.toKey > rawObj.toKey))),
        ("objection_timely", jOptBool objTimelyOpt),
        ("objection_valid", jOptBool objValidOpt),
        ("compensation_ground_severed_invalid", jBool compSevered),
        ("invalidity_reason", jOptStr invReason),
        ("reply_triggers_14d_window", jBool replyTriggers),
        ("reply_response_window_days", jOptNat (if replyTriggers then some replyResponseWindowDays else none)),
        ("raw_reply_response_deadline", jOptStr (rawRespOpt.map formatYmd)),
        ("effective_reply_response_deadline", jOptStr (effRespOpt.map formatYmd)),
        ("response_treated_as_given", jOptBool respGivenOpt),
        ("authorization_authority", jStr authAuthority),
        ("ce_submission_required", jBool ceSubReq),
        ("cap131_submission_hold_active", jBool (par131 && ceSubReq)),
        ("cap131_authorization_hold_active", jBool par131),
        ("base_submission_months", jOptNat baseSubMOpt),
        ("extension_months_added", jNat (if ceSubReq && !par131 then extMonths else 0)),
        ("max_extension_months", jNat maxExtMonths),
        ("raw_submission_deadline", jOptStr (rawSubOpt.map formatYmd)),
        ("effective_submission_deadline", jOptStr (effSubOpt.map formatYmd)),
        ("submission_timely", jOptBool subTimelyOpt),
        ("statutory_citation", jStr cite),
        ("lean_theorems", jStrList thms)
      ])
  | _ => .error "Invalid argument count for mode='proposal_objection_clock'."

private def runMode2Cli (args : List String) : Except String String :=
  match args with
  | [affixedStr, monthsStr, ikStr, s4aStr, s6KindStr, s6DateStr, s6AccStr, s6RespStr,
     s6StipStr, s6ClaimStr, s6AgrStr, s8SubStr, ceExtStr, s18aStr, ceExtS18aStr, s17_2Str, detStr,
     holCsv, weatherCsv, covCsv] => do
    let holDays ← parseDateListCsv holCsv "holidays" none
    let weatherDays ← parseDateListCsv weatherCsv "severe_weather_dates" (some maxWeatherDates)
    let covYears ← parseYearListCsv covCsv
    let affixedDate ← match parseIsoStrict affixedStr with
      | some d => .ok d
      | none => .error s!"Invalid notice_affixed_date: {affixedStr}"
    let noticeMonths ← parseBoundedNat (if monthsStr.isEmpty then "1" else monthsStr) s4MinNoticeMonths maxNoticeMonths "authorized_notice_months"
    let ik ← match parseLandInterestKind (if ikStr.isEmpty then "whole_lot_or_section" else ikStr) with
      | some k => .ok k
      | none => .error s!"Invalid land_interest_kind: {ikStr}"
    let purchasedS4a ← (parseOptBool s4aStr).map (fun o => o.getD false)
    let s6Kind ← match parseS6ActionKind (if s6KindStr.isEmpty then "none_notified_s8_route" else s6KindStr) with
      | some k => .ok k
      | none => .error s!"Invalid s6_action_kind: {s6KindStr}"
    let s4_3aPub := isReform2023InForce affixedDate
    let revDate := addMonthsClamped affixedDate noticeMonths
    let cite := "Cap. 124 ss. 4, 4A, 5, 6, 8, 17(5)-(6), 18 & 18A; Cap. 1 s. 71(1)(b)"
    if purchasedS4a then
      if s6Kind != .noneNotifiedS8Route then
        .error "s6_action_kind must not be offer/claim_notice when purchased_by_agreement_s4a=true."
      else if !s6DateStr.isEmpty || !s6AccStr.isEmpty || !s6RespStr.isEmpty || !s6StipStr.isEmpty ||
              !s6ClaimStr.isEmpty || !s6AgrStr.isEmpty || !s8SubStr.isEmpty || !ceExtStr.isEmpty ||
              !s18aStr.isEmpty || !ceExtS18aStr.isEmpty || !s17_2Str.isEmpty || !detStr.isEmpty then
        .error "Post-reversion fields are not allowed when purchased_by_agreement_s4a=true."
      else
        .ok (jObj [
          ("ok", jBool true),
          ("rule_id", jStr cap124RuleId),
          ("mode", jStr "reversion_and_claim_clocks"),
          ("verification_tier", jStr cap124TierProved),
          ("notice_affixed_date", jStr (formatYmd affixedDate)),
          ("statutory_min_notice_months", jNat s4MinNoticeMonths),
          ("standard_practice_notice_months", jNat s4StandardPracticeMonths),
          ("authorized_notice_months", jNat noticeMonths),
          ("ce_longer_period_authorized", jBool (ceLongerPeriodAuthorized noticeMonths)),
          ("s4_3a_enhanced_publicity_required", jBool s4_3aPub),
          ("reversion_occurs", jBool false),
          ("reversion_date", "null"),
          ("reversion_vesting_entity", jStr "none_purchased_under_s4a"),
          ("s6_action_kind", jStr s6Kind.toSlug),
          ("s6_authority_28d_raw_deadline", "null"),
          ("s6_authority_28d_effective_deadline", "null"),
          ("s6_authority_action_timely", "null"),
          ("s6_offer_acceptance_28d_raw_deadline", "null"),
          ("s6_offer_acceptance_28d_effective_deadline", "null"),
          ("s6_offer_accepted_in_time", "null"),
          ("s6_claim_notice_effective_deadline", "null"),
          ("s6_claim_submitted_in_time", "null"),
          ("s8_unnotified_1y_raw_deadline", "null"),
          ("s8_unnotified_1y_effective_deadline", "null"),
          ("s8_governing_deadline", "null"),
          ("s8_claim_timely", "null"),
          ("lands_tribunal_referral_open", jBool false),
          ("s18a_regime_in_force", jBool false),
          ("s18a_1y_raw_deadline", "null"),
          ("s18a_1y_effective_deadline", "null"),
          ("s18a_effective_deadline_date", "null"),
          ("s18a_application_timely", "null"),
          ("s17_5_treasury_5y_raw_deadline", "null"),
          ("s17_5_treasury_5y_effective_deadline", "null"),
          ("s18_absent_owner_6m_raw_date", "null"),
          ("s18_absent_owner_6m_date", "null"),
          ("statutory_citation", jStr cite),
          ("lean_theorems", jStrList mode2Theorems)
        ])
    else
      let (_, vestingEntity) := evalReversionVesting false ik
      let s6Raw28 := addDaysYmd revDate s6AuthorityDays
      let s6Eff28 := rolloverOpenDay holDays weatherDays s6Raw28
      let s8Raw1y := addMonthsClamped revDate s8UnnotifiedClaimMonths
      let s8Eff1y := rolloverOpenDay holDays weatherDays s8Raw1y
      let s18aRaw1y := addMonthsClamped revDate s18aContiguousAppMonths
      let s18aEff1y := rolloverOpenDay holDays weatherDays s18aRaw1y
      let checked0 : List Nat := [s6Raw28.year, s6Eff28.year, s8Raw1y.year, s8Eff1y.year, s18aRaw1y.year, s18aEff1y.year]
      let (s6ActTimely, s6OfferRaw, s6OfferEff, s6OfferAccInTime, s6ClaimEff, s6ClaimInTime,
           s8Gov, s8Timely, tribOpen, checked1) ←
        match s6Kind with
        | .noneNotifiedS8Route => do
          if !s6DateStr.isEmpty || !s6AccStr.isEmpty || !s6RespStr.isEmpty || !s6StipStr.isEmpty ||
             !s6ClaimStr.isEmpty || !s6AgrStr.isEmpty then
            .error "s6_* fields are not allowed for s6_action_kind='none_notified_s8_route'."
          let ceExtOpt : Option YMD ←
            if ceExtStr.isEmpty then .ok none
            else match parseIsoStrict ceExtStr with
              | some d =>
                if d.toKey < s8Eff1y.toKey then .error "ce_extended_s8_deadline_date must be >= s8_unnotified_1y_effective_deadline."
                else .ok (some d)
              | none => .error s!"Invalid ce_extended_s8_deadline_date: {ceExtStr}"
          let govDdl := ceExtOpt.getD s8Eff1y
          let s8SubOpt : Option YMD ←
            if s8SubStr.isEmpty then .ok none
            else match parseIsoStrict s8SubStr with
              | some d =>
                if d.toKey < revDate.toKey then .error "s8_claim_submitted_date must be >= reversion_date."
                else .ok (some d)
              | none => .error s!"Invalid s8_claim_submitted_date: {s8SubStr}"
          let (timOpt, tOpen) :=
            match s8SubOpt with
            | some d =>
              let ok := decide (d.toKey ≤ govDdl.toKey)
              (some ok, ok)
            | none => (none, false)
          .ok (none, none, none, none, none, none, some govDdl, timOpt, tOpen, checked0)
        | .offerS6_1a => do
          if !s6StipStr.isEmpty || !s6ClaimStr.isEmpty || !s6AgrStr.isEmpty || !s8SubStr.isEmpty || !ceExtStr.isEmpty then
            .error "Incompatible fields for s6_action_kind='offer_s6_1_a'."
          let actDate ← match parseIsoStrict s6DateStr with
            | some d =>
              if d.toKey < revDate.toKey then .error "s6_action_date must be >= reversion_date."
              else .ok d
            | none => .error s!"Invalid or missing s6_action_date: {s6DateStr}"
          let actTimely := decide (actDate.toKey ≤ s6Eff28.toKey)
          let offRaw := addDaysYmd actDate s6OfferAcceptanceDays
          let offEff := rolloverOpenDay holDays weatherDays offRaw
          let acc ← (parseOptBool s6AccStr).map (fun o => o.getD false)
          let respOpt : Option YMD ←
            if s6RespStr.isEmpty then .ok none
            else match parseIsoStrict s6RespStr with
              | some d =>
                if d.toKey < actDate.toKey then .error "s6_response_or_acceptance_date must be >= s6_action_date."
                else .ok (some d)
              | none => .error s!"Invalid s6_response_or_acceptance_date: {s6RespStr}"
          if acc && respOpt.isNone then
            .error "s6_response_or_acceptance_date is required when s6_offer_accepted=true."
          let accInTime :=
            match acc, respOpt with
            | true, some rd => decide (rd.toKey ≤ offEff.toKey)
            | _, _ => false
          .ok (some actTimely, some offRaw, some offEff, some accInTime, none, none, none, none,
               evalS6OfferTribunalOpen accInTime, checked0 ++ [offRaw.year, offEff.year])
        | .claimNoticeS6_1b => do
          if !s6AccStr.isEmpty || !s6RespStr.isEmpty || !s8SubStr.isEmpty || !ceExtStr.isEmpty then
            .error "Incompatible fields for s6_action_kind='claim_notice_s6_1_b'."
          let actDate ← match parseIsoStrict s6DateStr with
            | some d =>
              if d.toKey < revDate.toKey then .error "s6_action_date must be >= reversion_date."
              else .ok d
            | none => .error s!"Invalid or missing s6_action_date: {s6DateStr}"
          let actTimely := decide (actDate.toKey ≤ s6Eff28.toKey)
          let (claimEffOpt, chkA) ←
            if s6StipStr.isEmpty then .ok (none, checked0)
            else do
              let sd ← parseBoundedNat s6StipStr 1 maxStipulatedDays "s6_notice_stipulated_days"
              let rawS := addDaysYmd actDate sd
              let effS := rolloverOpenDay holDays weatherDays rawS
              .ok (some effS, checked0 ++ [rawS.year, effS.year])
          let subOpt : Option YMD ←
            if s6ClaimStr.isEmpty then .ok none
            else match parseIsoStrict s6ClaimStr with
              | some d =>
                if d.toKey < actDate.toKey then .error "s6_claim_submitted_date must be >= s6_action_date."
                else .ok (some d)
              | none => .error s!"Invalid s6_claim_submitted_date: {s6ClaimStr}"
          let claimInTime :=
            match subOpt, claimEffOpt with
            | some sd, some ce => some (decide (sd.toKey ≤ ce.toKey))
            | _, _ => none
          let agreed ← (parseOptBool s6AgrStr).map (fun o => o.getD false)
          .ok (some actTimely, none, none, none, claimEffOpt, claimInTime, none, none, !agreed, chkA)
      let (s18aEffDeadline, checked2) ←
        if ceExtS18aStr.isEmpty then
          .ok (s18aEff1y, checked1)
        else match parseIsoStrict ceExtS18aStr with
          | some d =>
            if d.toKey < s18aRaw1y.toKey then
              .error "ce_extended_s18a_deadline_date must be >= s18a_1y_raw_deadline."
            else
              let ceEff := rolloverOpenDay holDays weatherDays d
              .ok (s18aGoverningDeadline s18aEff1y (some ceEff), checked1 ++ [d.year, ceEff.year])
          | none => .error s!"Invalid ce_extended_s18a_deadline_date: {ceExtS18aStr}"
      let (s18aInForce, s18aTimelyOpt) ←
        if s18aStr.isEmpty then
          .ok (isReform2023InForce s18aEffDeadline, none)
        else match parseIsoStrict s18aStr with
          | some d =>
            if d.toKey < revDate.toKey then .error "s18a_application_date must be >= reversion_date."
            else .ok (isReform2023InForce d, some (evalS18aTimely d s18aEffDeadline))
          | none => .error s!"Invalid s18a_application_date: {s18aStr}"
      let (s17_5RawOpt, s17_5EffOpt, checked3) ←
        if s17_2Str.isEmpty then .ok (none, none, checked2)
        else match parseIsoStrict s17_2Str with
          | some d =>
            if d.toKey < revDate.toKey then .error "s17_2_collection_notice_expiry_date must be >= reversion_date."
            else
              let r5 := addMonthsClamped d s17_5TreasuryMonths
              let e5 := rolloverOpenDay holDays weatherDays r5
              .ok (some r5, some e5, checked2 ++ [r5.year, e5.year])
          | none => .error s!"Invalid s17_2_collection_notice_expiry_date: {s17_2Str}"
      let (s18_6mRawOpt, s18_6mEffOpt, checkedFinal) ←
        if detStr.isEmpty then .ok (none, none, checked3)
        else match parseIsoStrict detStr with
          | some d =>
            if d.toKey < revDate.toKey then .error "determination_date must be >= reversion_date."
            else
              let r6 := addMonthsClamped d s18AbsentOwnerMonths
              let e6 := rolloverOpenDay holDays weatherDays r6
              .ok (some r6, some e6, checked3 ++ [r6.year, e6.year])
          | none => .error s!"Invalid determination_date: {detStr}"
      let covOk := allYearsCovered checkedFinal covYears
      let tier := if covOk then cap124TierProved else cap124TierStepDown
      let thms := if covOk then mode2Theorems else []
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr cap124RuleId),
        ("mode", jStr "reversion_and_claim_clocks"),
        ("verification_tier", jStr tier),
        ("notice_affixed_date", jStr (formatYmd affixedDate)),
        ("statutory_min_notice_months", jNat s4MinNoticeMonths),
        ("standard_practice_notice_months", jNat s4StandardPracticeMonths),
        ("authorized_notice_months", jNat noticeMonths),
        ("ce_longer_period_authorized", jBool (ceLongerPeriodAuthorized noticeMonths)),
        ("s4_3a_enhanced_publicity_required", jBool s4_3aPub),
        ("reversion_occurs", jBool true),
        ("reversion_date", jStr (formatYmd revDate)),
        ("reversion_vesting_entity", jStr vestingEntity),
        ("s6_action_kind", jStr s6Kind.toSlug),
        ("s6_authority_28d_raw_deadline", jStr (formatYmd s6Raw28)),
        ("s6_authority_28d_effective_deadline", jStr (formatYmd s6Eff28)),
        ("s6_authority_action_timely", jOptBool s6ActTimely),
        ("s6_offer_acceptance_28d_raw_deadline", jOptStr (s6OfferRaw.map formatYmd)),
        ("s6_offer_acceptance_28d_effective_deadline", jOptStr (s6OfferEff.map formatYmd)),
        ("s6_offer_accepted_in_time", jOptBool s6OfferAccInTime),
        ("s6_claim_notice_effective_deadline", jOptStr (s6ClaimEff.map formatYmd)),
        ("s6_claim_submitted_in_time", jOptBool s6ClaimInTime),
        ("s8_unnotified_1y_raw_deadline", jStr (formatYmd s8Raw1y)),
        ("s8_unnotified_1y_effective_deadline", jStr (formatYmd s8Eff1y)),
        ("s8_governing_deadline", jOptStr (s8Gov.map formatYmd)),
        ("s8_claim_timely", jOptBool s8Timely),
        ("lands_tribunal_referral_open", jBool tribOpen),
        ("s18a_regime_in_force", jBool s18aInForce),
        ("s18a_1y_raw_deadline", jStr (formatYmd s18aRaw1y)),
        ("s18a_1y_effective_deadline", jStr (formatYmd s18aEff1y)),
        ("s18a_effective_deadline_date", jStr (formatYmd s18aEffDeadline)),
        ("s18a_application_timely", jOptBool s18aTimelyOpt),
        ("s17_5_treasury_5y_raw_deadline", jOptStr (s17_5RawOpt.map formatYmd)),
        ("s17_5_treasury_5y_effective_deadline", jOptStr (s17_5EffOpt.map formatYmd)),
        ("s18_absent_owner_6m_raw_date", jOptStr (s18_6mRawOpt.map formatYmd)),
        ("s18_absent_owner_6m_date", jOptStr (s18_6mEffOpt.map formatYmd)),
        ("statutory_citation", jStr cite),
        ("lean_theorems", jStrList thms)
      ])
  | _ => .error "Invalid argument count for mode='reversion_and_claim_clocks'."

private def runMode3Cli (args : List String) : Except String String :=
  match args with
  | [orderStr, omvStr, blightStr, easeStr, sevStr, busStr, movStr, profStr,
     compStr, illUseStr, illRentStr, expStr, expRightStr, impStr, impRepStr,
     abateStr, unfitStr, siteMatStr] => do
    let orderDate ← match parseIsoStrict orderStr with
      | some d => .ok d
      | none => .error s!"Invalid resumption_order_date: {orderStr}"
    let omv ← parseBoundedNat omvStr 0 maxAmountCents "open_market_value_cents"
    let blight ← parseBoundedNat (if blightStr.isEmpty then "0" else blightStr) 0 maxAmountCents "cap131_zoning_blight_addback_cents"
    let ease ← parseBoundedNat (if easeStr.isEmpty then "0" else easeStr) 0 maxAmountCents "easement_value_cents"
    let sev ← parseBoundedNat (if sevStr.isEmpty then "0" else sevStr) 0 maxAmountCents "severance_loss_cents"
    let bus ← parseBoundedNat (if busStr.isEmpty then "0" else busStr) 0 maxAmountCents "business_removal_loss_cents"
    let mov ← parseBoundedNat (if movStr.isEmpty then "0" else movStr) 0 maxAmountCents "moving_and_acquisition_expenses_cents"
    let prof ← parseBoundedNat (if profStr.isEmpty then "0" else profStr) 0 maxAmountCents "professional_costs_cents"
    let comp ← parseBoundedNat (if compStr.isEmpty then "0" else compStr) 0 maxAmountCents "compulsory_allowance_claimed_cents"
    let illUse ← parseBoundedNat (if illUseStr.isEmpty then "0" else illUseStr) 0 maxAmountCents "illegal_lease_use_uplift_cents"
    let illRent ← parseBoundedNat (if illRentStr.isEmpty then "0" else illRentStr) 0 maxAmountCents "illegal_rental_enhancement_cents"
    let exp ← parseBoundedNat (if expStr.isEmpty then "0" else expStr) 0 maxAmountCents "discretionary_expectancy_claimed_cents"
    let expRight ← (parseOptBool expRightStr).map (fun o => o.getD false)
    let imp ← parseBoundedNat (if impStr.isEmpty then "0" else impStr) 0 maxAmountCents "post_s4_notice_improvement_cents"
    let impRep ← (parseOptBool impRepStr).map (fun o => o.getD false)
    let unfit ← (parseOptBool unfitStr).map (fun o => o.getD false)
    let (abate, siteMat) ←
      if unfit then
        if siteMatStr.isEmpty then
          .error "Field 'site_and_materials_value_cents' is required when unfit_for_habitation=true."
        else if !abateStr.isEmpty then
          .error "Field 'nuisance_or_repair_abatement_cost_cents' is not allowed when unfit_for_habitation=true."
        else do
          let sm ← parseBoundedNat siteMatStr 0 maxAmountCents "site_and_materials_value_cents"
          .ok (0, sm)
      else
        if !siteMatStr.isEmpty then
          .error "Field 'site_and_materials_value_cents' is only allowed when unfit_for_habitation=true."
        else do
          let ab ← parseBoundedNat (if abateStr.isEmpty then "0" else abateStr) 0 maxAmountCents "nuisance_or_repair_abatement_cost_cents"
          .ok (ab, 0)
    let ev := evalValuation {
      orderDate := orderDate
      openMarketValueCents := omv
      cap131BlightAddbackCents := blight
      easementValueCents := ease
      severanceLossCents := sev
      businessRemovalLossCents := bus
      movingExpensesCents := mov
      professionalCostsCents := prof
      compulsoryAllowanceClaimedCents := comp
      illegalLeaseUseUpliftCents := illUse
      illegalRentalEnhancementCents := illRent
      discretionaryExpectancyClaimedCents := exp
      expectancyEnforceableAsOfRight := expRight
      postS4NoticeImprovementCents := imp
      improvementNecessaryForRepair := impRep
      nuisanceAbatementCostCents := abate
      unfitForHabitation := unfit
      siteAndMaterialsValueCents := siteMat
    }
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr cap124RuleId),
      ("mode", jStr "valuation_and_exclusions"),
      ("verification_tier", jStr cap124TierProved),
      ("resumption_order_date", jStr (formatYmd orderDate)),
      ("ord5_1984_s10_2e_in_force", jBool ev.ord5InForce),
      ("unfit_for_habitation_s11_3c_applied", jBool unfit),
      ("gross_claimed_cents", jNat ev.grossClaimedCents),
      ("assessed_land_and_building_cents", jNat ev.assessedLandAndBuildingCents),
      ("s12_aa_blight_addback_applied_cents", jNat ev.blightAddbackAppliedCents),
      ("s11_3b_abatement_deduction_cents", jNat ev.s11_3bAbatementDeductionCents),
      ("allowed_expectancy_s12c_proviso_cents", jNat ev.allowedExpectancyCents),
      ("allowed_post_s4_repair_s11_1b_cents", jNat ev.allowedPostS4RepairCents),
      ("allowed_moving_expenses_s10_2e_i_cents", jNat ev.allowedMovingExpensesCents),
      ("disallowed_s12a_compulsory_cents", jNat ev.disallowedS12aCents),
      ("disallowed_s12b_illegal_use_cents", jNat ev.disallowedS12bCents),
      ("disallowed_s11_3a_illegal_rental_cents", jNat ev.disallowedS11_3aCents),
      ("disallowed_s12c_expectancy_cents", jNat ev.disallowedS12cCents),
      ("disallowed_s11_1b_improvement_cents", jNat ev.disallowedS11_1bCents),
      ("disallowed_pre_1984_s10_2e_cents", jNat ev.disallowedPre1984Cents),
      ("total_disallowed_exclusions_cents", jNat ev.totalDisallowedCents),
      ("interest_bearing_compensation_cents", jNat ev.interestBearingCompensationCents),
      ("non_interest_bearing_costs_cents", jNat ev.nonInterestBearingCostsCents),
      ("total_statutory_compensation_cents", jNat ev.totalStatutoryCompensationCents),
      ("statutory_citation", jStr "Cap. 124 ss. 6(2A), 8(4), 10(2), 11, 12 & 17(3); Ord. No. 5 of 1984"),
      ("lean_theorems", jStrList mode3Theorems)
    ])
  | _ => .error "Invalid argument count for mode='valuation_and_exclusions'."

private def runMode4Cli (args : List String) : Except String String :=
  match args with
  | [orderStr, revStr, endStr, prinStr, profStr, hiborStr, seg2HiborStr, carryStr,
     legFloorStr, legAwardStr, provDateStr, provCentsStr] => do
    let revDate ← match parseIsoStrict revStr with
      | some d => .ok d
      | none => .error s!"Invalid reversion_date: {revStr}"
    let endDate ← match parseIsoStrict endStr with
      | some d => .ok d
      | none => .error s!"Invalid accrual_end_date: {endStr}"
    if endDate.toKey < revDate.toKey then
      .error "accrual_end_date must be >= reversion_date."
    let orderOpt : Option YMD ←
      if orderStr.isEmpty then .ok none
      else match parseIsoStrict orderStr with
        | some d =>
          if d.toKey > revDate.toKey then .error "resumption_order_date must be <= reversion_date."
          else .ok (some d)
        | none => .error s!"Invalid resumption_order_date: {orderStr}"
    let effOrderDate := orderOpt.getD revDate
    let ord5InForce := decide (ord5_1984Cutoff.toKey ≤ effOrderDate.toKey)
    let principal ← parseBoundedNat prinStr 0 maxAmountCents "compensation_principal_cents"
    let profCosts ← parseBoundedNat (if profStr.isEmpty then "0" else profStr) 0 maxAmountCents "professional_costs_cents"
    let recoverableProfCosts := recoverableProfCostsMode4 effOrderDate profCosts
    let s10_2ePre1984Excl := !ord5InForce
    let hasProvDate := !provDateStr.isEmpty
    let hasProvCents := !provCentsStr.isEmpty
    if hasProvDate != hasProvCents then
      .error "provisional_payment_date and provisional_payment_cents must be supplied together."
    let (provDateOpt, provDayOpt, provCents) ←
      if hasProvDate then do
        if !ord5InForce then
          .error "s. 16A provisional payment is not available for resumptions ordered before 1984-01-13."
        let pd ← match parseIsoStrict provDateStr with
          | some d => .ok d
          | none => .error s!"Invalid provisional_payment_date: {provDateStr}"
        if pd.toKey < revDate.toKey || pd.toKey > endDate.toKey then
          .error "provisional_payment_date must be within [reversion_date, accrual_end_date]."
        let pc ← parseBoundedNat provCentsStr 0 maxAmountCents "provisional_payment_cents"
        .ok (some pd, some (toDayNum pd), pc)
      else
        .ok (none, none, 0)
    let totalDays := toDayNum endDate - toDayNum revDate
    let post2023 := interestRegimeIsReformed revDate
    let (rate1Bps, rate2Bps, carryforward, floorEnforced, regimeSlug, cite) ←
      if post2023 then do
        if !legFloorStr.isEmpty || !legAwardStr.isEmpty then
          .error "Legacy rate fields are only allowed for pre-2023-09-01 reversions."
        if hiborStr.isEmpty then
          .error "Field 'hkab_1m_hibor_bps' is required for reversion_date >= 2023-09-01."
        let r1 ← parseBoundedNat hiborStr 0 maxRateBps "hkab_1m_hibor_bps"
        let r2 ←
          if seg2HiborStr.isEmpty then .ok r1
          else if !hasProvDate then .error "Field 'segment2_hkab_1m_hibor_bps' requires provisional_payment_date."
          else parseBoundedNat seg2HiborStr 0 maxRateBps "segment2_hkab_1m_hibor_bps"
        let cf ← (parseOptBool carryStr).map (fun o => o.getD false)
        if cf && totalDays > maxNonPubCarryforwardDays then
          .error s!"is_non_publication_day_carryforward=true cannot apply over a {totalDays}-day span (max {maxNonPubCarryforwardDays} days)."
        .ok (r1, r2, cf, false, "reformed_hkab_1m_hibor_daily",
             "Cap. 124 ss. 2(1), 16A(1)-(4), 17(3)-(3A) & 23(3) (Ord. No. 25 of 2023 ss. 17-18)")
      else do
        if !hiborStr.isEmpty || !seg2HiborStr.isEmpty || !carryStr.isEmpty then
          .error "HKAB 1M HIBOR fields are only allowed for reversion_date >= 2023-09-01."
        if legFloorStr.isEmpty then
          .error "Field 'legacy_note_issuing_24h_call_floor_bps' is required for reversion_date < 2023-09-01."
        let fl ← parseBoundedNat legFloorStr 0 maxRateBps "legacy_note_issuing_24h_call_floor_bps"
        let aw ←
          if legAwardStr.isEmpty then .ok fl
          else parseBoundedNat legAwardStr 0 maxRateBps "legacy_awarded_rate_bps"
        let enforced := decide (aw < fl)
        let eff := effectiveLegacyRateBps aw fl
        .ok (eff, eff, false, enforced, "legacy_note_issuing_24h_call_floor",
             "Cap. 124 ss. 16A, 17(3)-(3B) & 23(3) (Ord. No. 6 of 2001 saved pre-2023-09-01)")
    let constRateApprox := post2023 && decide (1 < totalDays)
    let tier := mode4EffectiveTier revDate totalDays
    let thms := if constRateApprox then [] else mode4Theorems
    let res := evalStatutoryInterestCore
      principal recoverableProfCosts rate1Bps rate2Bps (toDayNum revDate) (toDayNum endDate) provDayOpt provCents
    .ok (jObj [
      ("ok", jBool true),
      ("rule_id", jStr cap124RuleId),
      ("mode", jStr "statutory_interest"),
      ("verification_tier", jStr tier),
      ("resumption_order_date", jOptStr (orderOpt.map formatYmd)),
      ("ord5_1984_in_force", jBool ord5InForce),
      ("s10_2e_pre_1984_excluded", jBool s10_2ePre1984Excl),
      ("reversion_date", jStr (formatYmd revDate)),
      ("accrual_end_date", jStr (formatYmd endDate)),
      ("regime_applied", jStr regimeSlug),
      ("constant_rate_approximation_applied", jBool constRateApprox),
      ("is_non_publication_day_carryforward", jBool carryforward),
      ("legacy_statutory_floor_enforced", jBool floorEnforced),
      ("effective_segment1_rate_bps", jNat rate1Bps),
      ("effective_segment2_rate_bps", jNat rate2Bps),
      ("day_count_basis_days", jNat dayCountBasisDays),
      ("total_accrual_days", jNat res.totalDays),
      ("segment1_days", jNat res.segment1Days),
      ("segment2_days", jNat res.segment2Days),
      ("compensation_principal_cents", jNat principal),
      ("professional_costs_cents", jNat profCosts),
      ("recoverable_professional_costs_cents", jNat recoverableProfCosts),
      ("interest_on_professional_costs_cents", jNat res.interestOnCostsCents),
      ("provisional_payment_date", jOptStr (provDateOpt.map formatYmd)),
      ("provisional_payment_cents", jNat provCents),
      ("provisional_interest_paid_s16a_1b_cents", jNat res.provisionalInterestCents),
      ("reduced_principal_after_provisional_cents", jNat res.reducedPrincipalCents),
      ("overpayment_recoverable_s16a_4_cents", jNat res.overpaymentRecoverableCents),
      ("balance_interest_segment1_cents", jNat res.balanceInterestSegment1Cents),
      ("balance_interest_segment2_cents", jNat res.balanceInterestSegment2Cents),
      ("total_interest_on_compensation_cents", jNat res.totalInterestCents),
      ("net_final_settlement_payable_cents", jNat res.netFinalSettlementCents),
      ("statutory_citation", jStr cite),
      ("lean_theorems", jStrList thms)
    ])
  | _ => .error "Invalid argument count for mode='statutory_interest'."

def runCap124Cli (args : List String) : IO UInt32 := do
  let res : Except String String :=
    match args with
    | "proposal_objection_clock" :: rest => runMode1Cli rest
    | "reversion_and_claim_clocks" :: rest => runMode2Cli rest
    | "valuation_and_exclusions" :: rest => runMode3Cli rest
    | "statutory_interest" :: rest => runMode4Cli rest
    | mode :: _ => .error s!"Unknown mode: {mode}"
    | [] => .error "Usage: hk-rules cap124-lands-resumption <mode> <args...>"
  match res with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap124-lands-resumption", runCap124Cli)
]

end HKRules.Rules.Cap124.LandsResumptionClocks
