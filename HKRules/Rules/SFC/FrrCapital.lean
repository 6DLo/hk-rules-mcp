/-
  HKRules.Rules.SFC.FrrCapital
  Clean-room formalization of Securities and Futures (Financial Resources) Rules
  (Cap. 571N) ss.2, 4, 5, 6, 55 & Schedule 1 and Securities and Futures Ordinance
  (Cap. 571) s.146 (`hk_sfc_frr_capital_eval`):
  - Supported Regulated Activities Types 1, 4, and 9 with canonical sorted deduplication
  - Type 1 sub-regimes (`standard`, `introducing_agent_or_trader_no_client_assets`,
    `margin_financing_or_private_ofc_custodian`) and client-asset condition tiers
  - Maximum (non-additive) floor aggregation across held Regulated Activities
  - Variable Required Liquid Capital `ceil(5% * adjusted_liabilities_cents)` vs. Schedule 1 fixed floor
  - Signed `Int` liquid capital & excess/deficit liquid capital (exact integer HKD cents, zero Nat underflow)
  - Cap. 571 s.146 / Cap. 571N s.55 120% early-warning notification buffer & breach flag
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.SFC.FrrCapital

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `hk_rules_mcp/rules/cap571n_sfc_frr.py`. -/
def frrRuleId : String := "sfc.cap571n.frr_capital_floors"

/-- Verification tier emitted by the Lean 4 proved engine. -/
def frrVerificationTier : String := "tier3_lean4_proved"

/-- Maximum raw list length accepted for `regulated_activities` (`1..9`). -/
def maxRaItems : Nat := 9

/-- Symmetric signed bound (`10^15` cents) for `liquid_capital_cents`. -/
def signedLiquidCapitalBound : Int := 1000000000000000

/-- Cap. 571N Schedule 1 Type 1 introducing agent / trader (no client assets) paid-up floor (`HK$0`). -/
def type1IntroducingPaidUpFloorCents : Cents := 0

/-- Cap. 571N Schedule 1 Type 1 standard dealing in securities paid-up floor (`HK$5,000,000`). -/
def type1StandardPaidUpFloorCents : Cents := 500000000

/-- Cap. 571N Schedule 1 Type 1 securities margin financing / private OFC custodian paid-up floor (`HK$10,000,000`). -/
def type1MarginOrOfcCustodianPaidUpFloorCents : Cents := 1000000000

/-- Cap. 571N Schedule 1 Type 4 / Type 9 paid-up floor subject to no-client-assets condition (`HK$0`). -/
def ra4Or9NoClientAssetsPaidUpFloorCents : Cents := 0

/-- Cap. 571N Schedule 1 Type 4 / Type 9 paid-up floor when holding client assets (`HK$5,000,000`). -/
def ra4Or9HoldsClientAssetsPaidUpFloorCents : Cents := 500000000

/-- Cap. 571N Schedule 1 Type 1 introducing agent / trader (no client assets) fixed RLC floor (`HK$500,000`). -/
def type1IntroducingFixedLiquidFloorCents : Cents := 50000000

/-- Cap. 571N Schedule 1 Type 1 standard or margin financing fixed RLC floor (`HK$3,000,000`). -/
def type1StandardOrMarginFixedLiquidFloorCents : Cents := 300000000

/-- Cap. 571N Schedule 1 Type 4 / Type 9 fixed RLC floor subject to no-client-assets condition (`HK$100,000`). -/
def ra4Or9NoClientAssetsFixedLiquidFloorCents : Cents := 10000000

/-- Cap. 571N Schedule 1 Type 4 / Type 9 fixed RLC floor when holding client assets (`HK$3,000,000`). -/
def ra4Or9HoldsClientAssetsFixedLiquidFloorCents : Cents := 300000000

/-- Supported SFC Regulated Activities under Cap. 571 Schedule 5 / Cap. 571N Schedule 1. -/
inductive RegulatedActivity where
  | ra1
  | ra4
  | ra9
  deriving Repr, DecidableEq

/-- Integer SFC Regulated Activity code (`1`, `4`, or `9`). -/
def RegulatedActivity.toCode : RegulatedActivity → Nat
  | .ra1 => 1
  | .ra4 => 4
  | .ra9 => 9

/-- JSON object key for `per_ra_floors` (`"1"`, `"4"`, or `"9"`). -/
def RegulatedActivity.toKey : RegulatedActivity → String
  | .ra1 => "1"
  | .ra4 => "4"
  | .ra9 => "9"

/-- Parse an integer SFC Regulated Activity code (`1`, `4`, `9`). -/
def parseRegulatedActivityCode (n : Nat) : Option RegulatedActivity :=
  match n with
  | 1 => some .ra1
  | 4 => some .ra4
  | 9 => some .ra9
  | _ => none

/-- Parse a trimmed string token into `Option RegulatedActivity`. -/
def parseRegulatedActivityToken (s : String) : Option RegulatedActivity :=
  match String.toNat? s.trimAscii.toString with
  | some n => parseRegulatedActivityCode n
  | none => none

/-- Canonical sorted deduplication of a Regulated Activity list in `[1, 4, 9]` ascending order. -/
def normalizeRegulatedActivities (ras : List RegulatedActivity) : List RegulatedActivity :=
  (if .ra1 ∈ ras then [.ra1] else []) ++
  (if .ra4 ∈ ras then [.ra4] else []) ++
  (if .ra9 ∈ ras then [.ra9] else [])

/-- Type 1 (Dealing in Securities) sub-regime under Cap. 571N Schedule 1. -/
inductive Type1Mode where
  | standard
  | introducingAgentOrTraderNoClientAssets
  | marginFinancingOrPrivateOfcCustodian
  deriving Repr, DecidableEq

/-- Wire slug matching `TYPE1_MODES` in `hk_rules_mcp/rules/cap571n_sfc_frr.py`. -/
def Type1Mode.toSlug : Type1Mode → String
  | .standard => "standard"
  | .introducingAgentOrTraderNoClientAssets => "introducing_agent_or_trader_no_client_assets"
  | .marginFinancingOrPrivateOfcCustodian => "margin_financing_or_private_ofc_custodian"

/-- Parse wire slug into `Option Type1Mode`. -/
def parseType1Mode (s : String) : Option Type1Mode :=
  match s.trimAscii.toString with
  | "standard" => some .standard
  | "introducing_agent_or_trader_no_client_assets" => some .introducingAgentOrTraderNoClientAssets
  | "margin_financing_or_private_ofc_custodian" => some .marginFinancingOrPrivateOfcCustodian
  | _ => none

/-- Per-Regulated-Activity Schedule 1 capital floor pair in exact HKD cents. -/
structure RaFloor where
  paidUpCapitalCents : Cents
  fixedLiquidCapitalFloorCents : Cents
  deriving Repr, DecidableEq

/-- Exact Schedule 1 paid-up share capital and fixed liquid capital floor for a single Regulated Activity. -/
def floorForRa (ra : RegulatedActivity) (holdsClientAssets : Bool) (type1Mode : Type1Mode) : RaFloor :=
  match ra with
  | .ra1 =>
    match type1Mode with
    | .introducingAgentOrTraderNoClientAssets =>
      { paidUpCapitalCents := type1IntroducingPaidUpFloorCents
        fixedLiquidCapitalFloorCents := type1IntroducingFixedLiquidFloorCents }
    | .marginFinancingOrPrivateOfcCustodian =>
      { paidUpCapitalCents := type1MarginOrOfcCustodianPaidUpFloorCents
        fixedLiquidCapitalFloorCents := type1StandardOrMarginFixedLiquidFloorCents }
    | .standard =>
      { paidUpCapitalCents := type1StandardPaidUpFloorCents
        fixedLiquidCapitalFloorCents := type1StandardOrMarginFixedLiquidFloorCents }
  | .ra4 | .ra9 =>
    if holdsClientAssets then
      { paidUpCapitalCents := ra4Or9HoldsClientAssetsPaidUpFloorCents
        fixedLiquidCapitalFloorCents := ra4Or9HoldsClientAssetsFixedLiquidFloorCents }
    else
      { paidUpCapitalCents := ra4Or9NoClientAssetsPaidUpFloorCents
        fixedLiquidCapitalFloorCents := ra4Or9NoClientAssetsFixedLiquidFloorCents }

/-- Maximum of a non-negative cent function across a list of Regulated Activities (`0` on `[]`). -/
def maxAcrossRas (f : RegulatedActivity → Cents) (ras : List RegulatedActivity) : Cents :=
  ras.foldr (fun ra acc => Nat.max (f ra) acc) 0

/-- Cap. 571N s.5 & Schedule 1 aggregate required paid-up share capital (`max` across held RAs). -/
def evalRequiredPaidUpCapitalCents
    (ras : List RegulatedActivity)
    (holdsClientAssets : Bool)
    (type1Mode : Type1Mode) : Cents :=
  maxAcrossRas
    (fun ra => (floorForRa ra holdsClientAssets type1Mode).paidUpCapitalCents)
    (normalizeRegulatedActivities ras)

/-- Cap. 571N s.6 & Schedule 1 aggregate fixed Required Liquid Capital floor (`max` across held RAs). -/
def evalFixedLiquidCapitalFloorCents
    (ras : List RegulatedActivity)
    (holdsClientAssets : Bool)
    (type1Mode : Type1Mode) : Cents :=
  maxAcrossRas
    (fun ra => (floorForRa ra holdsClientAssets type1Mode).fixedLiquidCapitalFloorCents)
    (normalizeRegulatedActivities ras)

/-- Cap. 571N ss.2, 4, 6 variable Required Liquid Capital: `ceil(5% * adjustedLiabilitiesCents)`. -/
def variableRequiredLiquidCapitalCents (adjLiab : Cents) : Cents :=
  (5 * adjLiab + 99) / 100

/-- Cap. 571N ss.4, 6 Required Liquid Capital (`max` of Schedule 1 fixed floor and 5% variable RLC). -/
def evalRequiredLiquidCapitalCents (fixedFloor variableRlc : Cents) : Cents :=
  Nat.max fixedFloor variableRlc

/-- Governing basis slug for Required Liquid Capital (`variable` wins strictly above `fixedFloor`). -/
def evalGoverningLiquidCapitalBasis (fixedFloor variableRlc : Cents) : String :=
  if variableRlc > fixedFloor then
    "variable_5pct_adjusted_liabilities"
  else
    "fixed_schedule1_floor"

/-- Cap. 571 s.146 / Cap. 571N s.55 120% early-warning notification ceiling threshold: `ceil(120% * rlc)`. -/
def notificationThreshold120pctCents (rlc : Cents) : Cents :=
  (6 * rlc + 4) / 5

/-- Input bundle for Cap. 571N SFC Financial Resources Rules capital evaluation. -/
structure SfcFrrInput where
  regulatedActivities : List RegulatedActivity
  holdsClientAssets : Bool
  type1Mode : Type1Mode := .standard
  paidUpShareCapitalCents : Cents
  liquidCapitalCents : Int
  adjustedLiabilitiesCents : Cents
  evaluationDate : YMD := { year := 2026, month := 12, day := 14 }
  deriving Repr, DecidableEq

/-- Validate domain invariants matching `eval_sfc_frr_capital` in `hk_rules_mcp/rules/cap571n_sfc_frr.py`. -/
def validateSfcFrrInput (inp : SfcFrrInput) : Except String Unit :=
  if inp.regulatedActivities.isEmpty || inp.regulatedActivities.length > maxRaItems then
    .error s!"Field 'regulated_activities' must be a list of 1..{maxRaItems} integers."
  else if inp.type1Mode == .introducingAgentOrTraderNoClientAssets && inp.holdsClientAssets then
    .error "type1_mode 'introducing_agent_or_trader_no_client_assets' cannot be combined with holds_client_assets=True."
  else if decide (inp.liquidCapitalCents < -signedLiquidCapitalBound) ||
      decide (inp.liquidCapitalCents > signedLiquidCapitalBound) then
    .error "liquid_capital_cents out of signed integer bounds."
  else
    .ok ()

/-- Deterministic evaluation output matching `eval_sfc_frr_capital` in `hk_rules_mcp/rules/cap571n_sfc_frr.py`. -/
structure SfcFrrResult where
  evaluationDate : YMD
  regulatedActivities : List RegulatedActivity
  holdsClientAssets : Bool
  type1Mode : Type1Mode
  perRaFloors : List (RegulatedActivity × RaFloor)
  requiredPaidUpCapitalCents : Cents
  fixedLiquidCapitalFloorCents : Cents
  variableRequiredLiquidCapitalCents : Cents
  requiredLiquidCapitalCents : Cents
  governingLiquidCapitalBasis : String
  notificationThreshold120pctCents : Cents
  excessLiquidCapitalCents : Int
  paidUpCapitalCompliant : Bool
  liquidCapitalCompliant : Bool
  overallFrrCompliant : Bool
  sfc120pctNotificationTriggered : Bool
  sfcBreachCessationOrNoticeRequired : Bool
  deriving Repr, DecidableEq

/-- Evaluate Cap. 571N paid-up capital floors, Required Liquid Capital, and s.55 120% notification status. -/
def evalSfcFrrCapital (inp : SfcFrrInput) : SfcFrrResult :=
  let normRas := normalizeRegulatedActivities inp.regulatedActivities
  let perRa := normRas.map (fun ra => (ra, floorForRa ra inp.holdsClientAssets inp.type1Mode))
  let reqPaidUp := evalRequiredPaidUpCapitalCents inp.regulatedActivities inp.holdsClientAssets inp.type1Mode
  let fixedFloor := evalFixedLiquidCapitalFloorCents inp.regulatedActivities inp.holdsClientAssets inp.type1Mode
  let varRlc := variableRequiredLiquidCapitalCents inp.adjustedLiabilitiesCents
  let rlc := evalRequiredLiquidCapitalCents fixedFloor varRlc
  let basis := evalGoverningLiquidCapitalBasis fixedFloor varRlc
  let notifThresh := notificationThreshold120pctCents rlc
  let excessLc : Int := inp.liquidCapitalCents - Int.ofNat rlc
  let paidUpOk := decide (reqPaidUp ≤ inp.paidUpShareCapitalCents)
  let liquidOk := decide (Int.ofNat rlc ≤ inp.liquidCapitalCents)
  let overallOk := paidUpOk && liquidOk
  let notif120 := decide (5 * inp.liquidCapitalCents < 6 * Int.ofNat rlc)
  let breachNotice := !overallOk
  {
    evaluationDate := inp.evaluationDate
    regulatedActivities := normRas
    holdsClientAssets := inp.holdsClientAssets
    type1Mode := inp.type1Mode
    perRaFloors := perRa
    requiredPaidUpCapitalCents := reqPaidUp
    fixedLiquidCapitalFloorCents := fixedFloor
    variableRequiredLiquidCapitalCents := varRlc
    requiredLiquidCapitalCents := rlc
    governingLiquidCapitalBasis := basis
    notificationThreshold120pctCents := notifThresh
    excessLiquidCapitalCents := excessLc
    paidUpCapitalCompliant := paidUpOk
    liquidCapitalCompliant := liquidOk
    overallFrrCompliant := overallOk
    sfc120pctNotificationTriggered := notif120
    sfcBreachCessationOrNoticeRequired := breachNotice
  }

/-! ## Private Helper Lemmas -/

private theorem mem_normalizeRegulatedActivities_iff
    (ra : RegulatedActivity)
    (ras : List RegulatedActivity) :
    ra ∈ normalizeRegulatedActivities ras ↔ ra ∈ ras := by
  cases ra <;>
    by_cases h1 : RegulatedActivity.ra1 ∈ ras <;>
    by_cases h4 : RegulatedActivity.ra4 ∈ ras <;>
    by_cases h9 : RegulatedActivity.ra9 ∈ ras <;>
    simp [normalizeRegulatedActivities, h1, h4, h9]

private theorem normalizeRegulatedActivities_ne_nil
    {ras : List RegulatedActivity}
    (h : ras ≠ []) :
    normalizeRegulatedActivities ras ≠ [] := by
  match ras with
  | [] => exact absurd rfl h
  | ra :: rest =>
    intro hNil
    have hMem : ra ∈ normalizeRegulatedActivities (ra :: rest) :=
      (mem_normalizeRegulatedActivities_iff ra (ra :: rest)).mpr (List.mem_cons_self ..)
    rw [hNil] at hMem
    cases hMem

private theorem le_maxAcrossRas_of_mem
    (f : RegulatedActivity → Cents)
    {ra : RegulatedActivity}
    {l : List RegulatedActivity}
    (h : ra ∈ l) :
    f ra ≤ maxAcrossRas f l := by
  induction l with
  | nil => cases h
  | cons hd tl ih =>
    simp only [maxAcrossRas, List.foldr_cons]
    cases h with
    | head => exact Nat.le_max_left (f ra) _
    | tail _ hTl => exact Nat.le_trans (ih hTl) (Nat.le_max_right (f hd) _)

private theorem maxAcrossRas_le_of_forall
    (f : RegulatedActivity → Cents)
    (l : List RegulatedActivity)
    (m : Cents)
    (h : ∀ ra ∈ l, f ra ≤ m) :
    maxAcrossRas f l ≤ m := by
  induction l with
  | nil => exact Nat.zero_le m
  | cons hd tl ih =>
    simp only [maxAcrossRas, List.foldr_cons]
    exact Nat.max_le.mpr
      ⟨h hd (List.mem_cons_self ..), ih (fun ra hMem => h ra (List.mem_cons_of_mem hd hMem))⟩

private theorem maxAcrossRas_mono_subset
    (f : RegulatedActivity → Cents)
    {l1 l2 : List RegulatedActivity}
    (hSub : ∀ ra ∈ l1, ra ∈ l2) :
    maxAcrossRas f l1 ≤ maxAcrossRas f l2 :=
  maxAcrossRas_le_of_forall f l1 (maxAcrossRas f l2) (fun ra h1 =>
    le_maxAcrossRas_of_mem f (hSub ra h1))

private theorem max_zero_right_cents (c : Cents) : Nat.max c 0 = c :=
  Nat.max_eq_left (Nat.zero_le c)

/-! ## Public Statutory Theorems (Exact 5 Theorem Surface) -/

/--
  Theorem 1 (`frr_multi_ra_floors_monotone_under_superset`):
  Adding Regulated Activities (`∀ ra ∈ ras1, ra ∈ ras2`, both non-empty) preserves non-emptiness
  after normalization and never lowers `requiredPaidUpCapitalCents`, `fixedLiquidCapitalFloorCents`,
  or `requiredLiquidCapitalCents`.
-/
theorem frr_multi_ra_floors_monotone_under_superset
    (inp : SfcFrrInput)
    (ras1 ras2 : List RegulatedActivity)
    (hNonEmpty1 : ras1 ≠ [])
    (hNonEmpty2 : ras2 ≠ [])
    (hSub : ∀ ra ∈ ras1, ra ∈ ras2) :
    let r1 := evalSfcFrrCapital { inp with regulatedActivities := ras1 }
    let r2 := evalSfcFrrCapital { inp with regulatedActivities := ras2 }
    r1.regulatedActivities ≠ [] ∧
      r2.regulatedActivities ≠ [] ∧
      r1.requiredPaidUpCapitalCents ≤ r2.requiredPaidUpCapitalCents ∧
      r1.fixedLiquidCapitalFloorCents ≤ r2.fixedLiquidCapitalFloorCents ∧
      r1.requiredLiquidCapitalCents ≤ r2.requiredLiquidCapitalCents := by
  have hNormSub : ∀ ra ∈ normalizeRegulatedActivities ras1, ra ∈ normalizeRegulatedActivities ras2 := by
    intro ra hMem1
    have hIn1 : ra ∈ ras1 := (mem_normalizeRegulatedActivities_iff ra ras1).mp hMem1
    exact (mem_normalizeRegulatedActivities_iff ra ras2).mpr (hSub ra hIn1)
  have hPaidUp :
      evalRequiredPaidUpCapitalCents ras1 inp.holdsClientAssets inp.type1Mode ≤
        evalRequiredPaidUpCapitalCents ras2 inp.holdsClientAssets inp.type1Mode :=
    maxAcrossRas_mono_subset
      (fun ra => (floorForRa ra inp.holdsClientAssets inp.type1Mode).paidUpCapitalCents)
      hNormSub
  have hFixed :
      evalFixedLiquidCapitalFloorCents ras1 inp.holdsClientAssets inp.type1Mode ≤
        evalFixedLiquidCapitalFloorCents ras2 inp.holdsClientAssets inp.type1Mode :=
    maxAcrossRas_mono_subset
      (fun ra => (floorForRa ra inp.holdsClientAssets inp.type1Mode).fixedLiquidCapitalFloorCents)
      hNormSub
  have hRlc :
      evalRequiredLiquidCapitalCents
        (evalFixedLiquidCapitalFloorCents ras1 inp.holdsClientAssets inp.type1Mode)
        (variableRequiredLiquidCapitalCents inp.adjustedLiabilitiesCents) ≤
      evalRequiredLiquidCapitalCents
        (evalFixedLiquidCapitalFloorCents ras2 inp.holdsClientAssets inp.type1Mode)
        (variableRequiredLiquidCapitalCents inp.adjustedLiabilitiesCents) := by
    unfold evalRequiredLiquidCapitalCents
    exact Nat.max_le.mpr
      ⟨Nat.le_trans hFixed (Nat.le_max_left _ _), Nat.le_max_right _ _⟩
  exact ⟨
    normalizeRegulatedActivities_ne_nil hNonEmpty1,
    normalizeRegulatedActivities_ne_nil hNonEmpty2,
    hPaidUp,
    hFixed,
    hRlc
  ⟩

/--
  Theorem 2 (`frr_variable_5pct_rlc_monotone_and_dominates_fixed_floor`):
  `variableRequiredLiquidCapitalCents` (`ceil(5% * adjustedLiabilitiesCents)`) is monotonically
  non-decreasing in `adjustedLiabilitiesCents`, and `requiredLiquidCapitalCents` dominates both
  `fixedLiquidCapitalFloorCents` and `variableRequiredLiquidCapitalCents`.
-/
theorem frr_variable_5pct_rlc_monotone_and_dominates_fixed_floor
    (inp : SfcFrrInput)
    {adj1 adj2 : Cents}
    (hAdj : adj1 ≤ adj2) :
    let r := evalSfcFrrCapital inp
    variableRequiredLiquidCapitalCents adj1 ≤ variableRequiredLiquidCapitalCents adj2 ∧
      r.requiredLiquidCapitalCents ≥ r.fixedLiquidCapitalFloorCents ∧
      r.requiredLiquidCapitalCents ≥ r.variableRequiredLiquidCapitalCents := by
  have hVarMono : variableRequiredLiquidCapitalCents adj1 ≤ variableRequiredLiquidCapitalCents adj2 := by
    unfold variableRequiredLiquidCapitalCents
    have hAdd : 5 * adj1 + 99 ≤ 5 * adj2 + 99 := Nat.add_le_add_right (Nat.mul_le_mul_left 5 hAdj) 99
    exact Nat.div_le_div_right hAdd
  dsimp [evalSfcFrrCapital, evalRequiredLiquidCapitalCents]
  exact ⟨hVarMono, Nat.le_max_left _ _, Nat.le_max_right _ _⟩

/--
  Theorem 3 (`frr_no_client_assets_lowers_ra4_ra9_fixed_floor_to_100k`):
  For standalone Type 4 or Type 9, the no-client-assets licensing condition (`holdsClientAssets = false`)
  yields `requiredPaidUpCapitalCents = 0` and `fixedLiquidCapitalFloorCents = 10000000` (`HK$100,000`),
  strictly below `holdsClientAssets = true` (`500000000` paid-up / `300000000` fixed liquid floor).
-/
theorem frr_no_client_assets_lowers_ra4_ra9_fixed_floor_to_100k
    (inp : SfcFrrInput)
    (ra : RegulatedActivity)
    (hRa : ra = .ra4 ∨ ra = .ra9) :
    let rNo := evalSfcFrrCapital { inp with regulatedActivities := [ra], holdsClientAssets := false }
    let rYes := evalSfcFrrCapital { inp with regulatedActivities := [ra], holdsClientAssets := true }
    rNo.requiredPaidUpCapitalCents = 0 ∧
      rNo.fixedLiquidCapitalFloorCents = 10000000 ∧
      rYes.requiredPaidUpCapitalCents = 500000000 ∧
      rYes.fixedLiquidCapitalFloorCents = 300000000 ∧
      rNo.requiredPaidUpCapitalCents < rYes.requiredPaidUpCapitalCents ∧
      rNo.fixedLiquidCapitalFloorCents < rYes.fixedLiquidCapitalFloorCents := by
  have hNorm : normalizeRegulatedActivities [ra] = [ra] := by
    rcases hRa with rfl | rfl <;> rfl
  have hFloorNo :
      floorForRa ra false inp.type1Mode =
        { paidUpCapitalCents := 0, fixedLiquidCapitalFloorCents := 10000000 } := by
    rcases hRa with rfl | rfl <;> rfl
  have hFloorYes :
      floorForRa ra true inp.type1Mode =
        { paidUpCapitalCents := 500000000, fixedLiquidCapitalFloorCents := 300000000 } := by
    rcases hRa with rfl | rfl <;> rfl
  dsimp [evalSfcFrrCapital, evalRequiredPaidUpCapitalCents, evalFixedLiquidCapitalFloorCents]
  rw [hNorm]
  dsimp [maxAcrossRas]
  rw [max_zero_right_cents, max_zero_right_cents, max_zero_right_cents, max_zero_right_cents]
  rw [hFloorNo, hFloorYes]
  dsimp
  refine ⟨rfl, rfl, rfl, rfl, ?_, ?_⟩
  · decide
  · decide

/--
  Theorem 4 (`frr_s55_120pct_early_warning_buffer_strictly_between_breach_and_safe`):
  Whenever `requiredLiquidCapitalCents > 0`:
  1. In the Cap. 571N s.55 early-warning zone (`rlc ≤ liquidCapitalCents` and
     `5 * liquidCapitalCents < 6 * rlc`), the firm remains liquid-capital compliant
     (`liquidCapitalCompliant = true`) while `sfc120pctNotificationTriggered = true`.
  2. Below 100% RLC (`liquidCapitalCents < rlc`), `liquidCapitalCompliant = false` and
     `sfc120pctNotificationTriggered = true`.
-/
theorem frr_s55_120pct_early_warning_buffer_strictly_between_breach_and_safe
    (inp : SfcFrrInput)
    (hPos : (evalSfcFrrCapital inp).requiredLiquidCapitalCents > 0) :
    let r := evalSfcFrrCapital inp
    ((Int.ofNat r.requiredLiquidCapitalCents ≤ inp.liquidCapitalCents ∧
        5 * inp.liquidCapitalCents < 6 * Int.ofNat r.requiredLiquidCapitalCents) →
      (r.liquidCapitalCompliant = true ∧ r.sfc120pctNotificationTriggered = true)) ∧
    (inp.liquidCapitalCents < Int.ofNat r.requiredLiquidCapitalCents →
      (r.liquidCapitalCompliant = false ∧ r.sfc120pctNotificationTriggered = true)) := by
  have hPosInt : (0 : Int) < Int.ofNat (evalSfcFrrCapital inp).requiredLiquidCapitalCents :=
    Int.ofNat_lt.mpr hPos
  constructor
  · intro ⟨hGe, hLt120⟩
    exact ⟨decide_eq_true hGe, decide_eq_true hLt120⟩
  · intro hBreach
    have hNotGe : ¬ (Int.ofNat (evalSfcFrrCapital inp).requiredLiquidCapitalCents ≤ inp.liquidCapitalCents) := by
      omega
    have hLt120 : 5 * inp.liquidCapitalCents < 6 * Int.ofNat (evalSfcFrrCapital inp).requiredLiquidCapitalCents := by
      have _ := hPosInt
      omega
    exact ⟨decide_eq_false hNotGe, decide_eq_true hLt120⟩

/--
  Theorem 5 (`frr_excess_liquid_capital_sign_characterizes_compliance`):
  Liquid capital compliance holds if and only if signed `excessLiquidCapitalCents` is non-negative
  (`0 ≤ excessLiquidCapitalCents`), and `sfcBreachCessationOrNoticeRequired` is the exact boolean
  negation of `overallFrrCompliant`.
-/
theorem frr_excess_liquid_capital_sign_characterizes_compliance (inp : SfcFrrInput) :
    let r := evalSfcFrrCapital inp
    (r.liquidCapitalCompliant = true ↔ 0 ≤ r.excessLiquidCapitalCents) ∧
      r.sfcBreachCessationOrNoticeRequired = !r.overallFrrCompliant := by
  dsimp [evalSfcFrrCapital]
  refine ⟨?_, rfl⟩
  rw [decide_eq_true_eq]
  constructor <;> intro h <;> omega

/-! ## CLI & JSON Proof-Carrying Receipt Serializer -/

/-- Serialize a signed integer (`Int`) deterministically as a JSON number literal. -/
def jInt (z : Int) : String :=
  match z with
  | .ofNat n => jNat n
  | .negSucc n => "-" ++ jNat (n + 1)

private def parseNatCli (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseSignedIntCli (label s : String) : Except String Int :=
  let t := s.trimAscii.toString
  match t.splitOn "-" with
  | ["", magStr] =>
    if magStr.isEmpty then
      .error s!"Invalid signed integer for {label}: {s}"
    else
      match String.toNat? magStr with
      | some n => .ok (-(Int.ofNat n))
      | none => .error s!"Invalid signed integer for {label}: {s}"
  | [magStr] =>
    if magStr.isEmpty then
      .error s!"Invalid signed integer for {label}: {s}"
    else
      match String.toNat? magStr with
      | some n => .ok (Int.ofNat n)
      | none => .error s!"Invalid signed integer for {label}: {s}"
  | _ => .error s!"Invalid signed integer for {label}: {s}"

private def parseBool01Cli (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def parseIsoCli (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseRasCsvCli (rasCsv : String) : Except String (List RegulatedActivity) :=
  let trimmed := rasCsv.trimAscii.toString
  if trimmed.isEmpty then
    .error s!"Field 'regulated_activities' must be a list of 1..{maxRaItems} integers."
  else
    let tokens := trimmed.splitOn ","
    if tokens.isEmpty || tokens.length > maxRaItems then
      .error s!"Field 'regulated_activities' must be a list of 1..{maxRaItems} integers."
    else
      tokens.mapM (fun tok =>
        match parseRegulatedActivityToken tok with
        | some ra => .ok ra
        | none => .error s!"Unsupported regulated_activities element {tok}; expected one of (1, 4, 9).")

/-- Canonical list of the 5 proved theorems exported by `HKRules.Rules.SFC.FrrCapital`. -/
def frrLeanTheorems : List String := [
  "HKRules.Rules.SFC.FrrCapital.frr_multi_ra_floors_monotone_under_superset",
  "HKRules.Rules.SFC.FrrCapital.frr_variable_5pct_rlc_monotone_and_dominates_fixed_floor",
  "HKRules.Rules.SFC.FrrCapital.frr_no_client_assets_lowers_ra4_ra9_fixed_floor_to_100k",
  "HKRules.Rules.SFC.FrrCapital.frr_s55_120pct_early_warning_buffer_strictly_between_breach_and_safe",
  "HKRules.Rules.SFC.FrrCapital.frr_excess_liquid_capital_sign_characterizes_compliance"
]

/--
  CLI entry evaluator matching:
  `hk-rules sfc-frr <ras_csv> <holds_client_assets_0_or_1> <type1_mode> <paid_up_cents> <liquid_capital_signed_cents> <adjusted_liabilities_cents> <eval_date_iso>`
-/
def evalSfcFrrCli
    (rasCsv holdsAssetsStr type1ModeStr paidUpStr liquidCapSignedStr adjLiabStr evalDateStr : String) :
    Except String String := do
  let ras ← parseRasCsvCli rasCsv
  let holdsAssets ← parseBool01Cli "holds_client_assets" holdsAssetsStr
  let mode ←
    match parseType1Mode type1ModeStr with
    | some m => .ok m
    | none => .error s!"Invalid type1_mode: {type1ModeStr}"
  let paidUp ← parseNatCli "paid_up_share_capital_cents" paidUpStr
  let liquidCap ← parseSignedIntCli "liquid_capital_cents" liquidCapSignedStr
  let adjLiab ← parseNatCli "adjusted_liabilities_cents" adjLiabStr
  let evalDate ← parseIsoCli "evaluation_date" evalDateStr
  let inp : SfcFrrInput := {
    regulatedActivities := ras
    holdsClientAssets := holdsAssets
    type1Mode := mode
    paidUpShareCapitalCents := paidUp
    liquidCapitalCents := liquidCap
    adjustedLiabilitiesCents := adjLiab
    evaluationDate := evalDate
  }
  validateSfcFrrInput inp
  let r := evalSfcFrrCapital inp
  let perRaJson := jObj (r.perRaFloors.map (fun (ra, fl) =>
    (ra.toKey, jObj [
      ("paid_up_capital_cents", jNat fl.paidUpCapitalCents),
      ("fixed_liquid_capital_floor_cents", jNat fl.fixedLiquidCapitalFloorCents)
    ])))
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr frrRuleId),
    ("verification_tier", jStr frrVerificationTier),
    ("lean_theorems", jArr (frrLeanTheorems.map jStr)),
    ("evaluation_date", jStr r.evaluationDate.toISO),
    ("regulated_activities", jArr (r.regulatedActivities.map (fun ra => jNat ra.toCode))),
    ("holds_client_assets", jBool r.holdsClientAssets),
    ("type1_mode", jStr r.type1Mode.toSlug),
    ("per_ra_floors", perRaJson),
    ("required_paid_up_capital_cents", jNat r.requiredPaidUpCapitalCents),
    ("fixed_liquid_capital_floor_cents", jNat r.fixedLiquidCapitalFloorCents),
    ("variable_required_liquid_capital_cents", jNat r.variableRequiredLiquidCapitalCents),
    ("required_liquid_capital_cents", jNat r.requiredLiquidCapitalCents),
    ("governing_liquid_capital_basis", jStr r.governingLiquidCapitalBasis),
    ("notification_threshold_120pct_cents", jNat r.notificationThreshold120pctCents),
    ("excess_liquid_capital_cents", jInt r.excessLiquidCapitalCents),
    ("paid_up_capital_compliant", jBool r.paidUpCapitalCompliant),
    ("liquid_capital_compliant", jBool r.liquidCapitalCompliant),
    ("overall_frr_compliant", jBool r.overallFrrCompliant),
    ("sfc_120pct_notification_triggered", jBool r.sfc120pctNotificationTriggered),
    ("sfc_breach_cessation_or_notice_required", jBool r.sfcBreachCessationOrNoticeRequired)
  ])

end HKRules.Rules.SFC.FrrCapital
