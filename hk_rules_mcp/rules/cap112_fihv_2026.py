"""Cap. 112 Schedule 16E (2026 Reform) Family Office FIHV/FSPE Exemption, Uncapped Precious Metals & Bullion Round-Trip."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.engine import format_hkd
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_int

FACT_FILE = "facts/cap112_funds_2026.json"
PACK = "funds"
STATUTORY_CUTOFFS = {"cap112_fihv_sch16e_reform_2026": "2025-04-01"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_fihv_family_office_eval",
        "description": (
            "Deterministic Hong Kong Cap. 112 ss.40AV-40AW & Schedule 16E Family-owned Investment "
            "Holding Vehicle (FIHV) and FSPE 0% Profits Tax concession evaluator (9 Dec 2026 Amendment "
            "Ordinance, retroactive from YoA 2025/26). Enforces >=95% family ownership vs. s.88 charity "
            "75%/25% carve-out, 3-year HK$240M SAVR look-back across up to 50 FIHVs, 2-FTE / HK$2M SFO "
            "substance, uncapped precious metals (9 Dec 2026 CSA), asset-level HK sleeve isolation, and "
            "20% / associate HK bullion-dealer round-tripping attribution."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "family_ownership_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "Beneficial interest held by members of the single family in basis points (0..10000).",
                },
                "s88_charity_ownership_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "Beneficial interest held by Cap. 112 s.88 tax-exempt charitable entities in basis points (default 0).",
                },
                "fihv_count_under_sfo": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 500,
                    "description": "Number of FIHVs managed by the same Single Family Office electing Schedule 16E (capped at 50; default 1).",
                },
                "current_nav_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Aggregate Schedule 16C net asset value across the family's FIHVs in the current basis period in HK cents.",
                },
                "prior_yr1_nav_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Aggregate Schedule 16C NAV in preceding basis period 1 in HK cents (default 0).",
                },
                "prior_yr2_nav_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Aggregate Schedule 16C NAV in preceding basis period 2 in HK cents (default 0).",
                },
                "sfo_hk_qualified_employees": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Average full-time qualified Hong Kong employees of the eligible Single Family Office.",
                },
                "sfo_hk_opex_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Annual Hong Kong operating expenditure of the eligible Single Family Office in HK cents.",
                },
                "hk_managed_sch16c_non_bullion_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "HK-managed qualifying Schedule 16C profits excluding precious metals in HK cents.",
                },
                "hk_managed_precious_metals_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "HK-managed physical and financial precious-metal profits in HK cents (uncapped under 9 Dec 2026 CSA; default 0).",
                },
                "overseas_managed_sleeve_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Overseas-managed asset sleeve profits in HK cents (isolated without tainting HK sleeves; default 0).",
                },
                "hk_bullion_dealer_interest_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "Beneficial interest (in bps) held by a family member carrying on a HK precious-metal trading business (default 0).",
                },
                "hk_bullion_dealer_is_associate_or_controller": {
                    "type": "boolean",
                    "description": "True if the HK bullion-trading person is an associate or exercises control/significant influence over the FIHV/FSPE.",
                },
            },
            "required": [
                "family_ownership_bps",
                "current_nav_cents",
                "sfo_hk_qualified_employees",
                "sfo_hk_opex_cents",
                "hk_managed_sch16c_non_bullion_profit_cents",
            ],
        },
    }
]


def eval_fihv_family_office(
    *,
    family_ownership_bps: int,
    current_nav_cents: int,
    sfo_hk_qualified_employees: int,
    sfo_hk_opex_cents: int,
    hk_managed_sch16c_non_bullion_profit_cents: int,
    s88_charity_ownership_bps: int = 0,
    fihv_count_under_sfo: int = 1,
    prior_yr1_nav_cents: int = 0,
    prior_yr2_nav_cents: int = 0,
    hk_managed_precious_metals_profit_cents: int = 0,
    overseas_managed_sleeve_profit_cents: int = 0,
    hk_bullion_dealer_interest_bps: int = 0,
    hk_bullion_dealer_is_associate_or_controller: bool = False,
) -> dict[str, Any]:
    if not (0 <= family_ownership_bps <= 10_000) or not (0 <= s88_charity_ownership_bps <= 10_000):
        raise ValueError("Ownership basis points must be in 0..10000.")
    if family_ownership_bps + s88_charity_ownership_bps > 10_000:
        raise ValueError("family_ownership_bps + s88_charity_ownership_bps cannot exceed 10000 bps (100%).")
    if not (0 <= hk_bullion_dealer_interest_bps <= 10_000):
        raise ValueError("hk_bullion_dealer_interest_bps must be in 0..10000.")
    if fihv_count_under_sfo < 1:
        raise ValueError("fihv_count_under_sfo must be >= 1.")
    if (
        current_nav_cents < 0
        or prior_yr1_nav_cents < 0
        or prior_yr2_nav_cents < 0
        or sfo_hk_qualified_employees < 0
        or sfo_hk_opex_cents < 0
        or hk_managed_sch16c_non_bullion_profit_cents < 0
        or hk_managed_precious_metals_profit_cents < 0
        or overseas_managed_sleeve_profit_cents < 0
    ):
        raise ValueError("NAV, employee, OPEX, and profit inputs must be non-negative integers.")

    schedule = load_fact_json(FACT_FILE)
    std_fam_bps = int(schedule["fihv_standard_family_ownership_min_bps"])
    char_fam_bps = int(schedule["fihv_charity_split_family_min_bps"])
    char_max_bps = int(schedule["fihv_charity_split_s88_max_bps"])
    char_comb_bps = int(schedule["fihv_charity_split_combined_min_bps"])
    savr_min = int(schedule["savr_min_nav_cents"])
    min_emps = int(schedule["substance_min_qualified_hk_employees"])
    min_opex = int(schedule["substance_min_hk_annual_opex_cents"])
    max_fihvs = int(schedule["fihv_max_vehicles_under_sfo"])
    bullion_thresh_bps = int(schedule["roundtrip_specific_precious_metals_threshold_bps"])
    corp_tax_bps = int(schedule["corporate_standard_profits_tax_bps"])

    ownership_test_passed = family_ownership_bps >= std_fam_bps or (
        0 < s88_charity_ownership_bps <= char_max_bps
        and family_ownership_bps >= char_fam_bps
        and (family_ownership_bps + s88_charity_ownership_bps) >= char_comb_bps
    )
    max_3yr_nav_cents = max(current_nav_cents, prior_yr1_nav_cents, prior_yr2_nav_cents)
    savr_240m_passed = max_3yr_nav_cents >= savr_min
    sfo_substance_passed = sfo_hk_qualified_employees >= min_emps and sfo_hk_opex_cents >= min_opex
    fihv_cap_50_passed = fihv_count_under_sfo <= max_fihvs

    eligible = ownership_test_passed and savr_240m_passed and sfo_substance_passed and fihv_cap_50_passed

    if eligible:
        fihv_exempt_profit_cents = (
            hk_managed_sch16c_non_bullion_profit_cents + hk_managed_precious_metals_profit_cents
        )
        bullion_triggered = hk_bullion_dealer_interest_bps >= bullion_thresh_bps or (
            hk_bullion_dealer_is_associate_or_controller and hk_bullion_dealer_interest_bps > 0
        )
        bullion_roundtrip_attributed_cents = (
            (hk_managed_precious_metals_profit_cents * hk_bullion_dealer_interest_bps) // 10_000
            if bullion_triggered
            else 0
        )
        net_tax_free_profit_cents = fihv_exempt_profit_cents - bullion_roundtrip_attributed_cents
        corporate_tax_saved_at_16_5pct_cents = (net_tax_free_profit_cents * corp_tax_bps) // 10_000
    else:
        fihv_exempt_profit_cents = 0
        bullion_roundtrip_attributed_cents = 0
        net_tax_free_profit_cents = 0
        corporate_tax_saved_at_16_5pct_cents = 0

    overseas_non_exempt_sleeve_cents = overseas_managed_sleeve_profit_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "ird.cap112.fihv_2026",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.IRD.Fihv2026.fihv_uncapped_precious_metals_and_no_5pct_taint_cliff",
            "HKRules.Rules.IRD.Fihv2026.fihv_savr_3yr_lookback_rescues_drawdown",
            "HKRules.Rules.IRD.Fihv2026.fihv_bullion_roundtrip_isolates_non_bullion_sleeve",
            "HKRules.Rules.IRD.Fihv2026.fihv_overseas_sleeve_non_tainting",
            "HKRules.Rules.IRD.Fihv2026.fihv_s88_charity_75_25_carveout_sound",
        ],
        "regime_applied": (
            "Cap. 112 ss.40AV-40AW & Schedule 16E FIHV/FSPE 0% Profits Tax Concession "
            "(9 Dec 2026 Amendment Ordinance: 21 Schedule 16C classes, uncapped precious metals, "
            "5% incidental cap abolished, 20% HK bullion round-tripping attribution)"
        ),
        "ownership_test_passed": ownership_test_passed,
        "savr_240m_passed": savr_240m_passed,
        "savr_3yr_max_nav_cents": max_3yr_nav_cents,
        "sfo_substance_passed": sfo_substance_passed,
        "fihv_cap_50_passed": fihv_cap_50_passed,
        "eligible": eligible,
        "fihv_exempt_profit_cents": fihv_exempt_profit_cents,
        "fihv_exempt_profit_hkd": format_hkd(fihv_exempt_profit_cents),
        "overseas_non_exempt_sleeve_cents": overseas_non_exempt_sleeve_cents,
        "bullion_roundtrip_attributed_cents": bullion_roundtrip_attributed_cents,
        "net_tax_free_profit_cents": net_tax_free_profit_cents,
        "net_tax_free_profit_hkd": format_hkd(net_tax_free_profit_cents),
        "corporate_tax_saved_at_16_5pct_cents": corporate_tax_saved_at_16_5pct_cents,
        "corporate_tax_saved_at_16_5pct_hkd": format_hkd(corporate_tax_saved_at_16_5pct_cents),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }

    if eligible and bullion_roundtrip_attributed_cents > 0:
        res["stale_weight_warning"] = (
            "While the 9 Dec 2026 CSA removed the 20% portfolio cap on FIHV precious metals, "
            "the specific anti-round-tripping provision attributes the precious-metal profit share "
            "back to an HK bullion-trading family member (>=20% interest or associate/controller)."
        )
    elif eligible and hk_managed_precious_metals_profit_cents * 5 > fihv_exempt_profit_cents:
        res["stale_weight_warning"] = (
            "9 Dec 2026 Committee Stage Amendments deleted the June 2026 Bill's draft 20% precious-metals "
            "cap and abolished the 5% incidental interest cap for Schedule 16E FIHVs from YoA 2025/26."
        )
    elif eligible and current_nav_cents < savr_min <= max_3yr_nav_cents:
        res["stale_weight_warning"] = (
            "Schedule 16E tests the HK$240M minimum NAV requirement across the current or either "
            "of the 2 immediately preceding basis periods, preserving eligibility through temporary drawdowns."
        )
    return res


def handle_hk_fihv_family_office_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    fam_bps = req_int(arguments, "family_ownership_bps", min_val=0, max_val=10_000)
    char_bps = req_int(arguments, "s88_charity_ownership_bps", default=0, min_val=0, max_val=10_000)
    fihv_cnt = req_int(arguments, "fihv_count_under_sfo", default=1, min_val=1, max_val=500)
    curr_nav = req_int(arguments, "current_nav_cents", min_val=0)
    p1_nav = req_int(arguments, "prior_yr1_nav_cents", default=0, min_val=0)
    p2_nav = req_int(arguments, "prior_yr2_nav_cents", default=0, min_val=0)
    emps = req_int(arguments, "sfo_hk_qualified_employees", min_val=0)
    opex = req_int(arguments, "sfo_hk_opex_cents", min_val=0)
    non_bul = req_int(arguments, "hk_managed_sch16c_non_bullion_profit_cents", min_val=0)
    bul_prof = req_int(arguments, "hk_managed_precious_metals_profit_cents", default=0, min_val=0)
    ov_prof = req_int(arguments, "overseas_managed_sleeve_profit_cents", default=0, min_val=0)
    bul_bps = req_int(arguments, "hk_bullion_dealer_interest_bps", default=0, min_val=0, max_val=10_000)
    bul_assoc = req_bool(arguments, "hk_bullion_dealer_is_associate_or_controller", default=False)
    return eval_fihv_family_office(
        family_ownership_bps=fam_bps,
        s88_charity_ownership_bps=char_bps,
        fihv_count_under_sfo=fihv_cnt,
        current_nav_cents=curr_nav,
        prior_yr1_nav_cents=p1_nav,
        prior_yr2_nav_cents=p2_nav,
        sfo_hk_qualified_employees=emps,
        sfo_hk_opex_cents=opex,
        hk_managed_sch16c_non_bullion_profit_cents=non_bul,
        hk_managed_precious_metals_profit_cents=bul_prof,
        overseas_managed_sleeve_profit_cents=ov_prof,
        hk_bullion_dealer_interest_bps=bul_bps,
        hk_bullion_dealer_is_associate_or_controller=bul_assoc,
    )


HANDLERS = {"hk_fihv_family_office_eval": handle_hk_fihv_family_office_eval}
