"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap227-magistrates-bars` binary."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp import mcp_server
from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap227_magistrates_summary_bars.json"
TOOL_NAME = "hk_cap227_magistrates_bars_eval"


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    if sys.platform == "win32":
        try:
            with p.open("rb") as fh:
                if fh.read(4) == b"\x7fELF":
                    return False
        except OSError:
            return False
    return True


def _find_lean_binary() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if _is_runnable_binary(p):
            return p
    if sys.platform == "win32":
        exe_candidate = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules.exe"
        if _is_runnable_binary(exe_candidate):
            return exe_candidate
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if _is_runnable_binary(candidate):
        return candidate
    return None


def _b(v: bool | None) -> str:
    if v is None:
        return ""
    return "true" if v else "false"


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v)


def _dates_arg(v: Any, *, merge_locked: bool) -> str:
    if v is None:
        if merge_locked:
            locked = sorted(mcp_server.load_holidays().keys())
            return ",".join(locked) if locked else "[]"
        return ""
    if isinstance(v, list):
        if merge_locked:
            merged = sorted(set(mcp_server.load_holidays().keys()) | set(v))
            return ",".join(merged) if merged else "[]"
        return "[]" if len(v) == 0 else ",".join(v)
    return str(v)


def _uses_rollover(payload: dict[str, Any]) -> bool:
    mode = payload.get("mode")
    if mode == "summary_prosecution_bar":
        return payload.get("offence_category") == "summary"
    if mode == "review_appeal_window":
        return True
    if mode == "fixed_penalty_escalation":
        return payload.get("notice_stage") != "magistrate_order" and payload.get("notice_date") is not None
    return False


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    merge_hols = _uses_rollover(payload)
    return [
        "cap227-magistrates-bars",
        _s(payload.get("mode")),
        _s(payload.get("governing_date")),
        _s(payload.get("offence_category")),
        _s(payload.get("offence_date")),
        _s(payload.get("information_laid_date")),
        _s(payload.get("override_months")),
        _s(payload.get("fine_level")),
        _s(payload.get("legacy_fine_cents")),
        _s(payload.get("proposed_fine_cents")),
        _s(payload.get("challenge_route")),
        _s(payload.get("determination_date")),
        _s(payload.get("filing_date")),
        _b(payload.get("pleaded_guilty")),
        _s(payload.get("appeal_target")),
        _b(payload.get("extension_granted")),
        _s(payload.get("contravention_date")),
        _s(payload.get("cleanliness_offence_class")),
        _s(payload.get("notice_stage")),
        _s(payload.get("notice_date")),
        _s(payload.get("payment_date")),
        _dates_arg(payload.get("holiday_dates"), merge_locked=merge_hols),
        _dates_arg(payload.get("severe_weather_dates"), merge_locked=False),
    ]


def _run_lean(binary: Path, payload: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *_to_cli_args(payload)],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but runnable hk-rules binary was not found")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def _compare_receipts(label: str, py_raw: dict[str, Any], lean_raw: dict[str, Any]) -> None:
    py_res = dict(py_raw)
    lean_res = dict(lean_raw)
    py_res.pop("fact_provenance", None)
    py_res.pop("lean_theorem_kinds", None)
    cov_complete = py_res.pop("holiday_coverage_complete", None)
    py_res.pop("holiday_coverage_years", None)
    py_res.pop("stale_weight_warning", None)
    if cov_complete is False:
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert lean_res["verification_tier"] == "tier3_lean4_proved"
        py_res.pop("verification_tier")
        lean_res.pop("verification_tier")
    assert lean_res == py_res, f"{label} mismatch:\nLEAN={lean_res}\nPY={py_res}"


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            py_res = execute_tool(TOOL_NAME, vec["input"])
            proc = _run_lean(binary, vec["input"])
            assert proc.returncode == 0, f"{vec['id']} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            _compare_receipts(vec["id"], py_res, lean_res)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_cliffs() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = [
        # Locked holiday rollover (2026-07-01 HKSAR Establishment Day)
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2026-01-01",
            "offence_category": "summary",
            "offence_date": "2026-01-01",
            "information_laid_date": "2026-07-02",
        },
        # Leap-year clamping & non-holiday Saturday
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2023-08-31",
            "offence_category": "summary",
            "offence_date": "2023-08-31",
            "information_laid_date": "2024-02-29",
        },
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2025-08-31",
            "offence_category": "summary",
            "offence_date": "2025-08-31",
        },
        # Pre-1994 summary bar (decoupled from Cap. 221)
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "1990-01-10",
            "offence_category": "summary",
            "offence_date": "1990-01-10",
        },
        # Cap. 221 s. 113C threshold edges
        {
            "mode": "cap221_fine_level",
            "governing_date": "1994-07-08",
            "legacy_fine_cents": 200000,
            "proposed_fine_cents": 200001,
        },
        {
            "mode": "cap221_fine_level",
            "governing_date": "1994-07-08",
            "legacy_fine_cents": 200001,
        },
        {
            "mode": "cap221_fine_level",
            "governing_date": "2026-06-01",
            "legacy_fine_cents": 5000001,
            "proposed_fine_cents": 10000000,
        },
        # Cap. 227 Sunday rollover & guilty plea sentence appeal + s. 104(1) +14d
        {
            "mode": "review_appeal_window",
            "governing_date": "2026-06-07",
            "challenge_route": "s113_s114_appeal",
            "determination_date": "2026-06-07",
            "filing_date": "2026-06-22",
            "pleaded_guilty": True,
            "appeal_target": "sentence",
        },
        {
            "mode": "review_appeal_window",
            "governing_date": "2026-06-01",
            "challenge_route": "s104_review",
            "determination_date": "2026-06-01",
            "holiday_dates": ["2026-06-15", "2026-06-16"],
        },
        # Cap. 570 straddle, Cap. 228 s. 4A, Cap. 354 s. 16A
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-01-01",
            "contravention_date": "2023-10-21",
            "cleanliness_offence_class": "shopfront_obstruction",
            "notice_stage": "form2_demand",
            "notice_date": "2023-10-21",
            "payment_date": "2023-10-31",
        },
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-01-01",
            "contravention_date": "2023-10-22",
            "cleanliness_offence_class": "unlawful_waste_deposition",
            "notice_stage": "magistrate_order",
        },
    ]
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            py_res = execute_tool(TOOL_NAME, payload)
            proc = _run_lean(binary, payload)
            assert proc.returncode == 0, f"case {idx} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            _compare_receipts(f"case {idx}", py_res, lean_res)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_bad_inputs_with_json_error() -> None:
    binary = _require_binary()
    bad_payloads: list[dict[str, Any]] = [
        {
            "mode": "summary_prosecution_bar",
            "governing_date": " 2026-06-01",
            "offence_category": "summary",
            "offence_date": "2026-01-01",
        },
        {
            "mode": "cap221_fine_level",
            "governing_date": "1994-07-07",
            "fine_level": 1,
        },
        {
            "mode": "cap221_fine_level",
            "governing_date": "2026-06-01",
            "fine_level": 1,
            "legacy_fine_cents": 100000,
        },
        # Empty-list rejection parity in non-date modes
        {
            "mode": "cap221_fine_level",
            "governing_date": "2026-06-01",
            "fine_level": 1,
            "holiday_dates": [],
        },
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2026-06-01",
            "offence_category": "indictable_or_either_way",
            "offence_date": "2026-01-01",
            "holiday_dates": [],
        },
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-01",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "magistrate_order",
            "severe_weather_dates": [],
        },
        # Route & offence-class eligibility rejections
        {
            "mode": "review_appeal_window",
            "governing_date": "2026-06-30",
            "challenge_route": "s104_review",
            "determination_date": "2026-06-01",
            "extension_granted": True,
        },
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-01",
            "contravention_date": "2016-09-23",
            "cleanliness_offence_class": "shopfront_obstruction",
            "notice_stage": "form1_initial",
        },
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-01",
            "contravention_date": "2023-10-21",
            "cleanliness_offence_class": "unlawful_waste_deposition",
            "notice_stage": "form1_initial",
        },
        # Invalid date lists rejected even when notice_date is omitted (Python/Lean parity)
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-30",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form1_initial",
            "holiday_dates": ["NOT-A-DATE"],
        },
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-30",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form2_demand",
            "severe_weather_dates": ["2026-99-99"],
        },
    ]
    for idx, payload in enumerate(bad_payloads):
        proc = _run_lean(binary, payload)
        assert proc.returncode != 0, f"bad case {idx} unexpectedly succeeded: {proc.stdout}"
        err_doc = json.loads(proc.stdout)
        assert err_doc.get("ok") is False, f"bad case {idx} missing ok:false: {proc.stdout}"
        assert isinstance(err_doc.get("error"), str) and err_doc["error"], f"bad case {idx} missing error string"
