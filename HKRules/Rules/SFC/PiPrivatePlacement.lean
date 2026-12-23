/-
  HKRules.Rules.SFC.PiPrivatePlacement
  Clean-room formalization of Securities and Futures (Professional Investor) Rules (Cap. 571D)
  ss.3-7 (as amended by L.N. 99 of 2018, effective 13 July 2018) and Companies (Winding Up and
  Miscellaneous Provisions) Ordinance (Cap. 32) Seventeenth Schedule Part 1 ss.1-4 Private
  Placement Prospectus Safe Harbours:
  - Strict 0% real-estate net equity exclusion from liquid portfolio across all investor classes
  - Cap. 571D s.5(2) individual aggregation: 100% own + 100% spouse/children joint account +
    contractual written-agreement bps share or equal 1/N (N >= 2) associate joint account +
    100% wholly-owned investment-holding corporation portfolio
  - Entity-specific gates: HK$8,000,000 (`800,000,000` cents) portfolio threshold
    (`individual`, `corporation`, `partnership`) vs. HK$40,000,000 (`4,000,000,000` cents)
    total-assets threshold (`trustCorporation`, `corporation`, `partnership`), plus s.6(b)/(c)
    PI-owned investment-holding corporation / wholly-owned parent-subsidiary corporate limb
  - Cap. 32 Seventeenth Schedule Part 1 safe harbours (`pi_only`, `max_50_offerees`,
    `min_500k_denomination`, `max_5m_total_offer` requiring `0 < totalOffer <= HK$5M`)
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.SFC.PiPrivatePlacement

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `hk_rules_mcp/rules/cap571d_pi_private_placement.py`. -/
def piPlacementRuleId : String := "sfc.cap571d.pi_and_cap32_sch17"

/-- Cap. 571D L.N. 99 of 2018 expanded aggregation commencement cutoff: 13 July 2018. -/
def cap571dCutoffDate : YMD := { year := 2018, month := 7, day := 13 }

/-- Basis-point denominator (`10,000 bps = 100%`). -/
def bpsDenominator : Nat := 10000

/-- Cap. 571D ss.5-7 liquid portfolio threshold: HK$8,000,000 (`800,000,000` cents). -/
def portfolioThresholdCents : Cents := 800000000

/-- Cap. 571D ss.4, 6, 7 total-assets threshold: HK$40,000,000 (`4,000,000,000` cents). -/
def totalAssetsThresholdCents : Cents := 4000000000

/-- Cap. 32 Seventeenth Schedule Part 1 s.2 maximum non-PI offerees in 12 months (`50`). -/
def sch17MaxNonPiOfferees12m : Nat := 50

/-- Cap. 32 Seventeenth Schedule Part 1 s.3 minimum consideration per offeree: HK$500,000 (`50,000,000` cents). -/
def sch17MinDenominationCents : Cents := 50000000

/-- Cap. 32 Seventeenth Schedule Part 1 s.4 maximum 12-month total offer consideration: HK$5,000,000 (`500,000,000` cents). -/
def sch17MaxTotalOffer12mCents : Cents := 500000000

/-- Investor classification under Cap. 571D ss.4-7. -/
inductive InvestorType where
  | individual
  | corporation
  | partnership
  | trustCorporation
  deriving Repr, DecidableEq

/-- Canonical wire slug matching `cap571d_pi_private_placement.py`. -/
def InvestorType.toSlug : InvestorType → String
  | .individual => "individual"
  | .corporation => "corporation"
  | .partnership => "partnership"
  | .trustCorporation => "trust_corporation"

/-- Parse canonical wire slug into `InvestorType`. -/
def parseInvestorType (s : String) : Option InvestorType :=
  match s.trimAscii.toString with
  | "individual" => some .individual
  | "corporation" => some .corporation
  | "partnership" => some .partnership
  | "trust_corporation" => some .trustCorporation
  | _ => none

/-- Input parameters for Cap. 571D Professional Investor & Cap. 32 Sch. 17 evaluation. -/
structure PiPlacementInput where
  assessmentDate : YMD := cap571dCutoffDate
  investorType : InvestorType
  ownPortfolioCents : Cents := 0
  realEstateNetEquityCents : Cents := 0
  familyJointAccountPortfolioCents : Cents := 0
  associateJointAccountPortfolioCents : Cents := 0
  associateJointHolderCount : Nat := 2
  hasAssociateWrittenShareAgreement : Bool := false
  associateWrittenShareBps : Nat := 0
  whollyOwnedIhcPortfolioCents : Cents := 0
  entityTotalAssetsCents : Cents := 0
  isPrincipalInvestmentHoldingCorp : Bool := false
  whollyOwnedByQualifiedPis : Bool := false
  whollyOwnsParentOrSubOfQualifiedCorpPi : Bool := false
  evaluatePrivatePlacement : Bool := true
  nonPiOfferees12mCount : Nat := 0
  minSubscriptionPerInvestorCents : Cents := 0
  totalOfferConsideration12mCents : Cents := 0
  deriving Repr, DecidableEq

/-- Deterministic output receipt for Cap. 571D Professional Investor & Cap. 32 Sch. 17 evaluation. -/
structure PiPlacementResult where
  assessmentDate : YMD
  investorType : InvestorType
  realEstateExcludedFromPortfolio : Bool
  countedAssociateJointCents : Cents
  attributablePortfolioCents : Cents
  piPortfolioThresholdCents : Option Cents
  piTotalAssetsThresholdCents : Option Cents
  isProfessionalInvestor : Bool
  piQualificationLimb : String
  prospectusExempt : Bool
  matchedSch17SafeHarbours : List String
  deriving Repr, DecidableEq

/-- Validate domain invariants matching `eval_pi_private_placement` in Python. -/
def validatePiPlacementInput (inp : PiPlacementInput) : Except String Unit :=
  if decide (inp.assessmentDate.toKey < cap571dCutoffDate.toKey) then
    .error "assessment_date must be >= 2018-07-13 (Cap. 571D L.N. 99 of 2018 commencement)."
  else if inp.associateJointHolderCount < 2 then
    .error "associate_joint_holder_count must be >= 2."
  else if inp.associateWrittenShareBps > bpsDenominator then
    .error "associate_written_share_bps must be in 0..10000."
  else
    .ok ()

/-- Counted share of non-family associate joint account under Cap. 571D s.5(2)(c) (individuals only). -/
def evalCountedAssociateJointCents (inp : PiPlacementInput) : Cents :=
  match inp.investorType with
  | .individual =>
    if inp.hasAssociateWrittenShareAgreement then
      (inp.associateJointAccountPortfolioCents * inp.associateWrittenShareBps) / bpsDenominator
    else
      inp.associateJointAccountPortfolioCents / inp.associateJointHolderCount
  | .corporation | .partnership | .trustCorporation => 0

/-- Attributable liquid portfolio in HK cents (`0%` real estate included; s.5(2) aggregation for individuals). -/
def evalAttributablePortfolioCents (inp : PiPlacementInput) : Cents :=
  match inp.investorType with
  | .individual =>
    inp.ownPortfolioCents +
      inp.familyJointAccountPortfolioCents +
      evalCountedAssociateJointCents inp +
      inp.whollyOwnedIhcPortfolioCents
  | .corporation | .partnership | .trustCorporation =>
    inp.ownPortfolioCents

/-- Applicable portfolio threshold (`none` for trust corporations under Cap. 571D s.4). -/
def evalPiPortfolioThresholdCents (invType : InvestorType) : Option Cents :=
  match invType with
  | .trustCorporation => none
  | .individual | .corporation | .partnership => some portfolioThresholdCents

/-- Applicable total-assets threshold (`none` for individuals under Cap. 571D s.5). -/
def evalPiTotalAssetsThresholdCents (invType : InvestorType) : Option Cents :=
  match invType with
  | .individual => none
  | .trustCorporation | .corporation | .partnership => some totalAssetsThresholdCents

/-- Cap. 571D ss.4-7 Professional Investor qualification decision and exact statutory limb priority. -/
def evalPiQualification (inp : PiPlacementInput) (attributableCents : Cents) : Bool × String :=
  match inp.investorType with
  | .individual =>
    if decide (portfolioThresholdCents ≤ attributableCents) then
      (true, "cap571d_s5_individual_8m")
    else
      (false, "none")
  | .trustCorporation =>
    if decide (totalAssetsThresholdCents ≤ inp.entityTotalAssetsCents) then
      (true, "cap571d_s4_trust_40m")
    else
      (false, "none")
  | .corporation =>
    if decide (portfolioThresholdCents ≤ attributableCents) then
      (true, "cap571d_s6_corp_8m_portfolio")
    else if decide (totalAssetsThresholdCents ≤ inp.entityTotalAssetsCents) then
      (true, "cap571d_s6_corp_40m_assets")
    else if (inp.isPrincipalInvestmentHoldingCorp && inp.whollyOwnedByQualifiedPis) ||
        inp.whollyOwnsParentOrSubOfQualifiedCorpPi then
      (true, "cap571d_s6_pi_owned_ihc")
    else
      (false, "none")
  | .partnership =>
    if decide (portfolioThresholdCents ≤ attributableCents) then
      (true, "cap571d_s7_partnership_8m_portfolio")
    else if decide (totalAssetsThresholdCents ≤ inp.entityTotalAssetsCents) then
      (true, "cap571d_s7_partnership_40m_assets")
    else
      (false, "none")

/-- Cap. 32 Seventeenth Schedule Part 1 ss.1-4 matched safe harbours in exact statutory / Python list order. -/
def evalMatchedSch17SafeHarbours (inp : PiPlacementInput) : List String :=
  if !inp.evaluatePrivatePlacement then
    []
  else
    (if inp.nonPiOfferees12mCount == 0 then ["pi_only"] else []) ++
      (if decide (inp.nonPiOfferees12mCount ≤ sch17MaxNonPiOfferees12m) then ["max_50_offerees"] else []) ++
      (if decide (sch17MinDenominationCents ≤ inp.minSubscriptionPerInvestorCents) then ["min_500k_denomination"] else []) ++
      (if decide (0 < inp.totalOfferConsideration12mCents ∧
          inp.totalOfferConsideration12mCents ≤ sch17MaxTotalOffer12mCents) then
        ["max_5m_total_offer"]
      else
        [])

/-- Evaluate Cap. 571D Professional Investor status and Cap. 32 Seventeenth Schedule safe harbours. -/
def evalPiPrivatePlacement (inp : PiPlacementInput) : PiPlacementResult :=
  let countedAssoc := evalCountedAssociateJointCents inp
  let attributable := evalAttributablePortfolioCents inp
  let (isPi, limb) := evalPiQualification inp attributable
  let harbours := evalMatchedSch17SafeHarbours inp
  {
    assessmentDate := inp.assessmentDate
    investorType := inp.investorType
    realEstateExcludedFromPortfolio := true
    countedAssociateJointCents := countedAssoc
    attributablePortfolioCents := attributable
    piPortfolioThresholdCents := evalPiPortfolioThresholdCents inp.investorType
    piTotalAssetsThresholdCents := evalPiTotalAssetsThresholdCents inp.investorType
    isProfessionalInvestor := isPi
    piQualificationLimb := limb
    prospectusExempt := !harbours.isEmpty
    matchedSch17SafeHarbours := harbours
  }

private theorem mul_div_le_self_of_le
    (a bps den : Nat) (hDen : 0 < den) (hBps : bps ≤ den) :
    (a * bps) / den ≤ a := by
  have hMul : a * bps ≤ a * den := Nat.mul_le_mul_left a hBps
  have hDiv : (a * bps) / den ≤ (a * den) / den := Nat.div_le_div_right hMul
  rw [Nat.mul_div_left a hDen] at hDiv
  exact hDiv

private theorem div_le_self_of_ge_two
    (a holders : Nat) (hHolders : 2 ≤ holders) :
    a / holders ≤ a := by
  have hTwo : 2 * (a / holders) ≤ holders * (a / holders) :=
    Nat.mul_le_mul_right (a / holders) hHolders
  have hMulDiv : holders * (a / holders) ≤ a := Nat.mul_div_le a holders
  have hBound : 2 * (a / holders) ≤ a := Nat.le_trans hTwo hMulDiv
  omega

private theorem individual_counted_assoc_monotone
    (hasWritten : Bool) (holders bps : Nat) {a1 a2 : Cents} (hAssoc : a1 ≤ a2) :
    (if hasWritten then (a1 * bps) / bpsDenominator else a1 / holders) ≤
      (if hasWritten then (a2 * bps) / bpsDenominator else a2 / holders) := by
  cases hasWritten with
  | false =>
    dsimp
    exact Nat.div_le_div_right hAssoc
  | true =>
    dsimp
    exact Nat.div_le_div_right (Nat.mul_le_mul_right bps hAssoc)

/--
  Theorem 1 (`pi_real_estate_equity_strictly_excluded`):
  Changing `realEstateNetEquityCents` to any value (`r1` vs `r2`) leaves
  `attributablePortfolioCents`, `isProfessionalInvestor`, and `piQualificationLimb`
  strictly invariant across all 4 investor types.
-/
theorem pi_real_estate_equity_strictly_excluded
    (inp : PiPlacementInput) (re1 re2 : Cents) :
    let r1 := evalPiPrivatePlacement { inp with realEstateNetEquityCents := re1 }
    let r2 := evalPiPrivatePlacement { inp with realEstateNetEquityCents := re2 }
    r1.realEstateExcludedFromPortfolio = true ∧
      r2.realEstateExcludedFromPortfolio = true ∧
      r1.countedAssociateJointCents = r2.countedAssociateJointCents ∧
      r1.attributablePortfolioCents = r2.attributablePortfolioCents ∧
      r1.isProfessionalInvestor = r2.isProfessionalInvestor ∧
      r1.piQualificationLimb = r2.piQualificationLimb := by
  exact ⟨rfl, rfl, rfl, rfl, rfl, rfl⟩

/--
  Theorem 2 (`pi_s5_individual_aggregation_monotone_and_associate_bounded`):
  For `individual` investors (`associateJointHolderCount >= 2`, `associateWrittenShareBps <= 10000`),
  `countedAssociateJointCents <= associateJointAccountPortfolioCents`, and
  `attributablePortfolioCents` is monotone non-decreasing in each of `ownPortfolioCents`,
  `familyJointAccountPortfolioCents`, `associateJointAccountPortfolioCents`, and
  `whollyOwnedIhcPortfolioCents`.
-/
theorem pi_s5_individual_aggregation_monotone_and_associate_bounded
    (inp : PiPlacementInput)
    (own2 fam2 assoc2 ihc2 : Cents)
    (hInd : inp.investorType = .individual)
    (hHolders : 2 ≤ inp.associateJointHolderCount)
    (hBps : inp.associateWrittenShareBps ≤ bpsDenominator)
    (hOwn : inp.ownPortfolioCents ≤ own2)
    (hFam : inp.familyJointAccountPortfolioCents ≤ fam2)
    (hAssoc : inp.associateJointAccountPortfolioCents ≤ assoc2)
    (hIhc : inp.whollyOwnedIhcPortfolioCents ≤ ihc2) :
    let r1 := evalPiPrivatePlacement inp
    let r2 := evalPiPrivatePlacement {
      inp with
      ownPortfolioCents := own2
      familyJointAccountPortfolioCents := fam2
      associateJointAccountPortfolioCents := assoc2
      whollyOwnedIhcPortfolioCents := ihc2
    }
    r1.countedAssociateJointCents ≤ inp.associateJointAccountPortfolioCents ∧
      r1.countedAssociateJointCents ≤ r2.countedAssociateJointCents ∧
      r1.attributablePortfolioCents ≤ r2.attributablePortfolioCents := by
  dsimp [evalPiPrivatePlacement, evalAttributablePortfolioCents, evalCountedAssociateJointCents]
  rw [hInd]
  dsimp
  have hBound :
      (if inp.hasAssociateWrittenShareAgreement then
        (inp.associateJointAccountPortfolioCents * inp.associateWrittenShareBps) / bpsDenominator
      else
        inp.associateJointAccountPortfolioCents / inp.associateJointHolderCount) ≤
        inp.associateJointAccountPortfolioCents := by
    cases inp.hasAssociateWrittenShareAgreement with
    | false =>
      dsimp
      exact div_le_self_of_ge_two
        inp.associateJointAccountPortfolioCents
        inp.associateJointHolderCount
        hHolders
    | true =>
      dsimp
      have hDen : 0 < bpsDenominator := by unfold bpsDenominator; omega
      exact mul_div_le_self_of_le
        inp.associateJointAccountPortfolioCents
        inp.associateWrittenShareBps
        bpsDenominator
        hDen
        hBps
  have hAssocMono :=
    individual_counted_assoc_monotone
      inp.hasAssociateWrittenShareAgreement
      inp.associateJointHolderCount
      inp.associateWrittenShareBps
      hAssoc
  refine ⟨hBound, hAssocMono, ?_⟩
  exact Nat.add_le_add (Nat.add_le_add (Nat.add_le_add hOwn hFam) hAssocMono) hIhc

/--
  Theorem 3 (`pi_s4_trust_corporation_requires_40m_assets_not_8m_portfolio`):
  For `investorType = .trustCorporation`, `piPortfolioThresholdCents = none`,
  `piTotalAssetsThresholdCents = some 4000000000`, and even an `ownPortfolioCents`
  above `800000000` (e.g. `3900000000`) leaves `isProfessionalInvestor = false`
  whenever `entityTotalAssetsCents < 4000000000`.
-/
theorem pi_s4_trust_corporation_requires_40m_assets_not_8m_portfolio
    (inp : PiPlacementInput)
    (hTrust : inp.investorType = .trustCorporation)
    (hBelow40m : inp.entityTotalAssetsCents < 4000000000) :
    let r := evalPiPrivatePlacement inp
    let rHighPortfolio := evalPiPrivatePlacement { inp with ownPortfolioCents := 3900000000 }
    r.piPortfolioThresholdCents = none ∧
      r.piTotalAssetsThresholdCents = some 4000000000 ∧
      r.isProfessionalInvestor = false ∧
      r.piQualificationLimb = "none" ∧
      800000000 < rHighPortfolio.attributablePortfolioCents ∧
      rHighPortfolio.isProfessionalInvestor = false ∧
      rHighPortfolio.piQualificationLimb = "none" := by
  have hNotGe : decide (totalAssetsThresholdCents ≤ inp.entityTotalAssetsCents) = false := by
    apply decide_eq_false
    unfold totalAssetsThresholdCents Cents at *
    omega
  have hGt8m : (800000000 : Nat) < 3900000000 := by
    omega
  dsimp [
    evalPiPrivatePlacement,
    evalPiPortfolioThresholdCents,
    evalPiTotalAssetsThresholdCents,
    evalAttributablePortfolioCents,
    evalPiQualification
  ]
  rw [hTrust]
  dsimp
  rw [hNotGe]
  dsimp
  exact ⟨rfl, rfl, rfl, rfl, hGt8m, rfl, rfl⟩

/--
  Theorem 4 (`pi_s6_pi_owned_ihc_qualifies_below_8m_and_40m`):
  For `investorType = .corporation` with
  `(isPrincipalInvestmentHoldingCorp && whollyOwnedByQualifiedPis) || whollyOwnsParentOrSubOfQualifiedCorpPi = true`,
  `isProfessionalInvestor = true` universally and even when `ownPortfolioCents = 0 ∧ entityTotalAssetsCents = 0`
  (where it qualifies specifically via `"cap571d_s6_pi_owned_ihc"`).
-/
theorem pi_s6_pi_owned_ihc_qualifies_below_8m_and_40m
    (inp : PiPlacementInput)
    (hCorp : inp.investorType = .corporation)
    (hIhcOrSub :
      ((inp.isPrincipalInvestmentHoldingCorp && inp.whollyOwnedByQualifiedPis) ||
        inp.whollyOwnsParentOrSubOfQualifiedCorpPi) = true) :
    let r := evalPiPrivatePlacement inp
    let rZero := evalPiPrivatePlacement {
      inp with
      ownPortfolioCents := 0
      entityTotalAssetsCents := 0
    }
    r.isProfessionalInvestor = true ∧
      rZero.attributablePortfolioCents = 0 ∧
      rZero.isProfessionalInvestor = true ∧
      rZero.piQualificationLimb = "cap571d_s6_pi_owned_ihc" := by
  have hZeroNot8m : decide (portfolioThresholdCents ≤ 0) = false := by
    apply decide_eq_false
    unfold portfolioThresholdCents Cents
    omega
  have hZeroNot40m : decide (totalAssetsThresholdCents ≤ 0) = false := by
    apply decide_eq_false
    unfold totalAssetsThresholdCents Cents
    omega
  dsimp [evalPiPrivatePlacement, evalAttributablePortfolioCents, evalPiQualification]
  rw [hCorp]
  dsimp
  rw [hIhcOrSub, hZeroNot8m, hZeroNot40m]
  dsimp
  constructor
  · cases decide (portfolioThresholdCents ≤ inp.ownPortfolioCents) with
    | true => rfl
    | false =>
      cases decide (totalAssetsThresholdCents ≤ inp.entityTotalAssetsCents) with
      | true => rfl
      | false => rfl
  · exact ⟨rfl, rfl, rfl⟩

/--
  Theorem 5 (`cap32_sch17_pi_only_implies_max50_and_zero_offer_excluded`):
  When `evaluatePrivatePlacement = true`, `nonPiOfferees12mCount = 0` matches both
  `"pi_only"` and `"max_50_offerees"` (`prospectusExempt = true`), any match of `"pi_only"`
  implies `"max_50_offerees"`, whereas `totalOfferConsideration12mCents = 0` never triggers
  `"max_5m_total_offer"`.
-/
theorem cap32_sch17_pi_only_implies_max50_and_zero_offer_excluded
    (inp : PiPlacementInput)
    (hEval : inp.evaluatePrivatePlacement = true) :
    let r := evalPiPrivatePlacement inp
    (inp.nonPiOfferees12mCount = 0 →
      "pi_only" ∈ r.matchedSch17SafeHarbours ∧
        "max_50_offerees" ∈ r.matchedSch17SafeHarbours ∧
        r.prospectusExempt = true) ∧
      ("pi_only" ∈ r.matchedSch17SafeHarbours →
        "max_50_offerees" ∈ r.matchedSch17SafeHarbours) ∧
      (inp.totalOfferConsideration12mCents = 0 →
        "max_5m_total_offer" ∉ r.matchedSch17SafeHarbours) := by
  have hZeroOfferFalse :
      decide (0 < 0 ∧ 0 ≤ sch17MaxTotalOffer12mCents) = false := by
    apply decide_eq_false
    omega
  dsimp [evalPiPrivatePlacement, evalMatchedSch17SafeHarbours]
  rw [hEval]
  dsimp
  refine ⟨?_, ?_, ?_⟩
  · intro hZero
    rw [hZero]
    simp
  · intro hMem
    cases hEq0 : (inp.nonPiOfferees12mCount == 0) with
    | true =>
      have hZero : inp.nonPiOfferees12mCount = 0 := eq_of_beq hEq0
      rw [hZero]
      simp
    | false =>
      rw [hEq0] at hMem
      dsimp at hMem
      exfalso
      cases decide (inp.nonPiOfferees12mCount ≤ sch17MaxNonPiOfferees12m) <;>
        cases decide (sch17MinDenominationCents ≤ inp.minSubscriptionPerInvestorCents) <;>
        cases decide (0 < inp.totalOfferConsideration12mCents ∧
          inp.totalOfferConsideration12mCents ≤ sch17MaxTotalOffer12mCents) <;>
        simp at hMem
  · intro hOfferZero
    rw [hOfferZero]
    rw [hZeroOfferFalse]
    cases (inp.nonPiOfferees12mCount == 0) <;>
      cases decide (inp.nonPiOfferees12mCount ≤ sch17MaxNonPiOfferees12m) <;>
      cases decide (sch17MinDenominationCents ≤ inp.minSubscriptionPerInvestorCents) <;>
      simp

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

/-- Canonical full Lean theorem identifiers emitted in Proof-Carrying JSON receipts. -/
def piPlacementLeanTheorems : List String := [
  "HKRules.Rules.SFC.PiPrivatePlacement.pi_real_estate_equity_strictly_excluded",
  "HKRules.Rules.SFC.PiPrivatePlacement.pi_s5_individual_aggregation_monotone_and_associate_bounded",
  "HKRules.Rules.SFC.PiPrivatePlacement.pi_s4_trust_corporation_requires_40m_assets_not_8m_portfolio",
  "HKRules.Rules.SFC.PiPrivatePlacement.pi_s6_pi_owned_ihc_qualifies_below_8m_and_40m",
  "HKRules.Rules.SFC.PiPrivatePlacement.cap32_sch17_pi_only_implies_max50_and_zero_offer_excluded"
]

/--
  CLI evaluator matching:
  `hk-rules pi-placement <assessment_date> <investor_type> <own_cents> <re_cents> <family_joint_cents> <assoc_joint_cents> <assoc_holders> <written_bps> <ihc_cents> <entity_assets_cents> <flags_mask> <non_pi_offerees_12m> <min_sub_cents> <total_offer_12m_cents>`
  where `flags_mask` bits `0..4` encode:
  - bit 0 (`1`): `has_associate_written_share_agreement`
  - bit 1 (`2`): `is_principal_investment_holding_corp`
  - bit 2 (`4`): `wholly_owned_by_qualified_pis`
  - bit 3 (`8`): `wholly_owns_parent_or_sub_of_qualified_corp_pi`
  - bit 4 (`16`): `evaluate_private_placement`
-/
def evalPiPlacementCli
    (dateStr invTypeStr ownStr reStr famStr assocStr holdersStr writtenBpsStr
      ihcStr assetsStr flagsStr nonPiCntStr minSubStr totalOfferStr : String) :
    Except String String := do
  let assessmentDt ← parseIsoStrict "assessment_date" dateStr
  let invType ←
    match parseInvestorType invTypeStr with
    | some t => .ok t
    | none => .error s!"Unsupported investor_type: {invTypeStr}"
  let ownCents ← parseNatStrict "own_portfolio_cents" ownStr
  let reCents ← parseNatStrict "real_estate_net_equity_cents" reStr
  let famCents ← parseNatStrict "family_joint_account_portfolio_cents" famStr
  let assocCents ← parseNatStrict "associate_joint_account_portfolio_cents" assocStr
  let holders ← parseNatStrict "associate_joint_holder_count" holdersStr
  let writtenBps ← parseNatStrict "associate_written_share_bps" writtenBpsStr
  let ihcCents ← parseNatStrict "wholly_owned_ihc_portfolio_cents" ihcStr
  let assetsCents ← parseNatStrict "entity_total_assets_cents" assetsStr
  let flags ← parseNatStrict "flags_mask" flagsStr
  if flags > 31 then
    .error s!"flags_mask out of range (expected 0..31): {flags}"
  let hasWritten := (flags &&& 1) != 0
  let isPrincipalIhc := (flags &&& 2) != 0
  let whollyOwnedByPis := (flags &&& 4) != 0
  let whollyOwnsParentOrSub := (flags &&& 8) != 0
  let evalPlacement := (flags &&& 16) != 0
  let nonPiCnt ← parseNatStrict "non_pi_offerees_12m_count" nonPiCntStr
  let minSubCents ← parseNatStrict "min_subscription_per_investor_cents" minSubStr
  let totalOfferCents ← parseNatStrict "total_offer_consideration_12m_cents" totalOfferStr
  let inp : PiPlacementInput := {
    assessmentDate := assessmentDt
    investorType := invType
    ownPortfolioCents := ownCents
    realEstateNetEquityCents := reCents
    familyJointAccountPortfolioCents := famCents
    associateJointAccountPortfolioCents := assocCents
    associateJointHolderCount := holders
    hasAssociateWrittenShareAgreement := hasWritten
    associateWrittenShareBps := writtenBps
    whollyOwnedIhcPortfolioCents := ihcCents
    entityTotalAssetsCents := assetsCents
    isPrincipalInvestmentHoldingCorp := isPrincipalIhc
    whollyOwnedByQualifiedPis := whollyOwnedByPis
    whollyOwnsParentOrSubOfQualifiedCorpPi := whollyOwnsParentOrSub
    evaluatePrivatePlacement := evalPlacement
    nonPiOfferees12mCount := nonPiCnt
    minSubscriptionPerInvestorCents := minSubCents
    totalOfferConsideration12mCents := totalOfferCents
  }
  validatePiPlacementInput inp
  let r := evalPiPrivatePlacement inp
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr piPlacementRuleId),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (piPlacementLeanTheorems.map jStr)),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("investor_type", jStr r.investorType.toSlug),
    ("real_estate_excluded_from_portfolio", jBool r.realEstateExcludedFromPortfolio),
    ("counted_associate_joint_cents", jNat r.countedAssociateJointCents),
    ("attributable_portfolio_cents", jNat r.attributablePortfolioCents),
    ("pi_portfolio_threshold_cents", jOptNat r.piPortfolioThresholdCents),
    ("pi_total_assets_threshold_cents", jOptNat r.piTotalAssetsThresholdCents),
    ("is_professional_investor", jBool r.isProfessionalInvestor),
    ("pi_qualification_limb", jStr r.piQualificationLimb),
    ("prospectus_exempt", jBool r.prospectusExempt),
    ("matched_sch17_safe_harbours", jArr (r.matchedSch17SafeHarbours.map jStr))
  ])

end HKRules.Rules.SFC.PiPrivatePlacement
