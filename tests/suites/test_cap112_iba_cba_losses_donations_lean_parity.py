"""Python-vs-Lean 4.36.0 differential parity for Cap. 112 IBA/CBA, Donations & Tax Losses (#378)."""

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
from hk_rules_mcp.rules.cap112_iba_cba_losses_donations import (
    LEAN_THEOREMS,
    MAX_CENTS_BOUND,
    MAX_YEARS_SINCE_FIRST_USE,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap112_iba_cba_losses_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}

DEFAULTS: dict[str, Any] = {
    "basis_period_end_date": "2026-03-31",
    "building_type": "cba",
    "is_new_construction": False,
    "is_second_hand_acquisition": False,
    "first_used_before_1965_66": False,
    "years_since_first_use": 0,
    "qualifying_cost_cents": 0,
    "residue_after_sale_cents": 0,
    "residue_before_cents": 0,
    "prior_allowances_granted_cents": 0,
    "is_disposed": False,
    "disposal_proceeds_cents": 0,
    "assessable_profits_before_donations_cents": 0,
    "charitable_donations_cents": 0,
    "brought_forward_loss_cents": 0,
    "current_year_loss_cents": 0,
    "shareholding_change_dominant_tax_purpose": False,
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
        [str(binary), "cap112-iba-cba", *args],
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


def test_cap112_iba_cba_tier3_metadata() -> None:
    res = execute_tool(TOOL, DEFAULTS)
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert len(LEAN_THEOREMS) == 11
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    for fq in LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS[fq] == GENERAL_PROPERTY


def test_cap112_iba_cba_vectors_lean_parity(lean_bin: Path) -> None:
    vec_path = REPO_ROOT / "vectors" / "suites" / "cap112_iba_cba_losses_donations.json"
    vectors = json.loads(vec_path.read_text(encoding="utf-8"))["vectors"]
    for vec in vectors:
        _assert_parity(lean_bin, **vec["input"])


def test_cap112_iba_cba_fuzz_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(11234)
    dates = [
        "1999-12-31",
        "2003-03-31",
        "2003-04-01",
        "2003-12-31",
        "2008-03-31",
        "2008-04-01",
        "2008-12-31",
        "2024-03-31",
        "2024-04-01",
        "2024-12-31",
        "2025-03-31",
        "2026-03-31",
    ]
    for _ in range(60):
        profit_case = rng.choice([True, False])
        profits = rng.choice([0, 9_999, 10_000, 100_000_000, MAX_CENTS_BOUND]) if profit_case else 0
        cy_loss = 0 if profit_case else rng.choice([0, 5_000_000, 25_000_000])
        _assert_parity(
            lean_bin,
            basis_period_end_date=rng.choice(dates),
            building_type=rng.choice(["iba", "cba"]),
            is_new_construction=rng.choice([True, False]),
            is_second_hand_acquisition=rng.choice([True, False]),
            first_used_before_1965_66=rng.choice([True, False]),
            years_since_first_use=rng.choice([0, 1, 15, 24, 25, 26, 49, 50, 51, 80, MAX_YEARS_SINCE_FIRST_USE]),
            qualifying_cost_cents=rng.choice([0, 9999, 10000, 10001, 500_000_000, MAX_CENTS_BOUND]),
            residue_after_sale_cents=rng.choice([0, 10000, 500_000_000, MAX_CENTS_BOUND]),
            residue_before_cents=rng.choice([0, 1, 50_000_000, 500_000_000, MAX_CENTS_BOUND]),
            prior_allowances_granted_cents=rng.choice([0, 10_000_000, 400_000_000, MAX_CENTS_BOUND]),
            is_disposed=rng.choice([True, False]),
            disposal_proceeds_cents=rng.choice([0, 50_000_000, 500_000_000, 1_500_000_000, MAX_CENTS_BOUND]),
            assessable_profits_before_donations_cents=profits,
            charitable_donations_cents=rng.choice([0, 9_999, 10_000, 10_001, 35_000_000, 50_000_000]),
            brought_forward_loss_cents=rng.choice([0, 1, 40_000_000, 120_000_000]),
            current_year_loss_cents=cy_loss,
            shareholding_change_dominant_tax_purpose=rng.choice([True, False]),
        )


@pytest.mark.parametrize(
    ("idx", "bad_value"),
    [
        (0, " 2026-03-31"),
        (0, "2026-03-31 "),
        (0, "2025-02-29"),
        (0, "1899-12-31"),
        (1, "residential"),
        (1, "IBA"),
        (2, "2"),
        (3, "true"),
        (5, "01"),
        (5, str(MAX_YEARS_SINCE_FIRST_USE + 1)),
        (6, "-0"),
        (6, " 100"),
        (6, "100 "),
        (6, str(MAX_CENTS_BOUND + 1)),
        (16, "yes"),
    ],
)
def test_cap112_iba_cba_cli_strict_parser_rejects_malformed(lean_bin: Path, idx: int, bad_value: str) -> None:
    args = _cli_args({})
    args[idx] = bad_value
    code, payload = _run_lean(lean_bin, args)
    assert code == 1
    assert payload["ok"] is False


def test_cap112_iba_cba_cli_rejects_profit_and_loss_conflict(lean_bin: Path) -> None:
    args = _cli_args({
        "assessable_profits_before_donations_cents": 100,
        "current_year_loss_cents": 1,
    })
    code, payload = _run_lean(lean_bin, args)
    assert code == 1
    assert payload["ok"] is False
