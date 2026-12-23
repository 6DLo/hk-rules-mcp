"""Clean-room HK Stablecoins Ordinance (Cap. 656, eff. 2025-08-01) FRS evaluator (?packs=securities)."""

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
FACT_FILE = "facts/cap656_stablecoin_frs.json"
RULE_ID = "hkma.cap656.stablecoin_frs_gates"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap656.StablecoinFrs.cap656_commencement_and_s5_extraterritorial_hkd_trigger",
    "HKRules.Rules.Cap656.StablecoinFrs.cap656_non_ai_capital_gate",
    "HKRules.Rules.Cap656.StablecoinFrs.cap656_reserve_includes_frozen_tokens",
    "HKRules.Rules.Cap656.StablecoinFrs.cap656_zero_interest_invariant",
    "HKRules.Rules.Cap656.StablecoinFrs.cap656_redemption_par_and_t1_gate",
    "HKRules.Rules.Cap656.StablecoinFrs.cap656_retail_offer_requires_hkma_license",
    "HKRules.Rules.Cap656.StablecoinFrs.cap656_penalty_ceilings_exact",
    "HKRules.Rules.Cap656.StablecoinFrs.cap656_capital_and_reserve_monotonic",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap656_stablecoin_frs_commencement": "2025-08-01",
}

INVESTOR_CLASSES: tuple[str, ...] = ("retail", "cap571_professional_investor")
MAX_AMOUNT_CENTS = 10**15
MAX_DAYS = 3650
MAX_BPS = 100_000
MIN_YEAR = 1900
MAX_YEAR = 2100

_PROPERTIES: dict[str, Any] = {
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": "Assessment date in YYYY-MM-DD format (1900-01-01 to 2100-12-31; Cap. 656 commences 2025-08-01).",
    },
    "issued_in_hk": {
        "type": "boolean",
        "description": "True if the specified fiat-referenced stablecoin (FRS) is issued in Hong Kong in the course of business.",
    },
    "references_hkd": {
        "type": "boolean",
        "description": "True if the FRS purports to maintain a stable value wholly or partly by reference to HKD (s. 5 extraterritorial trigger).",
    },
    "is_authorized_institution": {
        "type": "boolean",
        "default": False,
        "description": "True if the issuer is a Cap. 155 Authorized Institution (licensed bank), exempt from the HK$25M capital floor.",
    },
    "paid_up_capital_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Paid-up share capital in integer HK cents (1 HKD = 100).",
    },
    "approved_resources_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "MA-approved financial resources / freely convertible currency equivalent in integer HK cents.",
    },
    "reserve_market_value_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Market value of high-quality liquid reserve pool in integer HK cents.",
    },
    "circulating_active_par_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Par value of circulating active (unfrozen) FRS tokens in integer HK cents.",
    },
    "frozen_par_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Par value of frozen or blacklisted FRS tokens in integer HK cents (must be included in 100% reserve backing).",
    },
    "reserve_in_segregated_trust": {
        "type": "boolean",
        "default": True,
        "description": "True if reserve assets are held in segregated trust/custody arrangements compliant with Sch. 2 s. 5.",
    },
    "redemption_settlement_business_days": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_DAYS,
        "default": 1,
        "description": "Settlement timeline in business days for valid par redemption requests (statutory ceiling: T+1).",
    },
    "ma_approved_redemption_extension": {
        "type": "boolean",
        "default": False,
        "description": "True if the Monetary Authority has approved a redemption settlement timeline beyond 1 business day.",
    },
    "redemption_at_par": {
        "type": "boolean",
        "default": True,
        "description": "True if valid redemption requests settle at full par value without unlawful discount.",
    },
    "holder_yield_bps": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_BPS,
        "default": 0,
        "description": "Interest or income-linked yield paid to FRS holders in basis points (must be 0 bps for licensee compliance).",
    },
    "is_permitted_offeror": {
        "type": "boolean",
        "default": True,
        "description": "True if the offeror is a permitted offeror under s. 9 / L.N. 126 of 2025.",
    },
    "is_hkma_licensed_frs": {
        "type": "boolean",
        "default": False,
        "description": "True if the FRS is issued by an HKMA-licensed FRS issuer under Cap. 656.",
    },
    "is_ma_exempt": {
        "type": "boolean",
        "default": False,
        "description": "True if the issuer/activity holds a Monetary Authority exemption under Cap. 656.",
    },
    "investor_class": {
        "type": "string",
        "enum": list(INVESTOR_CLASSES),
        "default": "retail",
        "description": "Target investor class in Hong Kong: retail or cap571_professional_investor.",
    },
    "unauthorized_advertising": {
        "type": "boolean",
        "default": False,
        "description": "True if unauthorized FRS advertising is published in contravention of s. 10.",
    },
    "continuing_offence_days": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_DAYS,
        "default": 0,
        "description": "Number of continuing-offence days for ss. 8-9 daily fine ceiling calculation.",
    },
}

_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_stablecoin_frs_eval",
        "description": (
            "Evaluates Hong Kong Stablecoins Ordinance (Cap. 656, effective 2025-08-01; L.N. 126 of 2025) "
            "fiat-referenced stablecoin (FRS) gates in exact integer cents: s. 5 extraterritorial HKD trigger, "
            "Sch. 2 s. 4 HK$25M non-bank paid-up share capital floor (Cap. 155 AI exemption), Sch. 2 s. 5 100% "
            "segregated liquid reserve backing inclusive of frozen/blacklisted tokens, Sch. 2 s. 6 par "
            "redemption (T+1 per HKMA Guideline) and Sch. 2 s. 15 0 bps zero-interest ban, s. 9 retail vs "
            "Cap. 571/571D Professional Investor offering gates, and ss. 8-10 criminal penalty ceilings."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["assessment_date", "issued_in_hk", "references_hkd"],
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


def handle_hk_stablecoin_frs_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused fields instead of passing null.")

    assessment_date = _strict_date_iso(arguments, "assessment_date")
    issued_in_hk = req_bool(arguments, "issued_in_hk", default=False)
    if "issued_in_hk" not in arguments:
        raise ValueError("Missing required boolean field 'issued_in_hk'.")
    references_hkd = req_bool(arguments, "references_hkd", default=False)
    if "references_hkd" not in arguments:
        raise ValueError("Missing required boolean field 'references_hkd'.")

    is_ai = req_bool(arguments, "is_authorized_institution", default=False)
    paid_up_cents = req_int(arguments, "paid_up_capital_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    approved_res_cents = req_int(arguments, "approved_resources_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    reserve_mv_cents = req_int(arguments, "reserve_market_value_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    active_par_cents = req_int(arguments, "circulating_active_par_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    frozen_par_cents = req_int(arguments, "frozen_par_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    segregated_trust = req_bool(arguments, "reserve_in_segregated_trust", default=True)
    redemption_days = req_int(arguments, "redemption_settlement_business_days", default=1, min_val=0, max_val=MAX_DAYS)
    ma_ext = req_bool(arguments, "ma_approved_redemption_extension", default=False)
    redemption_at_par = req_bool(arguments, "redemption_at_par", default=True)
    holder_yield_bps = req_int(arguments, "holder_yield_bps", default=0, min_val=0, max_val=MAX_BPS)
    is_permitted_offeror = req_bool(arguments, "is_permitted_offeror", default=True)
    is_licensed = req_bool(arguments, "is_hkma_licensed_frs", default=False)
    is_ma_exempt = req_bool(arguments, "is_ma_exempt", default=False)
    investor_class = req_enum(arguments, "investor_class", INVESTOR_CLASSES, default="retail")
    unauthorized_adv = req_bool(arguments, "unauthorized_advertising", default=False)
    continuing_days = req_int(arguments, "continuing_offence_days", default=0, min_val=0, max_val=MAX_DAYS)

    facts = load_fact_json(FACT_FILE)
    penalties = facts["penalties"]

    in_force = assessment_date >= facts["commencement_date"]
    hkma_license_required = in_force and (issued_in_hk or references_hkd)
    s5_extraterritorial_hkd_trigger = in_force and (not issued_in_hk) and references_hkd

    non_ai_floor = facts["min_paid_up_capital_non_ai_cents"]
    required_capital_floor_cents = 0 if is_ai else non_ai_floor
    total_capital_cents = paid_up_cents + approved_res_cents
    capital_compliant = is_ai or (total_capital_cents >= non_ai_floor)
    capital_shortfall_cents = 0 if capital_compliant else (non_ai_floor - total_capital_cents)

    total_par_outstanding_cents = active_par_cents + frozen_par_cents
    reserve_amount_sufficient = reserve_mv_cents >= total_par_outstanding_cents
    reserve_active_only_sufficient = reserve_mv_cents >= active_par_cents
    reserve_frozen_trap_triggered = (
        frozen_par_cents > 0 and reserve_active_only_sufficient and (not reserve_amount_sufficient)
    )
    reserve_shortfall_cents = (
        0 if reserve_amount_sufficient else (total_par_outstanding_cents - reserve_mv_cents)
    )
    reserve_compliant = segregated_trust and reserve_amount_sufficient

    max_days = facts["max_redemption_business_days"]
    redemption_timely = redemption_days <= max_days or ma_ext
    redemption_compliant = redemption_at_par and redemption_timely
    zero_interest_compliant = holder_yield_bps == facts["max_holder_yield_bps"]

    licensee_compliant = (
        capital_compliant and reserve_compliant and redemption_compliant and zero_interest_compliant
    )

    is_licensed_or_exempt = is_licensed or is_ma_exempt
    if not in_force:
        offering_lawful = True
        offering_gate_reason = "pre_commencement"
    elif investor_class == "retail":
        offering_lawful = is_permitted_offeror and is_licensed_or_exempt
        if offering_lawful:
            offering_gate_reason = "retail_permitted_licensed"
        elif not is_permitted_offeror:
            offering_gate_reason = "unpermitted_offeror"
        else:
            offering_gate_reason = "retail_unlicensed_frs_prohibited"
    else:
        offering_lawful = is_permitted_offeror
        if not is_permitted_offeror:
            offering_gate_reason = "unpermitted_offeror"
        elif is_licensed_or_exempt:
            offering_gate_reason = "pi_permitted_licensed"
        else:
            offering_gate_reason = "pi_permitted_unlicensed_frs"

    unlicensed_issuance_offence = hkma_license_required and (not is_licensed_or_exempt)
    unauthorized_offer_offence = in_force and (not offering_lawful)
    principal_offence_exposed = unlicensed_issuance_offence or unauthorized_offer_offence
    advertising_offence_exposed = in_force and unauthorized_adv

    if principal_offence_exposed:
        max_summary_fine_cents = penalties["summary_max_fine_cents"] + continuing_days * penalties["summary_daily_fine_cents"]
        max_summary_imprisonment_months = penalties["summary_max_imprisonment_months"]
        max_indictment_fine_cents = (
            penalties["indictment_max_fine_cents"] + continuing_days * penalties["indictment_daily_fine_cents"]
        )
        max_indictment_imprisonment_months = penalties["indictment_max_imprisonment_months"]
    else:
        max_summary_fine_cents = 0
        max_summary_imprisonment_months = 0
        max_indictment_fine_cents = 0
        max_indictment_imprisonment_months = 0

    if advertising_offence_exposed:
        max_advertising_fine_cents = penalties["advertising_level5_max_fine_cents"]
        max_advertising_imprisonment_months = penalties["advertising_max_imprisonment_months"]
    else:
        max_advertising_fine_cents = 0
        max_advertising_imprisonment_months = 0

    overall_compliant = (not in_force) or (
        (not unlicensed_issuance_offence)
        and offering_lawful
        and (not advertising_offence_exposed)
        and ((not is_licensed) or licensee_compliant)
    )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "assessment_date": assessment_date,
        "in_force": in_force,
        "hkma_license_required": hkma_license_required,
        "s5_extraterritorial_hkd_trigger": s5_extraterritorial_hkd_trigger,
        "required_capital_floor_cents": required_capital_floor_cents,
        "total_capital_cents": total_capital_cents,
        "capital_compliant": capital_compliant,
        "capital_shortfall_cents": capital_shortfall_cents,
        "total_par_outstanding_cents": total_par_outstanding_cents,
        "reserve_amount_sufficient": reserve_amount_sufficient,
        "reserve_active_only_sufficient": reserve_active_only_sufficient,
        "reserve_frozen_trap_triggered": reserve_frozen_trap_triggered,
        "reserve_shortfall_cents": reserve_shortfall_cents,
        "reserve_compliant": reserve_compliant,
        "redemption_timely": redemption_timely,
        "redemption_compliant": redemption_compliant,
        "zero_interest_compliant": zero_interest_compliant,
        "licensee_compliant": licensee_compliant,
        "investor_class": investor_class,
        "offering_lawful": offering_lawful,
        "offering_gate_reason": offering_gate_reason,
        "unlicensed_issuance_offence": unlicensed_issuance_offence,
        "unauthorized_offer_offence": unauthorized_offer_offence,
        "principal_offence_exposed": principal_offence_exposed,
        "advertising_offence_exposed": advertising_offence_exposed,
        "max_summary_fine_cents": max_summary_fine_cents,
        "max_summary_imprisonment_months": max_summary_imprisonment_months,
        "max_indictment_fine_cents": max_indictment_fine_cents,
        "max_indictment_imprisonment_months": max_indictment_imprisonment_months,
        "max_advertising_fine_cents": max_advertising_fine_cents,
        "max_advertising_imprisonment_months": max_advertising_imprisonment_months,
        "overall_compliant": overall_compliant,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {"hk_stablecoin_frs_eval": handle_hk_stablecoin_frs_eval}
