/-
  HKRules.Rules.Cap4A.PleadingDeadlines
  Clean-room Lean 4.36.0 formalization of `hk_pleading_deadline_eval` in `hk_rules_mcp/rules/cap4a_pleading_deadlines.py`
  (issue #443, pleadings): acknowledging service (O. 12 r. 5), the statement of claim, defence and reply (O. 18 rr. 1 to 3), and
  the close of pleadings (O. 18 r. 20), in the High Court and the District Court.

  A date on which the law is not settled is a pair: the earlier, safe day and the later one. If they differ in a date that the
  receipt gives, the receipt is Tier 1. The proofs show what the tool does with its input. They do not show that a court would
  read the rules in the same way.

  The days on which the court offices are open come from `HKRules.Rules.Cap347.LimitationForum`.
  Zero Mathlib, zero floating-point types, zero axioms.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap347.LimitationForum
import HKRules.Rules.Cap41.IaLevyCobp

namespace HKRules.Rules.Cap4A.PleadingDeadlines

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum dayOfWeek)
open HKRules.Rules.Cap347.LimitationForum (Calendar pinnedCalendar ValidDate day_number_round_trip day_numbers_keep_the_order next_open_day_exact tierFor)
open HKRules.Rules.Cap41.IaLevyCobp (adding_days_gives_the_real_date_that_many_days_later)

/-! ## Constants (`facts/cap4a_pleading_deadlines.json`) -/

def writDeemedServedDays : Nat := 7
def acknowledgmentDays : Nat := 14
def statementOfClaimDays : Nat := 14
def defenceDays : Nat := 28
def replyDays : Nat := 28
def closeAfterReplyDays : Nat := 14
def closeAfterDefenceDays : Nat := 28
def summerVacationMonth : Nat := 8
def highCourtElectronicFrom : YMD := { year := 2025, month := 6, day := 30 }

/-! ## Input -/

inductive WritService where
  | direct | postOrLetterBox | electronic
  deriving Repr, DecidableEq

def WritService.all : List WritService := [.direct, .postOrLetterBox, .electronic]

def WritService.toSlug : WritService → String
  | .direct => "direct"
  | .postOrLetterBox => "post_or_letter_box"
  | .electronic => "electronic"

inductive PleadingService where
  | byHand | post | documentExchange | electronic
  deriving Repr, DecidableEq

def PleadingService.all : List PleadingService := [.byHand, .post, .documentExchange, .electronic]

def PleadingService.toSlug : PleadingService → String
  | .byHand => "by_hand"
  | .post => "post"
  | .documentExchange => "document_exchange"
  | .electronic => "electronic"

structure Writ where
  date : YMD
  service : WritService
  deriving Repr, DecidableEq

structure Pleading where
  date : YMD
  service : PleadingService
  /-- Served by hand after 4 p.m. (O. 65 r. 7). -/
  late : Bool := false
  deriving Repr, DecidableEq

/-- What the time for a defence runs from. `claim?` is the statement of claim, if it is not indorsed on the writ. -/
inductive DefenceFrom where
  | order (date : YMD)
  | writ (w : Writ) (claim? : Option Pleading)
  | dueDate (date : YMD) (claim? : Option Pleading)
  deriving Repr, DecidableEq

inductive Request where
  | acknowledgment (w : Writ) (indorsed : Bool)
  | statementOfClaim (intention : YMD)
  | defence (start : DefenceFrom)
  | reply (p : Pleading)
  | close (p : Pleading) (defenceOnly : Bool)
  deriving Repr, DecidableEq

structure Input where
  highCourt : Bool
  /-- The court has directed that time runs during the Summer Vacation. -/
  directed : Bool := false
  request : Request
  deriving Repr, DecidableEq

/-! ## Days -/

/-- A day number, and the one on the later view where the law is not settled. -/
structure Views where
  day : Nat
  later : Nat
  deriving Repr, DecidableEq

/-- A public holiday, which includes every Sunday but not Saturdays. -/
def isHoliday (cal : Calendar) (z : Nat) : Bool := dayOfWeek z == 0 || cal.holidays.contains z

def notHolidayWithin (cal : Calendar) : Nat → Nat → Nat
  | 0, z => z
  | fuel + 1, z => if isHoliday cal z then notHolidayWithin cal fuel (z + 1) else z

/-- The first day from `z` on that is not a public holiday. After the last holiday on file, a Sunday is over within a day. -/
def firstNotHoliday (cal : Calendar) (z : Nat) : Nat := notHolidayWithin cal (cal.holidays.foldr max 0 + 1 - z + 2) z

def augustFirst (year : Nat) : Nat := toDayNum { year := year, month := summerVacationMonth, day := 1 }

def inAugust (z : Nat) : Bool := (fromDayNum z).month == summerVacationMonth

/-- The last of `days` days that begin after `start`. If `leaveOut`, the 31 days of August in the year of `start` do not count. -/
def countDays (start days : Nat) (leaveOut : Bool) : Nat :=
  let first := augustFirst (fromDayNum start).year
  if !leaveOut || decide (start + days < first) || decide (first + 30 ≤ start) then start + days
  else first + 30 + (days - (first - 1 - start))

private def iso (z : Nat) : String := (fromDayNum z).toISO

/-! ## Service -/

/-- The day on which the writ counts as served (O. 10 r. 1(3), Cap. 638J and 638C r. 23). -/
def Writ.served (w : Writ) : Nat := toDayNum w.date + (if w.service == .direct then 0 else writDeemedServedDays)

def Writ.onSunday (w : Writ) : Bool := w.service != .electronic && dayOfWeek (toDayNum w.date) == 0

/-- The day from which time is counted after service (O. 65 rr. 5(2A) and 7). -/
def Pleading.counted (cal : Calendar) (p : Pleading) : Nat :=
  match p.service with
  | .byHand => cal.nextOpen (toDayNum p.date + (if p.late then 1 else 0))
  | .post => toDayNum p.date
  | _ => firstNotHoliday cal (toDayNum p.date + 1)

/-- The day on which the pleading was served. By hand, O. 65 r. 7 moves only the day from which time is counted. -/
def Pleading.acted (cal : Calendar) (p : Pleading) : Nat :=
  match p.service with
  | .byHand | .post => toDayNum p.date
  | _ => p.counted cal

private def noteSunday : String :=
  "A writ may not be served on a Sunday without the court's leave (O. 65 r. 10). Check whether that service counts."
private def noteSeventhDay : String :=
  "A writ served in this way counts as served on the 7th day after it was sent or put in the letter box, unless it is shown that the defendant received it on another day or not at all."
private def noteServedInAugust : String :=
  "That pleading was served in August. In the High Court this needs the court's leave or the consent of every party (O. 18 r. 5). Check whether that service counts."
private def noteWritInAugust : String :=
  "The writ counts as served in August with the statement of claim on it. In the High Court, serving a pleading in August needs the court's leave or the consent of every party (O. 18 r. 5). No decision was found on whether that applies to a claim indorsed on a writ."
private def noteGeneralWrit (highCourt : Bool) : String :=
  "It is not settled whether August counts in the 14 days for acknowledging service. Cap. 4 s. 31(1) leaves August out of civil periods of a month or less, except for acknowledging a writ with a statement of claim indorsed on it, and this writ has none. No decision was found, so the safe dates count August."
    ++ (if highCourt then "" else " Nor is it settled whether s. 31(1) covers the District Court.")
private def noteDistrictCourt : String :=
  "It is not settled whether August counts in the time for this pleading. The District Court rules do not leave it out, and two decisions counted it ([2026] HKDC 175 and [2024] HKDC 452), but neither mentions Cap. 4 s. 31(1), which leaves August out of civil periods of a month or less. No decision was found on whether s. 31(1) covers the District Court. The safe dates count August."
private def noteClose (highCourt : Bool) : String :=
  "It is not settled whether August counts for the close of pleadings. The close of pleadings is not itself a time for serving a pleading, but the time for the reply may leave August out. period_ends counts August."
    ++ (if highCourt then "" else " In the District Court, [2024] HKDC 452 counted it.")
private def noteCloseOnHoliday (z next : Nat) : String :=
  s!"{iso z} is a public holiday. Cap. 1 s. 71(1)(b) may carry the close of pleadings on from that day to {iso next}, but no decision was found on whether it applies. period_ends does not allow for it."
private def noteNextDay : String :=
  "A pleading served in this way counts as served on the next day that is not a public holiday, unless the contrary is shown."
private def noteExtended (laterOnly : Bool) (z next : Nat) : String :=
  (if laterOnly then "On the later view, the" else "The")
    ++ s!" time to acknowledge service ends on {iso z}, when the court offices are closed. It is not settled whether the time for the defence can then run from the next day they open, {iso next}. Only the later view does so."
private def noteSaturday (z : Nat) : String :=
  s!"The time for service ends on the public holiday {iso z}, and the next day that is not one is a Saturday. Cap. 1 s. 71(1)(b) carries the time to that Saturday, but [2026] HKCA 2405 took the next Monday in a similar case, citing that section without explaining why. serve_by is that Saturday."
private def noteFiling (z file : Nat) : String :=
  s!"The court offices are closed on {iso z}, so the time for filing runs on to {iso file} (O. 3 r. 4)."
private def noteServiceOnSaturday : String :=
  "Serving the other side is not an act at a court office, so a Saturday does not extend the time for service ([2021] HKCA 604)."
private def noteServeOnSaturday (z lastOpen : Nat) : String :=
  s!"{iso z} is a Saturday. The Court of Appeal has suggested that service by hand after 4 p.m. on the last day is late because of O. 65 r. 7 ([2026] HKCA 2405, para. 24), and that rule treats a Saturday in the same way. To be safe, serve by hand before 4 p.m. on {iso lastOpen}."
private def noteDirected : String :=
  "Serving a pleading in August needs the court's leave or the consent of every party (O. 18 r. 5). Check that the direction covers it."
private def noteVacation : String :=
  "August is the Summer Vacation, so it is left out (O. 3 r. 3). Pleadings may not be served in August without the court's leave or the consent of every party (O. 18 r. 5)."

/-! ## Periods -/

def Writ.doubtful (w : Writ) : Bool := w.onSunday

private def Writ.notes (w : Writ) : List String :=
  (if w.onSunday then [noteSunday] else []) ++ (if w.service == .direct then [] else [noteSeventhDay])

private def Pleading.notes (p : Pleading) : List String :=
  if p.service == .documentExchange || p.service == .electronic then [noteNextDay] else []

/-- A pleading served in August in the High Court (O. 18 r. 5). -/
def Input.pleadingInAugust (inp : Input) (cal : Calendar) (p : Pleading) : Bool := inp.highCourt && inAugust (p.acted cal)

/-- The 14 days for acknowledging service, which include the day of service. Cap. 4 s. 31(1) may leave August out if no claim is indorsed. -/
def Input.acknowledgmentPeriod (inp : Input) (w : Writ) (indorsed : Bool) : Views :=
  { day := countDays (w.served - 1) acknowledgmentDays false
    later := countDays (w.served - 1) acknowledgmentDays (!indorsed && !inp.directed) }

/-- A period for serving a pleading. Only the High Court rules leave August out (O. 3 r. 3). Cap. 4 s. 31(1) may do so in the District Court. -/
def Input.pleadingPeriod (inp : Input) (start : Views) (days : Nat) : Views :=
  { day := countDays start.day days (inp.highCourt && !inp.directed)
    later := countDays start.later days (!inp.directed) }

/-- The days at which the pleadings close, before any holiday is allowed for. -/
def Input.closeDays (inp : Input) (start days : Nat) : Views :=
  { day := countDays start days false, later := countDays start days (!inp.directed) }

/-- On the later view, a holiday carries the close of pleadings on to the next day that is not one (Cap. 1 s. 71(1)(b)). -/
def Input.closePeriod (inp : Input) (cal : Calendar) (start days : Nat) : Views :=
  let plain := inp.closeDays start days
  { day := plain.day, later := firstNotHoliday cal plain.later }

/-- August changes the period, on one view at least. -/
def Input.augustMatters (inp : Input) (start : Views) (days : Nat) : Bool :=
  inp.pleadingPeriod start days != { day := start.day + days, later := start.later + days }

/-- The last day to acknowledge service, for each way in which it was fixed, and the day from which the defence runs. -/
def Input.acknowledged? (inp : Input) : DefenceFrom → Option Views
  | .order _ => none
  | .writ w claim? => some (inp.acknowledgmentPeriod w claim?.isNone)
  | .dueDate d _ => some { day := toDayNum d, later := toDayNum d }

def DefenceFrom.claim? : DefenceFrom → Option Pleading
  | .order _ => none
  | .writ _ claim? | .dueDate _ claim? => claim?

/-- The 28 days run from the end of the time to acknowledge service, or from service of the statement of claim if that is later (O. 18 r. 2(1)). On the
later view, a closed court office also moves the end of the time to acknowledge service. -/
def Input.defenceStart (inp : Input) (cal : Calendar) (start : DefenceFrom) : Views :=
  match start with
  | .order d => { day := toDayNum d, later := toDayNum d }
  | other =>
    let ack := (inp.acknowledged? other).getD { day := 0, later := 0 }
    let claim := (other.claim?.map (Pleading.counted cal)).getD 0
    { day := max ack.day claim, later := max (cal.nextOpen ack.later) claim }

/-- Acknowledging service is an act at a court office (O. 3 r. 4). -/
def acknowledgeBy (cal : Calendar) (ack : Views) : Views := { day := cal.nextOpen ack.day, later := cal.nextOpen ack.later }

structure Core where
  writServed? : Option Nat := none
  pleadingServed? : Option Nat := none
  acknowledgeBy? : Option Views := none
  runsFrom : Nat
  period : Views
  notes : List String := []
  doubts : List String := []
  doubtful : Bool := false
  vacationLeftOut : Bool := false
  deriving Repr, DecidableEq

private def Input.districtDoubt (inp : Input) (start : Views) (days : Nat) : List String :=
  if !inp.highCourt && inp.augustMatters start days then [noteDistrictCourt] else []

private def Input.generalDoubt (inp : Input) (ack : Views) : List String :=
  if ack.day == ack.later then [] else [noteGeneralWrit inp.highCourt]

def Input.core (inp : Input) (cal : Calendar) : Core :=
  match inp.request with
  | .acknowledgment w indorsed =>
    let period := inp.acknowledgmentPeriod w indorsed
    { writServed? := some w.served, runsFrom := w.served, period := period, notes := w.notes, doubts := inp.generalDoubt period
      doubtful := w.doubtful }
  | .statementOfClaim d =>
    let start : Views := { day := toDayNum d, later := toDayNum d }
    { runsFrom := start.day, period := inp.pleadingPeriod start statementOfClaimDays
      doubts := inp.districtDoubt start statementOfClaimDays
      vacationLeftOut := inp.highCourt && inp.augustMatters start statementOfClaimDays }
  | .defence from_ =>
    let start := inp.defenceStart cal from_
    let writ? := match from_ with | .writ w _ => some w | _ => none
    let claim? := from_.claim?
    let ack? := inp.acknowledged? from_
    let writInAugust := inp.highCourt && claim?.isNone && writ?.any (fun w => inAugust w.served)
    let claimInAugust := claim?.any (inp.pleadingInAugust cal)
    { writServed? := writ?.map Writ.served
      pleadingServed? := claim?.map (Pleading.counted cal)
      acknowledgeBy? := ack?.map (acknowledgeBy cal)
      runsFrom := start.day
      period := inp.pleadingPeriod start defenceDays
      notes := (writ?.map Writ.notes).getD [] ++ (if writInAugust then [noteWritInAugust] else []) ++
        ((claim?.map Pleading.notes).getD []) ++ (if claimInAugust then [noteServedInAugust] else [])
      doubts := (match ack? with
        | none => []
        | some a => (if writ?.isSome then inp.generalDoubt a else []) ++
            (if cal.nextOpen a.later == a.later || decide (cal.nextOpen a.later ≤ (claim?.map (Pleading.counted cal)).getD 0) then []
              else [noteExtended (a.day != a.later) a.later (cal.nextOpen a.later)])) ++ inp.districtDoubt start defenceDays
      doubtful := writ?.any Writ.doubtful || writInAugust || claimInAugust
      vacationLeftOut := inp.highCourt && inp.augustMatters start defenceDays }
  | .reply p =>
    let start : Views := { day := p.counted cal, later := p.counted cal }
    { pleadingServed? := some start.day, runsFrom := start.day, period := inp.pleadingPeriod start replyDays
      notes := p.notes ++ (if inp.pleadingInAugust cal p then [noteServedInAugust] else [])
      doubts := inp.districtDoubt start replyDays
      doubtful := inp.pleadingInAugust cal p
      vacationLeftOut := inp.highCourt && inp.augustMatters start replyDays }
  | .close p defenceOnly =>
    let start := p.counted cal
    let days := if defenceOnly then closeAfterDefenceDays else closeAfterReplyDays
    let plain := inp.closeDays start days
    { pleadingServed? := some start, runsFrom := start, period := inp.closePeriod cal start days
      notes := p.notes ++ (if inp.pleadingInAugust cal p then [noteServedInAugust] else [])
      doubts := (if plain.day == plain.later then [] else [noteClose inp.highCourt]) ++
        ((if plain.day == plain.later then [plain.day] else [plain.day, plain.later]).filter (isHoliday cal)).map
          (fun z => noteCloseOnHoliday z (firstNotHoliday cal z))
      doubtful := inp.pleadingInAugust cal p }

/-! ## The receipt -/

def Request.closes : Request → Bool
  | .close _ _ => true
  | _ => false

def Request.hasService : Request → Bool
  | .acknowledgment _ _ | .close _ _ => false
  | _ => true

/-- Filing is an act at a court office, so the time runs on to the next day it is open (O. 3 r. 4). -/
def fileBy (cal : Calendar) (period : Views) : Views := { day := cal.nextOpen period.day, later := cal.nextOpen period.later }

/-- A holiday carries service on to the next day that is not one (Cap. 1 s. 71(1)(b)). On the later view that day cannot be a Saturday. -/
def serveBy (cal : Calendar) (period : Views) : Views :=
  { day := firstNotHoliday cal period.day
    later := if isHoliday cal period.later then cal.nextOpen period.later else period.later }

structure Result where
  input : Input
  core : Core
  file? : Option Views
  serve? : Option Views
  deriving Repr, DecidableEq

/-- The dates that the receipt gives on both views. -/
def Result.outcomes (r : Result) : List Views :=
  (if r.input.request.closes then [r.core.period] else r.file?.toList ++ r.serve?.toList) ++ r.core.acknowledgeBy?.toList

def Result.unsettled (r : Result) : Bool := r.outcomes.any (fun v => v.day != v.later)

/-- Service ends on a Saturday, so service by hand on that day may be late (O. 65 r. 7). -/
def Result.servesOnSaturday (r : Result) : Bool := r.serve?.any (fun s => dayOfWeek s.day == 6)

def Result.unsure (r : Result) : Bool := r.unsettled || r.core.doubtful || r.servesOnSaturday

def Result.days (r : Result) : List Nat :=
  r.core.runsFrom :: ((r.core.period :: (r.file?.toList ++ r.serve?.toList ++ r.core.acknowledgeBy?.toList)).flatMap (fun v => [v.day, v.later]))

def resultOf (cal : Calendar) (inp : Input) : Result :=
  let core := inp.core cal
  { input := inp
    core := core
    file? := if inp.request.closes then none else some (fileBy cal core.period)
    serve? := if inp.request.hasService then some (serveBy cal core.period) else none }

private def missingYears (cal : Calendar) (days : List Nat) : List Nat :=
  ((days.map (fun z => (fromDayNum z).year)).filter (fun y => !cal.coveredYears.contains y)).eraseDups.mergeSort (fun a b => decide (a ≤ b))

def evalDeadline (cal : Calendar) (inp : Input) : Except String Result :=
  let r := resultOf cal inp
  if cal.onFile r.days then .ok r
  else .error s!"The public holidays for {String.intercalate ", " ((missingYears cal r.days).map toString)} are not on file, so the days cannot be counted."

private def Result.notes (cal : Calendar) (r : Result) : List String :=
  let p := r.core.period
  let saturday := match r.serve? with
    | none => []
    | some s => if firstNotHoliday cal p.later == s.later then [] else [noteSaturday p.later]
  let filing := match r.file? with
    | none => []
    | some f => if f.day == p.day then [] else
        noteFiling p.day f.day :: (if r.serve?.any (fun s => s.day != f.day) then [noteServiceOnSaturday] else [])
  let onSaturday := match r.serve? with
    | none => []
    | some s => if dayOfWeek s.day == 6 then [noteServeOnSaturday s.day (cal.lastOpen s.day)] else []
  let directed := r.input.highCourt && r.input.directed && r.serve?.any (fun s => inAugust s.day)
  r.core.notes ++ (if r.unsettled then r.core.doubts ++ saturday else []) ++ filing ++ onSaturday ++
    (if directed then [noteDirected] else []) ++ (if r.core.vacationLeftOut then [noteVacation] else [])

private def warningDays : String :=
  "A gale or black rainstorm warning on the last day carries the time on to the next day without one. Such warnings are not known in advance, so act earlier if you can."
private def moreTime : String :=
  "The time can be extended by written consent (O. 3 r. 5(3)) or by the court, even after it has run out (O. 3 r. 5(2))."

def Request.toSlug : Request → String
  | .acknowledgment _ _ => "acknowledgment"
  | .statementOfClaim _ => "statement_of_claim"
  | .defence _ => "defence"
  | .reply _ => "reply"
  | .close _ _ => "close_of_pleadings"

private def howToServe : String :=
  "serve_by is the last day on which service can count as made. Serve by hand before 4 p.m. ([2026] HKCA 2405, para. 24). A document sent electronically or left at a document exchange counts as served on the next day that is not a public holiday, and one sent by post on the day it would normally arrive, so send it earlier."
private def electronicFiling : String :=
  "A document filed electronically while the registry is closed counts as received when it next opens (Cap. 638J and 638C r. 9(3))."
private def twoDates : String :=
  "If there are two dates, act by the earlier one, but do not treat the other side as late before the later one has passed."
private def legalAid : String :=
  "Time does not run while the case is stayed after notice of a legal aid application is filed (Cap. 91 s. 15(4)), usually for 42 days. The dates do not allow for that."

private def Request.sections : Request → List String
  | .acknowledgment _ _ => ["O. 10 r. 1", "O. 12 r. 5", "O. 3 r. 4", "Cap. 4 s. 31(1)"]
  | .statementOfClaim _ => ["O. 18 rr. 1 and 5A", "O. 3 rr. 2 and 4", "Cap. 1 s. 71(1)(b)"]
  | .defence _ => ["O. 12 rr. 5 and 6", "O. 18 rr. 2 and 5A", "O. 3 rr. 2 and 4", "Cap. 1 s. 71(1)(b)"]
  | .reply _ => ["O. 18 rr. 3 and 5A", "O. 65 rr. 5 and 7", "O. 3 rr. 2 and 4", "Cap. 1 s. 71(1)(b)"]
  | .close _ _ => ["O. 18 r. 20", "O. 65 rr. 5 and 7", "O. 3 r. 2", "Cap. 1 s. 71(1)(b)"]

private def Request.scope : Request → String
  | .acknowledgment _ _ =>
    s!"The day of service is the first of the 14 days. Service is acknowledged on the day the registry receives the form (O. 12 r. 1(5)). It can still be acknowledged late until judgment is entered (O. 12 r. 6). A writ served outside Hong Kong has the time fixed by the order. {electronicFiling} {warningDays} {twoDates} {legalAid}"
  | .statementOfClaim _ =>
    s!"The time runs from the defendant's notice of intention to defend. The statement of claim can also be served with the writ or at any time before that. {howToServe} {electronicFiling} {warningDays} {twoDates} {legalAid} {moreTime}"
  | .defence _ =>
    s!"The time runs from the last day for acknowledging service, not from the day the defendant did so, and a late acknowledgment gives no more time (O. 12 r. 6(2)). If a summons for summary judgment or a challenge to the jurisdiction is pending, the time is suspended (O. 18 r. 2(2) and (3)). {howToServe} {electronicFiling} {warningDays} {twoDates} {legalAid} {moreTime}"
  | .reply _ =>
    s!"A reply is needed only if O. 18 r. 8 requires one, but a counterclaim needs a defence. If both are served, they go in one document (O. 18 r. 3(3)). {howToServe} {electronicFiling} {warningDays} {twoDates} {legalAid} {moreTime}"
  | .close _ _ =>
    s!"Pleadings close at the end of period_ends. Until then a party may amend a pleading once without leave (O. 20 r. 3). A request for particulars does not delay the close (O. 18 r. 20(2)). If there are two dates, use the earlier one for your own steps, such as amending a pleading, the list of documents (O. 24 r. 2) and the questionnaire (O. 25 r. 1). Do not treat the other side as late before the time has run out from the later one. {legalAid}"

private def dayOrNull (z? : Option Nat) : String := match z? with | some z => jStr (iso z) | none => "null"
private def laterOrNull (v? : Option Views) : String := dayOrNull (v?.bind (fun v => if v.later == v.day then none else some v.later))

def resultJson (cal : Calendar) (r : Result) (theorems : List String) : String :=
  let request := r.input.request
  let chapter := if r.input.highCourt then "Cap. 4A " else "Cap. 336H "
  jObj [
    ("ok", jBool true),
    ("step", jStr request.toSlug),
    ("court", jStr (if r.input.highCourt then "high_court" else "district_court")),
    ("writ_served_on", dayOrNull r.core.writServed?),
    ("pleading_served_on", dayOrNull r.core.pleadingServed?),
    ("acknowledge_by", dayOrNull (r.core.acknowledgeBy?.map Views.day)),
    ("acknowledge_by_on_later_view", laterOrNull r.core.acknowledgeBy?),
    ("runs_from", jStr (iso r.core.runsFrom)),
    ("period_ends", jStr (iso r.core.period.day)),
    ("period_ends_on_later_view", if request.closes then laterOrNull (some r.core.period) else "null"),
    ("file_by", dayOrNull (r.file?.map Views.day)),
    ("file_by_on_later_view", laterOrNull r.file?),
    ("serve_by", dayOrNull (r.serve?.map Views.day)),
    ("serve_by_on_later_view", laterOrNull r.serve?),
    ("sections", jArr (request.sections.map (fun s => jStr (if s.startsWith "Cap." then s else chapter ++ s)))),
    ("scope_note", jStr request.scope),
    ("notes", jArr ((r.notes cal).map jStr)),
    ("verification_tier", jStr (tierFor r.unsure).toSlug),
    ("lean_theorems", jArr ((if r.unsure then [] else theorems).map jStr))
  ]

/-! ## Proofs: counting days -/

/-- Of the days after `start`, up to and including `last`, those that count: all of them, or all except the 31 days from `first`. -/
def counted (leaveOut : Bool) (first start last : Nat) : List Nat :=
  ((List.range (last - start)).map (fun k => start + 1 + k)).filter (fun z => !(leaveOut && decide (first ≤ z) && decide (z ≤ first + 30)))

private theorem counted_all (first start n : Nat) : (counted false first start (start + n)).length = n := by
  unfold counted
  rw [List.filter_eq_self.mpr (by simp)]
  simp

private theorem counted_step (first start n : Nat) :
    (counted true first start (start + (n + 1))).length =
      (counted true first start (start + n)).length + (if first ≤ start + 1 + n ∧ start + 1 + n ≤ first + 30 then 0 else 1) := by
  have h1 : start + (n + 1) - start = n + 1 := by omega
  have h2 : start + n - start = n := by omega
  unfold counted
  rw [h1, h2, List.range_succ, List.map_append, List.filter_append, List.length_append]
  congr 1
  by_cases h : first ≤ start + 1 + n ∧ start + 1 + n ≤ first + 30
  · simp [h.1, h.2]
  · simp only [h, ↓reduceIte, List.map_cons, List.map_nil]
    rw [List.filter_cons_of_pos]
    · rfl
    · simp only [Bool.true_and, Bool.not_eq_true', Bool.and_eq_false_iff, decide_eq_false_iff_not]
      omega

private theorem counted_exact (first start n : Nat) :
    (counted true first start (start + n)).length + (min (start + n) (first + 30) - max start (first - 1)) = n ∨ first = 0 := by
  by_cases hf : first = 0
  · exact Or.inr hf
  · refine Or.inl ?_
    induction n with
    | zero => simp [counted]; omega
    | succ n ih => rw [counted_step]; split <;> omega

private theorem augustFirst_pos (year : Nat) : 0 < augustFirst year := by
  unfold augustFirst toDayNum summerVacationMonth
  simp only [show ¬ (8 ≤ 2) by omega, show 8 > 2 by omega, ↓reduceIte]
  omega

/-- The period holds exactly the days that the rules give: `days` of them count, and the last day is one of these. -/
theorem a_period_has_exactly_its_days (start days : Nat) (leaveOut : Bool) (hd : 0 < days) :
    (counted leaveOut (augustFirst (fromDayNum start).year) start (countDays start days leaveOut)).length = days ∧
      countDays start days leaveOut ∈ counted leaveOut (augustFirst (fromDayNum start).year) start (countDays start days leaveOut) := by
  have hf := augustFirst_pos (fromDayNum start).year
  generalize hg : augustFirst (fromDayNum start).year = first at *
  have hmem : ∀ last, start < last → (leaveOut = true → ¬ (first ≤ last ∧ last ≤ first + 30)) →
      last ∈ counted leaveOut first start last := by
    intro last h1 h2
    unfold counted
    rw [List.mem_filter, List.mem_map]
    refine ⟨⟨last - start - 1, by rw [List.mem_range]; omega, by omega⟩, ?_⟩
    cases leaveOut with
    | false => rfl
    | true =>
      have := h2 rfl
      simp only [Bool.true_and, Bool.not_eq_true', Bool.and_eq_false_iff, decide_eq_false_iff_not]
      omega
  cases leaveOut with
  | false =>
    have hr : countDays start days false = start + days := by simp [countDays]
    rw [hr]
    exact ⟨counted_all first start days, hmem _ (by omega) (by simp)⟩
  | true =>
    unfold countDays
    simp only [hg, Bool.not_true, Bool.false_or]
    split
    · rename_i h
      simp only [Bool.or_eq_true, decide_eq_true_eq] at h
      have := counted_exact first start days
      exact ⟨by omega, hmem _ (by omega) (by omega)⟩
    · rename_i h
      simp only [Bool.or_eq_true, decide_eq_true_eq] at h
      have hs : first + 30 + (days - (first - 1 - start)) = start + (first + 30 + (days - (first - 1 - start)) - start) := by omega
      have := counted_exact first start (first + 30 + (days - (first - 1 - start)) - start)
      rw [hs]
      exact ⟨by omega, hmem _ (by omega) (by omega)⟩

/-- Every day number is the number of a date whose month and day exist. -/
private theorem date_of_day_number (z : Nat) :
    toDayNum (fromDayNum z) = z ∧ 1 ≤ (fromDayNum z).month ∧ (fromDayNum z).month ≤ 12 ∧ 1 ≤ (fromDayNum z).day ∧
      (fromDayNum z).day ≤ daysInMonth (fromDayNum z).year (fromDayNum z).month := by
  obtain ⟨⟨h1, h2, h3, h4⟩, h5⟩ := adding_days_gives_the_real_date_that_many_days_later { year := 0, month := 3, day := 1 } z
  have h0 : toDayNum { year := 0, month := 3, day := 1 } = 0 := by decide
  unfold HKRules.Rules.Cap117.StampingRollover.addDays at h1 h2 h3 h4 h5
  rw [h0, Nat.zero_add] at h1 h2 h3 h4 h5
  exact ⟨h5, h1, h2, h3, h4⟩

private theorem in_august (year day : Nat) (h : 1 ≤ day) :
    toDayNum { year := year, month := summerVacationMonth, day := day } = augustFirst year + (day - 1) := by
  unfold augustFirst toDayNum summerVacationMonth
  simp only [show ¬ (8 ≤ 2) by omega, show 8 > 2 by omega, ↓reduceIte]
  omega

/-- The days that are left out are the days of August in that year, and no others. -/
theorem left_out_days_are_august (z year : Nat) (hy : 1 ≤ year) :
    (augustFirst year ≤ z ∧ z ≤ augustFirst year + 30) ↔ ((fromDayNum z).year = year ∧ (fromDayNum z).month = summerVacationMonth) := by
  constructor
  · intro ⟨h1, h2⟩
    have hv : ValidDate { year := year, month := summerVacationMonth, day := z - augustFirst year + 1 } := by
      refine ⟨hy, by simp [summerVacationMonth], by simp [summerVacationMonth], by simp, ?_⟩
      simp only [daysInMonth, summerVacationMonth]
      omega
    have hr := day_number_round_trip _ hv
    rw [in_august year _ (by omega), show augustFirst year + (z - augustFirst year + 1 - 1) = z by omega] at hr
    rw [hr]
    exact ⟨rfl, rfl⟩
  · intro ⟨h1, h2⟩
    obtain ⟨h3, _, _, h4, h5⟩ := date_of_day_number z
    rw [h2] at h5
    have h31 : (fromDayNum z).day ≤ 31 := by simpa [daysInMonth, summerVacationMonth] using h5
    have hshape : fromDayNum z = { year := year, month := summerVacationMonth, day := (fromDayNum z).day } := by
      rw [← h1, ← h2]
    have := in_august year (fromDayNum z).day h4
    rw [← hshape, h3] at this
    omega

private theorem countDays_ge_later (start₁ start₂ days : Nat) (h : start₁ ≤ start₂) : start₁ + days ≤ countDays start₂ days true := by
  unfold countDays
  simp only [Bool.not_true, Bool.false_or]
  split
  · omega
  · rename_i hc
    simp only [Bool.or_eq_true, decide_eq_true_eq] at hc
    omega

private theorem countDays_ge (start days : Nat) (leaveOut : Bool) : start + days ≤ countDays start days leaveOut := by
  cases leaveOut with
  | false => simp [countDays]
  | true => exact countDays_ge_later start start days (Nat.le_refl _)

private theorem january_is_not_in_year_0 (z : Nat) (h : (fromDayNum z).month ≤ 2) : 1 ≤ (fromDayNum z).year := by
  unfold fromDayNum at h ⊢
  dsimp only at h ⊢
  rw [ite_eq_left h]
  omega

/-- A later start never ends a period earlier, even if it is in another year. -/
private theorem countDays_mono (start₁ start₂ days : Nat) (h : start₁ ≤ start₂) (hy : 1 ≤ (fromDayNum start₁).year) :
    countDays start₁ days true ≤ countDays start₂ days true := by
  obtain ⟨ha, ha1, ha2, ha3, ha4⟩ := date_of_day_number start₁
  obtain ⟨hb, hb1, hb2, hb3, hb4⟩ := date_of_day_number start₂
  by_cases hlt : (fromDayNum start₁).year < (fromDayNum start₂).year
  · have hend : ValidDate { year := (fromDayNum start₁).year, month := 12, day := 31 } := ⟨hy, by simp, by simp, by simp, by simp [daysInMonth]⟩
    have hdec : toDayNum { year := (fromDayNum start₁).year, month := 12, day := 31 } = augustFirst (fromDayNum start₁).year + 152 := by
      unfold augustFirst toDayNum summerVacationMonth
      simp only [show ¬ (8 ≤ 2) by omega, show 8 > 2 by omega, show ¬ (12 ≤ 2) by omega, show 12 > 2 by omega, ↓reduceIte]
      omega
    have hord := (day_numbers_keep_the_order _ (fromDayNum start₂) hend ⟨by omega, hb1, hb2, hb3, hb4⟩).2.mpr (by
      unfold YMD.toKey
      dsimp only
      omega)
    rw [hdec, hb] at hord
    have := countDays_ge start₂ days true
    have hmax : countDays start₁ days true ≤ max (start₁ + days) (augustFirst (fromDayNum start₁).year + 30 + days) := by
      unfold countDays
      simp only [Bool.not_true, Bool.false_or]
      split <;> omega
    omega
  · have hle : (fromDayNum start₂).year ≤ (fromDayNum start₁).year := by omega
    have heq : (fromDayNum start₁).year = (fromDayNum start₂).year := by
      by_cases h0 : (fromDayNum start₂).year < (fromDayNum start₁).year
      · by_cases h1 : 1 ≤ (fromDayNum start₂).year
        · have := (day_numbers_keep_the_order (fromDayNum start₂) (fromDayNum start₁) ⟨h1, hb1, hb2, hb3, hb4⟩ ⟨hy, ha1, ha2, ha3, ha4⟩).1.mpr (by
            have hd : (fromDayNum start₂).day ≤ 31 := by
              have : daysInMonth (fromDayNum start₂).year (fromDayNum start₂).month ≤ 31 := by
                unfold daysInMonth; repeat (first | omega | split)
              omega
            unfold YMD.toKey
            omega)
          rw [ha, hb] at this
          omega
        · -- Year 0 ends before year 1 begins.
          exfalso
          have hz2 : start₂ ≤ 305 := by
            have h20 : (fromDayNum start₂).year = 0 := by omega
            rw [← hb]
            have hd : (fromDayNum start₂).day ≤ 31 := by
              have : daysInMonth (fromDayNum start₂).year (fromDayNum start₂).month ≤ 31 := by
                unfold daysInMonth; repeat (first | omega | split)
              omega
            have hjan := january_is_not_in_year_0 start₂
            have hm : ¬ (fromDayNum start₂).month ≤ 2 := fun h => by have := hjan h; omega
            unfold toDayNum
            dsimp only
            rw [h20, ite_eq_right hm, ite_eq_left (show (fromDayNum start₂).month > 2 by omega)]
            omega
          have hz1 : 306 ≤ start₁ := by
            rw [← ha]
            unfold toDayNum
            dsimp only
            split <;> split <;> omega
          omega
      · omega
    unfold countDays
    rw [heq]
    simp only [Bool.not_true, Bool.false_or]
    split <;> split <;> rename_i h1 h2 <;> simp only [Bool.or_eq_true, decide_eq_true_eq] at h1 h2 <;> omega

/-! ## Proofs: closed offices and holidays -/

private theorem le_foldr_max (l : List Nat) (x : Nat) (h : x ∈ l) : x ≤ l.foldr max 0 := by
  induction l with
  | nil => cases h
  | cons a t ih =>
    simp only [List.foldr_cons]
    rcases List.mem_cons.mp h with rfl | h
    · omega
    · have := ih h; omega

private theorem after_the_last_holiday (cal : Calendar) (z : Nat) (hz : cal.holidays.foldr max 0 < z) :
    isHoliday cal z = (dayOfWeek z == 0) := by
  have : cal.holidays.contains z = false := by
    cases hc : cal.holidays.contains z with
    | false => rfl
    | true => have := le_foldr_max _ _ (List.contains_iff_mem.mp hc); omega
  unfold isHoliday
  rw [this, Bool.or_false]

private theorem notHolidayWithin_spec (cal : Calendar) : ∀ fuel z, cal.holidays.foldr max 0 + 1 - z + 1 ≤ fuel →
    z ≤ notHolidayWithin cal fuel z ∧ isHoliday cal (notHolidayWithin cal fuel z) = false ∧
      ∀ d, z ≤ d → d < notHolidayWithin cal fuel z → isHoliday cal d = true := by
  intro fuel
  induction fuel with
  | zero => intro z h; omega
  | succ n ih =>
    intro z h
    unfold notHolidayWithin
    cases hc : isHoliday cal z with
    | false => simp only [Bool.false_eq_true, ↓reduceIte]; exact ⟨Nat.le_refl _, hc, fun d h1 h2 => by omega⟩
    | true =>
      simp only [↓reduceIte]
      by_cases hz : cal.holidays.foldr max 0 < z
      · -- Only a Sunday is left, so the next day is not a holiday.
        have hsun := after_the_last_holiday cal z hz
        rw [hc] at hsun
        have hnext : isHoliday cal (z + 1) = false := by
          rw [after_the_last_holiday cal (z + 1) (by omega)]
          simp only [dayOfWeek, Bool.true_eq, beq_iff_eq, beq_eq_false_iff_ne] at hsun ⊢
          omega
        have hstop : notHolidayWithin cal n (z + 1) = z + 1 := by
          cases n with
          | zero => rfl
          | succ m => unfold notHolidayWithin; simp [hnext]
        rw [hstop]
        exact ⟨by omega, hnext, fun d h1 h2 => by rw [show d = z by omega]; exact hc⟩
      · obtain ⟨h1, h2, h3⟩ := ih (z + 1) (by omega)
        refine ⟨by omega, h2, fun d hd1 hd2 => ?_⟩
        by_cases he : d = z
        · rw [he]; exact hc
        · exact h3 d (by omega) hd2

private theorem firstNotHoliday_exact (cal : Calendar) (z : Nat) :
    z ≤ firstNotHoliday cal z ∧ isHoliday cal (firstNotHoliday cal z) = false ∧
      ∀ d, z ≤ d → d < firstNotHoliday cal z → isHoliday cal d = true :=
  notHolidayWithin_spec cal _ z (by omega)

private theorem open_days_are_not_holidays (cal : Calendar) (z : Nat) (h : cal.closed z = false) : isHoliday cal z = false := by
  unfold Calendar.closed at h
  unfold isHoliday
  simp only [Bool.or_eq_false_iff] at h ⊢
  exact ⟨h.1.2, h.2⟩

private theorem firstNotHoliday_le (cal : Calendar) (z d : Nat) (h1 : z ≤ d) (h2 : isHoliday cal d = false) : firstNotHoliday cal z ≤ d := by
  by_cases h : d < firstNotHoliday cal z
  · have := (firstNotHoliday_exact cal z).2.2 d h1 h
    rw [h2] at this
    cases this
  · omega

private theorem nextOpen_mono (cal : Calendar) (a b : Nat) (h : a ≤ b) : cal.nextOpen a ≤ cal.nextOpen b := by
  obtain ⟨_, _, h3⟩ := next_open_day_exact cal a
  obtain ⟨hb1, hb2, _⟩ := next_open_day_exact cal b
  by_cases hc : cal.nextOpen b < cal.nextOpen a
  · have := h3 (cal.nextOpen b) (by omega) hc
    rw [hb2] at this
    cases this
  · omega

/-! ## Proofs: the receipt -/

private theorem eval_ok (cal : Calendar) (inp : Input) (r : Result) (h : evalDeadline cal inp = .ok r) :
    r = resultOf cal inp ∧ cal.onFile r.days = true := by
  unfold evalDeadline at h
  dsimp only at h
  split at h
  · rename_i hf
    cases h
    exact ⟨rfl, hf⟩
  · cases h

/-- Every date in the receipt is in a year whose public holidays are on file. -/
theorem dates_are_on_file (cal : Calendar) (inp : Input) (r : Result) (h : evalDeadline cal inp = .ok r) :
    ∀ z ∈ r.days, (fromDayNum z).year ∈ cal.coveredYears := by
  have := (eval_ok cal inp r h).2
  unfold Calendar.onFile at this
  intro z hz
  exact List.contains_iff_mem.mp (List.all_eq_true.mp this z hz)

/-- A Tier 3 receipt gives one date for each deadline, including the one to acknowledge service, whatever view is taken. It has no doubt about
earlier service, and service does not end on a Saturday. -/
theorem tier_honesty (cal : Calendar) (inp : Input) (r : Result) (h : evalDeadline cal inp = .ok r) :
    tierFor r.unsure = .tier3Lean4Proved ↔ (∀ v ∈ r.outcomes, v.day = v.later) ∧ r.core.doubtful = false ∧ r.servesOnSaturday = false := by
  have _ := h
  have ht : tierFor r.unsure = .tier3Lean4Proved ↔ r.unsure = false := by
    unfold tierFor
    cases r.unsure <;> simp
  rw [ht]
  unfold Result.unsure Result.unsettled
  rw [Bool.or_eq_false_iff, Bool.or_eq_false_iff, List.any_eq_false]
  simp [and_assoc]

private theorem acknowledged_le (inp : Input) (start : DefenceFrom) (ack : Views) (h : inp.acknowledged? start = some ack) : ack.day ≤ ack.later := by
  cases start with
  | order d => cases h
  | writ w claim? =>
    cases h
    unfold Input.acknowledgmentPeriod
    dsimp only
    rw [show countDays (w.served - 1) acknowledgmentDays false = w.served - 1 + acknowledgmentDays by simp [countDays]]
    exact countDays_ge _ _ _
  | dueDate d claim? => cases h; exact Nat.le_refl _

private theorem defenceStart_le (inp : Input) (cal : Calendar) (start : DefenceFrom) :
    (inp.defenceStart cal start).day ≤ (inp.defenceStart cal start).later := by
  unfold Input.defenceStart
  split
  · exact Nat.le_refl _
  · rename_i h
    have hack : ((inp.acknowledged? start).getD { day := 0, later := 0 }).day ≤ ((inp.acknowledged? start).getD { day := 0, later := 0 }).later := by
      cases ha : inp.acknowledged? start with
      | none => exact Nat.le_refl _
      | some ack => exact acknowledged_le inp start ack ha
    have := (next_open_day_exact cal ((inp.acknowledged? start).getD { day := 0, later := 0 }).later).1
    dsimp only
    omega

private theorem pleadingPeriod_le (inp : Input) (start : Views) (days : Nat) (h : start.day ≤ start.later)
    (hy : 1 ≤ (fromDayNum start.day).year) : (inp.pleadingPeriod start days).day ≤ (inp.pleadingPeriod start days).later := by
  unfold Input.pleadingPeriod
  dsimp only
  have hplain : countDays start.day days false = start.day + days := by simp [countDays]
  cases inp.directed <;> cases inp.highCourt <;> simp only [Bool.not_false, Bool.not_true, Bool.and_true, Bool.and_false]
  · rw [hplain]; exact countDays_ge_later _ _ _ h
  · exact countDays_mono _ _ _ h hy
  all_goals simp only [countDays, Bool.not_false, Bool.true_or, ↓reduceIte]; omega

private theorem period_le (cal : Calendar) (inp : Input) (hy : 1 ≤ (fromDayNum (inp.core cal).runsFrom).year) :
    (inp.core cal).period.day ≤ (inp.core cal).period.later := by
  have hplain : ∀ start days, countDays start days false = start + days := by intro start days; simp [countDays]
  unfold Input.core at hy ⊢
  split at hy <;> simp only at hy ⊢
  · unfold Input.acknowledgmentPeriod; dsimp only; rw [hplain]; exact countDays_ge _ _ _
  · exact pleadingPeriod_le inp _ _ (Nat.le_refl _) hy
  · exact pleadingPeriod_le inp _ _ (defenceStart_le inp cal _) hy
  · exact pleadingPeriod_le inp _ _ (Nat.le_refl _) hy
  · unfold Input.closePeriod Input.closeDays
    dsimp only
    rw [hplain]
    exact Nat.le_trans (countDays_ge _ _ _) (firstNotHoliday_exact cal _).1

private theorem serveBy_le (cal : Calendar) (v : Views) (h : v.day ≤ v.later) : (serveBy cal v).day ≤ (serveBy cal v).later := by
  unfold serveBy
  dsimp only
  cases hc : isHoliday cal v.later with
  | false => simp only [Bool.false_eq_true, ↓reduceIte]; exact firstNotHoliday_le cal _ _ h hc
  | true =>
    simp only [↓reduceIte]
    obtain ⟨h1, h2, _⟩ := next_open_day_exact cal v.later
    exact firstNotHoliday_le cal _ _ (by omega) (open_days_are_not_holidays cal _ h2)

/-- The date given as safe is never later than the one on the other view. -/
theorem the_later_view_is_never_earlier (cal : Calendar) (inp : Input) (r : Result) (h : evalDeadline cal inp = .ok r)
    (hc : ∀ y ∈ cal.coveredYears, 1 ≤ y) : ∀ v ∈ r.outcomes, v.day ≤ v.later := by
  have hfile := dates_are_on_file cal inp r h
  obtain ⟨hr, _⟩ := eval_ok cal inp r h
  have hy : 1 ≤ (fromDayNum r.core.runsFrom).year := hc _ (hfile _ (by simp [Result.days]))
  subst hr
  have hp := period_le cal inp hy
  intro v hv
  unfold Result.outcomes at hv
  rcases List.mem_append.mp hv with hv | hv
  rotate_left
  · obtain ⟨from_, ack, ha, rfl⟩ : ∃ from_ ack, inp.acknowledged? from_ = some ack ∧ v = acknowledgeBy cal ack := by
      simp only [resultOf, Input.core] at hv
      split at hv <;> simp only [Option.toList_none, List.not_mem_nil, Option.mem_toList, Option.map_eq_some_iff] at hv
      obtain ⟨ack, h1, h2⟩ := hv
      exact ⟨_, ack, h1, h2.symm⟩
    exact nextOpen_mono cal _ _ (acknowledged_le inp from_ ack ha)
  split at hv
  · rw [List.mem_singleton.mp hv]; exact hp
  · rename_i hcl
    have hcl : inp.request.closes = false := by simpa [resultOf] using hcl
    simp only [resultOf, hcl, Bool.false_eq_true, ↓reduceIte, Option.toList_some, List.singleton_append, List.mem_cons] at hv
    rcases hv with rfl | hv
    · exact nextOpen_mono cal _ _ hp
    · split at hv
      · simp only [Option.toList_some, List.mem_singleton] at hv
        rw [hv]; exact serveBy_le cal _ hp
      · simp at hv

/-- Filing is in time up to the first day, from the end of the period on, when the court offices are open. Every day between is closed. -/
theorem filing_ends_on_the_first_open_day (cal : Calendar) (inp : Input) (r : Result) (v : Views) (h : evalDeadline cal inp = .ok r)
    (hv : r.file? = some v) :
    (r.core.period.day ≤ v.day ∧ cal.closed v.day = false ∧ ∀ d, r.core.period.day ≤ d → d < v.day → cal.closed d = true) ∧
      (r.core.period.later ≤ v.later ∧ cal.closed v.later = false ∧ ∀ d, r.core.period.later ≤ d → d < v.later → cal.closed d = true) := by
  obtain ⟨hr, _⟩ := eval_ok cal inp r h
  subst hr
  simp only [resultOf] at hv ⊢
  split at hv
  · cases hv
  · cases hv
    exact ⟨next_open_day_exact cal _, next_open_day_exact cal _⟩

/-- Service is in time up to the first day, from the end of the period on, that is not a public holiday. A Saturday does not extend it. -/
theorem service_ends_on_the_first_day_that_is_not_a_holiday (cal : Calendar) (inp : Input) (r : Result) (v : Views)
    (h : evalDeadline cal inp = .ok r) (hv : r.serve? = some v) :
    r.core.period.day ≤ v.day ∧ isHoliday cal v.day = false ∧
      (∀ d, r.core.period.day ≤ d → d < v.day → isHoliday cal d = true) ∧
      (isHoliday cal r.core.period.day = false → v.day = r.core.period.day) := by
  obtain ⟨hr, _⟩ := eval_ok cal inp r h
  subst hr
  simp only [resultOf] at hv ⊢
  split at hv
  · cases hv
    obtain ⟨h1, h2, h3⟩ := firstNotHoliday_exact cal (inp.core cal).period.day
    exact ⟨h1, h2, h3, fun hn => Nat.le_antisymm (firstNotHoliday_le cal _ _ (Nat.le_refl _) hn) h1⟩
  · cases hv

/-- The day of service is the first of the 14 days, so the last one is 13 days later. August can matter only if no claim is indorsed on the writ. -/
theorem the_day_of_service_counts (cal : Calendar) (inp : Input) (r : Result) (w : Writ) (indorsed : Bool)
    (h : evalDeadline cal inp = .ok r) (hq : inp.request = .acknowledgment w indorsed) (hw : 0 < w.served) :
    r.core.period.day = w.served + 13 ∧ (indorsed = true ∨ inp.directed = true → r.core.period.later = r.core.period.day) := by
  obtain ⟨hr, _⟩ := eval_ok cal inp r h
  subst hr
  simp only [resultOf, Input.core, hq, Input.acknowledgmentPeriod, acknowledgmentDays]
  refine ⟨by simp only [countDays, Bool.not_false, Bool.true_or, ↓reduceIte]; omega, ?_⟩
  rintro (rfl | hd)
  · simp
  · simp [hd]

/-- The time for the defence runs from the last day to acknowledge service, or from service of the statement of claim if that is later. When the
defendant in fact acknowledged service is not even an input. -/
theorem the_defence_runs_from_the_later_date (cal : Calendar) (inp : Input) (r : Result) (start : DefenceFrom) (ack : Views)
    (h : evalDeadline cal inp = .ok r) (hq : inp.request = .defence start) (ha : inp.acknowledged? start = some ack) :
    r.core.runsFrom = max ack.day ((start.claim?.map (Pleading.counted cal)).getD 0) ∧
      r.core.period.day = countDays r.core.runsFrom defenceDays (inp.highCourt && !inp.directed) := by
  obtain ⟨hr, _⟩ := eval_ok cal inp r h
  subst hr
  simp only [resultOf, Input.core, hq, Input.pleadingPeriod, and_true]
  cases start with
  | order d => cases ha
  | writ w claim? => simp only [Input.defenceStart, ha, Option.getD_some]
  | dueDate d claim? => simp only [Input.defenceStart, ha, Option.getD_some]

/-! ## Theorems cited in receipts -/

private def commonTheorems : List String := [
  "HKRules.Rules.Cap4A.PleadingDeadlines.tier_honesty",
  "HKRules.Rules.Cap4A.PleadingDeadlines.a_period_has_exactly_its_days",
  "HKRules.Rules.Cap4A.PleadingDeadlines.left_out_days_are_august",
  "HKRules.Rules.Cap4A.PleadingDeadlines.the_later_view_is_never_earlier",
  "HKRules.Rules.Cap4A.PleadingDeadlines.dates_are_on_file"
]

private def filingTheorems : List String := [
  "HKRules.Rules.Cap4A.PleadingDeadlines.filing_ends_on_the_first_open_day"
]

private def pleadingTheorems : List String := [
  "HKRules.Rules.Cap4A.PleadingDeadlines.filing_ends_on_the_first_open_day",
  "HKRules.Rules.Cap4A.PleadingDeadlines.service_ends_on_the_first_day_that_is_not_a_holiday"
]

def theoremsFor (request : Request) : List String :=
  commonTheorems ++ (match request with
    | .acknowledgment _ _ => filingTheorems ++ ["HKRules.Rules.Cap4A.PleadingDeadlines.the_day_of_service_counts"]
    | .statementOfClaim _ | .reply _ => pleadingTheorems
    | .defence _ => pleadingTheorems ++ ["HKRules.Rules.Cap4A.PleadingDeadlines.the_defence_runs_from_the_later_date"]
    | .close _ _ => [])

/-! ## Strict CLI parsing & command registration -/

/-- The arguments of one call: a field and its value, or `none` for a JSON `null`. -/
private abbrev Fields := List (String × Option String)

private def readFields (args : List String) : Fields :=
  args.map (fun a =>
    match a.splitOn "=" with
    | [key] => (key, none)
    | key :: rest => (key, some (String.intercalate "=" rest))
    | [] => (a, none))

private def Fields.value (f : Fields) (key : String) : String := ((f.lookup key).join).getD ""
private def Fields.has (f : Fields) (key : String) : Bool := (f.lookup key).isSome

private def require (ok : Bool) (message : String) : Except String Unit := if ok then .ok () else .error message

/-- None of `fields` is given. -/
private def without (message : String) (fields : List String) (f : Fields) : Except String Unit :=
  let wrong := fields.filter f.has
  require wrong.isEmpty s!"{message}: {String.intercalate ", " wrong}."

/-- All of `fields` are given. -/
private def needs (message : String) (fields : List String) (f : Fields) : Except String Unit :=
  let missing := fields.filter (fun key => !f.has key)
  require missing.isEmpty s!"{message}: {String.intercalate ", " missing}."

private def readEnum {α : Type} (f : Fields) (field : String) (items : List α) (slug : α → String) : Except String α :=
  match items.find? (fun x => slug x == f.value field) with
  | some x => .ok x
  | none => .error s!"Field '{field}' must be one of ({String.intercalate ", " (items.map (fun x => s!"'{slug x}'"))})."

private def readBool (f : Fields) (field : String) : Except String Bool :=
  match f.value field with
  | "true" => .ok true
  | "false" | "" => .ok false
  | _ => .error s!"Field '{field}' must be a boolean."

private def parseDate (s : String) : Except String YMD :=
  match parseISO s with
  | some d => .ok d
  | none =>
    -- A date that does not exist also ends here. The Python layer has its own message for that.
    let otherYear := match s.splitOn "-" with
      | [y, m, d] => [y, m, d].all (fun part => part.all Char.isDigit) && y.length == 4 && m.length == 2 && d.length == 2 &&
        y.toNat?.any (fun n => decide (n < 1900 ∨ 2100 < n))
      | _ => false
    if otherYear then .error s!"Date year out of supported range (1900..2100): '{s}'"
    else .error s!"Invalid ISO date (expected YYYY-MM-DD): '{s}'"

/-- A date in a year whose holidays are on file. `parseISO` ignores spaces, so the text must also be the date as it is written out. -/
private def readDate (cal : Calendar) (f : Fields) (field : String) : Except String YMD := do
  let s := f.value field
  let d ← parseDate s
  require (d.toISO == s && cal.coveredYears.contains d.year)
    s!"{field} must use YYYY-MM-DD and be in a year whose public holidays are on file ({String.intercalate ", " (cal.coveredYears.map toString)})."
  return d

private def checkElectronic (electronic highCourt : Bool) (d : YMD) : Except String Unit :=
  require (!(electronic && highCourt && decide (d.toKey < highCourtElectronicFrom.toKey)))
    s!"The High Court has had rules on electronic service only since {highCourtElectronicFrom.toISO} (Cap. 638J)."

private def readWrit (cal : Calendar) (highCourt : Bool) (f : Fields) : Except String Writ := do
  let service ← readEnum f "writ_service" WritService.all WritService.toSlug
  let d ← readDate cal f "writ_date"
  checkElectronic (service == .electronic) highCourt d
  return { date := d, service := service }

private def readPleading (cal : Calendar) (highCourt : Bool) (f : Fields) : Except String Pleading := do
  let service ← readEnum f "pleading_service" PleadingService.all PleadingService.toSlug
  let d ← readDate cal f "pleading_served_date"
  checkElectronic (service == .electronic) highCourt d
  require (service == .byHand || !f.has "served_after_4pm") "served_after_4pm is only for by_hand."
  return { date := d, service := service, late := ← readBool f "served_after_4pm" }

private def pleadingFields : List String := ["pleading_served_date", "pleading_service", "served_after_4pm"]
private def writFields : List String := ["writ_date", "writ_service"]
private def indorsedField : String := "claim_indorsed_on_writ"

private def readDefence (cal : Calendar) (highCourt : Bool) (f : Fields) : Except String DefenceFrom := do
  if f.has "defence_order_date" then
    without "defence_order_date replaces the other dates. Leave out"
      (writFields ++ [indorsedField, "acknowledgment_due_date"] ++ pleadingFields) f
    return .order (← readDate cal f "defence_order_date")
  let fixed := f.has "acknowledgment_due_date"
  if fixed then without "acknowledgment_due_date replaces the date of the writ. Leave out" writFields f
  needs "Missing for defence" ((if fixed then [] else writFields) ++ [indorsedField]) f
  let indorsed ← readBool f indorsedField
  if indorsed then without "Leave out if the claim is indorsed on the writ" pleadingFields f
  else needs "Missing if the claim is not indorsed on the writ" (pleadingFields.take 2) f
  if fixed then
    let d ← readDate cal f "acknowledgment_due_date"
    return .dueDate d (← if indorsed then pure none else some <$> readPleading cal highCourt f)
  let w ← readWrit cal highCourt f
  if indorsed then return .writ w none
  let p ← readPleading cal highCourt f
  require (decide (w.date.toKey ≤ p.date.toKey)) "pleading_served_date must not be before writ_date."
  return .writ w (some p)

/-- The fields of each step, and those that it requires. -/
private def stepFields : List (String × List String × List String) := [
  ("acknowledgment", writFields ++ [indorsedField], writFields ++ [indorsedField]),
  ("statement_of_claim", ["intention_to_defend_date"], ["intention_to_defend_date"]),
  ("defence", writFields ++ [indorsedField, "acknowledgment_due_date", "defence_order_date"] ++ pleadingFields, []),
  ("reply", pleadingFields, pleadingFields.take 2),
  ("close_of_pleadings", "last_pleading" :: pleadingFields, "last_pleading" :: pleadingFields.take 2)
]

private def readRequest (cal : Calendar) (highCourt : Bool) (step : String) (f : Fields) : Except String Request := do
  match step with
  | "acknowledgment" => return .acknowledgment (← readWrit cal highCourt f) (← readBool f indorsedField)
  | "statement_of_claim" => return .statementOfClaim (← readDate cal f "intention_to_defend_date")
  | "defence" => return .defence (← readDefence cal highCourt f)
  | "reply" => return .reply (← readPleading cal highCourt f)
  | _ =>
    let only ← readEnum f "last_pleading" [true, false] (fun b => if b then "defence_only" else "reply_or_defence_to_counterclaim")
    return .close (← readPleading cal highCourt f) only

private def calendarArgs (holidays years : String) : Except String Calendar := do
  let days ← if holidays == "-" then pure [] else (holidays.splitOn ",").mapM parseDate
  let covered ← if years == "-" then pure [] else (years.splitOn ",").mapM (fun s =>
    match s.toNat? with
    | some n => Except.ok n
    | none => .error "covered years must be integers.")
  return pinnedCalendar days covered

private def evalCli : List String → Except String String
  | holidays :: years :: args => do
    let cal ← calendarArgs holidays years
    let f := readFields args
    let (step, allowed, required) ← readEnum f "step" stepFields (·.1)
    require (f.all (fun p => (["step", "court", "time_runs_in_summer_vacation"] ++ allowed).contains p.1))
      s!"Unknown or inapplicable fields for {step}."
    require (f.all (fun p => p.2.isSome)) "Omit optional fields instead of passing null."
    needs s!"Missing for {step}" ("court" :: required) f
    let highCourt ← readEnum f "court" [true, false] (fun b => if b then "high_court" else "district_court")
    let directed ← readBool f "time_runs_in_summer_vacation"
    let request ← readRequest cal highCourt step f
    let r ← evalDeadline cal { highCourt := highCourt, directed := directed, request := request }
    return resultJson cal r (theoremsFor request)
  | _ => .error "Usage: hk-rules cap4a-pleadings <holidays_csv|-> <covered_years_csv|-> <field=value>..."

private def runCli (args : List String) : IO UInt32 := do
  match evalCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [("cap4a-pleadings", runCli)]

end HKRules.Rules.Cap4A.PleadingDeadlines
