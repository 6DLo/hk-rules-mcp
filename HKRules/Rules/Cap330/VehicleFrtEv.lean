/-
  HKRules.Rules.Cap330.VehicleFrtEv
  Clean-room formalization of the Motor Vehicles (First Registration Tax) Ordinance (Cap. 330)
  s. 4E & Schedule progressive FRT brackets and the 1 Apr 2026 electric private car concession
  expiry / transitional arrangement, mirroring `eval_cap330_frt_ev` in
  `hk_rules_mcp/rules/cap330_frt_ev.py` (issue #186):
  - Taxable value base: retail price + optional accessories + extended warranty + TD469 post-reg
    accessories (excluding motor insurance).
  - Progressive Private Car FRT brackets (eff. 2021-02-24): 46% / 86% / 115% / 132% on
    HK$150k / next HK$150k / next HK$200k / remainder above HK$500k (exact knot HK$428,000).
  - Other classes: motorcycles/motor tricycles 35%, non-van goods vehicles 15%,
    van-type LGV <= 1.9t progressive 35% / 65% / 85%, van-type LGV > 1.9t 17%,
    taxis/buses/light buses/SPVs 3.7% (37 / 1000).
  - EV concessions: full 100% waiver for electric commercial vehicles, motorcycles, and motor
    tricycles through 2028-03-31; e-PC general cap HK$58,500 vs One-for-One (OfO) cap HK$172,500
    with HK$500,000 pre-tax hard cliff; post-2026-04-01 expiry with one-off transitional gate
    (order/shipment <= 2026-02-25 and application <= 2027-02-24).
  - Disabled Driver exemption: FRT on first HK$300,000 (up to HK$198,000, once per 5 years),
    strictly mutually exclusive with EV / OfO concessions (never stacked).

  The `covered_until` date (`2028-03-31`) lives in `facts/cap330_frt_ev.json`, so the Python
  plugin applies the `tier1_official_vectors` step-down past that horizon via
  `apply_schedule_coverage_guard`.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap330.VehicleFrtEv

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Parameters -/

def pcBracketsStartDate : YMD := { year := 2021, month := 2, day := 24 }
def epc2024StartDate : YMD := { year := 2024, month := 4, day := 1 }
def transOrderCutoffDate : YMD := { year := 2026, month := 2, day := 25 }
def ordinaryEpcEndDate : YMD := { year := 2026, month := 3, day := 31 }
def epcExpiryDate : YMD := { year := 2026, month := 4, day := 1 }
def transAppDeadlineDate : YMD := { year := 2027, month := 2, day := 24 }

def band150kCents : Nat := 15000000
def band200kCents : Nat := 20000000
def cliff500kCents : Nat := 50000000
def disabledValueCapCents : Nat := 30000000
def disabledMaxExemptionCents : Nat := 19800000

def epcGeneralCapCents : Nat := 5850000
def epcOfoCapCents : Nat := 17250000

def ofoMinRegYears : Nat := 6
def ofoMinOwnMonths : Nat := 18
def ofoMinLic12m : Nat := 10
def ofoMinLic24m : Nat := 20

def maxComponentCents : Nat := 1000000000000000
def maxYearsBound : Nat := 100
def maxOwnershipMonthsBound : Nat := 1200
def maxLicensed12m : Nat := 12
def maxLicensed24m : Nat := 24

/-! ## Inputs -/

inductive VehicleClass where
  | privateCar
  | motorcycleOrTricycle
  | nonVanGoodsVehicle
  | vanLgvLe19t
  | vanLgvGt19t
  | taxiBusLightbusSpv
  deriving Repr, DecidableEq

def VehicleClass.toSlug : VehicleClass → String
  | .privateCar => "private_car"
  | .motorcycleOrTricycle => "motorcycle_or_tricycle"
  | .nonVanGoodsVehicle => "non_van_goods_vehicle"
  | .vanLgvLe19t => "van_lgv_le_1_9t"
  | .vanLgvGt19t => "van_lgv_gt_1_9t"
  | .taxiBusLightbusSpv => "taxi_bus_lightbus_spv"

def VehicleClass.all : List VehicleClass :=
  [.privateCar, .motorcycleOrTricycle, .nonVanGoodsVehicle, .vanLgvLe19t, .vanLgvGt19t, .taxiBusLightbusSpv]

inductive PropulsionType where
  | iceOrHybrid
  | electric
  deriving Repr, DecidableEq

def PropulsionType.toSlug : PropulsionType → String
  | .iceOrHybrid => "ice_or_hybrid"
  | .electric => "electric"

def PropulsionType.all : List PropulsionType :=
  [.iceOrHybrid, .electric]

structure VehicleFrtInput where
  applicationDate : YMD
  vehicleClass : VehicleClass
  propulsionType : PropulsionType
  publishedRetailPriceCents : Nat
  optionalAccessoriesCents : Nat := 0
  extendedWarrantyCents : Nat := 0
  td469PostRegAccessoriesCents : Nat := 0
  orderOrShipmentDate : Option YMD := none
  ofoReplacementElected : Bool := false
  oldPcHkRegYears : Nat := 0
  oldPcContinuousOwnershipMonths : Nat := 0
  oldPcLicensedMonthsIn12m : Nat := 0
  oldPcLicensedMonthsIn24m : Nat := 0
  disabledDriverExemptionElected : Bool := false
  disabledDriverUsedWithin5Years : Bool := false
  deriving Repr, DecidableEq

/-! ## Tax Calculators -/

def privateCarGrossFrtCents (tv : Nat) : Nat :=
  let b1 := min tv band150kCents
  let b2 := min (tv - band150kCents) band150kCents
  let b3 := min (tv - disabledValueCapCents) band200kCents
  let b4 := tv - cliff500kCents
  (b1 * 46) / 100 + (b2 * 86) / 100 + (b3 * 115) / 100 + (b4 * 132) / 100

def vanLgvLe19tGrossFrtCents (tv : Nat) : Nat :=
  let b1 := min tv band150kCents
  let b2 := min (tv - band150kCents) band150kCents
  let b3 := tv - disabledValueCapCents
  (b1 * 35) / 100 + (b2 * 65) / 100 + (b3 * 85) / 100

def grossFrtCents (vc : VehicleClass) (tv : Nat) : Nat :=
  match vc with
  | .privateCar => privateCarGrossFrtCents tv
  | .motorcycleOrTricycle => (tv * 35) / 100
  | .nonVanGoodsVehicle => (tv * 15) / 100
  | .vanLgvLe19t => vanLgvLe19tGrossFrtCents tv
  | .vanLgvGt19t => (tv * 17) / 100
  | .taxiBusLightbusSpv => (tv * 37) / 1000

/-! ## Evaluator -/

structure VehicleFrtResult where
  evRegime : String
  taxableValueCents : Nat
  grossFrtCents : Nat
  exceeds500kCliff : Bool
  inOrdinaryEpcWindow : Bool
  transitionalGateQualified : Bool
  ofoOldCarEligible : Bool
  ofoEligible : Bool
  evConcessionPotentialCents : Nat
  disabledDriverExemptionEligible : Bool
  disabledDriverExemptionPotentialCents : Nat
  mutualExclusionTriggered : Bool
  concessionsStacked : Bool
  concessionAppliedKind : String
  evConcessionAppliedCents : Nat
  disabledDriverExemptionAppliedCents : Nat
  totalConcessionCents : Nat
  netFrtCents : Nat
  deriving Repr, DecidableEq

/-- Domain validation matching `eval_cap330_frt_ev` in Python. -/
def VehicleFrtInput.firstError (inp : VehicleFrtInput) : Option String :=
  if inp.publishedRetailPriceCents > maxComponentCents then
    some s!"Field 'published_retail_price_cents' out of range (0..{maxComponentCents})."
  else if inp.optionalAccessoriesCents > maxComponentCents then
    some s!"Field 'optional_accessories_cents' out of range (0..{maxComponentCents})."
  else if inp.extendedWarrantyCents > maxComponentCents then
    some s!"Field 'extended_warranty_cents' out of range (0..{maxComponentCents})."
  else if inp.td469PostRegAccessoriesCents > maxComponentCents then
    some s!"Field 'td469_post_reg_accessories_cents' out of range (0..{maxComponentCents})."
  else if inp.oldPcHkRegYears > maxYearsBound then
    some s!"Field 'old_pc_hk_reg_years' out of range (0..{maxYearsBound})."
  else if inp.oldPcContinuousOwnershipMonths > maxOwnershipMonthsBound then
    some s!"Field 'old_pc_continuous_ownership_months' out of range (0..{maxOwnershipMonthsBound})."
  else if inp.oldPcLicensedMonthsIn12m > maxLicensed12m then
    some s!"Field 'old_pc_licensed_months_in_12m' out of range (0..{maxLicensed12m})."
  else if inp.oldPcLicensedMonthsIn24m > maxLicensed24m then
    some s!"Field 'old_pc_licensed_months_in_24m' out of range (0..{maxLicensed24m})."
  else if inp.vehicleClass = .privateCar && inp.applicationDate.toKey < pcBracketsStartDate.toKey then
    some "Private car FRT brackets in this tool cover application_date on or after 2021-02-24."
  else if inp.vehicleClass = .privateCar && inp.propulsionType = .electric &&
      inp.applicationDate.toKey < epc2024StartDate.toKey then
    some "Electric private car concession caps in this tool cover application_date on or after 2024-04-01."
  else none

private def computeEvOutcome (isNonPcEv isEpc inOrdinary transQualified exceedsCliff ofoEligible : Bool)
    (appDateKey : Nat) (gross : Nat) : String × Nat :=
  if isNonPcEv then
    ("ev_commercial_or_mc_full_waiver", gross)
  else if isEpc then
    if !(inOrdinary || transQualified) then
      let reg :=
        if appDateKey > transAppDeadlineDate.toKey then
          "epc_expired_post_transitional_2027-02-24"
        else
          "epc_expired_post_2026-04-01"
      (reg, 0)
    else if exceedsCliff then
      let reg :=
        if transQualified then "epc_transitional_500k_cliff_zero"
        else "epc_ordinary_500k_cliff_zero"
      (reg, 0)
    else if ofoEligible then
      let reg := if transQualified then "epc_transitional_ofo" else "epc_ordinary_ofo"
      (reg, min gross epcOfoCapCents)
    else
      let reg := if transQualified then "epc_transitional_general" else "epc_ordinary_general"
      (reg, min gross epcGeneralCapCents)
  else
    ("not_applicable_non_ev", 0)

private def computeAppliedConcession (disabledEligible isNonPcEv ofoEligible : Bool)
    (disabledPotential evPotential : Nat) : String × Nat × Nat :=
  if disabledEligible then
    ("disabled_driver_exemption", 0, disabledPotential)
  else if evPotential > 0 then
    let kind :=
      if isNonPcEv then "ev_commercial_full_waiver"
      else if ofoEligible then "epc_one_for_one_concession"
      else "epc_general_concession"
    (kind, evPotential, 0)
  else
    ("none", 0, 0)

def evalVehicleFrtUnchecked (inp : VehicleFrtInput) : VehicleFrtResult :=
  let tv :=
    inp.publishedRetailPriceCents + inp.optionalAccessoriesCents +
      inp.extendedWarrantyCents + inp.td469PostRegAccessoriesCents
  let gross := grossFrtCents inp.vehicleClass tv
  let isEpc := decide (inp.vehicleClass = .privateCar) && decide (inp.propulsionType = .electric)
  let isNonPcEv := decide (inp.vehicleClass ≠ .privateCar) && decide (inp.propulsionType = .electric)
  let exceedsCliff := isEpc && decide (tv > cliff500kCents)
  let inOrdinary :=
    isEpc &&
      decide (epc2024StartDate.toKey ≤ inp.applicationDate.toKey) &&
      decide (inp.applicationDate.toKey ≤ ordinaryEpcEndDate.toKey)
  let transOrderOk :=
    match inp.orderOrShipmentDate with
    | some d => decide (d.toKey ≤ transOrderCutoffDate.toKey)
    | none => false
  let transAppOk :=
    decide (epcExpiryDate.toKey ≤ inp.applicationDate.toKey) &&
      decide (inp.applicationDate.toKey ≤ transAppDeadlineDate.toKey)
  let transQualified := isEpc && transOrderOk && transAppOk
  let ofoOldCarEligible :=
    decide (inp.oldPcHkRegYears ≥ ofoMinRegYears) &&
      decide (inp.oldPcContinuousOwnershipMonths ≥ ofoMinOwnMonths) &&
      (decide (inp.oldPcLicensedMonthsIn12m ≥ ofoMinLic12m) ||
        decide (inp.oldPcLicensedMonthsIn24m ≥ ofoMinLic24m))
  let ofoEligible := isEpc && inp.ofoReplacementElected && ofoOldCarEligible
  let (evRegime, evPotential) :=
    computeEvOutcome isNonPcEv isEpc inOrdinary transQualified exceedsCliff ofoEligible
      inp.applicationDate.toKey gross
  let disabledEligible :=
    decide (inp.vehicleClass = .privateCar) &&
      inp.disabledDriverExemptionElected &&
      !inp.disabledDriverUsedWithin5Years
  let disabledPotential :=
    if disabledEligible then privateCarGrossFrtCents (min tv disabledValueCapCents) else 0
  let mutualExcl := disabledEligible && decide (evPotential > 0)
  let (appliedKind, evApplied, disApplied) :=
    computeAppliedConcession disabledEligible isNonPcEv ofoEligible disabledPotential evPotential
  let totalConcession := evApplied + disApplied
  let netFrt := gross - totalConcession
  {
    evRegime := evRegime
    taxableValueCents := tv
    grossFrtCents := gross
    exceeds500kCliff := exceedsCliff
    inOrdinaryEpcWindow := inOrdinary
    transitionalGateQualified := transQualified
    ofoOldCarEligible := ofoOldCarEligible
    ofoEligible := ofoEligible
    evConcessionPotentialCents := evPotential
    disabledDriverExemptionEligible := disabledEligible
    disabledDriverExemptionPotentialCents := disabledPotential
    mutualExclusionTriggered := mutualExcl
    concessionsStacked := false
    concessionAppliedKind := appliedKind
    evConcessionAppliedCents := evApplied
    disabledDriverExemptionAppliedCents := disApplied
    totalConcessionCents := totalConcession
    netFrtCents := netFrt
  }

/-- `hk_vehicle_frt_eval`: first domain error, or the evaluated receipt. -/
def evalVehicleFrt (inp : VehicleFrtInput) : Except String VehicleFrtResult :=
  match inp.firstError with
  | some err => .error err
  | none => .ok (evalVehicleFrtUnchecked inp)

/-! ## Helper Lemmas -/

private theorem eval_ok_iff (inp : VehicleFrtInput) (r : VehicleFrtResult) :
    evalVehicleFrt inp = .ok r ↔ inp.firstError = none ∧ evalVehicleFrtUnchecked inp = r := by
  unfold evalVehicleFrt
  cases inp.firstError <;> simp

private theorem min_mono_left {a b c : Nat} (h : a ≤ b) : min a c ≤ min b c := by omega

private theorem privateCarGrossFrt_mono (tv₁ tv₂ : Nat) (h : tv₁ ≤ tv₂) :
    privateCarGrossFrtCents tv₁ ≤ privateCarGrossFrtCents tv₂ := by
  unfold privateCarGrossFrtCents
  dsimp only
  have h1 : (min tv₁ band150kCents * 46) / 100 ≤ (min tv₂ band150kCents * 46) / 100 :=
    Nat.div_le_div_right (Nat.mul_le_mul_right 46 (min_mono_left h))
  have h2 : (min (tv₁ - band150kCents) band150kCents * 86) / 100 ≤
      (min (tv₂ - band150kCents) band150kCents * 86) / 100 :=
    Nat.div_le_div_right (Nat.mul_le_mul_right 86 (min_mono_left (Nat.sub_le_sub_right h _)))
  have h3 : (min (tv₁ - disabledValueCapCents) band200kCents * 115) / 100 ≤
      (min (tv₂ - disabledValueCapCents) band200kCents * 115) / 100 :=
    Nat.div_le_div_right (Nat.mul_le_mul_right 115 (min_mono_left (Nat.sub_le_sub_right h _)))
  have h4 : ((tv₁ - cliff500kCents) * 132) / 100 ≤ ((tv₂ - cliff500kCents) * 132) / 100 :=
    Nat.div_le_div_right (Nat.mul_le_mul_right 132 (Nat.sub_le_sub_right h _))
  omega

private theorem privateCarGrossFrt_at_150k :
    privateCarGrossFrtCents 15000000 = 6900000 := by
  simp [privateCarGrossFrtCents, band150kCents, band200kCents, cliff500kCents, disabledValueCapCents]

private theorem privateCarGrossFrt_at_300k :
    privateCarGrossFrtCents disabledValueCapCents = disabledMaxExemptionCents := by
  simp [privateCarGrossFrtCents, band150kCents, band200kCents, cliff500kCents,
    disabledValueCapCents, disabledMaxExemptionCents]

private theorem privateCarGrossFrt_at_500k :
    privateCarGrossFrtCents 50000000 = 42800000 := by
  simp [privateCarGrossFrtCents, band150kCents, band200kCents, cliff500kCents, disabledValueCapCents]

private theorem privateCarGrossFrt_at_500001 :
    privateCarGrossFrtCents 50000100 = 42800132 := by
  simp [privateCarGrossFrtCents, band150kCents, band200kCents, cliff500kCents, disabledValueCapCents]

private theorem privateCarGrossFrt_le_max_at_300k (tv : Nat) :
    privateCarGrossFrtCents (min tv disabledValueCapCents) ≤ disabledMaxExemptionCents := by
  have h := privateCarGrossFrt_mono (min tv disabledValueCapCents) disabledValueCapCents (Nat.min_le_right _ _)
  rwa [privateCarGrossFrt_at_300k] at h

private theorem privateCarGrossFrt_min_le_self (tv : Nat) :
    privateCarGrossFrtCents (min tv disabledValueCapCents) ≤ privateCarGrossFrtCents tv :=
  privateCarGrossFrt_mono (min tv disabledValueCapCents) tv (Nat.min_le_left _ _)

private theorem computeEvOutcome_snd_le_gross
    (isNonPcEv isEpc inOrdinary transQualified exceedsCliff ofoEligible : Bool)
    (appDateKey gross : Nat) :
    (computeEvOutcome isNonPcEv isEpc inOrdinary transQualified exceedsCliff ofoEligible
      appDateKey gross).2 ≤ gross := by
  unfold computeEvOutcome
  cases isNonPcEv <;> cases isEpc <;> cases inOrdinary <;> cases transQualified <;>
    cases exceedsCliff <;> cases ofoEligible <;> simp [Nat.min_le_left]

private theorem computeAppliedConcession_excl
    (disabledEligible isNonPcEv ofoEligible : Bool) (disPot evPot : Nat) :
    let (_, evA, disA) := computeAppliedConcession disabledEligible isNonPcEv ofoEligible disPot evPot
    ¬ (0 < evA ∧ 0 < disA) ∧
      (disabledEligible = true → evA = 0 ∧ disA = disPot) ∧
      (disabledEligible = false → disA = 0 ∧ evA ≤ evPot) := by
  unfold computeAppliedConcession
  cases disabledEligible with
  | true => simp
  | false =>
    simp only [Bool.false_eq_true, ↓reduceIte]
    by_cases hPos : evPot > 0 <;> simp [hPos]

private theorem disabledPotential_le_gross (inp : VehicleFrtInput) :
    (evalVehicleFrtUnchecked inp).disabledDriverExemptionPotentialCents ≤
      (evalVehicleFrtUnchecked inp).grossFrtCents := by
  unfold evalVehicleFrtUnchecked
  dsimp only
  split
  · rename_i hDis
    have hPc : inp.vehicleClass = .privateCar := by
      simp only [Bool.and_eq_true, decide_eq_true_eq] at hDis
      exact hDis.1.1
    rw [hPc]
    exact privateCarGrossFrt_min_le_self _
  · exact Nat.zero_le _

private theorem disabledPotential_le_cap (inp : VehicleFrtInput) :
    (evalVehicleFrtUnchecked inp).disabledDriverExemptionPotentialCents ≤
      disabledMaxExemptionCents := by
  unfold evalVehicleFrtUnchecked
  dsimp only
  split
  · exact privateCarGrossFrt_le_max_at_300k _
  · exact Nat.zero_le _

private theorem not_epc_expiry_and_ordinary (d : YMD)
    (hPost : epcExpiryDate.toKey ≤ d.toKey) :
    decide (d.toKey ≤ ordinaryEpcEndDate.toKey) = false := by
  have hCmp : ordinaryEpcEndDate.toKey < epcExpiryDate.toKey := by decide
  apply decide_eq_false
  omega

/-! ## Statutory Theorems -/

/-- Progressive Private Car FRT brackets (46% / 86% / 115% / 132%) are monotone non-decreasing
    in taxable value, with exact statutory knots at HK$150k (`HK$69,000`), HK$300k (`HK$198,000`),
    and HK$500k (`HK$428,000`). -/
theorem cap330_private_car_frt_monotone (tv₁ tv₂ : Nat) (h : tv₁ ≤ tv₂) :
    privateCarGrossFrtCents tv₁ ≤ privateCarGrossFrtCents tv₂ ∧
      privateCarGrossFrtCents 15000000 = 6900000 ∧
      privateCarGrossFrtCents 30000000 = 19800000 ∧
      privateCarGrossFrtCents 50000000 = 42800000 :=
  ⟨privateCarGrossFrt_mono tv₁ tv₂ h,
   privateCarGrossFrt_at_150k,
   privateCarGrossFrt_at_300k,
   privateCarGrossFrt_at_500k⟩

/-- Exact HK$500,000 pre-tax hard cliff jump under transitional One-for-One (OfO): crossing from
    HK$500,000 (`50000000` cents) to HK$500,001 (`50000100` cents) jumps net FRT by exactly
    HK$172,501.32 (`17250132` cents = `17250000` lost OfO cap + `132` cents marginal 132% tax). -/
theorem cap330_ev_500k_cliff_jump (appDate orderDate : YMD)
    (regYrs ownMos lic12 lic24 : Nat)
    (hAppLo : epcExpiryDate.toKey ≤ appDate.toKey)
    (hAppHi : appDate.toKey ≤ transAppDeadlineDate.toKey)
    (hOrder : orderDate.toKey ≤ transOrderCutoffDate.toKey)
    (hReg : ofoMinRegYears ≤ regYrs)
    (hOwn : ofoMinOwnMonths ≤ ownMos)
    (hLic : ofoMinLic12m ≤ lic12 ∨ ofoMinLic24m ≤ lic24) :
    let mk (retail : Nat) : VehicleFrtInput := {
      applicationDate := appDate
      vehicleClass := .privateCar
      propulsionType := .electric
      publishedRetailPriceCents := retail
      orderOrShipmentDate := some orderDate
      ofoReplacementElected := true
      oldPcHkRegYears := regYrs
      oldPcContinuousOwnershipMonths := ownMos
      oldPcLicensedMonthsIn12m := lic12
      oldPcLicensedMonthsIn24m := lic24
      disabledDriverExemptionElected := false
      disabledDriverUsedWithin5Years := false
    }
    (evalVehicleFrtUnchecked (mk 50000100)).netFrtCents -
      (evalVehicleFrtUnchecked (mk 50000000)).netFrtCents = 17250132 := by
  intro mk
  have hLicBool : (decide (lic12 ≥ ofoMinLic12m) || decide (lic24 ≥ ofoMinLic24m)) = true := by
    cases hLic with
    | inl h1 => simp [h1]
    | inr h2 => simp [h2]
  have hAppLo' : decide (epcExpiryDate.toKey ≤ appDate.toKey) = true := decide_eq_true hAppLo
  have hAppHi' : decide (appDate.toKey ≤ transAppDeadlineDate.toKey) = true := decide_eq_true hAppHi
  have hOrder' : decide (orderDate.toKey ≤ transOrderCutoffDate.toKey) = true := decide_eq_true hOrder
  have hReg' : decide (regYrs ≥ ofoMinRegYears) = true := decide_eq_true hReg
  have hOwn' : decide (ownMos ≥ ofoMinOwnMonths) = true := decide_eq_true hOwn
  have hNotOrd : decide (appDate.toKey ≤ ordinaryEpcEndDate.toKey) = false :=
    not_epc_expiry_and_ordinary appDate hAppLo
  simp [evalVehicleFrtUnchecked, computeEvOutcome, computeAppliedConcession, mk, grossFrtCents,
    privateCarGrossFrt_at_500k, privateCarGrossFrt_at_500001,
    cliff500kCents, epcOfoCapCents,
    hAppLo', hAppHi', hOrder', hReg', hOwn', hLicBool, hNotOrd]

/-- Post-`2026-04-01` e-PC concession expiry and hard cliff: for any electric private car with
    `applicationDate ≥ 2026-04-01`, `evConcessionPotentialCents = 0` whenever the transitional
    gate fails (`orderDate` missing or `> 2026-02-25`, or `applicationDate > 2027-02-24`) OR
    whenever `taxableValueCents > HK$500,000`. -/
theorem cap330_post_20260401_epc_expiry (inp : VehicleFrtInput) (r : VehicleFrtResult)
    (h : evalVehicleFrt inp = .ok r)
    (hPc : inp.vehicleClass = .privateCar)
    (hEv : inp.propulsionType = .electric)
    (hPost : epcExpiryDate.toKey ≤ inp.applicationDate.toKey) :
    (r.transitionalGateQualified = false → r.evConcessionPotentialCents = 0) ∧
      (cliff500kCents < r.taxableValueCents → r.evConcessionPotentialCents = 0) ∧
      (inp.orderOrShipmentDate = none → r.evConcessionPotentialCents = 0) ∧
      (∀ od, inp.orderOrShipmentDate = some od → transOrderCutoffDate.toKey < od.toKey →
        r.evConcessionPotentialCents = 0) ∧
      (transAppDeadlineDate.toKey < inp.applicationDate.toKey →
        r.evConcessionPotentialCents = 0) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  have hNotOrd : decide (inp.applicationDate.toKey ≤ ordinaryEpcEndDate.toKey) = false :=
    not_epc_expiry_and_ordinary inp.applicationDate hPost
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro hNoTrans
    simp only [evalVehicleFrtUnchecked, hPc, hEv, hNotOrd] at hNoTrans ⊢
    simp only [decide_true, Bool.true_and, Bool.and_false] at hNoTrans ⊢
    rw [hNoTrans]
    simp [computeEvOutcome]
  · intro hCliff
    have hC : decide (inp.publishedRetailPriceCents + inp.optionalAccessoriesCents +
        inp.extendedWarrantyCents + inp.td469PostRegAccessoriesCents > cliff500kCents) = true :=
      decide_eq_true hCliff
    simp only [evalVehicleFrtUnchecked, hPc, hEv, hNotOrd, hC, decide_true,
      Bool.true_and, Bool.and_false, Bool.false_and, Bool.false_or, ne_eq, not_true_eq_false,
      decide_false, Bool.false_eq_true, ↓reduceIte, computeEvOutcome]
    split <;> split <;> simp
  · intro hNone
    simp [evalVehicleFrtUnchecked, computeEvOutcome, hPc, hEv, hNotOrd, hNone]
  · intro od hSome hLate
    have hFalse : decide (od.toKey ≤ transOrderCutoffDate.toKey) = false := by
      apply decide_eq_false
      omega
    simp [evalVehicleFrtUnchecked, computeEvOutcome, hPc, hEv, hNotOrd, hSome, hFalse]
  · intro hLateApp
    have hFalse : decide (inp.applicationDate.toKey ≤ transAppDeadlineDate.toKey) = false := by
      apply decide_eq_false
      omega
    simp [evalVehicleFrtUnchecked, computeEvOutcome, hPc, hEv, hNotOrd, hFalse]

/-- Disabled Driver FRT exemption and EV / OfO concessions are strictly mutually exclusive:
    they never stack, total concession equals their sum (at most one non-zero), net FRT + total
    concession equals gross FRT, and whenever the disabled driver exemption is eligible it
    applies alone (zero EV/OfO concession applied) and is capped at HK$198,000. -/
theorem cap330_disabled_vs_ofo_exclusivity (inp : VehicleFrtInput) (r : VehicleFrtResult)
    (h : evalVehicleFrt inp = .ok r) :
    r.concessionsStacked = false ∧
      ¬ (0 < r.evConcessionAppliedCents ∧ 0 < r.disabledDriverExemptionAppliedCents) ∧
      r.totalConcessionCents =
        r.evConcessionAppliedCents + r.disabledDriverExemptionAppliedCents ∧
      r.netFrtCents + r.totalConcessionCents = r.grossFrtCents ∧
      r.disabledDriverExemptionAppliedCents ≤ disabledMaxExemptionCents ∧
      (r.disabledDriverExemptionEligible = true →
        r.evConcessionAppliedCents = 0 ∧
          r.disabledDriverExemptionAppliedCents = r.disabledDriverExemptionPotentialCents) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  have hEvLe : (evalVehicleFrtUnchecked inp).evConcessionPotentialCents ≤
      (evalVehicleFrtUnchecked inp).grossFrtCents :=
    computeEvOutcome_snd_le_gross _ _ _ _ _ _ _ _
  have hDisLe := disabledPotential_le_gross inp
  have hDisCap := disabledPotential_le_cap inp
  let disElig := decide (inp.vehicleClass = .privateCar) &&
    inp.disabledDriverExemptionElected && !inp.disabledDriverUsedWithin5Years
  let isNonPcEv := decide (inp.vehicleClass ≠ .privateCar) && decide (inp.propulsionType = .electric)
  let ofoElig := (decide (inp.vehicleClass = .privateCar) && decide (inp.propulsionType = .electric)) &&
    inp.ofoReplacementElected &&
    (decide (inp.oldPcHkRegYears ≥ ofoMinRegYears) &&
      decide (inp.oldPcContinuousOwnershipMonths ≥ ofoMinOwnMonths) &&
      (decide (inp.oldPcLicensedMonthsIn12m ≥ ofoMinLic12m) ||
        decide (inp.oldPcLicensedMonthsIn24m ≥ ofoMinLic24m)))
  have hApp := computeAppliedConcession_excl disElig isNonPcEv ofoElig
    (evalVehicleFrtUnchecked inp).disabledDriverExemptionPotentialCents
    (evalVehicleFrtUnchecked inp).evConcessionPotentialCents
  have hEvEq : (evalVehicleFrtUnchecked inp).evConcessionAppliedCents =
      (computeAppliedConcession disElig isNonPcEv ofoElig
        (evalVehicleFrtUnchecked inp).disabledDriverExemptionPotentialCents
        (evalVehicleFrtUnchecked inp).evConcessionPotentialCents).2.1 := rfl
  have hDisEq : (evalVehicleFrtUnchecked inp).disabledDriverExemptionAppliedCents =
      (computeAppliedConcession disElig isNonPcEv ofoElig
        (evalVehicleFrtUnchecked inp).disabledDriverExemptionPotentialCents
        (evalVehicleFrtUnchecked inp).evConcessionPotentialCents).2.2 := rfl
  have hTotEq : (evalVehicleFrtUnchecked inp).totalConcessionCents =
      (evalVehicleFrtUnchecked inp).evConcessionAppliedCents +
        (evalVehicleFrtUnchecked inp).disabledDriverExemptionAppliedCents := rfl
  refine ⟨rfl, ?_, rfl, ?_, ?_, ?_⟩
  · rw [hEvEq, hDisEq]
    exact hApp.1
  · have hTotLe : (evalVehicleFrtUnchecked inp).totalConcessionCents ≤
        (evalVehicleFrtUnchecked inp).grossFrtCents := by
      rw [hTotEq, hEvEq, hDisEq]
      cases hD : disElig with
      | true =>
        simp only [computeAppliedConcession, ↓reduceIte]
        omega
      | false =>
        simp only [computeAppliedConcession, Bool.false_eq_true, ↓reduceIte]
        split <;> simp <;> omega
    change (evalVehicleFrtUnchecked inp).grossFrtCents -
      (evalVehicleFrtUnchecked inp).totalConcessionCents +
      (evalVehicleFrtUnchecked inp).totalConcessionCents =
      (evalVehicleFrtUnchecked inp).grossFrtCents
    omega
  · rw [hDisEq]
    cases hD : disElig with
    | true =>
      simp only [computeAppliedConcession, ↓reduceIte]
      exact hDisCap
    | false =>
      simp only [computeAppliedConcession, Bool.false_eq_true, ↓reduceIte]
      split <;> simp
  · intro hD
    rw [hEvEq, hDisEq]
    exact hApp.2.1 hD

/-- Exact gross FRT formulas for all non-private-car classes and full 100% EV waiver for every
    electric non-private-car (commercial vehicle, motorcycle, motor tricycle). -/
theorem cap330_other_classes_and_ev_waiver_exact (inp : VehicleFrtInput) (r : VehicleFrtResult)
    (h : evalVehicleFrt inp = .ok r) :
    (inp.vehicleClass = .motorcycleOrTricycle → r.grossFrtCents = (r.taxableValueCents * 35) / 100) ∧
      (inp.vehicleClass = .nonVanGoodsVehicle → r.grossFrtCents = (r.taxableValueCents * 15) / 100) ∧
      (inp.vehicleClass = .vanLgvLe19t → r.grossFrtCents = vanLgvLe19tGrossFrtCents r.taxableValueCents) ∧
      (inp.vehicleClass = .vanLgvGt19t → r.grossFrtCents = (r.taxableValueCents * 17) / 100) ∧
      (inp.vehicleClass = .taxiBusLightbusSpv → r.grossFrtCents = (r.taxableValueCents * 37) / 1000) ∧
      (inp.vehicleClass ≠ .privateCar → inp.propulsionType = .electric →
        r.evConcessionPotentialCents = r.grossFrtCents ∧ r.netFrtCents = 0) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  refine ⟨fun hc => by simp [evalVehicleFrtUnchecked, grossFrtCents, hc],
    fun hc => by simp [evalVehicleFrtUnchecked, grossFrtCents, hc],
    fun hc => by simp [evalVehicleFrtUnchecked, grossFrtCents, hc],
    fun hc => by simp [evalVehicleFrtUnchecked, grossFrtCents, hc],
    fun hc => by simp [evalVehicleFrtUnchecked, grossFrtCents, hc],
    ?_⟩
  intro hNonPc hEv
  refine ⟨by simp [evalVehicleFrtUnchecked, computeEvOutcome, hNonPc, hEv], ?_⟩
  simp only [evalVehicleFrtUnchecked, computeEvOutcome, computeAppliedConcession, hNonPc, hEv,
    decide_false, Bool.false_and, decide_true, Bool.true_and, ne_eq, not_false_eq_true,
    ↓reduceIte, Bool.false_eq_true]
  by_cases hPos : 0 < grossFrtCents inp.vehicleClass
      (inp.publishedRetailPriceCents + inp.optionalAccessoriesCents +
        inp.extendedWarrantyCents + inp.td469PostRegAccessoriesCents)
  · simp [hPos]
  · simp [hPos]; omega

/-- Taxable value equals the exact sum of published retail price, optional accessories, extended
    warranty, and TD469 post-registration accessories; Disabled Driver potential is capped at
    HK$198,000 and equals HK$198,000 whenever taxable value reaches HK$300,000. -/
theorem cap330_taxable_value_and_disabled_cap (inp : VehicleFrtInput) (r : VehicleFrtResult)
    (h : evalVehicleFrt inp = .ok r) :
    r.taxableValueCents =
      inp.publishedRetailPriceCents + inp.optionalAccessoriesCents +
        inp.extendedWarrantyCents + inp.td469PostRegAccessoriesCents ∧
      r.disabledDriverExemptionPotentialCents ≤ disabledMaxExemptionCents ∧
      (r.disabledDriverExemptionEligible = true →
        disabledValueCapCents ≤ r.taxableValueCents →
        r.disabledDriverExemptionPotentialCents = disabledMaxExemptionCents) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  refine ⟨rfl, disabledPotential_le_cap inp, ?_⟩
  intro hDis hGe
  unfold evalVehicleFrtUnchecked at hDis hGe ⊢
  dsimp only at hDis hGe ⊢
  rw [ite_eq_left hDis]
  have hMin : min (inp.publishedRetailPriceCents + inp.optionalAccessoriesCents +
      inp.extendedWarrantyCents + inp.td469PostRegAccessoriesCents) disabledValueCapCents =
      disabledValueCapCents := Nat.min_eq_right hGe
  rw [hMin, privateCarGrossFrt_at_300k]

/-! ## CLI Subcommand -/

/-- Theorems cited by a Tier 3 receipt (`LEAN_THEOREMS` in the Python plugin). -/
def cap330LeanTheorems : List String := [
  "HKRules.Rules.Cap330.VehicleFrtEv.cap330_private_car_frt_monotone",
  "HKRules.Rules.Cap330.VehicleFrtEv.cap330_ev_500k_cliff_jump",
  "HKRules.Rules.Cap330.VehicleFrtEv.cap330_post_20260401_epc_expiry",
  "HKRules.Rules.Cap330.VehicleFrtEv.cap330_disabled_vs_ofo_exclusivity",
  "HKRules.Rules.Cap330.VehicleFrtEv.cap330_other_classes_and_ev_waiver_exact",
  "HKRules.Rules.Cap330.VehicleFrtEv.cap330_taxable_value_and_disabled_cap"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  match (if !s.isEmpty && s.all Char.isDigit then s.toNat? else none) with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBool01 (label s : String) : Except String Bool :=
  if s == "1" then .ok true
  else if s == "0" then .ok false
  else .error s!"Invalid boolean flag (expected 0 or 1) for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  if s == "none" then .ok none else (parseIsoStrict label s).map some

private def parseVehicleClass (s : String) : Except String VehicleClass :=
  match VehicleClass.all.find? (·.toSlug == s) with
  | some vc => .ok vc
  | none => .error s!"Invalid vehicle_class: {s}"

private def parsePropulsion (s : String) : Except String PropulsionType :=
  match PropulsionType.all.find? (·.toSlug == s) with
  | some pt => .ok pt
  | none => .error s!"Invalid propulsion_type: {s}"

/--
  `hk-rules cap330-vehicle-frt <application_date> <vehicle_class> <propulsion_type>
  <published_retail_price_cents> <optional_accessories_cents> <extended_warranty_cents>
  <td469_post_reg_accessories_cents> <order_or_shipment_date|none> <ofo_replacement_elected:0|1>
  <old_pc_hk_reg_years> <old_pc_continuous_ownership_months> <old_pc_licensed_months_in_12m>
  <old_pc_licensed_months_in_24m> <disabled_driver_exemption_elected:0|1>
  <disabled_driver_used_within_5_years:0|1>`.
  Python alone adds `fact_provenance`, `lean_theorem_kinds`, and `schedule_coverage_*` (stepping down
  to `tier1_official_vectors` past `covered_until`).
-/
def evalVehicleFrtCli (appDateStr vcStr ptStr retailStr accStr warStr td469Str orderStr ofoStr
    regYrsStr ownMosStr lic12Str lic24Str disStr disUsedStr : String) : Except String String := do
  let inp : VehicleFrtInput := {
    applicationDate := ← parseIsoStrict "application_date" appDateStr
    vehicleClass := ← parseVehicleClass vcStr
    propulsionType := ← parsePropulsion ptStr
    publishedRetailPriceCents := ← parseNatStrict "published_retail_price_cents" retailStr
    optionalAccessoriesCents := ← parseNatStrict "optional_accessories_cents" accStr
    extendedWarrantyCents := ← parseNatStrict "extended_warranty_cents" warStr
    td469PostRegAccessoriesCents := ← parseNatStrict "td469_post_reg_accessories_cents" td469Str
    orderOrShipmentDate := ← parseOptIsoStrict "order_or_shipment_date" orderStr
    ofoReplacementElected := ← parseBool01 "ofo_replacement_elected" ofoStr
    oldPcHkRegYears := ← parseNatStrict "old_pc_hk_reg_years" regYrsStr
    oldPcContinuousOwnershipMonths := ← parseNatStrict "old_pc_continuous_ownership_months" ownMosStr
    oldPcLicensedMonthsIn12m := ← parseNatStrict "old_pc_licensed_months_in_12m" lic12Str
    oldPcLicensedMonthsIn24m := ← parseNatStrict "old_pc_licensed_months_in_24m" lic24Str
    disabledDriverExemptionElected := ← parseBool01 "disabled_driver_exemption_elected" disStr
    disabledDriverUsedWithin5Years := ← parseBool01 "disabled_driver_used_within_5_years" disUsedStr
  }
  let r ← evalVehicleFrt inp
  let orderOut := match inp.orderOrShipmentDate with | some d => d.toISO | none => ""
  return jObj [
    ("ok", jBool true),
    ("rule_id", jStr "td.cap330.motor_vehicle_frt_and_ev_2026"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("regime_applied", jStr r.evRegime),
    ("application_date", jStr inp.applicationDate.toISO),
    ("order_or_shipment_date", jStr orderOut),
    ("vehicle_class", jStr inp.vehicleClass.toSlug),
    ("propulsion_type", jStr inp.propulsionType.toSlug),
    ("taxable_value_cents", jNat r.taxableValueCents),
    ("gross_frt_cents", jNat r.grossFrtCents),
    ("exceeds_500k_cliff", jBool r.exceeds500kCliff),
    ("in_ordinary_epc_window", jBool r.inOrdinaryEpcWindow),
    ("transitional_gate_qualified", jBool r.transitionalGateQualified),
    ("ofo_old_car_eligible", jBool r.ofoOldCarEligible),
    ("ofo_eligible", jBool r.ofoEligible),
    ("ev_concession_potential_cents", jNat r.evConcessionPotentialCents),
    ("disabled_driver_exemption_eligible", jBool r.disabledDriverExemptionEligible),
    ("disabled_driver_exemption_potential_cents", jNat r.disabledDriverExemptionPotentialCents),
    ("mutual_exclusion_triggered", jBool r.mutualExclusionTriggered),
    ("concessions_stacked", jBool r.concessionsStacked),
    ("concession_applied_kind", jStr r.concessionAppliedKind),
    ("ev_concession_applied_cents", jNat r.evConcessionAppliedCents),
    ("disabled_driver_exemption_applied_cents", jNat r.disabledDriverExemptionAppliedCents),
    ("total_concession_cents", jNat r.totalConcessionCents),
    ("net_frt_cents", jNat r.netFrtCents),
    ("lean_theorems", jArr (cap330LeanTheorems.map jStr))
  ]

private def runVehicleFrtCli (args : List String) : IO UInt32 := do
  match args with
  | [appDateStr, vcStr, ptStr, retailStr, accStr, warStr, td469Str, orderStr, ofoStr,
      regYrsStr, ownMosStr, lic12Str, lic24Str, disStr, disUsedStr] =>
    match evalVehicleFrtCli appDateStr vcStr ptStr retailStr accStr warStr td469Str orderStr ofoStr
        regYrsStr ownMosStr lic12Str lic24Str disStr disUsedStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap330-vehicle-frt <application_date> <vehicle_class> <propulsion_type> <published_retail_price_cents> <optional_accessories_cents> <extended_warranty_cents> <td469_post_reg_accessories_cents> <order_or_shipment_date|none> <ofo_replacement_elected:0|1> <old_pc_hk_reg_years> <old_pc_continuous_ownership_months> <old_pc_licensed_months_in_12m> <old_pc_licensed_months_in_24m> <disabled_driver_exemption_elected:0|1> <disabled_driver_used_within_5_years:0|1>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap330-vehicle-frt", runVehicleFrtCli)
]

end HKRules.Rules.Cap330.VehicleFrtEv
