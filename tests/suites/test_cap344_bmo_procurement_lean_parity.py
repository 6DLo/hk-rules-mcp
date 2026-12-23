"""Python-vs-Lean 4.36.0 differential parity for Cap. 344 BMO procurement, quorum & audit (#162).

Compares the full `hk_cap344_bmo_procurement_eval` receipt against `hk-rules cap344-bmo-procurement`,
excluding only fields added by the Python tool layer (`fact_provenance`, `lean_theorem_kinds`,
and `schedule_coverage_*`) and verifying the `tier1_official_vectors` step-down past `covered_until`.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap344_bmo_procurement import (
    LEAN_THEOREMS,
    MAX_CENTS_BOUND,
    MAX_FLATS_BOUND,
    MAX_OWNERS_BOUND,
    PROCUREMENT_SUBJECTS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap344_bmo_procurement_eval"
COVERED_UNTIL = "2027-03-31"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_covered_until",
    "schedule_coverage_complete",
    "schedule_coverage_warning",
}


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
        [str(binary), "cap344-bmo-procurement", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    past = payload.get("past_annual_expenditures_cents")
    past_arg = "none" if past is None else ",".join(str(x) for x in past)
    budget = payload.get("annual_budget_cents")
    budget_arg = "none" if budget is None else str(budget)
    audit_max = payload.get("annual_income_or_expenditure_max_cents")
    audit_arg = "none" if audit_max is None else str(audit_max)
    return [
        str(payload["procurement_date"]),
        str(payload["procurement_amount_cents"]),
        str(payload.get("procurement_subject", "building_maintenance_or_works")),
        past_arg,
        budget_arg,
        str(payload["eligible_flats_excl_carparks"]),
        str(payload["total_owners"]),
        str(payload.get("owners_voting_in_person", 0)),
        str(payload.get("owners_voting_by_proxy", 0)),
        audit_arg,
    ]


def _assert_parity(binary: Path, payload: dict[str, Any]) -> dict[str, Any]:
    code, lean = _run_lean(binary, _to_cli_args(payload))
    assert code == 0, (payload, lean)
    py = execute_tool(TOOL, payload)
    covered = payload["procurement_date"] <= COVERED_UNTIL
    assert py["schedule_coverage_complete"] is covered
    if not covered:
        assert py["verification_tier"] == "tier1_official_vectors"
        lean["verification_tier"] = "tier1_official_vectors"
    else:
        assert py["verification_tier"] == "tier3_lean4_proved"
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, payload
    return py


def _assert_all(binary: Path, cases: list[dict[str, Any]]) -> None:
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda p: _assert_parity(binary, p), cases))


def test_cap344_tier3_metadata() -> None:
    res = execute_tool(
        TOOL,
        {
            "procurement_date": "2027-03-31",
            "procurement_amount_cents": 5_000_000,
            "past_annual_expenditures_cents": [50_000_000, 52_000_000],
            "eligible_flats_excl_carparks": 40,
            "total_owners": 40,
        },
    )
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert all(LEAN_THEOREM_KINDS[name] == GENERAL_PROPERTY for name in LEAN_THEOREMS)


@pytest.mark.parametrize(
    ("date", "tier", "covered"),
    [(COVERED_UNTIL, "tier3_lean4_proved", True), ("2027-04-01", "tier1_official_vectors", False)],
)
def test_cap344_receipt_steps_down_past_coverage(lean_bin: Path, date: str, tier: str, covered: bool) -> None:
    payload = {
        "procurement_date": date,
        "procurement_amount_cents": 25_000_000,
        "procurement_subject": "building_maintenance_or_works",
        "past_annual_expenditures_cents": [200_000_000, 210_000_000, 190_000_000],
        "eligible_flats_excl_carparks": 100,
        "total_owners": 100,
    }
    res = _assert_parity(lean_bin, payload)
    assert res["verification_tier"] == tier
    assert res["schedule_coverage_complete"] is covered
    assert ("schedule_coverage_warning" in res) is (not covered)


def test_cap344_parity_vectors(lean_bin: Path) -> None:
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap344_bmo_procurement.json").read_text("utf-8"))
    _assert_all(lean_bin, [v["input"] for v in suite["vectors"]])


def test_cap344_parity_threshold_sweeps_and_regime_cutoff(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = []
    dates = ("2025-07-12", "2025-07-13", "2026-06-01", COVERED_UNTIL, "2027-04-01")
    # 1. HK$10k, HK$200k, and non-terminating 3-yr avg 20% cross-multiplication cliffs across cutoffs & subjects
    amounts = (
        0,
        999_999,
        1_000_000,
        1_000_001,
        19_999_999,
        20_000_000,
        20_000_001,
        20_000_002,
    )
    for date, subj, amt in itertools.product(dates, PROCUREMENT_SUBJECTS, amounts):
        cases.append(
            {
                "procurement_date": date,
                "procurement_amount_cents": amt,
                "procurement_subject": subj,
                "past_annual_expenditures_cents": [100_000_000, 100_000_000, 100_000_001],
                "annual_budget_cents": 100_000_000,
                "eligible_flats_excl_carparks": 50,
                "total_owners": 50,
            }
        )

    # 2. LSMP HK$30k/flat boundary (threshold - 1, threshold, threshold + 1) across subjects & cutoffs
    flats = 80
    lsmp = 3_000_000 * flats
    for date, subj, amt in itertools.product(
        ("2025-07-12", "2025-07-13"), PROCUREMENT_SUBJECTS, (lsmp - 1, lsmp, lsmp + 1)
    ):
        cases.append(
            {
                "procurement_date": date,
                "procurement_amount_cents": amt,
                "procurement_subject": subj,
                "past_annual_expenditures_cents": [2_000_000_000],
                "annual_budget_cents": 2_000_000_000,
                "eligible_flats_excl_carparks": flats,
                "total_owners": flats,
                "owners_voting_in_person": 3,
                "owners_voting_by_proxy": 20,
            }
        )

    # 3. min(ceil(5% * owners), 100) voting floor & proxy exclusion + 100-owner cap
    for owners in (1, 19, 20, 21, 1980, 1981, 1999, 2000, 2001, 5000):
        req_in_person = min((5 * owners + 99) // 100, 100)
        for in_person in (max(0, req_in_person - 1), req_in_person):
            for proxy in (0, owners - in_person):
                cases.append(
                    {
                        "procurement_date": "2026-08-01",
                        "procurement_amount_cents": 3_000_000 * 10 + 1,
                        "procurement_subject": "building_maintenance_or_works",
                        "past_annual_expenditures_cents": [50_000_000],
                        "eligible_flats_excl_carparks": 10,
                        "total_owners": owners,
                        "owners_voting_in_person": in_person,
                        "owners_voting_by_proxy": proxy,
                    }
                )

    # 4. s.27 CPA audit boundaries: post-2025 HK$500k vs pre-2025 50 flats
    for audit_val in (49_999_999, 50_000_000, 50_000_001):
        cases.append(
            {
                "procurement_date": "2025-07-13",
                "procurement_amount_cents": 500_000,
                "past_annual_expenditures_cents": [10_000_000],
                "eligible_flats_excl_carparks": 12,
                "total_owners": 12,
                "annual_income_or_expenditure_max_cents": audit_val,
            }
        )
    for flat_count in (49, 50, 51):
        cases.append(
            {
                "procurement_date": "2025-07-12",
                "procurement_amount_cents": 500_000,
                "annual_budget_cents": 10_000_000,
                "eligible_flats_excl_carparks": flat_count,
                "total_owners": flat_count,
                "annual_income_or_expenditure_max_cents": 100_000_000,
            }
        )

    # 5. Fallback paths (past_exps omitted OR budget omitted) & upper bounds
    cases.append(
        {
            "procurement_date": "2026-06-01",
            "procurement_amount_cents": 10_000_001,
            "annual_budget_cents": 50_000_000,
            "eligible_flats_excl_carparks": 40,
            "total_owners": 40,
        }
    )
    cases.append(
        {
            "procurement_date": "2025-07-12",
            "procurement_amount_cents": 10_000_001,
            "past_annual_expenditures_cents": [50_000_000, 90_000_000],
            "eligible_flats_excl_carparks": 40,
            "total_owners": 40,
        }
    )
    cases.append(
        {
            "procurement_date": "2026-06-01",
            "procurement_amount_cents": MAX_CENTS_BOUND,
            "past_annual_expenditures_cents": [MAX_CENTS_BOUND, MAX_CENTS_BOUND, MAX_CENTS_BOUND],
            "annual_budget_cents": MAX_CENTS_BOUND,
            "eligible_flats_excl_carparks": MAX_FLATS_BOUND,
            "total_owners": MAX_OWNERS_BOUND,
            "owners_voting_in_person": 100,
            "owners_voting_by_proxy": MAX_OWNERS_BOUND - 100,
            "annual_income_or_expenditure_max_cents": MAX_CENTS_BOUND,
        }
    )
    _assert_all(lean_bin, cases)


def test_cap344_parity_random_fuzz(lean_bin: Path) -> None:
    rng = random.Random(344)
    cases: list[dict[str, Any]] = []
    for _ in range(200):
        date = rng.choice(("2025-07-12", "2025-07-13", "2026-01-15", "2027-03-31", "2027-04-01"))
        subj = rng.choice(PROCUREMENT_SUBJECTS)
        flats = rng.choice((1, 4, 50, 51, 80, 400, 2400, MAX_FLATS_BOUND))
        owners = rng.choice((1, 19, 20, 21, 50, 100, 1980, 1981, 2000, 5000, MAX_OWNERS_BOUND))
        in_person = rng.randint(0, min(owners, 150))
        proxy = rng.randint(0, owners - in_person)
        has_past = rng.choice((True, True, False))
        has_budget = True if not has_past else rng.choice((True, False))
        payload: dict[str, Any] = {
            "procurement_date": date,
            "procurement_amount_cents": rng.choice(
                (0, 1_000_000, 1_000_001, 20_000_000, 20_000_001, 3_000_000 * flats + rng.randint(-1, 1), rng.randint(0, 500_000_000))
            ),
            "procurement_subject": subj,
            "eligible_flats_excl_carparks": flats,
            "total_owners": owners,
            "owners_voting_in_person": in_person,
            "owners_voting_by_proxy": proxy,
        }
        if has_past:
            n_years = rng.randint(1, 3)
            payload["past_annual_expenditures_cents"] = [rng.randint(0, 1_000_000_000) for _ in range(n_years)]
        if has_budget:
            payload["annual_budget_cents"] = rng.randint(0, 1_000_000_000)
        if rng.choice((True, False)):
            payload["annual_income_or_expenditure_max_cents"] = rng.choice(
                (49_999_999, 50_000_000, 50_000_001, rng.randint(0, 100_000_000))
            )
        cases.append(payload)
    _assert_all(lean_bin, cases)


VALID_CLI = [
    "2026-05-01",
    "5000000",
    "building_maintenance_or_works",
    "50000000,52000000",
    "none",
    "40",
    "40",
    "0",
    "0",
    "none",
]


@pytest.mark.parametrize(
    ("position", "bad"),
    [
        (0, "2025-02-29"),
        (0, "2026-5-01"),
        (0, " 2026-05-01 "),
        (0, "2101-01-01"),
        (1, "-1"),
        (1, "1_000"),
        (1, "10.5"),
        (1, str(MAX_CENTS_BOUND + 1)),
        (2, "landscaping_only"),
        (3, ""),
        (3, "1,2,3,4"),
        (3, "100,,200"),
        (3, str(MAX_CENTS_BOUND + 1)),
        (4, "-1"),
        (4, str(MAX_CENTS_BOUND + 1)),
        (5, "0"),
        (5, str(MAX_FLATS_BOUND + 1)),
        (6, "0"),
        (6, str(MAX_OWNERS_BOUND + 1)),
        (7, "-1"),
        (7, str(MAX_OWNERS_BOUND + 1)),
        (8, "-1"),
        (8, str(MAX_OWNERS_BOUND + 1)),
        (9, "-1"),
        (9, str(MAX_CENTS_BOUND + 1)),
    ],
)
def test_cap344_lean_cli_rejects_malformed_input(lean_bin: Path, position: int, bad: str) -> None:
    args = list(VALID_CLI)
    args[position] = bad
    code, out = _run_lean(lean_bin, args)
    assert code == 1 and out["ok"] is False and out["error"]


def test_cap344_lean_cli_rejects_cross_field_invalid_inputs(lean_bin: Path) -> None:
    # Both past_annual_expenditures_cents and annual_budget_cents omitted
    both_missing = list(VALID_CLI)
    both_missing[3] = "none"
    both_missing[4] = "none"
    code, out = _run_lean(lean_bin, both_missing)
    assert code == 1 and out["ok"] is False

    # in_person + by_proxy > total_owners
    too_many_votes = list(VALID_CLI)
    too_many_votes[7] = "25"
    too_many_votes[8] = "16"
    code, out = _run_lean(lean_bin, too_many_votes)
    assert code == 1 and out["ok"] is False
