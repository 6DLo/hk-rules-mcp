/-
  HKRules.Rules.IRD.IbaCbaLossesDonations
  Clean-room formalization of Hong Kong Inland Revenue Ordinance (Cap. 112):
  - ss. 33A-36 Industrial & Commercial Building Allowances (IBA / CBA), routed by
    Year of Assessment derived from basis_period_end_date (ending 31 March; e.g.
    2024-12-31 is YA 2024/25): YA 2024/25 abolition of 25y/50y claiming time limit,
    second-hand 4% of residue immediately after sale (or residue / remaining years
    pre-2024/25), legacy pre-1965/66 IBA 10% IA / 2% AA / 50y limit, and s. 35
    balancing allowance / charge capped at prior allowances granted (no IA/AA on disposal)
  - s. 16D (Profits Tax) & s. 26C (Salaries Tax / Personal Assessment) approved charitable
    donations (HK$100 aggregate floor, 10%/25%/35% YA cap routing, no carry-forward)
  - s. 19C indefinite trade tax loss carry-forward (no group loss relief) and s. 61B
    disallowed set-off flag preserving unutilised losses
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.IRD.IbaCbaLossesDonations

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `hk_rules_mcp/rules/cap112_iba_cba_losses_donations.py`. -/
def ruleId : String := "ird.cap112.iba_cba_losses_donations"

/-- Verification tier emitted by the Lean 4 kernel-verified evaluator. -/
def verificationTier : String := "tier3_lean4_proved"

/-- Statutory scope note matching Python receipt output. -/
def statutoryScopeNote : String :=
  "Donations: s. 16D applies to Profits Tax (assessable profits); s. 26C applies to Salaries Tax / " ++
  "Personal Assessment (assessable income). Tax losses: s. 19C governs trade/business losses carried " ++
  "forward indefinitely with no group loss relief; s. 61B empowers the Commissioner to refuse set-off " ++
  "of brought-forward losses after a shareholding change with sole/dominant tax-avoidance purpose."

/-- YA 2024/25 ending year (`2025`): abolition of IBA/CBA claiming time limit. -/
def buildingLimitAbolitionYaEndYear : Nat := 2025

/-- YA 2003/04 ending year (`2004`): approved charitable donation cap increased to 25%. -/
def donationCap25YaEndYear : Nat := 2004

/-- YA 2008/09 ending year (`2009`): approved charitable donation cap increased to 35%. -/
def donationCap35YaEndYear : Nat := 2009

/-- Basis-point denominator (`10,000` bps = `100%`). -/
def bpsDenom : Nat := 10000

/-- s. 34(1) IBA initial allowance rate from YA 1965/66 (`20%` = `2,000` bps). -/
def ibaInitialRateBps : Nat := 2000

/-- s. 34(1) legacy IBA initial allowance rate before YA 1965/66 (`10%` = `1,000` bps). -/
def ibaPre1965InitialRateBps : Nat := 1000

/-- s. 34(2) IBA annual allowance rate from YA 1965/66 (`4%` = `400` bps). -/
def ibaAnnualRateBps : Nat := 400

/-- s. 34(2) legacy IBA annual allowance rate before YA 1965/66 (`2%` = `200` bps). -/
def ibaPre1965AnnualRateBps : Nat := 200

/-- Legacy IBA claiming period limit from YA 1965/66 (`25` years). -/
def ibaLegacyTimeLimitYears : Nat := 25

/-- Legacy IBA claiming period limit before YA 1965/66 (`50` years). -/
def ibaPre1965LegacyTimeLimitYears : Nat := 50

/-- s. 33A CBA initial allowance rate (`0%`). -/
def cbaInitialRateBps : Nat := 0

/-- s. 33A CBA annual allowance rate (`4%` = `400` bps). -/
def cbaAnnualRateBps : Nat := 400

/-- Legacy CBA claiming period limit (`25` years). -/
def cbaLegacyTimeLimitYears : Nat := 25

/-- YA 2024/25+ annual allowance rate for second-hand acquisitions on residue after sale (`4%`). -/
def secondHandPost2024AnnualRateBps : Nat := 400

/-- ss. 16D / 26C aggregate charitable donation floor (`HK$100` = `10,000` cents). -/
def donationMinFloorCents : Nat := 10000

/-- Pre-YA 2003/04 donation cap (`10%` = `1,000` bps). -/
def donationCapPre2003Bps : Nat := 1000

/-- YA 2003/04 to 2007/08 donation cap (`25%` = `2,500` bps). -/
def donationCap2003To2007Bps : Nat := 2500

/-- YA 2008/09 onwards donation cap (`35%` = `3,500` bps). -/
def donationCapFrom2008Bps : Nat := 3500

/-- Upper cent bound enforced at the CLI/API boundary (`10^15`). -/
def maxCentsBound : Nat := 1000000000000000

/-- Upper years-since-first-use bound enforced at the CLI/API boundary (`200`). -/
def maxYearsSinceFirstUse : Nat := 200

/-- Exported Lean 4 theorem names embedded in Proof-Carrying JSON receipts. -/
def leanTheorems : List String := [
  "HKRules.Rules.IRD.IbaCbaLossesDonations.time_limit_removed_from_ya_2024_25",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.pre_2024_time_limit_blocks_annual_allowance",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.cba_has_zero_initial_allowance",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.building_allowances_conserve_residue",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.balancing_charge_capped_at_total_allowances",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.donation_floor_and_cap_invariants",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.donation_cap_rate_routes_by_ya",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.donation_never_creates_loss",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.loss_set_off_conserves_and_respects_s61b",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.loss_set_off_monotone_in_brought_forward",
  "HKRules.Rules.IRD.IbaCbaLossesDonations.iba_pre1965_uses_legacy_rate_and_50y_limit"
]

/-- Qualifying building classification under Cap. 112 Part VI. -/
inductive BuildingType where
  | iba
  | cba
  deriving Repr, DecidableEq

def BuildingType.toSlug : BuildingType → String
  | .iba => "iba"
  | .cba => "cba"

/-- Compute Hong Kong Year of Assessment ending year from a basis period end date. -/
def yaEndYear (d : YMD) : Nat :=
  if d.month ≥ 4 then d.year + 1 else d.year

private def pad2 (n : Nat) : String :=
  if n < 10 then s!"0{n}" else toString n

def formatYa (yaEnd : Nat) : String :=
  s!"{yaEnd - 1}/{pad2 (yaEnd % 100)}"

/-- Input record matching `hk_cap112_iba_cba_losses_eval`. -/
structure EvalInput where
  basisPeriodEndDate : YMD
  buildingType : BuildingType := .cba
  isNewConstruction : Bool := false
  isSecondHandAcquisition : Bool := false
  firstUsedBefore196566 : Bool := false
  yearsSinceFirstUse : Nat := 0
  qualifyingCostCents : Nat := 0
  residueAfterSaleCents : Nat := 0
  residueBeforeCents : Nat := 0
  priorAllowancesGrantedCents : Nat := 0
  isDisposed : Bool := false
  disposalProceedsCents : Nat := 0
  assessableProfitsBeforeDonationsCents : Nat := 0
  charitableDonationsCents : Nat := 0
  broughtForwardLossCents : Nat := 0
  currentYearLossCents : Nat := 0
  shareholdingChangeDominantTaxPurpose : Bool := false
  deriving Repr, DecidableEq

/-- Output record matching `hk_cap112_iba_cba_losses_eval`. -/
structure EvalResult where
  basisPeriodEndDate : YMD
  yearOfAssessmentEndYear : Nat
  yearOfAssessment : String
  buildingType : BuildingType
  isNewConstruction : Bool
  isSecondHandAcquisition : Bool
  firstUsedBefore196566 : Bool
  buildingLimitAbolished : Bool
  legacyTimeLimitYears : Nat
  timeLimitBlocked : Bool
  initialRateBps : Nat
  annualRateBps : Nat
  annualAllowanceBaseCents : Nat
  initialAllowanceCents : Nat
  annualAllowanceCents : Nat
  totalBuildingAllowanceCents : Nat
  balancingAllowanceCents : Nat
  balancingChargeCents : Nat
  residueAfterCents : Nat
  donationCapBps : Nat
  donationFloorMet : Bool
  donationCapCents : Nat
  deductibleDonationCents : Nat
  excessDonationNonDeductibleCents : Nat
  donationCarryForwardAllowed : Bool
  netProfitsAfterDonationsCents : Nat
  s61bAntiAvoidanceFlagged : Bool
  s61bDisallowedSetoffPending : Bool
  lossSetOffCents : Nat
  netChargeableProfitsCents : Nat
  lossCarriedForwardCents : Nat
  lossCarryForwardIndefinite : Bool
  groupLossReliefAllowed : Bool
  deriving Repr, DecidableEq

/-- Compute scheduled initial rate, annual rate, and legacy claiming limit for a building. -/
def buildingSchedule (bt : BuildingType) (pre65 : Bool) : Nat × Nat × Nat :=
  match bt with
  | .iba =>
    if pre65 then (ibaPre1965InitialRateBps, ibaPre1965AnnualRateBps, ibaPre1965LegacyTimeLimitYears)
    else (ibaInitialRateBps, ibaAnnualRateBps, ibaLegacyTimeLimitYears)
  | .cba =>
    (cbaInitialRateBps, cbaAnnualRateBps, cbaLegacyTimeLimitYears)

/-- Route statutory charitable donation cap rate by Year of Assessment ending year. -/
def donationCapRateForYa (yaEnd : Nat) : Nat :=
  if yaEnd ≥ donationCap35YaEndYear then donationCapFrom2008Bps
  else if yaEnd ≥ donationCap25YaEndYear then donationCap2003To2007Bps
  else donationCapPre2003Bps

/-- Deterministic Cap. 112 ss. 33A-36, 16D/26C, 19C/61B evaluator. -/
def evalRule (inp : EvalInput) : EvalResult :=
  let yaEnd := yaEndYear inp.basisPeriodEndDate
  let limitAbolished := decide (yaEnd ≥ buildingLimitAbolitionYaEndYear)
  let (schedIa, schedAa, legacyLimit) :=
    buildingSchedule inp.buildingType inp.firstUsedBefore196566
  let initialRate :=
    if inp.isNewConstruction && !inp.isSecondHandAcquisition && !inp.isDisposed then schedIa else 0
  let annualBase :=
    if inp.isSecondHandAcquisition then inp.residueAfterSaleCents else inp.qualifyingCostCents
  let annualRate :=
    if inp.isSecondHandAcquisition && limitAbolished then secondHandPost2024AnnualRateBps else schedAa
  let rawIa := (inp.qualifyingCostCents * initialRate) / bpsDenom
  let ia := if inp.isDisposed then 0 else min rawIa inp.residueBeforeCents
  let resAfterIa := inp.residueBeforeCents - ia
  let timeLimitBlocked := !inp.isDisposed && !limitAbolished && decide (inp.yearsSinceFirstUse ≥ legacyLimit)
  let (aa, balAllow, balCharge, resAfter) :=
    if inp.isDisposed then
      if inp.disposalProceedsCents < inp.residueBeforeCents then
        (0, inp.residueBeforeCents - inp.disposalProceedsCents, 0, 0)
      else if inp.disposalProceedsCents > inp.residueBeforeCents then
        (0, 0, min (inp.disposalProceedsCents - inp.residueBeforeCents) inp.priorAllowancesGrantedCents, 0)
      else
        (0, 0, 0, 0)
    else
      let rawAa :=
        if timeLimitBlocked then 0
        else if inp.isSecondHandAcquisition && !limitAbolished then
          min (annualBase / (legacyLimit - inp.yearsSinceFirstUse)) resAfterIa
        else
          min ((annualBase * annualRate) / bpsDenom) resAfterIa
      (rawAa, 0, 0, resAfterIa - rawAa)
  let donCapBps := donationCapRateForYa yaEnd
  let donFloorMet := decide (inp.charitableDonationsCents ≥ donationMinFloorCents)
  let donCapCents := (inp.assessableProfitsBeforeDonationsCents * donCapBps) / bpsDenom
  let dedDon := if donFloorMet then min inp.charitableDonationsCents donCapCents else 0
  let excessDon := inp.charitableDonationsCents - dedDon
  let netAfterDon := inp.assessableProfitsBeforeDonationsCents - dedDon
  let s61bFlag := inp.shareholdingChangeDominantTaxPurpose
  let s61bPending := s61bFlag && decide (inp.broughtForwardLossCents > 0) && decide (netAfterDon > 0)
  let lossSetOff := if s61bFlag then 0 else min inp.broughtForwardLossCents netAfterDon
  let lossCf := (inp.broughtForwardLossCents - lossSetOff) + inp.currentYearLossCents
  let netChargeable := netAfterDon - lossSetOff
  {
    basisPeriodEndDate := inp.basisPeriodEndDate
    yearOfAssessmentEndYear := yaEnd
    yearOfAssessment := formatYa yaEnd
    buildingType := inp.buildingType
    isNewConstruction := inp.isNewConstruction
    isSecondHandAcquisition := inp.isSecondHandAcquisition
    firstUsedBefore196566 := inp.firstUsedBefore196566
    buildingLimitAbolished := limitAbolished
    legacyTimeLimitYears := legacyLimit
    timeLimitBlocked := timeLimitBlocked
    initialRateBps := initialRate
    annualRateBps := annualRate
    annualAllowanceBaseCents := annualBase
    initialAllowanceCents := ia
    annualAllowanceCents := aa
    totalBuildingAllowanceCents := ia + aa
    balancingAllowanceCents := balAllow
    balancingChargeCents := balCharge
    residueAfterCents := resAfter
    donationCapBps := donCapBps
    donationFloorMet := donFloorMet
    donationCapCents := donCapCents
    deductibleDonationCents := dedDon
    excessDonationNonDeductibleCents := excessDon
    donationCarryForwardAllowed := false
    netProfitsAfterDonationsCents := netAfterDon
    s61bAntiAvoidanceFlagged := s61bFlag
    s61bDisallowedSetoffPending := s61bPending
    lossSetOffCents := lossSetOff
    netChargeableProfitsCents := netChargeable
    lossCarriedForwardCents := lossCf
    lossCarryForwardIndefinite := true
    groupLossReliefAllowed := false
  }

/-! ## General Property Theorems -/

/-- Theorem 1: From YA 2024/25 (`yaEndYear >= 2025`), claiming time limit is abolished and never blocks annual allowances. -/
theorem time_limit_removed_from_ya_2024_25 (inp : EvalInput)
    (hPost : yaEndYear inp.basisPeriodEndDate ≥ buildingLimitAbolitionYaEndYear) :
    let out := evalRule inp
    out.buildingLimitAbolished = true ∧
      out.timeLimitBlocked = false ∧
      (inp.isDisposed = false →
        out.annualAllowanceCents =
          min ((out.annualAllowanceBaseCents * out.annualRateBps) / bpsDenom)
              (inp.residueBeforeCents - out.initialAllowanceCents)) := by
  have hTrue : decide (yaEndYear inp.basisPeriodEndDate ≥ buildingLimitAbolitionYaEndYear) = true :=
    decide_eq_true hPost
  refine ⟨?_, ?_, ?_⟩
  · simp [evalRule, hTrue]
  · simp [evalRule, hTrue]
  · intro hNotDisp
    simp [evalRule, hTrue, hNotDisp]

/-- Theorem 2: Before YA 2024/25, reaching/exceeding the legacy 25y/50y limit blocks AA to 0 when not disposed; disposals never set `timeLimitBlocked`. -/
theorem pre_2024_time_limit_blocks_annual_allowance (inp : EvalInput)
    (hPre : yaEndYear inp.basisPeriodEndDate < buildingLimitAbolitionYaEndYear)
    (hOver : inp.yearsSinceFirstUse ≥ (evalRule inp).legacyTimeLimitYears) :
    let out := evalRule inp
    out.buildingLimitAbolished = false ∧
      out.annualAllowanceCents = 0 ∧
      out.timeLimitBlocked = !inp.isDisposed := by
  have hFalse : decide (yaEndYear inp.basisPeriodEndDate ≥ buildingLimitAbolitionYaEndYear) = false :=
    decide_eq_false (by omega)
  have hLimTrue :
      decide (inp.yearsSinceFirstUse ≥
        (buildingSchedule inp.buildingType inp.firstUsedBefore196566).2.2) = true :=
    decide_eq_true hOver
  cases hDisp : inp.isDisposed
  · simp [evalRule, hFalse, hLimTrue, hDisp]
  · simp only [evalRule, hFalse, hLimTrue, hDisp, Bool.not_true, Bool.false_and, true_and, and_true, ↓reduceIte]
    split
    · rfl
    · split <;> rfl

/-- Theorem 3: Commercial buildings (s. 33A) never receive an initial allowance and use legacy 25y limit. -/
theorem cba_has_zero_initial_allowance (inp : EvalInput)
    (hCba : inp.buildingType = .cba) :
    let out := evalRule inp
    out.initialRateBps = 0 ∧
      out.initialAllowanceCents = 0 ∧
      out.annualRateBps = cbaAnnualRateBps ∧
      out.legacyTimeLimitYears = cbaLegacyTimeLimitYears := by
  have hSched : buildingSchedule .cba inp.firstUsedBefore196566 =
      (cbaInitialRateBps, cbaAnnualRateBps, cbaLegacyTimeLimitYears) := rfl
  simp only [evalRule, hCba, hSched, cbaInitialRateBps]
  have hRateEq : (if inp.isSecondHandAcquisition &&
      decide (yaEndYear inp.basisPeriodEndDate ≥ buildingLimitAbolitionYaEndYear)
      then secondHandPost2024AnnualRateBps else cbaAnnualRateBps) = cbaAnnualRateBps := by
    cases inp.isSecondHandAcquisition <;>
    cases decide (yaEndYear inp.basisPeriodEndDate ≥ buildingLimitAbolitionYaEndYear) <;>
    rfl
  simp [secondHandPost2024AnnualRateBps, cbaAnnualRateBps]

private theorem conserve_two_caps (r rawIa rawAa1 rawAa2 : Nat) (blk sh : Bool) :
    let ia := min rawIa r
    let res := r - ia
    let aa := if blk then 0 else if sh then min rawAa1 res else min rawAa2 res
    (ia + aa) + (res - aa) = r := by
  cases blk <;> cases sh <;> dsimp <;> omega

/-- Theorem 4: When not disposed, initial allowance + annual allowance + closing residue = opening residue. -/
theorem building_allowances_conserve_residue (inp : EvalInput)
    (hNotDisp : inp.isDisposed = false) :
    let out := evalRule inp
    out.initialAllowanceCents + out.annualAllowanceCents + out.residueAfterCents =
      inp.residueBeforeCents := by
  dsimp [evalRule]
  simp only [hNotDisp, Bool.false_eq_true, Bool.not_false, Bool.true_and, Bool.and_true, ↓reduceIte]
  exact conserve_two_caps _ _ _ _ _ _

/-- Theorem 5: On disposal (s. 35), no IA or AA is granted, balancing charge is capped at prior allowances granted, and BA/BC are mutually exclusive. -/
theorem balancing_charge_capped_at_total_allowances (inp : EvalInput)
    (hDisp : inp.isDisposed = true) :
    let out := evalRule inp
    out.initialAllowanceCents = 0 ∧
      out.annualAllowanceCents = 0 ∧
      out.residueAfterCents = 0 ∧
      out.balancingChargeCents ≤ inp.priorAllowancesGrantedCents ∧
      (out.balancingAllowanceCents = 0 ∨ out.balancingChargeCents = 0) := by
  dsimp [evalRule]
  simp only [hDisp, ↓reduceIte]
  split
  · simp
  · split
    · exact ⟨trivial, rfl, rfl, Nat.min_le_right _ _, Or.inl rfl⟩
    · simp

/-- Theorem 6: Donation deduction enforces the HK$100 aggregate floor, the percentage cap, and exact conservation. -/
theorem donation_floor_and_cap_invariants (inp : EvalInput) :
    let out := evalRule inp
    (inp.charitableDonationsCents < donationMinFloorCents → out.deductibleDonationCents = 0) ∧
      out.deductibleDonationCents ≤ inp.charitableDonationsCents ∧
      out.deductibleDonationCents ≤ out.donationCapCents ∧
      out.deductibleDonationCents + out.excessDonationNonDeductibleCents =
        inp.charitableDonationsCents := by
  dsimp [evalRule]
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hLt
    have hF : decide (inp.charitableDonationsCents ≥ donationMinFloorCents) = false :=
      decide_eq_false (by omega)
    simp [hF]
  · split
    · exact Nat.min_le_left _ _
    · exact Nat.zero_le _
  · split
    · exact Nat.min_le_right _ _
    · exact Nat.zero_le _
  · split <;> omega

/-- Theorem 7: Charitable donation cap routes across all three historical YA regimes and never exceeds 35%. -/
theorem donation_cap_rate_routes_by_ya (inp : EvalInput) :
    let ya := yaEndYear inp.basisPeriodEndDate
    let out := evalRule inp
    (ya < donationCap25YaEndYear → out.donationCapBps = donationCapPre2003Bps) ∧
      (donationCap25YaEndYear ≤ ya → ya < donationCap35YaEndYear → out.donationCapBps = donationCap2003To2007Bps) ∧
      (donationCap35YaEndYear ≤ ya → out.donationCapBps = donationCapFrom2008Bps) ∧
      out.donationCapBps ≤ donationCapFrom2008Bps := by
  dsimp [evalRule, donationCapRateForYa]
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro h1
    have h35 : ¬ (yaEndYear inp.basisPeriodEndDate ≥ donationCap35YaEndYear) := by
      dsimp [donationCap25YaEndYear, donationCap35YaEndYear] at h1 ⊢; omega
    have h25 : ¬ (yaEndYear inp.basisPeriodEndDate ≥ donationCap25YaEndYear) := by omega
    simp [h35, h25]
  · intro h1 h2
    have h35 : ¬ (yaEndYear inp.basisPeriodEndDate ≥ donationCap35YaEndYear) := by omega
    have h25 : yaEndYear inp.basisPeriodEndDate ≥ donationCap25YaEndYear := by omega
    simp [h35, h25]
  · intro h1
    have h35 : yaEndYear inp.basisPeriodEndDate ≥ donationCap35YaEndYear := by omega
    simp [h35]
  · split
    · exact Nat.le_refl _
    · split <;> simp [donationCap2003To2007Bps, donationCapPre2003Bps, donationCapFrom2008Bps]

/-- Theorem 8: Deductible charitable donations never exceed assessable profits and cannot create a tax loss. -/
theorem donation_never_creates_loss (inp : EvalInput) :
    let out := evalRule inp
    out.deductibleDonationCents ≤ inp.assessableProfitsBeforeDonationsCents ∧
      out.netProfitsAfterDonationsCents + out.deductibleDonationCents =
        inp.assessableProfitsBeforeDonationsCents := by
  have hBps : donationCapRateForYa (yaEndYear inp.basisPeriodEndDate) ≤ bpsDenom := by
    dsimp [donationCapRateForYa]
    split
    · simp [donationCapFrom2008Bps, bpsDenom]
    · split <;> simp [donationCap2003To2007Bps, donationCapPre2003Bps, bpsDenom]
  have hCapLe :
      (inp.assessableProfitsBeforeDonationsCents * donationCapRateForYa (yaEndYear inp.basisPeriodEndDate)) / bpsDenom ≤
        inp.assessableProfitsBeforeDonationsCents := by
    have hMul :
        inp.assessableProfitsBeforeDonationsCents * donationCapRateForYa (yaEndYear inp.basisPeriodEndDate) ≤
          inp.assessableProfitsBeforeDonationsCents * bpsDenom :=
      Nat.mul_le_mul_left _ hBps
    have hDiv := Nat.div_le_div_right hMul (c := bpsDenom)
    simpa [bpsDenom] using hDiv
  have hDedLe : (evalRule inp).deductibleDonationCents ≤ inp.assessableProfitsBeforeDonationsCents := by
    dsimp [evalRule]
    split
    · exact Nat.le_trans (Nat.min_le_right _ _) hCapLe
    · exact Nat.zero_le _
  refine ⟨hDedLe, ?_⟩
  dsimp [evalRule] at hDedLe ⊢
  omega

/-- Theorem 9: s. 19C loss set-off conserves profits and losses unconditionally; s. 61B blocks set-off without erasing brought-forward losses. -/
theorem loss_set_off_conserves_and_respects_s61b (inp : EvalInput) :
    let out := evalRule inp
    (inp.shareholdingChangeDominantTaxPurpose = true →
      out.s61bAntiAvoidanceFlagged = true ∧
        out.lossSetOffCents = 0 ∧
        out.netChargeableProfitsCents = out.netProfitsAfterDonationsCents ∧
        out.lossCarriedForwardCents = inp.broughtForwardLossCents + inp.currentYearLossCents) ∧
    out.lossSetOffCents + out.netChargeableProfitsCents = out.netProfitsAfterDonationsCents ∧
    out.lossSetOffCents ≤ inp.broughtForwardLossCents ∧
    out.lossSetOffCents + out.lossCarriedForwardCents =
      inp.broughtForwardLossCents + inp.currentYearLossCents := by
  dsimp [evalRule]
  cases hFlag : inp.shareholdingChangeDominantTaxPurpose
  · simp only [Bool.false_eq_true, ↓reduceIte]
    refine ⟨?_, ?_, ?_, ?_⟩
    · intro h; cases h
    · exact Nat.add_sub_of_le (Nat.min_le_right _ _)
    · exact Nat.min_le_left _ _
    · have hL := Nat.min_le_left inp.broughtForwardLossCents
        (inp.assessableProfitsBeforeDonationsCents -
          if decide (inp.charitableDonationsCents ≥ donationMinFloorCents) = true then
            min inp.charitableDonationsCents
              (inp.assessableProfitsBeforeDonationsCents * donationCapRateForYa (yaEndYear inp.basisPeriodEndDate) / bpsDenom)
          else 0)
      omega
  · simp

/-- Theorem 10: Increasing brought-forward tax losses never decreases loss set-off or increases net chargeable profits. -/
theorem loss_set_off_monotone_in_brought_forward (inp : EvalInput)
    (bf2 : Nat)
    (hLe : inp.broughtForwardLossCents ≤ bf2) :
    let out1 := evalRule inp
    let out2 := evalRule { inp with broughtForwardLossCents := bf2 }
    out1.lossSetOffCents ≤ out2.lossSetOffCents ∧
      out2.netChargeableProfitsCents ≤ out1.netChargeableProfitsCents := by
  dsimp [evalRule]
  cases hFlag : inp.shareholdingChangeDominantTaxPurpose <;> simp
  omega

/-- Theorem 11: Industrial buildings first used before YA 1965/66 route to legacy 10% IA, 2% AA (non-second-hand), and 50-year limit. -/
theorem iba_pre1965_uses_legacy_rate_and_50y_limit (inp : EvalInput)
    (hIba : inp.buildingType = .iba)
    (hPre65 : inp.firstUsedBefore196566 = true) :
    let out := evalRule inp
    out.legacyTimeLimitYears = ibaPre1965LegacyTimeLimitYears ∧
      (inp.isSecondHandAcquisition = false → out.annualRateBps = ibaPre1965AnnualRateBps) ∧
      (inp.isNewConstruction = true → inp.isSecondHandAcquisition = false → inp.isDisposed = false →
        out.initialRateBps = ibaPre1965InitialRateBps) := by
  refine ⟨?_, ?_, ?_⟩
  · simp [evalRule, buildingSchedule, hIba, hPre65]
  · intro hNotSh
    simp [evalRule, buildingSchedule, hIba, hPre65, hNotSh]
  · intro hNew hNotSh hNotDisp
    simp [evalRule, buildingSchedule, hIba, hPre65, hNew, hNotSh, hNotDisp]

/-! ## Strict CLI Parser & Receipt Renderer -/

/-- Reject leading zeros (except bare `"0"`), whitespace, underscores, signs, and non-ASCII digits. -/
private def parseStrictNatIn (label : String) (lo hi : Nat) (s : String) : Except String Nat :=
  if s.isEmpty || !s.all (fun c => '0' ≤ c && c ≤ '9') then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros not permitted for {label}: {s}"
  else
    match s.toNat? with
    | some n =>
      if lo ≤ n && n ≤ hi then .ok n
      else .error s!"{label} out of range ({lo}..{hi}): {s}"
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseStrictBool01 (label s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"Invalid 0/1 flag for {label}: {s}"

private def parseStrictBuildingType (s : String) : Except String BuildingType :=
  match s with
  | "iba" => .ok .iba
  | "cba" => .ok .cba
  | _ => .error s!"Invalid building_type (expected 'iba' or 'cba'): {s}"

private def isDigitsOnly (s : String) : Bool :=
  !s.isEmpty && s.all (fun c => '0' ≤ c && c ≤ '9')

/-- Reject leading/trailing whitespace, non-ASCII characters, and out-of-range dates. -/
private def parseStrictIsoDate (label s : String) : Except String YMD :=
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
        isDigitsOnly yStr && isDigitsOnly mStr && isDigitsOnly dStr then
      match yStr.toNat?, mStr.toNat?, dStr.toNat? with
      | some y, some m, some d =>
        let maxDay := daysInMonth y m
        if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
          .ok { year := y, month := m, day := d }
        else
          .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
      | _, _, _ => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
    else
      .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
  | _ => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

/-- Serialize an `EvalResult` into its canonical Proof-Carrying JSON receipt. -/
def renderJsonReceipt (r : EvalResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("verification_tier", jStr verificationTier),
    ("basis_period_end_date", jStr r.basisPeriodEndDate.toISO),
    ("year_of_assessment_end_year", jNat r.yearOfAssessmentEndYear),
    ("year_of_assessment", jStr r.yearOfAssessment),
    ("building_type", jStr r.buildingType.toSlug),
    ("is_new_construction", jBool r.isNewConstruction),
    ("is_second_hand_acquisition", jBool r.isSecondHandAcquisition),
    ("first_used_before_1965_66", jBool r.firstUsedBefore196566),
    ("building_limit_abolished", jBool r.buildingLimitAbolished),
    ("legacy_time_limit_years", jNat r.legacyTimeLimitYears),
    ("time_limit_blocked", jBool r.timeLimitBlocked),
    ("initial_rate_bps", jNat r.initialRateBps),
    ("annual_rate_bps", jNat r.annualRateBps),
    ("annual_allowance_base_cents", jNat r.annualAllowanceBaseCents),
    ("initial_allowance_cents", jNat r.initialAllowanceCents),
    ("annual_allowance_cents", jNat r.annualAllowanceCents),
    ("total_building_allowance_cents", jNat r.totalBuildingAllowanceCents),
    ("balancing_allowance_cents", jNat r.balancingAllowanceCents),
    ("balancing_charge_cents", jNat r.balancingChargeCents),
    ("residue_after_cents", jNat r.residueAfterCents),
    ("donation_cap_bps", jNat r.donationCapBps),
    ("donation_floor_met", jBool r.donationFloorMet),
    ("donation_cap_cents", jNat r.donationCapCents),
    ("deductible_donation_cents", jNat r.deductibleDonationCents),
    ("excess_donation_non_deductible_cents", jNat r.excessDonationNonDeductibleCents),
    ("donation_carry_forward_allowed", jBool r.donationCarryForwardAllowed),
    ("net_profits_after_donations_cents", jNat r.netProfitsAfterDonationsCents),
    ("s61b_anti_avoidance_flagged", jBool r.s61bAntiAvoidanceFlagged),
    ("s61b_disallowed_setoff_pending", jBool r.s61bDisallowedSetoffPending),
    ("loss_set_off_cents", jNat r.lossSetOffCents),
    ("net_chargeable_profits_cents", jNat r.netChargeableProfitsCents),
    ("loss_carried_forward_cents", jNat r.lossCarriedForwardCents),
    ("loss_carry_forward_indefinite", jBool r.lossCarryForwardIndefinite),
    ("group_loss_relief_allowed", jBool r.groupLossReliefAllowed),
    ("statutory_scope_note", jStr statutoryScopeNote),
    ("lean_theorems", jArr (leanTheorems.map jStr))
  ]

/--
  `hk-rules cap112-iba-cba <basis_period_end_date> <building_type iba|cba>
  <is_new_construction 0|1> <is_second_hand_acquisition 0|1> <first_used_before_1965_66 0|1>
  <years_since_first_use> <qualifying_cost_cents> <residue_after_sale_cents>
  <residue_before_cents> <prior_allowances_granted_cents> <is_disposed 0|1>
  <disposal_proceeds_cents> <assessable_profits_before_donations_cents>
  <charitable_donations_cents> <brought_forward_loss_cents> <current_year_loss_cents>
  <shareholding_change_dominant_tax_purpose 0|1>`
-/
def evalCli
    (endStr btypeStr newStr shStr pre65Str yearsStr costStr resSaleStr resStr priorStr dispStr procStr
      profStr donStr bfLossStr cyLossStr s61bStr : String) : Except String String := do
  let profitsBefore ← parseStrictNatIn "assessable_profits_before_donations_cents" 0 maxCentsBound profStr
  let cyLoss ← parseStrictNatIn "current_year_loss_cents" 0 maxCentsBound cyLossStr
  if profitsBefore > 0 && cyLoss > 0 then
    throw "Contradictory inputs: 'assessable_profits_before_donations_cents' and 'current_year_loss_cents' cannot both be positive in the same basis period."
  let inp : EvalInput := {
    basisPeriodEndDate := ← parseStrictIsoDate "basis_period_end_date" endStr
    buildingType := ← parseStrictBuildingType btypeStr
    isNewConstruction := ← parseStrictBool01 "is_new_construction" newStr
    isSecondHandAcquisition := ← parseStrictBool01 "is_second_hand_acquisition" shStr
    firstUsedBefore196566 := ← parseStrictBool01 "first_used_before_1965_66" pre65Str
    yearsSinceFirstUse := ← parseStrictNatIn "years_since_first_use" 0 maxYearsSinceFirstUse yearsStr
    qualifyingCostCents := ← parseStrictNatIn "qualifying_cost_cents" 0 maxCentsBound costStr
    residueAfterSaleCents := ← parseStrictNatIn "residue_after_sale_cents" 0 maxCentsBound resSaleStr
    residueBeforeCents := ← parseStrictNatIn "residue_before_cents" 0 maxCentsBound resStr
    priorAllowancesGrantedCents := ← parseStrictNatIn "prior_allowances_granted_cents" 0 maxCentsBound priorStr
    isDisposed := ← parseStrictBool01 "is_disposed" dispStr
    disposalProceedsCents := ← parseStrictNatIn "disposal_proceeds_cents" 0 maxCentsBound procStr
    assessableProfitsBeforeDonationsCents := profitsBefore
    charitableDonationsCents := ← parseStrictNatIn "charitable_donations_cents" 0 maxCentsBound donStr
    broughtForwardLossCents := ← parseStrictNatIn "brought_forward_loss_cents" 0 maxCentsBound bfLossStr
    currentYearLossCents := cyLoss
    shareholdingChangeDominantTaxPurpose := ← parseStrictBool01 "shareholding_change_dominant_tax_purpose" s61bStr
  }
  return renderJsonReceipt (evalRule inp)

private def runCli (args : List String) : IO UInt32 := do
  match args with
  | [endStr, btypeStr, newStr, shStr, pre65Str, yearsStr, costStr, resSaleStr, resStr, priorStr, dispStr, procStr,
      profStr, donStr, bfLossStr, cyLossStr, s61bStr] =>
    match evalCli endStr btypeStr newStr shStr pre65Str yearsStr costStr resSaleStr resStr priorStr dispStr procStr
        profStr donStr bfLossStr cyLossStr s61bStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap112-iba-cba <basis_period_end_date> <building_type iba|cba> <is_new_construction 0|1> <is_second_hand_acquisition 0|1> <first_used_before_1965_66 0|1> <years_since_first_use> <qualifying_cost_cents> <residue_after_sale_cents> <residue_before_cents> <prior_allowances_granted_cents> <is_disposed 0|1> <disposal_proceeds_cents> <assessable_profits_before_donations_cents> <charitable_donations_cents> <brought_forward_loss_cents> <current_year_loss_cents> <shareholding_change_dominant_tax_purpose 0|1>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap112-iba-cba", runCli)
]

end HKRules.Rules.IRD.IbaCbaLossesDonations
