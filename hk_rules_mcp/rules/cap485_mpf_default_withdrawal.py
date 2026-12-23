"""Cap. 485 MPF Default Contribution Surcharge, Penalty Tiers & Early-Withdrawal Gates (?packs=statutes)."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp import mcp_server
from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
FACT_FILE = "facts/cap485_mpf_default_withdrawal.json"
HOLIDAY_FACT_FILE = "facts/hk_public_holidays.json"
RULE_ID = "hk_statutes.cap485.mpf_default_withdrawal"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_saturday_blocks_contribution_day",
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_contribution_day_ge_raw_and_unblocked",
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_s18_surcharge_zero_when_timely_or_zero",
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_s18_surcharge_and_admin_floor",
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_s18_surcharge_and_admin_monotone",
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_withheld_employee_deduction_stricter",
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_pay_record_penalty_monotone",
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_early_retirement_vs_normal_retirement",
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_small_balance_and_once_departure_gates",
    "HKRules.Rules.Cap485.MpfDefaultWithdrawal.cap485_terminal_illness_cert_window_and_death",
)
STATUTORY_CUTOFFS = {"cap485_mpf_default_withdrawal_verified": "2026-04-30"}

MIN_SUPPORTED_YEAR = 1900
MAX_SUPPORTED_YEAR = 2100
MAX_AMOUNT_CENTS = 10**15
MAX_SEVERE_WEATHER_DAYS = 30
MAX_PRIOR_PAY_RECORD_BREACHES = 100
MAX_AGE_YEARS = 130
MAX_MONTHS = 1200
MAX_CERT_AGE_MONTHS = 120

WITHDRAWAL_GROUNDS = (
    "none",
    "normal_retirement_65",
    "early_retirement",
    "permanent_departure",
    "total_incapacity",
    "terminal_illness",
    "small_balance",
    "death",
)

WITHDRAWAL_CITATIONS: dict[str, str] = {
    "none": "none",
    "normal_retirement_65": "Cap. 485 s. 15(1); Cap. 485A s. 159",
    "early_retirement": "Cap. 485 s. 15(2); Cap. 485A s. 160",
    "permanent_departure": "Cap. 485 s. 15(2); Cap. 485A s. 163",
    "total_incapacity": "Cap. 485 s. 15(2); Cap. 485A s. 164",
    "terminal_illness": "Cap. 485 s. 15(2); Cap. 485A s. 164A",
    "small_balance": "Cap. 485 s. 15(2); Cap. 485A s. 165",
    "death": "Cap. 485 s. 15(4); Cap. 485A s. 161",
}

_ALLOWED_KEYS = frozenset(
    {
        "contribution_period_end_date",
        "is_first_contribution",
        "employment_start_date",
        "payment_date",
        "severe_weather_days",
        "arrears_cents",
        "deducted_employee_share",
        "pay_record_issued_within_7_wd",
        "prior_pay_record_breaches",
        "payment_notice_date",
        "withdrawal_ground",
        "member_age_years",
        "ceased_all_employment_declared",
        "prior_permanent_departure_claimed",
        "departure_statutory_declaration",
        "non_hk_residency_proof",
        "total_incapacity_medical_cert",
        "terminal_illness_medical_cert",
        "terminal_illness_cert_age_months",
        "account_balance_cents",
        "other_schemes_balance_cents",
        "months_since_last_contribution",
        "no_intent_to_work_declared",
        "death_claim_by_personal_rep",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_mpf_default_eval",
        "description": (
            "Cap. 485 MPF default & withdrawal evaluator (ss. 15, 18, 43B; Cap. 485A ss. 122, 139, "
            "159-165, 207, Sch. 4): 10th-day contribution rollover across Sat/Sun/public holidays/"
            "severe weather, flat 5% employee surcharge vs max(HK$5k, 10%) admin penalty, s. 43B "
            "deducted (HK$450k/4y) vs undeducted (HK$350k/3y) tiers, pay-record breaches, and "
            "normal + 6 early-withdrawal gates."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "contribution_period_end_date": {
                    "type": "string",
                    "description": "End date of the evaluated contribution period in YYYY-MM-DD format.",
                },
                "is_first_contribution": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "True for a new employee's first mandatory contribution (due 10th day after "
                        "the calendar month in which day 60 of employment falls)."
                    ),
                },
                "employment_start_date": {
                    "type": "string",
                    "description": "Employee commencement date (YYYY-MM-DD); required when is_first_contribution is true.",
                },
                "payment_date": {
                    "type": "string",
                    "description": "Optional actual/assumed remittance date (YYYY-MM-DD). Omit to evaluate unpaid arrears.",
                },
                "severe_weather_days": {
                    "type": "array",
                    "maxItems": MAX_SEVERE_WEATHER_DAYS,
                    "items": {"type": "string"},
                    "description": (
                        "Optional list of gale warning (T8+), black rainstorm, or eMPF suspension dates "
                        "(YYYY-MM-DD) triggering Cap. 485A s. 122 rollover."
                    ),
                },
                "arrears_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Mandatory MPF contributions in arrears in exact HK cents.",
                },
                "deducted_employee_share": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if employer deducted the employee's 5% share from wages without remitting it.",
                },
                "pay_record_issued_within_7_wd": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether monthly pay-record was issued within 7 working days (Cap. 485A s. 139).",
                },
                "prior_pay_record_breaches": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_PRIOR_PAY_RECORD_BREACHES,
                    "default": 0,
                    "description": "Number of prior s. 139 pay-record failures (0 = 1st, 1 = 2nd, >=2 = subsequent).",
                },
                "payment_notice_date": {
                    "type": "string",
                    "description": "Optional MPFA Payment Notice issue date (YYYY-MM-DD) for 14-day objection deadline.",
                },
                "withdrawal_ground": {
                    "type": "string",
                    "enum": list(WITHDRAWAL_GROUNDS),
                    "default": "none",
                    "description": "Statutory withdrawal ground to assess under Cap. 485 s. 15 / Cap. 485A ss. 159-165.",
                },
                "member_age_years": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AGE_YEARS,
                    "default": 40,
                    "description": "Scheme member's age in completed years.",
                },
                "ceased_all_employment_declared": {
                    "type": "boolean",
                    "default": False,
                    "description": "Statutory declaration of permanent cessation of all employment/self-employment.",
                },
                "prior_permanent_departure_claimed": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if member previously withdrew MPF on permanent departure (once-in-lifetime bar).",
                },
                "departure_statutory_declaration": {
                    "type": "boolean",
                    "default": False,
                    "description": "Statutory declaration of permanent departure from Hong Kong.",
                },
                "non_hk_residency_proof": {
                    "type": "boolean",
                    "default": False,
                    "description": "Documentary proof of permission to reside outside Hong Kong.",
                },
                "total_incapacity_medical_cert": {
                    "type": "boolean",
                    "default": False,
                    "description": "Medical certificate confirming permanent unfitness for prior kind of work.",
                },
                "terminal_illness_medical_cert": {
                    "type": "boolean",
                    "default": False,
                    "description": "Medical certificate confirming life expectancy of 12 months or less.",
                },
                "terminal_illness_cert_age_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CERT_AGE_MONTHS,
                    "default": 0,
                    "description": "Months elapsed since terminal illness medical certificate issue (must be <= 12).",
                },
                "account_balance_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Accrued benefit balance in the target MPF scheme in exact HK cents.",
                },
                "other_schemes_balance_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Combined accrued benefit balance held across all other MPF schemes in exact HK cents.",
                },
                "months_since_last_contribution": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONTHS,
                    "default": 0,
                    "description": "Completed months elapsed since the last mandatory contribution day.",
                },
                "no_intent_to_work_declared": {
                    "type": "boolean",
                    "default": False,
                    "description": "Statutory declaration of no intention to become employed or self-employed.",
                },
                "death_claim_by_personal_rep": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if claim on death is lodged by personal representative / Official Administrator.",
                },
            },
            "required": ["contribution_period_end_date"],
        },
    }
]


def _check_supported_year(d: dt.date, field: str) -> None:
    if not (MIN_SUPPORTED_YEAR <= d.year <= MAX_SUPPORTED_YEAR):
        raise ValueError(f"{field} year must be between {MIN_SUPPORTED_YEAR} and {MAX_SUPPORTED_YEAR}.")


def _tenth_of_next_month(d: dt.date, contribution_day_of_month: int) -> dt.date:
    if d.month == 12:
        return dt.date(d.year + 1, 1, contribution_day_of_month)
    return dt.date(d.year, d.month + 1, contribution_day_of_month)


def _rollover_contribution_day(
    raw_due: dt.date,
    holidays: frozenset[dt.date],
    severe_weather: frozenset[dt.date],
) -> tuple[dt.date, list[str]]:
    skipped: list[str] = []
    cur = raw_due
    for _ in range(367):
        is_weekend = cur.weekday() in (5, 6)  # Saturday=5, Sunday=6
        if is_weekend or cur in holidays or cur in severe_weather:
            skipped.append(cur.isoformat())
            cur = cur + dt.timedelta(days=1)
        else:
            return cur, skipped
    raise ValueError("Contribution day rollover exceeded 366 consecutive blocked days.")


def _pct_half_up_bps(cents: int, rate_bps: int) -> int:
    return (cents * rate_bps + 5000) // 10000


def _evaluate_withdrawal(
    *,
    ground: str,
    member_age_years: int,
    ceased_all_employment_declared: bool,
    prior_permanent_departure_claimed: bool,
    departure_statutory_declaration: bool,
    non_hk_residency_proof: bool,
    total_incapacity_medical_cert: bool,
    terminal_illness_medical_cert: bool,
    terminal_illness_cert_age_months: int,
    account_balance_cents: int,
    other_schemes_balance_cents: int,
    months_since_last_contribution: int,
    no_intent_to_work_declared: bool,
    death_claim_by_personal_rep: bool,
    normal_retirement_age: int,
    early_retirement_age: int,
    terminal_illness_max_months: int,
    small_balance_max_cents: int,
    small_balance_min_months: int,
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if ground == "none":
        return False, reasons
    if ground == "normal_retirement_65":
        if member_age_years < normal_retirement_age:
            reasons.append("age_below_65")
        return len(reasons) == 0, reasons
    if ground == "early_retirement":
        if member_age_years < early_retirement_age:
            reasons.append("age_below_60")
        if not ceased_all_employment_declared:
            reasons.append("missing_cessation_declaration")
        return len(reasons) == 0, reasons
    if ground == "permanent_departure":
        if prior_permanent_departure_claimed:
            reasons.append("prior_permanent_departure_claimed")
        if not departure_statutory_declaration:
            reasons.append("missing_departure_statutory_declaration")
        if not non_hk_residency_proof:
            reasons.append("missing_non_hk_residency_proof")
        return len(reasons) == 0, reasons
    if ground == "total_incapacity":
        if not total_incapacity_medical_cert:
            reasons.append("missing_total_incapacity_medical_cert")
        return len(reasons) == 0, reasons
    if ground == "terminal_illness":
        if not terminal_illness_medical_cert:
            reasons.append("missing_terminal_illness_medical_cert")
        if terminal_illness_cert_age_months > terminal_illness_max_months:
            reasons.append("terminal_illness_cert_expired")
        return len(reasons) == 0, reasons
    if ground == "small_balance":
        if account_balance_cents > small_balance_max_cents:
            reasons.append("balance_exceeds_5000_hkd")
        if other_schemes_balance_cents > 0:
            reasons.append("other_schemes_balance_nonzero")
        if months_since_last_contribution < small_balance_min_months:
            reasons.append("elapsed_months_below_12")
        if not no_intent_to_work_declared:
            reasons.append("missing_no_intent_to_work_declaration")
        return len(reasons) == 0, reasons
    if ground == "death":
        if not death_claim_by_personal_rep:
            reasons.append("missing_personal_representative_claim")
        return len(reasons) == 0, reasons
    raise ValueError(f"Unsupported withdrawal_ground: {ground!r}")


def _parse_severe_weather_days(raw: Any) -> tuple[dt.date, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ValueError("severe_weather_days must be a list of YYYY-MM-DD strings.")
    if len(raw) > MAX_SEVERE_WEATHER_DAYS:
        raise ValueError(f"severe_weather_days supports at most {MAX_SEVERE_WEATHER_DAYS} items.")
    parsed: list[dt.date] = []
    for idx, item in enumerate(raw):
        d = req_iso_date(item, f"severe_weather_days[{idx}]")
        _check_supported_year(d, f"severe_weather_days[{idx}]")
        parsed.append(d)
    return tuple(sorted(set(parsed)))


def _load_holiday_dates() -> tuple[frozenset[dt.date], frozenset[int]]:
    doc = load_fact_json(HOLIDAY_FACT_FILE)
    holidays = frozenset(dt.date.fromisoformat(row["date"]) for row in doc["holidays"])
    coverage_years = frozenset(int(y) for y in doc["coverage_years"])
    return holidays, coverage_years


def eval_cap485_mpf_default(
    *,
    contribution_period_end_date: str,
    is_first_contribution: bool = False,
    employment_start_date: str | None = None,
    payment_date: str | None = None,
    severe_weather_days: list[str] | tuple[str, ...] | None = None,
    arrears_cents: int = 0,
    deducted_employee_share: bool = False,
    pay_record_issued_within_7_wd: bool = True,
    prior_pay_record_breaches: int = 0,
    payment_notice_date: str | None = None,
    withdrawal_ground: str = "none",
    member_age_years: int = 40,
    ceased_all_employment_declared: bool = False,
    prior_permanent_departure_claimed: bool = False,
    departure_statutory_declaration: bool = False,
    non_hk_residency_proof: bool = False,
    total_incapacity_medical_cert: bool = False,
    terminal_illness_medical_cert: bool = False,
    terminal_illness_cert_age_months: int = 0,
    account_balance_cents: int = 0,
    other_schemes_balance_cents: int = 0,
    months_since_last_contribution: int = 0,
    no_intent_to_work_declared: bool = False,
    death_claim_by_personal_rep: bool = False,
    holidays_override: frozenset[dt.date] | None = None,
) -> dict[str, Any]:
    period_end = req_iso_date(contribution_period_end_date, "contribution_period_end_date")
    _check_supported_year(period_end, "contribution_period_end_date")

    emp_start: dt.date | None = None
    if employment_start_date is not None:
        emp_start = req_iso_date(employment_start_date, "employment_start_date")
        _check_supported_year(emp_start, "employment_start_date")
    if is_first_contribution and emp_start is None:
        raise ValueError("employment_start_date is required when is_first_contribution is true.")

    pay_dt: dt.date | None = None
    if payment_date is not None:
        pay_dt = req_iso_date(payment_date, "payment_date")
        _check_supported_year(pay_dt, "payment_date")

    notice_dt: dt.date | None = None
    if payment_notice_date is not None:
        notice_dt = req_iso_date(payment_notice_date, "payment_notice_date")
        _check_supported_year(notice_dt, "payment_notice_date")

    sw_days = _parse_severe_weather_days(severe_weather_days)
    sw_set = frozenset(sw_days)

    fact = load_fact_json(FACT_FILE)
    due_dom = int(fact["contribution_day_of_month"])
    enrol_anchor = int(fact["new_employee_enrolment_day_anchor"])
    s18_bps = int(fact["s18_surcharge_rate_bps"])
    obj_days = int(fact["payment_notice_objection_days"])
    bill_day_threshold = int(fact["unenacted_second_tier_bill_day_threshold"])
    admin_floor = int(fact["admin_financial_penalty_floor_cents"])
    crim_und_fine = int(fact["criminal_undeducted_max_fine_cents"])
    crim_und_yrs = int(fact["criminal_undeducted_max_imprisonment_years"])
    crim_ded_fine = int(fact["criminal_deducted_max_fine_cents"])
    crim_ded_yrs = int(fact["criminal_deducted_max_imprisonment_years"])
    pr_1st = int(fact["pay_record_penalty_1st_cents"])
    pr_2nd = int(fact["pay_record_penalty_2nd_cents"])
    pr_sub = int(fact["pay_record_penalty_subsequent_cents"])
    norm_age = int(fact["normal_retirement_age"])
    early_age = int(fact["early_retirement_age"])
    term_max_months = int(fact["terminal_illness_max_months"])
    sb_max_cents = int(fact["small_balance_max_cents"])
    sb_min_months = int(fact["small_balance_min_months_elapsed"])

    if is_first_contribution and emp_start is not None:
        day60 = emp_start + dt.timedelta(days=enrol_anchor - 1)
        raw_due = _tenth_of_next_month(day60, due_dom)
    else:
        raw_due = _tenth_of_next_month(period_end, due_dom)

    loaded_holidays, coverage_years = _load_holiday_dates()
    holidays = loaded_holidays if holidays_override is None else holidays_override
    effective_due, skipped_days = _rollover_contribution_day(raw_due, holidays, sw_set)

    days_late = 0
    if pay_dt is not None and pay_dt > effective_due:
        days_late = (pay_dt - effective_due).days

    is_default = arrears_cents > 0 and (pay_dt is None or pay_dt > effective_due)
    s18_surcharge_cents = _pct_half_up_bps(arrears_cents, s18_bps) if is_default else 0
    admin_penalty_cents = max(admin_floor, arrears_cents // 10) if is_default else 0

    if not is_default:
        criminal_tier = "none"
        criminal_max_fine_cents = 0
        criminal_max_imprisonment_years = 0
    elif deducted_employee_share:
        criminal_tier = "deducted_employee_share"
        criminal_max_fine_cents = crim_ded_fine
        criminal_max_imprisonment_years = crim_ded_yrs
    else:
        criminal_tier = "undeducted_failure_to_pay"
        criminal_max_fine_cents = crim_und_fine
        criminal_max_imprisonment_years = crim_und_yrs

    if pay_record_issued_within_7_wd:
        pay_record_penalty_cents = 0
    elif prior_pay_record_breaches == 0:
        pay_record_penalty_cents = pr_1st
    elif prior_pay_record_breaches == 1:
        pay_record_penalty_cents = pr_2nd
    else:
        pay_record_penalty_cents = pr_sub

    objection_deadline_date = (notice_dt + dt.timedelta(days=obj_days)).isoformat() if notice_dt is not None else None
    unenacted_bill_flagged = is_default and days_late >= bill_day_threshold
    proposed_bill_note = (
        "Proposed Nov 2026 MPFS (Amendment) Bill 10% Day-120 second-tier surcharge is unenacted as of Dec 2026 "
        "and is not applied."
        if unenacted_bill_flagged
        else None
    )

    withdrawal_eligible, withdrawal_reasons = _evaluate_withdrawal(
        ground=withdrawal_ground,
        member_age_years=member_age_years,
        ceased_all_employment_declared=ceased_all_employment_declared,
        prior_permanent_departure_claimed=prior_permanent_departure_claimed,
        departure_statutory_declaration=departure_statutory_declaration,
        non_hk_residency_proof=non_hk_residency_proof,
        total_incapacity_medical_cert=total_incapacity_medical_cert,
        terminal_illness_medical_cert=terminal_illness_medical_cert,
        terminal_illness_cert_age_months=terminal_illness_cert_age_months,
        account_balance_cents=account_balance_cents,
        other_schemes_balance_cents=other_schemes_balance_cents,
        months_since_last_contribution=months_since_last_contribution,
        no_intent_to_work_declared=no_intent_to_work_declared,
        death_claim_by_personal_rep=death_claim_by_personal_rep,
        normal_retirement_age=norm_age,
        early_retirement_age=early_age,
        terminal_illness_max_months=term_max_months,
        small_balance_max_cents=sb_max_cents,
        small_balance_min_months=sb_min_months,
    )

    years_checked = tuple(range(raw_due.year, effective_due.year + 1))

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "contribution_period_end_date": period_end.isoformat(),
        "is_first_contribution": is_first_contribution,
        "employment_start_date": emp_start.isoformat() if emp_start is not None else None,
        "payment_date": pay_dt.isoformat() if pay_dt is not None else None,
        "raw_contribution_day": raw_due.isoformat(),
        "effective_contribution_day": effective_due.isoformat(),
        "rolled_over_days": len(skipped_days),
        "skipped_days": skipped_days,
        "days_late": days_late,
        "is_default": is_default,
        "arrears_cents": arrears_cents,
        "deducted_employee_share": deducted_employee_share,
        "s18_surcharge_rate_bps": s18_bps,
        "s18_surcharge_cents": s18_surcharge_cents,
        "admin_financial_penalty_cents": admin_penalty_cents,
        "s18_surcharge_and_admin_penalty_distinct": True,
        "unenacted_two_tier_bill_flagged": unenacted_bill_flagged,
        "proposed_bill_note": proposed_bill_note,
        "criminal_tier": criminal_tier,
        "criminal_max_fine_cents": criminal_max_fine_cents,
        "criminal_max_imprisonment_years": criminal_max_imprisonment_years,
        "pay_record_issued_within_7_wd": pay_record_issued_within_7_wd,
        "prior_pay_record_breaches": prior_pay_record_breaches,
        "pay_record_penalty_cents": pay_record_penalty_cents,
        "total_credited_to_employee_accounts_cents": (arrears_cents + s18_surcharge_cents) if is_default else 0,
        "total_monetary_exposure_employer_cents": (
            (arrears_cents + s18_surcharge_cents + admin_penalty_cents) if is_default else 0
        )
        + pay_record_penalty_cents,
        "payment_notice_objection_days": obj_days,
        "objection_deadline_date": objection_deadline_date,
        "withdrawal_ground": withdrawal_ground,
        "withdrawal_eligible": withdrawal_eligible,
        "withdrawal_disqualification_reasons": withdrawal_reasons,
        "withdrawal_statutory_citation": WITHDRAWAL_CITATIONS[withdrawal_ground],
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [
            fact_pin_for(FACT_FILE),
            fact_pin_for(HOLIDAY_FACT_FILE),
        ],
    }
    mcp_server._apply_holiday_coverage_guard(res, years_checked, coverage_years)
    return res


def handle_hk_mpf_default_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")

    contribution_period_end_date = req_iso_date(
        arguments.get("contribution_period_end_date"), "contribution_period_end_date"
    ).isoformat()
    is_first_contribution = req_bool(arguments, "is_first_contribution", default=False)
    employment_start_date = (
        req_iso_date(arguments.get("employment_start_date"), "employment_start_date").isoformat()
        if "employment_start_date" in arguments
        else None
    )
    payment_date = (
        req_iso_date(arguments.get("payment_date"), "payment_date").isoformat()
        if "payment_date" in arguments
        else None
    )
    severe_weather_days = arguments.get("severe_weather_days")
    arrears_cents = req_int(arguments, "arrears_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    deducted_employee_share = req_bool(arguments, "deducted_employee_share", default=False)
    pay_record_issued_within_7_wd = req_bool(arguments, "pay_record_issued_within_7_wd", default=True)
    prior_pay_record_breaches = req_int(
        arguments, "prior_pay_record_breaches", default=0, min_val=0, max_val=MAX_PRIOR_PAY_RECORD_BREACHES
    )
    payment_notice_date = (
        req_iso_date(arguments.get("payment_notice_date"), "payment_notice_date").isoformat()
        if "payment_notice_date" in arguments
        else None
    )
    withdrawal_ground = req_enum(arguments, "withdrawal_ground", WITHDRAWAL_GROUNDS, default="none")
    member_age_years = req_int(arguments, "member_age_years", default=40, min_val=0, max_val=MAX_AGE_YEARS)
    ceased_all_employment_declared = req_bool(arguments, "ceased_all_employment_declared", default=False)
    prior_permanent_departure_claimed = req_bool(arguments, "prior_permanent_departure_claimed", default=False)
    departure_statutory_declaration = req_bool(arguments, "departure_statutory_declaration", default=False)
    non_hk_residency_proof = req_bool(arguments, "non_hk_residency_proof", default=False)
    total_incapacity_medical_cert = req_bool(arguments, "total_incapacity_medical_cert", default=False)
    terminal_illness_medical_cert = req_bool(arguments, "terminal_illness_medical_cert", default=False)
    terminal_illness_cert_age_months = req_int(
        arguments, "terminal_illness_cert_age_months", default=0, min_val=0, max_val=MAX_CERT_AGE_MONTHS
    )
    account_balance_cents = req_int(
        arguments, "account_balance_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    other_schemes_balance_cents = req_int(
        arguments, "other_schemes_balance_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    months_since_last_contribution = req_int(
        arguments, "months_since_last_contribution", default=0, min_val=0, max_val=MAX_MONTHS
    )
    no_intent_to_work_declared = req_bool(arguments, "no_intent_to_work_declared", default=False)
    death_claim_by_personal_rep = req_bool(arguments, "death_claim_by_personal_rep", default=False)

    return eval_cap485_mpf_default(
        contribution_period_end_date=contribution_period_end_date,
        is_first_contribution=is_first_contribution,
        employment_start_date=employment_start_date,
        payment_date=payment_date,
        severe_weather_days=severe_weather_days,
        arrears_cents=arrears_cents,
        deducted_employee_share=deducted_employee_share,
        pay_record_issued_within_7_wd=pay_record_issued_within_7_wd,
        prior_pay_record_breaches=prior_pay_record_breaches,
        payment_notice_date=payment_notice_date,
        withdrawal_ground=withdrawal_ground,
        member_age_years=member_age_years,
        ceased_all_employment_declared=ceased_all_employment_declared,
        prior_permanent_departure_claimed=prior_permanent_departure_claimed,
        departure_statutory_declaration=departure_statutory_declaration,
        non_hk_residency_proof=non_hk_residency_proof,
        total_incapacity_medical_cert=total_incapacity_medical_cert,
        terminal_illness_medical_cert=terminal_illness_medical_cert,
        terminal_illness_cert_age_months=terminal_illness_cert_age_months,
        account_balance_cents=account_balance_cents,
        other_schemes_balance_cents=other_schemes_balance_cents,
        months_since_last_contribution=months_since_last_contribution,
        no_intent_to_work_declared=no_intent_to_work_declared,
        death_claim_by_personal_rep=death_claim_by_personal_rep,
    )


HANDLERS = {
    "hk_mpf_default_eval": handle_hk_mpf_default_eval,
}
