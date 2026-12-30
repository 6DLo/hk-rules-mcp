"""Python-vs-Lean 4.36.0 differential parity for Cap. 656 / Cap. 615 2026 VA circular gates (#475)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap656_cap615_va_2026_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap656_cap615_va_2026_updates.json"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds", "schedule_coverage_warning"}


def _default_lean_bin() -> Path:
    name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
    if not candidate.is_file() and name.endswith(".exe"):
        alt = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        if alt.is_file():
            return alt
    return candidate


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else _default_lean_bin()
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "true" if v else "false"


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    mode = args["gate_mode"]
    if mode == "relevant_stablecoin_exemption":
        return [
            mode,
            args["assessment_date"],
            _b(args["is_cap656_specified_stablecoin"]),
            _b(args["is_hkma_licensed_issuer"]),
            args["investor_class"],
            str(args["track_record_months"]),
            str(args["acceptable_index_count"]),
            str(args["independent_index_provider_count"]),
            _b(args.get("services_limited_to_relevant_stablecoins", False)),
            _b(args.get("vatp_pi_only_condition", False)),
            _b(args.get("token_cleared_retail_review", False)),
            _b(args.get("is_ri_or_ai_intermediary", False)),
            _b(args.get("prior_hkma_consultation_completed", False)),
        ]
    if mode == "va_withdrawal_controls":
        return [
            mode,
            args["assessment_date"],
            _b(args["end_to_end_process_safeguarded"]),
            _b(args["least_privilege_credentials_enforced"]),
            _b(args["wallet_whitelist_controls_enforced"]),
            _b(args["automated_transfer_limits_enforced"]),
            _b(args["independent_tx_verification_enforced"]),
            _b(args["realtime_monitoring_and_freeze"]),
            _b(args.get("uses_third_party_infra", False)),
            _b(args.get("third_party_controls_verified", False)),
        ]
    if mode == "cyber_incident_reporting":
        init_sub = args["initial_notice_submitted"]
        w_sub = args["wings_written_report_submitted"]
        f_sub = args["final_report_submitted"]
        return [
            mode,
            args["assessment_date"],
            args["incident_kind"],
            args["incident_identified_date"],
            _b(init_sub),
            str(args["initial_notice_hours"] if init_sub else args.get("initial_notice_hours", 0)),
            _b(w_sub),
            str(args["wings_written_report_hours"] if w_sub else args.get("wings_written_report_hours", 0)),
            _b(f_sub),
            str(args["final_report_days"] if f_sub else args.get("final_report_days", 0)),
            _b(args.get("bcp_activated", False)),
            _b(args.get("no_service_disruption", False)),
            _b(args.get("affected_clients_notified_asap", False)),
            _b(args.get("compromised_channel_suspended", False)),
        ]
    return [
        mode,
        args["assessment_date"],
        args["firm_status"],
        args["va_activity_role"],
        str(args["exam_passed_ro_count"]),
        _b(args["individual_exam_passed"]),
        args["exam_pathway"],
        str(args.get("months_since_approval", 0)),
    ]


def _run_lean(binary: Path, cli_args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "va-2026-updates", *cli_args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def test_vectors_parity(lean_bin: Path) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            _assert_parity(lean_bin, vec["input"])
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_boundary_cliffs_and_post_coverage_parity(lean_bin: Path) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        cases = [
            # Post-coverage horizon step-down parity (2028-01-01 > 2027-12-31)
            {
                "gate_mode": "va_exam_routing",
                "assessment_date": "2028-01-01",
                "firm_status": "existing_approved",
                "va_activity_role": "responsible_officer",
                "exam_passed_ro_count": 2,
                "individual_exam_passed": True,
                "exam_pathway": "hksi_cvap_core",
                "months_since_approval": 0,
            },
            # Exact coverage end date remains tier3
            {
                "gate_mode": "va_exam_routing",
                "assessment_date": "2027-12-31",
                "firm_status": "existing_approved",
                "va_activity_role": "responsible_officer",
                "exam_passed_ro_count": 2,
                "individual_exam_passed": True,
                "exam_pathway": "hksi_cvap_core",
                "months_since_approval": 0,
            },
            # Pre-withdrawal circular cliff
            {
                "gate_mode": "va_withdrawal_controls",
                "assessment_date": "2026-12-20",
                "end_to_end_process_safeguarded": False,
                "least_privilege_credentials_enforced": False,
                "wallet_whitelist_controls_enforced": False,
                "automated_transfer_limits_enforced": False,
                "independent_tx_verification_enforced": False,
                "realtime_monitoring_and_freeze": False,
            },
            # Professional investor exempt even on non-relevant stablecoin
            {
                "gate_mode": "relevant_stablecoin_exemption",
                "assessment_date": "2026-06-01",
                "is_cap656_specified_stablecoin": False,
                "is_hkma_licensed_issuer": False,
                "investor_class": "professional_investor",
                "track_record_months": 0,
                "acceptable_index_count": 0,
                "independent_index_provider_count": 0,
            },
            # Cyber incident pre-Dec 15 circular
            {
                "gate_mode": "cyber_incident_reporting",
                "assessment_date": "2026-12-14",
                "incident_kind": "client_data_breach",
                "incident_identified_date": "2026-12-14",
                "initial_notice_submitted": False,
                "initial_notice_hours": 0,
                "wings_written_report_submitted": False,
                "wings_written_report_hours": 0,
                "final_report_submitted": False,
                "final_report_days": 0,
            },
        ]
        for case in cases:
            _assert_parity(lean_bin, case)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


@pytest.mark.parametrize(
    "bad_cli_args",
    [
        # Leading zero in nat
        ["va_exam_routing", "2026-12-23", "existing_approved", "responsible_officer", "02", "true", "hksi_cvap_core", "0"],
        # Trailing newline in date
        ["va_exam_routing", "2026-12-23\n", "existing_approved", "responsible_officer", "2", "true", "hksi_cvap_core", "0"],
        # Invalid leap date
        ["va_exam_routing", "2026-02-29", "existing_approved", "responsible_officer", "2", "true", "hksi_cvap_core", "0"],
        # Wrong mode
        ["unknown_mode"],
        # Cross-field failure: unverified? no, third_party_controls_verified=true when uses_third_party=false
        ["va_withdrawal_controls", "2026-12-21", "true", "true", "true", "true", "true", "true", "false", "true"],
        # Cross-field failure: written_hours < initial_hours
        ["cyber_incident_reporting", "2026-12-22", "cybersecurity_incident", "2026-12-21", "true", "10", "true", "8", "false", "0", "false", "false", "false", "false"],
        # Chronological failure: final_report_days * 24 < wings_written_report_hours
        ["cyber_incident_reporting", "2027-01-21", "cybersecurity_incident", "2026-12-21", "true", "10", "true", "48", "true", "1", "false", "false", "false", "false"],
        # Chronological failure: initial_notice_hours exceeds (span_days + 1) * 24
        ["cyber_incident_reporting", "2026-12-21", "cybersecurity_incident", "2026-12-21", "true", "25", "false", "0", "false", "0", "false", "false", "false", "false"],
        # Chronological failure: wings_written_report_hours exceeds (span_days + 1) * 24
        ["cyber_incident_reporting", "2026-12-21", "cybersecurity_incident", "2026-12-21", "true", "2", "true", "25", "false", "0", "false", "false", "false", "false"],
        # Chronological failure: final_report_days exceeds span_days + 1
        ["cyber_incident_reporting", "2026-12-22", "cybersecurity_incident", "2026-12-21", "true", "2", "true", "12", "true", "3", "false", "false", "false", "false"],
    ],
)
def test_bad_cli_args_rejected(lean_bin: Path, bad_cli_args: list[str]) -> None:
    code, payload = _run_lean(lean_bin, bad_cli_args)
    assert code == 1
    assert payload["ok"] is False
