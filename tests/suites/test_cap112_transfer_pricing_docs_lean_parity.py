"""Python-vs-Lean 4.36.0 differential parity for Cap. 112 TP Documentation & CbCR (#363)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap112_transfer_pricing_docs import (
    LEAN_THEOREMS,
    MAX_CENTS_BOUND,
    MAX_EMPLOYEES_BOUND,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap112_tp_docs_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}

DEFAULTS: dict[str, Any] = {
    "period_start_date": "2025-04-01",
    "period_end_date": "2026-03-31",
    "total_revenue_cents": 0,
    "total_assets_cents": 0,
    "average_employees": 0,
    "property_transfers_cents": 0,
    "financial_assets_cents": 0,
    "intangibles_cents": 0,
    "other_transactions_cents": 0,
    "is_hk_upe": True,
    "prev_yr_consolidated_rev_hkd_cents": 0,
    "prev_yr_consolidated_rev_eur_cents": 0,
}


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    bin_dir = REPO_ROOT / ".lake" / "build" / "bin"
    candidates = (bin_dir / "hk-rules.exe", bin_dir / "hk-rules") if os.name == "nt" else (bin_dir / "hk-rules",)
    for cand in candidates:
        if cand.is_file():
            return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing in {bin_dir}")
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap112-tp-docs", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _cli_args(case: dict[str, Any]) -> list[str]:
    merged = {**DEFAULTS, **case}
    assert merged.keys() == DEFAULTS.keys()
    return [str(int(v)) if isinstance(v, bool) else str(v) for v in merged.values()]


def _assert_parity(binary: Path, **case: Any) -> None:
    py = execute_tool(TOOL, {**DEFAULTS, **case})
    code, lean = _run_lean(binary, _cli_args(case))
    assert code == 0, (case, lean)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, case


def test_cap112_tp_docs_tier3_metadata() -> None:
    res = execute_tool(TOOL, DEFAULTS)
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert len(LEAN_THEOREMS) == 10
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    for fq in LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS[fq] == GENERAL_PROPERTY


def test_cap112_tp_docs_vectors_lean_parity(lean_bin: Path) -> None:
    vec_path = REPO_ROOT / "vectors" / "suites" / "cap112_transfer_pricing_docs.json"
    vectors = json.loads(vec_path.read_text(encoding="utf-8"))["vectors"]
    for vec in vectors:
        _assert_parity(lean_bin, **vec["input"])


def test_cap112_tp_docs_fuzz_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(11258)
    date_pairs = [
        ("2017-12-31", "2018-12-30"),
        ("2018-01-01", "2018-12-31"),
        ("2018-03-31", "2019-03-30"),
        ("2018-04-01", "2019-03-31"),
        ("2022-06-01", "2023-05-31"),
        ("2023-06-01", "2024-05-31"),
        ("2024-01-01", "2024-11-30"),
        ("2025-01-01", "2025-12-31"),
    ]
    for _ in range(40):
        start, end = rng.choice(date_pairs)
        _assert_parity(
            lean_bin,
            period_start_date=start,
            period_end_date=end,
            total_revenue_cents=rng.choice([0, 39_999_999_999, 40_000_000_000, 40_000_000_001, 10**12]),
            total_assets_cents=rng.choice([0, 29_999_999_999, 30_000_000_000, 30_000_000_001, 10**12]),
            average_employees=rng.choice([0, 99, 100, 101, 500, MAX_EMPLOYEES_BOUND]),
            property_transfers_cents=rng.choice([0, 21_999_999_999, 22_000_000_000, 22_000_000_001, MAX_CENTS_BOUND]),
            financial_assets_cents=rng.choice([0, 10_999_999_999, 11_000_000_000, 11_000_000_001]),
            intangibles_cents=rng.choice([0, 10_999_999_999, 11_000_000_000, 11_000_000_001]),
            other_transactions_cents=rng.choice([0, 4_399_999_999, 4_400_000_000, 4_400_000_001]),
            is_hk_upe=rng.choice([True, False]),
            prev_yr_consolidated_rev_hkd_cents=rng.choice([0, 679_999_999_999, 680_000_000_000, 680_000_000_001]),
            prev_yr_consolidated_rev_eur_cents=rng.choice([0, 74_999_999_999, 75_000_000_000, 75_000_000_001]),
        )


@pytest.mark.parametrize(
    ("idx", "bad_value"),
    [
        (0, " 2025-04-01"),
        (0, "2025-04-01 "),
        (0, "2025-02-29"),
        (1, "2025-03-31"),  # end < start
        (2, "01"),          # leading zero
        (2, "-0"),          # negative zero
        (2, " 100"),        # leading whitespace
        (2, "100 "),        # trailing whitespace
        (2, "1_000"),       # underscore
        (2, str(MAX_CENTS_BOUND + 1)),
        (4, str(MAX_EMPLOYEES_BOUND + 1)),
        (9, "2"),           # invalid bool flag
        (9, "true"),
        (10, "00"),
        (11, "-5"),
    ],
)
def test_cap112_tp_docs_cli_strict_parser_rejects_malformed(lean_bin: Path, idx: int, bad_value: str) -> None:
    args = _cli_args({})
    args[idx] = bad_value
    code, payload = _run_lean(lean_bin, args)
    assert code == 1
    assert payload["ok"] is False
