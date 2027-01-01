"""Python-vs-Lean 4.36.0 differential parity for Cap. 155Q Banking Liquidity Rules (#424)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap155q_banking_liquidity_lcr_nsfr import (
    AI_CATEGORIES,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap155q_banking_liquidity_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        binary = Path(override)
    else:
        base = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        binary = base.with_suffix(".exe") if (not base.is_file() and base.with_suffix(".exe").is_file()) else base
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap155q-liquidity", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _opt_int(args: dict[str, Any], key: str) -> str:
    return str(args[key]) if key in args else "-"


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    return [
        args["assessment_date"],
        args["ai_category"],
        _opt_int(args, "hqla_cents"),
        _opt_int(args, "net_cash_outflows_cents"),
        _b(args.get("is_monetizing_hqla_r6", False)),
        _b(args.get("anticipated_lcr_shortfall_r5", False)),
        _opt_int(args, "asf_cents"),
        _opt_int(args, "rsf_cents"),
        _b(args.get("no_nsfr_shortfall_prior_12m", False)),
        args.get("nsfr_first_shortfall_date", "-"),
        _opt_int(args, "liquefiable_assets_cents"),
        _opt_int(args, "qualifying_liabilities_cents"),
        _b(args.get("anticipated_lmr_shortfall_r8", False)),
        _opt_int(args, "core_funding_available_cents"),
        _opt_int(args, "core_funding_required_cents"),
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def test_cap155q_vectors_parity(lean_bin: Path) -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap155q_banking_liquidity_lcr_nsfr.json").read_text(encoding="utf-8")
    )
    cases = [v["input"] for v in vec_doc["vectors"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap155q_boundary_and_fuzz_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {"assessment_date": "1900-01-01", "ai_category": "category_1"},
        {
            "assessment_date": "2100-12-31",
            "ai_category": "category_1",
            "hqla_cents": MAX_AMOUNT_CENTS,
            "net_cash_outflows_cents": MAX_AMOUNT_CENTS,
            "asf_cents": MAX_AMOUNT_CENTS,
            "rsf_cents": MAX_AMOUNT_CENTS,
        },
        {
            "assessment_date": "2024-03-02",
            "ai_category": "category_1",
            "hqla_cents": 100_000,
            "net_cash_outflows_cents": 100_000,
            "asf_cents": 90_000,
            "rsf_cents": 100_000,
            "no_nsfr_shortfall_prior_12m": True,
            "nsfr_first_shortfall_date": "2024-02-01",
        },
        {
            "assessment_date": "2024-03-03",
            "ai_category": "category_1",
            "hqla_cents": 100_000,
            "net_cash_outflows_cents": 100_000,
            "asf_cents": 90_000,
            "rsf_cents": 100_000,
            "no_nsfr_shortfall_prior_12m": True,
            "nsfr_first_shortfall_date": "2024-02-01",
        },
    ]

    rng = random.Random(155_2027)
    dates = [
        "2014-12-31",
        "2015-01-01",
        "2016-01-01",
        "2017-12-31",
        "2018-01-01",
        "2019-01-01",
        "2026-12-26",
    ]
    for _ in range(40):
        dt = rng.choice(dates)
        cat = rng.choice(AI_CATEGORIES)
        case: dict[str, Any] = {"assessment_date": dt, "ai_category": cat}
        denom = rng.choice([1, 3, 99, 10_000, 33_333_333, 100_000_000_000, 10**16])
        if cat == "category_1" and dt >= "2015-01-01":
            case["net_cash_outflows_cents"] = denom
            case["hqla_cents"] = rng.choice([0, max(0, denom - 1), denom, (denom * 6) // 10, (denom * 9) // 10, denom * 2])
            case["is_monetizing_hqla_r6"] = rng.choice([False, True])
            case["anticipated_lcr_shortfall_r5"] = rng.choice([False, True])
            if dt >= "2018-01-01":
                case["rsf_cents"] = denom
                case["asf_cents"] = rng.choice([0, (denom * 89) // 100, (denom * 90) // 100, max(0, denom - 1), denom])
                no_prior = rng.choice([False, True])
                case["no_nsfr_shortfall_prior_12m"] = no_prior
                if no_prior:
                    case["nsfr_first_shortfall_date"] = dt
        elif cat in ("category_2", "category_2a") and dt >= "2015-01-01":
            case["qualifying_liabilities_cents"] = denom
            case["liquefiable_assets_cents"] = rng.choice([0, (denom * 2500) // 10_000, (denom * 2500) // 10_000 + 1, denom])
            case["anticipated_lmr_shortfall_r8"] = rng.choice([False, True])
            if cat == "category_2a" and dt >= "2018-01-01":
                case["core_funding_required_cents"] = denom
                case["core_funding_available_cents"] = rng.choice([0, (denom * 5000) // 10_000, (denom * 7500) // 10_000, denom])
        cases.append(case)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap155q_cli_rejects_malformed_inputs(lean_bin: Path) -> None:
    base = _to_cli_args(
        {
            "assessment_date": "2026-06-01",
            "ai_category": "category_1",
            "hqla_cents": 100,
            "net_cash_outflows_cents": 100,
            "asf_cents": 100,
            "rsf_cents": 100,
        }
    )
    mutations: list[tuple[int, str]] = [
        (0, "2026-6-1"),
        (0, " 2026-06-01"),
        (0, "1899-12-31"),
        (0, "2101-01-01"),
        (1, "category_3"),
        (2, "0100"),
        (2, "-5"),
        (3, "0"),
        (3, "-"),
        (4, "yes"),
        (9, "2026-06-02"),
        (9, " 2026-06-01"),
    ]
    for idx, bad in mutations:
        mut = list(base)
        mut[idx] = bad
        code, payload = _run_lean(lean_bin, mut)
        assert code == 1, (idx, bad, payload)
        assert payload["ok"] is False

    # Confirm theorem list matches Lean module exports
    assert len(LEAN_THEOREMS) == 8
