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
STATUTORY_CUTOFFS = {
    "cap57_eoy_presumption_and_late_wage_interest": "1997-06-27",
    "cap57_eoy_12_month_average_wages": "2007-07-13",
}

MAX_CENTS = 10**15
MAX_CASES = 200
MAX_PERIOD_DAYS = 400
MODES = ("end_of_year_payment", "wage_deductions", "late_wages")
TERMINATIONS = ("employer", "employer_summary_s9", "employee", "employee_s10", "employee_s10a")
DISCRETION = ("none", "written", "unwritten")
WAGE_BASES = ("wage_period_end", "contract_end")
OTHER_HEADS = (
    "meals_cents", "accommodation_cents", "loan_cents", "scheme_contributions_cents", "paternity_pay_cents",
    "statutory_deductions_cents", "commissioner_approved_cents",
)

_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_DATE = {"type": "string", "format": "date"}
_EOY = {
    "payment_period_start": {**_DATE, "description": "First day of the payment period in the contract."},
    "payment_period_end": {**_DATE, "description": "Last day of that period, at most 400 days in all."},
    "lunar_year": {
        "type": "integer", "minimum": 1900, "maximum": 2200,
        "description": "Use instead of the two dates if the contract names no payment period (s. 11C(b)). "
                       "Calendar year in which the lunar year starts.",
    },
    "employment_start_date": _DATE,
    "employment_end_date": {**_DATE, "description": "Last day of employment. Omit if employment continues after the period."},
    "termination": {
        "type": "string", "enum": list(TERMINATIONS),
        "description": "Required with employment_end_date. employee_s10 is for good cause under s. 10; employee_s10a is for "
                       "wages over one month late. Expiry of a fixed term, retirement and death are not covered.",
    },
    "probation_end_date": {**_DATE, "description": "Last day of probation running from employment_start_date, if any."},
    "has_continuous_contract": {"type": "boolean"},
    "discretion_term": {
        "type": "string", "enum": list(DISCRETION),
        "description": "Is the payment said to be gratuitous or at the employer's discretion? written means a written term of "
                       "the contract says so; unwritten means only the employer says so.",
    },
    "contract_date": {**_DATE, "description": "Date the contract was made, if not employment_start_date (s. 11AA(2))."},
    "contract_amount_cents": {
        **_CENTS, "minimum": 1, "description": "Payment for a whole period, if the contract states it.",
    },
    "contract_pro_rata_cents": {
        **_CENTS, "minimum": 1,
        "description": "Payment for this part period, if the contract states how to work it out (s. 11F(2)(a)).",
    },
    "full_month_wages_cents": {
        **_CENTS, "description": "Monthly average wages under s. 11A(3)-(5), if already known. Or supply the wages below.",
    },
    "reference_wages_cents": {
        **_CENTS, "description": "Wages for the 12 months before the due day, or for the shorter employment.",
    },
    "reference_months": {
        "type": "integer", "minimum": 1, "maximum": 12,
        "description": "Calendar months in that reference period. If omitted, 12 is assumed.",
    },
    "reference_days": {"type": "integer", "minimum": 28, "maximum": 366, "description": "Days in that reference period."},
    "disregarded_days": {
        "type": "integer", "minimum": 0, "maximum": 365,
        "description": "Days in it of leave, or without work provided, that were paid at less than full wages (s. 11A(4)).",
    },
    "disregarded_wages_cents": {**_CENTS, "description": "Wages paid for the disregarded days."},
    "contract_due_date": {**_DATE, "description": "Day on which the contract says the payment is due."},
    "profits_ascertained_date": {
        **_DATE, "description": "Only for a payment based on the employer's profits: day the profits were ascertained.",
    },
}
_DEDUCTIONS = {
    "wages_payable_cents": {
        **_CENTS, "description": "Wages payable for the wage period, before any deduction for absence.",
    },
    "absence_cents": {**_CENTS, "description": "In proportion to the time absent, for time-based pay (s. 32(2)(a))."},
    "damage_cases": {
        "type": "array", "minItems": 1, "maxItems": MAX_CASES,
        "description": "One entry for each case of damage or loss caused by the employee's neglect or default.",
        "items": {
            "type": "object",
            "properties": {
                "loss_cents": _CENTS,
                "already_deducted_cents": {
                    **_CENTS, "description": "Deducted for the same case in earlier wage periods. Omit if none.",
                },
            },
            "required": ["loss_cents"],
            "additionalProperties": False,
        },
    },
    "advance_recovery_cents": {**_CENTS, "description": "Recovery of an advance or over-payment of wages."},
    "meals_cents": {**_CENTS, "description": "At most the employer's cost, for meals supplied at the employee's request."},
    "accommodation_cents": _CENTS,
    "loan_cents": {**_CENTS, "description": "Loan recovery with the employee's written consent."},
    "scheme_contributions_cents": {**_CENTS, "description": "Medical, retirement or thrift schemes at written request."},
    "paternity_pay_cents": {**_CENTS, "description": "Recovery allowed by s. 15L(4)."},
    "statutory_deductions_cents": {
        **_CENTS, "description": "Required or authorized by an enactment, such as MPF. Not maintenance orders.",
    },
    "commissioner_approved_cents": {**_CENTS, "description": "Other deductions approved under s. 32(2)(i)."},
    "maintenance_order_cents": {**_CENTS, "description": "Attachment order named in s. 32(3)."},
    "over_half_approved": {
        "type": "boolean", "description": "Commissioner's written approval to exceed one half of wages (s. 32(3)).",
    },
}
_LATE = {
    "wages_basis": {
        "type": "string", "enum": list(WAGE_BASES),
        "description": "wage_period_end for wages due under s. 23. contract_end for wages up to the end of the contract.",
    },
    "due_date": {**_DATE, "description": "Last day of the wage period, or the day the contract ended. From 1997-06-27."},
    "paid_date": {**_DATE, "description": "Day the wages were paid. Supply this or as_of_date."},
    "as_of_date": {**_DATE, "description": "Day to test wages that are still unpaid."},
}
_FIELDS = {"end_of_year_payment": _EOY, "wage_deductions": _DEDUCTIONS, "late_wages": _LATE}
_REQUIRED = {
    "end_of_year_payment": ["employment_start_date", "has_continuous_contract", "discretion_term"],
    "wage_deductions": ["wages_payable_cents"],
    "late_wages": ["wages_basis", "due_date"],
}

TOOLS = [{
    "name": TOOL,
    "description": "Cap. 57 end of year payment (ss. 11A-11F), limits on deductions from wages in one wage period (s. 32), "
                   "or late wages (ss. 10A, 23-25A). Amounts are in HK cents.",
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


def _full_month(args: dict[str, Any]) -> tuple[int, int] | None:
    """Full month's wages as an exact fraction (s. 11A(3)-(5) and Concise Guide Appendix 1), or None."""
    parts = {"reference_months", "reference_days", "disregarded_days", "disregarded_wages_cents"} & args.keys()
    if "full_month_wages_cents" in args:
        if parts or "reference_wages_cents" in args:
            raise ValueError("Supply full_month_wages_cents or the reference wages, not both.")
        return _cents(args, "full_month_wages_cents"), 1
    if "reference_wages_cents" not in args:
        if parts:
            raise ValueError("Reference period fields need reference_wages_cents.")
        return None
    wages, off_wages = _cents(args, "reference_wages_cents"), _cents(args, "disregarded_wages_cents")
    months = req_int(args, "reference_months", default=12, min_val=1, max_val=12)
    days = req_int(args, "reference_days", min_val=28, max_val=366)
    off_days = req_int(args, "disregarded_days", default=0, max_val=365)
    if not 28 * months <= days <= 31 * months or months == 12 and days < 365:
        raise ValueError("reference_days does not fit reference_months.")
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
        raise ValueError("contract_date is after employment_start_date.")
    due_term = _date(args, "contract_due_date") if "contract_due_date" in args else None
    profits = _date(args, "profits_ascertained_date") if "profits_ascertained_date" in args else None
    continuous = req_bool(args, "has_continuous_contract", default=False)
    discretion = req_enum(args, "discretion_term", DISCRETION)
    amount = _cents(args, "contract_amount_cents", 1)
    part_amount = _cents(args, "contract_pro_rata_cents", 1)
    month = _full_month(args)

    first, last = max(begin, hired), min(end, left or end)
    service, period = (last - first).days + 1, (end - begin).days + 1
    whole = service == period
    notes: list[str] = []
    out: dict[str, Any] = {
        "rule_id": "labour.cap57.end_of_year_payment",
        "payment_period_start": begin.isoformat(), "payment_period_end": end.isoformat(),
        "payment_period_days": period, "service_days": service, "whole_period_employed": whole,
    }

    def no_payment(result: str, section: str, reason: str) -> tuple[dict[str, Any], list[str]]:
        return {**out, "result": result, "section": section, "reason": reason}, notes

    if not continuous:
        return no_payment("not_covered", "11B(1)", "Part IIA needs a continuous contract.")
    if discretion == "written":
        return no_payment("not_covered", "11A(1) and 11AA(1)",
                          "A written term makes the payment gratuitous or discretionary, so it is not an end of year payment.")
    if discretion == "unwritten" and made.isoformat() < facts["presumption_from"]:
        notes.append("The s. 11AA presumption does not apply to a contract made before 27 June 1997.")
        return no_payment("undetermined", "11AA(2)", "Whether the payment is contractual has to be shown by evidence.")

    if not whole:
        # The 3 months leave out probation (at most 3 months of it); the payment itself does not (s. 11F(1A) and (2)).
        months, cap = facts["qualifying_months"], facts["probation_excluded_months_max"]

        def gate(clamp: bool) -> tuple[date, date]:
            counted = first
            if probation:
                counted = max(first, min(probation, _last_day(hired, cap, clamp=clamp)) + timedelta(days=1))
            return counted, _last_day(counted, months, clamp=clamp)

        counted_from, needed = gate(False)
        qualifies = last >= needed
        out |= {"qualifying_service_from": counted_from.isoformat(), "qualifying_service_met_on": needed.isoformat(),
                "three_month_gate_met": qualifies}
        if qualifies != (last >= gate(True)[1]):
            notes.append("The 3 months run from a day that the last month does not have, and the result depends on how "
                         "they are counted. This takes the stricter count.")
        if not qualifies:
            return no_payment("not_payable", "11F(1) and (1A)", "Under 3 months of service in the period after probation.")
        if left and left <= end and kind in ("employee", "employer_summary_s9"):
            why = "The employee ended the contract, not under s. 10." if kind == "employee" else "Dismissal under s. 9."
            return no_payment("not_payable", "11F(1B)", why)

    ended_early = bool(left and left <= end and not whole)
    if ended_early:
        due, section = profits or left, "11F(3)(a)"
    else:
        due, section = due_term or end, "11E(1)" if whole else "11F(3)(b)"
        if left and left >= end and due_term and left < due_term:
            if left == end:
                notes.append("The contract ended on the last day of the period. ss. 11E(2) and 11F(4) speak of termination "
                             "after it, so the due date may instead be the contract date.")
            due, section = profits or left, "11E(2)" if whole else "11F(4)"
    assert due is not None
    if due.isoformat() < facts["average_wages_from"]:
        raise ValueError("Payments due before 2007-07-13 are not covered.")
    if profits and (section not in ("11F(3)(a)", "11E(2)", "11F(4)") or left is None or profits < left):
        raise ValueError("profits_ascertained_date is only for a contract that ended before the payment was due, "
                         "and not before the contract ended.")
    if due_term and due_term < begin:
        raise ValueError("contract_due_date is before the payment period.")

    if whole and part_amount:
        raise ValueError("contract_pro_rata_cents is only for part of a payment period.")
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
                notes.append("The contract states the whole payment but not the part payment. s. 11F(2)(b) then uses a full "
                             "month's wages, though s. 11F(1) speaks of a proportion of the whole payment. Both are shown.")
        else:
            raise ValueError("Supply contract_pro_rata_cents, or the wages for a full month's wages (s. 11F(2)(b)).")
        result, amount_section = "pro_rata", "11F(2)"
    if month:
        out["full_month_wages_cents"] = month[0] // month[1]
    out |= {
        "result": result, "section": amount_section, "payment_basis": basis, "end_of_year_payment_cents": pay,
        "due_date": due.isoformat(), "due_section": section,
        "pay_by_date": (due + timedelta(days=facts["payment_days"])).isoformat(),
        "late_interest_under_s25a": False,
        "rounding_note": "Rounded down to a cent. The Ordinance does not say how to round.",
    }
    return out, notes


def _allowed(facts: dict[str, Any], wages: int, damage: int, advance: int, others: int,
             approved: bool) -> tuple[int, int, int]:
    damage_ok = min(damage, wages // facts["damage_wage_divisor"])
    advance_ok = min(advance, wages // facts["advance_wage_divisor"])
    total = damage_ok + advance_ok + others
    if not approved:
        total = min(total, wages // facts["aggregate_wage_divisor"])
    return damage_ok, advance_ok, total


def _wage_deductions(args: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    facts = load_fact_json(FACT_FILE)
    wages, absence = _cents(args, "wages_payable_cents"), _cents(args, "absence_cents")
    if absence > wages:
        raise ValueError("absence_cents cannot exceed wages_payable_cents.")
    cases = args.get("damage_cases", [])
    if not isinstance(cases, list) or ("damage_cases" in args and not 1 <= len(cases) <= MAX_CASES):
        raise ValueError(f"damage_cases must contain 1 to {MAX_CASES} cases.")
    claimed, per_case = 0, []
    for case in cases:
        if not isinstance(case, dict) or not {"loss_cents"} <= case.keys() <= {"loss_cents", "already_deducted_cents"}:
            raise ValueError("Each damage case needs loss_cents and may give already_deducted_cents.")
        loss = req_int(case, "loss_cents", max_val=MAX_CENTS)
        earlier = req_int(case, "already_deducted_cents", default=0, max_val=MAX_CENTS)
        claimed += max(0, loss - earlier)
        per_case.append(max(0, min(loss, facts["damage_per_case_cents"]) - earlier))
    advance = _cents(args, "advance_recovery_cents")
    others = sum(_cents(args, key) for key in OTHER_HEADS)
    order = _cents(args, "maintenance_order_cents")
    approved = req_bool(args, "over_half_approved", default=False)

    damage_ok, advance_ok, total = _allowed(facts, wages, sum(per_case), advance, others, approved)
    permitted = min(total, wages - absence)
    notes: list[str] = []
    low = _allowed(facts, wages - absence, sum(per_case), advance, others, approved)
    if (damage_ok, advance_ok, permitted) != (low[0], low[1], min(low[2], wages - absence)):
        notes.append("The limits here use wages before the absence deduction. If wages payable means wages after it, the "
                     "limits are lower; see limits_after_absence.")
    left = wages - absence - permitted
    asked = claimed + advance + others
    out: dict[str, Any] = {
        "rule_id": "labour.cap57.wage_deductions",
        "section": "32",
        "damage_per_case_limits_cents": per_case,
        "damage_permitted_cents": damage_ok,
        "advance_recovery_permitted_cents": advance_ok,
        "other_heads_cents": others,
        "half_wages_limit_cents": None if approved else wages // facts["aggregate_wage_divisor"],
        "permitted_deductions_cents": permitted,
        "excess_deductions_cents": asked - permitted,
        "within_limits": asked == permitted,
        "absence_cents": absence,
        "maintenance_order_payable_cents": min(order, left),
        "maintenance_order_shortfall_cents": order - min(order, left),
        "wages_after_deductions_cents": left - min(order, left),
        "scope_note": "Absence and maintenance orders are outside the one-half limit (s. 32(3)). The Labour Department puts "
                      "a maintenance order after the other deductions. If the one-half limit bites, the Ordinance does "
                      "not say which deduction gives way.",
    }
    if notes:
        out["limits_after_absence"] = {
            "damage_permitted_cents": low[0], "advance_recovery_permitted_cents": low[1],
            "permitted_deductions_cents": min(low[2], wages - absence),
        }
    return out, notes


def _late_wages(args: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    facts = load_fact_json(FACT_FILE)
    basis = req_enum(args, "wages_basis", WAGE_BASES)
    due = _date(args, "due_date")
    if due.isoformat() < facts["presumption_from"]:
        raise ValueError("Interest and deemed termination for late wages apply from 1997-06-27.")
    if ("paid_date" in args) == ("as_of_date" in args):
        raise ValueError("Supply either paid_date or as_of_date.")
    paid = "paid_date" in args
    day = _date(args, "paid_date" if paid else "as_of_date")
    pay_by = due + timedelta(days=facts["payment_days"])
    late = day > pay_by
    out: dict[str, Any] = {
        "rule_id": "labour.cap57.late_wages",
        "section": "23 and 25A" if basis == "wage_period_end" else "24, 25 and 25A",
        "due_date": due.isoformat(),
        "pay_by_date": pay_by.isoformat(),
        "paid": paid,
        "interest_payable": late,
        "interest_from": due.isoformat() if late else None,
        "interest_days_so_far": (day - due).days if late else 0,
        "interest_note": "Interest runs from the due date, not from the end of the 7 days, at the rate fixed under s. 50 of "
                         "the District Court Ordinance (Cap. 336). The rate is not included here.",
    }
    if basis == "wage_period_end":
        year, month, length = _month(due, facts["late_wages_termination_months"])
        month_end = date(year, month, min(due.day, length))
        out |= {
            "deemed_termination_section": "10A",
            "last_day_within_one_month": month_end.isoformat(),
            "unpaid_after_one_month": day > month_end,
            "deemed_termination_note": "If wages are still unpaid after that day, the employee may end the contract without "
                                       "notice, and the employer is treated as ending it with payment in lieu (s. 10A).",
        }
    return out, []


_EVALUATORS = {"end_of_year_payment": _end_of_year_payment, "wage_deductions": _wage_deductions, "late_wages": _late_wages}


def handle_hk_cap57_eoy_deductions_eval(arguments: dict[str, Any]) -> dict[str, Any]:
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
    if "lunar_year" in arguments:
        pins.append(fact_pin_for(HOLIDAY_FILE))
    return {
        "ok": True, "mode": mode,
        "verification_tier": "tier1_official_vectors" if notes else "tier2_boundary_swept",
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": pins,
    }


HANDLERS = {TOOL: handle_hk_cap57_eoy_deductions_eval}
