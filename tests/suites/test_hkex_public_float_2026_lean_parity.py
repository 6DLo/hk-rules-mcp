"""Differential parity tests between Python hk_hkex_public_float_eval and Lean hkex-public-float CLI."""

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
from hk_rules_mcp.rules.hkex_public_float_2026 import (
    MAX_MARKET_VALUE_CENTS,
    MAX_SHARES,
    MAX_TRADING_DAYS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkex_public_float_2026.json"

PARITY_FIELDS: tuple[str, ...] = (
    "ok",
    "rule_id",
    "verification_tier",
    "evaluation_date",
    "board",
    "issuer_category",
    "issued_shares",
    "treasury_shares",
    "denominator_excl_treasury",
    "public_shares",
    "public_float_market_value_cents",
    "public_float_bps_floor",
    "exact_ratio_bps",
    "prescribed_bps",
    "trading_days_since_listing",
    "meets_initial_prescribed",
    "meets_alt_threshold",
    "meets_ah_market_value",
    "meets_ah_class_ratio",
    "compliance_path",
    "status",
    "is_compliant",
    "significant_shortfall_raw_trigger",
    "safe_harbour_applied",
    "significant_shortfall",
    "announcement_within_1_business_day",
    "monthly_return_required",
    "automatic_trading_suspension",
    "special_stock_marker",
    "delisting_cure_months",
    "takeovers_offeror_undertaking",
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
        "hkex-public-float",
        str(inp["evaluation_date"]),
        str(inp["board"]),
        str(inp["issuer_category"]),
        str(inp["issued_shares"]),
        str(inp.get("treasury_shares", 0)),
        str(inp["public_shares"]),
        str(inp["public_float_market_value_cents"]),
        str(inp.get("prescribed_bps", 2500)),
        str(inp.get("trading_days_since_listing", 0)),
        "true" if inp.get("takeovers_offeror_undertaking", False) else "false",
    ]


def _assert_parity(lean_bin: Path, inp: dict[str, Any]) -> None:
    py = execute_tool("hk_hkex_public_float_eval", inp)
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
        # Effective date boundary
        {"evaluation_date": "2026-01-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1000, "treasury_shares": 0, "public_shares": 250, "public_float_market_value_cents": 0},
        # Standard 25% cliff
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 249_999_999, "public_float_market_value_cents": 50_000_000_000},
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 250_000_000, "public_float_market_value_cents": 50_000_000_000},
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 250_000_001, "public_float_market_value_cents": 50_000_000_000},
        # Alternative Threshold HK$1B / 10% / 125 trading days cliffs
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 100_000_000, "public_float_market_value_cents": 99_999_999_999, "trading_days_since_listing": 125},
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 100_000_000, "public_float_market_value_cents": 100_000_000_000, "trading_days_since_listing": 124},
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 100_000_000, "public_float_market_value_cents": 100_000_000_000, "trading_days_since_listing": 125},
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 99_999_999, "public_float_market_value_cents": 100_000_000_000, "trading_days_since_listing": 125},
        # Bespoke 1501 bps exact half threshold (15,009 / 15,010 / 15,011 of 200,000)
        {"evaluation_date": "2026-06-01", "board": "gem", "issuer_category": "standard", "issued_shares": 200_000, "treasury_shares": 0, "public_shares": 15_009, "public_float_market_value_cents": 10_000_000_000, "prescribed_bps": 1501},
        {"evaluation_date": "2026-06-01", "board": "gem", "issuer_category": "standard", "issued_shares": 200_000, "treasury_shares": 0, "public_shares": 15_010, "public_float_market_value_cents": 10_000_000_000, "prescribed_bps": 1501},
        {"evaluation_date": "2026-06-01", "board": "gem", "issuer_category": "standard", "issued_shares": 200_000, "treasury_shares": 0, "public_shares": 15_011, "public_float_market_value_cents": 10_000_000_000, "prescribed_bps": 1501},
        # 124 / 125 / 126 trading days safe harbour cliff
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 50_000_000, "public_float_market_value_cents": 50_000_000_000, "trading_days_since_listing": 124},
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 50_000_000, "public_float_market_value_cents": 50_000_000_000, "trading_days_since_listing": 125},
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "standard", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 50_000_000, "public_float_market_value_cents": 50_000_000_000, "trading_days_since_listing": 126},
        # A+H 5% & HK$500M / HK$1B / 125 trading days cliffs
        {"evaluation_date": "2026-06-01", "board": "gem", "issuer_category": "ah_prc", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 49_999_999, "public_float_market_value_cents": 49_999_999_999},
        {"evaluation_date": "2026-06-01", "board": "gem", "issuer_category": "ah_prc", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 49_999_999, "public_float_market_value_cents": 50_000_000_000},
        {"evaluation_date": "2026-06-01", "board": "gem", "issuer_category": "ah_prc", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 50_000_000, "public_float_market_value_cents": 0},
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "ah_prc", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 0, "public_float_market_value_cents": 100_000_000_000, "trading_days_since_listing": 124},
        {"evaluation_date": "2026-06-01", "board": "main_board", "issuer_category": "ah_prc", "issued_shares": 1_000_000_000, "treasury_shares": 0, "public_shares": 0, "public_float_market_value_cents": 100_000_000_000, "trading_days_since_listing": 125},
        # Upper bounds
        {"evaluation_date": "2027-12-31", "board": "main_board", "issuer_category": "standard", "issued_shares": MAX_SHARES, "treasury_shares": 0, "public_shares": MAX_SHARES, "public_float_market_value_cents": MAX_MARKET_VALUE_CENTS, "prescribed_bps": 2500, "trading_days_since_listing": MAX_TRADING_DAYS, "takeovers_offeror_undertaking": True},
    ]
    for case in cases:
        _assert_parity(lean_bin, case)


def test_lean_parity_seeded_fuzz(lean_bin: Path) -> None:
    rng = random.Random(201)
    for _ in range(150):
        issued = rng.randint(1, 10**12)
        treasury = rng.randint(0, issued - 1) if rng.random() < 0.7 else 0
        denom = issued - treasury
        pub = rng.randint(0, denom)
        mv = rng.choice(
            [
                0,
                49_999_999_999,
                50_000_000_000,
                99_999_999_999,
                100_000_000_000,
                rng.randint(0, 200_000_000_000),
            ]
        )
        presc = rng.choice([1500, 1501, 2000, 2499, 2500, rng.randint(1500, 2500)])
        days = rng.choice([0, 124, 125, 126, rng.randint(0, 1000)])
        inp = {
            "evaluation_date": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            "board": rng.choice(["main_board", "gem"]),
            "issuer_category": rng.choice(["standard", "ah_prc"]),
            "issued_shares": issued,
            "treasury_shares": treasury,
            "public_shares": pub,
            "public_float_market_value_cents": mv,
            "prescribed_bps": presc,
            "trading_days_since_listing": days,
            "takeovers_offeror_undertaking": rng.choice([False, True]),
        }
        _assert_parity(lean_bin, inp)


def test_lean_cli_rejects_malformed_inputs_with_exit_1(lean_bin: Path) -> None:
    bad_cli_cases = [
        ["hkex-public-float", "2025-12-31", "main_board", "standard", "1000", "0", "250", "100", "2500", "0", "false"],
        ["hkex-public-float", "2026-02-30", "main_board", "standard", "1000", "0", "250", "100", "2500", "0", "false"],
        ["hkex-public-float", " 2026-06-01 ", "main_board", "standard", "1000", "0", "250", "100", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "nyse", "standard", "1000", "0", "250", "100", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "dual", "1000", "0", "250", "100", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "0", "0", "0", "100", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "1000", "1000", "0", "100", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "1000", "200", "801", "100", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "1000", "0", "250", "100", "1499", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "1000", "0", "250", "100", "2501", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "1_000", "0", "250", "100", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "-1", "0", "250", "100", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "1000", "0", "250", "1.5", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "1000", "0", "250", "100", "2500", "0", "yes"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", str(MAX_SHARES + 1), "0", "0", "0", "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "1000", "0", "0", str(MAX_MARKET_VALUE_CENTS + 1), "2500", "0", "false"],
        ["hkex-public-float", "2026-06-01", "main_board", "standard", "1000", "0", "0", "0", "2500", str(MAX_TRADING_DAYS + 1), "false"],
    ]
    for args in bad_cli_cases:
        proc = subprocess.run([str(lean_bin), *args], check=False, text=True, capture_output=True, timeout=10)
        assert proc.returncode == 1, f"Expected exit 1 for {args!r}, got {proc.returncode}: {proc.stdout}"
        body = json.loads(proc.stdout)
        assert body["ok"] is False

    # Wrong arity returns exit code 1 with usage on stderr
    bad_arity = subprocess.run([str(lean_bin), "hkex-public-float", "only-one"], check=False, text=True, capture_output=True, timeout=10)
    assert bad_arity.returncode == 1
    assert "Usage:" in bad_arity.stderr
