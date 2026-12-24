/-
  HKRules.Rules.Cap163.MoneyLendersCaps
  Clean-room formalization of `hk_money_lenders_eval` in
  `hk_rules_mcp/rules/cap163_money_lenders_caps.py` (issue #174):

  - Money Lenders Ordinance (Cap. 163) commencement: 1980-12-12.
  - Pre/post-2022-12-30 statutory rate-cap reform:
    - s. 24 criminal prohibition: 60% -> 48% p.a. (6000 -> 4800 bps)
    - s. 25 presumed-extortionate threshold: 48% -> 36% p.a. (4800 -> 3600 bps)
  - Schedule 2 Paragraph 4 exact rational effective annual rate:
    - Net principal C = A - B (requires B < A)
    - Total payable F = D * E
    - Total interest G = F - C (requires F >= C)
    - Principal/interest appropriation ratio in bps (summing to 10000)
    - Exact cross-multiplied comparison against statutory caps
  - Compliance gates:
    - Cap. 155 Authorized Institution (s. 3) / Sch. 1 exemption
    - s. 18(1) 7-day signed memorandum
    - s. 22 compound interest, instalment ban, and default-rate step-up bans
    - s. 29(10) separate arrangement/handling fee ban
  - Companies Registry Licensing Condition 16 (effective 2026-08-01) DSR caps:
    - Unsecured personal loans only
    - Monthly income <= HK$6,000: DSR <= 35% (3500 bps)
    - Monthly income HK$6,000.01 to HK$12,000: DSR <= 40% (4000 bps)

  Pure Lean 4.36.0 (exact Nat arithmetic, zero external libraries, zero unproven declarations).
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json

namespace HKRules.Rules.Cap163.MoneyLendersCaps

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json

/-! ## Statutory Constants & Cutoffs -/

def ruleId : String := "cap163.money_lenders_caps"
def commencementDate : YMD := { year := 1980, month := 12, day := 12 }
def maxSupportedDate : YMD := { year := 2100, month := 12, day := 31 }
def rateCapReformCutoff : YMD := { year := 2022, month := 12, day := 30 }
def dsrPhase1Cutoff : YMD := { year := 2026, month := 8, day := 1 }

def preReformS24CapBps : Nat := 6000
def preReformS25ThresholdBps : Nat := 4800
def postReformS24CapBps : Nat := 4800
def postReformS25ThresholdBps : Nat := 3600

def dsrTier1MaxIncomeCents : Nat := 600000
def dsrTier1CapBps : Nat := 3500
def dsrTier2MaxIncomeCents : Nat := 1200000
def dsrTier2CapBps : Nat := 4000

def monthDays : Nat := 30
def monthsPerYear : Nat := 12
def weekDays : Nat := 7
def weeksPerYear : Nat := 52

def maxCents : Nat := 10000000000000
def maxFeeCents : Nat := 1000000000000
def maxInstalments : Nat := 600
def maxIntervalPeriods : Nat := 52
def maxIntervalDays : Nat := 365

def leanTheorems : List String := [
  "HKRules.Rules.Cap163.MoneyLendersCaps.rateCapBps_post_reform_strictly_tighter",
  "HKRules.Rules.Cap163.MoneyLendersCaps.rateCapBps_extortionate_lt_criminal",
  "HKRules.Rules.Cap163.MoneyLendersCaps.effectiveRate_monotone_in_deduction",
  "HKRules.Rules.Cap163.MoneyLendersCaps.effectiveRate_monotone_in_instalment",
  "HKRules.Rules.Cap163.MoneyLendersCaps.effectiveRateBps_monotone_in_deduction",
  "HKRules.Rules.Cap163.MoneyLendersCaps.principal_plus_interest_appropriation_eq_10000",
  "HKRules.Rules.Cap163.MoneyLendersCaps.exempt_ai_always_compliant",
  "HKRules.Rules.Cap163.MoneyLendersCaps.s24_exceeded_implies_s25_exceeded",
  "HKRules.Rules.Cap163.MoneyLendersCaps.post_reform_illegal_if_pre_reform_illegal",
  "HKRules.Rules.Cap163.MoneyLendersCaps.s22_rejects_illegal_clauses",
  "HKRules.Rules.Cap163.MoneyLendersCaps.s29_10_rejects_positive_separate_fee",
  "HKRules.Rules.Cap163.MoneyLendersCaps.s18_rejects_unsigned_memorandum",
  "HKRules.Rules.Cap163.MoneyLendersCaps.dsr_cap_routing_exact",
  "HKRules.Rules.Cap163.MoneyLendersCaps.dsr_cap_monotone_in_income",
  "HKRules.Rules.Cap163.MoneyLendersCaps.dsr_exceeded_iff_over_max_repayment",
  "HKRules.Rules.Cap163.MoneyLendersCaps.eval_rate_status_matches_flags",
  "HKRules.Rules.Cap163.MoneyLendersCaps.mr_a_cr_example_729_bps"
]

/-! ## Data Types -/

inductive InstalmentUnit where
  | month
  | week
  deriving Repr, DecidableEq

def InstalmentUnit.toSlug : InstalmentUnit → String
  | .month => "month"
  | .week => "week"

structure LoanInput where
  agreementDate : YMD
  amountBorrowedCents : Nat
  amountDeductedCents : Nat
  instalmentAmountCents : Nat
  instalmentCount : Nat
  instalmentUnit : InstalmentUnit := .month
  intervalCompletePeriod : Bool := true
  intervalValue : Nat := 1
  isAuthorizedInstitutionOrExempt : Bool := false
  memorandumSignedWithin7Days : Bool := true
  hasCompoundInterest : Bool := false
  prohibitsInstalments : Bool := false
  defaultRateExceedsSimpleContractRate : Bool := false
  separateArrangementFeeCents : Nat := 0
  isUnsecuredPersonalLoan : Bool := true
  borrowerMonthlyIncomeCents : Option Nat := none
  existingMonthlyUnsecuredRepaymentCents : Nat := 0
  deriving Repr, DecidableEq

structure RateCapRegime where
  slug : String
  s24CriminalCapBps : Nat
  s25ExtortionateThresholdBps : Nat
  deriving Repr, DecidableEq

structure LoanResult where
  agreementDate : YMD
  rateRegime : RateCapRegime
  amountBorrowedCents : Nat
  amountDeductedCents : Nat
  netPrincipalCents : Nat
  instalmentAmountCents : Nat
  instalmentCount : Nat
  instalmentUnit : InstalmentUnit
  intervalCompletePeriod : Bool
  intervalValue : Nat
  totalPayableCents : Nat
  totalInterestCents : Nat
  principalAppropriationBps : Nat
  interestAppropriationBps : Nat
  effectiveRateNumerator : Nat
  effectiveRateDenominator : Nat
  effectiveRateBps : Nat
  isAuthorizedInstitutionOrExempt : Bool
  exceedsS24CriminalCap : Bool
  exceedsS25ExtortionateThreshold : Bool
  rateStatus : String
  s18MemorandumCompliant : Bool
  s22CompoundCompliant : Bool
  s22InstalmentsCompliant : Bool
  s22DefaultRateCompliant : Bool
  s22Compliant : Bool
  s29_10NoSeparateFeeCompliant : Bool
  separateArrangementFeeCents : Nat
  dsrRegimeActive : Bool
  isUnsecuredPersonalLoan : Bool
  newMonthlyRepaymentCents : Nat
  existingMonthlyUnsecuredRepaymentCents : Nat
  totalMonthlyRepaymentCents : Nat
  borrowerMonthlyIncomeCents : Option Nat
  dsrCapBps : Option Nat
  dsrMaxMonthlyRepaymentCents : Option Nat
  dsrBps : Option Nat
  dsrExceedsCap : Bool
  dsrStatus : String
  overallCompliant : Bool
  deriving Repr, DecidableEq

/-! ## Pure Exact Integer Arithmetic Helpers -/

def ceilDiv (a b : Nat) : Nat :=
  (a + b - 1) / b

def roundHalfUpBps (num den : Nat) : Nat :=
  (num * 10000 + den / 2) / den

def annualFactor (unit : InstalmentUnit) (complete : Bool) : Nat :=
  match unit, complete with
  | .month, true => monthsPerYear
  | .month, false => monthsPerYear * monthDays
  | .week, true => weeksPerYear
  | .week, false => weeksPerYear * weekDays

def newMonthlyRepayment (unit : InstalmentUnit) (complete : Bool) (instalmentCents intervalValue : Nat) : Nat :=
  match unit, complete with
  | .month, true => ceilDiv instalmentCents intervalValue
  | .month, false => ceilDiv (instalmentCents * monthDays) intervalValue
  | .week, true => ceilDiv (instalmentCents * weeksPerYear) (monthsPerYear * intervalValue)
  | .week, false => ceilDiv (instalmentCents * weeksPerYear * weekDays) (monthsPerYear * intervalValue)

def routeRateCapRegime (d : YMD) : RateCapRegime :=
  if d.toKey < rateCapReformCutoff.toKey then
    {
      slug := "pre_2022_12_30"
      s24CriminalCapBps := preReformS24CapBps
      s25ExtortionateThresholdBps := preReformS25ThresholdBps
    }
  else
    {
      slug := "post_2022_12_30"
      s24CriminalCapBps := postReformS24CapBps
      s25ExtortionateThresholdBps := postReformS25ThresholdBps
    }

def schedule2RateNum (annualFac totalInterest : Nat) : Nat :=
  2 * annualFac * totalInterest

def schedule2RateDen (netPrincipal instalmentCount intervalValue : Nat) : Nat :=
  netPrincipal * (instalmentCount + 1) * intervalValue

def rateExceedsBps (num den capBps : Nat) : Bool :=
  decide (num * 10000 > capBps * den)

def computeRateStatus (exempt exceedsS24 exceedsS25 : Bool) : String :=
  if exempt then "exempt_authorized_institution"
  else if exceedsS24 then "illegal_criminal_rate"
  else if exceedsS25 then "presumed_extortionate"
  else "within_statutory_cap"

def dsrCapForIncome (incomeCents : Nat) : Option Nat :=
  if incomeCents ≤ dsrTier1MaxIncomeCents then
    some dsrTier1CapBps
  else if incomeCents ≤ dsrTier2MaxIncomeCents then
    some dsrTier2CapBps
  else
    none

def dsrCapActive (d : YMD) (exempt unsecured : Bool) (income? : Option Nat) : Option Nat :=
  if exempt then none
  else if d.toKey < dsrPhase1Cutoff.toKey then none
  else if !unsecured then none
  else
    match income? with
    | none => none
    | some inc => dsrCapForIncome inc

def evalLoanCore (inp : LoanInput) : LoanResult :=
  let netPrincipal := inp.amountBorrowedCents - inp.amountDeductedCents
  let totalPayable := inp.instalmentAmountCents * inp.instalmentCount
  let totalInterest := totalPayable - netPrincipal
  let annFac := annualFactor inp.instalmentUnit inp.intervalCompletePeriod
  let rateNum := schedule2RateNum annFac totalInterest
  let rateDen := schedule2RateDen netPrincipal inp.instalmentCount inp.intervalValue
  let effBps := roundHalfUpBps rateNum rateDen
  let pAppBps := roundHalfUpBps netPrincipal totalPayable
  let iAppBps := 10000 - pAppBps
  let regime := routeRateCapRegime inp.agreementDate
  let exempt := inp.isAuthorizedInstitutionOrExempt
  let excS24 := !exempt && rateExceedsBps rateNum rateDen regime.s24CriminalCapBps
  let excS25 := !exempt && rateExceedsBps rateNum rateDen regime.s25ExtortionateThresholdBps
  let rStatus := computeRateStatus exempt excS24 excS25
  let s18Ok := exempt || inp.memorandumSignedWithin7Days
  let s22CompOk := exempt || !inp.hasCompoundInterest
  let s22InstOk := exempt || !inp.prohibitsInstalments
  let s22DefOk := exempt || !inp.defaultRateExceedsSimpleContractRate
  let s22Ok := s22CompOk && s22InstOk && s22DefOk
  let s29Ok := exempt || (inp.separateArrangementFeeCents == 0)
  let dsrActive := decide (dsrPhase1Cutoff.toKey ≤ inp.agreementDate.toKey)
  let newMonthly := newMonthlyRepayment inp.instalmentUnit inp.intervalCompletePeriod inp.instalmentAmountCents inp.intervalValue
  let totalMonthly := inp.existingMonthlyUnsecuredRepaymentCents + newMonthly
  let dsrCapFromActive := dsrCapActive inp.agreementDate exempt inp.isUnsecuredPersonalLoan inp.borrowerMonthlyIncomeCents
  let (dsrCap?, dsrMax?, dsrBps?, dsrExc, dsrStatus) :=
    if exempt then
      (dsrCapFromActive, none, none, false, "exempt_authorized_institution")
    else if !dsrActive then
      (dsrCapFromActive, none, none, false, "before_2026_08_01_effective_date")
    else if !inp.isUnsecuredPersonalLoan then
      (dsrCapFromActive, none, none, false, "not_unsecured_personal_loan")
    else
      match inp.borrowerMonthlyIncomeCents with
      | none =>
        (dsrCapFromActive, none, none, false, "income_not_provided")
      | some inc =>
        match dsrCapForIncome inc with
        | none =>
          (none, none, none, false, "above_low_income_threshold")
        | some cap =>
          let maxRep := (inc * cap) / 10000
          if inc == 0 then
            if totalMonthly == 0 then
              (some cap, some maxRep, some 0, false, "compliant")
            else
              (some cap, some maxRep, none, true, "exceeds_cap")
          else
            let bps := roundHalfUpBps totalMonthly inc
            let exc := decide (totalMonthly * 10000 > cap * inc)
            (some cap, some maxRep, some bps, exc, if exc then "exceeds_cap" else "compliant")
  let dsrOk := dsrStatus != "exceeds_cap" && dsrStatus != "income_not_provided"
  let overall := exempt || (!excS24 && s18Ok && s22Ok && s29Ok && dsrOk)
  {
    agreementDate := inp.agreementDate
    rateRegime := regime
    amountBorrowedCents := inp.amountBorrowedCents
    amountDeductedCents := inp.amountDeductedCents
    netPrincipalCents := netPrincipal
    instalmentAmountCents := inp.instalmentAmountCents
    instalmentCount := inp.instalmentCount
    instalmentUnit := inp.instalmentUnit
    intervalCompletePeriod := inp.intervalCompletePeriod
    intervalValue := inp.intervalValue
    totalPayableCents := totalPayable
    totalInterestCents := totalInterest
    principalAppropriationBps := pAppBps
    interestAppropriationBps := iAppBps
    effectiveRateNumerator := rateNum
    effectiveRateDenominator := rateDen
    effectiveRateBps := effBps
    isAuthorizedInstitutionOrExempt := exempt
    exceedsS24CriminalCap := excS24
    exceedsS25ExtortionateThreshold := excS25
    rateStatus := rStatus
    s18MemorandumCompliant := s18Ok
    s22CompoundCompliant := s22CompOk
    s22InstalmentsCompliant := s22InstOk
    s22DefaultRateCompliant := s22DefOk
    s22Compliant := s22Ok
    s29_10NoSeparateFeeCompliant := s29Ok
    separateArrangementFeeCents := inp.separateArrangementFeeCents
    dsrRegimeActive := dsrActive
    isUnsecuredPersonalLoan := inp.isUnsecuredPersonalLoan
    newMonthlyRepaymentCents := newMonthly
    existingMonthlyUnsecuredRepaymentCents := inp.existingMonthlyUnsecuredRepaymentCents
    totalMonthlyRepaymentCents := totalMonthly
    borrowerMonthlyIncomeCents := inp.borrowerMonthlyIncomeCents
    dsrCapBps := dsrCap?
    dsrMaxMonthlyRepaymentCents := dsrMax?
    dsrBps := dsrBps?
    dsrExceedsCap := dsrExc
    dsrStatus := dsrStatus
    overallCompliant := overall
  }

def evalLoan (inp : LoanInput) : Except String LoanResult := do
  if inp.agreementDate.toKey < commencementDate.toKey || inp.agreementDate.toKey > maxSupportedDate.toKey then
    throw "agreement_date must be between 1980-12-12 and 2100-12-31"
  if inp.amountBorrowedCents < 1 || inp.amountBorrowedCents > maxCents then
    throw "amount_borrowed_cents out of range"
  if inp.amountDeductedCents > maxCents then
    throw "amount_deducted_cents out of range"
  if inp.amountDeductedCents ≥ inp.amountBorrowedCents then
    throw "amount_deducted_cents must be strictly less than amount_borrowed_cents"
  if inp.instalmentAmountCents < 1 || inp.instalmentAmountCents > maxCents then
    throw "instalment_amount_cents out of range"
  if inp.instalmentCount < 1 || inp.instalmentCount > maxInstalments then
    throw "instalment_count out of range"
  let netPrincipal := inp.amountBorrowedCents - inp.amountDeductedCents
  if inp.instalmentAmountCents * inp.instalmentCount < netPrincipal then
    throw "total payable must be >= net principal"
  if inp.intervalCompletePeriod then
    if inp.intervalValue < 1 || inp.intervalValue > maxIntervalPeriods then
      throw "interval_periods out of range"
  else
    if inp.intervalValue < 1 || inp.intervalValue > maxIntervalDays then
      throw "interval_days out of range"
  if inp.separateArrangementFeeCents > maxFeeCents then
    throw "separate_arrangement_fee_cents out of range"
  if let some inc := inp.borrowerMonthlyIncomeCents then
    if inc > maxCents then
      throw "borrower_monthly_income_cents out of range"
  if inp.existingMonthlyUnsecuredRepaymentCents > maxCents then
    throw "existing_monthly_unsecured_repayment_cents out of range"
  return evalLoanCore inp

/-! ## General Formal Theorems -/

/-- Post-2022-12-30 reform strictly tightens both s. 24 (60% -> 48%) and s. 25 (48% -> 36%) caps. -/
theorem rateCapBps_post_reform_strictly_tighter (dPre dPost : YMD)
    (hPre : dPre.toKey < rateCapReformCutoff.toKey)
    (hPost : rateCapReformCutoff.toKey ≤ dPost.toKey) :
    (routeRateCapRegime dPost).s24CriminalCapBps < (routeRateCapRegime dPre).s24CriminalCapBps ∧
    (routeRateCapRegime dPost).s25ExtortionateThresholdBps < (routeRateCapRegime dPre).s25ExtortionateThresholdBps := by
  unfold routeRateCapRegime
  have h1 : ¬(dPost.toKey < rateCapReformCutoff.toKey) := by omega
  simp [hPre, h1, preReformS24CapBps, postReformS24CapBps, preReformS25ThresholdBps, postReformS25ThresholdBps]

/-- In both pre- and post-reform regimes, the s. 25 extortionate threshold is strictly below the s. 24 criminal cap. -/
theorem rateCapBps_extortionate_lt_criminal (d : YMD) :
    (routeRateCapRegime d).s25ExtortionateThresholdBps < (routeRateCapRegime d).s24CriminalCapBps := by
  unfold routeRateCapRegime
  split <;> decide

/-- Holding gross loan, instalment amount, count, and interval fixed, higher upfront deduction B raises the exact effective rate. -/
theorem effectiveRate_monotone_in_deduction
    (a b1 b2 d e k annFac : Nat)
    (hb : b1 ≤ b2)
    (_hb2 : b2 < a)
    (_hpay : a - b1 ≤ d * e) :
    schedule2RateNum annFac (d * e - (a - b1)) * schedule2RateDen (a - b2) e k ≤
    schedule2RateNum annFac (d * e - (a - b2)) * schedule2RateDen (a - b1) e k := by
  unfold schedule2RateNum schedule2RateDen
  have hc : a - b2 ≤ a - b1 := Nat.sub_le_sub_left hb a
  have hg : d * e - (a - b1) ≤ d * e - (a - b2) := Nat.sub_le_sub_left hc (d * e)
  have h1 : (2 * annFac * (d * e - (a - b1))) * ((a - b2) * (e + 1) * k) ≤
            (2 * annFac * (d * e - (a - b2))) * ((a - b2) * (e + 1) * k) :=
    Nat.mul_le_mul_right _ (Nat.mul_le_mul_left _ hg)
  have h2 : (2 * annFac * (d * e - (a - b2))) * ((a - b2) * (e + 1) * k) ≤
            (2 * annFac * (d * e - (a - b2))) * ((a - b1) * (e + 1) * k) :=
    Nat.mul_le_mul_left _ (Nat.mul_le_mul_right k (Nat.mul_le_mul_right (e + 1) hc))
  exact Nat.le_trans h1 h2

/-- Holding loan principal, deduction, count, and interval fixed, higher instalment D raises the exact effective rate. -/
theorem effectiveRate_monotone_in_instalment
    (c d1 d2 e k annFac : Nat)
    (hd : d1 ≤ d2) :
    schedule2RateNum annFac (d1 * e - c) * schedule2RateDen c e k ≤
    schedule2RateNum annFac (d2 * e - c) * schedule2RateDen c e k := by
  unfold schedule2RateNum schedule2RateDen
  have hpay : d1 * e ≤ d2 * e := Nat.mul_le_mul_right e hd
  have hg : d1 * e - c ≤ d2 * e - c := Nat.sub_le_sub_right hpay c
  exact Nat.mul_le_mul_right _ (Nat.mul_le_mul_left _ hg)

private theorem half_up_eq_double (n d : Nat) (hd : 0 < d) :
    (n + d / 2) / d = (2 * n + d) / (2 * d) := by
  apply Nat.le_antisymm
  · have hmul : ((n + d / 2) / d) * d ≤ n + d / 2 := Nat.div_mul_le_self _ _
    have h2d : 0 < 2 * d := by omega
    refine Nat.le_div_iff_mul_le h2d |>.mpr ?_
    have h2mul : 2 * (((n + d / 2) / d) * d) ≤ 2 * (n + d / 2) := Nat.mul_le_mul_left 2 hmul
    have heq : ((n + d / 2) / d) * (2 * d) = 2 * (((n + d / 2) / d) * d) := by
      simp [Nat.mul_comm, Nat.mul_left_comm]
    omega
  · refine Nat.le_div_iff_mul_le hd |>.mpr ?_
    have hmul : ((2 * n + d) / (2 * d)) * (2 * d) ≤ 2 * n + d := Nat.div_mul_le_self _ _
    have heq : ((2 * n + d) / (2 * d)) * (2 * d) = 2 * (((2 * n + d) / (2 * d)) * d) := by
      simp [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm]
    omega

/-- Higher upfront deduction weakly increases rounded effective_rate_bps (requires non-zero denominator). -/
theorem effectiveRateBps_monotone_in_deduction
    (a b1 b2 d e k annFac : Nat)
    (hb : b1 ≤ b2)
    (hb2 : b2 < a)
    (hpay : a - b1 ≤ d * e)
    (hk : 0 < k) :
    roundHalfUpBps (schedule2RateNum annFac (d * e - (a - b1))) (schedule2RateDen (a - b1) e k) ≤
    roundHalfUpBps (schedule2RateNum annFac (d * e - (a - b2))) (schedule2RateDen (a - b2) e k) := by
  unfold roundHalfUpBps
  let n1 := schedule2RateNum annFac (d * e - (a - b1))
  let n2 := schedule2RateNum annFac (d * e - (a - b2))
  let d1 := schedule2RateDen (a - b1) e k
  let d2 := schedule2RateDen (a - b2) e k
  have hd2_pos : 0 < d2 := by
    have ha2 : 0 < a - b2 := by omega
    have he1 : 0 < e + 1 := Nat.succ_pos e
    exact Nat.mul_pos (Nat.mul_pos ha2 he1) hk
  have hd1_pos : 0 < d1 := by
    have ha1 : 0 < a - b1 := by omega
    have he1 : 0 < e + 1 := Nat.succ_pos e
    exact Nat.mul_pos (Nat.mul_pos ha1 he1) hk
  change (n1 * 10000 + d1 / 2) / d1 ≤ (n2 * 10000 + d2 / 2) / d2
  rw [half_up_eq_double (n1 * 10000) d1 hd1_pos, half_up_eq_double (n2 * 10000) d2 hd2_pos]
  have hcross : n1 * d2 ≤ n2 * d1 :=
    effectiveRate_monotone_in_deduction a b1 b2 d e k annFac hb hb2 hpay
  have hstep : (2 * (n1 * 10000) + d1) * (2 * d2) ≤ (2 * (n2 * 10000) + d2) * (2 * d1) := by
    have hmul : 40000 * (n1 * d2) ≤ 40000 * (n2 * d1) := Nat.mul_le_mul_left 40000 hcross
    have hterm : ∀ n a b : Nat, 2 * (n * 10000) * (2 * a) = 40000 * (n * a) ∧ b * (2 * a) = 2 * (b * a) := by
      intro n a b
      constructor
      · calc 2 * (n * 10000) * (2 * a) = (2 * 10000 * 2) * (n * a) := by
              ac_rfl
          _ = 40000 * (n * a) := by rfl
      · ac_rfl
    have hl : (2 * (n1 * 10000) + d1) * (2 * d2) = 40000 * (n1 * d2) + 2 * (d1 * d2) := by
      rw [Nat.add_mul, (hterm n1 d2 d1).1, (hterm n1 d2 d1).2]
    have hr : (2 * (n2 * 10000) + d2) * (2 * d1) = 40000 * (n2 * d1) + 2 * (d1 * d2) := by
      rw [Nat.add_mul, (hterm n2 d1 d2).1, (hterm n2 d1 d2).2, Nat.mul_comm d2 d1]
    omega
  refine Nat.le_div_iff_mul_le (by omega : 0 < 2 * d2) |>.mpr ?_
  have hq : ((2 * (n1 * 10000) + d1) / (2 * d1)) * (2 * d1) ≤ 2 * (n1 * 10000) + d1 :=
    Nat.div_mul_le_self _ _
  have hmul1 : ((2 * (n1 * 10000) + d1) / (2 * d1)) * (2 * d1) * (2 * d2) ≤
               (2 * (n1 * 10000) + d1) * (2 * d2) :=
    Nat.mul_le_mul_right _ hq
  have hchain : ((2 * (n1 * 10000) + d1) / (2 * d1)) * (2 * d2) * (2 * d1) ≤
                (2 * (n2 * 10000) + d2) * (2 * d1) := by
    have hswap : ((2 * (n1 * 10000) + d1) / (2 * d1)) * (2 * d2) * (2 * d1) =
                 ((2 * (n1 * 10000) + d1) / (2 * d1)) * (2 * d1) * (2 * d2) := by
      simp [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm]
    exact Nat.le_trans (hswap ▸ hmul1) hstep
  exact Nat.le_of_mul_le_mul_right hchain (by omega : 0 < 2 * d1)

/-- Principal and interest appropriation ratios in bps always sum to 10000 for valid loans. -/
theorem principal_plus_interest_appropriation_eq_10000 (inp : LoanInput)
    (hB : inp.amountDeductedCents < inp.amountBorrowedCents)
    (hF : inp.amountBorrowedCents - inp.amountDeductedCents ≤ inp.instalmentAmountCents * inp.instalmentCount) :
    (evalLoanCore inp).principalAppropriationBps + (evalLoanCore inp).interestAppropriationBps = 10000 := by
  unfold evalLoanCore roundHalfUpBps
  dsimp only
  let c := inp.amountBorrowedCents - inp.amountDeductedCents
  let f := inp.instalmentAmountCents * inp.instalmentCount
  change (c * 10000 + f / 2) / f + (10000 - (c * 10000 + f / 2) / f) = 10000
  have hc_le_f : c ≤ f := hF
  have hf_pos : 0 < f := by omega
  have hdiv_le : (c * 10000 + f / 2) / f ≤ 10000 := by
    have hlt : c * 10000 + f / 2 < f * Nat.succ 10000 := by
      have hf2 : f / 2 < f := Nat.div_lt_self hf_pos (Nat.lt_succ_self 1)
      have hc10 : c * 10000 ≤ f * 10000 := Nat.mul_le_mul_right 10000 hc_le_f
      rw [Nat.mul_succ]
      omega
    exact Nat.le_of_lt_succ (Nat.div_lt_of_lt_mul hlt)
  omega

/-- Cap. 155 Authorized Institutions / Sch. 1 exempted persons are exempt from every Cap. 163 & DSR gate. -/
theorem exempt_ai_always_compliant (inp : LoanInput)
    (hEx : inp.isAuthorizedInstitutionOrExempt = true) :
    (evalLoanCore inp).exceedsS24CriminalCap = false ∧
    (evalLoanCore inp).exceedsS25ExtortionateThreshold = false ∧
    (evalLoanCore inp).rateStatus = "exempt_authorized_institution" ∧
    (evalLoanCore inp).s18MemorandumCompliant = true ∧
    (evalLoanCore inp).s22Compliant = true ∧
    (evalLoanCore inp).s29_10NoSeparateFeeCompliant = true ∧
    (evalLoanCore inp).dsrStatus = "exempt_authorized_institution" ∧
    (evalLoanCore inp).overallCompliant = true := by
  simp [evalLoanCore, computeRateStatus, hEx]

/-- Exceeding the s. 24 criminal rate cap always implies exceeding the s. 25 extortionate threshold. -/
theorem s24_exceeded_implies_s25_exceeded (inp : LoanInput)
    (h : (evalLoanCore inp).exceedsS24CriminalCap = true) :
    (evalLoanCore inp).exceedsS25ExtortionateThreshold = true := by
  unfold evalLoanCore at h ⊢
  dsimp only at h ⊢
  cases hEx : inp.isAuthorizedInstitutionOrExempt
  · simp only [hEx, Bool.not_false, Bool.true_and] at h ⊢
    unfold rateExceedsBps at h ⊢
    have hGt := of_decide_eq_true h
    have hLt := rateCapBps_extortionate_lt_criminal inp.agreementDate
    have hMul : (routeRateCapRegime inp.agreementDate).s25ExtortionateThresholdBps *
                schedule2RateDen (inp.amountBorrowedCents - inp.amountDeductedCents) inp.instalmentCount inp.intervalValue ≤
                (routeRateCapRegime inp.agreementDate).s24CriminalCapBps *
                schedule2RateDen (inp.amountBorrowedCents - inp.amountDeductedCents) inp.instalmentCount inp.intervalValue :=
      Nat.mul_le_mul_right _ (Nat.le_of_lt hLt)
    exact decide_eq_true (by omega)
  · simp [hEx] at h

/-- Any non-exempt loan that is illegal pre-2022-12-30 (> 60%) remains illegal post-2022-12-30 (> 48%). -/
theorem post_reform_illegal_if_pre_reform_illegal (inp : LoanInput) (dPre dPost : YMD)
    (hPre : dPre.toKey < rateCapReformCutoff.toKey)
    (hPost : rateCapReformCutoff.toKey ≤ dPost.toKey)
    (hIll : (evalLoanCore { inp with agreementDate := dPre }).exceedsS24CriminalCap = true) :
    (evalLoanCore { inp with agreementDate := dPost }).exceedsS24CriminalCap = true := by
  unfold evalLoanCore at hIll ⊢
  dsimp only at hIll ⊢
  cases hEx : inp.isAuthorizedInstitutionOrExempt
  · simp only [hEx, Bool.not_false, Bool.true_and] at hIll ⊢
    unfold rateExceedsBps at hIll ⊢
    have hGt := of_decide_eq_true hIll
    have hTight := (rateCapBps_post_reform_strictly_tighter dPre dPost hPre hPost).1
    have hMul : (routeRateCapRegime dPost).s24CriminalCapBps *
                schedule2RateDen (inp.amountBorrowedCents - inp.amountDeductedCents) inp.instalmentCount inp.intervalValue ≤
                (routeRateCapRegime dPre).s24CriminalCapBps *
                schedule2RateDen (inp.amountBorrowedCents - inp.amountDeductedCents) inp.instalmentCount inp.intervalValue :=
      Nat.mul_le_mul_right _ (Nat.le_of_lt hTight)
    exact decide_eq_true (by omega)
  · simp [hEx] at hIll

/-- Non-exempt loans with any prohibited s. 22 clause fail both s22Compliant and overallCompliant. -/
theorem s22_rejects_illegal_clauses (inp : LoanInput)
    (hNonEx : inp.isAuthorizedInstitutionOrExempt = false)
    (hBad : inp.hasCompoundInterest = true ∨ inp.prohibitsInstalments = true ∨ inp.defaultRateExceedsSimpleContractRate = true) :
    (evalLoanCore inp).s22Compliant = false ∧ (evalLoanCore inp).overallCompliant = false := by
  unfold evalLoanCore
  dsimp only
  simp only [hNonEx, Bool.false_or]
  rcases hBad with h | h | h <;> simp [h]

/-- Non-exempt loans with a positive separate arrangement/handling fee fail s. 29(10) and overallCompliant. -/
theorem s29_10_rejects_positive_separate_fee (inp : LoanInput)
    (hNonEx : inp.isAuthorizedInstitutionOrExempt = false)
    (hFee : 0 < inp.separateArrangementFeeCents) :
    (evalLoanCore inp).s29_10NoSeparateFeeCompliant = false ∧ (evalLoanCore inp).overallCompliant = false := by
  have hNe : (inp.separateArrangementFeeCents == 0) = false := by
    cases h : (inp.separateArrangementFeeCents == 0)
    · rfl
    · have := eq_of_beq h; omega
  unfold evalLoanCore
  dsimp only
  simp [hNonEx, hNe]

/-- Non-exempt loans without a s. 18 signed 7-day memorandum fail s18MemorandumCompliant and overallCompliant. -/
theorem s18_rejects_unsigned_memorandum (inp : LoanInput)
    (hNonEx : inp.isAuthorizedInstitutionOrExempt = false)
    (hNoMemo : inp.memorandumSignedWithin7Days = false) :
    (evalLoanCore inp).s18MemorandumCompliant = false ∧ (evalLoanCore inp).overallCompliant = false := by
  unfold evalLoanCore
  dsimp only
  simp [hNonEx, hNoMemo]

/-- Exact CR Licensing Condition 16 DSR cap routing across date, exemption, loan type, and income tiers. -/
theorem dsr_cap_routing_exact (d : YMD) (exempt unsecured : Bool) (income? : Option Nat) :
    dsrCapActive d exempt unsecured income? =
      if exempt || decide (d.toKey < dsrPhase1Cutoff.toKey) || !unsecured then none
      else match income? with
        | none => none
        | some inc =>
          if inc ≤ 600000 then some 3500
          else if inc ≤ 1200000 then some 4000
          else none := by
  unfold dsrCapActive dsrCapForIncome
  cases exempt <;> cases unsecured <;> cases income? <;>
    simp [dsrTier1MaxIncomeCents, dsrTier1CapBps, dsrTier2MaxIncomeCents, dsrTier2CapBps]
  by_cases hd : d.toKey < dsrPhase1Cutoff.toKey
  · simp [hd]
  · simp [hd]; rfl

/-- Within the low-income DSR scope (<= HK$12,000), higher income gets a weakly higher cap and max repayment. -/
theorem dsr_cap_monotone_in_income (inc1 inc2 cap1 cap2 : Nat)
    (hLe : inc1 ≤ inc2)
    (h1 : dsrCapForIncome inc1 = some cap1)
    (h2 : dsrCapForIncome inc2 = some cap2) :
    cap1 ≤ cap2 ∧ (inc1 * cap1) / 10000 ≤ (inc2 * cap2) / 10000 := by
  unfold dsrCapForIncome at h1 h2
  by_cases ha1 : inc1 ≤ dsrTier1MaxIncomeCents
  · simp [ha1] at h1; subst h1
    by_cases ha2 : inc2 ≤ dsrTier1MaxIncomeCents
    · simp [ha2] at h2; subst h2
      exact ⟨Nat.le_refl _, Nat.div_le_div_right (Nat.mul_le_mul_right _ hLe)⟩
    · by_cases hb2 : inc2 ≤ dsrTier2MaxIncomeCents
      · simp [ha2, hb2] at h2; subst h2
        exact ⟨by decide, Nat.div_le_div_right (Nat.mul_le_mul hLe (by decide : dsrTier1CapBps ≤ dsrTier2CapBps))⟩
      · simp [ha2, hb2] at h2
  · by_cases hb1 : inc1 ≤ dsrTier2MaxIncomeCents
    · simp [ha1, hb1] at h1; subst h1
      have ha2 : ¬(inc2 ≤ dsrTier1MaxIncomeCents) := by omega
      by_cases hb2 : inc2 ≤ dsrTier2MaxIncomeCents
      · simp [ha2, hb2] at h2; subst h2
        exact ⟨Nat.le_refl _, Nat.div_le_div_right (Nat.mul_le_mul_right _ hLe)⟩
      · simp [ha2, hb2] at h2
    · simp [ha1, hb1] at h1

/-- Exact rational DSR breach test matches integer floor max repayment with zero rounding loophole. -/
theorem dsr_exceeded_iff_over_max_repayment (total inc capBps : Nat) :
    total * 10000 > capBps * inc ↔ total > (inc * capBps) / 10000 := by
  have hcomm : capBps * inc = inc * capBps := Nat.mul_comm capBps inc
  rw [hcomm]
  constructor
  · intro h
    omega
  · intro h
    omega

/-- `rateStatus` partitions outcomes exhaustively across exempt, s. 24 criminal, s. 25 extortionate, and compliant loans. -/
theorem eval_rate_status_matches_flags (inp : LoanInput) :
    let r := evalLoanCore inp
    (r.rateStatus = "exempt_authorized_institution" ↔ r.isAuthorizedInstitutionOrExempt = true) ∧
    (r.rateStatus = "illegal_criminal_rate" ↔ r.isAuthorizedInstitutionOrExempt = false ∧ r.exceedsS24CriminalCap = true) ∧
    (r.rateStatus = "presumed_extortionate" ↔ r.isAuthorizedInstitutionOrExempt = false ∧ r.exceedsS24CriminalCap = false ∧ r.exceedsS25ExtortionateThreshold = true) ∧
    (r.rateStatus = "within_statutory_cap" ↔ r.isAuthorizedInstitutionOrExempt = false ∧ r.exceedsS24CriminalCap = false ∧ r.exceedsS25ExtortionateThreshold = false) := by
  have hpart : ∀ (ex e24 e25 : Bool),
      (computeRateStatus ex (!ex && e24) (!ex && e25) = "exempt_authorized_institution" ↔ ex = true) ∧
      (computeRateStatus ex (!ex && e24) (!ex && e25) = "illegal_criminal_rate" ↔ ex = false ∧ (!ex && e24) = true) ∧
      (computeRateStatus ex (!ex && e24) (!ex && e25) = "presumed_extortionate" ↔ ex = false ∧ (!ex && e24) = false ∧ (!ex && e25) = true) ∧
      (computeRateStatus ex (!ex && e24) (!ex && e25) = "within_statutory_cap" ↔ ex = false ∧ (!ex && e24) = false ∧ (!ex && e25) = false) := by
    intro ex e24 e25
    cases ex <;> cases e24 <;> cases e25 <;> simp [computeRateStatus]
  exact hpart _ _ _

/-- Kernel-checked Companies Registry "Mr. A" example: HK$100,000 x 48 months @ HK$2,393.40 = 729 bps. -/
theorem mr_a_cr_example_729_bps :
    let r := evalLoanCore {
      agreementDate := { year := 2023, month := 1, day := 15 }
      amountBorrowedCents := 10000000
      amountDeductedCents := 0
      instalmentAmountCents := 239340
      instalmentCount := 48
      instalmentUnit := .month
      intervalCompletePeriod := true
      intervalValue := 1
    }
    r.netPrincipalCents = 10000000 ∧
    r.totalPayableCents = 11488320 ∧
    r.totalInterestCents = 1488320 ∧
    r.effectiveRateBps = 729 ∧
    r.rateStatus = "within_statutory_cap" := by
  decide

/-! ## Strict CLI Parser & JSON Receipt Serializer -/

private def jOptNat : Option Nat → String
  | none => "null"
  | some n => jNat n

private def parseNatStrict (label s : String) : Except String Nat :=
  if s.isEmpty || !s.toList.all Char.isDigit then
    .error s!"Invalid integer for {label}"
  else
    match s.toNat? with
    | some n => .ok n
    | none => .error s!"Invalid integer for {label}"

private def parseOptNat (label s : String) : Except String (Option Nat) :=
  if s == "-" then .ok none
  else some <$> parseNatStrict label s

private def parseFlag (label s : String) : Except String Bool :=
  match s with
  | "1" => .ok true
  | "0" => .ok false
  | _ => .error s!"Invalid flag for {label}: expected 0 or 1"

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if d.toISO == s then .ok d
    else .error s!"Invalid ISO date for {label}"
  | none => .error s!"Invalid ISO date for {label}"

private def parseUnit (s : String) : Except String InstalmentUnit :=
  match s with
  | "month" => .ok .month
  | "week" => .ok .week
  | _ => .error "Invalid instalment_unit: expected month or week"

def evalMoneyLendersCli (args : List String) : Except String String := do
  match args with
  | [dateStr, borrowedStr, deductedStr, instAmtStr, instCntStr, unitStr, completeStr, periodsStr, daysStr,
     exemptStr, memoStr, compoundStr, noInstStr, defaultStr, feeStr, unsecuredStr, incomeStr, existingStr] =>
    let complete ← parseFlag "interval_complete_period" completeStr
    let intervalValue ←
      if complete then
        if daysStr != "-" then .error "interval_days must be - when interval_complete_period is 1"
        else parseNatStrict "interval_periods" periodsStr
      else
        if periodsStr != "-" then .error "interval_periods must be - when interval_complete_period is 0"
        else parseNatStrict "interval_days" daysStr
    let inp : LoanInput := {
      agreementDate := ← parseIsoStrict "agreement_date" dateStr
      amountBorrowedCents := ← parseNatStrict "amount_borrowed_cents" borrowedStr
      amountDeductedCents := ← parseNatStrict "amount_deducted_cents" deductedStr
      instalmentAmountCents := ← parseNatStrict "instalment_amount_cents" instAmtStr
      instalmentCount := ← parseNatStrict "instalment_count" instCntStr
      instalmentUnit := ← parseUnit unitStr
      intervalCompletePeriod := complete
      intervalValue := intervalValue
      isAuthorizedInstitutionOrExempt := ← parseFlag "is_authorized_institution_or_exempt" exemptStr
      memorandumSignedWithin7Days := ← parseFlag "memorandum_signed_within_7_days" memoStr
      hasCompoundInterest := ← parseFlag "has_compound_interest" compoundStr
      prohibitsInstalments := ← parseFlag "prohibits_instalments" noInstStr
      defaultRateExceedsSimpleContractRate := ← parseFlag "default_rate_exceeds_simple_contract_rate" defaultStr
      separateArrangementFeeCents := ← parseNatStrict "separate_arrangement_fee_cents" feeStr
      isUnsecuredPersonalLoan := ← parseFlag "is_unsecured_personal_loan" unsecuredStr
      borrowerMonthlyIncomeCents := ← parseOptNat "borrower_monthly_income_cents" incomeStr
      existingMonthlyUnsecuredRepaymentCents := ← parseNatStrict "existing_monthly_unsecured_repayment_cents" existingStr
    }
    let r ← evalLoan inp
    return jObj [
      ("ok", jBool true),
      ("rule_id", jStr ruleId),
      ("verification_tier", jStr "tier3_lean4_proved"),
      ("lean_theorems", jArr (leanTheorems.map jStr)),
      ("agreement_date", jStr r.agreementDate.toISO),
      ("commencement_date", jStr commencementDate.toISO),
      ("rate_regime", jStr r.rateRegime.slug),
      ("s24_criminal_cap_bps", jNat r.rateRegime.s24CriminalCapBps),
      ("s25_extortionate_threshold_bps", jNat r.rateRegime.s25ExtortionateThresholdBps),
      ("amount_borrowed_cents", jNat r.amountBorrowedCents),
      ("amount_deducted_cents", jNat r.amountDeductedCents),
      ("net_principal_cents", jNat r.netPrincipalCents),
      ("instalment_amount_cents", jNat r.instalmentAmountCents),
      ("instalment_count", jNat r.instalmentCount),
      ("instalment_unit", jStr r.instalmentUnit.toSlug),
      ("interval_complete_period", jBool r.intervalCompletePeriod),
      ("interval_value", jNat r.intervalValue),
      ("total_payable_cents", jNat r.totalPayableCents),
      ("total_interest_cents", jNat r.totalInterestCents),
      ("principal_appropriation_bps", jNat r.principalAppropriationBps),
      ("interest_appropriation_bps", jNat r.interestAppropriationBps),
      ("effective_rate_numerator", jNat r.effectiveRateNumerator),
      ("effective_rate_denominator", jNat r.effectiveRateDenominator),
      ("effective_rate_bps", jNat r.effectiveRateBps),
      ("is_authorized_institution_or_exempt", jBool r.isAuthorizedInstitutionOrExempt),
      ("exceeds_s24_criminal_cap", jBool r.exceedsS24CriminalCap),
      ("exceeds_s25_extortionate_threshold", jBool r.exceedsS25ExtortionateThreshold),
      ("requires_court_extortionate_review", jBool r.exceedsS25ExtortionateThreshold),
      ("rate_status", jStr r.rateStatus),
      ("s18_memorandum_compliant", jBool r.s18MemorandumCompliant),
      ("s22_compound_compliant", jBool r.s22CompoundCompliant),
      ("s22_instalments_compliant", jBool r.s22InstalmentsCompliant),
      ("s22_default_rate_compliant", jBool r.s22DefaultRateCompliant),
      ("s22_compliant", jBool r.s22Compliant),
      ("s29_10_no_separate_fee_compliant", jBool r.s29_10NoSeparateFeeCompliant),
      ("separate_arrangement_fee_cents", jNat r.separateArrangementFeeCents),
      ("dsr_regime_active", jBool r.dsrRegimeActive),
      ("is_unsecured_personal_loan", jBool r.isUnsecuredPersonalLoan),
      ("new_monthly_repayment_cents", jNat r.newMonthlyRepaymentCents),
      ("existing_monthly_unsecured_repayment_cents", jNat r.existingMonthlyUnsecuredRepaymentCents),
      ("total_monthly_repayment_cents", jNat r.totalMonthlyRepaymentCents),
      ("borrower_monthly_income_cents", jOptNat r.borrowerMonthlyIncomeCents),
      ("dsr_cap_bps", jOptNat r.dsrCapBps),
      ("dsr_max_monthly_repayment_cents", jOptNat r.dsrMaxMonthlyRepaymentCents),
      ("dsr_bps", jOptNat r.dsrBps),
      ("dsr_exceeds_cap", jBool r.dsrExceedsCap),
      ("dsr_status", jStr r.dsrStatus),
      ("overall_compliant", jBool r.overallCompliant)
    ]
  | _ => .error "Usage: hk-rules cap163-money-lenders <date> <borrowed> <deducted> <instalment> <count> <unit> <complete> <periods|-> <days|-> <exempt> <memo> <compound> <no_inst> <default_stepup> <fee> <unsecured> <income|-> <existing>"

private def runMoneyLendersCli (args : List String) : IO UInt32 := do
  match evalMoneyLendersCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap163-money-lenders", runMoneyLendersCli)
]

end HKRules.Rules.Cap163.MoneyLendersCaps
