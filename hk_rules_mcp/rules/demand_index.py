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
    "welfare_oala_wfa_cliff_2026": ("hk_working_family_allowance_eval",),
    "cap57_eoy_deductions_wages": ("hk_end_of_year_payment_eval", "hk_wage_deduction_s32_eval"),
    "fdh_id407_statutory_package": ("hk_foreign_domestic_helper_eval", "hk_id407_maw_eval"),
    "cap73_intestacy_probate_gates": ("hk_cap73_intestate_estate_eval", "hk_small_estate_probate_eval"),
    "cap163_money_lenders_caps": ("hk_cap163_effective_rate_eval", "hk_loan_usury_cap_eval"),
    "employment_tribunal_router": ("hk_labour_tribunal_mecab_eval", "hk_cap25_cap453_router_eval"),
    "cap7_tenancy_cr109_forfeiture": ("hk_cap7_forfeiture_eval", "hk_residential_lease_cr109_eval"),
    "cap123_mbis_mwis_cap572": ("hk_mbis_mwis_inspection_eval", "hk_cap572_fire_safety_eval"),
    "cap545_compulsory_sale": ("hk_cap545_compulsory_sale_eval", "hk_redevelopment_threshold_eval"),
    "cap237_240_375_traffic_penalties": ("hk_fixed_penalty_dop_eval", "hk_pplate_disqualification_eval"),
    "cap486_pdpo_compliance": ("hk_cap486_dar_doxxing_eval", "hk_privacy_direct_marketing_eval"),
    "corridor_hk_sg_uk_privacy": ("hk_sg_uk_privacy_corridor_eval", "hk_data_breach_corridor_eval"),
    "cap192_maintenance_enforcement": ("hk_cap192_maintenance_eval", "hk_attachment_of_income_eval"),
    "cap330_frt_ev": ("hk_ev_one_for_one_frt_eval", "hk_cap330_first_registration_tax_eval"),
    "cap109_dutiable_commodities": ("hk_cap109_liquor_tobacco_duty_eval", "hk_duty_free_allowance_eval"),
    "cap6_cap32_insolvency": ("hk_bankruptcy_winding_up_eval", "hk_statutory_demand_eval"),
    "cap656_stablecoin_frs": ("hk_cap656_stablecoin_eval", "hk_hkma_stablecoin_issuer_eval"),
    "cap656_cap615_va_2026_updates": ("hk_relevant_stablecoin_exemption_eval", "hk_va_cyber_circular_eval"),
    "cap485_mpf_default_withdrawal": ("hk_cap485_surcharge_withdrawal_eval", "hk_mpf_early_withdrawal_eval"),
    "cap41_ia_levy_cobp": ("hk_insurance_levy_eval", "hk_card_unauthorized_loss_eval"),
    "cap41_rbc_intermediary_gates": ("hk_cap41_rbc_eval", "hk_ia_intermediary_cpd_eval"),
    "cap615_tcsp_dpms_licensing_gates": ("hk_tcsp_licence_eval", "hk_dpms_cash_cliff_eval"),
    "cap622_part5_share_capital": ("hk_cap622_capital_reduction_eval", "hk_financial_assistance_s283_eval"),
    "immd_specified_scheme_fees_2025": ("hk_visa_fee_2025_eval", "hk_talent_visa_fee_eval"),
    "hkex_public_float_2026": ('hk_listing_public_float_eval', 'hk_public_float_shortfall_eval'),
    "hkpc_bud_grant_sunset_gates": ('hk_bud_fund_easy_bud_eval', 'hk_tvp_emf_grant_eval'),
    "cap652_cispo_payment_security": ('hk_construction_security_of_payment_eval', 'hk_cispo_adjudication_eval'),
    "cap653_pcicso_gates": ("hk_pcicso_eval", "hk_cap653_critical_infra_eval"),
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
    "cap112_provisional_surcharge": ("hk_ird_surcharge_eval", "hk_cap112_s82a_penalty_eval"),
    "cap348_cap140_hat_apdt": ("hk_hotel_accommodation_tax_eval", "hk_air_departure_tax_eval"),
    "cap57_notice_layoff_gates": ("hk_wages_in_lieu_eval", "hk_statutory_layoff_eval"),
    "cap621_first_hand_sales": ("hk_cap621_pasp_forfeiture_eval", "hk_srpa_disclosure_clocks_eval"),
    "cap128_land_registration": ("hk_cap128_priority_eval", "hk_land_registry_fee_eval"),
    "cap112_transfer_pricing_docs": ("hk_transfer_pricing_docs_eval", "hk_cbcr_reporting_eval"),
    "cap645_mainland_judgments_enforcement": ("hk_mainland_judgment_enforcement_eval", "hk_cap645_reciprocal_eval"),
    "cap622_nonhk_charges_deadlines": ("hk_charge_registration_nm1_eval", "hk_nonhk_annual_return_nn3_eval"),
    "cap609_arbitration_o22_costs": ("hk_cap609_deadlines_eval", "hk_o22_sanctioned_offer_eval"),
    "cap362_tdo_penalties_enforcement": ("hk_tdo_unfair_trade_eval", "hk_cap362_prosecution_limit_eval"),
    "cap588_afrc_pie_gates": ("hk_cap588_afrc_eval", "hk_afrc_pie_levy_eval"),
    "cap155s_banking_exposure_capital": ("hk_cap155s_banking_eval", "hk_cap155_ai_tier_eval"),
    "cap159_solicitors_accounts_admission": ("hk_cap159_accountants_report_eval", "hk_solicitors_cpd_eval"),
    "cap528_copyright_duration": ("hk_copyright_duration_eval", "hk_public_domain_eval"),
    "cap511_estate_agents_gates": ("hk_cap511_eaa_eval", "hk_estate_agent_licence_eval"),
    "cap637_lpf_ofc_gates": ("hk_lpf_ofc_eval", "hk_cap637_lpf_eval"),
    "cap622_resolutions_scr_gates": ("hk_cap622_resolution_eval", "hk_scr_register_eval"),
    "cap559_cap514_ip_deadlines": ("hk_trademark_renewal_eval", "hk_patent_deadline_eval"),
    "cap553_eto_esignature_exclusions": ("hk_eto_esignature_eval", "hk_cap553_exclusions_eval"),
    "cap112_iba_cba_losses_donations": ("hk_iba_cba_eval", "hk_charitable_donations_eval", "hk_tax_loss_s19c_eval"),
    "cap639_mainland_matrimonial_enforcement": ("hk_cap639_eval", "hk_mainland_divorce_recognition_eval"),
    "cap615_vatp_licensing_custody": ("hk_vatp_licensing_eval", "hk_sfc_vatp_custody_eval"),
    "hkex_equity_mandates_treasury_2024": ("hk_treasury_shares_eval", "hk_ipo_lockup_eval"),
    "cap201_pobo_bribery_advantages": ("hk_pobo_penalty_eval", "hk_pobo_advantage_eval"),
    "cap59_cap509_osh_penalties_2023": ("hk_fiuo_penalty_2023_eval", "hk_osho_9m_bar_eval"),
    "cap571_market_misconduct_inside_info": ("hk_market_misconduct_mmt_eval", "hk_s307b_inside_info_eval"),
    "cap571_sfc_licensing_cpt_ro": ("hk_sfc_licensing_eval", "hk_cap571_ro_cpt_eval"),
    "cap629_cap60_cbni_trade_declarations": ("hk_cbni_declaration_eval", "hk_trade_declaration_eval"),
    "cap622_directors_loans_fair_dealing": ("hk_cap622_directors_loans_eval", "hk_director_loan_s505_eval"),
    "cap571aj_short_position_reporting": ("hk_short_position_reporting_eval", "hk_short_position_eval"),
    "cap571t_icf_compensation_levy": ("hk_icf_compensation_eval", "hk_cap571t_levy_eval"),
    "corridor_hk_sg_uk_employment_termination": ("hk_sg_uk_employment_termination_eval", "hk_corridor_employment_eval"),
    "cap480_cap487_eoc_discrimination_claims": ("hk_eoc_discrimination_eval", "hk_cap480_cap487_limitation_eval"),
    "cap219_conveyancing_title_root_15yr": ("hk_cap219_good_root_eval", "hk_cap219_deed_formalities_eval"),
    "cap628_fi_resolution_lac_stay": ("hk_cap628_firo_stay_eval", "hk_cap628b_lac_eval"),
    "cap456_cap424_consumer_product_safety": ("hk_consumer_goods_safety_eval", "hk_cap424_phthalate_eval"),
    "cap155q_banking_liquidity_lcr_nsfr": ("hk_cap155q_liquidity_eval", "hk_lcr_nsfr_eval"),
    "cap155l_basel_capital_buffers": ("hk_cap155l_basel_eval", "hk_basel_output_floor_eval"),
    "cap571i_cap571h_client_money_securities": ("hk_client_money_segregation_eval", "hk_cap571h_repledge_eval"),
    "cap571_s103_offers_investments_prospectus": ("hk_s103_public_offer_eval", "hk_cap32_sch17_prospectus_eval"),
    "cap571_otc_derivatives_reporting_clearing": (
        "hk_otc_derivatives_reporting_eval",
        "hk_cap571an_clearing_eval",
    ),
    "hkex_ch13_results_blackout_deadlines": ("hk_hkex_ch13_results_deadline_eval", "hk_hkex_app_c3_blackout_eval"),
    "hkex_ch17_share_schemes_2023": ("hk_ch17_share_scheme_eval", "hk_share_award_vesting_eval"),
    "hkex_ch18b_spac_de_spac_gates": ("hk_spac_ipo_eval", "hk_despac_pipe_eval"),
    "hkex_ch37_debt_issues_pi_only": ("hk_ch37_debt_eval", "hk_hkex_debt_listing_eval"),
    "cap622_directors_disqualification_books": (
        "hk_cap32_disqualification_eval",
        "hk_cap622_accounting_records_eval",
    ),
    "cap117_s45_reit_relief_2026": ("hk_cap117_s45_eval", "hk_reit_stamp_duty_waiver_eval"),
    "cap155_two_tier_banking_reform": ("hk_cap155_two_tier_eval", "hk_dtc_to_rlb_conversion_eval"),
    "cap4a_judgment_execution": ("hk_writ_of_execution_leave_eval", "hk_garnishee_charging_order_eval"),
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
