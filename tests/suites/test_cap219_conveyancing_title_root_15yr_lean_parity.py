"""Python-vs-Lean 4.36.0 differential parity for Cap. 219 title root & deed formalities (#421)."""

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
from hk_rules_mcp.rules.cap219_conveyancing_title_root_15yr import (
    DISPOSITION_KINDS,
    LEAN_THEOREMS,
    MAX_LEASE_MONTHS,
    MAX_PREMIUM_CENTS,
    ROOT_DOC_TYPES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap219_title_root_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        binary = Path(override)
    else:
        base = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        binary = base if base.is_file() else base.with_suffix(".exe")
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap219-title-root", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    return [
        args["contract_date"],
        args["government_lease_date"],
        args["root_doc_date"],
        args["root_doc_type"],
        _b(args["root_deals_with_whole_estate"]),
        _b(args["chain_unbroken"]),
        _b(args["contract_in_writing"]),
        _b(args["contract_signed_by_party_charged"]),
        _b(args["part_performance_or_court_sale"]),
        args["disposition_kind"],
        _b(args["instrument_executed_by_deed"]),
        str(args["lease_term_months"]),
        _b(args["lease_in_possession"]),
        _b(args["lease_at_best_rent"]),
        str(args["lease_premium_cents"]),
        args["execution_doc_date"],
        _b(args["executed_by_corporation"]),
        _b(args["appears_duly_executed"]),
        _b(args["attested_by_potential_officers"]),
        _b(args["contrary_proof_exists"]),
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def test_cap219_lean_parity_all_vectors(lean_bin: Path) -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap219_conveyancing_title_root_15yr.json").read_text(encoding="utf-8")
    )
    vectors = vec_doc["vectors"]
    assert len(vectors) >= 12
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_assert_parity, lean_bin, v["input"]) for v in vectors]
        for fut in futs:
            fut.result()


def test_cap219_lean_parity_fuzz(lean_bin: Path) -> None:
    rng = random.Random(219421)
    cases: list[dict[str, Any]] = []
    for _ in range(40):
        c_year = rng.choice([1984, 1988, 2003, 2010, 2024, 2026])
        c_month = 11 if c_year == 1984 else (6 if c_year == 1988 else rng.choice([2, 5, 6, 12]))
        c_day = 29 if (c_year == 2024 and c_month == 2) else rng.choice([1, 2, 3, 8, 9, 15])
        c_date = f"{c_year:04d}-{c_month:02d}-{c_day:02d}"
        g_year = rng.randint(1950, c_year)
        g_date = f"{g_year:04d}-01-01"
        r_year = rng.randint(g_year, c_year)
        r_type = rng.choice(list(ROOT_DOC_TYPES))
        r_date = g_date if r_type == "government_lease" else f"{r_year:04d}-01-01"
        e_year = rng.randint(g_year, c_year)
        e_date = f"{e_year:04d}-01-01"
        disp = rng.choice(list(DISPOSITION_KINDS))
        is_lease = disp == "lease"
        term = rng.choice([1, 12, 35, 36, 37, 120]) if is_lease else 0
        in_poss = rng.choice([True, False]) if is_lease else False
        best_rent = rng.choice([True, False]) if is_lease else False
        prem = rng.choice([0, 1, 50_000, MAX_PREMIUM_CENTS]) if is_lease else 0
        cases.append(
            {
                "contract_date": c_date,
                "government_lease_date": g_date,
                "root_doc_date": r_date,
                "root_doc_type": r_type,
                "root_deals_with_whole_estate": rng.choice([True, False]),
                "chain_unbroken": rng.choice([True, False]),
                "contract_in_writing": rng.choice([True, False]),
                "contract_signed_by_party_charged": rng.choice([True, False]),
                "part_performance_or_court_sale": rng.choice([True, False]),
                "disposition_kind": disp,
                "instrument_executed_by_deed": rng.choice([True, False]),
                "lease_term_months": term,
                "lease_in_possession": in_poss,
                "lease_at_best_rent": best_rent,
                "lease_premium_cents": prem,
                "execution_doc_date": e_date,
                "executed_by_corporation": rng.choice([True, False]),
                "appears_duly_executed": rng.choice([True, False]),
                "attested_by_potential_officers": rng.choice([True, False]),
                "contrary_proof_exists": rng.choice([True, False]),
            }
        )
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_assert_parity, lean_bin, c) for c in cases]
        for fut in futs:
            fut.result()


def test_cap219_lean_rejects_bad_cli_inputs(lean_bin: Path) -> None:
    good = _to_cli_args(
        {
            "contract_date": "2026-06-15",
            "government_lease_date": "1975-01-10",
            "root_doc_date": "2011-06-15",
            "root_doc_type": "assignment",
            "root_deals_with_whole_estate": True,
            "chain_unbroken": True,
            "contract_in_writing": True,
            "contract_signed_by_party_charged": True,
            "part_performance_or_court_sale": False,
            "disposition_kind": "lease",
            "instrument_executed_by_deed": False,
            "lease_term_months": 36,
            "lease_in_possession": True,
            "lease_at_best_rent": True,
            "lease_premium_cents": 0,
            "execution_doc_date": "2011-06-15",
            "executed_by_corporation": True,
            "appears_duly_executed": True,
            "attested_by_potential_officers": True,
            "contrary_proof_exists": False,
        }
    )
    bad_mutations = [
        (0, " 2026-06-15"),
        (0, "2026-06-15 "),
        (0, "1984-10-31"),
        (1, "2026-06-16"),
        (2, "1975-01-09"),
        (3, "unknown_root"),
        (11, "036"),  # leading zero rejected
        (11, "0"),  # lease_term_months < 1 for lease rejected
        (11, str(MAX_LEASE_MONTHS + 1)),
        (14, "01"),  # leading zero rejected
        (14, str(MAX_PREMIUM_CENTS + 1)),
        (15, "2026-06-16"),
        (19, "yes"),
    ]
    for idx, val in bad_mutations:
        mutated = list(good)
        mutated[idx] = val
        code, resp = _run_lean(lean_bin, mutated)
        assert code == 1 and resp["ok"] is False, (idx, val, code, resp)

    # Sanity check theorem names stay aligned
    code, ok_resp = _run_lean(lean_bin, good)
    assert code == 0 and ok_resp["lean_theorems"] == list(LEAN_THEOREMS)
