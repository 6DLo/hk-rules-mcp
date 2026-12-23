"""Cap. 485 MPF Regular-Employee Monthly Contribution Brackets & 30-Day New-Hire Holiday plugin."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.engine import format_hkd, parse_ymd_key
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_int, req_iso_date

FACT_FILE = "facts/cap485_mpf.json"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_mpf_eval",
        "description": (
            "Deterministic Hong Kong Cap. 485 Mandatory Provident Fund Schemes Ordinance (MPFSO) "
            "regular-employee (aged 18-64 on calendar-month wage periods) monthly mandatory "
            "contribution calculator. Enforces HK$7,100 minimum relevant income (employee HK$0, "
            "employer 5%), HK$7,100-HK$30,000 5%-each band (half-up to nearest HK cent), HK$30,000 "
            "maximum relevant income (capped at HK$1,500 each), and Cap. 485 s.7A(7) (enrolled regular "
            "employees) / s.7AA(7)(a) (unenrolled employees) 30-day employee-only new-hire contribution "
            "holiday (exempting calendar-month wage periods commencing on or before the 30th day of "
            "employment while employer contributes from day 1)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "monthly_relevant_income_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Monthly relevant income in exact HK cents (e.g. HK$15,000 = 1500000).",
                },
                "contribution_period_start_date": {
                    "type": "string",
                    "description": "Date within the evaluated calendar-month wage period (YYYY-MM-DD).",
                },
                "employment_start_date": {
                    "type": "string",
                    "description": (
                        "Optional employee commencement date (YYYY-MM-DD). Omit for established employees "
                        "past the 30-day new-hire holiday; must not be after the evaluated contribution month."
                    ),
                },
            },
            "required": ["monthly_relevant_income_cents", "contribution_period_start_date"],
        },
    }
]


def _next_month_first(d: dt.date) -> dt.date:
    if d.month == 12:
        return dt.date(d.year + 1, 1, 1)
    return dt.date(d.year, d.month + 1, 1)


def _pct_half_up_cents(cents: int, rate_pct: int) -> int:
    return (cents * rate_pct + 50) // 100


def eval_mpf(
    *,
    monthly_relevant_income_cents: int,
    contribution_period_start_date: str,
    employment_start_date: str | None = None,
) -> dict[str, Any]:
    if monthly_relevant_income_cents < 0:
        raise ValueError("monthly_relevant_income_cents must be non-negative.")

    _, period_iso = parse_ymd_key(contribution_period_start_date)
    period_month_start = dt.date.fromisoformat(period_iso).replace(day=1)

    schedule = load_fact_json(FACT_FILE)
    min_ri = int(schedule["minimum_relevant_income_cents"])
    max_ri = int(schedule["maximum_relevant_income_cents"])
    rate_pct = int(schedule["mandatory_contribution_rate_pct"])
    max_cap = int(schedule["maximum_mandatory_contribution_cents"])
    hol_days = int(schedule["new_employee_contribution_holiday_days"])

    start_iso: str | None = None
    resume_iso: str | None = None
    employee_on_holiday = False
    if employment_start_date is not None:
        _, start_iso = parse_ymd_key(employment_start_date)
        start_dt = dt.date.fromisoformat(start_iso)
        if period_month_start < start_dt.replace(day=1):
            raise ValueError("contribution_period_start_date cannot precede employment_start_date's calendar month.")
        thirtieth_day = start_dt + dt.timedelta(days=hol_days - 1)
        last_exempt_month = thirtieth_day.replace(day=1)
        resume_iso = _next_month_first(last_exempt_month).isoformat()
        employee_on_holiday = period_month_start <= thirtieth_day

    if monthly_relevant_income_cents < min_ri:
        employee_cents = 0
        employer_cents = _pct_half_up_cents(monthly_relevant_income_cents, rate_pct)
    elif monthly_relevant_income_cents <= max_ri:
        shared_cents = _pct_half_up_cents(monthly_relevant_income_cents, rate_pct)
        employee_cents = employer_cents = shared_cents
    else:
        employee_cents = employer_cents = max_cap

    if employee_on_holiday:
        employee_cents = 0

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap485.mpfso.mandatory_contribution",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.Cap485.MpfContribution.mpf_contributions_bounded_by_1500_hkd",
            "HKRules.Rules.Cap485.MpfContribution.mpf_employer_and_employee_monotone_in_income",
            "HKRules.Rules.Cap485.MpfContribution.mpf_below_7100_exempts_employee_not_employer",
            "HKRules.Rules.Cap485.MpfContribution.s7a7_30day_holiday_asymmetrical_employer_unaffected",
            "HKRules.Rules.Cap485.MpfContribution.mpfa_jan16_vs_jan02_calendar_month_boundary",
        ],
        "regime_applied": (
            "Cap. 485 MPFSO Mandatory Contributions for Regular Employees (aged 18-64, calendar-month "
            "wage period: HK$7,100 min / HK$30,000 max RI, 5% each capped at HK$1,500; s.7A(7) (enrolled) "
            "& s.7AA(7)(a) (unenrolled) 30-day employee-only new-hire holiday)"
        ),
        "relevant_income_cents": monthly_relevant_income_cents,
        "employment_start_date": start_iso,
        "contribution_period": period_month_start.isoformat(),
        "employee_contribution_holiday": employee_on_holiday,
        "employee_contributions_resume": resume_iso,
        "employee_mandatory_contribution_cents": employee_cents,
        "employer_mandatory_contribution_cents": employer_cents,
        "total_mandatory_contribution_cents": employee_cents + employer_cents,
        "employee_mandatory_contribution_hkd": format_hkd(employee_cents),
        "employer_mandatory_contribution_hkd": format_hkd(employer_cents),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if employee_on_holiday and monthly_relevant_income_cents >= min_ri:
        res["stale_weight_warning"] = (
            "Cap. 485 s.7A(7) (enrolled regular employees) and s.7AA(7) (unenrolled employees) exempt "
            "the employee (not the employer) from mandatory MPF for the first 30 days of employment "
            "and any calendar-month wage period commencing on or before day 30."
        )
    elif 0 < monthly_relevant_income_cents < min_ri:
        res["stale_weight_warning"] = (
            "Monthly relevant income below HK$7,100 (Cap. 485 Schedule 2) exempts the employee "
            "from mandatory MPF while the employer must still contribute 5%."
        )
    return res


def handle_hk_mpf_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    income = req_int(arguments, "monthly_relevant_income_cents", min_val=0)
    period_iso = req_iso_date(
        arguments.get("contribution_period_start_date"), "contribution_period_start_date"
    ).isoformat()
    raw_start = arguments.get("employment_start_date")
    start_iso = req_iso_date(raw_start, "employment_start_date").isoformat() if raw_start is not None else None
    return eval_mpf(
        monthly_relevant_income_cents=income,
        contribution_period_start_date=period_iso,
        employment_start_date=start_iso,
    )


HANDLERS = {"hk_mpf_eval": handle_hk_mpf_eval}
