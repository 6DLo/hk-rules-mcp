"""Python-vs-Lean 4.36.0 differential parity for the Cap. 619 turnover exclusions and penalty ceiling (#180).

Compares the whole `hk_cap619_competition_eval` output with `hk-rules cap619-competition ...`, except the fields
only the Python tool layer adds and the Tier 1 step-down it applies past `covered_until`.
"""

from __future__ import annotations

import itertools
import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap619_competition_sme_gates import (
    CONDUCT_RULES,
    LEAN_THEOREMS,
    MAX_TURNOVER_CENTS,
    SACC_TYPES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap619_competition_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_covered_until",
    "schedule_coverage_complete",
    "schedule_coverage_warning",
}
COVERED_UNTIL = "2027-03-31"
S5_CEILING = 20_000_000_000
S6_CEILING = 4_000_000_000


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
        [str(binary), "cap619-competition", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    hk = args.get("hk_local_annual_turnovers_cents", [])
    code, lean = _run_lean(
        binary,
        [
            args.get("conduct_date", "2026-12-18"),
            args.get("conduct_rule", "both"),
            args.get("serious_anti_competitive_conduct", "none"),
            ",".join(map(str, args["undertaking_global_turnovers_cents"])),
            ",".join(map(str, hk)) or "none",
        ],
    )
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    # Coverage is checked in the Python tool layer. Past it the tier drops, and nothing else may differ from Lean.
    covered = args.get("conduct_date", "2026-12-18") <= COVERED_UNTIL
    assert py["schedule_coverage_complete"] is covered
    if not covered:
        assert py["verification_tier"] == "tier1_official_vectors"
        lean["verification_tier"] = "tier1_official_vectors"
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def _assert_all(binary: Path, cases: list[dict[str, Any]]) -> None:
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda args: _assert_parity(binary, args), cases))


def test_cap619_tier3_metadata() -> None:
    args = {"undertaking_global_turnovers_cents": [5_000_000_000], "conduct_date": "2027-03-31"}
    res = execute_tool(TOOL, args)
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert set(res["lean_theorem_kinds"].values()) == {"general_property"}


@pytest.mark.parametrize(
    ("date", "tier", "covered"),
    [(COVERED_UNTIL, "tier3_lean4_proved", True), ("2027-04-01", "tier1_official_vectors", False)],
)
def test_cap619_receipt_steps_down_past_coverage(lean_bin: Path, date: str, tier: str, covered: bool) -> None:
    args = {
        "conduct_date": date,
        "undertaking_global_turnovers_cents": [S5_CEILING + 1],
        "hk_local_annual_turnovers_cents": [1000],
    }
    _assert_parity(lean_bin, args)
    res = execute_tool(TOOL, args)
    assert res["s93_max_pecuniary_penalty_cents"] == 100
    assert res["verification_tier"] == tier
    assert res["schedule_coverage_complete"] is covered
    assert ("schedule_coverage_warning" in res) is (not covered)


def test_cap619_parity_vectors_and_exclusion_boundaries(lean_bin: Path) -> None:
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap619_competition_sme_gates.json").read_text("utf-8"))
    cases = [v["input"] for v in suite["vectors"]]
    # Each side of the HK$40M and HK$200M ceilings, on both sides of commencement and of the pinned horizon.
    parties = [[S6_CEILING + d] for d in (-1, 0, 1)]
    parties += [[S6_CEILING, S5_CEILING - S6_CEILING + d] for d in (-1, 0, 1)]
    parties += [[0], [S5_CEILING], [S5_CEILING + 1, 0], [S6_CEILING + 1, 1]]
    dates = ("2015-12-13", "2015-12-14", "2026-12-18", "2027-03-31", "2027-04-01")
    for date, rule, serious, turnovers in itertools.product(dates, CONDUCT_RULES, SACC_TYPES, parties):
        cases.append(
            {
                "conduct_date": date,
                "conduct_rule": rule,
                "serious_anti_competitive_conduct": serious,
                "undertaking_global_turnovers_cents": turnovers,
                "hk_local_annual_turnovers_cents": [109, 25, 99, 109],
            }
        )
    _assert_all(lean_bin, cases)


def test_cap619_parity_year_selection(lean_bin: Path) -> None:
    rng = random.Random(619)
    year_lists: list[list[int]] = [[], [9], [10], [19, 109], [1, 2, 3], [3, 2, 1], [7] * 15]
    year_lists += [list(p) for p in itertools.permutations([9, 10, 19, 20])]
    year_lists.append([MAX_TURNOVER_CENTS] * 15)
    for _ in range(300):
        top = rng.choice([12, 1_000, MAX_TURNOVER_CENTS])
        year_lists.append([rng.randint(0, top) for _ in range(rng.randint(0, 15))])
    base = {"undertaking_global_turnovers_cents": [30_000_000_000]}
    cases: list[dict[str, Any]] = [{**base, "hk_local_annual_turnovers_cents": ys} for ys in year_lists]
    cases.append({"undertaking_global_turnovers_cents": [MAX_TURNOVER_CENTS] * 50})
    _assert_all(lean_bin, cases)


def test_cap619_ceiling_matches_section_93_by_enumeration() -> None:
    # Independent of both implementations: the highest total over every choice of up to 3 years.
    rng = random.Random(93)
    for _ in range(300):
        years = [rng.randint(0, rng.choice([30, 10**12])) for _ in range(rng.randint(1, 8))]
        best = max(sum(y // 10 for y in c) for c in itertools.combinations(years, min(3, len(years))))
        args = {"undertaking_global_turnovers_cents": [30_000_000_000], "hk_local_annual_turnovers_cents": years}
        res = execute_tool(TOOL, args)
        assert res["s93_max_pecuniary_penalty_cents"] == best
        exact = sum(sorted(years)[-3:])  # 10 times the statutory ceiling
        assert 10 * best <= exact < 10 * (best + 3)


VALID = ["2026-12-18", "both", "none", "100,200", "none"]


@pytest.mark.parametrize(
    ("position", "bad"),
    [
        (0, "2026-02-30"),
        (0, "2026-2-03"),
        (0, "2101-01-01"),
        (1, "merger_rule"),
        (1, ""),
        (2, "resale_maintenance"),
        (3, "none"),
        (3, ""),
        (3, "100,,200"),
        (3, "-1"),
        (3, "1_000"),
        (3, "1.5"),
        (3, str(MAX_TURNOVER_CENTS + 1)),
        (3, ",".join(["1"] * 51)),
        (4, ""),
        (4, "abc"),
        (4, ",".join(["1"] * 16)),
    ],
)
def test_cap619_lean_cli_rejects_malformed_input(lean_bin: Path, position: int, bad: str) -> None:
    args = list(VALID)
    args[position] = bad
    code, out = _run_lean(lean_bin, args)
    assert code == 1 and out["ok"] is False and out["error"]
