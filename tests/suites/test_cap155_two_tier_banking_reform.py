"""Unit, boundary-sweep, HTTP 422, and import-order tests for Cap. 155 Ord. No. 12 of 2026 two-tier banking reform (#474)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES, RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap155_two_tier_banking_reform import (
    FACT_FILE,
    MAX_AMOUNT_CENTS,
    MAX_MONTHS,
    STATUTORY_CUTOFFS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap155_two_tier_banking_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap155_two_tier_banking_reform.json"


def _load_vectors() -> list[dict[str, Any]]:
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]


def test_tool_registered_and_metadata() -> None:
    assert TOOL in KNOWN_TOOL_NAMES
    assert STATUTORY_CUTOFFS["cap155_two_tier_commencement"] == "2027-01-01"
    assert STATUTORY_CUTOFFS["cap155_dtc_sunset_revocation"] == "2032-01-01"
    fact = json.loads((REPO_ROOT / FACT_FILE).read_text(encoding="utf-8"))
    assert fact["reform_commencement_date"] == "2027-01-01"
    assert fact["dtc_sunset_date"] == "2032-01-01"


def test_fresh_subprocess_import_order_registers_tool() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import hk_rules_mcp.rules.cap155_two_tier_banking_reform; "
                "from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES; "
                f"assert {TOOL!r} in KNOWN_TOOL_NAMES"
            ),
        ],
        check=False,
        text=True,
        capture_output=True,
        timeout=30,
        cwd=str(REPO_ROOT),
    )
    assert proc.returncode == 0, proc.stderr


@pytest.mark.parametrize("vector", _load_vectors(), ids=lambda v: v["id"])
def test_worked_vectors(vector: dict[str, Any]) -> None:
    assert vector["tool"] == TOOL
    assert vector["source_type"] == "clean_room_synthetic"
    res = execute_tool(TOOL, vector["input"])
    assert res["ok"] is True
    assert res["verification_tier"] == "tier3_lean4_proved"
    for key, expected in vector["expect"].items():
        assert res[key] == expected, (vector["id"], key, res[key], expected)


def test_effective_date_cutoff_sweeps() -> None:
    base = {
        "institution_tier": "deposit_taking_company",
        "is_authorization_suspended": False,
        "paid_up_capital_cents": 10_000_000_000,
        "is_existing_pre_2027_dtc": True,
        "deposit_amount_cents": 10_000_000,
        "deposit_maturity_months": 3,
    }
    pre = execute_tool(TOOL, {**base, "assessment_date": "2026-12-31"})
    start = execute_tool(TOOL, {**base, "assessment_date": "2027-01-01"})
    last_trans = execute_tool(TOOL, {**base, "assessment_date": "2031-12-31"})
    sunset = execute_tool(TOOL, {**base, "assessment_date": "2032-01-01"})

    assert pre["banking_regime"] == "legacy_three_tier"
    assert pre["days_until_dtc_sunset"] == 1827
    assert start["banking_regime"] == "transitional_two_tier_window"
    assert start["days_until_dtc_sunset"] == 1826
    assert last_trans["banking_regime"] == "transitional_two_tier_window"
    assert last_trans["days_until_dtc_sunset"] == 1
    assert last_trans["s21j_auto_revocation_triggered"] is False
    assert sunset["banking_regime"] == "two_tier_post_sunset"
    assert sunset["days_until_dtc_sunset"] == 0
    assert sunset["s21j_auto_revocation_triggered"] is True
    assert sunset["overall_compliant"] is False


@pytest.mark.parametrize(
    ("tier", "floor_cents"),
    [
        ("licensed_bank", 30_000_000_000),
        ("restricted_licence_bank", 10_000_000_000),
        ("deposit_taking_company", 2_500_000_000),
    ],
)
def test_capital_floor_boundary_sweep(tier: str, floor_cents: int) -> None:
    below = execute_tool(
        TOOL,
        {
            "assessment_date": "2027-05-01",
            "institution_tier": tier,
            "is_authorization_suspended": False,
            "paid_up_capital_cents": floor_cents - 1,
            "deposit_amount_cents": 50_000_000,
            "deposit_maturity_months": 3,
        },
    )
    at = execute_tool(
        TOOL,
        {
            "assessment_date": "2027-05-01",
            "institution_tier": tier,
            "is_authorization_suspended": False,
            "paid_up_capital_cents": floor_cents,
            "deposit_amount_cents": 50_000_000,
            "deposit_maturity_months": 3,
        },
    )
    above = execute_tool(
        TOOL,
        {
            "assessment_date": "2027-05-01",
            "institution_tier": tier,
            "is_authorization_suspended": False,
            "paid_up_capital_cents": floor_cents + 1,
            "deposit_amount_cents": 50_000_000,
            "deposit_maturity_months": 3,
        },
    )
    assert below["capital_compliant"] is False
    assert below["capital_shortfall_cents"] == 1
    assert at["capital_compliant"] is True
    assert at["capital_shortfall_cents"] == 0
    assert above["capital_compliant"] is True
    assert above["capital_shortfall_cents"] == 0


def test_deposit_size_and_maturity_boundary_sweeps() -> None:
    # RLB deposit HK$500k - 1c / HK$500k / HK$500k + 1c
    for delta, ok, shortfall in [(-1, False, 1), (0, True, 0), (1, True, 0)]:
        r = execute_tool(
            TOOL,
            {
                "assessment_date": "2029-01-01",
                "institution_tier": "restricted_licence_bank",
                "is_authorization_suspended": False,
                "paid_up_capital_cents": 10_000_000_000,
                "deposit_amount_cents": 50_000_000 + delta,
                "deposit_maturity_months": 0,
            },
        )
        assert r["deposit_size_compliant"] is ok
        assert r["deposit_amount_shortfall_cents"] == shortfall

    # DTC deposit HK$100k & maturity 3m boundary
    for delta, ok, shortfall in [(-1, False, 1), (0, True, 0), (1, True, 0)]:
        r = execute_tool(
            TOOL,
            {
                "assessment_date": "2029-01-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "paid_up_capital_cents": 2_500_000_000,
                "deposit_amount_cents": 10_000_000 + delta,
                "deposit_maturity_months": 3,
            },
        )
        assert r["deposit_gate_compliant"] is ok
        assert r["deposit_amount_shortfall_cents"] == shortfall

    for months, ok, shortfall in [(2, False, 1), (3, True, 0), (4, True, 0)]:
        r = execute_tool(
            TOOL,
            {
                "assessment_date": "2029-01-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "paid_up_capital_cents": 2_500_000_000,
                "deposit_amount_cents": 10_000_000,
                "deposit_maturity_months": months,
            },
        )
        assert r["deposit_maturity_compliant"] is ok
        assert r["deposit_maturity_shortfall_months"] == shortfall


def test_converted_rlb_renewal_past_sunset_500k_boundary() -> None:
    base = {
        "institution_tier": "restricted_licence_bank",
        "is_authorization_suspended": False,
        "paid_up_capital_cents": 10_000_000_000,
        "is_existing_pre_2027_dtc": True,
        "is_converted_rlb": True,
        "transition_effective_date": "2028-06-01",
        "is_legacy_pre_transition_deposit": True,
        "is_renewal_or_rollover": True,
        "deposit_maturity_months": 3,
        "deposit_maturity_date": "2032-01-01",
    }
    below = execute_tool(TOOL, {**base, "assessment_date": "2031-10-15", "deposit_amount_cents": 49_999_999})
    at_500k_pre = execute_tool(TOOL, {**base, "assessment_date": "2031-10-15", "deposit_amount_cents": 50_000_000})
    at_500k_post = execute_tool(TOOL, {**base, "assessment_date": "2032-01-01", "deposit_amount_cents": 50_000_000})

    assert below["deposit_handling_regime"] == "renewal_past_sunset_barred"
    assert below["effective_min_deposit_cents"] == 50_000_000
    assert below["effective_min_maturity_months"] == 0
    assert below["deposit_size_compliant"] is False
    assert below["deposit_amount_shortfall_cents"] == 1
    assert below["deposit_gate_compliant"] is False
    assert below["legacy_repayment_or_suspense_required"] is True
    assert below["overall_compliant"] is False

    assert at_500k_pre["deposit_handling_regime"] == "rlb_standard_floor"
    assert at_500k_pre["effective_min_deposit_cents"] == 50_000_000
    assert at_500k_pre["deposit_gate_compliant"] is True
    assert at_500k_pre["legacy_repayment_or_suspense_required"] is False
    assert at_500k_pre["overall_compliant"] is True

    assert at_500k_post["deposit_handling_regime"] == "rlb_standard_floor"
    assert at_500k_post["deposit_gate_compliant"] is True
    assert at_500k_post["overall_compliant"] is True


@pytest.mark.parametrize("maturity_months", [0, 1])
@pytest.mark.parametrize(
    ("is_renewal", "maturity_date"),
    [
        (False, None),
        (True, "2031-12-31"),
        (True, "2032-01-01"),
    ],
)
def test_converted_rlb_legacy_500k_short_term_always_standard_floor(
    maturity_months: int,
    is_renewal: bool,
    maturity_date: str | None,
) -> None:
    payload = {
        "assessment_date": "2031-11-15",
        "institution_tier": "restricted_licence_bank",
        "is_authorization_suspended": False,
        "paid_up_capital_cents": 10_000_000_000,
        "is_existing_pre_2027_dtc": True,
        "is_converted_rlb": True,
        "transition_effective_date": "2028-06-01",
        "deposit_amount_cents": 50_000_000,
        "deposit_maturity_months": maturity_months,
        "is_legacy_pre_transition_deposit": True,
        "is_renewal_or_rollover": is_renewal,
        "deposit_maturity_date": maturity_date,
    }
    res = execute_tool(TOOL, payload)
    assert res["deposit_handling_regime"] == "rlb_standard_floor"
    assert res["legacy_grandfathering_applied"] is False
    assert res["effective_min_deposit_cents"] == 50_000_000
    assert res["effective_min_maturity_months"] == 0
    assert res["deposit_gate_compliant"] is True
    assert res["legacy_repayment_or_suspense_required"] is False
    assert res["overall_compliant"] is True


@pytest.mark.parametrize(
    ("payload", "err_hint"),
    [
        (
            {
                "assessment_date": "2027-01-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "extra_unexpected_field": 1,
            },
            "Unknown argument",
        ),
        (
            {
                "assessment_date": "2027-01-01\n",
                "institution_tier": "licensed_bank",
                "is_authorization_suspended": False,
            },
            "strict YYYY-MM-DD",
        ),
        (
            {
                "assessment_date": "2027-02-29",
                "institution_tier": "licensed_bank",
                "is_authorization_suspended": False,
            },
            ("day is out of range", "range 1.."),
        ),
        (
            {
                "assessment_date": "2027-01-01",
                "institution_tier": "licensed_bank",
            },
            "is_authorization_suspended",
        ),
        (
            {
                "assessment_date": "2027-01-01",
                "institution_tier": "licensed_bank",
                "is_authorization_suspended": "false",
            },
            "boolean",
        ),
        (
            {
                "assessment_date": "2027-01-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "paid_up_capital_cents": MAX_AMOUNT_CENTS + 1,
            },
            "paid_up_capital_cents",
        ),
        (
            {
                "assessment_date": "2027-01-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "deposit_maturity_months": MAX_MONTHS + 1,
            },
            "deposit_maturity_months",
        ),
        (
            {
                "assessment_date": "2027-06-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "has_given_transition_notice": True,
            },
            "transition_notice_date is required",
        ),
        (
            {
                "assessment_date": "2027-06-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "has_given_transition_notice": True,
                "transition_notice_date": "2027-06-02",
            },
            "cannot be after assessment_date",
        ),
        (
            {
                "assessment_date": "2028-06-01",
                "institution_tier": "restricted_licence_bank",
                "is_authorization_suspended": False,
                "is_converted_rlb": True,
                "has_given_transition_notice": True,
                "transition_notice_date": "2028-05-02",
                "transition_effective_date": "2028-05-01",
            },
            "cannot be after transition_effective_date",
        ),
        (
            {
                "assessment_date": "2028-06-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "is_converted_rlb": True,
                "transition_effective_date": "2028-05-01",
            },
            "restricted_licence_bank",
        ),
        (
            {
                "assessment_date": "2032-02-01",
                "institution_tier": "restricted_licence_bank",
                "is_authorization_suspended": False,
                "is_converted_rlb": True,
                "transition_effective_date": "2032-01-01",
            },
            "2027-01-01 to 2031-12-31",
        ),
        (
            {
                "assessment_date": "2029-06-01",
                "institution_tier": "restricted_licence_bank",
                "is_authorization_suspended": False,
                "is_converted_rlb": True,
                "transition_effective_date": "2028-06-01",
                "is_legacy_pre_transition_deposit": True,
                "is_renewal_or_rollover": True,
                "deposit_maturity_date": "2029-05-31",
            },
            "cannot be before assessment_date",
        ),
        (
            {
                "assessment_date": "2029-06-01",
                "institution_tier": "restricted_licence_bank",
                "is_authorization_suspended": False,
                "is_converted_rlb": True,
                "transition_effective_date": "2028-06-01",
                "is_legacy_pre_transition_deposit": True,
                "is_renewal_or_rollover": True,
                "is_designated_suspense_account": True,
                "deposit_maturity_date": "2030-06-01",
            },
            "cannot both be true",
        ),
        (
            {
                "assessment_date": "2029-06-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "is_legacy_pre_transition_deposit": True,
            },
            "is_converted_rlb",
        ),
        (
            {
                "assessment_date": "2029-06-01",
                "institution_tier": "licensed_bank",
                "is_authorization_suspended": False,
                "is_existing_pre_2027_dtc": True,
            },
            "cannot be true for institution_tier 'licensed_bank'",
        ),
        (
            {
                "assessment_date": "2029-06-01",
                "institution_tier": "licensed_bank",
                "is_authorization_suspended": False,
                "deposit_maturity_date": "2030-01-01",
            },
            "deposit_maturity_date must be null",
        ),
        (
            {
                "assessment_date": "2028-06-01",
                "institution_tier": "restricted_licence_bank",
                "is_authorization_suspended": False,
                "is_converted_rlb": True,
                "has_given_transition_notice": True,
                "transition_notice_date": "2026-12-31",
                "transition_effective_date": "2028-05-01",
            },
            "on or after 2027-01-01",
        ),
    ],
)
def test_http_422_rejections(payload: dict[str, Any], err_hint: str | tuple[str, ...]) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        resp = client.post(f"/v1/eval/{TOOL}", json=payload)
        assert resp.status_code == 422, (payload, resp.status_code, resp.text)
        body = resp.text
        if isinstance(err_hint, tuple):
            assert any(h in body for h in err_hint), (err_hint, body)
        else:
            assert err_hint in body, (err_hint, body)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
