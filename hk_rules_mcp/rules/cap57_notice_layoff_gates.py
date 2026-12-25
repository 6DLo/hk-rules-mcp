"""Cap. 57 notice of termination and payment instead of it (ss. 5-8A), and lay-off (s. 31E)."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date
from hk_rules_mcp.rules.cap57_eoy_deductions_wages import _move_on, _reference_periods
from hk_rules_mcp.rules.fdh_id407_statutory_package import _month_of_notice_ends

PACK = "statutes"
TOOL = "hk_cap57_notice_layoff_eval"
FACT_FILE = "facts/cap57_notice_layoff_gates.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
STATUTORY_CUTOFFS = {"cap57_notice_pay_12_month_average": "2007-07-13"}

NOTICE_LEAN_THEOREMS: tuple[str, ...] = (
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
    "HKRules.Rules.Cap57.NoticeLayoff.notice_tier_stepdown_honesty",
)
LAYOFF_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap57.NoticeLayoff.layoff_not_covered_when_pay_independent",
    "HKRules.Rules.Cap57.NoticeLayoff.layoff_all_paid_in_full_zero_counted",
    "HKRules.Rules.Cap57.NoticeLayoff.layoff_strict_threshold_iff",
    "HKRules.Rules.Cap57.NoticeLayoff.layoff_four_week_exact_half_not_over",
    "HKRules.Rules.Cap57.NoticeLayoff.layoff_twenty_six_week_exact_third_not_over",
    "HKRules.Rules.Cap57.NoticeLayoff.layoff_under_26_weeks_no_26_test",
    "HKRules.Rules.Cap57.NoticeLayoff.layoff_result_laid_off_iff_relevant_date",
    "HKRules.Rules.Cap57.NoticeLayoff.layoff_guide_diff_iff_tier1",
    "HKRules.Rules.Cap57.NoticeLayoff.notice_tier_stepdown_honesty",
)
_LEAN_THEOREMS: dict[str, tuple[str, ...]] = {
    "termination_notice": NOTICE_LEAN_THEOREMS,
    "lay_off": LAYOFF_LEAN_THEOREMS,
}

MAX_CENTS = 10**15
MAX_WEEKS = 104
SHORT_PERIOD_DAYS = 6  # Cap. 1 s. 71(1)(d)
MODES = ("termination_notice", "lay_off")
TERMS = ("open_ended", "fixed_term", "fixed_term_treated_as_monthly")
MAX_NOTICE = {"days": 366, "weeks": 104, "months": 24}

_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_DATE = {"type": "string", "format": "date"}
_NOTICE = {
    "employment_start_date": {**_DATE, "description": "First day of the employment."},
    "notice_date": {
        **_DATE,
        "description": "Day notice is given. If none is given, the day the contract is ended. Not before 2007-07-13.",
    },
    "notice_ends_on": {
        **_DATE,
        "description": "Last day of the notice as it was given, long enough or not, even if the letter also offered pay for the rest of "
                       "the required notice. Omit if no notice was given.",
    },
    "last_day": {
        **_DATE,
        "description": "Only if the employment ended before notice_ends_on: its last day. The payment assumes that the side that gave "
                       "notice ended it early.",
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
        "description": "fixed_term_treated_as_monthly: a term over one month that is not in writing signed by both sides, or a "
                       "manual worker's term of 6 months or more (s. 5(2) and (3)). fixed_term: any other fixed "
                       "term. open_ended is assumed if omitted.",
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
        **_DATE, "description": "First day of the 12 months up to reference_period_end, or employment_start_date if later.",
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
                    "description": "Normal working days on which the employer provided no work of that kind, paid or not.",
                },
                "days_paid_in_full": {
                    "type": "integer", "minimum": 0, "maximum": 7,
                    "description": "How many days_without_work were paid as if there had been work. Omit if none.",
                },
                "days_paid_in_part": {
                    "type": "integer", "minimum": 0, "maximum": 7,
                    "description": "How many days_without_work were paid something, but less than that. Omit if none.",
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


def _extended_end(given: date, ends: date, closed: set[str]) -> date:
    """Last day of notice in days or weeks if Cap. 1 s. 71(1)(b) and (d) apply to it."""
    if (ends - given).days > SHORT_PERIOD_DAYS:
        return _move_on(ends, closed)
    day = given
    for _ in range((ends - given).days):  # s. 71(1)(d) leaves out every public holiday, not only one on the last day.
        day = _move_on(day + timedelta(days=1), closed)
    return day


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
    monthly = term == "fixed_term_treated_as_monthly" or (continuous and term == "open_ended")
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
        "This fixed term does not." if term == "fixed_term" else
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
    from hk_rules_mcp import mcp_server

    hired, given = _date(args, "employment_start_date"), _date(args, "notice_date")
    stated = _date(args, "notice_ends_on") if "notice_ends_on" in args else None
    if "last_day" in args and stated is None:
        raise ValueError("last_day needs notice_ends_on. If no notice was given, omit both: notice_date is the last day.")
    left = _date(args, "last_day") if "last_day" in args else stated or given
    if given.isoformat() < facts["average_wages_from"]:
        raise ValueError("notice_date before 2007-07-13 is not supported.")
    if not hired <= given <= left <= (stated or left):
        raise ValueError("The dates must be in this order: employment_start_date, notice_date, last_day, notice_ends_on.")
    for key in (*_AVERAGES, "reference_wages_cents", "disregarded_wages_cents", "disregarded_days", "unpaid_days_in_notice"):
        if key in args:  # Checked here because no wages are used if no notice is needed.
            req_int(args, key, max_val=_NOTICE[key]["maximum"])
    for key in ("reference_period_start", "reference_period_end"):
        if key in args:
            _date(args, key)
    probation = req_bool(args, "on_probation", default=False)
    free_until, _ = _notice_ends(hired, facts["probation_free_months"], "months")
    length, unit, section, basis, notes = _required_notice(args, facts, probation, probation and left <= free_until)
    if probation and given <= free_until < left:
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
    out["protection_note"] = (
        "Except under s. 9, an employer may not dismiss an employee who has given notice of pregnancy (s. 15, with another "
        "exception in the first 12 weeks of probation) or on a paid sickness day (s. 33(4B)). Other limits may apply."
    )
    if length is None:
        return {**out, "payment_note": "No payment is worked out, because the Ordinance does not give the length."}, notes

    ends, together = _notice_ends(given, length, unit)
    out |= {"earliest_last_day_with_notice": ends.isoformat()}
    if ends != together:
        notes.append("This counts each month of notice in turn (s. 6(4)), which gives the later date. Counted together, the "
                     f"notice ends on {together.isoformat()}. The Ordinance does not say how to count several months."
                     + (" On that second count, the notice given is long enough" + (
                         " and nothing is due." if left == stated else ".") if stated and together <= stated < ends else ""))
    if length and unit != "months":
        closed = mcp_server.load_holidays().keys()
        extended, moved = _extended_end(given, ends, closed), _move_on(ends, closed)
        short = (ends - given).days <= SHORT_PERIOD_DAYS
        if extended != ends:
            out["last_day_if_extended"] = extended.isoformat()
            if stated is None or stated < extended or left < stated:
                doubt, safer, applies = "it applies", "later", "it applies"
                if short:
                    why = (f"The notice includes a Sunday or another public holiday. Cap. 1 s. 71(1)(d) leaves these days out of a "
                           f"time limit of 6 days or less, so it may extend the notice to {extended.isoformat()}. It speaks of "
                           "doing an act within a time, which may not describe a minimum notice.")
                    if moved != ends:  # s. 71(1)(b) looks only at the last day, so it may apply even if (d) does not.
                        why += (f" Even if it does not apply, s. 71(1)(b) may extend the notice to {moved.isoformat()}, because "
                                f"{ends.isoformat()} is itself a Sunday or another public holiday.")
                        doubt, safer = "either applies", "latest"
                        applies = "either applies" if stated and stated < moved else "s. 71(1)(d) applies"
                else:
                    why = (f"{ends.isoformat()} is a Sunday or another public holiday. Cap. 1 s. 71(1)(b) may extend the notice to "
                           f"{extended.isoformat()}.")
                notes.append(f"{why} No decision was found on whether {doubt} here, so the {safer} day is safer." + (
                    f" If {applies}, the notice given is too short, and the payment for no notice may be due (s. 8A(1))."
                    if stated and ends <= stated < extended else ""))
    if length:
        out |= {
            "notice_note": ("A month includes the day notice is given (s. 6(4)). " if unit == "months" else
                            "The day notice is given is not counted (Cap. 1 s. 71(1)(a)). A gale or black rainstorm warning on "
                            + ("any day of the notice may also extend it (s. 71(1)(d)). " if short else
                               "the last day may also extend the notice (s. 71(1)(b)). "))
            + "Annual leave does not count towards notice given by the employer (s. 6(2A)), but an employee who resigns may take "
              "statutory annual leave during it (Kao, Lee & Yip v Lau Wing, FACV 7/2008). Maternity leave does not count either "
              "(s. 6(2B)); that case did not deal with it.",
            "no_notice_note": "No notice is needed for summary dismissal (s. 9), or if the employee leaves under s. 10 or while "
                              "suspended (s. 11(2)). Either side may waive notice or payment when notice is due (s. 8(a)). An "
                              "employee who leaves over wages more than one month late is owed the payment for no notice "
                              "(s. 10A).",
        }
    due = bool(length)
    if stated:
        enough = stated >= ends
        due = due and not (enough and left == stated)
        out |= {
            "notice_ends_on": stated.isoformat(), "last_day": left.isoformat(), "notice_is_long_enough": enough,
            "days_short": max(0, (ends - stated).days), "days_left_early": (stated - left).days,
        }
    if stated or not length:  # If no notice is given, the payment depends on whether the contract is ended without it.
        out["payment_due"] = due
    wages = _wages(args, hired, given, unit) if length else None
    if wages is None:
        if "unpaid_days_in_notice" in args and length:
            raise ValueError("unpaid_days_in_notice needs wages.")
        return {**out, **({} if due else {"payment_instead_of_notice_cents": 0})}, notes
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
        out["paid_days_in_notice"] = paid
    out[f"average_{'monthly' if unit == 'months' else 'daily'}_wages_cents"] = _nearest(count, per)
    if unit == "months" and args.get("disregarded_days"):
        out["average_note"] = ("The months are not rounded. Example 4 in Appendix 1 of the Concise Guide rounds them to one "
                               "decimal place, which gives a slightly different average.")
    if not due:
        return {**out, "payment_instead_of_notice_cents": 0}, notes

    in_full = _nearest(count * paid, per)
    days = (ends - given).days + (unit == "months")
    in_proportion = _nearest(count * paid * (ends - left).days, per * days)  # Only used if left is before ends.
    if stated is None:
        amount, payment_section = in_full, "7(1A) and 8A(1)"
    elif stated < ends:
        amount, payment_section = in_full, "8A(1)"
        out["payment_if_in_proportion_cents"] = in_proportion
        notes.append("The notice was shorter than required, so this gives the payment for no notice at all. Sections 7(2) and "
                     "8A(2), which take off the time served, only apply after proper notice. No decision was found on this, so "
                     "the amount in proportion to the time not served is also given. That one may fit if the letter also offered pay "
                     "for the rest of the required notice: the Labour Department's sample letters for foreign domestic helpers have a "
                     "line for days of notice and another for days of pay.")
    elif stated == ends:
        amount, payment_section = in_proportion, "7(2) and 8A(2)"
    else:
        amount, payment_section = None, "7(2) and 8A(2)"
        notes.append("The notice was longer than required, and the employment ended before it did. If the side that gave "
                     "notice ended it early, a payment is due for the rest of the notice, but the Ordinance does not say how to work "
                     "it out in proportion to the payment for the required notice. If only the required notice was meant, "
                     f"use {ends.isoformat()} as notice_ends_on.")
    return {
        **out, "payment_instead_of_notice_cents": amount, "payment_section": payment_section,
        "payment_note": ("This is the payment if no notice is given. " if stated is None else "")
        + "Paid by the side that ends the contract to the other." + (
            "" if amount is None else " Worked out exactly and rounded once, to the nearest cent. The Ordinance does not say how "
                                      "to round."),
    }, notes


def _weeks(args: dict[str, Any]) -> list[tuple[int, int, int, int]]:
    raw = args["weeks"]
    if not isinstance(raw, list) or not 4 <= len(raw) <= MAX_WEEKS:
        raise ValueError(f"weeks must be a list of 4 to {MAX_WEEKS} weeks.")
    allowed = _LAY_OFF["weeks"]["items"]["properties"].keys()
    rows = []
    for number, week in enumerate(raw, 1):
        if not isinstance(week, dict) or week.keys() - allowed or any(value is None for value in week.values()):
            raise ValueError(f"Week {number} must be an object with only {', '.join(allowed)}.")
        normal = req_int(week, "normal_working_days", max_val=7)
        idle = req_int(week, "days_without_work", max_val=7)
        in_full, in_part = (req_int(week, key, default=0, max_val=7) for key in ("days_paid_in_full", "days_paid_in_part"))
        if not in_full + in_part <= idle <= normal:
            raise ValueError(f"Week {number}: days_paid_in_full and days_paid_in_part are part of days_without_work, which is "
                             "part of normal_working_days.")
        rows.append((normal, idle, in_full, in_part))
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
            "reason": "s. 31E(1) only covers contracts under which pay depends on work being provided. Under other contracts, "
                      "wages are normally still due if there is no work. If the contract allows lay-off, no period of it may be "
                      "over the same two limits (s. 11(3) and (4)).",
        }, []

    tests, over, over_in_guide = [], set(), set()
    for test in facts["layoff_tests"]:
        size, top, bottom = test["weeks"], test["share_numerator"], test["share_denominator"]
        windows = []
        for start in range(len(rows) - size + 1):
            normal, idle, in_full, in_part = (sum(column) for column in zip(*rows[start:start + size]))
            begin = first + timedelta(days=7 * start)
            end = begin + timedelta(days=7 * size - 1)
            # s. 31E(1): all the days without work count, unless the pay for them equals the wages for all of them.
            counted = 0 if in_full == idle else idle
            if counted * bottom > normal * top:
                over.add((size, end))
            if (idle - in_full - in_part) * bottom > normal * top:
                over_in_guide.add((size, end))
            windows.append((counted * bottom > normal * top, normal, counted, begin, end, idle))
        row: dict[str, Any] = {"weeks": size, "limit": f"more than {top}/{bottom}", "periods_tested": len(windows)}
        if windows:
            hits = [w for w in windows if w[0]]
            # The first period over the limit, or else the first with the highest share.
            shown = hits[0] if hits else windows[0]
            for w in () if hits else windows:
                if w[2] * max(shown[1], 1) > shown[2] * max(w[1], 1):
                    shown = w
            row |= {
                "over_limit": bool(hits), "period_start": shown[3].isoformat(), "period_end": shown[4].isoformat(),
                "normal_working_days": shown[1], "days_without_work": shown[5],
                **({"paid_note": "All of the days without work were paid in full, so they do not count (s. 31E(1))."}
                   if shown[5] > shown[2] else {}),
            }
        else:
            row["over_limit"] = None
        tests.append(row)
    notes = []
    if over != over_in_guide:
        notes.append("Some days without work were paid. This follows the words of s. 31E(1): all the days without work count, "
                     "unless the pay for them in the period equals the wages for all of them. The Concise Guide (Chapter 11) "
                     "counts only days with no work and no wages, which gives a different result for at least one period.")
    ends = sorted(end for _, end in over)
    tested_26 = bool(tests[-1]["periods_tested"])
    neither = "limits_not_exceeded" if tested_26 else "four_week_limit_not_exceeded"
    return {
        **out,
        "result": "laid_off" if over else neither,
        **({"result_in_concise_guide": "laid_off" if over_in_guide else neither} if notes else {}),
        "tests": tests,
        "first_relevant_date": ends[0].isoformat() if ends else None,
        "last_relevant_date": ends[-1].isoformat() if ends else None,
        **({} if ends or tested_26 else {
            "weeks_note": "The 26-week test was not done, because it needs at least 26 weeks. The employee may still be laid off "
                          "under it.",
        }),
        "severance_note": "A laid-off employee is owed a severance payment only with at least 24 months under a continuous "
                          "contract ending with the relevant date (s. 31B(1)), and must claim it within 3 months beginning with "
                          "that date (s. 31N). Some relatives of the employer and outworkers are left out (s. 31F). Use "
                          "hk_severance_lsp_eval for the amount.",
    }, notes


_EVALUATORS = {"termination_notice": _termination_notice, "lay_off": _lay_off}


def handle_hk_cap57_notice_layoff_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, notes = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE))
    by_days = bool(result.get("required_notice_length")) and result["required_notice_unit"] != "months"
    is_tier3 = not notes
    receipt = {
        "ok": True, "mode": mode,
        "verification_tier": "tier3_lean4_proved" if is_tier3 else "tier1_official_vectors",
        "lean_theorems": list(_LEAN_THEOREMS[mode]) if is_tier3 else [],
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": [fact_pin_for(file) for file in (FACT_FILE, *([HOLIDAY_FILE] if by_days else []))],
    }
    if by_days:  # The last day, or every day of a short notice, is checked against the pinned public holidays.
        last_days = {result[key] for key in ("earliest_last_day_with_notice", "last_day_if_extended") if key in result}
        if result["required_notice_unit"] == "days" and result["required_notice_length"] <= SHORT_PERIOD_DAYS:
            last_days.add((_date(arguments, "notice_date") + timedelta(days=1)).isoformat())
        mcp_server._apply_holiday_coverage_guard(
            receipt, tuple(sorted({int(day[:4]) for day in last_days})), mcp_server.load_holiday_coverage_years(),
        )
    if receipt["verification_tier"] != "tier3_lean4_proved":
        receipt["lean_theorems"] = []
        receipt.pop("lean_theorem_kinds", None)
    return receipt


HANDLERS = {TOOL: handle_hk_cap57_notice_layoff_eval}
