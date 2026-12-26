/-
  HKRules.Rules.Cap347.LimitationForum
  Clean-room Lean 4.36.0 formalization of both modes of `hk_limitation_civil_forum_eval` in
  `hk_rules_mcp/rules/cap347_cap336_limitation_forum.py` (issue #358):

  1. `limitation`: the last day to sue under the Limitation Ordinance (Cap. 347)
     - 15 kinds of claim with their periods (ss. 4, 6, 7, 18, 19, 27, 28, 31), counted by the calendar year.
     - Later knowledge, fraud, concealment or mistake (s. 26), disability (ss. 22, 22A), acknowledgments and part
       payments (s. 23), claims after an injured person's death (ss. 27(5), 28), and the 15-year limit (s. 32).
     - The days on which the court offices are open, the weeks when the registries were closed (looked up before the
       holidays), and Cap. 1 s. 71(1A).
  2. `forum`: which court hears a civil claim
     - Small Claims Tribunal (Cap. 338), District Court (Cap. 336 ss. 32-37) or Court of First Instance, with the
       limits in force from 2003-12-01 and from 2018-12-03.

  A point of law that is not settled sets `unsure`, and the receipt is then Tier 1. The proofs show what the tool does
  with its input. They do not show that a court would read the Ordinances in the same way.

  Zero Mathlib, zero floating-point types, zero axioms.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover

namespace HKRules.Rules.Cap347.LimitationForum

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum dayOfWeek)

/-! ## Statutory constants (`facts/cap347_cap336_limitation_forum.json`) -/

def firstDate : YMD := { year := 1900, month := 1, day := 1 }
def lastDate : YMD := { year := 2099, month := 12, day := 31 }
def injuryAccrualFrom : YMD := { year := 1965, month := 6, day := 11 }
def otherAccrualFrom : YMD := { year := 1991, month := 7, day := 1 }

def negligenceKnowledgeYears : Nat := 3
def negligenceLongstopYears : Nat := 15
def afterDisabilityAtKnowledgeYears : Nat := 3
def landDisabilityCapYears : Nat := 30

/-- Longer than any run of closed days at Lunar New Year or Easter. -/
def unsureDays : Nat := 7
def maxAcknowledgments : Nat := 200
def maxCents : Nat := 1000000000000000

/-- The weeks when some or all of the court registries were closed for most business. -/
def registryClosures : List (YMD × YMD) := [
  ({ year := 2020, month := 1, day := 25 }, { year := 2020, month := 3, day := 18 }),
  ({ year := 2020, month := 3, day := 21 }, { year := 2020, month := 5, day := 22 }),
  ({ year := 2020, month := 7, day := 18 }, { year := 2020, month := 7, day := 21 }),
  ({ year := 2020, month := 10, day := 23 }, { year := 2020, month := 10, day := 26 }),
  ({ year := 2020, month := 12, day := 12 }, { year := 2020, month := 12, day := 15 }),
  ({ year := 2022, month := 3, day := 5 }, { year := 2022, month := 4, day := 20 })
]

/-! ## Kinds of claim -/

inductive ClaimKind where
  | contract
  | tort
  | negligenceNoInjury
  | sumUnderOrdinance
  | penaltyUnderOrdinance
  | deed
  | judgment
  | contribution
  | recoverLand
  | rentArrears
  | mortgagePrincipal
  | mortgageInterest
  | personalInjury
  | estateOfInjuredPerson
  | fatalAccidentDependant
  deriving Repr, DecidableEq

def ClaimKind.toSlug : ClaimKind → String
  | .contract => "contract"
  | .tort => "tort"
  | .negligenceNoInjury => "negligence_no_injury"
  | .sumUnderOrdinance => "sum_under_ordinance"
  | .penaltyUnderOrdinance => "penalty_under_ordinance"
  | .deed => "deed"
  | .judgment => "judgment"
  | .contribution => "contribution"
  | .recoverLand => "recover_land"
  | .rentArrears => "rent_arrears"
  | .mortgagePrincipal => "mortgage_principal"
  | .mortgageInterest => "mortgage_interest"
  | .personalInjury => "personal_injury"
  | .estateOfInjuredPerson => "estate_of_injured_person"
  | .fatalAccidentDependant => "fatal_accident_dependant"

def ClaimKind.all : List ClaimKind := [
  .contract, .tort, .negligenceNoInjury, .sumUnderOrdinance, .penaltyUnderOrdinance, .deed, .judgment, .contribution,
  .recoverLand, .rentArrears, .mortgagePrincipal, .mortgageInterest, .personalInjury, .estateOfInjuredPerson,
  .fatalAccidentDependant
]

/-- Sections of Cap. 347 that a receipt can cite. -/
inductive Sec where
  | s4_1a | s4_1d | s4_3 | s4_4 | s4_5 | s6_1 | s7_2 | s18 | s19_1 | s19_5 | s27_4 | s27_5 | s28_2 | s28_3
  | s22_1 | s22A | s23_1 | s23_3 | s26_1 | s26_6 | s31_4a | s31_4b | s32_1
  deriving Repr, DecidableEq

def Sec.toSlug : Sec → String
  | .s4_1a => "4(1)(a)"
  | .s4_1d => "4(1)(d)"
  | .s4_3 => "4(3)"
  | .s4_4 => "4(4)"
  | .s4_5 => "4(5)"
  | .s6_1 => "6(1)"
  | .s7_2 => "7(2)"
  | .s18 => "18"
  | .s19_1 => "19(1)"
  | .s19_5 => "19(5)"
  | .s27_4 => "27(4)"
  | .s27_5 => "27(5)"
  | .s28_2 => "28(2)"
  | .s28_3 => "28(3)"
  | .s22_1 => "22(1)"
  | .s22A => "22A"
  | .s23_1 => "23(1)"
  | .s23_3 => "23(3)"
  | .s26_1 => "26(1)"
  | .s26_6 => "26(6)"
  | .s31_4a => "31(4)(a)"
  | .s31_4b => "31(4)(b)"
  | .s32_1 => "32(1)"

def ClaimKind.sec : ClaimKind → Sec
  | .contract | .tort | .negligenceNoInjury => .s4_1a
  | .sumUnderOrdinance => .s4_1d
  | .penaltyUnderOrdinance => .s4_5
  | .deed => .s4_3
  | .judgment => .s4_4
  | .contribution => .s6_1
  | .recoverLand => .s7_2
  | .rentArrears => .s18
  | .mortgagePrincipal => .s19_1
  | .mortgageInterest => .s19_5
  | .personalInjury => .s27_4
  | .estateOfInjuredPerson => .s27_5
  | .fatalAccidentDependant => .s28_3

/-- The period in years. -/
def ClaimKind.years : ClaimKind → Nat
  | .penaltyUnderOrdinance | .contribution => 2
  | .personalInjury | .estateOfInjuredPerson | .fatalAccidentDependant => 3
  | .deed | .judgment | .recoverLand | .mortgagePrincipal => 12
  | _ => 6

/-- The years allowed after a disability ends. An estate's own claim has none, and its input takes no such dates. -/
def ClaimKind.afterDisabilityYears : ClaimKind → Nat
  | .contribution => 2
  | .personalInjury | .fatalAccidentDependant => 3
  | .estateOfInjuredPerson => 0
  | _ => 6

def ClaimKind.afterDeath : ClaimKind → Bool
  | .estateOfInjuredPerson | .fatalAccidentDependant => true
  | _ => false

def ClaimKind.injury (k : ClaimKind) : Bool := k == .personalInjury || k.afterDeath

def ClaimKind.securedOnLand : ClaimKind → Bool
  | .recoverLand | .mortgagePrincipal | .mortgageInterest => true
  | _ => false

def ClaimKind.acknowledgeable : ClaimKind → Bool
  | .contract | .sumUnderOrdinance | .deed | .judgment | .recoverLand | .rentArrears | .mortgagePrincipal
  | .mortgageInterest => true
  | _ => false

def ClaimKind.accrualFrom (k : ClaimKind) : YMD := if k.injury then injuryAccrualFrom else otherAccrualFrom

/-! ## Periods of years -/

/-- The last day of a period, as day numbers. `later` differs from `day` only when it is unclear whether the first day counts. -/
structure End where
  day : Nat
  later : Nat
  deriving Repr, DecidableEq

/-- The same date `years` later. 29 February becomes 28 February if the year has no such date. -/
def anniversary (start : YMD) (years : Nat) : YMD :=
  { year := start.year + years, month := start.month, day := min start.day (daysInMonth (start.year + years) start.month) }

/-- The end of a period of `years` from `start`. The first day does not count, unless the right arose as that day began. -/
def yearsEnd (start : YMD) (years : Nat) (atStartOfDay : Bool := false) : End :=
  let same := toDayNum (anniversary start years)
  let noSuchDate := start.month == 2 && start.day == 29 && !isLeapYear (start.year + years)
  { day := if atStartOfDay && !noSuchDate then same - 1 else same, later := same }

def End.latest (a b : End) : End := { day := max a.day b.day, later := max a.later b.later }

/-- `a` is earlier than `b` on at least one way of counting the first day, and later on neither. -/
def End.before (a b : End) : Bool := decide (a.day < b.day) || (a.day == b.day && decide (a.later < b.later))

/-- As `End.before`, for periods that may have no end yet. Such a period is later than any other. -/
def endsBefore (a? b? : Option End) : Bool :=
  match a?, b? with
  | none, _ => false
  | some _, none => true
  | some a, some b => a.before b

/-- Stands for a period that has no end yet. -/
def noEnd : End := yearsEnd { year := 9999, month := 1, day := 1 } 0

/-! ## Days on which the court offices are open -/

/-- The holidays on file (day numbers), the years they cover, and the long closures (first and last day). -/
structure Calendar where
  holidays : List Nat
  coveredYears : List Nat
  closures : List (Nat × Nat)
  deriving Repr

def Calendar.closed (cal : Calendar) (z : Nat) : Bool :=
  dayOfWeek z == 6 || dayOfWeek z == 0 || cal.holidays.contains z

/-- The last open day up to and including `z`. -/
def Calendar.lastOpen (cal : Calendar) : Nat → Nat
  | 0 => 0
  | z + 1 => if cal.closed (z + 1) then cal.lastOpen z else z + 1

def Calendar.nextOpenWithin (cal : Calendar) : Nat → Nat → Nat
  | 0, z => z
  | fuel + 1, z => if cal.closed z then cal.nextOpenWithin fuel (z + 1) else z

/-- The first open day from `z` on. After the last holiday on file, a weekend is over within two days. -/
def Calendar.nextOpen (cal : Calendar) (z : Nat) : Nat :=
  cal.nextOpenWithin (cal.holidays.foldr max 0 + 1 - z + 3) z

def Calendar.onFile (cal : Calendar) (days : List Nat) : Bool :=
  days.all (fun z => cal.coveredYears.contains (fromDayNum z).year)

/-- The long closure that `z` is in. A weekend or holiday straight after a closure belongs to it, as the offices had not opened again. -/
def Calendar.longClosure (cal : Calendar) (z : Nat) : Option (Nat × Nat) :=
  let before := cal.lastOpen z
  cal.closures.find? (fun c => (decide (c.1 ≤ z) && decide (z ≤ c.2)) || (decide (c.1 ≤ before) && decide (before ≤ c.2)))

def Calendar.carriedTo (cal : Calendar) (z : Nat) : Nat :=
  match cal.longClosure z with
  | some c => c.2 + unsureDays
  | none =>
    let found := cal.nextOpen z
    if cal.onFile [z, found] then found else z + unsureDays

/-- The latest day to which closed offices could have carried a period that ended on `e.day` or `e.later`. -/
def Calendar.possibleEnd (cal : Calendar) (e : End) : Nat :=
  max (cal.carriedTo e.day) (cal.carriedTo e.later)

def pinnedCalendar (holidays : List YMD) (coveredYears : List Nat) : Calendar :=
  { holidays := holidays.map toDayNum
    coveredYears := coveredYears
    closures := registryClosures.map (fun c => (toDayNum c.1, toDayNum c.2)) }

/-! ## Limitation: one clock -/

/-- The optional dates of a claim, named as in the tool's input. -/
structure Days where
  knowledge? : Option YMD := none
  negligentAct? : Option YMD := none
  death? : Option YMD := none
  claimantKnowledge? : Option YMD := none
  discovery? : Option YMD := none
  disabilityFrom? : Option YMD := none
  disabilityUntil? : Option YMD := none
  injuredDisabilityFrom? : Option YMD := none
  injuredDisabilityUntil? : Option YMD := none
  deriving Repr, DecidableEq

/-- The input field from which time runs. -/
inductive Reason where
  | accrual | knowledge | discovery | negligentAct | disabilityUntil | acknowledgment | death | claimantKnowledge
  | injuredDisabilityUntil
  deriving Repr, DecidableEq

def Reason.toSlug : Reason → String
  | .accrual => "accrual_date"
  | .knowledge => "knowledge_date"
  | .discovery => "discovery_date"
  | .negligentAct => "negligent_act_date"
  | .disabilityUntil => "disability_until"
  | .acknowledgment => "acknowledgment_dates"
  | .death => "death_date"
  | .claimantKnowledge => "claimant_knowledge_date"
  | .injuredDisabilityUntil => "injured_disability_until"

/-- One limitation calculation. `finish?` is `none` while time has not started to run out (a continuing disability).
`arguable?` is a later end that an unsettled point of law would allow. -/
structure Clock where
  finish? : Option End := none
  runsFrom? : Option YMD
  reason? : Option Reason
  sections : List Sec
  notes : List String := []
  unsure : Bool := false
  onlySection22 : Bool := false
  arguable? : Option End := none
  deriving Repr, DecidableEq

/-- `a` is a later date than `b`. -/
def after (a b : YMD) : Bool := decide (toDayNum b < toDayNum a)

def Days.disabledOn (d : Days) (day : YMD) : Bool :=
  match d.disabilityFrom? with
  | none => false
  | some began => !after began day && (match d.disabilityUntil? with | none => true | some ended => after ended day)

private def noteNotDisabled : String :=
  "The disability did not exist on the day the right to sue arose, so it does not extend the period (s. 22)."
private def noteLandCap : String :=
  "A disability cannot extend a claim for land, or for money charged on land, beyond 30 years (s. 22(1)(c))."
private def notePenalty (extra? : Option End) : String :=
  "If the claimant is an aggrieved party, the disability extends the period "
    ++ (match extra? with
      | some e => s!"to {(fromDayNum e.day).toISO}"
        ++ (if e.day == e.later then "" else s!", or to {(fromDayNum e.later).toISO} if its first day does not count")
      | none => "until 6 years after it ends")
    ++ " (s. 22(1)(d)). Otherwise it does not."
private def noteConcealed : String :=
  "Because the defendant hid a relevant fact, the 3-year and 15-year rules in ss. 31 and 32 do not apply (s. 26(6))."
private def noteLaterAct : String :=
  "negligent_act_date is after accrual_date, so check both dates. That is possible if there were several acts and an earlier one had already caused damage: the 15 years run from the last act that caused at least part of the damage claimed (s. 32(1)). If a later act caused separate damage, check that as another claim, with its own accrual_date."
private def noteLongstop : String :=
  "The claim must be brought within 15 years of the last negligent act, even if the damage or the facts came to light later (s. 32)."
private def noteLongstopOrDisability : String :=
  "Without the 15-year limit, s. 22 would allow more time because of the disability. No decision was found on which of the two prevails, so the earlier date is given."

/-- The section and the years that a disability gives, if it existed on the day the right arose (s. 22(1)) or, for negligence, on the
later day of knowledge (s. 22A). -/
def disabilityRule (kind : ClaimKind) (d : Days) (accrual : YMD) (late? : Option YMD) : Option (Sec × Nat) :=
  if d.disabledOn accrual then some (.s22_1, kind.afterDisabilityYears)
  else if late?.any d.disabledOn then some (.s22A, afterDisabilityAtKnowledgeYears)
  else none

/-- The end that a disability gives, before it is compared with the ordinary period. `none`: it continues, and nothing caps it. The 30 years
for land run from the same event as the ordinary period, in the same words, so they count its first day in the same way. -/
def disabilityEnd (kind : ClaimKind) (d : Days) (accrual : YMD) (years : Nat) (atStart : Bool := false) : Option End × Bool :=
  -- A person comes of age at the start of the birthday (Cap. 410 s. 5), so that day counts.
  let own? := d.disabilityUntil?.map (fun ended => yearsEnd ended years true)
  let cap := yearsEnd accrual landDisabilityCapYears atStart
  if kind.securedOnLand && own?.all cap.before then (some cap, true) else (own?, false)

def applyDisability (kind : ClaimKind) (d : Days) (isFresh : Bool) (accrual : YMD) (base : End) (late? : Option YMD)
    (c : Clock) (atStart : Bool := false) : Clock :=
  match d.disabilityFrom?, disabilityRule kind d accrual late? with
  | none, _ => { c with finish? := some base }
  | some _, none =>
    { c with finish? := some base, notes := if isFresh then c.notes else c.notes ++ [noteNotDisabled] }
  | some _, some (sec, years) =>
    let (extra?, capped) := disabilityEnd kind d accrual years atStart
    let notes := if capped then c.notes ++ [noteLandCap] else c.notes
    match extra?.filter (fun e => decide (e.day ≤ base.day)) with
    | some e => { c with finish? := some (base.latest e), notes := notes }
    | none =>
      if kind == .penaltyUnderOrdinance then
        { c with
          finish? := some base
          unsure := true
          arguable? := some (extra?.getD noEnd)
          notes := notes ++ [notePenalty extra?] }
      else
        let fromCap := kind.securedOnLand && extra? == some (yearsEnd accrual landDisabilityCapYears atStart)
        { c with
          finish? := extra?
          sections := c.sections ++ [sec]
          notes := notes
          runsFrom? := if fromCap then some accrual else d.disabilityUntil?
          reason? := if fromCap then some .accrual else d.disabilityUntil?.map (fun _ => .disabilityUntil) }

/-- The 6 years, or 3 years from the day of knowledge if that is later (s. 31(4)), and that day if it decides. -/
def negligenceBase (d : Days) (six : End) : End × Option YMD :=
  match d.knowledge? with
  | none => (six, none)
  | some known =>
    let three := yearsEnd known negligenceKnowledgeYears
    if six.day < three.day then (three, some known) else (six, none)

/-- What s. 22 would allow by itself: 6 years from the end of the disability, even if the ordinary period ends later. -/
def negligenceBySection22 (d : Days) : End :=
  match d.disabilityUntil? with
  | some ended => yearsEnd ended ClaimKind.negligenceNoInjury.afterDisabilityYears true
  | none => noEnd

/-- No claim after 15 years from the last negligent act (s. 32). They end on one day. If the other period could end a day later than that,
they decide. -/
def capAtLongstop (d : Days) (accrual act : YMD) (c : Clock) : Clock :=
  let longstop := yearsEnd act negligenceLongstopYears
  if c.finish?.any (fun e => decide (e.later ≤ longstop.day)) then c
  else
    let c := { c with
      finish? := some longstop
      runsFrom? := some act
      reason? := some .negligentAct
      sections := [.s32_1]
      notes := c.notes ++ [noteLongstop] }
    -- s. 22 allows its 6 years even if the ordinary period has ended, or ends later, so compare them with the 15 years only.
    if d.disabledOn accrual && decide (longstop.day < (negligenceBySection22 d).later) then
      { c with unsure := true, arguable? := some (negligenceBySection22 d), notes := c.notes ++ [noteLongstopOrDisability] }
    else c

/-- A hidden fact was still hidden when the right arose, so s. 26(6) certainly applies. -/
def Days.stillHidden (d : Days) (accrual : YMD) : Bool := d.discovery?.any (after · accrual)

/-- With `discovery?`, ss. 31 and 32 are left out (s. 26(6)). If the fact was found by the accrual, that is not settled: see `firstClock`. -/
def applyNegligence (d : Days) (isFresh : Bool) (accrual : YMD) (six : End) (c : Clock) : Clock :=
  let act := d.negligentAct?.getD accrual
  let c := if after act accrual && !d.stillHidden accrual then { c with unsure := true, notes := c.notes ++ [noteLaterAct] } else c
  if d.discovery?.isSome then
    applyDisability .negligenceNoInjury d isFresh accrual six none
      { c with
        sections := c.sections ++ [.s26_6]
        notes := if d.stillHidden accrual then c.notes ++ [noteConcealed] else c.notes }
  else
    let (base, late?) := negligenceBase d six
    let c := if late?.isSome then { c with runsFrom? := late?, reason? := some .knowledge, sections := [.s31_4b] }
      else if d.knowledge?.any (after · accrual) then { c with sections := [.s31_4a] } else c
    capAtLongstop d accrual act (applyDisability .negligenceNoInjury d isFresh accrual base late? c)

/-- The day from which time runs before any disability, and why: the accrual, later knowledge of an injury (s. 27(4)), or a later
discovery (s. 26(1)). -/
def startOf (kind : ClaimKind) (d : Days) (accrual : YMD) : YMD × Reason :=
  let first := match kind, d.knowledge? with
    | .personalInjury, some known => if after known accrual then (known, Reason.knowledge) else (accrual, .accrual)
    | _, _ => (accrual, .accrual)
  match d.discovery? with
  | some found => if after found first.1 then (found, .discovery) else first
  | none => first

/-- `isFresh`: `accrual` is the date of an acknowledgment, not the day the right first arose. -/
def runClock (kind : ClaimKind) (d : Days) (accrual : YMD) (atStart isFresh : Bool) : Clock :=
  let (start, reason) := startOf kind d accrual
  let base := yearsEnd start kind.years (atStart && reason == .accrual)
  let c : Clock := {
    runsFrom? := some start
    reason? := some reason
    sections := if reason == .discovery then [kind.sec, .s26_1] else [kind.sec] }
  if kind == .negligenceNoInjury then applyNegligence d isFresh accrual base c
  else applyDisability kind d isFresh accrual base none c atStart

private def noteFoundEarly : String :=
  "The claimant had found the hidden fact by the day the right to sue arose. No decision was found on whether s. 26(6) then still removes the 3-year and 15-year rules in ss. 31 and 32"

/-- When the period ends on the other reading. If only its later day differs from the date given, that is the day to name. -/
private def otherEnd (given? : Option End) (other : End) : String :=
  let iso (z : Nat) := (fromDayNum z).toISO
  if other.day == other.later then s!"ends on {iso other.day}."
  else if given?.any (fun e => e.day == other.day) then s!"ends on {iso other.later}, if its first day does not count."
  else s!"ends on {iso other.day}, or on {iso other.later} if its first day does not count."

/-- One clock without the 3 and 15 years in ss. 31 and 32, and one with them, when it is not settled which is right: the earlier end is given.
If s. 22 is in doubt against the 15 years, the end without them is at least as late as what s. 22 allows, so that date is not lost. -/
def eitherReading (without applied : Clock) : Clock :=
  let applied := { applied with sections := applied.sections ++ [.s26_6] }
  let (c, other) := if endsBefore without.finish? applied.finish? then (without, applied) else (applied, without)
  if c.finish? == other.finish? then
    { c with notes := c.notes ++ [noteFoundEarly ++ ", but the period ends on the same day either way."] }
  else
    { c with
      unsure := true
      arguable? := some (other.finish?.getD noEnd)
      notes := c.notes ++ [noteFoundEarly ++ ", so the earlier date is given. Otherwise the period "
        ++ (match other.finish? with
          | some e => otherEnd c.finish? e
          | none => "does not end while the disability continues.")] }

/-- A hidden fact of a negligence claim was found by the day the right arose, so it is not settled whether ss. 31 and 32 apply. -/
def foundEarly (kind : ClaimKind) (d : Days) (accrual : YMD) : Bool :=
  kind == .negligenceNoInjury && d.discovery?.isSome && !d.stillHidden accrual

/-- The clock from the accrual. -/
def firstClock (kind : ClaimKind) (d : Days) (accrual : YMD) (atStart : Bool) : Clock :=
  let c := runClock kind d accrual atStart false
  if foundEarly kind d accrual then eitherReading c (runClock kind { d with discovery? := none } accrual atStart false) else c

/-! ## Limitation: acknowledgments and part payments (s. 23) -/

private def noteTitleEnded (day : YMD) : String :=
  s!"The acknowledgment of {day.toISO} came after the owner's title had ended, so it does not start time again (ss. 17 and 23(1))."
private def noteSoonAfter : String :=
  "It came so soon after the period that it could count if the period was carried on past days when the court offices were closed, or if its first day did not count."
private def noteRevived : String :=
  "The claim was out of time before one of these dates, but in Hong Kong a later acknowledgment or part payment revives a debt (s. 23(3)). An acknowledgment binds only the person who made it and their successors, and a payment after the period binds only the payer and their successors (s. 25(5) and (6))."
private def noteJudgmentAcknowledged : String :=
  "This assumes that s. 23(3) applies to a judgment debt. The court considered an acknowledgment of one in [2019] HKCFI 2888, but held that the letter did not acknowledge the debt."

/-- The period had already ended on `day`. -/
def Clock.over (c : Clock) (day : YMD) : Bool := c.finish?.any (fun e => decide (e.day < toDayNum day))

/-- `a` ends later than `b`. A period that has no end yet is later than any other. -/
def Clock.outlasts (a b : Clock) : Bool :=
  match a.finish?, b.finish? with
  | _, none => false
  | none, some _ => true
  | some x, some y => decide (y.day < x.day)

/-- The clock that starts again on the day of an acknowledgment. -/
def freshClock (kind : ClaimKind) (d : Days) (day : YMD) : Clock :=
  let c := runClock kind d day false true
  { c with
    reason? := if c.reason? == some .accrual then some .acknowledgment else c.reason?
    sections := c.sections ++ [if kind == .recoverLand then .s23_1 else .s23_3] }

/-- Each acknowledgment in turn, and whether any of them revived a claim already out of time. -/
def takeInTurn (cal : Calendar) (kind : ClaimKind) (d : Days) : List YMD → Clock → Bool → Clock × Bool
  | [], c, revived => (c, revived)
  | day :: rest, c, revived =>
    if c.over day && kind == .recoverLand then
      let c := { c with notes := c.notes ++ [noteTitleEnded day] }
      if c.finish?.any (fun e => decide (toDayNum day ≤ cal.possibleEnd e)) then
        -- If it did count, the later acknowledgments could count too.
        let arguable := (takeInTurn cal kind d rest (runClock kind d day false false) false).1.finish?.getD noEnd
        ({ c with unsure := true, arguable? := some arguable, notes := c.notes ++ [noteSoonAfter] }, false)
      else (c, false)
    else if (freshClock kind d day).outlasts c then
      takeInTurn cal kind d rest (freshClock kind d day) (revived || c.over day)
    else takeInTurn cal kind d rest c revived

def acknowledged (cal : Calendar) (kind : ClaimKind) (d : Days) (accrual : YMD) (made : List YMD) (atStart : Bool) :
    Clock × Bool :=
  let (c, revived) := takeInTurn cal kind d made (firstClock kind d accrual atStart) false
  let c := if revived then { c with notes := c.notes ++ [noteRevived] } else c
  let c := if kind == .judgment && c.sections.contains .s23_3 then
      { c with unsure := true, notes := c.notes ++ [noteJudgmentAcknowledged] } else c
  (c, revived)

/-! ## Limitation: after an injured person's death (ss. 27(5) and 28) -/

private def noteOwnTimeOver (kind : ClaimKind) : String :=
  "The injured person was already out of time when they died, so this claim is out of time too"
    ++ (if kind == .fatalAccidentDependant then " (s. 28(2))." else ".")
private def noteAskInjuredDisability : String :=
  "If they were a child or of unsound mind when they were injured, give injured_disability_from: this claim may then be in time (s. 22)."
private def noteDiedSoonAfter : String :=
  "They died so soon after the period that they may still have been in time, if it was carried on past days when the court offices were closed or if its first day did not count."

/-- The injured person's own clock. -/
def ownClock (d : Days) (accrual : YMD) : Clock :=
  runClock .personalInjury
    { d with disabilityFrom? := d.injuredDisabilityFrom?, disabilityUntil? := d.injuredDisabilityUntil? } accrual false false

/-- The claimant's own knowledge after the death starts the years again, if that gives a later end. -/
def fromClaimantKnowledge (kind : ClaimKind) (d : Days) (death : YMD) (c : Clock) : Clock :=
  match d.claimantKnowledge? with
  | some known =>
    let byKnowledge := yearsEnd known kind.years
    if after known death && c.finish?.any (fun e => decide (e.day < byKnowledge.day)) then
      { c with finish? := some byKnowledge, runsFrom? := some known, reason? := some .claimantKnowledge, sections := [kind.sec] }
    else c
  | none => c

/-- Time from the death, or from the claimant's later knowledge. -/
def deathClock (kind : ClaimKind) (d : Days) (death : YMD) : Clock :=
  let c := fromClaimantKnowledge kind d death (runClock kind { d with knowledge? := none } death false false)
  { c with reason? := if c.reason? == some .accrual then some .death else c.reason? }

/-- s. 27(5) needs a death within the ordinary 3 years. After that, only s. 22 is left to an estate. -/
def onlySection22Left (kind : ClaimKind) (d : Days) (accrual death : YMD) : Bool :=
  kind == .estateOfInjuredPerson && (ownClock d accrual).sections.contains .s22_1 &&
    (runClock .personalInjury { d with disabilityFrom? := none, disabilityUntil? := none } accrual false false).over death

/-- The clock from the death of an injured person whose own clock had not run out. -/
def fromDeath (kind : ClaimKind) (d : Days) (accrual death : YMD) : Clock :=
  let c := deathClock kind d death
  if onlySection22Left kind d accrual death then
    let own := ownClock d accrual
    { c with
      finish? := some (own.finish?.getD (yearsEnd death ClaimKind.personalInjury.afterDisabilityYears))
      sections := own.sections
      runsFrom? := some (d.injuredDisabilityUntil?.getD death)
      reason? := some (if d.injuredDisabilityUntil?.isSome then .injuredDisabilityUntil else .death)
      onlySection22 := true }
  else c

/-- The clock after the death, and whether the injured person was already out of time when they died. -/
def afterDeathClock (cal : Calendar) (kind : ClaimKind) (d : Days) (accrual death : YMD) : Clock × Bool :=
  let own := ownClock d accrual
  if own.over death then
    let own := { own with
      sections := own.sections ++ [if kind == ClaimKind.fatalAccidentDependant then Sec.s28_2 else Sec.s27_5]
      notes := own.notes ++ [noteOwnTimeOver kind] }
    let own := if d.injuredDisabilityFrom?.isNone then
        { own with unsure := true, notes := own.notes ++ [noteAskInjuredDisability] } else own
    let own := if own.finish?.any (fun e => decide (toDayNum death ≤ cal.possibleEnd e)) then
        { own with
          unsure := true
          arguable? := some ((fromDeath kind d accrual death).finish?.getD noEnd)
          notes := own.notes ++ [noteDiedSoonAfter] } else own
    (own, true)
  else (fromDeath kind d accrual death, false)

/-! ## Limitation: the receipt -/

structure LimitationInput where
  kind : ClaimKind
  accrual : YMD
  days : Days := {}
  acknowledgments : List YMD := []
  atStartOfDay : Bool := false
  assessment? : Option YMD := none
  deriving Repr, DecidableEq

inductive Status where
  | inTime | unclear | expired
  deriving Repr, DecidableEq

def Status.toSlug : Status → String
  | .inTime => "in_time"
  | .unclear => "unclear"
  | .expired => "expired"

/-- Later is worse for the claimant. -/
def Status.rank : Status → Nat
  | .inTime => 0
  | .unclear => 1
  | .expired => 2

/-- What the calendar says about a period that ends on `e`. -/
structure Timing where
  fileBy? : Option Nat := none
  extended? : Option Nat := none
  status? : Option Status := none
  daysLeft? : Option Nat := none
  unsure : Bool := false
  notes : List String := []
  deriving Repr, DecidableEq

private def iso (z : Nat) : String := (fromDayNum z).toISO

private def weekdayName (z : Nat) : String :=
  match dayOfWeek z with
  | 0 => "Sunday"
  | 1 => "Monday"
  | 2 => "Tuesday"
  | 3 => "Wednesday"
  | 4 => "Thursday"
  | 5 => "Friday"
  | _ => "Saturday"

private def noteClosedDay (e : End) (fileBy : Nat) : String :=
  s!"The court offices are closed on {iso e.day}. Cap. 1 s. 71(1A) appears to carry the period on to the next day they open, but no decision was found that applies it to Cap. 347. A claim filed after {iso fileBy} may be late."
private def noteClosure (c : Nat × Nat) : String :=
  s!"Some or all of the court registries were closed for most business from {iso c.1} to about {iso c.2}, and the dates could differ between courts. Cap. 1 s. 71(1A) may have carried the period on to the day the registry reopened. But in some closures the registries still took urgent documents, and in 2022 these included claims about to run out of time."
private def noteNotOnFile (e : End) : String :=
  s!"{iso e.day} is a {weekdayName e.day}. The public holidays for that time are not on file. If the court offices are closed that day, file before it."
private def noteFirstDay (e : End) : String :=
  s!"The period is taken to include its first day, because the right may have arisen, or the disability may have ended, as that day began ([2021] UKSC 19). Otherwise it would end on {iso e.later}. In HCPI 22/2012 the court used the later date for a person who had come of age, but did not discuss the point."
private def noteDisabilityContinues : String :=
  "Time does not run out while the disability continues. The period starts when it ends or the person dies (s. 22(1))."

/-- The long closure that a period ending on `e` may have run into. -/
def Calendar.closureAt (cal : Calendar) (e : End) : Option (Nat × Nat) :=
  (cal.longClosure e.day).or (cal.longClosure e.later)

/-- The last day on which a claim could still be in time, on any view that the tool knows of. -/
def Calendar.lastPossible (cal : Calendar) (e : End) (arguable? : Option End) : Nat :=
  match arguable? with
  | some a => max (cal.possibleEnd e) (cal.possibleEnd a)
  | none => cal.possibleEnd e

def statusOn (cal : Calendar) (e : End) (arguable? : Option End) (today : Nat) : Status :=
  if today ≤ cal.lastOpen e.day then .inTime
  else if today ≤ cal.lastPossible e arguable? then .unclear
  else .expired

/-- The long closures come first, because the holiday file does not show them. -/
def timing (cal : Calendar) (e : End) (arguable? : Option End) (today? : Option Nat) : Timing :=
  let lastSure := cal.lastOpen e.day
  let status? := today?.map (statusOn cal e arguable?)
  let daysLeft? := if status? == some .inTime then today?.map (lastSure - ·) else none
  let firstDay := if e.day != e.later then [noteFirstDay e] else []
  let live := status? != some .expired
  match cal.closureAt e with
  | some c =>
    { status? := status?, daysLeft? := daysLeft?, unsure := true, notes := noteClosure c :: firstDay }
  | none =>
    if cal.onFile [lastSure, e.day, e.later, cal.possibleEnd e] then
      let extended := cal.nextOpen e.later
      { fileBy? := some lastSure
        extended? := some extended
        status? := status?
        daysLeft? := daysLeft?
        unsure := lastSure != extended
        notes := (if cal.closed e.day && live then [noteClosedDay e lastSure] else []) ++ firstDay }
    else
      { status? := status?
        daysLeft? := daysLeft?
        unsure := live
        notes := (if live then [noteNotOnFile e] else []) ++ firstDay }

/-- A claim after a death that came too late: at best unclear. -/
def barredStatus (cal : Calendar) (arguable? : Option End) (today? : Option Nat) : Status :=
  match arguable? with
  | some a => if today?.all (fun t => decide (t ≤ cal.possibleEnd a)) then .unclear else .expired
  | none => .expired

structure LimitationResult where
  kind : ClaimKind
  clock : Clock
  barred : Bool
  revived : Bool
  time : Timing
  notes : List String
  unsure : Bool
  deriving Repr, DecidableEq

def LimitationResult.periodEnds? (r : LimitationResult) : Option YMD := r.clock.finish?.map (fun e => fromDayNum e.day)

def tierFor (unsure : Bool) : VerificationTier := if unsure then .tier1OfficialVectors else .tier3Lean4Proved

def LimitationResult.tier (r : LimitationResult) : VerificationTier := tierFor r.unsure

private def noteInjuredKnew : String :=
  "This assumes that the injured person knew on the day of the injury that it was significant, what caused it and who was responsible."
private def noteOnlySection22 : String :=
  "The injured person died after the ordinary 3 years, so only s. 22 leaves time to claim, and claimant_knowledge_date makes no difference."
private def noteClaimantKnew : String := "This assumes that the claimant knew the same facts by the date of death."
private def noteInnocentBuyer : String :=
  "Property that an innocent buyer has since bought cannot be claimed from that buyer by relying on s. 26 (s. 26(4))."
private def noteJudgmentInterest : String :=
  "Interest on the judgment debt can be recovered only for 6 years from the date it fell due (s. 4(4))."

def closingNotes (inp : LimitationInput) (c : Clock) (barred : Bool) : List String :=
  (if inp.kind.injury && inp.days.knowledge?.isNone then [noteInjuredKnew] else []) ++
  (if c.onlySection22 then [noteOnlySection22]
    else if inp.kind.afterDeath && inp.days.claimantKnowledge?.isNone && !barred then [noteClaimantKnew] else []) ++
  (if inp.days.discovery?.isSome then [noteInnocentBuyer] else []) ++
  (if inp.kind == .judgment then [noteJudgmentInterest] else [])

/-- The clock that decides, whether it is barred by the injured person's own clock, and whether it was revived. -/
def decidingClock (cal : Calendar) (inp : LimitationInput) : Clock × Bool × Bool :=
  if inp.kind.afterDeath then
    let (c, barred) := afterDeathClock cal inp.kind inp.days inp.accrual (inp.days.death?.getD inp.accrual)
    (c, barred, false)
  else
    let (c, revived) := acknowledged cal inp.kind inp.days inp.accrual inp.acknowledgments inp.atStartOfDay
    (c, false, revived)

def limitationCore (cal : Calendar) (inp : LimitationInput) : LimitationResult :=
  let (c, barred, revived) := decidingClock cal inp
  let today? := inp.assessment?.map toDayNum
  let time : Timing :=
    if barred then { status? := some (barredStatus cal c.arguable? today?) }
    else match c.finish? with
      | none => { status? := some .inTime, notes := [noteDisabilityContinues] }
      | some e => timing cal e c.arguable? today?
  { kind := inp.kind
    clock := c
    barred := barred
    revived := revived
    time := time
    notes := c.notes ++ time.notes ++ closingNotes inp c barred
    unsure := c.unsure || time.unsure }

/-! ## Limitation: input checks -/

private def increasing : List YMD → Bool
  | a :: b :: rest => after b a && increasing (b :: rest)
  | _ => true

private def require (ok : Bool) (message : String) : Except String Unit := if ok then .ok () else .error message

/-- `a?` is after `b?`, if both were given. -/
private def bothAfter (a? b? : Option YMD) : Bool :=
  match a?, b? with
  | some a, some b => after a b
  | _, _ => false

private def checkDisability (whose : String) (began? ended? : Option YMD) : Except String Unit := do
  require (ended?.isNone || began?.isSome) s!"{whose}disability_until needs {whose}disability_from."
  require (ended?.isNone || bothAfter ended? began?) s!"{whose}disability_until must be after {whose}disability_from."

private def checkKnownBy (field : String) (day? today? : Option YMD) : Except String Unit :=
  require (!bothAfter day? today?)
    s!"{field} must not be after assessment_date. If the claimant still did not know when the claim was issued, give the assessment_date as {field}. Do not leave it out."

private def checkDeath (d : Days) (accrual death : YMD) : Except String Unit := do
  require (!after accrual death) "death_date must not be before accrual_date."
  require (!d.knowledge?.any (after · death))
    "knowledge_date is about the injured person, so it must not be after death_date. If they died without knowing, give the death_date as knowledge_date. Do not leave it out."
  require (!d.injuredDisabilityUntil?.any (after · death)) "Omit injured_disability_until if the injured person died before that date."

/-- The checks that come before the tool reads `acknowledgment_dates`. -/
def checkFirstDates (inp : LimitationInput) : Except String Unit := do
  let d := inp.days
  let first := inp.kind.accrualFrom
  require (!after first inp.accrual)
    s!"accrual_date must be from {first.toISO} for {inp.kind.toSlug}. Claims that arose earlier are not covered. Do not enter a later date instead."
  require (!bothAfter (some inp.accrual) inp.assessment?) "assessment_date must not be before accrual_date."
  checkDisability "" d.disabilityFrom? d.disabilityUntil?
  checkDisability "injured_" d.injuredDisabilityFrom? d.injuredDisabilityUntil?

/-- The checks on dates that contradict each other, in the order of the Python handler. -/
def checkLimitation (inp : LimitationInput) : Except String Unit := do
  let d := inp.days
  let today? := inp.assessment?
  checkFirstDates inp
  require (increasing inp.acknowledgments) "acknowledgment_dates must be in order, earliest first, without repeats."
  require (!bothAfter (some inp.accrual) inp.acknowledgments.head?)
    "Leave out acknowledgment_dates before accrual_date. They do not affect the period."
  require (!bothAfter inp.acknowledgments.getLast? today?) "Leave out acknowledgment_dates after assessment_date."
  require (!bothAfter d.death? today?) "death_date must not be after assessment_date."
  require (!bothAfter d.negligentAct? today?)
    "negligent_act_date must not be after assessment_date. If there were several acts, give the last one before the claim is issued."
  if inp.kind.afterDeath then
    checkKnownBy "claimant_knowledge_date" d.claimantKnowledge? today?
    checkDeath d inp.accrual (d.death?.getD inp.accrual)
  else
    checkKnownBy "knowledge_date" d.knowledge? today?
    checkKnownBy "discovery_date" d.discovery? today?

def evalLimitation (cal : Calendar) (inp : LimitationInput) : Except String LimitationResult := do
  checkLimitation inp
  return limitationCore cal inp

/-! ## Limitation: JSON -/

private def jOpt {α : Type} (f : α → String) : Option α → String
  | some a => f a
  | none => "null"

private def jDay (z : Nat) : String := jStr (iso z)

def LimitationResult.expiryNote? (r : LimitationResult) : Option String :=
  let outOfTime := r.time.status? == some .expired || r.time.status? == some .unclear
  if r.kind == .recoverLand then some "When the period ends, the owner's title to the land ends too (s. 17)."
  else if r.kind.injury then some "The court may still allow a late claim if that is fair to both sides (s. 30)."
  else if outOfTime then some "A late claim is not refused automatically. The defendant has to raise the time limit as a defence."
  else none

private def limitationScopeNote : String :=
  "A claim is brought when the court issues it, not when it is posted or served. A gale or black rainstorm warning can also close the court offices. Another Ordinance or an international convention may set a shorter period, and then Cap. 347 does not apply (s. 40). A contract may also set one."

private def tierFields (unsure : Bool) (theorems : List String) : List (String × String) := [
  ("verification_tier", jStr (tierFor unsure).toSlug),
  ("lean_theorems", jArr ((if unsure then [] else theorems).map jStr))
]

def limitationJson (r : LimitationResult) (theorems : List String) : String :=
  jObj ([
    ("ok", jBool true),
    ("mode", jStr "limitation"),
    ("claim_type", jStr r.kind.toSlug),
    ("period_ends", jOpt (fun d => jStr d.toISO) r.periodEnds?),
    ("file_by", jOpt jDay r.time.fileBy?),
    ("last_day_if_extended", jOpt jDay r.time.extended?),
    ("status", jOpt (fun s => jStr s.toSlug) r.time.status?),
    ("days_left", jOpt jNat r.time.daysLeft?),
    ("years", jNat r.kind.years),
    ("time_runs_from", jOpt (fun d => jStr d.toISO) r.clock.runsFrom?),
    ("time_runs_from_field", jOpt (fun x => jStr x.toSlug) r.clock.reason?),
    ("sections", jArr (r.clock.sections.eraseDups.map (fun s => jStr ("Cap. 347 s. " ++ s.toSlug)))),
    ("revived_by_acknowledgment", jBool r.revived),
    ("title_ends_with_the_period", jBool (r.kind == .recoverLand)),
    ("court_may_allow_late_claim", jBool r.kind.injury),
    ("expiry_note", jOpt jStr r.expiryNote?),
    ("scope_note", jStr limitationScopeNote),
    ("notes", jArr (r.notes.map jStr))
  ] ++ tierFields r.unsure theorems)

/-! ## Forum: the limits (`facts/cap347_cap336_limitation_forum.json`) -/

structure Limits where
  inForceFrom : YMD
  smallClaimsCents : Nat
  districtMoneyCents : Nat
  districtLandValueCents : Nat
  districtEquityCents : Nat
  districtEquityLandCents : Nat
  deriving Repr, DecidableEq

def limits2003 : Limits := {
  inForceFrom := { year := 2003, month := 12, day := 1 }
  smallClaimsCents := 5000000
  districtMoneyCents := 100000000
  districtLandValueCents := 24000000
  districtEquityCents := 100000000
  districtEquityLandCents := 300000000 }

def limits2018 : Limits := {
  inForceFrom := { year := 2018, month := 12, day := 3 }
  smallClaimsCents := 7500000
  districtMoneyCents := 300000000
  districtLandValueCents := 32000000
  districtEquityCents := 300000000
  districtEquityLandCents := 700000000 }

/-- The limits in force on the day the claim is filed. Earlier than 2003-12-01 is refused before this. -/
def limitsOn (filed : YMD) : Limits := if after limits2018.inForceFrom filed then limits2003 else limits2018

inductive Proceeding where
  | money | sumUnderOrdinance | recoveryOfLand | landTitle | equity
  deriving Repr, DecidableEq

def Proceeding.toSlug : Proceeding → String
  | .money => "money"
  | .sumUnderOrdinance => "sum_under_ordinance"
  | .recoveryOfLand => "recovery_of_land"
  | .landTitle => "land_title"
  | .equity => "equity"

def Proceeding.all : List Proceeding := [.money, .sumUnderOrdinance, .recoveryOfLand, .landTitle, .equity]

def Proceeding.forMoney : Proceeding → Bool
  | .money | .sumUnderOrdinance => true
  | _ => false

def Proceeding.onlyLand : Proceeding → Bool
  | .recoveryOfLand | .landTitle => true
  | _ => false

inductive LandInvolved where
  | none | partly | wholly
  deriving Repr, DecidableEq

def LandInvolved.toSlug : LandInvolved → String
  | .none => "none"
  | .partly => "partly"
  | .wholly => "wholly"

def LandInvolved.all : List LandInvolved := [.none, .partly, .wholly]

inductive Court where
  | smallClaims | district | firstInstance
  deriving Repr, DecidableEq

def Court.toSlug : Court → String
  | .smallClaims => "small_claims_tribunal"
  | .district => "district_court"
  | .firstInstance => "court_of_first_instance"

def Court.rank : Court → Nat
  | .smallClaims => 0
  | .district => 1
  | .firstInstance => 2

structure ForumInput where
  kind : Proceeding
  filed : YMD
  claim? : Option Nat := none
  deductions? : Option Nat := none
  nonLand? : Option Nat := none
  rent? : Option Nat := none
  rateable? : Option Nat := none
  annual? : Option Nat := none
  land? : Option LandInvolved := none
  title : Bool := false
  otherRelief : Bool := false
  excluded : Bool := false
  deriving Repr, DecidableEq

/-! ## Forum: which court -/

/-- Whether the least of the values is within the limit. `none` if the known ones are over it and another is missing. -/
def within (values : List (Option Nat)) (limit : Nat) : Option Bool :=
  if values.any (fun v => v.any (fun x => decide (x ≤ limit))) then some true
  else if values.all Option.isSome then some false
  else none

/-- The amount that counts: after admitted deductions (s. 32(2)), or the value in equity. `none` if only the land counts. -/
def ForumInput.amount? (inp : ForumInput) : Option Nat :=
  if inp.kind.forMoney then some (inp.claim?.getD 0 - inp.deductions?.getD 0)
  else if inp.kind == .equity then inp.claim? else none

/-- No rent means that the land is not let, so the rent is not a missing value. -/
def ForumInput.rentIfLet (inp : ForumInput) : List (Option Nat) := if inp.rent?.isSome then [inp.rent?] else []

/-- s. 36 looks at the lower of the rateable value and the annual value. -/
def ForumInput.byTitle (inp : ForumInput) (l : Limits) : Option Bool :=
  within [inp.rateable?, inp.annual?] l.districtLandValueCents

/-- ss. 35 and 37(4) look at the least of the rent, the rateable value and the annual value. -/
def ForumInput.byAllValues (inp : ForumInput) (l : Limits) : Option Bool :=
  within (inp.rentIfLet ++ [inp.rateable?, inp.annual?]) l.districtLandValueCents

/-- Whether the value of the land lets the District Court hear the case. -/
def ForumInput.landWithin (inp : ForumInput) (l : Limits) : Option Bool :=
  if inp.title then (if inp.kind == .equity then inp.byAllValues l else inp.byTitle l)
  else if inp.kind.onlyLand then inp.byAllValues l
  else some true

/-- The higher limit in equity: the case is wholly about land, or its other part is within the ordinary limit (s. 37(2)). -/
def ForumInput.equityOnLand (inp : ForumInput) (l : Limits) : Bool :=
  inp.land? == some .wholly || (inp.land? == some .partly && inp.nonLand?.any (fun x => decide (x ≤ l.districtEquityCents)))

def ForumInput.districtLimit (inp : ForumInput) (l : Limits) : Nat :=
  if inp.kind.forMoney then l.districtMoneyCents
  else if inp.kind.onlyLand then l.districtLandValueCents
  else if inp.equityOnLand l then l.districtEquityLandCents else l.districtEquityCents

/-- A claim of the kind that the tribunal hears, whatever its amount. -/
def ForumInput.small (inp : ForumInput) : Bool := inp.kind.forMoney && !inp.otherRelief && !inp.excluded

def ForumInput.inTribunal (inp : ForumInput) (l : Limits) : Bool :=
  inp.small && inp.amount?.any (fun a => decide (a ≤ l.smallClaimsCents))

def ForumInput.inDistrict (inp : ForumInput) (l : Limits) : Bool :=
  inp.landWithin l == some true && inp.amount?.all (fun a => decide (a ≤ inp.districtLimit l))

def courtFor (inp : ForumInput) (l : Limits) : Court :=
  if inp.inTribunal l then .smallClaims else if inp.inDistrict l then .district else .firstInstance

structure GiveUp where
  court : Court
  cents : Nat
  deriving Repr, DecidableEq

/-- The part of a money claim that the claimant could give up to use a lower court. -/
def giveUpFor (inp : ForumInput) (l : Limits) : Option GiveUp :=
  if inp.kind.forMoney then
    let amount := inp.amount?.getD 0
    if inp.small && decide (l.smallClaimsCents < amount) && courtFor inp l == .district then
      some { court := .smallClaims, cents := amount - l.smallClaimsCents }
    else if inp.landWithin l == some true && decide (inp.districtLimit l < amount) then
      some { court := .district, cents := amount - inp.districtLimit l }
    else none
  else none

/-- Only the rent is within the limit, and s. 36 does not count the rent. -/
def ForumInput.onlyRentWithin (inp : ForumInput) (l : Limits) : Bool :=
  inp.title && inp.landWithin l == some true && inp.byTitle l != some true

/-- Another value of the land, which was not given, could decide. -/
def ForumInput.valueMissing (inp : ForumInput) (l : Limits) : Bool := inp.landWithin l == none && !inp.inTribunal l

/-- The tribunal is an answer, or an option, but the case turns on who owns land. -/
def ForumInput.titleInTribunal (inp : ForumInput) (l : Limits) : Bool :=
  inp.title && (courtFor inp l == .smallClaims || (giveUpFor inp l).any (·.court == .smallClaims))

def forumUnsure (inp : ForumInput) (l : Limits) : Bool :=
  inp.onlyRentWithin l || inp.valueMissing l || inp.titleInTribunal l

structure ForumResult where
  input : ForumInput
  limits : Limits
  court : Court
  giveUp? : Option GiveUp
  unsure : Bool
  deriving Repr, DecidableEq

def ForumResult.tier (r : ForumResult) : VerificationTier := tierFor r.unsure

def forumCore (inp : ForumInput) : ForumResult :=
  let l := limitsOn inp.filed
  { input := inp, limits := l, court := courtFor inp l, giveUp? := giveUpFor inp l, unsure := forumUnsure inp l }

/-! ## Forum: input checks -/

/-- The checks that come before the tool reads `land_involved`. -/
def checkForumValues (inp : ForumInput) : Except String Unit := do
  require (!(inp.title && inp.rateable?.isNone)) "land_title_in_question needs rateable_value_cents."
  require (inp.title || inp.kind.onlyLand || (inp.rent?.isNone && inp.rateable?.isNone && inp.annual?.isNone))
    s!"For {inp.kind.toSlug}, give the rent or value of the land only with land_title_in_question true."
  require (!inp.kind.forMoney || decide (inp.deductions?.getD 0 < inp.claim?.getD 0))
    "claim_cents must be more than admitted_deductions_cents."

def checkForumEquity (inp : ForumInput) : Except String Unit := do
  require (inp.kind != .equity || ((inp.land? == some .partly) == inp.nonLand?.isSome))
    "Give non_land_cents if, and only if, land_involved is partly."
  require (inp.kind != .equity || !inp.nonLand?.any (fun x => decide (inp.claim?.getD 0 < x)))
    "non_land_cents is part of claim_cents, so it must not be more than claim_cents."
  require (inp.kind != .equity || !(inp.title && inp.land? == some .none))
    "land_title_in_question does not fit land_involved none."

def evalForum (inp : ForumInput) : Except String ForumResult := do
  require (!after limits2003.inForceFrom inp.filed)
    s!"filing_date must use YYYY-MM-DD and be from {limits2003.inForceFrom.toISO} to {lastDate.toISO}."
  checkForumValues inp
  checkForumEquity inp
  return forumCore inp

/-! ## Forum: JSON -/

def ForumResult.sections (r : ForumResult) : List String :=
  if r.court == .smallClaims then ["Cap. 338 s. 5 and Schedule"]
  else
    (match r.input.kind with
      | .money => ["Cap. 336 s. 32"]
      | .sumUnderOrdinance => ["Cap. 336 s. 33"]
      | .recoveryOfLand => ["Cap. 336 s. 35"]
      | .landTitle => ["Cap. 336 s. 36"]
      | .equity => ["Cap. 336 s. 37"]) ++
    (if r.input.title then [if r.input.kind == .equity then "Cap. 336 s. 37(4)" else "Cap. 336 s. 36"] else [])

/-- Where the claim belongs if the tribunal cannot decide who owns land. -/
private def otherCourt (within? : Option Bool) : String :=
  match within? with
  | some true => "the District Court"
  | some false => "the Court of First Instance"
  | none => "the District Court if the annual value is within its limit for land, and otherwise in the Court of First Instance"

def ForumResult.notes (r : ForumResult) : List String :=
  let inp := r.input
  let l := r.limits
  let equity := inp.kind == .equity
  (if inp.onlyRentWithin l then
    ["Only the rent is within the limit for land. The rent counts under s. 37(4) but not under s. 36, which also deals with title to land, and no decision was found on which applies here. The case may belong in the Court of First Instance."]
    else []) ++
  (if equity && !inp.title && inp.land? != some .none then
    ["If the case will also decide who owns land, or who may have possession of it, set land_title_in_question: the value of the land then matters too (s. 37(4))."]
    else []) ++
  (if equity && inp.title then
    ["If the claim is only about who owns the land, use land_title: only the rateable value and the annual value count then (Cap. 336 s. 36)."]
    else []) ++
  (if inp.valueMissing l then
    ["The land values given are over the District Court's limit. The lowest value decides, so another value that was not given could bring the case within it."]
    else []) ++
  (match r.court with
    | .smallClaims =>
      [(if inp.title then "If the tribunal can hear this claim, no other court may, " else "No other court may hear this claim, ")
        ++ "except on a transfer (Cap. 338 ss. 5(2) and 7)."] ++
      (if inp.deductions?.any (fun x => x != 0) then
        ["Claim only the balance in the tribunal. Cap. 338 has no rule like Cap. 336 s. 32(2) that takes admitted deductions off a larger claim."]
        else [])
    | .district =>
      ["If this claim is started in the Court of First Instance, that court must normally transfer it to the District Court (Cap. 336 s. 43)."]
    | .firstInstance => []) ++
  (if inp.titleInTribunal l then
    [s!"It is not settled that the tribunal can decide who owns land. The Schedule to Cap. 338 does not exclude it, but in [2022] HKCFI 2305 (HCSA 18/2022, para. 11, in Chinese), about a flat left by someone who had died, the court said that a dispute over who owned the flat was outside the tribunal's jurisdiction. If that applies, the claim belongs in {otherCourt (inp.landWithin l)} (Cap. 336 s. 36)."]
    else []) ++
  (if r.giveUp?.isSome then
    ["A claimant may give up the part of the claim over the limit to use the lower court. That part cannot be claimed later. Splitting one claim into several does not work (Cap. 336 s. 45 and Cap. 338 s. 8)."]
    else []) ++
  (if inp.otherRelief then
    ["Check that the court can also grant the other relief. The District Court has separate limits for injunctions and declarations (Cap. 336 s. 52)."]
    else []) ++
  (if inp.kind == .recoveryOfLand then
    ["The Lands Tribunal can also order a tenant to give up premises (Cap. 17 s. 8(6))."] else [])

private def giveUpJson (g : GiveUp) : String :=
  jObj [
    ("court", jStr g.court.toSlug),
    ("give_up_cents", jNat g.cents),
    ("section", jStr (if g.court == .smallClaims then "Cap. 338 s. 9" else "Cap. 336 s. 34"))
  ]

private def forumScopeNote : String :=
  "This looks only at the limits on value and the kind of claim. Labour, family, probate, admiralty, employees' compensation and tax cases have their own courts or rules."

def forumJson (r : ForumResult) (theorems : List String) : String :=
  let inp := r.input
  let l := r.limits
  jObj ([
    ("ok", jBool true),
    ("mode", jStr "forum"),
    ("proceeding_type", jStr inp.kind.toSlug),
    ("court", jStr r.court.toSlug),
    ("amount_counted_cents", jOpt jNat inp.amount?),
    ("district_court_limit_cents", jNat (inp.districtLimit l)),
    ("district_court_land_value_limit_cents",
      if inp.title || inp.kind.onlyLand then jNat l.districtLandValueCents else "null"),
    ("small_claims_limit_cents", if inp.small then jNat l.smallClaimsCents else "null"),
    ("limits_in_force_from", jStr l.inForceFrom.toISO),
    ("if_excess_given_up", jArr (r.giveUp?.toList.map giveUpJson)),
    ("sections", jArr (r.sections.map jStr)),
    ("scope_note", jStr forumScopeNote),
    ("notes", jArr (r.notes.map jStr))
  ] ++ tierFields r.unsure theorems)

/-! ## Proofs: dates and day numbers -/

/-- A date that exists in the calendar. `parseISO` returns no other. -/
def ValidDate (d : YMD) : Prop :=
  1 ≤ d.year ∧ 1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ daysInMonth d.year d.month

theorem parsed_date_is_valid (s : String) (d : YMD) (h : parseISO s = some d) : ValidDate d := by
  unfold parseISO at h
  split at h
  · split at h
    · split at h
      · dsimp only at h
        split at h
        · rename_i hc
          simp only [Bool.and_eq_true, decide_eq_true_eq] at hc
          cases h
          refine ⟨?_, ?_, ?_, ?_, ?_⟩ <;> dsimp only <;> omega
        · cases h
      · cases h
    · cases h
  · cases h

private theorem leap_iff (y : Nat) : isLeapYear y = true ↔ (y % 4 = 0 ∧ y % 100 ≠ 0) ∨ y % 400 = 0 := by
  simp [isLeapYear]

/-- Days before the month, in a year that starts in March. -/
private def monthStart (m : Nat) : Nat :=
  match m with
  | 3 => 0 | 4 => 31 | 5 => 61 | 6 => 92 | 7 => 122 | 8 => 153 | 9 => 184 | 10 => 214 | 11 => 245 | 12 => 275 | 1 => 306 | _ => 337

/-- The day number of 1 March in the year in which `d` falls, if years start in March. -/
private def marchYear (d : YMD) : Nat := if d.month ≤ 2 then d.year - 1 else d.year

private def yearStart (y : Nat) : Nat := y * 365 + y / 4 - y / 100 + y / 400

private theorem toDayNum_eq (d : YMD) (h : ValidDate d) :
    toDayNum d = yearStart (marchYear d) + monthStart d.month + d.day - 1 := by
  obtain ⟨hy, hm1, hm2, hd1, _⟩ := h
  have hmonth : (153 * (if d.month > 2 then d.month - 3 else d.month + 9) + 2) / 5 = monthStart d.month := by
    have : d.month = 1 ∨ d.month = 2 ∨ d.month = 3 ∨ d.month = 4 ∨ d.month = 5 ∨ d.month = 6 ∨ d.month = 7 ∨ d.month = 8 ∨
        d.month = 9 ∨ d.month = 10 ∨ d.month = 11 ∨ d.month = 12 := by omega
    rcases this with h | h | h | h | h | h | h | h | h | h | h | h <;> rw [h] <;> rfl
  have key : ∀ y : Nat, y / 400 * 146097 + ((y - y / 400 * 400) * 365 + (y - y / 400 * 400) / 4 - (y - y / 400 * 400) / 100) =
      yearStart y := by
    intro y
    unfold yearStart
    omega
  unfold toDayNum
  dsimp only
  rw [hmonth, ← key (marchYear d)]
  unfold marchYear
  omega

/-- The place of the month in a year that starts in March. -/
private def monthRank (m : Nat) : Nat := if m ≤ 2 then m + 9 else m - 3

private theorem month_cases {m : Nat} (h1 : 1 ≤ m) (h2 : m ≤ 12) :
    m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨ m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega

private theorem monthStart_eq {m : Nat} (h1 : 1 ≤ m) (h2 : m ≤ 12) : monthStart m = (153 * monthRank m + 2) / 5 := by
  rcases month_cases h1 h2 with h | h | h | h | h | h | h | h | h | h | h | h <;> rw [h] <;> rfl

private theorem month_fits (d : YMD) (h : ValidDate d) (hm : d.month ≠ 2) :
    monthStart d.month + d.day ≤ (153 * (monthRank d.month + 1) + 2) / 5 := by
  obtain ⟨_, hm1, hm2, _, hd⟩ := h
  rcases month_cases hm1 hm2 with h | h | h | h | h | h | h | h | h | h | h | h <;> rw [h] at hd ⊢ <;>
    simp [daysInMonth, monthStart, monthRank] at hd ⊢ <;> omega

private theorem yearStart_step (M : Nat) :
    yearStart (M + 1) = yearStart M + 365 + (if isLeapYear (M + 1) then 1 else 0) := by
  have h4 : ((M + 1) % 4 = 0 ∧ (M + 1) / 4 = M / 4 + 1) ∨ ((M + 1) % 4 ≠ 0 ∧ (M + 1) / 4 = M / 4) := by omega
  have h100 : ((M + 1) % 100 = 0 ∧ (M + 1) / 100 = M / 100 + 1) ∨ ((M + 1) % 100 ≠ 0 ∧ (M + 1) / 100 = M / 100) := by omega
  have h400 : ((M + 1) % 400 = 0 ∧ (M + 1) / 400 = M / 400 + 1) ∨ ((M + 1) % 400 ≠ 0 ∧ (M + 1) / 400 = M / 400) := by omega
  have ha : (M + 1) % 100 = 0 → (M + 1) % 4 = 0 := by omega
  have hb : (M + 1) % 400 = 0 → (M + 1) % 100 = 0 := by omega
  have hc : M / 100 ≤ M := Nat.div_le_self _ _
  have hleap := leap_iff (M + 1)
  unfold yearStart
  generalize (M + 1) / 4 = q4' at *
  generalize (M + 1) / 100 = q100' at *
  generalize (M + 1) / 400 = q400' at *
  generalize M / 4 = q4 at *
  generalize M / 100 = q100 at *
  generalize M / 400 = q400 at *
  generalize (M + 1) % 4 = r4 at *
  generalize (M + 1) % 100 = r100 at *
  generalize (M + 1) % 400 = r400 at *
  rcases h4 with ⟨h4, rfl⟩ | ⟨h4, rfl⟩ <;> rcases h100 with ⟨h100, rfl⟩ | ⟨h100, rfl⟩ <;>
    rcases h400 with ⟨h400, rfl⟩ | ⟨h400, rfl⟩ <;> simp [h4, h100, h400] at ha hb hleap <;> simp [hleap] <;> omega

private theorem year_fits (d : YMD) (h : ValidDate d) :
    yearStart (marchYear d) + monthStart d.month + d.day ≤ yearStart (marchYear d + 1) := by
  rw [yearStart_step]
  by_cases hm : d.month = 2
  · obtain ⟨hy, _, _, _, hd⟩ := h
    have he : marchYear d + 1 = d.year := by unfold marchYear; rw [hm]; simp; omega
    rw [he]
    rw [hm] at hd ⊢
    simp only [daysInMonth, monthStart] at hd ⊢
    split at hd <;> simp_all <;> omega
  · have := month_fits d h hm
    obtain ⟨_, hm1, hm2, _, _⟩ := h
    have hr : monthRank d.month ≤ 10 := by unfold monthRank; split <;> omega
    omega

private theorem yearStart_mono {a b : Nat} (h : a ≤ b) : yearStart a ≤ yearStart b := by
  induction b with
  | zero => rw [Nat.le_zero.mp h]; exact Nat.le_refl _
  | succ n ih =>
    by_cases hn : a = n + 1
    · rw [hn]; exact Nat.le_refl _
    · have := ih (by omega)
      rw [yearStart_step]
      omega

private theorem day_lt (d : YMD) (h : ValidDate d) : d.day ≤ 31 := by
  obtain ⟨_, hm1, hm2, _, hd⟩ := h
  rcases month_cases hm1 hm2 with h | h | h | h | h | h | h | h | h | h | h | h <;> rw [h] at hd <;>
    simp only [daysInMonth] at hd <;> first | omega | (split at hd <;> omega)

private theorem toDayNum_strict (a b : YMD) (ha : ValidDate a) (hb : ValidDate b) (h : a.toKey < b.toKey) :
    toDayNum a < toDayNum b := by
  rw [toDayNum_eq a ha, toDayNum_eq b hb]
  have hda := day_lt a ha
  have hdb := day_lt b hb
  have hfa := year_fits a ha
  have hma := month_fits a ha
  have hsa := monthStart_eq ha.2.1 ha.2.2.1
  have hsb := monthStart_eq hb.2.1 hb.2.2.1
  obtain ⟨hya, hma1, hma2, hda1, _⟩ := ha
  obtain ⟨hyb, hmb1, hmb2, hdb1, _⟩ := hb
  unfold YMD.toKey at h
  have hM : marchYear a ≤ marchYear b := by
    unfold marchYear
    split <;> split <;> omega
  by_cases hlt : marchYear a < marchYear b
  · have := yearStart_mono (show marchYear a + 1 ≤ marchYear b by omega)
    omega
  · have heq : marchYear a = marchYear b := by omega
    rw [heq]
    have hr : monthRank a.month < monthRank b.month ∨ (a.month = b.month ∧ a.day < b.day) := by
      unfold marchYear at heq
      unfold monthRank
      by_cases ha2 : a.month ≤ 2 <;> by_cases hb2 : b.month ≤ 2 <;> simp only [ha2, hb2, ↓reduceIte] at heq ⊢ <;> omega
    rcases hr with hr | ⟨hr, hd⟩
    · have hne : a.month ≠ 2 := by
        intro h2
        simp only [h2, monthRank, Nat.le_refl, ↓reduceIte] at hr
        split at hr <;> omega
      have := hma hne
      omega
    · rw [hr]
      omega

/-- Day numbers put the dates of the calendar in the same order as year, month and day. -/
theorem day_numbers_keep_the_order (a b : YMD) (ha : ValidDate a) (hb : ValidDate b) :
    (toDayNum a < toDayNum b ↔ a.toKey < b.toKey) ∧ (toDayNum a ≤ toDayNum b ↔ a.toKey ≤ b.toKey) := by
  have h1 := toDayNum_strict a b ha hb
  have h2 := toDayNum_strict b a hb ha
  have h3 : a.toKey = b.toKey → toDayNum a = toDayNum b := by
    intro h
    have hda := day_lt a ha
    have hdb := day_lt b hb
    obtain ⟨_, _, hma, _, _⟩ := ha
    obtain ⟨_, _, hmb, _, _⟩ := hb
    unfold YMD.toKey at h
    have : a = b := by
      cases a; cases b
      simp only [YMD.mk.injEq] at *
      omega
    rw [this]
  constructor <;> constructor <;> intro h <;> omega

private theorem split_year (M : Nat) : ∃ e a b c, M = 400 * e + 100 * a + 4 * b + c ∧ a < 4 ∧ b < 25 ∧ c < 4 ∧
    yearStart M = 146097 * e + (36524 * a + 1461 * b + 365 * c) := by
  refine ⟨M / 400, M % 400 / 100, M % 100 / 4, M % 4, by omega, by omega, by omega, by omega, ?_⟩
  have h1 : M = 400 * (M / 400) + 100 * (M % 400 / 100) + 4 * (M % 100 / 4) + M % 4 := by omega
  have h2 : M / 4 = 100 * (M / 400) + 25 * (M % 400 / 100) + M % 100 / 4 := by omega
  have h3 : M / 100 = 4 * (M / 400) + M % 400 / 100 := by omega
  unfold yearStart
  generalize M / 400 = e at *
  generalize M % 400 / 100 = a at *
  generalize M % 100 / 4 = b at *
  generalize M % 4 = c at *
  rw [h2, h3]
  omega

private theorem year_of_era (a b c p : Nat) (ha : a < 4) (hb : b < 25) (hc : c < 4) (hp : p ≤ 365)
    (hleap : p = 365 → c = 3 ∧ (b = 24 → a = 3)) (D : Nat) (hD : D = 36524 * a + 1461 * b + 365 * c + p) :
    D < 146097 ∧ (D - D / 1460 + D / 36524 - D / 146096) / 365 = 100 * a + 4 * b + c := by
  have h1 : D / 1460 = 25 * a + b + (if 24 * a + b + 365 * c + p < 1460 then 0 else 1) := by split <;> omega
  have h2 : D / 36524 = a + D / 146096 := by
    by_cases h : D = 146096
    · have : a = 3 := by omega
      rw [h, this]
    · have : D < 146096 := by omega
      have h0 : D / 146096 = 0 := Nat.div_eq_of_lt this
      rw [h0]
      omega
  refine ⟨by omega, ?_⟩
  have h3 : D - D / 1460 + D / 36524 - D / 146096 = D - D / 1460 + a := by omega
  rw [h3, h1]
  clear h1 h2 h3
  split
  · have h4 : D - (25 * a + b + 0) + a = 365 * (100 * a + 4 * b + c) + p := by omega
    rw [h4]
    omega
  · have h4 : D - (25 * a + b + 1) + a = 365 * (100 * a + 4 * b + c) + (p - 1) := by omega
    rw [h4]
    omega

private theorem month_of_day {m d : Nat} (h1 : 1 ≤ m) (h2 : m ≤ 12) (hd : 1 ≤ d)
    (hfit : m ≠ 2 → monthStart m + d ≤ (153 * (monthRank m + 1) + 2) / 5) (h366 : monthStart m + d ≤ 366) :
    (5 * (monthStart m + d - 1) + 2) / 153 = monthRank m := by
  rcases month_cases h1 h2 with h | h | h | h | h | h | h | h | h | h | h | h <;> subst h <;>
    simp [monthStart, monthRank] at hfit h366 ⊢ <;> omega

/-- `fromDayNum` finds the March year `100 * a + 4 * b + c + 400 * e` and the day `p` in it. -/
private theorem fromDayNum_eq (e a b c p : Nat) (ha : a < 4) (hb : b < 25) (hc : c < 4) (hp : p ≤ 365)
    (hleap : p = 365 → c = 3 ∧ (b = 24 → a = 3)) (r : Nat) (hr : (5 * p + 2) / 153 = r) :
    fromDayNum (146097 * e + (36524 * a + 1461 * b + 365 * c + p)) =
      { year := if (if r < 10 then r + 3 else r - 9) ≤ 2 then 100 * a + 4 * b + c + e * 400 + 1 else 100 * a + 4 * b + c + e * 400
        month := if r < 10 then r + 3 else r - 9
        day := p - (153 * r + 2) / 5 + 1 } := by
  obtain ⟨hD, hyoe⟩ := year_of_era a b c p ha hb hc hp hleap _ rfl
  have hdoy : 36524 * a + 1461 * b + 365 * c + p -
      (365 * (100 * a + 4 * b + c) + (100 * a + 4 * b + c) / 4 - (100 * a + 4 * b + c) / 100) = p := by
    have h1 : (100 * a + 4 * b + c) / 4 = 25 * a + b := by omega
    have h2 : (100 * a + 4 * b + c) / 100 = a := by omega
    rw [h1, h2]
    omega
  generalize 36524 * a + 1461 * b + 365 * c + p = D at *
  have he : (146097 * e + D) / 146097 = e := by omega
  have hdoe : 146097 * e + D - e * 146097 = D := by omega
  unfold fromDayNum
  dsimp only
  rw [he, hdoe, hyoe, hdoy, hr]

/-- The date printed for a day number is the date that it came from. -/
theorem day_number_round_trip (d : YMD) (h : ValidDate d) : fromDayNum (toDayNum d) = d := by
  have hz := toDayNum_eq d h
  have hfit := year_fits d h
  have hmf := month_fits d h
  have hms := monthStart_eq h.2.1 h.2.2.1
  rw [yearStart_step] at hfit
  obtain ⟨hy, hm1, hm2, hd1, _⟩ := h
  have h366 : monthStart d.month + d.day ≤ 366 := by split at hfit <;> omega
  have hmd := month_of_day hm1 hm2 hd1 hmf h366
  obtain ⟨e, a, b, c, hM, ha, hb, hc, hs⟩ := split_year (marchYear d)
  have hp : monthStart d.month + d.day - 1 = 365 → c = 3 ∧ (b = 24 → a = 3) := by
    intro hp
    have hl : isLeapYear (marchYear d + 1) = true := by
      cases hl : isLeapYear (marchYear d + 1) with
      | true => rfl
      | false => rw [hl] at hfit; simp at hfit; omega
    have := (leap_iff (marchYear d + 1)).mp hl
    rw [hM] at this
    clear hz hfit hmf hms hmd hs hM
    omega
  have hz' : toDayNum d = 146097 * e + (36524 * a + 1461 * b + 365 * c + (monthStart d.month + d.day - 1)) := by
    rw [hz, hs]
    omega
  rw [hz', fromDayNum_eq e a b c _ ha hb hc (by omega) hp _ hmd]
  have hday : monthStart d.month + d.day - 1 - (153 * monthRank d.month + 2) / 5 + 1 = d.day := by
    rw [← hms]
    omega
  have hmonth : (if monthRank d.month < 10 then monthRank d.month + 3 else monthRank d.month - 9) = d.month := by
    clear hz hfit hmf hms hmd hs hM hz' hday
    unfold monthRank
    by_cases h2 : d.month ≤ 2 <;> simp only [h2, ↓reduceIte] <;> split <;> omega
  have hyear : (if d.month ≤ 2 then 100 * a + 4 * b + c + e * 400 + 1 else 100 * a + 4 * b + c + e * 400) = d.year := by
    clear hz hfit hmf hms hmd hs hz' hday hmonth
    unfold marchYear at hM
    split at hM <;> split <;> omega
  rw [hday, hmonth, hyear]

/-! ### The same date in a later year -/

/-- Counting by the calendar year always gives a date that exists. -/
private theorem anniversary_is_valid (d : YMD) (n : Nat) (h : ValidDate d) : ValidDate (anniversary d n) := by
  obtain ⟨hy, hm1, hm2, hd1, _⟩ := h
  have : 28 ≤ daysInMonth (d.year + n) d.month := by
    rcases month_cases hm1 hm2 with h | h | h | h | h | h | h | h | h | h | h | h <;> rw [h] <;> simp only [daysInMonth] <;>
      first | omega | (split <;> omega)
  unfold ValidDate anniversary
  dsimp only
  omega

/-- The date stays the same, except that 29 February becomes 28 February in a year without one. -/
theorem anniversary_keeps_the_date (d : YMD) (n : Nat) (h : ValidDate d) :
    anniversary d n = { year := d.year + n, month := d.month
                        day := if d.month = 2 ∧ d.day = 29 ∧ isLeapYear (d.year + n) = false then 28 else d.day } := by
  obtain ⟨hy, hm1, hm2, hd1, hd2⟩ := h
  unfold anniversary
  congr 1
  rcases month_cases hm1 hm2 with h | h | h | h | h | h | h | h | h | h | h | h <;> rw [h] at hd2 ⊢ <;>
    simp only [daysInMonth] at hd2 ⊢ <;> simp <;> try omega
  have h29 : d.day ≤ 29 := by split at hd2 <;> omega
  by_cases h : d.day = 29
  · rw [h]
    cases isLeapYear (d.year + n) <;> rfl
  · cases isLeapYear (d.year + n) <;> simp [h] <;> omega

/-- A later start never gives an earlier end. -/
theorem anniversary_keeps_the_order (a b : YMD) (n : Nat) (ha : ValidDate a) (hb : ValidDate b)
    (h : toDayNum a ≤ toDayNum b) : toDayNum (anniversary a n) ≤ toDayNum (anniversary b n) := by
  rw [(day_numbers_keep_the_order _ _ (anniversary_is_valid a n ha) (anniversary_is_valid b n hb)).2]
  have hk := (day_numbers_keep_the_order a b ha hb).2.mp h
  have hda := day_lt a ha
  have hdb := day_lt b hb
  rw [anniversary_keeps_the_date a n ha, anniversary_keeps_the_date b n hb]
  obtain ⟨_, hma1, hma2, _, _⟩ := ha
  obtain ⟨_, hmb1, hmb2, _, _⟩ := hb
  unfold YMD.toKey at hk ⊢
  dsimp only
  by_cases hy : a.year = b.year
  · rw [hy, Nat.add_assoc, Nat.add_assoc] at hk ⊢
    have hk := Nat.le_of_add_le_add_left hk
    apply Nat.add_le_add_left
    generalize isLeapYear (b.year + n) = leap
    cases leap with
    | true => simpa using hk
    | false =>
      simp only [and_true]
      by_cases ha29 : a.month = 2 ∧ a.day = 29 <;> by_cases hb29 : b.month = 2 ∧ b.day = 29 <;>
        simp only [ha29, hb29, and_self, ↓reduceIte] <;> omega
  · have hx : (if a.month = 2 ∧ a.day = 29 ∧ isLeapYear (a.year + n) = false then 28 else a.day) ≤ 31 := by split <;> omega
    have hyear : a.year + 1 ≤ b.year := by omega
    have hmul : (a.year + n) * 10000 + 10000 ≤ (b.year + n) * 10000 := by
      rw [← Nat.succ_mul]
      exact Nat.mul_le_mul_right 10000 (by omega)
    rw [Nat.add_assoc, Nat.add_assoc]
    exact Nat.le_trans (Nat.add_le_add_left (by omega) _) (Nat.le_trans hmul (Nat.le_add_right _ _))

/-! ## Proofs: open days -/

private theorem last_open_day_is_not_later (cal : Calendar) (z : Nat) : cal.lastOpen z ≤ z := by
  induction z with
  | zero => exact Nat.le_refl _
  | succ n ih =>
    unfold Calendar.lastOpen
    split
    · omega
    · exact Nat.le_refl _

private theorem closed_after_last_open_day (cal : Calendar) (z d : Nat) (h1 : cal.lastOpen z < d) (h2 : d ≤ z) : cal.closed d = true := by
  induction z with
  | zero => omega
  | succ n ih =>
    unfold Calendar.lastOpen at h1
    split at h1
    · by_cases h : d = n + 1
      · rw [h]; assumption
      · exact ih h1 (by omega)
    · omega

private theorem not_a_holiday {l : List Nat} {x : Nat} (h : x ∉ l) : l.contains x = false := by simp [h]

private theorem last_open_day_is_open (cal : Calendar) (z : Nat) (hh : ∀ h ∈ cal.holidays, 7 ≤ h) (hz : 7 ≤ z) :
    cal.closed (cal.lastOpen z) = false := by
  have early : ∀ d, 1 ≤ d → d ≤ 2 → cal.closed d = false := by
    intro d h1 h2
    have hc : cal.holidays.contains d = false := by
      apply not_a_holiday
      intro hm
      have := hh d hm
      omega
    unfold Calendar.closed dayOfWeek
    rw [hc]
    have : d = 1 ∨ d = 2 := by omega
    rcases this with rfl | rfl <;> rfl
  have : ∀ z, 1 ≤ z → cal.closed (cal.lastOpen z) = false := by
    intro z hz
    induction z with
    | zero => omega
    | succ n ih =>
      unfold Calendar.lastOpen
      split
      · rename_i hc
        by_cases hn : n = 0
        · subst hn
          rw [early 1 (by omega) (by omega)] at hc
          cases hc
        · exact ih (by omega)
      · rename_i hc
        exact Bool.eq_false_iff.mpr hc
  exact this z (by omega)

private theorem nextOpenWithin_ge (cal : Calendar) (fuel z : Nat) : z ≤ cal.nextOpenWithin fuel z := by
  induction fuel generalizing z with
  | zero => exact Nat.le_refl _
  | succ n ih =>
    unfold Calendar.nextOpenWithin
    split
    · have := ih (z + 1); omega
    · exact Nat.le_refl _

private theorem next_open_day_is_not_earlier (cal : Calendar) (z : Nat) : z ≤ cal.nextOpen z := nextOpenWithin_ge cal _ z

private theorem le_foldr_max (l : List Nat) (x : Nat) (h : x ∈ l) : x ≤ l.foldr max 0 := by
  induction l with
  | nil => cases h
  | cons a t ih =>
    simp only [List.foldr_cons]
    rcases List.mem_cons.mp h with rfl | h
    · omega
    · have := ih h; omega

/-- After the last holiday on file only weekends are closed, and a weekend is over within two days. -/
private theorem nextOpenWithin_weekend (cal : Calendar) (fuel z : Nat) (hz : cal.holidays.foldr max 0 < z) (hf : 2 ≤ fuel) :
    cal.closed (cal.nextOpenWithin fuel z) = false := by
  have hc : ∀ d, z ≤ d → cal.closed d = (dayOfWeek d == 6 || dayOfWeek d == 0) := by
    intro d hd
    have : cal.holidays.contains d = false := not_a_holiday (fun hm => by have := le_foldr_max _ _ hm; omega)
    simp only [Calendar.closed, this, Bool.or_false]
  obtain ⟨n, rfl⟩ : ∃ n, fuel = n + 1 + 1 := ⟨fuel - 2, by omega⟩
  simp only [Calendar.nextOpenWithin, hc z (Nat.le_refl _), hc (z + 1) (by omega), dayOfWeek]
  split
  · split
    · have h1 : (z + 3) % 7 = 6 := by simp_all; omega
      have h2 : cal.closed (z + 1 + 1) = false := by rw [hc _ (by omega)]; simp [dayOfWeek]; omega
      cases n with
      | zero => exact h2
      | succ m => simp only [Calendar.nextOpenWithin, h2]; exact h2
    · rw [hc _ (by omega)]; simp_all [dayOfWeek]
  · rw [hc _ (Nat.le_refl _)]; simp_all [dayOfWeek]

private theorem next_open_day_is_open (cal : Calendar) (z : Nat) : cal.closed (cal.nextOpen z) = false := by
  have key : ∀ fuel z, cal.holidays.foldr max 0 + 1 - z + 2 ≤ fuel → cal.closed (cal.nextOpenWithin fuel z) = false := by
    intro fuel
    induction fuel with
    | zero => intro z h; omega
    | succ n ih =>
      intro z h
      by_cases hz : cal.holidays.foldr max 0 < z
      · exact nextOpenWithin_weekend cal (n + 1) z hz (by omega)
      · unfold Calendar.nextOpenWithin
        split
        · exact ih (z + 1) (by omega)
        · rename_i hc; exact Bool.eq_false_iff.mpr hc
  exact key _ z (by omega)

private theorem closed_before_next_open_day (cal : Calendar) (z d : Nat) (h1 : z ≤ d) (h2 : d < cal.nextOpen z) : cal.closed d = true := by
  have key : ∀ fuel z, z ≤ d → d < cal.nextOpenWithin fuel z → cal.closed d = true := by
    intro fuel
    induction fuel with
    | zero => intro z h1 h2; unfold Calendar.nextOpenWithin at h2; omega
    | succ n ih =>
      intro z h1 h2
      unfold Calendar.nextOpenWithin at h2
      split at h2
      · by_cases h : d = z
        · rw [h]; assumption
        · exact ih (z + 1) (by omega) h2
      · omega
  exact key _ z h1 h2

/-- `lastOpen` finds an open day, and every later day up to `z` is closed. The holidays on file are dates, so none is before day 7. -/
theorem last_open_day_exact (cal : Calendar) (z : Nat) (hh : ∀ h ∈ cal.holidays, 7 ≤ h) (hz : 7 ≤ z) :
    cal.lastOpen z ≤ z ∧ cal.closed (cal.lastOpen z) = false ∧ ∀ d, cal.lastOpen z < d → d ≤ z → cal.closed d = true :=
  ⟨last_open_day_is_not_later cal z, last_open_day_is_open cal z hh hz, closed_after_last_open_day cal z⟩

/-- `nextOpen` finds an open day, whatever holidays are on file, and every earlier day from `z` on is closed. -/
theorem next_open_day_exact (cal : Calendar) (z : Nat) :
    z ≤ cal.nextOpen z ∧ cal.closed (cal.nextOpen z) = false ∧ ∀ d, z ≤ d → d < cal.nextOpen z → cal.closed d = true :=
  ⟨next_open_day_is_not_earlier cal z, next_open_day_is_open cal z, closed_before_next_open_day cal z⟩

/-! ## Proofs: the status of a claim -/

/-- No run of closed days is longer than the allowance of 7 days. The parity test checks this for the holidays on file. -/
def Calendar.ShortBreaks (cal : Calendar) : Prop := ∀ z, z ≤ cal.lastOpen z + unsureDays

private theorem carried_to_is_not_earlier (cal : Calendar) (hs : cal.ShortBreaks) (z : Nat) : z ≤ cal.carriedTo z := by
  unfold Calendar.carriedTo
  split
  · rename_i c hc
    have := List.find?_some hc
    have hz := hs z
    simp only [Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq] at this
    omega
  · dsimp only
    split
    · exact next_open_day_is_not_earlier cal z
    · omega

/-- The three answers, exactly. -/
theorem status_exact (cal : Calendar) (e : End) (arguable? : Option End) (today : Nat) :
    (statusOn cal e arguable? today = .inTime ↔ today ≤ cal.lastOpen e.day) ∧
    (statusOn cal e arguable? today = .expired ↔ cal.lastOpen e.day < today ∧ cal.lastPossible e arguable? < today) := by
  unfold statusOn
  constructor <;> split <;> first | (split <;> simp <;> omega) | (simp <;> omega)

private theorem lastPossible_ge (cal : Calendar) (e : End) (arguable? : Option End) :
    cal.possibleEnd e ≤ cal.lastPossible e arguable? ∧ ∀ a, arguable? = some a → cal.possibleEnd a ≤ cal.lastPossible e arguable? := by
  unfold Calendar.lastPossible
  cases arguable? with
  | none => exact ⟨Nat.le_refl _, fun a h => by cases h⟩
  | some x => exact ⟨Nat.le_max_left _ _, fun a h => by cases h; exact Nat.le_max_right _ _⟩

private theorem possibleEnd_ge (cal : Calendar) (hs : cal.ShortBreaks) (e : End) :
    e.day ≤ cal.possibleEnd e ∧ e.later ≤ cal.possibleEnd e := by
  have h1 := carried_to_is_not_earlier cal hs e.day
  have h2 := carried_to_is_not_earlier cal hs e.later
  unfold Calendar.possibleEnd
  omega

/-! ## Proofs: from the input to the receipt -/

private theorem require_ok {ok : Bool} {m : String} {u : Unit} : require ok m = .ok u ↔ ok = true := by
  unfold require
  cases ok <;> simp

private theorem bind_ok {α β : Type} {x : Except String α} {f : α → Except String β} {b : β} :
    (x >>= f) = .ok b ↔ ∃ a, x = .ok a ∧ f a = .ok b := by
  cases x with
  | error e => simp [bind, Except.bind]
  | ok a => simp [bind, Except.bind]

private theorem receipt_eq {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r) :
    checkLimitation inp = .ok () ∧ r = limitationCore cal inp := by
  unfold evalLimitation at h
  obtain ⟨u, hc, hr⟩ := bind_ok.mp h
  cases hr
  exact ⟨hc, rfl⟩

private theorem receipt_of_checks {cal : Calendar} {inp : LimitationInput} (h : checkLimitation inp = .ok ()) :
    evalLimitation cal inp = .ok (limitationCore cal inp) := by
  unfold evalLimitation
  rw [h]
  rfl

/-- What the input checks guarantee, and the later proofs use. -/
private theorem accepted {inp : LimitationInput} (h : checkLimitation inp = .ok ()) :
    increasing inp.acknowledgments = true ∧ bothAfter (some inp.accrual) inp.acknowledgments.head? = false ∧
    (inp.kind.afterDeath = true → after inp.accrual (inp.days.death?.getD inp.accrual) = false) ∧
    bothAfter inp.days.death? inp.assessment? = false := by
  unfold checkLimitation at h
  dsimp only at h
  obtain ⟨_, _, h⟩ := bind_ok.mp h
  obtain ⟨_, h1, h⟩ := bind_ok.mp h
  obtain ⟨_, h2, h⟩ := bind_ok.mp h
  obtain ⟨_, _, h⟩ := bind_ok.mp h
  obtain ⟨_, h3, h⟩ := bind_ok.mp h
  obtain ⟨_, _, h⟩ := bind_ok.mp h
  rw [require_ok] at h1 h2 h3
  refine ⟨h1, by simpa using h2, ?_, by simpa using h3⟩
  intro hk
  rw [ite_eq_left hk] at h
  obtain ⟨_, _, h⟩ := bind_ok.mp h
  unfold checkDeath at h
  obtain ⟨_, h4, h⟩ := bind_ok.mp h
  simpa using require_ok.mp h4

/-- All the input checks of a claim made in life, as conditions. -/
private theorem living_checks {inp : LimitationInput} (hk : inp.kind.afterDeath = false) :
    checkLimitation inp = .ok () ↔
      checkFirstDates inp = .ok () ∧ increasing inp.acknowledgments = true ∧
      bothAfter (some inp.accrual) inp.acknowledgments.head? = false ∧ bothAfter inp.acknowledgments.getLast? inp.assessment? = false ∧
      bothAfter inp.days.death? inp.assessment? = false ∧ bothAfter inp.days.negligentAct? inp.assessment? = false ∧
      bothAfter inp.days.knowledge? inp.assessment? = false ∧ bothAfter inp.days.discovery? inp.assessment? = false := by
  unfold checkLimitation checkKnownBy
  dsimp only
  rw [hk]
  simp only [bind_ok, require_ok, Bool.false_eq_true, ↓reduceIte, Bool.not_eq_true', exists_and_left, exists_const]
  exact ⟨fun ⟨_, h⟩ => h, fun h => ⟨(), h⟩⟩

private theorem first_checks {inp : LimitationInput} :
    checkFirstDates inp = .ok () ↔
      after inp.kind.accrualFrom inp.accrual = false ∧ bothAfter (some inp.accrual) inp.assessment? = false ∧
      checkDisability "" inp.days.disabilityFrom? inp.days.disabilityUntil? = .ok () ∧
      checkDisability "injured_" inp.days.injuredDisabilityFrom? inp.days.injuredDisabilityUntil? = .ok () := by
  unfold checkFirstDates
  dsimp only
  simp only [bind_ok, require_ok, Bool.not_eq_true', exists_and_left, exists_const]
  exact ⟨fun ⟨h1, h2, _, h⟩ => ⟨h1, h2, h⟩, fun ⟨h1, h2, h⟩ => ⟨h1, h2, (), h⟩⟩

/-- A claim after a death has passed the checks that the injured person's own claim needs. -/
private theorem death_checks {inp : LimitationInput} {death : YMD} (h : checkLimitation inp = .ok ()) (hk : inp.kind.afterDeath = true)
    (hd : inp.days.death? = some death) :
    checkFirstDates inp = .ok () ∧ bothAfter inp.days.knowledge? inp.assessment? = false := by
  obtain ⟨_, _, _, htoday⟩ := accepted h
  unfold checkLimitation checkDeath at h
  dsimp only at h
  rw [hk, hd] at h
  simp only [bind_ok, require_ok, ↓reduceIte, Bool.not_eq_true', exists_and_left, exists_const, Option.getD_some] at h
  obtain ⟨_, h0, _, _, _, _, _, _, _, _, hknew, _⟩ := h
  refine ⟨h0, ?_⟩
  rw [hd] at htoday
  cases hn : inp.days.knowledge? with
  | none => rfl
  | some known =>
    cases ht : inp.assessment? with
    | none => rfl
    | some today =>
      rw [hn, Option.any_some] at hknew
      rw [ht] at htoday
      simp only [bothAfter, after, decide_eq_false_iff_not] at *
      omega

/-- The parts of a receipt that come from the clock and the calendar. -/
private theorem core_eq (cal : Calendar) (inp : LimitationInput) :
    let c := (decidingClock cal inp).1
    let barred := (decidingClock cal inp).2.1
    let r := limitationCore cal inp
    r.kind = inp.kind ∧ r.clock = c ∧ r.barred = barred ∧ r.revived = (decidingClock cal inp).2.2 ∧
    r.time = (if barred then { status? := some (barredStatus cal c.arguable? (inp.assessment?.map toDayNum)) }
      else match c.finish? with
        | none => { status? := some .inTime, notes := [noteDisabilityContinues] }
        | some e => timing cal e c.arguable? (inp.assessment?.map toDayNum)) ∧
    r.unsure = (c.unsure || r.time.unsure) := by
  unfold limitationCore
  exact ⟨rfl, rfl, rfl, rfl, rfl, rfl⟩

/-- Tier 1 exactly when a point is not settled or a date is not certain. Otherwise Tier 3. -/
theorem limitation_tier_honesty (cal : Calendar) (inp : LimitationInput) (r : LimitationResult)
    (h : evalLimitation cal inp = .ok r) :
    (r.tier = .tier1OfficialVectors ↔ r.clock.unsure = true ∨ r.time.unsure = true) ∧
    (r.tier = .tier3Lean4Proved ↔ r.clock.unsure = false ∧ r.time.unsure = false) := by
  obtain ⟨_, rfl⟩ := receipt_eq h
  have := (core_eq cal inp).2.2.2.2.2
  simp only [LimitationResult.tier, tierFor, this, (core_eq cal inp).2.1]
  cases (decidingClock cal inp).1.unsure <;> cases (limitationCore cal inp).time.unsure <;> simp

/-- The time part of a receipt for a claim that is not barred by the injured person's own clock. -/
private theorem time_eq {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r)
    (hb : r.barred = false) {e : End} (he : r.clock.finish? = some e) :
    r.time = timing cal e r.clock.arguable? (inp.assessment?.map toDayNum) := by
  obtain ⟨_, rfl⟩ := receipt_eq h
  obtain ⟨_, hc, hbar, _, ht, _⟩ := core_eq cal inp
  rw [hbar] at hb
  rw [hc] at he
  rw [ht, hb, he, hc]
  simp

private theorem timing_status (cal : Calendar) (e : End) (arguable? : Option End) (today? : Option Nat) :
    (timing cal e arguable? today?).status? = today?.map (statusOn cal e arguable?) := by
  unfold timing
  dsimp only
  split
  · rfl
  · split <;> rfl

private theorem timing_daysLeft (cal : Calendar) (e : End) (arguable? : Option End) (today? : Option Nat) :
    (timing cal e arguable? today?).daysLeft? =
      if today?.map (statusOn cal e arguable?) == some .inTime then today?.map (cal.lastOpen e.day - ·) else none := by
  unfold timing
  dsimp only
  split
  · rfl
  · split <;> rfl

private theorem timing_closure (cal : Calendar) (e : End) (arguable? : Option End) (today? : Option Nat) (c : Nat × Nat)
    (hc : cal.closureAt e = some c) :
    (timing cal e arguable? today?).fileBy? = none ∧ (timing cal e arguable? today?).extended? = none ∧
    (timing cal e arguable? today?).unsure = true := by
  unfold timing
  rw [hc]
  exact ⟨rfl, rfl, rfl⟩

private theorem timing_certain (cal : Calendar) (e : End) (arguable? : Option End) (today? : Option Nat)
    (hc : cal.closureAt e = none) (hu : (timing cal e arguable? today?).unsure = false)
    (hs : (timing cal e arguable? today?).status? ≠ some .expired) :
    (timing cal e arguable? today?).fileBy? = some (cal.lastOpen e.day) ∧
    (timing cal e arguable? today?).extended? = some (cal.nextOpen e.later) ∧ cal.lastOpen e.day = cal.nextOpen e.later := by
  rw [timing_status] at hs
  revert hu
  unfold timing
  rw [hc]
  dsimp only
  split
  · intro hu
    exact ⟨rfl, rfl, by simpa using hu⟩
  · intro hu
    exact absurd (by simpa using hu) hs

private theorem barred_status {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r)
    (hb : r.barred = true) : r.time.status? = some (barredStatus cal r.clock.arguable? (inp.assessment?.map toDayNum)) := by
  obtain ⟨_, rfl⟩ := receipt_eq h
  obtain ⟨_, hc, hbar, _, ht, _⟩ := core_eq cal inp
  rw [hbar] at hb
  rw [ht, hb, hc]
  simp

private theorem barredStatus_ne (cal : Calendar) (a? : Option End) (t? : Option Nat) : barredStatus cal a? t? ≠ .inTime := by
  unfold barredStatus
  split
  · split <;> simp
  · simp

/-- "In time" means that the claim is filed by the last day of the period, and on or before a day when the offices are open. The days
left are counted to that open day. -/
theorem limitation_in_time_is_safe (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (today : YMD) (e : End)
    (h : evalLimitation cal inp = .ok r) (ht : inp.assessment? = some today) (he : r.clock.finish? = some e)
    (hs : r.time.status? = some .inTime) :
    toDayNum today ≤ cal.lastOpen e.day ∧ cal.lastOpen e.day ≤ e.day ∧
    r.time.daysLeft? = some (cal.lastOpen e.day - toDayNum today) := by
  cases hb : r.barred with
  | true =>
    rw [barred_status h hb] at hs
    exact absurd (Option.some.inj hs) (barredStatus_ne _ _ _)
  | false =>
    rw [time_eq h hb he, ht] at hs ⊢
    have hd := timing_daysLeft cal e r.clock.arguable? (some (toDayNum today))
    rw [timing_status] at hs
    simp only [Option.map_some, Option.some.injEq] at hs hd
    refine ⟨((status_exact _ _ _ _).1.mp hs), last_open_day_is_not_later _ _, ?_⟩
    simp only [Option.map_some, hd, hs, beq_self_eq_true, ↓reduceIte]

/-- "Expired" means late on every view the tool knows of: with either way of counting the first day, with the period carried past
closed days, and with any later end that an unsettled point of law would allow. -/
theorem limitation_expired_is_late_on_every_view (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (today : YMD)
    (e : End) (h : evalLimitation cal inp = .ok r) (hcal : cal.ShortBreaks) (ht : inp.assessment? = some today)
    (hb : r.barred = false) (he : r.clock.finish? = some e) (hs : r.time.status? = some .expired) :
    e.day < toDayNum today ∧ e.later < toDayNum today ∧ cal.possibleEnd e < toDayNum today ∧
    ∀ a, r.clock.arguable? = some a → a.day < toDayNum today ∧ a.later < toDayNum today ∧ cal.possibleEnd a < toDayNum today := by
  rw [time_eq h hb he, ht, timing_status] at hs
  simp only [Option.map_some, Option.some.injEq] at hs
  have hx := ((status_exact _ _ _ _).2.mp hs).2
  have hp := lastPossible_ge cal e r.clock.arguable?
  have hq := possibleEnd_ge cal hcal e
  refine ⟨by omega, by omega, by omega, ?_⟩
  intro a ha
  have := hp.2 a ha
  have := possibleEnd_ge cal hcal a
  omega

private theorem status_rank_mono (cal : Calendar) (e : End) (arguable? : Option End) {t₁ t₂ : Nat} (ht : t₁ ≤ t₂) :
    (statusOn cal e arguable? t₁).rank ≤ (statusOn cal e arguable? t₂).rank := by
  unfold statusOn
  generalize cal.lastOpen e.day = a
  generalize cal.lastPossible e arguable? = b
  by_cases h1 : t₁ ≤ a <;> by_cases h2 : t₂ ≤ a <;> by_cases h3 : t₁ ≤ b <;> by_cases h4 : t₂ ≤ b <;>
    simp only [h1, h2, h3, h4, ↓reduceIte, Status.rank] <;> omega

private theorem barred_rank_mono (cal : Calendar) (arguable? : Option End) {t₁ t₂ : Nat} (ht : t₁ ≤ t₂) :
    (barredStatus cal arguable? (some t₁)).rank ≤ (barredStatus cal arguable? (some t₂)).rank := by
  unfold barredStatus
  cases arguable? with
  | none => exact Nat.le_refl _
  | some a =>
    simp only [Option.all_some, decide_eq_true_eq]
    generalize cal.possibleEnd a = p
    by_cases h1 : t₁ ≤ p <;> by_cases h2 : t₂ ≤ p <;> simp only [h1, h2, ↓reduceIte, Status.rank] <;> omega

private theorem decidingClock_today (cal : Calendar) (inp : LimitationInput) (t? : Option YMD) :
    decidingClock cal { inp with assessment? := t? } = decidingClock cal inp := by
  unfold decidingClock
  dsimp only

private theorem status_eq (cal : Calendar) (inp : LimitationInput) (t : YMD) :
    (limitationCore cal { inp with assessment? := some t }).time.status? =
      if (decidingClock cal inp).2.1 then some (barredStatus cal (decidingClock cal inp).1.arguable? (some (toDayNum t)))
      else match (decidingClock cal inp).1.finish? with
        | none => some .inTime
        | some e => some (statusOn cal e (decidingClock cal inp).1.arguable? (toDayNum t)) := by
  have e₁ := (core_eq cal { inp with assessment? := some t }).2.2.2.2.1
  rw [e₁, decidingClock_today cal inp (some t)]
  cases (decidingClock cal inp).2.1 with
  | true => simp only [↓reduceIte, Option.map_some]
  | false =>
    simp only [Bool.false_eq_true, ↓reduceIte]
    cases (decidingClock cal inp).1.finish? with
    | none => simp only
    | some e => simp only [timing_status, Option.map_some]

/-- Filing later never improves the answer. -/
theorem limitation_waiting_never_helps (cal : Calendar) (inp : LimitationInput) (r₁ r₂ : LimitationResult) (t₁ t₂ : YMD)
    (h₁ : evalLimitation cal { inp with assessment? := some t₁ } = .ok r₁)
    (h₂ : evalLimitation cal { inp with assessment? := some t₂ } = .ok r₂) (ht : toDayNum t₁ ≤ toDayNum t₂) :
    ∃ s₁ s₂, r₁.time.status? = some s₁ ∧ r₂.time.status? = some s₂ ∧ s₁.rank ≤ s₂.rank := by
  rw [(receipt_eq h₁).2, (receipt_eq h₂).2, status_eq, status_eq]
  generalize decidingClock cal inp = c
  cases c.2.1 with
  | true =>
    exact ⟨_, _, rfl, rfl, barred_rank_mono cal _ ht⟩
  | false =>
    simp only [Bool.false_eq_true, ↓reduceIte]
    cases c.1.finish? with
    | none => exact ⟨_, _, rfl, rfl, Nat.le_refl _⟩
    | some e => exact ⟨_, _, rfl, rfl, status_rank_mono cal e _ ht⟩

/-- The long closures are looked up before the holidays. If the period may have run into one, then whatever holidays are on file the
receipt gives no filing date, is Tier 1, and does not say "expired" until more than 7 days after the closure. -/
theorem limitation_closure_comes_before_holidays (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (e : End)
    (c : Nat × Nat) (h : evalLimitation cal inp = .ok r) (hb : r.barred = false) (he : r.clock.finish? = some e)
    (hc : cal.closureAt e = some c) :
    r.time.fileBy? = none ∧ r.time.extended? = none ∧ r.tier = .tier1OfficialVectors ∧
    ∀ today, inp.assessment? = some today → toDayNum today ≤ c.2 + unsureDays → r.time.status? ≠ some .expired := by
  have htime := time_eq h hb he
  obtain ⟨hf, hx, hu⟩ := timing_closure cal e r.clock.arguable? (inp.assessment?.map toDayNum) c hc
  rw [← htime] at hf hx hu
  refine ⟨hf, hx, (limitation_tier_honesty cal inp r h).1.mpr (Or.inr hu), ?_⟩
  intro today ht hle hs
  rw [htime, ht, timing_status] at hs
  simp only [Option.map_some, Option.some.injEq] at hs
  have hx := ((status_exact _ _ _ _).2.mp hs).2
  have hp := (lastPossible_ge cal e r.clock.arguable?).1
  have hcarry : c.2 + unsureDays ≤ cal.possibleEnd e := by
    unfold Calendar.closureAt at hc
    unfold Calendar.possibleEnd Calendar.carriedTo
    cases h1 : cal.longClosure e.day with
    | some x =>
      rw [h1] at hc
      cases hc
      exact Nat.le_max_left _ _
    | none =>
      rw [h1] at hc
      simp only [Option.none_or] at hc
      rw [hc]
      exact Nat.le_max_right _ _
  omega

/-- A day in a long closure, or a weekend or holiday straight after one, counts as closed for that reason, whatever holidays are on file. -/
theorem closure_is_found_whatever_the_holidays (cal : Calendar) (c : Nat × Nat) (z : Nat) (hm : c ∈ cal.closures)
    (hz : (c.1 ≤ z ∧ z ≤ c.2) ∨ (c.1 ≤ cal.lastOpen z ∧ cal.lastOpen z ≤ c.2)) : (cal.longClosure z).isSome = true := by
  unfold Calendar.longClosure
  rw [List.find?_isSome]
  exact ⟨c, hm, by simpa using hz⟩

/-! ## Proofs: periods -/

/-- `a?` ends no earlier than `b?`. A period that has no end yet is later than any other. -/
def EndsNoEarlier (a? b? : Option End) : Prop :=
  match a?, b? with
  | none, _ => True
  | some _, none => False
  | some a, some b => b.day ≤ a.day

private theorem noEarlier_refl (a? : Option End) : EndsNoEarlier a? a? := by
  cases a? <;> simp [EndsNoEarlier]

private theorem noEarlier_trans {a? b? c? : Option End} (h1 : EndsNoEarlier a? b?) (h2 : EndsNoEarlier b? c?) :
    EndsNoEarlier a? c? := by
  cases a? <;> cases b? <;> cases c? <;> simp only [EndsNoEarlier] at * <;> omega

private theorem outlasts_iff (a b : Clock) : a.outlasts b = false ↔ EndsNoEarlier b.finish? a.finish? := by
  unfold Clock.outlasts EndsNoEarlier
  cases a.finish? <;> cases b.finish? <;> simp

private theorem outlasts_le {a b : Clock} (h : a.outlasts b = true) : EndsNoEarlier a.finish? b.finish? := by
  revert h
  unfold Clock.outlasts EndsNoEarlier
  cases a.finish? <;> cases b.finish? <;> simp
  omega

/-- If the right arose as a day began, that day counts, so the period ends one day earlier. A period from 29 February to a year without
that date ends on 28 February either way. -/
theorem first_day_counts_only_from_the_start_of_the_day (start : YMD) (years : Nat) :
    (yearsEnd start years).day = toDayNum (anniversary start years) ∧
    (yearsEnd start years).later = toDayNum (anniversary start years) ∧
    (yearsEnd start years true).later = toDayNum (anniversary start years) ∧
    (yearsEnd start years true).day =
      (if start.month = 2 ∧ start.day = 29 ∧ isLeapYear (start.year + years) = false then toDayNum (anniversary start years)
       else toDayNum (anniversary start years) - 1) := by
  refine ⟨rfl, rfl, rfl, ?_⟩
  unfold yearsEnd
  dsimp only
  cases isLeapYear (start.year + years) <;> by_cases h1 : start.month = 2 <;> by_cases h2 : start.day = 29 <;> simp [h1, h2]

/-- Time runs from the latest of the dates that count: the accrual, the day of knowledge for an injury, and the day of discovery. -/
theorem time_runs_from_the_latest_date (kind : ClaimKind) (d : Days) (accrual : YMD) :
    let s := (startOf kind d accrual).1
    toDayNum accrual ≤ toDayNum s ∧ (∀ found, d.discovery? = some found → toDayNum found ≤ toDayNum s) ∧
    (kind = .personalInjury → ∀ known, d.knowledge? = some known → toDayNum known ≤ toDayNum s) ∧
    (s = accrual ∨ (kind = .personalInjury ∧ d.knowledge? = some s) ∨ d.discovery? = some s) := by
  have hfirst : ∀ p : YMD × Reason, toDayNum accrual ≤ toDayNum p.1 →
      (kind = .personalInjury → ∀ known, d.knowledge? = some known → toDayNum known ≤ toDayNum p.1) →
      (p.1 = accrual ∨ (kind = .personalInjury ∧ d.knowledge? = some p.1)) →
      let s := (match d.discovery? with | some found => if after found p.1 then (found, Reason.discovery) else p | none => p).1
      toDayNum accrual ≤ toDayNum s ∧ (∀ found, d.discovery? = some found → toDayNum found ≤ toDayNum s) ∧
      (kind = .personalInjury → ∀ known, d.knowledge? = some known → toDayNum known ≤ toDayNum s) ∧
      (s = accrual ∨ (kind = .personalInjury ∧ d.knowledge? = some s) ∨ d.discovery? = some s) := by
    intro p h1 h2 h3
    cases hd : d.discovery? with
    | none =>
      dsimp only
      refine ⟨h1, fun f h => (by cases h), h2, ?_⟩
      rcases h3 with h | h
      · exact Or.inl h
      · exact Or.inr (Or.inl h)
    | some f =>
      dsimp only
      unfold after
      split
      · rename_i hf
        rw [decide_eq_true_eq] at hf
        refine ⟨by dsimp only; omega, fun g h => (by cases h; exact Nat.le_refl _), fun hk known h => ?_, Or.inr (Or.inr rfl)⟩
        have := h2 hk known h
        dsimp only
        omega
      · rename_i hf
        rw [decide_eq_true_eq] at hf
        refine ⟨h1, fun g h => (by cases h; omega), h2, ?_⟩
        rcases h3 with h | h
        · exact Or.inl h
        · exact Or.inr (Or.inl h)
  unfold startOf
  apply hfirst
  · split
    · split
      · rename_i h; unfold after at h; rw [decide_eq_true_eq] at h; dsimp only; omega
      · exact Nat.le_refl _
    · exact Nat.le_refl _
  · intro hk known h
    subst hk
    rw [h]
    dsimp only
    split
    · exact Nat.le_refl _
    · rename_i hn; unfold after at hn; rw [decide_eq_true_eq] at hn; dsimp only; omega
  · split
    · split
      · rename_i known h _; exact Or.inr ⟨rfl, h⟩
      · exact Or.inl rfl
    · exact Or.inl rfl

/-- The end that `applyDisability` gives. Nothing else in the clock affects it. -/
private def disabledFinish (kind : ClaimKind) (d : Days) (accrual : YMD) (base : End) (late? : Option YMD) (atStart : Bool := false) :
    Option End :=
  match disabilityRule kind d accrual late? with
  | none => some base
  | some (_, years) =>
    match (disabilityEnd kind d accrual years atStart).1.filter (fun e => decide (e.day ≤ base.day)) with
    | some e => some (base.latest e)
    | none => if kind == .penaltyUnderOrdinance then some base else (disabilityEnd kind d accrual years atStart).1

private theorem no_rule_without_disability {kind : ClaimKind} {d : Days} {accrual : YMD} {late? : Option YMD}
    (h : d.disabilityFrom? = none) : disabilityRule kind d accrual late? = none := by
  have : ∀ x, d.disabledOn x = false := by intro x; unfold Days.disabledOn; rw [h]
  unfold disabilityRule
  cases late? <;> simp [this]

private theorem applyDisability_finish (kind : ClaimKind) (d : Days) (isFresh : Bool) (accrual : YMD) (base : End)
    (late? : Option YMD) (c : Clock) (atStart : Bool := false) :
    (applyDisability kind d isFresh accrual base late? c atStart).finish? = disabledFinish kind d accrual base late? atStart := by
  unfold applyDisability disabledFinish
  cases hf : d.disabilityFrom? with
  | none => rw [no_rule_without_disability hf]
  | some f =>
    cases disabilityRule kind d accrual late? with
    | none => rfl
    | some p =>
      obtain ⟨sec, years⟩ := p
      dsimp only
      cases (disabilityEnd kind d accrual years atStart).1.filter (fun e => decide (e.day ≤ base.day)) with
      | some e => rfl
      | none =>
        dsimp only
        split <;> rfl

private theorem disabledFinish_ge (kind : ClaimKind) (d : Days) (accrual : YMD) (base : End) (late? : Option YMD) (atStart : Bool := false) :
    EndsNoEarlier (disabledFinish kind d accrual base late? atStart) (some base) := by
  unfold disabledFinish
  cases disabilityRule kind d accrual late? with
  | none => exact Nat.le_refl _
  | some p =>
    dsimp only
    generalize (disabilityEnd kind d accrual p.2 atStart).1 = extra?
    cases extra? with
    | none => simp only [Option.filter_none]; split <;> simp [EndsNoEarlier]
    | some e =>
      by_cases h : e.day ≤ base.day
      · simp only [Option.filter_some, h, decide_true, ↓reduceIte, EndsNoEarlier, End.latest]
        exact Nat.le_max_left _ _
      · simp only [Option.filter_some, h, decide_false, Bool.false_eq_true, ↓reduceIte]
        split <;> simp only [EndsNoEarlier] <;> omega

/-- The two possible days of an end are the same day or one day apart. -/
private def Ordered (x? : Option End) : Prop := ∀ e, x? = some e → e.day ≤ e.later ∧ e.later ≤ e.day + 1

private theorem ordered_some {e : End} (h : e.day ≤ e.later ∧ e.later ≤ e.day + 1) : Ordered (some e) := fun x hx => by cases hx; exact h

private theorem yearsEnd_ordered (start : YMD) (years : Nat) (atStart : Bool) : Ordered (some (yearsEnd start years atStart)) := by
  refine ordered_some ?_
  unfold yearsEnd
  dsimp only
  split <;> omega

private theorem disabilityEnd_ordered (kind : ClaimKind) (d : Days) (accrual : YMD) (years : Nat) (atStart : Bool) :
    Ordered (disabilityEnd kind d accrual years atStart).1 := by
  unfold disabilityEnd
  dsimp only
  split
  · exact yearsEnd_ordered _ _ _
  · cases d.disabilityUntil? with
    | none => intro e he; cases he
    | some ended => exact yearsEnd_ordered _ _ _

private theorem disabledFinish_ordered (kind : ClaimKind) (d : Days) (accrual : YMD) (base : End) (late? : Option YMD)
    (hb : base.day ≤ base.later ∧ base.later ≤ base.day + 1) (atStart : Bool := false) :
    Ordered (disabledFinish kind d accrual base late? atStart) := by
  unfold disabledFinish
  cases disabilityRule kind d accrual late? with
  | none => exact ordered_some hb
  | some p =>
    have hx := disabilityEnd_ordered kind d accrual p.2 atStart
    dsimp only
    revert hx
    generalize (disabilityEnd kind d accrual p.2 atStart).1 = extra?
    intro hx
    cases extra? with
    | none => simp only [Option.filter_none]; split; exact ordered_some hb; exact hx
    | some x =>
      have := hx x rfl
      by_cases hle : x.day ≤ base.day
      · simp only [Option.filter_some, hle, decide_true, ↓reduceIte]
        exact ordered_some (by simp only [End.latest]; omega)
      · simp only [Option.filter_some, hle, decide_false, Bool.false_eq_true, ↓reduceIte]
        split; exact ordered_some hb; exact hx

private theorem negligenceBase_ordered (d : Days) (six : End) (hs : six.day ≤ six.later ∧ six.later ≤ six.day + 1) :
    (negligenceBase d six).1.day ≤ (negligenceBase d six).1.later ∧ (negligenceBase d six).1.later ≤ (negligenceBase d six).1.day + 1 := by
  unfold negligenceBase
  cases d.knowledge? with
  | none => exact hs
  | some known =>
    dsimp only
    split
    · exact yearsEnd_ordered known negligenceKnowledgeYears false _ rfl
    · exact hs

private def negligenceFinish (d : Days) (accrual : YMD) (six : End) : Option End :=
  if d.discovery?.isSome then disabledFinish .negligenceNoInjury d accrual six none
  else
    let x := disabledFinish .negligenceNoInjury d accrual (negligenceBase d six).1 (negligenceBase d six).2
    let longstop := yearsEnd (d.negligentAct?.getD accrual) negligenceLongstopYears
    if x.any (fun e => decide (e.later ≤ longstop.day)) then x else some longstop

private theorem applyNegligence_finish (d : Days) (isFresh : Bool) (accrual : YMD) (six : End) (c : Clock) :
    (applyNegligence d isFresh accrual six c).finish? = negligenceFinish d accrual six := by
  unfold applyNegligence negligenceFinish
  split
  · exact applyDisability_finish _ _ _ _ _ _ _
  · unfold capAtLongstop
    dsimp only
    rw [applyDisability_finish]
    split
    · exact applyDisability_finish _ _ _ _ _ _ _
    · split <;> rfl

private def runFinish (kind : ClaimKind) (d : Days) (accrual : YMD) (atStart : Bool) : Option End :=
  let s := startOf kind d accrual
  let base := yearsEnd s.1 kind.years (atStart && s.2 == .accrual)
  if kind == .negligenceNoInjury then negligenceFinish d accrual base else disabledFinish kind d accrual base none atStart

private theorem runFinish_ordered (kind : ClaimKind) (d : Days) (accrual : YMD) (atStart : Bool) : Ordered (runFinish kind d accrual atStart) := by
  unfold runFinish
  dsimp only
  have hbase := yearsEnd_ordered (startOf kind d accrual).1 kind.years (atStart && (startOf kind d accrual).2 == .accrual) _ rfl
  split
  · unfold negligenceFinish
    split
    · exact disabledFinish_ordered _ _ _ _ _ hbase
    · dsimp only
      split
      · exact disabledFinish_ordered _ _ _ _ _ (negligenceBase_ordered _ _ hbase)
      · exact yearsEnd_ordered _ _ _
  · exact disabledFinish_ordered _ _ _ _ _ hbase _

private theorem runClock_finish (kind : ClaimKind) (d : Days) (accrual : YMD) (atStart isFresh : Bool) :
    (runClock kind d accrual atStart isFresh).finish? = runFinish kind d accrual atStart := by
  unfold runClock runFinish
  dsimp only
  split
  · exact applyNegligence_finish _ _ _ _ _
  · exact applyDisability_finish _ _ _ _ _ _ _ _

private theorem freshClock_finish (kind : ClaimKind) (d : Days) (day : YMD) :
    (freshClock kind d day).finish? = runFinish kind d day false := runClock_finish _ _ _ _ _

private theorem not_found_early {kind : ClaimKind} (hk : kind ≠ .negligenceNoInjury) (d : Days) (accrual : YMD) :
    foundEarly kind d accrual = false := by
  unfold foundEarly
  have : (kind == .negligenceNoInjury) = false := by simpa using hk
  rw [this]
  rfl

private theorem not_found_early_if_hidden {kind : ClaimKind} {d : Days} {accrual : YMD} (hn : kind = .negligenceNoInjury → d.stillHidden accrual = true) :
    foundEarly kind d accrual = false := by
  by_cases hk : kind = .negligenceNoInjury
  · unfold foundEarly
    rw [hn hk]
    simp
  · exact not_found_early hk d accrual

private theorem not_found_early_without {d : Days} (hd : d.discovery? = none) (kind : ClaimKind) (accrual : YMD) :
    foundEarly kind d accrual = false := by
  unfold foundEarly
  rw [hd]
  simp

private theorem hidden_is_some {d : Days} {accrual : YMD} (h : d.stillHidden accrual = true) : d.discovery?.isSome = true := by
  unfold Days.stillHidden at h
  cases hf : d.discovery? with
  | none => rw [hf] at h; cases h
  | some _ => rfl

private theorem firstClock_eq {kind : ClaimKind} {d : Days} {accrual : YMD} (h : foundEarly kind d accrual = false) (atStart : Bool) :
    firstClock kind d accrual atStart = runClock kind d accrual atStart false := by
  unfold firstClock
  rw [h]
  rfl

private theorem eitherReading_finish (a b : Clock) :
    (eitherReading a b).finish? = if endsBefore a.finish? b.finish? then a.finish? else b.finish? := by
  unfold eitherReading
  dsimp only
  cases endsBefore a.finish? b.finish? <;> simp only [Bool.false_eq_true, ↓reduceIte] <;> split <;> rfl

/-- The end of the first clock. -/
private def firstFinish (kind : ClaimKind) (d : Days) (accrual : YMD) (atStart : Bool) : Option End :=
  if foundEarly kind d accrual then
    if endsBefore (runFinish kind d accrual atStart) (runFinish kind { d with discovery? := none } accrual atStart)
    then runFinish kind d accrual atStart else runFinish kind { d with discovery? := none } accrual atStart
  else runFinish kind d accrual atStart

private theorem firstFinish_ordered (kind : ClaimKind) (d : Days) (accrual : YMD) (atStart : Bool) :
    Ordered (firstFinish kind d accrual atStart) := by
  unfold firstFinish
  split
  · split <;> exact runFinish_ordered _ _ _ _
  · exact runFinish_ordered _ _ _ _

private theorem firstClock_finish (kind : ClaimKind) (d : Days) (accrual : YMD) (atStart : Bool) :
    (firstClock kind d accrual atStart).finish? = firstFinish kind d accrual atStart := by
  unfold firstClock firstFinish
  dsimp only
  split
  · rw [eitherReading_finish, runClock_finish, runClock_finish]
  · exact runClock_finish _ _ _ _ _

private theorem acknowledged_eq (cal : Calendar) (kind : ClaimKind) (d : Days) (accrual : YMD) (made : List YMD) (atStart : Bool) :
    let t := takeInTurn cal kind d made (firstClock kind d accrual atStart) false
    (acknowledged cal kind d accrual made atStart).1.finish? = t.1.finish? ∧
    (acknowledged cal kind d accrual made atStart).2 = t.2 := by
  unfold acknowledged
  dsimp only
  refine ⟨?_, rfl⟩
  split <;> split <;> rfl

/-- The deciding clock of a claim that does not follow a death. -/
private theorem living_eq {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r)
    (hk : inp.kind.afterDeath = false) :
    let t := takeInTurn cal inp.kind inp.days inp.acknowledgments (firstClock inp.kind inp.days inp.accrual inp.atStartOfDay) false
    r.clock = (acknowledged cal inp.kind inp.days inp.accrual inp.acknowledgments inp.atStartOfDay).1 ∧
    r.clock.finish? = t.1.finish? ∧ r.revived = t.2 ∧ r.barred = false := by
  obtain ⟨_, rfl⟩ := receipt_eq h
  obtain ⟨_, hc, hb, hr, _⟩ := core_eq cal inp
  have hd : decidingClock cal inp =
      ((acknowledged cal inp.kind inp.days inp.accrual inp.acknowledgments inp.atStartOfDay).1, false,
       (acknowledged cal inp.kind inp.days inp.accrual inp.acknowledgments inp.atStartOfDay).2) := by
    unfold decidingClock
    rw [hk]
    rfl
  rw [hd] at hc hb hr
  have := acknowledged_eq cal inp.kind inp.days inp.accrual inp.acknowledgments inp.atStartOfDay
  exact ⟨hc, by rw [hc]; exact this.1, by rw [hr]; exact this.2, hb⟩

/-- Without acknowledgments, the end of the period is that of the first clock. -/
private theorem first_finish {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r)
    (hk : inp.kind.afterDeath = false) (ha : inp.acknowledgments = []) :
    r.clock.finish? = firstFinish inp.kind inp.days inp.accrual inp.atStartOfDay := by
  have := (living_eq h hk).2.1
  rw [ha] at this
  rw [this]
  exact firstClock_finish _ _ _ _

private theorem simple_finish {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r)
    (hk : inp.kind.afterDeath = false) (ha : inp.acknowledgments = []) (hearly : foundEarly inp.kind inp.days inp.accrual = false) :
    r.clock.finish? = runFinish inp.kind inp.days inp.accrual inp.atStartOfDay := by
  rw [first_finish h hk ha]
  unfold firstFinish
  rw [hearly]
  rfl

private theorem runFinish_plain {kind : ClaimKind} {d : Days} (hn : kind = .negligenceNoInjury → d.discovery?.isSome = true) (accrual : YMD)
    (atStart : Bool) : runFinish kind d accrual atStart = disabledFinish kind d accrual
      (yearsEnd (startOf kind d accrual).1 kind.years (atStart && (startOf kind d accrual).2 == .accrual)) none atStart := by
  unfold runFinish
  dsimp only
  cases hk : (kind == .negligenceNoInjury) with
  | false => rfl
  | true =>
    have hk := beq_iff_eq.mp hk
    subst hk
    unfold negligenceFinish
    rw [hn rfl]
    rfl

/-- The ordinary period: so many calendar years from the day time started to run, for every claim made in life to which the
15-year limit does not apply. The receipt prints the same date in the later year. -/
theorem limitation_ordinary_period_exact (cal : Calendar) (inp : LimitationInput) (r : LimitationResult)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = false)
    (hn : inp.kind = .negligenceNoInjury → inp.days.stillHidden inp.accrual = true)
    (ha : inp.acknowledgments = []) (hd : inp.days.disabledOn inp.accrual = false) :
    let s := startOf inp.kind inp.days inp.accrual
    r.clock.finish? = some (yearsEnd s.1 inp.kind.years (inp.atStartOfDay && s.2 == .accrual)) ∧
    (inp.atStartOfDay = false → ValidDate s.1 → r.periodEnds? = some (anniversary s.1 inp.kind.years)) := by
  have hf := simple_finish h hk ha (not_found_early_if_hidden hn)
  have hrule : disabilityRule inp.kind inp.days inp.accrual none = none := by unfold disabilityRule; simp [hd]
  rw [runFinish_plain (fun hk => hidden_is_some (hn hk))] at hf
  unfold disabledFinish at hf
  rw [hrule] at hf
  refine ⟨hf, fun hs hv => ?_⟩
  unfold LimitationResult.periodEnds?
  rw [hf, hs]
  simp only [Bool.false_and, Option.map_some, (first_day_counts_only_from_the_start_of_the_day _ _).1]
  rw [day_number_round_trip _ (anniversary_is_valid _ _ hv)]

/-! ## Proofs: disability (ss. 22 and 22A) -/

private theorem disabled_rule {kind : ClaimKind} {d : Days} {accrual : YMD} {late? : Option YMD} (h : d.disabledOn accrual = true) :
    disabilityRule kind d accrual late? = some (.s22_1, kind.afterDisabilityYears) := by
  unfold disabilityRule
  rw [h]
  rfl

/-- The end of an ordinary claim (not land or a penalty, and not negligence under the 15-year limit) when the claimant was under a disability on the day the right arose. -/
theorem limitation_disability_exact (cal : Calendar) (inp : LimitationInput) (r : LimitationResult)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = false)
    (hn : inp.kind = .negligenceNoInjury → inp.days.stillHidden inp.accrual = true)
    (hp : inp.kind ≠ .penaltyUnderOrdinance) (hl : inp.kind.securedOnLand = false) (ha : inp.acknowledgments = [])
    (hd : inp.days.disabledOn inp.accrual = true) :
    let s := startOf inp.kind inp.days inp.accrual
    let base := yearsEnd s.1 inp.kind.years (inp.atStartOfDay && s.2 == .accrual)
    -- While it continues, the period has no end, and the claim is in time.
    (inp.days.disabilityUntil? = none → r.clock.finish? = none ∧ r.time.status? = some .inTime) ∧
    -- Once it has ended, the later of the ordinary end and the years that s. 22 gives, counted from the start of that day.
    (∀ ended, inp.days.disabilityUntil? = some ended → ∃ e, r.clock.finish? = some e ∧
      e.day = max base.day (yearsEnd ended inp.kind.afterDisabilityYears true).day) := by
  have hf := simple_finish h hk ha (not_found_early_if_hidden hn)
  have hpen : (inp.kind == .penaltyUnderOrdinance) = false := by simpa using hp
  rw [runFinish_plain (fun hk => hidden_is_some (hn hk))] at hf
  unfold disabledFinish at hf
  rw [disabled_rule hd] at hf
  simp only [Bool.false_eq_true, ↓reduceIte, disabilityEnd, hl, Bool.false_and, hpen] at hf
  refine ⟨fun hu => ?_, fun ended hu => ?_⟩
  · rw [hu] at hf
    simp only [Option.map_none, Option.filter_none] at hf
    refine ⟨hf, ?_⟩
    obtain ⟨_, rfl⟩ := receipt_eq h
    obtain ⟨_, hc, hb, _, ht, _⟩ := core_eq cal inp
    have hb' := (living_eq h hk).2.2.2
    rw [hb] at hb'
    rw [hc] at hf
    rw [ht, hb', hf]
    simp
  · rw [hu] at hf
    simp only [Option.map_some, Option.filter_some] at hf
    split at hf <;> rename_i hc
    · split at hc
      · rename_i hle
        cases hc
        rw [decide_eq_true_eq] at hle
        exact ⟨_, hf, rfl⟩
      · cases hc
    · split at hc
      · cases hc
      · rename_i hle
        rw [decide_eq_true_eq] at hle
        exact ⟨_, hf, by omega⟩

private theorem later_of_two {base x : End} {f? : Option End} (hf : f? = (match (some x).filter (fun e => decide (e.day ≤ base.day)) with
    | some e => some (base.latest e) | none => some x)) : ∃ e, f? = some e ∧ e.day = max base.day x.day := by
  rw [hf]
  by_cases hle : x.day ≤ base.day
  · simp only [Option.filter_some, hle, decide_true, ↓reduceIte]
    exact ⟨_, rfl, rfl⟩
  · simp only [Option.filter_some, hle, decide_false, Bool.false_eq_true, ↓reduceIte]
    exact ⟨_, rfl, by omega⟩

private theorem later_of_two_keeps {base x e : End} (hf : (match (some x).filter (fun e => decide (e.day ≤ base.day)) with
    | some e => some (base.latest e) | none => some x) = some e) : x.later ≤ e.later := by
  by_cases hle : x.day ≤ base.day
  · simp only [Option.filter_some, hle, decide_true, ↓reduceIte] at hf
    cases hf
    exact Nat.le_max_right _ _
  · simp only [Option.filter_some, hle, decide_false, Bool.false_eq_true, ↓reduceIte] at hf
    cases hf
    exact Nat.le_refl _

/-- As `later_of_two`, for both possible days. -/
private theorem later_of_two_exact {base x : End} {f? : Option End} (hb : base.day ≤ base.later ∧ base.later ≤ base.day + 1)
    (hx : x.day ≤ x.later) (hf : f? = (match (some x).filter (fun e => decide (e.day ≤ base.day)) with
      | some e => some (base.latest e) | none => some x)) :
    f? = some { day := max base.day x.day, later := max base.later x.later } := by
  rw [hf]
  by_cases hle : x.day ≤ base.day
  · simp only [Option.filter_some, hle, decide_true, ↓reduceIte]
    rfl
  · simp only [Option.filter_some, hle, decide_false, Bool.false_eq_true, ↓reduceIte]
    rw [Nat.max_eq_right (by omega), Nat.max_eq_right (by omega)]

private theorem before_iff (a b : End) : a.before b = true ↔ a.day < b.day ∨ (a.day = b.day ∧ a.later < b.later) := by
  unfold End.before
  simp

/-- The earlier of two ends is the earlier one on both ways of counting. -/
private theorem before_min {a b : End} (ha : a.day ≤ a.later ∧ a.later ≤ a.day + 1) (hb : b.day ≤ b.later ∧ b.later ≤ b.day + 1) :
    (if a.before b then a else b) = { day := min a.day b.day, later := min a.later b.later } := by
  obtain ⟨ad, al⟩ := a
  obtain ⟨bd, bl⟩ := b
  dsimp only at ha hb ⊢
  have hiff := before_iff ⟨ad, al⟩ ⟨bd, bl⟩
  dsimp only at hiff
  cases h : (End.mk ad al).before ⟨bd, bl⟩ with
  | true =>
    have := hiff.mp h
    simp only [↓reduceIte, End.mk.injEq]
    omega
  | false =>
    have : ¬ _ := fun hx => by rw [hiff.mpr hx] at h; cases h
    simp only [Bool.false_eq_true, ↓reduceIte, End.mk.injEq]
    omega

private theorem land_pick (base cap : End) (own? : Option End) {f? : Option End} (hb : base.day ≤ base.later ∧ base.later ≤ base.day + 1)
    (hc : cap.day ≤ cap.later ∧ cap.later ≤ cap.day + 1) (ho : Ordered own?)
    (hf : f? = (match (if own?.all cap.before = true then (some cap, true) else (own?, false)).1.filter
        (fun e => decide (e.day ≤ base.day)) with
      | some e => some (base.latest e)
      | none => (if own?.all cap.before = true then (some cap, true) else (own?, false)).1)) :
    f? = some {
      day := max base.day ((own?.map (fun own => min cap.day own.day)).getD cap.day)
      later := max base.later ((own?.map (fun own => min cap.later own.later)).getD cap.later) } := by
  cases own? with
  | none => exact later_of_two_exact hb hc.1 hf
  | some own =>
    have ho := ho own rfl
    have hmin := before_min hc ho
    simp only [Option.all_some] at hf
    simp only [Option.map_some, Option.getD_some]
    cases hlt : cap.before own with
    | true =>
      simp only [hlt, ↓reduceIte] at hf hmin
      have hday := congrArg End.day hmin
      have hlater := congrArg End.later hmin
      dsimp only at hday hlater
      rw [← hday, ← hlater]
      exact later_of_two_exact hb hc.1 hf
    | false =>
      simp only [hlt, Bool.false_eq_true, ↓reduceIte] at hf hmin
      have hday := congrArg End.day hmin
      have hlater := congrArg End.later hmin
      dsimp only at hday hlater
      rw [← hday, ← hlater]
      exact later_of_two_exact hb ho.1 hf

/-- For land, and for money charged on land, a disability never carries the period beyond 30 years from the accrual (s. 22(1)(c)), on either
way of counting the first day. -/
theorem limitation_land_disability_exact (cal : Calendar) (inp : LimitationInput) (r : LimitationResult)
    (h : evalLimitation cal inp = .ok r) (hl : inp.kind.securedOnLand = true) (ha : inp.acknowledgments = [])
    (hd : inp.days.disabledOn inp.accrual = true) :
    let s := startOf inp.kind inp.days inp.accrual
    let base := yearsEnd s.1 inp.kind.years (inp.atStartOfDay && s.2 == .accrual)
    let cap := yearsEnd inp.accrual landDisabilityCapYears inp.atStartOfDay
    let own? := inp.days.disabilityUntil?.map (fun ended => yearsEnd ended inp.kind.afterDisabilityYears true)
    r.clock.finish? = some {
      day := max base.day ((own?.map (fun own => min cap.day own.day)).getD cap.day)
      later := max base.later ((own?.map (fun own => min cap.later own.later)).getD cap.later) } := by
  have hk : inp.kind.afterDeath = false := by revert hl; cases inp.kind <;> simp [ClaimKind.securedOnLand, ClaimKind.afterDeath]
  have hneg : (inp.kind == .negligenceNoInjury) = false := by revert hl; cases inp.kind <;> simp [ClaimKind.securedOnLand]
  have hpen : (inp.kind == .penaltyUnderOrdinance) = false := by revert hl; cases inp.kind <;> simp [ClaimKind.securedOnLand]
  have hf := simple_finish h hk ha (not_found_early (by simpa using hneg) _ _)
  unfold runFinish disabledFinish at hf
  rw [disabled_rule hd, hneg] at hf
  simp only [Bool.false_eq_true, ↓reduceIte, disabilityEnd, hl, Bool.true_and, hpen] at hf
  refine land_pick _ _ _ (yearsEnd_ordered _ _ _ _ rfl) (yearsEnd_ordered _ _ _ _ rfl) ?_ hf
  cases inp.days.disabilityUntil? with
  | none => intro e he; cases he
  | some ended => exact yearsEnd_ordered _ _ _

private theorem disability_run_ge (kind : ClaimKind) (d : Days) (accrual : YMD) (atStart : Bool) :
    EndsNoEarlier (runFinish kind d accrual atStart)
      (runFinish kind { d with disabilityFrom? := none, disabilityUntil? := none } accrual atStart) := by
  have hstart : startOf kind { d with disabilityFrom? := none, disabilityUntil? := none } accrual = startOf kind d accrual := rfl
  unfold runFinish
  rw [hstart]
  dsimp only
  have h0 : ∀ base late? s, disabledFinish kind { d with disabilityFrom? := none, disabilityUntil? := none } accrual base late? s =
      some base := by
    intro base late? s
    unfold disabledFinish
    rw [no_rule_without_disability rfl]
  split
  · rename_i hn
    have hn : kind = .negligenceNoInjury := by simpa using hn
    rw [hn] at h0
    unfold negligenceFinish
    dsimp only
    split
    · rw [h0]; exact disabledFinish_ge _ _ _ _ _
    · rw [h0]
      have hb : negligenceBase { d with disabilityFrom? := none, disabilityUntil? := none } = negligenceBase d := rfl
      rw [hb]
      have hsix := yearsEnd_ordered (startOf kind d accrual).1 kind.years (atStart && (startOf kind d accrual).2 == .accrual) _ rfl
      revert hsix
      generalize yearsEnd (startOf kind d accrual).1 kind.years _ = six
      intro hsix
      have hbase := negligenceBase_ordered d six hsix
      have hge := disabledFinish_ge .negligenceNoInjury d accrual (negligenceBase d six).1 (negligenceBase d six).2
      have hord := disabledFinish_ordered .negligenceNoInjury d accrual _ (negligenceBase d six).2 hbase
      revert hbase hge hord
      generalize disabledFinish _ _ _ _ _ = x?
      generalize (negligenceBase _ _).1 = base
      generalize yearsEnd _ negligenceLongstopYears = stopEnd
      intro hbase hge hord
      cases x? with
      | none => simp only [Option.any_none, Bool.false_eq_true, ↓reduceIte, Option.any_some]; split <;> simp_all [EndsNoEarlier] <;> omega
      | some x =>
        have := hord x rfl
        simp only [Option.any_some, decide_eq_true_eq]
        simp only [EndsNoEarlier] at hge
        split <;> split <;> simp only [EndsNoEarlier] <;> omega
  · rw [h0]; exact disabledFinish_ge _ _ _ _ _ _

private theorem ends_before {a? b? : Option End} : (endsBefore a? b? = true → EndsNoEarlier b? a?) ∧ (endsBefore a? b? = false → EndsNoEarlier a? b?) := by
  cases a? <;> cases b? <;> simp only [endsBefore, EndsNoEarlier, Bool.false_eq_true, false_implies, implies_true, and_self, reduceCtorEq]
  rename_i a b
  have := before_iff a b
  constructor
  · intro h
    have := this.mp h
    omega
  · intro h
    have : ¬ _ := fun hx => by rw [this.mpr hx] at h; cases h
    omega

private theorem earlier_end_ge {a? b? a₀? b₀? : Option End} (ha : EndsNoEarlier a? a₀?) (hb : EndsNoEarlier b? b₀?) :
    EndsNoEarlier (if endsBefore a? b? then a? else b?) (if endsBefore a₀? b₀? then a₀? else b₀?) := by
  have key : EndsNoEarlier a₀? (if endsBefore a₀? b₀? then a₀? else b₀?) ∧ EndsNoEarlier b₀? (if endsBefore a₀? b₀? then a₀? else b₀?) := by
    cases h : endsBefore a₀? b₀? with
    | true => exact ⟨noEarlier_refl _, ends_before.1 h⟩
    | false => exact ⟨ends_before.2 h, noEarlier_refl _⟩
  split
  · exact noEarlier_trans ha key.1
  · exact noEarlier_trans hb key.2

/-- Telling the tool about a disability never makes the period end earlier, for any kind of claim, the 15-year limit included. -/
theorem limitation_disability_never_shortens (cal : Calendar) (inp : LimitationInput) (r₀ r : LimitationResult)
    (h₀ : evalLimitation cal { inp with days := { inp.days with disabilityFrom? := none, disabilityUntil? := none } } = .ok r₀)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = false) (ha : inp.acknowledgments = []) :
    EndsNoEarlier r.clock.finish? r₀.clock.finish? := by
  rw [first_finish h hk ha, first_finish h₀ hk ha]
  have hsame : foundEarly inp.kind { inp.days with disabilityFrom? := none, disabilityUntil? := none } inp.accrual =
      foundEarly inp.kind inp.days inp.accrual := rfl
  unfold firstFinish
  dsimp only
  rw [hsame]
  split
  · exact earlier_end_ge (disability_run_ge _ _ _ _) (disability_run_ge _ { inp.days with discovery? := none } _ _)
  · exact disability_run_ge _ _ _ _

/-- A disability that did not exist on the day the right arose does not change the end of the period. -/
theorem limitation_later_disability_changes_nothing (cal : Calendar) (inp : LimitationInput) (r₀ r : LimitationResult)
    (h₀ : evalLimitation cal { inp with days := { inp.days with disabilityFrom? := none, disabilityUntil? := none } } = .ok r₀)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = false)
    (hn : inp.kind = .negligenceNoInjury → inp.days.stillHidden inp.accrual = true)
    (ha : inp.acknowledgments = []) (hd : inp.days.disabledOn inp.accrual = false) :
    r.clock.finish? = r₀.clock.finish? :=
  (limitation_ordinary_period_exact cal inp r h hk hn ha hd).1.trans
    (limitation_ordinary_period_exact cal _ r₀ h₀ hk hn ha rfl).1.symm

/-- Whether s. 22 also extends a penalty depends on who claims, which the tool does not know. The receipt keeps the 2 years, is Tier 1, and
keeps the later end as one that can still be argued. -/
theorem limitation_penalty_disability_is_unsettled (cal : Calendar) (inp : LimitationInput) (r : LimitationResult)
    (h : evalLimitation cal inp = .ok r) (hp : inp.kind = .penaltyUnderOrdinance) (hd : inp.days.disabledOn inp.accrual = true) :
    let s := startOf inp.kind inp.days inp.accrual
    let base := yearsEnd s.1 inp.kind.years (inp.atStartOfDay && s.2 == .accrual)
    let later? := inp.days.disabilityUntil?.map (fun ended => yearsEnd ended inp.kind.afterDisabilityYears true)
    inp.acknowledgments = [] → (∀ x, later? = some x → base.day < x.day) →
    r.clock.finish? = some base ∧ r.clock.arguable? = some (later?.getD noEnd) ∧ r.tier = .tier1OfficialVectors := by
  intro s base later? ha hlater
  have hk : inp.kind.afterDeath = false := by rw [hp]; rfl
  have hc := (living_eq h hk).1
  have hrun : r.clock = runClock inp.kind inp.days inp.accrual inp.atStartOfDay false := by
    rw [hc, ha]
    unfold acknowledged takeInTurn
    rw [firstClock_eq (not_found_early (by rw [hp]; decide) _ _)]
    rw [hp]
    rfl
  obtain ⟨began, hbegan⟩ : ∃ x, inp.days.disabilityFrom? = some x := by
    cases hf : inp.days.disabilityFrom? with
    | some x => exact ⟨x, rfl⟩
    | none => unfold Days.disabledOn at hd; rw [hf] at hd; cases hd
  have hneg : (inp.kind == .negligenceNoInjury) = false := by rw [hp]; rfl
  have hpen : (inp.kind == .penaltyUnderOrdinance) = true := by rw [hp]; rfl
  have hend : disabilityEnd inp.kind inp.days inp.accrual inp.kind.afterDisabilityYears inp.atStartOfDay = (later?, false) := by
    have hsec : inp.kind.securedOnLand = false := by rw [hp]; rfl
    unfold disabilityEnd
    rw [hsec]
    rfl
  have hfilter : later?.filter (fun e => decide (e.day ≤ base.day)) = none := by
    cases hl : later? with
    | none => rfl
    | some x =>
      have := hlater x hl
      simp only [Option.filter_some, decide_eq_true_eq]
      rw [ite_eq_right (by omega)]
  have hkey : r.clock.finish? = some base ∧ r.clock.arguable? = some (later?.getD noEnd) ∧ r.clock.unsure = true := by
    rw [hrun]
    unfold runClock applyDisability
    dsimp only
    rw [hneg, hbegan, disabled_rule hd]
    simp only [Bool.false_eq_true, ↓reduceIte, hend]
    have hfilter' : later?.filter (fun e => decide (e.day ≤ (yearsEnd (startOf inp.kind inp.days inp.accrual).1 inp.kind.years
        (inp.atStartOfDay && (startOf inp.kind inp.days inp.accrual).2 == .accrual)).day)) = none := hfilter
    rw [hfilter']
    simp only [hpen, ↓reduceIte]
    exact ⟨rfl, trivial, trivial⟩
  exact ⟨hkey.1, hkey.2.1, (limitation_tier_honesty cal inp r h).1.mpr (Or.inl hkey.2.2)⟩

/-- Whatever the disability, the receipt for a penalty ends on the day of the ordinary 2 years. -/
theorem limitation_penalty_keeps_the_ordinary_end (cal : Calendar) (inp : LimitationInput) (r : LimitationResult)
    (h : evalLimitation cal inp = .ok r) (hp : inp.kind = .penaltyUnderOrdinance) (ha : inp.acknowledgments = []) :
    let s := startOf inp.kind inp.days inp.accrual
    ∃ e, r.clock.finish? = some e ∧ e.day = (yearsEnd s.1 inp.kind.years (inp.atStartOfDay && s.2 == .accrual)).day := by
  have hf := simple_finish h (by rw [hp]; rfl) ha (not_found_early (by rw [hp]; decide) _ _)
  rw [runFinish_plain (by rw [hp]; intro hx; cases hx)] at hf
  dsimp only
  revert hf
  generalize yearsEnd (startOf inp.kind inp.days inp.accrual).1 _ _ = base
  unfold disabledFinish
  cases disabilityRule inp.kind inp.days inp.accrual none with
  | none => exact fun hf => ⟨base, hf, rfl⟩
  | some p =>
    have hpen : (inp.kind == .penaltyUnderOrdinance) = true := by rw [hp]; rfl
    dsimp only
    generalize (disabilityEnd inp.kind inp.days inp.accrual p.2 inp.atStartOfDay).1 = extra?
    cases extra? with
    | none => simp only [Option.filter_none, hpen, ↓reduceIte]; exact fun hf => ⟨base, hf, rfl⟩
    | some x =>
      by_cases hle : x.day ≤ base.day
      · simp only [Option.filter_some, hle, decide_true, ↓reduceIte]
        exact fun hf => ⟨_, hf, Nat.max_eq_left hle⟩
      · simp only [Option.filter_some, hle, decide_false, Bool.false_eq_true, ↓reduceIte, hpen]
        exact fun hf => ⟨base, hf, rfl⟩

/-! ## Proofs: negligence and the 15-year limit (ss. 31 and 32) -/

/-- The ordinary end for negligence: 6 years from the accrual, or 3 years from the day of knowledge, whichever is later (s. 31(4)). -/
theorem negligence_base_is_the_later (d : Days) (six : End) :
    (negligenceBase d six).1.day =
      max six.day ((d.knowledge?.map (fun known => (yearsEnd known negligenceKnowledgeYears).day)).getD 0) := by
  unfold negligenceBase
  cases d.knowledge? with
  | none => simp
  | some known =>
    simp only [Option.map_some, Option.getD_some]
    generalize yearsEnd known negligenceKnowledgeYears = three
    split
    · dsimp only; omega
    · dsimp only; omega

private theorem negligence_finish {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r)
    (hn : inp.kind = .negligenceNoInjury) (ha : inp.acknowledgments = []) (hearly : foundEarly inp.kind inp.days inp.accrual = false) :
    r.clock.finish? = negligenceFinish inp.days inp.accrual (yearsEnd (startOf inp.kind inp.days inp.accrual).1 inp.kind.years
      (inp.atStartOfDay && (startOf inp.kind inp.days inp.accrual).2 == .accrual)) := by
  rw [simple_finish h (by rw [hn]; rfl) ha hearly]
  unfold runFinish
  dsimp only
  rw [ite_eq_left (by rw [hn]; rfl)]

private theorem capped {x? : Option End} {limit : End} (hx : Ordered x?) (hl : limit.later = limit.day) : ∃ e,
    (if x?.any (fun e => decide (e.later ≤ limit.day)) then x? else some limit) = some e ∧
    e.day = min limit.day ((x?.map End.day).getD limit.day) ∧ e.later ≤ limit.day := by
  cases x? with
  | none => exact ⟨limit, by simp, by simp, Nat.le_of_eq hl⟩
  | some x =>
    have := hx x rfl
    simp only [Option.any_some, decide_eq_true_eq, Option.map_some, Option.getD_some]
    by_cases h : x.later ≤ limit.day
    · exact ⟨x, by rw [ite_eq_left h], by omega, h⟩
    · exact ⟨limit, by rw [ite_eq_right h], by omega, Nat.le_of_eq hl⟩

private theorem negligence_run_within_15_years (d : Days) (accrual act : YMD) (atStart : Bool) (hd : d.discovery? = none)
    (hact : d.negligentAct? = some act) :
    ∃ e, runFinish .negligenceNoInjury d accrual atStart = some e ∧ e.day ≤ toDayNum (anniversary act 15) ∧
      e.later ≤ toDayNum (anniversary act 15) := by
  unfold runFinish negligenceFinish
  have hneg : (ClaimKind.negligenceNoInjury == .negligenceNoInjury) = true := rfl
  dsimp only
  rw [hd, hact, hneg]
  simp only [Option.isSome_none, Bool.false_eq_true, ↓reduceIte, Option.getD_some]
  obtain ⟨e, he, hday, hlater⟩ := capped (limit := yearsEnd act negligenceLongstopYears)
    (disabledFinish_ordered .negligenceNoInjury d accrual _ (negligenceBase d _).2
      (negligenceBase_ordered d _ (yearsEnd_ordered (startOf .negligenceNoInjury d accrual).1 ClaimKind.negligenceNoInjury.years
        (atStart && (startOf .negligenceNoInjury d accrual).2 == .accrual) _ rfl))) rfl
  exact ⟨e, he, by rw [hday]; exact Nat.min_le_left _ _, hlater⟩

/-- Unless a relevant fact was still hidden when the right arose, a negligence claim never runs beyond 15 years from the last negligent act,
whatever the day of knowledge and whatever the disability (s. 32). This holds on both ways of counting the first day. -/
theorem limitation_negligence_never_beyond_15_years (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (act : YMD)
    (h : evalLimitation cal inp = .ok r) (hn : inp.kind = .negligenceNoInjury) (ha : inp.acknowledgments = [])
    (hd : inp.days.stillHidden inp.accrual = false) (hact : inp.days.negligentAct? = some act) :
    ∃ e, r.clock.finish? = some e ∧ e.day ≤ toDayNum (anniversary act 15) ∧ e.later ≤ toDayNum (anniversary act 15) := by
  rw [first_finish h (by rw [hn]; rfl) ha, hn]
  unfold firstFinish
  cases he : foundEarly .negligenceNoInjury inp.days inp.accrual with
  | false =>
    have hnone : inp.days.discovery? = none := by
      unfold foundEarly at he
      rw [hd] at he
      cases hf : inp.days.discovery? with
      | none => rfl
      | some _ => rw [hf] at he; cases he
    exact negligence_run_within_15_years _ _ _ _ hnone hact
  | true =>
    obtain ⟨e, hrun, hday, hlater⟩ := negligence_run_within_15_years { inp.days with discovery? := none } inp.accrual act inp.atStartOfDay rfl hact
    simp only [↓reduceIte]
    rw [hrun]
    split
    · rename_i hbefore
      have hord := runFinish_ordered .negligenceNoInjury inp.days inp.accrual inp.atStartOfDay
      cases hx : runFinish .negligenceNoInjury inp.days inp.accrual inp.atStartOfDay with
      | none => rw [hx] at hbefore; cases hbefore
      | some x =>
        have := hord x hx
        rw [hx] at hbefore
        have := (before_iff x e).mp hbefore
        exact ⟨x, rfl, by omega, by omega⟩
    · exact ⟨e, rfl, hday, hlater⟩

/-- The end of a negligence claim, exactly: the ordinary end, carried on by a disability if there is a rule for it, and cut at 15 years. -/
theorem limitation_negligence_exact (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (act : YMD)
    (h : evalLimitation cal inp = .ok r) (hn : inp.kind = .negligenceNoInjury) (ha : inp.acknowledgments = [])
    (hd : inp.days.discovery? = none) (hact : inp.days.negligentAct? = some act) :
    let base := negligenceBase inp.days (yearsEnd inp.accrual 6 inp.atStartOfDay)
    let longstop := yearsEnd act 15
    ∃ e, r.clock.finish? = some e ∧
      (disabilityRule .negligenceNoInjury inp.days inp.accrual base.2 = none → e.day = min longstop.day base.1.day) ∧
      (∀ s years, disabilityRule .negligenceNoInjury inp.days inp.accrual base.2 = some (s, years) →
        (inp.days.disabilityUntil? = none → e = longstop) ∧
        (∀ ended, inp.days.disabilityUntil? = some ended →
          e.day = min longstop.day (max base.1.day (yearsEnd ended years true).day))) := by
  have hf := negligence_finish h hn ha (not_found_early_without hd _ _)
  have hstart : startOf inp.kind inp.days inp.accrual = (inp.accrual, .accrual) := by
    unfold startOf
    rw [hn, hd]
  rw [hstart, hn] at hf
  simp only [beq_self_eq_true, Bool.and_true] at hf
  have hyears : ClaimKind.negligenceNoInjury.years = 6 := rfl
  rw [hyears] at hf
  unfold negligenceFinish at hf
  rw [hd, hact] at hf
  simp only [Option.isSome_none, Bool.false_eq_true, ↓reduceIte, Option.getD_some] at hf
  have h15 : negligenceLongstopYears = 15 := rfl
  rw [h15] at hf
  dsimp only
  have hbase := negligenceBase_ordered inp.days _ (yearsEnd_ordered inp.accrual 6 inp.atStartOfDay _ rfl)
  revert hf hbase
  generalize negligenceBase inp.days (yearsEnd inp.accrual 6 inp.atStartOfDay) = base
  intro hf hbase
  have hord := disabledFinish_ordered .negligenceNoInjury inp.days inp.accrual base.1 base.2 hbase
  revert hf hord
  unfold disabledFinish
  cases hrule : disabilityRule .negligenceNoInjury inp.days inp.accrual base.2 with
  | none =>
    intro hf hord
    obtain ⟨e, he, hday, _⟩ := capped (limit := yearsEnd act 15) hord rfl
    exact ⟨e, hf.trans he, fun _ => by simpa using hday, fun _ _ h => (by cases h)⟩
  | some p =>
    obtain ⟨sec, years⟩ := p
    have hend : ∀ y, disabilityEnd .negligenceNoInjury inp.days inp.accrual y =
        (inp.days.disabilityUntil?.map (fun ended => yearsEnd ended y true), false) := fun _ => rfl
    have hpen : (ClaimKind.negligenceNoInjury == .penaltyUnderOrdinance) = false := rfl
    simp only [hend, hpen, Bool.false_eq_true, ↓reduceIte]
    cases hu : inp.days.disabilityUntil? with
    | none =>
      simp only [Option.map_none, Option.filter_none, Option.any_none, Bool.false_eq_true, ↓reduceIte]
      intro hf _
      exact ⟨yearsEnd act 15, hf, fun h => (by cases h), fun _ _ _ => ⟨fun _ => rfl, fun _ h => (by cases h)⟩⟩
    | some ended =>
      simp only [Option.map_some]
      intro hf hord
      obtain ⟨x, hx, hxday⟩ := later_of_two (base := base.1) (x := yearsEnd ended years true) rfl
      have hx' : (match (some (yearsEnd ended years true)).filter (fun e => decide (e.day ≤ base.1.day)) with
        | some e => some (base.1.latest e)
        | none => some (yearsEnd ended years true)) = some x := hx
      rw [hx'] at hf hord
      obtain ⟨e, he, hday, _⟩ := capped (limit := yearsEnd act 15) hord rfl
      refine ⟨e, hf.trans he, fun h => (by cases h), fun _ _ h => ⟨fun h => (by cases h), fun u h2 => ?_⟩⟩
      cases h
      cases h2
      rw [hday, ← hxday]
      rfl

/-- If a relevant fact was still hidden when the right arose, neither the 3 years nor the 15 years apply (s. 26(6)): 6 years from the
discovery, however long ago the act was. -/
theorem limitation_concealed_negligence_has_no_15_year_limit (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (found : YMD)
    (h : evalLimitation cal inp = .ok r) (hn : inp.kind = .negligenceNoInjury) (ha : inp.acknowledgments = [])
    (hf : inp.days.discovery? = some found) (hlate : after found inp.accrual = true) (hd : inp.days.disabledOn inp.accrual = false) :
    r.clock.finish? = some (yearsEnd found 6) := by
  have hidden : inp.days.stillHidden inp.accrual = true := by unfold Days.stillHidden; rw [hf, Option.any_some]; exact hlate
  rw [negligence_finish h hn ha (not_found_early_if_hidden (fun _ => hidden))]
  have hstart : startOf inp.kind inp.days inp.accrual = (found, .discovery) := by
    unfold startOf
    rw [hn, hf]
    dsimp only
    rw [hlate]
    rfl
  have hrule : disabilityRule .negligenceNoInjury inp.days inp.accrual none = none := by unfold disabilityRule; simp [hd]
  unfold negligenceFinish disabledFinish
  rw [hf, hrule, hstart, hn]
  simp only [Option.isSome_some, ↓reduceIte]
  have : (Reason.discovery == Reason.accrual) = false := rfl
  rw [this, Bool.and_false]
  rfl

private theorem applyDisability_keeps (d : Days) (isFresh : Bool) (accrual : YMD) (base : End) (late? : Option YMD) (c : Clock) :
    (applyDisability .negligenceNoInjury d isFresh accrual base late? c).unsure = c.unsure := by
  unfold applyDisability
  split
  · rfl
  · rfl
  · dsimp only
    split
    · rfl
    · rfl

private theorem capAtLongstop_keeps {d : Days} {accrual act : YMD} {c : Clock} (h : c.unsure = true) :
    (capAtLongstop d accrual act c).unsure = true := by
  unfold capAtLongstop
  dsimp only
  split
  · exact h
  · split
    · rfl
    · exact h

private theorem negligence_clock {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r)
    (hn : inp.kind = .negligenceNoInjury) (ha : inp.acknowledgments = []) (hd : inp.days.discovery? = none) :
    ∃ six c, r.clock = applyNegligence inp.days false inp.accrual six c := by
  have hc := (living_eq h (by rw [hn]; rfl)).1
  rw [hc, ha, hn]
  unfold acknowledged takeInTurn
  rw [firstClock_eq (not_found_early_without hd _ _)]
  exact ⟨_, _, rfl⟩

private theorem firstClock_receipt {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r)
    (hn : inp.kind = .negligenceNoInjury) (ha : inp.acknowledgments = []) :
    r.clock = firstClock .negligenceNoInjury inp.days inp.accrual inp.atStartOfDay := by
  rw [(living_eq h (by rw [hn]; rfl)).1, ha, hn]
  rfl

private theorem late_act_unsure {d : Days} {accrual act : YMD} (atStart : Bool) (hd : d.stillHidden accrual = false)
    (hact : d.negligentAct? = some act) (hlate : after act accrual = true) :
    (runClock .negligenceNoInjury d accrual atStart false).unsure = true := by
  unfold runClock applyNegligence
  have hneg : (ClaimKind.negligenceNoInjury == .negligenceNoInjury) = true := rfl
  dsimp only
  rw [hd, hact, hneg]
  simp only [↓reduceIte, Option.getD_some, hlate, Bool.not_false, Bool.and_self]
  split
  · rw [applyDisability_keeps]
  · apply capAtLongstop_keeps
    rw [applyDisability_keeps]
    split
    · rfl
    · split <;> rfl

/-- An act after the accrual date is possible, but both dates need a check, so the receipt is Tier 1. -/
theorem limitation_later_negligent_act_stays_tier1 (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (act : YMD)
    (h : evalLimitation cal inp = .ok r) (hn : inp.kind = .negligenceNoInjury) (ha : inp.acknowledgments = [])
    (hd : inp.days.stillHidden inp.accrual = false) (hact : inp.days.negligentAct? = some act) (hlate : after act inp.accrual = true) :
    r.tier = .tier1OfficialVectors := by
  refine (limitation_tier_honesty cal inp r h).1.mpr (Or.inl ?_)
  rw [firstClock_receipt h hn ha]
  have h1 := late_act_unsure inp.atStartOfDay hd hact hlate
  have h2 := late_act_unsure (d := { inp.days with discovery? := none }) inp.atStartOfDay rfl hact hlate
  unfold firstClock
  dsimp only
  split
  · unfold eitherReading
    dsimp only
    split <;> split <;> first | exact h1 | exact h2 | rfl
  · exact h1

/-- Section 22 against the 15 years: no decision says which prevails. If s. 22 could end after the 15 years, even by one day, the receipt
keeps the earlier date, is Tier 1, and keeps the s. 22 date as one that can still be argued. The day of knowledge makes no difference. -/
theorem limitation_disability_against_15_years_is_unsettled (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (act : YMD)
    (h : evalLimitation cal inp = .ok r) (hn : inp.kind = .negligenceNoInjury) (ha : inp.acknowledgments = [])
    (hd : inp.days.discovery? = none) (hact : inp.days.negligentAct? = some act) (hdis : inp.days.disabledOn inp.accrual = true)
    (hlater : (yearsEnd act 15).day < (negligenceBySection22 inp.days).later) :
    r.clock.finish? = some (yearsEnd act 15) ∧ r.clock.arguable? = some (negligenceBySection22 inp.days) ∧
    r.tier = .tier1OfficialVectors := by
  obtain ⟨six, c, hc⟩ := negligence_clock h hn ha hd
  have hover : ∀ (c' : Clock) (base : End) (late? : Option YMD),
      (applyDisability .negligenceNoInjury inp.days false inp.accrual base late? c').finish?.any
        (fun e => decide (e.later ≤ (yearsEnd act 15).day)) = false := by
    intro c' base late?
    rw [applyDisability_finish]
    unfold disabledFinish
    rw [disabled_rule hdis]
    have hend : disabilityEnd .negligenceNoInjury inp.days inp.accrual ClaimKind.negligenceNoInjury.afterDisabilityYears =
        (inp.days.disabilityUntil?.map (fun ended => yearsEnd ended ClaimKind.negligenceNoInjury.afterDisabilityYears true), false) := rfl
    have hpen : (ClaimKind.negligenceNoInjury == .penaltyUnderOrdinance) = false := rfl
    simp only [hend, hpen, Bool.false_eq_true, ↓reduceIte]
    revert hlater
    unfold negligenceBySection22
    cases inp.days.disabilityUntil? with
    | none => intro _; rfl
    | some ended =>
      intro hlater
      simp only [Option.map_some]
      obtain ⟨x, hx, _⟩ := later_of_two (base := base) (x := yearsEnd ended ClaimKind.negligenceNoInjury.afterDisabilityYears true) rfl
      have hx' : (match (some (yearsEnd ended ClaimKind.negligenceNoInjury.afterDisabilityYears true)).filter
          (fun e => decide (e.day ≤ base.day)) with
        | some e => some (base.latest e)
        | none => some (yearsEnd ended ClaimKind.negligenceNoInjury.afterDisabilityYears true)) = some x := hx
      have := later_of_two_keeps hx'
      rw [hx']
      simp only [Option.any_some, decide_eq_false_iff_not]
      dsimp only at hlater
      omega
  have hkey : r.clock.finish? = some (yearsEnd act 15) ∧ r.clock.arguable? = some (negligenceBySection22 inp.days) ∧ r.clock.unsure = true := by
    rw [hc]
    unfold applyNegligence capAtLongstop
    rw [hd, hact]
    have h15 : negligenceLongstopYears = 15 := rfl
    simp only [Option.isSome_none, Bool.false_eq_true, ↓reduceIte, Option.getD_some, h15, hover, hdis, hlater, decide_true, Bool.and_self]
    exact ⟨trivial, trivial, trivial⟩
  exact ⟨hkey.1, hkey.2.1, (limitation_tier_honesty cal inp r h).1.mpr (Or.inl hkey.2.2)⟩

/-- When the 15 years and s. 22 are in doubt: what the clock keeps as arguable. -/
private theorem arguable_is_section_22 {d : Days} {accrual act : YMD} {atStart : Bool} {x : End} (hd : d.discovery? = none)
    (hact : d.negligentAct? = some act) (hx : (runClock .negligenceNoInjury d accrual atStart false).arguable? = some x) :
    d.disabledOn accrual = true ∧ (yearsEnd act 15).day < x.later ∧ x = negligenceBySection22 d ∧
    (runClock .negligenceNoInjury d accrual atStart false).finish? = some (yearsEnd act 15) := by
  have hkeep : ∀ (base : End) (late? : Option YMD) (c : Clock),
      (applyDisability .negligenceNoInjury d false accrual base late? c).arguable? = c.arguable? := by
    intro base late? c
    unfold applyDisability
    split
    · rfl
    · rfl
    · dsimp only
      split <;> rfl
  have hneg : (ClaimKind.negligenceNoInjury == .negligenceNoInjury) = true := rfl
  have h15 : negligenceLongstopYears = 15 := rfl
  unfold runClock applyNegligence at hx ⊢
  dsimp only at hx ⊢
  rw [hd, hact, hneg] at hx ⊢
  simp only [Option.isSome_none, Bool.false_eq_true, ↓reduceIte, Option.getD_some] at hx ⊢
  revert hx
  generalize hc : applyDisability .negligenceNoInjury d false accrual _ _ _ = c
  have hnone : c.arguable? = none := by
    rw [← hc, hkeep]
    split
    · split <;> rfl
    · split <;> split <;> rfl
  unfold capAtLongstop
  rw [h15]
  dsimp only
  split
  · intro hx; rw [hnone] at hx; cases hx
  · split
    · rename_i hboth
      rw [Bool.and_eq_true, decide_eq_true_eq] at hboth
      intro hx
      cases hx
      exact ⟨hboth.1, hboth.2, rfl, rfl⟩
    · intro hx; dsimp only at hx; rw [hnone] at hx; cases hx

/-- A tort that is not negligence has the 6 years and the s. 22 rule of negligence, and nothing from ss. 31 and 32. -/
private theorem tort_run {d : Days} {accrual : YMD} (hf : d.discovery?.isSome = true) (atStart : Bool) :
    runFinish .tort d accrual atStart = runFinish .negligenceNoInjury d accrual atStart := by
  rw [runFinish_plain (fun h => by cases h), runFinish_plain (fun _ => hf)]
  rfl

/-- Without the 15 years, a disability on the day the right arose carries the period at least as far as s. 22 allows. -/
private theorem without_reaches_section_22 {d : Days} {accrual : YMD} {atStart : Bool} (hf : d.discovery?.isSome = true)
    (hdis : d.disabledOn accrual = true) :
    match runFinish .negligenceNoInjury d accrual atStart with
    | none => d.disabilityUntil? = none
    | some e => (negligenceBySection22 d).day ≤ e.day ∧ (negligenceBySection22 d).later ≤ e.later := by
  rw [runFinish_plain (fun _ => hf)]
  unfold disabledFinish
  rw [disabled_rule hdis]
  have hend : disabilityEnd .negligenceNoInjury d accrual ClaimKind.negligenceNoInjury.afterDisabilityYears atStart =
      (d.disabilityUntil?.map (fun ended => yearsEnd ended ClaimKind.negligenceNoInjury.afterDisabilityYears true), false) := rfl
  have hpen : (ClaimKind.negligenceNoInjury == .penaltyUnderOrdinance) = false := rfl
  simp only [hend, hpen, Bool.false_eq_true, ↓reduceIte]
  generalize yearsEnd (startOf .negligenceNoInjury d accrual).1 _ _ = base
  unfold negligenceBySection22
  cases d.disabilityUntil? with
  | none => rfl
  | some ended =>
    simp only [Option.map_some]
    obtain ⟨e, he, hday⟩ := later_of_two (base := base) (x := yearsEnd ended ClaimKind.negligenceNoInjury.afterDisabilityYears true) rfl
    have hlater := later_of_two_keeps he
    rw [he]
    exact ⟨by rw [hday]; exact Nat.le_max_right _ _, hlater⟩

/-- The hidden fact was found by the day the right arose, so it is not settled whether s. 26(6) removes the 3 and 15 years in ss. 31 and 32.
Two other receipts show the two answers: `applied`, for the same claim without `discovery_date`, and `without`, for a tort that is not
negligence, which has the same 6 years. This receipt gives the earlier end. If the two differ, it is Tier 1 and the later end can still be
argued. That end is no earlier than one that `applied` keeps as arguable because of s. 22. -/
theorem limitation_early_discovery_exact (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (act : YMD)
    (h : evalLimitation cal inp = .ok r) (hn : inp.kind = .negligenceNoInjury) (ha : inp.acknowledgments = [])
    (he : foundEarly inp.kind inp.days inp.accrual = true) (hact : inp.days.negligentAct? = some act) :
    ∃ applied without, evalLimitation cal { inp with days := { inp.days with discovery? := none } } = .ok applied ∧
      evalLimitation cal { inp with kind := .tort } = .ok without ∧
      EndsNoEarlier applied.clock.finish? r.clock.finish? ∧ EndsNoEarlier without.clock.finish? r.clock.finish? ∧
      (applied.clock.finish? = without.clock.finish? → r.clock.finish? = applied.clock.finish?) ∧
      (applied.clock.finish? ≠ without.clock.finish? → r.tier = .tier1OfficialVectors ∧
        ((r.clock.finish? = applied.clock.finish? ∧ r.clock.arguable? = some (without.clock.finish?.getD noEnd)) ∨
         (r.clock.finish? = without.clock.finish? ∧ r.clock.arguable? = some (applied.clock.finish?.getD noEnd)))) ∧
      (∀ x, applied.clock.arguable? = some x → ∃ y, r.clock.arguable? = some y ∧ x.day ≤ y.day ∧ x.later ≤ y.later) := by
  have hk : inp.kind.afterDeath = false := by rw [hn]; rfl
  obtain ⟨h0, hs, hfirst, hlast, hdeath, hacttoday, hknew, hfound⟩ := (living_checks hk).mp (receipt_eq h).1
  obtain ⟨hfrom, htoday, hdis⟩ := first_checks.mp h0
  rw [hn] at hfrom
  have h1 : checkLimitation { inp with days := { inp.days with discovery? := none } } = .ok () :=
    (living_checks (inp := { inp with days := { inp.days with discovery? := none } }) hk).mpr
      ⟨first_checks.mpr ⟨by rw [hn]; exact hfrom, htoday, hdis⟩, hs, hfirst, hlast, hdeath, hacttoday, hknew, rfl⟩
  have h2 : checkLimitation { inp with kind := .tort } = .ok () :=
    (living_checks (inp := { inp with kind := .tort }) rfl).mpr
      ⟨first_checks.mpr ⟨hfrom, htoday, hdis⟩, hs, hfirst, hlast, hdeath, hacttoday, hknew, hfound⟩
  have hsome : inp.days.discovery?.isSome = true := by
    cases hf : inp.days.discovery? with
    | some _ => rfl
    | none => unfold foundEarly at he; rw [hf] at he; simp at he
  refine ⟨_, _, receipt_of_checks h1, receipt_of_checks h2, ?_⟩
  have ha' := firstClock_receipt (receipt_of_checks (cal := cal) h1) hn ha
  rw [firstClock_eq (not_found_early_without rfl _ _)] at ha'
  have hw' := simple_finish (receipt_of_checks (cal := cal) h2) rfl ha (not_found_early (by intro hx; cases hx) _ _)
  dsimp only at ha' hw'
  rw [tort_run hsome] at hw'
  have hr := firstClock_receipt h hn ha
  unfold firstClock at hr
  rw [hn] at he
  dsimp only at hr
  rw [he] at hr
  simp only [↓reduceIte] at hr
  have htier := (limitation_tier_honesty cal inp r h).1
  have harg := fun (x : End) => arguable_is_section_22 (d := { inp.days with discovery? := none }) (accrual := inp.accrual) (act := act)
    (atStart := inp.atStartOfDay) (x := x) rfl hact
  rw [← ha'] at harg hr
  have hwf := runClock_finish .negligenceNoInjury inp.days inp.accrual inp.atStartOfDay false
  rw [← hw'] at hwf
  revert hr harg hwf
  generalize (limitationCore cal { inp with days := { inp.days with discovery? := none } }).clock = b
  generalize (limitationCore cal { inp with kind := .tort }).clock = w
  generalize ha2 : runClock .negligenceNoInjury inp.days inp.accrual inp.atStartOfDay false = a
  intro hr harg hwf
  rw [← hwf]
  have hfin : r.clock.finish? = if endsBefore a.finish? b.finish? then a.finish? else b.finish? := by rw [hr, eitherReading_finish]
  have hafin : a.finish? = runFinish .negligenceNoInjury inp.days inp.accrual inp.atStartOfDay := by rw [← ha2]; exact runClock_finish _ _ _ _ _
  have hleast : EndsNoEarlier b.finish? r.clock.finish? ∧ EndsNoEarlier a.finish? r.clock.finish? := by
    rw [hfin]
    cases hb : endsBefore a.finish? b.finish? with
    | true => exact ⟨ends_before.1 hb, noEarlier_refl _⟩
    | false => exact ⟨noEarlier_refl _, ends_before.2 hb⟩
  have hdiffer : b.finish? ≠ a.finish? → r.clock.unsure = true ∧
      ((r.clock.finish? = b.finish? ∧ r.clock.arguable? = some (a.finish?.getD noEnd)) ∨
       (r.clock.finish? = a.finish? ∧ r.clock.arguable? = some (b.finish?.getD noEnd))) ∧
      (endsBefore a.finish? b.finish? = false → r.clock.arguable? = some (a.finish?.getD noEnd)) := by
    intro hne
    rw [hr]
    unfold eitherReading
    cases hb : endsBefore a.finish? b.finish? with
    | true =>
      have : (a.finish? == b.finish?) = false := by simpa using Ne.symm hne
      simp only [hb, ↓reduceIte, this, Bool.false_eq_true]
      exact ⟨trivial, Or.inr ⟨trivial, trivial⟩, fun h => (by cases h)⟩
    | false =>
      have : (b.finish? == a.finish?) = false := by simpa using hne
      simp only [hb, ↓reduceIte, this, Bool.false_eq_true]
      exact ⟨trivial, Or.inl ⟨trivial, trivial⟩, fun _ => trivial⟩
  refine ⟨hleast.1, hleast.2, fun heq => ?_, fun hne => ⟨htier.mpr (Or.inl (hdiffer hne).1), (hdiffer hne).2.1⟩, fun x hx => ?_⟩
  · rw [hfin, heq]
    split <;> rfl
  · obtain ⟨hdisabled, hlong, hxeq, hbfin⟩ := harg x hx
    have hge := without_reaches_section_22 (atStart := inp.atStartOfDay) hsome hdisabled
    have hord := runFinish_ordered .negligenceNoInjury inp.days inp.accrual inp.atStartOfDay
    rw [← hafin] at hge hord
    have hx22 : x = negligenceBySection22 inp.days := hxeq
    cases hw : a.finish? with
    | none =>
      rw [hw] at hge hdiffer
      have harguable := (hdiffer (by rw [hbfin]; intro hbad; cases hbad)).2.2 rfl
      refine ⟨_, harguable, ?_⟩
      rw [hx22, show negligenceBySection22 inp.days = noEnd by unfold negligenceBySection22; rw [hge]]
      exact ⟨Nat.le_refl _, Nat.le_refl _⟩
    | some e =>
      rw [hw] at hge hdiffer
      have ho := hord e hw
      dsimp only at hge
      rw [← hx22] at hge
      have hstop : (yearsEnd act 15).later = (yearsEnd act 15).day := rfl
      have hnot : endsBefore (some e) b.finish? = false := by
        rw [hbfin]
        cases hb : e.before (yearsEnd act 15) with
        | false => exact hb
        | true => have := (before_iff _ _).mp hb; omega
      have hne : b.finish? ≠ some e := by
        rw [hbfin]
        intro hbad
        have := congrArg End.later (Option.some.inj hbad)
        omega
      exact ⟨_, (hdiffer hne).2.2 hnot, hge.1, hge.2⟩

/-! ## Proofs: acknowledgments and part payments (ss. 17 and 23) -/

private theorem over_congr {a b : Clock} (h : a.finish? = b.finish?) (day : YMD) : a.over day = b.over day := by
  unfold Clock.over; rw [h]

private theorem outlasts_congr {a b : Clock} (x : Clock) (h : a.finish? = b.finish?) : x.outlasts a = x.outlasts b := by
  unfold Clock.outlasts; rw [h]

/-- One step of `takeInTurn`, seen from the end of the period. -/
private theorem takeInTurn_cons (cal : Calendar) (kind : ClaimKind) (d : Days) (day : YMD) (rest : List YMD) (c : Clock) (revived : Bool) :
    ((c.over day && kind == .recoverLand) = true →
      (takeInTurn cal kind d (day :: rest) c revived).1.finish? = c.finish? ∧ (takeInTurn cal kind d (day :: rest) c revived).2 = false) ∧
    ((c.over day && kind == .recoverLand) = false →
      takeInTurn cal kind d (day :: rest) c revived =
        if (freshClock kind d day).outlasts c then takeInTurn cal kind d rest (freshClock kind d day) (revived || c.over day)
        else takeInTurn cal kind d rest c revived) := by
  constructor
  · intro h
    unfold takeInTurn
    rw [h]
    simp only [↓reduceIte]
    split <;> exact ⟨rfl, rfl⟩
  · intro h
    rw [takeInTurn]
    rw [h]
    simp only [Bool.false_eq_true, ↓reduceIte]

private theorem takeInTurn_ge (cal : Calendar) (kind : ClaimKind) (d : Days) (made : List YMD) (c : Clock) (revived : Bool) :
    EndsNoEarlier (takeInTurn cal kind d made c revived).1.finish? c.finish? := by
  induction made generalizing c revived with
  | nil => exact noEarlier_refl _
  | cons day rest ih =>
    obtain ⟨h1, h2⟩ := takeInTurn_cons cal kind d day rest c revived
    cases h : (c.over day && kind == .recoverLand) with
    | true => rw [(h1 h).1]; exact noEarlier_refl _
    | false =>
      rw [h2 h]
      split
      · rename_i ho
        exact noEarlier_trans (ih _ _) (outlasts_le ho)
      · exact ih _ _

private theorem takeInTurn_land (cal : Calendar) (d : Days) (made : List YMD) (c : Clock) :
    (takeInTurn cal .recoverLand d made c false).2 = false := by
  induction made generalizing c with
  | nil => rfl
  | cons day rest ih =>
    obtain ⟨h1, h2⟩ := takeInTurn_cons cal .recoverLand d day rest c false
    cases h : c.over day with
    | true => exact (h1 (by rw [h]; rfl)).2
    | false =>
      rw [h2 (by rw [h]; rfl), h]
      split
      · exact ih _
      · exact ih _

private theorem increasing_tail {a : YMD} {l : List YMD} (h : increasing (a :: l) = true) : increasing l = true := by
  cases l with
  | nil => rfl
  | cons b t => unfold increasing at h; simp only [Bool.and_eq_true] at h; exact h.2

private theorem increasing_last {a last : YMD} {l : List YMD} (h : increasing (a :: (l ++ [last])) = true) :
    toDayNum a < toDayNum last := by
  induction l generalizing a with
  | nil =>
    simp only [List.nil_append, increasing, Bool.and_true, after, decide_eq_true_eq] at h
    exact h
  | cons b t ih =>
    have h1 := ih (increasing_tail h)
    simp only [List.cons_append, increasing, Bool.and_eq_true, after, decide_eq_true_eq] at h
    omega

private theorem over_eq {c : Clock} {e : End} (he : c.finish? = some e) (day : YMD) : c.over day = decide (e.day < toDayNum day) := by
  unfold Clock.over; rw [he, Option.any_some]

private theorem any_lt_trans {f? : Option End} {x y : Nat} (hxy : x < y) (h : f?.any (fun e => decide (e.day < x)) = true) :
    f?.any (fun e => decide (e.day < y)) = true := by
  cases f? with
  | none => exact h
  | some e => exact decide_eq_true (Nat.lt_trans (of_decide_eq_true h) hxy)

private theorem over_later {c : Clock} {a b : YMD} (h : c.over a = true) (hab : toDayNum a < toDayNum b) : c.over b = true :=
  any_lt_trans hab h

/-- The last acknowledgment acts on the result of the earlier ones. -/
private theorem takeInTurn_append (cal : Calendar) (kind : ClaimKind) (d : Days) (made : List YMD) (day : YMD) (c : Clock) (revived : Bool)
    (hs : increasing (made ++ [day]) = true) :
    let t := takeInTurn cal kind d made c revived
    (takeInTurn cal kind d (made ++ [day]) c revived).1.finish? =
      if (t.1.over day && kind == .recoverLand) then t.1.finish?
      else if (freshClock kind d day).outlasts t.1 then (freshClock kind d day).finish? else t.1.finish? := by
  induction made generalizing c revived with
  | nil =>
    dsimp only
    have e : takeInTurn cal kind d [] c revived = (c, revived) := by rw [takeInTurn]
    rw [e, List.nil_append]
    obtain ⟨h1, h2⟩ := takeInTurn_cons cal kind d day [] c revived
    cases h : (c.over day && kind == .recoverLand) with
    | true => rw [(h1 h).1]; rfl
    | false =>
      rw [h2 h]
      simp only [Bool.false_eq_true, ↓reduceIte]
      split
      · rw [takeInTurn]
      · rw [takeInTurn]
  | cons a rest ih =>
    dsimp only
    have hs' := increasing_tail hs
    obtain ⟨h1, h2⟩ := takeInTurn_cons cal kind d a (rest ++ [day]) c revived
    obtain ⟨g1, g2⟩ := takeInTurn_cons cal kind d a rest c revived
    rw [List.cons_append]
    cases h : (c.over a && kind == .recoverLand) with
    | true =>
      have hlast := increasing_last (l := rest) hs
      simp only [Bool.and_eq_true] at h
      have hov := over_later h.1 hlast
      rw [(h1 (by rw [h.1, h.2]; rfl)).1, over_congr (g1 (by rw [h.1, h.2]; rfl)).1, hov, h.2, (g1 (by rw [h.1, h.2]; rfl)).1]
      rfl
    | false =>
      rw [h2 h, g2 h]
      split
      · exact ih _ _ hs'
      · exact ih _ _ hs'

/-- Acknowledgments and part payments never make the period end earlier. -/
theorem limitation_acknowledgments_never_shorten (cal : Calendar) (inp : LimitationInput) (r₀ r : LimitationResult)
    (h₀ : evalLimitation cal { inp with acknowledgments := [] } = .ok r₀) (h : evalLimitation cal inp = .ok r)
    (hk : inp.kind.afterDeath = false) : EndsNoEarlier r.clock.finish? r₀.clock.finish? := by
  rw [(living_eq h hk).2.1, (living_eq h₀ hk).2.1]
  exact takeInTurn_ge _ _ _ _ _ _

/-- Each further acknowledgment, exactly. Time starts again on that day if that gives a later end. For land it does nothing once the period,
and with it the owner's title, has ended. -/
theorem limitation_next_acknowledgment_exact (cal : Calendar) (inp : LimitationInput) (made : List YMD) (day : YMD) (r₁ r₂ : LimitationResult)
    (h₁ : evalLimitation cal { inp with acknowledgments := made } = .ok r₁)
    (h₂ : evalLimitation cal { inp with acknowledgments := made ++ [day] } = .ok r₂) (hk : inp.kind.afterDeath = false) :
    let again := runClock inp.kind inp.days day false true
    (inp.kind = .recoverLand → r₁.clock.over day = true → r₂.clock.finish? = r₁.clock.finish?) ∧
    (inp.kind ≠ .recoverLand ∨ r₁.clock.over day = false →
      r₂.clock.finish? = if again.outlasts r₁.clock then again.finish? else r₁.clock.finish?) := by
  have hs := (accepted (receipt_eq h₂).1).1
  have e₁ := (living_eq h₁ hk).2.1
  have e₂ := (living_eq h₂ hk).2.1
  have key := takeInTurn_append cal inp.kind inp.days made day (firstClock inp.kind inp.days inp.accrual inp.atStartOfDay) false hs
  dsimp only at e₁ e₂ key ⊢
  rw [key, ← over_congr e₁, ← outlasts_congr _ e₁, ← e₁] at e₂
  have hfresh : (freshClock inp.kind inp.days day).outlasts r₁.clock = (runClock inp.kind inp.days day false true).outlasts r₁.clock := rfl
  have hfinish : (freshClock inp.kind inp.days day).finish? = (runClock inp.kind inp.days day false true).finish? := rfl
  rw [hfresh, hfinish] at e₂
  constructor
  · intro hl ho
    rw [e₂, ho, hl]
    rfl
  · intro hor
    have : (r₁.clock.over day && inp.kind == .recoverLand) = false := by
      rcases hor with hor | hor
      · have : (inp.kind == .recoverLand) = false := by simpa using hor
        rw [this, Bool.and_false]
      · rw [hor, Bool.false_and]
    rw [e₂, this]
    simp only [Bool.false_eq_true, ↓reduceIte]

/-- What it means that time starts again: the period from an acknowledgment ends when it would for a new claim that arose on that day. The
tool accepts such a claim, so the theorems on the end of a period apply to it. -/
theorem limitation_acknowledgment_counts_as_a_new_claim (cal : Calendar) (inp : LimitationInput) (made : List YMD) (day : YMD)
    (r : LimitationResult) (h : evalLimitation cal { inp with acknowledgments := made ++ [day] } = .ok r) (hka : inp.kind.acknowledgeable = true) :
    ∃ new, evalLimitation cal { inp with accrual := day, atStartOfDay := false, acknowledgments := [] } = .ok new ∧
      (runClock inp.kind inp.days day false true).finish? = new.clock.finish? := by
  have hk : inp.kind.afterDeath = false := by revert hka; cases inp.kind <;> simp [ClaimKind.acknowledgeable, ClaimKind.afterDeath]
  have hearly : foundEarly inp.kind inp.days day = false :=
    not_found_early (by intro hn; rw [hn] at hka; cases hka) _ _
  have hnew : checkLimitation { inp with accrual := day, atStartOfDay := false, acknowledgments := [] } = .ok () := by
    obtain ⟨h0, hs, hfirst, hlast, hrest⟩ := (living_checks (inp := { inp with acknowledgments := made ++ [day] }) hk).mp (receipt_eq h).1
    obtain ⟨hfrom, _, hdis⟩ := first_checks.mp h0
    refine (living_checks (inp := { inp with accrual := day, atStartOfDay := false, acknowledgments := [] }) hk).mpr
      ⟨first_checks.mpr ⟨?_, ?_, hdis⟩, rfl, rfl, rfl, hrest⟩
    · have hacc : toDayNum inp.accrual ≤ toDayNum day := by
        cases made with
        | nil => simp only [List.nil_append, List.head?_cons, bothAfter, after, decide_eq_false_iff_not] at hfirst; omega
        | cons b t =>
          have := increasing_last hs
          simp only [List.cons_append, List.head?_cons, bothAfter, after, decide_eq_false_iff_not] at hfirst
          omega
      simp only [after, decide_eq_false_iff_not] at hfrom ⊢
      omega
    · simpa using hlast
  refine ⟨_, receipt_of_checks hnew, ?_⟩
  rw [simple_finish (receipt_of_checks (cal := cal) hnew) hk rfl hearly]
  exact runClock_finish _ _ _ _ _

/-- Title to land is never revived. -/
theorem limitation_land_is_never_revived (cal : Calendar) (inp : LimitationInput) (r : LimitationResult)
    (h : evalLimitation cal inp = .ok r) (hl : inp.kind = .recoverLand) : r.revived = false := by
  rw [(living_eq h (by rw [hl]; rfl)).2.2.1, hl]
  exact takeInTurn_land _ _ _ _

private theorem plain_finish {kind : ClaimKind} {d : Days} (hk : kind.acknowledgeable = true) (hd : d.disabilityFrom? = none)
    (hf : d.discovery? = none) (day : YMD) (atStart : Bool) : runFinish kind d day atStart = some (yearsEnd day kind.years atStart) := by
  have hneg : (kind == .negligenceNoInjury) = false := by revert hk; cases kind <;> simp [ClaimKind.acknowledgeable]
  have hstart : startOf kind d day = (day, .accrual) := by
    unfold startOf
    rw [hf]
    revert hk
    cases kind <;> simp [ClaimKind.acknowledgeable]
  unfold runFinish disabledFinish
  rw [hstart, hneg, no_rule_without_disability hd]
  simp

private theorem yearsEnd_day_le (day : YMD) (years : Nat) (atStart : Bool) :
    (yearsEnd day years atStart).day ≤ toDayNum (anniversary day years) := by
  unfold yearsEnd
  dsimp only
  split <;> omega

private theorem takeInTurn_le {cal : Calendar} {kind : ClaimKind} {d : Days} (hk : kind.acknowledgeable = true) (hl : kind ≠ .recoverLand)
    (hd : d.disabilityFrom? = none) (hf : d.discovery? = none) (limit : Nat) (made : List YMD) (c : Clock) (revived : Bool)
    (hc : ∃ e, c.finish? = some e ∧ e.day ≤ limit) (hm : ∀ a ∈ made, toDayNum (anniversary a kind.years) ≤ limit) :
    ∃ e, (takeInTurn cal kind d made c revived).1.finish? = some e ∧ e.day ≤ limit := by
  have hland : (kind == .recoverLand) = false := by simpa using hl
  induction made generalizing c revived with
  | nil => exact hc
  | cons day rest ih =>
    rw [(takeInTurn_cons cal kind d day rest c revived).2 (by rw [hland, Bool.and_false])]
    have hrest := fun a ha => hm a (List.mem_cons_of_mem _ ha)
    split
    · refine ih _ _ ⟨_, (freshClock_finish kind d day).trans (plain_finish hk hd hf day false), ?_⟩ hrest
      exact Nat.le_trans (yearsEnd_day_le _ _ _) (hm day (List.mem_cons_self ..))
    · exact ih _ _ hc hrest

/-- A debt that was acknowledged or part paid, without a disability or a late discovery: so many years from the last such date, even if the
debt was already out of time then. -/
theorem limitation_debt_runs_from_the_last_acknowledgment (cal : Calendar) (inp : LimitationInput) (made : List YMD) (last : YMD)
    (r : LimitationResult) (h : evalLimitation cal inp = .ok r) (ha : inp.acknowledgments = made ++ [last])
    (hk : inp.kind.acknowledgeable = true) (hl : inp.kind ≠ .recoverLand) (hd : inp.days.disabilityFrom? = none)
    (hf : inp.days.discovery? = none) (hv : ValidDate inp.accrual) (hvm : ∀ a ∈ inp.acknowledgments, ValidDate a) :
    r.periodEnds? = some (anniversary last inp.kind.years) := by
  have hdeath : inp.kind.afterDeath = false := by revert hk; cases inp.kind <;> simp [ClaimKind.acknowledgeable, ClaimKind.afterDeath]
  have hland : (inp.kind == .recoverLand) = false := by simpa using hl
  obtain ⟨hs, hfirst, _⟩ := accepted (receipt_eq h).1
  rw [ha] at hs hfirst hvm
  have hvl : ValidDate last := hvm last (by simp)
  have hbefore : ∀ (l : List YMD), increasing (l ++ [last]) = true → ∀ a ∈ l, toDayNum a ≤ toDayNum last := by
    intro l
    induction l with
    | nil => intro _ a h; cases h
    | cons b t ih =>
      intro hi a hm
      rcases List.mem_cons.mp hm with rfl | hm
      · exact Nat.le_of_lt (increasing_last hi)
      · exact ih (increasing_tail hi) a hm
  have hacc : toDayNum inp.accrual ≤ toDayNum last := by
    cases made with
    | nil => simp only [List.nil_append, List.head?_cons, bothAfter, after, decide_eq_false_iff_not] at hfirst; omega
    | cons b t =>
      have := hbefore (b :: t) hs b (List.mem_cons_self ..)
      simp only [List.cons_append, List.head?_cons, bothAfter, after, decide_eq_false_iff_not] at hfirst
      omega
  have hend := (living_eq h hdeath).2.1
  rw [ha, takeInTurn_append _ _ _ _ _ _ _ hs, hland, Bool.and_false] at hend
  simp only [Bool.false_eq_true, ↓reduceIte] at hend
  obtain ⟨e, he, hle⟩ := takeInTurn_le (cal := cal) hk hl hd hf (toDayNum (anniversary last inp.kind.years)) made
    (firstClock inp.kind inp.days inp.accrual inp.atStartOfDay) false
    ⟨_, (congrArg Clock.finish? (firstClock_eq (not_found_early (by intro hn; rw [hn] at hk; cases hk) _ _) _)).trans
      ((runClock_finish _ _ _ _ _).trans (plain_finish hk hd hf _ _)),
      Nat.le_trans (yearsEnd_day_le _ _ _) (anniversary_keeps_the_order _ _ _ hv hvl hacc)⟩
    (fun a hm => anniversary_keeps_the_order _ _ _ (hvm a (by simp [hm])) hvl (hbefore made hs a hm))
  have hfresh := (freshClock_finish inp.kind inp.days last).trans (plain_finish hk hd hf last false)
  have hday : ∃ x, r.clock.finish? = some x ∧ x.day = toDayNum (anniversary last inp.kind.years) := by
    rw [hend]
    cases ho : (freshClock inp.kind inp.days last).outlasts
        (takeInTurn cal inp.kind inp.days made (firstClock inp.kind inp.days inp.accrual inp.atStartOfDay) false).1 with
    | true => exact ⟨_, hfresh, rfl⟩
    | false =>
      have := (outlasts_iff _ _).mp ho
      rw [he, hfresh] at this
      refine ⟨e, he, Nat.le_antisymm hle this⟩
  obtain ⟨x, hx, hxday⟩ := hday
  unfold LimitationResult.periodEnds?
  rw [hx]
  simp only [Option.map_some, hxday]
  rw [day_number_round_trip _ (anniversary_is_valid _ _ hvl)]

private theorem takeInTurn_cites {cal : Calendar} {kind : ClaimKind} {d : Days} (hl : kind ≠ .recoverLand) (made : List YMD) (c : Clock)
    (revived : Bool) :
    let t := (takeInTurn cal kind d made c revived).1
    (Sec.s23_3 ∈ c.sections → Sec.s23_3 ∈ t.sections) ∧ (t.finish? = c.finish? ∨ Sec.s23_3 ∈ t.sections) := by
  have hland : (kind == .recoverLand) = false := by simpa using hl
  induction made generalizing c revived with
  | nil => exact ⟨id, Or.inl rfl⟩
  | cons day rest ih =>
    rw [(takeInTurn_cons cal kind d day rest c revived).2 (by rw [hland, Bool.and_false])]
    split
    · have hin : Sec.s23_3 ∈ (freshClock kind d day).sections := by
        unfold freshClock
        rw [hland]
        simp
      have := (ih (freshClock kind d day) (revived || c.over day)).1 hin
      exact ⟨fun _ => this, Or.inr this⟩
    · exact ih c revived

/-- Whether an acknowledgment starts time again for a judgment debt is not settled, so a receipt that relies on one is Tier 1. -/
theorem limitation_acknowledged_judgment_stays_tier1 (cal : Calendar) (inp : LimitationInput) (r₀ r : LimitationResult)
    (h₀ : evalLimitation cal { inp with acknowledgments := [] } = .ok r₀) (h : evalLimitation cal inp = .ok r)
    (hj : inp.kind = .judgment) (hne : r.clock.finish? ≠ r₀.clock.finish?) : r.tier = .tier1OfficialVectors := by
  have hk : inp.kind.afterDeath = false := by rw [hj]; rfl
  refine (limitation_tier_honesty cal inp r h).1.mpr (Or.inl ?_)
  obtain ⟨hc, he, _⟩ := living_eq h hk
  have he₀ := (living_eq h₀ hk).2.1
  have hcite := (takeInTurn_cites (cal := cal) (kind := inp.kind) (d := inp.days) (by rw [hj]; decide) inp.acknowledgments
    (firstClock inp.kind inp.days inp.accrual inp.atStartOfDay) false).2
  have hin := hcite.resolve_left (fun hsame => hne (he.trans (hsame.trans he₀.symm)))
  rw [hc]
  unfold acknowledged
  dsimp only
  have hjb : (inp.kind == .judgment) = true := by rw [hj]; rfl
  rw [hjb]
  split
  · simp only [List.contains_iff_mem, hin, ↓reduceIte, Bool.true_and]
  · simp only [List.contains_iff_mem, hin, ↓reduceIte, Bool.true_and]

/-- An acknowledgment of title that came just after the period: closed offices may have carried the period on to it. The receipt keeps the end
of the period, is Tier 1, and keeps a later end as one that can still be argued. -/
theorem limitation_title_acknowledged_just_too_late_is_unsettled (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (day : YMD)
    (rest : List YMD) (e : End) (h : evalLimitation cal inp = .ok r) (hl : inp.kind = .recoverLand) (ha : inp.acknowledgments = day :: rest)
    (he : (firstClock inp.kind inp.days inp.accrual inp.atStartOfDay).finish? = some e) (hlate : e.day < toDayNum day)
    (hsoon : toDayNum day ≤ cal.possibleEnd e) :
    r.clock.finish? = some e ∧ r.clock.arguable?.isSome = true ∧ r.tier = .tier1OfficialVectors := by
  have hk : inp.kind.afterDeath = false := by rw [hl]; rfl
  have hc := (living_eq h hk).1
  have hover : (firstClock inp.kind inp.days inp.accrual inp.atStartOfDay).over day = true := by
    rw [over_eq he, decide_eq_true hlate]
  have hkey : r.clock.finish? = some e ∧ r.clock.arguable?.isSome = true ∧ r.clock.unsure = true := by
    rw [hc, ha]
    unfold acknowledged takeInTurn
    have hlb : (inp.kind == .recoverLand) = true := by rw [hl]; rfl
    have hjb : (inp.kind == .judgment) = false := by rw [hl]; rfl
    have hs : (some e).any (fun e => decide (toDayNum day ≤ cal.possibleEnd e)) = true := by
      rw [Option.any_some]
      exact decide_eq_true hsoon
    rw [hover, hlb, hjb]
    simp only [Bool.and_self, ↓reduceIte, he, hs, Bool.false_and, Bool.false_eq_true]
    exact ⟨trivial, rfl, trivial⟩
  exact ⟨hkey.1, hkey.2.1, (limitation_tier_honesty cal inp r h).1.mpr (Or.inl hkey.2.2)⟩

/-! ## Proofs: claims after an injured person's death (ss. 27(5) and 28) -/

private theorem death_eq {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} {death : YMD}
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = true) (hd : inp.days.death? = some death) :
    r.clock = (afterDeathClock cal inp.kind inp.days inp.accrual death).1 ∧
    r.barred = (afterDeathClock cal inp.kind inp.days inp.accrual death).2 := by
  obtain ⟨_, rfl⟩ := receipt_eq h
  obtain ⟨_, hc, hb, _⟩ := core_eq cal inp
  have he : decidingClock cal inp = ((afterDeathClock cal inp.kind inp.days inp.accrual death).1,
      (afterDeathClock cal inp.kind inp.days inp.accrual death).2, false) := by
    unfold decidingClock
    rw [hk, hd]
    rfl
  rw [he] at hc hb
  exact ⟨hc, hb⟩

/-- The clock of an injury uses only the day of knowledge, the discovery and the disability. -/
private theorem injury_clock (d : Days) (accrual : YMD) (hf : d.discovery? = none) :
    runClock .personalInjury d accrual false false =
      runClock .personalInjury { knowledge? := d.knowledge?, disabilityFrom? := d.disabilityFrom?, disabilityUntil? := d.disabilityUntil? }
        accrual false false := by
  obtain ⟨known?, act?, death?, claimantKnew?, found?, began?, ended?, injuredBegan?, injuredEnded?⟩ := d
  cases hf
  have hstart : startOf .personalInjury ⟨known?, act?, death?, claimantKnew?, none, began?, ended?, injuredBegan?, injuredEnded?⟩ accrual =
      startOf .personalInjury { knowledge? := known?, disabilityFrom? := began?, disabilityUntil? := ended? } accrual := rfl
  have hrule : disabilityRule .personalInjury ⟨known?, act?, death?, claimantKnew?, none, began?, ended?, injuredBegan?, injuredEnded?⟩
      accrual none = disabilityRule .personalInjury { knowledge? := known?, disabilityFrom? := began?, disabilityUntil? := ended? }
      accrual none := rfl
  have hend : ∀ years, disabilityEnd .personalInjury
      ⟨known?, act?, death?, claimantKnew?, none, began?, ended?, injuredBegan?, injuredEnded?⟩ accrual years =
      disabilityEnd .personalInjury { knowledge? := known?, disabilityFrom? := began?, disabilityUntil? := ended? } accrual years :=
    fun _ => rfl
  have hneg : (ClaimKind.personalInjury == .negligenceNoInjury) = false := rfl
  unfold runClock applyDisability
  rw [hstart, hrule]
  simp only [hend, hneg, Bool.false_eq_true, ↓reduceIte]

/-- The clock of the injured person's own claim, for any disability. -/
private theorem own_receipt (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (death : YMD) (began? ended? : Option YMD)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = true) (hd : inp.days.death? = some death)
    (hdis : checkDisability "" began? ended? = .ok ()) :
    ∃ own, evalLimitation cal
        { kind := .personalInjury, accrual := inp.accrual, assessment? := inp.assessment?
          days := { knowledge? := inp.days.knowledge?, disabilityFrom? := began?, disabilityUntil? := ended? } } = .ok own ∧
      own.clock = runClock .personalInjury { knowledge? := inp.days.knowledge?, disabilityFrom? := began?, disabilityUntil? := ended? }
        inp.accrual false false := by
  obtain ⟨h0, hknew⟩ := death_checks (receipt_eq h).1 hk hd
  obtain ⟨hfrom, htoday, _⟩ := first_checks.mp h0
  have hinj : inp.kind.accrualFrom = ClaimKind.personalInjury.accrualFrom := by
    revert hk; cases inp.kind <;> simp [ClaimKind.afterDeath, ClaimKind.accrualFrom, ClaimKind.injury]
  rw [hinj] at hfrom
  have hown := (living_checks (inp := {
      kind := .personalInjury, accrual := inp.accrual, assessment? := inp.assessment?
      days := { knowledge? := inp.days.knowledge?, disabilityFrom? := began?, disabilityUntil? := ended? } }) rfl).mpr
    ⟨first_checks.mpr ⟨hfrom, htoday, hdis, rfl⟩, rfl, rfl, rfl, rfl, rfl, hknew, rfl⟩
  exact ⟨_, receipt_of_checks hown, (living_eq (receipt_of_checks (cal := cal) hown) rfl).1⟩

/-- The injured person's own clock, which decides whether they were still in time when they died (ss. 27(5) and 28(2)), is that of a receipt
for their own claim: `personal_injury`, with their own day of knowledge and their own disability. -/
theorem limitation_own_clock_is_the_injured_persons_claim (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (death : YMD)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = true) (hd : inp.days.death? = some death)
    (hf : inp.days.discovery? = none) :
    ∃ own, evalLimitation cal
        { kind := .personalInjury, accrual := inp.accrual, assessment? := inp.assessment?
          days := { knowledge? := inp.days.knowledge?
                    disabilityFrom? := inp.days.injuredDisabilityFrom?, disabilityUntil? := inp.days.injuredDisabilityUntil? } } = .ok own ∧
      ownClock inp.days inp.accrual = own.clock := by
  have hdis := (first_checks.mp (death_checks (receipt_eq h).1 hk hd).1).2.2.2
  have hdis' : checkDisability "" inp.days.injuredDisabilityFrom? inp.days.injuredDisabilityUntil? = .ok () := by
    unfold checkDisability at hdis ⊢
    simpa only [bind_ok, require_ok, exists_and_left, exists_const] using hdis
  obtain ⟨own, he, hc⟩ := own_receipt cal inp r death _ _ h hk hd hdis'
  exact ⟨own, he, (injury_clock { inp.days with
    disabilityFrom? := inp.days.injuredDisabilityFrom?, disabilityUntil? := inp.days.injuredDisabilityUntil? } _ hf).trans hc.symm⟩

/-- When only s. 22 is left: the claim is for the estate, s. 22(1) extended the injured person's own period, and without the disability they
would have been out of time when they died. -/
theorem limitation_only_section_22_left_exact (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (death : YMD)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = true) (hd : inp.days.death? = some death)
    (hf : inp.days.discovery? = none) :
    ∃ plain, evalLimitation cal
        { kind := .personalInjury, accrual := inp.accrual, assessment? := inp.assessment?
          days := { knowledge? := inp.days.knowledge? } } = .ok plain ∧
      (onlySection22Left inp.kind inp.days inp.accrual death = true ↔
        inp.kind = .estateOfInjuredPerson ∧ .s22_1 ∈ (ownClock inp.days inp.accrual).sections ∧ plain.clock.over death = true) := by
  obtain ⟨plain, he, hc⟩ := own_receipt cal inp r death none none h hk hd rfl
  refine ⟨plain, he, ?_⟩
  have hsame : runClock .personalInjury { inp.days with disabilityFrom? := none, disabilityUntil? := none } inp.accrual false false =
      plain.clock := (injury_clock { inp.days with disabilityFrom? := none, disabilityUntil? := none } _ hf).trans hc.symm
  unfold onlySection22Left
  rw [hsame]
  simp only [Bool.and_eq_true, beq_iff_eq, List.contains_iff_mem, and_assoc]

private theorem own_not_arguable (d : Days) (accrual : YMD) : (ownClock d accrual).arguable? = none := by
  unfold ownClock runClock
  have hn : (ClaimKind.personalInjury == .negligenceNoInjury) = false := rfl
  have hp : (ClaimKind.personalInjury == .penaltyUnderOrdinance) = false := rfl
  dsimp only
  rw [hn]
  simp only [Bool.false_eq_true, ↓reduceIte]
  unfold applyDisability
  split
  · rfl
  · rfl
  · dsimp only
    split
    · rfl
    · rw [hp]; rfl

private theorem barred_eq (cal : Calendar) (kind : ClaimKind) (d : Days) (accrual death : YMD)
    (ho : (ownClock d accrual).over death = true) :
    let t := afterDeathClock cal kind d accrual death
    let soon := (ownClock d accrual).finish?.any (fun e => decide (toDayNum death ≤ cal.possibleEnd e))
    t.2 = true ∧ t.1.finish? = (ownClock d accrual).finish? ∧ (d.injuredDisabilityFrom? = none → t.1.unsure = true) ∧
    (soon = true → t.1.unsure = true ∧ t.1.arguable?.isSome = true) ∧ (soon = false → t.1.arguable? = none) := by
  have ha := own_not_arguable d accrual
  unfold afterDeathClock
  dsimp only
  rw [ho]
  simp only [↓reduceIte]
  generalize ownClock d accrual = own at *
  cases hi : d.injuredDisabilityFrom? <;>
    cases hs : own.finish?.any (fun e => decide (toDayNum death ≤ cal.possibleEnd e)) <;> simp [ha, hs]

/-- A claim that the injured person could no longer bring when they died is not in time for the estate or a dependant (s. 28(2)). It is
"expired", unless closed offices may have carried the injured person's period to the day of death. A doubt is always Tier 1, and so is an
answer that does not say whether the injured person was under a disability. -/
theorem limitation_out_of_time_at_death_exact (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (death : YMD) (e : End)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = true) (hd : inp.days.death? = some death)
    (he : (ownClock inp.days inp.accrual).finish? = some e) (hlate : e.day < toDayNum death) :
    r.barred = true ∧ r.clock.finish? = some e ∧ r.time.status? ≠ some .inTime ∧
    (cal.possibleEnd e < toDayNum death → r.time.status? = some .expired) ∧
    (toDayNum death ≤ cal.possibleEnd e → r.clock.arguable?.isSome = true ∧ r.tier = .tier1OfficialVectors) ∧
    (inp.days.injuredDisabilityFrom? = none → r.tier = .tier1OfficialVectors) := by
  have ho : (ownClock inp.days inp.accrual).over death = true := by rw [over_eq he, decide_eq_true hlate]
  obtain ⟨hc, hb⟩ := death_eq h hk hd
  obtain ⟨b1, b2, b3, b4, b5⟩ := barred_eq cal inp.kind inp.days inp.accrual death ho
  rw [← hb] at b1
  rw [← hc] at b2 b3 b4 b5
  rw [he, Option.any_some] at b4 b5
  have hs := barred_status h b1
  have htier := (limitation_tier_honesty cal inp r h).1
  refine ⟨b1, b2.trans he, ?_, fun hx => ?_, fun hx => ?_, fun hx => htier.mpr (Or.inl (b3 hx))⟩
  · rw [hs]
    intro hx
    exact barredStatus_ne _ _ _ (Option.some.inj hx)
  · rw [hs, b5 (decide_eq_false (Nat.not_le_of_lt hx))]
    rfl
  · have := b4 (decide_eq_true hx)
    exact ⟨this.2, htier.mpr (Or.inl this.1)⟩

private theorem alive_eq {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} {death : YMD}
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = true) (hd : inp.days.death? = some death)
    (ho : (ownClock inp.days inp.accrual).over death = false) :
    r.clock = fromDeath inp.kind inp.days inp.accrual death ∧ r.barred = false := by
  obtain ⟨hc, hb⟩ := death_eq h hk hd
  unfold afterDeathClock at hc hb
  dsimp only at hc hb
  rw [ho] at hc hb
  exact ⟨hc, hb⟩

/-- The later of the end counted from the death and the end counted from the claimant's own knowledge after it. -/
private theorem deathClock_finish (kind : ClaimKind) (d : Days) (death : YMD) {x : End}
    (hx : runFinish kind { d with knowledge? := none } death false = some x) :
    ∃ e, (deathClock kind d death).finish? = some e ∧
      (∀ known, d.claimantKnowledge? = some known → after known death = true → e.day = max x.day (yearsEnd known kind.years).day) ∧
      ((∀ known, d.claimantKnowledge? = some known → after known death = false) → e = x) := by
  have hrun : (runClock kind { d with knowledge? := none } death false false).finish? = some x := (runClock_finish _ _ _ _ _).trans hx
  have hf : (deathClock kind d death).finish? =
      (fromClaimantKnowledge kind d death (runClock kind { d with knowledge? := none } death false false)).finish? := rfl
  rw [hf]
  unfold fromClaimantKnowledge
  generalize runClock kind { d with knowledge? := none } death false false = c at *
  cases hck : d.claimantKnowledge? with
  | none => exact ⟨x, hrun, fun _ h => (by cases h), fun _ => rfl⟩
  | some known =>
    dsimp only
    rw [hrun, Option.any_some]
    generalize hyk : yearsEnd known kind.years = k
    cases ha : after known death with
    | false =>
      refine ⟨x, ?_, fun z hz h => ?_, fun _ => rfl⟩
      · simp only [Bool.false_and, Bool.false_eq_true, ↓reduceIte]
        exact hrun
      · cases hz; rw [ha] at h; cases h
    | true =>
      by_cases hlt : x.day < k.day
      · refine ⟨k, ?_, fun z hz _ => ?_, fun hz => ?_⟩
        · simp only [hlt, decide_true, Bool.and_self, ↓reduceIte]
        · cases hz; rw [hyk]; exact (Nat.max_eq_right (Nat.le_of_lt hlt)).symm
        · have := hz known rfl; rw [ha] at this; cases this
      · refine ⟨x, ?_, fun z hz _ => ?_, fun _ => rfl⟩
        · simp only [hlt, decide_false, Bool.and_false, Bool.false_eq_true, ↓reduceIte]
          exact hrun
        · cases hz; rw [hyk]; exact (Nat.max_eq_left (Nat.le_of_not_lt hlt)).symm

private theorem death_start {kind : ClaimKind} (hk : kind.afterDeath = true) (d : Days) (death : YMD) (hf : d.discovery? = none) :
    startOf kind { d with knowledge? := none } death = (death, .accrual) := by
  unfold startOf
  dsimp only
  rw [hf]
  split <;> simp_all

/-- When the injured person was still in time at death: 3 years from the death, or from the day the claimant knew if that is later. -/
theorem limitation_after_death_exact (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (death : YMD)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = true) (hd : inp.days.death? = some death)
    (hf : inp.days.discovery? = none) (ho : (ownClock inp.days inp.accrual).over death = false)
    (h22 : onlySection22Left inp.kind inp.days inp.accrual death = false) (hdis : inp.days.disabledOn death = false) :
    ∃ e, r.clock.finish? = some e ∧
      (∀ known, inp.days.claimantKnowledge? = some known → after known death = true →
        e.day = max (yearsEnd death 3).day (yearsEnd known 3).day) ∧
      ((∀ known, inp.days.claimantKnowledge? = some known → after known death = false) → e = yearsEnd death 3) := by
  have hyears : inp.kind.years = 3 := by revert hk; cases inp.kind <;> simp [ClaimKind.afterDeath, ClaimKind.years]
  have hneg : (inp.kind == .negligenceNoInjury) = false := by revert hk; cases inp.kind <;> simp [ClaimKind.afterDeath]
  have hx : runFinish inp.kind { inp.days with knowledge? := none } death false = some (yearsEnd death 3) := by
    unfold runFinish disabledFinish
    have hrule : disabilityRule inp.kind { inp.days with knowledge? := none } death none = none := by
      have : ({ inp.days with knowledge? := none } : Days).disabledOn death = false := hdis
      unfold disabilityRule
      rw [this]
      rfl
    rw [death_start hk _ _ hf, hrule, hneg, hyears]
    rfl
  obtain ⟨e, he, h1, h2⟩ := deathClock_finish _ _ _ hx
  rw [hyears] at h1
  refine ⟨e, ?_, h1, h2⟩
  rw [(alive_eq h hk hd ho).1]
  unfold fromDeath
  rw [h22]
  exact he

/-- A dependant under a disability on the day of the death: time does not end while it continues, and then 3 years from its end count too. -/
theorem limitation_disabled_dependant_exact (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (death ended : YMD)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind = .fatalAccidentDependant) (hd : inp.days.death? = some death)
    (hf : inp.days.discovery? = none) (ho : (ownClock inp.days inp.accrual).over death = false) (hdis : inp.days.disabledOn death = true)
    (hu : inp.days.disabilityUntil? = some ended) :
    ∃ e, r.clock.finish? = some e ∧
      (∀ known, inp.days.claimantKnowledge? = some known → after known death = true →
        e.day = max (max (yearsEnd death 3).day (yearsEnd ended 3 true).day) (yearsEnd known 3).day) ∧
      ((∀ known, inp.days.claimantKnowledge? = some known → after known death = false) →
        e.day = max (yearsEnd death 3).day (yearsEnd ended 3 true).day) := by
  have hkd : inp.kind.afterDeath = true := by rw [hk]; rfl
  have hyears : inp.kind.years = 3 := by rw [hk]; rfl
  have hx : ∃ x, runFinish inp.kind { inp.days with knowledge? := none } death false = some x ∧
      x.day = max (yearsEnd death 3).day (yearsEnd ended 3 true).day := by
    unfold runFinish disabledFinish
    have hrule : disabilityRule inp.kind { inp.days with knowledge? := none } death none = some (.s22_1, 3) := by
      have : ({ inp.days with knowledge? := none } : Days).disabledOn death = true := hdis
      rw [disabled_rule this, hk]
      rfl
    have hend : disabilityEnd inp.kind { inp.days with knowledge? := none } death 3 = (some (yearsEnd ended 3 true), false) := by
      unfold disabilityEnd
      dsimp only
      rw [hu, hk]
      rfl
    have hneg : (inp.kind == .negligenceNoInjury) = false := by rw [hk]; rfl
    have hpen : (inp.kind == .penaltyUnderOrdinance) = false := by rw [hk]; rfl
    rw [death_start hkd _ _ hf, hrule, hneg, hyears]
    simp only [hend, hpen, Bool.false_and, Bool.false_eq_true, ↓reduceIte]
    exact later_of_two rfl
  obtain ⟨x, hx, hxday⟩ := hx
  obtain ⟨e, he, h1, h2⟩ := deathClock_finish _ _ _ hx
  rw [hyears] at h1
  have h22 : onlySection22Left inp.kind inp.days inp.accrual death = false := by unfold onlySection22Left; rw [hk]; rfl
  refine ⟨e, ?_, fun known hz ha => (by rw [h1 known hz ha, hxday]), fun hz => (by rw [h2 hz, hxday])⟩
  rw [(alive_eq h hkd hd ho).1]
  unfold fromDeath
  rw [h22]
  exact he

/-- An estate whose injured person was kept in time only by s. 22 has what s. 22 allows: the injured person's own end or, if the disability
lasted until the death, 3 years from it. The claimant's knowledge makes no difference. -/
theorem limitation_estate_with_only_section_22 (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (death : YMD)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind.afterDeath = true) (hd : inp.days.death? = some death)
    (ho : (ownClock inp.days inp.accrual).over death = false) (h22 : onlySection22Left inp.kind inp.days inp.accrual death = true) :
    r.clock.finish? = some ((ownClock inp.days inp.accrual).finish?.getD (yearsEnd death 3)) ∧ r.clock.onlySection22 = true := by
  rw [(alive_eq h hk hd ho).1]
  unfold fromDeath
  rw [h22]
  exact ⟨rfl, rfl⟩

/-- While a dependant's disability continues, time does not run out. -/
theorem limitation_dependant_disability_continues (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (death : YMD)
    (h : evalLimitation cal inp = .ok r) (hk : inp.kind = .fatalAccidentDependant) (hd : inp.days.death? = some death)
    (ho : (ownClock inp.days inp.accrual).over death = false) (hdis : inp.days.disabledOn death = true)
    (hu : inp.days.disabilityUntil? = none) : r.clock.finish? = none ∧ r.time.status? = some .inTime := by
  have hkd : inp.kind.afterDeath = true := by rw [hk]; rfl
  obtain ⟨hclock, hbar⟩ := alive_eq h hkd hd ho
  have h22 : onlySection22Left inp.kind inp.days inp.accrual death = false := by unfold onlySection22Left; rw [hk]; rfl
  have hrun : (runClock inp.kind { inp.days with knowledge? := none } death false false).finish? = none := by
    rw [runClock_finish, runFinish_plain (by rw [hk]; intro hx; cases hx)]
    have hdis' : ({ inp.days with knowledge? := none } : Days).disabledOn death = true := hdis
    unfold disabledFinish disabilityEnd
    rw [disabled_rule hdis', hk]
    dsimp only
    rw [hu]
    rfl
  have hf : r.clock.finish? = none := by
    have hsame : (deathClock inp.kind inp.days death).finish? = (fromClaimantKnowledge inp.kind inp.days death
        (runClock inp.kind { inp.days with knowledge? := none } death false false)).finish? := rfl
    rw [hclock]
    unfold fromDeath
    rw [h22]
    refine hsame.trans ?_
    unfold fromClaimantKnowledge
    cases inp.days.claimantKnowledge? with
    | none => exact hrun
    | some known =>
      dsimp only
      rw [hrun, Option.any_none, Bool.and_false]
      exact hrun
  refine ⟨hf, ?_⟩
  obtain ⟨_, rfl⟩ := receipt_eq h
  obtain ⟨_, hc, hb, _, ht, _⟩ := core_eq cal inp
  rw [hb] at hbar
  rw [hc] at hf
  rw [ht, hbar, hf]
  simp

/-! ## Proofs: one certain date -/

private theorem takeInTurn_ordered (cal : Calendar) (kind : ClaimKind) (d : Days) (made : List YMD) (c : Clock) (revived : Bool)
    (hc : Ordered c.finish?) : Ordered (takeInTurn cal kind d made c revived).1.finish? := by
  induction made generalizing c revived with
  | nil => exact hc
  | cons day rest ih =>
    obtain ⟨h1, h2⟩ := takeInTurn_cons cal kind d day rest c revived
    cases h : (c.over day && kind == .recoverLand) with
    | true => rw [(h1 h).1]; exact hc
    | false =>
      rw [h2 h]
      split
      · refine ih _ _ ?_
        rw [freshClock_finish]
        exact runFinish_ordered _ _ _ _
      · exact ih _ _ hc

private theorem fromDeath_ordered (kind : ClaimKind) (d : Days) (accrual death : YMD) : Ordered (fromDeath kind d accrual death).finish? := by
  unfold fromDeath
  dsimp only
  split
  · have hown : Ordered (ownClock d accrual).finish? := by
      unfold ownClock
      rw [runClock_finish]
      exact runFinish_ordered _ _ _ _
    cases hf : (ownClock d accrual).finish? with
    | none => exact yearsEnd_ordered _ _ _
    | some e => exact ordered_some (hown e hf)
  · have hrun : Ordered (runClock kind { d with knowledge? := none } death false false).finish? := by
      rw [runClock_finish]
      exact runFinish_ordered _ _ _ _
    unfold deathClock fromClaimantKnowledge
    dsimp only
    generalize runClock kind { d with knowledge? := none } death false false = c at *
    cases d.claimantKnowledge? with
    | none => exact hrun
    | some known =>
      dsimp only
      split
      · exact yearsEnd_ordered _ _ _
      · exact hrun

private theorem finish_ordered {cal : Calendar} {inp : LimitationInput} {r : LimitationResult} (h : evalLimitation cal inp = .ok r) :
    Ordered r.clock.finish? := by
  cases hk : inp.kind.afterDeath with
  | false =>
    rw [(living_eq h hk).2.1]
    refine takeInTurn_ordered _ _ _ _ _ _ ?_
    rw [firstClock_finish]
    exact firstFinish_ordered _ _ _ _
  | true =>
    obtain ⟨_, rfl⟩ := receipt_eq h
    rw [(core_eq cal inp).2.1]
    unfold decidingClock
    rw [hk]
    simp only [↓reduceIte]
    generalize inp.days.death?.getD inp.accrual = death
    cases ho : (ownClock inp.days inp.accrual).over death with
    | true =>
      rw [(barred_eq cal inp.kind inp.days inp.accrual death ho).2.1]
      unfold ownClock
      rw [runClock_finish]
      exact runFinish_ordered _ _ _ _
    | false =>
      unfold afterDeathClock
      dsimp only
      rw [ho]
      exact fromDeath_ordered _ _ _ _

/-- If the period has an end, a Tier 3 answer that is not "expired" gives one date and no doubt about it: an open day, outside the long
closures, on both ways of counting. If a continuing disability leaves the period without an end, the answer is "in_time" without a date. -/
theorem limitation_tier3_gives_one_certain_date (cal : Calendar) (inp : LimitationInput) (r : LimitationResult) (e : End)
    (h : evalLimitation cal inp = .ok r) (hb : r.barred = false) (he : r.clock.finish? = some e)
    (ht : r.tier = .tier3Lean4Proved) (hs : r.time.status? ≠ some .expired) :
    cal.closureAt e = none ∧ r.time.fileBy? = some e.day ∧ r.time.extended? = some e.day ∧ e.later = e.day ∧
    cal.closed e.day = false := by
  have hu := ((limitation_tier_honesty cal inp r h).2.mp ht).2
  have hord := finish_ordered h e he
  rw [time_eq h hb he] at hu hs ⊢
  cases hc : cal.closureAt e with
  | some c =>
    rw [(timing_closure cal e _ _ c hc).2.2] at hu
    cases hu
  | none =>
    obtain ⟨hf, hx, heq⟩ := timing_certain cal e _ _ hc hu hs
    have h1 := last_open_day_is_not_later cal e.day
    have h2 := next_open_day_is_not_earlier cal e.later
    have h3 := next_open_day_is_open cal e.later
    have h4 : cal.lastOpen e.day = e.day := by omega
    have h5 : cal.nextOpen e.later = e.day := by omega
    rw [h5] at h3 hx
    rw [h4] at hf
    exact ⟨rfl, hf, hx, by omega, h3⟩

/-! ## Proofs: which court -/

private theorem forum_eq {inp : ForumInput} {r : ForumResult} (h : evalForum inp = .ok r) :
    r = forumCore inp ∧ after limits2003.inForceFrom inp.filed = false ∧ checkForumValues inp = .ok () ∧ checkForumEquity inp = .ok () := by
  unfold evalForum at h
  obtain ⟨_, h1, h⟩ := bind_ok.mp h
  obtain ⟨_, h2, h⟩ := bind_ok.mp h
  obtain ⟨_, h3, h⟩ := bind_ok.mp h
  cases h
  exact ⟨rfl, by simpa using require_ok.mp h1, h2, h3⟩

private theorem money_amount {inp : ForumInput} (hc : checkForumValues inp = .ok ()) (hm : inp.kind.forMoney = true) :
    inp.deductions?.getD 0 < inp.claim?.getD 0 := by
  unfold checkForumValues at hc
  obtain ⟨_, _, hc⟩ := bind_ok.mp hc
  obtain ⟨_, _, hc⟩ := bind_ok.mp hc
  have := require_ok.mp hc
  simpa [hm] using this

/-- The limits are those in force on the day the claim is filed: the 2003 limits until 2 December 2018, the 2018 limits from the next day.
Earlier days than 1 December 2003 are refused. -/
theorem forum_limits_follow_the_filing_date (inp : ForumInput) (r : ForumResult) (h : evalForum inp = .ok r) (hv : ValidDate inp.filed) :
    limits2003.inForceFrom.toKey ≤ inp.filed.toKey ∧
    (inp.filed.toKey < limits2018.inForceFrom.toKey → r.limits = limits2003) ∧
    (limits2018.inForceFrom.toKey ≤ inp.filed.toKey → r.limits = limits2018) := by
  obtain ⟨rfl, hfrom, _⟩ := forum_eq h
  have v03 : ValidDate limits2003.inForceFrom := by unfold ValidDate; decide
  have v18 : ValidDate limits2018.inForceFrom := by unfold ValidDate; decide
  have h03 := (day_numbers_keep_the_order _ _ hv v03).1
  have h18 := (day_numbers_keep_the_order _ _ hv v18).1
  have hl : (forumCore inp).limits = limitsOn inp.filed := rfl
  rw [hl]
  unfold limitsOn
  refine ⟨?_, fun hx => ?_, fun hx => ?_⟩
  · unfold after at hfrom
    have := of_decide_eq_false hfrom
    rw [h03] at this
    exact Nat.le_of_not_lt this
  · unfold after
    rw [decide_eq_true (h18.mpr hx)]
    rfl
  · unfold after
    rw [decide_eq_false (fun hy => absurd (h18.mp hy) (Nat.not_lt_of_le hx))]
    rfl

/-- The land test, exactly. The District Court can hear the case if any known value is within the limit. It cannot if all the values are known
and over the limit. Otherwise a missing value could still decide. -/
theorem forum_land_test_exact (values : List (Option Nat)) (limit : Nat) :
    (within values limit = some true ↔ ∃ x, some x ∈ values ∧ x ≤ limit) ∧
    (within values limit = some false ↔ (∀ x, some x ∈ values → limit < x) ∧ none ∉ values) := by
  have hany : values.any (fun v => v.any (fun x => decide (x ≤ limit))) = true ↔ ∃ x, some x ∈ values ∧ x ≤ limit := by
    rw [List.any_eq_true]
    constructor
    · rintro ⟨v, hv, h⟩
      cases v with
      | none => cases h
      | some x => exact ⟨x, hv, by simpa using h⟩
    · rintro ⟨x, hx, hle⟩
      exact ⟨some x, hx, by simpa using hle⟩
  have hall : values.all Option.isSome = true ↔ none ∉ values := by
    rw [List.all_eq_true]
    constructor
    · intro h hn
      cases h none hn
    · intro h v hv
      cases v with
      | none => exact absurd hv h
      | some x => rfl
  unfold within
  cases ha : values.any (fun v => v.any (fun x => decide (x ≤ limit))) with
  | true =>
    have hx := hany.mp ha
    refine ⟨⟨fun _ => hx, fun _ => by simp⟩, ⟨fun h => by simp at h, fun h => ?_⟩⟩
    obtain ⟨x, hm, hle⟩ := hx
    have := h.1 x hm
    omega
  | false =>
    have hno : ¬ ∃ x, some x ∈ values ∧ x ≤ limit := fun h => by rw [hany.mpr h] at ha; cases ha
    have hover : ∀ x, some x ∈ values → limit < x := fun x hx => Nat.lt_of_not_le (fun hle => hno ⟨x, hx, hle⟩)
    cases hb : values.all Option.isSome with
    | true => exact ⟨⟨fun h => by simp at h, fun h => absurd h hno⟩, ⟨fun _ => ⟨hover, hall.mp hb⟩, fun _ => by simp⟩⟩
    | false =>
      refine ⟨⟨fun h => by simp at h, fun h => absurd h hno⟩, ⟨fun h => by simp at h, fun h => ?_⟩⟩
      rw [hall.mpr h.2] at hb
      cases hb

/-- A money claim where nobody disputes who owns land, exactly: up to the tribunal's limit it goes to the tribunal, unless other relief or an
excluded kind of claim keeps it out. Otherwise the District Court hears it up to its own limit, and the Court of First Instance above that. -/
theorem forum_money_exact (inp : ForumInput) (r : ForumResult) (h : evalForum inp = .ok r) (hm : inp.kind.forMoney = true)
    (ht : inp.title = false) :
    let amount := inp.claim?.getD 0 - inp.deductions?.getD 0
    let small := !inp.otherRelief && !inp.excluded
    0 < amount ∧
    (r.court = .smallClaims ↔ small = true ∧ amount ≤ r.limits.smallClaimsCents) ∧
    (r.court = .district ↔ ¬ (small = true ∧ amount ≤ r.limits.smallClaimsCents) ∧ amount ≤ r.limits.districtMoneyCents) ∧
    (r.court = .firstInstance ↔ ¬ (small = true ∧ amount ≤ r.limits.smallClaimsCents) ∧ r.limits.districtMoneyCents < amount) := by
  obtain ⟨rfl, _, hc, _⟩ := forum_eq h
  have hpos := money_amount hc hm
  have hland : inp.kind.onlyLand = false := by revert hm; cases inp.kind <;> simp [Proceeding.forMoney, Proceeding.onlyLand]
  dsimp only
  refine ⟨by omega, ?_⟩
  simp only [forumCore, courtFor, ForumInput.inTribunal, ForumInput.inDistrict, ForumInput.small, ForumInput.amount?, ForumInput.landWithin,
    ForumInput.districtLimit, hm, ht, hland, ↓reduceIte, Bool.false_eq_true, Option.any_some, Option.all_some, Bool.true_and, beq_self_eq_true]
  generalize inp.claim?.getD 0 - inp.deductions?.getD 0 = amount
  generalize (!inp.otherRelief && !inp.excluded) = small
  generalize (limitsOn inp.filed).smallClaimsCents = a
  generalize (limitsOn inp.filed).districtMoneyCents = b
  cases small <;> by_cases h1 : amount ≤ a <;> by_cases h2 : amount ≤ b <;> simp [h1, h2] <;> omega

/-- Possession of land, or only the title to it, exactly: the District Court if any value that counts is within the limit. The receipt says
"Court of First Instance" for certain only if every value is known. -/
theorem forum_land_exact (inp : ForumInput) (r : ForumResult) (h : evalForum inp = .ok r) (hl : inp.kind.onlyLand = true)
    (ht : inp.title = false) :
    let values := inp.rentIfLet ++ [inp.rateable?, inp.annual?]
    (r.court = .district ↔ ∃ x, some x ∈ values ∧ x ≤ r.limits.districtLandValueCents) ∧
    (r.court = .firstInstance ↔ ∀ x, some x ∈ values → r.limits.districtLandValueCents < x) ∧
    (r.court = .firstInstance → (r.tier = .tier3Lean4Proved ↔ none ∉ values)) := by
  obtain ⟨rfl, _, _, _⟩ := forum_eq h
  have hm : inp.kind.forMoney = false := by revert hl; cases inp.kind <;> simp [Proceeding.forMoney, Proceeding.onlyLand]
  have he : (inp.kind == .equity) = false := by revert hl; cases inp.kind <;> simp [Proceeding.onlyLand]
  obtain ⟨h1, h2⟩ := forum_land_test_exact (inp.rentIfLet ++ [inp.rateable?, inp.annual?]) (limitsOn inp.filed).districtLandValueCents
  dsimp only
  simp only [ForumResult.tier, forumCore, forumUnsure, ForumInput.onlyRentWithin, ForumInput.valueMissing, ForumInput.titleInTribunal,
    courtFor, ForumInput.inTribunal, ForumInput.inDistrict, ForumInput.small, ForumInput.amount?, ForumInput.landWithin,
    ForumInput.byAllValues, hm, ht, hl, he, ↓reduceIte, Bool.false_eq_true, Option.all_none, Option.any_none, Bool.false_and,
    Bool.and_true, Bool.or_false, Bool.false_or, Bool.not_false]
  generalize inp.rentIfLet ++ [inp.rateable?, inp.annual?] = values at *
  generalize (limitsOn inp.filed).districtLandValueCents = limit at *
  cases hw : within values limit with
  | none =>
    rw [hw] at h1 h2
    have hno : ¬ ∃ x, some x ∈ values ∧ x ≤ limit := fun hx => by have := h1.mpr hx; cases this
    have hover : ∀ x, some x ∈ values → limit < x := fun x hx => Nat.lt_of_not_le (fun hle => hno ⟨x, hx, hle⟩)
    have hmissing : none ∈ values := Classical.byContradiction (fun hn => by have := h2.mpr ⟨hover, hn⟩; cases this)
    refine ⟨⟨fun hx => by simp at hx, fun hx => absurd hx hno⟩, ⟨fun _ => hover, fun _ => by simp⟩, fun _ => ⟨fun hx => ?_, fun hx => absurd hmissing hx⟩⟩
    simp [tierFor] at hx
  | some b =>
    rw [hw] at h1 h2
    cases b with
    | true =>
      obtain ⟨x, hx, hle⟩ := h1.mp rfl
      refine ⟨⟨fun _ => ⟨x, hx, hle⟩, fun _ => by simp⟩, ⟨fun hy => by simp at hy, fun hy => ?_⟩, fun hy => by simp at hy⟩
      have := hy x hx
      omega
    | false =>
      obtain ⟨hover, hall⟩ := h2.mp rfl
      refine ⟨⟨fun hx => by simp at hx, fun ⟨x, hx, hle⟩ => ?_⟩, ⟨fun _ => hover, fun _ => by simp⟩, fun _ => ⟨fun _ => hall, fun _ => by simp [tierFor]⟩⟩
      have := hover x hx
      omega

/-- An equity case where nobody disputes who owns land, exactly. The higher limit applies if the case is wholly about land, or if the part that
is not about land is within the ordinary limit (s. 37(2)). -/
theorem forum_equity_exact (inp : ForumInput) (r : ForumResult) (value : Nat) (h : evalForum inp = .ok r) (hk : inp.kind = .equity)
    (hv : inp.claim? = some value) (ht : inp.title = false) :
    let onLand := inp.land? = some .wholly ∨ (inp.land? = some .partly ∧ ∃ x, inp.nonLand? = some x ∧ x ≤ r.limits.districtEquityCents)
    r.court ≠ .smallClaims ∧ r.giveUp? = none ∧ r.tier = .tier3Lean4Proved ∧
    (onLand → (r.court = .district ↔ value ≤ r.limits.districtEquityLandCents)) ∧
    (¬ onLand → (r.court = .district ↔ value ≤ r.limits.districtEquityCents)) := by
  obtain ⟨rfl, _, _, _⟩ := forum_eq h
  have h1 : inp.kind.forMoney = false := by rw [hk]; rfl
  have h2 : inp.kind.onlyLand = false := by rw [hk]; rfl
  have h3 : (inp.kind == .equity) = true := by rw [hk]; rfl
  have hon : inp.equityOnLand (limitsOn inp.filed) = true ↔
      (inp.land? = some .wholly ∨ (inp.land? = some .partly ∧ ∃ x, inp.nonLand? = some x ∧ x ≤ (limitsOn inp.filed).districtEquityCents)) := by
    unfold ForumInput.equityOnLand
    simp only [Bool.or_eq_true, beq_iff_eq, Bool.and_eq_true, Option.any_eq_true, decide_eq_true_eq]
  dsimp only
  have hl : (forumCore inp).limits = limitsOn inp.filed := rfl
  rw [hl, ← hon]
  simp only [ForumResult.tier, forumCore, forumUnsure, ForumInput.onlyRentWithin, ForumInput.valueMissing, ForumInput.titleInTribunal, giveUpFor,
    courtFor, ForumInput.inTribunal, ForumInput.inDistrict, ForumInput.small, ForumInput.amount?, ForumInput.landWithin,
    ForumInput.districtLimit, h1, h2, h3, ht, hv, ↓reduceIte, Bool.false_eq_true, Option.all_some, Bool.false_and, beq_self_eq_true, Bool.true_and]
  cases inp.equityOnLand (limitsOn inp.filed) <;> simp only [↓reduceIte, Bool.false_eq_true]
  · by_cases hx : value ≤ (limitsOn inp.filed).districtEquityCents <;> simp [hx, tierFor]
  · by_cases hx : value ≤ (limitsOn inp.filed).districtEquityLandCents <;> simp [hx, tierFor]

private theorem tier_of_three (a b c : Bool) :
    (tierFor (a || b || c) = .tier1OfficialVectors ↔ a = true ∨ b = true ∨ c = true) ∧
    (tierFor (a || b || c) = .tier3Lean4Proved ↔ a = false ∧ b = false ∧ c = false) := by
  cases a <;> cases b <;> cases c <;> simp [tierFor]

/-- Tier 1 exactly for the three open points: only the rent is within the limit although title is disputed, a value that was not given could
decide, or the tribunal is an answer although the case turns on who owns land. Otherwise Tier 3. -/
theorem forum_tier_honesty (inp : ForumInput) (r : ForumResult) (h : evalForum inp = .ok r) :
    (r.tier = .tier1OfficialVectors ↔
      inp.onlyRentWithin r.limits = true ∨ inp.valueMissing r.limits = true ∨ inp.titleInTribunal r.limits = true) ∧
    (r.tier = .tier3Lean4Proved ↔
      inp.onlyRentWithin r.limits = false ∧ inp.valueMissing r.limits = false ∧ inp.titleInTribunal r.limits = false) := by
  obtain ⟨rfl, _⟩ := forum_eq h
  exact tier_of_three _ _ _

/-- A small claim that raises title to land: the tribunal is still the answer, or an option, but the receipt is Tier 1, whatever the land is
worth. -/
theorem forum_title_in_the_tribunal_stays_tier1 (inp : ForumInput) (r : ForumResult) (h : evalForum inp = .ok r) (ht : inp.title = true)
    (hc : r.court = .smallClaims ∨ ∃ g, r.giveUp? = some g ∧ g.court = .smallClaims) : r.tier = .tier1OfficialVectors := by
  refine (forum_tier_honesty inp r h).1.mpr (Or.inr (Or.inr ?_))
  obtain ⟨rfl, _⟩ := forum_eq h
  unfold ForumInput.titleInTribunal
  rw [ht, Bool.true_and, Bool.or_eq_true]
  rcases hc with hc | ⟨g, hg, hgc⟩
  · left; exact beq_iff_eq.mpr hc
  · right
    have hg : giveUpFor inp (forumCore inp).limits = some g := hg
    rw [hg, Option.any_some]
    exact beq_iff_eq.mpr hgc

/-- When a money claim or a claim for possession also decides who owns land, only the rateable value and the annual value count (s. 36). In
equity the rent counts as well (s. 37(4)), but a case that only the rent brings within the limit is Tier 1. -/
theorem forum_disputed_title_exact (inp : ForumInput) (r : ForumResult) (h : evalForum inp = .ok r) (ht : inp.title = true)
    (hc : r.court ≠ .smallClaims) :
    let two := [inp.rateable?, inp.annual?]
    let limit := r.limits.districtLandValueCents
    let amountFits := ∀ a, inp.amount? = some a → a ≤ inp.districtLimit r.limits
    (inp.kind ≠ .equity → (r.court = .district ↔ (∃ x, some x ∈ two ∧ x ≤ limit) ∧ amountFits)) ∧
    (inp.kind = .equity → (r.court = .district ↔ (∃ x, some x ∈ inp.rentIfLet ++ two ∧ x ≤ limit) ∧ amountFits) ∧
      (r.court = .district → (∀ x, some x ∈ two → limit < x) → r.tier = .tier1OfficialVectors)) := by
  obtain ⟨rfl, _⟩ := forum_eq h
  have hl : (forumCore inp).limits = limitsOn inp.filed := rfl
  have hct : (forumCore inp).court = courtFor inp (limitsOn inp.filed) := rfl
  have honest := (forum_tier_honesty inp _ h).1
  rw [hct] at hc
  dsimp only
  rw [hl] at honest ⊢
  rw [hct]
  have htrib : inp.inTribunal (limitsOn inp.filed) = false := by
    cases hx : inp.inTribunal (limitsOn inp.filed) with
    | false => rfl
    | true => unfold courtFor at hc; rw [hx] at hc; exact absurd rfl hc
  have hcourt : courtFor inp (limitsOn inp.filed) = .district ↔ inp.inDistrict (limitsOn inp.filed) = true := by
    unfold courtFor
    rw [htrib]
    cases inp.inDistrict (limitsOn inp.filed) <;> simp
  have hfits : inp.amount?.all (fun a => decide (a ≤ inp.districtLimit (limitsOn inp.filed))) = true ↔
      ∀ a, inp.amount? = some a → a ≤ inp.districtLimit (limitsOn inp.filed) := by
    cases inp.amount? <;> simp
  have hin : inp.inDistrict (limitsOn inp.filed) = true ↔ inp.landWithin (limitsOn inp.filed) = some true ∧
      ∀ a, inp.amount? = some a → a ≤ inp.districtLimit (limitsOn inp.filed) := by
    unfold ForumInput.inDistrict
    rw [Bool.and_eq_true, hfits, beq_iff_eq]
  rw [hcourt, hin]
  constructor
  · intro hk
    have hk : (inp.kind == .equity) = false := by simpa using hk
    have hw : inp.landWithin (limitsOn inp.filed) = inp.byTitle (limitsOn inp.filed) := by unfold ForumInput.landWithin; rw [ht, hk]; rfl
    rw [hw]
    unfold ForumInput.byTitle
    rw [(forum_land_test_exact _ _).1]
  · intro hk
    have hk : (inp.kind == .equity) = true := by simpa using hk
    have hw : inp.landWithin (limitsOn inp.filed) = inp.byAllValues (limitsOn inp.filed) := by unfold ForumInput.landWithin; rw [ht, hk]; rfl
    constructor
    · rw [hw]
      unfold ForumInput.byAllValues
      rw [(forum_land_test_exact _ _).1]
    · intro hd hover
      refine honest.mpr (Or.inl ?_)
      have hby : inp.byTitle (limitsOn inp.filed) ≠ some true := by
        unfold ForumInput.byTitle
        intro hx
        obtain ⟨x, hm, hle⟩ := (forum_land_test_exact _ _).1.mp hx
        have := hover x hm
        omega
      unfold ForumInput.onlyRentWithin
      rw [ht, hd.1]
      simp [hby]

private theorem court_rank_mono {t₁ d₁ t₂ d₂ : Bool} (ht : t₂ = true → t₁ = true) (hd : d₂ = true → d₁ = true) :
    (if t₁ then Court.smallClaims else if d₁ then .district else .firstInstance).rank ≤
      (if t₂ then Court.smallClaims else if d₂ then .district else .firstInstance).rank := by
  revert ht hd
  cases t₁ <;> cases d₁ <;> cases t₂ <;> cases d₂ <;> simp [Court.rank]

/-- Asking for more never moves a case to a lower court. -/
theorem forum_larger_claim_never_goes_lower (inp : ForumInput) (a b : Nat) (r₁ r₂ : ForumResult)
    (h₁ : evalForum { inp with claim? := some a } = .ok r₁) (h₂ : evalForum { inp with claim? := some b } = .ok r₂) (hab : a ≤ b) :
    r₁.court.rank ≤ r₂.court.rank := by
  obtain ⟨rfl, _⟩ := forum_eq h₁
  obtain ⟨rfl, _⟩ := forum_eq h₂
  have hamount : ∀ limit, (({ inp with claim? := some b } : ForumInput).amount?.all (fun x => decide (x ≤ limit)) = true →
        ({ inp with claim? := some a } : ForumInput).amount?.all (fun x => decide (x ≤ limit)) = true) ∧
      (({ inp with claim? := some b } : ForumInput).amount?.any (fun x => decide (x ≤ limit)) = true →
        ({ inp with claim? := some a } : ForumInput).amount?.any (fun x => decide (x ≤ limit)) = true) := by
    intro limit
    unfold ForumInput.amount?
    cases inp.kind.forMoney <;> cases (inp.kind == .equity) <;> simp <;> omega
  refine court_rank_mono (fun h => ?_) (fun h => ?_)
  · unfold ForumInput.inTribunal at h ⊢
    rw [Bool.and_eq_true] at h ⊢
    exact ⟨h.1, (hamount _).2 h.2⟩
  · unfold ForumInput.inDistrict at h ⊢
    rw [Bool.and_eq_true] at h ⊢
    exact ⟨h.1, (hamount _).1 h.2⟩

private theorem limits_in_order (filed : YMD) : (limitsOn filed).smallClaimsCents < (limitsOn filed).districtMoneyCents := by
  unfold limitsOn
  split <;> decide

/-- Which court hears a money claim of `amount`, when `land` is the answer of the land test. -/
private theorem money_court {inp : ForumInput} (hm : inp.kind.forMoney = true) :
    courtFor inp (limitsOn inp.filed) =
      (if inp.small = true ∧ inp.claim?.getD 0 - inp.deductions?.getD 0 ≤ (limitsOn inp.filed).smallClaimsCents then .smallClaims
       else if inp.landWithin (limitsOn inp.filed) = some true ∧
         inp.claim?.getD 0 - inp.deductions?.getD 0 ≤ (limitsOn inp.filed).districtMoneyCents then .district else .firstInstance) := by
  simp only [courtFor, ForumInput.inTribunal, ForumInput.inDistrict, ForumInput.amount?, ForumInput.districtLimit, hm, ↓reduceIte, Option.any_some,
    Option.all_some, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq]

private theorem new_court {inp : ForumInput} (hm : inp.kind.forMoney = true) (x : Nat) :
    (forumCore { inp with claim? := some x }).court =
      (if inp.small = true ∧ x - inp.deductions?.getD 0 ≤ (limitsOn inp.filed).smallClaimsCents then .smallClaims
       else if inp.landWithin (limitsOn inp.filed) = some true ∧ x - inp.deductions?.getD 0 ≤ (limitsOn inp.filed).districtMoneyCents
         then .district else .firstInstance) :=
  money_court (inp := { inp with claim? := some x }) hm

/-- The same case with a different amount is accepted, if the amount is still more than the deductions. -/
private theorem other_amount {inp : ForumInput} {r : ForumResult} (h : evalForum inp = .ok r) (hm : inp.kind.forMoney = true) (x : Nat)
    (hx : inp.deductions?.getD 0 < x) : evalForum { inp with claim? := some x } = .ok (forumCore { inp with claim? := some x }) := by
  obtain ⟨_, h1, h2, _⟩ := forum_eq h
  have he : (inp.kind != .equity) = true := by revert hm; cases inp.kind <;> simp [Proceeding.forMoney]
  unfold checkForumValues at h2
  obtain ⟨_, h3, h2⟩ := bind_ok.mp h2
  obtain ⟨_, h4, _⟩ := bind_ok.mp h2
  unfold evalForum checkForumValues checkForumEquity
  dsimp only
  have h5 : (!inp.kind.forMoney || decide (inp.deductions?.getD 0 < (some x).getD 0)) = true := by
    rw [Option.getD_some, decide_eq_true hx, Bool.or_true]
  rw [h1, h3, h4, h5, he]
  rfl

/-- Giving up exactly the amount in the receipt brings a money claim into the lower court that it names. Giving up one cent less does not. -/
theorem forum_giving_up_the_excess_is_exact (inp : ForumInput) (r : ForumResult) (g : GiveUp) (h : evalForum inp = .ok r)
    (hg : r.giveUp? = some g) :
    let claim := inp.claim?.getD 0
    0 < g.cents ∧ g.cents < claim ∧ g.court.rank < r.court.rank ∧
    (∃ r', evalForum { inp with claim? := some (claim - g.cents) } = .ok r' ∧ r'.court = g.court) ∧
    (∃ r', evalForum { inp with claim? := some (claim - g.cents + 1) } = .ok r' ∧ r'.court = r.court) := by
  obtain ⟨hr, _, hc, _⟩ := forum_eq h
  have hg : giveUpFor inp (limitsOn inp.filed) = some g := by rw [hr] at hg; exact hg
  have hm : inp.kind.forMoney = true := by
    cases hm : inp.kind.forMoney with
    | true => rfl
    | false => unfold giveUpFor at hg; rw [hm] at hg; cases hg
  have hpos := money_amount hc hm
  have hord := limits_in_order inp.filed
  have hcourt : r.court = courtFor inp (limitsOn inp.filed) := by rw [hr]; rfl
  have hnew := new_court (inp := inp) hm
  have hsmall : 0 < (limitsOn inp.filed).smallClaimsCents := by unfold limitsOn; split <;> decide
  dsimp only
  rw [hcourt]
  have hold := money_court (inp := inp) hm
  have hlimit : inp.districtLimit (limitsOn inp.filed) = (limitsOn inp.filed).districtMoneyCents := by
    unfold ForumInput.districtLimit; rw [hm, ite_eq_left rfl]
  unfold giveUpFor at hg
  have hamount : inp.amount? = some (inp.claim?.getD 0 - inp.deductions?.getD 0) := by
    unfold ForumInput.amount?; rw [hm, ite_eq_left rfl]
  dsimp only at hg
  rw [hm, hlimit, hamount, Option.getD_some] at hg
  simp only [↓reduceIte, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at hg
  revert hg hold hnew
  generalize (limitsOn inp.filed).smallClaimsCents = tribunal at *
  generalize (limitsOn inp.filed).districtMoneyCents = limit at *
  generalize inp.landWithin (limitsOn inp.filed) = land
  generalize courtFor inp (limitsOn inp.filed) = court
  intro hnew hold hg
  split at hg
  · rename_i hx
    cases hg
    dsimp only
    refine ⟨by omega, by omega, by rw [hx.2]; decide, ⟨_, other_amount h hm _ (by omega), ?_⟩, ⟨_, other_amount h hm _ (by omega), ?_⟩⟩
    · rw [hnew, ite_eq_left ⟨hx.1.1, by omega⟩]
    · rw [hnew, ite_eq_right (by omega)]
      rw [hx.2] at hold
      rw [ite_eq_right (by omega)] at hold
      split at hold
      · rename_i hy
        rw [ite_eq_left ⟨hy.1, by omega⟩, hx.2]
      · cases hold
  · split at hg
    · rename_i hx
      cases hg
      dsimp only
      have hfirst : court = .firstInstance := by rw [hold, ite_eq_right (by omega), ite_eq_right (by omega)]
      refine ⟨by omega, by omega, by rw [hfirst]; decide, ⟨_, other_amount h hm _ (by omega), ?_⟩, ⟨_, other_amount h hm _ (by omega), ?_⟩⟩
      · rw [hnew, ite_eq_right (by omega), ite_eq_left ⟨hx.1, by omega⟩]
      · rw [hnew, ite_eq_right (by omega), ite_eq_right (by omega), hfirst]
    · cases hg

/-- The receipt always offers the lower court when a money claim is over its limit and nobody disputes who owns land. -/
theorem forum_money_option_is_always_offered (inp : ForumInput) (r : ForumResult) (h : evalForum inp = .ok r) (hm : inp.kind.forMoney = true)
    (ht : inp.title = false) :
    let amount := inp.claim?.getD 0 - inp.deductions?.getD 0
    (r.court = .smallClaims → r.giveUp? = none) ∧
    (r.court = .district → r.giveUp? =
      if inp.small then some { court := .smallClaims, cents := amount - r.limits.smallClaimsCents } else none) ∧
    (r.court = .firstInstance → r.giveUp? = some { court := .district, cents := amount - r.limits.districtMoneyCents }) := by
  obtain ⟨rfl, _⟩ := forum_eq h
  have hord := limits_in_order inp.filed
  have hland : inp.kind.onlyLand = false := by revert hm; cases inp.kind <;> simp [Proceeding.forMoney, Proceeding.onlyLand]
  have hwithin : inp.landWithin (limitsOn inp.filed) = some true := by
    unfold ForumInput.landWithin
    rw [ht, hland, ite_eq_right Bool.false_ne_true, ite_eq_right Bool.false_ne_true]
  have hlimit : inp.districtLimit (limitsOn inp.filed) = (limitsOn inp.filed).districtMoneyCents := by
    unfold ForumInput.districtLimit; rw [hm, ite_eq_left rfl]
  have hamount : inp.amount? = some (inp.claim?.getD 0 - inp.deductions?.getD 0) := by
    unfold ForumInput.amount?; rw [hm, ite_eq_left rfl]
  have hcourt := money_court (inp := inp) hm
  have hgive : (forumCore inp).giveUp? = giveUpFor inp (limitsOn inp.filed) := rfl
  have hc : (forumCore inp).court = courtFor inp (limitsOn inp.filed) := rfl
  have hl : (forumCore inp).limits = limitsOn inp.filed := rfl
  dsimp only
  rw [hgive, hc, hl]
  unfold giveUpFor
  dsimp only
  rw [hm, hlimit, hamount, Option.getD_some, hwithin]
  rw [hwithin] at hcourt
  generalize inp.claim?.getD 0 - inp.deductions?.getD 0 = amount at *
  generalize (limitsOn inp.filed).smallClaimsCents = tribunal at *
  generalize (limitsOn inp.filed).districtMoneyCents = limit at *
  generalize courtFor inp (limitsOn inp.filed) = court at *
  subst hcourt
  cases inp.small <;> by_cases h1 : amount ≤ tribunal <;> by_cases h2 : amount ≤ limit <;> simp [h1, h2] <;> omega

/-! ## Worked examples -/

private def exampleHolidays : List YMD := [
  { year := 2026, month := 12, day := 25 }, { year := 2026, month := 12, day := 26 }, { year := 2027, month := 1, day := 1 }]

private def exampleCalendar : Calendar := pinnedCalendar exampleHolidays [2026, 2027]

/-- Two contracts worked out by hand from s. 4(1)(a): a breach on 10 March 2021, and one on 26 December 2020 whose 6 years end on a Saturday
that is a holiday, between Thursday 24 and Monday 28 December 2026. -/
theorem limitation_contract_examples :
    ((evalLimitation exampleCalendar { kind := .contract, accrual := { year := 2021, month := 3, day := 10 } }).toOption.map
      (fun r => (r.periodEnds?, r.time.fileBy?, r.time.extended?, r.tier)) =
      some (some { year := 2027, month := 3, day := 10 }, some (toDayNum { year := 2027, month := 3, day := 10 }),
        some (toDayNum { year := 2027, month := 3, day := 10 }), .tier3Lean4Proved)) ∧
    ((evalLimitation exampleCalendar { kind := .contract, accrual := { year := 2020, month := 12, day := 26 } }).toOption.map
      (fun r => (r.periodEnds?, r.time.fileBy?, r.time.extended?, r.tier)) =
      some (some { year := 2026, month := 12, day := 26 }, some (toDayNum { year := 2026, month := 12, day := 24 }),
        some (toDayNum { year := 2026, month := 12, day := 28 }), .tier1OfficialVectors)) := by
  decide +kernel

/-- HK$75,000 and one cent more, filed on 25 December 2026. -/
theorem forum_tribunal_limit_examples :
    ((evalForum { kind := .money, filed := { year := 2026, month := 12, day := 25 }, claim? := some 7500000 }).toOption.map
      (fun r => (r.court, r.giveUp?)) = some (.smallClaims, none)) ∧
    ((evalForum { kind := .money, filed := { year := 2026, month := 12, day := 25 }, claim? := some 7500001 }).toOption.map
      (fun r => (r.court, r.giveUp?)) = some (.district, some { court := .smallClaims, cents := 1 })) := by
  decide

/-! ## Theorem lists -/

/-- How periods are counted and what each status means. For every kind of claim. -/
def periodTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.day_number_round_trip",
  "HKRules.Rules.Cap347.LimitationForum.anniversary_keeps_the_date",
  "HKRules.Rules.Cap347.LimitationForum.first_day_counts_only_from_the_start_of_the_day",
  "HKRules.Rules.Cap347.LimitationForum.time_runs_from_the_latest_date",
  "HKRules.Rules.Cap347.LimitationForum.limitation_in_time_is_safe",
  "HKRules.Rules.Cap347.LimitationForum.limitation_expired_is_late_on_every_view",
  "HKRules.Rules.Cap347.LimitationForum.limitation_waiting_never_helps",
  "HKRules.Rules.Cap347.LimitationForum.limitation_tier3_gives_one_certain_date",
  "HKRules.Rules.Cap347.LimitationForum.limitation_closure_comes_before_holidays",
  "HKRules.Rules.Cap347.LimitationForum.limitation_tier_honesty"
]

def ordinaryTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_disability_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_disability_never_shortens"
]

def penaltyTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_penalty_keeps_the_ordinary_end"
]

def negligenceTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
  "HKRules.Rules.Cap347.LimitationForum.negligence_base_is_the_later",
  "HKRules.Rules.Cap347.LimitationForum.limitation_negligence_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_negligence_never_beyond_15_years",
  "HKRules.Rules.Cap347.LimitationForum.limitation_concealed_negligence_has_no_15_year_limit",
  "HKRules.Rules.Cap347.LimitationForum.limitation_early_discovery_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_disability_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_disability_never_shortens"
]

def landTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_land_disability_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_disability_never_shortens"
]

def acknowledgmentTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.limitation_acknowledgments_never_shorten",
  "HKRules.Rules.Cap347.LimitationForum.limitation_next_acknowledgment_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_acknowledgment_counts_as_a_new_claim"
]

/-- The injured person's own claim decides whether they were in time when they died, so the theorems on its end are cited too. -/
def deathTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.limitation_own_clock_is_the_injured_persons_claim",
  "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_disability_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_only_section_22_left_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_out_of_time_at_death_exact",
  "HKRules.Rules.Cap347.LimitationForum.limitation_after_death_exact"
]

/-- The theorems that a Tier 3 receipt cites: only those about its own kind of claim. -/
def limitationTheorems (inp : LimitationInput) : List String :=
  periodTheorems ++ (match inp.kind with
    | .negligenceNoInjury => negligenceTheorems
    | .penaltyUnderOrdinance => penaltyTheorems
    | .recoverLand => landTheorems ++ acknowledgmentTheorems ++
      ["HKRules.Rules.Cap347.LimitationForum.limitation_land_is_never_revived"]
    | .mortgagePrincipal | .mortgageInterest => landTheorems ++ acknowledgmentTheorems ++
      ["HKRules.Rules.Cap347.LimitationForum.limitation_debt_runs_from_the_last_acknowledgment"]
    | .estateOfInjuredPerson => deathTheorems ++
      ["HKRules.Rules.Cap347.LimitationForum.limitation_estate_with_only_section_22"]
    | .fatalAccidentDependant => deathTheorems ++
      ["HKRules.Rules.Cap347.LimitationForum.limitation_disabled_dependant_exact",
       "HKRules.Rules.Cap347.LimitationForum.limitation_dependant_disability_continues"]
    | .tort | .contribution | .personalInjury => ordinaryTheorems
    | _ => ordinaryTheorems ++ acknowledgmentTheorems ++
      ["HKRules.Rules.Cap347.LimitationForum.limitation_debt_runs_from_the_last_acknowledgment"])

def forumCommonTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.forum_limits_follow_the_filing_date",
  "HKRules.Rules.Cap347.LimitationForum.forum_tier_honesty"
]

def moneyTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.forum_money_exact",
  "HKRules.Rules.Cap347.LimitationForum.forum_money_option_is_always_offered",
  "HKRules.Rules.Cap347.LimitationForum.forum_giving_up_the_excess_is_exact",
  "HKRules.Rules.Cap347.LimitationForum.forum_larger_claim_never_goes_lower",
  "HKRules.Rules.Cap347.LimitationForum.forum_disputed_title_exact"
]

def landForumTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.forum_land_test_exact",
  "HKRules.Rules.Cap347.LimitationForum.forum_land_exact"
]

def equityTheorems : List String := [
  "HKRules.Rules.Cap347.LimitationForum.forum_equity_exact",
  "HKRules.Rules.Cap347.LimitationForum.forum_larger_claim_never_goes_lower",
  "HKRules.Rules.Cap347.LimitationForum.forum_land_test_exact",
  "HKRules.Rules.Cap347.LimitationForum.forum_disputed_title_exact"
]

def forumTheorems (kind : Proceeding) : List String :=
  forumCommonTheorems ++ (match kind with
    | .money | .sumUnderOrdinance => moneyTheorems
    | .recoveryOfLand => landForumTheorems ++ ["HKRules.Rules.Cap347.LimitationForum.forum_disputed_title_exact"]
    | .landTitle => landForumTheorems
    | .equity => equityTheorems)

/-! ## Strict CLI parsing & command registration -/

/-- The arguments of one call: a field and its value, or `none` for a JSON `null`. -/
private abbrev Fields := List (String × Option String)

private def readFields (args : List String) : Fields :=
  args.map (fun a =>
    match a.splitOn "=" with
    | [key] => (key, none)
    | key :: rest => (key, some (String.intercalate "=" rest))
    | [] => (a, none))

private def Fields.value? (f : Fields) (key : String) : Option String := (f.lookup key).join

private def sorted (l : List String) : List String := (l.toArray.qsort (· < ·)).toList

private def commonLimitationFields : List String := ["mode", "claim_type", "accrual_date", "assessment_date"]
private def startField : String := "right_arose_at_start_of_day"
private def disabilityFields : List String := ["disability_from", "disability_until"]
private def injuredFields : List String :=
  ["knowledge_date", "death_date", "claimant_knowledge_date", "injured_disability_from", "injured_disability_until"]

private def ClaimKind.fields (k : ClaimKind) : List String :=
  if k.acknowledgeable then [startField, "discovery_date", "acknowledgment_dates"] ++ disabilityFields
  else match k with
    | .negligenceNoInjury => [startField, "negligent_act_date", "knowledge_date", "discovery_date"] ++ disabilityFields
    | .personalInjury => [startField, "knowledge_date", "discovery_date"] ++ disabilityFields
    | .estateOfInjuredPerson => injuredFields
    | .fatalAccidentDependant => injuredFields ++ disabilityFields
    | _ => [startField, "discovery_date"] ++ disabilityFields

private def ClaimKind.required : ClaimKind → List String
  | .negligenceNoInjury => ["negligent_act_date"]
  | .estateOfInjuredPerson | .fatalAccidentDependant => ["death_date"]
  | _ => []

private def allLimitationFields : List String :=
  commonLimitationFields ++ [startField, "discovery_date", "acknowledgment_dates", "negligent_act_date"] ++ disabilityFields ++ injuredFields

private def landValueFields : List String := ["rateable_value_cents", "annual_value_cents"]

private def Proceeding.fields : Proceeding → List String
  | .money => ["claim_cents", "admitted_deductions_cents", "other_relief", "small_claims_excluded", "land_title_in_question"] ++ landValueFields
  | .sumUnderOrdinance => ["claim_cents", "other_relief", "land_title_in_question"] ++ landValueFields
  | .recoveryOfLand => ["annual_rent_cents", "land_title_in_question"] ++ landValueFields
  | .landTitle => landValueFields
  | .equity => ["claim_cents", "land_involved", "non_land_cents", "annual_rent_cents", "land_title_in_question"] ++ landValueFields

private def Proceeding.required : Proceeding → List String
  | .money | .sumUnderOrdinance => ["claim_cents"]
  | .recoveryOfLand | .landTitle => ["rateable_value_cents"]
  | .equity => ["claim_cents", "land_involved"]

private def commonForumFields : List String := ["mode", "proceeding_type", "filing_date"]
private def allForumFields : List String :=
  commonForumFields ++ Proceeding.money.fields ++ Proceeding.recoveryOfLand.fields ++ Proceeding.equity.fields

private def checkMode (mode : String) (known required : List String) (f : Fields) : Except String Unit := do
  require (f.all (fun p => known.contains p.1)) s!"Unknown or inapplicable fields for {mode}."
  require (f.all (fun p => p.2.isSome)) "Omit optional fields instead of passing null."
  let missing := required.filter (fun key => (f.lookup key).isNone)
  require missing.isEmpty s!"Missing for {mode}: {String.intercalate ", " missing}."

private def checkFields (kind : String) (allowed required : List String) (f : Fields) : Except String Unit := do
  let wrong := sorted ((f.map (·.1)).filter (fun key => !allowed.contains key))
  require wrong.isEmpty s!"This tool does not take these fields for {kind}: {String.intercalate ", " wrong}."
  let missing := required.filter (fun key => (f.lookup key).isNone)
  require missing.isEmpty s!"Missing for {kind}: {String.intercalate ", " missing}."

private def readEnum {α : Type} (field : String) (items : List α) (slug : α → String) (s : String) : Except String α :=
  match items.find? (fun x => slug x == s) with
  | some x => .ok x
  | none => .error s!"Field '{field}' must be one of ({String.intercalate ", " (items.map (fun x => s!"'{slug x}'"))})."

/-- `parseISO` ignores spaces around the date, so the text must also be the date as it is written out. -/
private def readDate (field s : String) (first : YMD := firstDate) : Except String YMD :=
  match (parseISO s).filter (fun d => d.toISO == s) with
  | none =>
    -- A date that does not exist also ends here. The Python layer has its own message for that.
    let otherYear := match s.splitOn "-" with
      | [y, m, d] => [y, m, d].all (fun part => part.all Char.isDigit) && y.length == 4 && m.length == 2 && d.length == 2 &&
        y.toNat?.any (fun n => decide (n < 1900 ∨ 2100 < n))
      | _ => false
    if otherYear then .error s!"Date year out of supported range (1900..2100): '{s}'"
    else .error s!"Invalid ISO date (expected YYYY-MM-DD): '{s}'"
  | some d =>
    if first.toISO ≤ s ∧ s ≤ lastDate.toISO then .ok d
    else .error s!"{field} must use YYYY-MM-DD and be from {first.toISO} to {lastDate.toISO}."

private def readDate? (f : Fields) (field : String) : Except String (Option YMD) :=
  match f.value? field with
  | none => .ok none
  | some s => some <$> readDate field s

private def readBool (f : Fields) (field : String) : Except String Bool :=
  match f.value? field with
  | none => .ok false
  | some "true" => .ok true
  | some "false" => .ok false
  | some _ => .error s!"Field '{field}' must be a boolean."

/-- A whole number as it is written out: no leading zeros, `-0` or separators. -/
private def readInt? (s : String) : Option Int := s.toInt?.filter (fun n => toString n == s)

private def readCents? (f : Fields) (field : String) : Except String (Option Nat) :=
  match f.value? field with
  | none => .ok none
  | some s =>
    match readInt? s with
    | none => .error s!"Field '{field}' must be an integer (no booleans or floats)."
    | some n =>
      if 0 ≤ n ∧ n ≤ (maxCents : Int) then .ok (some n.toNat)
      else .error s!"Field '{field}' out of range (0..{maxCents})."

private def readDates (f : Fields) (field : String) : Except String (List YMD) := do
  match f.value? field with
  | none => return []
  | some s =>
    let wrong := s!"{field} must be a list of 1 to {maxAcknowledgments} dates."
    require (s.startsWith "[" && s.endsWith "]" && s != "[]") wrong
    let items := (((s.drop 1).dropEnd 1).toString).splitOn ","
    require (decide (items.length ≤ maxAcknowledgments)) wrong
    let days ← items.mapM (fun item => readDate field item)
    require (increasing days) s!"{field} must be in order, earliest first, without repeats."
    return days

private def holidayArgs (holidays years : String) : Except String Calendar := do
  let days ← if holidays == "-" then pure [] else (holidays.splitOn ",").mapM (fun s => readDate "holidays" s)
  let covered ← if years == "-" then pure [] else (years.splitOn ",").mapM (fun s =>
    match readInt? s with
    | some (.ofNat n) => Except.ok n
    | _ => .error "covered years must be integers.")
  return pinnedCalendar days covered

private def evalLimitationCli : List String → Except String String
  | holidays :: years :: args => do
    let cal ← holidayArgs holidays years
    let f := readFields args
    checkMode "limitation" allLimitationFields ["claim_type", "accrual_date"] f
    let kind ← readEnum "claim_type" ClaimKind.all ClaimKind.toSlug ((f.value? "claim_type").getD "")
    checkFields kind.toSlug (commonLimitationFields ++ kind.fields) kind.required f
    let accrual ← readDate "accrual_date" ((f.value? "accrual_date").getD "")
    let knowledge? ← readDate? f "knowledge_date"
    let negligentAct? ← readDate? f "negligent_act_date"
    let death? ← readDate? f "death_date"
    let claimantKnowledge? ← readDate? f "claimant_knowledge_date"
    let discovery? ← readDate? f "discovery_date"
    let disabilityFrom? ← readDate? f "disability_from"
    let disabilityUntil? ← readDate? f "disability_until"
    let injuredDisabilityFrom? ← readDate? f "injured_disability_from"
    let injuredDisabilityUntil? ← readDate? f "injured_disability_until"
    let assessment? ← readDate? f "assessment_date"
    let inp : LimitationInput := {
      kind := kind
      accrual := accrual
      days := {
        knowledge? := knowledge?
        negligentAct? := negligentAct?
        death? := death?
        claimantKnowledge? := claimantKnowledge?
        discovery? := discovery?
        disabilityFrom? := disabilityFrom?
        disabilityUntil? := disabilityUntil?
        injuredDisabilityFrom? := injuredDisabilityFrom?
        injuredDisabilityUntil? := injuredDisabilityUntil? }
      assessment? := assessment? }
    checkFirstDates inp
    let inp := { inp with acknowledgments := ← readDates f "acknowledgment_dates" }
    checkLimitation inp
    let inp := { inp with atStartOfDay := ← readBool f startField }
    let r ← evalLimitation cal inp
    return limitationJson r (limitationTheorems inp)
  | _ => .error "Usage: hk-rules cap347-limitation <holidays_csv|-> <covered_years_csv|-> <field=value>..."

private def evalForumCli (args : List String) : Except String String := do
  let f := readFields args
  checkMode "forum" allForumFields ["proceeding_type", "filing_date"] f
  let kind ← readEnum "proceeding_type" Proceeding.all Proceeding.toSlug ((f.value? "proceeding_type").getD "")
  checkFields kind.toSlug (commonForumFields ++ kind.fields) kind.required f
  let inp : ForumInput := {
    kind := kind
    filed := ← readDate "filing_date" ((f.value? "filing_date").getD "") limits2003.inForceFrom
    claim? := ← readCents? f "claim_cents"
    deductions? := ← readCents? f "admitted_deductions_cents"
    nonLand? := ← readCents? f "non_land_cents"
    rent? := ← readCents? f "annual_rent_cents"
    rateable? := ← readCents? f "rateable_value_cents"
    annual? := ← readCents? f "annual_value_cents"
    title := ← readBool f "land_title_in_question"
    otherRelief := ← readBool f "other_relief"
    excluded := ← readBool f "small_claims_excluded" }
  checkForumValues inp
  let land? ← match f.value? "land_involved" with
    | none => pure none
    | some s => some <$> readEnum "land_involved" LandInvolved.all LandInvolved.toSlug s
  let r ← evalForum { inp with land? := land? }
  return forumJson r (forumTheorems kind)

private def runCli (res : Except String String) : IO UInt32 := do
  match res with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

private def runLimitationCli (args : List String) : IO UInt32 := runCli (evalLimitationCli args)
private def runForumCli (args : List String) : IO UInt32 := runCli (evalForumCli args)

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [
  ("cap347-limitation", runLimitationCli),
  ("cap336-forum", runForumCli)
]

end HKRules.Rules.Cap347.LimitationForum
