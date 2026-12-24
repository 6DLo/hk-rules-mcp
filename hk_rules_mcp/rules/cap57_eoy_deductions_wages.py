"""Cap. 57 end of year payment (Part IIA), wage deduction limits (s. 32) and late wages (ss. 10A, 23-25A)."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_cap57_eoy_deductions_eval"
FACT_FILE = "facts/cap57_eoy_deductions_wages.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
EOY_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_probation_exclusion_capped_at_3_months",
    "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_pro_rata_bounded_by_full_month",
    "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_pro_rata_full_service_equals_full_month",
    "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_pro_rata_monotone_in_service",
    "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_pro_rata_monotone_in_wages",
    "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_full_month_wages_monotone_in_reference_wages",
    "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_due_date_after_period_accelerates",
    "HKRules.Rules.Cap57.EoyDeductionsWages.eoy_termination_bar_exact",
    "HKRules.Rules.Cap57.EoyDeductionsWages.payByDate_unblocked_eq_seventh_day",
)
DEDUCTIONS_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap57.EoyDeductionsWages.damage_case_limit_le_300_and_loss",
    "HKRules.Rules.Cap57.EoyDeductionsWages.damage_case_limit_monotone_and_antitone",
    "HKRules.Rules.Cap57.EoyDeductionsWages.damage_case_permitted_bounds",
    "HKRules.Rules.Cap57.EoyDeductionsWages.aggregate_damage_le_claimed",
    "HKRules.Rules.Cap57.EoyDeductionsWages.deductions_quarter_caps_and_available",
    "HKRules.Rules.Cap57.EoyDeductionsWages.permitted_deductions_le_half_unless_approved",
    "HKRules.Rules.Cap57.EoyDeductionsWages.permitted_deductions_le_asked",
    "HKRules.Rules.Cap57.EoyDeductionsWages.deductions_conservation_law",
    "HKRules.Rules.Cap57.EoyDeductionsWages.approval_never_lowers_permitted_deductions",
    "HKRules.Rules.Cap57.EoyDeductionsWages.deductions_limits_monotone_in_base",
)
LATE_WAGES_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_pay_by_ge_seventh_day",
    "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_interest_iff_strictly_after_pay_by",
    "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_interest_days_at_least_8_when_late",
    "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_interest_days_monotone",
    "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_one_month_extended_ge_month_end",
    "HKRules.Rules.Cap57.EoyDeductionsWages.late_wages_unpaid_after_one_month_iff_strictly_after",
)
_LEAN_THEOREMS = {
    "end_of_year_payment": EOY_LEAN_THEOREMS,
    "wage_deductions": DEDUCTIONS_LEAN_THEOREMS,
    "late_wages": LATE_WAGES_LEAN_THEOREMS,
}
STATUTORY_CUTOFFS = {
    "cap57_eoy_presumption_and_late_wage_interest": "1997-06-27",
    "cap57_eoy_12_month_average_wages": "2007-07-13",
}

MAX_CENTS = 10**15
MAX_CASES = 200
MAX_PERIOD_DAYS = 400
MAX_WEATHER_DATES = 64
MODES = ("end_of_year_payment", "wage_deductions", "late_wages")
TERMINATIONS = ("employer", "employer_summary_s9", "employee", "employee_s10", "employee_s10a")
DISCRETION = ("none", "written", "unwritten", "unclear")
WAGE_BASES = ("wage_period_end", "contract_end")
OTHER_HEADS = (
    "meals_cents", "accommodation_cents", "loan_cents", "scheme_contributions_cents", "paternity_pay_cents",
    "statutory_deductions_cents", "commissioner_approved_cents",
)

_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_DATE = {"type": "string", "format": "date"}
_WEATHER = {
    "severe_weather_dates": {
        "type": "array", "maxItems": MAX_WEATHER_DATES, "items": _DATE,
        "description": "Days with a gale (No. 8 or above) or black rainstorm warning. Pass [] if there were none.",
    },
}
_EOY = {
    "payment_period_start": {**_DATE, "description": "First day of the payment period in the contract."},
    "payment_period_end": {**_DATE, "description": "Last day of that period, at most 400 days in all."},
    "lunar_year": {
        "type": "integer", "minimum": 1900, "maximum": 2200,
        "description": "Use instead of the two dates if the contract names no payment period (s. 11C(b)). Calendar year in "
                       "which the lunar year starts. 2025 and 2026 are available; otherwise give the two dates.",
    },
    "employment_start_date": _DATE,
    "employment_end_date": {
        **_DATE,
        "description": "Day the contract ended, including a day after the payment period: that can bring the due date forward. "
                       "Omit only if it has not ended.",
    },
    "termination": {
        "type": "string", "enum": list(TERMINATIONS),
        "description": "Required with employment_end_date. employee_s10 is for good cause under s. 10; employee_s10a is for "
                       "wages over one month late. Expiry of a fixed term, retirement and death are not covered.",
    },
    "probation_end_date": {**_DATE, "description": "Last day of probation, as agreed, running from employment_start_date."},
    "has_continuous_contract": {"type": "boolean"},
    "annual_payment_agreed": {
        "type": "boolean",
        "description": "Does the contract provide for an annual payment or bonus? A written, oral or implied term counts. No "
                       "law requires one if none was agreed.",
    },
    "discretion_term": {
        "type": "string", "enum": list(DISCRETION),
        "description": "Is the payment said to be gratuitous or at the employer's discretion? written: a written term of the "
                       "contract makes all of it so. If part is guaranteed, enter that part alone with none. unwritten: only "
                       "the employer says so. unclear: only the amount is discretionary, or the term is disputed.",
    },
    "contract_date": {**_DATE, "description": "Date the contract was first made, if before employment_start_date."},
    "contract_amount_cents": {
        **_CENTS, "minimum": 1, "description": "Payment for a whole period, if the contract states it.",
    },
    "contract_pro_rata_cents": {
        **_CENTS, "minimum": 1,
        "description": "Amount for this part period, worked out as the contract says (s. 11F(2)(a)), if it does say.",
    },
    "full_month_wages_cents": {
        **_CENTS,
        "description": "Monthly average wages under s. 11A(3)-(6), if already known. Use this if the reference period is not a "
                       "whole number of months. Or supply reference_wages_cents and its two dates.",
    },
    "reference_wages_cents": {
        **_CENTS,
        "description": "All wages (as defined in s. 2) for the reference period, including disregarded_wages_cents.",
    },
    "reference_period_start": {
        **_DATE, "description": "12 months before the end of the reference period, or employment_start_date if later.",
    },
    "reference_period_end": {
        **_DATE,
        "description": "The day before the due day (s. 11A(3)), or the end of the previous month (Concise Guide Appendix 1).",
    },
    "disregarded_days": {
        "type": "integer", "minimum": 0, "maximum": 365,
        "description": "Days in it that were paid at less than full wages because of leave, a work injury, or no work being "
                       "provided (s. 11A(4)).",
    },
    "disregarded_wages_cents": {
        **_CENTS, "description": "Wages paid for those days. Required with disregarded_days; may be 0.",
    },
    "contract_due_date": {**_DATE, "description": "Day on which the contract says the payment is due."},
    "profits_ascertained_date": {
        **_DATE,
        "description": "Only if the contract works out the amount from the employer's profits: day they were ascertained.",
    },
    **_WEATHER,
}
_DEDUCTIONS = {
    "wages_payable_cents": {
        **_CENTS, "description": "Wages payable for the wage period, before any deduction for absence.",
    },
    "absence_cents": {
        **_CENTS,
        "description": "At most in proportion to the time absent, for time-based pay. Not to recover holiday pay or sickness "
                       "allowance (s. 32(2)(a)).",
    },
    "damage_cases": {
        "type": "array", "minItems": 1, "maxItems": MAX_CASES,
        "description": "One entry for each case of damage or loss directly due to the employee's neglect or default.",
        "items": {
            "type": "object",
            "properties": {
                "loss_cents": {**_CENTS, "description": "The whole loss, before any deduction."},
                "already_deducted_cents": {
                    **_CENTS, "description": "Deducted for the same case in earlier wage periods. Omit if none.",
                },
                "claimed_cents": {
                    **_CENTS, "description": "Deduction proposed for this case now. Omit to test the rest of the loss.",
                },
            },
            "required": ["loss_cents"],
            "additionalProperties": False,
        },
    },
    "advance_recovery_cents": {**_CENTS, "description": "Recovery of an advance or over-payment of wages, without interest."},
    "meals_cents": {**_CENTS, "description": "At most the employer's cost, for meals supplied at the employee's request."},
    "accommodation_cents": {
        **_CENTS, "description": "For the time the employee or family lived in the employer's accommodation.",
    },
    "loan_cents": {**_CENTS, "description": "Loan recovery with the employee's written consent."},
    "scheme_contributions_cents": {**_CENTS, "description": "Medical, retirement or thrift schemes at written request."},
    "paternity_pay_cents": {**_CENTS, "description": "Paternity leave pay recovered under s. 15L(4)."},
    "statutory_deductions_cents": {
        **_CENTS, "description": "Required or authorized by an enactment, such as MPF. Not maintenance orders.",
    },
    "commissioner_approved_cents": {
        **_CENTS, "description": "Other deductions at the employee's written request and with the Commissioner's approval.",
    },
    "maintenance_order_cents": {
        **_CENTS, "description": "Attachment order for maintenance, under an Ordinance named in s. 32(3).",
    },
    "over_half_approved": {
        "type": "boolean", "description": "Commissioner's written approval to exceed one half of wages (s. 32(3)).",
    },
}
_LATE = {
    "wages_basis": {
        "type": "string", "enum": list(WAGE_BASES),
        "description": "wage_period_end for wages due under s. 23. contract_end for wages up to the end of the contract.",
    },
    "due_date": {**_DATE, "description": "Last day of the wage period, or the day the contract ended. Not before 1997-06-27."},
    "paid_date": {**_DATE, "description": "Day the wages were paid. Supply this or as_of_date."},
    "as_of_date": {**_DATE, "description": "Day to test wages that are still unpaid."},
    **_WEATHER,
}
_FIELDS = {"end_of_year_payment": _EOY, "wage_deductions": _DEDUCTIONS, "late_wages": _LATE}
_REQUIRED = {
    "end_of_year_payment": ["employment_start_date", "has_continuous_contract", "annual_payment_agreed", "discretion_term"],
    "wage_deductions": ["wages_payable_cents"],
    "late_wages": ["wages_basis", "due_date"],
}

TOOLS = [{
    "name": TOOL,
    "description": "Cap. 57: an end of year payment the contract provides for (ss. 11A-11F), limits on deductions from wages in "
                   "one wage period (s. 32), or late wages (ss. 10A, 23-25A). Statutory minimum only. Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES)
                               + " Fields of another mode are rejected.",
            },
            **_EOY, **_DEDUCTIONS, **_LATE,
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]


def _date(args: dict[str, Any], key: str) -> date:
    day = req_iso_date(args.get(key), key)
    if day.isoformat() != args[key]:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    return day


def _cents(args: dict[str, Any], key: str, min_val: int = 0) -> int:
    return req_int(args, key, default=0, min_val=min_val, max_val=MAX_CENTS) if key in args else 0


def _month(start: date, months: int) -> tuple[int, int, int]:
    index = start.year * 12 + start.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return year, month, calendar.monthrange(year, month)[1]


def _last_day(start: date, months: int, *, clamp: bool = False) -> date:
    """Last day of a period of calendar months that includes its first day."""
    year, month, length = _month(start, months)
    if start.day <= length:
        return date(year, month, start.day) - timedelta(days=1)
    return date(year, month, length - (1 if clamp else 0))


def _payment_period(args: dict[str, Any]) -> tuple[date, date]:
    dates = {"payment_period_start", "payment_period_end"} & args.keys()
    if ("lunar_year" in args) == bool(dates) or len(dates) == 1:
        raise ValueError("Supply payment_period_start and payment_period_end, or lunar_year alone.")
    if dates:
        start, end = _date(args, "payment_period_start"), _date(args, "payment_period_end")
    else:
        year = req_int(args, "lunar_year", min_val=1900, max_val=2200)
        new_years = {
            int(h["date"][:4]): date.fromisoformat(h["date"])
            for h in load_fact_json(HOLIDAY_FILE)["holidays"]
            if h["summary"].replace("\u2019", "'") == "Lunar New Year's Day"
        }
        if year not in new_years or year + 1 not in new_years:
            raise ValueError("lunar_year is outside the pinned holiday table. Supply the two payment period dates.")
        start, end = new_years[year], new_years[year + 1] - timedelta(days=1)
    if not 0 <= (end - start).days < MAX_PERIOD_DAYS:
        raise ValueError(f"The payment period must be 1 to {MAX_PERIOD_DAYS} days.")
    return start, end


def _closed_days(args: dict[str, Any]) -> set[str]:
    """Public holidays other than Sundays, and the severe weather days supplied."""
    from hk_rules_mcp import mcp_server

    raw = args.get("severe_weather_dates", [])
    if not isinstance(raw, list) or len(raw) > MAX_WEATHER_DATES:
        raise ValueError(f"severe_weather_dates must be a list of at most {MAX_WEATHER_DATES} dates.")
    closed = {_date({"severe_weather_dates": day}, "severe_weather_dates").isoformat() for day in raw}
    return closed | mcp_server.load_holidays().keys()


def _move_on(day: date, closed: set[str]) -> date:
    """The first day from `day` on that is not a Sunday, another public holiday or a severe weather day."""
    while day.weekday() == 6 or day.isoformat() in closed:
        day += timedelta(days=1)
    return day


def _pay_by(args: dict[str, Any], due: date, days: int) -> dict[str, Any]:
    """The 7 days leave out the due day, and move on from a holiday or severe weather day (Cap. 1 s. 71(1)(a) and (b))."""
    seventh = due + timedelta(days=days)
    day = _move_on(seventh, _closed_days(args))
    out: dict[str, Any] = {"seventh_day": seventh.isoformat(), "pay_by_date": day.isoformat()}
    if "severe_weather_dates" not in args:
        out["severe_weather_note"] = (
            f"Assumes no gale (No. 8 or above) or black rainstorm warning on {day.isoformat()}. A warning on any part of that "
            "day extends the deadline (Cap. 1 s. 71(1)(b)); list such dates in severe_weather_dates."
        )
    return out


def _reference_periods(hired: date, due: date) -> dict[tuple[date, date], int | None]:
    """Reference periods for a due day, with their whole calendar months (None if that is not a clear count).

    Months are whole only if the day after the period has the same day number as the hiring date. 29 October to 28 February is
    not: it is also November to February and 3 more days.
    """
    periods: dict[tuple[date, date], int | None] = {}
    for after in (due, due.replace(day=1)):  # s. 11A(3) as written, then Concise Guide Appendix 1.
        year, month, length = _month(after, -12)
        start = date(year, month, after.day) if after.day <= length else date(year, month + 1, 1)
        end = after - timedelta(days=1)
        if hired <= start:
            periods[start, end] = 12
        elif hired <= end:
            whole = after.day == hired.day
            periods[hired, end] = (after.year - hired.year) * 12 + after.month - hired.month if whole else None
    return periods


def _full_month(args: dict[str, Any], hired: date, due: date) -> tuple[int, int] | None:
    """Full month's wages as an exact fraction (s. 11A(3)-(5) and Concise Guide Appendix 1), or None."""
    dates = {"reference_period_start", "reference_period_end"} & args.keys()
    off = {"disregarded_days", "disregarded_wages_cents"} & args.keys()
    if "full_month_wages_cents" in args:
        if dates or off or "reference_wages_cents" in args:
            raise ValueError("Supply full_month_wages_cents or the reference wages, not both.")
        return _cents(args, "full_month_wages_cents"), 1
    if "reference_wages_cents" not in args:
        if dates or off:
            raise ValueError("Reference period fields need reference_wages_cents.")
        return None
    if len(dates) != 2 or len(off) == 1:
        raise ValueError("reference_wages_cents needs reference_period_start and reference_period_end. disregarded_days and "
                         "disregarded_wages_cents go together.")
    start, end = _date(args, "reference_period_start"), _date(args, "reference_period_end")
    periods = _reference_periods(hired, due)
    if (start, end) not in periods:
        expected = " or ".join(f"{a.isoformat()} to {b.isoformat()}" for a, b in periods) or "none before the due day"
        raise ValueError(f"The reference period does not fit the due day {due.isoformat()}. Expected: {expected}.")
    months = periods[start, end]
    if months is None:
        raise ValueError("The reference period is not clearly a whole number of calendar months, and neither the Ordinance nor "
                         "the Concise Guide says how to count the rest. Supply full_month_wages_cents instead.")
    days = (end - start).days + 1
    wages, off_wages = _cents(args, "reference_wages_cents"), _cents(args, "disregarded_wages_cents")
    off_days = req_int(args, "disregarded_days", default=0, max_val=365)
    if off_days >= days or off_wages > wages or (off_wages and not off_days):
        raise ValueError("The disregarded days and wages must be part of the reference period.")
    return (wages - off_wages) * days, months * (days - off_days)


def _end_of_year_payment(args: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    facts = load_fact_json(FACT_FILE)
    begin, end = _payment_period(args)
    hired = _date(args, "employment_start_date")
    left = _date(args, "employment_end_date") if "employment_end_date" in args else None
    if (left is None) != ("termination" not in args):
        raise ValueError("Supply employment_end_date and termination together.")
    kind = req_enum(args, "termination", TERMINATIONS) if left else None
    if hired > end or (left and (left < begin or left < hired)):
        raise ValueError("The employment must overlap the payment period.")
    probation = _date(args, "probation_end_date") if "probation_end_date" in args else None
    if probation and probation < hired:
        raise ValueError("probation_end_date is before employment_start_date.")
    made = _date(args, "contract_date") if "contract_date" in args else hired
    if made > hired:
        raise ValueError("contract_date is after employment_start_date. Give the date the contract was first made.")
    due_term = _date(args, "contract_due_date") if "contract_due_date" in args else None
    profits = _date(args, "profits_ascertained_date") if "profits_ascertained_date" in args else None
    agreed = req_bool(args, "annual_payment_agreed", default=False)
    continuous = req_bool(args, "has_continuous_contract", default=False)
    discretion = req_enum(args, "discretion_term", DISCRETION)
    amount = _cents(args, "contract_amount_cents", 1)
    part_amount = _cents(args, "contract_pro_rata_cents", 1)

    first, last = max(begin, hired), min(end, left or end)
    service, period = (last - first).days + 1, (end - begin).days + 1
    whole = service == period
    if whole and part_amount:
        raise ValueError("contract_pro_rata_cents is only for part of a payment period.")
    if due_term and due_term < first:
        raise ValueError("contract_due_date is before the payment period or the employment starts.")

    # ss. 11E(2) and 11F(4) need a termination after the period; s. 11F(3)(a) covers one in it or on its expiry.
    left_in_period = bool(left and left <= end)
    if left and left_in_period and not whole:
        due, due_section = profits or left, "11F(3)(a)"
    elif left and not left_in_period and due_term and left < due_term:
        due, due_section = profits or left, "11E(2)" if whole else "11F(4)"
    else:
        due, due_section = due_term or end, "11E(1)" if whole else "11F(3)(b)"
    if due.isoformat() < facts["average_wages_from"]:
        raise ValueError("Payments due before 2007-07-13 are not supported.")
    if profits:
        if left is None or due_section in ("11E(1)", "11F(3)(b)"):
            raise ValueError("profits_ascertained_date only matters if the contract ended before the payment was due.")
        if not (amount if whole else part_amount):
            raise ValueError("profits_ascertained_date needs an amount worked out from the profits: contract_amount_cents, or "
                             "contract_pro_rata_cents for part of a period. A full month's wages is not one.")
        if profits < left:
            raise ValueError("Profits ascertained before the contract ended are not supported.")
    month = _full_month(args, hired, due)

    notes: list[str] = []
    out: dict[str, Any] = {
        "rule_id": "labour.cap57.end_of_year_payment",
        "payment_period_start": begin.isoformat(), "payment_period_end": end.isoformat(),
        "payment_period_days": period, "service_days": service, "whole_period_employed": whole,
    }

    def no_payment(result: str, section: str, reason: str) -> tuple[dict[str, Any], list[str]]:
        unused = [key for key in ("contract_amount_cents", "contract_pro_rata_cents") if key in args]
        return {
            **out, "result": result, "section": section, "reason": reason,
            "contract_note": "This is about the statutory payment only. The contract may give more.",
            **({"contract_amounts_not_used": unused} if unused else {}),
        }, notes

    if not agreed:
        return no_payment("not_covered", "11A(1)", "No annual payment is agreed, and the Ordinance does not require one.")
    if not continuous:
        return no_payment("not_covered", "11B(1)", "Part IIA needs a continuous contract.")
    if discretion == "written":
        return no_payment("not_covered", "11A(1) and 11AA(1)",
                          "A written term makes the whole payment gratuitous or discretionary, so it is not an end of year "
                          "payment.")
    if discretion == "unclear":
        notes.append("Whether the payment is contractual turns on the terms and the evidence.")
        return no_payment("undetermined", "11A(1) and 11AA(1)",
                          "A guaranteed part can be tested alone, with discretion_term none.")
    if discretion == "unwritten" and made.isoformat() < facts["presumption_from"]:
        notes.append("The s. 11AA presumption does not apply to a contract made before 27 June 1997.")
        return no_payment("undetermined", "11AA(2)", "Whether the payment is contractual has to be shown by evidence.")

    if not whole:
        # The 3 months leave out probation (at most 3 months of it); the payment itself does not (s. 11F(1A) and (2)).
        months, cap = facts["qualifying_months"], facts["probation_excluded_months_max"]

        def gate(cap_from: date, clamp: bool = False) -> tuple[date, date]:
            counted = first
            if probation:
                counted = max(first, min(probation, _last_day(cap_from, cap, clamp=clamp)) + timedelta(days=1))
            return counted, _last_day(counted, months, clamp=clamp)

        counted_from, needed = gate(hired)
        qualifies = last >= needed
        out |= {"qualifying_service_from": counted_from.isoformat(), "qualifying_service_met_on": needed.isoformat(),
                "three_month_gate_met": qualifies}
        if left_in_period and kind in ("employee", "employer_summary_s9"):
            why = "The employee ended the contract, not under s. 10." if kind == "employee" else "Dismissal under s. 9."
            return no_payment("not_payable", "11F(1B)", why)
        if qualifies != (last >= gate(hired, clamp=True)[1]):
            notes.append("The 3 months run from a day that the last month does not have, and the result depends on how "
                         "they are counted. This takes the stricter count.")
        if qualifies != (last >= gate(first)[1]):
            notes.append("Probation started before the payment period. This leaves out at most the first 3 months of the "
                         "employment. Leaving out up to 3 months of probation in the payment period gives a different result.")
        if not qualifies:
            return no_payment("not_payable", "11F(1) and (1A)", "Under 3 months of service in the period after probation.")

    if whole:
        if amount:
            pay, basis = amount, "contract_amount"
        elif month:
            pay, basis = month[0] // month[1], "full_month_wages"
        else:
            raise ValueError("Supply contract_amount_cents, or the wages for a full month's wages (s. 11D).")
        result, amount_section = "full", "11D"
    else:
        if part_amount:
            pay, basis = part_amount, "contract_proportion"
        elif month:
            pay, basis = month[0] * service // (month[1] * period), "full_month_wages_pro_rata"
            if amount:
                out["contract_amount_pro_rata_cents"] = amount * service // period
                notes.append("The contract states the whole payment but not the part payment, so s. 11F(2)(b) uses a full "
                             "month's wages. contract_amount_pro_rata_cents is only what a term for the same proportion of "
                             "the whole payment would give.")
        else:
            raise ValueError("Supply contract_pro_rata_cents, or the wages for a full month's wages (s. 11F(2)(b)).")
        result, amount_section = "pro_rata", "11F(2)"
    if month:
        out["full_month_wages_cents"] = month[0] // month[1]
    if left is None and due > end:
        out["employment_note"] = "Assumes the contract does not end before the due date. If it does, the due date is earlier."
    out |= {
        "result": result, "section": amount_section, "payment_basis": basis, "end_of_year_payment_cents": pay,
        "due_date": due.isoformat(), "due_section": due_section, **_pay_by(args, due, facts["payment_days"]),
        "late_interest_under_s25a": False,
        "rounding_note": "Rounded down to a cent. The Ordinance does not say how to round.",
    }
    return out, notes


def _wage_deductions(args: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    facts = load_fact_json(FACT_FILE)
    wages, absence = _cents(args, "wages_payable_cents"), _cents(args, "absence_cents")
    if absence > wages:
        raise ValueError("absence_cents cannot exceed wages_payable_cents.")
    cases = args.get("damage_cases", [])
    if not isinstance(cases, list) or ("damage_cases" in args and not 1 <= len(cases) <= MAX_CASES):
        raise ValueError(f"damage_cases must contain 1 to {MAX_CASES} cases.")
    claimed, damage, per_case, over_deducted = 0, 0, [], 0
    for case in cases:
        if not isinstance(case, dict) or not {"loss_cents"} <= case.keys() <= {
            "loss_cents", "already_deducted_cents", "claimed_cents",
        }:
            raise ValueError("Each damage case needs loss_cents and may give already_deducted_cents and claimed_cents.")
        if None in case.values():
            raise ValueError("Omit optional fields of a damage case instead of passing null.")
        loss = req_int(case, "loss_cents", max_val=MAX_CENTS)
        earlier = req_int(case, "already_deducted_cents", default=0, max_val=MAX_CENTS)
        limit = min(loss, facts["damage_per_case_cents"])
        claim = req_int(case, "claimed_cents", default=max(0, loss - earlier), max_val=MAX_CENTS)
        claimed += claim
        per_case.append(max(0, limit - earlier))
        damage += min(claim, per_case[-1])
        over_deducted += max(0, earlier - limit)
    advance = _cents(args, "advance_recovery_cents")
    others = sum(_cents(args, key) for key in OTHER_HEADS)
    order = _cents(args, "maintenance_order_cents")
    approved = req_bool(args, "over_half_approved", default=False)
    asked, available = claimed + advance + others, wages - absence

    def limits(base: int) -> dict[str, Any]:
        """Limits if `base` is the wages payable in s. 32(2)(b), (2)(e) and (3)."""
        damage_ok = min(damage, base // facts["damage_wage_divisor"], available)
        advance_ok = min(advance, base // facts["advance_wage_divisor"], available)
        permitted = min(damage_ok + advance_ok + others, available)
        if not approved:
            permitted = min(permitted, base // facts["aggregate_wage_divisor"])
        left = available - permitted
        return {
            "damage_permitted_cents": damage_ok, "advance_recovery_permitted_cents": advance_ok,
            "permitted_deductions_cents": permitted, "excess_deductions_cents": asked - permitted,
            "within_limits": asked == permitted,
            "maintenance_order_payable_cents": min(order, left),
            "maintenance_order_shortfall_cents": order - min(order, left),
            "wages_after_deductions_cents": left - min(order, left),
        }

    main, after_absence = limits(wages), limits(available)
    notes: list[str] = []
    if main != after_absence:
        notes.append("The limits here use wages before the absence deduction. If wages payable means wages after it, the "
                     "limits are lower; see limits_after_absence.")
    out: dict[str, Any] = {
        "rule_id": "labour.cap57.wage_deductions",
        "section": "32",
        "damage_per_case_limits_cents": per_case,
        "damage_over_deducted_earlier_cents": over_deducted,
        "other_heads_cents": others,
        "half_wages_limit_cents": None if approved else wages // facts["aggregate_wage_divisor"],
        "absence_cents": absence,
        **main,
        "scope_note": "within_limits tests the amounts for this wage period, not whether each deduction is lawful. The figures "
                      "for damage and advances are the most each could take alone. If the one-half limit bites, s. 32 does "
                      "not say which deduction gives way; deductions such as MPF contributions are also required by their own "
                      "Ordinance.",
        "final_pay_note": "Not included: a deduction for notice not given (s. 25(3)), and wages already paid early for work "
                          "done (s. 32(4)).",
    }
    if order:
        out["maintenance_order_note"] = (
            "An attachment order is outside the one-half limit (s. 32(3)). It is reduced if it and the other deductions exceed "
            "the wages (Cap. 13 s. 20(5), Cap. 16 s. 9A(5), Cap. 192 s. 28(5)). The employee still owes the shortfall."
        )
    if notes:
        out["limits_after_absence"] = after_absence
    return out, notes


def _late_wages(args: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    facts = load_fact_json(FACT_FILE)
    basis = req_enum(args, "wages_basis", WAGE_BASES)
    due = _date(args, "due_date")
    if due.isoformat() < facts["presumption_from"]:
        raise ValueError("Wages due before 1997-06-27, when s. 25A began, are not supported.")
    if ("paid_date" in args) == ("as_of_date" in args):
        raise ValueError("Supply either paid_date or as_of_date.")
    paid = "paid_date" in args
    day = _date(args, "paid_date" if paid else "as_of_date")
    window = _pay_by(args, due, facts["payment_days"])
    late = day.isoformat() > window["pay_by_date"]
    if not late:
        window.pop("severe_weather_note", None)  # A warning can only extend the deadline.
    notes: list[str] = []
    out: dict[str, Any] = {
        "rule_id": "labour.cap57.late_wages",
        "section": "23 and 25A" if basis == "wage_period_end" else "24, 25 and 25A",
        "due_date": due.isoformat(), **window,
        "paid": paid,
        "interest_payable": late,
        "interest_from": due.isoformat() if late else None,
        "interest_days_so_far": (day - due).days if late else 0,
        "interest_note": "Interest runs from the due date, not from the end of the 7 days, at the rate fixed under s. 50 of "
                         "the District Court Ordinance (Cap. 336). The rate is not included here. It covers wages and the "
                         "sum in s. 25(2)(a) only, not other termination payments.",
    }
    if basis == "wage_period_end":
        year, month, length = _month(due, facts["late_wages_termination_months"])
        month_end = date(year, month, min(due.day, length))
        out |= {
            "deemed_termination_section": "10A",
            "last_day_within_one_month": month_end.isoformat(),
            "unpaid_after_one_month": day > month_end,
            "deemed_termination_note": "If wages are still unpaid after that day, the employee may end the contract without "
                                       "notice, and the employer is treated as ending it with payment in lieu (s. 10A). The "
                                       "contract does not end by itself.",
        }
        extended = _move_on(month_end, _closed_days(args))
        if extended != month_end:
            out["last_day_if_month_is_extended"] = extended.isoformat()
            notes.append("The month in s. 10A ends on a holiday or severe weather day. It is not extended here: the Court of "
                         "Appeal has said that Cap. 1 s. 71(1)(b) extends periods of days, not months (Li Tat Kong v Official "
                         "Receiver, CACV 220/2000, para. 29). That view was not needed for its decision. After "
                         "last_day_if_month_is_extended the month has ended on either view.")
    return out, notes


_EVALUATORS = {"end_of_year_payment": _end_of_year_payment, "wage_deductions": _wage_deductions, "late_wages": _late_wages}


def handle_hk_cap57_eoy_deductions_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, notes = _EVALUATORS[mode](arguments)
    pins = [fact_pin_for(FACT_FILE)]
    if "lunar_year" in arguments or "pay_by_date" in result:
        pins.append(fact_pin_for(HOLIDAY_FILE))
    receipt = {
        "ok": True, "mode": mode,
        "verification_tier": "tier1_official_vectors" if notes else "tier3_lean4_proved",
        **({"lean_theorems": list(_LEAN_THEOREMS[mode])} if not notes else {}),
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": pins,
    }
    if "pay_by_date" in result:
        last_days = ("seventh_day", "pay_by_date", "last_day_within_one_month", "last_day_if_month_is_extended")
        years = tuple(int(result[key][:4]) for key in last_days if key in result)
        mcp_server._apply_holiday_coverage_guard(receipt, years, mcp_server.load_holiday_coverage_years())
        if receipt["verification_tier"] != "tier3_lean4_proved":
            receipt.pop("lean_theorems", None)
    return receipt


HANDLERS = {TOOL: handle_hk_cap57_eoy_deductions_eval}
