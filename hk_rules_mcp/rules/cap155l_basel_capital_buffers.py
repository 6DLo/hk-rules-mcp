"""Clean-room HK Banking (Capital) Rules (Cap. 155L) Basel III Final capital ratios, buffers, Table 1AA MDA, and output floor evaluator (?packs=securities)."""

from __future__ import annotations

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
FACT_FILE = "facts/cap155l_basel_capital_buffers.json"
RULE_ID = "hkma.cap155l.basel_capital_buffers"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_regime_cutoff_routing",
    "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_pillar1_minimums_exact",
    "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_ccob_phase_in_schedule",
    "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_hla_takes_max_not_sum",
    "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_output_floor_phase_in_and_binding",
    "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_table_1aa_distribution_bands",
    "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_mda_bounded_and_monotone",
    "HKRules.Rules.Banking.BaselCapitalBuffers.cap155l_higher_cet1_preserves_compliance_and_band",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap155l_s3b_minimums_commencement": "2015-01-01",
    "cap155l_ccob_phase_in_commencement": "2016-01-01",
    "cap155l_ccob_full_commencement": "2019-01-01",
    "cap155l_output_floor_commencement": "2025-01-01",
    "cap155l_output_floor_full_commencement": "2030-01-01",
}

HLA_BUCKETS: tuple[str, ...] = (
    "none",
    "bucket_1",
    "bucket_2",
    "bucket_3",
    "bucket_4",
    "bucket_5",
)

BPS_DENOM = 10_000
TENTH_BPS_SCALE = 100_000
MAX_AMOUNT_CENTS = 10**17
MAX_CCYB_BPS = 250
MAX_CCYB_TENTH_BPS = 2500
MIN_YEAR = 1900
MAX_YEAR = 2100

_PROPERTIES: dict[str, Any] = {
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": (
            "Assessment date in YYYY-MM-DD format (2015-01-01 to 2100-12-31; pre-2015 transitional/Basel II regimes are rejected). "
            "Routes Cap. 155L s. 3B (2015-01-01), Part 1B CCoB/buffer phase-in (2016-01-01 to 2019-01-01), "
            "and Part 11 s. 356 output floor phase-in (2025-01-01 to 2030-01-01)."
        ),
    },
    "cet1_capital_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Common Equity Tier 1 (CET1) capital after regulatory deductions in integer HK cents.",
    },
    "at1_capital_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Additional Tier 1 (AT1) capital in integer HK cents.",
    },
    "tier2_capital_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Tier 2 capital in integer HK cents.",
    },
    "actual_rwa_cents": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Actual total risk-weighted assets (RWAs) before output floor adjustment in integer HK cents (must be >= 1).",
    },
    "use_internal_models": {
        "type": "boolean",
        "description": "True if the AI uses approved internal model approaches subject to the Cap. 155L Part 11 s. 356 output floor.",
    },
    "standardized_rwa_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": (
            "Standardized-approach baseline total RWAs in integer HK cents for the s. 356 output floor. "
            "Must be >= 1 when use_internal_models is true on or after 2025-01-01."
        ),
    },
    "ccyb_bps": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_CCYB_BPS,
        "description": (
            "Institution-specific Countercyclical Capital Buffer (CCyB) ratio in basis points "
            "(0..250; Cap. 155L ss. 3N-3R and ss. 3O/3Q transitional cap 0.625%/1.25%/1.875% in 2016-2018, "
            "2.5% from 2019-01-01)."
        ),
    },
    "ccyb_tenth_bps": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_CCYB_TENTH_BPS,
        "description": (
            "Optional exact CCyB ratio in tenth-basis-points (0..2500) for transitional rates such as "
            "0.625% (625) or 1.875% (1875). If supplied alongside non-zero ccyb_bps, it must equal ccyb_bps * 10."
        ),
    },
    "gsib_hla_bucket": {
        "type": "string",
        "enum": list(HLA_BUCKETS),
        "description": (
            "G-SIB Higher Loss Absorbency (HLA) steady-state bucket "
            "(none=0, bucket_1=100, bucket_2=150, bucket_3=200, bucket_4=250, bucket_5=350 bps; "
            "Cap. 155L ss. 3S-3T, phased in at 25%/50%/75%/100% over 2016-2019+)."
        ),
    },
    "dsib_hla_bucket": {
        "type": "string",
        "enum": list(HLA_BUCKETS),
        "description": (
            "D-SIB Higher Loss Absorbency (HLA) steady-state bucket "
            "(none=0, bucket_1=100, bucket_2=150, bucket_3=200, bucket_4=250, bucket_5=350 bps; "
            "Cap. 155L ss. 3U-3V, phased in at 25%/50%/75%/100% over 2016-2019+)."
        ),
    },
    "distributable_profit_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Eligible distributable profit base for Cap. 155L Maximum Distributable Amount (MDA) calculation in integer HK cents.",
    },
}

_REQUIRED_KEYS: tuple[str, ...] = (
    "assessment_date",
    "cet1_capital_cents",
    "at1_capital_cents",
    "tier2_capital_cents",
    "actual_rwa_cents",
    "use_internal_models",
    "standardized_rwa_cents",
    "ccyb_bps",
    "gsib_hla_bucket",
    "dsib_hla_bucket",
)

_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap155l_basel_capital_eval",
        "description": (
            "Evaluates Hong Kong Banking (Capital) Rules (Cap. 155L) in exact integer arithmetic (zero floats): "
            "s. 3B Pillar 1 minimum capital ratios (4.5% CET1, 6.0% Tier 1, 8.0% Total), "
            "Part 1B buffer stack (s. 3M CCoB 0.625%/1.25%/1.875%/2.5% phase-in from 2016-01-01 to 2019-01-01, "
            "ss. 3N-3R CCyB with 2016-2018 transitional cap 0.625%/1.25%/1.875%/2.5% and optional ccyb_tenth_bps, "
            "and ss. 3S-3V higher-of G-SIB/D-SIB HLA phased in at 25%/50%/75%/100% over 2016-2019+), "
            "s. 3G/s. 3J Table 1AA net CET1 ratio quartile and Maximum Distributable Amount (0%/20%/40%/60%/100%), "
            "and Part 11 ss. 356-358 Basel III Final Reform output floor phase-in (50%/55%/60%/65%/70%/72.5% from 2025-01-01 to 2030-01-01)."
        ),
        "inputSchema": {
            "type": "object",
            "required": list(_REQUIRED_KEYS),
            "properties": _PROPERTIES,
            "additionalProperties": False,
        },
    }
]


def _strict_date_iso(arguments: dict[str, Any], key: str) -> str:
    raw = arguments.get(key)
    parsed = req_iso_date(raw, key)
    if parsed.isoformat() != raw:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    if parsed.year < MIN_YEAR or parsed.year > MAX_YEAR:
        raise ValueError(f"{key} must be between {MIN_YEAR}-01-01 and {MAX_YEAR}-12-31.")
    return parsed.isoformat()


def _ccob_tenth_bps(assessment_date: str, facts: dict[str, Any]) -> int:
    phase_start = facts["ccob_phase_in_start_date"]
    full_date = facts["ccob_full_date"]
    sched = facts["ccob_schedule_tenth_bps"]
    if assessment_date < phase_start:
        return 0
    if assessment_date >= full_date:
        return int(sched["2019_plus"])
    year_key = assessment_date[:4]
    return int(sched[year_key])


def _buffer_phase_in_pct(assessment_date: str, facts: dict[str, Any]) -> int:
    phase_start = facts["ccob_phase_in_start_date"]
    full_date = facts["ccob_full_date"]
    sched = facts["buffer_phase_in_pct"]
    if assessment_date < phase_start:
        return 0
    if assessment_date >= full_date:
        return int(sched["2019_plus"])
    year_key = assessment_date[:4]
    return int(sched[year_key])


def _ccyb_cap_tenth_bps(assessment_date: str, facts: dict[str, Any]) -> int:
    phase_start = facts["ccob_phase_in_start_date"]
    full_date = facts["ccob_full_date"]
    sched = facts["ccyb_cap_tenth_bps"]
    if assessment_date < phase_start:
        return 0
    if assessment_date >= full_date:
        return int(sched["2019_plus"])
    year_key = assessment_date[:4]
    return int(sched[year_key])


def _output_floor_bps(assessment_date: str, facts: dict[str, Any]) -> int:
    start_date = facts["output_floor_commencement_date"]
    full_date = facts["output_floor_full_date"]
    sched = facts["output_floor_phase_bps"]
    if assessment_date < start_date:
        return 0
    if assessment_date >= full_date:
        return int(sched["2030_plus"])
    year_key = assessment_date[:4]
    return int(sched[year_key])


def handle_hk_cap155l_basel_capital_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused fields instead of passing null.")

    facts = load_fact_json(FACT_FILE)
    max_ccyb = int(facts["max_ccyb_bps"])
    max_ccyb_tenth = int(facts["max_ccyb_tenth_bps"])

    assessment_date = _strict_date_iso(arguments, "assessment_date")
    cet1_cents = req_int(arguments, "cet1_capital_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    at1_cents = req_int(arguments, "at1_capital_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    tier2_cents = req_int(arguments, "tier2_capital_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    actual_rwa_cents = req_int(arguments, "actual_rwa_cents", min_val=1, max_val=MAX_AMOUNT_CENTS)
    if "use_internal_models" not in arguments:
        raise ValueError("Missing required boolean field 'use_internal_models'.")
    use_internal_models = req_bool(arguments, "use_internal_models", default=False)
    standardized_rwa_cents = req_int(arguments, "standardized_rwa_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    ccyb_bps = req_int(arguments, "ccyb_bps", min_val=0, max_val=max_ccyb)
    if "ccyb_tenth_bps" in arguments:
        ccyb_tenth_bps = req_int(arguments, "ccyb_tenth_bps", min_val=0, max_val=max_ccyb_tenth)
        if ccyb_bps != 0 and ccyb_tenth_bps != ccyb_bps * 10:
            raise ValueError(
                "When ccyb_tenth_bps is provided with non-zero ccyb_bps, ccyb_tenth_bps must equal ccyb_bps * 10."
            )
        raw_ccyb_tenth_bps = ccyb_tenth_bps
    else:
        raw_ccyb_tenth_bps = ccyb_bps * 10
    if "gsib_hla_bucket" not in arguments:
        raise ValueError("Missing required string field 'gsib_hla_bucket'.")
    gsib_bucket = req_enum(arguments, "gsib_hla_bucket", HLA_BUCKETS)
    if "dsib_hla_bucket" not in arguments:
        raise ValueError("Missing required string field 'dsib_hla_bucket'.")
    dsib_bucket = req_enum(arguments, "dsib_hla_bucket", HLA_BUCKETS)
    distributable_profit_cents = req_int(
        arguments, "distributable_profit_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )

    s3b_in_force = assessment_date >= facts["s3b_commencement_date"]
    if not s3b_in_force:
        raise ValueError(
            "assessment_date must be on or after 2015-01-01 (Cap. 155L s. 3B commencement; pre-2015 regimes are not modeled)."
        )
    ccob_in_force = assessment_date >= facts["ccob_phase_in_start_date"]
    ccob_full = assessment_date >= facts["ccob_full_date"]
    output_floor_in_force = assessment_date >= facts["output_floor_commencement_date"]

    if output_floor_in_force and use_internal_models and standardized_rwa_cents == 0:
        raise ValueError(
            "standardized_rwa_cents must be >= 1 when use_internal_models is true on or after 2025-01-01."
        )

    if not ccob_in_force:
        regime = "basel3_s3b_minimums_only"
    elif not ccob_full:
        regime = "basel3_ccob_phase_in"
    elif not output_floor_in_force:
        regime = "basel3_full_buffers"
    else:
        regime = "basel3_final_output_floor"

    output_floor_bps = _output_floor_bps(assessment_date, facts)
    output_floor_applied = output_floor_in_force and use_internal_models
    floored_rwa_cents = (standardized_rwa_cents * output_floor_bps) // BPS_DENOM if output_floor_applied else 0
    effective_rwa_cents = max(actual_rwa_cents, floored_rwa_cents) if output_floor_applied else actual_rwa_cents
    output_floor_binding = output_floor_applied and (floored_rwa_cents > actual_rwa_cents)

    p1 = facts["pillar1_min_bps"]
    min_cet1_bps = int(p1["cet1"])
    min_tier1_bps = int(p1["tier1"])
    min_total_bps = int(p1["total"])

    tier1_cents = cet1_cents + at1_cents
    total_cents = tier1_cents + tier2_cents

    cet1_ratio_bps = (cet1_cents * BPS_DENOM) // effective_rwa_cents
    tier1_ratio_bps = (tier1_cents * BPS_DENOM) // effective_rwa_cents
    total_ratio_bps = (total_cents * BPS_DENOM) // effective_rwa_cents

    cet1_min_compliant = cet1_cents * BPS_DENOM >= min_cet1_bps * effective_rwa_cents
    tier1_min_compliant = tier1_cents * BPS_DENOM >= min_tier1_bps * effective_rwa_cents
    total_min_compliant = total_cents * BPS_DENOM >= min_total_bps * effective_rwa_cents
    pillar1_compliant = cet1_min_compliant and tier1_min_compliant and total_min_compliant

    ccob_tenth_bps = _ccob_tenth_bps(assessment_date, facts)
    buffer_phase_in_pct = _buffer_phase_in_pct(assessment_date, facts)
    ccyb_cap_tenth_bps = _ccyb_cap_tenth_bps(assessment_date, facts)
    effective_ccyb_tenth_bps = min(raw_ccyb_tenth_bps, ccyb_cap_tenth_bps)
    effective_ccyb_bps = effective_ccyb_tenth_bps // 10
    ccyb_capped = ccob_in_force and (raw_ccyb_tenth_bps > ccyb_cap_tenth_bps)

    hla_map = facts["hla_buckets_bps"]
    gsib_hla_bps = int(hla_map[gsib_bucket])
    dsib_hla_bps = int(hla_map[dsib_bucket])
    effective_hla_tenth_bps = (max(gsib_hla_bps, dsib_hla_bps) * buffer_phase_in_pct) // 10
    effective_hla_bps = effective_hla_tenth_bps // 10
    if effective_hla_tenth_bps == 0:
        hla_source = "none"
    elif gsib_hla_bps >= dsib_hla_bps:
        hla_source = "gsib"
    else:
        hla_source = "dsib"

    buffer_level_tenth_bps = ccob_tenth_bps + effective_ccyb_tenth_bps + effective_hla_tenth_bps
    buffer_level_bps = buffer_level_tenth_bps // 10
    total_cet1_target_tenth_bps = min_cet1_bps * 10 + buffer_level_tenth_bps

    avail_cet1 = max(0, cet1_cents * TENTH_BPS_SCALE - min_cet1_bps * 10 * effective_rwa_cents)
    avail_tier1 = max(0, tier1_cents * TENTH_BPS_SCALE - min_tier1_bps * 10 * effective_rwa_cents)
    avail_total = max(0, total_cents * TENTH_BPS_SCALE - min_total_bps * 10 * effective_rwa_cents)
    net_cet1_num = min(avail_cet1, avail_tier1, avail_total)
    net_cet1_ratio_tenth_bps = net_cet1_num // effective_rwa_cents
    net_cet1_ratio_bps = net_cet1_ratio_tenth_bps // 10

    buffer_threshold_num = buffer_level_tenth_bps * effective_rwa_cents
    if not pillar1_compliant:
        distribution_band = "pillar1_breach"
    elif buffer_level_tenth_bps == 0 or net_cet1_num > buffer_threshold_num:
        distribution_band = "above_buffer_level"
    elif 4 * net_cet1_num > 3 * buffer_threshold_num:
        distribution_band = "quartile_4"
    elif 4 * net_cet1_num > 2 * buffer_threshold_num:
        distribution_band = "quartile_3"
    elif 4 * net_cet1_num > buffer_threshold_num:
        distribution_band = "quartile_2"
    else:
        distribution_band = "quartile_1"

    table_1aa = facts["table_1aa_max_distribution_pct"]
    max_distribution_pct = int(table_1aa[distribution_band])
    buffer_compliant = pillar1_compliant and (buffer_level_tenth_bps == 0 or net_cet1_num > buffer_threshold_num)
    distribution_restricted = max_distribution_pct < 100
    max_distributable_amount_cents = (distributable_profit_cents * max_distribution_pct) // 100
    overall_compliant = pillar1_compliant and buffer_compliant

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "assessment_date": assessment_date,
        "regime": regime,
        "s3b_in_force": s3b_in_force,
        "ccob_in_force": ccob_in_force,
        "output_floor_in_force": output_floor_in_force,
        "output_floor_applied": output_floor_applied,
        "output_floor_bps": output_floor_bps,
        "floored_rwa_cents": floored_rwa_cents,
        "effective_rwa_cents": effective_rwa_cents,
        "output_floor_binding": output_floor_binding,
        "tier1_capital_cents": tier1_cents,
        "total_capital_cents": total_cents,
        "min_cet1_bps": min_cet1_bps,
        "min_tier1_bps": min_tier1_bps,
        "min_total_bps": min_total_bps,
        "cet1_ratio_bps": cet1_ratio_bps,
        "tier1_ratio_bps": tier1_ratio_bps,
        "total_ratio_bps": total_ratio_bps,
        "cet1_min_compliant": cet1_min_compliant,
        "tier1_min_compliant": tier1_min_compliant,
        "total_min_compliant": total_min_compliant,
        "pillar1_compliant": pillar1_compliant,
        "ccob_tenth_bps": ccob_tenth_bps,
        "buffer_phase_in_pct": buffer_phase_in_pct,
        "ccyb_cap_tenth_bps": ccyb_cap_tenth_bps,
        "effective_ccyb_tenth_bps": effective_ccyb_tenth_bps,
        "effective_ccyb_bps": effective_ccyb_bps,
        "ccyb_capped": ccyb_capped,
        "gsib_hla_bps": gsib_hla_bps,
        "dsib_hla_bps": dsib_hla_bps,
        "effective_hla_tenth_bps": effective_hla_tenth_bps,
        "effective_hla_bps": effective_hla_bps,
        "hla_source": hla_source,
        "buffer_level_tenth_bps": buffer_level_tenth_bps,
        "buffer_level_bps": buffer_level_bps,
        "total_cet1_target_tenth_bps": total_cet1_target_tenth_bps,
        "net_cet1_ratio_tenth_bps": net_cet1_ratio_tenth_bps,
        "net_cet1_ratio_bps": net_cet1_ratio_bps,
        "distribution_band": distribution_band,
        "max_distribution_pct": max_distribution_pct,
        "distribution_restricted": distribution_restricted,
        "max_distributable_amount_cents": max_distributable_amount_cents,
        "buffer_compliant": buffer_compliant,
        "overall_compliant": overall_compliant,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS: dict[str, Any] = {
    "hk_cap155l_basel_capital_eval": handle_hk_cap155l_basel_capital_eval,
}
