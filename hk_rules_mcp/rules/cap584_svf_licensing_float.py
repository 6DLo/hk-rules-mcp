"""Clean-room Cap. 584 SVF licensing, float safeguarding & HKMA AML/CFT CDD caps evaluator (?packs=securities)."""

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
FACT_FILE = "facts/cap584_svf_licensing_float.json"
GUIDELINE_FACT_FILE = "facts/hkma_svf_aml_guideline.json"
RULE_ID = "hkma.cap584.svf_licensing_float"
VERIFICATION_TIER = "tier2_boundary_swept"
STATUTORY_CUTOFFS: dict[str, str] = {
    "cap584_svf_licensing_commencement": "2016-11-13",
}

SVF_TYPES: tuple[str, ...] = (
    "reloadable_device",
    "reloadable_network",
    "non_reloadable_multi_tx",
)
MAX_AMOUNT_CENTS = 10**15
MIN_YEAR = 1900
MAX_YEAR = 2100
BPS_DENOMINATOR = 10_000

STATUTORY_BASIS = (
    "Cap. 584 ss. 2A(4)-(5), 8B, Sch. 3, Sch. 8 ss. 4-5 (aggregate float <= HK$1M across issuer's "
    "limited-group/premises facilities; distinct from Cap. 656 stablecoin FRS rules); "
    "HKMA SVF AML/CFT Guideline (non-statutory; licensed/non-exempt SVFs only)"
)

CDD_SCOPE_NOTE = (
    "HKMA SVF AML/CFT Guideline CDD exemption caps apply only to licensed/non-exempt SVFs "
    "for domestic goods/services with no P2P transfer, cash withdrawal, virtual-asset transfer, "
    "or unidentifiable cross-border funding."
)

_PROPERTIES: dict[str, Any] = {
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": "Assessment date in YYYY-MM-DD format (1900-01-01 to 2100-12-31; Cap. 584 SVF licensing eff. 2016-11-13).",
    },
    "is_single_purpose": {
        "type": "boolean",
        "default": False,
        "description": "True if the facility is a single-purpose SVF excluded from Cap. 584 under s. 2A(4)-(5) (no float cap; HKMA SVF CDD guideline not applicable).",
    },
    "is_limited_network": {
        "type": "boolean",
        "default": False,
        "description": "True if the facility qualifies as a limited-network / limited-group-of-providers SVF under Cap. 584 Sch. 8 s. 4 (still subject to aggregate float <= HK$1,000,000 across the issuer's facilities).",
    },
    "is_sch8_limited_float_eligible": {
        "type": "boolean",
        "default": False,
        "description": "True if the facility meets the qualifying certain-premises / limited-pool scope under Cap. 584 Sch. 8 s. 5 (subject to aggregate float <= HK$1,000,000 across the issuer's facilities).",
    },
    "total_float_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Aggregate stored value float in integer HK cents (1 HKD = 100), including across multiple Sch. 8 ss. 4-5 facilities issued by the same issuer.",
    },
    "safeguarded_float_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Total safeguarded float held in compliant arrangements in integer HK cents (must meet 100% safeguarding ratio when licensed).",
    },
    "paid_up_capital_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Paid-up share capital in integer HK cents (Schedule 3 minimum HK$25,000,000 when licensed).",
    },
    "svf_type": {
        "type": "string",
        "enum": list(SVF_TYPES),
        "default": "reloadable_device",
        "description": (
            "SVF product category for non-statutory HKMA AML/CFT Guideline CDD exemption caps "
            "(reloadable_device, reloadable_network, or non_reloadable_multi_tx). "
            "Assumes domestic-only goods/services and no P2P transfer, cash withdrawal, virtual-asset transfer, "
            "or unidentifiable cross-border funding; evaluated only for licensed/non-exempt SVFs."
        ),
    },
    "max_stored_value_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Maximum stored value limit per facility in integer HK cents (HK$3,000 cap for reloadable; HK$8,000 cap for non_reloadable_multi_tx).",
    },
    "annual_tx_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Annual transaction aggregate in integer HK cents (HK$25,000 CDD exemption cap applies to reloadable_network).",
    },
    "single_tx_purchase_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Single-transaction aggregate purchase value in integer HK cents (HK$25,000 CDD trigger applies to non_reloadable_multi_tx).",
    },
}

_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap584_svf_eval",
        "description": (
            "Evaluates Hong Kong Cap. 584 Stored Value Facility (SVF) licensing (eff. 2016-11-13; distinct from "
            "Cap. 656 stablecoin FRS rules) and non-statutory HKMA SVF AML/CFT Guideline CDD exemption caps in exact integer HK cents: "
            "s. 2A(4)-(5) single-purpose exclusion; Sch. 8 ss. 4-5 limited-network and certain-premises exemptions "
            "(both capped at <= HK$1,000,000 aggregate float across the issuer's facilities); "
            "Schedule 3 HK$25,000,000 minimum paid-up share capital and 100% float safeguarding shortfall; "
            "and HK$3,000 / HK$8,000 / HK$25,000 CDD exemption thresholds for licensed/non-exempt domestic-only SVFs "
            "(no P2P, cash withdrawal, virtual-asset transfer, or unidentifiable cross-border funding)."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["assessment_date"],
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


def handle_hk_cap584_svf_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused fields instead of passing null.")

    assessment_date = _strict_date_iso(arguments, "assessment_date")
    is_single_purpose = req_bool(arguments, "is_single_purpose", default=False)
    is_limited_network = req_bool(arguments, "is_limited_network", default=False)
    is_sch8_eligible = req_bool(arguments, "is_sch8_limited_float_eligible", default=False)
    total_float_cents = req_int(arguments, "total_float_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    safeguarded_float_cents = req_int(arguments, "safeguarded_float_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    paid_up_capital_cents = req_int(arguments, "paid_up_capital_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    svf_type = req_enum(arguments, "svf_type", SVF_TYPES, default="reloadable_device")
    max_stored_value_cents = req_int(arguments, "max_stored_value_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    annual_tx_cents = req_int(arguments, "annual_tx_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    single_tx_purchase_cents = req_int(arguments, "single_tx_purchase_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)

    facts = load_fact_json(FACT_FILE)
    guideline_facts = load_fact_json(GUIDELINE_FACT_FILE)
    effective_date: str = facts["effective_date"]
    sch8_max_cents: int = facts["sch8_limited_float_max_cents"]
    sch3_min_capital_cents: int = facts["sch3_min_paid_up_capital_cents"]
    safeguarding_ratio_bps: int = facts["float_safeguarding_ratio_bps"]
    caps: dict[str, int | None] = guideline_facts["cdd_exemption_caps"][svf_type]

    stored_cap_cents = caps["max_stored_value_cents"]
    annual_cap_cents = caps["annual_tx_cap_cents"]
    single_tx_cap_cents = caps["single_tx_purchase_cap_cents"]
    provenance = [fact_pin_for(FACT_FILE), fact_pin_for(GUIDELINE_FACT_FILE)]

    in_force = assessment_date >= effective_date

    if not in_force:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "verification_tier": VERIFICATION_TIER,
            "regime_applied": "pre_cap584_licensing_regime",
            "statutory_basis": STATUTORY_BASIS,
            "assessment_date": assessment_date,
            "effective_date": effective_date,
            "in_force": False,
            "svf_type": svf_type,
            "is_exempt": True,
            "exemption_reason": "pre_commencement",
            "exemption_reasons": ["pre_commencement"],
            "limited_network_exempt": False,
            "sch8_limited_float_exempt": False,
            "sch8_limited_float_max_cents": sch8_max_cents,
            "license_required": False,
            "capital_floor_cents": 0,
            "capital_compliant": True,
            "capital_shortfall_cents": 0,
            "float_safeguarding_ratio_bps": 0,
            "required_safeguarded_cents": 0,
            "float_safeguarding_compliant": True,
            "float_safeguarding_shortfall_cents": 0,
            "cdd_applicable": False,
            "cdd_stored_value_cap_cents": stored_cap_cents,
            "cdd_annual_tx_cap_cents": annual_cap_cents,
            "cdd_single_tx_purchase_cap_cents": single_tx_cap_cents,
            "cdd_exemption_eligible": None,
            "cdd_required": False,
            "cdd_trigger_reasons": [],
            "cdd_scope_note": CDD_SCOPE_NOTE,
            "overall_compliant": True,
            "lean_theorems": [],
            "fact_provenance": provenance,
        }

    # Cap. 584 Sch. 8 ss. 4-5 cap aggregate float at <= HK$1,000,000 across the issuer's facilities.
    within_sch8_float_cap = total_float_cents <= sch8_max_cents
    limited_network_exempt = is_limited_network and within_sch8_float_cap
    sch8_limited_float_exempt = is_sch8_eligible and within_sch8_float_cap

    exemption_reasons: list[str] = []
    if is_single_purpose:
        exemption_reasons.append("single_purpose")
    if limited_network_exempt:
        exemption_reasons.append("limited_network")
    if sch8_limited_float_exempt:
        exemption_reasons.append("sch8_limited_float")

    is_exempt = len(exemption_reasons) > 0
    exemption_reason = exemption_reasons[0] if is_exempt else "none"
    license_required = not is_exempt

    if license_required:
        capital_floor_cents = sch3_min_capital_cents
        capital_compliant = paid_up_capital_cents >= sch3_min_capital_cents
        capital_shortfall_cents = 0 if capital_compliant else (sch3_min_capital_cents - paid_up_capital_cents)
        required_safeguarded_cents = (total_float_cents * safeguarding_ratio_bps) // BPS_DENOMINATOR
        float_safeguarding_compliant = safeguarded_float_cents >= required_safeguarded_cents
        float_safeguarding_shortfall_cents = (
            0 if float_safeguarding_compliant else (required_safeguarded_cents - safeguarded_float_cents)
        )
        applied_safeguarding_ratio_bps = safeguarding_ratio_bps
        cdd_applicable = True
        cdd_trigger_reasons: list[str] = []
        if stored_cap_cents is not None and max_stored_value_cents > stored_cap_cents:
            cdd_trigger_reasons.append("stored_value_exceeds_cap")
        if annual_cap_cents is not None and annual_tx_cents > annual_cap_cents:
            cdd_trigger_reasons.append("annual_tx_exceeds_cap")
        if single_tx_cap_cents is not None and single_tx_purchase_cents > single_tx_cap_cents:
            cdd_trigger_reasons.append("single_tx_purchase_exceeds_cap")
        cdd_exemption_eligible: bool | None = len(cdd_trigger_reasons) == 0
        cdd_required = not cdd_exemption_eligible
    else:
        # Excluded (s. 2A(4)-(5)) and exempt (Sch. 8 ss. 4-5) facilities are outside SVF licensing and HKMA SVF CDD guideline.
        capital_floor_cents = 0
        capital_compliant = True
        capital_shortfall_cents = 0
        required_safeguarded_cents = 0
        float_safeguarding_compliant = True
        float_safeguarding_shortfall_cents = 0
        applied_safeguarding_ratio_bps = 0
        cdd_applicable = False
        cdd_trigger_reasons = []
        cdd_exemption_eligible = None
        cdd_required = False

    overall_compliant = is_exempt or (capital_compliant and float_safeguarding_compliant)

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime_applied": "cap584_svf_regime_2016",
        "statutory_basis": STATUTORY_BASIS,
        "assessment_date": assessment_date,
        "effective_date": effective_date,
        "in_force": True,
        "svf_type": svf_type,
        "is_exempt": is_exempt,
        "exemption_reason": exemption_reason,
        "exemption_reasons": exemption_reasons,
        "limited_network_exempt": limited_network_exempt,
        "sch8_limited_float_exempt": sch8_limited_float_exempt,
        "sch8_limited_float_max_cents": sch8_max_cents,
        "license_required": license_required,
        "capital_floor_cents": capital_floor_cents,
        "capital_compliant": capital_compliant,
        "capital_shortfall_cents": capital_shortfall_cents,
        "float_safeguarding_ratio_bps": applied_safeguarding_ratio_bps,
        "required_safeguarded_cents": required_safeguarded_cents,
        "float_safeguarding_compliant": float_safeguarding_compliant,
        "float_safeguarding_shortfall_cents": float_safeguarding_shortfall_cents,
        "cdd_applicable": cdd_applicable,
        "cdd_stored_value_cap_cents": stored_cap_cents,
        "cdd_annual_tx_cap_cents": annual_cap_cents,
        "cdd_single_tx_purchase_cap_cents": single_tx_cap_cents,
        "cdd_exemption_eligible": cdd_exemption_eligible,
        "cdd_required": cdd_required,
        "cdd_trigger_reasons": cdd_trigger_reasons,
        "cdd_scope_note": CDD_SCOPE_NOTE,
        "overall_compliant": overall_compliant,
        "lean_theorems": [],
        "fact_provenance": provenance,
    }


HANDLERS = {"hk_cap584_svf_eval": handle_hk_cap584_svf_eval}
