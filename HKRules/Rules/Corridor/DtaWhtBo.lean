/-
  HKRules.Rules.Corridor.DtaWhtBo
  Clean-room formalization of the Hong Kong + Mainland China + Singapore cross-border
  dividend and royalty withholding tax (WHT), SAT Public Notice [2018] No. 9 beneficial
  ownership, 12-month continuous >=25% equity gates, and destination inbound tax corridor
  (HK Cap. 112 Part 4 Div. 3A FSIE / OECD IP nexus / s. 21A delegating to Tier-3 Tax2026,
  Singapore ITA s. 13(8) & 17% royalty exclusion, and PRC EIT Art. 23 direct WHT credit),
  enforcing the absence of any HK-Singapore Comprehensive DTA and honest Tier 1 step-down
  past `covered_until` (2027-03-31).

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money
import HKRules.Rules.IRD.Tax2026

namespace HKRules.Rules.Corridor.DtaWhtBo

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money
open HKRules.Rules.IRD.Tax2026 (evalCorpProfitsTaxCents)

/-! ## Statutory Constants & Effective Dates -/

def ruleId : String := "corridor.hk_cn_sg.dta_wht_beneficial_ownership"
def bpsDenom : Nat := 10000
def maxCents : Cents := 10000000000000000
def maxBps : Nat := 10000
def maxMonths : Nat := 1200

def minPaymentDate : YMD := { year := 2008, month := 1, day := 1 }
def maxPaymentDate : YMD := { year := 2100, month := 12, day := 31 }
def coveredUntilDate : YMD := { year := 2027, month := 3, day := 31 }
def fourthProtocolDate : YMD := { year := 2015, month := 12, day := 29 }
def satPn9Date : YMD := { year := 2018, month := 4, day := 1 }
def fsieStartDate : YMD := { year := 2023, month := 1, day := 1 }

def hkS21aStandardDeemedBps : Nat := 3000
def hkS21aAssociatedOriginIpDeemedBps : Nat := 10000
def hkTwoTierInitialRateBps : Nat := 825
def hkFlatRateBps : Nat := 1650
def hkFsieMinEquityBps : Nat := 500
def hkFsieMinHoldingMonths : Nat := 12
def hkFsieSwitchoverMinHeadlineBps : Nat := 1500

def cnDividendWhtBps : Nat := 1000
def cnRoyaltyWhtBps : Nat := 1000
def cnDtaMinEquityBps : Nat := 2500
def cnDtaMinMonths : Nat := 12
def cnInboundCitBps : Nat := 2500

def sgRoyaltyWhtBps : Nat := 1000
def sgS138MinHeadlineBps : Nat := 1500
def sgCitBps : Nat := 1700

def leanTheorems : List String := [
  "HKRules.Rules.Corridor.DtaWhtBo.hk_sg_no_comprehensive_dta",
  "HKRules.Rules.Corridor.DtaWhtBo.beneficial_owner_no_dta_false",
  "HKRules.Rules.Corridor.DtaWhtBo.pn9_art4_dividend_only_and_post_commencement",
  "HKRules.Rules.Corridor.DtaWhtBo.pn9_art3_lookthrough_dividend_only",
  "HKRules.Rules.Corridor.DtaWhtBo.cn_dividend_treaty_cap_25pct_12m_cliff",
  "HKRules.Rules.Corridor.DtaWhtBo.cn_hk_aircraft_fourth_protocol_cliff",
  "HKRules.Rules.Corridor.DtaWhtBo.effective_source_wht_le_domestic",
  "HKRules.Rules.Corridor.DtaWhtBo.hk_s21a_deemed_profit_rate_exact",
  "HKRules.Rules.Corridor.DtaWhtBo.sg_s13_8_royalty_never_exempt_when_remitted",
  "HKRules.Rules.Corridor.DtaWhtBo.sg_s13_8_dividend_exempt_iff",
  "HKRules.Rules.Corridor.DtaWhtBo.hk_fsie_dividend_switchover_low_headline",
  "HKRules.Rules.Corridor.DtaWhtBo.hk_fsie_marketing_ip_no_nexus_exemption",
  "HKRules.Rules.Corridor.DtaWhtBo.hk_non_ip_leasing_hk_sourced_overrides_fsie",
  "HKRules.Rules.Corridor.DtaWhtBo.leg_total_leakage_le_gross_and_conservation",
  "HKRules.Rules.Corridor.DtaWhtBo.corridor_min_max_and_advantage_exact",
  "HKRules.Rules.Corridor.DtaWhtBo.corridor_schedule_coverage_stepdown_honesty"
]

/-! ## Domain Types -/

inductive Jurisdiction where
  | cn
  | hk
  | sg
  deriving Repr, DecidableEq

def Jurisdiction.toCode : Jurisdiction → String
  | .cn => "CN"
  | .hk => "HK"
  | .sg => "SG"

def Jurisdiction.defaultHeadlineCitBps : Jurisdiction → Nat
  | .cn => cnInboundCitBps
  | .hk => hkFlatRateBps
  | .sg => sgCitBps

def parseJurisdiction : String → Option Jurisdiction
  | "CN" => some .cn
  | "HK" => some .hk
  | "SG" => some .sg
  | _ => none

inductive IncomeType where
  | dividend
  | royalty
  deriving Repr, DecidableEq

def IncomeType.toSlug : IncomeType → String
  | .dividend => "dividend"
  | .royalty => "royalty"

def parseIncomeType : String → Option IncomeType
  | "dividend" => some .dividend
  | "royalty" => some .royalty
  | _ => none

inductive RoyaltyCategory where
  | generalIp
  | icsEquipment
  | aircraftOrShipLeasing
  deriving Repr, DecidableEq

def RoyaltyCategory.toSlug : RoyaltyCategory → String
  | .generalIp => "general_ip"
  | .icsEquipment => "industrial_commercial_scientific_equipment"
  | .aircraftOrShipLeasing => "aircraft_or_ship_leasing"

def parseRoyaltyCategory : String → Option RoyaltyCategory
  | "general_ip" => some .generalIp
  | "industrial_commercial_scientific_equipment" => some .icsEquipment
  | "aircraft_or_ship_leasing" => some .aircraftOrShipLeasing
  | _ => none

inductive ApplicantType where
  | unlistedCompany
  | listedCompany
  | governmentOrSovereign
  | individual
  deriving Repr, DecidableEq

def parseApplicantType : String → Option ApplicantType
  | "unlisted_company" => some .unlistedCompany
  | "listed_company" => some .listedCompany
  | "government_or_sovereign" => some .governmentOrSovereign
  | "individual" => some .individual
  | _ => none

inductive TreatyPair where
  | cnHk
  | cnSg
  | hkSg
  deriving Repr, DecidableEq

def TreatyPair.toKey : TreatyPair → String
  | .cnHk => "CN_HK"
  | .cnSg => "CN_SG"
  | .hkSg => "HK_SG"

def TreatyPair.instrument : TreatyPair → String
  | .cnHk => "2006 Mainland-HKSAR CDTA (with 2nd, 3rd, 4th & 5th Protocols)"
  | .cnSg => "2007 PRC-Singapore DTA (with Protocols)"
  | .hkSg => "2003 HKSAR-Singapore Airline and Shipping Income Agreement only (no CDTA)"

def TreatyPair.comprehensiveDta : TreatyPair → Bool
  | .cnHk => true
  | .cnSg => true
  | .hkSg => false

def pairOf : Jurisdiction → Jurisdiction → TreatyPair
  | .cn, .hk | .hk, .cn => .cnHk
  | .cn, .sg | .sg, .cn => .cnSg
  | _, _ => .hkSg

structure RouteConfig where
  applicantType : ApplicantType
  hasTaxResidenceCertificate : Bool
  passesPrincipalPurposeTest : Bool
  directEquityHoldingBps : Nat
  continuousHoldingMonthsPrior : Nat
  hasSubstantiveOperatingActivities : Bool
  obligatedToDistribute50PctWithin12m : Bool
  whollyOwnedBySameJurisdictionListedOrGov : Bool
  sameJurisdiction100PctBoParent : Bool
  qualifiedSameOrLowerTreaty100PctBoParent : Bool
  remittedOrReceivedInDestination : Bool
  isMneEntity : Bool
  meetsFsieEconomicSubstance : Bool
  ipNexusQualifiedRatioBps : Nat
  isMarketingOrTrademarkIp : Bool
  leasingProfitsHkSourced : Bool
  hkTwoTierElected : Bool
  deriving Repr, DecidableEq

structure CorridorInput where
  paymentDate : YMD
  source : Jurisdiction
  incomeType : IncomeType
  grossPaymentCents : Nat
  royaltyCategory : RoyaltyCategory
  hkPayerAssociated : Bool
  hkIpPreviouslyOwnedInHk : Bool
  hkNonResidentTwoTierElected : Bool
  sourceHeadlineCitBps : Nat
  underlyingProfitsSubjectToTax : Bool
  hkRoute : RouteConfig
  sgRoute : RouteConfig
  cnRoute : RouteConfig
  deriving Repr, DecidableEq

def routeFor (inp : CorridorInput) : Jurisdiction → RouteConfig
  | .hk => inp.hkRoute
  | .sg => inp.sgRoute
  | .cn => inp.cnRoute

def targetRecipients : Jurisdiction → List Jurisdiction
  | .cn => [.hk, .sg]
  | .hk => [.sg, .cn]
  | .sg => [.hk, .cn]

structure HkProfitsReceipt where
  assessableProfitsCents : Nat
  twoTierElected : Bool
  taxBeforeReductionCents : Nat
  taxReductionMaxPerCaseCents : Nat
  taxReductionCents : Nat
  taxPayableCents : Nat
  twoTierSavingsCents : Nat
  deriving Repr, DecidableEq

def evalHkProfitsReceipt (assessableProfitsCents : Nat) (twoTierElected : Bool) : HkProfitsReceipt :=
  let tax := evalCorpProfitsTaxCents assessableProfitsCents twoTierElected
  let flatTax := (assessableProfitsCents * 165) / 1000
  {
    assessableProfitsCents := assessableProfitsCents
    twoTierElected := twoTierElected
    taxBeforeReductionCents := tax
    taxReductionMaxPerCaseCents := 0
    taxReductionCents := 0
    taxPayableCents := tax
    twoTierSavingsCents := flatTax - tax
  }

/-! ## Beneficial Ownership & Treaty Cap -/

def evalBeneficialOwnership
    (source : Jurisdiction)
    (incomeType : IncomeType)
    (payDate : YMD)
    (cfg : RouteConfig)
    (comprehensiveDta : Bool)
    (domesticWhtCents : Nat) : Bool × String :=
  if !comprehensiveDta then
    (false, "no_comprehensive_dta")
  else if domesticWhtCents == 0 && (source == .hk || source == .sg) && incomeType == .dividend then
    (true, "not_required_zero_domestic_wht")
  else
    let pn9Active := decide (payDate.toKey ≥ satPn9Date.toKey)
    if incomeType == .dividend && pn9Active && source == .cn &&
        (cfg.applicantType == .listedCompany ||
         cfg.applicantType == .governmentOrSovereign ||
         cfg.applicantType == .individual ||
         cfg.whollyOwnedBySameJurisdictionListedOrGov) then
      (true, "pn9_art4_dividend_safe_harbour")
    else if cfg.hasSubstantiveOperatingActivities && !cfg.obligatedToDistribute50PctWithin12m then
      (true, "substantive_operations")
    else if incomeType == .dividend && pn9Active && source == .cn && cfg.sameJurisdiction100PctBoParent then
      (true, "pn9_art3_same_jurisdiction_lookthrough")
    else if incomeType == .dividend && pn9Active && source == .cn && cfg.qualifiedSameOrLowerTreaty100PctBoParent then
      (true, "pn9_art3_same_or_lower_treaty_lookthrough")
    else
      (false, "failed_conduit_or_no_substance")

def evalTreatyCapBps
    (pair : TreatyPair)
    (payDate : YMD)
    (incomeType : IncomeType)
    (royaltyCat : RoyaltyCategory)
    (cfg : RouteConfig)
    (treatyGatesOk : Bool) : Option Nat :=
  if !treatyGatesOk then
    none
  else
    match incomeType with
    | .dividend =>
      let isCorp := cfg.applicantType != .individual
      let qualifies2512 :=
        isCorp &&
        decide (cfg.directEquityHoldingBps ≥ cnDtaMinEquityBps) &&
        decide (cfg.continuousHoldingMonthsPrior ≥ cnDtaMinMonths)
      match pair with
      | .cnHk | .cnSg => some (if qualifies2512 then 500 else 1000)
      | .hkSg => none
    | .royalty =>
      match pair, royaltyCat with
      | .cnHk, .aircraftOrShipLeasing =>
        if payDate.toKey < fourthProtocolDate.toKey then some 700 else some 500
      | .cnHk, .icsEquipment => some 700
      | .cnHk, .generalIp => some 700
      | .cnSg, .aircraftOrShipLeasing => some 600
      | .cnSg, .icsEquipment => some 600
      | .cnSg, .generalIp => some 1000
      | .hkSg, _ => none

def evalSourceWht
    (source : Jurisdiction)
    (incomeType : IncomeType)
    (grossCents : Nat)
    (hkAssoc hkPrevIp hkNrTwoTier : Bool) : Nat × Nat × Option Nat × Option HkProfitsReceipt :=
  match source with
  | .cn =>
    let rate := if incomeType == .dividend then cnDividendWhtBps else cnRoyaltyWhtBps
    (rate, (grossCents * rate) / bpsDenom, none, none)
  | .sg =>
    let rate := if incomeType == .dividend then 0 else sgRoyaltyWhtBps
    (rate, (grossCents * rate) / bpsDenom, none, none)
  | .hk =>
    match incomeType with
    | .dividend =>
      (0, 0, some 0, some (evalHkProfitsReceipt 0 hkNrTwoTier))
    | .royalty =>
      let deemedBps := if hkAssoc && hkPrevIp then hkS21aAssociatedOriginIpDeemedBps else hkS21aStandardDeemedBps
      let deemedProfits := (grossCents * deemedBps) / bpsDenom
      let hkRec := evalHkProfitsReceipt deemedProfits hkNrTwoTier
      let domWht := hkRec.taxPayableCents
      let initRate := if hkNrTwoTier then hkTwoTierInitialRateBps else hkFlatRateBps
      let domRate :=
        if grossCents > 0 then (domWht * bpsDenom) / grossCents
        else (initRate * deemedBps) / bpsDenom
      (domRate, domWht, some deemedBps, some hkRec)

def applyTreatyCap (grossCents domRateBps domWhtCents : Nat) (capBps? : Option Nat) : Nat × Bool × Nat :=
  match capBps? with
  | some cap =>
    let capCents := (grossCents * cap) / bpsDenom
    let eff := if domWhtCents ≤ capCents then domWhtCents else capCents
    let relief := decide (eff < domWhtCents)
    let effBps :=
      if grossCents > 0 then (eff * bpsDenom) / grossCents
      else if cap < domRateBps then cap else domRateBps
    (eff, relief, effBps)
  | none =>
    let effBps := if grossCents > 0 then (domWhtCents * bpsDenom) / grossCents else domRateBps
    (domWhtCents, false, effBps)

/-! ## Inbound Destination Tax Evaluation -/

structure InboundResult where
  exempt : Bool
  basis : String
  residualTaxCents : Nat
  hkTaxableCents? : Option Nat
  hkCreditedWhtCents? : Option Nat
  hkReceipt? : Option HkProfitsReceipt
  deriving Repr, DecidableEq

def evalHkInbound
    (payDate : YMD)
    (incomeType : IncomeType)
    (royaltyCat : RoyaltyCategory)
    (grossCents effSourceWhtCents sourceHeadlineBps : Nat)
    (subjectToTax comprehensiveDta : Bool)
    (cfg : RouteConfig) : InboundResult :=
  let fsieActive := decide (payDate.toKey ≥ fsieStartDate.toKey)
  let (destExempt, destBasis, hkTaxable, rawWhtCredit) :=
    if incomeType == .royalty && royaltyCat != .generalIp then
      if cfg.leasingProfitsHkSourced then
        if comprehensiveDta then
          (false, "hk_sourced_leasing_profits_tax_with_ftc", grossCents, effSourceWhtCents)
        else
          (false, "hk_sourced_leasing_profits_tax_no_sg_ftc", grossCents, 0)
      else
        (true, "outside_fsie_scope_source_rules", 0, 0)
    else if !fsieActive then
      (true, "pre_2023_territorial_offshore", 0, 0)
    else if !cfg.remittedOrReceivedInDestination then
      (true, "not_received_in_hk", 0, 0)
    else if !cfg.isMneEntity then
      (true, "non_mne_territorial_offshore", 0, 0)
    else if incomeType == .dividend then
      if cfg.meetsFsieEconomicSubstance then
        (true, "fsie_economic_substance", 0, 0)
      else if cfg.directEquityHoldingBps ≥ hkFsieMinEquityBps &&
              cfg.continuousHoldingMonthsPrior ≥ hkFsieMinHoldingMonths then
        if sourceHeadlineBps < hkFsieSwitchoverMinHeadlineBps then
          (false, "fsie_s15o_low_headline_tax_switchover_ftc", grossCents, effSourceWhtCents)
        else if !subjectToTax then
          (false, "fsie_s15o_subject_to_tax_failed_ftc", grossCents, effSourceWhtCents)
        else
          (true, "fsie_s15n_participation_exemption", 0, 0)
      else
        (false, "fsie_taxable_no_substance_or_participation_ftc", grossCents, effSourceWhtCents)
    else
      let exemptRatio := if cfg.isMarketingOrTrademarkIp then 0 else cfg.ipNexusQualifiedRatioBps
      let exemptCents := (grossCents * exemptRatio) / bpsDenom
      let taxableCents := grossCents - exemptCents
      if taxableCents == 0 then
        (true, "fsie_oecd_ip_nexus_100pct_exempt", 0, 0)
      else
        let basis :=
          if cfg.isMarketingOrTrademarkIp then "fsie_marketing_ip_excluded_from_nexus_ftc"
          else "fsie_partial_or_zero_ip_nexus_ftc"
        let rawCredit := if grossCents > 0 then (effSourceWhtCents * taxableCents) / grossCents else 0
        (false, basis, taxableCents, rawCredit)
  let hkRec := evalHkProfitsReceipt hkTaxable cfg.hkTwoTierElected
  let (credited, residual) :=
    if hkTaxable == 0 then (0, 0)
    else
      let c := if hkRec.taxPayableCents ≤ rawWhtCredit then hkRec.taxPayableCents else rawWhtCredit
      (c, hkRec.taxPayableCents - c)
  {
    exempt := destExempt
    basis := destBasis
    residualTaxCents := residual
    hkTaxableCents? := some hkTaxable
    hkCreditedWhtCents? := some credited
    hkReceipt? := some hkRec
  }

def evalSgInbound
    (incomeType : IncomeType)
    (grossCents effSourceWhtCents sourceHeadlineBps : Nat)
    (subjectToTax : Bool)
    (cfg : RouteConfig) : InboundResult :=
  if !cfg.remittedOrReceivedInDestination then
    { exempt := true, basis := "unremitted_offshore_income", residualTaxCents := 0,
      hkTaxableCents? := none, hkCreditedWhtCents? := none, hkReceipt? := none }
  else if incomeType == .dividend then
    if sourceHeadlineBps ≥ sgS138MinHeadlineBps && subjectToTax then
      { exempt := true, basis := "ita_s13_8_foreign_dividend_exemption", residualTaxCents := 0,
        hkTaxableCents? := none, hkCreditedWhtCents? := none, hkReceipt? := none }
    else
      let sgGross := (grossCents * sgCitBps) / bpsDenom
      { exempt := false, basis := "ita_s13_8_failed_taxable_17pct_with_ftc",
        residualTaxCents := sgGross - effSourceWhtCents,
        hkTaxableCents? := none, hkCreditedWhtCents? := none, hkReceipt? := none }
  else
    let sgGross := (grossCents * sgCitBps) / bpsDenom
    { exempt := false, basis := "ita_royalty_outside_s13_8_taxable_17pct_with_ftc",
      residualTaxCents := sgGross - effSourceWhtCents,
      hkTaxableCents? := none, hkCreditedWhtCents? := none, hkReceipt? := none }

def evalCnInbound (grossCents effSourceWhtCents : Nat) : InboundResult :=
  let cnGross := (grossCents * cnInboundCitBps) / bpsDenom
  {
    exempt := false
    basis := "prc_eit_art23_worldwide_25pct_direct_wht_credit"
    residualTaxCents := cnGross - effSourceWhtCents
    hkTaxableCents? := none
    hkCreditedWhtCents? := none
    hkReceipt? := none
  }

/-! ## Corridor Leg & Top-Level Evaluation -/

structure LegResult where
  source : Jurisdiction
  recipient : Jurisdiction
  pair : TreatyPair
  verificationTier : VerificationTier
  comprehensiveDta : Bool
  boQualified : Bool
  boBasis : String
  treatyGatesSatisfied : Bool
  treatyReliefApplied : Bool
  domRateBps : Nat
  domWhtCents : Nat
  treatyCapBps? : Option Nat
  effSourceWhtBps : Nat
  effSourceWhtCents : Nat
  destExempt : Bool
  destBasis : String
  destResidualTaxCents : Nat
  totalLeakageCents : Nat
  netAfterAllTaxCents : Nat
  hkDeemedProfitBps? : Option Nat
  hkTaxableCents? : Option Nat
  hkCreditedWhtCents? : Option Nat
  deriving Repr, DecidableEq

def scheduleCoverageComplete (payDate : YMD) : Bool :=
  decide (payDate.toKey ≤ coveredUntilDate.toKey)

def tierForDate (payDate : YMD) : VerificationTier :=
  if scheduleCoverageComplete payDate then .tier3Lean4Proved else .tier1OfficialVectors

def activeLeanTheorems (payDate : YMD) : List String :=
  if scheduleCoverageComplete payDate then leanTheorems else []

def evalLeg (inp : CorridorInput) (recipient : Jurisdiction) : LegResult × Option HkProfitsReceipt :=
  let pair := pairOf inp.source recipient
  let comprehensive := pair.comprehensiveDta
  let cfg := routeFor inp recipient
  let (domRateBps, domWhtCents, hkDeemedBps?, srcHkRec?) :=
    evalSourceWht inp.source inp.incomeType inp.grossPaymentCents
      inp.hkPayerAssociated inp.hkIpPreviouslyOwnedInHk inp.hkNonResidentTwoTierElected
  let (boOk, boBasis) :=
    evalBeneficialOwnership inp.source inp.incomeType inp.paymentDate cfg comprehensive domWhtCents
  let treatyGatesOk :=
    comprehensive && cfg.hasTaxResidenceCertificate && cfg.passesPrincipalPurposeTest && boOk
  let treatyCapBps? :=
    evalTreatyCapBps pair inp.paymentDate inp.incomeType inp.royaltyCategory cfg treatyGatesOk
  let (effSourceWhtCents, treatyReliefApplied, effSourceWhtBps) :=
    applyTreatyCap inp.grossPaymentCents domRateBps domWhtCents treatyCapBps?
  let inbound :=
    match recipient with
    | .hk =>
      evalHkInbound inp.paymentDate inp.incomeType inp.royaltyCategory inp.grossPaymentCents
        effSourceWhtCents inp.sourceHeadlineCitBps inp.underlyingProfitsSubjectToTax comprehensive cfg
    | .sg =>
      evalSgInbound inp.incomeType inp.grossPaymentCents effSourceWhtCents
        inp.sourceHeadlineCitBps inp.underlyingProfitsSubjectToTax cfg
    | .cn =>
      evalCnInbound inp.grossPaymentCents effSourceWhtCents
  let totalLeakage := effSourceWhtCents + inbound.residualTaxCents
  let netAfterAll := inp.grossPaymentCents - totalLeakage
  let hkRec? := match srcHkRec? with | some r => some r | none => inbound.hkReceipt?
  ({
    source := inp.source
    recipient := recipient
    pair := pair
    verificationTier := tierForDate inp.paymentDate
    comprehensiveDta := comprehensive
    boQualified := boOk
    boBasis := boBasis
    treatyGatesSatisfied := treatyGatesOk
    treatyReliefApplied := treatyReliefApplied
    domRateBps := domRateBps
    domWhtCents := domWhtCents
    treatyCapBps? := treatyCapBps?
    effSourceWhtBps := effSourceWhtBps
    effSourceWhtCents := effSourceWhtCents
    destExempt := inbound.exempt
    destBasis := inbound.basis
    destResidualTaxCents := inbound.residualTaxCents
    totalLeakageCents := totalLeakage
    netAfterAllTaxCents := netAfterAll
    hkDeemedProfitBps? := hkDeemedBps?
    hkTaxableCents? := inbound.hkTaxableCents?
    hkCreditedWhtCents? := inbound.hkCreditedWhtCents?
  }, hkRec?)

structure CorridorResult where
  paymentDate : YMD
  source : Jurisdiction
  incomeType : IncomeType
  royaltyCategory? : Option RoyaltyCategory
  grossPaymentCents : Nat
  sourceHeadlineCitBps : Nat
  scheduleCoveredUntil : YMD
  coverageComplete : Bool
  verificationTier : VerificationTier
  citedTheorems : List String
  evaluatedRecipients : List Jurisdiction
  legs : List LegResult
  hkDomesticReceipt : HkProfitsReceipt
  lowestSourceWhtRoutes : List Jurisdiction
  lowestTotalTaxRoutes : List Jurisdiction
  lowestTotalCorridorTaxCents : Nat
  taxAdvantageBetweenRoutesCents : Nat
  deriving Repr, DecidableEq

def evalCorridor (inp : CorridorInput) : CorridorResult :=
  let recs := targetRecipients inp.source
  let legPairs := recs.map (fun r => evalLeg inp r)
  let legs := legPairs.map Prod.fst
  let hkRec :=
    match legPairs.findSome? Prod.snd with
    | some r => r
    | none => evalHkProfitsReceipt 0 false
  let minTotal :=
    match legs with
    | [l1, l2] => min l1.totalLeakageCents l2.totalLeakageCents
    | _ => 0
  let maxTotal :=
    match legs with
    | [l1, l2] => max l1.totalLeakageCents l2.totalLeakageCents
    | _ => 0
  let minWht :=
    match legs with
    | [l1, l2] => min l1.effSourceWhtCents l2.effSourceWhtCents
    | _ => 0
  let lowestTotal := (legs.filter (fun l => l.totalLeakageCents == minTotal)).map (fun l => l.recipient)
  let lowestWht := (legs.filter (fun l => l.effSourceWhtCents == minWht)).map (fun l => l.recipient)
  {
    paymentDate := inp.paymentDate
    source := inp.source
    incomeType := inp.incomeType
    royaltyCategory? := if inp.incomeType == .royalty then some inp.royaltyCategory else none
    grossPaymentCents := inp.grossPaymentCents
    sourceHeadlineCitBps := inp.sourceHeadlineCitBps
    scheduleCoveredUntil := coveredUntilDate
    coverageComplete := scheduleCoverageComplete inp.paymentDate
    verificationTier := tierForDate inp.paymentDate
    citedTheorems := activeLeanTheorems inp.paymentDate
    evaluatedRecipients := recs
    legs := legs
    hkDomesticReceipt := hkRec
    lowestSourceWhtRoutes := lowestWht
    lowestTotalTaxRoutes := lowestTotal
    lowestTotalCorridorTaxCents := minTotal
    taxAdvantageBetweenRoutesCents := maxTotal - minTotal
  }

/-! ## Formal Theorems (All General Properties) -/

/-- `pairOf a b` has `comprehensiveDta = false` if and only if the pair is HK-SG (either direction) or a self-pair. -/
theorem hk_sg_no_comprehensive_dta (a b : Jurisdiction) :
    (pairOf a b).comprehensiveDta = false ↔
      (a = .hk ∧ b = .sg) ∨ (a = .sg ∧ b = .hk) ∨ (a = b) := by
  cases a <;> cases b <;> decide

/-- Without a comprehensive DTA, beneficial ownership fails with basis `"no_comprehensive_dta"`. -/
theorem beneficial_owner_no_dta_false
    (source : Jurisdiction) (incomeType : IncomeType) (payDate : YMD)
    (cfg : RouteConfig) (domesticWhtCents : Nat) :
    evalBeneficialOwnership source incomeType payDate cfg false domesticWhtCents =
      (false, "no_comprehensive_dta") := by
  unfold evalBeneficialOwnership
  rfl

/-- SAT PN [2018] No. 9 Art. 4 safe harbour never applies to royalties, pre-commencement dates, or non-CN source. -/
theorem pn9_art4_dividend_only_and_post_commencement
    (source : Jurisdiction) (incomeType : IncomeType) (payDate : YMD)
    (cfg : RouteConfig) (comprehensiveDta : Bool) (domesticWhtCents : Nat)
    (h : incomeType = .royalty ∨ payDate.toKey < satPn9Date.toKey ∨ source ≠ .cn) :
    (evalBeneficialOwnership source incomeType payDate cfg comprehensiveDta domesticWhtCents).2 ≠
      "pn9_art4_dividend_safe_harbour" := by
  unfold evalBeneficialOwnership
  by_cases h1 : (!comprehensiveDta) = true
  · simp [h1]
  · simp only [h1]
    by_cases h2 : (domesticWhtCents == 0 && (source == .hk || source == .sg) && incomeType == .dividend) = true
    · simp [h2]
    · simp only [h2]
      have hno : (incomeType == .dividend && decide (payDate.toKey ≥ satPn9Date.toKey) && source == .cn &&
          (cfg.applicantType == .listedCompany ||
           cfg.applicantType == .governmentOrSovereign ||
           cfg.applicantType == .individual ||
           cfg.whollyOwnedBySameJurisdictionListedOrGov)) = false := by
        rcases h with rfl | hlt | hne
        · simp
        · have : decide (payDate.toKey ≥ satPn9Date.toKey) = false := decide_eq_false (by omega)
          simp [this]
        · have : (source == .cn) = false := beq_false_of_ne hne
          simp [this]
      simp only [hno, Bool.false_eq_true, ↓reduceIte]
      repeat' split
      all_goals decide

/-- SAT PN [2018] No. 9 Art. 3 look-through bases never apply to royalties, pre-commencement dates, or non-CN source. -/
theorem pn9_art3_lookthrough_dividend_only
    (source : Jurisdiction) (incomeType : IncomeType) (payDate : YMD)
    (cfg : RouteConfig) (comprehensiveDta : Bool) (domesticWhtCents : Nat)
    (h : incomeType = .royalty ∨ payDate.toKey < satPn9Date.toKey ∨ source ≠ .cn) :
    let basis := (evalBeneficialOwnership source incomeType payDate cfg comprehensiveDta domesticWhtCents).2
    basis ≠ "pn9_art3_same_jurisdiction_lookthrough" ∧
      basis ≠ "pn9_art3_same_or_lower_treaty_lookthrough" := by
  unfold evalBeneficialOwnership
  dsimp only []
  have hprefix : (incomeType == .dividend && decide (payDate.toKey ≥ satPn9Date.toKey) && source == .cn) = false := by
    rcases h with rfl | hlt | hne
    · simp
    · have : decide (payDate.toKey ≥ satPn9Date.toKey) = false := decide_eq_false (by omega)
      simp [this]
    · have : (source == .cn) = false := beq_false_of_ne hne
      simp [this]
  by_cases h1 : (!comprehensiveDta) = true
  · simp [h1]
  · simp only [h1]
    by_cases h2 : (domesticWhtCents == 0 && (source == .hk || source == .sg) && incomeType == .dividend) = true
    · simp [h2]
    · simp only [h2, ↓reduceIte, hprefix, Bool.false_and, Bool.false_eq_true]
      split <;> decide

/-- Under CN-HK or CN-SG DTA with gates satisfied, dividend treaty cap is 500 bps iff corporate holder has >=25% equity for >=12 continuous months, else 1000 bps. -/
theorem cn_dividend_treaty_cap_25pct_12m_cliff
    (pair : TreatyPair) (payDate : YMD) (royaltyCat : RoyaltyCategory) (cfg : RouteConfig)
    (hp : pair = .cnHk ∨ pair = .cnSg) :
    evalTreatyCapBps pair payDate .dividend royaltyCat cfg true =
      some (if cfg.applicantType ≠ .individual ∧
               cfg.directEquityHoldingBps ≥ cnDtaMinEquityBps ∧
               cfg.continuousHoldingMonthsPrior ≥ cnDtaMinMonths
            then 500 else 1000) := by
  unfold evalTreatyCapBps
  rcases hp with rfl | rfl <;>
    cases h : cfg.applicantType <;>
    by_cases he : cfg.directEquityHoldingBps ≥ cnDtaMinEquityBps <;>
    by_cases hm : cfg.continuousHoldingMonthsPrior ≥ cnDtaMinMonths <;>
    simp [he, hm]

/-- Under CN-HK CDTA with gates satisfied, aircraft/ship leasing royalty cap is 500 bps on/after 2015-12-29 and 700 bps before. -/
theorem cn_hk_aircraft_fourth_protocol_cliff
    (payDate : YMD) (cfg : RouteConfig) :
    evalTreatyCapBps .cnHk payDate .royalty .aircraftOrShipLeasing cfg true =
      some (if payDate.toKey < fourthProtocolDate.toKey then 700 else 500) := by
  unfold evalTreatyCapBps
  by_cases h : payDate.toKey < fourthProtocolDate.toKey <;> simp [h]

/-- Treaty capping never increases source WHT above domestic WHT, and `treatyReliefApplied` holds iff it strictly lowers it. -/
theorem effective_source_wht_le_domestic
    (grossCents domRateBps domWhtCents : Nat) (capBps? : Option Nat) :
    let (eff, relief, _) := applyTreatyCap grossCents domRateBps domWhtCents capBps?
    eff ≤ domWhtCents ∧ (relief = true ↔ eff < domWhtCents) := by
  unfold applyTreatyCap
  cases capBps? with
  | none =>
    simp
  | some cap =>
    dsimp
    split <;> simp <;> omega

/-- For HK-source royalties, s. 21A deemed profit ratio is 10000 bps iff payer is associated and IP was previously owned in HK, else 3000 bps, and domestic WHT equals Tier-3 `evalCorpProfitsTaxCents`. -/
theorem hk_s21a_deemed_profit_rate_exact
    (grossCents : Nat) (hkAssoc hkPrevIp hkNrTwoTier : Bool) :
    let deemedBps := if hkAssoc && hkPrevIp then hkS21aAssociatedOriginIpDeemedBps else hkS21aStandardDeemedBps
    let (_, domWht, deemed?, _) := evalSourceWht .hk .royalty grossCents hkAssoc hkPrevIp hkNrTwoTier
    deemed? = some deemedBps ∧
      domWht = evalCorpProfitsTaxCents ((grossCents * deemedBps) / bpsDenom) hkNrTwoTier := by
  unfold evalSourceWht evalHkProfitsReceipt
  simp

/-- Remitted foreign royalties in Singapore are never exempt under ITA s. 13(8). -/
theorem sg_s13_8_royalty_never_exempt_when_remitted
    (grossCents effSourceWhtCents sourceHeadlineBps : Nat)
    (subjectToTax : Bool) (cfg : RouteConfig)
    (hrem : cfg.remittedOrReceivedInDestination = true) :
    (evalSgInbound .royalty grossCents effSourceWhtCents sourceHeadlineBps subjectToTax cfg).exempt = false := by
  unfold evalSgInbound
  simp [hrem]

/-- Remitted foreign dividends in Singapore are exempt under ITA s. 13(8) iff source headline CIT >= 1500 bps and subject to tax. -/
theorem sg_s13_8_dividend_exempt_iff
    (grossCents effSourceWhtCents sourceHeadlineBps : Nat)
    (subjectToTax : Bool) (cfg : RouteConfig)
    (hrem : cfg.remittedOrReceivedInDestination = true) :
    (evalSgInbound .dividend grossCents effSourceWhtCents sourceHeadlineBps subjectToTax cfg).exempt = true ↔
      sourceHeadlineBps ≥ sgS138MinHeadlineBps ∧ subjectToTax = true := by
  unfold evalSgInbound
  simp only [hrem, Bool.not_true, Bool.false_eq_true, ↓reduceIte, beq_self_eq_true, Bool.and_eq_true,
    decide_eq_true_eq]
  split <;> simp_all

/-- Under HK FSIE (post-2023, remitted, MNE, no substance, >=5% for >=12m), headline CIT < 1500 bps triggers s. 15O switch-over taxation. -/
theorem hk_fsie_dividend_switchover_low_headline
    (payDate : YMD) (royaltyCat : RoyaltyCategory)
    (grossCents effSourceWhtCents sourceHeadlineBps : Nat)
    (subjectToTax comprehensiveDta : Bool) (cfg : RouteConfig)
    (hfsie : payDate.toKey ≥ fsieStartDate.toKey)
    (hrem : cfg.remittedOrReceivedInDestination = true)
    (hmne : cfg.isMneEntity = true)
    (hsub : cfg.meetsFsieEconomicSubstance = false)
    (heq : cfg.directEquityHoldingBps ≥ hkFsieMinEquityBps)
    (hmo : cfg.continuousHoldingMonthsPrior ≥ hkFsieMinHoldingMonths)
    (hlow : sourceHeadlineBps < hkFsieSwitchoverMinHeadlineBps) :
    let res := evalHkInbound payDate .dividend royaltyCat grossCents effSourceWhtCents sourceHeadlineBps
      subjectToTax comprehensiveDta cfg
    res.exempt = false ∧ res.basis = "fsie_s15o_low_headline_tax_switchover_ftc" := by
  unfold evalHkInbound
  simp [hfsie, hrem, hmne, hsub, heq, hmo, hlow]

/-- Under HK FSIE for general IP royalties received by an MNE, when `grossCents > 0`, marketing/trademark IP gets zero nexus exemption so the full gross payment is taxable. -/
theorem hk_fsie_marketing_ip_no_nexus_exemption
    (payDate : YMD) (grossCents effSourceWhtCents sourceHeadlineBps : Nat)
    (subjectToTax comprehensiveDta : Bool) (cfg : RouteConfig)
    (hfsie : payDate.toKey ≥ fsieStartDate.toKey)
    (hrem : cfg.remittedOrReceivedInDestination = true)
    (hmne : cfg.isMneEntity = true)
    (hmkt : cfg.isMarketingOrTrademarkIp = true)
    (hpos : grossCents > 0) :
    let res := evalHkInbound payDate .royalty .generalIp grossCents effSourceWhtCents sourceHeadlineBps
      subjectToTax comprehensiveDta cfg
    res.exempt = false ∧
      res.basis = "fsie_marketing_ip_excluded_from_nexus_ftc" ∧
      res.hkTaxableCents? = some grossCents := by
  unfold evalHkInbound
  have hnz : grossCents ≠ 0 := Nat.ne_of_gt hpos
  simp [hfsie, hrem, hmne, hmkt, hnz, bpsDenom]

/-- HK-sourced non-IP leasing royalties are taxable on full gross regardless of FSIE commencement date, remittance, or MNE status. -/
theorem hk_non_ip_leasing_hk_sourced_overrides_fsie
    (payDate : YMD) (royaltyCat : RoyaltyCategory)
    (grossCents effSourceWhtCents sourceHeadlineBps : Nat)
    (subjectToTax comprehensiveDta : Bool) (cfg : RouteConfig)
    (hcat : royaltyCat ≠ .generalIp)
    (hsrc : cfg.leasingProfitsHkSourced = true) :
    let res := evalHkInbound payDate .royalty royaltyCat grossCents effSourceWhtCents sourceHeadlineBps
      subjectToTax comprehensiveDta cfg
    res.exempt = false ∧ res.hkTaxableCents? = some grossCents := by
  unfold evalHkInbound
  have hbne : (royaltyCat != .generalIp) = true := by simp [hcat]
  cases comprehensiveDta <;> simp [hbne, hsrc]

private theorem evalSourceWht_le_half_gross
    (source : Jurisdiction) (incomeType : IncomeType) (gross : Nat)
    (hkAssoc hkPrevIp hkNrTwoTier : Bool) :
    (evalSourceWht source incomeType gross hkAssoc hkPrevIp hkNrTwoTier).2.1 * 2 ≤ gross := by
  unfold evalSourceWht evalHkProfitsReceipt evalCorpProfitsTaxCents
    HKRules.Rules.IRD.Tax2026.corpCap HKRules.Rules.IRD.Tax2026.baseCorpTax
    bpsDenom cnDividendWhtBps cnRoyaltyWhtBps sgRoyaltyWhtBps
    hkS21aAssociatedOriginIpDeemedBps hkS21aStandardDeemedBps
  cases source <;> cases incomeType
  · simp; omega
  · simp; omega
  · simp
  · dsimp
    cases hkAssoc <;> cases hkPrevIp <;> cases hkNrTwoTier <;> simp <;>
      (try split) <;> omega
  · simp
  · simp; omega

private theorem applyTreatyCap_le_dom (gross domRate domWht : Nat) (cap? : Option Nat) :
    (applyTreatyCap gross domRate domWht cap?).1 ≤ domWht := by
  unfold applyTreatyCap
  cases cap? with
  | none => simp
  | some cap =>
    dsimp
    split <;> omega

private theorem evalHkInbound_residual_le_half_gross
    (payDate : YMD) (incomeType : IncomeType) (royaltyCat : RoyaltyCategory)
    (gross eff headline : Nat) (stt dta : Bool) (cfg : RouteConfig) :
    (evalHkInbound payDate incomeType royaltyCat gross eff headline stt dta cfg).residualTaxCents * 2 ≤ gross := by
  have htax : ∀ (t : Nat) (twoTier : Bool), evalCorpProfitsTaxCents t twoTier * 2 ≤ t := by
    intro t twoTier
    unfold evalCorpProfitsTaxCents HKRules.Rules.IRD.Tax2026.corpCap HKRules.Rules.IRD.Tax2026.baseCorpTax
    cases twoTier
    · simp; omega
    · simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte]
      split <;> omega
  have hstep : ∀ (t rc : Nat), t ≤ gross →
      (if (t == 0) = true then ((0 : Nat), (0 : Nat))
       else let r := (evalHkProfitsReceipt t cfg.hkTwoTierElected).taxPayableCents
            let c := if r ≤ rc then r else rc
            (c, r - c)).2 * 2 ≤ gross := by
    intro t rc ht
    by_cases hz : t = 0
    · simp [hz]
    · have hbe : (t == 0) = false := beq_false_of_ne hz
      simp only [hbe, Bool.false_eq_true, ↓reduceIte]
      have ht2 := htax t cfg.hkTwoTierElected
      unfold evalHkProfitsReceipt
      dsimp only []
      omega
  unfold evalHkInbound
  dsimp only []
  by_cases h1 : (incomeType == .royalty && royaltyCat != .generalIp) = true
  · simp only [h1, ↓reduceIte]
    by_cases h2 : cfg.leasingProfitsHkSourced = true
    · simp only [h2, ↓reduceIte]
      cases dta <;> simp only [Bool.false_eq_true, ↓reduceIte] <;> exact hstep _ _ (Nat.le_refl _)
    · simp only [h2, Bool.false_eq_true, ↓reduceIte]
      exact hstep _ _ (Nat.zero_le _)
  · simp only [h1, Bool.false_eq_true, ↓reduceIte]
    by_cases h3 : (!(decide (payDate.toKey ≥ fsieStartDate.toKey))) = true
    · simp only [h3, ↓reduceIte]; exact hstep _ _ (Nat.zero_le _)
    · simp only [h3, Bool.false_eq_true, ↓reduceIte]
      by_cases h4 : (!cfg.remittedOrReceivedInDestination) = true
      · simp only [h4, ↓reduceIte]; exact hstep _ _ (Nat.zero_le _)
      · simp only [h4, Bool.false_eq_true, ↓reduceIte]
        by_cases h5 : (!cfg.isMneEntity) = true
        · simp only [h5, ↓reduceIte]; exact hstep _ _ (Nat.zero_le _)
        · simp only [h5, Bool.false_eq_true, ↓reduceIte]
          by_cases h6 : (incomeType == .dividend) = true
          · simp only [h6, ↓reduceIte]
            by_cases h7 : cfg.meetsFsieEconomicSubstance = true
            · simp only [h7, ↓reduceIte]; exact hstep _ _ (Nat.zero_le _)
            · simp only [h7, Bool.false_eq_true, ↓reduceIte]
              by_cases h8 : (decide (cfg.directEquityHoldingBps ≥ hkFsieMinEquityBps) &&
                             decide (cfg.continuousHoldingMonthsPrior ≥ hkFsieMinHoldingMonths)) = true
              · simp only [h8, ↓reduceIte]
                by_cases h9 : headline < hkFsieSwitchoverMinHeadlineBps
                · simp only [h9, ↓reduceIte]; exact hstep _ _ (Nat.le_refl _)
                · simp only [h9, ↓reduceIte]
                  by_cases h10 : (!stt) = true
                  · simp only [h10, ↓reduceIte]; exact hstep _ _ (Nat.le_refl _)
                  · simp only [h10, Bool.false_eq_true, ↓reduceIte]; exact hstep _ _ (Nat.zero_le _)
              · simp only [h8, Bool.false_eq_true, ↓reduceIte]; exact hstep _ _ (Nat.le_refl _)
          · simp only [h6, Bool.false_eq_true, ↓reduceIte]
            by_cases hm : cfg.isMarketingOrTrademarkIp = true
            · simp only [hm, ↓reduceIte]
              split
              · exact hstep _ _ (Nat.zero_le _)
              · dsimp only []
                have ht2 := htax (gross - gross * 0 / bpsDenom) cfg.hkTwoTierElected
                unfold evalHkProfitsReceipt
                dsimp only []
                exact Nat.le_trans (Nat.mul_le_mul_right 2 (Nat.sub_le _ _)) (Nat.le_trans ht2 (Nat.sub_le _ _))
            · simp only [hm, Bool.false_eq_true, ↓reduceIte]
              split
              · exact hstep _ _ (Nat.zero_le _)
              · dsimp only []
                have ht2 := htax (gross - gross * cfg.ipNexusQualifiedRatioBps / bpsDenom) cfg.hkTwoTierElected
                unfold evalHkProfitsReceipt
                dsimp only []
                exact Nat.le_trans (Nat.mul_le_mul_right 2 (Nat.sub_le _ _)) (Nat.le_trans ht2 (Nat.sub_le _ _))

/-- For every evaluated corridor leg, total tax leakage never exceeds gross payment and `net + leakage = gross`. -/
theorem leg_total_leakage_le_gross_and_conservation
    (inp : CorridorInput) (recipient : Jurisdiction) :
    let leg := (evalLeg inp recipient).1
    leg.totalLeakageCents ≤ inp.grossPaymentCents ∧
      leg.netAfterAllTaxCents + leg.totalLeakageCents = inp.grossPaymentCents := by
  have hdom : (evalSourceWht inp.source inp.incomeType inp.grossPaymentCents
      inp.hkPayerAssociated inp.hkIpPreviouslyOwnedInHk inp.hkNonResidentTwoTierElected).2.1 * 2
      ≤ inp.grossPaymentCents :=
    evalSourceWht_le_half_gross _ _ _ _ _ _
  have hpair_le : ∀ (eff res : Nat), eff * 2 ≤ inp.grossPaymentCents →
      res * 2 ≤ inp.grossPaymentCents → eff + res ≤ inp.grossPaymentCents := by
    intro eff res h1 h2; omega
  have hsg_le : ∀ (eff : Nat),
      (evalSgInbound inp.incomeType inp.grossPaymentCents eff
        inp.sourceHeadlineCitBps inp.underlyingProfitsSubjectToTax (routeFor inp .sg)).residualTaxCents * 2
      ≤ inp.grossPaymentCents := by
    intro eff
    unfold evalSgInbound
    by_cases hr : (!(routeFor inp .sg).remittedOrReceivedInDestination) = true
    · simp [hr]
    · simp only [hr, Bool.false_eq_true, ↓reduceIte]
      by_cases hi : (inp.incomeType == .dividend) = true
      · simp only [hi, ↓reduceIte]
        by_cases hc : (decide (inp.sourceHeadlineCitBps ≥ sgS138MinHeadlineBps) &&
                       inp.underlyingProfitsSubjectToTax) = true
        · simp [hc]
        · simp only [hc, Bool.false_eq_true, ↓reduceIte]
          unfold bpsDenom sgCitBps; omega
      · simp only [hi, Bool.false_eq_true, ↓reduceIte]
        unfold bpsDenom sgCitBps; omega
  have hcn_le : ∀ (eff : Nat),
      (evalCnInbound inp.grossPaymentCents eff).residualTaxCents * 2
      ≤ inp.grossPaymentCents := by
    intro eff
    unfold evalCnInbound bpsDenom cnInboundCitBps
    dsimp only []
    omega
  have hleak : (evalLeg inp recipient).1.totalLeakageCents ≤ inp.grossPaymentCents := by
    unfold evalLeg
    dsimp only []
    generalize hsrc : evalSourceWht inp.source inp.incomeType inp.grossPaymentCents
      inp.hkPayerAssociated inp.hkIpPreviouslyOwnedInHk inp.hkNonResidentTwoTierElected = src at *
    generalize hcap? : evalTreatyCapBps (pairOf inp.source recipient) inp.paymentDate inp.incomeType inp.royaltyCategory
      (routeFor inp recipient)
      ((pairOf inp.source recipient).comprehensiveDta &&
        (routeFor inp recipient).hasTaxResidenceCertificate &&
        (routeFor inp recipient).passesPrincipalPurposeTest &&
        (evalBeneficialOwnership inp.source inp.incomeType inp.paymentDate (routeFor inp recipient)
          (pairOf inp.source recipient).comprehensiveDta src.2.1).1) = cap?
    generalize hcap : applyTreatyCap inp.grossPaymentCents src.1 src.2.1 cap? = capped
    have heff : capped.1 * 2 ≤ inp.grossPaymentCents := by
      rw [← hcap]
      have h1 := applyTreatyCap_le_dom inp.grossPaymentCents src.1 src.2.1 cap?
      omega
    cases recipient with
    | hk =>
      exact hpair_le capped.1 _ heff (evalHkInbound_residual_le_half_gross _ _ _ _ _ _ _ _ _)
    | sg =>
      exact hpair_le capped.1 _ heff (hsg_le capped.1)
    | cn =>
      exact hpair_le capped.1 _ heff (hcn_le capped.1)
  refine ⟨hleak, ?_⟩
  have hnet : (evalLeg inp recipient).1.netAfterAllTaxCents =
      inp.grossPaymentCents - (evalLeg inp recipient).1.totalLeakageCents := by
    unfold evalLeg; rfl
  omega

/-- The corridor minimum never exceeds either evaluated leg, and the tax advantage equals `max - min`. -/
theorem corridor_min_max_and_advantage_exact (inp : CorridorInput) :
    let res := evalCorridor inp
    (∀ leg ∈ res.legs, res.lowestTotalCorridorTaxCents ≤ leg.totalLeakageCents) ∧
      (∀ l1 l2, res.legs = [l1, l2] →
        res.taxAdvantageBetweenRoutesCents =
          max l1.totalLeakageCents l2.totalLeakageCents -
          min l1.totalLeakageCents l2.totalLeakageCents) := by
  unfold evalCorridor
  cases inp.source <;> simp [targetRecipients] <;> omega

/-- Schedule coverage is incomplete iff `payment_date > 2027-03-31`, which steps `verification_tier` down to `tier1_official_vectors` and clears `lean_theorems`. -/
theorem corridor_schedule_coverage_stepdown_honesty (inp : CorridorInput) :
    let res := evalCorridor inp
    (res.coverageComplete = false ↔ inp.paymentDate.toKey > coveredUntilDate.toKey) ∧
      (res.coverageComplete = false →
        res.verificationTier = .tier1OfficialVectors ∧
          res.citedTheorems = [] ∧
          ∀ leg ∈ res.legs, leg.verificationTier = .tier1OfficialVectors) := by
  unfold evalCorridor evalLeg tierForDate activeLeanTheorems
  dsimp only []
  constructor
  · unfold scheduleCoverageComplete
    simp only [decide_eq_false_iff_not, Nat.not_le]
  · intro h
    refine ⟨?_, ?_, ?_⟩
    · simp [h]
    · simp [h]
    · cases inp.source <;> simp [targetRecipients, h]

/-! ## Strict CLI Parsing & JSON Encoding -/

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
    else if d.toKey < minPaymentDate.toKey then
      .error s!"{field} {s} precedes supported PRC EIT / modern DTA baseline ({minPaymentDate.toISO})."
    else if d.toKey > maxPaymentDate.toKey then
      .error s!"{field} {s} exceeds supported range ({maxPaymentDate.toISO})."
    else .ok d

private def parseRouteArgs (prefixName : String) : List String → Except String (RouteConfig × List String)
  | appStr :: trcStr :: pptStr :: eqStr :: moStr :: subStr :: c50Str :: wlStr ::
    sameJurStr :: sameRateStr :: remStr :: mneStr :: fsieSubStr :: ipRatioStr ::
    mktStr :: leaseHkStr :: hkTwoStr :: rest => do
    let app ← match parseApplicantType appStr with
      | some a => .ok a
      | none => .error s!"Invalid {prefixName}.applicant_type: {appStr}"
    let trc ← parseBoolStrict s!"{prefixName}.has_tax_residence_certificate" trcStr
    let ppt ← parseBoolStrict s!"{prefixName}.passes_principal_purpose_test" pptStr
    let eq ← parseNatBounded s!"{prefixName}.direct_equity_holding_bps" eqStr 0 maxBps
    let mo ← parseNatBounded s!"{prefixName}.continuous_holding_months_prior" moStr 0 maxMonths
    let sub ← parseBoolStrict s!"{prefixName}.has_substantive_operating_activities" subStr
    let c50 ← parseBoolStrict s!"{prefixName}.obligated_to_distribute_50pct_within_12m" c50Str
    let wl ← parseBoolStrict s!"{prefixName}.wholly_owned_by_same_jurisdiction_listed_or_gov" wlStr
    let sj ← parseBoolStrict s!"{prefixName}.same_jurisdiction_100pct_bo_parent" sameJurStr
    let sr ← parseBoolStrict s!"{prefixName}.qualified_same_or_lower_treaty_100pct_bo_parent" sameRateStr
    let rem ← parseBoolStrict s!"{prefixName}.remitted_or_received_in_destination" remStr
    let mne ← parseBoolStrict s!"{prefixName}.is_mne_entity" mneStr
    let fsieSub ← parseBoolStrict s!"{prefixName}.meets_fsie_economic_substance" fsieSubStr
    let ipRatio ← parseNatBounded s!"{prefixName}.ip_nexus_qualified_ratio_bps" ipRatioStr 0 maxBps
    let mkt ← parseBoolStrict s!"{prefixName}.is_marketing_or_trademark_ip" mktStr
    let leaseHk ← parseBoolStrict s!"{prefixName}.leasing_profits_hk_sourced" leaseHkStr
    let hkTwo ← parseBoolStrict s!"{prefixName}.hk_two_tier_elected" hkTwoStr
    .ok ({
      applicantType := app
      hasTaxResidenceCertificate := trc
      passesPrincipalPurposeTest := ppt
      directEquityHoldingBps := eq
      continuousHoldingMonthsPrior := mo
      hasSubstantiveOperatingActivities := sub
      obligatedToDistribute50PctWithin12m := c50
      whollyOwnedBySameJurisdictionListedOrGov := wl
      sameJurisdiction100PctBoParent := sj
      qualifiedSameOrLowerTreaty100PctBoParent := sr
      remittedOrReceivedInDestination := rem
      isMneEntity := mne
      meetsFsieEconomicSubstance := fsieSub
      ipNexusQualifiedRatioBps := ipRatio
      isMarketingOrTrademarkIp := mkt
      leasingProfitsHkSourced := leaseHk
      hkTwoTierElected := hkTwo
    }, rest)
  | _ => .error s!"Invalid argument count for {prefixName}."

private def jOpt {α : Type} (f : α → String) : Option α → String
  | some v => f v
  | none => "null"

private def encodeHkProfitsReceipt (r : HkProfitsReceipt) : String :=
  jObj [
    ("assessable_profits_cents", jNat r.assessableProfitsCents),
    ("two_tier_elected", jBool r.twoTierElected),
    ("year_of_assessment", jStr "2026/27"),
    ("tax_before_reduction_cents", jNat r.taxBeforeReductionCents),
    ("tax_reduction_maximum_per_case_cents", jNat r.taxReductionMaxPerCaseCents),
    ("tax_reduction_cents", jNat r.taxReductionCents),
    ("tax_payable_cents", jNat r.taxPayableCents),
    ("two_tier_savings_cents", jNat r.twoTierSavingsCents)
  ]

private def encodeLeg (l : LegResult) : String :=
  let base : List (String × String) := [
    ("source_jurisdiction", jStr l.source.toCode),
    ("recipient_jurisdiction", jStr l.recipient.toCode),
    ("treaty_pair", jStr l.pair.toKey),
    ("treaty_instrument", jStr l.pair.instrument),
    ("verification_tier", jStr l.verificationTier.toSlug),
    ("comprehensive_dta_in_force", jBool l.comprehensiveDta),
    ("beneficial_owner_qualified", jBool l.boQualified),
    ("beneficial_owner_basis", jStr l.boBasis),
    ("treaty_gates_satisfied", jBool l.treatyGatesSatisfied),
    ("treaty_relief_applied", jBool l.treatyReliefApplied),
    ("domestic_source_wht_floor_bps", jNat l.domRateBps),
    ("domestic_source_wht_cents", jNat l.domWhtCents),
    ("treaty_cap_rate_bps", jOpt jNat l.treatyCapBps?),
    ("effective_source_wht_floor_bps", jNat l.effSourceWhtBps),
    ("effective_source_wht_cents", jNat l.effSourceWhtCents),
    ("destination_inbound_exempt", jBool l.destExempt),
    ("destination_exemption_basis", jStr l.destBasis),
    ("destination_residual_tax_cents", jNat l.destResidualTaxCents),
    ("total_corridor_tax_leakage_cents", jNat l.totalLeakageCents),
    ("net_after_all_tax_cents", jNat l.netAfterAllTaxCents)
  ]
  let withDeemed := match l.hkDeemedProfitBps? with
    | some b => base ++ [("hk_s21a_deemed_assessable_profit_bps", jNat b)]
    | none => base
  let withHk := match l.hkTaxableCents?, l.hkCreditedWhtCents? with
    | some t, some c => withDeemed ++ [("taxable_cents", jNat t), ("credited_wht_cents", jNat c)]
    | _, _ => withDeemed
  jObj withHk

private def encodeCorridorResult (r : CorridorResult) : String :=
  let perJurFields :=
    r.legs.map (fun l => (l.recipient.toCode, encodeLeg l)) ++
    [("HK_DOMESTIC_PROFITS_TAX", encodeHkProfitsReceipt r.hkDomesticReceipt)]
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("regime_applied", jStr "corridor_hk_cn_sg_dta_wht_bo_fsie_s13_8"),
    ("verification_tier", jStr r.verificationTier.toSlug),
    ("lean_theorems", jArr (r.citedTheorems.map jStr)),
    ("payment_date", jStr r.paymentDate.toISO),
    ("source_jurisdiction", jStr r.source.toCode),
    ("income_type", jStr r.incomeType.toSlug),
    ("royalty_category", jOpt (fun c => jStr c.toSlug) r.royaltyCategory?),
    ("gross_payment_cents", jNat r.grossPaymentCents),
    ("source_headline_cit_rate_bps", jNat r.sourceHeadlineCitBps),
    ("hk_sg_comprehensive_dta_in_force", jBool false),
    ("schedule_covered_until", jStr r.scheduleCoveredUntil.toISO),
    ("schedule_coverage_complete", jBool r.coverageComplete),
    ("evaluated_recipient_routes", jArr (r.evaluatedRecipients.map (fun j => jStr j.toCode))),
    ("lowest_source_wht_routes", jArr (r.lowestSourceWhtRoutes.map (fun j => jStr j.toCode))),
    ("lowest_total_tax_routes", jArr (r.lowestTotalTaxRoutes.map (fun j => jStr j.toCode))),
    ("lowest_total_corridor_tax_cents", jNat r.lowestTotalCorridorTaxCents),
    ("tax_advantage_between_routes_cents", jNat r.taxAdvantageBetweenRoutesCents),
    ("per_jurisdiction", jObj perJurFields)
  ]

/--
  CLI:
  `hk-rules corridor-dta-wht <payment_date> <source> <income_type> <gross_cents> <royalty_cat>
    <hk_assoc> <hk_prev_ip> <hk_nr_two_tier> <source_headline_bps|-> <subject_to_tax>
    <hk_route (17 args)> <sg_route (17 args)> <cn_route (17 args)>`
-/
def evalCorridorDtaWhtCli : List String → Except String String
  | payStr :: srcStr :: incStr :: grossStr :: royStr ::
    hkAssocStr :: hkPrevStr :: hkNrTwoStr :: headlineStr :: sttStr :: rest => do
    let payDate ← parseIsoStrict "payment_date" payStr
    let source ← match parseJurisdiction srcStr with
      | some j => .ok j
      | none => .error s!"Invalid source_jurisdiction: {srcStr}"
    let incType ← match parseIncomeType incStr with
      | some i => .ok i
      | none => .error s!"Invalid income_type: {incStr}"
    let gross ← parseNatBounded "gross_payment_cents" grossStr 0 maxCents
    let royCat ← match parseRoyaltyCategory royStr with
      | some c => .ok c
      | none => .error s!"Invalid royalty_category: {royStr}"
    let hkAssoc ← parseBoolStrict "hk_payer_associated_with_recipient" hkAssocStr
    let hkPrev ← parseBoolStrict "hk_ip_previously_owned_in_hk" hkPrevStr
    let hkNrTwo ← parseBoolStrict "hk_non_resident_two_tier_elected" hkNrTwoStr
    let headline? ← parseOptNatBounded "source_headline_cit_rate_bps" headlineStr 0 maxBps
    let headline := headline?.getD source.defaultHeadlineCitBps
    let stt ← parseBoolStrict "underlying_profits_subject_to_tax" sttStr
    let (hkRoute, rest1) ← parseRouteArgs "hk_route" rest
    let (sgRoute, rest2) ← parseRouteArgs "sg_route" rest1
    let (cnRoute, rest3) ← parseRouteArgs "cn_route" rest2
    if !rest3.isEmpty then
      throw s!"Unexpected trailing arguments: {rest3.length}"
    let res := evalCorridor {
      paymentDate := payDate
      source := source
      incomeType := incType
      grossPaymentCents := gross
      royaltyCategory := royCat
      hkPayerAssociated := hkAssoc
      hkIpPreviouslyOwnedInHk := hkPrev
      hkNonResidentTwoTierElected := hkNrTwo
      sourceHeadlineCitBps := headline
      underlyingProfitsSubjectToTax := stt
      hkRoute := hkRoute
      sgRoute := sgRoute
      cnRoute := cnRoute
    }
    .ok (encodeCorridorResult res)
  | _ => .error "Usage: hk-rules corridor-dta-wht <10 top args> <17 hk_route args> <17 sg_route args> <17 cn_route args>"

private def runCorridorDtaWhtCli (args : List String) : IO UInt32 := do
  match evalCorridorDtaWhtCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("corridor-dta-wht", runCorridorDtaWhtCli)
]

end HKRules.Rules.Corridor.DtaWhtBo
