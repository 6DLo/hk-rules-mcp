/-
  HKRules.Rules.Cap282.EmployeesComp
  Clean-room formalization of Hong Kong Employees' Compensation Ordinance (Cap. 282)
  ss. 6, 6E, 7, 8, 9, 10, 11(5), 40 & Fourth / Sixth Schedules:
  - Minimum supported accident date 2023-04-13 and 2025-04-17 upgraded statutory schedule
  - Claim categories: fatal, permanent_total_incapacity, permanent_partial_incapacity, periodical_sick_leave
  - Age multiplier brackets: under_40 (84 / 96 months), 40_to_55 (60 / 72 months), 56_or_above (36 / 48 months)
  - Lump-sum s.11(5) monthly floor, monthly earnings ceiling clamp, fatal / PTI statutory floors,
    s.6E funeral reimbursement cap, s.8 constant-attention cap, s.9 PPI basis-point scaling
  - s.10 uncapped periodical sick-leave pay (4/5 of monthly earning-power loss prorated over 30-day months)
  - s.40 Fourth Schedule compulsory insurance cover (HK$100M for <= 200 staff, HK$200M for > 200 staff)
-/

import HKRules.Kernel.Money
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap282.EmployeesComp

open HKRules.Kernel.Money
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-- Earliest supported accident date under Cap. 282 schedule modelling (`2023-04-13`). -/
def minSupportedDate : YMD :=
  { year := 2023, month := 4, day := 13 }

/-- Effective date of the 2025 LegCo statutory compensation schedule upgrade (`2025-04-17`). -/
def upgradeDate : YMD :=
  { year := 2025, month := 4, day := 17 }

def maxAge : Nat := 150
def maxSickLeaveDays : Nat := 1096
def bpsDenominator : Nat := 10000
def headcountThreshold : Nat := 200

def s10Numerator : Nat := 4
def s10Denominator : Nat := 5
def s10DaysPerMonth : Nat := 30

def s40CoverUpTo200Cents : Cents := 10000000000
def s40CoverOver200Cents : Cents := 20000000000

/-- Statutory compensation claim categories under Cap. 282 ss. 6, 7, 9, and 10. -/
inductive ClaimType where
  | fatal
  | permanentTotalIncapacity
  | permanentPartialIncapacity
  | periodicalSickLeave
  deriving Repr, DecidableEq

def ClaimType.toSlug : ClaimType → String
  | .fatal => "fatal"
  | .permanentTotalIncapacity => "permanent_total_incapacity"
  | .permanentPartialIncapacity => "permanent_partial_incapacity"
  | .periodicalSickLeave => "periodical_sick_leave"

def parseClaimType (s : String) : Option ClaimType :=
  match s.trimAscii.toString with
  | "fatal" => some .fatal
  | "permanent_total_incapacity" => some .permanentTotalIncapacity
  | "permanent_partial_incapacity" => some .permanentPartialIncapacity
  | "periodical_sick_leave" => some .periodicalSickLeave
  | _ => none

/-- Age brackets at the date of accident under Cap. 282 ss. 6 & 7 (`<40`, `40..55`, `>=56`). -/
inductive AgeBracket where
  | under40
  | age40To55
  | age56OrAbove
  deriving Repr, DecidableEq

def AgeBracket.toSlug : AgeBracket → String
  | .under40 => "under_40"
  | .age40To55 => "40_to_55"
  | .age56OrAbove => "56_or_above"

/-- Statutory Sixth Schedule regime window routed by accident date. -/
inductive ScheduleRegime where
  | prior2023To2025
  | current2025
  deriving Repr, DecidableEq

def ScheduleRegime.toSlug : ScheduleRegime → String
  | .prior2023To2025 => "2023-04-13_to_2025-04-16"
  | .current2025 => "2025-04-17_current"

/-- Statutory cap and floor parameters (in exact HK cents) for a Sixth Schedule regime. -/
structure ScheduleParams where
  monthlyEarningsCeilingCents : Cents
  s11_5MinMonthlyEarningsCents : Cents
  fatalMinCompensationCents : Cents
  funeralExpensesCapCents : Cents
  ptiMinCompensationCents : Cents
  constantAttentionCapCents : Cents
  deriving Repr, DecidableEq

/-- Statutory parameters for accidents in `2023-04-13..2025-04-16`. -/
def prior2023Schedule : ScheduleParams := {
  monthlyEarningsCeilingCents := 3655000
  s11_5MinMonthlyEarningsCents := 550000
  fatalMinCompensationCents := 48630000
  funeralExpensesCapCents := 9469000
  ptiMinCompensationCents := 55219000
  constantAttentionCapCents := 66199000
}

/-- Statutory parameters for accidents on or after `2025-04-17`. -/
def current2025Schedule : ScheduleParams := {
  monthlyEarningsCeilingCents := 3867000
  s11_5MinMonthlyEarningsCents := 571000
  fatalMinCompensationCents := 51451000
  funeralExpensesCapCents := 9895000
  ptiMinCompensationCents := 58422000
  constantAttentionCapCents := 70039000
}

/-- Route an accident date to its statutory schedule regime (`>= 2025-04-17` vs earlier). -/
def scheduleRegimeFor (accidentDate : YMD) : ScheduleRegime :=
  if YMD.le upgradeDate accidentDate then
    .current2025
  else
    .prior2023To2025

/-- Look up statutory cap and floor figures for a schedule regime. -/
def scheduleParamsFor : ScheduleRegime → ScheduleParams
  | .prior2023To2025 => prior2023Schedule
  | .current2025 => current2025Schedule

/-- Map employee age at accident to statutory Cap. 282 age bracket. -/
def ageBracketFor (ageAtAccident : Nat) : AgeBracket :=
  if ageAtAccident < 40 then
    .under40
  else if ageAtAccident ≤ 55 then
    .age40To55
  else
    .age56OrAbove

/-- Fatal compensation month multiplier under Cap. 282 s.6 (`84`, `60`, or `36`). -/
def fatalMonthsForBracket : AgeBracket → Nat
  | .under40 => 84
  | .age40To55 => 60
  | .age56OrAbove => 36

/-- Permanent total incapacity month multiplier under Cap. 282 s.7 (`96`, `72`, or `48`). -/
def ptiMonthsForBracket : AgeBracket → Nat
  | .under40 => 96
  | .age40To55 => 72
  | .age56OrAbove => 48

/-- Fatal month multiplier directly as a function of age at accident. -/
def fatalMonths (ageAtAccident : Nat) : Nat :=
  fatalMonthsForBracket (ageBracketFor ageAtAccident)

/-- Permanent total incapacity month multiplier directly as a function of age at accident. -/
def ptiMonths (ageAtAccident : Nat) : Nat :=
  ptiMonthsForBracket (ageBracketFor ageAtAccident)

/-- Apply a statutory lower bound (`max(x, floor)` without `Nat.sub`). -/
def clampFloor (x floor : Nat) : Nat :=
  if x < floor then floor else x

/-- Apply a statutory reimbursement/allowance cap (`min(claimed, cap)` without `Nat.sub`). -/
def clampCap (claimed cap : Nat) : Nat :=
  if cap < claimed then cap else claimed

/-- Clamp monthly earnings into `[floor, ceiling]` (`min(max(x, floor), ceiling)` without `Nat.sub`). -/
def clampBand (x floor ceiling : Nat) : Nat :=
  let floored := clampFloor x floor
  if ceiling < floored then ceiling else floored

/-- Cap. 282 s.40 & Fourth Schedule compulsory insurance cover per event (`HK$100M` or `HK$200M`). -/
def evalS40MinInsuranceCoverCents (employeeHeadcount : Nat) : Cents :=
  if employeeHeadcount ≤ headcountThreshold then
    s40CoverUpTo200Cents
  else
    s40CoverOver200Cents

/-- Input payload for Cap. 282 statutory compensation evaluation. -/
structure EcInput where
  accidentDate : YMD
  claimType : ClaimType
  ageAtAccident : Nat
  monthlyEarningsCents : Cents
  funeralExpensesClaimedCents : Cents := 0
  constantAttentionClaimedCents : Cents := 0
  lossOfEarningCapacityBps : Nat := 0
  postAccidentEarningPowerCents : Cents := 0
  sickLeaveDays : Nat := 0
  employeeHeadcount : Nat := 1
  deriving Repr, DecidableEq

/-- Deterministic evaluation receipt for Cap. 282 statutory compensation caps and s.40 cover. -/
structure EcResult where
  scheduleRegime : ScheduleRegime
  claimType : ClaimType
  ageBracket : AgeBracket
  ageMultiplierMonths : Nat
  monthlyEarningsCeilingCents : Option Cents
  effectiveMonthlyEarningsCents : Cents
  minimumFloorApplied : Bool
  basePtiCompensationCents : Option Cents
  lumpSumCompensationCents : Cents
  funeralReimbursementCents : Cents
  constantAttentionAwardCents : Cents
  periodicalPaymentCents : Cents
  s10EarningsCeilingApplied : Bool
  totalStatutoryPayableCents : Cents
  s40MinInsuranceCoverCents : Cents
  deriving Repr, DecidableEq

/-- Validate domain constraints matching `eval_employees_comp` in `hk_rules_mcp/rules/cap282_ec_caps.py`. -/
def validateEmployeesCompInput (inp : EcInput) : Except String Unit := do
  if decide (inp.accidentDate.toKey < minSupportedDate.toKey) then
    .error s!"Unsupported accident_date {inp.accidentDate.toISO}: must be on or after {minSupportedDate.toISO}."
  if inp.ageAtAccident < 1 || inp.ageAtAccident > maxAge then
    .error s!"age_at_accident must be in 1..{maxAge}."
  if inp.lossOfEarningCapacityBps > bpsDenominator then
    .error s!"loss_of_earning_capacity_bps must be in 0..{bpsDenominator}."
  if inp.claimType == .permanentPartialIncapacity && inp.lossOfEarningCapacityBps < 1 then
    .error "loss_of_earning_capacity_bps must be >= 1 for permanent_partial_incapacity."
  if inp.sickLeaveDays > maxSickLeaveDays then
    .error s!"sick_leave_days must be in 0..{maxSickLeaveDays}."
  if inp.employeeHeadcount < 1 then
    .error "employee_headcount must be >= 1."
  .ok ()

/-- Evaluate Cap. 282 statutory compensation caps, s.10 periodical sick-leave pay, and s.40 cover. -/
def evalEmployeesComp (inp : EcInput) : EcResult :=
  let regime := scheduleRegimeFor inp.accidentDate
  let sched := scheduleParamsFor regime
  let bracket := ageBracketFor inp.ageAtAccident
  let fMonths := fatalMonthsForBracket bracket
  let pMonths := ptiMonthsForBracket bracket
  let s40Cover := evalS40MinInsuranceCoverCents inp.employeeHeadcount
  match inp.claimType with
  | .fatal =>
    let effEarnings :=
      clampBand inp.monthlyEarningsCents sched.s11_5MinMonthlyEarningsCents sched.monthlyEarningsCeilingCents
    let rawLumpSum := effEarnings * fMonths
    let minApplied := decide (rawLumpSum < sched.fatalMinCompensationCents)
    let lumpSum := clampFloor rawLumpSum sched.fatalMinCompensationCents
    let funeralReimb := clampCap inp.funeralExpensesClaimedCents sched.funeralExpensesCapCents
    {
      scheduleRegime := regime
      claimType := .fatal
      ageBracket := bracket
      ageMultiplierMonths := fMonths
      monthlyEarningsCeilingCents := some sched.monthlyEarningsCeilingCents
      effectiveMonthlyEarningsCents := effEarnings
      minimumFloorApplied := minApplied
      basePtiCompensationCents := none
      lumpSumCompensationCents := lumpSum
      funeralReimbursementCents := funeralReimb
      constantAttentionAwardCents := 0
      periodicalPaymentCents := 0
      s10EarningsCeilingApplied := false
      totalStatutoryPayableCents := lumpSum + funeralReimb
      s40MinInsuranceCoverCents := s40Cover
    }
  | .permanentTotalIncapacity =>
    let effEarnings :=
      clampBand inp.monthlyEarningsCents sched.s11_5MinMonthlyEarningsCents sched.monthlyEarningsCeilingCents
    let rawPti := effEarnings * pMonths
    let minApplied := decide (rawPti < sched.ptiMinCompensationCents)
    let basePti := clampFloor rawPti sched.ptiMinCompensationCents
    let attnAward := clampCap inp.constantAttentionClaimedCents sched.constantAttentionCapCents
    {
      scheduleRegime := regime
      claimType := .permanentTotalIncapacity
      ageBracket := bracket
      ageMultiplierMonths := pMonths
      monthlyEarningsCeilingCents := some sched.monthlyEarningsCeilingCents
      effectiveMonthlyEarningsCents := effEarnings
      minimumFloorApplied := minApplied
      basePtiCompensationCents := some basePti
      lumpSumCompensationCents := basePti
      funeralReimbursementCents := 0
      constantAttentionAwardCents := attnAward
      periodicalPaymentCents := 0
      s10EarningsCeilingApplied := false
      totalStatutoryPayableCents := basePti + attnAward
      s40MinInsuranceCoverCents := s40Cover
    }
  | .permanentPartialIncapacity =>
    let effEarnings :=
      clampBand inp.monthlyEarningsCents sched.s11_5MinMonthlyEarningsCents sched.monthlyEarningsCeilingCents
    let rawPti := effEarnings * pMonths
    let minApplied := decide (rawPti < sched.ptiMinCompensationCents)
    let basePti := clampFloor rawPti sched.ptiMinCompensationCents
    let lumpSum := (basePti * inp.lossOfEarningCapacityBps) / bpsDenominator
    {
      scheduleRegime := regime
      claimType := .permanentPartialIncapacity
      ageBracket := bracket
      ageMultiplierMonths := pMonths
      monthlyEarningsCeilingCents := some sched.monthlyEarningsCeilingCents
      effectiveMonthlyEarningsCents := effEarnings
      minimumFloorApplied := minApplied
      basePtiCompensationCents := some basePti
      lumpSumCompensationCents := lumpSum
      funeralReimbursementCents := 0
      constantAttentionAwardCents := 0
      periodicalPaymentCents := 0
      s10EarningsCeilingApplied := false
      totalStatutoryPayableCents := lumpSum
      s40MinInsuranceCoverCents := s40Cover
    }
  | .periodicalSickLeave =>
    let effEarnings := clampFloor inp.monthlyEarningsCents sched.s11_5MinMonthlyEarningsCents
    let minApplied := decide (inp.monthlyEarningsCents < sched.s11_5MinMonthlyEarningsCents)
    let monthlyLoss := effEarnings - inp.postAccidentEarningPowerCents
    let periodicalPay :=
      (monthlyLoss * s10Numerator * inp.sickLeaveDays) / (s10Denominator * s10DaysPerMonth)
    {
      scheduleRegime := regime
      claimType := .periodicalSickLeave
      ageBracket := bracket
      ageMultiplierMonths := 0
      monthlyEarningsCeilingCents := none
      effectiveMonthlyEarningsCents := effEarnings
      minimumFloorApplied := minApplied
      basePtiCompensationCents := none
      lumpSumCompensationCents := 0
      funeralReimbursementCents := 0
      constantAttentionAwardCents := 0
      periodicalPaymentCents := periodicalPay
      s10EarningsCeilingApplied := false
      totalStatutoryPayableCents := periodicalPay
      s40MinInsuranceCoverCents := s40Cover
    }

/-! ## Private Arithmetic & Monotonicity Helpers -/

private theorem scheduleRegimeFor_prior {d : YMD} (hLt : d.toKey < upgradeDate.toKey) :
    scheduleRegimeFor d = .prior2023To2025 := by
  unfold scheduleRegimeFor YMD.le
  have hNotLe : ¬ (upgradeDate.toKey ≤ d.toKey) := by omega
  simp [hNotLe]

private theorem scheduleRegimeFor_current {d : YMD} (hGe : upgradeDate.toKey ≤ d.toKey) :
    scheduleRegimeFor d = .current2025 := by
  unfold scheduleRegimeFor YMD.le
  simp [hGe]

private theorem clampFloor_mono {x1 x2 f1 f2 : Nat} (hx : x1 ≤ x2) (hf : f1 ≤ f2) :
    clampFloor x1 f1 ≤ clampFloor x2 f2 := by
  unfold clampFloor
  split <;> split <;> omega

private theorem clampFloor_ge_floor (x floor : Nat) :
    floor ≤ clampFloor x floor := by
  unfold clampFloor
  split <;> omega

private theorem clampFloor_le_of_le {x floor bound : Nat} (hx : x ≤ bound) (hf : floor ≤ bound) :
    clampFloor x floor ≤ bound := by
  unfold clampFloor
  split <;> omega

private theorem clampFloor_eq_self {x floor : Nat} (hGe : floor ≤ x) :
    clampFloor x floor = x := by
  unfold clampFloor
  split <;> omega

private theorem clampCap_mono {c cap1 cap2 : Nat} (hCap : cap1 ≤ cap2) :
    clampCap c cap1 ≤ clampCap c cap2 := by
  unfold clampCap
  split <;> split <;> omega

private theorem clampBand_mono {x f1 f2 c1 c2 : Nat} (hf : f1 ≤ f2) (hc : c1 ≤ c2) :
    clampBand x f1 c1 ≤ clampBand x f2 c2 := by
  unfold clampBand clampFloor
  dsimp
  split <;> split <;> split <;> split <;> omega

private theorem clampBand_le_ceiling {x floor ceiling : Nat} (hfc : floor ≤ ceiling) :
    clampBand x floor ceiling ≤ ceiling := by
  unfold clampBand clampFloor
  dsimp
  split <;> split <;> omega

private theorem clampBand_at_or_above_ceiling {x floor ceiling : Nat}
    (hfc : floor ≤ ceiling) (hx : ceiling ≤ x) :
    clampBand x floor ceiling = ceiling := by
  unfold clampBand clampFloor
  dsimp
  split <;> split <;> omega

private theorem div_10000_strict_lt {a b bps : Nat} (hDiff : a + 10000 ≤ b) (hBps : 1 ≤ bps) :
    (a * bps) / 10000 < (b * bps) / 10000 := by
  have h1 : a * bps + 10000 ≤ b * bps := by
    have hMul : (a + 10000) * bps ≤ b * bps := Nat.mul_le_mul_right bps hDiff
    have hDist : (a + 10000) * bps = a * bps + 10000 * bps := Nat.add_mul a 10000 bps
    have h10k : 10000 ≤ 10000 * bps := by
      have h0 := Nat.mul_le_mul_left 10000 hBps
      omega
    omega
  have hDivLe : (a * bps + 10000) / 10000 ≤ (b * bps) / 10000 := Nat.div_le_div_right h1
  have hStep : (a * bps + 10000) / 10000 = (a * bps) / 10000 + 1 :=
    Nat.add_div_right (a * bps) (by decide : 0 < 10000)
  omega

private theorem s10_30d_strict_lt {e1 e2 : Nat} (hStep : e1 + 2 ≤ e2) :
    (e1 * 4 * 30) / (5 * 30) < (e2 * 4 * 30) / (5 * 30) := by
  have hNum : e1 * 4 * 30 + 150 ≤ e2 * 4 * 30 := by omega
  have hDivLe : (e1 * 4 * 30 + 150) / 150 ≤ (e2 * 4 * 30) / 150 := Nat.div_le_div_right hNum
  have hAddDiv : (e1 * 4 * 30 + 150) / 150 = (e1 * 4 * 30) / 150 + 1 :=
    Nat.add_div_right (e1 * 4 * 30) (by decide : 0 < 150)
  have hDen : 5 * 30 = 150 := by decide
  rw [hDen]
  omega

private theorem fatal_ceiling_mul_ge_min (regime : ScheduleRegime) (b : AgeBracket) :
    (scheduleParamsFor regime).fatalMinCompensationCents ≤
      (scheduleParamsFor regime).monthlyEarningsCeilingCents * fatalMonthsForBracket b := by
  cases regime <;> cases b <;> decide

private theorem pti_ceiling_mul_ge_min (regime : ScheduleRegime) (b : AgeBracket) :
    (scheduleParamsFor regime).ptiMinCompensationCents ≤
      (scheduleParamsFor regime).monthlyEarningsCeilingCents * ptiMonthsForBracket b := by
  cases regime <;> cases b <;> decide

private theorem schedule_floor_le_ceiling (regime : ScheduleRegime) :
    (scheduleParamsFor regime).s11_5MinMonthlyEarningsCents ≤
      (scheduleParamsFor regime).monthlyEarningsCeilingCents := by
  cases regime <;> decide

private theorem fatal_ceiling_strict_jump (b : AgeBracket) :
    prior2023Schedule.monthlyEarningsCeilingCents * fatalMonthsForBracket b <
      current2025Schedule.monthlyEarningsCeilingCents * fatalMonthsForBracket b := by
  cases b <;> decide

private theorem pti_ceiling_strict_jump (b : AgeBracket) :
    prior2023Schedule.monthlyEarningsCeilingCents * ptiMonthsForBracket b <
      current2025Schedule.monthlyEarningsCeilingCents * ptiMonthsForBracket b := by
  cases b <;> decide

private theorem pti_ceiling_gap_ge_10000 (b : AgeBracket) :
    prior2023Schedule.monthlyEarningsCeilingCents * ptiMonthsForBracket b + 10000 ≤
      current2025Schedule.monthlyEarningsCeilingCents * ptiMonthsForBracket b := by
  cases b <;> decide

private theorem s40_field_eq (inp : EcInput) :
    (evalEmployeesComp inp).s40MinInsuranceCoverCents =
      evalS40MinInsuranceCoverCents inp.employeeHeadcount := by
  unfold evalEmployeesComp
  cases inp.claimType <;> rfl

/-! ## Public Exported Statutory Theorems (Exact 5) -/

/--
  Theorem 1: Across all 4 claim types and all earnings, ages, claims, basis points, and sick-leave days,
  evaluating on an accident date `>= 2025-04-17` yields `totalStatutoryPayableCents` greater than or equal
  to evaluating on `2023-04-13..2025-04-16`, and strictly higher at or above the `HK$38,670` (`3867000` cents)
  monthly earnings ceiling for every valid lump-sum claim (`fatal`, `permanentTotalIncapacity`, and
  `permanentPartialIncapacity` with `lossOfEarningCapacityBps >= 1`).
-/
theorem ec_2025_04_17_schedule_dominates_prior_schedule
    (inp : EcInput)
    (dPrior dCurr : YMD)
    (_hPriorMin : minSupportedDate.toKey ≤ dPrior.toKey)
    (hPriorLt : dPrior.toKey < upgradeDate.toKey)
    (hCurrGe : upgradeDate.toKey ≤ dCurr.toKey) :
    let rPrior := evalEmployeesComp { inp with accidentDate := dPrior }
    let rCurr := evalEmployeesComp { inp with accidentDate := dCurr }
    rPrior.scheduleRegime = .prior2023To2025 ∧
      rCurr.scheduleRegime = .current2025 ∧
      rPrior.totalStatutoryPayableCents ≤ rCurr.totalStatutoryPayableCents ∧
      (inp.monthlyEarningsCents ≥ 3867000 →
        (inp.claimType = .fatal ∨
          inp.claimType = .permanentTotalIncapacity ∨
          (inp.claimType = .permanentPartialIncapacity ∧ 1 ≤ inp.lossOfEarningCapacityBps)) →
        rPrior.totalStatutoryPayableCents < rCurr.totalStatutoryPayableCents) := by
  have hRegP : scheduleRegimeFor dPrior = .prior2023To2025 := scheduleRegimeFor_prior hPriorLt
  have hRegC : scheduleRegimeFor dCurr = .current2025 := scheduleRegimeFor_current hCurrGe
  dsimp
  refine ⟨?_, ?_, ?_, ?_⟩
  · unfold evalEmployeesComp; rw [hRegP]; cases inp.claimType <;> rfl
  · unfold evalEmployeesComp; rw [hRegC]; cases inp.claimType <;> rfl
  · unfold evalEmployeesComp
    rw [hRegP, hRegC]
    dsimp [scheduleParamsFor]
    cases inp.claimType with
    | fatal =>
      dsimp
      have hEff :
          clampBand inp.monthlyEarningsCents prior2023Schedule.s11_5MinMonthlyEarningsCents
              prior2023Schedule.monthlyEarningsCeilingCents ≤
            clampBand inp.monthlyEarningsCents current2025Schedule.s11_5MinMonthlyEarningsCents
              current2025Schedule.monthlyEarningsCeilingCents :=
        clampBand_mono (by decide) (by decide)
      have hRaw := Nat.mul_le_mul_right (fatalMonthsForBracket (ageBracketFor inp.ageAtAccident)) hEff
      have hLump := clampFloor_mono hRaw (by decide :
        prior2023Schedule.fatalMinCompensationCents ≤ current2025Schedule.fatalMinCompensationCents)
      have hFun := clampCap_mono (c := inp.funeralExpensesClaimedCents) (by decide :
        prior2023Schedule.funeralExpensesCapCents ≤ current2025Schedule.funeralExpensesCapCents)
      exact Nat.add_le_add hLump hFun
    | permanentTotalIncapacity =>
      dsimp
      have hEff :
          clampBand inp.monthlyEarningsCents prior2023Schedule.s11_5MinMonthlyEarningsCents
              prior2023Schedule.monthlyEarningsCeilingCents ≤
            clampBand inp.monthlyEarningsCents current2025Schedule.s11_5MinMonthlyEarningsCents
              current2025Schedule.monthlyEarningsCeilingCents :=
        clampBand_mono (by decide) (by decide)
      have hRaw := Nat.mul_le_mul_right (ptiMonthsForBracket (ageBracketFor inp.ageAtAccident)) hEff
      have hBase := clampFloor_mono hRaw (by decide :
        prior2023Schedule.ptiMinCompensationCents ≤ current2025Schedule.ptiMinCompensationCents)
      have hAttn := clampCap_mono (c := inp.constantAttentionClaimedCents) (by decide :
        prior2023Schedule.constantAttentionCapCents ≤ current2025Schedule.constantAttentionCapCents)
      exact Nat.add_le_add hBase hAttn
    | permanentPartialIncapacity =>
      dsimp
      have hEff :
          clampBand inp.monthlyEarningsCents prior2023Schedule.s11_5MinMonthlyEarningsCents
              prior2023Schedule.monthlyEarningsCeilingCents ≤
            clampBand inp.monthlyEarningsCents current2025Schedule.s11_5MinMonthlyEarningsCents
              current2025Schedule.monthlyEarningsCeilingCents :=
        clampBand_mono (by decide) (by decide)
      have hRaw := Nat.mul_le_mul_right (ptiMonthsForBracket (ageBracketFor inp.ageAtAccident)) hEff
      have hBase := clampFloor_mono hRaw (by decide :
        prior2023Schedule.ptiMinCompensationCents ≤ current2025Schedule.ptiMinCompensationCents)
      have hMul := Nat.mul_le_mul_right inp.lossOfEarningCapacityBps hBase
      exact Nat.div_le_div_right hMul
    | periodicalSickLeave =>
      dsimp
      have hEff :
          clampFloor inp.monthlyEarningsCents prior2023Schedule.s11_5MinMonthlyEarningsCents ≤
            clampFloor inp.monthlyEarningsCents current2025Schedule.s11_5MinMonthlyEarningsCents :=
        clampFloor_mono (Nat.le_refl _) (by decide)
      have hLoss :
          clampFloor inp.monthlyEarningsCents prior2023Schedule.s11_5MinMonthlyEarningsCents -
              inp.postAccidentEarningPowerCents ≤
            clampFloor inp.monthlyEarningsCents current2025Schedule.s11_5MinMonthlyEarningsCents -
              inp.postAccidentEarningPowerCents :=
        Nat.sub_le_sub_right hEff inp.postAccidentEarningPowerCents
      have hMul1 := Nat.mul_le_mul_right s10Numerator hLoss
      have hMul2 := Nat.mul_le_mul_right inp.sickLeaveDays hMul1
      exact Nat.div_le_div_right hMul2
  · intro hCeil hClaim
    unfold evalEmployeesComp
    rw [hRegP, hRegC]
    dsimp [scheduleParamsFor]
    have hCeilPrior : prior2023Schedule.monthlyEarningsCeilingCents ≤ inp.monthlyEarningsCents := by
      unfold prior2023Schedule Cents at *; dsimp at *; omega
    have hCeilCurr : current2025Schedule.monthlyEarningsCeilingCents ≤ inp.monthlyEarningsCents := by
      unfold current2025Schedule Cents at *; dsimp at *; omega
    have hEffP :
        clampBand inp.monthlyEarningsCents prior2023Schedule.s11_5MinMonthlyEarningsCents
          prior2023Schedule.monthlyEarningsCeilingCents =
          prior2023Schedule.monthlyEarningsCeilingCents :=
      clampBand_at_or_above_ceiling (by decide) hCeilPrior
    have hEffC :
        clampBand inp.monthlyEarningsCents current2025Schedule.s11_5MinMonthlyEarningsCents
          current2025Schedule.monthlyEarningsCeilingCents =
          current2025Schedule.monthlyEarningsCeilingCents :=
      clampBand_at_or_above_ceiling (by decide) hCeilCurr
    rcases hClaim with hFatal | hPti | ⟨hPpi, hBps⟩
    · rw [hFatal]
      dsimp
      rw [hEffP, hEffC]
      have hFloorP :
          clampFloor
            (prior2023Schedule.monthlyEarningsCeilingCents *
              fatalMonthsForBracket (ageBracketFor inp.ageAtAccident))
            prior2023Schedule.fatalMinCompensationCents =
            prior2023Schedule.monthlyEarningsCeilingCents *
              fatalMonthsForBracket (ageBracketFor inp.ageAtAccident) :=
        clampFloor_eq_self (fatal_ceiling_mul_ge_min .prior2023To2025 (ageBracketFor inp.ageAtAccident))
      have hFloorC :
          clampFloor
            (current2025Schedule.monthlyEarningsCeilingCents *
              fatalMonthsForBracket (ageBracketFor inp.ageAtAccident))
            current2025Schedule.fatalMinCompensationCents =
            current2025Schedule.monthlyEarningsCeilingCents *
              fatalMonthsForBracket (ageBracketFor inp.ageAtAccident) :=
        clampFloor_eq_self (fatal_ceiling_mul_ge_min .current2025 (ageBracketFor inp.ageAtAccident))
      rw [hFloorP, hFloorC]
      have hFun := clampCap_mono (c := inp.funeralExpensesClaimedCents) (by decide :
        prior2023Schedule.funeralExpensesCapCents ≤ current2025Schedule.funeralExpensesCapCents)
      exact Nat.add_lt_add_of_lt_of_le (fatal_ceiling_strict_jump (ageBracketFor inp.ageAtAccident)) hFun
    · rw [hPti]
      dsimp
      rw [hEffP, hEffC]
      have hFloorP :
          clampFloor
            (prior2023Schedule.monthlyEarningsCeilingCents *
              ptiMonthsForBracket (ageBracketFor inp.ageAtAccident))
            prior2023Schedule.ptiMinCompensationCents =
            prior2023Schedule.monthlyEarningsCeilingCents *
              ptiMonthsForBracket (ageBracketFor inp.ageAtAccident) :=
        clampFloor_eq_self (pti_ceiling_mul_ge_min .prior2023To2025 (ageBracketFor inp.ageAtAccident))
      have hFloorC :
          clampFloor
            (current2025Schedule.monthlyEarningsCeilingCents *
              ptiMonthsForBracket (ageBracketFor inp.ageAtAccident))
            current2025Schedule.ptiMinCompensationCents =
            current2025Schedule.monthlyEarningsCeilingCents *
              ptiMonthsForBracket (ageBracketFor inp.ageAtAccident) :=
        clampFloor_eq_self (pti_ceiling_mul_ge_min .current2025 (ageBracketFor inp.ageAtAccident))
      rw [hFloorP, hFloorC]
      have hAttn := clampCap_mono (c := inp.constantAttentionClaimedCents) (by decide :
        prior2023Schedule.constantAttentionCapCents ≤ current2025Schedule.constantAttentionCapCents)
      exact Nat.add_lt_add_of_lt_of_le (pti_ceiling_strict_jump (ageBracketFor inp.ageAtAccident)) hAttn
    · rw [hPpi]
      dsimp
      rw [hEffP, hEffC]
      have hFloorP :
          clampFloor
            (prior2023Schedule.monthlyEarningsCeilingCents *
              ptiMonthsForBracket (ageBracketFor inp.ageAtAccident))
            prior2023Schedule.ptiMinCompensationCents =
            prior2023Schedule.monthlyEarningsCeilingCents *
              ptiMonthsForBracket (ageBracketFor inp.ageAtAccident) :=
        clampFloor_eq_self (pti_ceiling_mul_ge_min .prior2023To2025 (ageBracketFor inp.ageAtAccident))
      have hFloorC :
          clampFloor
            (current2025Schedule.monthlyEarningsCeilingCents *
              ptiMonthsForBracket (ageBracketFor inp.ageAtAccident))
            current2025Schedule.ptiMinCompensationCents =
            current2025Schedule.monthlyEarningsCeilingCents *
              ptiMonthsForBracket (ageBracketFor inp.ageAtAccident) :=
        clampFloor_eq_self (pti_ceiling_mul_ge_min .current2025 (ageBracketFor inp.ageAtAccident))
      rw [hFloorP, hFloorC]
      unfold bpsDenominator
      exact div_10000_strict_lt (pti_ceiling_gap_ge_10000 (ageBracketFor inp.ageAtAccident)) hBps

/--
  Theorem 2: For any valid age `1..150` and any schedule/accident date, permanent total incapacity
  multiplier months strictly exceed fatal multiplier months (`fatalMonths < ptiMonths`), and older
  age brackets have non-increasing multipliers (`age1 <= age2 -> fatalMonths age2 <= fatalMonths age1`
  and `ptiMonths age2 <= ptiMonths age1`).
-/
theorem ec_age_multiplier_antitone_and_pti_exceeds_fatal
    (inp : EcInput)
    (age1 age2 : Nat)
    (_hAge1 : 1 ≤ age1 ∧ age1 ≤ 150)
    (_hAge2 : 1 ≤ age2 ∧ age2 ≤ 150) :
    let rFatal1 := evalEmployeesComp { inp with claimType := .fatal, ageAtAccident := age1 }
    let rPti1 := evalEmployeesComp { inp with claimType := .permanentTotalIncapacity, ageAtAccident := age1 }
    rFatal1.ageMultiplierMonths = fatalMonths age1 ∧
      rPti1.ageMultiplierMonths = ptiMonths age1 ∧
      fatalMonths age1 < ptiMonths age1 ∧
      (age1 ≤ age2 →
        fatalMonths age2 ≤ fatalMonths age1 ∧
          ptiMonths age2 ≤ ptiMonths age1) := by
  dsimp [evalEmployeesComp]
  refine ⟨rfl, rfl, ?_, ?_⟩
  · unfold fatalMonths ptiMonths ageBracketFor
    split
    · decide
    · split <;> decide
  · intro hLe
    unfold fatalMonths ptiMonths ageBracketFor fatalMonthsForBracket ptiMonthsForBracket
    by_cases h1_40 : age1 < 40
    · simp only [h1_40, ↓reduceIte]
      by_cases h2_40 : age2 < 40
      · simp [h2_40]
      · simp only [h2_40, ↓reduceIte]
        by_cases h2_55 : age2 ≤ 55 <;> simp [h2_55]
    · have h2_not40 : ¬ (age2 < 40) := by omega
      simp only [h1_40, h2_not40, ↓reduceIte]
      by_cases h1_55 : age1 ≤ 55
      · simp only [h1_55, ↓reduceIte]
        by_cases h2_55 : age2 ≤ 55 <;> simp [h2_55]
      · have h2_not55 : ¬ (age2 ≤ 55) := by omega
        simp [h1_55, h2_not55]

/--
  Theorem 3: For `fatal` and `permanentTotalIncapacity`, `lumpSumCompensationCents` is bounded below
  by `fatalMinCompensationCents` (resp. `ptiMinCompensationCents`) and bounded above by
  `monthlyEarningsCeilingCents * ageMultiplierMonths`, and remains constant at
  `monthlyEarningsCeilingCents * ageMultiplierMonths` for all `monthlyEarningsCents >= ceiling`.
-/
theorem ec_lump_sum_bounded_by_floor_and_ceiling
    (inp : EcInput) :
    let sched := scheduleParamsFor (scheduleRegimeFor inp.accidentDate)
    let rFatal := evalEmployeesComp { inp with claimType := .fatal }
    let rPti := evalEmployeesComp { inp with claimType := .permanentTotalIncapacity }
    (sched.fatalMinCompensationCents ≤ rFatal.lumpSumCompensationCents ∧
      rFatal.lumpSumCompensationCents ≤ sched.monthlyEarningsCeilingCents * rFatal.ageMultiplierMonths ∧
      (inp.monthlyEarningsCents ≥ sched.monthlyEarningsCeilingCents →
        rFatal.lumpSumCompensationCents =
          (evalEmployeesComp {
            inp with
            claimType := .fatal
            monthlyEarningsCents := sched.monthlyEarningsCeilingCents
          }).lumpSumCompensationCents ∧
        rFatal.lumpSumCompensationCents =
          sched.monthlyEarningsCeilingCents * rFatal.ageMultiplierMonths)) ∧
    (sched.ptiMinCompensationCents ≤ rPti.lumpSumCompensationCents ∧
      rPti.lumpSumCompensationCents ≤ sched.monthlyEarningsCeilingCents * rPti.ageMultiplierMonths ∧
      (inp.monthlyEarningsCents ≥ sched.monthlyEarningsCeilingCents →
        rPti.lumpSumCompensationCents =
          (evalEmployeesComp {
            inp with
            claimType := .permanentTotalIncapacity
            monthlyEarningsCents := sched.monthlyEarningsCeilingCents
          }).lumpSumCompensationCents ∧
        rPti.lumpSumCompensationCents =
          sched.monthlyEarningsCeilingCents * rPti.ageMultiplierMonths)) := by
  let reg := scheduleRegimeFor inp.accidentDate
  let b := ageBracketFor inp.ageAtAccident
  have hFc := schedule_floor_le_ceiling reg
  have hFatalCeilGeMin := fatal_ceiling_mul_ge_min reg b
  have hPtiCeilGeMin := pti_ceiling_mul_ge_min reg b
  dsimp [evalEmployeesComp]
  refine ⟨⟨?_, ?_, ?_⟩, ⟨?_, ?_, ?_⟩⟩
  · exact clampFloor_ge_floor _ _
  · have hEffLe :
        clampBand inp.monthlyEarningsCents
            (scheduleParamsFor reg).s11_5MinMonthlyEarningsCents
            (scheduleParamsFor reg).monthlyEarningsCeilingCents ≤
          (scheduleParamsFor reg).monthlyEarningsCeilingCents :=
      clampBand_le_ceiling hFc
    have hRawLe := Nat.mul_le_mul_right (fatalMonthsForBracket b) hEffLe
    exact clampFloor_le_of_le hRawLe hFatalCeilGeMin
  · intro hGeCeil
    have hEff1 :
        clampBand inp.monthlyEarningsCents
            (scheduleParamsFor reg).s11_5MinMonthlyEarningsCents
            (scheduleParamsFor reg).monthlyEarningsCeilingCents =
          (scheduleParamsFor reg).monthlyEarningsCeilingCents :=
      clampBand_at_or_above_ceiling hFc hGeCeil
    have hEff2 :
        clampBand (scheduleParamsFor reg).monthlyEarningsCeilingCents
            (scheduleParamsFor reg).s11_5MinMonthlyEarningsCents
            (scheduleParamsFor reg).monthlyEarningsCeilingCents =
          (scheduleParamsFor reg).monthlyEarningsCeilingCents :=
      clampBand_at_or_above_ceiling hFc (Nat.le_refl _)
    rw [hEff1, hEff2]
    exact ⟨rfl, clampFloor_eq_self hFatalCeilGeMin⟩
  · exact clampFloor_ge_floor _ _
  · have hEffLe :
        clampBand inp.monthlyEarningsCents
            (scheduleParamsFor reg).s11_5MinMonthlyEarningsCents
            (scheduleParamsFor reg).monthlyEarningsCeilingCents ≤
          (scheduleParamsFor reg).monthlyEarningsCeilingCents :=
      clampBand_le_ceiling hFc
    have hRawLe := Nat.mul_le_mul_right (ptiMonthsForBracket b) hEffLe
    exact clampFloor_le_of_le hRawLe hPtiCeilGeMin
  · intro hGeCeil
    have hEff1 :
        clampBand inp.monthlyEarningsCents
            (scheduleParamsFor reg).s11_5MinMonthlyEarningsCents
            (scheduleParamsFor reg).monthlyEarningsCeilingCents =
          (scheduleParamsFor reg).monthlyEarningsCeilingCents :=
      clampBand_at_or_above_ceiling hFc hGeCeil
    have hEff2 :
        clampBand (scheduleParamsFor reg).monthlyEarningsCeilingCents
            (scheduleParamsFor reg).s11_5MinMonthlyEarningsCents
            (scheduleParamsFor reg).monthlyEarningsCeilingCents =
          (scheduleParamsFor reg).monthlyEarningsCeilingCents :=
      clampBand_at_or_above_ceiling hFc (Nat.le_refl _)
    rw [hEff1, hEff2]
    exact ⟨rfl, clampFloor_eq_self hPtiCeilGeMin⟩

/--
  Theorem 4: Under Cap. 282 s.10 (`periodicalSickLeave` with `postAccidentEarningPowerCents = 0`
  and `sickLeaveDays = 30`), `monthlyEarningsCeilingCents = none` and
  `s10EarningsCeilingApplied = false`, and increasing `monthlyEarningsCents` above `3867000`
  (`HK$38,670`, e.g. `5000000` vs `3867000`, and for all `3867000 <= e1` with `e1 + 2 <= e2`)
  strictly increases `periodicalPaymentCents` (`3093600 < 4000000`), proving s.10 does not apply
  the s.6 / s.7 lump-sum monthly earnings ceiling.
-/
theorem ec_s10_periodical_pay_uncapped_above_monthly_ceiling
    (inp : EcInput) :
    let mkS10 (earn : Cents) :=
      evalEmployeesComp {
        inp with
        claimType := .periodicalSickLeave
        monthlyEarningsCents := earn
        postAccidentEarningPowerCents := 0
        sickLeaveDays := 30
      }
    let rAny := mkS10 inp.monthlyEarningsCents
    let r38670 := mkS10 3867000
    let r50000 := mkS10 5000000
    rAny.monthlyEarningsCeilingCents = none ∧
      rAny.s10EarningsCeilingApplied = false ∧
      r38670.periodicalPaymentCents = 3093600 ∧
      r50000.periodicalPaymentCents = 4000000 ∧
      r38670.periodicalPaymentCents < r50000.periodicalPaymentCents ∧
      (∀ e1 e2 : Cents, 3867000 ≤ e1 → e1 + 2 ≤ e2 →
        (mkS10 e1).periodicalPaymentCents < (mkS10 e2).periodicalPaymentCents) := by
  have hMinLe38670 :
      (scheduleParamsFor (scheduleRegimeFor inp.accidentDate)).s11_5MinMonthlyEarningsCents ≤ 3867000 := by
    cases scheduleRegimeFor inp.accidentDate <;> decide
  have hMinLe50000 :
      (scheduleParamsFor (scheduleRegimeFor inp.accidentDate)).s11_5MinMonthlyEarningsCents ≤ 5000000 := by
    cases scheduleRegimeFor inp.accidentDate <;> decide
  dsimp [evalEmployeesComp]
  have hCapPay :
      (clampFloor 3867000
          (scheduleParamsFor (scheduleRegimeFor inp.accidentDate)).s11_5MinMonthlyEarningsCents *
          s10Numerator * 30) / (s10Denominator * s10DaysPerMonth) = 3093600 := by
    rw [clampFloor_eq_self hMinLe38670]
    decide
  have h50kPay :
      (clampFloor 5000000
          (scheduleParamsFor (scheduleRegimeFor inp.accidentDate)).s11_5MinMonthlyEarningsCents *
          s10Numerator * 30) / (s10Denominator * s10DaysPerMonth) = 4000000 := by
    rw [clampFloor_eq_self hMinLe50000]
    decide
  refine ⟨rfl, rfl, hCapPay, h50kPay, ?_, ?_⟩
  · rw [hCapPay, h50kPay]
    decide
  · intro e1 e2 hGe hStep
    have hMinE1 :
        (scheduleParamsFor (scheduleRegimeFor inp.accidentDate)).s11_5MinMonthlyEarningsCents ≤ e1 :=
      Nat.le_trans hMinLe38670 hGe
    have hMinE2 :
        (scheduleParamsFor (scheduleRegimeFor inp.accidentDate)).s11_5MinMonthlyEarningsCents ≤ e2 := by
      unfold Cents at *; omega
    rw [clampFloor_eq_self hMinE1, clampFloor_eq_self hMinE2]
    unfold s10Numerator s10Denominator s10DaysPerMonth
    exact s10_30d_strict_lt hStep

/--
  Theorem 5: Under Cap. 282 s.40 & Fourth Schedule, for valid headcount `>= 1`,
  `s40MinInsuranceCoverCents` equals `10000000000` (`HK$100,000,000`) iff
  `employeeHeadcount <= 200`, and steps to `20000000000` (`HK$200,000,000`) iff
  `employeeHeadcount > 200`.
-/
theorem ec_s40_compulsory_insurance_step_at_200_headcount
    (inp : EcInput)
    (_hPos : 1 ≤ inp.employeeHeadcount) :
    let r := evalEmployeesComp inp
    (r.s40MinInsuranceCoverCents = 10000000000 ↔ inp.employeeHeadcount ≤ 200) ∧
      (200 < inp.employeeHeadcount → r.s40MinInsuranceCoverCents = 20000000000) ∧
      (r.s40MinInsuranceCoverCents = 20000000000 ↔ 200 < inp.employeeHeadcount) := by
  dsimp
  rw [s40_field_eq]
  unfold evalS40MinInsuranceCoverCents headcountThreshold s40CoverUpTo200Cents s40CoverOver200Cents
  split
  · next hLe =>
    have hNotGt : ¬ (200 < inp.employeeHeadcount) := by omega
    have hNe : (10000000000 : Cents) ≠ 20000000000 := by decide
    exact ⟨
      ⟨fun _ => hLe, fun _ => rfl⟩,
      fun hGt => False.elim (hNotGt hGt),
      ⟨fun hEq => False.elim (hNe hEq), fun hGt => False.elim (hNotGt hGt)⟩
    ⟩
  · next hNotLe =>
    have hGt : 200 < inp.employeeHeadcount := by omega
    have hNe : (20000000000 : Cents) ≠ 10000000000 := by decide
    exact ⟨
      ⟨fun hEq => False.elim (hNe hEq), fun hLe => False.elim (hNotLe hLe)⟩,
      fun _ => rfl,
      ⟨fun _ => hGt, fun _ => rfl⟩
    ⟩

/-! ## CLI JSON Evaluator (`hk-rules ec-caps ...`) -/

/-- Canonical list of the 5 exported Tier 3 Lean theorem names for `hk_employees_comp_eval`. -/
def ecLeanTheorems : List String := [
  "HKRules.Rules.Cap282.EmployeesComp.ec_2025_04_17_schedule_dominates_prior_schedule",
  "HKRules.Rules.Cap282.EmployeesComp.ec_age_multiplier_antitone_and_pti_exceeds_fatal",
  "HKRules.Rules.Cap282.EmployeesComp.ec_lump_sum_bounded_by_floor_and_ceiling",
  "HKRules.Rules.Cap282.EmployeesComp.ec_s10_periodical_pay_uncapped_above_monthly_ceiling",
  "HKRules.Rules.Cap282.EmployeesComp.ec_s40_compulsory_insurance_step_at_200_headcount"
]

private def parseNatStrict (label s : String) : Except String Nat :=
  match String.toNat? s.trimAscii.toString with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def jOptNat (opt : Option Nat) : String :=
  match opt with
  | some n => jNat n
  | none => "null"

/--
  CLI entrypoint matching:
  `hk-rules ec-caps <accident_date> <claim_type> <age> <monthly_earnings_cents> <funeral_cents> <constant_attention_cents> <loss_bps> <post_earning_cents> <sick_leave_days> <headcount>`
-/
def evalEmployeesCompCli
    (accDateStr claimTypeStr ageStr earningsStr funeralStr attnStr bpsStr postEarnStr sickDaysStr headcountStr : String) :
    Except String String := do
  let accDate ← parseIsoStrict "accident_date" accDateStr
  let claimType ←
    match parseClaimType claimTypeStr with
    | some ct => .ok ct
    | none => .error s!"Unsupported claim_type: {claimTypeStr}"
  let age ← parseNatStrict "age_at_accident" ageStr
  let earnings ← parseNatStrict "monthly_earnings_cents" earningsStr
  let funeral ← parseNatStrict "funeral_expenses_claimed_cents" funeralStr
  let attn ← parseNatStrict "constant_attention_claimed_cents" attnStr
  let bps ← parseNatStrict "loss_of_earning_capacity_bps" bpsStr
  let postEarn ← parseNatStrict "post_accident_earning_power_cents" postEarnStr
  let sickDays ← parseNatStrict "sick_leave_days" sickDaysStr
  let headcount ← parseNatStrict "employee_headcount" headcountStr
  let inp : EcInput := {
    accidentDate := accDate
    claimType := claimType
    ageAtAccident := age
    monthlyEarningsCents := earnings
    funeralExpensesClaimedCents := funeral
    constantAttentionClaimedCents := attn
    lossOfEarningCapacityBps := bps
    postAccidentEarningPowerCents := postEarn
    sickLeaveDays := sickDays
    employeeHeadcount := headcount
  }
  validateEmployeesCompInput inp
  let r := evalEmployeesComp inp
  .ok (jObj [
    ("ok", jBool true),
    ("rule_id", jStr "labour.cap282.ec_compensation_caps"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("schedule_regime", jStr r.scheduleRegime.toSlug),
    ("claim_type", jStr r.claimType.toSlug),
    ("age_bracket", jStr r.ageBracket.toSlug),
    ("age_multiplier_months", jNat r.ageMultiplierMonths),
    ("monthly_earnings_ceiling_cents", jOptNat r.monthlyEarningsCeilingCents),
    ("effective_monthly_earnings_cents", jNat r.effectiveMonthlyEarningsCents),
    ("minimum_floor_applied", jBool r.minimumFloorApplied),
    ("base_pti_compensation_cents", jOptNat r.basePtiCompensationCents),
    ("lump_sum_compensation_cents", jNat r.lumpSumCompensationCents),
    ("funeral_reimbursement_cents", jNat r.funeralReimbursementCents),
    ("constant_attention_award_cents", jNat r.constantAttentionAwardCents),
    ("periodical_payment_cents", jNat r.periodicalPaymentCents),
    ("s10_earnings_ceiling_applied", jBool r.s10EarningsCeilingApplied),
    ("total_statutory_payable_cents", jNat r.totalStatutoryPayableCents),
    ("s40_min_insurance_cover_cents", jNat r.s40MinInsuranceCoverCents),
    ("lean_theorems", jArr (ecLeanTheorems.map jStr))
  ])

end HKRules.Rules.Cap282.EmployeesComp
