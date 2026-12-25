/-
  HKRules.Rules.Cap109.DutiableCommodities
  Clean-room formalization of Hong Kong Cap. 109 (Dutiable Commodities Ordinance)
  and Cap. 109G (Dutiable Commodities (Exempted Quantities) Notice):
  - Sch. 1 Part I: Liquor duty (>30% ABV, two-tier 100% first HK$200 + 10% remainder
    from 11 a.m. on 2024-10-16, per-litre normalization above 1 L, HK$160/L unknown
    value fallback below 12 L)
  - Sch. 1 Part II: Tobacco duty (2014-02-27 / 2023-02-22 / 2024-02-28 11 a.m. cutoffs,
    90 mm cigarette stick-length rule, cigars / Chinese prepared / other tobacco)
  - Sch. 1 Part III: Hydrocarbon oil duty
  - Sch. 1 Part IV: Methyl alcohol duty (HK$840/hL + HK$28.10/hL per full 1% above 30%)
  - Cap. 109G ss. 1–2 & Cap. 109 ss. 34A, 47A, Sch. 3: Passenger duty-free allowances
    (1 L liquor, 19 cigarettes / 25 g cigars or single whole cigar / 25 g other tobacco,
    HKID 24h rule for liquor only, compounding penalty 5x duty + fixed sum up to
    HK$10,000 duty value limit)
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap109.DutiableCommodities

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json

/-! ## Statutory Constants & Pinned Schedule -/

def supportedFromDate : YMD := { year := 2014, month := 2, day := 27 }
def scheduleCoveredUntil : YMD := { year := 2027, month := 1, day := 31 }

def cap109Schedule : DatedSchedule := {
  coveredFrom? := none
  coveredUntil := scheduleCoveredUntil
  coverageKind := .annualReview
}

def maxItems : Nat := 50
def maxCents : Nat := 1000000000000
def maxQuantity : Nat := 1000000
def maxMl : Nat := 10000000000
def maxMg : Nat := 1000000000000
def maxCigarettes : Nat := 1000000000
def maxStrengthBps : Nat := 10000
def maxCigLenTenthsMm : Nat := 10000
def maxAgeYears : Nat := 130
def maxHoursOutside : Nat := 1000000

-- Liquor constants (Sch. 1 Part I)
def liquorDutiableAboveBps : Nat := 3000
def liquorNormaliseAboveMl : Nat := 1000
def liquorUnknownValueCentsPerLitre : Nat := 16000
def liquorUnknownValueBelowMl : Nat := 12000
def liquorTwoTierCutoff : YMD := { year := 2024, month := 10, day := 16 }
def liquorFirstTierCents : Nat := 20000
def liquorRemainderBps : Nat := 1000

-- Tobacco constants (Sch. 1 Part II)
def tobaccoCutoff2023 : YMD := { year := 2023, month := 2, day := 22 }
def tobaccoCutoff2024 : YMD := { year := 2024, month := 2, day := 28 }
def cigaretteLengthStepTenthsMm : Nat := 900

-- Methyl alcohol constants (Sch. 1 Part IV)
def methylBaseCentsPerHl : Nat := 84000
def methylExtraCentsPerHlPerPct : Nat := 2810
def methylExtraAbovePct : Nat := 30

-- Passenger constants (Cap. 109G & Cap. 109 Sch. 3)
def passengerMinAgeYears : Nat := 18
def passengerHkidMinHours : Nat := 24
def passengerLiquorMl : Nat := 1000
def passengerCigarettes : Nat := 19
def passengerCigarsMg : Nat := 25000
def passengerOtherTobaccoMg : Nat := 25000
def compoundingDutyMultiple : Nat := 5
def compoundingDutyValueLimitCents : Nat := 1000000
def compoundingFixedCutoff2025 : YMD := { year := 2025, month := 9, day := 19 }
def compoundingFixedPre2025Cents : Nat := 200000
def compoundingFixedFrom2025Cents : Nat := 500000

/-! ## Exported Theorem Lists -/

def liquorLeanTheorems : List String := [
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
  "HKRules.Rules.Cap109.DutiableCommodities.liquor_item_zero_rated_iff_le_3000",
  "HKRules.Rules.Cap109.DutiableCommodities.liquor_item_duty_conservation",
  "HKRules.Rules.Cap109.DutiableCommodities.liquor_two_tier_le_value",
  "HKRules.Rules.Cap109.DutiableCommodities.liquor_two_tier_mono_value",
  "HKRules.Rules.Cap109.DutiableCommodities.liquor_unknown_value_step_down",
  "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down"
]

def tobaccoLeanTheorems : List String := [
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
  "HKRules.Rules.Cap109.DutiableCommodities.sticks_charged_pos_and_mono",
  "HKRules.Rules.Cap109.DutiableCommodities.tobacco_rate_monotone_in_date",
  "HKRules.Rules.Cap109.DutiableCommodities.tobacco_duty_conservation",
  "HKRules.Rules.Cap109.DutiableCommodities.tobacco_duty_mono_cigarettes",
  "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down"
]

def oilLeanTheorems : List String := [
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
  "HKRules.Rules.Cap109.DutiableCommodities.oil_euro_v_diesel_zero",
  "HKRules.Rules.Cap109.DutiableCommodities.oil_duty_mono_volume",
  "HKRules.Rules.Cap109.DutiableCommodities.oil_rate_bounded_by_leaded_petrol",
  "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down"
]

def methylAlcoholLeanTheorems : List String := [
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
  "HKRules.Rules.Cap109.DutiableCommodities.methyl_base_rate_at_or_below_30_pct",
  "HKRules.Rules.Cap109.DutiableCommodities.methyl_duty_mono_strength",
  "HKRules.Rules.Cap109.DutiableCommodities.methyl_fractional_percent_step_down",
  "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down"
]

def passengerLeanTheorems : List String := [
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
  "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
  "HKRules.Rules.Cap109.DutiableCommodities.passenger_refused_zero_allowances",
  "HKRules.Rules.Cap109.DutiableCommodities.passenger_24h_rule_liquor_only",
  "HKRules.Rules.Cap109.DutiableCommodities.passenger_liquor_zero_allowance_exact",
  "HKRules.Rules.Cap109.DutiableCommodities.passenger_total_duty_decomposition",
  "HKRules.Rules.Cap109.DutiableCommodities.passenger_penalty_ceiling_and_zero",
  "HKRules.Rules.Cap109.DutiableCommodities.passenger_compounding_fixed_mono",
  "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down"
]

/-! ## Shared Arithmetic & Routing Helpers -/

/-- Exact half-up integer rounding: `floor(numerator / denominator + 1/2)`. -/
def nearest (numerator denominator : Nat) : Nat :=
  (2 * numerator + denominator) / (2 * denominator)

def applyCoverageGuard (day : YMD) (baseTier : VerificationTier) : VerificationTier :=
  stepDownIfPast cap109Schedule day baseTier

/-! ## Mode 1: Liquor Duty (Sch. 1 Part I) -/

inductive LiquorRate where
  | fullValue
  | twoTier (firstTierCents remainderBps : Nat)
  deriving Repr, DecidableEq

def liquorRateOn (day : YMD) (before11am : Bool) : LiquorRate :=
  if day.toKey < liquorTwoTierCutoff.toKey || (day.toKey == liquorTwoTierCutoff.toKey && before11am) then
    .fullValue
  else
    .twoTier liquorFirstTierCents liquorRemainderBps

inductive LiquorBasis where
  | zeroRated
  | unknownValue160PerLitre
  | fullValue
  | twoTierByBottle
  | twoTierByValuePerLitre
  deriving Repr, DecidableEq

def LiquorBasis.toSlug : LiquorBasis → String
  | .zeroRated => "zero_rated"
  | .unknownValue160PerLitre => "unknown_value_160_per_litre"
  | .fullValue => "full_value"
  | .twoTierByBottle => "two_tier_by_bottle"
  | .twoTierByValuePerLitre => "two_tier_by_value_per_litre"

structure LiquorItemInput where
  volumeMl : Nat
  strengthBps : Nat
  valueCents? : Option Nat
  quantity : Nat
  deriving Repr, DecidableEq

structure LiquorRow where
  basis : LiquorBasis
  volumeMl : Nat
  quantity : Nat
  dutyEachCents : Nat
  dutyCents : Nat
  deriving Repr, DecidableEq

def twoTierDutyCents (volumeMl valueCents firstTierCents remainderBps : Nat) : Nat :=
  let large := volumeMl > liquorNormaliseAboveMl
  let first := firstTierCents * (if large then volumeMl else 1000)
  let tiered := Nat.min (valueCents * 1000) first
  nearest (tiered * 10000 + (valueCents * 1000 - tiered) * remainderBps) 10000000

def evalLiquorItem (rate : LiquorRate) (item : LiquorItemInput) : LiquorRow :=
  if item.strengthBps ≤ liquorDutiableAboveBps then
    { basis := .zeroRated
      volumeMl := item.volumeMl
      quantity := item.quantity
      dutyEachCents := 0
      dutyCents := 0 }
  else
    match item.valueCents? with
    | none =>
      let duty := nearest (item.volumeMl * liquorUnknownValueCentsPerLitre) 1000
      { basis := .unknownValue160PerLitre
        volumeMl := item.volumeMl
        quantity := item.quantity
        dutyEachCents := duty
        dutyCents := duty * item.quantity }
    | some val =>
      match rate with
      | .fullValue =>
        { basis := .fullValue
          volumeMl := item.volumeMl
          quantity := item.quantity
          dutyEachCents := val
          dutyCents := val * item.quantity }
      | .twoTier firstTierCents remainderBps =>
        let large := item.volumeMl > liquorNormaliseAboveMl
        let duty := twoTierDutyCents item.volumeMl val firstTierCents remainderBps
        let basis := if large then LiquorBasis.twoTierByValuePerLitre else LiquorBasis.twoTierByBottle
        { basis := basis
          volumeMl := item.volumeMl
          quantity := item.quantity
          dutyEachCents := duty
          dutyCents := duty * item.quantity }

def sumLiquorDutyCents : List LiquorRow → Nat
  | [] => 0
  | r :: rs => r.dutyCents + sumLiquorDutyCents rs

def sumUnknownMl : List LiquorRow → Nat
  | [] => 0
  | r :: rs =>
    let add := if r.basis == .unknownValue160PerLitre then r.volumeMl * r.quantity else 0
    add + sumUnknownMl rs

def sumLiquorVolumeMl : List LiquorRow → Nat
  | [] => 0
  | r :: rs => r.volumeMl * r.quantity + sumLiquorVolumeMl rs

structure LiquorResult where
  items : List LiquorRow
  dutyCents : Nat
  unknownMl : Nat
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalLiquorCore (day : YMD) (before11am : Bool) (items : List LiquorItemInput) : LiquorResult :=
  let rate := liquorRateOn day before11am
  let rows := items.map (evalLiquorItem rate)
  let unkMl := sumUnknownMl rows
  let baseTier := if unkMl > 0 then VerificationTier.tier1OfficialVectors else VerificationTier.tier3Lean4Proved
  { items := rows
    dutyCents := sumLiquorDutyCents rows
    unknownMl := unkMl
    verificationTier := applyCoverageGuard day baseTier }

/-! ## Mode 2: Tobacco Duty (Sch. 1 Part II) -/

structure TobaccoRate where
  cigarettesPer1000 : Nat
  cigarsPerKg : Nat
  chinesePreparedPerKg : Nat
  otherPerKg : Nat
  deriving Repr, DecidableEq

def tobaccoRate2014 : TobaccoRate := {
  cigarettesPer1000 := 190600
  cigarsPerKg := 245500
  chinesePreparedPerKg := 46800
  otherPerKg := 230900
}

def tobaccoRate2023 : TobaccoRate := {
  cigarettesPer1000 := 250600
  cigarsPerKg := 322800
  chinesePreparedPerKg := 61500
  otherPerKg := 303600
}

def tobaccoRate2024 : TobaccoRate := {
  cigarettesPer1000 := 330600
  cigarsPerKg := 425800
  chinesePreparedPerKg := 81100
  otherPerKg := 400500
}

def tobaccoRateOn (day : YMD) (before11am : Bool) : TobaccoRate :=
  if day.toKey > tobaccoCutoff2024.toKey || (day.toKey == tobaccoCutoff2024.toKey && !before11am) then
    tobaccoRate2024
  else if day.toKey > tobaccoCutoff2023.toKey || (day.toKey == tobaccoCutoff2023.toKey && !before11am) then
    tobaccoRate2023
  else
    tobaccoRate2014

structure TobaccoAmounts where
  cigarettes : Nat
  cigarsMg : Nat
  chinesePreparedMg : Nat
  otherMg : Nat
  deriving Repr, DecidableEq

def TobaccoAmounts.anyPositive (a : TobaccoAmounts) : Bool :=
  a.cigarettes > 0 || a.cigarsMg > 0 || a.chinesePreparedMg > 0 || a.otherMg > 0

def sticksCharged (cigLenTenthsMm? : Option Nat) : Nat :=
  let len := cigLenTenthsMm?.getD cigaretteLengthStepTenthsMm
  (len + cigaretteLengthStepTenthsMm - 1) / cigaretteLengthStepTenthsMm

structure TobaccoUnits where
  cigarettes : Nat
  cigarsMg : Nat
  chinesePreparedMg : Nat
  otherMg : Nat
  deriving Repr, DecidableEq

def tobaccoUnits (rate : TobaccoRate) (sticks : Nat) : TobaccoUnits := {
  cigarettes := rate.cigarettesPer1000 * 1000 * sticks
  cigarsMg := rate.cigarsPerKg
  chinesePreparedMg := rate.chinesePreparedPerKg
  otherMg := rate.otherPerKg
}

structure TobaccoDutyBreakdown where
  cigarettes : Nat
  cigarsMg : Nat
  chinesePreparedMg : Nat
  otherMg : Nat
  deriving Repr, DecidableEq

def TobaccoDutyBreakdown.total (b : TobaccoDutyBreakdown) : Nat :=
  b.cigarettes + b.cigarsMg + b.chinesePreparedMg + b.otherMg

def computeTobaccoDuty (amounts : TobaccoAmounts) (units : TobaccoUnits) : TobaccoDutyBreakdown := {
  cigarettes := if amounts.cigarettes > 0 then nearest (amounts.cigarettes * units.cigarettes) 1000000 else 0
  cigarsMg := if amounts.cigarsMg > 0 then nearest (amounts.cigarsMg * units.cigarsMg) 1000000 else 0
  chinesePreparedMg :=
    if amounts.chinesePreparedMg > 0 then nearest (amounts.chinesePreparedMg * units.chinesePreparedMg) 1000000 else 0
  otherMg := if amounts.otherMg > 0 then nearest (amounts.otherMg * units.otherMg) 1000000 else 0
}

structure TobaccoResult where
  sticksPerCigarette : Nat
  breakdown : TobaccoDutyBreakdown
  dutyCents : Nat
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalTobaccoCore (day : YMD) (before11am : Bool) (amounts : TobaccoAmounts)
    (cigLenTenthsMm? : Option Nat) : TobaccoResult :=
  let sticks := sticksCharged cigLenTenthsMm?
  let units := tobaccoUnits (tobaccoRateOn day before11am) sticks
  let brk := computeTobaccoDuty amounts units
  { sticksPerCigarette := sticks
    breakdown := brk
    dutyCents := brk.total
    verificationTier := applyCoverageGuard day .tier3Lean4Proved }

/-! ## Mode 3: Hydrocarbon Oil Duty (Sch. 1 Part III) -/

inductive OilType where
  | aircraftSpirit
  | leadedPetrol
  | unleadedPetrol
  | lightDiesel
  | ultraLowSulphurDiesel
  | euroVDiesel
  deriving Repr, DecidableEq

def parseOilType (s : String) : Option OilType :=
  match s with
  | "aircraft_spirit" => some .aircraftSpirit
  | "leaded_petrol" => some .leadedPetrol
  | "unleaded_petrol" => some .unleadedPetrol
  | "light_diesel" => some .lightDiesel
  | "ultra_low_sulphur_diesel" => some .ultraLowSulphurDiesel
  | "euro_v_diesel" => some .euroVDiesel
  | _ => none

def oilRateCentsPerLitre : OilType → Nat
  | .aircraftSpirit => 651
  | .leadedPetrol => 682
  | .unleadedPetrol => 606
  | .lightDiesel => 289
  | .ultraLowSulphurDiesel => 289
  | .euroVDiesel => 0

structure OilResult where
  rateCentsPerLitre : Nat
  dutyCents : Nat
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalOilCore (day : YMD) (oilType : OilType) (volumeMl : Nat) : OilResult :=
  let rate := oilRateCentsPerLitre oilType
  { rateCentsPerLitre := rate
    dutyCents := nearest (volumeMl * rate) 1000
    verificationTier := applyCoverageGuard day .tier3Lean4Proved }

/-! ## Mode 4: Methyl Alcohol Duty (Sch. 1 Part IV) -/

def fullPercentAbove30 (strengthBps : Nat) : Nat :=
  (strengthBps - methylExtraAbovePct * 100) / 100

def methylRatePerHl (strengthBps : Nat) : Nat :=
  methylBaseCentsPerHl + fullPercentAbove30 strengthBps * methylExtraCentsPerHlPerPct

structure MethylAlcoholResult where
  fullPercentAbove30 : Nat
  rateCentsPerHl : Nat
  dutyCents : Nat
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalMethylAlcoholCore (day : YMD) (volumeMl strengthBps : Nat) : MethylAlcoholResult :=
  let extra := strengthBps - methylExtraAbovePct * 100
  let pts := fullPercentAbove30 strengthBps
  let rate := methylRatePerHl strengthBps
  let baseTier :=
    if extra % 100 != 0 then VerificationTier.tier1OfficialVectors
    else VerificationTier.tier3Lean4Proved
  { fullPercentAbove30 := pts
    rateCentsPerHl := rate
    dutyCents := nearest (volumeMl * rate) 100000
    verificationTier := applyCoverageGuard day baseTier }

/-! ## Mode 5: Passenger Duty-Free Allowance (Cap. 109G & Sch. 3) -/

def insertLiquorSorted (dearestFirst : Bool) (x : LiquorRow) : List LiquorRow → List LiquorRow
  | [] => [x]
  | y :: ys =>
    let before :=
      if dearestFirst then x.dutyEachCents * y.volumeMl > y.dutyEachCents * x.volumeMl
      else x.dutyEachCents * y.volumeMl < y.dutyEachCents * x.volumeMl
    if before then x :: y :: ys
    else y :: insertLiquorSorted dearestFirst x ys

def sortLiquorRows (dearestFirst : Bool) (rows : List LiquorRow) : List LiquorRow :=
  rows.foldl (fun acc r => insertLiquorSorted dearestFirst r acc) []

def consumeLiquorAllowance (left : Nat) : List LiquorRow → Nat
  | [] => 0
  | r :: rs =>
    let totalMl := r.volumeMl * r.quantity
    let exempt := Nat.min left totalMl
    let rowDuty := nearest (r.dutyCents * (totalMl - exempt)) totalMl
    rowDuty + consumeLiquorAllowance (left - exempt) rs

def liquorAfterAllowance (rows : List LiquorRow) (allowanceMl : Nat) (dearestFirst : Bool) : Nat :=
  consumeLiquorAllowance allowanceMl (sortLiquorRows dearestFirst rows)

inductive TobaccoExemptKind where
  | cigarettes
  | cigars
  | otherManufacturedTobacco
  deriving Repr, DecidableEq

def TobaccoExemptKind.toSlug : TobaccoExemptKind → String
  | .cigarettes => "cigarettes"
  | .cigars => "cigars"
  | .otherManufacturedTobacco => "other_manufactured_tobacco"

def tobaccoAllowanceOption (amounts : TobaccoAmounts) (heaviestCigarMg : Nat)
    (units : TobaccoUnits) (wholeCigars : Bool) : Option TobaccoExemptKind × TobaccoAmounts :=
  let exCig := Nat.min amounts.cigarettes passengerCigarettes
  let exCigarsBase :=
    if wholeCigars && amounts.cigarsMg > passengerCigarsMg then
      passengerCigarsMg - heaviestCigarMg
    else
      Nat.min amounts.cigarsMg passengerCigarsMg
  let exCigars := Nat.max heaviestCigarMg exCigarsBase
  let exOther := Nat.min amounts.otherMg passengerOtherTobaccoMg
  let exChinese := Nat.min amounts.chinesePreparedMg (passengerOtherTobaccoMg - exOther)
  let saveCig := exCig * units.cigarettes
  let saveCigars := exCigars * units.cigarsMg
  let saveOther := exOther * units.otherMg + exChinese * units.chinesePreparedMg
  -- Tie-breaking matches Python `max(options, ...)` insertion order: cigarettes, cigars, other_manufactured_tobacco
  if saveCigars > saveCig && saveCigars ≥ saveOther then
    if exCigars > 0 then
      (some .cigars, { cigarettes := 0, cigarsMg := exCigars, chinesePreparedMg := 0, otherMg := 0 })
    else
      (none, { cigarettes := 0, cigarsMg := 0, chinesePreparedMg := 0, otherMg := 0 })
  else if saveOther > saveCig then
    if exOther > 0 || exChinese > 0 then
      (some .otherManufacturedTobacco,
        { cigarettes := 0, cigarsMg := 0, chinesePreparedMg := exChinese, otherMg := exOther })
    else
      (none, { cigarettes := 0, cigarsMg := 0, chinesePreparedMg := 0, otherMg := 0 })
  else
    if exCig > 0 then
      (some .cigarettes, { cigarettes := exCig, cigarsMg := 0, chinesePreparedMg := 0, otherMg := 0 })
    else
      (none, { cigarettes := 0, cigarsMg := 0, chinesePreparedMg := 0, otherMg := 0 })

def compoundingFixedCents (day : YMD) : Nat :=
  if day.toKey ≥ compoundingFixedCutoff2025.toKey then
    compoundingFixedFrom2025Cents
  else
    compoundingFixedPre2025Cents

def compoundingPenalty (over : Bool) (dutyCents fixedCents : Nat) : Option Nat :=
  if !over then some 0
  else if dutyCents ≤ compoundingDutyValueLimitCents then
    some (compoundingDutyMultiple * dutyCents + fixedCents)
  else
    none

structure PassengerInput where
  day : YMD
  before11am : Bool
  ageYears : Nat
  holdsHkid : Bool
  hoursOutside : Nat
  crossBoundaryDriver : Bool
  notForOwnUse : Bool
  heaviestCigarMg : Nat
  liquorItems? : Option (List LiquorItemInput)
  tobaccoAmounts : TobaccoAmounts
  cigLenTenthsMm? : Option Nat
  deriving Repr, DecidableEq

structure PassengerResult where
  noAllowanceReasons : List String
  liquorRefusedUnder24Hours : Bool
  liquorAllowanceMl : Nat
  tobaccoAllowance : Bool
  tobaccoExemptKind : Option TobaccoExemptKind
  hasTobaccoAmounts : Bool
  tobaccoExcess : TobaccoAmounts
  liquorExcessMl : Nat
  mustDeclare : Bool
  liquorDutyLowestCents : Nat
  liquorDutyHighestCents : Nat
  tobaccoDutyLowestCents : Nat
  tobaccoDutyHighestCents : Nat
  dutyLowestCents : Nat
  dutyHighestCents : Nat
  undeclaredPenaltyLowestCents : Option Nat
  undeclaredPenaltyHighestCents : Option Nat
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalPassengerCore (inp : PassengerInput) : PassengerResult :=
  let r1 := if inp.ageYears < passengerMinAgeYears then ["under_18"] else []
  let r2 := if inp.crossBoundaryDriver then ["cross_boundary_driver"] else []
  let r3 := if inp.notForOwnUse then ["not_for_own_use"] else []
  let refused := r1 ++ r2 ++ r3
  let hasRefusal := !refused.isEmpty
  let tooShort := inp.holdsHkid && inp.hoursOutside < passengerHkidMinHours
  let allowedMl := if hasRefusal || tooShort then 0 else passengerLiquorMl
  let (liqLow, liqHigh, excessMl, liqUnknown) :=
    match inp.liquorItems? with
    | none => (0, 0, 0, false)
    | some items =>
      let rate := liquorRateOn inp.day inp.before11am
      let allRows := items.map (evalLiquorItem rate)
      let unknown := sumUnknownMl allRows > 0
      let dutiable := allRows.filter (fun (r : LiquorRow) => r.basis != LiquorBasis.zeroRated)
      let exc := sumLiquorVolumeMl dutiable - allowedMl
      if exc > 0 then
        (liquorAfterAllowance dutiable allowedMl true,
         liquorAfterAllowance dutiable allowedMl false,
         exc,
         unknown)
      else
        (0, 0, 0, unknown)
  let hasTob := inp.tobaccoAmounts.anyPositive
  let (category, tobLow, tobHigh, tobExcess) :=
    if !hasTob then
      (none, 0, 0, ({ cigarettes := 0, cigarsMg := 0, chinesePreparedMg := 0, otherMg := 0 } : TobaccoAmounts))
    else
      let units := tobaccoUnits (tobaccoRateOn inp.day inp.before11am) (sticksCharged inp.cigLenTenthsMm?)
      let (cat, ex) :=
        if hasRefusal then
          (none, ({ cigarettes := 0, cigarsMg := 0, chinesePreparedMg := 0, otherMg := 0 } : TobaccoAmounts))
        else
          tobaccoAllowanceOption inp.tobaccoAmounts inp.heaviestCigarMg units false
      let (_, exWhole) :=
        if hasRefusal then
          (none, ({ cigarettes := 0, cigarsMg := 0, chinesePreparedMg := 0, otherMg := 0 } : TobaccoAmounts))
        else
          tobaccoAllowanceOption inp.tobaccoAmounts inp.heaviestCigarMg units true
      let rem : TobaccoAmounts := {
        cigarettes := inp.tobaccoAmounts.cigarettes - ex.cigarettes
        cigarsMg := inp.tobaccoAmounts.cigarsMg - ex.cigarsMg
        chinesePreparedMg := inp.tobaccoAmounts.chinesePreparedMg - ex.chinesePreparedMg
        otherMg := inp.tobaccoAmounts.otherMg - ex.otherMg
      }
      let remWhole : TobaccoAmounts := {
        cigarettes := inp.tobaccoAmounts.cigarettes - exWhole.cigarettes
        cigarsMg := inp.tobaccoAmounts.cigarsMg - exWhole.cigarsMg
        chinesePreparedMg := inp.tobaccoAmounts.chinesePreparedMg - exWhole.chinesePreparedMg
        otherMg := inp.tobaccoAmounts.otherMg - exWhole.otherMg
      }
      (cat,
       (computeTobaccoDuty rem units).total,
       (computeTobaccoDuty remWhole units).total,
       rem)
  let fixed := compoundingFixedCents inp.day
  let totalLow := liqLow + tobLow
  let totalHigh := liqHigh + tobHigh
  let over := excessMl > 0 || (hasTob && tobExcess.anyPositive)
  let liqStepDown := excessMl > 0 && (allowedMl > 0 || liqUnknown)
  let tobStepDown := tobHigh != tobLow
  let baseTier :=
    if liqStepDown || tobStepDown then VerificationTier.tier1OfficialVectors
    else VerificationTier.tier3Lean4Proved
  { noAllowanceReasons := refused
    liquorRefusedUnder24Hours := tooShort
    liquorAllowanceMl := allowedMl
    tobaccoAllowance := !hasRefusal
    tobaccoExemptKind := category
    hasTobaccoAmounts := hasTob
    tobaccoExcess := tobExcess
    liquorExcessMl := excessMl
    mustDeclare := over
    liquorDutyLowestCents := liqLow
    liquorDutyHighestCents := liqHigh
    tobaccoDutyLowestCents := tobLow
    tobaccoDutyHighestCents := tobHigh
    dutyLowestCents := totalLow
    dutyHighestCents := totalHigh
    undeclaredPenaltyLowestCents := compoundingPenalty over totalLow fixed
    undeclaredPenaltyHighestCents := compoundingPenalty over totalHigh fixed
    verificationTier := applyCoverageGuard inp.day baseTier }

/-! ## Constructive Kernel Theorems -/

theorem nearest_mono {a b : Nat} (d : Nat) (h : a ≤ b) :
    nearest a d ≤ nearest b d := by
  unfold nearest
  exact Nat.div_le_div_right (Nat.add_le_add_right (Nat.mul_le_mul_left 2 h) d)

theorem nearest_exact_mul (q d : Nat) (hd : 0 < d) :
    nearest (q * d) d = q := by
  unfold nearest
  have hrew : 2 * (q * d) + d = d + (2 * d) * q := by
    calc 2 * (q * d) + d
        = (2 * d) * q + d := by rw [← Nat.mul_assoc, Nat.mul_right_comm 2 q d]
      _ = d + (2 * d) * q := Nat.add_comm _ _
  rw [hrew, Nat.add_mul_div_left d q (by omega)]
  have hlt : d < 2 * d := by omega
  rw [Nat.div_eq_of_lt hlt, Nat.zero_add]

theorem cap109_schedule_coverage_step_down (day : YMD) (baseTier : VerificationTier) :
    (scheduleCoveredUntil.toKey < day.toKey →
      applyCoverageGuard day baseTier = .tier1OfficialVectors) ∧
    (applyCoverageGuard day baseTier).rank ≤ baseTier.rank := by
  unfold applyCoverageGuard
  exact ⟨fun hPast => stepDownIfPast_tier1_when_outside_coverage cap109Schedule day baseTier (Or.inl hPast),
         stepDownIfPast_never_upgrades cap109Schedule day baseTier⟩

theorem liquor_item_zero_rated_iff_le_3000 (rate : LiquorRate) (item : LiquorItemInput) :
    ((evalLiquorItem rate item).basis = .zeroRated ↔ item.strengthBps ≤ liquorDutiableAboveBps) ∧
    (item.strengthBps ≤ liquorDutiableAboveBps →
      (evalLiquorItem rate item).dutyEachCents = 0 ∧ (evalLiquorItem rate item).dutyCents = 0) := by
  unfold evalLiquorItem
  by_cases h : item.strengthBps ≤ liquorDutiableAboveBps
  · simp [h]
  · simp only [h, ↓reduceIte]
    refine ⟨⟨?_, False.elim⟩, False.elim⟩
    intro hb
    cases hval : item.valueCents? with
    | none => simp [hval] at hb
    | some val =>
      cases rate with
      | fullValue => simp [hval] at hb
      | twoTier ft rb =>
        simp only [hval] at hb
        split at hb <;> cases hb

theorem liquor_item_duty_conservation (rate : LiquorRate) (item : LiquorItemInput) :
    (evalLiquorItem rate item).dutyCents = (evalLiquorItem rate item).dutyEachCents * item.quantity := by
  unfold evalLiquorItem
  split
  · simp
  · cases item.valueCents? with
    | none => simp
    | some val =>
      cases rate with
      | fullValue => simp
      | twoTier ft rb => simp

theorem liquor_two_tier_le_value (volumeMl valueCents : Nat) :
    twoTierDutyCents volumeMl valueCents liquorFirstTierCents liquorRemainderBps ≤ valueCents := by
  unfold twoTierDutyCents liquorRemainderBps
  dsimp only
  have hLe : Nat.min (valueCents * 1000)
      (liquorFirstTierCents * if volumeMl > liquorNormaliseAboveMl then volumeMl else 1000) ≤
      valueCents * 1000 := Nat.min_le_left _ _
  have hNum :
      Nat.min (valueCents * 1000)
        (liquorFirstTierCents * if volumeMl > liquorNormaliseAboveMl then volumeMl else 1000) * 10000 +
      (valueCents * 1000 - Nat.min (valueCents * 1000)
        (liquorFirstTierCents * if volumeMl > liquorNormaliseAboveMl then volumeMl else 1000)) * 1000 ≤
      valueCents * 10000000 := by
    omega
  have hMono := nearest_mono 10000000 hNum
  have hExact := nearest_exact_mul valueCents 10000000 (by decide)
  omega

theorem liquor_two_tier_mono_value (volumeMl v₁ v₂ : Nat) (h : v₁ ≤ v₂) :
    twoTierDutyCents volumeMl v₁ liquorFirstTierCents liquorRemainderBps ≤
      twoTierDutyCents volumeMl v₂ liquorFirstTierCents liquorRemainderBps := by
  unfold twoTierDutyCents liquorRemainderBps
  dsimp only
  let first := liquorFirstTierCents * (if volumeMl > liquorNormaliseAboveMl then volumeMl else 1000)
  have h1 : Nat.min (v₁ * 1000) first ≤ v₁ * 1000 := Nat.min_le_left _ _
  have h2 : Nat.min (v₂ * 1000) first ≤ v₂ * 1000 := Nat.min_le_left _ _
  have ht : Nat.min (v₁ * 1000) first ≤ Nat.min (v₂ * 1000) first :=
    Nat.le_min.mpr ⟨Nat.le_trans h1 (Nat.mul_le_mul_right 1000 h), Nat.min_le_right _ _⟩
  have hNum :
      Nat.min (v₁ * 1000) first * 10000 + (v₁ * 1000 - Nat.min (v₁ * 1000) first) * 1000 ≤
      Nat.min (v₂ * 1000) first * 10000 + (v₂ * 1000 - Nat.min (v₂ * 1000) first) * 1000 := by
    omega
  exact nearest_mono 10000000 hNum

theorem liquor_unknown_value_step_down (day : YMD) (before11am : Bool) (items : List LiquorItemInput)
    (hUnk : sumUnknownMl (items.map (evalLiquorItem (liquorRateOn day before11am))) > 0) :
    (evalLiquorCore day before11am items).verificationTier = .tier1OfficialVectors := by
  unfold evalLiquorCore applyCoverageGuard
  simp only [hUnk, ↓reduceIte]
  unfold stepDownIfPast
  cases cap109Schedule.inCoverage day <;> rfl

theorem sticks_charged_pos_and_mono (len₁ len₂ : Nat) (h1 : 1 ≤ len₁) (hLe : len₁ ≤ len₂) :
    1 ≤ sticksCharged (some len₁) ∧
      sticksCharged none = 1 ∧
      sticksCharged (some len₁) ≤ sticksCharged (some len₂) := by
  unfold sticksCharged cigaretteLengthStepTenthsMm
  refine ⟨?_, by decide, ?_⟩
  · dsimp only [Option.getD]
    have hGe : 900 ≤ len₁ + 900 - 1 := by omega
    have hDiv := Nat.div_le_div_right (c := 900) hGe
    omega
  · dsimp only [Option.getD]
    exact Nat.div_le_div_right (by omega)

theorem tobacco_rate_monotone_in_date (d₁ d₂ : YMD) (b₁ b₂ : Bool)
    (hOrd : d₁.toKey < d₂.toKey ∨ (d₁.toKey = d₂.toKey ∧ (b₁ = true ∨ b₂ = false))) :
    (tobaccoRateOn d₁ b₁).cigarettesPer1000 ≤ (tobaccoRateOn d₂ b₂).cigarettesPer1000 ∧
    (tobaccoRateOn d₁ b₁).cigarsPerKg ≤ (tobaccoRateOn d₂ b₂).cigarsPerKg ∧
    (tobaccoRateOn d₁ b₁).chinesePreparedPerKg ≤ (tobaccoRateOn d₂ b₂).chinesePreparedPerKg ∧
    (tobaccoRateOn d₁ b₁).otherPerKg ≤ (tobaccoRateOn d₂ b₂).otherPerKg := by
  unfold tobaccoRateOn tobaccoCutoff2024 tobaccoCutoff2023 tobaccoRate2024 tobaccoRate2023 tobaccoRate2014
  cases b₁ <;> cases b₂ <;>
    split <;> (try split) <;> (try split) <;> (try split) <;>
    simp_all <;> omega

theorem tobacco_duty_conservation (day : YMD) (before11am : Bool)
    (amounts : TobaccoAmounts) (cigLen? : Option Nat) :
    let r := evalTobaccoCore day before11am amounts cigLen?
    r.dutyCents =
      r.breakdown.cigarettes + r.breakdown.cigarsMg +
        r.breakdown.chinesePreparedMg + r.breakdown.otherMg := by
  unfold evalTobaccoCore TobaccoDutyBreakdown.total
  dsimp only

theorem tobacco_duty_mono_cigarettes (day : YMD) (before11am : Bool)
    (c₁ c₂ cigars chinese other : Nat) (cigLen? : Option Nat) (h : c₁ ≤ c₂) :
    (evalTobaccoCore day before11am ⟨c₁, cigars, chinese, other⟩ cigLen?).dutyCents ≤
      (evalTobaccoCore day before11am ⟨c₂, cigars, chinese, other⟩ cigLen?).dutyCents := by
  unfold evalTobaccoCore computeTobaccoDuty TobaccoDutyBreakdown.total
  dsimp only
  have hCig :
      (if c₁ > 0 then nearest (c₁ * (tobaccoUnits (tobaccoRateOn day before11am) (sticksCharged cigLen?)).cigarettes) 1000000 else 0) ≤
      (if c₂ > 0 then nearest (c₂ * (tobaccoUnits (tobaccoRateOn day before11am) (sticksCharged cigLen?)).cigarettes) 1000000 else 0) := by
    by_cases h1 : c₁ > 0
    · have h2 : c₂ > 0 := by omega
      simp only [h1, h2, ↓reduceIte]
      exact nearest_mono 1000000 (Nat.mul_le_mul_right _ h)
    · simp only [h1, ↓reduceIte]
      exact Nat.zero_le _
  omega

theorem oil_euro_v_diesel_zero (day : YMD) (volumeMl : Nat) :
    (evalOilCore day .euroVDiesel volumeMl).dutyCents = 0 := by
  unfold evalOilCore oilRateCentsPerLitre nearest
  simp

theorem oil_duty_mono_volume (day : YMD) (oilType : OilType) (v₁ v₂ : Nat) (h : v₁ ≤ v₂) :
    (evalOilCore day oilType v₁).dutyCents ≤ (evalOilCore day oilType v₂).dutyCents := by
  unfold evalOilCore
  exact nearest_mono 1000 (Nat.mul_le_mul_right _ h)

theorem oil_rate_bounded_by_leaded_petrol (oilType : OilType) :
    oilRateCentsPerLitre oilType ≤ oilRateCentsPerLitre .leadedPetrol := by
  cases oilType <;> decide

theorem methyl_base_rate_at_or_below_30_pct (strengthBps : Nat)
    (h : strengthBps ≤ methylExtraAbovePct * 100) :
    fullPercentAbove30 strengthBps = 0 ∧ methylRatePerHl strengthBps = methylBaseCentsPerHl := by
  unfold methylExtraAbovePct at h
  unfold methylRatePerHl fullPercentAbove30 methylExtraAbovePct methylBaseCentsPerHl
  have hSub : strengthBps - 3000 = 0 := by omega
  simp [hSub]

theorem methyl_duty_mono_strength (day : YMD) (volumeMl s₁ s₂ : Nat) (h : s₁ ≤ s₂) :
    (evalMethylAlcoholCore day volumeMl s₁).dutyCents ≤
      (evalMethylAlcoholCore day volumeMl s₂).dutyCents := by
  unfold evalMethylAlcoholCore methylRatePerHl fullPercentAbove30
  dsimp only
  have hPts : (s₁ - methylExtraAbovePct * 100) / 100 ≤ (s₂ - methylExtraAbovePct * 100) / 100 :=
    Nat.div_le_div_right (Nat.sub_le_sub_right h _)
  have hRate :
      methylBaseCentsPerHl + (s₁ - methylExtraAbovePct * 100) / 100 * methylExtraCentsPerHlPerPct ≤
      methylBaseCentsPerHl + (s₂ - methylExtraAbovePct * 100) / 100 * methylExtraCentsPerHlPerPct :=
    Nat.add_le_add_left (Nat.mul_le_mul_right _ hPts) _
  exact nearest_mono 100000 (Nat.mul_le_mul_left volumeMl hRate)

theorem methyl_fractional_percent_step_down (day : YMD) (volumeMl strengthBps : Nat)
    (hFrac : (strengthBps - methylExtraAbovePct * 100) % 100 ≠ 0) :
    (evalMethylAlcoholCore day volumeMl strengthBps).verificationTier = .tier1OfficialVectors := by
  unfold evalMethylAlcoholCore applyCoverageGuard
  dsimp only
  have hNe : ((strengthBps - methylExtraAbovePct * 100) % 100 != 0) = true := by
    simp [hFrac]
  simp only [hNe, ↓reduceIte]
  unfold stepDownIfPast
  cases cap109Schedule.inCoverage day <;> rfl

theorem passenger_refused_zero_allowances (inp : PassengerInput)
    (hRef : inp.ageYears < passengerMinAgeYears ∨
            inp.crossBoundaryDriver = true ∨
            inp.notForOwnUse = true) :
    let r := evalPassengerCore inp
    r.liquorAllowanceMl = 0 ∧ r.tobaccoAllowance = false ∧ r.tobaccoExemptKind = none := by
  unfold evalPassengerCore
  dsimp only
  rcases hRef with hAge | hDrv | hOwn
  · by_cases hT : inp.tobaccoAmounts.anyPositive = true <;> simp [hAge, hT]
  · by_cases hT : inp.tobaccoAmounts.anyPositive = true <;> simp [hDrv, hT]
  · by_cases hT : inp.tobaccoAmounts.anyPositive = true <;> simp [hOwn, hT]

theorem passenger_24h_rule_liquor_only (inp : PassengerInput)
    (hAdult : passengerMinAgeYears ≤ inp.ageYears)
    (hNotDriver : inp.crossBoundaryDriver = false)
    (hOwnUse : inp.notForOwnUse = false)
    (hHkid : inp.holdsHkid = true)
    (hShort : inp.hoursOutside < passengerHkidMinHours) :
    let r := evalPassengerCore inp
    r.liquorRefusedUnder24Hours = true ∧ r.liquorAllowanceMl = 0 ∧ r.tobaccoAllowance = true := by
  unfold evalPassengerCore
  dsimp only
  have hNotUnder : ¬ (inp.ageYears < passengerMinAgeYears) := by omega
  simp [hNotUnder, hNotDriver, hOwnUse, hHkid, hShort]

private theorem consumeLiquorAllowance_zero (rows : List LiquorRow)
    (hPos : ∀ r ∈ rows, 0 < r.volumeMl * r.quantity) :
    consumeLiquorAllowance 0 rows = sumLiquorDutyCents rows := by
  induction rows with
  | nil => rfl
  | cons r rs ih =>
    unfold consumeLiquorAllowance sumLiquorDutyCents
    have hr : 0 < r.volumeMl * r.quantity := hPos r (by simp)
    have hRest : ∀ x ∈ rs, 0 < x.volumeMl * x.quantity := fun x hx => hPos x (by simp [hx])
    have hMin : Nat.min 0 (r.volumeMl * r.quantity) = 0 := Nat.zero_min _
    simp only [hMin, Nat.sub_zero]
    rw [nearest_exact_mul r.dutyCents (r.volumeMl * r.quantity) hr, ih hRest]

private theorem insertLiquorSorted_sum_duty (df : Bool) (x : LiquorRow) (xs : List LiquorRow) :
    sumLiquorDutyCents (insertLiquorSorted df x xs) = x.dutyCents + sumLiquorDutyCents xs := by
  induction xs with
  | nil => simp [insertLiquorSorted, sumLiquorDutyCents]
  | cons y ys ih =>
    unfold insertLiquorSorted
    dsimp only
    by_cases hCmp : (if df then x.dutyEachCents * y.volumeMl > y.dutyEachCents * x.volumeMl
                     else x.dutyEachCents * y.volumeMl < y.dutyEachCents * x.volumeMl)
    · simp [hCmp, sumLiquorDutyCents]
    · simp only [hCmp, ↓reduceIte, sumLiquorDutyCents, ih]
      omega

private theorem insertLiquorSorted_all_pos (df : Bool) (x : LiquorRow) (xs : List LiquorRow)
    (hx : 0 < x.volumeMl * x.quantity) (hxs : ∀ r ∈ xs, 0 < r.volumeMl * r.quantity) :
    ∀ r ∈ insertLiquorSorted df x xs, 0 < r.volumeMl * r.quantity := by
  induction xs with
  | nil =>
    intro r hr
    simp [insertLiquorSorted] at hr
    rwa [hr]
  | cons y ys ih =>
    unfold insertLiquorSorted
    dsimp only
    by_cases hCmp : (if df then x.dutyEachCents * y.volumeMl > y.dutyEachCents * x.volumeMl
                     else x.dutyEachCents * y.volumeMl < y.dutyEachCents * x.volumeMl)
    · intro r hr
      simp only [hCmp, ↓reduceIte, List.mem_cons] at hr
      rcases hr with rfl | hEq | hmem
      · exact hx
      · rw [hEq]; exact hxs y (by simp)
      · exact hxs r (by simp [hmem])
    · intro r hr
      simp only [hCmp, ↓reduceIte, List.mem_cons] at hr
      rcases hr with hEq | hmem
      · rw [hEq]; exact hxs y (by simp)
      · exact ih (fun z hz => hxs z (by simp [hz])) r hmem

private theorem sortLiquorRows_sum_and_pos (df : Bool) (rows : List LiquorRow)
    (hPos : ∀ r ∈ rows, 0 < r.volumeMl * r.quantity) :
    sumLiquorDutyCents (sortLiquorRows df rows) = sumLiquorDutyCents rows ∧
      (∀ r ∈ sortLiquorRows df rows, 0 < r.volumeMl * r.quantity) := by
  unfold sortLiquorRows
  suffices h : ∀ (acc rest : List LiquorRow),
      (∀ r ∈ acc, 0 < r.volumeMl * r.quantity) →
      (∀ r ∈ rest, 0 < r.volumeMl * r.quantity) →
      sumLiquorDutyCents (rest.foldl (fun a r => insertLiquorSorted df r a) acc) =
        sumLiquorDutyCents acc + sumLiquorDutyCents rest ∧
      (∀ r ∈ rest.foldl (fun a r => insertLiquorSorted df r a) acc, 0 < r.volumeMl * r.quantity) by
    have res := h [] rows (by simp) hPos
    simpa [sumLiquorDutyCents] using res
  intro acc rest hAcc hRest
  induction rest generalizing acc with
  | nil =>
    exact ⟨by simp [sumLiquorDutyCents], hAcc⟩
  | cons r rs ih =>
    simp only [List.foldl]
    have hrPos : 0 < r.volumeMl * r.quantity := hRest r (by simp)
    have hRsPos : ∀ z ∈ rs, 0 < z.volumeMl * z.quantity := fun z hz => hRest z (by simp [hz])
    have hNewPos := insertLiquorSorted_all_pos df r acc hrPos hAcc
    have hIh := ih (insertLiquorSorted df r acc) hNewPos hRsPos
    have hIns := insertLiquorSorted_sum_duty df r acc
    refine ⟨?_, hIh.2⟩
    simp only [sumLiquorDutyCents]
    omega

theorem passenger_liquor_zero_allowance_exact (rows : List LiquorRow)
    (hPos : ∀ r ∈ rows, 0 < r.volumeMl * r.quantity) :
    liquorAfterAllowance rows 0 true = sumLiquorDutyCents rows ∧
      liquorAfterAllowance rows 0 false = sumLiquorDutyCents rows := by
  unfold liquorAfterAllowance
  have hT := sortLiquorRows_sum_and_pos true rows hPos
  have hF := sortLiquorRows_sum_and_pos false rows hPos
  exact ⟨by rw [consumeLiquorAllowance_zero _ hT.2, hT.1],
         by rw [consumeLiquorAllowance_zero _ hF.2, hF.1]⟩

theorem passenger_total_duty_decomposition (inp : PassengerInput) :
    let r := evalPassengerCore inp
    r.dutyLowestCents = r.liquorDutyLowestCents + r.tobaccoDutyLowestCents ∧
      r.dutyHighestCents = r.liquorDutyHighestCents + r.tobaccoDutyHighestCents := by
  unfold evalPassengerCore
  dsimp only
  exact ⟨rfl, rfl⟩

theorem passenger_penalty_ceiling_and_zero (dutyCents fixedCents : Nat) :
    compoundingPenalty false dutyCents fixedCents = some 0 ∧
    (compoundingDutyValueLimitCents < dutyCents →
      compoundingPenalty true dutyCents fixedCents = none) ∧
    (dutyCents ≤ compoundingDutyValueLimitCents →
      compoundingPenalty true dutyCents fixedCents = some (compoundingDutyMultiple * dutyCents + fixedCents)) := by
  unfold compoundingPenalty
  refine ⟨by simp, ?_, ?_⟩
  · intro hGt
    have hNot : ¬ (dutyCents ≤ compoundingDutyValueLimitCents) := by omega
    simp [hNot]
  · intro hLe
    simp [hLe]

theorem passenger_compounding_fixed_mono (d₁ d₂ : YMD) (h : d₁.toKey ≤ d₂.toKey) :
    compoundingFixedCents d₁ ≤ compoundingFixedCents d₂ := by
  unfold compoundingFixedCents compoundingFixedFrom2025Cents compoundingFixedPre2025Cents
  by_cases h1 : d₁.toKey ≥ compoundingFixedCutoff2025.toKey
  · have h2 : d₂.toKey ≥ compoundingFixedCutoff2025.toKey := by omega
    simp [h1, h2]
  · by_cases h2 : d₂.toKey ≥ compoundingFixedCutoff2025.toKey
    · simp [h1, h2]
    · simp [h1, h2]

/-! ## Strict Input Parsers & CLI Surface -/

private def parseBoolStrict (field s : String) : Except String Bool :=
  match s with
  | "1" | "true" => .ok true
  | "0" | "false" => .ok false
  | _ => .error s!"Invalid boolean for {field}: {s}"

private def parseOptBoolStrict (field s : String) : Except String (Option Bool) :=
  if s == "-" then .ok none
  else do
    let b ← parseBoolStrict field s
    .ok (some b)

private def parseNatBounded (field s : String) (lo hi : Nat) : Except String Nat :=
  if s.isEmpty || !s.all Char.isDigit then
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

private def parseDateStrict (field s : String) : Except String YMD :=
  match parseISO s with
  | none => .error s!"Invalid ISO date for {field}: {s}"
  | some d =>
    if d.toISO != s then .error s!"{field} must use canonical YYYY-MM-DD: {s}"
    else if d.toKey < supportedFromDate.toKey then
      .error s!"Rates are covered from {supportedFromDate.toISO}."
    else .ok d

private def parseLiquorItems (s : String) : Except String (List LiquorItemInput) := do
  let parts := s.splitOn ","
  if parts.length < 1 || parts.length > maxItems then
    throw s!"liquor_items must list 1 to {maxItems} entries."
  let mut out : List LiquorItemInput := []
  for row in parts do
    match row.splitOn ":" with
    | [volStr, strStr, valStr, qtyStr] =>
      let vol ← parseNatBounded "volume_ml" volStr 1 maxMl
      let strength ← parseNatBounded "strength_bps" strStr 0 maxStrengthBps
      let valOpt ← parseOptNatBounded "value_cents" valStr 0 maxCents
      let qtyOpt ← parseOptNatBounded "quantity" qtyStr 1 maxQuantity
      out := out ++ [{ volumeMl := vol, strengthBps := strength, valueCents? := valOpt, quantity := qtyOpt.getD 1 }]
    | _ => throw s!"Invalid liquor_items entry: {row}"
  return out

private def parseTobaccoArgs (cigStr lenStr cigarsStr chinStr otherStr : String) :
    Except String (Bool × TobaccoAmounts × Option Nat) := do
  let cigOpt ← parseOptNatBounded "cigarettes" cigStr 0 maxCigarettes
  let lenOpt ← parseOptNatBounded "cigarette_length_tenths_mm" lenStr 1 maxCigLenTenthsMm
  let cigarsOpt ← parseOptNatBounded "cigars_mg" cigarsStr 0 maxMg
  let chinOpt ← parseOptNatBounded "chinese_prepared_tobacco_mg" chinStr 0 maxMg
  let otherOpt ← parseOptNatBounded "other_tobacco_mg" otherStr 0 maxMg
  let anyKey := cigOpt.isSome || cigarsOpt.isSome || chinOpt.isSome || otherOpt.isSome
  let amounts : TobaccoAmounts := {
    cigarettes := cigOpt.getD 0
    cigarsMg := cigarsOpt.getD 0
    chinesePreparedMg := chinOpt.getD 0
    otherMg := otherOpt.getD 0
  }
  if lenOpt.isSome && amounts.cigarettes == 0 then
    throw "cigarette_length_tenths_mm needs cigarettes."
  return (anyKey, amounts, lenOpt)

private def needBefore11amLiquor (day : YMD) (bOpt : Option Bool) : Except String Bool :=
  if day.toKey == liquorTwoTierCutoff.toKey then
    match bOpt with
    | some b => .ok b
    | none => .error s!"before_11am is required on {day.toISO}, when new rates started at 11 a.m."
  else
    .ok (bOpt.getD false)

private def needBefore11amTobacco (day : YMD) (bOpt : Option Bool) : Except String Bool :=
  if day.toKey == tobaccoCutoff2023.toKey || day.toKey == tobaccoCutoff2024.toKey then
    match bOpt with
    | some b => .ok b
    | none => .error s!"before_11am is required on {day.toISO}, when new rates started at 11 a.m."
  else
    .ok (bOpt.getD false)

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def encodeLiquorRow (r : LiquorRow) : String :=
  jObj [
    ("basis", jStr r.basis.toSlug),
    ("volume_ml", jNat r.volumeMl),
    ("quantity", jNat r.quantity),
    ("duty_each_cents", jNat r.dutyEachCents),
    ("duty_cents", jNat r.dutyCents)
  ]

private def encodeTobaccoBreakdown (a : TobaccoAmounts) (b : TobaccoDutyBreakdown) : String :=
  let fs : List (String × String) := []
  let fs := if a.cigarettes > 0 then fs ++ [("cigarettes", jNat b.cigarettes)] else fs
  let fs := if a.cigarsMg > 0 then fs ++ [("cigars_mg", jNat b.cigarsMg)] else fs
  let fs := if a.chinesePreparedMg > 0 then fs ++ [("chinese_prepared_tobacco_mg", jNat b.chinesePreparedMg)] else fs
  let fs := if a.otherMg > 0 then fs ++ [("other_tobacco_mg", jNat b.otherMg)] else fs
  jObj fs

private def encodeTobaccoExcess (a : TobaccoAmounts) : String :=
  let fs : List (String × String) := []
  let fs := if a.cigarettes > 0 then fs ++ [("cigarettes", jNat a.cigarettes)] else fs
  let fs := if a.cigarsMg > 0 then fs ++ [("cigars_mg", jNat a.cigarsMg)] else fs
  let fs := if a.chinesePreparedMg > 0 then fs ++ [("chinese_prepared_tobacco_mg", jNat a.chinesePreparedMg)] else fs
  let fs := if a.otherMg > 0 then fs ++ [("other_tobacco_mg", jNat a.otherMg)] else fs
  jObj fs

private def coverageFields (day : YMD) : List (String × String) :=
  [
    ("schedule_coverage_complete", jBool (cap109Schedule.inCoverage day)),
    ("schedule_covered_until", jStr scheduleCoveredUntil.toISO)
  ]

private def evalLiquorCli (args : List String) : Except String String :=
  match args with
  | [dayStr, b11Str, itemsStr] => do
    let day ← parseDateStrict "duty_date" dayStr
    let bOpt ← parseOptBoolStrict "before_11am" b11Str
    let b11 ← needBefore11amLiquor day bOpt
    let items ← parseLiquorItems itemsStr
    let r := evalLiquorCore day b11 items
    if sumUnknownMl r.items ≥ liquorUnknownValueBelowMl then
      throw "value_cents may be omitted only for less than 12 litres in total (Sch. 1 Part I para. 2)."
    let thms := if r.verificationTier == .tier3Lean4Proved then liquorLeanTheorems else []
    .ok (jObj ([
      ("ok", jBool true),
      ("mode", jStr "liquor"),
      ("duty_date", jStr day.toISO),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (thms.map jStr)),
      ("rule_id", jStr "cap109.liquor_duty"),
      ("items", jArr (r.items.map encodeLiquorRow)),
      ("duty_cents", jNat r.dutyCents)
    ] ++ coverageFields day))
  | _ => .error "Usage: hk-rules cap109-dutiable liquor <duty_date> <before_11am|-> <items>"

private def evalTobaccoCli (args : List String) : Except String String :=
  match args with
  | [dayStr, b11Str, cigStr, lenStr, cigarsStr, chinStr, otherStr] => do
    let day ← parseDateStrict "duty_date" dayStr
    let bOpt ← parseOptBoolStrict "before_11am" b11Str
    let (anyKey, amounts, lenOpt) ← parseTobaccoArgs cigStr lenStr cigarsStr chinStr otherStr
    if !anyKey then
      throw "tobacco mode needs at least one of cigarettes, cigars_mg, chinese_prepared_tobacco_mg, other_tobacco_mg."
    let b11 ← needBefore11amTobacco day bOpt
    let r := evalTobaccoCore day b11 amounts lenOpt
    let thms := if r.verificationTier == .tier3Lean4Proved then tobaccoLeanTheorems else []
    .ok (jObj ([
      ("ok", jBool true),
      ("mode", jStr "tobacco"),
      ("duty_date", jStr day.toISO),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (thms.map jStr)),
      ("rule_id", jStr "cap109.tobacco_duty"),
      ("sticks_charged_per_cigarette", jNat r.sticksPerCigarette),
      ("duty_by_goods_cents", encodeTobaccoBreakdown amounts r.breakdown),
      ("duty_cents", jNat r.dutyCents)
    ] ++ coverageFields day))
  | _ => .error "Usage: hk-rules cap109-dutiable tobacco <duty_date> <before_11am|-> <cigarettes|-> <len|-> <cigars_mg|-> <chinese_mg|-> <other_mg|->"

private def evalOilCli (args : List String) : Except String String :=
  match args with
  | [dayStr, b11Str, oilStr, volStr] => do
    let day ← parseDateStrict "duty_date" dayStr
    let _ ← parseOptBoolStrict "before_11am" b11Str
    let oilType ← match parseOilType oilStr with
      | some o => .ok o
      | none => .error s!"Invalid oil_type: {oilStr}"
    let vol ← parseNatBounded "volume_ml" volStr 0 maxMl
    let r := evalOilCore day oilType vol
    let thms := if r.verificationTier == .tier3Lean4Proved then oilLeanTheorems else []
    .ok (jObj ([
      ("ok", jBool true),
      ("mode", jStr "oil"),
      ("duty_date", jStr day.toISO),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (thms.map jStr)),
      ("rule_id", jStr "cap109.hydrocarbon_oil_duty"),
      ("rate_cents_per_litre", jNat r.rateCentsPerLitre),
      ("duty_cents", jNat r.dutyCents)
    ] ++ coverageFields day))
  | _ => .error "Usage: hk-rules cap109-dutiable oil <duty_date> <before_11am|-> <oil_type> <volume_ml>"

private def evalMethylAlcoholCli (args : List String) : Except String String :=
  match args with
  | [dayStr, b11Str, volStr, strStr] => do
    let day ← parseDateStrict "duty_date" dayStr
    let _ ← parseOptBoolStrict "before_11am" b11Str
    let strength ← parseNatBounded "strength_bps" strStr 0 maxStrengthBps
    let vol ← parseNatBounded "volume_ml" volStr 0 maxMl
    let r := evalMethylAlcoholCore day vol strength
    let thms := if r.verificationTier == .tier3Lean4Proved then methylAlcoholLeanTheorems else []
    .ok (jObj ([
      ("ok", jBool true),
      ("mode", jStr "methyl_alcohol"),
      ("duty_date", jStr day.toISO),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (thms.map jStr)),
      ("rule_id", jStr "cap109.methyl_alcohol_duty"),
      ("full_percent_above_30", jNat r.fullPercentAbove30),
      ("rate_cents_per_hectolitre", jNat r.rateCentsPerHl),
      ("duty_cents", jNat r.dutyCents)
    ] ++ coverageFields day))
  | _ => .error "Usage: hk-rules cap109-dutiable methyl_alcohol <duty_date> <before_11am|-> <volume_ml> <strength_bps>"

private def evalPassengerCli (args : List String) : Except String String :=
  match args with
  | [dayStr, b11Str, ageStr, hkidStr, hrsStr, drvStr, ownStr, heavyStr, liqStr,
     cigStr, lenStr, cigarsStr, chinStr, otherStr] => do
    let day ← parseDateStrict "duty_date" dayStr
    let bOpt ← parseOptBoolStrict "before_11am" b11Str
    let age ← parseNatBounded "age_years" ageStr 0 maxAgeYears
    let hkid ← parseBoolStrict "holds_hkid" hkidStr
    let hrsOpt ← parseOptNatBounded "hours_outside_hong_kong" hrsStr 0 maxHoursOutside
    if hkid && hrsOpt.isNone then
      throw "hours_outside_hong_kong is required if holds_hkid is true."
    let drvOpt ← parseOptBoolStrict "cross_boundary_driver" drvStr
    let ownOpt ← parseOptBoolStrict "not_for_own_use" ownStr
    let heavyOpt ← parseOptNatBounded "heaviest_cigar_mg" heavyStr 1 maxMg
    let (anyTobKey, amounts, lenOpt) ← parseTobaccoArgs cigStr lenStr cigarsStr chinStr otherStr
    let liqOpt ←
      if liqStr == "-" then .ok none
      else do
        let items ← parseLiquorItems liqStr
        .ok (some items)
    if liqOpt.isNone && !anyTobKey then
      throw "passenger mode needs liquor_items or tobacco."
    match heavyOpt with
    | some h =>
      if amounts.cigarsMg == 0 then
        throw "heaviest_cigar_mg needs cigars_mg."
      if h > amounts.cigarsMg then
        throw "heaviest_cigar_mg cannot be more than cigars_mg."
    | none => pure ()
    let refused :=
      age < passengerMinAgeYears || drvOpt.getD false || ownOpt.getD false
    let b11Liq ←
      match liqOpt with
      | some items =>
        let b ← needBefore11amLiquor day bOpt
        let rows := items.map (evalLiquorItem (liquorRateOn day b))
        if sumUnknownMl rows ≥ liquorUnknownValueBelowMl then
          throw "value_cents may be omitted only for less than 12 litres in total (Sch. 1 Part I para. 2)."
        .ok b
      | none => .ok (bOpt.getD false)
    let b11Tob ←
      if amounts.anyPositive then
        needBefore11amTobacco day bOpt
      else
        .ok (bOpt.getD false)
    if amounts.anyPositive && !refused && amounts.cigarsMg > passengerCigarsMg && heavyOpt.isNone then
      throw "heaviest_cigar_mg is required if cigars_mg is over 25000."
    -- Note: tobacco and liquor cutoffs are on distinct dates, so b11Liq == b11Tob on every transition date
    let b11 := if liqOpt.isSome then b11Liq else b11Tob
    let r := evalPassengerCore {
      day := day
      before11am := b11
      ageYears := age
      holdsHkid := hkid
      hoursOutside := hrsOpt.getD 0
      crossBoundaryDriver := drvOpt.getD false
      notForOwnUse := ownOpt.getD false
      heaviestCigarMg := heavyOpt.getD 0
      liquorItems? := liqOpt
      tobaccoAmounts := amounts
      cigLenTenthsMm? := lenOpt
    }
    let thms := if r.verificationTier == .tier3Lean4Proved then passengerLeanTheorems else []
    let baseFields : List (String × String) := [
      ("ok", jBool true),
      ("mode", jStr "passenger"),
      ("duty_date", jStr day.toISO),
      ("verification_tier", jStr r.verificationTier.toSlug),
      ("lean_theorems", jArr (thms.map jStr)),
      ("rule_id", jStr "cap109g.passenger_allowance"),
      ("no_allowance_reasons", jArr (r.noAllowanceReasons.map jStr)),
      ("liquor_refused_under_24_hours", jBool r.liquorRefusedUnder24Hours),
      ("liquor_allowance_ml", jNat r.liquorAllowanceMl),
      ("tobacco_allowance", jBool r.tobaccoAllowance)
    ]
    let excField :=
      if r.hasTobaccoAmounts then [("tobacco_excess", encodeTobaccoExcess r.tobaccoExcess)] else []
    let tailFields : List (String × String) := [
      ("tobacco_exempt_kind", jOptStr (r.tobaccoExemptKind.map TobaccoExemptKind.toSlug)),
      ("liquor_excess_ml", jNat r.liquorExcessMl),
      ("must_declare", jBool r.mustDeclare),
      ("liquor_duty_lowest_cents", jNat r.liquorDutyLowestCents),
      ("liquor_duty_highest_cents", jNat r.liquorDutyHighestCents),
      ("tobacco_duty_lowest_cents", jNat r.tobaccoDutyLowestCents),
      ("tobacco_duty_highest_cents", jNat r.tobaccoDutyHighestCents),
      ("duty_lowest_cents", jNat r.dutyLowestCents),
      ("duty_highest_cents", jNat r.dutyHighestCents),
      ("undeclared_penalty_lowest_cents", jOptNat r.undeclaredPenaltyLowestCents),
      ("undeclared_penalty_highest_cents", jOptNat r.undeclaredPenaltyHighestCents)
    ]
    .ok (jObj (baseFields ++ excField ++ tailFields ++ coverageFields day))
  | _ => .error "Usage: hk-rules cap109-dutiable passenger <duty_date> <before_11am|-> <age> <hkid> <hours|-> <driver|-> <not_own_use|-> <heaviest_cigar_mg|-> <liquor_items|-> <cigarettes|-> <len|-> <cigars_mg|-> <chinese_mg|-> <other_mg|->"

def evalCap109Cli (args : List String) : Except String String :=
  match args with
  | "liquor" :: rest => evalLiquorCli rest
  | "tobacco" :: rest => evalTobaccoCli rest
  | "oil" :: rest => evalOilCli rest
  | "methyl_alcohol" :: rest => evalMethylAlcoholCli rest
  | "passenger" :: rest => evalPassengerCli rest
  | _ => .error "Usage: hk-rules cap109-dutiable <liquor|tobacco|oil|methyl_alcohol|passenger> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runCap109Cli (args : List String) : IO UInt32 :=
  runCli (evalCap109Cli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap109-dutiable", runCap109Cli)
]

end HKRules.Rules.Cap109.DutiableCommodities
