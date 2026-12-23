/-
  HKRules.Rules.Cap615.AmloCddGates
  Clean-room formalization of Hong Kong Anti-Money Laundering and Counter-Terrorist
  Financing Ordinance (Cap. 615) Schedule 2 CDD, Strict >25% UBO, Wire and VA Transfer
  Information, 2023-06-01 Former-PEP & Digital-ID Cutoffs, 5-Year Record-Keeping Floor,
  and Enacted Part 5B VATP Licensing Gates (mirroring `hk_rules_mcp/rules/cap615_amlo_cdd_gates.py`).
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap615.AmloCddGates

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

def cap615RuleId : String :=
  "amlo.cap615.sch2_cdd_and_va_gates"

def cap615VerificationTier : String :=
  "tier3_lean4_proved"

def bpsDenominator : Nat :=
  10000

def uboStrictGtThresholdBps : Nat :=
  2500

def maxEquityHolders : Nat :=
  32

def maxSafeCents : Nat :=
  1_000_000_000_000_000

def maxAuthorityRetentionYears : Nat :=
  100

def cutoffDnfbp2018_03_01Key : Nat :=
  20180301

def cutoffVatpPep2023_06_01Key : Nat :=
  20230601

def cutoffVatpTransitionEnd2024_05_31Key : Nat :=
  20240531

def cutoffCap656Stablecoin2025_08_01Key : Nat :=
  20250801

def standardOccasionalFloorCents : Cents :=
  12_000_000

def transferCddFloorCents : Cents :=
  800_000

def licensedVasProviderOccasionalCddFloorCents : Cents :=
  800_000

def fullTransferInformationFloorCents : Cents :=
  800_000

def vatpMinPaidUpCapitalCents : Cents :=
  500_000_000

def s53zrdMaxFineCents : Cents :=
  500_000_000

def s53zrdMaxImprisonmentMonths : Nat :=
  84

def statutoryRetentionFloorYears : Nat :=
  5

inductive InstitutionType where
  | hkmaAi
  | sfcLc
  | sfcVatp
  | customsMso
  | crTcsp
  | hkmaSvf
  | unlicensedEntity
  deriving Repr, DecidableEq

def InstitutionType.toSlug : InstitutionType → String
  | .hkmaAi => "hkma_ai"
  | .sfcLc => "sfc_lc"
  | .sfcVatp => "sfc_vatp"
  | .customsMso => "customs_mso"
  | .crTcsp => "cr_tcsp"
  | .hkmaSvf => "hkma_svf"
  | .unlicensedEntity => "unlicensed_entity"

def parseInstitutionType (s : String) : Option InstitutionType :=
  match s.trimAscii.toString with
  | "hkma_ai" => some .hkmaAi
  | "sfc_lc" => some .sfcLc
  | "sfc_vatp" => some .sfcVatp
  | "customs_mso" => some .customsMso
  | "cr_tcsp" => some .crTcsp
  | "hkma_svf" => some .hkmaSvf
  | "unlicensed_entity" => some .unlicensedEntity
  | _ => none

inductive CustomerType where
  | individual
  | corporation
  | trust
  deriving Repr, DecidableEq

def CustomerType.toSlug : CustomerType → String
  | .individual => "individual"
  | .corporation => "corporation"
  | .trust => "trust"

def parseCustomerType (s : String) : Option CustomerType :=
  match s.trimAscii.toString with
  | "individual" => some .individual
  | "corporation" => some .corporation
  | "trust" => some .trust
  | _ => none

inductive PepCategory where
  | none
  | nonHkPep
  | formerNonHkPep
  | hkDomesticPep
  | intlOrgPep
  | formerHkOrIntlPep
  deriving Repr, DecidableEq

def PepCategory.toSlug : PepCategory → String
  | .none => "none"
  | .nonHkPep => "non_hk_pep"
  | .formerNonHkPep => "former_non_hk_pep"
  | .hkDomesticPep => "hk_domestic_pep"
  | .intlOrgPep => "intl_org_pep"
  | .formerHkOrIntlPep => "former_hk_or_intl_pep"

def parsePepCategory (s : String) : Option PepCategory :=
  match s.trimAscii.toString with
  | "none" => some .none
  | "non_hk_pep" => some .nonHkPep
  | "former_non_hk_pep" => some .formerNonHkPep
  | "hk_domestic_pep" => some .hkDomesticPep
  | "intl_org_pep" => some .intlOrgPep
  | "former_hk_or_intl_pep" => some .formerHkOrIntlPep
  | _ => none

inductive OnboardingChannel where
  | inPerson
  | remoteRecognizedDigitalId
  | remoteUnrecognizedId
  deriving Repr, DecidableEq

def OnboardingChannel.toSlug : OnboardingChannel → String
  | .inPerson => "in_person"
  | .remoteRecognizedDigitalId => "remote_recognized_digital_id"
  | .remoteUnrecognizedId => "remote_unrecognized_id"

def parseOnboardingChannel (s : String) : Option OnboardingChannel :=
  match s.trimAscii.toString with
  | "in_person" => some .inPerson
  | "remote_recognized_digital_id" => some .remoteRecognizedDigitalId
  | "remote_unrecognized_id" => some .remoteUnrecognizedId
  | _ => none

inductive TransactionKind where
  | accountRelationship
  | standardOccasional
  | wireTransfer
  | vaTransfer
  deriving Repr, DecidableEq

def TransactionKind.toSlug : TransactionKind → String
  | .accountRelationship => "account_relationship"
  | .standardOccasional => "standard_occasional"
  | .wireTransfer => "wire_transfer"
  | .vaTransfer => "va_transfer"

def parseTransactionKind (s : String) : Option TransactionKind :=
  match s.trimAscii.toString with
  | "account_relationship" => some .accountRelationship
  | "standard_occasional" => some .standardOccasional
  | "wire_transfer" => some .wireTransfer
  | "va_transfer" => some .vaTransfer
  | _ => none

inductive VaServiceActivity where
  | none
  | vatpExchange
  | vaDealingOtc
  | vaCustody
  | vaAdvisory
  | vaManagement
  deriving Repr, DecidableEq

def VaServiceActivity.toSlug : VaServiceActivity → String
  | .none => "none"
  | .vatpExchange => "vatp_exchange"
  | .vaDealingOtc => "va_dealing_otc"
  | .vaCustody => "va_custody"
  | .vaAdvisory => "va_advisory"
  | .vaManagement => "va_management"

def parseVaServiceActivity (s : String) : Option VaServiceActivity :=
  match s.trimAscii.toString with
  | "none" => some .none
  | "vatp_exchange" => some .vatpExchange
  | "va_dealing_otc" => some .vaDealingOtc
  | "va_custody" => some .vaCustody
  | "va_advisory" => some .vaAdvisory
  | "va_management" => some .vaManagement
  | _ => none

/-- Enacted regime classification by `YYYYMMDD` integer date key (`>= 2018-03-01`). -/
def enactedRegimeSlug (dateKey : Nat) : String :=
  if dateKey ≥ cutoffCap656Stablecoin2025_08_01Key then
    "amlo_2025_cap656_stablecoin"
  else if dateKey ≥ cutoffVatpPep2023_06_01Key then
    "amlo_2023_vatp_non_hk_pep"
  else
    "amlo_2018_dnfbp_tcsp"

/-- Strict `> 2500` bps corporate beneficial ownership predicate (`Cap. 615 Sch. 2 s. 1`). -/
def isQualifyingUboHoldingBps (bps : Nat) : Bool :=
  decide (bps > uboStrictGtThresholdBps)

/-- Count qualifying equity beneficial owners strictly exceeding `2500` bps. -/
def countQualifyingUboHolders (holdersBps : List Nat) : Nat :=
  match holdersBps with
  | [] => 0
  | b :: bs => (if isQualifyingUboHoldingBps b then 1 else 0) + countQualifyingUboHolders bs

/-- Sum of basis points in a holder list. -/
def sumBps : List Nat → Nat
  | [] => 0
  | b :: bs => b + sumBps bs

/-- Single transfers by an ordering institution, outside Sch. 2 s. 12(2), (6) and (7). -/
def isCoveredTransfer (txKind : TransactionKind) (post2023 : Bool) : Bool :=
  match txKind with
  | .wireTransfer => true
  | .vaTransfer => post2023
  | .standardOccasional | .accountRelationship => false

/-- Sch. 2 s. 3(1)(b), (1A) and (1B), in HKD cents. -/
def occasionalCddFloorCents (txKind : TransactionKind) (inst : InstitutionType) (post2023 : Bool) : Cents :=
  if isCoveredTransfer txKind post2023 then transferCddFloorCents
  else if post2023 && inst == .sfcVatp && txKind == .standardOccasional then
    licensedVasProviderOccasionalCddFloorCents
  else standardOccasionalFloorCents

inductive TransferInformationLevel where
  | none
  | basic
  | full
  deriving Repr, DecidableEq

def TransferInformationLevel.toSlug : TransferInformationLevel → String
  | .none => "none"
  | .basic => "basic"
  | .full => "full"

/-- Sch. 2 ss. 12(3A), (5) and 13A(3)-(4) require basic information even below HK$8,000. -/
def transferInformationLevel (txKind : TransactionKind) (post2023 : Bool)
    (amountCents : Cents) : TransferInformationLevel :=
  if isCoveredTransfer txKind post2023 then
    if amountCents ≥ fullTransferInformationFloorCents then .full else .basic
  else .none

/-- Mandatory Schedule 2 s. 10 senior-management approval gate for PEPs (business relationships). -/
def evalPepMandatorySeniorApproval (pep : PepCategory) (post2023 : Bool)
    (residualHigh : Option Bool) (isOccasional : Bool) : Bool :=
  match pep with
  | .none => false
  | _ =>
    if isOccasional then false
    else
      match pep with
      | .none => false
      | .nonHkPep => true
      | .formerNonHkPep =>
        if post2023 then
          match residualHigh with
          | some false => false
          | some true | Option.none => true
        else true
      | .hkDomesticPep | .intlOrgPep | .formerHkOrIntlPep =>
        match residualHigh with
        | some true => true
        | some false | Option.none => false

/-- Schedule 2 s. 10 PEP EDD mode slug (business relationships vs. occasional transactions). -/
def evalPepEddMode (pep : PepCategory) (post2023 : Bool)
    (residualHigh : Option Bool) (isOccasional : Bool) : String :=
  match pep with
  | .none => "not_pep"
  | _ =>
    if isOccasional then
      match residualHigh with
      | some true => "s15_risk_based_occasional_tx"
      | some false | Option.none => "not_applicable_occasional_tx"
    else
      match pep with
      | .none => "not_pep"
      | .nonHkPep => "mandatory_s10_edd"
      | .formerNonHkPep =>
        if post2023 then
          match residualHigh with
          | some false => "risk_based_former_pep_s10_3"
          | some true | Option.none => "mandatory_s10_edd"
        else
          "mandatory_s10_edd"
      | .hkDomesticPep | .intlOrgPep =>
        match residualHigh with
        | some true => "mandatory_s10_edd"
        | some false | Option.none => "risk_based_domestic_or_intl_org_pep"
      | .formerHkOrIntlPep =>
        match residualHigh with
        | some true => "mandatory_s10_edd"
        | some false | Option.none =>
          if post2023 then
            "risk_based_former_pep_s10_3"
          else
            "risk_based_domestic_or_intl_org_pep"

/-- Schedule 2 s. 9 non-face-to-face supplementary measures gate. -/
def evalRemoteS9MeasuresRequired (channel : OnboardingChannel) (post2023 : Bool) : Bool :=
  match channel with
  | .inPerson => false
  | .remoteUnrecognizedId => true
  | .remoteRecognizedDigitalId => !post2023

/-- Schedule 2 Part 3 s. 20 effective record-keeping retention period in years. -/
def effectiveRetentionYears (statutoryFloor authorityExtension : Nat) : Nat :=
  if authorityExtension ≥ statutoryFloor then authorityExtension else statutoryFloor

structure Cap615Input where
  assessmentDate : YMD
  institutionType : InstitutionType
  customerType : CustomerType
  equityHoldersBps : List Nat
  controllingNaturalPersonCount : Nat
  beneficialOwnersVerified : Bool
  hasSeniorManagingOfficialVerified : Bool
  pepCategory : PepCategory
  pepResidualRiskHigh : Option Bool
  onboardingChannel : OnboardingChannel
  transactionKind : TransactionKind
  transactionAmountCents : Cents
  isOccasionalTransaction : Bool
  vaServiceActivity : VaServiceActivity
  authorityWrittenRetentionYears : Nat
  deriving Repr, DecidableEq

structure Cap615Result where
  assessmentDate : YMD
  regimeApplied : String
  institutionType : InstitutionType
  customerType : CustomerType
  uboEquityQualifyingCount : Nat
  uboSeniorManagingOfficialFallbackApplied : Bool
  uboVerificationSatisfied : Bool
  s13aVaTravelRuleInForce : Bool
  occasionalCddFloorCents : Cents
  fullCddTriggered : Bool
  transferInformationLevel : TransferInformationLevel
  travelRuleTriggered : Bool
  pepMandatorySeniorMgmtApproval : Bool
  pepEddMode : String
  remoteS9AdditionalMeasuresRequired : Bool
  vaAuthorizationRequired : Bool
  vaAuthorizationRoute : String
  vaBankBlanketExemptionAvailable : Bool
  vaTransitionalWindowDays : Nat
  vaMinPaidUpCapitalCents : Cents
  maxUnlicensedVaFineCents : Cents
  maxUnlicensedVaImprisonmentMonths : Nat
  minRecordRetentionYears : Nat
  deriving Repr, DecidableEq

def validateCap615Input (inp : Cap615Input) : Except String Unit := do
  if inp.assessmentDate.toKey < cutoffDnfbp2018_03_01Key then
    .error "Field 'assessment_date' must be >= 2018-03-01."
  if inp.equityHoldersBps.length > maxEquityHolders then
    .error s!"Field 'equity_holders_bps' exceeds maxItems={maxEquityHolders}."
  if inp.customerType == .individual && !inp.equityHoldersBps.isEmpty then
    .error "Field 'equity_holders_bps' must be empty when customer_type is 'individual'."
  if inp.customerType == .trust && !inp.equityHoldersBps.isEmpty then
    .error "Field 'equity_holders_bps' must be empty when customer_type is 'trust'."
  for b in inp.equityHoldersBps do
    if b > bpsDenominator then
      .error "Each entry in 'equity_holders_bps' must be in 0..10000."
  if sumBps inp.equityHoldersBps > bpsDenominator then
    .error "Sum of 'equity_holders_bps' cannot exceed 10000 bps (100%)."
  if inp.controllingNaturalPersonCount > maxEquityHolders then
    .error s!"Field 'controlling_natural_person_count' must be in 0..{maxEquityHolders}."
  if inp.transactionAmountCents > maxSafeCents then
    .error "Field 'transaction_amount_cents' exceeds maximum bound."
  if inp.transactionKind == .accountRelationship && inp.isOccasionalTransaction then
    .error "Field 'is_occasional_transaction' cannot be true when transaction_kind is 'account_relationship'."
  if inp.transactionKind == .standardOccasional && !inp.isOccasionalTransaction then
    .error "Field 'is_occasional_transaction' cannot be false when transaction_kind is 'standard_occasional'."
  if inp.authorityWrittenRetentionYears > maxAuthorityRetentionYears then
    .error s!"Field 'authority_written_retention_years' must be in 0..{maxAuthorityRetentionYears}."
  .ok ()

/-- Evaluate enacted Cap. 615 Schedule 2 CDD and Part 5B VATP gates. -/
def evalCap615Enacted (inp : Cap615Input) : Cap615Result :=
  let dateKey := inp.assessmentDate.toKey
  let post2023 := decide (dateKey ≥ cutoffVatpPep2023_06_01Key)
  let regime := enactedRegimeSlug dateKey
  let eqCount :=
    match inp.customerType with
    | .individual | .trust => 0
    | .corporation => countQualifyingUboHolders inp.equityHoldersBps
  let smoFallback :=
    match inp.customerType with
    | .corporation => decide (eqCount == 0 && inp.controllingNaturalPersonCount == 0)
    | .individual | .trust => false
  let uboSatisfied :=
    match inp.customerType with
    | .individual => true
    | .corporation =>
      if smoFallback then inp.hasSeniorManagingOfficialVerified else inp.beneficialOwnersVerified
    | .trust => inp.beneficialOwnersVerified
  let floorCents := occasionalCddFloorCents inp.transactionKind inp.institutionType post2023
  let fullCdd :=
    if inp.isOccasionalTransaction then
      decide (inp.transactionAmountCents ≥ floorCents)
    else
      true
  let infoLevel := transferInformationLevel inp.transactionKind post2023 inp.transactionAmountCents
  let pepApproval := evalPepMandatorySeniorApproval inp.pepCategory post2023 inp.pepResidualRiskHigh inp.isOccasionalTransaction
  let pepMode := evalPepEddMode inp.pepCategory post2023 inp.pepResidualRiskHigh inp.isOccasionalTransaction
  let remoteS9 := evalRemoteS9MeasuresRequired inp.onboardingChannel post2023
  let (vaReq, vaRoute, vaWindow, vaCap) :=
    match inp.vaServiceActivity with
    | .none => (false, "not_applicable", 0, 0)
    | .vatpExchange =>
      if post2023 then
        let window := if dateKey ≤ cutoffVatpTransitionEnd2024_05_31Key then 366 else 0
        (true, "sfc_part5b_vatp_licence", window, vatpMinPaidUpCapitalCents)
      else
        (false, "pre_2023_06_01_part5b_not_commenced", 0, 0)
    | .vaDealingOtc | .vaCustody | .vaAdvisory | .vaManagement =>
      (false, "outside_enacted_part5b_vatp_scope", 0, 0)
  let fineCents := if vaReq then s53zrdMaxFineCents else 0
  let prisonMonths := if vaReq then s53zrdMaxImprisonmentMonths else 0
  let retYears := effectiveRetentionYears statutoryRetentionFloorYears inp.authorityWrittenRetentionYears
  {
    assessmentDate := inp.assessmentDate
    regimeApplied := regime
    institutionType := inp.institutionType
    customerType := inp.customerType
    uboEquityQualifyingCount := eqCount
    uboSeniorManagingOfficialFallbackApplied := smoFallback
    uboVerificationSatisfied := uboSatisfied
    s13aVaTravelRuleInForce := post2023
    occasionalCddFloorCents := floorCents
    fullCddTriggered := fullCdd
    transferInformationLevel := infoLevel
    travelRuleTriggered := infoLevel != .none
    pepMandatorySeniorMgmtApproval := pepApproval
    pepEddMode := pepMode
    remoteS9AdditionalMeasuresRequired := remoteS9
    vaAuthorizationRequired := vaReq
    vaAuthorizationRoute := vaRoute
    vaBankBlanketExemptionAvailable := false
    vaTransitionalWindowDays := vaWindow
    vaMinPaidUpCapitalCents := vaCap
    maxUnlicensedVaFineCents := fineCents
    maxUnlicensedVaImprisonmentMonths := prisonMonths
    minRecordRetentionYears := retYears
  }

/-! ## Constructive Tier 3 Theorems -/

/--
  Theorem 1 (`cap615_ubo_strict_gt_2500_bps`):
  Schedule 2 s. 1 corporate beneficial ownership requires strictly exceeding `2500` bps (`> 25%`),
  and any four-holder structure where every holder is `<= 2500` bps (including `[2500, 2500, 2500, 2500]`)
  yields `0` qualifying equity UBOs.
-/
theorem cap615_ubo_strict_gt_2500_bps
    (bps a b c d : Nat)
    (ha : a ≤ 2500) (hb : b ≤ 2500) (hc : c ≤ 2500) (hd : d ≤ 2500) :
    (isQualifyingUboHoldingBps bps = true ↔ bps > 2500) ∧
    countQualifyingUboHolders [a, b, c, d] = 0 := by
  constructor
  · simp [isQualifyingUboHoldingBps, uboStrictGtThresholdBps]
  · have hfa : isQualifyingUboHoldingBps a = false := by
      simp [isQualifyingUboHoldingBps, uboStrictGtThresholdBps]; omega
    have hfb : isQualifyingUboHoldingBps b = false := by
      simp [isQualifyingUboHoldingBps, uboStrictGtThresholdBps]; omega
    have hfc : isQualifyingUboHoldingBps c = false := by
      simp [isQualifyingUboHoldingBps, uboStrictGtThresholdBps]; omega
    have hfd : isQualifyingUboHoldingBps d = false := by
      simp [isQualifyingUboHoldingBps, uboStrictGtThresholdBps]; omega
    simp [countQualifyingUboHolders, hfa, hfb, hfc, hfd]

/--
  Theorem 1a (`cap615_ubo_verification_evidence`):
  `ubo_verification_satisfied` always follows the evidence for the customer type (Schedule 2 ss. 1-2). A company
  with no holder over 25% and no controller relies on its senior managing official, and on nothing else; any other
  company, and every trust, relies on verified beneficial owners. A count of owners alone never satisfies it.
-/
theorem cap615_ubo_verification_evidence (inp : Cap615Input) :
    let r := evalCap615Enacted inp
    match inp.customerType with
    | .individual =>
      r.uboEquityQualifyingCount = 0 ∧ r.uboSeniorManagingOfficialFallbackApplied = false ∧
        r.uboVerificationSatisfied = true
    | .trust =>
      r.uboEquityQualifyingCount = 0 ∧ r.uboSeniorManagingOfficialFallbackApplied = false ∧
        r.uboVerificationSatisfied = inp.beneficialOwnersVerified
    | .corporation =>
      let fallback := r.uboEquityQualifyingCount = 0 ∧ inp.controllingNaturalPersonCount = 0
      r.uboEquityQualifyingCount = countQualifyingUboHolders inp.equityHoldersBps ∧
        (r.uboSeniorManagingOfficialFallbackApplied = true ↔ fallback) ∧
        r.uboVerificationSatisfied =
          (if fallback then inp.hasSeniorManagingOfficialVerified else inp.beneficialOwnersVerified) := by
  cases hc : inp.customerType <;> simp [evalCap615Enacted, hc]

/-- Theorem 2a. Covered transfers always trigger the Travel Rule. HK$8,000 selects full information
    and is the occasional CDD floor, independently of whether the transfer is occasional. -/
theorem cap615_occasional_and_travel_rule_floors (inp : Cap615Input) :
    let r := evalCap615Enacted inp
    let covered := inp.transactionKind = .wireTransfer ∨
      (inp.transactionKind = .vaTransfer ∧ inp.assessmentDate.toKey ≥ 20230601)
    (r.travelRuleTriggered = true ↔ covered) ∧
    (r.transferInformationLevel = .none ↔ ¬covered) ∧
    (r.transferInformationLevel = .basic ↔ covered ∧ inp.transactionAmountCents < 800_000) ∧
    (r.transferInformationLevel = .full ↔ covered ∧ inp.transactionAmountCents ≥ 800_000) ∧
    (covered → r.occasionalCddFloorCents = 800_000) := by
  cases hk : inp.transactionKind <;>
    by_cases hd : inp.assessmentDate.toKey ≥ 20230601 <;>
    by_cases ha : inp.transactionAmountCents ≥ 800_000 <;>
    simp [evalCap615Enacted, transferInformationLevel, occasionalCddFloorCents, isCoveredTransfer,
      cutoffVatpPep2023_06_01Key, fullTransferInformationFloorCents, transferCddFloorCents, hk, hd, ha] <;>
    exact Nat.lt_of_not_ge ha

/-- Theorem 2b. Sch. 2 s. 3 applies the lower occasional CDD floor to licensed VAS providers'
    other occasional transactions from 2023-06-01, even without a transfer. -/
theorem cap615_occasional_cdd_thresholds (inp : Cap615Input) :
    let r := evalCap615Enacted inp
    let floor := if inp.transactionKind = .wireTransfer ∨
        (inp.assessmentDate.toKey ≥ 20230601 ∧ (inp.transactionKind = .vaTransfer ∨
          (inp.transactionKind = .standardOccasional ∧ inp.institutionType = .sfcVatp)))
      then 800_000 else 12_000_000
    r.occasionalCddFloorCents = floor ∧
    (r.fullCddTriggered = true ↔ inp.isOccasionalTransaction = false ∨ inp.transactionAmountCents ≥ floor) := by
  cases hk : inp.transactionKind <;> cases ho : inp.isOccasionalTransaction <;>
    by_cases hd : inp.assessmentDate.toKey ≥ 20230601 <;>
    simp [evalCap615Enacted, occasionalCddFloorCents, isCoveredTransfer, cutoffVatpPep2023_06_01Key,
      standardOccasionalFloorCents, transferCddFloorCents, licensedVasProviderOccasionalCddFloorCents,
      hk, ho, hd]

/--
  Theorem 3 (`cap615_former_pep_relief_cutoff_20230601`):
  Under Ord. No. 15 of 2022 (`Schedule 2 s. 10(3)`, effective `2023-06-01`), in a business
  relationship a former non-Hong Kong PEP with assessed non-high residual risk (`some false`)
  requires mandatory s. 10 senior-management approval before `2023-06-01` and transitions to
  risk-based treatment (`false`) from `2023-06-01` onward, while unassessed residual risk
  (`Option.none`) fails closed to `true`. Occasional transactions are outside s. 10(1)-(2).
-/
theorem cap615_former_pep_relief_cutoff_20230601
    (dPre dPost : YMD)
    (hPre : dPre.toKey < 20230601)
    (hPost : dPost.toKey ≥ 20230601) :
    evalPepMandatorySeniorApproval .formerNonHkPep (decide (dPre.toKey ≥ cutoffVatpPep2023_06_01Key)) (some false) false = true ∧
    evalPepMandatorySeniorApproval .formerNonHkPep (decide (dPost.toKey ≥ cutoffVatpPep2023_06_01Key)) (some false) false = false ∧
    evalPepMandatorySeniorApproval .formerNonHkPep (decide (dPost.toKey ≥ cutoffVatpPep2023_06_01Key)) Option.none false = true ∧
    (∀ (anyPost : Bool) (anyRisk : Option Bool),
      evalPepMandatorySeniorApproval .formerNonHkPep anyPost anyRisk true = false) := by
  have h1 : decide (dPre.toKey ≥ cutoffVatpPep2023_06_01Key) = false := by
    simp [cutoffVatpPep2023_06_01Key]; omega
  have h2 : decide (dPost.toKey ≥ cutoffVatpPep2023_06_01Key) = true := by
    simp [cutoffVatpPep2023_06_01Key]; omega
  refine ⟨?_, ?_, ?_, ?_⟩
  · rw [h1]; rfl
  · rw [h2]; rfl
  · rw [h2]; rfl
  · intro anyPost anyRisk; rfl

private theorem pep_approval_occasional (pep : PepCategory) (post2023 : Bool) (risk : Option Bool) :
    evalPepMandatorySeniorApproval pep post2023 risk true = false := by
  cases pep <;> rfl

private theorem pep_mode_occasional (pep : PepCategory) (post2023 : Bool) (risk : Option Bool) :
    evalPepEddMode pep post2023 risk true =
      (if pep = .none then "not_pep"
        else if risk = some true then "s15_risk_based_occasional_tx"
        else "not_applicable_occasional_tx") := by
  cases pep <;> rcases risk with _ | _ | _ <;> rfl

/--
  Theorem 3a (`cap615_occasional_no_pep_approval`):
  For every PEP category, date and risk assessment, an occasional transaction never needs the s. 10(1)-(2)
  senior-management approval, which applies to business relationships. A PEP assessed as high risk is reported
  under s. 15 instead.
-/
theorem cap615_occasional_no_pep_approval (inp : Cap615Input) (h : inp.isOccasionalTransaction = true) :
    let r := evalCap615Enacted inp
    r.pepMandatorySeniorMgmtApproval = false ∧
      r.pepEddMode =
        (if inp.pepCategory = .none then "not_pep"
          else if inp.pepResidualRiskHigh = some true then "s15_risk_based_occasional_tx"
          else "not_applicable_occasional_tx") := by
  simp only [evalCap615Enacted, h]
  exact ⟨pep_approval_occasional _ _ _, pep_mode_occasional _ _ _⟩

/--
  Theorem 4 (`cap615_digital_id_s9_cutoff_20230601`):
  Remote onboarding via a recognized digital identification system (`Schedule 2 s. 9`) requires
  supplementary non-face-to-face measures before `2023-06-01` and waives them from `2023-06-01` onward,
  whereas unrecognized remote ID always requires supplementary measures.
-/
theorem cap615_digital_id_s9_cutoff_20230601
    (dPre dPost : YMD)
    (hPre : dPre.toKey < 20230601)
    (hPost : dPost.toKey ≥ 20230601)
    (anyFlag : Bool) :
    evalRemoteS9MeasuresRequired .remoteRecognizedDigitalId (decide (dPre.toKey ≥ cutoffVatpPep2023_06_01Key)) = true ∧
    evalRemoteS9MeasuresRequired .remoteRecognizedDigitalId (decide (dPost.toKey ≥ cutoffVatpPep2023_06_01Key)) = false ∧
    evalRemoteS9MeasuresRequired .remoteUnrecognizedId anyFlag = true := by
  have h1 : decide (dPre.toKey ≥ cutoffVatpPep2023_06_01Key) = false := by
    simp [cutoffVatpPep2023_06_01Key]; omega
  have h2 : decide (dPost.toKey ≥ cutoffVatpPep2023_06_01Key) = true := by
    simp [cutoffVatpPep2023_06_01Key]; omega
  simp [evalRemoteS9MeasuresRequired, h1, h2]

/--
  Theorem 5 (`cap615_retention_years_floor_five`):
  Effective record-keeping retention under `Schedule 2 Part 3 s. 20` is always at least `5` years
  and is monotone in written authority retention extensions.
-/
theorem cap615_retention_years_floor_five
    (ext1 ext2 : Nat)
    (hLe : ext1 ≤ ext2) :
    effectiveRetentionYears statutoryRetentionFloorYears ext1 ≥ 5 ∧
    effectiveRetentionYears statutoryRetentionFloorYears ext1 ≤ effectiveRetentionYears statutoryRetentionFloorYears ext2 := by
  unfold effectiveRetentionYears statutoryRetentionFloorYears
  split <;> split <;> omega

/-! ## CLI & Proof-Carrying JSON Receipt Serializer -/

def cap615LeanTheorems : List String := [
  "HKRules.Rules.Cap615.AmloCddGates.cap615_ubo_strict_gt_2500_bps",
  "HKRules.Rules.Cap615.AmloCddGates.cap615_ubo_verification_evidence",
  "HKRules.Rules.Cap615.AmloCddGates.cap615_occasional_and_travel_rule_floors",
  "HKRules.Rules.Cap615.AmloCddGates.cap615_occasional_cdd_thresholds",
  "HKRules.Rules.Cap615.AmloCddGates.cap615_former_pep_relief_cutoff_20230601",
  "HKRules.Rules.Cap615.AmloCddGates.cap615_occasional_no_pep_approval",
  "HKRules.Rules.Cap615.AmloCddGates.cap615_digital_id_s9_cutoff_20230601",
  "HKRules.Rules.Cap615.AmloCddGates.cap615_retention_years_floor_five"
]

private def parseNatCli (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBool01Cli (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "1" => .ok true
  | "0" => .ok false
  | _ => .error s!"Invalid 0/1 boolean flag for {label}: {s}"

private def parseOptBool01Cli (label s : String) : Except String (Option Bool) :=
  match s.trimAscii.toString with
  | "1" => .ok (some true)
  | "0" => .ok (some false)
  | "none" | "null" => .ok Option.none
  | _ => .error s!"Invalid 0/1/none/null boolean flag for {label}: {s}"

private def parseHoldersCsvCli (csv : String) : Except String (List Nat) := do
  let trimmed := csv.trimAscii.toString
  if trimmed.isEmpty || trimmed == "none" then
    return []
  let parts := trimmed.splitOn ","
  let mut acc : List Nat := []
  for p in parts do
    let n ← parseNatCli "equity_holders_bps" p
    acc := acc ++ [n]
  return acc

def renderCap615JsonReceipt (r : Cap615Result) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr cap615RuleId),
    ("verification_tier", jStr cap615VerificationTier),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("regulatory_overlay", jStr "enacted_only"),
    ("regime_applied", jStr r.regimeApplied),
    ("institution_type", jStr r.institutionType.toSlug),
    ("customer_type", jStr r.customerType.toSlug),
    ("ubo_statutory_threshold_bps", jNat uboStrictGtThresholdBps),
    ("ubo_threshold_is_strict_gt", jBool true),
    ("ubo_equity_qualifying_count", jNat r.uboEquityQualifyingCount),
    ("ubo_senior_managing_official_fallback_applied", jBool r.uboSeniorManagingOfficialFallbackApplied),
    ("ubo_verification_satisfied", jBool r.uboVerificationSatisfied),
    ("s13a_va_travel_rule_in_force", jBool r.s13aVaTravelRuleInForce),
    ("occasional_cdd_floor_cents", jNat r.occasionalCddFloorCents),
    ("full_cdd_triggered", jBool r.fullCddTriggered),
    ("transfer_information_level", jStr r.transferInformationLevel.toSlug),
    ("travel_rule_triggered", jBool r.travelRuleTriggered),
    ("pep_mandatory_senior_mgmt_approval", jBool r.pepMandatorySeniorMgmtApproval),
    ("pep_edd_mode", jStr r.pepEddMode),
    ("remote_s9_additional_measures_required", jBool r.remoteS9AdditionalMeasuresRequired),
    ("va_authorization_required", jBool r.vaAuthorizationRequired),
    ("va_authorization_route", jStr r.vaAuthorizationRoute),
    ("va_bank_blanket_exemption_available", jBool r.vaBankBlanketExemptionAvailable),
    ("va_transitional_window_days", jNat r.vaTransitionalWindowDays),
    ("va_min_paid_up_capital_cents", jNat r.vaMinPaidUpCapitalCents),
    ("max_unlicensed_va_fine_cents", jNat r.maxUnlicensedVaFineCents),
    ("max_unlicensed_va_imprisonment_months", jNat r.maxUnlicensedVaImprisonmentMonths),
    ("min_record_retention_years", jNat r.minRecordRetentionYears),
    ("lean_theorems", jArr (cap615LeanTheorems.map jStr))
  ]

def evalCap615AmloCli
    (dateIso instStr custStr holdersCsv ctrlCntStr boVerifiedStr smoStr pepStr pepHighStr
      chanStr txKindStr txAmtStr isOccStr vaActStr retExtStr : String) :
    Except String String := do
  let dtVal ←
    match parseISO dateIso with
    | some d => .ok d
    | none => .error s!"Invalid YYYY-MM-DD assessment_date: {dateIso}"
  let inst ←
    match parseInstitutionType instStr with
    | some v => .ok v
    | none => .error s!"Unsupported institution_type: {instStr}"
  let cust ←
    match parseCustomerType custStr with
    | some v => .ok v
    | none => .error s!"Unsupported customer_type: {custStr}"
  let holders ← parseHoldersCsvCli holdersCsv
  let ctrlCnt ← parseNatCli "controlling_natural_person_count" ctrlCntStr
  let boVerified ← parseBool01Cli "beneficial_owners_verified" boVerifiedStr
  let smo ← parseBool01Cli "has_senior_managing_official_verified" smoStr
  let pep ←
    match parsePepCategory pepStr with
    | some v => .ok v
    | none => .error s!"Unsupported pep_category: {pepStr}"
  let pepHigh ← parseOptBool01Cli "pep_residual_risk_high" pepHighStr
  let chan ←
    match parseOnboardingChannel chanStr with
    | some v => .ok v
    | none => .error s!"Unsupported onboarding_channel: {chanStr}"
  let txKind ←
    match parseTransactionKind txKindStr with
    | some v => .ok v
    | none => .error s!"Unsupported transaction_kind: {txKindStr}"
  let txAmt ← parseNatCli "transaction_amount_cents" txAmtStr
  let isOcc ← parseBool01Cli "is_occasional_transaction" isOccStr
  let vaAct ←
    match parseVaServiceActivity vaActStr with
    | some v => .ok v
    | none => .error s!"Unsupported va_service_activity: {vaActStr}"
  let retExt ← parseNatCli "authority_written_retention_years" retExtStr
  let inp : Cap615Input := {
    assessmentDate := dtVal
    institutionType := inst
    customerType := cust
    equityHoldersBps := holders
    controllingNaturalPersonCount := ctrlCnt
    beneficialOwnersVerified := boVerified
    hasSeniorManagingOfficialVerified := smo
    pepCategory := pep
    pepResidualRiskHigh := pepHigh
    onboardingChannel := chan
    transactionKind := txKind
    transactionAmountCents := txAmt
    isOccasionalTransaction := isOcc
    vaServiceActivity := vaAct
    authorityWrittenRetentionYears := retExt
  }
  validateCap615Input inp
  .ok (renderCap615JsonReceipt (evalCap615Enacted inp))

private def runCap615Cli (args : List String) : IO UInt32 := do
  match args with
  | [dateIso, instStr, custStr, holdersCsv, ctrlCntStr, boVerifiedStr, smoStr, pepStr, pepHighStr,
     chanStr, txKindStr, txAmtStr, isOccStr, vaActStr, retExtStr] =>
    match evalCap615AmloCli dateIso instStr custStr holdersCsv ctrlCntStr boVerifiedStr smoStr pepStr pepHighStr chanStr txKindStr txAmtStr isOccStr vaActStr retExtStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap615-amlo <date> <inst> <cust> <holders_csv> <ctrl_cnt> <bo_verified> <smo> <pep> <pep_high> <chan> <tx_kind> <tx_amt> <is_occ> <va_act> <ret_ext>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap615-amlo", runCap615Cli)
]

end HKRules.Rules.Cap615.AmloCddGates
