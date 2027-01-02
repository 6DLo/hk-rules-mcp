"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap123-minor-works`."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool, load_holiday_coverage_years, load_holidays

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap123_buildings_minor_works_penalties.json"
TOOL_NAME = "hk_cap123_minor_works_penalties_eval"
HOLIDAYS_CSV = ",".join(sorted(load_holidays().keys()))
COVERAGE_YEARS_CSV = ",".join(str(y) for y in sorted(load_holiday_coverage_years()))

PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "stale_weight_warning",
    "prior_notice_rollover_note",
    "historical_scope_note",
    "legislative_status_note",
    "s47_strict_bar_note",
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


def _b(v: bool | None, default: bool = False) -> str:
    val = default if v is None else v
    return "true" if val else "false"


def _s(v: Any, default: str = "") -> str:
    return default if v is None else str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = str(payload["mode"])
    weather_csv = ",".join(payload.get("severe_weather_dates", []))
    if mode == "minor_works_simplified":
        return [
            "cap123-minor-works",
            mode,
            _s(payload.get("minor_works_class")),
            _b(payload.get("is_demolition")),
            _s(payload.get("commencement_date")),
            _b(payload.get("pbp_appointed")),
            _b(payload.get("prc_appointed")),
            _s(payload.get("commencement_notice_date"), ""),
            _s(payload.get("completion_date"), ""),
            _s(payload.get("completion_submission_date"), ""),
            HOLIDAYS_CSV,
            COVERAGE_YEARS_CSV,
            weather_csv,
        ]
    if mode == "s40_penalty_ceiling":
        return [
            "cap123-minor-works",
            mode,
            _s(payload.get("offence_category")),
            _s(payload.get("offence_date")),
            _s(payload.get("continuing_days")),
            _b(payload.get("has_reasonable_excuse"), default=False),
        ]
    return [
        "cap123-minor-works",
        mode,
        _s(payload.get("notification_sent_date")),
        _s(payload.get("notice_of_appeal_received_date")),
        _b(payload.get("decision_requires_works"), default=True),
        _b(payload.get("s44_3_emergency_notice_served"), default=False),
        _s(payload.get("statement_of_particulars_date"), ""),
        _s(payload.get("chairman_sop_extension_days"), "0"),
        HOLIDAYS_CSV,
        COVERAGE_YEARS_CSV,
        weather_csv,
    ]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _compare_case(binary: Path, label: str, payload: dict[str, Any]) -> dict[str, Any]:
    raw_py = dict(execute_tool(TOOL_NAME, payload))
    py_res = {k: v for k, v in raw_py.items() if k not in PYTHON_ONLY_KEYS}
    proc = _run_lean(binary, _to_cli_args(payload))
    assert proc.returncode == 0, f"{label} lean failed: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    assert lean_res == py_res, f"{label} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    return lean_res


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            res = _compare_case(binary, vec["id"], vec["input"])
            if vec["id"] in (
                "cap123_mw_on_2010_12_31_commencement_holiday_stepdown",
                "cap123_s47_future_2030_holiday_coverage_stepdown",
            ):
                assert res["holiday_coverage_complete"] is False
                assert res["verification_tier"] == "tier1_official_vectors"
                assert res["lean_theorems"] == []
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_sweeps() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = []

    # Mode 1: all 3 classes x demolition x 2010 cutoff x 7d/14d boundaries & dual contravention counts
    for mw_class in ("class_i", "class_ii", "class_iii"):
        for is_dem in (False, True):
            for comm in ("2010-12-30", "2010-12-31", "2026-05-17"):
                p: dict[str, Any] = {
                    "mode": "minor_works_simplified",
                    "minor_works_class": mw_class,
                    "is_demolition": is_dem,
                    "commencement_date": comm,
                    "pbp_appointed": mw_class == "class_i",
                    "prc_appointed": True,
                }
                if mw_class != "class_iii":
                    p["commencement_notice_date"] = "2026-05-10" if comm == "2026-05-17" else "2010-12-24"
                cases.append(p)

    # Dual s. 40(1AB) + dual Cap. 123N s. 58 contravention counts + out-of-coverage 2011 / 2030 years
    for pbp, prc, notice, comp, comp_sub in (
        (False, False, "2026-05-11", "2026-06-01", "2026-06-17"),
        (False, True, "2026-05-10", "2026-06-01", "2026-06-16"),
        (True, False, "2026-05-11", "2026-06-01", "2026-06-15"),
        (True, True, "2026-05-09", "2026-06-05", "2026-06-22"),
    ):
        cases.append(
            {
                "mode": "minor_works_simplified",
                "minor_works_class": "class_i",
                "is_demolition": False,
                "commencement_date": "2026-05-17",
                "pbp_appointed": pbp,
                "prc_appointed": prc,
                "commencement_notice_date": notice,
                "completion_date": comp,
                "completion_submission_date": comp_sub,
                "severe_weather_dates": ["2026-06-20"],
            }
        )

    cases.append(
        {
            "mode": "minor_works_simplified",
            "minor_works_class": "class_ii",
            "is_demolition": True,
            "commencement_date": "2030-05-17",
            "pbp_appointed": False,
            "prc_appointed": True,
            "commencement_notice_date": "2030-05-10",
            "completion_date": "2030-06-01",
        }
    )

    # Mode 2: all 8 categories across 2004/2010 cutoffs, continuing days & reasonable excuse
    for cat in (
        "s40_1aa_ubw_no_approval",
        "s40_1ba_s24_removal_order",
        "s40_1b_s26_s27a_s28_order",
        "s40_1bb_s24aa_minor_works_order",
        "s40_1ab_mwcs_failure_to_appoint",
        "s40_2e_mwcs_outside_registration",
        "s40_2g_mwcs_unregistered_execution",
        "cap123n_s58_submission_default",
    ):
        for off_date in ("2004-12-30", "2004-12-31", "2010-12-30", "2010-12-31", "2026-06-01"):
            for exc in (False, True):
                cases.append(
                    {
                        "mode": "s40_penalty_ceiling",
                        "offence_category": cat,
                        "offence_date": off_date,
                        "continuing_days": 7,
                        "has_reasonable_excuse": exc,
                    }
                )

    # Mode 3: 21d appeal boundaries, s. 44(2)-(3) stay/emergency matrix, Easter rollover, 28d SoP, 2024/2030
    for sent, rec, req_works, emerg, sop, ext, weather in (
        ("2026-03-13", "2026-04-08", True, False, "2026-05-05", 0, []),
        ("2026-03-13", "2026-04-08", False, False, "2026-05-05", 0, []),
        ("2026-03-13", "2026-04-08", True, True, "2026-05-05", 0, []),
        ("2026-03-13", "2026-04-09", True, False, None, 0, []),
        ("2026-05-16", "2026-06-06", True, False, "2026-07-03", 0, []),
        ("2026-05-16", "2026-06-07", True, False, None, 0, []),
        ("2026-05-01", "2026-05-10", True, False, "2026-06-06", 0, []),
        ("2026-05-01", "2026-05-10", True, False, "2026-06-07", 0, []),
        ("2026-05-01", "2026-05-10", True, False, "2026-06-22", 13, ["2026-06-20"]),
        ("2024-02-08", "2024-02-29", True, False, "2024-03-27", 0, []),  # Leap year + out-of-coverage stepdown
        ("2030-05-01", "2030-05-15", True, False, None, 0, []),          # Future out-of-coverage stepdown
    ):
        p3: dict[str, Any] = {
            "mode": "appeal_window_s47",
            "notification_sent_date": sent,
            "notice_of_appeal_received_date": rec,
            "decision_requires_works": req_works,
            "s44_3_emergency_notice_served": emerg,
            "chairman_sop_extension_days": ext,
        }
        if sop is not None:
            p3["statement_of_particulars_date"] = sop
        if weather:
            p3["severe_weather_dates"] = weather
        cases.append(p3)

    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            _compare_case(binary, f"sweep-{idx}", payload)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_bad_inputs_with_json_error() -> None:
    binary = _require_binary()
    bad_arg_lists: list[list[str]] = [
        ["cap123-minor-works", "unknown_mode"],
        ["cap123-minor-works", "minor_works_simplified", "class_iv", "false", "2026-05-17", "true", "true", "", "", "", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "minor_works_simplified", "class_iii", "false", "2026-05-17", "false", "true", "2026-05-10", "", "", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "minor_works_simplified", "class_i", "false", " 2026-05-17", "true", "true", "", "", "", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "minor_works_simplified", "class_i", "false", "2026-05-17", "true", "true", "", "2026-05-16", "", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "minor_works_simplified", "class_i", "false", "2026-05-17", "true", "true", "", "", "2026-05-20", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "minor_works_simplified", "class_i", "false", "2026-05-17", "true", "true", "", "", "", "", COVERAGE_YEARS_CSV, "2026-05-20"],
        ["cap123-minor-works", "minor_works_simplified", "class_i", "false", "2026-05-17", "true", "true", "", "2026-06-01", "", "", "bad_year", ""],
        ["cap123-minor-works", "s40_penalty_ceiling", "bad_offence", "2026-05-01", "0", "false"],
        ["cap123-minor-works", "s40_penalty_ceiling", "s40_1aa_ubw_no_approval", "2025-02-29", "0", "false"],
        ["cap123-minor-works", "s40_penalty_ceiling", "s40_1aa_ubw_no_approval", "2026-05-01 ", "0", "false"],
        ["cap123-minor-works", "s40_penalty_ceiling", "s40_1aa_ubw_no_approval", "2026-05-01", "-1", "false"],
        ["cap123-minor-works", "s40_penalty_ceiling", "s40_1aa_ubw_no_approval", "2026-05-01", "36501", "false"],
        ["cap123-minor-works", "appeal_window_s47", "2026-05-10", "2026-05-09", "true", "false", "", "0", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "appeal_window_s47", "2026-05-01", "2026-05-10", "not_bool", "false", "", "0", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "appeal_window_s47", "2026-05-01", "2026-05-10", "true", "not_bool", "", "0", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "appeal_window_s47", "2026-05-01", "2026-05-10", "true", "false", "2026-05-09", "0", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "appeal_window_s47", "2026-05-01", "2026-05-10", "true", "false", "", "3651", "", COVERAGE_YEARS_CSV, ""],
        ["cap123-minor-works", "appeal_window_s47", "2026-05-01", "2026-05-10", "true", "false", "", "0", "", "bad_year", ""],
        ["cap123-minor-works", "appeal_window_s47", "2026-05-01", "2026-05-10", "true", "false", "", "0", "", COVERAGE_YEARS_CSV, ",".join(["2026-05-15"] * 63)],
    ]
    for args in bad_arg_lists:
        proc = _run_lean(binary, args)
        assert proc.returncode == 1, f"Expected exit 1 for {args}, got {proc.returncode}: {proc.stdout}"
        err_doc = json.loads(proc.stdout)
        assert err_doc.get("ok") is False
        assert isinstance(err_doc.get("error"), str) and err_doc["error"]


def test_explicit_missing_hk_rules_bin_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist-hk-rules"
    monkeypatch.setenv("HK_RULES_BIN", str(missing))
    with pytest.raises(FileNotFoundError, match="HK_RULES_BIN"):
        _find_lean_binary()
