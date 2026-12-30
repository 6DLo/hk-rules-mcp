/-
  HKRules.Rules.Cap629.CbniTradeDeclarations
  Clean-room formalization of:
  1. Cap. 629 Cross-boundary Movement of Physical Currency and Bearer Negotiable
     Instruments Ordinance (effective 2018-07-16):
     - Schedule 4 strict > HK$120,000 declaration/disclosure cliff
     - Arrival Red Channel, departure on-request disclosure, cargo advance decl,
       and airside transit exemption
     - Young person (< 16) accompanying-adult responsibility rule
     - s. 13 / Sch. 5 HK$2,000 first-time traveller discharge vs.
       HK$500,000 / 24-month prosecution ceiling
  2. Cap. 60E Import and Export (Registration) Regulations:
     - regs. 4-5 14-day trade declaration deadline with Cap. 1 s. 71(1)(b)
       Sunday / gazetted holiday / severe-weather rollover
     - reg. 8 ad valorem charge (HK$0.20 first HK$46,000, HK$0.125 per extra
       HK$1,000 or part thereof, rounded up to nearest HK$0.10), HK$200 cap
       effective 2018-08-01, and Form 1A food flat HK$0.20
     - Cap. 318 s. 23 Clothing Industry Training Levy (HK$0.30 per HK$1,000 or
       part thereof, uncapped)
     - reg. 7(2) tiered late penalty ladder doubled strictly above HK$20,000
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap629.CbniTradeDeclarations

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants -/

def ruleId : String := "cap629_cap60e.cbni_trade_declarations"
def cap629EffectiveDate : YMD := { year := 2018, month := 7, day := 16 }
def cap60e2012EffectiveDate : YMD := { year := 2012, month := 8, day := 1 }
def cap60eCapEffectiveDate : YMD := { year := 2018, month := 8, day := 1 }
def firstAllowedDate : YMD := { year := 1900, month := 1, day := 1 }
def lastAllowedDate : YMD := { year := 2100, month := 12, day := 31 }

def cbniThresholdCents : Nat := 12000000
def cbniYoungPersonAgeCutoff : Nat := 16
def cbniDischargeCents : Nat := 200000
def cbniMaxFineCents : Nat := 50000000
def cbniMaxImprisonmentMonths : Nat := 24

def tradeDeadlineDays : Nat := 14
def tradeFoodFlatCents : Nat := 20
def tradeBaseLimitCents : Nat := 4600000
def tradeBaseChargeMills : Nat := 200
def tradeExtraStepCents : Nat := 100000
def tradeExtraStepMills : Nat := 125
def tradeRoundingMills : Nat := 100
def tradeCap200Cents : Nat := 20000
def tradeLateValueThresholdCents : Nat := 2000000
def tradeLateT1LowCents : Nat := 2000
def tradeLateT1HighCents : Nat := 4000
def tradeLateT2LowCents : Nat := 4000
def tradeLateT2HighCents : Nat := 8000
def tradeLateT3LowCents : Nat := 10000
def tradeLateT3HighCents : Nat := 20000
def clothingLevyStepCents : Nat := 100000
def clothingLevyPerStepCents : Nat := 30
def maxAmountCents : Nat := 100000000000000
def maxAgeYears : Nat := 150
def maxListDates : Nat := 64

def cbniLeanTheorems : List String := [
  "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_regime_routes_by_effective_date",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_threshold_strict_gt_120k",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_transit_exempt_from_declaration",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_young_person_accompanied_duty_on_adult",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_discharge_iff_eligible_traveller_breach",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_cargo_and_false_decl_ineligible_for_discharge",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_offence_max_ceiling_exact"
]

def tradeLeanTheorems : List String := [
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_zero_value_zero_charges",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_food_import_flat_20_cents",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_ad_valorem_base_tier_exact",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_post_2018_charge_capped_at_200",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_pre_2018_charge_uncapped",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_ad_valorem_monotone",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_clothing_levy_uncapped_exact",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_deadline_rollover_ge_raw_and_unblocked",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_on_time_zero_penalty",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_late_penalty_doubles_above_20k",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_late_penalty_monotone_in_date_and_value",
  "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_total_payable_conservation"
]

/-! ## Part 1: Cap. 629 CBNI Domain & Evaluator -/

inductive CrossingMode where
  | arrivalControlPoint
  | departureControlPoint
  | cargoImport
  | cargoExport
  | transitAirNoImmigration
  deriving Repr, DecidableEq

def CrossingMode.toSlug : CrossingMode → String
  | .arrivalControlPoint => "arrival_control_point"
  | .departureControlPoint => "departure_control_point"
  | .cargoImport => "cargo_import"
  | .cargoExport => "cargo_export"
  | .transitAirNoImmigration => "transit_air_no_immigration"

def parseCrossingMode : String → Option CrossingMode
  | "arrival_control_point" => some .arrivalControlPoint
  | "departure_control_point" => some .departureControlPoint
  | "cargo_import" => some .cargoImport
  | "cargo_export" => some .cargoExport
  | "transit_air_no_immigration" => some .transitAirNoImmigration
  | _ => none

def CrossingMode.isTraveller : CrossingMode → Bool
  | .arrivalControlPoint | .departureControlPoint => true
  | _ => false

def CrossingMode.isCargo : CrossingMode → Bool
  | .cargoImport | .cargoExport => true
  | _ => false

def CrossingMode.isTransit : CrossingMode → Bool
  | .transitAirNoImmigration => true
  | _ => false

structure CbniInput where
  crossingDate : YMD
  crossingMode : CrossingMode
  totalCbniCents : Nat
  travellerAgeYears : Nat
  accompaniedByAdult : Bool
  customsOfficerRequestedDisclosure : Bool
  declaredOrDisclosed : Bool
  madeFalseDeclaration : Bool
  isFirstTimeCbniBreach : Bool
  noPriorMlTfConviction : Bool
  suspectedCrimeOrTerroristProperty : Bool
  deriving Repr, DecidableEq

structure CbniResult where
  regimeApplied : String
  crossingDate : YMD
  crossingMode : CrossingMode
  totalCbniCents : Nat
  thresholdCents : Nat
  exceedsThreshold : Bool
  travellerAgeYears : Nat
  isYoungPerson : Bool
  accompaniedByAdult : Bool
  customsOfficerRequestedDisclosure : Bool
  declarationRequired : Bool
  channelRequired : String
  responsibleParty : String
  declaredOrDisclosed : Bool
  madeFalseDeclaration : Bool
  offenceTriggered : Bool
  s13DischargeEligible : Bool
  fixedDischargeAmountCents : Nat
  maxFineCents : Nat
  maxImprisonmentMonths : Nat
  deriving Repr, DecidableEq

def cbniDeclRequired (inp : CbniInput) : Bool :=
  let isPost := decide (inp.crossingDate.toKey ≥ cap629EffectiveDate.toKey)
  let exceeds := decide (inp.totalCbniCents > cbniThresholdCents)
  if !isPost || inp.crossingMode.isTransit then false
  else if !exceeds then false
  else match inp.crossingMode with
    | .arrivalControlPoint => true
    | .departureControlPoint => inp.customsOfficerRequestedDisclosure
    | .cargoImport | .cargoExport => true
    | .transitAirNoImmigration => false

def cbniChannelRequired (inp : CbniInput) : String :=
  let isPost := decide (inp.crossingDate.toKey ≥ cap629EffectiveDate.toKey)
  let exceeds := decide (inp.totalCbniCents > cbniThresholdCents)
  if !isPost then "pre_cap629_no_duty"
  else if inp.crossingMode.isTransit then "exempt_airside_transit"
  else if !exceeds then
    match inp.crossingMode with
    | .arrivalControlPoint => "green_channel_no_declaration"
    | _ => "below_threshold_no_duty"
  else match inp.crossingMode with
    | .arrivalControlPoint => "red_channel_written_declaration"
    | .departureControlPoint => "upon_request_disclosure"
    | .cargoImport | .cargoExport => "cargo_advance_declaration"
    | .transitAirNoImmigration => "exempt_airside_transit"

def cbniResponsibleParty (inp : CbniInput) : String :=
  let isPost := decide (inp.crossingDate.toKey ≥ cap629EffectiveDate.toKey)
  let isYoung := inp.crossingMode.isTraveller && decide (inp.travellerAgeYears < cbniYoungPersonAgeCutoff)
  if inp.crossingMode.isTransit || !isPost then "none"
  else if inp.crossingMode.isCargo then "importer_or_exporter"
  else if isYoung && inp.accompaniedByAdult then "accompanying_adult"
  else if isYoung then "young_person_self"
  else "traveller"

def cbniOffenceTriggered (inp : CbniInput) : Bool :=
  let isPost := decide (inp.crossingDate.toKey ≥ cap629EffectiveDate.toKey)
  let obligActive := isPost && !inp.crossingMode.isTransit
  obligActive && (inp.madeFalseDeclaration || (cbniDeclRequired inp && !inp.declaredOrDisclosed))

def cbniDischargeEligible (inp : CbniInput) : Bool :=
  cbniOffenceTriggered inp && inp.crossingMode.isTraveller && cbniDeclRequired inp &&
    inp.isFirstTimeCbniBreach && inp.noPriorMlTfConviction &&
    !inp.suspectedCrimeOrTerroristProperty && !inp.madeFalseDeclaration

def evalCbni (inp : CbniInput) : CbniResult :=
  let isPost := decide (inp.crossingDate.toKey ≥ cap629EffectiveDate.toKey)
  let offence := cbniOffenceTriggered inp
  let discharge := cbniDischargeEligible inp
  {
    regimeApplied := if isPost then "post_2018_cap629" else "pre_2018_no_cap629"
    crossingDate := inp.crossingDate
    crossingMode := inp.crossingMode
    totalCbniCents := inp.totalCbniCents
    thresholdCents := cbniThresholdCents
    exceedsThreshold := decide (inp.totalCbniCents > cbniThresholdCents)
    travellerAgeYears := inp.travellerAgeYears
    isYoungPerson := inp.crossingMode.isTraveller && decide (inp.travellerAgeYears < cbniYoungPersonAgeCutoff)
    accompaniedByAdult := inp.accompaniedByAdult
    customsOfficerRequestedDisclosure := inp.customsOfficerRequestedDisclosure
    declarationRequired := cbniDeclRequired inp
    channelRequired := cbniChannelRequired inp
    responsibleParty := cbniResponsibleParty inp
    declaredOrDisclosed := inp.declaredOrDisclosed
    madeFalseDeclaration := inp.madeFalseDeclaration
    offenceTriggered := offence
    s13DischargeEligible := discharge
    fixedDischargeAmountCents := if discharge then cbniDischargeCents else 0
    maxFineCents := if offence then cbniMaxFineCents else 0
    maxImprisonmentMonths := if offence then cbniMaxImprisonmentMonths else 0
  }

/-! ## Part 2: Cap. 60E Trade Declaration Domain & Evaluator -/

inductive DeclarationType where
  | nonFoodImport
  | foodImport
  | exportGeneral
  | reExport
  | domesticExportNonClothing
  | domesticExportClothingFootwear
  deriving Repr, DecidableEq

def DeclarationType.toSlug : DeclarationType → String
  | .nonFoodImport => "non_food_import"
  | .foodImport => "food_import"
  | .exportGeneral => "export_general"
  | .reExport => "re_export"
  | .domesticExportNonClothing => "domestic_export_non_clothing"
  | .domesticExportClothingFootwear => "domestic_export_clothing_footwear"

def parseDeclarationType : String → Option DeclarationType
  | "non_food_import" => some .nonFoodImport
  | "food_import" => some .foodImport
  | "export_general" => some .exportGeneral
  | "re_export" => some .reExport
  | "domestic_export_non_clothing" => some .domesticExportNonClothing
  | "domestic_export_clothing_footwear" => some .domesticExportClothingFootwear
  | _ => none

def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let total := (d.year * 12 + (d.month - 1)) + months
  let y := total / 12
  let m := (total % 12) + 1
  let md := daysInMonth y m
  { year := y, month := m, day := min d.day md }

def uncappedAdValoremCents (goodsValueCents : Nat) : Nat :=
  if goodsValueCents == 0 then 0
  else
    let rawMills :=
      if goodsValueCents ≤ tradeBaseLimitCents then tradeBaseChargeMills
      else
        let excess := goodsValueCents - tradeBaseLimitCents
        let extraUnits := (excess + tradeExtraStepCents - 1) / tradeExtraStepCents
        tradeBaseChargeMills + extraUnits * tradeExtraStepMills
    let roundedUnits := (rawMills + tradeRoundingMills - 1) / tradeRoundingMills
    roundedUnits * 10

def uncappedTradeChargeCents (declType : DeclarationType) (goodsValueCents : Nat) : Nat :=
  if goodsValueCents == 0 then 0
  else match declType with
    | .foodImport => tradeFoodFlatCents
    | _ => uncappedAdValoremCents goodsValueCents

def applyTradeCap (capInForce : Bool) (declType : DeclarationType) (uncapped : Nat) : Nat × Bool :=
  match declType with
  | .foodImport => (uncapped, false)
  | _ =>
    if capInForce && uncapped > tradeCap200Cents then
      (tradeCap200Cents, true)
    else
      (uncapped, false)

def clothingLevyCentsOf (declType : DeclarationType) (goodsValueCents : Nat) : Nat :=
  if goodsValueCents == 0 then 0
  else match declType with
    | .domesticExportClothingFootwear =>
      ((goodsValueCents + clothingLevyStepCents - 1) / clothingLevyStepCents) * clothingLevyPerStepCents
    | _ => 0

def latePenaltyForTier (tier : Nat) (highValue : Bool) : Nat :=
  match tier with
  | 0 => 0
  | 1 => if highValue then tradeLateT1HighCents else tradeLateT1LowCents
  | 2 => if highValue then tradeLateT2HighCents else tradeLateT2LowCents
  | _ => if highValue then tradeLateT3HighCents else tradeLateT3LowCents

structure TradeInput where
  movementDate : YMD
  lodgementDate : YMD
  declarationType : DeclarationType
  goodsValueCents : Nat
  holidays : List YMD
  severeWeatherDays : List YMD
  deriving Repr, DecidableEq

structure TradeResult where
  chargeRegime : String
  movementDate : YMD
  lodgementDate : YMD
  declarationType : DeclarationType
  goodsValueCents : Nat
  rawDeadline : YMD
  effectiveDeadline : YMD
  rolloverDays : Nat
  oneMonth14dBoundary : YMD
  twoMonths14dBoundary : YMD
  isOnTime : Bool
  daysLatePastEffectiveDeadline : Nat
  highValuePenaltyBand : Bool
  latePenaltyTier : String
  uncappedTradeChargeCents : Nat
  tradeDeclarationChargeCents : Nat
  cap200Applied : Bool
  clothingLevyCents : Nat
  latePenaltyCents : Nat
  totalPayableCents : Nat
  deriving Repr, DecidableEq

@[irreducible] private def rolloverTradeDeadline (hols weath : List Nat) (rawDay : Nat) : Nat × Nat :=
  match rolloverDayNum hols weath 366 rawDay with
  | some p => p
  | none => (rawDay, 0)

def evalTrade (inp : TradeInput) : TradeResult :=
  let capInForce := decide (inp.movementDate.toKey ≥ cap60eCapEffectiveDate.toKey)
  let chargeRegime := if capInForce then "post_2018_capped_200" else "pre_2018_uncapped"
  let uncapped := uncappedTradeChargeCents inp.declarationType inp.goodsValueCents
  let tradePair := applyTradeCap capInForce inp.declarationType uncapped
  let levy := clothingLevyCentsOf inp.declarationType inp.goodsValueCents
  let rawDay := toDayNum inp.movementDate + tradeDeadlineDays
  let rawDeadline := fromDayNum rawDay
  let holDays := inp.holidays.map toDayNum
  let weathDays := inp.severeWeatherDays.map toDayNum
  let effPair := rolloverTradeDeadline holDays weathDays rawDay
  let effDeadline := fromDayNum effPair.1
  let lodgeDay := toDayNum inp.lodgementDate
  let rawOneM14Day := toDayNum (addDays (addMonthsClamped inp.movementDate 1) tradeDeadlineDays)
  let rawTwoM14Day := toDayNum (addDays (addMonthsClamped inp.movementDate 2) tradeDeadlineDays)
  let oneM14Pair := rolloverTradeDeadline holDays weathDays rawOneM14Day
  let twoM14Pair := rolloverTradeDeadline holDays weathDays rawTwoM14Day
  let oneM14 := fromDayNum oneM14Pair.1
  let twoM14 := fromDayNum twoM14Pair.1
  let onTime := decide (lodgeDay ≤ effPair.1)
  let daysLate := if onTime then 0 else lodgeDay - effPair.1
  let highVal := decide (inp.goodsValueCents > tradeLateValueThresholdCents)
  let tierPair :=
    if onTime then (0, "on_time")
    else if lodgeDay ≤ oneM14Pair.1 then (1, "within_1m_14d")
    else if lodgeDay ≤ twoM14Pair.1 then (2, "within_2m_14d")
    else (3, "over_2m_14d")
  let latePen := latePenaltyForTier tierPair.1 highVal
  {
    chargeRegime := chargeRegime
    movementDate := inp.movementDate
    lodgementDate := inp.lodgementDate
    declarationType := inp.declarationType
    goodsValueCents := inp.goodsValueCents
    rawDeadline := rawDeadline
    effectiveDeadline := effDeadline
    rolloverDays := effPair.2
    oneMonth14dBoundary := oneM14
    twoMonths14dBoundary := twoM14
    isOnTime := onTime
    daysLatePastEffectiveDeadline := daysLate
    highValuePenaltyBand := highVal
    latePenaltyTier := tierPair.2
    uncappedTradeChargeCents := uncapped
    tradeDeclarationChargeCents := tradePair.1
    cap200Applied := tradePair.2
    clothingLevyCents := levy
    latePenaltyCents := latePen
    totalPayableCents := tradePair.1 + levy + latePen
  }

/-! ## General-Property Theorems -/

theorem cbni_regime_routes_by_effective_date (inp : CbniInput) :
    ((evalCbni inp).regimeApplied = "post_2018_cap629") ↔
      inp.crossingDate.toKey ≥ cap629EffectiveDate.toKey := by
  simp only [evalCbni]
  by_cases h : inp.crossingDate.toKey ≥ cap629EffectiveDate.toKey
  · simp [h]
  · simp [h]

theorem cbni_threshold_strict_gt_120k (inp : CbniInput) :
    (evalCbni inp).exceedsThreshold = true ↔ inp.totalCbniCents > cbniThresholdCents := by
  simp [evalCbni]

theorem cbni_transit_exempt_from_declaration (inp : CbniInput)
    (hTransit : inp.crossingMode = .transitAirNoImmigration) :
    (evalCbni inp).declarationRequired = false ∧
      (evalCbni inp).offenceTriggered = false ∧
      (evalCbni inp).s13DischargeEligible = false := by
  simp [evalCbni, cbniDeclRequired, cbniOffenceTriggered, cbniDischargeEligible, CrossingMode.isTransit, hTransit]

theorem cbni_young_person_accompanied_duty_on_adult (inp : CbniInput)
    (hPost : inp.crossingDate.toKey ≥ cap629EffectiveDate.toKey)
    (hTrav : inp.crossingMode.isTraveller = true)
    (hAge : inp.travellerAgeYears < cbniYoungPersonAgeCutoff)
    (hAcc : inp.accompaniedByAdult = true) :
    (evalCbni inp).isYoungPerson = true ∧
      (evalCbni inp).responsibleParty = "accompanying_adult" := by
  cases hm : inp.crossingMode <;> simp [CrossingMode.isTraveller, hm] at hTrav
  all_goals
    simp [evalCbni, cbniResponsibleParty, CrossingMode.isCargo, CrossingMode.isTransit, CrossingMode.isTraveller, hm, hPost, hAge, hAcc]

theorem cbni_discharge_iff_eligible_traveller_breach (inp : CbniInput) :
    (evalCbni inp).s13DischargeEligible = true ↔
      (evalCbni inp).offenceTriggered = true ∧
      inp.crossingMode.isTraveller = true ∧
      (evalCbni inp).declarationRequired = true ∧
      inp.isFirstTimeCbniBreach = true ∧
      inp.noPriorMlTfConviction = true ∧
      inp.suspectedCrimeOrTerroristProperty = false ∧
      inp.madeFalseDeclaration = false := by
  simp [evalCbni, cbniDischargeEligible, Bool.and_eq_true, and_assoc]

theorem cbni_cargo_and_false_decl_ineligible_for_discharge (inp : CbniInput)
    (h : inp.crossingMode.isCargo = true ∨ inp.madeFalseDeclaration = true) :
    (evalCbni inp).s13DischargeEligible = false ∧
      (evalCbni inp).fixedDischargeAmountCents = 0 := by
  rcases h with hCargo | hFalse
  · cases hm : inp.crossingMode <;> simp [CrossingMode.isCargo, hm] at hCargo
    all_goals simp [evalCbni, cbniDischargeEligible, CrossingMode.isTraveller, hm]
  · simp [evalCbni, cbniDischargeEligible, hFalse]

theorem cbni_offence_max_ceiling_exact (inp : CbniInput) :
    ((evalCbni inp).offenceTriggered = true →
      (evalCbni inp).maxFineCents = cbniMaxFineCents ∧
      (evalCbni inp).maxImprisonmentMonths = cbniMaxImprisonmentMonths) ∧
    ((evalCbni inp).offenceTriggered = false →
      (evalCbni inp).maxFineCents = 0 ∧
      (evalCbni inp).maxImprisonmentMonths = 0) := by
  cases h : cbniOffenceTriggered inp <;> simp [evalCbni, h]

theorem trade_zero_value_zero_charges (inp : TradeInput)
    (hZero : inp.goodsValueCents = 0) :
    (evalTrade inp).tradeDeclarationChargeCents = 0 ∧
      (evalTrade inp).clothingLevyCents = 0 ∧
      (evalTrade inp).cap200Applied = false := by
  cases hdt : inp.declarationType <;>
    simp [evalTrade, uncappedTradeChargeCents, applyTradeCap, clothingLevyCentsOf, hdt, hZero]

theorem trade_food_import_flat_20_cents (inp : TradeInput)
    (hFood : inp.declarationType = .foodImport)
    (hPos : inp.goodsValueCents > 0) :
    (evalTrade inp).uncappedTradeChargeCents = tradeFoodFlatCents ∧
      (evalTrade inp).tradeDeclarationChargeCents = tradeFoodFlatCents ∧
      (evalTrade inp).cap200Applied = false ∧
      (evalTrade inp).clothingLevyCents = 0 := by
  have hNe : (inp.goodsValueCents == 0) = false := by
    simp only [beq_eq_false_iff_ne]
    omega
  simp [evalTrade, uncappedTradeChargeCents, applyTradeCap, clothingLevyCentsOf, hFood, hNe]

theorem trade_ad_valorem_base_tier_exact (v : Nat)
    (hPos : v > 0) (hLe : v ≤ tradeBaseLimitCents) :
    uncappedAdValoremCents v = tradeBaseChargeMills / 10 := by
  have hNe : (v == 0) = false := by
    simp only [beq_eq_false_iff_ne]
    omega
  simp [uncappedAdValoremCents, hNe, hLe, tradeBaseChargeMills, tradeRoundingMills]

theorem trade_post_2018_charge_capped_at_200 (inp : TradeInput)
    (hPost : inp.movementDate.toKey ≥ cap60eCapEffectiveDate.toKey) :
    (evalTrade inp).tradeDeclarationChargeCents ≤ tradeCap200Cents := by
  have hKey : decide (inp.movementDate.toKey ≥ cap60eCapEffectiveDate.toKey) = true :=
    decide_eq_true hPost
  have hCap : ∀ (dt : DeclarationType) (u : Nat),
      dt ≠ .foodImport → (applyTradeCap true dt u).1 ≤ tradeCap200Cents := by
    intro dt u hNe
    cases dt
    case foodImport => exact absurd rfl hNe
    all_goals
      simp only [applyTradeCap, Bool.true_and, decide_eq_true_eq]
      by_cases hgt : u > tradeCap200Cents
      · simp [hgt]
      · simp [hgt]; omega
  cases hdt : inp.declarationType
  case foodImport =>
    simp only [evalTrade, uncappedTradeChargeCents, applyTradeCap, hdt]
    by_cases hz : inp.goodsValueCents == 0 <;> simp [hz, tradeFoodFlatCents, tradeCap200Cents]
  all_goals
    have hEq : (evalTrade inp).tradeDeclarationChargeCents =
        (applyTradeCap true inp.declarationType (uncappedTradeChargeCents inp.declarationType inp.goodsValueCents)).1 := by
      simp [evalTrade, hKey]
    rw [hEq]
    exact hCap inp.declarationType _ (by simp [hdt])

theorem trade_pre_2018_charge_uncapped (inp : TradeInput)
    (hPre : inp.movementDate.toKey < cap60eCapEffectiveDate.toKey) :
    (evalTrade inp).tradeDeclarationChargeCents = (evalTrade inp).uncappedTradeChargeCents ∧
      (evalTrade inp).cap200Applied = false := by
  have hNotGe : ¬(inp.movementDate.toKey ≥ cap60eCapEffectiveDate.toKey) := by omega
  cases hdt : inp.declarationType <;> simp [evalTrade, applyTradeCap, hdt, hNotGe]

theorem trade_ad_valorem_monotone (v1 v2 : Nat) (hLe : v1 ≤ v2) :
    uncappedAdValoremCents v1 ≤ uncappedAdValoremCents v2 := by
  unfold uncappedAdValoremCents
  by_cases h1 : v1 = 0
  · subst h1; simp
  · have h2 : v2 ≠ 0 := by omega
    have hb1 : (v1 == 0) = false := beq_false_of_ne h1
    have hb2 : (v2 == 0) = false := beq_false_of_ne h2
    simp only [hb1, hb2, Bool.false_eq_true, ↓reduceIte]
    have hMills :
        (if v1 ≤ tradeBaseLimitCents then tradeBaseChargeMills
         else tradeBaseChargeMills + (v1 - tradeBaseLimitCents + tradeExtraStepCents - 1) / tradeExtraStepCents * tradeExtraStepMills) ≤
        (if v2 ≤ tradeBaseLimitCents then tradeBaseChargeMills
         else tradeBaseChargeMills + (v2 - tradeBaseLimitCents + tradeExtraStepCents - 1) / tradeExtraStepCents * tradeExtraStepMills) := by
      by_cases hb : v1 ≤ tradeBaseLimitCents
      · simp only [hb, ↓reduceIte]
        by_cases hb' : v2 ≤ tradeBaseLimitCents
        · simp [hb']
        · simp [hb']
      · have hb' : ¬(v2 ≤ tradeBaseLimitCents) := by omega
        simp only [hb, hb', ↓reduceIte]
        have hDiv : (v1 - tradeBaseLimitCents + tradeExtraStepCents - 1) / tradeExtraStepCents ≤
                    (v2 - tradeBaseLimitCents + tradeExtraStepCents - 1) / tradeExtraStepCents :=
          Nat.div_le_div_right (by omega)
        exact Nat.add_le_add_left (Nat.mul_le_mul_right tradeExtraStepMills hDiv) _
    apply Nat.mul_le_mul_right 10
    exact Nat.div_le_div_right (by omega)

theorem trade_clothing_levy_uncapped_exact (v : Nat) :
    clothingLevyCentsOf .domesticExportClothingFootwear v =
      if v == 0 then 0
      else ((v + clothingLevyStepCents - 1) / clothingLevyStepCents) * clothingLevyPerStepCents := by
  by_cases h : v = 0
  · subst h; simp [clothingLevyCentsOf]
  · have hb : (v == 0) = false := beq_false_of_ne h
    simp [clothingLevyCentsOf, hb]

private theorem rolloverDayNum_ge_and_unblocked (hols weath : List Nat) (fuel start eff steps : Nat)
    (h : rolloverDayNum hols weath fuel start = some (eff, steps)) :
    start ≤ eff ∧ eff = start + steps ∧ isBlockedDay hols weath eff = false := by
  induction fuel generalizing start eff steps with
  | zero =>
    unfold rolloverDayNum at h
    split at h
    · contradiction
    · simp only [Option.some.injEq, Prod.mk.injEq] at h
      rcases h with ⟨rfl, rfl⟩
      rename_i hnb
      simp only [Bool.not_eq_true] at hnb
      exact ⟨Nat.le_refl _, by omega, hnb⟩
  | succ f ih =>
    unfold rolloverDayNum at h
    split at h
    · cases hr : rolloverDayNum hols weath f (start + 1) with
      | none => simp [hr] at h
      | some p =>
        rcases p with ⟨e', s'⟩
        simp only [hr, Option.some.injEq, Prod.mk.injEq] at h
        rcases h with ⟨rfl, rfl⟩
        obtain ⟨hle, heq, hnb⟩ := ih (start + 1) e' s' hr
        exact ⟨by omega, by omega, hnb⟩
    · simp only [Option.some.injEq, Prod.mk.injEq] at h
      rcases h with ⟨rfl, rfl⟩
      rename_i hnb
      simp only [Bool.not_eq_true] at hnb
      exact ⟨Nat.le_refl _, by omega, hnb⟩

theorem trade_deadline_rollover_ge_raw_and_unblocked (inp : TradeInput)
    (effDay steps : Nat)
    (hRoll : rolloverDayNum (inp.holidays.map toDayNum) (inp.severeWeatherDays.map toDayNum) 366
      (toDayNum inp.movementDate + tradeDeadlineDays) = some (effDay, steps)) :
    (evalTrade inp).effectiveDeadline = fromDayNum effDay ∧
      (evalTrade inp).rolloverDays = steps ∧
      toDayNum inp.movementDate + tradeDeadlineDays ≤ effDay ∧
      isBlockedDay (inp.holidays.map toDayNum) (inp.severeWeatherDays.map toDayNum) effDay = false := by
  obtain ⟨hle, _, hnb⟩ :=
    rolloverDayNum_ge_and_unblocked (inp.holidays.map toDayNum) (inp.severeWeatherDays.map toDayNum)
      366 (toDayNum inp.movementDate + tradeDeadlineDays) effDay steps hRoll
  simp only [evalTrade, rolloverTradeDeadline, hRoll]
  exact ⟨trivial, trivial, hle, hnb⟩

theorem trade_on_time_zero_penalty (inp : TradeInput)
    (hOnTime : (evalTrade inp).isOnTime = true) :
    (evalTrade inp).latePenaltyTier = "on_time" ∧
      (evalTrade inp).latePenaltyCents = 0 ∧
      (evalTrade inp).daysLatePastEffectiveDeadline = 0 := by
  simp only [evalTrade] at hOnTime ⊢
  simp [hOnTime, latePenaltyForTier]

theorem trade_late_penalty_doubles_above_20k (tier : Nat) (hLate : tier ≥ 1) :
    latePenaltyForTier tier true = 2 * latePenaltyForTier tier false := by
  match tier with
  | 0 => omega
  | 1 => simp [latePenaltyForTier, tradeLateT1HighCents, tradeLateT1LowCents]
  | 2 => simp [latePenaltyForTier, tradeLateT2HighCents, tradeLateT2LowCents]
  | n + 3 => simp [latePenaltyForTier, tradeLateT3HighCents, tradeLateT3LowCents]

theorem trade_late_penalty_monotone_in_date_and_value (t1 t2 : Nat) (h1 h2 : Bool)
    (ht : t1 ≤ t2) (hv : h1 = true → h2 = true) :
    latePenaltyForTier t1 h1 ≤ latePenaltyForTier t2 h2 := by
  unfold latePenaltyForTier
  match t1, t2, h1, h2 with
  | 0, _, _, _ => simp
  | 1, 0, _, _ => omega
  | 2, 0, _, _ | 2, 1, _, _ => omega
  | _ + 3, 0, _, _ | _ + 3, 1, _, _ | _ + 3, 2, _, _ => omega
  | _, _, true, false => exact absurd (hv rfl) (by decide)
  | 1, 1, false, false | 1, 1, false, true | 1, 1, true, true =>
    simp [tradeLateT1LowCents, tradeLateT1HighCents]
  | 1, 2, false, false | 1, 2, false, true | 1, 2, true, true =>
    simp [tradeLateT1LowCents, tradeLateT1HighCents, tradeLateT2LowCents, tradeLateT2HighCents]
  | 1, _ + 3, false, false | 1, _ + 3, false, true | 1, _ + 3, true, true =>
    simp [tradeLateT1LowCents, tradeLateT1HighCents, tradeLateT3LowCents, tradeLateT3HighCents]
  | 2, 2, false, false | 2, 2, false, true | 2, 2, true, true =>
    simp [tradeLateT2LowCents, tradeLateT2HighCents]
  | 2, _ + 3, false, false | 2, _ + 3, false, true | 2, _ + 3, true, true =>
    simp [tradeLateT2LowCents, tradeLateT2HighCents, tradeLateT3LowCents, tradeLateT3HighCents]
  | _ + 3, _ + 3, false, false | _ + 3, _ + 3, false, true | _ + 3, _ + 3, true, true =>
    simp [tradeLateT3LowCents, tradeLateT3HighCents]

theorem trade_total_payable_conservation (inp : TradeInput) :
    (evalTrade inp).totalPayableCents =
      (evalTrade inp).tradeDeclarationChargeCents +
      (evalTrade inp).clothingLevyCents +
      (evalTrade inp).latePenaltyCents := by
  simp [evalTrade]

/-! ## Strict CLI Parsers & JSON Serialization -/

private def isAsciiDigit (c : Char) : Bool :=
  c ≥ '0' && c ≤ '9'

private def parseNatStrict (field : String) (s : String) : Except String Nat := do
  if s.isEmpty then
    throw s!"{field} cannot be empty."
  if s.startsWith "0" && s.length > 1 then
    throw s!"{field} cannot have leading zeros."
  if !(s.toList.all isAsciiDigit) then
    throw s!"{field} must contain ASCII digits only."
  match s.toNat? with
  | some n => return n
  | none => throw s!"Invalid natural number for {field}."

private def parseNatBounded (field : String) (s : String) (lo hi : Nat) : Except String Nat := do
  let n ← parseNatStrict field s
  if n < lo || n > hi then
    throw s!"{field} out of range [{lo}, {hi}]."
  return n

private def parseBoolStrict (field : String) (s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{field} must be 'true' or 'false'."

private def parseIsoStrict (field : String) (s : String) : Except String YMD := do
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length != 4 || mStr.length != 2 || dStr.length != 2 then
      throw s!"{field} must use strict YYYY-MM-DD."
    if !(yStr.toList.all isAsciiDigit) || !(mStr.toList.all isAsciiDigit) || !(dStr.toList.all isAsciiDigit) then
      throw s!"{field} must contain digits only."
    match yStr.toNat?, mStr.toNat?, dStr.toNat? with
    | some y, some m, some d =>
      let maxDay := daysInMonth y m
      if y < 1900 || y > 2100 || m < 1 || m > 12 || d < 1 || d > maxDay then
        throw s!"{field} is not a valid date in 1900..2100."
      let ymd : YMD := { year := y, month := m, day := d }
      if ymd.toISO != s then
        throw s!"{field} must be canonical YYYY-MM-DD without whitespace."
      return ymd
    | _, _, _ => throw s!"{field} could not be parsed."
  | _ => throw s!"{field} must use strict YYYY-MM-DD."

private def parseCsvDates (field : String) (s : String) : Except String (List YMD) := do
  if s == "-" then return []
  let parts := s.splitOn ","
  if parts.length > maxListDates then
    throw s!"{field} cannot contain more than {maxListDates} dates."
  parts.mapM (parseIsoStrict field)

def cbniResultToJson (r : CbniResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("mode", jStr "cbni_cap629"),
    ("regime_applied", jStr r.regimeApplied),
    ("crossing_date", jStr r.crossingDate.toISO),
    ("crossing_mode", jStr r.crossingMode.toSlug),
    ("total_cbni_cents", jNat r.totalCbniCents),
    ("threshold_cents", jNat r.thresholdCents),
    ("exceeds_threshold", jBool r.exceedsThreshold),
    ("traveller_age_years", jNat r.travellerAgeYears),
    ("is_young_person", jBool r.isYoungPerson),
    ("accompanied_by_adult", jBool r.accompaniedByAdult),
    ("customs_officer_requested_disclosure", jBool r.customsOfficerRequestedDisclosure),
    ("declaration_required", jBool r.declarationRequired),
    ("channel_required", jStr r.channelRequired),
    ("responsible_party", jStr r.responsibleParty),
    ("declared_or_disclosed", jBool r.declaredOrDisclosed),
    ("made_false_declaration", jBool r.madeFalseDeclaration),
    ("offence_triggered", jBool r.offenceTriggered),
    ("s13_discharge_eligible", jBool r.s13DischargeEligible),
    ("fixed_discharge_amount_cents", jNat r.fixedDischargeAmountCents),
    ("max_fine_cents", jNat r.maxFineCents),
    ("max_imprisonment_months", jNat r.maxImprisonmentMonths),
    ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
    ("lean_theorems", jArr (cbniLeanTheorems.map jStr))
  ]

def tradeResultToJson (r : TradeResult) : String :=
  let tier :=
    if r.movementDate.toKey < cap60e2012EffectiveDate.toKey then
      VerificationTier.tier1OfficialVectors
    else
      VerificationTier.tier3Lean4Proved
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("mode", jStr "trade_cap60e"),
    ("charge_regime", jStr r.chargeRegime),
    ("movement_date", jStr r.movementDate.toISO),
    ("lodgement_date", jStr r.lodgementDate.toISO),
    ("declaration_type", jStr r.declarationType.toSlug),
    ("goods_value_cents", jNat r.goodsValueCents),
    ("raw_deadline", jStr r.rawDeadline.toISO),
    ("effective_deadline", jStr r.effectiveDeadline.toISO),
    ("rollover_days", jNat r.rolloverDays),
    ("one_month_14d_boundary", jStr r.oneMonth14dBoundary.toISO),
    ("two_months_14d_boundary", jStr r.twoMonths14dBoundary.toISO),
    ("is_on_time", jBool r.isOnTime),
    ("days_late_past_effective_deadline", jNat r.daysLatePastEffectiveDeadline),
    ("high_value_penalty_band", jBool r.highValuePenaltyBand),
    ("late_penalty_tier", jStr r.latePenaltyTier),
    ("uncapped_trade_charge_cents", jNat r.uncappedTradeChargeCents),
    ("trade_declaration_charge_cents", jNat r.tradeDeclarationChargeCents),
    ("cap_200_applied", jBool r.cap200Applied),
    ("clothing_levy_cents", jNat r.clothingLevyCents),
    ("late_penalty_cents", jNat r.latePenaltyCents),
    ("total_payable_cents", jNat r.totalPayableCents),
    ("verification_tier", jStr tier.toSlug),
    ("lean_theorems", jArr (tradeLeanTheorems.map jStr))
  ]

def evalCli (args : List String) : Except String String :=
  match args with
  | ["cbni_cap629", dateStr, modeStr, cbniStr, ageStr, accStr, reqStr, declStr, falseStr, firstStr, mlStr, suspStr] => do
    let d ← parseIsoStrict "crossing_date" dateStr
    let cm ← match parseCrossingMode modeStr with
      | some m => .ok m
      | none => .error s!"Invalid crossing_mode: {modeStr}"
    let cbni ← parseNatBounded "total_cbni_cents" cbniStr 0 maxAmountCents
    let age ← parseNatBounded "traveller_age_years" ageStr 0 maxAgeYears
    let acc ← parseBoolStrict "accompanied_by_adult" accStr
    let req ← parseBoolStrict "customs_officer_requested_disclosure" reqStr
    let decl ← parseBoolStrict "declared_or_disclosed" declStr
    let falseDecl ← parseBoolStrict "made_false_declaration" falseStr
    if cm == .departureControlPoint && !req && falseDecl then
      throw "made_false_declaration cannot be true on departure when customs_officer_requested_disclosure is false."
    let firstTime ← parseBoolStrict "is_first_time_cbni_breach" firstStr
    let noMl ← parseBoolStrict "no_prior_ml_tf_conviction" mlStr
    let susp ← parseBoolStrict "suspected_crime_or_terrorist_property" suspStr
    let r := evalCbni {
      crossingDate := d
      crossingMode := cm
      totalCbniCents := cbni
      travellerAgeYears := age
      accompaniedByAdult := acc
      customsOfficerRequestedDisclosure := req
      declaredOrDisclosed := decl
      madeFalseDeclaration := falseDecl
      isFirstTimeCbniBreach := firstTime
      noPriorMlTfConviction := noMl
      suspectedCrimeOrTerroristProperty := susp
    }
    return cbniResultToJson r
  | ["trade_cap60e", movStr, lodgeStr, typeStr, valStr, holStr, weathStr] => do
    let mov ← parseIsoStrict "movement_date" movStr
    let lodge ← parseIsoStrict "lodgement_date" lodgeStr
    if lodge.toKey < mov.toKey then
      throw "lodgement_date cannot precede movement_date."
    let dt ← match parseDeclarationType typeStr with
      | some t => .ok t
      | none => .error s!"Invalid declaration_type: {typeStr}"
    let val ← parseNatBounded "goods_value_cents" valStr 0 maxAmountCents
    let hols ← parseCsvDates "holidays" holStr
    let weath ← parseCsvDates "severe_weather_days" weathStr
    let r := evalTrade {
      movementDate := mov
      lodgementDate := lodge
      declarationType := dt
      goodsValueCents := val
      holidays := hols
      severeWeatherDays := weath
    }
    return tradeResultToJson r
  | _ =>
    .error "Usage: hk-rules cap629-cbni-trade (cbni_cap629 <11 args> | trade_cap60e <6 args>)"

private def runCli (args : List String) : IO UInt32 := do
  match evalCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap629-cbni-trade", runCli)
]

end HKRules.Rules.Cap629.CbniTradeDeclarations
