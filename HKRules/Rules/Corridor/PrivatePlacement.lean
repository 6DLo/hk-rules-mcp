/-
  HKRules.Rules.Corridor.PrivatePlacement
  Clean-room formalization of the HK + SG + US Cross-Border Private Placement &
  Investor Qualification Corridor:
  - HK leg: delegates directly to `HKRules.Rules.SFC.PiPrivatePlacement`
    (Cap. 571D ss.3-7 & Cap. 32 Seventeenth Schedule Part 1 ss.1-4)
  - SG leg: SFA s.4A strict >S$2M NPA / >S$1M NFA / >=S$300k income,
    S$1M primary residence net equity cap, 2024-10-04 MAS 50% haircut & S$200k DPT cap,
    mandatory opt-in (all joint holders for joint accounts), and ss.272A/272B/275 exemptions
  - US leg: 17 CFR 230.501(a) strict >US$1M net worth with 60-day non-acquisition
    mortgage clawback (no double counting), strict >US$200k/>US$300k two-year income,
    Series 7/65/82 vs non-designated CFA/CPA, entity/trust >US$5M formed-for gate,
    and Rule 506(b) 35-purchaser/90d vs Rule 506(c) verification gates.

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money
import HKRules.Rules.SFC.PiPrivatePlacement

namespace HKRules.Rules.Corridor.PrivatePlacement

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money
open HKRules.Rules.SFC.PiPrivatePlacement (
  InvestorType
  PiPlacementInput
  PiPlacementResult
  bpsDenominator
  cap571dCutoffDate
  evalPiPrivatePlacement
  piPlacementLeanTheorems
  piPlacementRuleId
  validatePiPlacementInput
)

/-! ## Statutory Constants -/

def corridorRuleId : String := "corridor.hk_sg_us.private_placement"
def corridorRegime : String := "corridor_hk_cap571d_sg_sfa_us_regd"
def maxIntBound : Nat := 1000000000000000

def sgDptHaircutEffectiveDate : YMD := { year := 2024, month := 10, day := 4 }
def sgIndividualIncome12mMinCents : Cents := 30000000
def sgIndividualNpaStrictFloorCents : Cents := 200000000
def sgPrimaryResidenceNetEquityCapCents : Cents := 100000000
def sgIndividualNfaStrictFloorCents : Cents := 100000000
def sgEntityOrTrustNetAssetsStrictFloorCents : Cents := 1000000000
def sgDptKeepAfterHaircutBps : Nat := 5000
def sgDptNpaCapCents : Cents := 20000000
def sgS272aSmallOfferMax12mCents : Cents := 500000000
def sgS272bMaxOfferees12m : Nat := 50
def sgMaxOfferees12m : Nat := 1000000

def usIndividualNetWorthStrictFloorCents : Cents := 100000000
def usIndividualIncomeSoloStrictFloorCents : Cents := 20000000
def usIndividualIncomeJointStrictFloorCents : Cents := 30000000
def usEntityOrTrustAssetsStrictFloorCents : Cents := 500000000
def usRule506bMaxNonAccreditedPurchasers90d : Nat := 35
def usMaxOtherNonAccredited90d : Nat := 100000

def corridorLeanTheorems : List String := [
  "HKRules.Rules.Corridor.PrivatePlacement.sg_dpt_haircut_and_cap_after_cutoff",
  "HKRules.Rules.Corridor.PrivatePlacement.sg_primary_residence_capped_and_npa_decomposed",
  "HKRules.Rules.Corridor.PrivatePlacement.sg_individual_threshold_comparators_exact",
  "HKRules.Rules.Corridor.PrivatePlacement.sg_effective_ai_requires_opt_in_and_all_joint_holders",
  "HKRules.Rules.Corridor.PrivatePlacement.sg_public_ad_blocks_all_and_s272b_requires_offerees",
  "HKRules.Rules.Corridor.PrivatePlacement.us_residence_debt_deduction_no_double_count",
  "HKRules.Rules.Corridor.PrivatePlacement.us_individual_nw_strict_and_credential_gating",
  "HKRules.Rules.Corridor.PrivatePlacement.us_entity_and_trust_formed_for_gate",
  "HKRules.Rules.Corridor.PrivatePlacement.us_rule506b_purchaser_cap_exact",
  "HKRules.Rules.Corridor.PrivatePlacement.us_rule506c_requires_zero_non_acc_and_valid_verification",
  "HKRules.Rules.Corridor.PrivatePlacement.corridor_all_three_exempt_iff_every_leg_exempt",
  "HKRules.Rules.Corridor.PrivatePlacement.corridor_hk_real_estate_strictly_excluded"
]

/-! ## Singapore Leg Types & Evaluator (SFA s.4A & ss.272A/272B/275) -/

inductive SgInvestorType where
  | individual
  | corporation
  | trust
  | otherEntity
  deriving Repr, DecidableEq

def SgInvestorType.toSlug : SgInvestorType → String
  | .individual => "individual"
  | .corporation => "corporation"
  | .trust => "trust"
  | .otherEntity => "other_entity"

private def parseSgInvestorType : String → Option SgInvestorType
  | "individual" => some .individual
  | "corporation" => some .corporation
  | "trust" => some .trust
  | "other_entity" => some .otherEntity
  | _ => none

structure SgInput where
  assessmentDate : YMD
  investorType : SgInvestorType
  netFinancialAssetsCents : Cents
  otherNonFinancialNetAssetsCents : Cents
  primaryResidenceNetEquityCents : Cents
  dptMarketValueCents : Cents
  masRegulatedStablecoinCents : Cents
  annualIncome12mCents : Cents
  entityOrTrustNetAssetsCents : Cents
  optedIn : Bool
  isJointAccount : Bool
  allJointHoldersOptedIn : Bool
  totalOfferees12m? : Option Nat
  totalPurchasers12m? : Option Nat
  allOtherOffereesEffectiveAi : Bool
  totalOfferSize12mCents : Cents
  isPersonalPreidentifiedOffer : Bool
  hasPublicAdvertisement : Bool
  deriving Repr, DecidableEq

structure SgResult where
  assessmentDate : YMD
  meetsFinancialThreshold : Bool
  isEffectiveAccreditedInvestor : Bool
  aiQualifyingRoutes : List String
  countedNpaCents : Cents
  countedNfaCents : Cents
  countedDptCents : Cents
  offereesCountedNotPurchasers : Bool
  prospectusExempt : Bool
  matchedSfaExemptions : List String
  deriving Repr, DecidableEq

def evalSgLeg (inp : SgInput) : SgResult :=
  let cappedRes := min inp.primaryResidenceNetEquityCents sgPrimaryResidenceNetEquityCapCents
  let countedDpt :=
    if inp.assessmentDate.toKey ≥ sgDptHaircutEffectiveDate.toKey then
      min ((inp.dptMarketValueCents * sgDptKeepAfterHaircutBps) / bpsDenominator) sgDptNpaCapCents
    else
      inp.dptMarketValueCents
  let countedNfa := inp.netFinancialAssetsCents + inp.masRegulatedStablecoinCents
  let countedNpa := countedNfa + inp.otherNonFinancialNetAssetsCents + cappedRes + countedDpt
  let routes : List String :=
    match inp.investorType with
    | .individual =>
      (if countedNpa > sgIndividualNpaStrictFloorCents then ["sfa_s4a_npa_gt_2m_sgd"] else []) ++
      (if countedNfa > sgIndividualNfaStrictFloorCents then ["sfa_s4a_nfa_gt_1m_sgd"] else []) ++
      (if inp.annualIncome12mCents ≥ sgIndividualIncome12mMinCents then ["sfa_s4a_income_gte_300k_sgd"] else [])
    | other =>
      if inp.entityOrTrustNetAssetsCents > sgEntityOrTrustNetAssetsStrictFloorCents then
        [s!"sfa_s4a_{other.toSlug}_net_assets_gt_10m_sgd"]
      else []
  let meetsFinancial := !routes.isEmpty
  let optInValid := inp.optedIn && (if inp.isJointAccount then inp.allJointHoldersOptedIn else true)
  let isEffectiveAi := meetsFinancial && optInValid
  let exemptRoutes : List String :=
    if inp.hasPublicAdvertisement then []
    else
      (if isEffectiveAi && inp.allOtherOffereesEffectiveAi then ["sfa_s275_accredited_only"] else []) ++
      (match inp.totalOfferees12m? with
        | some off => if off ≤ sgS272bMaxOfferees12m then ["sfa_s272b_max_50_offerees"] else []
        | none => []) ++
      (if inp.isPersonalPreidentifiedOffer &&
          decide (0 < inp.totalOfferSize12mCents ∧ inp.totalOfferSize12mCents ≤ sgS272aSmallOfferMax12mCents) then
        ["sfa_s272a_small_offer_max_5m"]
      else [])
  let offereesNotPurchasers :=
    match inp.totalOfferees12m?, inp.totalPurchasers12m? with
    | some off, some pur => decide (off > sgS272bMaxOfferees12m ∧ sgS272bMaxOfferees12m ≥ pur)
    | _, _ => false
  {
    assessmentDate := inp.assessmentDate
    meetsFinancialThreshold := meetsFinancial
    isEffectiveAccreditedInvestor := isEffectiveAi
    aiQualifyingRoutes := routes
    countedNpaCents := countedNpa
    countedNfaCents := countedNfa
    countedDptCents := countedDpt
    offereesCountedNotPurchasers := offereesNotPurchasers
    prospectusExempt := !exemptRoutes.isEmpty
    matchedSfaExemptions := exemptRoutes
  }

/-! ## US Leg Types & Evaluator (17 CFR 230.501(a) & 506(b)/(c)) -/

inductive UsInvestorType where
  | individual
  | entity
  | trust
  deriving Repr, DecidableEq

private def parseUsInvestorType : String → Option UsInvestorType
  | "individual" => some .individual
  | "entity" => some .entity
  | "trust" => some .trust
  | _ => none

inductive UsCredential where
  | none
  | series7
  | series65
  | series82
  | cfaOrCpa
  | other
  deriving Repr, DecidableEq

def UsCredential.toSlug : UsCredential → String
  | .none => "none"
  | .series7 => "series_7"
  | .series65 => "series_65"
  | .series82 => "series_82"
  | .cfaOrCpa => "cfa_or_cpa"
  | .other => "other"

def UsCredential.isDesignated : UsCredential → Bool
  | .series7 | .series65 | .series82 => true
  | _ => false

private def parseUsCredential : String → Option UsCredential
  | "none" => some .none
  | "series_7" => some .series7
  | "series_65" => some .series65
  | "series_82" => some .series82
  | "cfa_or_cpa" => some .cfaOrCpa
  | "other" => some .other
  | _ => none

inductive UsVerificationMethod where
  | selfCertificationOnly
  | rule506cTaxOrBrokerageDocs
  | rule506cCpaAttorneyBdIaLetter
  deriving Repr, DecidableEq

private def parseUsVerificationMethod : String → Option UsVerificationMethod
  | "self_certification_only" => some .selfCertificationOnly
  | "rule506c_tax_or_brokerage_docs" => some .rule506cTaxOrBrokerageDocs
  | "rule506c_cpa_attorney_bd_ia_letter" => some .rule506cCpaAttorneyBdIaLetter
  | _ => none

structure UsInput where
  investorType : UsInvestorType
  nonResidenceAssetsCents : Cents
  nonResidenceLiabilitiesCents : Cents
  primaryResidenceFmvCents : Cents
  primaryResidenceMortgageCents : Cents
  mortgageIncurredWithin60dNonAcquisitionCents : Cents
  incomeYear1Cents : Cents
  incomeYear2Cents : Cents
  isJointIncomeWithSpouseBothYears : Bool
  expectsCurrentYearIncomeThreshold : Bool
  credential : UsCredential
  credentialInGoodStanding : Bool
  isKnowledgeableEmployeeOfPrivateFund : Bool
  entityOrTrustAssetsCents : Cents
  formedForSpecificOffering : Bool
  allEquityOwnersAccredited : Bool
  trustDirectedBySophisticatedPerson : Bool
  usesGeneralSolicitation : Bool
  otherNonAccreditedPurchasers90d : Nat
  allNonAccreditedPurchasersSophisticated : Bool
  verificationMethod : UsVerificationMethod
  deriving Repr, DecidableEq

structure UsResult where
  isAccreditedInvestor : Bool
  accreditedRoutes : List String
  countedNetWorthCents : Int
  residenceDebtDeductionCents : Cents
  totalNonAccreditedPurchasers90d : Nat
  regD506Exempt : Bool
  matchedRegDExemptions : List String
  deriving Repr, DecidableEq

def evalUsLeg (inp : UsInput) : UsResult :=
  let priorResMtg := inp.primaryResidenceMortgageCents - inp.mortgageIncurredWithin60dNonAcquisitionCents
  let residenceDebtDeduction :=
    (inp.primaryResidenceMortgageCents - inp.primaryResidenceFmvCents) +
    (min inp.primaryResidenceMortgageCents inp.primaryResidenceFmvCents - priorResMtg)
  let countedNw : Int :=
    (inp.nonResidenceAssetsCents : Int) -
    (inp.nonResidenceLiabilitiesCents : Int) -
    (residenceDebtDeduction : Int)
  let incFloor : Cents :=
    if inp.isJointIncomeWithSpouseBothYears then usIndividualIncomeJointStrictFloorCents
    else usIndividualIncomeSoloStrictFloorCents
  let routes : List String :=
    match inp.investorType with
    | .individual =>
      (if countedNw > (usIndividualNetWorthStrictFloorCents : Int) then
        ["rule501_a_5_net_worth_gt_1m_usd"]
      else []) ++
      (if inp.expectsCurrentYearIncomeThreshold &&
          decide (inp.incomeYear1Cents > incFloor ∧ inp.incomeYear2Cents > incFloor) then
        ["rule501_a_6_two_year_income"]
      else []) ++
      (if inp.credential.isDesignated && inp.credentialInGoodStanding then
        [s!"rule501_a_10_{inp.credential.toSlug}"]
      else []) ++
      (if inp.isKnowledgeableEmployeeOfPrivateFund then
        ["rule501_a_11_knowledgeable_employee"]
      else [])
    | .entity =>
      (if !inp.formedForSpecificOffering &&
          decide (inp.entityOrTrustAssetsCents > usEntityOrTrustAssetsStrictFloorCents) then
        ["rule501_a_3_or_9_assets_gt_5m_usd"]
      else []) ++
      (if inp.allEquityOwnersAccredited then
        ["rule501_a_8_all_owners_accredited"]
      else [])
    | .trust =>
      if !inp.formedForSpecificOffering &&
          inp.trustDirectedBySophisticatedPerson &&
          decide (inp.entityOrTrustAssetsCents > usEntityOrTrustAssetsStrictFloorCents) then
        ["rule501_a_7_trust_gt_5m_usd"]
      else []
  let isAcc := !routes.isEmpty
  let totalNonAcc90d := inp.otherNonAccreditedPurchasers90d + (if isAcc then 0 else 1)
  let verifValid :=
    inp.verificationMethod != .selfCertificationOnly &&
    (inp.verificationMethod != .rule506cTaxOrBrokerageDocs || inp.investorType == .individual)
  let exemptRoutes : List String :=
    if !inp.usesGeneralSolicitation then
      if totalNonAcc90d == 0 ||
          (decide (totalNonAcc90d ≤ usRule506bMaxNonAccreditedPurchasers90d) &&
            inp.allNonAccreditedPurchasersSophisticated) then
        ["rule506b_private_offering"]
      else []
    else if totalNonAcc90d == 0 && verifValid then
      ["rule506c_verified_general_solicitation"]
    else []
  {
    isAccreditedInvestor := isAcc
    accreditedRoutes := routes
    countedNetWorthCents := countedNw
    residenceDebtDeductionCents := residenceDebtDeduction
    totalNonAccreditedPurchasers90d := totalNonAcc90d
    regD506Exempt := !exemptRoutes.isEmpty
    matchedRegDExemptions := exemptRoutes
  }

/-! ## Composite Corridor Types & Evaluator -/

structure CorridorInput where
  hk : PiPlacementInput
  sg : SgInput
  us : UsInput
  deriving Repr, DecidableEq

structure CorridorResult where
  qualifiedInvestorJurisdictions : List String
  qualifiedInvestorJurisdictionCount : Nat
  qualifiedOfferingJurisdictions : List String
  qualifiedOfferingJurisdictionCount : Nat
  canMarketAllThreeAsExempt : Bool
  hk : PiPlacementResult
  sg : SgResult
  us : UsResult
  deriving Repr, DecidableEq

def evalCorridorPrivatePlacement (inp : CorridorInput) : CorridorResult :=
  let hkRes := evalPiPrivatePlacement inp.hk
  let sgRes := evalSgLeg inp.sg
  let usRes := evalUsLeg inp.us
  let qualInv :=
    (if hkRes.isProfessionalInvestor then ["HK"] else []) ++
    (if sgRes.isEffectiveAccreditedInvestor then ["SG"] else []) ++
    (if usRes.isAccreditedInvestor then ["US"] else [])
  let qualOff :=
    (if hkRes.prospectusExempt then ["HK"] else []) ++
    (if sgRes.prospectusExempt then ["SG"] else []) ++
    (if usRes.regD506Exempt then ["US"] else [])
  {
    qualifiedInvestorJurisdictions := qualInv
    qualifiedInvestorJurisdictionCount := qualInv.length
    qualifiedOfferingJurisdictions := qualOff
    qualifiedOfferingJurisdictionCount := qualOff.length
    canMarketAllThreeAsExempt := qualOff.length == 3
    hk := hkRes
    sg := sgRes
    us := usRes
  }

/-! ## Constructive Kernel Theorems -/

private theorem half_bps_div_le (x : Nat) : 2 * ((x * 5000) / 10000) ≤ x := by
  omega

/-- SG DPT valuation applies the 50% haircut and S$200,000 cap on and after 2024-10-04,
    and counts full market value prior to that cutoff. -/
theorem sg_dpt_haircut_and_cap_after_cutoff (inp : SgInput) :
    let r := evalSgLeg inp
    (inp.assessmentDate.toKey ≥ sgDptHaircutEffectiveDate.toKey →
      r.countedDptCents =
        min ((inp.dptMarketValueCents * sgDptKeepAfterHaircutBps) / bpsDenominator) sgDptNpaCapCents ∧
      r.countedDptCents ≤ sgDptNpaCapCents ∧
      2 * r.countedDptCents ≤ inp.dptMarketValueCents) ∧
    (inp.assessmentDate.toKey < sgDptHaircutEffectiveDate.toKey →
      r.countedDptCents = inp.dptMarketValueCents) := by
  unfold evalSgLeg
  dsimp only
  refine ⟨?_, ?_⟩
  · intro hGe
    have hDpt : (if inp.assessmentDate.toKey ≥ sgDptHaircutEffectiveDate.toKey then
        min ((inp.dptMarketValueCents * sgDptKeepAfterHaircutBps) / bpsDenominator) sgDptNpaCapCents
      else inp.dptMarketValueCents) =
      min ((inp.dptMarketValueCents * sgDptKeepAfterHaircutBps) / bpsDenominator) sgDptNpaCapCents :=
      ite_eq_left hGe
    rw [hDpt]
    refine ⟨rfl, Nat.min_le_right _ _, ?_⟩
    have hMinLe : min ((inp.dptMarketValueCents * sgDptKeepAfterHaircutBps) / bpsDenominator) sgDptNpaCapCents ≤
        (inp.dptMarketValueCents * sgDptKeepAfterHaircutBps) / bpsDenominator :=
      Nat.min_le_left _ _
    have hHalf : 2 * ((inp.dptMarketValueCents * sgDptKeepAfterHaircutBps) / bpsDenominator) ≤
        inp.dptMarketValueCents := half_bps_div_le inp.dptMarketValueCents
    exact Nat.le_trans (Nat.mul_le_mul_left 2 hMinLe) hHalf
  · intro hLt
    have hNotGe : ¬ (inp.assessmentDate.toKey ≥ sgDptHaircutEffectiveDate.toKey) := by omega
    exact ite_eq_right hNotGe

/-- SG counted NFA sums liquid financial assets and MAS-regulated stablecoins, and counted NPA
    caps primary residence net equity at S$1,000,000. -/
theorem sg_primary_residence_capped_and_npa_decomposed (inp : SgInput) :
    let r := evalSgLeg inp
    r.countedNfaCents = inp.netFinancialAssetsCents + inp.masRegulatedStablecoinCents ∧
      r.countedNpaCents =
        r.countedNfaCents +
        inp.otherNonFinancialNetAssetsCents +
        min inp.primaryResidenceNetEquityCents sgPrimaryResidenceNetEquityCapCents +
        r.countedDptCents ∧
      r.countedNpaCents ≤
        r.countedNfaCents +
        inp.otherNonFinancialNetAssetsCents +
        sgPrimaryResidenceNetEquityCapCents +
        r.countedDptCents := by
  unfold evalSgLeg
  dsimp only
  refine ⟨rfl, rfl, ?_⟩
  have hCap := Nat.min_le_right inp.primaryResidenceNetEquityCents sgPrimaryResidenceNetEquityCapCents
  exact Nat.add_le_add_right (Nat.add_le_add_left hCap _) _

/-- SG individual SFA s.4A routes enforce strict `>` on NPA (>S$2M) and NFA (>S$1M),
    and inclusive `>=` on 12-month income (>=S$300k). -/
theorem sg_individual_threshold_comparators_exact (inp : SgInput)
    (hInd : inp.investorType = .individual) :
    let r := evalSgLeg inp
    ("sfa_s4a_npa_gt_2m_sgd" ∈ r.aiQualifyingRoutes ↔ sgIndividualNpaStrictFloorCents < r.countedNpaCents) ∧
    ("sfa_s4a_nfa_gt_1m_sgd" ∈ r.aiQualifyingRoutes ↔ sgIndividualNfaStrictFloorCents < r.countedNfaCents) ∧
    ("sfa_s4a_income_gte_300k_sgd" ∈ r.aiQualifyingRoutes ↔ sgIndividualIncome12mMinCents ≤ inp.annualIncome12mCents) := by
  unfold evalSgLeg
  simp only [hInd, List.mem_append, gt_iff_lt, ge_iff_le]
  refine ⟨?_, ?_, ?_⟩
  · split <;> split <;> split <;> simp_all
  · split <;> split <;> split <;> simp_all
  · split <;> split <;> split <;> simp_all

/-- SG effective Accredited Investor status requires both meeting a financial threshold and
    explicit opt-in (including all joint holders when `isJointAccount = true`). -/
theorem sg_effective_ai_requires_opt_in_and_all_joint_holders (inp : SgInput) :
    let r := evalSgLeg inp
    r.isEffectiveAccreditedInvestor = true ↔
      r.meetsFinancialThreshold = true ∧
      inp.optedIn = true ∧
      (inp.isJointAccount = true → inp.allJointHoldersOptedIn = true) := by
  unfold evalSgLeg
  dsimp only
  cases inp.optedIn <;> cases inp.isJointAccount <;> cases inp.allJointHoldersOptedIn <;> simp

/-- In SG, public advertising blocks every prospectus exemption; without advertising,
    each of s.275, s.272B (requiring an explicit offeree count ≤ 50), and s.272A
    (requiring personal pre-identified offer and 0 < offer size ≤ S$5M) holds iff its gate is met. -/
theorem sg_public_ad_blocks_all_and_s272b_requires_offerees (inp : SgInput) :
    let r := evalSgLeg inp
    (inp.hasPublicAdvertisement = true →
      r.prospectusExempt = false ∧ r.matchedSfaExemptions = []) ∧
    (inp.hasPublicAdvertisement = false →
      ("sfa_s272b_max_50_offerees" ∈ r.matchedSfaExemptions ↔
        ∃ off, inp.totalOfferees12m? = some off ∧ off ≤ sgS272bMaxOfferees12m) ∧
      ("sfa_s275_accredited_only" ∈ r.matchedSfaExemptions ↔
        r.isEffectiveAccreditedInvestor = true ∧ inp.allOtherOffereesEffectiveAi = true) ∧
      ("sfa_s272a_small_offer_max_5m" ∈ r.matchedSfaExemptions ↔
        inp.isPersonalPreidentifiedOffer = true ∧
        0 < inp.totalOfferSize12mCents ∧
        inp.totalOfferSize12mCents ≤ sgS272aSmallOfferMax12mCents)) := by
  unfold evalSgLeg
  dsimp only
  cases hAd : inp.hasPublicAdvertisement
  · simp only [Bool.false_eq_true, ↓reduceIte, forall_const]
    cases hOff : inp.totalOfferees12m? with
    | none =>
      refine ⟨?_, ?_, ?_⟩
      · split <;> split <;> simp_all
      · split <;> split <;> simp_all
      · split <;> split <;> simp_all
    | some off =>
      refine ⟨?_, ?_, ?_⟩
      · split <;> split <;> split <;> simp_all
      · split <;> split <;> split <;> simp_all
      · split <;> split <;> split <;> simp_all
  · simp

private theorem res_debt_deduction_nat (fmv mtg inc : Nat) (hBound : inc ≤ mtg) :
    let ded := (mtg - fmv) + (min mtg fmv - (mtg - inc))
    ded ≤ mtg ∧
    (mtg ≤ fmv → ded = inc) ∧
    (fmv ≤ mtg - inc → ded = mtg - fmv) := by
  dsimp only
  refine ⟨by omega, ?_, ?_⟩ <;> (intro h; omega)

/-- US primary residence debt deduction never double-counts 60-day cash-out refi debt:
    it is bounded by total mortgage, equals the 60-day increase when equity is non-negative,
    and equals only the excess over FMV when already underwater prior to the 60-day increase. -/
theorem us_residence_debt_deduction_no_double_count (inp : UsInput)
    (hBound : inp.mortgageIncurredWithin60dNonAcquisitionCents ≤ inp.primaryResidenceMortgageCents) :
    let r := evalUsLeg inp
    r.residenceDebtDeductionCents ≤ inp.primaryResidenceMortgageCents ∧
    r.residenceDebtDeductionCents =
      (inp.primaryResidenceMortgageCents - inp.primaryResidenceFmvCents) +
      (min inp.primaryResidenceMortgageCents inp.primaryResidenceFmvCents -
        (inp.primaryResidenceMortgageCents - inp.mortgageIncurredWithin60dNonAcquisitionCents)) ∧
    r.countedNetWorthCents =
      (inp.nonResidenceAssetsCents : Int) -
      (inp.nonResidenceLiabilitiesCents : Int) -
      (r.residenceDebtDeductionCents : Int) ∧
    (inp.primaryResidenceMortgageCents ≤ inp.primaryResidenceFmvCents →
      r.residenceDebtDeductionCents = inp.mortgageIncurredWithin60dNonAcquisitionCents) ∧
    (inp.primaryResidenceFmvCents ≤
        inp.primaryResidenceMortgageCents - inp.mortgageIncurredWithin60dNonAcquisitionCents →
      r.residenceDebtDeductionCents = inp.primaryResidenceMortgageCents - inp.primaryResidenceFmvCents) := by
  unfold evalUsLeg
  dsimp only
  have ⟨hLe, hEq, hUnder⟩ :=
    res_debt_deduction_nat
      inp.primaryResidenceFmvCents
      inp.primaryResidenceMortgageCents
      inp.mortgageIncurredWithin60dNonAcquisitionCents
      hBound
  exact ⟨hLe, rfl, rfl, hEq, hUnder⟩

/-- US individual Rule 501(a) enforces strict `>` on net worth (>US$1M) and recognizes only
    designated credentials (Series 7, 65, 82) in good standing, never `none`, `cfa_or_cpa`, or `other`. -/
theorem us_individual_nw_strict_and_credential_gating (inp : UsInput)
    (hInd : inp.investorType = .individual) :
    let r := evalUsLeg inp
    ("rule501_a_5_net_worth_gt_1m_usd" ∈ r.accreditedRoutes ↔
      (usIndividualNetWorthStrictFloorCents : Int) < r.countedNetWorthCents) ∧
    (inp.credential.isDesignated = true →
      (s!"rule501_a_10_{inp.credential.toSlug}" ∈ r.accreditedRoutes ↔
        inp.credentialInGoodStanding = true)) ∧
    (inp.credential.isDesignated = false →
      s!"rule501_a_10_{inp.credential.toSlug}" ∉ r.accreditedRoutes) := by
  unfold evalUsLeg
  simp only [hInd, List.mem_append, gt_iff_lt]
  refine ⟨?_, ?_, ?_⟩
  · cases inp.credential <;> split <;> split <;> split <;> split <;>
      simp_all [UsCredential.toSlug, UsCredential.isDesignated, toString] <;> decide
  · intro hDes
    cases hC : inp.credential <;> simp [UsCredential.isDesignated] at hDes <;>
      cases hG : inp.credentialInGoodStanding <;>
      split <;> split <;> split <;>
      simp_all [UsCredential.toSlug, UsCredential.isDesignated, toString] <;> decide
  · intro hNon
    cases hC : inp.credential <;> simp [UsCredential.isDesignated] at hNon <;>
      split <;> split <;> split <;>
      simp_all [UsCredential.toSlug, UsCredential.isDesignated, toString] <;> decide

/-- US entity and trust >US$5M routes require `formedForSpecificOffering = false`
    (and `trustDirectedBySophisticatedPerson = true` for trusts). -/
theorem us_entity_and_trust_formed_for_gate (inp : UsInput) :
    let r := evalUsLeg inp
    (inp.investorType = .entity →
      ("rule501_a_3_or_9_assets_gt_5m_usd" ∈ r.accreditedRoutes ↔
        inp.formedForSpecificOffering = false ∧
        usEntityOrTrustAssetsStrictFloorCents < inp.entityOrTrustAssetsCents) ∧
      ("rule501_a_8_all_owners_accredited" ∈ r.accreditedRoutes ↔
        inp.allEquityOwnersAccredited = true)) ∧
    (inp.investorType = .trust →
      (r.isAccreditedInvestor = true ↔
        inp.formedForSpecificOffering = false ∧
        inp.trustDirectedBySophisticatedPerson = true ∧
        usEntityOrTrustAssetsStrictFloorCents < inp.entityOrTrustAssetsCents)) := by
  unfold evalUsLeg
  dsimp only
  refine ⟨?_, ?_⟩
  · intro hEnt
    simp only [hEnt, List.mem_append, gt_iff_lt]
    cases inp.formedForSpecificOffering <;> cases inp.allEquityOwnersAccredited <;>
      split <;> simp_all
  · intro hTrust
    simp only [hTrust, gt_iff_lt]
    cases inp.formedForSpecificOffering <;> cases inp.trustDirectedBySophisticatedPerson <;>
      split <;> simp_all

private theorem rule506b_nonempty_iff (n : Nat) (soph : Bool) :
    !(if (n == 0) || (decide (n ≤ usRule506bMaxNonAccreditedPurchasers90d) && soph) then
      ["rule506b_private_offering"]
    else []).isEmpty = true ↔
      n = 0 ∨ (n ≤ usRule506bMaxNonAccreditedPurchasers90d ∧ soph = true) := by
  split <;> simp_all

/-- Under US Rule 506(b) (no general solicitation), `totalNonAccreditedPurchasers90d` counts
    the subject investor when non-accredited, and exemption holds iff zero non-accredited
    purchasers or at most 35 sophisticated non-accredited purchasers. -/
theorem us_rule506b_purchaser_cap_exact (inp : UsInput)
    (hNoSol : inp.usesGeneralSolicitation = false) :
    let r := evalUsLeg inp
    r.totalNonAccreditedPurchasers90d =
      inp.otherNonAccreditedPurchasers90d + (if r.isAccreditedInvestor then 0 else 1) ∧
    (r.regD506Exempt = true ↔
      r.totalNonAccreditedPurchasers90d = 0 ∨
      (r.totalNonAccreditedPurchasers90d ≤ usRule506bMaxNonAccreditedPurchasers90d ∧
        inp.allNonAccreditedPurchasersSophisticated = true)) := by
  unfold evalUsLeg
  dsimp only
  simp only [hNoSol, Bool.not_false, ↓reduceIte]
  exact ⟨trivial, rule506b_nonempty_iff _ _⟩

/-- Under US Rule 506(c) (general solicitation), exemption requires zero non-accredited
    purchasers, non-self-certification verification, and limits tax/brokerage docs to individuals. -/
theorem us_rule506c_requires_zero_non_acc_and_valid_verification (inp : UsInput)
    (hSol : inp.usesGeneralSolicitation = true) :
    let r := evalUsLeg inp
    r.regD506Exempt = true ↔
      r.totalNonAccreditedPurchasers90d = 0 ∧
      inp.verificationMethod ≠ .selfCertificationOnly ∧
      (inp.verificationMethod = .rule506cTaxOrBrokerageDocs → inp.investorType = .individual) := by
  unfold evalUsLeg
  simp only [hSol, Bool.not_true, Bool.false_eq_true, ↓reduceIte]
  cases inp.verificationMethod <;> cases inp.investorType <;> split <;> simp_all

/-- Composite corridor counts match jurisdiction list lengths, and all three jurisdictions
    may be marketed as exempt iff HK, SG, and US are each individually exempt. -/
theorem corridor_all_three_exempt_iff_every_leg_exempt (inp : CorridorInput) :
    let r := evalCorridorPrivatePlacement inp
    r.qualifiedInvestorJurisdictionCount = r.qualifiedInvestorJurisdictions.length ∧
    r.qualifiedOfferingJurisdictionCount = r.qualifiedOfferingJurisdictions.length ∧
    (r.canMarketAllThreeAsExempt = true ↔
      r.hk.prospectusExempt = true ∧
      r.sg.prospectusExempt = true ∧
      r.us.regD506Exempt = true) := by
  unfold evalCorridorPrivatePlacement
  dsimp only
  refine ⟨rfl, rfl, ?_⟩
  cases (evalPiPrivatePlacement inp.hk).prospectusExempt <;>
    cases (evalSgLeg inp.sg).prospectusExempt <;>
    cases (evalUsLeg inp.us).regD506Exempt <;>
    simp

/-- Changing HK real-estate net equity leaves every composite corridor verdict and SG/US leg
    strictly invariant, and always reports `hk.realEstateExcludedFromPortfolio = true`. -/
theorem corridor_hk_real_estate_strictly_excluded
    (inp : CorridorInput) (re1 re2 : Cents) :
    let r1 := evalCorridorPrivatePlacement { inp with hk := { inp.hk with realEstateNetEquityCents := re1 } }
    let r2 := evalCorridorPrivatePlacement { inp with hk := { inp.hk with realEstateNetEquityCents := re2 } }
    r1.hk.realEstateExcludedFromPortfolio = true ∧
    r2.hk.realEstateExcludedFromPortfolio = true ∧
    r1.qualifiedInvestorJurisdictions = r2.qualifiedInvestorJurisdictions ∧
    r1.qualifiedOfferingJurisdictions = r2.qualifiedOfferingJurisdictions ∧
    r1.canMarketAllThreeAsExempt = r2.canMarketAllThreeAsExempt ∧
    r1.sg = r2.sg ∧
    r1.us = r2.us := by
  exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩

/-! ## Strict CLI Input Parsers -/

private def jNull : String := "null"

private def jInt (z : Int) : String :=
  toString z

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => jNull

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if s.isEmpty || !s.all Char.isDigit || (s.length > 1 && s.startsWith "0") then
    .error s!"Invalid integer for {field}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{field} out of range [{lo}, {hi}]: {n}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseOptNatBounded (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else do
    let n ← parseNatBounded field s lo hi
    .ok (some n)

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseIsoStrict (field s : String) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then
      .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else .ok d

private def parseHkInvestorType : String → Option InvestorType
  | "individual" => some .individual
  | "corporation" => some .corporation
  | "partnership" => some .partnership
  | "trust_corporation" => some .trustCorporation
  | _ => none

/-! ## JSON Encoding -/

private def encodeHkResult (r : PiPlacementResult) : String :=
  jObj [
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
  ]

private def encodeSgResult (r : SgResult) : String :=
  jObj [
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("meets_financial_threshold", jBool r.meetsFinancialThreshold),
    ("is_effective_accredited_investor", jBool r.isEffectiveAccreditedInvestor),
    ("ai_qualifying_routes", jArr (r.aiQualifyingRoutes.map jStr)),
    ("counted_npa_cents", jNat r.countedNpaCents),
    ("counted_nfa_cents", jNat r.countedNfaCents),
    ("counted_dpt_cents", jNat r.countedDptCents),
    ("offerees_counted_not_purchasers", jBool r.offereesCountedNotPurchasers),
    ("prospectus_exempt", jBool r.prospectusExempt),
    ("matched_sfa_exemptions", jArr (r.matchedSfaExemptions.map jStr))
  ]

private def encodeUsResult (r : UsResult) : String :=
  jObj [
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("is_accredited_investor", jBool r.isAccreditedInvestor),
    ("accredited_routes", jArr (r.accreditedRoutes.map jStr)),
    ("counted_net_worth_cents", jInt r.countedNetWorthCents),
    ("residence_debt_deduction_cents", jNat r.residenceDebtDeductionCents),
    ("total_non_accredited_purchasers_90d", jNat r.totalNonAccreditedPurchasers90d),
    ("reg_d_506_exempt", jBool r.regD506Exempt),
    ("matched_reg_d_exemptions", jArr (r.matchedRegDExemptions.map jStr))
  ]

private def encodeCorridorResult (r : CorridorResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr corridorRuleId),
    ("regime_applied", jStr corridorRegime),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (corridorLeanTheorems.map jStr)),
    ("qualified_investor_jurisdictions", jArr (r.qualifiedInvestorJurisdictions.map jStr)),
    ("qualified_investor_jurisdiction_count", jNat r.qualifiedInvestorJurisdictionCount),
    ("qualified_offering_jurisdictions", jArr (r.qualifiedOfferingJurisdictions.map jStr)),
    ("qualified_offering_jurisdiction_count", jNat r.qualifiedOfferingJurisdictionCount),
    ("can_market_all_three_as_exempt", jBool r.canMarketAllThreeAsExempt),
    ("per_jurisdiction", jObj [
      ("HK", encodeHkResult r.hk),
      ("SG", encodeSgResult r.sg),
      ("US", encodeUsResult r.us)
    ])
  ]

/-! ## CLI Dispatch -/

private def evalHkArgs : List String → Except String (PiPlacementInput × List String)
  | hkDate :: hkInv :: hkOwn :: hkRe :: hkFam :: hkAssoc :: hkHolders ::
    hkHasWritten :: hkWrittenBps :: hkIhc :: hkEntAssets :: hkIsPrincipal ::
    hkWhollyByPis :: hkWhollyParentSub :: hkEvalPP :: hkNonPi :: hkMinSub ::
    hkTotalOffer :: rest => do
    let d ← parseIsoStrict "hk.assessment_date" hkDate
    if d.toKey < cap571dCutoffDate.toKey then
      throw "assessment_date must be >= 2018-07-13 (Cap. 571D L.N. 99 of 2018 commencement)."
    let inv ← match parseHkInvestorType hkInv with
      | some t => .ok t
      | none => .error s!"Unsupported hk.investor_type: {hkInv}"
    let own ← parseNatBounded "hk.own_portfolio_cents" hkOwn 0 maxIntBound
    let re ← parseNatBounded "hk.real_estate_net_equity_cents" hkRe 0 maxIntBound
    let fam ← parseNatBounded "hk.family_joint_account_portfolio_cents" hkFam 0 maxIntBound
    let assoc ← parseNatBounded "hk.associate_joint_account_portfolio_cents" hkAssoc 0 maxIntBound
    let holders ← parseNatBounded "hk.associate_joint_holder_count" hkHolders 2 maxIntBound
    let hasW ← parseBoolStrict "hk.has_associate_written_share_agreement" hkHasWritten
    let bps ← parseNatBounded "hk.associate_written_share_bps" hkWrittenBps 0 bpsDenominator
    let ihc ← parseNatBounded "hk.wholly_owned_ihc_portfolio_cents" hkIhc 0 maxIntBound
    let entAssets ← parseNatBounded "hk.entity_total_assets_cents" hkEntAssets 0 maxIntBound
    let isPrincipal ← parseBoolStrict "hk.is_principal_investment_holding_corp" hkIsPrincipal
    let whollyByPis ← parseBoolStrict "hk.wholly_owned_by_qualified_pis" hkWhollyByPis
    let whollyParentSub ← parseBoolStrict "hk.wholly_owns_parent_or_sub_of_qualified_corp_pi" hkWhollyParentSub
    let evalPP ← parseBoolStrict "hk.evaluate_private_placement" hkEvalPP
    let nonPi ← parseNatBounded "hk.non_pi_offerees_12m_count" hkNonPi 0 maxIntBound
    let minSub ← parseNatBounded "hk.min_subscription_per_investor_cents" hkMinSub 0 maxIntBound
    let totalOffer ← parseNatBounded "hk.total_offer_consideration_12m_cents" hkTotalOffer 0 maxIntBound
    let inp : PiPlacementInput := {
      assessmentDate := d
      investorType := inv
      ownPortfolioCents := own
      realEstateNetEquityCents := re
      familyJointAccountPortfolioCents := fam
      associateJointAccountPortfolioCents := assoc
      associateJointHolderCount := holders
      hasAssociateWrittenShareAgreement := hasW
      associateWrittenShareBps := bps
      whollyOwnedIhcPortfolioCents := ihc
      entityTotalAssetsCents := entAssets
      isPrincipalInvestmentHoldingCorp := isPrincipal
      whollyOwnedByQualifiedPis := whollyByPis
      whollyOwnsParentOrSubOfQualifiedCorpPi := whollyParentSub
      evaluatePrivatePlacement := evalPP
      nonPiOfferees12mCount := nonPi
      minSubscriptionPerInvestorCents := minSub
      totalOfferConsideration12mCents := totalOffer
    }
    validatePiPlacementInput inp
    .ok (inp, rest)
  | _ => .error "Invalid hk argument count."

private def evalSgArgs : List String → Except String (SgInput × List String)
  | sgDate :: sgInv :: sgNfa :: sgOtherNpa :: sgResEq :: sgDpt :: sgStable ::
    sgInc :: sgEnt :: sgOpt :: sgJoint :: sgAllJoint :: sgOff :: sgPur ::
    sgOthersAi :: sgOfferSize :: sgPersonal :: sgAd :: rest => do
    let d ← parseIsoStrict "sg.assessment_date" sgDate
    let inv ← match parseSgInvestorType sgInv with
      | some t => .ok t
      | none => .error s!"Unsupported sg.investor_type: {sgInv}"
    let nfa ← parseNatBounded "sg.net_financial_assets_cents" sgNfa 0 maxIntBound
    let otherNpa ← parseNatBounded "sg.other_non_financial_net_assets_cents" sgOtherNpa 0 maxIntBound
    let resEq ← parseNatBounded "sg.primary_residence_net_equity_cents" sgResEq 0 maxIntBound
    let dpt ← parseNatBounded "sg.dpt_market_value_cents" sgDpt 0 maxIntBound
    let stable ← parseNatBounded "sg.mas_regulated_stablecoin_cents" sgStable 0 maxIntBound
    let inc ← parseNatBounded "sg.annual_income_12m_cents" sgInc 0 maxIntBound
    let ent ← parseNatBounded "sg.entity_or_trust_net_assets_cents" sgEnt 0 maxIntBound
    let opt ← parseBoolStrict "sg.opted_in" sgOpt
    let isJoint ← parseBoolStrict "sg.is_joint_account" sgJoint
    let allJoint ← parseBoolStrict "sg.all_joint_holders_opted_in" sgAllJoint
    let off? ← parseOptNatBounded "sg.total_offerees_12m" sgOff 1 sgMaxOfferees12m
    let pur? ← parseOptNatBounded "sg.total_purchasers_12m" sgPur 0 sgMaxOfferees12m
    if off?.isNone != pur?.isNone then
      throw "Fields 'total_offerees_12m' and 'total_purchasers_12m' must be provided together."
    match off?, pur? with
    | some o, some p =>
      if p > o then throw "total_purchasers_12m cannot exceed total_offerees_12m."
    | _, _ => pure ()
    let othersAi ← parseBoolStrict "sg.all_other_offerees_effective_ai" sgOthersAi
    let offerSize ← parseNatBounded "sg.total_offer_size_12m_cents" sgOfferSize 0 maxIntBound
    let personal ← parseBoolStrict "sg.is_personal_preidentified_offer" sgPersonal
    let hasAd ← parseBoolStrict "sg.has_public_advertisement" sgAd
    .ok ({
      assessmentDate := d
      investorType := inv
      netFinancialAssetsCents := nfa
      otherNonFinancialNetAssetsCents := otherNpa
      primaryResidenceNetEquityCents := resEq
      dptMarketValueCents := dpt
      masRegulatedStablecoinCents := stable
      annualIncome12mCents := inc
      entityOrTrustNetAssetsCents := ent
      optedIn := opt
      isJointAccount := isJoint
      allJointHoldersOptedIn := allJoint
      totalOfferees12m? := off?
      totalPurchasers12m? := pur?
      allOtherOffereesEffectiveAi := othersAi
      totalOfferSize12mCents := offerSize
      isPersonalPreidentifiedOffer := personal
      hasPublicAdvertisement := hasAd
    }, rest)
  | _ => .error "Invalid sg argument count."

private def evalUsArgs : List String → Except String UsInput
  | [usInv, usAssets, usLiabs, usFmv, usMtg, usMtg60d, usInc1, usInc2,
     usJointInc, usExpInc, usCred, usCredGood, usKnowEmp, usEntAssets,
     usFormedFor, usAllOwners, usTrustSoph, usGenSol, usOtherNonAcc,
     usNonAccSoph, usVerif] => do
    let inv ← match parseUsInvestorType usInv with
      | some t => .ok t
      | none => .error s!"Unsupported us.investor_type: {usInv}"
    let assets ← parseNatBounded "us.non_residence_assets_cents" usAssets 0 maxIntBound
    let liabs ← parseNatBounded "us.non_residence_liabilities_cents" usLiabs 0 maxIntBound
    let fmv ← parseNatBounded "us.primary_residence_fmv_cents" usFmv 0 maxIntBound
    let mtg ← parseNatBounded "us.primary_residence_mortgage_cents" usMtg 0 maxIntBound
    let mtg60d ← parseNatBounded "us.mortgage_incurred_within_60d_non_acquisition_cents" usMtg60d 0 maxIntBound
    if mtg60d > mtg then
      throw "mortgage_incurred_within_60d_non_acquisition_cents cannot exceed primary_residence_mortgage_cents."
    let inc1 ← parseNatBounded "us.income_year1_cents" usInc1 0 maxIntBound
    let inc2 ← parseNatBounded "us.income_year2_cents" usInc2 0 maxIntBound
    let jointInc ← parseBoolStrict "us.is_joint_income_with_spouse_both_years" usJointInc
    let expInc ← parseBoolStrict "us.expects_current_year_income_threshold" usExpInc
    let cred ← match parseUsCredential usCred with
      | some c => .ok c
      | none => .error s!"Unsupported us.credential: {usCred}"
    let credGood ← parseBoolStrict "us.credential_in_good_standing" usCredGood
    let knowEmp ← parseBoolStrict "us.is_knowledgeable_employee_of_private_fund" usKnowEmp
    let entAssets ← parseNatBounded "us.entity_or_trust_assets_cents" usEntAssets 0 maxIntBound
    let formedFor ← parseBoolStrict "us.formed_for_specific_offering" usFormedFor
    let allOwners ← parseBoolStrict "us.all_equity_owners_accredited" usAllOwners
    let trustSoph ← parseBoolStrict "us.trust_directed_by_sophisticated_person" usTrustSoph
    let genSol ← parseBoolStrict "us.uses_general_solicitation" usGenSol
    let otherNonAcc ← parseNatBounded "us.other_non_accredited_purchasers_90d" usOtherNonAcc 0 usMaxOtherNonAccredited90d
    let nonAccSoph ← parseBoolStrict "us.all_non_accredited_purchasers_sophisticated" usNonAccSoph
    let verif ← match parseUsVerificationMethod usVerif with
      | some v => .ok v
      | none => .error s!"Unsupported us.verification_method: {usVerif}"
    .ok {
      investorType := inv
      nonResidenceAssetsCents := assets
      nonResidenceLiabilitiesCents := liabs
      primaryResidenceFmvCents := fmv
      primaryResidenceMortgageCents := mtg
      mortgageIncurredWithin60dNonAcquisitionCents := mtg60d
      incomeYear1Cents := inc1
      incomeYear2Cents := inc2
      isJointIncomeWithSpouseBothYears := jointInc
      expectsCurrentYearIncomeThreshold := expInc
      credential := cred
      credentialInGoodStanding := credGood
      isKnowledgeableEmployeeOfPrivateFund := knowEmp
      entityOrTrustAssetsCents := entAssets
      formedForSpecificOffering := formedFor
      allEquityOwnersAccredited := allOwners
      trustDirectedBySophisticatedPerson := trustSoph
      usesGeneralSolicitation := genSol
      otherNonAccreditedPurchasers90d := otherNonAcc
      allNonAccreditedPurchasersSophisticated := nonAccSoph
      verificationMethod := verif
    }
  | _ => .error "Invalid us argument count."

/--
  CLI:
  `hk-rules corridor-private-placement <18 hk args> <18 sg args> <21 us args>`
-/
def evalCorridorPrivatePlacementCli (args : List String) : Except String String := do
  let (hkInp, afterHk) ← evalHkArgs args
  let (sgInp, afterSg) ← evalSgArgs afterHk
  let usInp ← evalUsArgs afterSg
  let res := evalCorridorPrivatePlacement { hk := hkInp, sg := sgInp, us := usInp }
  .ok (encodeCorridorResult res)

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runCorridorPrivatePlacementCli (args : List String) : IO UInt32 :=
  runCli (evalCorridorPrivatePlacementCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("corridor-private-placement", runCorridorPrivatePlacementCli)
]

end HKRules.Rules.Corridor.PrivatePlacement
