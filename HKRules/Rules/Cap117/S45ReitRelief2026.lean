/-
  HKRules.Rules.Cap117.S45ReitRelief2026
  Clean-room formalization of Hong Kong Stamp Duty Ordinance (Cap. 117)
  2026-27 Budget extensions:
  - s. 45 intra-group relief: enacted pre-2026-02-25 legacy 90% issued share capital
    regime (bodies corporate with separate legal personality) vs. Stamp Duty
    (Amendment) (No. 3) Bill 2026 proposed retrospective 2026-02-25 75%
    associating-interest regime (separate legal personality, beneficial interest
    or voting rights), 2-year clawback, 30-day adjudication and cessation
    notification windows with Cap. 1 s. 71(1)(b) Sunday rollover, and s. 45(7)
    Level 2 fine (HK$5,000), separating enacted duty from Bill 3 projection.
  - Proposed REIT non-residential stamp duty waiver (LC Paper CB(1)1365/2026(06),
    briefed 2026-11-06, not yet enacted): briefing-date gating, prospective SEHK
    listings, non-residential properties or SPVs with >= 95% non-residential assets,
    residential excluded, 6-month listing deadline, and 2-year holding/listing
    clawback period, reporting enacted duty in full and proposal relief separately.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap117.S45ReitRelief2026

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-- Canonical rule identifier matching `hk_rules_mcp/rules/cap117_s45_reit_relief_2026.py`. -/
def ruleId : String := "cap117.s45_reit_relief_2026"

/-- Verification tier emitted by the Lean 4 kernel-verified evaluator within schedule coverage. -/
def verificationTier : String := "tier3_lean4_proved"

/-- Verification tier emitted past `scheduleCoveredUntil`. -/
def stepDownTier : String := "tier1_official_vectors"

/-- Pinned schedule coverage horizon matching `facts/cap117_s45_reit_relief_2026.json`. -/
def scheduleCoveredUntil : YMD :=
  { year := 2027, month := 6, day := 30 }

/-- Whether `d` falls within the pinned schedule coverage horizon (`d ≤ 2027-06-30`). -/
def isWithinScheduleCoverage (d : YMD) : Bool :=
  decide (d.toKey ≤ scheduleCoveredUntil.toKey)

/-- Statutory scope note matching Python receipt output byte-for-byte. -/
def statutoryScopeNote : String :=
  "Cap. 117 s. 45 post-2026-02-25 reflects Stamp Duty (Amendment) (No. 3) Bill 2026 " ++
  "(pending enactment; retrospective effective date 2026-02-25). REIT waiver reflects " ++
  "LC Paper CB(1)1365/2026(06) (legislative proposal, bill targeted H1 2027, not yet enacted). " ++
  "30-day adjudication/notification deadlines apply Cap. 1 s. 71(1)(b) Sunday and pinned " ++
  "gazetted public-holiday rollover (use hk_deadline_penalty_eval with regime='cap117_stamping_30d' " ++
  "for T8+/Black Rainstorm severe-weather rollover). " ++
  "Cap. 112 UFE funds-of-one, digital assets, precious metals and commodities are covered by " ++
  "hk_ufe_fund_eval."

/-- Retrospective cutoff for Stamp Duty (Amendment) (No. 3) Bill 2026: 25 February 2026. -/
def s45Bill3Cutoff : YMD :=
  { year := 2026, month := 2, day := 25 }

/-- LegCo Panel on Financial Affairs briefing date for REIT waiver proposal: 6 November 2026. -/
def reitProposalCutoff : YMD :=
  { year := 2026, month := 11, day := 6 }

/-- Basis-point denominator (`10,000` bps = `100%`). -/
def bpsDenom : Nat := 10000

/-- Pre-2026-02-25 enacted s. 45 minimum issued share capital threshold (`90%`). -/
def s45LegacyThresholdBps : Nat := 9000

/-- Stamp Duty (Amendment) (No. 3) Bill 2026 minimum associating interest threshold (`75%`). -/
def s45Bill3ThresholdBps : Nat := 7500

/-- Standard stamping / adjudication submission window (`30` calendar days). -/
def s45AdjudicationWindowDays : Nat := 30

/-- s. 45(5A) cessation clawback period (`2` years). -/
def s45ClawbackYears : Nat := 2

/-- s. 45(5A) cessation notification window (`30` calendar days). -/
def s45CessationNotificationDays : Nat := 30

/-- s. 45(7) / Cap. 221 Sch. 8 Level 2 statutory maximum fine (`HK$5,000` = `500,000` cents). -/
def s45Level2FineCents : Nat := 500000

/-- Proposed REIT SPV minimum non-residential property share (`95%`). -/
def reitSpvMinNonResidentialBps : Nat := 9500

/-- Proposed REIT listing deadline after transfer (`6` months). -/
def reitListingDeadlineMonths : Nat := 6

/-- Proposed REIT property-holding period measured from transfer execution date (`2` years). -/
def reitHoldingYears : Nat := 2

/-- Proposed REIT post-listing maintenance period measured from listing date (`2` years). -/
def reitListingMaintenanceYears : Nat := 2

/-- Upper cent bound enforced at the CLI/API boundary (`10^15`). -/
def maxCentsBound : Nat := 1000000000000000

/-- Exported Lean 4 theorem names for s. 45 intra-group mode. -/
def s45LeanTheorems : List String := [
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_legacy_threshold_is_9000",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_bill3_threshold_is_7500",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_bill3_relaxes_threshold_monotone",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_legacy_requires_separate_legal_personality",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_legacy_requires_share_capital",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_legacy_90pct_cliff",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_third_party_arrangement_blocks_relief",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_bill3_admits_non_share_capital_at_75pct",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_clawback_triggers_before_anniversary",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_no_clawback_on_or_after_anniversary",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_enacted_clawback_triggers_notification",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_rollover_lands_on_unblocked_day",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_duty_conservation",
  "HKRules.Rules.Cap117.S45ReitRelief2026.s45_enacted_and_projected_duty_conservation"
]

/-- Exported Lean 4 theorem names for proposed REIT listing waiver mode. -/
def reitLeanTheorems : List String := [
  "HKRules.Rules.Cap117.S45ReitRelief2026.reit_pre_briefing_always_excluded",
  "HKRules.Rules.Cap117.S45ReitRelief2026.reit_residential_always_excluded",
  "HKRules.Rules.Cap117.S45ReitRelief2026.reit_already_listed_always_excluded",
  "HKRules.Rules.Cap117.S45ReitRelief2026.reit_spv_95pct_cliff",
  "HKRules.Rules.Cap117.S45ReitRelief2026.reit_enacted_duty_always_full",
  "HKRules.Rules.Cap117.S45ReitRelief2026.reit_duty_conservation",
  "HKRules.Rules.Cap117.S45ReitRelief2026.reit_projected_duty_conservation",
  "HKRules.Rules.Cap117.S45ReitRelief2026.reit_omitted_listing_date_zero_projected_relief",
  "HKRules.Rules.Cap117.S45ReitRelief2026.reit_holding_end_anchored_to_execution_date"
]

/-- Combined Lean 4 theorem list. -/
def leanTheorems : List String :=
  s45LeanTheorems ++ reitLeanTheorems

/-- Evaluation mode enum. -/
inductive EvalMode where
  | s45IntraGroup
  | reitListingWaiver
  deriving Repr, DecidableEq

def EvalMode.toSlug : EvalMode → String
  | .s45IntraGroup => "s45_intra_group"
  | .reitListingWaiver => "reit_listing_waiver"

/-- Asset class enum for proposed REIT listing waiver. -/
inductive ReitAssetKind where
  | directNonResidentialProperty
  | spvShares
  | residentialProperty
  deriving Repr, DecidableEq

def ReitAssetKind.toSlug : ReitAssetKind → String
  | .directNonResidentialProperty => "direct_non_residential_property"
  | .spvShares => "spv_shares"
  | .residentialProperty => "residential_property"

/-- Format `YMD` as strict 10-character `YYYY-MM-DD`. -/
private def pad2 (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

def formatYMD (d : YMD) : String :=
  s!"{d.year}-{pad2 d.month}-{pad2 d.day}"

/-- Add `n` calendar days applying Cap. 1 s. 71(1)(b) Sunday and gazetted public-holiday rollover. -/
def addDaysCap1Rollover (holidays : List YMD) (d : YMD) (n : Nat) : YMD :=
  let rawDay := toDayNum d + n
  match rolloverDayNum (holidays.map toDayNum) [] 366 rawDay with
  | some (effDay, _) => fromDayNum effDay
  | none => fromDayNum rawDay

/-- Add `years` calendar years clamping Feb 29 to Feb 28 in non-leap years. -/
def addYearsClamp (d : YMD) (years : Nat) : YMD :=
  let y := d.year + years
  let maxD := daysInMonth y d.month
  { year := y, month := d.month, day := if d.day > maxD then maxD else d.day }

/-- Add `months` calendar months clamping day to target month length. -/
def addMonthsClamp (d : YMD) (months : Nat) : YMD :=
  let total := (d.year * 12 + (d.month - 1)) + months
  let y := total / 12
  let m := (total % 12) + 1
  let maxD := daysInMonth y m
  { year := y, month := m, day := if d.day > maxD then maxD else d.day }

/-- s. 45 association threshold routed strictly by execution date. -/
def s45ThresholdBps (execDate : YMD) : Nat :=
  if execDate.toKey < s45Bill3Cutoff.toKey then s45LegacyThresholdBps else s45Bill3ThresholdBps

/-- s. 45 regime label routed strictly by execution date. -/
def s45RegimeLabel (execDate : YMD) : String :=
  if execDate.toKey < s45Bill3Cutoff.toKey then "cap117_s45_legacy_90pct" else "cap117_s45_bill3_2026_75pct"

/-- s. 45 legislative status label routed strictly by execution date. -/
def s45LegislativeStatus (execDate : YMD) : String :=
  if execDate.toKey < s45Bill3Cutoff.toKey then
    "enacted"
  else
    "bill_pending_enactment_retrospective_20260225"

/-- Whether issued share capital is strictly mandatory (pre-2026-02-25 enacted law). -/
def s45RequiresIssuedShareCapital (execDate : YMD) : Bool :=
  decide (execDate.toKey < s45Bill3Cutoff.toKey)

/-- Pure Cap. 117 s. 45 eligibility predicate at instrument execution. -/
def s45EligibleAtExecution
    (execDate : YMD)
    (hasIssuedShareCapital : Bool)
    (hasSeparateLegalPersonality : Bool)
    (issuedShareCapitalBps : Nat)
    (beneficialInterestBps : Nat)
    (votingRightsBps : Nat)
    (noThirdPartyArrangement : Bool) : Bool :=
  if !noThirdPartyArrangement then
    false
  else if execDate.toKey < s45Bill3Cutoff.toKey then
    hasSeparateLegalPersonality && hasIssuedShareCapital &&
      decide (issuedShareCapitalBps ≥ s45LegacyThresholdBps)
  else
    hasSeparateLegalPersonality &&
      (decide (beneficialInterestBps ≥ s45Bill3ThresholdBps) || decide (votingRightsBps ≥ s45Bill3ThresholdBps))

/-- Pure Cap. 117 s. 45(5A) 2-year clawback trigger predicate. -/
def s45ClawbackTriggered (eligible : Bool) (execDate : YMD) (cessationDate? : Option YMD) : Bool :=
  if !eligible then
    false
  else
    match cessationDate? with
    | none => false
    | some cess => decide (cess.toKey < (addYearsClamp execDate s45ClawbackYears).toKey)

/-- Pure Cap. 117 s. 45 priority-ordered disqualification reason. -/
def s45DisqualificationReason
    (execDate : YMD)
    (hasIssuedShareCapital : Bool)
    (hasSeparateLegalPersonality : Bool)
    (issuedShareCapitalBps : Nat)
    (beneficialInterestBps : Nat)
    (votingRightsBps : Nat)
    (noThirdPartyArrangement : Bool)
    (clawbackTriggered : Bool) : Option String :=
  if !noThirdPartyArrangement then
    some "s45_third_party_arrangement_disqualified"
  else if execDate.toKey < s45Bill3Cutoff.toKey then
    if !hasSeparateLegalPersonality then
      some "s45_no_separate_legal_personality"
    else if !hasIssuedShareCapital then
      some "s45_legacy_requires_issued_share_capital"
    else if issuedShareCapitalBps < s45LegacyThresholdBps then
      some "s45_below_90pct_share_capital_threshold"
    else if clawbackTriggered then
      some "s45_ceased_association_within_2_years_clawback"
    else
      none
  else
    if !hasSeparateLegalPersonality then
      some "s45_no_separate_legal_personality"
    else if clawbackTriggered then
      some "s45_ceased_association_within_2_years_clawback"
    else if beneficialInterestBps < s45Bill3ThresholdBps && votingRightsBps < s45Bill3ThresholdBps then
      some "s45_below_75pct_associating_interest_threshold"
    else
      none

/-- Pure REIT waiver eligibility predicate at transfer (LC Paper CB(1)1365/2026(06)), gated on briefing date. -/
def reitEligibleAtTransfer (execDate : YMD) (isProspective : Bool) (assetKind : ReitAssetKind) (spvNonResBps : Nat) : Bool :=
  if !(decide (reitProposalCutoff.toKey ≤ execDate.toKey)) || !isProspective then
    false
  else
    match assetKind with
    | .directNonResidentialProperty => true
    | .spvShares => decide (spvNonResBps ≥ reitSpvMinNonResidentialBps)
    | .residentialProperty => false

/-- Input bundle for s. 45 intra-group mode. -/
structure S45Input where
  executionDate : YMD
  stampDutyPayableCents : Nat
  hasIssuedShareCapital : Bool
  hasSeparateLegalPersonality : Bool
  issuedShareCapitalBps : Nat
  beneficialInterestBps : Nat
  votingRightsBps : Nat
  noThirdPartyArrangement : Bool
  cessationDate? : Option YMD
  notificationDate? : Option YMD
  holidays : List YMD := []
  deriving Repr

/-- Result bundle for s. 45 intra-group mode. -/
structure S45Result where
  regimeLabel : String
  legislativeStatus : String
  associationThresholdBps : Nat
  requiresIssuedShareCapital : Bool
  eligibleAtExecution : Bool
  enactedEligibleAtExecution : Bool
  adjudicationDeadlineDate : YMD
  clawbackEndDate : YMD
  clawbackTriggered : Bool
  enactedClawbackTriggered : Bool
  cessationDate? : Option YMD
  notificationDueDate? : Option YMD
  notificationDate? : Option YMD
  notificationOnTime? : Option Bool
  level2FineExposed : Bool
  failureToNotifyMaxFineCents : Nat
  enactedLevel2FineExposed : Bool
  enactedFailureToNotifyMaxFineCents : Nat
  statutoryDutyRelievedCents : Nat
  statutoryDutyDueCents : Nat
  projectedDutyRelievedCents : Nat
  projectedDutyDueCents : Nat
  primaryDisqualificationReason? : Option String
  deriving Repr

/-- Pure evaluator for Cap. 117 s. 45 intra-group stamp duty relief. -/
def evalS45 (inp : S45Input) : S45Result :=
  let isLegacy := decide (inp.executionDate.toKey < s45Bill3Cutoff.toKey)
  let adjDue := addDaysCap1Rollover inp.holidays inp.executionDate s45AdjudicationWindowDays
  let clawEnd := addYearsClamp inp.executionDate s45ClawbackYears
  let enactedEligible :=
    inp.noThirdPartyArrangement && inp.hasSeparateLegalPersonality &&
      inp.hasIssuedShareCapital && decide (inp.issuedShareCapitalBps ≥ s45LegacyThresholdBps)
  let enactedClawback := s45ClawbackTriggered enactedEligible inp.executionDate inp.cessationDate?
  let enactedRelieved := if enactedEligible && !enactedClawback then inp.stampDutyPayableCents else 0
  let enactedDue := inp.stampDutyPayableCents - enactedRelieved
  let eligible :=
    if isLegacy then
      enactedEligible
    else
      inp.noThirdPartyArrangement && inp.hasSeparateLegalPersonality &&
        (decide (inp.beneficialInterestBps ≥ s45Bill3ThresholdBps) ||
          decide (inp.votingRightsBps ≥ s45Bill3ThresholdBps))
  let clawback :=
    if isLegacy then
      enactedClawback
    else
      s45ClawbackTriggered eligible inp.executionDate inp.cessationDate?
  let projectedRelieved :=
    if isLegacy then
      enactedRelieved
    else if eligible && !clawback then
      inp.stampDutyPayableCents
    else
      0
  let projectedDue := inp.stampDutyPayableCents - projectedRelieved
  let anyClawback := enactedClawback || clawback
  let notifDue? : Option YMD :=
    if anyClawback then
      inp.cessationDate?.map (fun c => addDaysCap1Rollover inp.holidays c s45CessationNotificationDays)
    else
      none
  let notifOnTime? : Option Bool :=
    match notifDue?, inp.notificationDate? with
    | some due, some nd => some (decide (nd.toKey ≤ due.toKey))
    | _, _ => none
  let level2Exposed := notifOnTime? == some false
  let maxFine := if level2Exposed then s45Level2FineCents else 0
  let enactedLevel2Exposed := enactedClawback && (notifOnTime? == some false)
  let enactedMaxFine := if enactedLevel2Exposed then s45Level2FineCents else 0
  let reason? := s45DisqualificationReason
    inp.executionDate
    inp.hasIssuedShareCapital
    inp.hasSeparateLegalPersonality
    inp.issuedShareCapitalBps
    inp.beneficialInterestBps
    inp.votingRightsBps
    inp.noThirdPartyArrangement
    anyClawback
  {
    regimeLabel := s45RegimeLabel inp.executionDate
    legislativeStatus := s45LegislativeStatus inp.executionDate
    associationThresholdBps := s45ThresholdBps inp.executionDate
    requiresIssuedShareCapital := s45RequiresIssuedShareCapital inp.executionDate
    eligibleAtExecution := eligible
    enactedEligibleAtExecution := enactedEligible
    adjudicationDeadlineDate := adjDue
    clawbackEndDate := clawEnd
    clawbackTriggered := anyClawback
    enactedClawbackTriggered := enactedClawback
    cessationDate? := inp.cessationDate?
    notificationDueDate? := notifDue?
    notificationDate? := inp.notificationDate?
    notificationOnTime? := notifOnTime?
    level2FineExposed := level2Exposed
    failureToNotifyMaxFineCents := maxFine
    enactedLevel2FineExposed := enactedLevel2Exposed
    enactedFailureToNotifyMaxFineCents := enactedMaxFine
    statutoryDutyRelievedCents := enactedRelieved
    statutoryDutyDueCents := enactedDue
    projectedDutyRelievedCents := projectedRelieved
    projectedDutyDueCents := projectedDue
    primaryDisqualificationReason? := reason?
  }

/-- Input bundle for proposed REIT listing waiver mode. -/
structure ReitInput where
  executionDate : YMD
  stampDutyPayableCents : Nat
  isProspectiveSekhListingReit : Bool
  assetKind : ReitAssetKind
  spvNonResidentialAssetBps : Nat
  listingDate? : Option YMD
  remainsListed2Yr : Bool
  holdsAssets2Yr : Bool
  deriving Repr

/-- Result bundle for proposed REIT listing waiver mode. -/
structure ReitResult where
  proposalPublishedOnOrAfter : Bool
  waiverEligibleAtTransfer : Bool
  listingDeadlineDate : YMD
  listingDate? : Option YMD
  listingWithin6m? : Option Bool
  holdingPeriodEndsDate? : Option YMD
  listingPeriodEndsDate? : Option YMD
  clawbackTriggered : Bool
  statutoryDutyRelievedCents : Nat
  statutoryDutyDueCents : Nat
  projectedDutyRelievedCents : Nat
  projectedDutyDueCents : Nat
  primaryDisqualificationReason? : Option String
  deriving Repr

/-- Pure evaluator for proposed REIT non-residential stamp duty waiver. -/
def evalReit (inp : ReitInput) : ReitResult :=
  let published := decide (reitProposalCutoff.toKey ≤ inp.executionDate.toKey)
  let eligible := reitEligibleAtTransfer inp.executionDate inp.isProspectiveSekhListingReit inp.assetKind inp.spvNonResidentialAssetBps
  let listDue := addMonthsClamp inp.executionDate reitListingDeadlineMonths
  let within6m? := inp.listingDate?.map (fun ld => decide (ld.toKey ≤ listDue.toKey))
  let missed6m := within6m? == some false
  let clawback :=
    eligible && (missed6m || (within6m? == some true && (!inp.remainsListed2Yr || !inp.holdsAssets2Yr)))
  let holdEnd? :=
    if eligible && (within6m? == some true) && !clawback then
      some (addYearsClamp inp.executionDate reitHoldingYears)
    else
      none
  let listHoldEnd? :=
    if eligible && (within6m? == some true) && !clawback then
      inp.listingDate?.map (fun ld => addYearsClamp ld reitListingMaintenanceYears)
    else
      none
  let enactedRelieved := 0
  let enactedDue := inp.stampDutyPayableCents
  let projectedRelieved := if eligible && (within6m? == some true) && !clawback then inp.stampDutyPayableCents else 0
  let projectedDue := inp.stampDutyPayableCents - projectedRelieved
  let reason? : Option String :=
    if !published then
      some "reit_transfer_precedes_proposal_briefing_date"
    else if !inp.isProspectiveSekhListingReit then
      some "reit_not_prospective_sehk_listing"
    else if inp.assetKind == .residentialProperty then
      some "reit_residential_property_excluded"
    else if inp.assetKind == .spvShares && inp.spvNonResidentialAssetBps < reitSpvMinNonResidentialBps then
      some "reit_spv_below_95pct_non_residential"
    else if inp.listingDate?.isNone then
      some "reit_listing_date_pending_6_month_confirmation"
    else if missed6m then
      some "reit_listing_missed_6_month_deadline"
    else if !inp.remainsListed2Yr then
      some "reit_delisted_within_2_years_clawback"
    else if !inp.holdsAssets2Yr then
      some "reit_asset_disposed_within_2_years_clawback"
    else
      none
  {
    proposalPublishedOnOrAfter := published
    waiverEligibleAtTransfer := eligible
    listingDeadlineDate := listDue
    listingDate? := inp.listingDate?
    listingWithin6m? := within6m?
    holdingPeriodEndsDate? := holdEnd?
    listingPeriodEndsDate? := listHoldEnd?
    clawbackTriggered := clawback
    statutoryDutyRelievedCents := enactedRelieved
    statutoryDutyDueCents := enactedDue
    projectedDutyRelievedCents := projectedRelieved
    projectedDutyDueCents := projectedDue
    primaryDisqualificationReason? := reason?
  }

/-! ## Kernel-Verified General Properties -/

theorem s45_legacy_threshold_is_9000 (d : YMD) (h : d.toKey < s45Bill3Cutoff.toKey) :
    s45ThresholdBps d = 9000 := by
  unfold s45ThresholdBps s45LegacyThresholdBps
  simp [h]

theorem s45_bill3_threshold_is_7500 (d : YMD) (h : s45Bill3Cutoff.toKey ≤ d.toKey) :
    s45ThresholdBps d = 7500 := by
  unfold s45ThresholdBps s45Bill3ThresholdBps
  have hnot : ¬ (d.toKey < s45Bill3Cutoff.toKey) := by omega
  simp [hnot]

theorem s45_bill3_relaxes_threshold_monotone
    (dPre dPost : YMD)
    (hPre : dPre.toKey < s45Bill3Cutoff.toKey)
    (hPost : s45Bill3Cutoff.toKey ≤ dPost.toKey) :
    s45ThresholdBps dPost ≤ s45ThresholdBps dPre := by
  rw [s45_bill3_threshold_is_7500 dPost hPost, s45_legacy_threshold_is_9000 dPre hPre]
  decide

theorem s45_legacy_requires_separate_legal_personality
    (d : YMD) (hasCap : Bool) (capBps benBps voteBps : Nat)
    (hPre : d.toKey < s45Bill3Cutoff.toKey) :
    s45EligibleAtExecution d hasCap false capBps benBps voteBps true = false := by
  unfold s45EligibleAtExecution
  simp [hPre]

theorem s45_legacy_requires_share_capital
    (d : YMD) (hasSep : Bool) (capBps benBps voteBps : Nat)
    (hPre : d.toKey < s45Bill3Cutoff.toKey) :
    s45EligibleAtExecution d false hasSep capBps benBps voteBps true = false := by
  unfold s45EligibleAtExecution
  simp [hPre]

theorem s45_legacy_90pct_cliff
    (d : YMD) (capBps benBps voteBps : Nat)
    (hPre : d.toKey < s45Bill3Cutoff.toKey) :
    s45EligibleAtExecution d true true capBps benBps voteBps true = true ↔ capBps ≥ 9000 := by
  unfold s45EligibleAtExecution s45LegacyThresholdBps
  simp [hPre]

theorem s45_third_party_arrangement_blocks_relief
    (d : YMD) (hasCap hasSep : Bool) (capBps benBps voteBps : Nat) :
    s45EligibleAtExecution d hasCap hasSep capBps benBps voteBps false = false := by
  unfold s45EligibleAtExecution
  simp

theorem s45_bill3_admits_non_share_capital_at_75pct
    (d : YMD) (capBps benBps voteBps : Nat)
    (hPost : s45Bill3Cutoff.toKey ≤ d.toKey)
    (hAssoc : benBps ≥ 7500 ∨ voteBps ≥ 7500) :
    s45EligibleAtExecution d false true capBps benBps voteBps true = true := by
  unfold s45EligibleAtExecution s45Bill3ThresholdBps
  have hnot : ¬ (d.toKey < s45Bill3Cutoff.toKey) := by omega
  simp [hnot]
  exact hAssoc

theorem s45_clawback_triggers_before_anniversary
    (execDate cessDate : YMD)
    (hBefore : cessDate.toKey < (addYearsClamp execDate 2).toKey) :
    s45ClawbackTriggered true execDate (some cessDate) = true := by
  unfold s45ClawbackTriggered s45ClawbackYears
  simp [hBefore]

theorem s45_no_clawback_on_or_after_anniversary
    (execDate cessDate : YMD)
    (hAfter : (addYearsClamp execDate 2).toKey ≤ cessDate.toKey) :
    s45ClawbackTriggered true execDate (some cessDate) = false := by
  unfold s45ClawbackTriggered s45ClawbackYears
  have hnot : ¬ (cessDate.toKey < (addYearsClamp execDate 2).toKey) := by omega
  simp [hnot]

theorem s45_enacted_clawback_triggers_notification
    (inp : S45Input) (cess : YMD)
    (hCess : inp.cessationDate? = some cess)
    (hEnacted : inp.noThirdPartyArrangement = true ∧ inp.hasSeparateLegalPersonality = true ∧
      inp.hasIssuedShareCapital = true ∧ inp.issuedShareCapitalBps ≥ s45LegacyThresholdBps)
    (hBefore : cess.toKey < (addYearsClamp inp.executionDate s45ClawbackYears).toKey) :
    (evalS45 inp).enactedClawbackTriggered = true ∧
      (evalS45 inp).clawbackTriggered = true ∧
      (evalS45 inp).notificationDueDate?.isSome = true := by
  unfold evalS45
  rcases hEnacted with ⟨hNoThird, hSep, hCap, hBps⟩
  have hEnElig : (inp.noThirdPartyArrangement && inp.hasSeparateLegalPersonality &&
      inp.hasIssuedShareCapital && decide (inp.issuedShareCapitalBps ≥ s45LegacyThresholdBps)) = true := by
    simp [hNoThird, hSep, hCap, hBps]
  have hEnClaw : s45ClawbackTriggered true inp.executionDate (some cess) = true := by
    unfold s45ClawbackTriggered
    simp [hBefore]
  simp [hEnElig, hCess, hEnClaw]

theorem s45_rollover_lands_on_unblocked_day
    (hols : List Nat) (fuel raw eff steps : Nat)
    (hRoll : rolloverDayNum hols [] fuel raw = some (eff, steps)) :
    isSundayDay eff = false ∧ hols.contains eff = false := by
  have h := stamping_rollover_lands_on_unblocked_day hols [] fuel raw eff steps hRoll
  exact ⟨h.2.1, h.2.2.1⟩

theorem s45_duty_conservation (inp : S45Input) :
    (evalS45 inp).statutoryDutyRelievedCents + (evalS45 inp).statutoryDutyDueCents = inp.stampDutyPayableCents := by
  unfold evalS45
  dsimp only
  split <;> omega

theorem s45_enacted_and_projected_duty_conservation (inp : S45Input) :
    (evalS45 inp).statutoryDutyRelievedCents + (evalS45 inp).statutoryDutyDueCents = inp.stampDutyPayableCents ∧
      (evalS45 inp).projectedDutyRelievedCents + (evalS45 inp).projectedDutyDueCents = inp.stampDutyPayableCents := by
  constructor
  · exact s45_duty_conservation inp
  · unfold evalS45
    dsimp only
    split <;> split <;> omega

theorem reit_pre_briefing_always_excluded
    (execDate : YMD) (isProspective : Bool) (assetKind : ReitAssetKind) (spvNonResBps : Nat)
    (hPre : execDate.toKey < reitProposalCutoff.toKey) :
    reitEligibleAtTransfer execDate isProspective assetKind spvNonResBps = false := by
  unfold reitEligibleAtTransfer
  have hnot : ¬ (reitProposalCutoff.toKey ≤ execDate.toKey) := by omega
  simp [hnot]

theorem reit_residential_always_excluded (execDate : YMD) (isProspective : Bool) (spvNonResBps : Nat) :
    reitEligibleAtTransfer execDate isProspective .residentialProperty spvNonResBps = false := by
  unfold reitEligibleAtTransfer
  by_cases h : reitProposalCutoff.toKey ≤ execDate.toKey <;> cases isProspective <;> simp [h]

theorem reit_already_listed_always_excluded (execDate : YMD) (assetKind : ReitAssetKind) (spvNonResBps : Nat) :
    reitEligibleAtTransfer execDate false assetKind spvNonResBps = false := by
  unfold reitEligibleAtTransfer
  simp

theorem reit_spv_95pct_cliff
    (execDate : YMD) (spvNonResBps : Nat)
    (hPub : reitProposalCutoff.toKey ≤ execDate.toKey) :
    reitEligibleAtTransfer execDate true .spvShares spvNonResBps = true ↔ spvNonResBps ≥ 9500 := by
  unfold reitEligibleAtTransfer reitSpvMinNonResidentialBps
  simp [hPub]

theorem reit_enacted_duty_always_full (inp : ReitInput) :
    (evalReit inp).statutoryDutyRelievedCents = 0 ∧
      (evalReit inp).statutoryDutyDueCents = inp.stampDutyPayableCents := by
  unfold evalReit
  simp

theorem reit_duty_conservation (inp : ReitInput) :
    (evalReit inp).statutoryDutyRelievedCents + (evalReit inp).statutoryDutyDueCents = inp.stampDutyPayableCents := by
  unfold evalReit
  simp

theorem reit_projected_duty_conservation (inp : ReitInput) :
    (evalReit inp).projectedDutyRelievedCents + (evalReit inp).projectedDutyDueCents = inp.stampDutyPayableCents := by
  unfold evalReit
  dsimp only
  split <;> omega

theorem reit_omitted_listing_date_zero_projected_relief (inp : ReitInput) (hNone : inp.listingDate? = none) :
    (evalReit inp).projectedDutyRelievedCents = 0 ∧
      (evalReit inp).projectedDutyDueCents = inp.stampDutyPayableCents := by
  unfold evalReit
  simp [hNone]

theorem reit_holding_end_anchored_to_execution_date
    (inp : ReitInput) (ld : YMD)
    (_hPub : reitProposalCutoff.toKey ≤ inp.executionDate.toKey)
    (hElig : reitEligibleAtTransfer inp.executionDate inp.isProspectiveSekhListingReit inp.assetKind inp.spvNonResidentialAssetBps = true)
    (hList : inp.listingDate? = some ld)
    (hWithin : ld.toKey ≤ (addMonthsClamp inp.executionDate reitListingDeadlineMonths).toKey)
    (hRem : inp.remainsListed2Yr = true)
    (hHold : inp.holdsAssets2Yr = true) :
    (evalReit inp).holdingPeriodEndsDate? = some (addYearsClamp inp.executionDate reitHoldingYears) ∧
      (evalReit inp).listingPeriodEndsDate? = some (addYearsClamp ld reitListingMaintenanceYears) := by
  unfold evalReit
  simp [hElig, hList, hWithin, hRem, hHold]

/-! ## Strict Boundary Parsers -/

private def isAsciiDigit (c : Char) : Bool :=
  decide ('0' ≤ c && c ≤ '9')

def parseStrictNat (field : String) (s : String) : Except String Nat :=
  if s.isEmpty then
    throw s!"Field '{field}' must be a non-empty unsigned integer."
  else if !s.all isAsciiDigit then
    throw s!"Field '{field}' must contain ASCII digits only."
  else if s.length > 1 && s.startsWith "0" then
    throw s!"Field '{field}' must not contain leading zeros."
  else
    match s.toNat? with
    | some n => .ok n
    | none => throw s!"Field '{field}' could not be parsed as an integer."

def parseStrictNatIn (field : String) (lo hi : Nat) (s : String) : Except String Nat := do
  let n ← parseStrictNat field s
  if n < lo || n > hi then
    throw s!"Field '{field}' must be between {lo} and {hi}."
  return n

def parseStrictBool01 (field : String) (s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => throw s!"Field '{field}' must be '0' or '1'."

def parseISOStrict (field : String) (s : String) : Except String YMD := do
  if s.length != 10 then
    throw s!"Field '{field}' must be an exact 10-character YYYY-MM-DD date."
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length != 4 || mStr.length != 2 || dStr.length != 2 then
      throw s!"Field '{field}' must be an exact YYYY-MM-DD date."
    if !(yStr.all isAsciiDigit && mStr.all isAsciiDigit && dStr.all isAsciiDigit) then
      throw s!"Field '{field}' must contain ASCII digits only."
    match yStr.toNat?, mStr.toNat?, dStr.toNat? with
    | some y, some m, some d =>
      let maxD := daysInMonth y m
      if y < 1900 || y > 2100 then
        throw s!"Field '{field}' year must be between 1900 and 2100."
      if m < 1 || m > 12 || d < 1 || d > maxD then
        throw s!"Field '{field}' is not a valid calendar date."
      return { year := y, month := m, day := d }
    | _, _, _ => throw s!"Field '{field}' could not be parsed as a date."
  | _ => throw s!"Field '{field}' must be an exact YYYY-MM-DD date."

private def parseOptIso (field : String) (s : String) : Except String (Option YMD) :=
  if s == "NONE" then .ok none else (some <$> parseISOStrict field s)

private def parseOptBool01 (field : String) (s : String) : Except String (Option Bool) :=
  if s == "NONE" then .ok none else (some <$> parseStrictBool01 field s)

private def parseOptNatIn (field : String) (lo hi : Nat) (s : String) : Except String (Option Nat) :=
  if s == "NONE" then .ok none else (some <$> parseStrictNatIn field lo hi s)

private def parseMode (s : String) : Except String EvalMode :=
  match s with
  | "s45_intra_group" => .ok .s45IntraGroup
  | "reit_listing_waiver" => .ok .reitListingWaiver
  | _ => throw "Field 'mode' must be 's45_intra_group' or 'reit_listing_waiver'."

private def parseOptAssetKind (s : String) : Except String (Option ReitAssetKind) :=
  match s with
  | "NONE" => .ok none
  | "direct_non_residential_property" => .ok (some .directNonResidentialProperty)
  | "spv_shares" => .ok (some .spvShares)
  | "residential_property" => .ok (some .residentialProperty)
  | _ => throw "Field 'asset_kind' must be 'direct_non_residential_property', 'spv_shares', 'residential_property', or 'NONE'."

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptDate : Option YMD → String
  | some d => jStr (formatYMD d)
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

/-- Render exact JSON receipt matching Python `eval_cap117_s45_reit_relief`. -/
def renderS45Receipt (execDate : YMD) (dutyCents : Nat) (r : S45Result) : String :=
  let covered := isWithinScheduleCoverage execDate
  let tier := if covered then verificationTier else stepDownTier
  let thms := if covered then s45LeanTheorems else []
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr tier),
    ("mode", jStr EvalMode.s45IntraGroup.toSlug),
    ("execution_date", jStr (formatYMD execDate)),
    ("regime_label", jStr r.regimeLabel),
    ("legislative_status", jStr r.legislativeStatus),
    ("stamp_duty_payable_cents", jNat dutyCents),
    ("statutory_duty_relieved_cents", jNat r.statutoryDutyRelievedCents),
    ("statutory_duty_due_cents", jNat r.statutoryDutyDueCents),
    ("projected_duty_relieved_cents", jNat r.projectedDutyRelievedCents),
    ("projected_duty_due_cents", jNat r.projectedDutyDueCents),
    ("primary_disqualification_reason", jOptStr r.primaryDisqualificationReason?),
    ("s45_association_threshold_bps", jOptNat (some r.associationThresholdBps)),
    ("s45_requires_issued_share_capital", jOptBool (some r.requiresIssuedShareCapital)),
    ("s45_eligible_at_execution", jOptBool (some r.eligibleAtExecution)),
    ("s45_enacted_eligible_at_execution", jOptBool (some r.enactedEligibleAtExecution)),
    ("s45_adjudication_deadline_date", jOptDate (some r.adjudicationDeadlineDate)),
    ("s45_clawback_end_date", jOptDate (some r.clawbackEndDate)),
    ("s45_clawback_triggered", jOptBool (some r.clawbackTriggered)),
    ("s45_enacted_clawback_triggered", jOptBool (some r.enactedClawbackTriggered)),
    ("s45_cessation_date", jOptDate r.cessationDate?),
    ("s45_notification_due_date", jOptDate r.notificationDueDate?),
    ("s45_notification_date", jOptDate r.notificationDate?),
    ("s45_notification_on_time", jOptBool r.notificationOnTime?),
    ("s45_level2_fine_exposed", jOptBool (some r.level2FineExposed)),
    ("s45_failure_to_notify_max_fine_cents", jOptNat (some r.failureToNotifyMaxFineCents)),
    ("s45_enacted_level2_fine_exposed", jOptBool (some r.enactedLevel2FineExposed)),
    ("s45_enacted_failure_to_notify_max_fine_cents", jOptNat (some r.enactedFailureToNotifyMaxFineCents)),
    ("reit_proposal_published_on_or_after", "null"),
    ("reit_spv_min_non_residential_bps", "null"),
    ("reit_waiver_eligible_at_transfer", "null"),
    ("reit_listing_deadline_date", "null"),
    ("reit_listing_date", "null"),
    ("reit_listing_within_6m", "null"),
    ("reit_holding_period_ends_date", "null"),
    ("reit_listing_period_ends_date", "null"),
    ("reit_clawback_triggered", "null"),
    ("statutory_scope_note", jStr statutoryScopeNote),
    ("lean_theorems", jArr (thms.map jStr)),
    ("schedule_covered_until", jStr (formatYMD scheduleCoveredUntil)),
    ("schedule_coverage_complete", jBool covered)
  ]

def renderReitReceipt (execDate : YMD) (dutyCents : Nat) (r : ReitResult) : String :=
  let covered := isWithinScheduleCoverage execDate
  let tier := if covered then verificationTier else stepDownTier
  let thms := if covered then reitLeanTheorems else []
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr tier),
    ("mode", jStr EvalMode.reitListingWaiver.toSlug),
    ("execution_date", jStr (formatYMD execDate)),
    ("regime_label", jStr "cap117_reit_waiver_proposal_cb1_1365_2026"),
    ("legislative_status", jStr "legislative_proposal_not_yet_enacted"),
    ("stamp_duty_payable_cents", jNat dutyCents),
    ("statutory_duty_relieved_cents", jNat r.statutoryDutyRelievedCents),
    ("statutory_duty_due_cents", jNat r.statutoryDutyDueCents),
    ("projected_duty_relieved_cents", jNat r.projectedDutyRelievedCents),
    ("projected_duty_due_cents", jNat r.projectedDutyDueCents),
    ("primary_disqualification_reason", jOptStr r.primaryDisqualificationReason?),
    ("s45_association_threshold_bps", "null"),
    ("s45_requires_issued_share_capital", "null"),
    ("s45_eligible_at_execution", "null"),
    ("s45_enacted_eligible_at_execution", "null"),
    ("s45_adjudication_deadline_date", "null"),
    ("s45_clawback_end_date", "null"),
    ("s45_clawback_triggered", "null"),
    ("s45_enacted_clawback_triggered", "null"),
    ("s45_cessation_date", "null"),
    ("s45_notification_due_date", "null"),
    ("s45_notification_date", "null"),
    ("s45_notification_on_time", "null"),
    ("s45_level2_fine_exposed", "null"),
    ("s45_failure_to_notify_max_fine_cents", "null"),
    ("s45_enacted_level2_fine_exposed", "null"),
    ("s45_enacted_failure_to_notify_max_fine_cents", "null"),
    ("reit_proposal_published_on_or_after", jOptBool (some r.proposalPublishedOnOrAfter)),
    ("reit_spv_min_non_residential_bps", jOptNat (some reitSpvMinNonResidentialBps)),
    ("reit_waiver_eligible_at_transfer", jOptBool (some r.waiverEligibleAtTransfer)),
    ("reit_listing_deadline_date", jOptDate (some r.listingDeadlineDate)),
    ("reit_listing_date", jOptDate r.listingDate?),
    ("reit_listing_within_6m", jOptBool r.listingWithin6m?),
    ("reit_holding_period_ends_date", jOptDate r.holdingPeriodEndsDate?),
    ("reit_listing_period_ends_date", jOptDate r.listingPeriodEndsDate?),
    ("reit_clawback_triggered", jOptBool (some r.clawbackTriggered)),
    ("statutory_scope_note", jStr statutoryScopeNote),
    ("lean_theorems", jArr (thms.map jStr)),
    ("schedule_covered_until", jStr (formatYMD scheduleCoveredUntil)),
    ("schedule_coverage_complete", jBool covered)
  ]

private def parseHolidaysCsv (s : String) : Except String (List YMD) := do
  if s == "-" || s == "NONE" then
    return []
  let parts := s.splitOn ","
  if parts.length > 2048 then
    throw "Field 'holidays' exceeds maximum length of 2048 dates."
  parts.mapM (parseISOStrict "holidays")

/--
  `hk-rules cap117-s45-reit-relief-2026 <mode> <execution_date> <stamp_duty_payable_cents>
  <has_issued_share_capital> <has_separate_legal_personality> <issued_share_capital_bps>
  <beneficial_interest_bps> <voting_rights_bps> <no_third_party_arrangement>
  <cessation_date> <notification_date> <is_prospective_sehk_listing_reit> <asset_kind>
  <spv_non_residential_asset_bps> <listing_date> <remains_listed_2yr> <holds_assets_2yr> <holidays_csv>`
  Use literal `NONE` for omitted/inactive optional parameters and `-` or `NONE` for empty holidays.
-/
def evalCli
    (modeStr execStr dutyStr
      hasCapStr hasSepStr capBpsStr benBpsStr voteBpsStr noThirdStr cessStr notifStr
      prospStr assetStr spvBpsStr listStr remListedStr holdsStr holidaysCsvStr : String) : Except String String := do
  let mode ← parseMode modeStr
  let execDate ← parseISOStrict "execution_date" execStr
  let dutyCents ← parseStrictNatIn "stamp_duty_payable_cents" 0 maxCentsBound dutyStr
  let hasCap? ← parseOptBool01 "has_issued_share_capital" hasCapStr
  let hasSep? ← parseOptBool01 "has_separate_legal_personality" hasSepStr
  let capBps? ← parseOptNatIn "issued_share_capital_bps" 0 bpsDenom capBpsStr
  let benBps? ← parseOptNatIn "beneficial_interest_bps" 0 bpsDenom benBpsStr
  let voteBps? ← parseOptNatIn "voting_rights_bps" 0 bpsDenom voteBpsStr
  let noThird? ← parseOptBool01 "no_third_party_arrangement" noThirdStr
  let cess? ← parseOptIso "cessation_date" cessStr
  let notif? ← parseOptIso "notification_date" notifStr
  let prosp? ← parseOptBool01 "is_prospective_sehk_listing_reit" prospStr
  let asset? ← parseOptAssetKind assetStr
  let spvBps? ← parseOptNatIn "spv_non_residential_asset_bps" 0 bpsDenom spvBpsStr
  let list? ← parseOptIso "listing_date" listStr
  let remListed? ← parseOptBool01 "remains_listed_2yr" remListedStr
  let holds? ← parseOptBool01 "holds_assets_2yr" holdsStr
  let holidays ← parseHolidaysCsv holidaysCsvStr
  match mode with
  | .s45IntraGroup =>
    if prosp?.isSome || asset?.isSome || spvBps?.isSome || list?.isSome || remListed?.isSome || holds?.isSome then
      throw "REIT fields must be omitted/null in 's45_intra_group' mode."
    let some hasCap := hasCap? | throw "Field 'has_issued_share_capital' is required in 's45_intra_group' mode."
    let some hasSep := hasSep? | throw "Field 'has_separate_legal_personality' is required in 's45_intra_group' mode."
    let some noThird := noThird? | throw "Field 'no_third_party_arrangement' is required in 's45_intra_group' mode."
    if hasCap && capBps?.isNone then
      throw "Field 'issued_share_capital_bps' is required when 'has_issued_share_capital' is true."
    let capBps := capBps?.getD 0
    if !hasCap && capBps > 0 then
      throw "Contradictory inputs: 'issued_share_capital_bps' cannot be positive when 'has_issued_share_capital' is false."
    if !(execDate.toKey < s45Bill3Cutoff.toKey) && benBps?.isNone && voteBps?.isNone then
      throw "At least one of 'beneficial_interest_bps' or 'voting_rights_bps' is required for post-2026-02-25 Bill 3 evaluation."
    let benBps := benBps?.getD 0
    let voteBps := voteBps?.getD 0
    match cess? with
    | some c =>
      if c.toKey < execDate.toKey then
        throw "Chronological error: 'cessation_date' must be on or after 'execution_date'."
    | none =>
      if notif?.isSome then
        throw "Field 'notification_date' requires 'cessation_date' to be provided."
    match cess?, notif? with
    | some c, some n =>
      if n.toKey < c.toKey then
        throw "Chronological error: 'notification_date' must be on or after 'cessation_date'."
    | _, _ => pure ()
    let inp : S45Input := {
      executionDate := execDate
      stampDutyPayableCents := dutyCents
      hasIssuedShareCapital := hasCap
      hasSeparateLegalPersonality := hasSep
      issuedShareCapitalBps := capBps
      beneficialInterestBps := benBps
      votingRightsBps := voteBps
      noThirdPartyArrangement := noThird
      cessationDate? := cess?
      notificationDate? := notif?
      holidays := holidays
    }
    return renderS45Receipt execDate dutyCents (evalS45 inp)
  | .reitListingWaiver =>
    if hasCap?.isSome || hasSep?.isSome || capBps?.isSome || benBps?.isSome ||
        voteBps?.isSome || noThird?.isSome || cess?.isSome || notif?.isSome then
      throw "s. 45 fields must be omitted/null in 'reit_listing_waiver' mode."
    let some prosp := prosp? | throw "Field 'is_prospective_sehk_listing_reit' is required in 'reit_listing_waiver' mode."
    let some asset := asset? | throw "Field 'asset_kind' is required in 'reit_listing_waiver' mode."
    let some remListed := remListed? | throw "Field 'remains_listed_2yr' is required in 'reit_listing_waiver' mode."
    let some holds := holds? | throw "Field 'holds_assets_2yr' is required in 'reit_listing_waiver' mode."
    let spvBps ←
      match asset with
      | .spvShares =>
        match spvBps? with
        | some v => pure v
        | none => throw "Field 'spv_non_residential_asset_bps' is required when 'asset_kind' is 'spv_shares'."
      | _ =>
        if spvBps?.isSome then
          throw "Field 'spv_non_residential_asset_bps' must be omitted/null unless 'asset_kind' is 'spv_shares'."
        pure 0
    match list? with
    | some ld =>
      if ld.toKey < execDate.toKey then
        throw "Chronological error: 'listing_date' must be on or after 'execution_date'."
    | none => pure ()
    let inp : ReitInput := {
      executionDate := execDate
      stampDutyPayableCents := dutyCents
      isProspectiveSekhListingReit := prosp
      assetKind := asset
      spvNonResidentialAssetBps := spvBps
      listingDate? := list?
      remainsListed2Yr := remListed
      holdsAssets2Yr := holds
    }
    return renderReitReceipt execDate dutyCents (evalReit inp)

private def runCli (args : List String) : IO UInt32 := do
  match args with
  | [modeStr, execStr, dutyStr, hasCapStr, hasSepStr, capBpsStr, benBpsStr, voteBpsStr, noThirdStr,
      cessStr, notifStr, prospStr, assetStr, spvBpsStr, listStr, remListedStr, holdsStr, holidaysCsvStr] =>
    match evalCli modeStr execStr dutyStr hasCapStr hasSepStr capBpsStr benBpsStr voteBpsStr noThirdStr
        cessStr notifStr prospStr assetStr spvBpsStr listStr remListedStr holdsStr holidaysCsvStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap117-s45-reit-relief-2026 <mode> <execution_date> <stamp_duty_payable_cents> <has_issued_share_capital> <has_separate_legal_personality> <issued_share_capital_bps> <beneficial_interest_bps> <voting_rights_bps> <no_third_party_arrangement> <cessation_date> <notification_date> <is_prospective_sehk_listing_reit> <asset_kind> <spv_non_residential_asset_bps> <listing_date> <remains_listed_2yr> <holds_assets_2yr> <holidays_csv>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap117-s45-reit-relief-2026", runCli)
]

end HKRules.Rules.Cap117.S45ReitRelief2026
