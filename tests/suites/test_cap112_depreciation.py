"""Tier 2 conservation sweeps and HTTP 422 validation tests for Cap. 112 Part 6 depreciation."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_cap112_year1_effective_rates_and_leased_s16g_fallback() -> None:
    # 10% -> 64%, 20% -> 68%, 30% -> 72%, plus conservation: total_allowance + closing_wdv == cost
    for treatment, expected_total in (
        ("pool_10pct", 6_400_000),
        ("pool_20pct", 6_800_000),
        ("pool_30pct", 7_200_000),
    ):
        res = execute_tool(
            "hk_depreciation_eval",
            {"asset_treatment": treatment, "qualifying_additions_cents": 10_000_000},
        )
        assert res["total_deductible_allowance_cents"] == expected_total
        assert res["total_deductible_allowance_cents"] + res["closing_wdv_cents"] == 10_000_000

    # Leased-out computer hardware excluded from s.16G falls back to 30% pool (72% Year 1)
    leased = execute_tool(
        "hk_depreciation_eval",
        {
            "asset_treatment": "s16g_prescribed_fixed_asset",
            "is_leased_out": True,
            "fallback_pool_rate_pct": 30,
            "qualifying_additions_cents": 10_000_000,
        },
    )
    assert leased["immediate_writeoff_cents"] == 0
    assert leased["total_deductible_allowance_cents"] == 7_200_000
    assert leased["closing_wdv_cents"] == 2_800_000
    assert "s.16G Leased-Out Exclusion -> Part 6 s.39B" in leased["regime_applied"]
    assert "stale_weight_warning" in leased


def test_cap112_s16i_environmental_direct_and_leased_out_fallback() -> None:
    # Non-leased environmental protection machinery / vehicles get 100% immediate write-off
    direct = execute_tool(
        "hk_depreciation_eval",
        {
            "asset_treatment": "s16i_environmental",
            "is_leased_out": False,
            "qualifying_additions_cents": 15_000_000,
        },
    )
    assert direct["immediate_writeoff_cents"] == 15_000_000
    assert direct["total_deductible_allowance_cents"] == 15_000_000
    assert direct["closing_wdv_cents"] == 0
    assert "s.16H(1) / s.16I" in direct["regime_applied"]
    assert "Sch. 17 Pt 1 & Pt 3" in direct["regime_applied"]

    # Leased-out s16i asset falls back to Part 6 s.39B pooling (allowing opening_wdv_cents >= 0)
    leased_s16i = execute_tool(
        "hk_depreciation_eval",
        {
            "asset_treatment": "s16i_environmental",
            "is_leased_out": True,
            "fallback_pool_rate_pct": 20,
            "opening_wdv_cents": 1_000_000,
            "qualifying_additions_cents": 10_000_000,
        },
    )
    # 60% IA = 6,000,000; pool_after_ia = 1,000,000 + 4,000,000 = 5,000,000; 20% AA = 1,000,000
    assert leased_s16i["immediate_writeoff_cents"] == 0
    assert leased_s16i["initial_allowance_cents"] == 6_000_000
    assert leased_s16i["annual_allowance_cents"] == 1_000_000
    assert leased_s16i["total_deductible_allowance_cents"] == 7_000_000
    assert leased_s16i["closing_wdv_cents"] == 4_000_000
    assert leased_s16i["regime_applied"].startswith("Cap. 112 s.16H(1) / s.16I Leased-Out Exclusion -> Part 6 s.39B 20% Pool")
    assert "s.16H(1) / s.16I" in leased_s16i["stale_weight_warning"]


def test_cap112_disposal_proceeds_cliff_sweep() -> None:
    # opening_wdv = 2,000,000; additions = 10,000,000 (60% IA = 6,000,000) -> pool_after_ia = 6,000,000
    pool_after_ia = 6_000_000

    below = execute_tool(
        "hk_depreciation_eval",
        {
            "asset_treatment": "pool_30pct",
            "opening_wdv_cents": 2_000_000,
            "qualifying_additions_cents": 10_000_000,
            "disposal_proceeds_cents": pool_after_ia - 1,
        },
    )
    assert below["balancing_charge_cents"] == 0
    assert below["annual_allowance_cents"] == 0
    assert below["closing_wdv_cents"] == 1

    exact = execute_tool(
        "hk_depreciation_eval",
        {
            "asset_treatment": "pool_30pct",
            "opening_wdv_cents": 2_000_000,
            "qualifying_additions_cents": 10_000_000,
            "disposal_proceeds_cents": pool_after_ia,
        },
    )
    assert exact["balancing_charge_cents"] == 0
    assert exact["annual_allowance_cents"] == 0
    assert exact["closing_wdv_cents"] == 0

    above = execute_tool(
        "hk_depreciation_eval",
        {
            "asset_treatment": "pool_30pct",
            "opening_wdv_cents": 2_000_000,
            "qualifying_additions_cents": 10_000_000,
            "disposal_proceeds_cents": pool_after_ia + 1,
        },
    )
    assert above["balancing_charge_cents"] == 1
    assert above["annual_allowance_cents"] == 0
    assert above["closing_wdv_cents"] == 0


def test_cap112_depreciation_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad_body in (
            {"asset_treatment": "pool_30pct", "qualifying_additions_cents": -1},
            {"asset_treatment": "pool_30pct", "qualifying_additions_cents": 100.5},
            {"asset_treatment": "pool_30pct", "qualifying_additions_cents": True},
            {"asset_treatment": "pool_25pct", "qualifying_additions_cents": 1000},
            {"asset_treatment": "s16g_prescribed_fixed_asset", "is_leased_out": True, "fallback_pool_rate_pct": 15, "qualifying_additions_cents": 1000},
            {"asset_treatment": "s16g_prescribed_fixed_asset", "is_leased_out": False, "opening_wdv_cents": 1, "qualifying_additions_cents": 1000},
            {"asset_treatment": "s16i_environmental", "is_leased_out": False, "opening_wdv_cents": 100, "qualifying_additions_cents": 1000},
        ):
            resp = client.post("/v1/eval/hk_depreciation_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
