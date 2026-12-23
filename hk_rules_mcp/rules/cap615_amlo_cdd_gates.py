"""Anti-Money Laundering and Counter-Terrorist Financing Ordinance (Cap. 615) Schedule 2 & Part 5B Gates (?packs=securities)."""

from __future__ import annotations

import datetime as dt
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
FACT_FILE = "facts/cap615_amlo_cdd_gates.json"
RULE_ID = "amlo.cap615.sch2_cdd_and_va_gates"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap615.AmloCddGates.cap615_ubo_strict_gt_2500_bps",
    "HKRules.Rules.Cap615.AmloCddGates.cap615_ubo_verification_evidence",
    "HKRules.Rules.Cap615.AmloCddGates.cap615_occasional_and_travel_rule_floors",
    "HKRules.Rules.Cap615.AmloCddGates.cap615_occasional_cdd_thresholds",
    "HKRules.Rules.Cap615.AmloCddGates.cap615_former_pep_relief_cutoff_20230601",
    "HKRules.Rules.Cap615.AmloCddGates.cap615_occasional_no_pep_approval",
    "HKRules.Rules.Cap615.AmloCddGates.cap615_digital_id_s9_cutoff_20230601",
    "HKRules.Rules.Cap615.AmloCddGates.cap615_retention_years_floor_five",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap615_dnfbp_tcsp_commencement": "2018-03-01",
    "cap615_vatp_pep_amendment_2022": "2023-06-01",
    "cap656_stablecoin_amlo_consequential": "2025-08-01",
}

BPS_DENOMINATOR = 10_000
MAX_EQUITY_HOLDERS = 32
MAX_SAFE_CENTS = 10**15
MAX_AUTHORITY_RETENTION_YEARS = 100

MIN_DATE = dt.date(2018, 3, 1)
CUTOFF_2023_06_01 = dt.date(2023, 6, 1)
CUTOFF_2024_05_31 = dt.date(2024, 5, 31)
CUTOFF_2025_08_01 = dt.date(2025, 8, 1)
CUTOFF_2026_11_20 = dt.date(2026, 11, 20)

REGULATORY_OVERLAYS = ("enacted_only", "va_bill_20261120_preview")
INSTITUTION_TYPES = (
    "hkma_ai",
    "sfc_lc",
    "sfc_vatp",
    "customs_mso",
    "cr_tcsp",
    "hkma_svf",
    "unlicensed_entity",
)
CUSTOMER_TYPES = ("individual", "corporation", "trust")
PEP_CATEGORIES = (
    "none",
    "non_hk_pep",
    "former_non_hk_pep",
    "hk_domestic_pep",
    "intl_org_pep",
    "former_hk_or_intl_pep",
)
ONBOARDING_CHANNELS = ("in_person", "remote_recognized_digital_id", "remote_unrecognized_id")
TRANSACTION_KINDS = ("account_relationship", "standard_occasional", "wire_transfer", "va_transfer")
VA_SERVICE_ACTIVITIES = (
    "none",
    "vatp_exchange",
    "va_dealing_otc",
    "va_custody",
    "va_advisory",
    "va_management",
)

ALLOWED_INPUT_KEYS: frozenset[str] = frozenset(
    {
        "assessment_date",
        "regulatory_overlay",
        "institution_type",
        "customer_type",
        "equity_holders_bps",
        "controlling_natural_person_count",
        "beneficial_owners_verified",
        "has_senior_managing_official_verified",
        "pep_category",
        "pep_residual_risk_high",
        "onboarding_channel",
        "transaction_kind",
        "transaction_amount_cents",
        "is_occasional_transaction",
        "va_service_activity",
        "authority_written_retention_years",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap615_amlo_eval",
        "description": (
            "Evaluates Hong Kong Anti-Money Laundering and Counter-Terrorist Financing Ordinance "
            "(Cap. 615) Schedule 2 CDD and Part 5B virtual asset licensing gates across 2018-03-01, "
            "2023-06-01 (Ord. No. 15 of 2022 VATP, s. 13A VA transfers, former-PEP s. 10(3) "
            "risk-based relief, and s. 9 recognized digital ID), and 2025-08-01 regimes. Enforces the "
            "strict >25% (>2,500 bps) corporate UBO rule with senior managing official fallback, "
            "HK$120,000 general occasional CDD threshold (HK$8,000 for wires and, from 2023-06-01, "
            "VA transfers and other licensed VAS provider occasional transactions), 5-year s. 20 "
            "record-keeping floor, and opt-in Tier-2 step-down preview of the gazetted 2026-11-20 "
            "Virtual Asset Services Legislation (Amendment) Bill 2026. Separately reports "
            "transfer_information_level (none, basic or full). Both basic and full trigger the Travel Rule."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "assessment_date": {
                    "type": "string",
                    "description": "Assessment date in YYYY-MM-DD format (must be >= 2018-03-01).",
                },
                "regulatory_overlay": {
                    "type": "string",
                    "enum": list(REGULATORY_OVERLAYS),
                    "default": "enacted_only",
                    "description": (
                        "Select 'enacted_only' (Tier 3 Lean 4 proved) or 'va_bill_20261120_preview' "
                        "(steps verification_tier down to Tier 2 for the gazetted 2026-11-20 VA Bill)."
                    ),
                },
                "institution_type": {
                    "type": "string",
                    "enum": list(INSTITUTION_TYPES),
                    "default": "hkma_ai",
                    "description": "From 2023-06-01, sfc_vatp denotes a licensed VAS provider for Sch. 2 s. 3(1B).",
                },
                "customer_type": {
                    "type": "string",
                    "enum": list(CUSTOMER_TYPES),
                    "default": "corporation",
                },
                "equity_holders_bps": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 0, "maximum": BPS_DENOMINATOR},
                    "maxItems": MAX_EQUITY_HOLDERS,
                    "default": [],
                    "description": "Direct/indirect natural-person equity holdings in basis points (10000 = 100%).",
                },
                "controlling_natural_person_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_EQUITY_HOLDERS,
                    "default": 0,
                },
                "beneficial_owners_verified": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "Asserts that beneficial owners have been identified and verified. For 'corporation', "
                        "required when ubo_equity_qualifying_count > 0 or controlling_natural_person_count > 0; "
                        "otherwise falls back to has_senior_managing_official_verified. For 'trust', on/after "
                        "2023-06-01 (Ord. No. 15 of 2022) covers settlor, trustee, protector/enforcer, vested "
                        "beneficiaries (no 25% threshold), and ultimate controller; before 2023-06-01 applies "
                        "Sch. 2 s. 1(1)(c) as originally enacted (no statutory trustee limb and >25% "
                        "vested-capital-interest threshold for beneficiaries)."
                    ),
                },
                "has_senior_managing_official_verified": {
                    "type": "boolean",
                    "default": False,
                },
                "pep_category": {
                    "type": "string",
                    "enum": list(PEP_CATEGORIES),
                    "default": "none",
                },
                "pep_residual_risk_high": {
                    "type": ["boolean", "null"],
                    "description": (
                        "Result of the PEP risk assessment (true = high residual risk, false = assessed as "
                        "not high). Omitted or null means unassessed; for former_non_hk_pep on/after "
                        "2023-06-01 in a business relationship, unassessed fails closed to mandatory s. 10 EDD."
                    ),
                },
                "onboarding_channel": {
                    "type": "string",
                    "enum": list(ONBOARDING_CHANNELS),
                    "default": "in_person",
                },
                "transaction_kind": {
                    "type": "string",
                    "enum": list(TRANSACTION_KINDS),
                    "default": "account_relationship",
                    "description": (
                        "Transfer levels assume an ordering financial institution and a single covered wire or "
                        "s. 13A(1) VA transfer. Basic requires both parties' names and account numbers or unique "
                        "references. Full adds originator identification from HK$8,000. Non-transfers and VA "
                        "transfers before 2023-06-01 return none. "
                        "Do not use for s. 12(2) exempt wires (both institutions acting on their own behalf or "
                        "qualifying card payments) or s. 12(7) batches. The s. 12(6) domestic option to send only "
                        "the originator account/reference and supply further details within 3 business days of a "
                        "request is not modelled."
                    ),
                },
                "transaction_amount_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SAFE_CENTS,
                    "default": 0,
                },
                "is_occasional_transaction": {
                    "type": "boolean",
                    "description": (
                        "Defaults to true when transaction_kind is 'standard_occasional', and false otherwise. "
                        "Cannot be true for 'account_relationship' or false for 'standard_occasional'."
                    ),
                },
                "va_service_activity": {
                    "type": "string",
                    "enum": list(VA_SERVICE_ACTIVITIES),
                    "default": "none",
                },
                "authority_written_retention_years": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AUTHORITY_RETENTION_YEARS,
                    "default": 0,
                },
            },
            "required": ["assessment_date"],
        },
    }
]


def _req_opt_bool(arguments: dict[str, Any], key: str) -> bool | None:
    if key not in arguments or arguments[key] is None:
        return None
    val = arguments[key]
    if not isinstance(val, bool):
        raise ValueError(f"Field {key!r} must be a boolean or null.")
    return val


def _req_bps_list(arguments: dict[str, Any], key: str) -> list[int]:
    raw = arguments.get(key, [])
    if not isinstance(raw, list):
        raise ValueError(f"Field {key!r} must be an array of integers.")
    if len(raw) > MAX_EQUITY_HOLDERS:
        raise ValueError(f"Field {key!r} exceeds maxItems={MAX_EQUITY_HOLDERS}.")
    out: list[int] = []
    for idx, item in enumerate(raw):
        if isinstance(item, bool) or not isinstance(item, int):
            raise ValueError(f"Field '{key}[{idx}]' must be an exact integer.")
        if item < 0 or item > BPS_DENOMINATOR:
            raise ValueError(f"Field '{key}[{idx}]' must be in 0..{BPS_DENOMINATOR}.")
        out.append(item)
    if sum(out) > BPS_DENOMINATOR:
        raise ValueError(f"Sum of {key!r} cannot exceed {BPS_DENOMINATOR} bps (100%).")
    return out


def handle_hk_cap615_amlo_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    unknown = sorted(set(arguments.keys()) - ALLOWED_INPUT_KEYS)
    if unknown:
        raise ValueError(f"Unknown input field(s) for hk_cap615_amlo_eval: {', '.join(unknown)}")

    facts = load_fact_json(FACT_FILE)
    ubo_gt_bps = int(facts["ubo_corporate_strict_gt_bps"])
    std_occ_floor = facts["standard_occasional_cdd_floor_cents"]
    transfer_cdd_floor = facts["transfer_cdd_floor_cents"]
    vasp_occ_floor = facts["licensed_vas_provider_occasional_cdd_floor_cents"]
    full_info_floor = facts["full_transfer_information_floor_cents"]
    min_ret_floor = int(facts["min_record_retention_years"])
    vatp_cap = int(facts["sfc_vatp_min_paid_up_capital_cents"])
    bill_custodian_cap = int(facts["va_bill_2026_non_ai_custodian_paid_up_cents"])
    bill_other_va_cap = int(facts["va_bill_2026_non_ai_other_va_paid_up_cents"])
    vatp_window = int(facts["vatp_2023_transitional_window_days"])
    bill_window = int(facts["va_bill_2026_transitional_window_days"])
    s53zrd_fine = int(facts["s53zrd_indictment_max_fine_cents"])
    s53zrd_prison = int(facts["s53zrd_indictment_max_imprisonment_months"])

    assess_dt = req_iso_date(arguments.get("assessment_date"), "assessment_date")
    if assess_dt < MIN_DATE:
        raise ValueError("Field 'assessment_date' must be >= 2018-03-01.")

    regulatory_overlay = req_enum(arguments, "regulatory_overlay", REGULATORY_OVERLAYS, default="enacted_only")
    if regulatory_overlay == "va_bill_20261120_preview" and assess_dt < CUTOFF_2026_11_20:
        raise ValueError(
            "regulatory_overlay 'va_bill_20261120_preview' requires assessment_date >= 2026-11-20 (Bill gazettal date)."
        )

    institution_type = req_enum(arguments, "institution_type", INSTITUTION_TYPES, default="hkma_ai")
    customer_type = req_enum(arguments, "customer_type", CUSTOMER_TYPES, default="corporation")
    equity_holders_bps = _req_bps_list(arguments, "equity_holders_bps")
    if customer_type == "individual" and equity_holders_bps:
        raise ValueError("Field 'equity_holders_bps' must be empty when customer_type is 'individual'.")
    if customer_type == "trust" and equity_holders_bps:
        raise ValueError("Field 'equity_holders_bps' must be empty when customer_type is 'trust'.")

    controlling_cnt = req_int(
        arguments, "controlling_natural_person_count", default=0, min_val=0, max_val=MAX_EQUITY_HOLDERS
    )
    bo_verified = req_bool(arguments, "beneficial_owners_verified", default=False)
    smo_verified = req_bool(arguments, "has_senior_managing_official_verified", default=False)
    pep_category = req_enum(arguments, "pep_category", PEP_CATEGORIES, default="none")
    pep_high = _req_opt_bool(arguments, "pep_residual_risk_high")
    onboarding_channel = req_enum(arguments, "onboarding_channel", ONBOARDING_CHANNELS, default="in_person")
    tx_kind = req_enum(arguments, "transaction_kind", TRANSACTION_KINDS, default="account_relationship")
    tx_amount_cents = req_int(arguments, "transaction_amount_cents", default=0, min_val=0, max_val=MAX_SAFE_CENTS)
    is_occasional = req_bool(
        arguments,
        "is_occasional_transaction",
        default=(tx_kind == "standard_occasional"),
    )
    if tx_kind == "account_relationship" and is_occasional:
        raise ValueError("Field 'is_occasional_transaction' cannot be true when transaction_kind is 'account_relationship'.")
    if tx_kind == "standard_occasional" and not is_occasional:
        raise ValueError("Field 'is_occasional_transaction' cannot be false when transaction_kind is 'standard_occasional'.")
    va_activity = req_enum(arguments, "va_service_activity", VA_SERVICE_ACTIVITIES, default="none")
    ret_ext_years = req_int(
        arguments, "authority_written_retention_years", default=0, min_val=0, max_val=MAX_AUTHORITY_RETENTION_YEARS
    )

    post_2023 = assess_dt >= CUTOFF_2023_06_01
    if assess_dt >= CUTOFF_2025_08_01:
        base_regime = "amlo_2025_cap656_stablecoin"
    elif post_2023:
        base_regime = "amlo_2023_vatp_non_hk_pep"
    else:
        base_regime = "amlo_2018_dnfbp_tcsp"

    if customer_type == "individual":
        ubo_eq_cnt = 0
        ubo_smo_fallback = False
        ubo_satisfied = True
    elif customer_type == "corporation":
        ubo_eq_cnt = sum(1 for b in equity_holders_bps if b > ubo_gt_bps)
        ubo_smo_fallback = ubo_eq_cnt == 0 and controlling_cnt == 0
        ubo_satisfied = smo_verified if ubo_smo_fallback else bo_verified
    else:
        # Sch. 2 s. 1(1)(c) has no percentage threshold for trusts.
        ubo_eq_cnt = 0
        ubo_smo_fallback = False
        ubo_satisfied = bo_verified

    covered_transfer = tx_kind == "wire_transfer" or (post_2023 and tx_kind == "va_transfer")
    if covered_transfer:
        occ_floor_cents = transfer_cdd_floor
    elif post_2023 and institution_type == "sfc_vatp" and tx_kind == "standard_occasional":
        occ_floor_cents = vasp_occ_floor  # Sch. 2 s. 3(1B)
    else:
        occ_floor_cents = std_occ_floor

    full_cdd_triggered = (tx_amount_cents >= occ_floor_cents) if is_occasional else True

    # Sch. 2 ss. 12(3A), (5) and 13A(3)-(4) reduce the information below HK$8,000.
    transfer_information_level = "none"
    if covered_transfer:
        transfer_information_level = "full" if tx_amount_cents >= full_info_floor else "basic"

    if pep_category == "none":
        pep_approval = False
        pep_mode = "not_pep"
    elif is_occasional:
        # Sch. 2 s. 10(1)-(2) apply to business relationships, not occasional transactions.
        pep_approval = False
        pep_mode = "s15_risk_based_occasional_tx" if pep_high is True else "not_applicable_occasional_tx"
    elif pep_category == "non_hk_pep":
        pep_approval = True
        pep_mode = "mandatory_s10_edd"
    elif pep_category == "former_non_hk_pep":
        if post_2023 and pep_high is False:
            pep_approval = False
            pep_mode = "risk_based_former_pep_s10_3"
        else:
            pep_approval = True
            pep_mode = "mandatory_s10_edd"
    elif pep_category in ("hk_domestic_pep", "intl_org_pep"):
        if pep_high is True:
            pep_approval = True
            pep_mode = "mandatory_s10_edd"
        else:
            pep_approval = False
            pep_mode = "risk_based_domestic_or_intl_org_pep"
    else:
        if pep_high is True:
            pep_approval = True
            pep_mode = "mandatory_s10_edd"
        elif post_2023:
            pep_approval = False
            pep_mode = "risk_based_former_pep_s10_3"
        else:
            pep_approval = False
            pep_mode = "risk_based_domestic_or_intl_org_pep"

    if onboarding_channel == "in_person":
        remote_s9_req = False
    elif onboarding_channel == "remote_unrecognized_id":
        remote_s9_req = True
    else:
        remote_s9_req = not post_2023

    if va_activity == "none":
        va_req = False
        va_route = "not_applicable"
        va_window_days = 0
        va_min_cap = 0
    elif va_activity == "vatp_exchange":
        if post_2023:
            va_req = True
            va_route = "sfc_part5b_vatp_licence"
            va_window_days = vatp_window if assess_dt <= CUTOFF_2024_05_31 else 0
            va_min_cap = vatp_cap
        else:
            va_req = False
            va_route = "pre_2023_06_01_part5b_not_commenced"
            va_window_days = 0
            va_min_cap = 0
    else:
        if regulatory_overlay == "enacted_only":
            va_req = False
            va_route = "outside_enacted_part5b_vatp_scope"
            va_window_days = 0
            va_min_cap = 0
        else:
            va_req = True
            va_window_days = bill_window
            if institution_type in ("hkma_ai", "hkma_svf"):
                va_route = "ai_or_svf_registered_va_provider"
                va_min_cap = 0
            else:
                va_route = "sfc_licensed_va_provider"
                va_min_cap = bill_custodian_cap if va_activity == "va_custody" else bill_other_va_cap

    max_fine = s53zrd_fine if va_req else 0
    max_prison = s53zrd_prison if va_req else 0
    min_ret_years = ret_ext_years if ret_ext_years >= min_ret_floor else min_ret_floor

    if regulatory_overlay == "enacted_only":
        regime_applied = base_regime
        tier = VERIFICATION_TIER
        theorems = list(LEAN_THEOREMS)
    else:
        regime_applied = f"{base_regime}+va_bill_20261120_preview"
        tier = "tier2_boundary_swept"
        theorems = []

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": tier,
        "lean_theorems": theorems,
        "assessment_date": assess_dt.isoformat(),
        "regulatory_overlay": regulatory_overlay,
        "regime_applied": regime_applied,
        "institution_type": institution_type,
        "customer_type": customer_type,
        "ubo_statutory_threshold_bps": ubo_gt_bps,
        "ubo_threshold_is_strict_gt": True,
        "ubo_equity_qualifying_count": ubo_eq_cnt,
        "ubo_senior_managing_official_fallback_applied": ubo_smo_fallback,
        "ubo_verification_satisfied": ubo_satisfied,
        "s13a_va_travel_rule_in_force": post_2023,
        "occasional_cdd_floor_cents": occ_floor_cents,
        "full_cdd_triggered": full_cdd_triggered,
        "transfer_information_level": transfer_information_level,
        "travel_rule_triggered": transfer_information_level != "none",
        "pep_mandatory_senior_mgmt_approval": pep_approval,
        "pep_edd_mode": pep_mode,
        "remote_s9_additional_measures_required": remote_s9_req,
        "va_authorization_required": va_req,
        "va_authorization_route": va_route,
        "va_bank_blanket_exemption_available": False,
        "va_transitional_window_days": va_window_days,
        "va_min_paid_up_capital_cents": va_min_cap,
        "max_unlicensed_va_fine_cents": max_fine,
        "max_unlicensed_va_imprisonment_months": max_prison,
        "min_record_retention_years": min_ret_years,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if regulatory_overlay != "enacted_only":
        res["verification_scope_note"] = (
            "Python-only Tier 2 preview: Virtual Asset Services Legislation (Amendment) Bill 2026 "
            "(gazetted 2026-11-20) is pending LegCo enactment."
        )
    return res


HANDLERS = {"hk_cap615_amlo_eval": handle_hk_cap615_amlo_eval}
