"""Differential parity tests between Python hk_hkex_equity_mandates_eval and Lean hkex-mandates-treasury CLI."""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool
from hk_rules_mcp.rules.hkex_equity_mandates_treasury_2024 import (
    MAX_DAYS,
    MAX_MONTHS,
    MAX_PRICE_CENTS,
    MAX_SHARES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkex_equity_mandates_treasury_2024.json"

PARITY_FIELDS: tuple[str, ...] = (
    "ok",
    "rule_id",
    "rule_ref",
    "verification_tier",
    "action_date",
    "action_type",
    "treasury_shares_regime_active",
    "repurchase_treatment",
    "issued_shares",
    "treasury_shares",
    "mandate_base_shares",
    "mandate_cap_bps",
    "mandate_limit_shares",
    "prior_mandate_used_shares",
    "action_shares",
    "total_mandate_used_shares",
    "within_mandate",
    "price_cents",
    "benchmark_price_cents",
    "benchmark_price_basis",
    "discount_bps_floor",
    "price_cap_ok",
    "moratorium_rule",
    "moratorium_carveout",
    "moratorium_triggered",
    "controlling_shareholder_ipo_action",
    "months_since_listing",
    "disposal_shares",
    "post_disposal_voting_bps",
    "lockup_phase",
    "lockup_ok",
    "is_compliant",
    "lean_theorems",
)


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    cand_name = "hk-rules.exe" if sys.platform == "win32" else "hk-rules"
    cand = REPO_ROOT / ".lake" / "build" / "bin" / cand_name
    if cand.is_file():
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {cand}")
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    RATE_LIMITER.configure(limit_rpm=None)
    return binary


def _to_cli_args(inp: dict[str, Any]) -> list[str]:
    return [
        "hkex-mandates-treasury",
        str(inp["action_date"]),
        str(inp["action_type"]),
        str(inp["issued_shares"]),
        str(inp.get("treasury_shares", 0)),
        str(inp["action_shares"]),
        str(inp.get("prior_mandate_used_shares", 0)),
        str(inp["price_cents"]),
        str(inp["five_day_avg_close_cents"]),
        str(inp.get("agreement_date_close_cents", 0)),
        str(inp.get("days_since_last_repurchase", MAX_DAYS)),
        str(inp.get("days_since_last_treasury_resale", MAX_DAYS)),
        "true" if inp.get("moratorium_carveout", False) else "false",
        "true" if inp.get("controlling_shareholder_ipo_action", False) else "false",
        str(inp.get("months_since_listing", MAX_MONTHS)),
        str(inp.get("disposal_shares", 0)),
        str(inp.get("post_disposal_voting_bps", 10_000)),
    ]


def _assert_parity(lean_bin: Path, inp: dict[str, Any]) -> None:
    py = execute_tool("hk_hkex_equity_mandates_eval", inp)
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(inp)],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 0, f"Lean failed for {inp!r}: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    ln = json.loads(proc.stdout)
    for field in PARITY_FIELDS:
        assert ln[field] == py[field], f"Mismatch on {field!r} for {inp!r}: lean={ln[field]!r} vs py={py[field]!r}"


def test_lean_parity_all_vectors(lean_bin: Path) -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_lean_parity_boundary_sweeps(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {"action_date": "2024-06-10", "action_type": "repurchase", "issued_shares": 1000, "treasury_shares": 0, "action_shares": 100, "price_cents": 1049, "five_day_avg_close_cents": 1000, "days_since_last_treasury_resale": 0},
        {"action_date": "2024-06-11", "action_type": "repurchase", "issued_shares": 1000, "treasury_shares": 100, "action_shares": 90, "price_cents": 1050, "five_day_avg_close_cents": 1000, "days_since_last_treasury_resale": 30},
        {"action_date": "2024-06-11", "action_type": "repurchase", "issued_shares": 1000, "treasury_shares": 100, "action_shares": 91, "price_cents": 1049, "five_day_avg_close_cents": 1000, "days_since_last_treasury_resale": 31},
        {"action_date": "2025-01-15", "action_type": "general_issue", "issued_shares": 1009, "treasury_shares": 0, "action_shares": 201, "price_cents": 801, "five_day_avg_close_cents": 1000, "agreement_date_close_cents": 999, "days_since_last_repurchase": 30},
        {"action_date": "2025-01-15", "action_type": "treasury_resale", "issued_shares": 1009, "treasury_shares": 9, "action_shares": 200, "price_cents": 800, "five_day_avg_close_cents": 900, "agreement_date_close_cents": 1000, "days_since_last_repurchase": 31},
        {"action_date": "2025-01-15", "action_type": "repurchase", "issued_shares": MAX_SHARES, "treasury_shares": 0, "action_shares": 10**14, "price_cents": MAX_PRICE_CENTS, "five_day_avg_close_cents": MAX_PRICE_CENTS},
        {"action_date": "2025-06-01", "action_type": "general_issue", "issued_shares": 5000, "action_shares": 10, "price_cents": 1000, "five_day_avg_close_cents": 1000, "controlling_shareholder_ipo_action": True, "months_since_listing": 5, "disposal_shares": 1, "post_disposal_voting_bps": 5000},
        {"action_date": "2025-06-01", "action_type": "general_issue", "issued_shares": 5000, "action_shares": 10, "price_cents": 1000, "five_day_avg_close_cents": 1000, "controlling_shareholder_ipo_action": True, "months_since_listing": 6, "disposal_shares": 1, "post_disposal_voting_bps": 3000},
        {"action_date": "2025-06-01", "action_type": "general_issue", "issued_shares": 5000, "action_shares": 10, "price_cents": 1000, "five_day_avg_close_cents": 1000, "controlling_shareholder_ipo_action": True, "months_since_listing": 11, "disposal_shares": 1, "post_disposal_voting_bps": 2999},
        {"action_date": "2025-06-01", "action_type": "general_issue", "issued_shares": 5000, "action_shares": 10, "price_cents": 1000, "five_day_avg_close_cents": 1000, "controlling_shareholder_ipo_action": True, "months_since_listing": 12, "disposal_shares": 5000, "post_disposal_voting_bps": 0},
    ]
    for case in cases:
        _assert_parity(lean_bin, case)


def test_lean_parity_seeded_fuzz(lean_bin: Path) -> None:
    rng = random.Random(380)
    for i in range(160):
        # Explicitly cover June 2024 around the 2024-06-11 effective cutoff.
        if i < 20:
            action_date = rng.choice(["2024-06-01", "2024-06-09", "2024-06-10", "2024-06-11", "2024-06-12", "2024-06-30"])
            pre = action_date < "2024-06-11"
        else:
            pre = rng.random() < 0.25
            year = rng.choice([2023, 2024]) if pre else rng.choice([2024, 2025, 2026])
            month = (
                rng.randint(1, 6) if (pre and year == 2024)
                else (rng.randint(6, 12) if (not pre and year == 2024) else rng.randint(1, 12))
            )
            day = (
                rng.randint(1, 10) if (year == 2024 and month == 6 and pre)
                else (rng.randint(11, 30) if (year == 2024 and month == 6 and not pre) else rng.randint(1, 28))
            )
            action_date = f"{year}-{month:02d}-{day:02d}"
        action_type = rng.choice(["repurchase", "general_issue"]) if pre else rng.choice(["repurchase", "general_issue", "treasury_resale"])
        issued = rng.randint(1, 10**9)
        treasury = 0 if pre else rng.randint(0, min(issued - 1, issued // 2))
        avg = rng.randint(1, 100_000)
        agree = rng.choice([0, rng.randint(1, 120_000)])
        price = rng.randint(0, 130_000)
        inp = {
            "action_date": action_date,
            "action_type": action_type,
            "issued_shares": issued,
            "treasury_shares": treasury,
            "action_shares": rng.randint(0, max(1, issued // 3)),
            "prior_mandate_used_shares": rng.randint(0, max(1, issued // 5)),
            "price_cents": price,
            "five_day_avg_close_cents": avg,
            "agreement_date_close_cents": agree,
            "days_since_last_repurchase": rng.choice([0, 29, 30, 31, 100]),
            "days_since_last_treasury_resale": rng.choice([0, 29, 30, 31, 100]),
            "moratorium_carveout": rng.choice([False, True]),
            "controlling_shareholder_ipo_action": rng.choice([False, True]),
            "months_since_listing": rng.choice([0, 5, 6, 11, 12, 24]),
            "disposal_shares": rng.choice([0, 1, 10_000]),
            "post_disposal_voting_bps": rng.choice([0, 2999, 3000, 5000, 10_000]),
        }
        _assert_parity(lean_bin, inp)


def test_lean_cli_rejects_malformed_inputs_with_exit_1(lean_bin: Path) -> None:
    bad_cli_cases = [
        ["hkex-mandates-treasury", " 2025-06-01", "repurchase", "1000", "0", "10", "0", "100", "100", "0", "100", "100", "false", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2025-06-01 ", "repurchase", "1000", "0", "10", "0", "100", "100", "0", "100", "100", "false", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2025-02-30", "repurchase", "1000", "0", "10", "0", "100", "100", "0", "100", "100", "false", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2024-06-10", "treasury_resale", "1000", "0", "10", "0", "100", "100", "0", "100", "100", "false", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2024-06-10", "repurchase", "1000", "1", "10", "0", "100", "100", "0", "100", "100", "false", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2025-06-01", "unknown", "1000", "0", "10", "0", "100", "100", "0", "100", "100", "false", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2025-06-01", "repurchase", "0", "0", "0", "0", "100", "100", "0", "100", "100", "false", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2025-06-01", "repurchase", "1000", "1000", "0", "0", "100", "100", "0", "100", "100", "false", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2025-06-01", "repurchase", "1000", "0", "10", "0", "100", "0", "0", "100", "100", "false", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2025-06-01", "repurchase", "1000", "0", "10", "0", "100", "100", "0", "100", "100", "yes", "false", "24", "0", "10000"],
        ["hkex-mandates-treasury", "2025-06-01", "repurchase", "1_000", "0", "10", "0", "100", "100", "0", "100", "100", "false", "false", "24", "0", "10000"],
    ]
    for args in bad_cli_cases:
        proc = subprocess.run(
            [str(lean_bin), *args],
            check=False,
            text=True,
            capture_output=True,
            timeout=10,
        )
        assert proc.returncode == 1, f"Expected exit 1 for {args!r}, got {proc.returncode}: {proc.stdout!r}"
