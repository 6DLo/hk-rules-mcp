/-
  HKRules.Rules.Cap615.TcspDpmsLicensingGates
  Clean-room formalization of Hong Kong Anti-Money Laundering and Counter-Terrorist
  Financing Ordinance (Cap. 615) Part 5A (TCSP, eff. 2018-03-01) and Part 5C
  (DPMS, eff. 2023-04-01, transitional end 2023-12-31) licensing gates, HK$120,000
  Category A vs Category B cash cliff, renewal and change-notification deadlines,
  and statutory penalty ceilings.
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap615.TcspDpmsLicensingGates

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

def ruleId : String :=
  "amlo.cap615.tcsp_dpms_licensing_gates"

def verificationTier : String :=
  "tier3_lean4_proved"

def maxAmountCents : Nat :=
  1_000_000_000_000_000

def maxMonths : Nat :=
  1200

def maxDays : Nat :=
  3650

def tcspCommencementKey : Nat :=
  20180301

def tcspTransitionalEndKey : Nat :=
  20180628

def dpmsCommencementKey : Nat :=
  20230401

def dpmsTransitionalEndKey : Nat :=
  20231231

def dpmsThresholdCents : Cents :=
  12_000_000

def licenceMaxValidityMonths : Nat :=
  36

def renewalMinAdvanceDays : Nat :=
  60

def changeNotificationMaxMonths : Nat :=
  1

def unlicensedMaxFineCents : Cents :=
  10_000_000

def unlicensedMaxImprisonmentMonths : Nat :=
  6

def disciplinaryMaxFineCents : Cents :=
  50_000_000

def disciplinaryDailyRemedialCapCents : Cents :=
  1_000_000

inductive Regime where
  | tcsp
  | dpms
  deriving Repr, DecidableEq

def Regime.toSlug : Regime → String
  | .tcsp => "tcsp"
  | .dpms => "dpms"

inductive RegistrationStatus where
  | none
  | tcspLicensed
  | dpmsCatA
  | dpmsCatB
  | dpmsDeemedTransitional
  deriving Repr, DecidableEq

def RegistrationStatus.toSlug : RegistrationStatus → String
  | .none => "none"
  | .tcspLicensed => "tcsp_licensed"
  | .dpmsCatA => "dpms_cat_a"
  | .dpmsCatB => "dpms_cat_b"
  | .dpmsDeemedTransitional => "dpms_deemed_transitional"

inductive PaymentChannel where
  | notApplicable
  | cash
  | nonCash
  deriving Repr, DecidableEq

def PaymentChannel.toSlug : PaymentChannel → String
  | .notApplicable => "not_applicable"
  | .cash => "cash"
  | .nonCash => "non_cash"

def isValidDate (d : YMD) : Bool :=
  decide (1900 ≤ d.year ∧ d.year ≤ 2100 ∧ 1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month)

/-- Add `months` calendar months, clamping the day to the last day of the target month. -/
def addCalendarMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let total := d.year * 12 + (d.month - 1) + months
  let year := total / 12
  let month := (total % 12) + 1
  let maxDay := daysInMonth year month
  let day := if d.day ≤ maxDay then d.day else maxDay
  { year := year, month := month, day := day }

def prevDay (d : YMD) : YMD :=
  if d.day > 1 then
    { year := d.year, month := d.month, day := d.day - 1 }
  else if d.month > 1 then
    let pm := d.month - 1
    { year := d.year, month := pm, day := daysInMonth d.year pm }
  else
    { year := d.year - 1, month := 12, day := 31 }

/-- Last day of a period of months counting `start` as Day 1 (Cap. 615 ss. 53W, 53ZVA). -/
def periodBeginningWith (start : YMD) (months : Nat) : YMD :=
  let endD := addCalendarMonthsClamped start months
  if endD.day == start.day then prevDay endD else endD

structure TcspDpmsInput where
  assessmentDate : YMD
  regime : Regime
  registrationStatus : RegistrationStatus
  paymentChannel : PaymentChannel
  transactionAmountCents : Cents
  existingDealerPreCommencement : Bool
  appliedDuringTransitionalPending : Bool
  licenceDurationMonths : Nat
  renewalApplicationLodged : Bool
  renewalDaysBeforeExpiry : Nat
  changeOccurred : Bool
  changeDate : Option YMD
  notificationDate : Option YMD
  disciplinaryBreach : Bool
  remedialNonComplianceDays : Nat
  deriving Repr, DecidableEq

structure TcspDpmsResult where
  assessmentDate : YMD
  regime : Regime
  registrationStatus : RegistrationStatus
  paymentChannel : PaymentChannel
  regimeInForce : Bool
  effectiveStage : String
  inTransitionalWindow : Bool
  deemedTransitionalExempt : Bool
  authorizationRequired : String
  authorizationCompliant : Bool
  unlicensedOffence : Bool
  unlicensedMaxFineCents : Cents
  unlicensedMaxImprisonmentMonths : Nat
  expiringLicenceHeld : Bool
  licenceDurationMaxMonths : Nat
  licenceDurationCompliant : Bool
  renewalWindowApplicable : Bool
  renewalWindowCompliant : Bool
  changeNotificationApplicable : Bool
  changeDeadlineDate : Option String
  changeNotificationCompliant : Bool
  disciplinaryPowerApplies : Bool
  disciplinaryPecuniaryAvailable : Bool
  disciplinaryMaxFineCents : Cents
  disciplinaryDailyRemedialCapCents : Cents
  disciplinaryDailyTotalCapCents : Cents
  governingSection : String
  overallCompliant : Bool
  deriving Repr, DecidableEq

def evalTcspDpmsCore (inp : TcspDpmsInput) : TcspDpmsResult :=
  let aKey := inp.assessmentDate.toKey
  let changeDeadlineDt : Option YMD :=
    match inp.changeOccurred, inp.changeDate with
    | true, some cd => some (periodBeginningWith cd changeNotificationMaxMonths)
    | _, _ => none
  let onTimeChangeNotice : Bool :=
    match changeDeadlineDt, inp.notificationDate with
    | some dd, some nd => decide (nd.toKey ≤ dd.toKey)
    | _, _ => true

  let regimeInForce : Bool :=
    match inp.regime with
    | .tcsp => decide (tcspCommencementKey ≤ aKey)
    | .dpms => decide (dpmsCommencementKey ≤ aKey)

  let inTransitionalWindow : Bool :=
    match inp.regime with
    | .tcsp => regimeInForce && decide (aKey ≤ tcspTransitionalEndKey)
    | .dpms => regimeInForce && decide (aKey ≤ dpmsTransitionalEndKey)

  let deemedTransitionalExempt : Bool :=
    match inp.regime with
    | .tcsp =>
      regimeInForce && inp.existingDealerPreCommencement &&
        (inp.registrationStatus == .none) &&
        (inTransitionalWindow || inp.appliedDuringTransitionalPending)
    | .dpms =>
      regimeInForce && inp.existingDealerPreCommencement &&
        (inp.registrationStatus == .dpmsDeemedTransitional) &&
        (inTransitionalWindow || inp.appliedDuringTransitionalPending)

  let effectiveStage : String :=
    if !regimeInForce then "pre_commencement"
    else
      match inp.regime with
      | .tcsp => if inTransitionalWindow then "transitional_window" else "in_force"
      | .dpms => if inTransitionalWindow then "transitional_window" else "full_enforcement"

  let authorizationRequired : String :=
    if !regimeInForce then "none"
    else
      match inp.regime with
      | .tcsp => "tcsp_licensed"
      | .dpms =>
        if inp.transactionAmountCents < dpmsThresholdCents then "none"
        else if inp.paymentChannel == .cash then "dpms_cat_b"
        else "dpms_cat_a_or_b"

  let authorizationCompliant : Bool :=
    if !regimeInForce then true
    else
      match inp.regime with
      | .tcsp => (inp.registrationStatus == .tcspLicensed) || deemedTransitionalExempt
      | .dpms =>
        if inp.transactionAmountCents < dpmsThresholdCents then true
        else if inp.paymentChannel == .cash then
          (inp.registrationStatus == .dpmsCatB) || deemedTransitionalExempt
        else
          (inp.registrationStatus == .dpmsCatA) || (inp.registrationStatus == .dpmsCatB) ||
            deemedTransitionalExempt

  let unlicensedOffence : Bool :=
    (authorizationRequired != "none") && (!authorizationCompliant)

  let expiringLicenceHeld : Bool :=
    if !regimeInForce then false
    else
      match inp.regime with
      | .tcsp => inp.registrationStatus == .tcspLicensed
      | .dpms => inp.registrationStatus == .dpmsCatB

  let licensedOrDeemedTcsp : Bool :=
    (inp.registrationStatus == .tcspLicensed) || deemedTransitionalExempt

  let registeredOrDeemedDpms : Bool :=
    (inp.registrationStatus == .dpmsCatA) || (inp.registrationStatus == .dpmsCatB) || deemedTransitionalExempt

  let changeNotificationApplicable : Bool :=
    if !regimeInForce then false
    else
      match inp.regime with
      | .tcsp => inp.changeOccurred && licensedOrDeemedTcsp
      | .dpms => inp.changeOccurred && registeredOrDeemedDpms

  let disciplinaryPowerApplies : Bool :=
    if !regimeInForce then false
    else
      match inp.regime with
      | .tcsp => inp.disciplinaryBreach && licensedOrDeemedTcsp
      | .dpms => inp.disciplinaryBreach && registeredOrDeemedDpms

  let disciplinaryPecuniaryAvailable : Bool :=
    if !disciplinaryPowerApplies then false
    else
      match inp.regime with
      | .tcsp => true
      | .dpms => (inp.registrationStatus == .dpmsCatB) || deemedTransitionalExempt

  let governingSection : String :=
    if !regimeInForce then "pre_commencement"
    else
      match inp.regime with
      | .tcsp =>
        if unlicensedOffence then "Cap. 615 s. 53F"
        else if disciplinaryPowerApplies then "Cap. 615 s. 53Z"
        else "Cap. 615 Part 5A"
      | .dpms =>
        if unlicensedOffence then "Cap. 615 s. 53ZUE"
        else if disciplinaryPowerApplies && ((inp.registrationStatus == .dpmsCatB) || deemedTransitionalExempt) then "Cap. 615 s. 53ZVF"
        else if disciplinaryPowerApplies && (inp.registrationStatus == .dpmsCatA) then "Cap. 615 s. 53ZVE"
        else "Cap. 615 Part 5C"

  let licMaxMonths : Nat := if expiringLicenceHeld then licenceMaxValidityMonths else 0
  let licDurCompliant : Bool :=
    if expiringLicenceHeld then decide (inp.licenceDurationMonths ≤ licenceMaxValidityMonths) else true
  let renApplicable : Bool := expiringLicenceHeld && inp.renewalApplicationLodged
  let renCompliant : Bool :=
    if renApplicable then decide (renewalMinAdvanceDays ≤ inp.renewalDaysBeforeExpiry) else true
  let changeDeadlineDate : Option String :=
    if changeNotificationApplicable then changeDeadlineDt.map YMD.toISO else none
  let chgCompliant : Bool :=
    if changeNotificationApplicable then onTimeChangeNotice else true

  let unlFine : Cents := if unlicensedOffence then unlicensedMaxFineCents else 0
  let unlImpr : Nat := if unlicensedOffence then unlicensedMaxImprisonmentMonths else 0

  let discFine : Cents := if disciplinaryPecuniaryAvailable then disciplinaryMaxFineCents else 0
  let discDailyCap : Cents := if disciplinaryPecuniaryAvailable then disciplinaryDailyRemedialCapCents else 0
  let discDailyTotal : Cents :=
    if disciplinaryPecuniaryAvailable then inp.remedialNonComplianceDays * disciplinaryDailyRemedialCapCents else 0

  let overall : Bool :=
    authorizationCompliant && licDurCompliant && renCompliant && chgCompliant && (!disciplinaryPowerApplies)

  {
    assessmentDate := inp.assessmentDate
    regime := inp.regime
    registrationStatus := inp.registrationStatus
    paymentChannel := inp.paymentChannel
    regimeInForce := regimeInForce
    effectiveStage := effectiveStage
    inTransitionalWindow := inTransitionalWindow
    deemedTransitionalExempt := deemedTransitionalExempt
    authorizationRequired := authorizationRequired
    authorizationCompliant := authorizationCompliant
    unlicensedOffence := unlicensedOffence
    unlicensedMaxFineCents := unlFine
    unlicensedMaxImprisonmentMonths := unlImpr
    expiringLicenceHeld := expiringLicenceHeld
    licenceDurationMaxMonths := licMaxMonths
    licenceDurationCompliant := licDurCompliant
    renewalWindowApplicable := renApplicable
    renewalWindowCompliant := renCompliant
    changeNotificationApplicable := changeNotificationApplicable
    changeDeadlineDate := changeDeadlineDate
    changeNotificationCompliant := chgCompliant
    disciplinaryPowerApplies := disciplinaryPowerApplies
    disciplinaryPecuniaryAvailable := disciplinaryPecuniaryAvailable
    disciplinaryMaxFineCents := discFine
    disciplinaryDailyRemedialCapCents := discDailyCap
    disciplinaryDailyTotalCapCents := discDailyTotal
    governingSection := governingSection
    overallCompliant := overall
  }

def evalTcspDpms (inp : TcspDpmsInput) : Except String TcspDpmsResult := do
  if !isValidDate inp.assessmentDate then
    .error "assessment_date must be between 1900-01-01 and 2100-12-31."
  if inp.transactionAmountCents > maxAmountCents then
    .error "transaction_amount_cents exceeds maximum allowed value."
  if inp.licenceDurationMonths > maxMonths then
    .error "licence_duration_months exceeds maximum allowed value."
  if inp.renewalDaysBeforeExpiry > maxDays then
    .error "renewal_days_before_expiry exceeds maximum allowed value."
  if inp.remedialNonComplianceDays > maxDays then
    .error "remedial_non_compliance_days exceeds maximum allowed value."
  match inp.regime, inp.paymentChannel with
  | .dpms, .notApplicable => .error "payment_channel must be 'cash' or 'non_cash' for regime='dpms'."
  | .tcsp, .cash => .error "payment_channel must be 'not_applicable' for regime='tcsp'."
  | .tcsp, .nonCash => .error "payment_channel must be 'not_applicable' for regime='tcsp'."
  | _, _ => pure ()
  if inp.appliedDuringTransitionalPending && !inp.existingDealerPreCommencement then
    .error "applied_during_transitional_pending requires existing_dealer_pre_commencement=true."
  if !inp.disciplinaryBreach && inp.remedialNonComplianceDays > 0 then
    .error "remedial_non_compliance_days must be 0 when disciplinary_breach is false."
  match inp.changeOccurred, inp.changeDate, inp.notificationDate with
  | true, some cd, some nd =>
    if !isValidDate cd then .error "change_date must be between 1900-01-01 and 2100-12-31."
    if !isValidDate nd then .error "notification_date must be between 1900-01-01 and 2100-12-31."
    if nd.toKey < cd.toKey then .error "notification_date cannot precede change_date."
    if cd.toKey > inp.assessmentDate.toKey then .error "change_date cannot be after assessment_date."
    if nd.toKey > inp.assessmentDate.toKey then .error "notification_date cannot be after assessment_date."
  | true, _, _ => .error "change_date and notification_date are required when change_occurred is true."
  | false, none, none => pure ()
  | false, _, _ => .error "change_date and notification_date must be omitted when change_occurred is false."
  return evalTcspDpmsCore inp

/-! ## Universal Kernel-Checked Theorems -/

theorem cap615_tcsp_commencement_cutoff_2018_03_01 (inp : TcspDpmsInput) (hReg : inp.regime = .tcsp) :
    let r := evalTcspDpmsCore inp
    (inp.assessmentDate.toKey < tcspCommencementKey →
      r.regimeInForce = false ∧
        r.authorizationRequired = "none" ∧
        r.authorizationCompliant = true ∧
        r.unlicensedOffence = false ∧
        r.effectiveStage = "pre_commencement") ∧
    (tcspCommencementKey ≤ inp.assessmentDate.toKey ∧ inp.assessmentDate.toKey ≤ tcspTransitionalEndKey →
      r.regimeInForce = true ∧
        r.inTransitionalWindow = true ∧
        r.effectiveStage = "transitional_window" ∧
        r.authorizationRequired = "tcsp_licensed" ∧
        r.deemedTransitionalExempt =
          (inp.existingDealerPreCommencement && (inp.registrationStatus == .none))) ∧
    (tcspTransitionalEndKey < inp.assessmentDate.toKey →
      r.regimeInForce = true ∧
        r.inTransitionalWindow = false ∧
        r.effectiveStage = "in_force" ∧
        r.authorizationRequired = "tcsp_licensed" ∧
        r.deemedTransitionalExempt =
          (inp.existingDealerPreCommencement && (inp.registrationStatus == .none) && inp.appliedDuringTransitionalPending)) := by
  intro r
  have hR : r = evalTcspDpmsCore inp := rfl
  rw [hR]
  unfold evalTcspDpmsCore
  rw [hReg]
  refine ⟨?_, ?_, ?_⟩
  · intro hPre
    have hNot : ¬ (tcspCommencementKey ≤ inp.assessmentDate.toKey) := by omega
    simp [hNot]
  · rintro ⟨hGe, hLe⟩
    simp [hGe, hLe]
  · intro hAfter
    have hGe : tcspCommencementKey ≤ inp.assessmentDate.toKey := by
      unfold tcspCommencementKey tcspTransitionalEndKey at *
      omega
    have hNotLe : ¬ (inp.assessmentDate.toKey ≤ tcspTransitionalEndKey) := by omega
    simp [hGe, hNotLe]

theorem cap615_tcsp_validity_and_renewal_gates
    (inp : TcspDpmsInput)
    (hReg : inp.regime = .tcsp)
    (hIn : tcspCommencementKey ≤ inp.assessmentDate.toKey)
    (hLic : inp.registrationStatus = .tcspLicensed) :
    let r := evalTcspDpmsCore inp
    r.expiringLicenceHeld = true ∧
      r.licenceDurationMaxMonths = 36 ∧
      r.licenceDurationCompliant = decide (inp.licenceDurationMonths ≤ 36) ∧
      (inp.renewalApplicationLodged = true →
        r.renewalWindowApplicable = true ∧
          r.renewalWindowCompliant = decide (60 ≤ inp.renewalDaysBeforeExpiry)) := by
  intro r
  have hR : r = evalTcspDpmsCore inp := rfl
  rw [hR]
  unfold evalTcspDpmsCore
  simp [hReg, hIn, hLic, licenceMaxValidityMonths, renewalMinAdvanceDays]
  exact ⟨rfl, fun hL => by by_cases h : 60 ≤ inp.renewalDaysBeforeExpiry <;> simp [hL, h]⟩

theorem cap615_dpms_commencement_and_transitional_window (inp : TcspDpmsInput) (hReg : inp.regime = .dpms) :
    let r := evalTcspDpmsCore inp
    (inp.assessmentDate.toKey < dpmsCommencementKey →
      r.regimeInForce = false ∧ r.inTransitionalWindow = false ∧ r.deemedTransitionalExempt = false) ∧
    (dpmsCommencementKey ≤ inp.assessmentDate.toKey ∧ inp.assessmentDate.toKey ≤ dpmsTransitionalEndKey →
      r.regimeInForce = true ∧
        r.inTransitionalWindow = true ∧
        r.effectiveStage = "transitional_window" ∧
        r.deemedTransitionalExempt =
          (inp.existingDealerPreCommencement && (inp.registrationStatus == .dpmsDeemedTransitional))) ∧
    (dpmsTransitionalEndKey < inp.assessmentDate.toKey →
      r.regimeInForce = true ∧
        r.inTransitionalWindow = false ∧
        r.effectiveStage = "full_enforcement" ∧
        r.deemedTransitionalExempt =
          (inp.existingDealerPreCommencement && (inp.registrationStatus == .dpmsDeemedTransitional) && inp.appliedDuringTransitionalPending)) := by
  intro r
  have hR : r = evalTcspDpmsCore inp := rfl
  rw [hR]
  unfold evalTcspDpmsCore
  rw [hReg]
  refine ⟨?_, ?_, ?_⟩
  · intro hPre
    have hNot : ¬ (dpmsCommencementKey ≤ inp.assessmentDate.toKey) := by omega
    simp [hNot]
  · rintro ⟨hGe, hLe⟩
    simp [hGe, hLe]
  · intro hAfter
    have hGe : dpmsCommencementKey ≤ inp.assessmentDate.toKey := by
      unfold dpmsCommencementKey dpmsTransitionalEndKey at *
      omega
    have hNotLe : ¬ (inp.assessmentDate.toKey ≤ dpmsTransitionalEndKey) := by omega
    simp [hGe, hNotLe]

theorem cap615_dpms_hk120k_cash_cat_b_cliff
    (inp : TcspDpmsInput)
    (hReg : inp.regime = .dpms)
    (hIn : dpmsCommencementKey ≤ inp.assessmentDate.toKey) :
    let r := evalTcspDpmsCore inp
    (inp.transactionAmountCents < dpmsThresholdCents →
      r.authorizationRequired = "none" ∧ r.authorizationCompliant = true ∧ r.unlicensedOffence = false) ∧
    (dpmsThresholdCents ≤ inp.transactionAmountCents ∧ inp.paymentChannel = .nonCash →
      r.authorizationRequired = "dpms_cat_a_or_b" ∧
        (inp.registrationStatus = .dpmsCatA ∨ inp.registrationStatus = .dpmsCatB →
          r.authorizationCompliant = true ∧ r.unlicensedOffence = false)) ∧
    (dpmsThresholdCents ≤ inp.transactionAmountCents ∧ inp.paymentChannel = .cash →
      r.authorizationRequired = "dpms_cat_b" ∧
        (inp.registrationStatus = .dpmsCatB →
          r.authorizationCompliant = true ∧ r.unlicensedOffence = false) ∧
        (inp.registrationStatus = .dpmsCatA →
          r.authorizationCompliant = false ∧ r.unlicensedOffence = true ∧ r.governingSection = "Cap. 615 s. 53ZUE")) := by
  intro r
  have hR : r = evalTcspDpmsCore inp := rfl
  rw [hR]
  unfold evalTcspDpmsCore
  rw [hReg]
  refine ⟨?_, ?_, ?_⟩
  · intro hLt
    simp [hIn, hLt]
  · rintro ⟨hGe, hCh⟩
    have hNotLt : ¬ (inp.transactionAmountCents < dpmsThresholdCents) := Nat.not_lt_of_ge hGe
    refine ⟨by simp [hIn, hNotLt, hCh], ?_⟩
    intro hCat
    rcases hCat with hA | hB
    · simp [hIn, hNotLt, hCh, hA]
    · simp [hIn, hNotLt, hCh, hB]
  · rintro ⟨hGe, hCh⟩
    have hNotLt : ¬ (inp.transactionAmountCents < dpmsThresholdCents) := Nat.not_lt_of_ge hGe
    refine ⟨by simp [hIn, hNotLt, hCh], ?_, ?_⟩
    · intro hB
      simp [hIn, hNotLt, hCh, hB]
    · intro hA
      simp [hIn, hNotLt, hCh, hA]

theorem cap615_dpms_cat_a_vs_cat_b_renewal_and_expiry
    (inp : TcspDpmsInput)
    (hReg : inp.regime = .dpms)
    (hIn : dpmsCommencementKey ≤ inp.assessmentDate.toKey) :
    let r := evalTcspDpmsCore inp
    (inp.registrationStatus = .dpmsCatA →
      r.expiringLicenceHeld = false ∧
        r.licenceDurationMaxMonths = 0 ∧
        r.licenceDurationCompliant = true ∧
        r.renewalWindowApplicable = false ∧
        r.renewalWindowCompliant = true) ∧
    (inp.registrationStatus = .dpmsCatB →
      r.expiringLicenceHeld = true ∧
        r.licenceDurationMaxMonths = 36 ∧
        r.licenceDurationCompliant = decide (inp.licenceDurationMonths ≤ 36) ∧
        (inp.renewalApplicationLodged = true →
          r.renewalWindowApplicable = true ∧
            r.renewalWindowCompliant = decide (60 ≤ inp.renewalDaysBeforeExpiry))) := by
  intro r
  have hR : r = evalTcspDpmsCore inp := rfl
  rw [hR]
  unfold evalTcspDpmsCore
  constructor
  · intro hA
    simp [hReg, hIn, hA]
  · intro hB
    simp [hReg, hIn, hB, licenceMaxValidityMonths, renewalMinAdvanceDays]
    exact ⟨rfl, fun hL => by by_cases h : 60 ≤ inp.renewalDaysBeforeExpiry <;> simp [hL, h]⟩

theorem cap615_unlicensed_penalty_exact_level6 (inp : TcspDpmsInput) :
    let r := evalTcspDpmsCore inp
    (r.unlicensedOffence = true →
      r.unlicensedMaxFineCents = 10_000_000 ∧ r.unlicensedMaxImprisonmentMonths = 6) ∧
    (r.unlicensedOffence = false →
      r.unlicensedMaxFineCents = 0 ∧ r.unlicensedMaxImprisonmentMonths = 0) := by
  intro r
  have hR : r = evalTcspDpmsCore inp := rfl
  rw [hR]
  constructor
  · intro hOff
    unfold evalTcspDpmsCore at hOff ⊢
    dsimp only at hOff ⊢
    simp only [hOff, ↓reduceIte, unlicensedMaxFineCents, unlicensedMaxImprisonmentMonths, and_self]
  · intro hNoOff
    unfold evalTcspDpmsCore at hNoOff ⊢
    dsimp only at hNoOff ⊢
    simp only [hNoOff, Bool.false_eq_true, ↓reduceIte, and_self]

theorem cap615_disciplinary_penalty_ceilings (inp : TcspDpmsInput) :
    let r := evalTcspDpmsCore inp
    (r.disciplinaryPecuniaryAvailable = true →
      r.disciplinaryMaxFineCents = 50_000_000 ∧
        r.disciplinaryDailyRemedialCapCents = 1_000_000 ∧
        r.disciplinaryDailyTotalCapCents = inp.remedialNonComplianceDays * 1_000_000) ∧
    (r.regime = .dpms ∧ inp.registrationStatus = .dpmsCatA →
      r.disciplinaryPecuniaryAvailable = false ∧
        r.disciplinaryMaxFineCents = 0 ∧
        r.disciplinaryDailyRemedialCapCents = 0 ∧
        r.disciplinaryDailyTotalCapCents = 0) := by
  intro r
  have hR : r = evalTcspDpmsCore inp := rfl
  rw [hR]
  constructor
  · intro hPec
    unfold evalTcspDpmsCore at hPec ⊢
    dsimp only at hPec ⊢
    simp only [hPec, ↓reduceIte, disciplinaryMaxFineCents, disciplinaryDailyRemedialCapCents, and_self]
  · rintro ⟨hReg, hA⟩
    unfold evalTcspDpmsCore at hReg ⊢
    dsimp only at hReg ⊢
    simp [hReg, hA]

private theorem prevDay_bounds (d : YMD) (hm1 : 1 ≤ d.month) (hm2 : d.month ≤ 12)
    (hd : d.day ≤ daysInMonth d.year d.month) :
    1 ≤ (prevDay d).month ∧ (prevDay d).month ≤ 12 ∧
      (prevDay d).day ≤ daysInMonth (prevDay d).year (prevDay d).month := by
  unfold prevDay
  split
  · dsimp only; exact ⟨hm1, hm2, by omega⟩
  · split
    · dsimp only; exact ⟨by omega, by omega, Nat.le_refl _⟩
    · dsimp only; exact ⟨by omega, by omega, by simp [daysInMonth]⟩

theorem cap615_change_notification_one_month_deadline (inp : TcspDpmsInput) (cd nd : YMD)
    (hChg : inp.changeOccurred = true)
    (hCd : inp.changeDate = some cd)
    (hNd : inp.notificationDate = some nd) :
    let r := evalTcspDpmsCore inp
    let deadline := periodBeginningWith cd 1
    1 ≤ deadline.month ∧
      deadline.month ≤ 12 ∧
      deadline.day ≤ daysInMonth deadline.year deadline.month ∧
      (r.changeNotificationApplicable = true →
        r.changeDeadlineDate = some deadline.toISO ∧
          r.changeNotificationCompliant = decide (nd.toKey ≤ deadline.toKey)) ∧
      (r.changeNotificationApplicable = false →
        r.changeDeadlineDate = none) := by
  intro r deadline
  let endD := addCalendarMonthsClamped cd 1
  have hE1 : 1 ≤ endD.month := by
    change 1 ≤ (addCalendarMonthsClamped cd 1).month
    unfold addCalendarMonthsClamped; dsimp only; omega
  have hE2 : endD.month ≤ 12 := by
    change (addCalendarMonthsClamped cd 1).month ≤ 12
    unfold addCalendarMonthsClamped; dsimp only; omega
  have hEd : endD.day ≤ daysInMonth endD.year endD.month := by
    change (addCalendarMonthsClamped cd 1).day ≤
      daysInMonth (addCalendarMonthsClamped cd 1).year (addCalendarMonthsClamped cd 1).month
    unfold addCalendarMonthsClamped; dsimp only
    split <;> omega
  have hBounds : 1 ≤ deadline.month ∧ deadline.month ≤ 12 ∧
      deadline.day ≤ daysInMonth deadline.year deadline.month := by
    change 1 ≤ (if endD.day == cd.day then prevDay endD else endD).month ∧
      (if endD.day == cd.day then prevDay endD else endD).month ≤ 12 ∧
      (if endD.day == cd.day then prevDay endD else endD).day ≤
        daysInMonth (if endD.day == cd.day then prevDay endD else endD).year
          (if endD.day == cd.day then prevDay endD else endD).month
    split
    · exact prevDay_bounds endD hE1 hE2 hEd
    · exact ⟨hE1, hE2, hEd⟩
  have hD : deadline = periodBeginningWith cd 1 := rfl
  refine ⟨hBounds.1, hBounds.2.1, hBounds.2.2, ?_, ?_⟩
  · intro hApp
    have hR : r = evalTcspDpmsCore inp := rfl
    rw [hR] at hApp ⊢
    unfold evalTcspDpmsCore at hApp ⊢
    dsimp only at hApp ⊢
    simp only [hApp, ↓reduceIte]
    simp only [hChg, hCd, hNd, changeNotificationMaxMonths, Option.map_some, ← hD, and_self]
  · intro hNotApp
    have hR : r = evalTcspDpmsCore inp := rfl
    rw [hR] at hNotApp ⊢
    unfold evalTcspDpmsCore at hNotApp ⊢
    dsimp only at hNotApp ⊢
    simp only [hNotApp, Bool.false_eq_true, ↓reduceIte]

theorem cap615_dpms_transaction_amount_monotonic
    (inp : TcspDpmsInput)
    (amt₂ : Cents)
    (hReg : inp.regime = .dpms)
    (hLe : inp.transactionAmountCents ≤ amt₂) :
    let r₁ := evalTcspDpmsCore inp
    let r₂ := evalTcspDpmsCore { inp with transactionAmountCents := amt₂ }
    (r₁.unlicensedOffence = true → r₂.unlicensedOffence = true) ∧
      (r₁.authorizationCompliant = false → r₂.authorizationCompliant = false) := by
  intro r₁ r₂
  have hR₁ : r₁ = evalTcspDpmsCore inp := rfl
  have hR₂ : r₂ = evalTcspDpmsCore { inp with transactionAmountCents := amt₂ } := rfl
  rw [hR₁, hR₂]
  unfold evalTcspDpmsCore
  rw [hReg]
  by_cases hIn : dpmsCommencementKey ≤ inp.assessmentDate.toKey
  · by_cases hLt1 : inp.transactionAmountCents < dpmsThresholdCents
    · simp [hIn, hLt1]
    · have hLt2 : ¬ (amt₂ < dpmsThresholdCents) :=
        Nat.not_lt_of_ge (Nat.le_trans (Nat.le_of_not_lt hLt1) hLe)
      simp [hIn, hLt1, hLt2]
  · simp [hIn]

theorem cap615_overall_compliant_iff_all_gates (inp : TcspDpmsInput) :
    let r := evalTcspDpmsCore inp
    r.overallCompliant = true ↔
      r.authorizationCompliant = true ∧
        r.licenceDurationCompliant = true ∧
        r.renewalWindowCompliant = true ∧
        r.changeNotificationCompliant = true ∧
        r.disciplinaryPowerApplies = false := by
  intro r
  have hR : r = evalTcspDpmsCore inp := rfl
  rw [hR]
  unfold evalTcspDpmsCore
  dsimp only
  simp [Bool.and_eq_true, and_assoc]
  cases hRif :
    match inp.regime with
    | .tcsp => decide (tcspCommencementKey ≤ inp.assessmentDate.toKey)
    | .dpms => decide (dpmsCommencementKey ≤ inp.assessmentDate.toKey) <;> simp

/-! ## CLI -/

def cap615TcspDpmsLeanTheorems : List String := [
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_tcsp_commencement_cutoff_2018_03_01",
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_tcsp_validity_and_renewal_gates",
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_dpms_commencement_and_transitional_window",
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_dpms_hk120k_cash_cat_b_cliff",
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_dpms_cat_a_vs_cat_b_renewal_and_expiry",
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_unlicensed_penalty_exact_level6",
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_disciplinary_penalty_ceilings",
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_change_notification_one_month_deadline",
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_dpms_transaction_amount_monotonic",
  "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_overall_compliant_iff_all_gates"
]

private def parseStrictNat (label s : String) : Except String Nat :=
  if s.isEmpty || !(s.all Char.isDigit) then
    .error s!"Invalid non-negative integer for {label}: {s}"
  else if s.length > 1 && s.startsWith "0" then
    .error s!"Leading zeros are not allowed for {label}: {s}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseBoolStrict (label s : String) : Except String Bool :=
  if s == "true" then .ok true
  else if s == "false" then .ok false
  else .error s!"Invalid boolean for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use canonical YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptIsoStrict (label s : String) : Except String (Option YMD) :=
  if s == "none" then .ok none
  else
    match parseIsoStrict label s with
    | .ok d => .ok (some d)
    | .error e => .error e

private def parseRegime (s : String) : Except String Regime :=
  if s == "tcsp" then .ok .tcsp
  else if s == "dpms" then .ok .dpms
  else .error s!"Unsupported regime: {s}"

private def parseRegistrationStatus (s : String) : Except String RegistrationStatus :=
  if s == "none" then .ok .none
  else if s == "tcsp_licensed" then .ok .tcspLicensed
  else if s == "dpms_cat_a" then .ok .dpmsCatA
  else if s == "dpms_cat_b" then .ok .dpmsCatB
  else if s == "dpms_deemed_transitional" then .ok .dpmsDeemedTransitional
  else .error s!"Unsupported registration_status: {s}"

private def parsePaymentChannel (s : String) : Except String PaymentChannel :=
  if s == "not_applicable" then .ok .notApplicable
  else if s == "cash" then .ok .cash
  else if s == "non_cash" then .ok .nonCash
  else .error s!"Unsupported payment_channel: {s}"

/--
  `hk-rules cap615-tcsp-dpms <assessment_date> <regime> <registration_status>
  <payment_channel> <transaction_amount_cents> <existing_dealer_pre_commencement>
  <applied_during_transitional_pending> <licence_duration_months>
  <renewal_application_lodged> <renewal_days_before_expiry>
  <change_occurred> <change_date|none> <notification_date|none> <disciplinary_breach>
  <remedial_non_compliance_days>`.
-/
def evalTcspDpmsCli (args : List String) : Except String String := do
  match args with
  | [dateStr, regStr, statusStr, chStr, amtStr, preStr, appPendStr, durStr, renLodgedStr,
     renDaysStr, chgOccStr, chgDateStr, notifDateStr, discStr, remDaysStr] =>
    let inp : TcspDpmsInput := {
      assessmentDate := ← parseIsoStrict "assessment_date" dateStr
      regime := ← parseRegime regStr
      registrationStatus := ← parseRegistrationStatus statusStr
      paymentChannel := ← parsePaymentChannel chStr
      transactionAmountCents := ← parseStrictNat "transaction_amount_cents" amtStr
      existingDealerPreCommencement := ← parseBoolStrict "existing_dealer_pre_commencement" preStr
      appliedDuringTransitionalPending := ← parseBoolStrict "applied_during_transitional_pending" appPendStr
      licenceDurationMonths := ← parseStrictNat "licence_duration_months" durStr
      renewalApplicationLodged := ← parseBoolStrict "renewal_application_lodged" renLodgedStr
      renewalDaysBeforeExpiry := ← parseStrictNat "renewal_days_before_expiry" renDaysStr
      changeOccurred := ← parseBoolStrict "change_occurred" chgOccStr
      changeDate := ← parseOptIsoStrict "change_date" chgDateStr
      notificationDate := ← parseOptIsoStrict "notification_date" notifDateStr
      disciplinaryBreach := ← parseBoolStrict "disciplinary_breach" discStr
      remedialNonComplianceDays := ← parseStrictNat "remedial_non_compliance_days" remDaysStr
    }
    let r ← evalTcspDpms inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("verification_tier", jStr verificationTier),
      ("assessment_date", jStr r.assessmentDate.toISO),
      ("regime", jStr r.regime.toSlug),
      ("registration_status", jStr r.registrationStatus.toSlug),
      ("payment_channel", jStr r.paymentChannel.toSlug),
      ("regime_in_force", jBool r.regimeInForce),
      ("effective_stage", jStr r.effectiveStage),
      ("in_transitional_window", jBool r.inTransitionalWindow),
      ("deemed_transitional_exempt", jBool r.deemedTransitionalExempt),
      ("authorization_required", jStr r.authorizationRequired),
      ("authorization_compliant", jBool r.authorizationCompliant),
      ("unlicensed_offence", jBool r.unlicensedOffence),
      ("unlicensed_max_fine_cents", jNat r.unlicensedMaxFineCents),
      ("unlicensed_max_imprisonment_months", jNat r.unlicensedMaxImprisonmentMonths),
      ("expiring_licence_held", jBool r.expiringLicenceHeld),
      ("licence_duration_max_months", jNat r.licenceDurationMaxMonths),
      ("licence_duration_compliant", jBool r.licenceDurationCompliant),
      ("renewal_window_applicable", jBool r.renewalWindowApplicable),
      ("renewal_window_compliant", jBool r.renewalWindowCompliant),
      ("change_notification_applicable", jBool r.changeNotificationApplicable),
      ("change_deadline_date", match r.changeDeadlineDate with | some s => jStr s | none => "null"),
      ("change_notification_compliant", jBool r.changeNotificationCompliant),
      ("disciplinary_power_applies", jBool r.disciplinaryPowerApplies),
      ("disciplinary_pecuniary_available", jBool r.disciplinaryPecuniaryAvailable),
      ("disciplinary_max_fine_cents", jNat r.disciplinaryMaxFineCents),
      ("disciplinary_daily_remedial_cap_cents", jNat r.disciplinaryDailyRemedialCapCents),
      ("disciplinary_daily_total_cap_cents", jNat r.disciplinaryDailyTotalCapCents),
      ("governing_section", jStr r.governingSection),
      ("overall_compliant", jBool r.overallCompliant),
      ("lean_theorems", jArr (cap615TcspDpmsLeanTheorems.map jStr))
    ]
  | _ => .error "expected 15 arguments"

private def runTcspDpmsCli (args : List String) : IO UInt32 := do
  if args.length != 15 then
    IO.eprintln "Usage: hk-rules cap615-tcsp-dpms <assessment_date> <regime> <registration_status> <payment_channel> <transaction_amount_cents> <existing_dealer_pre_commencement> <applied_during_transitional_pending> <licence_duration_months> <renewal_application_lodged> <renewal_days_before_expiry> <change_occurred> <change_date|none> <notification_date|none> <disciplinary_breach> <remedial_non_compliance_days>"
    return 1
  match evalTcspDpmsCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap615-tcsp-dpms", runTcspDpmsCli)
]

end HKRules.Rules.Cap615.TcspDpmsLicensingGates
