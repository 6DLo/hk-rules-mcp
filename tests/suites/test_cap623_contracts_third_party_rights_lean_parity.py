"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap623-third-party-rights` binary."""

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
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap623_contracts_third_party_rights.json"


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
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules", "hk-rules.exe")
    for name in names:
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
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


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    return [
        "cap623-third-party-rights",
        _s(payload.get("mode")),
        _s(payload.get("contract_entered_date")),
        _s(payload.get("contract_class")),
        _s(payload.get("term_kind")),
        _s(payload.get("enforcement_target")),
        _b(payload.get("expressly_allows_enforcement")),
        _b(payload.get("purports_to_confer_benefit")),
        _s(payload.get("third_party_identified_by")),
        _b(payload.get("intent_rebutted_by_construction")),
        _b(payload.get("barred_by_other_term")),
        _b(payload.get("third_party_gave_consideration")),
        _b(payload.get("third_party_existed_at_formation")),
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
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary was not found under .lake/build/bin/")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            py_res = dict(execute_tool("hk_cap623_third_party_rights_eval", vec["input"]))
            py_res.pop("fact_provenance", None)
            py_res.pop("lean_theorem_kinds", None)
            proc = _run_lean(binary, vec["input"])
            assert proc.returncode == 0, f"{vec['id']} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"{vec['id']} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_exhaustive_cutoff_and_class_sweep() -> None:
    binary = _require_binary()
    dates = ("2015-12-31", "2016-01-01", "2018-07-29", "2018-07-30", "2026-06-01")
    cases: list[dict[str, Any]] = []
    for d in dates:
        if d >= "2018-07-30":
            cases.append(
                {
                    "mode": "exclusion_schedule_check",
                    "contract_entered_date": d,
                    "contract_class": "ofc_instrument_cap571_s112l",
                }
            )
        cases.append(
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": d,
                "contract_class": "sea_carriage_cap440",
                "term_kind": "exclusion_or_limitation",
            }
        )
        cases.append(
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": d,
                "contract_class": "employment_contract",
                "enforcement_target": "employer",
            }
        )
    # Enforceability parity on OFC on/after 2018-07-30 (excluded under s. 3(2)(h))
    cases.append(
        {
            "mode": "enforceability_eval",
            "contract_entered_date": "2018-07-30",
            "contract_class": "ofc_instrument_cap571_s112l",
            "term_kind": "positive_benefit",
            "expressly_allows_enforcement": True,
            "purports_to_confer_benefit": True,
            "third_party_identified_by": "name",
            "intent_rebutted_by_construction": False,
            "barred_by_other_term": False,
            "third_party_gave_consideration": True,
            "third_party_existed_at_formation": True,
        }
    )
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            py_res = dict(execute_tool("hk_cap623_third_party_rights_eval", payload))
            py_res.pop("fact_provenance", None)
            py_res.pop("lean_theorem_kinds", None)
            proc = _run_lean(binary, payload)
            assert proc.returncode == 0, f"case {idx} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"case {idx} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_bad_inputs() -> None:
    binary = _require_binary()
    bad_payloads: list[dict[str, Any]] = [
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": " 2026-06-01",
            "contract_class": "general_commercial",
        },
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2026-06-01",
            "contract_class": "employment_contract",
        },
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2026-06-01",
            "contract_class": "land_covenant",
            "enforcement_target": "employee",
        },
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2026-06-01",
            "contract_class": "sea_carriage_cap440",
        },
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2026-06-01",
            "contract_class": "general_commercial",
            "expressly_allows_enforcement": True,
        },
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2018-07-29",
            "contract_class": "ofc_instrument_cap571_s112l",
        },
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2015-12-31",
            "contract_class": "ofc_instrument_cap571_s112l",
        },
    ]
    for payload in bad_payloads:
        proc = _run_lean(binary, payload)
        assert proc.returncode != 0, f"Expected Lean CLI rejection for {payload}, got 0: {proc.stdout}"
