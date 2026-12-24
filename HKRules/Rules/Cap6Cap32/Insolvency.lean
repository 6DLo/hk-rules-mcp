/-
  HKRules.Rules.Cap6Cap32.Insolvency
  Clean-room formalization of Hong Kong Cap. 6 Bankruptcy & Cap. 32 Winding-Up gates,
  automatic discharge (ss. 30A & 30AB), clawback lookback windows (Cap. 32 ss. 265D,
  266, 266B & Cap. 6 ss. 49, 50, 51), and Cap. 32 s. 265 preferential priority vs
  Cap. 380 PWIF subrogation across effective-date schedules (pre-2022-06-17,
  2022-06-17..2025-03-20, 2025-03-21_current).
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap6Cap32.Insolvency

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Constants -/

def maxCents : Nat := 1000000000000000
def maxDays : Nat := 36500
def maxMonths : Nat := 1200
def minYear : Nat := 1990
def maxYear : Nat := 2100

def minDebtCreditorCents : Cents := 1000000
def minDebtDebtorCents : Cents := 0
def statutoryDemandDays : Nat := 21
def summaryProcedureCeilingCents : Cents := 20000000
def oroDepositCreditorCents : Cents := 1125000
def oroDepositDebtorCents : Cents := 800000
def highCourtFilingFeeCents : Cents := 104500

def cutoffS30ab : YMD := { year := 2016, month := 11, day := 1 }
def cutoffPwif2022 : YMD := { year := 2022, month := 6, day := 17 }
def cutoffPwif2025 : YMD := { year := 2025, month := 3, day := 21 }

def firstTimeBaseYears : Nat := 4
def firstTimeMaxExtYears : Nat := 4
def repeatBaseYears : Nat := 5
def repeatMaxExtYears : Nat := 3
def maxTotalDischargeYears : Nat := 8

def clawbackUnrelatedMonths : Nat := 6
def clawbackAssociateMonths : Nat := 24
def clawbackUndervalueMonths : Nat := 60

def s265WagesCapCents : Cents := 800000
def s265WilonCapCents : Cents := 200000
def s265SeveranceCapCents : Cents := 800000
def s265TotalCapCents : Cents := 1800000

def cap57SpCeilingCents : Cents := 39000000
def pwifExcessNum : Nat := 1
def pwifExcessDen : Nat := 2

def ruleIdPetition : String := "insolvency.cap6_cap32.petition_demand"
def ruleIdDischarge : String := "insolvency.cap6.discharge_s30a_s30ab"
def ruleIdClawback : String := "insolvency.cap6_cap32.clawback_windows"
def ruleIdSubrogation : String := "insolvency.cap32_cap380.s265_pwif_subrogation"

def petitionLeanTheorems : List String := [
  "HKRules.Rules.Cap6Cap32.Insolvency.cap32_stat_demand_deemed_insolvent_iff",
  "HKRules.Rules.Cap6Cap32.Insolvency.cap6_debtor_petition_no_floor_and_satisfied",
  "HKRules.Rules.Cap6Cap32.Insolvency.petition_upfront_cash_and_summary_gate"
]

def dischargeLeanTheorems : List String := [
  "HKRules.Rules.Cap6Cap32.Insolvency.cap6_discharge_ceiling_8y",
  "HKRules.Rules.Cap6Cap32.Insolvency.cap6_s30ab_clock_suspended_iff",
  "HKRules.Rules.Cap6Cap32.Insolvency.add_years_clamped_preserves_valid"
]

def clawbackLeanTheorems : List String := [
  "HKRules.Rules.Cap6Cap32.Insolvency.insolvency_clawback_inclusion",
  "HKRules.Rules.Cap6Cap32.Insolvency.clawback_actionable_iff_window_and_insolvent",
  "HKRules.Rules.Cap6Cap32.Insolvency.associate_preference_presumption_iff"
]

def subrogationLeanTheorems : List String := [
  "HKRules.Rules.Cap6Cap32.Insolvency.cap32_s265_pwif_subrogation_conservation",
  "HKRules.Rules.Cap6Cap32.Insolvency.pwif_subrogation_schedule_regime_dominance",
  "HKRules.Rules.Cap6Cap32.Insolvency.pwif_subrogation_s265_cap_strictly_below_pwif"
]

/-! ## Calendar Helpers -/

def isValidYmd (d : YMD) : Bool :=
  decide (minYear ≤ d.year ∧ d.year ≤ maxYear ∧ 1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month)

def addYearsClamped (d : YMD) (years : Nat) : YMD :=
  let targetYear := d.year + years
  let targetDay := Nat.min d.day (daysInMonth targetYear d.month)
  { year := targetYear, month := d.month, day := targetDay }

private theorem daysInMonth_ge_28 (y m : Nat) (hm1 : 1 ≤ m) (hm2 : m ≤ 12) :
    28 ≤ daysInMonth y m := by
  have hm :
      m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨
      m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by
    omega
  rcases hm with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    first | decide | (unfold daysInMonth; cases isLeapYear y <;> decide)

/-! ## Mode 1: Petition & Statutory Demand Gates -/

inductive PetitionType where
  | creditorBankruptcy
  | debtorBankruptcy
  | corporateWindingUp
  deriving Repr, DecidableEq

def PetitionType.toSlug : PetitionType → String
  | .creditorBankruptcy => "creditor_bankruptcy"
  | .debtorBankruptcy => "debtor_bankruptcy"
  | .corporateWindingUp => "corporate_winding_up"

def parsePetitionType (s : String) : Option PetitionType :=
  match s.trimAscii.toString with
  | "creditor_bankruptcy" => some .creditorBankruptcy
  | "debtor_bankruptcy" => some .debtorBankruptcy
  | "corporate_winding_up" => some .corporateWindingUp
  | _ => none

structure PetitionInput where
  petitionType : PetitionType
  debtCents : Cents
  debtLiquidatedAndUnsecured : Bool
  bonaFideDisputed : Bool
  daysSinceService : Nat
  leftAtRegisteredOffice : Bool
  estimatedAssetsCents : Cents
  deriving Repr, DecidableEq

structure PetitionResult where
  petitionType : PetitionType
  debtCents : Cents
  estimatedAssetsCents : Cents
  minimumDebtFloorCents : Cents
  debtMeetsMinimumFloor : Bool
  statutoryDemandDaysRequired : Nat
  statutoryDemandComplies21d : Bool
  serviceValidForDemand : Bool
  deemedUnableToPay : Bool
  petitionGateSatisfied : Bool
  summaryProcedureEligible : Bool
  oroDepositCents : Cents
  courtFilingFeeCents : Cents
  totalUpfrontCashCents : Cents
  blockingReasons : List String
  deriving Repr, DecidableEq

def evalPetitionDemandCore (inp : PetitionInput) : PetitionResult :=
  match inp.petitionType with
  | .debtorBankruptcy =>
    let deposit := oroDepositDebtorCents
    {
      petitionType := .debtorBankruptcy
      debtCents := inp.debtCents
      estimatedAssetsCents := inp.estimatedAssetsCents
      minimumDebtFloorCents := minDebtDebtorCents
      debtMeetsMinimumFloor := true
      statutoryDemandDaysRequired := 0
      statutoryDemandComplies21d := true
      serviceValidForDemand := true
      deemedUnableToPay := false
      petitionGateSatisfied := true
      summaryProcedureEligible := decide (inp.estimatedAssetsCents ≤ summaryProcedureCeilingCents)
      oroDepositCents := deposit
      courtFilingFeeCents := highCourtFilingFeeCents
      totalUpfrontCashCents := deposit + highCourtFilingFeeCents
      blockingReasons := []
    }
  | .creditorBankruptcy =>
    let floor := minDebtCreditorCents
    let meetsFloor := decide (inp.debtCents ≥ floor)
    let complies21 := decide (inp.daysSinceService ≥ statutoryDemandDays)
    let r1 := if !meetsFloor then ["debt_below_10000_floor"] else []
    let r2 := if !inp.debtLiquidatedAndUnsecured then ["debt_not_liquidated_or_secured"] else []
    let r3 := if inp.bonaFideDisputed then ["bona_fide_dispute"] else []
    let r4 := if !complies21 then ["statutory_demand_under_21_days"] else []
    let reasons := r1 ++ r2 ++ r3 ++ r4
    let satisfied := reasons.isEmpty
    let deposit := oroDepositCreditorCents
    {
      petitionType := .creditorBankruptcy
      debtCents := inp.debtCents
      estimatedAssetsCents := inp.estimatedAssetsCents
      minimumDebtFloorCents := floor
      debtMeetsMinimumFloor := meetsFloor
      statutoryDemandDaysRequired := statutoryDemandDays
      statutoryDemandComplies21d := complies21
      serviceValidForDemand := true
      deemedUnableToPay := satisfied
      petitionGateSatisfied := satisfied
      summaryProcedureEligible := decide (inp.estimatedAssetsCents ≤ summaryProcedureCeilingCents)
      oroDepositCents := deposit
      courtFilingFeeCents := highCourtFilingFeeCents
      totalUpfrontCashCents := deposit + highCourtFilingFeeCents
      blockingReasons := reasons
    }
  | .corporateWindingUp =>
    let floor := minDebtCreditorCents
    let meetsFloor := decide (inp.debtCents ≥ floor)
    let complies21 := decide (inp.daysSinceService ≥ statutoryDemandDays)
    let serviceOk := inp.leftAtRegisteredOffice
    let r1 := if !meetsFloor then ["debt_below_10000_floor"] else []
    let r2 := if !inp.debtLiquidatedAndUnsecured then ["debt_not_liquidated_or_secured"] else []
    let r3 := if inp.bonaFideDisputed then ["bona_fide_dispute"] else []
    let r4 := if !complies21 then ["statutory_demand_under_21_days"] else []
    let r5 := if !serviceOk then ["form_1a_not_left_at_registered_office"] else []
    let reasons := r1 ++ r2 ++ r3 ++ r4 ++ r5
    let satisfied := reasons.isEmpty
    let deposit := oroDepositCreditorCents
    {
      petitionType := .corporateWindingUp
      debtCents := inp.debtCents
      estimatedAssetsCents := inp.estimatedAssetsCents
      minimumDebtFloorCents := floor
      debtMeetsMinimumFloor := meetsFloor
      statutoryDemandDaysRequired := statutoryDemandDays
      statutoryDemandComplies21d := complies21
      serviceValidForDemand := serviceOk
      deemedUnableToPay := satisfied
      petitionGateSatisfied := satisfied
      summaryProcedureEligible := decide (inp.estimatedAssetsCents ≤ summaryProcedureCeilingCents)
      oroDepositCents := deposit
      courtFilingFeeCents := highCourtFilingFeeCents
      totalUpfrontCashCents := deposit + highCourtFilingFeeCents
      blockingReasons := reasons
    }

theorem cap32_stat_demand_deemed_insolvent_iff
    (inp : PetitionInput)
    (hCorp : inp.petitionType = .corporateWindingUp) :
    (evalPetitionDemandCore inp).deemedUnableToPay = true ↔
      (inp.debtCents ≥ 1000000 ∧
        inp.debtLiquidatedAndUnsecured = true ∧
        inp.bonaFideDisputed = false ∧
        inp.daysSinceService ≥ 21 ∧
        inp.leftAtRegisteredOffice = true) := by
  cases inp with
  | mk pt debt liq disp days left assets =>
    cases hCorp
    unfold evalPetitionDemandCore minDebtCreditorCents statutoryDemandDays
    dsimp
    cases liq <;> cases disp <;> cases left <;>
      by_cases hd : debt ≥ 1000000 <;> by_cases hdy : days ≥ 21 <;>
      simp [hd, hdy]

theorem cap6_debtor_petition_no_floor_and_satisfied (inp : PetitionInput)
    (hDebtor : inp.petitionType = .debtorBankruptcy) :
    (evalPetitionDemandCore inp).minimumDebtFloorCents = 0 ∧
      (evalPetitionDemandCore inp).debtMeetsMinimumFloor = true ∧
      (evalPetitionDemandCore inp).petitionGateSatisfied = true ∧
      (evalPetitionDemandCore inp).blockingReasons = [] ∧
      (evalPetitionDemandCore inp).oroDepositCents = 800000 := by
  cases inp with
  | mk pt debt liq disp days left assets =>
    cases hDebtor
    simp [evalPetitionDemandCore, minDebtDebtorCents, oroDepositDebtorCents]

theorem petition_upfront_cash_and_summary_gate (inp : PetitionInput) :
    let r := evalPetitionDemandCore inp
    r.totalUpfrontCashCents = r.oroDepositCents + 104500 ∧
      (r.summaryProcedureEligible = true ↔ inp.estimatedAssetsCents ≤ 20000000) := by
  cases inp with
  | mk pt debt liq disp days left assets =>
    cases pt <;>
      simp [evalPetitionDemandCore, highCourtFilingFeeCents, summaryProcedureCeilingCents] <;>
      exact ⟨of_decide_eq_true, decide_eq_true⟩

/-! ## Mode 2: Cap. 6 Automatic Discharge & s. 30AB Non-Commencement Order -/

structure DischargeInput where
  bankruptcyOrderDate : YMD
  isRepeatBankrupt : Bool
  extensionYears : Nat
  nonCommencementOrder : Bool
  complianceDate : Option YMD
  deriving Repr, DecidableEq

structure DischargeResult where
  bankruptcyOrderDate : YMD
  dischargeRegime : String
  s30abApplies : Bool
  isRepeatBankrupt : Bool
  basePeriodYears : Nat
  maxExtensionYears : Nat
  extensionYears : Nat
  totalRelevantPeriodYears : Nat
  maxTotalPeriodYears : Nat
  nonCommencementOrder : Bool
  clockSuspended : Bool
  clockStartDate : Option YMD
  projectedDischargeDate : Option YMD
  deriving Repr, DecidableEq

def dischargeBaseYears (isRepeat : Bool) : Nat :=
  if isRepeat then repeatBaseYears else firstTimeBaseYears

def dischargeMaxExtYears (isRepeat : Bool) : Nat :=
  if isRepeat then repeatMaxExtYears else firstTimeMaxExtYears

def evalDischargeCore (inp : DischargeInput) : DischargeResult :=
  let base := dischargeBaseYears inp.isRepeatBankrupt
  let maxExt := dischargeMaxExtYears inp.isRepeatBankrupt
  let total := base + inp.extensionYears
  let s30ab := YMD.le cutoffS30ab inp.bankruptcyOrderDate
  let regime := if s30ab then "s30ab_nco_post_2016_11_01" else "pre_2016_11_01_legacy"
  match inp.nonCommencementOrder, inp.complianceDate with
  | true, none =>
    {
      bankruptcyOrderDate := inp.bankruptcyOrderDate
      dischargeRegime := regime
      s30abApplies := s30ab
      isRepeatBankrupt := inp.isRepeatBankrupt
      basePeriodYears := base
      maxExtensionYears := maxExt
      extensionYears := inp.extensionYears
      totalRelevantPeriodYears := total
      maxTotalPeriodYears := maxTotalDischargeYears
      nonCommencementOrder := true
      clockSuspended := true
      clockStartDate := none
      projectedDischargeDate := none
    }
  | true, some compDate =>
    {
      bankruptcyOrderDate := inp.bankruptcyOrderDate
      dischargeRegime := regime
      s30abApplies := s30ab
      isRepeatBankrupt := inp.isRepeatBankrupt
      basePeriodYears := base
      maxExtensionYears := maxExt
      extensionYears := inp.extensionYears
      totalRelevantPeriodYears := total
      maxTotalPeriodYears := maxTotalDischargeYears
      nonCommencementOrder := true
      clockSuspended := false
      clockStartDate := some compDate
      projectedDischargeDate := some (addYearsClamped compDate total)
    }
  | false, _ =>
    {
      bankruptcyOrderDate := inp.bankruptcyOrderDate
      dischargeRegime := regime
      s30abApplies := s30ab
      isRepeatBankrupt := inp.isRepeatBankrupt
      basePeriodYears := base
      maxExtensionYears := maxExt
      extensionYears := inp.extensionYears
      totalRelevantPeriodYears := total
      maxTotalPeriodYears := maxTotalDischargeYears
      nonCommencementOrder := false
      clockSuspended := false
      clockStartDate := some inp.bankruptcyOrderDate
      projectedDischargeDate := some (addYearsClamped inp.bankruptcyOrderDate total)
    }

theorem cap6_discharge_ceiling_8y
    (inp : DischargeInput)
    (hExt : inp.extensionYears ≤ dischargeMaxExtYears inp.isRepeatBankrupt) :
    (evalDischargeCore inp).totalRelevantPeriodYears ≤ 8 := by
  cases inp with
  | mk od rep ext nco comp =>
    cases rep <;>
      unfold dischargeMaxExtYears repeatMaxExtYears firstTimeMaxExtYears at hExt <;>
      unfold evalDischargeCore dischargeBaseYears repeatBaseYears firstTimeBaseYears <;>
      cases nco <;> cases comp <;> dsimp at hExt ⊢ <;> omega

theorem cap6_s30ab_clock_suspended_iff (inp : DischargeInput) :
    (evalDischargeCore inp).clockSuspended = true ↔
      (inp.nonCommencementOrder = true ∧ inp.complianceDate = none) := by
  cases inp with
  | mk od rep ext nco comp =>
    cases nco <;> cases comp <;> simp [evalDischargeCore]

theorem add_years_clamped_preserves_valid
    (d : YMD) (years : Nat)
    (hd : isValidYmd d = true)
    (hMax : d.year + years ≤ maxYear) :
    isValidYmd (addYearsClamped d years) = true := by
  unfold isValidYmd at hd ⊢
  simp only [decide_eq_true_eq] at hd ⊢
  rcases hd with ⟨hy1, _, hm1, hm2, hd1, _⟩
  unfold addYearsClamped
  dsimp
  have h28 : 28 ≤ daysInMonth (d.year + years) d.month :=
    daysInMonth_ge_28 (d.year + years) d.month hm1 hm2
  refine ⟨by omega, hMax, hm1, hm2, ?_, Nat.min_le_right _ _⟩
  simp only [Nat.min_def]
  split
  · exact hd1
  · omega

/-! ## Mode 3: Clawback Lookback Windows -/

inductive ClawbackRegime where
  | corporateCap32
  | personalCap6
  deriving Repr, DecidableEq

def ClawbackRegime.toSlug : ClawbackRegime → String
  | .corporateCap32 => "corporate_cap32"
  | .personalCap6 => "personal_cap6"

def parseClawbackRegime (s : String) : Option ClawbackRegime :=
  match s.trimAscii.toString with
  | "corporate_cap32" => some .corporateCap32
  | "personal_cap6" => some .personalCap6
  | _ => none

inductive ClawbackTxType where
  | unfairPreference
  | transactionAtUndervalue
  deriving Repr, DecidableEq

def ClawbackTxType.toSlug : ClawbackTxType → String
  | .unfairPreference => "unfair_preference"
  | .transactionAtUndervalue => "transaction_at_undervalue"

def parseClawbackTxType (s : String) : Option ClawbackTxType :=
  match s.trimAscii.toString with
  | "unfair_preference" => some .unfairPreference
  | "transaction_at_undervalue" => some .transactionAtUndervalue
  | _ => none

structure ClawbackInput where
  regime : ClawbackRegime
  transactionType : ClawbackTxType
  isAssociateOrConnected : Bool
  monthsBeforeCommencement : Nat
  insolventAtOrByTransaction : Bool
  deriving Repr, DecidableEq

structure ClawbackResult where
  regime : ClawbackRegime
  transactionType : ClawbackTxType
  isAssociateOrConnected : Bool
  monthsBeforeCommencement : Nat
  lookbackWindowMonths : Nat
  withinLookbackWindow : Bool
  insolventAtOrByTransaction : Bool
  clawbackPotentiallyActionable : Bool
  desireToPreferPresumed : Bool
  statutoryReference : String
  deriving Repr, DecidableEq

def clawbackWindow (tx : ClawbackTxType) (isAssoc : Bool) : Nat :=
  match tx, isAssoc with
  | .transactionAtUndervalue, _ => clawbackUndervalueMonths
  | .unfairPreference, true => clawbackAssociateMonths
  | .unfairPreference, false => clawbackUnrelatedMonths

def evalClawbackCore (inp : ClawbackInput) : ClawbackResult :=
  let window := clawbackWindow inp.transactionType inp.isAssociateOrConnected
  let within := decide (inp.monthsBeforeCommencement ≤ window)
  let actionable := within && inp.insolventAtOrByTransaction
  let presumed :=
    match inp.transactionType with
    | .unfairPreference => inp.isAssociateOrConnected && within
    | .transactionAtUndervalue => false
  let statRef :=
    match inp.regime, inp.transactionType with
    | .corporateCap32, .transactionAtUndervalue => "Cap. 32 ss. 265D & 266B"
    | .personalCap6, .transactionAtUndervalue => "Cap. 6 ss. 49 & 51"
    | .corporateCap32, .unfairPreference => "Cap. 32 ss. 266 & 266B"
    | .personalCap6, .unfairPreference => "Cap. 6 ss. 50 & 51"
  {
    regime := inp.regime
    transactionType := inp.transactionType
    isAssociateOrConnected := inp.isAssociateOrConnected
    monthsBeforeCommencement := inp.monthsBeforeCommencement
    lookbackWindowMonths := window
    withinLookbackWindow := within
    insolventAtOrByTransaction := inp.insolventAtOrByTransaction
    clawbackPotentiallyActionable := actionable
    desireToPreferPresumed := presumed
    statutoryReference := statRef
  }

theorem insolvency_clawback_inclusion (m : Nat) :
    clawbackWindow .unfairPreference false ≤ clawbackWindow .unfairPreference true ∧
      clawbackWindow .unfairPreference true ≤ clawbackWindow .transactionAtUndervalue false ∧
      clawbackWindow .unfairPreference true ≤ clawbackWindow .transactionAtUndervalue true ∧
      (m ≤ clawbackWindow .unfairPreference false → m ≤ clawbackWindow .unfairPreference true) ∧
      (m ≤ clawbackWindow .unfairPreference true → m ≤ clawbackWindow .transactionAtUndervalue false) := by
  refine ⟨by decide, by decide, by decide, ?_, ?_⟩ <;>
    intro hm <;>
    unfold clawbackWindow clawbackUnrelatedMonths clawbackAssociateMonths clawbackUndervalueMonths at hm ⊢ <;>
    dsimp at hm ⊢ <;>
    omega

theorem clawback_actionable_iff_window_and_insolvent (inp : ClawbackInput) :
    (evalClawbackCore inp).clawbackPotentiallyActionable = true ↔
      (inp.monthsBeforeCommencement ≤ clawbackWindow inp.transactionType inp.isAssociateOrConnected ∧
        inp.insolventAtOrByTransaction = true) := by
  unfold evalClawbackCore
  dsimp
  cases inp.insolventAtOrByTransaction <;> simp

theorem associate_preference_presumption_iff (inp : ClawbackInput) :
    (evalClawbackCore inp).desireToPreferPresumed = true ↔
      (inp.transactionType = .unfairPreference ∧
        inp.isAssociateOrConnected = true ∧
        inp.monthsBeforeCommencement ≤ 24) := by
  cases inp with
  | mk reg tx assoc months insolv =>
    cases tx <;> cases assoc <;>
      simp [evalClawbackCore, clawbackWindow, clawbackAssociateMonths]
    exact ⟨of_decide_eq_true, decide_eq_true⟩

/-! ## Mode 4: Cap. 32 s. 265 vs Cap. 380 PWIF Subrogation -/

inductive PwifRegime where
  | pre2022
  | mid2022To2025
  | current2025
  deriving Repr, DecidableEq

def PwifRegime.toSlug : PwifRegime → String
  | .pre2022 => "pre_2022-06-17"
  | .mid2022To2025 => "2022-06-17_to_2025-03-20"
  | .current2025 => "2025-03-21_current"

structure PwifCaps where
  wagesCapCents : Cents
  wilonCapCents : Cents
  spBaseCapCents : Cents
  deriving Repr, DecidableEq

def pwifRegimeFor (termDate : YMD) : PwifRegime :=
  if YMD.le cutoffPwif2025 termDate then
    .current2025
  else if YMD.le cutoffPwif2022 termDate then
    .mid2022To2025
  else
    .pre2022

def pwifCapsFor : PwifRegime → PwifCaps
  | .current2025 => { wagesCapCents := 8000000, wilonCapCents := 4500000, spBaseCapCents := 20000000 }
  | .mid2022To2025 => { wagesCapCents := 8000000, wilonCapCents := 4500000, spBaseCapCents := 10000000 }
  | .pre2022 => { wagesCapCents := 3600000, wilonCapCents := 2250000, spBaseCapCents := 5000000 }

def evalPwifSp (regime : PwifRegime) (spOwed : Cents) : Cents :=
  let baseCap := (pwifCapsFor regime).spBaseCapCents
  let bounded := Nat.min spOwed cap57SpCeilingCents
  if bounded ≤ baseCap then
    bounded
  else
    baseCap + ((bounded - baseCap) * pwifExcessNum) / pwifExcessDen

def splitHeadSubrogation (owed pwifPayout s265Cap : Cents) : Cents × Cents × Cents × Cents :=
  let prefSub := Nat.min pwifPayout s265Cap
  let ordSub := pwifPayout - prefSub
  let residual := owed - pwifPayout
  let empPref := Nat.min residual (s265Cap - prefSub)
  let empOrd := residual - empPref
  (prefSub, ordSub, empPref, empOrd)

structure SubrogationInput where
  terminationDate : YMD
  oneMonthWagesCents : Cents
  arrearsWagesWithin4mCents : Cents
  wilonOwedCents : Cents
  severanceOwedCents : Cents
  deriving Repr, DecidableEq

structure SubrogationResult where
  terminationDate : YMD
  pwifScheduleRegime : PwifRegime
  pwifWagesCapCents : Cents
  pwifWilonCapCents : Cents
  pwifSeveranceBaseCapCents : Cents
  pwifWagesPayoutCents : Cents
  pwifWilonPayoutCents : Cents
  pwifSeverancePayoutCents : Cents
  pwifPayoutCents : Cents
  prefSubrogatedWagesCents : Cents
  prefSubrogatedWilonCents : Cents
  prefSubrogatedSeveranceCents : Cents
  prefSubrogatedCents : Cents
  ordinarySubrogatedCents : Cents
  employeeResidualPrefCents : Cents
  employeeResidualOrdinaryCents : Cents
  totalOwedCents : Cents
  deriving Repr, DecidableEq

def evalSubrogationCore (inp : SubrogationInput) : SubrogationResult :=
  let regime := pwifRegimeFor inp.terminationDate
  let caps := pwifCapsFor regime
  let pwifWages := Nat.min inp.arrearsWagesWithin4mCents caps.wagesCapCents
  let pwifWilon := Nat.min inp.wilonOwedCents (Nat.min inp.oneMonthWagesCents caps.wilonCapCents)
  let pwifSp := evalPwifSp regime inp.severanceOwedCents
  let (psW, osW, epW, eoW) := splitHeadSubrogation inp.arrearsWagesWithin4mCents pwifWages s265WagesCapCents
  let (psN, osN, epN, eoN) := splitHeadSubrogation inp.wilonOwedCents pwifWilon s265WilonCapCents
  let (psS, osS, epS, eoS) := splitHeadSubrogation inp.severanceOwedCents pwifSp s265SeveranceCapCents
  {
    terminationDate := inp.terminationDate
    pwifScheduleRegime := regime
    pwifWagesCapCents := caps.wagesCapCents
    pwifWilonCapCents := caps.wilonCapCents
    pwifSeveranceBaseCapCents := caps.spBaseCapCents
    pwifWagesPayoutCents := pwifWages
    pwifWilonPayoutCents := pwifWilon
    pwifSeverancePayoutCents := pwifSp
    pwifPayoutCents := pwifWages + pwifWilon + pwifSp
    prefSubrogatedWagesCents := psW
    prefSubrogatedWilonCents := psN
    prefSubrogatedSeveranceCents := psS
    prefSubrogatedCents := psW + psN + psS
    ordinarySubrogatedCents := osW + osN + osS
    employeeResidualPrefCents := epW + epN + epS
    employeeResidualOrdinaryCents := eoW + eoN + eoS
    totalOwedCents := inp.arrearsWagesWithin4mCents + inp.wilonOwedCents + inp.severanceOwedCents
  }

private theorem evalPwifSp_le_owed (regime : PwifRegime) (sp : Nat) :
    evalPwifSp regime sp ≤ sp := by
  unfold evalPwifSp pwifExcessNum pwifExcessDen
  dsimp
  have hBound : Nat.min sp cap57SpCeilingCents ≤ sp := Nat.min_le_left _ _
  split
  · exact hBound
  · next hNotLe =>
    have hDiv : ((Nat.min sp cap57SpCeilingCents - (pwifCapsFor regime).spBaseCapCents) * 1) / 2 ≤
        Nat.min sp cap57SpCeilingCents - (pwifCapsFor regime).spBaseCapCents := by
      rw [Nat.mul_one]
      exact Nat.div_le_self _ 2
    have hAdd :
        (pwifCapsFor regime).spBaseCapCents +
          ((Nat.min sp cap57SpCeilingCents - (pwifCapsFor regime).spBaseCapCents) * 1) / 2 ≤
        Nat.min sp cap57SpCeilingCents := by
      calc (pwifCapsFor regime).spBaseCapCents +
              ((Nat.min sp cap57SpCeilingCents - (pwifCapsFor regime).spBaseCapCents) * 1) / 2
          ≤ (pwifCapsFor regime).spBaseCapCents +
              (Nat.min sp cap57SpCeilingCents - (pwifCapsFor regime).spBaseCapCents) :=
            Nat.add_le_add_left hDiv _
        _ = Nat.min sp cap57SpCeilingCents :=
            Nat.add_sub_of_le (Nat.le_of_not_le hNotLe)
    exact Nat.le_trans hAdd hBound

private theorem splitHeadSubrogation_conservation (owed payout cap : Nat) (hLe : payout ≤ owed) :
    let (ps, os, ep, eo) := splitHeadSubrogation owed payout cap
    ps + os = payout ∧ ps ≤ cap ∧ ps + ep ≤ cap ∧ payout + ep + eo = owed := by
  unfold splitHeadSubrogation
  dsimp
  refine ⟨?_, Nat.min_le_right _ _, ?_, ?_⟩
  · exact Nat.add_sub_of_le (Nat.min_le_left payout cap)
  · have hEp : Nat.min (owed - payout) (cap - Nat.min payout cap) ≤ cap - Nat.min payout cap :=
      Nat.min_le_right _ _
    have hMin : Nat.min payout cap ≤ cap := Nat.min_le_right payout cap
    calc Nat.min payout cap + Nat.min (owed - payout) (cap - Nat.min payout cap)
        ≤ Nat.min payout cap + (cap - Nat.min payout cap) := Nat.add_le_add_left hEp _
      _ = cap := Nat.add_sub_of_le hMin
  · have hRes : Nat.min (owed - payout) (cap - Nat.min payout cap) ≤ owed - payout :=
      Nat.min_le_left _ _
    calc payout + Nat.min (owed - payout) (cap - Nat.min payout cap) +
            ((owed - payout) - Nat.min (owed - payout) (cap - Nat.min payout cap))
        = payout + (Nat.min (owed - payout) (cap - Nat.min payout cap) +
            ((owed - payout) - Nat.min (owed - payout) (cap - Nat.min payout cap))) := by
          rw [Nat.add_assoc]
      _ = payout + (owed - payout) := by rw [Nat.add_sub_of_le hRes]
      _ = owed := Nat.add_sub_of_le hLe

private theorem half_excess_mono_even_base {b1 b2 : Nat} (x : Nat)
    (hb : b1 ≤ b2) (he1 : b1 % 2 = 0) (he2 : b2 % 2 = 0) :
    (if x ≤ b1 then x else b1 + ((x - b1) * 1) / 2) ≤
      (if x ≤ b2 then x else b2 + ((x - b2) * 1) / 2) := by
  split <;> split <;> omega

theorem cap32_s265_pwif_subrogation_conservation (inp : SubrogationInput) :
    let r := evalSubrogationCore inp
    r.prefSubrogatedCents + r.ordinarySubrogatedCents = r.pwifPayoutCents ∧
      r.prefSubrogatedCents ≤ s265TotalCapCents ∧
      r.prefSubrogatedCents + r.employeeResidualPrefCents ≤ s265TotalCapCents ∧
      r.pwifPayoutCents + r.employeeResidualPrefCents + r.employeeResidualOrdinaryCents = r.totalOwedCents := by
  unfold evalSubrogationCore
  dsimp
  have hw : Nat.min inp.arrearsWagesWithin4mCents (pwifCapsFor (pwifRegimeFor inp.terminationDate)).wagesCapCents ≤ inp.arrearsWagesWithin4mCents :=
    Nat.min_le_left _ _
  have hn : Nat.min inp.wilonOwedCents (Nat.min inp.oneMonthWagesCents (pwifCapsFor (pwifRegimeFor inp.terminationDate)).wilonCapCents) ≤ inp.wilonOwedCents :=
    Nat.min_le_left _ _
  have hs : evalPwifSp (pwifRegimeFor inp.terminationDate) inp.severanceOwedCents ≤ inp.severanceOwedCents :=
    evalPwifSp_le_owed _ _
  have hcw := splitHeadSubrogation_conservation inp.arrearsWagesWithin4mCents _ s265WagesCapCents hw
  have hcn := splitHeadSubrogation_conservation inp.wilonOwedCents _ s265WilonCapCents hn
  have hcs := splitHeadSubrogation_conservation inp.severanceOwedCents _ s265SeveranceCapCents hs
  unfold splitHeadSubrogation at hcw hcn hcs ⊢
  dsimp at hcw hcn hcs ⊢
  unfold s265TotalCapCents
  unfold s265WagesCapCents at hcw ⊢
  unfold s265WilonCapCents at hcn ⊢
  unfold s265SeveranceCapCents at hcs ⊢
  unfold Cents at *
  omega

theorem pwif_subrogation_schedule_regime_dominance (sp : Nat) :
    evalPwifSp .pre2022 sp ≤ evalPwifSp .mid2022To2025 sp ∧
      evalPwifSp .mid2022To2025 sp ≤ evalPwifSp .current2025 sp := by
  unfold evalPwifSp pwifCapsFor pwifExcessNum pwifExcessDen
  dsimp
  refine ⟨?_, ?_⟩
  · exact half_excess_mono_even_base (Nat.min sp cap57SpCeilingCents) (by decide) (by decide) (by decide)
  · exact half_excess_mono_even_base (Nat.min sp cap57SpCeilingCents) (by decide) (by decide) (by decide)

theorem pwif_subrogation_s265_cap_strictly_below_pwif (regime : PwifRegime) :
    s265WagesCapCents < (pwifCapsFor regime).wagesCapCents ∧
      s265WilonCapCents < (pwifCapsFor regime).wilonCapCents ∧
      s265SeveranceCapCents < (pwifCapsFor regime).spBaseCapCents := by
  cases regime <;> decide

/-! ## Strict CLI Parsing & JSON Serialization -/

private def parseNatStrict (label s : String) : Except String Nat :=
  let t := s.trimAscii.toString
  match String.toNat? t with
  | some n =>
    if n ≤ maxCents then .ok n
    else .error s!"{label} exceeds maximum bound."
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseNatBounded (label s : String) (hi : Nat) : Except String Nat := do
  let n ← parseNatStrict label s
  if n ≤ hi then .ok n else .error s!"{label} must be <= {hi}."

private def parseFlag (label s : String) : Except String Bool :=
  match s.trimAscii.toString with
  | "1" | "true" => .ok true
  | "0" | "false" => .ok false
  | _ => .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if isValidYmd d then .ok d
    else .error s!"{label} year must be between {minYear} and {maxYear}."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def jNull : String := "null"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => jNull

private def evalPetitionCli (args : List String) : Except String String := do
  match args with
  | [ptStr, debtStr, liqStr, dispStr, daysStr, leftStr, assetsStr] =>
    let pt ←
      match parsePetitionType ptStr with
      | some p => .ok p
      | none => .error s!"Unsupported petition_type: {ptStr}"
    let debt ← parseNatBounded "debt_cents" debtStr maxCents
    let liq ← parseFlag "debt_liquidated_and_unsecured" liqStr
    let disp ← parseFlag "bona_fide_disputed" dispStr
    let days ← parseNatBounded "days_since_service" daysStr maxDays
    let left ←
      match pt, leftStr.trimAscii.toString with
      | .corporateWindingUp, "-" => .error "Missing required boolean field: left_at_registered_office."
      | .corporateWindingUp, _ => parseFlag "left_at_registered_office" leftStr
      | _, "-" => .ok false
      | _, _ => .error "Unsupported field(s) for mode 'petition_demand': left_at_registered_office."
    let assets ← parseNatBounded "estimated_assets_cents" assetsStr maxCents
    let r := evalPetitionDemandCore {
      petitionType := pt
      debtCents := debt
      debtLiquidatedAndUnsecured := liq
      bonaFideDisputed := disp
      daysSinceService := days
      leftAtRegisteredOffice := left
      estimatedAssetsCents := assets
    }
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "petition_demand"),
      ("rule_id", jStr ruleIdPetition),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (petitionLeanTheorems.map jStr)),
      ("petition_type", jStr r.petitionType.toSlug),
      ("debt_cents", jNat r.debtCents),
      ("estimated_assets_cents", jNat r.estimatedAssetsCents),
      ("minimum_debt_floor_cents", jNat r.minimumDebtFloorCents),
      ("debt_meets_minimum_floor", jBool r.debtMeetsMinimumFloor),
      ("statutory_demand_days_required", jNat r.statutoryDemandDaysRequired),
      ("statutory_demand_complies_21d", jBool r.statutoryDemandComplies21d),
      ("service_valid_for_demand", jBool r.serviceValidForDemand),
      ("deemed_unable_to_pay", jBool r.deemedUnableToPay),
      ("petition_gate_satisfied", jBool r.petitionGateSatisfied),
      ("summary_procedure_ceiling_cents", jNat summaryProcedureCeilingCents),
      ("summary_procedure_eligible", jBool r.summaryProcedureEligible),
      ("oro_deposit_cents", jNat r.oroDepositCents),
      ("court_filing_fee_cents", jNat r.courtFilingFeeCents),
      ("total_upfront_cash_cents", jNat r.totalUpfrontCashCents),
      ("blocking_reasons", jArr (r.blockingReasons.map jStr))
    ]
  | _ => .error "Usage: hk-rules cap6-cap32-insolvency petition_demand <type> <debt> <liq> <disp> <days> <left|-> <assets>"

private def evalDischargeCli (args : List String) : Except String String := do
  match args with
  | [orderStr, repStr, extStr, ncoStr, compStr] =>
    let orderDate ← parseIsoStrict "bankruptcy_order_date" orderStr
    let isRepeat ← parseFlag "is_repeat_bankrupt" repStr
    let extYears ← parseNatBounded "extension_years" extStr 4
    let nco ← parseFlag "non_commencement_order" ncoStr
    let compTrim := compStr.trimAscii.toString
    let compDate ←
      if compTrim == "-" then .ok none
      else do
        let d ← parseIsoStrict "compliance_date" compTrim
        .ok (some d)
    let maxExt := dischargeMaxExtYears isRepeat
    if extYears > maxExt then
      let kind := if isRepeat then "repeat" else "first-time"
      .error s!"extension_years must be <= {maxExt} for {kind} bankruptcies."
    let s30ab := YMD.le cutoffS30ab orderDate
    if nco && !s30ab then
      .error "non_commencement_order under s. 30AB applies only to orders on or after 2016-11-01."
    match compDate with
    | some cd =>
      if !nco then
        .error "compliance_date is only valid when non_commencement_order is true."
      if decide (cd.toKey < orderDate.toKey) then
        .error "compliance_date must be on or after bankruptcy_order_date."
    | none => pure ()
    let r := evalDischargeCore {
      bankruptcyOrderDate := orderDate
      isRepeatBankrupt := isRepeat
      extensionYears := extYears
      nonCommencementOrder := nco
      complianceDate := compDate
    }
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "discharge"),
      ("rule_id", jStr ruleIdDischarge),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (dischargeLeanTheorems.map jStr)),
      ("bankruptcy_order_date", jStr r.bankruptcyOrderDate.toISO),
      ("discharge_regime", jStr r.dischargeRegime),
      ("s30ab_applies", jBool r.s30abApplies),
      ("is_repeat_bankrupt", jBool r.isRepeatBankrupt),
      ("base_period_years", jNat r.basePeriodYears),
      ("max_extension_years", jNat r.maxExtensionYears),
      ("extension_years", jNat r.extensionYears),
      ("total_relevant_period_years", jNat r.totalRelevantPeriodYears),
      ("max_total_period_years", jNat r.maxTotalPeriodYears),
      ("non_commencement_order", jBool r.nonCommencementOrder),
      ("clock_suspended", jBool r.clockSuspended),
      ("clock_start_date", jOptStr (r.clockStartDate.map YMD.toISO)),
      ("projected_discharge_date", jOptStr (r.projectedDischargeDate.map YMD.toISO))
    ]
  | _ => .error "Usage: hk-rules cap6-cap32-insolvency discharge <order_date> <repeat> <ext_years> <nco> <compliance_date|->"

private def evalClawbackCli (args : List String) : Except String String := do
  match args with
  | [regStr, txStr, assocStr, monthsStr, insolvStr] =>
    let reg ←
      match parseClawbackRegime regStr with
      | some v => .ok v
      | none => .error s!"Unsupported regime: {regStr}"
    let tx ←
      match parseClawbackTxType txStr with
      | some v => .ok v
      | none => .error s!"Unsupported transaction_type: {txStr}"
    let isAssoc ← parseFlag "is_associate_or_connected" assocStr
    let months ← parseNatBounded "months_before_commencement" monthsStr maxMonths
    let insolv ← parseFlag "insolvent_at_or_by_transaction" insolvStr
    let r := evalClawbackCore {
      regime := reg
      transactionType := tx
      isAssociateOrConnected := isAssoc
      monthsBeforeCommencement := months
      insolventAtOrByTransaction := insolv
    }
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "clawback"),
      ("rule_id", jStr ruleIdClawback),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (clawbackLeanTheorems.map jStr)),
      ("regime", jStr r.regime.toSlug),
      ("transaction_type", jStr r.transactionType.toSlug),
      ("is_associate_or_connected", jBool r.isAssociateOrConnected),
      ("months_before_commencement", jNat r.monthsBeforeCommencement),
      ("lookback_window_months", jNat r.lookbackWindowMonths),
      ("within_lookback_window", jBool r.withinLookbackWindow),
      ("insolvent_at_or_by_transaction", jBool r.insolventAtOrByTransaction),
      ("clawback_potentially_actionable", jBool r.clawbackPotentiallyActionable),
      ("desire_to_prefer_presumed", jBool r.desireToPreferPresumed),
      ("statutory_reference", jStr r.statutoryReference)
    ]
  | _ => .error "Usage: hk-rules cap6-cap32-insolvency clawback <regime> <tx_type> <assoc> <months> <insolvent>"

private def evalSubrogationCli (args : List String) : Except String String := do
  match args with
  | [termStr, oneMStr, wagesStr, wilonStr, spStr] =>
    let termDate ← parseIsoStrict "termination_date" termStr
    let oneM ← parseNatBounded "one_month_wages_cents" oneMStr maxCents
    let wages ← parseNatBounded "arrears_wages_within_4m_cents" wagesStr maxCents
    let wilon ← parseNatBounded "wilon_owed_cents" wilonStr maxCents
    let sp ← parseNatBounded "severance_owed_cents" spStr maxCents
    let r := evalSubrogationCore {
      terminationDate := termDate
      oneMonthWagesCents := oneM
      arrearsWagesWithin4mCents := wages
      wilonOwedCents := wilon
      severanceOwedCents := sp
    }
    return jObj [
      ("ok", jBool true),
      ("mode", jStr "s265_pwif_subrogation"),
      ("rule_id", jStr ruleIdSubrogation),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (subrogationLeanTheorems.map jStr)),
      ("termination_date", jStr r.terminationDate.toISO),
      ("pwif_schedule_regime", jStr r.pwifScheduleRegime.toSlug),
      ("pwif_wages_cap_cents", jNat r.pwifWagesCapCents),
      ("pwif_wilon_cap_cents", jNat r.pwifWilonCapCents),
      ("pwif_severance_base_cap_cents", jNat r.pwifSeveranceBaseCapCents),
      ("s265_wages_cap_cents", jNat s265WagesCapCents),
      ("s265_wilon_cap_cents", jNat s265WilonCapCents),
      ("s265_severance_cap_cents", jNat s265SeveranceCapCents),
      ("s265_total_cap_cents", jNat s265TotalCapCents),
      ("pwif_wages_payout_cents", jNat r.pwifWagesPayoutCents),
      ("pwif_wilon_payout_cents", jNat r.pwifWilonPayoutCents),
      ("pwif_severance_payout_cents", jNat r.pwifSeverancePayoutCents),
      ("pwif_payout_cents", jNat r.pwifPayoutCents),
      ("pref_subrogated_wages_cents", jNat r.prefSubrogatedWagesCents),
      ("pref_subrogated_wilon_cents", jNat r.prefSubrogatedWilonCents),
      ("pref_subrogated_severance_cents", jNat r.prefSubrogatedSeveranceCents),
      ("pref_subrogated_cents", jNat r.prefSubrogatedCents),
      ("ordinary_subrogated_cents", jNat r.ordinarySubrogatedCents),
      ("employee_residual_pref_cents", jNat r.employeeResidualPrefCents),
      ("employee_residual_ordinary_cents", jNat r.employeeResidualOrdinaryCents),
      ("total_owed_cents", jNat r.totalOwedCents)
    ]
  | _ => .error "Usage: hk-rules cap6-cap32-insolvency s265_pwif_subrogation <term_date> <one_m> <wages> <wilon> <sp>"

def evalInsolvencyCli (args : List String) : Except String String :=
  match args with
  | "petition_demand" :: rest => evalPetitionCli rest
  | "discharge" :: rest => evalDischargeCli rest
  | "clawback" :: rest => evalClawbackCli rest
  | "s265_pwif_subrogation" :: rest => evalSubrogationCli rest
  | _ => .error "Usage: hk-rules cap6-cap32-insolvency <petition_demand|discharge|clawback|s265_pwif_subrogation> ..."

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runInsolvencyCli (args : List String) : IO UInt32 :=
  runCli (evalInsolvencyCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap6-cap32-insolvency", runInsolvencyCli)
]

end HKRules.Rules.Cap6Cap32.Insolvency
