/-
  HKRules.Rules.SFC.TakeoversR26
  Clean-room formalization of the HK SFC Code on Takeovers and Mergers Rule 26.1
  mandatory general offer (MGO) evaluator, mirroring `hk_sfc_takeovers_r26_eval` in
  `hk_rules_mcp/rules/sfc_takeovers_r26.py`:
  - Effective-date routing: >= 2001-10-19 (30% trigger / 2% trailing 12m creeper) vs.
    < 2001-10-19 (35% trigger / 5% trailing 12m creeper), with > 50% unconditional control
  - Exact integer cross-multiplication (zero floating-point arithmetic)
  - Note 11 trailing 12-month lowest-holding disposal resets clamped to `min_band_shares`
  - Note 1 whitewash waiver dispensation invariance on `raw_mgo_triggered`
  - Exactness of `max_additional_shares_without_mgo` across below-threshold and creeper bands
  - Concert-party member list aggregation equivalence

  Every exported theorem is stated about `evalTakeoversR26`, the function the
  `hk-rules sfc-takeovers-r26` CLI calls.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.SFC.TakeoversR26

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

/-- Effective cutoff separating pre-2001 (35%/5%) and current (30%/2%) Rule 26.1 regimes. -/
def cutoffDate : YMD := { year := 2001, month := 10, day := 19 }

/-- Input guards matching the Python tool (`MAX_SHARES`, `MAX_CONCERT_PARTY_MEMBERS`). -/
def maxShares : Nat := 1000000000000000
def maxConcertPartyMembers : Nat := 50

def pctScale : Nat := 100
def bpsScale : Nat := 10000
def unconditionalControlGtPct : Nat := 50

/-! ## Types -/

inductive ScheduleRegime where
  | current
  | pre2001
  deriving Repr, DecidableEq

def ScheduleRegime.toSlug : ScheduleRegime → String
  | .current => "2001-10-19_current"
  | .pre2001 => "pre_2001-10-19"

def triggerPct : ScheduleRegime → Nat
  | .current => 30
  | .pre2001 => 35

def creeperPct : ScheduleRegime → Nat
  | .current => 2
  | .pre2001 => 5

def regimeForDate (d : YMD) : ScheduleRegime :=
  if cutoffDate.toKey ≤ d.toKey then .current else .pre2001

inductive PreBand where
  | belowTriggerThreshold
  | creeperBand30To50
  | creeperBand35To50
  | over50PctControl
  deriving Repr, DecidableEq

def PreBand.toSlug : PreBand → String
  | .belowTriggerThreshold => "below_trigger_threshold"
  | .creeperBand30To50 => "creeper_band_30_to_50pct"
  | .creeperBand35To50 => "creeper_band_35_to_50pct"
  | .over50PctControl => "over_50pct_unconditional_control"

def creeperBandOf : ScheduleRegime → PreBand
  | .current => .creeperBand30To50
  | .pre2001 => .creeperBand35To50

def creeperLimbOf : ScheduleRegime → String
  | .current => "rule_26_1_cd_2pct_12m_creeper"
  | .pre2001 => "rule_26_1_cd_5pct_12m_creeper"

/-- Ceiling share count for entering the creeper band: `ceil(triggerPct * total / 100)`. -/
def minBandShares (regime : ScheduleRegime) (totalShares : Nat) : Nat :=
  (triggerPct regime * totalShares + (pctScale - 1)) / pctScale

/-- Every input of `hk_sfc_takeovers_r26_eval`. -/
structure TakeoversR26Input where
  transactionDate : YMD
  totalVotingShares : Nat
  preTxAcquirerVotingShares : Nat
  preTxConcertPartiesVotingShares : Nat := 0
  concertPartyMemberShares : List Nat := []
  acquiredVotingShares : Nat
  acquirerAcquiredVotingShares : Option Nat := none
  trailing12mLowest : Option Nat := none
  whitewashWaiverGranted : Bool := false
  deriving Repr, DecidableEq

def TakeoversR26Input.preCollective (inp : TakeoversR26Input) : Nat :=
  inp.preTxAcquirerVotingShares + (inp.preTxConcertPartiesVotingShares + inp.concertPartyMemberShares.sum)

def TakeoversR26Input.postCollective (inp : TakeoversR26Input) : Nat :=
  inp.preCollective + inp.acquiredVotingShares

def TakeoversR26Input.effectiveLow12 (inp : TakeoversR26Input) : Nat :=
  inp.trailing12mLowest.getD inp.preCollective

def TakeoversR26Input.effectiveAcquirerAcquired (inp : TakeoversR26Input) : Nat :=
  inp.acquirerAcquiredVotingShares.getD inp.acquiredVotingShares

/-- Calculated fields of the `hk_sfc_takeovers_r26_eval` receipt. -/
structure TakeoversR26Result where
  transactionDate : YMD
  scheduleRegime : ScheduleRegime
  preBand : PreBand
  totalVotingShares : Nat
  preCollectiveVotingShares : Nat
  postCollectiveVotingShares : Nat
  preCollectiveBps : Nat
  postCollectiveBps : Nat
  effectiveCreeperBaseShares : Nat
  creeperIncreaseShares : Nat
  note11DisposalResetActive : Bool
  rawMgoTriggered : Bool
  whitewashWaiverGranted : Bool
  mandatoryOfferRequired : Bool
  triggerLimb : String
  postTxOver50PctUnconditional : Bool
  acquirerIndividuallyCrossedTrigger : Bool
  maxAdditionalSharesWithoutMgo : Nat
  deriving Repr, DecidableEq

/-! ## Validation & Evaluator -/

def TakeoversR26Input.firstError (inp : TakeoversR26Input) : Option String :=
  if inp.totalVotingShares = 0 ∨ maxShares < inp.totalVotingShares then
    some s!"Field 'total_voting_shares' out of range (1..{maxShares})."
  else if maxShares < inp.preTxAcquirerVotingShares then
    some s!"Field 'pre_tx_acquirer_voting_shares' out of range (0..{maxShares})."
  else if maxShares < inp.preTxConcertPartiesVotingShares then
    some s!"Field 'pre_tx_concert_parties_voting_shares' out of range (0..{maxShares})."
  else if maxConcertPartyMembers < inp.concertPartyMemberShares.length then
    some s!"Field 'concert_party_member_shares' exceeds maxItems ({maxConcertPartyMembers})."
  else if inp.concertPartyMemberShares.any (fun m => decide (maxShares < m)) then
    some s!"Field 'concert_party_member_shares' contains value out of range (0..{maxShares})."
  else if maxShares < inp.acquiredVotingShares then
    some s!"Field 'acquired_voting_shares' out of range (0..{maxShares})."
  else if inp.acquirerAcquiredVotingShares.any (fun a => decide (inp.acquiredVotingShares < a)) then
    some s!"Field 'acquirer_acquired_voting_shares' out of range (0..{inp.acquiredVotingShares})."
  else if inp.totalVotingShares < inp.preCollective then
    some "pre_collective_voting_shares cannot exceed total_voting_shares."
  else if inp.totalVotingShares < inp.postCollective then
    some "post_collective_voting_shares cannot exceed total_voting_shares."
  else if inp.trailing12mLowest.any (fun l => decide (maxShares < l)) then
    some s!"Field 'trailing_12m_lowest_collective_voting_shares' out of range (0..{maxShares})."
  else if inp.trailing12mLowest.any (fun l => decide (inp.preCollective < l)) then
    some "trailing_12m_lowest_collective_voting_shares cannot exceed pre_collective_voting_shares."
  else
    none

def TakeoversR26Input.receipt (inp : TakeoversR26Input) : TakeoversR26Result :=
  let regime := regimeForDate inp.transactionDate
  let trig := triggerPct regime
  let creep := creeperPct regime
  let ctrl := unconditionalControlGtPct
  let total := inp.totalVotingShares
  let pre := inp.preCollective
  let post := inp.postCollective
  let low12 := inp.effectiveLow12
  let acq := inp.acquiredVotingShares
  let preAcq := inp.preTxAcquirerVotingShares
  let acqInd := inp.effectiveAcquirerAcquired
  let (preBand, base, resetActive, rawTrig, limb, maxAdd) :=
    if pre * pctScale < trig * total then
      let triggered := decide (0 < acq) && decide (trig * total ≤ post * pctScale)
      let limbStr := if triggered then "rule_26_1_ab_threshold_crossing" else "none_below_threshold"
      let maxA := ((trig * total - 1) / pctScale) - pre
      (.belowTriggerThreshold, low12, decide (low12 < pre), triggered, limbStr, maxA)
    else if pre * pctScale ≤ ctrl * total then
      let b := max low12 (minBandShares regime total)
      let triggered := decide (0 < acq) && decide (creep * total < (post - b) * pctScale)
      let limbStr := if triggered then creeperLimbOf regime else "none_within_creeper_allowance"
      let maxPost := min total (b + (creep * total) / pctScale)
      let maxA := maxPost - pre
      (creeperBandOf regime, b, decide (b < pre), triggered, limbStr, maxA)
    else
      (.over50PctControl, low12, false, false, "none_over_50pct_control", total - pre)
  let indCrossed :=
    decide (preAcq * pctScale < trig * total) && decide (trig * total ≤ (preAcq + acqInd) * pctScale)
  {
    transactionDate := inp.transactionDate
    scheduleRegime := regime
    preBand := preBand
    totalVotingShares := total
    preCollectiveVotingShares := pre
    postCollectiveVotingShares := post
    preCollectiveBps := (pre * bpsScale) / total
    postCollectiveBps := (post * bpsScale) / total
    effectiveCreeperBaseShares := base
    creeperIncreaseShares := post - base
    note11DisposalResetActive := resetActive
    rawMgoTriggered := rawTrig
    whitewashWaiverGranted := inp.whitewashWaiverGranted
    mandatoryOfferRequired := rawTrig && !inp.whitewashWaiverGranted
    triggerLimb := limb
    postTxOver50PctUnconditional := decide (ctrl * total < post * pctScale)
    acquirerIndividuallyCrossedTrigger := indCrossed
    maxAdditionalSharesWithoutMgo := maxAdd
  }

/-- `hk_sfc_takeovers_r26_eval`: the first failed check, or the receipt. Called by the CLI. -/
def evalTakeoversR26 (inp : TakeoversR26Input) : Except String TakeoversR26Result :=
  match inp.firstError with
  | some msg => .error msg
  | none => .ok inp.receipt

/-! ## Helper Lemmas -/

private theorem eval_ok_iff (inp : TakeoversR26Input) (r : TakeoversR26Result) :
    evalTakeoversR26 inp = .ok r ↔ inp.firstError = none ∧ inp.receipt = r := by
  unfold evalTakeoversR26
  cases inp.firstError <;> simp

private theorem check_passes {α : Type} {c : Prop} [Decidable c] {a : α} {rest : Option α} :
    (if c then some a else rest) = none ↔ ¬c ∧ rest = none := by
  by_cases h : c <;> simp [h]

private theorem accepted_bounds (inp : TakeoversR26Input) (h : inp.firstError = none) :
    1 ≤ inp.totalVotingShares ∧
      inp.totalVotingShares ≤ maxShares ∧
      inp.preCollective ≤ inp.totalVotingShares ∧
      inp.postCollective ≤ inp.totalVotingShares ∧
      inp.effectiveLow12 ≤ inp.preCollective := by
  unfold TakeoversR26Input.firstError at h
  simp only [check_passes, not_or] at h
  obtain ⟨⟨hPos, hMax⟩, -, -, -, -, -, -, hPre, hPost, -, hLow⟩ := h
  refine ⟨by omega, by omega, by omega, by omega, ?_⟩
  unfold TakeoversR26Input.effectiveLow12
  cases hT : inp.trailing12mLowest with
  | none => exact Nat.le_refl _
  | some l =>
    simp only [hT, Option.any_some, decide_eq_true_eq] at hLow
    exact Nat.le_of_not_lt hLow.1

private theorem minBandShares_le_of_ge_trigger (regime : ScheduleRegime) (pre total : Nat)
    (h : triggerPct regime * total ≤ pre * 100) :
    minBandShares regime total ≤ pre := by
  unfold minBandShares pctScale
  cases regime <;> simp [triggerPct] at h ⊢ <;> omega

private theorem creeper_headroom_lt_total (regime : ScheduleRegime) (base pre total : Nat)
    (hTotal : 1 ≤ total) (hBase : base ≤ pre) (hBand : pre * 100 ≤ 50 * total) :
    base + (creeperPct regime * total) / 100 < total := by
  cases regime <;> simp [creeperPct] <;> omega

/-- Branch characterization: strictly below trigger threshold. -/
private theorem receipt_below (inp : TakeoversR26Input)
    (hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares) :
    let regime := regimeForDate inp.transactionDate
    let trig := triggerPct regime
    let triggered := decide (0 < inp.acquiredVotingShares) && decide (trig * inp.totalVotingShares ≤ inp.postCollective * 100)
    inp.receipt = {
      transactionDate := inp.transactionDate
      scheduleRegime := regime
      preBand := .belowTriggerThreshold
      totalVotingShares := inp.totalVotingShares
      preCollectiveVotingShares := inp.preCollective
      postCollectiveVotingShares := inp.postCollective
      preCollectiveBps := (inp.preCollective * bpsScale) / inp.totalVotingShares
      postCollectiveBps := (inp.postCollective * bpsScale) / inp.totalVotingShares
      effectiveCreeperBaseShares := inp.effectiveLow12
      creeperIncreaseShares := inp.postCollective - inp.effectiveLow12
      note11DisposalResetActive := decide (inp.effectiveLow12 < inp.preCollective)
      rawMgoTriggered := triggered
      whitewashWaiverGranted := inp.whitewashWaiverGranted
      mandatoryOfferRequired := triggered && !inp.whitewashWaiverGranted
      triggerLimb := if triggered then "rule_26_1_ab_threshold_crossing" else "none_below_threshold"
      postTxOver50PctUnconditional := decide (50 * inp.totalVotingShares < inp.postCollective * 100)
      acquirerIndividuallyCrossedTrigger :=
        decide (inp.preTxAcquirerVotingShares * 100 < trig * inp.totalVotingShares) &&
          decide (trig * inp.totalVotingShares ≤ (inp.preTxAcquirerVotingShares + inp.effectiveAcquirerAcquired) * 100)
      maxAdditionalSharesWithoutMgo := ((trig * inp.totalVotingShares - 1) / 100) - inp.preCollective
    } := by
  unfold TakeoversR26Input.receipt
  simp only [pctScale, unconditionalControlGtPct, hB, ite_true]
  by_cases hA : 0 < inp.acquiredVotingShares <;>
    by_cases hT : triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares ≤ inp.postCollective * 100 <;>
    simp [hA, hT] <;> exact ⟨rfl, rfl⟩

/-- Branch characterization: inside `[trigger, 50%]` creeper band. -/
private theorem receipt_creeper (inp : TakeoversR26Input)
    (hNB : ¬ inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares)
    (hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares) :
    let regime := regimeForDate inp.transactionDate
    let trig := triggerPct regime
    let creep := creeperPct regime
    let base := max inp.effectiveLow12 (minBandShares regime inp.totalVotingShares)
    let triggered := decide (0 < inp.acquiredVotingShares) && decide (creep * inp.totalVotingShares < (inp.postCollective - base) * 100)
    inp.receipt = {
      transactionDate := inp.transactionDate
      scheduleRegime := regime
      preBand := creeperBandOf regime
      totalVotingShares := inp.totalVotingShares
      preCollectiveVotingShares := inp.preCollective
      postCollectiveVotingShares := inp.postCollective
      preCollectiveBps := (inp.preCollective * bpsScale) / inp.totalVotingShares
      postCollectiveBps := (inp.postCollective * bpsScale) / inp.totalVotingShares
      effectiveCreeperBaseShares := base
      creeperIncreaseShares := inp.postCollective - base
      note11DisposalResetActive := decide (base < inp.preCollective)
      rawMgoTriggered := triggered
      whitewashWaiverGranted := inp.whitewashWaiverGranted
      mandatoryOfferRequired := triggered && !inp.whitewashWaiverGranted
      triggerLimb := if triggered then creeperLimbOf regime else "none_within_creeper_allowance"
      postTxOver50PctUnconditional := decide (50 * inp.totalVotingShares < inp.postCollective * 100)
      acquirerIndividuallyCrossedTrigger :=
        decide (inp.preTxAcquirerVotingShares * 100 < trig * inp.totalVotingShares) &&
          decide (trig * inp.totalVotingShares ≤ (inp.preTxAcquirerVotingShares + inp.effectiveAcquirerAcquired) * 100)
      maxAdditionalSharesWithoutMgo := min inp.totalVotingShares (base + (creep * inp.totalVotingShares) / 100) - inp.preCollective
    } := by
  unfold TakeoversR26Input.receipt
  simp only [pctScale, unconditionalControlGtPct, hNB, ite_false, hC, ite_true]
  by_cases hA : 0 < inp.acquiredVotingShares <;>
    by_cases hT : creeperPct (regimeForDate inp.transactionDate) * inp.totalVotingShares <
      (inp.postCollective - max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares)) * 100 <;>
    simp [hA, hT] <;> exact ⟨rfl, rfl⟩

/-- Branch characterization: strictly above 50% unconditional control. -/
private theorem receipt_over50 (inp : TakeoversR26Input)
    (hO : 50 * inp.totalVotingShares < inp.preCollective * 100) :
    let regime := regimeForDate inp.transactionDate
    let trig := triggerPct regime
    inp.receipt = {
      transactionDate := inp.transactionDate
      scheduleRegime := regime
      preBand := .over50PctControl
      totalVotingShares := inp.totalVotingShares
      preCollectiveVotingShares := inp.preCollective
      postCollectiveVotingShares := inp.postCollective
      preCollectiveBps := (inp.preCollective * bpsScale) / inp.totalVotingShares
      postCollectiveBps := (inp.postCollective * bpsScale) / inp.totalVotingShares
      effectiveCreeperBaseShares := inp.effectiveLow12
      creeperIncreaseShares := inp.postCollective - inp.effectiveLow12
      note11DisposalResetActive := false
      rawMgoTriggered := false
      whitewashWaiverGranted := inp.whitewashWaiverGranted
      mandatoryOfferRequired := false
      triggerLimb := "none_over_50pct_control"
      postTxOver50PctUnconditional := decide (50 * inp.totalVotingShares < inp.postCollective * 100)
      acquirerIndividuallyCrossedTrigger :=
        decide (inp.preTxAcquirerVotingShares * 100 < trig * inp.totalVotingShares) &&
          decide (trig * inp.totalVotingShares ≤ (inp.preTxAcquirerVotingShares + inp.effectiveAcquirerAcquired) * 100)
      maxAdditionalSharesWithoutMgo := inp.totalVotingShares - inp.preCollective
    } := by
  have hTrigLe : triggerPct (regimeForDate inp.transactionDate) ≤ 50 := by
    cases regimeForDate inp.transactionDate <;> simp [triggerPct]
  have hMulLe := Nat.mul_le_mul_right inp.totalVotingShares hTrigLe
  have hNB : ¬ inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares := by
    omega
  have hNC : ¬ inp.preCollective * 100 ≤ 50 * inp.totalVotingShares := by omega
  unfold TakeoversR26Input.receipt
  simp [pctScale, unconditionalControlGtPct, hNB, hNC]
  exact ⟨rfl, rfl⟩

private theorem receipt_schedule_regime (inp : TakeoversR26Input) :
    inp.receipt.scheduleRegime = regimeForDate inp.transactionDate := by
  by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
  · rw [receipt_below inp hB]
  · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
    · rw [receipt_creeper inp hB hC]
    · rw [receipt_over50 inp (by omega)]

private theorem receipt_pre_post (inp : TakeoversR26Input) :
    inp.receipt.preCollectiveVotingShares = inp.preCollective ∧
      inp.receipt.postCollectiveVotingShares = inp.postCollective := by
  by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
  · rw [receipt_below inp hB]; exact ⟨rfl, rfl⟩
  · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
    · rw [receipt_creeper inp hB hC]; exact ⟨rfl, rfl⟩
    · rw [receipt_over50 inp (by omega)]; exact ⟨rfl, rfl⟩

private theorem creeper_band_ne_below (reg : ScheduleRegime) :
    creeperBandOf reg ≠ .belowTriggerThreshold := by
  cases reg <;> decide

private theorem creeper_band_ne_over50 (reg : ScheduleRegime) :
    creeperBandOf reg ≠ .over50PctControl := by
  cases reg <;> decide

/-! ## Theorems -/

/-- Effective-date routing at 2001-10-19 selects the 30%/2% regime on or after the cutoff
    and the historical 35%/5% regime strictly before it. -/
theorem regime_routing_cutoff_2001_10_19
    (inp : TakeoversR26Input) (r : TakeoversR26Result) (h : evalTakeoversR26 inp = .ok r) :
    (r.scheduleRegime = .current ↔ cutoffDate.toKey ≤ inp.transactionDate.toKey) ∧
      (r.scheduleRegime = .current → triggerPct r.scheduleRegime = 30 ∧ creeperPct r.scheduleRegime = 2) ∧
      (r.scheduleRegime = .pre2001 → triggerPct r.scheduleRegime = 35 ∧ creeperPct r.scheduleRegime = 5) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  refine ⟨?_, fun hC => by simp [hC, triggerPct, creeperPct], fun hP => by simp [hP, triggerPct, creeperPct]⟩
  rw [receipt_schedule_regime]
  unfold regimeForDate
  by_cases hD : cutoffDate.toKey ≤ inp.transactionDate.toKey <;> simp [hD]

/-- Below the trigger threshold (30% current / 35% pre-2001), Rule 26.1(a)-(b) triggers
    an MGO exactly when at least 1 share is acquired and post-transaction holdings reach
    or exceed the trigger threshold. -/
theorem below_threshold_mgo_iff_crosses_trigger
    (inp : TakeoversR26Input) (r : TakeoversR26Result) (h : evalTakeoversR26 inp = .ok r)
    (hBelow : r.preBand = .belowTriggerThreshold) :
    (r.rawMgoTriggered = true ↔
        0 < inp.acquiredVotingShares ∧
          triggerPct r.scheduleRegime * inp.totalVotingShares ≤ r.postCollectiveVotingShares * 100) ∧
      (r.rawMgoTriggered = true → r.triggerLimb = "rule_26_1_ab_threshold_crossing") ∧
      (r.rawMgoTriggered = false → r.triggerLimb = "none_below_threshold") := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
  · rw [receipt_below inp hB]
    dsimp only
    by_cases hT : 0 < inp.acquiredVotingShares ∧
        triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares ≤ inp.postCollective * 100
    · simp [hT]
    · simp only [Bool.and_eq_true, Bool.and_eq_false_iff, decide_eq_true_eq, decide_eq_false_iff_not]
      refine ⟨by simp, fun ht => absurd ht hT, fun _ => ?_⟩
      simp [hT]
  · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
    · rw [receipt_creeper inp hB hC] at hBelow
      dsimp only at hBelow
      exact absurd hBelow (creeper_band_ne_below (regimeForDate inp.transactionDate))
    · rw [receipt_over50 inp (by omega)] at hBelow
      cases hBelow

/-- The creeper band is closed at exact 50.00% (`pre * 100 ≤ 50 * total`), uses
    `max(trailing_12m_lowest, minBandShares)` as the creeper base, and triggers when
    at least 1 share is acquired and post-transaction holdings exceed base by strictly
    more than 2% (current) or 5% (pre-2001). -/
theorem creeper_band_includes_exact_50pct_and_checks_trailing_low
    (inp : TakeoversR26Input) (r : TakeoversR26Result) (h : evalTakeoversR26 inp = .ok r)
    (hLow : triggerPct r.scheduleRegime * inp.totalVotingShares ≤ r.preCollectiveVotingShares * 100)
    (hHigh : r.preCollectiveVotingShares * 100 ≤ 50 * inp.totalVotingShares) :
    r.preBand = creeperBandOf r.scheduleRegime ∧
      r.effectiveCreeperBaseShares =
        max inp.effectiveLow12 (minBandShares r.scheduleRegime inp.totalVotingShares) ∧
      (r.rawMgoTriggered = true ↔
        0 < inp.acquiredVotingShares ∧
          creeperPct r.scheduleRegime * inp.totalVotingShares <
            (r.postCollectiveVotingShares - r.effectiveCreeperBaseShares) * 100) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  rw [receipt_schedule_regime] at hLow ⊢
  rw [(receipt_pre_post inp).1] at hLow hHigh
  have hNB : ¬ inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares := by
    omega
  rw [receipt_creeper inp hNB hHigh]
  simp only [Bool.and_eq_true, decide_eq_true_eq, and_self]

/-- Strictly above 50% collective voting shares (`50 * total < pre * 100`), no MGO can
    be triggered, Note 11 disposal reset is inactive, and all remaining shares may be acquired. -/
theorem over_50pct_unconditional_control_never_triggers
    (inp : TakeoversR26Input) (r : TakeoversR26Result) (h : evalTakeoversR26 inp = .ok r)
    (hOver : 50 * inp.totalVotingShares < r.preCollectiveVotingShares * 100) :
    r.preBand = .over50PctControl ∧
      r.rawMgoTriggered = false ∧
      r.mandatoryOfferRequired = false ∧
      r.note11DisposalResetActive = false ∧
      r.postTxOver50PctUnconditional = true ∧
      r.triggerLimb = "none_over_50pct_control" ∧
      r.maxAdditionalSharesWithoutMgo = inp.totalVotingShares - r.preCollectiveVotingShares := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  rw [(receipt_pre_post inp).1] at hOver
  rw [receipt_over50 inp hOver]
  have hPostOver : 50 * inp.totalVotingShares < inp.postCollective * 100 := by
    unfold TakeoversR26Input.postCollective
    omega
  simp [hPostOver]

/-- In the creeper band, the effective Note 11 creeper base is clamped between
    `minBandShares` (30% / 35% ceiling) and `preCollective`, and `note_11_disposal_reset_active`
    holds exactly when the effective base lies strictly below `preCollective`. -/
theorem note_11_disposal_reset_soundness_and_clamping
    (inp : TakeoversR26Input) (r : TakeoversR26Result) (h : evalTakeoversR26 inp = .ok r)
    (hBand : r.preBand = creeperBandOf r.scheduleRegime) :
    minBandShares r.scheduleRegime inp.totalVotingShares ≤ r.effectiveCreeperBaseShares ∧
      r.effectiveCreeperBaseShares ≤ r.preCollectiveVotingShares ∧
      (r.note11DisposalResetActive = true ↔ r.effectiveCreeperBaseShares < r.preCollectiveVotingShares) := by
  obtain ⟨hOk, rfl⟩ := (eval_ok_iff inp r).mp h
  obtain ⟨-, -, -, -, hLowLePre⟩ := accepted_bounds inp hOk
  by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
  · rw [receipt_below inp hB] at hBand
    dsimp only at hBand
    exact absurd hBand.symm (creeper_band_ne_below (regimeForDate inp.transactionDate))
  · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
    · rw [receipt_creeper inp hB hC]
      dsimp only
      have hMinLe := minBandShares_le_of_ge_trigger (regimeForDate inp.transactionDate)
        inp.preCollective inp.totalVotingShares (by omega)
      exact ⟨Nat.le_max_right _ _, Nat.max_le.mpr ⟨hLowLePre, hMinLe⟩, Iff.of_eq decide_eq_true_eq⟩
    · rw [receipt_over50 inp (by omega)] at hBand
      dsimp only at hBand
      exact absurd hBand.symm (creeper_band_ne_over50 (regimeForDate inp.transactionDate))

/-- Lowering the trailing 12-month lowest holding (a deeper Note 11 disposal) never
    clears a creeper-band MGO trigger. -/
theorem note_11_lower_trailing_low_monotonic_trigger
    (inp : TakeoversR26Input) (lowA lowB : Option Nat) (rA rB : TakeoversR26Result)
    (hA : evalTakeoversR26 { inp with trailing12mLowest := lowA } = .ok rA)
    (hB : evalTakeoversR26 { inp with trailing12mLowest := lowB } = .ok rB)
    (hLe : ({ inp with trailing12mLowest := lowA } : TakeoversR26Input).effectiveLow12 ≤
      ({ inp with trailing12mLowest := lowB } : TakeoversR26Input).effectiveLow12)
    (hTrigB : rB.rawMgoTriggered = true) :
    rA.rawMgoTriggered = true := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ rA).mp hA
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ rB).mp hB
  let inpA : TakeoversR26Input := { inp with trailing12mLowest := lowA }
  let inpB : TakeoversR26Input := { inp with trailing12mLowest := lowB }
  by_cases hBelow : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
  · have hBA : inpA.preCollective * 100 < triggerPct (regimeForDate inpA.transactionDate) * inpA.totalVotingShares := hBelow
    have hBB : inpB.preCollective * 100 < triggerPct (regimeForDate inpB.transactionDate) * inpB.totalVotingShares := hBelow
    rw [receipt_below inpB hBB] at hTrigB
    rw [receipt_below inpA hBA]
    exact hTrigB
  · by_cases hBand : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
    · have hNBA : ¬ inpA.preCollective * 100 < triggerPct (regimeForDate inpA.transactionDate) * inpA.totalVotingShares := hBelow
      have hNBB : ¬ inpB.preCollective * 100 < triggerPct (regimeForDate inpB.transactionDate) * inpB.totalVotingShares := hBelow
      have hCA : inpA.preCollective * 100 ≤ 50 * inpA.totalVotingShares := hBand
      have hCB : inpB.preCollective * 100 ≤ 50 * inpB.totalVotingShares := hBand
      rw [receipt_creeper inpB hNBB hCB] at hTrigB
      rw [receipt_creeper inpA hNBA hCA]
      simp only [Bool.and_eq_true, decide_eq_true_eq] at hTrigB ⊢
      refine ⟨hTrigB.1, ?_⟩
      change inpA.effectiveLow12 ≤ inpB.effectiveLow12 at hLe
      have hBaseLe :
          max inpA.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) ≤
          max inpB.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) := by
        omega
      have hSubLe :
          inp.postCollective - max inpB.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) ≤
          inp.postCollective - max inpA.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) := by
        omega
      have hMulLe :
          (inp.postCollective - max inpB.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares)) * 100 ≤
          (inp.postCollective - max inpA.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares)) * 100 := by
        omega
      exact Nat.lt_of_lt_of_le hTrigB.2 hMulLe
    · have hOB : 50 * inpB.totalVotingShares < inpB.preCollective * 100 := by
        change 50 * inp.totalVotingShares < inp.preCollective * 100
        omega
      rw [receipt_over50 inpB hOB] at hTrigB
      cases hTrigB

/-- Rule 26 Waiver Note 1 whitewash dispensation leaves `raw_mgo_triggered`, band, limb,
    creeper base, and share headroom unchanged, and sets
    `mandatory_offer_required = raw_mgo_triggered && !whitewash_waiver_granted`. -/
theorem whitewash_waiver_invariance_on_raw_mgo
    (inp : TakeoversR26Input) (w : Bool) (r : TakeoversR26Result)
    (h : evalTakeoversR26 inp = .ok r) :
    ∃ rW, evalTakeoversR26 { inp with whitewashWaiverGranted := w } = .ok rW ∧
      rW.rawMgoTriggered = r.rawMgoTriggered ∧
      rW.triggerLimb = r.triggerLimb ∧
      rW.preBand = r.preBand ∧
      rW.effectiveCreeperBaseShares = r.effectiveCreeperBaseShares ∧
      rW.maxAdditionalSharesWithoutMgo = r.maxAdditionalSharesWithoutMgo ∧
      rW.whitewashWaiverGranted = w ∧
      rW.mandatoryOfferRequired = (r.rawMgoTriggered && !w) := by
  obtain ⟨hOk, rfl⟩ := (eval_ok_iff inp r).mp h
  let inpW : TakeoversR26Input := { inp with whitewashWaiverGranted := w }
  have hOkW : inpW.firstError = none := hOk
  refine ⟨inpW.receipt, (eval_ok_iff inpW inpW.receipt).mpr ⟨hOkW, rfl⟩, ?_⟩
  by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
  · rw [receipt_below inpW hB, receipt_below inp hB]
    exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩
  · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
    · rw [receipt_creeper inpW hB hC, receipt_creeper inp hB hC]
      exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩
    · have hO : 50 * inp.totalVotingShares < inp.preCollective * 100 := by omega
      rw [receipt_over50 inpW hO, receipt_over50 inp hO]
      exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, by simp⟩

/-- Exactness of `max_additional_shares_without_mgo`: acquiring `d ≤ max` shares never
    triggers an MGO, and outside the > 50% unconditional-control regime, acquiring any
    valid `d > max` (in particular `max + 1`) always triggers an MGO. -/
theorem max_additional_shares_exact_without_mgo
    (inp : TakeoversR26Input) (r : TakeoversR26Result) (h : evalTakeoversR26 inp = .ok r)
    (d : Nat) (hValidD : d ≤ maxShares) (hFit : r.preCollectiveVotingShares + d ≤ inp.totalVotingShares) :
    ∃ r', evalTakeoversR26 { inp with acquiredVotingShares := d, acquirerAcquiredVotingShares := none } = .ok r' ∧
      (d ≤ r.maxAdditionalSharesWithoutMgo → r'.rawMgoTriggered = false) ∧
      (r.preBand ≠ .over50PctControl → r.maxAdditionalSharesWithoutMgo < d → r'.rawMgoTriggered = true) := by
  obtain ⟨hOk, rfl⟩ := (eval_ok_iff inp r).mp h
  obtain ⟨hTotalPos, -, -, -, hLowLePre⟩ := accepted_bounds inp hOk
  rw [(receipt_pre_post inp).1] at hFit
  let inp' : TakeoversR26Input := { inp with acquiredVotingShares := d, acquirerAcquiredVotingShares := none }
  have hOk' : inp'.firstError = none := by
    unfold TakeoversR26Input.firstError at hOk ⊢
    simp only [check_passes, not_or] at hOk ⊢
    obtain ⟨h1, h2, h3, h4, h5, -, -, h8, -, h10, h11⟩ := hOk
    refine ⟨h1, h2, h3, h4, h5, by dsimp [inp']; omega, by simp [inp'], h8, ?_, h10, h11⟩
    change ¬ inp.totalVotingShares < inp.preCollective + d
    omega
  refine ⟨inp'.receipt, (eval_ok_iff inp' inp'.receipt).mpr ⟨hOk', rfl⟩, ?_, ?_⟩
  · intro hLe
    have hPreEq : inp'.preCollective = inp.preCollective := rfl
    have hPostEq : inp'.postCollective = inp.preCollective + d := rfl
    have hLowEq : inp'.effectiveLow12 = inp.effectiveLow12 := rfl
    by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
    · rw [receipt_below inp hB] at hLe
      rw [receipt_below inp' hB]
      change (decide (0 < d) && decide (triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares ≤ (inp.preCollective + d) * 100)) = false
      change d ≤ (triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares - 1) / 100 - inp.preCollective at hLe
      simp only [Bool.and_eq_false_iff, decide_eq_false_iff_not]
      by_cases hZero : d = 0
      · left; exact Nat.not_lt.mpr (by rw [hZero]; exact Nat.le_refl 0)
      · right
        generalize regimeForDate inp.transactionDate = reg at hB hLe ⊢
        cases reg <;> simp [triggerPct] at hB hLe ⊢ <;> omega
    · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
      · rw [receipt_creeper inp hB hC] at hLe
        rw [receipt_creeper inp' hB hC]
        change (decide (0 < d) && decide (creeperPct (regimeForDate inp.transactionDate) * inp.totalVotingShares < (inp.preCollective + d - max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares)) * 100)) = false
        change d ≤ min inp.totalVotingShares (max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) + creeperPct (regimeForDate inp.transactionDate) * inp.totalVotingShares / 100) - inp.preCollective at hLe
        simp only [Bool.and_eq_false_iff, decide_eq_false_iff_not]
        by_cases hZero : d = 0
        · left; exact Nat.not_lt.mpr (by rw [hZero]; exact Nat.le_refl 0)
        · right
          have hMinLe := minBandShares_le_of_ge_trigger (regimeForDate inp.transactionDate)
            inp.preCollective inp.totalVotingShares (by omega)
          have hBaseLe : max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) ≤ inp.preCollective :=
            Nat.max_le.mpr ⟨hLowLePre, hMinLe⟩
          have hCapLt := creeper_headroom_lt_total (regimeForDate inp.transactionDate)
            (max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares))
            inp.preCollective inp.totalVotingShares hTotalPos hBaseLe hC
          have hMinEq :
              min inp.totalVotingShares
                (max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) +
                  creeperPct (regimeForDate inp.transactionDate) * inp.totalVotingShares / 100) =
                max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) +
                  creeperPct (regimeForDate inp.transactionDate) * inp.totalVotingShares / 100 :=
            Nat.min_eq_right (Nat.le_of_lt hCapLt)
          rw [hMinEq] at hLe
          generalize hBaseDef : max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) = base at hBaseLe hLe ⊢
          generalize regimeForDate inp.transactionDate = reg at hBaseLe hLe ⊢
          cases reg <;> simp [creeperPct] at hLe ⊢ <;> omega
      · have hO : 50 * inp'.totalVotingShares < inp'.preCollective * 100 := by
          change 50 * inp.totalVotingShares < inp.preCollective * 100
          omega
        rw [receipt_over50 inp' hO]
  · intro hNotOver hGt
    by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
    · rw [receipt_below inp hB] at hGt
      rw [receipt_below inp' hB]
      change (decide (0 < d) && decide (triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares ≤ (inp.preCollective + d) * 100)) = true
      change (triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares - 1) / 100 - inp.preCollective < d at hGt
      simp only [Bool.and_eq_true, decide_eq_true_eq]
      generalize regimeForDate inp.transactionDate = reg at hB hGt ⊢
      cases reg <;> simp [triggerPct] at hB hGt ⊢ <;> omega
    · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
      · rw [receipt_creeper inp hB hC] at hGt
        rw [receipt_creeper inp' hB hC]
        change (decide (0 < d) && decide (creeperPct (regimeForDate inp.transactionDate) * inp.totalVotingShares < (inp.preCollective + d - max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares)) * 100)) = true
        change min inp.totalVotingShares (max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) + creeperPct (regimeForDate inp.transactionDate) * inp.totalVotingShares / 100) - inp.preCollective < d at hGt
        simp only [Bool.and_eq_true, decide_eq_true_eq]
        have hMinLe := minBandShares_le_of_ge_trigger (regimeForDate inp.transactionDate)
          inp.preCollective inp.totalVotingShares (by omega)
        have hBaseLe : max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) ≤ inp.preCollective :=
          Nat.max_le.mpr ⟨hLowLePre, hMinLe⟩
        have hCapLt := creeper_headroom_lt_total (regimeForDate inp.transactionDate)
          (max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares))
          inp.preCollective inp.totalVotingShares hTotalPos hBaseLe hC
        have hMinEq :
            min inp.totalVotingShares
              (max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) +
                creeperPct (regimeForDate inp.transactionDate) * inp.totalVotingShares / 100) =
              max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) +
                creeperPct (regimeForDate inp.transactionDate) * inp.totalVotingShares / 100 :=
          Nat.min_eq_right (Nat.le_of_lt hCapLt)
        rw [hMinEq] at hGt
        generalize hBaseDef : max inp.effectiveLow12 (minBandShares (regimeForDate inp.transactionDate) inp.totalVotingShares) = base at hBaseLe hGt ⊢
        generalize regimeForDate inp.transactionDate = reg at hBaseLe hGt ⊢
        cases reg <;> simp [creeperPct] at hGt ⊢ <;> omega
      · rw [receipt_over50 inp (by omega)] at hNotOver
        exact absurd rfl hNotOver

/-- Acquiring zero shares never triggers a mandatory general offer in any band. -/
theorem zero_acquisition_never_triggers_mgo
    (inp : TakeoversR26Input) (r : TakeoversR26Result) (h : evalTakeoversR26 inp = .ok r)
    (hZero : inp.acquiredVotingShares = 0) :
    r.rawMgoTriggered = false ∧ r.mandatoryOfferRequired = false := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
  · rw [receipt_below inp hB]; simp [hZero]
  · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
    · rw [receipt_creeper inp hB hC]; simp [hZero]
    · rw [receipt_over50 inp (by omega)]; exact ⟨rfl, rfl⟩

/-- Moving `concert_party_member_shares` into `pre_tx_concert_parties_voting_shares`
    yields the exact same receipt (dual-input aggregation equivalence). -/
theorem concert_party_dual_input_equivalence (inp : TakeoversR26Input) :
    ({ inp with
        preTxConcertPartiesVotingShares := inp.preTxConcertPartiesVotingShares + inp.concertPartyMemberShares.sum
        concertPartyMemberShares := [] } : TakeoversR26Input).receipt = inp.receipt := by
  let inp' : TakeoversR26Input := {
    inp with
      preTxConcertPartiesVotingShares := inp.preTxConcertPartiesVotingShares + inp.concertPartyMemberShares.sum
      concertPartyMemberShares := []
  }
  have hPre : inp'.preCollective = inp.preCollective := by
    simp [inp', TakeoversR26Input.preCollective]
  have hPost : inp'.postCollective = inp.postCollective := by
    simp [inp', TakeoversR26Input.postCollective, TakeoversR26Input.preCollective]
  have hLow : inp'.effectiveLow12 = inp.effectiveLow12 := by
    simp [inp', TakeoversR26Input.effectiveLow12, TakeoversR26Input.preCollective]
  have hInd : inp'.effectiveAcquirerAcquired = inp.effectiveAcquirerAcquired := rfl
  by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
  · rw [receipt_below inp' (hPre ▸ hB), receipt_below inp hB]
    simp only [inp', hPre, hPost, hLow, hInd]
  · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
    · rw [receipt_creeper inp' (hPre ▸ hB) (hPre ▸ hC), receipt_creeper inp hB hC]
      simp only [inp', hPre, hPost, hLow, hInd]
    · have hO : 50 * inp.totalVotingShares < inp.preCollective * 100 := by omega
      rw [receipt_over50 inp' (hPre ▸ hO), receipt_over50 inp hO]
      simp only [inp', hPre, hPost, hLow, hInd]

/-- Basis points are monotone and capped at 10,000 bps (100%), `creeperIncreaseShares`
    matches exact `post - base`, and `pre + max_additional_shares_without_mgo ≤ total`. -/
theorem bps_and_headroom_bounds
    (inp : TakeoversR26Input) (r : TakeoversR26Result) (h : evalTakeoversR26 inp = .ok r) :
    r.preCollectiveBps ≤ r.postCollectiveBps ∧
      r.postCollectiveBps ≤ 10000 ∧
      r.creeperIncreaseShares = r.postCollectiveVotingShares - r.effectiveCreeperBaseShares ∧
      r.preCollectiveVotingShares + r.maxAdditionalSharesWithoutMgo ≤ inp.totalVotingShares := by
  obtain ⟨hOk, rfl⟩ := (eval_ok_iff inp r).mp h
  obtain ⟨hTotalPos, -, hPreLeTotal, hPostLeTotal, -⟩ := accepted_bounds inp hOk
  have hBpsMono : (inp.preCollective * bpsScale) / inp.totalVotingShares ≤
      (inp.postCollective * bpsScale) / inp.totalVotingShares :=
    Nat.div_le_div_right (Nat.mul_le_mul_right bpsScale (by unfold TakeoversR26Input.postCollective; omega))
  have hBpsCap : (inp.postCollective * bpsScale) / inp.totalVotingShares ≤ 10000 :=
    Nat.div_le_of_le_mul (by unfold bpsScale; have := Nat.mul_le_mul_right 10000 hPostLeTotal; omega)
  by_cases hB : inp.preCollective * 100 < triggerPct (regimeForDate inp.transactionDate) * inp.totalVotingShares
  · rw [receipt_below inp hB]
    refine ⟨hBpsMono, hBpsCap, rfl, ?_⟩
    dsimp only
    generalize regimeForDate inp.transactionDate = reg at hB ⊢
    cases reg <;> simp [triggerPct] at hB ⊢ <;> omega
  · by_cases hC : inp.preCollective * 100 ≤ 50 * inp.totalVotingShares
    · rw [receipt_creeper inp hB hC]
      refine ⟨hBpsMono, hBpsCap, rfl, ?_⟩
      dsimp only
      omega
    · rw [receipt_over50 inp (by omega)]
      refine ⟨hBpsMono, hBpsCap, rfl, ?_⟩
      dsimp only
      omega

/-! ## CLI -/

def takeoversR26LeanTheorems : List String := [
  "HKRules.Rules.SFC.TakeoversR26.regime_routing_cutoff_2001_10_19",
  "HKRules.Rules.SFC.TakeoversR26.below_threshold_mgo_iff_crosses_trigger",
  "HKRules.Rules.SFC.TakeoversR26.creeper_band_includes_exact_50pct_and_checks_trailing_low",
  "HKRules.Rules.SFC.TakeoversR26.over_50pct_unconditional_control_never_triggers",
  "HKRules.Rules.SFC.TakeoversR26.note_11_disposal_reset_soundness_and_clamping",
  "HKRules.Rules.SFC.TakeoversR26.note_11_lower_trailing_low_monotonic_trigger",
  "HKRules.Rules.SFC.TakeoversR26.whitewash_waiver_invariance_on_raw_mgo",
  "HKRules.Rules.SFC.TakeoversR26.max_additional_shares_exact_without_mgo",
  "HKRules.Rules.SFC.TakeoversR26.zero_acquisition_never_triggers_mgo",
  "HKRules.Rules.SFC.TakeoversR26.concert_party_dual_input_equivalence",
  "HKRules.Rules.SFC.TakeoversR26.bps_and_headroom_bounds"
]

/-- ASCII digits only: `String.toNat?` alone would also accept `1_000`. -/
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

/-- `parseISO` ignores spaces around the date; Python rejects them, so require round-trip equality. -/
private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptNat (label s : String) : Except String (Option Nat) :=
  if s == "none" then .ok none else (parseNatStrict label s).map some

private def parseMemberShares (csv : String) : Except String (List Nat) := do
  if csv == "none" then
    return []
  let parts := csv.splitOn ","
  if parts.length > maxConcertPartyMembers then
    throw s!"Field 'concert_party_member_shares' exceeds maxItems ({maxConcertPartyMembers})."
  parts.mapM (parseNatStrict "concert_party_member_shares")

/--
  `hk-rules sfc-takeovers-r26 <tx_date> <total_shares> <pre_acquirer> <pre_concert_agg>
  <member_csv|none> <acquired> <acquirer_acquired|none> <low12|none> <whitewash>`.
  Malformed input is rejected, never defaulted. The Python tool layer adds `fact_provenance`,
  `lean_theorem_kinds`, and the `covered_until` Tier 1 step-down.
-/
def evalTakeoversR26Cli (dateStr totalStr preAcqStr preConcertStr memberCsv acqStr acqIndStr low12Str wwStr : String) :
    Except String String := do
  let inp : TakeoversR26Input := {
    transactionDate := ← parseIsoStrict "transaction_date" dateStr
    totalVotingShares := ← parseNatStrict "total_voting_shares" totalStr
    preTxAcquirerVotingShares := ← parseNatStrict "pre_tx_acquirer_voting_shares" preAcqStr
    preTxConcertPartiesVotingShares := ← parseNatStrict "pre_tx_concert_parties_voting_shares" preConcertStr
    concertPartyMemberShares := ← parseMemberShares memberCsv
    acquiredVotingShares := ← parseNatStrict "acquired_voting_shares" acqStr
    acquirerAcquiredVotingShares := ← parseOptNat "acquirer_acquired_voting_shares" acqIndStr
    trailing12mLowest := ← parseOptNat "trailing_12m_lowest_collective_voting_shares" low12Str
    whitewashWaiverGranted := ← parseBoolStrict "whitewash_waiver_granted" wwStr
  }
  let r ← evalTakeoversR26 inp
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr "sfc.takeovers_code.rule_26_1_mgo"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("transaction_date", jStr r.transactionDate.toISO),
    ("schedule_regime", jStr r.scheduleRegime.toSlug),
    ("pre_band", jStr r.preBand.toSlug),
    ("total_voting_shares", jNat r.totalVotingShares),
    ("pre_collective_voting_shares", jNat r.preCollectiveVotingShares),
    ("post_collective_voting_shares", jNat r.postCollectiveVotingShares),
    ("pre_collective_bps", jNat r.preCollectiveBps),
    ("post_collective_bps", jNat r.postCollectiveBps),
    ("effective_creeper_base_shares", jNat r.effectiveCreeperBaseShares),
    ("creeper_increase_shares", jNat r.creeperIncreaseShares),
    ("note_11_disposal_reset_active", jBool r.note11DisposalResetActive),
    ("raw_mgo_triggered", jBool r.rawMgoTriggered),
    ("whitewash_waiver_granted", jBool r.whitewashWaiverGranted),
    ("mandatory_offer_required", jBool r.mandatoryOfferRequired),
    ("trigger_limb", jStr r.triggerLimb),
    ("post_tx_over_50pct_unconditional", jBool r.postTxOver50PctUnconditional),
    ("acquirer_individually_crossed_trigger", jBool r.acquirerIndividuallyCrossedTrigger),
    ("max_additional_shares_without_mgo", jNat r.maxAdditionalSharesWithoutMgo),
    ("lean_theorems", jArr (takeoversR26LeanTheorems.map jStr))
  ]

private def runTakeoversR26Cli (args : List String) : IO UInt32 := do
  match args with
  | [dateStr, totalStr, preAcqStr, preConcertStr, memberCsv, acqStr, acqIndStr, low12Str, wwStr] =>
    match evalTakeoversR26Cli dateStr totalStr preAcqStr preConcertStr memberCsv acqStr acqIndStr low12Str wwStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules sfc-takeovers-r26 <tx_date> <total_shares> <pre_acquirer> <pre_concert_agg> <member_csv|none> <acquired> <acquirer_acquired|none> <low12|none> <whitewash>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("sfc-takeovers-r26", runTakeoversR26Cli)
]

end HKRules.Rules.SFC.TakeoversR26
