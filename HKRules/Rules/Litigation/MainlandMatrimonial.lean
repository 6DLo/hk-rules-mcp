/-
  HKRules.Rules.Litigation.MainlandMatrimonial
  Clean-room formalization of Hong Kong Mainland Judgments in Matrimonial and
  Family Cases (Reciprocal Recognition and Enforcement) Ordinance (Cap. 639)
  & Rules (Cap. 639A), eff. 2022-02-15:
  - Part 2 (ss. 7-28): care-related (Sch. 2 Part 1), status-related (Sch. 2 Part 2),
    and maintenance-related (Sch. 2 Part 3) orders before the District Court
    (distinct from the Court of First Instance under Cap. 645)
  - Part 3 (ss. 29-34): recognition of Mainland divorce certificates
  - s. 9: 2-year (24-month) registration window from first non-compliance on
    care-related and maintenance-related orders (with District Court leave override)
  - ss. 14-16 / 31-33: court-specified setting-aside period (default 14 days),
    enforcement hold until strictly after expiry, s. 16(2) child best-interests flag
  - ss. 26-28: parallel HK proceedings bar (Cap. 192 Part IIA carve-out) and
    common-law debt recovery bar; s. 34 re-application bar for Part 3 divorce certs
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Litigation.MainlandMatrimonial

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Canonical rule identifier matching `hk_rules_mcp/rules/cap639_mainland_matrimonial_enforcement.py`. -/
def cap639RuleId : String := "litigation.cap639.mainland_matrimonial_enforcement"

/-- Verification tier emitted by the Lean 4 kernel-verified evaluator. -/
def cap639VerificationTier : String := "tier3_lean4_proved"

/-- Cap. 639 commencement date key (`2022-02-15`). -/
def commencementCutoffKey : Nat := 20220215

/-- Registering / recognizing court under Cap. 639 (`district_court`). -/
def registeringCourt : String := "district_court"

/-- Contrast civil/commercial court under Cap. 645 (`court_of_first_instance`). -/
def contrastCap645Court : String := "court_of_first_instance"

/-- 2-year registration window in months for care/maintenance non-compliance (s. 9). -/
def twoYrWindowMonths : Nat := 24

/-- Default court-specified setting-aside window in days (ss. 14 / 31). -/
def defaultSetAsideDays : Nat := 14

/-- Bounds for court-specified setting-aside window in days. -/
def minSetAsideDays : Nat := 1
def maxSetAsideDays : Nat := 365

/-- Count of statutory setting-aside grounds under Part 2 (s. 16(1)(a)-(i)) vs Part 3 (s. 33(1)). -/
def part2GroundsCount : Nat := 9
def part3GroundsCount : Nat := 3

/-- Validation bounds matching `facts/cap639_mainland_matrimonial_enforcement.json`. -/
def minYear : Nat := 1900
def maxYear : Nat := 2100
def maxAmountCents : Nat := 1000000000000000

/-- Exported Lean 4 theorem names embedded in Proof-Carrying JSON receipts. -/
def cap639LeanTheorems : List String := [
  "HKRules.Rules.Litigation.MainlandMatrimonial.eligible_requires_commencement_and_effectiveness",
  "HKRules.Rules.Litigation.MainlandMatrimonial.two_yr_window_applies_iff_care_or_maintenance",
  "HKRules.Rules.Litigation.MainlandMatrimonial.past_2yr_window_requires_leave",
  "HKRules.Rules.Litigation.MainlandMatrimonial.ready_requires_eligible_unblocked_and_expired",
  "HKRules.Rules.Litigation.MainlandMatrimonial.parallel_bar_carves_out_cap192_part_iia",
  "HKRules.Rules.Litigation.MainlandMatrimonial.reapplication_bar_iff_part3_set_aside",
  "HKRules.Rules.Litigation.MainlandMatrimonial.enforceable_maintenance_le_and_zero_unless_ready",
  "HKRules.Rules.Litigation.MainlandMatrimonial.days_remaining_zero_when_expired_or_unset",
  "HKRules.Rules.Litigation.MainlandMatrimonial.addMonthsClamped_valid_calendar",
  "HKRules.Rules.Litigation.MainlandMatrimonial.nextDay_valid_calendar",
  "HKRules.Rules.Litigation.MainlandMatrimonial.addDays_valid_calendar",
  "HKRules.Rules.Litigation.MainlandMatrimonial.toOrdinal_nextDay_succ"
]

/-- Order categories under Cap. 639 Schedule 2 (Part 2) and Part 3. -/
inductive OrderType where
  | careRelated
  | statusRelated
  | maintenanceRelated
  | divorceCertificate
  deriving Repr, DecidableEq

def OrderType.toSlug : OrderType → String
  | .careRelated => "care_related"
  | .statusRelated => "status_related"
  | .maintenanceRelated => "maintenance_related"
  | .divorceCertificate => "divorce_certificate"

def OrderType.statutoryPart : OrderType → String
  | .divorceCertificate => "part_3"
  | _ => "part_2"

def OrderType.windowMonths : OrderType → Nat
  | .careRelated => twoYrWindowMonths
  | .maintenanceRelated => twoYrWindowMonths
  | .statusRelated => 0
  | .divorceCertificate => 0

/-- Calendar-month addition with day clamped to the target month's length. -/
def addMonthsClamped (d : YMD) (months : Nat) : YMD :=
  let total := d.year * 12 + (d.month - 1) + months
  let year := total / 12
  let month := total % 12 + 1
  { year := year, month := month, day := min d.day (daysInMonth year month) }

/-- Advance a calendar date by exactly 1 Gregorian day. -/
def nextDay (d : YMD) : YMD :=
  if d.day < daysInMonth d.year d.month then
    { year := d.year, month := d.month, day := d.day + 1 }
  else if d.month < 12 then
    { year := d.year, month := d.month + 1, day := 1 }
  else
    { year := d.year + 1, month := 1, day := 1 }

/-- Advance a calendar date by `n` Gregorian days. -/
def addDays : YMD → Nat → YMD
  | d, 0 => d
  | d, n + 1 => addDays (nextDay d) n

/-- Days elapsed strictly before calendar year `y` in the proleptic Gregorian calendar. -/
def daysBeforeYear (y : Nat) : Nat :=
  if y == 0 then 0
  else
    let p := y - 1
    p * 365 + p / 4 - p / 100 + p / 400

/-- Days elapsed strictly before month `m` of year `y`. -/
def daysBeforeMonth (y m : Nat) : Nat :=
  let feb := if isLeapYear y then 29 else 28
  match m with
  | 1 => 0
  | 2 => 31
  | 3 => 31 + feb
  | 4 => 62 + feb
  | 5 => 92 + feb
  | 6 => 123 + feb
  | 7 => 153 + feb
  | 8 => 184 + feb
  | 9 => 215 + feb
  | 10 => 245 + feb
  | 11 => 276 + feb
  | 12 => 306 + feb
  | _ => 0

/-- Monotone proleptic Gregorian day ordinal. -/
def toOrdinal (d : YMD) : Nat :=
  daysBeforeYear d.year + daysBeforeMonth d.year d.month + d.day

/-- Input record for Cap. 639 evaluation. -/
structure Cap639Input where
  orderType : OrderType
  effectiveDate : YMD
  applicationDate : YMD
  isEffectiveInMainland : Bool := true
  hasNonCompliance : Bool := false
  firstNonComplianceDate : Option YMD := none
  leaveGranted : Bool := false
  maintenanceDefaultCents : Nat := 0
  noticeServedDate : Option YMD := none
  setAsideWindowDays : Nat := defaultSetAsideDays
  asOfDate : YMD
  setAsideApplicationPending : Bool := false
  setAsideGranted : Bool := false
  isCap192PartIIAClaim : Bool := false
  minorUnder18Involved : Bool := false
  deriving Repr, DecidableEq

/-- Output record matching `hk_cap639_mainland_matrimonial_eval`. -/
structure Cap639Result where
  orderType : OrderType
  statutoryPart : String
  jurisdictionCourt : String
  contrastCap645Court : String
  effectiveDate : YMD
  applicationDate : YMD
  asOfDate : YMD
  regimeInForce : Bool
  isEffectiveInMainland : Bool
  subjectTo2YrWindow : Bool
  registrationWindowMonths : Nat
  registrationDeadlineDate : Option YMD
  withinRegistrationWindow : Bool
  leaveRequired : Bool
  leaveGranted : Bool
  registrationOrRecognitionEligible : Bool
  settingAsideGroundsCount : Nat
  bestInterestsReviewRequired : Bool
  noticeServed : Bool
  setAsideWindowDays : Nat
  setAsideDeadlineDate : Option YMD
  setAsideWindowExpired : Bool
  daysRemainingToSetAside : Nat
  setAsideApplicationPending : Bool
  setAsideGranted : Bool
  enforcementOrRecognitionReady : Bool
  statusCode : String
  reapplicationBarredAfterSetAside : Bool
  parallelHkProceedingsBarred : Bool
  commonLawRecoveryBarred : Bool
  maintenanceDefaultCents : Nat
  enforceableMaintenanceCents : Nat
  deriving Repr, DecidableEq

/-- Registration deadline for 2-year orders with non-compliance (s. 9). -/
def evalRegDeadline (inp : Cap639Input) : Option YMD :=
  if decide (inp.orderType.windowMonths > 0) && inp.hasNonCompliance then
    inp.firstNonComplianceDate.map (fun d => addMonthsClamped d inp.orderType.windowMonths)
  else
    none

/-- Eligibility gate: commencement (>= 2022-02-15), Mainland effectiveness, and timely or leave. -/
def evalEligible (inp : Cap639Input) : Bool :=
  let regimeInForce := decide (inp.effectiveDate.toKey ≥ commencementCutoffKey)
  let withinRegWindow :=
    match evalRegDeadline inp with
    | none => true
    | some dl => decide (inp.applicationDate.toKey ≤ dl.toKey)
  regimeInForce && inp.isEffectiveInMainland && (withinRegWindow || inp.leaveGranted)

/-- Court-specified setting-aside deadline once notice is served (ss. 14 / 31). -/
def evalSetAsideDeadline (inp : Cap639Input) : Option YMD :=
  if evalEligible inp && !inp.setAsideGranted then
    inp.noticeServedDate.map (fun d => addDays d inp.setAsideWindowDays)
  else
    none

/-- Whether the court-specified setting-aside window has strictly expired as of `asOfDate`. -/
def evalWindowExpired (inp : Cap639Input) : Bool :=
  match evalSetAsideDeadline inp with
  | none => false
  | some dl => decide (dl.toKey < inp.asOfDate.toKey)

/-- Whether the registered order / recognized divorce certificate is ready for enforcement/reliance. -/
def evalReady (inp : Cap639Input) : Bool :=
  evalEligible inp && !inp.setAsideGranted && !inp.setAsideApplicationPending && evalWindowExpired inp

/-- Deterministic Cap. 639 evaluator. -/
def evalCap639 (inp : Cap639Input) : Cap639Result :=
  let part := inp.orderType.statutoryPart
  let windowMonths := inp.orderType.windowMonths
  let subjectTo2Yr := decide (windowMonths > 0)
  let regimeInForce := decide (inp.effectiveDate.toKey ≥ commencementCutoffKey)
  let regDeadline := evalRegDeadline inp
  let withinRegWindow :=
    match regDeadline with
    | none => true
    | some dl => decide (inp.applicationDate.toKey ≤ dl.toKey)
  let leaveRequired := !withinRegWindow
  let timelyOrLeave := withinRegWindow || inp.leaveGranted
  let eligible := evalEligible inp
  let groundsCount := if part == "part_3" then part3GroundsCount else part2GroundsCount
  let bestInterests := (part == "part_2") && inp.minorUnder18Involved
  let noticeServed := inp.noticeServedDate.isSome
  let setAsideDeadline := evalSetAsideDeadline inp
  let windowExpired := evalWindowExpired inp
  let daysRemaining :=
    match setAsideDeadline with
    | none => 0
    | some dl =>
      if inp.asOfDate.toKey ≤ dl.toKey then toOrdinal dl - toOrdinal inp.asOfDate else 0
  let ready := evalReady inp
  let reappBarred := (part == "part_3") && regimeInForce && inp.isEffectiveInMainland && inp.setAsideGranted
  let parallelBarred := (part == "part_2") && eligible && !inp.setAsideGranted && !inp.isCap192PartIIAClaim
  let commonLawBarred :=
    (part == "part_2") && (inp.orderType == .maintenanceRelated) && regimeInForce && inp.isEffectiveInMainland
  let enfMaint :=
    if inp.orderType == .maintenanceRelated && ready then inp.maintenanceDefaultCents else 0
  let statusCode :=
    if !regimeInForce then "pre_commencement"
    else if !inp.isEffectiveInMainland then "not_effective_in_mainland"
    else if !timelyOrLeave then "out_of_time_needs_leave"
    else if inp.setAsideGranted then "set_aside_granted"
    else if !noticeServed then "awaiting_notice_service"
    else if inp.setAsideApplicationPending then "set_aside_pending"
    else if !windowExpired then "within_set_aside_window"
    else "ready"
  {
    orderType := inp.orderType
    statutoryPart := part
    jurisdictionCourt := registeringCourt
    contrastCap645Court := contrastCap645Court
    effectiveDate := inp.effectiveDate
    applicationDate := inp.applicationDate
    asOfDate := inp.asOfDate
    regimeInForce := regimeInForce
    isEffectiveInMainland := inp.isEffectiveInMainland
    subjectTo2YrWindow := subjectTo2Yr
    registrationWindowMonths := windowMonths
    registrationDeadlineDate := regDeadline
    withinRegistrationWindow := withinRegWindow
    leaveRequired := leaveRequired
    leaveGranted := inp.leaveGranted
    registrationOrRecognitionEligible := eligible
    settingAsideGroundsCount := groundsCount
    bestInterestsReviewRequired := bestInterests
    noticeServed := noticeServed
    setAsideWindowDays := inp.setAsideWindowDays
    setAsideDeadlineDate := setAsideDeadline
    setAsideWindowExpired := windowExpired
    daysRemainingToSetAside := daysRemaining
    setAsideApplicationPending := inp.setAsideApplicationPending
    setAsideGranted := inp.setAsideGranted
    enforcementOrRecognitionReady := ready
    statusCode := statusCode
    reapplicationBarredAfterSetAside := reappBarred
    parallelHkProceedingsBarred := parallelBarred
    commonLawRecoveryBarred := commonLawBarred
    maintenanceDefaultCents := inp.maintenanceDefaultCents
    enforceableMaintenanceCents := enfMaint
  }

/-! ## General Property Theorems (Lean 4.36.0 Kernel) -/

/-- Registration or recognition eligibility requires commencement (>= 2022-02-15) and Mainland effectiveness. -/
theorem eligible_requires_commencement_and_effectiveness (inp : Cap639Input)
    (h : (evalCap639 inp).registrationOrRecognitionEligible = true) :
    inp.effectiveDate.toKey ≥ commencementCutoffKey ∧ inp.isEffectiveInMainland = true := by
  change evalEligible inp = true at h
  unfold evalEligible at h
  simp only [Bool.and_eq_true, decide_eq_true_eq] at h
  exact ⟨h.1.1, h.1.2⟩

/-- The 2-year non-compliance window applies iff the order is care-related or maintenance-related. -/
theorem two_yr_window_applies_iff_care_or_maintenance (inp : Cap639Input) :
    (evalCap639 inp).subjectTo2YrWindow = true ↔
      inp.orderType = .careRelated ∨ inp.orderType = .maintenanceRelated := by
  unfold evalCap639 OrderType.windowMonths twoYrWindowMonths
  cases inp.orderType <;> simp

/-- A 2-year order applied for after its registration deadline is eligible only with District Court leave. -/
theorem past_2yr_window_requires_leave (inp : Cap639Input) (dl : YMD)
    (hDl : (evalCap639 inp).registrationDeadlineDate = some dl)
    (hPast : dl.toKey < inp.applicationDate.toKey)
    (hElig : (evalCap639 inp).registrationOrRecognitionEligible = true) :
    inp.leaveGranted = true := by
  change evalRegDeadline inp = some dl at hDl
  change evalEligible inp = true at hElig
  unfold evalEligible at hElig
  rw [hDl] at hElig
  simp only [Bool.and_eq_true, Bool.or_eq_true, decide_eq_true_eq] at hElig
  rcases hElig.2 with hWithin | hLeave
  · omega
  · exact hLeave

/-- Enforcement or recognition readiness requires eligibility, no set-aside/pending block, notice served, and expiry. -/
theorem ready_requires_eligible_unblocked_and_expired (inp : Cap639Input)
    (h : (evalCap639 inp).enforcementOrRecognitionReady = true) :
    (evalCap639 inp).registrationOrRecognitionEligible = true ∧
      inp.setAsideGranted = false ∧
      inp.setAsideApplicationPending = false ∧
      ∃ dl, (evalCap639 inp).setAsideDeadlineDate = some dl ∧ dl.toKey < inp.asOfDate.toKey := by
  change evalReady inp = true at h
  unfold evalReady at h
  simp only [Bool.and_eq_true, Bool.not_eq_true'] at h
  refine ⟨h.1.1.1, h.1.1.2, h.1.2, ?_⟩
  have hExp : evalWindowExpired inp = true := h.2
  unfold evalWindowExpired at hExp
  cases hDl : evalSetAsideDeadline inp with
  | none =>
    rw [hDl] at hExp
    cases hExp
  | some dl =>
    rw [hDl] at hExp
    simp only [decide_eq_true_eq] at hExp
    exact ⟨dl, hDl, hExp⟩

/-- The s. 27 parallel-proceedings bar never applies to Cap. 192 Part IIA claims or after set-aside. -/
theorem parallel_bar_carves_out_cap192_part_iia (inp : Cap639Input) :
    (inp.isCap192PartIIAClaim = true → (evalCap639 inp).parallelHkProceedingsBarred = false) ∧
      (inp.setAsideGranted = true → (evalCap639 inp).parallelHkProceedingsBarred = false) := by
  constructor
  · intro hClaim
    unfold evalCap639
    simp [hClaim]
  · intro hSet
    unfold evalCap639
    simp [hSet]

/-- The s. 34 re-application bar applies iff a qualifying post-commencement effective Part 3 divorce certificate order is set aside. -/
theorem reapplication_bar_iff_part3_set_aside (inp : Cap639Input) :
    (evalCap639 inp).reapplicationBarredAfterSetAside = true ↔
      inp.orderType = .divorceCertificate ∧
        inp.effectiveDate.toKey ≥ commencementCutoffKey ∧
        inp.isEffectiveInMainland = true ∧
        inp.setAsideGranted = true := by
  unfold evalCap639 OrderType.statutoryPart
  cases inp.orderType <;> simp [Bool.and_eq_true, decide_eq_true_eq, and_assoc]

/-- Enforceable maintenance cents never exceed default cents, and equal 0 unless maintenance-related and ready. -/
theorem enforceable_maintenance_le_and_zero_unless_ready (inp : Cap639Input) :
    (evalCap639 inp).enforceableMaintenanceCents ≤ inp.maintenanceDefaultCents ∧
      ((evalCap639 inp).enforcementOrRecognitionReady = false ∨ inp.orderType ≠ .maintenanceRelated →
        (evalCap639 inp).enforceableMaintenanceCents = 0) := by
  constructor
  · change (if (inp.orderType == .maintenanceRelated && evalReady inp) = true then inp.maintenanceDefaultCents else 0) ≤ inp.maintenanceDefaultCents
    cases (inp.orderType == .maintenanceRelated && evalReady inp) <;> simp
  · intro h
    change (if (inp.orderType == .maintenanceRelated && evalReady inp) = true then inp.maintenanceDefaultCents else 0) = 0
    rcases h with hNotReady | hNotMaint
    · change evalReady inp = false at hNotReady
      simp [hNotReady]
    · have hBeq : (inp.orderType == .maintenanceRelated) = false := by
        cases hT : inp.orderType <;> simp_all
      simp [hBeq]

/-- Days remaining to set aside is 0 whenever no deadline exists or the window has expired. -/
theorem days_remaining_zero_when_expired_or_unset (inp : Cap639Input) :
    ((evalCap639 inp).setAsideDeadlineDate = none → (evalCap639 inp).daysRemainingToSetAside = 0) ∧
      ((evalCap639 inp).setAsideWindowExpired = true → (evalCap639 inp).daysRemainingToSetAside = 0) := by
  constructor
  · intro hNone
    change evalSetAsideDeadline inp = none at hNone
    change (match evalSetAsideDeadline inp with | none => 0 | some dl => if inp.asOfDate.toKey ≤ dl.toKey then toOrdinal dl - toOrdinal inp.asOfDate else 0) = 0
    rw [hNone]
  · intro hExp
    change evalWindowExpired inp = true at hExp
    unfold evalWindowExpired at hExp
    change (match evalSetAsideDeadline inp with | none => 0 | some dl => if inp.asOfDate.toKey ≤ dl.toKey then toOrdinal dl - toOrdinal inp.asOfDate else 0) = 0
    cases hDl : evalSetAsideDeadline inp with
    | none => rfl
    | some dl =>
      rw [hDl] at hExp
      simp only [decide_eq_true_eq] at hExp
      have hNotLe : ¬ (inp.asOfDate.toKey ≤ dl.toKey) := by omega
      simp [hNotLe]

private theorem daysInMonth_pos (y m : Nat) (hmLo : 1 ≤ m) (hmHi : m ≤ 12) :
    1 ≤ daysInMonth y m := by
  unfold daysInMonth
  match m with
  | 1 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 => simp
  | 2 => cases isLeapYear y <;> simp
  | 0 | _ + 13 => omega

/-- `addMonthsClamped` always produces a valid calendar month (1..12) and day (1..daysInMonth) when `d.day ≥ 1`. -/
theorem addMonthsClamped_valid_calendar (d : YMD) (months : Nat) (hDay : 1 ≤ d.day) :
    let r := addMonthsClamped d months
    1 ≤ r.month ∧ r.month ≤ 12 ∧ 1 ≤ r.day ∧ r.day ≤ daysInMonth r.year r.month := by
  unfold addMonthsClamped
  dsimp only
  have hmLo : 1 ≤ (d.year * 12 + (d.month - 1) + months) % 12 + 1 := by omega
  have hmHi : (d.year * 12 + (d.month - 1) + months) % 12 + 1 ≤ 12 := by omega
  have hDimPos := daysInMonth_pos ((d.year * 12 + (d.month - 1) + months) / 12)
    ((d.year * 12 + (d.month - 1) + months) % 12 + 1) hmLo hmHi
  exact ⟨hmLo, hmHi, Nat.le_min.mpr ⟨hDay, hDimPos⟩, Nat.min_le_right _ _⟩

/-- `nextDay` preserves calendar validity (`1 ≤ month ≤ 12` and `1 ≤ day ≤ daysInMonth`). -/
theorem nextDay_valid_calendar (d : YMD)
    (hmLo : 1 ≤ d.month) (hmHi : d.month ≤ 12)
    (hdLo : 1 ≤ d.day) (_hdHi : d.day ≤ daysInMonth d.year d.month) :
    let r := nextDay d
    1 ≤ r.month ∧ r.month ≤ 12 ∧ 1 ≤ r.day ∧ r.day ≤ daysInMonth r.year r.month := by
  unfold nextDay
  by_cases h1 : d.day < daysInMonth d.year d.month
  · simp only [h1, ↓reduceIte]
    exact ⟨hmLo, hmHi, by omega, by omega⟩
  · simp only [h1, ↓reduceIte]
    by_cases h2 : d.month < 12
    · simp only [h2, ↓reduceIte]
      have hDimPos := daysInMonth_pos d.year (d.month + 1) (by omega) (by omega)
      exact ⟨by omega, by omega, by omega, hDimPos⟩
    · simp only [h2, ↓reduceIte]
      simp [daysInMonth]

/-- `addDays` preserves calendar validity for any non-negative day offset `n`. -/
theorem addDays_valid_calendar (d : YMD) (n : Nat)
    (hmLo : 1 ≤ d.month) (hmHi : d.month ≤ 12)
    (hdLo : 1 ≤ d.day) (hdHi : d.day ≤ daysInMonth d.year d.month) :
    let r := addDays d n
    1 ≤ r.month ∧ r.month ≤ 12 ∧ 1 ≤ r.day ∧ r.day ≤ daysInMonth r.year r.month := by
  induction n generalizing d with
  | zero => exact ⟨hmLo, hmHi, hdLo, hdHi⟩
  | succ k ih =>
    have hNext := nextDay_valid_calendar d hmLo hmHi hdLo hdHi
    exact ih (nextDay d) hNext.1 hNext.2.1 hNext.2.2.1 hNext.2.2.2

private theorem div_succ_step (k m : Nat) (hm : 0 < m) :
    (k + 1) / m = k / m + (if (k + 1) % m = 0 then 1 else 0) := by
  have hk := Nat.div_add_mod k m
  have hModK : k % m < m := Nat.mod_lt k hm
  by_cases hZ : (k + 1) % m = 0
  · simp only [hZ, ↓reduceIte]
    have hEq := Nat.div_add_mod (k + 1) m
    rw [hZ, Nat.add_zero] at hEq
    have hLo : (k / m + 1) * m ≤ k + 1 := by
      have h1 : m * (k / m) ≤ k := by omega
      have h2 : k + 1 = m * ((k + 1) / m) := hEq.symm
      have h3 : k / m < (k + 1) / m := by
        have hMul : m * (k / m) < m * ((k + 1) / m) := by omega
        exact Nat.lt_of_mul_lt_mul_left hMul
      have h4 : k / m + 1 ≤ (k + 1) / m := h3
      have h5 : m * (k / m + 1) ≤ m * ((k + 1) / m) := Nat.mul_le_mul_left m h4
      rw [Nat.mul_comm] at h5
      omega
    have hHi : k + 1 < (k / m + 2) * m := by
      rw [Nat.add_mul]
      have : m * (k / m) = k / m * m := Nat.mul_comm m (k / m)
      omega
    have hAns : (k + 1) / m = k / m + 1 := by
      have hL := (Nat.le_div_iff_mul_le hm).mpr hLo
      have hU := (Nat.div_lt_iff_lt_mul hm).mpr hHi
      omega
    exact hAns
  · simp only [hZ, ↓reduceIte, Nat.add_zero]
    have hLo : k / m * m ≤ k + 1 := by
      have : m * (k / m) = k / m * m := Nat.mul_comm m (k / m)
      omega
    have hHi : k + 1 < (k / m + 1) * m := by
      have h1 : m * (k / m) = k / m * m := Nat.mul_comm m (k / m)
      have h2 : (k / m + 1) * m = k / m * m + m := Nat.add_mul (k / m) 1 m |> fun e => by simpa using e
      have hNotEq : k + 1 ≠ (k / m + 1) * m := by
        intro hEq
        have hMod0 : (k + 1) % m = 0 := by
          rw [hEq, Nat.mul_mod_left]
        exact hZ hMod0
      omega
    have hL := (Nat.le_div_iff_mul_le hm).mpr hLo
    have hU := (Nat.div_lt_iff_lt_mul hm).mpr hHi
    omega

private theorem daysBeforeYear_succ (y : Nat) (hy : 1 ≤ y) :
    daysBeforeYear (y + 1) = daysBeforeYear y + (if isLeapYear y then 366 else 365) := by
  cases y with
  | zero => omega
  | succ k =>
    unfold daysBeforeYear isLeapYear
    have hNe : ¬ (k + 1 = 0) := Nat.succ_ne_zero k
    have hNe2 : ¬ (k + 2 = 0) := Nat.succ_ne_zero (k + 1)
    simp only [beq_iff_eq, hNe, hNe2, ↓reduceIte, Nat.add_sub_cancel]
    have hDiv4 := div_succ_step k 4 (by omega)
    have hDiv100 := div_succ_step k 100 (by omega)
    have hDiv400 := div_succ_step k 400 (by omega)
    have hSub : k / 100 ≤ k / 4 := by
      have h := Nat.div_add_mod k 100
      have h2 := Nat.div_add_mod k 4
      omega
    have hSub2 : (k + 1) / 100 ≤ (k + 1) / 4 := by
      have h := Nat.div_add_mod (k + 1) 100
      have h2 := Nat.div_add_mod (k + 1) 4
      omega
    by_cases c400 : (k + 1) % 400 = 0
    · have c100 : (k + 1) % 100 = 0 := by omega
      have c4 : (k + 1) % 4 = 0 := by omega
      simp [c4, c100, c400] at hDiv4 hDiv100 hDiv400 ⊢
      omega
    · by_cases c100 : (k + 1) % 100 = 0
      · have c4 : (k + 1) % 4 = 0 := by omega
        simp [c4, c100, c400] at hDiv4 hDiv100 hDiv400 ⊢
        omega
      · by_cases c4 : (k + 1) % 4 = 0
        · simp [c4, c100, c400] at hDiv4 hDiv100 hDiv400 ⊢
          omega
        · simp [c4, c100, c400] at hDiv4 hDiv100 hDiv400 ⊢
          omega

private theorem daysBeforeMonth_succ (y m : Nat) (hmLo : 1 ≤ m) (hmHi : m ≤ 11) :
    daysBeforeMonth y (m + 1) = daysBeforeMonth y m + daysInMonth y m := by
  unfold daysBeforeMonth daysInMonth
  match m with
  | 1 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 => simp; try omega
  | 2 => cases isLeapYear y <;> simp <;> omega
  | 0 | _ + 12 => omega

/-- Advancing any valid Gregorian calendar date by `nextDay` increments `toOrdinal` by exactly `1`. -/
theorem toOrdinal_nextDay_succ (d : YMD)
    (hy : 1 ≤ d.year) (hmLo : 1 ≤ d.month) (hmHi : d.month ≤ 12)
    (hdHi : d.day ≤ daysInMonth d.year d.month) :
    toOrdinal (nextDay d) = toOrdinal d + 1 := by
  unfold nextDay toOrdinal
  by_cases h1 : d.day < daysInMonth d.year d.month
  · simp only [h1, ↓reduceIte]
    omega
  · have hdEq : d.day = daysInMonth d.year d.month := by omega
    simp only [h1, ↓reduceIte]
    by_cases h2 : d.month < 12
    · simp only [h2, ↓reduceIte, hdEq]
      have hStep := daysBeforeMonth_succ d.year d.month hmLo (by omega)
      omega
    · have hmEq : d.month = 12 := by omega
      simp only [hmEq, hdEq, Nat.lt_irrefl, ↓reduceIte, daysBeforeMonth, daysInMonth]
      rw [daysBeforeYear_succ d.year hy]
      cases isLeapYear d.year <;> simp <;> omega

/-! ## Strict CLI Parser & Proof-Carrying JSON Receipt -/

private def jOptYmd : Option YMD → String
  | none => "null"
  | some d => jStr d.toISO

private def isDigitsOnly (s : String) : Bool :=
  !s.isEmpty && s.all (fun c => '0' ≤ c && c ≤ '9')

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

private def parseStrictIsoDate (label s : String) : Except String YMD :=
  match s.splitOn "-" with
  | [yStr, mStr, dStr] =>
    if yStr.length == 4 && mStr.length == 2 && dStr.length == 2 &&
        isDigitsOnly yStr && isDigitsOnly mStr && isDigitsOnly dStr then
      match yStr.toNat?, mStr.toNat?, dStr.toNat? with
      | some y, some m, some d =>
        let maxDay := daysInMonth y m
        if y ≥ minYear && y ≤ maxYear && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ maxDay then
          .ok { year := y, month := m, day := d }
        else
          .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
      | _, _, _ => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
    else
      .error s!"Invalid YYYY-MM-DD date for {label}: {s}"
  | _ => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseOptionalIsoDate (label s : String) : Except String (Option YMD) :=
  if s == "none" then .ok none
  else (parseStrictIsoDate label s).map some

private def parseOrderType (s : String) : Except String OrderType :=
  match s with
  | "care_related" => .ok .careRelated
  | "status_related" => .ok .statusRelated
  | "maintenance_related" => .ok .maintenanceRelated
  | "divorce_certificate" => .ok .divorceCertificate
  | _ => .error s!"Invalid order_type: {s}"

/-- Serialize a `Cap639Result` into its canonical Proof-Carrying JSON receipt. -/
def renderCap639JsonReceipt (r : Cap639Result) : String :=
  jObj [
    ("ok", jBool true),
    ("rule_id", jStr cap639RuleId),
    ("verification_tier", jStr cap639VerificationTier),
    ("order_type", jStr r.orderType.toSlug),
    ("statutory_part", jStr r.statutoryPart),
    ("jurisdiction_court", jStr r.jurisdictionCourt),
    ("contrast_cap645_court", jStr r.contrastCap645Court),
    ("effective_date", jStr r.effectiveDate.toISO),
    ("application_date", jStr r.applicationDate.toISO),
    ("as_of_date", jStr r.asOfDate.toISO),
    ("regime_in_force", jBool r.regimeInForce),
    ("is_effective_in_mainland", jBool r.isEffectiveInMainland),
    ("subject_to_2yr_window", jBool r.subjectTo2YrWindow),
    ("registration_window_months", jNat r.registrationWindowMonths),
    ("registration_deadline_date", jOptYmd r.registrationDeadlineDate),
    ("within_registration_window", jBool r.withinRegistrationWindow),
    ("leave_required", jBool r.leaveRequired),
    ("leave_granted", jBool r.leaveGranted),
    ("registration_or_recognition_eligible", jBool r.registrationOrRecognitionEligible),
    ("setting_aside_grounds_count", jNat r.settingAsideGroundsCount),
    ("best_interests_review_required", jBool r.bestInterestsReviewRequired),
    ("notice_served", jBool r.noticeServed),
    ("set_aside_window_days", jNat r.setAsideWindowDays),
    ("set_aside_deadline_date", jOptYmd r.setAsideDeadlineDate),
    ("set_aside_window_expired", jBool r.setAsideWindowExpired),
    ("days_remaining_to_set_aside", jNat r.daysRemainingToSetAside),
    ("set_aside_application_pending", jBool r.setAsideApplicationPending),
    ("set_aside_granted", jBool r.setAsideGranted),
    ("enforcement_or_recognition_ready", jBool r.enforcementOrRecognitionReady),
    ("status_code", jStr r.statusCode),
    ("reapplication_barred_after_set_aside", jBool r.reapplicationBarredAfterSetAside),
    ("parallel_hk_proceedings_barred", jBool r.parallelHkProceedingsBarred),
    ("common_law_recovery_barred", jBool r.commonLawRecoveryBarred),
    ("maintenance_default_cents", jNat r.maintenanceDefaultCents),
    ("enforceable_maintenance_cents", jNat r.enforceableMaintenanceCents),
    ("lean_theorems", jArr (cap639LeanTheorems.map jStr))
  ]

/--
  `hk-rules cap639-matrimonial <order_type> <effective_date> <application_date>
  <is_effective_in_mainland 0|1> <has_non_compliance 0|1> <first_non_compliance_date|none>
  <leave_granted 0|1> <maintenance_default_cents> <notice_served_date|none>
  <set_aside_window_days> <as_of_date|none> <set_aside_application_pending 0|1>
  <set_aside_granted 0|1> <is_cap192_part_iia_claim 0|1> <minor_under_18_involved 0|1>`
-/
def evalCap639Cli
    (orderStr effStr appStr isEffStr hasNcStr firstNcStr leaveStr maintStr noticeStr
      windowStr asOfStr pendStr setAsideStr cap192Str minorStr : String) : Except String String := do
  let orderType ← parseOrderType orderStr
  let effDt ← parseStrictIsoDate "effective_date" effStr
  let appDt ← parseStrictIsoDate "application_date" appStr
  if appDt.toKey < effDt.toKey then
    throw "Field 'application_date' must be on or after 'effective_date'."
  let isEff ← parseStrictBool01 "is_effective_in_mainland" isEffStr
  let hasNc ← parseStrictBool01 "has_non_compliance" hasNcStr
  let firstNcOpt ← parseOptionalIsoDate "first_non_compliance_date" firstNcStr
  let leaveGranted ← parseStrictBool01 "leave_granted" leaveStr
  let maintCents ← parseStrictNatIn "maintenance_default_cents" 0 maxAmountCents maintStr
  let noticeOpt ← parseOptionalIsoDate "notice_served_date" noticeStr
  match noticeOpt with
  | some nDt =>
    if nDt.toKey < appDt.toKey then
      throw "Field 'notice_served_date' must be on or after 'application_date'."
  | none => pure ()
  let windowDays ← parseStrictNatIn "set_aside_window_days" minSetAsideDays maxSetAsideDays windowStr
  let asOfOpt ← parseOptionalIsoDate "as_of_date" asOfStr
  let asOfDt := asOfOpt.getD (noticeOpt.getD appDt)
  if asOfDt.toKey < appDt.toKey then
    throw "Field 'as_of_date' must be on or after 'application_date'."
  match noticeOpt with
  | some nDt =>
    if asOfDt.toKey < nDt.toKey then
      throw "Field 'as_of_date' must be on or after 'notice_served_date'."
  | none => pure ()
  let pending ← parseStrictBool01 "set_aside_application_pending" pendStr
  let granted ← parseStrictBool01 "set_aside_granted" setAsideStr
  let cap192 ← parseStrictBool01 "is_cap192_part_iia_claim" cap192Str
  let minor ← parseStrictBool01 "minor_under_18_involved" minorStr
  if maintCents > 0 && orderType != .maintenanceRelated then
    throw "Field 'maintenance_default_cents' must be 0 unless order_type is 'maintenance_related'."
  if maintCents > 0 && !hasNc then
    throw "Field 'maintenance_default_cents' must be 0 when has_non_compliance is false."
  let subj2Yr := orderType.windowMonths > 0
  if subj2Yr && hasNc then
    match firstNcOpt with
    | none => throw "Field 'first_non_compliance_date' is required when has_non_compliance is true."
    | some ncDt =>
      if ncDt.toKey < effDt.toKey || ncDt.toKey > appDt.toKey then
        throw "Field 'first_non_compliance_date' must be between 'effective_date' and 'application_date'."
  else
    if firstNcOpt.isSome then
      throw "Field 'first_non_compliance_date' is only permitted for care_related or maintenance_related orders with has_non_compliance=true."
  if pending && granted then
    throw "Fields 'set_aside_application_pending' and 'set_aside_granted' cannot both be true."
  let inp : Cap639Input := {
    orderType := orderType
    effectiveDate := effDt
    applicationDate := appDt
    isEffectiveInMainland := isEff
    hasNonCompliance := hasNc
    firstNonComplianceDate := firstNcOpt
    leaveGranted := leaveGranted
    maintenanceDefaultCents := maintCents
    noticeServedDate := noticeOpt
    setAsideWindowDays := windowDays
    asOfDate := asOfDt
    setAsideApplicationPending := pending
    setAsideGranted := granted
    isCap192PartIIAClaim := cap192
    minorUnder18Involved := minor
  }
  return renderCap639JsonReceipt (evalCap639 inp)

private def runCap639Cli (args : List String) : IO UInt32 := do
  match args with
  | [orderStr, effStr, appStr, isEffStr, hasNcStr, firstNcStr, leaveStr, maintStr,
     noticeStr, windowStr, asOfStr, pendStr, setAsideStr, cap192Str, minorStr] =>
    match evalCap639Cli orderStr effStr appStr isEffStr hasNcStr firstNcStr leaveStr maintStr
        noticeStr windowStr asOfStr pendStr setAsideStr cap192Str minorStr with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules cap639-matrimonial <order_type> <effective_date> <application_date> <is_effective_in_mainland 0|1> <has_non_compliance 0|1> <first_non_compliance_date|none> <leave_granted 0|1> <maintenance_default_cents> <notice_served_date|none> <set_aside_window_days> <as_of_date|none> <set_aside_application_pending 0|1> <set_aside_granted 0|1> <is_cap192_part_iia_claim 0|1> <minor_under_18_involved 0|1>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap639-matrimonial", runCap639Cli)
]

end HKRules.Rules.Litigation.MainlandMatrimonial
