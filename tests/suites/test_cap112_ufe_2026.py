"""Tier 2 boundary sweeps and HTTP 422 validation tests for Cap. 112 Unified Fund Exemption (2026)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_cap112_ufe_savr_commodity_15pct_perpetual_qif_and_2728_substance() -> None:
    # Exact 15.00% physical commodity volume passes; 15.01% fails commodity slice without tainting core sleeve
    r_15 = execute_tool(
        "hk_ufe_fund_eval",
        {
            "vehicle_type": "ofc",
            "investors_have_day_to_day_control": False,
            "managed_by_sfo_specified_person": True,
            "year_of_assessment": "2025/26",
            "hk_managed_core_sch16c_profit_cents": 1_000_000_000,
            "physical_commodity_profit_cents": 200_000_000,
            "physical_commodity_volume_cents": 1_500_000_000,
            "total_commodity_and_deriv_volume_cents": 10_000_000_000,
            "hk_property_trading_profit_cents": 400_000_000,
        },
    )
    assert r_15["incidental_commodity_15pct_passed"] is True
    assert r_15["fund_exempt_profit_cents"] == 1_200_000_000
    assert r_15["non_exempt_profit_cents"] == 400_000_000

    # Perpetual fund meeting 24-month QIF test (5 investors, 9001 bps > 90%) qualifies as excepted fund
    r_qif = execute_tool(
        "hk_ufe_fund_eval",
        {
            "vehicle_type": "perpetual_qif",
            "investors_have_day_to_day_control": False,
            "managed_by_sfo_specified_person": False,
            "year_of_assessment": "2026/27",
            "perpetual_24m_investor_count": 5,
            "perpetual_24m_external_commitment_bps": 9001,
            "hk_managed_core_sch16c_profit_cents": 900_000_000,
        },
    )
    assert r_qif["is_excepted_fund"] is True
    assert r_qif["ufe_eligible"] is True

    # YoA 2027/28 enforces 2-FTE + HK$2M OPEX fund-level substance
    r_2728_fail = execute_tool(
        "hk_ufe_fund_eval",
        {
            "vehicle_type": "collective_investment_scheme",
            "investors_have_day_to_day_control": False,
            "managed_by_sfo_specified_person": True,
            "year_of_assessment": "2027/28",
            "hk_qualified_employees": 2,
            "hk_annual_opex_cents": 199_999_999,
            "hk_managed_core_sch16c_profit_cents": 900_000_000,
        },
    )
    assert r_2728_fail["substance_required"] is True
    assert r_2728_fail["ufe_eligible"] is False
    assert r_2728_fail["disqualification_reason"] == "fund_substance_shortfall_from_2027_28"

    # (a) CIS/OFC with HK$300M NAV & managed_by_sfo_specified_person=False must FAIL UFE (SAVR only exempts fund_of_one)
    for non_foo in ("collective_investment_scheme", "ofc"):
        r_bypass = execute_tool(
            "hk_ufe_fund_eval",
            {
                "vehicle_type": non_foo,
                "investors_have_day_to_day_control": False,
                "managed_by_sfo_specified_person": False,
                "year_of_assessment": "2025/26",
                "direct_sch16c_nav_cents": 30_000_000_000,
                "hk_managed_core_sch16c_profit_cents": 500_000_000,
            },
        )
        assert r_bypass["savr_passed"] is True
        assert r_bypass["is_excepted_fund"] is False
        assert r_bypass["ufe_eligible"] is False
        assert r_bypass["disqualification_reason"] == "neither_sfo_specified_person_nor_excepted_fund"

    # (b) perpetual_qif cliff at originator_net_proceeds_bps=3000 (pass) vs 3001 (fail)
    r_qif_orig_pass = execute_tool(
        "hk_ufe_fund_eval",
        {
            "vehicle_type": "perpetual_qif",
            "investors_have_day_to_day_control": False,
            "managed_by_sfo_specified_person": False,
            "year_of_assessment": "2026/27",
            "perpetual_24m_investor_count": 5,
            "perpetual_24m_external_commitment_bps": 9001,
            "originator_net_proceeds_bps": 3000,
            "hk_managed_core_sch16c_profit_cents": 900_000_000,
        },
    )
    assert r_qif_orig_pass["is_excepted_fund"] is True
    assert r_qif_orig_pass["ufe_eligible"] is True

    r_qif_orig_fail = execute_tool(
        "hk_ufe_fund_eval",
        {
            "vehicle_type": "perpetual_qif",
            "investors_have_day_to_day_control": False,
            "managed_by_sfo_specified_person": False,
            "year_of_assessment": "2026/27",
            "perpetual_24m_investor_count": 5,
            "perpetual_24m_external_commitment_bps": 9001,
            "originator_net_proceeds_bps": 3001,
            "hk_managed_core_sch16c_profit_cents": 900_000_000,
        },
    )
    assert r_qif_orig_fail["is_excepted_fund"] is False
    assert r_qif_orig_fail["ufe_eligible"] is False
    assert r_qif_orig_fail["disqualification_reason"] == "neither_sfo_specified_person_nor_excepted_fund"

    # (c) perpetual_qif with 10 investors & 80% external commitments must FAIL (unverified tier-2 removed)
    r_qif_tier2_fail = execute_tool(
        "hk_ufe_fund_eval",
        {
            "vehicle_type": "perpetual_qif",
            "investors_have_day_to_day_control": False,
            "managed_by_sfo_specified_person": False,
            "year_of_assessment": "2026/27",
            "perpetual_24m_investor_count": 10,
            "perpetual_24m_external_commitment_bps": 8000,
            "originator_net_proceeds_bps": 0,
            "hk_managed_core_sch16c_profit_cents": 900_000_000,
        },
    )
    assert r_qif_tier2_fail["is_excepted_fund"] is False
    assert r_qif_tier2_fail["ufe_eligible"] is False
    assert r_qif_tier2_fail["disqualification_reason"] == "neither_sfo_specified_person_nor_excepted_fund"


def test_cap112_ufe_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        valid = {
            "vehicle_type": "ofc",
            "investors_have_day_to_day_control": False,
            "managed_by_sfo_specified_person": True,
            "year_of_assessment": "2025/26",
            "hk_managed_core_sch16c_profit_cents": 100_000_000,
        }
        for bad_patch in (
            {"vehicle_type": "family_trust"},
            {"year_of_assessment": "2024/25"},
            {"fund_spe_ownership_bps": 10001},
            {"originator_net_proceeds_bps": 10001},
            {"physical_commodity_volume_cents": 500, "total_commodity_and_deriv_volume_cents": 400},
            {"hk_managed_core_sch16c_profit_cents": 100.5},
            {"investors_have_day_to_day_control": None},
            {"managed_by_sfo_specified_person": None},
        ):
            resp = client.post("/v1/eval/hk_ufe_fund_eval", json={**valid, **bad_patch})
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
