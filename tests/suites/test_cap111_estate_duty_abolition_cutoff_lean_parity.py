"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap111-estate-duty`."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap111_estate_duty_abolition_cutoff.json"
TOOL_NAME = "hk_cap111_estate_duty_eval"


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
    if mode == "estate_duty_eval":
        return [
            "cap111-estate-duty",
            mode,
            _s(payload.get("date_of_death")),
            _s(payload.get("affidavit_delivered_date")),
            _s(payload.get("principal_value_cents")),
            _b(payload.get("foreign_grant_obtained")),
            _s(payload.get("property_kind")),
        ]
    if mode == "interest_check":
        return [
            "cap111-estate-duty",
            mode,
            _s(payload.get("date_of_death")),
            _s(payload.get("payment_date")),
            _s(payload.get("unpaid_duty_cents")),
            _b(payload.get("foreign_grant_obtained")),
            _s(payload.get("property_kind")),
        ]
    return [
        "cap111-estate-duty",
        mode,
        _s(payload.get("first_death_date")),
        _s(payload.get("second_death_date")),
        _s(payload.get("second_death_property_duty_cents")),
        _b(payload.get("foreign_grant_obtained")),
        _s(payload.get("property_kind")),
    ]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            py_res = dict(execute_tool(TOOL_NAME, vec["input"]))
            py_res.pop("fact_provenance", None)
            py_res.pop("lean_theorem_kinds", None)
            proc = _run_lean(binary, _to_cli_args(vec["input"]))
            assert proc.returncode == 0, f"{vec['id']} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"{vec['id']} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_sweep_boundaries_and_leap_years() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = []
    for dod in ("1915-12-31", "1916-01-01", "1996-03-31", "1996-04-01", "1997-04-01", "1998-04-01", "2005-07-14", "2005-07-15", "2006-02-10", "2006-02-11"):
        for val in (0, 650_000_000, 750_000_000, 750_000_001, 750_009_999, 750_010_000, 800_000_000, 950_000_000, 1_111_764_705, 1_111_764_706):
            cases.append({"mode": "estate_duty_eval", "date_of_death": dod, "principal_value_cents": val})

    # Pre-1996 affidavit deadline parity & Part 25 s. 16(1) doubling parity
    cases.append(
        {
            "mode": "estate_duty_eval",
            "date_of_death": "1916-01-01",
            "principal_value_cents": 800_000_000,
            "affidavit_delivered_date": "1917-01-02",
            "foreign_grant_obtained": False,
        }
    )
    cases.append(
        {
            "mode": "estate_duty_eval",
            "date_of_death": "2005-07-20",
            "principal_value_cents": 2_000_000_000,
            "affidavit_delivered_date": "2006-07-21",
            "foreign_grant_obtained": False,
        }
    )

    # Leap-year, pre-1916, pre-1996 & month-clamp interest parity
    for dod, pay in (
        ("1915-12-31", "1916-06-01"),
        ("1995-06-01", "1996-06-01"),
        ("1999-08-31", "2000-02-29"),
        ("1999-08-31", "2000-03-01"),
        ("2003-08-31", "2004-02-28"),
        ("2003-08-31", "2004-02-29"),
        ("2004-08-31", "2005-03-10"),
        ("2005-07-15", "2006-02-15"),
        ("2006-02-11", "2006-09-01"),
    ):
        cases.append({"mode": "interest_check", "date_of_death": dod, "payment_date": pay, "unpaid_duty_cents": 12_345_678})

    # Pre-1916 first death QSR parity
    cases.append(
        {
            "mode": "quick_succession_relief",
            "first_death_date": "1915-12-31",
            "second_death_date": "1916-06-01",
            "property_kind": "leasehold_property",
            "second_death_property_duty_cents": 9_876_543,
        }
    )

    # Quick succession relief exact year boundaries & leap year Feb 29
    for d2 in ("2001-02-28", "2001-03-01", "2002-02-28", "2003-02-28", "2004-02-29", "2005-02-28", "2005-03-01", "2006-02-11"):
        for pk in ("leasehold_property", "unincorporated_business", "company_shares_or_other"):
            cases.append(
                {
                    "mode": "quick_succession_relief",
                    "first_death_date": "2000-02-29",
                    "second_death_date": d2,
                    "property_kind": pk,
                    "second_death_property_duty_cents": 9_876_543,
                }
            )

    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            py_res = dict(execute_tool(TOOL_NAME, payload))
            py_res.pop("fact_provenance", None)
            py_res.pop("lean_theorem_kinds", None)
            proc = _run_lean(binary, _to_cli_args(payload))
            assert proc.returncode == 0, f"case {idx} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"case {idx} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_bad_inputs_with_json_error() -> None:
    binary = _require_binary()
    bad_arg_lists: list[list[str]] = [
        ["cap111-estate-duty", "unknown_mode", "2006-02-11", "", "0", "", ""],
        ["cap111-estate-duty", "estate_duty_eval", " 2006-02-11", "", "0", "", ""],
        ["cap111-estate-duty", "estate_duty_eval", "2006-02-11 ", "", "0", "", ""],
        ["cap111-estate-duty", "estate_duty_eval", "2001-02-29", "", "0", "", ""],
        ["cap111-estate-duty", "estate_duty_eval", "2006-02-11", "", "-1", "", ""],
        ["cap111-estate-duty", "estate_duty_eval", "2005-01-01", "2005-06-01", "100", "", ""],
        ["cap111-estate-duty", "estate_duty_eval", "2005-01-01", "2004-12-31", "100", "false", ""],
        ["cap111-estate-duty", "estate_duty_eval", "2005-01-01", "", "100", "", "leasehold_property"],
        ["cap111-estate-duty", "interest_check", "2005-01-01", "2004-12-31", "100", "", ""],
        ["cap111-estate-duty", "interest_check", "2005-01-01", "2005-06-01", "100", "false", ""],
        ["cap111-estate-duty", "quick_succession_relief", "2002-01-01", "2001-12-31", "100", "", "leasehold_property"],
        ["cap111-estate-duty", "quick_succession_relief", "2001-01-01", "2002-01-01", "100", "", "shares"],
        ["cap111-estate-duty", "too_few_args"],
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
