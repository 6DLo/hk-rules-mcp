"""Enforcing a civil judgment: leave to issue a writ of execution, how long a writ lasts, and service before a garnishee or charging order hearing."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date
from hk_rules_mcp.rules.cap347_cap336_limitation_forum import FACT_FILE as LIMITATION_FACT_FILE
from hk_rules_mcp.rules.cap347_cap336_limitation_forum import UNSURE_DAYS, _Calendar, _End, _years

PACK = "statutes"
TOOL = "hk_judgment_execution_eval"
FACT_FILE = "facts/cap4a_judgment_execution.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"

LAST_DATE = "2099-12-31"
MAX_CENTS = 10**15
MAX_ORDERS = 50
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
MODES = ("enforce", "writ", "service")
IN_TIME, UNCLEAR, OVER = "in_time", "unclear", "over"
DAY = timedelta(days=1)
SUNDAY = 6

ALWAYS_LEAVE = {
    "possession_writ_other": "O. 45 r. 3(2)",
    "sequestration_writ": "O. 45 r. 5(1) and O. 46 r. 5",
    "writ_in_aid": "O. 46 r. 3",
}
SIX_YEAR_WRITS = ("money_writ", "delivery_writ", "possession_writ_mortgage")
SUMMARY_POSSESSION = "possession_writ_order_113"
WRITS = (*SIX_YEAR_WRITS, SUMMARY_POSSESSION, *ALWAYS_LEAVE)
NOT_WRITS = ("garnishee", "charging_order", "bankruptcy_or_winding_up")
METHODS = (*WRITS, *NOT_WRITS)
FOR_MONEY = ("money_writ", *NOT_WRITS)
LEAVE_GROUNDS = {
    "party_changed": "O. 46 r. 2(1)(b)",
    "estate_assets": "O. 46 r. 2(1)(c)",
    "condition_fulfilled": "O. 46 r. 2(1)(d)",
    "goods_with_receiver": "O. 46 r. 2(1)(e)",
}
SIX_YEAR_RULE, THREE_MONTH_RULE = "O. 46 r. 2(1)(a)", "O. 113 r. 7(1)"
# What the debtor's insolvency adds: the rule that asks for leave, and the sections.
DEBTOR_STATUS = {
    "company_winding_up": ("Cap. 32 s. 186(1)", "Cap. 32 ss. 183, 184 and 186"),
    "petition_pending": (None, "Cap. 32 ss. 181, 183 and 184, Cap. 6 ss. 14 and 45"),
    "bankrupt": ("Cap. 6 s. 12(1)", "Cap. 6 s. 12"),
    "interim_order": ("Cap. 6 s. 20(2)(b)", "Cap. 6 s. 20"),
}
OTHER_SECTIONS = {SUMMARY_POSSESSION: "O. 113 r. 7", "possession_writ_other": "O. 45 r. 3", "sequestration_writ": "O. 45 r. 5"}
PROCESSES = ("garnishee", "charging_order")

LEAN_THEOREMS: dict[str, tuple[str, ...]] = {
    "enforce": (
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
        "HKRules.Rules.Cap4A.JudgmentExecution.interest_goes_back_exactly_six_years",
    ),
    "writ": (
        "HKRules.Rules.Cap4A.JudgmentExecution.status_is_exact",
        "HKRules.Rules.Cap4A.JudgmentExecution.safe_day_exact",
        "HKRules.Rules.Cap4A.JudgmentExecution.settled_period_exact",
        "HKRules.Rules.Cap4A.JudgmentExecution.writ_tier_honesty",
        "HKRules.Rules.Cap4A.JudgmentExecution.a_writ_lasts_twelve_months_from_its_own_day",
        "HKRules.Rules.Cap4A.JudgmentExecution.an_extension_runs_from_its_order",
        "HKRules.Rules.Cap4A.JudgmentExecution.a_writ_is_valid_on_exactly_these_days",
        "HKRules.Rules.Cap4A.JudgmentExecution.writ_status_exact",
        "HKRules.Rules.Cap4A.JudgmentExecution.an_order_never_shortens_a_writ",
        "HKRules.Rules.Cap4A.JudgmentExecution.the_extension_deadline_is_before_the_writ_ends",
    ),
    "service": (
        "HKRules.Rules.Cap4A.JudgmentExecution.service_tier_honesty",
        "HKRules.Rules.Cap4A.JudgmentExecution.service_dates_are_on_file",
        "HKRules.Rules.Cap4A.JudgmentExecution.counting_back_is_exact",
        "HKRules.Rules.Cap4A.JudgmentExecution.counting_on_is_exact",
        "HKRules.Rules.Cap4A.JudgmentExecution.safe_service_dates_meet_both_views",
        "HKRules.Rules.Cap4A.JudgmentExecution.fifteen_days_never_decide",
        "HKRules.Rules.Cap4A.JudgmentExecution.debtor_status_exact",
        "HKRules.Rules.Cap4A.JudgmentExecution.documents_status_exact",
        "HKRules.Rules.Cap4A.JudgmentExecution.garnishee_needs_a_thousand_dollars",
    ),
}

_DAY = {"type": "string", "format": "date"}
_FIELDS: dict[str, dict[str, Any]] = {
    "enforce": {
        "enforcement_by": {
            "type": "string", "enum": list(METHODS),
            "description": "money_writ: a writ of fieri facias. delivery_writ: for goods. possession_writ_mortgage: possession of land ordered in a "
                           "mortgage action under O. 88. possession_writ_order_113: ordered in summary proceedings under O. 113 against people who "
                           "entered or stayed without permission. possession_writ_other: any other order for possession of land, "
                           "but not one made by the Lands Tribunal. "
                           "sequestration_writ: a writ of sequestration. writ_in_aid: a writ that helps to carry out another writ, such as a writ "
                           "of restitution. garnishee: a debt that someone else, such as a bank, owes the debtor. charging_order: a charge on the "
                           "debtor's land or shares. bankruptcy_or_winding_up: a petition based on the judgment.",
        },
        "judgment_date": {
            **_DAY,
            "description": "The date that the judgment or order bears, from 1991-07-01. For an award of the Labour Tribunal or the Small Claims "
                           "Tribunal, the date of the award, not of its registration in the District Court. For a judgment from outside Hong Kong, "
                           "the date it was registered here.",
        },
        "enforceable_from": {
            **_DAY,
            "description": "Only if the judgment could not be enforced at once, for example because it gave time to pay: the first day on which it "
                           "could be. The 12 years run from this date, but the 6 years for leave still run from judgment_date. If instalments fell "
                           "due on different days, check each one separately.",
        },
        "registered_from_outside": {
            "type": "boolean",
            "description": "True for a judgment from outside Hong Kong that was registered here, such as under Cap. 319 or Cap. 645.",
        },
        "leave_grounds": {
            "type": "array", "items": {"type": "string", "enum": list(LEAVE_GROUNDS)}, "minItems": 1, "maxItems": len(LEAVE_GROUNDS),
            "uniqueItems": True,
            "description": "Only for writs, and only what applies. party_changed: someone entitled or liable under the judgment has died or been "
                           "replaced since. A company going into liquidation is not such a change, but see debtor_status. estate_assets: the judgment is against the "
                           "assets of someone who has died, and the writ is for assets that reached the executors or administrators after the date "
                           "of the judgment. condition_fulfilled: the judgment gave relief on a condition that is said to have been met. "
                           "goods_with_receiver: the goods are held by a receiver appointed by the court or by a sequestrator.",
        },
        "debtor_status": {
            "type": "string", "enum": list(DEBTOR_STATUS),
            "description": "Only if it applies on step_date. company_winding_up: the court has made a winding-up order against the company, or has "
                           "appointed a provisional liquidator. petition_pending: a winding-up or bankruptcy petition against the debtor has not been "
                           "decided yet. bankrupt: a bankruptcy order is in force. Leave this out once the bankrupt has been discharged or the order "
                           "annulled. interim_order: an interim order for a voluntary arrangement is in force (Cap. 6 s. 20). A voluntary winding up "
                           "does not count.",
        },
        "leave_order_date": {**_DAY, "description": "Only for writs: the date of the order that gave leave to issue the writ, if there is one."},
        "step_date": {
            **_DAY,
            "description": "The day the court issues the writ, or the day the application or petition is filed. Use today's date to ask whether it "
                           "can be done now. Without it the receipt gives only the dates.",
        },
    },
    "writ": {
        "issue_date": {**_DAY, "description": "The date on the writ of execution."},
        "extension_order_dates": {
            "type": "array", "items": _DAY, "minItems": 1, "maxItems": MAX_ORDERS,
            "description": "The date of every order that extended the writ, earliest first.",
        },
        "interpleader_summons_date": {
            **_DAY,
            "description": "If someone else claimed what was seized under the writ: the date the interpleader summons was issued. It counts only "
                           "if the writ was still valid that day.",
        },
        "interpleader_ended_date": {**_DAY, "description": "The date the interpleader proceedings ended. Omit it if they are still going on."},
        "check_date": {
            **_DAY,
            "description": "The day on which the writ is to be carried out, or an extension is to be applied for. Not before any other date given.",
        },
    },
    "service": {
        "process": {
            "type": "string", "enum": list(PROCESSES),
            "description": "garnishee: an order to show cause under O. 49. charging_order: an order to show cause under O. 50.",
        },
        "hearing_date": {**_DAY, "description": "The day the order to show cause names for the hearing."},
        "judgment_sum_cents": {
            "type": "integer", "minimum": 1, "maximum": MAX_CENTS,
            "description": "Only for garnishee: the sum that the judgment ordered to be paid, in HK cents, even if part has been paid since.",
        },
        "garnishee_served_date": {**_DAY, "description": "Only for garnishee: the day the order was served on the garnishee in person. If that was "
                                                          "after 4 p.m., give the next day that is not a Saturday or holiday instead (O. 65 r. 7)."},
        "debtor_served_date": {
            **_DAY, "description": "Only for garnishee, with garnishee_served_date: the day the order was served on the judgment debtor. If that was "
                                   "after 4 p.m., give the next day that is not a Saturday or holiday instead, to be safe.",
        },
        "documents_served_date": {
            **_DAY,
            "description": "Only for charging_order: the day the order and affidavit were served on the judgment debtor. If others also had to be "
                           "served, such as the company whose shares are charged, the last of those days. If that was after 4 p.m., give the "
                           "next day that is not a Saturday or holiday instead, to be safe.",
        },
    },
}
_REQUIRED = {
    "enforce": ("enforcement_by", "judgment_date"),
    "writ": ("issue_date",),
    "service": ("process", "hearing_date"),
}

TOOLS: list[dict[str, Any]] = [{
    "name": TOOL,
    "description": "Enforcing a Hong Kong civil judgment under Cap. 4A or Cap. 336H. enforce: whether a writ of execution needs the court's leave "
                   "(after 6 years, or 3 months for O. 113 possession orders), whether the 12 years for enforcement are over, and how far back "
                   "interest can be claimed. writ: how long a writ of execution lasts and when to apply to extend it. service: the last days to "
                   "serve a garnishee order or charging order to show cause. It does not cover freezing (Mareva) injunctions, maintenance arrears, "
                   "Lands Tribunal orders or orders against the Government.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES) + " Fields of another mode are rejected.",
            },
            **{key: schema for fields in _FIELDS.values() for key, schema in fields.items()},
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]


# --- Input --------------------------------------------------------------------------------------------


def _date(args: dict[str, Any], field: str) -> date | None:
    return _as_date(args[field], field) if field in args else None


def _as_date(raw: Any, field: str) -> date:
    if isinstance(raw, str) and raw != raw.strip():  # req_iso_date ignores spaces around the date.
        raise ValueError(f"Invalid ISO date (expected YYYY-MM-DD): '{raw}'")
    day, first = req_iso_date(raw, field), load_fact_json(FACT_FILE)["judgments_from"]
    if not first <= raw <= LAST_DATE:
        raise ValueError(f"{field} must use YYYY-MM-DD and be from {first} to {LAST_DATE}.")
    return day


def _not_before(day: date | None, field: str, earlier: date | None, earlier_field: str) -> None:
    if day and earlier and day < earlier:
        raise ValueError(f"{field} must not be before {earlier_field}.")


def _only_for(args: dict[str, Any], kind: str, *fields: str) -> None:
    if wrong := [field for field in fields if field in args]:
        raise ValueError(f"Leave out for {kind}: {', '.join(wrong)}.")


def _grounds(args: dict[str, Any]) -> list[str]:
    raw = args.get("leave_grounds")
    if raw is None:
        return []
    if not isinstance(raw, list) or not raw or not all(isinstance(item, str) and item in LEAVE_GROUNDS for item in raw) or len(set(raw)) != len(raw):
        raise ValueError(f"leave_grounds must be a list of 1 to {len(LEAVE_GROUNDS)} different items from: {', '.join(LEAVE_GROUNDS)}.")
    return raw


# --- Periods ------------------------------------------------------------------------------------------


def _months(start: date, months: int) -> date:
    """The same date `months` later, or the last day of that month if it has no such date."""
    index = start.year * 12 + start.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(start.day, monthrange(year, month)[1]))


class _Period:
    """A period that ends on `end.day`, or on `end.later` on another view. `carried`: closed court offices may carry it on. If they may not, only the
    day itself counts, and it makes no difference to the status that the offices are closed.

    `safe` is the last day that is in time whatever the office hours: the last open day, if the holidays are on file. Otherwise it is a week before the
    end, and before the long closure that the end or that week runs into."""

    def __init__(self, calendar: _Calendar, end: _End, today: date | None, *, carried: bool = True) -> None:
        self.end, self.today, self.carried = end, today, carried
        self.last_open = calendar.nearest_open(end.day, -1)
        self.over_after = calendar.possible_end(*end) if carried else end.later
        week_before = end.day - UNSURE_DAYS * DAY
        self.closure = calendar.long_closure(end.day) or calendar.long_closure(end.later) or calendar.long_closure(week_before)
        self.on_file = not self.closure and calendar.on_file(self.last_open, end.day, end.later, self.over_after)
        if self.on_file:
            self.safe = self.last_open
        else:
            self.safe = min(week_before, date.fromisoformat(self.closure["from"]) - DAY) if self.closure else week_before
        sure = self.safe if carried else end.day
        self.status = None if today is None else IN_TIME if today <= sure else UNCLEAR if today <= self.over_after else OVER
        # Without the holidays, the receipt is certain only about a day that is early enough, or after the period on every view.
        relies_on_unknown_days = not self.on_file and self.status != OVER and (today is None or today > self.safe)
        self.unsure = self.status == UNCLEAR or relies_on_unknown_days
        # No open day is left in the period: the offices stay closed from `today` to its end.
        now = today and calendar.long_closure(today)
        self.too_late = today is not None and (today > self.last_open or (now is not None and now == calendar.long_closure(end.day)))

    def receipt(self) -> dict[str, Any]:
        return {
            "ends": self.end.day.isoformat(),
            "last_open_day": self.last_open.isoformat() if self.on_file else None,
            "certainly_over_after": self.over_after.isoformat(),
            "status": self.status,
        }

    def note(self) -> list[str]:
        """What to do about the days when the court offices are closed, or why they leave the status unclear."""
        ends, unclear = self.end.day.isoformat(), self.status == UNCLEAR
        if self.status == OVER or (unclear and not self.carried):
            return []
        if self.status == IN_TIME and self.today > self.last_open:
            return [f"The court offices are closed on {self.today.isoformat()}, so nothing can be issued that day."]
        if self.closure:
            return [_closed_registries(self.closure) + (", so the status is unclear." if unclear else ". Allow for that.")]
        if not self.on_file:
            return [f"It is not certain on which days the court offices are open around {ends}"
                    + (", so the status is unclear." if unclear else ". Act early enough to allow for that.")]
        if self.last_open == self.end.day:
            return []
        if unclear:
            return [f"The court offices are closed on {ends}. The time may run on to the next day they open (Cap. 1 s. 71(1A) and O. 3 r. 4), but that is "
                    f"not settled here. The last safe day was {self.last_open.isoformat()}."]
        return [f"The court offices are closed on {ends}, so act by {self.last_open.isoformat()}."]


def _closed_registries(closure: dict[str, str]) -> str:
    return f"Some or all of the court registries were closed for most business from {closure['from']} to about {closure['to']}"


def _in_closure(calendar: _Calendar, day: date | None, last: _Period) -> dict[str, str] | None:
    """The long closure that the day asked about is in, unless the longest period is over by then."""
    return calendar.long_closure(day) if day and last.status != OVER else None


def _closed_that_day(calendar: _Calendar, field: str, day: date | None, last: _Period, *others: _Period | None) -> list[str]:
    """A warning that the day asked about is in a long closure, unless a note about one of the periods already names it."""
    closure = _in_closure(calendar, day, last)
    if closure is None or any(period and period.closure == closure and period.note() for period in (last, *others)):
        return []
    return [f"{_closed_registries(closure)}, and {field} is in that time. Check what could be done that day."]


# --- Enforce ------------------------------------------------------------------------------------------


def _interest_from(judgment: date, step: date, years: int) -> date:
    """The first day whose interest was not yet more than `years` old on `step`. 29 February counts as 1 March in a year without one."""
    year = step.year - years
    has_date = step.day <= monthrange(year, step.month)[1]
    return max(judgment, date(year, step.month, step.day) if has_date else date(year, 3, 1))


def _insolvency(status: str | None, method: str) -> tuple[str, list[str]]:
    """Whether the debtor's insolvency means that leave is needed ("yes", "no" or "unclear"), and what to say about it."""
    if status == "company_winding_up":
        return "yes", ["Proceedings against a company need leave once the court has made a winding-up order or appointed a provisional liquidator (Cap. 32 "
                       "s. 186(1)). Execution against the company's own property after the winding up began is void (s. 183). It usually began when the "
                       "petition was presented (s. 184(2)). Section 183 does not affect property that belongs to someone else, such as a landlord "
                       "([2026] HKCFI 3873)."]
    if status == "interim_order":
        return "yes", ["While the interim order is in force, no execution or other proceedings against the debtor may start or go on without leave (Cap. 6 "
                       "s. 20(2)(b))."]
    if status == "petition_pending":
        return "no", ["A petition does not by itself mean that leave is needed, but the court can stop the enforcement (Cap. 32 s. 181 and Cap. 6 s. 14). If "
                      "a winding-up order follows, execution against the company's own property since the petition is void (Cap. 32 ss. 183 and 184(2)). "
                      "If a bankruptcy order follows, the creditor may lose what the execution brought in (Cap. 6 s. 45)."]
    if status != "bankrupt":
        return "no", []
    if method == "possession_writ_mortgage":
        return "no", ["A mortgagee can enforce the security against a bankrupt without leave under Cap. 6 s. 12(1), because of s. 12(2) ([2025] HKDC 1863). "
                      "That does not cover a claim for the money alone."]
    if method in FOR_MONEY:
        return "yes", ["A creditor needs leave to enforce a debt that can be proved in the bankruptcy (Cap. 6 s. 12(1)). A debt that arose after the bankruptcy "
                       "order usually cannot be."]
    return "unclear", ["Cap. 6 s. 12(1) stops creditors whose debts can be proved in the bankruptcy. It is not settled how far that covers a writ for land or "
                       "goods, so ask for leave to be safe."]


def _enforce(args: dict[str, Any], facts: dict[str, Any], calendar: _Calendar) -> dict[str, Any]:
    rule = facts["enforce"]
    method = req_enum(args, "enforcement_by", METHODS)
    is_writ = method in WRITS
    if not is_writ:
        _only_for(args, method, "leave_grounds", "leave_order_date")
    judgment, enforceable = _date(args, "judgment_date"), _date(args, "enforceable_from")
    leave_order, step = _date(args, "leave_order_date"), _date(args, "step_date")
    outside = req_bool(args, "registered_from_outside", default=False)
    debtor = req_enum(args, "debtor_status", tuple(DEBTOR_STATUS)) if "debtor_status" in args else None
    grounds = _grounds(args)
    _not_before(enforceable, "enforceable_from", judgment, "judgment_date")
    _not_before(leave_order, "leave_order_date", judgment, "judgment_date")
    starts = enforceable or judgment
    _not_before(step, "step_date", starts, "enforceable_from" if enforceable else "judgment_date")
    _not_before(step, "step_date", leave_order, "leave_order_date")

    # The reasons that apply whatever the date, and then the periods after which a writ needs leave.
    insolvency, insolvency_notes = _insolvency(debtor, method)
    fixed = ([ALWAYS_LEAVE[method]] if method in ALWAYS_LEAVE else []) + [LEAVE_GROUNDS[ground] for ground in LEAVE_GROUNDS if ground in grounds]
    if insolvency == "yes":
        fixed.append(DEBTOR_STATUS[debtor][0])
    clocks: list[tuple[_Period, str]] = []
    if method == SUMMARY_POSSESSION:
        end = _months(judgment, rule["summary_possession_leave_after_months"])
        clocks.append((_Period(calendar, _End(end, end), step), THREE_MONTH_RULE))
    if is_writ:
        clocks.append((_Period(calendar, _years(judgment, rule["leave_after_years"], True), step, carried=False), SIX_YEAR_RULE))
    free = clocks[0][0] if clocks and not fixed else None
    needed = "yes" if fixed else "no" if free is None else {None: None, IN_TIME: "no", UNCLEAR: "unclear", OVER: "yes"}[free.status]
    reasons = fixed + ([DEBTOR_STATUS[debtor][0]] if insolvency == "unclear" else [])
    if insolvency == "unclear" and needed != "yes":
        needed = "unclear"
    reasons += [name for period, name in clocks if period.status in (UNCLEAR, OVER) or (period is free and period.status is None)]

    notes: list[str] = []
    if is_writ:
        six = clocks[-1][0]
        notes += free.note() if free else []
        if six.end.day != six.end.later and (six.status == UNCLEAR or (free is six and six.status != OVER)):
            notes.append(f"The rule asks for leave once 6 years or more have elapsed. It is not settled whether that is so on {six.end.later.isoformat()} "
                         "itself, so " + ("explain the delay in the application (O. 46 r. 4(2)(b))." if free is not six else
                                    "ask for leave to be safe." if six.too_late else "issue the writ before that day."))
        for period, name in clocks[:-1]:
            if period is not free and period.status == UNCLEAR:
                notes.append(f"It is not clear whether leave is also needed under {name}. The 3 months end on {period.end.day.isoformat()}, and the court "
                             "offices are or may be closed then.")
    else:
        notes.append("The 6-year rule in O. 46 r. 2 names only writs of execution. An English court treated it as not applying to garnishee and charging "
                     "orders ([2008] EWHC 801 (Comm)). No Hong Kong decision was found. The court may still take a long delay into account.")
    paid_later = enforceable is not None and enforceable > judgment
    twelve = _Period(calendar, _years(starts, rule["enforcement_years"], paid_later), step)
    order = _Period(calendar, _years(leave_order, rule["leave_order_lasts_years"]), step) if leave_order else None
    if order:
        notes += order.note()
        if order.status == IN_TIME and twelve.status == OVER:
            notes.append(f"The leave of {leave_order.isoformat()} has not lapsed under O. 46 r. 2(3), but that does not settle whether the 12 years still "
                         "allow a writ.")
        elif order.status == IN_TIME:
            notes.append(f"The leave of {leave_order.isoformat()} covers a writ issued on {step.isoformat()}, if it was given for every rule in leave_rules.")
        if order.status == OVER:
            notes.append("The leave has lapsed because the writ was not issued within a year. The court can give it again (O. 46 r. 2(3)).")
    if clocks and clocks[-1][0].status == OVER and not (order and order.status == IN_TIME):
        notes.append("Whether to give leave after 6 years is for the court. The application must explain the delay (O. 46 r. 4(2)(b)). English courts "
                     "normally refuse it unless something takes the case out of the ordinary, and look mainly at harm to the debtor from the delay. "
                     "[2022] HKDC 756 (para. 30) referred to the English test.")
    if method == "possession_writ_other":
        notes.append("The court must also be shown that everyone in actual possession of the land had enough notice of the proceedings (O. 45 r. 3(3)).")
    notes += insolvency_notes

    # If a day is given and it is early enough in any case, the office hours more than a year later are of no interest.
    soon = step is not None and (twelve.end.day - step).days < 366
    notes += twelve.note() if twelve.on_file or twelve.unsure or soon else []
    notes += _closed_that_day(calendar, "step_date", step, twelve, free, order)
    if twelve.end.day != twelve.end.later and twelve.status != OVER:
        notes.append(f"The 12 years are taken to include {starts.isoformat()}, because the judgment could be enforced from the start of that day "
                     f"([2021] UKSC 19). Otherwise they would end on {twelve.end.later.isoformat()}.")
    # A clock that is not `free` only decides whether its rule is listed, so closed offices matter there only if they leave its status unclear.
    unsure = (outside or insolvency == "unclear" or _in_closure(calendar, step, twelve) is not None
              or any(period.unsure for period in (twelve, order, free) if period)
              or any(period.status == UNCLEAR for period, _ in clocks))
    if twelve.status == OVER:
        notes.append("In Hong Kong no form of enforcement can be started once the 12 years are over (Re Li Man Hoo [2013] 4 HKLRD 247). "
                     "An acknowledgment or part payment may have started the 12 years again: check with hk_limitation_civil_forum_eval, claim_type "
                     "judgment.")
        if is_writ:
            unsure = True
            notes.append("That case was about bankruptcy petitions. In CACV 238/2013 the Court of Appeal also said that a judgment for possession can be "
                         "enforced for 12 years, but did not have to decide it. [2022] HKDC 756 (para. 44) called it arguable that the 12 years do not "
                         "apply to steps under O. 46, but mentioned neither case.")
            if order and order.status != OVER and leave_order <= twelve.end.day:
                notes.append("Leave was given within the 12 years. No decision was found on whether that is enough for a writ issued after them.")
    if outside:
        notes.append("For enforcement, a registered judgment is treated as given on the day it was registered. It is not settled that the 12 years run "
                     "from that day too. It cannot be enforced while its registration can still be set aside.")
    if method == "charging_order":
        notes.append("This is about applying for the charging order. It is not settled what time limit applies to a later sale of the property "
                     "([2022] HKDC 636 and [2024] HKCFI 687, para. 117).")
    interest = None
    if step and method in FOR_MONEY and twelve.status != OVER:
        interest = _interest_from(judgment, step, rule["interest_years"])
        if interest > judgment and method == "money_writ":
            notes.append("interest_from counts back from step_date. It is not settled whether the 6 years count back from the application for leave "
                         "instead, if that was earlier.")
    return {
        "enforcement_by": method,
        "leave_needed": needed,
        "leave_rules": reasons,
        "without_leave": free.receipt() if free else None,
        "leave_order": order.receipt() if order else None,
        "twelve_years": twelve.receipt(),
        "interest_from": interest.isoformat() if interest else None,
        "sections": ["Cap. 347 s. 4(4)", *(["Cap. 4A and Cap. 336H O. 46 rr. 2 to 4"] if is_writ else []),
                     *([OTHER_SECTIONS[method]] if method in OTHER_SECTIONS else []), *([DEBTOR_STATUS[debtor][1]] if debtor else [])],
        "scope_note": "The rules are the same in the High Court and the District Court. leave_needed covers only O. 45, 46 and 113 and "
                      "debtor_status, so give debtor_status if the debtor is insolvent. without_leave covers only O. 46 and 113. In each period, "
                      "status compares step_date with the period, and certainly_over_after allows for closed offices and unsettled points. "
                      "last_open_day is null if the open days are not on file. A gale or black rainstorm warning can also close the offices. A writ "
                      "of possession or delivery can also enforce a sum of money: use money_writ for the interest on it. No decision was found on a "
                      "writ that is issued within the 12 years but carried out or extended after them.",
        "notes": list(dict.fromkeys(notes)),  # Two periods can end on the same day.
        "verification_tier": TIER1 if unsure else TIER3,
    }


# --- Writ ---------------------------------------------------------------------------------------------


def _order_dates(args: dict[str, Any]) -> list[date]:
    raw = args.get("extension_order_dates")
    if raw is None:
        return []
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_ORDERS:
        raise ValueError(f"extension_order_dates must be a list of 1 to {MAX_ORDERS} dates.")
    days = [_as_date(item, "extension_order_dates") for item in raw]
    if any(after <= before for before, after in zip(days, days[1:])):
        raise ValueError("extension_order_dates must be in order, earliest first, without repeats.")
    return days


def _writ(args: dict[str, Any], facts: dict[str, Any], calendar: _Calendar) -> dict[str, Any]:
    rule = facts["writ"]
    issued, orders, today = _date(args, "issue_date"), _order_dates(args), _date(args, "check_date")
    summons, ended = _date(args, "interpleader_summons_date"), _date(args, "interpleader_ended_date")
    if ended and not summons:
        raise ValueError("interpleader_ended_date needs interpleader_summons_date.")
    _not_before(orders[0] if orders else None, "extension_order_dates", issued, "issue_date")
    _not_before(summons, "interpleader_summons_date", issued, "issue_date")
    _not_before(ended, "interpleader_ended_date", summons, "interpleader_summons_date")
    for day, field in ((issued, "issue_date"), (orders[-1] if orders else None, "extension_order_dates"),
                       (summons, "interpleader_summons_date"), (ended, "interpleader_ended_date")):
        _not_before(today, "check_date", day, field)

    def runs_to(first: date, months: int) -> date:
        """The last day of a period of months that begins with `first`."""
        return _years(first, months // 12, True).day

    notes: list[str] = []
    until: date | None = runs_to(issued, rule["valid_months"])
    late_orders = []
    for order in (day for day in orders if summons is None or day <= summons):
        late_orders += [order] if order > until else []
        until = max(until, runs_to(order, rule["extension_months"]))
    if summons:
        if summons > until:
            raise ValueError(f"The writ had run out on {until.isoformat()}, before the interpleader summons, so the summons did not extend it. Leave out "
                             "the interpleader dates. If a later order revived the writ, the rules do not say whether the summons then counts.")
        until = _years(ended, rule["after_interpleader_months"] // 12).day if ended else None  # Later than any earlier end.
        for order in (day for day in orders if day > summons and until):
            late_orders += [order] if order > until else []
            until = max(until, runs_to(order, rule["extension_months"]))
    extension = _Period(calendar, _End(until - DAY, until), today) if until else None
    if until is None:
        notes.append("The writ stays valid until 12 months after the interpleader proceedings end (O. 46 r. 8(6)).")
    for order in late_orders:
        notes.append(f"The order of {order.isoformat()} was made after the writ had run out. Check that the application was made in time, or that the "
                     "court allowed a later one (O. 46 r. 8(2)). The rules do not say whether the writ was valid in between.")
    if orders:
        notes.append("Before an extended writ is carried out, it must be sealed again with the date of the order, or the bailiff must be given a sealed "
                     "notice of the order (O. 46 r. 8(3)). It keeps its original priority (O. 46 r. 8(4)).")
    if extension:
        notes += extension.note()
        if extension.status == OVER:
            notes.append("It is now too late to apply for an extension, unless the court allows a later application (O. 46 r. 8(2)).")
        else:
            safe, before = extension.safe.isoformat(), until.isoformat()
            if not extension.too_late:
                advice = f"Apply before {before}."
            elif extension.on_file:
                advice = f"The last safe day to apply was {safe}. If no application was made by then, also ask the court to allow a later one."
            else:
                advice = (f"An application made by {safe} was certainly in time. If none was made before {before}, also ask the court to allow a later "
                          "one.")
            notes.append(f"{advice} The English text of O. 46 r. 8(2) also allows {before}, but the Chinese text asks for an application before it, and "
                         "both texts are equally authentic.")
            notes += _closed_that_day(calendar, "check_date", today, extension)
    return {
        "valid_until": until.isoformat() if until else None,
        "writ_status": None if today is None else "valid" if until is None or today <= until else "run_out",
        "apply_to_extend": extension.receipt() if extension else None,
        "sections": ["Cap. 4A and Cap. 336H O. 46 r. 8"],
        "scope_note": "An extension lasts 12 months from the day of the order, not from the day the writ would have run out, so an early order gives less "
                      "time. In apply_to_extend, status compares check_date with the time to apply, and certainly_over_after allows for closed "
                      "offices. last_open_day is null if the open days are not on file. A writ that has been fully carried out cannot be extended.",
        "notes": notes,
        "verification_tier": TIER1 if extension and (extension.unsure or _in_closure(calendar, today, extension)) else TIER3,
    }


# --- Service ------------------------------------------------------------------------------------------


def _counted(calendar: _Calendar, start: date, days: int, step: int) -> date:
    """The day reached by counting `days` days from `start`, without Saturdays and general holidays (O. 3 r. 2(5)). `start` does not count."""
    day = start
    while days:
        day += step * DAY
        days -= not calendar.closed(day)
    return day


def _judge(day: date, safe: date, other: date) -> str:
    return IN_TIME if day <= safe else UNCLEAR if day <= other else "late"


def _service(args: dict[str, Any], facts: dict[str, Any], calendar: _Calendar) -> dict[str, Any]:
    rule = facts["service"]
    process, hearing = req_enum(args, "process", PROCESSES), _date(args, "hearing_date")
    for_garnishee = process == "garnishee"
    _only_for(args, process, *(("documents_served_date",) if for_garnishee
                               else ("judgment_sum_cents", "garnishee_served_date", "debtor_served_date")))
    on_garnishee, on_debtor = _date(args, "garnishee_served_date"), _date(args, "debtor_served_date")
    documents = _date(args, "documents_served_date")
    total = req_int(args, "judgment_sum_cents", min_val=1, max_val=MAX_CENTS) if "judgment_sum_cents" in args else None
    if on_debtor and not on_garnishee:
        raise ValueError("debtor_served_date needs garnishee_served_date, because the garnishee must be served first.")
    _not_before(on_debtor, "debtor_served_date", on_garnishee, "garnishee_served_date")
    for day, field in ((on_garnishee, "garnishee_served_date"), (on_debtor, "debtor_served_date"), (documents, "documents_served_date")):
        if day and day >= hearing:
            raise ValueError(f"{field} must be before hearing_date.")

    def on_file(*days: date) -> None:
        if missing := sorted({day.year for day in days} - calendar.covered):
            raise ValueError(f"The public holidays for {', '.join(map(str, missing))} are not on file, so the days cannot be counted.")

    on_file(hearing, *(day for day in (on_garnishee, on_debtor, documents) if day))
    if calendar.closed(hearing):
        raise ValueError("hearing_date is a Saturday, Sunday or public holiday. Check the date.")
    days_before = rule["debtor_days_before_hearing" if for_garnishee else "charging_order_days_before_hearing"]
    # The cautious view leaves out the day of service, so one more counted day must pass.
    other_by = _counted(calendar, hearing, days_before, -1)
    by = _counted(calendar, hearing, days_before + 1, -1)
    on_file(by)
    notes: list[str] = []
    statuses: list[str | None] = []
    result: dict[str, Any]
    if for_garnishee:
        fifteen, after = rule["garnishee_days_before_hearing"], rule["debtor_days_after_garnishee"]
        other_first = min(hearing - fifteen * DAY, _counted(calendar, other_by, after, -1))
        first = min(calendar.nearest_open(hearing - (fifteen + 1) * DAY, -1), _counted(calendar, by, after + 1, -1))
        on_file(first)
        start = other_start = None
        fifteen_status = debtor_status = None
        if on_garnishee:
            fifteen_status = _judge(on_garnishee, hearing - (fifteen + 1) * DAY, hearing - fifteen * DAY)
            # Service on a Saturday or holiday counts from the next open day (O. 65 r. 7).
            deemed = calendar.nearest_open(on_garnishee, 1)
            other_start, start = _counted(calendar, deemed, after, 1), _counted(calendar, deemed, after + 1, 1)
            on_file(start)
            if other_start > other_by:
                notes.append("The garnishee was served too late for the judgment debtor to be served in time. Ask the court for a later hearing or a "
                             "different direction (O. 49 r. 3(1)).")
            elif start > by:
                statuses.append(UNCLEAR)
                notes.append("The judgment debtor can be served in time only if a day of service itself counts, which is not settled. Ask the court for a "
                             "later hearing or a direction (O. 49 r. 3(1)).")
        if on_debtor:
            debtor_status = "too_soon" if on_debtor < other_start else _judge(on_debtor, by, other_by)
            if debtor_status == IN_TIME and on_debtor < start:
                debtor_status = UNCLEAR
        statuses += [fifteen_status, debtor_status]
        result = {
            "judgment_large_enough": None if total is None else total >= rule["garnishee_min_judgment_cents"],
            "garnishee": {"serve_by": first.isoformat(), "serve_by_on_other_view": other_first.isoformat(), "fifteen_day_status": fifteen_status},
            "debtor": {
                "serve_from": start.isoformat() if start else None,
                "serve_from_on_other_view": other_start.isoformat() if other_start else None,
                "serve_by": by.isoformat(), "serve_by_on_other_view": other_by.isoformat(), "status": debtor_status,
            },
            "documents": None,
            "sections": ["Cap. 4A and Cap. 336H O. 49 rr. 1 and 3", "O. 3 r. 2", "O. 65 rr. 7 and 10"],
        }
        notes.append("Serve the garnishee in person first. The debt is frozen in the garnishee's hands from then on (O. 49 r. 3(2)). serve_by for the "
                     "garnishee leaves enough time to serve the judgment debtor afterwards, and that needs more than the 15 days in the rule.")
        if total is not None and total < rule["garnishee_min_judgment_cents"]:
            notes.append("A garnishee order needs a judgment for at least HK$1,000 (O. 49 r. 1(1)).")
    else:
        status = _judge(documents, by, other_by) if documents else None
        statuses.append(status)
        result = {
            "judgment_large_enough": None, "garnishee": None, "debtor": None,
            "documents": {"serve_by": by.isoformat(), "serve_by_on_other_view": other_by.isoformat(), "status": status},
            "sections": ["Cap. 4A and Cap. 336H O. 50 r. 2", "O. 3 r. 2", "O. 65 rr. 7 and 10"],
        }
    if any(day and day.weekday() == SUNDAY for day in (on_garnishee, on_debtor, documents)):
        statuses.append(UNCLEAR)
        notes.append("Documents may not be served on a Sunday without the court's leave, except electronically (O. 65 r. 10). Check whether that service "
                     "counts.")
    if {"late", "too_soon"} & set(statuses):
        notes.append("The court can shorten the time or direct otherwise (O. 3 r. 5).")
    return {
        "process": process,
        "hearing_date": hearing.isoformat(),
        **result,
        "scope_note": "A period of 7 days or less leaves out Saturdays, Sundays and other general holidays, and days with a gale or black rainstorm warning "
                      "(O. 3 r. 2(5)). Such warnings are not known in advance, so serve earlier if you can. The rules do not say clear days, and no "
                      "decision was found on whether the day of service itself counts. serve_by and serve_from leave it out, to be safe. Serve by "
                      "4 p.m. (O. 65 r. 7).",
        "notes": notes,
        "verification_tier": TIER1 if UNCLEAR in statuses else TIER3,
    }


_EVALUATORS = {"enforce": _enforce, "writ": _writ, "service": _service}


def handle_hk_judgment_execution_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - {"mode", *_FIELDS[mode]}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    if missing := [key for key in _REQUIRED[mode] if key not in arguments]:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    calendar = _Calendar(load_fact_json(LIMITATION_FACT_FILE)["limitation"]["registry_closures"])
    result = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE), calendar)
    return {
        "ok": True, "mode": mode, **result,
        "lean_theorems": list(LEAN_THEOREMS[mode]) if result["verification_tier"] == TIER3 else [],
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(LIMITATION_FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }


HANDLERS = {TOOL: handle_hk_judgment_execution_eval}
