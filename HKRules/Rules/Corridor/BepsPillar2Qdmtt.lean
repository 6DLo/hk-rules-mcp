/-
  HKRules.Rules.Corridor.BepsPillar2Qdmtt
  Clean-room formalization of the cross-border OECD BEPS 2.0 Pillar Two
  QDMTT / IIR / UTPR Corridor across Hong Kong (Cap. 112 Part 4AA HKMTT),
  Singapore (MMT Act 2024 DTT/MTT), the United Kingdom (Finance (No. 2) Act 2023
  DTT/MTT/UTPR), and Ireland (TCA 1997 Part 4A QDTT/IIR/UTPR):
  - Commencement straddle: 2023-12-31 (UK/IE) vs 2025-01-01 (HK/SG)
  - Wholly-domestic large-group scope: UK/IE DTT/QDTT in-scope (and IE IIR)
    vs HK/SG MNE-only exclusion
  - EUR 750M consolidated revenue in at least 2 of 4 preceding fiscal years
  - Transitional CbCR Safe Harbour: 15% (2023/2024) -> 16% (2025) -> 17% (2026)
    Simplified ETR ladder, De Minimis, and Routine Profits carve-outs
  - Transitional SBIE payroll/tangible-asset carve-out ladder:
    10%/8% (2023) stepping down monotonically to permanent 5%/5% (2033+)
  - UK/IE UTPR backstop from 2024-12-31 (SG UTPR not in force) and
    Transitional UTPR Safe Harbour (FY start <= 2025-12-31, FY <= 12m, UPE CIT >= 20%)
  - Unshielded low-tax (<15% ETR, positive excess profit) foreign IIR/UTPR exposure
  - Filing deadlines: 6m (HK/SG/UK) vs 12m (IE) registration/notification,
    18m transition-year / 15m standard Top-Up Tax Return

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.IRD.BepsHkmtt2025

namespace HKRules.Rules.Corridor.BepsPillar2Qdmtt

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.IRD.BepsHkmtt2025

/-! ## Corridor Constants -/

def corridorRuleId : String := "corridor.hk_sg_uk_ie.beps_pillar2_qdmtt"
def corridorRegimeApplied : String := "corridor_oecd_pillar2_hk_sg_uk_ie"
def corridorVerificationTier : String := "tier3_lean4_proved"

def ukIeQdmttCommencementKey : Nat := 20231231
def ukIeUtprCommencementKey : Nat := 20241231
def sgCommencementKey : Nat := 20250101
def utprSafeHarbourMaxFyStartKey : Nat := 20251231
def utprSafeHarbourMaxFyMonths : Nat := 12
def utprSafeHarbourMinCitBps : Nat := 2000
def minimumEtrBps : Nat := 1500
def maxFyMonths : Nat := 18
def maxCitBps : Nat := 10000

def corridorLeanTheorems : List String := [
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_commencement_straddle_fy2024_vs_fy2025",
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_wholly_domestic_scope_exclusion",
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_eur750m_2_of_4_revenue_gate",
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_cbcr_simplified_etr_ladder_2023_to_2026",
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_sbie_ladder_antitone_2023_to_2033",
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_foreign_leg_safe_harbour_zeroes_topup",
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_foreign_leg_topup_zero_above_15pct_and_antitone",
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_transitional_utpr_safe_harbour_iff",
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_in_scope_registration_and_return_deadlines",
  "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_in_scope_count_and_subsets"
]

/-! ## Domain Types & Jurisdiction Parameters -/

inductive UpeJurisdiction where
  | hk | sg | uk | ie | other
  deriving Repr, DecidableEq

private def parseUpeJurisdiction : String → Option UpeJurisdiction
  | "HK" => some .hk
  | "SG" => some .sg
  | "UK" => some .uk
  | "IE" => some .ie
  | "OTHER" => some .other
  | _ => none

structure ForeignConfig where
  code : String
  taxCode : String
  currency : String
  qdmttCommencementKey : Nat
  iirCommencementKey : Nat
  utprCommencementKey : Option Nat
  appliesToWhollyDomestic : Bool
  iirAppliesToWhollyDomestic : Bool
  registrationDueMonths : Nat
  returnStandardDueMonths : Nat
  returnTransitionDueMonths : Nat
  deriving Repr, DecidableEq

def sgConfig : ForeignConfig := {
  code := "SG"
  taxCode := "SG_DTT_MTT"
  currency := "SGD"
  qdmttCommencementKey := sgCommencementKey
  iirCommencementKey := sgCommencementKey
  utprCommencementKey := none
  appliesToWhollyDomestic := false
  iirAppliesToWhollyDomestic := false
  registrationDueMonths := 6
  returnStandardDueMonths := 15
  returnTransitionDueMonths := 18
}

def ukConfig : ForeignConfig := {
  code := "UK"
  taxCode := "UK_DTT_MTT"
  currency := "GBP"
  qdmttCommencementKey := ukIeQdmttCommencementKey
  iirCommencementKey := ukIeQdmttCommencementKey
  utprCommencementKey := some ukIeUtprCommencementKey
  appliesToWhollyDomestic := true
  iirAppliesToWhollyDomestic := false
  registrationDueMonths := 6
  returnStandardDueMonths := 15
  returnTransitionDueMonths := 18
}

def ieConfig : ForeignConfig := {
  code := "IE"
  taxCode := "IE_QDTT_IIR"
  currency := "EUR"
  qdmttCommencementKey := ukIeQdmttCommencementKey
  iirCommencementKey := ukIeQdmttCommencementKey
  utprCommencementKey := some ukIeUtprCommencementKey
  appliesToWhollyDomestic := true
  iirAppliesToWhollyDomestic := true
  registrationDueMonths := 12
  returnStandardDueMonths := 15
  returnTransitionDueMonths := 18
}

structure LegInput where
  netGlobeIncomeCents : Int
  adjustedCoveredTaxesCents : Nat
  eligiblePayrollCents : Nat
  eligibleTangibleAssetsCents : Nat
  cbcrSafeHarbourElected : Bool
  cbcrRevenueEurCents : Option Nat
  cbcrProfitBeforeTaxEurCents : Option Int
  cbcrProfitBeforeTaxLocalCents : Option Int
  cbcrSimplifiedCoveredTaxesCents : Option Nat
  deriving Repr, DecidableEq

structure CorridorInput where
  fyStartDate : YMD
  preceding4YrRevenuesEurCents : List Nat
  isMultinationalGroup : Bool
  isTransitionYear : Bool
  fiscalYearMonths : Nat
  upeJurisdiction : UpeJurisdiction
  upeStatutoryCitRateBps : Nat
  hk : LegInput
  sg : LegInput
  uk : LegInput
  ie : LegInput
  deriving Repr, DecidableEq

structure ForeignLegResult where
  jurisdiction : String
  taxCode : String
  currency : String
  inPillar2Scope : Bool
  appliesToWhollyDomestic : Bool
  iirInForce : Bool
  utprInForce : Bool
  sbiePayrollRateBps : Nat
  sbieTangibleAssetRateBps : Nat
  sbieTotalCents : Nat
  cbcrSimplifiedEtrThresholdBps : Option Nat
  safeHarbourQualified : Bool
  safeHarbourBasis : SafeHarbourBasis
  fullGlobeCalculationRequired : Bool
  globeEtrFloorBps : Option Nat
  excessProfitCents : Nat
  qdmttTopupTaxCents : Nat
  filingMandatory : Bool
  registrationMonths : Option Nat
  returnMonths : Option Nat
  deriving Repr, DecidableEq

structure HkLegResult where
  fiscalYear : Nat
  yearsMeeting750mEur : Nat
  inPillar2Scope : Bool
  whollyDomesticMneExclusionApplied : Bool
  sbiePayrollRateBps : Nat
  sbieTangibleAssetRateBps : Nat
  sbiePayrollHkdCents : Nat
  sbieTangibleAssetsHkdCents : Nat
  sbieTotalHkdCents : Nat
  cbcrSimplifiedEtrThresholdBps : Option Nat
  safeHarbourQualified : Bool
  safeHarbourBasis : SafeHarbourBasis
  fullGlobeCalculationRequired : Bool
  globeEtrFloorBps : Option Nat
  excessProfitHkdCents : Nat
  hkmttTopupTaxHkdCents : Nat
  hkas12CurrentTopupProvisionHkdCents : Nat
  utprInForce : Bool
  portalFilingMandatory : Bool
  topupTaxNotificationDueMonthsAfterFye : Option Nat
  topupTaxReturnDueMonthsAfterFye : Option Nat
  deriving Repr, DecidableEq

structure CorridorResult where
  fiscalYear : Nat
  isMultinationalGroup : Bool
  yearsMeeting750mEur : Nat
  inQdmttScopeJurisdictions : List String
  inQdmttScopeCount : Nat
  positiveQdmttJurisdictions : List String
  utprActiveJurisdictions : List String
  transitionalUtprSafeHarbourActive : Bool
  unshieldedLowTaxExposedJurisdictions : List String
  hk : HkLegResult
  sg : ForeignLegResult
  uk : ForeignLegResult
  ie : ForeignLegResult
  deriving Repr, DecidableEq

/-! ## Shared Schedule Functions (2023-2033+) -/

def corridorSbiePayrollRateBps (year : Nat) : Nat :=
  if year < 2023 then 0
  else if year = 2023 then 1000
  else if year = 2024 then 980
  else sbiePayrollRateBpsForYear year

def corridorSbieAssetRateBps (year : Nat) : Nat :=
  if year < 2023 then 0
  else if year = 2023 then 800
  else if year = 2024 then 780
  else sbieAssetRateBpsForYear year

def corridorSbieTotal (year payroll assets : Nat) : Nat :=
  (payroll * corridorSbiePayrollRateBps year) / bpsDenominator +
    (assets * corridorSbieAssetRateBps year) / bpsDenominator

def corridorCbcrEtrThresholdBps (year : Nat) : Option Nat :=
  if year = 2023 then some 1500
  else if year = 2024 then some 1500
  else cbcrSimplifiedEtrThresholdBpsForYear year

def corridorSatisfiesSimplifiedEtr (year : Nat) (pbt : Int) (tax : Nat) : Bool :=
  match corridorCbcrEtrThresholdBps year with
  | some threshBps =>
    decide (pbt > 0) && decide ((tax : Int) * 10000 ≥ (threshBps : Int) * pbt)
  | none => false

private def evalCorridorSafeHarbourBasis
    (inScope cbcrElected : Bool) (fiscalYear : Nat) (cbcrThreshOpt : Option Nat)
    (cbcrRevOpt : Option Nat) (cbcrPbtEurOpt cbcrPbtLocalOpt : Option Int) (cbcrTaxOpt : Option Nat)
    (sbieTotalCents : Nat) : SafeHarbourBasis :=
  if inScope && cbcrElected && cbcrThreshOpt.isSome then
    match cbcrRevOpt, cbcrPbtEurOpt, cbcrPbtLocalOpt, cbcrTaxOpt with
    | some cbcrRevEur, some cbcrPbtEur, some cbcrPbtLocal, some cbcrTaxLocal =>
      if decide (cbcrRevEur < cbcrDeMinimisRevenueLtEurCents) &&
          decide (cbcrPbtEur < cbcrDeMinimisPbtLtEurCents) then
        .deMinimis
      else if corridorSatisfiesSimplifiedEtr fiscalYear cbcrPbtLocal cbcrTaxLocal then
        .simplifiedEtr
      else if decide (cbcrPbtLocal ≤ (sbieTotalCents : Int)) then
        .routineProfits
      else
        .none
    | _, _, _, _ => .none
  else
    .none

/-! ## Evaluators -/

def evalForeignLeg
    (cfg : ForeignConfig) (leg : LegInput) (fyStart : YMD)
    (yearsMeeting750m : Nat) (isMne isTransitionYear : Bool) : ForeignLegResult :=
  let fiscalYear := fyStart.year
  let commenced := decide (fyStart.toKey ≥ cfg.qdmttCommencementKey)
  let revGateMet := decide (yearsMeeting750m ≥ minQualifyingYears)
  let groupEligible := isMne || cfg.appliesToWhollyDomestic
  let inScope := commenced && groupEligible && revGateMet
  let utprInForce :=
    match cfg.utprCommencementKey with
    | some uKey => decide (fyStart.toKey ≥ uKey) && isMne && revGateMet
    | none => false
  let iirInForce :=
    revGateMet && decide (fyStart.toKey ≥ cfg.iirCommencementKey) &&
      (isMne || cfg.iirAppliesToWhollyDomestic)
  let sbiePayBps := if commenced then corridorSbiePayrollRateBps fiscalYear else 0
  let sbieAstBps := if commenced then corridorSbieAssetRateBps fiscalYear else 0
  let sbieTotal :=
    (leg.eligiblePayrollCents * sbiePayBps) / bpsDenominator +
      (leg.eligibleTangibleAssetsCents * sbieAstBps) / bpsDenominator
  let cbcrThreshOpt := if commenced then corridorCbcrEtrThresholdBps fiscalYear else none
  let globeEtrFloor :=
    if decide (leg.netGlobeIncomeCents > 0) then
      some ((leg.adjustedCoveredTaxesCents * bpsDenominator) / leg.netGlobeIncomeCents.toNat)
    else
      none
  let shBasis :=
    evalCorridorSafeHarbourBasis inScope leg.cbcrSafeHarbourElected fiscalYear cbcrThreshOpt
      leg.cbcrRevenueEurCents leg.cbcrProfitBeforeTaxEurCents
      leg.cbcrProfitBeforeTaxLocalCents leg.cbcrSimplifiedCoveredTaxesCents sbieTotal
  let shQualified := shBasis.isQualified
  let fullGlobeReq := inScope && !shQualified
  let rawExcess := (leg.netGlobeIncomeCents - (sbieTotal : Int)).toNat
  let excessProfit := if fullGlobeReq then rawExcess else 0
  let qdmttCents :=
    if fullGlobeReq then
      evalCeilHkmttTopupCents leg.netGlobeIncomeCents rawExcess leg.adjustedCoveredTaxesCents
    else
      0
  let regMonths := if inScope then some cfg.registrationDueMonths else none
  let retMonths :=
    if inScope then
      some (if isTransitionYear then cfg.returnTransitionDueMonths else cfg.returnStandardDueMonths)
    else
      none
  {
    jurisdiction := cfg.code
    taxCode := cfg.taxCode
    currency := cfg.currency
    inPillar2Scope := inScope
    appliesToWhollyDomestic := cfg.appliesToWhollyDomestic
    iirInForce := iirInForce
    utprInForce := utprInForce
    sbiePayrollRateBps := sbiePayBps
    sbieTangibleAssetRateBps := sbieAstBps
    sbieTotalCents := sbieTotal
    cbcrSimplifiedEtrThresholdBps := cbcrThreshOpt
    safeHarbourQualified := shQualified
    safeHarbourBasis := shBasis
    fullGlobeCalculationRequired := fullGlobeReq
    globeEtrFloorBps := globeEtrFloor
    excessProfitCents := excessProfit
    qdmttTopupTaxCents := qdmttCents
    filingMandatory := inScope
    registrationMonths := regMonths
    returnMonths := retMonths
  }

def evalHkLeg
    (leg : LegInput) (fyStart : YMD) (revs : List Nat)
    (isMne isTransitionYear : Bool) : HkLegResult :=
  let raw := evalHkmttPillar2 {
    fyStartDate := fyStart
    preceding4YrConsolidatedRevenuesEurCents := revs
    isTransitionYear := isTransitionYear
    cbcrSafeHarbourElected := leg.cbcrSafeHarbourElected
    cbcrRevenueEurCents := leg.cbcrRevenueEurCents
    cbcrProfitBeforeTaxEurCents := leg.cbcrProfitBeforeTaxEurCents
    cbcrProfitBeforeTaxHkdCents := leg.cbcrProfitBeforeTaxLocalCents
    cbcrSimplifiedCoveredTaxesHkdCents := leg.cbcrSimplifiedCoveredTaxesCents
    netGlobeIncomeHkdCents := leg.netGlobeIncomeCents
    adjustedCoveredTaxesHkdCents := leg.adjustedCoveredTaxesCents
    eligiblePayrollHkdCents := leg.eligiblePayrollCents
    eligibleTangibleAssetsHkdCents := leg.eligibleTangibleAssetsCents
  }
  let wouldBeInScope := raw.inPillar2Scope
  if isMne then
    {
      fiscalYear := raw.fiscalYear
      yearsMeeting750mEur := raw.yearsMeeting750mEurThreshold
      inPillar2Scope := raw.inPillar2Scope
      whollyDomesticMneExclusionApplied := false
      sbiePayrollRateBps := raw.sbiePayrollRateBps
      sbieTangibleAssetRateBps := raw.sbieTangibleAssetRateBps
      sbiePayrollHkdCents := raw.sbiePayrollHkdCents
      sbieTangibleAssetsHkdCents := raw.sbieTangibleAssetsHkdCents
      sbieTotalHkdCents := raw.sbieTotalHkdCents
      cbcrSimplifiedEtrThresholdBps := raw.cbcrSimplifiedEtrThresholdBps
      safeHarbourQualified := raw.safeHarbourQualified
      safeHarbourBasis := raw.safeHarbourBasis
      fullGlobeCalculationRequired := raw.fullGlobeCalculationRequired
      globeEtrFloorBps := raw.globeEtrFloorBps
      excessProfitHkdCents := raw.excessProfitHkdCents
      hkmttTopupTaxHkdCents := raw.hkmttTopupTaxHkdCents
      hkas12CurrentTopupProvisionHkdCents := raw.hkas12CurrentTopupProvisionHkdCents
      utprInForce := raw.utprInForce
      portalFilingMandatory := raw.portalFilingMandatory
      topupTaxNotificationDueMonthsAfterFye := raw.topupTaxNotificationDueMonthsAfterFye
      topupTaxReturnDueMonthsAfterFye := raw.topupTaxReturnDueMonthsAfterFye
    }
  else
    {
      fiscalYear := raw.fiscalYear
      yearsMeeting750mEur := raw.yearsMeeting750mEurThreshold
      inPillar2Scope := false
      whollyDomesticMneExclusionApplied := wouldBeInScope
      sbiePayrollRateBps := raw.sbiePayrollRateBps
      sbieTangibleAssetRateBps := raw.sbieTangibleAssetRateBps
      sbiePayrollHkdCents := raw.sbiePayrollHkdCents
      sbieTangibleAssetsHkdCents := raw.sbieTangibleAssetsHkdCents
      sbieTotalHkdCents := raw.sbieTotalHkdCents
      cbcrSimplifiedEtrThresholdBps := raw.cbcrSimplifiedEtrThresholdBps
      safeHarbourQualified := false
      safeHarbourBasis := .none
      fullGlobeCalculationRequired := false
      globeEtrFloorBps := raw.globeEtrFloorBps
      excessProfitHkdCents := 0
      hkmttTopupTaxHkdCents := 0
      hkas12CurrentTopupProvisionHkdCents := 0
      utprInForce := raw.utprInForce
      portalFilingMandatory := false
      topupTaxNotificationDueMonthsAfterFye := none
      topupTaxReturnDueMonthsAfterFye := none
    }

private def filterCodes (entries : List (String × Bool)) : List String :=
  (entries.filter (fun p => p.2)).map Prod.fst

private def isExposed
    (year : Nat) (inScope : Bool) (etrBps? : Option Nat) (leg : LegInput) : Bool :=
  if inScope then
    false
  else
    match etrBps? with
    | some etr =>
      decide (etr < minimumEtrBps) &&
        decide (leg.netGlobeIncomeCents - (corridorSbieTotal year leg.eligiblePayrollCents leg.eligibleTangibleAssetsCents : Int) > 0)
    | none => false

def evalCorridor (inp : CorridorInput) : CorridorResult :=
  let hk := evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents inp.isMultinationalGroup inp.isTransitionYear
  let years := hk.yearsMeeting750mEur
  let sg := evalForeignLeg sgConfig inp.sg inp.fyStartDate years inp.isMultinationalGroup inp.isTransitionYear
  let uk := evalForeignLeg ukConfig inp.uk inp.fyStartDate years inp.isMultinationalGroup inp.isTransitionYear
  let ie := evalForeignLeg ieConfig inp.ie inp.fyStartDate years inp.isMultinationalGroup inp.isTransitionYear
  let inScopeJurs := filterCodes [
    ("HK", hk.inPillar2Scope),
    ("SG", sg.inPillar2Scope),
    ("UK", uk.inPillar2Scope),
    ("IE", ie.inPillar2Scope)
  ]
  let positiveJurs := filterCodes [
    ("HK", decide (hk.hkmttTopupTaxHkdCents > 0)),
    ("SG", decide (sg.qdmttTopupTaxCents > 0)),
    ("UK", decide (uk.qdmttTopupTaxCents > 0)),
    ("IE", decide (ie.qdmttTopupTaxCents > 0))
  ]
  let utprActiveJurs := filterCodes [
    ("SG", sg.utprInForce),
    ("UK", uk.utprInForce),
    ("IE", ie.utprInForce)
  ]
  let utprShActive :=
    !utprActiveJurs.isEmpty &&
      decide (inp.fyStartDate.toKey ≤ utprSafeHarbourMaxFyStartKey) &&
      decide (inp.fiscalYearMonths ≤ utprSafeHarbourMaxFyMonths) &&
      decide (inp.upeStatutoryCitRateBps ≥ utprSafeHarbourMinCitBps)
  let revGateMet := decide (years ≥ minQualifyingYears)
  let iirActiveUpe :=
    match inp.upeJurisdiction with
    | .hk => hk.inPillar2Scope && inp.isMultinationalGroup
    | .sg => sg.iirInForce
    | .uk => uk.iirInForce
    | .ie => ie.iirInForce
    | .other => false
  let effectiveUtprExposure := !utprActiveJurs.isEmpty && !utprShActive
  let unshielded :=
    if inp.isMultinationalGroup && revGateMet && (iirActiveUpe || effectiveUtprExposure) then
      filterCodes [
        ("HK", isExposed inp.fyStartDate.year hk.inPillar2Scope hk.globeEtrFloorBps inp.hk),
        ("SG", isExposed inp.fyStartDate.year sg.inPillar2Scope sg.globeEtrFloorBps inp.sg),
        ("UK", isExposed inp.fyStartDate.year uk.inPillar2Scope uk.globeEtrFloorBps inp.uk),
        ("IE", isExposed inp.fyStartDate.year ie.inPillar2Scope ie.globeEtrFloorBps inp.ie)
      ]
    else
      []
  {
    fiscalYear := inp.fyStartDate.year
    isMultinationalGroup := inp.isMultinationalGroup
    yearsMeeting750mEur := years
    inQdmttScopeJurisdictions := inScopeJurs
    inQdmttScopeCount := inScopeJurs.length
    positiveQdmttJurisdictions := positiveJurs
    utprActiveJurisdictions := utprActiveJurs
    transitionalUtprSafeHarbourActive := utprShActive
    unshieldedLowTaxExposedJurisdictions := unshielded
    hk := hk
    sg := sg
    uk := uk
    ie := ie
  }

/-! ## Constructive Kernel Theorems -/

/--
  Theorem 1 (Commencement straddle across HK, SG, UK and IE):
  For an MNE group meeting the EUR 750M 2-of-4 revenue gate:
  - before `2023-12-31`, no jurisdiction is in QDMTT or UTPR scope;
  - on `[2023-12-31, 2025-01-01)`, only UK and IE are in QDMTT scope (HK and SG remain pre-commencement);
  - from `2025-01-01` onwards, all four jurisdictions (`HK`, `SG`, `UK`, `IE`) are in QDMTT scope;
  - UTPR is active in `UK` and `IE` (and never `SG`) iff the fiscal year starts on or after `2024-12-31`.
-/
theorem corridor_commencement_straddle_fy2024_vs_fy2025 (inp : CorridorInput)
    (hMne : inp.isMultinationalGroup = true)
    (hRev : countYearsMeeting750mEur inp.preceding4YrRevenuesEurCents ≥ 2) :
    let r := evalCorridor inp
    (inp.fyStartDate.toKey < 20231231 →
      r.inQdmttScopeJurisdictions = [] ∧ r.utprActiveJurisdictions = []) ∧
    (20231231 ≤ inp.fyStartDate.toKey ∧ inp.fyStartDate.toKey < 20250101 →
      r.inQdmttScopeJurisdictions = ["UK", "IE"]) ∧
    (20250101 ≤ inp.fyStartDate.toKey →
      r.inQdmttScopeJurisdictions = ["HK", "SG", "UK", "IE"] ∧ r.inQdmttScopeCount = 4) ∧
    (r.utprActiveJurisdictions =
      if inp.fyStartDate.toKey ≥ 20241231 then ["UK", "IE"] else []) := by
  have hRevB : decide (countYearsMeeting750mEur inp.preceding4YrRevenuesEurCents ≥ 2) = true :=
    decide_eq_true hRev
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hPre
    have hHk : decide (inp.fyStartDate.toKey ≥ 20250101) = false := decide_eq_false (by omega)
    have hUkIe : decide (inp.fyStartDate.toKey ≥ 20231231) = false := decide_eq_false (by omega)
    have hUtpr : decide (inp.fyStartDate.toKey ≥ 20241231) = false := decide_eq_false (by omega)
    simp [evalCorridor, evalHkLeg, evalHkmttPillar2, evalForeignLeg, sgConfig, ukConfig, ieConfig,
      hMne, hRevB, hHk, hUkIe, hUtpr, hkmttCommencementDateKey, sgCommencementKey,
      ukIeQdmttCommencementKey, ukIeUtprCommencementKey, minQualifyingYears, filterCodes]
  · rintro ⟨hGe, hLt⟩
    have hHk : decide (inp.fyStartDate.toKey ≥ 20250101) = false := decide_eq_false (by omega)
    have hUkIe : decide (inp.fyStartDate.toKey ≥ 20231231) = true := decide_eq_true hGe
    simp [evalCorridor, evalHkLeg, evalHkmttPillar2, evalForeignLeg, sgConfig, ukConfig, ieConfig,
      hMne, hRevB, hHk, hUkIe, hkmttCommencementDateKey, sgCommencementKey,
      ukIeQdmttCommencementKey, minQualifyingYears, filterCodes]
  · intro hGe25
    have hHk : decide (inp.fyStartDate.toKey ≥ 20250101) = true := decide_eq_true hGe25
    have hUkIe : decide (inp.fyStartDate.toKey ≥ 20231231) = true := decide_eq_true (by omega)
    simp [evalCorridor, evalHkLeg, evalHkmttPillar2, evalForeignLeg, sgConfig, ukConfig, ieConfig,
      hMne, hRevB, hHk, hUkIe, hkmttCommencementDateKey, sgCommencementKey,
      ukIeQdmttCommencementKey, minQualifyingYears, filterCodes]
  · by_cases hUtpr : inp.fyStartDate.toKey ≥ 20241231
    · simp [evalCorridor, evalHkLeg, evalHkmttPillar2, evalForeignLeg, sgConfig, ukConfig, ieConfig,
        hMne, hRevB, hUtpr, ukIeUtprCommencementKey, minQualifyingYears, filterCodes]
    · simp [evalCorridor, evalHkLeg, evalHkmttPillar2, evalForeignLeg, sgConfig, ukConfig, ieConfig,
        hMne, hRevB, hUtpr, ukIeUtprCommencementKey, minQualifyingYears, filterCodes]

/--
  Theorem 2 (Wholly-domestic large-group scope exclusion):
  When `isMultinationalGroup = false`:
  - HK and SG are excluded from QDMTT scope (with zero top-up tax and no mandatory filing),
    SG and UK IIR are inactive, and UTPR is inactive across the entire corridor (disabling the
    Transitional UTPR Safe Harbour and foreign IIR/UTPR exposure);
  - UK/IE QDMTT and IE IIR remain in scope whenever `fyStartDate ≥ 2023-12-31` and at least 2
    preceding years met EUR 750M, yielding `inQdmttScopeJurisdictions = ["UK", "IE"]`.
-/
theorem corridor_wholly_domestic_scope_exclusion (inp : CorridorInput)
    (hDom : inp.isMultinationalGroup = false) :
    let r := evalCorridor inp
    r.hk.inPillar2Scope = false ∧
      r.hk.hkmttTopupTaxHkdCents = 0 ∧
      r.hk.portalFilingMandatory = false ∧
      r.sg.inPillar2Scope = false ∧
      r.sg.iirInForce = false ∧
      r.sg.utprInForce = false ∧
      r.sg.qdmttTopupTaxCents = 0 ∧
      r.uk.iirInForce = false ∧
      r.uk.utprInForce = false ∧
      r.ie.utprInForce = false ∧
      r.utprActiveJurisdictions = [] ∧
      r.transitionalUtprSafeHarbourActive = false ∧
      r.unshieldedLowTaxExposedJurisdictions = [] ∧
      (inp.fyStartDate.toKey ≥ 20231231 ∧
          countYearsMeeting750mEur inp.preceding4YrRevenuesEurCents ≥ 2 →
        r.uk.inPillar2Scope = true ∧
          r.ie.inPillar2Scope = true ∧
          r.ie.iirInForce = true ∧
          r.inQdmttScopeJurisdictions = ["UK", "IE"]) := by
  simp only [evalCorridor, evalHkLeg, evalHkmttPillar2, evalForeignLeg, sgConfig, ukConfig, ieConfig,
    hDom, Bool.false_eq_true, ↓reduceIte, Bool.false_or, Bool.and_false, Bool.false_and,
    filterCodes, List.filter_nil, List.filter_cons,
    minQualifyingYears, ukIeQdmttCommencementKey]
  refine ⟨trivial, trivial, trivial, trivial, trivial, trivial, trivial, trivial, trivial, trivial,
    rfl, by simp, trivial, ?_⟩
  rintro ⟨hGe, hRev⟩
  have hGeB : decide (inp.fyStartDate.toKey ≥ 20231231) = true := decide_eq_true hGe
  have hRevB : decide (countYearsMeeting750mEur inp.preceding4YrRevenuesEurCents ≥ 2) = true :=
    decide_eq_true hRev
  simp [hGeB, hRevB]

/--
  Theorem 3 (EUR 750M 2-of-4 consolidated revenue gate):
  Whenever fewer than 2 of the preceding fiscal years met the EUR 750M revenue threshold,
  every corridor jurisdiction is out of scope with zero QDMTT/HKMTT top-up tax, no active UTPR,
  no Transitional UTPR Safe Harbour, and no foreign IIR/UTPR exposure.
-/
theorem corridor_eur750m_2_of_4_revenue_gate (inp : CorridorInput)
    (hLow : countYearsMeeting750mEur inp.preceding4YrRevenuesEurCents < 2) :
    let r := evalCorridor inp
    r.inQdmttScopeJurisdictions = [] ∧
      r.inQdmttScopeCount = 0 ∧
      r.positiveQdmttJurisdictions = [] ∧
      r.utprActiveJurisdictions = [] ∧
      r.transitionalUtprSafeHarbourActive = false ∧
      r.unshieldedLowTaxExposedJurisdictions = [] := by
  have hRevF : decide (countYearsMeeting750mEur inp.preceding4YrRevenuesEurCents ≥ 2) = false :=
    decide_eq_false (by omega)
  cases hMne : inp.isMultinationalGroup <;>
    simp [evalCorridor, evalHkLeg, evalHkmttPillar2, evalForeignLeg, sgConfig, ukConfig, ieConfig,
      hMne, hRevF, minQualifyingYears, filterCodes]

/--
  Theorem 4 (Transitional CbCR Simplified ETR ladder 2023-2026):
  Thresholds are `1500` bps (2023, 2024), `1600` bps (2025), `1700` bps (2026), and `none`
  outside `2023..2026`. For positive PBT, `[15%, 16%)` passes 2024 but fails 2025, and
  `[16%, 17%)` passes 2025 but fails 2026.
-/
theorem corridor_cbcr_simplified_etr_ladder_2023_to_2026 (pbt tax : Nat) (hPbtPos : pbt > 0) :
    corridorCbcrEtrThresholdBps 2023 = some 1500 ∧
      corridorCbcrEtrThresholdBps 2024 = some 1500 ∧
      corridorCbcrEtrThresholdBps 2025 = some 1600 ∧
      corridorCbcrEtrThresholdBps 2026 = some 1700 ∧
      (∀ y, y < 2023 ∨ y > 2026 → corridorCbcrEtrThresholdBps y = none) ∧
      (1500 * pbt ≤ tax * 10000 ∧ tax * 10000 < 1600 * pbt →
        corridorSatisfiesSimplifiedEtr 2024 (pbt : Int) tax = true ∧
          corridorSatisfiesSimplifiedEtr 2025 (pbt : Int) tax = false) ∧
      (1600 * pbt ≤ tax * 10000 ∧ tax * 10000 < 1700 * pbt →
        corridorSatisfiesSimplifiedEtr 2025 (pbt : Int) tax = true ∧
          corridorSatisfiesSimplifiedEtr 2026 (pbt : Int) tax = false) := by
  refine ⟨by decide, by decide, by decide, by decide, ?_, ?_, ?_⟩
  · intro y hOut
    have h23 : y ≠ 2023 := by omega
    have h24 : y ≠ 2024 := by omega
    have h25 : y ≠ 2025 := by omega
    have h26 : y ≠ 2026 := by omega
    simp [corridorCbcrEtrThresholdBps, cbcrSimplifiedEtrThresholdBpsForYear, h23, h24, h25, h26]
  · rintro ⟨hGe15, hLt16⟩
    unfold corridorSatisfiesSimplifiedEtr corridorCbcrEtrThresholdBps cbcrSimplifiedEtrThresholdBpsForYear
    dsimp
    constructor
    · simp [Bool.and_eq_true, decide_eq_true_eq]
      omega
    · simp [decide_eq_false_iff_not]
      intro _
      omega
  · rintro ⟨hGe16, hLt17⟩
    unfold corridorSatisfiesSimplifiedEtr corridorCbcrEtrThresholdBps cbcrSimplifiedEtrThresholdBpsForYear
    dsimp
    constructor
    · simp [Bool.and_eq_true, decide_eq_true_eq]
      omega
    · simp [decide_eq_false_iff_not]
      intro _
      omega

private theorem corridorSbiePayrollRate_step {y : Nat} (hy : 2023 ≤ y) :
    corridorSbiePayrollRateBps (y + 1) ≤ corridorSbiePayrollRateBps y := by
  by_cases h23 : y = 2023
  · subst h23; decide
  · by_cases h24 : y = 2024
    · subst h24; decide
    · have h25 : 2025 ≤ y := by omega
      have hL := (sbie_transitional_ladder_antitone_2025_to_2033 y (y + 1) 0 0 h25 (by omega)).1
      have h0 : ¬ (y < 2023) := by omega
      have h1 : ¬ (y + 1 < 2023) := by omega
      have h2 : y + 1 ≠ 2023 := by omega
      have h3 : y + 1 ≠ 2024 := by omega
      simpa [corridorSbiePayrollRateBps, h0, h1, h23, h24, h2, h3] using hL

private theorem corridorSbieAssetRate_step {y : Nat} (hy : 2023 ≤ y) :
    corridorSbieAssetRateBps (y + 1) ≤ corridorSbieAssetRateBps y := by
  by_cases h23 : y = 2023
  · subst h23; decide
  · by_cases h24 : y = 2024
    · subst h24; decide
    · have h25 : 2025 ≤ y := by omega
      have hL := (sbie_transitional_ladder_antitone_2025_to_2033 y (y + 1) 0 0 h25 (by omega)).2.1
      have h0 : ¬ (y < 2023) := by omega
      have h1 : ¬ (y + 1 < 2023) := by omega
      have h2 : y + 1 ≠ 2023 := by omega
      have h3 : y + 1 ≠ 2024 := by omega
      simpa [corridorSbieAssetRateBps, h0, h1, h23, h24, h2, h3] using hL

private theorem corridorSbiePayrollRate_add_antitone {y : Nat} (hy : 2023 ≤ y) (d : Nat) :
    corridorSbiePayrollRateBps (y + d) ≤ corridorSbiePayrollRateBps y := by
  induction d with
  | zero => exact Nat.le_refl _
  | succ k ih =>
    exact Nat.le_trans (corridorSbiePayrollRate_step (by omega : 2023 ≤ y + k)) ih

private theorem corridorSbieAssetRate_add_antitone {y : Nat} (hy : 2023 ≤ y) (d : Nat) :
    corridorSbieAssetRateBps (y + d) ≤ corridorSbieAssetRateBps y := by
  induction d with
  | zero => exact Nat.le_refl _
  | succ k ih =>
    exact Nat.le_trans (corridorSbieAssetRate_step (by omega : 2023 ≤ y + k)) ih

/--
  Theorem 5 (SBIE transitional carve-out ladder antitonicity from 2023 to 2033+):
  Across all years `2023 ≤ y1 ≤ y2`, both payroll (`1000 -> 500` bps) and tangible asset
  (`800 -> 500` bps) SBIE rates are monotonically non-increasing, stabilize at `500` bps
  from `2033` onwards, and produce a monotonically non-increasing total SBIE carve-out.
-/
theorem corridor_sbie_ladder_antitone_2023_to_2033
    (y1 y2 payroll assets : Nat) (h2023 : 2023 ≤ y1) (hLe : y1 ≤ y2) :
    corridorSbiePayrollRateBps y2 ≤ corridorSbiePayrollRateBps y1 ∧
      corridorSbieAssetRateBps y2 ≤ corridorSbieAssetRateBps y1 ∧
      (y1 ≥ 2033 → corridorSbiePayrollRateBps y1 = 500 ∧ corridorSbieAssetRateBps y1 = 500) ∧
      corridorSbieTotal y2 payroll assets ≤ corridorSbieTotal y1 payroll assets := by
  have hEq : y2 = y1 + (y2 - y1) := by omega
  have hPay : corridorSbiePayrollRateBps y2 ≤ corridorSbiePayrollRateBps y1 := by
    rw [hEq]; exact corridorSbiePayrollRate_add_antitone h2023 (y2 - y1)
  have hAst : corridorSbieAssetRateBps y2 ≤ corridorSbieAssetRateBps y1 := by
    rw [hEq]; exact corridorSbieAssetRate_add_antitone h2023 (y2 - y1)
  refine ⟨hPay, hAst, ?_, ?_⟩
  · intro h2033
    have hP := (sbie_transitional_ladder_antitone_2025_to_2033 y1 y1 0 0 (by omega) (Nat.le_refl _)).2.2.1 h2033
    have h0 : ¬ (y1 < 2023) := by omega
    have h1 : y1 ≠ 2023 := by omega
    have h2 : y1 ≠ 2024 := by omega
    simpa [corridorSbiePayrollRateBps, corridorSbieAssetRateBps, h0, h1, h2] using hP
  · unfold corridorSbieTotal
    exact Nat.add_le_add
      (Nat.div_le_div_right (Nat.mul_le_mul_left payroll hPay))
      (Nat.div_le_div_right (Nat.mul_le_mul_left assets hAst))

/--
  Theorem 6 (Foreign leg safe harbour and out-of-scope guarantees):
  Qualifying under a Transitional CbCR Safe Harbour sets `fullGlobeCalculationRequired = false`,
  `excessProfitCents = 0`, and `qdmttTopupTaxCents = 0`. When out of Pillar Two scope, filing is
  not mandatory, top-up tax is zero, and both deadline fields are `none`.
-/
theorem corridor_foreign_leg_safe_harbour_zeroes_topup
    (cfg : ForeignConfig) (leg : LegInput) (fyStart : YMD)
    (years750m : Nat) (isMne isTrans : Bool) :
    let r := evalForeignLeg cfg leg fyStart years750m isMne isTrans
    (r.safeHarbourQualified = true →
      r.fullGlobeCalculationRequired = false ∧
        r.excessProfitCents = 0 ∧
        r.qdmttTopupTaxCents = 0) ∧
    (r.inPillar2Scope = false →
      r.filingMandatory = false ∧
        r.qdmttTopupTaxCents = 0 ∧
        r.registrationMonths = none ∧
        r.returnMonths = none) := by
  dsimp [evalForeignLeg]
  constructor
  · intro hSh
    rw [hSh]
    simp
  · intro hOut
    rw [hOut]
    simp

private theorem ceilTopup_eq_unified
    (globeIncome : Int) (excessProfit coveredTaxes : Nat) :
    evalCeilHkmttTopupCents globeIncome excessProfit coveredTaxes =
      if globeIncome ≤ 0 then 0
      else
        let gNat := globeIncome.toNat
        ((15 * gNat - 100 * coveredTaxes) * excessProfit + 100 * gNat - 1) / (100 * gNat) := by
  unfold evalCeilHkmttTopupCents
  by_cases hG : globeIncome ≤ 0
  · have hNotPos : decide (globeIncome > 0) = false := by
      simp [decide_eq_false_iff_not]; omega
    simp [hG, hNotPos]
  · have hPos : globeIncome > 0 := by omega
    have hDecPos : decide (globeIncome > 0) = true := decide_eq_true hPos
    have hGNatPos : globeIncome.toNat ≥ 1 := by omega
    simp only [hG, ↓reduceIte, hDecPos, Bool.true_and]
    by_cases hCond : decide (excessProfit > 0) && decide (15 * globeIncome > 100 * (coveredTaxes : Int))
    · simp [hCond]
    · simp only [hCond, Bool.false_eq_true, ↓reduceIte]
      have hZeroNumer : (15 * globeIncome.toNat - 100 * coveredTaxes) * excessProfit = 0 := by
        cases hEx : excessProfit with
        | zero => simp
        | succ k =>
          have hExDec : decide (Nat.succ k > 0) = true := decide_eq_true (Nat.succ_pos k)
          rw [hEx, hExDec, Bool.true_and] at hCond
          have hNotTax : ¬ (15 * globeIncome > 100 * (coveredTaxes : Int)) := by
            simpa [decide_eq_true_eq] using hCond
          have hSubZero : 15 * globeIncome.toNat - 100 * coveredTaxes = 0 := by omega
          rw [hSubZero, Nat.zero_mul]
      rw [hZeroNumer, Nat.zero_add]
      symm
      apply Nat.div_eq_of_lt
      omega

private theorem ceilTopup_zero_cond
    (globeIncome : Int) (excessProfit coveredTaxes : Nat)
    (h : globeIncome ≤ 0 ∨ 15 * globeIncome ≤ 100 * (coveredTaxes : Int)) :
    evalCeilHkmttTopupCents globeIncome excessProfit coveredTaxes = 0 := by
  unfold evalCeilHkmttTopupCents
  rcases h with hNonPos | hGe15
  · have hF : decide (globeIncome > 0) = false := by
      simp [decide_eq_false_iff_not]; omega
    simp [hF]
  · have hF : decide (15 * globeIncome > 100 * (coveredTaxes : Int)) = false := by
      simp [decide_eq_false_iff_not]; omega
    simp [hF]

private theorem ceilTopup_antitone
    (globeIncome : Int) (excessProfit : Nat) {t1 t2 : Nat} (hLe : t1 ≤ t2) :
    evalCeilHkmttTopupCents globeIncome excessProfit t2 ≤
      evalCeilHkmttTopupCents globeIncome excessProfit t1 := by
  rw [ceilTopup_eq_unified, ceilTopup_eq_unified]
  split
  · exact Nat.le_refl 0
  · dsimp
    have hGap : 15 * globeIncome.toNat - 100 * t2 ≤ 15 * globeIncome.toNat - 100 * t1 := by omega
    have hMul :
        (15 * globeIncome.toNat - 100 * t2) * excessProfit ≤
          (15 * globeIncome.toNat - 100 * t1) * excessProfit :=
      Nat.mul_le_mul_right excessProfit hGap
    exact Nat.div_le_div_right (by omega)

/--
  Theorem 7 (Foreign leg QDMTT zero above 15% ETR and antitone in adjusted covered taxes):
  When Net GloBE Income is non-positive or Adjusted Covered Taxes meet the 15% minimum ETR
  (`15 * income ≤ 100 * taxes`), QDMTT top-up tax is zero. Holding all other inputs fixed,
  increasing Adjusted Covered Taxes never increases QDMTT top-up tax.
-/
theorem corridor_foreign_leg_topup_zero_above_15pct_and_antitone
    (cfg : ForeignConfig) (leg : LegInput) (fyStart : YMD)
    (years750m : Nat) (isMne isTrans : Bool) (t1 t2 : Nat) (hTaxLe : t1 ≤ t2) :
    ((leg.netGlobeIncomeCents ≤ 0 ∨
        15 * leg.netGlobeIncomeCents ≤ 100 * (leg.adjustedCoveredTaxesCents : Int)) →
      (evalForeignLeg cfg leg fyStart years750m isMne isTrans).qdmttTopupTaxCents = 0) ∧
    (evalForeignLeg cfg { leg with adjustedCoveredTaxesCents := t2 } fyStart years750m isMne isTrans).qdmttTopupTaxCents ≤
      (evalForeignLeg cfg { leg with adjustedCoveredTaxesCents := t1 } fyStart years750m isMne isTrans).qdmttTopupTaxCents := by
  dsimp [evalForeignLeg]
  constructor
  · intro hZero
    cases _ : (decide (fyStart.toKey ≥ cfg.qdmttCommencementKey) && (isMne || cfg.appliesToWhollyDomestic) &&
      decide (years750m ≥ minQualifyingYears) &&
      !(evalCorridorSafeHarbourBasis _ leg.cbcrSafeHarbourElected fyStart.year _ leg.cbcrRevenueEurCents
        leg.cbcrProfitBeforeTaxEurCents leg.cbcrProfitBeforeTaxLocalCents leg.cbcrSimplifiedCoveredTaxesCents _).isQualified)
    · simp
    · simpa using ceilTopup_zero_cond leg.netGlobeIncomeCents _ leg.adjustedCoveredTaxesCents hZero
  · cases _ : (decide (fyStart.toKey ≥ cfg.qdmttCommencementKey) && (isMne || cfg.appliesToWhollyDomestic) &&
      decide (years750m ≥ minQualifyingYears) &&
      !(evalCorridorSafeHarbourBasis _ leg.cbcrSafeHarbourElected fyStart.year _ leg.cbcrRevenueEurCents
        leg.cbcrProfitBeforeTaxEurCents leg.cbcrProfitBeforeTaxLocalCents leg.cbcrSimplifiedCoveredTaxesCents _).isQualified)
    · simp
    · exact ceilTopup_antitone leg.netGlobeIncomeCents _ hTaxLe

/--
  Theorem 8 (Transitional UTPR Safe Harbour exact characterization):
  The Transitional UTPR Safe Harbour is active iff at least one jurisdiction has UTPR in force,
  `fyStartDate ≤ 2025-12-31`, `fiscalYearMonths ≤ 12`, and `upeStatutoryCitRateBps ≥ 2000`.
  When it is active and the UPE jurisdiction does not have an active IIR, no jurisdiction is
  reported in `unshieldedLowTaxExposedJurisdictions`.
-/
theorem corridor_transitional_utpr_safe_harbour_iff (inp : CorridorInput) :
    let r := evalCorridor inp
    (r.transitionalUtprSafeHarbourActive = true ↔
      (!r.utprActiveJurisdictions.isEmpty ∧
        inp.fyStartDate.toKey ≤ 20251231 ∧
        inp.fiscalYearMonths ≤ 12 ∧
        inp.upeStatutoryCitRateBps ≥ 2000)) ∧
    (r.transitionalUtprSafeHarbourActive = true →
      (match inp.upeJurisdiction with
       | .hk => r.hk.inPillar2Scope && inp.isMultinationalGroup
       | .sg => r.sg.iirInForce
       | .uk => r.uk.iirInForce
       | .ie => r.ie.iirInForce
       | .other => false) = false →
      r.unshieldedLowTaxExposedJurisdictions = []) := by
  constructor
  · dsimp only [evalCorridor, utprSafeHarbourMaxFyStartKey, utprSafeHarbourMaxFyMonths, utprSafeHarbourMinCitBps]
    simp only [Bool.and_eq_true, and_assoc]
    constructor
    · rintro ⟨h1, h2, h3, h4⟩
      exact ⟨h1, of_decide_eq_true h2, of_decide_eq_true h3, of_decide_eq_true h4⟩
    · rintro ⟨h1, h2, h3, h4⟩
      exact ⟨h1, decide_eq_true h2, decide_eq_true h3, decide_eq_true h4⟩
  · intro hSh hNoIir
    dsimp only [evalCorridor] at hSh hNoIir ⊢
    rw [hNoIir]
    simp only [Bool.false_or]
    have hNotSh : (!(filterCodes _).isEmpty &&
        decide (inp.fyStartDate.toKey ≤ utprSafeHarbourMaxFyStartKey) &&
        decide (inp.fiscalYearMonths ≤ utprSafeHarbourMaxFyMonths) &&
        decide (inp.upeStatutoryCitRateBps ≥ utprSafeHarbourMinCitBps)) = true := hSh
    simp [hNotSh]

/--
  Theorem 9 (In-scope registration/notification and Top-Up Tax Return deadlines):
  Every in-scope jurisdiction reports its exact statutory registration/notification deadline
  (`6` months for HK, SG and UK; `12` months for IE) and Top-Up Tax Return deadline
  (`18` months in a transition year, `15` months otherwise).
-/
theorem corridor_in_scope_registration_and_return_deadlines (inp : CorridorInput) :
    let r := evalCorridor inp
    let expRet := if inp.isTransitionYear then 18 else 15
    (r.hk.inPillar2Scope = true →
      r.hk.topupTaxNotificationDueMonthsAfterFye = some 6 ∧
        r.hk.topupTaxReturnDueMonthsAfterFye = some expRet) ∧
    (r.sg.inPillar2Scope = true →
      r.sg.registrationMonths = some 6 ∧ r.sg.returnMonths = some expRet) ∧
    (r.uk.inPillar2Scope = true →
      r.uk.registrationMonths = some 6 ∧ r.uk.returnMonths = some expRet) ∧
    (r.ie.inPillar2Scope = true →
      r.ie.registrationMonths = some 12 ∧ r.ie.returnMonths = some expRet) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hIn
    cases hMne : inp.isMultinationalGroup
    · simp [evalCorridor, evalHkLeg, hMne] at hIn
    · simp only [evalCorridor, evalHkLeg, hMne, ↓reduceIte] at hIn ⊢
      exact ⟨(in_scope_portal_filing_mandatory_even_at_zero_topup _ hIn).2.1,
        (in_scope_portal_filing_mandatory_even_at_zero_topup _ hIn).2.2⟩
  · intro hIn
    dsimp [evalCorridor, evalForeignLeg, sgConfig] at hIn ⊢
    rw [hIn]; simp
  · intro hIn
    dsimp [evalCorridor, evalForeignLeg, ukConfig] at hIn ⊢
    rw [hIn]; simp
  · intro hIn
    dsimp [evalCorridor, evalForeignLeg, ieConfig] at hIn ⊢
    rw [hIn]; simp

private theorem filterCodes_mem_iff (entries : List (String × Bool)) (code : String) :
    code ∈ filterCodes entries ↔ (code, true) ∈ entries := by
  unfold filterCodes
  constructor
  · intro h
    rcases List.mem_map.mp h with ⟨⟨c, b⟩, hMem, hEq⟩
    have hF := List.mem_filter.mp hMem
    dsimp at hEq
    subst hEq
    cases b
    · exact False.elim (Bool.false_ne_true hF.2)
    · exact hF.1
  · intro h
    exact List.mem_map.mpr ⟨(code, true), List.mem_filter.mpr ⟨h, rfl⟩, rfl⟩

/--
  Theorem 10 (Corridor scope count bound and list invariants):
  `inQdmttScopeCount` equals `inQdmttScopeJurisdictions.length` and is at most `4`;
  every jurisdiction in `positiveQdmttJurisdictions` is in `inQdmttScopeJurisdictions`;
  and every jurisdiction in `unshieldedLowTaxExposedJurisdictions` is not in
  `inQdmttScopeJurisdictions`.
-/
theorem corridor_in_scope_count_and_subsets (inp : CorridorInput) :
    let r := evalCorridor inp
    r.inQdmttScopeCount = r.inQdmttScopeJurisdictions.length ∧
      r.inQdmttScopeCount ≤ 4 ∧
      (∀ code, code ∈ r.positiveQdmttJurisdictions → code ∈ r.inQdmttScopeJurisdictions) ∧
      (∀ code, code ∈ r.unshieldedLowTaxExposedJurisdictions → code ∉ r.inQdmttScopeJurisdictions) := by
  refine ⟨rfl, ?_, ?_, ?_⟩
  · dsimp [evalCorridor, filterCodes]
    have hLen := List.length_filter_le (fun p : String × Bool => p.2)
      [("HK", (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents inp.isMultinationalGroup inp.isTransitionYear).inPillar2Scope),
       ("SG", (evalForeignLeg sgConfig inp.sg inp.fyStartDate (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur inp.isMultinationalGroup inp.isTransitionYear).inPillar2Scope),
       ("UK", (evalForeignLeg ukConfig inp.uk inp.fyStartDate (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur inp.isMultinationalGroup inp.isTransitionYear).inPillar2Scope),
       ("IE", (evalForeignLeg ieConfig inp.ie inp.fyStartDate (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur inp.isMultinationalGroup inp.isTransitionYear).inPillar2Scope)]
    simpa [List.length_map] using hLen
  · intro code hPos
    dsimp [evalCorridor] at hPos ⊢
    rw [filterCodes_mem_iff] at hPos ⊢
    simp only [List.mem_cons, Prod.mk.injEq, List.not_mem_nil, or_false] at hPos ⊢
    rcases hPos with ⟨rfl, hTax⟩ | ⟨rfl, hTax⟩ | ⟨rfl, hTax⟩ | ⟨rfl, hTax⟩
    · left
      refine ⟨rfl, ?_⟩
      have hGt : (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents inp.isMultinationalGroup inp.isTransitionYear).hkmttTopupTaxHkdCents > 0 :=
        of_decide_eq_true hTax.symm
      cases hScope : (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents inp.isMultinationalGroup inp.isTransitionYear).inPillar2Scope
      · exfalso
        cases hMne : inp.isMultinationalGroup
        · simp [evalHkLeg, hMne] at hGt
        · simp only [evalHkLeg, hMne, ↓reduceIte] at hScope hGt
          have hZ := (eur750m_2_of_4_and_2025_commencement_scope_gate _).2 hScope
          omega
      · rfl
    · right; left
      refine ⟨rfl, ?_⟩
      have hGt := of_decide_eq_true hTax.symm
      cases hScope : (evalForeignLeg sgConfig inp.sg inp.fyStartDate _ inp.isMultinationalGroup inp.isTransitionYear).inPillar2Scope
      · exfalso
        have hZ := (corridor_foreign_leg_safe_harbour_zeroes_topup sgConfig inp.sg inp.fyStartDate _ inp.isMultinationalGroup inp.isTransitionYear).2 hScope
        omega
      · rfl
    · right; right; left
      refine ⟨rfl, ?_⟩
      have hGt := of_decide_eq_true hTax.symm
      cases hScope : (evalForeignLeg ukConfig inp.uk inp.fyStartDate _ inp.isMultinationalGroup inp.isTransitionYear).inPillar2Scope
      · exfalso
        have hZ := (corridor_foreign_leg_safe_harbour_zeroes_topup ukConfig inp.uk inp.fyStartDate _ inp.isMultinationalGroup inp.isTransitionYear).2 hScope
        omega
      · rfl
    · right; right; right
      refine ⟨rfl, ?_⟩
      have hGt := of_decide_eq_true hTax.symm
      cases hScope : (evalForeignLeg ieConfig inp.ie inp.fyStartDate _ inp.isMultinationalGroup inp.isTransitionYear).inPillar2Scope
      · exfalso
        have hZ := (corridor_foreign_leg_safe_harbour_zeroes_topup ieConfig inp.ie inp.fyStartDate _ inp.isMultinationalGroup inp.isTransitionYear).2 hScope
        omega
      · rfl
  · intro code hExp hIn
    dsimp only [evalCorridor] at hExp hIn
    by_cases hG : (inp.isMultinationalGroup &&
        decide ((evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
            inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur ≥ minQualifyingYears) &&
        ((match inp.upeJurisdiction with
          | .hk => (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
              inp.isMultinationalGroup inp.isTransitionYear).inPillar2Scope && inp.isMultinationalGroup
          | .sg => (evalForeignLeg sgConfig inp.sg inp.fyStartDate
              (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
                inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur
              inp.isMultinationalGroup inp.isTransitionYear).iirInForce
          | .uk => (evalForeignLeg ukConfig inp.uk inp.fyStartDate
              (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
                inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur
              inp.isMultinationalGroup inp.isTransitionYear).iirInForce
          | .ie => (evalForeignLeg ieConfig inp.ie inp.fyStartDate
              (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
                inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur
              inp.isMultinationalGroup inp.isTransitionYear).iirInForce
          | .other => false) ||
          !(filterCodes
              [("SG", (evalForeignLeg sgConfig inp.sg inp.fyStartDate
                  (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
                    inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur
                  inp.isMultinationalGroup inp.isTransitionYear).utprInForce),
               ("UK", (evalForeignLeg ukConfig inp.uk inp.fyStartDate
                  (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
                    inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur
                  inp.isMultinationalGroup inp.isTransitionYear).utprInForce),
               ("IE", (evalForeignLeg ieConfig inp.ie inp.fyStartDate
                  (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
                    inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur
                  inp.isMultinationalGroup inp.isTransitionYear).utprInForce)]).isEmpty &&
          !(!(filterCodes
              [("SG", (evalForeignLeg sgConfig inp.sg inp.fyStartDate
                  (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
                    inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur
                  inp.isMultinationalGroup inp.isTransitionYear).utprInForce),
               ("UK", (evalForeignLeg ukConfig inp.uk inp.fyStartDate
                  (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
                    inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur
                  inp.isMultinationalGroup inp.isTransitionYear).utprInForce),
               ("IE", (evalForeignLeg ieConfig inp.ie inp.fyStartDate
                  (evalHkLeg inp.hk inp.fyStartDate inp.preceding4YrRevenuesEurCents
                    inp.isMultinationalGroup inp.isTransitionYear).yearsMeeting750mEur
                  inp.isMultinationalGroup inp.isTransitionYear).utprInForce)]).isEmpty &&
              decide (inp.fyStartDate.toKey ≤ utprSafeHarbourMaxFyStartKey) &&
              decide (inp.fiscalYearMonths ≤ utprSafeHarbourMaxFyMonths) &&
              decide (inp.upeStatutoryCitRateBps ≥ utprSafeHarbourMinCitBps)))) = true
    · simp only [hG, ↓reduceIte] at hExp
      rw [filterCodes_mem_iff] at hExp hIn
      simp only [List.mem_cons, Prod.mk.injEq, List.not_mem_nil, or_false] at hExp hIn
      rcases hExp with ⟨rfl, hE⟩ | ⟨rfl, hE⟩ | ⟨rfl, hE⟩ | ⟨rfl, hE⟩ <;>
        rcases hIn with ⟨hC, hS⟩ | ⟨hC, hS⟩ | ⟨hC, hS⟩ | ⟨hC, hS⟩
      all_goals try (simp at hC)
      all_goals simp [isExposed, hS.symm] at hE
    · simp only [hG] at hExp
      simp at hExp

/-! ## Strict CLI Input Parsers -/

private def isCanonicalNatStr (s : String) : Bool :=
  !s.isEmpty && s.all Char.isDigit && !(s.length > 1 && s.startsWith "0")

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if !isCanonicalNatStr s then
    .error s!"Invalid integer for {field}: {s}"
  else
    match s.toNat? with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{field} out of range [{lo}, {hi}]: {n}"
    | none => .error s!"Invalid integer for {field}: {s}"

private def parseIntBounded (field s : String) (lo hi : Int) : Except String Int :=
  match s.toList with
  | '-' :: rest =>
    let magStr := String.ofList rest
    if magStr.isEmpty || !magStr.all Char.isDigit || magStr.startsWith "0" then
      .error s!"Invalid integer for {field}: {s}"
    else
      match magStr.toNat? with
      | some m =>
        let z : Int := - (m : Int)
        if lo ≤ z && z ≤ hi then .ok z
        else .error s!"{field} out of range [{lo}, {hi}]: {z}"
      | none => .error s!"Invalid integer for {field}: {s}"
  | _ =>
    match parseNatBounded field s 0 hi.toNat with
    | .ok n =>
      let z : Int := (n : Int)
      if lo ≤ z && z ≤ hi then .ok z
      else .error s!"{field} out of range [{lo}, {hi}]: {z}"
    | .error _ => .error s!"Invalid integer for {field}: {s}"

private def parseOptNatBounded (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else (parseNatBounded field s lo hi).map some

private def parseOptIntBounded (field s : String) (lo hi : Int) : Except String (Option Int) :=
  if s == "-" then .ok none
  else (parseIntBounded field s lo hi).map some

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
    else
      .ok d

private def parseRev4CsvStrict (rev4Csv : String) : Except String (List Nat) :=
  if rev4Csv.isEmpty then
    .error "Field 'preceding_4yr_consolidated_revenues_eur_cents' must be a list of exactly 4 integers."
  else
    let parts := rev4Csv.splitOn ","
    if parts.length != precedingWindowYears then
      .error "Field 'preceding_4yr_consolidated_revenues_eur_cents' must be a list of exactly 4 integers."
    else
      parts.mapM (fun tok => parseNatBounded "preceding_4yr_consolidated_revenues_eur_cents" tok 0 signedCentsBound)

private def parseLegArgs (label : String) (args : List String) : Except String LegInput :=
  let bound : Int := (signedCentsBound : Int)
  match args with
  | [incStr, taxStr, payStr, astStr, cbcrElStr, cbcrRevStr, cbcrPbtEurStr, cbcrPbtLocStr, cbcrTaxStr] => do
    let inc ← parseIntBounded s!"{label}.net_globe_income_cents" incStr (-bound) bound
    let tax ← parseNatBounded s!"{label}.adjusted_covered_taxes_cents" taxStr 0 signedCentsBound
    let pay ← parseNatBounded s!"{label}.eligible_payroll_cents" payStr 0 signedCentsBound
    let ast ← parseNatBounded s!"{label}.eligible_tangible_assets_cents" astStr 0 signedCentsBound
    let cbcrEl ← parseBoolStrict s!"{label}.cbcr_safe_harbour_elected" cbcrElStr
    let cbcrRev? ← parseOptNatBounded s!"{label}.cbcr_revenue_eur_cents" cbcrRevStr 0 signedCentsBound
    let cbcrPbtEur? ← parseOptIntBounded s!"{label}.cbcr_profit_before_tax_eur_cents" cbcrPbtEurStr (-bound) bound
    let cbcrPbtLoc? ← parseOptIntBounded s!"{label}.cbcr_profit_before_tax_cents" cbcrPbtLocStr (-bound) bound
    let cbcrTax? ← parseOptNatBounded s!"{label}.cbcr_simplified_covered_taxes_cents" cbcrTaxStr 0 signedCentsBound
    .ok {
      netGlobeIncomeCents := inc
      adjustedCoveredTaxesCents := tax
      eligiblePayrollCents := pay
      eligibleTangibleAssetsCents := ast
      cbcrSafeHarbourElected := cbcrEl
      cbcrRevenueEurCents := cbcrRev?
      cbcrProfitBeforeTaxEurCents := cbcrPbtEur?
      cbcrProfitBeforeTaxLocalCents := cbcrPbtLoc?
      cbcrSimplifiedCoveredTaxesCents := cbcrTax?
    }
  | _ => .error s!"Invalid argument count for {label} leg (expected 9)."

private def validateLegCbcr (label : String) (commencementKey : Nat) (fyStart : YMD) (leg : LegInput) :
    Except String Unit :=
  let commenced := decide (fyStart.toKey ≥ commencementKey)
  let cbcrThreshOpt := if commenced then corridorCbcrEtrThresholdBps fyStart.year else none
  if leg.cbcrSafeHarbourElected && cbcrThreshOpt.isSome then
    let missing0 := if leg.cbcrRevenueEurCents.isNone then ["cbcr_revenue_eur_cents"] else []
    let missing1 := missing0 ++ (if leg.cbcrProfitBeforeTaxEurCents.isNone then ["cbcr_profit_before_tax_eur_cents"] else [])
    let missing2 := missing1 ++ (if leg.cbcrProfitBeforeTaxLocalCents.isNone then ["cbcr_profit_before_tax_cents"] else [])
    let missing := missing2 ++ (if leg.cbcrSimplifiedCoveredTaxesCents.isNone then ["cbcr_simplified_covered_taxes_cents"] else [])
    if !missing.isEmpty then
      .error s!"Missing required CbCR field(s) on {label}: {String.intercalate ", " missing}"
    else
      .ok ()
  else
    .ok ()

/-! ## JSON Encoding -/

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def encodeForeignLeg (r : ForeignLegResult) : String :=
  jObj [
    ("jurisdiction", jStr r.jurisdiction),
    ("tax_code", jStr r.taxCode),
    ("currency", jStr r.currency),
    ("verification_tier", jStr corridorVerificationTier),
    ("in_pillar2_scope", jBool r.inPillar2Scope),
    ("applies_to_wholly_domestic_groups", jBool r.appliesToWhollyDomestic),
    ("iir_in_force", jBool r.iirInForce),
    ("utpr_in_force", jBool r.utprInForce),
    ("sbie_payroll_rate_bps", jNat r.sbiePayrollRateBps),
    ("sbie_tangible_asset_rate_bps", jNat r.sbieTangibleAssetRateBps),
    ("sbie_total_cents", jNat r.sbieTotalCents),
    ("cbcr_simplified_etr_threshold_bps", jOptNat r.cbcrSimplifiedEtrThresholdBps),
    ("safe_harbour_qualified", jBool r.safeHarbourQualified),
    ("safe_harbour_basis", jStr r.safeHarbourBasis.toSlug),
    ("full_globe_calculation_required", jBool r.fullGlobeCalculationRequired),
    ("globe_etr_floor_bps", jOptNat r.globeEtrFloorBps),
    ("excess_profit_cents", jNat r.excessProfitCents),
    ("qdmtt_topup_tax_cents", jNat r.qdmttTopupTaxCents),
    ("filing_mandatory", jBool r.filingMandatory),
    ("registration_or_notification_due_months_after_fye", jOptNat r.registrationMonths),
    ("topup_tax_return_due_months_after_fye", jOptNat r.returnMonths)
  ]

private def encodeHkLeg (isMne : Bool) (r : HkLegResult) : String :=
  let base := [
    ("ok", jBool true),
    ("rule_id", jStr hkmttRuleId),
    ("verification_tier", jStr (if isMne then hkmttVerificationTier else "tier2_boundary_swept")),
    ("fiscal_year", jNat r.fiscalYear),
    ("years_meeting_750m_eur_threshold", jNat r.yearsMeeting750mEur),
    ("in_pillar2_scope", jBool r.inPillar2Scope),
    ("wholly_domestic_mne_exclusion_applied", jBool r.whollyDomesticMneExclusionApplied),
    ("sbie_payroll_rate_bps", jNat r.sbiePayrollRateBps),
    ("sbie_tangible_asset_rate_bps", jNat r.sbieTangibleAssetRateBps),
    ("sbie_payroll_hkd_cents", jNat r.sbiePayrollHkdCents),
    ("sbie_tangible_assets_hkd_cents", jNat r.sbieTangibleAssetsHkdCents),
    ("sbie_total_hkd_cents", jNat r.sbieTotalHkdCents),
    ("cbcr_simplified_etr_threshold_bps", jOptNat r.cbcrSimplifiedEtrThresholdBps),
    ("safe_harbour_qualified", jBool r.safeHarbourQualified),
    ("safe_harbour_basis", jStr r.safeHarbourBasis.toSlug),
    ("full_globe_calculation_required", jBool r.fullGlobeCalculationRequired),
    ("globe_etr_floor_bps", jOptNat r.globeEtrFloorBps),
    ("excess_profit_hkd_cents", jNat r.excessProfitHkdCents),
    ("hkmtt_topup_tax_hkd_cents", jNat r.hkmttTopupTaxHkdCents),
    ("hkas12_current_topup_provision_hkd_cents", jNat r.hkas12CurrentTopupProvisionHkdCents),
    ("utpr_in_force", jBool r.utprInForce),
    ("portal_filing_mandatory", jBool r.portalFilingMandatory),
    ("topup_tax_notification_due_months_after_fye", jOptNat r.topupTaxNotificationDueMonthsAfterFye),
    ("topup_tax_return_due_months_after_fye", jOptNat r.topupTaxReturnDueMonthsAfterFye)
  ]
  if isMne then
    jObj (base ++ [("lean_theorems", jArr (hkmttPillar2LeanTheorems.map jStr))])
  else
    jObj base

def renderCorridorJsonReceipt (r : CorridorResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr corridorRuleId),
    ("regime_applied", jStr corridorRegimeApplied),
    ("verification_tier", jStr corridorVerificationTier),
    ("lean_theorems", jArr (corridorLeanTheorems.map jStr)),
    ("fiscal_year", jNat r.fiscalYear),
    ("is_multinational_group", jBool r.isMultinationalGroup),
    ("years_meeting_750m_eur_threshold", jNat r.yearsMeeting750mEur),
    ("in_qdmtt_scope_jurisdictions", jArr (r.inQdmttScopeJurisdictions.map jStr)),
    ("in_qdmtt_scope_count", jNat r.inQdmttScopeCount),
    ("positive_qdmtt_jurisdictions", jArr (r.positiveQdmttJurisdictions.map jStr)),
    ("utpr_active_jurisdictions", jArr (r.utprActiveJurisdictions.map jStr)),
    ("transitional_utpr_safe_harbour_active", jBool r.transitionalUtprSafeHarbourActive),
    ("unshielded_low_tax_foreign_iir_utpr_exposed_jurisdictions", jArr (r.unshieldedLowTaxExposedJurisdictions.map jStr)),
    ("per_jurisdiction", jObj [
      ("HK", encodeHkLeg r.isMultinationalGroup r.hk),
      ("SG", encodeForeignLeg r.sg),
      ("UK", encodeForeignLeg r.uk),
      ("IE", encodeForeignLeg r.ie)
    ])
  ]

/-! ## CLI Dispatch -/

/--
  CLI:
  `hk-rules corridor-beps-pillar2-qdmtt <fyStart> <rev4Csv> <isMne> <isTrans> <fyMonths> <upeJur> <upeCitBps> <hk:9> <sg:9> <uk:9> <ie:9>`
  Each leg has 9 args: `netGlobeIncome adjCovTax payroll assets cbcrElected cbcrRevEur cbcrPbtEur cbcrPbtLocal cbcrSimpTax`
  (use exact `"-"` for omitted optional CbCR values).
-/
def evalCorridorCli : List String → Except String String
  | fyStartStr :: rev4Csv :: isMneStr :: isTransStr :: fyMonthsStr :: upeJurStr :: upeCitStr :: rest => do
    if rest.length != 36 then
      throw s!"Expected 43 arguments (7 top-level + 4x9 leg args), got {7 + rest.length}."
    let fyStart ← parseIsoStrict "fiscal_year_start_date" fyStartStr
    let revs ← parseRev4CsvStrict rev4Csv
    let isMne ← parseBoolStrict "is_multinational_group" isMneStr
    let isTrans ← parseBoolStrict "is_transition_year" isTransStr
    let fyMonths ← parseNatBounded "fiscal_year_months" fyMonthsStr 1 maxFyMonths
    let upeJur ← match parseUpeJurisdiction upeJurStr with
      | some u => .ok u
      | none => .error s!"Invalid upe_jurisdiction: {upeJurStr}"
    let upeCit ← parseNatBounded "upe_statutory_cit_rate_bps" upeCitStr 0 maxCitBps
    let hkArgs := rest.take 9
    let sgArgs := (rest.drop 9).take 9
    let ukArgs := (rest.drop 18).take 9
    let ieArgs := (rest.drop 27).take 9
    let hkLeg ← parseLegArgs "HK" hkArgs
    let sgLeg ← parseLegArgs "SG" sgArgs
    let ukLeg ← parseLegArgs "UK" ukArgs
    let ieLeg ← parseLegArgs "IE" ieArgs
    validateLegCbcr "HK" hkmttCommencementDateKey fyStart hkLeg
    validateLegCbcr "SG" sgConfig.qdmttCommencementKey fyStart sgLeg
    validateLegCbcr "UK" ukConfig.qdmttCommencementKey fyStart ukLeg
    validateLegCbcr "IE" ieConfig.qdmttCommencementKey fyStart ieLeg
    let res := evalCorridor {
      fyStartDate := fyStart
      preceding4YrRevenuesEurCents := revs
      isMultinationalGroup := isMne
      isTransitionYear := isTrans
      fiscalYearMonths := fyMonths
      upeJurisdiction := upeJur
      upeStatutoryCitRateBps := upeCit
      hk := hkLeg
      sg := sgLeg
      uk := ukLeg
      ie := ieLeg
    }
    .ok (renderCorridorJsonReceipt res)
  | _ => .error "Usage: hk-rules corridor-beps-pillar2-qdmtt <fyStart> <rev4Csv> <isMne> <isTrans> <fyMonths> <upeJur> <upeCitBps> <hk:9> <sg:9> <uk:9> <ie:9>"

private def runCorridorCli (args : List String) : IO UInt32 := do
  match evalCorridorCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("corridor-beps-pillar2-qdmtt", runCorridorCli)
]

end HKRules.Rules.Corridor.BepsPillar2Qdmtt
