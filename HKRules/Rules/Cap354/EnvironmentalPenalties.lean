/-
  HKRules.Rules.Cap354.EnvironmentalPenalties
  Clean-room formalization of Hong Kong environmental statutory penalty gates:
  - Product Eco-responsibility Ordinance (Cap. 603) Part 6 (Regulated Plastic Products;
    added by Ord. No. 27 of 2023 s. 36; Phase 1 commenced 2024-04-22 via L.N. 3 of 2024;
    NOT Cap. 354):
    * ss. 67(1), 73(1), 77(1), 77(2), 80(1), 82(1) Level 6 court fine (HK$100,000, 0m prison)
    * Division 7 fixed penalty (ss. 83-91): eligible ONLY for ss. 73(1), 77(1), 80(1), 82(1)
      (excludes s. 67(1) manufacture and s. 77(2) oxo-degradable plastics):
      HK$2,000 penalty notice (21d), HK$2,000 demand notice (10d, 6m service limit),
      HK$4,300 magistrate recovery order (HK$2,000 + HK$2,000 + HK$300 costs, 14d payment & review)
    * Statutory medical/disability exceptions under s. 71 and s. 74(2)(d)
    * Non-statutory EPD administrative policy: 6-month adaptation period (2024-04-22..2024-10-21)
      and 10-working-day written warning rectification step from 2024-10-22
  - Waste Disposal Ordinance (Cap. 354) court ceilings (disjoint from Cap. 570 FPN):
    * ss. 16, 16A, 16B (>20 m^2 private lot from 2014-08-04, Ord. No. 19 of 2013) & s. 18(1)
    * s. 17 & s. 18(1A); s. 18(2) emergency defence (inapplicable to s. 20E)
    * Part IVA s. 20E(1) unpermitted import/export (HK$200k + 6m; HK$500k + 24m; 0/day)
  - Air Pollution Control Ordinance (Cap. 311):
    * s. 10(7)(a) failure to cease polluting process (HK$500k + 12m + HK$100k/day)
    * s. 10(7)(b) other abatement notice breach & s. 10(5) 7-day verbal confirmation rule
    * ss. 12(2), 13(2), 30(2), 30A & s. 30B(1) per-tonne excess emission (HK$30k / HK$60k + 6m)
  - Noise Control Ordinance (Cap. 400):
    * s. 6(1) PME, s. 6(2) designated-area PCW, s. 6(3)-(4) percussive piling (absolute ban in
      restricted hours 19:00-07:00 & Sundays/gazetted general holidays; CNP required even daytime)
    * s. 6(6) domestic DIY single hand-held portable PME exemption
    * s. 6(5) & s. 13(7) penalties (HK$100k / HK$200k + HK$20k/day, 0m prison); s. 13(5) >=21d lead
    * s. 4 (23:00-07:00 & general holidays) & s. 5 (any time) Level 3 HK$10,000

  Pure Lean 4.36.0 formalization with zero external dependencies and exact Nat arithmetic.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap354.EnvironmentalPenalties

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum isSundayDay)

def envRuleId : String :=
  "statutes.env.cap311_cap354_cap400_cap603_penalties"

def envVerificationTier : String :=
  "tier3_lean4_proved"

def cap603Commencement : YMD := { year := 2024, month := 4, day := 22 }
def cap603AdaptationEnd : YMD := { year := 2024, month := 10, day := 21 }
def cap354S16bCommencement : YMD := { year := 2014, month := 8, day := 4 }

def cap603FixedPenaltyCents : Nat := 200000
def cap603RecoveryAddCents : Nat := 200000
def cap603RecoveryCostsCents : Nat := 30000
def cap603CourtMaxFineCents : Nat := 10000000
def cap603EpdWarningDays : Nat := 10
def cap603EpdPolicyNote : String :=
  "Administrative EPD policy (not a Cap. 603 statutory exemption): 6m adaptation ended 2024-10-21; 10-working-day written warning precedes s. 83 FPN."

def cap354S16bAreaThresholdSqm : Nat := 20
def cap311S10VerbalConfirmDays : Nat := 7
def cap311S30bFirstPerTonneCents : Nat := 3000000
def cap311S30bSubsequentPerTonneCents : Nat := 6000000

def cap400S6EndMinute : Nat := 420
def cap400S6StartMinute : Nat := 1140
def cap400S4EndMinute : Nat := 420
def cap400S4StartMinute : Nat := 1380
def cap400S6S13FirstCents : Nat := 10000000
def cap400S6S13SubsequentCents : Nat := 20000000
def cap400S6S13DailyCents : Nat := 2000000
def cap400Level3Cents : Nat := 1000000
def cap400S13MinLeadDays : Nat := 21

def maxContinuingDaysBound : Nat := 3650
def maxAreaSqmBound : Nat := 1000000
def maxExcessTonnesBound : Nat := 1000000
def maxHolidayDatesBound : Nat := 200

def theoremsCap603 : List String := [
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_pre_commencement_zero_penalties",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_adaptation_window_still_statutorily_in_force",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_non_fpn_offences_never_fpn_eligible",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_recovery_order_exact_430k_cents",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_medical_exception_only_for_s73_and_s77_1"
]

def theoremsCap354 : List String := [
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_s16b_pre_commencement_zero_penalty",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_s16b_exempt_at_or_below_20sqm",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_subsequent_fine_monotone",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_s18_2_defence_inapplicable_to_s20e",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_s20e_subsequent_24m_and_zero_daily"
]

def theoremsCap311 : List String := [
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap311_s10_cease_strictly_dominates_other",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap311_continuing_fine_linear_and_monotone",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap311_s30b_subsequent_doubles_rate_per_tonne",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap311_s10_5_verbal_confirm_cutoff_7d"
]

def theoremsCap400 : List String := [
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_sunday_always_restricted",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_gazetted_holiday_always_restricted",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_daytime_non_holiday_unrestricted",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_4_percussive_piling_restricted_ignores_cnp",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_6_domestic_diy_exempts_pme_and_pcw",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_zero_imprisonment_across_all_offences",
  "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s13_5_lead_days_gate"
]

inductive Mode where
  | cap603PlasticsBan
  | cap354WasteDisposal
  | cap311AirPollution
  | cap400NoiseControl
  deriving Repr, DecidableEq

def Mode.toSlug : Mode → String
  | .cap603PlasticsBan => "cap603_plastics_ban"
  | .cap354WasteDisposal => "cap354_waste_disposal"
  | .cap311AirPollution => "cap311_air_pollution"
  | .cap400NoiseControl => "cap400_noise_control"

def parseMode (s : String) : Option Mode :=
  match s with
  | "cap603_plastics_ban" => some .cap603PlasticsBan
  | "cap354_waste_disposal" => some .cap354WasteDisposal
  | "cap311_air_pollution" => some .cap311AirPollution
  | "cap400_noise_control" => some .cap400NoiseControl
  | _ => none

/-! ## Mode 1: Cap. 603 Part 6 Regulated Plastic Products -/

inductive PlasticsOffence where
  | s73TablewareSupplyDisplay
  | s77OtherPlasticSupplyDisplay
  | s80FreeSupplyOrPromoTissue
  | s82HotelGuesthouseCharge
  | s67ProhibitedManufacture
  | s77OxoDegradableSupplyDisplay
  deriving Repr, DecidableEq

def PlasticsOffence.toSlug : PlasticsOffence → String
  | .s73TablewareSupplyDisplay => "s73_tableware_supply_display"
  | .s77OtherPlasticSupplyDisplay => "s77_other_plastic_supply_display"
  | .s80FreeSupplyOrPromoTissue => "s80_free_supply_or_promo_tissue"
  | .s82HotelGuesthouseCharge => "s82_hotel_guesthouse_charge"
  | .s67ProhibitedManufacture => "s67_prohibited_manufacture"
  | .s77OxoDegradableSupplyDisplay => "s77_oxo_degradable_supply_display"

def parsePlasticsOffence (s : String) : Option PlasticsOffence :=
  match s with
  | "s73_tableware_supply_display" => some .s73TablewareSupplyDisplay
  | "s77_other_plastic_supply_display" => some .s77OtherPlasticSupplyDisplay
  | "s80_free_supply_or_promo_tissue" => some .s80FreeSupplyOrPromoTissue
  | "s82_hotel_guesthouse_charge" => some .s82HotelGuesthouseCharge
  | "s67_prohibited_manufacture" => some .s67ProhibitedManufacture
  | "s77_oxo_degradable_supply_display" => some .s77OxoDegradableSupplyDisplay
  | _ => none

def PlasticsOffence.isFpnEligible : PlasticsOffence → Bool
  | .s73TablewareSupplyDisplay => true
  | .s77OtherPlasticSupplyDisplay => true
  | .s80FreeSupplyOrPromoTissue => true
  | .s82HotelGuesthouseCharge => true
  | .s67ProhibitedManufacture => false
  | .s77OxoDegradableSupplyDisplay => false

def PlasticsOffence.medicalExceptionAvailable : PlasticsOffence → Bool
  | .s73TablewareSupplyDisplay => true
  | .s77OtherPlasticSupplyDisplay => true
  | .s80FreeSupplyOrPromoTissue => false
  | .s82HotelGuesthouseCharge => false
  | .s67ProhibitedManufacture => false
  | .s77OxoDegradableSupplyDisplay => false

def PlasticsOffence.citation : PlasticsOffence → String
  | .s73TablewareSupplyDisplay => "Cap. 603 ss. 68-73, 83-91 & Sch. 10 Pts. 3-6 (not Cap. 354)"
  | .s77OtherPlasticSupplyDisplay => "Cap. 603 ss. 74, 76(1), 77(1), 83-91 & Sch. 10 Pt. 7 (not Cap. 354)"
  | .s80FreeSupplyOrPromoTissue => "Cap. 603 ss. 78-80, 83-91 & Sch. 10 Pt. 8 (not Cap. 354)"
  | .s82HotelGuesthouseCharge => "Cap. 603 ss. 81-82, 83-91 & Sch. 10 Pt. 9 (not Cap. 354)"
  | .s67ProhibitedManufacture => "Cap. 603 ss. 66-67 & Sch. 10 Pt. 2 (prosecution only; excluded from s. 83(1) FPN)"
  | .s77OxoDegradableSupplyDisplay => "Cap. 603 ss. 75, 76(2) & 77(2)-(3) (prosecution only; excluded from s. 83(1) FPN)"

inductive PlasticsStage where
  | penaltyNotice
  | demandNotice
  | magistrateRecoveryOrder
  | courtProsecution
  deriving Repr, DecidableEq

def PlasticsStage.toSlug : PlasticsStage → String
  | .penaltyNotice => "penalty_notice"
  | .demandNotice => "demand_notice"
  | .magistrateRecoveryOrder => "magistrate_recovery_order"
  | .courtProsecution => "court_prosecution"

def parsePlasticsStage (s : String) : Option PlasticsStage :=
  match s with
  | "penalty_notice" => some .penaltyNotice
  | "demand_notice" => some .demandNotice
  | "magistrate_recovery_order" => some .magistrateRecoveryOrder
  | "court_prosecution" => some .courtProsecution
  | _ => none

structure Cap603Verdict where
  regimeApplied : String
  statutoryCitation : String
  statutoryOffenceInForce : Bool
  offenceTriggered : Bool
  baseMaxFineCents : Nat
  maxImprisonmentMonths : Nat
  stageAvailable : Bool
  fixedPenaltyEligible : Bool
  fixedPenaltyCents : Nat
  additionalPenaltyCents : Nat
  recoveryOrderCostsCents : Nat
  totalFixedPenaltyPayableCents : Nat
  paymentWindowDays : Option Nat
  demandNoticeServiceLimitMonths : Option Nat
  recoveryOrderReviewDays : Option Nat
  statutoryExceptionApplies : Bool
  epdAdaptationPeriodActive : Bool
  epdEnforcementPosture : String
  epdWarningRectificationWorkingDays : Option Nat
  epdPolicyNote : Option String
  deriving Repr, DecidableEq

def evalCap603 (d : YMD) (off : PlasticsOffence) (stage : PlasticsStage) (medicalExc : Bool) : Cap603Verdict :=
  if d.toKey < cap603Commencement.toKey then
    { regimeApplied := "pre_commencement_pre_2024_04_22"
      statutoryCitation := "Ord. No. 27 of 2023; L.N. 3 of 2024 (Cap. 603 Pt. 6 Phase 1 commenced 2024-04-22)"
      statutoryOffenceInForce := false
      offenceTriggered := false
      baseMaxFineCents := 0
      maxImprisonmentMonths := 0
      stageAvailable := false
      fixedPenaltyEligible := false
      fixedPenaltyCents := 0
      additionalPenaltyCents := 0
      recoveryOrderCostsCents := 0
      totalFixedPenaltyPayableCents := 0
      paymentWindowDays := none
      demandNoticeServiceLimitMonths := none
      recoveryOrderReviewDays := none
      statutoryExceptionApplies := false
      epdAdaptationPeriodActive := false
      epdEnforcementPosture := "not_in_force"
      epdWarningRectificationWorkingDays := none
      epdPolicyNote := none }
  else
    let inAdapt := decide (cap603Commencement.toKey ≤ d.toKey ∧ d.toKey ≤ cap603AdaptationEnd.toKey)
    let regime := if inAdapt then "cap603_part6_phase1_adaptation_policy_window" else "cap603_part6_phase1_full_enforcement"
    let statExc := medicalExc && off.medicalExceptionAvailable
    let fpnElig := !statExc && off.isFpnEligible
    let posture :=
      if statExc then "exempt_under_statutory_medical_or_disability_exception"
      else if inAdapt then "publicity_and_education_adaptation_policy"
      else if fpnElig then "written_warning_10_working_days_then_fpn_or_prosecution"
      else "prosecution_only_non_fpn_offence"
    let warnDays := if !statExc && !inAdapt && fpnElig then some cap603EpdWarningDays else none
    if statExc then
      { regimeApplied := regime
        statutoryCitation := off.citation
        statutoryOffenceInForce := true
        offenceTriggered := false
        baseMaxFineCents := 0
        maxImprisonmentMonths := 0
        stageAvailable := false
        fixedPenaltyEligible := false
        fixedPenaltyCents := 0
        additionalPenaltyCents := 0
        recoveryOrderCostsCents := 0
        totalFixedPenaltyPayableCents := 0
        paymentWindowDays := none
        demandNoticeServiceLimitMonths := none
        recoveryOrderReviewDays := none
        statutoryExceptionApplies := true
        epdAdaptationPeriodActive := inAdapt
        epdEnforcementPosture := posture
        epdWarningRectificationWorkingDays := warnDays
        epdPolicyNote := some cap603EpdPolicyNote }
    else
      let (stageAvail, fpnOut, addOut, costOut, payDays, dnLimit, roRev) :=
        match stage with
        | .courtProsecution => (true, 0, 0, 0, none, none, none)
        | .penaltyNotice =>
          if fpnElig then (true, cap603FixedPenaltyCents, 0, 0, some 21, none, none)
          else (false, 0, 0, 0, none, none, none)
        | .demandNotice =>
          if fpnElig then (true, cap603FixedPenaltyCents, 0, 0, some 10, some 6, none)
          else (false, 0, 0, 0, none, none, none)
        | .magistrateRecoveryOrder =>
          if fpnElig then (true, cap603FixedPenaltyCents, cap603RecoveryAddCents, cap603RecoveryCostsCents, some 14, none, some 14)
          else (false, 0, 0, 0, none, none, none)
      { regimeApplied := regime
        statutoryCitation := off.citation
        statutoryOffenceInForce := true
        offenceTriggered := true
        baseMaxFineCents := cap603CourtMaxFineCents
        maxImprisonmentMonths := 0
        stageAvailable := stageAvail
        fixedPenaltyEligible := fpnElig
        fixedPenaltyCents := fpnOut
        additionalPenaltyCents := addOut
        recoveryOrderCostsCents := costOut
        totalFixedPenaltyPayableCents := fpnOut + addOut + costOut
        paymentWindowDays := payDays
        demandNoticeServiceLimitMonths := dnLimit
        recoveryOrderReviewDays := roRev
        statutoryExceptionApplies := false
        epdAdaptationPeriodActive := inAdapt
        epdEnforcementPosture := posture
        epdWarningRectificationWorkingDays := warnDays
        epdPolicyNote := some cap603EpdPolicyNote }

/-! ## Mode 2: Cap. 354 Waste Disposal Ordinance Court Ceilings -/

inductive WasteOffence where
  | s16UnlicensedWasteDisposal
  | s16aUnlawfulWasteDeposition
  | s16bPrivateLotConstructionWaste
  | s17ChemicalWasteNotice
  | s20eUnpermittedImportExport
  deriving Repr, DecidableEq

def WasteOffence.toSlug : WasteOffence → String
  | .s16UnlicensedWasteDisposal => "s16_unlicensed_waste_disposal"
  | .s16aUnlawfulWasteDeposition => "s16a_unlawful_waste_deposition"
  | .s16bPrivateLotConstructionWaste => "s16b_private_lot_construction_waste"
  | .s17ChemicalWasteNotice => "s17_chemical_waste_notice"
  | .s20eUnpermittedImportExport => "s20e_unpermitted_import_export"

def parseWasteOffence (s : String) : Option WasteOffence :=
  match s with
  | "s16_unlicensed_waste_disposal" => some .s16UnlicensedWasteDisposal
  | "s16a_unlawful_waste_deposition" => some .s16aUnlawfulWasteDeposition
  | "s16b_private_lot_construction_waste" => some .s16bPrivateLotConstructionWaste
  | "s17_chemical_waste_notice" => some .s17ChemicalWasteNotice
  | "s20e_unpermitted_import_export" => some .s20eUnpermittedImportExport
  | _ => none

def WasteOffence.firstFineCents : WasteOffence → Nat
  | .s16UnlicensedWasteDisposal => 20000000
  | .s16aUnlawfulWasteDeposition => 20000000
  | .s16bPrivateLotConstructionWaste => 20000000
  | .s17ChemicalWasteNotice => 10000000
  | .s20eUnpermittedImportExport => 20000000

def WasteOffence.subsequentFineCents : WasteOffence → Nat
  | .s16UnlicensedWasteDisposal => 50000000
  | .s16aUnlawfulWasteDeposition => 50000000
  | .s16bPrivateLotConstructionWaste => 50000000
  | .s17ChemicalWasteNotice => 20000000
  | .s20eUnpermittedImportExport => 50000000

def WasteOffence.firstImprisonmentMonths : WasteOffence → Nat
  | .s16UnlicensedWasteDisposal => 6
  | .s16aUnlawfulWasteDeposition => 6
  | .s16bPrivateLotConstructionWaste => 6
  | .s17ChemicalWasteNotice => 0
  | .s20eUnpermittedImportExport => 6

def WasteOffence.subsequentImprisonmentMonths : WasteOffence → Nat
  | .s16UnlicensedWasteDisposal => 6
  | .s16aUnlawfulWasteDeposition => 6
  | .s16bPrivateLotConstructionWaste => 6
  | .s17ChemicalWasteNotice => 6
  | .s20eUnpermittedImportExport => 24

def WasteOffence.dailyContinuingCents : WasteOffence → Nat
  | .s16UnlicensedWasteDisposal => 1000000
  | .s16aUnlawfulWasteDeposition => 1000000
  | .s16bPrivateLotConstructionWaste => 1000000
  | .s17ChemicalWasteNotice => 1000000
  | .s20eUnpermittedImportExport => 0

def WasteOffence.s18DefenceAvailable : WasteOffence → Bool
  | .s20eUnpermittedImportExport => false
  | _ => true

def WasteOffence.citation : WasteOffence → String
  | .s16UnlicensedWasteDisposal => "Cap. 354 ss. 16 & 18(1)-(2)"
  | .s16aUnlawfulWasteDeposition => "Cap. 354 ss. 16A & 18(1)-(2) (court ceilings; distinct from Cap. 570 FPN)"
  | .s16bPrivateLotConstructionWaste => "Cap. 354 ss. 16B & 18(1)-(2) (Ord. No. 19 of 2013, commenced 2014-08-04)"
  | .s17ChemicalWasteNotice => "Cap. 354 ss. 17 & 18(1A)-(2)"
  | .s20eUnpermittedImportExport => "Cap. 354 Pt. IVA s. 20E(1) (s. 18(2) defence inapplicable)"

structure Cap354Verdict where
  regimeApplied : String
  statutoryCitation : String
  statutoryOffenceInForce : Bool
  offenceTriggered : Bool
  baseMaxFineCents : Nat
  dailyContinuingFineCents : Nat
  totalContinuingFineCents : Nat
  totalMaxFineCents : Nat
  maxImprisonmentMonths : Nat
  s16bAreaThresholdSqm : Option Nat
  s16bAreaThresholdExceeded : Option Bool
  s18EmergencyDefenceApplies : Bool
  deriving Repr, DecidableEq

def evalCap354
    (d : YMD)
    (off : WasteOffence)
    (isSub : Bool)
    (contDays : Nat)
    (areaSqm : Option Nat)
    (emergency : Bool) : Cap354Verdict :=
  let isS16b := off == .s16bPrivateLotConstructionWaste
  if isS16b && d.toKey < cap354S16bCommencement.toKey then
    let exceeded := match areaSqm with | some a => decide (a > cap354S16bAreaThresholdSqm) | none => false
    { regimeApplied := "pre_commencement_s16b_pre_2014_08_04"
      statutoryCitation := "Ord. No. 19 of 2013 (Cap. 354 s. 16B commenced 2014-08-04)"
      statutoryOffenceInForce := false
      offenceTriggered := false
      baseMaxFineCents := 0
      dailyContinuingFineCents := 0
      totalContinuingFineCents := 0
      totalMaxFineCents := 0
      maxImprisonmentMonths := 0
      s16bAreaThresholdSqm := some cap354S16bAreaThresholdSqm
      s16bAreaThresholdExceeded := some exceeded
      s18EmergencyDefenceApplies := false }
  else
    let areaExceededOpt : Option Bool :=
      if isS16b then
        match areaSqm with
        | some a => some (decide (a > cap354S16bAreaThresholdSqm))
        | none => none
      else none
    let defenceApplies := emergency && off.s18DefenceAvailable
    let (regime, triggered, baseFine, dailyFine, prisonM) :=
      if isS16b && areaExceededOpt == some false then
        ("cap354_s16b_exempt_at_or_below_20sqm", false, 0, 0, 0)
      else if defenceApplies then
        ("cap354_s18_2_emergency_defence", false, 0, 0, 0)
      else
        ("cap354_statutory_penalty_ceiling",
          true,
          if isSub then off.subsequentFineCents else off.firstFineCents,
          off.dailyContinuingCents,
          if isSub then off.subsequentImprisonmentMonths else off.firstImprisonmentMonths)
    let totalCont := dailyFine * contDays
    { regimeApplied := regime
      statutoryCitation := off.citation
      statutoryOffenceInForce := true
      offenceTriggered := triggered
      baseMaxFineCents := baseFine
      dailyContinuingFineCents := dailyFine
      totalContinuingFineCents := totalCont
      totalMaxFineCents := baseFine + totalCont
      maxImprisonmentMonths := prisonM
      s16bAreaThresholdSqm := if isS16b then some cap354S16bAreaThresholdSqm else none
      s16bAreaThresholdExceeded := areaExceededOpt
      s18EmergencyDefenceApplies := defenceApplies }

/-! ## Mode 3: Cap. 311 Air Pollution Control Ordinance -/

inductive AirOffence where
  | s10AbatementNoticeCeaseOperation
  | s10AbatementNoticeOther
  | s12BestPracticableMeans
  | s13UnlicensedSpecifiedProcess
  | s30ChimneyPlantNotice
  | s30aLicenceConditionBreach
  | s30bPowerPlantExcessEmission
  deriving Repr, DecidableEq

def AirOffence.toSlug : AirOffence → String
  | .s10AbatementNoticeCeaseOperation => "s10_abatement_notice_cease_operation"
  | .s10AbatementNoticeOther => "s10_abatement_notice_other"
  | .s12BestPracticableMeans => "s12_best_practicable_means"
  | .s13UnlicensedSpecifiedProcess => "s13_unlicensed_specified_process"
  | .s30ChimneyPlantNotice => "s30_chimney_plant_notice"
  | .s30aLicenceConditionBreach => "s30a_licence_condition_breach"
  | .s30bPowerPlantExcessEmission => "s30b_power_plant_excess_emission"

def parseAirOffence (s : String) : Option AirOffence :=
  match s with
  | "s10_abatement_notice_cease_operation" => some .s10AbatementNoticeCeaseOperation
  | "s10_abatement_notice_other" => some .s10AbatementNoticeOther
  | "s12_best_practicable_means" => some .s12BestPracticableMeans
  | "s13_unlicensed_specified_process" => some .s13UnlicensedSpecifiedProcess
  | "s30_chimney_plant_notice" => some .s30ChimneyPlantNotice
  | "s30a_licence_condition_breach" => some .s30aLicenceConditionBreach
  | "s30b_power_plant_excess_emission" => some .s30bPowerPlantExcessEmission
  | _ => none

def AirOffence.isS10 : AirOffence → Bool
  | .s10AbatementNoticeCeaseOperation => true
  | .s10AbatementNoticeOther => true
  | _ => false

def AirOffence.firstFineCents : AirOffence → Nat
  | .s10AbatementNoticeCeaseOperation => 50000000
  | .s10AbatementNoticeOther => 10000000
  | .s12BestPracticableMeans => 20000000
  | .s13UnlicensedSpecifiedProcess => 20000000
  | .s30ChimneyPlantNotice => 10000000
  | .s30aLicenceConditionBreach => 10000000
  | .s30bPowerPlantExcessEmission => 0

def AirOffence.subsequentFineCents : AirOffence → Nat
  | .s10AbatementNoticeCeaseOperation => 50000000
  | .s10AbatementNoticeOther => 20000000
  | .s12BestPracticableMeans => 20000000
  | .s13UnlicensedSpecifiedProcess => 20000000
  | .s30ChimneyPlantNotice => 20000000
  | .s30aLicenceConditionBreach => 20000000
  | .s30bPowerPlantExcessEmission => 0

def AirOffence.firstImprisonmentMonths : AirOffence → Nat
  | .s10AbatementNoticeCeaseOperation => 12
  | .s12BestPracticableMeans => 6
  | .s13UnlicensedSpecifiedProcess => 6
  | _ => 0

def AirOffence.subsequentImprisonmentMonths : AirOffence → Nat
  | .s10AbatementNoticeCeaseOperation => 12
  | _ => 6

def AirOffence.dailyContinuingCents : AirOffence → Nat
  | .s10AbatementNoticeCeaseOperation => 10000000
  | .s30bPowerPlantExcessEmission => 0
  | _ => 2000000

def AirOffence.citation : AirOffence → String
  | .s10AbatementNoticeCeaseOperation => "Cap. 311 s. 10(5) & s. 10(7)(a)"
  | .s10AbatementNoticeOther => "Cap. 311 s. 10(5) & s. 10(7)(b)"
  | .s12BestPracticableMeans => "Cap. 311 s. 12(1)-(2)"
  | .s13UnlicensedSpecifiedProcess => "Cap. 311 s. 13(1)-(2) & Sch. 1"
  | .s30ChimneyPlantNotice => "Cap. 311 s. 30(1)-(2)"
  | .s30aLicenceConditionBreach => "Cap. 311 s. 30A"
  | .s30bPowerPlantExcessEmission => "Cap. 311 s. 30B(1) & (3) (Ord. No. 31 of 2008; excluded from SOC operating cost)"

def s10VerbalConfirmOverdue (days : Nat) : Bool :=
  decide (days > cap311S10VerbalConfirmDays)

structure Cap311Verdict where
  regimeApplied : String
  statutoryCitation : String
  baseMaxFineCents : Nat
  dailyContinuingFineCents : Nat
  totalContinuingFineCents : Nat
  totalMaxFineCents : Nat
  maxImprisonmentMonths : Nat
  perTonneFineCents : Option Nat
  s10ConfirmLimitDays : Option Nat
  s10VerbalOverdue : Option Bool
  deriving Repr, DecidableEq

def evalCap311
    (off : AirOffence)
    (isSub : Bool)
    (contDays : Nat)
    (excessTonnes : Nat)
    (verbalDays : Option Nat) : Cap311Verdict :=
  match off with
  | .s30bPowerPlantExcessEmission =>
    let rate := if isSub then cap311S30bSubsequentPerTonneCents else cap311S30bFirstPerTonneCents
    let base := rate * excessTonnes
    { regimeApplied := "cap311_s30b_excess_emission_per_tonne"
      statutoryCitation := off.citation
      baseMaxFineCents := base
      dailyContinuingFineCents := 0
      totalContinuingFineCents := 0
      totalMaxFineCents := base
      maxImprisonmentMonths := if isSub then 6 else 0
      perTonneFineCents := some rate
      s10ConfirmLimitDays := none
      s10VerbalOverdue := none }
  | _ =>
    let base := if isSub then off.subsequentFineCents else off.firstFineCents
    let daily := off.dailyContinuingCents
    let totalCont := daily * contDays
    let prison := if isSub then off.subsequentImprisonmentMonths else off.firstImprisonmentMonths
    let regime :=
      match off with
      | .s10AbatementNoticeCeaseOperation => "cap311_s10_7_a_cease_operation"
      | _ => "cap311_statutory_penalty_ceiling"
    { regimeApplied := regime
      statutoryCitation := off.citation
      baseMaxFineCents := base
      dailyContinuingFineCents := daily
      totalContinuingFineCents := totalCont
      totalMaxFineCents := base + totalCont
      maxImprisonmentMonths := prison
      perTonneFineCents := none
      s10ConfirmLimitDays := if off.isS10 then some cap311S10VerbalConfirmDays else none
      s10VerbalOverdue := if off.isS10 then verbalDays.map s10VerbalConfirmOverdue else none }

/-! ## Mode 4: Cap. 400 Noise Control Ordinance -/

inductive NoiseOffence where
  | s6_1PmeConstruction
  | s6_2PcwDesignatedArea
  | s6_3_4PercussivePiling
  | s13NoiseAbatementNotice
  | s4DomesticNightHoliday
  | s5DomesticAnyTime
  deriving Repr, DecidableEq

def NoiseOffence.toSlug : NoiseOffence → String
  | .s6_1PmeConstruction => "s6_1_pme_construction"
  | .s6_2PcwDesignatedArea => "s6_2_pcw_designated_area"
  | .s6_3_4PercussivePiling => "s6_3_4_percussive_piling"
  | .s13NoiseAbatementNotice => "s13_noise_abatement_notice"
  | .s4DomesticNightHoliday => "s4_domestic_night_holiday"
  | .s5DomesticAnyTime => "s5_domestic_any_time"

def parseNoiseOffence (s : String) : Option NoiseOffence :=
  match s with
  | "s6_1_pme_construction" => some .s6_1PmeConstruction
  | "s6_2_pcw_designated_area" => some .s6_2PcwDesignatedArea
  | "s6_3_4_percussive_piling" => some .s6_3_4PercussivePiling
  | "s13_noise_abatement_notice" => some .s13NoiseAbatementNotice
  | "s4_domestic_night_holiday" => some .s4DomesticNightHoliday
  | "s5_domestic_any_time" => some .s5DomesticAnyTime
  | _ => none

def NoiseOffence.isTimeGated : NoiseOffence → Bool
  | .s6_1PmeConstruction => true
  | .s6_2PcwDesignatedArea => true
  | .s6_3_4PercussivePiling => true
  | .s4DomesticNightHoliday => true
  | _ => false

def NoiseOffence.isCnpOffence : NoiseOffence → Bool
  | .s6_1PmeConstruction => true
  | .s6_2PcwDesignatedArea => true
  | .s6_3_4PercussivePiling => true
  | _ => false

def NoiseOffence.isDiyExemptOffence : NoiseOffence → Bool
  | .s6_1PmeConstruction => true
  | .s6_2PcwDesignatedArea => true
  | _ => false

def NoiseOffence.isFlatLevel3 : NoiseOffence → Bool
  | .s4DomesticNightHoliday => true
  | .s5DomesticAnyTime => true
  | _ => false

def NoiseOffence.citation : NoiseOffence → String
  | .s6_1PmeConstruction => "Cap. 400 s. 6(1), (5)-(6); Cap. 1 s. 3 & Cap. 149 general holidays"
  | .s6_2PcwDesignatedArea => "Cap. 400 s. 6(2), (5)-(6); Cap. 1 s. 3 & Cap. 149 general holidays"
  | .s6_3_4PercussivePiling => "Cap. 400 s. 6(3)-(5); Cap. 1 s. 3 & Cap. 149 general holidays"
  | .s13NoiseAbatementNotice => "Cap. 400 s. 13(5)-(7)"
  | .s4DomesticNightHoliday => "Cap. 400 s. 4(1)-(3); Cap. 1 s. 3 & Cap. 149 general holidays"
  | .s5DomesticAnyTime => "Cap. 400 s. 5(1)-(5)"

def isCap400GeneralHoliday (d : YMD) (holidays : List YMD) : Bool :=
  isSundayDay (toDayNum d) || holidays.contains d

def isCap400S6Restricted (d : YMD) (minuteOfDay : Nat) (holidays : List YMD) : Bool :=
  isCap400GeneralHoliday d holidays || decide (minuteOfDay < cap400S6EndMinute) || decide (minuteOfDay ≥ cap400S6StartMinute)

def isCap400S4Restricted (d : YMD) (minuteOfDay : Nat) (holidays : List YMD) : Bool :=
  isCap400GeneralHoliday d holidays || decide (minuteOfDay < cap400S4EndMinute) || decide (minuteOfDay ≥ cap400S4StartMinute)

structure Cap400Verdict where
  regimeApplied : String
  statutoryCitation : String
  offenceTriggered : Bool
  baseMaxFineCents : Nat
  dailyContinuingFineCents : Nat
  totalContinuingFineCents : Nat
  totalMaxFineCents : Nat
  maxImprisonmentMonths : Nat
  isSunday : Option Bool
  isGazettedGeneralHoliday : Option Bool
  isGeneralHoliday : Option Bool
  inRestrictedHours : Option Bool
  cnpRequired : Option Bool
  cnpCanAuthorize : Option Bool
  s66DomesticDiyExempt : Option Bool
  s135MinLeadDays : Option Nat
  s135NoticeLeadTimeValid : Option Bool
  deriving Repr, DecidableEq

def evalCap400
    (off : NoiseOffence)
    (d : YMD)
    (minuteOfDay : Nat)
    (holidays : List YMD)
    (hasValidCnp : Bool)
    (inDesignatedArea : Bool)
    (diyExempt : Bool)
    (isSub : Bool)
    (contDays : Nat)
    (leadDays : Option Nat) : Cap400Verdict :=
  let isSun := isSundayDay (toDayNum d)
  let isGaz := holidays.contains d
  let isGen := isSun || isGaz
  match off with
  | .s6_1PmeConstruction =>
    let inRes := isCap400S6Restricted d minuteOfDay holidays
    let (regime, cnpReq, triggered) :=
      if diyExempt then ("cap400_s6_6_domestic_diy_exempt", false, false)
      else if !inRes then ("cap400_s6_1_unrestricted_daytime", false, false)
      else if hasValidCnp then ("cap400_s6_1_permitted_under_cnp", true, false)
      else ("cap400_s6_1_restricted_hours_offence", true, true)
    let base := if triggered then (if isSub then cap400S6S13SubsequentCents else cap400S6S13FirstCents) else 0
    let daily := if triggered then cap400S6S13DailyCents else 0
    let totalCont := daily * contDays
    { regimeApplied := regime
      statutoryCitation := off.citation
      offenceTriggered := triggered
      baseMaxFineCents := base
      dailyContinuingFineCents := daily
      totalContinuingFineCents := totalCont
      totalMaxFineCents := base + totalCont
      maxImprisonmentMonths := 0
      isSunday := some isSun
      isGazettedGeneralHoliday := some isGaz
      isGeneralHoliday := some isGen
      inRestrictedHours := some inRes
      cnpRequired := some cnpReq
      cnpCanAuthorize := some true
      s66DomesticDiyExempt := some diyExempt
      s135MinLeadDays := none
      s135NoticeLeadTimeValid := none }
  | .s6_2PcwDesignatedArea =>
    let inRes := isCap400S6Restricted d minuteOfDay holidays
    let (regime, cnpReq, triggered) :=
      if !inDesignatedArea then ("cap400_s6_2_outside_designated_area", false, false)
      else if diyExempt then ("cap400_s6_6_domestic_diy_exempt", false, false)
      else if !inRes then ("cap400_s6_2_unrestricted_daytime", false, false)
      else if hasValidCnp then ("cap400_s6_2_permitted_under_cnp", true, false)
      else ("cap400_s6_2_restricted_hours_offence", true, true)
    let base := if triggered then (if isSub then cap400S6S13SubsequentCents else cap400S6S13FirstCents) else 0
    let daily := if triggered then cap400S6S13DailyCents else 0
    let totalCont := daily * contDays
    { regimeApplied := regime
      statutoryCitation := off.citation
      offenceTriggered := triggered
      baseMaxFineCents := base
      dailyContinuingFineCents := daily
      totalContinuingFineCents := totalCont
      totalMaxFineCents := base + totalCont
      maxImprisonmentMonths := 0
      isSunday := some isSun
      isGazettedGeneralHoliday := some isGaz
      isGeneralHoliday := some isGen
      inRestrictedHours := some inRes
      cnpRequired := some cnpReq
      cnpCanAuthorize := some true
      s66DomesticDiyExempt := some diyExempt
      s135MinLeadDays := none
      s135NoticeLeadTimeValid := none }
  | .s6_3_4PercussivePiling =>
    let inRes := isCap400S6Restricted d minuteOfDay holidays
    let (regime, cnpReq, cnpAuth, triggered) :=
      if inRes then ("cap400_s6_4_percussive_piling_absolute_ban", false, false, true)
      else if hasValidCnp then ("cap400_s6_3_percussive_piling_permitted_under_cnp", true, true, false)
      else ("cap400_s6_3_percussive_piling_no_cnp", true, true, true)
    let base := if triggered then (if isSub then cap400S6S13SubsequentCents else cap400S6S13FirstCents) else 0
    let daily := if triggered then cap400S6S13DailyCents else 0
    let totalCont := daily * contDays
    { regimeApplied := regime
      statutoryCitation := off.citation
      offenceTriggered := triggered
      baseMaxFineCents := base
      dailyContinuingFineCents := daily
      totalContinuingFineCents := totalCont
      totalMaxFineCents := base + totalCont
      maxImprisonmentMonths := 0
      isSunday := some isSun
      isGazettedGeneralHoliday := some isGaz
      isGeneralHoliday := some isGen
      inRestrictedHours := some inRes
      cnpRequired := some cnpReq
      cnpCanAuthorize := some cnpAuth
      s66DomesticDiyExempt := none
      s135MinLeadDays := none
      s135NoticeLeadTimeValid := none }
  | .s13NoiseAbatementNotice =>
    let (leadValidOpt, triggered) :=
      match leadDays with
      | some ld =>
        let ok := decide (ld ≥ cap400S13MinLeadDays)
        (some ok, ok)
      | none => (none, true)
    let regime := if triggered then "cap400_s13_6_7_nan_non_compliance" else "cap400_s13_5_notice_lead_time_invalid"
    let base := if triggered then (if isSub then cap400S6S13SubsequentCents else cap400S6S13FirstCents) else 0
    let daily := if triggered then cap400S6S13DailyCents else 0
    let totalCont := daily * contDays
    { regimeApplied := regime
      statutoryCitation := off.citation
      offenceTriggered := triggered
      baseMaxFineCents := base
      dailyContinuingFineCents := daily
      totalContinuingFineCents := totalCont
      totalMaxFineCents := base + totalCont
      maxImprisonmentMonths := 0
      isSunday := none
      isGazettedGeneralHoliday := none
      isGeneralHoliday := none
      inRestrictedHours := none
      cnpRequired := none
      cnpCanAuthorize := none
      s66DomesticDiyExempt := none
      s135MinLeadDays := some cap400S13MinLeadDays
      s135NoticeLeadTimeValid := leadValidOpt }
  | .s4DomesticNightHoliday =>
    let inRes := isCap400S4Restricted d minuteOfDay holidays
    let regime := if inRes then "cap400_s4_restricted_domestic_noise" else "cap400_s4_outside_restricted_hours"
    let base := if inRes then cap400Level3Cents else 0
    { regimeApplied := regime
      statutoryCitation := off.citation
      offenceTriggered := inRes
      baseMaxFineCents := base
      dailyContinuingFineCents := 0
      totalContinuingFineCents := 0
      totalMaxFineCents := base
      maxImprisonmentMonths := 0
      isSunday := some isSun
      isGazettedGeneralHoliday := some isGaz
      isGeneralHoliday := some isGen
      inRestrictedHours := some inRes
      cnpRequired := none
      cnpCanAuthorize := none
      s66DomesticDiyExempt := none
      s135MinLeadDays := none
      s135NoticeLeadTimeValid := none }
  | .s5DomesticAnyTime =>
    { regimeApplied := "cap400_s5_domestic_noise_any_time"
      statutoryCitation := off.citation
      offenceTriggered := true
      baseMaxFineCents := cap400Level3Cents
      dailyContinuingFineCents := 0
      totalContinuingFineCents := 0
      totalMaxFineCents := cap400Level3Cents
      maxImprisonmentMonths := 0
      isSunday := none
      isGazettedGeneralHoliday := none
      isGeneralHoliday := none
      inRestrictedHours := some true
      cnpRequired := none
      cnpCanAuthorize := none
      s66DomesticDiyExempt := none
      s135MinLeadDays := none
      s135NoticeLeadTimeValid := none }

/-! ## Universal Kernel-Checked Statutory Invariants -/

theorem cap603_pre_commencement_zero_penalties
    (d : YMD) (off : PlasticsOffence) (stage : PlasticsStage) (med : Bool)
    (hPre : d.toKey < cap603Commencement.toKey) :
    let v := evalCap603 d off stage med
    v.statutoryOffenceInForce = false ∧
      v.offenceTriggered = false ∧
      v.baseMaxFineCents = 0 ∧
      v.totalFixedPenaltyPayableCents = 0 ∧
      v.epdAdaptationPeriodActive = false := by
  simp [evalCap603, hPre]

theorem cap603_adaptation_window_still_statutorily_in_force
    (d : YMD) (off : PlasticsOffence) (stage : PlasticsStage) (med : Bool)
    (hLo : cap603Commencement.toKey ≤ d.toKey)
    (hHi : d.toKey ≤ cap603AdaptationEnd.toKey) :
    let v := evalCap603 d off stage med
    v.statutoryOffenceInForce = true ∧ v.epdAdaptationPeriodActive = true := by
  have hNotLt : ¬ d.toKey < cap603Commencement.toKey := by omega
  have hAdapt : decide (cap603Commencement.toKey ≤ d.toKey ∧ d.toKey ≤ cap603AdaptationEnd.toKey) = true :=
    decide_eq_true ⟨hLo, hHi⟩
  unfold evalCap603
  simp only [hNotLt, ↓reduceIte, hAdapt]
  cases med <;> cases off <;> cases stage <;> simp [PlasticsOffence.medicalExceptionAvailable, PlasticsOffence.isFpnEligible]

theorem cap603_non_fpn_offences_never_fpn_eligible
    (d : YMD) (off : PlasticsOffence) (stage : PlasticsStage) (med : Bool)
    (hNonFpn : off = .s67ProhibitedManufacture ∨ off = .s77OxoDegradableSupplyDisplay) :
    let v := evalCap603 d off stage med
    v.fixedPenaltyEligible = false ∧
      v.totalFixedPenaltyPayableCents = 0 ∧
      (cap603Commencement.toKey ≤ d.toKey → v.baseMaxFineCents = cap603CourtMaxFineCents) := by
  rcases hNonFpn with rfl | rfl <;> (
    by_cases hPre : d.toKey < cap603Commencement.toKey
    · simp [evalCap603, hPre]
      intro hGe
      omega
    · simp only [evalCap603, hPre, ↓reduceIte, PlasticsOffence.medicalExceptionAvailable,
        PlasticsOffence.isFpnEligible, Bool.and_false, Bool.not_false, Bool.true_and]
      cases stage <;> simp
  )

theorem cap603_recovery_order_exact_430k_cents
    (d : YMD) (off : PlasticsOffence)
    (hGe : cap603Commencement.toKey ≤ d.toKey)
    (hFpn : off.isFpnEligible = true) :
    let v := evalCap603 d off .magistrateRecoveryOrder false
    v.stageAvailable = true ∧
      v.totalFixedPenaltyPayableCents = 430000 ∧
      v.paymentWindowDays = some 14 ∧
      v.recoveryOrderReviewDays = some 14 := by
  have hNotLt : ¬ d.toKey < cap603Commencement.toKey := by omega
  simp [evalCap603, hNotLt, hFpn, cap603FixedPenaltyCents, cap603RecoveryAddCents, cap603RecoveryCostsCents]

theorem cap603_medical_exception_only_for_s73_and_s77_1
    (d : YMD) (off : PlasticsOffence) (stage : PlasticsStage)
    (hGe : cap603Commencement.toKey ≤ d.toKey) :
    (off.medicalExceptionAvailable = true ↔
      (off = .s73TablewareSupplyDisplay ∨ off = .s77OtherPlasticSupplyDisplay)) ∧
    (off.medicalExceptionAvailable = true →
      (evalCap603 d off stage true).offenceTriggered = false ∧
      (evalCap603 d off stage true).baseMaxFineCents = 0 ∧
      (evalCap603 d off stage true).totalFixedPenaltyPayableCents = 0) := by
  have hNotLt : ¬ d.toKey < cap603Commencement.toKey := by omega
  constructor
  · cases off <;> simp [PlasticsOffence.medicalExceptionAvailable]
  · intro hMed
    simp [evalCap603, hNotLt, hMed]

theorem cap354_s16b_pre_commencement_zero_penalty
    (d : YMD) (isSub : Bool) (days : Nat) (area : Option Nat) (emg : Bool)
    (hPre : d.toKey < cap354S16bCommencement.toKey) :
    let v := evalCap354 d .s16bPrivateLotConstructionWaste isSub days area emg
    v.statutoryOffenceInForce = false ∧ v.offenceTriggered = false ∧ v.totalMaxFineCents = 0 := by
  simp [evalCap354, hPre]

theorem cap354_s16b_exempt_at_or_below_20sqm
    (d : YMD) (isSub : Bool) (days area : Nat) (emg : Bool)
    (hGe : cap354S16bCommencement.toKey ≤ d.toKey)
    (hLe : area ≤ 20) :
    let v := evalCap354 d .s16bPrivateLotConstructionWaste isSub days (some area) emg
    v.statutoryOffenceInForce = true ∧
      v.offenceTriggered = false ∧
      v.s16bAreaThresholdExceeded = some false ∧
      v.totalMaxFineCents = 0 := by
  have hNotLt : ¬ d.toKey < cap354S16bCommencement.toKey := by omega
  have hNotGt : decide (area > cap354S16bAreaThresholdSqm) = false := by
    unfold cap354S16bAreaThresholdSqm
    exact decide_eq_false (by omega)
  simp [evalCap354, hNotLt, hNotGt]

theorem cap354_subsequent_fine_monotone
    (d : YMD) (off : WasteOffence) (days : Nat) (area : Option Nat) (emg : Bool) :
    (evalCap354 d off false days area emg).totalMaxFineCents ≤
      (evalCap354 d off true days area emg).totalMaxFineCents ∧
    (evalCap354 d off true days area emg).totalMaxFineCents =
      (evalCap354 d off true days area emg).baseMaxFineCents +
        (evalCap354 d off true days area emg).dailyContinuingFineCents * days := by
  cases off with
  | s16bPrivateLotConstructionWaste =>
    by_cases hPre : d.toKey < cap354S16bCommencement.toKey
    · simp [evalCap354, hPre]
    · cases area with
      | none =>
        cases emg <;> simp [evalCap354, hPre, WasteOffence.firstFineCents, WasteOffence.subsequentFineCents,
          WasteOffence.dailyContinuingCents, WasteOffence.s18DefenceAvailable] <;> omega
      | some a =>
        by_cases hGt : a > cap354S16bAreaThresholdSqm
        · cases emg <;> simp [evalCap354, hPre, hGt, WasteOffence.firstFineCents, WasteOffence.subsequentFineCents,
            WasteOffence.dailyContinuingCents, WasteOffence.s18DefenceAvailable] <;> omega
        · cases emg <;> simp [evalCap354, hPre, hGt, WasteOffence.s18DefenceAvailable]
  | _ =>
    cases emg <;> simp [evalCap354, WasteOffence.firstFineCents, WasteOffence.subsequentFineCents,
      WasteOffence.dailyContinuingCents, WasteOffence.s18DefenceAvailable] <;> omega

theorem cap354_s18_2_defence_inapplicable_to_s20e
    (d : YMD) (isSub : Bool) (days : Nat) :
    let v := evalCap354 d .s20eUnpermittedImportExport isSub days none true
    v.s18EmergencyDefenceApplies = false ∧
      v.offenceTriggered = true ∧
      v.baseMaxFineCents = (if isSub then 50000000 else 20000000) := by
  cases isSub <;> simp [evalCap354, WasteOffence.s18DefenceAvailable, WasteOffence.firstFineCents, WasteOffence.subsequentFineCents]

theorem cap354_s20e_subsequent_24m_and_zero_daily
    (d : YMD) (days : Nat) (emg : Bool) :
    let v := evalCap354 d .s20eUnpermittedImportExport true days none emg
    v.totalMaxFineCents = 50000000 ∧
      v.dailyContinuingFineCents = 0 ∧
      v.maxImprisonmentMonths = 24 := by
  cases emg <;> simp [evalCap354, WasteOffence.s18DefenceAvailable, WasteOffence.subsequentFineCents,
    WasteOffence.dailyContinuingCents, WasteOffence.subsequentImprisonmentMonths]

theorem cap311_s10_cease_strictly_dominates_other
    (isSub : Bool) (days : Nat) (vdays : Option Nat) :
    (evalCap311 .s10AbatementNoticeOther isSub days 0 vdays).totalMaxFineCents <
      (evalCap311 .s10AbatementNoticeCeaseOperation isSub days 0 vdays).totalMaxFineCents ∧
    (evalCap311 .s10AbatementNoticeOther isSub days 0 vdays).maxImprisonmentMonths <
      (evalCap311 .s10AbatementNoticeCeaseOperation isSub days 0 vdays).maxImprisonmentMonths := by
  cases isSub <;> simp [evalCap311, AirOffence.firstFineCents, AirOffence.subsequentFineCents,
    AirOffence.dailyContinuingCents, AirOffence.firstImprisonmentMonths, AirOffence.subsequentImprisonmentMonths] <;> omega

theorem cap311_continuing_fine_linear_and_monotone
    (off : AirOffence) (isSub : Bool) (d1 d2 : Nat) (vdays : Option Nat)
    (hNon30b : off ≠ .s30bPowerPlantExcessEmission)
    (hLe : d1 ≤ d2) :
    (evalCap311 off isSub d1 0 vdays).totalMaxFineCents ≤
      (evalCap311 off isSub d2 0 vdays).totalMaxFineCents ∧
    (evalCap311 off isSub d1 0 vdays).totalMaxFineCents =
      (evalCap311 off isSub d1 0 vdays).baseMaxFineCents +
        (evalCap311 off isSub d1 0 vdays).dailyContinuingFineCents * d1 := by
  cases off with
  | s30bPowerPlantExcessEmission => exact absurd rfl hNon30b
  | _ =>
    cases isSub <;> simp [evalCap311, AirOffence.firstFineCents, AirOffence.subsequentFineCents,
      AirOffence.dailyContinuingCents] <;> omega

theorem cap311_s30b_subsequent_doubles_rate_per_tonne
    (tonnes : Nat) :
    (evalCap311 .s30bPowerPlantExcessEmission true 0 tonnes none).totalMaxFineCents =
      2 * (evalCap311 .s30bPowerPlantExcessEmission false 0 tonnes none).totalMaxFineCents ∧
    (evalCap311 .s30bPowerPlantExcessEmission true 0 tonnes none).maxImprisonmentMonths = 6 ∧
    (evalCap311 .s30bPowerPlantExcessEmission false 0 tonnes none).maxImprisonmentMonths = 0 := by
  simp [evalCap311, cap311S30bFirstPerTonneCents, cap311S30bSubsequentPerTonneCents]
  omega

theorem cap311_s10_5_verbal_confirm_cutoff_7d (days : Nat) :
    s10VerbalConfirmOverdue days = true ↔ days > 7 := by
  unfold s10VerbalConfirmOverdue cap311S10VerbalConfirmDays
  simp

theorem cap400_s6_sunday_always_restricted
    (d : YMD) (m : Nat) (hols : List YMD)
    (hSun : isSundayDay (toDayNum d) = true) :
    isCap400S6Restricted d m hols = true := by
  simp [isCap400S6Restricted, isCap400GeneralHoliday, hSun]

theorem cap400_s6_gazetted_holiday_always_restricted
    (d : YMD) (m : Nat) (hols : List YMD)
    (hHol : hols.contains d = true) :
    isCap400S6Restricted d m hols = true := by
  unfold isCap400S6Restricted isCap400GeneralHoliday
  rw [hHol]
  simp

theorem cap400_s6_daytime_non_holiday_unrestricted
    (d : YMD) (m : Nat) (hols : List YMD)
    (hNotSun : isSundayDay (toDayNum d) = false)
    (hNotHol : hols.contains d = false)
    (hLo : 420 ≤ m)
    (hHi : m < 1140) :
    isCap400S6Restricted d m hols = false := by
  unfold isCap400S6Restricted isCap400GeneralHoliday cap400S6EndMinute cap400S6StartMinute
  have h1 : decide (m < 420) = false := decide_eq_false (by omega)
  have h2 : decide (m ≥ 1140) = false := decide_eq_false (by omega)
  rw [hNotSun, hNotHol, h1, h2]
  rfl

theorem cap400_s6_4_percussive_piling_restricted_ignores_cnp
    (d : YMD) (m : Nat) (hols : List YMD) (hasCnp isSub : Bool) (days : Nat)
    (hRes : isCap400S6Restricted d m hols = true) :
    let v := evalCap400 .s6_3_4PercussivePiling d m hols hasCnp true false isSub days none
    v.offenceTriggered = true ∧
      v.cnpCanAuthorize = some false ∧
      v.baseMaxFineCents = (if isSub then cap400S6S13SubsequentCents else cap400S6S13FirstCents) := by
  cases isSub <;> simp [evalCap400, hRes]

theorem cap400_s6_6_domestic_diy_exempts_pme_and_pcw
    (d : YMD) (m : Nat) (hols : List YMD) (hasCnp inDesig isSub : Bool) (days : Nat) :
    (evalCap400 .s6_1PmeConstruction d m hols hasCnp true true isSub days none).offenceTriggered = false ∧
    (evalCap400 .s6_1PmeConstruction d m hols hasCnp true true isSub days none).totalMaxFineCents = 0 ∧
    (evalCap400 .s6_2PcwDesignatedArea d m hols hasCnp inDesig true isSub days none).offenceTriggered = false ∧
    (evalCap400 .s6_2PcwDesignatedArea d m hols hasCnp inDesig true isSub days none).totalMaxFineCents = 0 := by
  cases inDesig <;> simp [evalCap400]

theorem cap400_zero_imprisonment_across_all_offences
    (off : NoiseOffence) (d : YMD) (m : Nat) (hols : List YMD)
    (hasCnp inDesig diy isSub : Bool) (days : Nat) (lead : Option Nat) :
    (evalCap400 off d m hols hasCnp inDesig diy isSub days lead).maxImprisonmentMonths = 0 := by
  cases off <;> rfl

theorem cap400_s13_5_lead_days_gate
    (d : YMD) (isSub : Bool) (days lead : Nat)
    (hShort : lead < 21) :
    let v := evalCap400 .s13NoiseAbatementNotice d 0 [] false true false isSub days (some lead)
    v.offenceTriggered = false ∧
      v.s135NoticeLeadTimeValid = some false ∧
      v.totalMaxFineCents = 0 := by
  have hFalse : decide (lead ≥ cap400S13MinLeadDays) = false := by
    unfold cap400S13MinLeadDays
    exact decide_eq_false (by omega)
  simp [evalCap400, hFalse]

/-! ## Strict Parsing & CLI -/

private def isAsciiDigit (c : Char) : Bool :=
  c.val.toNat ≥ 48 && c.val.toNat ≤ 57

private def allDigits (s : String) : Bool :=
  !s.isEmpty && s.toList.all isAsciiDigit

private def parseIsoStrict (label : String) (s : String) : Except String YMD :=
  if s.length != 10 then
    .error s!"{label} must be a canonical ASCII YYYY-MM-DD string"
  else
    match s.splitOn "-" with
    | [yStr, mStr, dStr] =>
      if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
         allDigits yStr && allDigits mStr && allDigits dStr then
        match String.toNat? yStr, String.toNat? mStr, String.toNat? dStr with
        | some y, some m, some d =>
          if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ daysInMonth y m then
            .ok { year := y, month := m, day := d }
          else
            .error s!"{label} out of range or invalid calendar date: {s}"
        | _, _, _ => .error s!"{label} invalid date: {s}"
      else
        .error s!"{label} must be a canonical ASCII YYYY-MM-DD string"
    | _ => .error s!"{label} must be a canonical ASCII YYYY-MM-DD string"

private def parseNatBounded (label : String) (raw : String) (lo hi : Nat) : Except String Nat :=
  if raw.isEmpty || !(allDigits raw) then
    .error s!"Invalid integer for {label}: {raw}"
  else
    match String.toNat? raw with
    | some n =>
      if n ≥ lo && n ≤ hi then .ok n
      else .error s!"{label} must be between {lo} and {hi}"
    | none => .error s!"Invalid integer for {label}: {raw}"

private def parseOptBool (label : String) (raw : String) (defaultVal : Bool) : Except String Bool :=
  if raw.isEmpty then .ok defaultVal
  else if raw == "true" then .ok true
  else if raw == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {raw}"

private def requireEmpty (label : String) (raw : String) : Except String Unit :=
  if raw.isEmpty then .ok ()
  else .error s!"Field {label} is not allowed for this mode/offence"

private def parseDateList (label : String) (raw : String) (maxItems : Nat) : Except String (List YMD) :=
  if raw.isEmpty || raw == "[]" then .ok []
  else
    let parts := raw.splitOn ","
    if parts.length > maxItems then
      .error s!"{label} exceeds maximum length of {maxItems}"
    else
      parts.foldrM
        (fun item acc => do
          let d ← parseIsoStrict label item
          pure (d :: acc))
        []

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def buildFullReceipt
    (mode : String)
    (ordinanceCap : String)
    (regimeApplied : String)
    (statutoryCitation : String)
    (statutoryOffenceInForce : Bool)
    (offenceTriggered : Bool)
    (baseMaxFineCents : Nat)
    (dailyContinuingFineCents : Nat)
    (continuingDays : Nat)
    (totalContinuingFineCents : Nat)
    (totalMaxFineCents : Nat)
    (maxImprisonmentMonths : Nat)
    (isSubsequentConviction : Option Bool := none)
    (contraventionDate : Option String := none)
    (plasticsOffence : Option String := none)
    (enforcementStage : Option String := none)
    (stageAvailable : Option Bool := none)
    (fixedPenaltyEligible : Option Bool := none)
    (fixedPenaltyCents : Option Nat := none)
    (additionalPenaltyCents : Option Nat := none)
    (recoveryOrderCostsCents : Option Nat := none)
    (totalFixedPenaltyPayableCents : Option Nat := none)
    (paymentWindowDays : Option Nat := none)
    (demandNoticeServiceLimitMonths : Option Nat := none)
    (recoveryOrderReviewDays : Option Nat := none)
    (statutoryExceptionApplies : Option Bool := none)
    (epdAdaptationPeriodActive : Option Bool := none)
    (epdEnforcementPosture : Option String := none)
    (epdWarningRectificationWorkingDays : Option Nat := none)
    (epdPolicyNote : Option String := none)
    (offenceDate : Option String := none)
    (wasteOffence : Option String := none)
    (depositedAreaSqm : Option Nat := none)
    (s16bAreaThresholdSqm : Option Nat := none)
    (s16bAreaThresholdExceeded : Option Bool := none)
    (s182EmergencyDefenceApplies : Option Bool := none)
    (airOffence : Option String := none)
    (excessEmissionTonnes : Option Nat := none)
    (perTonneFineCents : Option Nat := none)
    (s105WrittenConfirmationLimitDays : Option Nat := none)
    (s105VerbalConfirmationOverdue : Option Bool := none)
    (noiseOffence : Option String := none)
    (activityDate : Option String := none)
    (localMinuteOfDay : Option Nat := none)
    (isSunday : Option Bool := none)
    (isGazettedGeneralHoliday : Option Bool := none)
    (isGeneralHoliday : Option Bool := none)
    (inRestrictedHours : Option Bool := none)
    (cnpRequired : Option Bool := none)
    (cnpCanAuthorize : Option Bool := none)
    (s66DomesticDiyExempt : Option Bool := none)
    (s135MinLeadDays : Option Nat := none)
    (s135NoticeLeadTimeValid : Option Bool := none)
    (theorems : List String) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr envRuleId),
    ("verification_tier", jStr envVerificationTier),
    ("mode", jStr mode),
    ("ordinance_cap", jStr ordinanceCap),
    ("regime_applied", jStr regimeApplied),
    ("statutory_citation", jStr statutoryCitation),
    ("statutory_offence_in_force", jBool statutoryOffenceInForce),
    ("offence_triggered", jBool offenceTriggered),
    ("base_max_fine_cents", jNat baseMaxFineCents),
    ("daily_continuing_fine_cents", jNat dailyContinuingFineCents),
    ("continuing_days", jNat continuingDays),
    ("total_continuing_fine_cents", jNat totalContinuingFineCents),
    ("total_max_fine_cents", jNat totalMaxFineCents),
    ("max_imprisonment_months", jNat maxImprisonmentMonths),
    ("is_subsequent_conviction", jOptBool isSubsequentConviction),
    ("contravention_date", jOptStr contraventionDate),
    ("plastics_offence", jOptStr plasticsOffence),
    ("enforcement_stage", jOptStr enforcementStage),
    ("stage_available", jOptBool stageAvailable),
    ("fixed_penalty_eligible", jOptBool fixedPenaltyEligible),
    ("fixed_penalty_cents", jOptNat fixedPenaltyCents),
    ("additional_penalty_cents", jOptNat additionalPenaltyCents),
    ("recovery_order_costs_cents", jOptNat recoveryOrderCostsCents),
    ("total_fixed_penalty_payable_cents", jOptNat totalFixedPenaltyPayableCents),
    ("payment_window_days", jOptNat paymentWindowDays),
    ("demand_notice_service_limit_months", jOptNat demandNoticeServiceLimitMonths),
    ("recovery_order_review_days", jOptNat recoveryOrderReviewDays),
    ("statutory_exception_applies", jOptBool statutoryExceptionApplies),
    ("epd_adaptation_period_active", jOptBool epdAdaptationPeriodActive),
    ("epd_enforcement_posture", jOptStr epdEnforcementPosture),
    ("epd_warning_rectification_working_days", jOptNat epdWarningRectificationWorkingDays),
    ("epd_policy_note", jOptStr epdPolicyNote),
    ("offence_date", jOptStr offenceDate),
    ("waste_offence", jOptStr wasteOffence),
    ("deposited_area_sqm", jOptNat depositedAreaSqm),
    ("s16b_area_threshold_sqm", jOptNat s16bAreaThresholdSqm),
    ("s16b_area_threshold_exceeded", jOptBool s16bAreaThresholdExceeded),
    ("s18_2_emergency_defence_applies", jOptBool s182EmergencyDefenceApplies),
    ("air_offence", jOptStr airOffence),
    ("excess_emission_tonnes", jOptNat excessEmissionTonnes),
    ("per_tonne_fine_cents", jOptNat perTonneFineCents),
    ("s10_5_written_confirmation_limit_days", jOptNat s105WrittenConfirmationLimitDays),
    ("s10_5_verbal_confirmation_overdue", jOptBool s105VerbalConfirmationOverdue),
    ("noise_offence", jOptStr noiseOffence),
    ("activity_date", jOptStr activityDate),
    ("local_minute_of_day", jOptNat localMinuteOfDay),
    ("is_sunday", jOptBool isSunday),
    ("is_gazetted_general_holiday", jOptBool isGazettedGeneralHoliday),
    ("is_general_holiday", jOptBool isGeneralHoliday),
    ("in_restricted_hours", jOptBool inRestrictedHours),
    ("cnp_required", jOptBool cnpRequired),
    ("cnp_can_authorize", jOptBool cnpCanAuthorize),
    ("s6_6_domestic_diy_exempt", jOptBool s66DomesticDiyExempt),
    ("s13_5_min_lead_days", jOptNat s135MinLeadDays),
    ("s13_5_notice_lead_time_valid", jOptBool s135NoticeLeadTimeValid),
    ("lean_theorems", jArr (theorems.map jStr))
  ]

def runEnvPenaltiesCli (args : List String) : IO UInt32 := do
  match args with
  | [modeStr, date1Str, offStr, stageStr, medStr, subStr, contStr, areaStr, emgStr,
     tonnesStr, verbalStr, minStr, cnpStr, desigStr, diyStr, leadStr, holsStr] =>
    let res : Except String String := do
      let mode ← match parseMode modeStr with
        | some m => .ok m
        | none => .error s!"Unknown mode: {modeStr}"
      match mode with
      | .cap603PlasticsBan =>
        requireEmpty "is_subsequent_conviction" subStr
        requireEmpty "continuing_days" contStr
        requireEmpty "deposited_area_sqm" areaStr
        requireEmpty "emergency_public_danger_notified" emgStr
        requireEmpty "excess_emission_tonnes" tonnesStr
        requireEmpty "verbal_notice_unconfirmed_days" verbalStr
        requireEmpty "local_minute_of_day" minStr
        requireEmpty "has_valid_cnp" cnpStr
        requireEmpty "in_designated_area" desigStr
        requireEmpty "domestic_diy_single_handheld_pme" diyStr
        requireEmpty "notice_lead_days" leadStr
        requireEmpty "holiday_dates" holsStr
        let d ← parseIsoStrict "contravention_date" date1Str
        let off ← match parsePlasticsOffence offStr with
          | some o => .ok o
          | none => .error s!"Invalid plastics_offence: {offStr}"
        let st ← if stageStr.isEmpty then .ok .penaltyNotice
          else match parsePlasticsStage stageStr with
            | some s => .ok s
            | none => .error s!"Invalid enforcement_stage: {stageStr}"
        let med ← parseOptBool "medical_or_disability_exception" medStr false
        let v := evalCap603 d off st med
        pure (buildFullReceipt
          (mode := mode.toSlug)
          (ordinanceCap := "Cap. 603")
          (regimeApplied := v.regimeApplied)
          (statutoryCitation := v.statutoryCitation)
          (statutoryOffenceInForce := v.statutoryOffenceInForce)
          (offenceTriggered := v.offenceTriggered)
          (baseMaxFineCents := v.baseMaxFineCents)
          (dailyContinuingFineCents := 0)
          (continuingDays := 0)
          (totalContinuingFineCents := 0)
          (totalMaxFineCents := v.baseMaxFineCents)
          (maxImprisonmentMonths := v.maxImprisonmentMonths)
          (contraventionDate := some d.toISO)
          (plasticsOffence := some off.toSlug)
          (enforcementStage := some st.toSlug)
          (stageAvailable := some v.stageAvailable)
          (fixedPenaltyEligible := some v.fixedPenaltyEligible)
          (fixedPenaltyCents := some v.fixedPenaltyCents)
          (additionalPenaltyCents := some v.additionalPenaltyCents)
          (recoveryOrderCostsCents := some v.recoveryOrderCostsCents)
          (totalFixedPenaltyPayableCents := some v.totalFixedPenaltyPayableCents)
          (paymentWindowDays := v.paymentWindowDays)
          (demandNoticeServiceLimitMonths := v.demandNoticeServiceLimitMonths)
          (recoveryOrderReviewDays := v.recoveryOrderReviewDays)
          (statutoryExceptionApplies := some v.statutoryExceptionApplies)
          (epdAdaptationPeriodActive := some v.epdAdaptationPeriodActive)
          (epdEnforcementPosture := some v.epdEnforcementPosture)
          (epdWarningRectificationWorkingDays := v.epdWarningRectificationWorkingDays)
          (epdPolicyNote := v.epdPolicyNote)
          (theorems := theoremsCap603))
      | .cap354WasteDisposal =>
        requireEmpty "enforcement_stage" stageStr
        requireEmpty "medical_or_disability_exception" medStr
        requireEmpty "excess_emission_tonnes" tonnesStr
        requireEmpty "verbal_notice_unconfirmed_days" verbalStr
        requireEmpty "local_minute_of_day" minStr
        requireEmpty "has_valid_cnp" cnpStr
        requireEmpty "in_designated_area" desigStr
        requireEmpty "domestic_diy_single_handheld_pme" diyStr
        requireEmpty "notice_lead_days" leadStr
        requireEmpty "holiday_dates" holsStr
        let d ← parseIsoStrict "offence_date" date1Str
        let off ← match parseWasteOffence offStr with
          | some o => .ok o
          | none => .error s!"Invalid waste_offence: {offStr}"
        let isSub ← parseOptBool "is_subsequent_conviction" subStr false
        let contDays ← if contStr.isEmpty then .ok 0
          else parseNatBounded "continuing_days" contStr 0 maxContinuingDaysBound
        let emg ← parseOptBool "emergency_public_danger_notified" emgStr false
        let areaOpt ← match off with
          | .s16bPrivateLotConstructionWaste =>
            if areaStr.isEmpty then .error "deposited_area_sqm is required for waste_offence='s16b_private_lot_construction_waste'"
            else do
              let a ← parseNatBounded "deposited_area_sqm" areaStr 0 maxAreaSqmBound
              pure (some a)
          | _ =>
            requireEmpty "deposited_area_sqm" areaStr
            pure none
        let v := evalCap354 d off isSub contDays areaOpt emg
        pure (buildFullReceipt
          (mode := mode.toSlug)
          (ordinanceCap := "Cap. 354")
          (regimeApplied := v.regimeApplied)
          (statutoryCitation := v.statutoryCitation)
          (statutoryOffenceInForce := v.statutoryOffenceInForce)
          (offenceTriggered := v.offenceTriggered)
          (baseMaxFineCents := v.baseMaxFineCents)
          (dailyContinuingFineCents := v.dailyContinuingFineCents)
          (continuingDays := contDays)
          (totalContinuingFineCents := v.totalContinuingFineCents)
          (totalMaxFineCents := v.totalMaxFineCents)
          (maxImprisonmentMonths := v.maxImprisonmentMonths)
          (isSubsequentConviction := some isSub)
          (offenceDate := some d.toISO)
          (wasteOffence := some off.toSlug)
          (depositedAreaSqm := areaOpt)
          (s16bAreaThresholdSqm := v.s16bAreaThresholdSqm)
          (s16bAreaThresholdExceeded := v.s16bAreaThresholdExceeded)
          (s182EmergencyDefenceApplies := some v.s18EmergencyDefenceApplies)
          (theorems := theoremsCap354))
      | .cap311AirPollution =>
        requireEmpty "date1" date1Str
        requireEmpty "enforcement_stage" stageStr
        requireEmpty "medical_or_disability_exception" medStr
        requireEmpty "deposited_area_sqm" areaStr
        requireEmpty "emergency_public_danger_notified" emgStr
        requireEmpty "local_minute_of_day" minStr
        requireEmpty "has_valid_cnp" cnpStr
        requireEmpty "in_designated_area" desigStr
        requireEmpty "domestic_diy_single_handheld_pme" diyStr
        requireEmpty "notice_lead_days" leadStr
        requireEmpty "holiday_dates" holsStr
        let off ← match parseAirOffence offStr with
          | some o => .ok o
          | none => .error s!"Invalid air_offence: {offStr}"
        let isSub ← parseOptBool "is_subsequent_conviction" subStr false
        let (contDays, tonnesOpt) ← match off with
          | .s30bPowerPlantExcessEmission =>
            requireEmpty "continuing_days" contStr
            if tonnesStr.isEmpty then .error "excess_emission_tonnes is required for air_offence='s30b_power_plant_excess_emission'"
            else do
              let t ← parseNatBounded "excess_emission_tonnes" tonnesStr 1 maxExcessTonnesBound
              pure (0, some t)
          | _ =>
            requireEmpty "excess_emission_tonnes" tonnesStr
            let c ← if contStr.isEmpty then .ok 0
              else parseNatBounded "continuing_days" contStr 0 maxContinuingDaysBound
            pure (c, none)
        let verbalOpt ← if verbalStr.isEmpty then .ok none
          else if off.isS10 then do
            let vd ← parseNatBounded "verbal_notice_unconfirmed_days" verbalStr 0 maxContinuingDaysBound
            pure (some vd)
          else .error "verbal_notice_unconfirmed_days is only allowed for Cap. 311 s. 10 abatement notices"
        let v := evalCap311 off isSub contDays (tonnesOpt.getD 0) verbalOpt
        pure (buildFullReceipt
          (mode := mode.toSlug)
          (ordinanceCap := "Cap. 311")
          (regimeApplied := v.regimeApplied)
          (statutoryCitation := v.statutoryCitation)
          (statutoryOffenceInForce := true)
          (offenceTriggered := true)
          (baseMaxFineCents := v.baseMaxFineCents)
          (dailyContinuingFineCents := v.dailyContinuingFineCents)
          (continuingDays := contDays)
          (totalContinuingFineCents := v.totalContinuingFineCents)
          (totalMaxFineCents := v.totalMaxFineCents)
          (maxImprisonmentMonths := v.maxImprisonmentMonths)
          (isSubsequentConviction := some isSub)
          (airOffence := some off.toSlug)
          (excessEmissionTonnes := tonnesOpt)
          (perTonneFineCents := v.perTonneFineCents)
          (s105WrittenConfirmationLimitDays := v.s10ConfirmLimitDays)
          (s105VerbalConfirmationOverdue := v.s10VerbalOverdue)
          (theorems := theoremsCap311))
      | .cap400NoiseControl =>
        requireEmpty "enforcement_stage" stageStr
        requireEmpty "medical_or_disability_exception" medStr
        requireEmpty "deposited_area_sqm" areaStr
        requireEmpty "emergency_public_danger_notified" emgStr
        requireEmpty "excess_emission_tonnes" tonnesStr
        requireEmpty "verbal_notice_unconfirmed_days" verbalStr
        let off ← match parseNoiseOffence offStr with
          | some o => .ok o
          | none => .error s!"Invalid noise_offence: {offStr}"
        let (actDateOpt, minOpt, hols) ← if off.isTimeGated then do
            let d ← parseIsoStrict "activity_date" date1Str
            let m ← parseNatBounded "local_minute_of_day" minStr 0 1439
            let hs ← parseDateList "holiday_dates" holsStr maxHolidayDatesBound
            pure (some d, some m, hs)
          else do
            requireEmpty "activity_date" date1Str
            requireEmpty "local_minute_of_day" minStr
            requireEmpty "holiday_dates" holsStr
            pure (none, none, [])
        let hasCnp ← if off.isCnpOffence then parseOptBool "has_valid_cnp" cnpStr false
          else do requireEmpty "has_valid_cnp" cnpStr; pure false
        let inDesig ← match off with
          | .s6_2PcwDesignatedArea => parseOptBool "in_designated_area" desigStr true
          | _ => do requireEmpty "in_designated_area" desigStr; pure true
        let diy ← if off.isDiyExemptOffence then parseOptBool "domestic_diy_single_handheld_pme" diyStr false
          else do requireEmpty "domestic_diy_single_handheld_pme" diyStr; pure false
        let leadOpt ← match off with
          | .s13NoiseAbatementNotice =>
            if leadStr.isEmpty then .ok none
            else do
              let ld ← parseNatBounded "notice_lead_days" leadStr 0 maxContinuingDaysBound
              pure (some ld)
          | _ => do requireEmpty "notice_lead_days" leadStr; pure none
        let (isSubOpt, contDays) ← if off.isFlatLevel3 then do
            requireEmpty "is_subsequent_conviction" subStr
            requireEmpty "continuing_days" contStr
            pure (none, 0)
          else do
            let s ← parseOptBool "is_subsequent_conviction" subStr false
            let c ← if contStr.isEmpty then .ok 0
              else parseNatBounded "continuing_days" contStr 0 maxContinuingDaysBound
            pure (some s, c)
        let dummyDate : YMD := { year := 2026, month := 1, day := 1 }
        let v := evalCap400 off (actDateOpt.getD dummyDate) (minOpt.getD 0) hols hasCnp inDesig diy (isSubOpt.getD false) contDays leadOpt
        pure (buildFullReceipt
          (mode := mode.toSlug)
          (ordinanceCap := "Cap. 400")
          (regimeApplied := v.regimeApplied)
          (statutoryCitation := v.statutoryCitation)
          (statutoryOffenceInForce := true)
          (offenceTriggered := v.offenceTriggered)
          (baseMaxFineCents := v.baseMaxFineCents)
          (dailyContinuingFineCents := v.dailyContinuingFineCents)
          (continuingDays := contDays)
          (totalContinuingFineCents := v.totalContinuingFineCents)
          (totalMaxFineCents := v.totalMaxFineCents)
          (maxImprisonmentMonths := v.maxImprisonmentMonths)
          (isSubsequentConviction := isSubOpt)
          (noiseOffence := some off.toSlug)
          (activityDate := actDateOpt.map YMD.toISO)
          (localMinuteOfDay := minOpt)
          (isSunday := v.isSunday)
          (isGazettedGeneralHoliday := v.isGazettedGeneralHoliday)
          (isGeneralHoliday := v.isGeneralHoliday)
          (inRestrictedHours := v.inRestrictedHours)
          (cnpRequired := v.cnpRequired)
          (cnpCanAuthorize := v.cnpCanAuthorize)
          (s66DomesticDiyExempt := v.s66DomesticDiyExempt)
          (s135MinLeadDays := v.s135MinLeadDays)
          (s135NoticeLeadTimeValid := v.s135NoticeLeadTimeValid)
          (theorems := theoremsCap400))
    match res with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.println (jObj [("ok", jBool false), ("error", jStr "Usage: hk-rules env-penalties <17 args>")])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("env-penalties", runEnvPenaltiesCli)
]

end HKRules.Rules.Cap354.EnvironmentalPenalties
