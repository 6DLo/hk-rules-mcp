"""Python-vs-Lean 4.36.0 differential parity for Cap. 656 Stablecoins Ordinance (#190)."""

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
from hk_rules_mcp.rules.cap656_stablecoin_frs import (
    INVESTOR_CLASSES,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_BPS,
    MAX_DAYS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_stablecoin_frs_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}
CAPITAL_FLOOR = 2_500_000_000


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap656-stablecoin-frs", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    return [
        args["assessment_date"],
        _b(args["issued_in_hk"]),
        _b(args["references_hkd"]),
        _b(args.get("is_authorized_institution", False)),
        str(args.get("paid_up_capital_cents", 0)),
        str(args.get("approved_resources_cents", 0)),
        str(args.get("reserve_market_value_cents", 0)),
        str(args.get("circulating_active_par_cents", 0)),
        str(args.get("frozen_par_cents", 0)),
        _b(args.get("reserve_in_segregated_trust", True)),
        str(args.get("redemption_settlement_business_days", 1)),
        _b(args.get("ma_approved_redemption_extension", False)),
        _b(args.get("redemption_at_par", True)),
        str(args.get("holder_yield_bps", 0)),
        _b(args.get("is_permitted_offeror", True)),
        _b(args.get("is_hkma_licensed_frs", False)),
        _b(args.get("is_ma_exempt", False)),
        args.get("investor_class", "retail"),
        _b(args.get("unauthorized_advertising", False)),
        str(args.get("continuing_offence_days", 0)),
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def test_cap656_vectors_parity(lean_bin: Path) -> None:
    vec_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap656_stablecoin_frs.json").read_text(encoding="utf-8"))
    cases = [v["input"] for v in vec_doc["vectors"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap656_boundary_and_fuzz_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {
            "assessment_date": "2025-07-31",
            "issued_in_hk": True,
            "references_hkd": True,
            "paid_up_capital_cents": 0,
            "unauthorized_advertising": True,
            "continuing_offence_days": MAX_DAYS,
        },
        {
            "assessment_date": "2025-08-01",
            "issued_in_hk": False,
            "references_hkd": True,
            "paid_up_capital_cents": CAPITAL_FLOOR - 1,
            "reserve_market_value_cents": 100,
            "circulating_active_par_cents": 100,
            "frozen_par_cents": 1,
            "holder_yield_bps": 1,
            "redemption_settlement_business_days": 2,
            "is_hkma_licensed_frs": True,
            "continuing_offence_days": 3,
        },
        {
            "assessment_date": "2100-12-31",
            "issued_in_hk": True,
            "references_hkd": True,
            "paid_up_capital_cents": MAX_AMOUNT_CENTS,
            "approved_resources_cents": MAX_AMOUNT_CENTS,
            "reserve_market_value_cents": MAX_AMOUNT_CENTS,
            "circulating_active_par_cents": MAX_AMOUNT_CENTS,
            "frozen_par_cents": MAX_AMOUNT_CENTS,
            "holder_yield_bps": MAX_BPS,
            "redemption_settlement_business_days": MAX_DAYS,
            "continuing_offence_days": MAX_DAYS,
            "unauthorized_advertising": True,
        },
    ]

    rng = random.Random(656_2025)
    for _ in range(40):
        date = rng.choice(["1900-01-01", "2025-07-31", "2025-08-01", "2026-06-15", "2027-01-01"])
        active = rng.choice([0, 1, 1_000_000_000, CAPITAL_FLOOR, 10_000_000_000])
        frozen = rng.choice([0, 1, 500_000_000])
        mv = rng.choice([0, active, active + frozen - 1 if active + frozen > 0 else 0, active + frozen, active + frozen + 100])
        cases.append(
            {
                "assessment_date": date,
                "issued_in_hk": rng.choice([False, True]),
                "references_hkd": rng.choice([False, True]),
                "is_authorized_institution": rng.choice([False, True]),
                "paid_up_capital_cents": rng.choice([0, CAPITAL_FLOOR - 1, CAPITAL_FLOOR, CAPITAL_FLOOR + 1, 1_500_000_000]),
                "approved_resources_cents": rng.choice([0, 1_000_000_000, 1_000_000_001]),
                "reserve_market_value_cents": mv,
                "circulating_active_par_cents": active,
                "frozen_par_cents": frozen,
                "reserve_in_segregated_trust": rng.choice([False, True]),
                "redemption_settlement_business_days": rng.choice([0, 1, 2, 10]),
                "ma_approved_redemption_extension": rng.choice([False, True]),
                "redemption_at_par": rng.choice([False, True]),
                "holder_yield_bps": rng.choice([0, 1, 250]),
                "is_permitted_offeror": rng.choice([False, True]),
                "is_hkma_licensed_frs": rng.choice([False, True]),
                "is_ma_exempt": rng.choice([False, True]),
                "investor_class": rng.choice(INVESTOR_CLASSES),
                "unauthorized_advertising": rng.choice([False, True]),
                "continuing_offence_days": rng.choice([0, 1, 30]),
            }
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap656_cli_rejects_malformed_inputs(lean_bin: Path) -> None:
    base = _to_cli_args(
        {
            "assessment_date": "2025-08-01",
            "issued_in_hk": True,
            "references_hkd": True,
        }
    )

    mutations: list[tuple[int, str]] = [
        (0, "2025-8-1"),
        (0, " 2025-08-01"),
        (0, "1899-12-31"),
        (0, "2101-01-01"),
        (1, "1"),
        (2, "yes"),
        (4, "1_000"),
        (4, "-1"),
        (4, str(MAX_AMOUNT_CENTS + 1)),
        (10, str(MAX_DAYS + 1)),
        (13, str(MAX_BPS + 1)),
        (17, "unknown_class"),
        (19, str(MAX_DAYS + 1)),
    ]
    for idx, bad_val in mutations:
        mutated = list(base)
        mutated[idx] = bad_val
        code, body = _run_lean(lean_bin, mutated)
        assert code == 1, (idx, bad_val, body)
        assert body["ok"] is False

    # Wrong arity exits 1 with usage on stderr
    proc = subprocess.run(
        [str(lean_bin), "cap656-stablecoin-frs", "only-one"],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 1
    assert proc.stderr.strip()


def test_cap656_tier3_theorem_list_consistent() -> None:
    assert len(LEAN_THEOREMS) == 8
    kinds = json.loads((REPO_ROOT / "hk_rules_mcp" / "lean_kinds" / "cap656_stablecoin_frs.json").read_text(encoding="utf-8"))
    assert set(kinds.keys()) == set(LEAN_THEOREMS)
    assert set(kinds.values()) == {"general_property"}
