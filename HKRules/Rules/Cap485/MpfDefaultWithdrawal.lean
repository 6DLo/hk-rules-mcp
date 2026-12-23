/-
  HKRules.Rules.Cap485.MpfDefaultWithdrawal
  Clean-room formalization of the Mandatory Provident Fund Schemes Ordinance
  (Cap. 485 ss. 7A, 15, 18, 43B) and Mandatory Provident Fund Schemes (General)
  Regulation (Cap. 485A ss. 122, 139, 159-165, 207, Sch. 4), mirroring
  `eval_cap485_mpf_default` in `hk_rules_mcp/rules/cap485_mpf_default_withdrawal.py`:
  - 10th-day contribution day rollover across Saturday, Sunday, public holidays,
    and severe-weather / eMPF suspension days (Cap. 485A s. 122)
  - New employee 60th-day enrolment anchor for first mandatory contribution
  - Flat 5% (500 bps) s. 18 default surcharge credited to employee MPF accounts
    vs separate max(HK$5,000, 10%) MPFA administrative financial penalty
  - Criminal prosecution ceilings (s. 43B): deducted (HK$450,000 / 4 years) vs
    undeducted (HK$350,000 / 3 years)
  - Monthly pay-record breach penalties (Cap. 485A s. 139): HK$10k / HK$20k / HK$50k
  - Normal retirement (age 65) and 6 statutory early-withdrawal gates (ss. 159-165)

  Every exported theorem is stated about `evalMpfDefault` or its exact helper
  definitions called by the `hk-rules cap485-mpf-default` CLI.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap485.MpfDefaultWithdrawal

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum dayOfWeek isSaturdayDay isSundayDay)

/-! ## Parameters -/

def ruleId : String := "hk_statutes.cap485.mpf_default_withdrawal"
def contributionDayOfMonth : Nat := 10
def enrolDayAnchor : Nat := 60
def s18SurchargeRateBps : Nat := 500
def paymentNoticeObjectionDays : Nat := 14
def unenactedBillDayThreshold : Nat := 120
def adminPenaltyFloorCents : Nat := 500000
def criminalUndeductedMaxFineCents : Nat := 35000000
def criminalUndeductedMaxImprisonmentYears : Nat := 3
def criminalDeductedMaxFineCents : Nat := 45000000
def criminalDeductedMaxImprisonmentYears : Nat := 4
def payRecordPenalty1stCents : Nat := 1000000
def payRecordPenalty2ndCents : Nat := 2000000
def payRecordPenaltySubsequentCents : Nat := 5000000
def normalRetirementAge : Nat := 65
def earlyRetirementAge : Nat := 60
def terminalIllnessMaxMonths : Nat := 12
def smallBalanceMaxCents : Nat := 500000
def smallBalanceMinMonths : Nat := 12

def leanTheorems : List String := [
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_saturday_blocks_contribution_day",
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_contribution_day_ge_raw_and_unblocked",
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_s18_surcharge_zero_when_timely_or_zero",
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_s18_surcharge_and_admin_floor",
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_s18_surcharge_and_admin_monotone",
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_withheld_employee_deduction_stricter",
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_pay_record_penalty_monotone",
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_early_retirement_vs_normal_retirement",
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_small_balance_and_once_departure_gates",
  "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_terminal_illness_cert_window_and_death"
]

inductive WithdrawalGround where
  | none
  | normalRetirement65
  | earlyRetirement
  | permanentDeparture
  | totalIncapacity
  | terminalIllness
  | smallBalance
  | death
  deriving Repr, DecidableEq

def WithdrawalGround.toSlug : WithdrawalGround → String
  | .none => "none"
  | .normalRetirement65 => "normal_retirement_65"
  | .earlyRetirement => "early_retirement"
  | .permanentDeparture => "permanent_departure"
  | .totalIncapacity => "total_incapacity"
  | .terminalIllness => "terminal_illness"
  | .smallBalance => "small_balance"
  | .death => "death"

def WithdrawalGround.ofSlug? : String → Option WithdrawalGround
  | "none" => some .none
  | "normal_retirement_65" => some .normalRetirement65
  | "early_retirement" => some .earlyRetirement
  | "permanent_departure" => some .permanentDeparture
  | "total_incapacity" => some .totalIncapacity
  | "terminal_illness" => some .terminalIllness
  | "small_balance" => some .smallBalance
  | "death" => some .death
  | _ => Option.none

def WithdrawalGround.citation : WithdrawalGround → String
  | .none => "none"
  | .normalRetirement65 => "Cap. 485 s. 15(1); Cap. 485A s. 159"
  | .earlyRetirement => "Cap. 485 s. 15(2); Cap. 485A s. 160"
  | .permanentDeparture => "Cap. 485 s. 15(2); Cap. 485A s. 163"
  | .totalIncapacity => "Cap. 485 s. 15(2); Cap. 485A s. 164"
  | .terminalIllness => "Cap. 485 s. 15(2); Cap. 485A s. 164A"
  | .smallBalance => "Cap. 485 s. 15(2); Cap. 485A s. 165"
  | .death => "Cap. 485 s. 15(4); Cap. 485A s. 161"

/-! ## Core Arithmetic & Rollover Helpers -/

def tenthOfNextMonth (d : YMD) : YMD :=
  if d.month == 12 then
    { year := d.year + 1, month := 1, day := contributionDayOfMonth }
  else
    { year := d.year, month := d.month + 1, day := contributionDayOfMonth }

/-- Cap. 485A s. 122 blocked day: Saturday, Sunday, public holiday, or severe weather / eMPF suspension day. -/
def isContributionBlockedDay (holidayDays weatherDays : List Nat) (z : Nat) : Bool :=
  isSaturdayDay z || isSundayDay z || holidayDays.contains z || weatherDays.contains z

/-- Fuel-bounded forward rollover returning `some (effectiveDayNum, skippedDayNums)`. -/
def rolloverContributionDay (holidayDays weatherDays : List Nat) : Nat → Nat → Option (Nat × List Nat)
  | 0, cur =>
    if isContributionBlockedDay holidayDays weatherDays cur then Option.none else some (cur, [])
  | fuel + 1, cur =>
    if isContributionBlockedDay holidayDays weatherDays cur then
      match rolloverContributionDay holidayDays weatherDays fuel (cur + 1) with
      | some (finalDay, skipped) => some (finalDay, cur :: skipped)
      | Option.none => Option.none
    else
      some (cur, [])

/-- Exact half-up integer percentage in basis points. -/
def pctHalfUpBps (cents rateBps : Nat) : Nat :=
  (cents * rateBps + 5000) / 10000

def calcS18SurchargeCents (arrearsCents : Nat) : Nat :=
  pctHalfUpBps arrearsCents s18SurchargeRateBps

def calcAdminPenaltyCents (arrearsCents : Nat) : Nat :=
  Nat.max adminPenaltyFloorCents (arrearsCents / 10)

def calcPayRecordPenaltyCents (issuedWithin7Wd : Bool) (priorBreaches : Nat) : Nat :=
  if issuedWithin7Wd then
    0
  else if priorBreaches == 0 then
    payRecordPenalty1stCents
  else if priorBreaches == 1 then
    payRecordPenalty2ndCents
  else
    payRecordPenaltySubsequentCents

/-! ## Input & Output Structures -/

structure MpfDefaultInput where
  contributionPeriodEndDate : YMD
  isFirstContribution : Bool
  employmentStartDate? : Option YMD
  paymentDate? : Option YMD
  severeWeatherDays : List Nat
  arrearsCents : Nat
  deductedEmployeeShare : Bool
  payRecordIssuedWithin7Wd : Bool
  priorPayRecordBreaches : Nat
  paymentNoticeDate? : Option YMD
  withdrawalGround : WithdrawalGround
  memberAgeYears : Nat
  ceasedAllEmploymentDeclared : Bool
  priorPermanentDepartureClaimed : Bool
  departureStatutoryDeclaration : Bool
  nonHkResidencyProof : Bool
  totalIncapacityMedicalCert : Bool
  terminalIllnessMedicalCert : Bool
  terminalIllnessCertAgeMonths : Nat
  accountBalanceCents : Nat
  otherSchemesBalanceCents : Nat
  monthsSinceLastContribution : Nat
  noIntentToWorkDeclared : Bool
  deathClaimByPersonalRep : Bool
  deriving Repr, DecidableEq

structure MpfDefaultResult where
  rawContributionDay : Nat
  effectiveContributionDay : Nat
  skippedDays : List Nat
  daysLate : Nat
  isDefault : Bool
  s18SurchargeCents : Nat
  adminFinancialPenaltyCents : Nat
  unenactedTwoTierBillFlagged : Bool
  criminalTier : String
  criminalMaxFineCents : Nat
  criminalMaxImprisonmentYears : Nat
  payRecordPenaltyCents : Nat
  totalCreditedToEmployeeAccountsCents : Nat
  totalMonetaryExposureEmployerCents : Nat
  objectionDeadlineDay? : Option Nat
  withdrawalEligible : Bool
  withdrawalDisqualificationReasons : List String
  deriving Repr, DecidableEq

def evalWithdrawal (inp : MpfDefaultInput) : Bool × List String :=
  match inp.withdrawalGround with
  | .none => (false, [])
  | .normalRetirement65 =>
    let reasons := if inp.memberAgeYears < normalRetirementAge then ["age_below_65"] else []
    (reasons.isEmpty, reasons)
  | .earlyRetirement =>
    let r1 := if inp.memberAgeYears < earlyRetirementAge then ["age_below_60"] else []
    let r2 := if !inp.ceasedAllEmploymentDeclared then ["missing_cessation_declaration"] else []
    let reasons := r1 ++ r2
    (reasons.isEmpty, reasons)
  | .permanentDeparture =>
    let r1 := if inp.priorPermanentDepartureClaimed then ["prior_permanent_departure_claimed"] else []
    let r2 := if !inp.departureStatutoryDeclaration then ["missing_departure_statutory_declaration"] else []
    let r3 := if !inp.nonHkResidencyProof then ["missing_non_hk_residency_proof"] else []
    let reasons := r1 ++ r2 ++ r3
    (reasons.isEmpty, reasons)
  | .totalIncapacity =>
    let reasons := if !inp.totalIncapacityMedicalCert then ["missing_total_incapacity_medical_cert"] else []
    (reasons.isEmpty, reasons)
  | .terminalIllness =>
    let r1 := if !inp.terminalIllnessMedicalCert then ["missing_terminal_illness_medical_cert"] else []
    let r2 := if inp.terminalIllnessCertAgeMonths > terminalIllnessMaxMonths then ["terminal_illness_cert_expired"] else []
    let reasons := r1 ++ r2
    (reasons.isEmpty, reasons)
  | .smallBalance =>
    let r1 := if inp.accountBalanceCents > smallBalanceMaxCents then ["balance_exceeds_5000_hkd"] else []
    let r2 := if inp.otherSchemesBalanceCents > 0 then ["other_schemes_balance_nonzero"] else []
    let r3 := if inp.monthsSinceLastContribution < smallBalanceMinMonths then ["elapsed_months_below_12"] else []
    let r4 := if !inp.noIntentToWorkDeclared then ["missing_no_intent_to_work_declaration"] else []
    let reasons := r1 ++ r2 ++ r3 ++ r4
    (reasons.isEmpty, reasons)
  | .death =>
    let reasons := if !inp.deathClaimByPersonalRep then ["missing_personal_representative_claim"] else []
    (reasons.isEmpty, reasons)

def computeRawContributionDay (inp : MpfDefaultInput) : Nat :=
  let rawYmd :=
    if inp.isFirstContribution then
      match inp.employmentStartDate? with
      | some empStart =>
        let day60 := fromDayNum (toDayNum empStart + (enrolDayAnchor - 1))
        tenthOfNextMonth day60
      | Option.none => tenthOfNextMonth inp.contributionPeriodEndDate
    else
      tenthOfNextMonth inp.contributionPeriodEndDate
  toDayNum rawYmd

def evalMpfDefault (inp : MpfDefaultInput) (holidayDays : List Nat) (fuel : Nat := 366) : MpfDefaultResult :=
  let rawDay := computeRawContributionDay inp
  let (effDay, skipped) :=
    match rolloverContributionDay holidayDays inp.severeWeatherDays fuel rawDay with
    | some pair => pair
    | Option.none => (rawDay, [])
  let daysLate :=
    match inp.paymentDate? with
    | some payDt =>
      let payDay := toDayNum payDt
      if payDay > effDay then payDay - effDay else 0
    | Option.none => 0
  let isDefault :=
    decide (inp.arrearsCents > 0) &&
      match inp.paymentDate? with
      | some payDt => decide (toDayNum payDt > effDay)
      | Option.none => true
  let s18Surcharge := if isDefault then calcS18SurchargeCents inp.arrearsCents else 0
  let adminPenalty := if isDefault then calcAdminPenaltyCents inp.arrearsCents else 0
  let (crimTier, crimFine, crimYears) :=
    if !isDefault then
      ("none", 0, 0)
    else if inp.deductedEmployeeShare then
      ("deducted_employee_share", criminalDeductedMaxFineCents, criminalDeductedMaxImprisonmentYears)
    else
      ("undeducted_failure_to_pay", criminalUndeductedMaxFineCents, criminalUndeductedMaxImprisonmentYears)
  let payRecordPen := calcPayRecordPenaltyCents inp.payRecordIssuedWithin7Wd inp.priorPayRecordBreaches
  let totalToEmp := if isDefault then inp.arrearsCents + s18Surcharge else 0
  let totalExposure := (if isDefault then inp.arrearsCents + s18Surcharge + adminPenalty else 0) + payRecordPen
  let objDeadline? := inp.paymentNoticeDate?.map (fun d => toDayNum d + paymentNoticeObjectionDays)
  let billFlagged := isDefault && decide (daysLate ≥ unenactedBillDayThreshold)
  let (wElig, wReasons) := evalWithdrawal inp
  {
    rawContributionDay := rawDay
    effectiveContributionDay := effDay
    skippedDays := skipped
    daysLate := daysLate
    isDefault := isDefault
    s18SurchargeCents := s18Surcharge
    adminFinancialPenaltyCents := adminPenalty
    unenactedTwoTierBillFlagged := billFlagged
    criminalTier := crimTier
    criminalMaxFineCents := crimFine
    criminalMaxImprisonmentYears := crimYears
    payRecordPenaltyCents := payRecordPen
    totalCreditedToEmployeeAccountsCents := totalToEmp
    totalMonetaryExposureEmployerCents := totalExposure
    objectionDeadlineDay? := objDeadline?
    withdrawalEligible := wElig
    withdrawalDisqualificationReasons := wReasons
  }

/-! ## General Property Theorems -/

/-- Saturday (`dayOfWeek z = 6`) always blocks the MPF contribution day under Cap. 485A s. 122. -/
theorem cap485_saturday_blocks_contribution_day
    (holidayDays weatherDays : List Nat) (z : Nat) (hSat : dayOfWeek z = 6) :
    isContributionBlockedDay holidayDays weatherDays z = true := by
  unfold isContributionBlockedDay isSaturdayDay
  simp [hSat]

/-- Any successful rollover lands on or after the raw 10th day and on an unblocked day. -/
theorem cap485_contribution_day_ge_raw_and_unblocked
    (holidayDays weatherDays : List Nat) (fuel cur finalDay : Nat) (skipped : List Nat)
    (h : rolloverContributionDay holidayDays weatherDays fuel cur = some (finalDay, skipped)) :
    cur ≤ finalDay ∧
      finalDay = cur + skipped.length ∧
      isContributionBlockedDay holidayDays weatherDays finalDay = false := by
  induction fuel generalizing cur skipped with
  | zero =>
    unfold rolloverContributionDay at h
    cases hBlk : isContributionBlockedDay holidayDays weatherDays cur with
    | true => simp [hBlk] at h
    | false =>
      simp [hBlk] at h
      rcases h with ⟨rfl, rfl⟩
      exact ⟨Nat.le_refl _, rfl, hBlk⟩
  | succ n ih =>
    unfold rolloverContributionDay at h
    cases hBlk : isContributionBlockedDay holidayDays weatherDays cur with
    | false =>
      simp [hBlk] at h
      rcases h with ⟨rfl, rfl⟩
      exact ⟨Nat.le_refl _, rfl, hBlk⟩
    | true =>
      simp [hBlk] at h
      cases hRec : rolloverContributionDay holidayDays weatherDays n (cur + 1) with
      | none => simp [hRec] at h
      | some pair =>
        rcases pair with ⟨fd, sk⟩
        simp [hRec] at h
        rcases h with ⟨rfl, rfl⟩
        have ⟨hLe, hEq, hUnblk⟩ := ih (cur + 1) sk hRec
        refine ⟨Nat.le_trans (Nat.le_succ cur) hLe, ?_, hUnblk⟩
        simp [List.length_cons]
        omega

/-- Zero arrears or timely payment results in zero default, zero surcharge, zero admin penalty, and zero criminal exposure. -/
theorem cap485_s18_surcharge_zero_when_timely_or_zero
    (inp : MpfDefaultInput) (holidayDays : List Nat) (fuel : Nat)
    (hZeroOrTimely :
      inp.arrearsCents = 0 ∨
        ∃ payDt, inp.paymentDate? = some payDt ∧
          toDayNum payDt ≤ (evalMpfDefault inp holidayDays fuel).effectiveContributionDay) :
    let r := evalMpfDefault inp holidayDays fuel
    r.isDefault = false ∧
      r.s18SurchargeCents = 0 ∧
      r.adminFinancialPenaltyCents = 0 ∧
      r.criminalMaxFineCents = 0 ∧
      r.criminalMaxImprisonmentYears = 0 := by
  dsimp only [evalMpfDefault] at hZeroOrTimely ⊢
  have hDef : (decide (inp.arrearsCents > 0) &&
      match inp.paymentDate? with
      | some payDt => decide (toDayNum payDt >
          (match rolloverContributionDay holidayDays inp.severeWeatherDays fuel (computeRawContributionDay inp) with
          | some pair => pair
          | Option.none => (computeRawContributionDay inp, [])).1)
      | Option.none => true) = false := by
    rcases hZeroOrTimely with hZ | ⟨payDt, hP, hLe⟩
    · simp [hZ]
    · simp [hP]
      intro _
      exact hLe
  simp [hDef]

/-- In default, s. 18 surcharge is exact 5% half-up and separate admin penalty is `max(HK$5,000, floor(arrears/10))` >= HK$5,000. -/
theorem cap485_s18_surcharge_and_admin_floor
    (inp : MpfDefaultInput) (holidayDays : List Nat) (fuel : Nat)
    (hDef : (evalMpfDefault inp holidayDays fuel).isDefault = true) :
    let r := evalMpfDefault inp holidayDays fuel
    r.s18SurchargeCents = (inp.arrearsCents * 500 + 5000) / 10000 ∧
      r.adminFinancialPenaltyCents = Nat.max adminPenaltyFloorCents (inp.arrearsCents / 10) ∧
      r.adminFinancialPenaltyCents ≥ 500000 := by
  dsimp only [evalMpfDefault] at hDef ⊢
  simp only [hDef, ↓reduceIte, calcS18SurchargeCents, pctHalfUpBps, s18SurchargeRateBps,
    calcAdminPenaltyCents, adminPenaltyFloorCents]
  exact ⟨trivial, trivial, Nat.le_max_left _ _⟩

/-- Both s. 18 5% surcharge and MPFA administrative penalty are monotonically non-decreasing in arrears. -/
theorem cap485_s18_surcharge_and_admin_monotone (a b : Nat) (h : a ≤ b) :
    calcS18SurchargeCents a ≤ calcS18SurchargeCents b ∧
      calcAdminPenaltyCents a ≤ calcAdminPenaltyCents b := by
  constructor
  · unfold calcS18SurchargeCents pctHalfUpBps
    exact Nat.div_le_div_right (Nat.add_le_add_right (Nat.mul_le_mul_right _ h) _)
  · unfold calcAdminPenaltyCents
    have hDiv : a / 10 ≤ b / 10 := Nat.div_le_div_right h
    simp only [Nat.max_def]
    split <;> split <;> omega

/-- Deducting the employee's 5% share without remitting carries strictly stricter s. 43B fine and imprisonment ceilings. -/
theorem cap485_withheld_employee_deduction_stricter
    (inp : MpfDefaultInput) (holidayDays : List Nat) (fuel : Nat)
    (hDef : (evalMpfDefault inp holidayDays fuel).isDefault = true) :
    let rDed := evalMpfDefault { inp with deductedEmployeeShare := true } holidayDays fuel
    let rUnd := evalMpfDefault { inp with deductedEmployeeShare := false } holidayDays fuel
    rDed.criminalMaxFineCents = 45000000 ∧
      rUnd.criminalMaxFineCents = 35000000 ∧
      rDed.criminalMaxImprisonmentYears = 4 ∧
      rUnd.criminalMaxImprisonmentYears = 3 ∧
      rUnd.criminalMaxFineCents < rDed.criminalMaxFineCents ∧
      rUnd.criminalMaxImprisonmentYears < rDed.criminalMaxImprisonmentYears := by
  have hRaw : computeRawContributionDay { inp with deductedEmployeeShare := true } = computeRawContributionDay inp := rfl
  have hRaw2 : computeRawContributionDay { inp with deductedEmployeeShare := false } = computeRawContributionDay inp := rfl
  dsimp only [evalMpfDefault] at hDef ⊢
  simp [hRaw, hRaw2, hDef, criminalDeductedMaxFineCents, criminalUndeductedMaxFineCents,
    criminalDeductedMaxImprisonmentYears, criminalUndeductedMaxImprisonmentYears]

/-- Cap. 485A s. 139 monthly pay-record penalties are 0 when timely and non-decreasing in prior failures (10k < 20k < 50k). -/
theorem cap485_pay_record_penalty_monotone (p1 p2 : Nat) (h : p1 ≤ p2) :
    calcPayRecordPenaltyCents true p1 = 0 ∧
      calcPayRecordPenaltyCents false 0 < calcPayRecordPenaltyCents false 1 ∧
      calcPayRecordPenaltyCents false 1 < calcPayRecordPenaltyCents false 2 ∧
      calcPayRecordPenaltyCents false p1 ≤ calcPayRecordPenaltyCents false p2 := by
  refine ⟨by simp [calcPayRecordPenaltyCents], by decide, by decide, ?_⟩
  unfold calcPayRecordPenaltyCents
  simp only [Bool.false_eq_true, ↓reduceIte, payRecordPenalty1stCents, payRecordPenalty2ndCents,
    payRecordPenaltySubsequentCents]
  by_cases h10 : p1 == 0 <;> by_cases h11 : p1 == 1 <;>
    by_cases h20 : p2 == 0 <;> by_cases h21 : p2 == 1 <;>
    simp_all [beq_iff_eq] <;> omega

/-- Normal retirement (age >= 65) ignores cessation declaration; early retirement requires age >= 60 AND cessation declaration. -/
theorem cap485_early_retirement_vs_normal_retirement (inp : MpfDefaultInput) :
    (evalWithdrawal { inp with withdrawalGround := .normalRetirement65 }).1 =
        decide (inp.memberAgeYears ≥ 65) ∧
      (evalWithdrawal { inp with withdrawalGround := .earlyRetirement }).1 =
        (decide (inp.memberAgeYears ≥ 60) && inp.ceasedAllEmploymentDeclared) := by
  constructor
  · simp only [evalWithdrawal, normalRetirementAge]
    by_cases h : inp.memberAgeYears < 65
    · have : ¬(inp.memberAgeYears ≥ 65) := by omega
      simp [h, this]
    · have : inp.memberAgeYears ≥ 65 := by omega
      simp [h, this]
  · simp only [evalWithdrawal, earlyRetirementAge]
    by_cases hAge : inp.memberAgeYears < 60 <;> cases inp.ceasedAllEmploymentDeclared <;> simp [hAge] <;> omega

/-- Small balance requires balance <= HK$5,000, HK$0 in all other schemes, >= 12 months elapsed, and no-work declaration; permanent departure is strictly once in a lifetime. -/
theorem cap485_small_balance_and_once_departure_gates (inp : MpfDefaultInput) :
    (inp.otherSchemesBalanceCents > 0 →
      (evalWithdrawal { inp with withdrawalGround := .smallBalance }).1 = false) ∧
    (inp.accountBalanceCents > 500000 →
      (evalWithdrawal { inp with withdrawalGround := .smallBalance }).1 = false) ∧
    (inp.monthsSinceLastContribution < 12 →
      (evalWithdrawal { inp with withdrawalGround := .smallBalance }).1 = false) ∧
    (inp.priorPermanentDepartureClaimed = true →
      (evalWithdrawal { inp with withdrawalGround := .permanentDeparture }).1 = false) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hOther
    simp only [evalWithdrawal, smallBalanceMaxCents, smallBalanceMinMonths, hOther, ↓reduceIte]
    by_cases h1 : inp.accountBalanceCents > 500000 <;>
      by_cases h3 : inp.monthsSinceLastContribution < 12 <;>
      cases inp.noIntentToWorkDeclared <;> simp [h1, h3]
  · intro hBal
    simp only [evalWithdrawal, smallBalanceMaxCents, smallBalanceMinMonths, hBal, ↓reduceIte]
    by_cases h2 : inp.otherSchemesBalanceCents > 0 <;>
      by_cases h3 : inp.monthsSinceLastContribution < 12 <;>
      cases inp.noIntentToWorkDeclared <;> simp [h2, h3]
  · intro hMo
    simp only [evalWithdrawal, smallBalanceMaxCents, smallBalanceMinMonths, hMo, ↓reduceIte]
    by_cases h1 : inp.accountBalanceCents > 500000 <;>
      by_cases h2 : inp.otherSchemesBalanceCents > 0 <;>
      cases inp.noIntentToWorkDeclared <;> simp [h1, h2]
  · intro hPrior
    simp only [evalWithdrawal, hPrior, ↓reduceIte]
    cases inp.departureStatutoryDeclaration <;> cases inp.nonHkResidencyProof <;> simp

/-- Terminal illness requires a medical certificate dated <= 12 months ago; death requires a personal representative claim. -/
theorem cap485_terminal_illness_cert_window_and_death (inp : MpfDefaultInput) :
    (evalWithdrawal { inp with withdrawalGround := .terminalIllness }).1 =
        (inp.terminalIllnessMedicalCert && decide (inp.terminalIllnessCertAgeMonths ≤ 12)) ∧
      (evalWithdrawal { inp with withdrawalGround := .death }).1 =
        inp.deathClaimByPersonalRep := by
  constructor
  · simp only [evalWithdrawal, terminalIllnessMaxMonths]
    cases inp.terminalIllnessMedicalCert <;> by_cases hExp : inp.terminalIllnessCertAgeMonths > 12 <;>
      simp [hExp] <;> omega
  · simp only [evalWithdrawal]
    cases inp.deathClaimByPersonalRep <;> simp

/-! ## CLI Interface -/

private def jOptStr (o : Option String) : String :=
  match o with
  | some s => jStr s
  | Option.none => "null"

private def parseBool? (s : String) : Option Bool :=
  match s.toLower with
  | "true" | "1" | "yes" => some true
  | "false" | "0" | "no" => some false
  | _ => Option.none

private def parseDate? (s : String) : Option YMD :=
  let parts := s.splitOn "-"
  match parts with
  | [ys, ms, ds] =>
    match ys.toNat?, ms.toNat?, ds.toNat? with
    | some y, some m, some d =>
      if y ≥ 1900 && y ≤ 2100 && m ≥ 1 && m ≤ 12 && d ≥ 1 && d ≤ 31 then
        some { year := y, month := m, day := d }
      else
        Option.none
    | _, _, _ => Option.none
  | _ => Option.none

private def parseOptDate? (s : String) : Option (Option YMD) :=
  if s == "none" || s.isEmpty then
    some Option.none
  else
    (parseDate? s).map some

private def parseDateDayList? (s : String) : Option (List Nat) :=
  if s == "none" || s.isEmpty then
    some []
  else
    (s.splitOn ",").mapM (fun tok => (parseDate? tok.trimAscii.toString).map toDayNum)

private def evalMpfDefaultCli (args : List String) : Except String String :=
  match args with
  | [periodEndS, isFirstS, empStartS, payDateS, weatherS,
     arrearsS, dedShareS, prTimelyS, prPriorS, noticeS,
     groundS, ageS, ceasedS, priorDepS, depDeclS, resProofS,
     incapCertS, termCertS, termAgeS, acctBalS, otherBalS,
     monthsS, noWorkS, deathRepS, holS] => do
    let periodEnd ← match parseDate? periodEndS with
      | some d => .ok d
      | Option.none => .error s!"Invalid contribution_period_end_date: {periodEndS}"
    let isFirst ← match parseBool? isFirstS with
      | some b => .ok b
      | Option.none => .error s!"Invalid is_first_contribution: {isFirstS}"
    let empStart? ← match parseOptDate? empStartS with
      | some d => .ok d
      | Option.none => .error s!"Invalid employment_start_date: {empStartS}"
    if isFirst && empStart?.isNone then
      .error "employment_start_date is required when is_first_contribution is true."
    let payDate? ← match parseOptDate? payDateS with
      | some d => .ok d
      | Option.none => .error s!"Invalid payment_date: {payDateS}"
    let weatherDays ← match parseDateDayList? weatherS with
      | some l => .ok l
      | Option.none => .error s!"Invalid severe_weather_days: {weatherS}"
    let arrears ← match arrearsS.toNat? with
      | some n => .ok n
      | Option.none => .error s!"Invalid arrears_cents: {arrearsS}"
    let dedShare ← match parseBool? dedShareS with
      | some b => .ok b
      | Option.none => .error s!"Invalid deducted_employee_share: {dedShareS}"
    let prTimely ← match parseBool? prTimelyS with
      | some b => .ok b
      | Option.none => .error s!"Invalid pay_record_issued_within_7_wd: {prTimelyS}"
    let prPrior ← match prPriorS.toNat? with
      | some n => .ok n
      | Option.none => .error s!"Invalid prior_pay_record_breaches: {prPriorS}"
    let notice? ← match parseOptDate? noticeS with
      | some d => .ok d
      | Option.none => .error s!"Invalid payment_notice_date: {noticeS}"
    let ground ← match WithdrawalGround.ofSlug? groundS with
      | some g => .ok g
      | Option.none => .error s!"Invalid withdrawal_ground: {groundS}"
    let age ← match ageS.toNat? with
      | some n => .ok n
      | Option.none => .error s!"Invalid member_age_years: {ageS}"
    let ceased ← match parseBool? ceasedS with
      | some b => .ok b
      | Option.none => .error s!"Invalid ceased_all_employment_declared: {ceasedS}"
    let priorDep ← match parseBool? priorDepS with
      | some b => .ok b
      | Option.none => .error s!"Invalid prior_permanent_departure_claimed: {priorDepS}"
    let depDecl ← match parseBool? depDeclS with
      | some b => .ok b
      | Option.none => .error s!"Invalid departure_statutory_declaration: {depDeclS}"
    let resProof ← match parseBool? resProofS with
      | some b => .ok b
      | Option.none => .error s!"Invalid non_hk_residency_proof: {resProofS}"
    let incapCert ← match parseBool? incapCertS with
      | some b => .ok b
      | Option.none => .error s!"Invalid total_incapacity_medical_cert: {incapCertS}"
    let termCert ← match parseBool? termCertS with
      | some b => .ok b
      | Option.none => .error s!"Invalid terminal_illness_medical_cert: {termCertS}"
    let termAge ← match termAgeS.toNat? with
      | some n => .ok n
      | Option.none => .error s!"Invalid terminal_illness_cert_age_months: {termAgeS}"
    let acctBal ← match acctBalS.toNat? with
      | some n => .ok n
      | Option.none => .error s!"Invalid account_balance_cents: {acctBalS}"
    let otherBal ← match otherBalS.toNat? with
      | some n => .ok n
      | Option.none => .error s!"Invalid other_schemes_balance_cents: {otherBalS}"
    let months ← match monthsS.toNat? with
      | some n => .ok n
      | Option.none => .error s!"Invalid months_since_last_contribution: {monthsS}"
    let noWork ← match parseBool? noWorkS with
      | some b => .ok b
      | Option.none => .error s!"Invalid no_intent_to_work_declared: {noWorkS}"
    let deathRep ← match parseBool? deathRepS with
      | some b => .ok b
      | Option.none => .error s!"Invalid death_claim_by_personal_rep: {deathRepS}"
    let holDays ← match parseDateDayList? holS with
      | some l => .ok l
      | Option.none => .error s!"Invalid holidays: {holS}"

    let inp : MpfDefaultInput := {
      contributionPeriodEndDate := periodEnd
      isFirstContribution := isFirst
      employmentStartDate? := empStart?
      paymentDate? := payDate?
      severeWeatherDays := weatherDays
      arrearsCents := arrears
      deductedEmployeeShare := dedShare
      payRecordIssuedWithin7Wd := prTimely
      priorPayRecordBreaches := prPrior
      paymentNoticeDate? := notice?
      withdrawalGround := ground
      memberAgeYears := age
      ceasedAllEmploymentDeclared := ceased
      priorPermanentDepartureClaimed := priorDep
      departureStatutoryDeclaration := depDecl
      nonHkResidencyProof := resProof
      totalIncapacityMedicalCert := incapCert
      terminalIllnessMedicalCert := termCert
      terminalIllnessCertAgeMonths := termAge
      accountBalanceCents := acctBal
      otherSchemesBalanceCents := otherBal
      monthsSinceLastContribution := months
      noIntentToWorkDeclared := noWork
      deathClaimByPersonalRep := deathRep
    }
    let r := evalMpfDefault inp holDays
    let billNote :=
      if r.unenactedTwoTierBillFlagged then
        jStr "Proposed Nov 2026 MPFS (Amendment) Bill 10% Day-120 second-tier surcharge is unenacted as of Dec 2026 and is not applied."
      else
        "null"
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("contribution_period_end_date", jStr periodEnd.toISO),
      ("is_first_contribution", jBool isFirst),
      ("employment_start_date", jOptStr (empStart?.map YMD.toISO)),
      ("payment_date", jOptStr (payDate?.map YMD.toISO)),
      ("raw_contribution_day", jStr (fromDayNum r.rawContributionDay).toISO),
      ("effective_contribution_day", jStr (fromDayNum r.effectiveContributionDay).toISO),
      ("rolled_over_days", jNat r.skippedDays.length),
      ("skipped_days", jArr (r.skippedDays.map (fun d => jStr (fromDayNum d).toISO))),
      ("days_late", jNat r.daysLate),
      ("is_default", jBool r.isDefault),
      ("arrears_cents", jNat arrears),
      ("deducted_employee_share", jBool dedShare),
      ("s18_surcharge_rate_bps", jNat s18SurchargeRateBps),
      ("s18_surcharge_cents", jNat r.s18SurchargeCents),
      ("admin_financial_penalty_cents", jNat r.adminFinancialPenaltyCents),
      ("s18_surcharge_and_admin_penalty_distinct", jBool true),
      ("unenacted_two_tier_bill_flagged", jBool r.unenactedTwoTierBillFlagged),
      ("proposed_bill_note", billNote),
      ("criminal_tier", jStr r.criminalTier),
      ("criminal_max_fine_cents", jNat r.criminalMaxFineCents),
      ("criminal_max_imprisonment_years", jNat r.criminalMaxImprisonmentYears),
      ("pay_record_issued_within_7_wd", jBool prTimely),
      ("prior_pay_record_breaches", jNat prPrior),
      ("pay_record_penalty_cents", jNat r.payRecordPenaltyCents),
      ("total_credited_to_employee_accounts_cents", jNat r.totalCreditedToEmployeeAccountsCents),
      ("total_monetary_exposure_employer_cents", jNat r.totalMonetaryExposureEmployerCents),
      ("payment_notice_objection_days", jNat paymentNoticeObjectionDays),
      ("objection_deadline_date", jOptStr (r.objectionDeadlineDay?.map (fun d => (fromDayNum d).toISO))),
      ("withdrawal_ground", jStr ground.toSlug),
      ("withdrawal_eligible", jBool r.withdrawalEligible),
      ("withdrawal_disqualification_reasons", jArr (r.withdrawalDisqualificationReasons.map jStr)),
      ("withdrawal_statutory_citation", jStr ground.citation),
      ("lean_theorems", jArr (leanTheorems.map jStr))
    ]
  | _ => .error "Usage: hk-rules cap485-mpf-default <25 positional args>"

private def runMpfDefaultCli (args : List String) : IO UInt32 := do
  match evalMpfDefaultCli args with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap485-mpf-default", runMpfDefaultCli)
]

end HKRules.Rules.Cap485.MpfDefaultWithdrawal
