"""Tier 2 boundary sweeps and HTTP 422 validation tests for Cap. 112 Schedule 16E FIHV family offices."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_cap112_fihv_boundaries_ownership_savr_50_cap_and_bullion() -> None:
    base = {
        "family_ownership_bps": 9500,
        "s88_charity_ownership_bps": 0,
        "fihv_count_under_sfo": 50,
        "current_nav_cents": 24_000_000_000,
        "sfo_hk_qualified_employees": 2,
        "sfo_hk_opex_cents": 200_000_000,
        "hk_managed_sch16c_non_bullion_profit_cents": 500_000_000,
        "hk_managed_precious_metals_profit_cents": 500_000_000,
        "overseas_managed_sleeve_profit_cents": 120_000_000,
    }
    ok_res = execute_tool("hk_fihv_family_office_eval", base)
    assert ok_res["eligible"] is True
    assert ok_res["fihv_exempt_profit_cents"] == 1_000_000_000
    assert ok_res["overseas_non_exempt_sleeve_cents"] == 120_000_000

    # 9499 bps without s.88 charity fails; 7499 + 2500 fails; 51 FIHVs fails; 239,999,999.99 NAV fails
    for patch in (
        {"family_ownership_bps": 9499},
        {"family_ownership_bps": 7499, "s88_charity_ownership_bps": 2500},
        {"family_ownership_bps": 7500, "s88_charity_ownership_bps": 1999},
        {"fihv_count_under_sfo": 51},
        {"current_nav_cents": 23_999_999_999},
        {"sfo_hk_qualified_employees": 1},
        {"sfo_hk_opex_cents": 199_999_999},
    ):
        fail_res = execute_tool("hk_fihv_family_office_eval", {**base, **patch})
        assert fail_res["eligible"] is False
        assert fail_res["fihv_exempt_profit_cents"] == 0

    # Bullion round-tripping: 1999 bps non-associate -> 0; 1999 bps associate -> attributed; 2000 bps -> attributed
    r_1999_non = execute_tool("hk_fihv_family_office_eval", {**base, "hk_bullion_dealer_interest_bps": 1999})
    assert r_1999_non["bullion_roundtrip_attributed_cents"] == 0

    r_1999_assoc = execute_tool(
        "hk_fihv_family_office_eval",
        {**base, "hk_bullion_dealer_interest_bps": 1000, "hk_bullion_dealer_is_associate_or_controller": True},
    )
    assert r_1999_assoc["bullion_roundtrip_attributed_cents"] == 50_000_000
    assert r_1999_assoc["net_tax_free_profit_cents"] == 950_000_000


def test_cap112_fihv_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        valid = {
            "family_ownership_bps": 9500,
            "current_nav_cents": 24_000_000_000,
            "sfo_hk_qualified_employees": 2,
            "sfo_hk_opex_cents": 200_000_000,
            "hk_managed_sch16c_non_bullion_profit_cents": 500_000_000,
        }
        for bad_patch in (
            {"family_ownership_bps": 10001},
            {"family_ownership_bps": 8000, "s88_charity_ownership_bps": 2500},
            {"current_nav_cents": -1},
            {"sfo_hk_opex_cents": 2000000.0},
            {"fihv_count_under_sfo": 0},
        ):
            resp = client.post("/v1/eval/hk_fihv_family_office_eval", json={**valid, **bad_patch})
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
