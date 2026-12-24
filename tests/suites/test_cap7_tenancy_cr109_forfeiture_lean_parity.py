"""Python-vs-Lean 4.36.0 differential parity for `hk_tenancy_cr109_eval` (#176)."""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap7_tenancy_cr109_forfeiture import LEAN_THEOREMS, TOOL

REPO_ROOT = Path(__file__).resolve().parents[2]
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds", "notes"}


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        binary = Path(override)
    else:
        name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
        binary = REPO_ROOT / ".lake" / "build" / "bin" / name
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _fmt_opt(val: Any) -> str:
    if val is None:
        return "none"
    if isinstance(val, bool):
        return "1" if val else "0"
    return str(val)


def _run_lean(binary: Path, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    args = [
        str(payload["tenancy_regime"]),
        str(payload["agreement_date"]),
        str(payload["term_commencement_date"]),
        str(payload["claim_amount_cents"]),
        _fmt_opt(payload.get("notice_lodgement_date")),
        _fmt_opt(payload.get("evaluation_date")),
        _fmt_opt(payload.get("notice_endorsed", False)),
        str(payload.get("rent_overdue_days", 0)),
        _fmt_opt(payload.get("has_express_forfeiture_clause", False)),
        _fmt_opt(payload.get("seeks_possession_or_forfeiture", False)),
        _fmt_opt(payload.get("first_forfeiture_relief_claimed", False)),
        _fmt_opt(payload.get("has_reasonable_excuse_for_late_ar2", False)),
    ]
    proc = subprocess.run(
        [str(binary), "cap7-cr109", *args],
        check=False,
        encoding="utf-8",
        capture_output=True,
        timeout=15,
    )
    return proc.returncode, json.loads(proc.stdout)


def _check_parity(binary: Path, payload: dict[str, Any]) -> None:
    py = execute_tool(TOOL, payload)
    assert py["ok"] is True
    code, lean = _run_lean(binary, payload)
    assert code == 0, (payload, lean)
    py_cmp = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
    assert py_cmp == lean, (payload, py_cmp, lean)


def test_all_exported_theorems_are_general_properties() -> None:
    assert len(LEAN_THEOREMS) == 13
    for name in LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(name) == GENERAL_PROPERTY, name


def test_boundary_cliffs_parity(lean_bin: Path) -> None:
    cases = [
        {
            "tenancy_regime": "part_iv_domestic",
            "agreement_date": "2025-01-31",
            "term_commencement_date": "2025-03-01",
            "claim_amount_cents": 7_500_000,
            "notice_lodgement_date": "2025-02-28",
            "notice_endorsed": True,
            "rent_overdue_days": 14,
        },
        {
            "tenancy_regime": "part_iv_domestic",
            "agreement_date": "2025-01-31",
            "term_commencement_date": "2025-03-01",
            "claim_amount_cents": 7_500_001,
            "notice_lodgement_date": "2025-03-01",
            "notice_endorsed": False,
            "rent_overdue_days": 15,
        },
        {
            "tenancy_regime": "part_iv_domestic",
            "agreement_date": "2024-01-31",
            "term_commencement_date": "2024-02-01",
            "claim_amount_cents": 300_000_000,
            "evaluation_date": "2024-02-29",
            "notice_endorsed": False,
            "rent_overdue_days": 15,
            "seeks_possession_or_forfeiture": True,
        },
        {
            "tenancy_regime": "part_iv_domestic",
            "agreement_date": "2024-01-31",
            "term_commencement_date": "2024-02-01",
            "claim_amount_cents": 300_000_001,
            "evaluation_date": "2024-03-01",
            "notice_endorsed": False,
            "rent_overdue_days": 0,
        },
        {
            "tenancy_regime": "part_iv_domestic",
            "agreement_date": "2002-12-26",
            "term_commencement_date": "2002-12-26",
            "claim_amount_cents": 1_000_000,
            "rent_overdue_days": 30,
        },
        {
            "tenancy_regime": "part_iv_domestic",
            "agreement_date": "2002-12-27",
            "term_commencement_date": "2002-12-27",
            "claim_amount_cents": 1_000_000,
            "rent_overdue_days": 15,
            "first_forfeiture_relief_claimed": True,
        },
        {
            "tenancy_regime": "part_iva_sdu",
            "agreement_date": "2022-01-10",
            "term_commencement_date": "2022-01-22",
            "claim_amount_cents": 500_000,
            "notice_lodgement_date": "2022-03-23",
            "notice_endorsed": True,
        },
        {
            "tenancy_regime": "part_iva_sdu",
            "agreement_date": "2026-01-01",
            "term_commencement_date": "2026-02-10",
            "claim_amount_cents": 500_000,
            "evaluation_date": "2026-04-12",
            "has_reasonable_excuse_for_late_ar2": False,
        },
        {
            "tenancy_regime": "part_iva_sdu",
            "agreement_date": "2026-01-01",
            "term_commencement_date": "2026-02-10",
            "claim_amount_cents": 500_000,
            "evaluation_date": "2026-04-12",
            "has_reasonable_excuse_for_late_ar2": True,
        },
    ]
    for case in cases:
        _check_parity(lean_bin, case)


def test_randomized_parity(lean_bin: Path) -> None:
    rng = random.Random(176_007)
    for _ in range(40):
        regime = rng.choice(["part_iv_domestic", "part_iva_sdu"])
        if regime == "part_iv_domestic":
            ag = dt.date(1999, 1, 1) + dt.timedelta(days=rng.randint(0, 10_000))
            tc = ag + dt.timedelta(days=rng.randint(-30, 90))
            anchor = ag
        else:
            tc = dt.date(2022, 1, 22) + dt.timedelta(days=rng.randint(0, 1_800))
            ag = tc - dt.timedelta(days=rng.randint(0, 45))
            anchor = tc
        claim = rng.choice([0, 7_499_999, 7_500_000, 7_500_001, 300_000_000, 300_000_001, rng.randint(10_000, 500_000_000)])
        payload: dict[str, Any] = {
            "tenancy_regime": regime,
            "agreement_date": ag.isoformat(),
            "term_commencement_date": tc.isoformat(),
            "claim_amount_cents": claim,
            "rent_overdue_days": rng.choice([0, 1, 14, 15, 16, 30, rng.randint(0, 120)]),
            "has_express_forfeiture_clause": rng.choice([False, True]),
            "seeks_possession_or_forfeiture": rng.choice([False, True]),
            "first_forfeiture_relief_claimed": rng.choice([False, True]),
            "has_reasonable_excuse_for_late_ar2": rng.choice([False, True]),
        }
        mode = rng.choice(["lodged", "eval", "none"])
        if mode == "lodged":
            ld = anchor + dt.timedelta(days=rng.randint(0, 120))
            payload["notice_lodgement_date"] = ld.isoformat()
            payload["notice_endorsed"] = rng.choice([False, True])
        elif mode == "eval":
            ed = anchor + dt.timedelta(days=rng.randint(0, 120))
            payload["evaluation_date"] = ed.isoformat()
        _check_parity(lean_bin, payload)


def test_invalid_cli_inputs_parity(lean_bin: Path) -> None:
    bad_cases = [
        {"tenancy_regime": "bad", "agreement_date": "2025-01-01", "term_commencement_date": "2025-01-01", "claim_amount_cents": 0},
        {"tenancy_regime": "part_iv_domestic", "agreement_date": "1899-12-31", "term_commencement_date": "2025-01-01", "claim_amount_cents": 0},
        {"tenancy_regime": "part_iv_domestic", "agreement_date": "2025-02-29", "term_commencement_date": "2025-03-01", "claim_amount_cents": 0},
        {"tenancy_regime": "part_iv_domestic", "agreement_date": "2025-01-01", "term_commencement_date": "2025-01-01", "claim_amount_cents": -1},
        {"tenancy_regime": "part_iv_domestic", "agreement_date": "2025-01-01", "term_commencement_date": "2025-01-01", "claim_amount_cents": 1_000_000_000_001},
        {"tenancy_regime": "part_iv_domestic", "agreement_date": "2025-01-01", "term_commencement_date": "2025-01-01", "claim_amount_cents": 0, "rent_overdue_days": 36_501},
        {"tenancy_regime": "part_iv_domestic", "agreement_date": "2025-01-01", "term_commencement_date": "2025-01-01", "claim_amount_cents": 0, "notice_endorsed": True},
        {"tenancy_regime": "part_iv_domestic", "agreement_date": "2025-02-01", "term_commencement_date": "2025-02-01", "claim_amount_cents": 0, "notice_lodgement_date": "2025-01-31"},
        {"tenancy_regime": "part_iv_domestic", "agreement_date": "2025-02-01", "term_commencement_date": "2025-02-01", "claim_amount_cents": 0, "evaluation_date": "2025-01-31"},
        {"tenancy_regime": "part_iva_sdu", "agreement_date": "2022-01-01", "term_commencement_date": "2022-01-21", "claim_amount_cents": 0},
        {"tenancy_regime": "part_iva_sdu", "agreement_date": "2022-01-01", "term_commencement_date": "2022-02-01", "claim_amount_cents": 0, "notice_lodgement_date": "2022-01-31"},
        {"tenancy_regime": "part_iva_sdu", "agreement_date": "2022-01-01", "term_commencement_date": "2022-02-01", "claim_amount_cents": 0, "evaluation_date": "2022-01-31"},
    ]
    for bad in bad_cases:
        with pytest.raises(ValueError):
            execute_tool(TOOL, bad)
        code, lean = _run_lean(lean_bin, bad)
        assert code == 1 and lean["ok"] is False, (bad, code, lean)
