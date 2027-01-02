"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap131-town-planning`."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import (
    RATE_LIMITER,
    execute_tool,
    load_holiday_coverage_years,
    load_holidays,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap131_town_planning_s12a_s16_s17.json"
TOOL_NAME = "hk_cap131_town_planning_eval"
HOLIDAYS_CSV = ",".join(sorted(load_holidays().keys()))
COVERED_YEARS_CSV = ",".join(str(y) for y in sorted(load_holiday_coverage_years()))
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
}


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    try:
        with p.open("rb") as fh:
            magic = fh.read(4)
    except OSError:
        return False
    if sys.platform == "win32":
        return magic != b"\x7fELF"
    return not magic.startswith(b"MZ") and os.access(p, os.X_OK)


def _find_lean_binary() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if not _is_runnable_binary(p):
            raise FileNotFoundError(f"HK_RULES_BIN={override!r} is missing or not runnable on {sys.platform}")
        return p
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules",)
    for name in names:
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if _is_runnable_binary(candidate):
            return candidate
    return None


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary was not found under .lake/build/bin/")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def _b(v: bool | None) -> str:
    if v is None:
        return ""
    return "true" if v else "false"


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = _s(payload.get("mode"))
    weather_csv = ",".join(payload.get("severe_weather_dates", []))
    if mode == "ozp_plan_making":
        return [
            "cap131-town-planning",
            mode,
            _s(payload.get("first_exhibition_date")),
            _s(payload.get("last_s7_amendment_exhibition_date")),
            _s(payload.get("submission_scope")),
            _b(payload.get("is_ura_cap563_s25_7_plan")),
            _b(payload.get("is_dpa_plan")),
            _s(payload.get("dpa_extension_months")),
            _b(payload.get("submitted_before_2023_reform")),
            _s(payload.get("sdev_extension_tranches")),
            _s(payload.get("ce_extension_months")),
            _s(payload.get("s6c_proposed_amendment_inspection_start_date")),
            _s(payload.get("actual_submission_date")),
            HOLIDAYS_CSV,
            weather_csv,
            COVERED_YEARS_CSV,
        ]
    if mode == "application_review_appeal":
        return [
            "cap131-town-planning",
            mode,
            _s(payload.get("procedure")),
            _s(payload.get("anchor_date")),
            _s(payload.get("action_date")),
            _s(payload.get("applicant_category")),
            _b(payload.get("overlaps_relevant_draft_plan_amendment")),
            _s(payload.get("further_info_received_date")),
            _b(payload.get("further_info_exempted")),
            _b(payload.get("further_info_within_specified_period")),
            _s(payload.get("underlying_application_date")),
            _s(payload.get("underlying_application_type")),
            _b(payload.get("grounds_set_out")),
            _s(payload.get("hearing_notice_given_date")),
            HOLIDAYS_CSV,
            weather_csv,
            COVERED_YEARS_CSV,
        ]
    return [
        "cap131-town-planning",
        mode,
        _s(payload.get("offence_date")),
        _s(payload.get("offence_kind")),
        _s(payload.get("area_kind")),
        _s(payload.get("conviction_tier")),
        _s(payload.get("continuing_non_compliance_days")),
        _s(payload.get("notice_compliance_date")),
        _s(payload.get("compliance_or_charge_date")),
        _s(payload.get("notice_served_date")),
        _b(payload.get("s24_review_applied")),
        _s(payload.get("use_commenced_date")),
        HOLIDAYS_CSV,
        weather_csv,
        COVERED_YEARS_CSV,
    ]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


def _strip_py_only(py_res: dict[str, Any]) -> dict[str, Any]:
    out = dict(py_res)
    for k in PYTHON_ONLY_KEYS:
        out.pop(k, None)
    return out


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            py_res = _strip_py_only(execute_tool(TOOL_NAME, vec["input"]))
            proc = _run_lean(binary, _to_cli_args(vec["input"]))
            assert proc.returncode == 0, f"{vec['id']} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"{vec['id']} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_sweeps_and_leap_years() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = [
        # Mode 1: pre-2005, pre-2023 submitted, transitional s. 29, post-2023, leap-year clamping, weather rollover
        {"mode": "ozp_plan_making", "first_exhibition_date": "2005-06-09"},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2005-06-10"},
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2023-08-31",
            "submitted_before_2023_reform": False,
            "sdev_extension_tranches": 3,
        },
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2023-09-01",
            "sdev_extension_tranches": 0,
        },
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2025-12-31",
            "sdev_extension_tranches": 1,
            "severe_weather_dates": ["2026-09-28"],
            "actual_submission_date": "2026-09-30",
        },
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2024-02-29",
            "is_dpa_plan": True,
            "dpa_extension_months": 12,
        },
        # Mode 2: all 6 procedures, FI exempted/rejected, s. 29(19) saving, Easter 5-day rollover, 2028 out-of-coverage
        {
            "mode": "application_review_appeal",
            "procedure": "s12a_plan_amendment",
            "anchor_date": "2005-06-09",
            "applicant_category": "public_officer",
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s12a_plan_amendment",
            "anchor_date": "2026-03-02",
            "applicant_category": "written_consent_from_director_of_lands",
            "overlaps_relevant_draft_plan_amendment": True,
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s16_planning_permission",
            "anchor_date": "2026-01-15",
            "further_info_received_date": "2026-02-03",
            "further_info_within_specified_period": False,
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s16a_class_b_amendment",
            "anchor_date": "2026-05-04",
            "action_date": "2026-07-05",
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s17_review_hearing",
            "anchor_date": "2026-03-31",
            "underlying_application_type": "s16",
            "action_date": "2026-06-30",
            "hearing_notice_given_date": "2026-06-17",
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s17b_appeal",
            "anchor_date": "2028-06-15",
            "grounds_set_out": False,
        },
        # Mode 3: s. 23 day sweeps, reinstatement 29d/30d cliff, s. 24(4) suspension, urban exclusion, direct UD, s. 17C
        {
            "mode": "enforcement_fines",
            "offence_date": "2005-06-09",
            "offence_kind": "s23_enforcement_notice",
            "conviction_tier": "first",
            "continuing_non_compliance_days": 5,
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2023-08-31",
            "offence_kind": "s23_enforcement_notice",
            "area_kind": "regulated_area_nt",
            "conviction_tier": "first",
            "continuing_non_compliance_days": 5,
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2023-09-01",
            "offence_kind": "s23_enforcement_notice",
            "area_kind": "regulated_area_nt",
            "conviction_tier": "subsequent",
            "continuing_non_compliance_days": 3,
            "use_commenced_date": "2022-12-09",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s23_enforcement_notice",
            "area_kind": "urban_hk_kln_new_kln",
            "conviction_tier": "first",
            "continuing_non_compliance_days": 2,
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-05-15",
            "offence_kind": "s23_reinstatement_notice",
            "conviction_tier": "first",
            "notice_served_date": "2026-04-01",
            "notice_compliance_date": "2026-04-30",
            "compliance_or_charge_date": "2026-05-06",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-05-15",
            "offence_kind": "s23_reinstatement_notice",
            "conviction_tier": "first",
            "notice_served_date": "2026-04-01",
            "notice_compliance_date": "2026-05-01",
            "compliance_or_charge_date": "2026-05-10",
            "s24_review_applied": True,
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s20_8_former_dpa_ozp_ud",
            "conviction_tier": "first",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s21_2_dpa_ud",
            "conviction_tier": "subsequent",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s17c_appeal_board_contempt",
        },
        # Earliest-date gating parity: pre-2023-09-01 regulated-area notice & pre-2005-06-10 notice/compliance dates
        {
            "mode": "enforcement_fines",
            "offence_date": "2023-10-01",
            "offence_kind": "s23_reinstatement_notice",
            "area_kind": "regulated_area_nt",
            "conviction_tier": "first",
            "notice_served_date": "2023-04-01",
            "notice_compliance_date": "2023-05-05",
            "compliance_or_charge_date": "2023-06-05",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2023-10-01",
            "offence_kind": "s23_enforcement_notice",
            "area_kind": "regulated_area_nt",
            "conviction_tier": "subsequent",
            "notice_compliance_date": "2023-08-31",
            "compliance_or_charge_date": "2023-09-10",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2005-07-01",
            "offence_kind": "s23_reinstatement_notice",
            "conviction_tier": "first",
            "notice_served_date": "2004-12-01",
            "notice_compliance_date": "2005-01-15",
            "compliance_or_charge_date": "2005-06-20",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2005-07-01",
            "offence_kind": "s23_enforcement_notice",
            "conviction_tier": "first",
            "notice_compliance_date": "2005-06-09",
            "compliance_or_charge_date": "2005-06-15",
        },
        # Equal boundary: fi_date == action_date allowed
        {
            "mode": "application_review_appeal",
            "procedure": "s16_planning_permission",
            "anchor_date": "2026-01-15",
            "action_date": "2026-02-03",
            "further_info_received_date": "2026-02-03",
        },
        # Equal boundary: compliance_or_charge_date == notice_served_date allowed (compliant)
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s23_reinstatement_notice",
            "conviction_tier": "first",
            "notice_served_date": "2026-04-01",
            "notice_compliance_date": "2026-05-01",
            "compliance_or_charge_date": "2026-04-01",
        },
    ]

    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            py_res = _strip_py_only(execute_tool(TOOL_NAME, payload))
            proc = _run_lean(binary, _to_cli_args(payload))
            assert proc.returncode == 0, f"case #{idx} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"case #{idx} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_strict_error_rejection_parity() -> None:
    binary = _require_binary()
    bad_argvs: list[list[str]] = [
        ["cap131-town-planning", "bogus"],
        # Whitespace & Unicode digit ISO dates must be rejected strictly in Lean too
        ["cap131-town-planning", "ozp_plan_making", " 2026-01-09", "", "", "", "", "", "", "", "", "", "", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
        ["cap131-town-planning", "ozp_plan_making", "\u0662\u0660\u0662\u0666-01-09", "", "", "", "", "", "", "", "", "", "", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
        ["cap131-town-planning", "ozp_plan_making", "2026-01-09", "", "", "", "", "", "", "4", "", "", "", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
        ["cap131-town-planning", "application_review_appeal", "s16_planning_permission", "2026-03-02", "", "public_officer", "", "", "", "", "", "", "", "", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
        ["cap131-town-planning", "enforcement_fines", "2026-06-01", "s22_8_info_notice_offence", "", "first", "", "", "", "", "", "", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
        # Fix 1: pre-2023-09-01 actual_submission_date rejected when submitted_before_2023_reform is false/omitted
        ["cap131-town-planning", "ozp_plan_making", "2022-06-01", "", "partial_plan", "", "", "", "false", "", "", "", "2023-05-01", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
        # Fix 2: submitted_before_2023_reform=true rejected when last_s7 >= 2023-09-01 or s6c >= 2023-09-01
        ["cap131-town-planning", "ozp_plan_making", "2023-06-01", "2023-09-01", "", "", "", "", "true", "", "", "", "", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
        ["cap131-town-planning", "ozp_plan_making", "2023-06-01", "", "", "", "", "", "true", "", "", "2023-09-01", "", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
        # Fix 3: further_info_received_date > action_date rejected
        ["cap131-town-planning", "application_review_appeal", "s16_planning_permission", "2026-01-15", "2026-04-01", "", "", "2026-04-02", "", "", "", "", "", "", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
        # Fix 4: compliance_or_charge_date < notice_served_date rejected
        ["cap131-town-planning", "enforcement_fines", "2026-06-01", "s23_reinstatement_notice", "", "first", "", "2026-05-01", "2026-03-31", "2026-04-01", "", "", HOLIDAYS_CSV, "", COVERED_YEARS_CSV],
    ]
    for argv in bad_argvs:
        proc = _run_lean(binary, argv)
        assert proc.returncode == 1, f"Expected exit 1 for {argv!r}, got {proc.returncode}: {proc.stdout}"
        out = json.loads(proc.stdout)
        assert out["ok"] is False
        if argv[1] != "bogus":
            assert "Usage:" not in out["error"], f"Unexpected Usage error for {argv!r}: {out}"
