"""Clean-room HK Banking (Liquidity) Rules (Cap. 155Q) LCR, NSFR, LMR & CFR evaluator (?packs=securities)."""

from __future__ import annotations

from datetime import date
from typing import Any

from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "securities"
FACT_FILE = "facts/cap155q_banking_liquidity_lcr_nsfr.json"
RULE_ID = "hkma.cap155q.banking_liquidity_lcr_nsfr"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_effective_date_regime_routing",
    "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_lcr_phase_in_monotone_and_exact",
    "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_cfr_phase_in_monotone_and_exact",
    "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_cross_mul_exact_iff_floor_div",
    "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_shortfall_cents_exact_restoration",
    "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_r6_monetization_avoids_r4_breach_still_notifies_r14",
    "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_r8b_nsfr_self_rectification_and_r8c_notification",
    "HKRules.Rules.Banking.LiquidityLcrNsfr.cap155q_category_scope_and_monotonic_compliance",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap155q_lcr_lmr_commencement": "2015-01-01",
    "cap155q_lcr_70pct_phase_in": "2016-01-01",
    "cap155q_lcr_80pct_phase_in": "2017-01-01",
    "cap155q_part3a_nsfr_cfr_commencement": "2018-01-01",
    "cap155q_full_lcr100_cfr75_phase_in": "2019-01-01",
}

AI_CATEGORIES: tuple[str, ...] = (
    "category_1",
    "category_2",
    "category_2a",
)

BPS_DENOM = 10_000
MAX_AMOUNT_CENTS = 10**18
MIN_YEAR = 1900
MAX_YEAR = 2100

_PROPERTIES: dict[str, Any] = {
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": (
            "Assessment date in strict YYYY-MM-DD format (1900-01-01 to 2100-12-31). "
            "Cap. 155Q commences 2015-01-01 (LCR 60%->100% phase-in 2015-2019; LMR 25%); "
            "Part 3A (L.N. 176 of 2017) commences 2018-01-01 (NSFR 100%; CFR 50% in 2018, 75% from 2019)."
        ),
    },
    "ai_category": {
        "type": "string",
        "enum": list(AI_CATEGORIES),
        "description": (
            "Authorized institution liquidity category under Cap. 155Q: "
            "category_1 (LCR & NSFR), category_2 (LMR), or category_2a (LMR & CFR)."
        ),
    },
    "hqla_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Category 1 High-Quality Liquid Assets (HQLA) in integer HK cents (required when LCR active).",
    },
    "net_cash_outflows_cents": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Category 1 30-day total net cash outflows in integer HK cents (>= 1; required when LCR active).",
    },
    "is_monetizing_hqla_r6": {
        "type": "boolean",
        "default": False,
        "description": (
            "True if a Category 1 AI's LCR falls below Rule 4 minimum due to monetizing HQLA under Rule 6 "
            "(not a Rule 4 breach, but still triggers immediate Rule 14(3)(b) notification to the MA)."
        ),
    },
    "anticipated_lcr_shortfall_r5": {
        "type": "boolean",
        "default": False,
        "description": "True if Category 1 AI anticipates changes that may drop LCR below Rule 4 minimum (Rule 5 notice).",
    },
    "asf_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Category 1 Available Stable Funding (ASF) in integer HK cents (required when NSFR active).",
    },
    "rsf_cents": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Category 1 Required Stable Funding (RSF) in integer HK cents (>= 1; required when NSFR active).",
    },
    "no_nsfr_shortfall_prior_12m": {
        "type": "boolean",
        "default": False,
        "description": (
            "True only if Category 1 AI maintained NSFR >= 100% throughout the 12 months preceding "
            "the first shortfall day (required for Rule 8B self-rectification eligibility)."
        ),
    },
    "nsfr_first_shortfall_date": {
        "type": "string",
        "format": "date",
        "description": (
            "First shortfall day (strict YYYY-MM-DD, <= assessment_date) when NSFR dipped into [90%, 100%) "
            "under Rule 8B. Required when claiming Rule 8B self-rectification; rejected if NSFR is inactive."
        ),
    },
    "liquefiable_assets_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Category 2/2A liquefiable assets in integer HK cents (required when LMR active).",
    },
    "qualifying_liabilities_cents": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Category 2/2A qualifying liabilities (after deductions) in integer HK cents (>= 1; required when LMR active).",
    },
    "anticipated_lmr_shortfall_r8": {
        "type": "boolean",
        "default": False,
        "description": "True if Category 2/2A AI anticipates changes that may drop LMR below Rule 7 minimum (Rule 8 notice).",
    },
    "core_funding_available_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Category 2A available core funding in integer HK cents (required when CFR active).",
    },
    "core_funding_required_cents": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Category 2A required core funding in integer HK cents (>= 1; required when CFR active).",
    },
}

_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap155q_banking_liquidity_eval",
        "description": (
            "Evaluates Hong Kong Banking (Liquidity) Rules (Cap. 155Q Parts 2, 3, 3A, 6; L.N. 176 of 2017) "
            "and Banking Ordinance (Cap. 155 ss. 97H, 97I) liquidity compliance using exact integer-bps "
            "cross-multiplication (zero floats): Category 1 LCR phase-in (60%->100%, 2015-2019; r. 4/5/6), "
            "NSFR 100% (eff. 2018-01-01; r. 8A, r. 8B 30-day self-rectification for [90%, 100%) with clean "
            "12-month history, r. 8C notice), Category 2/2A LMR 25% (r. 7/8), Category 2A CFR phase-in "
            "(50% in 2018, 75% from 2019; r. 8D), and Rule 14 immediate MA notification triggers."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["assessment_date", "ai_category"],
            "properties": _PROPERTIES,
            "additionalProperties": False,
        },
    }
]


def _strict_date(arguments: dict[str, Any], key: str) -> date:
    raw = arguments.get(key)
    parsed = req_iso_date(raw, key)
    if parsed.isoformat() != raw:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    if parsed.year < MIN_YEAR or parsed.year > MAX_YEAR:
        raise ValueError(f"{key} must be between {MIN_YEAR}-01-01 and {MAX_YEAR}-12-31.")
    return parsed


def _req_active_int(arguments: dict[str, Any], key: str, *, min_val: int) -> int:
    if key not in arguments:
        raise ValueError(f"Missing required integer field '{key}' for active liquidity metric.")
    return req_int(arguments, key, min_val=min_val, max_val=MAX_AMOUNT_CENTS)


def _opt_inactive_int(arguments: dict[str, Any], key: str, *, min_val: int) -> int:
    if key not in arguments:
        return 0
    return req_int(arguments, key, min_val=min_val, max_val=MAX_AMOUNT_CENTS)


def _ceil_required_cents(denom: int, min_bps: int) -> int:
    if min_bps == 0:
        return 0
    return (denom * min_bps + BPS_DENOM - 1) // BPS_DENOM


def _eval_ratio(
    active: bool,
    numerator: int,
    denominator: int,
    min_bps: int,
) -> tuple[bool, int, int, int]:
    """Return (meets_floor, ratio_bps_floor, required_num_cents, shortfall_cents)."""
    if not active:
        return (True, 0, 0, 0)
    meets = (numerator * BPS_DENOM) >= (min_bps * denominator)
    ratio_bps = (numerator * BPS_DENOM) // denominator
    required = _ceil_required_cents(denominator, min_bps)
    shortfall = 0 if meets else (required - numerator)
    return (meets, ratio_bps, required, shortfall)


def handle_hk_cap155q_banking_liquidity_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused fields instead of passing null.")

    assessment_dt = _strict_date(arguments, "assessment_date")
    assessment_iso = assessment_dt.isoformat()
    if "ai_category" not in arguments:
        raise ValueError("Missing required string field 'ai_category'.")
    ai_category = req_enum(arguments, "ai_category", AI_CATEGORIES)

    facts = load_fact_json(FACT_FILE)
    cap155q_in_force = assessment_iso >= facts["cap155q_commencement_date"]
    part3a_in_force = assessment_iso >= facts["part3a_nsfr_cfr_commencement_date"]

    lcr_phase = facts["lcr_phase_in_bps"]
    cfr_phase = facts["cfr_phase_in_bps"]
    year = assessment_dt.year

    if not cap155q_in_force:
        regime_applied = "pre_cap155q"
        lcr_phase_bps = 0
        cfr_phase_bps = 0
    elif year == 2015:
        regime_applied = "cap155q_2015_lcr60"
        lcr_phase_bps = lcr_phase["2015"]
        cfr_phase_bps = 0
    elif year == 2016:
        regime_applied = "cap155q_2016_lcr70"
        lcr_phase_bps = lcr_phase["2016"]
        cfr_phase_bps = 0
    elif year == 2017:
        regime_applied = "cap155q_2017_lcr80"
        lcr_phase_bps = lcr_phase["2017"]
        cfr_phase_bps = 0
    elif year == 2018:
        regime_applied = "cap155q_2018_lcr90_nsfr_cfr50"
        lcr_phase_bps = lcr_phase["2018"]
        cfr_phase_bps = cfr_phase["2018"]
    else:
        regime_applied = "cap155q_2019_full_lcr100_nsfr100_cfr75"
        lcr_phase_bps = lcr_phase["2019_onwards"]
        cfr_phase_bps = cfr_phase["2019_onwards"]

    lcr_active = (ai_category == "category_1") and cap155q_in_force
    nsfr_active = (ai_category == "category_1") and part3a_in_force
    lmr_active = (ai_category in ("category_2", "category_2a")) and cap155q_in_force
    cfr_active = (ai_category == "category_2a") and part3a_in_force

    lcr_min_bps = lcr_phase_bps if lcr_active else 0
    nsfr_min_bps = facts["nsfr_min_bps"] if nsfr_active else 0
    lmr_min_bps = facts["lmr_min_bps"] if lmr_active else 0
    cfr_min_bps = cfr_phase_bps if cfr_active else 0

    if lcr_active:
        hqla_cents = _req_active_int(arguments, "hqla_cents", min_val=0)
        net_outflows_cents = _req_active_int(arguments, "net_cash_outflows_cents", min_val=1)
    else:
        hqla_cents = _opt_inactive_int(arguments, "hqla_cents", min_val=0)
        net_outflows_cents = _opt_inactive_int(arguments, "net_cash_outflows_cents", min_val=1)
    is_monetizing_hqla_r6 = req_bool(arguments, "is_monetizing_hqla_r6", default=False)
    anticipated_lcr_shortfall_r5 = req_bool(arguments, "anticipated_lcr_shortfall_r5", default=False)

    if nsfr_active:
        asf_cents = _req_active_int(arguments, "asf_cents", min_val=0)
        rsf_cents = _req_active_int(arguments, "rsf_cents", min_val=1)
    else:
        asf_cents = _opt_inactive_int(arguments, "asf_cents", min_val=0)
        rsf_cents = _opt_inactive_int(arguments, "rsf_cents", min_val=1)
    no_nsfr_shortfall_prior_12m = req_bool(arguments, "no_nsfr_shortfall_prior_12m", default=False)

    has_first_shortfall_date = "nsfr_first_shortfall_date" in arguments
    if has_first_shortfall_date:
        if not nsfr_active:
            raise ValueError("nsfr_first_shortfall_date is not applicable when NSFR is inactive.")
        first_shortfall_dt = _strict_date(arguments, "nsfr_first_shortfall_date")
        if first_shortfall_dt > assessment_dt:
            raise ValueError("nsfr_first_shortfall_date cannot be after assessment_date.")
        nsfr_days_elapsed = (assessment_dt - first_shortfall_dt).days
    else:
        first_shortfall_dt = None
        nsfr_days_elapsed = 0

    if lmr_active:
        liq_assets_cents = _req_active_int(arguments, "liquefiable_assets_cents", min_val=0)
        qual_liab_cents = _req_active_int(arguments, "qualifying_liabilities_cents", min_val=1)
    else:
        liq_assets_cents = _opt_inactive_int(arguments, "liquefiable_assets_cents", min_val=0)
        qual_liab_cents = _opt_inactive_int(arguments, "qualifying_liabilities_cents", min_val=1)
    anticipated_lmr_shortfall_r8 = req_bool(arguments, "anticipated_lmr_shortfall_r8", default=False)

    if cfr_active:
        cfr_avail_cents = _req_active_int(arguments, "core_funding_available_cents", min_val=0)
        cfr_req_cents = _req_active_int(arguments, "core_funding_required_cents", min_val=1)
    else:
        cfr_avail_cents = _opt_inactive_int(arguments, "core_funding_available_cents", min_val=0)
        cfr_req_cents = _opt_inactive_int(arguments, "core_funding_required_cents", min_val=1)

    lcr_meets_floor, lcr_ratio_bps, lcr_req_hqla_cents, lcr_shortfall_cents = _eval_ratio(
        lcr_active, hqla_cents, net_outflows_cents, lcr_min_bps
    )
    lcr_rule4_breach = lcr_active and (not lcr_meets_floor) and (not is_monetizing_hqla_r6)
    lcr_monetization_r6_event = lcr_active and (not lcr_meets_floor) and is_monetizing_hqla_r6
    lcr_r5_notice = lcr_active and anticipated_lcr_shortfall_r5
    lcr_r14_notice = lcr_rule4_breach or lcr_monetization_r6_event

    nsfr_meets_floor, nsfr_ratio_bps, nsfr_req_asf_cents, nsfr_shortfall_cents = _eval_ratio(
        nsfr_active, asf_cents, rsf_cents, nsfr_min_bps
    )
    nsfr_rect_floor_bps = facts["nsfr_self_rectification_floor_bps"]
    nsfr_rect_max_days = facts["nsfr_self_rectification_days"]
    nsfr_meets_90pct = (not nsfr_active) or ((asf_cents * BPS_DENOM) >= (nsfr_rect_floor_bps * rsf_cents))

    if nsfr_active and (not nsfr_meets_floor) and nsfr_meets_90pct and no_nsfr_shortfall_prior_12m:
        if first_shortfall_dt is None:
            raise ValueError(
                "Missing required date field 'nsfr_first_shortfall_date' when claiming Rule 8B NSFR self-rectification."
            )
        nsfr_r8b_active = nsfr_days_elapsed <= nsfr_rect_max_days
    else:
        nsfr_r8b_active = False

    nsfr_r8c_notice = nsfr_r8b_active
    nsfr_rule8a_breach = nsfr_active and (not nsfr_meets_floor) and (not nsfr_r8b_active)
    nsfr_r14_notice = nsfr_rule8a_breach

    lmr_meets_floor, lmr_ratio_bps, lmr_req_assets_cents, lmr_shortfall_cents = _eval_ratio(
        lmr_active, liq_assets_cents, qual_liab_cents, lmr_min_bps
    )
    lmr_rule7_breach = lmr_active and (not lmr_meets_floor)
    lmr_r8_notice = lmr_active and anticipated_lmr_shortfall_r8
    lmr_r14_notice = lmr_rule7_breach

    cfr_meets_floor, cfr_ratio_bps, cfr_req_avail_cents, cfr_shortfall_cents = _eval_ratio(
        cfr_active, cfr_avail_cents, cfr_req_cents, cfr_min_bps
    )
    cfr_rule8d_breach = cfr_active and (not cfr_meets_floor)
    cfr_r14_notice = cfr_rule8d_breach

    immediate_ma_r14 = lcr_r14_notice or nsfr_r14_notice or lmr_r14_notice or cfr_r14_notice
    any_ma_notice = immediate_ma_r14 or lcr_r5_notice or lmr_r8_notice or nsfr_r8c_notice
    overall_compliant = (
        (not lcr_rule4_breach)
        and (not nsfr_rule8a_breach)
        and (not lmr_rule7_breach)
        and (not cfr_rule8d_breach)
    )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "assessment_date": assessment_iso,
        "ai_category": ai_category,
        "cap155q_in_force": cap155q_in_force,
        "part3a_in_force": part3a_in_force,
        "regime_applied": regime_applied,
        "lcr_active": lcr_active,
        "lcr_min_bps": lcr_min_bps,
        "lcr_ratio_bps": lcr_ratio_bps,
        "lcr_meets_floor": lcr_meets_floor,
        "lcr_required_hqla_cents": lcr_req_hqla_cents,
        "lcr_shortfall_cents": lcr_shortfall_cents,
        "lcr_rule4_breach": lcr_rule4_breach,
        "lcr_monetization_r6_event": lcr_monetization_r6_event,
        "lcr_r5_notification_required": lcr_r5_notice,
        "lcr_r14_notification_required": lcr_r14_notice,
        "nsfr_active": nsfr_active,
        "nsfr_min_bps": nsfr_min_bps,
        "nsfr_ratio_bps": nsfr_ratio_bps,
        "nsfr_meets_floor": nsfr_meets_floor,
        "nsfr_meets_90pct_floor": nsfr_meets_90pct,
        "nsfr_required_asf_cents": nsfr_req_asf_cents,
        "nsfr_shortfall_cents": nsfr_shortfall_cents,
        "nsfr_days_since_first_shortfall": nsfr_days_elapsed,
        "nsfr_r8b_self_rectification_active": nsfr_r8b_active,
        "nsfr_r8c_notification_required": nsfr_r8c_notice,
        "nsfr_rule8a_breach": nsfr_rule8a_breach,
        "nsfr_r14_notification_required": nsfr_r14_notice,
        "lmr_active": lmr_active,
        "lmr_min_bps": lmr_min_bps,
        "lmr_ratio_bps": lmr_ratio_bps,
        "lmr_meets_floor": lmr_meets_floor,
        "lmr_required_assets_cents": lmr_req_assets_cents,
        "lmr_shortfall_cents": lmr_shortfall_cents,
        "lmr_rule7_breach": lmr_rule7_breach,
        "lmr_r8_notification_required": lmr_r8_notice,
        "lmr_r14_notification_required": lmr_r14_notice,
        "cfr_active": cfr_active,
        "cfr_min_bps": cfr_min_bps,
        "cfr_ratio_bps": cfr_ratio_bps,
        "cfr_meets_floor": cfr_meets_floor,
        "cfr_required_available_cents": cfr_req_avail_cents,
        "cfr_shortfall_cents": cfr_shortfall_cents,
        "cfr_rule8d_breach": cfr_rule8d_breach,
        "cfr_r14_notification_required": cfr_r14_notice,
        "immediate_ma_notification_r14_required": immediate_ma_r14,
        "any_ma_notification_required": any_ma_notice,
        "overall_compliant": overall_compliant,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS: dict[str, Any] = {
    "hk_cap155q_banking_liquidity_eval": handle_hk_cap155q_banking_liquidity_eval,
}
