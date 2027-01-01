"""Differential parity tests between Python and Lean 4.36.0 for `hk_cap653_pcicso_eval`."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool
from hk_rules_mcp.rules.cap653_pcicso_gates import LEAN_THEOREMS, OFFENCE_CATEGORIES, TOOL

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap653_pcicso_gates.json"

BIN = REPO_ROOT / ".lake" / "build" / "bin" / ("hk-rules.exe" if os.name == "nt" else "hk-rules")
if not BIN.is_file() and os.name == "nt":
    ALT_BIN = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if ALT_BIN.is_file():
        BIN = ALT_BIN

REQUIRE_LEAN = os.environ.get("HK_RULES_REQUIRE_LEAN") == "1"

COMPARE_KEYS = (
    "ok",
    "rule_id",
    "verification_tier",
    "lean_theorems",
    "mode",
    "assessment_date",
    "commencement_date",
    "statute_in_force",
    "regime_applied",
    "sector",
    "in_schedule1_sector",
    "is_designated_operator",
    "in_scope",
    "designation_date",
    "office_address_notify_due_date",
    "security_plan_due_date",
    "emergency_response_plan_due_date",
    "has_hk_office",
    "has_security_management_unit",
    "unit_supervised_by_employee",
    "local_unit_compliant",
    "risk_assessment_due_date",
    "risk_assessment_overdue",
    "risk_assessment_report_due_date",
    "risk_assessment_report_overdue",
    "annual_cadence_compliant",
    "security_audit_due_date",
    "security_audit_overdue",
    "security_audit_report_due_date",
    "security_audit_report_overdue",
    "biennial_cadence_compliant",
    "core_function_disrupted",
    "initial_notify_deadline_hours",
    "initial_notify_overdue",
    "written_followup_required",
    "written_followup_deadline_hours",
    "written_followup_overdue",
    "written_report_deadline_days",
    "written_report_deadline_hours",
    "written_report_overdue",
    "offence_category",
    "prosecution_track",
    "continuing_default_days",
    "penalty_tier",
    "statutory_citation",
    "applies_to_non_operator",
    "has_daily_default_fine",
    "base_max_fine_cents",
    "daily_max_fine_cents",
    "total_max_fine_cents",
    "max_imprisonment_months",
    "overall_compliant",
)


def _require_bin() -> Path:
    if BIN.is_file():
        return BIN
    if REQUIRE_LEAN:
        pytest.fail(f"HK_RULES_REQUIRE_LEAN=1 but Lean binary not found at {BIN}")
    pytest.skip(f"Lean binary not built at {BIN}")


def _b(v: bool) -> str:
    return "true" if v else "false"


def _opt_s(payload: dict[str, Any], key: str) -> str:
    return str(payload[key]) if key in payload else "-"


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    args = [
        "cap653-pcicso",
        mode,
        payload["assessment_date"],
        payload["sector"],
        _b(payload["is_designated_operator"]),
    ]
    if mode == "designation_and_governance":
        if payload["is_designated_operator"]:
            args.extend(
                [
                    payload["designation_date"],
                    _b(payload["has_hk_office"]),
                    _b(payload["has_security_management_unit"]),
                    _b(payload["unit_supervised_by_employee"]),
                ]
            )
        return args
    if mode == "periodic_assurance":
        if payload["is_designated_operator"]:
            args.extend(
                [
                    payload["designation_date"],
                    _opt_s(payload, "last_risk_assessment_date"),
                    _opt_s(payload, "last_risk_assessment_report_date"),
                    _opt_s(payload, "last_security_audit_date"),
                    _opt_s(payload, "last_security_audit_report_date"),
                ]
            )
        return args
    if mode == "incident_reporting":
        f_req = payload["initial_notice_submitted"] and (not payload["initial_notice_in_specified_form"])
        args.extend(
            [
                _b(payload["core_function_disrupted"]),
                str(payload["hours_since_awareness"]),
                _b(payload["initial_notice_submitted"]),
                _b(payload["initial_notice_in_specified_form"]),
                str(payload["hours_since_preliminary_notice"]) if f_req else "-",
                _b(payload["written_followup_submitted"]) if f_req else "-",
                _b(payload["written_report_submitted"]),
            ]
        )
        return args
    args.extend(
        [
            payload["offence_category"],
            payload["prosecution_track"],
            str(payload["continuing_default_days"]),
        ]
    )
    return args


def _assert_parity(binary: Path, payload: dict[str, Any], label: str) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        py_res = execute_tool(TOOL, payload)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
    proc = subprocess.run(
        [str(binary), *_to_cli_args(payload)],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert proc.returncode == 0, f"{label}: Lean exited {proc.returncode}: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    for key in COMPARE_KEYS:
        assert lean_res[key] == py_res[key], (
            f"{label}: mismatch on {key!r}: lean={lean_res[key]!r} py={py_res[key]!r}"
        )


def test_cap653_lean_theorem_kinds_are_general_property() -> None:
    for thm in LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(thm) == GENERAL_PROPERTY, thm


def test_cap653_lean_parity_all_vectors() -> None:
    binary = _require_bin()
    suite = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        _assert_parity(binary, vec["input"], vec["id"])


def test_cap653_lean_parity_boundary_sweeps() -> None:
    binary = _require_bin()
    cases: list[tuple[str, dict[str, Any]]] = []
    for d, desig in (("2025-12-31", "2025-12-31"), ("2026-01-01", "2026-01-01"), ("2026-01-02", "2026-01-01")):
        cases.append(
            (
                f"cutoff_{d}",
                {
                    "mode": "designation_and_governance",
                    "assessment_date": d,
                    "sector": "energy",
                    "is_designated_operator": True,
                    "designation_date": desig,
                    "has_hk_office": True,
                    "has_security_management_unit": True,
                    "unit_supervised_by_employee": True,
                },
            )
        )
    for hrs in (11, 12, 13, 47, 48, 49, 335, 336, 337):
        cases.append(
            (
                f"incident_core_{hrs}",
                {
                    "mode": "incident_reporting",
                    "assessment_date": "2026-05-01",
                    "sector": "air_transport",
                    "is_designated_operator": True,
                    "core_function_disrupted": True,
                    "hours_since_awareness": hrs,
                    "initial_notice_submitted": False,
                    "initial_notice_in_specified_form": False,
                    "written_report_submitted": False,
                },
            )
        )
    for offence in OFFENCE_CATEGORIES:
        for track in ("summary", "indictment"):
            cases.append(
                (
                    f"pen_{offence}_{track}",
                    {
                        "mode": "penalty_ceiling",
                        "assessment_date": "2026-06-01",
                        "sector": "energy",
                        "is_designated_operator": True,
                        "offence_category": offence,
                        "prosecution_track": track,
                        "continuing_default_days": 4,
                    },
                )
            )
    for label, payload in cases:
        _assert_parity(binary, payload, label)


def test_cap653_lean_rejects_bad_cli_args() -> None:
    binary = _require_bin()
    bad_argvs = [
        ["cap653-pcicso"],
        # Leading zero rejected
        ["cap653-pcicso", "penalty_ceiling", "2026-06-01", "energy", "true", "s18_info_notice_noncompliance", "indictment", "01"],
        # Whitespace ISO date rejected
        ["cap653-pcicso", "designation_and_governance", " 2026-06-01", "energy", "false"],
        # Invalid calendar date rejected
        ["cap653-pcicso", "designation_and_governance", "2026-02-29", "energy", "false"],
        # Chronology rejected
        ["cap653-pcicso", "designation_and_governance", "2026-03-01", "energy", "true", "2026-04-01", "true", "true", "true"],
        # Cross-field preliminary notice > awareness rejected
        ["cap653-pcicso", "incident_reporting", "2026-05-01", "energy", "true", "false", "10", "true", "false", "11", "false", "false"],
        # Contradictory initial_notice_submitted=false + initial_notice_in_specified_form=true rejected
        ["cap653-pcicso", "incident_reporting", "2026-05-01", "energy", "true", "false", "10", "false", "true", "-", "-", "false"],
        # Pre-commencement designation_date when statute is in force rejected
        ["cap653-pcicso", "designation_and_governance", "2026-01-01", "energy", "true", "2025-12-31", "true", "true", "true"],
    ]
    for argv in bad_argvs:
        proc = subprocess.run(
            [str(binary), *argv],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert proc.returncode != 0, f"Expected failure for {argv}, got 0: {proc.stdout}"
        payload = json.loads(proc.stdout)
        assert payload["ok"] is False
