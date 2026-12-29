"""Python-vs-Lean 4.36.0 differential parity for Cap. 59 FIUO & Cap. 509 OSH 2023 Penalty Overhaul."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap59_cap509_osh_penalties_2023 import (
    ACCIDENT_SEVERITIES,
    CAP59_OSH_LEAN_THEOREMS,
    OFFENCE_CATEGORIES,
    ORDINANCES,
    PROSECUTION_MODES,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap59_cap509_osh_penalties_2023.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "notes",
    "scope_note",
}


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
            raise FileNotFoundError(
                f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}"
            )
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "true" if v else "false"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    return [
        "cap59-osh-penalties",
        payload["ordinance"],
        payload["offence_category"],
        payload["offence_date"],
        payload.get("prosecution_mode", "summary"),
        _b(bool(payload.get("wilful_or_reckless", False))),
        str(payload.get("continuing_breach_days", 0)),
        payload.get("prosecution_commenced_date", "-"),
        payload.get("accident_severity", "none"),
        payload.get("accident_date", "-"),
        payload.get("notice_filed_date", "-"),
    ]


def _run_lean(lean_bin: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _strip_python_only(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_python_only(v) for k, v in obj.items() if k not in PYTHON_ONLY_KEYS}
    if isinstance(obj, list):
        return [_strip_python_only(x) for x in obj]
    return obj


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str) -> dict[str, Any]:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"{label}: Lean rc={proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    py_cmp = _strip_python_only(py_res)
    lean_cmp = _strip_python_only(lean_res)
    assert lean_cmp == py_cmp, f"{label}: mismatch\nLean:   {lean_cmp}\nPython: {py_cmp}"
    assert py_res["verification_tier"] == "tier3_lean4_proved"
    assert py_res["lean_theorems"] == list(CAP59_OSH_LEAN_THEOREMS)
    assert py_res.get("lean_theorem_kinds")
    return py_res


def _assert_lean_reject(lean_bin: Path, args: list[str], label: str) -> None:
    proc = _run_lean(lean_bin, args)
    assert proc.returncode == 1, f"{label}: expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False, f"{label}: expected ok=false, got {body!r}"


def test_theorem_kinds_registered() -> None:
    assert len(CAP59_OSH_LEAN_THEOREMS) == 15
    for thm in CAP59_OSH_LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(thm) == GENERAL_PROPERTY, f"Missing or non-general_property kind for {thm}"


def test_all_vectors_lean_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    for vec in vectors:
        _assert_parity(lean_bin, vec["input"], vec["id"])


def test_exhaustive_regime_matrix_lean_parity(lean_bin: Path) -> None:
    for ord_slug in ORDINANCES:
        for cat in OFFENCE_CATEGORIES:
            for d in ("2023-04-27", "2023-04-28"):
                for mode in PROSECUTION_MODES:
                    for wilful in (False, True):
                        _assert_parity(
                            lean_bin,
                            {
                                "ordinance": ord_slug,
                                "offence_category": cat,
                                "offence_date": d,
                                "prosecution_mode": mode,
                                "wilful_or_reckless": wilful,
                                "continuing_breach_days": 4 if cat == "suspension_notice" else 0,
                            },
                            f"{ord_slug}/{cat}/{d}/{mode}/{wilful}",
                        )


def test_cap282_and_month_clamping_lean_parity(lean_bin: Path) -> None:
    for sev in ACCIDENT_SEVERITIES:
        payload: dict[str, Any] = {
            "ordinance": "cap59_fiuo",
            "offence_category": "employer_general_duty",
            "offence_date": "2023-05-31",
            "prosecution_commenced_date": "2024-02-29",
            "accident_severity": sev,
        }
        if sev != "none":
            payload["accident_date"] = "2024-02-26"
            payload["notice_filed_date"] = "2024-03-04"
        _assert_parity(lean_bin, payload, f"cap282/{sev}")


def test_lean_cli_strict_rejection(lean_bin: Path) -> None:
    base = [
        "cap59-osh-penalties",
        "cap59_fiuo",
        "employer_general_duty",
        "2024-06-01",
        "summary",
        "false",
        "0",
        "-",
        "none",
        "-",
        "-",
    ]
    cases: list[tuple[str, list[str]]] = [
        ("leading_zero_01", [*base[:6], "01", *base[7:]]),
        ("leading_zero_00", [*base[:6], "00", *base[7:]]),
        ("whitespace_date", [*base[:3], " 2024-06-01", *base[4:]]),
        ("trailing_ws_date", [*base[:3], "2024-06-01 ", *base[4:]]),
        ("unicode_nbsp_date", [*base[:3], "2024-06-01\u00a0", *base[4:]]),
        ("invalid_cal_date", [*base[:3], "2024-02-30", *base[4:]]),
        ("negative_days", [*base[:6], "-1", *base[7:]]),
        ("neg_zero_days", [*base[:6], "-0", *base[7:]]),
        ("days_above_max", [*base[:6], "3651", *base[7:]]),
        ("bad_bool", [*base[:5], "yes", *base[6:]]),
        ("bad_ordinance", ["cap59-osh-penalties", "cap57_eo", *base[2:]]),
        ("pros_before_offence", [*base[:7], "2024-05-31", *base[8:]]),
        ("orphan_acc_date", [*base[:9], "2024-06-01", "-"]),
        ("orphan_filed_date", [*base[:10], "2024-06-01"]),
        ("filed_before_acc", [*base[:8], "fatal", "2024-06-10", "2024-06-09"]),
        ("wrong_arity", ["cap59-osh-penalties", "cap59_fiuo"]),
    ]
    for label, args in cases:
        _assert_lean_reject(lean_bin, args, label)
