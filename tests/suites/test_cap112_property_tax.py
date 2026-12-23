"""Tier 2 boundary sweeps and HTTP 422 validation tests for Cap. 112 Property Tax vs PA."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_cap112_property_tax_nav_clamping_and_5m_two_tier_pa_crossover() -> None:
    # Irrecoverable rent + rates exceeding gross rent floors NAV cleanly at 0
    zero_nav = execute_tool(
        "hk_tax_eval",
        {
            "tax_type": "property",
            "gross_rental_income_cents": 10_000_000,
            "irrecoverable_rent_cents": 8_000_000,
            "owner_paid_rates_cents": 3_000_000,
            "rental_mortgage_interest_cents": 5_000_000,
        },
    )
    assert zero_nav["net_assessable_value_cents"] == 0
    assert zero_nav["pa_deductible_mortgage_interest_cents"] == 0
    assert zero_nav["standalone_property_tax_cents"] == 0

    # +-1 cent sweeps around HK$5M standard-rate notch (pa_total_income_cents and salaries)
    # Gross rent 50M cents -> NAV = 40M cents (HK$400k).
    # At salaries = 460M cents, pa_total_income = 500M cents (exact HK$5M notch).
    for sal_cents, exp_trap in (
        (459_999_999, False),
        (460_000_000, False),
        (460_000_100, True),
    ):
        notch_res = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "property",
                "gross_rental_income_cents": 50_000_000,
                "salaries_net_income_before_allowances_cents": sal_cents,
            },
        )
        assert notch_res["recommended_election"] == "separate_assessments"
        if exp_trap:
            assert ">HK$5M" in notch_res["stale_weight_warning"]
            assert "16%" in notch_res["stale_weight_warning"]
        else:
            assert "stale_weight_warning" not in notch_res

    for sal_cents in (499_999_999, 500_000_000, 500_000_001):
        res = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "property",
                "gross_rental_income_cents": 50_000_000,  # NAV = 40_000_000 (HK$400k)
                "salaries_net_income_before_allowances_cents": sal_cents,
            },
        )
        assert res["recommended_election"] == "separate_assessments"
        assert ">HK$5M" in res["stale_weight_warning"]
        if sal_cents == 500_000_000:
            assert res["election_savings_cents"] == 400_000  # 1% of HK$400k = HK$4,000


def test_cap112_property_tax_mortgage_interest_clamping_boundaries() -> None:
    # Gross rent HK$150,000 -> NAV = HK$120,000 (12_000_000 cents)
    nav_cents = 12_000_000
    for mort_cents, exp_deductible, exp_clamped in (
        (nav_cents - 1, nav_cents - 1, False),
        (nav_cents, nav_cents, False),
        (nav_cents + 1, nav_cents, True),
    ):
        res = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "property",
                "gross_rental_income_cents": 15_000_000,
                "rental_mortgage_interest_cents": mort_cents,
                "salaries_net_income_before_allowances_cents": 50_000_000,
            },
        )
        assert res["net_assessable_value_cents"] == nav_cents
        assert res["pa_deductible_mortgage_interest_cents"] == exp_deductible
        if exp_clamped:
            assert "s.42(1) proviso clamps" in res["stale_weight_warning"]
        else:
            assert "s.42(1) proviso clamps" not in res.get("stale_weight_warning", "")


def test_cap112_middle_income_17pct_progressive_pa_backfire_warning() -> None:
    # Middle-income taxpayer: salaries HK$400k, rent HK$150k (NAV HK$120k), no mortgage interest.
    # Both standalone salaries and PA are in the 17% top progressive bracket (< HK$5M net income),
    # so PA taxes NAV at 17% instead of 15% flat Property Tax (backfire = HK$2,400 = 240,000 cents).
    res = execute_tool(
        "hk_tax_eval",
        {
            "tax_type": "property",
            "year_of_assessment": "2026/27",
            "gross_rental_income_cents": 15_000_000,
            "rental_mortgage_interest_cents": 0,
            "salaries_net_income_before_allowances_cents": 40_000_000,
        },
    )
    assert res["recommended_election"] == "separate_assessments"
    assert res["personal_assessment_total_tax_cents"] > res["separate_total_tax_cents"]
    assert res["election_savings_cents"] == 240_000
    assert "17%" in res["stale_weight_warning"]
    assert ">HK$5M" not in res["stale_weight_warning"]
    assert "16%" not in res["stale_weight_warning"]


def test_cap112_year_of_assessment_allowance_routing_and_provenance() -> None:
    pin = json.loads((REPO_ROOT / "facts" / "pins" / "cap112_property_tax.json").read_text(encoding="utf-8"))

    res_default = execute_tool(
        "hk_tax_eval",
        {
            "tax_type": "property",
            "gross_rental_income_cents": 18_000_000,
        },
    )
    assert res_default["year_of_assessment"] == "2026/27"
    assert res_default["personal_allowances_cents"] == 14_500_000
    assert res_default["fact_provenance"] == [pin]

    res_2526 = execute_tool(
        "hk_tax_eval",
        {
            "tax_type": "property",
            "year_of_assessment": "2025/26",
            "gross_rental_income_cents": 18_000_000,
        },
    )
    assert res_2526["year_of_assessment"] == "2025/26"
    assert res_2526["personal_allowances_cents"] == 13_200_000
    assert res_2526["pa_progressive_tax_cents"] == 24_000
    assert res_2526["personal_assessment_total_tax_cents"] == 0  # after the one-off reduction
    assert res_2526["fact_provenance"] == [pin]

    res_2627 = execute_tool(
        "hk_tax_eval",
        {
            "tax_type": "property",
            "year_of_assessment": "2026/27",
            "gross_rental_income_cents": 18_000_000,
        },
    )
    assert res_2627["year_of_assessment"] == "2026/27"
    assert res_2627["personal_allowances_cents"] == 14_500_000
    assert res_2627["personal_assessment_total_tax_cents"] == 0
    assert res_2627["fact_provenance"] == [pin]

    res_override = execute_tool(
        "hk_tax_eval",
        {
            "tax_type": "property",
            "year_of_assessment": "2026/27",
            "gross_rental_income_cents": 18_000_000,
            "personal_allowances_cents": 26_400_000,
        },
    )
    assert res_override["personal_allowances_cents"] == 26_400_000
    assert res_override["personal_assessment_total_tax_cents"] == 0


def test_cap112_property_tax_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad_body in (
            {"tax_type": "property"},
            {"tax_type": "property", "gross_rental_income_cents": -100},
            {"tax_type": "property", "gross_rental_income_cents": 360000.5},
            {"tax_type": "property", "gross_rental_income_cents": 36_000_000, "owner_paid_rates_cents": True},
            {"tax_type": "property", "gross_rental_income_cents": 36_000_000, "year_of_assessment": "2024/25"},
        ):
            resp = client.post("/v1/eval/hk_tax_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
