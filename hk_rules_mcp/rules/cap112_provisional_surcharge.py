"""Provisional tax and late tax (Cap. 112): holding over (ss. 63E, 63J, 63O), surcharges (s. 71(5), (5A)) and additional tax (s. 82A)."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "accounting"
TOOL = "hk_provisional_tax_holdover_eval"
FACT_FILE = "facts/cap112_provisional_surcharge.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
STATUTORY_CUTOFFS = {
    "cap112_late_tax_surcharge": "2012-02-09",
    "cap112_s82a_2018_subsections": "2018-07-13",
    "cap112_s82a_foreign_sourced_income": "2023-01-01",
    "cap112_s82a_patent_box": "2024-07-05",
    "cap112_provisional_tax_holdover": "2025-02-28",
    "cap112_s82a_top_up_tax": "2025-06-06",
}

LAST_DATE = "2099-12-31"
MAX_CENTS = 10**15
MAX_WEATHER_DATES = 60
MAX_PAYMENTS = 60
SUNDAY = 6
# Subsections (1A) to (1H) also depend on the year of assessment (Sch. 44 s. 4).
FROM_2018 = ("foreign_tax_change_not_notified", "mutual_agreement_information", "transfer_pricing_adjustment",
             "corresponding_relief_or_advance_pricing")
MODES = ("holdover", "surcharge", "additional_tax")
TAX_TYPES = ("salaries", "profits", "property")

# Ground: the paragraph of s. 63E(2), 63J(2) or 63O(2) for each tax. A tax that is missing does not have that ground.
GROUNDS: dict[str, dict[str, str]] = {
    "reduced_income": {"salaries": "(b)", "profits": "(a)", "property": "(a)"},
    "new_allowance": {"salaries": "(a)"},
    "higher_deductions": {"salaries": "(ba)-(bh)", "profits": "(ab)"},
    "loss_brought_forward": {"profits": "(b)"},
    "ceased": {"salaries": "(c)", "profits": "(c)", "property": "(b)"},
    "personal_assessment": {"profits": "(d)", "property": "(c)"},
    "objection": {"salaries": "(d)", "profits": "(e)", "property": "(d)"},
}
FIGURE = {"salaries": "net chargeable income", "profits": "assessable profits", "property": "assessable value"}
BASES = {"prior_year_cents": "preceding_year", "estimated_sum_cents": "estimated_sum"}

_DAY = {"type": "string", "format": "date"}
_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_WEATHER = {
    "type": "array", "maxItems": MAX_WEATHER_DATES, "items": _DAY,
    "description": "For holdover. Dates with a gale (No. 8 or above) or black rainstorm warning in force for any part of the "
                   "day. Sundays and public holidays are already known. Omit it if this was not checked: an empty list means there were none.",
}
_DUE = {
    "due_date": {
        **_DAY,
        "description": "The date in the notice by which the tax, or its first instalment, must be paid. For surcharge, from 2012-02-09.",
    },
    "second_due_date": {**_DAY, "description": "The due date of the second instalment, if there is one."},
}

_FIELDS: dict[str, dict[str, Any]] = {
    "holdover": {
        "tax_type": {
            "type": "string", "enum": list(TAX_TYPES), "description": "Which provisional tax the notice charges.",
        },
        "ground": {
            "type": "string", "enum": list(GROUNDS),
            "description": "Why the tax should be held over. reduced_income: this year's figure is, or is likely to be, below 90% of last "
                           "year's. new_allowance (salaries): entitled this year to an allowance not counted in the notice. "
                           "higher_deductions: salaries: self-education, retirement scheme contributions, elderly residential care, home "
                           "loan interest, VHIS, annuity, voluntary MPF, rent or assisted reproduction costs that are deductible this "
                           "year and above last year's limit, so normally only if the limit has gone up; profits: the same for a "
                           "self-employed person's mandatory MPF. loss_brought_forward (profits): a "
                           "loss was left out or is wrong. ceased: the income, business or ownership has ended or will end this year. "
                           "personal_assessment (profits, property): elected for this year and likely to lower the tax. objection: "
                           "objected to last year's assessment of the same tax.",
        },
        "notice_date": {
            **_DAY, "description": "The date of the notice for payment of the provisional tax, not the day it arrived. From 2025-02-28.",
        },
        **_DUE,
        "application_date": {
            **_DAY, "description": "The date the Inland Revenue Department received, or will receive, the written application.",
        },
        "current_year_cents": {
            **_CENTS,
            "description": "For reduced_income, and for ceased with profits or property. The actual or likely figure for the whole year "
                           "(1 April to 31 March, or the basis period) for which the provisional tax is charged, in HK cents: net "
                           "chargeable income after deductions and allowances (salaries), assessable profits (profits), or assessable "
                           "value before rates and the 20% allowance (property). Not gross salary, and not net assessable value.",
        },
        "prior_year_cents": {
            **_CENTS, "minimum": 1,
            "description": "The same figure for the preceding year. For salaries, use the net chargeable income in the "
                           "Provisional column of the tax notice, not the Final column: it applies this year's allowances to last "
                           "year's income, as s. 63E(2A) requires. Give this, estimated_sum_cents or both.",
        },
        "estimated_sum_cents": {
            **_CENTS, "minimum": 1,
            "description": "Only if the assessor charged the provisional tax on an estimate, as for a new job, business or letting: that "
                           "estimate, in HK cents.",
        },
    },
    "surcharge": {
        **_DUE,
        "amount_due_cents": {
            **_CENTS, "minimum": 1,
            "description": "The amount due on due_date, in HK cents: the first instalment, or the whole tax if there is only one payment. "
                           "Leave out any tax held over.",
        },
        "second_amount_cents": {**_CENTS, "minimum": 1, "description": "The amount of the second instalment, in HK cents."},
        "payments": {
            "type": "array", "maxItems": MAX_PAYMENTS,
            "items": {
                "type": "object",
                "properties": {"date": _DAY, "amount_cents": {**_CENTS, "minimum": 1}},
                "required": ["date", "amount_cents"], "additionalProperties": False,
            },
            "description": "Every payment made up to as_of_date, in any order. Omit if nothing was paid.",
        },
        "as_of_date": {**_DAY, "description": "Work out the position at the end of this day."},
    },
    "additional_tax": {
        "breach": {
            "type": "string",
            "enum": ["incorrect_return_or_information", "refund_not_notified", "return_not_filed_in_time", "chargeability_not_notified",
                     "foreign_tax_change_not_notified", "mutual_agreement_information", "transfer_pricing_adjustment",
                     "corresponding_relief_or_advance_pricing", "section_15j_or_schedules_17fc_17fd", "top_up_tax_return"],
            "description": "incorrect_return_or_information: a wrong return, claim or information. refund_not_notified: did not report a "
                           "refund of VHIS premiums, annuity premiums, rent or assisted reproduction costs. return_not_filed_in_time: did not file "
                           "the return that a notice required in time. chargeability_not_notified: did not tell the Commissioner of "
                           "being chargeable (s. 51(2)). foreign_tax_change_not_notified: s. 50AA(5). mutual_agreement_information: "
                           "wrong information in a mutual agreement procedure or arbitration. transfer_pricing_adjustment: income "
                           "raised or a loss reduced under s. 50AAF(5) or 50AAK(9). corresponding_relief_or_advance_pricing: ss. 50AAM "
                           "to 50AAS. section_15j_or_schedules_17fc_17fd: s. 15J, Sch. 17FC s. 8(2) or Sch. 17FD s. 21. "
                           "top_up_tax_return: a global or Hong Kong minimum top-up tax return or notice (Sch. 63).",
        },
        "breach_date": {
            **_DAY,
            "description": "Optional, from 2010-03-12. Checks which parts of s. 82A were in force, but not the year of assessment. Give "
                           "the date the wrong return, claim or information was given, or the day after the last day for doing what was "
                           "not done (a refund must be reported within 3 months). For transfer_pricing_adjustment, give the date the "
                           "adjusted transaction was itself entered into or effected, whichever came first, not that of a master "
                           "agreement, the return or the assessment. For a term loan, give the date it was drawn, or earlier if it was "
                           "already binding without conditions. For orders, give the date of each order, and for a royalty, the date of "
                           "the sales it is for (IRD DIPN 59 para. 68). For a loss carried forward, use a transaction in the year of the "
                           "loss. Check each transaction separately.",
        },
        "undercharged_tax_cents": {
            **_CENTS,
            "description": "The tax (not the income) undercharged because of the breach, or that would have been if it had not been "
                           "found, in HK cents. For a late return this can be the whole tax for the year. For "
                           "transfer_pricing_adjustment, the tax on the adjustment.",
        },
        "reasonable_excuse": {
            "type": "boolean", "description": "Whether there was a reasonable excuse. Omit if unknown. Not for transfer_pricing_adjustment.",
        },
        "prosecuted": {
            "type": "boolean",
            "description": "Whether a prosecution has been started on the same facts. Omit if not. Not for transfer_pricing_adjustment.",
        },
        "reasonable_efforts": {
            "type": "boolean",
            "description": "Only for transfer_pricing_adjustment: whether the person can prove reasonable efforts to find the arm's length "
                           "amount. Omit if unknown.",
        },
    },
}
_REQUIRED = {
    "holdover": ["tax_type", "ground", "notice_date", "due_date"],
    "surcharge": ["due_date", "amount_due_cents", "as_of_date"],
    "additional_tax": ["breach", "undercharged_tax_cents"],
}

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong provisional tax and late tax under Cap. 112: the grounds and last day to apply to hold over provisional "
                   "salaries, profits or property tax (holdover), the most that can be added to tax paid late: 5%, then 10% of everything "
                   "unpaid after 6 months (surcharge), and the ceiling on additional tax for a wrong or late return (additional_tax). It "
                   "does not work out the tax itself. Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES)
                               + " Fields of another mode are rejected.",
            },
            **{key: schema for fields in _FIELDS.values() for key, schema in fields.items()},
            "severe_weather_dates": _WEATHER,
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]

_Result = tuple[dict[str, Any], "set[int]"]


def _date(raw: Any, field: str, earliest: str = "") -> date:
    day = req_iso_date(raw, field)
    if day.isoformat() != raw or raw > LAST_DATE:
        raise ValueError(f"{field} must use YYYY-MM-DD and be no later than {LAST_DATE}.")
    if raw < earliest:
        raise ValueError(f"{field} must be on or after {earliest}, the start of the version of the law used here.")
    return day


def _optional(args: dict[str, Any], field: str) -> date | None:
    return _date(args[field], field) if field in args else None


def _weather(args: dict[str, Any]) -> set[date]:
    raw = args.get("severe_weather_dates", [])
    if not isinstance(raw, list) or len(raw) > MAX_WEATHER_DATES:
        raise ValueError(f"severe_weather_dates must be a list of at most {MAX_WEATHER_DATES} dates.")
    return {_date(day, "severe_weather_dates") for day in raw}


def _open_day(day: date, warned: set[date]) -> date:
    """`day`, or the next day that is not a Sunday, public holiday or severe weather day (Cap. 1 s. 71(1)(b))."""
    from hk_rules_mcp import mcp_server

    holidays = mcp_server.load_holidays()
    while day.weekday() == SUNDAY or day.isoformat() in holidays or day in warned:
        day += timedelta(days=1)
    return day


def _add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def _second_due(args: dict[str, Any], due: date) -> date | None:
    second = _optional(args, "second_due_date")
    if second and second <= due:
        raise ValueError("second_due_date must be after due_date.")
    return second


def _compare(args: dict[str, Any], percent: int) -> list[dict[str, Any]]:
    """Compare this year's figure with `percent` of each base given. The Ordinance says "less than", so equal is not enough."""
    current = req_int(args, "current_year_cents", max_val=MAX_CENTS)
    rows = []
    for key, name in BASES.items():
        if key in args:
            base = req_int(args, key, min_val=1, max_val=MAX_CENTS)
            rows.append({
                "compared_with": name,
                "base_cents": base,
                "must_be_below_cents": -(-base * percent // 100),  # Rounded up, so that "below" is exact for whole cents.
                "is_below": current * 100 < base * percent,
            })
    return rows


def _holdover(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    rule = facts["holdover"]
    tax = req_enum(args, "tax_type", TAX_TYPES)
    ground = req_enum(args, "ground", tuple(GROUNDS))
    section = rule["sections"][tax]
    if tax not in GROUNDS[ground]:
        raise ValueError(f"{ground} is not a ground for provisional {tax} tax (s. {section}(2)).")
    notice = _date(args["notice_date"], "notice_date", rule["text_in_force_from"])
    due = _date(args["due_date"], "due_date")
    if due < notice:
        raise ValueError("due_date is before notice_date.")
    second, applied, warned = _second_due(args, due), _optional(args, "application_date"), _weather(args)
    if applied and applied < notice:
        raise ValueError("application_date is before notice_date. The time limits run from a notice that has been given.")

    # Ceasing to earn a salary is enough by itself. Ceasing a business or ownership also needs a lower figure, but not 10% lower.
    percent = rule["reduced_income_below_percent"] if ground == "reduced_income" else 100
    compares = ground == "reduced_income" or (ground == "ceased" and tax != "salaries")
    given = {"current_year_cents", *BASES} & args.keys()
    if compares and ("current_year_cents" not in given or len(given) < 2):
        raise ValueError(f"{ground} for {tax} tax needs current_year_cents, and prior_year_cents or estimated_sum_cents.")
    if given and not compares:
        raise ValueError(f"{ground} for {tax} tax does not compare figures. Omit {', '.join(sorted(given))}.")
    rows = _compare(args, percent) if compares else []
    met = any(row["is_below"] for row in rows) if compares else None

    fourteenth = notice + timedelta(days=rule["days_after_notice_date"])
    after_notice = _open_day(fourteenth, warned)
    instalments, on_closed_day = [], False
    for number, day in enumerate([due, *([second] if second else [])], 1):
        before_due = day - timedelta(days=rule["days_before_due_date"])
        last = max(before_due, after_notice)
        on_closed_day |= _open_day(last, warned) != last
        instalments.append({
            "instalment": number,
            "due_date": day.isoformat(),
            "limit_from_due_date": before_due.isoformat(),
            "last_day_to_apply": last.isoformat(),
            "in_time": applied <= last if applied else None,
        })
    extendable = ground == "higher_deductions"
    notes = []
    if tax == "salaries" and "prior_year_cents" in args:
        notes.append(
            "Last year's net chargeable income must use this year's allowances and deduction limits (ss. 63E(2A) and 63CA). That is the "
            "figure in the Provisional column of the tax notice, unless the assessor used an estimate. The "
            "examples in the IRD's FAQ use last year's own allowances instead. That gives a higher figure to beat when allowances have "
            "gone up, so a case that fails here may pass on the IRD's method."
        )
    if ground in ("new_allowance", "higher_deductions"):
        notes.append("This ground has no 90% test. If the figure for the year is also below 90%, reduced_income is a separate ground.")
    if extendable:
        notes.append("The cost must also be deductible this year. Spending above a limit that has not gone up does not count.")
    if ground == "ceased" and compares:
        notes.append("This ground needs a lower figure than before, but not 10% lower.")
    if len(rows) == 2 and rows[0]["is_below"] != rows[1]["is_below"]:
        notes.append("The section accepts either comparison. Holding tax over is of use only if the figure is below the one the notice "
                     "charges.")
    if not compares:
        notes.append("ground_met is null because this ground turns on facts that are not tested here.")
    if after_notice != fourteenth:
        notes.append(f"The 14th day, {fourteenth.isoformat()}, is a Sunday, public holiday or severe weather day, so the 14 days run to the "
                     "next other day (Cap. 1 s. 71(1)(b)). The IRD's guidance does not mention this.")
    if on_closed_day:
        notes.append("A last day counted back from the due date falls on a Sunday, public holiday or severe weather day. It is not "
                     "moved: Cap. 1 s. 71(1)(b) extends a period that runs forward from an event, and applying later would leave fewer than "
                     "28 days. In CACV 26/2004, s. 71(1)(a) was held not to apply to a period counted back from a date. No decision on provisional tax was found.")
    if second:
        notes.append("Each instalment has its own last day. For the second alone, the IRD expects the first to have been paid on time.")
    if extendable:
        notes.append(f"For this ground only, the Commissioner may extend the time (s. {section}(2B)).")
    elif applied and not all(row["in_time"] for row in instalments):
        notes.append(f"Section {section} gives no power to extend the time for this ground.")
    # A warning moves only the 14th day, which matters unless the other limit is well after it.
    assumes_no_warning = ("severe_weather_dates" not in args
                          and due - timedelta(days=rule["days_before_due_date"]) <= after_notice + timedelta(days=7))
    years = {fourteenth.year, after_notice.year, *(int(row["last_day_to_apply"][:4]) for row in instalments)}
    next_day = after_notice + timedelta(days=1)
    if assumes_no_warning:
        years.add(next_day.year)  # A warning could move that limit into the next year.
    return {
        "rule_id": "cap112.holdover",
        "section": f"{section}(1) and (2){GROUNDS[ground][tax]}",
        "tax_type": tax,
        "ground": ground,
        "figure_compared": FIGURE[tax] if compares else None,
        "ground_met": met,
        "comparisons": rows,
        "notice_date": notice.isoformat(),
        "limit_from_notice_date": after_notice.isoformat(),
        "instalments": instalments,
        "time_may_be_extended": extendable,
        "notes": notes,
        "deadline_note": "The last day is the later of 28 days before the due date and 14 days after the date of the notice. The written "
                         "application must reach the Commissioner by then.",
        "effect_note": "Only provisional tax can be held over here, not last year's final tax in the same notice. The Commissioner may hold "
                       "over all or part of it, and must give the decision in writing. Until then it stays payable. It is held over until the final tax for the year is payable"
                       + (", or until the objection is decided or settled if sooner. Holding over the final tax "
                          "objected to needs a separate order (s. 71(2))." if ground == "objection" else "."),
        **({"severe_weather_note": f"Assumes no gale (No. 8 or above) or black rainstorm warning on {after_notice.isoformat()}, the 14th day "
                                   "after the notice or the day it moves to. List any in severe_weather_dates."
                                   + ("" if after_notice.year == next_day.year else f" A warning then would move that limit into "
                                      f"{next_day.year}, so the public holidays of that year matter too.")}
           if assumes_no_warning else {}),
    }, years


def _payments(args: dict[str, Any], as_of: date) -> list[tuple[date, int]]:
    raw = args.get("payments", [])
    if not isinstance(raw, list) or len(raw) > MAX_PAYMENTS:
        raise ValueError(f"payments must be a list of at most {MAX_PAYMENTS} payments.")
    found = []
    for item in raw:
        if not isinstance(item, dict) or item.keys() != {"date", "amount_cents"}:
            raise ValueError("Each payment needs date and amount_cents, and nothing else.")
        day = _date(item["date"], "payments.date")
        if day > as_of:
            raise ValueError("A payment is dated after as_of_date.")
        found.append((day, req_int(item, "amount_cents", min_val=1, max_val=MAX_CENTS)))
    return found


def _surcharge(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    rule = facts["surcharge"]
    due = _date(args["due_date"], "due_date", rule["text_in_force_from"])
    as_of, second = _date(args["as_of_date"], "as_of_date"), _second_due(args, due)
    if (second is None) != ("second_amount_cents" not in args):
        raise ValueError("Supply second_due_date and second_amount_cents together.")
    first_amount = req_int(args, "amount_due_cents", min_val=1, max_val=MAX_CENTS)
    total = first_amount + (req_int(args, "second_amount_cents", min_val=1, max_val=MAX_CENTS) if second else 0)
    payments = _payments(args, as_of)

    def paid(until: date) -> int:
        return sum(amount for day, amount in payments if day <= until)

    # Each step: the date in the notice, and the total that must have been paid by then.
    steps = [(due, first_amount), *([(second, total)] if second else [])]
    missed = next((day for day, needed in steps if as_of > day and paid(day) < needed), None)
    pending = next(((day, needed - paid(as_of)) for day, needed in steps if as_of <= day and paid(as_of) < needed), None)
    default = first = further = unpaid_then = 0
    ends = None
    if missed:
        # The notice makes the whole tax due on the first date, so missing the first instalment puts everything unpaid in default.
        default = total - paid(missed)
        first = default * rule["first_max_percent"] // 100
        ends = _add_months(missed, rule["further_after_months"])
        if as_of > ends:
            unpaid_then = max(0, default + first - (paid(ends) - paid(missed)))
            further = unpaid_then * rule["further_max_percent"] // 100
    left = total + first + further - paid(as_of)
    balance = max(0, left)
    if missed:
        assert ends is not None
        status = "paid_late" if paid(as_of) >= total else "in_default" if as_of <= ends else "in_default_over_6_months"
    else:
        status = "up_to_date" if left > 0 else "paid_in_time"
    forecast = balance if missed and ends and as_of <= ends else 0
    result = {
        "rule_id": "cap112.surcharge",
        "section": "71(1), (5) and (5A)",
        "as_of_date": as_of.isoformat(),
        "status": status,
        "total_tax_cents": total,
        "paid_cents": paid(as_of),
        "in_default_from_due_date": missed.isoformat() if missed else None,
        "tax_in_default_cents": default,
        "first_surcharge_max_cents": first,
        "six_months_end": ends.isoformat() if ends else None,
        "unpaid_after_6_months_cents": unpaid_then,
        "further_surcharge_max_cents": further,
        "total_surcharge_max_cents": first + further,
        "balance_max_cents": balance,
        "overpaid_cents": max(0, -left),
        "next_due_date": pending[0].isoformat() if pending and not missed else None,
        "next_due_cents": pending[1] if pending and not missed else 0,
        "further_surcharge_if_still_unpaid_cents": forecast * rule["further_max_percent"] // 100,
        "discretion_note": "These are the most the Commissioner may add: up to 5% of the tax in default, then up to 10% of what is unpaid "
                           "when 6 months have passed, including the first surcharge. Both are at the Commissioner's discretion. The "
                           "IRD's notices say that both will be imposed. Part cents are dropped.",
        "due_date_note": "This does not move the date in the notice for a Sunday, public holiday or severe weather day. Cap. 1 s. 71(1)(c) "
                         "allows the next day for an act due on a certain day, but in HCMA 1019/2009, an "
                         "immigration case, the court held that s. 71(1) does not apply to a fixed date, as no time is computed. "
                         "No decision on tax was found, so pay by "
                         "the date in the notice.",
        "objection_note": "An objection or appeal does not put off payment unless the Commissioner orders the tax held over (s. 71(2)). "
                          "An agreement to pay by instalments does not by itself stop surcharges.",
        "limits_note": "Not included: court costs, interest after the IRD starts proceedings, and interest on tax held over for an objection "
                       "and later found payable (s. 71(10)).",
        "notes": [],
    }
    notes = result["notes"]
    if missed:
        notes.append("The 6 months are counted from the due date, as the IRD's notices do. Section 71(5A) counts from when the tax is deemed to be in "
                     "default, which could be a day later.")
        if second and missed == due:
            notes.append("The first instalment was not fully paid on time, so the whole balance is in default. The IRD's notices make the "
                         "total due on the first date and only accept payment by instalments.")
        if balance and paid(as_of) >= total:
            notes.append("The tax itself has been paid. The balance is the surcharge, which is owed only if the Commissioner orders it.")
    return result, set()


def _breach_date(args: dict[str, Any], breach: str, rule: dict[str, Any]) -> dict[str, Any]:
    """The parts of s. 82A for this breach that were in force on breach_date, if it is given."""
    if "breach_date" not in args:
        return {}
    starts = rule["in_force_from"]
    first = min(starts.values())
    day = _date(args["breach_date"], "breach_date").isoformat()
    if day < first:
        if breach in ("incorrect_return_or_information", "return_not_filed_in_time", "chargeability_not_notified"):
            raise ValueError(f"breach_date must be on or after {first}, the earliest version of s. 82A(1) checked for this tool.")
        other = "Another breach, such as incorrect_return_or_information, may apply."
        reason = {
            "transfer_pricing_adjustment": "An earlier agreement does not settle this: a later order, drawdown or royalty can be a "
                                           "transaction of its own. Otherwise incorrect_return_or_information may apply.",
            "mutual_agreement_information": other,
            "corresponding_relief_or_advance_pricing": other,
        }.get(breach, "The duty itself did not exist before then, so check the date.")
        what = "a transaction" if breach == "transfer_pricing_adjustment" else "a breach"
        raise ValueError(f"There is no liability under s. {rule['section']} for {what} before {first}. {reason}")
    covered = [part for part, start in starts.items() if start <= day]
    later = [part for part in starts if part not in covered]
    return {
        "breach_date": day,
        "provisions_in_force": covered,
        "breach_date_note": f"On {day}, these did not apply yet: {', '.join(later)}. If the breach was under one of these, this ceiling "
                            "does not apply and no additional tax is due under that provision." if later else None,
    }


def _additional_tax(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    rule = facts["additional_tax"]
    breach = req_enum(args, "breach", tuple(rule["breaches"]))
    tax = req_int(args, "undercharged_tax_cents", max_val=MAX_CENTS)
    pricing = breach == "transfer_pricing_adjustment"
    wrong = {"reasonable_excuse", "prosecuted"} & args.keys() if pricing else {"reasonable_efforts"} & args.keys()
    if wrong:
        raise ValueError(f"{', '.join(sorted(wrong))} does not apply to {breach}.")
    answers = {key: req_bool(args, key, default=False) for key in ("reasonable_excuse", "prosecuted", "reasonable_efforts")}
    barred = next((key for key, value in answers.items() if value), None)
    multiple = rule["breaches"][breach]["max_multiple"]
    ceiling = 0 if barred else tax * multiple
    dated = _breach_date(args, breach, rule["breaches"][breach])
    unsure = bool(dated.get("breach_date_note")) and not barred
    if unsure:
        dated["breach_date_note"] += " liable is null because the tool does not ask which one it was."
    return {
        "rule_id": "cap112.additional_tax",
        "section": rule["breaches"][breach]["section"],
        "breach": breach,
        **dated,
        "liable": None if unsure else not barred,
        "not_liable_because": barred,
        "undercharged_tax_cents": tax,
        "max_multiple": multiple,
        "additional_tax_max_cents": ceiling,
        "tax_and_additional_tax_max_cents": tax + ceiling,
        "ceiling_note": "This is a ceiling, not the usual amount. It is on top of the tax itself (s. 82A(2)). The IRD's published penalty "
                        "policy uses percentages of the tax undercharged that depend on the conduct, disclosure and past breaches, and many "
                        "are far below the ceiling." + (
                            " For salaries and property tax without an audit or investigation, the policy is normally to settle this "
                            "breach under s. 80(5) instead, and to use s. 82A only in exceptional cases."
                            if breach in ("return_not_filed_in_time", "chargeability_not_notified") else ""),
        "several_breaches_note": "Do not add up the ceilings for several breaches in the same year. The IRD's policy is normally to penalise "
                                 "only the most serious.",
        "law_note": "Uses s. 82A as it stood in December 2026. Paragraphs (1)(ca) to (cd) and subsections (1A) to (1L) took effect at "
                    "different times between 2018 and 2025, so they may not cover earlier conduct. breach_date checks this." + (
                        " Those added in 2018 apply from the year of assessment 2018/19, and not to a transaction entered into or effected "
                        "before 13 July 2018. For s. 50AAK, read 2019/20 and 1 April 2019 (Sch. 44 s. 4)." if breach in FROM_2018 else "") + {
                        "incorrect_return_or_information": " A wrong return that someone else made on the person's behalf is named in (1)(a) "
                                                           "only from 11 June 2021.",
                        "refund_not_notified": " Paragraph (1)(cc) covers rent only for the year of assessment 2024/25 or later (Sch. 59 "
                                               "s. 2), whatever the date of the breach.",
                        "mutual_agreement_information": " Mutual agreement cases can be about earlier years (Sch. 44 s. 3), but that section "
                                                        "does not mention s. 82A(1B).",
                    }.get(breach, ""),
        "assumption_note": {
            None: "This assumes that the assessment is final and conclusive (s. 82A(1C) and (1E)) and that the person cannot prove "
                  "reasonable efforts to find the arm's length amount (s. 82A(1G))." if pricing
            else "This assumes no reasonable excuse and no prosecution on the same facts." + (
                " For rent, it also assumes the year of assessment 2024/25 or later." if breach == "refund_not_notified" else ""),
            "reasonable_excuse": "Section 82A applies only without reasonable excuse. The IRD or the Board of Review may not accept the "
                                 "excuse.",
            "prosecuted": "Once a prosecution has been started on the same facts, additional tax cannot be charged. The court may impose a "
                          "fine instead, which is not covered here.",
            "reasonable_efforts": "The person must prove those efforts (s. 82A(1G)).",
        }[barred],
        "procedure_note": None if barred else f"The Commissioner or a deputy must first give notice, with at least {rule['min_days_to_respond']} days from service "
                          "to make written representations (s. 82A(4)), unless the person is about to leave Hong Kong. A person charged "
                          "additional tax cannot be prosecuted on the same facts (s. 82A(7)).",
    }, set()


_EVALUATORS = {"holdover": _holdover, "surcharge": _surcharge, "additional_tax": _additional_tax}

HOLDOVER_LEAN_THEOREMS = (
    "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_ceil_div_100_iff",
    "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_compare_monotone_current",
    "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_compare_strict_at_threshold",
    "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_deadline_ge_both_limits",
    "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_after_notice_ge_day14_and_unblocked",
    "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_extendable_iff_higher_deductions",
    "HKRules.Rules.IRD.ProvisionalSurcharge.holdover_holiday_coverage_stepdown_honesty",
)

SURCHARGE_LEAN_THEOREMS = (
    "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_paid_up_to_monotone",
    "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_first_cap_exact",
    "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_further_cap_exact",
    "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_missed_first_puts_total_in_default",
    "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_missed_second_only_defaults_remainder",
    "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_balance_overpaid_conservation",
    "HKRules.Rules.IRD.ProvisionalSurcharge.surcharge_unpaid_after_6m_equiv",
)

ADDITIONAL_TAX_LEAN_THEOREMS = (
    "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_multiple_is_one_or_three",
    "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_ceiling_bounds",
    "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_barred_zero_ceiling",
    "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_unbarred_ceiling_exact",
    "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_provisions_partition",
    "HKRules.Rules.IRD.ProvisionalSurcharge.additional_tax_monotone_in_tax",
)

_LEAN_THEOREMS_BY_MODE = {
    "holdover": HOLDOVER_LEAN_THEOREMS,
    "surcharge": SURCHARGE_LEAN_THEOREMS,
    "additional_tax": ADDITIONAL_TAX_LEAN_THEOREMS,
}


def handle_hk_provisional_tax_holdover_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    mode = req_enum(arguments, "mode", MODES)
    allowed = {"mode", *_FIELDS[mode], *(["severe_weather_dates"] if mode == "holdover" else [])}
    if arguments.keys() - allowed:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, years = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE))
    receipt = {
        "ok": True, "mode": mode, "verification_tier": "tier3_lean4_proved",
        "lean_theorems": list(_LEAN_THEOREMS_BY_MODE[mode]), **result,
        "fact_provenance": [fact_pin_for(FACT_FILE), *([fact_pin_for(HOLIDAY_FILE)] if years else [])],
    }
    if years:
        mcp_server._apply_holiday_coverage_guard(receipt, tuple(sorted(years)), mcp_server.load_holiday_coverage_years())
        if receipt.get("holiday_coverage_complete") is False:
            receipt["verification_tier"] = "tier1_official_vectors"
            receipt["lean_theorems"] = []
            receipt.pop("lean_theorem_kinds", None)
    return receipt


HANDLERS = {TOOL: handle_hk_provisional_tax_holdover_eval}
