"""Unit, boundary-sweep, vector, and HTTP 422 validation tests for Cap. 163 Money Lenders (`hk_money_lenders_eval`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import app, execute_tool
from hk_rules_mcp.rules.cap163_money_lenders_caps import LEAN_THEOREMS

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_money_lenders_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap163_money_lenders_caps.json"


def _eval(**kwargs: Any) -> dict[str, Any]:
    return execute_tool(TOOL, kwargs)


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "agreement_date": "2026-06-01",
        "amount_borrowed_cents": 1_000_000,
        "amount_deducted_cents": 0,
        "instalment_amount_cents": 1_200_000,
        "instalment_count": 1,
        "instalment_unit": "month",
        "interval_complete_period": True,
        "interval_periods": 12,
    }
    payload.update(overrides)
    return payload


def test_worked_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True, vec["id"]
        assert res["verification_tier"] == "tier3_lean4_proved", vec["id"]
        assert tuple(res["lean_theorems"]) == LEAN_THEOREMS, vec["id"]
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']}: {key} got {res[key]!r}, expected {expected!r}"


def test_2022_12_30_rate_cap_cutoff_sweep() -> None:
    # 36.00% exact, 36.0001% (catches exact rational rounding cliff), 48.00%, 48.0001%, 60.00%, 60.0001%
    cases = [
        # (agreement_date, instalment_cents, expected_s25, expected_s24, expected_status)
        ("2022-12-29", 1_480_000, False, False, "within_statutory_cap"),
        ("2022-12-29", 1_480_001, True, False, "presumed_extortionate"),
        ("2022-12-29", 1_600_000, True, False, "presumed_extortionate"),
        ("2022-12-29", 1_600_001, True, True, "illegal_criminal_rate"),
        ("2022-12-30", 1_360_000, False, False, "within_statutory_cap"),
        ("2022-12-30", 1_360_001, True, False, "presumed_extortionate"),
        ("2022-12-30", 1_480_000, True, False, "presumed_extortionate"),
        ("2022-12-30", 1_480_001, True, True, "illegal_criminal_rate"),
    ]
    for date_iso, inst_cents, exp_s25, exp_s24, exp_status in cases:
        res = _eval(**_base(agreement_date=date_iso, instalment_amount_cents=inst_cents))
        assert res["exceeds_s25_extortionate_threshold"] is exp_s25, (date_iso, inst_cents)
        assert res["exceeds_s24_criminal_cap"] is exp_s24, (date_iso, inst_cents)
        assert res["rate_status"] == exp_status, (date_iso, inst_cents)


def test_upfront_deduction_monotonicity() -> None:
    prev_num = -1
    prev_den = 1
    prev_bps = -1
    for deducted in (0, 50_000, 100_000, 200_000, 400_000):
        res = _eval(
            agreement_date="2025-01-01",
            amount_borrowed_cents=1_000_000,
            amount_deducted_cents=deducted,
            instalment_amount_cents=120_000,
            instalment_count=12,
        )
        assert res["principal_appropriation_bps"] + res["interest_appropriation_bps"] == 10_000
        assert res["effective_rate_numerator"] * prev_den >= prev_num * res["effective_rate_denominator"]
        assert res["effective_rate_bps"] >= prev_bps
        prev_num = res["effective_rate_numerator"]
        prev_den = res["effective_rate_denominator"]
        prev_bps = res["effective_rate_bps"]


def test_2026_08_01_dsr_income_and_repayment_cliffs() -> None:
    # Effective date cliff
    before = _eval(**_base(agreement_date="2026-07-31", borrower_monthly_income_cents=600_000))
    assert before["dsr_regime_active"] is False
    assert before["dsr_status"] == "before_2026_08_01_effective_date"

    # Secured loan excluded
    secured = _eval(**_base(agreement_date="2026-08-01", is_unsecured_personal_loan=False, borrower_monthly_income_cents=500_000))
    assert secured["dsr_status"] == "not_unsecured_personal_loan"
    assert secured["overall_compliant"] is True

    # Income omitted on post-2026-08-01 unsecured loan
    missing_inc = _eval(**_base(agreement_date="2026-08-01"))
    assert missing_inc["dsr_status"] == "income_not_provided"
    assert missing_inc["borrower_monthly_income_cents"] is None
    assert missing_inc["overall_compliant"] is False

    # HK$6,000 cliff (35% -> 40%)
    at_6k_ok = _eval(
        agreement_date="2026-08-01",
        amount_borrowed_cents=2_000_000,
        amount_deducted_cents=0,
        instalment_amount_cents=210_000,
        instalment_count=12,
        borrower_monthly_income_cents=600_000,
    )
    assert at_6k_ok["dsr_cap_bps"] == 3500
    assert at_6k_ok["dsr_max_monthly_repayment_cents"] == 210_000
    assert at_6k_ok["dsr_exceeds_cap"] is False

    at_6k_over = _eval(
        agreement_date="2026-08-01",
        amount_borrowed_cents=2_000_000,
        amount_deducted_cents=0,
        instalment_amount_cents=210_001,
        instalment_count=12,
        borrower_monthly_income_cents=600_000,
    )
    assert at_6k_over["dsr_cap_bps"] == 3500
    assert at_6k_over["dsr_exceeds_cap"] is True
    assert at_6k_over["overall_compliant"] is False

    above_6k = _eval(
        agreement_date="2026-08-01",
        amount_borrowed_cents=2_000_000,
        amount_deducted_cents=0,
        instalment_amount_cents=210_001,
        instalment_count=12,
        borrower_monthly_income_cents=600_001,
    )
    assert above_6k["dsr_cap_bps"] == 4000
    assert above_6k["dsr_exceeds_cap"] is False

    # HK$12,000 cliff (40% -> uncapped; HK$50k borrowed so rate is 28.06% < 36% cap)
    at_12k_over = _eval(
        agreement_date="2026-08-01",
        amount_borrowed_cents=5_000_000,
        amount_deducted_cents=0,
        instalment_amount_cents=480_001,
        instalment_count=12,
        borrower_monthly_income_cents=1_200_000,
    )
    assert at_12k_over["dsr_cap_bps"] == 4000
    assert at_12k_over["dsr_exceeds_cap"] is True

    above_12k = _eval(
        agreement_date="2026-08-01",
        amount_borrowed_cents=5_000_000,
        amount_deducted_cents=0,
        instalment_amount_cents=480_001,
        instalment_count=12,
        borrower_monthly_income_cents=1_200_001,
    )
    assert above_12k["dsr_cap_bps"] is None
    assert above_12k["dsr_status"] == "above_low_income_threshold"
    assert above_12k["overall_compliant"] is True

    # Zero income edge cases
    zero_inc_pos = _eval(
        agreement_date="2026-08-01",
        amount_borrowed_cents=100_000,
        amount_deducted_cents=0,
        instalment_amount_cents=10_000,
        instalment_count=12,
        borrower_monthly_income_cents=0,
    )
    assert zero_inc_pos["dsr_bps"] is None
    assert zero_inc_pos["dsr_exceeds_cap"] is True
    assert zero_inc_pos["dsr_max_monthly_repayment_cents"] == 0


def test_http_422_bad_inputs() -> None:
    client = TestClient(app)
    bad_payloads = [
        _base(agreement_date="1980-12-11"),
        _base(amount_deducted_cents=1_000_000),  # equal to borrowed
        _base(instalment_amount_cents=500_000),  # total payable < net principal
        _base(interval_complete_period=True, interval_days=30),
        _base(interval_complete_period=False, interval_periods=1, interval_days=30),
        _base(interval_complete_period=False),  # missing interval_days
        _base(instalment_unit="quarter"),
        _base(amount_borrowed_cents=0),
        _base(instalment_count=601),
        _base(unknown_field=1),
        _base(borrower_monthly_income_cents=None),
    ]
    for body in bad_payloads:
        resp = client.post(f"/v1/eval/{TOOL}", json=body)
        assert resp.status_code == 422, f"Expected 422 for {body}, got {resp.status_code}: {resp.text}"
