"""HK + SG + US Cross-Border Private Placement & Investor Qualification Corridor (?packs=funds)."""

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
from hk_rules_mcp.rules.cap571d_pi_private_placement import (
    TOOLS as _HK_PI_TOOLS,
    handle_hk_pi_private_placement_eval,
)

PACK = "funds"
FACT_FILE = "facts/corridor_pi_ai_regd.json"
RULE_ID = "corridor.hk_sg_us.private_placement"
VERIFICATION_TIER = "tier3_lean4_proved"
STATUTORY_CUTOFFS = {"sg_mas_ai_dpt_haircut_cap": "2024-10-04"}
BPS_DENOMINATOR = 10_000

CORRIDOR_LEAN_THEOREMS = (
    "HKRules.Rules.Corridor.PrivatePlacement.sg_dpt_haircut_and_cap_after_cutoff",
    "HKRules.Rules.Corridor.PrivatePlacement.sg_primary_residence_capped_and_npa_decomposed",
    "HKRules.Rules.Corridor.PrivatePlacement.sg_individual_threshold_comparators_exact",
    "HKRules.Rules.Corridor.PrivatePlacement.sg_effective_ai_requires_opt_in_and_all_joint_holders",
    "HKRules.Rules.Corridor.PrivatePlacement.sg_public_ad_blocks_all_and_s272b_requires_offerees",
    "HKRules.Rules.Corridor.PrivatePlacement.us_residence_debt_deduction_no_double_count",
    "HKRules.Rules.Corridor.PrivatePlacement.us_individual_nw_strict_and_credential_gating",
    "HKRules.Rules.Corridor.PrivatePlacement.us_entity_and_trust_formed_for_gate",
    "HKRules.Rules.Corridor.PrivatePlacement.us_rule506b_purchaser_cap_exact",
    "HKRules.Rules.Corridor.PrivatePlacement.us_rule506c_requires_zero_non_acc_and_valid_verification",
    "HKRules.Rules.Corridor.PrivatePlacement.corridor_all_three_exempt_iff_every_leg_exempt",
    "HKRules.Rules.Corridor.PrivatePlacement.corridor_hk_real_estate_strictly_excluded",
)

SG_INVESTOR_TYPES = ("individual", "corporation", "trust", "other_entity")
US_INVESTOR_TYPES = ("individual", "entity", "trust")
US_CREDENTIALS = ("none", "series_7", "series_65", "series_82", "cfa_or_cpa", "other")
US_VERIFICATION_METHODS = (
    "self_certification_only",
    "rule506c_tax_or_brokerage_docs",
    "rule506c_cpa_attorney_bd_ia_letter",
)

_HK_INPUT_SCHEMA = copy.deepcopy(_HK_PI_TOOLS[0]["inputSchema"])

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_corridor_private_placement_eval",
        "description": (
            "Evaluates cross-border private fund/equity investor qualification and prospectus/registration "
            "exemptions across Hong Kong (delegating directly to Tier-3 Cap. 571D & Cap. 32 Sch. 17), "
            "Singapore (SFA s. 4A strict >S$2M NPA / >S$1M NFA / >=S$300k income, 2024-10-04 MAS 50% and "
            "S$200k DPT cap, mandatory all-holder AI opt-in, and ss. 272A/272B/275), and the United States "
            "(17 CFR 230.501(a) strict >US$1M net worth with 60-day cash-out mortgage clawback, Series 7/65/82 "
            "vs non-designated CFA/CPA, and Rule 506(b) 35-purchaser/90d vs 506(c) verification gates)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "hk": _HK_INPUT_SCHEMA,
                "sg": {
                    "type": "object",
                    "properties": {
                        "assessment_date": {"type": "string", "description": "YYYY-MM-DD assessment date."},
                        "investor_type": {"type": "string", "enum": list(SG_INVESTOR_TYPES)},
                        "net_financial_assets_cents": {"type": "integer", "minimum": 0},
                        "other_non_financial_net_assets_cents": {"type": "integer", "minimum": 0},
                        "primary_residence_net_equity_cents": {"type": "integer", "minimum": 0},
                        "dpt_market_value_cents": {"type": "integer", "minimum": 0},
                        "mas_regulated_stablecoin_cents": {"type": "integer", "minimum": 0},
                        "annual_income_12m_cents": {"type": "integer", "minimum": 0},
                        "entity_or_trust_net_assets_cents": {"type": "integer", "minimum": 0},
                        "opted_in": {"type": "boolean"},
                        "is_joint_account": {"type": "boolean"},
                        "all_joint_holders_opted_in": {"type": "boolean"},
                        "total_offerees_12m": {"type": "integer", "minimum": 1, "maximum": 1000000},
                        "total_purchasers_12m": {"type": "integer", "minimum": 0, "maximum": 1000000},
                        "all_other_offerees_effective_ai": {"type": "boolean"},
                        "total_offer_size_12m_cents": {"type": "integer", "minimum": 0},
                        "is_personal_preidentified_offer": {"type": "boolean"},
                        "has_public_advertisement": {"type": "boolean"},
                    },
                    "required": ["assessment_date", "investor_type"],
                },
                "us": {
                    "type": "object",
                    "properties": {
                        "investor_type": {"type": "string", "enum": list(US_INVESTOR_TYPES)},
                        "non_residence_assets_cents": {"type": "integer", "minimum": 0},
                        "non_residence_liabilities_cents": {"type": "integer", "minimum": 0},
                        "primary_residence_fmv_cents": {"type": "integer", "minimum": 0},
                        "primary_residence_mortgage_cents": {"type": "integer", "minimum": 0},
                        "mortgage_incurred_within_60d_non_acquisition_cents": {"type": "integer", "minimum": 0},
                        "income_year1_cents": {"type": "integer", "minimum": 0},
                        "income_year2_cents": {"type": "integer", "minimum": 0},
                        "is_joint_income_with_spouse_both_years": {"type": "boolean"},
                        "expects_current_year_income_threshold": {"type": "boolean"},
                        "credential": {"type": "string", "enum": list(US_CREDENTIALS)},
                        "credential_in_good_standing": {"type": "boolean"},
                        "is_knowledgeable_employee_of_private_fund": {"type": "boolean"},
                        "entity_or_trust_assets_cents": {"type": "integer", "minimum": 0},
                        "formed_for_specific_offering": {"type": "boolean"},
                        "all_equity_owners_accredited": {"type": "boolean"},
                        "trust_directed_by_sophisticated_person": {"type": "boolean"},
                        "uses_general_solicitation": {"type": "boolean"},
                        "other_non_accredited_purchasers_90d": {"type": "integer", "minimum": 0, "maximum": 100000},
                        "all_non_accredited_purchasers_sophisticated": {"type": "boolean"},
                        "verification_method": {"type": "string", "enum": list(US_VERIFICATION_METHODS)},
                    },
                    "required": ["investor_type"],
                },
            },
            "required": ["hk", "sg", "us"],
        },
    }
]


def _eval_sg_leg(sg_args: dict[str, Any], sg_facts: dict[str, Any]) -> dict[str, Any]:
    eval_date = req_iso_date(sg_args.get("assessment_date"), "assessment_date")
    inv_type = req_enum(sg_args, "investor_type", SG_INVESTOR_TYPES)
    nfa = req_int(sg_args, "net_financial_assets_cents", default=0, min_val=0)
    other_npa = req_int(sg_args, "other_non_financial_net_assets_cents", default=0, min_val=0)
    res_eq = req_int(sg_args, "primary_residence_net_equity_cents", default=0, min_val=0)
    dpt_val = req_int(sg_args, "dpt_market_value_cents", default=0, min_val=0)
    stable_val = req_int(sg_args, "mas_regulated_stablecoin_cents", default=0, min_val=0)
    income = req_int(sg_args, "annual_income_12m_cents", default=0, min_val=0)
    ent_assets = req_int(sg_args, "entity_or_trust_net_assets_cents", default=0, min_val=0)

    opted_in = req_bool(sg_args, "opted_in", default=False)
    is_joint = req_bool(sg_args, "is_joint_account", default=False)
    all_joint_opted = req_bool(sg_args, "all_joint_holders_opted_in", default=False)
    has_offerees = "total_offerees_12m" in sg_args
    has_purchasers = "total_purchasers_12m" in sg_args
    if has_offerees != has_purchasers:
        raise ValueError("Fields 'total_offerees_12m' and 'total_purchasers_12m' must be provided together.")
    offerees: int | None = None
    purchasers: int | None = None
    if has_offerees:
        if sg_args["total_offerees_12m"] is None or sg_args["total_purchasers_12m"] is None:
            raise ValueError("Fields 'total_offerees_12m' and 'total_purchasers_12m' cannot be null.")
        offerees = req_int(sg_args, "total_offerees_12m", min_val=1, max_val=1_000_000)
        purchasers = req_int(sg_args, "total_purchasers_12m", min_val=0, max_val=1_000_000)
        if purchasers > offerees:
            raise ValueError("total_purchasers_12m cannot exceed total_offerees_12m.")
    others_ai = req_bool(sg_args, "all_other_offerees_effective_ai", default=False)
    offer_size = req_int(sg_args, "total_offer_size_12m_cents", default=0, min_val=0)
    is_personal = req_bool(sg_args, "is_personal_preidentified_offer", default=False)
    has_ad = req_bool(sg_args, "has_public_advertisement", default=False)

    dpt_cutoff = dt.date.fromisoformat(str(sg_facts["dpt_haircut_effective_date"]))
    capped_res = min(res_eq, int(sg_facts["primary_residence_net_equity_cap_cents"]))
    if eval_date >= dpt_cutoff:
        haircut_dpt = (dpt_val * int(sg_facts["dpt_keep_after_haircut_bps"])) // BPS_DENOMINATOR
        counted_dpt = min(haircut_dpt, int(sg_facts["dpt_npa_cap_cents"]))
    else:
        counted_dpt = dpt_val

    counted_nfa = nfa + stable_val
    counted_npa = counted_nfa + other_npa + capped_res + counted_dpt

    routes: list[str] = []
    if inv_type == "individual":
        if counted_npa > int(sg_facts["individual_npa_strict_floor_cents"]):
            routes.append("sfa_s4a_npa_gt_2m_sgd")
        if counted_nfa > int(sg_facts["individual_nfa_strict_floor_cents"]):
            routes.append("sfa_s4a_nfa_gt_1m_sgd")
        if income >= int(sg_facts["individual_income_12m_min_cents"]):
            routes.append("sfa_s4a_income_gte_300k_sgd")
    elif ent_assets > int(sg_facts["entity_or_trust_net_assets_strict_floor_cents"]):
        routes.append(f"sfa_s4a_{inv_type}_net_assets_gt_10m_sgd")

    meets_financial = len(routes) > 0
    opt_in_valid = opted_in and (all_joint_opted if is_joint else True)
    is_effective_ai = meets_financial and opt_in_valid

    exempt_routes: list[str] = []
    if not has_ad:
        if is_effective_ai and others_ai:
            exempt_routes.append("sfa_s275_accredited_only")
        if offerees is not None and offerees <= int(sg_facts["s272b_max_offerees_12m"]):
            exempt_routes.append("sfa_s272b_max_50_offerees")
        if is_personal and 0 < offer_size <= int(sg_facts["s272a_small_offer_max_12m_cents"]):
            exempt_routes.append("sfa_s272a_small_offer_max_5m")

    return {
        "verification_tier": "tier3_lean4_proved",
        "assessment_date": eval_date.isoformat(),
        "meets_financial_threshold": meets_financial,
        "is_effective_accredited_investor": is_effective_ai,
        "ai_qualifying_routes": routes,
        "counted_npa_cents": counted_npa,
        "counted_nfa_cents": counted_nfa,
        "counted_dpt_cents": counted_dpt,
        "offerees_counted_not_purchasers": (
            offerees is not None
            and purchasers is not None
            and offerees > int(sg_facts["s272b_max_offerees_12m"]) >= purchasers
        ),
        "prospectus_exempt": len(exempt_routes) > 0,
        "matched_sfa_exemptions": exempt_routes,
    }


def _eval_us_leg(us_args: dict[str, Any], us_facts: dict[str, Any]) -> dict[str, Any]:
    inv_type = req_enum(us_args, "investor_type", US_INVESTOR_TYPES)
    assets = req_int(us_args, "non_residence_assets_cents", default=0, min_val=0)
    liabs = req_int(us_args, "non_residence_liabilities_cents", default=0, min_val=0)
    res_fmv = req_int(us_args, "primary_residence_fmv_cents", default=0, min_val=0)
    res_mtg = req_int(us_args, "primary_residence_mortgage_cents", default=0, min_val=0)
    mtg_60d = req_int(us_args, "mortgage_incurred_within_60d_non_acquisition_cents", default=0, min_val=0)
    if mtg_60d > res_mtg:
        raise ValueError("mortgage_incurred_within_60d_non_acquisition_cents cannot exceed primary_residence_mortgage_cents.")

    inc_y1 = req_int(us_args, "income_year1_cents", default=0, min_val=0)
    inc_y2 = req_int(us_args, "income_year2_cents", default=0, min_val=0)
    joint_inc = req_bool(us_args, "is_joint_income_with_spouse_both_years", default=False)
    exp_inc = req_bool(us_args, "expects_current_year_income_threshold", default=False)
    cred = req_enum(us_args, "credential", US_CREDENTIALS, default="none")
    cred_good = req_bool(us_args, "credential_in_good_standing", default=False)
    know_emp = req_bool(us_args, "is_knowledgeable_employee_of_private_fund", default=False)

    ent_assets = req_int(us_args, "entity_or_trust_assets_cents", default=0, min_val=0)
    formed_for = req_bool(us_args, "formed_for_specific_offering", default=False)
    all_owners_acc = req_bool(us_args, "all_equity_owners_accredited", default=False)
    trust_soph = req_bool(us_args, "trust_directed_by_sophisticated_person", default=False)

    gen_sol = req_bool(us_args, "uses_general_solicitation", default=False)
    other_non_acc = req_int(us_args, "other_non_accredited_purchasers_90d", default=0, min_val=0, max_val=100_000)
    non_acc_soph = req_bool(us_args, "all_non_accredited_purchasers_sophisticated", default=False)
    verif = req_enum(us_args, "verification_method", US_VERIFICATION_METHODS, default="self_certification_only")

    prior_res_mtg = max(0, res_mtg - mtg_60d)
    residence_debt_deduction = max(0, res_mtg - res_fmv) + max(0, min(res_mtg, res_fmv) - prior_res_mtg)
    counted_nw = assets - liabs - residence_debt_deduction

    routes: list[str] = []
    if inv_type == "individual":
        if counted_nw > int(us_facts["individual_net_worth_strict_floor_cents"]):
            routes.append("rule501_a_5_net_worth_gt_1m_usd")
        inc_floor = int(
            us_facts["individual_income_joint_strict_floor_cents"]
            if joint_inc
            else us_facts["individual_income_solo_strict_floor_cents"]
        )
        if exp_inc and inc_y1 > inc_floor and inc_y2 > inc_floor:
            routes.append("rule501_a_6_two_year_income")
        if cred in set(us_facts["active_designated_credentials"]) and cred_good:
            routes.append(f"rule501_a_10_{cred}")
        if know_emp:
            routes.append("rule501_a_11_knowledgeable_employee")
    elif inv_type == "entity":
        if not formed_for and ent_assets > int(us_facts["entity_or_trust_assets_strict_floor_cents"]):
            routes.append("rule501_a_3_or_9_assets_gt_5m_usd")
        if all_owners_acc:
            routes.append("rule501_a_8_all_owners_accredited")
    elif not formed_for and trust_soph and ent_assets > int(us_facts["entity_or_trust_assets_strict_floor_cents"]):
        routes.append("rule501_a_7_trust_gt_5m_usd")

    is_acc = len(routes) > 0
    total_non_acc_90d = other_non_acc + (0 if is_acc else 1)

    verif_valid = verif != "self_certification_only" and (
        verif != "rule506c_tax_or_brokerage_docs" or inv_type == "individual"
    )
    exempt_routes: list[str] = []
    if not gen_sol:
        if total_non_acc_90d == 0 or (
            total_non_acc_90d <= int(us_facts["rule506b_max_non_accredited_purchasers_90d"]) and non_acc_soph
        ):
            exempt_routes.append("rule506b_private_offering")
    elif total_non_acc_90d == 0 and verif_valid:
        exempt_routes.append("rule506c_verified_general_solicitation")

    return {
        "verification_tier": "tier3_lean4_proved",
        "is_accredited_investor": is_acc,
        "accredited_routes": routes,
        "counted_net_worth_cents": counted_nw,
        "residence_debt_deduction_cents": residence_debt_deduction,
        "total_non_accredited_purchasers_90d": total_non_acc_90d,
        "reg_d_506_exempt": len(exempt_routes) > 0,
        "matched_reg_d_exemptions": exempt_routes,
    }


def handle_hk_corridor_private_placement_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    for leg in ("hk", "sg", "us"):
        if not isinstance(arguments.get(leg), dict):
            raise ValueError(f"Field {leg!r} must be a JSON object.")

    from hk_rules_mcp.mcp_server import _annotate_lean_theorem_kinds

    facts = load_fact_json(FACT_FILE)
    hk_receipt = _annotate_lean_theorem_kinds(handle_hk_pi_private_placement_eval(arguments["hk"]))
    sg_receipt = _eval_sg_leg(arguments["sg"], facts["sg"])
    us_receipt = _eval_us_leg(arguments["us"], facts["us"])

    inv_map = {
        "HK": bool(hk_receipt["is_professional_investor"]),
        "SG": bool(sg_receipt["is_effective_accredited_investor"]),
        "US": bool(us_receipt["is_accredited_investor"]),
    }
    off_map = {
        "HK": bool(hk_receipt["prospectus_exempt"]),
        "SG": bool(sg_receipt["prospectus_exempt"]),
        "US": bool(us_receipt["reg_d_506_exempt"]),
    }
    qual_inv = [k for k, v in inv_map.items() if v]
    qual_off = [k for k, v in off_map.items() if v]

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "regime_applied": "corridor_hk_cap571d_sg_sfa_us_regd",
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(CORRIDOR_LEAN_THEOREMS),
        "qualified_investor_jurisdictions": qual_inv,
        "qualified_investor_jurisdiction_count": len(qual_inv),
        "qualified_offering_jurisdictions": qual_off,
        "qualified_offering_jurisdiction_count": len(qual_off),
        "can_market_all_three_as_exempt": len(qual_off) == 3,
        "per_jurisdiction": {
            "HK": hk_receipt,
            "SG": sg_receipt,
            "US": us_receipt,
        },
        "fact_provenance": [
            *hk_receipt["fact_provenance"],
            fact_pin_for(FACT_FILE),
        ],
    }


HANDLERS = {"hk_corridor_private_placement_eval": handle_hk_corridor_private_placement_eval}
