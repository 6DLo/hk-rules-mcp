"""Cap. 6 Bankruptcy & Cap. 32 Winding-Up gates, clawback lookbacks & s. 265 vs Cap. 380 PWIF subrogation."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "accounting"
TOOL = "hk_insolvency_gates_eval"
FACT_FILE = "facts/cap6_cap32_insolvency.json"
VERIFICATION_TIER = "tier3_lean4_proved"

STATUTORY_CUTOFFS = {
    "cap6_s30ab_non_commencement_order": "2016-11-01",
}

MAX_CENTS = 10**15
MAX_DAYS = 36500
MAX_MONTHS = 1200
MIN_YEAR = 1990
MAX_YEAR = 2100

MODES = ("petition_demand", "discharge", "clawback", "s265_pwif_subrogation")
PETITION_TYPES = ("creditor_bankruptcy", "debtor_bankruptcy", "corporate_winding_up")
CLAWBACK_REGIMES = ("corporate_cap32", "personal_cap6")
CLAWBACK_TX_TYPES = ("unfair_preference", "transaction_at_undervalue")

CUTOFF_S30AB = dt.date(2016, 11, 1)
CUTOFF_PWIF_2022 = dt.date(2022, 6, 17)
CUTOFF_PWIF_2025 = dt.date(2025, 3, 21)

RULE_ID_PETITION = "insolvency.cap6_cap32.petition_demand"
RULE_ID_DISCHARGE = "insolvency.cap6.discharge_s30a_s30ab"
RULE_ID_CLAWBACK = "insolvency.cap6_cap32.clawback_windows"
RULE_ID_SUBROGATION = "insolvency.cap32_cap380.s265_pwif_subrogation"

PETITION_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap6Cap32.Insolvency.cap32_stat_demand_deemed_insolvent_iff",
    "HKRules.Rules.Cap6Cap32.Insolvency.cap6_debtor_petition_no_floor_and_satisfied",
    "HKRules.Rules.Cap6Cap32.Insolvency.petition_upfront_cash_and_summary_gate",
)
DISCHARGE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap6Cap32.Insolvency.cap6_discharge_ceiling_8y",
    "HKRules.Rules.Cap6Cap32.Insolvency.cap6_s30ab_clock_suspended_iff",
    "HKRules.Rules.Cap6Cap32.Insolvency.add_years_clamped_preserves_valid",
)
CLAWBACK_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap6Cap32.Insolvency.insolvency_clawback_inclusion",
    "HKRules.Rules.Cap6Cap32.Insolvency.clawback_actionable_iff_window_and_insolvent",
    "HKRules.Rules.Cap6Cap32.Insolvency.associate_preference_presumption_iff",
)
SUBROGATION_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap6Cap32.Insolvency.cap32_s265_pwif_subrogation_conservation",
    "HKRules.Rules.Cap6Cap32.Insolvency.pwif_subrogation_schedule_regime_dominance",
    "HKRules.Rules.Cap6Cap32.Insolvency.pwif_subrogation_s265_cap_strictly_below_pwif",
)

_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}

_PETITION_FIELDS: dict[str, Any] = {
    "petition_type": {
        "type": "string",
        "enum": list(PETITION_TYPES),
        "description": "creditor_bankruptcy (Cap. 6 s. 6), debtor_bankruptcy (Cap. 6 s. 10), or corporate_winding_up (Cap. 32 s. 178(1)(a)).",
    },
    "debt_cents": {
        **_CENTS,
        "description": "Total debt in exact HK cents.",
    },
    "debt_liquidated_and_unsecured": {
        "type": "boolean",
        "description": "True if the debt is a liquidated sum payable immediately and unsecured.",
    },
    "bona_fide_disputed": {
        "type": "boolean",
        "description": "True if the debt is bona fide disputed on substantial grounds.",
    },
    "days_since_service": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_DAYS,
        "description": "Calendar days elapsed after valid service of the statutory demand.",
    },
    "left_at_registered_office": {
        "type": "boolean",
        "description": "Required for corporate_winding_up only. True if Form 1A was left by hand at the registered office.",
    },
    "estimated_assets_cents": {
        **_CENTS,
        "description": "Estimated realizable estate or company assets in HK cents (tests HK$200,000 summary procedure).",
    },
}

_DISCHARGE_FIELDS: dict[str, Any] = {
    "bankruptcy_order_date": {
        "type": "string",
        "format": "date",
        "description": "Bankruptcy order date in YYYY-MM-DD (1990-01-01 to 2100-12-31).",
    },
    "is_repeat_bankrupt": {
        "type": "boolean",
        "description": "True if previously adjudged bankrupt (5y base, max 3y extension); false for first-time (4y base, max 4y extension).",
    },
    "extension_years": {
        "type": "integer",
        "minimum": 0,
        "maximum": 4,
        "description": "Court-ordered extension years under s. 30A(3) (0..4 first-time, 0..3 repeat; total <= 8y).",
    },
    "non_commencement_order": {
        "type": "boolean",
        "description": "True if a s. 30AB non-commencement order applies (bankruptcy_order_date >= 2016-11-01 only).",
    },
    "compliance_date": {
        "type": "string",
        "format": "date",
        "description": "Optional YYYY-MM-DD compliance date ending a s. 30AB non-commencement order (>= bankruptcy_order_date).",
    },
}

_CLAWBACK_FIELDS: dict[str, Any] = {
    "regime": {
        "type": "string",
        "enum": list(CLAWBACK_REGIMES),
        "description": "corporate_cap32 (ss. 265D, 266, 266B) or personal_cap6 (ss. 49, 50, 51).",
    },
    "transaction_type": {
        "type": "string",
        "enum": list(CLAWBACK_TX_TYPES),
        "description": "unfair_preference (6m unrelated / 24m associate) or transaction_at_undervalue (60m).",
    },
    "is_associate_or_connected": {
        "type": "boolean",
        "description": "True if counterparty is a connected person / associate.",
    },
    "months_before_commencement": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_MONTHS,
        "description": "Whole months elapsed before petition / winding-up commencement.",
    },
    "insolvent_at_or_by_transaction": {
        "type": "boolean",
        "description": "True if debtor/company was insolvent at the time or became insolvent because of the transaction.",
    },
}

_SUBROGATION_FIELDS: dict[str, Any] = {
    "termination_date": {
        "type": "string",
        "format": "date",
        "description": "Employment termination or liability date (YYYY-MM-DD) routing Cap. 380 PWIF schedule cutoffs.",
    },
    "one_month_wages_cents": {
        **_CENTS,
        "description": "Employee's 1-month wage rate in HK cents (caps Cap. 380 WILON payout).",
    },
    "arrears_wages_within_4m_cents": {
        **_CENTS,
        "description": "Unpaid wages within 4 months prior to last day of service in HK cents.",
    },
    "wilon_owed_cents": {
        **_CENTS,
        "description": "Wages in lieu of notice owed in HK cents.",
    },
    "severance_owed_cents": {
        **_CENTS,
        "description": "Statutory severance payment owed in HK cents.",
    },
}

_MODE_FIELDS = {
    "petition_demand": _PETITION_FIELDS,
    "discharge": _DISCHARGE_FIELDS,
    "clawback": _CLAWBACK_FIELDS,
    "s265_pwif_subrogation": _SUBROGATION_FIELDS,
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Deterministic Hong Kong Cap. 6 Bankruptcy & Cap. 32 Winding-Up evaluator across four modes: "
            "petition_demand (HK$10k creditor/Form 1A 21-day gate vs Cap. 6 s. 10 no-floor debtor petition, "
            "HK$200k summary procedure, ORO deposits HK$11,250/HK$8,000 + HK$1,045 court fee), "
            "discharge (4y+4y / 5y+3y max 8y Cap. 6 s. 30A and post-2016-11-01 s. 30AB non-commencement order), "
            "clawback (6m unrelated / 24m associate unfair preference, 60m undervalue lookbacks), and "
            "s265_pwif_subrogation (Cap. 32 s. 265 legacy HK$8k/HK$2k/HK$8k preferential caps vs Cap. 380 PWIF "
            "schedules routed across 2022-06-17 and 2025-03-21 cutoffs)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode.",
                },
                **_PETITION_FIELDS,
                **_DISCHARGE_FIELDS,
                **_CLAWBACK_FIELDS,
                **_SUBROGATION_FIELDS,
            },
            "required": ["mode"],
            "additionalProperties": False,
        },
    }
]


def _check_date_bounds(d: dt.date, field: str) -> dt.date:
    if d.year < MIN_YEAR or d.year > MAX_YEAR:
        raise ValueError(f"{field} year must be between {MIN_YEAR} and {MAX_YEAR}.")
    return d


def _is_leap_year(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def _days_in_month(year: int, month: int) -> int:
    if month in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if month in (4, 6, 9, 11):
        return 30
    return 29 if _is_leap_year(year) else 28


def _add_years_clamped(d: dt.date, years: int) -> dt.date:
    target_year = d.year + years
    target_day = min(d.day, _days_in_month(target_year, d.month))
    return dt.date(target_year, d.month, target_day)


def _reject_extra_keys(arguments: dict[str, Any], allowed: set[str], mode: str) -> None:
    extra = sorted(set(arguments.keys()) - allowed)
    if extra:
        raise ValueError(f"Unsupported field(s) for mode {mode!r}: {', '.join(extra)}.")


def _req_strict_bool(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required boolean field: {key}.")
    val = arguments[key]
    if not isinstance(val, bool):
        raise ValueError(f"{key} must be a boolean.")
    return val


def _pwif_schedule_regime(term_date: dt.date) -> str:
    if term_date >= CUTOFF_PWIF_2025:
        return "2025-03-21_current"
    if term_date >= CUTOFF_PWIF_2022:
        return "2022-06-17_to_2025-03-20"
    return "pre_2022-06-17"


def _eval_pwif_severance(sp_owed_cents: int, base_cap: int, ceiling: int, num: int, den: int) -> int:
    bounded = min(sp_owed_cents, ceiling)
    if bounded <= base_cap:
        return bounded
    return base_cap + ((bounded - base_cap) * num) // den


def _eval_petition_demand(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    petition_type = req_enum(arguments, "petition_type", PETITION_TYPES)
    allowed = {"mode", "petition_type", "debt_cents", "debt_liquidated_and_unsecured", "bona_fide_disputed", "days_since_service", "estimated_assets_cents"}
    if petition_type == "corporate_winding_up":
        allowed.add("left_at_registered_office")
    _reject_extra_keys(arguments, allowed, "petition_demand")

    debt_cents = req_int(arguments, "debt_cents", min_val=0, max_val=MAX_CENTS)
    liquidated = _req_strict_bool(arguments, "debt_liquidated_and_unsecured")
    disputed = _req_strict_bool(arguments, "bona_fide_disputed")
    days_since = req_int(arguments, "days_since_service", min_val=0, max_val=MAX_DAYS)
    assets_cents = req_int(arguments, "estimated_assets_cents", min_val=0, max_val=MAX_CENTS)
    left_at_ro = _req_strict_bool(arguments, "left_at_registered_office") if petition_type == "corporate_winding_up" else False

    p = facts["petition_and_demand"]
    min_creditor = int(p["minimum_debt_creditor_cents"])
    min_debtor = int(p["minimum_debt_debtor_cents"])
    demand_days = int(p["statutory_demand_compliance_days"])
    summary_ceiling = int(p["summary_procedure_asset_ceiling_cents"])
    court_fee = int(p["high_court_filing_fee_cents"])

    if petition_type == "debtor_bankruptcy":
        floor = min_debtor
        days_required = 0
        oro_deposit = int(p["oro_deposit_debtor_bankruptcy_cents"])
        debt_meets_floor = True
        complies_21d = True
        service_valid = True
        deemed_unable = False
        blocking: list[str] = []
        gate_satisfied = True
    elif petition_type == "creditor_bankruptcy":
        floor = min_creditor
        days_required = demand_days
        oro_deposit = int(p["oro_deposit_creditor_bankruptcy_cents"])
        debt_meets_floor = debt_cents >= floor
        complies_21d = days_since >= days_required
        service_valid = True
        blocking = []
        if not debt_meets_floor:
            blocking.append("debt_below_10000_floor")
        if not liquidated:
            blocking.append("debt_not_liquidated_or_secured")
        if disputed:
            blocking.append("bona_fide_dispute")
        if not complies_21d:
            blocking.append("statutory_demand_under_21_days")
        deemed_unable = len(blocking) == 0
        gate_satisfied = deemed_unable
    else:
        floor = min_creditor
        days_required = demand_days
        oro_deposit = int(p["oro_deposit_corporate_winding_up_cents"])
        debt_meets_floor = debt_cents >= floor
        complies_21d = days_since >= days_required
        service_valid = left_at_ro
        blocking = []
        if not debt_meets_floor:
            blocking.append("debt_below_10000_floor")
        if not liquidated:
            blocking.append("debt_not_liquidated_or_secured")
        if disputed:
            blocking.append("bona_fide_dispute")
        if not complies_21d:
            blocking.append("statutory_demand_under_21_days")
        if not service_valid:
            blocking.append("form_1a_not_left_at_registered_office")
        deemed_unable = len(blocking) == 0
        gate_satisfied = deemed_unable

    return {
        "ok": True,
        "mode": "petition_demand",
        "rule_id": RULE_ID_PETITION,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(PETITION_LEAN_THEOREMS),
        "petition_type": petition_type,
        "debt_cents": debt_cents,
        "estimated_assets_cents": assets_cents,
        "minimum_debt_floor_cents": floor,
        "debt_meets_minimum_floor": debt_meets_floor,
        "statutory_demand_days_required": days_required,
        "statutory_demand_complies_21d": complies_21d,
        "service_valid_for_demand": service_valid,
        "deemed_unable_to_pay": deemed_unable,
        "petition_gate_satisfied": gate_satisfied,
        "summary_procedure_ceiling_cents": summary_ceiling,
        "summary_procedure_eligible": assets_cents <= summary_ceiling,
        "oro_deposit_cents": oro_deposit,
        "court_filing_fee_cents": court_fee,
        "total_upfront_cash_cents": oro_deposit + court_fee,
        "blocking_reasons": blocking,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_discharge(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    allowed = {"mode", "bankruptcy_order_date", "is_repeat_bankrupt", "extension_years", "non_commencement_order", "compliance_date"}
    _reject_extra_keys(arguments, allowed, "discharge")

    order_date = _check_date_bounds(
        req_iso_date(arguments.get("bankruptcy_order_date"), "bankruptcy_order_date"),
        "bankruptcy_order_date",
    )
    is_repeat = _req_strict_bool(arguments, "is_repeat_bankrupt")
    ext_years = req_int(arguments, "extension_years", min_val=0, max_val=4)
    nco = _req_strict_bool(arguments, "non_commencement_order")
    raw_comp = arguments.get("compliance_date")
    comp_date: dt.date | None = None
    if raw_comp is not None:
        comp_date = _check_date_bounds(req_iso_date(raw_comp, "compliance_date"), "compliance_date")
    elif "compliance_date" in arguments:
        raise ValueError("compliance_date cannot be null; omit it when absent.")

    d = facts["discharge_cap6"]
    base_years = int(d["repeat_base_years"]) if is_repeat else int(d["first_time_base_years"])
    max_ext = int(d["repeat_max_extension_years"]) if is_repeat else int(d["first_time_max_extension_years"])
    max_total = int(d["max_total_period_years"])

    if ext_years > max_ext:
        kind = "repeat" if is_repeat else "first-time"
        raise ValueError(f"extension_years must be <= {max_ext} for {kind} bankruptcies.")

    s30ab_applies = order_date >= CUTOFF_S30AB
    if nco and not s30ab_applies:
        raise ValueError("non_commencement_order under s. 30AB applies only to orders on or after 2016-11-01.")
    if comp_date is not None and not nco:
        raise ValueError("compliance_date is only valid when non_commencement_order is true.")
    if comp_date is not None and comp_date < order_date:
        raise ValueError("compliance_date must be on or after bankruptcy_order_date.")

    total_years = base_years + ext_years
    regime = "s30ab_nco_post_2016_11_01" if s30ab_applies else "pre_2016_11_01_legacy"

    if nco and comp_date is None:
        clock_suspended = True
        clock_start_iso: str | None = None
        projected_iso: str | None = None
    else:
        clock_suspended = False
        clock_start = comp_date if nco and comp_date is not None else order_date
        clock_start_iso = clock_start.isoformat()
        projected_iso = _add_years_clamped(clock_start, total_years).isoformat()

    return {
        "ok": True,
        "mode": "discharge",
        "rule_id": RULE_ID_DISCHARGE,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(DISCHARGE_LEAN_THEOREMS),
        "bankruptcy_order_date": order_date.isoformat(),
        "discharge_regime": regime,
        "s30ab_applies": s30ab_applies,
        "is_repeat_bankrupt": is_repeat,
        "base_period_years": base_years,
        "max_extension_years": max_ext,
        "extension_years": ext_years,
        "total_relevant_period_years": total_years,
        "max_total_period_years": max_total,
        "non_commencement_order": nco,
        "clock_suspended": clock_suspended,
        "clock_start_date": clock_start_iso,
        "projected_discharge_date": projected_iso,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_clawback(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "mode",
        "regime",
        "transaction_type",
        "is_associate_or_connected",
        "months_before_commencement",
        "insolvent_at_or_by_transaction",
    }
    _reject_extra_keys(arguments, allowed, "clawback")

    regime = req_enum(arguments, "regime", CLAWBACK_REGIMES)
    tx_type = req_enum(arguments, "transaction_type", CLAWBACK_TX_TYPES)
    is_assoc = _req_strict_bool(arguments, "is_associate_or_connected")
    months = req_int(arguments, "months_before_commencement", min_val=0, max_val=MAX_MONTHS)
    insolvent = _req_strict_bool(arguments, "insolvent_at_or_by_transaction")

    cb = facts["clawback_lookback_months"]
    if tx_type == "transaction_at_undervalue":
        window = int(cb["transaction_at_undervalue"])
        stat_ref = "Cap. 32 ss. 265D & 266B" if regime == "corporate_cap32" else "Cap. 6 ss. 49 & 51"
    elif is_assoc:
        window = int(cb["unfair_preference_associate"])
        stat_ref = "Cap. 32 ss. 266 & 266B" if regime == "corporate_cap32" else "Cap. 6 ss. 50 & 51"
    else:
        window = int(cb["unfair_preference_unrelated"])
        stat_ref = "Cap. 32 ss. 266 & 266B" if regime == "corporate_cap32" else "Cap. 6 ss. 50 & 51"

    within = months <= window
    actionable = within and insolvent
    desire_presumed = tx_type == "unfair_preference" and is_assoc and within

    return {
        "ok": True,
        "mode": "clawback",
        "rule_id": RULE_ID_CLAWBACK,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(CLAWBACK_LEAN_THEOREMS),
        "regime": regime,
        "transaction_type": tx_type,
        "is_associate_or_connected": is_assoc,
        "months_before_commencement": months,
        "lookback_window_months": window,
        "within_lookback_window": within,
        "insolvent_at_or_by_transaction": insolvent,
        "clawback_potentially_actionable": actionable,
        "desire_to_prefer_presumed": desire_presumed,
        "statutory_reference": stat_ref,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _split_head_subrogation(owed: int, pwif_payout: int, s265_cap: int) -> tuple[int, int, int, int]:
    pref_sub = min(pwif_payout, s265_cap)
    ord_sub = pwif_payout - pref_sub
    residual = owed - pwif_payout
    emp_pref = min(residual, s265_cap - pref_sub)
    emp_ord = residual - emp_pref
    return pref_sub, ord_sub, emp_pref, emp_ord


def _eval_subrogation(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "mode",
        "termination_date",
        "one_month_wages_cents",
        "arrears_wages_within_4m_cents",
        "wilon_owed_cents",
        "severance_owed_cents",
    }
    _reject_extra_keys(arguments, allowed, "s265_pwif_subrogation")

    term_date = _check_date_bounds(
        req_iso_date(arguments.get("termination_date"), "termination_date"),
        "termination_date",
    )
    one_month = req_int(arguments, "one_month_wages_cents", min_val=0, max_val=MAX_CENTS)
    wages = req_int(arguments, "arrears_wages_within_4m_cents", min_val=0, max_val=MAX_CENTS)
    wilon = req_int(arguments, "wilon_owed_cents", min_val=0, max_val=MAX_CENTS)
    sp = req_int(arguments, "severance_owed_cents", min_val=0, max_val=MAX_CENTS)

    s265 = facts["s265_preferential_caps_cents"]
    s265_wages_cap = int(s265["wages_4m"])
    s265_wilon_cap = int(s265["wilon"])
    s265_sp_cap = int(s265["severance"])
    s265_total_cap = int(s265["total_three_heads"])

    pwif_meta = facts["pwif_cap380"]
    sp_ceiling = int(pwif_meta["cap57_severance_statutory_ceiling_cents"])
    exc_num = int(pwif_meta["severance_excess_rate_numerator"])
    exc_den = int(pwif_meta["severance_excess_rate_denominator"])
    regime = _pwif_schedule_regime(term_date)
    sched = pwif_meta["schedules"][regime]

    pwif_wages_cap = int(sched["arrears_cap_cents"])
    pwif_wilon_cap = int(sched["wilon_cap_cents"])
    pwif_sp_base_cap = int(sched["severance_base_cap_cents"])

    pwif_wages = min(wages, pwif_wages_cap)
    pwif_wilon = min(wilon, one_month, pwif_wilon_cap)
    pwif_sp = _eval_pwif_severance(sp, pwif_sp_base_cap, sp_ceiling, exc_num, exc_den)

    ps_w, os_w, ep_w, eo_w = _split_head_subrogation(wages, pwif_wages, s265_wages_cap)
    ps_n, os_n, ep_n, eo_n = _split_head_subrogation(wilon, pwif_wilon, s265_wilon_cap)
    ps_s, os_s, ep_s, eo_s = _split_head_subrogation(sp, pwif_sp, s265_sp_cap)

    return {
        "ok": True,
        "mode": "s265_pwif_subrogation",
        "rule_id": RULE_ID_SUBROGATION,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(SUBROGATION_LEAN_THEOREMS),
        "termination_date": term_date.isoformat(),
        "pwif_schedule_regime": regime,
        "pwif_wages_cap_cents": pwif_wages_cap,
        "pwif_wilon_cap_cents": pwif_wilon_cap,
        "pwif_severance_base_cap_cents": pwif_sp_base_cap,
        "s265_wages_cap_cents": s265_wages_cap,
        "s265_wilon_cap_cents": s265_wilon_cap,
        "s265_severance_cap_cents": s265_sp_cap,
        "s265_total_cap_cents": s265_total_cap,
        "pwif_wages_payout_cents": pwif_wages,
        "pwif_wilon_payout_cents": pwif_wilon,
        "pwif_severance_payout_cents": pwif_sp,
        "pwif_payout_cents": pwif_wages + pwif_wilon + pwif_sp,
        "pref_subrogated_wages_cents": ps_w,
        "pref_subrogated_wilon_cents": ps_n,
        "pref_subrogated_severance_cents": ps_s,
        "pref_subrogated_cents": ps_w + ps_n + ps_s,
        "ordinary_subrogated_cents": os_w + os_n + os_s,
        "employee_residual_pref_cents": ep_w + ep_n + ep_s,
        "employee_residual_ordinary_cents": eo_w + eo_n + eo_s,
        "total_owed_cents": wages + wilon + sp,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_insolvency_gates_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be a JSON object.")
    mode = req_enum(arguments, "mode", MODES)
    facts = load_fact_json(FACT_FILE)
    if mode == "petition_demand":
        return _eval_petition_demand(arguments, facts)
    if mode == "discharge":
        return _eval_discharge(arguments, facts)
    if mode == "clawback":
        return _eval_clawback(arguments, facts)
    return _eval_subrogation(arguments, facts)


HANDLERS = {TOOL: handle_hk_insolvency_gates_eval}
