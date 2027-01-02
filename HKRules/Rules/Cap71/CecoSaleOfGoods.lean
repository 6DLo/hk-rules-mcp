/-
  HKRules.Rules.Cap71.CecoSaleOfGoods
  Clean-room formalization of:
  - Control of Exemption Clauses Ordinance (Cap. 71, commenced 1990-12-01):
    * s. 3 & Sch. 2: reasonableness test (5 guidelines)
    * s. 4: dealing as consumer (s. 4(1)(c) private-use test applies to goods contracts only;
      s. 4(2) bars auction and competitive tender)
    * s. 7(1): business liability for death/personal injury from negligence cannot be excluded
    * s. 7(2): other business-liability negligence loss subject to reasonableness
    * s. 8: contract breach / standard written terms (contract term only) subject to reasonableness
    * s. 9: consumer indemnity contract term subject to reasonableness
    * s. 11(1)-(4): Cap. 26 s. 14 title unexcludable; ss. 15-17 void vs consumer, reasonableness B2B
    * s. 12(2)-(3): miscellaneous contracts passing possession/ownership of goods
    * s. 15(1) & Cap. 609 s. 20(3) (from 2011-06-01; predecessor Cap. 341 earlier): consumer arbitration gate
    * s. 16(1)-(4): exempted/international supply contracts (contract terms only; independent tortious
      negligence routed outside s. 16(1))
    * s. 17(1): HK proper law only by choice excludes ss. 7-12 (decoupled from s. 15)
    * s. 17(2): foreign law overridden if evasive or HK consumer essential steps in HK
    * Sch. 1: para. 1(a)-(e) excludes ss. 7, 8, 9, 12 (not s. 11); paras. 2-3 maritime retains s. 7(1)
      and consumer protection; para. 4 employment retains ss. 7(1)-(2) in favour of employee
  - Sale of Goods Ordinance (Cap. 26):
    * s. 2(5), ss. 13(3), 14(1), 15, 16(2)-(3), 17, 36-38, 55-57

  Exact integer arithmetic; pure Lean 4.36.0 formalization with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap71.CecoSaleOfGoods

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

def cecoRuleId : String :=
  "contract.cap26_cap71.ceco_sale_of_goods"

def cecoVerificationTier : String :=
  "tier3_lean4_proved"

def cap71Cutoff : YMD := { year := 1990, month := 12, day := 1 }
def cap609Cutoff : YMD := { year := 2011, month := 6, day := 1 }
def sch2GuidelineCount : Nat := 5
def maxAmountCentsBound : Nat := 100000000000000
def maxRetentionDaysBound : Nat := 36500

def cecoLeanTheorems : List String := [
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s4_auction_or_tender_bars_consumer",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s4_consumer_iff_conditions",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s7_1_death_pi_business_always_void",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s11_1_title_always_void_on_contract_term",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s11_2_consumer_cannot_exclude_s15_17",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s16_requires_contract_term_not_notice",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s17_1_excludes_ss7_12_decoupled_from_s15",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s15_consumer_arbitration_gate_iff",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.loss_conservation_when_decided",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s37_no_acceptance_without_exam_opportunity",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.s37_subsale_alone_blocks_inconsistent_act",
  "HKRules.Rules.Cap71.CecoSaleOfGoods.sogo_no_breach_always_no_remedy"
]

inductive Mode where
  | exemptionClauseControl
  | consumerArbitrationGate
  | sogoImpliedTermsAcceptance
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .exemptionClauseControl => "exemption_clause_control"
  | .consumerArbitrationGate => "consumer_arbitration_gate"
  | .sogoImpliedTermsAcceptance => "sogo_implied_terms_acceptance"

def parseMode (s : String) : Option Mode :=
  match s with
  | "exemption_clause_control" => some .exemptionClauseControl
  | "consumer_arbitration_gate" => some .consumerArbitrationGate
  | "sogo_implied_terms_acceptance" => some .sogoImpliedTermsAcceptance
  | _ => none

inductive ClaimKind where
  | deathPiNegligence
  | otherNegligenceLoss
  | contractBreachTerm
  | consumerIndemnity
  | sogoS14Title
  | sogoS15_17QualityDescSample
  | miscGoodsPass
  deriving Repr, DecidableEq

def parseClaimKind (s : String) : Option ClaimKind :=
  match s with
  | "death_personal_injury_negligence" => some .deathPiNegligence
  | "other_negligence_loss" => some .otherNegligenceLoss
  | "contract_breach_term" => some .contractBreachTerm
  | "consumer_indemnity" => some .consumerIndemnity
  | "sogo_s14_title" => some .sogoS14Title
  | "sogo_s15_17_quality_desc_sample" => some .sogoS15_17QualityDescSample
  | "misc_goods_pass" => some .miscGoodsPass
  | _ => none

inductive Mechanism where
  | contractTerm
  | notice
  deriving Repr, DecidableEq

def parseMechanism (s : String) : Option Mechanism :=
  match s with
  | "contract_term" => some .contractTerm
  | "notice" => some .notice
  | _ => none

inductive ContractCategory where
  | standardGoodsOrServices
  | insurance
  | landInterest
  | intellectualProperty
  | companyFormationConstitution
  | securitiesTransfer
  | marineSalvageTowage
  | charterparty
  | carriageOfGoodsByShipOrHovercraft
  | employmentContract
  deriving Repr, DecidableEq

def parseCategory (s : String) : Option ContractCategory :=
  match s with
  | "standard_goods_or_services" => some .standardGoodsOrServices
  | "insurance" => some .insurance
  | "land_interest" => some .landInterest
  | "intellectual_property" => some .intellectualProperty
  | "company_formation_constitution" => some .companyFormationConstitution
  | "securities_transfer" => some .securitiesTransfer
  | "marine_salvage_towage" => some .marineSalvageTowage
  | "charterparty" => some .charterparty
  | "carriage_of_goods_by_ship_or_hovercraft" => some .carriageOfGoodsByShipOrHovercraft
  | "employment_contract" => some .employmentContract
  | _ => none

inductive SogoBreachKind where
  | none
  | s14Title
  | s15Description
  | s16_2MerchantableQuality
  | s16_3FitnessForPurpose
  | s17Sample
  deriving Repr, DecidableEq

def SogoBreachKind.toSlug : SogoBreachKind → String
  | .none => "none"
  | .s14Title => "s14_title"
  | .s15Description => "s15_description"
  | .s16_2MerchantableQuality => "s16_2_merchantable_quality"
  | .s16_3FitnessForPurpose => "s16_3_fitness_for_purpose"
  | .s17Sample => "s17_sample"

def parseSogoBreach (s : String) : Option SogoBreachKind :=
  match s with
  | "none" => some .none
  | "s14_title" => some .s14Title
  | "s15_description" => some .s15Description
  | "s16_2_merchantable_quality" => some .s16_2MerchantableQuality
  | "s16_3_fitness_for_purpose" => some .s16_3FitnessForPurpose
  | "s17_sample" => some .s17Sample
  | _ => none

inductive ClauseOutcome where
  | notControlledPreCap71
  | permittedOutsideCecoScope
  | permittedS17_1HkByChoice
  | permittedExcludedBySch1
  | permittedS16InternationalSupply
  | voidAbsoluteBar
  | voidConsumerProtection
  | subjectToReasonableness
  | effectiveReasonable
  | voidUnreasonable
  deriving Repr, DecidableEq

def ClauseOutcome.toSlug : ClauseOutcome → String
  | .notControlledPreCap71 => "not_controlled_pre_cap71"
  | .permittedOutsideCecoScope => "permitted_outside_ceco_scope"
  | .permittedS17_1HkByChoice => "permitted_s17_1_hk_by_choice"
  | .permittedExcludedBySch1 => "permitted_excluded_by_sch1"
  | .permittedS16InternationalSupply => "permitted_s16_international_supply"
  | .voidAbsoluteBar => "void_absolute_bar"
  | .voidConsumerProtection => "void_consumer_protection"
  | .subjectToReasonableness => "subject_to_reasonableness"
  | .effectiveReasonable => "effective_reasonable"
  | .voidUnreasonable => "void_unreasonable"

inductive SogoRemedy where
  | noBreach
  | rescissionTotalFailure
  | rejectAndDamages
  | damagesOnlyWarrantyS13_3
  deriving Repr, DecidableEq

def SogoRemedy.toSlug : SogoRemedy → String
  | .noBreach => "no_breach"
  | .rescissionTotalFailure => "rescission_total_failure"
  | .rejectAndDamages => "reject_and_damages"
  | .damagesOnlyWarrantyS13_3 => "damages_only_warranty_s13_3"

def dealsAsConsumer (buyerBiz sellerBiz privateUse isGoods auctionTender : Bool) : Bool :=
  (!buyerBiz) && sellerBiz && (!isGoods || privateUse) && (!auctionTender)

def isGoodsClaim : ClaimKind → Bool
  | .sogoS14Title => true
  | .sogoS15_17QualityDescSample => true
  | .miscGoodsPass => true
  | _ => false

def isNegligenceClaim : ClaimKind → Bool
  | .deathPiNegligence => true
  | .otherNegligenceLoss => true
  | _ => false

def isSs7_8_9_12 : ClaimKind → Bool
  | .deathPiNegligence => true
  | .otherNegligenceLoss => true
  | .contractBreachTerm => true
  | .consumerIndemnity => true
  | .miscGoodsPass => true
  | .sogoS14Title => false
  | .sogoS15_17QualityDescSample => false

def isSch1Excluded : ContractCategory → Bool
  | .insurance => true
  | .landInterest => true
  | .intellectualProperty => true
  | .companyFormationConstitution => true
  | .securitiesTransfer => true
  | _ => false

def isSch1Maritime : ContractCategory → Bool
  | .marineSalvageTowage => true
  | .charterparty => true
  | .carriageOfGoodsByShipOrHovercraft => true
  | _ => false

def isSch1Employment : ContractCategory → Bool
  | .employmentContract => true
  | _ => false

def computeLossSplit (claimed : Nat) (capOpt : Option Nat) : Nat × Nat :=
  match capOpt with
  | none => (0, claimed)
  | some c =>
    let capped := Nat.min claimed c
    (capped, claimed - capped)

structure ExemptionEvalResult where
  outcome : ClauseOutcome
  effective : Option Bool
  reasonablenessRequired : Bool
  s16DeathPiCaveat : Bool
  citation : String
  deriving Repr, DecidableEq

def evalExemptionClause
    (cap71InForce : Bool)
    (claim : ClaimKind)
    (mech : Mechanism)
    (cat : ContractCategory)
    (consumer : Bool)
    (sellerBiz : Bool)
    (writtenStd : Bool)
    (claimantIsEmp : Bool)
    (intlQual : Bool)
    (isIndepTort : Bool)
    (hkChoiceOnly : Bool)
    (foreignLaw : Bool)
    (evades : Bool)
    (hkSteps : Bool)
    (reasSatOpt : Option Bool) : ExemptionEvalResult :=
  if !cap71InForce then
    { outcome := .notControlledPreCap71, effective := some true,
      reasonablenessRequired := false, s16DeathPiCaveat := false,
      citation := "Pre-Cap. 71 common law (before 1990-12-01)" }
  else if foreignLaw && !(evades || (consumer && hkSteps)) then
    { outcome := .permittedOutsideCecoScope, effective := some true,
      reasonablenessRequired := false, s16DeathPiCaveat := false,
      citation := "Cap. 71 s. 17(2) (foreign law governs; no evasion or HK consumer steps)" }
  else if hkChoiceOnly then
    { outcome := .permittedS17_1HkByChoice, effective := some true,
      reasonablenessRequired := false, s16DeathPiCaveat := false,
      citation := "Cap. 71 s. 17(1) (ss. 7-12 excluded where HK law applies only by choice)" }
  else if isSch1Excluded cat && isSs7_8_9_12 claim then
    { outcome := .permittedExcludedBySch1, effective := some true,
      reasonablenessRequired := false, s16DeathPiCaveat := false,
      citation := "Cap. 71 Sch. 1 para. 1 (ss. 7, 8, 9 and 12 excluded)" }
  else if isSch1Maritime cat && isSs7_8_9_12 claim && claim != .deathPiNegligence && !consumer then
    { outcome := .permittedExcludedBySch1, effective := some true,
      reasonablenessRequired := false, s16DeathPiCaveat := false,
      citation := "Cap. 71 Sch. 1 paras. 2-3 (maritime non-consumer excluded except s. 7(1))" }
  else if isSch1Employment cat &&
          (claim == .deathPiNegligence || claim == .otherNegligenceLoss) &&
          !claimantIsEmp then
    { outcome := .permittedExcludedBySch1, effective := some true,
      reasonablenessRequired := false, s16DeathPiCaveat := false,
      citation := "Cap. 71 Sch. 1 para. 4 (ss. 7(1)-(2) operate only in favour of employee)" }
  else if intlQual && mech == .contractTerm && !isIndepTort then
    { outcome := .permittedS16InternationalSupply, effective := some true,
      reasonablenessRequired := false,
      s16DeathPiCaveat := claim == .deathPiNegligence,
      citation := "Cap. 71 s. 16(1)-(2) (exempted/international supply contract term)" }
  else
    let (baseOutcome, baseEff, reasReq, caveat, cit) :
        ClauseOutcome × Option Bool × Bool × Bool × String :=
      match claim with
      | .deathPiNegligence =>
        if !sellerBiz then
          (.permittedOutsideCecoScope, some true, false, false,
           "Cap. 71 ss. 2(2), 7(1) (non-business liability outside s. 7)")
        else
          let cav := intlQual && mech == Mechanism.contractTerm && isIndepTort
          (.voidAbsoluteBar, some false, false, cav,
           if cav then
             "Cap. 71 s. 7(1) (independent tortious negligence outside s. 16(1) contract liability)"
           else "Cap. 71 s. 7(1)")
      | .otherNegligenceLoss =>
        if !sellerBiz then
          (.permittedOutsideCecoScope, some true, false, false,
           "Cap. 71 ss. 2(2), 7(2) (non-business liability outside s. 7)")
        else
          (.subjectToReasonableness, none, true, false, "Cap. 71 s. 7(2)")
      | .contractBreachTerm =>
        if mech != Mechanism.contractTerm then
          (.permittedOutsideCecoScope, some true, false, false, "Cap. 71 s. 8(2) (contract term only)")
        else if consumer || (sellerBiz && writtenStd) then
          (.subjectToReasonableness, none, true, false, "Cap. 71 s. 8(1)-(2)")
        else
          (.permittedOutsideCecoScope, some true, false, false,
           "Cap. 71 s. 8(1) (neither consumer nor written standard terms)")
      | .consumerIndemnity =>
        if consumer && mech == Mechanism.contractTerm then
          (.subjectToReasonableness, none, true, false, "Cap. 71 s. 9(1)")
        else
          (.permittedOutsideCecoScope, some true, false, false,
           "Cap. 71 s. 9(1) (consumer contract term only)")
      | .sogoS14Title =>
        if mech == Mechanism.contractTerm then
          (.voidAbsoluteBar, some false, false, false, "Cap. 71 s. 11(1), (4) & Cap. 26 s. 14")
        else
          (.permittedOutsideCecoScope, some true, false, false, "Cap. 71 s. 11(1) (contract term only)")
      | .sogoS15_17QualityDescSample =>
        if mech != Mechanism.contractTerm then
          (.permittedOutsideCecoScope, some true, false, false,
           "Cap. 71 s. 11(2)-(3) (contract term only)")
        else if consumer then
          (.voidConsumerProtection, some false, false, false,
           "Cap. 71 s. 11(2), (4) & Cap. 26 ss. 15-17")
        else
          (.subjectToReasonableness, none, true, false,
           "Cap. 71 s. 11(3)-(4) & Cap. 26 ss. 15-17")
      | .miscGoodsPass =>
        if !sellerBiz || mech != Mechanism.contractTerm then
          (.permittedOutsideCecoScope, some true, false, false,
           "Cap. 71 ss. 2(2), 12 (business contract term only)")
        else if consumer then
          (.voidConsumerProtection, some false, false, false, "Cap. 71 s. 12(2)")
        else
          (.subjectToReasonableness, none, true, false, "Cap. 71 s. 12(3)")
    if reasReq then
      match reasSatOpt with
      | none =>
        { outcome := .subjectToReasonableness, effective := none,
          reasonablenessRequired := true, s16DeathPiCaveat := false, citation := cit }
      | some true =>
        { outcome := .effectiveReasonable, effective := some true,
          reasonablenessRequired := true, s16DeathPiCaveat := false, citation := cit }
      | some false =>
        { outcome := .voidUnreasonable, effective := some false,
          reasonablenessRequired := true, s16DeathPiCaveat := false, citation := cit }
    else
      { outcome := baseOutcome, effective := baseEff,
        reasonablenessRequired := false, s16DeathPiCaveat := caveat, citation := cit }

/-- Cap. 71 s. 15(1) consumer arbitration gate — decoupled from s. 17(1). -/
def evalArbitrationGate
    (cap71InForce cap609InForce consumer foreignLaw evades hkSteps postConsent consumerInvoked : Bool) :
    Bool × String × String :=
  let arbStat := if cap609InForce then "Cap. 609 s. 20(3)" else "predecessor Cap. 341"
  if !cap71InForce then
    (true, "not_controlled_pre_cap71", "Pre-Cap. 71 common law (before 1990-12-01); Cap. 341 arbitration")
  else if foreignLaw && !(evades || (consumer && hkSteps)) then
    (true, "permitted_outside_ceco_scope",
     "Cap. 71 s. 17(2) (foreign law governs; no evasion or HK consumer steps)")
  else if !consumer then
    (true, "enforceable_non_consumer", s!"Cap. 71 s. 15(1) & {arbStat}")
  else if postConsent || consumerInvoked then
    (true, "enforceable_consumer_consent_or_election", s!"Cap. 71 s. 15(1)(a)-(b) & {arbStat}")
  else
    (false, "unenforceable_against_consumer", s!"Cap. 71 s. 15(1) & {arbStat}")

def evalSogoBreached
    (kind : SogoBreachKind)
    (sellerBiz defectDisclosed prevExam examReveals purposeRelied bulkMatches latentDefect : Bool) : Bool :=
  match kind with
  | .none => false
  | .s14Title => true
  | .s15Description => true
  | .s16_2MerchantableQuality => sellerBiz && !defectDisclosed && !(prevExam && examReveals)
  | .s16_3FitnessForPurpose => sellerBiz && purposeRelied
  | .s17Sample => !bulkMatches || latentDefect

def evalGoodsAccepted
    (delivered prevExam examOpp expressAcc inconsistentAct subSaleOnly : Bool)
    (daysRetained reasonableDays : Nat) : Bool :=
  let examGate := prevExam || examOpp
  let inconsistentTrig := delivered && inconsistentAct && !subSaleOnly && examGate
  let expressTrig := delivered && expressAcc && examGate
  let lapseTrig := delivered && decide (daysRetained > reasonableDays)
  expressTrig || inconsistentTrig || lapseTrig

def evalSogoRemedy (kind : SogoBreachKind) (breached accepted : Bool) : SogoRemedy × Bool :=
  if !breached then (.noBreach, false)
  else if kind == .s14Title then (.rescissionTotalFailure, true)
  else if accepted then (.damagesOnlyWarrantyS13_3, false)
  else (.rejectAndDamages, true)

def sogoCitation (cap71InForce : Bool) (kind : SogoBreachKind) : String :=
  let s57Ref := if cap71InForce then "57(1)" else "57(1) (pre-Cap. 71)"
  match kind with
  | .s14Title => s!"Cap. 26 ss. 14(1), 36-38, 56, {s57Ref} (total failure of consideration)"
  | .s15Description => s!"Cap. 26 ss. 13(3), 15, 36-38, 55, {s57Ref}"
  | .s16_2MerchantableQuality => s!"Cap. 26 ss. 2(5), 13(3), 16(2), 36-38, 55, {s57Ref}"
  | .s16_3FitnessForPurpose => s!"Cap. 26 ss. 13(3), 16(3), 36-38, 55, {s57Ref}"
  | .s17Sample => s!"Cap. 26 ss. 13(3), 17, 36-38, 55, {s57Ref}"
  | .none => s!"Cap. 26 ss. 36-38, {s57Ref}"

/-! ## Universal `general_property` Theorems (Lean 4.36.0) -/

theorem s4_auction_or_tender_bars_consumer (buyerBiz sellerBiz privateUse isGoods : Bool) :
    dealsAsConsumer buyerBiz sellerBiz privateUse isGoods true = false := by
  simp [dealsAsConsumer]

theorem s4_consumer_iff_conditions (buyerBiz sellerBiz privateUse isGoods auctionTender : Bool) :
    dealsAsConsumer buyerBiz sellerBiz privateUse isGoods auctionTender = true ↔
      buyerBiz = false ∧ sellerBiz = true ∧ (isGoods = false ∨ privateUse = true) ∧
        auctionTender = false := by
  cases buyerBiz <;> cases sellerBiz <;> cases privateUse <;> cases isGoods <;>
    cases auctionTender <;> simp [dealsAsConsumer]

theorem s7_1_death_pi_business_always_void
    (mech : Mechanism) (consumer writtenStd intlQual : Bool) (reasSat : Option Bool) :
    (evalExemptionClause true .deathPiNegligence mech .standardGoodsOrServices
      consumer true writtenStd false intlQual true false false false false reasSat).outcome =
        .voidAbsoluteBar ∧
    (evalExemptionClause true .deathPiNegligence mech .standardGoodsOrServices
      consumer true writtenStd false intlQual true false false false false reasSat).effective =
        some false := by
  cases mech <;> cases intlQual <;>
    simp [evalExemptionClause, isSch1Excluded, isSch1Maritime, isSch1Employment]

theorem s11_1_title_always_void_on_contract_term
    (cat : ContractCategory) (consumer sellerBiz writtenStd claimantIsEmp : Bool)
    (reasSat : Option Bool) :
    (evalExemptionClause true .sogoS14Title .contractTerm cat
      consumer sellerBiz writtenStd claimantIsEmp false false false false false false reasSat).outcome =
        .voidAbsoluteBar := by
  cases cat <;>
    simp [evalExemptionClause, isSch1Excluded, isSch1Maritime, isSch1Employment, isSs7_8_9_12]

theorem s11_2_consumer_cannot_exclude_s15_17
    (cat : ContractCategory) (sellerBiz writtenStd claimantIsEmp : Bool)
    (reasSat : Option Bool) :
    (evalExemptionClause true .sogoS15_17QualityDescSample .contractTerm cat
      true sellerBiz writtenStd claimantIsEmp false false false false false false reasSat).outcome =
        .voidConsumerProtection := by
  cases cat <;>
    simp [evalExemptionClause, isSch1Excluded, isSch1Maritime, isSch1Employment, isSs7_8_9_12]

theorem s16_requires_contract_term_not_notice
    (claim : ClaimKind) (cat : ContractCategory)
    (consumer sellerBiz writtenStd claimantIsEmp intlQual isIndepTort hkChoice foreignLaw evades hkSteps : Bool)
    (reasSat : Option Bool) :
    (evalExemptionClause true claim .notice cat
      consumer sellerBiz writtenStd claimantIsEmp intlQual isIndepTort hkChoice foreignLaw evades hkSteps reasSat).outcome ≠
        .permittedS16InternationalSupply := by
  have peel : ∀ (c : Bool) (a b : ExemptionEvalResult),
      a.outcome ≠ ClauseOutcome.permittedS16InternationalSupply →
      b.outcome ≠ ClauseOutcome.permittedS16InternationalSupply →
      (if c = true then a else b).outcome ≠ ClauseOutcome.permittedS16InternationalSupply := by
    intro c a b ha hb
    cases c
    · exact hb
    · exact ha
  have hReas : ∀ (b : ClauseOutcome) (e : Option Bool) (r cv : Bool) (cit : String),
      b ≠ ClauseOutcome.permittedS16InternationalSupply →
      (if r = true then
        match reasSat with
        | none => ({ outcome := .subjectToReasonableness, effective := none,
                     reasonablenessRequired := true, s16DeathPiCaveat := false, citation := cit } : ExemptionEvalResult)
        | some true => { outcome := .effectiveReasonable, effective := some true,
                         reasonablenessRequired := true, s16DeathPiCaveat := false, citation := cit }
        | some false => { outcome := .voidUnreasonable, effective := some false,
                          reasonablenessRequired := true, s16DeathPiCaveat := false, citation := cit }
       else
        { outcome := b, effective := e, reasonablenessRequired := false,
          s16DeathPiCaveat := cv, citation := cit }).outcome ≠ ClauseOutcome.permittedS16InternationalSupply := by
    intro b e r cv cit hb
    cases r
    · exact hb
    · cases reasSat with
      | none => simp
      | some v => cases v <;> simp
  have hNotIntl :
      (intlQual && (Mechanism.notice == Mechanism.contractTerm) && !isIndepTort) = false := by
    cases intlQual <;> cases isIndepTort <;> rfl
  unfold evalExemptionClause
  dsimp only
  apply peel; · decide
  apply peel; · decide
  apply peel; · decide
  apply peel; · decide
  apply peel; · decide
  apply peel; · decide
  rw [hNotIntl]
  simp only [Bool.false_eq_true, ↓reduceIte]
  apply hReas
  cases claim
  · cases sellerBiz <;> simp
  · cases sellerBiz <;> simp
  · simp
  · cases consumer <;> simp
  · simp
  · simp
  · cases sellerBiz <;> cases consumer <;> simp

theorem s17_1_excludes_ss7_12_decoupled_from_s15
    (claim : ClaimKind) (mech : Mechanism) (cat : ContractCategory)
    (consumer sellerBiz writtenStd claimantIsEmp intlQual isIndepTort : Bool) (reasSat : Option Bool) :
    (evalExemptionClause true claim mech cat
      consumer sellerBiz writtenStd claimantIsEmp intlQual isIndepTort true false false false reasSat).outcome =
        .permittedS17_1HkByChoice ∧
    (evalArbitrationGate true true true false false false false false).1 = false := by
  constructor
  · simp [evalExemptionClause]
  · rfl

theorem s15_consumer_arbitration_gate_iff (cap609 postConsent consumerInvoked : Bool) :
    (evalArbitrationGate true cap609 true false false false postConsent consumerInvoked).1 = true ↔
      (postConsent = true ∨ consumerInvoked = true) := by
  cases cap609 <;> cases postConsent <;> cases consumerInvoked <;> simp [evalArbitrationGate]

theorem loss_conservation_when_decided (claimed : Nat) (capOpt : Option Nat) :
    (computeLossSplit claimed capOpt).1 + (computeLossSplit claimed capOpt).2 = claimed ∧
    (computeLossSplit claimed capOpt).1 ≤ claimed := by
  cases capOpt with
  | none => simp [computeLossSplit]
  | some c =>
    simp [computeLossSplit, Nat.min_def]
    split <;> omega

theorem s37_no_acceptance_without_exam_opportunity
    (delivered expressAcc inconsistentAct subSaleOnly : Bool)
    (daysRetained reasonableDays : Nat) (hLe : daysRetained ≤ reasonableDays) :
    evalGoodsAccepted delivered false false expressAcc inconsistentAct subSaleOnly
      daysRetained reasonableDays = false := by
  have hNotGt : ¬ (daysRetained > reasonableDays) := by omega
  simp [evalGoodsAccepted, hNotGt]

theorem s37_subsale_alone_blocks_inconsistent_act
    (delivered prevExam examOpp inconsistentAct : Bool)
    (daysRetained reasonableDays : Nat) (hLe : daysRetained ≤ reasonableDays) :
    evalGoodsAccepted delivered prevExam examOpp false inconsistentAct true
      daysRetained reasonableDays = false := by
  have hNotGt : ¬ (daysRetained > reasonableDays) := by omega
  simp [evalGoodsAccepted, hNotGt]

theorem sogo_no_breach_always_no_remedy
    (sellerBiz defectDisclosed prevExam examReveals purposeRelied bulkMatches latentDefect accepted : Bool) :
    evalSogoBreached .none sellerBiz defectDisclosed prevExam examReveals purposeRelied bulkMatches latentDefect = false ∧
    evalSogoRemedy .none
      (evalSogoBreached .none sellerBiz defectDisclosed prevExam examReveals purposeRelied bulkMatches latentDefect)
      accepted = (.noBreach, false) := by
  simp [evalSogoBreached, evalSogoRemedy]

/-! ## Strict CLI Input Parsing (No Whitespace, No Leading Zeros) -/

private def isAsciiDigit (c : Char) : Bool :=
  c.val.toNat ≥ 48 && c.val.toNat ≤ 57

private def allAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all isAsciiDigit

private def parseStrictNat (s : String) : Option Nat :=
  if !allAsciiDigits s then none
  else if s.length > 1 && s.startsWith "0" then none
  else String.toNat? s

private def parseISOStrict (s : String) : Option YMD :=
  if s.length != 10 then none
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         allAsciiDigits yStr && allAsciiDigits mStr && allAsciiDigits dStr then
        match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
        | some y, some m, some d =>
          let maxDay := daysInMonth y m
          if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
            some { year := y, month := m, day := d }
          else none
        | _, _, _ => none
      else none
    | _ => none

private def parseIsoReq (field s : String) : Except String YMD :=
  match parseISOStrict s with
  | some d => .ok d
  | none => .error s!"{field} must be a valid canonical YYYY-MM-DD date"

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{field} must be 'true' or 'false'"

private def parseBoolOpt (field s : String) : Except String (Option Bool) :=
  if s == "" then .ok none
  else match s with
    | "true" => .ok (some true)
    | "false" => .ok (some false)
    | _ => .error s!"{field} must be 'true', 'false', or empty"

private def parseNatReq (field s : String) (lo hi : Nat) : Except String Nat :=
  match parseStrictNat s with
  | some n => if lo ≤ n && n ≤ hi then .ok n else .error s!"{field} out of range"
  | none => .error s!"{field} must be a strict non-negative integer"

private def parseNatOpt (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "" then .ok none
  else match parseStrictNat s with
    | some n => if lo ≤ n && n ≤ hi then .ok (some n) else .error s!"{field} out of range"
    | none => .error s!"{field} must be a strict non-negative integer"

/-! ## Deterministic JSON Rendering -/

private def jOptStr (o : Option String) : String :=
  match o with
  | some s => jStr s
  | none => "null"

private def jOptNat (o : Option Nat) : String :=
  match o with
  | some n => jNat n
  | none => "null"

private def jOptBool (o : Option Bool) : String :=
  match o with
  | some b => jBool b
  | none => "null"

private structure Receipt where
  mode : Mode
  regimeApplied : String
  governingDate : YMD
  cap71InForce : Bool
  statutoryCitation : String
  dealsAsConsumer? : Option Bool := none
  clauseOutcome : Option String := none
  clauseEffective : Option Bool := none
  reasonablenessGateRequired : Option Bool := none
  reasonablenessSatisfied : Option Bool := none
  schedule2GuidelineCount : Option Nat := none
  sch2FactorsMetCount : Option Nat := none
  s16DeathPiCaveat : Option Bool := none
  claimedLossCents : Option Nat := none
  liabilityCapCents : Option Nat := none
  enforceableCapCents : Option Nat := none
  recoverableLossCents : Option Nat := none
  effectiveExclusionCents : Option Nat := none
  arbitrationClauseEnforceable : Option Bool := none
  sogoBreachKind : Option String := none
  impliedTermBreached : Option Bool := none
  examGateMet : Option Bool := none
  goodsAccepted : Option Bool := none
  buyerMayReject : Option Bool := none
  buyerBoundToReturn : Option Bool := none
  availableRemedy : Option String := none
  cap71S57Interlock : Option Bool := none

private def renderReceiptJson (r : Receipt) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr cecoRuleId),
    ("verification_tier", jStr cecoVerificationTier),
    ("regime_applied", jStr r.regimeApplied),
    ("mode", jStr r.mode.toSlug),
    ("governing_date", jStr r.governingDate.toISO),
    ("cap71_in_force", jBool r.cap71InForce),
    ("statutory_citation", jStr r.statutoryCitation),
    ("deals_as_consumer", jOptBool r.dealsAsConsumer?),
    ("clause_outcome", jOptStr r.clauseOutcome),
    ("clause_effective", jOptBool r.clauseEffective),
    ("reasonableness_gate_required", jOptBool r.reasonablenessGateRequired),
    ("reasonableness_satisfied", jOptBool r.reasonablenessSatisfied),
    ("schedule2_guideline_count", jOptNat r.schedule2GuidelineCount),
    ("sch2_factors_met_count", jOptNat r.sch2FactorsMetCount),
    ("s16_death_pi_caveat", jOptBool r.s16DeathPiCaveat),
    ("claimed_loss_cents", jOptNat r.claimedLossCents),
    ("liability_cap_cents", jOptNat r.liabilityCapCents),
    ("enforceable_cap_cents", jOptNat r.enforceableCapCents),
    ("recoverable_loss_cents", jOptNat r.recoverableLossCents),
    ("effective_exclusion_cents", jOptNat r.effectiveExclusionCents),
    ("arbitration_clause_enforceable", jOptBool r.arbitrationClauseEnforceable),
    ("sogo_breach_kind", jOptStr r.sogoBreachKind),
    ("implied_term_breached", jOptBool r.impliedTermBreached),
    ("exam_gate_met", jOptBool r.examGateMet),
    ("goods_accepted", jOptBool r.goodsAccepted),
    ("buyer_may_reject", jOptBool r.buyerMayReject),
    ("buyer_bound_to_return", jOptBool r.buyerBoundToReturn),
    ("available_remedy", jOptStr r.availableRemedy),
    ("cap71_s57_interlock", jOptBool r.cap71S57Interlock),
    ("lean_theorems", jArr (cecoLeanTheorems.map jStr))
  ]

/-! ## CLI Entrypoint (38 positional args after subcommand) -/

def runCecoSogoCli (args : List String) : IO UInt32 := do
  if h38 : args.length = 38 then
    let arr := args.toArray
    have hArr : arr.size = 38 := by simp [arr, h38]
    let modeStr := arr[0]'(by omega)
    let govStr := arr[1]'(by omega)
    let claimStr := arr[2]'(by omega)
    let mechStr := arr[3]'(by omega)
    let catStr := arr[4]'(by omega)
    let buyerBizStr := arr[5]'(by omega)
    let sellerBizStr := arr[6]'(by omega)
    let privateUseStr := arr[7]'(by omega)
    let auctionStr := arr[8]'(by omega)
    let writtenStdStr := arr[9]'(by omega)
    let claimantEmpStr := arr[10]'(by omega)
    let intlStr := arr[11]'(by omega)
    let hkChoiceStr := arr[12]'(by omega)
    let foreignLawStr := arr[13]'(by omega)
    let evadesStr := arr[14]'(by omega)
    let hkStepsStr := arr[15]'(by omega)
    let claimedLossStr := arr[16]'(by omega)
    let capStr := arr[17]'(by omega)
    let sch2MetStr := arr[18]'(by omega)
    let reasSatStr := arr[19]'(by omega)
    let postConsentStr := arr[20]'(by omega)
    let consumerInvStr := arr[21]'(by omega)
    let breachKindStr := arr[22]'(by omega)
    let defectDiscStr := arr[23]'(by omega)
    let examRevStr := arr[24]'(by omega)
    let purposeRelStr := arr[25]'(by omega)
    let bulkMatchStr := arr[26]'(by omega)
    let latentDefStr := arr[27]'(by omega)
    let deliveredStr := arr[28]'(by omega)
    let prevExamStr := arr[29]'(by omega)
    let examOppStr := arr[30]'(by omega)
    let expressAccStr := arr[31]'(by omega)
    let inconsActStr := arr[32]'(by omega)
    let subSaleStr := arr[33]'(by omega)
    let daysRetStr := arr[34]'(by omega)
    let reasDaysStr := arr[35]'(by omega)
    let isGoodsStr := arr[36]'(by omega)
    let indepTortStr := arr[37]'(by omega)
    let res : Except String String := do
      let mode ← match parseMode modeStr with
        | some m => .ok m
        | none => .error s!"Invalid mode: {modeStr}"
      let govDt ← parseIsoReq "governing_date" govStr
      let cap71InForce := decide (govDt.toKey ≥ cap71Cutoff.toKey)
      let cap609InForce := decide (govDt.toKey ≥ cap609Cutoff.toKey)
      match mode with
      | .exemptionClauseControl =>
        for (name, val) in [
          ("post_dispute_written_consent", postConsentStr),
          ("consumer_invoked_arbitration", consumerInvStr),
          ("sogo_breach_kind", breachKindStr),
          ("defect_drawn_to_attention_pre_contract", defectDiscStr),
          ("pre_contract_exam_would_reveal", examRevStr),
          ("purpose_made_known_and_relied", purposeRelStr),
          ("bulk_corresponds_with_sample", bulkMatchStr),
          ("latent_unmerchantable_sample_defect", latentDefStr),
          ("goods_delivered", deliveredStr),
          ("buyer_previously_examined", prevExamStr),
          ("reasonable_exam_opportunity_given", examOppStr),
          ("express_intimation_of_acceptance", expressAccStr),
          ("act_inconsistent_with_ownership", inconsActStr),
          ("sub_sale_or_disposition_only", subSaleStr),
          ("days_retained_without_rejection", daysRetStr),
          ("reasonable_time_days", reasDaysStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode field: {name}"
        let claim ← match parseClaimKind claimStr with
          | some c => .ok c
          | none => .error s!"Invalid claim_kind: {claimStr}"
        let mech ← match parseMechanism mechStr with
          | some m => .ok m
          | none => .error s!"Invalid mechanism: {mechStr}"
        let cat ← match parseCategory catStr with
          | some c => .ok c
          | none => .error s!"Invalid contract_category: {catStr}"
        let buyerBiz ← parseBoolStrict "buyer_is_business" buyerBizStr
        let sellerBiz ← parseBoolStrict "seller_is_business" sellerBizStr
        let privateUse ← parseBoolStrict "goods_ordinarily_private_use" privateUseStr
        let auction ← parseBoolStrict "sale_by_auction_or_tender" auctionStr
        let writtenStd ← parseBoolStrict "written_standard_terms" writtenStdStr
        let claimantEmpOpt ← parseBoolOpt "claimant_is_employee" claimantEmpStr
        let intl ← parseBoolStrict "international_supply_qualifies" intlStr
        let hkChoice ← parseBoolStrict "hk_law_only_by_choice" hkChoiceStr
        let foreignLaw ← parseBoolStrict "foreign_choice_of_law" foreignLawStr
        let evadesOpt ← parseBoolOpt "foreign_choice_evades_ceco" evadesStr
        let hkStepsOpt ← parseBoolOpt "hk_consumer_essential_steps_in_hk" hkStepsStr
        let claimedLoss ← parseNatReq "claimed_loss_cents" claimedLossStr 0 maxAmountCentsBound
        let capOpt ← parseNatOpt "liability_cap_cents" capStr 0 maxAmountCentsBound
        let sch2MetOpt ← parseNatOpt "sch2_factors_met_count" sch2MetStr 0 sch2GuidelineCount
        let reasSatOpt ← parseBoolOpt "reasonableness_satisfied" reasSatStr
        let isGoodsOpt ← parseBoolOpt "is_goods_contract" isGoodsStr
        let indepTortOpt ← parseBoolOpt "is_independent_tort_negligence" indepTortStr
        if hkChoice && foreignLaw then
          .error "hk_law_only_by_choice and foreign_choice_of_law cannot both be true"
        if !foreignLaw && (evadesOpt.isSome || hkStepsOpt.isSome) then
          .error "foreign_choice_evades_ceco and hk_consumer_essential_steps_in_hk require foreign_choice_of_law=true"
        let claimantIsEmp ←
          if isSch1Employment cat then
            match claimantEmpOpt with
            | some b => .ok b
            | none => .error "claimant_is_employee is required for employment_contract"
          else
            if claimantEmpOpt.isSome then
              .error "claimant_is_employee is only valid for employment_contract"
            else .ok false
        if isGoodsClaim claim && isGoodsOpt == some false then
          .error "is_goods_contract cannot be false for sale or supply of goods claims"
        let isGoods := isGoodsOpt.getD true
        let isIndepTort ←
          if !isNegligenceClaim claim then
            if indepTortOpt.isSome then
              .error "is_independent_tort_negligence is only valid for negligence claim kinds"
            else .ok false
          else .ok (indepTortOpt.getD false)
        let consumer := dealsAsConsumer buyerBiz sellerBiz privateUse isGoods auction
        let ev := evalExemptionClause cap71InForce claim mech cat consumer sellerBiz writtenStd
          claimantIsEmp intl isIndepTort hkChoice foreignLaw (evadesOpt.getD false) (hkStepsOpt.getD false) reasSatOpt
        let (enfCap, recLoss, effExcl) :=
          match ev.effective with
          | none => (none, none, none)
          | some true =>
            let (rec, excl) := computeLossSplit claimedLoss capOpt
            (capOpt, some rec, some excl)
          | some false => (none, some claimedLoss, some 0)
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := if cap71InForce then "cap71_ceco_post_1990" else "pre_cap71_common_law"
          governingDate := govDt
          cap71InForce := cap71InForce
          statutoryCitation := ev.citation
          dealsAsConsumer? := some consumer
          clauseOutcome := some ev.outcome.toSlug
          clauseEffective := ev.effective
          reasonablenessGateRequired := some ev.reasonablenessRequired
          reasonablenessSatisfied := if ev.reasonablenessRequired then reasSatOpt else none
          schedule2GuidelineCount := some sch2GuidelineCount
          sch2FactorsMetCount := sch2MetOpt
          s16DeathPiCaveat := some ev.s16DeathPiCaveat
          claimedLossCents := some claimedLoss
          liabilityCapCents := capOpt
          enforceableCapCents := enfCap
          recoverableLossCents := recLoss
          effectiveExclusionCents := effExcl
        })
      | .consumerArbitrationGate =>
        for (name, val) in [
          ("claim_kind", claimStr),
          ("mechanism", mechStr),
          ("contract_category", catStr),
          ("written_standard_terms", writtenStdStr),
          ("claimant_is_employee", claimantEmpStr),
          ("international_supply_qualifies", intlStr),
          ("hk_law_only_by_choice", hkChoiceStr),
          ("claimed_loss_cents", claimedLossStr),
          ("liability_cap_cents", capStr),
          ("sch2_factors_met_count", sch2MetStr),
          ("reasonableness_satisfied", reasSatStr),
          ("sogo_breach_kind", breachKindStr),
          ("defect_drawn_to_attention_pre_contract", defectDiscStr),
          ("pre_contract_exam_would_reveal", examRevStr),
          ("purpose_made_known_and_relied", purposeRelStr),
          ("bulk_corresponds_with_sample", bulkMatchStr),
          ("latent_unmerchantable_sample_defect", latentDefStr),
          ("goods_delivered", deliveredStr),
          ("buyer_previously_examined", prevExamStr),
          ("reasonable_exam_opportunity_given", examOppStr),
          ("express_intimation_of_acceptance", expressAccStr),
          ("act_inconsistent_with_ownership", inconsActStr),
          ("sub_sale_or_disposition_only", subSaleStr),
          ("days_retained_without_rejection", daysRetStr),
          ("reasonable_time_days", reasDaysStr),
          ("is_independent_tort_negligence", indepTortStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode field: {name}"
        let buyerBiz ← parseBoolStrict "buyer_is_business" buyerBizStr
        let sellerBiz ← parseBoolStrict "seller_is_business" sellerBizStr
        let privateUse ← parseBoolStrict "goods_ordinarily_private_use" privateUseStr
        let auction ← parseBoolStrict "sale_by_auction_or_tender" auctionStr
        let foreignLaw ← parseBoolStrict "foreign_choice_of_law" foreignLawStr
        let evadesOpt ← parseBoolOpt "foreign_choice_evades_ceco" evadesStr
        let hkStepsOpt ← parseBoolOpt "hk_consumer_essential_steps_in_hk" hkStepsStr
        let postConsent ← parseBoolStrict "post_dispute_written_consent" postConsentStr
        let consumerInv ← parseBoolStrict "consumer_invoked_arbitration" consumerInvStr
        let isGoodsOpt ← parseBoolOpt "is_goods_contract" isGoodsStr
        if !foreignLaw && (evadesOpt.isSome || hkStepsOpt.isSome) then
          .error "foreign_choice_evades_ceco and hk_consumer_essential_steps_in_hk require foreign_choice_of_law=true"
        let isGoods := isGoodsOpt.getD true
        let consumer := dealsAsConsumer buyerBiz sellerBiz privateUse isGoods auction
        let (enf, outcome, cit) :=
          evalArbitrationGate cap71InForce cap609InForce consumer foreignLaw
            (evadesOpt.getD false) (hkStepsOpt.getD false) postConsent consumerInv
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := if cap71InForce then "cap71_ceco_post_1990" else "pre_cap71_common_law"
          governingDate := govDt
          cap71InForce := cap71InForce
          statutoryCitation := cit
          dealsAsConsumer? := some consumer
          clauseOutcome := some outcome
          clauseEffective := some enf
          arbitrationClauseEnforceable := some enf
        })
      | .sogoImpliedTermsAcceptance =>
        for (name, val) in [
          ("claim_kind", claimStr),
          ("mechanism", mechStr),
          ("contract_category", catStr),
          ("buyer_is_business", buyerBizStr),
          ("goods_ordinarily_private_use", privateUseStr),
          ("sale_by_auction_or_tender", auctionStr),
          ("written_standard_terms", writtenStdStr),
          ("claimant_is_employee", claimantEmpStr),
          ("international_supply_qualifies", intlStr),
          ("hk_law_only_by_choice", hkChoiceStr),
          ("foreign_choice_of_law", foreignLawStr),
          ("foreign_choice_evades_ceco", evadesStr),
          ("hk_consumer_essential_steps_in_hk", hkStepsStr),
          ("claimed_loss_cents", claimedLossStr),
          ("liability_cap_cents", capStr),
          ("sch2_factors_met_count", sch2MetStr),
          ("reasonableness_satisfied", reasSatStr),
          ("post_dispute_written_consent", postConsentStr),
          ("consumer_invoked_arbitration", consumerInvStr),
          ("is_goods_contract", isGoodsStr),
          ("is_independent_tort_negligence", indepTortStr)
        ] do
          if val != "" then
            .error s!"Unexpected cross-mode field: {name}"
        let breachKind ← match parseSogoBreach breachKindStr with
          | some b => .ok b
          | none => .error s!"Invalid sogo_breach_kind: {breachKindStr}"
        let sellerBiz ← parseBoolStrict "seller_is_business" sellerBizStr
        let defectDisc ← parseBoolStrict "defect_drawn_to_attention_pre_contract" defectDiscStr
        let examRev ← parseBoolStrict "pre_contract_exam_would_reveal" examRevStr
        let purposeRel ← parseBoolStrict "purpose_made_known_and_relied" purposeRelStr
        let bulkMatch ← parseBoolStrict "bulk_corresponds_with_sample" bulkMatchStr
        let latentDef ← parseBoolStrict "latent_unmerchantable_sample_defect" latentDefStr
        let delivered ← parseBoolStrict "goods_delivered" deliveredStr
        let prevExam ← parseBoolStrict "buyer_previously_examined" prevExamStr
        let examOpp ← parseBoolStrict "reasonable_exam_opportunity_given" examOppStr
        let expressAcc ← parseBoolStrict "express_intimation_of_acceptance" expressAccStr
        let inconsAct ← parseBoolStrict "act_inconsistent_with_ownership" inconsActStr
        let subSale ← parseBoolStrict "sub_sale_or_disposition_only" subSaleStr
        let daysRet ← parseNatReq "days_retained_without_rejection" daysRetStr 0 maxRetentionDaysBound
        let reasDays ← parseNatReq "reasonable_time_days" reasDaysStr 1 maxRetentionDaysBound
        let breached := evalSogoBreached breachKind sellerBiz defectDisc prevExam examRev purposeRel bulkMatch latentDef
        let examGate := prevExam || examOpp
        let accepted := evalGoodsAccepted delivered prevExam examOpp expressAcc inconsAct subSale daysRet reasDays
        let (remedy, mayReject) := evalSogoRemedy breachKind breached accepted
        let boundReturn : Option Bool := if delivered && mayReject then some false else none
        .ok (renderReceiptJson {
          mode := mode
          regimeApplied := if cap71InForce then "cap26_with_cap71_interlock" else "cap26_pre_cap71"
          governingDate := govDt
          cap71InForce := cap71InForce
          statutoryCitation := sogoCitation cap71InForce breachKind
          sogoBreachKind := some breachKind.toSlug
          impliedTermBreached := some breached
          examGateMet := some examGate
          goodsAccepted := some accepted
          buyerMayReject := some mayReject
          buyerBoundToReturn := boundReturn
          availableRemedy := some remedy.toSlug
          cap71S57Interlock := some cap71InForce
        })
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  else
    IO.eprintln "Usage: hk-rules cap71-ceco-sogo <38 positional args>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap71-ceco-sogo", runCecoSogoCli)
]

end HKRules.Rules.Cap71.CecoSaleOfGoods
