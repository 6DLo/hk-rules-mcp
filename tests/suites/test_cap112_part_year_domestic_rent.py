"""Boundary sweeps, monotonicity, tier-honesty, and HTTP 422 guards for Cap. 112 part-year domestic rent (#223)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp import engine  # noqa: E402
from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool  # noqa: E402


def test_part_year_domestic_rent_boundary_sweeps() -> None:
    for newborn in (False, True):
        base_cap = 12_000_000 if newborn else 10_000_000
        for cotenants in (1, 2, 3, 4, 16):
            for months in range(1, 13):
                expected_cap = (base_cap * months) // (12 * cotenants)
                for rent in (expected_cap - 1, expected_cap, expected_cap + 1):
                    res = engine.eval_tax(
                        "salaries",
                        gross=60_000_000,
                        domestic_rent=rent,
                        domestic_rent_newborn=newborn,
                        domestic_rent_cotenants=cotenants,
                        year_of_assessment="2025/26",
                        domestic_rent_tenancy_months=months,
                    )
                    assert res["capped_domestic_rent_cents"] == min(rent, expected_cap)


def test_part_year_domestic_rent_monotonicity_in_months() -> None:
    for newborn in (False, True):
        for cotenants in (1, 2, 3):
            prev_capped = -1
            prev_tax = 10**18
            for months in range(1, 13):
                res = engine.eval_tax(
                    "salaries",
                    gross=80_000_000,
                    allow=13_200_000,
                    domestic_rent=20_000_000,
                    domestic_rent_newborn=newborn,
                    domestic_rent_cotenants=cotenants,
                    year_of_assessment="2025/26",
                    domestic_rent_tenancy_months=months,
                )
                assert res["capped_domestic_rent_cents"] >= prev_capped
                assert res["tax_payable_cents"] <= prev_tax
                prev_capped = res["capped_domestic_rent_cents"]
                prev_tax = res["tax_payable_cents"]


def test_part_year_domestic_rent_tier_step_down_honesty() -> None:
    omitted = execute_tool(
        "hk_tax_eval",
        {
            "tax_type": "salaries",
            "year_of_assessment": "2025/26",
            "gross_or_profits_cents": 60_000_000,
            "domestic_rent_cents": 12_000_000,
        },
    )
    full_year = execute_tool(
        "hk_tax_eval",
        {
            "tax_type": "salaries",
            "year_of_assessment": "2025/26",
            "gross_or_profits_cents": 60_000_000,
            "domestic_rent_cents": 12_000_000,
            "domestic_rent_tenancy_months": 12,
        },
    )
    for full in (omitted, full_year):
        assert full["verification_tier"] == "tier3_lean4_proved"
        assert len(full["lean_theorems"]) == 7
        assert "verification_scope_note" not in full
        assert "domestic_rent_tenancy_months" not in full
        assert full["capped_domestic_rent_cents"] == 10_000_000

    for months in range(1, 12):
        part = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "salaries",
                "year_of_assessment": "2025/26",
                "gross_or_profits_cents": 60_000_000,
                "domestic_rent_cents": 12_000_000,
                "domestic_rent_tenancy_months": months,
            },
        )
        assert part["verification_tier"] == "tier2_boundary_swept"
        assert part["lean_theorems"] == []
        assert "lean_theorem_kinds" not in part
        assert part["domestic_rent_tenancy_months"] == months
        assert "verification_scope_note" in part


@pytest.mark.parametrize("bad_months", [0, 13, -1, True, False])
def test_engine_eval_tax_rejects_invalid_tenancy_months(bad_months: object) -> None:
    with pytest.raises(ValueError, match="domestic_rent_tenancy_months"):
        engine.eval_tax(
            "salaries",
            gross=60_000_000,
            domestic_rent=12_000_000,
            domestic_rent_tenancy_months=bad_months,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("bad_months", [0, 13, -1, True, False, 6.5, "6"])
def test_http_422_rejects_invalid_tenancy_months(bad_months: object) -> None:
    client = TestClient(app)
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        resp = client.post(
            "/v1/eval/hk_tax_eval",
            json={
                "tax_type": "salaries",
                "year_of_assessment": "2025/26",
                "gross_or_profits_cents": 60_000_000,
                "domestic_rent_cents": 12_000_000,
                "domestic_rent_tenancy_months": bad_months,
            },
        )
        assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
