"""Python-vs-Lean 4.36.0 differential parity for Cap. 571 market misconduct, s. 307B & s. 170."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap571_market_misconduct_inside_info import (
    CAP571_MM_LEAN_THEOREMS,
    CONVICTION_MODES,
    OFFENCE_TYPES,
    PRIOR_PROCEEDINGS,
    RESPONDENT_ROLES,
    S170_EXEMPTIONS,
    SAFE_HARBOUR_CLAIMS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap571_market_misconduct_inside_info.json"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds", "notes"}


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


def _payload_to_cli_args(p: dict[str, Any]) -> list[str]:
    return [
        "cap571-market-misconduct",
        p["mode"],
        p["event_date"],
        p.get("offence_type", "-"),
        p.get("prior_proceeding", "-"),
        p.get("conviction_mode", "-"),
        str(p["estimated_gain_or_loss_avoided_cents"])
        if "estimated_gain_or_loss_avoided_cents" in p
        else "-",
        _b(p["is_inside_information"]) if "is_inside_information" in p else "-",
        p.get("safe_harbour_claim", "-"),
        _b(p["reasonable_precautions_taken"]) if "reasonable_precautions_taken" in p else "-",
        _b(p["confidentiality_preserved"]) if "confidentiality_preserved" in p else "-",
        _b(p["sfc_waiver_granted"]) if "sfc_waiver_granted" in p else "-",
        p.get("respondent_role", "-"),
        _b(p["on_recognized_stock_market"]) if "on_recognized_stock_market" in p else "-",
        _b(p["has_presently_exercisable_right"]) if "has_presently_exercisable_right" in p else "-",
        p.get("s170_exemption_claim", "-"),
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


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str) -> None:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"{label}: Lean rc={proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    py_cmp = _strip_python_only(py_res)
    lean_cmp = _strip_python_only(lean_res)
    assert lean_cmp == py_cmp, f"{label}: mismatch\nLean:   {lean_cmp}\nPython: {py_cmp}"
    assert py_res["verification_tier"] == "tier3_lean4_proved"
    assert py_res["lean_theorems"] == list(CAP571_MM_LEAN_THEOREMS)


def _assert_lean_reject(lean_bin: Path, args: list[str], label: str) -> None:
    proc = _run_lean(lean_bin, args)
    assert proc.returncode == 1, f"{label}: expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False, f"{label}: expected ok=false, got {body!r}"


def test_theorem_kinds_registered() -> None:
    assert len(CAP571_MM_LEAN_THEOREMS) == 17
    for fq in CAP571_MM_LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(fq) == GENERAL_PROPERTY, f"Expected {GENERAL_PROPERTY} for {fq}"


def test_all_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) == 20
    for vec in vectors:
        _assert_parity(lean_bin, vec["input"], vec["id"])


def test_dual_track_matrix_parity(lean_bin: Path) -> None:
    for d in ("2003-03-31", "2003-04-01", "2015-07-09", "2015-07-10"):
        for off in OFFENCE_TYPES:
            for prior in PRIOR_PROCEEDINGS:
                for conv in CONVICTION_MODES:
                    _assert_parity(
                        lean_bin,
                        {
                            "mode": "dual_track_misconduct",
                            "event_date": d,
                            "offence_type": off,
                            "prior_proceeding": prior,
                            "conviction_mode": conv,
                            "estimated_gain_or_loss_avoided_cents": 987654,
                        },
                        f"dual-{d}-{off}-{prior}-{conv}",
                    )


def test_part_xiva_matrix_parity(lean_bin: Path) -> None:
    for d in ("2012-12-31", "2013-01-01"):
        for sh in SAFE_HARBOUR_CLAIMS:
            for role in RESPONDENT_ROLES:
                _assert_parity(
                    lean_bin,
                    {
                        "mode": "inside_info_part_xiva",
                        "event_date": d,
                        "is_inside_information": True,
                        "safe_harbour_claim": sh,
                        "reasonable_precautions_taken": True,
                        "confidentiality_preserved": (sh not in ("trade_secret_s307d_2c_ii", "sfc_waiver_s307e")),
                        "sfc_waiver_granted": (role == "director"),
                        "respondent_role": role,
                    },
                    f"xiva-{d}-{sh}-{role}",
                )
    for prec in (False, True):
        for conf in (False, True):
            for grant in (False, True):
                _assert_parity(
                    lean_bin,
                    {
                        "mode": "inside_info_part_xiva",
                        "event_date": "2026-06-20",
                        "is_inside_information": True,
                        "safe_harbour_claim": "sfc_waiver_s307e",
                        "reasonable_precautions_taken": prec,
                        "confidentiality_preserved": conf,
                        "sfc_waiver_granted": grant,
                        "respondent_role": "listed_corporation",
                    },
                    f"xiva-waiver-{prec}-{conf}-{grant}",
                )


def test_s170_matrix_parity(lean_bin: Path) -> None:
    for d in ("2003-03-31", "2003-04-01"):
        for on_mkt in (False, True):
            for has_right in (False, True):
                for ex in S170_EXEMPTIONS:
                    _assert_parity(
                        lean_bin,
                        {
                            "mode": "short_selling_s170",
                            "event_date": d,
                            "on_recognized_stock_market": on_mkt,
                            "has_presently_exercisable_right": has_right,
                            "s170_exemption_claim": ex,
                        },
                        f"s170-{d}-{on_mkt}-{has_right}-{ex}",
                    )


@pytest.mark.parametrize(
    ("label", "args"),
    [
        ("leading_zero_01", ["cap571-market-misconduct", "dual_track_misconduct", "2026-06-01", "insider_dealing", "-", "-", "01", "-", "-", "-", "-", "-", "-", "-", "-", "-"]),
        ("leading_zero_00", ["cap571-market-misconduct", "dual_track_misconduct", "2026-06-01", "insider_dealing", "-", "-", "00", "-", "-", "-", "-", "-", "-", "-", "-", "-"]),
        ("negative_gain", ["cap571-market-misconduct", "dual_track_misconduct", "2026-06-01", "insider_dealing", "-", "-", "-1", "-", "-", "-", "-", "-", "-", "-", "-", "-"]),
        ("whitespace_lead", ["cap571-market-misconduct", "dual_track_misconduct", " 2026-06-01", "insider_dealing", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-"]),
        ("whitespace_trail", ["cap571-market-misconduct", "dual_track_misconduct", "2026-06-01 ", "insider_dealing", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-"]),
        ("unicode_nbsp", ["cap571-market-misconduct", "dual_track_misconduct", "\u00a02026-06-01", "insider_dealing", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-"]),
        ("invalid_date", ["cap571-market-misconduct", "dual_track_misconduct", "2026-02-30", "insider_dealing", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-"]),
        ("missing_offence", ["cap571-market-misconduct", "dual_track_misconduct", "2026-06-01", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-"]),
        ("cross_mode_arg", ["cap571-market-misconduct", "short_selling_s170", "2026-06-01", "insider_dealing", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-"]),
        ("wrong_arity", ["cap571-market-misconduct", "short_selling_s170", "2026-06-01"]),
    ],
)
def test_lean_cli_strict_rejections(lean_bin: Path, label: str, args: list[str]) -> None:
    _assert_lean_reject(lean_bin, args, label)
