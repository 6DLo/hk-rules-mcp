"""Tests for Cap. 656 / Cap. 615 2026 Relevant Stablecoins & SFC Dec 2026 VA circular gates (#475)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES, RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap656_cap615_va_2026_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap656_cap615_va_2026_updates.json"
DATE_RANGE_TOKENS = ("day is out of range", "range 1..")


def _post_422(client: TestClient, payload: dict[str, Any]) -> str:
    resp = client.post(f"/v1/eval/{TOOL}", json=payload)
    assert resp.status_code == 422, (payload, resp.status_code, resp.text)
    return resp.text


def test_tool_registered_in_fresh_subprocess() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import hk_rules_mcp.rules.cap656_cap615_va_2026_updates; "
                "from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES; "
                f"assert {TOOL!r} in KNOWN_TOOL_NAMES"
            ),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert TOOL in KNOWN_TOOL_NAMES


def test_all_vectors_match() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        assert vec["tool"] == TOOL
        assert vec["source_type"] == "clean_room_synthetic"
        actual = execute_tool(TOOL, vec["input"])
        for k, v in vec["expect"].items():
            assert actual[k] == v, (vec["id"], k, actual[k], v)
        assert actual["schedule_coverage_complete"] is True
        assert actual["schedule_covered_until"] == "2027-12-31"
        assert actual["va_bill_2026_status"] == "bill_first_reading_uncommenced"
        assert actual["va_bill_2026_parameters_hardcoded"] is False


@pytest.mark.parametrize(
    ("assessment_date", "expected_stage", "expected_exempt"),
    [
        ("2026-04-09", "pre_first_hkma_licence", False),
        ("2026-04-10", "post_first_licence_pre_joint_circular", False),
        ("2026-05-26", "post_first_licence_pre_joint_circular", False),
        ("2026-05-27", "relevant_stablecoin_exemption_in_force", True),
    ],
)
def test_relevant_stablecoin_date_cliffs(
    assessment_date: str, expected_stage: str, expected_exempt: bool
) -> None:
    res = execute_tool(
        TOOL,
        {
            "gate_mode": "relevant_stablecoin_exemption",
            "assessment_date": assessment_date,
            "is_cap656_specified_stablecoin": True,
            "is_hkma_licensed_issuer": True,
            "investor_class": "retail",
            "track_record_months": 0,
            "acceptable_index_count": 0,
            "independent_index_provider_count": 0,
        },
    )
    assert res["regime_stage"] == expected_stage
    assert res["exemption_active"] is expected_exempt
    assert res["all_withdrawal_controls_met"] is None
    assert res["incident_kind"] is None
    assert res["firm_status"] is None


@pytest.mark.parametrize(
    ("months", "indices", "providers", "expected_met"),
    [
        (11, 2, 2, False),
        (12, 2, 2, True),
        (12, 1, 2, False),
        (12, 2, 1, False),
        (13, 3, 2, True),
    ],
)
def test_non_relevant_standard_retail_threshold_sweeps(
    months: int, indices: int, providers: int, expected_met: bool
) -> None:
    res = execute_tool(
        TOOL,
        {
            "gate_mode": "relevant_stablecoin_exemption",
            "assessment_date": "2026-06-01",
            "is_cap656_specified_stablecoin": True,
            "is_hkma_licensed_issuer": False,
            "investor_class": "retail",
            "track_record_months": months,
            "acceptable_index_count": indices,
            "independent_index_provider_count": providers,
        },
    )
    assert res["retail_liquidity_index_met"] is expected_met
    assert res["retail_access_permitted"] is expected_met


@pytest.mark.parametrize(
    ("assessment_date", "in_force", "wind_down"),
    [
        ("2026-12-20", False, False),
        ("2026-12-21", True, True),
        ("2026-12-22", True, True),
    ],
)
def test_withdrawal_circular_date_cliff(assessment_date: str, in_force: bool, wind_down: bool) -> None:
    res = execute_tool(
        TOOL,
        {
            "gate_mode": "va_withdrawal_controls",
            "assessment_date": assessment_date,
            "end_to_end_process_safeguarded": True,
            "least_privilege_credentials_enforced": True,
            "wallet_whitelist_controls_enforced": False,
            "automated_transfer_limits_enforced": True,
            "independent_tx_verification_enforced": True,
            "realtime_monitoring_and_freeze": True,
        },
    )
    assert res["in_force"] is in_force
    assert res["failed_control_count"] == 1
    assert res["orderly_wind_down_required"] is wind_down
    assert res["withdrawal_service_permitted"] is (not wind_down)


@pytest.mark.parametrize(
    ("init_h", "written_h", "final_d", "exp_init", "exp_written", "exp_final"),
    [
        (11, 23, 29, True, True, True),
        (12, 24, 30, True, True, True),
        (13, 24, 30, False, True, True),
        (12, 25, 30, True, False, True),
        (12, 24, 31, True, True, False),
    ],
)
def test_cyber_reporting_sla_cliffs(
    init_h: int,
    written_h: int,
    final_d: int,
    exp_init: bool,
    exp_written: bool,
    exp_final: bool,
) -> None:
    res = execute_tool(
        TOOL,
        {
            "gate_mode": "cyber_incident_reporting",
            "assessment_date": "2027-01-21",
            "incident_kind": "cybersecurity_incident",
            "incident_identified_date": "2026-12-21",
            "initial_notice_submitted": True,
            "initial_notice_hours": init_h,
            "wings_written_report_submitted": True,
            "wings_written_report_hours": written_h,
            "final_report_submitted": True,
            "final_report_days": final_d,
            "bcp_activated": True,
            "no_service_disruption": True,
        },
    )
    assert res["reporting_exempt"] is False
    assert res["initial_notice_timely"] is exp_init
    assert res["written_report_timely"] is exp_written
    assert res["final_report_timely"] is exp_final
    assert res["reporting_compliant"] is (exp_init and exp_written and exp_final)


@pytest.mark.parametrize(
    ("months_since", "ro_count", "expected_req", "expected_ok"),
    [
        (0, 0, 1, False),
        (0, 1, 1, True),
        (6, 1, 1, True),
        (7, 1, 2, False),
        (7, 2, 2, True),
    ],
)
def test_va_exam_new_applicant_scaleup_cliffs(
    months_since: int, ro_count: int, expected_req: int, expected_ok: bool
) -> None:
    res = execute_tool(
        TOOL,
        {
            "gate_mode": "va_exam_routing",
            "assessment_date": "2027-02-01",
            "firm_status": "new_or_pending_applicant",
            "va_activity_role": "responsible_officer",
            "exam_passed_ro_count": ro_count,
            "individual_exam_passed": True,
            "exam_pathway": "hksi_cvap_core",
            "months_since_approval": months_since,
        },
    )
    assert res["required_ro_count"] == expected_req
    assert res["firm_ro_compliant_now"] is expected_ok
    assert res["overall_compliant"] is expected_ok


def test_http_422_rejections_and_date_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        # Unknown key
        _post_422(
            client,
            {
                "gate_mode": "va_exam_routing",
                "assessment_date": "2026-12-23",
                "unexpected_param": 1,
            },
        )
        # Inactive mode key
        _post_422(
            client,
            {
                "gate_mode": "va_exam_routing",
                "assessment_date": "2026-12-23",
                "firm_status": "existing_approved",
                "va_activity_role": "responsible_officer",
                "exam_passed_ro_count": 2,
                "individual_exam_passed": True,
                "exam_pathway": "hksi_cvap_core",
                "track_record_months": 12,
            },
        )
        # Trailing newline in ISO date
        _post_422(
            client,
            {
                "gate_mode": "va_exam_routing",
                "assessment_date": "2026-12-23\n",
                "firm_status": "existing_approved",
                "va_activity_role": "responsible_officer",
                "exam_passed_ro_count": 2,
                "individual_exam_passed": True,
                "exam_pathway": "hksi_cvap_core",
            },
        )
        # Invalid calendar date (accept Py 3.12 and Py 3.14 wording)
        body = _post_422(
            client,
            {
                "gate_mode": "va_exam_routing",
                "assessment_date": "2026-02-29",
                "firm_status": "existing_approved",
                "va_activity_role": "responsible_officer",
                "exam_passed_ro_count": 2,
                "individual_exam_passed": True,
                "exam_pathway": "hksi_cvap_core",
            },
        )
        assert any(tok in body for tok in DATE_RANGE_TOKENS), body
        # Chronological violation: incident identified after assessment_date
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2026-12-21",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-22",
                "initial_notice_submitted": True,
                "initial_notice_hours": 1,
                "wings_written_report_submitted": False,
                "final_report_submitted": False,
            },
        )
        # Unsubmitted report with non-zero hours
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2026-12-22",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-21",
                "initial_notice_submitted": False,
                "initial_notice_hours": 5,
                "wings_written_report_submitted": False,
                "final_report_submitted": False,
            },
        )
        # Cross-field: written_hours < initial_hours
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2026-12-22",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-21",
                "initial_notice_submitted": True,
                "initial_notice_hours": 10,
                "wings_written_report_submitted": True,
                "wings_written_report_hours": 8,
                "final_report_submitted": False,
            },
        )
        # Omitted SLA timing when *_submitted=True (no optimistic default to 0)
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2027-01-21",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-21",
                "initial_notice_submitted": True,
                "wings_written_report_submitted": True,
                "wings_written_report_hours": 12,
                "final_report_submitted": True,
                "final_report_days": 5,
            },
        )
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2027-01-21",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-21",
                "initial_notice_submitted": True,
                "initial_notice_hours": 4,
                "wings_written_report_submitted": True,
                "final_report_submitted": True,
                "final_report_days": 5,
            },
        )
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2027-01-21",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-21",
                "initial_notice_submitted": True,
                "initial_notice_hours": 4,
                "wings_written_report_submitted": True,
                "wings_written_report_hours": 12,
                "final_report_submitted": True,
            },
        )
        # Chronological: final_report_days * 24 < wings_written_report_hours
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2027-01-21",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-21",
                "initial_notice_submitted": True,
                "initial_notice_hours": 10,
                "wings_written_report_submitted": True,
                "wings_written_report_hours": 48,
                "final_report_submitted": True,
                "final_report_days": 1,
            },
        )
        # Chronological: initial/written hours and final days exceed calendar span
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2026-12-21",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-21",
                "initial_notice_submitted": True,
                "initial_notice_hours": 25,
                "wings_written_report_submitted": False,
                "final_report_submitted": False,
            },
        )
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2026-12-21",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-21",
                "initial_notice_submitted": True,
                "initial_notice_hours": 2,
                "wings_written_report_submitted": True,
                "wings_written_report_hours": 25,
                "final_report_submitted": False,
            },
        )
        _post_422(
            client,
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2026-12-22",
                "incident_kind": "cybersecurity_incident",
                "incident_identified_date": "2026-12-21",
                "initial_notice_submitted": True,
                "initial_notice_hours": 2,
                "wings_written_report_submitted": True,
                "wings_written_report_hours": 12,
                "final_report_submitted": True,
                "final_report_days": 3,
            },
        )
        # Cross-field: exam passed but pathway none
        _post_422(
            client,
            {
                "gate_mode": "va_exam_routing",
                "assessment_date": "2026-12-23",
                "firm_status": "existing_approved",
                "va_activity_role": "responsible_officer",
                "exam_passed_ro_count": 2,
                "individual_exam_passed": True,
                "exam_pathway": "none",
            },
        )
        # Missing required compliance bool in withdrawal mode (no optimistic default)
        _post_422(
            client,
            {
                "gate_mode": "va_withdrawal_controls",
                "assessment_date": "2026-12-21",
                "end_to_end_process_safeguarded": True,
            },
        )
        # Cross-field: third_party_controls_verified=true when uses_third_party_infra=false
        _post_422(
            client,
            {
                "gate_mode": "va_withdrawal_controls",
                "assessment_date": "2026-12-21",
                "end_to_end_process_safeguarded": True,
                "least_privilege_credentials_enforced": True,
                "wallet_whitelist_controls_enforced": True,
                "automated_transfer_limits_enforced": True,
                "independent_tx_verification_enforced": True,
                "realtime_monitoring_and_freeze": True,
                "uses_third_party_infra": False,
                "third_party_controls_verified": True,
            },
        )
        # Cross-field: existing_approved with non-zero months_since_approval
        _post_422(
            client,
            {
                "gate_mode": "va_exam_routing",
                "assessment_date": "2026-12-23",
                "firm_status": "existing_approved",
                "va_activity_role": "responsible_officer",
                "exam_passed_ro_count": 2,
                "individual_exam_passed": True,
                "exam_pathway": "hksi_cvap_core",
                "months_since_approval": 3,
            },
        )
        # Overflow above maximum
        _post_422(
            client,
            {
                "gate_mode": "va_exam_routing",
                "assessment_date": "2026-12-23",
                "firm_status": "new_or_pending_applicant",
                "va_activity_role": "responsible_officer",
                "exam_passed_ro_count": 1001,
                "individual_exam_passed": True,
                "exam_pathway": "hksi_cvap_core",
                "months_since_approval": 1,
            },
        )
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
