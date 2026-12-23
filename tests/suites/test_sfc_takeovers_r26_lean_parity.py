"""Python-vs-Lean 4.36.0 differential parity for SFC Takeovers Code Rule 26.1 (#180).

Compares the whole `hk_sfc_takeovers_r26_eval` receipt against `hk-rules sfc-takeovers-r26 ...`,
excluding only Python-layer metadata keys and verifying the Tier 1 step-down past `covered_until`.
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

from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.sfc_takeovers_r26 import (
    LEAN_THEOREMS,
    MAX_CONCERT_PARTY_MEMBERS,
    MAX_SHARES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_sfc_takeovers_r26_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_covered_until",
    "schedule_coverage_complete",
    "schedule_coverage_warning",
}
COVERED_UNTIL = "2027-03-31"
DEFAULT_DATE = "2026-12-18"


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
        [str(binary), "sfc-takeovers-r26", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    members = args.get("concert_party_member_shares", [])
    acq_ind = args.get("acquirer_acquired_voting_shares")
    low12 = args.get("trailing_12m_lowest_collective_voting_shares")
    return [
        args.get("transaction_date", DEFAULT_DATE),
        str(args["total_voting_shares"]),
        str(args["pre_tx_acquirer_voting_shares"]),
        str(args.get("pre_tx_concert_parties_voting_shares", 0)),
        ",".join(map(str, members)) if members else "none",
        str(args["acquired_voting_shares"]),
        str(acq_ind) if acq_ind is not None else "none",
        str(low12) if low12 is not None else "none",
        "true" if args.get("whitewash_waiver_granted", False) else "false",
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    covered = args.get("transaction_date", DEFAULT_DATE) <= COVERED_UNTIL
    assert py["schedule_coverage_complete"] is covered
    if not covered:
        assert py["verification_tier"] == "tier1_official_vectors"
        lean["verification_tier"] = "tier1_official_vectors"
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def _assert_all(binary: Path, cases: list[dict[str, Any]]) -> None:
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda args: _assert_parity(binary, args), cases))


def test_sfc_takeovers_r26_tier3_metadata() -> None:
    args = {
        "transaction_date": COVERED_UNTIL,
        "total_voting_shares": 1_000_000,
        "pre_tx_acquirer_voting_shares": 290_000,
        "acquired_voting_shares": 10_000,
    }
    res = execute_tool(TOOL, args)
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert set(res["lean_theorem_kinds"].values()) == {"general_property"}


@pytest.mark.parametrize(
    ("date", "tier", "covered"),
    [(COVERED_UNTIL, "tier3_lean4_proved", True), ("2027-04-01", "tier1_official_vectors", False)],
)
def test_sfc_takeovers_r26_step_down_past_coverage(lean_bin: Path, date: str, tier: str, covered: bool) -> None:
    args = {
        "transaction_date": date,
        "total_voting_shares": 1_000_000,
        "pre_tx_acquirer_voting_shares": 290_000,
        "acquired_voting_shares": 10_000,
    }
    _assert_parity(lean_bin, args)
    res = execute_tool(TOOL, args)
    assert res["mandatory_offer_required"] is True
    assert res["verification_tier"] == tier
    assert res["schedule_coverage_complete"] is covered
    assert ("schedule_coverage_warning" in res) is (not covered)


def test_sfc_takeovers_r26_parity_vectors_and_boundaries(lean_bin: Path) -> None:
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "sfc_takeovers_r26.json").read_text("utf-8"))
    cases: list[dict[str, Any]] = [v["input"] for v in suite["vectors"]]

    # 2001-10-19 cutoff routing: 30%/2% vs pre-2001 35%/5%
    for tx_date in ("2001-10-18", "2001-10-19", "2026-12-18", "2027-03-31", "2027-04-01"):
        for pre, acq in (
            (299_999, 0),
            (299_999, 1),
            (300_000, 19_999),
            (300_000, 20_000),
            (300_000, 20_001),
            (349_999, 1),
            (350_000, 50_000),
            (350_000, 50_001),
            (499_999, 20_000),
            (499_999, 20_001),
            (500_000, 20_000),
            (500_000, 20_001),
            (500_001, 20_001),
            (500_001, 499_999),
        ):
            cases.append(
                {
                    "transaction_date": tx_date,
                    "total_voting_shares": 1_000_000,
                    "pre_tx_acquirer_voting_shares": pre,
                    "acquired_voting_shares": acq,
                }
            )

    # Note 11 disposal resets, clamping to min_band_shares, and whitewash invariance
    for low12 in (240_000, 299_999, 300_000, 310_000, 330_000):
        for pre in (290_000, 330_000, 350_000):
            if low12 > pre:
                continue
            for acq in (0, 1, 10_000, 20_000, 20_001):
                for ww in (False, True):
                    cases.append(
                        {
                            "transaction_date": DEFAULT_DATE,
                            "total_voting_shares": 1_000_000,
                            "pre_tx_acquirer_voting_shares": pre,
                            "acquired_voting_shares": acq,
                            "trailing_12m_lowest_collective_voting_shares": low12,
                            "whitewash_waiver_granted": ww,
                        }
                    )

    # Prime / non-divisible denominators and small denominators (1, 2, 3, 4, 10_000_003)
    for n_total in (1, 2, 3, 4, 7, 101, 10_000_003):
        for pre in {0, n_total // 4, (30 * n_total) // 100, (30 * n_total + 99) // 100, n_total // 2, min(n_total, n_total // 2 + 1)}:
            if pre > n_total:
                continue
            for acq in {0, 1, n_total - pre}:
                if pre + acq <= n_total:
                    cases.append(
                        {
                            "transaction_date": DEFAULT_DATE,
                            "total_voting_shares": n_total,
                            "pre_tx_acquirer_voting_shares": pre,
                            "acquired_voting_shares": acq,
                        }
                    )

    # Concert-party member list (exact 50 items) + individual acquirer crossing diagnostic
    cases.append(
        {
            "transaction_date": DEFAULT_DATE,
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 200_000,
            "pre_tx_concert_parties_voting_shares": 49_000,
            "concert_party_member_shares": [1_000] * MAX_CONCERT_PARTY_MEMBERS,
            "acquired_voting_shares": 1_000,
            "acquirer_acquired_voting_shares": 0,
        }
    )
    cases.append(
        {
            "transaction_date": DEFAULT_DATE,
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 280_000,
            "pre_tx_concert_parties_voting_shares": 250_000,
            "acquired_voting_shares": 30_000,
            "acquirer_acquired_voting_shares": 30_000,
        }
    )
    # Near MAX_SHARES boundary (verifies zero overflow / zero float precision loss)
    cases.append(
        {
            "transaction_date": DEFAULT_DATE,
            "total_voting_shares": MAX_SHARES,
            "pre_tx_acquirer_voting_shares": 3 * (MAX_SHARES // 10),
            "acquired_voting_shares": 2 * (MAX_SHARES // 100) + 1,
        }
    )

    # Randomized fuzzing across both regimes
    rng = random.Random(261)
    for _ in range(150):
        tx_date = rng.choice(("2000-06-15", "2001-10-18", "2001-10-19", "2026-12-18", "2027-04-01"))
        total = rng.choice((rng.randint(1, 500), rng.randint(10_000, 10_000_000), rng.randint(10**12, MAX_SHARES)))
        pre_acq = rng.randint(0, total)
        rem1 = total - pre_acq
        pre_conc = rng.randint(0, rem1 // 2) if rng.random() < 0.5 else 0
        rem2 = rem1 - pre_conc
        n_mem = rng.randint(0, 6)
        members: list[int] = []
        for _ in range(n_mem):
            m = rng.randint(0, rem2 // (n_mem + 1))
            members.append(m)
            rem2 -= m
        pre_coll = pre_acq + pre_conc + sum(members)
        acq = rng.randint(0, total - pre_coll)
        case: dict[str, Any] = {
            "transaction_date": tx_date,
            "total_voting_shares": total,
            "pre_tx_acquirer_voting_shares": pre_acq,
            "pre_tx_concert_parties_voting_shares": pre_conc,
            "concert_party_member_shares": members,
            "acquired_voting_shares": acq,
            "whitewash_waiver_granted": rng.choice((False, True)),
        }
        if rng.random() < 0.5:
            case["trailing_12m_lowest_collective_voting_shares"] = rng.randint(0, pre_coll)
        if rng.random() < 0.5:
            case["acquirer_acquired_voting_shares"] = rng.randint(0, acq)
        cases.append(case)

    _assert_all(lean_bin, cases)


VALID_CLI = ["2026-12-18", "1000000", "250000", "0", "none", "10000", "none", "none", "false"]


@pytest.mark.parametrize(
    ("position", "bad"),
    [
        (0, "2026-02-30"),
        (0, " 2026-12-18 "),
        (0, "2026-1-01"),
        (0, "2101-01-01"),
        (1, "0"),
        (1, "-1"),
        (1, "1_000"),
        (1, str(MAX_SHARES + 1)),
        (2, "1000001"),
        (2, "12.5"),
        (3, "800000"),
        (4, ""),
        (4, "100,,200"),
        (4, ",".join(["1"] * (MAX_CONCERT_PARTY_MEMBERS + 1))),
        (5, "800000"),
        (6, "10001"),
        (7, "250001"),
        (7, "-5"),
        (8, "yes"),
        (8, "0"),
    ],
)
def test_sfc_takeovers_r26_lean_cli_rejects_malformed_input(lean_bin: Path, position: int, bad: str) -> None:
    args = list(VALID_CLI)
    args[position] = bad
    code, out = _run_lean(lean_bin, args)
    assert code == 1 and out["ok"] is False and out["error"]
