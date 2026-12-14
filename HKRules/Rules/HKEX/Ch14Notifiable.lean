/-
  HKRules.Rules.HKEX.Ch14Notifiable
  Clean-room formalization of HKEX Main Board Listing Rules Chapter 14
  (rr. 14.04, 14.06, 14.07, 14.15, 14.17, 14.20) five percentage-ratio size tests:
  - Exact integer cross-multiplication across Assets, Profits, Revenue,
    Consideration (with LR 14.15 fair-value disparity override), and Equity Capital
  - Post-2024-06-11 treasury-share consideration routing (LR 14.06(1) & LR 14.07(5))
  - Asymmetric Disposal (75% VSD) vs. Acquisition (100% VSA) classification gates
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate

namespace HKRules.Rules.HKEX.Ch14Notifiable

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate

def treasurySharesCutoff : YMD := { year := 2024, month := 6, day := 11 }

inductive TxType where
  | acquisition
  | disposal
  deriving Repr, DecidableEq

inductive Ch14Class where
  | exemptOrdinaryCourseRevenue
  | deMinimisExempt
  | shareTransaction
  | discloseableTransaction
  | majorTransaction
  | verySubstantialDisposal
  | verySubstantialAcquisition
  deriving Repr, DecidableEq

def Ch14Class.toSlug : Ch14Class → String
  | .exemptOrdinaryCourseRevenue => "exempt_ordinary_course_revenue"
  | .deMinimisExempt => "de_minimis_exempt"
  | .shareTransaction => "share_transaction"
  | .discloseableTransaction => "discloseable_transaction"
  | .majorTransaction => "major_transaction"
  | .verySubstantialDisposal => "very_substantial_disposal"
  | .verySubstantialAcquisition => "very_substantial_acquisition"

def Ch14Class.isNotifiable : Ch14Class → Bool
  | .exemptOrdinaryCourseRevenue => false
  | .deMinimisExempt => false
  | _ => true

def Ch14Class.announcementRequired : Ch14Class → Bool
  | .exemptOrdinaryCourseRevenue => false
  | .deMinimisExempt => false
  | _ => true

def Ch14Class.circularRequired : Ch14Class → Bool
  | .majorTransaction => true
  | .verySubstantialDisposal => true
  | .verySubstantialAcquisition => true
  | _ => false

def Ch14Class.shareholdersApprovalRequired : Ch14Class → Bool
  | .majorTransaction => true
  | .verySubstantialDisposal => true
  | .verySubstantialAcquisition => true
  | _ => false

structure RatioEval where
  applicable : Bool
  reason : String := ""
  numerator : Nat := 0
  denominator : Nat := 1
  ratioBpsFloor : Nat := 0
  exactDivisibleBps : Bool := true
  ge5pct : Bool := false
  ge25pct : Bool := false
  ge50pct : Bool := false
  ge75pct : Bool := false
  ge100pct : Bool := false
  deriving Repr, DecidableEq

def evalActiveRatio (num den : Nat) : RatioEval :=
  {
    applicable := true
    reason := ""
    numerator := num
    denominator := den
    ratioBpsFloor := (num * 10000) / den
    exactDivisibleBps := decide ((num * 10000) % den == 0)
    ge5pct := decide (num * 100 ≥ 5 * den)
    ge25pct := decide (num * 100 ≥ 25 * den)
    ge50pct := decide (num * 100 ≥ 50 * den)
    ge75pct := decide (num * 100 ≥ 75 * den)
    ge100pct := decide (num * 100 ≥ 100 * den)
  }

def naRatio (why : String) : RatioEval :=
  { applicable := false, reason := why }

inductive ProfitInputState where
  | notProvided
  | disregardedAnomalous
  | lossOrZero
  | positive (subjectProfitsCents : Nat) (issuerProfitsCents : Nat)
  deriving Repr, DecidableEq

structure Ch14Input where
  txType : TxType
  txDate : YMD
  subjectAssetsCents : Cents
  issuerTotalAssetsCents : Cents
  considerationCents : Cents
  issuerMarketCap5dAvgCents : Cents
  subjectAssetFairValueCents : Cents := 0
  hasSignificantFvDisparity : Bool := false
  subjectRevenueCents : Cents := 0
  issuerRevenueCents : Cents := 0
  revenueNotApplicable : Bool := false
  profitState : ProfitInputState := .notProvided
  considerationSharesIssued : Nat := 0
  treasurySharesTransferred : Nat := 0
  issuerIssuedSharesExclTreasury : Nat := 0
  isOrdinaryCourseRevenueNature : Bool := false
  deriving Repr, DecidableEq

structure Ch14Result where
  classification : Ch14Class
  isNotifiable : Bool
  announcementRequired : Bool
  circularRequired : Bool
  shareholdersApprovalRequired : Bool
  effectiveConsiderationCents : Cents
  fvDisparityOverrideApplied : Bool
  highestApplicableRatio : String
  highestRatioBpsFloor : Nat
  applicableRatioCount : Nat
  exchangeConsultationOrAltTestNote : Bool
  assetsRatio : RatioEval
  profitsRatio : RatioEval
  revenueRatio : RatioEval
  considerationRatio : RatioEval
  equityCapitalRatio : RatioEval
  deriving Repr, DecidableEq

def classifyByFlags
    (txType : TxType)
    (isOrdinaryRevenue : Bool)
    (anyGe5 anyGe25 anyGe75 anyGe100 : Bool)
    (equityConsiderationShares : Nat) : Ch14Class :=
  if isOrdinaryRevenue then
    .exemptOrdinaryCourseRevenue
  else
    match txType with
    | .acquisition =>
      if anyGe100 then .verySubstantialAcquisition
      else if anyGe25 then .majorTransaction
      else if anyGe5 then .discloseableTransaction
      else if decide (equityConsiderationShares > 0) then .shareTransaction
      else .deMinimisExempt
    | .disposal =>
      if anyGe75 then .verySubstantialDisposal
      else if anyGe25 then .majorTransaction
      else if anyGe5 then .discloseableTransaction
      else .deMinimisExempt

private def pickMaxRatio : List (String × Nat × Nat) → String × Nat × Nat
  | [] => ("assets_ratio", 0, 1)
  | head :: tail =>
    tail.foldl
      (fun best cur =>
        let (_, bNum, bDen) := best
        let (_, cNum, cDen) := cur
        if cNum * bDen > bNum * cDen then cur else best)
      head

def evalCh14 (inp : Ch14Input) : Ch14Result :=
  let effCons :=
    if inp.hasSignificantFvDisparity then
      Nat.max inp.considerationCents inp.subjectAssetFairValueCents
    else
      inp.considerationCents
  let fvOverride := inp.hasSignificantFvDisparity && decide (inp.subjectAssetFairValueCents > inp.considerationCents)
  let rAssets := evalActiveRatio inp.subjectAssetsCents inp.issuerTotalAssetsCents
  let (rProfits, profPair, profNote) :=
    match inp.profitState with
    | .disregardedAnomalous => (naRatio "disregarded_anomalous_lr14_20", [], true)
    | .notProvided => (naRatio "not_provided", [], false)
    | .lossOrZero => (naRatio "loss_or_zero_profits_lr14_17", [], true)
    | .positive sp ip =>
      if sp == 0 || ip == 0 then
        (naRatio "loss_or_zero_profits_lr14_17", [], true)
      else
        (evalActiveRatio sp ip, [("profits_ratio", sp, ip)], false)
  let (rRev, revPair, revNote) :=
    if inp.revenueNotApplicable then
      (naRatio "non_revenue_capital_asset", [], false)
    else if inp.issuerRevenueCents == 0 then
      (naRatio "zero_issuer_revenue", [], decide (inp.subjectRevenueCents > 0))
    else
      (evalActiveRatio inp.subjectRevenueCents inp.issuerRevenueCents,
        [("revenue_ratio", inp.subjectRevenueCents, inp.issuerRevenueCents)],
        false)
  let rCons := evalActiveRatio effCons inp.issuerMarketCap5dAvgCents
  let eqShares := inp.considerationSharesIssued + inp.treasurySharesTransferred
  let (rEq, eqPair) :=
    match inp.txType with
    | .acquisition =>
      if eqShares > 0 && inp.issuerIssuedSharesExclTreasury > 0 then
        (evalActiveRatio eqShares inp.issuerIssuedSharesExclTreasury,
          [("equity_capital_ratio", eqShares, inp.issuerIssuedSharesExclTreasury)])
      else
        (naRatio "no_share_or_treasury_consideration", [])
    | .disposal =>
      (naRatio "disposal_not_applicable", [])
  let activePairs : List (String × Nat × Nat) :=
    [("assets_ratio", inp.subjectAssetsCents, inp.issuerTotalAssetsCents)] ++
      profPair ++
      revPair ++
      [("consideration_ratio", effCons, inp.issuerMarketCap5dAvgCents)] ++
      eqPair
  let (bestName, bestNum, bestDen) := pickMaxRatio activePairs
  let bestRatio := evalActiveRatio bestNum bestDen
  let activeRatios : List RatioEval :=
    [rAssets, rProfits, rRev, rCons, rEq].filter (fun r => r.applicable)
  let anyGe5 := activeRatios.any (fun r => r.ge5pct)
  let anyGe25 := activeRatios.any (fun r => r.ge25pct)
  let anyGe75 := activeRatios.any (fun r => r.ge75pct)
  let anyGe100 := activeRatios.any (fun r => r.ge100pct)
  let cls := classifyByFlags inp.txType inp.isOrdinaryCourseRevenueNature anyGe5 anyGe25 anyGe75 anyGe100 eqShares
  {
    classification := cls
    isNotifiable := cls.isNotifiable
    announcementRequired := cls.announcementRequired
    circularRequired := cls.circularRequired
    shareholdersApprovalRequired := cls.shareholdersApprovalRequired
    effectiveConsiderationCents := effCons
    fvDisparityOverrideApplied := fvOverride
    highestApplicableRatio := bestName
    highestRatioBpsFloor := bestRatio.ratioBpsFloor
    applicableRatioCount := activePairs.length
    exchangeConsultationOrAltTestNote := profNote || revNote
    assetsRatio := rAssets
    profitsRatio := rProfits
    revenueRatio := rRev
    considerationRatio := rCons
    equityCapitalRatio := rEq
  }

/--
  Exact cross-multiplication threshold monotonicity:
  Increasing any transaction numerator `n1 ≤ n2` against denominator `d`
  never drops below any percentage threshold `pct`.
-/
theorem ch14_ratio_threshold_monotone
    (n1 n2 d pct : Nat)
    (hLe : n1 ≤ n2)
    (hGe : pct * d ≤ n1 * 100) :
    pct * d ≤ n2 * 100 :=
  Nat.le_trans hGe (Nat.mul_le_mul_right 100 hLe)

/--
  Sub-5% rounding-immunity theorem:
  `4,999,999 / 100,000,000` (`4.999999%`) remains strictly `< 5%` without rounding drift,
  while `5,000,000 / 100,000,000` (`5.000000%`) reaches the `5%` Discloseable floor.
-/
theorem ch14_sub5pct_rounding_immunity :
    (evalActiveRatio 4999999 100000000).ge5pct = false ∧
      (evalActiveRatio 5000000 100000000).ge5pct = true := by
  simp [evalActiveRatio]

/--
  Asymmetric VSD (`75%`) vs. VSA (`100%`) classification theorem:
  In the `[75%, 100%)` band (`anyGe25 = true`, `anyGe75 = true`, `anyGe100 = false`),
  a disposal classifies as Very Substantial Disposal whereas an acquisition classifies
  as Major Transaction (never Very Substantial Acquisition).
-/
theorem ch14_vsd_75pct_asymmetry_below_vsa_100pct
    (anyGe5 : Bool) (eqShares : Nat) :
    classifyByFlags .disposal false anyGe5 true true false eqShares = .verySubstantialDisposal ∧
      classifyByFlags .acquisition false anyGe5 true true false eqShares = .majorTransaction := by
  simp [classifyByFlags]

/--
  Post-2024-06-11 treasury-share consideration theorem (LR 14.06(1)):
  When all applicable percentage ratios are `< 5%`, transferring at least 1 treasury share
  on a non-ordinary-course acquisition elevates `de_minimis_exempt` to `share_transaction`
  requiring announcement without shareholder circular/approval.
-/
theorem ch14_treasury_shares_sub5pct_triggers_share_transaction
    (newShares treasuryShares : Nat)
    (hTreasury : 0 < treasuryShares) :
    let cls := classifyByFlags .acquisition false false false false false (newShares + treasuryShares)
    cls = .shareTransaction ∧
      cls.announcementRequired = true ∧
      cls.shareholdersApprovalRequired = false := by
  have hPos : newShares + treasuryShares > 0 := Nat.add_pos_right newShares hTreasury
  simp [classifyByFlags, hPos, Ch14Class.announcementRequired, Ch14Class.shareholdersApprovalRequired]

/--
  LR 14.15(1) fair-value disparity monotonicity theorem:
  Enabling `hasSignificantFvDisparity = true` guarantees `effectiveConsiderationCents ≥ considerationCents`.
-/
theorem ch14_fv_disparity_consideration_monotone (inp : Ch14Input) :
    inp.considerationCents ≤ (evalCh14 { inp with hasSignificantFvDisparity := true }).effectiveConsiderationCents := by
  unfold evalCh14
  dsimp
  exact Nat.le_max_left inp.considerationCents inp.subjectAssetFairValueCents

/--
  LR 14.04(1)(g) ordinary-course revenue exemption theorem:
  Any transaction of a revenue nature in the ordinary and usual course of business
  classifies as `exemptOrdinaryCourseRevenue` and requires neither announcement nor shareholder approval.
-/
theorem ch14_ordinary_course_revenue_always_exempt
    (inp : Ch14Input)
    (hOrd : inp.isOrdinaryCourseRevenueNature = true) :
    let r := evalCh14 inp
    r.classification = .exemptOrdinaryCourseRevenue ∧
      r.isNotifiable = false ∧
      r.announcementRequired = false ∧
      r.shareholdersApprovalRequired = false := by
  unfold evalCh14
  dsimp
  simp [classifyByFlags, hOrd, Ch14Class.isNotifiable, Ch14Class.announcementRequired,
    Ch14Class.shareholdersApprovalRequired]

end HKRules.Rules.HKEX.Ch14Notifiable
