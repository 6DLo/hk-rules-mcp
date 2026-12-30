"""Tests for Cap. 653 PCICSO gates (`hk_cap653_pcicso_eval`, #473)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap653_pcicso_gates import (
    FACT_FILE,
    LEAN_THEOREMS,
    OFFENCE_CATEGORIES,
    SECTORS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap653_pcicso_gates.json"
FACTS_PATH = REPO_ROOT / FACT_FILE


def test_cap653_worked_vectors() -> None:
    suite = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = suite["vectors"]
    assert len(vectors) >= 12
    for vec in vectors:
        assert vec["tool"] == TOOL
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        assert set(res["lean_theorem_kinds"].keys()) == set(LEAN_THEOREMS)
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']}: {key!r} got {res[key]!r}, expected {expected!r}"


def test_cap653_fresh_subprocess_import_order() -> None:
    code = (
        "from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES; "
        "from hk_rules_mcp.rules.cap653_pcicso_gates import TOOL; "
        "assert TOOL in KNOWN_TOOL_NAMES, f'{TOOL} missing from KNOWN_TOOL_NAMES'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_cap653_zero_dead_fact_keys_and_all_sectors() -> None:
    facts = json.loads(FACTS_PATH.read_text(encoding="utf-8"))
    assert len(facts["schedule1_sectors"]) == 8
    assert set(facts["schedule1_sectors"]) == set(SECTORS) - {"non_schedule1_other"}
    for sector in SECTORS:
        res = execute_tool(
            TOOL,
            {
                "mode": "designation_and_governance",
                "assessment_date": "2026-06-01",
                "sector": sector,
                "is_designated_operator": False,
            },
        )
        assert res["in_schedule1_sector"] == (sector != "non_schedule1_other")


def test_cap653_boundary_sweeps() -> None:
    # 1. Effective date cutoff: 2025-12-31 / 2026-01-01 / 2026-01-02
    for d_str, desig_str, exp_in_force in (
        ("2025-12-31", "2025-12-31", False),
        ("2026-01-01", "2026-01-01", True),
        ("2026-01-02", "2026-01-01", True),
    ):
        res = execute_tool(
            TOOL,
            {
                "mode": "designation_and_governance",
                "assessment_date": d_str,
                "sector": "energy",
                "is_designated_operator": True,
                "designation_date": desig_str,
                "has_hk_office": True,
                "has_security_management_unit": True,
                "unit_supervised_by_employee": True,
            },
        )
        assert res["statute_in_force"] is exp_in_force
        assert res["in_scope"] is exp_in_force

    # 2. Risk assessment 12m boundary: 2026-12-31 / 2027-01-01 / 2027-01-02
    for d_str, exp_ov in (("2026-12-31", False), ("2027-01-01", False), ("2027-01-02", True)):
        res = execute_tool(
            TOOL,
            {
                "mode": "periodic_assurance",
                "assessment_date": d_str,
                "sector": "energy",
                "is_designated_operator": True,
                "designation_date": "2026-01-01",
            },
        )
        assert res["risk_assessment_overdue"] is exp_ov

    # 3. Security audit 24m boundary: 2027-12-31 / 2028-01-01 / 2028-01-02
    for d_str, exp_ov in (("2027-12-31", False), ("2028-01-01", False), ("2028-01-02", True)):
        res = execute_tool(
            TOOL,
            {
                "mode": "periodic_assurance",
                "assessment_date": d_str,
                "sector": "energy",
                "is_designated_operator": True,
                "designation_date": "2026-01-01",
                "last_risk_assessment_date": "2027-01-01",
                "last_risk_assessment_report_date": "2027-04-01",
            },
        )
        assert res["security_audit_overdue"] is exp_ov

    # 4. Incident reporting 11/12/13h (core disrupted)
    for hrs, exp_ov in ((11, False), (12, False), (13, True)):
        res = execute_tool(
            TOOL,
            {
                "mode": "incident_reporting",
                "assessment_date": "2026-05-01",
                "sector": "energy",
                "is_designated_operator": True,
                "core_function_disrupted": True,
                "hours_since_awareness": hrs,
                "initial_notice_submitted": False,
                "initial_notice_in_specified_form": False,
                "written_report_submitted": False,
            },
        )
        assert res["initial_notify_overdue"] is exp_ov

    # 5. Incident reporting 47/48/49h (other incident)
    for hrs, exp_ov in ((47, False), (48, False), (49, True)):
        res = execute_tool(
            TOOL,
            {
                "mode": "incident_reporting",
                "assessment_date": "2026-05-01",
                "sector": "energy",
                "is_designated_operator": True,
                "core_function_disrupted": False,
                "hours_since_awareness": hrs,
                "initial_notice_submitted": False,
                "initial_notice_in_specified_form": False,
                "written_report_submitted": False,
            },
        )
        assert res["initial_notify_overdue"] is exp_ov

    # 6. Follow-up written notice 47/48/49h
    for hrs, exp_ov in ((47, False), (48, False), (49, True)):
        res = execute_tool(
            TOOL,
            {
                "mode": "incident_reporting",
                "assessment_date": "2026-05-05",
                "sector": "energy",
                "is_designated_operator": True,
                "core_function_disrupted": False,
                "hours_since_awareness": 60,
                "initial_notice_submitted": True,
                "initial_notice_in_specified_form": False,
                "hours_since_preliminary_notice": hrs,
                "written_followup_submitted": False,
                "written_report_submitted": False,
            },
        )
        assert res["written_followup_overdue"] is exp_ov

    # 7. Written report 14d = 335/336/337h
    for hrs, exp_ov in ((335, False), (336, False), (337, True)):
        res = execute_tool(
            TOOL,
            {
                "mode": "incident_reporting",
                "assessment_date": "2026-05-20",
                "sector": "energy",
                "is_designated_operator": True,
                "core_function_disrupted": False,
                "hours_since_awareness": hrs,
                "initial_notice_submitted": True,
                "initial_notice_in_specified_form": True,
                "written_report_submitted": False,
            },
        )
        assert res["written_report_overdue"] is exp_ov

    # 8. All offence categories across summary/indictment monotonicity
    for offence in OFFENCE_CATEGORIES:
        s_res = execute_tool(
            TOOL,
            {
                "mode": "penalty_ceiling",
                "assessment_date": "2026-06-01",
                "sector": "energy",
                "is_designated_operator": True,
                "offence_category": offence,
                "prosecution_track": "summary",
                "continuing_default_days": 3,
            },
        )
        i_res = execute_tool(
            TOOL,
            {
                "mode": "penalty_ceiling",
                "assessment_date": "2026-06-01",
                "sector": "energy",
                "is_designated_operator": True,
                "offence_category": offence,
                "prosecution_track": "indictment",
                "continuing_default_days": 3,
            },
        )
        assert i_res["base_max_fine_cents"] > s_res["base_max_fine_cents"]
        assert i_res["total_max_fine_cents"] >= s_res["total_max_fine_cents"]


def test_cap653_http_422_rejections() -> None:
    bad_payloads: list[tuple[dict[str, Any], tuple[str, ...]]] = [
        # Unknown key
        (
            {
                "mode": "designation_and_governance",
                "assessment_date": "2026-06-01",
                "sector": "energy",
                "is_designated_operator": False,
                "extra_key": 1,
            },
            ("Unknown argument",),
        ),
        # Trailing newline in ISO date
        (
            {
                "mode": "designation_and_governance",
                "assessment_date": "2026-06-01\n",
                "sector": "energy",
                "is_designated_operator": False,
            },
            ("strict YYYY-MM-DD",),
        ),
        # Invalid calendar date (Py 3.12 vs Py 3.14 message)
        (
            {
                "mode": "designation_and_governance",
                "assessment_date": "2026-02-29",
                "sector": "energy",
                "is_designated_operator": False,
            },
            ("day is out of range", "range 1.."),
        ),
        # Missing required compliance boolean (no optimistic default)
        (
            {
                "mode": "designation_and_governance",
                "assessment_date": "2026-06-01",
                "sector": "energy",
                "is_designated_operator": True,
                "designation_date": "2026-01-01",
                "has_hk_office": True,
                "has_security_management_unit": True,
            },
            ("unit_supervised_by_employee",),
        ),
        # Chronology: designation_date > assessment_date
        (
            {
                "mode": "designation_and_governance",
                "assessment_date": "2026-03-01",
                "sector": "energy",
                "is_designated_operator": True,
                "designation_date": "2026-04-01",
                "has_hk_office": True,
                "has_security_management_unit": True,
                "unit_supervised_by_employee": True,
            },
            ("designation_date must be on or before",),
        ),
        # Chronology: report without assessment
        (
            {
                "mode": "periodic_assurance",
                "assessment_date": "2026-06-01",
                "sector": "energy",
                "is_designated_operator": True,
                "designation_date": "2026-01-01",
                "last_risk_assessment_report_date": "2026-03-01",
            },
            ("requires last_risk_assessment_date",),
        ),
        # Cross-field: hours_since_preliminary_notice > hours_since_awareness
        (
            {
                "mode": "incident_reporting",
                "assessment_date": "2026-05-05",
                "sector": "energy",
                "is_designated_operator": True,
                "core_function_disrupted": False,
                "hours_since_awareness": 10,
                "initial_notice_submitted": True,
                "initial_notice_in_specified_form": False,
                "hours_since_preliminary_notice": 11,
                "written_followup_submitted": False,
                "written_report_submitted": False,
            },
            ("cannot exceed hours_since_awareness",),
        ),
        # Inactive-mode field leaked into wrong mode
        (
            {
                "mode": "designation_and_governance",
                "assessment_date": "2026-06-01",
                "sector": "energy",
                "is_designated_operator": False,
                "has_hk_office": True,
            },
            ("Unexpected field",),
        ),
        # Out-of-range integer
        (
            {
                "mode": "penalty_ceiling",
                "assessment_date": "2026-06-01",
                "sector": "energy",
                "is_designated_operator": True,
                "offence_category": "s18_info_notice_noncompliance",
                "prosecution_track": "indictment",
                "continuing_default_days": 3651,
            },
            ("continuing_default_days",),
        ),
        # Contradictory incident notice booleans (not submitted yet marked in specified form)
        (
            {
                "mode": "incident_reporting",
                "assessment_date": "2026-05-01",
                "sector": "energy",
                "is_designated_operator": True,
                "core_function_disrupted": False,
                "hours_since_awareness": 10,
                "initial_notice_submitted": False,
                "initial_notice_in_specified_form": True,
                "written_report_submitted": False,
            },
            ("cannot be true when initial_notice_submitted is false",),
        ),
        # Pre-commencement designation_date when statute is in force
        (
            {
                "mode": "designation_and_governance",
                "assessment_date": "2026-01-01",
                "sector": "energy",
                "is_designated_operator": True,
                "designation_date": "2025-12-31",
                "has_hk_office": True,
                "has_security_management_unit": True,
                "unit_supervised_by_employee": True,
            },
            ("cannot precede commencement date",),
        ),
    ]
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        with TestClient(app) as client:
            for payload, expected_substrings in bad_payloads:
                resp = client.post(f"/v1/eval/{TOOL}", json=payload)
                assert resp.status_code == 422, f"{payload} -> {resp.status_code}: {resp.text}"
                body = resp.text
                assert any(sub in body for sub in expected_substrings), (
                    f"{payload} -> expected one of {expected_substrings!r} in {body!r}"
                )
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
