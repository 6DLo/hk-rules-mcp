/-
  HKRules.Rules.Cap585.LandTitlesNewLand2026
  Clean-room formalization of the Hong Kong Land Titles Ordinance (Cap. 585)
  as amended by the Registration of Titles and Land (Miscellaneous Amendments)
  Ordinance 2025 (Ord. No. 40 of 2025, gazetted 2025-10-03) and subsidiary
  legislation L.N. 130-137 of 2026 (gazetted 2026-10-16):
  - Mode `regime_routing`: "new land first" qualification (Cap. 585 ss. 2(1), 21)
    vs Cap. 128 deeds system, honest pending-Gazette commencement handling,
    <= 7-year short-term tenancy exclusion, lease modification/extension exclusion,
    and disapplication of Cap. 347 12-year adverse possession on registered new land
    (Cap. 585 Sch. 3 ss. 117E-117J amending Cap. 347 ss. 2(1), 7, 17).
  - Mode `indefeasibility_rectification`: immediate indefeasibility under amended
    Cap. 585 s. 82(2) (repealing old s. 82(3) mandatory rectification) for a bona fide
    purchaser for valuable consideration in possession, s. 83(1) 12-year rectification
    limitation period, and Part 12 indemnity routing (s. 84A / s. 84B) both for
    innocent dispossessed former owners barred by s. 82(2) and for innocent
    non-possessing bona fide purchasers for value displaced by a s. 82(1) order.
  - Mode `indemnity_claim`: Part 12 HK$50,000,000 fraud cap (s. 85C(1); L.N. 133 of 2026)
    vs uncapped Land Registry mistake/omission (s. 84B), s. 86 & s. 86A deadlines
    (1-year baseline + 6-year absolute extension ceiling for s. 82 court orders;
    6-year window for s. 81 / general M&O; old s. 87 repealed by Ord. No. 40 of 2025 s. 83),
    and s. 86D provisional payment gated on `eligible && timely && payableCents > 0`.
  - Mode `indemnity_levy`: flat 0.014% (14 / 100,000) Land Titles Indemnity Fund levy
    capped at HK$7,000 (reached at HK$50,000,000; monetary consideration >= 1 cent),
    s. 9 default HK$7,000 cap, and s. 10 Registrar valuation under L.N. 134 of 2026.
  - Dated modes enforce the Issue #142 schedule coverage horizon (`covered_until: 2027-06-30`),
    stepping `verification_tier` down to `tier1_official_vectors` with `lean_theorems = []`
    when `governing_date > 2027-06-30`.

  Pure Lean 4.36.0 formalization with zero external dependencies and exact Nat arithmetic.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap585.LandTitlesNewLand2026

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

def ltRuleId : String :=
  "property.cap585.land_titles_new_land_2026"

def ltVerificationTier : String :=
  "tier3_lean4_proved"

def ltTierStepDown : String :=
  "tier1_official_vectors"

def ord40GazetteDateStr : String := "2025-10-03"
def subLegGazetteDateStr : String := "2026-10-16"
def subLegGazetteDate : YMD := { year := 2026, month := 10, day := 16 }
def coveredUntilDateStr : String := "2027-06-30"
def coveredUntilDate : YMD := { year := 2027, month := 6, day := 30 }

def maxAmountCents : Nat := 1000000000000000
def shortTermTenancyMaxYears : Nat := 7
def cap347AdversePossessionYears : Nat := 12
def rectificationLimitYears : Nat := 12
def baselineCourtOrderYears : Nat := 1
def extensionOuterCapYears : Nat := 6
def generalMoYears : Nat := 6
def registrarDecisionMonths : Nat := 6

def fraudIndemnityCapCents : Nat := 5000000000
def old2004FraudCapCents : Nat := 3000000000
def levyRateNumerator : Nat := 14
def levyRateDenominator : Nat := 100000
def old2004LevyRateNumerator : Nat := 17
def levyCapCents : Nat := 700000
def levyCapThresholdCents : Nat := 5000000000

def routingTheorems : List String := [
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.pending_commencement_routes_to_cap128",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.pre_commencement_grant_routes_to_cap128",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.short_term_tenancy_le_7y_excluded",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.lease_modification_never_new_land",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.new_land_disapplies_cap347_and_cap128"
]

def rectificationTheorems : List String := [
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.bona_fide_purchaser_in_possession_bars_rectification",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.s83_expired_12y_bars_rectification_and_indemnity_route",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.innocent_claimant_displaced_by_bfp_gets_indemnity_route",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.culpable_former_owner_no_indemnity_against_possessing_bfp",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.culpable_former_owner_still_rectifies_unprotected_holder",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.displaced_non_possessing_bfp_gets_rectification_indemnity"
]

def indemnityTheorems : List String := [
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.fraud_indemnity_never_exceeds_50m_cap",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.mo_indemnity_uncapped_when_eligible",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.extension_cannot_override_6y_ceiling",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.indemnity_payable_and_excess_partition_net_loss",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.indemnity_deadlines_ordered_1y_le_6y_le_12y",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.zero_payable_never_provisional_payment"
]

def levyTheorems : List String := [
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.levy_never_exceeds_7000_cap",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.levy_monotone_in_monetary_consideration",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.levy_hits_exact_cap_at_or_above_50m",
  "HKRules.Rules.Cap585.LandTitlesNewLand2026.levy_s10_valuation_matches_monetary_formula"
]

/-! ## Strict Date & Calendar Helpers -/

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let totalM := (d.year * 12 + (d.month - 1)) + months
  let y := totalM / 12
  let m := (totalM % 12) + 1
  let maxD := daysInMonth y m
  let day := if d.day ≤ maxD then d.day else maxD
  { year := y, month := m, day := day }

def prevDay (d : YMD) : YMD :=
  if d.day > 1 then
    { year := d.year, month := d.month, day := d.day - 1 }
  else if d.month > 1 then
    let pm := d.month - 1
    { year := d.year, month := pm, day := daysInMonth d.year pm }
  else
    { year := d.year - 1, month := 12, day := 31 }

/-- Last inclusive day of a period of `years` beginning on `d` (e.g. 2027-06-01 + 1y -> 2028-05-31). -/
def inclusiveYearsEnd (d : YMD) (years : Nat) : YMD :=
  let ty := d.year + years
  if d.month == 2 && d.day == 29 && !(isLeapYear ty) then
    { year := ty, month := 2, day := 28 }
  else
    prevDay { year := ty, month := d.month, day := d.day }

private def pad4 (n : Nat) : String :=
  if n < 10 then s!"000{n}"
  else if n < 100 then s!"00{n}"
  else if n < 1000 then s!"0{n}"
  else toString n

private def pad2 (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

def formatDate (d : YMD) : String :=
  s!"{pad4 d.year}-{pad2 d.month}-{pad2 d.day}"

private def isAsciiDigit (c : Char) : Bool :=
  c.val ≥ 48 && c.val ≤ 57

def parseNatStrict (s : String) : Option Nat :=
  let cs := s.toList
  if cs.isEmpty then
    none
  else if cs.all isAsciiDigit then
    cs.foldl (fun acc c => acc * 10 + (c.val.toNat - 48)) 0 |> some
  else
    none

def parseIsoStrict (s : String) : Option YMD :=
  let cs := s.toList
  if cs.length != 10 then
    none
  else
    match cs with
    | [y1, y2, y3, y4, d1, m1, m2, d2, a1, a2] =>
      if d1 == '-' && d2 == '-' &&
         [y1, y2, y3, y4, m1, m2, a1, a2].all isAsciiDigit then
        let y := (y1.val.toNat - 48) * 1000 + (y2.val.toNat - 48) * 100 +
                 (y3.val.toNat - 48) * 10 + (y4.val.toNat - 48)
        let m := (m1.val.toNat - 48) * 10 + (m2.val.toNat - 48)
        let d := (a1.val.toNat - 48) * 10 + (a2.val.toNat - 48)
        let maxD := daysInMonth y m
        if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxD then
          some { year := y, month := m, day := d }
        else
          none
      else
        none
    | _ => none

def parseBoolStrict (s : String) : Option Bool :=
  match s with
  | "true" => some true
  | "false" => some false
  | _ => none

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jStrList (xs : List String) : String :=
  jArr (xs.map jStr)

/-! ## Domain Enumerations -/

inductive Mode where
  | regimeRouting
  | indefeasibilityRectification
  | indemnityClaim
  | indemnityLevy
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .regimeRouting => "regime_routing"
  | .indefeasibilityRectification => "indefeasibility_rectification"
  | .indemnityClaim => "indemnity_claim"
  | .indemnityLevy => "indemnity_levy"

def parseMode (s : String) : Option Mode :=
  match s with
  | "regime_routing" => some .regimeRouting
  | "indefeasibility_rectification" => some .indefeasibilityRectification
  | "indemnity_claim" => some .indemnityClaim
  | "indemnity_levy" => some .indemnityLevy
  | _ => none

inductive GrantKind where
  | newGovernmentLeaseSale
  | privateTreatyGrant
  | landExchangeSurrenderRegrant
  | leaseModificationOrExtension
  deriving Repr, DecidableEq

def GrantKind.toSlug : GrantKind → String
  | .newGovernmentLeaseSale => "new_government_lease_sale"
  | .privateTreatyGrant => "private_treaty_grant"
  | .landExchangeSurrenderRegrant => "land_exchange_surrender_regrant"
  | .leaseModificationOrExtension => "lease_modification_or_extension_no_regrant"

def parseGrantKind (s : String) : Option GrantKind :=
  match s with
  | "new_government_lease_sale" => some .newGovernmentLeaseSale
  | "private_treaty_grant" => some .privateTreatyGrant
  | "land_exchange_surrender_regrant" => some .landExchangeSurrenderRegrant
  | "lease_modification_or_extension_no_regrant" => some .leaseModificationOrExtension
  | _ => none

inductive DefectCause where
  | thirdPartyFraud
  | landRegistryMistakeOrOmission
  deriving Repr, DecidableEq

def DefectCause.toSlug : DefectCause → String
  | .thirdPartyFraud => "third_party_fraud"
  | .landRegistryMistakeOrOmission => "land_registry_mistake_or_omission"

def parseDefectCause (s : String) : Option DefectCause :=
  match s with
  | "third_party_fraud" => some .thirdPartyFraud
  | "land_registry_mistake_or_omission" => some .landRegistryMistakeOrOmission
  | _ => none

inductive ClaimCause where
  | fraudS84a
  | mistakeOrOmissionS84b
  deriving Repr, DecidableEq

def ClaimCause.toSlug : ClaimCause → String
  | .fraudS84a => "fraud_s84a"
  | .mistakeOrOmissionS84b => "mistake_or_omission_s84b"

def parseClaimCause (s : String) : Option ClaimCause :=
  match s with
  | "fraud_s84a" => some .fraudS84a
  | "mistake_or_omission_s84b" => some .mistakeOrOmissionS84b
  | _ => none

inductive ProceduralTrigger where
  | courtRectificationOrderS82
  | registrarRectificationS81OrGeneralMo
  deriving Repr, DecidableEq

def ProceduralTrigger.toSlug : ProceduralTrigger → String
  | .courtRectificationOrderS82 => "court_rectification_order_s82"
  | .registrarRectificationS81OrGeneralMo => "registrar_rectification_s81_or_general_mo"

def parseProceduralTrigger (s : String) : Option ProceduralTrigger :=
  match s with
  | "court_rectification_order_s82" => some .courtRectificationOrderS82
  | "registrar_rectification_s81_or_general_mo" => some .registrarRectificationS81OrGeneralMo
  | _ => none

inductive ConsiderationKind where
  | monetaryConsideration
  | noNominalOrUnascertainable
  deriving Repr, DecidableEq

def ConsiderationKind.toSlug : ConsiderationKind → String
  | .monetaryConsideration => "monetary_consideration"
  | .noNominalOrUnascertainable => "no_nominal_or_unascertainable_consideration"

def parseConsiderationKind (s : String) : Option ConsiderationKind :=
  match s with
  | "monetary_consideration" => some .monetaryConsideration
  | "no_nominal_or_unascertainable_consideration" => some .noNominalOrUnascertainable
  | _ => none

/-! ## Mode 1: Regime Routing ("New Land First" vs Cap. 128 Deeds System) -/

structure RegimeRoutingResult where
  commencementStatus : String
  isShortTermTenancy : Bool
  qualifiesAsNewLand : Bool
  governingSystem : String
  cap585Applies : Bool
  cap128Applies : Bool
  adversePossessionApplies : Bool
  cap347Years : Option Nat
  firstRegApplicant : Option String
  exclusionReason : Option String
  citation : String
  deriving Repr, DecidableEq

def evalRegimeRouting
    (leaseGrantDate : YMD)
    (grantKind : GrantKind)
    (leaseTermYears : Nat)
    (commDateOpt : Option YMD) : RegimeRoutingResult :=
  let isStt := decide (leaseTermYears ≤ shortTermTenancyMaxYears)
  match commDateOpt with
  | none =>
    {
      commencementStatus := "pending_gazette_commencement"
      isShortTermTenancy := isStt
      qualifiesAsNewLand := false
      governingSystem := "cap128_deeds_registration"
      cap585Applies := false
      cap128Applies := true
      adversePossessionApplies := true
      cap347Years := some cap347AdversePossessionYears
      firstRegApplicant := none
      exclusionReason := some "cap585_commencement_pending_gazette"
      citation := "Cap. 585 & Ord. No. 40 of 2025 (commencement pending Gazette notice by SDEV); Cap. 128; Cap. 347 ss. 7, 17"
    }
  | some commDate =>
    if leaseGrantDate.toKey < commDate.toKey then
      {
        commencementStatus := "commenced_gazette_date_supplied"
        isShortTermTenancy := isStt
        qualifiesAsNewLand := false
        governingSystem := "cap128_deeds_registration"
        cap585Applies := false
        cap128Applies := true
        adversePossessionApplies := true
        cap347Years := some cap347AdversePossessionYears
        firstRegApplicant := none
        exclusionReason := some "granted_before_commencement_existing_land"
        citation := "Cap. 585 s. 2(1) (pre-commencement existing land); Cap. 128; Cap. 347 ss. 7, 17"
      }
    else if grantKind == .leaseModificationOrExtension then
      {
        commencementStatus := "commenced_gazette_date_supplied"
        isShortTermTenancy := isStt
        qualifiesAsNewLand := false
        governingSystem := "cap128_deeds_registration"
        cap585Applies := false
        cap128Applies := true
        adversePossessionApplies := true
        cap347Years := some cap347AdversePossessionYears
        firstRegApplicant := none
        exclusionReason := some "lease_modification_or_extension_excluded"
        citation := "Cap. 585 s. 2(1) (modification/extension without surrender & re-grant excluded); Cap. 128; Cap. 347 ss. 7, 17"
      }
    else if isStt then
      {
        commencementStatus := "commenced_gazette_date_supplied"
        isShortTermTenancy := true
        qualifiesAsNewLand := false
        governingSystem := "cap128_deeds_registration"
        cap585Applies := false
        cap128Applies := true
        adversePossessionApplies := true
        cap347Years := some cap347AdversePossessionYears
        firstRegApplicant := none
        exclusionReason := some "short_term_tenancy_not_exceeding_7_years"
        citation := "Cap. 585 s. 2(1) (short term tenancy <= 7 years excluded from new land); Cap. 128; Cap. 347 ss. 7, 17"
      }
    else
      {
        commencementStatus := "commenced_gazette_date_supplied"
        isShortTermTenancy := false
        qualifiesAsNewLand := true
        governingSystem := "cap585_title_registration"
        cap585Applies := true
        cap128Applies := false
        adversePossessionApplies := false
        cap347Years := none
        firstRegApplicant := some "director_of_lands_s21"
        exclusionReason := none
        citation := "Cap. 585 ss. 2(1), 21; Ord. No. 40 of 2025; Cap. 585 Sch. 3 ss. 117E-117J amending Cap. 347 ss. 2(1), 7, 17 (adverse possession disapplied)"
      }

/-! ## Mode 2: Indefeasibility & Rectification (Cap. 585 ss. 82, 83, 84A, 84B) -/

structure RectificationResult where
  deadlineDate : YMD
  within12y : Bool
  currentOwnerIndefeasible : Bool
  rectificationPermitted : Bool
  barReason : Option String
  indemnityRouteTriggered : Bool
  indemnitySection : Option String
  indemnityClaimantRole : Option String
  deriving Repr, DecidableEq

def defectIndemnitySection (defectCause : DefectCause) : String :=
  match defectCause with
  | .thirdPartyFraud => "Cap. 585 s. 84A"
  | .landRegistryMistakeOrOmission => "Cap. 585 s. 84B"

def evalRectification
    (entryDate : YMD)
    (applicationDate : YMD)
    (defectCause : DefectCause)
    (bonaFide : Bool)
    (valuableConsideration : Bool)
    (inPossession : Bool)
    (claimantInnocent : Bool) : RectificationResult :=
  let deadline := addMonthsClamped entryDate (rectificationLimitYears * 12)
  let within12y := decide (applicationDate.toKey ≤ deadline.toKey)
  let ownerProtected := bonaFide && valuableConsideration && inPossession
  let displacedNonPossessingBfp := bonaFide && valuableConsideration && (!inPossession)
  let indSecStr := defectIndemnitySection defectCause
  if !within12y then
    {
      deadlineDate := deadline
      within12y := false
      currentOwnerIndefeasible := ownerProtected
      rectificationPermitted := false
      barReason := some "s83_1_twelve_year_limitation_expired"
      indemnityRouteTriggered := false
      indemnitySection := none
      indemnityClaimantRole := none
    }
  else if ownerProtected then
    {
      deadlineDate := deadline
      within12y := true
      currentOwnerIndefeasible := true
      rectificationPermitted := false
      barReason := some "s82_2_indefeasible_bona_fide_purchaser_in_possession"
      indemnityRouteTriggered := claimantInnocent
      indemnitySection := if claimantInnocent then some indSecStr else none
      indemnityClaimantRole := if claimantInnocent then some "dispossessed_former_owner" else none
    }
  else if displacedNonPossessingBfp then
    {
      deadlineDate := deadline
      within12y := true
      currentOwnerIndefeasible := false
      rectificationPermitted := true
      barReason := none
      indemnityRouteTriggered := true
      indemnitySection := some indSecStr
      indemnityClaimantRole := some "displaced_non_possessing_bfp"
    }
  else
    {
      deadlineDate := deadline
      within12y := true
      currentOwnerIndefeasible := false
      rectificationPermitted := true
      barReason := none
      indemnityRouteTriggered := false
      indemnitySection := none
      indemnityClaimantRole := none
    }

/-! ## Mode 3: Part 12 Indemnity Claim (ss. 84A, 84B, 85, 85C, 86, 86A, 86D; old s. 87 repealed) -/

structure IndemnityClaimResult where
  netLossCents : Nat
  baselineWindowYears : Nat
  baselineDeadline : YMD
  extensionOuterCap : YMD
  withinBaseline : Bool
  withinOuterCap : Bool
  timely : Bool
  timelinessStatus : String
  eligible : Bool
  ineligibleReason : Option String
  indemnityCapCents : Option Nat
  capApplied : Bool
  payableCents : Nat
  uncompensatedExcessCents : Nat
  provisionalPaymentAvailable : Bool
  fundingSource : String
  citation : String
  deriving Repr, DecidableEq

def evalIndemnityClaim
    (claimCause : ClaimCause)
    (proceduralTrigger : ProceduralTrigger)
    (triggerDate : YMD)
    (applicationDate : YMD)
    (verifiedLossCents : Nat)
    (otherRecoveryCents : Nat)
    (claimantCulpable : Bool)
    (extensionGranted : Bool) : IndemnityClaimResult :=
  let netLoss := verifiedLossCents - otherRecoveryCents
  let (baseYears, baseDdl, outerCap, inBase, inOuter, isTimely, timeStatus) :=
    match proceduralTrigger with
    | .courtRectificationOrderS82 =>
      let bDdl := inclusiveYearsEnd triggerDate baselineCourtOrderYears
      let oCap := addMonthsClamped triggerDate (extensionOuterCapYears * 12)
      let wb := decide (applicationDate.toKey ≤ bDdl.toKey)
      let wo := decide (applicationDate.toKey ≤ oCap.toKey)
      if wb then
        (baselineCourtOrderYears, bDdl, oCap, true, wo, true, "timely_within_1y_baseline")
      else if wo then
        if extensionGranted then
          (baselineCourtOrderYears, bDdl, oCap, false, true, true, "timely_under_registrar_extension_within_6y_cap")
        else
          (baselineCourtOrderYears, bDdl, oCap, false, true, false, "late_past_1y_requires_registrar_extension")
      else
        (baselineCourtOrderYears, bDdl, oCap, false, false, false, "extinguished_past_6y_absolute_cap")
    | .registrarRectificationS81OrGeneralMo =>
      let bDdl := inclusiveYearsEnd triggerDate generalMoYears
      let wb := decide (applicationDate.toKey ≤ bDdl.toKey)
      let st := if wb then "timely_within_6y_s86a_window" else "extinguished_past_6y_s86a_window"
      (generalMoYears, bDdl, bDdl, wb, wb, wb, st)
  let isEligible := isTimely && (!claimantCulpable)
  let isFraud := claimCause == .fraudS84a
  let capOpt : Option Nat := if isFraud then some fraudIndemnityCapCents else none
  let funding :=
    if isFraud then "land_titles_indemnity_fund_s90"
    else "land_registry_trading_fund_reimbursed_s84b"
  let cite :=
    if isFraud then
      "Cap. 585 ss. 84A, 85, 85C(1), 86, 86D, 90 (old s. 87 repealed by Ord. No. 40 of 2025 s. 83); L.N. 132 & 133 of 2026"
    else
      "Cap. 585 ss. 84B, 86A, 86D (old s. 87 repealed by Ord. No. 40 of 2025 s. 83); L.N. 132 of 2026"
  if !isEligible then
    let reason := if claimantCulpable then "claimant_fraud_or_lack_of_proper_care" else timeStatus
    {
      netLossCents := netLoss
      baselineWindowYears := baseYears
      baselineDeadline := baseDdl
      extensionOuterCap := outerCap
      withinBaseline := inBase
      withinOuterCap := inOuter
      timely := isTimely
      timelinessStatus := timeStatus
      eligible := false
      ineligibleReason := some reason
      indemnityCapCents := capOpt
      capApplied := false
      payableCents := 0
      uncompensatedExcessCents := netLoss
      provisionalPaymentAvailable := false
      fundingSource := funding
      citation := cite
    }
  else if isFraud then
    let capped := decide (netLoss > fraudIndemnityCapCents)
    let payable := if capped then fraudIndemnityCapCents else netLoss
    let excess := netLoss - payable
    {
      netLossCents := netLoss
      baselineWindowYears := baseYears
      baselineDeadline := baseDdl
      extensionOuterCap := outerCap
      withinBaseline := inBase
      withinOuterCap := inOuter
      timely := isTimely
      timelinessStatus := timeStatus
      eligible := true
      ineligibleReason := none
      indemnityCapCents := capOpt
      capApplied := capped
      payableCents := payable
      uncompensatedExcessCents := excess
      provisionalPaymentAvailable := decide (payable > 0)
      fundingSource := funding
      citation := cite
    }
  else
    {
      netLossCents := netLoss
      baselineWindowYears := baseYears
      baselineDeadline := baseDdl
      extensionOuterCap := outerCap
      withinBaseline := inBase
      withinOuterCap := inOuter
      timely := isTimely
      timelinessStatus := timeStatus
      eligible := true
      ineligibleReason := none
      indemnityCapCents := none
      capApplied := false
      payableCents := netLoss
      uncompensatedExcessCents := 0
      provisionalPaymentAvailable := decide (netLoss > 0)
      fundingSource := funding
      citation := cite
    }

/-! ## Mode 4: Land Titles Indemnity Fund Levy (0.014%, HK$7,000 Cap, L.N. 134 of 2026) -/

structure IndemnityLevyResult where
  assessedValueCents : Option Nat
  s9DefaultApplied : Bool
  s10ValuationApplied : Bool
  rawLevyFloorCents : Nat
  subCentRemainderPer100k : Nat
  capApplied : Bool
  levyCents : Nat
  capSavingCents : Nat
  citation : String
  deriving Repr, DecidableEq

def evalIndemnityLevy
    (kind : ConsiderationKind)
    (valueOpt : Option Nat) : IndemnityLevyResult :=
  match valueOpt with
  | none =>
    {
      assessedValueCents := none
      s9DefaultApplied := true
      s10ValuationApplied := false
      rawLevyFloorCents := levyCapCents
      subCentRemainderPer100k := 0
      capApplied := true
      levyCents := levyCapCents
      capSavingCents := 0
      citation := "Cap. 585 ss. 90, 100; Land Titles (Fees and Levies) Regulation (L.N. 134 of 2026) ss. 9, 10"
    }
  | some v =>
    let rawNum := v * levyRateNumerator
    let rawFloor := rawNum / levyRateDenominator
    let rem := rawNum % levyRateDenominator
    let capped := decide (rawNum > levyCapCents * levyRateDenominator)
    let levy := if capped then levyCapCents else rawFloor
    let saving := if rawFloor > levyCapCents then rawFloor - levyCapCents else 0
    let isS10 := kind == .noNominalOrUnascertainable
    let cite :=
      if isS10 then
        "Cap. 585 ss. 90, 100; Land Titles (Fees and Levies) Regulation (L.N. 134 of 2026) s. 10"
      else
        "Cap. 585 ss. 90, 100; Land Titles (Fees and Levies) Regulation (L.N. 134 of 2026)"
    {
      assessedValueCents := some v
      s9DefaultApplied := false
      s10ValuationApplied := isS10
      rawLevyFloorCents := rawFloor
      subCentRemainderPer100k := rem
      capApplied := capped
      levyCents := levy
      capSavingCents := saving
      citation := cite
    }

/-! ## Universal Kernel-Proved Invariant Theorems (`general_property`) -/

theorem pending_commencement_routes_to_cap128
    (grantDate : YMD) (kind : GrantKind) (term : Nat) :
    (evalRegimeRouting grantDate kind term none).qualifiesAsNewLand = false ∧
    (evalRegimeRouting grantDate kind term none).adversePossessionApplies = true := by
  simp [evalRegimeRouting]

theorem pre_commencement_grant_routes_to_cap128
    (grantDate commDate : YMD) (kind : GrantKind) (term : Nat)
    (hPre : grantDate.toKey < commDate.toKey) :
    (evalRegimeRouting grantDate kind term (some commDate)).qualifiesAsNewLand = false ∧
    (evalRegimeRouting grantDate kind term (some commDate)).adversePossessionApplies = true := by
  simp [evalRegimeRouting, hPre]

private theorem daysInMonth_le_31 (y m : Nat) : daysInMonth y m ≤ 31 := by
  unfold daysInMonth
  split <;> first | omega | (cases isLeapYear y <;> simp)

private theorem inclusiveYearsEnd_bounds
    (d : YMD) (yrs : Nat) (hM2 : d.month ≤ 12) (hD2 : d.day ≤ 31) :
    (inclusiveYearsEnd d yrs).year ≤ d.year + yrs ∧
    (inclusiveYearsEnd d yrs).month ≤ 12 ∧
    (inclusiveYearsEnd d yrs).day ≤ 31 := by
  unfold inclusiveYearsEnd prevDay
  dsimp only
  split
  · refine ⟨?_, ?_, ?_⟩ <;> dsimp only <;> omega
  · split
    · refine ⟨?_, ?_, ?_⟩ <;> dsimp only <;> omega
    · split
      · refine ⟨by dsimp only; omega, by dsimp only; omega, by dsimp only; exact daysInMonth_le_31 _ _⟩
      · refine ⟨?_, ?_, ?_⟩ <;> dsimp only <;> omega

theorem short_term_tenancy_le_7y_excluded
    (grantDate : YMD) (kind : GrantKind) (term : Nat) (commOpt : Option YMD)
    (hStt : term ≤ shortTermTenancyMaxYears) :
    (evalRegimeRouting grantDate kind term commOpt).qualifiesAsNewLand = false := by
  cases commOpt with
  | none => simp [evalRegimeRouting]
  | some commDate =>
    unfold evalRegimeRouting
    dsimp only
    have hDec : decide (term ≤ shortTermTenancyMaxYears) = true := decide_eq_true hStt
    rw [hDec]
    split <;> try rfl
    split <;> rfl

theorem lease_modification_never_new_land
    (grantDate : YMD) (term : Nat) (commOpt : Option YMD) :
    (evalRegimeRouting grantDate .leaseModificationOrExtension term commOpt).qualifiesAsNewLand = false := by
  cases commOpt with
  | none => simp [evalRegimeRouting]
  | some commDate =>
    unfold evalRegimeRouting
    dsimp only
    split <;> simp

theorem new_land_disapplies_cap347_and_cap128
    (grantDate : YMD) (kind : GrantKind) (term : Nat) (commOpt : Option YMD) :
    (evalRegimeRouting grantDate kind term commOpt).cap585Applies =
      !(evalRegimeRouting grantDate kind term commOpt).cap128Applies ∧
    (evalRegimeRouting grantDate kind term commOpt).adversePossessionApplies =
      !(evalRegimeRouting grantDate kind term commOpt).cap585Applies := by
  cases commOpt with
  | none => simp [evalRegimeRouting]
  | some commDate =>
    unfold evalRegimeRouting
    dsimp only
    split
    · simp
    · split
      · simp
      · split <;> simp

theorem bona_fide_purchaser_in_possession_bars_rectification
    (entryDate appDate : YMD) (cause : DefectCause) (claimantInnocent : Bool) :
    (evalRectification entryDate appDate cause true true true claimantInnocent).rectificationPermitted = false ∧
    (evalRectification entryDate appDate cause true true true claimantInnocent).currentOwnerIndefeasible = true := by
  unfold evalRectification
  dsimp only
  split <;> simp

theorem s83_expired_12y_bars_rectification_and_indemnity_route
    (entryDate appDate : YMD) (cause : DefectCause) (bf vc ip ci : Bool)
    (hExp : (addMonthsClamped entryDate (rectificationLimitYears * 12)).toKey < appDate.toKey) :
    (evalRectification entryDate appDate cause bf vc ip ci).rectificationPermitted = false ∧
    (evalRectification entryDate appDate cause bf vc ip ci).indemnityRouteTriggered = false := by
  unfold evalRectification
  dsimp only
  have hNotWithin : decide (appDate.toKey ≤ (addMonthsClamped entryDate (rectificationLimitYears * 12)).toKey) = false :=
    decide_eq_false (by omega)
  simp [hNotWithin]

theorem innocent_claimant_displaced_by_bfp_gets_indemnity_route
    (entryDate appDate : YMD) (cause : DefectCause)
    (hWithin : appDate.toKey ≤ (addMonthsClamped entryDate (rectificationLimitYears * 12)).toKey) :
    (evalRectification entryDate appDate cause true true true true).indemnityRouteTriggered = true ∧
    (evalRectification entryDate appDate cause true true true true).indemnityClaimantRole = some "dispossessed_former_owner" := by
  unfold evalRectification
  dsimp only
  have hW : decide (appDate.toKey ≤ (addMonthsClamped entryDate (rectificationLimitYears * 12)).toKey) = true :=
    decide_eq_true hWithin
  simp [hW]

theorem culpable_former_owner_no_indemnity_against_possessing_bfp
    (entryDate appDate : YMD) (cause : DefectCause) :
    (evalRectification entryDate appDate cause true true true false).indemnityRouteTriggered = false ∧
    (evalRectification entryDate appDate cause true true true false).indemnityClaimantRole = none := by
  unfold evalRectification
  dsimp only
  split <;> simp

theorem culpable_former_owner_still_rectifies_unprotected_holder
    (entryDate appDate : YMD) (cause : DefectCause) (bf vc ip : Bool)
    (hWithin : appDate.toKey ≤ (addMonthsClamped entryDate (rectificationLimitYears * 12)).toKey)
    (hUnprot : (bf && vc && ip) = false) :
    (evalRectification entryDate appDate cause bf vc ip false).rectificationPermitted = true := by
  unfold evalRectification
  dsimp only
  have hW : decide (appDate.toKey ≤ (addMonthsClamped entryDate (rectificationLimitYears * 12)).toKey) = true :=
    decide_eq_true hWithin
  rw [hW, hUnprot]
  cases (bf && vc && !ip) <;> simp

theorem displaced_non_possessing_bfp_gets_rectification_indemnity
    (entryDate appDate : YMD) (cause : DefectCause) (claimantInnocent : Bool)
    (hWithin : appDate.toKey ≤ (addMonthsClamped entryDate (rectificationLimitYears * 12)).toKey) :
    (evalRectification entryDate appDate cause true true false claimantInnocent).rectificationPermitted = true ∧
    (evalRectification entryDate appDate cause true true false claimantInnocent).indemnityRouteTriggered = true ∧
    (evalRectification entryDate appDate cause true true false claimantInnocent).indemnityClaimantRole = some "displaced_non_possessing_bfp" := by
  unfold evalRectification
  dsimp only
  have hW : decide (appDate.toKey ≤ (addMonthsClamped entryDate (rectificationLimitYears * 12)).toKey) = true :=
    decide_eq_true hWithin
  simp [hW]

theorem fraud_indemnity_never_exceeds_50m_cap
    (trig app : YMD) (loss rec : Nat) (culp ext : Bool) :
    (evalIndemnityClaim .fraudS84a .courtRectificationOrderS82 trig app loss rec culp ext).payableCents ≤
      fraudIndemnityCapCents := by
  unfold evalIndemnityClaim
  dsimp only
  cases hWb : decide (app.toKey ≤ (inclusiveYearsEnd trig baselineCourtOrderYears).toKey)
  · cases hWo : decide (app.toKey ≤ (addMonthsClamped trig (extensionOuterCapYears * 12)).toKey)
    · simp
    · cases ext
      · simp
      · cases culp
        · cases hCap : decide (loss - rec > fraudIndemnityCapCents)
          · simp
            have hLe : ¬ (loss - rec > fraudIndemnityCapCents) := of_decide_eq_false hCap
            omega
          · simp
        · simp
  · cases culp
    · cases hCap : decide (loss - rec > fraudIndemnityCapCents)
      · simp
        have hLe : ¬ (loss - rec > fraudIndemnityCapCents) := of_decide_eq_false hCap
        omega
      · simp
    · simp

theorem mo_indemnity_uncapped_when_eligible
    (trig app : YMD) (proc : ProceduralTrigger) (loss rec : Nat) (ext : Bool)
    (hElig : (evalIndemnityClaim .mistakeOrOmissionS84b proc trig app loss rec false ext).eligible = true) :
    (evalIndemnityClaim .mistakeOrOmissionS84b proc trig app loss rec false ext).payableCents = loss - rec ∧
    (evalIndemnityClaim .mistakeOrOmissionS84b proc trig app loss rec false ext).capApplied = false := by
  unfold evalIndemnityClaim at hElig ⊢
  cases proc with
  | courtRectificationOrderS82 =>
    dsimp only at hElig ⊢
    cases h1 : decide (app.toKey ≤ (inclusiveYearsEnd trig baselineCourtOrderYears).toKey)
    · rw [h1] at hElig
      cases h2 : decide (app.toKey ≤ (addMonthsClamped trig (extensionOuterCapYears * 12)).toKey)
      · rw [h2] at hElig
        simp at hElig
      · rw [h2] at hElig
        cases ext
        · simp at hElig
        · simp
    · simp
  | registrarRectificationS81OrGeneralMo =>
    dsimp only at hElig ⊢
    cases hW : decide (app.toKey ≤ (inclusiveYearsEnd trig generalMoYears).toKey)
    · rw [hW] at hElig
      simp at hElig
    · simp

theorem extension_cannot_override_6y_ceiling
    (cause : ClaimCause) (trig app : YMD) (loss rec : Nat) (culp ext : Bool)
    (hValid : trig.year ≥ 1900 ∧ trig.month ≥ 1 ∧ trig.month ≤ 12 ∧ trig.day ≥ 1 ∧ trig.day ≤ daysInMonth trig.year trig.month)
    (hPast : (addMonthsClamped trig (extensionOuterCapYears * 12)).toKey < app.toKey) :
    (evalIndemnityClaim cause .courtRectificationOrderS82 trig app loss rec culp ext).timely = false ∧
    (evalIndemnityClaim cause .courtRectificationOrderS82 trig app loss rec culp ext).payableCents = 0 := by
  have hOrder : (inclusiveYearsEnd trig baselineCourtOrderYears).toKey ≤
      (addMonthsClamped trig (extensionOuterCapYears * 12)).toKey := by
    rcases hValid with ⟨_hY, hM1, hM2, _hD1, hD2⟩
    have hDMax : daysInMonth trig.year trig.month ≤ 31 := daysInMonth_le_31 trig.year trig.month
    have hB := inclusiveYearsEnd_bounds trig baselineCourtOrderYears hM2 (by omega)
    rcases hB with ⟨hBaseYr, hBaseM, hBaseD⟩
    have hOuterYr : (addMonthsClamped trig (extensionOuterCapYears * 12)).year = trig.year + 6 := by
      unfold addMonthsClamped extensionOuterCapYears
      dsimp only
      omega
    have hBaseYr1 : (inclusiveYearsEnd trig baselineCourtOrderYears).year ≤ trig.year + 1 := hBaseYr
    unfold YMD.toKey
    omega
  have hWbFalse : decide (app.toKey ≤ (inclusiveYearsEnd trig baselineCourtOrderYears).toKey) = false :=
    decide_eq_false (by omega)
  have hWoFalse : decide (app.toKey ≤ (addMonthsClamped trig (extensionOuterCapYears * 12)).toKey) = false :=
    decide_eq_false (by omega)
  unfold evalIndemnityClaim
  simp [hWbFalse, hWoFalse]

theorem indemnity_payable_and_excess_partition_net_loss
    (cause : ClaimCause) (proc : ProceduralTrigger) (trig app : YMD)
    (loss rec : Nat) (culp ext : Bool) :
    (evalIndemnityClaim cause proc trig app loss rec culp ext).payableCents +
      (evalIndemnityClaim cause proc trig app loss rec culp ext).uncompensatedExcessCents =
      loss - rec := by
  unfold evalIndemnityClaim
  dsimp only
  cases proc <;> cases cause
  · cases h1 : decide (app.toKey ≤ (inclusiveYearsEnd trig baselineCourtOrderYears).toKey)
    · cases h2 : decide (app.toKey ≤ (addMonthsClamped trig (extensionOuterCapYears * 12)).toKey)
      · simp
      · cases ext
        · simp
        · cases culp
          · cases hC : decide (loss - rec > fraudIndemnityCapCents)
            · simp
            · simp
              have hGt : loss - rec > fraudIndemnityCapCents := of_decide_eq_true hC
              omega
          · simp
    · cases culp
      · cases hC : decide (loss - rec > fraudIndemnityCapCents)
        · simp
        · simp
          have hGt : loss - rec > fraudIndemnityCapCents := of_decide_eq_true hC
          omega
      · simp
  · cases h1 : decide (app.toKey ≤ (inclusiveYearsEnd trig baselineCourtOrderYears).toKey)
    · cases h2 : decide (app.toKey ≤ (addMonthsClamped trig (extensionOuterCapYears * 12)).toKey)
      · simp
      · cases ext
        · simp
        · cases culp <;> simp
    · cases culp <;> simp
  · cases hW : decide (app.toKey ≤ (inclusiveYearsEnd trig generalMoYears).toKey)
    · simp
    · cases culp
      · cases hC : decide (loss - rec > fraudIndemnityCapCents)
        · simp
        · simp
          have hGt : loss - rec > fraudIndemnityCapCents := of_decide_eq_true hC
          omega
      · simp
  · cases hW : decide (app.toKey ≤ (inclusiveYearsEnd trig generalMoYears).toKey)
    · simp
    · cases culp <;> simp

theorem indemnity_deadlines_ordered_1y_le_6y_le_12y
    (d : YMD)
    (hM1 : 1 ≤ d.month) (hM2 : d.month ≤ 12)
    (hD2 : d.day ≤ daysInMonth d.year d.month) :
    (inclusiveYearsEnd d baselineCourtOrderYears).toKey ≤
      (addMonthsClamped d (extensionOuterCapYears * 12)).toKey ∧
    (addMonthsClamped d (extensionOuterCapYears * 12)).toKey ≤
      (addMonthsClamped d (rectificationLimitYears * 12)).toKey := by
  have hDMax : daysInMonth d.year d.month ≤ 31 := daysInMonth_le_31 d.year d.month
  have hB := inclusiveYearsEnd_bounds d baselineCourtOrderYears hM2 (by omega)
  rcases hB with ⟨hBaseYr, hBaseM, hBaseD⟩
  have hBaseYr1 : (inclusiveYearsEnd d baselineCourtOrderYears).year ≤ d.year + 1 := hBaseYr
  have hOuterYr : (addMonthsClamped d (extensionOuterCapYears * 12)).year = d.year + 6 := by
    unfold addMonthsClamped extensionOuterCapYears
    dsimp only
    omega
  have hOuterM : (addMonthsClamped d (extensionOuterCapYears * 12)).month ≤ 12 := by
    unfold addMonthsClamped extensionOuterCapYears
    dsimp only
    omega
  have hOuterD : (addMonthsClamped d (extensionOuterCapYears * 12)).day ≤ 31 := by
    unfold addMonthsClamped extensionOuterCapYears
    dsimp only
    split
    · omega
    · exact daysInMonth_le_31 _ _
  have hRectYr : (addMonthsClamped d (rectificationLimitYears * 12)).year = d.year + 12 := by
    unfold addMonthsClamped rectificationLimitYears
    dsimp only
    omega
  unfold YMD.toKey
  omega

theorem zero_payable_never_provisional_payment
    (cause : ClaimCause) (proc : ProceduralTrigger) (trig app : YMD)
    (loss rec : Nat) (culp ext : Bool)
    (hZero : (evalIndemnityClaim cause proc trig app loss rec culp ext).payableCents = 0) :
    (evalIndemnityClaim cause proc trig app loss rec culp ext).provisionalPaymentAvailable = false := by
  unfold evalIndemnityClaim at hZero ⊢
  dsimp only at hZero ⊢
  cases proc <;> cases cause
  · cases h1 : decide (app.toKey ≤ (inclusiveYearsEnd trig baselineCourtOrderYears).toKey)
    · rw [h1] at hZero
      cases h2 : decide (app.toKey ≤ (addMonthsClamped trig (extensionOuterCapYears * 12)).toKey)
      · simp
      · rw [h2] at hZero
        cases ext
        · simp
        · cases culp
          · cases hC : decide (loss - rec > fraudIndemnityCapCents)
            · rw [hC] at hZero
              simp at hZero ⊢
              omega
            · rw [hC] at hZero
              simp [fraudIndemnityCapCents] at hZero
          · simp
    · rw [h1] at hZero
      cases culp
      · cases hC : decide (loss - rec > fraudIndemnityCapCents)
        · rw [hC] at hZero
          simp at hZero ⊢
          omega
        · rw [hC] at hZero
          simp [fraudIndemnityCapCents] at hZero
      · simp
  · cases h1 : decide (app.toKey ≤ (inclusiveYearsEnd trig baselineCourtOrderYears).toKey)
    · rw [h1] at hZero
      cases h2 : decide (app.toKey ≤ (addMonthsClamped trig (extensionOuterCapYears * 12)).toKey)
      · simp
      · rw [h2] at hZero
        cases ext
        · simp
        · cases culp
          · simp at hZero ⊢
            omega
          · simp
    · rw [h1] at hZero
      cases culp
      · simp at hZero ⊢
        omega
      · simp
  · cases hW : decide (app.toKey ≤ (inclusiveYearsEnd trig generalMoYears).toKey)
    · simp
    · rw [hW] at hZero
      cases culp
      · cases hC : decide (loss - rec > fraudIndemnityCapCents)
        · rw [hC] at hZero
          simp at hZero ⊢
          omega
        · rw [hC] at hZero
          simp [fraudIndemnityCapCents] at hZero
      · simp
  · cases hW : decide (app.toKey ≤ (inclusiveYearsEnd trig generalMoYears).toKey)
    · simp
    · rw [hW] at hZero
      cases culp
      · simp at hZero ⊢
        omega
      · simp

theorem levy_never_exceeds_7000_cap
    (kind : ConsiderationKind) (valOpt : Option Nat) :
    (evalIndemnityLevy kind valOpt).levyCents ≤ levyCapCents := by
  cases valOpt with
  | none => simp [evalIndemnityLevy]
  | some v =>
    unfold evalIndemnityLevy
    dsimp only
    cases hC : decide (v * levyRateNumerator > levyCapCents * levyRateDenominator)
    · simp only [Bool.false_eq_true, ↓reduceIte]
      have hNot : ¬ (v * levyRateNumerator > levyCapCents * levyRateDenominator) := of_decide_eq_false hC
      unfold levyRateNumerator levyCapCents levyRateDenominator at hNot ⊢
      omega
    · simp

theorem levy_monotone_in_monetary_consideration
    (v1 v2 : Nat) (hLe : v1 ≤ v2) :
    (evalIndemnityLevy .monetaryConsideration (some v1)).levyCents ≤
      (evalIndemnityLevy .monetaryConsideration (some v2)).levyCents := by
  unfold evalIndemnityLevy
  dsimp only
  unfold levyRateNumerator levyCapCents levyRateDenominator
  cases h1 : decide (v1 * 14 > 700000 * 100000)
  · simp only [Bool.false_eq_true, ↓reduceIte]
    have hNot1 : ¬ (v1 * 14 > 700000 * 100000) := of_decide_eq_false h1
    cases h2 : decide (v2 * 14 > 700000 * 100000)
    · simp only [Bool.false_eq_true, ↓reduceIte]
      exact Nat.div_le_div_right (Nat.mul_le_mul_right 14 hLe)
    · simp only [↓reduceIte]
      omega
  · have hGt1 : v1 * 14 > 700000 * 100000 := of_decide_eq_true h1
    have h2 : decide (v2 * 14 > 700000 * 100000) = true := decide_eq_true (by omega)
    simp [h2]

theorem levy_hits_exact_cap_at_or_above_50m
    (v : Nat) (hGe : v ≥ levyCapThresholdCents) :
    (evalIndemnityLevy .monetaryConsideration (some v)).levyCents = levyCapCents := by
  unfold levyCapThresholdCents at hGe
  unfold evalIndemnityLevy levyRateNumerator levyCapCents levyRateDenominator
  dsimp only
  cases hC : decide (v * 14 > 700000 * 100000)
  · simp only [Bool.false_eq_true, ↓reduceIte]
    have hNot : ¬ (v * 14 > 700000 * 100000) := of_decide_eq_false hC
    omega
  · simp

theorem levy_s10_valuation_matches_monetary_formula
    (v : Nat) :
    (evalIndemnityLevy .noNominalOrUnascertainable (some v)).levyCents =
      (evalIndemnityLevy .monetaryConsideration (some v)).levyCents := by
  simp [evalIndemnityLevy]

/-! ## CLI Command Dispatcher -/

/-- CLI entrypoint:
    - `regime_routing`: `<grant_date> <grant_kind> <lease_term_years> <comm_date_or_empty>`
    - `indefeasibility_rectification`: `<entry_date> <app_date> <defect_cause> <bona_fide> <val_cons> <in_poss> <claimant_innocent>`
    - `indemnity_claim`: `<claim_cause> <proc_trigger> <trigger_date> <app_date> <loss> <recovery> <culpable> <ext_granted>`
    - `indemnity_levy`: `<consideration_kind> <value_or_empty>`
-/
def runCap585Cli (args : List String) : IO UInt32 := do
  let res : Except String String :=
    match args with
    | ["regime_routing", grantDateStr, kindStr, termStr, commStr] => do
      let grantDate ← match parseIsoStrict grantDateStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO lease_grant_date: {grantDateStr}"
      let kind ← match parseGrantKind kindStr with
        | some k => .ok k
        | none => .error s!"Invalid grant_kind: {kindStr}"
      let term ← match parseNatStrict termStr with
        | some t =>
          if t ≥ 1 && t ≤ 999 then .ok t
          else .error s!"lease_term_years out of bounds [1, 999]: {termStr}"
        | none => .error s!"Invalid lease_term_years: {termStr}"
      let commOpt ←
        if commStr.isEmpty then
          .ok none
        else
          match parseIsoStrict commStr with
          | some cd =>
            if cd.toKey < subLegGazetteDate.toKey then
              .error s!"gazetted_commencement_date {commStr} cannot precede {subLegGazetteDateStr}"
            else
              .ok (some cd)
          | none => .error s!"Invalid strict ISO gazetted_commencement_date: {commStr}"
      let r := evalRegimeRouting grantDate kind term commOpt
      let covComplete := decide (grantDate.toKey ≤ coveredUntilDate.toKey)
      let tier := if covComplete then ltVerificationTier else ltTierStepDown
      let thms := if covComplete then routingTheorems else []
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr ltRuleId),
        ("mode", jStr Mode.regimeRouting.toSlug),
        ("verification_tier", jStr tier),
        ("lease_grant_date", jStr (formatDate grantDate)),
        ("grant_kind", jStr kind.toSlug),
        ("lease_term_years", jNat term),
        ("gazetted_commencement_date", jOptStr (commOpt.map formatDate)),
        ("commencement_status", jStr r.commencementStatus),
        ("ord40_2025_gazette_date", jStr ord40GazetteDateStr),
        ("subsidiary_legislation_gazette_date", jStr subLegGazetteDateStr),
        ("is_short_term_tenancy_s2", jBool r.isShortTermTenancy),
        ("qualifies_as_new_land", jBool r.qualifiesAsNewLand),
        ("governing_system", jStr r.governingSystem),
        ("cap585_title_register_applies", jBool r.cap585Applies),
        ("cap128_deeds_system_applies", jBool r.cap128Applies),
        ("adverse_possession_cap347_applies", jBool r.adversePossessionApplies),
        ("cap347_private_adverse_possession_years", jOptNat r.cap347Years),
        ("first_registration_applicant", jOptStr r.firstRegApplicant),
        ("exclusion_reason", jOptStr r.exclusionReason),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList thms),
        ("schedule_covered_until", jStr coveredUntilDateStr),
        ("schedule_coverage_complete", jBool covComplete)
      ])
    | ["indefeasibility_rectification", entryStr, appStr, causeStr, bfStr, vcStr, ipStr, ciStr] => do
      let entryDate ← match parseIsoStrict entryStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO entry_date: {entryStr}"
      let appDate ← match parseIsoStrict appStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO application_date: {appStr}"
      if appDate.toKey < entryDate.toKey then
        throw s!"application_date {appStr} cannot precede entry_date {entryStr}"
      let cause ← match parseDefectCause causeStr with
        | some c => .ok c
        | none => .error s!"Invalid defect_cause: {causeStr}"
      let bf ← match parseBoolStrict bfStr with
        | some b => .ok b
        | none => .error s!"Invalid current_owner_bona_fide: {bfStr}"
      let vc ← match parseBoolStrict vcStr with
        | some b => .ok b
        | none => .error s!"Invalid valuable_consideration_given: {vcStr}"
      let ip ← match parseBoolStrict ipStr with
        | some b => .ok b
        | none => .error s!"Invalid current_owner_in_possession: {ipStr}"
      let ci ← match parseBoolStrict ciStr with
        | some b => .ok b
        | none => .error s!"Invalid claimant_innocent: {ciStr}"
      let r := evalRectification entryDate appDate cause bf vc ip ci
      let covComplete := decide (appDate.toKey ≤ coveredUntilDate.toKey)
      let tier := if covComplete then ltVerificationTier else ltTierStepDown
      let thms := if covComplete then rectificationTheorems else []
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr ltRuleId),
        ("mode", jStr Mode.indefeasibilityRectification.toSlug),
        ("verification_tier", jStr tier),
        ("entry_date", jStr (formatDate entryDate)),
        ("application_date", jStr (formatDate appDate)),
        ("defect_cause", jStr cause.toSlug),
        ("current_owner_bona_fide", jBool bf),
        ("valuable_consideration_given", jBool vc),
        ("current_owner_in_possession", jBool ip),
        ("claimant_innocent", jBool ci),
        ("rectification_limit_years", jNat rectificationLimitYears),
        ("rectification_deadline_date", jStr (formatDate r.deadlineDate)),
        ("rectification_within_12y_s83", jBool r.within12y),
        ("mandatory_rectification_repealed", jBool true),
        ("current_owner_title_indefeasible", jBool r.currentOwnerIndefeasible),
        ("rectification_permitted", jBool r.rectificationPermitted),
        ("rectification_bar_reason", jOptStr r.barReason),
        ("indemnity_fund_route_triggered", jBool r.indemnityRouteTriggered),
        ("indemnity_section", jOptStr r.indemnitySection),
        ("indemnity_claimant_role", jOptStr r.indemnityClaimantRole),
        ("statutory_citation", jStr "Cap. 585 ss. 82, 83, 84A, 84B (as amended by Ord. No. 40 of 2025; old s. 82(3) mandatory rectification repealed)"),
        ("lean_theorems", jStrList thms),
        ("schedule_covered_until", jStr coveredUntilDateStr),
        ("schedule_coverage_complete", jBool covComplete)
      ])
    | ["indemnity_claim", causeStr, procStr, trigStr, appStr, lossStr, recStr, culpStr, extStr] => do
      let cause ← match parseClaimCause causeStr with
        | some c => .ok c
        | none => .error s!"Invalid claim_cause: {causeStr}"
      let proc ← match parseProceduralTrigger procStr with
        | some p => .ok p
        | none => .error s!"Invalid procedural_trigger: {procStr}"
      if cause == .fraudS84a && proc == .registrarRectificationS81OrGeneralMo then
        throw "registrar_rectification_s81_or_general_mo applies only to mistake_or_omission_s84b"
      let trigDate ← match parseIsoStrict trigStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO trigger_date: {trigStr}"
      let appDate ← match parseIsoStrict appStr with
        | some d => .ok d
        | none => .error s!"Invalid strict ISO application_date: {appStr}"
      if appDate.toKey < trigDate.toKey then
        throw s!"application_date {appStr} cannot precede trigger_date {trigStr}"
      let loss ← match parseNatStrict lossStr with
        | some n =>
          if n ≤ maxAmountCents then .ok n else .error s!"verified_loss_cents exceeds bound: {lossStr}"
        | none => .error s!"Invalid verified_loss_cents: {lossStr}"
      let recAmt ← match parseNatStrict recStr with
        | some n =>
          if n ≤ maxAmountCents then .ok n else .error s!"other_recovery_cents exceeds bound: {recStr}"
        | none => .error s!"Invalid other_recovery_cents: {recStr}"
      let culp ← match parseBoolStrict culpStr with
        | some b => .ok b
        | none => .error s!"Invalid claimant_fraud_or_lack_of_proper_care: {culpStr}"
      let ext ← match parseBoolStrict extStr with
        | some b => .ok b
        | none => .error s!"Invalid registrar_extension_granted: {extStr}"
      let r := evalIndemnityClaim cause proc trigDate appDate loss recAmt culp ext
      let covComplete := decide (appDate.toKey ≤ coveredUntilDate.toKey)
      let tier := if covComplete then ltVerificationTier else ltTierStepDown
      let thms := if covComplete then indemnityTheorems else []
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr ltRuleId),
        ("mode", jStr Mode.indemnityClaim.toSlug),
        ("verification_tier", jStr tier),
        ("claim_cause", jStr cause.toSlug),
        ("procedural_trigger", jStr proc.toSlug),
        ("trigger_date", jStr (formatDate trigDate)),
        ("application_date", jStr (formatDate appDate)),
        ("verified_loss_cents", jNat loss),
        ("other_recovery_cents", jNat recAmt),
        ("net_loss_cents", jNat r.netLossCents),
        ("claimant_fraud_or_lack_of_proper_care", jBool culp),
        ("registrar_extension_granted", jBool ext),
        ("baseline_window_years", jNat r.baselineWindowYears),
        ("baseline_deadline_date", jStr (formatDate r.baselineDeadline)),
        ("extension_outer_cap_date", jStr (formatDate r.extensionOuterCap)),
        ("within_baseline_window", jBool r.withinBaseline),
        ("within_extension_outer_cap", jBool r.withinOuterCap),
        ("claim_timely", jBool r.timely),
        ("timeliness_status", jStr r.timelinessStatus),
        ("registrar_decision_window_months", jNat registrarDecisionMonths),
        ("old_s87_repealed_by_ord40_2025", jBool true),
        ("eligible", jBool r.eligible),
        ("ineligible_reason", jOptStr r.ineligibleReason),
        ("indemnity_cap_cents", jOptNat r.indemnityCapCents),
        ("old_2004_fraud_cap_cents", jNat old2004FraudCapCents),
        ("cap_applied", jBool r.capApplied),
        ("payable_indemnity_cents", jNat r.payableCents),
        ("uncompensated_excess_cents", jNat r.uncompensatedExcessCents),
        ("provisional_payment_available_s86d", jBool r.provisionalPaymentAvailable),
        ("funding_source", jStr r.fundingSource),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList thms),
        ("schedule_covered_until", jStr coveredUntilDateStr),
        ("schedule_coverage_complete", jBool covComplete)
      ])
    | ["indemnity_levy", kindStr, valStr] => do
      let kind ← match parseConsiderationKind kindStr with
        | some k => .ok k
        | none => .error s!"Invalid consideration_kind: {kindStr}"
      let valOpt ←
        match kind with
        | .monetaryConsideration =>
          match parseNatStrict valStr with
          | some n =>
            if n ≥ 1 && n ≤ maxAmountCents then .ok (some n)
            else .error s!"consideration_cents out of bounds [1, {maxAmountCents}]: {valStr}"
          | none => .error s!"Invalid consideration_cents: {valStr}"
        | .noNominalOrUnascertainable =>
          if valStr.isEmpty then
            .ok none
          else
            match parseNatStrict valStr with
            | some n =>
              if n ≤ maxAmountCents then .ok (some n)
              else .error s!"registrar_determined_value_cents exceeds bound: {valStr}"
            | none => .error s!"Invalid registrar_determined_value_cents: {valStr}"
      let r := evalIndemnityLevy kind valOpt
      .ok (jObj [
        ("ok", jBool true),
        ("rule_id", jStr ltRuleId),
        ("mode", jStr Mode.indemnityLevy.toSlug),
        ("verification_tier", jStr ltVerificationTier),
        ("consideration_kind", jStr kind.toSlug),
        ("assessed_value_cents", jOptNat r.assessedValueCents),
        ("levy_rate_numerator", jNat levyRateNumerator),
        ("levy_rate_denominator", jNat levyRateDenominator),
        ("old_2004_proposed_rate_numerator", jNat old2004LevyRateNumerator),
        ("levy_cap_cents", jNat levyCapCents),
        ("levy_cap_threshold_cents", jNat levyCapThresholdCents),
        ("s9_default_max_levy_applied", jBool r.s9DefaultApplied),
        ("s10_registrar_valuation_applied", jBool r.s10ValuationApplied),
        ("refund_review_available_s10", jBool r.s9DefaultApplied),
        ("raw_levy_floor_cents", jNat r.rawLevyFloorCents),
        ("sub_cent_remainder_per_100k", jNat r.subCentRemainderPer100k),
        ("cap_applied", jBool r.capApplied),
        ("levy_cents", jNat r.levyCents),
        ("cap_saving_cents", jNat r.capSavingCents),
        ("statutory_citation", jStr r.citation),
        ("lean_theorems", jStrList levyTheorems)
      ])
    | _ =>
      .error "Usage: hk-rules cap585-land-titles <regime_routing|indefeasibility_rectification|indemnity_claim|indemnity_levy> <args...>"
  match res with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap585-land-titles", runCap585Cli)
]

end HKRules.Rules.Cap585.LandTitlesNewLand2026
