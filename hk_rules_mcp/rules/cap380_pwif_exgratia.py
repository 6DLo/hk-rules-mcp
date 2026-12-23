"""Cap. 380 Protection of Wages on Insolvency Fund (PWIF) 4-Head Ex-Gratia Evaluator plugin."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap380_pwif_exgratia.json"
RULE_ID = "labour.cap380.pwif_exgratia_caps"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap380.PwifExGratia.pwif_gross_owed_and_residual_liquidation_conservation",
    "HKRules.Rules.Cap380.PwifExGratia.pwif_2025_03_21_severance_200k_plus_50pct_bounded_at_295k",
    "HKRules.Rules.Cap380.PwifExGratia.lsp_strictly_excluded_from_pwif_exgratia",
    "HKRules.Rules.Cap380.PwifExGratia.wilon_triple_min_one_month_wage_and_schedule_cap",
    "HKRules.Rules.Cap380.PwifExGratia.s16_2_f_six_month_clamped_time_bar_split_heads",
)
STATUTORY_CUTOFFS = {
    "cap380_pwif_severance_200k_cap": "2025-03-21",
    "cap380_pwif_four_head_2022_caps": "2022-06-17",
}

TERMINATION_ENTITLEMENT_TYPES = (
    "severance_payment",
    "long_service_payment",
    "none",
)
CUTOFF_2025_03_21 = dt.date(2025, 3, 21)
CUTOFF_2022_06_17 = dt.date(2022, 6, 17)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_pwif_insolvency_eval",
        "description": (
            "Deterministic Hong Kong Cap. 380 Protection of Wages on Insolvency Ordinance (ss. 15, 16, 18) "
            "4-head ex-gratia payout evaluator. Routes termination_date across the 2025-03-21 schedule "
            "(HK$200,000 + 50% excess severance payment cap up to HK$295,000 on the Cap. 57 HK$390,000 SP "
            "ceiling, HK$80,000 4-month wage arrears, min(1-month wages, HK$45,000) WILON, HK$26,000 combined "
            "untaken annual leave + statutory holiday pay), 2022-06-17..2025-03-20 (HK$100,000 + 50% SP), "
            "and pre-2022-06-17 schedules; excludes Long Service Payment and >4-month wage arrears from PWIF; "
            "and enforces the s.16(2)(f) leap-aware 6-calendar-month application time bar."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "last_day_of_service": {
                    "type": "string",
                    "description": "Employee's last day of service in YYYY-MM-DD format.",
                },
                "termination_date": {
                    "type": "string",
                    "description": (
                        "Employment termination or redundancy liability date in YYYY-MM-DD format "
                        "(optional; defaults to last_day_of_service and routes Cap. 380 schedules)."
                    ),
                },
                "application_date": {
                    "type": "string",
                    "description": (
                        "PWIF ex-gratia application date in YYYY-MM-DD format "
                        "(must be >= last_day_of_service and >= termination_date; tests s.16(2)(f) 6-month bar)."
                    ),
                },
                "one_month_wages_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Employee's 1-month wage rate in exact HK cents (>= 0; caps WILON at 1 month).",
                },
                "arrears_within_4m_prior_last_day_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Unpaid wages for services within 4 months prior to last_day_of_service in HK cents.",
                },
                "arrears_older_than_4m_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Unpaid wages older than 4 months prior to last_day_of_service in HK cents (0 PWIF).",
                },
                "wilon_owed_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Wages in lieu of notice (WILON) owed in HK cents (>= 0).",
                },
                "termination_entitlement_type": {
                    "type": "string",
                    "enum": list(TERMINATION_ENTITLEMENT_TYPES),
                    "description": "Statutory termination payment category (severance_payment covered; LSP excluded).",
                },
                "termination_entitlement_owed_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Net statutory SP or LSP entitlement owed in HK cents (>= 0; 0 when type is 'none').",
                },
                "eligible_untaken_annual_leave_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Eligible untaken statutory annual leave pay in HK cents (>= 0).",
                },
                "untaken_statutory_holidays_within_4m_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Untaken statutory holiday pay within 4 months prior to last_day_of_service in HK cents.",
                },
            },
            "required": ["last_day_of_service", "application_date", "one_month_wages_cents"],
        },
    }
]


def _is_leap_year(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def _days_in_month(year: int, month: int) -> int:
    if month in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if month in (4, 6, 9, 11):
        return 30
    return 29 if _is_leap_year(year) else 28


def add_6_calendar_months(d: dt.date) -> dt.date:
    """Return exact calendar date 6 months after `d`, clamping month-end days (e.g. Aug 31 -> Feb 28 or Feb 29)."""
    target_month_0 = (d.month - 1) + 6
    year = d.year + (target_month_0 // 12)
    month = (target_month_0 % 12) + 1
    day = min(d.day, _days_in_month(year, month))
    return dt.date(year, month, day)


def _check_non_neg_int(val: Any, field: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"{field} must be an integer (no booleans or floats).")
    if val < 0:
        raise ValueError(f"{field} must be >= 0.")
    return val


def _schedule_regime_for(term_date: dt.date) -> str:
    if term_date >= CUTOFF_2025_03_21:
        return "2025-03-21_current"
    if term_date >= CUTOFF_2022_06_17:
        return "2022-06-17_to_2025-03-20"
    return "pre_2022-06-17"


def eval_pwif_insolvency(
    *,
    last_day_of_service: str,
    application_date: str,
    one_month_wages_cents: int,
    termination_date: str | None = None,
    arrears_within_4m_prior_last_day_cents: int = 0,
    arrears_older_than_4m_cents: int = 0,
    wilon_owed_cents: int = 0,
    termination_entitlement_type: str = "none",
    termination_entitlement_owed_cents: int = 0,
    eligible_untaken_annual_leave_cents: int = 0,
    untaken_statutory_holidays_within_4m_cents: int = 0,
) -> dict[str, Any]:
    """Evaluate Cap. 380 PWIF 4-head ex-gratia payout and residual liquidation proof-of-debt claim."""
    last_day_date = req_iso_date(last_day_of_service, "last_day_of_service")
    term_date = (
        last_day_date
        if termination_date is None
        else req_iso_date(termination_date, "termination_date")
    )
    app_date = req_iso_date(application_date, "application_date")

    if term_date < last_day_date:
        raise ValueError("termination_date must be on or after last_day_of_service.")
    if app_date < last_day_date:
        raise ValueError("application_date must be on or after last_day_of_service.")
    if app_date < term_date:
        raise ValueError("application_date must be on or after termination_date.")

    _check_non_neg_int(one_month_wages_cents, "one_month_wages_cents")
    _check_non_neg_int(arrears_within_4m_prior_last_day_cents, "arrears_within_4m_prior_last_day_cents")
    _check_non_neg_int(arrears_older_than_4m_cents, "arrears_older_than_4m_cents")
    _check_non_neg_int(wilon_owed_cents, "wilon_owed_cents")
    _check_non_neg_int(termination_entitlement_owed_cents, "termination_entitlement_owed_cents")
    _check_non_neg_int(eligible_untaken_annual_leave_cents, "eligible_untaken_annual_leave_cents")
    _check_non_neg_int(untaken_statutory_holidays_within_4m_cents, "untaken_statutory_holidays_within_4m_cents")

    if not isinstance(termination_entitlement_type, str) or termination_entitlement_type not in TERMINATION_ENTITLEMENT_TYPES:
        raise ValueError(f"Unsupported termination_entitlement_type: {termination_entitlement_type!r}")
    if termination_entitlement_type == "none" and termination_entitlement_owed_cents > 0:
        raise ValueError("termination_entitlement_owed_cents must be 0 when termination_entitlement_type is 'none'.")

    fact_data = load_fact_json(FACT_FILE)
    schedule_regime = _schedule_regime_for(term_date)
    sched = fact_data["schedules"][schedule_regime]

    arrears_cap_cents = int(sched["arrears_cap_cents"])
    wilon_cap_cents = int(sched["wilon_cap_cents"])
    severance_base_cap_cents = int(sched["severance_base_cap_cents"])
    leave_holiday_cap_cents = int(sched["leave_holiday_cap_cents"])
    cap57_sp_ceiling_cents = int(fact_data["cap57_severance_statutory_ceiling_cents"])
    excess_num = int(fact_data["severance_excess_rate_numerator"])
    excess_den = int(fact_data["severance_excess_rate_denominator"])

    last_day_deadline_6m_date = add_6_calendar_months(last_day_date)
    termination_deadline_6m_date = add_6_calendar_months(term_date)
    arrears_and_stat_holidays_time_barred = app_date > last_day_deadline_6m_date
    termination_heads_time_barred = app_date > termination_deadline_6m_date
    s16_2_f_time_barred = arrears_and_stat_holidays_time_barred and termination_heads_time_barred

    lsp_excluded_from_pwif = termination_entitlement_type == "long_service_payment"

    total_gross_owed_cents = (
        arrears_within_4m_prior_last_day_cents
        + arrears_older_than_4m_cents
        + wilon_owed_cents
        + termination_entitlement_owed_cents
        + eligible_untaken_annual_leave_cents
        + untaken_statutory_holidays_within_4m_cents
    )

    if arrears_and_stat_holidays_time_barred:
        pwif_arrears_of_wages_cents = 0
        effective_stat_holidays_cents = 0
    else:
        pwif_arrears_of_wages_cents = min(arrears_within_4m_prior_last_day_cents, arrears_cap_cents)
        effective_stat_holidays_cents = untaken_statutory_holidays_within_4m_cents

    if termination_heads_time_barred:
        pwif_wilon_cents = 0
        pwif_severance_payment_cents = 0
        effective_annual_leave_cents = 0
    else:
        pwif_wilon_cents = min(wilon_owed_cents, one_month_wages_cents, wilon_cap_cents)
        if termination_entitlement_type == "severance_payment":
            bounded_sp = min(termination_entitlement_owed_cents, cap57_sp_ceiling_cents)
            if bounded_sp <= severance_base_cap_cents:
                pwif_severance_payment_cents = bounded_sp
            else:
                pwif_severance_payment_cents = (
                    severance_base_cap_cents
                    + ((bounded_sp - severance_base_cap_cents) * excess_num) // excess_den
                )
        else:
            pwif_severance_payment_cents = 0
        effective_annual_leave_cents = eligible_untaken_annual_leave_cents

    pwif_leave_and_holiday_cents = min(
        effective_annual_leave_cents + effective_stat_holidays_cents,
        leave_holiday_cap_cents,
    )

    total_pwif_exgratia_cents = (
        pwif_arrears_of_wages_cents
        + pwif_wilon_cents
        + pwif_severance_payment_cents
        + pwif_leave_and_holiday_cents
    )
    residual_liquidation_claim_cents = total_gross_owed_cents - total_pwif_exgratia_cents

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "schedule_regime": schedule_regime,
        "last_day_deadline_6m_date": last_day_deadline_6m_date.isoformat(),
        "termination_deadline_6m_date": termination_deadline_6m_date.isoformat(),
        "application_deadline_6m_date": termination_deadline_6m_date.isoformat(),
        "arrears_and_stat_holidays_time_barred": arrears_and_stat_holidays_time_barred,
        "termination_heads_time_barred": termination_heads_time_barred,
        "s16_2_f_time_barred": s16_2_f_time_barred,
        "lsp_excluded_from_pwif": lsp_excluded_from_pwif,
        "severance_base_cap_cents": severance_base_cap_cents,
        "pwif_arrears_of_wages_cents": pwif_arrears_of_wages_cents,
        "pwif_wilon_cents": pwif_wilon_cents,
        "pwif_severance_payment_cents": pwif_severance_payment_cents,
        "pwif_leave_and_holiday_cents": pwif_leave_and_holiday_cents,
        "total_pwif_exgratia_cents": total_pwif_exgratia_cents,
        "total_gross_owed_cents": total_gross_owed_cents,
        "residual_liquidation_claim_cents": residual_liquidation_claim_cents,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_pwif_insolvency_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    last_day = req_iso_date(arguments.get("last_day_of_service"), "last_day_of_service").isoformat()
    raw_term = arguments.get("termination_date")
    term_iso = None if raw_term is None else req_iso_date(raw_term, "termination_date").isoformat()
    app_iso = req_iso_date(arguments.get("application_date"), "application_date").isoformat()

    one_month_wages_cents = req_int(arguments, "one_month_wages_cents", min_val=0)
    arrears_within_4m_prior_last_day_cents = req_int(
        arguments, "arrears_within_4m_prior_last_day_cents", default=0, min_val=0
    )
    arrears_older_than_4m_cents = req_int(arguments, "arrears_older_than_4m_cents", default=0, min_val=0)
    wilon_owed_cents = req_int(arguments, "wilon_owed_cents", default=0, min_val=0)
    termination_entitlement_type = req_enum(
        arguments,
        "termination_entitlement_type",
        TERMINATION_ENTITLEMENT_TYPES,
        default="none",
    )
    termination_entitlement_owed_cents = req_int(
        arguments, "termination_entitlement_owed_cents", default=0, min_val=0
    )
    eligible_untaken_annual_leave_cents = req_int(
        arguments, "eligible_untaken_annual_leave_cents", default=0, min_val=0
    )
    untaken_statutory_holidays_within_4m_cents = req_int(
        arguments, "untaken_statutory_holidays_within_4m_cents", default=0, min_val=0
    )

    return eval_pwif_insolvency(
        last_day_of_service=last_day,
        termination_date=term_iso,
        application_date=app_iso,
        one_month_wages_cents=one_month_wages_cents,
        arrears_within_4m_prior_last_day_cents=arrears_within_4m_prior_last_day_cents,
        arrears_older_than_4m_cents=arrears_older_than_4m_cents,
        wilon_owed_cents=wilon_owed_cents,
        termination_entitlement_type=termination_entitlement_type,
        termination_entitlement_owed_cents=termination_entitlement_owed_cents,
        eligible_untaken_annual_leave_cents=eligible_untaken_annual_leave_cents,
        untaken_statutory_holidays_within_4m_cents=untaken_statutory_holidays_within_4m_cents,
    )


HANDLERS = {"hk_pwif_insolvency_eval": handle_hk_pwif_insolvency_eval}
