"""Cap. 112 ss. 8(1C), 16(2J)/(2L), 50, 50AA, 50AAA/50AAAB/50AAAC, 50AAAD Double Taxation Credits (?packs=accounting)."""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "accounting"
FACT_FILE = "facts/cap112_double_tax_credit_s50.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
TOOL_NAME = "hk_cap112_double_tax_credit_eval"
RULE_ID = "ird.cap112.double_tax_credit_s50"
VERIFICATION_TIER = "tier3_lean4_proved"
SUNDAY = 6

STATUTORY_CUTOFFS = {
    "cap112_s50_2018_amendment_ya": "2018-04-01",
    "cap112_s50_2018_gazette": "2018-07-13",
    "cap112_s50aaa_fsie_unilateral": "2023-01-01",
    "cap112_s50aaa_fsie_disposal_2024": "2024-01-01",
    "cap112_s50aaad_min_tax_fy_2025": "2025-01-01",
    "cap112_s50aaad_min_tax_gazette_2025": "2025-06-06",
}

MODES = (
    "credit_cap_and_deduction",
    "claim_window_s50_9",
    "foreign_tax_adjustment_s50_10_s50aa_5",
)
ARRANGEMENT_TYPES = (
    "cdta_s50",
    "non_cdta_fsie_s50aaa",
    "non_cdta_general",
)
CLAIM_WINDOW_ARRANGEMENT_TYPES = (
    "cdta_s50",
    "non_cdta_fsie_s50aaa",
)
INCOME_CLASSES = (
    "business_profits",
    "employment_services",
    "interest",
    "dividend",
    "ip_income",
    "equity_disposal_gain",
    "ip_disposal_gain",
    "non_ip_disposal_gain",
)
FOREIGN_TOP_UP_TAX_KINDS = (
    "none",
    "foreign_iir",
    "foreign_utpr",
    "foreign_qdmtt_pe",
    "foreign_qdmtt_investee_dividend",
    "foreign_qdmtt_other",
    "foreign_dmtt_non_qualified",
)
ADJUSTMENT_DIRECTIONS = (
    "credit_excessive_foreign_tax_reduced",
    "credit_insufficient_foreign_tax_increased",
)

MODE1_THEOREMS = [
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_credit_bounded_by_hk_and_foreign",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_hk_tax_conservation",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_foreign_tax_conservation",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_ineligible_gets_zero_claimable_and_credit",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_s8_1c_bars_cdta_post2018_for_all_residents",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_s16_2j_blocks_cdta_and_fsie_interest",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_s16_2l_blocks_iir_utpr_nonqual_dmtt",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aa_minimization_inactive_pre_2018",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aa_minimization_never_increases_credit",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aaa_unilateral_requires_fsie_cutoff",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aaad_disallows_top_up_preserves_ordinary",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_5_gross_down_credit_within_adjusted_hk_tax",
]
MODE2_THEOREMS = [
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_six_year_strictly_after_two_year",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_effective_ge_primary",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_timely_iff_le_deadline",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_days_remaining_overdue_partition",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_9_legacy_ignores_notice_extension",
]
MODE3_THEOREMS = [
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_10_within_window_iff_le_deadline",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50_10_days_remaining_overdue_partition",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s50aa_5_notice_deadline_le_s50_10_deadline",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s80_2g_zero_pre_gazette_2018",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s80_2g_and_s82a_zero_when_reasonable_excuse",
    "HKRules.Rules.IRD.DoubleTaxCreditS50.s82a_7_prosecuted_bars_additional_tax",
]

ALL_KEYS = (
    "mode",
    "ya_start_year",
    "arrangement_type",
    "income_class",
    "income_date",
    "fiscal_year_start_date",
    "is_hk_resident",
    "is_pe_income",
    "foreign_tax_paid_cents",
    "underlying_foreign_tax_cents",
    "dividend_equity_holding_bps",
    "cdta_underlying_min_holding_bps",
    "minimized_foreign_tax_cents",
    "hk_tax_attributable_cents",
    "foreign_top_up_tax_kind",
    "foreign_top_up_tax_cents",
    "gross_foreign_income_cents",
    "hk_effective_rate_bps",
    "hk_assessment_notice_date",
    "claim_date",
    "adjustment_direction",
    "adjustment_date",
    "action_date",
    "excess_relief_cents",
    "has_reasonable_excuse",
    "prosecuted",
    "severe_weather_dates",
)

MODE_ALLOWED_KEYS: dict[str, frozenset[str]] = {
    "credit_cap_and_deduction": frozenset(
        {
            "mode",
            "ya_start_year",
            "arrangement_type",
            "income_class",
            "income_date",
            "fiscal_year_start_date",
            "is_hk_resident",
            "is_pe_income",
            "foreign_tax_paid_cents",
            "underlying_foreign_tax_cents",
            "dividend_equity_holding_bps",
            "cdta_underlying_min_holding_bps",
            "minimized_foreign_tax_cents",
            "hk_tax_attributable_cents",
            "foreign_top_up_tax_kind",
            "foreign_top_up_tax_cents",
            "gross_foreign_income_cents",
            "hk_effective_rate_bps",
        }
    ),
    "claim_window_s50_9": frozenset(
        {
            "mode",
            "ya_start_year",
            "arrangement_type",
            "hk_assessment_notice_date",
            "claim_date",
            "severe_weather_dates",
        }
    ),
    "foreign_tax_adjustment_s50_10_s50aa_5": frozenset(
        {
            "mode",
            "ya_start_year",
            "adjustment_direction",
            "adjustment_date",
            "action_date",
            "excess_relief_cents",
            "has_reasonable_excuse",
            "prosecuted",
            "severe_weather_dates",
        }
    ),
}

TOOLS = [
    {
        "name": TOOL_NAME,
        "description": (
            "Evaluates Hong Kong Inland Revenue Ordinance (Cap. 112) double taxation relief "
            "tax credits and statutory deadlines across three modes: "
            "(1) credit_cap_and_deduction (ss. 50(1)/(2)/(3)-(5), 50AA(2), 50AAA/50AAAB/50AAAC & Sch. 54, "
            "50AAAD, 8(1A)(c)/8(1C), 16(1)(c)/16(2J)/16(2L) routing, simultaneous s. 50(5) gross-down, "
            "and decomposed foreign top-up taxes); "
            "(2) claim_window_s50_9 (2y legacy pre-YA 2018/19 vs later of 6y post-YA or 6m "
            "post-HK assessment notice from YA 2018/19 with Cap. 1 s. 71(1)(b) rollover); and "
            "(3) foreign_tax_adjustment_s50_10_s50aa_5 (s. 50(10) 24m adjustment window vs "
            "s. 50AA(5) 3m excessive-relief notice, s. 80(2G) HK$10,000 fine, s. 82A(1A) 1x cap, "
            "s. 82A(7) prosecution bar, and Cap. 1 s. 71(1)(b) rollover)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "ya_start_year"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": (
                        "Evaluation mode: 'credit_cap_and_deduction', 'claim_window_s50_9', "
                        "or 'foreign_tax_adjustment_s50_10_s50aa_5'."
                    ),
                },
                "ya_start_year": {
                    "type": "integer",
                    "minimum": 1900,
                    "maximum": 2100,
                    "description": "Starting calendar year of the Hong Kong year of assessment (e.g. 2024 for YA 2024/25).",
                },
                "arrangement_type": {
                    "type": "string",
                    "enum": list(ARRANGEMENT_TYPES),
                    "description": (
                        "Relief channel: 'cdta_s50' (CDTA treaty credit), 'non_cdta_fsie_s50aaa' "
                        "(FSIE unilateral credit), or 'non_cdta_general' (Mode 1 only)."
                    ),
                },
                "income_class": {
                    "type": "string",
                    "enum": list(INCOME_CLASSES),
                    "description": "Income stream category for Mode 1 credit routing and FSIE/underlying tax eligibility.",
                },
                "income_date": {
                    "type": "string",
                    "description": "Strict YYYY-MM-DD date income was received or derived (Mode 1 basis/cutoff routing).",
                },
                "fiscal_year_start_date": {
                    "type": "string",
                    "description": "Optional strict YYYY-MM-DD fiscal year start date for s. 50AAAD FY routing and basis-period check.",
                },
                "is_hk_resident": {
                    "type": "boolean",
                    "description": "Whether the taxpayer is a Hong Kong resident for the YA (s. 50(2) gate; default true).",
                },
                "is_pe_income": {
                    "type": "boolean",
                    "description": "Whether non-business_profits income belongs to a foreign permanent establishment (s. 50AAAD QDMTT; default false).",
                },
                "foreign_tax_paid_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100000000000000,
                    "description": "Ordinary direct foreign tax paid in integer HK cents (excluding top-up tax; Mode 1).",
                },
                "underlying_foreign_tax_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100000000000000,
                    "description": "Underlying foreign corporate tax on dividend profits in integer HK cents (Mode 1; default 0).",
                },
                "dividend_equity_holding_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "Equity/voting interest in foreign dividend-paying company in bps (1000 bps = 10%; default 0).",
                },
                "cdta_underlying_min_holding_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "Optional treaty-specific minimum holding in bps for CDTA underlying dividend relief (Mode 1).",
                },
                "minimized_foreign_tax_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100000000000000,
                    "description": "Optional s. 50AA(2) minimized total foreign tax cap in integer HK cents (YA 2018/19+ only).",
                },
                "hk_tax_attributable_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100000000000000,
                    "description": "Hong Kong tax attributable to the foreign income before credit/s. 50(5) deduction, in integer HK cents.",
                },
                "foreign_top_up_tax_kind": {
                    "type": "string",
                    "enum": list(FOREIGN_TOP_UP_TAX_KINDS),
                    "description": "Pillar Two foreign top-up tax category for s. 50AAAD / s. 16(2L) screening (default 'none').",
                },
                "foreign_top_up_tax_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100000000000000,
                    "description": "Foreign top-up tax portion in integer HK cents, decomposed from ordinary tax (Mode 1; default 0).",
                },
                "gross_foreign_income_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100000000000000,
                    "description": "Optional gross foreign income in integer HK cents for exact simultaneous s. 50(5) gross-down.",
                },
                "hk_effective_rate_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 9999,
                    "description": "Optional HK effective tax rate in bps (0..9999, e.g. 1650 = 16.5%) paired with gross_foreign_income_cents.",
                },
                "hk_assessment_notice_date": {
                    "type": "string",
                    "description": "Optional strict YYYY-MM-DD notice date of HK tax assessment/additional liability (Mode 2).",
                },
                "claim_date": {
                    "type": "string",
                    "description": "Strict YYYY-MM-DD date on which the s. 50/50AAA tax credit claim is made (Mode 2).",
                },
                "adjustment_direction": {
                    "type": "string",
                    "enum": list(ADJUSTMENT_DIRECTIONS),
                    "description": "Direction of foreign tax adjustment in Mode 3 (excessive vs insufficient relief).",
                },
                "adjustment_date": {
                    "type": "string",
                    "description": "Strict YYYY-MM-DD date the foreign tax adjustment or determination was made (Mode 3).",
                },
                "action_date": {
                    "type": "string",
                    "description": "Strict YYYY-MM-DD date of written notice or revised claim (Mode 3).",
                },
                "excess_relief_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100000000000000,
                    "description": "Excessive Hong Kong relief / undercharged tax in integer HK cents for s. 82A(1A) cap (default 0).",
                },
                "has_reasonable_excuse": {
                    "type": "boolean",
                    "description": "Whether the taxpayer has a reasonable excuse avoiding s. 80(2G) / s. 82A(1A) exposure (default false).",
                },
                "prosecuted": {
                    "type": "boolean",
                    "description": "Whether prosecution started on the same facts, barring s. 82A(1A) additional tax under s. 82A(7) (default false).",
                },
                "severe_weather_dates": {
                    "type": "array",
                    "maxItems": 62,
                    "items": {"type": "string"},
                    "description": "Optional list of strict YYYY-MM-DD severe weather warning dates for Cap. 1 s. 71(1)(b) rollover (Modes 2-3).",
                },
            },
        },
    }
]


def _reject_explicit_nulls(arguments: dict[str, Any]) -> None:
    for key in ALL_KEYS:
        if key in arguments and arguments[key] is None:
            raise ValueError(f"Field {key!r} must not be null.")


def _req_canonical_iso_date(raw: Any, field: str, min_year: int, max_year: int) -> dt.date:
    if not isinstance(raw, str):
        raise ValueError(f"Field {field!r} must be a YYYY-MM-DD date string.")
    if len(raw) != 10 or raw != raw.strip():
        raise ValueError(f"Field {field!r} must be canonical YYYY-MM-DD with no extra whitespace.")
    if not (
        raw[4] == "-"
        and raw[7] == "-"
        and all("0" <= raw[i] <= "9" for i in (0, 1, 2, 3, 5, 6, 8, 9))
    ):
        raise ValueError(f"Field {field!r} must be canonical ASCII YYYY-MM-DD.")
    parsed = req_iso_date(raw, field)
    if parsed.year < min_year or parsed.year > max_year:
        raise ValueError(f"Field {field!r} year out of range ({min_year}..{max_year}).")
    return parsed


def _parse_weather_dates(arguments: dict[str, Any], max_weather: int, min_year: int, max_year: int) -> set[dt.date]:
    if "severe_weather_dates" not in arguments:
        return set()
    raw = arguments["severe_weather_dates"]
    if not isinstance(raw, list) or len(raw) > max_weather:
        raise ValueError(f"severe_weather_dates must be a list of at most {max_weather} dates.")
    return {_req_canonical_iso_date(item, "severe_weather_dates", min_year, max_year) for item in raw}


def _reject_unexpected_mode_keys(mode: str, arguments: dict[str, Any]) -> None:
    allowed = MODE_ALLOWED_KEYS[mode]
    for key in sorted(arguments.keys()):
        if key not in allowed:
            raise ValueError(f"Field {key!r} is not accepted in mode {mode!r}.")


def _ya_label(ya_start_year: int) -> str:
    return f"{ya_start_year}/{(ya_start_year + 1) % 100:02d}"


def _ya_start_date(ya_start_year: int) -> dt.date:
    return dt.date(ya_start_year, 4, 1)


def _ya_end_date(ya_start_year: int) -> dt.date:
    return dt.date(ya_start_year + 1, 3, 31)


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total_months = d.year * 12 + (d.month - 1) + months
    ny = total_months // 12
    nm = (total_months % 12) + 1
    max_day = calendar.monthrange(ny, nm)[1]
    nd = d.day if d.day <= max_day else max_day
    return dt.date(ny, nm, nd)


def _rollover_open_day(day: dt.date, holidays: dict[str, str], weather: set[dt.date]) -> dt.date:
    cur = day
    while cur.weekday() == SUNDAY or cur.isoformat() in holidays or cur in weather:
        cur += dt.timedelta(days=1)
    return cur


def _s50aaad_routing(
    ya_start_year: int,
    income_date: dt.date,
    fy_start: dt.date | None,
    s50aaad_start: dt.date,
) -> tuple[bool, str]:
    if fy_start is not None:
        return (fy_start >= s50aaad_start, "fiscal_year_start_date")
    if ya_start_year >= 2025:
        return (True, "ya_start_year_ge_2025")
    if ya_start_year <= 2023:
        return (False, "ya_start_year_le_2023")
    if income_date < s50aaad_start:
        return (False, "income_date_pre_2025")
    return (True, "ambiguous_ya2024_fail_closed")


def _cls_pe_ok(income_class: str, is_pe_income: bool) -> bool:
    return income_class != "employment_services" and (income_class == "business_profits" or is_pe_income)


def _s50aaad_top_up_denied_reason(
    s50aaad_in_force: bool,
    income_class: str,
    holding_bps: int,
    min_holding_bps: int,
    is_pe_income: bool,
    top_up_kind: str,
) -> str | None:
    if top_up_kind == "none":
        return None
    if top_up_kind == "foreign_iir":
        return "s50aaad_foreign_iir_denied" if s50aaad_in_force else "pre_2025_top_up_not_creditable"
    if top_up_kind == "foreign_utpr":
        return "s50aaad_foreign_utpr_denied" if s50aaad_in_force else "pre_2025_top_up_not_creditable"
    if top_up_kind == "foreign_dmtt_non_qualified":
        return "s50aaad_non_qualified_dmtt_denied" if s50aaad_in_force else "pre_2025_top_up_not_creditable"
    if top_up_kind == "foreign_qdmtt_pe":
        if not s50aaad_in_force:
            return "pre_2025_top_up_not_creditable"
        return None if _cls_pe_ok(income_class, is_pe_income) else "s50aaad_qdmtt_outside_pe_or_dividend"
    if top_up_kind == "foreign_qdmtt_investee_dividend":
        if not s50aaad_in_force:
            return "pre_2025_top_up_not_creditable"
        if income_class == "dividend" and holding_bps >= min_holding_bps:
            return None
        return "s50aaad_qdmtt_outside_pe_or_dividend"
    return "s50aaad_qdmtt_outside_pe_or_dividend" if s50aaad_in_force else "pre_2025_top_up_not_creditable"


def _is_s16_2l_blocked_kind(top_up_kind: str) -> bool:
    return top_up_kind in ("foreign_iir", "foreign_utpr", "foreign_dmtt_non_qualified")


def _credit_section_references(
    arrangement_type: str,
    post_2018: bool,
    top_up_kind: str,
    s50aaad_in_force: bool,
    underlying_basis: str,
    min_applied: bool,
    s16_2l_blocks: bool,
) -> list[str]:
    if arrangement_type == "cdta_s50":
        if post_2018:
            base = [
                "Cap. 112 s. 49",
                "Cap. 112 s. 50(1)/(2)/(3)-(5)",
                "Cap. 112 s. 8(1A)(c)",
                "Cap. 112 s. 8(1C)",
                "Cap. 112 s. 16(2J)",
            ]
        else:
            base = [
                "Cap. 112 s. 49",
                "Cap. 112 s. 50(1)/(2)/(3)-(5)",
                "Cap. 112 s. 8(1A)(c)",
                "Cap. 112 s. 16(1)(c)",
            ]
    elif arrangement_type == "non_cdta_fsie_s50aaa":
        base = [
            "Cap. 112 s. 50AAA",
            "Cap. 112 Sch. 54",
            "Cap. 112 s. 15H",
            "Cap. 112 s. 50(3)-(5)",
        ]
        if post_2018:
            base.append("Cap. 112 s. 16(2J)")
    else:
        base = [
            "Cap. 112 s. 50",
            "Cap. 112 s. 8(1A)(c)",
            "Cap. 112 s. 16(1)(c)",
        ]
    if min_applied:
        base.append("Cap. 112 s. 50AA(2)")
    if underlying_basis == "unilateral_s50aaab_s50aaac":
        base.extend(["Cap. 112 s. 50AAAB", "Cap. 112 s. 50AAAC"])
    if s50aaad_in_force and top_up_kind != "none":
        base.append("Cap. 112 s. 50AAAD")
    if s16_2l_blocks:
        base.append("Cap. 112 s. 16(2L)")
    return base


def _eval_credit_cap_mode(arguments: dict[str, Any], facts: dict[str, Any], ya_start_year: int) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_amount: int = limits["max_amount_cents"]
    bps_den: int = limits["bps_denominator"]
    min_holding_bps: int = limits["underlying_dividend_holding_bps"]
    amend_ya: int = cutoffs["amendment_2018_ya_start_year"]
    fsie_2023_start = dt.date.fromisoformat(cutoffs["fsie_s50aaa_start_date"])
    fsie_2024_start = dt.date.fromisoformat(cutoffs["fsie_disposal_2024_start_date"])
    s50aaad_start = dt.date.fromisoformat(cutoffs["s50aaad_min_tax_fy_start_date"])
    fsie_2023_classes = set(facts["fsie_2023_income_classes"])
    fsie_2024_classes = set(facts["fsie_2024_added_income_classes"])

    arrangement_type = req_enum(arguments, "arrangement_type", ARRANGEMENT_TYPES)
    income_class = req_enum(arguments, "income_class", INCOME_CLASSES)
    income_date = _req_canonical_iso_date(arguments.get("income_date"), "income_date", min_year, max_year)
    fy_start: dt.date | None = None
    if "fiscal_year_start_date" in arguments:
        fy_start = _req_canonical_iso_date(
            arguments.get("fiscal_year_start_date"), "fiscal_year_start_date", min_year, max_year
        )
    is_hk_resident = req_bool(arguments, "is_hk_resident", default=True)
    is_pe_income = req_bool(arguments, "is_pe_income", default=False)
    foreign_tax_paid = req_int(arguments, "foreign_tax_paid_cents", min_val=0, max_val=max_amount)
    underlying_tax = req_int(arguments, "underlying_foreign_tax_cents", default=0, min_val=0, max_val=max_amount)
    holding_bps = req_int(arguments, "dividend_equity_holding_bps", default=0, min_val=0, max_val=bps_den)
    cdta_min_holding: int | None = None
    if "cdta_underlying_min_holding_bps" in arguments:
        cdta_min_holding = req_int(arguments, "cdta_underlying_min_holding_bps", min_val=0, max_val=bps_den)
    minimized_tax: int | None = None
    if "minimized_foreign_tax_cents" in arguments:
        minimized_tax = req_int(arguments, "minimized_foreign_tax_cents", min_val=0, max_val=max_amount)
    hk_tax_attr = req_int(arguments, "hk_tax_attributable_cents", min_val=0, max_val=max_amount)
    top_up_kind = req_enum(arguments, "foreign_top_up_tax_kind", FOREIGN_TOP_UP_TAX_KINDS, default="none")
    top_up_cents = req_int(arguments, "foreign_top_up_tax_cents", default=0, min_val=0, max_val=max_amount)
    if top_up_kind == "none" and top_up_cents > 0:
        raise ValueError("foreign_top_up_tax_cents must be 0 when foreign_top_up_tax_kind is 'none'.")

    gross_income: int | None = None
    hk_rate_bps: int | None = None
    if "gross_foreign_income_cents" in arguments:
        gross_income = req_int(arguments, "gross_foreign_income_cents", min_val=0, max_val=max_amount)
    if "hk_effective_rate_bps" in arguments:
        hk_rate_bps = req_int(arguments, "hk_effective_rate_bps", min_val=0, max_val=bps_den - 1)
    if (gross_income is None) != (hk_rate_bps is None):
        raise ValueError("Provide both gross_foreign_income_cents and hk_effective_rate_bps, or neither.")
    if gross_income is not None and hk_rate_bps is not None:
        expected_hk = (gross_income * hk_rate_bps) // bps_den
        if abs(hk_tax_attr - expected_hk) > 1:
            raise ValueError(
                f"hk_tax_attributable_cents ({hk_tax_attr}) does not match "
                f"gross_foreign_income_cents * hk_effective_rate_bps / 10000 ({expected_hk}, tolerance 1 cent)."
            )

    ya_start = _ya_start_date(ya_start_year)
    ya_end = _ya_end_date(ya_start_year)
    if fy_start is None:
        if income_date < ya_start or income_date > ya_end:
            raise ValueError(
                f"income_date {income_date.isoformat()} falls outside YA {_ya_label(ya_start_year)} "
                f"({ya_start.isoformat()}..{ya_end.isoformat()}) without fiscal_year_start_date."
            )
    else:
        fy_end = _add_months_clamped(fy_start, 12) - dt.timedelta(days=1)
        if income_date < fy_start or income_date > fy_end:
            raise ValueError(
                f"income_date {income_date.isoformat()} falls outside fiscal year "
                f"({fy_start.isoformat()}..{fy_end.isoformat()})."
            )
        if fy_end < ya_start or fy_end > ya_end:
            raise ValueError(
                f"fiscal_year_start_date {fy_start.isoformat()} ends on {fy_end.isoformat()}, "
                f"outside YA {_ya_label(ya_start_year)}."
            )

    post_2018 = ya_start_year >= amend_ya
    s50aaad_in_force, s50aaad_basis = _s50aaad_routing(ya_start_year, income_date, fy_start, s50aaad_start)

    if not is_hk_resident:
        base_denied: str | None = "not_hk_resident"
    elif arrangement_type == "cdta_s50":
        base_denied = None
    elif arrangement_type == "non_cdta_fsie_s50aaa":
        if income_class in fsie_2023_classes:
            base_denied = None if income_date >= fsie_2023_start else "fsie_pre_2023_commencement"
        elif income_class in fsie_2024_classes:
            base_denied = None if income_date >= fsie_2024_start else "fsie_non_equity_disposal_pre_2024"
        else:
            base_denied = "fsie_income_class_not_in_scope"
    else:
        base_denied = "no_cdta_or_fsie_credit_basis"

    base_eligible = base_denied is None
    top_up_denied = (
        _s50aaad_top_up_denied_reason(
            s50aaad_in_force, income_class, holding_bps, min_holding_bps, is_pe_income, top_up_kind
        )
        if base_eligible
        else None
    )

    if not base_eligible or income_class != "dividend":
        und_eligible = False
        und_basis = "none"
    elif arrangement_type == "non_cdta_fsie_s50aaa":
        if holding_bps >= min_holding_bps:
            und_eligible = True
            und_basis = "unilateral_s50aaa_sch54"
        else:
            und_eligible = False
            und_basis = "none"
    elif arrangement_type == "cdta_s50":
        if cdta_min_holding is not None and holding_bps >= cdta_min_holding:
            und_eligible = True
            und_basis = "cdta_treaty"
        elif income_date >= fsie_2023_start and holding_bps >= min_holding_bps:
            und_eligible = True
            und_basis = "unilateral_s50aaab_s50aaac"
        else:
            und_eligible = False
            und_basis = "none"
    else:
        und_eligible = False
        und_basis = "none"

    eligible_und = underlying_tax if und_eligible else 0
    disallowed_und = underlying_tax - eligible_und
    eligible_top_up = top_up_cents if (base_eligible and top_up_denied is None) else 0
    disallowed_top_up = top_up_cents - eligible_top_up

    pre_min_claimable = (foreign_tax_paid + eligible_und + eligible_top_up) if base_eligible else 0
    if not base_eligible:
        claimable = 0
    elif post_2018 and minimized_tax is not None:
        claimable = min(pre_min_claimable, minimized_tax)
    else:
        claimable = pre_min_claimable
    min_applied = base_eligible and post_2018 and claimable < pre_min_claimable
    disallowed_min = (pre_min_claimable - claimable) if base_eligible else 0

    has_excess = base_eligible and hk_tax_attr < claimable
    gd_applied = False
    gd_step_down = False
    if not base_eligible:
        allowed = 0
        excess = 0
        adj_hk = hk_tax_attr
        s50_5_ded: int | None = 0
    elif not has_excess:
        allowed = claimable
        excess = 0
        adj_hk = hk_tax_attr
        s50_5_ded = 0
    elif gross_income is not None and hk_rate_bps is not None:
        if hk_rate_bps == 0 or claimable >= gross_income:
            raw_c = 0
        elif hk_rate_bps == bps_den:
            raw_c = min(claimable, gross_income)
        else:
            raw_c = (hk_rate_bps * (gross_income - claimable)) // (bps_den - hk_rate_bps)
        allowed = min(raw_c, hk_tax_attr)
        excess = claimable - allowed
        adj = 0 if hk_rate_bps == 0 else ((gross_income - min(excess, gross_income)) * hk_rate_bps) // bps_den
        adj_hk = max(adj, allowed)
        s50_5_ded = min(excess, gross_income)
        gd_applied = True
    else:
        allowed = hk_tax_attr
        excess = claimable - hk_tax_attr
        adj_hk = hk_tax_attr
        s50_5_ded = None
        gd_step_down = True

    if base_denied is not None:
        final_denied: str | None = base_denied
    elif foreign_tax_paid == 0 and eligible_und == 0 and disallowed_top_up > 0:
        final_denied = top_up_denied
    else:
        final_denied = None

    credit_eligible = base_eligible and final_denied is None
    if not credit_eligible:
        credit_channel = "none"
    elif arrangement_type == "cdta_s50":
        credit_channel = "cdta_s50"
    elif arrangement_type == "non_cdta_fsie_s50aaa":
        credit_channel = "unilateral_s50aaa_sch54"
    else:
        credit_channel = "none"

    if arrangement_type == "cdta_s50":
        regime = "cdta_s50_post_2018_exclusive" if post_2018 else "cdta_s50_legacy_pre_2018"
    elif arrangement_type == "non_cdta_fsie_s50aaa":
        if income_date >= fsie_2024_start:
            regime = "non_cdta_fsie_s50aaa_2024_expanded"
        elif income_date >= fsie_2023_start:
            regime = "non_cdta_fsie_s50aaa_2023"
        else:
            regime = "non_cdta_fsie_pre_2023_no_s50aaa"
    else:
        regime = "non_cdta_no_credit_regime"

    net_hk = adj_hk - allowed
    s8_1ac_avail = False if income_class != "employment_services" else not (arrangement_type == "cdta_s50" and post_2018)
    s16_2j_blocks = (
        income_class == "interest"
        and post_2018
        and credit_eligible
        and arrangement_type in ("cdta_s50", "non_cdta_fsie_s50aaa")
    )
    s16_2l_blocks = s50aaad_in_force and (
        _s50aaad_top_up_denied_reason(
            True, income_class, holding_bps, min_holding_bps, is_pe_income, top_up_kind
        )
        is not None
    )
    s16_1c_avail = False if income_class != "interest" else not (
        s16_2j_blocks or (s16_2l_blocks and foreign_tax_paid == 0)
    )

    ambiguous_fy = s50aaad_basis == "ambiguous_ya2024_fail_closed" and top_up_kind != "none"
    pre_2025_qdmtt_step_down = (not s50aaad_in_force) and top_up_kind in (
        "foreign_qdmtt_pe",
        "foreign_qdmtt_investee_dividend",
    )
    step_down = gd_step_down or ambiguous_fy or pre_2025_qdmtt_step_down
    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "credit_cap_and_deduction",
        "ya_start_year": ya_start_year,
        "ya_label": _ya_label(ya_start_year),
        "ya_end_date": ya_end.isoformat(),
        "regime": regime,
        "arrangement_type": arrangement_type,
        "income_class": income_class,
        "income_date": income_date.isoformat(),
        "fiscal_year_start_date": fy_start.isoformat() if fy_start is not None else None,
        "is_hk_resident": is_hk_resident,
        "is_pe_income": is_pe_income,
        "foreign_top_up_tax_kind": top_up_kind,
        "foreign_top_up_tax_cents": top_up_cents,
        "s50aaad_in_force": s50aaad_in_force,
        "s50aaad_routing_basis": s50aaad_basis,
        "top_up_denied_reason": top_up_denied,
        "credit_eligible": credit_eligible,
        "credit_channel": credit_channel,
        "credit_denied_reason": final_denied,
        "underlying_tax_eligible": und_eligible,
        "underlying_credit_basis": und_basis,
        "eligible_underlying_cents": eligible_und,
        "disallowed_underlying_tax_cents": disallowed_und,
        "eligible_top_up_cents": eligible_top_up,
        "disallowed_top_up_cents": disallowed_top_up,
        "s50aa_minimization_applied": min_applied,
        "disallowed_non_minimized_cents": disallowed_min,
        "foreign_tax_paid_cents": foreign_tax_paid,
        "underlying_foreign_tax_cents": underlying_tax,
        "claimable_foreign_tax_cents": claimable,
        "hk_tax_attributable_cents": hk_tax_attr,
        "adjusted_hk_tax_attributable_cents": adj_hk,
        "allowed_tax_credit_cents": allowed,
        "uncredited_excess_foreign_tax_cents": excess,
        "net_hk_tax_payable_cents": net_hk,
        "s50_5_excess_deductible_against_income_cents": s50_5_ded,
        "s50_5_gross_down_applied": gd_applied,
        "credit_carryforward_allowed": False,
        "cash_refund_of_excess_allowed": False,
        "s8_1a_c_exemption_available": s8_1ac_avail,
        "s16_1c_deduction_available": s16_1c_avail,
        "s16_2j_blocks_deduction": s16_2j_blocks,
        "s16_2l_blocks_top_up_deduction": s16_2l_blocks,
        "section_references": _credit_section_references(
            arrangement_type, post_2018, top_up_kind, s50aaad_in_force, und_basis, min_applied, s16_2l_blocks
        ),
        "verification_tier": "tier1_official_vectors" if step_down else VERIFICATION_TIER,
        "lean_theorems": [] if step_down else list(MODE1_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if gd_step_down:
        receipt["s50_5_gross_down_note"] = (
            "Simultaneous s. 50(5) gross-down deduction requires both gross_foreign_income_cents and "
            "hk_effective_rate_bps; unreduced cap is reported without double-counting an income deduction."
        )
    if ambiguous_fy:
        receipt["s50aaad_note"] = (
            "YA 2024/25 with income_date >= 2025-01-01 and omitted fiscal_year_start_date fails closed "
            "under s. 50AAAD; supply fiscal_year_start_date for exact FY routing."
        )
    return receipt


def _eval_claim_window_mode(arguments: dict[str, Any], facts: dict[str, Any], ya_start_year: int) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_weather: int = limits["max_weather_dates"]
    amend_ya: int = cutoffs["amendment_2018_ya_start_year"]
    legacy_years: int = limits["legacy_claim_years_post_ya"]
    current_years: int = limits["current_claim_years_post_ya"]
    notice_months: int = limits["current_claim_months_post_notice"]

    arrangement_type = req_enum(arguments, "arrangement_type", CLAIM_WINDOW_ARRANGEMENT_TYPES, default="cdta_s50")
    if arrangement_type == "non_cdta_fsie_s50aaa" and ya_start_year < 2022:
        raise ValueError(
            "non_cdta_fsie_s50aaa s. 50AAA unilateral credit commenced 2023-01-01 (earliest YA 2022/23)."
        )
    notice_date: dt.date | None = None
    if "hk_assessment_notice_date" in arguments:
        notice_date = _req_canonical_iso_date(
            arguments.get("hk_assessment_notice_date"), "hk_assessment_notice_date", min_year, max_year
        )
        if notice_date < _ya_start_date(ya_start_year):
            raise ValueError(
                f"hk_assessment_notice_date {notice_date.isoformat()} cannot precede start of YA "
                f"{_ya_label(ya_start_year)} ({_ya_start_date(ya_start_year).isoformat()})."
            )
    claim_date = _req_canonical_iso_date(arguments.get("claim_date"), "claim_date", min_year, max_year)
    if claim_date < _ya_start_date(ya_start_year):
        raise ValueError(
            f"claim_date {claim_date.isoformat()} cannot precede start of YA {_ya_label(ya_start_year)} "
            f"({_ya_start_date(ya_start_year).isoformat()})."
        )
    weather = _parse_weather_dates(arguments, max_weather, min_year, max_year)
    holidays = mcp_server.load_holidays()

    post_2018 = ya_start_year >= amend_ya
    years = current_years if post_2018 else legacy_years
    raw_primary = dt.date(ya_start_year + 1 + years, 3, 31)
    primary = _rollover_open_day(raw_primary, holidays, weather)
    raw_sec = _add_months_clamped(notice_date, notice_months) if (post_2018 and notice_date is not None) else None
    sec = _rollover_open_day(raw_sec, holidays, weather) if raw_sec is not None else None

    if raw_sec is not None and raw_sec > raw_primary:
        raw_eff = raw_sec
        rule_used = "secondary_6m_post_notice"
    elif post_2018:
        raw_eff = raw_primary
        rule_used = "primary_6y_post_ya"
    else:
        raw_eff = raw_primary
        rule_used = "primary_2y_post_ya"

    eff = _rollover_open_day(raw_eff, holidays, weather)
    claim_timely = claim_date <= eff
    delta = (eff - claim_date).days
    days_remaining = delta if delta >= 0 else 0
    days_overdue = (-delta) if delta < 0 else 0

    refs = (
        ["Cap. 112 s. 50(9)", "Ord. No. 27 of 2018", "Cap. 1 s. 71(1)(b)"]
        if arrangement_type == "cdta_s50"
        else ["Cap. 112 s. 50(9)", "Cap. 112 s. 50AAA", "Cap. 112 Sch. 54", "Cap. 1 s. 71(1)(b)"]
    )
    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "claim_window_s50_9",
        "ya_start_year": ya_start_year,
        "ya_label": _ya_label(ya_start_year),
        "ya_end_date": _ya_end_date(ya_start_year).isoformat(),
        "regime": "post_2018_6y_or_6m_s50_9" if post_2018 else "legacy_2y_s50_9",
        "arrangement_type": arrangement_type,
        "hk_assessment_notice_date": notice_date.isoformat() if notice_date is not None else None,
        "claim_date": claim_date.isoformat(),
        "statutory_years_post_ya": years,
        "raw_primary_deadline": raw_primary.isoformat(),
        "primary_deadline": primary.isoformat(),
        "assessment_notice_extension_applies": raw_sec is not None,
        "raw_secondary_6m_deadline": raw_sec.isoformat() if raw_sec is not None else None,
        "secondary_6m_deadline": sec.isoformat() if sec is not None else None,
        "raw_effective_deadline": raw_eff.isoformat(),
        "effective_deadline": eff.isoformat(),
        "rollover_applied": eff > raw_eff,
        "deadline_rule_used": rule_used,
        "claim_timely": claim_timely,
        "days_remaining_to_claim": days_remaining,
        "days_overdue_to_claim": days_overdue,
        "section_references": refs,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(MODE2_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }
    checked_years = {raw_primary.year, primary.year, raw_eff.year, eff.year}
    if raw_sec is not None and sec is not None:
        checked_years.update((raw_sec.year, sec.year))
    mcp_server._apply_holiday_coverage_guard(
        receipt, tuple(sorted(checked_years)), mcp_server.load_holiday_coverage_years()
    )
    if receipt.get("holiday_coverage_complete") is False:
        receipt["verification_tier"] = "tier1_official_vectors"
        receipt["lean_theorems"] = []
    return receipt


def _eval_adjustment_mode(arguments: dict[str, Any], facts: dict[str, Any], ya_start_year: int) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_amount: int = limits["max_amount_cents"]
    max_weather: int = limits["max_weather_dates"]
    amend_ya: int = cutoffs["amendment_2018_ya_start_year"]
    ord27_gazette = dt.date.fromisoformat(cutoffs["ord27_2018_gazette_date"])
    s50_10_months: int = limits["s50_10_adjustment_months"]
    s50aa_5_months: int = limits["s50aa_5_excessive_notice_months"]
    s80_2g_fine: int = limits["s80_2g_max_fine_cents"]
    s82a_1a_mult: int = limits["s82a_1a_max_multiple"]

    direction = req_enum(arguments, "adjustment_direction", ADJUSTMENT_DIRECTIONS)
    adjustment_date = _req_canonical_iso_date(arguments.get("adjustment_date"), "adjustment_date", min_year, max_year)
    action_date = _req_canonical_iso_date(arguments.get("action_date"), "action_date", min_year, max_year)
    if action_date < adjustment_date:
        raise ValueError(
            f"action_date {action_date.isoformat()} cannot precede adjustment_date {adjustment_date.isoformat()}."
        )
    excess_relief_cents = req_int(arguments, "excess_relief_cents", default=0, min_val=0, max_val=max_amount)
    if direction == "credit_insufficient_foreign_tax_increased" and excess_relief_cents > 0:
        raise ValueError(
            "excess_relief_cents must be 0 when adjustment_direction is credit_insufficient_foreign_tax_increased."
        )
    has_reasonable_excuse = req_bool(arguments, "has_reasonable_excuse", default=False)
    prosecuted = req_bool(arguments, "prosecuted", default=False)
    weather = _parse_weather_dates(arguments, max_weather, min_year, max_year)
    holidays = mcp_server.load_holidays()

    post_2018 = ya_start_year >= amend_ya
    raw_d10 = _add_months_clamped(adjustment_date, s50_10_months)
    d10 = _rollover_open_day(raw_d10, holidays, weather)
    in_10 = action_date <= d10
    delta10 = (d10 - action_date).days
    rem10 = delta10 if delta10 >= 0 else 0
    over10 = (-delta10) if delta10 < 0 else 0

    notice_base = direction == "credit_excessive_foreign_tax_reduced" and post_2018
    pre_gazette = notice_base and adjustment_date < ord27_gazette
    notice_req = notice_base and not pre_gazette
    raw_d5 = _add_months_clamped(adjustment_date, s50aa_5_months) if notice_req else None
    d5 = _rollover_open_day(raw_d5, holidays, weather) if raw_d5 is not None else None
    timely5 = (action_date <= d5) if d5 is not None else None
    if d5 is not None:
        delta5 = (d5 - action_date).days
        rem5 = delta5 if delta5 >= 0 else 0
        over5 = (-delta5) if delta5 < 0 else 0
    else:
        rem5 = 0
        over5 = 0

    offence_risk = (timely5 is False) and (not has_reasonable_excuse)
    max_fine = s80_2g_fine if offence_risk else 0
    max_add_tax = (excess_relief_cents * s82a_1a_mult) if (offence_risk and not prosecuted) else 0

    refs = (
        [
            "Cap. 112 s. 50(10)",
            "Cap. 112 s. 50AA(5)",
            "Cap. 112 s. 80(2G)",
            "Cap. 112 s. 82A(1A)",
            "Cap. 112 s. 82A(7)",
            "Cap. 221 Sch. 8",
            "Cap. 1 s. 71(1)(b)",
        ]
        if notice_req
        else ["Cap. 112 s. 50(10)", "Cap. 1 s. 71(1)(b)"]
    )
    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "foreign_tax_adjustment_s50_10_s50aa_5",
        "ya_start_year": ya_start_year,
        "ya_label": _ya_label(ya_start_year),
        "ya_end_date": _ya_end_date(ya_start_year).isoformat(),
        "regime": "s50_10_plus_s50aa_5_post_2018" if notice_req else "s50_10_adjustment_only",
        "adjustment_direction": direction,
        "adjustment_date": adjustment_date.isoformat(),
        "action_date": action_date.isoformat(),
        "excess_relief_cents": excess_relief_cents,
        "has_reasonable_excuse": has_reasonable_excuse,
        "prosecuted": prosecuted,
        "s50_10_raw_deadline": raw_d10.isoformat(),
        "s50_10_deadline": d10.isoformat(),
        "s50_10_rollover_applied": d10 > raw_d10,
        "s50_10_within_window": in_10,
        "s50_10_days_remaining": rem10,
        "s50_10_days_overdue": over10,
        "s50aa_5_notice_required": notice_req,
        "s50aa_5_raw_notice_deadline": raw_d5.isoformat() if raw_d5 is not None else None,
        "s50aa_5_notice_deadline": d5.isoformat() if d5 is not None else None,
        "s50aa_5_rollover_applied": bool(raw_d5 is not None and d5 is not None and d5 > raw_d5),
        "s50aa_5_notice_timely": timely5,
        "s50aa_5_days_remaining": rem5,
        "s50aa_5_days_overdue": over5,
        "s50aa_5_pre_gazette_transition_note": pre_gazette,
        "s80_2g_offence_risk": offence_risk,
        "s80_2g_max_fine_cents": max_fine,
        "s82a_1a_max_additional_tax_cents": max_add_tax,
        "section_references": refs,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(MODE3_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }
    if notice_req:
        receipt["s82a_7_note"] = (
            "s. 82A(1A) additional tax and s. 80(2G) prosecution are mutually exclusive on the same "
            "facts (s. 82A(7)); see hk_provisional_tax_holdover_eval for full s. 82A procedural rules."
        )
    checked_years = {raw_d10.year, d10.year}
    if raw_d5 is not None and d5 is not None:
        checked_years.update((raw_d5.year, d5.year))
    mcp_server._apply_holiday_coverage_guard(
        receipt, tuple(sorted(checked_years)), mcp_server.load_holiday_coverage_years()
    )
    if receipt.get("holiday_coverage_complete") is False:
        receipt["verification_tier"] = "tier1_official_vectors"
        receipt["lean_theorems"] = []
    return receipt


def _handle(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    _reject_explicit_nulls(arguments)
    facts = load_fact_json(FACT_FILE)
    limits = facts["limits"]
    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_weather: int = limits["max_weather_dates"]

    mode = req_enum(arguments, "mode", MODES)
    _reject_unexpected_mode_keys(mode, arguments)
    _parse_weather_dates(arguments, max_weather, min_year, max_year)
    ya_start_year = req_int(arguments, "ya_start_year", min_val=min_year, max_val=max_year)

    if mode == "credit_cap_and_deduction":
        return _eval_credit_cap_mode(arguments, facts, ya_start_year)
    if mode == "claim_window_s50_9":
        return _eval_claim_window_mode(arguments, facts, ya_start_year)
    return _eval_adjustment_mode(arguments, facts, ya_start_year)


HANDLERS = {TOOL_NAME: _handle}
