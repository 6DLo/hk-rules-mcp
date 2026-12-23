"""Tier 2 boundary sweeps and HTTP 422 validation tests for Cap. 116 progressive rates."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap116_rates import eval_property_rates


def test_cap116_progressive_boundaries_and_monotonicity() -> None:
    # Monotonicity across 550k (55_000_000) and 800k (80_000_000) RV notches
    sample_rvs = [
        0,
        1_000_000,
        54_999_900,
        55_000_000,
        55_000_100,
        79_999_900,
        80_000_000,
        80_000_100,
        120_000_000,
    ]
    prev_annual = -1
    for rv in sample_rvs:
        res = eval_property_rates(
            tenement_type="domestic",
            annual_rateable_value_cents=rv,
            quarter_start_date="2026-07-01",
        )
        assert res["gross_annual_rates_cents"] >= prev_annual
        prev_annual = res["gross_annual_rates_cents"]

    # At exact HK$800,000 RV: 550k * 5% (27,500) + 250k * 8% (20,000) = HK$47,500 (4_750_000 cents)
    at_800k = eval_property_rates(
        tenement_type="domestic",
        annual_rateable_value_cents=80_000_000,
        quarter_start_date="2026-07-01",
    )
    assert at_800k["gross_annual_rates_cents"] == 4_750_000
    assert at_800k["concession_applied_cents"] == 50_000
    assert "stale_weight_warning" in at_800k


def test_cap116_exemptions_pre2025_and_gov_rent_separation() -> None:
    # Exempted PRH tenement at 1.2M RV stays on flat 5%
    exempt = execute_tool(
        "hk_property_rates_eval",
        {
            "tenement_type": "domestic",
            "annual_rateable_value_cents": 120_000_000,
            "quarter_start_date": "2026-04-01",
            "domestic_exemption_category": "public_rental_housing",
        },
    )
    assert exempt["gross_annual_rates_cents"] == 6_000_000
    assert "stale_weight_warning" not in exempt

    # Pre-2025-01-01 domestic stays on flat 5% (2024/25 Q3: 2024-10-01)
    pre2025 = execute_tool(
        "hk_property_rates_eval",
        {
            "tenement_type": "domestic",
            "annual_rateable_value_cents": 120_000_000,
            "quarter_start_date": "2024-10-01",
        },
    )
    assert pre2025["gross_annual_rates_cents"] == 6_000_000
    assert pre2025["concession_applied_cents"] == 0

    # Low RV where concession caps at gross quarterly rates and NEVER offsets 3% Government rent
    gov_rent = execute_tool(
        "hk_property_rates_eval",
        {
            "tenement_type": "domestic",
            "annual_rateable_value_cents": 2_400_000,  # HK$24,000 RV -> quarterly rates HK$300, gov rent HK$180
            "quarter_start_date": "2026-04-01",
            "include_government_rent_3pct": True,
        },
    )
    assert gov_rent["gross_quarterly_rates_cents"] == 30_000
    assert gov_rent["concession_applied_cents"] == 30_000
    assert gov_rent["net_quarterly_rates_cents"] == 0
    assert gov_rent["quarterly_government_rent_cents"] == 18_000
    assert gov_rent["total_quarterly_demand_cents"] == 18_000


def test_cap116_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad_body in (
            {"tenement_type": "domestic", "annual_rateable_value_cents": -100, "quarter_start_date": "2026-04-01"},
            {"tenement_type": "domestic", "annual_rateable_value_cents": 550000.5, "quarter_start_date": "2026-04-01"},
            {"tenement_type": "domestic", "annual_rateable_value_cents": True, "quarter_start_date": "2026-04-01"},
            {"tenement_type": "industrial", "annual_rateable_value_cents": 100000, "quarter_start_date": "2026-04-01"},
            {"tenement_type": "domestic", "annual_rateable_value_cents": 100000, "quarter_start_date": "2020-01-01"},
        ):
            resp = client.post("/v1/eval/hk_property_rates_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
