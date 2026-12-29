"""Python-vs-Lean 4.36.0 differential parity for Cap. 201 POBO & AAN 2010."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap201_pobo_bribery_advantages import (
    ADVANTAGE_CATEGORIES,
    CAP201_LEAN_THEOREMS,
    OCCASION_TYPES,
    OFFENCE_SECTIONS,
    OFFEROR_RELATIONSHIPS,
    TOOL,
    TRIAL_MODES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap201_pobo_bribery_advantages.json"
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
    mode = payload["mode"]
    if mode == "offence_penalty":
        return [
            "cap201-pobo",
            "offence_penalty",
            payload["as_of_date"],
            payload["offence_section"],
            payload["trial_mode"],
            str(payload.get("advantage_value_cents", 0)),
        ]
    return [
        "cap201-pobo",
        "advantage_permission",
        payload["as_of_date"],
        payload["advantage_category"],
        payload["offeror_relationship"],
        payload.get("occasion_type", "other_occasion"),
        str(payload.get("advantage_value_cents", 0)),
        _b(bool(payload.get("is_solicited", False))),
        _b(bool(payload.get("private_capacity", True))),
        _b(bool(payload.get("has_official_dealings", False))),
        _b(bool(payload.get("is_subordinate", False))),
        _b(bool(payload.get("equal_public_terms", False))),
        str(payload.get("loan_repayment_days", 0)),
        _b(bool(payload.get("has_special_permission", False))),
        _b(bool(payload.get("corrupt_purpose_present", False))),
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
    assert py_res["lean_theorems"] == list(CAP201_LEAN_THEOREMS)
    assert py_res.get("lean_theorem_kinds")
    return py_res


def _assert_lean_reject(lean_bin: Path, args: list[str], label: str) -> None:
    proc = _run_lean(lean_bin, args)
    assert proc.returncode == 1, f"{label}: expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False, f"{label}: expected ok=false, got {body!r}"


def test_theorem_kinds_registered() -> None:
    assert len(CAP201_LEAN_THEOREMS) == 15
    for fq in CAP201_LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(fq) == GENERAL_PROPERTY, f"Expected {GENERAL_PROPERTY} for {fq}"


def test_all_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) == 16
    for vec in vectors:
        _assert_parity(lean_bin, vec["input"], vec["id"])


def test_matrix_boundary_parity(lean_bin: Path) -> None:
    for sec in OFFENCE_SECTIONS:
        for tm in TRIAL_MODES:
            for val in (0, 100000, 50000000):
                _assert_parity(
                    lean_bin,
                    {
                        "mode": "offence_penalty",
                        "as_of_date": "2026-06-01",
                        "offence_section": sec,
                        "trial_mode": tm,
                        "advantage_value_cents": val,
                    },
                    f"pen-{sec}-{tm}-{val}",
                )

    for as_of in ("2010-04-08", "2010-04-09"):
        for cat in ADVANTAGE_CATEGORIES:
            for rel in OFFEROR_RELATIONSHIPS:
                for occ in OCCASION_TYPES:
                    _assert_parity(
                        lean_bin,
                        {
                            "mode": "advantage_permission",
                            "as_of_date": as_of,
                            "advantage_category": cat,
                            "offeror_relationship": rel,
                            "occasion_type": occ,
                            "advantage_value_cents": 150001,
                            "is_solicited": False,
                            "private_capacity": True,
                            "has_official_dealings": False,
                            "is_subordinate": False,
                            "equal_public_terms": True,
                            "loan_repayment_days": 30,
                            "has_special_permission": False,
                            "corrupt_purpose_present": False,
                        },
                        f"adv-{as_of}-{cat}-{rel}-{occ}",
                    )

    for val in (24999, 25000, 25001, 49999, 50000, 50001, 149999, 150000, 150001, 299999, 300000, 300001):
        for days in (29, 30, 31):
            _assert_parity(
                lean_bin,
                {
                    "mode": "advantage_permission",
                    "as_of_date": "2026-06-01",
                    "advantage_category": "loan_of_money",
                    "offeror_relationship": "close_personal_friend",
                    "advantage_value_cents": val,
                    "is_solicited": True,
                    "loan_repayment_days": days,
                },
                f"loan-{val}-{days}",
            )


def test_strict_cli_rejects_malformed_inputs(lean_bin: Path) -> None:
    valid_pen = ["cap201-pobo", "offence_penalty", "2026-06-01", "s4", "indictment", "1000"]
    for label, idx, bad_val in [
        ("leading_ws_date", 2, " 2026-06-01"),
        ("trailing_ws_date", 2, "2026-06-01 "),
        ("nbsp_date", 2, "\u00a02026-06-01"),
        ("bad_date", 2, "2026-02-30"),
        ("bad_sec", 3, "s99"),
        ("bad_tm", 4, "appeal"),
        ("leading_zero_val", 5, "01000"),
        ("double_zero_val", 5, "00"),
        ("neg_zero_val", 5, "-0"),
        ("ws_val", 5, " 1000"),
    ]:
        args = list(valid_pen)
        args[idx] = bad_val
        _assert_lean_reject(lean_bin, args, f"pen-{label}")

    valid_adv = [
        "cap201-pobo",
        "advantage_permission",
        "2026-06-01",
        "gift",
        "close_personal_friend",
        "special_occasion",
        "1000",
        "false",
        "true",
        "false",
        "false",
        "false",
        "0",
        "false",
        "false",
    ]
    for label, idx, bad_val in [
        ("leading_zero_days", 12, "01"),
        ("double_zero_days", 12, "00"),
        ("neg_zero_days", 12, "-0"),
        ("days_over", 12, "3651"),
        ("bad_bool", 7, "True"),
        ("bad_cat", 3, "cash"),
        ("bad_rel", 4, "boss"),
        ("bad_occ", 5, "wedding"),
    ]:
        args = list(valid_adv)
        args[idx] = bad_val
        _assert_lean_reject(lean_bin, args, f"adv-{label}")

    _assert_lean_reject(lean_bin, valid_pen[:-1], "pen_too_few")
    _assert_lean_reject(lean_bin, [*valid_pen, "extra"], "pen_too_many")
    _assert_lean_reject(lean_bin, valid_adv[:-1], "adv_too_few")
    _assert_lean_reject(lean_bin, [*valid_adv, "extra"], "adv_too_many")
