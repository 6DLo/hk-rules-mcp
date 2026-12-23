/-
  HKRules.Rules.Cap41.IaLevyCobp
  Clean-room formalization of both modes of `hk_ia_levy_card_cap_eval` in
  `hk_rules_mcp/rules/cap41_ia_levy_cobp.py` (issue #257).

  `levy`: the levy a policyholder pays on insurance premiums (Insurance (Levy) Order, Cap. 41J, ss. 2-7 and Schedule).
  - Each premium is charged at the rate for the period in which its policy year begins, to the nearest cent.
  - With a premium payment schedule, all the charges share one maximum. It is multiplied only if premiums are due less
    often than once a year. With no schedule, each premium has its own maximum.
  - The ceiling of the penalty for levies not remitted (Cap. 41I s. 4(4)) is worked out for information.

  `card`: who bears a personal card loss under ss. 37 and 39 of the Code of Banking Practice (December 2023). The Code
  is not legislation. The outcome is `undetermined` in the cases listed at
  `result_is_left_open_exactly_for_conduct_visible_faults_and_late_reports`. That is a label of this tool, not a list of
  everything that the Code leaves open.
  - Not modelled: a loss that arose because the issuer's reporting channels were down. The issuer bears it if notice
    follows within a reasonable time (s. 38.3). No input says that a loss was of this kind, and the receipt says so.

  The inputs are facts that the caller supplies, such as the start of the policy year, or whether notice was prompt.
  Nothing here shows that they are right. The Order does not say how to round an exact half cent. Rounding it up is a
  convention.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap622.AgmDeadline
import HKRules.Rules.ImmD.SpecifiedSchemeFees

namespace HKRules.Rules.Cap41.IaLevyCobp

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum addDays)
open HKRules.Rules.Cap622.AgmDeadline (ValidYMD)
open HKRules.Rules.ImmD.SpecifiedSchemeFees (date_keys_and_day_numbers_have_the_same_order)

/-! ## Input checks shared by both modes -/

/-- Largest amount accepted by the Python tool. An input guard, not a legal limit. -/
def maxCents : Nat := 1000000000000000

private def outOfRange (field : String) (low high : Nat) : String :=
  s!"Field '{field}' out of range ({low}..{high})."

/-- The first check that failed, in the order given. -/
def firstFailure (checks : List (Option String)) : Option String := checks.findSome? id

private theorem firstFailure_none {checks : List (Option String)} (h : firstFailure checks = none) :
    ∀ c ∈ checks, c = none := by
  simpa [firstFailure] using h

/-! ## Insurance levy: parameters -/

/-- A row of the Schedule to Cap. 41J. The rate is in parts per million, so 0.04% is 400. -/
structure LevyPhase where
  start : YMD
  ratePpm : Nat
  generalMaximum : Cents
  longTermMaximum : Cents
  deriving Repr, DecidableEq

def phase1 : LevyPhase :=
  { start := { year := 2018, month := 1, day := 1 }, ratePpm := 400
    generalMaximum := hkd 2000, longTermMaximum := hkd 40 }
def phase2 : LevyPhase :=
  { start := { year := 2019, month := 4, day := 1 }, ratePpm := 600
    generalMaximum := hkd 3000, longTermMaximum := hkd 60 }
def phase3 : LevyPhase :=
  { start := { year := 2020, month := 4, day := 1 }, ratePpm := 850
    generalMaximum := hkd 4250, longTermMaximum := hkd 85 }
def phase4 : LevyPhase :=
  { start := { year := 2021, month := 4, day := 1 }, ratePpm := 1000
    generalMaximum := hkd 5000, longTermMaximum := hkd 100 }

/-- The row for a policy year that begins on this day, or none before 2018. -/
def phaseFor (start : YMD) : Option LevyPhase :=
  if phase4.start.toKey ≤ start.toKey then some phase4
  else if phase3.start.toKey ≤ start.toKey then some phase3
  else if phase2.start.toKey ≤ start.toKey then some phase2
  else if phase1.start.toKey ≤ start.toKey then some phase1
  else none

/-- Specified general business (s. 2) leaves out classes 5, 6, 7, 11 and 12. -/
def specifiedGeneralClasses : List Nat := [1, 2, 3, 4, 8, 9, 10, 13, 14, 15, 16, 17]

/-- Input guards of the Python tool. -/
def maxPayments : Nat := 512
def maxIntervalMonths : Nat := 1000000000
def maxUnremittedCents : Nat := 100000000000000

/-! ## Insurance levy: inputs -/

inductive Business where
  | longTerm
  | general
  /-- Both class I (long term) and class 2 (general). -/
  | classIAnd2
  deriving Repr, DecidableEq

def Business.toSlug : Business → String
  | .longTerm => "long_term"
  | .general => "general"
  | .classIAnd2 => "class_I_and_2"

def Business.all : List Business := [.longTerm, .general, .classIAnd2]

/-- The inputs of the `levy` mode, for premiums that share one policy year and one maximum. -/
structure LevyInput where
  policyYearStart : YMD
  business : Business
  /-- Class number in Cap. 41 Sch. 1 Part 3, only for `general`. -/
  generalClass : Option Nat := none
  reinsurance : Bool := false
  captiveInsurer : Bool := false
  /-- Whether the contract has a premium payment schedule. -/
  scheduled : Bool
  /-- Whole months between successive scheduled premiums. -/
  intervalMonths : Option Nat := none
  /-- A further fraction of a month. -/
  partialMonth : Bool := false
  payments : List Cents
  /-- Premiums outside the schedule that share its maximum. -/
  extraPayments : Option (List Cents) := none
  unremittedLevy : Option Cents := none
  deriving Repr, DecidableEq

/-! ## Insurance levy: evaluator -/

/--
  `n / d` to the nearest whole cent (s. 7). The Order does not say what to do with an exact half. Rounding it up is
  a convention, and the receipt says so.
-/
def nearestCent (n d : Nat) : Cents := (2 * n + d) / (2 * d)

/-- s. 4(a): specified long term or general business, as defined in s. 2. -/
def LevyInput.isSpecifiedBusiness (inp : LevyInput) : Bool :=
  match inp.business with
  | .general => inp.generalClass.any specifiedGeneralClasses.contains
  | _ => true

inductive Exclusion where
  | outsideSchedule
  | outsideSpecifiedGeneralBusiness
  | reinsurance
  | captiveInsurer
  deriving Repr, DecidableEq

def Exclusion.toSlug : Exclusion → String
  | .outsideSchedule => "outside_schedule"
  | .outsideSpecifiedGeneralBusiness => "outside_specified_general_business"
  | .reinsurance => "reinsurance"
  | .captiveInsurer => "captive_insurer"

/-- Every reason why no levy is payable, in the Python tool's order. -/
def LevyInput.exclusions (inp : LevyInput) : List Exclusion :=
  (if (phaseFor inp.policyYearStart).isNone then [.outsideSchedule] else []) ++
    (if inp.isSpecifiedBusiness then [] else [.outsideSpecifiedGeneralBusiness]) ++
    (if inp.reinsurance then [.reinsurance] else []) ++
    (if inp.captiveInsurer then [.captiveInsurer] else [])

/-- The row of the Schedule that applies, or none if no levy is payable. -/
def LevyInput.phase (inp : LevyInput) : Option LevyPhase :=
  if inp.exclusions = [] then phaseFor inp.policyYearStart else none

def LevyInput.ratePpm (inp : LevyInput) : Nat :=
  match inp.phase with
  | some p => p.ratePpm
  | none => 0

/-- s. 6(5): the maximum in column 3 or 4 of the Schedule. -/
def LevyInput.relevantMaximum (inp : LevyInput) : Cents :=
  match inp.phase with
  | some p => if inp.business = .longTerm then p.longTermMaximum else p.generalMaximum
  | none => 0

/-- s. 6(6), "specified ratio": the months between scheduled premiums, rounded up. -/
def LevyInput.monthsRoundedUp (inp : LevyInput) : Nat :=
  inp.intervalMonths.getD 0 + inp.partialMonth.toNat

inductive CapScope where
  /-- s. 6(4): no schedule. -/
  | perPayment
  /-- s. 6(1) and (2): premiums once a year or more often. -/
  | policyYear
  /-- s. 6(3): premiums less often than once a year. -/
  | insurancePeriod
  deriving Repr, DecidableEq

def CapScope.toSlug : CapScope → String
  | .perPayment => "per_payment"
  | .policyYear => "policy_year"
  | .insurancePeriod => "insurance_period"

def LevyInput.capScope (inp : LevyInput) : CapScope :=
  if !inp.scheduled then .perPayment
  else if 12 < inp.monthsRoundedUp then .insurancePeriod
  else .policyYear

/-- Numerator of the ratio over 12 that the maximum is multiplied by. -/
def LevyInput.capMonths (inp : LevyInput) : Nat :=
  if inp.capScope = .insurancePeriod then inp.monthsRoundedUp else 12

def LevyInput.effectiveMaximum (inp : LevyInput) : Cents :=
  nearestCent (inp.relevantMaximum * inp.capMonths) 12

def LevyInput.premiums (inp : LevyInput) : List Cents :=
  inp.payments ++ inp.extraPayments.getD []

/-- s. 5: the levy on one premium before any maximum. -/
def LevyInput.charge (inp : LevyInput) (premium : Cents) : Cents :=
  nearestCent (premium * inp.ratePpm) 1000000

/-- ss. 5 to 7. -/
def LevyInput.levy (inp : LevyInput) : Cents :=
  if inp.scheduled then min (inp.premiums.map inp.charge).sum inp.effectiveMaximum
  else (inp.premiums.map fun p => min (inp.charge p) inp.effectiveMaximum).sum

/-- Cap. 41I s. 4(4)(a): HK$10,000. -/
def nonremittanceBase : Cents := hkd 10000
/-- Cap. 41I s. 4(4)(b): 20 times the levies not remitted. -/
def nonremittanceMultiple : Nat := 20

/-- The calculated fields of a levy receipt. -/
structure LevyReceipt where
  exclusions : List Exclusion
  /-- Whether the general maximum applies, or none if no levy is payable. -/
  generalCategory : Option Bool
  ratePpm : Nat
  relevantMaximum : Cents
  capScope : CapScope
  capMonths : Nat
  effectiveMaximum : Cents
  paymentCount : Nat
  levyCents : Cents
  /-- Ceiling of the penalty for levies not remitted, if an amount was given. For information only. -/
  nonremittanceCeiling : Option Cents
  deriving Repr, DecidableEq

def LevyInput.receipt (inp : LevyInput) : LevyReceipt :=
  { exclusions := inp.exclusions
    generalCategory := if inp.exclusions = [] then some (decide (inp.business ≠ .longTerm)) else none
    ratePpm := inp.ratePpm
    relevantMaximum := inp.relevantMaximum
    capScope := inp.capScope
    capMonths := inp.capMonths
    effectiveMaximum := inp.effectiveMaximum
    paymentCount := inp.premiums.length
    levyCents := inp.levy
    nonremittanceCeiling := inp.unremittedLevy.map fun a => max nonremittanceBase (a * nonremittanceMultiple) }

private def LevyInput.classError (inp : LevyInput) : Option String :=
  match inp.business, inp.generalClass with
  | .general, none => some "Missing required integer field: general_class"
  | .general, some c => if c < 1 ∨ 17 < c then some (outOfRange "general_class" 1 17) else none
  | _, some _ => some "general_class is only used with general business."
  | _, none => none

private def paymentsError (field : String) (payments : List Cents) : Option String :=
  if payments = [] ∨ maxPayments < payments.length then
    some s!"{field} must contain 1 to {maxPayments} payments."
  else if payments.any fun p => decide (maxCents < p) then some (outOfRange field 0 maxCents)
  else none

private def LevyInput.scheduleError (inp : LevyInput) : Option String :=
  if inp.scheduled then
    match inp.intervalMonths with
    | none => some "Missing required integer field: interval_months"
    | some whole =>
      if maxIntervalMonths < whole then some (outOfRange "interval_months" 0 maxIntervalMonths)
      else if whole = 0 ∧ inp.partialMonth = false then some "The scheduled interval must be positive."
      else if 12 ≤ whole ∧ inp.payments.length ≠ 1 then
        some "Supply one scheduled premium for an annual or longer interval."
      else inp.extraPayments.bind (paymentsError "extra_payments_cents")
  else if inp.intervalMonths.isSome ∨ inp.extraPayments.isSome ∨ inp.partialMonth = true then
    some "Schedule fields require scheduled=true."
  else none

/-- Every check on the inputs after they have been read, in the Python tool's order. -/
def LevyInput.firstError (inp : LevyInput) : Option String :=
  firstFailure [
    inp.classError,
    paymentsError "payments_cents" inp.payments,
    inp.scheduleError,
    inp.unremittedLevy.bind fun a =>
      if a < 1 ∨ maxUnremittedCents < a then some (outOfRange "unremitted_levy_cents" 1 maxUnremittedCents) else none]

/-- The `levy` mode: the first failed check, or the receipt. Called by the CLI. -/
def evalLevy (inp : LevyInput) : Except String LevyReceipt :=
  match inp.firstError with
  | some message => .error message
  | none => .ok inp.receipt

/-! ## Insurance levy: reading an accepted evaluation -/

private theorem evalLevy_ok_iff (inp : LevyInput) (r : LevyReceipt) :
    evalLevy inp = .ok r ↔ inp.firstError = none ∧ inp.receipt = r := by
  unfold evalLevy
  cases inp.firstError <;> simp

private theorem accepted_schedule (inp : LevyInput) (h : inp.firstError = none) :
    (inp.scheduled = false → inp.extraPayments = none) ∧
      (inp.scheduled = true → ∃ whole, inp.intervalMonths = some whole ∧
        (12 ≤ whole → inp.payments.length = 1) ∧ 1 ≤ whole + if inp.partialMonth then 1 else 0) := by
  have hS : inp.scheduleError = none := firstFailure_none h _ (by simp)
  unfold LevyInput.scheduleError at hS
  refine ⟨fun hF => ?_, fun hT => ?_⟩
  · simp only [hF, Bool.false_eq_true, ite_false] at hS
    split at hS
    · cases hS
    · rename_i hNot
      cases hE : inp.extraPayments with
      | none => rfl
      | some l => simp [hE] at hNot
  · simp only [hT, ite_true] at hS
    cases hI : inp.intervalMonths with
    | none => simp [hI] at hS
    | some whole =>
      simp only [hI] at hS
      repeat' split at hS
      all_goals first
        | cases hS
        | skip
      rename_i hPositive hOne
      refine ⟨whole, rfl, fun hYear => by simpa [hYear] using hOne, ?_⟩
      cases hP : inp.partialMonth <;> simp [hP] at hPositive ⊢
      omega

private theorem sum_map_le {f g : Cents → Cents} (h : ∀ p, f p ≤ g p) :
    ∀ l : List Cents, (l.map f).sum ≤ (l.map g).sum
  | [] => Nat.le_refl _
  | p :: l => by
    simp only [List.map_cons, List.sum_cons]
    exact Nat.add_le_add (h p) (sum_map_le h l)

private theorem sum_map_min_le (f : Cents → Cents) (cap : Cents) :
    ∀ l : List Cents, (l.map fun p => min (f p) cap).sum ≤ l.length * cap
  | [] => Nat.zero_le _
  | p :: l => by
    simp only [List.map_cons, List.sum_cons, List.length_cons, Nat.succ_mul]
    rw [Nat.add_comm]
    exact Nat.add_le_add (sum_map_min_le f cap l) (Nat.min_le_right _ _)

/-! ## Insurance levy: rounding -/

/--
  s. 7. For every amount `n / d`, `nearestCent n d` is the one whole number of cents within half a cent of it, taking
  the higher one for an exact half.
-/
theorem nearest_cent_is_the_only_one_within_half_a_cent (n d c : Nat) (hd : 0 < d) :
    nearestCent n d = c ↔ 2 * n < 2 * (d * c) + d ∧ 2 * (d * c) ≤ 2 * n + d := by
  have h2 : 0 < 2 * d := by omega
  have hA : c * (2 * d) = 2 * (d * c) := by rw [Nat.mul_comm c, Nat.mul_assoc]
  unfold nearestCent
  rw [Nat.div_eq_iff h2, hA]
  omega

/--
  The tool rounds the maximum first and then takes the smaller figure. For every total of whole cents and every maximum
  `n / d`, that is the same as rounding the smaller of the two. The total is in whole cents because the charge on each
  premium is rounded on its own. This does not say that rounding the sum of the exact charges would give the same.
-/
theorem rounding_the_maximum_first_changes_nothing (total n d : Nat) (hd : 0 < d) :
    min total (nearestCent n d) = nearestCent (min (d * total) n) d := by
  symm
  rw [nearest_cent_is_the_only_one_within_half_a_cent _ _ _ hd]
  have hN := (nearest_cent_is_the_only_one_within_half_a_cent n d (nearestCent n d) hd).mp rfl
  generalize nearestCent n d = c at hN
  rcases Nat.le_total total c with hle | hle
  · have hMul : d * total ≤ d * c := Nat.mul_le_mul_left d hle
    rw [Nat.min_eq_left hle]
    omega
  · have hMul : d * c ≤ d * total := Nat.mul_le_mul_left d hle
    rw [Nat.min_eq_right hle]
    rcases Nat.lt_or_eq_of_le hle with hlt | rfl
    · have hStep : d * (c + 1) ≤ d * total := Nat.mul_le_mul_left d hlt
      rw [Nat.mul_succ] at hStep
      omega
    · omega

private theorem nearestCent_mono {n m : Nat} (d : Nat) (h : n ≤ m) : nearestCent n d ≤ nearestCent m d :=
  Nat.div_le_div_right (by omega)

private theorem nearestCent_twelfths (n : Nat) : nearestCent (n * 12) 12 = n := by
  show (2 * (n * 12) + 12) / (2 * 12) = n
  omega

/-! ## Insurance levy: when it is payable, and at what rate -/

private theorem phaseFor_isNone (d : YMD) : (phaseFor d).isNone = true ↔ d.toKey < 20180101 := by
  have h1 : phase1.start.toKey = 20180101 := rfl
  have h2 : phase2.start.toKey = 20190401 := rfl
  have h3 : phase3.start.toKey = 20200401 := rfl
  have h4 : phase4.start.toKey = 20210401 := rfl
  unfold phaseFor
  rw [h1, h2, h3, h4]
  repeat' split
  all_goals simp
  all_goals omega

private theorem exclusions_nil (inp : LevyInput) :
    inp.exclusions = [] ↔ 20180101 ≤ inp.policyYearStart.toKey ∧ inp.isSpecifiedBusiness = true ∧
      inp.reinsurance = false ∧ inp.captiveInsurer = false := by
  have hP := phaseFor_isNone inp.policyYearStart
  unfold LevyInput.exclusions
  cases h0 : (phaseFor inp.policyYearStart).isNone <;> cases h1 : inp.isSpecifiedBusiness <;>
    cases h2 : inp.reinsurance <;> cases h3 : inp.captiveInsurer <;> simp [h0] at hP ⊢ <;> omega

private theorem accepted_class (inp : LevyInput) (h : inp.firstError = none) (hB : inp.business = .general) :
    ∃ c, inp.generalClass = some c := by
  have hC : inp.classError = none := firstFailure_none h _ (by simp)
  unfold LevyInput.classError at hC
  cases hG : inp.generalClass with
  | none => simp [hB, hG] at hC
  | some c => exact ⟨c, rfl⟩

/--
  s. 4. A levy is payable exactly when the contract is long term business, is both class I and class 2, or is general
  business of a class other than 5, 6, 7, 11 and 12; it is neither reinsurance nor underwritten by a captive insurer;
  and the policy year begins on or after 1 January 2018. If not, the rate, the maximum and the levy are all zero.
-/
theorem levy_is_payable_exactly_under_section_4 (inp : LevyInput) (r : LevyReceipt) (h : evalLevy inp = .ok r) :
    (r.exclusions = [] ↔
        (inp.business = .general →
          ∃ c, inp.generalClass = some c ∧ c ∈ [1, 2, 3, 4, 8, 9, 10, 13, 14, 15, 16, 17]) ∧
        inp.reinsurance = false ∧ inp.captiveInsurer = false ∧ 20180101 ≤ inp.policyYearStart.toKey) ∧
      (r.exclusions ≠ [] → r.ratePpm = 0 ∧ r.effectiveMaximum = 0 ∧ r.levyCents = 0) := by
  obtain ⟨hOk, rfl⟩ := (evalLevy_ok_iff inp r).mp h
  have hSpec : inp.isSpecifiedBusiness = true ↔ (inp.business = .general →
      ∃ c, inp.generalClass = some c ∧ c ∈ [1, 2, 3, 4, 8, 9, 10, 13, 14, 15, 16, 17]) := by
    unfold LevyInput.isSpecifiedBusiness
    cases hB : inp.business with
    | general =>
      obtain ⟨c, hC⟩ := accepted_class inp hOk hB
      simp [hC, specifiedGeneralClasses]
    | longTerm => simp
    | classIAnd2 => simp
  refine ⟨?_, fun hEx => ?_⟩
  · simp only [LevyInput.receipt]
    rw [exclusions_nil, hSpec]
    constructor
    · rintro ⟨h1, h2, h3, h4⟩
      exact ⟨h2, h3, h4, h1⟩
    · rintro ⟨h2, h3, h4, h1⟩
      exact ⟨h1, h2, h3, h4⟩
  · simp only [LevyInput.receipt] at hEx ⊢
    have hP : inp.phase = none := by simp [LevyInput.phase, hEx]
    have hRate : inp.ratePpm = 0 := by simp [LevyInput.ratePpm, hP]
    have hMax : inp.effectiveMaximum = 0 := by
      simp [LevyInput.effectiveMaximum, LevyInput.relevantMaximum, hP, nearestCent]
    refine ⟨hRate, hMax, ?_⟩
    unfold LevyInput.levy
    rw [hMax]
    split
    · exact Nat.min_zero _
    · exact Nat.le_zero.mp (sum_map_min_le inp.charge 0 _)

/--
  s. 5, s. 6(5) and the Schedule. The rate and the maximum are those of the period in which the policy year begins.
  Business that is both class I and class 2 takes the general maximum (s. 2). Keys are `YYYYMMDD`.
-/
theorem rate_and_maximum_follow_the_schedule (inp : LevyInput) (r : LevyReceipt) (h : evalLevy inp = .ok r)
    (hPayable : r.exclusions = []) :
    let key := inp.policyYearStart.toKey
    let row := fun (rate general longTerm : Nat) =>
      r.ratePpm = rate ∧ r.relevantMaximum = if inp.business = .longTerm then hkd longTerm else hkd general
    (20180101 ≤ key ∧ key < 20190401 ∧ row 400 2000 40) ∨ (20190401 ≤ key ∧ key < 20200401 ∧ row 600 3000 60) ∨
      (20200401 ≤ key ∧ key < 20210401 ∧ row 850 4250 85) ∨ (20210401 ≤ key ∧ row 1000 5000 100) := by
  obtain ⟨-, rfl⟩ := (evalLevy_ok_iff inp r).mp h
  simp only [LevyInput.receipt] at hPayable ⊢
  have hStart := ((exclusions_nil inp).mp hPayable).1
  have h1 : phase1.start.toKey = 20180101 := rfl
  have h2 : phase2.start.toKey = 20190401 := rfl
  have h3 : phase3.start.toKey = 20200401 := rfl
  have h4 : phase4.start.toKey = 20210401 := rfl
  have hPhase : inp.phase = phaseFor inp.policyYearStart := by simp [LevyInput.phase, hPayable]
  simp only [LevyInput.ratePpm, LevyInput.relevantMaximum, hPhase, phaseFor, h1, h2, h3, h4]
  by_cases c4 : 20210401 ≤ inp.policyYearStart.toKey
  · right; right; right
    simp [c4, phase4]
  · by_cases c3 : 20200401 ≤ inp.policyYearStart.toKey
    · right; right; left
      simp [c4, c3, phase3]
      omega
    · by_cases c2 : 20190401 ≤ inp.policyYearStart.toKey
      · right; left
        simp [c4, c3, c2, phase2]
        omega
      · left
        simp [c4, c3, c2, hStart, phase1]
        omega

/-! ## Insurance levy: the maximum -/

private theorem effectiveMaximum_within_a_year (inp : LevyInput) (h : inp.capScope ≠ .insurancePeriod) :
    inp.effectiveMaximum = inp.relevantMaximum := by
  simp only [LevyInput.effectiveMaximum, LevyInput.capMonths, h, ite_false]
  exact nearestCent_twelfths _

/--
  ss. 5 to 7, from the inputs to the levy. Each premium is charged at the rate, to the nearest cent.
  With no schedule, each charge has its own maximum (s. 6(4)). With a schedule, all the charges, extra premiums
  included, share one. That is the full maximum if premiums are due once a year or more often, however short the
  interval (s. 6(1) and (2)), and the maximum times the months between premiums over 12, with a part of a month
  counted as a month, if they are due less often (s. 6(3)). At intervals of a year or more the maximum is for each
  scheduled premium, and only one is accepted. The interval is never zero.
-/
theorem levy_is_the_sum_of_the_charges_up_to_the_section_6_maximum
    (inp : LevyInput) (r : LevyReceipt) (h : evalLevy inp = .ok r) :
    let charge := fun premium => nearestCent (premium * r.ratePpm) 1000000
    (inp.scheduled = false →
        r.capScope = .perPayment ∧ r.effectiveMaximum = r.relevantMaximum ∧
          r.levyCents = (inp.payments.map fun p => min (charge p) r.relevantMaximum).sum) ∧
      (inp.scheduled = true → ∃ whole, inp.intervalMonths = some whole ∧ (12 ≤ whole → inp.payments.length = 1) ∧
        let months := whole + if inp.partialMonth then 1 else 0
        let total := ((inp.payments ++ inp.extraPayments.getD []).map charge).sum
        1 ≤ months ∧ (months ≤ 12 → r.capScope = .policyYear ∧ r.effectiveMaximum = r.relevantMaximum ∧
            r.levyCents = min total r.relevantMaximum) ∧
          (12 < months → r.capScope = .insurancePeriod ∧ r.capMonths = months ∧
            r.effectiveMaximum = nearestCent (r.relevantMaximum * months) 12 ∧
              r.levyCents = min total r.effectiveMaximum)) := by
  obtain ⟨hOk, rfl⟩ := (evalLevy_ok_iff inp r).mp h
  obtain ⟨hNone, hSome⟩ := accepted_schedule inp hOk
  simp only [LevyInput.receipt]
  refine ⟨fun hF => ?_, fun hT => ?_⟩
  · have hScope : inp.capScope = .perPayment := by simp [LevyInput.capScope, hF]
    have hMax := effectiveMaximum_within_a_year inp (by simp [hScope])
    refine ⟨hScope, hMax, ?_⟩
    simp only [LevyInput.levy, hF, Bool.false_eq_true, ite_false, hMax, LevyInput.premiums, hNone hF,
      Option.getD_none, List.append_nil, LevyInput.charge]
  · obtain ⟨whole, hWhole, hOne, hPositive⟩ := hSome hT
    have hMonths : inp.monthsRoundedUp = whole + if inp.partialMonth then 1 else 0 := by
      simp only [LevyInput.monthsRoundedUp, hWhole, Option.getD_some]
      cases inp.partialMonth <;> rfl
    refine ⟨whole, hWhole, hOne, hPositive, fun hLe => ?_, fun hGt => ?_⟩
    · have hScope : inp.capScope = .policyYear := by
        rw [← hMonths] at hLe
        simp [LevyInput.capScope, hT, Nat.not_lt.mpr hLe]
      have hMax := effectiveMaximum_within_a_year inp (by simp [hScope])
      refine ⟨hScope, hMax, ?_⟩
      simp only [LevyInput.levy, hT, ite_true, hMax, LevyInput.premiums]
      rfl
    · have hScope : inp.capScope = .insurancePeriod := by
        rw [← hMonths] at hGt
        simp [LevyInput.capScope, hT, hGt]
      have hCap : inp.capMonths = whole + if inp.partialMonth then 1 else 0 := by
        simp only [LevyInput.capMonths, hScope, ite_true, hMonths]
      refine ⟨hScope, hCap, by rw [LevyInput.effectiveMaximum, hCap], ?_⟩
      simp only [LevyInput.levy, hT, ite_true, LevyInput.premiums]
      rfl

/--
  The levy is never more than the charges on the premiums, and never more than the maximum: one maximum for a
  scheduled contract, whatever extra premiums are paid, and one for each premium if there is no schedule.
-/
theorem levy_never_exceeds_the_charges_or_the_maximum
    (inp : LevyInput) (r : LevyReceipt) (h : evalLevy inp = .ok r) :
    r.levyCents ≤ ((inp.payments ++ inp.extraPayments.getD []).map fun p => nearestCent (p * r.ratePpm) 1000000).sum ∧
      r.levyCents ≤ (if inp.scheduled then 1 else r.paymentCount) * r.effectiveMaximum := by
  obtain ⟨-, rfl⟩ := (evalLevy_ok_iff inp r).mp h
  simp only [LevyInput.receipt, LevyInput.levy]
  cases inp.scheduled with
  | true =>
    simp only [ite_true, Nat.one_mul]
    exact ⟨Nat.min_le_left _ _, Nat.min_le_right _ _⟩
  | false =>
    simp only [Bool.false_eq_true, ite_false]
    exact ⟨sum_map_le (fun p => Nat.min_le_left _ _) _, sum_map_min_le _ _ _⟩

/-! ## Insurance levy: comparisons -/

private theorem levy_mono (i j : LevyInput) (hS : i.scheduled = j.scheduled)
    (hSum : (i.premiums.map i.charge).sum ≤ (j.premiums.map j.charge).sum)
    (hEach : (i.premiums.map fun p => min (i.charge p) i.effectiveMaximum).sum ≤
      (j.premiums.map fun p => min (j.charge p) j.effectiveMaximum).sum)
    (hMax : i.effectiveMaximum ≤ j.effectiveMaximum) : i.levy ≤ j.levy := by
  unfold LevyInput.levy
  rw [hS]
  cases j.scheduled with
  | true =>
    simp only [ite_true]
    exact Nat.le_min.mpr ⟨Nat.le_trans (Nat.min_le_left _ _) hSum, Nat.le_trans (Nat.min_le_right _ _) hMax⟩
  | false => simpa using hEach

/-- A larger premium in `payments` never lowers the levy, everything else being equal. -/
theorem larger_premium_never_lowers_the_levy
    (inp : LevyInput) (before after : List Cents) (p q : Cents) (hpq : p ≤ q) (r₁ r₂ : LevyReceipt)
    (h₁ : evalLevy { inp with payments := before ++ p :: after } = .ok r₁)
    (h₂ : evalLevy { inp with payments := before ++ q :: after } = .ok r₂) :
    r₁.levyCents ≤ r₂.levyCents := by
  obtain ⟨-, rfl⟩ := (evalLevy_ok_iff _ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (evalLevy_ok_iff _ r₂).mp h₂
  have hMax : ({ inp with payments := before ++ p :: after } : LevyInput).effectiveMaximum =
      ({ inp with payments := before ++ q :: after } : LevyInput).effectiveMaximum := rfl
  have hCharge : ({ inp with payments := before ++ p :: after } : LevyInput).charge =
      ({ inp with payments := before ++ q :: after } : LevyInput).charge := rfl
  have hOne : ({ inp with payments := before ++ q :: after } : LevyInput).charge p ≤
      ({ inp with payments := before ++ q :: after } : LevyInput).charge q :=
    nearestCent_mono _ (Nat.mul_le_mul_right _ hpq)
  simp only [LevyInput.receipt]
  refine levy_mono _ _ rfl ?_ ?_ (Nat.le_of_eq hMax)
  · rw [hCharge]
    simp only [LevyInput.premiums, List.map_append, List.map_cons, List.sum_append, List.sum_cons]
    exact Nat.add_le_add_right (Nat.add_le_add_left (Nat.add_le_add_right hOne _) _) _
  · rw [hCharge, hMax]
    simp only [LevyInput.premiums, List.map_append, List.map_cons, List.sum_append, List.sum_cons]
    refine Nat.add_le_add_right (Nat.add_le_add_left (Nat.add_le_add_right ?_ _) _) _
    exact Nat.le_min.mpr ⟨Nat.le_trans (Nat.min_le_left _ _) hOne, Nat.min_le_right _ _⟩

/-- A longer interval between scheduled premiums never lowers the maximum or the levy, everything else being equal. -/
theorem longer_interval_never_lowers_the_maximum_or_the_levy
    (inp : LevyInput) (w₁ w₂ : Nat) (p₁ p₂ : Bool) (hLonger : w₁ + p₁.toNat ≤ w₂ + p₂.toNat) (r₁ r₂ : LevyReceipt)
    (h₁ : evalLevy { inp with intervalMonths := some w₁, partialMonth := p₁ } = .ok r₁)
    (h₂ : evalLevy { inp with intervalMonths := some w₂, partialMonth := p₂ } = .ok r₂) :
    r₁.effectiveMaximum ≤ r₂.effectiveMaximum ∧ r₁.levyCents ≤ r₂.levyCents := by
  obtain ⟨-, rfl⟩ := (evalLevy_ok_iff _ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (evalLevy_ok_iff _ r₂).mp h₂
  have hMonths : ({ inp with intervalMonths := some w₁, partialMonth := p₁ } : LevyInput).capMonths ≤
      ({ inp with intervalMonths := some w₂, partialMonth := p₂ } : LevyInput).capMonths := by
    simp only [LevyInput.capMonths, LevyInput.capScope, LevyInput.monthsRoundedUp, Option.getD_some]
    cases inp.scheduled with
    | false => simp
    | true =>
      by_cases c1 : 12 < w₁ + p₁.toNat <;> by_cases c2 : 12 < w₂ + p₂.toNat <;> simp [c1, c2] <;> omega
  have hMax : ({ inp with intervalMonths := some w₁, partialMonth := p₁ } : LevyInput).effectiveMaximum ≤
      ({ inp with intervalMonths := some w₂, partialMonth := p₂ } : LevyInput).effectiveMaximum :=
    nearestCent_mono _ (Nat.mul_le_mul_left _ hMonths)
  simp only [LevyInput.receipt]
  refine ⟨hMax, levy_mono _ _ rfl (Nat.le_refl _) ?_ hMax⟩
  exact sum_map_le (fun p => by
    have hC : ({ inp with intervalMonths := some w₁, partialMonth := p₁ } : LevyInput).charge p =
        ({ inp with intervalMonths := some w₂, partialMonth := p₂ } : LevyInput).charge p := rfl
    rw [hC]
    exact Nat.le_min.mpr ⟨Nat.min_le_left _ _, Nat.le_trans (Nat.min_le_right _ _) hMax⟩) _

private theorem phaseFor_mono (d₁ d₂ : YMD) (h : d₁.toKey ≤ d₂.toKey) (p₁ : LevyPhase) (h₁ : phaseFor d₁ = some p₁) :
    ∃ p₂, phaseFor d₂ = some p₂ ∧ p₁.ratePpm ≤ p₂.ratePpm ∧ p₁.generalMaximum ≤ p₂.generalMaximum ∧
      p₁.longTermMaximum ≤ p₂.longTermMaximum := by
  have k1 : phase1.start.toKey = 20180101 := rfl
  have k2 : phase2.start.toKey = 20190401 := rfl
  have k3 : phase3.start.toKey = 20200401 := rfl
  have k4 : phase4.start.toKey = 20210401 := rfl
  unfold phaseFor at h₁ ⊢
  rw [k1, k2, k3, k4] at h₁ ⊢
  repeat' split at h₁
  all_goals cases h₁
  all_goals repeat' split
  all_goals first
    | omega
    | exact ⟨_, rfl, by decide⟩

/-- The rate and both maxima rose in every period, so a later policy year never pays less on the same premiums. -/
theorem later_policy_year_never_lowers_the_levy
    (inp : LevyInput) (d₁ d₂ : YMD) (hLater : d₁.toKey ≤ d₂.toKey) (r₁ r₂ : LevyReceipt)
    (h₁ : evalLevy { inp with policyYearStart := d₁ } = .ok r₁)
    (h₂ : evalLevy { inp with policyYearStart := d₂ } = .ok r₂) :
    r₁.levyCents ≤ r₂.levyCents := by
  have hZero := levy_is_payable_exactly_under_section_4 _ r₁ h₁
  obtain ⟨-, rfl⟩ := (evalLevy_ok_iff _ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (evalLevy_ok_iff _ r₂).mp h₂
  by_cases hEx : ({ inp with policyYearStart := d₁ } : LevyInput).exclusions = []
  · have hPay := (exclusions_nil _).mp hEx
    have hEx₂ : ({ inp with policyYearStart := d₂ } : LevyInput).exclusions = [] :=
      (exclusions_nil _).mpr ⟨Nat.le_trans hPay.1 hLater, hPay.2⟩
    have hP₁ : ({ inp with policyYearStart := d₁ } : LevyInput).phase = phaseFor d₁ := by
      simp [LevyInput.phase, hEx]
    have hP₂ : ({ inp with policyYearStart := d₂ } : LevyInput).phase = phaseFor d₂ := by
      simp [LevyInput.phase, hEx₂]
    cases hF : phaseFor d₁ with
    | none =>
      have hN := (phaseFor_isNone d₁).mp (by simp [hF])
      exact absurd hPay.1 (Nat.not_le.mpr hN)
    | some p₁ =>
      obtain ⟨p₂, hF₂, hRate, hGen, hLong⟩ := phaseFor_mono d₁ d₂ hLater p₁ hF
      have hCharge : ∀ p, ({ inp with policyYearStart := d₁ } : LevyInput).charge p ≤
          ({ inp with policyYearStart := d₂ } : LevyInput).charge p := by
        intro p
        refine nearestCent_mono _ (Nat.mul_le_mul_left _ ?_)
        simpa only [LevyInput.ratePpm, hP₁, hP₂, hF, hF₂] using hRate
      have hMax : ({ inp with policyYearStart := d₁ } : LevyInput).effectiveMaximum ≤
          ({ inp with policyYearStart := d₂ } : LevyInput).effectiveMaximum := by
        refine nearestCent_mono _ (Nat.mul_le_mul_right _ ?_)
        simp only [LevyInput.relevantMaximum, hP₁, hP₂, hF, hF₂]
        by_cases hB : inp.business = .longTerm
        · simpa [hB] using hLong
        · simpa [hB] using hGen
      simp only [LevyInput.receipt]
      refine levy_mono _ _ rfl (sum_map_le hCharge _) ?_ hMax
      exact sum_map_le (fun p => Nat.le_min.mpr
        ⟨Nat.le_trans (Nat.min_le_left _ _) (hCharge p), Nat.le_trans (Nat.min_le_right _ _) hMax⟩) _
  · rw [(hZero.2 hEx).2.2]
    exact Nat.zero_le _

/-- s. 2: business that is both class I and class 2 is treated in every way as class 2 general business. -/
theorem class_I_and_2_business_is_treated_as_class_2 (inp : LevyInput) :
    evalLevy { inp with business := .classIAnd2, generalClass := none } =
      evalLevy { inp with business := .general, generalClass := some 2 } := by
  have hClass₁ : ({ inp with business := .classIAnd2, generalClass := none } : LevyInput).classError = none := rfl
  have hClass₂ : ({ inp with business := .general, generalClass := some 2 } : LevyInput).classError = none := rfl
  have hError : ({ inp with business := .classIAnd2, generalClass := none } : LevyInput).firstError =
      ({ inp with business := .general, generalClass := some 2 } : LevyInput).firstError := by
    unfold LevyInput.firstError
    rw [hClass₁, hClass₂]
    rfl
  have hReceipt : ({ inp with business := .classIAnd2, generalClass := none } : LevyInput).receipt =
      ({ inp with business := .general, generalClass := some 2 } : LevyInput).receipt := rfl
  unfold evalLevy
  rw [hError, hReceipt]

/-- Cap. 41I s. 4(4): the ceiling is the greater of HK$10,000 and 20 times the levies not remitted. -/
theorem nonremittance_ceiling_is_the_greater_of_10000_and_20_times
    (inp : LevyInput) (r : LevyReceipt) (h : evalLevy inp = .ok r) (unremitted : Cents)
    (hAmount : inp.unremittedLevy = some unremitted) :
    r.nonremittanceCeiling = some (max (hkd 10000) (20 * unremitted)) := by
  obtain ⟨-, rfl⟩ := (evalLevy_ok_iff inp r).mp h
  simp [LevyInput.receipt, hAmount, nonremittanceBase, nonremittanceMultiple, Nat.mul_comm]

/-! ## Insurance levy: official examples -/

private def leafletLevy (business : Business) (generalClass : Option Nat) (interval : Nat) (payments : List Cents)
    (start : Nat × Nat × Nat) : Option Cents :=
  (evalLevy
    { policyYearStart := { year := start.1, month := start.2.1, day := start.2.2 }
      business := business, generalClass := generalClass, scheduled := true, intervalMonths := some interval
      payments := payments }).toOption.map (·.levyCents)

/--
  The 16 amounts in the four worked examples of the Insurance Authority's leaflet: monthly general premiums of
  HK$1,000; yearly life premiums of HK$150,000; a general premium of HK$6 million every nine months; and a life
  premium of HK$300,000 every 18 months. Each printed date is entered as the start of the policy year. In the fourth
  example that is an assumption: if the policy began on 1 January 2018, the payment on 1 July 2019 would fall in the
  policy year from 1 January 2019, at the earlier rate.
-/
theorem insurance_authority_leaflet_amounts :
    [(2018, 4, 1), (2019, 4, 1), (2020, 4, 1), (2021, 4, 1)].map
        (leafletLevy .general (some 9) 1 (List.replicate 12 (hkd 1000))) = [some 480, some 720, some 1020, some 1200] ∧
      [(2018, 4, 1), (2019, 4, 1), (2020, 4, 1), (2021, 4, 1)].map (leafletLevy .longTerm none 12 [hkd 150000]) =
        [some (hkd 40), some (hkd 60), some (hkd 85), some (hkd 100)] ∧
      [(2019, 1, 1), (2019, 10, 1), (2020, 7, 1), (2021, 4, 1)].map
        (leafletLevy .general (some 9) 9 [hkd 6000000]) =
          [some (hkd 2000), some (hkd 3000), some (hkd 4250), some (hkd 5000)] ∧
      [(2018, 1, 1), (2019, 7, 1), (2021, 1, 1), (2022, 7, 1)].map (leafletLevy .longTerm none 18 [hkd 300000]) =
        [some (hkd 60), some (hkd 90), some 12750, some (hkd 150)] := by
  decide +kernel

/-! ## Calendar days -/

/-- Year of the 400-year era and day of a year that starts in March, as `fromDayNum` finds them. -/
private theorem era_year_bounds (doe yoe : Nat) (h : doe < 146097)
    (hy : (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 = yoe) :
    yoe ≤ 399 ∧ 365 * yoe + yoe / 4 - yoe / 100 ≤ doe ∧ doe - (365 * yoe + yoe / 4 - yoe / 100) ≤ 365 ∧
      (doe - (365 * yoe + yoe / 4 - yoe / 100) = 365 → yoe % 4 = 3 ∧ (yoe % 100 ≠ 99 ∨ yoe = 399)) := by
  by_cases hLast : doe = 146096
  · subst hLast
    subst hy
    decide
  · have hf : doe / 146096 = 0 := by omega
    rw [hf] at hy
    obtain ⟨q, hq⟩ : ∃ q, doe / 1460 = q := ⟨_, rfl⟩
    obtain ⟨c, hc⟩ : ∃ c, doe / 36524 = c := ⟨_, rfl⟩
    rw [hq, hc] at hy
    have hk : yoe + 1 = 4 * q ∨ yoe = 4 * q ∨ yoe = 4 * q + 1 ∨ yoe = 4 * q + 2 ∨ yoe = 4 * q + 3 := by omega
    have hC : yoe / 100 = c := by omega
    have hQ : yoe / 4 = q ∨ yoe / 4 + 1 = q := by omega
    rw [hC]
    rcases hk with hk | hk | hk | hk | hk <;>
      exact ⟨by omega, by omega, by omega, fun h365 => ⟨by omega, by omega⟩⟩

/-- A date from its era, year of the era, and day of a year that starts in March. -/
private def ofMarchYear (era yoe doy : Nat) : YMD :=
  let mp := (5 * doy + 2) / 153
  { year := if mp < 10 then yoe + era * 400 else yoe + era * 400 + 1
    month := if mp < 10 then mp + 3 else mp - 9
    day := doy - (153 * mp + 2) / 5 + 1 }

private theorem fromDayNum_eq_ofMarchYear (z : Nat) :
    ∃ era yoe doy, yoe ≤ 399 ∧ doy ≤ 365 ∧ (doy = 365 → yoe % 4 = 3 ∧ (yoe % 100 ≠ 99 ∨ yoe = 399)) ∧
      z = era * 146097 + (yoe * 365 + yoe / 4 - yoe / 100 + doy) ∧ fromDayNum z = ofMarchYear era yoe doy := by
  obtain ⟨era, hEra⟩ : ∃ era, z / 146097 = era := ⟨_, rfl⟩
  obtain ⟨doe, hDoe⟩ : ∃ doe, z - era * 146097 = doe := ⟨_, rfl⟩
  obtain ⟨yoe, hYoe⟩ : ∃ yoe, (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 = yoe := ⟨_, rfl⟩
  obtain ⟨h1, h2, h3, h4⟩ := era_year_bounds doe yoe (by omega) hYoe
  obtain ⟨doy, hDoy⟩ : ∃ doy, doe - (365 * yoe + yoe / 4 - yoe / 100) = doy := ⟨_, rfl⟩
  rw [hDoy] at h3 h4
  refine ⟨era, yoe, doy, h1, h3, h4, ?_, ?_⟩
  · clear h1 h3 h4 hYoe
    omega
  · have hMp : (5 * doy + 2) / 153 ≤ 11 := by
      clear h1 h2 h4 hYoe hDoy hDoe hEra
      omega
    unfold fromDayNum ofMarchYear
    simp only [hEra, hDoe, hYoe, hDoy]
    generalize (5 * doy + 2) / 153 = mp at hMp
    by_cases h : mp < 10
    · simp only [h, ite_true, show ¬mp + 3 ≤ 2 by omega, ite_false]
    · simp only [h, ite_false, show mp - 9 ≤ 2 by omega, ite_true]

private theorem toDayNum_ofMarchYear (era yoe doy : Nat) (hYoe : yoe ≤ 399) (hDoy : doy ≤ 365) :
    toDayNum (ofMarchYear era yoe doy) = era * 146097 + (yoe * 365 + yoe / 4 - yoe / 100 + doy) := by
  have hMp : (5 * doy + 2) / 153 ≤ 11 := by omega
  have hDay : (153 * ((5 * doy + 2) / 153) + 2) / 5 ≤ doy := by omega
  have hEra : (yoe + era * 400) / 400 = era := by
    clear hDay hMp
    omega
  unfold ofMarchYear toDayNum
  dsimp only
  generalize (5 * doy + 2) / 153 = mp at hMp hDay
  by_cases h : mp < 10
  · simp only [h, ite_true, show ¬mp + 3 ≤ 2 by omega, ite_false, show mp + 3 > 2 by omega, hEra,
      Nat.add_sub_cancel]
    generalize (153 * mp + 2) / 5 = s at hDay
    omega
  · simp only [h, ite_false, show mp - 9 ≤ 2 by omega, ite_true, show ¬mp - 9 > 2 by omega, hEra,
      Nat.add_sub_cancel, show mp - 9 + 9 = mp by omega]
    generalize (153 * mp + 2) / 5 = s at hDay
    omega

private theorem ofMarchYear_valid (era yoe doy : Nat) (hDoy : doy ≤ 365)
    (hLeap : doy = 365 → yoe % 4 = 3 ∧ (yoe % 100 ≠ 99 ∨ yoe = 399)) : ValidYMD (ofMarchYear era yoe doy) := by
  have hMp : (5 * doy + 2) / 153 ≤ 11 := by omega
  obtain ⟨mp, hEq⟩ : ∃ mp, (5 * doy + 2) / 153 = mp := ⟨_, rfl⟩
  unfold ofMarchYear ValidYMD
  simp only [hEq]
  rw [hEq] at hMp
  have hc : mp = 0 ∨ mp = 1 ∨ mp = 2 ∨ mp = 3 ∨ mp = 4 ∨ mp = 5 ∨ mp = 6 ∨ mp = 7 ∨ mp = 8 ∨ mp = 9 ∨ mp = 10 ∨
      mp = 11 := by omega
  rcases hc with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  case inr.inr.inr.inr.inr.inr.inr.inr.inr.inr.inr =>
    have hFeb : daysInMonth (yoe + era * 400 + 1) 2 = if isLeapYear (yoe + era * 400 + 1) then 29 else 28 := rfl
    simp only [show ¬(11 < 10) by omega, ite_false, show 11 - 9 = 2 by omega, hFeb]
    refine ⟨by omega, by omega, by omega, ?_⟩
    by_cases h365 : doy = 365
    · have hl : isLeapYear (yoe + era * 400 + 1) = true := by
        have := hLeap h365
        simp only [isLeapYear, Bool.or_eq_true, Bool.and_eq_true, beq_iff_eq, bne_iff_ne, ne_eq]
        clear hLeap hFeb hEq h365
        omega
      rw [hl]
      simp only [ite_true]
      omega
    · split <;> omega
  all_goals
    simp [daysInMonth]
    omega

/--
  Adding `n` days with `addDays` gives a valid month and day whose day number is exactly `n` higher, across month ends
  and leap years. Start from a real date from year 1 on: `addDays` moves an impossible one, such as 29 February 2025,
  to a real date without saying so. The CLI only passes on dates that `parsed_dates_are_real` covers.
-/
theorem adding_days_gives_the_real_date_that_many_days_later (d : YMD) (n : Nat) :
    ValidYMD (addDays d n) ∧ toDayNum (addDays d n) = toDayNum d + n := by
  unfold addDays
  obtain ⟨era, yoe, doy, hYoe, hDoy, hLeap, hZ, hForm⟩ := fromDayNum_eq_ofMarchYear (toDayNum d + n)
  rw [hForm]
  exact ⟨ofMarchYear_valid era yoe doy hDoy hLeap, by rw [toDayNum_ofMarchYear era yoe doy hYoe hDoy, ← hZ]⟩

/-- Adding days to a real date from year 1 on never leads back to year 0. -/
private theorem addDays_year_pos (d : YMD) (n : Nat) (hYear : 0 < d.year) (hValid : ValidYMD d) :
    0 < (addDays d n).year := by
  have hFrom : 306 ≤ toDayNum d := by
    obtain ⟨h1, h2, h3, -⟩ := hValid
    unfold toDayNum
    dsimp only
    by_cases h : d.month ≤ 2
    · simp only [h, ite_true, show ¬d.month > 2 by omega, ite_false]
      have hMp : 306 ≤ (153 * (d.month + 9) + 2) / 5 := by omega
      generalize (153 * (d.month + 9) + 2) / 5 = s at hMp
      omega
    · simp only [h, ite_false, show d.month > 2 by omega, ite_true]
      generalize (153 * (d.month - 3) + 2) / 5 = s
      omega
  unfold addDays
  obtain ⟨era, yoe, doy, -, -, -, hZ, hForm⟩ := fromDayNum_eq_ofMarchYear (toDayNum d + n)
  rw [hForm]
  unfold ofMarchYear
  dsimp only
  split
  · have hYears : yoe ≠ 0 ∨ era ≠ 0 := by
      apply Decidable.byContradiction
      intro hNot
      have hy : yoe = 0 := by omega
      have he : era = 0 := by omega
      subst hy
      subst he
      omega
    omega
  · omega

/-! ## Card loss: parameters -/

/-- s. 1.5: this edition of the Code took effect on 7 December 2023. -/
def codeEffectiveFrom : YMD := { year := 2023, month := 12, day := 7 }

/-- s. 1.5: provisions that need system changes had 12 months. -/
def codeTransitionEnds : YMD := { year := 2024, month := 12, day := 7 }

/-- s. 39.3: the issuer's limit must not exceed HK$500. -/
def cardLimitCeiling : Cents := hkd 500

/-- s. 37.1: days from the statement date to report an unauthorized transaction. -/
def statementDays : Nat := 60

/-- s. 37.2: days from receiving the report to finish the investigation. -/
def investigationDays : Nat := 90

/-! ## Card loss: inputs -/

inductive CardType where
  | credit
  | debit
  | eps
  | atm
  deriving Repr, DecidableEq

def CardType.toSlug : CardType → String
  | .credit => "credit"
  | .debit => "debit"
  | .eps => "eps"
  | .atm => "atm"

def CardType.all : List CardType := [.credit, .debit, .eps, .atm]

inductive LossEvent where
  | unauthorizedTransaction
  | cashAdvance
  /-- Direct loss from a fault in a terminal or another system. -/
  | systemFault
  deriving Repr, DecidableEq

def LossEvent.toSlug : LossEvent → String
  | .unauthorizedTransaction => "unauthorized_transaction"
  | .cashAdvance => "cash_advance"
  | .systemFault => "system_fault"

def LossEvent.all : List LossEvent := [.unauthorizedTransaction, .cashAdvance, .systemFault]

/-- The inputs of the `card` mode. -/
structure CardInput where
  lossDate : YMD
  privateIndividual : Bool
  cardType : CardType
  event : LossEvent
  lossCents : Cents
  fraudulent : Bool
  grossNegligence : Bool
  /--
  Reported as soon as reasonably practicable after the loss, theft or compromise was found (s. 38.1). It does not say
  that a loss arose while the issuer's reporting channels were down (s. 38.3).
  -/
  promptNotice : Bool
  /-- Misuse before the card arrived. -/
  neverReceived : Bool := false
  /-- Use after the issuer had adequate notice. -/
  afterAdequateNotice : Bool := false
  counterfeit : Bool := false
  /-- For a system fault: whether it was obvious or a warning was displayed. -/
  faultObviousOrWarned : Option Bool := none
  issuerLimit : Option Cents := none
  statementDate : Option YMD := none
  noticeReceivedDate : Option YMD := none
  deriving Repr, DecidableEq

/-! ## Card loss: evaluator -/

inductive Outcome where
  | fullLoss
  | undetermined
  | issuerBearsLoss
  | capNotApplicable
  | capped
  deriving Repr, DecidableEq

def Outcome.toSlug : Outcome → String
  | .fullLoss => "full_loss"
  | .undetermined => "undetermined"
  | .issuerBearsLoss => "issuer_bears_loss"
  | .capNotApplicable => "cap_not_applicable"
  | .capped => "capped"

/-- The reason for the outcome. -/
inductive Ground where
  | fraud
  /-- s. 39.1 puts the loss on the issuer, but s. 39.4 may put it on a grossly negligent cardholder. -/
  | issuerCaseWithGrossNegligence
  /-- Gross negligence, or a lost or stolen card reported late. -/
  | conduct
  | visibleFault
  | lateStatementReport
  | issuerCase
  | cashAdvance
  | cardLimit
  deriving Repr, DecidableEq

def Ground.outcome : Ground → Outcome
  | .fraud => .fullLoss
  | .issuerCaseWithGrossNegligence | .conduct | .visibleFault | .lateStatementReport => .undetermined
  | .issuerCase => .issuerBearsLoss
  | .cashAdvance => .capNotApplicable
  | .cardLimit => .capped

/-- The sections of the Code cited in the receipt. -/
def Ground.sections : Ground → String
  | .fraud | .conduct => "39.4"
  | .issuerCaseWithGrossNegligence => "39.1 and 39.4"
  | .visibleFault => "39.1(c)"
  | .lateStatementReport => "37.1"
  | .issuerCase => "39.1"
  | .cashAdvance | .cardLimit => "39.3"

/-- s. 39.1(a), (c) and (d): the issuer bears the loss, and late notice makes no difference. -/
def CardInput.isIssuerCase (inp : CardInput) : Bool :=
  inp.neverReceived || inp.counterfeit ||
    (decide (inp.event = .systemFault) && !inp.faultObviousOrWarned.getD false)

/--
  Notice was not given as soon as reasonably practicable (ss. 38.1 and 39.3). s. 39.4 names lost or stolen cards; the
  tool treats compromised card details in the same way. This says nothing about a system fault.
-/
def CardInput.isLateNotice (inp : CardInput) : Bool :=
  !inp.promptNotice && decide (inp.event ≠ .systemFault)

/-- s. 37.1: whether the report came within 60 days of the statement, if both dates are known. -/
def CardInput.withinStatementWindow (inp : CardInput) : Option Bool :=
  match inp.statementDate, inp.noticeReceivedDate with
  | some statement, some notice => some (decide (toDayNum notice ≤ toDayNum statement + statementDays))
  | _, _ => none

/-- s. 39.1(c): the fault was obvious, or a message or notice on display gave warning of it. -/
def CardInput.isVisibleFault (inp : CardInput) : Bool :=
  decide (inp.event = .systemFault) && inp.faultObviousOrWarned.getD false

/-- The order in which the Python tool applies the rules. -/
def allocate (fraud grossNegligence lateNotice issuerCase visibleFault lateReport afterNotice cashAdvance : Bool) :
    Ground :=
  if fraud then .fraud
  else if issuerCase && grossNegligence then .issuerCaseWithGrossNegligence
  else if !issuerCase && (grossNegligence || lateNotice) then .conduct
  else if visibleFault then .visibleFault
  else if lateReport then .lateStatementReport
  else if issuerCase || afterNotice then .issuerCase
  else if cashAdvance then .cashAdvance
  else .cardLimit

def CardInput.ground (inp : CardInput) : Ground :=
  allocate inp.fraudulent inp.grossNegligence inp.isLateNotice inp.isIssuerCase inp.isVisibleFault
    (decide (inp.withinStatementWindow = some false)) inp.afterAdequateNotice (decide (inp.event = .cashAdvance))

/-- s. 39.3: the smallest of the loss, the issuer's own limit and HK$500. -/
def CardInput.cardLimit (inp : CardInput) : Cents :=
  min inp.lossCents (min (inp.issuerLimit.getD cardLimitCeiling) cardLimitCeiling)

/-- The calculated fields of a card receipt. -/
structure CardReceipt where
  ground : Ground
  /-- What the cardholder bears, where the Code settles it. -/
  holderLiability : Option Cents
  /-- The most the cardholder can bear, where that is all the Code gives. -/
  maxLiability : Option Cents
  reportBy : Option YMD
  investigationTarget : Option YMD
  withinStatementWindow : Option Bool
  inTransition : Bool
  deriving Repr, DecidableEq

def CardInput.receipt (inp : CardInput) : CardReceipt :=
  { ground := inp.ground
    holderLiability :=
      match inp.ground.outcome with
      | .fullLoss => some inp.lossCents
      | .issuerBearsLoss => some 0
      | _ => none
    maxLiability :=
      match inp.ground.outcome with
      | .undetermined => some inp.lossCents
      | .capped => some inp.cardLimit
      | _ => none
    reportBy := inp.statementDate.map (addDays · statementDays)
    investigationTarget := inp.noticeReceivedDate.map (addDays · investigationDays)
    withinStatementWindow := inp.withinStatementWindow
    inTransition := decide (inp.lossDate.toKey < codeTransitionEnds.toKey) }

private def notBeforeLoss (field : String) (loss : YMD) (day : Option YMD) : Option String :=
  if day.any fun d => decide (toDayNum d < toDayNum loss) then
    some s!"{field} cannot precede the disputed transaction."
  else none

private def CardInput.editionError (inp : CardInput) : Option String :=
  if inp.lossDate.toKey < codeEffectiveFrom.toKey then
    some s!"This edition of the Code applies from {codeEffectiveFrom.toISO}."
  else none

private def CardInput.customerError (inp : CardInput) : Option String :=
  if inp.privateIndividual then none else some "Only private individual customers are supported."

private def CardInput.faultError (inp : CardInput) : Option String :=
  if inp.faultObviousOrWarned.isSome = decide (inp.event = .systemFault) then none
  else some "Supply fault_obvious_or_warned exactly for a direct system fault."

private def CardInput.misuseError (inp : CardInput) : Option String :=
  if inp.event = .systemFault ∧ (inp.neverReceived || inp.afterAdequateNotice || inp.counterfeit) = true then
    some ("never_received, after_adequate_notice and counterfeit describe card misuse, not a system_fault. " ++
      "Use event=unauthorized_transaction or cash_advance.")
  else none

private def CardInput.statementError (inp : CardInput) : Option String :=
  if inp.cardType ≠ .credit ∧ inp.statementDate.isSome = true then
    some "The s. 37.1 statement period is for credit cards only."
  else none

/-- Every check on the inputs after they have been read, in the Python tool's order. -/
def CardInput.firstError (inp : CardInput) : Option String :=
  firstFailure [
    inp.editionError,
    inp.customerError,
    if maxCents < inp.lossCents then some (outOfRange "loss_cents" 0 maxCents) else none,
    inp.faultError,
    inp.misuseError,
    if inp.issuerLimit.any fun l => decide (maxCents < l) then some (outOfRange "issuer_limit_cents" 0 maxCents)
      else none,
    inp.statementError,
    notBeforeLoss "statement_date" inp.lossDate inp.statementDate,
    notBeforeLoss "notice_received_date" inp.lossDate inp.noticeReceivedDate]

/-- The `card` mode: the first failed check, or the receipt. Called by the CLI. -/
def evalCard (inp : CardInput) : Except String CardReceipt :=
  match inp.firstError with
  | some message => .error message
  | none => .ok inp.receipt

/-! ## Card loss: reading an accepted evaluation -/

private theorem evalCard_ok_iff (inp : CardInput) (r : CardReceipt) :
    evalCard inp = .ok r ↔ inp.firstError = none ∧ inp.receipt = r := by
  unfold evalCard
  cases inp.firstError <;> simp

/-- For a system fault, the warning is known and no card misuse is reported. For anything else there is no fault. -/
private theorem accepted_fault (inp : CardInput) (h : inp.firstError = none) :
    (inp.event = .systemFault →
        (inp.faultObviousOrWarned = some true ∨ inp.faultObviousOrWarned = some false) ∧
          inp.neverReceived = false ∧ inp.afterAdequateNotice = false ∧ inp.counterfeit = false) ∧
      (inp.event ≠ .systemFault → inp.faultObviousOrWarned = none) := by
  have hGiven : inp.faultError = none := firstFailure_none h _ (by simp)
  have hMisuse : inp.misuseError = none := firstFailure_none h _ (by simp)
  unfold CardInput.faultError at hGiven
  unfold CardInput.misuseError at hMisuse
  constructor
  · intro hE
    simp only [hE, decide_true] at hGiven
    simp only [hE, true_and] at hMisuse
    refine ⟨?_, ?_⟩
    · cases hF : inp.faultObviousOrWarned with
      | none => simp [hF] at hGiven
      | some b => cases b <;> simp
    · cases h1 : inp.neverReceived <;> cases h2 : inp.afterAdequateNotice <;> cases h3 : inp.counterfeit <;>
        simp [h1, h2, h3] at hMisuse ⊢
  · intro hE
    simp only [hE, decide_false] at hGiven
    cases hF : inp.faultObviousOrWarned with
    | none => rfl
    | some b => simp [hF] at hGiven

/-- s. 37.1: reported more than 60 days after the statement date. -/
def CardInput.ReportedAfterStatementPeriod (inp : CardInput) : Prop :=
  ∃ statement notice, inp.statementDate = some statement ∧ inp.noticeReceivedDate = some notice ∧
    toDayNum statement + 60 < toDayNum notice

private theorem late_report_iff (inp : CardInput) :
    inp.withinStatementWindow = some false ↔ inp.ReportedAfterStatementPeriod := by
  unfold CardInput.withinStatementWindow CardInput.ReportedAfterStatementPeriod
  cases inp.statementDate <;> cases inp.noticeReceivedDate
  case some.some statement notice =>
    simp only [Option.some.injEq, decide_eq_false_iff_not, Nat.not_le]
    exact ⟨fun h => ⟨statement, notice, rfl, rfl, h⟩, fun ⟨_, _, h₁, h₂, h⟩ => by cases h₁; cases h₂; exact h⟩
  all_goals simp

private theorem issuer_case_iff (inp : CardInput) (h : inp.firstError = none) :
    inp.isIssuerCase = true ↔
      inp.neverReceived = true ∨ inp.counterfeit = true ∨ inp.faultObviousOrWarned = some false := by
  obtain ⟨hFault, hNoFault⟩ := accepted_fault inp h
  unfold CardInput.isIssuerCase
  by_cases hE : inp.event = .systemFault
  · obtain ⟨hB | hB, h1, -, h3⟩ := hFault hE <;> simp [hE, hB, h1, h3]
  · simp [hE, hNoFault hE]

private theorem visible_fault_iff (inp : CardInput) (h : inp.firstError = none) :
    inp.isVisibleFault = true ↔ inp.faultObviousOrWarned = some true := by
  obtain ⟨hFault, hNoFault⟩ := accepted_fault inp h
  unfold CardInput.isVisibleFault
  by_cases hE : inp.event = .systemFault
  · obtain ⟨hB | hB, -⟩ := hFault hE <;> simp [hE, hB]
  · simp [hE, hNoFault hE]

private theorem late_notice_iff (inp : CardInput) :
    inp.isLateNotice = true ↔ inp.promptNotice = false ∧ inp.event ≠ .systemFault := by
  unfold CardInput.isLateNotice
  cases inp.promptNotice <;> simp

/-! The next five statements are the truth table of `allocate`, one for each outcome. -/

private theorem allocate_full : ∀ f g l i v m a c : Bool,
    decide ((allocate f g l i v m a c).outcome = .fullLoss) = f := by decide

private theorem allocate_issuer : ∀ f g l i v m a c : Bool,
    decide ((allocate f g l i v m a c).outcome = .issuerBearsLoss) =
      (!f && !g && !v && !m && (i || (a && !l))) := by decide

private theorem allocate_capped : ∀ f g l i v m a c : Bool,
    decide ((allocate f g l i v m a c).outcome = .capped) =
      (!f && !g && !l && !i && !v && !m && !a && !c) := by decide

private theorem allocate_advance : ∀ f g l i v m a c : Bool,
    decide ((allocate f g l i v m a c).outcome = .capNotApplicable) =
      (!f && !g && !l && !i && !v && !m && !a && c) := by decide

private theorem allocate_open : ∀ f g l i v m a c : Bool,
    decide ((allocate f g l i v m a c).outcome = .undetermined) =
      (!f && (g || (!i && l) || v || m)) := by decide

/-! ## Card loss: scope -/

/--
  s. 1.5. An accepted loss is that of a private individual, from 7 December 2023, when this edition took effect. The
  receipt mentions the transition exactly for the first year.
-/
theorem only_private_losses_under_this_edition_are_accepted
    (inp : CardInput) (r : CardReceipt) (h : evalCard inp = .ok r) :
    inp.privateIndividual = true ∧ 20231207 ≤ inp.lossDate.toKey ∧
      (r.inTransition = true ↔ inp.lossDate.toKey < 20241207) := by
  obtain ⟨hOk, rfl⟩ := (evalCard_ok_iff inp r).mp h
  have hPrivate : inp.customerError = none := firstFailure_none hOk _ (by simp)
  have hDate : inp.editionError = none := firstFailure_none hOk _ (by simp)
  unfold CardInput.customerError at hPrivate
  unfold CardInput.editionError at hDate
  have hFrom : codeEffectiveFrom.toKey = 20231207 := rfl
  have hEnds : codeTransitionEnds.toKey = 20241207 := rfl
  rw [hFrom] at hDate
  refine ⟨?_, ?_, ?_⟩
  · cases hP : inp.privateIndividual <;> simp [hP] at hPrivate ⊢
  · by_cases hLt : inp.lossDate.toKey < 20231207
    · simp [hLt] at hDate
    · omega
  · simp only [CardInput.receipt, decide_eq_true_eq, hEnds]

/-! ## Card loss: who bears it -/

/-- The outcome of an accepted input, read from the truth table of `allocate`. -/
private theorem outcome_iff (inp : CardInput) (o : Outcome) :
    inp.receipt.ground.outcome = o ↔
      decide ((allocate inp.fraudulent inp.grossNegligence inp.isLateNotice inp.isIssuerCase inp.isVisibleFault
        (decide (inp.withinStatementWindow = some false)) inp.afterAdequateNotice
        (decide (inp.event = .cashAdvance))).outcome = o) = true := by
  rw [decide_eq_true_iff]
  rfl

/-- s. 39.4, first sentence. The cardholder bears the whole loss, as a settled figure, exactly in a case of fraud. -/
theorem cardholder_bears_the_whole_loss_exactly_for_fraud
    (inp : CardInput) (r : CardReceipt) (h : evalCard inp = .ok r) :
    (r.ground.outcome = .fullLoss ↔ inp.fraudulent = true) ∧
      (r.ground.outcome = .fullLoss → r.holderLiability = some inp.lossCents ∧ r.maxLiability = none) := by
  obtain ⟨-, rfl⟩ := (evalCard_ok_iff inp r).mp h
  refine ⟨by rw [outcome_iff, allocate_full], fun hO => ?_⟩
  simp only [CardInput.receipt] at hO ⊢
  simp [hO]

/--
  s. 39.1. The receipt puts the loss on the issuer, and nothing on the cardholder, exactly when the card had not
  arrived, was counterfeit, or a system fault gave no warning (a, c, d), or when the issuer already had adequate
  notice, given in time (b). Fraud or gross negligence (s. 39.4) or a report that the dates show to be after the
  statement period (s. 37.1) rules this out. Losses under s. 38.3 are outside the model.
-/
theorem issuer_bears_the_loss_exactly_in_the_section_39_1_cases
    (inp : CardInput) (r : CardReceipt) (h : evalCard inp = .ok r) :
    (r.ground.outcome = .issuerBearsLoss ↔
        (inp.neverReceived = true ∨ inp.counterfeit = true ∨ inp.faultObviousOrWarned = some false ∨
            (inp.afterAdequateNotice = true ∧ inp.promptNotice = true)) ∧
          inp.fraudulent = false ∧ inp.grossNegligence = false ∧ ¬inp.ReportedAfterStatementPeriod) ∧
      (r.ground.outcome = .issuerBearsLoss → r.holderLiability = some 0 ∧ r.maxLiability = none) := by
  obtain ⟨hOk, rfl⟩ := (evalCard_ok_iff inp r).mp h
  refine ⟨?_, fun hO => ?_⟩
  · obtain ⟨hFault, hNoFault⟩ := accepted_fault inp hOk
    have hIssuer := issuer_case_iff inp hOk
    have hVisible := visible_fault_iff inp hOk
    have hLate := late_notice_iff inp
    have hReport := late_report_iff inp
    rw [outcome_iff, allocate_issuer]
    grind
  · simp only [CardInput.receipt] at hO ⊢
    simp [hO]

/--
  s. 39.3. The limit applies exactly to an unauthorized transaction before the issuer had notice, where s. 39.1 does
  not apply, the cardholder was neither fraudulent nor grossly negligent, the loss of the card was reported in time,
  and the dates do not show that the transaction was reported late. Without both dates, that is not tested. The figure is the smallest of the loss, the issuer's own limit and HK$500, and it is a
  ceiling, not what the cardholder owes.
-/
theorem limit_applies_exactly_to_the_section_39_3_losses
    (inp : CardInput) (r : CardReceipt) (h : evalCard inp = .ok r) :
    (r.ground.outcome = .capped ↔
        inp.event = .unauthorizedTransaction ∧ inp.neverReceived = false ∧ inp.counterfeit = false ∧
          inp.afterAdequateNotice = false ∧ inp.fraudulent = false ∧ inp.grossNegligence = false ∧
          inp.promptNotice = true ∧ ¬inp.ReportedAfterStatementPeriod) ∧
      (r.ground.outcome = .capped →
        r.holderLiability = none ∧
          r.maxLiability = some (min inp.lossCents (min (inp.issuerLimit.getD (hkd 500)) (hkd 500)))) := by
  obtain ⟨hOk, rfl⟩ := (evalCard_ok_iff inp r).mp h
  refine ⟨?_, fun hO => ?_⟩
  · obtain ⟨hFault, hNoFault⟩ := accepted_fault inp hOk
    have hIssuer := issuer_case_iff inp hOk
    have hVisible := visible_fault_iff inp hOk
    have hLate := late_notice_iff inp
    have hReport := late_report_iff inp
    have hEvent : inp.event = .unauthorizedTransaction ∨ inp.event = .cashAdvance ∨ inp.event = .systemFault := by
      cases inp.event <;> simp
    rw [outcome_iff, allocate_capped]
    grind
  · simp only [CardInput.receipt] at hO ⊢
    simp [hO, CardInput.cardLimit, cardLimitCeiling]

/-- s. 39.3 leaves out cash advances. In the same circumstances as the limit, the receipt then gives no figure. -/
theorem no_figure_is_given_for_a_cash_advance_before_notice
    (inp : CardInput) (r : CardReceipt) (h : evalCard inp = .ok r) :
    (r.ground.outcome = .capNotApplicable ↔
        inp.event = .cashAdvance ∧ inp.neverReceived = false ∧ inp.counterfeit = false ∧
          inp.afterAdequateNotice = false ∧ inp.fraudulent = false ∧ inp.grossNegligence = false ∧
          inp.promptNotice = true ∧ ¬inp.ReportedAfterStatementPeriod) ∧
      (r.ground.outcome = .capNotApplicable → r.holderLiability = none ∧ r.maxLiability = none) := by
  obtain ⟨hOk, rfl⟩ := (evalCard_ok_iff inp r).mp h
  refine ⟨?_, fun hO => ?_⟩
  · obtain ⟨hFault, hNoFault⟩ := accepted_fault inp hOk
    have hIssuer := issuer_case_iff inp hOk
    have hVisible := visible_fault_iff inp hOk
    have hLate := late_notice_iff inp
    have hReport := late_report_iff inp
    rw [outcome_iff, allocate_advance]
    grind
  · simp only [CardInput.receipt] at hO ⊢
    simp [hO]

/--
  The receipt leaves the result open, up to the whole loss, exactly in these cases. There is no fraud, and there is
  gross negligence (s. 39.4), a visible or announced fault (s. 39.1(c)), a report after the statement period (s. 37.1),
  or late notice for a card that had arrived and was not counterfeit (s. 39.4). In each of them the Code does not settle
  who bears the loss. It can leave other cases open too, such as a cash advance before notice, which has its own label.
-/
theorem result_is_left_open_exactly_for_conduct_visible_faults_and_late_reports
    (inp : CardInput) (r : CardReceipt) (h : evalCard inp = .ok r) :
    (r.ground.outcome = .undetermined ↔
        inp.fraudulent = false ∧
          (inp.grossNegligence = true ∨ inp.faultObviousOrWarned = some true ∨ inp.ReportedAfterStatementPeriod ∨
            (inp.promptNotice = false ∧ inp.event ≠ .systemFault ∧ inp.neverReceived = false ∧
              inp.counterfeit = false))) ∧
      (r.ground.outcome = .undetermined → r.holderLiability = none ∧ r.maxLiability = some inp.lossCents) := by
  obtain ⟨hOk, rfl⟩ := (evalCard_ok_iff inp r).mp h
  refine ⟨?_, fun hO => ?_⟩
  · obtain ⟨hFault, hNoFault⟩ := accepted_fault inp hOk
    have hIssuer := issuer_case_iff inp hOk
    have hVisible := visible_fault_iff inp hOk
    have hLate := late_notice_iff inp
    have hReport := late_report_iff inp
    rw [outcome_iff, allocate_open]
    grind
  · simp only [CardInput.receipt] at hO ⊢
    simp [hO]

/-! ## Card loss: comparisons -/

/--
  A cautious upper bound on what the cardholder may have to bear: the figure on the receipt or, if there is none, the
  whole loss. The Code does not say that a cardholder with no figure bears it all. The comparisons below are about this
  bound, not about the amount finally borne.
-/
def CardReceipt.worstCase (r : CardReceipt) (loss : Cents) : Cents :=
  (r.holderLiability.or r.maxLiability).getD loss

private theorem cardLimit_le_loss (inp : CardInput) : inp.cardLimit ≤ inp.lossCents := Nat.min_le_left _ _

private theorem worstCase_eq (inp : CardInput) :
    inp.receipt.worstCase inp.lossCents =
      match inp.ground.outcome with
      | .issuerBearsLoss => 0
      | .capped => inp.cardLimit
      | _ => inp.lossCents := by
  simp only [CardReceipt.worstCase, CardInput.receipt]
  cases inp.ground.outcome <;> rfl

/-- How bad an outcome is for the cardholder. The limit lies between nothing and the whole loss. -/
private def Outcome.severity : Outcome → Nat
  | .issuerBearsLoss => 0
  | .capped => 1
  | _ => 2

private theorem worstCase_mono (i j : CardInput) (hLoss : i.lossCents = j.lossCents)
    (hLimit : i.issuerLimit = j.issuerLimit) (h : i.ground.outcome.severity ≤ j.ground.outcome.severity) :
    i.receipt.worstCase i.lossCents ≤ j.receipt.worstCase j.lossCents := by
  have hCap : i.cardLimit = j.cardLimit := by simp only [CardInput.cardLimit, hLoss, hLimit]
  have hLe := cardLimit_le_loss j
  rw [worstCase_eq, worstCase_eq, hCap, hLoss]
  cases hI : i.ground.outcome <;> cases hJ : j.ground.outcome <;> simp [hI, hJ, Outcome.severity] at h ⊢ <;> assumption

/-- No figure on a receipt is more than the loss, and a limited one is never more than HK$500. -/
theorem no_figure_exceeds_the_loss_and_a_limit_never_exceeds_500
    (inp : CardInput) (r : CardReceipt) (h : evalCard inp = .ok r) (figure : Cents)
    (hFigure : r.holderLiability = some figure ∨ r.maxLiability = some figure) :
    figure ≤ inp.lossCents ∧ (r.ground.outcome = .capped → figure ≤ hkd 500) := by
  obtain ⟨-, rfl⟩ := (evalCard_ok_iff inp r).mp h
  have hLe := cardLimit_le_loss inp
  have hCap : inp.cardLimit ≤ hkd 500 := Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_right _ _)
  simp only [CardInput.receipt] at hFigure ⊢
  cases hO : inp.ground.outcome <;> simp [hO] at hFigure ⊢ <;> subst hFigure
  case capped => exact ⟨hLe, hCap⟩
  all_goals simp

/--
  Fraud, gross negligence, late notice of the loss or a late report of the transaction never makes the outcome better,
  and neither does taking away an earlier notice to the issuer.
-/
private theorem allocate_mono : ∀ f₁ g₁ l₁ m₁ a₁ f₂ g₂ l₂ m₂ a₂ i v c : Bool,
    ((f₁ && !f₂) || (g₁ && !g₂) || (l₁ && !l₂) || (m₁ && !m₂) || (!a₁ && a₂) ||
      Nat.ble (allocate f₁ g₁ l₁ i v m₁ a₁ c).outcome.severity (allocate f₂ g₂ l₂ i v m₂ a₂ c).outcome.severity) =
        true := by
  decide +kernel

private theorem severity_mono (i j : CardInput) (hIssuer : i.isIssuerCase = j.isIssuerCase)
    (hVisible : i.isVisibleFault = j.isVisibleFault) (hEvent : i.event = j.event)
    (hFraud : i.fraudulent = true → j.fraudulent = true)
    (hGross : i.grossNegligence = true → j.grossNegligence = true)
    (hLate : i.isLateNotice = true → j.isLateNotice = true)
    (hReport : i.withinStatementWindow = some false → j.withinStatementWindow = some false)
    (hNotice : j.afterAdequateNotice = true → i.afterAdequateNotice = true) :
    i.ground.outcome.severity ≤ j.ground.outcome.severity := by
  have h := allocate_mono i.fraudulent i.grossNegligence i.isLateNotice
    (decide (i.withinStatementWindow = some false)) i.afterAdequateNotice j.fraudulent j.grossNegligence
    j.isLateNotice (decide (j.withinStatementWindow = some false)) j.afterAdequateNotice j.isIssuerCase
    j.isVisibleFault (decide (j.event = .cashAdvance))
  unfold CardInput.ground
  rw [hIssuer, hVisible, hEvent]
  apply Nat.le_of_ble_eq_true
  revert h
  generalize Nat.ble _ _ = result
  cases result with
  | true => simp
  | false =>
    intro h
    simp only [Bool.or_false, Bool.or_eq_true, Bool.and_eq_true, Bool.not_eq_true', decide_eq_true_eq,
      decide_eq_false_iff_not] at h
    grind

/--
  ss. 38.1 and 39.4. With fraud, gross negligence or late notice, everything else being equal, the upper bound does not
  fall.
-/
theorem worse_conduct_never_lowers_the_worst_case
    (inp : CardInput) (f₁ g₁ p₁ f₂ g₂ p₂ : Bool) (hFraud : f₁ = true → f₂ = true) (hGross : g₁ = true → g₂ = true)
    (hPrompt : p₂ = true → p₁ = true) (r₁ r₂ : CardReceipt)
    (h₁ : evalCard { inp with fraudulent := f₁, grossNegligence := g₁, promptNotice := p₁ } = .ok r₁)
    (h₂ : evalCard { inp with fraudulent := f₂, grossNegligence := g₂, promptNotice := p₂ } = .ok r₂) :
    r₁.worstCase inp.lossCents ≤ r₂.worstCase inp.lossCents := by
  obtain ⟨-, rfl⟩ := (evalCard_ok_iff _ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (evalCard_ok_iff _ r₂).mp h₂
  refine worstCase_mono _ _ rfl rfl (severity_mono _ _ rfl rfl rfl hFraud hGross ?_ id id)
  simp only [CardInput.isLateNotice]
  cases p₁ <;> cases p₂ <;> simp_all

/-- s. 37.1. Reporting a transaction later never lowers the upper bound. -/
theorem later_report_never_lowers_the_worst_case
    (inp : CardInput) (n₁ n₂ : YMD) (hLater : toDayNum n₁ ≤ toDayNum n₂) (r₁ r₂ : CardReceipt)
    (h₁ : evalCard { inp with noticeReceivedDate := some n₁ } = .ok r₁)
    (h₂ : evalCard { inp with noticeReceivedDate := some n₂ } = .ok r₂) :
    r₁.worstCase inp.lossCents ≤ r₂.worstCase inp.lossCents := by
  obtain ⟨-, rfl⟩ := (evalCard_ok_iff _ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (evalCard_ok_iff _ r₂).mp h₂
  refine worstCase_mono _ _ rfl rfl (severity_mono _ _ rfl rfl rfl id id id ?_ id)
  rw [late_report_iff, late_report_iff]
  rintro ⟨statement, notice, hS, hN, hDays⟩
  cases hN
  exact ⟨statement, n₂, hS, rfl, Nat.lt_of_lt_of_le hDays hLater⟩

/-- s. 39.1(b). If the issuer already had adequate notice when the card was used, the upper bound is never higher. -/
theorem earlier_notice_never_raises_the_worst_case
    (inp : CardInput) (r₁ r₂ : CardReceipt)
    (h₁ : evalCard { inp with afterAdequateNotice := true } = .ok r₁)
    (h₂ : evalCard { inp with afterAdequateNotice := false } = .ok r₂) :
    r₁.worstCase inp.lossCents ≤ r₂.worstCase inp.lossCents := by
  obtain ⟨-, rfl⟩ := (evalCard_ok_iff _ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (evalCard_ok_iff _ r₂).mp h₂
  exact worstCase_mono _ _ rfl rfl (severity_mono _ _ rfl rfl rfl id id id id (fun _ => rfl))

/-! ## Card loss: dates -/

/-- `parseISO`, which reads every date in the CLI, only returns real dates from 1900 on. -/
theorem parsed_dates_are_real (text : String) (d : YMD) (h : parseISO text = some d) :
    ValidYMD d ∧ 1900 ≤ d.year := by
  unfold parseISO at h
  repeat' split at h
  all_goals first
    | cases h
    | skip
  dsimp only at h
  split at h
  · rename_i hBounds
    cases h
    simp only [ge_iff_le, Bool.and_eq_true, decide_eq_true_eq] at hBounds
    obtain ⟨⟨⟨⟨⟨h1, -⟩, h3⟩, h4⟩, h5⟩, h6⟩ := hBounds
    exact ⟨⟨h3, h4, h5, h6⟩, h1⟩
  · cases h

/--
  ss. 37.1 and 37.2. The deadline for reporting is the real date 60 days after the statement date, and the target for
  the investigation is the real date 90 days after the report. Neither date is shown if its starting date is unknown.
-/
theorem deadlines_are_60_and_90_days_later (inp : CardInput) (r : CardReceipt) (h : evalCard inp = .ok r) :
    (inp.statementDate = none → r.reportBy = none) ∧ (inp.noticeReceivedDate = none → r.investigationTarget = none) ∧
      (∀ statement, inp.statementDate = some statement →
        ∃ d, r.reportBy = some d ∧ ValidYMD d ∧ toDayNum d = toDayNum statement + 60) ∧
      (∀ notice, inp.noticeReceivedDate = some notice →
        ∃ d, r.investigationTarget = some d ∧ ValidYMD d ∧ toDayNum d = toDayNum notice + 90) := by
  obtain ⟨-, rfl⟩ := (evalCard_ok_iff inp r).mp h
  refine ⟨fun hN => by simp [CardInput.receipt, hN], fun hN => by simp [CardInput.receipt, hN],
    fun statement hS => ?_, fun notice hN => ?_⟩
  · obtain ⟨hValid, hDays⟩ := adding_days_gives_the_real_date_that_many_days_later statement statementDays
    exact ⟨addDays statement statementDays, by simp [CardInput.receipt, hS], hValid, hDays⟩
  · obtain ⟨hValid, hDays⟩ := adding_days_gives_the_real_date_that_many_days_later notice investigationDays
    exact ⟨addDays notice investigationDays, by simp [CardInput.receipt, hN], hValid, hDays⟩

/--
  s. 37.1. The receipt says whether the report was in time only for a credit card with both dates known. The answer
  always agrees with the deadline shown: in time up to and including that date, and late from the next day. The Python
  tool compares the dates as printed, and for real dates that is the same as counting days.
-/
theorem in_time_flag_agrees_with_the_deadline_shown
    (inp : CardInput) (r : CardReceipt) (h : evalCard inp = .ok r) :
    (r.withinStatementWindow.isSome = true ↔
        inp.statementDate.isSome = true ∧ inp.noticeReceivedDate.isSome = true) ∧
      (inp.statementDate.isSome = true → inp.cardType = .credit) ∧
      (∀ statement notice deadline, inp.statementDate = some statement → inp.noticeReceivedDate = some notice →
        r.reportBy = some deadline → ValidYMD statement → 0 < statement.year → ValidYMD notice → 0 < notice.year →
          (r.withinStatementWindow = some true ↔ notice.toKey ≤ deadline.toKey) ∧
            (r.withinStatementWindow = some false ↔ deadline.toKey < notice.toKey)) := by
  obtain ⟨hOk, rfl⟩ := (evalCard_ok_iff inp r).mp h
  refine ⟨?_, ?_, ?_⟩
  · simp only [CardInput.receipt, CardInput.withinStatementWindow]
    cases inp.statementDate <;> cases inp.noticeReceivedDate <;> simp
  · intro hS
    have hCredit : inp.statementError = none := firstFailure_none hOk _ (by simp)
    unfold CardInput.statementError at hCredit
    cases hC : inp.cardType <;> simp [hC, hS] at hCredit ⊢
  · intro statement notice deadline hS hN hD hValidS hYearS hValid hYear
    simp only [CardInput.receipt, hS, Option.map_some, Option.some.injEq] at hD
    subst hD
    obtain ⟨hReal, hDays⟩ := adding_days_gives_the_real_date_that_many_days_later statement statementDays
    have hYearD := addDays_year_pos statement statementDays hYearS hValidS
    have hOrder := date_keys_and_day_numbers_have_the_same_order (addDays statement statementDays) notice
      hYearD hYear hReal hValid
    simp only [CardInput.receipt, CardInput.withinStatementWindow, hS, hN, Option.some.injEq,
      decide_eq_true_eq, decide_eq_false_iff_not, Nat.not_le]
    rw [hOrder, ← hDays]
    refine ⟨?_, Iff.rfl⟩
    constructor
    · intro hLe
      exact Nat.le_of_not_lt fun hLt => absurd (hOrder.mp hLt) (Nat.not_lt.mpr hLe)
    · intro hLe
      exact Nat.le_of_not_lt fun hLt => absurd (hOrder.mpr hLt) (Nat.not_lt.mpr hLe)

/-! ## Card loss: example -/

private def stolenCard (reported : YMD) (counterfeit : Bool) : Option (Outcome × Option Cents × Option Cents) :=
  (evalCard
    { lossDate := { year := 2024, month := 1, day := 10 }, privateIndividual := true, cardType := .credit
      event := .unauthorizedTransaction, lossCents := hkd 20000, fraudulent := false, grossNegligence := false
      promptNotice := true, counterfeit := counterfeit
      statementDate := some { year := 2024, month := 1, day := 31 }
      noticeReceivedDate := some reported }).toOption.map fun r => (r.ground.outcome, r.holderLiability, r.maxLiability)

/--
  HK$20,000 is charged to a stolen credit card and appears on a statement dated 31 January 2024. Reported on
  31 March, day 60, the cardholder bears at most HK$500, or nothing if the card was counterfeit. Reported on
  1 April, the result is open, up to the whole loss.
-/
theorem card_loss_reported_on_day_60_and_61_example :
    [stolenCard { year := 2024, month := 3, day := 31 } false, stolenCard { year := 2024, month := 3, day := 31 } true,
        stolenCard { year := 2024, month := 4, day := 1 } false] =
      [some (.capped, none, some (hkd 500)), some (.issuerBearsLoss, some 0, none),
        some (.undetermined, none, some (hkd 20000))] := by
  decide +kernel

/-! ## CLI: reading arguments -/

/-- ASCII digits only: `String.toNat?` alone would also accept `1_000`. -/
private def parseNatStrict (label s : String) : Except String Nat :=
  match (if s.all Char.isDigit then s.toNat? else none) with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

private def parseNatCsv (label s : String) : Except String (List Nat) :=
  (s.splitOn ",").mapM (parseNatStrict label)

/-- `parseISO` ignores spaces around the date. The Python tool does not, so they are rejected here. -/
private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

private def parseFlag (label s : String) : Except String Bool :=
  if s == "1" then .ok true else if s == "0" then .ok false else .error s!"Use 0 or 1 for {label}: {s}"

private def parseSlug {α : Type} (label : String) (all : List α) (slug : α → String) (s : String) :
    Except String α :=
  match all.find? fun x => slug x == s with
  | some x => .ok x
  | none => .error s!"Invalid {label}: {s}"

private def parseOpt {α : Type} (parse : String → Except String α) (s : String) : Except String (Option α) :=
  if s == "none" then .ok none else (parse s).map some

private def optField {α : Type} (key : String) (render : α → String) : Option α → List (String × String)
  | some x => [(key, render x)]
  | none => []

private def runCli (result : Except String String) : IO UInt32 := do
  match result with
  | .ok out =>
    IO.println out
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-! ## CLI: insurance levy -/

/-- Theorems cited by a levy receipt (`LEVY_LEAN_THEOREMS` in the Python plugin). -/
def levyLeanTheorems : List String := [
  "HKRules.Rules.Cap41.IaLevyCobp.levy_is_payable_exactly_under_section_4",
  "HKRules.Rules.Cap41.IaLevyCobp.rate_and_maximum_follow_the_schedule",
  "HKRules.Rules.Cap41.IaLevyCobp.levy_is_the_sum_of_the_charges_up_to_the_section_6_maximum",
  "HKRules.Rules.Cap41.IaLevyCobp.nearest_cent_is_the_only_one_within_half_a_cent",
  "HKRules.Rules.Cap41.IaLevyCobp.rounding_the_maximum_first_changes_nothing",
  "HKRules.Rules.Cap41.IaLevyCobp.class_I_and_2_business_is_treated_as_class_2",
  "HKRules.Rules.Cap41.IaLevyCobp.nonremittance_ceiling_is_the_greater_of_10000_and_20_times"
]

/-- Cap. 41I s. 3(4): a policyholder who does not pay the levy. -/
def policyholderPenaltyMaximum : Cents := hkd 5000
/-- Cap. 41I s. 3(5): an insurer that keeps money paid in excess of the levy. -/
def excessLevyPenaltyMaximum : Cents := hkd 10000

/--
  `hk-rules ia-levy <policy_year_start> <business> <general_class|none> <reinsurance> <captive_insurer> <scheduled>
  <interval_months|none> <partial_month> <payments_cents> <extra_payments_cents|none> <unremitted_levy_cents|none>`.
  Flags are 0 or 1 and payments are separated by commas. The checks between fields and every calculated field come
  from `evalLevy`. Every argument is read first, so with several malformed fields the CLI may name a different one
  from Python. Python alone adds `fact_provenance` and `lean_theorem_kinds`.
-/
def evalLevyCli (startStr businessStr classStr reinsuranceStr captiveStr scheduledStr intervalStr partialStr
    paymentsStr extraStr unremittedStr : String) : Except String String := do
  let inp : LevyInput := {
    policyYearStart := ← parseIsoStrict "policy_year_start" startStr
    business := ← parseSlug "business" Business.all Business.toSlug businessStr
    generalClass := ← parseOpt (parseNatStrict "general_class") classStr
    reinsurance := ← parseFlag "reinsurance" reinsuranceStr
    captiveInsurer := ← parseFlag "captive_insurer" captiveStr
    scheduled := ← parseFlag "scheduled" scheduledStr
    intervalMonths := ← parseOpt (parseNatStrict "interval_months") intervalStr
    partialMonth := ← parseFlag "partial_month" partialStr
    payments := ← parseNatCsv "payments_cents" paymentsStr
    extraPayments := ← parseOpt (parseNatCsv "extra_payments_cents") extraStr
    unremittedLevy := ← parseOpt (parseNatStrict "unremitted_levy_cents") unremittedStr
  }
  let r ← evalLevy inp
  return jObj [
    ("ok", jBool true),
    ("mode", jStr "levy"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (levyLeanTheorems.map jStr)),
    ("rule_id", jStr "cap41j.policyholder_levy"),
    ("policy_year_start", jStr inp.policyYearStart.toISO),
    ("business", jStr inp.business.toSlug),
    ("exclusions", jArr (r.exclusions.map fun e => jStr e.toSlug)),
    ("cap_category",
      match r.generalCategory with
      | some general => jStr (if general then "general" else "long_term")
      | none => "null"),
    ("rate_ppm", jNat r.ratePpm),
    ("base_cap_cents", jNat r.relevantMaximum),
    ("cap_scope", jStr r.capScope.toSlug),
    ("cap_months", jNat r.capMonths),
    ("effective_cap_cents", jNat r.effectiveMaximum),
    ("payment_count", jNat r.paymentCount),
    ("levy_cents", jNat r.levyCents),
    ("rounding", jStr "Nearest cent per payment. Exact half cents round up by assumption."),
    ("penalty_limits_for_information_only", jObj ([
      ("policyholder_nonpayment_cents", jNat policyholderPenaltyMaximum),
      ("insurer_retaining_excess_cents", jNat excessLevyPenaltyMaximum),
      ("nonremittance_base_cents", jNat nonremittanceBase),
      ("nonremittance_multiple", jNat nonremittanceMultiple)] ++
      optField "nonremittance_max_cents" jNat r.nonremittanceCeiling)),
    ("nonremittance_rule", jStr ("Cap. 41I s. 4(4) uses the higher of the base and the multiple of unremitted " ++
      "levies. Unpaid policyholder levies are subject to the separate reporting rule in s. 4(6).")),
    ("refund_rule", jStr "Cap. 41I s. 8 requires a refund of levy amounts no longer due.")]

private def runLevyCli : List String → IO UInt32
  | [start, business, cls, reinsurance, captive, scheduled, interval, partialMonth, payments, extra, unremitted] =>
    runCli (evalLevyCli start business cls reinsurance captive scheduled interval partialMonth payments extra
      unremitted)
  | _ => do
    IO.eprintln "Usage: hk-rules ia-levy <policy_year_start> <business> <general_class|none> <reinsurance> <captive_insurer> <scheduled> <interval_months|none> <partial_month> <payments_cents> <extra_payments_cents|none> <unremitted_levy_cents|none>"
    return 1

/-! ## CLI: card loss -/

/-- Theorems cited by a card receipt (`CARD_LEAN_THEOREMS` in the Python plugin). -/
def cardLeanTheorems : List String := [
  "HKRules.Rules.Cap41.IaLevyCobp.cardholder_bears_the_whole_loss_exactly_for_fraud",
  "HKRules.Rules.Cap41.IaLevyCobp.issuer_bears_the_loss_exactly_in_the_section_39_1_cases",
  "HKRules.Rules.Cap41.IaLevyCobp.limit_applies_exactly_to_the_section_39_3_losses",
  "HKRules.Rules.Cap41.IaLevyCobp.no_figure_is_given_for_a_cash_advance_before_notice",
  "HKRules.Rules.Cap41.IaLevyCobp.result_is_left_open_exactly_for_conduct_visible_faults_and_late_reports",
  "HKRules.Rules.Cap41.IaLevyCobp.deadlines_are_60_and_90_days_later",
  "HKRules.Rules.Cap41.IaLevyCobp.in_time_flag_agrees_with_the_deadline_shown"
]

/-- The note, if any, that explains the outcome. -/
private def Ground.note : Ground → List (String × String)
  | .issuerCaseWithGrossNegligence =>
    [("conflict_note", jStr ("s. 39.1 puts this loss on the issuer, but s. 39.4 says a grossly negligent " ++
      "cardholder may be liable. The Code does not say which prevails."))]
  | .lateStatementReport =>
    [("statement_note", jStr ("Reported after the statement period, so the issuer may treat the statement as " ++
      "conclusive. It should not do so for (a) third-party forgery or fraud where it failed to exercise " ++
      "reasonable care and skill, (b) forgery or fraud by its own staff or agents, or (c) other transactions " ++
      "arising from its own or their default or negligence. The Code does not say how s. 37.1 affects the loss " ++
      "allocation in s. 39."))]
  | .issuerCase => [("issuer_scope", jStr "Incorrect account charges and related interest (s. 39.2).")]
  | .cardLimit => [("limit_note", jStr "Upper bound only. The issuer may specify a lower limit.")]
  | _ => []

/--
  `hk-rules card-loss <loss_date> <private_individual> <card_type> <event> <loss_cents> <fraudulent>
  <gross_negligence> <prompt_notice> <never_received> <after_adequate_notice> <counterfeit>
  <fault_obvious_or_warned|none> <issuer_limit_cents|none> <statement_date|none> <notice_received_date|none>`.
  Flags are 0 or 1. The checks between fields and every calculated field come from `evalCard`. The remarks about
  several malformed fields and the fields that Python adds are the same as for `ia-levy`.
-/
def evalCardCli (lossDateStr privateStr typeStr eventStr lossStr fraudStr grossStr promptStr neverStr afterStr
    counterfeitStr faultStr limitStr statementStr noticeStr : String) : Except String String := do
  let inp : CardInput := {
    lossDate := ← parseIsoStrict "loss_date" lossDateStr
    privateIndividual := ← parseFlag "private_individual" privateStr
    cardType := ← parseSlug "card_type" CardType.all CardType.toSlug typeStr
    event := ← parseSlug "event" LossEvent.all LossEvent.toSlug eventStr
    lossCents := ← parseNatStrict "loss_cents" lossStr
    fraudulent := ← parseFlag "fraudulent" fraudStr
    grossNegligence := ← parseFlag "gross_negligence" grossStr
    promptNotice := ← parseFlag "prompt_notice" promptStr
    neverReceived := ← parseFlag "never_received" neverStr
    afterAdequateNotice := ← parseFlag "after_adequate_notice" afterStr
    counterfeit := ← parseFlag "counterfeit" counterfeitStr
    faultObviousOrWarned := ← parseOpt (parseFlag "fault_obvious_or_warned") faultStr
    issuerLimit := ← parseOpt (parseNatStrict "issuer_limit_cents") limitStr
    statementDate := ← parseOpt (parseIsoStrict "statement_date") statementStr
    noticeReceivedDate := ← parseOpt (parseIsoStrict "notice_received_date") noticeStr
  }
  let r ← evalCard inp
  let dispute := [
    ("investigation_days_from_receipt", jNat investigationDays),
    ("investigation_exception", jStr "Circumstances outside the issuer's control (s. 37.2)."),
    ("interest_rule", jStr ("For reports before payment is due, the disputed sum can be withheld without interest, " ++
      "finance charges or adverse credit reporting during investigation. Reserved charges may be reinstated for " ++
      "the whole period if the claim proves unfounded (s. 37.3)."))] ++
    (if inp.cardType = .credit then [
      ("report_days_from_statement", jNat statementDays),
      ("statement_rule", jStr ("The issuer may treat a credit card statement as final after late reporting, " ++
        "subject to s. 37.1(a)-(c). This period does not replace prompt loss notification."))] else []) ++
    optField "report_by" (fun d => jStr d.toISO) r.reportBy ++
    optField "investigation_target" (fun d => jStr d.toISO) r.investigationTarget ++
    optField "within_statement_window" jBool r.withinStatementWindow
  return jObj ([
    ("ok", jBool true),
    ("mode", jStr "card"),
    ("verification_tier", jStr "tier3_lean4_proved"),
    ("lean_theorems", jArr (cardLeanTheorems.map jStr)),
    ("rule_id", jStr "cobp.card_loss"),
    ("authority", jStr ("Non-statutory Code of Banking Practice (December 2023), issued on a voluntary basis by " ++
      "the Hong Kong Association of Banks and the DTC Association and endorsed by the HKMA, which expects all " ++
      "authorized institutions to comply (s. 1.4).")),
    ("loss_date", jStr inp.lossDate.toISO),
    ("card_type", jStr inp.cardType.toSlug),
    ("event", jStr inp.event.toSlug),
    ("dispute", jObj dispute),
    ("reporting_outage_note", jStr ("Not tested here. If the issuer's reporting channels were down, the issuer is " ++
      "liable for any loss due to non-notification, provided the cardholder gives notice within a reasonable time " ++
      "after they are back (s. 38.3).")),
    ("result", jStr r.ground.outcome.toSlug),
    ("section", jStr r.ground.sections)] ++
    (if r.inTransition then [("transition_note", jStr ("Institutions had 6 months from 7 December 2023 to comply " ++
      "in full, or 12 months for provisions needing system changes (s. 1.5)."))] else []) ++
    (if inp.event = .cashAdvance then [("cash_advance_cap", jStr "not_applicable")] else []) ++
    optField "holder_liability_cents" jNat r.holderLiability ++
    optField "max_liability_cents" jNat r.maxLiability ++
    (if r.ground = .cardLimit then [("issuer_limit_supplied", jBool inp.issuerLimit.isSome)] else []) ++
    r.ground.note)

private def runCardCli : List String → IO UInt32
  | [lossDate, privateIndividual, cardType, event, loss, fraud, gross, prompt, never, after, counterfeit, fault,
      limit, statement, notice] =>
    runCli (evalCardCli lossDate privateIndividual cardType event loss fraud gross prompt never after counterfeit
      fault limit statement notice)
  | _ => do
    IO.eprintln "Usage: hk-rules card-loss <loss_date> <private_individual> <card_type> <event> <loss_cents> <fraudulent> <gross_negligence> <prompt_notice> <never_received> <after_adequate_notice> <counterfeit> <fault_obvious_or_warned|none> <issuer_limit_cents|none> <statement_date|none> <notice_received_date|none>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("ia-levy", runLevyCli),
  ("card-loss", runCardCli)
]

end HKRules.Rules.Cap41.IaLevyCobp
