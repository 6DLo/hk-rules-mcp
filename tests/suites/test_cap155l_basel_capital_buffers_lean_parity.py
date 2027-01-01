"""Python-vs-Lean 4.36.0 differential parity for Cap. 155L Basel III Final capital & buffers (#423)."""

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
from hk_rules_mcp.rules.cap155l_basel_capital_buffers import (
    HLA_BUCKETS,
    MAX_AMOUNT_CENTS,
    MAX_CCYB_BPS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap155l_basel_capital_eval"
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
        [str(binary), "cap155l-basel-capital", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    cli = [
        args["assessment_date"],
        str(args["cet1_capital_cents"]),
        str(args["at1_capital_cents"]),
        str(args["tier2_capital_cents"]),
        str(args["actual_rwa_cents"]),
        _b(args["use_internal_models"]),
        str(args["standardized_rwa_cents"]),
        str(args["ccyb_bps"]),
        args["gsib_hla_bucket"],
        args["dsib_hla_bucket"],
        str(args.get("distributable_profit_cents", 0)),
    ]
    if "ccyb_tenth_bps" in args:
        cli.append(str(args["ccyb_tenth_bps"]))
    return cli


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def test_cap155l_vectors_parity(lean_bin: Path) -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap155l_basel_capital_buffers.json").read_text(encoding="utf-8")
    )
    cases = [v["input"] for v in vec_doc["vectors"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap155l_boundary_and_fuzz_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {
            "assessment_date": "2015-01-01",
            "cet1_capital_cents": 0,
            "at1_capital_cents": 0,
            "tier2_capital_cents": 0,
            "actual_rwa_cents": 1,
            "use_internal_models": False,
            "standardized_rwa_cents": 0,
            "ccyb_bps": 0,
            "gsib_hla_bucket": "none",
            "dsib_hla_bucket": "none",
            "distributable_profit_cents": 0,
        },
        {
            "assessment_date": "2100-12-31",
            "cet1_capital_cents": MAX_AMOUNT_CENTS,
            "at1_capital_cents": MAX_AMOUNT_CENTS,
            "tier2_capital_cents": MAX_AMOUNT_CENTS,
            "actual_rwa_cents": MAX_AMOUNT_CENTS,
            "use_internal_models": True,
            "standardized_rwa_cents": MAX_AMOUNT_CENTS,
            "ccyb_bps": MAX_CCYB_BPS,
            "gsib_hla_bucket": "bucket_5",
            "dsib_hla_bucket": "bucket_5",
            "distributable_profit_cents": MAX_AMOUNT_CENTS,
        },
        {
            "assessment_date": "2016-06-15",
            "cet1_capital_cents": 6_375_001,
            "at1_capital_cents": 1_500_000,
            "tier2_capital_cents": 2_000_000,
            "actual_rwa_cents": 100_000_000,
            "use_internal_models": False,
            "standardized_rwa_cents": 0,
            "ccyb_bps": 0,
            "ccyb_tenth_bps": 625,
            "gsib_hla_bucket": "bucket_2",
            "dsib_hla_bucket": "bucket_4",
            "distributable_profit_cents": 1_000_000,
        },
        {
            "assessment_date": "2018-06-15",
            "cet1_capital_cents": 10_875_001,
            "at1_capital_cents": 1_500_000,
            "tier2_capital_cents": 2_000_000,
            "actual_rwa_cents": 100_000_000,
            "use_internal_models": False,
            "standardized_rwa_cents": 0,
            "ccyb_bps": 0,
            "ccyb_tenth_bps": 1875,
            "gsib_hla_bucket": "none",
            "dsib_hla_bucket": "bucket_5",
            "distributable_profit_cents": 1_000_000,
        },
    ]

    rng = random.Random(155_155_2026)
    dates = [
        "2015-01-01",
        "2016-01-01",
        "2017-07-01",
        "2018-12-31",
        "2019-01-01",
        "2024-12-31",
        "2025-01-01",
        "2026-06-01",
        "2027-01-01",
        "2028-01-01",
        "2029-01-01",
        "2030-01-01",
    ]
    for _ in range(50):
        dt = rng.choice(dates)
        use_im = rng.choice([False, True])
        rwa = rng.choice([100, 10_000, 100_000_000, 5_000_000_000_000])
        std_rwa = rng.choice([1, rwa, rwa * 2]) if (use_im and dt >= "2025-01-01") else rng.choice([0, rwa, rwa * 2])
        cases.append(
            {
                "assessment_date": dt,
                "cet1_capital_cents": rng.randint(0, rwa // 6),
                "at1_capital_cents": rng.randint(0, rwa // 20),
                "tier2_capital_cents": rng.randint(0, rwa // 20),
                "actual_rwa_cents": rwa,
                "use_internal_models": use_im,
                "standardized_rwa_cents": std_rwa,
                "ccyb_bps": rng.choice([0, 50, 100, 200, 250]),
                "gsib_hla_bucket": rng.choice(HLA_BUCKETS),
                "dsib_hla_bucket": rng.choice(HLA_BUCKETS),
                "distributable_profit_cents": rng.choice([0, 100, 999_999, 1_000_000]),
            }
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap155l_cli_rejects_malformed_inputs(lean_bin: Path) -> None:
    base = _to_cli_args(
        {
            "assessment_date": "2026-01-01",
            "cet1_capital_cents": 10000000,
            "at1_capital_cents": 2000000,
            "tier2_capital_cents": 2500000,
            "actual_rwa_cents": 100000000,
            "use_internal_models": True,
            "standardized_rwa_cents": 100000000,
            "ccyb_bps": 50,
            "gsib_hla_bucket": "none",
            "dsib_hla_bucket": "none",
            "distributable_profit_cents": 1000000,
        }
    )
    mutations: list[tuple[int, str]] = [
        (0, "2014-12-31"),
        (0, "2026-02-29"),
        (0, "2026-1-1"),
        (0, " 2026-01-01"),
        (0, "1899-12-31"),
        (0, "2101-01-01"),
        (1, "-1"),
        (1, "00"),
        (1, "01"),
        (4, "0"),
        (4, str(MAX_AMOUNT_CENTS + 1)),
        (5, "yes"),
        (6, "0"),
        (7, "050"),
        (7, "251"),
        (8, "bucket_6"),
        (9, "invalid"),
        (10, "001"),
    ]
    for idx, bad_val in mutations:
        mutated = list(base)
        mutated[idx] = bad_val
        code, body = _run_lean(lean_bin, mutated)
        assert code == 1, (idx, bad_val, body)
        assert body["ok"] is False

    proc = subprocess.run(
        [str(lean_bin), "cap155l-basel-capital", "only-one"],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 1

    # 12-arg CLI rejections (mismatch, out-of-range, leading zero).
    for tenth in ("625", "2501", "0625", "-1"):
        code, body = _run_lean(lean_bin, [*base, tenth])
        assert code == 1, (tenth, body)
        assert body["ok"] is False
