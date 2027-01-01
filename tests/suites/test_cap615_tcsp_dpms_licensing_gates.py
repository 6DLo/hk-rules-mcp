"""Unit, boundary-sweep, HTTP 422, and pin-integrity tests for Cap. 615 Part 5A (TCSP) & Part 5C (DPMS) (#419)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool  # noqa: E402
from hk_rules_mcp.rules.cap615_tcsp_dpms_licensing_gates import (  # noqa: E402
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_DAYS,
    MAX_MONTHS,
)

TOOL = "hk_cap615_tcsp_dpms_eval"


def _base_tcsp(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "assessment_date": "2024-06-15",
        "regime": "tcsp",
        "registration_status": "tcsp_licensed",
        "payment_channel": "not_applicable",
        "transaction_amount_cents": 0,
        "existing_dealer_pre_commencement": False,
        "licence_duration_months": 36,
        "renewal_application_lodged": True,
        "renewal_days_before_expiry": 60,
        "change_occurred": False,
        "disciplinary_breach": False,
        "remedial_non_compliance_days": 0,
    }
    payload.update(overrides)
    return payload


def _base_dpms(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "assessment_date": "2024-06-15",
        "regime": "dpms",
        "registration_status": "dpms_cat_b",
        "payment_channel": "cash",
        "transaction_amount_cents": 12_000_000,
        "existing_dealer_pre_commencement": False,
        "licence_duration_months": 36,
        "renewal_application_lodged": True,
        "renewal_days_before_expiry": 60,
        "change_occurred": False,
        "disciplinary_breach": False,
        "remedial_non_compliance_days": 0,
    }
    payload.update(overrides)
    return payload


def test_cap615_tcsp_dpms_vectors_and_pin_integrity() -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap615_tcsp_dpms_licensing_gates.json").read_text(encoding="utf-8")
    )
    vectors = vec_doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, (vec["id"], key, res[key], expected)
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        assert set(res["lean_theorem_kinds"].values()) == {"general_property"}

    pin = json.loads(
        (REPO_ROOT / "facts" / "pins" / "cap615_tcsp_dpms_licensing_gates.json").read_text(encoding="utf-8")
    )
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap615"

    fact = json.loads((REPO_ROOT / "facts" / "cap615_tcsp_dpms_licensing_gates.json").read_text(encoding="utf-8"))
    assert "covered_until" not in fact
    assert "coverage_kind" not in fact
    # Confirm every parameter key in facts JSON is referenced by the rule module (zero dead keys).
    meta_keys = {"dataset_id", "ordinance", "source_provider", "upstream_url", "secondary_urls", "retrieved_date"}
    rule_src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "cap615_tcsp_dpms_licensing_gates.py").read_text(
        encoding="utf-8"
    )
    for key in fact:
        if key not in meta_keys:
            assert f'facts["{key}"]' in rule_src, f"Dead fact key: {key}"


@pytest.mark.parametrize(
    ("date", "status", "expected_in_force", "expected_offence", "expected_fine"),
    [
        ("2018-02-28", "none", False, False, 0),
        ("2018-03-01", "none", True, True, 10_000_000),
        ("2018-03-02", "none", True, True, 10_000_000),
        ("2018-03-01", "dpms_cat_b", True, True, 10_000_000),
        ("2018-03-01", "tcsp_licensed", True, False, 0),
    ],
)
def test_cap615_tcsp_commencement_boundary_sweep(
    date: str, status: str, expected_in_force: bool, expected_offence: bool, expected_fine: int
) -> None:
    res = execute_tool(TOOL, _base_tcsp(assessment_date=date, registration_status=status))
    assert res["regime_in_force"] is expected_in_force
    assert res["unlicensed_offence"] is expected_offence
    assert res["unlicensed_max_fine_cents"] == expected_fine


def test_cap615_tcsp_validity_renewal_change_and_disciplinary_sweeps() -> None:
    for months, ok in [(35, True), (36, True), (37, False)]:
        res = execute_tool(TOOL, _base_tcsp(licence_duration_months=months))
        assert res["licence_duration_compliant"] is ok
    for days, ok in [(59, False), (60, True), (61, True)]:
        res = execute_tool(TOOL, _base_tcsp(renewal_application_lodged=True, renewal_days_before_expiry=days))
        assert res["renewal_window_compliant"] is ok
    # Leap year clamp: 2024-01-31 + 1 month = 2024-02-29
    on_time = execute_tool(
        TOOL, _base_tcsp(change_occurred=True, change_date="2024-01-31", notification_date="2024-02-29")
    )
    assert on_time["change_deadline_date"] == "2024-02-29"
    assert on_time["change_notification_compliant"] is True
    late = execute_tool(
        TOOL, _base_tcsp(change_occurred=True, change_date="2024-01-31", notification_date="2024-03-01")
    )
    assert late["change_notification_compliant"] is False
    # Non-leap year clamp: 2025-01-31 + 1 month = 2025-02-28
    non_leap_late = execute_tool(
        TOOL,
        _base_tcsp(
            assessment_date="2025-03-01",
            change_occurred=True,
            change_date="2025-01-31",
            notification_date="2025-03-01",
        ),
    )
    assert non_leap_late["change_deadline_date"] == "2025-02-28"
    assert non_leap_late["change_notification_compliant"] is False
    # Inapplicable change_notification clears change_deadline_date to None (JSON null).
    pre_comm = execute_tool(
        TOOL,
        _base_tcsp(
            assessment_date="2018-02-28",
            registration_status="tcsp_licensed",
            change_occurred=True,
            change_date="2018-01-31",
            notification_date="2018-02-28",
        ),
    )
    assert pre_comm["change_notification_applicable"] is False
    assert pre_comm["change_deadline_date"] is None
    unlic = execute_tool(
        TOOL,
        _base_tcsp(
            assessment_date="2024-06-15",
            registration_status="none",
            change_occurred=True,
            change_date="2024-05-01",
            notification_date="2024-06-01",
        ),
    )
    assert unlic["change_notification_applicable"] is False
    assert unlic["change_deadline_date"] is None
    deemed = execute_tool(
        TOOL,
        _base_dpms(
            assessment_date="2023-12-31",
            registration_status="dpms_deemed_transitional",
            existing_dealer_pre_commencement=True,
            change_occurred=True,
            change_date="2023-11-30",
            notification_date="2023-12-31",
            disciplinary_breach=True,
            remedial_non_compliance_days=5,
        ),
    )
    assert deemed["deemed_transitional_exempt"] is True
    assert deemed["change_notification_applicable"] is True
    assert deemed["change_deadline_date"] == "2023-12-29"
    assert deemed["change_notification_compliant"] is False
    assert deemed["disciplinary_power_applies"] is True
    assert deemed["disciplinary_pecuniary_available"] is True
    assert deemed["disciplinary_max_fine_cents"] == 50_000_000
    assert deemed["disciplinary_daily_total_cap_cents"] == 5_000_000
    assert deemed["governing_section"] == "Cap. 615 s. 53ZVF"
    # Post-2023-12-31 pending DPMS application remains deemed Cat B under s. 53ZW.
    dpms_pend = execute_tool(
        TOOL,
        _base_dpms(
            assessment_date="2024-01-01",
            registration_status="dpms_deemed_transitional",
            existing_dealer_pre_commencement=True,
            applied_during_transitional_pending=True,
            payment_channel="cash",
            transaction_amount_cents=12_000_000,
        ),
    )
    assert dpms_pend["in_transitional_window"] is False
    assert dpms_pend["deemed_transitional_exempt"] is True
    assert dpms_pend["unlicensed_offence"] is False
    # Cap. 615 s. 53ZQ TCSP 120-day transitional window (2018-03-01..2018-06-28) & pending continuity.
    tcsp_deemed = execute_tool(
        TOOL,
        _base_tcsp(
            assessment_date="2018-06-28",
            registration_status="none",
            existing_dealer_pre_commencement=True,
        ),
    )
    assert tcsp_deemed["in_transitional_window"] is True
    assert tcsp_deemed["deemed_transitional_exempt"] is True
    assert tcsp_deemed["unlicensed_offence"] is False
    tcsp_expired = execute_tool(
        TOOL,
        _base_tcsp(
            assessment_date="2018-06-29",
            registration_status="none",
            existing_dealer_pre_commencement=True,
        ),
    )
    assert tcsp_expired["in_transitional_window"] is False
    assert tcsp_expired["deemed_transitional_exempt"] is False
    assert tcsp_expired["unlicensed_offence"] is True
    tcsp_pend = execute_tool(
        TOOL,
        _base_tcsp(
            assessment_date="2018-06-29",
            registration_status="none",
            existing_dealer_pre_commencement=True,
            applied_during_transitional_pending=True,
        ),
    )
    assert tcsp_pend["deemed_transitional_exempt"] is True
    assert tcsp_pend["unlicensed_offence"] is False
    # "beginning on" 1-month deadline: 2025-06-01 -> 2025-06-30, 2025-06-15 -> 2025-07-14.
    beg_on = execute_tool(
        TOOL,
        _base_tcsp(
            assessment_date="2025-07-01",
            change_occurred=True,
            change_date="2025-06-01",
            notification_date="2025-06-30",
        ),
    )
    assert beg_on["change_deadline_date"] == "2025-06-30"
    assert beg_on["change_notification_compliant"] is True
    beg_late = execute_tool(
        TOOL,
        _base_tcsp(
            assessment_date="2025-07-01",
            change_occurred=True,
            change_date="2025-06-01",
            notification_date="2025-07-01",
        ),
    )
    assert beg_late["change_notification_compliant"] is False
    no_chg = execute_tool(TOOL, _base_tcsp(change_occurred=False))
    assert no_chg["change_notification_applicable"] is False
    assert no_chg["change_deadline_date"] is None
    # s. 53Z disciplinary cap + daily remedial order penalty
    disc = execute_tool(TOOL, _base_tcsp(disciplinary_breach=True, remedial_non_compliance_days=7))
    assert disc["disciplinary_power_applies"] is True
    assert disc["disciplinary_pecuniary_available"] is True
    assert disc["disciplinary_max_fine_cents"] == 50_000_000
    assert disc["disciplinary_daily_remedial_cap_cents"] == 1_000_000
    assert disc["disciplinary_daily_total_cap_cents"] == 7_000_000
    assert disc["governing_section"] == "Cap. 615 s. 53Z"


@pytest.mark.parametrize(
    ("date", "pre_existing", "status", "expected_stage", "expected_exempt", "expected_offence"),
    [
        ("2023-03-31", True, "none", "pre_commencement", False, False),
        ("2023-04-01", True, "dpms_deemed_transitional", "transitional_window", True, False),
        ("2023-12-31", True, "dpms_deemed_transitional", "transitional_window", True, False),
        ("2023-06-01", False, "dpms_deemed_transitional", "transitional_window", False, True),
        ("2023-06-01", True, "none", "transitional_window", False, True),
        ("2024-01-01", True, "dpms_deemed_transitional", "full_enforcement", False, True),
    ],
)
def test_cap615_dpms_transitional_boundary_sweep(
    date: str,
    pre_existing: bool,
    status: str,
    expected_stage: str,
    expected_exempt: bool,
    expected_offence: bool,
) -> None:
    res = execute_tool(
        TOOL,
        _base_dpms(
            assessment_date=date,
            existing_dealer_pre_commencement=pre_existing,
            registration_status=status,
            payment_channel="cash",
            transaction_amount_cents=12_000_000,
        ),
    )
    assert res["effective_stage"] == expected_stage
    assert res["deemed_transitional_exempt"] is expected_exempt
    assert res["unlicensed_offence"] is expected_offence


def test_cap615_dpms_hk120k_cash_cliff_sweep() -> None:
    for amt, channel, status, req, ok, offence in [
        (11_999_999, "cash", "none", "none", True, False),
        (11_999_999, "non_cash", "none", "none", True, False),
        (12_000_000, "non_cash", "none", "dpms_cat_a_or_b", False, True),
        (12_000_000, "non_cash", "dpms_cat_a", "dpms_cat_a_or_b", True, False),
        (12_000_000, "non_cash", "dpms_cat_b", "dpms_cat_a_or_b", True, False),
        (12_000_000, "cash", "dpms_cat_a", "dpms_cat_b", False, True),
        (12_000_000, "cash", "dpms_cat_b", "dpms_cat_b", True, False),
        (12_000_001, "cash", "dpms_cat_a", "dpms_cat_b", False, True),
        (12_000_001, "cash", "dpms_cat_b", "dpms_cat_b", True, False),
    ]:
        res = execute_tool(
            TOOL, _base_dpms(transaction_amount_cents=amt, payment_channel=channel, registration_status=status)
        )
        assert res["authorization_required"] == req
        assert res["authorization_compliant"] is ok
        assert res["unlicensed_offence"] is offence


def test_cap615_dpms_cat_a_vs_cat_b_renewal_and_disciplinary_sweep() -> None:
    cat_a = execute_tool(
        TOOL,
        _base_dpms(
            registration_status="dpms_cat_a",
            payment_channel="non_cash",
            licence_duration_months=60,
            renewal_application_lodged=True,
            renewal_days_before_expiry=1,
            disciplinary_breach=True,
            remedial_non_compliance_days=4,
        ),
    )
    assert cat_a["expiring_licence_held"] is False
    assert cat_a["licence_duration_compliant"] is True
    assert cat_a["renewal_window_compliant"] is True
    assert cat_a["disciplinary_pecuniary_available"] is False
    assert cat_a["disciplinary_max_fine_cents"] == 0
    assert cat_a["disciplinary_daily_total_cap_cents"] == 0
    assert cat_a["governing_section"] == "Cap. 615 s. 53ZVE"

    cat_b_bad = execute_tool(
        TOOL,
        _base_dpms(
            registration_status="dpms_cat_b",
            licence_duration_months=37,
            renewal_application_lodged=True,
            renewal_days_before_expiry=59,
            disciplinary_breach=True,
            remedial_non_compliance_days=4,
        ),
    )
    assert cat_b_bad["expiring_licence_held"] is True
    assert cat_b_bad["licence_duration_compliant"] is False
    assert cat_b_bad["renewal_window_compliant"] is False
    assert cat_b_bad["disciplinary_pecuniary_available"] is True
    assert cat_b_bad["disciplinary_max_fine_cents"] == 50_000_000
    assert cat_b_bad["disciplinary_daily_total_cap_cents"] == 4_000_000
    assert cat_b_bad["governing_section"] == "Cap. 615 s. 53ZVF"


def test_cap615_tcsp_dpms_http_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        bad_cases: list[tuple[dict[str, Any], str | tuple[str, ...]]] = [
            ({}, "assessment_date"),
            (_base_tcsp(assessment_date=" 2024-06-15"), "assessment_date"),
            (_base_tcsp(assessment_date="2024-06-15 "), "assessment_date"),
            (_base_tcsp(assessment_date="2024-6-15"), "Invalid ISO date"),
            (
                _base_tcsp(assessment_date="2024-02-30"),
                ("day is out of range", "day 30 must be in range 1..29 for month 2 in year 2024"),
            ),
            (_base_tcsp(assessment_date="1899-12-31"), "1900..2100"),
            (_base_tcsp(assessment_date="2101-01-01"), "1900..2100"),
            (_base_tcsp(regime="invalid"), "regime"),
            (_base_tcsp(registration_status="invalid"), "registration_status"),
            (_base_tcsp(payment_channel="cash"), "not_applicable"),
            (_base_dpms(payment_channel="not_applicable"), "payment_channel"),
            (_base_dpms(transaction_amount_cents=-1), "transaction_amount_cents"),
            (_base_dpms(transaction_amount_cents=MAX_AMOUNT_CENTS + 1), "transaction_amount_cents"),
            (_base_dpms(transaction_amount_cents=True), "transaction_amount_cents"),
            (_base_dpms(transaction_amount_cents=12.5), "transaction_amount_cents"),
            (_base_tcsp(licence_duration_months=MAX_MONTHS + 1), "licence_duration_months"),
            (_base_tcsp(renewal_days_before_expiry=MAX_DAYS + 1), "renewal_days_before_expiry"),
            (_base_tcsp(remedial_non_compliance_days=MAX_DAYS + 1), "remedial_non_compliance_days"),
            (_base_tcsp(disciplinary_breach=False, remedial_non_compliance_days=1), "disciplinary_breach"),
            (_base_tcsp(existing_dealer_pre_commencement=False, applied_during_transitional_pending=True), "applied_during_transitional_pending"),
            (_base_tcsp(applied_during_transitional_pending=None), "null"),
            (_base_tcsp(change_occurred=True), "change_date"),
            (_base_tcsp(change_occurred=True, change_date="2024-05-01"), "notification_date"),
            (
                _base_tcsp(change_occurred=True, change_date="2024-05-01", notification_date="2024-04-30"),
                "precede",
            ),
            (
                _base_tcsp(
                    assessment_date="2024-06-15",
                    change_occurred=True,
                    change_date="2024-06-16",
                    notification_date="2024-06-16",
                ),
                "change_date cannot be after assessment_date",
            ),
            (
                _base_tcsp(
                    assessment_date="2024-06-15",
                    change_occurred=True,
                    change_date="2024-06-15",
                    notification_date="2024-06-16",
                ),
                "notification_date cannot be after assessment_date",
            ),
            (
                _base_tcsp(change_occurred=True, change_date=" 2024-05-01", notification_date="2024-05-02"),
                "change_date",
            ),
            (_base_tcsp(change_occurred=False, change_date="2024-05-01"), "omitted"),
            (_base_tcsp(extra_field=1), "Unknown"),
            (_base_tcsp(change_date=None), "null"),
            (
                {k: v for k, v in _base_tcsp().items() if k != "renewal_application_lodged"},
                "renewal_application_lodged",
            ),
            (
                {k: v for k, v in _base_dpms().items() if k != "existing_dealer_pre_commencement"},
                "existing_dealer_pre_commencement",
            ),
        ]
        for payload, expected_substr in bad_cases:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, (payload, resp.status_code, resp.text)
            detail = str(resp.json().get("detail", ""))
            if isinstance(expected_substr, tuple):
                assert any(s in detail for s in expected_substr), (payload, expected_substr, detail)
            else:
                assert expected_substr in detail, (payload, expected_substr, detail)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
