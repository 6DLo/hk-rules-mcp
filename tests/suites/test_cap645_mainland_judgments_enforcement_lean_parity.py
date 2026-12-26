"""Python-vs-Lean 4.36.0 differential parity for Cap. 645 Mainland Judgments Enforcement."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap645_mainland_judgments_enforcement import (
    CAP645_LEAN_THEOREMS,
    MATTER_CATEGORIES,
    RELIEF_TYPES,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap645_mainland_judgments_enforcement.json"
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
        "cap645-mainland-judgments",
        payload["judgment_date"],
        payload["default_or_effective_date"],
        payload["application_date"],
        payload["matter_category"],
        payload["relief_type"],
        _b(bool(payload.get("exclusive_jurisdiction_agreement", False))),
        payload.get("exclusive_agreement_date", "-"),
        str(payload.get("compensatory_amount_cents", 0)),
        str(payload.get("punitive_amount_cents", 0)),
        _b(bool(payload.get("is_ip_tort_statutory_punitive", False))),
        payload.get("notice_served_date", "-"),
        str(payload["setting_aside_period_days"]) if "setting_aside_period_days" in payload else "-",
        payload.get("as_of_date", "-"),
        _b(bool(payload.get("setting_aside_application_pending", False))),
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
    assert py_res["lean_theorems"] == list(CAP645_LEAN_THEOREMS)
    assert py_res.get("lean_theorem_kinds")
    return py_res


def _assert_lean_reject(lean_bin: Path, args: list[str], label: str) -> None:
    proc = _run_lean(lean_bin, args)
    assert proc.returncode == 1, f"{label}: expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False, f"{label}: expected ok=false, got {body!r}"


def test_theorem_kinds_registered() -> None:
    assert len(CAP645_LEAN_THEOREMS) == 17
    for fq in CAP645_LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(fq) == GENERAL_PROPERTY, f"Expected {GENERAL_PROPERTY} for {fq}"


def test_all_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) == 15
    for vec in vectors:
        _assert_parity(lean_bin, vec["input"], vec["id"])


def test_matrix_boundary_parity(lean_bin: Path) -> None:
    for jd in ("2024-01-28", "2024-01-29", "2024-01-30"):
        for rel in RELIEF_TYPES:
            for excl in (False, True):
                for ip_pun in (False, True):
                    _assert_parity(
                        lean_bin,
                        {
                            "judgment_date": jd,
                            "default_or_effective_date": jd,
                            "application_date": "2024-03-01",
                            "matter_category": "general_civil_commercial",
                            "relief_type": rel,
                            "exclusive_jurisdiction_agreement": excl,
                            "compensatory_amount_cents": 123456,
                            "punitive_amount_cents": 7890,
                            "is_ip_tort_statutory_punitive": ip_pun,
                        },
                        f"matrix-{jd}-{rel}-{excl}-{ip_pun}",
                    )

    # s. 5(1)(j) transitional agreement date matrix
    for agr_date in ("2024-01-28", "2024-01-29", "2024-01-30"):
        for rel in RELIEF_TYPES:
            _assert_parity(
                lean_bin,
                {
                    "judgment_date": "2024-05-01",
                    "default_or_effective_date": "2024-05-01",
                    "application_date": "2024-06-01",
                    "matter_category": "ip_tort_or_contract_damages",
                    "relief_type": rel,
                    "exclusive_jurisdiction_agreement": True,
                    "exclusive_agreement_date": agr_date,
                    "compensatory_amount_cents": 50000,
                    "punitive_amount_cents": 10000,
                    "is_ip_tort_statutory_punitive": True,
                },
                f"s51j-{agr_date}-{rel}",
            )

    for cat in MATTER_CATEGORIES:
        _assert_parity(
            lean_bin,
            {
                "judgment_date": "2024-06-01",
                "default_or_effective_date": "2024-06-01",
                "application_date": "2024-07-01",
                "matter_category": cat,
                "relief_type": "monetary",
                "compensatory_amount_cents": 50000,
                "punitive_amount_cents": 10000,
                "is_ip_tort_statutory_punitive": True,
            },
            f"cat-{cat}",
        )

    for def_day, dl in (("2024-02-29", date(2026, 2, 28)), ("2024-06-15", date(2026, 6, 15))):
        for delta in (-1, 0, 1):
            _assert_parity(
                lean_bin,
                {
                    "judgment_date": def_day,
                    "default_or_effective_date": def_day,
                    "application_date": (dl + timedelta(days=delta)).isoformat(),
                    "matter_category": "general_civil_commercial",
                    "relief_type": "monetary",
                    "notice_served_date": "2026-07-01",
                    "setting_aside_period_days": 14,
                    "as_of_date": "2026-07-16",
                    "setting_aside_application_pending": False,
                },
                f"dl-{def_day}-{delta}",
            )


def test_strict_cli_rejects_malformed_inputs(lean_bin: Path) -> None:
    valid = [
        "cap645-mainland-judgments",
        "2024-06-01",
        "2024-06-01",
        "2024-07-01",
        "general_civil_commercial",
        "monetary",
        "false",
        "-",
        "1000",
        "0",
        "false",
        "-",
        "-",
        "-",
        "false",
    ]
    bad_cases = [
        ("leading_zero_comp", 8, "01000"),
        ("neg_zero_comp", 8, "-0"),
        ("whitespace_comp", 8, " 1000"),
        ("trailing_ws_comp", 8, "1000 "),
        ("leading_zero_days", 12, "014"),
        ("neg_zero_pun", 9, "-0"),
        ("leading_ws_date", 1, " 2024-06-01"),
        ("trailing_ws_date", 1, "2024-06-01 "),
        ("trailing_ws_def_date", 2, "2024-06-01 "),
        ("leading_ws_app_date", 3, " 2024-07-01"),
        ("bad_date", 1, "2024-02-30"),
        ("bad_bool", 6, "True"),
        ("bad_cat", 4, "not_a_cat"),
        ("bad_relief", 5, "injunction"),
        ("excl_date_without_flag", 7, "2023-12-01"),
        ("def_before_jd", 2, "2024-05-31"),
        ("app_before_def", 3, "2024-05-31"),
        ("orphan_as_of_date", 13, "2024-07-10"),
        ("days_zero", 12, "0"),
        ("days_over", 12, "366"),
    ]
    for label, idx, bad_val in bad_cases:
        args = list(valid)
        args[idx] = bad_val
        _assert_lean_reject(lean_bin, args, label)
    _assert_lean_reject(lean_bin, valid[:-1], "too_few_args")
    _assert_lean_reject(lean_bin, [*valid, "extra"], "too_many_args")
