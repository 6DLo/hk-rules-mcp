/-
  HKRules.Rules.Litigation.MainlandJudgments
  Clean-room formalization of Hong Kong Cap. 645 Mainland Judgments in Civil
  and Commercial Matters (Reciprocal Enforcement) Ordinance (legacy Cap. 597):
  - Effective-date routing on 2024-01-29 (Cap. 645 vs. legacy Cap. 597, plus
    s. 5(1)(j) transitional fallback for pre-2024-01-29 exclusive choice-of-court
    agreements)
  - s. 5(1) & s. 7 exclusions (routing matrimonial/family to Cap. 639; excluding
    IP validity and invention/utility-model patent tortious infringement;
    preserving specified IP tort/contract damages)
  - s. 10 two-year registration window (Feb 29 -> Feb 28 clamping)
  - s. 18(3) punitive/exemplary damages exclusion with eligible statutory IP tort
    exception
  - ss. 13/21 setting-aside window (default 14 days) and s. 27 automatic stay
  - Strict CLI parser rejecting leading zeros, whitespace, and `-0`
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Litigation.MainlandJudgments

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover

/-! ## Statutory Constants -/

def ruleId : String := "cap645.mainland_judgments_enforcement"
def cutoff20240129 : YMD := { year := 2024, month := 1, day := 29 }
def firstAllowedDate : YMD := { year := 1900, month := 1, day := 1 }
def lastAllowedDate : YMD := { year := 2100, month := 12, day := 31 }
def registrationWindowYears : Nat := 2
def defaultSettingAsideDays : Nat := 14
def maxSettingAsideDays : Nat := 365
def maxAmountCents : Nat := 100000000000000

def cap645LeanTheorems : List String := [
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_regime_routes_by_effective_date",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_s5_1j_transitional_routes_to_legacy",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_matrimonial_routes_to_cap639",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_patent_invention_utility_model_excluded",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_ip_tort_damages_not_excluded",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_2024_eligible_without_excl_jur_and_non_monetary",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_legacy_requires_exclusive_jurisdiction_and_monetary",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_add_two_years_feb29_clamps_to_feb28",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_time_barred_iff_after_deadline",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_days_remaining_overdue_exact_and_partition",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_punitive_excluded_unless_eligible_cap645_ip_tort",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_punitive_conservation",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_enforceable_total_exact",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_s21_setting_aside_deadline_eq_add_days",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_s27_stay_blocks_enforcement_when_pending_or_open",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_s27_stay_lifts_after_deadline_when_not_pending",
  "HKRules.Rules.Litigation.MainlandJudgments.cap645_eligible_and_can_enforce_iff"
]

/-! ## Domain Types -/

inductive Regime where
  | cap645_2024
  | cap597_legacy
  deriving Repr, DecidableEq

def Regime.toSlug : Regime → String
  | .cap645_2024 => "cap645_2024_regime"
  | .cap597_legacy => "cap597_legacy_regime"

def isS51jTransitional (jd : YMD) (exclAgr : Bool) (exclDate? : Option YMD) : Bool :=
  match exclDate? with
  | some ad => decide (jd.toKey ≥ cutoff20240129.toKey) && exclAgr && decide (ad.toKey < cutoff20240129.toKey)
  | none => false

def regimeForJudgment (jd : YMD) (exclAgr : Bool) (exclDate? : Option YMD) : Regime :=
  if jd.toKey ≥ cutoff20240129.toKey && !(isS51jTransitional jd exclAgr exclDate?) then
    .cap645_2024
  else
    .cap597_legacy

inductive MatterCategory where
  | generalCivilCommercial
  | ipTortOrContractDamages
  | matrimonialFamily
  | insolvencyBankruptcy
  | successionEstate
  | excludedIpValidity
  | excludedIpPatentInventionOrUtilityModel
  | marinePollutionMaritimeLimitation
  | arbitrationValidityOrSettingAside
  | mentalIncapacityGuardianship
  | administrativeTaxCriminal
  deriving Repr, DecidableEq

def MatterCategory.toSlug : MatterCategory → String
  | .generalCivilCommercial => "general_civil_commercial"
  | .ipTortOrContractDamages => "ip_tort_or_contract_damages"
  | .matrimonialFamily => "matrimonial_family"
  | .insolvencyBankruptcy => "insolvency_bankruptcy"
  | .successionEstate => "succession_estate"
  | .excludedIpValidity => "excluded_ip_validity"
  | .excludedIpPatentInventionOrUtilityModel => "excluded_ip_patent_invention_or_utility_model"
  | .marinePollutionMaritimeLimitation => "marine_pollution_maritime_limitation"
  | .arbitrationValidityOrSettingAside => "arbitration_validity_or_setting_aside"
  | .mentalIncapacityGuardianship => "mental_incapacity_guardianship"
  | .administrativeTaxCriminal => "administrative_tax_criminal"

def parseMatterCategory : String → Option MatterCategory
  | "general_civil_commercial" => some .generalCivilCommercial
  | "ip_tort_or_contract_damages" => some .ipTortOrContractDamages
  | "matrimonial_family" => some .matrimonialFamily
  | "insolvency_bankruptcy" => some .insolvencyBankruptcy
  | "succession_estate" => some .successionEstate
  | "excluded_ip_validity" => some .excludedIpValidity
  | "excluded_ip_patent_invention_or_utility_model" => some .excludedIpPatentInventionOrUtilityModel
  | "marine_pollution_maritime_limitation" => some .marinePollutionMaritimeLimitation
  | "arbitration_validity_or_setting_aside" => some .arbitrationValidityOrSettingAside
  | "mental_incapacity_guardianship" => some .mentalIncapacityGuardianship
  | "administrative_tax_criminal" => some .administrativeTaxCriminal
  | _ => none

def MatterCategory.isExcluded : MatterCategory → Bool
  | .generalCivilCommercial => false
  | .ipTortOrContractDamages => false
  | _ => true

inductive ReliefType where
  | monetary
  | nonMonetary
  | both
  deriving Repr, DecidableEq

def ReliefType.toSlug : ReliefType → String
  | .monetary => "monetary"
  | .nonMonetary => "non_monetary"
  | .both => "both"

def parseReliefType : String → Option ReliefType
  | "monetary" => some .monetary
  | "non_monetary" => some .nonMonetary
  | "both" => some .both
  | _ => none

/-! ## Calendar Helper -/

def addYears (d : YMD) (years : Nat) : YMD :=
  let targetYear := d.year + years
  { year := targetYear, month := d.month, day := min d.day (daysInMonth targetYear d.month) }

/-! ## Evaluator Core -/

structure EvalInput where
  judgmentDate : YMD
  defaultOrEffectiveDate : YMD
  applicationDate : YMD
  matterCategory : MatterCategory
  reliefType : ReliefType
  exclusiveJurisdictionAgreement : Bool
  exclusiveAgreementDate : Option YMD
  compensatoryAmountCents : Nat
  punitiveAmountCents : Nat
  isIpTortStatutoryPunitive : Bool
  noticeServedDate : Option YMD
  settingAsidePeriodDays : Nat
  asOfDate : Option YMD
  settingAsideApplicationPending : Bool
  deriving Repr, DecidableEq

structure EvalResult where
  regime : Regime
  s51jTransitionalFallback : Bool
  alternativeOrdinance : Option String
  matterCategory : MatterCategory
  reliefType : ReliefType
  judgmentDate : YMD
  defaultOrEffectiveDate : YMD
  applicationDate : YMD
  exclusiveAgreementDate : Option YMD
  registrationDeadline : YMD
  registrationTimeBarred : Bool
  daysRemainingToRegister : Nat
  daysOverdueToRegister : Nat
  isExcludedMatter : Bool
  exclusiveJurisdictionRequired : Bool
  exclusiveJurisdictionSatisfied : Bool
  reliefTypeEligible : Bool
  eligibleForRegistration : Bool
  ineligibilityReasons : List String
  compensatoryAmountCents : Nat
  punitiveAmountCents : Nat
  isIpTortStatutoryPunitive : Bool
  punitiveDamagesAllowedS18 : Bool
  enforceableCompensatoryCents : Nat
  enforceablePunitiveCents : Nat
  excludedPunitiveCents : Nat
  enforceableTotalCents : Nat
  noticeServedDate : Option YMD
  settingAsidePeriodDays : Nat
  settingAsideDeadline : Option YMD
  asOfDate : Option YMD
  settingAsideWindowOpen : Option Bool
  settingAsideApplicationPending : Bool
  s27EnforcementStayActive : Bool
  s27StayReason : String
  canEnforceNow : Bool
  deriving Repr, DecidableEq

def buildIneligibilityReasons
    (isExcluded : Bool)
    (exclReq : Bool)
    (exclAgr : Bool)
    (reliefElig : Bool)
    (timeBarred : Bool) : List String :=
  (if isExcluded then ["excluded_matter_s5"] else []) ++
  (if exclReq && !exclAgr then ["legacy_cap597_missing_exclusive_jurisdiction"] else []) ++
  (if !reliefElig then ["legacy_cap597_non_monetary_relief"] else []) ++
  (if timeBarred then ["registration_time_barred_s10"] else [])

def evalCore (inp : EvalInput) : EvalResult :=
  let s51j := isS51jTransitional inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate
  let regime := regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate
  let isCap645 := regime == .cap645_2024
  let altOrd := if inp.matterCategory == .matrimonialFamily then some "Cap. 639" else none
  let isExcluded := inp.matterCategory.isExcluded
  let exclReq := !isCap645
  let exclSat := isCap645 || inp.exclusiveJurisdictionAgreement
  let reliefElig := isCap645 || (inp.reliefType == .monetary)
  let regDeadline := addYears inp.defaultOrEffectiveDate registrationWindowYears
  let timeBarred := decide (inp.applicationDate.toKey > regDeadline.toKey)
  let appNum := toDayNum inp.applicationDate
  let dlNum := toDayNum regDeadline
  let daysRemaining := if timeBarred then 0 else dlNum - appNum
  let daysOverdue := if timeBarred then appNum - dlNum else 0
  let reasons := buildIneligibilityReasons isExcluded exclReq inp.exclusiveJurisdictionAgreement reliefElig timeBarred
  let eligible := reasons.isEmpty
  let punitiveAllowed :=
    eligible && isCap645 && (inp.matterCategory == .ipTortOrContractDamages) && inp.isIpTortStatutoryPunitive
  let enfComp := if eligible then inp.compensatoryAmountCents else 0
  let enfPun := if punitiveAllowed then inp.punitiveAmountCents else 0
  let excPun := if punitiveAllowed then 0 else inp.punitiveAmountCents
  let enfTotal := enfComp + enfPun
  let saDeadline? := inp.noticeServedDate.map (fun d => addDays d inp.settingAsidePeriodDays)
  let saWindowOpen? : Option Bool :=
    match saDeadline?, inp.asOfDate with
    | some dl, some asOf => some (decide (asOf.toKey ≤ dl.toKey))
    | _, _ => none
  let (stayReason, stayActive) :=
    if !eligible then
      ("not_eligible_for_registration", false)
    else if inp.settingAsideApplicationPending then
      ("setting_aside_application_pending", true)
    else
      match inp.noticeServedDate, saWindowOpen? with
      | none, _ => ("awaiting_notice_of_registration", true)
      | some _, none => ("setting_aside_window_open", true)
      | some _, some true => ("setting_aside_window_open", true)
      | some _, some false => ("stay_lifted_enforceable", false)
  let canEnforce := eligible && !stayActive
  {
    regime := regime
    s51jTransitionalFallback := s51j
    alternativeOrdinance := altOrd
    matterCategory := inp.matterCategory
    reliefType := inp.reliefType
    judgmentDate := inp.judgmentDate
    defaultOrEffectiveDate := inp.defaultOrEffectiveDate
    applicationDate := inp.applicationDate
    exclusiveAgreementDate := inp.exclusiveAgreementDate
    registrationDeadline := regDeadline
    registrationTimeBarred := timeBarred
    daysRemainingToRegister := daysRemaining
    daysOverdueToRegister := daysOverdue
    isExcludedMatter := isExcluded
    exclusiveJurisdictionRequired := exclReq
    exclusiveJurisdictionSatisfied := exclSat
    reliefTypeEligible := reliefElig
    eligibleForRegistration := eligible
    ineligibilityReasons := reasons
    compensatoryAmountCents := inp.compensatoryAmountCents
    punitiveAmountCents := inp.punitiveAmountCents
    isIpTortStatutoryPunitive := inp.isIpTortStatutoryPunitive
    punitiveDamagesAllowedS18 := punitiveAllowed
    enforceableCompensatoryCents := enfComp
    enforceablePunitiveCents := enfPun
    excludedPunitiveCents := excPun
    enforceableTotalCents := enfTotal
    noticeServedDate := inp.noticeServedDate
    settingAsidePeriodDays := inp.settingAsidePeriodDays
    settingAsideDeadline := saDeadline?
    asOfDate := inp.asOfDate
    settingAsideWindowOpen := saWindowOpen?
    settingAsideApplicationPending := inp.settingAsideApplicationPending
    s27EnforcementStayActive := stayActive
    s27StayReason := stayReason
    canEnforceNow := canEnforce
  }

/-! ## General Property Theorems -/

theorem cap645_regime_routes_by_effective_date (jd : YMD) (exclAgr : Bool) (exclDate? : Option YMD) :
    regimeForJudgment jd exclAgr exclDate? =
      (if jd.toKey ≥ cutoff20240129.toKey && !(isS51jTransitional jd exclAgr exclDate?) then
        .cap645_2024
      else
        .cap597_legacy) := by
  rfl

theorem cap645_s5_1j_transitional_routes_to_legacy (inp : EvalInput) (ad : YMD)
    (hJd : inp.judgmentDate.toKey ≥ cutoff20240129.toKey)
    (hAgr : inp.exclusiveJurisdictionAgreement = true)
    (hDate : inp.exclusiveAgreementDate = some ad)
    (hOld : ad.toKey < cutoff20240129.toKey) :
    (evalCore inp).s51jTransitionalFallback = true ∧
      (evalCore inp).regime = .cap597_legacy ∧
      (evalCore inp).exclusiveJurisdictionRequired = true := by
  simp [evalCore, regimeForJudgment, isS51jTransitional, hJd, hAgr, hDate, hOld]

theorem cap645_matrimonial_routes_to_cap639 (inp : EvalInput)
    (h : inp.matterCategory = .matrimonialFamily) :
    (evalCore inp).alternativeOrdinance = some "Cap. 639" ∧
      (evalCore inp).isExcludedMatter = true ∧
      (evalCore inp).eligibleForRegistration = false := by
  simp [evalCore, buildIneligibilityReasons, h, MatterCategory.isExcluded]

theorem cap645_patent_invention_utility_model_excluded (inp : EvalInput)
    (h : inp.matterCategory = .excludedIpPatentInventionOrUtilityModel) :
    (evalCore inp).isExcludedMatter = true ∧
      (evalCore inp).eligibleForRegistration = false := by
  simp [evalCore, buildIneligibilityReasons, h, MatterCategory.isExcluded]

theorem cap645_ip_tort_damages_not_excluded (m : MatterCategory)
    (h : m = .ipTortOrContractDamages ∨ m = .generalCivilCommercial) :
    m.isExcluded = false := by
  rcases h with rfl | rfl <;> rfl

theorem cap645_2024_eligible_without_excl_jur_and_non_monetary (inp : EvalInput)
    (hCap : regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate = .cap645_2024)
    (hNotExcl : inp.matterCategory.isExcluded = false)
    (hTimely : inp.applicationDate.toKey ≤ (addYears inp.defaultOrEffectiveDate registrationWindowYears).toKey) :
    (evalCore inp).eligibleForRegistration = true ∧
      (evalCore inp).exclusiveJurisdictionRequired = false ∧
      (evalCore inp).reliefTypeEligible = true := by
  have hNotLate : ¬(inp.applicationDate.toKey > (addYears inp.defaultOrEffectiveDate registrationWindowYears).toKey) := by
    omega
  simp [evalCore, buildIneligibilityReasons, hCap, hNotExcl, hNotLate]

theorem cap645_legacy_requires_exclusive_jurisdiction_and_monetary (inp : EvalInput)
    (hLeg : regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate = .cap597_legacy)
    (hElig : (evalCore inp).eligibleForRegistration = true) :
    inp.exclusiveJurisdictionAgreement = true ∧
      inp.reliefType = .monetary ∧
      inp.matterCategory.isExcluded = false := by
  unfold evalCore buildIneligibilityReasons at hElig
  rw [hLeg] at hElig
  simp only [List.isEmpty_iff, List.append_eq_nil_iff] at hElig
  have hExcl : inp.matterCategory.isExcluded = false := by
    cases hx : inp.matterCategory.isExcluded <;> simp_all
  have hAgr : inp.exclusiveJurisdictionAgreement = true := by
    cases ha : inp.exclusiveJurisdictionAgreement <;> simp_all
  have hRel : inp.reliefType = .monetary := by
    cases hr : inp.reliefType <;> simp_all
  exact ⟨hAgr, hRel, hExcl⟩

theorem cap645_add_two_years_feb29_clamps_to_feb28 (y : Nat)
    (hLeap : isLeapYear y = true) :
    addYears { year := y, month := 2, day := 29 } 2 = { year := y + 2, month := 2, day := 28 } := by
  have hMod4 : y % 4 = 0 := by
    unfold isLeapYear at hLeap
    simp only [Bool.or_eq_true, Bool.and_eq_true, beq_iff_eq, bne_iff_ne] at hLeap
    rcases hLeap with ⟨h4, _⟩ | h400
    · exact h4
    · omega
  have hNotLeap2 : isLeapYear (y + 2) = false := by
    unfold isLeapYear
    have h2 : (y + 2) % 4 ≠ 0 := by omega
    have h400 : (y + 2) % 400 ≠ 0 := by omega
    simp [h2, h400]
  simp [addYears, daysInMonth, hNotLeap2]

theorem cap645_time_barred_iff_after_deadline (inp : EvalInput) :
    (evalCore inp).registrationTimeBarred =
      decide (inp.applicationDate.toKey > (addYears inp.defaultOrEffectiveDate 2).toKey) := by
  rfl

theorem cap645_days_remaining_overdue_exact_and_partition (inp : EvalInput) :
    let r := evalCore inp
    let dl := addYears inp.defaultOrEffectiveDate registrationWindowYears
    (r.registrationTimeBarred = true →
      r.daysRemainingToRegister = 0 ∧ r.daysOverdueToRegister = toDayNum inp.applicationDate - toDayNum dl) ∧
    (r.registrationTimeBarred = false →
      r.daysOverdueToRegister = 0 ∧ r.daysRemainingToRegister = toDayNum dl - toDayNum inp.applicationDate) := by
  simp only [evalCore]
  constructor <;> intro h <;> simp [h]

theorem cap645_punitive_excluded_unless_eligible_cap645_ip_tort (inp : EvalInput)
    (h : (evalCore inp).eligibleForRegistration = false ∨
      regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate = .cap597_legacy ∨
      inp.matterCategory ≠ .ipTortOrContractDamages ∨
      inp.isIpTortStatutoryPunitive = false) :
    (evalCore inp).enforceablePunitiveCents = 0 ∧
      (evalCore inp).punitiveDamagesAllowedS18 = false := by
  rcases h with hInelig | hLeg | hNotIp | hNoFlag
  · simp only [evalCore] at hInelig ⊢
    simp [hInelig]
  · simp [evalCore, hLeg]
  · simp [evalCore, hNotIp]
  · simp [evalCore, hNoFlag]

theorem cap645_punitive_conservation (inp : EvalInput) :
    (evalCore inp).enforceablePunitiveCents + (evalCore inp).excludedPunitiveCents =
      inp.punitiveAmountCents := by
  simp only [evalCore]
  by_cases hp :
      ((buildIneligibilityReasons inp.matterCategory.isExcluded
          (!(regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate == .cap645_2024))
          inp.exclusiveJurisdictionAgreement
          ((regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate == .cap645_2024) || (inp.reliefType == .monetary))
          (decide (inp.applicationDate.toKey > (addYears inp.defaultOrEffectiveDate registrationWindowYears).toKey))).isEmpty &&
        (regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate == .cap645_2024) &&
        (inp.matterCategory == .ipTortOrContractDamages) &&
        inp.isIpTortStatutoryPunitive) = true
  · simp [hp]
  · simp [hp]

theorem cap645_enforceable_total_exact (inp : EvalInput) :
    (evalCore inp).enforceableTotalCents =
        (evalCore inp).enforceableCompensatoryCents + (evalCore inp).enforceablePunitiveCents ∧
      ((evalCore inp).eligibleForRegistration = false → (evalCore inp).enforceableTotalCents = 0) := by
  constructor
  · rfl
  · intro h
    simp only [evalCore] at h ⊢
    simp [h]

theorem cap645_s21_setting_aside_deadline_eq_add_days (inp : EvalInput) (n : YMD)
    (hN : inp.noticeServedDate = some n) :
    (evalCore inp).settingAsideDeadline = some (addDays n inp.settingAsidePeriodDays) := by
  simp [evalCore, hN]

theorem cap645_s27_stay_blocks_enforcement_when_pending_or_open (inp : EvalInput)
    (h : (evalCore inp).settingAsideApplicationPending = true ∨
      (evalCore inp).settingAsideWindowOpen = some true) :
    (evalCore inp).canEnforceNow = false := by
  rcases h with hPend | hOpen
  · simp only [evalCore] at hPend ⊢
    by_cases hElig : (buildIneligibilityReasons inp.matterCategory.isExcluded
        (!(regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate == .cap645_2024))
        inp.exclusiveJurisdictionAgreement
        ((regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate == .cap645_2024) || (inp.reliefType == .monetary))
        (decide (inp.applicationDate.toKey > (addYears inp.defaultOrEffectiveDate registrationWindowYears).toKey))).isEmpty = true
    · simp [hElig, hPend]
    · simp [hElig]
  · simp only [evalCore] at hOpen ⊢
    cases hN : inp.noticeServedDate with
    | none => simp [hN] at hOpen
    | some _ =>
      rw [hN] at hOpen
      cases hA : inp.asOfDate with
      | none => simp [hA] at hOpen
      | some _ =>
        rw [hA] at hOpen
        simp only [Option.map_some, Option.some.injEq] at hOpen
        by_cases hElig : (buildIneligibilityReasons inp.matterCategory.isExcluded
            (!(regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate == .cap645_2024))
            inp.exclusiveJurisdictionAgreement
            ((regimeForJudgment inp.judgmentDate inp.exclusiveJurisdictionAgreement inp.exclusiveAgreementDate == .cap645_2024) || (inp.reliefType == .monetary))
            (decide (inp.applicationDate.toKey > (addYears inp.defaultOrEffectiveDate registrationWindowYears).toKey))).isEmpty = true
        · cases inp.settingAsideApplicationPending <;> simp [hElig, hOpen]
        · simp [hElig]

theorem cap645_s27_stay_lifts_after_deadline_when_not_pending (inp : EvalInput) (n a : YMD)
    (hElig : (evalCore inp).eligibleForRegistration = true)
    (hPend : inp.settingAsideApplicationPending = false)
    (hN : inp.noticeServedDate = some n)
    (hA : inp.asOfDate = some a)
    (hAfter : a.toKey > (addDays n inp.settingAsidePeriodDays).toKey) :
    (evalCore inp).s27EnforcementStayActive = false ∧
      (evalCore inp).s27StayReason = "stay_lifted_enforceable" ∧
      (evalCore inp).canEnforceNow = true := by
  have hNotLe : ¬(a.toKey ≤ (addDays n inp.settingAsidePeriodDays).toKey) := by omega
  simp only [evalCore] at hElig ⊢
  simp [hElig, hPend, hN, hA, hNotLe]

theorem cap645_eligible_and_can_enforce_iff (inp : EvalInput) :
    (evalCore inp).canEnforceNow = true ↔
      (evalCore inp).eligibleForRegistration = true ∧ (evalCore inp).s27EnforcementStayActive = false := by
  simp [evalCore, Bool.and_eq_true]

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
      return { year := y, month := m, day := d }
    | _, _, _ => throw s!"{field} could not be parsed."
  | _ => throw s!"{field} must use strict YYYY-MM-DD."

private def parseOptIsoStrict (field : String) (s : String) : Except String (Option YMD) :=
  if s == "-" then .ok none else (parseIsoStrict field s).map some

private def parseOptNatBounded (field : String) (s : String) (lo hi fallback : Nat) : Except String Nat :=
  if s == "-" then .ok fallback else parseNatBounded field s lo hi

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptYmd : Option YMD → String
  | some d => jStr d.toISO
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

def resultToJson (r : EvalResult) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr ruleId),
    ("regime_applied", jStr r.regime.toSlug),
    ("s5_1j_transitional_fallback", jBool r.s51jTransitionalFallback),
    ("alternative_ordinance", jOptStr r.alternativeOrdinance),
    ("matter_category", jStr r.matterCategory.toSlug),
    ("relief_type", jStr r.reliefType.toSlug),
    ("judgment_date", jStr r.judgmentDate.toISO),
    ("default_or_effective_date", jStr r.defaultOrEffectiveDate.toISO),
    ("application_date", jStr r.applicationDate.toISO),
    ("exclusive_agreement_date", jOptYmd r.exclusiveAgreementDate),
    ("registration_deadline", jStr r.registrationDeadline.toISO),
    ("registration_time_barred", jBool r.registrationTimeBarred),
    ("days_remaining_to_register", jNat r.daysRemainingToRegister),
    ("days_overdue_to_register", jNat r.daysOverdueToRegister),
    ("is_excluded_matter", jBool r.isExcludedMatter),
    ("exclusive_jurisdiction_required", jBool r.exclusiveJurisdictionRequired),
    ("exclusive_jurisdiction_satisfied", jBool r.exclusiveJurisdictionSatisfied),
    ("relief_type_eligible", jBool r.reliefTypeEligible),
    ("eligible_for_registration", jBool r.eligibleForRegistration),
    ("ineligibility_reasons", jArr (r.ineligibilityReasons.map jStr)),
    ("compensatory_amount_cents", jNat r.compensatoryAmountCents),
    ("punitive_amount_cents", jNat r.punitiveAmountCents),
    ("is_ip_tort_statutory_punitive", jBool r.isIpTortStatutoryPunitive),
    ("punitive_damages_allowed_s18", jBool r.punitiveDamagesAllowedS18),
    ("enforceable_compensatory_cents", jNat r.enforceableCompensatoryCents),
    ("enforceable_punitive_cents", jNat r.enforceablePunitiveCents),
    ("excluded_punitive_cents", jNat r.excludedPunitiveCents),
    ("enforceable_total_cents", jNat r.enforceableTotalCents),
    ("notice_served_date", jOptYmd r.noticeServedDate),
    ("setting_aside_period_days", jNat r.settingAsidePeriodDays),
    ("setting_aside_deadline", jOptYmd r.settingAsideDeadline),
    ("as_of_date", jOptYmd r.asOfDate),
    ("setting_aside_window_open", jOptBool r.settingAsideWindowOpen),
    ("setting_aside_application_pending", jBool r.settingAsideApplicationPending),
    ("s27_enforcement_stay_active", jBool r.s27EnforcementStayActive),
    ("s27_stay_reason", jStr r.s27StayReason),
    ("can_enforce_now", jBool r.canEnforceNow),
    ("verification_tier", jStr VerificationTier.tier3Lean4Proved.toSlug),
    ("lean_theorems", jArr (cap645LeanTheorems.map jStr))
  ]

def evalCap645Cli (args : List String) : Except String String :=
  match args with
  | [jdStr, defStr, appStr, catStr, relStr, exclStr, exclDateStr, compStr, punStr, ipPunStr, noticeStr, saDaysStr, asOfStr, pendStr] => do
    let jd ← parseIsoStrict "judgment_date" jdStr
    let defDate ← parseIsoStrict "default_or_effective_date" defStr
    let appDate ← parseIsoStrict "application_date" appStr
    let cat ← match parseMatterCategory catStr with
      | some c => .ok c
      | none => .error s!"Invalid matter_category: {catStr}"
    let rel ← match parseReliefType relStr with
      | some r => .ok r
      | none => .error s!"Invalid relief_type: {relStr}"
    let excl ← parseBoolStrict "exclusive_jurisdiction_agreement" exclStr
    let exclDate? ← parseOptIsoStrict "exclusive_agreement_date" exclDateStr
    let comp ← parseNatBounded "compensatory_amount_cents" compStr 0 maxAmountCents
    let pun ← parseNatBounded "punitive_amount_cents" punStr 0 maxAmountCents
    let ipPun ← parseBoolStrict "is_ip_tort_statutory_punitive" ipPunStr
    let notice? ← parseOptIsoStrict "notice_served_date" noticeStr
    let saDays ← parseOptNatBounded "setting_aside_period_days" saDaysStr 1 maxSettingAsideDays defaultSettingAsideDays
    let asOf? ← parseOptIsoStrict "as_of_date" asOfStr
    let pending ← parseBoolStrict "setting_aside_application_pending" pendStr
    match exclDate? with
    | some ad =>
      if !excl then
        throw "exclusive_agreement_date requires exclusive_jurisdiction_agreement: true."
      if ad.toKey > jd.toKey then
        throw "exclusive_agreement_date cannot be after judgment_date."
    | none => pure ()
    if defDate.toKey < jd.toKey then
      throw "default_or_effective_date cannot precede judgment_date."
    if appDate.toKey < defDate.toKey then
      throw "application_date cannot precede default_or_effective_date."
    match notice?, asOf? with
    | none, some _ =>
      throw "as_of_date requires notice_served_date."
    | some n, some a =>
      if n.toKey < appDate.toKey then
        throw "notice_served_date cannot precede application_date."
      if a.toKey < n.toKey then
        throw "as_of_date cannot precede notice_served_date."
    | some n, none =>
      if n.toKey < appDate.toKey then
        throw "notice_served_date cannot precede application_date."
    | none, none => pure ()
    let r := evalCore {
      judgmentDate := jd
      defaultOrEffectiveDate := defDate
      applicationDate := appDate
      matterCategory := cat
      reliefType := rel
      exclusiveJurisdictionAgreement := excl
      exclusiveAgreementDate := exclDate?
      compensatoryAmountCents := comp
      punitiveAmountCents := pun
      isIpTortStatutoryPunitive := ipPun
      noticeServedDate := notice?
      settingAsidePeriodDays := saDays
      asOfDate := asOf?
      settingAsideApplicationPending := pending
    }
    return resultToJson r
  | _ =>
    .error "Usage: hk-rules cap645-mainland-judgments <judgment_date> <default_or_effective_date> <application_date> <matter_category> <relief_type> <exclusive_jurisdiction> <exclusive_agreement_date|-> <compensatory_cents> <punitive_cents> <is_ip_tort_punitive> <notice_served_date|-> <setting_aside_days|-> <as_of_date|-> <setting_aside_pending>"

private def runCap645Cli (args : List String) : IO UInt32 := do
  match evalCap645Cli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap645-mainland-judgments", runCap645Cli)
]

end HKRules.Rules.Litigation.MainlandJudgments
