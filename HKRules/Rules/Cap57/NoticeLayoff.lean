/-
  HKRules.Rules.Cap57.NoticeLayoff
  Clean-room Lean 4.36.0 formalization of both modes of `hk_cap57_notice_layoff_eval` in
  `hk_rules_mcp/rules/cap57_notice_layoff_gates.py` (issue #318):

  1. `termination_notice`: Cap. 57 ss. 5-8A notice of termination & payment in lieu
     - First-month probation free window (s. 6(3)(a), s. 6(3A)(a)), post-first-month probation
       (s. 6(3)(b), s. 6(3A)(b)), continuous & monthly-treated fixed-term contracts
       (s. 5(1)-(3), s. 6(2)(a)-(b)), and non-monthly contracts (s. 6(2)(c)).
     - Month-of-notice sequential counting (s. 6(4)) vs whole-span counting, plus
       Cap. 1 s. 71(1)(a), (b) and (d) holiday/Sunday extensions for day/week notices.
     - Exact rational 12-month (or shorter whole-month) average daily/monthly wages with
       disregarded days/wages (s. 7(1A)-(1D)) and single half-up rounding to the nearest cent.
     - Payment routing across no notice (ss. 7(1A), 8A(1)), short notice (s. 8A(1)),
       exact notice cut short (ss. 7(2), 8A(2)), and longer notice cut short.

  2. `lay_off`: Cap. 57 s. 31E lay-off trigger tests
     - Pay-depends-on-work coverage gate (`not_covered` otherwise).
     - Strict `> 1/2` over 4 consecutive Sunday-to-Saturday weeks and strict `> 1/3` over
       26 consecutive weeks, with exact cross-multiplication and s. 31E(1) full-pay exclusion.
     - Concise Guide (Chapter 11) divergence detection and Tier 1 honesty step-down.

  Zero Mathlib, zero floating-point types, zero axioms.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap57.EoyDeductionsWages
import HKRules.Rules.Statutes.FdhId407

namespace HKRules.Rules.Cap57.NoticeLayoff

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum addDays dayOfWeek)
open HKRules.Rules.Cap57.EoyDeductionsWages (moveOnDayNum moveOnDayNum_ge_raw addMonthsYM referencePeriodMonths)
open HKRules.Rules.Statutes.FdhId407 (monthOfNoticeEnds)

/-! ## Statutory Constants (`facts/cap57_notice_layoff_gates.json`) -/

def averageWagesFrom : YMD := { year := 2007, month := 7, day := 13 }
def layoffSupportedFrom : YMD := { year := 1997, month := 7, day := 1 }

def minimumNoticeDays : Nat := 7
def defaultNoticeMonths : Nat := 1
def probationFreeMonths : Nat := 1
def shortPeriodDays : Nat := 6

def maxCents : Nat := 1000000000000000
def maxWeeks : Nat := 104
def maxDisregardedDays : Nat := 365
def maxUnpaidDays : Nat := 728
def maxNoticeDays : Nat := 366
def maxNoticeWeeks : Nat := 104
def maxNoticeMonths : Nat := 24

def ruleIdNotice : String := "labour.cap57.termination_notice"
def ruleIdLayoff : String := "labour.cap57.lay_off"

def noticeLeanTheorems : List String := [
  "HKRules.Rules.Cap57.NoticeLayoff.notice_first_month_probation_zero",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_post_probation_days_floor",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_monthly_contract_days_floor",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_no_term_default_or_none_set",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_ends_non_months_exact",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_extended_end_ge_ends",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_nearest_half_up_bounds",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_nearest_monotone",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_payment_short_gives_full_and_note",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_payment_exact_proper_gives_proportion",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_payment_longer_cut_short_gives_none_and_note",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_tier_stepdown_honesty"
]

def layoffLeanTheorems : List String := [
  "HKRules.Rules.Cap57.NoticeLayoff.layoff_not_covered_when_pay_independent",
  "HKRules.Rules.Cap57.NoticeLayoff.layoff_all_paid_in_full_zero_counted",
  "HKRules.Rules.Cap57.NoticeLayoff.layoff_strict_threshold_iff",
  "HKRules.Rules.Cap57.NoticeLayoff.layoff_four_week_exact_half_not_over",
  "HKRules.Rules.Cap57.NoticeLayoff.layoff_twenty_six_week_exact_third_not_over",
  "HKRules.Rules.Cap57.NoticeLayoff.layoff_under_26_weeks_no_26_test",
  "HKRules.Rules.Cap57.NoticeLayoff.layoff_result_laid_off_iff_relevant_date",
  "HKRules.Rules.Cap57.NoticeLayoff.layoff_guide_diff_iff_tier1",
  "HKRules.Rules.Cap57.NoticeLayoff.notice_tier_stepdown_honesty"
]

/-! ## Domain Types -/

inductive NoticeUnit where
  | days
  | weeks
  | months
  deriving Repr, DecidableEq

def NoticeUnit.toSlug : NoticeUnit → String
  | .days => "days"
  | .weeks => "weeks"
  | .months => "months"

def NoticeUnit.maxVal : NoticeUnit → Nat
  | .days => maxNoticeDays
  | .weeks => maxNoticeWeeks
  | .months => maxNoticeMonths

def NoticeUnit.daysPerUnit : NoticeUnit → Nat
  | .weeks => 7
  | _ => 1

inductive ContractTerm where
  | openEnded
  | fixedTerm
  | fixedTermTreatedAsMonthly
  deriving Repr, DecidableEq

def ContractTerm.toSlug : ContractTerm → String
  | .openEnded => "open_ended"
  | .fixedTerm => "fixed_term"
  | .fixedTermTreatedAsMonthly => "fixed_term_treated_as_monthly"

def tierForScopeNote (hasNote : Bool) : VerificationTier :=
  if hasNote then .tier1OfficialVectors else .tier3Lean4Proved

/-! ## Notice Length & Calendar Helpers -/

structure RequiredNotice where
  length? : Option Nat
  unit? : Option NoticeUnit
  sectionStr : String
  basis : String
  notes : List String
  deriving Repr, DecidableEq

def isMonthlyContract (continuous : Bool) (term : ContractTerm) : Bool :=
  (term == .fixedTermTreatedAsMonthly) || (continuous && (term == .openEnded))

def requiredNotice
    (continuous probation free : Bool)
    (agreed? : Option (Nat × NoticeUnit))
    (term : ContractTerm) : RequiredNotice :=
  let monthly := isMonthlyContract continuous term
  if free then
    {
      length? := some 0
      unit? := some .days
      sectionStr := if agreed?.isNone then "6(3)(a)" else "6(3A)(a)"
      basis := "first_month_of_probation"
      notes := []
    }
  else
    match agreed? with
    | some (agreed, unit) =>
      let sec := if probation then "6(3A)(b)" else if monthly then "6(2)(b)" else "6(2)(c)"
      if (probation || continuous || monthly) && (unit == .days) && decide (agreed < minimumNoticeDays) then
        let notes :=
          if agreed > 0 || probation then []
          else
            let alt := if monthly then "the notice is 1 month." else "the Ordinance does not set one."
            ["The contract says that no notice is needed. This treats that as an agreed period of 0 days, so the 7-day minimum applies. If it counts as no agreed length, " ++ alt]
        {
          length? := some minimumNoticeDays
          unit? := some .days
          sectionStr := sec
          basis := "statutory_minimum"
          notes := notes
        }
      else
        {
          length? := some agreed
          unit? := some unit
          sectionStr := sec
          basis := "contract"
          notes := []
        }
    | none =>
      if probation then
        {
          length? := some minimumNoticeDays
          unit? := some .days
          sectionStr := "6(3)(b)"
          basis := "statutory_minimum"
          notes := []
        }
      else if monthly then
        {
          length? := some defaultNoticeMonths
          unit? := some .months
          sectionStr := "6(2)(a)"
          basis := "statutory_default"
          notes := []
        }
      else
        let why :=
          "The one-month default is for contracts that count as running from month to month (s. 5). " ++
          (if term == .fixedTerm then "This fixed term does not."
           else "Without a continuous contract, only some fixed terms do: see contract_term.")
        {
          length? := none
          unit? := none
          sectionStr := "6(2)(c)"
          basis := "none_set"
          notes := [why ++ " The contract does not give a length, and neither does the Ordinance. The common law may require reasonable notice, or may not allow notice at all."]
        }

def monthOfNoticeSeq (noticeDt : YMD) (length : Nat) : YMD :=
  let start := fromDayNum (toDayNum noticeDt - 1)
  Nat.rec start (fun _ prev => monthOfNoticeEnds (fromDayNum (toDayNum prev + 1))) length

def monthsTogetherEnd (noticeDt : YMD) (length : Nat) : YMD :=
  let (year, month) := addMonthsYM noticeDt.year noticeDt.month length
  let last := daysInMonth year month
  let toMonthEnd := decide (noticeDt.day > last) || (noticeDt.day == daysInMonth noticeDt.year noticeDt.month)
  if toMonthEnd then
    { year := year, month := month, day := last }
  else
    fromDayNum (toDayNum { year := year, month := month, day := noticeDt.day } - 1)

def noticeEnds (noticeDt : YMD) (length : Nat) (unit : NoticeUnit) : YMD × YMD :=
  match unit with
  | .months => (monthOfNoticeSeq noticeDt length, monthsTogetherEnd noticeDt length)
  | .days =>
    let e := addDays noticeDt length
    (e, e)
  | .weeks =>
    let e := addDays noticeDt (length * 7)
    (e, e)

def extendedEndDayNum (closed : List Nat) (givenDay endsDay : Nat) : Nat :=
  let span := endsDay - givenDay
  if span > shortPeriodDays then
    moveOnDayNum closed endsDay
  else
    Nat.rec givenDay (fun _ cur => moveOnDayNum closed (cur + 1)) span

def extendedEnd (noticeDt ends : YMD) (closed : List Nat) : YMD :=
  fromDayNum (extendedEndDayNum closed (toDayNum noticeDt) (toDayNum ends))

/-! ## Exact Rounding & Payment Computation -/

/-- Single half-up rounding to nearest integer cent: `(2 * num + den) / (2 * den)`. -/
def nearest (num den : Nat) : Nat :=
  (2 * num + den) / (2 * den)

structure PaymentOutcome where
  amount? : Option Nat
  paymentSection : String
  inProportion? : Option Nat
  note? : Option String
  deriving Repr, DecidableEq

def computePayment
    (noticeDt ends left : YMD)
    (stated? : Option YMD)
    (count per paid : Nat)
    (isMonths : Bool) : PaymentOutcome :=
  let inFull := nearest (count * paid) per
  let days := (toDayNum ends - toDayNum noticeDt) + (if isMonths then 1 else 0)
  let inProportion := nearest (count * paid * (toDayNum ends - toDayNum left)) (per * days)
  match stated? with
  | none =>
    { amount? := some inFull, paymentSection := "7(1A) and 8A(1)", inProportion? := none, note? := none }
  | some stated =>
    if stated.toKey < ends.toKey then
      {
        amount? := some inFull
        paymentSection := "8A(1)"
        inProportion? := some inProportion
        note? := some "The notice was shorter than required, so this gives the payment for no notice at all. Sections 7(2) and 8A(2), which take off the time served, only apply after proper notice. No decision was found on this, so the amount in proportion to the time not served is also given. That one may fit if the letter also offered pay for the rest of the required notice: the Labour Department's sample letters for foreign domestic helpers have a line for days of notice and another for days of pay."
      }
    else if stated.toKey == ends.toKey then
      { amount? := some inProportion, paymentSection := "7(2) and 8A(2)", inProportion? := none, note? := none }
    else
      {
        amount? := none
        paymentSection := "7(2) and 8A(2)"
        inProportion? := none
        note? := some s!"The notice was longer than required, and the employment ended before it did. If the side that gave notice ended it early, a payment is due for the rest of the notice, but the Ordinance does not say how to work it out in proportion to the payment for the required notice. If only the required notice was meant, use {ends.toISO} as notice_ends_on."
      }

/-! ## Mode 1: Termination Notice Evaluator & JSON Encoder -/

structure NoticeInput where
  hired : YMD
  given : YMD
  stated? : Option YMD
  lastDay? : Option YMD
  onProbation : Bool
  hasContinuousContract : Bool
  agreedLength? : Option Nat
  agreedUnit? : Option NoticeUnit
  contractTerm? : Option ContractTerm
  avgDaily? : Option Nat
  avgMonthly? : Option Nat
  refWages? : Option Nat
  refStart? : Option YMD
  refEnd? : Option YMD
  disDays? : Option Nat
  disWages? : Option Nat
  unpaidDays? : Option Nat
  holidays : List YMD
  deriving Repr

private def formatExpectedPeriods (periods : List ((YMD × YMD) × Option Nat)) : String :=
  if periods.isEmpty then "none before notice_date"
  else String.intercalate " or " (periods.map (fun ((a, b), _) => s!"{a.toISO} to {b.toISO}"))

private def resolveWages (inp : NoticeInput) (unit : NoticeUnit) : Except String (Option (Nat × Nat)) := do
  let isMonths := unit == .months
  let hasAvg := inp.avgDaily?.isSome || inp.avgMonthly?.isSome
  let hasRefFields := inp.refStart?.isSome || inp.refEnd?.isSome || inp.disDays?.isSome || inp.disWages?.isSome
  let wanted := if isMonths then "average_monthly_wages_cents" else "average_daily_wages_cents"
  if hasAvg then
    if (inp.avgDaily?.isSome && inp.avgMonthly?.isSome) || inp.refWages?.isSome || hasRefFields then
      throw "Supply one average or the reference wages, not both."
    match (if isMonths then inp.avgMonthly? else inp.avgDaily?) with
    | some v => return some (v, 1)
    | none => throw s!"The notice is in {unit.toSlug}, so s. 7(1A) needs {wanted}."
  match inp.refWages? with
  | none =>
    if hasRefFields then
      throw "Reference period fields need reference_wages_cents."
    return none
  | some wages =>
    match inp.refStart?, inp.refEnd? with
    | some rStart, some rEnd =>
      if inp.disDays?.isSome != inp.disWages?.isSome then
        throw "disregarded_days and disregarded_wages_cents go together."
      let periods := referencePeriodMonths inp.hired inp.given
      match periods.find? (fun ((a, b), _) => a == rStart && b == rEnd) with
      | none =>
        throw s!"The reference period does not fit notice_date. Expected: {formatExpectedPeriods periods}."
      | some (_, months?) =>
        let days := toDayNum rEnd - toDayNum rStart + 1
        let offWages := inp.disWages?.getD 0
        let offDays := inp.disDays?.getD 0
        if offDays ≥ days || offWages > wages || (offWages > 0 && offDays == 0) then
          throw "The disregarded days and wages must be part of the reference period."
        if !isMonths then
          return some (wages - offWages, days - offDays)
        match months? with
        | none =>
          throw "The reference period is not clearly a whole number of calendar months, and neither the Ordinance nor the Concise Guide says how to count the rest. Supply average_monthly_wages_cents instead."
        | some months =>
          return some ((wages - offWages) * days, months * (days - offDays))
    | _, _ =>
      throw "reference_wages_cents needs reference_period_start and reference_period_end."

private def jOptNat : Option Nat → String
  | some n => jNat n
  | none => "null"

private def jOptStr : Option String → String
  | some s => jStr s
  | none => "null"

def evalTerminationNotice (inp : NoticeInput) : Except String String := do
  if inp.lastDay?.isSome && inp.stated?.isNone then
    throw "last_day needs notice_ends_on. If no notice was given, omit both: notice_date is the last day."
  let left := inp.lastDay?.getD (inp.stated?.getD inp.given)
  if inp.given.toKey < averageWagesFrom.toKey then
    throw "notice_date before 2007-07-13 is not supported."
  let upper := inp.stated?.getD left
  if !(inp.hired.toKey ≤ inp.given.toKey && inp.given.toKey ≤ left.toKey && left.toKey ≤ upper.toKey) then
    throw "The dates must be in this order: employment_start_date, notice_date, last_day, notice_ends_on."
  if inp.agreedLength?.isSome != inp.agreedUnit?.isSome then
    throw "Supply agreed_notice_length and agreed_notice_unit together."
  let agreed? ←
    match inp.agreedLength?, inp.agreedUnit? with
    | some len, some unit =>
      let minLen := if unit == .days then 0 else 1
      if len < minLen || len > unit.maxVal then
        throw s!"agreed_notice_length out of range ({minLen}..{unit.maxVal})."
      pure (some (len, unit))
    | _, _ => pure none
  let term := inp.contractTerm?.getD .openEnded
  let freeUntil := monthOfNoticeSeq inp.hired probationFreeMonths
  let free := inp.onProbation && decide (left.toKey ≤ freeUntil.toKey)
  let req := requiredNotice inp.hasContinuousContract inp.onProbation free agreed? term
  let mut notes := req.notes
  if inp.onProbation && decide (inp.given.toKey ≤ freeUntil.toKey) && decide (freeUntil.toKey < left.toKey) then
    notes := notes ++ ["Notice was given in the first month of probation, but the contract ends after that month. This requires the notice for a contract ended after the first month. If s. 6(3) and (3A) look to the day of the notice, none is needed."]
  let protectionNote := "Except under s. 9, an employer may not dismiss an employee who has given notice of pregnancy (s. 15, with another exception in the first 12 weeks of probation) or on a paid sickness day (s. 33(4B)). Other limits may apply."
  let showTermNote : Bool :=
    match req.unit?, req.length? with
    | some u, some len =>
      inp.contractTerm?.isNone && ((req.basis == "statutory_default") || (req.sectionStr == "6(2)(c)" && u == .days && decide (len < minimumNoticeDays)))
    | _, _ => inp.contractTerm?.isNone && (req.basis == "statutory_default")
  let baseFields : List (String × String) := [
    ("rule_id", jStr ruleIdNotice),
    ("section", jStr req.sectionStr),
    ("notice_basis", jStr req.basis),
    ("required_notice_length", jOptNat req.length?),
    ("required_notice_unit", jOptStr (req.unit?.map NoticeUnit.toSlug))
  ] ++
    (if inp.onProbation then [("first_month_of_probation_ends", jStr freeUntil.toISO)] else []) ++
    (if showTermNote then [("term_note", jStr "Assumes no fixed term. A fixed term may need different notice: see contract_term.")] else []) ++
    [("protection_note", jStr protectionNote)]
  match req.length?, req.unit? with
  | none, _ | _, none =>
    let hasNote := !notes.isEmpty
    let tier := tierForScopeNote hasNote
    let thms := if hasNote then [] else noticeLeanTheorems
    return jObj ([
      ("ok", jBool true),
      ("mode", jStr "termination_notice"),
      ("verification_tier", jStr tier.toSlug),
      ("lean_theorems", jArr (thms.map jStr))
    ] ++
      (if hasNote then [("verification_scope_note", jStr (String.intercalate " " notes))] else []) ++
      baseFields ++ [
        ("payment_note", jStr "No payment is worked out, because the Ordinance does not give the length.")
      ])
  | some length, some unit =>
    let (ends, together) := noticeEnds inp.given length unit
    let isMonths := unit == .months
    let mut extra : List (String × String) := [("earliest_last_day_with_notice", jStr ends.toISO)]
    if ends != together then
      let secondMsg :=
        match inp.stated? with
        | some s =>
          if s.toKey ≥ together.toKey && s.toKey < ends.toKey then
            " On that second count, the notice given is long enough" ++ (if left == s then " and nothing is due." else ".")
          else ""
        | none => ""
      notes := notes ++ [s!"This counts each month of notice in turn (s. 6(4)), which gives the later date. Counted together, the notice ends on {together.toISO}. The Ordinance does not say how to count several months." ++ secondMsg]
    let short := decide ((toDayNum ends - toDayNum inp.given) ≤ shortPeriodDays)
    if length > 0 && !isMonths then
      let closed := inp.holidays.map toDayNum
      let extended := extendedEnd inp.given ends closed
      let moved := fromDayNum (moveOnDayNum closed (toDayNum ends))
      if extended != ends then
        extra := extra ++ [("last_day_if_extended", jStr extended.toISO)]
        let needNote :=
          match inp.stated? with
          | none => true
          | some s => decide (s.toKey < extended.toKey) || decide (left.toKey < s.toKey)
        if needNote then
          let (why, doubt, safer, applies) :=
            if short then
              let w0 := s!"The notice includes a Sunday or another public holiday. Cap. 1 s. 71(1)(d) leaves these days out of a time limit of 6 days or less, so it may extend the notice to {extended.toISO}. It speaks of doing an act within a time, which may not describe a minimum notice."
              if moved != ends then
                let appStr :=
                  match inp.stated? with
                  | some s => if s.toKey < moved.toKey then "either applies" else "s. 71(1)(d) applies"
                  | none => "either applies"
                (w0 ++ s!" Even if it does not apply, s. 71(1)(b) may extend the notice to {moved.toISO}, because {ends.toISO} is itself a Sunday or another public holiday.",
                 "either applies", "latest", appStr)
              else
                (w0, "it applies", "later", "it applies")
            else
              (s!"{ends.toISO} is a Sunday or another public holiday. Cap. 1 s. 71(1)(b) may extend the notice to {extended.toISO}.",
               "it applies", "later", "it applies")
          let tail :=
            match inp.stated? with
            | some s =>
              if s.toKey ≥ ends.toKey && s.toKey < extended.toKey then
                s!" If {applies}, the notice given is too short, and the payment for no notice may be due (s. 8A(1))."
              else ""
            | none => ""
          notes := notes ++ [s!"{why} No decision was found on whether {doubt} here, so the {safer} day is safer." ++ tail]
    if length > 0 then
      let noticeNote :=
        (if isMonths then "A month includes the day notice is given (s. 6(4)). "
         else "The day notice is given is not counted (Cap. 1 s. 71(1)(a)). A gale or black rainstorm warning on " ++
              (if short then "any day of the notice may also extend it (s. 71(1)(d)). "
               else "the last day may also extend the notice (s. 71(1)(b)). ")) ++
        "Annual leave does not count towards notice given by the employer (s. 6(2A)), but an employee who resigns may take statutory annual leave during it (Kao, Lee & Yip v Lau Wing, FACV 7/2008). Maternity leave does not count either (s. 6(2B)); that case did not deal with it."
      let noNoticeNote := "No notice is needed for summary dismissal (s. 9), or if the employee leaves under s. 10 or while suspended (s. 11(2)). Either side may waive notice or payment when notice is due (s. 8(a)). An employee who leaves over wages more than one month late is owed the payment for no notice (s. 10A)."
      extra := extra ++ [("notice_note", jStr noticeNote), ("no_notice_note", jStr noNoticeNote)]
    let (due, statedFields) :=
      match inp.stated? with
      | none => (decide (length > 0), if length == 0 then [("payment_due", jBool false)] else [])
      | some s =>
        let enough := decide (s.toKey ≥ ends.toKey)
        let d := decide (length > 0) && !(enough && left == s)
        let daysShort := if ends.toKey > s.toKey then toDayNum ends - toDayNum s else 0
        let daysEarly := toDayNum s - toDayNum left
        (d, [
          ("notice_ends_on", jStr s.toISO),
          ("last_day", jStr left.toISO),
          ("notice_is_long_enough", jBool enough),
          ("days_short", jNat daysShort),
          ("days_left_early", jNat daysEarly),
          ("payment_due", jBool d)
        ])
    let wages? ← if length > 0 then resolveWages inp unit else pure none
    let payFields ←
      match wages? with
      | none =>
        if inp.unpaidDays?.isSome && length > 0 then
          throw "unpaid_days_in_notice needs wages."
        pure (if due then [] else [("payment_instead_of_notice_cents", jNat 0)])
      | some (count, per) =>
        let (paid, paidFields) ←
          if isMonths then
            if inp.unpaidDays?.isSome then
              throw "unpaid_days_in_notice is only for notice in days or weeks."
            pure (length, [])
          else
            match inp.unpaidDays? with
            | none => throw "Notice in days or weeks needs unpaid_days_in_notice: 0 if every day would be paid (s. 7(1A)(a))."
            | some unpaid =>
              let whole := length * unit.daysPerUnit
              if unpaid > whole then
                throw s!"unpaid_days_in_notice out of range (0..{whole})."
              pure (whole - unpaid, [("paid_days_in_notice", jNat (whole - unpaid))])
        let avgKey := if isMonths then "average_monthly_wages_cents" else "average_daily_wages_cents"
        let avgFields := paidFields ++ [(avgKey, jNat (nearest count per))] ++
          (if isMonths && inp.disDays?.getD 0 > 0 then [
            ("average_note", jStr "The months are not rounded. Example 4 in Appendix 1 of the Concise Guide rounds them to one decimal place, which gives a slightly different average.")
          ] else [])
        if !due then
          pure (avgFields ++ [("payment_instead_of_notice_cents", jNat 0)])
        else
          let pay := computePayment inp.given ends left inp.stated? count per paid isMonths
          match pay.note? with
          | some n => notes := notes ++ [n]
          | none => pure ()
          let pNote :=
            (if inp.stated?.isNone then "This is the payment if no notice is given. " else "") ++
            "Paid by the side that ends the contract to the other." ++
            (if pay.amount?.isSome then " Worked out exactly and rounded once, to the nearest cent. The Ordinance does not say how to round." else "")
          pure (avgFields ++
            (match pay.inProportion? with
             | some p => [("payment_if_in_proportion_cents", jNat p)]
             | none => []) ++
            [
              ("payment_instead_of_notice_cents", jOptNat pay.amount?),
              ("payment_section", jStr pay.paymentSection),
              ("payment_note", jStr pNote)
            ])
    let hasNote := !notes.isEmpty
    let tier := tierForScopeNote hasNote
    let thms := if hasNote then [] else noticeLeanTheorems
    return jObj ([
      ("ok", jBool true),
      ("mode", jStr "termination_notice"),
      ("verification_tier", jStr tier.toSlug),
      ("lean_theorems", jArr (thms.map jStr))
    ] ++
      (if hasNote then [("verification_scope_note", jStr (String.intercalate " " notes))] else []) ++
      baseFields ++ extra ++ statedFields ++ payFields)

/-! ## Mode 2: Lay-Off (Cap. 57 s. 31E) -/

structure WeekRow where
  normal : Nat
  idle : Nat
  inFull : Nat
  inPart : Nat
  deriving Repr, DecidableEq

structure LayoffWindow where
  over : Bool
  normal : Nat
  counted : Nat
  beginDay : YMD
  endDay : YMD
  idle : Nat
  deriving Repr, DecidableEq

structure LayoffTestResult where
  weeks : Nat
  top : Nat
  bottom : Nat
  periodsTested : Nat
  shown? : Option LayoffWindow
  overEndDays : List YMD
  guideOverEndDays : List YMD
  deriving Repr, DecidableEq

def windowCountedDays (idle inFull : Nat) : Nat :=
  if inFull == idle then 0 else idle

def isWindowOver (normal counted top bottom : Nat) : Bool :=
  decide (counted * bottom > normal * top)

private def sumWeeks : List WeekRow → WeekRow
  | [] => { normal := 0, idle := 0, inFull := 0, inPart := 0 }
  | r :: rs =>
    let rest := sumWeeks rs
    {
      normal := r.normal + rest.normal
      idle := r.idle + rest.idle
      inFull := r.inFull + rest.inFull
      inPart := r.inPart + rest.inPart
    }

private def evalLayoffWindows (first : YMD) (rows : List WeekRow) (size top bottom : Nat) :
    List LayoffWindow × List YMD × List YMD :=
  if rows.length < size then ([], [], [])
  else
    let count := rows.length - size + 1
    let rec loop (i : Nat) (ws : List LayoffWindow) (ov gov : List YMD) :
        List LayoffWindow × List YMD × List YMD :=
      if i ≥ count then (ws.reverse, ov.reverse, gov.reverse)
      else
        let slice := (rows.drop i).take size
        let tot := sumWeeks slice
        let b := addDays first (7 * i)
        let e := addDays b (7 * size - 1)
        let counted := windowCountedDays tot.idle tot.inFull
        let over := isWindowOver tot.normal counted top bottom
        let guideOver := isWindowOver tot.normal (tot.idle - tot.inFull - tot.inPart) top bottom
        let w : LayoffWindow := { over := over, normal := tot.normal, counted := counted, beginDay := b, endDay := e, idle := tot.idle }
        loop (i + 1) (w :: ws) (if over then e :: ov else ov) (if guideOver then e :: gov else gov)
    loop 0 [] [] []

private def pickShownWindow : List LayoffWindow → Option LayoffWindow
  | [] => none
  | w :: ws =>
    match (w :: ws).find? (fun x => x.over) with
    | some hit => some hit
    | none =>
      some (ws.foldl (fun best cur =>
        let bestDen := max best.normal 1
        let curDen := max cur.normal 1
        if cur.counted * bestDen > best.counted * curDen then cur else best) w)

private def evalLayoffTest (first : YMD) (rows : List WeekRow) (size top bottom : Nat) : LayoffTestResult :=
  let (ws, ov, gov) := evalLayoffWindows first rows size top bottom
  {
    weeks := size
    top := top
    bottom := bottom
    periodsTested := ws.length
    shown? := pickShownWindow ws
    overEndDays := ov
    guideOverEndDays := gov
  }

private def insertSortedUniqueYmd (d : YMD) : List YMD → List YMD
  | [] => [d]
  | x :: xs =>
    if d.toKey < x.toKey then d :: x :: xs
    else if d.toKey == x.toKey then x :: xs
    else x :: insertSortedUniqueYmd d xs

private def sortUniqueYmd (ds : List YMD) : List YMD :=
  ds.foldl (fun acc d => insertSortedUniqueYmd d acc) []

structure LayoffResult where
  result : String
  tests : List LayoffTestResult
  hasGuideDiffNote : Bool
  guideResult? : Option String
  firstRelevantDate? : Option YMD
  lastRelevantDate? : Option YMD
  showWeeksNote : Bool
  verificationTier : VerificationTier
  deriving Repr, DecidableEq

def evalLayoffCore (first : YMD) (rows : List WeekRow) (payDependsOnWork : Bool) : LayoffResult :=
  if !payDependsOnWork then
    {
      result := "not_covered"
      tests := []
      hasGuideDiffNote := false
      guideResult? := none
      firstRelevantDate? := none
      lastRelevantDate? := none
      showWeeksNote := false
      verificationTier := .tier3Lean4Proved
    }
  else
    let t4 := evalLayoffTest first rows 4 1 2
    let t26 := evalLayoffTest first rows 26 1 3
    let tests := [t4, t26]
    let overEq := (t4.overEndDays == t4.guideOverEndDays) && (t26.overEndDays == t26.guideOverEndDays)
    let hasNote := !overEq
    let ends := sortUniqueYmd (t4.overEndDays ++ t26.overEndDays)
    let guideHasHit := !t4.guideOverEndDays.isEmpty || !t26.guideOverEndDays.isEmpty
    let tested26 := t26.periodsTested > 0
    let neither := if tested26 then "limits_not_exceeded" else "four_week_limit_not_exceeded"
    let res := if !ends.isEmpty then "laid_off" else neither
    let guideRes? := if hasNote then some (if guideHasHit then "laid_off" else neither) else none
    {
      result := res
      tests := tests
      hasGuideDiffNote := hasNote
      guideResult? := guideRes?
      firstRelevantDate? := ends.head?
      lastRelevantDate? := ends.getLast?
      showWeeksNote := ends.isEmpty && !tested26
      verificationTier := tierForScopeNote hasNote
    }

private def encodeLayoffTest (t : LayoffTestResult) : String :=
  let base : List (String × String) := [
    ("weeks", jNat t.weeks),
    ("limit", jStr s!"more than {t.top}/{t.bottom}"),
    ("periods_tested", jNat t.periodsTested)
  ]
  match t.shown? with
  | none => jObj (base ++ [("over_limit", "null")])
  | some w =>
    let paidFields :=
      if w.idle > w.counted then
        [("paid_note", jStr "All of the days without work were paid in full, so they do not count (s. 31E(1)).")]
      else []
    jObj (base ++ [
      ("over_limit", jBool w.over),
      ("period_start", jStr w.beginDay.toISO),
      ("period_end", jStr w.endDay.toISO),
      ("normal_working_days", jNat w.normal),
      ("days_without_work", jNat w.idle)
    ] ++ paidFields)

def evalLayoffJson (first : YMD) (rows : List WeekRow) (payDependsOnWork : Bool) : Except String String := do
  if dayOfWeek (toDayNum first) != 0 then
    throw "first_week_start must be a Sunday: a week runs from Sunday to Saturday (s. 2)."
  if first.toKey < layoffSupportedFrom.toKey then
    throw "Weeks before July 1997 are not supported."
  let r := evalLayoffCore first rows payDependsOnWork
  let thms := if r.hasGuideDiffNote then [] else layoffLeanTheorems
  let header : List (String × String) := [
    ("ok", jBool true),
    ("mode", jStr "lay_off"),
    ("verification_tier", jStr r.verificationTier.toSlug),
    ("lean_theorems", jArr (thms.map jStr))
  ] ++
    (if r.hasGuideDiffNote then [
      ("verification_scope_note", jStr "Some days without work were paid. This follows the words of s. 31E(1): all the days without work count, unless the pay for them in the period equals the wages for all of them. The Concise Guide (Chapter 11) counts only days with no work and no wages, which gives a different result for at least one period.")
    ] else []) ++ [
      ("rule_id", jStr ruleIdLayoff),
      ("section", jStr "31E"),
      ("result", jStr r.result)
    ]
  if !payDependsOnWork then
    return jObj (header ++ [
      ("reason", jStr "s. 31E(1) only covers contracts under which pay depends on work being provided. Under other contracts, wages are normally still due if there is no work. If the contract allows lay-off, no period of it may be over the same two limits (s. 11(3) and (4)).")
    ])
  let body :=
    (match r.guideResult? with
     | some g => [("result_in_concise_guide", jStr g)]
     | none => []) ++ [
      ("tests", jArr (r.tests.map encodeLayoffTest)),
      ("first_relevant_date", jOptStr (r.firstRelevantDate?.map YMD.toISO)),
      ("last_relevant_date", jOptStr (r.lastRelevantDate?.map YMD.toISO))
    ] ++
    (if r.showWeeksNote then [
      ("weeks_note", jStr "The 26-week test was not done, because it needs at least 26 weeks. The employee may still be laid off under it.")
    ] else []) ++ [
      ("severance_note", jStr "A laid-off employee is owed a severance payment only with at least 24 months under a continuous contract ending with the relevant date (s. 31B(1)), and must claim it within 3 months beginning with that date (s. 31N). Some relatives of the employer and outworkers are left out (s. 31F). Use hk_severance_lsp_eval for the amount.")
    ]
  return jObj (header ++ body)

/-! ## Constructive Kernel Theorems -/

/-- Inside the first month of probation, `requiredNotice` returns 0 days with section 6(3)(a) or 6(3A)(a), basis `first_month_of_probation`, and no notes. -/
theorem notice_first_month_probation_zero
    (continuous probation : Bool) (agreed? : Option (Nat × NoticeUnit)) (term : ContractTerm) :
    requiredNotice continuous probation true agreed? term =
      { length? := some 0
        unit? := some .days
        sectionStr := if agreed?.isNone then "6(3)(a)" else "6(3A)(a)"
        basis := "first_month_of_probation"
        notes := [] } := by
  unfold requiredNotice
  rfl

/-- Outside the first month of probation, if `probation = true` and `requiredNotice` returns days, the length is at least 7 days. -/
theorem notice_post_probation_days_floor
    (continuous : Bool) (agreed? : Option (Nat × NoticeUnit)) (term : ContractTerm) (len : Nat)
    (hLen : (requiredNotice continuous true false agreed? term).length? = some len)
    (hUnit : (requiredNotice continuous true false agreed? term).unit? = some .days) :
    minimumNoticeDays ≤ len := by
  unfold requiredNotice at hLen hUnit
  cases agreed? with
  | none =>
    simp at hLen
    omega
  | some p =>
    rcases p with ⟨agreed, unit⟩
    cases unit with
    | days =>
      by_cases hLt : agreed < minimumNoticeDays
      · simp [hLt] at hLen
        omega
      · simp [hLt] at hLen
        omega
    | weeks =>
      simp at hUnit
    | months =>
      simp at hUnit

/-- Outside the first month of probation, on a continuous open-ended or monthly-treated fixed-term contract, any day-denominated notice is at least 7 days. -/
theorem notice_monthly_contract_days_floor
    (continuous probation : Bool) (agreed? : Option (Nat × NoticeUnit)) (term : ContractTerm) (len : Nat)
    (hMonthly : isMonthlyContract continuous term = true)
    (hLen : (requiredNotice continuous probation false agreed? term).length? = some len)
    (hUnit : (requiredNotice continuous probation false agreed? term).unit? = some .days) :
    minimumNoticeDays ≤ len := by
  unfold requiredNotice at hLen hUnit
  cases agreed? with
  | none =>
    by_cases hP : probation
    · simp [hP] at hLen
      omega
    · simp [hP, hMonthly] at hUnit
  | some p =>
    rcases p with ⟨agreed, unit⟩
    cases unit with
    | days =>
      by_cases hLt : agreed < minimumNoticeDays
      · simp [hMonthly, hLt] at hLen
        omega
      · simp [hMonthly, hLt] at hLen
        omega
    | weeks =>
      simp [hMonthly] at hUnit
    | months =>
      simp [hMonthly] at hUnit

/-- Without probation or agreed length, `requiredNotice` gives 1 month (`6(2)(a)`) iff `isMonthlyContract` is true, and otherwise `none_set` (`6(2)(c)`) with a scope note. -/
theorem notice_no_term_default_or_none_set (continuous : Bool) (term : ContractTerm) :
    (isMonthlyContract continuous term = true →
      let r := requiredNotice continuous false false none term
      r.length? = some defaultNoticeMonths ∧ r.unit? = some .months ∧ r.sectionStr = "6(2)(a)" ∧ r.basis = "statutory_default" ∧ r.notes = []) ∧
    (isMonthlyContract continuous term = false →
      let r := requiredNotice continuous false false none term
      r.length? = none ∧ r.unit? = none ∧ r.sectionStr = "6(2)(c)" ∧ r.basis = "none_set" ∧ r.notes ≠ []) := by
  unfold requiredNotice
  constructor
  · intro hM
    simp [hM]
  · intro hM
    simp [hM]

/-- For non-month notice units (`days` or `weeks`), both dates returned by `noticeEnds` equal `addDays noticeDt (length * unit.daysPerUnit)`. -/
theorem notice_ends_non_months_exact (noticeDt : YMD) (length : Nat) (unit : NoticeUnit) (hNonMonth : unit ≠ .months) :
    noticeEnds noticeDt length unit = (addDays noticeDt (length * unit.daysPerUnit), addDays noticeDt (length * unit.daysPerUnit)) := by
  cases unit with
  | days => simp [noticeEnds, NoticeUnit.daysPerUnit]
  | weeks => simp [noticeEnds, NoticeUnit.daysPerUnit]
  | months => exact absurd rfl hNonMonth

private theorem short_rollover_ge (closed : List Nat) (givenDay : Nat) : ∀ k : Nat,
    givenDay + k ≤ Nat.rec givenDay (fun _ cur => moveOnDayNum closed (cur + 1)) k
  | 0 => Nat.le_refl givenDay
  | k + 1 =>
    have ih := short_rollover_ge closed givenDay k
    have hMove := moveOnDayNum_ge_raw closed ((Nat.rec givenDay (fun _ cur => moveOnDayNum closed (cur + 1)) k) + 1)
    by
      dsimp only
      omega

/-- Holiday/Sunday extension under Cap. 1 s. 71(1)(b) or (d) never moves the end day earlier than `endsDay`. -/
theorem notice_extended_end_ge_ends (closed : List Nat) (givenDay endsDay : Nat) (hOrd : givenDay ≤ endsDay) :
    endsDay ≤ extendedEndDayNum closed givenDay endsDay := by
  unfold extendedEndDayNum
  dsimp only
  by_cases hGt : endsDay - givenDay > shortPeriodDays
  · simp only [hGt, ↓reduceIte]
    exact moveOnDayNum_ge_raw closed endsDay
  · simp only [hGt, ↓reduceIte]
    have h := short_rollover_ge closed givenDay (endsDay - givenDay)
    omega

/-- Exact half-up rounding bounds for `nearest num den` whenever `den > 0`. -/
theorem notice_nearest_half_up_bounds (num den : Nat) (hDen : 0 < den) :
    2 * nearest num den * den ≤ 2 * num + den ∧ 2 * num + den < 2 * (nearest num den + 1) * den := by
  unfold nearest
  have h2Pos : 0 < 2 * den := by omega
  let q := (2 * num + den) / (2 * den)
  have hLe : 2 * den * q ≤ 2 * num + den := Nat.mul_div_le (2 * num + den) (2 * den)
  have hLt : 2 * num + den < 2 * den * (q + 1) := Nat.lt_mul_div_succ (2 * num + den) h2Pos
  constructor
  · have hEq : 2 * q * den = 2 * den * q := by rw [Nat.mul_right_comm]
    rw [hEq]
    exact hLe
  · have hEq : 2 * (q + 1) * den = 2 * den * (q + 1) := by rw [Nat.mul_right_comm]
    rw [hEq]
    exact hLt

/-- `nearest` is monotonically non-decreasing in the numerator. -/
theorem notice_nearest_monotone (a b den : Nat) (h : a ≤ b) :
    nearest a den ≤ nearest b den := by
  unfold nearest
  exact Nat.div_le_div_right (by omega)

/-- Short notice (`stated < ends`) yields section `8A(1)`, full payment, proportionate reference figure, and a scope note. -/
theorem notice_payment_short_gives_full_and_note
    (noticeDt ends left stated : YMD) (count per paid : Nat) (isMonths : Bool)
    (hShort : stated.toKey < ends.toKey) :
    let p := computePayment noticeDt ends left (some stated) count per paid isMonths
    p.paymentSection = "8A(1)" ∧
      p.amount? = some (nearest (count * paid) per) ∧
      p.inProportion? = some (nearest (count * paid * (toDayNum ends - toDayNum left)) (per * ((toDayNum ends - toDayNum noticeDt) + (if isMonths then 1 else 0)))) ∧
      p.note?.isSome = true := by
  unfold computePayment
  simp [hShort]

/-- Proper-length notice cut short on exact `ends` yields section `7(2) and 8A(2)`, proportionate payment, and no scope note. -/
theorem notice_payment_exact_proper_gives_proportion
    (noticeDt ends left stated : YMD) (count per paid : Nat) (isMonths : Bool)
    (hEq : stated.toKey = ends.toKey) :
    let p := computePayment noticeDt ends left (some stated) count per paid isMonths
    p.paymentSection = "7(2) and 8A(2)" ∧
      p.amount? = some (nearest (count * paid * (toDayNum ends - toDayNum left)) (per * ((toDayNum ends - toDayNum noticeDt) + (if isMonths then 1 else 0)))) ∧
      p.inProportion? = none ∧
      p.note? = none := by
  unfold computePayment
  simp [hEq]

/-- Longer-than-required notice cut short (`ends < stated`) yields section `7(2) and 8A(2)`, `none` amount, and a scope note. -/
theorem notice_payment_longer_cut_short_gives_none_and_note
    (noticeDt ends left stated : YMD) (count per paid : Nat) (isMonths : Bool)
    (hLong : ends.toKey < stated.toKey) :
    let p := computePayment noticeDt ends left (some stated) count per paid isMonths
    p.paymentSection = "7(2) and 8A(2)" ∧
      p.amount? = none ∧
      p.inProportion? = none ∧
      p.note?.isSome = true := by
  unfold computePayment
  have hNotLt : ¬ stated.toKey < ends.toKey := by omega
  have hNe : ¬ stated.toKey = ends.toKey := by omega
  simp [hNotLt, hNe]

/-- Verification tier steps down to `tier1_official_vectors` iff a scope note is present. -/
theorem notice_tier_stepdown_honesty (hasNote : Bool) :
    (tierForScopeNote hasNote = .tier1OfficialVectors ↔ hasNote = true) ∧
      (tierForScopeNote hasNote = .tier3Lean4Proved ↔ hasNote = false) := by
  cases hasNote <;> simp [tierForScopeNote]

/-- When `payDependsOnWork = false`, s. 31E does not cover the contract: `not_covered`, no tests, no note, Tier 3. -/
theorem layoff_not_covered_when_pay_independent (first : YMD) (rows : List WeekRow) :
    let r := evalLayoffCore first rows false
    r.result = "not_covered" ∧ r.tests = [] ∧ r.hasGuideDiffNote = false ∧ r.verificationTier = .tier3Lean4Proved := by
  unfold evalLayoffCore
  simp

/-- Under s. 31E(1), if every day without work in a window is paid in full, counted days are zero. -/
theorem layoff_all_paid_in_full_zero_counted (idle : Nat) :
    windowCountedDays idle idle = 0 := by
  unfold windowCountedDays
  simp

/-- `isWindowOver` enforces strict cross-multiplied inequality `counted * bottom > normal * top`. -/
theorem layoff_strict_threshold_iff (normal counted top bottom : Nat) :
    isWindowOver normal counted top bottom = true ↔ counted * bottom > normal * top := by
  unfold isWindowOver
  simp

/-- Exact half (`k` of `2k` days) does not trigger the 4-week lay-off limit (`> 1/2`). -/
theorem layoff_four_week_exact_half_not_over (k inFull : Nat) :
    isWindowOver (2 * k) (windowCountedDays k inFull) 1 2 = false := by
  unfold isWindowOver windowCountedDays
  by_cases h : inFull == k
  · simp [h]
  · simp [h]
    omega

/-- Exact one-third (`k` of `3k` days) does not trigger the 26-week lay-off limit (`> 1/3`). -/
theorem layoff_twenty_six_week_exact_third_not_over (k inFull : Nat) :
    isWindowOver (3 * k) (windowCountedDays k inFull) 1 3 = false := by
  unfold isWindowOver windowCountedDays
  by_cases h : inFull == k
  · simp [h]
  · simp [h]
    omega

/-- With fewer than 26 weeks of data, the 26-week test runs zero periods and returns `none` for `shown?`. -/
theorem layoff_under_26_weeks_no_26_test (first : YMD) (rows : List WeekRow) (hLen : rows.length < 26) :
    let t := evalLayoffTest first rows 26 1 3
    t.periodsTested = 0 ∧ t.shown? = none := by
  unfold evalLayoffTest evalLayoffWindows pickShownWindow
  simp [hLen]

/-- Under s. 31E, `result = "laid_off"` iff `firstRelevantDate?` is `some _`. -/
theorem layoff_result_laid_off_iff_relevant_date (first : YMD) (rows : List WeekRow) :
    (evalLayoffCore first rows true).result = "laid_off" ↔
      (evalLayoffCore first rows true).firstRelevantDate?.isSome = true := by
  unfold evalLayoffCore
  dsimp only
  cases hEnds : sortUniqueYmd ((evalLayoffTest first rows 4 1 2).overEndDays ++ (evalLayoffTest first rows 26 1 3).overEndDays) with
  | nil =>
    by_cases h26 : (evalLayoffTest first rows 26 1 3).periodsTested > 0 <;> simp [h26]
  | cons d ds =>
    simp

/-- In s. 31E lay-off mode, `verificationTier` is `tier1_official_vectors` iff the Concise Guide differs from the statute. -/
theorem layoff_guide_diff_iff_tier1 (first : YMD) (rows : List WeekRow) :
    (evalLayoffCore first rows true).verificationTier = .tier1OfficialVectors ↔
      (evalLayoffCore first rows true).hasGuideDiffNote = true := by
  unfold evalLayoffCore
  exact (notice_tier_stepdown_honesty _).1

/-! ## Strict CLI Parsing & Command Registration -/

private def parseNatStrict (label s : String) : Except String Nat := do
  if s.isEmpty || !s.all Char.isDigit then
    throw s!"{label} must be a non-negative integer."
  match s.toNat? with
  | some n => return n
  | none => throw s!"{label} must be a non-negative integer."

private def parseBoundedNatStrict (label s : String) (maxVal : Nat) : Except String Nat := do
  let n ← parseNatStrict label s
  if n > maxVal then
    throw s!"{label} out of range (0..{maxVal})."
  return n

private def parseBoolStrict (label s : String) : Except String Bool :=
  match s with
  | "true" => .ok true
  | "false" => .ok false
  | _ => .error s!"{label} must be true or false."

private def parseIsoStrict (label s : String) : Except String YMD :=
  match parseISO s with
  | some d =>
    if d.toISO == s then .ok d
    else .error s!"{label} must be a valid YYYY-MM-DD date."
  | none => .error s!"{label} must be a valid YYYY-MM-DD date."

private def parseOptStrict (p : String → Except String α) (s : String) : Except String (Option α) :=
  if s == "-" then .ok none
  else do return some (← p s)

private def parseUnitStrict (s : String) : Except String NoticeUnit :=
  match s with
  | "days" => .ok .days
  | "weeks" => .ok .weeks
  | "months" => .ok .months
  | _ => .error "agreed_notice_unit must be days, weeks, or months."

private def parseTermStrict (s : String) : Except String ContractTerm :=
  match s with
  | "open_ended" => .ok .openEnded
  | "fixed_term" => .ok .fixedTerm
  | "fixed_term_treated_as_monthly" => .ok .fixedTermTreatedAsMonthly
  | _ => .error "contract_term must be open_ended, fixed_term, or fixed_term_treated_as_monthly."

private def parseHolidayCsv (s : String) : Except String (List YMD) :=
  if s == "-" then .ok []
  else (s.splitOn ",").mapM (parseIsoStrict "holidays")

private def parseWeekItem (idx : Nat) (s : String) : Except String WeekRow := do
  match s.splitOn "," with
  | [nS, iS, fS, pS] =>
    let normal ← parseBoundedNatStrict s!"Week {idx} normal_working_days" nS 7
    let idle ← parseBoundedNatStrict s!"Week {idx} days_without_work" iS 7
    let inFull ← parseBoundedNatStrict s!"Week {idx} days_paid_in_full" fS 7
    let inPart ← parseBoundedNatStrict s!"Week {idx} days_paid_in_part" pS 7
    if !(inFull + inPart ≤ idle && idle ≤ normal) then
      throw s!"Week {idx}: days_paid_in_full and days_paid_in_part are part of days_without_work, which is part of normal_working_days."
    return { normal := normal, idle := idle, inFull := inFull, inPart := inPart }
  | _ => throw s!"Week {idx} must be normal,idle,in_full,in_part."

private def parseWeeksCsv (s : String) : Except String (List WeekRow) := do
  if s.isEmpty || s == "-" then
    throw s!"weeks must be a list of 4 to {maxWeeks} weeks."
  let parts := s.splitOn ";"
  if parts.length < 4 || parts.length > maxWeeks then
    throw s!"weeks must be a list of 4 to {maxWeeks} weeks."
  let rec go (i : Nat) : List String → Except String (List WeekRow)
    | [] => .ok []
    | p :: ps => do
      let row ← parseWeekItem i p
      let rest ← go (i + 1) ps
      return row :: rest
  go 1 parts

private def evalNoticeCli (args : List String) : Except String String :=
  match args with
  | [hiredS, givenS, statedS, lastS, probS, contS, agreedLenS, agreedUnitS, termS,
     avgDailyS, avgMonthlyS, refWagesS, refStartS, refEndS, disDaysS, disWagesS, unpaidS, holsS] => do
    let inp : NoticeInput := {
      hired := ← parseIsoStrict "employment_start_date" hiredS
      given := ← parseIsoStrict "notice_date" givenS
      stated? := ← parseOptStrict (parseIsoStrict "notice_ends_on") statedS
      lastDay? := ← parseOptStrict (parseIsoStrict "last_day") lastS
      onProbation := ← parseBoolStrict "on_probation" probS
      hasContinuousContract := ← parseBoolStrict "has_continuous_contract" contS
      agreedLength? := ← parseOptStrict (fun s => parseBoundedNatStrict "agreed_notice_length" s maxNoticeDays) agreedLenS
      agreedUnit? := ← parseOptStrict parseUnitStrict agreedUnitS
      contractTerm? := ← parseOptStrict parseTermStrict termS
      avgDaily? := ← parseOptStrict (fun s => parseBoundedNatStrict "average_daily_wages_cents" s maxCents) avgDailyS
      avgMonthly? := ← parseOptStrict (fun s => parseBoundedNatStrict "average_monthly_wages_cents" s maxCents) avgMonthlyS
      refWages? := ← parseOptStrict (fun s => parseBoundedNatStrict "reference_wages_cents" s maxCents) refWagesS
      refStart? := ← parseOptStrict (parseIsoStrict "reference_period_start") refStartS
      refEnd? := ← parseOptStrict (parseIsoStrict "reference_period_end") refEndS
      disDays? := ← parseOptStrict (fun s => parseBoundedNatStrict "disregarded_days" s maxDisregardedDays) disDaysS
      disWages? := ← parseOptStrict (fun s => parseBoundedNatStrict "disregarded_wages_cents" s maxCents) disWagesS
      unpaidDays? := ← parseOptStrict (fun s => parseBoundedNatStrict "unpaid_days_in_notice" s maxUnpaidDays) unpaidS
      holidays := ← parseHolidayCsv holsS
    }
    evalTerminationNotice inp
  | _ => .error "Usage: hk-rules cap57-notice <hired> <notice_date> <notice_ends_on|-> <last_day|-> <on_probation> <has_continuous_contract> <agreed_len|-> <agreed_unit|-> <contract_term|-> <avg_daily|-> <avg_monthly|-> <ref_wages|-> <ref_start|-> <ref_end|-> <dis_days|-> <dis_wages|-> <unpaid_days|-> <holidays|->"

private def evalLayoffCli (args : List String) : Except String String :=
  match args with
  | [dependsS, firstS, weeksS] => do
    let depends ← parseBoolStrict "pay_depends_on_work" dependsS
    let first ← parseIsoStrict "first_week_start" firstS
    let rows ← parseWeeksCsv weeksS
    evalLayoffJson first rows depends
  | _ => .error "Usage: hk-rules cap57-layoff <pay_depends_on_work> <first_week_start> <weeks_csv>"

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runNoticeCli (args : List String) : IO UInt32 :=
  runCli (evalNoticeCli args)

private def runLayoffCli (args : List String) : IO UInt32 :=
  runCli (evalLayoffCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap57-notice", runNoticeCli),
  ("cap57-layoff", runLayoffCli)
]

end HKRules.Rules.Cap57.NoticeLayoff
