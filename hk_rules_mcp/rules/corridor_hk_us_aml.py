"""HK + US Banking AML & Sanctions Compliance Corridor (?packs=securities)."""

from __future__ import annotations

import copy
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
from hk_rules_mcp.rules.cap615_amlo_cdd_gates import (
    FACT_FILE as _HK_CAP615_FACT_FILE,
    MIN_DATE as _HK_MIN_DATE,
    TOOLS as _HK_CAP615_TOOLS,
    handle_hk_cap615_amlo_eval,
)

PACK = "securities"
FACT_FILE = "facts/corridor_hk_us_aml.json"
RULE_ID = "corridor.hk_us.aml_and_sanctions"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Corridor.HkUsAml.corridor_ubo_2500bps_boundary_asymmetry",
    "HKRules.Rules.Corridor.HkUsAml.corridor_us_cdd_suppressed_without_nexus_or_individual",
    "HKRules.Rules.Corridor.HkUsAml.corridor_retention_reconciled_max_and_gap",
    "HKRules.Rules.Corridor.HkUsAml.corridor_ofac_retention_cutoff_20250312",
    "HKRules.Rules.Corridor.HkUsAml.corridor_cta_phase_and_exemption",
    "HKRules.Rules.Corridor.HkUsAml.corridor_cta_deadline_exact",
    "HKRules.Rules.Corridor.HkUsAml.corridor_ofac_50pct_and_hk_un_freeze_thresholds",
    "HKRules.Rules.Corridor.HkUsAml.corridor_travel_rule_reconciliation",
    "HKRules.Rules.Corridor.HkUsAml.corridor_hk_leg_delegation_exact",
    "HKRules.Rules.Corridor.HkUsAml.corridor_tier_stepdown_honesty",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "us_ofac_10yr_recordkeeping_501_601": "2025-03-12",
    "us_fincen_cta_boi_foreign_only_ifr": "2025-03-21",
    "us_fincen_cta_boi_foreign_only_final": "2026-08-14",
}

BPS_DENOMINATOR = 10_000
MAX_HOLDERS = 32
MAX_SAFE_CENTS = 10**15
US_MIN_DATE = dt.date(2018, 5, 11)
MIN_DATE = max(_HK_MIN_DATE, US_MIN_DATE)

US_OVERLAYS = ("enacted_only", "fincen_cdd_20261119_nprm_preview")
FORMATION_JURISDICTIONS = ("HK", "US", "OTHER_NON_US")
SUBMITTED_ID_TYPES = ("passport", "hkid", "ssn", "itin", "other_gov_id")
WIRE_TRANSACTION_KINDS = ("wire_transfer", "va_transfer")

ALLOWED_TOP_KEYS: frozenset[str] = frozenset({"hk", "us"})
ALLOWED_US_KEYS: frozenset[str] = frozenset(
    {
        "assessment_date",
        "us_regulatory_overlay",
        "has_usd_clearing_or_us_nexus",
        "entity_formation_jurisdiction",
        "entity_formation_or_registration_date",
        "registered_to_do_business_in_us_state",
        "non_us_ubo_bps",
        "us_person_ubo_bps",
        "ofac_non_un_sdn_holdings_bps",
        "un_gazetted_holdings_bps",
        "ofac_sdn_controls_entity",
        "block_on_sdn_control_policy",
        "usd_amount_cents",
        "submitted_id_type",
        "is_repeat_subaccount_opening",
    }
)

_HK_INPUT_SCHEMA = copy.deepcopy(_HK_CAP615_TOOLS[0]["inputSchema"])

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_corridor_aml_sanctions_eval",
        "description": (
            "Evaluates cross-border Hong Kong and United States banking AML, CDD, CTA BOI, Travel Rule, "
            "and sanctions obligations on USD-clearing accounts and wires. Delegates the Hong Kong leg "
            "directly to Cap. 615 (`hk_cap615_amlo_eval`) and reconciles US FinCEN `31 CFR 1010.230` "
            "(effective 2018-05-11; >=2,500 bps inclusive equity UBO + 1 mandatory control person vs HK "
            "strict >2,500 bps), OFAC `31 CFR 501.601` 10-year recordkeeping (effective 2025-03-12 vs HK "
            "5-year AMLO floor), FinCEN CTA BOI foreign-only reporting (2025-03-21 IFR announcement / "
            "2025-03-26 FR effective 90 FR 13688 / 2026-08-14 final rule 91 FR 52508, excluding US-person "
            "beneficial owners), OFAC 50% Rule (>=5,000 bps aggregate SDN ownership blocking with separate "
            "SDN control risk flag vs HK UN-only Cap. 537 / 575 freezes), and opt-in FinCEN 2026-11-19 CDD "
            "NPRM preview. Reports hk_transfer_information_level (basic below HK$8,000, full from HK$8,000 "
            "for covered transfers) separately from the US$3,000 Travel Rule threshold."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "hk": _HK_INPUT_SCHEMA,
                "us": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "assessment_date": {
                            "type": "string",
                            "description": (
                                "US assessment date in YYYY-MM-DD format; must match hk.assessment_date and be "
                                ">= 2018-05-11 (later of HK Cap. 615 2018-03-01 and US FinCEN CDD 2018-05-11)."
                            ),
                        },
                        "us_regulatory_overlay": {
                            "type": "string",
                            "enum": list(US_OVERLAYS),
                            "default": "enacted_only",
                        },
                        "has_usd_clearing_or_us_nexus": {
                            "type": "boolean",
                            "default": True,
                        },
                        "entity_formation_jurisdiction": {
                            "type": "string",
                            "enum": list(FORMATION_JURISDICTIONS),
                            "default": "HK",
                        },
                        "entity_formation_or_registration_date": {
                            "type": "string",
                            "description": (
                                "Optional entity formation date (US entities) or US state registration date "
                                "(foreign entities) in YYYY-MM-DD format (<= us.assessment_date) used to "
                                "compute exact FinCEN CTA BOI initial filing deadlines."
                            ),
                        },
                        "registered_to_do_business_in_us_state": {
                            "type": "boolean",
                            "default": False,
                        },
                        "non_us_ubo_bps": {
                            "type": ["array", "null"],
                            "items": {"type": "integer", "minimum": 0, "maximum": BPS_DENOMINATOR},
                            "maxItems": MAX_HOLDERS,
                            "description": (
                                "Non-US-person natural-person equity holdings in bps; null is treated as omitted. "
                                "For corporations, multiset union with us_person_ubo_bps must match "
                                "hk.equity_holders_bps; individuals must leave both empty; trusts may supply "
                                "US statutory-trust equity holdings independently."
                            ),
                        },
                        "us_person_ubo_bps": {
                            "type": ["array", "null"],
                            "items": {"type": "integer", "minimum": 0, "maximum": BPS_DENOMINATOR},
                            "maxItems": MAX_HOLDERS,
                            "description": (
                                "US-person natural-person equity holdings in bps; null is treated as omitted. "
                                "For corporations, multiset union with non_us_ubo_bps must match "
                                "hk.equity_holders_bps; individuals must leave both empty; trusts may supply "
                                "US statutory-trust equity holdings independently."
                            ),
                        },
                        "ofac_non_un_sdn_holdings_bps": {
                            "type": ["array", "null"],
                            "items": {"type": "integer", "minimum": 0, "maximum": BPS_DENOMINATOR},
                            "maxItems": MAX_HOLDERS,
                            "default": [],
                        },
                        "un_gazetted_holdings_bps": {
                            "type": ["array", "null"],
                            "items": {"type": "integer", "minimum": 0, "maximum": BPS_DENOMINATOR},
                            "maxItems": MAX_HOLDERS,
                            "default": [],
                        },
                        "ofac_sdn_controls_entity": {
                            "type": "boolean",
                            "default": False,
                        },
                        "block_on_sdn_control_policy": {
                            "type": "boolean",
                            "default": False,
                            "description": (
                                "Optional institution policy flag to prohibit USD clearing when an OFAC SDN "
                                "controls the entity below the 50% ownership threshold (OFAC's 50% Rule itself "
                                "blocks by ownership only)."
                            ),
                        },
                        "usd_amount_cents": {
                            "type": "integer",
                            "minimum": 0,
                            "maximum": MAX_SAFE_CENTS,
                            "default": 0,
                            "description": (
                                "USD transfer amount in integer cents; must be 0 unless hk.transaction_kind "
                                "is 'wire_transfer' or 'va_transfer'."
                            ),
                        },
                        "submitted_id_type": {
                            "type": "string",
                            "enum": list(SUBMITTED_ID_TYPES),
                            "default": "passport",
                        },
                        "is_repeat_subaccount_opening": {
                            "type": "boolean",
                            "default": False,
                        },
                    },
                    "required": ["assessment_date"],
                },
            },
            "required": ["hk", "us"],
        },
    }
]


def _req_bps_array(obj: dict[str, Any], key: str) -> list[int] | None:
    if key not in obj or obj[key] is None:
        return None
    raw = obj[key]
    if not isinstance(raw, list):
        raise ValueError(f"Field 'us.{key}' must be an array of integers.")
    if len(raw) > MAX_HOLDERS:
        raise ValueError(f"Field 'us.{key}' exceeds maxItems={MAX_HOLDERS}.")
    out: list[int] = []
    for idx, val in enumerate(raw):
        if isinstance(val, bool) or not isinstance(val, int):
            raise ValueError(f"Field 'us.{key}[{idx}]' must be an exact integer.")
        if val < 0 or val > BPS_DENOMINATOR:
            raise ValueError(f"Field 'us.{key}[{idx}]' must be in 0..{BPS_DENOMINATOR}.")
        out.append(val)
    if sum(out) > BPS_DENOMINATOR:
        raise ValueError(f"Sum of 'us.{key}' cannot exceed {BPS_DENOMINATOR} bps.")
    return out


def handle_hk_corridor_aml_sanctions_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    unknown_top = sorted(set(arguments.keys()) - ALLOWED_TOP_KEYS)
    if unknown_top:
        raise ValueError(f"Unknown top-level field(s) for hk_corridor_aml_sanctions_eval: {', '.join(unknown_top)}")

    hk_args = arguments.get("hk")
    us_args = arguments.get("us")
    if not isinstance(hk_args, dict):
        raise ValueError("Field 'hk' must be a JSON object.")
    if not isinstance(us_args, dict):
        raise ValueError("Field 'us' must be a JSON object.")

    unknown_us = sorted(set(us_args.keys()) - ALLOWED_US_KEYS)
    if unknown_us:
        raise ValueError(f"Unknown field(s) in 'us': {', '.join(unknown_us)}")

    hk_res = handle_hk_cap615_amlo_eval(hk_args)
    facts = load_fact_json(FACT_FILE)

    us_min_dt = dt.date.fromisoformat(str(facts["us_fincen_cdd_applicability_date"]))
    effective_min_dt = max(_HK_MIN_DATE, us_min_dt)
    us_ubo_inc_bps = int(facts["us_fincen_cdd_inclusive_ubo_bps"])
    us_ctrl_cnt = int(facts["us_fincen_cdd_mandatory_control_persons"])
    ofac_ret_cutoff = dt.date.fromisoformat(str(facts["us_ofac_retention_cutoff_date"]))
    ofac_pre_ret = int(facts["us_ofac_pre_20250312_retention_years"])
    ofac_post_ret = int(facts["us_ofac_post_20250312_retention_years"])
    cta_launch_dt = dt.date.fromisoformat(str(facts["us_cta_boi_launch_date"]))
    cta_pre_2024_deadline = str(facts["us_cta_boi_pre_2024_deadline_date"])
    cta_ifr_dt = dt.date.fromisoformat(str(facts["us_cta_boi_foreign_only_ifr_date"]))
    cta_ifr_eff_dt = dt.date.fromisoformat(str(facts["us_cta_boi_foreign_only_ifr_effective_date"]))
    cta_ifr_existing_deadline = str(facts["us_cta_boi_ifr_existing_foreign_deadline_date"])
    cta_final_dt = dt.date.fromisoformat(str(facts["us_cta_boi_foreign_only_final_date"]))
    cta_2024_days = int(facts["us_cta_boi_2024_initial_filing_days"])
    cta_std_days = int(facts["us_cta_boi_standard_filing_days"])
    ofac_50pct_bps = int(facts["us_ofac_50pct_rule_aggregate_bps"])
    hk_un_freeze_bps = int(facts["hk_un_freeze_ownership_bps"])
    us_travel_floor_cents = int(facts["us_bsa_travel_rule_floor_usd_cents"])
    nprm_dt = dt.date.fromisoformat(str(facts["fincen_cdd_nprm_2026_date"]))

    hk_dt = req_iso_date(hk_args.get("assessment_date"), "hk.assessment_date")
    us_dt = req_iso_date(us_args.get("assessment_date"), "us.assessment_date")
    if hk_dt != us_dt:
        raise ValueError("Fields 'hk.assessment_date' and 'us.assessment_date' must be equal.")
    if us_dt < effective_min_dt:
        raise ValueError(
            f"Field 'us.assessment_date' must be >= {effective_min_dt.isoformat()} "
            f"(later of HK Cap. 615 {_HK_MIN_DATE.isoformat()} and US FinCEN CDD {us_min_dt.isoformat()})."
        )

    us_overlay = req_enum(us_args, "us_regulatory_overlay", US_OVERLAYS, default="enacted_only")
    if us_overlay == "fincen_cdd_20261119_nprm_preview" and us_dt < nprm_dt:
        raise ValueError(
            "us_regulatory_overlay 'fincen_cdd_20261119_nprm_preview' requires us.assessment_date >= 2026-11-19."
        )

    has_us_nexus = req_bool(us_args, "has_usd_clearing_or_us_nexus", default=True)
    formation = req_enum(us_args, "entity_formation_jurisdiction", FORMATION_JURISDICTIONS, default="HK")
    raw_formation_dt = us_args.get("entity_formation_or_registration_date")
    formation_dt: dt.date | None = None
    if raw_formation_dt is not None:
        formation_dt = req_iso_date(raw_formation_dt, "us.entity_formation_or_registration_date")
        if formation_dt > us_dt:
            raise ValueError("Field 'us.entity_formation_or_registration_date' cannot be after 'us.assessment_date'.")
    us_state_reg = req_bool(us_args, "registered_to_do_business_in_us_state", default=False)

    hk_cust_type = hk_res["customer_type"]
    hk_eq_raw = hk_args.get("equity_holders_bps")
    hk_eq_list = list(hk_eq_raw) if hk_eq_raw is not None else []
    non_us_raw = _req_bps_array(us_args, "non_us_ubo_bps")
    us_person_raw = _req_bps_array(us_args, "us_person_ubo_bps")
    non_us_ubos = non_us_raw if non_us_raw is not None else []
    us_person_ubos = us_person_raw if us_person_raw is not None else []
    if sum(non_us_ubos) + sum(us_person_ubos) > BPS_DENOMINATOR:
        raise ValueError("Combined sum of 'us.non_us_ubo_bps' and 'us.us_person_ubo_bps' cannot exceed 10000 bps.")
    if hk_cust_type == "corporation":
        if hk_eq_list and non_us_raw is None and us_person_raw is None:
            raise ValueError(
                "When 'hk.equity_holders_bps' is non-empty, provide 'us.non_us_ubo_bps' and/or 'us.us_person_ubo_bps'."
            )
        if sorted(non_us_ubos + us_person_ubos) != sorted(hk_eq_list):
            raise ValueError(
                "Multiset union of 'us.non_us_ubo_bps' and 'us.us_person_ubo_bps' must equal 'hk.equity_holders_bps'."
            )
    elif hk_cust_type == "individual":
        if non_us_ubos:
            raise ValueError(
                "Field 'us.non_us_ubo_bps' must be empty when 'hk.customer_type' is 'individual'."
            )
        if us_person_ubos:
            raise ValueError(
                "Field 'us.us_person_ubo_bps' must be empty when 'hk.customer_type' is 'individual'."
            )
    # Trusts may supply US statutory-trust equity holdings (31 CFR 1010.230(e)(1))
    # independently while HK Cap. 615 requires hk.equity_holders_bps to be empty.

    ofac_non_un_bps = _req_bps_array(us_args, "ofac_non_un_sdn_holdings_bps") or []
    un_gazetted_bps = _req_bps_array(us_args, "un_gazetted_holdings_bps") or []
    if sum(ofac_non_un_bps) + sum(un_gazetted_bps) > BPS_DENOMINATOR:
        raise ValueError(
            "Combined sum of 'us.ofac_non_un_sdn_holdings_bps' and 'us.un_gazetted_holdings_bps' cannot exceed 10000 bps."
        )

    sdn_controls = req_bool(us_args, "ofac_sdn_controls_entity", default=False)
    block_on_ctrl_policy = req_bool(us_args, "block_on_sdn_control_policy", default=False)
    usd_cents = req_int(us_args, "usd_amount_cents", default=0, min_val=0, max_val=MAX_SAFE_CENTS)
    tx_kind = hk_args.get("transaction_kind") or "account_relationship"
    if usd_cents > 0 and tx_kind not in WIRE_TRANSACTION_KINDS:
        raise ValueError(
            "Field 'us.usd_amount_cents' must be 0 unless 'hk.transaction_kind' is 'wire_transfer' or 'va_transfer'."
        )
    id_type = req_enum(us_args, "submitted_id_type", SUBMITTED_ID_TYPES, default="passport")
    is_repeat_sub = req_bool(us_args, "is_repeat_subaccount_opening", default=False)

    is_individual = hk_res["customer_type"] == "individual"
    if is_individual:
        if ofac_non_un_bps:
            raise ValueError(
                "Field 'us.ofac_non_un_sdn_holdings_bps' must be empty when 'hk.customer_type' is 'individual'."
            )
        if un_gazetted_bps:
            raise ValueError(
                "Field 'us.un_gazetted_holdings_bps' must be empty when 'hk.customer_type' is 'individual'."
            )
        if sdn_controls:
            raise ValueError(
                "Field 'us.ofac_sdn_controls_entity' must be false when 'hk.customer_type' is 'individual'."
            )
    us_corp_cdd_applies = (not is_individual) and has_us_nexus
    hk_eq_ubos = int(hk_res["ubo_equity_qualifying_count"])

    if not us_corp_cdd_applies:
        us_eq_ubos = 0
        us_ctrl_ubos = 0
    else:
        us_eq_ubos = sum(1 for b in (non_us_ubos + us_person_ubos) if b >= us_ubo_inc_bps)
        us_ctrl_ubos = us_ctrl_cnt
    delta_eq_ubos = us_eq_ubos - hk_eq_ubos

    hk_ret_years = int(hk_res["min_record_retention_years"])
    if has_us_nexus:
        us_ofac_ret_years = ofac_post_ret if us_dt >= ofac_ret_cutoff else ofac_pre_ret
    else:
        us_ofac_ret_years = 0
    reconciled_ret_years = us_ofac_ret_years if us_ofac_ret_years >= hk_ret_years else hk_ret_years
    ret_gap_years = reconciled_ret_years - hk_ret_years

    cta_deadline_date: str | None = None
    cta_requires_formation_dt = False
    if is_individual or us_dt < cta_launch_dt:
        cta_req = False
        cta_days = 0
        cta_reportable_cnt = 0
        cta_phase = "pre_cta_launch" if us_dt < cta_launch_dt else "individual_exempt"
    elif us_dt >= cta_final_dt:
        cta_phase = "foreign_only_final"
        if formation != "US" and us_state_reg:
            cta_req = True
            cta_reportable_cnt = sum(1 for b in non_us_ubos if b >= us_ubo_inc_bps)
            if formation_dt is None:
                cta_days = cta_std_days
                cta_deadline_date = None
                cta_requires_formation_dt = True
            elif formation_dt < cta_ifr_eff_dt:
                cta_days = cta_std_days
                cta_deadline_date = cta_ifr_existing_deadline
            else:
                cta_days = cta_std_days
                cta_deadline_date = (formation_dt + dt.timedelta(days=cta_std_days)).isoformat()
        else:
            cta_req = False
            cta_days = 0
            cta_reportable_cnt = 0
    elif us_dt >= cta_ifr_dt:
        cta_phase = "foreign_only_ifr"
        if formation != "US" and us_state_reg:
            cta_req = True
            cta_reportable_cnt = sum(1 for b in non_us_ubos if b >= us_ubo_inc_bps)
            if formation_dt is None:
                cta_days = cta_std_days
                cta_deadline_date = None
                cta_requires_formation_dt = True
            elif formation_dt < cta_ifr_eff_dt:
                cta_days = cta_std_days
                cta_deadline_date = cta_ifr_existing_deadline
            else:
                cta_days = cta_std_days
                cta_deadline_date = (formation_dt + dt.timedelta(days=cta_std_days)).isoformat()
        else:
            cta_req = False
            cta_days = 0
            cta_reportable_cnt = 0
    else:
        cta_phase = "pre_ifr_all_reporting_companies"
        if formation == "US" or us_state_reg:
            cta_req = True
            cta_reportable_cnt = sum(1 for b in (non_us_ubos + us_person_ubos) if b >= us_ubo_inc_bps)
            if formation_dt is None:
                cta_days = cta_2024_days if us_dt.year == 2024 else cta_std_days
                cta_deadline_date = None
                cta_requires_formation_dt = True
            elif formation_dt < cta_launch_dt:
                cta_days = 0
                cta_deadline_date = cta_pre_2024_deadline
            elif formation_dt.year == 2024:
                cta_days = cta_2024_days
                cta_deadline_date = (formation_dt + dt.timedelta(days=cta_2024_days)).isoformat()
            else:
                cta_days = cta_std_days
                cta_deadline_date = (formation_dt + dt.timedelta(days=cta_std_days)).isoformat()
        else:
            cta_req = False
            cta_days = 0
            cta_reportable_cnt = 0

    agg_un_bps = sum(un_gazetted_bps)
    agg_ofac_bps = sum(ofac_non_un_bps) + agg_un_bps
    hk_un_freeze = agg_un_bps >= hk_un_freeze_bps
    us_ofac_blocked = agg_ofac_bps >= ofac_50pct_bps
    us_sdn_control_warning = (
        "OFAC 50% Rule applies by ownership only; SDN control below 50% triggers heightened "
        "designation/enforcement risk and requires legal/OFAC review."
        if sdn_controls
        else None
    )
    usd_prohibited = has_us_nexus and (us_ofac_blocked or (sdn_controls and block_on_ctrl_policy))

    hk_travel = hk_res["travel_rule_triggered"]
    us_travel = (
        has_us_nexus
        and (tx_kind in WIRE_TRANSACTION_KINDS)
        and (usd_cents >= us_travel_floor_cents)
    )
    reconciled_travel = hk_travel or us_travel

    if us_overlay == "fincen_cdd_20261119_nprm_preview" and us_corp_cdd_applies:
        us_repeat_bo_req = not is_repeat_sub
        us_id_valid = id_type != "itin"
    else:
        us_repeat_bo_req = us_corp_cdd_applies
        us_id_valid = True
    reconciled_material_refresh = us_corp_cdd_applies

    us_regime = (
        "us_ofac_10y_cta_foreign_only_final"
        if us_dt >= cta_final_dt
        else (
            "us_ofac_10y_cta_foreign_only_ifr"
            if us_dt >= cta_ifr_dt
            else ("us_ofac_10y_pre_cta_ifr" if us_dt >= ofac_ret_cutoff else "us_ofac_5y_legacy")
        )
    )
    if us_overlay != "enacted_only":
        us_regime = f"{us_regime}+{us_overlay}"

    hk_overlay = hk_res.get("regulatory_overlay", "enacted_only")
    scope_notes: list[str] = []
    if hk_overlay != "enacted_only" or hk_res.get("verification_tier") != "tier3_lean4_proved":
        scope_notes.append(
            f"HK leg overlay '{hk_overlay}' is outside the Tier 3 Lean 4 enacted scope."
        )
    if us_overlay != "enacted_only":
        scope_notes.append(
            f"US overlay '{us_overlay}' is an unproved NPRM preview outside the Tier 3 Lean 4 enacted scope."
        )
    if scope_notes:
        tier = "tier1_official_vectors"
        theorems: list[str] = []
    else:
        tier = VERIFICATION_TIER
        theorems = list(LEAN_THEOREMS)

    from hk_rules_mcp.mcp_server import _annotate_lean_theorem_kinds

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": tier,
        "lean_theorems": theorems,
        "assessment_date": us_dt.isoformat(),
        "regime_applied": f"{hk_res['regime_applied']}|{us_regime}",
        "hk_equity_ubo_count": hk_eq_ubos,
        "us_fincen_equity_ubo_count": us_eq_ubos,
        "us_fincen_control_person_count": us_ctrl_ubos,
        "delta_equity_ubo_count": delta_eq_ubos,
        "hk_retention_years": hk_ret_years,
        "us_ofac_retention_years": us_ofac_ret_years,
        "reconciled_retention_years": reconciled_ret_years,
        "retention_gap_years": ret_gap_years,
        "us_cta_boi_regime": cta_phase,
        "us_cta_boi_filing_required": cta_req,
        "us_cta_boi_deadline_days": cta_days,
        "us_cta_boi_deadline_date": cta_deadline_date,
        "us_cta_deadline_requires_formation_date": cta_requires_formation_dt,
        "us_cta_reportable_beneficial_owner_count": cta_reportable_cnt,
        "aggregate_un_gazetted_bps": agg_un_bps,
        "aggregate_ofac_sdn_bps": agg_ofac_bps,
        "hk_domestic_un_freeze_triggered": hk_un_freeze,
        "us_ofac_blocked_by_50pct_rule": us_ofac_blocked,
        "us_ofac_sdn_control_flag": sdn_controls,
        "us_ofac_sdn_control_risk_warning": us_sdn_control_warning,
        "usd_correspondent_prohibited": usd_prohibited,
        "hk_transfer_information_level": hk_res["transfer_information_level"],
        "hk_travel_rule_triggered": hk_travel,
        "us_travel_rule_triggered": us_travel,
        "reconciled_travel_rule_required": reconciled_travel,
        "us_repeat_account_bo_cert_required": us_repeat_bo_req,
        "us_submitted_owner_id_valid": us_id_valid,
        "reconciled_material_trigger_refresh_required": reconciled_material_refresh,
        "hk_domestic_receipt": _annotate_lean_theorem_kinds(hk_res),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(_HK_CAP615_FACT_FILE)],
    }
    if scope_notes:
        res["verification_scope_note"] = " ".join(scope_notes)
    return res


HANDLERS = {"hk_corridor_aml_sanctions_eval": handle_hk_corridor_aml_sanctions_eval}
