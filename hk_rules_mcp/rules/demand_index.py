"""Zero-PII Hong Kong Agentic Statutory Demand Index (MIT) & Roadmap Demand Ranking."""

from __future__ import annotations

import copy
import json
import threading
from pathlib import Path
from typing import Any

from hk_rules_mcp.rules import req_bool, req_enum, req_int

PACK = "statutes"
PILLAR_FILTERS = (
    "all",
    "property",
    "employment",
    "tax",
    "corporate",
    "immigration",
    "public_gates",
    "securities",
    "accounting",
    "agent_economics",
)

DEMAND_INDEX_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.AgentEconomics.DemandIndex.roadmap_priority_score_monotone",
    "HKRules.Rules.AgentEconomics.DemandIndex.share_bps_floor_conservation_and_bounds",
    "HKRules.Rules.AgentEconomics.DemandIndex.stale_trap_rate_bps_bounded_and_monotone",
    "HKRules.Rules.AgentEconomics.DemandIndex.unknown_slug_demand_conservation",
    "HKRules.Rules.AgentEconomics.DemandIndex.zero_pii_schema_projection_invariance",
)

CANDIDATE_SLUGS_BY_CHAPTER: dict[str, tuple[str, ...]] = {
    "cap7_tenancy": ("hk_tenancy_eval", "hk_subdivided_unit_eval", "hk_sdu_rent_eval"),
    "cap485_mpf": ("hk_mpf_contribution_eval", "hk_mpf_offset_eval"),
    "cap57_leave_smw": ("hk_statutory_holiday_eval", "hk_annual_leave_eval", "hk_smw_eval"),
    "cap112_property_tax": ("hk_property_tax_eval", "hk_personal_assessment_eval"),
    "cap112_depreciation": ("hk_depreciation_allowance_eval", "hk_plant_machinery_eval"),
    "cap622_agm": ("hk_agm_deadline_eval", "hk_cap622_agm_eval"),
    "immd_pr_7yr": ("hk_pr_eligibility_eval", "hk_immd_pr_eval", "hk_7yr_residence_eval"),
    "hkex_ch14_notifiable": ("hk_hkex_ch14_eval", "hk_notifiable_tx_eval"),
    "cap622_sch3_reporting_exemption": ("hk_sme_frs_eval", "hk_cap622_sch3_eval"),
    "hkex_ch14a_connected": ("hk_hkex_ch14a_eval", "hk_connected_tx_eval"),
    "cap571n_sfc_frr": ("hk_cap571n_frr_eval",),
    "cap282_ec_caps": ("hk_cap282_ec_eval",),
    "cap622_consolidation_distributable": ("hk_distributable_profits_eval",),
    "cap112_beps_hkmtt_2025": ("hk_beps_pillar2_eval",),
    "cap380_pwif_exgratia": ("hk_cap380_pwif_eval",),
    "hkma_mortgage_ltv_dsr": ("hk_hkma_ltv_eval",),
    "cap571d_pi_private_placement": ("hk_professional_investor_eval",),
    "new_cies_2026": ("hk_cies_30m_eval",),
    "cap91_legal_aid_means": ("hk_olas_slas_eval",),
    "welfare_oala_wfa_cliff_2026": ("hk_oala_wfa_eval", "hk_benefit_cliff_eval", "hk_working_family_allowance_eval"),
    "cap57_eoy_deductions_wages": ("hk_cap57_eoy_deductions_eval", "hk_end_of_year_payment_eval", "hk_wage_deduction_s32_eval"),
    "fdh_id407_statutory_package": ("hk_fdh_contract_eval", "hk_foreign_domestic_helper_eval", "hk_id407_maw_eval"),
    "cap73_intestacy_probate_gates": ("hk_intestacy_probate_eval", "hk_cap73_intestate_estate_eval", "hk_small_estate_probate_eval"),
    "cap163_money_lenders_caps": ("hk_money_lenders_eval", "hk_cap163_effective_rate_eval", "hk_loan_usury_cap_eval"),
    "employment_tribunal_router": ("hk_employment_tribunal_eval", "hk_labour_tribunal_mecab_eval", "hk_cap25_cap453_router_eval"),
    "cap7_tenancy_cr109_forfeiture": ("hk_tenancy_cr109_eval", "hk_cap7_forfeiture_eval", "hk_residential_lease_cr109_eval"),
    "cap123_mbis_mwis_cap572": ("hk_building_safety_eval", "hk_mbis_mwis_inspection_eval", "hk_cap572_fire_safety_eval"),
    "cap545_compulsory_sale": ("hk_compulsory_sale_eval", "hk_cap545_compulsory_sale_eval", "hk_redevelopment_threshold_eval"),
    "cap237_240_375_traffic_penalties": ("hk_traffic_penalty_eval", "hk_fixed_penalty_dop_eval", "hk_pplate_disqualification_eval"),
    "cap486_pdpo_compliance": ("hk_pdpo_compliance_eval", "hk_cap486_dar_doxxing_eval", "hk_privacy_direct_marketing_eval"),
    "cap192_maintenance_enforcement": ("hk_maintenance_arrears_eval", "hk_cap192_maintenance_eval", "hk_attachment_of_income_eval"),
    "cap330_frt_ev": ("hk_ev_one_for_one_frt_eval", "hk_cap330_first_registration_tax_eval"),
    "cap109_dutiable_commodities": ("hk_customs_duty_eval", "hk_cap109_liquor_tobacco_duty_eval", "hk_duty_free_allowance_eval"),
    "cap6_cap32_insolvency": ("hk_insolvency_gates_eval", "hk_bankruptcy_winding_up_eval", "hk_statutory_demand_eval"),
    "cap656_stablecoin_frs": ("hk_cap656_stablecoin_eval", "hk_hkma_stablecoin_issuer_eval"),
    "cap485_mpf_default_withdrawal": ("hk_cap485_surcharge_withdrawal_eval", "hk_mpf_early_withdrawal_eval"),
    "cap41_ia_levy_cobp": ("hk_insurance_levy_eval", "hk_card_unauthorized_loss_eval"),
    "cap622_part5_share_capital": ("hk_cap622_capital_reduction_eval", "hk_financial_assistance_s283_eval"),
    "immd_specified_scheme_fees_2025": ("hk_visa_fee_2025_eval", "hk_talent_visa_fee_eval"),
    "hkex_public_float_2026": ('hk_listing_public_float_eval', 'hk_public_float_shortfall_eval'),
    "hkpc_bud_grant_sunset_gates": ('hk_bud_fund_easy_bud_eval', 'hk_tvp_emf_grant_eval'),
    "cap652_cispo_payment_security": ('hk_construction_security_of_payment_eval', 'hk_cispo_adjudication_eval'),
    "sfc_takeovers_r26": ("hk_takeovers_code_eval", "hk_mandatory_offer_eval"),
    "cap571_part_xv_doi": ("hk_disclosure_of_interests_eval", "hk_sfo_part15_eval"),
    "cap112_rd_patent_box": ("hk_rd_deduction_eval", "hk_patent_box_eval"),
    "cap57_sickness_maternity_paternity": (
        "hk_sickness_allowance_eval",
        "hk_maternity_leave_eval",
        "hk_paternity_leave_eval",
    ),
    "cap619_competition_sme_gates": ("hk_competition_sme_eval", "hk_cap619_conduct_eval"),
    "cap344_bmo_procurement": ("hk_bmo_procurement_eval", "hk_cap344_oc_eval"),
    "cap112_fsie_participation": ("hk_fsie_exemption_eval", "hk_cap112_fsie_eval", "hk_participation_exemption_eval"),
    "cap112_provisional_surcharge": ("hk_provisional_tax_holdover_eval", "hk_ird_surcharge_eval", "hk_cap112_s82a_penalty_eval"),
    "cap348_cap140_hat_apdt": ("hk_hat_apdt_eval", "hk_hotel_accommodation_tax_eval", "hk_air_departure_tax_eval"),
    "cap57_notice_layoff_gates": ("hk_cap57_notice_layoff_eval", "hk_wages_in_lieu_eval", "hk_statutory_layoff_eval"),
    "cap622_redomiciliation_dereg": ("hk_cap622_redomiciliation_eval", "hk_company_redomiciliation_eval", "hk_cap622_deregistration_eval"),
    "cap347_cap336_limitation_forum": ("hk_limitation_civil_forum_eval", "hk_cap347_limitation_eval", "hk_cap336_district_court_eval"),
    "cap621_first_hand_sales": ("hk_first_hand_sales_eval", "hk_cap621_pasp_forfeiture_eval", "hk_srpa_disclosure_clocks_eval"),
    "cap128_land_registration": ("hk_land_registration_eval", "hk_cap128_priority_eval", "hk_land_registry_fee_eval"),
    "hkex_listing_eligibility_18c": ("hk_hkex_listing_eligibility_eval", "hk_hkex_lr805_eval", "hk_hkex_ch18c_eval"),
    "cap584_svf_licensing_float": ("hk_svf_licensing_eval", "hk_cap584_svf_eval", "hk_svf_float_kyc_eval"),
}

_ROADMAP_CACHE_LOCK = threading.Lock()
_ROADMAP_MODULES_CACHE: tuple[Path, tuple[dict[str, Any], ...]] | None = None

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_rules_demand_index",
        "description": (
            "Zero-PII Hong Kong Agentic Statutory Demand Index (MIT). "
            "Returns aggregated process-memory tool-call shares, stale-weight trap rates in integer basis points, "
            "unmapped unknown hk_* slug counts, and roadmap.json chapters ranked by observed unfulfilled hk_* calls."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "pillar": {
                    "type": "string",
                    "enum": list(PILLAR_FILTERS),
                    "default": "all",
                },
                "top_n": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 25,
                    "default": 10,
                },
                "include_live": {
                    "type": "boolean",
                    "default": False,
                    "description": "Include already-live roadmap chapters in roadmap_demand_ranking (default false).",
                },
            },
        },
    }
]


def _resolve_roadmap_path() -> Path | None:
    from hk_rules_mcp import mcp_server

    repo_candidate = mcp_server.REPO_ROOT / "roadmap.json"
    if repo_candidate.is_file():
        return repo_candidate
    bundled_candidate = Path(__file__).resolve().parent.parent / "_data" / "roadmap.json"
    if bundled_candidate.is_file():
        return bundled_candidate
    return None


def _load_roadmap_modules() -> tuple[dict[str, Any], ...]:
    global _ROADMAP_MODULES_CACHE
    roadmap_path = _resolve_roadmap_path()
    if roadmap_path is None:
        return ()
    with _ROADMAP_CACHE_LOCK:
        if _ROADMAP_MODULES_CACHE is None or _ROADMAP_MODULES_CACHE[0] != roadmap_path:
            roadmap_doc = json.loads(roadmap_path.read_text(encoding="utf-8"))
            modules = tuple(
                dict(mod)
                for mod in roadmap_doc.get("modules", ())
                if isinstance(mod, dict) and isinstance(mod.get("id"), str)
            )
            _ROADMAP_MODULES_CACHE = (roadmap_path, modules)
        return copy.deepcopy(_ROADMAP_MODULES_CACHE[1])


def eval_demand_index_snapshot(
    *,
    pillar: str = "all",
    top_n: int = 10,
    include_live: bool = False,
    total_calls: int = 0,
    stale_fired: int = 0,
    unmapped_unknown_calls: int = 0,
    calls_by_tool: dict[str, int] | None = None,
    unknown_counts: dict[str, int] | None = None,
    roadmap_modules: tuple[dict[str, Any], ...] | list[dict[str, Any]] | None = None,
    known_tool_names: set[str] | frozenset[str] | None = None,
) -> dict[str, Any]:
    if pillar not in PILLAR_FILTERS:
        raise ValueError(f"Unsupported pillar filter: {pillar!r}")
    if isinstance(top_n, bool) or not isinstance(top_n, int) or not (1 <= top_n <= 25):
        raise ValueError(f"top_n out of range (1..25): {top_n!r}")
    if total_calls < 0 or stale_fired < 0 or unmapped_unknown_calls < 0:
        raise ValueError("Telemetry counts must be non-negative.")

    live_map = dict(calls_by_tool or {})
    unk_map = dict(unknown_counts or {})
    if known_tool_names is None:
        from hk_rules_mcp import mcp_server

        known_names: set[str] | frozenset[str] = mcp_server.KNOWN_TOOL_NAMES
    else:
        known_names = known_tool_names
    modules = _load_roadmap_modules() if roadmap_modules is None else roadmap_modules

    stale_rate_bps = (stale_fired * 10_000) // total_calls if total_calls > 0 else 0

    ranked_chapters: list[dict[str, Any]] = []
    for mod in modules:
        cid = str(mod["id"])
        entry_pillar = str(mod.get("pillar", ""))
        status = str(mod.get("status", "unclaimed"))
        if not include_live and status == "live":
            continue
        if pillar != "all" and entry_pillar != pillar:
            continue
        raw_slugs = mod.get("candidate_slugs")
        source_slugs = raw_slugs if isinstance(raw_slugs, list) else CANDIDATE_SLUGS_BY_CHAPTER.get(cid, ())
        slugs = [s for s in source_slugs if isinstance(s, str) and s not in known_names]
        observed_hits = sum(int(unk_map.get(s, 0)) for s in slugs)
        ranked_chapters.append(
            {
                "chapter_id": cid,
                "pillar": entry_pillar,
                "cap": str(mod.get("cap", "")),
                "title_en": str(mod.get("title_en", "")),
                "status": status,
                "candidate_slugs": slugs,
                "observed_unfulfilled_calls": observed_hits,
            }
        )

    ranked_chapters.sort(key=lambda r: (-int(r["observed_unfulfilled_calls"]), str(r["chapter_id"])))

    ranked_live_tools = [
        {
            "tool": tname,
            "calls": int(cnt),
            "share_bps": (int(cnt) * 10_000) // total_calls if total_calls > 0 else 0,
        }
        for tname, cnt in sorted(live_map.items(), key=lambda kv: (-int(kv[1]), str(kv[0])))
        if int(cnt) > 0
    ]

    return {
        "ok": True,
        "rule_id": "hk_rules.agent_economics.demand_index",
        "regime_applied": "hk_agentic_statutory_demand_index_mit",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": list(DEMAND_INDEX_LEAN_THEOREMS),
        "dataset_name": "Hong Kong Agentic Statutory Demand Index",
        "schema_version": "1.0.0",
        "license": "MIT",
        "pii_policy": "zero_payload_values_recorded",
        "scope_note": (
            "Zero-PII aggregate process-memory MCP/REST tool-call shares, stale-weight trap rates (bps), "
            "and unfulfilled hk_* slug counts mapped against roadmap.json."
        ),
        "live_window": {
            "window_scope": "process_memory_since_start",
            "total_calls": total_calls,
            "stale_weight_warnings_fired": stale_fired,
            "stale_trap_rate_bps": stale_rate_bps,
            "top_live_tools": ranked_live_tools[:top_n],
            "unmapped_unknown_calls": unmapped_unknown_calls,
            "unmapped_unknown_slugs": [],
        },
        "roadmap_demand_ranking": ranked_chapters[:top_n],
        "fact_provenance": [],
    }


def handle_demand_index(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    pillar_filter = req_enum(arguments, "pillar", PILLAR_FILTERS, default="all")
    top_n = req_int(arguments, "top_n", default=10, min_val=1, max_val=25)
    include_live = req_bool(arguments, "include_live", default=False)

    telem = mcp_server.TELEMETRY.summary()
    return eval_demand_index_snapshot(
        pillar=pillar_filter,
        top_n=top_n,
        include_live=include_live,
        total_calls=int(telem.get("total_calls", 0)),
        stale_fired=int(telem.get("stale_weight_warnings_fired", 0)),
        unmapped_unknown_calls=int(telem.get("unmapped_unknown_calls", 0)),
        calls_by_tool=telem.get("calls_by_tool", {}),
        unknown_counts=mcp_server.TELEMETRY.unknown_tool_counts_snapshot(),
        roadmap_modules=_load_roadmap_modules(),
        known_tool_names=mcp_server.KNOWN_TOOL_NAMES,
    )


HANDLERS = {"hk_rules_demand_index": handle_demand_index}
