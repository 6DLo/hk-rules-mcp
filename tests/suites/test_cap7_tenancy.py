"""Tier 2 boundary sweeps and HTTP 422 validation tests for Cap. 7 Part IVA SDU tenancy control."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_cap7_bps_boundaries_and_ar2_deadline() -> None:
    # Sweep -500, -1, 0, 999, 1000, 1001, 2000 bps on HK$5,000 rent
    prev_max = -1
    for bps in (-500, -1, 0, 999, 1000, 1001, 2000):
        res = execute_tool(
            "hk_sdu_tenancy_eval",
            {
                "first_term_monthly_rent_cents": 500_000,
                "rvd_rent_index_change_bps": bps,
                "proposed_second_term_rent_cents": 475_000,
                "tenancy_commencement_date": "2026-03-01",
            },
        )
        assert res["max_permitted_second_term_rent_cents"] >= prev_max
        prev_max = res["max_permitted_second_term_rent_cents"]
        assert res["ar2_notice_due_date"] == "2026-04-30"
        if bps >= 1000:
            assert res["control_percentage_bps"] == 1000
            assert res["max_permitted_second_term_rent_cents"] == 550_000

    # Non-permitted garbage/cleaning surcharge flagged even when official utility bill matches
    non_perm = execute_tool(
        "hk_sdu_tenancy_eval",
        {
            "first_term_monthly_rent_cents": 500_000,
            "rvd_rent_index_change_bps": 200,
            "proposed_second_term_rent_cents": 510_000,
            "official_utility_bill_cents": 80_000,
            "sum_apportioned_tenant_utility_cents": 80_000,
            "non_permitted_charges_cents": 15_000,
        },
    )
    assert non_perm["is_rent_compliant"] is True
    assert non_perm["is_utility_compliant"] is False
    assert non_perm["utility_overcharge_cents"] == 15_000
    assert "s.120AAZE" in non_perm["regime_applied"]
    assert "s.120AAZL" in non_perm["regime_applied"]
    assert "s.120AAZM" in non_perm["regime_applied"]
    assert "s.120AAZM" in non_perm["stale_weight_warning"]
    assert "s.120AAZL" in non_perm["stale_weight_warning"]

    # Negative RVD index triggers s.120AAZE warning when rent is held flat
    neg = execute_tool(
        "hk_sdu_tenancy_eval",
        {
            "first_term_monthly_rent_cents": 500_000,
            "rvd_rent_index_change_bps": -300,
            "proposed_second_term_rent_cents": 500_000,
        },
    )
    assert neg["max_permitted_second_term_rent_cents"] == 485_000
    assert "s.120AAZE" in neg["stale_weight_warning"]


def test_cap7_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad_body in (
            {"first_term_monthly_rent_cents": -1, "rvd_rent_index_change_bps": 200, "proposed_second_term_rent_cents": 500_000},
            {"first_term_monthly_rent_cents": 500_000, "rvd_rent_index_change_bps": 4.2, "proposed_second_term_rent_cents": 500_000},
            {"first_term_monthly_rent_cents": 500_000, "rvd_rent_index_change_bps": True, "proposed_second_term_rent_cents": 500_000},
            {
                "first_term_monthly_rent_cents": 500_000,
                "rvd_rent_index_change_bps": 200,
                "proposed_second_term_rent_cents": 500_000,
                "tenancy_commencement_date": "2021-12-01",
            },
        ):
            resp = client.post("/v1/eval/hk_sdu_tenancy_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
