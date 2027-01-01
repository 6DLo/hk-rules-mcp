/-
  HKRules.Rules.Securities.EquityMandatesTreasury
  Clean-room formalization of HKEX Main Board Listing Rules 10.06, 10.07, and 13.36
  and the 2024-06-11 treasury shares regime, mirroring `hk_hkex_equity_mandates_eval`
  in `hk_rules_mcp/rules/hkex_equity_mandates_treasury_2024.py`:
  - Effective-date routing at 2024-06-11: mandatory cancellation (pre) vs. treasury shares (post)
  - 10% buy-back mandate (10.06(1)(c)) and 20% general issue/resale mandate (13.36(2)(b)),
    ex-treasury denominator
  - Strict < 105% 5-day average repurchase price cap (10.06(2)(a))
  - Strict < 20% placing/resale discount cap vs max(5-day avg, agreement close) (13.36(5)/(5A))
  - 30-day post-repurchase (10.06(3)(a)) and post-2024 post-resale (10.06(3)(b)) moratoriums
  - MB LR 10.07 controlling shareholder IPO lock-up (6m full ban + 6m >= 30% control retention)

  Every exported theorem is a general property of `evalMandates`, the function invoked by
  the `hk-rules hkex-mandates-treasury` CLI command.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Securities.EquityMandatesTreasury

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Parameters -/

def treasuryCutoffDate : YMD := { year := 2024, month := 6, day := 11 }

def bpsScale : Nat := 10000
def buybackMandateBps : Nat := 1000
def generalIssueMandateBps : Nat := 2000
def repurchasePriceCapBps : Nat := 10500
def placingDiscountCapBps : Nat := 2000
def moratoriumDays : Nat := 30
def lockupFullBanMonths : Nat := 6
def lockupControlTotalMonths : Nat := 12
def controllingShareholderBps : Nat := 3000

def maxShares : Nat := 1000000000000000
def maxPriceCents : Nat := 1000000000000
def maxDays : Nat := 100000
def maxMonths : Nat := 1200

def mandatesRuleId : String := "hkex.equity_mandates_treasury_2024"
def mandatesRuleRef : String := "HKEX MB LR 10.06, 10.07, 13.36"
def mandatesVerificationTier : String := "tier3_lean4_proved"

def mandatesLeanTheorems : List String := [
  "HKRules.Rules.Securities.EquityMandatesTreasury.mandate_limit_cross_mult_iff",
  "HKRules.Rules.Securities.EquityMandatesTreasury.mandate_base_excl_treasury_monotone",
  "HKRules.Rules.Securities.EquityMandatesTreasury.pre_reform_mandatory_cancellation_and_no_treasury_resale",
  "HKRules.Rules.Securities.EquityMandatesTreasury.post_reform_treasury_regime_active",
  "HKRules.Rules.Securities.EquityMandatesTreasury.repurchase_105pct_price_strict_lt_sound",
  "HKRules.Rules.Securities.EquityMandatesTreasury.issue_or_resale_20pct_discount_strict_gt_sound",
  "HKRules.Rules.Securities.EquityMandatesTreasury.moratorium_30d_blocks_without_carveout",
  "HKRules.Rules.Securities.EquityMandatesTreasury.moratorium_10_06_3_b_ignores_auto_carveout",
  "HKRules.Rules.Securities.EquityMandatesTreasury.moratorium_day31_clears",
  "HKRules.Rules.Securities.EquityMandatesTreasury.moratorium_carveout_clears",
  "HKRules.Rules.Securities.EquityMandatesTreasury.lockup_first_6m_bans_any_disposal",
  "HKRules.Rules.Securities.EquityMandatesTreasury.lockup_months_6_to_11_requires_control_retention",
  "HKRules.Rules.Securities.EquityMandatesTreasury.lockup_after_12m_always_ok"
]

/-! ## Types -/

inductive ActionType where
  | repurchase
  | generalIssue
  | treasuryResale
  deriving Repr, DecidableEq

def ActionType.toSlug : ActionType → String
  | .repurchase => "repurchase"
  | .generalIssue => "general_issue"
  | .treasuryResale => "treasury_resale"

def ActionType.mandateCapBps : ActionType → Nat
  | .repurchase => buybackMandateBps
  | .generalIssue => generalIssueMandateBps
  | .treasuryResale => generalIssueMandateBps

structure MandatesInput where
  actionDate : YMD
  actionType : ActionType
  issuedShares : Nat
  treasuryShares : Nat := 0
  actionShares : Nat
  priorMandateUsedShares : Nat := 0
  priceCents : Nat
  fiveDayAvgCloseCents : Nat
  agreementDateCloseCents : Nat := 0
  daysSinceLastRepurchase : Nat := maxDays
  daysSinceLastTreasuryResale : Nat := maxDays
  moratoriumCarveout : Bool := false
  controllingShareholderIpoAction : Bool := false
  monthsSinceListing : Nat := maxMonths
  disposalShares : Nat := 0
  postDisposalVotingBps : Nat := bpsScale
  deriving Repr, DecidableEq

structure MandatesResult where
  actionDate : YMD
  actionType : ActionType
  treasurySharesRegimeActive : Bool
  repurchaseTreatment : String
  issuedShares : Nat
  treasuryShares : Nat
  mandateBaseShares : Nat
  mandateCapBps : Nat
  mandateLimitShares : Nat
  priorMandateUsedShares : Nat
  actionShares : Nat
  totalMandateUsedShares : Nat
  withinMandate : Bool
  priceCents : Nat
  benchmarkPriceCents : Nat
  benchmarkPriceBasis : String
  discountBpsFloor : Nat
  priceCapOk : Bool
  moratoriumRule : String
  moratoriumCarveout : Bool
  moratoriumTriggered : Bool
  controllingShareholderIpoAction : Bool
  monthsSinceListing : Nat
  disposalShares : Nat
  postDisposalVotingBps : Nat
  lockupPhase : String
  lockupOk : Bool
  isCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Validation & Evaluator -/

def MandatesInput.firstError (inp : MandatesInput) : Option String :=
  if inp.issuedShares = 0 ∨ maxShares < inp.issuedShares then
    some s!"Field 'issued_shares' out of range (1..{maxShares})."
  else if maxShares < inp.treasuryShares then
    some s!"Field 'treasury_shares' out of range (0..{maxShares})."
  else if inp.issuedShares ≤ inp.treasuryShares then
    some "treasury_shares must be strictly less than issued_shares."
  else if maxShares < inp.actionShares then
    some s!"Field 'action_shares' out of range (0..{maxShares})."
  else if maxShares < inp.priorMandateUsedShares then
    some s!"Field 'prior_mandate_used_shares' out of range (0..{maxShares})."
  else if maxPriceCents < inp.priceCents then
    some s!"Field 'price_cents' out of range (0..{maxPriceCents})."
  else if inp.fiveDayAvgCloseCents = 0 ∨ maxPriceCents < inp.fiveDayAvgCloseCents then
    some s!"Field 'five_day_avg_close_cents' out of range (1..{maxPriceCents})."
  else if maxPriceCents < inp.agreementDateCloseCents then
    some s!"Field 'agreement_date_close_cents' out of range (0..{maxPriceCents})."
  else if maxDays < inp.daysSinceLastRepurchase then
    some s!"Field 'days_since_last_repurchase' out of range (0..{maxDays})."
  else if maxDays < inp.daysSinceLastTreasuryResale then
    some s!"Field 'days_since_last_treasury_resale' out of range (0..{maxDays})."
  else if maxMonths < inp.monthsSinceListing then
    some s!"Field 'months_since_listing' out of range (0..{maxMonths})."
  else if maxShares < inp.disposalShares then
    some s!"Field 'disposal_shares' out of range (0..{maxShares})."
  else if bpsScale < inp.postDisposalVotingBps then
    some s!"Field 'post_disposal_voting_bps' out of range (0..{bpsScale})."
  else if inp.actionDate.toKey < treasuryCutoffDate.toKey ∧ inp.actionType = .treasuryResale then
    some "treasury_resale is unavailable before 2024-06-11 (HKEX treasury shares regime effective date)."
  else if inp.actionDate.toKey < treasuryCutoffDate.toKey ∧ 0 < inp.treasuryShares then
    some "treasury_shares must be 0 before 2024-06-11 (mandatory cancellation regime)."
  else
    none

def MandatesInput.receipt (inp : MandatesInput) : MandatesResult :=
  let regimeActive := decide (treasuryCutoffDate.toKey ≤ inp.actionDate.toKey)
  let treatment :=
    if regimeActive then "treasury_or_cancel_permitted" else "mandatory_cancellation"
  let base := inp.issuedShares - inp.treasuryShares
  let capBps := inp.actionType.mandateCapBps
  let limit := (base * capBps) / bpsScale
  let totalUsed := inp.priorMandateUsedShares + inp.actionShares
  let within := decide (totalUsed ≤ limit)
  let (bench, benchBasis, discBps, priceOk, _rawMora, moraRule, moraTrig) :
      Nat × String × Nat × Bool × Bool × String × Bool :=
    match inp.actionType with
    | .repurchase =>
      let b := inp.fiveDayAvgCloseCents
      let pOk := decide (inp.priceCents * bpsScale < repurchasePriceCapBps * b)
      let rm := regimeActive && decide (inp.daysSinceLastTreasuryResale ≤ moratoriumDays)
      let mr := if rm then "mb_lr_10_06_3_b" else "none"
      -- Automatic 10.06(3)(a) carve-outs do not clear 10.06(3)(b) post-resale on-Exchange repurchases.
      (b, "5d_avg_close", 0, pOk, rm, mr, rm)
    | .generalIssue =>
      let b := Nat.max inp.fiveDayAvgCloseCents inp.agreementDateCloseCents
      let minFactor := bpsScale - placingDiscountCapBps
      let pOk := decide (minFactor * b < inp.priceCents * bpsScale)
      let db :=
        if b ≤ inp.priceCents then 0
        else ((b - inp.priceCents) * bpsScale) / b
      let rm := decide (inp.daysSinceLastRepurchase ≤ moratoriumDays)
      let mr := if rm then "mb_lr_10_06_3_a" else "none"
      (b, "max(5d_avg_close, agreement_date_close)", db, pOk, rm, mr, rm && !inp.moratoriumCarveout)
    | .treasuryResale =>
      let b := Nat.max inp.fiveDayAvgCloseCents inp.agreementDateCloseCents
      let minFactor := bpsScale - placingDiscountCapBps
      let pOk := decide (minFactor * b < inp.priceCents * bpsScale)
      let db :=
        if b ≤ inp.priceCents then 0
        else ((b - inp.priceCents) * bpsScale) / b
      let rm := decide (inp.daysSinceLastRepurchase ≤ moratoriumDays)
      let mr := if rm then "mb_lr_10_06_3_a" else "none"
      (b, "max(5d_avg_close, prior_trading_day_close)", db, pOk, rm, mr, rm && !inp.moratoriumCarveout)
  let (lPhase, lOk) : String × Bool :=
    if !inp.controllingShareholderIpoAction then
      ("not_applicable", true)
    else if inp.monthsSinceListing < lockupFullBanMonths then
      ("first_6m_full_ban", decide (inp.disposalShares = 0))
    else if inp.monthsSinceListing < lockupControlTotalMonths then
      ("next_6m_control_retention",
        decide (inp.disposalShares = 0) || decide (controllingShareholderBps ≤ inp.postDisposalVotingBps))
    else
      ("expired", true)
  let compliant := within && priceOk && !moraTrig && lOk
  {
    actionDate := inp.actionDate
    actionType := inp.actionType
    treasurySharesRegimeActive := regimeActive
    repurchaseTreatment := treatment
    issuedShares := inp.issuedShares
    treasuryShares := inp.treasuryShares
    mandateBaseShares := base
    mandateCapBps := capBps
    mandateLimitShares := limit
    priorMandateUsedShares := inp.priorMandateUsedShares
    actionShares := inp.actionShares
    totalMandateUsedShares := totalUsed
    withinMandate := within
    priceCents := inp.priceCents
    benchmarkPriceCents := bench
    benchmarkPriceBasis := benchBasis
    discountBpsFloor := discBps
    priceCapOk := priceOk
    moratoriumRule := moraRule
    moratoriumCarveout := inp.moratoriumCarveout
    moratoriumTriggered := moraTrig
    controllingShareholderIpoAction := inp.controllingShareholderIpoAction
    monthsSinceListing := inp.monthsSinceListing
    disposalShares := inp.disposalShares
    postDisposalVotingBps := inp.postDisposalVotingBps
    lockupPhase := lPhase
    lockupOk := lOk
    isCompliant := compliant
  }

def evalMandates (inp : MandatesInput) : Except String MandatesResult :=
  match inp.firstError with
  | some msg => .error msg
  | none => .ok inp.receipt

/-! ## Helper Lemmas -/

private theorem eval_ok_iff (inp : MandatesInput) (r : MandatesResult) :
    evalMandates inp = .ok r ↔ inp.firstError = none ∧ inp.receipt = r := by
  unfold evalMandates
  cases inp.firstError <;> simp

private theorem check_passes {α : Type} {c : Prop} [Decidable c] {a : α} {rest : Option α} :
    (if c then some a else rest) = none ↔ ¬c ∧ rest = none := by
  by_cases h : c <;> simp [h]

private theorem accepted_bounds (inp : MandatesInput) (h : inp.firstError = none) :
    1 ≤ inp.issuedShares ∧
      inp.treasuryShares < inp.issuedShares ∧
      1 ≤ inp.fiveDayAvgCloseCents ∧
      inp.postDisposalVotingBps ≤ bpsScale ∧
      (inp.actionDate.toKey < treasuryCutoffDate.toKey →
        inp.actionType ≠ .treasuryResale ∧ inp.treasuryShares = 0) := by
  unfold MandatesInput.firstError at h
  simp only [check_passes, not_or, not_and] at h
  obtain ⟨⟨hIssPos, _⟩, _, hTrLt, _, _, _, ⟨hAvgPos, _⟩, _, _, _, _, _, hBpLe, hNoResale, hNoTr⟩ := h
  refine ⟨by omega, by omega, by omega, by omega, fun hPre => ?_⟩
  exact ⟨hNoResale hPre, by have := hNoTr.1 hPre; omega⟩

/-! ## General Property Theorems -/

/-- Exact integer equivalence: floor-divided share cap matches cross-multiplication with no rounding error. -/
theorem mandate_limit_cross_mult_iff
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r) :
    r.withinMandate = true ↔
      r.totalMandateUsedShares * bpsScale ≤ r.mandateBaseShares * r.mandateCapBps := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  change decide (inp.priorMandateUsedShares + inp.actionShares ≤
    ((inp.issuedShares - inp.treasuryShares) * inp.actionType.mandateCapBps) / bpsScale) = true ↔
    (inp.priorMandateUsedShares + inp.actionShares) * bpsScale ≤
      (inp.issuedShares - inp.treasuryShares) * inp.actionType.mandateCapBps
  rw [decide_eq_true_iff]
  exact Nat.le_div_iff_mul_le (by decide : 0 < bpsScale)

/-- Holding issued shares and action type fixed, excluding more treasury shares never increases
    the mandate base or the permitted share limit. -/
theorem mandate_base_excl_treasury_monotone
    (inp : MandatesInput) (t1 t2 : Nat) (r1 r2 : MandatesResult)
    (h1 : evalMandates { inp with treasuryShares := t1 } = .ok r1)
    (h2 : evalMandates { inp with treasuryShares := t2 } = .ok r2)
    (hLe : t1 ≤ t2) :
    r2.mandateBaseShares ≤ r1.mandateBaseShares ∧
      r2.mandateLimitShares ≤ r1.mandateLimitShares := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff _ r1).mp h1
  obtain ⟨_, rfl⟩ := (eval_ok_iff _ r2).mp h2
  have hBase : inp.issuedShares - t2 ≤ inp.issuedShares - t1 := by omega
  have hMul : (inp.issuedShares - t2) * inp.actionType.mandateCapBps ≤
      (inp.issuedShares - t1) * inp.actionType.mandateCapBps := Nat.mul_le_mul_right _ hBase
  exact ⟨hBase, Nat.div_le_div_right hMul⟩

/-- Before 2024-06-11, treasury resale and positive treasury shares are rejected, and every
    accepted evaluation enforces mandatory cancellation with the treasury regime inactive. -/
theorem pre_reform_mandatory_cancellation_and_no_treasury_resale
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hPre : inp.actionDate.toKey < treasuryCutoffDate.toKey) :
    inp.actionType ≠ .treasuryResale ∧
      inp.treasuryShares = 0 ∧
      r.treasurySharesRegimeActive = false ∧
      r.repurchaseTreatment = "mandatory_cancellation" := by
  obtain ⟨hb, rfl⟩ := (eval_ok_iff inp r).mp h
  obtain ⟨_, _, _, _, hPreB⟩ := accepted_bounds inp hb
  obtain ⟨hNotResale, hZeroTr⟩ := hPreB hPre
  have hFalse : decide (treasuryCutoffDate.toKey ≤ inp.actionDate.toKey) = false := by
    simp only [decide_eq_false_iff_not]; omega
  refine ⟨hNotResale, hZeroTr, hFalse, ?_⟩
  change (if decide (treasuryCutoffDate.toKey ≤ inp.actionDate.toKey)
    then "treasury_or_cancel_permitted" else "mandatory_cancellation") = "mandatory_cancellation"
  rw [hFalse]; simp

/-- On or after 2024-06-11, every accepted evaluation activates the treasury-share option. -/
theorem post_reform_treasury_regime_active
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hPost : treasuryCutoffDate.toKey ≤ inp.actionDate.toKey) :
    r.treasurySharesRegimeActive = true ∧
      r.repurchaseTreatment = "treasury_or_cancel_permitted" := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  have hTrue : decide (treasuryCutoffDate.toKey ≤ inp.actionDate.toKey) = true := by
    simp only [decide_eq_true_iff]; exact hPost
  refine ⟨hTrue, ?_⟩
  change (if decide (treasuryCutoffDate.toKey ≤ inp.actionDate.toKey)
    then "treasury_or_cancel_permitted" else "mandatory_cancellation") = "treasury_or_cancel_permitted"
  rw [hTrue]; simp

/-- MB LR 10.06(2)(a): a repurchase passes the price cap iff price < 105% of 5-day avg close. -/
theorem repurchase_105pct_price_strict_lt_sound
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hRep : inp.actionType = .repurchase) :
    (r.priceCapOk = true ↔ inp.priceCents * 10000 < 10500 * inp.fiveDayAvgCloseCents) ∧
      (10500 * inp.fiveDayAvgCloseCents ≤ inp.priceCents * 10000 → r.isCompliant = false) := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold MandatesInput.receipt
  simp only [hRep]
  refine ⟨?_, ?_⟩
  · simp [bpsScale, repurchasePriceCapBps]; exact decide_eq_true_iff
  · intro hGe
    have hF : decide (inp.priceCents * bpsScale < repurchasePriceCapBps * inp.fiveDayAvgCloseCents) = false :=
      decide_eq_false (by show ¬ (inp.priceCents * 10000 < 10500 * inp.fiveDayAvgCloseCents); exact Nat.not_lt.mpr hGe)
    simp [hF]

/-- MB LR 13.36(5)/(5A): general issues and treasury resales pass iff price > 80% of benchmarked price. -/
theorem issue_or_resale_20pct_discount_strict_gt_sound
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hNotRep : inp.actionType ≠ .repurchase) :
    (r.priceCapOk = true ↔
      8000 * Nat.max inp.fiveDayAvgCloseCents inp.agreementDateCloseCents < inp.priceCents * 10000) ∧
      (inp.priceCents * 10000 ≤
        8000 * Nat.max inp.fiveDayAvgCloseCents inp.agreementDateCloseCents →
        r.isCompliant = false) := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  cases hAct : inp.actionType with
  | repurchase => exact absurd hAct hNotRep
  | generalIssue =>
    unfold MandatesInput.receipt
    simp only [hAct]
    refine ⟨by simp [bpsScale, placingDiscountCapBps]; exact decide_eq_true_iff, fun hLe => ?_⟩
    have hF : decide ((bpsScale - placingDiscountCapBps) *
        Nat.max inp.fiveDayAvgCloseCents inp.agreementDateCloseCents <
        inp.priceCents * bpsScale) = false :=
      decide_eq_false (by show ¬ (8000 * Nat.max inp.fiveDayAvgCloseCents inp.agreementDateCloseCents < inp.priceCents * 10000); exact Nat.not_lt.mpr hLe)
    simp [hF]
  | treasuryResale =>
    unfold MandatesInput.receipt
    simp only [hAct]
    refine ⟨by simp [bpsScale, placingDiscountCapBps]; exact decide_eq_true_iff, fun hLe => ?_⟩
    have hF : decide ((bpsScale - placingDiscountCapBps) *
        Nat.max inp.fiveDayAvgCloseCents inp.agreementDateCloseCents <
        inp.priceCents * bpsScale) = false :=
      decide_eq_false (by show ¬ (8000 * Nat.max inp.fiveDayAvgCloseCents inp.agreementDateCloseCents < inp.priceCents * 10000); exact Nat.not_lt.mpr hLe)
    simp [hF]

/-- MB LR 10.06(3): without a carve-out, being within 30 days triggers the moratorium and blocks compliance. -/
theorem moratorium_30d_blocks_without_carveout
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hNoCarve : inp.moratoriumCarveout = false)
    (hWindow :
      (inp.actionType = .repurchase ∧ treasuryCutoffDate.toKey ≤ inp.actionDate.toKey ∧
        inp.daysSinceLastTreasuryResale ≤ moratoriumDays) ∨
      (inp.actionType ≠ .repurchase ∧ inp.daysSinceLastRepurchase ≤ moratoriumDays)) :
    r.moratoriumTriggered = true ∧ r.isCompliant = false := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  cases hAct : inp.actionType with
  | repurchase =>
    rcases hWindow with ⟨_, hPost, hDays⟩ | ⟨hNe, _⟩
    · unfold MandatesInput.receipt
      have hR : decide (treasuryCutoffDate.toKey ≤ inp.actionDate.toKey) = true := by
        simp only [decide_eq_true_iff]; exact hPost
      have hD : decide (inp.daysSinceLastTreasuryResale ≤ moratoriumDays) = true := by
        simp only [decide_eq_true_iff]; exact hDays
      simp [hAct, hR, hD]
    · exact absurd hAct hNe
  | generalIssue =>
    rcases hWindow with ⟨hEq, _, _⟩ | ⟨_, hDays⟩
    · simp [hAct] at hEq
    · unfold MandatesInput.receipt
      have hD : decide (inp.daysSinceLastRepurchase ≤ moratoriumDays) = true := by
        simp only [decide_eq_true_iff]; exact hDays
      simp [hAct, hD, hNoCarve]
  | treasuryResale =>
    rcases hWindow with ⟨hEq, _, _⟩ | ⟨_, hDays⟩
    · simp [hAct] at hEq
    · unfold MandatesInput.receipt
      have hD : decide (inp.daysSinceLastRepurchase ≤ moratoriumDays) = true := by
        simp only [decide_eq_true_iff]; exact hDays
      simp [hAct, hD, hNoCarve]

/-- MB LR 10.06(3)(b): post-2024-06-11 on-Exchange repurchase within 30 days of a treasury
    resale is NOT cleared by the automatic 10.06(3)(a) carve-out flag (requires prior Exchange approval). -/
theorem moratorium_10_06_3_b_ignores_auto_carveout
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hRep : inp.actionType = .repurchase)
    (hPost : treasuryCutoffDate.toKey ≤ inp.actionDate.toKey)
    (hDays : inp.daysSinceLastTreasuryResale ≤ moratoriumDays) :
    r.moratoriumRule = "mb_lr_10_06_3_b" ∧ r.moratoriumTriggered = true ∧ r.isCompliant = false := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold MandatesInput.receipt
  have hR : decide (treasuryCutoffDate.toKey ≤ inp.actionDate.toKey) = true := by
    simp only [decide_eq_true_iff]; exact hPost
  have hD : decide (inp.daysSinceLastTreasuryResale ≤ moratoriumDays) = true := by
    simp only [decide_eq_true_iff]; exact hDays
  simp [hRep, hR, hD]

/-- Past day 30, the applicable MB LR 10.06(3) moratorium never triggers. -/
theorem moratorium_day31_clears
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hClear :
      (inp.actionType = .repurchase ∧ moratoriumDays < inp.daysSinceLastTreasuryResale) ∨
      (inp.actionType ≠ .repurchase ∧ moratoriumDays < inp.daysSinceLastRepurchase)) :
    r.moratoriumTriggered = false := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  cases hAct : inp.actionType with
  | repurchase =>
    rcases hClear with ⟨_, hGt⟩ | ⟨hNe, _⟩
    · unfold MandatesInput.receipt
      have hF : decide (inp.daysSinceLastTreasuryResale ≤ moratoriumDays) = false := by
        simp only [decide_eq_false_iff_not]; omega
      simp [hAct, hF]
    · exact absurd hAct hNe
  | generalIssue =>
    rcases hClear with ⟨hEq, _⟩ | ⟨_, hGt⟩
    · simp [hAct] at hEq
    · unfold MandatesInput.receipt
      have hF : decide (inp.daysSinceLastRepurchase ≤ moratoriumDays) = false := by
        simp only [decide_eq_false_iff_not]; omega
      simp [hAct, hF]
  | treasuryResale =>
    rcases hClear with ⟨hEq, _⟩ | ⟨_, hGt⟩
    · simp [hAct] at hEq
    · unfold MandatesInput.receipt
      have hF : decide (inp.daysSinceLastRepurchase ≤ moratoriumDays) = false := by
        simp only [decide_eq_false_iff_not]; omega
      simp [hAct, hF]

/-- An automatic MB LR 10.06(3)(a) carve-out clears the post-repurchase moratorium
    for new issues and treasury resales (not 10.06(3)(b) post-resale repurchases). -/
theorem moratorium_carveout_clears
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hNotRep : inp.actionType ≠ .repurchase)
    (hCarve : inp.moratoriumCarveout = true) :
    r.moratoriumTriggered = false := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  cases hAct : inp.actionType with
  | repurchase => exact absurd hAct hNotRep
  | generalIssue => unfold MandatesInput.receipt; simp [hAct, hCarve]
  | treasuryResale => unfold MandatesInput.receipt; simp [hAct, hCarve]

/-- MB LR 10.07(1)(a): any positive disposal during months 0..5 fails the first 6-month ban. -/
theorem lockup_first_6m_bans_any_disposal
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hIpo : inp.controllingShareholderIpoAction = true)
    (hM : inp.monthsSinceListing < lockupFullBanMonths)
    (hDisp : 0 < inp.disposalShares) :
    r.lockupPhase = "first_6m_full_ban" ∧ r.lockupOk = false ∧ r.isCompliant = false := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  have hNe : inp.disposalShares ≠ 0 := by omega
  unfold MandatesInput.receipt
  simp [hIpo, hM, hNe]

/-- MB LR 10.07(1)(b): during months 6..11, a positive disposal passes iff voting stays >= 30%. -/
theorem lockup_months_6_to_11_requires_control_retention
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hIpo : inp.controllingShareholderIpoAction = true)
    (hMlo : lockupFullBanMonths ≤ inp.monthsSinceListing)
    (hMhi : inp.monthsSinceListing < lockupControlTotalMonths)
    (hDisp : 0 < inp.disposalShares) :
    r.lockupPhase = "next_6m_control_retention" ∧
      (r.lockupOk = true ↔ controllingShareholderBps ≤ inp.postDisposalVotingBps) := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  have hNotLo : ¬ inp.monthsSinceListing < lockupFullBanMonths := by omega
  have hNe : inp.disposalShares ≠ 0 := by omega
  unfold MandatesInput.receipt
  simp [hIpo, hNotLo, hMhi, hNe]

/-- Outside the 12-month lock-up window (or when not an IPO lock-up check), lockupOk is true. -/
theorem lockup_after_12m_always_ok
    (inp : MandatesInput) (r : MandatesResult)
    (h : evalMandates inp = .ok r)
    (hOk : inp.controllingShareholderIpoAction = false ∨
      lockupControlTotalMonths ≤ inp.monthsSinceListing) :
    r.lockupOk = true := by
  obtain ⟨_, rfl⟩ := (eval_ok_iff inp r).mp h
  unfold MandatesInput.receipt
  rcases hOk with hF | hGe
  · simp [hF]
  · have hNot1 : ¬ inp.monthsSinceListing < lockupFullBanMonths := by
      unfold lockupFullBanMonths lockupControlTotalMonths at *; omega
    have hNot2 : ¬ inp.monthsSinceListing < lockupControlTotalMonths := by omega
    by_cases hIpo : inp.controllingShareholderIpoAction <;> simp [hIpo, hNot1, hNot2]

/-! ## Strict CLI Parsers & JSON Receipt -/

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty then
    .error s!"Invalid integer for {label}: {s}"
  else if s.toList.all Char.isDigit then
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid integer for {label}: {s}"
  else
    .error s!"Invalid integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if d.toISO == s && 1 ≤ d.month && d.month ≤ 12 && 1 ≤ d.day && d.day ≤ daysInMonth d.year d.month then
      .ok d
    else
      .error s!"{label} must use valid YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseActionTypeStrict (s : String) : Except String ActionType :=
  if s == "repurchase" then .ok .repurchase
  else if s == "general_issue" then .ok .generalIssue
  else if s == "treasury_resale" then .ok .treasuryResale
  else .error s!"Invalid action_type: {s}"

def renderMandatesJson (r : MandatesResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr mandatesRuleId),
    ("rule_ref", jStr mandatesRuleRef),
    ("verification_tier", jStr mandatesVerificationTier),
    ("action_date", jStr r.actionDate.toISO),
    ("action_type", jStr r.actionType.toSlug),
    ("treasury_shares_regime_active", jBool r.treasurySharesRegimeActive),
    ("repurchase_treatment", jStr r.repurchaseTreatment),
    ("issued_shares", jNat r.issuedShares),
    ("treasury_shares", jNat r.treasuryShares),
    ("mandate_base_shares", jNat r.mandateBaseShares),
    ("mandate_cap_bps", jNat r.mandateCapBps),
    ("mandate_limit_shares", jNat r.mandateLimitShares),
    ("prior_mandate_used_shares", jNat r.priorMandateUsedShares),
    ("action_shares", jNat r.actionShares),
    ("total_mandate_used_shares", jNat r.totalMandateUsedShares),
    ("within_mandate", jBool r.withinMandate),
    ("price_cents", jNat r.priceCents),
    ("benchmark_price_cents", jNat r.benchmarkPriceCents),
    ("benchmark_price_basis", jStr r.benchmarkPriceBasis),
    ("discount_bps_floor", jNat r.discountBpsFloor),
    ("price_cap_ok", jBool r.priceCapOk),
    ("moratorium_rule", jStr r.moratoriumRule),
    ("moratorium_carveout", jBool r.moratoriumCarveout),
    ("moratorium_triggered", jBool r.moratoriumTriggered),
    ("controlling_shareholder_ipo_action", jBool r.controllingShareholderIpoAction),
    ("months_since_listing", jNat r.monthsSinceListing),
    ("disposal_shares", jNat r.disposalShares),
    ("post_disposal_voting_bps", jNat r.postDisposalVotingBps),
    ("lockup_phase", jStr r.lockupPhase),
    ("lockup_ok", jBool r.lockupOk),
    ("is_compliant", jBool r.isCompliant),
    ("lean_theorems", jArr (mandatesLeanTheorems.map jStr))
  ]

def evalMandatesCli
    (dateStr actionStr issuedStr treasuryStr actionSharesStr priorStr priceStr avgStr agreeStr
      daysRepStr daysResStr carveStr ipoStr monthsStr dispStr postBpsStr : String) :
    Except String String := do
  let inp : MandatesInput := {
    actionDate := ← parseIsoStrict "action_date" dateStr
    actionType := ← parseActionTypeStrict actionStr
    issuedShares := ← parseNatStrict "issued_shares" issuedStr
    treasuryShares := ← parseNatStrict "treasury_shares" treasuryStr
    actionShares := ← parseNatStrict "action_shares" actionSharesStr
    priorMandateUsedShares := ← parseNatStrict "prior_mandate_used_shares" priorStr
    priceCents := ← parseNatStrict "price_cents" priceStr
    fiveDayAvgCloseCents := ← parseNatStrict "five_day_avg_close_cents" avgStr
    agreementDateCloseCents := ← parseNatStrict "agreement_date_close_cents" agreeStr
    daysSinceLastRepurchase := ← parseNatStrict "days_since_last_repurchase" daysRepStr
    daysSinceLastTreasuryResale := ← parseNatStrict "days_since_last_treasury_resale" daysResStr
    moratoriumCarveout := ← parseBoolStrict "moratorium_carveout" carveStr
    controllingShareholderIpoAction := ← parseBoolStrict "controlling_shareholder_ipo_action" ipoStr
    monthsSinceListing := ← parseNatStrict "months_since_listing" monthsStr
    disposalShares := ← parseNatStrict "disposal_shares" dispStr
    postDisposalVotingBps := ← parseNatStrict "post_disposal_voting_bps" postBpsStr
  }
  let r ← evalMandates inp
  return renderMandatesJson r

private def runMandatesCli (args : List String) : IO UInt32 := do
  match args with
  | [dateStr, actionStr, issuedStr, treasuryStr, actionSharesStr, priorStr, priceStr, avgStr,
     agreeStr, daysRepStr, daysResStr, carveStr, ipoStr, monthsStr, dispStr, postBpsStr] =>
    match evalMandatesCli dateStr actionStr issuedStr treasuryStr actionSharesStr priorStr priceStr
        avgStr agreeStr daysRepStr daysResStr carveStr ipoStr monthsStr dispStr postBpsStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules hkex-mandates-treasury <action_date> <action_type> <issued_shares> <treasury_shares> <action_shares> <prior_mandate_used_shares> <price_cents> <five_day_avg_close_cents> <agreement_date_close_cents> <days_since_last_repurchase> <days_since_last_treasury_resale> <moratorium_carveout> <controlling_shareholder_ipo_action> <months_since_listing> <disposal_shares> <post_disposal_voting_bps>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("hkex-mandates-treasury", runMandatesCli)
]

end HKRules.Rules.Securities.EquityMandatesTreasury
