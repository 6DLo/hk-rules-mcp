"""Cap. 571AJ Securities and Futures (Short Position Reporting) Rules (?packs=securities)."""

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

PACK = "securities"
FACT_FILE = "facts/cap571aj_short_position_reporting.json"
RULE_ID = "sfo.cap571aj.short_position_reporting"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.SFC.ShortPositionReporting.net_short_zero_when_long_covers_short",
    "HKRules.Rules.SFC.ShortPositionReporting.net_short_value_nonneg_and_monotone_in_short",
    "HKRules.Rules.SFC.ShortPositionReporting.pct_threshold_iff_exact_cross_mult",
    "HKRules.Rules.SFC.ShortPositionReporting.specified_shares_lower_of_threshold_iff",
    "HKRules.Rules.SFC.ShortPositionReporting.cis_pre_2017_not_covered_and_flat_30m_post_2017",
    "HKRules.Rules.SFC.ShortPositionReporting.daily_contingency_requires_24h_gazette_notice",
    "HKRules.Rules.SFC.ShortPositionReporting.daily_1bd_deadline_strictly_earlier_than_weekly_2bd",
    "HKRules.Rules.SFC.ShortPositionReporting.spr_deadline_exact_business_day_accounting",
    "HKRules.Rules.SFC.ShortPositionReporting.reportable_implies_positive_net_short_value",
)
STATUTORY_CUTOFFS = {
    "cap571aj_commencement": "2012-06-18",
    "cap571aj_all_designated_cis_expansion": "2017-03-15",
}

MAX_SHARE_COUNT = 10**15
MAX_PRICE_CENTS = 10**12
MAX_GAZETTE_HOURS = 8760
INSTRUMENT_TYPES = ("specified_shares", "collective_investment_scheme")

_ALLOWED_KEYS = frozenset(
    {
        "reporting_day",
        "instrument_type",
        "issued_shares",
        "short_shares",
        "long_shares",
        "closing_price_cents",
        "contingency_daily_mode",
        "gazette_notice_hours_before",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap571aj_short_position_eval",
        "description": (
            "Cap. 571AJ Short Position Reporting Rules evaluator: lower-of 0.02% issued shares "
            "or HK$30M threshold for specified shares, flat HK$30M threshold for CIS (from "
            "2017-03-15), 2-BD weekly / 1-BD Gazette contingency deadline with HK public-holiday "
            "rollover, and Cap. 571AH penalty ceilings (HK$100k / 2y indictment; HK$10k / 6m summary)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "reporting_day": {
                    "type": "string",
                    "description": "Reporting day in strict YYYY-MM-DD format (must be >= 2012-06-18).",
                },
                "instrument_type": {
                    "type": "string",
                    "enum": list(INSTRUMENT_TYPES),
                    "default": "specified_shares",
                    "description": "Designated security type: specified_shares or collective_investment_scheme (ETFs/REITs).",
                },
                "issued_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARE_COUNT,
                    "default": 0,
                    "description": "Total issued shares of the listed corporation (required >= 1 for specified_shares).",
                },
                "short_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARE_COUNT,
                    "description": "Gross short position in shares/units (A in Cap. 571AJ r. 3(2)(a)).",
                },
                "long_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARE_COUNT,
                    "default": 0,
                    "description": "Beneficially owned long position in shares/units (B in Cap. 571AJ r. 3(2)(a)).",
                },
                "closing_price_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_PRICE_CENTS,
                    "description": "Closing price per share/unit in integer HK cents (C in Cap. 571AJ r. 3(2)(a)).",
                },
                "contingency_daily_mode": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when a Cap. 571AJ r. 7 daily reporting requirement notice is asserted.",
                },
                "gazette_notice_hours_before": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_GAZETTE_HOURS,
                    "default": 24,
                    "description": "Hours elapsed between Gazette publication and effective time of the r. 7 notice (min 24).",
                },
            },
            "required": [
                "reporting_day",
                "short_shares",
                "closing_price_cents",
            ],
            "additionalProperties": False,
        },
    }
]


def eval_cap571aj_short_position(
    *,
    reporting_day: dt.date,
    short_shares: int,
    closing_price_cents: int,
    instrument_type: str = "specified_shares",
    issued_shares: int = 0,
    long_shares: int = 0,
    contingency_daily_mode: bool = False,
    gazette_notice_hours_before: int = 24,
) -> dict[str, Any]:
    if not isinstance(reporting_day, dt.date) or isinstance(reporting_day, dt.datetime):
        raise ValueError("reporting_day must be a valid date.")
    if instrument_type not in INSTRUMENT_TYPES:
        raise ValueError(f"Unsupported instrument_type: {instrument_type!r}")
    if not isinstance(contingency_daily_mode, bool):
        raise ValueError("contingency_daily_mode must be a boolean.")
    for field_name, val, min_v, max_v in (
        ("issued_shares", issued_shares, 0, MAX_SHARE_COUNT),
        ("short_shares", short_shares, 0, MAX_SHARE_COUNT),
        ("long_shares", long_shares, 0, MAX_SHARE_COUNT),
        ("closing_price_cents", closing_price_cents, 1, MAX_PRICE_CENTS),
        ("gazette_notice_hours_before", gazette_notice_hours_before, 0, MAX_GAZETTE_HOURS),
    ):
        if isinstance(val, bool) or not isinstance(val, int) or val < min_v or val > max_v:
            raise ValueError(f"{field_name} must be an integer in {min_v}..{max_v}.")
    if instrument_type == "specified_shares" and issued_shares < 1:
        raise ValueError("issued_shares must be >= 1 for specified_shares.")

    facts = load_fact_json(FACT_FILE)
    cutoffs = facts["effective_cutoffs"]
    commencement_date = dt.date.fromisoformat(cutoffs["commencement_date"])
    expansion_date = dt.date.fromisoformat(cutoffs["all_designated_cis_expansion_date"])

    if reporting_day < commencement_date:
        raise ValueError(
            f"reporting_day must be >= {commencement_date.isoformat()} (Cap. 571AJ commencement)."
        )

    thresholds = facts["thresholds"]
    pct_bps = int(thresholds["pct_threshold_bps"])
    pct_denom = int(thresholds["pct_denom_bps"])
    value_threshold_cents = int(thresholds["value_threshold_cents"])

    deadlines = facts["deadlines"]
    weekly_bd = int(deadlines["weekly_reporting_business_days"])
    daily_bd = int(deadlines["contingency_daily_business_days"])
    gazette_min_hours = int(deadlines["gazette_notice_min_hours"])

    penalties = facts["penalties"]
    indict_fine_cents = int(penalties["indictment_max_fine_cents"])
    indict_months = int(penalties["indictment_max_imprisonment_months"])
    summary_fine_cents = int(penalties["summary_max_fine_cents"])
    summary_months = int(penalties["summary_max_imprisonment_months"])
    reasonable_excuse_defence = bool(penalties["reasonable_excuse_defence_available"])

    if reporting_day < expansion_date:
        effective_regime = "initial_specified_shares_2012"
        cis_covered_under_regime = False
    else:
        effective_regime = "expanded_designated_securities_2017"
        cis_covered_under_regime = True

    net_short_shares = max(0, short_shares - long_shares)
    net_short_value_cents = net_short_shares * closing_price_cents
    market_cap_cents = issued_shares * closing_price_cents

    if instrument_type == "specified_shares":
        pct_threshold_min_shares = (issued_shares * pct_bps + (pct_denom - 1)) // pct_denom
        pct_threshold_min_cents = (market_cap_cents * pct_bps + (pct_denom - 1)) // pct_denom
        meets_pct_threshold = net_short_shares * pct_denom >= issued_shares * pct_bps
        meets_value_threshold = net_short_value_cents >= value_threshold_cents
        reportable = meets_pct_threshold or meets_value_threshold
        pct_scaled = market_cap_cents * pct_bps
        val_scaled = value_threshold_cents * pct_denom
        if pct_scaled < val_scaled:
            binding_threshold = "pct_0_02_issued_shares"
        elif pct_scaled > val_scaled:
            binding_threshold = "value_30m_hkd"
        else:
            binding_threshold = "tie_pct_and_value_30m"
    else:
        pct_threshold_min_shares = 0
        pct_threshold_min_cents = 0
        meets_pct_threshold = False
        meets_value_threshold = net_short_value_cents >= value_threshold_cents
        if cis_covered_under_regime:
            reportable = meets_value_threshold
            binding_threshold = "value_30m_cis_flat"
        else:
            reportable = False
            binding_threshold = "cis_not_covered_pre_2017"

    gazette_notice_valid = (not contingency_daily_mode) or (
        gazette_notice_hours_before >= gazette_min_hours
    )
    daily_mode_active = contingency_daily_mode and gazette_notice_valid
    business_days_window = daily_bd if daily_mode_active else weekly_bd
    if daily_mode_active:
        reporting_mode = "daily_contingency_r7"
    elif contingency_daily_mode:
        reporting_mode = "weekly_standard_r4_2_invalid_notice"
    else:
        reporting_mode = "weekly_standard_r4_2"

    holidays = mcp_server.load_holidays()
    coverage_years = mcp_server.load_holiday_coverage_years()
    years_checked: list[int] = [reporting_day.year]
    skipped_non_business_days: list[str] = []
    counted_business_days = 0
    d = reporting_day
    while counted_business_days < business_days_window:
        d = d + dt.timedelta(days=1)
        if d.year not in years_checked:
            years_checked.append(d.year)
        d_iso = d.isoformat()
        if d.weekday() < 5 and d_iso not in holidays:
            counted_business_days += 1
        else:
            skipped_non_business_days.append(d_iso)
    filing_deadline_date = d.isoformat()

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "reporting_day": reporting_day.isoformat(),
        "effective_regime": effective_regime,
        "instrument_type": instrument_type,
        "cis_covered_under_regime": cis_covered_under_regime,
        "issued_shares": issued_shares,
        "short_shares": short_shares,
        "long_shares": long_shares,
        "closing_price_cents": closing_price_cents,
        "net_short_shares": net_short_shares,
        "net_short_value_cents": net_short_value_cents,
        "market_cap_cents": market_cap_cents,
        "pct_threshold_min_shares": pct_threshold_min_shares,
        "pct_threshold_min_cents": pct_threshold_min_cents,
        "value_threshold_cents": value_threshold_cents,
        "meets_pct_threshold": meets_pct_threshold,
        "meets_value_threshold": meets_value_threshold,
        "binding_threshold": binding_threshold,
        "reportable": reportable,
        "contingency_daily_mode": contingency_daily_mode,
        "gazette_notice_hours_before": gazette_notice_hours_before,
        "gazette_notice_min_hours": gazette_min_hours,
        "gazette_notice_valid": gazette_notice_valid,
        "daily_mode_active": daily_mode_active,
        "reporting_mode": reporting_mode,
        "business_days_window": business_days_window,
        "filing_deadline_date": filing_deadline_date,
        "skipped_non_business_days": skipped_non_business_days,
        "penalty_indictment_max_fine_cents": indict_fine_cents,
        "penalty_indictment_max_imprisonment_months": indict_months,
        "penalty_summary_max_fine_cents": summary_fine_cents,
        "penalty_summary_max_imprisonment_months": summary_months,
        "reasonable_excuse_defence_available": reasonable_excuse_defence,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [
            fact_pin_for(FACT_FILE),
            fact_pin_for("facts/hk_public_holidays.json"),
        ],
    }
    mcp_server._apply_holiday_coverage_guard(res, tuple(years_checked), coverage_years)
    return res


def _req_canonical_date(raw: Any, field: str) -> dt.date:
    day = req_iso_date(raw, field)
    if not isinstance(raw, str) or day.isoformat() != raw:
        raise ValueError(f"{field} must use canonical YYYY-MM-DD format with no extra whitespace.")
    return day


def handle_hk_cap571aj_short_position_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")
    reporting_day = _req_canonical_date(arguments.get("reporting_day"), "reporting_day")
    instrument_type = req_enum(
        arguments,
        "instrument_type",
        INSTRUMENT_TYPES,
        default="specified_shares",
    )
    issued_shares = req_int(
        arguments,
        "issued_shares",
        default=0,
        min_val=0,
        max_val=MAX_SHARE_COUNT,
    )
    short_shares = req_int(
        arguments,
        "short_shares",
        min_val=0,
        max_val=MAX_SHARE_COUNT,
    )
    long_shares = req_int(
        arguments,
        "long_shares",
        default=0,
        min_val=0,
        max_val=MAX_SHARE_COUNT,
    )
    closing_price_cents = req_int(
        arguments,
        "closing_price_cents",
        min_val=1,
        max_val=MAX_PRICE_CENTS,
    )
    contingency_daily_mode = req_bool(
        arguments,
        "contingency_daily_mode",
        default=False,
    )
    gazette_notice_hours_before = req_int(
        arguments,
        "gazette_notice_hours_before",
        default=24,
        min_val=0,
        max_val=MAX_GAZETTE_HOURS,
    )
    return eval_cap571aj_short_position(
        reporting_day=reporting_day,
        instrument_type=instrument_type,
        issued_shares=issued_shares,
        short_shares=short_shares,
        long_shares=long_shares,
        closing_price_cents=closing_price_cents,
        contingency_daily_mode=contingency_daily_mode,
        gazette_notice_hours_before=gazette_notice_hours_before,
    )


HANDLERS = {"hk_cap571aj_short_position_eval": handle_hk_cap571aj_short_position_eval}
