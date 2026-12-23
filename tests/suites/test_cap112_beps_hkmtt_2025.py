"""Tier 2 boundary sweeps, SBIE 2025-2033+ ladder tests, Safe Harbour +/- 1-cent cliffs, and HTTP 422 validation for Cap. 112 Part 4AA BEPS HKMTT (?packs=accounting)."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap112_beps_hkmtt_2025 import eval_hkmtt_pillar2

IN_SCOPE_REVS = [80_000_000_000, 78_000_000_000, 72_000_000_000, 70_000_000_000]
LARGE_GROUP = {
    "fiscal_year_start_date": "2025-01-01",
    "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000] * 4,
    "net_globe_income_hkd_cents": 10_000_000_000,
    "adjusted_covered_taxes_hkd_cents": 1_000_000_000,
    "eligible_payroll_hkd_cents": 0,
    "eligible_tangible_assets_hkd_cents": 0,
}


def test_cap112_hkmtt_accounting_pack_discovery_and_manifest() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        acc_resp = client.post("/mcp?packs=accounting", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert acc_resp.status_code == 200
        tools = {t["name"]: t for t in acc_resp.json()["result"]["tools"]}
        assert "hk_stamp_duty_eval" not in tools
        schema = tools["hk_hkmtt_pillar2_eval"]["inputSchema"]
        flag = schema["properties"]["is_multinational_group"]
        assert "is_multinational_group" not in schema["required"]
        assert flag["type"] == "boolean" and flag["default"] is True
        assert "permanent establishment" in flag["description"].lower()

        manifest_acc = execute_tool("hk_rules_manifest", {"pack": "accounting"})
        assert "hk_hkmtt_pillar2_eval" in manifest_acc["tools"]
        assert (
            manifest_acc["active_statutory_cutoffs"]["cap112_part4aa_beps_hkmtt_commencement"]
            == "2025-01-01"
        )
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap112_hkmtt_large_domestic_group_and_foreign_pe() -> None:
    # Issue #210. A Hong Kong group with a qualifying foreign PE meets Art. 1.2.1.
    mne = execute_tool("hk_hkmtt_pillar2_eval", {**LARGE_GROUP, "is_multinational_group": True})
    assert execute_tool("hk_hkmtt_pillar2_eval", LARGE_GROUP) == mne
    assert mne["in_pillar2_scope"] is True
    # HK$100M x (15% - 10%) = HK$5M, with no substance-based exclusion.
    assert mne["hkmtt_topup_tax_hkd_cents"] == 500_000_000
    assert mne["hkas12_current_topup_provision_hkd_cents"] == 500_000_000
    assert mne["portal_filing_mandatory"] is True
    assert mne["topup_tax_notification_due_months_after_fye"] == 6
    assert mne["topup_tax_return_due_months_after_fye"] == 15
    assert mne["verification_tier"] == "tier3_lean4_proved"
    assert len(mne["lean_theorems"]) == 5

    domestic = execute_tool("hk_hkmtt_pillar2_eval", {**LARGE_GROUP, "is_multinational_group": False})
    assert domestic["years_meeting_750m_eur_threshold"] == 4
    assert domestic["in_pillar2_scope"] is False
    assert domestic["safe_harbour_qualified"] is False
    assert domestic["safe_harbour_basis"] == "none"
    assert domestic["full_globe_calculation_required"] is False
    assert domestic["excess_profit_hkd_cents"] == 0
    assert domestic["hkmtt_topup_tax_hkd_cents"] == 0
    assert domestic["hkas12_current_topup_provision_hkd_cents"] == 0
    assert domestic["portal_filing_mandatory"] is False
    assert domestic["topup_tax_notification_due_months_after_fye"] is None
    assert domestic["topup_tax_return_due_months_after_fye"] is None
    assert domestic["verification_tier"] == "tier2_boundary_swept"
    assert domestic["lean_theorems"] == []
    assert "lean_theorem_kinds" not in domestic


@pytest.mark.parametrize(
    ("start", "is_mne", "scope_if_threshold_met"),
    [
        ("2024-12-31", False, False),
        ("2024-12-31", True, False),
        ("2025-01-01", False, False),
        ("2025-01-01", True, True),
        ("2025-01-02", False, False),
        ("2025-01-02", True, True),
    ],
)
def test_cap112_hkmtt_group_scope_boundaries(start: str, is_mne: bool, scope_if_threshold_met: bool) -> None:
    # One year already qualifies. Vary the second year by one EUR cent around EUR 750M.
    for revenue, years, in_scope in (
        (74_999_999_999, 1, False),
        (75_000_000_000, 2, scope_if_threshold_met),
        (75_000_000_001, 2, scope_if_threshold_met),
    ):
        args = {
            **LARGE_GROUP,
            "fiscal_year_start_date": start,
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, revenue, 0, 0],
            "is_transition_year": True,
        }
        result = execute_tool("hk_hkmtt_pillar2_eval", {**args, "is_multinational_group": is_mne})
        assert result["years_meeting_750m_eur_threshold"] == years
        assert result["in_pillar2_scope"] is in_scope
        assert result["hkmtt_topup_tax_hkd_cents"] == (500_000_000 if in_scope else 0)
        assert result["hkas12_current_topup_provision_hkd_cents"] == (500_000_000 if in_scope else 0)
        assert result["portal_filing_mandatory"] is in_scope
        assert result["topup_tax_notification_due_months_after_fye"] == (6 if in_scope else None)
        assert result["topup_tax_return_due_months_after_fye"] == (18 if in_scope else None)
        if is_mne:
            assert result == execute_tool("hk_hkmtt_pillar2_eval", args)
            assert result["verification_tier"] == "tier3_lean4_proved"
        else:
            assert result["verification_tier"] == "tier2_boundary_swept"
            assert result["lean_theorems"] == []
            assert "lean_theorem_kinds" not in result


def test_cap112_hkmtt_sbie_2025_to_2033_plus_ladder_and_pre2025_date_gate() -> None:
    # 1. Pre-2025-01-01 date gate: FY beginning before 2025-01-01 is outside Part 4AA commencement
    for pre_date in ("2024-01-01", "2024-04-01", "2024-12-31"):
        pre = execute_tool(
            "hk_hkmtt_pillar2_eval",
            {
                "fiscal_year_start_date": pre_date,
                "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
                "cbcr_safe_harbour_elected": False,
                "net_globe_income_hkd_cents": 10_000_000_000,
                "adjusted_covered_taxes_hkd_cents": 500_000_000,
                "eligible_payroll_hkd_cents": 2_000_000_000,
                "eligible_tangible_assets_hkd_cents": 3_000_000_000,
            },
        )
        assert pre["ok"] is True
        assert pre["fiscal_year"] == 2024
        assert pre["years_meeting_750m_eur_threshold"] == 2
        assert pre["in_pillar2_scope"] is False
        assert pre["sbie_payroll_rate_bps"] == 0
        assert pre["sbie_tangible_asset_rate_bps"] == 0
        assert pre["cbcr_simplified_etr_threshold_bps"] is None
        assert pre["safe_harbour_qualified"] is False
        assert pre["safe_harbour_basis"] == "none"
        assert pre["full_globe_calculation_required"] is False
        assert pre["excess_profit_hkd_cents"] == 0
        assert pre["hkmtt_topup_tax_hkd_cents"] == 0
        assert pre["hkas12_current_topup_provision_hkd_cents"] == 0
        assert pre["utpr_in_force"] is False
        assert pre["portal_filing_mandatory"] is False
        assert pre["topup_tax_notification_due_months_after_fye"] is None
        assert pre["topup_tax_return_due_months_after_fye"] is None

    # 2. All 9 SBIE transitional ladder years (2025..2033) + permanent 2034/2040 check
    expected_sbie = [
        (2025, 960, 760, 1600),
        (2026, 940, 740, 1700),
        (2027, 920, 720, None),
        (2028, 900, 700, None),
        (2029, 820, 660, None),
        (2030, 740, 620, None),
        (2031, 660, 580, None),
        (2032, 580, 540, None),
        (2033, 500, 500, None),
        (2034, 500, 500, None),
        (2040, 500, 500, None),
    ]
    prev_topup = 0
    for yr, exp_pay_bps, exp_ast_bps, exp_cbcr_etr_bps in expected_sbie:
        res = execute_tool(
            "hk_hkmtt_pillar2_eval",
            {
                "fiscal_year_start_date": f"{yr}-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
                "cbcr_safe_harbour_elected": False,
                "net_globe_income_hkd_cents": 10_000_000_000,
                "adjusted_covered_taxes_hkd_cents": 1_000_000_000,  # 10% ETR -> 5% top-up on excess profit
                "eligible_payroll_hkd_cents": 5_000_000_000,
                "eligible_tangible_assets_hkd_cents": 10_000_000_000,
            },
        )
        assert res["fiscal_year"] == yr
        assert res["in_pillar2_scope"] is True
        assert res["sbie_payroll_rate_bps"] == exp_pay_bps
        assert res["sbie_tangible_asset_rate_bps"] == exp_ast_bps
        assert res["cbcr_simplified_etr_threshold_bps"] == exp_cbcr_etr_bps

        exp_pay_sbie = (5_000_000_000 * exp_pay_bps) // 10_000
        exp_ast_sbie = (10_000_000_000 * exp_ast_bps) // 10_000
        exp_tot_sbie = exp_pay_sbie + exp_ast_sbie
        exp_excess = 10_000_000_000 - exp_tot_sbie
        exp_topup = (5 * exp_excess) // 100
        assert res["sbie_payroll_hkd_cents"] == exp_pay_sbie
        assert res["sbie_tangible_assets_hkd_cents"] == exp_ast_sbie
        assert res["sbie_total_hkd_cents"] == exp_tot_sbie
        assert res["excess_profit_hkd_cents"] == exp_excess
        assert res["hkmtt_topup_tax_hkd_cents"] == exp_topup
        assert res["hkas12_current_topup_provision_hkd_cents"] == exp_topup
        # As SBIE steps down from 2025 -> 2033, top-up tax monotonically increases and stabilizes at 2033+
        assert res["hkmtt_topup_tax_hkd_cents"] >= prev_topup
        prev_topup = res["hkmtt_topup_tax_hkd_cents"]


def test_cap112_hkmtt_scope_and_safe_harbour_1cent_boundaries() -> None:
    # 1. EUR 750M (75_000_000_000 EUR cents) 2-of-4 scope gate +/- 1-cent cliff
    for second_yr_rev, exp_count, exp_scope in (
        (74_999_999_999, 1, False),
        (75_000_000_000, 2, True),
        (75_000_000_001, 2, True),
    ):
        r = execute_tool(
            "hk_hkmtt_pillar2_eval",
            {
                "fiscal_year_start_date": "2026-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": [
                    80_000_000_000,
                    second_yr_rev,
                    74_999_999_999,
                    0,
                ],
                "cbcr_safe_harbour_elected": False,
                "net_globe_income_hkd_cents": 1_000_000_000,
                "adjusted_covered_taxes_hkd_cents": 100_000_000,
            },
        )
        assert r["years_meeting_750m_eur_threshold"] == exp_count
        assert r["in_pillar2_scope"] is exp_scope
        assert r["portal_filing_mandatory"] is exp_scope

    # 2. De Minimis Safe Harbour strict '<' cliffs: revenue < 1_000_000_000 AND PBT < 100_000_000 EUR cents
    de_minimis_cases = [
        (999_999_999, 99_999_999, True, "de_minimis"),
        (1_000_000_000, 99_999_999, False, "none"),
        (999_999_999, 100_000_000, False, "none"),
        (999_999_999, -50_000_000, True, "de_minimis"),
    ]
    for rev_eur, pbt_eur, exp_sh, exp_basis in de_minimis_cases:
        r = execute_tool(
            "hk_hkmtt_pillar2_eval",
            {
                "fiscal_year_start_date": "2026-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
                "cbcr_safe_harbour_elected": True,
                "cbcr_revenue_eur_cents": rev_eur,
                "cbcr_profit_before_tax_eur_cents": pbt_eur,
                "cbcr_profit_before_tax_hkd_cents": 900_000_000,
                "cbcr_simplified_covered_taxes_hkd_cents": 90_000_000,  # 10% < 17%
                "net_globe_income_hkd_cents": 900_000_000,
                "adjusted_covered_taxes_hkd_cents": 90_000_000,
                "eligible_payroll_hkd_cents": 0,
                "eligible_tangible_assets_hkd_cents": 0,
            },
        )
        assert r["safe_harbour_qualified"] is exp_sh
        assert r["safe_harbour_basis"] == exp_basis

    # 3. Simplified ETR +/- 1-cent cliffs for FY 2025 (16% = 1600 bps) & FY 2026 (17% = 1700 bps)
    # With CbCR PBT = HK$10,000,000 (1_000_000_000 cents):
    #   2025 16% exact tax = 160_000_000 cents
    #   2026 17% exact tax = 170_000_000 cents
    for fy_date, exact_tax in (("2025-01-01", 160_000_000), ("2026-01-01", 170_000_000)):
        for delta, exp_sh in ((-1, False), (0, True), (1, True)):
            r = execute_tool(
                "hk_hkmtt_pillar2_eval",
                {
                    "fiscal_year_start_date": fy_date,
                    "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
                    "cbcr_safe_harbour_elected": True,
                    "cbcr_revenue_eur_cents": 2_000_000_000,  # above De Minimis
                    "cbcr_profit_before_tax_eur_cents": 200_000_000,
                    "cbcr_profit_before_tax_hkd_cents": 1_000_000_000,
                    "cbcr_simplified_covered_taxes_hkd_cents": exact_tax + delta,
                    "net_globe_income_hkd_cents": 1_000_000_000,
                    "adjusted_covered_taxes_hkd_cents": 100_000_000,
                },
            )
            assert r["safe_harbour_qualified"] is exp_sh
            assert r["safe_harbour_basis"] == ("simplified_etr" if exp_sh else "none")

    # 4. Routine Profits +/- 1-cent cliffs & net CbCR loss classification
    # FY 2026: payroll = 1_000_000_000 (9.4% = 94_000_000), assets = 1_000_000_000 (7.4% = 74_000_000)
    # -> sbie_total_hkd_cents = 168_000_000
    for cbcr_pbt, exp_sh, exp_basis in (
        (-50_000_000, True, "routine_profits"),
        (0, True, "routine_profits"),
        (167_999_999, True, "routine_profits"),
        (168_000_000, True, "routine_profits"),
        (168_000_001, False, "none"),
    ):
        r = execute_tool(
            "hk_hkmtt_pillar2_eval",
            {
                "fiscal_year_start_date": "2026-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
                "cbcr_safe_harbour_elected": True,
                "cbcr_revenue_eur_cents": 2_000_000_000,
                "cbcr_profit_before_tax_eur_cents": 200_000_000,
                "cbcr_profit_before_tax_hkd_cents": cbcr_pbt,
                "cbcr_simplified_covered_taxes_hkd_cents": 0,
                "net_globe_income_hkd_cents": 500_000_000,
                "adjusted_covered_taxes_hkd_cents": 0,
                "eligible_payroll_hkd_cents": 1_000_000_000,
                "eligible_tangible_assets_hkd_cents": 1_000_000_000,
            },
        )
        assert r["sbie_total_hkd_cents"] == 168_000_000
        assert r["safe_harbour_qualified"] is exp_sh
        assert r["safe_harbour_basis"] == exp_basis

    # 5. FY 2027+ Transitional CbCR Safe Harbour window closed even when cbcr_safe_harbour_elected=True
    fy2027 = execute_tool(
        "hk_hkmtt_pillar2_eval",
        {
            "fiscal_year_start_date": "2027-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
            "cbcr_safe_harbour_elected": True,
            "cbcr_revenue_eur_cents": 100_000,
            "cbcr_profit_before_tax_eur_cents": 10_000,
            "net_globe_income_hkd_cents": 1_000_000_000,
            "adjusted_covered_taxes_hkd_cents": 100_000_000,
        },
    )
    assert fy2027["cbcr_simplified_etr_threshold_bps"] is None
    assert fy2027["safe_harbour_qualified"] is False
    assert fy2027["full_globe_calculation_required"] is True
    assert fy2027["hkmtt_topup_tax_hkd_cents"] == 50_000_000

    # 6. Omitting cbcr_safe_harbour_elected defaults to False and computes full HKMTT top-up tax (NOT de_minimis / 0)
    omitted_election = execute_tool(
        "hk_hkmtt_pillar2_eval",
        {
            "fiscal_year_start_date": "2026-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
            "net_globe_income_hkd_cents": 1_000_000_000,
            "adjusted_covered_taxes_hkd_cents": 100_000_000,
        },
    )
    assert omitted_election["safe_harbour_qualified"] is False
    assert omitted_election["safe_harbour_basis"] == "none"
    assert omitted_election["full_globe_calculation_required"] is True
    assert omitted_election["hkmtt_topup_tax_hkd_cents"] == 50_000_000

    # 7. cbcr_safe_harbour_elected=True in FY 2025/2026 requires all 4 CbCR fields explicitly
    all_cbcr = {
        "cbcr_revenue_eur_cents": 500_000_000,
        "cbcr_profit_before_tax_eur_cents": 50_000_000,
        "cbcr_profit_before_tax_hkd_cents": 400_000_000,
        "cbcr_simplified_covered_taxes_hkd_cents": 40_000_000,
    }
    for fy_date in ("2025-01-01", "2026-01-01"):
        for missing_field in all_cbcr:
            partial_cbcr = {k: v for k, v in all_cbcr.items() if k != missing_field}
            with pytest.raises(ValueError, match=missing_field):
                eval_hkmtt_pillar2(
                    fiscal_year_start_date=fy_date,
                    preceding_4yr_consolidated_revenues_eur_cents=IN_SCOPE_REVS,
                    cbcr_safe_harbour_elected=True,
                    net_globe_income_hkd_cents=400_000_000,
                    adjusted_covered_taxes_hkd_cents=40_000_000,
                    **partial_cbcr,
                )


def test_cap112_hkmtt_subcent_ceiling_rounding_and_zero_loss_globe() -> None:
    # 1. Exact sub-cent ceiling top-up tax without intermediate ETR rounding drift:
    # net_globe_income = 300, adjusted_covered_taxes = 30 (10%), payroll = 100 in 2033 (5% SBIE = 5)
    # excess_profit = 295 -> exact top-up = (15*300 - 100*30) * 295 / (100*300) = 1500 * 295 / 30000 = 14.75 -> ceil = 15
    ceil_res = execute_tool(
        "hk_hkmtt_pillar2_eval",
        {
            "fiscal_year_start_date": "2033-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
            "cbcr_safe_harbour_elected": False,
            "net_globe_income_hkd_cents": 300,
            "adjusted_covered_taxes_hkd_cents": 30,
            "eligible_payroll_hkd_cents": 100,
        },
    )
    assert ceil_res["sbie_total_hkd_cents"] == 5
    assert ceil_res["excess_profit_hkd_cents"] == 295
    assert ceil_res["hkmtt_topup_tax_hkd_cents"] == 15
    assert ceil_res["hkas12_current_topup_provision_hkd_cents"] == 15

    # Exact 15% boundary +/- 1 cent on adjusted_covered_taxes_hkd_cents (net_globe_income = 1_000_000, SBIE = 0):
    # 15% of 1_000_000 = 150_000
    for taxes, exp_topup in ((149_999, 1), (150_000, 0), (150_001, 0)):
        r = execute_tool(
            "hk_hkmtt_pillar2_eval",
            {
                "fiscal_year_start_date": "2027-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
                "cbcr_safe_harbour_elected": False,
                "net_globe_income_hkd_cents": 1_000_000,
                "adjusted_covered_taxes_hkd_cents": taxes,
            },
        )
        assert r["hkmtt_topup_tax_hkd_cents"] == exp_topup

    # Sub-cent ETR deficit where floor bps would say 1499 bps (e.g. income = 100_001, tax = 15_000):
    # 15 * 100_001 = 1_500_015 > 100 * 15_000 = 1_500_000 -> numer = 15 * 100_001, denom = 10_000_100 -> ceil = 1 cent!
    sub_bps = execute_tool(
        "hk_hkmtt_pillar2_eval",
        {
            "fiscal_year_start_date": "2027-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
            "cbcr_safe_harbour_elected": False,
            "net_globe_income_hkd_cents": 100_001,
            "adjusted_covered_taxes_hkd_cents": 15_000,
        },
    )
    assert sub_bps["globe_etr_floor_bps"] == 1499
    assert sub_bps["hkmtt_topup_tax_hkd_cents"] == 1

    # Zero or negative Net GloBE Income -> globe_etr_floor_bps is None, excess_profit=0, HKMTT=0, filings still due
    for globe_inc in (0, -250_000_000):
        loss_res = execute_tool(
            "hk_hkmtt_pillar2_eval",
            {
                "fiscal_year_start_date": "2027-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
                "is_transition_year": True,
                "cbcr_safe_harbour_elected": False,
                "net_globe_income_hkd_cents": globe_inc,
                "adjusted_covered_taxes_hkd_cents": 0,
            },
        )
        assert loss_res["globe_etr_floor_bps"] is None
        assert loss_res["excess_profit_hkd_cents"] == 0
        assert loss_res["hkmtt_topup_tax_hkd_cents"] == 0
        assert loss_res["portal_filing_mandatory"] is True
        assert loss_res["topup_tax_notification_due_months_after_fye"] == 6
        assert loss_res["topup_tax_return_due_months_after_fye"] == 18


def test_cap112_hkmtt_rest_and_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        base = {
            "fiscal_year_start_date": "2026-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": IN_SCOPE_REVS,
            "cbcr_safe_harbour_elected": False,
            "net_globe_income_hkd_cents": 10_000_000_000,
            "adjusted_covered_taxes_hkd_cents": 1_000_000_000,
            "eligible_payroll_hkd_cents": 5_000_000_000,
            "eligible_tangible_assets_hkd_cents": 10_000_000_000,
        }
        ok_resp = client.post("/v1/eval/hk_hkmtt_pillar2_eval", json=base)
        assert ok_resp.status_code == 200
        assert ok_resp.json()["hkmtt_topup_tax_hkd_cents"] == 439_500_000

        for invalid in (None, 0, 1, 1.0, "false", "true", [], {}):
            invalid_args = {**base, "is_multinational_group": invalid}
            with pytest.raises(ValueError, match="is_multinational_group"):
                eval_hkmtt_pillar2(**invalid_args)
            resp = client.post("/v1/eval/hk_hkmtt_pillar2_eval", json=invalid_args)
            assert resp.status_code == 422
            assert "is_multinational_group" in resp.text

        bad_bodies = [
            {k: v for k, v in base.items() if k != "fiscal_year_start_date"},
            {**base, "fiscal_year_start_date": None},
            {**base, "fiscal_year_start_date": "2025-02-29"},
            {**base, "fiscal_year_start_date": "not-a-date"},
            {k: v for k, v in base.items() if k != "preceding_4yr_consolidated_revenues_eur_cents"},
            {**base, "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000] * 3},
            {**base, "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000] * 5},
            {**base, "preceding_4yr_consolidated_revenues_eur_cents": [True, 0, 0, 0]},
            {**base, "preceding_4yr_consolidated_revenues_eur_cents": [-1, 0, 0, 0]},
            {**base, "preceding_4yr_consolidated_revenues_eur_cents": [100.5, 0, 0, 0]},
            {**base, "is_transition_year": "true"},
            {**base, "is_transition_year": None},
            {**base, "cbcr_safe_harbour_elected": 1},
            {**base, "cbcr_safe_harbour_elected": None},
            {**base, "cbcr_revenue_eur_cents": -1},
            {**base, "cbcr_revenue_eur_cents": True},
            {**base, "cbcr_profit_before_tax_eur_cents": False},
            {**base, "cbcr_profit_before_tax_hkd_cents": 12.34},
            {**base, "cbcr_simplified_covered_taxes_hkd_cents": -1},
            {k: v for k, v in base.items() if k != "net_globe_income_hkd_cents"},
            {**base, "net_globe_income_hkd_cents": True},
            {k: v for k, v in base.items() if k != "adjusted_covered_taxes_hkd_cents"},
            {**base, "adjusted_covered_taxes_hkd_cents": -1},
            {**base, "adjusted_covered_taxes_hkd_cents": False},
            {**base, "eligible_payroll_hkd_cents": -1},
            {**base, "eligible_tangible_assets_hkd_cents": -1},
            {
                **base,
                "cbcr_safe_harbour_elected": True,
                "cbcr_revenue_eur_cents": 500_000_000,
                "cbcr_profit_before_tax_eur_cents": 50_000_000,
                "cbcr_profit_before_tax_hkd_cents": 400_000_000,
            },
            {
                **base,
                "fiscal_year_start_date": "2025-01-01",
                "cbcr_safe_harbour_elected": True,
            },
        ]
        for bad in bad_bodies:
            resp = client.post("/v1/eval/hk_hkmtt_pillar2_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
