"""Cap. 57 notice of termination and payment instead of it (ss. 5-8A), and lay-off (s. 31E)."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date
from hk_rules_mcp.rules.cap57_eoy_deductions_wages import _reference_periods
from hk_rules_mcp.rules.fdh_id407_statutory_package import _month_of_notice_ends

PACK = "statutes"
TOOL = "hk_cap57_notice_layoff_eval"
FACT_FILE = "facts/cap57_notice_layoff_gates.json"
STATUTORY_CUTOFFS = {"cap57_notice_pay_12_month_average": "2007-07-13"}

MAX_CENTS = 10**15
MAX_WEEKS = 104
MODES = ("termination_notice", "lay_off")
TERMS = ("open_ended", "signed_fixed_term", "other_fixed_term")
MAX_NOTICE = {"days": 366, "weeks": 104, "months": 24}

_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_DATE = {"type": "string", "format": "date"}
_NOTICE = {
    "employment_start_date": {**_DATE, "description": "First day of the employment."},
    "notice_date": {
        **_DATE,
        "description": "Day notice is given. If none is given, the day the contract is ended. Not before 2007-07-13.",
    },
    "last_day": {
        **_DATE,
        "description": "Last day of the employment, only if notice is given on notice_date. Used to find any shortfall. Omit to "
                       "get the payment for no notice at all.",
    },
    "on_probation": {
        "type": "boolean", "description": "The contract expressly provides for probation, and it has not ended on notice_date.",
    },
    "has_continuous_contract": {"type": "boolean"},
    "agreed_notice_length": {
        "type": "integer", "minimum": 0, "maximum": MAX_NOTICE["days"],
        "description": "Length of notice in the contract, for the stage the employment has reached (some contracts have a "
                       "shorter one for probation). Omit it and the unit if the contract does not say. Use 0 days if it says "
                       "no notice is needed.",
    },
    "agreed_notice_unit": {"type": "string", "enum": list(MAX_NOTICE)},
    "contract_term": {
        "type": "string", "enum": list(TERMS),
        "description": "other_fixed_term: over one month, but not in writing signed by both sides, or a manual worker's term of "
                       "6 months or more. It counts as running from month to month (s. 5(2) and (3)). signed_fixed_term: any "
                       "other fixed term. open_ended is assumed if omitted.",
    },
    "average_daily_wages_cents": {
        **_CENTS, "description": "Average daily wages under s. 7(1A)-(1D), if already known. For notice in days or weeks.",
    },
    "average_monthly_wages_cents": {
        **_CENTS, "description": "Average monthly wages under s. 7(1A)-(1D), if already known. For notice in months.",
    },
    "reference_wages_cents": {
        **_CENTS,
        "description": "Or: all wages (s. 2) for the reference period, including disregarded_wages_cents. Not basic pay alone: "
                       "commission and allowances count. Overtime pay counts only if it is constant, or averages at least 20% "
                       "of the monthly wages (s. 7(4)).",
    },
    "reference_period_start": {
        **_DATE, "description": "12 months before the end of the reference period, or employment_start_date if later.",
    },
    "reference_period_end": {
        **_DATE,
        "description": "The day before notice_date (s. 7(1A)), or the end of the previous month (Concise Guide Appendix 1).",
    },
    "disregarded_days": {
        "type": "integer", "minimum": 0, "maximum": 365,
        "description": "Days in it that were paid at less than full wages because of leave, rest days, holidays, a work injury, "
                       "or no work being provided (s. 7(1B)).",
    },
    "disregarded_wages_cents": {
        **_CENTS, "description": "Wages paid for those days. Required with disregarded_days; may be 0.",
    },
    "unpaid_days_in_notice": {
        "type": "integer", "minimum": 0, "maximum": 728,
        "description": "For notice in days or weeks, with wages: days in the whole notice period that would not normally be "
                       "paid, such as unpaid rest days. 0 if every day is paid.",
    },
}
_LAY_OFF = {
    "pay_depends_on_work": {
        "type": "boolean",
        "description": "Under the contract, pay depends on the employer providing work of the kind the employee does.",
    },
    "first_week_start": {
        **_DATE, "description": "The Sunday on which the first week starts (s. 2: a week ends on Saturday). From 1997-07-01.",
    },
    "weeks": {
        "type": "array", "minItems": 4, "maxItems": MAX_WEEKS,
        "description": "Consecutive weeks, in order. The 26-week test needs at least 26.",
        "items": {
            "type": "object",
            "properties": {
                "normal_working_days": {
                    "type": "integer", "minimum": 0, "maximum": 7,
                    "description": "Leave out rest days, statutory holidays, annual leave and days of a lock-out (s. 31E(1A)).",
                },
                "days_without_work": {
                    "type": "integer", "minimum": 0, "maximum": 7,
                    "description": "Normal working days with no work of that kind, and less than the full wages for the day.",
                },
                "days_without_work_paid_in_full": {
                    "type": "integer", "minimum": 0, "maximum": 7,
                    "description": "Other normal working days with no work, paid as if there had been work. Omit if none.",
                },
            },
            "required": ["normal_working_days", "days_without_work"],
            "additionalProperties": False,
        },
    },
}
_FIELDS = {"termination_notice": _NOTICE, "lay_off": _LAY_OFF}
_REQUIRED = {
    "termination_notice": ["employment_start_date", "notice_date", "on_probation", "has_continuous_contract"],
    "lay_off": ["pay_depends_on_work", "first_week_start", "weeks"],
}
_AVERAGES = {"average_daily_wages_cents", "average_monthly_wages_cents"}
_REFERENCE = {"reference_period_start", "reference_period_end", "disregarded_days", "disregarded_wages_cents"}

TOOLS = [{
    "name": TOOL,
    "description": "Cap. 57: how much notice either side must give to end an employment contract, and the payment instead of it "
                   "(ss. 5-8A), or whether an employee has been laid off (s. 31E). Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES)
                               + " Fields of another mode are rejected.",
            },
            **_NOTICE, **_LAY_OFF,
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]


def _date(args: dict[str, Any], key: str) -> date:
    return req_iso_date(args.get(key), key)


def _notice_ends(given: date, length: int, unit: str) -> tuple[date, date]:
    """Last day of the notice, with its months counted one after another and then all together."""
    if unit != "months":  # Cap. 1 s. 71(1)(a) leaves out the day notice is given.
        return (end := given + timedelta(days=length * (7 if unit == "weeks" else 1))), end
    end = given - timedelta(days=1)
    for _ in range(length):  # s. 6(4), one month after another. A month includes the day notice is given.
        end = _month_of_notice_ends(end + timedelta(days=1))
    index = given.year * 12 + given.month - 1 + length
    year, month = index // 12, index % 12 + 1
    last = monthrange(year, month)[1]
    to_month_end = given.day > last or given.day == monthrange(given.year, given.month)[1]
    return end, date(year, month, last) if to_month_end else date(year, month, given.day) - timedelta(days=1)


def _required_notice(
    args: dict[str, Any], facts: dict[str, Any], probation: bool, free: bool,
) -> tuple[int | None, str | None, str, str, list[str]]:
    """Length, unit, section, basis and notes. A length of None means that the Ordinance sets none."""
    continuous = req_bool(args, "has_continuous_contract", default=False)
    if ("agreed_notice_length" in args) != ("agreed_notice_unit" in args):
        raise ValueError("Supply agreed_notice_length and agreed_notice_unit together.")
    agreed = None
    if "agreed_notice_unit" in args:
        unit = req_enum(args, "agreed_notice_unit", tuple(MAX_NOTICE))
        agreed = req_int(args, "agreed_notice_length", min_val=0 if unit == "days" else 1, max_val=MAX_NOTICE[unit])
    term = req_enum(args, "contract_term", TERMS, default="open_ended")
    # s. 5(1) needs a continuous contract with no express agreement to the contrary. s. 5(2) and (3) do not.
    monthly = term == "other_fixed_term" or (continuous and term == "open_ended")
    least = facts["minimum_notice_days"]
    if free:
        return 0, "days", "6(3)(a)" if agreed is None else "6(3A)(a)", "first_month_of_probation", []
    if agreed is not None:
        section = "6(3A)(b)" if probation else "6(2)(b)" if monthly else "6(2)(c)"
        if (probation or continuous or monthly) and unit == "days" and agreed < least:
            notes = [] if agreed or probation else [
                "The contract says that no notice is needed. This treats that as an agreed period of 0 days, so the 7-day "
                "minimum applies. If it counts as no agreed length, "
                + ("the notice is 1 month." if monthly else "the Ordinance does not set one.")
            ]
            return least, "days", section, "statutory_minimum", notes
        return agreed, unit, section, "contract", []
    if probation:
        return least, "days", "6(3)(b)", "statutory_minimum", []
    if monthly:
        return facts["default_notice_months"], "months", "6(2)(a)", "statutory_default", []
    why = "The one-month default is for contracts that count as running from month to month (s. 5). " + (
        "A signed fixed term does not." if term == "signed_fixed_term" else
        "Without a continuous contract, only some fixed terms do: see contract_term."
    )
    return None, None, "6(2)(c)", "none_set", [
        f"{why} The contract does not give a length, and neither does the Ordinance. The common law may require reasonable "
        "notice, or may not allow notice at all."
    ]


def _wages(args: dict[str, Any], hired: date, given: date, unit: str) -> tuple[int, int] | None:
    """Average daily or monthly wages as an exact fraction (s. 7(1A)-(1B)), or None if no wages are given."""
    known, wanted = _AVERAGES & args.keys(), f"average_{'monthly' if unit == 'months' else 'daily'}_wages_cents"
    if known:
        if len(known) > 1 or "reference_wages_cents" in args or _REFERENCE & args.keys():
            raise ValueError("Supply one average or the reference wages, not both.")
        if wanted not in args:
            raise ValueError(f"The notice is in {unit}, so s. 7(1A) needs {wanted}.")
        return req_int(args, wanted, max_val=MAX_CENTS), 1
    if "reference_wages_cents" not in args:
        if _REFERENCE & args.keys():
            raise ValueError("Reference period fields need reference_wages_cents.")
        return None
    if not {"reference_period_start", "reference_period_end"} <= args.keys():
        raise ValueError("reference_wages_cents needs reference_period_start and reference_period_end.")
    if ("disregarded_days" in args) != ("disregarded_wages_cents" in args):
        raise ValueError("disregarded_days and disregarded_wages_cents go together.")
    start, end = _date(args, "reference_period_start"), _date(args, "reference_period_end")
    periods = _reference_periods(hired, given)
    if (start, end) not in periods:
        expected = " or ".join(f"{a.isoformat()} to {b.isoformat()}" for a, b in periods) or "none before notice_date"
        raise ValueError(f"The reference period does not fit notice_date. Expected: {expected}.")
    days = (end - start).days + 1
    wages = req_int(args, "reference_wages_cents", max_val=MAX_CENTS)
    off_wages = req_int(args, "disregarded_wages_cents", default=0, max_val=MAX_CENTS)
    off_days = req_int(args, "disregarded_days", default=0, max_val=365)
    if off_days >= days or off_wages > wages or (off_wages and not off_days):
        raise ValueError("The disregarded days and wages must be part of the reference period.")
    if unit != "months":
        return wages - off_wages, days - off_days
    months = periods[start, end]
    if months is None:
        raise ValueError("The reference period is not clearly a whole number of calendar months, and neither the Ordinance nor "
                         "the Concise Guide says how to count the rest. Supply average_monthly_wages_cents instead.")
    return (wages - off_wages) * days, months * (days - off_days)


def _nearest(numerator: int, denominator: int) -> int:
    return (2 * numerator + denominator) // (2 * denominator)


def _termination_notice(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    hired, given = _date(args, "employment_start_date"), _date(args, "notice_date")
    last_day = _date(args, "last_day") if "last_day" in args else None
    if given.isoformat() < facts["average_wages_from"]:
        raise ValueError("Contracts ended before 2007-07-13 are not supported.")
    if not hired <= given <= (last_day or given):
        raise ValueError("The dates must be in this order: employment_start_date, notice_date, last_day.")
    for key in (*_AVERAGES, "reference_wages_cents", "disregarded_wages_cents", "disregarded_days", "unpaid_days_in_notice"):
        if key in args:  # Checked here because no wages are used if no notice is needed.
            req_int(args, key, max_val=_NOTICE[key]["maximum"])
    for key in ("reference_period_start", "reference_period_end"):
        if key in args:
            _date(args, key)
    probation = req_bool(args, "on_probation", default=False)
    free_until, _ = _notice_ends(hired, facts["probation_free_months"], "months")
    free = probation and (last_day or given) <= free_until
    length, unit, section, basis, notes = _required_notice(args, facts, probation, free)
    if probation and given <= free_until and not free:
        notes.append("Notice was given in the first month of probation, but the contract ends after that month. This requires "
                     "the notice for a contract ended after the first month. If s. 6(3) and (3A) look to the day of the notice, "
                     "none is needed.")
    out: dict[str, Any] = {
        "rule_id": "labour.cap57.termination_notice", "section": section, "notice_basis": basis,
        "required_notice_length": length, "required_notice_unit": unit,
        **({"first_month_of_probation_ends": free_until.isoformat()} if probation else {}),
    }
    if "contract_term" not in args and (basis == "statutory_default" or (section == "6(2)(c)" and unit == "days"
                                                                         and length < facts["minimum_notice_days"])):
        out["term_note"] = "Assumes no fixed term. A fixed term may need different notice: see contract_term."
    if length is None:
        return {**out, "payment_note": "No payment is worked out, because the Ordinance does not give the length."}, notes

    ends, together = _notice_ends(given, length, unit)
    if ends != together:
        notes.append("This counts each month of notice in turn (s. 6(4)), which gives the later date. Counted together, the "
                     f"notice ends on {together.isoformat()}. The Ordinance does not say how to count several months.")
    out |= {
        "earliest_last_day_with_notice": ends.isoformat(),
        "notice_note": "Annual leave and maternity leave do not count towards notice (s. 6(2A) and (2B)). A month includes the "
                       "day notice is given (s. 6(4)); days and weeks do not (Cap. 1 s. 71(1)(a)). If a period of days ends on "
                       "a public holiday, allow another day: s. 71(1)(b) may extend it.",
        "exceptions_note": "No notice is needed for summary dismissal (s. 9) or if the employee leaves under s. 10. An employee "
                           "who leaves over wages more than one month late is owed the payment for no notice (s. 10A). An "
                           "employer may not dismiss an employee who has given notice of pregnancy (s. 15, with an exception in "
                           "the first 12 weeks of probation) or on a paid sickness day (s. 33(4B)), or in some other cases.",
    }
    short = days = 0
    if last_day:
        short = max(0, (ends - last_day).days)
        days = (ends - given).days + (unit == "months")
        out |= {"last_day": last_day.isoformat(), "notice_is_long_enough": not short, "days_short": short}
    wages = _wages(args, hired, given, unit) if length else None
    if wages is None:
        if "unpaid_days_in_notice" in args and length:
            raise ValueError("unpaid_days_in_notice needs wages.")
        return {**out, **({} if length else {"payment_instead_of_notice_cents": 0})}, notes
    count, per = wages
    if unit == "months":
        if "unpaid_days_in_notice" in args:
            raise ValueError("unpaid_days_in_notice is only for notice in days or weeks.")
        paid = length
    else:
        if "unpaid_days_in_notice" not in args:
            raise ValueError("Notice in days or weeks needs unpaid_days_in_notice: 0 if every day would be paid (s. 7(1A)(a)).")
        whole = length * (7 if unit == "weeks" else 1)
        paid = whole - req_int(args, "unpaid_days_in_notice", max_val=whole)
    amount = _nearest(count * paid * (short if last_day else 1), per * (days if last_day else 1))
    out |= {
        f"average_{'monthly' if unit == 'months' else 'daily'}_wages_cents": _nearest(count, per),
        **({} if unit == "months" else {"paid_days_in_notice": paid}),
        "payment_instead_of_notice_cents": amount,
        "payment_section": "7(2) and 8A(2)" if last_day else "7(1A) and 8A(1)",
        "payment_note": "Paid by the side that ends the contract to the other. Worked out exactly and rounded once, to the "
                        "nearest cent. The Ordinance does not say how to round.",
    }
    if unit == "months" and args.get("disregarded_days"):
        out["average_note"] = ("The months are not rounded. Example 4 in Appendix 1 of the Concise Guide rounds them to one "
                               "decimal place, which gives a slightly different average.")
    return out, notes


def _weeks(args: dict[str, Any]) -> list[tuple[int, int, int]]:
    raw = args["weeks"]
    if not isinstance(raw, list) or not 4 <= len(raw) <= MAX_WEEKS:
        raise ValueError(f"weeks must be a list of 4 to {MAX_WEEKS} weeks.")
    allowed = _LAY_OFF["weeks"]["items"]["properties"].keys()
    rows = []
    for number, week in enumerate(raw, 1):
        if not isinstance(week, dict) or week.keys() - allowed or any(value is None for value in week.values()):
            raise ValueError(f"Week {number} must be an object with only {', '.join(allowed)}.")
        normal = req_int(week, "normal_working_days", max_val=7)
        unpaid = req_int(week, "days_without_work", max_val=7)
        in_full = req_int(week, "days_without_work_paid_in_full", default=0, max_val=7)
        if unpaid + in_full > normal:
            raise ValueError(f"Week {number} has more days without work than normal working days.")
        rows.append((normal, unpaid, in_full))
    return rows


def _lay_off(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    depends = req_bool(args, "pay_depends_on_work", default=False)
    first, rows = _date(args, "first_week_start"), _weeks(args)
    if first.isoweekday() != 7:
        raise ValueError("first_week_start must be a Sunday: a week runs from Sunday to Saturday (s. 2).")
    if first.isoformat() < facts["layoff_supported_from"]:
        raise ValueError("Weeks before July 1997 are not supported.")
    out: dict[str, Any] = {"rule_id": "labour.cap57.lay_off", "section": "31E"}
    if not depends:
        return {
            **out, "result": "not_covered",
            "reason": "s. 31E(1) only covers contracts under which pay depends on work being provided. For other contracts, "
                      "wages are still due under the contract if the employer has no work.",
        }, []

    tests, over, over_in_words = [], set(), set()
    for test in facts["layoff_tests"]:
        size, top, bottom = test["weeks"], test["share_numerator"], test["share_denominator"]
        windows = []
        for start in range(len(rows) - size + 1):
            normal, unpaid, in_full = (sum(column) for column in zip(*rows[start:start + size]))
            begin = first + timedelta(days=7 * start)
            end = begin + timedelta(days=7 * size - 1)
            exceeds = unpaid * bottom > normal * top
            if exceeds:
                over.add((size, end))
            if unpaid and (unpaid + in_full) * bottom > normal * top:
                over_in_words.add((size, end))
            windows.append((exceeds, normal, unpaid, begin, end))
        row: dict[str, Any] = {"weeks": size, "limit": f"more than {top}/{bottom}", "periods_tested": len(windows)}
        if windows:
            hits = [w for w in windows if w[0]]
            # The first period over the limit, or else the one with the highest share.
            shown = hits[0] if hits else windows[0]
            for w in () if hits else windows:
                if w[2] * max(shown[1], 1) > shown[2] * max(w[1], 1):
                    shown = w
            row |= {
                "over_limit": bool(hits), "period_start": shown[3].isoformat(), "period_end": shown[4].isoformat(),
                "normal_working_days": shown[1], "days_without_work": shown[2],
            }
        else:
            row["over_limit"] = None
        tests.append(row)
    notes = []
    if over != over_in_words:
        notes.append("Some days without work were paid in full. This leaves them out, as the Labour Department does (Concise "
                     "Guide Chapter 11). On the words of s. 31E(1), every day without work counts unless all of them were paid, "
                     "which gives a different result for at least one period.")
    ends = sorted(end for _, end in over)
    return {
        **out, "result": "laid_off" if over else "unclear" if over_in_words else "not_laid_off", "tests": tests,
        "first_relevant_date": ends[0].isoformat() if ends else None,
        "last_relevant_date": ends[-1].isoformat() if ends else None,
        **({} if ends or tests[-1]["periods_tested"] else {
            "weeks_note": "The 26-week test was not done, because it needs at least 26 weeks.",
        }),
        "severance_note": "A laid-off employee is owed a severance payment only with at least 24 months under a continuous "
                          "contract ending with the relevant date (s. 31B(1)), and must claim it within 3 months beginning with "
                          "that date (s. 31N). Some relatives of the employer and outworkers are left out (s. 31F). Use "
                          "hk_severance_lsp_eval for the amount.",
    }, notes


_EVALUATORS = {"termination_notice": _termination_notice, "lay_off": _lay_off}


def handle_hk_cap57_notice_layoff_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, notes = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE))
    return {
        "ok": True, "mode": mode,
        "verification_tier": "tier1_official_vectors" if notes else "tier2_boundary_swept",
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: handle_hk_cap57_notice_layoff_eval}
