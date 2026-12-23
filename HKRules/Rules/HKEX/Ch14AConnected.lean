/-
  HKRules.Rules.HKEX.Ch14AConnected
  Clean-room formalization of HKEX Main Board Listing Rules Chapter 14A
  (rr. 14A.07, 14A.24(6), 14A.73, 14A.76(1)-(2), 14A.101) Connected Transactions
  De Minimis & Partial-Exemption Gates:
  - Exact integer cross-multiplication across Assets, Revenue, Consideration, and Equity Capital
    percentage ratios (0 floats) with strict `<` gates at 0.1%, 1%, 5%, and 25%
  - Unconditional exclusion of the Profits Ratio under LR 14A.76
  - HK$3,000,000 (`300,000,000` cents) LR 14A.76(1)(c) full-exemption cliff and
    HK$10,000,000 (`1,000,000,000` cents) LR 14A.76(2)(b) partially-exempt cliff
  - Post-2024-06-11 treasury-share transfer and issuer new-securities-issue carve-outs
  - LR 14A.101 subsidiary-level connected-person relief upon board approval and INED fairness
    confirmation on normal commercial terms or better
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.HKEX.Ch14AConnected

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `hk_rules_mcp/rules/hkex_ch14a_connected.py`. -/
def ch14aRuleId : String := "hkex.mb_ch14a.connected_de_minimis"

/-- Canonical Tier 3 verification label emitted in Proof-Carrying JSON receipts. -/
def ch14aVerificationTier : String := "tier3_lean4_proved"

/-- HKEX Treasury Shares Listing Rule amendments commencement date: 11 June 2024. -/
def treasuryCutoffDate : YMD := { year := 2024, month := 6, day := 11 }

/-- Monotone integer date key `20240611` (`"2024-06-11"`) for the treasury-share carve-out. -/
def treasuryCutoffKey : Nat := 20240611

/-- Basis-point scale (`10,000 bps = 100%`). -/
def bpsScale : Nat := 10_000

/-- LR 14A.76(1)(c) strict `< HK$3,000,000` consideration ceiling (`300,000,000` cents). -/
def cap3mCents : Cents := 300_000_000

/-- LR 14A.76(2)(b) strict `< HK$10,000,000` consideration ceiling (`1,000,000,000` cents). -/
def cap10mCents : Cents := 1_000_000_000

/-- Signed profit sanity bound (`10^15` cents) matching `SIGNED_PROFIT_BOUND` in Python. -/
def signedProfitBound : Int := 1_000_000_000_000_000

/-- Connected person relationship level under LR 14A.07 / LR 14A.76(1)(b) / LR 14A.101. -/
inductive ConnectedLevel where
  | issuerLevel
  | subsidiaryOnly
  deriving Repr, DecidableEq

/-- Canonical wire slug for `ConnectedLevel`. -/
def ConnectedLevel.toSlug : ConnectedLevel → String
  | .issuerLevel => "issuer_level"
  | .subsidiaryOnly => "subsidiary_only"

/-- Parse wire slug into `ConnectedLevel`. -/
def parseConnectedLevel (s : String) : Option ConnectedLevel :=
  match s.trimAscii.toString with
  | "issuer_level" => some .issuerLevel
  | "subsidiary_only" => some .subsidiaryOnly
  | _ => none

/-- Chapter 14A connected transaction exemption classification. -/
inductive ExemptionStatus where
  | fullyExempt
  | partiallyExempt
  | nonExempt
  deriving Repr, DecidableEq

/-- Canonical wire slug for `ExemptionStatus`. -/
def ExemptionStatus.toSlug : ExemptionStatus → String
  | .fullyExempt => "fully_exempt"
  | .partiallyExempt => "partially_exempt"
  | .nonExempt => "non_exempt"

/-- Reporting and announcement obligation under LR 14A.35 / LR 14A.49. -/
def ExemptionStatus.reportingAndAnnouncementRequired : ExemptionStatus → Bool
  | .fullyExempt => false
  | .partiallyExempt => true
  | .nonExempt => true

/-- Annual review obligation for continuing connected transactions under LR 14A.55-14A.59. -/
def ExemptionStatus.annualReviewRequired (isContinuing : Bool) : ExemptionStatus → Bool
  | .fullyExempt => false
  | .partiallyExempt => isContinuing
  | .nonExempt => isContinuing

/-- Shareholders' circular and Independent Financial Adviser letter obligation. -/
def ExemptionStatus.circularAndIfaRequired : ExemptionStatus → Bool
  | .fullyExempt => false
  | .partiallyExempt => false
  | .nonExempt => true

/-- Independent shareholders' approval obligation under LR 14A.36. -/
def ExemptionStatus.independentShareholdersApprovalRequired : ExemptionStatus → Bool
  | .fullyExempt => false
  | .partiallyExempt => false
  | .nonExempt => true

/-- Specific Listing Rule limb governing the Chapter 14A exemption outcome. -/
inductive ExemptionLimb where
  | lr14a76_1_a
  | lr14a76_1_b
  | lr14a76_1_c
  | lr14a76_2_a
  | lr14a76_2_b
  | lr14a101
  | none
  deriving Repr, DecidableEq

/-- Canonical wire slug for `ExemptionLimb`. -/
def ExemptionLimb.toSlug : ExemptionLimb → String
  | .lr14a76_1_a => "lr_14a_76_1_a"
  | .lr14a76_1_b => "lr_14a_76_1_b"
  | .lr14a76_1_c => "lr_14a_76_1_c"
  | .lr14a76_2_a => "lr_14a_76_2_a"
  | .lr14a76_2_b => "lr_14a_76_2_b"
  | .lr14a101 => "lr_14a_101"
  | .none => "none"

/-- Evaluated non-profit percentage ratio entry using exact cross-multiplication. -/
structure RatioEntry where
  applicable : Bool
  reason : String := ""
  numerator : Nat := 0
  denominator : Nat := 1
  ratioBpsFloor : Nat := 0
  exactDivisibleBps : Bool := true
  lt0_1pct : Bool := false
  lt1pct : Bool := false
  lt5pct : Bool := false
  lt25pct : Bool := false
  deriving Repr, DecidableEq

/-- Evaluate an applicable non-profit percentage ratio with strict `<` cross-multiplication gates. -/
def evalRatioEntry (num den : Nat) : RatioEntry :=
  {
    applicable := true
    reason := ""
    numerator := num
    denominator := den
    ratioBpsFloor := (num * bpsScale) / den
    exactDivisibleBps := decide ((num * bpsScale) % den == 0)
    lt0_1pct := decide (num * 1000 < 1 * den)
    lt1pct := decide (num * 100 < 1 * den)
    lt5pct := decide (num * 100 < 5 * den)
    lt25pct := decide (num * 100 < 25 * den)
  }

/-- Construct a non-applicable ratio entry carrying its exclusion reason. -/
def naRatioEntry (why : String) : RatioEntry :=
  { applicable := false, reason := why }

/-- Profits ratio receipt entry, unconditionally excluded under LR 14A.76. -/
structure ProfitsRatioEntry where
  applicable : Bool := false
  excludedUnderLr14a76 : Bool := true
  reason : String := "excluded_under_lr_14a_76"
  subjectProfitsCents : Option Int := none
  issuerProfitsCents : Option Int := none
  deriving Repr, DecidableEq

/-- Input parameters for HKEX Main Board Chapter 14A connected transaction evaluation. -/
structure Ch14AInput where
  txDate : YMD
  connectedLevel : ConnectedLevel
  isNormalTerms : Bool
  isContinuing : Bool := false
  considerationCents : Cents
  issuerMarketCap5dAvgCents : Cents
  subjectAssetsCents : Cents
  issuerTotalAssetsCents : Cents
  subjectRevenueCents : Cents := 0
  issuerRevenueCents : Cents := 0
  revenueNotApplicable : Bool := false
  subjectProfitsCents : Option Int := none
  issuerProfitsCents : Option Int := none
  involvesNewIssue : Bool := false
  treasuryShares : Nat := 0
  considerationShares : Nat := 0
  issuedExclTreasury : Nat := 0
  boardAndInedConfirmed : Bool := false
  deriving Repr, DecidableEq

/-- Deterministic evaluation output for HKEX Main Board Chapter 14A connected transactions. -/
structure Ch14AResult where
  txDate : YMD
  connectedLevel : ConnectedLevel
  isContinuing : Bool
  regimeApplied : String
  lr14a76DeMinimisEligible : Bool
  ineligibilityReason : Option String
  profitsRatioExcludedUnder14a76 : Bool
  exemptionStatus : ExemptionStatus
  exemptionLimb : ExemptionLimb
  reportingAndAnnouncementRequired : Bool
  annualReviewRequired : Bool
  circularAndIfaRequired : Bool
  independentShareholdersApprovalRequired : Bool
  highestApplicableRatio : String
  highestRatioBpsFloor : Nat
  applicableRatioCount : Nat
  allLt0_1pct : Bool
  allLt1pct : Bool
  allLt5pct : Bool
  allLt25pct : Bool
  assetsRatio : RatioEntry
  profitsRatio : ProfitsRatioEntry
  revenueRatio : RatioEntry
  considerationRatio : RatioEntry
  equityCapitalRatio : RatioEntry
  deriving Repr, DecidableEq

/-- Validate domain invariants matching `handle_hk_hkex_ch14a_connected_eval` in Python. -/
def validateCh14AInput (inp : Ch14AInput) : Except String Unit := do
  if inp.issuerMarketCap5dAvgCents < 1 then
    .error "issuer_market_cap_5d_avg_cents must be >= 1."
  if inp.issuerTotalAssetsCents < 1 then
    .error "issuer_total_assets_cents must be >= 1."
  match inp.subjectProfitsCents with
  | some sp =>
    if decide (sp < -signedProfitBound ∨ sp > signedProfitBound) then
      .error "subject_profits_cents out of range [-10^15, 10^15]."
  | none => pure ()
  match inp.issuerProfitsCents with
  | some ip =>
    if decide (ip < -signedProfitBound ∨ ip > signedProfitBound) then
      .error "issuer_profits_cents out of range [-10^15, 10^15]."
  | none => pure ()
  if decide (inp.txDate.toKey < treasuryCutoffKey) && decide (inp.treasuryShares > 0) then
    .error "treasury_shares_transferred requires transaction_date >= 2024-06-11 (HKEX Treasury Shares regime)."
  if !inp.revenueNotApplicable && decide (inp.subjectRevenueCents > 0) && inp.issuerRevenueCents == 0 then
    .error "issuer_revenue_cents must be >= 1 when subject_revenue_cents > 0 and revenue_not_applicable is False."
  let totalEquityShares := inp.considerationShares + inp.treasuryShares
  if decide (totalEquityShares > 0) && inp.issuedExclTreasury == 0 then
    .error "issuer_issued_shares_excl_treasury must be >= 1 when consideration_shares_acquired_or_referenced or treasury_shares_transferred > 0."

/-- Select the maximum rational ratio via strict `>` cross-multiplication preserving first-seen ties. -/
private def pickMaxRatio : List (String × Nat × Nat) → String × Nat × Nat
  | [] => ("assets_ratio", 0, 1)
  | head :: tail =>
    tail.foldl
      (fun best cur =>
        let (_, bNum, bDen) := best
        let (_, cNum, cDen) := cur
        if cNum * bDen > bNum * cDen then cur else best)
      head

/-- Assemble the ordered list of applicable non-profit ratios (`assets`, `revenue?`, `consideration`, `equity_capital?`). -/
private def activeNonProfitPairs
    (subjectAssetsCents issuerTotalAssetsCents : Cents)
    (revenueNotApplicable : Bool)
    (subjectRevenueCents issuerRevenueCents : Cents)
    (considerationCents issuerMarketCap5dAvgCents : Cents)
    (totalEquityShares issuedExclTreasury : Nat) : List (String × Nat × Nat) :=
  let revPair :=
    if revenueNotApplicable then
      []
    else if issuerRevenueCents == 0 then
      []
    else
      [("revenue_ratio", subjectRevenueCents, issuerRevenueCents)]
  let eqPair :=
    if totalEquityShares > 0 then
      [("equity_capital_ratio", totalEquityShares, issuedExclTreasury)]
    else
      []
  [("assets_ratio", subjectAssetsCents, issuerTotalAssetsCents)] ++
    revPair ++
    [("consideration_ratio", considerationCents, issuerMarketCap5dAvgCents)] ++
    eqPair

/-- Evaluate LR 14A.76 de minimis eligibility and carve-out reason. -/
def evalLr14a76Eligibility
    (txDate : YMD)
    (isNormalTerms involvesNewIssue : Bool)
    (considerationShares treasuryShares : Nat) : Bool × Option String :=
  if !isNormalTerms then
    (false, some "not_normal_commercial_terms_or_better")
  else if involvesNewIssue || decide (considerationShares > 0) then
    (false, some "issuer_new_securities_issue")
  else if decide (txDate.toKey ≥ treasuryCutoffKey) && decide (treasuryShares > 0) then
    (false, some "post_2024_06_11_treasury_share_transfer")
  else
    (true, none)

/-- Route Chapter 14A exemption status and governing Listing Rule limb. -/
def routeCh14AExemption
    (eligible : Bool)
    (connectedLevel : ConnectedLevel)
    (isNormalTerms boardAndInedConfirmed : Bool)
    (allLt0_1pct allLt1pct allLt5pct allLt25pct : Bool)
    (considerationCents : Cents) : ExemptionStatus × ExemptionLimb :=
  if eligible && allLt0_1pct then
    (.fullyExempt, .lr14a76_1_a)
  else if eligible && (connectedLevel == .subsidiaryOnly) && allLt1pct then
    (.fullyExempt, .lr14a76_1_b)
  else if eligible && allLt5pct && decide (considerationCents < cap3mCents) then
    (.fullyExempt, .lr14a76_1_c)
  else if eligible && allLt5pct then
    (.partiallyExempt, .lr14a76_2_a)
  else if eligible && allLt25pct && decide (considerationCents < cap10mCents) then
    (.partiallyExempt, .lr14a76_2_b)
  else if (connectedLevel == .subsidiaryOnly) && isNormalTerms && boardAndInedConfirmed then
    (.partiallyExempt, .lr14a101)
  else
    (.nonExempt, .none)

/-- Evaluate HKEX Main Board Chapter 14A connected transaction de minimis & partially-exempt gates. -/
def evalCh14AConnected (inp : Ch14AInput) : Ch14AResult :=
  let regime :=
    if decide (inp.txDate.toKey ≥ treasuryCutoffKey) then
      "2024-06-11_treasury_shares"
    else
      "pre_2024-06-11"
  let rAssets := evalRatioEntry inp.subjectAssetsCents inp.issuerTotalAssetsCents
  let rProfits : ProfitsRatioEntry := {
    applicable := false
    excludedUnderLr14a76 := true
    reason := "excluded_under_lr_14a_76"
    subjectProfitsCents := inp.subjectProfitsCents
    issuerProfitsCents := inp.issuerProfitsCents
  }
  let rRev :=
    if inp.revenueNotApplicable then
      naRatioEntry "non_revenue_capital_asset"
    else if inp.issuerRevenueCents == 0 then
      naRatioEntry "not_provided_or_zero_revenue"
    else
      evalRatioEntry inp.subjectRevenueCents inp.issuerRevenueCents
  let rCons := evalRatioEntry inp.considerationCents inp.issuerMarketCap5dAvgCents
  let totalEquityShares := inp.considerationShares + inp.treasuryShares
  let rEq :=
    if totalEquityShares > 0 then
      evalRatioEntry totalEquityShares inp.issuedExclTreasury
    else
      naRatioEntry "no_equity_capital_component"
  let activePairs :=
    activeNonProfitPairs
      inp.subjectAssetsCents
      inp.issuerTotalAssetsCents
      inp.revenueNotApplicable
      inp.subjectRevenueCents
      inp.issuerRevenueCents
      inp.considerationCents
      inp.issuerMarketCap5dAvgCents
      totalEquityShares
      inp.issuedExclTreasury
  let (bestName, bestNum, bestDen) := pickMaxRatio activePairs
  let bestBpsFloor := (evalRatioEntry bestNum bestDen).ratioBpsFloor
  let allLt0_1pct := activePairs.all (fun (_, n, d) => (evalRatioEntry n d).lt0_1pct)
  let allLt1pct := activePairs.all (fun (_, n, d) => (evalRatioEntry n d).lt1pct)
  let allLt5pct := activePairs.all (fun (_, n, d) => (evalRatioEntry n d).lt5pct)
  let allLt25pct := activePairs.all (fun (_, n, d) => (evalRatioEntry n d).lt25pct)
  let (eligible, ineligReason) :=
    evalLr14a76Eligibility
      inp.txDate
      inp.isNormalTerms
      inp.involvesNewIssue
      inp.considerationShares
      inp.treasuryShares
  let (status, limb) :=
    routeCh14AExemption
      eligible
      inp.connectedLevel
      inp.isNormalTerms
      inp.boardAndInedConfirmed
      allLt0_1pct
      allLt1pct
      allLt5pct
      allLt25pct
      inp.considerationCents
  {
    txDate := inp.txDate
    connectedLevel := inp.connectedLevel
    isContinuing := inp.isContinuing
    regimeApplied := regime
    lr14a76DeMinimisEligible := eligible
    ineligibilityReason := ineligReason
    profitsRatioExcludedUnder14a76 := true
    exemptionStatus := status
    exemptionLimb := limb
    reportingAndAnnouncementRequired := status.reportingAndAnnouncementRequired
    annualReviewRequired := status.annualReviewRequired inp.isContinuing
    circularAndIfaRequired := status.circularAndIfaRequired
    independentShareholdersApprovalRequired := status.independentShareholdersApprovalRequired
    highestApplicableRatio := bestName
    highestRatioBpsFloor := bestBpsFloor
    applicableRatioCount := activePairs.length
    allLt0_1pct := allLt0_1pct
    allLt1pct := allLt1pct
    allLt5pct := allLt5pct
    allLt25pct := allLt25pct
    assetsRatio := rAssets
    profitsRatio := rProfits
    revenueRatio := rRev
    considerationRatio := rCons
    equityCapitalRatio := rEq
  }

/-! ## Private Constructive Helper Lemmas -/

private theorem lt0_1_imp_lt5_entry (num den : Nat) :
    (evalRatioEntry num den).lt0_1pct = true → (evalRatioEntry num den).lt5pct = true := by
  dsimp [evalRatioEntry]
  rw [decide_eq_true_eq, decide_eq_true_eq]
  intro h
  omega

private theorem all_lt0_1_imp_all_lt5 (ps : List (String × Nat × Nat)) :
    ps.all (fun (_, n, d) => (evalRatioEntry n d).lt0_1pct) = true →
      ps.all (fun (_, n, d) => (evalRatioEntry n d).lt5pct) = true := by
  induction ps with
  | nil =>
    intro _
    rfl
  | cons hd tl ih =>
    rcases hd with ⟨name, n, d⟩
    simp only [List.all_cons, Bool.and_eq_true]
    intro ⟨hHead, hTail⟩
    exact ⟨lt0_1_imp_lt5_entry n d hHead, ih hTail⟩

private theorem div_lt_500_of_mul_100_lt_5 (num den : Nat) (hDen : den > 0) (hLt : num * 100 < 5 * den) :
    (num * bpsScale) / den < 500 := by
  unfold bpsScale
  have hScaled : num * 10000 < 500 * den := by
    omega
  exact (Nat.div_lt_iff_lt_mul hDen).mpr hScaled

private theorem route_subsidiary_relief_waives
    (elig b01 b1 b5 b25 : Bool) (cons : Cents) :
    let st := (routeCh14AExemption elig .subsidiaryOnly true true b01 b1 b5 b25 cons).1
    st.circularAndIfaRequired = false ∧
      st.independentShareholdersApprovalRequired = false := by
  unfold routeCh14AExemption
  cases elig <;> cases b01 <;> cases b1 <;> cases b5 <;>
    cases decide (cons < cap3mCents) <;> cases b25 <;> cases decide (cons < cap10mCents) <;>
    decide

/-! ## Public Constructive Theorems -/

/--
  Theorem 1 (`lr14a_76_profits_ratio_strictly_excluded_invariance`):
  Under LR 14A.76, the profits ratio is strictly excluded from Chapter 14A de minimis and
  partially-exempt classification: arbitrarily varying `subjectProfitsCents` and
  `issuerProfitsCents` leaves `exemptionStatus`, `exemptionLimb`, `lr14a76DeMinimisEligible`,
  `highestApplicableRatio`, `highestRatioBpsFloor`, `applicableRatioCount`, and all four
  compliance obligation flags strictly invariant.
-/
theorem lr14a_76_profits_ratio_strictly_excluded_invariance
    (inp : Ch14AInput) (sp1 sp2 ip1 ip2 : Option Int) :
    let r1 := evalCh14AConnected { inp with subjectProfitsCents := sp1, issuerProfitsCents := ip1 }
    let r2 := evalCh14AConnected { inp with subjectProfitsCents := sp2, issuerProfitsCents := ip2 }
    r1.exemptionStatus = r2.exemptionStatus ∧
      r1.exemptionLimb = r2.exemptionLimb ∧
      r1.lr14a76DeMinimisEligible = r2.lr14a76DeMinimisEligible ∧
      r1.highestApplicableRatio = r2.highestApplicableRatio ∧
      r1.highestRatioBpsFloor = r2.highestRatioBpsFloor ∧
      r1.applicableRatioCount = r2.applicableRatioCount ∧
      r1.reportingAndAnnouncementRequired = r2.reportingAndAnnouncementRequired ∧
      r1.annualReviewRequired = r2.annualReviewRequired ∧
      r1.circularAndIfaRequired = r2.circularAndIfaRequired ∧
      r1.independentShareholdersApprovalRequired = r2.independentShareholdersApprovalRequired := by
  exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩

/--
  Theorem 2 (`strict_lt_cross_mult_sound_no_bps_floor_false_pass`):
  For any numerator `num` and positive denominator `den > 0`, the strict `<` cross-multiplication
  gates form a monotone chain `0.1% → 1% → 5% → 25%`, reject `num * 100 ≥ 5 * den` (preventing
  false sub-5% passes at the exact 5% boundary), and guarantee `ratioBpsFloor < 500` whenever
  `lt5pct = true`.
-/
theorem strict_lt_cross_mult_sound_no_bps_floor_false_pass
    (num den : Nat) (hDen : den > 0) :
    let e := evalRatioEntry num den
    (e.lt0_1pct = true → e.lt1pct = true) ∧
      (e.lt1pct = true → e.lt5pct = true) ∧
      (e.lt5pct = true → e.lt25pct = true) ∧
      (num * 100 ≥ 5 * den → e.lt5pct = false) ∧
      (e.lt5pct = true → e.ratioBpsFloor < 500) := by
  dsimp [evalRatioEntry]
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · rw [decide_eq_true_eq, decide_eq_true_eq]
    intro h
    omega
  · rw [decide_eq_true_eq, decide_eq_true_eq]
    intro h
    omega
  · rw [decide_eq_true_eq, decide_eq_true_eq]
    intro h
    omega
  · intro hGe
    apply decide_eq_false
    omega
  · rw [decide_eq_true_eq]
    intro hLt
    exact div_lt_500_of_mul_100_lt_5 num den hDen hLt

/--
  Theorem 3 (`post_2024_06_11_treasury_and_new_issue_carveout_blocks_14a76`):
  Issuing new securities (`involvesNewIssue = true` or `considerationShares > 0`) or transferring
  treasury shares on or after 11 June 2024 (`txDate.toKey ≥ 20240611 ∧ treasuryShares > 0`)
  blocks LR 14A.76 de minimis eligibility and precludes `.fullyExempt` status.
-/
theorem post_2024_06_11_treasury_and_new_issue_carveout_blocks_14a76
    (inp : Ch14AInput)
    (hCarve :
      inp.involvesNewIssue = true ∨
        inp.considerationShares > 0 ∨
        (inp.txDate.toKey ≥ 20240611 ∧ inp.treasuryShares > 0)) :
    (evalCh14AConnected inp).lr14a76DeMinimisEligible = false ∧
      (evalCh14AConnected inp).exemptionStatus ≠ .fullyExempt := by
  have hEligFalse :
      (evalLr14a76Eligibility
        inp.txDate
        inp.isNormalTerms
        inp.involvesNewIssue
        inp.considerationShares
        inp.treasuryShares).1 = false := by
    unfold evalLr14a76Eligibility treasuryCutoffKey
    cases inp.isNormalTerms with
    | false => rfl
    | true =>
      dsimp
      rcases hCarve with hNew | hCons | ⟨hDate, hTr⟩
      · rw [hNew]
        rfl
      · have hConsDec : decide (inp.considerationShares > 0) = true := decide_eq_true hCons
        rw [hConsDec, Bool.or_true]
        rfl
      · cases (inp.involvesNewIssue || decide (inp.considerationShares > 0)) with
        | true => rfl
        | false =>
          have hDateDec : decide (inp.txDate.toKey ≥ 20240611) = true := decide_eq_true hDate
          have hTrDec : decide (inp.treasuryShares > 0) = true := decide_eq_true hTr
          rw [hDateDec, hTrDec]
          rfl
  constructor
  · unfold evalCh14AConnected
    dsimp
    exact hEligFalse
  · unfold evalCh14AConnected
    dsimp
    rw [hEligFalse]
    unfold routeCh14AExemption
    dsimp
    cases ((inp.connectedLevel == .subsidiaryOnly) && inp.isNormalTerms && inp.boardAndInedConfirmed) <;>
      decide

/--
  Theorem 4 (`lr14a_76_1_c_3m_and_2_b_10m_consideration_cliffs`):
  For an LR 14A.76-eligible issuer-level connected transaction:
  - In the `[0.1%, 5%)` band (`allLt0_1pct = false ∧ allLt5pct = true`), consideration `< HK$3M`
    (`300,000,000` cents) yields `.fullyExempt` under `.lr14a76_1_c`, whereas `≥ HK$3M` yields
    `.partiallyExempt` under `.lr14a76_2_a`.
  - In the `[5%, 25%)` band (`allLt5pct = false ∧ allLt25pct = true`), consideration `< HK$10M`
    (`1,000,000,000` cents) yields `.partiallyExempt` under `.lr14a76_2_b`, whereas `≥ HK$10M`
    yields `.nonExempt`.
-/
theorem lr14a_76_1_c_3m_and_2_b_10m_consideration_cliffs
    (inp : Ch14AInput)
    (hLvl : inp.connectedLevel = .issuerLevel)
    (hElig : (evalCh14AConnected inp).lr14a76DeMinimisEligible = true) :
    (((evalCh14AConnected inp).allLt0_1pct = false ∧ (evalCh14AConnected inp).allLt5pct = true) →
      (inp.considerationCents < 300_000_000 →
        (evalCh14AConnected inp).exemptionStatus = .fullyExempt ∧
          (evalCh14AConnected inp).exemptionLimb = .lr14a76_1_c) ∧
      (inp.considerationCents ≥ 300_000_000 →
        (evalCh14AConnected inp).exemptionStatus = .partiallyExempt ∧
          (evalCh14AConnected inp).exemptionLimb = .lr14a76_2_a)) ∧
    (((evalCh14AConnected inp).allLt5pct = false ∧ (evalCh14AConnected inp).allLt25pct = true) →
      (inp.considerationCents < 1_000_000_000 →
        (evalCh14AConnected inp).exemptionStatus = .partiallyExempt ∧
          (evalCh14AConnected inp).exemptionLimb = .lr14a76_2_b) ∧
      (inp.considerationCents ≥ 1_000_000_000 →
        (evalCh14AConnected inp).exemptionStatus = .nonExempt)) := by
  have hSubFalse : (inp.connectedLevel == .subsidiaryOnly) = false := by
    rw [hLvl]
    rfl
  have h01FalseOf5False :
      (evalCh14AConnected inp).allLt5pct = false →
        (evalCh14AConnected inp).allLt0_1pct = false := by
    intro h5F
    cases h01 : (evalCh14AConnected inp).allLt0_1pct with
    | false => rfl
    | true =>
      have h5T : (evalCh14AConnected inp).allLt5pct = true :=
        all_lt0_1_imp_all_lt5 _ h01
      rw [h5T] at h5F
      contradiction
  constructor
  · intro ⟨h01F, h5T⟩
    constructor
    · intro hLt3m
      have hDec3m : decide (inp.considerationCents < cap3mCents) = true :=
        decide_eq_true hLt3m
      unfold evalCh14AConnected at hElig h01F h5T ⊢
      dsimp at hElig h01F h5T ⊢
      unfold routeCh14AExemption
      rw [hElig, h01F, hSubFalse, h5T, hDec3m]
      exact ⟨rfl, rfl⟩
    · intro hGe3m
      have hDec3m : decide (inp.considerationCents < cap3mCents) = false :=
        decide_eq_false (Nat.not_lt.mpr hGe3m)
      unfold evalCh14AConnected at hElig h01F h5T ⊢
      dsimp at hElig h01F h5T ⊢
      unfold routeCh14AExemption
      rw [hElig, h01F, hSubFalse, h5T, hDec3m]
      exact ⟨rfl, rfl⟩
  · intro ⟨h5F, h25T⟩
    have h01F : (evalCh14AConnected inp).allLt0_1pct = false := h01FalseOf5False h5F
    constructor
    · intro hLt10m
      have hDec10m : decide (inp.considerationCents < cap10mCents) = true :=
        decide_eq_true hLt10m
      unfold evalCh14AConnected at hElig h01F h5F h25T ⊢
      dsimp at hElig h01F h5F h25T ⊢
      unfold routeCh14AExemption
      rw [hElig, h01F, hSubFalse, h5F, h25T, hDec10m]
      exact ⟨rfl, rfl⟩
    · intro hGe10m
      have hDec10m : decide (inp.considerationCents < cap10mCents) = false :=
        decide_eq_false (Nat.not_lt.mpr hGe10m)
      unfold evalCh14AConnected at hElig h01F h5F h25T ⊢
      dsimp at hElig h01F h5F h25T ⊢
      unfold routeCh14AExemption
      rw [hElig, h01F, hSubFalse, h5F, h25T, hDec10m]
      rfl

/--
  Theorem 5 (`lr14a_101_subsidiary_relief_waives_shareholders_and_circular`):
  For any transaction with a connected person at the subsidiary level only
  (`connectedLevel = .subsidiaryOnly`) on normal commercial terms or better (`isNormalTerms = true`)
  where the board has approved the transaction and the INEDs have confirmed fairness and
  reasonableness (`boardAndInedConfirmed = true`), both the circular/IFA requirement and
  independent shareholders' approval requirement are waived (`false`) under LR 14A.76(1) or
  LR 14A.101 regardless of percentage ratio or consideration size.
-/
theorem lr14a_101_subsidiary_relief_waives_shareholders_and_circular
    (inp : Ch14AInput)
    (hRelief :
      inp.connectedLevel = .subsidiaryOnly ∧
        inp.isNormalTerms = true ∧
        inp.boardAndInedConfirmed = true) :
    (evalCh14AConnected inp).circularAndIfaRequired = false ∧
      (evalCh14AConnected inp).independentShareholdersApprovalRequired = false := by
  rcases hRelief with ⟨hSub, hNorm, hIned⟩
  unfold evalCh14AConnected
  dsimp
  rw [hSub, hNorm, hIned]
  exact route_subsidiary_relief_waives _ _ _ _ _ _

/-! ## CLI & Proof-Carrying JSON Receipt Serializer -/

/-- Canonical list of the 5 proved theorems exported by `HKRules.Rules.HKEX.Ch14AConnected`. -/
def hkexCh14aLeanTheorems : List String := [
  "HKRules.Rules.HKEX.Ch14AConnected.lr14a_76_profits_ratio_strictly_excluded_invariance",
  "HKRules.Rules.HKEX.Ch14AConnected.strict_lt_cross_mult_sound_no_bps_floor_false_pass",
  "HKRules.Rules.HKEX.Ch14AConnected.post_2024_06_11_treasury_and_new_issue_carveout_blocks_14a76",
  "HKRules.Rules.HKEX.Ch14AConnected.lr14a_76_1_c_3m_and_2_b_10m_consideration_cliffs",
  "HKRules.Rules.HKEX.Ch14AConnected.lr14a_101_subsidiary_relief_waives_shareholders_and_circular"
]

private def jInt (z : Int) : String :=
  match z with
  | .ofNat n => jNat n
  | .negSucc n => "-" ++ jNat (n + 1)

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jRatioEntry (e : RatioEntry) : String :=
  if e.applicable then
    jObj [
      ("applicable", jBool true),
      ("numerator", jNat e.numerator),
      ("denominator", jNat e.denominator),
      ("ratio_bps_floor", jNat e.ratioBpsFloor),
      ("exact_divisible_bps", jBool e.exactDivisibleBps),
      ("lt_0_1pct", jBool e.lt0_1pct),
      ("lt_1pct", jBool e.lt1pct),
      ("lt_5pct", jBool e.lt5pct),
      ("lt_25pct", jBool e.lt25pct)
    ]
  else
    jObj [
      ("applicable", jBool false),
      ("reason", jStr e.reason)
    ]

private def jProfitsRatioEntry (p : ProfitsRatioEntry) : String :=
  let base : List (String × String) := [
    ("applicable", jBool p.applicable),
    ("excluded_under_lr_14a_76", jBool p.excludedUnderLr14a76),
    ("reason", jStr p.reason)
  ]
  let withSubj :=
    match p.subjectProfitsCents with
    | some sp => base ++ [("subject_profits_cents", jInt sp)]
    | none => base
  let withIss :=
    match p.issuerProfitsCents with
    | some ip => withSubj ++ [("issuer_profits_cents", jInt ip)]
    | none => withSubj
  jObj withIss

private def parseNatCli (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseIsoCli (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptSignedProfitCli (label s : String) : Except String (Option Int) :=
  let t := s.trimAscii.toString
  if t == "none" then
    .ok none
  else
    match String.toInt? t with
    | some z =>
      if decide (z < -signedProfitBound ∨ z > signedProfitBound) then
        .error s!"{label} out of range [-10^15, 10^15]: {s}"
      else
        .ok (some z)
    | none => .error s!"Invalid optional signed integer for {label}: {s}"

/--
  CLI evaluator for HKEX Chapter 14A connected transactions:
  `flagsStr` is a 5-bit `Nat` mask (`0..31`):
  - bit 0 (`1`): `is_normal_commercial_terms_or_better`
  - bit 1 (`2`): `is_continuing`
  - bit 2 (`4`): `revenue_not_applicable`
  - bit 3 (`8`): `involves_issuer_new_securities_issue`
  - bit 4 (`16`): `board_and_ined_fairness_confirmed`
  and `subjProfStr` / `issProfStr` are `"none"` or signed integers (`String.toInt?`).
-/
def evalHkexCh14aCli
    (txDateStr connLevelStr flagsStr consStr mcapStr subjAstStr issAstStr
      subjRevStr issRevStr subjProfStr issProfStr treasuryShStr consShStr
      issuedExclTrStr : String) :
    Except String String := do
  let txDate ← parseIsoCli "transaction_date" txDateStr
  let connLevel ←
    match parseConnectedLevel connLevelStr with
    | some lvl => .ok lvl
    | none => .error s!"Unsupported connected_level: {connLevelStr}"
  let flags ← parseNatCli "flags_mask" flagsStr
  if flags > 31 then
    .error s!"flags_mask out of range (expected 0..31): {flags}"
  let isNormalTerms := (flags &&& 1) != 0
  let isContinuing := (flags &&& 2) != 0
  let revNa := (flags &&& 4) != 0
  let involvesNewIssue := (flags &&& 8) != 0
  let boardAndInedConfirmed := (flags &&& 16) != 0
  let consCents ← parseNatCli "consideration_cents" consStr
  let mcapCents ← parseNatCli "issuer_market_cap_5d_avg_cents" mcapStr
  let subjAstCents ← parseNatCli "subject_assets_cents" subjAstStr
  let issAstCents ← parseNatCli "issuer_total_assets_cents" issAstStr
  let subjRevCents ← parseNatCli "subject_revenue_cents" subjRevStr
  let issRevCents ← parseNatCli "issuer_revenue_cents" issRevStr
  let subjProf ← parseOptSignedProfitCli "subject_profits_cents" subjProfStr
  let issProf ← parseOptSignedProfitCli "issuer_profits_cents" issProfStr
  let treasurySh ← parseNatCli "treasury_shares_transferred" treasuryShStr
  let consSh ← parseNatCli "consideration_shares_acquired_or_referenced" consShStr
  let issuedExclTr ← parseNatCli "issuer_issued_shares_excl_treasury" issuedExclTrStr
  let inp : Ch14AInput := {
    txDate := txDate
    connectedLevel := connLevel
    isNormalTerms := isNormalTerms
    isContinuing := isContinuing
    considerationCents := consCents
    issuerMarketCap5dAvgCents := mcapCents
    subjectAssetsCents := subjAstCents
    issuerTotalAssetsCents := issAstCents
    subjectRevenueCents := subjRevCents
    issuerRevenueCents := issRevCents
    revenueNotApplicable := revNa
    subjectProfitsCents := subjProf
    issuerProfitsCents := issProf
    involvesNewIssue := involvesNewIssue
    treasuryShares := treasurySh
    considerationShares := consSh
    issuedExclTreasury := issuedExclTr
    boardAndInedConfirmed := boardAndInedConfirmed
  }
  validateCh14AInput inp
  let r := evalCh14AConnected inp
  let ratiosJson := jObj [
    ("assets_ratio", jRatioEntry r.assetsRatio),
    ("profits_ratio", jProfitsRatioEntry r.profitsRatio),
    ("revenue_ratio", jRatioEntry r.revenueRatio),
    ("consideration_ratio", jRatioEntry r.considerationRatio),
    ("equity_capital_ratio", jRatioEntry r.equityCapitalRatio)
  ]
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr ch14aRuleId),
    ("verification_tier", jStr ch14aVerificationTier),
    ("lean_theorems", jArr (hkexCh14aLeanTheorems.map jStr)),
    ("transaction_date", jStr r.txDate.toISO),
    ("connected_level", jStr r.connectedLevel.toSlug),
    ("is_continuing", jBool r.isContinuing),
    ("regime_applied", jStr r.regimeApplied),
    ("lr14a_76_de_minimis_eligible", jBool r.lr14a76DeMinimisEligible),
    ("ineligibility_reason", jOptStr r.ineligibilityReason),
    ("profits_ratio_excluded_under_14a76", jBool r.profitsRatioExcludedUnder14a76),
    ("exemption_status", jStr r.exemptionStatus.toSlug),
    ("exemption_limb", jStr r.exemptionLimb.toSlug),
    ("reporting_and_announcement_required", jBool r.reportingAndAnnouncementRequired),
    ("annual_review_required", jBool r.annualReviewRequired),
    ("circular_and_ifa_required", jBool r.circularAndIfaRequired),
    ("independent_shareholders_approval_required", jBool r.independentShareholdersApprovalRequired),
    ("highest_applicable_ratio", jStr r.highestApplicableRatio),
    ("highest_ratio_bps_floor", jNat r.highestRatioBpsFloor),
    ("applicable_ratio_count", jNat r.applicableRatioCount),
    ("ratios", ratiosJson)
  ])

end HKRules.Rules.HKEX.Ch14AConnected
