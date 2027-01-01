"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap622-dq-books` binary."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap622_directors_disqualification_books.json"


def _find_lean_binary() -> Path | None:
    for name in ("hk-rules", "hk-rules.exe"):
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if candidate.is_file():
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
    dates = payload.get("default_dates")
    dates_str = ",".join(dates) if isinstance(dates, list) else ""
    return [
        "cap622-dq-books",
        _s(payload.get("mode")),
        _s(payload.get("governing_date")),
        _s(payload.get("disqualification_ground")),
        _s(payload.get("court_tier")),
        _s(payload.get("proposed_period_months")),
        _s(payload.get("winding_up_commencement_date")),
        _s(payload.get("application_date")),
        _b(payload.get("court_leave_granted")),
        dates_str,
        _s(payload.get("prosecution_mode")),
        _b(payload.get("acting_without_leave")),
        _s(payload.get("relevant_debts_cents")),
        _s(payload.get("records_obligation")),
        _s(payload.get("fy_end_date")),
        _s(payload.get("disposal_date")),
        _s(payload.get("months_between_hk_returns")),
        _b(payload.get("records_kept_compliant")),
        _b(payload.get("wilful_default")),
        _b(payload.get("competent_person_defence")),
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
            py_res = dict(execute_tool("hk_cap622_directors_dq_books_eval", vec["input"]))
            py_res.pop("fact_provenance", None)
            py_res.pop("lean_theorem_kinds", None)
            proc = _run_lean(binary, vec["input"])
            assert proc.returncode == 0, f"{vec['id']} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"{vec['id']} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_cliffs() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = [
        # s. 168H 12m floor & 180m ceiling
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168h_unfit_insolvent",
            "proposed_period_months": 12,
        },
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168h_unfit_insolvent",
            "proposed_period_months": 181,
        },
        # s. 168I(2)(a) exact inclusive 4-year boundary (2021-06-01 -> 2025-05-31)
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168h_unfit_insolvent",
            "winding_up_commencement_date": "2021-06-01",
            "application_date": "2025-05-31",
            "court_leave_granted": False,
        },
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168h_unfit_insolvent",
            "winding_up_commencement_date": "2021-06-01",
            "application_date": "2025-06-01",
            "court_leave_granted": False,
        },
        # s. 168F empty list & leap-year lookback
        {
            "mode": "persistent_default_trigger",
            "governing_date": "2024-02-29",
            "default_dates": [],
        },
        {
            "mode": "persistent_default_trigger",
            "governing_date": "2024-02-29",
            "default_dates": ["2019-02-28", "2019-03-01", "2021-03-01", "2024-02-29"],
        },
        # s. 374 6m vs 7m
        {
            "mode": "accounting_records",
            "governing_date": "2026-06-01",
            "records_obligation": "s374_location_overseas",
            "months_between_hk_returns": 6,
            "wilful_default": False,
        },
        # s. 377 leap-year retention end + info-only query
        {
            "mode": "accounting_records",
            "governing_date": "2027-06-01",
            "records_obligation": "s377_preservation_7y",
            "fy_end_date": "2020-02-29",
            "disposal_date": "2027-02-28",
            "wilful_default": False,
        },
        {
            "mode": "accounting_records",
            "governing_date": "2026-06-01",
            "records_obligation": "s377_preservation_7y",
            "fy_end_date": "2025-03-31",
            "wilful_default": True,
        },
        # s. 373 wilful vs non-wilful
        {
            "mode": "accounting_records",
            "governing_date": "2026-06-01",
            "records_obligation": "s373_keep_records",
            "records_kept_compliant": False,
            "wilful_default": False,
            "competent_person_defence": True,
        },
    ]
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            py_res = dict(execute_tool("hk_cap622_directors_dq_books_eval", payload))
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
        # Leading whitespace in ISO date
        {
            "mode": "disqualification_ceiling",
            "governing_date": " 2026-06-01",
            "disqualification_ground": "s168g_fraud_winding_up",
        },
        # Trailing newline in ISO date
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01\n",
            "disqualification_ground": "s168g_fraud_winding_up",
        },
        # winding_up_commencement_date after governing_date
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168h_unfit_insolvent",
            "winding_up_commencement_date": "2026-06-02",
        },
        # application_date after governing_date
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168h_unfit_insolvent",
            "winding_up_commencement_date": "2024-06-01",
            "application_date": "2026-06-02",
        },
        # Trailing whitespace in ISO date
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01 ",
            "disqualification_ground": "s168g_fraud_winding_up",
        },
        # Invalid calendar date
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2025-02-29",
            "disqualification_ground": "s168g_fraud_winding_up",
        },
        # Leading zero on multi-digit integer
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168g_fraud_winding_up",
            "proposed_period_months": "060",
        },
        # Whitespace around integer
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168g_fraud_winding_up",
            "proposed_period_months": " 60",
        },
        # Pre-2014-03-03 cutoff
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2014-03-02",
            "disqualification_ground": "s168g_fraud_winding_up",
        },
        # Cross-mode unused slot rejected by Lean CLI
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168g_fraud_winding_up",
            "wilful_default": True,
        },
        {
            "mode": "persistent_default_trigger",
            "governing_date": "2026-06-01",
            "default_dates": [],
            "court_tier": "magistrate",
        },
        # Cross-obligation unused slot rejected by Lean CLI
        {
            "mode": "accounting_records",
            "governing_date": "2026-06-01",
            "records_obligation": "s373_keep_records",
            "records_kept_compliant": True,
            "wilful_default": False,
            "months_between_hk_returns": 6,
        },
    ]
    for idx, payload in enumerate(bad_payloads):
        proc = _run_lean(binary, payload)
        assert proc.returncode != 0, f"Expected non-zero exit for bad case {idx}: {proc.stdout}"
        parsed = json.loads(proc.stdout)
        assert parsed["ok"] is False

    # Wrong arity
    arity_proc = subprocess.run(
        [str(binary), "cap622-dq-books", "only_one"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert arity_proc.returncode != 0
