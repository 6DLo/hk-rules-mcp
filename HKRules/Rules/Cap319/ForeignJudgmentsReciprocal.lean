/-
  HKRules.Rules.Cap319.ForeignJudgmentsReciprocal
  Clean-room formalization of:
  - Foreign Judgments (Reciprocal Enforcement) Ordinance (Cap. 319)
    * Enacted Ord. No. 13 of 1960 (commenced 1960-05-06)
    * Statute Law (Miscellaneous Provisions) Ordinance 2026 (Ord. No. 11 of 2026,
      gazetted 2026-11-27): repeals obsolete s. 9 and Cap. 319B; preserves Cap. 319A
  - Foreign Judgments (Reciprocal Enforcement) Order (Cap. 319A):
    * Schedule 1 (8): Australia, Bermuda, Brunei, India, Malaysia, New Zealand, Singapore, Sri Lanka
    * Schedule 2 (7): Austria, Belgium, France, Germany, Israel, Italy, Netherlands
  - s. 2(2) excluded in personam matters & s. 3(2) final money judgment / tax-penalty exclusions
  - s. 4(1) 6-year registration window (from judgment or last appeal judgment), Feb 29 clamping,
    provisos (wholly satisfied / not enforceable in origin), ss. 4(4)-(6) part-satisfaction,
    tax/penalty severance, foreign accrued interest, and registration costs
  - s. 6(1)(a)(i)-(vi) mandatory setting-aside grounds, s. 6(2) deemed jurisdiction, s. 6(3)
    overrides (immovable outside origin, dispute-settlement agreement, immunity)
  - s. 6(1)(b) discretionary res judicata ground & s. 7(1) appeal pending/intended stay
  - s. 8 exclusive statutory route bar on common-law debt actions
  - RHC (Cap. 4A) Order 71 r. 9 default 14-day setting-aside window for service in Hong Kong
  - Contrast with Cap. 645 (Mainland, 2024-01-29 / legacy Cap. 597) & common law (Cap. 347 s. 4)

  Exact integer arithmetic; pure Lean 4.36.0 formalization with zero external dependencies.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap319.ForeignJudgmentsReciprocal

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum)

def cap319RuleId : String :=
  "litigation.cap319.foreign_judgments_reciprocal"

def cap319VerificationTier : String :=
  "tier3_lean4_proved"

def cap319CommencementCutoff : YMD := { year := 1960, month := 5, day := 6 }
def ord11_2026Cutoff : YMD := { year := 2026, month := 11, day := 27 }
def cap645Cutoff : YMD := { year := 2024, month := 1, day := 29 }

def registrationWindowYears : Nat := 6
def defaultSettingAsideDays : Nat := 14
def maxSettingAsideDays : Nat := 365
def maxAmountCentsBound : Nat := 100000000000000
def cap645WindowYears : Nat := 2
def commonLawLimitationYears : Nat := 6
def cap645SettingAsideDefaultDays : Nat := 14
def hkJudgmentOuterLimitYears : Nat := 12

def cap319LeanTheorems : List String := [
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319a_designated_count_exact",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319a_schedules_disjoint_and_partition",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_regime_routes_2026_adaptation",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_mainland_routes_to_cap645_or_cap597",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_non_designated_routes_common_law_and_not_barred_s8",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_add_six_years_feb29_clamps_to_feb28",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_time_barred_iff_after_deadline",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_days_remaining_overdue_partition",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_s6_3_overrides_s6_2_deeming",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_amount_conservation",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_enforceable_total_exact",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_must_set_aside_blocks_enforcement",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_eligible_and_can_enforce_iff",
  "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_s8_bars_common_law_when_scope_applies"
]

inductive Jurisdiction where
  | australia
  | bermuda
  | brunei
  | india
  | malaysia
  | newZealand
  | singapore
  | sriLanka
  | austria
  | belgium
  | france
  | germany
  | israel
  | italy
  | netherlands
  | mainlandChina
  | unitedKingdom
  | unitedStates
  | japan
  | canada
  | otherNonDesignated
  deriving Repr, DecidableEq

def Jurisdiction.toSlug : Jurisdiction → String
  | .australia => "australia"
  | .bermuda => "bermuda"
  | .brunei => "brunei"
  | .india => "india"
  | .malaysia => "malaysia"
  | .newZealand => "new_zealand"
  | .singapore => "singapore"
  | .sriLanka => "sri_lanka"
  | .austria => "austria"
  | .belgium => "belgium"
  | .france => "france"
  | .germany => "germany"
  | .israel => "israel"
  | .italy => "italy"
  | .netherlands => "netherlands"
  | .mainlandChina => "mainland_china"
  | .unitedKingdom => "united_kingdom"
  | .unitedStates => "united_states"
  | .japan => "japan"
  | .canada => "canada"
  | .otherNonDesignated => "other_non_designated"

def parseJurisdiction (s : String) : Option Jurisdiction :=
  match s with
  | "australia" => some .australia
  | "bermuda" => some .bermuda
  | "brunei" => some .brunei
  | "india" => some .india
  | "malaysia" => some .malaysia
  | "new_zealand" => some .newZealand
  | "singapore" => some .singapore
  | "sri_lanka" => some .sriLanka
  | "austria" => some .austria
  | "belgium" => some .belgium
  | "france" => some .france
  | "germany" => some .germany
  | "israel" => some .israel
  | "italy" => some .italy
  | "netherlands" => some .netherlands
  | "mainland_china" => some .mainlandChina
  | "united_kingdom" => some .unitedKingdom
  | "united_states" => some .unitedStates
  | "japan" => some .japan
  | "canada" => some .canada
  | "other_non_designated" => some .otherNonDesignated
  | _ => none

def schedule1Jurisdictions : List Jurisdiction := [
  .australia, .bermuda, .brunei, .india, .malaysia, .newZealand, .singapore, .sriLanka
]

def schedule2Jurisdictions : List Jurisdiction := [
  .austria, .belgium, .france, .germany, .israel, .italy, .netherlands
]

def allDesignatedJurisdictions : List Jurisdiction :=
  schedule1Jurisdictions ++ schedule2Jurisdictions

def isSchedule1 (j : Jurisdiction) : Bool :=
  match j with
  | .australia | .bermuda | .brunei | .india
  | .malaysia | .newZealand | .singapore | .sriLanka => true
  | _ => false

def isSchedule2 (j : Jurisdiction) : Bool :=
  match j with
  | .austria | .belgium | .france | .germany
  | .israel | .italy | .netherlands => true
  | _ => false

def isDesignated (j : Jurisdiction) : Bool :=
  isSchedule1 j || isSchedule2 j

def scheduleSlug (j : Jurisdiction) : String :=
  if isSchedule1 j then "schedule_1_commonwealth"
  else if isSchedule2 j then "schedule_2_foreign"
  else "none"

def enforcementTrack (j : Jurisdiction) (jDate : YMD) : String :=
  if isDesignated j then "cap319_statutory_registration"
  else if j == .mainlandChina then
    if cap645Cutoff.toKey ≤ jDate.toKey then "cap645_mainland_regime"
    else "cap597_legacy_mainland_regime"
  else "common_law_action_on_debt"

def regimePeriod (appDate : YMD) : String :=
  if ord11_2026Cutoff.toKey ≤ appDate.toKey then "cap319_post_ord11_2026_adapted"
  else "cap319_pre_ord11_2026"

def statutoryCitation (j : Jurisdiction) (jDate : YMD) : String :=
  if isSchedule1 j then "Cap. 319 ss. 2-4, 6-8; Cap. 319A Sch. 1; RHC (Cap. 4A) O. 71 r. 9"
  else if isSchedule2 j then "Cap. 319 ss. 2-4, 6-8; Cap. 319A Sch. 2; RHC (Cap. 4A) O. 71 r. 9"
  else if j == .mainlandChina then
    if cap645Cutoff.toKey ≤ jDate.toKey then
      "Cap. 645 (Mainland reciprocal enforcement; outside Cap. 319)"
    else
      "Cap. 597 (legacy Mainland regime; outside Cap. 319)"
  else
    "Common law debt action; Cap. 347 s. 4 (6y) & s. 4(4) (12y outer)"

inductive JurisBasis where
  | none
  | s62aiVoluntary
  | s62aiiPlaintiff
  | s62aiiiPriorAgreement
  | s62aivResident
  | s62avOfficeTxn
  | s62bImmovableInRem
  | s62cOtherHk
  deriving Repr, DecidableEq

def JurisBasis.toSlug : JurisBasis → String
  | .none => "none"
  | .s62aiVoluntary => "s6_2a_i_voluntary_appearance"
  | .s62aiiPlaintiff => "s6_2a_ii_plaintiff_or_counterclaim"
  | .s62aiiiPriorAgreement => "s6_2a_iii_prior_agreement"
  | .s62aivResident => "s6_2a_iv_resident_or_principal_place"
  | .s62avOfficeTxn => "s6_2a_v_office_transaction"
  | .s62bImmovableInRem => "s6_2b_immovable_or_in_rem_situated"
  | .s62cOtherHk => "s6_2c_other_hk_recognized"

def parseJurisBasis (s : String) : Option JurisBasis :=
  match s with
  | "none" => some .none
  | "s6_2a_i_voluntary_appearance" => some .s62aiVoluntary
  | "s6_2a_ii_plaintiff_or_counterclaim" => some .s62aiiPlaintiff
  | "s6_2a_iii_prior_agreement" => some .s62aiiiPriorAgreement
  | "s6_2a_iv_resident_or_principal_place" => some .s62aivResident
  | "s6_2a_v_office_transaction" => some .s62avOfficeTxn
  | "s6_2b_immovable_or_in_rem_situated" => some .s62bImmovableInRem
  | "s6_2c_other_hk_recognized" => some .s62cOtherHk
  | _ => none

inductive S63Exception where
  | none
  | immovableOutside
  | contraryToAgreement
  | sovereignImmunity
  deriving Repr, DecidableEq

def S63Exception.toSlug : S63Exception → String
  | .none => "none"
  | .immovableOutside => "s6_3a_immovable_outside_origin"
  | .contraryToAgreement => "s6_3b_contrary_to_dispute_agreement"
  | .sovereignImmunity => "s6_3c_sovereign_diplomatic_immunity"

def parseS63Exception (s : String) : Option S63Exception :=
  match s with
  | "none" => some .none
  | "s6_3a_immovable_outside_origin" => some .immovableOutside
  | "s6_3b_contrary_to_dispute_agreement" => some .contraryToAgreement
  | "s6_3c_sovereign_diplomatic_immunity" => some .sovereignImmunity
  | _ => none

/-- Add `deltaYears` to `d`, clamping Feb 29 to Feb 28 in non-leap years. -/
def addYearsClamped (d : YMD) (deltaYears : Nat) : YMD :=
  let y := d.year + deltaYears
  let maxDay := daysInMonth y d.month
  { year := y, month := d.month, day := Nat.min d.day maxDay }

def registrationDeadline (anchor : YMD) : YMD :=
  addYearsClamped anchor registrationWindowYears

def isTimeBarred (anchor app : YMD) : Bool :=
  decide ((registrationDeadline anchor).toKey < app.toKey)

def daysRemaining (anchor app : YMD) : Nat :=
  if isTimeBarred anchor app then 0
  else toDayNum (registrationDeadline anchor) - toDayNum app

def daysOverdue (anchor app : YMD) : Nat :=
  if isTimeBarred anchor app then toDayNum app - toDayNum (registrationDeadline anchor)
  else 0

def scopeApplies (j : Jurisdiction) (isSup isFin isCiv isExclInP isTax isMon : Bool) : Bool :=
  isDesignated j && isSup && isFin && isCiv && (!isExclInP) && isMon && (!isTax)

def registrablePrincipal (orig tax : Nat) (isTax : Bool) : Nat :=
  if isTax then 0 else orig - tax

def balanceRemaining (orig tax sat : Nat) (isTax whollySat : Bool) : Nat :=
  if whollySat then 0 else registrablePrincipal orig tax isTax - sat

def excludedOriginal (orig tax sat : Nat) (isTax whollySat : Bool) : Nat :=
  orig - balanceRemaining orig tax sat isTax whollySat

def totalEnforceable (elig mustSA : Bool) (bal intr costs : Nat) : Nat :=
  let p := if elig && !mustSA then bal else 0
  let i := if elig && !mustSA then intr else 0
  let c := if elig && !mustSA then costs else 0
  p + i + c

def deemedJurisdictionS62 (basis : JurisBasis) (exc : S63Exception) : Bool :=
  match basis, exc with
  | .none, _ => false
  | _, .none => true
  | _, .immovableOutside => false
  | .s62aivResident, .contraryToAgreement => false
  | .s62avOfficeTxn, .contraryToAgreement => false
  | .s62bImmovableInRem, .contraryToAgreement => false
  | _, .contraryToAgreement => true
  | .s62aiVoluntary, .sovereignImmunity => true
  | .s62aiiPlaintiff, .sovereignImmunity => true
  | .s62aiiiPriorAgreement, .sovereignImmunity => true
  | _, .sovereignImmunity => false

def canEnforce (elig mustSA stayActive : Bool) : Bool :=
  elig && (!mustSA) && (!stayActive)

/-! ## Universal Kernel Theorems -/

theorem cap319a_designated_count_exact :
    allDesignatedJurisdictions.length = 15 ∧
      schedule1Jurisdictions.length = 8 ∧
      schedule2Jurisdictions.length = 7 := by
  decide

theorem cap319a_schedules_disjoint_and_partition (j : Jurisdiction) :
    (isDesignated j = true ↔ (isSchedule1 j = true ∨ isSchedule2 j = true)) ∧
      ¬(isSchedule1 j = true ∧ isSchedule2 j = true) := by
  cases j <;> simp [isDesignated, isSchedule1, isSchedule2]

theorem cap319_regime_routes_2026_adaptation (d : YMD) :
    regimePeriod d = "cap319_post_ord11_2026_adapted" ↔ ord11_2026Cutoff.toKey ≤ d.toKey := by
  unfold regimePeriod
  by_cases h : ord11_2026Cutoff.toKey ≤ d.toKey
  · simp [h]
  · simp [h]

theorem cap319_mainland_routes_to_cap645_or_cap597 (jDate : YMD) :
    enforcementTrack .mainlandChina jDate =
        (if cap645Cutoff.toKey ≤ jDate.toKey then "cap645_mainland_regime"
         else "cap597_legacy_mainland_regime") ∧
      isDesignated .mainlandChina = false := by
  simp [enforcementTrack, isDesignated, isSchedule1, isSchedule2]

theorem cap319_non_designated_routes_common_law_and_not_barred_s8
    (j : Jurisdiction) (jDate : YMD) (sup fin civ excl tax mon : Bool)
    (hNon : isDesignated j = false)
    (hNotMl : j ≠ .mainlandChina) :
    enforcementTrack j jDate = "common_law_action_on_debt" ∧
      scopeApplies j sup fin civ excl tax mon = false := by
  have hNe : (j == .mainlandChina) = false := by
    cases hEq : (j == .mainlandChina) with
    | false => rfl
    | true => exact absurd (eq_of_beq hEq) hNotMl
  simp [enforcementTrack, scopeApplies, hNon, hNe]

theorem cap319_add_six_years_feb29_clamps_to_feb28 (y : Nat)
    (hNonLeap : isLeapYear (y + 6) = false) :
    addYearsClamped { year := y, month := 2, day := 29 } 6 =
      { year := y + 6, month := 2, day := 28 } := by
  simp [addYearsClamped, daysInMonth, hNonLeap]

theorem cap319_time_barred_iff_after_deadline (anchor app : YMD) :
    isTimeBarred anchor app = true ↔ (addYearsClamped anchor 6).toKey < app.toKey := by
  unfold isTimeBarred registrationDeadline registrationWindowYears
  exact decide_eq_true_iff

theorem cap319_days_remaining_overdue_partition (anchor app : YMD) :
    (isTimeBarred anchor app = true → daysRemaining anchor app = 0) ∧
      (isTimeBarred anchor app = false → daysOverdue anchor app = 0) := by
  constructor <;> intro h <;> simp [daysRemaining, daysOverdue, h]

theorem cap319_s6_3_overrides_s6_2_deeming (basis : JurisBasis) :
    deemedJurisdictionS62 basis .immovableOutside = false ∧
      deemedJurisdictionS62 .s62aivResident .contraryToAgreement = false ∧
      deemedJurisdictionS62 .s62avOfficeTxn .contraryToAgreement = false ∧
      deemedJurisdictionS62 .s62bImmovableInRem .contraryToAgreement = false ∧
      deemedJurisdictionS62 .s62aiVoluntary .contraryToAgreement = true ∧
      deemedJurisdictionS62 .s62aiiPlaintiff .contraryToAgreement = true ∧
      deemedJurisdictionS62 .s62aiiiPriorAgreement .contraryToAgreement = true ∧
      deemedJurisdictionS62 .s62cOtherHk .contraryToAgreement = true ∧
      deemedJurisdictionS62 .s62aiVoluntary .sovereignImmunity = true ∧
      deemedJurisdictionS62 .s62aiiPlaintiff .sovereignImmunity = true ∧
      deemedJurisdictionS62 .s62aiiiPriorAgreement .sovereignImmunity = true ∧
      deemedJurisdictionS62 .s62aivResident .sovereignImmunity = false := by
  cases basis <;> simp [deemedJurisdictionS62]

theorem cap319_amount_conservation (orig tax sat : Nat) (isTax whollySat : Bool) :
    balanceRemaining orig tax sat isTax whollySat +
      excludedOriginal orig tax sat isTax whollySat = orig := by
  unfold excludedOriginal balanceRemaining registrablePrincipal
  cases whollySat <;> cases isTax <;> simp <;> omega

theorem cap319_enforceable_total_exact (elig mustSA : Bool) (bal intr costs : Nat) :
    totalEnforceable elig mustSA bal intr costs =
      (if elig && !mustSA then bal else 0) +
      (if elig && !mustSA then intr else 0) +
      (if elig && !mustSA then costs else 0) := by
  rfl

theorem cap319_must_set_aside_blocks_enforcement (elig mustSA stayActive : Bool)
    (hSA : mustSA = true) :
    canEnforce elig mustSA stayActive = false := by
  simp [canEnforce, hSA]

theorem cap319_eligible_and_can_enforce_iff (elig mustSA stayActive : Bool) :
    canEnforce elig mustSA stayActive = true ↔
      (elig = true ∧ mustSA = false ∧ stayActive = false) := by
  cases elig <;> cases mustSA <;> cases stayActive <;> simp [canEnforce]

theorem cap319_s8_bars_common_law_when_scope_applies
    (j : Jurisdiction) (sup fin civ excl tax mon : Bool)
    (hScope : scopeApplies j sup fin civ excl tax mon = true) :
    isDesignated j = true := by
  unfold scopeApplies at hScope
  cases hDes : isDesignated j <;> simp [hDes] at hScope ⊢

/-! ## Deterministic CLI Harness -/

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

private def jOptBool : Option Bool → String
  | some b => jBool b
  | none => "null"

private def parseBoolStrict (name s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"Invalid boolean for {name}: {s}"

private def parseBoolDefault (name s : String) (dflt : Bool) : Except String Bool :=
  if s == "" then .ok dflt else parseBoolStrict name s

private def parseIsoStrict (name s : String) : Except String YMD :=
  if s.length != 10 then
    .error s!"{name} must be canonical YYYY-MM-DD"
  else
    match parseISO s with
    | some d => if d.toISO == s then .ok d else .error s!"{name} must be canonical YYYY-MM-DD"
    | none => .error s!"Invalid ISO date for {name}: {s}"

private def parseIsoOpt (name s : String) : Except String (Option YMD) :=
  if s == "" then .ok none else do
    let d ← parseIsoStrict name s
    .ok (some d)

private def parseNatDefault (name s : String) (lo hi dflt : Nat) : Except String Nat :=
  if s == "" then
    .ok dflt
  else
    match String.toNat? s with
    | none => .error s!"Invalid integer for {name}: {s}"
    | some n =>
      if n < lo || n > hi then .error s!"{name} out of range [{lo}, {hi}]"
      else .ok n

private def evalCap319Cli (args : List String) : Except String String := do
  let [
    originStr, jDateStr, lastAppealStr, appDateStr,
    supStr, finStr, civStr, exclInPStr, taxStr, monStr,
    whollySatStr, enfOriginStr, appealPendingStr,
    origAmtStr, taxAmtStr, satAmtStr, intrAmtStr, costsAmtStr,
    s6NotAppStr, s6BasisStr, s63ExcStr, s6NoNoticeStr, s6FraudStr, s6PubPolStr, s6NotVestStr, s6PriorStr,
    noticeStr, saDaysStr, asOfStr, saPendingStr
  ] := args
    | .error "Expected 30 positional arguments"

  let origin ← match parseJurisdiction originStr with
    | some j => .ok j
    | none => .error s!"Invalid origin_jurisdiction: {originStr}"
  let jDate ← parseIsoStrict "judgment_date" jDateStr
  let appDate ← parseIsoStrict "application_date" appDateStr
  let lastAppeal? ← parseIsoOpt "last_appeal_judgment_date" lastAppealStr

  if jDate.toKey < cap319CommencementCutoff.toKey then
    .error s!"judgment_date {jDate.toISO} precedes Cap. 319 commencement {cap319CommencementCutoff.toISO}"
  if appDate.toKey < jDate.toKey then
    .error "application_date cannot precede judgment_date"
  match lastAppeal? with
  | none => pure ()
  | some lad =>
    if lad.toKey < jDate.toKey then
      .error "last_appeal_judgment_date cannot precede judgment_date"
    if appDate.toKey < lad.toKey then
      .error "last_appeal_judgment_date cannot follow application_date"

  let isSup ← parseBoolStrict "is_designated_superior_court" supStr
  let isFin ← parseBoolStrict "is_final_and_conclusive" finStr
  let isCiv ← parseBoolStrict "is_civil_or_criminal_compensation" civStr
  let isExclInP ← parseBoolStrict "is_excluded_in_personam_category" exclInPStr
  let isTax ← parseBoolStrict "is_tax_fine_or_penalty" taxStr
  let isMon ← parseBoolStrict "is_monetary_sum" monStr

  let whollySat ← parseBoolDefault "wholly_satisfied" whollySatStr false
  let enfOrigin ← parseBoolDefault "enforceable_by_execution_in_origin" enfOriginStr true
  let appealPend ← parseBoolDefault "appeal_pending_or_intended" appealPendingStr false

  let origAmt ← parseNatDefault "original_amount_cents" origAmtStr 0 maxAmountCentsBound 0
  let taxAmt ← parseNatDefault "tax_or_penalty_component_cents" taxAmtStr 0 maxAmountCentsBound 0
  let satAmt ← parseNatDefault "already_satisfied_cents" satAmtStr 0 maxAmountCentsBound 0
  let intrAmt ← parseNatDefault "foreign_accrued_interest_cents" intrAmtStr 0 maxAmountCentsBound 0
  let costsAmt ← parseNatDefault "registration_costs_cents" costsAmtStr 0 maxAmountCentsBound 0

  if taxAmt > origAmt then
    .error "tax_or_penalty_component_cents cannot exceed original_amount_cents"
  if satAmt > origAmt then
    .error "already_satisfied_cents cannot exceed original_amount_cents"

  let s6NotApp ← parseBoolDefault "s6_not_applicable_or_contravened" s6NotAppStr false
  let s6Basis ← if s6BasisStr == "" then .ok JurisBasis.s62aivResident else
    match parseJurisBasis s6BasisStr with
    | some b => .ok b
    | none => .error s!"Invalid s6_jurisdiction_basis: {s6BasisStr}"
  let s63Exc ← if s63ExcStr == "" then .ok S63Exception.none else
    match parseS63Exception s63ExcStr with
    | some e => .ok e
    | none => .error s!"Invalid s6_3_exception: {s63ExcStr}"
  let s6NoNotice ← parseBoolDefault "s6_no_timely_notice_did_not_appear" s6NoNoticeStr false
  let s6Fraud ← parseBoolDefault "s6_obtained_by_fraud" s6FraudStr false
  let s6PubPol ← parseBoolDefault "s6_contrary_to_public_policy" s6PubPolStr false
  let s6NotVest ← parseBoolDefault "s6_rights_not_vested_in_applicant" s6NotVestStr false
  let s6Prior ← parseBoolDefault "s6_prior_final_judgment_same_matter" s6PriorStr false

  let notice? ← parseIsoOpt "notice_served_date" noticeStr
  let saDays ← parseNatDefault "setting_aside_period_days" saDaysStr 1 maxSettingAsideDays defaultSettingAsideDays
  let asOf? ← parseIsoOpt "as_of_date" asOfStr
  let saPending ← parseBoolDefault "setting_aside_application_pending" saPendingStr false

  match notice?, asOf? with
  | some n, _ =>
    if n.toKey < appDate.toKey then
      .error "notice_served_date cannot precede application_date"
  | none, some _ =>
    .error "as_of_date requires notice_served_date"
  | none, none => pure ()
  match notice?, asOf? with
  | some n, some a =>
    if a.toKey < n.toKey then
      .error "as_of_date cannot precede notice_served_date"
  | _, _ => pure ()

  let desig := isDesignated origin
  let anchor := lastAppeal?.getD jDate
  let deadline := registrationDeadline anchor
  let timeBarred := isTimeBarred anchor appDate
  let dRem := daysRemaining anchor appDate
  let dOver := daysOverdue anchor appDate

  let effAllTax := isTax || (origAmt > 0 && taxAmt == origAmt)
  let scope := scopeApplies origin isSup isFin isCiv isExclInP effAllTax isMon
  let regPrin := registrablePrincipal origAmt taxAmt isTax
  let balRem := balanceRemaining origAmt taxAmt satAmt isTax whollySat
  let exclOrig := excludedOriginal origAmt taxAmt satAmt isTax whollySat
  let effWhollySat := whollySat || ((!effAllTax) && origAmt > 0 && balRem == 0 && intrAmt == 0)

  let bars : List String :=
    (if !desig then ["non_designated_jurisdiction_cap319a"] else []) ++
    (if !isSup then ["not_designated_superior_court_s3"] else []) ++
    (if !isFin then ["not_final_and_conclusive_s3_2a"] else []) ++
    (if !isCiv then ["criminal_non_compensatory_order_s2"] else []) ++
    (if isExclInP then ["excluded_in_personam_matter_s2_2"] else []) ++
    (if !isMon then ["non_monetary_judgment_s3_2b"] else []) ++
    (if isTax then ["tax_fine_or_penalty_excluded_s3_2b"]
     else if origAmt > 0 && regPrin == 0 then ["no_registrable_monetary_balance_s3"]
     else []) ++
    (if effWhollySat then ["wholly_satisfied_s4_1"] else []) ++
    (if !enfOrigin then ["not_enforceable_in_origin_s4_1"] else []) ++
    (if timeBarred then ["registration_time_barred_s4_1"] else [])

  let elig := bars.isEmpty
  let deemed := deemedJurisdictionS62 s6Basis s63Exc

  let mandSA : List String :=
    (if s6NotApp || (desig && !elig) then ["s6_1a_i_not_applicable_or_contravened"] else []) ++
    (if !deemed then ["s6_1a_ii_no_jurisdiction"] else []) ++
    (if s6NoNotice then ["s6_1a_iii_insufficient_notice_no_appearance"] else []) ++
    (if s6Fraud then ["s6_1a_iv_fraud"] else []) ++
    (if s6PubPol then ["s6_1a_v_public_policy"] else []) ++
    (if s6NotVest then ["s6_1a_vi_rights_not_vested"] else [])

  let discSA : List String :=
    (if s6Prior then ["s6_1b_prior_final_judgment_res_judicata"] else []) ++
    (if appealPend then ["s7_1_appeal_pending_or_intended"] else [])

  let mustSA := !mandSA.isEmpty
  let maySA := !discSA.isEmpty

  let enfP := if elig && !mustSA then balRem else 0
  let enfI := if elig && !mustSA then intrAmt else 0
  let enfC := if elig && !mustSA then costsAmt else 0
  let enfTot := totalEnforceable elig mustSA balRem intrAmt costsAmt

  let saDeadline? : Option YMD := notice?.map (fun n => fromDayNum (toDayNum n + saDays))
  let saWindowOpen? : Option Bool :=
    match saDeadline?, asOf? with
    | some dl, some ao => some (decide (ao.toKey ≤ dl.toKey))
    | _, _ => none

  let (stayReason, stayActive) : (String × Bool) :=
    if !elig then ("not_eligible_for_cap319_registration", false)
    else if mustSA then ("must_set_aside_s6_1a", false)
    else if saPending then ("setting_aside_application_pending", true)
    else match notice? with
      | none => ("awaiting_notice_of_registration_o71", true)
      | some _ =>
        match saWindowOpen? with
        | none => ("o71_setting_aside_window_open", true)
        | some true => ("o71_setting_aside_window_open", true)
        | some false => ("stay_lifted_enforceable", false)

  let s7StayAvail := elig && !mustSA && appealPend && saPending
  let canEnf := canEnforce elig mustSA stayActive

  let contrastJson := jObj [
    ("cap319_window_years", jNat registrationWindowYears),
    ("cap645_window_years", jNat cap645WindowYears),
    ("common_law_limitation_years", jNat commonLawLimitationYears),
    ("cap319_non_monetary", jBool false),
    ("cap645_non_monetary", jBool true),
    ("common_law_non_monetary", jBool false),
    ("cap319_setting_aside_default_days", jNat defaultSettingAsideDays),
    ("cap645_setting_aside_default_days", jNat cap645SettingAsideDefaultDays),
    ("cap319_exclusive_route_s8", jBool true),
    ("cap319_jurisdiction_count", jNat allDesignatedJurisdictions.length),
    ("cap645_requires_excl_jur_post_2024", jBool false),
    ("hk_judgment_outer_limit_years_cap347", jNat hkJudgmentOuterLimitYears)
  ]

  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr cap319RuleId),
    ("statutory_citation", jStr (statutoryCitation origin jDate)),
    ("statutory_regime_period", jStr (regimePeriod appDate)),
    ("enforcement_track", jStr (enforcementTrack origin jDate)),
    ("origin_jurisdiction", jStr origin.toSlug),
    ("cap319a_designated", jBool desig),
    ("cap319a_schedule", jStr (scheduleSlug origin)),
    ("judgment_date", jStr jDate.toISO),
    ("last_appeal_judgment_date", jOptStr (lastAppeal?.map YMD.toISO)),
    ("clock_anchor_date", jStr anchor.toISO),
    ("application_date", jStr appDate.toISO),
    ("registration_window_years", jNat registrationWindowYears),
    ("registration_deadline", jStr deadline.toISO),
    ("registration_time_barred", jBool timeBarred),
    ("days_remaining_to_register", jNat dRem),
    ("days_overdue_to_register", jNat dOver),
    ("cap319_scope_applies", jBool scope),
    ("common_law_action_barred_s8", jBool scope),
    ("eligible_for_registration", jBool elig),
    ("registration_bars", jArr (bars.map jStr)),
    ("original_court_deemed_jurisdiction_s6_2", jBool deemed),
    ("s6_jurisdiction_basis", jStr s6Basis.toSlug),
    ("s6_3_exception", jStr s63Exc.toSlug),
    ("mandatory_setting_aside_grounds", jArr (mandSA.map jStr)),
    ("must_set_aside_s6_1a", jBool mustSA),
    ("discretionary_setting_aside_grounds", jArr (discSA.map jStr)),
    ("may_set_aside_or_adjourn", jBool maySA),
    ("wholly_satisfied", jBool whollySat),
    ("enforceable_by_execution_in_origin", jBool enfOrigin),
    ("appeal_pending_or_intended", jBool appealPend),
    ("original_amount_cents", jNat origAmt),
    ("tax_or_penalty_component_cents", jNat taxAmt),
    ("already_satisfied_cents", jNat satAmt),
    ("registrable_principal_cents", jNat regPrin),
    ("balance_remaining_cents", jNat balRem),
    ("excluded_original_cents", jNat exclOrig),
    ("foreign_accrued_interest_cents", jNat intrAmt),
    ("registration_costs_cents", jNat costsAmt),
    ("enforceable_principal_cents", jNat enfP),
    ("enforceable_interest_cents", jNat enfI),
    ("enforceable_costs_cents", jNat enfC),
    ("total_enforceable_cents", jNat enfTot),
    ("notice_served_date", jOptStr (notice?.map YMD.toISO)),
    ("setting_aside_period_days", jNat saDays),
    ("setting_aside_deadline", jOptStr (saDeadline?.map YMD.toISO)),
    ("as_of_date", jOptStr (asOf?.map YMD.toISO)),
    ("setting_aside_window_open", jOptBool saWindowOpen?),
    ("setting_aside_application_pending", jBool saPending),
    ("execution_stay_active", jBool stayActive),
    ("execution_stay_reason", jStr stayReason),
    ("s7_discretionary_stay_available", jBool s7StayAvail),
    ("can_enforce_under_cap319", jBool canEnf),
    ("regime_contrast", contrastJson),
    ("verification_tier", jStr cap319VerificationTier),
    ("lean_theorems", jArr (cap319LeanTheorems.map jStr))
  ])

def runCap319Cli (args : List String) : IO UInt32 := do
  match evalCap319Cli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap319-foreign-judgments", runCap319Cli)
]

end HKRules.Rules.Cap319.ForeignJudgmentsReciprocal
