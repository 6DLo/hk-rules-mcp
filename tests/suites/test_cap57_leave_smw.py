"""Tier 2 boundary sweeps and HTTP 422 validation tests for Cap. 57 holidays/leave & Cap. 608 SMW."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp import engine
from hk_rules_mcp.mcp_server import RATE_LIMITER, TOOLS, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_cap57_holiday_ladder_annual_leave_and_cap608_smw_cutoffs() -> None:
    # Annual leave 0..10 years: 0, 7, 7, 8, 9, 10, 11, 12, 13, 14, 14
    expected_al = [0, 7, 7, 8, 9, 10, 11, 12, 13, 14, 14]
    for yrs, exp_days in enumerate(expected_al):
        res = execute_tool(
            "hk_employment_eval",
            {
                "mode": "leave_smw",
                "evaluation_date": "2026-05-01",
                "completed_years_of_service": yrs,
                "duty_hours_tenths": 1600,
                "wages_payable_for_period_cents": 1_800_000,
            },
        )
        assert res["annual_leave_days"] == exp_days
        assert res["statutory_holiday_count"] == 15
        assert res["smw_hourly_rate_cents"] == 4310
        assert res["employer_must_record_hours"] is False

    # Phased statutory holiday transitions: 2024 (14), 2026 (15), 2028 (16), 2030 (17)
    for d_iso, exp_hols in (
        ("2024-06-01", 14),
        ("2026-01-01", 15),
        ("2028-01-01", 16),
        ("2030-01-01", 17),
    ):
        r = execute_tool(
            "hk_employment_eval",
            {
                "evaluation_date": d_iso,
                "duty_hours_tenths": 1000,
                "wages_payable_for_period_cents": 500_000,
            },
        )
        assert r["statutory_holiday_count"] == exp_hols

    # On-duty meal break counts toward SMW floor; live-in domestic worker is exempt from Cap. 608
    on_duty_meal = execute_tool(
        "hk_employment_eval",
        {
            "mode": "leave_smw",
            "evaluation_date": "2026-05-15",
            "duty_hours_tenths": 1800,
            "meal_break_hours_tenths": 200,
            "meal_break_on_duty_or_contractual": True,
            "wages_payable_for_period_cents": 800_000,
        },
    )
    assert on_duty_meal["countable_hours_tenths"] == 2000
    assert on_duty_meal["smw_minimum_wage_floor_cents"] == 862_000
    assert on_duty_meal["smw_top_up_required_cents"] == 62_000

    fdh = execute_tool(
        "hk_employment_eval",
        {
            "mode": "leave_smw",
            "evaluation_date": "2026-05-15",
            "duty_hours_tenths": 2000,
            "wages_payable_for_period_cents": 500_000,
            "exemption_type": "live_in_domestic_worker",
        },
    )
    assert fdh["is_smw_compliant"] is True
    assert fdh["smw_minimum_wage_floor_cents"] == 0
    assert fdh["employer_must_record_hours"] is False


def test_cap608_smw_date_cutoffs_and_recording_cap_cliffs() -> None:
    # +-1 day SMW cutoff sweeps: 2025-04-30/2025-05-01 and 2026-04-30/2026-05-01
    for d_iso, exp_rate, exp_cap in (
        ("2025-04-30", 4000, 1_630_000),
        ("2025-05-01", 4210, 1_720_000),
        ("2026-04-30", 4210, 1_720_000),
        ("2026-05-01", 4310, 1_760_000),
    ):
        res = execute_tool(
            "hk_employment_eval",
            {
                "mode": "leave_smw",
                "evaluation_date": d_iso,
                "duty_hours_tenths": 1000,
                "wages_payable_for_period_cents": 2_000_000,
            },
        )
        assert res["smw_hourly_rate_cents"] == exp_rate
        assert res["hours_recording_monthly_cap_cents"] == exp_cap

    # +-1 cent monthly hours-recording exemption cap cliffs:
    # 1,719,999 vs 1,720,000 (pre-2026-05-01) and 1,759,999 vs 1,760,000 (>= 2026-05-01)
    for d_iso, wages_cents, exp_must_record in (
        ("2026-04-30", 1_719_999, True),
        ("2026-04-30", 1_720_000, False),
        ("2026-05-01", 1_759_999, True),
        ("2026-05-01", 1_760_000, False),
    ):
        res = execute_tool(
            "hk_employment_eval",
            {
                "mode": "leave_smw",
                "evaluation_date": d_iso,
                "duty_hours_tenths": 2000,
                "wages_payable_for_period_cents": wages_cents,
                "is_monthly_wage_period": True,
            },
        )
        assert res["employer_must_record_hours"] is exp_must_record
        assert res["recording_cap_effective_cents"] == res["hours_recording_monthly_cap_cents"]


def test_cap57_s49a_non_monthly_wage_period_pro_rata_and_schema() -> None:
    emp_tool = next(t for t in TOOLS if t["name"] == "hk_employment_eval")
    assert "weekly_records" not in emp_tool["inputSchema"].get("required", [])
    assert "wage_period_days" in emp_tool["inputSchema"]["properties"]

    # High-wage non-monthly exemption: HK$50,000 for 14 days in May 2026 (31 days)
    high_wage_14d = execute_tool(
        "hk_employment_eval",
        {
            "mode": "leave_smw",
            "evaluation_date": "2026-05-15",
            "duty_hours_tenths": 1000,
            "wages_payable_for_period_cents": 5_000_000,
            "is_monthly_wage_period": False,
            "wage_period_days": 14,
        },
    )
    assert high_wage_14d["recording_cap_effective_cents"] == (1_760_000 * 14) // 31
    assert high_wage_14d["employer_must_record_hours"] is False

    # Exact cross-multiplied boundary in May 2026 (1,760,000 * 14 / 31 = 794,838.709...)
    below_exact = execute_tool(
        "hk_employment_eval",
        {
            "mode": "leave_smw",
            "evaluation_date": "2026-05-15",
            "duty_hours_tenths": 1000,
            "wages_payable_for_period_cents": 794_838,
            "is_monthly_wage_period": False,
            "wage_period_days": 14,
        },
    )
    assert below_exact["employer_must_record_hours"] is True

    at_or_above_exact = execute_tool(
        "hk_employment_eval",
        {
            "mode": "leave_smw",
            "evaluation_date": "2026-05-15",
            "duty_hours_tenths": 1000,
            "wages_payable_for_period_cents": 794_839,
            "is_monthly_wage_period": False,
            "wage_period_days": 14,
        },
    )
    assert at_or_above_exact["employer_must_record_hours"] is False

    with pytest.raises(ValueError, match="wage_period_days"):
        engine.eval_leave_smw(
            evaluation_date="2026-05-15",
            duty_hours_tenths=1000,
            wages_payable_for_period_cents=5_000_000,
            is_monthly_wage_period=False,
        )


def test_cap57_leave_smw_engine_vs_pinned_facts_parity() -> None:
    facts = json.loads((REPO_ROOT / "facts" / "cap57_leave_smw.json").read_text(encoding="utf-8"))

    for row in facts["phased_statutory_holidays_by_year"]:
        min_y = row.get("min_year", 2021)
        max_y = row.get("max_year", 2030)
        for yr in sorted({min_y, max_y}):
            assert engine._cap57_statutory_holiday_count(yr) == row["holiday_count"]
            if yr >= 2023:
                res = engine.eval_leave_smw(
                    evaluation_date=f"{yr}-06-01",
                    duty_hours_tenths=1000,
                    wages_payable_for_period_cents=1_000_000,
                )
                assert res["statutory_holiday_count"] == row["holiday_count"]

    for yrs_key, exp_days in facts["annual_leave_days_by_completed_service_years"].items():
        yrs = 9 if yrs_key == "9_plus" else int(yrs_key)
        res = engine.eval_leave_smw(
            evaluation_date="2026-06-01",
            duty_hours_tenths=1000,
            wages_payable_for_period_cents=1_000_000,
            completed_years_of_service=yrs,
        )
        assert res["annual_leave_days"] == exp_days

    for period in facts["smw_and_recording_cap_periods"]:
        for d_iso in [period["start_date"]] + ([period["end_date"]] if period["end_date"] else []):
            res = engine.eval_leave_smw(
                evaluation_date=d_iso,
                duty_hours_tenths=1000,
                wages_payable_for_period_cents=2_000_000,
            )
            assert res["smw_hourly_rate_cents"] == period["smw_hourly_rate_cents"]
            assert res["hours_recording_monthly_cap_cents"] == period["hours_recording_monthly_cap_cents"]


def test_cap57_leave_smw_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        ok_resp = client.post(
            "/v1/eval/hk_employment_eval",
            json={
                "mode": "leave_smw",
                "evaluation_date": "2026-05-15",
                "duty_hours_tenths": 1000,
                "wages_payable_for_period_cents": 5_000_000,
                "is_monthly_wage_period": False,
                "wage_period_days": 14,
            },
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["employer_must_record_hours"] is False

        for bad_body in (
            {"mode": "leave_smw", "evaluation_date": "2026-05-01", "duty_hours_tenths": -10, "wages_payable_for_period_cents": 500_000},
            {"mode": "leave_smw", "evaluation_date": "2026-05-01", "duty_hours_tenths": 100.5, "wages_payable_for_period_cents": 500_000},
            {"mode": "leave_smw", "evaluation_date": "2022-01-01", "duty_hours_tenths": 1000, "wages_payable_for_period_cents": 500_000},
            {"mode": "unknown_mode", "evaluation_date": "2026-05-01", "duty_hours_tenths": 1000, "wages_payable_for_period_cents": 500_000},
            {"mode": "leave_smw", "evaluation_date": "2026-05-15", "duty_hours_tenths": 1000, "wages_payable_for_period_cents": 5_000_000, "is_monthly_wage_period": False},
            {"mode": "leave_smw", "evaluation_date": "2026-05-15", "duty_hours_tenths": 1000, "wages_payable_for_period_cents": 5_000_000, "is_monthly_wage_period": False, "wage_period_days": 32},
        ):
            resp = client.post("/v1/eval/hk_employment_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
