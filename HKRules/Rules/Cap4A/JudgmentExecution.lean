/-
  HKRules.Rules.Cap4A.JudgmentExecution
  Clean-room Lean 4.36.0 formalization of the three modes of `hk_judgment_execution_eval` in
  `hk_rules_mcp/rules/cap4a_judgment_execution.py` (issue #446):

  1. `enforce`: leave to issue a writ of execution (O. 46 r. 2: 6 years; O. 113 r. 7: 3 months; O. 45 r. 3, O. 46 r. 3:
     always), the year that a leave order lasts, and the 12 years and 6 years of interest in Cap. 347 s. 4(4).
  2. `writ`: the 12 months that a writ lasts, extensions, and interpleader proceedings (O. 46 r. 8).
  3. `service`: the last days to serve a garnishee order (O. 49 r. 3) or charging order (O. 50 r. 2) to show cause, counted
     without Saturdays and general holidays (O. 3 r. 2(5)).

  Years, court office hours and long closures come from `HKRules.Rules.Cap347.LimitationForum`, as in Python.
  A point of law that is not settled sets `unsure`, and the receipt is then Tier 1. The proofs show what the tool does
  with its input. They do not show that a court would read the rules in the same way.

  Zero Mathlib, zero floating-point types, zero axioms.
-/

import HKRules.Kernel.ClaimAudit
import HKRules.Kernel.EffectiveDate
import HKRules.Kernel.Json
import HKRules.Rules.Cap117.StampingRollover
import HKRules.Rules.Cap347.LimitationForum

namespace HKRules.Rules.Cap4A.JudgmentExecution

open HKRules.Kernel.ClaimAudit
open HKRules.Kernel.EffectiveDate
open HKRules.Kernel.Json
open HKRules.Rules.Cap117.StampingRollover (toDayNum fromDayNum dayOfWeek)
open HKRules.Rules.Cap347.LimitationForum
  (End Calendar anniversary yearsEnd pinnedCalendar unsureDays ValidDate after anniversary_keeps_the_date anniversary_keeps_the_order
   day_numbers_keep_the_order last_open_day_exact next_open_day_exact tierFor)

/-! ## Constants (`facts/cap4a_judgment_execution.json`) -/

def firstDate : YMD := { year := 1991, month := 7, day := 1 }
def lastDate : YMD := { year := 2099, month := 12, day := 31 }

def leaveAfterYears : Nat := 6
def summaryPossessionMonths : Nat := 3
def leaveOrderYears : Nat := 1
def enforcementYears : Nat := 12
def interestYears : Nat := 6
/-- 12 months: first issue, each extension, and after interpleader proceedings. -/
def writYears : Nat := 1
def garnisheeDays : Nat := 15
/-- After service on the garnishee, before the hearing, and for charging orders. -/
def countedDays : Nat := 7
def garnisheeMinCents : Nat := 100000
def maxCents : Nat := 1000000000000000
def maxOrders : Nat := 50

/-! ## Periods -/

inductive Status where
  | inTime | unclear | over
  deriving Repr, DecidableEq

def Status.toSlug : Status → String
  | .inTime => "in_time"
  | .unclear => "unclear"
  | .over => "over"

/-- Later is worse for the creditor. -/
def Status.rank : Status → Nat
  | .inTime => 0
  | .unclear => 1
  | .over => 2

/-- A period that ends on `finish.day`, or on `finish.later` on another view, as day numbers. -/
structure Period where
  finish : End
  today? : Option Nat
  /-- Closed court offices may carry the period on. If not, it makes no difference to the status that they are closed. -/
  carried : Bool
  lastOpen : Nat
  overAfter : Nat
  /-- The long closure of the court registries that the period, or the week before it ends, runs into. -/
  closure? : Option (Nat × Nat)
  /-- The holidays are on file for every day on which the period may end. -/
  onFile : Bool
  /-- The last day that is in time whatever the office hours: the last open day, if the holidays are on file. Otherwise it is a week before the
  end, and before the long closure that the end or that week runs into. -/
  safe : Nat
  /-- No open day is left in the period: the offices stay closed from the day asked about to its end. -/
  tooLate : Bool
  status? : Option Status
  deriving Repr, DecidableEq

def statusOn (sure overAfter today : Nat) : Status :=
  if today ≤ sure then .inTime else if today ≤ overAfter then .unclear else .over

/-- The last day that is surely in time. -/
def Period.sure (p : Period) : Nat := if p.carried then p.safe else p.finish.day

def periodOf (cal : Calendar) (e : End) (today? : Option YMD) (carried : Bool) : Period :=
  let lastOpen := cal.lastOpen e.day
  let overAfter := if carried then cal.possibleEnd e else e.later
  let weekBefore := e.day - unsureDays
  let closure? := (cal.closureAt e).or (cal.longClosure weekBefore)
  let onFile := closure?.isNone && cal.onFile [lastOpen, e.day, e.later, overAfter]
  let safe := if onFile then lastOpen else match closure? with
    | some c => min weekBefore (c.1 - 1)
    | none => weekBefore
  { finish := e
    today? := today?.map toDayNum
    carried := carried
    lastOpen := lastOpen
    overAfter := overAfter
    closure? := closure?
    onFile := onFile
    safe := safe
    tooLate := today?.any (fun t => decide (lastOpen < toDayNum t) ||
      ((cal.longClosure (toDayNum t)).isSome && cal.longClosure (toDayNum t) == cal.longClosure e.day))
    status? := today?.map (fun t => statusOn (if carried then safe else e.day) overAfter (toDayNum t)) }

/-- The status is unclear, or the receipt depends on holidays that are not on file. Without them, it is certain only about a day that is early enough, or
after the period on every view. -/
def Period.unsure (p : Period) : Bool :=
  p.status? == some .unclear || (!p.onFile && p.status? != some .over && p.today?.all (fun t => decide (p.safe < t)))

def addMonths (start : YMD) (months : Nat) : YMD :=
  let index := start.year * 12 + (start.month - 1) + months
  let year := index / 12
  let month := index % 12 + 1
  { year := year, month := month, day := min start.day (daysInMonth year month) }

private def iso (z : Nat) : String := (fromDayNum z).toISO

private def closedRegistries (c : Nat × Nat) : String :=
  s!"Some or all of the court registries were closed for most business from {iso c.1} to about {iso c.2}"

/-- The long closure that the day asked about is in, unless the longest period is over by then. -/
def closureOn? (cal : Calendar) (day? : Option YMD) (last : Period) : Option (Nat × Nat) :=
  if last.status? == some .over then none else day?.bind (fun d => cal.longClosure (toDayNum d))

/-- What to do about the days when the court offices are closed, or why they leave the status unclear. -/
def Period.note (p : Period) : List String :=
  let unclear := p.status? == some .unclear
  let closedDay := if p.status? == some .inTime then p.today?.filter (fun t => decide (p.lastOpen < t)) else none
  if p.status? == some .over || (unclear && !p.carried) then []
  else match closedDay with
  | some t => [s!"The court offices are closed on {iso t}, so nothing can be issued that day."]
  | none =>
    match p.closure? with
    | some c =>
      [closedRegistries c ++ (if unclear then ", so the status is unclear." else ". Allow for that.")]
    | none =>
    if !p.onFile then
      [s!"It is not certain on which days the court offices are open around {iso p.finish.day}" ++
        (if unclear then ", so the status is unclear." else ". Act early enough to allow for that.")]
    else if p.lastOpen == p.finish.day then []
    else if unclear then
      [s!"The court offices are closed on {iso p.finish.day}. The time may run on to the next day they open (Cap. 1 s. 71(1A) and O. 3 r. 4), but that is not settled here. The last safe day was {iso p.lastOpen}."]
    else [s!"The court offices are closed on {iso p.finish.day}, so act by {iso p.lastOpen}."]

/-- A warning that the day asked about is in a long closure, unless a note about one of the periods already names it. -/
private def closedThatDay (closure? : Option (Nat × Nat)) (field : String) (periods : List Period) : List String :=
  match closure? with
  | none => []
  | some c =>
    if periods.any (fun p => p.closure? == some c && !p.note.isEmpty) then []
    else [s!"{closedRegistries c}, and {field} is in that time. Check what could be done that day."]

/-! ## Enforce -/

inductive Method where
  | moneyWrit | deliveryWrit | possessionMortgage | possessionSummary | possessionOther | sequestration | writInAid
  | garnishee | chargingOrder | petition
  deriving Repr, DecidableEq

def Method.toSlug : Method → String
  | .moneyWrit => "money_writ"
  | .deliveryWrit => "delivery_writ"
  | .possessionMortgage => "possession_writ_mortgage"
  | .possessionSummary => "possession_writ_order_113"
  | .possessionOther => "possession_writ_other"
  | .sequestration => "sequestration_writ"
  | .writInAid => "writ_in_aid"
  | .garnishee => "garnishee"
  | .chargingOrder => "charging_order"
  | .petition => "bankruptcy_or_winding_up"

def Method.all : List Method := [
  .moneyWrit, .deliveryWrit, .possessionMortgage, .possessionSummary, .possessionOther, .sequestration, .writInAid,
  .garnishee, .chargingOrder, .petition
]

def Method.isWrit : Method → Bool
  | .garnishee | .chargingOrder | .petition => false
  | _ => true

def Method.forMoney : Method → Bool
  | .moneyWrit | .garnishee | .chargingOrder | .petition => true
  | _ => false

/-- The rule for a writ that needs leave whatever the date. -/
def Method.alwaysRule? : Method → Option String
  | .possessionOther => some "O. 45 r. 3(2)"
  | .sequestration => some "O. 45 r. 5(1) and O. 46 r. 5"
  | .writInAid => some "O. 46 r. 3"
  | _ => none

inductive Ground where
  | partyChanged | estateAssets | conditionFulfilled | goodsWithReceiver
  deriving Repr, DecidableEq

def Ground.toSlug : Ground → String
  | .partyChanged => "party_changed"
  | .estateAssets => "estate_assets"
  | .conditionFulfilled => "condition_fulfilled"
  | .goodsWithReceiver => "goods_with_receiver"

def Ground.rule : Ground → String
  | .partyChanged => "O. 46 r. 2(1)(b)"
  | .estateAssets => "O. 46 r. 2(1)(c)"
  | .conditionFulfilled => "O. 46 r. 2(1)(d)"
  | .goodsWithReceiver => "O. 46 r. 2(1)(e)"

def Ground.all : List Ground := [.partyChanged, .estateAssets, .conditionFulfilled, .goodsWithReceiver]

/-- Insolvency proceedings against the debtor. -/
inductive Debtor where
  | windingUp | petitionPending | bankrupt | interimOrder
  deriving Repr, DecidableEq

def Debtor.all : List Debtor := [.windingUp, .petitionPending, .bankrupt, .interimOrder]

def Debtor.toSlug : Debtor → String
  | .windingUp => "company_winding_up"
  | .petitionPending => "petition_pending"
  | .bankrupt => "bankrupt"
  | .interimOrder => "interim_order"

/-- The rule that asks for leave. -/
def Debtor.rule? : Debtor → Option String
  | .windingUp => some "Cap. 32 s. 186(1)"
  | .petitionPending => none
  | .bankrupt => some "Cap. 6 s. 12(1)"
  | .interimOrder => some "Cap. 6 s. 20(2)(b)"

def Debtor.sections : Debtor → String
  | .windingUp => "Cap. 32 ss. 183, 184 and 186"
  | .petitionPending => "Cap. 32 ss. 181, 183 and 184, Cap. 6 ss. 14 and 45"
  | .bankrupt => "Cap. 6 s. 12"
  | .interimOrder => "Cap. 6 s. 20"

structure EnforceInput where
  method : Method
  judgment : YMD
  enforceable? : Option YMD := none
  outside : Bool := false
  debtor? : Option Debtor := none
  grounds : List Ground := []
  leaveOrder? : Option YMD := none
  step? : Option YMD := none
  deriving Repr, DecidableEq

/-- Leave needed: yes, no, or not settled. -/
inductive Answer where
  | no | unclear | yes
  deriving Repr, DecidableEq

def Answer.toSlug : Answer → String
  | .no => "no"
  | .unclear => "unclear"
  | .yes => "yes"

def Answer.rank : Answer → Nat
  | .no => 0
  | .unclear => 1
  | .yes => 2

def Answer.ofStatus : Status → Answer
  | .inTime => .no
  | .unclear => .unclear
  | .over => .yes

structure EnforceResult where
  input : EnforceInput
  /-- The time in which the writ can be issued without leave. -/
  free? : Option Period
  /-- Every period after which this writ needs leave, with its rule. -/
  clocks : List (Period × String)
  needed? : Option Answer
  rules : List String
  order? : Option Period
  twelve : Period
  interestFrom? : Option YMD
  /-- The long closure that `step_date` is in, unless the 12 years are over by then. -/
  stepClosure? : Option (Nat × Nat)
  unsure : Bool
  deriving Repr, DecidableEq

def sixYearRule : String := "O. 46 r. 2(1)(a)"
def threeMonthRule : String := "O. 113 r. 7(1)"

/-- Whether the debtor's insolvency means that leave is needed. A mortgagee can enforce against a bankrupt without it (Cap. 6 s. 12(2)). For a writ
that is not for money, it is not settled how far Cap. 6 s. 12(1) goes. -/
def EnforceInput.insolvency (inp : EnforceInput) : Answer :=
  match inp.debtor? with
  | some .windingUp | some .interimOrder => .yes
  | some .bankrupt =>
    if inp.method == .possessionMortgage then .no else if inp.method.forMoney then .yes else .unclear
  | _ => .no

def EnforceInput.insolvencyRules (inp : EnforceInput) (answer : Answer) : List String :=
  if inp.insolvency == answer then (inp.debtor?.bind Debtor.rule?).toList else []

/-- The rules under which leave is needed whatever the date. -/
def EnforceInput.fixedRules (inp : EnforceInput) : List String :=
  (if inp.method.isWrit then inp.method.alwaysRule?.toList ++ (Ground.all.filter inp.grounds.contains).map Ground.rule else []) ++
    inp.insolvencyRules .yes

def EnforceInput.six (cal : Calendar) (inp : EnforceInput) : Period :=
  periodOf cal (yearsEnd inp.judgment leaveAfterYears true) inp.step? false

def EnforceInput.three (cal : Calendar) (inp : EnforceInput) : Period :=
  let last := toDayNum (addMonths inp.judgment summaryPossessionMonths)
  periodOf cal { day := last, later := last } inp.step? true

def EnforceInput.clocks (cal : Calendar) (inp : EnforceInput) : List (Period × String) :=
  if !inp.method.isWrit then []
  else (if inp.method == .possessionSummary then [(inp.three cal, threeMonthRule)] else []) ++ [(inp.six cal, sixYearRule)]

/-- The period in which this writ needs no leave, unless it always needs leave. The first clock is the shorter one. -/
def EnforceInput.freePeriod? (cal : Calendar) (inp : EnforceInput) : Option Period :=
  if inp.fixedRules.isEmpty then (inp.clocks cal).head?.map (·.1) else none

/-- Leave under O. 45, 46 and 113, and for insolvency if that is certain. -/
def EnforceInput.byRules? (cal : Calendar) (inp : EnforceInput) : Option Answer :=
  if !inp.fixedRules.isEmpty then some .yes
  else match inp.freePeriod? cal with
    | none => some .no
    | some p => p.status?.map Answer.ofStatus

def EnforceInput.needed? (cal : Calendar) (inp : EnforceInput) : Option Answer :=
  if inp.insolvency == .unclear && inp.byRules? cal != some .yes then some .unclear else inp.byRules? cal

/-- The day from which the 12 years run. -/
def EnforceInput.starts (inp : EnforceInput) : YMD := inp.enforceable?.getD inp.judgment

/-- The judgment became enforceable only on a later day, so from the start of that day. -/
def EnforceInput.later (inp : EnforceInput) : Bool := inp.enforceable?.any (fun d => after d inp.judgment)

def EnforceInput.twelve (cal : Calendar) (inp : EnforceInput) : Period :=
  periodOf cal (yearsEnd inp.starts enforcementYears inp.later) inp.step? true

def EnforceInput.order? (cal : Calendar) (inp : EnforceInput) : Option Period :=
  inp.leaveOrder?.map (fun d => periodOf cal (yearsEnd d leaveOrderYears) inp.step? true)

/-- The same date `years` earlier. 29 February becomes 1 March in a year without one. -/
def yearsBack (step : YMD) (years : Nat) : YMD :=
  let year := step.year - years
  if step.day ≤ daysInMonth year step.month then { step with year := year } else { year := year, month := 3, day := 1 }

def EnforceInput.interestFrom? (cal : Calendar) (inp : EnforceInput) : Option YMD :=
  match inp.step? with
  | none => none
  | some step =>
    if inp.method.forMoney && (inp.twelve cal).status? != some .over then
      let back := yearsBack step interestYears
      some (if after back inp.judgment then back else inp.judgment)
    else none

def isUnclear (p : Period) : Bool := p.status? == some .unclear

/-- The clock may have run out on the day asked about, or no day was given and it is the one that counts. -/
def EnforceInput.listed (inp : EnforceInput) (p : Period) (first : Bool) : Bool :=
  isUnclear p || p.status? == some .over || (first && inp.fixedRules.isEmpty && p.status? == none)

def EnforceInput.rules (cal : Calendar) (inp : EnforceInput) : List String :=
  inp.fixedRules ++ inp.insolvencyRules .unclear ++
    (match inp.clocks cal with
      | [] => []
      | c :: rest => ((if inp.listed c.1 true then [c] else []) ++ rest.filter (fun d => inp.listed d.1 false)).map (·.2))

def enforceCore (cal : Calendar) (inp : EnforceInput) : EnforceResult :=
  let twelve := inp.twelve cal
  let order? := inp.order? cal
  { input := inp
    free? := inp.freePeriod? cal
    clocks := inp.clocks cal
    needed? := inp.needed? cal
    rules := inp.rules cal
    order? := order?
    twelve := twelve
    interestFrom? := inp.interestFrom? cal
    stepClosure? := closureOn? cal inp.step? twelve
    unsure := (closureOn? cal inp.step? twelve).isSome || inp.outside || inp.insolvency == .unclear || twelve.unsure || order?.any Period.unsure || (inp.freePeriod? cal).any Period.unsure
      || (inp.clocks cal).any (fun c => isUnclear c.1)
      || (inp.method.isWrit && twelve.status? == some .over) }

private def require (ok : Bool) (message : String) : Except String Unit := if ok then .ok () else .error message

private def notBefore (day? : Option YMD) (field : String) (earlier? : Option YMD) (earlierField : String) : Except String Unit :=
  match day?, earlier? with
  | some day, some earlier => require (!after earlier day) s!"{field} must not be before {earlierField}."
  | _, _ => .ok ()

def checkEnforce (inp : EnforceInput) : Except String Unit := do
  notBefore inp.enforceable? "enforceable_from" (some inp.judgment) "judgment_date"
  notBefore inp.leaveOrder? "leave_order_date" (some inp.judgment) "judgment_date"
  notBefore inp.step? "step_date" (some inp.starts) (if inp.enforceable?.isSome then "enforceable_from" else "judgment_date")
  notBefore inp.step? "step_date" inp.leaveOrder? "leave_order_date"

def evalEnforce (cal : Calendar) (inp : EnforceInput) : Except String EnforceResult := do
  checkEnforce inp
  return enforceCore cal inp

private def insolvencyNotes (inp : EnforceInput) : List String :=
  match inp.debtor? with
  | none => []
  | some .windingUp =>
    ["Proceedings against a company need leave once the court has made a winding-up order or appointed a provisional liquidator (Cap. 32 s. 186(1)). Execution against the company's own property after the winding up began is void (s. 183). It usually began when the petition was presented (s. 184(2)). Section 183 does not affect property that belongs to someone else, such as a landlord ([2026] HKCFI 3873)."]
  | some .interimOrder =>
    ["While the interim order is in force, no execution or other proceedings against the debtor may start or go on without leave (Cap. 6 s. 20(2)(b))."]
  | some .petitionPending =>
    ["A petition does not by itself mean that leave is needed, but the court can stop the enforcement (Cap. 32 s. 181 and Cap. 6 s. 14). If a winding-up order follows, execution against the company's own property since the petition is void (Cap. 32 ss. 183 and 184(2)). If a bankruptcy order follows, the creditor may lose what the execution brought in (Cap. 6 s. 45)."]
  | some .bankrupt =>
    match inp.insolvency with
    | .no =>
      ["A mortgagee can enforce the security against a bankrupt without leave under Cap. 6 s. 12(1), because of s. 12(2) ([2025] HKDC 1863). That does not cover a claim for the money alone."]
    | .yes =>
      ["A creditor needs leave to enforce a debt that can be proved in the bankruptcy (Cap. 6 s. 12(1)). A debt that arose after the bankruptcy order usually cannot be."]
    | .unclear =>
      ["Cap. 6 s. 12(1) stops creditors whose debts can be proved in the bankruptcy. It is not settled how far that covers a writ for land or goods, so ask for leave to be safe."]

private def EnforceResult.allNotes (r : EnforceResult) : List String :=
  let inp := r.input
  let covered := r.order?.any (fun p => p.status? == some .inTime)
  let past := r.twelve.status? == some .over
  let six? := r.clocks.getLast?.map (·.1)
  (match six? with
    | none =>
      ["The 6-year rule in O. 46 r. 2 names only writs of execution. An English court treated it as not applying to garnishee and charging orders ([2008] EWHC 801 (Comm)). No Hong Kong decision was found. The court may still take a long delay into account."]
    | some six =>
      let own := r.free?.isSome && inp.method != .possessionSummary
      (match r.free? with | none => [] | some p => p.note) ++
      (if six.finish.day != six.finish.later && (isUnclear six || (own && six.status? != some .over)) then
        [s!"The rule asks for leave once 6 years or more have elapsed. It is not settled whether that is so on {iso six.finish.later} itself, so " ++
          (if !own then "explain the delay in the application (O. 46 r. 4(2)(b))."
            else if six.tooLate then "ask for leave to be safe." else "issue the writ before that day.")]
        else []) ++
      (if r.free?.isNone then (r.clocks.dropLast.filter (fun c => isUnclear c.1)).map (fun c =>
        s!"It is not clear whether leave is also needed under {c.2}. The 3 months end on {iso c.1.finish.day}, and the court offices are or may be closed then.")
        else [])) ++
  (match r.order?, inp.leaveOrder? with
    | some p, some given => p.note ++
      (if covered && past then
        [s!"The leave of {given.toISO} has not lapsed under O. 46 r. 2(3), but that does not settle whether the 12 years still allow a writ."]
      else if covered then
        [s!"The leave of {given.toISO} covers a writ issued on {(inp.step?.getD given).toISO}, if it was given for every rule in leave_rules."] else []) ++
      (if p.status? == some .over then
        ["The leave has lapsed because the writ was not issued within a year. The court can give it again (O. 46 r. 2(3))."] else [])
    | _, _ => []) ++
  (if six?.any (fun p => p.status? == some .over) && !covered then
    ["Whether to give leave after 6 years is for the court. The application must explain the delay (O. 46 r. 4(2)(b)). English courts normally refuse it unless something takes the case out of the ordinary, and look mainly at harm to the debtor from the delay. [2022] HKDC 756 (para. 30) referred to the English test."]
    else []) ++
  (if inp.method == .possessionOther then
    ["The court must also be shown that everyone in actual possession of the land had enough notice of the proceedings (O. 45 r. 3(3))."]
    else []) ++
  insolvencyNotes inp ++
  (if r.twelve.onFile || r.twelve.unsure || r.twelve.today?.any (fun t => decide (r.twelve.finish.day < t + 366)) then r.twelve.note else []) ++
  closedThatDay r.stepClosure? "step_date" (r.free?.toList ++ r.order?.toList ++ [r.twelve]) ++
  (if r.twelve.finish.day != r.twelve.finish.later && !past then
    [s!"The 12 years are taken to include {inp.starts.toISO}, because the judgment could be enforced from the start of that day ([2021] UKSC 19). Otherwise they would end on {iso r.twelve.finish.later}."]
    else []) ++
  (if past then
    ["In Hong Kong no form of enforcement can be started once the 12 years are over (Re Li Man Hoo [2013] 4 HKLRD 247). An acknowledgment or part payment may have started the 12 years again: check with hk_limitation_civil_forum_eval, claim_type judgment."] ++
    (if inp.method.isWrit then
      ["That case was about bankruptcy petitions. In CACV 238/2013 the Court of Appeal also said that a judgment for possession can be enforced for 12 years, but did not have to decide it. [2022] HKDC 756 (para. 44) called it arguable that the 12 years do not apply to steps under O. 46, but mentioned neither case."] ++
      (if r.order?.any (fun p => p.status? != some .over) && inp.leaveOrder?.any (fun d => decide (toDayNum d ≤ r.twelve.finish.day)) then
        ["Leave was given within the 12 years. No decision was found on whether that is enough for a writ issued after them."] else [])
      else [])
    else []) ++
  (if inp.outside then
    ["For enforcement, a registered judgment is treated as given on the day it was registered. It is not settled that the 12 years run from that day too. It cannot be enforced while its registration can still be set aside."]
    else []) ++
  (if inp.method == .chargingOrder then
    ["This is about applying for the charging order. It is not settled what time limit applies to a later sale of the property ([2022] HKDC 636 and [2024] HKCFI 687, para. 117)."]
    else []) ++
  (if inp.method == .moneyWrit && r.interestFrom?.any (fun d => after d inp.judgment) then
    ["interest_from counts back from step_date. It is not settled whether the 6 years count back from the application for leave instead, if that was earlier."]
    else [])

/-- Two periods can end on the same day, and then their notes are the same. -/
def EnforceResult.notes (r : EnforceResult) : List String := r.allNotes.eraseDups

def EnforceInput.sections (inp : EnforceInput) : List String :=
  ["Cap. 347 s. 4(4)"] ++ (if inp.method.isWrit then ["Cap. 4A and Cap. 336H O. 46 rr. 2 to 4"] else []) ++
  (match inp.method with
    | .possessionSummary => ["O. 113 r. 7"]
    | .possessionOther => ["O. 45 r. 3"]
    | .sequestration => ["O. 45 r. 5"]
    | _ => []) ++
  (inp.debtor?.map Debtor.sections).toList

private def jOpt {α : Type} (f : α → String) : Option α → String
  | some a => f a
  | none => "null"

private def jDay (z : Nat) : String := jStr (iso z)

private def periodJson (p : Period) : String := jObj [
  ("ends", jDay p.finish.day),
  ("last_open_day", if p.onFile then jDay p.lastOpen else "null"),
  ("certainly_over_after", jDay p.overAfter),
  ("status", jOpt (fun s => jStr s.toSlug) p.status?)
]

private def tierFields (unsure : Bool) (theorems : List String) : List (String × String) := [
  ("verification_tier", jStr (tierFor unsure).toSlug),
  ("lean_theorems", jArr ((if unsure then [] else theorems).map jStr))
]

private def enforceScopeNote : String :=
  "The rules are the same in the High Court and the District Court. leave_needed covers only O. 45, 46 and 113 and debtor_status, so give debtor_status if the debtor is insolvent. without_leave covers only O. 46 and 113. In each period, status compares step_date with the period, and certainly_over_after allows for closed offices and unsettled points. last_open_day is null if the open days are not on file. A gale or black rainstorm warning can also close the offices. A writ of possession or delivery can also enforce a sum of money: use money_writ for the interest on it. No decision was found on a writ that is issued within the 12 years but carried out or extended after them."

def enforceJson (r : EnforceResult) (theorems : List String) : String :=
  jObj ([
    ("ok", jBool true),
    ("mode", jStr "enforce"),
    ("enforcement_by", jStr r.input.method.toSlug),
    ("leave_needed", jOpt (fun a => jStr a.toSlug) r.needed?),
    ("leave_rules", jArr (r.rules.map jStr)),
    ("without_leave", jOpt periodJson r.free?),
    ("leave_order", jOpt periodJson r.order?),
    ("twelve_years", periodJson r.twelve),
    ("interest_from", jOpt (fun d => jStr d.toISO) r.interestFrom?),
    ("sections", jArr (r.input.sections.map jStr)),
    ("scope_note", jStr enforceScopeNote),
    ("notes", jArr (r.notes.map jStr))
  ] ++ tierFields r.unsure theorems)

/-! ## Writ -/

structure WritInput where
  issued : YMD
  orders : List YMD := []
  summons? : Option YMD := none
  ended? : Option YMD := none
  check? : Option YMD := none
  deriving Repr, DecidableEq

/-- The last day of 12 months that begin with `first`. -/
def runsTo (first : YMD) : Nat := (yearsEnd first writYears true).day

/-- The last day of a writ after each order in turn. -/
def extend (until_ : Nat) (orders : List YMD) : Nat := orders.foldl (fun u o => max u (runsTo o)) until_

/-- The orders that were made after the writ had run out. -/
def lateOrders : Nat → List YMD → List YMD
  | _, [] => []
  | u, o :: rest => (if u < toDayNum o then [o] else []) ++ lateOrders (max u (runsTo o)) rest

def WritInput.before (inp : WritInput) : List YMD :=
  match inp.summons? with
  | none => inp.orders
  | some s => inp.orders.filter (fun o => !after o s)

def WritInput.afterwards (inp : WritInput) : List YMD :=
  match inp.summons? with
  | none => []
  | some s => inp.orders.filter (fun o => after o s)

/-- The last day of the writ without the interpleader proceedings and the orders after them. -/
def WritInput.first (inp : WritInput) : Nat := extend (runsTo inp.issued) inp.before

/-- The last day after the interpleader proceedings, before any later order. `none` while they are going on. -/
def WritInput.second? (inp : WritInput) : Option Nat :=
  match inp.summons? with
  | none => some inp.first
  | some _ => inp.ended?.map (fun e => (yearsEnd e writYears).day)

def WritInput.until? (inp : WritInput) : Option Nat := inp.second?.map (fun u => extend u inp.afterwards)

def WritInput.late (inp : WritInput) : List YMD :=
  lateOrders (runsTo inp.issued) inp.before ++ (match inp.second? with | none => [] | some u => lateOrders u inp.afterwards)

structure WritResult where
  input : WritInput
  until? : Option Nat
  extension? : Option Period
  /-- The long closure that `check_date` is in, unless the time to apply is over by then. -/
  checkClosure? : Option (Nat × Nat)
  deriving Repr, DecidableEq

def writCore (cal : Calendar) (inp : WritInput) : WritResult :=
  let extension? := inp.until?.map (fun u => periodOf cal { day := u - 1, later := u } inp.check? true)
  { input := inp
    until? := inp.until?
    extension? := extension?
    checkClosure? := extension?.bind (closureOn? cal inp.check?) }

def WritResult.unsure (r : WritResult) : Bool := r.extension?.any Period.unsure || r.checkClosure?.isSome

def checkWrit (inp : WritInput) : Except String Unit := do
  require (inp.ended?.isNone || inp.summons?.isSome) "interpleader_ended_date needs interpleader_summons_date."
  notBefore inp.orders.head? "extension_order_dates" (some inp.issued) "issue_date"
  notBefore inp.summons? "interpleader_summons_date" (some inp.issued) "issue_date"
  notBefore inp.ended? "interpleader_ended_date" inp.summons? "interpleader_summons_date"
  notBefore inp.check? "check_date" (some inp.issued) "issue_date"
  notBefore inp.check? "check_date" inp.orders.getLast? "extension_order_dates"
  notBefore inp.check? "check_date" inp.summons? "interpleader_summons_date"
  notBefore inp.check? "check_date" inp.ended? "interpleader_ended_date"
  require (!inp.summons?.any (fun s => decide (inp.first < toDayNum s)))
    s!"The writ had run out on {iso inp.first}, before the interpleader summons, so the summons did not extend it. Leave out the interpleader dates. If a later order revived the writ, the rules do not say whether the summons then counts."

def evalWrit (cal : Calendar) (inp : WritInput) : Except String WritResult := do
  checkWrit inp
  return writCore cal inp

def WritResult.notes (r : WritResult) : List String :=
  (if r.until?.isNone then ["The writ stays valid until 12 months after the interpleader proceedings end (O. 46 r. 8(6))."] else []) ++
  r.input.late.map (fun o =>
    s!"The order of {o.toISO} was made after the writ had run out. Check that the application was made in time, or that the court allowed a later one (O. 46 r. 8(2)). The rules do not say whether the writ was valid in between.") ++
  (if r.input.orders.isEmpty then [] else
    ["Before an extended writ is carried out, it must be sealed again with the date of the order, or the bailiff must be given a sealed notice of the order (O. 46 r. 8(3)). It keeps its original priority (O. 46 r. 8(4))."]) ++
  (match r.extension? with
    | none => []
    | some p => p.note ++
      (if p.status? == some .over then
        ["It is now too late to apply for an extension, unless the court allows a later application (O. 46 r. 8(2))."]
      else
        [(if p.tooLate && !p.onFile then
            s!"An application made by {iso p.safe} was certainly in time. If none was made before {iso p.finish.later}, also ask the court to allow a later one."
          else if p.tooLate then
            s!"The last safe day to apply was {iso p.safe}. If no application was made by then, also ask the court to allow a later one."
          else s!"Apply before {iso p.finish.later}.") ++ s!" The English text of O. 46 r. 8(2) also allows {iso p.finish.later}, but the Chinese text asks for an application before it, and both texts are equally authentic."]) ++
      closedThatDay r.checkClosure? "check_date" [p])

private def writScopeNote : String :=
  "An extension lasts 12 months from the day of the order, not from the day the writ would have run out, so an early order gives less time. In apply_to_extend, status compares check_date with the time to apply, and certainly_over_after allows for closed offices. last_open_day is null if the open days are not on file. A writ that has been fully carried out cannot be extended."

def WritResult.status? (r : WritResult) : Option String :=
  r.input.check?.map (fun t => if r.until?.all (fun u => decide (toDayNum t ≤ u)) then "valid" else "run_out")

def writJson (r : WritResult) (theorems : List String) : String :=
  jObj ([
    ("ok", jBool true),
    ("mode", jStr "writ"),
    ("valid_until", jOpt jDay r.until?),
    ("writ_status", jOpt jStr r.status?),
    ("apply_to_extend", jOpt periodJson r.extension?),
    ("sections", jArr [jStr "Cap. 4A and Cap. 336H O. 46 r. 8"]),
    ("scope_note", jStr writScopeNote),
    ("notes", jArr (r.notes.map jStr))
  ] ++ tierFields r.unsure theorems)

/-! ## Service -/

/-- Count `n` days back from `z`, without days when the court is closed. `z` itself does not count. -/
def countBack (cal : Calendar) : Nat → Nat → Nat
  | 0, z => z
  | n + 1, z => countBack cal n (cal.lastOpen (z - 1))

/-- Count `n` days on from `z`, in the same way. -/
def countOn (cal : Calendar) : Nat → Nat → Nat
  | 0, z => z
  | n + 1, z => countOn cal n (cal.nextOpen (z + 1))

inductive ServiceStatus where
  | inTime | unclear | late | tooSoon
  deriving Repr, DecidableEq

def ServiceStatus.toSlug : ServiceStatus → String
  | .inTime => "in_time"
  | .unclear => "unclear"
  | .late => "late"
  | .tooSoon => "too_soon"

def judge (day safe other : Nat) : ServiceStatus :=
  if day ≤ safe then .inTime else if day ≤ other then .unclear else .late

structure ServiceInput where
  garnishee : Bool
  hearing : YMD
  total? : Option Nat := none
  onGarnishee? : Option YMD := none
  onDebtor? : Option YMD := none
  documents? : Option YMD := none
  deriving Repr, DecidableEq

/-- The last days for service: `by` leaves out the day of service, and `other` counts it. -/
structure ServiceDays where
  «by» : Nat
  other : Nat
  first : Nat
  otherFirst : Nat
  deriving Repr, DecidableEq

def serviceDays (cal : Calendar) (hearing : Nat) : ServiceDays :=
  let other := countBack cal countedDays hearing
  let safe := countBack cal (countedDays + 1) hearing
  { «by» := safe
    other := other
    first := min (cal.lastOpen (hearing - (garnisheeDays + 1))) (countBack cal (countedDays + 1) safe)
    otherFirst := min (hearing - garnisheeDays) (countBack cal countedDays other) }

structure ServiceResult where
  input : ServiceInput
  days : ServiceDays
  largeEnough? : Option Bool
  fifteen? : Option ServiceStatus
  start? : Option Nat
  otherStart? : Option Nat
  /-- For the judgment debtor, or for the documents of a charging order. -/
  status? : Option ServiceStatus
  onlyOtherView : Bool
  noRoom : Bool
  onSunday : Bool
  deriving Repr, DecidableEq

def serviceCore (cal : Calendar) (inp : ServiceInput) : ServiceResult :=
  let hearing := toDayNum inp.hearing
  let d := serviceDays cal hearing
  let deemed? := inp.onGarnishee?.map (fun g => cal.nextOpen (toDayNum g))
  let otherStart? := deemed?.map (countOn cal countedDays)
  let start? := deemed?.map (countOn cal (countedDays + 1))
  let noRoom := otherStart?.any (fun s => decide (d.other < s))
  { input := inp
    days := d
    largeEnough? := inp.total?.map (fun c => decide (garnisheeMinCents ≤ c))
    fifteen? := inp.onGarnishee?.map (fun g => judge (toDayNum g) (hearing - (garnisheeDays + 1)) (hearing - garnisheeDays))
    start? := start?
    otherStart? := otherStart?
    status? := if inp.garnishee then
        inp.onDebtor?.map (fun day =>
          let z := toDayNum day
          if otherStart?.any (fun s => decide (z < s)) then .tooSoon
          else if judge z d.by d.other == .inTime && start?.any (fun s => decide (z < s)) then .unclear
          else judge z d.by d.other)
      else inp.documents?.map (fun day => judge (toDayNum day) d.by d.other)
    onlyOtherView := !noRoom && start?.any (fun s => decide (d.by < s))
    noRoom := noRoom
    onSunday := [inp.onGarnishee?, inp.onDebtor?, inp.documents?].any (fun x => x.any (fun day => dayOfWeek (toDayNum day) == 0)) }

def ServiceResult.unsure (r : ServiceResult) : Bool :=
  r.onlyOtherView || r.fifteen? == some .unclear || r.status? == some .unclear || r.onSunday

private def missingYears (cal : Calendar) (days : List Nat) : List Nat :=
  ((days.map (fun z => (fromDayNum z).year)).filter (fun y => !cal.coveredYears.contains y)).eraseDups.mergeSort

private def checkOnFile (cal : Calendar) (days : List Nat) : Except String Unit :=
  let missing := missingYears cal days
  require missing.isEmpty
    s!"The public holidays for {String.intercalate ", " (missing.map toString)} are not on file, so the days cannot be counted."

private def beforeHearing (day? : Option YMD) (field : String) (hearing : YMD) : Except String Unit :=
  require (!day?.any (fun d => !after hearing d)) s!"{field} must be before hearing_date."

def checkService (cal : Calendar) (inp : ServiceInput) : Except String Unit := do
  require (inp.onDebtor?.isNone || inp.onGarnishee?.isSome)
    "debtor_served_date needs garnishee_served_date, because the garnishee must be served first."
  notBefore inp.onDebtor? "debtor_served_date" inp.onGarnishee? "garnishee_served_date"
  beforeHearing inp.onGarnishee? "garnishee_served_date" inp.hearing
  beforeHearing inp.onDebtor? "debtor_served_date" inp.hearing
  beforeHearing inp.documents? "documents_served_date" inp.hearing
  let hearing := toDayNum inp.hearing
  checkOnFile cal (hearing :: ([inp.onGarnishee?, inp.onDebtor?, inp.documents?].filterMap id).map toDayNum)
  require (!cal.closed hearing) "hearing_date is a Saturday, Sunday or public holiday. Check the date."
  checkOnFile cal [(serviceDays cal hearing).by]
  if inp.garnishee then
    checkOnFile cal [(serviceDays cal hearing).first]
    match (serviceCore cal inp).start? with
    | none => return ()
    | some s => checkOnFile cal [s]

def evalService (cal : Calendar) (inp : ServiceInput) : Except String ServiceResult := do
  checkService cal inp
  return serviceCore cal inp

def ServiceResult.notes (r : ServiceResult) : List String :=
  (if r.noRoom then
    ["The garnishee was served too late for the judgment debtor to be served in time. Ask the court for a later hearing or a different direction (O. 49 r. 3(1))."]
    else []) ++
  (if r.onlyOtherView then
    ["The judgment debtor can be served in time only if a day of service itself counts, which is not settled. Ask the court for a later hearing or a direction (O. 49 r. 3(1))."]
    else []) ++
  (if r.input.garnishee then
    ["Serve the garnishee in person first. The debt is frozen in the garnishee's hands from then on (O. 49 r. 3(2)). serve_by for the garnishee leaves enough time to serve the judgment debtor afterwards, and that needs more than the 15 days in the rule."] ++
    (if r.largeEnough? == some false then
      ["A garnishee order needs a judgment for at least HK$1,000 (O. 49 r. 1(1))."] else [])
    else []) ++
  (if r.onSunday then
    ["Documents may not be served on a Sunday without the court's leave, except electronically (O. 65 r. 10). Check whether that service counts."]
    else []) ++
  (if [r.fifteen?, r.status?].any (fun s => s == some .late || s == some .tooSoon) then
    ["The court can shorten the time or direct otherwise (O. 3 r. 5)."] else [])

private def serviceScopeNote : String :=
  "A period of 7 days or less leaves out Saturdays, Sundays and other general holidays, and days with a gale or black rainstorm warning (O. 3 r. 2(5)). Such warnings are not known in advance, so serve earlier if you can. The rules do not say clear days, and no decision was found on whether the day of service itself counts. serve_by and serve_from leave it out, to be safe. Serve by 4 p.m. (O. 65 r. 7)."

def serviceJson (r : ServiceResult) (theorems : List String) : String :=
  let slug := jOpt (fun (s : ServiceStatus) => jStr s.toSlug)
  let g := r.input.garnishee
  jObj ([
    ("ok", jBool true),
    ("mode", jStr "service"),
    ("process", jStr (if g then "garnishee" else "charging_order")),
    ("hearing_date", jStr r.input.hearing.toISO),
    ("judgment_large_enough", jOpt jBool r.largeEnough?),
    ("garnishee", if g then jObj [
        ("serve_by", jDay r.days.first), ("serve_by_on_other_view", jDay r.days.otherFirst), ("fifteen_day_status", slug r.fifteen?)]
      else "null"),
    ("debtor", if g then jObj [
        ("serve_from", jOpt jDay r.start?), ("serve_from_on_other_view", jOpt jDay r.otherStart?),
        ("serve_by", jDay r.days.by), ("serve_by_on_other_view", jDay r.days.other), ("status", slug r.status?)]
      else "null"),
    ("documents", if g then "null" else jObj [
        ("serve_by", jDay r.days.by), ("serve_by_on_other_view", jDay r.days.other), ("status", slug r.status?)]),
    ("sections", jArr ([if g then "Cap. 4A and Cap. 336H O. 49 rr. 1 and 3" else "Cap. 4A and Cap. 336H O. 50 r. 2",
      "O. 3 r. 2", "O. 65 rr. 7 and 10"].map jStr)),
    ("scope_note", jStr serviceScopeNote),
    ("notes", jArr (r.notes.map jStr))
  ] ++ tierFields r.unsure theorems)


/-! ## Proofs: from the input to the receipt -/

private theorem bind_ok {α β : Type} {x : Except String α} {f : α → Except String β} {b : β} :
    (x >>= f) = .ok b ↔ ∃ a, x = .ok a ∧ f a = .ok b := by
  cases x with
  | error e => simp [bind, Except.bind]
  | ok a => simp [bind, Except.bind]

private theorem enforce_eq {cal : Calendar} {inp : EnforceInput} {r : EnforceResult} (h : evalEnforce cal inp = .ok r) :
    r = enforceCore cal inp := by
  unfold evalEnforce at h
  obtain ⟨_, _, hr⟩ := bind_ok.mp h
  cases hr
  rfl

private theorem writ_eq {cal : Calendar} {inp : WritInput} {r : WritResult} (h : evalWrit cal inp = .ok r) : r = writCore cal inp := by
  unfold evalWrit at h
  obtain ⟨_, _, hr⟩ := bind_ok.mp h
  cases hr
  rfl

private theorem service_eq {cal : Calendar} {inp : ServiceInput} {r : ServiceResult} (h : evalService cal inp = .ok r) :
    r = serviceCore cal inp := by
  unfold evalService at h
  obtain ⟨_, _, hr⟩ := bind_ok.mp h
  cases hr
  rfl

/-! ## Proofs: periods -/

/-- The three answers about a period, exactly. `over` is given only when the period is over on every view. -/
theorem status_is_exact (cal : Calendar) (e : End) (t : YMD) (carried : Bool) :
    let p := periodOf cal e (some t) carried
    p.sure = (if carried then p.safe else e.day) ∧ p.overAfter = (if carried then cal.possibleEnd e else e.later) ∧
    (p.status? = some .inTime ↔ toDayNum t ≤ p.sure) ∧
    (p.status? = some .unclear ↔ p.sure < toDayNum t ∧ toDayNum t ≤ p.overAfter) ∧
    (p.status? = some .over ↔ p.sure < toDayNum t ∧ p.overAfter < toDayNum t) := by
  dsimp only [periodOf, Period.sure, Option.map_some]
  generalize (if carried then cal.possibleEnd e else e.later) = o
  generalize (if carried = true then _ else e.day) = s
  unfold statusOn
  refine ⟨rfl, rfl, ?_, ?_, ?_⟩ <;> split <;> first | (split <;> simp <;> omega) | (simp <;> omega)

private theorem status_waits (a b s t : Nat) (h : s ≤ t) : (statusOn a b s).rank ≤ (statusOn a b t).rank := by
  unfold statusOn
  repeat' split
  all_goals first | (simp [Status.rank]; done) | (exfalso; omega)

private theorem last_open_not_later (cal : Calendar) (z : Nat) : cal.lastOpen z ≤ z := by
  induction z with
  | zero => exact Nat.le_refl _
  | succ n ih => unfold Calendar.lastOpen; split <;> omega

/-- What the last safe day is. With the holidays on file it is the last open day, every day on which the period may end is in a year on file, and the end
is not in a long closure on either view. Otherwise it is 7 days before the end, or the day before the long closure that the end or that week runs
into, if that is earlier. -/
theorem safe_day_exact (cal : Calendar) (e : End) (today? : Option YMD) (carried : Bool) :
    let p := periodOf cal e today? carried
    p.safe ≤ e.day ∧
    (p.onFile = true → p.safe = cal.lastOpen e.day ∧ cal.closureAt e = none ∧
      ∀ z ∈ [cal.lastOpen e.day, e.day, e.later, p.overAfter], (fromDayNum z).year ∈ cal.coveredYears) ∧
    p.closure? = (cal.closureAt e).or (cal.longClosure (e.day - 7)) ∧
    (p.onFile = false → (p.closure? = none → p.safe = e.day - 7) ∧ ∀ c, p.closure? = some c → p.safe = min (e.day - 7) (c.1 - 1)) := by
  have hl := last_open_not_later cal e.day
  dsimp only [periodOf]
  generalize (if carried = true then cal.possibleEnd e else e.later) = o
  cases hc : cal.closureAt e with
  | some c =>
    simp only [Option.some_or, Option.isNone_some, Bool.false_and, Bool.false_eq_true, ↓reduceIte, unsureDays]
    refine ⟨by omega, by simp, by simp, fun _ => ⟨by simp, fun d hd => ?_⟩⟩
    cases hd
    rfl
  | none =>
    simp only [Option.none_or]
    cases hw : cal.longClosure (e.day - unsureDays) with
    | some c =>
      simp only [Option.isNone_some, Bool.false_and, Bool.false_eq_true, ↓reduceIte, unsureDays]
      have hw' : cal.longClosure (e.day - 7) = some c := hw
      refine ⟨by omega, by simp, by simp [hw'], fun _ => ⟨by simp, fun d hd => ?_⟩⟩
      cases hd
      rfl
    | none =>
      simp only [Option.isNone_none, Bool.true_and]
      cases hf : cal.onFile [cal.lastOpen e.day, e.day, e.later, o] with
      | true =>
        simp only [↓reduceIte]
        have hw' : cal.longClosure (e.day - 7) = none := hw
        refine ⟨hl, fun _ => ⟨trivial, trivial, fun z hz => ?_⟩, by simp [hw'], by simp⟩
        have := List.all_eq_true.mp hf z hz
        simpa using this
      | false =>
        have hw' : cal.longClosure (e.day - 7) = none := hw
        simp [unsureDays, hw']

/-- When a period leaves the receipt at Tier 3: it is not unclear, and either the holidays are on file, or the period is over on every view, or the day
asked about is not after the last safe day. -/
theorem settled_period_exact (p : Period) :
    p.unsure = false ↔ p.status? ≠ some .unclear ∧
      (p.onFile = true ∨ p.status? = some .over ∨ ∃ t, p.today? = some t ∧ t ≤ p.safe) := by
  unfold Period.unsure
  cases p.status? with
  | none => cases p.onFile <;> cases p.today? <;> simp
  | some s => cases s <;> cases p.onFile <;> cases p.today? <;> simp

/-! ### The same date in a later year -/

private theorem feb_or_fits {y y' m d : Nat} (hm1 : 1 ≤ m) (hm2 : m ≤ 12) (h : d ≤ daysInMonth y m) :
    d ≤ daysInMonth y' m ∨ (m = 2 ∧ d = 29 ∧ isLeapYear y' = false) := by
  have : m = 1 ∨ m = 2 ∨ m = 3 ∨ m = 4 ∨ m = 5 ∨ m = 6 ∨ m = 7 ∨ m = 8 ∨ m = 9 ∨ m = 10 ∨ m = 11 ∨ m = 12 := by omega
  rcases this with h' | h' | h' | h' | h' | h' | h' | h' | h' | h' | h' | h' <;> subst h' <;> simp only [daysInMonth] at h ⊢ <;>
    first
      | (left; exact h)
      | (cases hy : isLeapYear y' <;> cases hz : isLeapYear y <;> simp [hz] at h ⊢ <;> omega)

private theorem month_length (y m : Nat) : daysInMonth y m ≤ 31 := by
  unfold daysInMonth
  split <;> first | omega | (split <;> omega)

private theorem day_small {d : YMD} (h : ValidDate d) : 1 ≤ d.month ∧ d.month ≤ 12 ∧ 1 ≤ d.day ∧ d.day ≤ 31 := by
  obtain ⟨_, h1, h2, h3, h4⟩ := h
  exact ⟨h1, h2, h3, Nat.le_trans h4 (month_length _ _)⟩

private theorem anniversary_valid (d : YMD) (n : Nat) (h : ValidDate d) : ValidDate (anniversary d n) := by
  obtain ⟨hy, hm1, hm2, hd1, hd2⟩ := h
  rw [anniversary_keeps_the_date d n ⟨hy, hm1, hm2, hd1, hd2⟩]
  refine ⟨by dsimp only; omega, hm1, hm2, ?_, ?_⟩ <;> dsimp only
  · split <;> omega
  · split
    · rename_i hx
      rw [hx.1]
      simp only [daysInMonth, hx.2.2]
      decide
    · rename_i hx
      rcases feb_or_fits (y' := d.year + n) hm1 hm2 hd2 with h | h
      · exact h
      · exact absurd h hx

/-- 29 February, and no such date `n` years later. -/
private def Lost (d : YMD) (n : Nat) : Prop := d.month = 2 ∧ d.day = 29 ∧ isLeapYear (d.year + n) = false

private instance (d : YMD) (n : Nat) : Decidable (Lost d n) := by unfold Lost; infer_instance

private theorem anniversary_key (d : YMD) (n : Nat) (h : ValidDate d) :
    (anniversary d n).toKey + (if Lost d n then 1 else 0) = d.toKey + n * 10000 := by
  rw [anniversary_keeps_the_date d n h]
  unfold YMD.toKey Lost
  dsimp only
  split <;> omega

private theorem day_number_positive (d : YMD) (h : ValidDate d) : 1 ≤ toDayNum d := by
  have h0 : ValidDate { year := 1, month := 1, day := 1 } := by unfold ValidDate; decide
  have := (day_numbers_keep_the_order _ _ h0 h).2
  have hk : ({ year := 1, month := 1, day := 1 } : YMD).toKey ≤ d.toKey := by
    obtain ⟨h1, h2, _, h3, _⟩ := h
    unfold YMD.toKey
    dsimp only
    omega
  have h1 : toDayNum { year := 1, month := 1, day := 1 } = 306 := by decide
  have := this.mpr hk
  omega

private theorem years_end_day (d : YMD) (n : Nat) :
    (yearsEnd d n true).later = toDayNum (anniversary d n) ∧
    (yearsEnd d n true).day = toDayNum (anniversary d n) - (if Lost d n then 0 else 1) ∧
    yearsEnd d n = { day := toDayNum (anniversary d n), later := toDayNum (anniversary d n) } := by
  unfold yearsEnd Lost
  dsimp only
  refine ⟨rfl, ?_, by simp⟩
  by_cases h1 : d.month = 2 <;> by_cases h2 : d.day = 29 <;> by_cases h3 : isLeapYear (d.year + n) = true <;> simp [h1, h2, h3]

/-- A period of years that includes its first day `d`, read off the calendar without adding days: it covers exactly the days before the same date
`n` years later. On the other view it also covers that date. A key is the date written as YYYYMMDD, so `n` years add `n * 10000`. -/
private theorem covered_exactly (d x : YMD) (n : Nat) (hd : ValidDate d) (hx : ValidDate x) :
    (toDayNum x ≤ (yearsEnd d n true).day ↔ x.toKey < d.toKey + n * 10000) ∧
    (toDayNum x ≤ (yearsEnd d n true).later ↔ x.toKey ≤ d.toKey + n * 10000 - (if Lost d n then 1 else 0)) := by
  have hv := anniversary_valid d n hd
  have ho := day_numbers_keep_the_order x _ hx hv
  have hk := anniversary_key d n hd
  have hp := day_number_positive _ hv
  obtain ⟨h1, h2, _⟩ := years_end_day d n
  rw [h1, h2]
  refine ⟨?_, ho.2.trans (by split at hk <;> rename_i hl <;> simp only [hl, ↓reduceIte] <;> omega)⟩
  by_cases hl : Lost d n
  · simp only [hl, ↓reduceIte] at hk ⊢
    rw [Nat.sub_zero, ho.2]
    omega
  · simp only [hl, ↓reduceIte] at hk ⊢
    have := ho.1
    omega

/-! ## Proofs: enforce -/

/-- Tier 3 exactly when every point is settled: every period in the receipt is settled (see `settled_period_exact`), no clock is unclear, `step_date` is not in a long closure (unless the 12 years are over), it is clear whether the debtor's insolvency matters, the judgment was not
registered from outside Hong Kong, and the receipt does not rest on the 12 years being over for a writ. -/
theorem enforce_tier_honesty (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (h : evalEnforce cal inp = .ok r) :
    tierFor r.unsure = .tier3Lean4Proved ↔
      r.stepClosure? = none ∧ inp.outside = false ∧ inp.insolvency ≠ .unclear ∧ r.twelve.unsure = false ∧
      (∀ p, r.order? = some p → p.unsure = false) ∧ (∀ p, r.free? = some p → p.unsure = false) ∧
      (∀ c ∈ r.clocks, c.1.status? ≠ some .unclear) ∧
      (inp.method.isWrit = true → r.twelve.status? ≠ some .over) := by
  rw [enforce_eq h]
  unfold enforceCore isUnclear
  dsimp only
  generalize inp.freePeriod? cal = f
  generalize inp.clocks cal = l
  generalize inp.order? cal = o
  generalize inp.twelve cal = t
  generalize closureOn? cal inp.step? t = q
  generalize inp.insolvency = a
  cases q <;> cases inp.outside <;> cases inp.method.isWrit <;> cases o <;> cases f <;> cases a <;> simp [tierFor, and_assoc]

/-- For a writ that needs leave only after 6 years: the dates in `without_leave`, compared as calendar dates. The writ surely needs no leave on the
days before the sixth anniversary of the judgment. The anniversary itself is the only day that is not settled. -/
theorem six_years_end_the_day_before_the_anniversary (cal : Calendar) (inp : EnforceInput) (r : EnforceResult)
    (h : evalEnforce cal inp = .ok r) (hm : inp.method = .moneyWrit ∨ inp.method = .deliveryWrit ∨ inp.method = .possessionMortgage)
    (hf : inp.fixedRules = []) (hv : ValidDate inp.judgment) :
    ∃ p, r.free? = some p ∧ p.sure = p.finish.day ∧ p.overAfter = p.finish.later ∧ ∀ day : YMD, ValidDate day →
      (toDayNum day ≤ p.finish.day ↔ day.toKey < inp.judgment.toKey + 60000) ∧
      (toDayNum day ≤ p.finish.later → day.toKey ≤ inp.judgment.toKey + 60000) := by
  rw [enforce_eq h]
  have hw : inp.method.isWrit = true := by rcases hm with hm | hm | hm <;> rw [hm] <;> rfl
  have hs : (inp.method == .possessionSummary) = false := by rcases hm with hm | hm | hm <;> rw [hm] <;> rfl
  refine ⟨inp.six cal, ?_, rfl, rfl, fun day hd => ?_⟩
  · unfold enforceCore EnforceInput.freePeriod? EnforceInput.clocks
    rw [hf, hw, hs]
    rfl
  · have := covered_exactly inp.judgment day 6 hv hd
    refine ⟨this.1, fun hl => ?_⟩
    have := this.2.mp hl
    omega

private theorem add_months_exact (d : YMD) (n : Nat) (h : ValidDate d) :
    ValidDate (addMonths d n) ∧ (addMonths d n).year * 12 + (addMonths d n).month = d.year * 12 + d.month + n ∧
    ((addMonths d n).day = d.day ∨ ((addMonths d n).day < d.day ∧ (addMonths d n).day = daysInMonth (addMonths d n).year (addMonths d n).month)) := by
  obtain ⟨hy, hm1, hm2, hd1, _⟩ := h
  unfold addMonths ValidDate
  dsimp only
  generalize hi : d.year * 12 + (d.month - 1) + n = i
  have hpos : 1 ≤ daysInMonth (i / 12) (i % 12 + 1) := by
    have : i % 12 = 0 ∨ i % 12 = 1 ∨ i % 12 = 2 ∨ i % 12 = 3 ∨ i % 12 = 4 ∨ i % 12 = 5 ∨ i % 12 = 6 ∨ i % 12 = 7 ∨ i % 12 = 8 ∨ i % 12 = 9 ∨
        i % 12 = 10 ∨ i % 12 = 11 := by omega
    rcases this with h | h | h | h | h | h | h | h | h | h | h | h <;> rw [h] <;> simp only [daysInMonth] <;> first | omega | (split <;> omega)
  refine ⟨⟨by omega, by omega, by omega, by omega, by omega⟩, by omega, by omega⟩

/-- For a possession order under O. 113: the writ surely needs no leave up to the same day of the month 3 months after the order, or the last day of
that month if it is shorter. -/
theorem three_months_for_summary_possession (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (h : evalEnforce cal inp = .ok r)
    (hm : inp.method = .possessionSummary) (hf : inp.fixedRules = []) (hv : ValidDate inp.judgment) :
    ∃ p last, r.free? = some p ∧ p.finish = { day := toDayNum last, later := toDayNum last } ∧ ValidDate last ∧
      last.year * 12 + last.month = inp.judgment.year * 12 + inp.judgment.month + 3 ∧
      (last.day = inp.judgment.day ∨ (last.day < inp.judgment.day ∧ last.day = daysInMonth last.year last.month)) := by
  rw [enforce_eq h]
  obtain ⟨h1, h2, h3⟩ := add_months_exact inp.judgment 3 hv
  refine ⟨inp.three cal, addMonths inp.judgment 3, ?_, rfl, h1, h2, h3⟩
  unfold enforceCore EnforceInput.freePeriod? EnforceInput.clocks
  rw [hf, hm]
  rfl

/-- Leave to issue a writ lasts up to and including the same date a year after the order, or 28 February for an order of 29 February. Compared as
calendar dates. -/
theorem a_leave_order_lasts_a_year (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (given : YMD) (h : evalEnforce cal inp = .ok r)
    (hg : inp.leaveOrder? = some given) (hv : ValidDate given) :
    ∃ p, r.order? = some p ∧ p.finish.day = p.finish.later ∧ ∀ day : YMD, ValidDate day →
      (toDayNum day ≤ p.finish.day ↔
        day.toKey ≤ given.toKey + 10000 - (if given.month = 2 ∧ given.day = 29 ∧ isLeapYear (given.year + 1) = false then 1 else 0)) := by
  rw [enforce_eq h]
  have he : yearsEnd given 1 = _ := (years_end_day given 1).2.2
  refine ⟨periodOf cal (yearsEnd given 1) inp.step? true, ?_, ?_, fun day hd => ?_⟩
  · unfold enforceCore EnforceInput.order?
    rw [hg]
    rfl
  · show (yearsEnd given 1).day = (yearsEnd given 1).later
    rw [he]
  · have c2 := (covered_exactly given day 1 hv hd).2
    rw [(years_end_day given 1).1] at c2
    show toDayNum day ≤ (yearsEnd given 1).day ↔ _
    rw [he]
    exact c2

/-- Leave under O. 45, 46 and 113 on a day: always, if one of the fixed reasons applies. Otherwise no while the first clock surely runs, and yes
once it is over on every view. -/
theorem leave_needed_exact (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (day : YMD)
    (h : evalEnforce cal inp = .ok r) (hs : inp.step? = some day) :
    (inp.fixedRules ≠ [] → r.needed? = some .yes ∧ r.free? = none) ∧
    (inp.fixedRules = [] → inp.method.isWrit = true → inp.insolvency = .no → ∃ p, r.free? = some p ∧
      (r.needed? = some .no ↔ toDayNum day ≤ p.sure) ∧
      (r.needed? = some .yes ↔ p.sure < toDayNum day ∧ p.overAfter < toDayNum day)) := by
  rw [enforce_eq h]
  constructor
  · intro hf
    show inp.needed? cal = some .yes ∧ inp.freePeriod? cal = none
    have he : inp.fixedRules.isEmpty = false := by cases hx : inp.fixedRules with | nil => exact absurd hx hf | cons a l => rfl
    unfold EnforceInput.needed? EnforceInput.byRules? EnforceInput.freePeriod?
    rw [he]
    simp
  · intro hf hw hi
    have hfree : ∃ e c, inp.freePeriod? cal = some (periodOf cal e (some day) c) := by
      unfold EnforceInput.freePeriod? EnforceInput.clocks EnforceInput.six EnforceInput.three
      rw [hf, hw, hs]
      cases (inp.method == .possessionSummary)
      · exact ⟨_, _, rfl⟩
      · exact ⟨_, _, rfl⟩
    obtain ⟨e, c, hfree⟩ := hfree
    have hneed : inp.needed? cal = (periodOf cal e (some day) c).status?.map Answer.ofStatus := by
      unfold EnforceInput.needed? EnforceInput.byRules?
      rw [hfree, hf, hi]
      rfl
    obtain ⟨_, _, h1, _, h3⟩ := status_is_exact cal e day c
    refine ⟨periodOf cal e (some day) c, hfree, ?_⟩
    show (inp.needed? cal = some .no ↔ _) ∧ (inp.needed? cal = some .yes ↔ _)
    rw [hneed, ← h1, ← h3]
    generalize periodOf cal e (some day) c = p
    cases hp : p.status? with
    | none => simp
    | some s => cases s <;> simp [Answer.ofStatus]

private theorem rules_of_a_clock (cal : Calendar) (inp : EnforceInput) (p : Period) (name : String) (hm : (p, name) ∈ inp.clocks cal)
    (hp : p.status? = some .over) : name ∈ inp.rules cal := by
  have hl : ∀ b, inp.listed p b = true := by intro b; unfold EnforceInput.listed; rw [hp]; simp
  unfold EnforceInput.rules
  apply List.mem_append_right
  cases hc : inp.clocks cal with
  | nil => rw [hc] at hm; cases hm
  | cons c rest =>
    rw [hc] at hm
    dsimp only
    refine List.mem_map.mpr ⟨(p, name), ?_, rfl⟩
    rcases List.mem_cons.mp hm with he | he
    · subst he
      rw [hl true]
      exact List.mem_append_left _ (List.mem_cons_self ..)
    · exact List.mem_append_right _ (List.mem_filter.mpr ⟨he, hl false⟩)

/-- Once 6 years have passed since the judgment, by the calendar, the receipt for any writ lists O. 46 r. 2(1)(a), even if leave is also needed for
another reason. The application must then explain the delay. -/
theorem the_six_year_rule_is_always_listed (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (day : YMD)
    (h : evalEnforce cal inp = .ok r) (hs : inp.step? = some day) (hw : inp.method.isWrit = true) (hv : ValidDate inp.judgment)
    (hd : ValidDate day) (hk : inp.judgment.toKey + 60000 < day.toKey) : "O. 46 r. 2(1)(a)" ∈ r.rules := by
  rw [enforce_eq h]
  have hc := covered_exactly inp.judgment day 6 hv hd
  have h1 : (yearsEnd inp.judgment 6 true).later < toDayNum day := by
    apply Decidable.byContradiction
    intro hn
    have := hc.2.mp (by omega)
    omega
  have h2 : (yearsEnd inp.judgment 6 true).day < toDayNum day := by
    apply Decidable.byContradiction
    intro hn
    have := hc.1.mp (by omega)
    omega
  refine rules_of_a_clock cal inp (inp.six cal) sixYearRule ?_ ?_
  · unfold EnforceInput.clocks
    rw [hw]
    exact List.mem_append_right _ (List.mem_cons_self ..)
  · show (periodOf cal (yearsEnd inp.judgment 6 true) inp.step? false).status? = some .over
    rw [hs]
    exact ((status_is_exact cal (yearsEnd inp.judgment 6 true) day false).2.2.2.2).mpr ⟨h2, h1⟩

/-- In the same way, once the 3 months for a possession order under O. 113 are over on every view, O. 113 r. 7(1) is always listed. -/
theorem the_three_month_rule_is_always_listed (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (day : YMD)
    (h : evalEnforce cal inp = .ok r) (hs : inp.step? = some day) (hm : inp.method = .possessionSummary)
    (hk : ∀ last, last = toDayNum (addMonths inp.judgment 3) → last < toDayNum day ∧ cal.possibleEnd { day := last, later := last } < toDayNum day) :
    "O. 113 r. 7(1)" ∈ r.rules := by
  rw [enforce_eq h]
  obtain ⟨k1, k2⟩ := hk _ rfl
  refine rules_of_a_clock cal inp (inp.three cal) threeMonthRule ?_ ?_
  · unfold EnforceInput.clocks
    rw [hm]
    exact List.mem_append_left _ (List.mem_cons_self ..)
  · unfold EnforceInput.three
    rw [hs]
    refine ((status_is_exact cal _ day true).2.2.2.2).mpr ⟨?_, k2⟩
    exact Nat.lt_of_le_of_lt (safe_day_exact cal _ (some day) true).1 k1

/-- Waiting never takes away the need for leave. -/
theorem waiting_never_removes_the_need_for_leave (cal : Calendar) (inp : EnforceInput) (day later : YMD) (r₁ r₂ : EnforceResult)
    (h₁ : evalEnforce cal { inp with step? := some day } = .ok r₁) (h₂ : evalEnforce cal { inp with step? := some later } = .ok r₂)
    (hd : toDayNum day ≤ toDayNum later) :
    ∃ a b, r₁.needed? = some a ∧ r₂.needed? = some b ∧ a.rank ≤ b.rank := by
  rw [enforce_eq h₁, enforce_eq h₂]
  have key : ∀ s : Status, (Answer.ofStatus s).rank = s.rank := by intro s; cases s <;> rfl
  -- The insolvency of the debtor adds the same to both answers.
  have add : ∀ (u : Bool) (a b : Answer), a.rank ≤ b.rank → ∃ x y, (if u && some a != some Answer.yes then some Answer.unclear else some a) = some x ∧
      (if u && some b != some Answer.yes then some Answer.unclear else some b) = some y ∧ x.rank ≤ y.rank := by
    intro u a b hab
    cases u <;> cases a <;> cases b <;> simp_all [Answer.rank]
  have rules : ∀ s, ({ inp with step? := s } : EnforceInput).fixedRules = inp.fixedRules := fun _ => rfl
  have insolvent : ∀ s, ({ inp with step? := s } : EnforceInput).insolvency = inp.insolvency := fun _ => rfl
  have both : ∃ a b, ({ inp with step? := some day } : EnforceInput).byRules? cal = some a ∧
      ({ inp with step? := some later } : EnforceInput).byRules? cal = some b ∧ a.rank ≤ b.rank := by
    unfold EnforceInput.byRules? EnforceInput.freePeriod? EnforceInput.clocks EnforceInput.six EnforceInput.three
    dsimp only
    rw [rules (some day), rules (some later)]
    cases inp.fixedRules with
    | cons a l => exact ⟨_, _, rfl, rfl, Nat.le_refl _⟩
    | nil =>
      cases inp.method.isWrit with
      | false => exact ⟨_, _, rfl, rfl, Nat.le_refl _⟩
      | true =>
        cases (inp.method == .possessionSummary)
        · exact ⟨Answer.ofStatus (statusOn _ _ (toDayNum day)), Answer.ofStatus (statusOn _ _ (toDayNum later)), rfl, rfl,
            by rw [key, key]; exact status_waits _ _ _ _ hd⟩
        · exact ⟨Answer.ofStatus (statusOn _ _ (toDayNum day)), Answer.ofStatus (statusOn _ _ (toDayNum later)), rfl, rfl,
            by rw [key, key]; exact status_waits _ _ _ _ hd⟩
  obtain ⟨a, b, ha, hb, hab⟩ := both
  show ∃ x y, ({ inp with step? := some day } : EnforceInput).needed? cal = some x ∧ ({ inp with step? := some later } : EnforceInput).needed? cal = some y ∧ _
  unfold EnforceInput.needed?
  rw [ha, hb, insolvent, insolvent]
  exact add _ a b hab

/-- What insolvency adds, whatever the date: every method needs leave after a winding-up order or under an interim order. Against a bankrupt every
method for money does, a mortgagee does not for that reason, and for the other writs the answer is never a plain no. A pending petition adds nothing. -/
theorem insolvency_exact (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (h : evalEnforce cal inp = .ok r) :
    (inp.debtor? = some .windingUp → r.needed? = some .yes ∧ "Cap. 32 s. 186(1)" ∈ r.rules) ∧
    (inp.debtor? = some .interimOrder → r.needed? = some .yes ∧ "Cap. 6 s. 20(2)(b)" ∈ r.rules) ∧
    (inp.debtor? = some .bankrupt → inp.method.forMoney = true → r.needed? = some .yes ∧ "Cap. 6 s. 12(1)" ∈ r.rules) ∧
    (inp.debtor? = some .bankrupt → inp.method.forMoney = false → inp.method ≠ .possessionMortgage →
      (r.needed? = some .yes ∨ r.needed? = some .unclear) ∧ tierFor r.unsure = .tier1OfficialVectors ∧ "Cap. 6 s. 12(1)" ∈ r.rules) ∧
    ((inp.debtor? = some .petitionPending ∨ (inp.debtor? = some .bankrupt ∧ inp.method = .possessionMortgage)) → ∀ r₀,
      evalEnforce cal { inp with debtor? := none } = .ok r₀ → r.needed? = r₀.needed? ∧ r.rules = r₀.rules) := by
  rw [enforce_eq h]
  have sure : ∀ rule, inp.insolvencyRules .yes = [rule] → inp.needed? cal = some .yes ∧ rule ∈ inp.rules cal := by
    intro rule hr
    have hm : rule ∈ inp.fixedRules := by
      unfold EnforceInput.fixedRules
      rw [hr]
      exact List.mem_append_right _ (List.mem_cons_self ..)
    have he : inp.fixedRules.isEmpty = false := by cases hx : inp.fixedRules with | nil => rw [hx] at hm; cases hm | cons a l => rfl
    refine ⟨?_, List.mem_append_left _ (List.mem_append_left _ hm)⟩
    unfold EnforceInput.needed? EnforceInput.byRules?
    rw [he]
    simp
  have money : inp.method.forMoney = true → (inp.method == .possessionMortgage) = false := by cases inp.method <;> simp [Method.forMoney]
  refine ⟨fun hd => sure _ ?_, fun hd => sure _ ?_, fun hd hm => sure _ ?_, fun hd hm hp => ?_, fun hd r₀ h₀ => ?_⟩
  · unfold EnforceInput.insolvencyRules EnforceInput.insolvency; rw [hd]; rfl
  · unfold EnforceInput.insolvencyRules EnforceInput.insolvency; rw [hd]; rfl
  · unfold EnforceInput.insolvencyRules EnforceInput.insolvency; rw [hd]; simp only [money hm, hm]; rfl
  · have hp : (inp.method == .possessionMortgage) = false := by simpa using hp
    have hi : inp.insolvency = .unclear := by unfold EnforceInput.insolvency; rw [hd]; simp only [hp, hm]; rfl
    refine ⟨?_, ?_, ?_⟩
    · show inp.needed? cal = some .yes ∨ inp.needed? cal = some .unclear
      unfold EnforceInput.needed?
      rw [hi]
      by_cases hb : inp.byRules? cal = some .yes
      · left; rw [hb]; rfl
      · right; simp [hb]
    · unfold enforceCore tierFor
      dsimp only
      rw [hi]
      simp
    · show "Cap. 6 s. 12(1)" ∈ inp.rules cal
      refine List.mem_append_left _ (List.mem_append_right _ ?_)
      unfold EnforceInput.insolvencyRules
      rw [hi, hd]
      exact List.mem_cons_self ..
  · rw [enforce_eq h₀]
    have hi : inp.insolvency = .no := by
      unfold EnforceInput.insolvency
      rcases hd with hd | ⟨hd, hm⟩
      · rw [hd]
      · rw [hd, hm]; rfl
    have hn : ({ inp with debtor? := none } : EnforceInput).insolvency = .no := rfl
    have hf : ({ inp with debtor? := none } : EnforceInput).fixedRules = inp.fixedRules := by
      unfold EnforceInput.fixedRules EnforceInput.insolvencyRules
      rw [hi, hn]
      rfl
    have hc : ({ inp with debtor? := none } : EnforceInput).clocks cal = inp.clocks cal := rfl
    have hr : ∀ i : EnforceInput, i.insolvency = .no → i.insolvencyRules .unclear = [] := by
      intro i hi'; unfold EnforceInput.insolvencyRules; rw [hi']; rfl
    constructor
    · show inp.needed? cal = ({ inp with debtor? := none } : EnforceInput).needed? cal
      unfold EnforceInput.needed? EnforceInput.byRules? EnforceInput.freePeriod?
      rw [hf, hc, hi, hn]
    · show inp.rules cal = ({ inp with debtor? := none } : EnforceInput).rules cal
      unfold EnforceInput.rules EnforceInput.listed
      rw [hf, hc, hr _ hi, hr _ hn]

/-- Garnishee orders, charging orders and petitions are never said to need leave, unless the debtor is insolvent. -/
theorem only_writs_need_leave (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (h : evalEnforce cal inp = .ok r)
    (hw : inp.method.isWrit = false) (hi : inp.debtor? = none) : r.needed? = some .no ∧ r.rules = [] ∧ r.free? = none := by
  rw [enforce_eq h]
  unfold enforceCore EnforceInput.rules EnforceInput.needed? EnforceInput.byRules? EnforceInput.freePeriod? EnforceInput.clocks EnforceInput.fixedRules
    EnforceInput.insolvencyRules EnforceInput.insolvency
  simp [hw, hi]

/-- The 12 years run from the day the judgment became enforceable. They include that day if it is later than the judgment. They end on the same
day, or the same two possible days, as in `hk_limitation_civil_forum_eval` for a claim of type `judgment`. -/
theorem twelve_years_exact (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (h : evalEnforce cal inp = .ok r) :
    let start := inp.enforceable?.getD inp.judgment
    let later := inp.enforceable?.any (fun d => after d inp.judgment)
    r.twelve.finish.later = toDayNum (anniversary start 12) ∧ (later = false → r.twelve.finish.day = r.twelve.finish.later) ∧
    r.twelve.overAfter = cal.possibleEnd r.twelve.finish ∧
    (∀ day : YMD, later = true → ValidDate start → ValidDate day → (toDayNum day ≤ r.twelve.finish.day ↔ day.toKey < start.toKey + 120000)) ∧
    ∀ other, HKRules.Rules.Cap347.LimitationForum.evalLimitation cal
        { kind := .judgment, accrual := start, atStartOfDay := later, assessment? := inp.step? } = .ok other →
      other.clock.finish? = some r.twelve.finish := by
  rw [enforce_eq h]
  refine ⟨rfl, fun hl => ?_, rfl, fun day hl hs hd => ?_, fun other ho => ?_⟩
  · show (yearsEnd inp.starts 12 inp.later).day = (yearsEnd inp.starts 12 inp.later).later
    have : inp.later = false := hl
    rw [this]
    rfl
  · show toDayNum day ≤ (yearsEnd inp.starts 12 inp.later).day ↔ _
    have : inp.later = true := hl
    rw [this]
    exact (covered_exactly _ day 12 hs hd).1
  · have := (HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact cal _ other ho rfl (fun hk => by cases hk) rfl rfl).1
    dsimp only at this
    rw [this]
    show some (yearsEnd inp.starts 12 (inp.later && true)) = some (yearsEnd inp.starts 12 inp.later)
    rw [Bool.and_true]

private theorem back_valid (step : YMD) (n : Nat) (h : ValidDate step) (hn : n < step.year) : ValidDate (yearsBack step n) := by
  obtain ⟨_, h1, h2, h3, _⟩ := h
  unfold yearsBack
  dsimp only
  split
  · rename_i hf
    exact ⟨by dsimp only; omega, h1, h2, h3, hf⟩
  · refine ⟨by dsimp only; omega, ?_, ?_, ?_, ?_⟩
    · show 1 ≤ 3; decide
    · show 3 ≤ 12; decide
    · show 1 ≤ 1; decide
    · show 1 ≤ 31; decide

/-- Interest that fell due on a day can be claimed exactly if the step is taken by the same date 6 years after that day. So the interest goes back
to `interest_from` and no further. -/
theorem interest_goes_back_exactly_six_years (cal : Calendar) (inp : EnforceInput) (r : EnforceResult) (step start : YMD)
    (h : evalEnforce cal inp = .ok r) (hs : inp.step? = some step) (hi : r.interestFrom? = some start) (hv : ValidDate step)
    (hy : 6 < step.year) (day : YMD) (hd : ValidDate day) (hl : toDayNum inp.judgment ≤ toDayNum day) :
    toDayNum start ≤ toDayNum day ↔ toDayNum step ≤ toDayNum (anniversary day 6) := by
  have key : toDayNum (yearsBack step 6) ≤ toDayNum day ↔ toDayNum step ≤ toDayNum (anniversary day 6) := by
    rw [(day_numbers_keep_the_order _ _ (back_valid step 6 hv hy) hd).2, (day_numbers_keep_the_order _ _ hv (anniversary_valid day 6 hd)).2]
    have hk := anniversary_key day 6 hd
    have hs1 := day_small hv
    have hd1 := day_small hd
    obtain ⟨_, _, _, _, hs2⟩ := hv
    obtain ⟨_, _, _, _, hd2⟩ := hd
    have hfeb : day.month ≠ 2 ∨ day.day ≤ 29 := by
      by_cases hm : day.month = 2
      · right
        rw [hm] at hd2
        simp only [daysInMonth] at hd2
        split at hd2 <;> omega
      · exact Or.inl hm
    unfold yearsBack
    dsimp only
    split
    · unfold Lost at hk
      split at hk
      · rename_i hf hx
        obtain ⟨hx1, hx2, hx3⟩ := hx
        have : ¬ (step.year = day.year + 6 ∧ step.month = 2 ∧ step.day = 29) := by
          rintro ⟨e1, e2, e3⟩
          rw [e1, e2, e3] at hs2
          simp only [daysInMonth, hx3] at hs2
          exact absurd hs2 (by decide)
        unfold YMD.toKey at hk ⊢
        dsimp only
        omega
      · unfold YMD.toKey at hk ⊢
        dsimp only
        omega
    · rename_i hf
      rcases feb_or_fits (y' := step.year - 6) hs1.1 hs1.2.1 hs2 with h' | ⟨h1, h2, h3⟩
      · exact absurd h' hf
      · have : ¬ (day.year = step.year - 6 ∧ day.month = 2 ∧ day.day = 29) := by
          rintro ⟨e1, e2, e3⟩
          rw [e1, e2, e3] at hd2
          simp only [daysInMonth, h3] at hd2
          exact absurd hd2 (by decide)
        have hx : Lost day 6 → day.year ≠ step.year - 6 := by
          rintro ⟨e2, e3, _⟩ e1
          exact this ⟨e1, e2, e3⟩
        by_cases hq : Lost day 6
        · have := hx hq
          simp only [hq, ↓reduceIte] at hk
          obtain ⟨q1, q2, _⟩ := hq
          unfold YMD.toKey at hk ⊢
          dsimp only
          omega
        · simp only [hq, ↓reduceIte] at hk
          unfold YMD.toKey at hk ⊢
          dsimp only
          omega
  rw [enforce_eq h] at hi
  unfold enforceCore EnforceInput.interestFrom? at hi
  dsimp only at hi
  rw [hs] at hi
  dsimp only at hi
  split at hi
  · cases hi
    rw [← key]
    unfold after interestYears
    by_cases hb : toDayNum inp.judgment < toDayNum (yearsBack step 6)
    · simp [hb]
    · simp only [hb, decide_false, Bool.false_eq_true, ↓reduceIte]
      constructor <;> intro _ <;> omega
  · cases hi

/-! ## Proofs: writ -/

/-- Tier 3 exactly when the time to apply for an extension is settled (see `settled_period_exact`), or has not started to run, and
`check_date` is not in a long closure while that time may still run. -/
theorem writ_tier_honesty (cal : Calendar) (inp : WritInput) (r : WritResult) (h : evalWrit cal inp = .ok r) :
    tierFor r.unsure = .tier3Lean4Proved ↔ r.checkClosure? = none ∧ ∀ p, r.extension? = some p → p.unsure = false := by
  rw [writ_eq h]
  unfold WritResult.unsure
  cases (writCore cal inp).extension? <;> cases (writCore cal inp).checkClosure? <;> simp [tierFor]

/-- A writ that was never extended is valid on exactly the days before the same date a year after its issue, compared as calendar dates. -/
theorem a_writ_lasts_twelve_months_from_its_own_day (cal : Calendar) (inp : WritInput) (r : WritResult) (h : evalWrit cal inp = .ok r)
    (ho : inp.orders = []) (hs : inp.summons? = none) (hv : ValidDate inp.issued) :
    ∃ u, r.until? = some u ∧ ∀ day : YMD, ValidDate day → (toDayNum day ≤ u ↔ day.toKey < inp.issued.toKey + 10000) := by
  rw [writ_eq h]
  refine ⟨runsTo inp.issued, ?_, fun day hd => (covered_exactly inp.issued day 1 hv hd).1⟩
  unfold writCore WritInput.until? WritInput.second? WritInput.first WritInput.before WritInput.afterwards
  dsimp only
  rw [hs, ho]
  rfl

private theorem runs_to_keeps_the_order (a b : YMD) (ha : ValidDate a) (hb : ValidDate b) (h : toDayNum a ≤ toDayNum b) : runsTo a ≤ runsTo b := by
  have ho := anniversary_keeps_the_order a b 1 ha hb h
  have hk := (day_numbers_keep_the_order a b ha hb).2.mp h
  have hs := (day_numbers_keep_the_order _ _ (anniversary_valid a 1 ha) (anniversary_valid b 1 hb)).1
  have hka := anniversary_key a 1 ha
  have hkb := anniversary_key b 1 hb
  have h1 : runsTo a = _ := (years_end_day a 1).2.1
  have h2 : runsTo b = _ := (years_end_day b 1).2.1
  rw [h1, h2]
  by_cases hla : Lost a 1 <;> by_cases hlb : Lost b 1 <;> simp only [hla, hlb, ↓reduceIte] at hka hkb ⊢ <;> omega

private theorem extend_append (u : Nat) (l : List YMD) (o : YMD) : extend u (l ++ [o]) = max (extend u l) (runsTo o) := by
  unfold extend
  rw [List.foldl_append]
  rfl

private theorem extend_within (u m : Nat) (l : List YMD) (hu : u ≤ m) (hl : ∀ o ∈ l, runsTo o ≤ m) : extend u l ≤ m := by
  induction l generalizing u with
  | nil => exact hu
  | cons o rest ih =>
    exact ih (max u (runsTo o)) (Nat.max_le.mpr ⟨hu, hl o (List.mem_cons_self ..)⟩) (fun x hx => hl x (List.mem_cons_of_mem _ hx))

/-- With extensions, the writ lasts exactly 12 months from the last order, whatever the earlier dates. -/
theorem an_extension_runs_from_its_order (cal : Calendar) (inp : WritInput) (r : WritResult) (front : List YMD) (last : YMD)
    (h : evalWrit cal inp = .ok r) (ho : inp.orders = front ++ [last]) (hs : inp.summons? = none) (hv : ∀ d ∈ last :: inp.issued :: front, ValidDate d)
    (hl : ∀ d ∈ inp.issued :: front, toDayNum d ≤ toDayNum last) :
    ∃ u, r.until? = some u ∧ ∀ day : YMD, ValidDate day → (toDayNum day ≤ u ↔ day.toKey < last.toKey + 10000) := by
  rw [writ_eq h]
  have hlast := hv last (List.mem_cons_self ..)
  have small : ∀ d ∈ inp.issued :: front, runsTo d ≤ runsTo last := fun d hd =>
    runs_to_keeps_the_order d last (hv d (List.mem_cons_of_mem _ hd)) hlast (hl d hd)
  have hu : extend (runsTo inp.issued) inp.orders = runsTo last := by
    rw [ho, extend_append]
    exact Nat.max_eq_right (extend_within _ _ _ (small _ (List.mem_cons_self ..)) (fun o hx => small o (List.mem_cons_of_mem _ hx)))
  refine ⟨runsTo last, ?_, fun day hd => (covered_exactly last day 1 hlast hd).1⟩
  unfold writCore WritInput.until? WritInput.second? WritInput.first WritInput.before WritInput.afterwards
  dsimp only
  rw [hs]
  dsimp only [Option.map_some]
  rw [hu]
  rfl

private theorem extend_covers (u x : Nat) (l : List YMD) : x ≤ extend u l ↔ x ≤ u ∨ ∃ o ∈ l, x ≤ runsTo o := by
  induction l generalizing u with
  | nil => simp [extend]
  | cons o rest ih =>
    show x ≤ extend (max u (runsTo o)) rest ↔ _
    rw [ih]
    simp only [List.mem_cons, exists_eq_or_imp]
    rw [show x ≤ max u (runsTo o) ↔ x ≤ u ∨ x ≤ runsTo o by omega]
    exact or_assoc

/-- Exactly when a writ is valid, with any extensions and interpleader proceedings that have ended: on the days in the 12 months from the issue or
from an order, each counted from its own day, and up to the same date a year after the proceedings ended. -/
theorem a_writ_is_valid_on_exactly_these_days (cal : Calendar) (inp : WritInput) (r : WritResult) (h : evalWrit cal inp = .ok r)
    (hv : ∀ d ∈ inp.issued :: inp.orders, ValidDate d) (hs : ∀ s, inp.summons? = some s → ValidDate s) (he : ∀ e, inp.ended? = some e → ValidDate e) :
    (r.until? = none ↔ inp.summons?.isSome = true ∧ inp.ended? = none) ∧
    ∀ u, r.until? = some u → ∀ day : YMD, ValidDate day → (toDayNum day ≤ u ↔
      day.toKey < inp.issued.toKey + 10000 ∨ (∃ o ∈ inp.orders, day.toKey < o.toKey + 10000) ∨
      ∃ e, inp.ended? = some e ∧ day.toKey ≤ e.toKey + 10000 - (if e.month = 2 ∧ e.day = 29 ∧ isLeapYear (e.year + 1) = false then 1 else 0)) := by
  have hchecks : checkWrit inp = .ok () := by
    unfold evalWrit at h
    obtain ⟨u, hu, _⟩ := bind_ok.mp h
    exact hu
  rw [writ_eq h]
  have own : ∀ d day : YMD, ValidDate d → ValidDate day → (toDayNum day ≤ runsTo d ↔ day.toKey < d.toKey + 10000) :=
    fun d day hd hday => (covered_exactly d day 1 hd hday).1
  have vi := hv inp.issued (List.mem_cons_self ..)
  have vo : ∀ o ∈ inp.orders, ValidDate o := fun o ho => hv o (List.mem_cons_of_mem _ ho)
  show (inp.until? = none ↔ _) ∧ ∀ u, inp.until? = some u → _
  unfold WritInput.until? WritInput.second? WritInput.first WritInput.before WritInput.afterwards
  cases hsum : inp.summons? with
  | none =>
    have hend : inp.ended? = none := by
      unfold checkWrit at hchecks
      obtain ⟨_, h1, _⟩ := bind_ok.mp hchecks
      rw [hsum] at h1
      cases hx : inp.ended? with
      | none => rfl
      | some e => rw [hx] at h1; exact absurd h1 (by unfold require; simp)
    refine ⟨by simp, fun u hu day hd => ?_⟩
    cases hu
    show toDayNum day ≤ extend (extend (runsTo inp.issued) inp.orders) [] ↔ _
    show toDayNum day ≤ extend (runsTo inp.issued) inp.orders ↔ _
    rw [extend_covers, own _ _ vi hd, hend]
    constructor
    · rintro (h | ⟨o, ho, h⟩)
      · exact Or.inl h
      · exact Or.inr (Or.inl ⟨o, ho, (own o day (vo o ho) hd).mp h⟩)
    · rintro (h | ⟨o, ho, h⟩ | ⟨e, he, _⟩)
      · exact Or.inl h
      · exact Or.inr ⟨o, ho, (own o day (vo o ho) hd).mpr h⟩
      · cases he
  | some s =>
    cases hend : inp.ended? with
    | none => exact ⟨by simp, fun u hu => by cases hu⟩
    | some e =>
      have vs := hs s hsum
      have ve := he e hend
      -- The checks: issue ≤ summons ≤ end of the proceedings.
      have order : toDayNum inp.issued ≤ toDayNum s ∧ toDayNum s ≤ toDayNum e := by
        unfold checkWrit at hchecks
        obtain ⟨_, _, h2⟩ := bind_ok.mp hchecks
        obtain ⟨_, _, h3⟩ := bind_ok.mp h2
        obtain ⟨_, h4, h5⟩ := bind_ok.mp h3
        obtain ⟨_, h6, _⟩ := bind_ok.mp h5
        rw [hsum] at h4 h6
        rw [hend] at h6
        unfold notBefore require after at h4 h6
        dsimp only at h4 h6
        constructor
        · apply Decidable.byContradiction; intro hn; rw [ite_eq_right (by simp; omega)] at h4; cases h4
        · apply Decidable.byContradiction; intro hn; rw [ite_eq_right (by simp; omega)] at h6; cases h6
      have hend' := covered_exactly e
      have ends : ∀ day, ValidDate day → (toDayNum day ≤ (yearsEnd e writYears).day ↔ day.toKey ≤ e.toKey + 1 * 10000 - (if Lost e 1 then 1 else 0)) := by
        intro day hd
        have h1 := (hend' day 1 ve hd).2
        obtain ⟨y1, _, y3⟩ := years_end_day e 1
        show toDayNum day ≤ (yearsEnd e 1).day ↔ _
        rw [y3]
        rw [y1] at h1
        exact h1
      have small : ∀ d, ValidDate d → toDayNum d ≤ toDayNum s → ∀ day, ValidDate day → day.toKey < d.toKey + 10000 →
          toDayNum day ≤ (yearsEnd e writYears).day := by
        intro d vd hd day hday hk
        have k1 := (day_numbers_keep_the_order d e vd ve).2.mp (by omega)
        rw [ends day hday]
        split <;> omega
      refine ⟨by simp, fun u hu day hd => ?_⟩
      cases hu
      show toDayNum day ≤ extend (yearsEnd e writYears).day (inp.orders.filter (fun o => after o s)) ↔ _
      rw [extend_covers]
      constructor
      · rintro (h | ⟨o, ho, h⟩)
        · exact Or.inr (Or.inr ⟨e, rfl, (ends day hd).mp h⟩)
        · have ho := (List.mem_filter.mp ho).1
          exact Or.inr (Or.inl ⟨o, ho, (own o day (vo o ho) hd).mp h⟩)
      · rintro (h | ⟨o, ho, h⟩ | ⟨x, hx, h⟩)
        · exact Or.inl (small _ vi order.1 day hd h)
        · by_cases hx : after o s = true
          · exact Or.inr ⟨o, List.mem_filter.mpr ⟨ho, hx⟩, (own o day (vo o ho) hd).mpr h⟩
          · have : toDayNum o ≤ toDayNum s := by unfold after at hx; simp at hx; omega
            exact Or.inl (small o (vo o ho) this day hd h)
        · cases hx
          exact Or.inl ((ends day hd).mpr h)

/-- What `writ_status` says: valid up to the last day, or while interpleader proceedings go on, and run out from the next day. -/
theorem writ_status_exact (cal : Calendar) (inp : WritInput) (r : WritResult) (day : YMD) (h : evalWrit cal inp = .ok r)
    (hc : inp.check? = some day) :
    (r.until? = none → r.status? = some "valid") ∧
    ∀ u, r.until? = some u → (toDayNum day ≤ u → r.status? = some "valid") ∧ (u < toDayNum day → r.status? = some "run_out") := by
  have hi : r.input = inp := by rw [writ_eq h]; rfl
  unfold WritResult.status?
  rw [hi, hc]
  refine ⟨fun hu => by rw [hu]; rfl, fun u hu => ?_⟩
  rw [hu]
  refine ⟨fun hl => by simp [hl], fun hl => ?_⟩
  have : ¬ toDayNum day ≤ u := by omega
  simp [this]

private theorem extend_grows (u : Nat) (l : List YMD) : u ≤ extend u l := by
  induction l generalizing u with
  | nil => exact Nat.le_refl _
  | cons o rest ih => exact Nat.le_trans (Nat.le_max_left _ _) (ih (max u (runsTo o)))

/-- Another order never makes the writ end earlier, with or without interpleader proceedings. -/
theorem an_order_never_shortens_a_writ (cal : Calendar) (inp : WritInput) (o : YMD) (r₁ r₂ : WritResult) (u : Nat)
    (h₁ : evalWrit cal inp = .ok r₁) (h₂ : evalWrit cal { inp with orders := inp.orders ++ [o] } = .ok r₂) (hu : r₁.until? = some u) :
    ∃ v, r₂.until? = some v ∧ u ≤ v := by
  rw [writ_eq h₁] at hu
  rw [writ_eq h₂]
  have snoc : ∀ (a : Nat) (l : List YMD), extend a l ≤ extend a (l ++ [o]) := by
    intro a l
    rw [extend_append]
    exact Nat.le_max_left _ _
  unfold writCore WritInput.until? WritInput.second? WritInput.first WritInput.before WritInput.afterwards at hu ⊢
  dsimp only at hu ⊢
  cases hs : inp.summons? with
  | none =>
    rw [hs] at hu
    cases hu
    exact ⟨_, rfl, snoc (runsTo inp.issued) inp.orders⟩
  | some s =>
    rw [hs] at hu
    dsimp only at hu ⊢
    cases he : inp.ended? with
    | none => rw [he] at hu; cases hu
    | some e =>
      rw [he] at hu
      cases hu
      refine ⟨_, rfl, ?_⟩
      rw [List.filter_append]
      cases hx : after o s with
      | true =>
        simp only [List.filter_cons, List.filter_nil, hx, ↓reduceIte]
        exact snoc _ _
      | false =>
        simp only [List.filter_cons, List.filter_nil, hx, Bool.false_eq_true, ↓reduceIte, List.append_nil]
        exact Nat.le_refl _

/-- The safe time to apply ends the day before the writ does, and the other view allows the last day of the writ, or the next day that the court
offices are open. -/
theorem the_extension_deadline_is_before_the_writ_ends (cal : Calendar) (inp : WritInput) (r : WritResult) (h : evalWrit cal inp = .ok r) :
    (r.until? = none ↔ r.extension? = none) ∧
    ∀ u, r.until? = some u → ∃ p, r.extension? = some p ∧ p.finish = { day := u - 1, later := u } ∧ p.sure ≤ u - 1 ∧
      p.overAfter = cal.possibleEnd { day := u - 1, later := u } := by
  rw [writ_eq h]
  unfold writCore
  dsimp only
  cases inp.until? with
  | none => simp
  | some u =>
    refine ⟨by simp, fun v hv => ?_⟩
    cases hv
    exact ⟨_, rfl, rfl, (safe_day_exact cal { day := u - 1, later := u } inp.check? true).1, rfl⟩

/-! ## Proofs: service -/

/-- The days from `a` up to, but not including, a later day on which the court is open. -/
def openDays (cal : Calendar) (a : Nat) : Nat → Nat
  | 0 => 0
  | b + 1 => openDays cal a b + (if a ≤ b ∧ cal.closed b = false then 1 else 0)

private theorem open_days_split (cal : Calendar) (a m z : Nat) (h1 : a ≤ m) (h2 : m ≤ z) :
    openDays cal a z = openDays cal a m + openDays cal m z := by
  induction z with
  | zero => obtain rfl : m = 0 := by omega
            simp [openDays]
  | succ n ih =>
    by_cases h : m = n + 1
    · subst h
      have : ∀ b, b ≤ n + 1 → openDays cal (n + 1) b = 0 := by
        intro b
        induction b with
        | zero => intro _; rfl
        | succ k ihk => intro hk; unfold openDays; rw [ihk (by omega)]; simp; omega
      rw [this _ (Nat.le_refl _)]
      rfl
    · have := ih (by omega)
      simp only [openDays]
      rw [this]
      by_cases hc : cal.closed n = false <;> simp [hc, show a ≤ n by omega, show m ≤ n by omega] <;> omega

private theorem open_days_none (cal : Calendar) (a b : Nat) (h : ∀ d, a ≤ d → d < b → cal.closed d = true) : openDays cal a b = 0 := by
  induction b with
  | zero => rfl
  | succ n ih =>
    unfold openDays
    rw [ih (fun d h1 h2 => h d h1 (by omega))]
    by_cases hn : a ≤ n
    · simp [h n hn (by omega)]
    · simp [hn]

private theorem open_days_from_open (cal : Calendar) (a b : Nat) (ho : cal.closed a = false) (hab : a < b) :
    openDays cal a b = 1 + openDays cal (a + 1) b := by
  rw [open_days_split cal a (a + 1) b (by omega) hab]
  have : openDays cal a (a + 1) = 1 := by
    have h0 := open_days_none cal a a (fun d h1 h2 => by omega)
    simp only [openDays]
    rw [h0]
    simp [ho]
  rw [this]

private theorem count_back_not_later (cal : Calendar) (n z : Nat) : countBack cal n z ≤ z := by
  induction n generalizing z with
  | zero => exact Nat.le_refl _
  | succ n ih =>
    have h1 := ih (cal.lastOpen (z - 1))
    have h2 := last_open_not_later cal (z - 1)
    show countBack cal n (cal.lastOpen (z - 1)) ≤ z
    omega

/-- Counting back `n` days from `z` finds an open day with exactly `n` open days from it up to the day before `z`. The holidays on file are dates, so
none is before day 7. -/
theorem counting_back_is_exact (cal : Calendar) (n z : Nat) (hh : ∀ h ∈ cal.holidays, 7 ≤ h) (hb : 7 ≤ countBack cal (n + 1) z) :
    countBack cal (n + 1) z < z ∧ cal.closed (countBack cal (n + 1) z) = false ∧ openDays cal (countBack cal (n + 1) z) z = n + 1 := by
  induction n generalizing z with
  | zero =>
    have hb' : 7 ≤ cal.lastOpen (z - 1) := hb
    have hle := last_open_not_later cal (z - 1)
    obtain ⟨_, h2, h3⟩ := last_open_day_exact cal (z - 1) hh (by omega)
    show cal.lastOpen (z - 1) < z ∧ cal.closed (cal.lastOpen (z - 1)) = false ∧ openDays cal (cal.lastOpen (z - 1)) z = 1
    refine ⟨by omega, h2, ?_⟩
    rw [open_days_from_open cal _ _ h2 (by omega), open_days_none cal _ _ (fun d h4 h5 => h3 d (by omega) (by omega))]
  | succ n ih =>
    have hb' : 7 ≤ countBack cal (n + 1) (cal.lastOpen (z - 1)) := hb
    obtain ⟨h1, h2, h3⟩ := ih (cal.lastOpen (z - 1)) hb'
    have hle := last_open_not_later cal (z - 1)
    obtain ⟨_, h4, h5⟩ := last_open_day_exact cal (z - 1) hh (by omega)
    show countBack cal (n + 1) (cal.lastOpen (z - 1)) < z ∧ cal.closed (countBack cal (n + 1) (cal.lastOpen (z - 1))) = false ∧
      openDays cal (countBack cal (n + 1) (cal.lastOpen (z - 1))) z = n + 1 + 1
    refine ⟨by omega, h2, ?_⟩
    rw [open_days_split cal _ (cal.lastOpen (z - 1)) z (by omega) (by omega), h3, open_days_from_open cal (cal.lastOpen (z - 1)) z h4 (by omega),
      open_days_none cal _ _ (fun d h6 h7 => h5 d (by omega) (by omega))]

/-- Counting on `n` days from `z` finds an open day with exactly `n` open days after `z` up to and including it. -/
theorem counting_on_is_exact (cal : Calendar) (n z : Nat) :
    z < countOn cal (n + 1) z ∧ cal.closed (countOn cal (n + 1) z) = false ∧ openDays cal (z + 1) (countOn cal (n + 1) z + 1) = n + 1 := by
  have one : ∀ z, openDays cal (z + 1) (cal.nextOpen (z + 1) + 1) = 1 := by
    intro z
    obtain ⟨h1, h2, h3⟩ := next_open_day_exact cal (z + 1)
    rw [open_days_split cal _ (cal.nextOpen (z + 1)) _ h1 (by omega), open_days_none cal _ _ h3, open_days_from_open cal _ _ h2 (by omega),
      open_days_none cal _ _ (fun d h4 h5 => by omega)]
  induction n generalizing z with
  | zero =>
    obtain ⟨h1, h2, _⟩ := next_open_day_exact cal (z + 1)
    exact ⟨by show z < cal.nextOpen (z + 1); omega, h2, one z⟩
  | succ n ih =>
    obtain ⟨h1, h2, h3⟩ := ih (cal.nextOpen (z + 1))
    obtain ⟨h4, _, _⟩ := next_open_day_exact cal (z + 1)
    show z < countOn cal (n + 1) (cal.nextOpen (z + 1)) ∧ cal.closed (countOn cal (n + 1) (cal.nextOpen (z + 1))) = false ∧
      openDays cal (z + 1) (countOn cal (n + 1) (cal.nextOpen (z + 1)) + 1) = n + 1 + 1
    refine ⟨by omega, h2, ?_⟩
    rw [open_days_split cal _ (cal.nextOpen (z + 1) + 1) _ (by omega) (by omega), one z, h3]
    omega

/-- No week has more than 5 open days, because its Saturday and Sunday are closed. -/
private theorem open_days_of_a_week (cal : Calendar) (a : Nat) : openDays cal a (a + 7) ≤ 5 := by
  have weekend : ∀ z, z % 7 = 3 ∨ z % 7 = 4 → cal.closed z = true := by
    intro z hz
    unfold Calendar.closed dayOfWeek
    rcases hz with hz | hz
    · have : (z + 3) % 7 = 6 := by omega
      simp [this]
    · have : (z + 3) % 7 = 0 := by omega
      simp [this]
  have h0 := open_days_none cal a a (fun d h1 h2 => by omega)
  have one : ∀ z, (if a ≤ z ∧ cal.closed z = false then 1 else 0) ≤ 1 ∧
      ((z % 7 ≠ 3 ∧ z % 7 ≠ 4) ∨ (if a ≤ z ∧ cal.closed z = false then 1 else 0) = 0) := by
    intro z
    refine ⟨by split <;> omega, ?_⟩
    by_cases hz : z % 7 = 3 ∨ z % 7 = 4
    · right; simp [weekend z hz]
    · left; omega
  have e : openDays cal a (a + 7) = openDays cal a a
      + (if a ≤ a ∧ cal.closed a = false then 1 else 0) + (if a ≤ a + 1 ∧ cal.closed (a + 1) = false then 1 else 0)
      + (if a ≤ a + 2 ∧ cal.closed (a + 2) = false then 1 else 0) + (if a ≤ a + 3 ∧ cal.closed (a + 3) = false then 1 else 0)
      + (if a ≤ a + 4 ∧ cal.closed (a + 4) = false then 1 else 0) + (if a ≤ a + 5 ∧ cal.closed (a + 5) = false then 1 else 0)
      + (if a ≤ a + 6 ∧ cal.closed (a + 6) = false then 1 else 0) := rfl
  rw [e, h0]
  have h1 := one a
  have h2 := one (a + 1)
  have h3 := one (a + 2)
  have h4 := one (a + 3)
  have h5 := one (a + 4)
  have h6 := one (a + 5)
  have h7 := one (a + 6)
  generalize (if a ≤ a ∧ cal.closed a = false then 1 else 0) = x1 at *
  generalize (if a ≤ a + 1 ∧ cal.closed (a + 1) = false then 1 else 0) = x2 at *
  generalize (if a ≤ a + 2 ∧ cal.closed (a + 2) = false then 1 else 0) = x3 at *
  generalize (if a ≤ a + 3 ∧ cal.closed (a + 3) = false then 1 else 0) = x4 at *
  generalize (if a ≤ a + 4 ∧ cal.closed (a + 4) = false then 1 else 0) = x5 at *
  generalize (if a ≤ a + 5 ∧ cal.closed (a + 5) = false then 1 else 0) = x6 at *
  generalize (if a ≤ a + 6 ∧ cal.closed (a + 6) = false then 1 else 0) = x7 at *
  have : a % 7 = 0 ∨ a % 7 = 1 ∨ a % 7 = 2 ∨ a % 7 = 3 ∨ a % 7 = 4 ∨ a % 7 = 5 ∨ a % 7 = 6 := by omega
  rcases this with h | h | h | h | h | h | h <;> omega

/-- 11 or more open days take more than 14 days, and 16 take more than 21. -/
private theorem open_days_take_time (cal : Calendar) (a z : Nat) :
    (11 ≤ openDays cal a z → a + 14 < z) ∧ (16 ≤ openDays cal a z → a + 21 < z) := by
  have w1 := open_days_of_a_week cal a
  have w2 : openDays cal (a + 7) (a + 14) ≤ 5 := open_days_of_a_week cal (a + 7)
  have w3 : openDays cal (a + 14) (a + 21) ≤ 5 := open_days_of_a_week cal (a + 14)
  have s2 := open_days_split cal a (a + 7) (a + 14) (by omega) (by omega)
  have s3 := open_days_split cal a (a + 14) (a + 21) (by omega) (by omega)
  have small : z < a → openDays cal a z = 0 := fun h => open_days_none cal a z (fun d h1 h2 => by omega)
  constructor
  · intro h
    by_cases hz : a + 14 < z
    · exact hz
    · by_cases ha : z < a
      · rw [small ha] at h; omega
      · have := open_days_split cal a z (a + 14) (by omega) (by omega)
        omega
  · intro h
    by_cases hz : a + 21 < z
    · exact hz
    · by_cases ha : z < a
      · rw [small ha] at h; omega
      · have := open_days_split cal a z (a + 21) (by omega) (by omega)
        omega

private theorem count_back_adds (cal : Calendar) (m n z : Nat) (hh : ∀ h ∈ cal.holidays, 7 ≤ h) (hb : 7 ≤ countBack cal (m + 1) (countBack cal (n + 1) z)) :
    let w := countBack cal (m + 1) (countBack cal (n + 1) z)
    cal.closed w = false ∧ openDays cal w z = (m + 1) + (n + 1) := by
  have h0 := count_back_not_later cal (m + 1) (countBack cal (n + 1) z)
  obtain ⟨a1, a2, a3⟩ := counting_back_is_exact cal m _ hh hb
  obtain ⟨b1, _, b3⟩ := counting_back_is_exact cal n z hh (by omega)
  refine ⟨a2, ?_⟩
  rw [open_days_split cal _ (countBack cal (n + 1) z) z h0 (by omega), a3, b3]

/-- The 15 days before the hearing never decide the last day for the garnishee. The two periods of 7 days for the judgment debtor, counted without
Saturdays and holidays, always take longer, on either view of the day of service. -/
theorem fifteen_days_never_decide (cal : Calendar) (hearing : Nat) (hh : ∀ h ∈ cal.holidays, 7 ≤ h) :
    let d := serviceDays cal hearing
    (7 ≤ countBack cal 8 d.by → d.first = countBack cal 8 d.by) ∧ (7 ≤ countBack cal 7 d.other → d.otherFirst = countBack cal 7 d.other) := by
  constructor
  · intro hb
    have hb : 7 ≤ countBack cal 8 (countBack cal 8 hearing) := hb
    obtain ⟨h1, h2⟩ := count_back_adds cal 7 7 hearing hh hb
    have h3 : countBack cal 8 (countBack cal 8 hearing) + 21 < hearing := (open_days_take_time cal _ _).2 (Nat.le_of_eq h2.symm)
    show min (cal.lastOpen (hearing - 16)) (countBack cal 8 (countBack cal 8 hearing)) = countBack cal 8 (countBack cal 8 hearing)
    apply Nat.min_eq_right
    apply Decidable.byContradiction
    intro hc
    have := (last_open_day_exact cal (hearing - 16) hh (by omega)).2.2 (countBack cal 8 (countBack cal 8 hearing)) (by omega) (by omega)
    rw [h1] at this
    cases this
  · intro hb
    have hb : 7 ≤ countBack cal 7 (countBack cal 7 hearing) := hb
    have h2 : openDays cal (countBack cal 7 (countBack cal 7 hearing)) hearing = 14 := (count_back_adds cal 6 6 hearing hh hb).2
    have h3 : countBack cal 7 (countBack cal 7 hearing) + 14 < hearing := (open_days_take_time cal _ _).1 (by omega)
    show min (hearing - 15) (countBack cal 7 (countBack cal 7 hearing)) = countBack cal 7 (countBack cal 7 hearing)
    exact Nat.min_eq_right (by omega)

/-- What the dates for service leave. If the day of service does not count, `serve_by` still leaves 7 counted days before the hearing, and between the
two services, and more than 15 days for the garnishee. `serve_by_on_other_view` leaves 7 counted days only together with the day of service. -/
theorem safe_service_dates_meet_both_views (cal : Calendar) (hearing : Nat) (hh : ∀ h ∈ cal.holidays, 7 ≤ h)
    (hb : 7 ≤ countBack cal 8 (serviceDays cal hearing).by) :
    let d := serviceDays cal hearing
    openDays cal (d.by + 1) hearing = 7 ∧ openDays cal d.other hearing = 7 ∧ d.by < d.other ∧
    openDays cal (d.first + 1) d.by = 7 ∧ d.first + 16 ≤ hearing := by
  have hf := (fifteen_days_never_decide cal hearing hh).1 hb
  have hb : 7 ≤ countBack cal 8 (countBack cal 8 hearing) := hb
  have hby := count_back_not_later cal 8 (countBack cal 8 hearing)
  have back8 : ∀ z, 7 ≤ countBack cal 8 z → countBack cal 8 z < z ∧ cal.closed (countBack cal 8 z) = false ∧
      openDays cal (countBack cal 8 z) z = 8 := fun z hz => counting_back_is_exact cal 7 z hh hz
  have back7 : ∀ z, 7 ≤ countBack cal 7 z → countBack cal 7 z < z ∧ cal.closed (countBack cal 7 z) = false ∧
      openDays cal (countBack cal 7 z) z = 7 := fun z hz => counting_back_is_exact cal 6 z hh hz
  obtain ⟨a1, a2, a3⟩ := back8 hearing (by omega)
  obtain ⟨b1, b2, b3⟩ := back8 (countBack cal 8 hearing) hb
  have c2 : openDays cal (countBack cal 8 (countBack cal 8 hearing)) hearing = 16 := (count_back_adds cal 7 7 hearing hh hb).2
  have c3 : countBack cal 8 (countBack cal 8 hearing) + 21 < hearing := (open_days_take_time cal _ _).2 (Nat.le_of_eq c2.symm)
  have e : ∀ n z, countBack cal (n + 1) z = cal.lastOpen (countBack cal n z - 1) := by
    intro n
    induction n with
    | zero => intro z; rfl
    | succ n ih => intro z; exact ih (cal.lastOpen (z - 1))
  have h8 : countBack cal 8 hearing = cal.lastOpen (countBack cal 7 hearing - 1) := e 7 hearing
  have hlt := last_open_not_later cal (countBack cal 7 hearing - 1)
  obtain ⟨d1, _, d3⟩ := back7 hearing (by omega)
  have x1 := open_days_from_open cal _ _ a2 a1
  have x2 := open_days_from_open cal _ _ b2 b1
  dsimp only at hf ⊢
  rw [hf]
  show openDays cal (countBack cal 8 hearing + 1) hearing = 7 ∧ openDays cal (countBack cal 7 hearing) hearing = 7 ∧
    countBack cal 8 hearing < countBack cal 7 hearing ∧
    openDays cal (countBack cal 8 (countBack cal 8 hearing) + 1) (countBack cal 8 hearing) = 7 ∧ countBack cal 8 (countBack cal 8 hearing) + 16 ≤ hearing
  refine ⟨by omega, d3, by omega, by omega, by omega⟩

private theorem debtor_rule (z a b safe other : Nat) (st : ServiceStatus)
    (hs : st = if decide (z < a) then .tooSoon else if judge z safe other == .inTime && decide (z < b) then .unclear else judge z safe other) :
    (st = .tooSoon ↔ z < a) ∧ (st = .late ↔ a ≤ z ∧ safe < z ∧ other < z) ∧ (st = .inTime ↔ a ≤ z ∧ b ≤ z ∧ z ≤ safe) := by
  subst hs
  unfold judge
  by_cases h1 : z < a <;> by_cases h2 : z ≤ safe <;> by_cases h3 : z ≤ other <;> by_cases h4 : z < b <;> simp [h1, h2, h3, h4] <;> omega

/-- What the receipt says about a debtor who was served: too soon before the 7th open day after the garnishee's service took effect, late after the last
day on either view, and in time only if both safe days are met. Service on a closed day takes effect on the next open day. -/
theorem debtor_status_exact (cal : Calendar) (inp : ServiceInput) (r : ServiceResult) (g d : YMD) (h : evalService cal inp = .ok r)
    (hp : inp.garnishee = true) (hg : inp.onGarnishee? = some g) (hd : inp.onDebtor? = some d) :
    ∃ early safe status, early = countOn cal 7 (cal.nextOpen (toDayNum g)) ∧ safe = countOn cal 8 (cal.nextOpen (toDayNum g)) ∧
      r.status? = some status ∧ (status = .tooSoon ↔ toDayNum d < early) ∧
      (status = .late ↔ early ≤ toDayNum d ∧ r.days.by < toDayNum d ∧ r.days.other < toDayNum d) ∧
      (status = .inTime ↔ early ≤ toDayNum d ∧ safe ≤ toDayNum d ∧ toDayNum d ≤ r.days.by) := by
  rw [service_eq h]
  refine ⟨countOn cal countedDays (cal.nextOpen (toDayNum g)), countOn cal (countedDays + 1) (cal.nextOpen (toDayNum g)), _, rfl, rfl, ?_,
    debtor_rule _ _ _ _ _ _ rfl⟩
  unfold serviceCore
  rw [hp, hg, hd]
  rfl

/-- What the receipt says about the documents for a charging order: in time up to the safe day, late after the other one, and unclear between. -/
theorem documents_status_exact (cal : Calendar) (inp : ServiceInput) (r : ServiceResult) (d : YMD) (h : evalService cal inp = .ok r)
    (hp : inp.garnishee = false) (hd : inp.documents? = some d) :
    ∃ status, r.status? = some status ∧ (status = .inTime ↔ toDayNum d ≤ r.days.by) ∧
      (status = .unclear ↔ r.days.by < toDayNum d ∧ toDayNum d ≤ r.days.other) ∧
      (status = .late ↔ r.days.by < toDayNum d ∧ r.days.other < toDayNum d) := by
  rw [service_eq h]
  refine ⟨judge (toDayNum d) (serviceCore cal inp).days.by (serviceCore cal inp).days.other, ?_, ?_⟩
  · unfold serviceCore
    rw [hp, hd]
    rfl
  · generalize (serviceCore cal inp).days.by = a
    generalize (serviceCore cal inp).days.other = b
    generalize toDayNum d = z
    unfold judge
    by_cases h1 : z ≤ a <;> by_cases h2 : z ≤ b <;> simp [h1, h2] <;> omega

/-- A garnishee order needs a judgment for at least HK$1,000. -/
theorem garnishee_needs_a_thousand_dollars (cal : Calendar) (inp : ServiceInput) (r : ServiceResult) (cents : Nat) (h : evalService cal inp = .ok r)
    (ht : inp.total? = some cents) : r.largeEnough? = some true ↔ 1000 * 100 ≤ cents := by
  rw [service_eq h]
  unfold serviceCore
  dsimp only
  rw [ht]
  simp only [garnisheeMinCents, Option.map_some, Option.some.injEq]
  exact decide_eq_true_iff

/-- Tier 3 exactly when no service date falls between the two views, none is a Sunday, and the debtor can be served in time on the safe view too. -/
theorem service_tier_honesty (cal : Calendar) (inp : ServiceInput) (r : ServiceResult) (h : evalService cal inp = .ok r) :
    tierFor r.unsure = .tier3Lean4Proved ↔
      r.fifteen? ≠ some .unclear ∧ r.status? ≠ some .unclear ∧ r.onSunday = false ∧
      (r.noRoom = true ∨ ∀ s, r.start? = some s → s ≤ r.days.by) := by
  rw [service_eq h]
  have he : (serviceCore cal inp).onlyOtherView
      = (!(serviceCore cal inp).noRoom && (serviceCore cal inp).start?.any (fun s => decide ((serviceCore cal inp).days.by < s))) := rfl
  unfold ServiceResult.unsure
  rw [he]
  generalize serviceCore cal inp = r
  cases r.noRoom <;> cases r.onSunday <;> cases r.start? <;> simp [tierFor] <;> constructor <;> intro hx <;> simp_all

private theorem on_file_of_ok {cal : Calendar} {days : List Nat} {u : Unit} (h : checkOnFile cal days = .ok u) :
    ∀ z ∈ days, (fromDayNum z).year ∈ cal.coveredYears := by
  intro z hz
  unfold checkOnFile require at h
  dsimp only at h
  split at h
  · rename_i he
    by_cases hc : (fromDayNum z).year ∈ cal.coveredYears
    · exact hc
    · exfalso
      have hm : (fromDayNum z).year ∈ missingYears cal days := by
        unfold missingYears
        rw [List.mem_mergeSort, List.mem_eraseDups, List.mem_filter]
        exact ⟨List.mem_map.mpr ⟨z, hz, rfl⟩, by simpa using hc⟩
      rw [List.isEmpty_iff.mp he] at hm
      cases hm
  · cases h

/-- No receipt rests on a year whose public holidays are not on file. The hearing and the last safe day to serve the debtor or the documents fall in
years on file, and so do the last safe day to serve the garnishee and the first safe day to serve the debtor. -/
theorem service_dates_are_on_file (cal : Calendar) (inp : ServiceInput) (r : ServiceResult) (h : evalService cal inp = .ok r) :
    let onFile := fun z => (fromDayNum z).year ∈ cal.coveredYears
    onFile (toDayNum inp.hearing) ∧ onFile r.days.by ∧
    (inp.garnishee = true → onFile r.days.first ∧ ∀ s, r.start? = some s → onFile s) := by
  rw [service_eq h]
  unfold evalService at h
  obtain ⟨_, hc, _⟩ := bind_ok.mp h
  unfold checkService at hc
  obtain ⟨_, _, hc⟩ := bind_ok.mp hc
  obtain ⟨_, _, hc⟩ := bind_ok.mp hc
  obtain ⟨_, _, hc⟩ := bind_ok.mp hc
  obtain ⟨_, _, hc⟩ := bind_ok.mp hc
  obtain ⟨_, _, hc⟩ := bind_ok.mp hc
  obtain ⟨_, h1, hc⟩ := bind_ok.mp hc
  obtain ⟨_, _, hc⟩ := bind_ok.mp hc
  obtain ⟨_, h2, hc⟩ := bind_ok.mp hc
  refine ⟨on_file_of_ok h1 _ (List.mem_cons_self ..), on_file_of_ok h2 _ (List.mem_cons_self ..), fun hg => ?_⟩
  rw [ite_eq_left hg] at hc
  obtain ⟨_, h3, hc⟩ := bind_ok.mp hc
  refine ⟨on_file_of_ok h3 _ (List.mem_cons_self ..), fun s hs => ?_⟩
  rw [hs] at hc
  exact on_file_of_ok hc _ (List.mem_cons_self ..)

/-! ## Theorems cited in receipts -/

def enforceTheorems : List String := [
  "HKRules.Rules.Cap4A.JudgmentExecution.status_is_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.safe_day_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.settled_period_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.enforce_tier_honesty",
  "HKRules.Rules.Cap4A.JudgmentExecution.six_years_end_the_day_before_the_anniversary",
  "HKRules.Rules.Cap4A.JudgmentExecution.three_months_for_summary_possession",
  "HKRules.Rules.Cap4A.JudgmentExecution.a_leave_order_lasts_a_year",
  "HKRules.Rules.Cap4A.JudgmentExecution.leave_needed_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.the_six_year_rule_is_always_listed",
  "HKRules.Rules.Cap4A.JudgmentExecution.the_three_month_rule_is_always_listed",
  "HKRules.Rules.Cap4A.JudgmentExecution.waiting_never_removes_the_need_for_leave",
  "HKRules.Rules.Cap4A.JudgmentExecution.only_writs_need_leave",
  "HKRules.Rules.Cap4A.JudgmentExecution.insolvency_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.twelve_years_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.interest_goes_back_exactly_six_years"
]

def writTheorems : List String := [
  "HKRules.Rules.Cap4A.JudgmentExecution.status_is_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.safe_day_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.settled_period_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.writ_tier_honesty",
  "HKRules.Rules.Cap4A.JudgmentExecution.a_writ_lasts_twelve_months_from_its_own_day",
  "HKRules.Rules.Cap4A.JudgmentExecution.an_extension_runs_from_its_order",
  "HKRules.Rules.Cap4A.JudgmentExecution.a_writ_is_valid_on_exactly_these_days",
  "HKRules.Rules.Cap4A.JudgmentExecution.writ_status_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.an_order_never_shortens_a_writ",
  "HKRules.Rules.Cap4A.JudgmentExecution.the_extension_deadline_is_before_the_writ_ends"
]

def serviceTheorems : List String := [
  "HKRules.Rules.Cap4A.JudgmentExecution.service_tier_honesty",
  "HKRules.Rules.Cap4A.JudgmentExecution.service_dates_are_on_file",
  "HKRules.Rules.Cap4A.JudgmentExecution.counting_back_is_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.counting_on_is_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.safe_service_dates_meet_both_views",
  "HKRules.Rules.Cap4A.JudgmentExecution.fifteen_days_never_decide",
  "HKRules.Rules.Cap4A.JudgmentExecution.debtor_status_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.documents_status_exact",
  "HKRules.Rules.Cap4A.JudgmentExecution.garnishee_needs_a_thousand_dollars"
]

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

private def checkMode (mode : String) (known required : List String) (f : Fields) : Except String Unit := do
  require (f.all (fun p => ("mode" :: known).contains p.1)) s!"Unknown or inapplicable fields for {mode}."
  require (f.all (fun p => p.2.isSome)) "Omit optional fields instead of passing null."
  let missing := required.filter (fun key => (f.lookup key).isNone)
  require missing.isEmpty s!"Missing for {mode}: {String.intercalate ", " missing}."

private def onlyFor (kind : String) (fields : List String) (f : Fields) : Except String Unit :=
  let wrong := fields.filter (fun key => (f.lookup key).isSome)
  require wrong.isEmpty s!"Leave out for {kind}: {String.intercalate ", " wrong}."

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

/-- The items of a list written as `[a,b]`. `none` for anything else, and for an empty list. -/
private def items? (s : String) : Option (List String) :=
  if s.startsWith "[" && s.endsWith "]" && s != "[]" then some ((((s.drop 1).dropEnd 1).toString).splitOn ",") else none

private def readGrounds (f : Fields) : Except String (List Ground) :=
  match f.value? "leave_grounds" with
  | none => .ok []
  | some s =>
    let grounds? := (items? s).bind (fun items => items.mapM (fun item => Ground.all.find? (fun g => g.toSlug == item)))
    match grounds? with
    | some grounds => if grounds.eraseDups.length == grounds.length then .ok grounds else .error wrong
    | none => .error wrong
where
  wrong : String :=
    s!"leave_grounds must be a list of 1 to {Ground.all.length} different items from: {String.intercalate ", " (Ground.all.map Ground.toSlug)}."

private def increasing : List YMD → Bool
  | a :: b :: rest => after b a && increasing (b :: rest)
  | _ => true

private def readOrders (f : Fields) : Except String (List YMD) := do
  let field := "extension_order_dates"
  match f.value? field with
  | none => return []
  | some s =>
    let wrong := s!"{field} must be a list of 1 to {maxOrders} dates."
    let items ← match items? s with | some l => pure l | none => .error wrong
    require (decide (items.length ≤ maxOrders)) wrong
    let days ← items.mapM (fun item => readDate field item)
    require (increasing days) s!"{field} must be in order, earliest first, without repeats."
    return days

/-- A whole number as it is written out: no leading zeros, `-0` or separators. -/
private def readInt? (s : String) : Option Int := s.toInt?.filter (fun n => toString n == s)

private def readCents? (f : Fields) (field : String) : Except String (Option Nat) :=
  match f.value? field with
  | none => .ok none
  | some s =>
    match readInt? s with
    | none => .error s!"Field '{field}' must be an integer (no booleans or floats)."
    | some n =>
      if 1 ≤ n ∧ n ≤ (maxCents : Int) then .ok (some n.toNat)
      else .error s!"Field '{field}' out of range (1..{maxCents})."

private def calendarArgs (holidays years : String) : Except String Calendar := do
  let first : YMD := { year := 1900, month := 1, day := 1 }
  let days ← if holidays == "-" then pure [] else (holidays.splitOn ",").mapM (fun s => readDate "holidays" s first)
  let covered ← if years == "-" then pure [] else (years.splitOn ",").mapM (fun s =>
    match readInt? s with
    | some (.ofNat n) => Except.ok n
    | _ => .error "covered years must be integers.")
  return pinnedCalendar days covered

private def enforceFields : List String :=
  ["enforcement_by", "judgment_date", "enforceable_from", "registered_from_outside", "leave_grounds",
   "debtor_status", "leave_order_date", "step_date"]
private def writFields : List String :=
  ["issue_date", "extension_order_dates", "interpleader_summons_date", "interpleader_ended_date", "check_date"]
private def serviceFields : List String :=
  ["process", "hearing_date", "judgment_sum_cents", "garnishee_served_date", "debtor_served_date", "documents_served_date"]

private def evalEnforceCli (cal : Calendar) (f : Fields) : Except String String := do
  checkMode "enforce" enforceFields ["enforcement_by", "judgment_date"] f
  let method ← readEnum "enforcement_by" Method.all Method.toSlug ((f.value? "enforcement_by").getD "")
  if !method.isWrit then onlyFor method.toSlug ["leave_grounds", "leave_order_date"] f
  let judgment ← readDate "judgment_date" ((f.value? "judgment_date").getD "")
  let enforceable? ← readDate? f "enforceable_from"
  let leaveOrder? ← readDate? f "leave_order_date"
  let step? ← readDate? f "step_date"
  let outside ← readBool f "registered_from_outside"
  let debtor? ← match f.value? "debtor_status" with
    | none => pure none
    | some v => some <$> readEnum "debtor_status" Debtor.all Debtor.toSlug v
  let grounds ← readGrounds f
  let r ← evalEnforce cal {
    method := method, judgment := judgment, enforceable? := enforceable?, outside := outside, debtor? := debtor?,
    grounds := grounds, leaveOrder? := leaveOrder?, step? := step? }
  return enforceJson r enforceTheorems

private def evalWritCli (cal : Calendar) (f : Fields) : Except String String := do
  checkMode "writ" writFields ["issue_date"] f
  let issued ← readDate "issue_date" ((f.value? "issue_date").getD "")
  let orders ← readOrders f
  let check? ← readDate? f "check_date"
  let summons? ← readDate? f "interpleader_summons_date"
  let ended? ← readDate? f "interpleader_ended_date"
  let r ← evalWrit cal { issued := issued, orders := orders, summons? := summons?, ended? := ended?, check? := check? }
  return writJson r writTheorems

private def evalServiceCli (cal : Calendar) (f : Fields) : Except String String := do
  checkMode "service" serviceFields ["process", "hearing_date"] f
  let garnishee ← readEnum "process" [true, false] (fun g => if g then "garnishee" else "charging_order") ((f.value? "process").getD "")
  let hearing ← readDate "hearing_date" ((f.value? "hearing_date").getD "")
  if garnishee then onlyFor "garnishee" ["documents_served_date"] f
  else onlyFor "charging_order" ["judgment_sum_cents", "garnishee_served_date", "debtor_served_date"] f
  let onGarnishee? ← readDate? f "garnishee_served_date"
  let onDebtor? ← readDate? f "debtor_served_date"
  let documents? ← readDate? f "documents_served_date"
  let total? ← readCents? f "judgment_sum_cents"
  let r ← evalService cal {
    garnishee := garnishee, hearing := hearing, total? := total?, onGarnishee? := onGarnishee?, onDebtor? := onDebtor?,
    documents? := documents? }
  return serviceJson r serviceTheorems

private def evalCli : List String → Except String String
  | mode :: holidays :: years :: args => do
    let cal ← calendarArgs holidays years
    let f := readFields args
    match mode with
    | "enforce" => evalEnforceCli cal f
    | "writ" => evalWritCli cal f
    | "service" => evalServiceCli cal f
    | _ => .error "Field 'mode' must be one of ('enforce', 'writ', 'service')."
  | _ => .error "Usage: hk-rules cap4a-execution <enforce|writ|service> <holidays_csv|-> <covered_years_csv|-> <field=value>..."

private def runCli (args : List String) : IO UInt32 := do
  match evalCli args with
  | .ok body =>
    IO.println body
    return 0
  | .error err =>
    IO.println (jObj [("ok", jBool false), ("error", jStr err)])
    return 1

/-- Drop-in CLI command table auto-registered by `HKRulesRegistry`. -/
def cliCommands : List (String × (List String → IO UInt32)) := [("cap4a-execution", runCli)]

end HKRules.Rules.Cap4A.JudgmentExecution
