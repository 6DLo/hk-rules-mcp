"""Python-vs-Lean 4.36.0 differential parity for Cap. 571AJ Short Position Reporting Rules.

Compares the full `hk_cap571aj_short_position_eval` receipt against `hk-rules cap571aj-spr ...`,
excluding only Python-layer metadata (`fact_provenance`, `lean_theorem_kinds`, and holiday coverage
guard fields) while verifying Tier 1 step-down when dates spill outside pinned holiday coverage.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.cap571aj_short_position_reporting import (
    INSTRUMENT_TYPES,
    LEAN_THEOREMS,
    MAX_PRICE_CENTS,
    MAX_SHARE_COUNT,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap571aj_short_position_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
}
HOLIDAY_CSV = ",".join(sorted(load_holidays()))


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if not binary.is_file() and os.name == "nt" and not override:
        exe = binary.with_suffix(".exe")
        if exe.is_file():
            binary = exe
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap571aj-spr", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _cli_args(args: dict[str, Any], hol_csv: str = HOLIDAY_CSV) -> list[str]:
    return [
        args["reporting_day"],
        args.get("instrument_type", "specified_shares"),
        str(args.get("issued_shares", 0)),
        str(args["short_shares"]),
        str(args.get("long_shares", 0)),
        str(args["closing_price_cents"]),
        "true" if args.get("contingency_daily_mode", False) else "false",
        str(args.get("gazette_notice_hours_before", 24)),
        hol_csv or "none",
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert py["ok"] is True
    if py["holiday_coverage_complete"]:
        assert py["verification_tier"] == "tier3_lean4_proved"
    else:
        assert py["verification_tier"] == "tier1_official_vectors"
        assert "stale_weight_warning" in py
        lean["verification_tier"] = "tier1_official_vectors"
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def _assert_all(binary: Path, cases: list[dict[str, Any]]) -> None:
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda args: _assert_parity(binary, args), cases))


def test_cap571aj_tier3_metadata() -> None:
    res = execute_tool(
        TOOL,
        {
            "reporting_day": "2026-06-12",
            "issued_shares": 1_000_000_000,
            "short_shares": 200_000,
            "closing_price_cents": 5_000,
        },
    )
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["holiday_coverage_complete"] is True
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert set(res["lean_theorem_kinds"].values()) == {"general_property"}


def test_cap571aj_parity_vectors_and_boundary_cliffs(lean_bin: Path) -> None:
    suite = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap571aj_short_position_reporting.json").read_text("utf-8")
    )
    cases: list[dict[str, Any]] = [v["input"] for v in suite["vectors"]]

    for short_s in (199_999, 200_000, 200_001):
        cases.append(
            {
                "reporting_day": "2026-06-12",
                "issued_shares": 1_000_000_000,
                "short_shares": short_s,
                "closing_price_cents": 5_000,
            }
        )
    for price_c in (14_999, 15_000, 15_001):
        cases.append(
            {
                "reporting_day": "2026-06-12",
                "issued_shares": 1_000_000_000,
                "short_shares": 200_000,
                "closing_price_cents": price_c,
            }
        )
    for hours in (0, 23, 24, 25):
        cases.append(
            {
                "reporting_day": "2026-04-02",
                "issued_shares": 1_000_000_000,
                "short_shares": 250_000,
                "closing_price_cents": 5_000,
                "contingency_daily_mode": True,
                "gazette_notice_hours_before": hours,
            }
        )
    for day_str in ("2012-06-18", "2017-03-14", "2017-03-15", "2026-12-24", "2028-01-07"):
        for inst in INSTRUMENT_TYPES:
            cases.append(
                {
                    "reporting_day": day_str,
                    "instrument_type": inst,
                    "issued_shares": 100_000_000,
                    "short_shares": 500_000,
                    "long_shares": 100_000,
                    "closing_price_cents": 7_500,
                }
            )
    _assert_all(lean_bin, cases)


def test_cap571aj_parity_randomized_fuzz(lean_bin: Path) -> None:
    rng = random.Random(571_415)
    dates = ["2015-05-08", "2017-03-14", "2017-03-15", "2025-10-03", "2026-04-02", "2026-09-30", "2026-12-30", "2027-06-18"]
    cases: list[dict[str, Any]] = []
    for _ in range(36):
        inst = rng.choice(INSTRUMENT_TYPES)
        issued = rng.randint(1, 5_000_000_000) if inst == "specified_shares" else rng.randint(0, 5_000_000_000)
        short_s = rng.randint(0, 20_000_000)
        long_s = rng.randint(0, 20_000_000)
        price_c = rng.randint(1, 50_000)
        cont = rng.choice([False, True])
        gaz = rng.choice([0, 12, 23, 24, 48])
        cases.append(
            {
                "reporting_day": rng.choice(dates),
                "instrument_type": inst,
                "issued_shares": issued,
                "short_shares": short_s,
                "long_shares": long_s,
                "closing_price_cents": price_c,
                "contingency_daily_mode": cont,
                "gazette_notice_hours_before": gaz,
            }
        )
    cases.append(
        {
            "reporting_day": "2026-06-12",
            "instrument_type": "specified_shares",
            "issued_shares": MAX_SHARE_COUNT,
            "short_shares": MAX_SHARE_COUNT,
            "long_shares": 0,
            "closing_price_cents": MAX_PRICE_CENTS,
        }
    )
    _assert_all(lean_bin, cases)


@pytest.mark.parametrize(
    "bad_cli_args",
    [
        [" 2026-06-12", "specified_shares", "1000", "10", "0", "100", "false", "24", "none"],
        ["2026-06-12 ", "specified_shares", "1000", "10", "0", "100", "false", "24", "none"],
        ["\u00a02026-06-12", "specified_shares", "1000", "10", "0", "100", "false", "24", "none"],
        ["2026-06-12\n", "specified_shares", "1000", "10", "0", "100", "false", "24", "none"],
        ["2012-06-17", "specified_shares", "1000", "10", "0", "100", "false", "24", "none"],
        ["2026-06-12", "specified_shares", "0", "10", "0", "100", "false", "24", "none"],
        ["2026-06-12", "specified_shares", "1000", "-1", "0", "100", "false", "24", "none"],
        ["2026-06-12", "specified_shares", "1000", "10", "0", "0", "false", "24", "none"],
        ["2026-06-12", "specified_shares", "1000", "10", "0", "100", "yes", "24", "none"],
        ["2026-06-12", "specified_shares", "1000", "10", "0", "100", "false", "8761", "none"],
        ["2026-06-12", "unknown", "1000", "10", "0", "100", "false", "24", "none"],
        ["2026-06-12", "specified_shares", "1000", "10", "0", "100", "false", "24", " 2026-06-15"],
    ],
)
def test_cap571aj_lean_rejects_malformed_inputs(lean_bin: Path, bad_cli_args: list[str]) -> None:
    code, res = _run_lean(lean_bin, bad_cli_args)
    assert code == 1
    assert res["ok"] is False
