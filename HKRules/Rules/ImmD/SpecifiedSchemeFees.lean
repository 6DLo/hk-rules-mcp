/-
  HKRules.Rules.ImmD.SpecifiedSchemeFees
  Clean-room formalization of the Cap. 115A Schedule 2 visa fees (items 5, 7, 14 and 25), mirroring
  `hk_immd_scheme_fees_eval` in `hk_rules_mcp/rules/immd_specified_scheme_fees_2025.py` (issue #241):
  - A specified scheme application is one made under a specified scheme from 11:00 on 26 February 2025
    (L.N. 33 of 2025), except for unconditional stay or a visit visa under either CIES.
  - It costs HK$600 to apply (item 25). On approval it costs HK$1,300 if the relevant period is more than
    180 days, or HK$600 if not (items 5(a), 7(a) and 14(a)).
  - Any other approved application costs HK$230, or HK$330 if paid from 8 September 2025 (L.N. 141 of 2025).
  - The relevant period (Part 1) is the fixed period stated on the visa or permit; the days after the previous
    expiry for a pure extension; or the days after payment, counted as 1 day if paid on the last day of stay.

  Days are differences of Hinnant day numbers (`toDayNum`), while the two cutoffs compare `YYYYMMDD` keys.
  `date_keys_and_day_numbers_have_the_same_order` shows that both put real dates in the same order. A fixed period in calendar months stays in months:
  six months or more is a long period, and `six_month_line_matches_180_days_from_every_start_date` shows that
  this gives the same answer as counting days.

  ImmD has not said which flat fee applies to an application made before 8 September 2025 and paid from that
  date. The figure uses the payment date and `SchemeFeeInput.flatFeeUncertain` steps the receipt down.
-/

import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Kernel.Money
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap622.AgmDeadline

namespace HKRules.Rules.ImmD.SpecifiedSchemeFees

open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Kernel.Money
open HKRules.Rules.Cap117.StampingRollover (toDayNum)
open HKRules.Rules.Cap622.AgmDeadline (ValidYMD addCalendarMonthsClamped)

/-! ## Parameters -/

/-- L.N. 9 of 2019: the HK$230 fee, and the earliest submission date supported. -/
def otherFeeStart : YMD := { year := 2019, month := 3, day := 25 }

/-- L.N. 33 of 2025 came into operation on this day, at `commencementMinute`. -/
def commencementDate : YMD := { year := 2025, month := 2, day := 26 }

/-- 11:00 Hong Kong time, in minutes after midnight. -/
def commencementMinute : Nat := 660

/-- L.N. 141 of 2025: the flat fee became HK$330. -/
def otherFeeRevision : YMD := { year := 2025, month := 9, day := 8 }

def applicationFeeCents : Cents := hkd 600
def shortIssuanceFeeCents : Cents := hkd 600
def longIssuanceFeeCents : Cents := hkd 1300
def otherFeeCents : Cents := hkd 230
def revisedOtherFeeCents : Cents := hkd 330

/-- A relevant period of more than this many days is a long one. -/
def shortPeriodMaxDays : Nat := 180

/-- A fixed period of at least this many calendar months is a long one. -/
def longPeriodMinMonths : Nat := 6

/-- Input guards of the Python tool, not statutory limits. -/
def maxDependants : Nat := 100
def maxFixedPeriod : Nat := 1000000000000000

/-! ## Inputs -/

inductive Scheme where
  | ttps | gep | asmtp | qmas | iang | assg | newCies | cies | techtas | vpas
  /-- Any route that is not a specified scheme. -/
  | other
  deriving Repr, DecidableEq

def Scheme.toSlug : Scheme → String
  | .ttps => "ttps"
  | .gep => "gep"
  | .asmtp => "asmtp"
  | .qmas => "qmas"
  | .iang => "iang"
  | .assg => "assg"
  | .newCies => "new_cies"
  | .cies => "cies"
  | .techtas => "techtas"
  | .vpas => "vpas"
  | .other => "other"

def Scheme.all : List Scheme :=
  [.ttps, .gep, .asmtp, .qmas, .iang, .assg, .newCies, .cies, .techtas, .vpas, .other]

inductive ApplicationType where
  | ordinaryVisa
  | singleEntryPermit
  | extension
  | changeConditions
  | changeAndExtend
  | ciesUnconditionalStay
  | ciesVisitVisa
  deriving Repr, DecidableEq

def ApplicationType.toSlug : ApplicationType → String
  | .ordinaryVisa => "ordinary_visa"
  | .singleEntryPermit => "single_entry_permit"
  | .extension => "extension"
  | .changeConditions => "change_conditions"
  | .changeAndExtend => "change_and_extend"
  | .ciesUnconditionalStay => "cies_unconditional_stay"
  | .ciesVisitVisa => "cies_visit_visa"

def ApplicationType.all : List ApplicationType :=
  [.ordinaryVisa, .singleEntryPermit, .extension, .changeConditions, .changeAndExtend, .ciesUnconditionalStay,
    .ciesVisitVisa]

/-- Note 2 to ImmD's Table 1: not specified scheme applications, whenever they are made. -/
def ApplicationType.isCiesException : ApplicationType → Bool
  | .ciesUnconditionalStay | .ciesVisitVisa => true
  | _ => false

def ApplicationType.isEntry : ApplicationType → Bool
  | .ordinaryVisa | .singleEntryPermit => true
  | _ => false

inductive Outcome where
  | approved
  | refused
  | withdrawn
  | cancelled
  deriving Repr, DecidableEq

def Outcome.toSlug : Outcome → String
  | .approved => "approved"
  | .refused => "refused"
  | .withdrawn => "withdrawn"
  | .cancelled => "cancelled"

def Outcome.all : List Outcome := [.approved, .refused, .withdrawn, .cancelled]

inductive PeriodUnit where
  | days
  | weeks
  | months
  deriving Repr, DecidableEq

def PeriodUnit.toSlug : PeriodUnit → String
  | .days => "days"
  | .weeks => "weeks"
  | .months => "months"

def PeriodUnit.all : List PeriodUnit := [.days, .weeks, .months]

/-- Every input of `hk_immd_scheme_fees_eval`, for applicants who share the same terms. -/
structure SchemeFeeInput where
  scheme : Scheme
  kind : ApplicationType
  submitted : YMD
  /-- Submission time in Hong Kong, in minutes after midnight. Needed only on 26 February 2025. -/
  submittedMinute : Option Nat := none
  outcome : Outcome
  dependants : Nat := 0
  paid : Option YMD := none
  fixedPeriod : Option Nat := none
  fixedUnit : Option PeriodUnit := none
  /-- Last day of the approved stay. -/
  lastStay : Option YMD := none
  /-- Last day of stay before an extension. -/
  originalLastStay : Option YMD := none
  deriving Repr, DecidableEq

/-! ## Evaluator -/

/-- Made at or after 11:00 on 26 February 2025. -/
def SchemeFeeInput.madeAfterCommencement (inp : SchemeFeeInput) : Bool :=
  decide (commencementDate.toKey < inp.submitted.toKey) ||
    (decide (inp.submitted = commencementDate) && decide (commencementMinute ≤ inp.submittedMinute.getD 0))

/-- A specified scheme application (Schedule 2, Part 1). -/
def SchemeFeeInput.isSpecified (inp : SchemeFeeInput) : Bool :=
  inp.madeAfterCommencement && decide (inp.scheme ≠ .other) && !inp.kind.isCiesException

def SchemeFeeInput.isApproved (inp : SchemeFeeInput) : Bool :=
  decide (inp.outcome = .approved)

inductive PeriodBasis where
  | fixed
  | originalExpiry
  | payment
  deriving Repr, DecidableEq

def PeriodBasis.toSlug : PeriodBasis → String
  | .fixed => "fixed"
  | .originalExpiry => "original_expiry"
  | .payment => "payment"

/-- The relevant period, in days or, for a period fixed in months, in calendar months. -/
structure RelevantPeriod where
  basis : PeriodBasis
  length : Nat
  inMonths : Bool := false
  deriving Repr, DecidableEq

/-- More than 180 days. For calendar months this is six months or more. -/
def RelevantPeriod.isLong (p : RelevantPeriod) : Bool :=
  if p.inMonths then decide (longPeriodMinMonths ≤ p.length) else decide (shortPeriodMaxDays < p.length)

/-- Days from the day after `start` to `last`, both ends counted as in Schedule 2, Part 1. -/
def daysAfter (start last : YMD) : Nat :=
  toDayNum last - toDayNum start

/--
  The relevant period of an approved specified scheme application (Schedule 2, Part 1). `firstError` makes sure
  that the dates it reads were supplied.
-/
def SchemeFeeInput.relevantPeriod (inp : SchemeFeeInput) : RelevantPeriod :=
  match inp.fixedPeriod, inp.fixedUnit with
  | some n, some .days => { basis := .fixed, length := n }
  | some n, some .weeks => { basis := .fixed, length := n * 7 }
  | some n, some .months => { basis := .fixed, length := n, inMonths := true }
  | _, _ =>
    let last := inp.lastStay.getD inp.submitted
    if inp.kind = .extension then
      { basis := .originalExpiry, length := daysAfter (inp.originalLastStay.getD last) last }
    else
      { basis := .payment, length := max 1 (daysAfter (inp.paid.getD last) last) }

/-- Paid on or after 8 September 2025. -/
def SchemeFeeInput.paidAfterRevision (inp : SchemeFeeInput) : Bool :=
  inp.paid.any fun d => decide (otherFeeRevision.toKey ≤ d.toKey)

/-- ImmD has not said which flat fee applies, so the receipt steps down. -/
def SchemeFeeInput.flatFeeUncertain (inp : SchemeFeeInput) : Bool :=
  inp.isApproved && !inp.isSpecified && inp.paidAfterRevision &&
    decide (inp.submitted.toKey < otherFeeRevision.toKey)

def SchemeFeeInput.applicantCount (inp : SchemeFeeInput) : Nat := 1 + inp.dependants

/-- Item 25: payable whatever the outcome. -/
def SchemeFeeInput.applicationFee (inp : SchemeFeeInput) : Cents :=
  if inp.isSpecified then applicationFeeCents else 0

/-- Items 5, 7 and 14: payable on approval. -/
def SchemeFeeInput.issuanceFee (inp : SchemeFeeInput) : Cents :=
  if !inp.isApproved then 0
  else if inp.isSpecified then
    if inp.relevantPeriod.isLong then longIssuanceFeeCents else shortIssuanceFeeCents
  else if inp.paidAfterRevision then revisedOtherFeeCents
  else otherFeeCents

/-- The calculated fields of the receipt. -/
structure SchemeFeeReceipt where
  specified : Bool
  /-- Only for an approved specified scheme application. -/
  period : Option RelevantPeriod
  issuanceBand : String
  applicantCount : Nat
  applicationFeePerPersonCents : Cents
  issuanceFeePerPersonCents : Cents
  totalApplicationFeeCents : Cents
  totalIssuanceFeeCents : Cents
  totalFeeCents : Cents
  flatFeeUncertain : Bool
  deriving Repr, DecidableEq

def SchemeFeeInput.issuanceBand (inp : SchemeFeeInput) : String :=
  if !inp.isApproved then "not_issued"
  else if inp.isSpecified then (if inp.relevantPeriod.isLong then "long" else "short")
  else "flat"

def SchemeFeeInput.receipt (inp : SchemeFeeInput) : SchemeFeeReceipt :=
  { specified := inp.isSpecified
    period := if inp.isApproved && inp.isSpecified then some inp.relevantPeriod else none
    issuanceBand := inp.issuanceBand
    applicantCount := inp.applicantCount
    applicationFeePerPersonCents := inp.applicationFee
    issuanceFeePerPersonCents := inp.issuanceFee
    totalApplicationFeeCents := inp.applicantCount * inp.applicationFee
    totalIssuanceFeeCents := inp.applicantCount * inp.issuanceFee
    totalFeeCents := inp.applicantCount * (inp.applicationFee + inp.issuanceFee)
    flatFeeUncertain := inp.flatFeeUncertain }

private def dateMissing (field : String) : String :=
  s!"Field '{field}' must be a YYYY-MM-DD date string."

/-- Checks on the stay period of an approved specified scheme application, in the Python tool's order. -/
def SchemeFeeInput.periodError (inp : SchemeFeeInput) : Option String :=
  if inp.fixedPeriod.isSome || inp.fixedUnit.isSome then
    if !inp.kind.isEntry || inp.lastStay.isSome || inp.originalLastStay.isSome then
      some "Only an entry grant without stay dates can have a fixed period."
    else
      match inp.fixedPeriod, inp.fixedUnit with
      | none, _ => some "Missing required integer field: fixed_period"
      | some n, unit =>
        if n = 0 ∨ maxFixedPeriod < n then some s!"Field 'fixed_period' out of range (1..{maxFixedPeriod})."
        else if unit.isNone then some "Missing required field: fixed_unit"
        else none
  else
    match inp.lastStay with
    | none => some (dateMissing "last_stay_date")
    | some last =>
      if toDayNum last < toDayNum inp.submitted ∨ (inp.paid.any fun d => decide (toDayNum last < toDayNum d)) then
        some "The final stay date cannot precede submission or payment."
      else
        match inp.originalLastStay with
        | some original =>
          if inp.kind ≠ .extension ∧ inp.kind ≠ .changeAndExtend then
            some "original_last_stay_date is only relevant to an extension."
          else if toDayNum last ≤ toDayNum original then
            some "An extension must move the original expiry forward."
          else if inp.kind = .extension ∨ inp.paid.isSome then none
          else some "payment_date is required to count days from payment."
        | none =>
          if inp.kind = .extension then some (dateMissing "original_last_stay_date")
          else if inp.paid.isSome then none
          else some "payment_date is required to count days from payment."

/-- Every cross-field check of the Python tool, in its order. -/
def SchemeFeeInput.firstError (inp : SchemeFeeInput) : Option String :=
  if inp.kind.isCiesException ∧ inp.scheme ≠ .cies ∧ inp.scheme ≠ .newCies then
    some "CIES exceptions require cies or new_cies."
  else if maxDependants < inp.dependants then
    some s!"Field 'dependants' out of range (0..{maxDependants})."
  else if inp.submitted.toKey < otherFeeStart.toKey then
    some s!"Submission dates before {otherFeeStart.toISO} are outside this schedule."
  else if inp.submitted = commencementDate ∧ inp.submittedMinute.isNone then
    some "Use HH:MM for submission_time_hkt, required on the commencement date."
  else if !inp.isApproved ∧ inp.paid.isSome then
    some "Only an approved application can have an issuance payment."
  else if !(inp.isApproved && inp.isSpecified) ∧
      (inp.fixedPeriod.isSome || inp.fixedUnit.isSome || inp.lastStay.isSome || inp.originalLastStay.isSome) then
    some "Stay periods apply only to approved specified scheme applications."
  else if inp.paid.any fun d => decide (toDayNum d < toDayNum inp.submitted) then
    some "Issuance payment cannot precede submission."
  else if !inp.isApproved then none
  else if inp.isSpecified then inp.periodError
  else if inp.paid.isNone then some "payment_date is required to select the flat issuance fee."
  else none

/-- `hk_immd_scheme_fees_eval`: the first failed check, or the receipt. Called by the CLI. -/
def evalSchemeFees (inp : SchemeFeeInput) : Except String SchemeFeeReceipt :=
  match inp.firstError with
  | some message => .error message
  | none => .ok inp.receipt

/-! ## Reading an accepted evaluation -/

private theorem eval_ok_iff (inp : SchemeFeeInput) (r : SchemeFeeReceipt) :
    evalSchemeFees inp = .ok r ↔ inp.firstError = none ∧ inp.receipt = r := by
  unfold evalSchemeFees
  cases inp.firstError <;> simp

/-- A chain of checks passes only if this check passes and the rest do. -/
private theorem check_passes {α : Type} {c : Prop} [Decidable c] {a : α} {rest : Option α} :
    (if c then some a else rest) = none ↔ ¬c ∧ rest = none := by
  by_cases h : c <;> simp [h]

private theorem accepted_facts (inp : SchemeFeeInput) (h : inp.firstError = none) :
    (inp.isApproved = false → inp.paid = none) ∧
      (inp.isApproved = true → inp.isSpecified = true → inp.periodError = none) ∧
      (inp.isApproved = true → inp.isSpecified = false → ∃ d, inp.paid = some d) := by
  unfold SchemeFeeInput.firstError at h
  simp only [check_passes] at h
  obtain ⟨-, -, -, -, hPaid, -, -, hRest⟩ := h
  refine ⟨fun hA => ?_, fun hA hS => ?_, fun hA hS => ?_⟩
  · cases hP : inp.paid <;> simp [hA, hP] at hPaid ⊢
  · simpa [hA, hS] using hRest
  · cases hP : inp.paid with
    | none => simp [hA, hS, hP] at hRest
    | some d => exact ⟨d, rfl⟩

private theorem fixed_facts (inp : SchemeFeeInput) (h : inp.periodError = none) (n : Nat)
    (hN : inp.fixedPeriod = some n) :
    (inp.kind = .ordinaryVisa ∨ inp.kind = .singleEntryPermit) ∧ 1 ≤ n ∧ ∃ u, inp.fixedUnit = some u := by
  unfold SchemeFeeInput.periodError at h
  simp only [hN, Option.isSome_some, Bool.true_or, ite_true, check_passes, not_or, Bool.or_eq_true] at h
  obtain ⟨⟨⟨hKind, -⟩, -⟩, ⟨hPos, -⟩, hUnit, -⟩ := h
  refine ⟨?_, by omega, ?_⟩
  · cases hK : inp.kind <;> simp [hK, ApplicationType.isEntry] at hKind ⊢
  · cases hU : inp.fixedUnit with
    | none => simp [hU] at hUnit
    | some u => exact ⟨u, rfl⟩

private theorem period_facts (inp : SchemeFeeInput) (h : inp.periodError = none) (hFixed : inp.fixedPeriod = none) :
    ∃ last, inp.lastStay = some last ∧
      (inp.kind = .extension →
        ∃ original, inp.originalLastStay = some original ∧ toDayNum original < toDayNum last) ∧
      (inp.kind ≠ .extension → ∃ d, inp.paid = some d ∧ toDayNum d ≤ toDayNum last) := by
  unfold SchemeFeeInput.periodError at h
  cases hU : inp.fixedUnit with
  | some u => simp [hFixed, hU, check_passes] at h
  | none =>
    cases hL : inp.lastStay with
    | none => simp [hFixed, hU, hL] at h
    | some last =>
      refine ⟨last, rfl, fun hK => ?_, fun hK => ?_⟩
      · cases hO : inp.originalLastStay with
        | none => simp [hFixed, hU, hL, hO, hK, check_passes] at h
        | some original =>
          simp [hFixed, hU, hL, hO, hK, check_passes] at h
          exact ⟨original, rfl, h.2⟩
      · cases hP : inp.paid with
        | none =>
          cases hO : inp.originalLastStay <;> by_cases hC : inp.kind = .changeAndExtend <;>
            simp [hFixed, hU, hL, hO, hK, hP, hC, check_passes] at h
        | some d =>
          simp only [hFixed, hU, hL, hP, Option.isSome_none, Bool.or_self, Bool.false_eq_true, ite_false,
            check_passes, not_or, Option.any_some, decide_eq_true_eq] at h
          exact ⟨d, rfl, by omega⟩

/-! ## Routing -/

/--
  A specified scheme application is one made under one of the ten specified schemes, not for unconditional stay
  or a visit visa, after 26 February 2025 or on that day at 11:00 or later.
-/
theorem specified_scheme_application_iff_made_from_commencement
    (inp : SchemeFeeInput) (r : SchemeFeeReceipt) (h : evalSchemeFees inp = .ok r) :
    r.specified = true ↔
      inp.scheme ≠ .other ∧ inp.kind ≠ .ciesUnconditionalStay ∧ inp.kind ≠ .ciesVisitVisa ∧
        (commencementDate.toKey < inp.submitted.toKey ∨
          (inp.submitted = commencementDate ∧ ∃ t, inp.submittedMinute = some t ∧ 11 * 60 ≤ t)) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  have hK : inp.kind.isCiesException = false ↔
      inp.kind ≠ .ciesUnconditionalStay ∧ inp.kind ≠ .ciesVisitVisa := by
    cases inp.kind <;> simp [ApplicationType.isCiesException]
  have hT : commencementMinute ≤ inp.submittedMinute.getD 0 ↔
      ∃ t, inp.submittedMinute = some t ∧ 11 * 60 ≤ t := by
    cases inp.submittedMinute <;> simp [commencementMinute]
  simp only [SchemeFeeInput.receipt, SchemeFeeInput.isSpecified, SchemeFeeInput.madeAfterCommencement,
    Bool.and_eq_true, Bool.or_eq_true, Bool.not_eq_true', decide_eq_true_eq, hK, hT]
  constructor
  · rintro ⟨⟨hC, hO⟩, hE1, hE2⟩
    exact ⟨hO, hE1, hE2, hC⟩
  · rintro ⟨hO, hE1, hE2, hC⟩
    exact ⟨⟨hC, hO⟩, hE1, hE2⟩

/-! ## Fees -/

/-- Every applicant, the first and each dependant, pays the same fees, and the total is their sum. -/
theorem total_is_the_same_fees_for_each_applicant
    (inp : SchemeFeeInput) (r : SchemeFeeReceipt) (h : evalSchemeFees inp = .ok r) :
    r.applicantCount = inp.dependants + 1 ∧
      r.totalApplicationFeeCents = (inp.dependants + 1) * r.applicationFeePerPersonCents ∧
      r.totalIssuanceFeeCents = (inp.dependants + 1) * r.issuanceFeePerPersonCents ∧
      r.totalFeeCents = r.totalApplicationFeeCents + r.totalIssuanceFeeCents := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  simp only [SchemeFeeInput.receipt, SchemeFeeInput.applicantCount, Nat.mul_add, Nat.add_comm 1, and_self]

/--
  Items 5(a), 7(a), 14(a) and 25: an approved specified scheme application costs HK$600 to make, and then
  HK$1,300 exactly when the relevant period is over 180 days or at least six calendar months, or else HK$600.
-/
theorem specified_scheme_fee_is_1300_iff_the_period_is_long
    (inp : SchemeFeeInput) (r : SchemeFeeReceipt) (h : evalSchemeFees inp = .ok r)
    (p : RelevantPeriod) (hP : r.period = some p) :
    r.applicationFeePerPersonCents = hkd 600 ∧
      r.issuanceFeePerPersonCents =
        (if (p.inMonths = true ∧ 6 ≤ p.length) ∨ (p.inMonths = false ∧ 180 < p.length) then hkd 1300
          else hkd 600) := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  simp only [SchemeFeeInput.receipt] at hP ⊢
  split at hP
  · rename_i hBoth
    obtain ⟨hA, hS⟩ := Bool.and_eq_true_iff.mp hBoth
    cases hP
    simp only [SchemeFeeInput.applicationFee, SchemeFeeInput.issuanceFee, hA, hS, RelevantPeriod.isLong,
      applicationFeeCents, longIssuanceFeeCents, shortIssuanceFeeCents, longPeriodMinMonths, shortPeriodMaxDays]
    generalize inp.relevantPeriod.length = n
    cases inp.relevantPeriod.inMonths with
    | true => by_cases h6 : 6 ≤ n <;> simp [h6]
    | false => by_cases h180 : 180 < n <;> simp [h180]
  · cases hP

/-- An application that is refused, withdrawn or cancelled pays the application fee, if any, and nothing else. -/
theorem unsuccessful_application_pays_only_the_application_fee
    (inp : SchemeFeeInput) (r : SchemeFeeReceipt) (h : evalSchemeFees inp = .ok r)
    (hOutcome : inp.outcome ≠ .approved) :
    r.period = none ∧ r.issuanceFeePerPersonCents = 0 ∧
      r.applicationFeePerPersonCents = (if r.specified then hkd 600 else 0) ∧
      r.totalFeeCents = r.totalApplicationFeeCents := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  have hA : inp.isApproved = false := by simp [SchemeFeeInput.isApproved, hOutcome]
  simp [SchemeFeeInput.receipt, SchemeFeeInput.applicationFee, SchemeFeeInput.issuanceFee, hA,
    applicationFeeCents]

/--
  Items 5(b), 7(b) and 14(b): any other approved application has no application fee. It costs HK$330 if paid on
  or after 8 September 2025 and HK$230 if paid before, and a payment date is always given.
-/
theorem flat_fee_follows_the_payment_date
    (inp : SchemeFeeInput) (r : SchemeFeeReceipt) (h : evalSchemeFees inp = .ok r)
    (hOutcome : inp.outcome = .approved) (hFlat : r.specified = false) :
    r.applicationFeePerPersonCents = 0 ∧
      ∃ d, inp.paid = some d ∧
        r.issuanceFeePerPersonCents = (if otherFeeRevision.toKey ≤ d.toKey then hkd 330 else hkd 230) := by
  obtain ⟨hOk, rfl⟩ := (eval_ok_iff inp r).mp h
  have hS : inp.isSpecified = false := by simpa only [SchemeFeeInput.receipt] using hFlat
  have hA : inp.isApproved = true := by simp [SchemeFeeInput.isApproved, hOutcome]
  obtain ⟨d, hD⟩ := (accepted_facts inp hOk).2.2 hA hS
  refine ⟨by simp [SchemeFeeInput.receipt, SchemeFeeInput.applicationFee, hS], d, hD, ?_⟩
  simp only [SchemeFeeInput.receipt, SchemeFeeInput.issuanceFee, hA, hS, SchemeFeeInput.paidAfterRevision, hD,
    revisedOtherFeeCents, otherFeeCents, Option.any_some, decide_eq_true_eq, Bool.not_true, Bool.false_eq_true,
    ite_false]

/--
  The receipt steps down exactly for an approved application that pays the flat fee, was made before
  8 September 2025 and was paid on or after it.
-/
theorem flat_fee_uncertain_iff_made_before_and_paid_from_the_revision
    (inp : SchemeFeeInput) (r : SchemeFeeReceipt) (h : evalSchemeFees inp = .ok r) :
    r.flatFeeUncertain = true ↔
      inp.outcome = .approved ∧ r.specified = false ∧ inp.submitted.toKey < otherFeeRevision.toKey ∧
        ∃ d, inp.paid = some d ∧ otherFeeRevision.toKey ≤ d.toKey := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff inp r).mp h
  cases hP : inp.paid <;>
    simp [SchemeFeeInput.receipt, SchemeFeeInput.flatFeeUncertain, SchemeFeeInput.isApproved,
      SchemeFeeInput.paidAfterRevision, hP, and_assoc, and_comm, and_left_comm]

/-! ## The relevant period -/

/--
  Schedule 2, Part 1, paragraph (a)(i), from the input to the fee. Only an ordinary visa or a single-entry permit
  can state a fixed period. It is used as it stands, with a week as seven days, and the fee for issue is HK$1,300
  from 181 days, 26 weeks or 6 months, and HK$600 below that.
-/
theorem fixed_period_is_used_as_stated_and_decides_the_fee
    (inp : SchemeFeeInput) (r : SchemeFeeReceipt) (h : evalSchemeFees inp = .ok r)
    (hOutcome : inp.outcome = .approved) (hSpecified : r.specified = true)
    (n : Nat) (hN : inp.fixedPeriod = some n) :
    (inp.kind = .ordinaryVisa ∨ inp.kind = .singleEntryPermit) ∧ 1 ≤ n ∧
      ((inp.fixedUnit = some .days ∧ r.period = some { basis := .fixed, length := n } ∧
          r.issuanceFeePerPersonCents = (if 181 ≤ n then hkd 1300 else hkd 600)) ∨
        (inp.fixedUnit = some .weeks ∧ r.period = some { basis := .fixed, length := 7 * n } ∧
          r.issuanceFeePerPersonCents = (if 26 ≤ n then hkd 1300 else hkd 600)) ∨
        (inp.fixedUnit = some .months ∧ r.period = some { basis := .fixed, length := n, inMonths := true } ∧
          r.issuanceFeePerPersonCents = (if 6 ≤ n then hkd 1300 else hkd 600))) := by
  obtain ⟨hOk, rfl⟩ := (eval_ok_iff inp r).mp h
  have hS : inp.isSpecified = true := by simpa only [SchemeFeeInput.receipt] using hSpecified
  have hA : inp.isApproved = true := by simp [SchemeFeeInput.isApproved, hOutcome]
  obtain ⟨hKind, hPos, u, hU⟩ := fixed_facts inp ((accepted_facts inp hOk).2.1 hA hS) n hN
  refine ⟨hKind, hPos, ?_⟩
  simp only [SchemeFeeInput.receipt, SchemeFeeInput.issuanceFee, hA, hS, Bool.and_self, Bool.not_true,
    Bool.false_eq_true, ite_true, ite_false]
  cases u with
  | days =>
    left
    have hR : inp.relevantPeriod = { basis := .fixed, length := n } := by
      simp only [SchemeFeeInput.relevantPeriod, hN, hU]
    rw [hR]
    refine ⟨hU, rfl, ?_⟩
    by_cases hL : 181 ≤ n
    · simp [RelevantPeriod.isLong, shortPeriodMaxDays, longIssuanceFeeCents, hL, show 180 < n by omega]
    · simp [RelevantPeriod.isLong, shortPeriodMaxDays, shortIssuanceFeeCents, hL, show ¬180 < n by omega]
  | weeks =>
    right; left
    have hR : inp.relevantPeriod = { basis := .fixed, length := 7 * n } := by
      simp only [SchemeFeeInput.relevantPeriod, hN, hU, Nat.mul_comm]
    rw [hR]
    refine ⟨hU, rfl, ?_⟩
    by_cases hL : 26 ≤ n
    · simp [RelevantPeriod.isLong, shortPeriodMaxDays, longIssuanceFeeCents, hL, show 180 < 7 * n by omega]
    · simp [RelevantPeriod.isLong, shortPeriodMaxDays, shortIssuanceFeeCents, hL, show ¬180 < 7 * n by omega]
  | months =>
    right; right
    have hR : inp.relevantPeriod = { basis := .fixed, length := n, inMonths := true } := by
      simp only [SchemeFeeInput.relevantPeriod, hN, hU]
    rw [hR]
    refine ⟨hU, rfl, ?_⟩
    by_cases hL : 6 ≤ n
    · simp [RelevantPeriod.isLong, longPeriodMinMonths, longIssuanceFeeCents, hL]
    · simp [RelevantPeriod.isLong, longPeriodMinMonths, shortIssuanceFeeCents, hL]

/--
  Schedule 2, Part 1, when no fixed period is stated. Every approved specified scheme application then has a
  period in days. A pure extension counts the days after the previous expiry, at least 1. Anything else counts
  the days after payment, or 1 day if paid on the last day of stay.
-/
theorem relevant_period_follows_schedule_2_part_1
    (inp : SchemeFeeInput) (r : SchemeFeeReceipt) (h : evalSchemeFees inp = .ok r)
    (hOutcome : inp.outcome = .approved) (hSpecified : r.specified = true) (hFixed : inp.fixedPeriod = none) :
    ∃ p last, r.period = some p ∧ p.inMonths = false ∧ 1 ≤ p.length ∧ inp.lastStay = some last ∧
        (inp.kind = .extension →
          p.basis = .originalExpiry ∧
            ∃ original, inp.originalLastStay = some original ∧ p.length = daysAfter original last) ∧
        (inp.kind ≠ .extension →
          p.basis = .payment ∧
            ∃ d, inp.paid = some d ∧ (toDayNum d = toDayNum last → p.length = 1) ∧
              (toDayNum d ≠ toDayNum last → p.length = daysAfter d last)) := by
  obtain ⟨hOk, rfl⟩ := (eval_ok_iff inp r).mp h
  have hS : inp.isSpecified = true := by simpa only [SchemeFeeInput.receipt] using hSpecified
  have hA : inp.isApproved = true := by simp [SchemeFeeInput.isApproved, hOutcome]
  obtain ⟨last, hLast, hExt, hPay⟩ := period_facts inp ((accepted_facts inp hOk).2.1 hA hS) hFixed
  refine ⟨inp.relevantPeriod, last, by simp only [SchemeFeeInput.receipt, hA, hS, Bool.and_self, ite_true], ?_⟩
  by_cases hK : inp.kind = .extension
  · obtain ⟨original, hO, hLt⟩ := hExt hK
    have hR : inp.relevantPeriod = { basis := .originalExpiry, length := daysAfter original last } := by
      simp [SchemeFeeInput.relevantPeriod, hFixed, hLast, hK, hO]
    rw [hR]
    refine ⟨rfl, ?_, hLast, fun _ => ⟨rfl, original, hO, rfl⟩, fun hN => absurd hK hN⟩
    simp only [daysAfter]
    omega
  · obtain ⟨d, hD, hLe⟩ := hPay hK
    have hR : inp.relevantPeriod = { basis := .payment, length := max 1 (daysAfter d last) } := by
      simp [SchemeFeeInput.relevantPeriod, hFixed, hLast, hK, hD]
    rw [hR]
    refine ⟨rfl, Nat.le_max_left _ _, hLast, fun hE => absurd hE hK, fun _ => ⟨rfl, d, hD, ?_, ?_⟩⟩
    · intro hEq
      simp only [daysAfter]
      omega
    · intro hNe
      simp only [daysAfter]
      omega

/-- Part 1, paragraph (b)(iii): the date on which a pure extension is paid for changes nothing. -/
theorem pure_extension_ignores_the_payment_date
    (inp : SchemeFeeInput) (paid : Option YMD) (r₁ r₂ : SchemeFeeReceipt)
    (hKind : inp.kind = .extension) (hSpecified : r₁.specified = true)
    (h₁ : evalSchemeFees inp = .ok r₁) (h₂ : evalSchemeFees { inp with paid := paid } = .ok r₂) :
    r₁ = r₂ := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ r₂).mp h₂
  have hS : inp.isSpecified = true := by simpa only [SchemeFeeInput.receipt] using hSpecified
  have hS' : ({ inp with paid := paid } : SchemeFeeInput).isSpecified = true := by
    simpa only [SchemeFeeInput.isSpecified, SchemeFeeInput.madeAfterCommencement] using hS
  have hR : ({ inp with paid := paid } : SchemeFeeInput).relevantPeriod = inp.relevantPeriod := by
    simp only [SchemeFeeInput.relevantPeriod, hKind, ite_true]
  have hA : ({ inp with paid := paid } : SchemeFeeInput).isApproved = inp.isApproved := rfl
  have hC : ({ inp with paid := paid } : SchemeFeeInput).applicantCount = inp.applicantCount := rfl
  simp only [SchemeFeeInput.receipt, SchemeFeeInput.issuanceBand, SchemeFeeInput.applicationFee,
    SchemeFeeInput.issuanceFee, SchemeFeeInput.flatFeeUncertain, hS, hS', hR, hA, hC, ite_true, Bool.not_true,
    Bool.and_false, Bool.false_and]

private theorem flat_issuance (inp : SchemeFeeInput) (hS : inp.isSpecified = false) :
    inp.issuanceFee = (if inp.isApproved then (if inp.paidAfterRevision then revisedOtherFeeCents else otherFeeCents)
      else 0) := by
  cases hA : inp.isApproved <;> simp [SchemeFeeInput.issuanceFee, hS, hA]

private theorem issuance_monotone_in_length (inp₁ inp₂ : SchemeFeeInput)
    (hA : inp₁.isApproved = inp₂.isApproved) (hS₁ : inp₁.isSpecified = true) (hS₂ : inp₂.isSpecified = true)
    (hUnit : inp₁.relevantPeriod.inMonths = inp₂.relevantPeriod.inMonths)
    (hLen : inp₁.relevantPeriod.length ≤ inp₂.relevantPeriod.length) :
    inp₁.issuanceFee ≤ inp₂.issuanceFee := by
  have hLong : inp₁.relevantPeriod.isLong = true → inp₂.relevantPeriod.isLong = true := by
    simp only [RelevantPeriod.isLong, hUnit]
    split <;> simp only [decide_eq_true_eq] <;> omega
  simp only [SchemeFeeInput.issuanceFee, hA, hS₁, hS₂, ite_true]
  cases h₁ : inp₁.relevantPeriod.isLong <;> cases h₂ : inp₂.relevantPeriod.isLong <;>
    cases inp₂.isApproved <;> simp_all [longIssuanceFeeCents, shortIssuanceFeeCents, hkd]

/-- Moving the last day of stay later never lowers the total, everything else being equal. -/
theorem longer_stay_never_lowers_the_total
    (inp : SchemeFeeInput) (last₁ last₂ : YMD) (r₁ r₂ : SchemeFeeReceipt)
    (hLater : toDayNum last₁ ≤ toDayNum last₂)
    (h₁ : evalSchemeFees { inp with lastStay := some last₁ } = .ok r₁)
    (h₂ : evalSchemeFees { inp with lastStay := some last₂ } = .ok r₂) :
    r₁.totalFeeCents ≤ r₂.totalFeeCents := by
  obtain ⟨hOk₁, rfl⟩ := (eval_ok_iff _ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ r₂).mp h₂
  have hS : ({ inp with lastStay := some last₁ } : SchemeFeeInput).isSpecified =
      ({ inp with lastStay := some last₂ } : SchemeFeeInput).isSpecified := by
    simp only [SchemeFeeInput.isSpecified, SchemeFeeInput.madeAfterCommencement]
  have hApp : ({ inp with lastStay := some last₁ } : SchemeFeeInput).applicationFee =
      ({ inp with lastStay := some last₂ } : SchemeFeeInput).applicationFee := by
    simp only [SchemeFeeInput.applicationFee, hS]
  have hIss : ({ inp with lastStay := some last₁ } : SchemeFeeInput).issuanceFee ≤
      ({ inp with lastStay := some last₂ } : SchemeFeeInput).issuanceFee := by
    cases hS₂ : ({ inp with lastStay := some last₂ } : SchemeFeeInput).isSpecified with
    | false =>
      rw [flat_issuance _ (hS.trans hS₂), flat_issuance _ hS₂]
      exact Nat.le_refl _
    | true =>
      cases hA : ({ inp with lastStay := some last₁ } : SchemeFeeInput).isApproved with
      | false => simp [SchemeFeeInput.issuanceFee, hA]
      | true =>
        have hFixed := (accepted_facts _ hOk₁).2.1 hA (hS.trans hS₂)
        have hNone : inp.fixedPeriod = none ∧ inp.fixedUnit = none := by
          cases hP : inp.fixedPeriod <;> cases hU : inp.fixedUnit <;>
            simp [SchemeFeeInput.periodError, hP, hU, check_passes] at hFixed ⊢
        refine issuance_monotone_in_length _ _ rfl (hS.trans hS₂) hS₂ ?_ ?_
        · by_cases hK : inp.kind = .extension <;> simp [SchemeFeeInput.relevantPeriod, hNone.1, hK]
        · by_cases hK : inp.kind = .extension
          · cases inp.originalLastStay <;> simp [SchemeFeeInput.relevantPeriod, hNone.1, hK, daysAfter] <;> omega
          · cases inp.paid <;> simp [SchemeFeeInput.relevantPeriod, hNone.1, hK, daysAfter] <;> omega
  simp only [SchemeFeeInput.receipt, SchemeFeeInput.applicantCount, hApp]
  exact Nat.mul_le_mul_left _ (Nat.add_le_add_left hIss _)

/--
  Paying later never raises a specified scheme fee, because the days are counted from payment. (The flat fee is
  the opposite: it rose from 8 September 2025.)
-/
theorem later_payment_never_raises_a_specified_scheme_fee
    (inp : SchemeFeeInput) (paid₁ paid₂ : YMD) (r₁ r₂ : SchemeFeeReceipt)
    (hLater : toDayNum paid₁ ≤ toDayNum paid₂) (hSpecified : r₁.specified = true)
    (h₁ : evalSchemeFees { inp with paid := some paid₁ } = .ok r₁)
    (h₂ : evalSchemeFees { inp with paid := some paid₂ } = .ok r₂) :
    r₂.totalFeeCents ≤ r₁.totalFeeCents := by
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ r₁).mp h₁
  obtain ⟨-, rfl⟩ := (eval_ok_iff _ r₂).mp h₂
  have hS₁ : ({ inp with paid := some paid₁ } : SchemeFeeInput).isSpecified = true := by
    simpa only [SchemeFeeInput.receipt] using hSpecified
  have hS₂ : ({ inp with paid := some paid₂ } : SchemeFeeInput).isSpecified = true := by
    simpa only [SchemeFeeInput.isSpecified, SchemeFeeInput.madeAfterCommencement] using hS₁
  have hIss : ({ inp with paid := some paid₂ } : SchemeFeeInput).issuanceFee ≤
      ({ inp with paid := some paid₁ } : SchemeFeeInput).issuanceFee := by
    have hSame : ∀ p, inp.fixedPeriod ≠ none → inp.fixedUnit ≠ none →
        ({ inp with paid := p } : SchemeFeeInput).relevantPeriod = inp.relevantPeriod := by
      intro p hP hU
      cases hP' : inp.fixedPeriod with
      | none => exact absurd hP' hP
      | some n =>
        cases hU' : inp.fixedUnit with
        | none => exact absurd hU' hU
        | some u => cases u <;> simp [SchemeFeeInput.relevantPeriod, hP', hU']
    by_cases hP : inp.fixedPeriod = none ∨ inp.fixedUnit = none
    · refine issuance_monotone_in_length _ _ rfl hS₂ hS₁ ?_ ?_ <;> rcases hP with hP | hP <;>
        cases hF : inp.fixedPeriod <;> cases hU : inp.fixedUnit <;> by_cases hK : inp.kind = .extension <;>
        simp_all [SchemeFeeInput.relevantPeriod, daysAfter] <;> omega
    · obtain ⟨hF, hU⟩ := not_or.mp hP
      have h₁' := hSame (some paid₁) hF hU
      have h₂' := hSame (some paid₂) hF hU
      exact issuance_monotone_in_length _ _ rfl hS₂ hS₁ (by rw [h₁', h₂']) (by rw [h₁', h₂']; exact Nat.le_refl _)
  simp only [SchemeFeeInput.receipt, SchemeFeeInput.applicantCount, SchemeFeeInput.applicationFee, hS₁, hS₂]
  exact Nat.mul_le_mul_left _ (Nat.add_le_add_left hIss _)

/-! ## Calendar months and the 180-day line -/

private theorem month_cases {m : Nat} (h1 : 1 ≤ m) (h2 : m ≤ 12) :
    m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨ m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by
  omega

private theorem days_in_month_bounds (y : Nat) {m : Nat} (h1 : 1 ≤ m) (h2 : m ≤ 12) :
    28 ≤ daysInMonth y m ∧ daysInMonth y m ≤ 31 := by
  rcases month_cases h1 h2 with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    simp [daysInMonth] <;> split <;> omega

private theorem leap_year_iff (y : Nat) :
    isLeapYear y = true ↔ (y % 4 = 0 ∧ y % 100 ≠ 0) ∨ y % 400 = 0 := by
  simp [isLeapYear]

private theorem first_of_next_month (y : Nat) {m : Nat} (hY : 0 < y) (h1 : 1 ≤ m) (h2 : m ≤ 12) :
    toDayNum { year := y + m / 12, month := m % 12 + 1, day := 1 } =
      toDayNum { year := y, month := m, day := 1 } + daysInMonth y m := by
  have hY' := hY
  rcases month_cases h1 h2 with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  case inr.inl =>
    have hl := leap_year_iff y
    cases h : isLeapYear y <;> simp [h] at hl <;> simp [toDayNum, daysInMonth, h] <;> omega
  all_goals simp [toDayNum, daysInMonth] <;> omega

/-- The year and month `n` months after month `m` of year `y`, and the day number of the first of that month. -/
private def yearAfter (y m n : Nat) : Nat := y + (m - 1 + n) / 12
private def monthAfter (m n : Nat) : Nat := (m - 1 + n) % 12 + 1
private def firstAfter (y m n : Nat) : Nat :=
  toDayNum { year := yearAfter y m n, month := monthAfter m n, day := 1 }

private theorem first_after_succ (y m n : Nat) (hY : 0 < y) :
    firstAfter y m (n + 1) = firstAfter y m n + daysInMonth (yearAfter y m n) (monthAfter m n) := by
  have h := first_of_next_month (yearAfter y m n) (m := monthAfter m n) (by unfold yearAfter; omega)
    (by unfold monthAfter; omega) (by unfold monthAfter; omega)
  have hYear : yearAfter y m (n + 1) = yearAfter y m n + monthAfter m n / 12 := by
    unfold yearAfter monthAfter
    omega
  have hMonth : monthAfter m (n + 1) = monthAfter m n % 12 + 1 := by
    unfold monthAfter
    omega
  unfold firstAfter
  rw [hYear, hMonth, h]

private theorem first_after_mono (y m n k : Nat) (hY : 0 < y) :
    firstAfter y m n + 28 * k ≤ firstAfter y m (n + k) := by
  induction k with
  | zero => simp
  | succ k ih =>
    have h := first_after_succ y m (n + k) hY
    have hB := (days_in_month_bounds (yearAfter y m (n + k)) (m := monthAfter m (n + k))
      (by unfold monthAfter; omega) (by unfold monthAfter; omega)).1
    rw [← Nat.add_assoc, h]
    omega

private theorem first_after_upper (y m n : Nat) (hY : 0 < y) :
    firstAfter y m n ≤ firstAfter y m 0 + 31 * n := by
  induction n with
  | zero => simp
  | succ n ih =>
    have h := first_after_succ y m n hY
    have hB := (days_in_month_bounds (yearAfter y m n) (m := monthAfter m n)
      (by unfold monthAfter; omega) (by unfold monthAfter; omega)).2
    omega

/-- Six months from the first of a month are at least 181 days, plus what a shorter last month can take off. -/
private theorem six_months_from_the_first (y : Nat) {m : Nat} (hY : 0 < y) (h1 : 1 ≤ m) (h2 : m ≤ 12) :
    firstAfter y m 0 + 181 + daysInMonth y m ≤
      firstAfter y m 6 + min (daysInMonth y m) (daysInMonth (yearAfter y m 6) (monthAfter m 6)) := by
  have s0 := first_after_succ y m 0 hY
  have s1 := first_after_succ y m 1 hY
  have s2 := first_after_succ y m 2 hY
  have s3 := first_after_succ y m 3 hY
  have s4 := first_after_succ y m 4 hY
  have s5 := first_after_succ y m 5 hY
  have feb := fun z => days_in_month_bounds z (m := 2) (by omega) (by omega)
  have f0 := feb y
  have f1 := feb (y + 1)
  rcases month_cases h1 h2 with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    simp only [yearAfter, monthAfter] at s0 s1 s2 s3 s4 s5 ⊢ <;>
    simp [daysInMonth] at s0 s1 s2 s3 s4 s5 f0 f1 ⊢ <;>
    omega

private theorem day_number_from_the_first (y m d : Nat) (hD : 1 ≤ d) :
    toDayNum { year := y, month := m, day := d } = toDayNum { year := y, month := m, day := 1 } + (d - 1) := by
  simp only [toDayNum]
  omega

private theorem earlier_date_has_a_smaller_day_number (a b : YMD) (hYear : 0 < a.year)
    (hA : ValidYMD a) (hB : ValidYMD b) (hKey : a.toKey < b.toKey) : toDayNum a < toDayNum b := by
  rcases a with ⟨y₁, m₁, d₁⟩
  rcases b with ⟨y₂, m₂, d₂⟩
  obtain ⟨a1, a2, a3, a4⟩ := hA
  obtain ⟨b1, b2, b3, b4⟩ := hB
  dsimp only at hYear a1 a2 a3 a4 b1 b2 b3 b4
  have hLen₁ := days_in_month_bounds y₁ a1 a2
  have hLen₂ := days_in_month_bounds y₂ b1 b2
  simp only [YMD.toKey] at hKey
  rw [day_number_from_the_first y₁ m₁ d₁ a3, day_number_from_the_first y₂ m₂ d₂ b3]
  by_cases hSame : y₁ = y₂ ∧ m₁ = m₂
  · obtain ⟨rfl, rfl⟩ := hSame
    omega
  · have hMonths : 12 * y₁ + m₁ < 12 * y₂ + m₂ := by omega
    obtain ⟨k, hK⟩ : ∃ k, 12 * y₂ + m₂ = 12 * y₁ + m₁ + 1 + k := ⟨12 * y₂ + m₂ - (12 * y₁ + m₁ + 1), by omega⟩
    have hFirst₁ : firstAfter y₁ m₁ 0 = toDayNum { year := y₁, month := m₁, day := 1 } := by
      have hy : yearAfter y₁ m₁ 0 = y₁ := by unfold yearAfter; omega
      have hm : monthAfter m₁ 0 = m₁ := by unfold monthAfter; omega
      rw [firstAfter, hy, hm]
    have hFirst₂ : firstAfter y₁ m₁ (1 + k) = toDayNum { year := y₂, month := m₂, day := 1 } := by
      have hy : yearAfter y₁ m₁ (1 + k) = y₂ := by unfold yearAfter; omega
      have hm : monthAfter m₁ (1 + k) = m₂ := by unfold monthAfter; omega
      rw [firstAfter, hy, hm]
    have hNext := first_after_succ y₁ m₁ 0 hYear
    have hy : yearAfter y₁ m₁ 0 = y₁ := by unfold yearAfter; omega
    have hm : monthAfter m₁ 0 = m₁ := by unfold monthAfter; omega
    rw [hy, hm] at hNext
    have hMono := first_after_mono y₁ m₁ 1 k hYear
    simp only [Nat.zero_add] at hNext
    omega

/--
  The cutoffs compare `YYYYMMDD` keys and the stay periods compare day numbers. For real dates (from year 1) the two
  always agree on which date is earlier.
-/
theorem date_keys_and_day_numbers_have_the_same_order
    (a b : YMD) (hYearA : 0 < a.year) (hYearB : 0 < b.year) (hA : ValidYMD a) (hB : ValidYMD b) :
    a.toKey < b.toKey ↔ toDayNum a < toDayNum b := by
  refine ⟨earlier_date_has_a_smaller_day_number a b hYearA hA hB, fun h => ?_⟩
  apply Nat.lt_of_not_le
  intro hKey
  rcases Nat.lt_or_eq_of_le hKey with hLt | hEq
  · have := earlier_date_has_a_smaller_day_number b a hYearB hB hA hLt
    omega
  · have hSame : a = b := by
      rcases a with ⟨y₁, m₁, d₁⟩
      rcases b with ⟨y₂, m₂, d₂⟩
      obtain ⟨a1, a2, a3, a4⟩ := hA
      obtain ⟨b1, b2, b3, b4⟩ := hB
      dsimp only at a1 a2 a3 a4 b1 b2 b3 b4
      have hLen₁ := days_in_month_bounds y₁ a1 a2
      have hLen₂ := days_in_month_bounds y₂ b1 b2
      simp only [YMD.toKey] at hEq
      have hy : y₁ = y₂ := by omega
      have hm : m₁ = m₂ := by omega
      have hd : d₁ = d₂ := by omega
      rw [hy, hm, hd]
    subst hSame
    omega

/--
  The regulation counts days, but a visa can state its period in months. For every start date, moving `n` calendar
  months on in one step (to the last day of the month if it is too short) is more than 180 days exactly when `n` is
  at least 6. This is a fact about the calendar. It supports the six-month line in `RelevantPeriod.isLong`, which
  ImmD's Table 3 also uses.
-/
theorem six_month_line_matches_180_days_from_every_start_date
    (start : YMD) (n : Nat) (hYear : 0 < start.year) (hValid : ValidYMD start) :
    longPeriodMinMonths ≤ n ↔ shortPeriodMaxDays < daysAfter start (addCalendarMonthsClamped start n) := by
  obtain ⟨hM1, hM2, hD1, hD2⟩ := hValid
  rcases start with ⟨y, m, d⟩
  dsimp only at hYear hM1 hM2 hD1 hD2
  have hTarget := days_in_month_bounds (yearAfter y m n) (m := monthAfter m n)
    (by unfold monthAfter; omega) (by unfold monthAfter; omega)
  have hStart : toDayNum { year := y, month := m, day := d } = firstAfter y m 0 + (d - 1) := by
    rw [day_number_from_the_first y m d hD1]
    have hy : yearAfter y m 0 = y := by unfold yearAfter; omega
    have hm : monthAfter m 0 = m := by unfold monthAfter; omega
    rw [firstAfter, hy, hm]
  have hEnd : toDayNum (addCalendarMonthsClamped { year := y, month := m, day := d } n) =
      firstAfter y m n + (min d (daysInMonth (yearAfter y m n) (monthAfter m n)) - 1) := by
    rw [firstAfter, ← day_number_from_the_first _ _ _ (by omega)]
    rfl
  have hLen := days_in_month_bounds y hM1 hM2
  simp only [daysAfter, longPeriodMinMonths, shortPeriodMaxDays, hStart, hEnd]
  constructor
  · intro hN
    have hSix := six_months_from_the_first y hYear hM1 hM2
    by_cases h6 : n = 6
    · subst h6
      omega
    · have hMono := first_after_mono y m 6 (n - 6) hYear
      rw [Nat.add_sub_cancel' hN] at hMono
      omega
  · intro hDays
    apply Nat.le_of_not_lt
    intro hN
    have hUpper := first_after_upper y m n hYear
    omega

/-! ## Kernel-checked examples -/

/-- One Top Talent Pass Scheme applicant, submitted on 26 February 2025 and paid on 7 September 2025. -/
private def commencementCase (minute : Nat) : SchemeFeeInput :=
  { scheme := .ttps, kind := .ordinaryVisa, submitted := commencementDate, submittedMinute := some minute
    outcome := .approved, paid := some { year := 2025, month := 9, day := 7 } }

/-- At 10:59 the flat HK$230 applies. At 11:00 the same person pays HK$600 to apply and HK$1,300 for 181 days. -/
theorem commencement_minute_example :
    (evalSchemeFees (commencementCase 659)).toOption.map (·.totalFeeCents) = some (hkd 230) ∧
      (evalSchemeFees { commencementCase 660 with fixedPeriod := some 181, fixedUnit := some .days }).toOption.map
        (·.totalFeeCents) = some (hkd 1900) := by
  decide +kernel

/--
  Paid on 1 March 2025, a stay to 28 August is 180 days and a stay to 29 August is 181. A family of three pays
  HK$3,600 for the first and HK$5,700 for the second.
-/
theorem day_180_and_181_family_example :
    [28, 29].map (fun day => (evalSchemeFees
      { scheme := .gep, kind := .changeConditions, submitted := { year := 2025, month := 2, day := 27 }
        outcome := .approved, dependants := 2, paid := some { year := 2025, month := 3, day := 1 }
        lastStay := some { year := 2025, month := 8, day := day } }).toOption.map
          (fun r => (r.period.map (·.length), r.totalFeeCents))) =
      [some (some 180, hkd 3600), some (some 181, hkd 5700)] := by
  decide +kernel

/-! ## CLI subcommand -/

/-- Theorems cited by a Tier 3 receipt (`LEAN_THEOREMS` in the Python plugin). -/
def schemeFeeLeanTheorems : List String := [
  "HKRules.Rules.ImmD.SpecifiedSchemeFees.specified_scheme_application_iff_made_from_commencement",
  "HKRules.Rules.ImmD.SpecifiedSchemeFees.specified_scheme_fee_is_1300_iff_the_period_is_long",
  "HKRules.Rules.ImmD.SpecifiedSchemeFees.fixed_period_is_used_as_stated_and_decides_the_fee",
  "HKRules.Rules.ImmD.SpecifiedSchemeFees.relevant_period_follows_schedule_2_part_1",
  "HKRules.Rules.ImmD.SpecifiedSchemeFees.six_month_line_matches_180_days_from_every_start_date",
  "HKRules.Rules.ImmD.SpecifiedSchemeFees.flat_fee_follows_the_payment_date",
  "HKRules.Rules.ImmD.SpecifiedSchemeFees.unsuccessful_application_pays_only_the_application_fee",
  "HKRules.Rules.ImmD.SpecifiedSchemeFees.total_is_the_same_fees_for_each_applicant"
]

def uncertainFeeWarning : String :=
  "ImmD has not clarified which flat fee applies to earlier applications paid from " ++
    s!"{otherFeeRevision.toISO}. This estimate uses the payment date. Confirm the amount with ImmD."

/-- ASCII digits only: `String.toNat?` alone would also accept `1_000`. -/
private def parseNatStrict (label s : String) : Except String Nat :=
  match (if s.all Char.isDigit then s.toNat? else none) with
  | some n => .ok n
  | none => .error s!"Invalid non-negative integer for {label}: {s}"

/-- `parseISO` ignores spaces around the date. The Python tool does not, so they are rejected here. -/
private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d => if d.toISO == s then .ok d else .error s!"{label} must use YYYY-MM-DD."
  | none => .error s!"Invalid YYYY-MM-DD date for {label}: {s}"

/-- `HH:MM` on the 24-hour clock, as minutes after midnight. -/
private def parseTimeStrict (s : String) : Except String Nat :=
  let bad := Except.error "Use HH:MM for submission_time_hkt, required on the commencement date."
  match s.splitOn ":" with
  | [h, m] =>
    if h.length == 2 && m.length == 2 && h.all Char.isDigit && m.all Char.isDigit then
      match h.toNat?, m.toNat? with
      | some hour, some minute => if hour < 24 && minute < 60 then .ok (hour * 60 + minute) else bad
      | _, _ => bad
    else bad
  | _ => bad

private def parseSlug {α : Type} (label : String) (all : List α) (slug : α → String) (s : String) :
    Except String α :=
  match all.find? fun x => slug x == s with
  | some x => .ok x
  | none => .error s!"Invalid {label}: {s}"

private def parseOpt {α : Type} (parse : String → Except String α) (s : String) : Except String (Option α) :=
  if s == "none" then .ok none else (parse s).map some

/--
  `hk-rules immd-scheme-fees <scheme> <application_type> <submission_date> <submission_time_hkt|none> <outcome>
  <dependants> <payment_date|none> <fixed_period|none> <fixed_unit|none> <last_stay_date|none>
  <original_last_stay_date|none>`. The checks between fields and every calculated field come from `evalSchemeFees`.
  Every argument is read first, so with several malformed fields the CLI may name a different one from Python.
  Python alone adds `fact_provenance` and `lean_theorem_kinds`.
-/
def evalSchemeFeesCli (schemeStr kindStr submittedStr timeStr outcomeStr dependantsStr paidStr periodStr unitStr
    lastStr originalStr : String) : Except String String := do
  let inp : SchemeFeeInput := {
    scheme := ← parseSlug "scheme" Scheme.all Scheme.toSlug schemeStr
    kind := ← parseSlug "application_type" ApplicationType.all ApplicationType.toSlug kindStr
    submitted := ← parseIsoStrict "submission_date" submittedStr
    submittedMinute := ← parseOpt parseTimeStrict timeStr
    outcome := ← parseSlug "outcome" Outcome.all Outcome.toSlug outcomeStr
    dependants := ← parseNatStrict "dependants" dependantsStr
    paid := ← parseOpt (parseIsoStrict "payment_date") paidStr
    fixedPeriod := ← parseOpt (parseNatStrict "fixed_period") periodStr
    fixedUnit := ← parseOpt (parseSlug "fixed_unit" PeriodUnit.all PeriodUnit.toSlug) unitStr
    lastStay := ← parseOpt (parseIsoStrict "last_stay_date") lastStr
    originalLastStay := ← parseOpt (parseIsoStrict "original_last_stay_date") originalStr
  }
  let r ← evalSchemeFees inp
  let period := match r.period with
    | some p =>
      [("period_basis", jStr p.basis.toSlug),
        (if p.inMonths then "relevant_period_months" else "relevant_period_days", jNat p.length)]
    | none => []
  return jObj ([
    ("ok", jBool true),
    ("rule_id", jStr "immd.cap115a.specified_scheme_fees"),
    ("verification_tier", jStr (if r.flatFeeUncertain then "tier1_official_vectors" else "tier3_lean4_proved")),
    ("lean_theorems", jArr (if r.flatFeeUncertain then [] else schemeFeeLeanTheorems.map jStr)),
    ("scheme", jStr inp.scheme.toSlug),
    ("application_type", jStr inp.kind.toSlug),
    ("submission_date", jStr inp.submitted.toISO),
    ("outcome", jStr inp.outcome.toSlug),
    ("specified_scheme_application", jBool r.specified),
    ("issuance_band", jStr r.issuanceBand)] ++ period ++ [
    ("applicant_count", jNat r.applicantCount),
    ("application_fee_per_person_cents", jNat r.applicationFeePerPersonCents),
    ("issuance_fee_per_person_cents", jNat r.issuanceFeePerPersonCents),
    ("total_application_fee_cents", jNat r.totalApplicationFeeCents),
    ("total_issuance_fee_cents", jNat r.totalIssuanceFeeCents),
    ("total_fee_cents", jNat r.totalFeeCents)] ++
    (if inp.submittedMinute.isSome then [("submission_time_hkt", jStr timeStr)] else []) ++
    (match inp.paid with
      | some d => [("payment_date", jStr d.toISO)]
      | none => []) ++
    (if r.flatFeeUncertain then [("stale_weight_warning", jStr uncertainFeeWarning)] else []))

private def runSchemeFeesCli (args : List String) : IO UInt32 := do
  match args with
  | [scheme, kind, submitted, time, outcome, dependants, paid, period, unit, last, original] =>
    match evalSchemeFeesCli scheme kind submitted time outcome dependants paid period unit last original with
    | .ok out =>
      IO.println out
      return 0
    | .error err =>
      IO.println (jObj [("ok", jBool false), ("error", jStr err)])
      return 1
  | _ =>
    IO.eprintln "Usage: hk-rules immd-scheme-fees <scheme> <application_type> <submission_date> <submission_time_hkt|none> <outcome> <dependants> <payment_date|none> <fixed_period|none> <fixed_unit|none> <last_stay_date|none> <original_last_stay_date|none>"
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("immd-scheme-fees", runSchemeFeesCli)
]

end HKRules.Rules.ImmD.SpecifiedSchemeFees
