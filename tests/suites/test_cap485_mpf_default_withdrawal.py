"""Unit, boundary-sweep, monotonicity, coverage-guard, and HTTP 422 tests for Cap. 485 MPF Default & Withdrawal (#191)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

TOOL = "hk_mpf_default_eval"
VECTORS_PATH = Path(__file__).resolve().parents[2] / "vectors" / "suites" / "cap485_mpf_default_withdrawal.json"


def test_cap485_default_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        res = execute_tool(vec["tool"], vec["input"])
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']}: {k} expected {v!r}, got {res[k]!r}"


def test_cap485_rollover_and_holiday_coverage_stepdown() -> None:
    # 2026-01-10 is Saturday -> Monday 2026-01-12
    sat = execute_tool(TOOL, {"contribution_period_end_date": "2025-12-31", "arrears_cents": 100000})
    assert sat["raw_contribution_day"] == "2026-01-10"
    assert sat["effective_contribution_day"] == "2026-01-12"
    assert sat["holiday_coverage_complete"] is True
    assert sat["verification_tier"] == "tier3_lean4_proved"

    # 2026-09-30 -> 2026-10-10 is Saturday -> rolls to Monday 2026-10-12
    oct_sat = execute_tool(TOOL, {"contribution_period_end_date": "2026-09-30"})
    assert oct_sat["raw_contribution_day"] == "2026-10-10"
    assert oct_sat["effective_contribution_day"] == "2026-10-12"
    assert oct_sat["rolled_over_days"] == 2

    # Year 2028 is outside pinned 2025-2027 holiday coverage -> honest Tier 1 step-down
    out_cov = execute_tool(TOOL, {"contribution_period_end_date": "2028-01-31"})
    assert out_cov["holiday_coverage_complete"] is False
    assert out_cov["verification_tier"] == "tier1_official_vectors"
    assert "stale_weight_warning" in out_cov


def test_cap485_new_hire_60th_day_boundary() -> None:
    # Hired 2026-01-01 -> day 60 is 2026-03-01 -> month is March 2026 -> due 2026-04-10 (Friday)
    r1 = execute_tool(
        TOOL,
        {
            "contribution_period_end_date": "2026-01-31",
            "is_first_contribution": True,
            "employment_start_date": "2026-01-01",
        },
    )
    assert r1["raw_contribution_day"] == "2026-04-10"
    assert r1["effective_contribution_day"] == "2026-04-10"

    # Hired 2025-11-02 -> day 60 is 2025-12-31 -> month is Dec 2025 -> due 2026-01-10 (Sat) -> 2026-01-12
    r2 = execute_tool(
        TOOL,
        {
            "contribution_period_end_date": "2025-11-30",
            "is_first_contribution": True,
            "employment_start_date": "2025-11-02",
        },
    )
    assert r2["raw_contribution_day"] == "2026-01-10"
    assert r2["effective_contribution_day"] == "2026-01-12"


def test_cap485_surcharge_admin_penalty_and_bill_boundary_sweeps() -> None:
    # Admin penalty cliff: 10% equals HK$5,000 at exactly HK$50,000 (5,000,000 cents)
    below = execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "arrears_cents": 4_999_999})
    exact = execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "arrears_cents": 5_000_000})
    above = execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "arrears_cents": 5_000_010})
    assert below["admin_financial_penalty_cents"] == 500_000
    assert exact["admin_financial_penalty_cents"] == 500_000
    assert above["admin_financial_penalty_cents"] == 500_001

    # Day-119 vs Day-120 unenacted Nov 2026 Bill flag (due 2026-02-10)
    d119 = execute_tool(
        TOOL,
        {"contribution_period_end_date": "2026-01-31", "payment_date": "2026-06-09", "arrears_cents": 100_000},
    )
    d120 = execute_tool(
        TOOL,
        {"contribution_period_end_date": "2026-01-31", "payment_date": "2026-06-10", "arrears_cents": 100_000},
    )
    assert d119["days_late"] == 119
    assert d119["unenacted_two_tier_bill_flagged"] is False
    assert d119["proposed_bill_note"] is None
    assert d120["days_late"] == 120
    assert d120["unenacted_two_tier_bill_flagged"] is True
    assert d120["s18_surcharge_cents"] == 5_000  # Still flat 5%, NOT 15%

    # Monotonicity across arrears ladder
    prev_s, prev_a = -1, -1
    for arrears in (0, 1, 99, 100, 10_000, 499_999, 500_000, 5_000_000, 10_000_000, 100_000_000):
        r = execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "arrears_cents": arrears})
        assert r["s18_surcharge_cents"] >= prev_s
        assert r["admin_financial_penalty_cents"] >= prev_a
        prev_s = r["s18_surcharge_cents"]
        prev_a = r["admin_financial_penalty_cents"]


def test_cap485_pay_record_and_criminal_tier_sweeps() -> None:
    timely = execute_tool(
        TOOL,
        {"contribution_period_end_date": "2026-01-31", "pay_record_issued_within_7_wd": True, "prior_pay_record_breaches": 5},
    )
    b0 = execute_tool(
        TOOL,
        {"contribution_period_end_date": "2026-01-31", "pay_record_issued_within_7_wd": False, "prior_pay_record_breaches": 0},
    )
    b1 = execute_tool(
        TOOL,
        {"contribution_period_end_date": "2026-01-31", "pay_record_issued_within_7_wd": False, "prior_pay_record_breaches": 1},
    )
    b2 = execute_tool(
        TOOL,
        {"contribution_period_end_date": "2026-01-31", "pay_record_issued_within_7_wd": False, "prior_pay_record_breaches": 2},
    )
    b9 = execute_tool(
        TOOL,
        {"contribution_period_end_date": "2026-01-31", "pay_record_issued_within_7_wd": False, "prior_pay_record_breaches": 9},
    )
    assert timely["pay_record_penalty_cents"] == 0
    assert (b0["pay_record_penalty_cents"], b1["pay_record_penalty_cents"], b2["pay_record_penalty_cents"], b9["pay_record_penalty_cents"]) == (
        1_000_000,
        2_000_000,
        5_000_000,
        5_000_000,
    )

    und = execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "arrears_cents": 100, "deducted_employee_share": False})
    ded = execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "arrears_cents": 100, "deducted_employee_share": True})
    assert ded["criminal_max_fine_cents"] > und["criminal_max_fine_cents"]
    assert ded["criminal_max_imprisonment_years"] > und["criminal_max_imprisonment_years"]


def test_cap485_all_six_early_withdrawal_and_normal_retirement_boundaries() -> None:
    # Normal retirement: 64 vs 65 vs 66 (no cessation declaration required)
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "normal_retirement_65", "member_age_years": 64})["withdrawal_eligible"] is False
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "normal_retirement_65", "member_age_years": 65})["withdrawal_eligible"] is True

    # Early retirement: 59 vs 60 + declaration
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "early_retirement", "member_age_years": 59, "ceased_all_employment_declared": True})["withdrawal_eligible"] is False
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "early_retirement", "member_age_years": 60, "ceased_all_employment_declared": False})["withdrawal_eligible"] is False
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "early_retirement", "member_age_years": 60, "ceased_all_employment_declared": True})["withdrawal_eligible"] is True

    # Permanent departure
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "permanent_departure", "departure_statutory_declaration": True, "non_hk_residency_proof": True})["withdrawal_eligible"] is True
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "permanent_departure", "departure_statutory_declaration": True, "non_hk_residency_proof": False})["withdrawal_eligible"] is False
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "permanent_departure", "prior_permanent_departure_claimed": True, "departure_statutory_declaration": True, "non_hk_residency_proof": True})["withdrawal_eligible"] is False

    # Total incapacity
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "total_incapacity", "total_incapacity_medical_cert": False})["withdrawal_eligible"] is False
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "total_incapacity", "total_incapacity_medical_cert": True})["withdrawal_eligible"] is True

    # Terminal illness: 12 vs 13 months cert age
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "terminal_illness", "terminal_illness_medical_cert": True, "terminal_illness_cert_age_months": 12})["withdrawal_eligible"] is True
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "terminal_illness", "terminal_illness_medical_cert": True, "terminal_illness_cert_age_months": 13})["withdrawal_eligible"] is False

    # Small balance: 499999 / 500000 / 500001; months 11 / 12 / 13; other schemes 0 / 1
    sb_base = {
        "contribution_period_end_date": "2026-01-31",
        "withdrawal_ground": "small_balance",
        "account_balance_cents": 500000,
        "other_schemes_balance_cents": 0,
        "months_since_last_contribution": 12,
        "no_intent_to_work_declared": True,
    }
    assert execute_tool(TOOL, sb_base)["withdrawal_eligible"] is True
    assert execute_tool(TOOL, {**sb_base, "account_balance_cents": 500001})["withdrawal_eligible"] is False
    assert execute_tool(TOOL, {**sb_base, "months_since_last_contribution": 11})["withdrawal_eligible"] is False
    assert execute_tool(TOOL, {**sb_base, "other_schemes_balance_cents": 1})["withdrawal_eligible"] is False
    assert execute_tool(TOOL, {**sb_base, "no_intent_to_work_declared": False})["withdrawal_eligible"] is False

    # Death
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "death", "death_claim_by_personal_rep": False})["withdrawal_eligible"] is False
    assert execute_tool(TOOL, {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "death", "death_claim_by_personal_rep": True})["withdrawal_eligible"] is True


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"contribution_period_end_date": "2026-01-31", "unknown_field": 1},
        {"contribution_period_end_date": "2026-01-31", "arrears_cents": 100.5},
        {"contribution_period_end_date": "2026-01-31", "arrears_cents": True},
        {"contribution_period_end_date": "2026-01-31", "arrears_cents": -1},
        {"contribution_period_end_date": "2026-01-31", "arrears_cents": None},
        {"contribution_period_end_date": "2026-01-31", "is_first_contribution": True},
        {"contribution_period_end_date": "2026-01-31", "withdrawal_ground": "bogus"},
        {"contribution_period_end_date": "2026-01-31", "severe_weather_days": ["2026-01-01"] * 31},
        {"contribution_period_end_date": "2026-01-31", "severe_weather_days": "2026-01-01"},
        {"contribution_period_end_date": "2026-01-31", "severe_weather_days": {"2026-05-11": 1}},
        {"contribution_period_end_date": "not-a-date"},
    ],
)
def test_cap485_http_422_rejects_bad_inputs(bad_payload: dict[str, object]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, f"{bad_payload} returned {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
