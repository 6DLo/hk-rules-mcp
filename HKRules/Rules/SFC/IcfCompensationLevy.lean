/-
  HKRules.Rules.SFC.IcfCompensationLevy
  Clean-room Lean 4.36.0 formalization of Hong Kong Investor Compensation Fund rules:
  - Cap. 571AC ss. 3(1)-(2) per-claimant compensation caps: HK$150,000 pre-2020 vs
    HK$500,000 from 2020-01-01 (L.N. 132 of 2019), separate for securities and futures
  - Cap. 571T s. 2 qualifying-client exclusions & Northbound Stock Connect coverage
    (L.N. 130 of 2019, eff. 2020-01-01; Southbound and OTC excluded)
  - Cap. 571T ss. 3(2) & 4(3)-(4) claim-lodging windows (3m notice min / 6m awareness)
  - Cap. 571AB ss. 2A, 4, 9-11, 25-27 levy rates (0.002% securities half-up, HK$0.50
    standard futures, HK$0.10 mini/stock futures), 2005-12-19 G.N. 5808 exemption cutoff,
    and strict > / < NAV suspension and reinstatement triggers
    (pre-2020: >HK$1.4B / <HK$1.0B; from 2020-01-01: >HK$3.0B / <HK$2.0B).
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.SFC.IcfCompensationLevy

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Parameters -/

def sfoCommencement : YMD := { year := 2003, month := 4, day := 1 }
def exemption2005Cutoff : YMD := { year := 2005, month := 12, day := 19 }
def amendments2019Cutoff : YMD := { year := 2020, month := 1, day := 1 }

def pre2020CapCents : Nat := 15000000
def post2020CapCents : Nat := 50000000

def noticeMinMonths : Nat := 3
def noNoticeAwarenessMonths : Nat := 6

def pre2020SuspensionNavCents : Nat := 140000000000
def pre2020ReinstatementNavCents : Nat := 100000000000
def post2020SuspensionNavCents : Nat := 300000000000
def post2020ReinstatementNavCents : Nat := 200000000000

def s25ExemptionMinLeadMonths : Nat := 1
def s26TerminationMinLeadMonths : Nat := 2

def securitiesRateNum : Nat := 2
def securitiesRateDen : Nat := 100000
def standardFuturesCents : Nat := 50
def miniFuturesCents : Nat := 10
def stockFuturesCents : Nat := 10

def maxAmountCents : Nat := 1000000000000000
def maxContracts : Nat := 1000000000

/-! ## Types -/

inductive ProductChannel where
  | hkSehkSecurities
  | hkHkfeFutures
  | hkSecuritiesAndFutures
  | stockConnectNorthboundSecurities
  | stockConnectSouthboundSecurities
  | otcNonExchangeProduct
  deriving Repr, DecidableEq

def ProductChannel.toSlug : ProductChannel → String
  | .hkSehkSecurities => "hk_sehk_securities"
  | .hkHkfeFutures => "hk_hkfe_futures"
  | .hkSecuritiesAndFutures => "hk_securities_and_futures"
  | .stockConnectNorthboundSecurities => "stock_connect_northbound_securities"
  | .stockConnectSouthboundSecurities => "stock_connect_southbound_securities"
  | .otcNonExchangeProduct => "otc_non_exchange_product"

def parseChannel (s : String) : Except String ProductChannel :=
  match s with
  | "hk_sehk_securities" => .ok .hkSehkSecurities
  | "hk_hkfe_futures" => .ok .hkHkfeFutures
  | "hk_securities_and_futures" => .ok .hkSecuritiesAndFutures
  | "stock_connect_northbound_securities" => .ok .stockConnectNorthboundSecurities
  | "stock_connect_southbound_securities" => .ok .stockConnectSouthboundSecurities
  | "otc_non_exchange_product" => .ok .otcNonExchangeProduct
  | _ => .error s!"Invalid product_channel: {s}"

inductive ClaimantStatus where
  | qualifyingRetailClient
  | excludedLicensedOrAfi
  deriving Repr, DecidableEq

def ClaimantStatus.toSlug : ClaimantStatus → String
  | .qualifyingRetailClient => "qualifying_retail_client"
  | .excludedLicensedOrAfi => "excluded_licensed_or_afi"

def parseClaimantStatus (s : String) : Except String ClaimantStatus :=
  match s with
  | "qualifying_retail_client" => .ok .qualifyingRetailClient
  | "excluded_licensed_or_afi" => .ok .excludedLicensedOrAfi
  | _ => .error s!"Invalid claimant_status: {s}"

inductive DeadlineBasis where
  | notice3mMin
  | noNotice6m
  | unspecifiedDates
  deriving Repr, DecidableEq

def DeadlineBasis.toSlug : DeadlineBasis → String
  | .notice3mMin => "cap571t_s3_2_notice_3m_min"
  | .noNotice6m => "cap571t_s4_3_b_no_notice_6m"
  | .unspecifiedDates => "unspecified_dates"

inductive LevyTriggerAction where
  | notEvaluated
  | suspendS25Allowed
  | reinstateS26Required
  | holdCurrentStatus
  deriving Repr, DecidableEq

def LevyTriggerAction.toSlug : LevyTriggerAction → String
  | .notEvaluated => "not_evaluated"
  | .suspendS25Allowed => "suspend_levy_s25_notice_allowed"
  | .reinstateS26Required => "reinstate_levy_s26_termination_required"
  | .holdCurrentStatus => "hold_current_status"

structure IcfInput where
  defaultDate : YMD
  levyAssessmentDate : YMD
  productChannel : ProductChannel
  claimantStatus : ClaimantStatus
  securitiesLossCents : Nat
  futuresLossCents : Nat
  noticePublished : Bool
  noticeDate : Option YMD
  noticeClosingDate : Option YMD
  awarenessDate : Option YMD
  claimLodgedDate : Option YMD
  icfNavCents : Option Nat
  exemptionNoticeActive : Bool
  securitiesConsiderationCents : Nat
  standardFuturesContracts : Nat
  miniFuturesContracts : Nat
  stockFuturesContracts : Nat
  deriving Repr, DecidableEq

structure IcfOutput where
  defaultDate : YMD
  levyAssessmentDate : YMD
  compensationRegime : String
  productChannel : ProductChannel
  claimantStatus : ClaimantStatus
  securitiesCovered : Bool
  futuresCovered : Bool
  claimEligible : Bool
  perAssetCapCents : Nat
  combinedMaxCapCents : Nat
  securitiesPayableCents : Nat
  futuresPayableCents : Nat
  totalPayableCents : Nat
  securitiesExcessLossCents : Nat
  futuresExcessLossCents : Nat
  totalExcessLossCents : Nat
  deadlineBasis : DeadlineBasis
  statutoryMinDeadlineDate : Option YMD
  effectiveDeadlineDate : Option YMD
  noticePeriodCompliant : Option Bool
  claimTimelinessChecked : Bool
  claimLodgedOnTime : Option Bool
  claimBarredAbsentSfcDiscretion : Option Bool
  levyRegime : String
  levySuspensionThresholdCents : Nat
  levyReinstatementThresholdCents : Nat
  s25ExemptionMinLeadMonths : Nat
  s26TerminationMinLeadMonths : Nat
  levyNavChecked : Bool
  levyTriggerAction : LevyTriggerAction
  levyExemption2005InForce : Bool
  effectiveLevySuspended : Bool
  statutorySecuritiesLevyPerSideCents : Nat
  statutoryFuturesLevyPerSideCents : Nat
  statutoryTotalLevyPerSideCents : Nat
  payableTotalLevyPerSideCents : Nat
  deriving Repr, DecidableEq

/-! ## Pure Helpers -/

def isPost2020 (d : YMD) : Bool :=
  decide (amendments2019Cutoff.toKey ≤ d.toKey)

def isExemption2005InForce (d : YMD) : Bool :=
  decide (exemption2005Cutoff.toKey ≤ d.toKey)

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let total := d.year * 12 + (d.month - 1) + months
  let y := total / 12
  let m := total % 12 + 1
  let maxD := daysInMonth y m
  { year := y, month := m, day := Nat.min d.day maxD }

def calcSecuritiesLevyPerSide (considerationCents : Nat) : Nat :=
  (considerationCents * securitiesRateNum + (securitiesRateDen / 2)) / securitiesRateDen

def calcFuturesLevyPerSide (stdC miniC stockC : Nat) : Nat :=
  stdC * standardFuturesCents + miniC * miniFuturesCents + stockC * stockFuturesCents

def channelSecuritiesCovered (ch : ProductChannel) (post2020 : Bool) : Bool :=
  match ch with
  | .hkSehkSecurities => true
  | .hkSecuritiesAndFutures => true
  | .stockConnectNorthboundSecurities => post2020
  | _ => false

def channelFuturesCovered (ch : ProductChannel) : Bool :=
  match ch with
  | .hkHkfeFutures => true
  | .hkSecuritiesAndFutures => true
  | _ => false

def evalLevyTriggerAction (icfNavCents suspNav reinNav : Nat) (effSuspended : Bool) : LevyTriggerAction :=
  if suspNav < icfNavCents then
    if effSuspended then .holdCurrentStatus else .suspendS25Allowed
  else if icfNavCents < reinNav then
    if effSuspended then .reinstateS26Required else .holdCurrentStatus
  else .holdCurrentStatus

def evalIcfPure (inp : IcfInput) : IcfOutput :=
  let post2020 := isPost2020 inp.defaultDate
  let compRegime := if post2020 then "post_2020_500k" else "pre_2020_150k"
  let perAssetCap := if post2020 then post2020CapCents else pre2020CapCents
  let combinedCap := perAssetCap * 2

  let secCovered := channelSecuritiesCovered inp.productChannel post2020
  let futCovered := channelFuturesCovered inp.productChannel
  let eligible := decide (inp.claimantStatus = .qualifyingRetailClient) && (secCovered || futCovered)

  let secPayable := if eligible && secCovered then Nat.min inp.securitiesLossCents perAssetCap else 0
  let futPayable := if eligible && futCovered then Nat.min inp.futuresLossCents perAssetCap else 0
  let totalPayable := secPayable + futPayable
  let secExcess := inp.securitiesLossCents - secPayable
  let futExcess := inp.futuresLossCents - futPayable
  let totalExcess := secExcess + futExcess

  let (dlBasis, statMinDl, effDl, noticeOk) :=
    match inp.noticePublished, inp.noticeDate, inp.awarenessDate with
    | true, some nd, _ =>
      let minDl := addMonthsClamped nd noticeMinMonths
      match inp.noticeClosingDate with
      | some cd =>
        let ok := decide (minDl.toKey ≤ cd.toKey)
        let eff := if ok then some cd else none
        (DeadlineBasis.notice3mMin, some minDl, eff, some ok)
      | none => (DeadlineBasis.notice3mMin, some minDl, none, none)
    | false, _, some ad =>
      let dl := addMonthsClamped ad noNoticeAwarenessMonths
      (DeadlineBasis.noNotice6m, some dl, some dl, none)
    | _, _, _ =>
      (DeadlineBasis.unspecifiedDates, none, none, none)

  let (timelyChecked, onTime, barred) :=
    match inp.claimLodgedDate, effDl, dlBasis, noticeOk, statMinDl with
    | some ld, some dl, _, _, _ =>
      let ok := decide (ld.toKey ≤ dl.toKey)
      (true, some ok, some (!ok))
    | some ld, none, .notice3mMin, none, some minDl =>
      if decide (ld.toKey ≤ minDl.toKey) then (true, some true, some false)
      else (false, none, none)
    | _, _, _, _, _ =>
      (false, none, none)

  let levyPost2020 := isPost2020 inp.levyAssessmentDate
  let levyRegime := if levyPost2020 then "post_2020_3000m_2000m" else "pre_2020_1400m_1000m"
  let suspNav := if levyPost2020 then post2020SuspensionNavCents else pre2020SuspensionNavCents
  let reinNav := if levyPost2020 then post2020ReinstatementNavCents else pre2020ReinstatementNavCents
  let ex2005InForce := isExemption2005InForce inp.levyAssessmentDate
  let effSuspended := ex2005InForce && inp.exemptionNoticeActive
  let (navChecked, triggerAction) :=
    match inp.icfNavCents with
    | none => (false, LevyTriggerAction.notEvaluated)
    | some nav => (true, evalLevyTriggerAction nav suspNav reinNav effSuspended)

  let levySecCovered := channelSecuritiesCovered inp.productChannel levyPost2020
  let statSecLevy := if levySecCovered then calcSecuritiesLevyPerSide inp.securitiesConsiderationCents else 0
  let statFutLevy := if futCovered then calcFuturesLevyPerSide inp.standardFuturesContracts inp.miniFuturesContracts inp.stockFuturesContracts else 0
  let statTotalLevy := statSecLevy + statFutLevy
  let payableTotalLevy := if effSuspended then 0 else statTotalLevy

  {
    defaultDate := inp.defaultDate
    levyAssessmentDate := inp.levyAssessmentDate
    compensationRegime := compRegime
    productChannel := inp.productChannel
    claimantStatus := inp.claimantStatus
    securitiesCovered := secCovered
    futuresCovered := futCovered
    claimEligible := eligible
    perAssetCapCents := perAssetCap
    combinedMaxCapCents := combinedCap
    securitiesPayableCents := secPayable
    futuresPayableCents := futPayable
    totalPayableCents := totalPayable
    securitiesExcessLossCents := secExcess
    futuresExcessLossCents := futExcess
    totalExcessLossCents := totalExcess
    deadlineBasis := dlBasis
    statutoryMinDeadlineDate := statMinDl
    effectiveDeadlineDate := effDl
    noticePeriodCompliant := noticeOk
    claimTimelinessChecked := timelyChecked
    claimLodgedOnTime := onTime
    claimBarredAbsentSfcDiscretion := barred
    levyRegime := levyRegime
    levySuspensionThresholdCents := suspNav
    levyReinstatementThresholdCents := reinNav
    s25ExemptionMinLeadMonths := s25ExemptionMinLeadMonths
    s26TerminationMinLeadMonths := s26TerminationMinLeadMonths
    levyNavChecked := navChecked
    levyTriggerAction := triggerAction
    levyExemption2005InForce := ex2005InForce
    effectiveLevySuspended := effSuspended
    statutorySecuritiesLevyPerSideCents := statSecLevy
    statutoryFuturesLevyPerSideCents := statFutLevy
    statutoryTotalLevyPerSideCents := statTotalLevy
    payableTotalLevyPerSideCents := payableTotalLevy
  }

def evalIcf (inp : IcfInput) : Except String IcfOutput := do
  if inp.defaultDate.toKey < sfoCommencement.toKey then
    throw "Field 'default_date' must be on or after '2003-04-01' (SFO commencement)."
  if inp.levyAssessmentDate.toKey < sfoCommencement.toKey then
    throw "Field 'levy_assessment_date' must be on or after '2003-04-01' (SFO commencement)."
  if inp.securitiesLossCents > maxAmountCents then
    throw s!"Field 'securities_loss_cents' exceeds maximum {maxAmountCents}."
  if inp.futuresLossCents > maxAmountCents then
    throw s!"Field 'futures_loss_cents' exceeds maximum {maxAmountCents}."
  match inp.icfNavCents with
  | some nav =>
    if nav > maxAmountCents then
      throw s!"Field 'icf_nav_cents' exceeds maximum {maxAmountCents}."
  | none => pure ()
  if inp.securitiesConsiderationCents > maxAmountCents then
    throw s!"Field 'securities_consideration_cents' exceeds maximum {maxAmountCents}."
  if inp.standardFuturesContracts > maxContracts then
    throw s!"Field 'standard_futures_contracts' exceeds maximum {maxContracts}."
  if inp.miniFuturesContracts > maxContracts then
    throw s!"Field 'mini_futures_contracts' exceeds maximum {maxContracts}."
  if inp.stockFuturesContracts > maxContracts then
    throw s!"Field 'stock_futures_contracts' exceeds maximum {maxContracts}."
  if inp.noticePublished && inp.noticeDate.isNone then
    throw "Field 'notice_date' is required when 'notice_published' is true."
  if inp.noticePublished && inp.awarenessDate.isSome then
    throw "Field 'awareness_date' cannot be provided when 'notice_published' is true."
  if !inp.noticePublished && inp.noticeDate.isSome then
    throw "Field 'notice_date' cannot be provided when 'notice_published' is false."
  if !inp.noticePublished && inp.noticeClosingDate.isSome then
    throw "Field 'notice_closing_date' cannot be provided when 'notice_published' is false."
  match inp.noticeDate with
  | some nd =>
    if nd.toKey < inp.defaultDate.toKey then
      throw "Field 'notice_date' must be on or after 'default_date'."
  | none => pure ()
  match inp.awarenessDate with
  | some ad =>
    if ad.toKey < inp.defaultDate.toKey then
      throw "Field 'awareness_date' must be on or after 'default_date'."
  | none => pure ()
  match inp.noticeDate, inp.noticeClosingDate with
  | some nd, some cd =>
    if cd.toKey < nd.toKey then
      throw "Field 'notice_closing_date' must be on or after 'notice_date'."
  | _, _ => pure ()
  match inp.claimLodgedDate with
  | some ld =>
    if ld.toKey < inp.defaultDate.toKey then
      throw "Field 'claim_lodged_date' must be on or after 'default_date'."
    if !inp.noticePublished then
      match inp.awarenessDate with
      | some ad =>
        if ld.toKey < ad.toKey then
          throw "Field 'claim_lodged_date' must be on or after 'awareness_date'."
      | none => pure ()
  | none => pure ()
  return evalIcfPure inp

/-! ## Universal Kernel-Checked Theorems -/

theorem compensation_cap_cutoff_2020_01_01 (inp : IcfInput) :
    let r := evalIcfPure inp
    (inp.defaultDate.toKey < amendments2019Cutoff.toKey →
      r.perAssetCapCents = pre2020CapCents ∧ r.combinedMaxCapCents = 2 * pre2020CapCents) ∧
    (amendments2019Cutoff.toKey ≤ inp.defaultDate.toKey →
      r.perAssetCapCents = post2020CapCents ∧ r.combinedMaxCapCents = 2 * post2020CapCents) := by
  dsimp [evalIcfPure, isPost2020]
  constructor
  · intro h
    have hf : decide (amendments2019Cutoff.toKey ≤ inp.defaultDate.toKey) = false :=
      decide_eq_false (by omega)
    simp [hf]; omega
  · intro h
    have ht : decide (amendments2019Cutoff.toKey ≤ inp.defaultDate.toKey) = true :=
      decide_eq_true h
    simp [ht]; omega

theorem stock_connect_northbound_coverage_cutoff (inp : IcfInput) :
    let r := evalIcfPure inp
    (inp.productChannel = .stockConnectNorthboundSecurities →
      r.securitiesCovered = isPost2020 inp.defaultDate ∧ r.futuresCovered = false) ∧
    (inp.productChannel = .stockConnectSouthboundSecurities →
      r.securitiesCovered = false ∧ r.futuresCovered = false ∧ r.claimEligible = false) ∧
    (inp.productChannel = .otcNonExchangeProduct →
      r.securitiesCovered = false ∧ r.futuresCovered = false ∧ r.claimEligible = false) := by
  dsimp [evalIcfPure]
  refine ⟨?_, ?_, ?_⟩
  · intro h; simp [h, channelSecuritiesCovered, channelFuturesCovered]
  · intro h; simp [h, channelSecuritiesCovered, channelFuturesCovered]
  · intro h; simp [h, channelSecuritiesCovered, channelFuturesCovered]

theorem excluded_claimant_receives_zero (inp : IcfInput)
    (hExcl : inp.claimantStatus = .excludedLicensedOrAfi) :
    let r := evalIcfPure inp
    r.claimEligible = false ∧
    r.securitiesPayableCents = 0 ∧
    r.futuresPayableCents = 0 ∧
    r.totalPayableCents = 0 ∧
    r.securitiesExcessLossCents = inp.securitiesLossCents ∧
    r.futuresExcessLossCents = inp.futuresLossCents := by
  dsimp [evalIcfPure]
  simp [hExcl]

theorem payable_bounded_by_cap_and_loss (inp : IcfInput) :
    let r := evalIcfPure inp
    r.securitiesPayableCents ≤ r.perAssetCapCents ∧
    r.securitiesPayableCents ≤ inp.securitiesLossCents ∧
    r.futuresPayableCents ≤ r.perAssetCapCents ∧
    r.futuresPayableCents ≤ inp.futuresLossCents ∧
    r.totalPayableCents ≤ r.combinedMaxCapCents := by
  dsimp [evalIcfPure]
  have h1 : (if ((decide (inp.claimantStatus = .qualifyingRetailClient) &&
      (channelSecuritiesCovered inp.productChannel (isPost2020 inp.defaultDate) ||
        channelFuturesCovered inp.productChannel)) &&
      channelSecuritiesCovered inp.productChannel (isPost2020 inp.defaultDate)) = true
      then Nat.min inp.securitiesLossCents (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents)
      else 0) ≤ (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents) := by
    split
    · exact Nat.min_le_right _ _
    · exact Nat.zero_le _
  have h2 : (if ((decide (inp.claimantStatus = .qualifyingRetailClient) &&
      (channelSecuritiesCovered inp.productChannel (isPost2020 inp.defaultDate) ||
        channelFuturesCovered inp.productChannel)) &&
      channelSecuritiesCovered inp.productChannel (isPost2020 inp.defaultDate)) = true
      then Nat.min inp.securitiesLossCents (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents)
      else 0) ≤ inp.securitiesLossCents := by
    split
    · exact Nat.min_le_left _ _
    · exact Nat.zero_le _
  have h3 : (if ((decide (inp.claimantStatus = .qualifyingRetailClient) &&
      (channelSecuritiesCovered inp.productChannel (isPost2020 inp.defaultDate) ||
        channelFuturesCovered inp.productChannel)) &&
      channelFuturesCovered inp.productChannel) = true
      then Nat.min inp.futuresLossCents (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents)
      else 0) ≤ (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents) := by
    split
    · exact Nat.min_le_right _ _
    · exact Nat.zero_le _
  have h4 : (if ((decide (inp.claimantStatus = .qualifyingRetailClient) &&
      (channelSecuritiesCovered inp.productChannel (isPost2020 inp.defaultDate) ||
        channelFuturesCovered inp.productChannel)) &&
      channelFuturesCovered inp.productChannel) = true
      then Nat.min inp.futuresLossCents (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents)
      else 0) ≤ inp.futuresLossCents := by
    split
    · exact Nat.min_le_left _ _
    · exact Nat.zero_le _
  exact ⟨h1, h2, h3, h4, by omega⟩

theorem loss_conservation_exact (inp : IcfInput) :
    let r := evalIcfPure inp
    r.securitiesPayableCents + r.securitiesExcessLossCents = inp.securitiesLossCents ∧
    r.futuresPayableCents + r.futuresExcessLossCents = inp.futuresLossCents ∧
    r.totalPayableCents + r.totalExcessLossCents = inp.securitiesLossCents + inp.futuresLossCents := by
  have hb := payable_bounded_by_cap_and_loss inp
  dsimp [evalIcfPure] at hb ⊢
  omega

theorem dual_asset_class_doubles_single_cap (inp : IcfInput)
    (hCh : inp.productChannel = .hkSecuritiesAndFutures)
    (hSt : inp.claimantStatus = .qualifyingRetailClient)
    (hSec : (evalIcfPure inp).perAssetCapCents ≤ inp.securitiesLossCents)
    (hFut : (evalIcfPure inp).perAssetCapCents ≤ inp.futuresLossCents) :
    (evalIcfPure inp).totalPayableCents = 2 * (evalIcfPure inp).perAssetCapCents := by
  dsimp [evalIcfPure] at hSec hFut ⊢
  simp [hCh, hSt, channelSecuritiesCovered, channelFuturesCovered, Nat.min_eq_right hSec, Nat.min_eq_right hFut]
  omega

theorem payable_monotone_in_loss (inp : IcfInput) (extraSec extraFut : Nat) :
    let r1 := evalIcfPure inp
    let r2 := evalIcfPure { inp with
      securitiesLossCents := inp.securitiesLossCents + extraSec
      futuresLossCents := inp.futuresLossCents + extraFut }
    r1.securitiesPayableCents ≤ r2.securitiesPayableCents ∧
    r1.futuresPayableCents ≤ r2.futuresPayableCents ∧
    r1.totalPayableCents ≤ r2.totalPayableCents := by
  dsimp [evalIcfPure]
  have hs : Nat.min inp.securitiesLossCents (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents) ≤
      Nat.min (inp.securitiesLossCents + extraSec) (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents) := by
    generalize (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents) = cap
    simp only [Nat.min_def]; split <;> split <;> omega
  have hf : Nat.min inp.futuresLossCents (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents) ≤
      Nat.min (inp.futuresLossCents + extraFut) (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents) := by
    generalize (if isPost2020 inp.defaultDate then post2020CapCents else pre2020CapCents) = cap
    simp only [Nat.min_def]; split <;> split <;> omega
  refine ⟨?_, ?_, ?_⟩
  · split
    · exact hs
    · exact Nat.le_refl 0
  · split
    · exact hf
    · exact Nat.le_refl 0
  · apply Nat.add_le_add
    · split
      · exact hs
      · exact Nat.le_refl 0
    · split
      · exact hf
      · exact Nat.le_refl 0

theorem levy_trigger_cutoff_and_hysteresis (inp : IcfInput) :
    let r := evalIcfPure inp
    (inp.icfNavCents = none →
      r.levyNavChecked = false ∧ r.levyTriggerAction = .notEvaluated) ∧
    (∀ nav, inp.icfNavCents = some nav →
      r.levyNavChecked = true ∧
      (r.levySuspensionThresholdCents < nav →
        r.levyTriggerAction = if r.effectiveLevySuspended then .holdCurrentStatus else .suspendS25Allowed) ∧
      (nav < r.levyReinstatementThresholdCents →
        r.levyTriggerAction = if r.effectiveLevySuspended then .reinstateS26Required else .holdCurrentStatus) ∧
      (r.levyReinstatementThresholdCents ≤ nav ∧
        nav ≤ r.levySuspensionThresholdCents →
        r.levyTriggerAction = .holdCurrentStatus)) := by
  refine ⟨fun h => by simp [evalIcfPure, h], fun nav hnav => ?_⟩
  refine ⟨by simp [evalIcfPure, hnav], ?_, ?_, ?_⟩
  · intro h
    simp only [evalIcfPure, evalLevyTriggerAction, hnav] at h ⊢
    simp [h]
  · intro h
    simp only [evalIcfPure, evalLevyTriggerAction, hnav] at h ⊢
    have hnot : ¬((if isPost2020 inp.levyAssessmentDate = true then post2020SuspensionNavCents else pre2020SuspensionNavCents) < nav) := by
      cases hp : isPost2020 inp.levyAssessmentDate <;>
        simp [hp, pre2020SuspensionNavCents, pre2020ReinstatementNavCents, post2020SuspensionNavCents, post2020ReinstatementNavCents] at h ⊢ <;>
        omega
    simp [hnot, h]
  · intro ⟨h1, h2⟩
    simp only [evalIcfPure, evalLevyTriggerAction, hnav] at h1 h2 ⊢
    simp [show ¬((if isPost2020 inp.levyAssessmentDate = true then post2020SuspensionNavCents else pre2020SuspensionNavCents) < nav) by omega,
          show ¬(nav < (if isPost2020 inp.levyAssessmentDate = true then post2020ReinstatementNavCents else pre2020ReinstatementNavCents)) by omega]

theorem levy_suspension_threshold_strictly_exceeds_reinstatement (inp : IcfInput) :
    let r := evalIcfPure inp
    r.levyReinstatementThresholdCents < r.levySuspensionThresholdCents := by
  dsimp [evalIcfPure]
  cases isPost2020 inp.levyAssessmentDate <;> decide

theorem levy_exemption_2005_cutoff_and_payable_zero (inp : IcfInput) :
    let r := evalIcfPure inp
    (inp.levyAssessmentDate.toKey < exemption2005Cutoff.toKey →
      r.levyExemption2005InForce = false ∧
      r.effectiveLevySuspended = false ∧
      r.payableTotalLevyPerSideCents = r.statutoryTotalLevyPerSideCents) ∧
    (exemption2005Cutoff.toKey ≤ inp.levyAssessmentDate.toKey →
      inp.exemptionNoticeActive = true →
      r.effectiveLevySuspended = true ∧ r.payableTotalLevyPerSideCents = 0) ∧
    (inp.exemptionNoticeActive = false →
      r.payableTotalLevyPerSideCents = r.statutoryTotalLevyPerSideCents) ∧
    (r.effectiveLevySuspended = true → r.payableTotalLevyPerSideCents = 0) := by
  dsimp [evalIcfPure, isExemption2005InForce]
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro h
    have hf : decide (exemption2005Cutoff.toKey ≤ inp.levyAssessmentDate.toKey) = false :=
      decide_eq_false (by omega)
    simp [hf]
  · intro h hact
    have ht : decide (exemption2005Cutoff.toKey ≤ inp.levyAssessmentDate.toKey) = true :=
      decide_eq_true h
    simp [ht, hact]
  · intro hact
    simp [hact]
  · intro h
    simp [h]

theorem securities_levy_rounding_and_monotonic (c1 c2 : Nat) (hLe : c1 ≤ c2) :
    calcSecuritiesLevyPerSide 24999 = 0 ∧
    calcSecuritiesLevyPerSide 25000 = 1 ∧
    calcSecuritiesLevyPerSide c1 ≤ calcSecuritiesLevyPerSide c2 := by
  refine ⟨by decide, by decide, ?_⟩
  unfold calcSecuritiesLevyPerSide securitiesRateNum securitiesRateDen
  omega

theorem claim_window_notice_vs_no_notice_exact (inp : IcfInput) :
    let r := evalIcfPure inp
    (∀ nd, inp.noticePublished = true → inp.noticeDate = some nd →
      r.deadlineBasis = .notice3mMin ∧
      r.statutoryMinDeadlineDate = some (addMonthsClamped nd noticeMinMonths) ∧
      (r.noticePeriodCompliant = some false → r.effectiveDeadlineDate = none ∧ r.claimTimelinessChecked = false)) ∧
    (∀ ad, inp.noticePublished = false → inp.awarenessDate = some ad →
      r.deadlineBasis = .noNotice6m ∧
      r.noticePeriodCompliant = none ∧
      r.effectiveDeadlineDate = some (addMonthsClamped ad noNoticeAwarenessMonths)) ∧
    (r.claimTimelinessChecked = true →
      ∃ ok, r.claimLodgedOnTime = some ok ∧ r.claimBarredAbsentSfcDiscretion = some (!ok)) := by
  dsimp [evalIcfPure]
  refine ⟨?_, ?_, ?_⟩
  · intro nd hp hnd
    cases hcd : inp.noticeClosingDate with
    | none =>
      simp [hp, hnd]
    | some cd =>
      simp only [hp, hnd, true_and]
      by_cases hle : (addMonthsClamped nd noticeMinMonths).toKey ≤ cd.toKey
      · simp [hle]
      · simp [hle]
  · intro ad hp had
    simp [hp, had]
  · intro hc
    cases hld : inp.claimLodgedDate with
    | none => simp [hld] at hc
    | some ld =>
      cases hpub : inp.noticePublished <;> cases hnd : inp.noticeDate <;> cases had : inp.awarenessDate <;>
        cases hcd : inp.noticeClosingDate <;> simp [hld, hpub, hnd, had, hcd] at hc ⊢
      all_goals (try (split at hc <;> simp_all <;> omega))
      all_goals (try (split <;> simp_all))

/-! ## CLI Registry Entry -/

private def icfLeanTheorems : List String := [
  "HKRules.Rules.SFC.IcfCompensationLevy.compensation_cap_cutoff_2020_01_01",
  "HKRules.Rules.SFC.IcfCompensationLevy.stock_connect_northbound_coverage_cutoff",
  "HKRules.Rules.SFC.IcfCompensationLevy.excluded_claimant_receives_zero",
  "HKRules.Rules.SFC.IcfCompensationLevy.payable_bounded_by_cap_and_loss",
  "HKRules.Rules.SFC.IcfCompensationLevy.loss_conservation_exact",
  "HKRules.Rules.SFC.IcfCompensationLevy.dual_asset_class_doubles_single_cap",
  "HKRules.Rules.SFC.IcfCompensationLevy.payable_monotone_in_loss",
  "HKRules.Rules.SFC.IcfCompensationLevy.levy_trigger_cutoff_and_hysteresis",
  "HKRules.Rules.SFC.IcfCompensationLevy.levy_suspension_threshold_strictly_exceeds_reinstatement",
  "HKRules.Rules.SFC.IcfCompensationLevy.levy_exemption_2005_cutoff_and_payable_zero",
  "HKRules.Rules.SFC.IcfCompensationLevy.securities_levy_rounding_and_monotonic",
  "HKRules.Rules.SFC.IcfCompensationLevy.claim_window_notice_vs_no_notice_exact"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use canonical YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  if s == "none" then .ok none else (parseIsoStrict label s).map some

private def parseOptNatStrict (label s : String) : Except String (Option Nat) :=
  if s == "none" then .ok none else (parseNatStrict label s).map some

private def jOptIso : Option YMD → String
  | none => "null"
  | some d => jStr d.toISO

private def jOptBool : Option Bool → String
  | none => "null"
  | some b => jBool b

def evalIcfCli
    (defDateStr chStr stStr secLossStr futLossStr notPubStr notDateStr notCloseStr awareStr lodgeStr
      navStr exActStr consStr stdFutStr miniFutStr stockFutStr levyDateStr : String) :
    Except String String := do
  let defDate ← parseIsoStrict "default_date" defDateStr
  let levyDateOpt ← parseOptIsoStrict "levy_assessment_date" levyDateStr
  let inp : IcfInput := {
    defaultDate := defDate
    levyAssessmentDate := levyDateOpt.getD defDate
    productChannel := ← parseChannel chStr
    claimantStatus := ← parseClaimantStatus stStr
    securitiesLossCents := ← parseNatStrict "securities_loss_cents" secLossStr
    futuresLossCents := ← parseNatStrict "futures_loss_cents" futLossStr
    noticePublished := ← parseBoolStrict "notice_published" notPubStr
    noticeDate := ← parseOptIsoStrict "notice_date" notDateStr
    noticeClosingDate := ← parseOptIsoStrict "notice_closing_date" notCloseStr
    awarenessDate := ← parseOptIsoStrict "awareness_date" awareStr
    claimLodgedDate := ← parseOptIsoStrict "claim_lodged_date" lodgeStr
    icfNavCents := ← parseOptNatStrict "icf_nav_cents" navStr
    exemptionNoticeActive := ← parseBoolStrict "exemption_notice_active" exActStr
    securitiesConsiderationCents := ← parseNatStrict "securities_consideration_cents" consStr
    standardFuturesContracts := ← parseNatStrict "standard_futures_contracts" stdFutStr
    miniFuturesContracts := ← parseNatStrict "mini_futures_contracts" miniFutStr
    stockFuturesContracts := ← parseNatStrict "stock_futures_contracts" stockFutStr
  }
  let r ← evalIcf inp
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr "sfc.cap571t.icf_compensation_levy"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("default_date", jStr r.defaultDate.toISO),
    ("levy_assessment_date", jStr r.levyAssessmentDate.toISO),
    ("compensation_regime", jStr r.compensationRegime),
    ("product_channel", jStr r.productChannel.toSlug),
    ("claimant_status", jStr r.claimantStatus.toSlug),
    ("securities_covered", jBool r.securitiesCovered),
    ("futures_covered", jBool r.futuresCovered),
    ("claim_eligible", jBool r.claimEligible),
    ("per_asset_cap_cents", jNat r.perAssetCapCents),
    ("combined_max_cap_cents", jNat r.combinedMaxCapCents),
    ("securities_payable_cents", jNat r.securitiesPayableCents),
    ("futures_payable_cents", jNat r.futuresPayableCents),
    ("total_payable_cents", jNat r.totalPayableCents),
    ("securities_excess_loss_cents", jNat r.securitiesExcessLossCents),
    ("futures_excess_loss_cents", jNat r.futuresExcessLossCents),
    ("total_excess_loss_cents", jNat r.totalExcessLossCents),
    ("deadline_basis", jStr r.deadlineBasis.toSlug),
    ("statutory_min_deadline_date", jOptIso r.statutoryMinDeadlineDate),
    ("effective_deadline_date", jOptIso r.effectiveDeadlineDate),
    ("notice_period_compliant", jOptBool r.noticePeriodCompliant),
    ("claim_timeliness_checked", jBool r.claimTimelinessChecked),
    ("claim_lodged_on_time", jOptBool r.claimLodgedOnTime),
    ("claim_barred_absent_sfc_discretion", jOptBool r.claimBarredAbsentSfcDiscretion),
    ("levy_regime", jStr r.levyRegime),
    ("levy_suspension_threshold_cents", jNat r.levySuspensionThresholdCents),
    ("levy_reinstatement_threshold_cents", jNat r.levyReinstatementThresholdCents),
    ("s25_exemption_min_lead_months", jNat r.s25ExemptionMinLeadMonths),
    ("s26_termination_min_lead_months", jNat r.s26TerminationMinLeadMonths),
    ("levy_nav_checked", jBool r.levyNavChecked),
    ("levy_trigger_action", jStr r.levyTriggerAction.toSlug),
    ("levy_exemption_2005_in_force", jBool r.levyExemption2005InForce),
    ("effective_levy_suspended", jBool r.effectiveLevySuspended),
    ("statutory_securities_levy_per_side_cents", jNat r.statutorySecuritiesLevyPerSideCents),
    ("statutory_futures_levy_per_side_cents", jNat r.statutoryFuturesLevyPerSideCents),
    ("statutory_total_levy_per_side_cents", jNat r.statutoryTotalLevyPerSideCents),
    ("payable_total_levy_per_side_cents", jNat r.payableTotalLevyPerSideCents),
    ("lean_theorems", jArr (icfLeanTheorems.map jStr))
  ]

private def runIcfCli (args : List String) : IO UInt32 := do
  match args with
  | [defDateStr, chStr, stStr, secLossStr, futLossStr, notPubStr, notDateStr, notCloseStr,
      awareStr, lodgeStr, navStr, exActStr, consStr, stdFutStr, miniFutStr, stockFutStr, levyDateStr] =>
    match evalIcfCli defDateStr chStr stStr secLossStr futLossStr notPubStr notDateStr notCloseStr
        awareStr lodgeStr navStr exActStr consStr stdFutStr miniFutStr stockFutStr levyDateStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap571t-icf <default_date> <channel> <claimant_status> <sec_loss> <fut_loss> <notice_pub> <notice_date|none> <notice_close|none> <aware_date|none> <lodge_date|none> <icf_nav> <exemption_active> <sec_consideration> <std_fut> <mini_fut> <stock_fut> <levy_assessment_date|none>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap571t-icf", runIcfCli)
]

end HKRules.Rules.SFC.IcfCompensationLevy
