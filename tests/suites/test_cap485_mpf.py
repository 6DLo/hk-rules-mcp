"""Tier 2 bracket/holiday boundary sweeps and HTTP 422 validation tests for Cap. 485 MPF."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap485_mpf import eval_mpf


def test_cap485_income_brackets_half_up_rounding_and_holiday_transitions() -> None:
    # 709,999 vs 710,000 vs 710,010 (half-up .5 cent) vs 3,000,000 vs 3,000,001
    b_low = eval_mpf(monthly_relevant_income_cents=709_999, contribution_period_start_date="2026-04-01")
    assert b_low["employee_mandatory_contribution_cents"] == 0
    assert b_low["employer_mandatory_contribution_cents"] == 35_500  # 709999 * 5 = 3549995 -> 35500 half-up

    b_min = eval_mpf(monthly_relevant_income_cents=710_000, contribution_period_start_date="2026-04-01")
    assert b_min["employee_mandatory_contribution_cents"] == 35_500
    assert b_min["employer_mandatory_contribution_cents"] == 35_500

    b_half = eval_mpf(monthly_relevant_income_cents=710_010, contribution_period_start_date="2026-04-01")
    assert b_half["employee_mandatory_contribution_cents"] == 35_501  # 35500.5 -> 35501 half-up

    b_max = eval_mpf(monthly_relevant_income_cents=3_000_000, contribution_period_start_date="2026-04-01")
    assert b_max["employee_mandatory_contribution_cents"] == 150_000

    b_over = eval_mpf(monthly_relevant_income_cents=3_000_001, contribution_period_start_date="2026-04-01")
    assert b_over["employee_mandatory_contribution_cents"] == 150_000

    # Holiday start-date boundaries:
    # Jan 1 (day 30 = Jan 30) & Jan 2 (day 30 = Jan 31) -> resume Feb 1
    for start_iso in ("2026-01-01", "2026-01-02"):
        r_feb = execute_tool(
            "hk_mpf_eval",
            {
                "monthly_relevant_income_cents": 1_500_000,
                "employment_start_date": start_iso,
                "contribution_period_start_date": "2026-02-01",
            },
        )
        assert r_feb["employee_contribution_holiday"] is False
        assert r_feb["employee_contributions_resume"] == "2026-02-01"
        assert r_feb["employee_mandatory_contribution_cents"] == 75_000

    # Jan 3 (day 30 = Feb 1) -> February period commences ON day 30, so Feb is exempt and resumes Mar 1
    r_jan3 = execute_tool(
        "hk_mpf_eval",
        {
            "monthly_relevant_income_cents": 1_500_000,
            "employment_start_date": "2026-01-03",
            "contribution_period_start_date": "2026-02-01",
        },
    )
    assert r_jan3["employee_contribution_holiday"] is True
    assert r_jan3["employee_contributions_resume"] == "2026-03-01"
    assert r_jan3["employee_mandatory_contribution_cents"] == 0

    # Direct Python engine guards against negative income and pre-hire contribution period
    with pytest.raises(ValueError, match="non-negative"):
        eval_mpf(monthly_relevant_income_cents=-1, contribution_period_start_date="2026-03-01")
    with pytest.raises(ValueError, match="precede"):
        eval_mpf(
            monthly_relevant_income_cents=1_500_000,
            employment_start_date="2026-01-16",
            contribution_period_start_date="2025-12-01",
        )


def test_cap485_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad_body in (
            {"monthly_relevant_income_cents": -100, "contribution_period_start_date": "2026-03-01"},
            {"monthly_relevant_income_cents": 15000.0, "contribution_period_start_date": "2026-03-01"},
            {"monthly_relevant_income_cents": True, "contribution_period_start_date": "2026-03-01"},
            {
                "monthly_relevant_income_cents": 1_500_000,
                "employment_start_date": "2026-03-15",
                "contribution_period_start_date": "2026-02-01",
            },
        ):
            resp = client.post("/v1/eval/hk_mpf_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
