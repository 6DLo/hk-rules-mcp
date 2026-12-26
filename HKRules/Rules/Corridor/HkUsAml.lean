/-
  HKRules.Rules.Corridor.HkUsAml
  Clean-room formalization of the cross-border Hong Kong + United States banking AML,
  CDD, CTA BOI, Travel Rule, and sanctions corridor (`hk_corridor_aml_sanctions_eval`):
  - Delegates the Hong Kong leg directly to `HKRules.Rules.Cap615.AmloCddGates.evalCap615Enacted`
  - US FinCEN `31 CFR 1010.230` (effective 2018-05-11): inclusive `>= 2,500` bps equity UBO
    plus 1 mandatory control person (vs. HK Cap. 615 strict `> 2,500` bps)
  - US OFAC `31 CFR 501.601` 10-year recordkeeping (effective 2025-03-12, vs. 5-year legacy
    and HK Cap. 615 5-year floor)
  - US FinCEN CTA BOI `31 CFR 1010.380` phased deadlines (2024-01-01 launch, 2025-03-21
    foreign-only IFR, 2025-03-26 FR effective date, 2026-08-14 final rule)
  - US OFAC 50% Rule (`>= 5,000` bps aggregate SDN ownership blocking with separate SDN
    control risk warning vs. HK Cap. 537 / 575 UN-only freeze)
  - US BSA Travel Rule (`31 CFR 1010.410(f)`, `>= US$3,000` on wire/VA transfers) reconciled
    with HK Cap. 615 transfer information rules
  - Honest Tier 1 step-down predicate for unproved regulatory preview overlays

  Pure Lean 4.36.0 using exact integer arithmetic only.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap615.AmloCddGates

namespace HKRules.Rules.Corridor.HkUsAml

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (addDays)
open HKRules.Rules.Cap615.AmloCddGates
  (Cap615Input Cap615Result CustomerType InstitutionType OnboardingChannel PepCategory
   TransactionKind VaServiceActivity bpsDenominator countQualifyingUboHolders
   evalCap615Enacted maxAuthorityRetentionYears maxEquityHolders maxSafeCents
   renderCap615JsonReceipt sumBps validateCap615Input)

/-! ## Statutory Constants -/

def ruleIdCorridor : String := "corridor.hk_us.aml_and_sanctions"

def usMinDate : YMD := { year := 2018, month := 5, day := 11 }
def effectiveMinDate : YMD := usMinDate

def usInclusiveUboBps : Nat := 2500
def usMandatoryControlPersons : Nat := 1

def ofacRetentionCutoffKey : Nat := 20250312
def ofacPreRetentionYears : Nat := 5
def ofacPostRetentionYears : Nat := 10

def ctaLaunchKey : Nat := 20240101
def ctaPre2024DeadlineIso : String := "2025-01-01"
def ctaIfrKey : Nat := 20250321
def ctaIfrEffKey : Nat := 20250326
def ctaIfrExistingDeadlineIso : String := "2025-04-25"
def ctaFinalKey : Nat := 20260814
def cta2024InitialDays : Nat := 90
def ctaStandardDays : Nat := 30

def ofac50PctBps : Nat := 5000
def hkUnFreezeBps : Nat := 5000
def usTravelRuleFloorUsdCents : Nat := 300_000

def sdnControlWarningText : String :=
  "OFAC 50% Rule applies by ownership only; SDN control below 50% triggers heightened " ++
  "designation/enforcement risk and requires legal/OFAC review."

/-! ## Exported Theorem List -/

def corridorLeanTheorems : List String := [
  "HKRules.Rules.Corridor.HkUsAml.corridor_ubo_2500bps_boundary_asymmetry",
  "HKRules.Rules.Corridor.HkUsAml.corridor_us_cdd_suppressed_without_nexus_or_individual",
  "HKRules.Rules.Corridor.HkUsAml.corridor_retention_reconciled_max_and_gap",
  "HKRules.Rules.Corridor.HkUsAml.corridor_ofac_retention_cutoff_20250312",
  "HKRules.Rules.Corridor.HkUsAml.corridor_cta_phase_and_exemption",
  "HKRules.Rules.Corridor.HkUsAml.corridor_cta_deadline_exact",
  "HKRules.Rules.Corridor.HkUsAml.corridor_ofac_50pct_and_hk_un_freeze_thresholds",
  "HKRules.Rules.Corridor.HkUsAml.corridor_travel_rule_reconciliation",
  "HKRules.Rules.Corridor.HkUsAml.corridor_hk_leg_delegation_exact",
  "HKRules.Rules.Corridor.HkUsAml.corridor_tier_stepdown_honesty"
]

/-! ## Domain Types & Helpers -/

inductive FormationJurisdiction where
  | hk
  | us
  | otherNonUs
  deriving Repr, DecidableEq

inductive SubmittedIdType where
  | passport
  | hkid
  | ssn
  | itin
  | otherGovId
  deriving Repr, DecidableEq

/-- Predicate for US FinCEN `31 CFR 1010.230` inclusive equity UBO (`>= 2,500` bps). -/
def isUsInclusiveUboBps (bps : Nat) : Bool :=
  decide (bps ≥ usInclusiveUboBps)

/-- Count equity holdings meeting the US FinCEN inclusive `>= 2,500` bps threshold. -/
def countUsInclusiveUbo : List Nat → Nat
  | [] => 0
  | b :: bs => (if isUsInclusiveUboBps b then 1 else 0) + countUsInclusiveUbo bs

/-- True iff transaction kind is eligible for US BSA Travel Rule (`wire_transfer` or `va_transfer`). -/
def isWireOrVaKind : TransactionKind → Bool
  | .wireTransfer => true
  | .vaTransfer => true
  | .accountRelationship | .standardOccasional => false

/-- Tier assignment for corridor overlays: Tier 3 iff both legs are enacted-only; else Tier 1. -/
def corridorTierForOverlays (hkEnacted usEnacted : Bool) : VerificationTier :=
  if hkEnacted && usEnacted then .tier3Lean4Proved else .tier1OfficialVectors

/-- US regime slug derived from `assessmentDate.toKey` for `enacted_only`. -/
def usRegimeSlug (dateKey : Nat) : String :=
  if dateKey ≥ ctaFinalKey then
    "us_ofac_10y_cta_foreign_only_final"
  else if dateKey ≥ ctaIfrKey then
    "us_ofac_10y_cta_foreign_only_ifr"
  else if dateKey ≥ ofacRetentionCutoffKey then
    "us_ofac_10y_pre_cta_ifr"
  else
    "us_ofac_5y_legacy"

structure CtaBoiResult where
  phase : String
  filingRequired : Bool
  deadlineDays : Nat
  deadlineDate : Option String
  requiresFormationDate : Bool
  reportableCount : Nat
  deriving Repr, DecidableEq

def evalCtaForeignOnly
    (phase : String)
    (formation : FormationJurisdiction)
    (usStateReg : Bool)
    (formationDate? : Option YMD)
    (nonUsUbos : List Nat) : CtaBoiResult :=
  if formation != .us && usStateReg then
    let repCnt := countUsInclusiveUbo nonUsUbos
    match formationDate? with
    | none =>
      { phase := phase, filingRequired := true, deadlineDays := ctaStandardDays,
        deadlineDate := none, requiresFormationDate := true, reportableCount := repCnt }
    | some fd =>
      if fd.toKey < ctaIfrEffKey then
        { phase := phase, filingRequired := true, deadlineDays := ctaStandardDays,
          deadlineDate := some ctaIfrExistingDeadlineIso, requiresFormationDate := false,
          reportableCount := repCnt }
      else
        { phase := phase, filingRequired := true, deadlineDays := ctaStandardDays,
          deadlineDate := some (addDays fd ctaStandardDays).toISO, requiresFormationDate := false,
          reportableCount := repCnt }
  else
    { phase := phase, filingRequired := false, deadlineDays := 0,
      deadlineDate := none, requiresFormationDate := false, reportableCount := 0 }

def evalCtaBoi
    (isIndividual : Bool)
    (assessDate : YMD)
    (formation : FormationJurisdiction)
    (usStateReg : Bool)
    (formationDate? : Option YMD)
    (nonUsUbos usPersonUbos : List Nat) : CtaBoiResult :=
  let key := assessDate.toKey
  if isIndividual || key < ctaLaunchKey then
    let phase := if key < ctaLaunchKey then "pre_cta_launch" else "individual_exempt"
    { phase := phase, filingRequired := false, deadlineDays := 0,
      deadlineDate := none, requiresFormationDate := false, reportableCount := 0 }
  else if key ≥ ctaFinalKey then
    evalCtaForeignOnly "foreign_only_final" formation usStateReg formationDate? nonUsUbos
  else if key ≥ ctaIfrKey then
    evalCtaForeignOnly "foreign_only_ifr" formation usStateReg formationDate? nonUsUbos
  else
    if formation == .us || usStateReg then
      let repCnt := countUsInclusiveUbo (nonUsUbos ++ usPersonUbos)
      match formationDate? with
      | none =>
        let days := if assessDate.year == 2024 then cta2024InitialDays else ctaStandardDays
        { phase := "pre_ifr_all_reporting_companies", filingRequired := true, deadlineDays := days,
          deadlineDate := none, requiresFormationDate := true, reportableCount := repCnt }
      | some fd =>
        if fd.toKey < ctaLaunchKey then
          { phase := "pre_ifr_all_reporting_companies", filingRequired := true, deadlineDays := 0,
            deadlineDate := some ctaPre2024DeadlineIso, requiresFormationDate := false,
            reportableCount := repCnt }
        else if fd.year == 2024 then
          { phase := "pre_ifr_all_reporting_companies", filingRequired := true,
            deadlineDays := cta2024InitialDays,
            deadlineDate := some (addDays fd cta2024InitialDays).toISO,
            requiresFormationDate := false, reportableCount := repCnt }
        else
          { phase := "pre_ifr_all_reporting_companies", filingRequired := true,
            deadlineDays := ctaStandardDays,
            deadlineDate := some (addDays fd ctaStandardDays).toISO,
            requiresFormationDate := false, reportableCount := repCnt }
    else
      { phase := "pre_ifr_all_reporting_companies", filingRequired := false, deadlineDays := 0,
        deadlineDate := none, requiresFormationDate := false, reportableCount := 0 }

structure UsCorridorInput where
  assessmentDate : YMD
  hasUsdClearingOrUsNexus : Bool
  entityFormationJurisdiction : FormationJurisdiction
  entityFormationOrRegistrationDate : Option YMD
  registeredToDoBusinessInUsState : Bool
  nonUsUboBps : List Nat
  usPersonUboBps : List Nat
  ofacNonUnSdnHoldingsBps : List Nat
  unGazettedHoldingsBps : List Nat
  ofacSdnControlsEntity : Bool
  blockOnSdnControlPolicy : Bool
  usdAmountCents : Nat
  deriving Repr, DecidableEq

structure CorridorInput where
  hk : Cap615Input
  us : UsCorridorInput
  deriving Repr, DecidableEq

structure CorridorResult where
  assessmentDate : YMD
  regimeApplied : String
  hkEquityUboCount : Nat
  usFincenEquityUboCount : Nat
  usFincenControlPersonCount : Nat
  deltaEquityUboCount : Int
  hkRetentionYears : Nat
  usOfacRetentionYears : Nat
  reconciledRetentionYears : Nat
  retentionGapYears : Nat
  cta : CtaBoiResult
  aggregateUnGazettedBps : Nat
  aggregateOfacSdnBps : Nat
  hkDomesticUnFreezeTriggered : Bool
  usOfacBlockedBy50pctRule : Bool
  usOfacSdnControlFlag : Bool
  usOfacSdnControlRiskWarning : Option String
  usdCorrespondentProhibited : Bool
  hkTransferInformationLevel : String
  hkTravelRuleTriggered : Bool
  usTravelRuleTriggered : Bool
  reconciledTravelRuleRequired : Bool
  usRepeatAccountBoCertRequired : Bool
  usSubmittedOwnerIdValid : Bool
  reconciledMaterialTriggerRefreshRequired : Bool
  hkReceipt : Cap615Result
  deriving Repr, DecidableEq

private def sortNats (xs : List Nat) : List Nat :=
  xs.mergeSort (fun a b => decide (a ≤ b))

private def validateBpsList (field : String) (xs : List Nat) : Except String Unit := do
  if xs.length > maxEquityHolders then
    throw s!"Field 'us.{field}' exceeds maxItems={maxEquityHolders}."
  for b in xs do
    if b > bpsDenominator then
      throw s!"Field 'us.{field}' entry must be in 0..{bpsDenominator}."
  if sumBps xs > bpsDenominator then
    throw s!"Sum of 'us.{field}' cannot exceed {bpsDenominator} bps."

def validateCorridorInput (inp : CorridorInput) : Except String Unit := do
  validateCap615Input inp.hk
  if inp.hk.assessmentDate != inp.us.assessmentDate then
    throw "Fields 'hk.assessment_date' and 'us.assessment_date' must be equal."
  if inp.us.assessmentDate.toKey < effectiveMinDate.toKey then
    throw s!"Field 'us.assessment_date' must be >= {effectiveMinDate.toISO}."
  match inp.us.entityFormationOrRegistrationDate with
  | some fd =>
    if fd.toKey > inp.us.assessmentDate.toKey then
      throw "Field 'us.entity_formation_or_registration_date' cannot be after 'us.assessment_date'."
  | none => pure ()
  validateBpsList "non_us_ubo_bps" inp.us.nonUsUboBps
  validateBpsList "us_person_ubo_bps" inp.us.usPersonUboBps
  if sumBps inp.us.nonUsUboBps + sumBps inp.us.usPersonUboBps > bpsDenominator then
    throw "Combined sum of 'us.non_us_ubo_bps' and 'us.us_person_ubo_bps' cannot exceed 10000 bps."
  match inp.hk.customerType with
  | .corporation =>
    if sortNats (inp.us.nonUsUboBps ++ inp.us.usPersonUboBps) != sortNats inp.hk.equityHoldersBps then
      throw "Multiset union of 'us.non_us_ubo_bps' and 'us.us_person_ubo_bps' must equal 'hk.equity_holders_bps'."
  | .individual =>
    if !inp.us.nonUsUboBps.isEmpty then
      throw "Field 'us.non_us_ubo_bps' must be empty when 'hk.customer_type' is 'individual'."
    if !inp.us.usPersonUboBps.isEmpty then
      throw "Field 'us.us_person_ubo_bps' must be empty when 'hk.customer_type' is 'individual'."
  | .trust => pure ()
  validateBpsList "ofac_non_un_sdn_holdings_bps" inp.us.ofacNonUnSdnHoldingsBps
  validateBpsList "un_gazetted_holdings_bps" inp.us.unGazettedHoldingsBps
  if sumBps inp.us.ofacNonUnSdnHoldingsBps + sumBps inp.us.unGazettedHoldingsBps > bpsDenominator then
    throw "Combined sum of 'us.ofac_non_un_sdn_holdings_bps' and 'us.un_gazetted_holdings_bps' cannot exceed 10000 bps."
  if inp.us.usdAmountCents > maxSafeCents then
    throw s!"Field 'us.usd_amount_cents' must be in 0..{maxSafeCents}."
  if inp.us.usdAmountCents > 0 && !isWireOrVaKind inp.hk.transactionKind then
    throw "Field 'us.usd_amount_cents' must be 0 unless 'hk.transaction_kind' is 'wire_transfer' or 'va_transfer'."
  if inp.hk.customerType == .individual then
    if !inp.us.ofacNonUnSdnHoldingsBps.isEmpty then
      throw "Field 'us.ofac_non_un_sdn_holdings_bps' must be empty when 'hk.customer_type' is 'individual'."
    if !inp.us.unGazettedHoldingsBps.isEmpty then
      throw "Field 'us.un_gazetted_holdings_bps' must be empty when 'hk.customer_type' is 'individual'."
    if inp.us.ofacSdnControlsEntity then
      throw "Field 'us.ofac_sdn_controls_entity' must be false when 'hk.customer_type' is 'individual'."

/-- Evaluate the enacted HK + US banking AML and sanctions corridor. -/
def evalCorridorEnacted (inp : CorridorInput) : CorridorResult :=
  let hkRes := evalCap615Enacted inp.hk
  let isIndividual := inp.hk.customerType == .individual
  let usCorpCddApplies := !isIndividual && inp.us.hasUsdClearingOrUsNexus
  let hkEqUbos := hkRes.uboEquityQualifyingCount
  let usEqUbos :=
    if usCorpCddApplies then countUsInclusiveUbo (inp.us.nonUsUboBps ++ inp.us.usPersonUboBps)
    else 0
  let usCtrlUbos := if usCorpCddApplies then usMandatoryControlPersons else 0
  let deltaEq : Int := Int.ofNat usEqUbos - Int.ofNat hkEqUbos
  let hkRetYears := hkRes.minRecordRetentionYears
  let usOfacRetYears :=
    if inp.us.hasUsdClearingOrUsNexus then
      if inp.us.assessmentDate.toKey ≥ ofacRetentionCutoffKey then ofacPostRetentionYears
      else ofacPreRetentionYears
    else 0
  let reconciledRetYears := if usOfacRetYears ≥ hkRetYears then usOfacRetYears else hkRetYears
  let retGapYears := reconciledRetYears - hkRetYears
  let cta := evalCtaBoi
    isIndividual
    inp.us.assessmentDate
    inp.us.entityFormationJurisdiction
    inp.us.registeredToDoBusinessInUsState
    inp.us.entityFormationOrRegistrationDate
    inp.us.nonUsUboBps
    inp.us.usPersonUboBps
  let aggUnBps := sumBps inp.us.unGazettedHoldingsBps
  let aggOfacBps := sumBps inp.us.ofacNonUnSdnHoldingsBps + aggUnBps
  let hkUnFreeze := decide (aggUnBps ≥ hkUnFreezeBps)
  let usOfacBlocked := decide (aggOfacBps ≥ ofac50PctBps)
  let sdnWarn := if inp.us.ofacSdnControlsEntity then some sdnControlWarningText else none
  let usdProhibited :=
    inp.us.hasUsdClearingOrUsNexus &&
    (usOfacBlocked || (inp.us.ofacSdnControlsEntity && inp.us.blockOnSdnControlPolicy))
  let hkTravel := hkRes.travelRuleTriggered
  let usTravel :=
    inp.us.hasUsdClearingOrUsNexus &&
    isWireOrVaKind inp.hk.transactionKind &&
    decide (inp.us.usdAmountCents ≥ usTravelRuleFloorUsdCents)
  let reconciledTravel := hkTravel || usTravel
  let usRegime := usRegimeSlug inp.us.assessmentDate.toKey
  {
    assessmentDate := inp.us.assessmentDate
    regimeApplied := s!"{hkRes.regimeApplied}|{usRegime}"
    hkEquityUboCount := hkEqUbos
    usFincenEquityUboCount := usEqUbos
    usFincenControlPersonCount := usCtrlUbos
    deltaEquityUboCount := deltaEq
    hkRetentionYears := hkRetYears
    usOfacRetentionYears := usOfacRetYears
    reconciledRetentionYears := reconciledRetYears
    retentionGapYears := retGapYears
    cta := cta
    aggregateUnGazettedBps := aggUnBps
    aggregateOfacSdnBps := aggOfacBps
    hkDomesticUnFreezeTriggered := hkUnFreeze
    usOfacBlockedBy50pctRule := usOfacBlocked
    usOfacSdnControlFlag := inp.us.ofacSdnControlsEntity
    usOfacSdnControlRiskWarning := sdnWarn
    usdCorrespondentProhibited := usdProhibited
    hkTransferInformationLevel := hkRes.transferInformationLevel.toSlug
    hkTravelRuleTriggered := hkTravel
    usTravelRuleTriggered := usTravel
    reconciledTravelRuleRequired := reconciledTravel
    usRepeatAccountBoCertRequired := usCorpCddApplies
    usSubmittedOwnerIdValid := true
    reconciledMaterialTriggerRefreshRequired := usCorpCddApplies
    hkReceipt := hkRes
  }

/-! ## Constructive Kernel Theorems -/

/-- Exact 2,500 bps boundary asymmetry between US FinCEN (`>= 2,500` bps inclusive) and HK
    Cap. 615 (`> 2,500` bps strict): on any 4-way `[2500, 2500, 2500, 2500]` corporate split with
    US nexus, HK counts `0` equity UBOs while US counts `4` plus `1` mandatory control person
    (`delta = 4`). -/
theorem corridor_ubo_2500bps_boundary_asymmetry
    (inp : CorridorInput)
    (bps : Nat)
    (hCorp : inp.hk.customerType = .corporation)
    (hNexus : inp.us.hasUsdClearingOrUsNexus = true)
    (hHkEq : inp.hk.equityHoldersBps = [2500, 2500, 2500, 2500])
    (hUsEq : inp.us.nonUsUboBps ++ inp.us.usPersonUboBps = [2500, 2500, 2500, 2500]) :
    (isUsInclusiveUboBps bps = true ↔ bps ≥ 2500) ∧
      (evalCorridorEnacted inp).hkEquityUboCount = 0 ∧
      (evalCorridorEnacted inp).usFincenEquityUboCount = 4 ∧
      (evalCorridorEnacted inp).usFincenControlPersonCount = 1 ∧
      (evalCorridorEnacted inp).deltaEquityUboCount = 4 := by
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · simp [isUsInclusiveUboBps, usInclusiveUboBps]
  · simp [evalCorridorEnacted, evalCap615Enacted, hCorp, hHkEq, countQualifyingUboHolders,
      HKRules.Rules.Cap615.AmloCddGates.isQualifyingUboHoldingBps,
      HKRules.Rules.Cap615.AmloCddGates.uboStrictGtThresholdBps]
  · simp [evalCorridorEnacted, hCorp, hNexus, hUsEq, countUsInclusiveUbo,
      isUsInclusiveUboBps, usInclusiveUboBps]
  · simp [evalCorridorEnacted, hCorp, hNexus, usMandatoryControlPersons]
  · simp [evalCorridorEnacted, evalCap615Enacted, hCorp, hNexus, hHkEq, hUsEq,
      countQualifyingUboHolders, HKRules.Rules.Cap615.AmloCddGates.isQualifyingUboHoldingBps,
      HKRules.Rules.Cap615.AmloCddGates.uboStrictGtThresholdBps,
      countUsInclusiveUbo, isUsInclusiveUboBps, usInclusiveUboBps]

/-- Without US nexus or for an individual customer, US corporate CDD obligations (equity UBOs,
    control person, repeat BO certification, and material-trigger refresh) are all suppressed. -/
theorem corridor_us_cdd_suppressed_without_nexus_or_individual
    (inp : CorridorInput)
    (hSup : inp.hk.customerType = .individual ∨ inp.us.hasUsdClearingOrUsNexus = false) :
    let r := evalCorridorEnacted inp
    r.usFincenEquityUboCount = 0 ∧
      r.usFincenControlPersonCount = 0 ∧
      r.usRepeatAccountBoCertRequired = false ∧
      r.reconciledMaterialTriggerRefreshRequired = false := by
  rcases hSup with hInd | hNoNexus
  · simp [evalCorridorEnacted, hInd]
  · simp [evalCorridorEnacted, hNoNexus]

/-- Reconciled record retention is the exact maximum of the HK and US legs, and the retention
    gap is the exact non-negative excess over the HK floor. -/
theorem corridor_retention_reconciled_max_and_gap (inp : CorridorInput) :
    let r := evalCorridorEnacted inp
    r.reconciledRetentionYears = max r.hkRetentionYears r.usOfacRetentionYears ∧
      r.retentionGapYears = r.reconciledRetentionYears - r.hkRetentionYears ∧
      r.hkRetentionYears ≤ r.reconciledRetentionYears ∧
      r.usOfacRetentionYears ≤ r.reconciledRetentionYears := by
  unfold evalCorridorEnacted
  dsimp only
  generalize (evalCap615Enacted inp.hk).minRecordRetentionYears = hk
  generalize (if inp.us.hasUsdClearingOrUsNexus = true then
      if inp.us.assessmentDate.toKey ≥ ofacRetentionCutoffKey then ofacPostRetentionYears
      else ofacPreRetentionYears else 0) = us
  by_cases hGe : us ≥ hk
  · refine ⟨?_, rfl, ?_, ?_⟩
    · simp only [hGe, ↓reduceIte]; exact (Nat.max_eq_right hGe).symm
    · simp only [hGe, ↓reduceIte]
    · simp only [hGe, ↓reduceIte]; exact Nat.le_refl _
  · have hLe : us ≤ hk := Nat.le_of_not_ge hGe
    refine ⟨?_, rfl, ?_, ?_⟩
    · simp only [hGe, ↓reduceIte]; exact (Nat.max_eq_left hLe).symm
    · simp only [hGe, ↓reduceIte]; exact Nat.le_refl _
    · simp only [hGe, ↓reduceIte]; exact hLe

/-- US OFAC `31 CFR 501.601` retention is `0` without US nexus, `5` years before `2025-03-12`,
    and `10` years on or after `2025-03-12`. -/
theorem corridor_ofac_retention_cutoff_20250312 (inp : CorridorInput) :
    let r := evalCorridorEnacted inp
    (inp.us.hasUsdClearingOrUsNexus = false → r.usOfacRetentionYears = 0) ∧
      (inp.us.hasUsdClearingOrUsNexus = true → inp.us.assessmentDate.toKey < 20250312 →
        r.usOfacRetentionYears = 5) ∧
      (inp.us.hasUsdClearingOrUsNexus = true → inp.us.assessmentDate.toKey ≥ 20250312 →
        r.usOfacRetentionYears = 10) := by
  refine ⟨?_, ?_, ?_⟩
  · intro hNo; simp [evalCorridorEnacted, hNo]
  · intro hYes hPre
    have hNot : ¬ (inp.us.assessmentDate.toKey ≥ ofacRetentionCutoffKey) := by
      unfold ofacRetentionCutoffKey; omega
    simp [evalCorridorEnacted, hYes, hNot, ofacPreRetentionYears]
  · intro hYes hPost
    have hGe : inp.us.assessmentDate.toKey ≥ ofacRetentionCutoffKey := hPost
    simp [evalCorridorEnacted, hYes, hGe, ofacPostRetentionYears]

/-- CTA BOI exemption and foreign-only scoping: individuals and dates before `2024-01-01` are
    exempt; from `2025-03-21` onward US-formed entities are exempt and foreign US-registered
    entities report only non-US-person equity holders meeting `>= 2,500` bps. -/
theorem corridor_cta_phase_and_exemption (inp : CorridorInput) :
    let c := (evalCorridorEnacted inp).cta
    ((inp.hk.customerType = .individual ∨ inp.us.assessmentDate.toKey < 20240101) →
      c.filingRequired = false ∧ c.deadlineDays = 0 ∧ c.reportableCount = 0 ∧
        c.deadlineDate = none ∧ c.requiresFormationDate = false) ∧
    (inp.us.assessmentDate.toKey ≥ 20250321 →
      inp.us.entityFormationJurisdiction = .us →
      c.filingRequired = false ∧ c.reportableCount = 0) ∧
    (inp.hk.customerType ≠ .individual →
      inp.us.assessmentDate.toKey ≥ 20250321 →
      inp.us.entityFormationJurisdiction ≠ .us →
      inp.us.registeredToDoBusinessInUsState = true →
      c.filingRequired = true ∧
        c.reportableCount = countUsInclusiveUbo inp.us.nonUsUboBps) := by
  refine ⟨?_, ?_, ?_⟩
  · intro hEx
    rcases hEx with hInd | hPre
    · simp [evalCorridorEnacted, evalCtaBoi, hInd]
    · have hLt : inp.us.assessmentDate.toKey < ctaLaunchKey := hPre
      simp [evalCorridorEnacted, evalCtaBoi, hLt]
  · intro hIfr hUs
    have hNotPre : ¬ inp.us.assessmentDate.toKey < ctaLaunchKey := by
      unfold ctaLaunchKey; omega
    unfold evalCorridorEnacted evalCtaBoi
    dsimp only
    by_cases hInd : inp.hk.customerType == .individual
    · simp [hInd]
    · simp only [hInd, hNotPre, decide_false, Bool.or_self,
        Bool.false_eq_true, ↓reduceIte]
      by_cases hFin : inp.us.assessmentDate.toKey ≥ ctaFinalKey
      · simp [hFin, evalCtaForeignOnly, hUs]
      · have hIfr' : inp.us.assessmentDate.toKey ≥ ctaIfrKey := hIfr
        simp [hFin, hIfr', evalCtaForeignOnly, hUs]
  · intro hNotInd hIfr hNotUs hReg
    have hIndF : (inp.hk.customerType == .individual) = false := beq_false_of_ne hNotInd
    have hNotPre : ¬ inp.us.assessmentDate.toKey < ctaLaunchKey := by
      unfold ctaLaunchKey; omega
    have hNotUsB : (inp.us.entityFormationJurisdiction != .us) = true := by
      cases hF : inp.us.entityFormationJurisdiction <;> simp_all
    unfold evalCorridorEnacted evalCtaBoi
    dsimp only
    simp only [hIndF, hNotPre, decide_false, Bool.or_self, Bool.false_eq_true, ↓reduceIte]
    by_cases hFin : inp.us.assessmentDate.toKey ≥ ctaFinalKey
    · cases inp.us.entityFormationOrRegistrationDate with
      | none => simp [hFin, evalCtaForeignOnly, hNotUsB, hReg]
      | some fd =>
        by_cases hEff : fd.toKey < ctaIfrEffKey <;>
          simp [hFin, evalCtaForeignOnly, hNotUsB, hReg, hEff]
    · have hIfr' : inp.us.assessmentDate.toKey ≥ ctaIfrKey := hIfr
      cases inp.us.entityFormationOrRegistrationDate with
      | none => simp [hFin, hIfr', evalCtaForeignOnly, hNotUsB, hReg]
      | some fd =>
        by_cases hEff : fd.toKey < ctaIfrEffKey <;>
          simp [hFin, hIfr', evalCtaForeignOnly, hNotUsB, hReg, hEff]

/-- Exact CTA BOI initial filing deadlines when a formation/registration date (`some fd`) is
    supplied: foreign-only IFR/final entities registered before `2025-03-26` get `2025-04-25`,
    and those registered on/after `2025-03-26` get `formation_date + 30 days`. Pre-IFR entities
    formed before `2024-01-01` get `2025-01-01`; formed in 2024 get `+90 days`; later get `+30 days`.
    (Missing formation dates are not covered by this theorem.) -/
theorem corridor_cta_deadline_exact
    (isIndividual : Bool) (assessDate : YMD) (formation : FormationJurisdiction)
    (usStateReg : Bool) (fd : YMD) (nonUsUbos usPersonUbos : List Nat)
    (hNotInd : isIndividual = false) :
    (assessDate.toKey ≥ 20250321 → formation ≠ .us → usStateReg = true →
      let c := evalCtaBoi isIndividual assessDate formation usStateReg (some fd) nonUsUbos usPersonUbos
      c.deadlineDays = 30 ∧ c.requiresFormationDate = false ∧
        c.deadlineDate = some (if fd.toKey < 20250326 then "2025-04-25" else (addDays fd 30).toISO)) ∧
    (assessDate.toKey ≥ 20240101 → assessDate.toKey < 20250321 →
      (formation = .us ∨ usStateReg = true) →
      let c := evalCtaBoi isIndividual assessDate formation usStateReg (some fd) nonUsUbos usPersonUbos
      c.requiresFormationDate = false ∧
        if fd.toKey < 20240101 then
          c.deadlineDays = 0 ∧ c.deadlineDate = some "2025-01-01"
        else if fd.year = 2024 then
          c.deadlineDays = 90 ∧ c.deadlineDate = some (addDays fd 90).toISO
        else
          c.deadlineDays = 30 ∧ c.deadlineDate = some (addDays fd 30).toISO) := by
  refine ⟨?_, ?_⟩
  · intro hIfr hNotUs hReg
    have hNotPre : ¬ assessDate.toKey < ctaLaunchKey := by unfold ctaLaunchKey; omega
    have hNotUsB : (formation != .us) = true := by cases formation <;> simp_all
    unfold evalCtaBoi
    simp only [hNotInd, hNotPre, decide_false, Bool.or_self, Bool.false_eq_true, ↓reduceIte]
    by_cases hFin : assessDate.toKey ≥ ctaFinalKey
    · simp only [hFin, ↓reduceIte, evalCtaForeignOnly, hNotUsB, hReg, Bool.and_self]
      by_cases hEff : fd.toKey < ctaIfrEffKey
      · have hEff' : fd.toKey < 20250326 := hEff
        simp [hEff, hEff', ctaStandardDays, ctaIfrExistingDeadlineIso]
      · have hEff' : ¬ fd.toKey < 20250326 := hEff
        simp [hEff, hEff', ctaStandardDays]
    · have hIfr' : assessDate.toKey ≥ ctaIfrKey := hIfr
      simp only [hFin, ↓reduceIte, hIfr', evalCtaForeignOnly, hNotUsB, hReg, Bool.and_self]
      by_cases hEff : fd.toKey < ctaIfrEffKey
      · have hEff' : fd.toKey < 20250326 := hEff
        simp [hEff, hEff', ctaStandardDays, ctaIfrExistingDeadlineIso]
      · have hEff' : ¬ fd.toKey < 20250326 := hEff
        simp [hEff, hEff', ctaStandardDays]
  · intro hLaunch hPreIfr hScope
    have hNotPre : ¬ assessDate.toKey < ctaLaunchKey := by unfold ctaLaunchKey; omega
    have hNotFin : ¬ assessDate.toKey ≥ ctaFinalKey := by unfold ctaFinalKey; omega
    have hNotIfr : ¬ assessDate.toKey ≥ ctaIfrKey := by unfold ctaIfrKey; omega
    have hScopeB : (formation == .us || usStateReg) = true := by
      rcases hScope with hF | hR
      · simp [hF]
      · simp [hR]
    unfold evalCtaBoi
    simp only [hNotInd, hNotPre, decide_false, Bool.or_self, Bool.false_eq_true, ↓reduceIte,
      hNotFin, hNotIfr, hScopeB]
    by_cases hPre24 : fd.toKey < ctaLaunchKey
    · have hPre24' : fd.toKey < 20240101 := hPre24
      simp [hPre24, hPre24', ctaPre2024DeadlineIso]
    · have hPre24' : ¬ fd.toKey < 20240101 := hPre24
      by_cases hY24 : fd.year = 2024
      · simp [hPre24, hPre24', hY24, cta2024InitialDays]
      · simp [hPre24, hPre24', hY24, ctaStandardDays]

/-- OFAC 50% Rule vs. HK UN-only freeze: aggregate OFAC SDN bps includes UN-gazetted bps,
    so every HK UN freeze (`>= 5,000` bps) implies OFAC 50% ownership blocking; USD clearing
    is prohibited iff US nexus holds and either 50% ownership blocking or control-policy blocking
    applies. -/
theorem corridor_ofac_50pct_and_hk_un_freeze_thresholds (inp : CorridorInput) :
    let r := evalCorridorEnacted inp
    r.aggregateOfacSdnBps = sumBps inp.us.ofacNonUnSdnHoldingsBps + r.aggregateUnGazettedBps ∧
      (r.hkDomesticUnFreezeTriggered = true ↔ r.aggregateUnGazettedBps ≥ 5000) ∧
      (r.usOfacBlockedBy50pctRule = true ↔ r.aggregateOfacSdnBps ≥ 5000) ∧
      (r.hkDomesticUnFreezeTriggered = true → r.usOfacBlockedBy50pctRule = true) ∧
      (r.usdCorrespondentProhibited = true ↔
        inp.us.hasUsdClearingOrUsNexus = true ∧
          (r.usOfacBlockedBy50pctRule = true ∨
            (inp.us.ofacSdnControlsEntity = true ∧ inp.us.blockOnSdnControlPolicy = true))) := by
  refine ⟨rfl, ?_, ?_, ?_, ?_⟩
  · simp [evalCorridorEnacted, hkUnFreezeBps]
  · simp [evalCorridorEnacted, ofac50PctBps]
  · intro hHk
    simp [evalCorridorEnacted, hkUnFreezeBps, ofac50PctBps] at hHk ⊢
    omega
  · simp [evalCorridorEnacted, Bool.and_eq_true, Bool.or_eq_true]

/-- Travel Rule reconciliation: US Travel Rule requires US nexus, a wire or VA transfer, and
    `>= 300,000` USD cents (`US$3,000`); reconciled Travel Rule is the logical OR of both legs,
    and `hkTransferInformationLevel` matches the delegated Cap. 615 receipt. -/
theorem corridor_travel_rule_reconciliation (inp : CorridorInput) :
    let r := evalCorridorEnacted inp
    (r.usTravelRuleTriggered = true ↔
      inp.us.hasUsdClearingOrUsNexus = true ∧
        isWireOrVaKind inp.hk.transactionKind = true ∧
        inp.us.usdAmountCents ≥ 300_000) ∧
    (r.reconciledTravelRuleRequired = true ↔
      r.hkTravelRuleTriggered = true ∨ r.usTravelRuleTriggered = true) ∧
    r.hkTransferInformationLevel = (evalCap615Enacted inp.hk).transferInformationLevel.toSlug := by
  refine ⟨?_, ?_, rfl⟩
  · simp [evalCorridorEnacted, usTravelRuleFloorUsdCents, Bool.and_eq_true, and_assoc]
  · simp [evalCorridorEnacted, Bool.or_eq_true]

/-- Exact delegation of the HK leg to `evalCap615Enacted`. -/
theorem corridor_hk_leg_delegation_exact (inp : CorridorInput) :
    let r := evalCorridorEnacted inp
    let hk := evalCap615Enacted inp.hk
    r.hkReceipt = hk ∧
      r.hkEquityUboCount = hk.uboEquityQualifyingCount ∧
      r.hkRetentionYears = hk.minRecordRetentionYears ∧
      r.hkTransferInformationLevel = hk.transferInformationLevel.toSlug ∧
      r.hkTravelRuleTriggered = hk.travelRuleTriggered := by
  simp [evalCorridorEnacted]

/-- Honest tier step-down for corridor overlays: Tier 3 iff both legs are enacted-only,
    otherwise Tier 1. -/
theorem corridor_tier_stepdown_honesty (hkEnacted usEnacted : Bool) :
    (corridorTierForOverlays hkEnacted usEnacted = .tier3Lean4Proved ↔
      hkEnacted = true ∧ usEnacted = true) ∧
    (corridorTierForOverlays hkEnacted usEnacted = .tier1OfficialVectors ↔
      hkEnacted = false ∨ usEnacted = false) := by
  cases hkEnacted <;> cases usEnacted <;> simp [corridorTierForOverlays]

/-! ## Strict CLI Input Parsers -/

private def jNull : String := "null"

private def jInt (i : Int) : String :=
  toString i

private def jOpt (f : α → String) : Option α → String
  | some v => f v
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

private def parseIsoStrict (field s : String) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then
      .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else .ok d

private def parseOptIsoStrict (field s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none
  else do
    let d ← parseIsoStrict field s
    .ok (some d)

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseOptBoolStrict (field s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none
  else do
    let b ← parseBoolStrict field s
    .ok (some b)

private def parseBpsCsvStrict (field s : String) : Except String (List Nat) := do
  if s == "-" then return []
  if s.isEmpty then throw s!"Invalid BPS CSV for {field}."
  (s.splitOn ",").mapM (fun tok => parseNatBounded field tok 0 bpsDenominator)

private def parseInstitutionTypeStrict : String → Except String InstitutionType
  | "hkma_ai" => .ok .hkmaAi
  | "sfc_lc" => .ok .sfcLc
  | "sfc_vatp" => .ok .sfcVatp
  | "customs_mso" => .ok .customsMso
  | "cr_tcsp" => .ok .crTcsp
  | "hkma_svf" => .ok .hkmaSvf
  | "unlicensed_entity" => .ok .unlicensedEntity
  | s => .error s!"Unsupported institution_type: {s}"

private def parseCustomerTypeStrict : String → Except String CustomerType
  | "individual" => .ok .individual
  | "corporation" => .ok .corporation
  | "trust" => .ok .trust
  | s => .error s!"Unsupported customer_type: {s}"

private def parsePepCategoryStrict : String → Except String PepCategory
  | "none" => .ok .none
  | "non_hk_pep" => .ok .nonHkPep
  | "former_non_hk_pep" => .ok .formerNonHkPep
  | "hk_domestic_pep" => .ok .hkDomesticPep
  | "intl_org_pep" => .ok .intlOrgPep
  | "former_hk_or_intl_pep" => .ok .formerHkOrIntlPep
  | s => .error s!"Unsupported pep_category: {s}"

private def parseOnboardingChannelStrict : String → Except String OnboardingChannel
  | "in_person" => .ok .inPerson
  | "remote_recognized_digital_id" => .ok .remoteRecognizedDigitalId
  | "remote_unrecognized_id" => .ok .remoteUnrecognizedId
  | s => .error s!"Unsupported onboarding_channel: {s}"

private def parseTransactionKindStrict : String → Except String TransactionKind
  | "account_relationship" => .ok .accountRelationship
  | "standard_occasional" => .ok .standardOccasional
  | "wire_transfer" => .ok .wireTransfer
  | "va_transfer" => .ok .vaTransfer
  | s => .error s!"Unsupported transaction_kind: {s}"

private def parseVaServiceActivityStrict : String → Except String VaServiceActivity
  | "none" => .ok .none
  | "vatp_exchange" => .ok .vatpExchange
  | "va_dealing_otc" => .ok .vaDealingOtc
  | "va_custody" => .ok .vaCustody
  | "va_advisory" => .ok .vaAdvisory
  | "va_management" => .ok .vaManagement
  | s => .error s!"Unsupported va_service_activity: {s}"

private def parseFormationStrict : String → Except String FormationJurisdiction
  | "HK" => .ok .hk
  | "US" => .ok .us
  | "OTHER_NON_US" => .ok .otherNonUs
  | s => .error s!"Unsupported entity_formation_jurisdiction: {s}"

private def parseSubmittedIdStrict : String → Except String SubmittedIdType
  | "passport" => .ok .passport
  | "hkid" => .ok .hkid
  | "ssn" => .ok .ssn
  | "itin" => .ok .itin
  | "other_gov_id" => .ok .otherGovId
  | s => .error s!"Unsupported submitted_id_type: {s}"

private def requireEnactedOverlay (field s : String) : Except String Unit :=
  if s == "enacted_only" then .ok ()
  else .error s!"Overlay '{s}' for {field} is outside the Tier 3 Lean 4 enacted scope."

/-! ## JSON Encoding -/

def renderCorridorJsonReceipt (r : CorridorResult) (hkEnacted usEnacted : Bool := true) : String :=
  let tier := corridorTierForOverlays hkEnacted usEnacted
  let thms := if tier == .tier3Lean4Proved then corridorLeanTheorems else []
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleIdCorridor),
    ("verification_tier", jStr tier.toSlug),
    ("lean_theorems", jArr (thms.map jStr)),
    ("assessment_date", jStr r.assessmentDate.toISO),
    ("regime_applied", jStr r.regimeApplied),
    ("hk_equity_ubo_count", jNat r.hkEquityUboCount),
    ("us_fincen_equity_ubo_count", jNat r.usFincenEquityUboCount),
    ("us_fincen_control_person_count", jNat r.usFincenControlPersonCount),
    ("delta_equity_ubo_count", jInt r.deltaEquityUboCount),
    ("hk_retention_years", jNat r.hkRetentionYears),
    ("us_ofac_retention_years", jNat r.usOfacRetentionYears),
    ("reconciled_retention_years", jNat r.reconciledRetentionYears),
    ("retention_gap_years", jNat r.retentionGapYears),
    ("us_cta_boi_regime", jStr r.cta.phase),
    ("us_cta_boi_filing_required", jBool r.cta.filingRequired),
    ("us_cta_boi_deadline_days", jNat r.cta.deadlineDays),
    ("us_cta_boi_deadline_date", jOpt jStr r.cta.deadlineDate),
    ("us_cta_deadline_requires_formation_date", jBool r.cta.requiresFormationDate),
    ("us_cta_reportable_beneficial_owner_count", jNat r.cta.reportableCount),
    ("aggregate_un_gazetted_bps", jNat r.aggregateUnGazettedBps),
    ("aggregate_ofac_sdn_bps", jNat r.aggregateOfacSdnBps),
    ("hk_domestic_un_freeze_triggered", jBool r.hkDomesticUnFreezeTriggered),
    ("us_ofac_blocked_by_50pct_rule", jBool r.usOfacBlockedBy50pctRule),
    ("us_ofac_sdn_control_flag", jBool r.usOfacSdnControlFlag),
    ("us_ofac_sdn_control_risk_warning", jOpt jStr r.usOfacSdnControlRiskWarning),
    ("usd_correspondent_prohibited", jBool r.usdCorrespondentProhibited),
    ("hk_transfer_information_level", jStr r.hkTransferInformationLevel),
    ("hk_travel_rule_triggered", jBool r.hkTravelRuleTriggered),
    ("us_travel_rule_triggered", jBool r.usTravelRuleTriggered),
    ("reconciled_travel_rule_required", jBool r.reconciledTravelRuleRequired),
    ("us_repeat_account_bo_cert_required", jBool r.usRepeatAccountBoCertRequired),
    ("us_submitted_owner_id_valid", jBool r.usSubmittedOwnerIdValid),
    ("reconciled_material_trigger_refresh_required", jBool r.reconciledMaterialTriggerRefreshRequired),
    ("hk_domestic_receipt", renderCap615JsonReceipt r.hkReceipt)
  ]

/-! ## CLI Dispatch -/

def evalCorridorCli : List String → Except String String
  | [hkDateStr, hkOverlayStr, instStr, custStr, hkEqStr, ctrlCntStr, boVerStr, smoStr,
     pepStr, pepHighStr, chanStr, txKindStr, txAmtStr, isOccStr, vaActStr, retExtStr,
     usDateStr, usOverlayStr, hasNexusStr, formationStr, formDateStr, usStateRegStr,
     nonUsUboStr, usPersonUboStr, ofacNonUnStr, unGazStr, sdnCtrlStr, blockPolicyStr,
     usdAmtStr, idTypeStr, repeatSubStr] => do
    let hkDate ← parseIsoStrict "hk.assessment_date" hkDateStr
    requireEnactedOverlay "hk.regulatory_overlay" hkOverlayStr
    let inst ← parseInstitutionTypeStrict instStr
    let cust ← parseCustomerTypeStrict custStr
    let hkEq ← parseBpsCsvStrict "hk.equity_holders_bps" hkEqStr
    let ctrlCnt ← parseNatBounded "hk.controlling_natural_person_count" ctrlCntStr 0 maxEquityHolders
    let boVer ← parseBoolStrict "hk.beneficial_owners_verified" boVerStr
    let smo ← parseBoolStrict "hk.has_senior_managing_official_verified" smoStr
    let pep ← parsePepCategoryStrict pepStr
    let pepHigh ← parseOptBoolStrict "hk.pep_residual_risk_high" pepHighStr
    let chan ← parseOnboardingChannelStrict chanStr
    let txKind ← parseTransactionKindStrict txKindStr
    let txAmt ← parseNatBounded "hk.transaction_amount_cents" txAmtStr 0 maxSafeCents
    let isOccOpt ← parseOptBoolStrict "hk.is_occasional_transaction" isOccStr
    let isOcc := isOccOpt.getD (txKind == .standardOccasional)
    let vaAct ← parseVaServiceActivityStrict vaActStr
    let retExt ← parseNatBounded "hk.authority_written_retention_years" retExtStr 0 maxAuthorityRetentionYears
    let usDate ← parseIsoStrict "us.assessment_date" usDateStr
    requireEnactedOverlay "us.us_regulatory_overlay" usOverlayStr
    let hasNexus ← parseBoolStrict "us.has_usd_clearing_or_us_nexus" hasNexusStr
    let formation ← parseFormationStrict formationStr
    let formDate? ← parseOptIsoStrict "us.entity_formation_or_registration_date" formDateStr
    let usStateReg ← parseBoolStrict "us.registered_to_do_business_in_us_state" usStateRegStr
    let nonUsUbo ← parseBpsCsvStrict "us.non_us_ubo_bps" nonUsUboStr
    let usPersonUbo ← parseBpsCsvStrict "us.us_person_ubo_bps" usPersonUboStr
    let ofacNonUn ← parseBpsCsvStrict "us.ofac_non_un_sdn_holdings_bps" ofacNonUnStr
    let unGaz ← parseBpsCsvStrict "us.un_gazetted_holdings_bps" unGazStr
    let sdnCtrl ← parseBoolStrict "us.ofac_sdn_controls_entity" sdnCtrlStr
    let blockPolicy ← parseBoolStrict "us.block_on_sdn_control_policy" blockPolicyStr
    let usdAmt ← parseNatBounded "us.usd_amount_cents" usdAmtStr 0 maxSafeCents
    let _ ← parseSubmittedIdStrict idTypeStr
    let _ ← parseBoolStrict "us.is_repeat_subaccount_opening" repeatSubStr
    let inp : CorridorInput := {
      hk := {
        assessmentDate := hkDate
        institutionType := inst
        customerType := cust
        equityHoldersBps := hkEq
        controllingNaturalPersonCount := ctrlCnt
        beneficialOwnersVerified := boVer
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
      us := {
        assessmentDate := usDate
        hasUsdClearingOrUsNexus := hasNexus
        entityFormationJurisdiction := formation
        entityFormationOrRegistrationDate := formDate?
        registeredToDoBusinessInUsState := usStateReg
        nonUsUboBps := nonUsUbo
        usPersonUboBps := usPersonUbo
        ofacNonUnSdnHoldingsBps := ofacNonUn
        unGazettedHoldingsBps := unGaz
        ofacSdnControlsEntity := sdnCtrl
        blockOnSdnControlPolicy := blockPolicy
        usdAmountCents := usdAmt
      }
    }
    validateCorridorInput inp
    .ok (renderCorridorJsonReceipt (evalCorridorEnacted inp) true true)
  | _ =>
    .error "Usage: hk-rules corridor-hk-us-aml <16 hk args> <15 us args>"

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
  ("corridor-hk-us-aml", runCorridorCli)
]

end HKRules.Rules.Corridor.HkUsAml
