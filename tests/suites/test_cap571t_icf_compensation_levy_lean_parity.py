"""Python-vs-Lean 4.36.0 differential parity for Cap. 571T / 571AC / 571AB (#416)."""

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
from hk_rules_mcp.rules.cap571t_icf_compensation_levy import (
    CLAIMANT_STATUSES,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_CONTRACTS,
    PRODUCT_CHANNELS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap571t_icf_eval"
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
        [str(binary), "cap571t-icf", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _d(v: str | None) -> str:
    return "none" if v is None else v


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    return [
        args["default_date"],
        args["product_channel"],
        args.get("claimant_status", "qualifying_retail_client"),
        str(args.get("securities_loss_cents", 0)),
        str(args.get("futures_loss_cents", 0)),
        _b(args.get("notice_published", False)),
        _d(args.get("notice_date")),
        _d(args.get("notice_closing_date")),
        _d(args.get("awareness_date")),
        _d(args.get("claim_lodged_date")),
        "none" if args.get("icf_nav_cents") is None else str(args["icf_nav_cents"]),
        _b(args.get("exemption_notice_active", True)),
        str(args.get("securities_consideration_cents", 0)),
        str(args.get("standard_futures_contracts", 0)),
        str(args.get("mini_futures_contracts", 0)),
        str(args.get("stock_futures_contracts", 0)),
        _d(args.get("levy_assessment_date")),
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args
    assert py["lean_theorems"] == list(LEAN_THEOREMS)


def test_cap571t_vectors_parity(lean_bin: Path) -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap571t_icf_compensation_levy.json").read_text(encoding="utf-8")
    )
    cases = [v["input"] for v in vec_doc["vectors"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap571t_boundary_and_fuzz_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {
            "default_date": "2003-04-01",
            "product_channel": "hk_securities_and_futures",
            "securities_loss_cents": 0,
            "futures_loss_cents": 0,
            "icf_nav_cents": 0,
            "exemption_notice_active": True,
        },
        {
            "default_date": "2019-12-31",
            "levy_assessment_date": "2020-01-01",
            "product_channel": "stock_connect_northbound_securities",
            "securities_loss_cents": 10_000_000,
            "icf_nav_cents": 200_000_000_001,
            "exemption_notice_active": False,
            "securities_consideration_cents": 10_000_000,
            "standard_futures_contracts": 1,
        },
        {
            "default_date": "2100-12-31",
            "product_channel": "hk_securities_and_futures",
            "securities_loss_cents": MAX_AMOUNT_CENTS,
            "futures_loss_cents": MAX_AMOUNT_CENTS,
            "notice_published": True,
            "notice_date": "2100-12-31",
            "notice_closing_date": "2100-12-31",
            "claim_lodged_date": "2100-12-31",
            "icf_nav_cents": MAX_AMOUNT_CENTS,
            "exemption_notice_active": False,
            "securities_consideration_cents": MAX_AMOUNT_CENTS,
            "standard_futures_contracts": MAX_CONTRACTS,
            "mini_futures_contracts": MAX_CONTRACTS,
            "stock_futures_contracts": MAX_CONTRACTS,
        },
    ]

    rng = random.Random(571_2026)
    dates = ["2005-12-18", "2005-12-19", "2019-12-31", "2020-01-01", "2026-06-15"]
    losses = [0, 1, 14_999_999, 15_000_000, 15_000_001, 49_999_999, 50_000_000, 50_000_001]
    navs: list[int | None] = [
        None,
        0,
        99_999_999_999,
        100_000_000_000,
        139_999_999_999,
        140_000_000_000,
        140_000_000_001,
        199_999_999_999,
        200_000_000_000,
        200_000_000_001,
        299_999_999_999,
        300_000_000_000,
        300_000_000_001,
    ]
    cons = [0, 24_999, 25_000, 74_999, 75_000, 10_000_000, 123_456_789]

    for _ in range(40):
        pub = rng.choice([True, False])
        def_date = rng.choice(dates)
        case: dict[str, Any] = {
            "default_date": def_date,
            "product_channel": rng.choice(PRODUCT_CHANNELS),
            "claimant_status": rng.choice(CLAIMANT_STATUSES),
            "securities_loss_cents": rng.choice(losses),
            "futures_loss_cents": rng.choice(losses),
            "notice_published": pub,
            "icf_nav_cents": rng.choice(navs),
            "exemption_notice_active": rng.choice([True, False]),
            "securities_consideration_cents": rng.choice(cons),
            "standard_futures_contracts": rng.randint(0, 20),
            "mini_futures_contracts": rng.randint(0, 20),
            "stock_futures_contracts": rng.randint(0, 20),
            "levy_assessment_date": rng.choice([None, *dates]),
        }
        floor_date = def_date
        if pub:
            valid_nds = [d for d in ("2023-11-30", "2024-01-31", "2025-11-30", "2026-06-20") if d >= def_date]
            nd = rng.choice(valid_nds)
            case["notice_date"] = nd
            floor_date = max(floor_date, nd)
            if rng.choice([True, False]):
                valid_closes = [c for c in ("2024-02-28", "2024-02-29", "2026-02-28", "2026-03-01", "2026-09-20") if c >= nd]
                case["notice_closing_date"] = rng.choice(valid_closes)
        elif rng.choice([True, False]):
            valid_ads = [a for a in ("2023-08-31", "2024-08-31", "2026-06-20") if a >= def_date]
            ad = rng.choice(valid_ads)
            case["awareness_date"] = ad
            floor_date = max(floor_date, ad)
        if rng.choice([True, False]):
            valid_lodged = [l for l in ("2024-02-28", "2024-02-29", "2025-03-01", "2026-02-28", "2026-07-01") if l >= floor_date]
            case["claim_lodged_date"] = rng.choice(valid_lodged)
        cases.append(case)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap571t_lean_rejects_whitespace_and_bad_dates(lean_bin: Path) -> None:
    bad_dates = [" 2026-06-01", "2026-06-01 ", "2026-6-1", "2025-02-29"]
    for bad in bad_dates:
        args = _to_cli_args({"default_date": bad, "product_channel": "hk_sehk_securities"})
        code, resp = _run_lean(lean_bin, args)
        assert code == 1, (bad, resp)
        assert resp["ok"] is False

    bad_cross = [
        {"default_date": "2003-03-31", "product_channel": "hk_sehk_securities"},
        {"default_date": "2026-06-01", "levy_assessment_date": "2003-03-31", "product_channel": "hk_sehk_securities"},
        {"default_date": "2026-06-01", "product_channel": "hk_sehk_securities", "notice_published": True},
        {"default_date": "2026-06-01", "product_channel": "hk_sehk_securities", "notice_published": True, "notice_date": "2026-06-01", "awareness_date": "2026-06-02"},
        {"default_date": "2026-06-01", "product_channel": "hk_sehk_securities", "notice_published": False, "notice_date": "2026-06-01"},
        {"default_date": "2026-06-01", "product_channel": "hk_sehk_securities", "notice_published": False, "notice_closing_date": "2026-09-01"},
        {"default_date": "2026-06-01", "product_channel": "hk_sehk_securities", "notice_published": True, "notice_date": "2026-05-31"},
        {"default_date": "2026-06-01", "product_channel": "hk_sehk_securities", "notice_published": False, "awareness_date": "2026-05-31"},
        {"default_date": "2026-06-01", "product_channel": "hk_sehk_securities", "notice_published": True, "notice_date": "2026-06-10", "notice_closing_date": "2026-06-09"},
        {"default_date": "2026-06-01", "product_channel": "hk_sehk_securities", "claim_lodged_date": "2026-05-31"},
        {"default_date": "2026-06-01", "product_channel": "hk_sehk_securities", "notice_published": False, "awareness_date": "2026-06-15", "claim_lodged_date": "2026-06-14"},
    ]
    for bad_case in bad_cross:
        code, resp = _run_lean(lean_bin, _to_cli_args(bad_case))
        assert code == 1, (bad_case, resp)
        assert resp["ok"] is False
