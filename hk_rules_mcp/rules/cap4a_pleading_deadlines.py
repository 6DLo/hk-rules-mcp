"""Civil actions in the High Court and the District Court: the last days to acknowledge service and to file and serve pleadings."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, NamedTuple

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_iso_date

PACK = "statutes"
TOOL = "hk_pleading_deadline_eval"
FACT_FILE = "facts/cap4a_pleading_deadlines.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"

TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
STEPS = ("acknowledgment", "statement_of_claim", "defence", "reply", "close_of_pleadings")
COURTS = ("high_court", "district_court")
WRIT_SERVICE = ("direct", "post_or_letter_box", "electronic")
PLEADING_SERVICE = ("by_hand", "post", "document_exchange", "electronic")
LAST_PLEADINGS = ("defence_only", "reply_or_defence_to_counterclaim")
DAY = timedelta(days=1)
SATURDAY, SUNDAY = 5, 6

_COMMON_THEOREMS = (
    "HKRules.Rules.Cap4A.PleadingDeadlines.tier_honesty",
    "HKRules.Rules.Cap4A.PleadingDeadlines.a_period_has_exactly_its_days",
    "HKRules.Rules.Cap4A.PleadingDeadlines.left_out_days_are_august",
    "HKRules.Rules.Cap4A.PleadingDeadlines.the_later_view_is_never_earlier",
    "HKRules.Rules.Cap4A.PleadingDeadlines.dates_are_on_file",
)
_FILING_THEOREMS = (
    "HKRules.Rules.Cap4A.PleadingDeadlines.filing_ends_on_the_first_open_day",
)
_PLEADING_THEOREMS = (
    "HKRules.Rules.Cap4A.PleadingDeadlines.filing_ends_on_the_first_open_day",
    "HKRules.Rules.Cap4A.PleadingDeadlines.service_ends_on_the_first_day_that_is_not_a_holiday",
)
LEAN_THEOREMS: dict[str, tuple[str, ...]] = {
    "acknowledgment": (*_COMMON_THEOREMS, *_FILING_THEOREMS, "HKRules.Rules.Cap4A.PleadingDeadlines.the_day_of_service_counts"),
    "statement_of_claim": (*_COMMON_THEOREMS, *_PLEADING_THEOREMS),
    "defence": (*_COMMON_THEOREMS, *_PLEADING_THEOREMS, "HKRules.Rules.Cap4A.PleadingDeadlines.the_defence_runs_from_the_later_date"),
    "reply": (*_COMMON_THEOREMS, *_PLEADING_THEOREMS),
    "close_of_pleadings": _COMMON_THEOREMS,
}

_DAY = {"type": "string", "format": "date"}
_FIELDS: dict[str, dict[str, Any]] = {
    "time_runs_in_summer_vacation": {
        "type": "boolean",
        "description": "True only if the court has directed that time runs during the Summer Vacation (August).",
    },
    "writ_date": {
        **_DAY,
        "description": "acknowledgment and defence: for direct, the day the writ was served. For post_or_letter_box, the day it was posted or put in the "
                       "letter box. For electronic, the day it was sent. The tool works out the 7th day itself.",
    },
    "writ_service": {
        "type": "string", "enum": list(WRIT_SERVICE),
        "description": "With writ_date. direct: handed to the defendant, accepted by the defendant's solicitor in writing on the writ, or left at a "
                       "company's registered office (Cap. 622 s. 827). If it was posted to a registered office under s. 827, use direct with the day the "
                       "post would normally arrive. post_or_letter_box: sent by registered post to the defendant's usual or last known address, or put in "
                       "its letter box, under O. 10 r. 1(2). For a company, that address is its registered or principal office. If a company was served "
                       "at its office and it is not clear under which rule, direct gives the earlier dates, which are safe for the defendant. A plaintiff "
                       "who is waiting to apply for judgment should use the later dates. electronic: sent electronically to "
                       "a defendant who had agreed to that.",
    },
    "claim_indorsed_on_writ": {
        "type": "boolean",
        "description": "acknowledgment and defence: true if the statement of claim is written on the writ itself. False if the writ has only a short "
                       "general statement of the claim, even if a separate statement of claim was served with it.",
    },
    "acknowledgment_due_date": {
        **_DAY,
        "description": "defence only, instead of writ_date and writ_service: the last day to acknowledge service, if an order fixed it (as for a writ "
                       "served outside Hong Kong) or it was extended. If the order gives a number of days and not a date, count the day of service as "
                       "the first day, and count the days in August too, unless the order says otherwise. That date is safe for the defendant. Cap. 4 s. 31(1) "
                       "may leave August out, so a plaintiff who is waiting to apply for judgment should use the later date.",
    },
    "defence_order_date": {
        **_DAY,
        "description": "defence only, instead of every other date: the date of an order that gave leave to defend after a summons for summary judgment "
                       "under O. 14 or O. 86, or that finally decided the defendant's challenge to the court's jurisdiction under O. 12 r. 8 "
                       "without stopping the action. If that order fixed another time for the defence, follow the order instead.",
    },
    "intention_to_defend_date": {
        **_DAY,
        "description": "statement_of_claim only: the day the court registry received the defendant's acknowledgment of service that says the "
                       "defendant intends to contest the claim. If it was sent electronically while the registry was closed, the day it next opened.",
    },
    "pleading_served_date": {
        **_DAY,
        "description": "The day the earlier pleading was served. For defence: the statement of claim, if it is not indorsed on the writ. For reply: the "
                       "defence or counterclaim. For close_of_pleadings: the pleading named in last_pleading. For post, give the day it would normally "
                       "arrive. For document_exchange and electronic, give the day it was left or sent.",
    },
    "pleading_service": {
        "type": "string", "enum": list(PLEADING_SERVICE),
        "description": "With pleading_served_date. by_hand: handed over, or left at the address for service. document_exchange: left in a numbered box "
                       "at a document exchange.",
    },
    "served_after_4pm": {
        "type": "boolean",
        "description": "Only with by_hand: true if the pleading was served after 4 p.m. It then counts as served on the next day that is not a Saturday "
                       "or holiday (O. 65 r. 7). That rule does not apply to a writ.",
    },
    "last_pleading": {
        "type": "string", "enum": list(LAST_PLEADINGS),
        "description": "close_of_pleadings only. reply_or_defence_to_counterclaim: one of these was served. defence_only: neither was served.",
    },
}
_PLEADING_FIELDS = ("pleading_served_date", "pleading_service", "served_after_4pm")
_ALLOWED = {
    "acknowledgment": ("writ_date", "writ_service", "claim_indorsed_on_writ"),
    "statement_of_claim": ("intention_to_defend_date",),
    "defence": ("writ_date", "writ_service", "claim_indorsed_on_writ", "acknowledgment_due_date", "defence_order_date", *_PLEADING_FIELDS),
    "reply": _PLEADING_FIELDS,
    "close_of_pleadings": ("last_pleading", *_PLEADING_FIELDS),
}
_REQUIRED = {
    "acknowledgment": ("writ_date", "writ_service", "claim_indorsed_on_writ"),
    "statement_of_claim": ("intention_to_defend_date",),
    "defence": (),
    "reply": ("pleading_served_date", "pleading_service"),
    "close_of_pleadings": ("last_pleading", "pleading_served_date", "pleading_service"),
}

TOOLS: list[dict[str, Any]] = [{
    "name": TOOL,
    "description": "Deadlines in a Hong Kong civil action begun by writ, in the High Court (Cap. 4A) or the District Court (Cap. 336H): the last day to "
                   "acknowledge service, to file and serve the statement of claim, defence and reply (or defence to counterclaim), and the day "
                   "pleadings close. It allows for deemed service, the Summer Vacation, closed court offices and holidays. It does not cover "
                   "originating summonses, third parties, amended pleadings, Admiralty or matrimonial cases, or appeals.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another step.
        "properties": {
            "step": {
                "type": "string", "enum": list(STEPS),
                "description": "What the deadline is for. acknowledgment requires writ_date, writ_service and claim_indorsed_on_writ. statement_of_claim "
                               "requires intention_to_defend_date. defence requires defence_order_date alone, or claim_indorsed_on_writ with either "
                               "writ_date and writ_service or acknowledgment_due_date, and pleading_served_date and pleading_service if the claim is "
                               "not indorsed on the writ. reply also covers a defence to counterclaim, and requires pleading_served_date and "
                               "pleading_service. close_of_pleadings requires these and last_pleading. Fields of another step are rejected. Every "
                               "date must be in a year whose public holidays are on file.",
            },
            "court": {"type": "string", "enum": list(COURTS), "description": "high_court: the Court of First Instance. district_court: the District Court."},
            **_FIELDS,
        },
        "required": ["step", "court"],
        "additionalProperties": False,
    },
}]


# --- Days ---------------------------------------------------------------------------------------------


class _Views(NamedTuple):
    """A date, and the date on the later view where the law is not settled. They are the same if it is settled."""

    day: date
    later: date


class _Calendar:
    def __init__(self, holidays: set[str], covered: set[int]) -> None:
        self.holidays, self.covered = holidays, covered

    def is_holiday(self, day: date) -> bool:
        """A public holiday (Cap. 149), which includes every Sunday but not Saturdays."""
        return day.weekday() == SUNDAY or day.isoformat() in self.holidays

    def is_closed(self, day: date) -> bool:
        """A day on which the court offices are closed (O. 64)."""
        return day.weekday() == SATURDAY or self.is_holiday(day)

    def first_open(self, day: date) -> date:
        while self.is_closed(day):
            day += DAY
        return day

    def last_open(self, day: date) -> date:
        while self.is_closed(day):
            day -= DAY
        return day

    def first_not_holiday(self, day: date) -> date:
        while self.is_holiday(day):
            day += DAY
        return day

    def require(self, *days: date) -> None:
        if missing := sorted({day.year for day in days} - self.covered):
            raise ValueError(f"The public holidays for {', '.join(map(str, missing))} are not on file, so the days cannot be counted.")


def _count(start: date, days: int, vacation_month: int | None) -> date:
    """The last of `days` days that begin after `start`. Days in `vacation_month` are left out."""
    day = start
    while days:
        day += DAY
        days -= day.month != vacation_month
    return day


class _Case:
    """What every step needs: the court, the calendar and how August counts."""

    def __init__(self, args: dict[str, Any], rule: dict[str, Any], calendar: _Calendar) -> None:
        self.args, self.rule, self.calendar = args, rule, calendar
        self.high_court = req_enum(args, "court", COURTS) == "high_court"
        self.directed = req_bool(args, "time_runs_in_summer_vacation", default=False)
        self.notes: list[str] = []
        self.doubtful = False
        self.vacation_left_out = False
        self.acknowledge: _Views | None = None

    def run(self, start: _Views, days: int, *, leave_out: bool, leave_out_later: bool) -> _Views:
        """A period of `days` days, and whether August is left out of it on each view. A direction of the court settles that it is not."""
        month = None if self.directed else self.rule["summer_vacation_month"]
        return _Views(_count(start.day, days, month if leave_out else None), _count(start.later, days, month if leave_out_later else None))

    def in_vacation(self, day: date) -> bool:
        return day.month == self.rule["summer_vacation_month"]

    def date(self, field: str) -> date:
        raw, covered = self.args[field], self.calendar.covered
        day = req_iso_date(raw, field)
        if day.isoformat() != raw or day.year not in covered:
            raise ValueError(f"{field} must use YYYY-MM-DD and be in a year whose public holidays are on file ({', '.join(map(str, sorted(covered)))}).")
        return day

    def _check_electronic(self, method: str, day: date) -> None:
        first = self.rule["high_court_electronic_service_from"]
        if method == "electronic" and self.high_court and day.isoformat() < first:
            raise ValueError(f"The High Court has had rules on electronic service only since {first} (Cap. 638J).")

    def writ_served(self) -> date:
        method, day = req_enum(self.args, "writ_service", WRIT_SERVICE), self.date("writ_date")
        self._check_electronic(method, day)
        if method != "electronic" and day.weekday() == SUNDAY:
            self.doubt("A writ may not be served on a Sunday without the court's leave (O. 65 r. 10). Check whether that service counts.")
        if method == "direct":
            return day
        self.notes.append("A writ served in this way counts as served on the 7th day after it was sent or put in the letter box, unless it is shown that "
                          "the defendant received it on another day or not at all.")
        return day + self.rule["writ_deemed_served_days"] * DAY

    def pleading_served(self) -> date:
        """The day from which time is counted after service of a pleading."""
        method, day = req_enum(self.args, "pleading_service", PLEADING_SERVICE), self.date("pleading_served_date")
        self._check_electronic(method, day)
        if "served_after_4pm" in self.args and method != "by_hand":
            raise ValueError("served_after_4pm is only for by_hand.")
        acted = counted = day
        if method == "by_hand":
            counted = self.calendar.first_open(day + DAY if req_bool(self.args, "served_after_4pm", default=False) else day)
        elif method != "post":
            acted = counted = self.calendar.first_not_holiday(day + DAY)
            self.notes.append("A pleading served in this way counts as served on the next day that is not a public holiday, unless the contrary is shown.")
        if self.high_court and self.in_vacation(acted):
            self.doubt("That pleading was served in August. In the High Court this needs the court's leave or the consent of every party (O. 18 r. 5). "
                       "Check whether that service counts.")
        return counted

    def doubt(self, note: str) -> None:
        self.doubtful = True
        self.notes.append(note)


# --- Steps --------------------------------------------------------------------------------------------


_NO_DATES: dict[str, str | None] = {"writ_served_on": None, "pleading_served_on": None}


def _acknowledgment_period(case: _Case) -> tuple[date, _Views]:
    """The day of service, which is the first of the 14 days, and the last of them."""
    served = case.writ_served()
    general = not req_bool(case.args, "claim_indorsed_on_writ", default=True)
    return served, case.run(_Views(served - DAY, served - DAY), case.rule["acknowledgment_days"], leave_out=False, leave_out_later=general)


def _note_general_writ(case: _Case, period: _Views) -> list[str]:
    if period.day == period.later:
        return []
    return ["It is not settled whether August counts in the 14 days for acknowledging service. Cap. 4 s. 31(1) leaves August out of civil periods of a "
            "month or less, except for acknowledging a writ with a statement of claim indorsed on it, and this writ has none. No decision was found, so "
            "the safe dates count August." + ("" if case.high_court else " Nor is it settled whether s. 31(1) covers the District Court.")]


def _acknowledgment(case: _Case) -> tuple[dict[str, Any], date, _Views, list[str]]:
    served, period = _acknowledgment_period(case)
    return {"writ_served_on": served.isoformat()}, served, period, _note_general_writ(case, period)


def _pleading(case: _Case, start: _Views, days: int) -> tuple[_Views, list[str]]:
    """A period for serving a pleading. Only the High Court rules leave August out (O. 3 r. 3)."""
    period = case.run(start, days, leave_out=case.high_court, leave_out_later=True)
    if period == case.run(start, days, leave_out=False, leave_out_later=False):
        return period, []
    if case.high_court:
        case.vacation_left_out = True
        return period, []
    return period, ["It is not settled whether August counts in the time for this pleading. The District Court rules do not leave it out, and two decisions "
                    "counted it ([2026] HKDC 175 and [2024] HKDC 452), but neither mentions Cap. 4 s. 31(1), which leaves August out of civil periods of a "
                    "month or less. No decision was found on whether s. 31(1) covers the District Court. The safe dates count August."]


def _statement_of_claim(case: _Case) -> tuple[dict[str, Any], date, _Views, list[str]]:
    start = case.date("intention_to_defend_date")
    period, doubts = _pleading(case, _Views(start, start), case.rule["statement_of_claim_days"])
    return {}, start, period, doubts


def _defence(case: _Case) -> tuple[dict[str, Any], date, _Views, list[str]]:
    args, calendar, days = case.args, case.calendar, case.rule["defence_days"]
    if "defence_order_date" in args:
        if wrong := [field for field in _ALLOWED["defence"] if field in args and field != "defence_order_date"]:
            raise ValueError(f"defence_order_date replaces the other dates. Leave out: {', '.join(wrong)}.")
        start = case.date("defence_order_date")
        period, doubts = _pleading(case, _Views(start, start), days)
        return {}, start, period, doubts
    fixed = "acknowledgment_due_date" in args
    if wrong := [field for field in ("writ_date", "writ_service") if fixed and field in args]:
        raise ValueError(f"acknowledgment_due_date replaces the date of the writ. Leave out: {', '.join(wrong)}.")
    if missing := [field for field in (*(() if fixed else ("writ_date", "writ_service")), "claim_indorsed_on_writ") if field not in args]:
        raise ValueError(f"Missing for defence: {', '.join(missing)}.")
    indorsed = req_bool(args, "claim_indorsed_on_writ", default=True)
    if indorsed and (wrong := [field for field in _PLEADING_FIELDS if field in args]):
        raise ValueError(f"Leave out if the claim is indorsed on the writ: {', '.join(wrong)}.")
    if not indorsed and (missing := [field for field in _PLEADING_FIELDS[:2] if field not in args]):
        raise ValueError(f"Missing if the claim is not indorsed on the writ: {', '.join(missing)}.")

    dates: dict[str, Any] = {}
    if fixed:
        due = case.date("acknowledgment_due_date")
        acknowledged, doubts = _Views(due, due), []
    else:
        served, acknowledged = _acknowledgment_period(case)
        doubts = _note_general_writ(case, acknowledged)
        dates["writ_served_on"] = served.isoformat()
        if indorsed and case.high_court and case.in_vacation(served):
            case.doubt("The writ counts as served in August with the statement of claim on it. In the High Court, serving a pleading in August needs the "
                       "court's leave or the consent of every party (O. 18 r. 5). No decision was found on whether that applies to a claim indorsed on a "
                       "writ.")
    # If the offices are closed on the last day, acknowledging service is in time on the next open day. Whether the 28 days then also start later is open.
    extended = calendar.first_open(acknowledged.later)
    case.acknowledge = _Views(calendar.first_open(acknowledged.day), extended)
    start = _Views(acknowledged.day, extended)
    pleading = None
    if not indorsed:
        pleading = case.pleading_served()
        if not fixed and case.date("pleading_served_date") < case.date("writ_date"):
            raise ValueError("pleading_served_date must not be before writ_date.")
        dates["pleading_served_on"] = pleading.isoformat()
        start = _Views(max(start.day, pleading), max(start.later, pleading))
    if extended != acknowledged.later and (pleading is None or pleading < extended):
        view = "The" if acknowledged.day == acknowledged.later else "On the later view, the"
        doubts.append(f"{view} time to acknowledge service ends on {acknowledged.later.isoformat()}, when the court offices are closed. It is not settled "
                      f"whether the time for the defence can then run from the next day they open, {extended.isoformat()}. Only the later view does so.")
    period, more = _pleading(case, start, days)
    return dates, start.day, period, doubts + more


def _reply(case: _Case) -> tuple[dict[str, Any], date, _Views, list[str]]:
    start = case.pleading_served()
    period, doubts = _pleading(case, _Views(start, start), case.rule["reply_days"])
    return {"pleading_served_on": start.isoformat()}, start, period, doubts


def _close(case: _Case) -> tuple[dict[str, Any], date, _Views, list[str]]:
    last = req_enum(case.args, "last_pleading", LAST_PLEADINGS)
    start = case.pleading_served()
    days = case.rule["close_after_defence_days" if last == "defence_only" else "close_after_reply_days"]
    period = case.run(_Views(start, start), days, leave_out=False, leave_out_later=True)
    doubts = [] if period.day == period.later else [
        "It is not settled whether August counts for the close of pleadings. The close of pleadings is not itself a time for serving a pleading, but the time for the reply "
        "may leave August out. period_ends counts August." + ("" if case.high_court else " In the District Court, [2024] HKDC 452 counted it.")]
    for day in sorted(set(period)):
        if case.calendar.is_holiday(day):
            doubts.append(f"{day.isoformat()} is a public holiday. Cap. 1 s. 71(1)(b) may carry the close of pleadings on from that day to "
                          f"{case.calendar.first_not_holiday(day).isoformat()}, but no decision was found on whether it applies. period_ends does not allow for it.")
    period = _Views(period.day, case.calendar.first_not_holiday(period.later))
    return {"pleading_served_on": start.isoformat()}, start, period, doubts


_EVALUATORS = {
    "acknowledgment": _acknowledgment, "statement_of_claim": _statement_of_claim, "defence": _defence, "reply": _reply, "close_of_pleadings": _close,
}
_SECTIONS = {
    "acknowledgment": ("O. 10 r. 1", "O. 12 r. 5", "O. 3 r. 4", "Cap. 4 s. 31(1)"),
    "statement_of_claim": ("O. 18 rr. 1 and 5A", "O. 3 rr. 2 and 4", "Cap. 1 s. 71(1)(b)"),
    "defence": ("O. 12 rr. 5 and 6", "O. 18 rr. 2 and 5A", "O. 3 rr. 2 and 4", "Cap. 1 s. 71(1)(b)"),
    "reply": ("O. 18 rr. 3 and 5A", "O. 65 rr. 5 and 7", "O. 3 rr. 2 and 4", "Cap. 1 s. 71(1)(b)"),
    "close_of_pleadings": ("O. 18 r. 20", "O. 65 rr. 5 and 7", "O. 3 r. 2", "Cap. 1 s. 71(1)(b)"),
}
_WARNING_DAYS = ("A gale or black rainstorm warning on the last day carries the time on to the next day without one. Such warnings are not known in advance, "
                 "so act earlier if you can.")
_MORE_TIME = "The time can be extended by written consent (O. 3 r. 5(3)) or by the court, even after it has run out (O. 3 r. 5(2))."
_HOW_TO_SERVE = ("serve_by is the last day on which service can count as made. Serve by hand before 4 p.m. ([2026] HKCA 2405, para. 24). A document sent "
                 "electronically or left at a document exchange counts as served on the next day that is not a public holiday, and one sent by post on the "
                 "day it would normally arrive, so send it earlier.")
_ELECTRONIC_FILING = "A document filed electronically while the registry is closed counts as received when it next opens (Cap. 638J and 638C r. 9(3))."
_TWO_DATES = "If there are two dates, act by the earlier one, but do not treat the other side as late before the later one has passed."
_LEGAL_AID = ("Time does not run while the case is stayed after notice of a legal aid application is filed (Cap. 91 s. 15(4)), usually for 42 days. The dates "
              "do not allow for that.")
_SCOPE = {
    "acknowledgment": "The day of service is the first of the 14 days. Service is acknowledged on the day the registry receives the form (O. 12 r. 1(5)). It "
                      "can still be acknowledged late until judgment is entered (O. 12 r. 6). A writ served outside Hong Kong has the time fixed by the "
                      f"order. {_ELECTRONIC_FILING} {_WARNING_DAYS} {_TWO_DATES} {_LEGAL_AID}",
    "statement_of_claim": "The time runs from the defendant's notice of intention to defend. The statement of claim can also be served with the writ or at any "
                          f"time before that. {_HOW_TO_SERVE} {_ELECTRONIC_FILING} {_WARNING_DAYS} {_TWO_DATES} {_LEGAL_AID} {_MORE_TIME}",
    "defence": "The time runs from the last day for acknowledging service, not from the day the defendant did so, and a late acknowledgment gives no more time "
               "(O. 12 r. 6(2)). If a summons for summary judgment or a challenge to the jurisdiction is pending, the time is suspended (O. 18 r. 2(2) and "
               f"(3)). {_HOW_TO_SERVE} {_ELECTRONIC_FILING} {_WARNING_DAYS} {_TWO_DATES} {_LEGAL_AID} {_MORE_TIME}",
    "reply": "A reply is needed only if O. 18 r. 8 requires one, but a counterclaim needs a defence. If both are served, they go in one document (O. 18 "
             f"r. 3(3)). {_HOW_TO_SERVE} {_ELECTRONIC_FILING} {_WARNING_DAYS} {_TWO_DATES} {_LEGAL_AID} {_MORE_TIME}",
    "close_of_pleadings": "Pleadings close at the end of period_ends. Until then a party may amend a pleading once without leave (O. 20 r. 3). A request for "
                          "particulars does not delay the close (O. 18 r. 20(2)). If there are two dates, use the earlier one for your own steps, such as "
                          "amending a pleading, the list of documents (O. 24 r. 2) and the questionnaire (O. 25 r. 1). Do not treat the other side as late "
                          f"before the time has run out from the later one. {_LEGAL_AID}",
}


def _evaluate(args: dict[str, Any], rule: dict[str, Any], calendar: _Calendar) -> dict[str, Any]:
    step = req_enum(args, "step", STEPS)
    if args.keys() - {"step", "court", "time_runs_in_summer_vacation", *_ALLOWED[step]}:
        raise ValueError(f"Unknown or inapplicable fields for {step}.")
    if any(value is None for value in args.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    if missing := [field for field in ("court", *_REQUIRED[step]) if field not in args]:
        raise ValueError(f"Missing for {step}: {', '.join(missing)}.")
    case = _Case(args, rule, calendar)
    dates, runs_from, period, doubts = _EVALUATORS[step](case)
    notes = case.notes
    closes = step == "close_of_pleadings"
    file = None if closes else _Views(*map(calendar.first_open, period))
    serve = None
    if not closes and step != "acknowledgment":
        # A holiday carries service on to the next day that is not one. Whether that day can be a Saturday is not settled.
        carried = calendar.first_open(period.later) if calendar.is_holiday(period.later) else period.later
        serve = _Views(calendar.first_not_holiday(period.day), carried)
        if calendar.first_not_holiday(period.later) != carried:
            doubts.append(f"The time for service ends on the public holiday {period.later.isoformat()}, and the next day that is not one is a Saturday. Cap. 1 "
                          "s. 71(1)(b) carries the time to that Saturday, but [2026] HKCA 2405 took the next Monday in a similar case, citing that "
                          "section without explaining why. serve_by is that Saturday.")
    acknowledge = case.acknowledge
    calendar.require(runs_from, *period, *(file or ()), *(serve or ()), *(acknowledge or ()))

    unsettled = any(views and views.day != views.later for views in ((period,) if closes else (file, serve, acknowledge)))
    notes += doubts if unsettled else []
    if file and file.day != period.day:
        notes.append(f"The court offices are closed on {period.day.isoformat()}, so the time for filing runs on to {file.day.isoformat()} (O. 3 r. 4).")
        if serve and serve.day != file.day:
            notes.append("Serving the other side is not an act at a court office, so a Saturday does not extend the time for service ([2021] HKCA 604).")
    if serve and serve.day.weekday() == SATURDAY:
        case.doubt(f"{serve.day.isoformat()} is a Saturday. The Court of Appeal has suggested that service by hand after 4 p.m. on the last day is late "
                   "because of O. 65 r. 7 ([2026] HKCA 2405, para. 24), and that rule treats a Saturday in the same way. To be safe, serve by hand before 4 "
                   f"p.m. on {calendar.last_open(serve.day).isoformat()}.")
    if serve and case.high_court and case.directed and case.in_vacation(serve.day):
        notes.append("Serving a pleading in August needs the court's leave or the consent of every party (O. 18 r. 5). Check that the direction covers it.")
    if case.vacation_left_out:
        notes.append("August is the Summer Vacation, so it is left out (O. 3 r. 3). Pleadings may not be served in August without the court's leave or the "
                     "consent of every party (O. 18 r. 5).")

    def other(views: _Views | None) -> str | None:
        return views.later.isoformat() if views and views.later != views.day else None

    prefix = "Cap. 4A " if case.high_court else "Cap. 336H "
    sections = [section if section.startswith("Cap.") else prefix + section for section in _SECTIONS[step]]
    return {
        "step": step,
        "court": args["court"],
        **_NO_DATES, **dates,
        "acknowledge_by": acknowledge.day.isoformat() if acknowledge else None,
        "acknowledge_by_on_later_view": other(acknowledge),
        "runs_from": runs_from.isoformat(),
        "period_ends": period.day.isoformat(),
        "period_ends_on_later_view": other(period) if closes else None,
        "file_by": file.day.isoformat() if file else None,
        "file_by_on_later_view": other(file),
        "serve_by": serve.day.isoformat() if serve else None,
        "serve_by_on_later_view": other(serve),
        "sections": sections,
        "scope_note": _SCOPE[step],
        "notes": notes,
        "verification_tier": TIER1 if unsettled or case.doubtful else TIER3,
    }


def handle_hk_pleading_deadline_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    calendar = _Calendar(set(mcp_server.load_holidays()), set(mcp_server.load_holiday_coverage_years()))
    result = _evaluate(arguments, load_fact_json(FACT_FILE), calendar)
    return {
        "ok": True, **result,
        "lean_theorems": list(LEAN_THEOREMS[result["step"]]) if result["verification_tier"] == TIER3 else [],
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }


HANDLERS = {TOOL: handle_hk_pleading_deadline_eval}
