"""Tests for Cap. 622 Part 17A inward re-domiciliation & s. 750 deregistration gates (Pure Python Tier 2)."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap622_redomiciliation_eval"
FACT_NAME = "cap622_redomiciliation_dereg.json"


def _inward(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "inward_redomiciliation",
        "application_date": "2025-05-23",
        "company_type": "private_limited_by_shares",
        "first_financial_year_completed": True,
        "solvency_horizon_months": 12,
        "director_solvency_certificate_signed": True,
        "member_resolution_bps": 7500,
    }
    payload.update(overrides)
    return payload


def _s750(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "s750_deregistration",
        "company_type": "private_limited_by_shares",
        "unanimous_member_consent": True,
        "never_commenced_business": False,
        "months_since_last_operation": 3,
        "no_outstanding_liabilities": True,
        "not_party_to_legal_proceedings": True,
        "no_hk_immovable_property": True,
        "ird_notice_of_no_objection": True,
    }
    payload.update(overrides)
    return payload


def _assert_receipt_metadata(res: dict[str, Any], *, expected_regime: str) -> None:
    assert res["ok"] is True
    assert res["rule_id"] == "cap622.redomiciliation_dereg"
    assert res["regime_applied"] == expected_regime
    assert res["verification_tier"] == "tier2_boundary_swept"
    assert res["lean_theorems"] == []
    assert isinstance(res["statutory_basis"], str) and "Cap. 622" in res["statutory_basis"]
    assert [p["file"] for p in res["fact_provenance"]] == [f"facts/{FACT_NAME}"]


def test_pin_and_worked_vectors() -> None:
    raw = (ROOT / "facts" / FACT_NAME).read_bytes()
    pin = json.loads((ROOT / "facts" / "pins" / FACT_NAME).read_text(encoding="utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap622"
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"

    vectors = json.loads((ROOT / "vectors" / "suites" / FACT_NAME).read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 5
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = execute_tool(TOOL, vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']}: {key}={res[key]!r} != {expected!r}"


def test_part17a_effective_date_cutoff_sweep() -> None:
    cases = (
        ("2025-05-22", False, "pre_2025_05_23_unavailable"),
        ("2025-05-23", True, "post_2025_05_23_part_17a"),
        ("2025-05-24", True, "post_2025_05_23_part_17a"),
    )
    results = []
    for app_date, expected_ok, expected_regime in cases:
        res = execute_tool(TOOL, _inward(application_date=app_date))
        _assert_receipt_metadata(res, expected_regime=expected_regime)
        assert res["regime_in_force"] is expected_ok
        assert res["eligible"] is expected_ok
        assert res["overall_compliant"] is expected_ok
        results.append(res["eligible"])
    # Monotonicity across effective-date cutoff
    assert results == sorted(results)


@pytest.mark.parametrize(
    ("company_type", "expected_part17a", "expected_s750"),
    [
        ("private_limited_by_shares", True, True),
        ("public_limited_by_shares", True, False),
        ("private_unlimited_with_share_capital", True, True),
        ("public_unlimited_with_share_capital", True, False),
        ("limited_by_guarantee", False, True),
        ("unlimited_without_share_capital", False, False),
    ],
)
def test_company_type_eligibility_matrix(
    company_type: str,
    expected_part17a: bool,
    expected_s750: bool,
) -> None:
    r_inward = execute_tool(TOOL, _inward(company_type=company_type))
    assert r_inward["company_type_eligible"] is expected_part17a
    assert r_inward["eligible"] is expected_part17a

    r_s750 = execute_tool(TOOL, _s750(company_type=company_type))
    assert r_s750["company_type_eligible"] is expected_s750
    assert r_s750["eligible"] is expected_s750


def test_part17a_solvency_and_member_resolution_sweeps() -> None:
    # Solvency months cliff: 11 / 12 / 13 + monotonicity 0..24
    solv_outcomes = []
    for months in range(0, 25):
        res = execute_tool(TOOL, _inward(solvency_horizon_months=months))
        assert res["solvency_horizon_met"] is (months >= 12)
        solv_outcomes.append(res["eligible"])
    assert solv_outcomes == sorted(solv_outcomes)
    assert solv_outcomes[11] is False
    assert solv_outcomes[12] is True
    assert solv_outcomes[13] is True

    # Member resolution cliff: 7499 / 7500 / 7501 + monotonicity
    vote_outcomes = []
    for bps in (0, 5000, 7499, 7500, 7501, 10_000):
        res = execute_tool(TOOL, _inward(member_resolution_bps=bps))
        assert res["member_resolution_met"] is (bps >= 7500)
        vote_outcomes.append(res["eligible"])
    assert vote_outcomes == [False, False, False, True, True, True]

    # When origin law prescribes another approval process, 75% default gate is bypassed
    bypass = execute_tool(TOOL, _inward(member_approval_required=False, member_resolution_bps=0))
    assert bypass["member_resolution_required_bps"] == 0
    assert bypass["member_resolution_met"] is True
    assert bypass["eligible"] is True


def test_part17a_individual_gates_and_zero_substance_floor() -> None:
    # Zero economic substance floor explicitly passes
    zero_sub = execute_tool(TOOL, _inward(hk_asset_cents=0, hk_revenue_cents=0, hk_headcount=0))
    assert zero_sub["eligible"] is True
    assert zero_sub["economic_substance_test_applies"] is False
    assert zero_sub["economic_substance_asset_floor_cents"] == 0
    assert zero_sub["economic_substance_revenue_floor_cents"] == 0
    assert zero_sub["economic_substance_headcount_floor"] == 0

    # Supplying non-zero figures does not alter eligibility
    with_sub = execute_tool(TOOL, _inward(hk_asset_cents=500_000_00, hk_revenue_cents=100_000_00, hk_headcount=5))
    assert with_sub["eligible"] is True
    assert with_sub["hk_asset_cents_supplied"] == 500_000_00
    assert with_sub["hk_headcount_supplied"] == 5

    for override, expected_blocker in (
        ({"first_financial_year_completed": False}, "first_financial_year_not_completed"),
        ({"director_solvency_certificate_signed": False}, "missing_director_solvency_certificate"),
        ({"origin_law_permits_outward": False}, "origin_law_disallows_outward_redomiciliation"),
        ({"not_in_liquidation_or_winding_up": False}, "company_in_liquidation_or_winding_up"),
        ({"good_faith_no_creditor_fraud": False}, "good_faith_or_creditor_fraud_gate_failed"),
    ):
        res = execute_tool(TOOL, _inward(**override))
        assert res["eligible"] is False
        assert expected_blocker in res["blocking_reasons"]


def test_part17a_120_day_deregistration_deadline_sweep() -> None:
    redom = date(2025, 5, 23)
    expected_deadline = (redom + timedelta(days=120)).isoformat()
    assert expected_deadline == "2025-09-20"

    # Without deregistration date yet: deadline computed, compliance None
    pending = execute_tool(TOOL, _inward(redomiciliation_date=redom.isoformat()))
    assert pending["deregistration_deadline_date"] == expected_deadline
    assert pending["within_120_day_statutory_deadline"] is None
    assert pending["overall_compliant"] is True

    # Cliff sweep: 119 / 120 / 121 days elapsed (descending compliance monotonicity)
    outcomes = []
    for elapsed in (119, 120, 121):
        dereg = (redom + timedelta(days=elapsed)).isoformat()
        res = execute_tool(
            TOOL,
            _inward(redomiciliation_date=redom.isoformat(), original_domicile_deregistered_date=dereg),
        )
        assert res["days_to_original_deregistration"] == elapsed
        assert res["within_120_day_statutory_deadline"] is (elapsed <= 120)
        assert res["overall_compliant"] is (elapsed <= 120)
        assert res["days_past_deadline"] == max(0, elapsed - 120)
        assert res["days_margin_before_deadline"] == max(0, 120 - elapsed)
        outcomes.append(res["overall_compliant"])
    assert outcomes == [True, True, False]

    # Registrar extension keeps overall_compliant true while still flagging statutory deadline breach
    extended = execute_tool(
        TOOL,
        _inward(
            redomiciliation_date=redom.isoformat(),
            original_domicile_deregistered_date=(redom + timedelta(days=121)).isoformat(),
            registrar_extension_granted=True,
        ),
    )
    assert extended["within_120_day_statutory_deadline"] is False
    assert extended["overall_compliant"] is True
    assert "deregistration_deadline_exceeded_with_extension" not in extended["blocking_reasons"]
    assert "deregistration_deadline_exceeded" not in extended["blocking_reasons"]
    assert any("registrar_extension_granted is true" in n for n in extended["notes"])


def test_s750_dormancy_nno_and_gates_sweeps() -> None:
    # Dormancy cliff: 2 / 3 / 4 months
    dorm_outcomes = []
    for months in (0, 1, 2, 3, 4, 12):
        res = execute_tool(TOOL, _s750(months_since_last_operation=months))
        _assert_receipt_metadata(res, expected_regime="cap622_s750_deregistration")
        assert res["dormancy_gate_met"] is (months >= 3)
        dorm_outcomes.append(res["eligible"])
    assert dorm_outcomes == [False, False, False, True, True, True]

    # Never commenced business bypasses dormancy months
    never = execute_tool(TOOL, _s750(never_commenced_business=True, months_since_last_operation=0))
    assert never["dormancy_gate_met"] is True
    assert never["eligible"] is True

    # Holding company check
    holding_ok = execute_tool(TOOL, _s750(is_holding_company=True, no_subsidiary_hk_immovable_property=True))
    assert holding_ok["eligible"] is True
    holding_bad = execute_tool(TOOL, _s750(is_holding_company=True, no_subsidiary_hk_immovable_property=False))
    assert holding_bad["eligible"] is False
    assert "subsidiary_owns_hk_immovable_property" in holding_bad["blocking_reasons"]

    # NNO 3-month filing window with month-end clamping (2025-11-30 + 3 months = 2026-02-28)
    on_time = execute_tool(TOOL, _s750(nno_issue_date="2025-11-30", application_date="2026-02-28"))
    assert on_time["nno_expiry_date"] == "2026-02-28"
    assert on_time["nno_filing_within_3_months"] is True
    assert on_time["eligible"] is True

    late = execute_tool(TOOL, _s750(nno_issue_date="2025-11-30", application_date="2026-03-01"))
    assert late["nno_expiry_date"] == "2026-02-28"
    assert late["nno_filing_within_3_months"] is False
    assert late["eligible"] is False
    assert "nno_filing_window_expired" in late["blocking_reasons"]

    for override, expected_blocker in (
        ({"unanimous_member_consent": False}, "missing_unanimous_member_consent"),
        ({"no_outstanding_liabilities": False}, "outstanding_liabilities_present"),
        ({"not_party_to_legal_proceedings": False}, "party_to_legal_proceedings"),
        ({"no_hk_immovable_property": False}, "owns_hk_immovable_property"),
        ({"ird_notice_of_no_objection": False}, "missing_ird_notice_of_no_objection"),
        ({"is_s749_excluded_entity": True}, "s749_excluded_entity"),
    ):
        res = execute_tool(TOOL, _s750(**override))
        assert res["eligible"] is False
        assert expected_blocker in res["blocking_reasons"]


@pytest.mark.parametrize(
    "bad_payload",
    [
        {},
        {"mode": "unknown_mode"},
        {"mode": "inward_redomiciliation"},
        _inward(unanimous_member_consent=True),
        _s750(solvency_horizon_months=12),
        _inward(solvency_horizon_months=None),
        _inward(solvency_horizon_months=-1),
        _inward(solvency_horizon_months=12.5),
        _inward(solvency_horizon_months=True),
        _inward(member_resolution_bps=10_001),
        _inward(application_date="2026-02-29"),
        _inward(redomiciliation_date="2025-05-22"),
        _inward(application_date="2025-06-10", redomiciliation_date="2025-06-09"),
        _inward(original_domicile_deregistered_date="2025-09-01"),
        _inward(redomiciliation_date="2025-06-01", original_domicile_deregistered_date="2025-05-31"),
        _s750(months_since_last_operation=-1),
        _s750(is_holding_company=True),
        _s750(ird_notice_of_no_objection=False, nno_issue_date="2026-01-01"),
        _s750(nno_issue_date="2026-02-01", application_date="2026-01-31"),
    ],
)
def test_http_422_bad_inputs(bad_payload: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        execute_tool(TOOL, bad_payload)
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        with TestClient(app) as client:
            resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
            assert resp.status_code == 422, f"{bad_payload!r} -> {resp.status_code} {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
