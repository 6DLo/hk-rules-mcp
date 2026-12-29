/-
  HKRules.Rules.SFC.LicensingCptRo
  Clean-room formalization of Securities and Futures Ordinance (Cap. 571)
  Part V (ss. 114-126) regulated activity licensing gates (Types 1-13, incl.
  Type 13 depositary effective 2024-10-02 and uncommenced Types 11-12),
  Responsible Officer requirements (>=2 ROs, >=1 ED, zero unapproved EDs,
  >=1 HK-resident RO policy), s. 194(2)/s. 196(2) pecuniary penalty ceiling
  max(HK$10M, 3x profit gained or loss avoided), and non-statutory SFC CPT
  hours (pre-2022 5h/competence-group excl. Type 7 vs post-2022 eff. 2022-01-01:
  10h LR / 12h RO).

  Every exported theorem is universally quantified over `evalCore` (or its
  exact helper definitions), the function called by `hk-rules cap571-licensing-cpt-ro`.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.SFC.LicensingCptRo

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory & Guideline Constants -/

def ruleId : String := "sfo.cap571.part_v_licensing_cpt_ro"

def partVBaseCutoff : YMD := { year := 2003, month := 4, day := 1 }
def type10Cutoff : YMD := { year := 2011, month := 6, day := 1 }
def cpt2022Cutoff : YMD := { year := 2022, month := 1, day := 1 }
def type13Cutoff : YMD := { year := 2024, month := 10, day := 2 }

def minRaType : Nat := 1
def maxRaType : Nat := 13
def maxRaCount : Nat := 13
def maxRoCount : Nat := 500
def maxAmountCents : Nat := 100000000000000
def maxCptHoursTenths : Nat := 10000
def pre2022ExcludedRaType : Nat := 7

def minRosPerRa : Nat := 2
def minEdRosPerRa : Nat := 1
def minHkResidentRosPerRa : Nat := 1

def s194FixedCeilingCents : Nat := 1000000000
def s194Multiplier : Nat := 3

def cptLrTotalTenths : Nat := 100
def cptRoTotalTenths : Nat := 120
def cptMinDirectTenths : Nat := 50
def cptMinEthicsOrCompTenths : Nat := 20
def cptRoAdditionalRegCompTenths : Nat := 20
def cptNewJoinerEthicsTenths : Nat := 20
def cptPre2022PerGroupTenths : Nat := 50

def cptGroupWarningText : String :=
  "Pre-2022 CPT applied per competence group (excluding Type 7), not per RA; " ++
  "pass cpt_competence_group_count explicitly for Tier 3 exactness."

/-! ## Types -/

inductive EntityType where
  | licensedCorporation
  | registeredInstitution
  deriving Repr, DecidableEq

def EntityType.toSlug : EntityType → String
  | .licensedCorporation => "licensed_corporation"
  | .registeredInstitution => "registered_institution"

def parseEntityType : String → Option EntityType
  | "licensed_corporation" => some .licensedCorporation
  | "registered_institution" => some .registeredInstitution
  | _ => none

inductive IndividualRole where
  | none
  | licensedRepresentative
  | responsibleOfficer
  deriving Repr, DecidableEq

def IndividualRole.toSlug : IndividualRole → String
  | .none => "none"
  | .licensedRepresentative => "licensed_representative"
  | .responsibleOfficer => "responsible_officer"

def parseIndividualRole : String → Option IndividualRole
  | "none" => some .none
  | "licensed_representative" => some .licensedRepresentative
  | "responsible_officer" => some .responsibleOfficer
  | _ => Option.none

structure EvalInput where
  evaluationDate : YMD
  regulatedActivityType : Nat
  entityType : EntityType
  hasSfcLicenceOrRegistration : Bool
  activeMarketingFromOutsideHk : Bool
  roCount : Nat
  executiveDirectorRoCount : Nat
  unapprovedExecutiveDirectorCount : Nat
  hkResidentRoCount : Nat
  profitGainedOrLossAvoidedCents : Nat
  proposedPenaltyCents : Nat
  individualRole : IndividualRole
  licensedRaCount : Nat
  cptCompetenceGroupCount : Option Nat
  isNewJoiner : Bool
  cptTotalHoursTenths : Nat
  cptDirectlyRelevantHoursTenths : Nat
  cptEthicsHoursTenths : Nat
  cptRegulatoryComplianceHoursTenths : Nat
  deriving Repr, DecidableEq

structure EvalResult where
  evaluationDate : YMD
  regulatedActivityType : Nat
  raCommencementDate : Option YMD
  raStatus : String
  type13RegimeActive : Bool
  entityType : EntityType
  licensingRegime : String
  hasSfcLicenceOrRegistration : Bool
  activeMarketingFromOutsideHk : Bool
  s114UnlicensedBreach : Bool
  s115ActiveMarketingCaught : Bool
  roGateApplicable : Bool
  roCountOk : Bool
  edRoOk : Bool
  unapprovedEdOk : Bool
  hkResidentRoOk : Bool
  roShortfall : Nat
  edRoShortfall : Nat
  hkResidentRoShortfall : Nat
  roStatutoryS125Compliant : Bool
  roAllGatesCompliant : Bool
  penaltyProvision : String
  penaltyGateApplicable : Bool
  profitGainedOrLossAvoidedCents : Nat
  threeTimesProfitLossCents : Nat
  statutoryPenaltyCeilingCents : Nat
  penaltyBindingLimb : String
  proposedPenaltyCents : Nat
  penaltyWithinStatutoryCap : Bool
  penaltyExcessCents : Nat
  individualRole : IndividualRole
  licensedRaCount : Nat
  cptCompetenceGroupCount : Option Nat
  cptEffectiveCompetenceGroups : Nat
  cptGroupCountInferred : Bool
  cptCompetenceGroupWarning : Option String
  isNewJoiner : Bool
  cptRegime : String
  cptRequiredTotalTenths : Nat
  cptRequiredDirectlyRelevantTenths : Nat
  cptRequiredEthicsOrComplianceTenths : Nat
  cptRequiredRoRegulatoryComplianceTenths : Nat
  cptRequiredNewJoinerEthicsTenths : Nat
  cptTotalShortfallTenths : Nat
  cptDirectlyRelevantShortfallTenths : Nat
  cptEthicsOrComplianceShortfallTenths : Nat
  cptRoRegComplianceShortfallTenths : Nat
  cptNewJoinerEthicsShortfallTenths : Nat
  cptCompliant : Bool
  overallCompliant : Bool
  nonComplianceReasons : List String
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

/-! ## Evaluator Core -/

def commencementDateForRa (raType : Nat) : Option YMD :=
  if 1 ≤ raType ∧ raType ≤ 9 then some partVBaseCutoff
  else if raType = 10 then some type10Cutoff
  else if raType = 13 then some type13Cutoff
  else none

def isRaCommenced (evalDate : YMD) (raType : Nat) : Bool :=
  match commencementDateForRa raType with
  | some c => decide (c.toKey ≤ evalDate.toKey)
  | none => false

def buildReasons
    (entityType : EntityType)
    (s114Breach s115Caught roGateApp roOk edOk unappOk hkOk penGateApp penWithin : Bool)
    (cptTotSf cptDirSf cptEcSf cptRoSf cptNjSf : Nat) : List String :=
  (if s114Breach then ["s114_unlicensed_regulated_activity"] else []) ++
  (if s115Caught then ["s115_active_marketing_without_licence"] else []) ++
  (if roGateApp && !roOk then ["s125_insufficient_ros_min_2"] else []) ++
  (if roGateApp && !edOk then ["s125_missing_executive_director_ro"] else []) ++
  (if roGateApp && !unappOk then ["s125_unapproved_executive_director"] else []) ++
  (if roGateApp && !hkOk then ["sfc_policy_missing_hk_resident_ro"] else []) ++
  (if penGateApp && !penWithin then
    [if entityType == .registeredInstitution
     then "s196_penalty_exceeds_statutory_ceiling"
     else "s194_penalty_exceeds_statutory_ceiling"]
   else []) ++
  (if cptTotSf > 0 then ["cpt_total_hours_shortfall"] else []) ++
  (if cptDirSf > 0 then ["cpt_directly_relevant_shortfall"] else []) ++
  (if cptEcSf > 0 then ["cpt_ethics_or_compliance_shortfall"] else []) ++
  (if cptRoSf > 0 then ["cpt_ro_regulatory_compliance_shortfall"] else []) ++
  (if cptNjSf > 0 then ["cpt_new_joiner_ethics_shortfall"] else [])

def evalCore (inp : EvalInput) : EvalResult :=
  let commDate := commencementDateForRa inp.regulatedActivityType
  let raCommenced := isRaCommenced inp.evaluationDate inp.regulatedActivityType
  let raStatus := if raCommenced then "commenced" else "not_yet_commenced"
  let type13Active := decide (type13Cutoff.toKey ≤ inp.evaluationDate.toKey)
  let licRegime :=
    if !raCommenced then "not_yet_commenced"
    else match inp.entityType with
      | .registeredInstitution => "cap571_s119_registered_institution"
      | .licensedCorporation => "cap571_s116_licensed_corporation"
  let s114Breach := raCommenced && !inp.hasSfcLicenceOrRegistration
  let s115Caught := s114Breach && inp.activeMarketingFromOutsideHk

  let roGateApp := raCommenced && (inp.entityType == .licensedCorporation)
  let roOk := if roGateApp then decide (minRosPerRa ≤ inp.roCount) else true
  let edOk := if roGateApp then decide (minEdRosPerRa ≤ inp.executiveDirectorRoCount) else true
  let unappOk := if roGateApp then inp.unapprovedExecutiveDirectorCount == 0 else true
  let hkOk := if roGateApp then decide (minHkResidentRosPerRa ≤ inp.hkResidentRoCount) else true
  let roSf := if roGateApp then minRosPerRa - inp.roCount else 0
  let edSf := if roGateApp then minEdRosPerRa - inp.executiveDirectorRoCount else 0
  let hkSf := if roGateApp then minHkResidentRosPerRa - inp.hkResidentRoCount else 0
  let roStatOk := roOk && edOk && unappOk
  let roAllOk := roStatOk && hkOk

  let penProv :=
    match inp.entityType with
    | .registeredInstitution => "s196_2_registered_institution"
    | .licensedCorporation => "s194_2_licensed_person"
  let threeX := s194Multiplier * inp.profitGainedOrLossAvoidedCents
  let ceiling := max s194FixedCeilingCents threeX
  let limb :=
    if threeX > s194FixedCeilingCents then "three_times_profit_or_loss_avoided"
    else "fixed_hkd_10m_floor"
  let penGateApp := raCommenced
  let penWithin := if penGateApp then decide (inp.proposedPenaltyCents ≤ ceiling) else true
  let penExcess := if penGateApp then inp.proposedPenaltyCents - ceiling else 0

  let isPost2022 := decide (cpt2022Cutoff.toKey ≤ inp.evaluationDate.toKey)
  let isRo := inp.individualRole == .responsibleOfficer
  let (cptRegime, effGroups, grpInferred, reqTot, reqDir, reqEc, reqRoReg, reqNjEth, totSf, dirSf, ecSf, roRegSf, njEthSf) :=
    if !raCommenced || inp.individualRole == .none then
      ("not_applicable", 0, false, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    else if !isPost2022 then
      let (reg, eg, inf) :=
        match inp.cptCompetenceGroupCount with
        | some g => ("pre_2022_per_competence_group", g, false)
        | Option.none =>
          if inp.regulatedActivityType == pre2022ExcludedRaType then
            if inp.licensedRaCount == 1 then
              ("pre_2022_type7_excluded", 0, false)
            else
              ("pre_2022_per_competence_group", inp.licensedRaCount - 1, true)
          else
            ("pre_2022_per_competence_group", inp.licensedRaCount, decide (inp.licensedRaCount > 1))
      let rt := cptPre2022PerGroupTenths * eg
      (reg, eg, inf, rt, 0, 0, 0, 0, rt - inp.cptTotalHoursTenths, 0, 0, 0, 0)
    else
      let rt := if isRo then cptRoTotalTenths else cptLrTotalTenths
      let rd := cptMinDirectTenths
      let re :=
        if isRo then cptMinEthicsOrCompTenths + cptRoAdditionalRegCompTenths
        else cptMinEthicsOrCompTenths
      let rr := if isRo then cptRoAdditionalRegCompTenths else 0
      let rn := if inp.isNewJoiner then cptNewJoinerEthicsTenths else 0
      let combinedEc := inp.cptEthicsHoursTenths + inp.cptRegulatoryComplianceHoursTenths
      ("post_2022_flat_hours", 0, false, rt, rd, re, rr, rn,
        rt - inp.cptTotalHoursTenths,
        rd - inp.cptDirectlyRelevantHoursTenths,
        re - combinedEc,
        rr - inp.cptRegulatoryComplianceHoursTenths,
        rn - inp.cptEthicsHoursTenths)
  let cptOk :=
    totSf == 0 && dirSf == 0 && ecSf == 0 && roRegSf == 0 && njEthSf == 0
  let tier := if grpInferred then VerificationTier.tier1OfficialVectors else VerificationTier.tier3Lean4Proved
  let grpWarn := if grpInferred then some cptGroupWarningText else Option.none

  let reasons := buildReasons
    inp.entityType s114Breach s115Caught roGateApp roOk edOk unappOk hkOk penGateApp penWithin
    totSf dirSf ecSf roRegSf njEthSf
  let overallOk := reasons.isEmpty
  {
    evaluationDate := inp.evaluationDate
    regulatedActivityType := inp.regulatedActivityType
    raCommencementDate := commDate
    raStatus := raStatus
    type13RegimeActive := type13Active
    entityType := inp.entityType
    licensingRegime := licRegime
    hasSfcLicenceOrRegistration := inp.hasSfcLicenceOrRegistration
    activeMarketingFromOutsideHk := inp.activeMarketingFromOutsideHk
    s114UnlicensedBreach := s114Breach
    s115ActiveMarketingCaught := s115Caught
    roGateApplicable := roGateApp
    roCountOk := roOk
    edRoOk := edOk
    unapprovedEdOk := unappOk
    hkResidentRoOk := hkOk
    roShortfall := roSf
    edRoShortfall := edSf
    hkResidentRoShortfall := hkSf
    roStatutoryS125Compliant := roStatOk
    roAllGatesCompliant := roAllOk
    penaltyProvision := penProv
    penaltyGateApplicable := penGateApp
    profitGainedOrLossAvoidedCents := inp.profitGainedOrLossAvoidedCents
    threeTimesProfitLossCents := threeX
    statutoryPenaltyCeilingCents := ceiling
    penaltyBindingLimb := limb
    proposedPenaltyCents := inp.proposedPenaltyCents
    penaltyWithinStatutoryCap := penWithin
    penaltyExcessCents := penExcess
    individualRole := inp.individualRole
    licensedRaCount := inp.licensedRaCount
    cptCompetenceGroupCount := inp.cptCompetenceGroupCount
    cptEffectiveCompetenceGroups := effGroups
    cptGroupCountInferred := grpInferred
    cptCompetenceGroupWarning := grpWarn
    isNewJoiner := inp.isNewJoiner
    cptRegime := cptRegime
    cptRequiredTotalTenths := reqTot
    cptRequiredDirectlyRelevantTenths := reqDir
    cptRequiredEthicsOrComplianceTenths := reqEc
    cptRequiredRoRegulatoryComplianceTenths := reqRoReg
    cptRequiredNewJoinerEthicsTenths := reqNjEth
    cptTotalShortfallTenths := totSf
    cptDirectlyRelevantShortfallTenths := dirSf
    cptEthicsOrComplianceShortfallTenths := ecSf
    cptRoRegComplianceShortfallTenths := roRegSf
    cptNewJoinerEthicsShortfallTenths := njEthSf
    cptCompliant := cptOk
    overallCompliant := overallOk
    nonComplianceReasons := reasons
    verificationTier := tier
  }

/-! ## Universal General-Property Theorems (19) -/

theorem ra_1_to_9_commenced_from_2003 (d : YMD) (ra : Nat)
    (h1 : 1 ≤ ra) (h9 : ra ≤ 9) (hd : partVBaseCutoff.toKey ≤ d.toKey) :
    commencementDateForRa ra = some partVBaseCutoff ∧ isRaCommenced d ra = true := by
  have hc : commencementDateForRa ra = some partVBaseCutoff := by
    simp [commencementDateForRa, h1, h9]
  refine ⟨hc, ?_⟩
  simp [isRaCommenced, hc, hd]

theorem ra_10_commences_2011_06_01 (d : YMD) :
    commencementDateForRa 10 = some type10Cutoff ∧
      (isRaCommenced d 10 = true ↔ type10Cutoff.toKey ≤ d.toKey) := by
  have hc : commencementDateForRa 10 = some type10Cutoff := by
    simp [commencementDateForRa]
  refine ⟨hc, ?_⟩
  simp [isRaCommenced, hc]

theorem ra_11_12_not_yet_commenced (d : YMD) (ra : Nat) (h : ra = 11 ∨ ra = 12) :
    commencementDateForRa ra = none ∧ isRaCommenced d ra = false := by
  rcases h with rfl | rfl <;> simp [commencementDateForRa, isRaCommenced]

theorem ra_13_commences_2024_10_02 (d : YMD) :
    commencementDateForRa 13 = some type13Cutoff ∧
      (isRaCommenced d 13 = true ↔ type13Cutoff.toKey ≤ d.toKey) := by
  have hc : commencementDateForRa 13 = some type13Cutoff := by
    simp [commencementDateForRa]
  refine ⟨hc, ?_⟩
  simp [isRaCommenced, hc]

theorem s114_breach_iff_commenced_and_unlicensed (inp : EvalInput) :
    (evalCore inp).s114UnlicensedBreach = true ↔
      (isRaCommenced inp.evaluationDate inp.regulatedActivityType = true ∧
        inp.hasSfcLicenceOrRegistration = false) := by
  simp [evalCore]

theorem s115_requires_s114_breach (inp : EvalInput) :
    (evalCore inp).s115ActiveMarketingCaught = true →
      (evalCore inp).s114UnlicensedBreach = true ∧
        inp.activeMarketingFromOutsideHk = true := by
  simp [evalCore]

theorem ro_gate_exempt_for_ri_or_uncommenced (inp : EvalInput)
    (h : inp.entityType = .registeredInstitution ∨
      isRaCommenced inp.evaluationDate inp.regulatedActivityType = false) :
    (evalCore inp).roGateApplicable = false ∧
      (evalCore inp).roStatutoryS125Compliant = true ∧
      (evalCore inp).roAllGatesCompliant = true ∧
      (evalCore inp).roShortfall = 0 ∧
      (evalCore inp).edRoShortfall = 0 ∧
      (evalCore inp).hkResidentRoShortfall = 0 := by
  rcases h with hRi | hUncomm
  · simp [evalCore, hRi]
  · simp [evalCore, hUncomm]

theorem ro_statutory_s125_iff (inp : EvalInput)
    (hApp : isRaCommenced inp.evaluationDate inp.regulatedActivityType = true)
    (hLc : inp.entityType = .licensedCorporation) :
    (evalCore inp).roStatutoryS125Compliant = true ↔
      (minRosPerRa ≤ inp.roCount ∧
        minEdRosPerRa ≤ inp.executiveDirectorRoCount ∧
        inp.unapprovedExecutiveDirectorCount = 0) := by
  simp [evalCore, hApp, hLc, and_assoc]

theorem ro_all_gates_implies_s125_and_hk_resident (inp : EvalInput)
    (hApp : isRaCommenced inp.evaluationDate inp.regulatedActivityType = true)
    (hLc : inp.entityType = .licensedCorporation) :
    (evalCore inp).roAllGatesCompliant = true ↔
      ((evalCore inp).roStatutoryS125Compliant = true ∧
        minHkResidentRosPerRa ≤ inp.hkResidentRoCount) := by
  simp [evalCore, hApp, hLc]

theorem s194_ceiling_ge_fixed_10m_and_3x (inp : EvalInput) :
    s194FixedCeilingCents ≤ (evalCore inp).statutoryPenaltyCeilingCents ∧
      s194Multiplier * inp.profitGainedOrLossAvoidedCents ≤
        (evalCore inp).statutoryPenaltyCeilingCents := by
  simp [evalCore]
  omega

theorem s194_binding_limb_exact (inp : EvalInput) :
    ((evalCore inp).threeTimesProfitLossCents > s194FixedCeilingCents →
      (evalCore inp).penaltyBindingLimb = "three_times_profit_or_loss_avoided" ∧
        (evalCore inp).statutoryPenaltyCeilingCents = (evalCore inp).threeTimesProfitLossCents) ∧
    ((evalCore inp).threeTimesProfitLossCents ≤ s194FixedCeilingCents →
      (evalCore inp).penaltyBindingLimb = "fixed_hkd_10m_floor" ∧
        (evalCore inp).statutoryPenaltyCeilingCents = s194FixedCeilingCents) := by
  simp only [evalCore]
  constructor
  · intro h
    refine ⟨?_, ?_⟩
    · simp [h]
    · omega
  · intro h
    refine ⟨?_, ?_⟩
    · have hNot : ¬(s194Multiplier * inp.profitGainedOrLossAvoidedCents > s194FixedCeilingCents) := by
        omega
      simp [hNot]
    · omega

theorem s194_ceiling_monotone_in_profit_loss (inp1 inp2 : EvalInput)
    (h : inp1.profitGainedOrLossAvoidedCents ≤ inp2.profitGainedOrLossAvoidedCents) :
    (evalCore inp1).statutoryPenaltyCeilingCents ≤ (evalCore inp2).statutoryPenaltyCeilingCents := by
  simp [evalCore, s194Multiplier]
  omega

theorem s194_penalty_exempt_when_uncommenced (inp : EvalInput)
    (hUncomm : isRaCommenced inp.evaluationDate inp.regulatedActivityType = false) :
    (evalCore inp).penaltyGateApplicable = false ∧
      (evalCore inp).penaltyWithinStatutoryCap = true ∧
      (evalCore inp).penaltyExcessCents = 0 := by
  simp [evalCore, hUncomm]

theorem s194_excess_conservation (inp : EvalInput)
    (hComm : isRaCommenced inp.evaluationDate inp.regulatedActivityType = true) :
    (evalCore inp).penaltyExcessCents +
      min inp.proposedPenaltyCents (evalCore inp).statutoryPenaltyCeilingCents =
        inp.proposedPenaltyCents := by
  simp only [evalCore, hComm, ↓reduceIte]
  omega

theorem cpt_pre_2022_per_competence_group_and_type7_excluded (inp : EvalInput)
    (hComm : isRaCommenced inp.evaluationDate inp.regulatedActivityType = true)
    (hRole : inp.individualRole ≠ .none)
    (hPre : inp.evaluationDate.toKey < cpt2022Cutoff.toKey) :
    (∀ g, inp.cptCompetenceGroupCount = some g →
      (evalCore inp).cptRegime = "pre_2022_per_competence_group" ∧
        (evalCore inp).cptEffectiveCompetenceGroups = g ∧
        (evalCore inp).cptRequiredTotalTenths = cptPre2022PerGroupTenths * g ∧
        (evalCore inp).cptGroupCountInferred = false ∧
        (evalCore inp).verificationTier = VerificationTier.tier3Lean4Proved) ∧
    (inp.cptCompetenceGroupCount = none → inp.regulatedActivityType = pre2022ExcludedRaType →
      inp.licensedRaCount = 1 →
      (evalCore inp).cptRegime = "pre_2022_type7_excluded" ∧
        (evalCore inp).cptEffectiveCompetenceGroups = 0 ∧
        (evalCore inp).cptRequiredTotalTenths = 0 ∧
        (evalCore inp).cptGroupCountInferred = false ∧
        (evalCore inp).verificationTier = VerificationTier.tier3Lean4Proved) ∧
    (inp.cptCompetenceGroupCount = none → inp.regulatedActivityType = pre2022ExcludedRaType →
      inp.licensedRaCount > 1 →
      (evalCore inp).cptRegime = "pre_2022_per_competence_group" ∧
        (evalCore inp).cptEffectiveCompetenceGroups = inp.licensedRaCount - 1 ∧
        (evalCore inp).cptRequiredTotalTenths =
          cptPre2022PerGroupTenths * (inp.licensedRaCount - 1) ∧
        (evalCore inp).cptGroupCountInferred = true ∧
        (evalCore inp).verificationTier = VerificationTier.tier1OfficialVectors) ∧
    (inp.cptCompetenceGroupCount = none → inp.regulatedActivityType ≠ pre2022ExcludedRaType →
      inp.licensedRaCount > 1 →
      (evalCore inp).cptRegime = "pre_2022_per_competence_group" ∧
        (evalCore inp).cptEffectiveCompetenceGroups = inp.licensedRaCount ∧
        (evalCore inp).cptRequiredTotalTenths = cptPre2022PerGroupTenths * inp.licensedRaCount ∧
        (evalCore inp).cptGroupCountInferred = true ∧
        (evalCore inp).verificationTier = VerificationTier.tier1OfficialVectors) := by
  have hNotPost : ¬(cpt2022Cutoff.toKey ≤ inp.evaluationDate.toKey) := by omega
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro g hg
    cases hr : inp.individualRole with
    | none => exact absurd hr hRole
    | licensedRepresentative => simp [evalCore, hComm, hr, hNotPost, hg]
    | responsibleOfficer => simp [evalCore, hComm, hr, hNotPost, hg]
  · intro hNone hRa7 hCnt1
    have hComm7 : isRaCommenced inp.evaluationDate pre2022ExcludedRaType = true := by
      rwa [← hRa7]
    cases hr : inp.individualRole with
    | none => exact absurd hr hRole
    | licensedRepresentative => simp [evalCore, hRa7, hComm7, hr, hNotPost, hNone, hCnt1]
    | responsibleOfficer => simp [evalCore, hRa7, hComm7, hr, hNotPost, hNone, hCnt1]
  · intro hNone hRa7 hGt1
    have hComm7 : isRaCommenced inp.evaluationDate pre2022ExcludedRaType = true := by
      rwa [← hRa7]
    have hNe1 : inp.licensedRaCount ≠ 1 := by omega
    cases hr : inp.individualRole with
    | none => exact absurd hr hRole
    | licensedRepresentative => simp [evalCore, hRa7, hComm7, hr, hNotPost, hNone, hNe1]
    | responsibleOfficer => simp [evalCore, hRa7, hComm7, hr, hNotPost, hNone, hNe1]
  · intro hNone hNot7 hGt1
    cases hr : inp.individualRole with
    | none => exact absurd hr hRole
    | licensedRepresentative => simp [evalCore, hComm, hr, hNotPost, hNone, hNot7, hGt1]
    | responsibleOfficer => simp [evalCore, hComm, hr, hNotPost, hNone, hNot7, hGt1]

theorem cpt_post_2022_lr_vs_ro_required_hours (inp : EvalInput)
    (hComm : isRaCommenced inp.evaluationDate inp.regulatedActivityType = true)
    (hPost : cpt2022Cutoff.toKey ≤ inp.evaluationDate.toKey) :
    (inp.individualRole = .licensedRepresentative →
      (evalCore inp).cptRequiredTotalTenths = cptLrTotalTenths ∧
        (evalCore inp).cptRequiredDirectlyRelevantTenths = cptMinDirectTenths ∧
        (evalCore inp).cptRequiredEthicsOrComplianceTenths = cptMinEthicsOrCompTenths ∧
        (evalCore inp).cptRequiredRoRegulatoryComplianceTenths = 0) ∧
    (inp.individualRole = .responsibleOfficer →
      (evalCore inp).cptRequiredTotalTenths = cptRoTotalTenths ∧
        (evalCore inp).cptRequiredDirectlyRelevantTenths = cptMinDirectTenths ∧
        (evalCore inp).cptRequiredEthicsOrComplianceTenths =
          cptMinEthicsOrCompTenths + cptRoAdditionalRegCompTenths ∧
        (evalCore inp).cptRequiredRoRegulatoryComplianceTenths = cptRoAdditionalRegCompTenths) := by
  constructor
  · intro hLr
    simp [evalCore, hComm, hLr, hPost]
  · intro hRo
    simp [evalCore, hComm, hRo, hPost]

theorem cpt_post_2022_ro_requires_2h_reg_compliance (inp : EvalInput)
    (hComm : isRaCommenced inp.evaluationDate inp.regulatedActivityType = true)
    (hRo : inp.individualRole = .responsibleOfficer)
    (hPost : cpt2022Cutoff.toKey ≤ inp.evaluationDate.toKey)
    (hOk : (evalCore inp).cptCompliant = true) :
    cptRoAdditionalRegCompTenths ≤ inp.cptRegulatoryComplianceHoursTenths ∧
      cptMinEthicsOrCompTenths + cptRoAdditionalRegCompTenths ≤
        inp.cptEthicsHoursTenths + inp.cptRegulatoryComplianceHoursTenths := by
  unfold evalCore at hOk
  simp [hComm, hRo, hPost] at hOk
  omega

theorem cpt_post_2022_new_joiner_requires_2h_ethics (inp : EvalInput)
    (hComm : isRaCommenced inp.evaluationDate inp.regulatedActivityType = true)
    (hRole : inp.individualRole ≠ .none)
    (hPost : cpt2022Cutoff.toKey ≤ inp.evaluationDate.toKey)
    (hNj : inp.isNewJoiner = true)
    (hOk : (evalCore inp).cptCompliant = true) :
    cptNewJoinerEthicsTenths ≤ inp.cptEthicsHoursTenths := by
  unfold evalCore at hOk
  cases hr : inp.individualRole with
  | none => exact absurd hr hRole
  | licensedRepresentative =>
    simp [hComm, hr, hPost, hNj] at hOk
    omega
  | responsibleOfficer =>
    simp [hComm, hr, hPost, hNj] at hOk
    omega

theorem overall_compliant_iff_no_reasons (inp : EvalInput) :
    (evalCore inp).overallCompliant = true ↔ (evalCore inp).nonComplianceReasons = [] := by
  simp [evalCore, List.isEmpty_iff]

/-! ## Strict CLI Parsers & JSON Output -/

private def isAllAsciiDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all (fun c => c ≥ '0' && c ≤ '9')

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat := do
  if !isAllAsciiDigits s then
    throw s!"{field} must be a non-negative ASCII integer without whitespace."
  if s.length > 1 && s.startsWith "0" then
    throw s!"{field} must not have leading zeros."
  match s.toNat? with
  | none => throw s!"{field} is not a valid integer."
  | some n =>
    if n < lo || n > hi then
      throw s!"{field} must be between {lo} and {hi}."
    return n

private def parseOptNatBounded (field s : String) (lo hi : Nat) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else (parseNatBounded field s lo hi).map some

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{field} must be 'true' or 'false'."

private def parseIsoStrict (field s : String) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid {field}: {s}"
  | some d =>
    if d.toISO == s then .ok d
    else .error s!"{field} must be canonical YYYY-MM-DD without whitespace: {s}"

private def jOptYmd : Option YMD → String
  | none => "null"
  | some d => jStr d.toISO

private def jOptNat : Option Nat → String
  | none => "null"
  | some n => jNat n

private def jOptStr : Option String → String
  | none => "null"
  | some s => jStr s

def leanTheorems : List String := [
  "HKRules.Rules.SFC.LicensingCptRo.ra_1_to_9_commenced_from_2003",
  "HKRules.Rules.SFC.LicensingCptRo.ra_10_commences_2011_06_01",
  "HKRules.Rules.SFC.LicensingCptRo.ra_11_12_not_yet_commenced",
  "HKRules.Rules.SFC.LicensingCptRo.ra_13_commences_2024_10_02",
  "HKRules.Rules.SFC.LicensingCptRo.s114_breach_iff_commenced_and_unlicensed",
  "HKRules.Rules.SFC.LicensingCptRo.s115_requires_s114_breach",
  "HKRules.Rules.SFC.LicensingCptRo.ro_gate_exempt_for_ri_or_uncommenced",
  "HKRules.Rules.SFC.LicensingCptRo.ro_statutory_s125_iff",
  "HKRules.Rules.SFC.LicensingCptRo.ro_all_gates_implies_s125_and_hk_resident",
  "HKRules.Rules.SFC.LicensingCptRo.s194_ceiling_ge_fixed_10m_and_3x",
  "HKRules.Rules.SFC.LicensingCptRo.s194_binding_limb_exact",
  "HKRules.Rules.SFC.LicensingCptRo.s194_ceiling_monotone_in_profit_loss",
  "HKRules.Rules.SFC.LicensingCptRo.s194_penalty_exempt_when_uncommenced",
  "HKRules.Rules.SFC.LicensingCptRo.s194_excess_conservation",
  "HKRules.Rules.SFC.LicensingCptRo.cpt_pre_2022_per_competence_group_and_type7_excluded",
  "HKRules.Rules.SFC.LicensingCptRo.cpt_post_2022_lr_vs_ro_required_hours",
  "HKRules.Rules.SFC.LicensingCptRo.cpt_post_2022_ro_requires_2h_reg_compliance",
  "HKRules.Rules.SFC.LicensingCptRo.cpt_post_2022_new_joiner_requires_2h_ethics",
  "HKRules.Rules.SFC.LicensingCptRo.overall_compliant_iff_no_reasons"
]

private def resultToJson (r : EvalResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("evaluation_date", jStr r.evaluationDate.toISO),
    ("regulated_activity_type", jNat r.regulatedActivityType),
    ("ra_commencement_date", jOptYmd r.raCommencementDate),
    ("ra_status", jStr r.raStatus),
    ("type13_regime_active", jBool r.type13RegimeActive),
    ("entity_type", jStr r.entityType.toSlug),
    ("licensing_regime", jStr r.licensingRegime),
    ("has_sfc_licence_or_registration", jBool r.hasSfcLicenceOrRegistration),
    ("active_marketing_from_outside_hk", jBool r.activeMarketingFromOutsideHk),
    ("s114_unlicensed_breach", jBool r.s114UnlicensedBreach),
    ("s115_active_marketing_caught", jBool r.s115ActiveMarketingCaught),
    ("ro_gate_applicable", jBool r.roGateApplicable),
    ("ro_count_ok", jBool r.roCountOk),
    ("ed_ro_ok", jBool r.edRoOk),
    ("unapproved_ed_ok", jBool r.unapprovedEdOk),
    ("hk_resident_ro_ok", jBool r.hkResidentRoOk),
    ("ro_shortfall", jNat r.roShortfall),
    ("ed_ro_shortfall", jNat r.edRoShortfall),
    ("hk_resident_ro_shortfall", jNat r.hkResidentRoShortfall),
    ("ro_statutory_s125_compliant", jBool r.roStatutoryS125Compliant),
    ("ro_all_gates_compliant", jBool r.roAllGatesCompliant),
    ("penalty_provision", jStr r.penaltyProvision),
    ("penalty_gate_applicable", jBool r.penaltyGateApplicable),
    ("profit_gained_or_loss_avoided_cents", jNat r.profitGainedOrLossAvoidedCents),
    ("three_times_profit_loss_cents", jNat r.threeTimesProfitLossCents),
    ("statutory_penalty_ceiling_cents", jNat r.statutoryPenaltyCeilingCents),
    ("penalty_binding_limb", jStr r.penaltyBindingLimb),
    ("proposed_penalty_cents", jNat r.proposedPenaltyCents),
    ("penalty_within_statutory_cap", jBool r.penaltyWithinStatutoryCap),
    ("penalty_excess_cents", jNat r.penaltyExcessCents),
    ("individual_role", jStr r.individualRole.toSlug),
    ("licensed_ra_count", jNat r.licensedRaCount),
    ("cpt_competence_group_count", jOptNat r.cptCompetenceGroupCount),
    ("cpt_effective_competence_groups", jNat r.cptEffectiveCompetenceGroups),
    ("cpt_group_count_inferred", jBool r.cptGroupCountInferred),
    ("cpt_competence_group_warning", jOptStr r.cptCompetenceGroupWarning),
    ("is_new_joiner", jBool r.isNewJoiner),
    ("cpt_regime", jStr r.cptRegime),
    ("cpt_required_total_tenths", jNat r.cptRequiredTotalTenths),
    ("cpt_required_directly_relevant_tenths", jNat r.cptRequiredDirectlyRelevantTenths),
    ("cpt_required_ethics_or_compliance_tenths", jNat r.cptRequiredEthicsOrComplianceTenths),
    ("cpt_required_ro_regulatory_compliance_tenths", jNat r.cptRequiredRoRegulatoryComplianceTenths),
    ("cpt_required_new_joiner_ethics_tenths", jNat r.cptRequiredNewJoinerEthicsTenths),
    ("cpt_total_shortfall_tenths", jNat r.cptTotalShortfallTenths),
    ("cpt_directly_relevant_shortfall_tenths", jNat r.cptDirectlyRelevantShortfallTenths),
    ("cpt_ethics_or_compliance_shortfall_tenths", jNat r.cptEthicsOrComplianceShortfallTenths),
    ("cpt_ro_reg_compliance_shortfall_tenths", jNat r.cptRoRegComplianceShortfallTenths),
    ("cpt_new_joiner_ethics_shortfall_tenths", jNat r.cptNewJoinerEthicsShortfallTenths),
    ("cpt_compliant", jBool r.cptCompliant),
    ("overall_compliant", jBool r.overallCompliant),
    ("non_compliance_reasons", jArr (r.nonComplianceReasons.map jStr)),
    ("verification_tier", jStr r.verificationTier.toSlug),
    ("lean_theorems", jArr (leanTheorems.map jStr))
  ]

def evalCap571LicensingCli (args : List String) : Except String String :=
  match args with
  | [evalStr, raStr, entStr, hasLicStr, actMktStr, roStr, edRoStr, unappEdStr, hkRoStr,
      profitStr, propPenStr, roleStr, licRaStr, grpStr, njStr, cptTotStr, cptDirStr, cptEthStr, cptRegStr] => do
    let evalDate ← parseIsoStrict "evaluation_date" evalStr
    let raType ← parseNatBounded "regulated_activity_type" raStr minRaType maxRaType
    let entType ← match parseEntityType entStr with
      | some e => .ok e
      | none => .error s!"Invalid entity_type: {entStr}"
    let hasLic ← parseBoolStrict "has_sfc_licence_or_registration" hasLicStr
    let actMkt ← parseBoolStrict "active_marketing_from_outside_hk" actMktStr
    let roCount ← parseNatBounded "ro_count" roStr 0 maxRoCount
    let edRoCount ← parseNatBounded "executive_director_ro_count" edRoStr 0 maxRoCount
    let unappEdCount ← parseNatBounded "unapproved_executive_director_count" unappEdStr 0 maxRoCount
    let hkRoCount ← parseNatBounded "hk_resident_ro_count" hkRoStr 0 maxRoCount
    let profitLoss ← parseNatBounded "profit_gained_or_loss_avoided_cents" profitStr 0 maxAmountCents
    let propPen ← parseNatBounded "proposed_penalty_cents" propPenStr 0 maxAmountCents
    let role ← match parseIndividualRole roleStr with
      | some r => .ok r
      | none => .error s!"Invalid individual_role: {roleStr}"
    let licRaCount ← parseNatBounded "licensed_ra_count" licRaStr 1 maxRaCount
    let grpCount? ← parseOptNatBounded "cpt_competence_group_count" grpStr 0 maxRaCount
    let isNj ← parseBoolStrict "is_new_joiner" njStr
    let cptTot ← parseNatBounded "cpt_total_hours_tenths" cptTotStr 0 maxCptHoursTenths
    let cptDir ← parseNatBounded "cpt_directly_relevant_hours_tenths" cptDirStr 0 maxCptHoursTenths
    let cptEth ← parseNatBounded "cpt_ethics_hours_tenths" cptEthStr 0 maxCptHoursTenths
    let cptReg ← parseNatBounded "cpt_regulatory_compliance_hours_tenths" cptRegStr 0 maxCptHoursTenths
    if edRoCount > roCount then
      throw "executive_director_ro_count cannot exceed ro_count."
    if hkRoCount > roCount then
      throw "hk_resident_ro_count cannot exceed ro_count."
    if cptDir > cptTot then
      throw "cpt_directly_relevant_hours_tenths cannot exceed cpt_total_hours_tenths."
    if cptEth + cptReg > cptTot then
      throw "cpt_ethics_hours_tenths + cpt_regulatory_compliance_hours_tenths cannot exceed cpt_total_hours_tenths."
    let r := evalCore {
      evaluationDate := evalDate
      regulatedActivityType := raType
      entityType := entType
      hasSfcLicenceOrRegistration := hasLic
      activeMarketingFromOutsideHk := actMkt
      roCount := roCount
      executiveDirectorRoCount := edRoCount
      unapprovedExecutiveDirectorCount := unappEdCount
      hkResidentRoCount := hkRoCount
      profitGainedOrLossAvoidedCents := profitLoss
      proposedPenaltyCents := propPen
      individualRole := role
      licensedRaCount := licRaCount
      cptCompetenceGroupCount := grpCount?
      isNewJoiner := isNj
      cptTotalHoursTenths := cptTot
      cptDirectlyRelevantHoursTenths := cptDir
      cptEthicsHoursTenths := cptEth
      cptRegulatoryComplianceHoursTenths := cptReg
    }
    return resultToJson r
  | _ =>
    .error "Usage: hk-rules cap571-licensing-cpt-ro <eval_date> <ra_type> <entity_type> <has_licence> <active_marketing> <ro_count> <ed_ro_count> <unapproved_ed_count> <hk_resident_ro_count> <profit_loss_cents> <proposed_penalty_cents> <individual_role> <licensed_ra_count> <cpt_group_count|-> <is_new_joiner> <cpt_total_tenths> <cpt_direct_tenths> <cpt_ethics_tenths> <cpt_reg_comp_tenths>"

private def runCap571LicensingCli (args : List String) : IO UInt32 := do
  match evalCap571LicensingCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap571-licensing-cpt-ro", runCap571LicensingCli)
]

end HKRules.Rules.SFC.LicensingCptRo
