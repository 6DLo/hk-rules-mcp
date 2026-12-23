"""Python-vs-Lean 4.36.0 differential parity for the Cap. 112 R&D deduction and patent box (#163).

Compares the whole `hk_rd_patent_box_eval` output with `hk-rules rd-patent-box ...`, except the fields only the
Python tool layer adds. `_statutory_figures` recomputes eight fields with fractions from Schedule 45 s.13,
Schedule 17FD ss.3, 10 and 12, s.14(2), (3) and (5) and Schedules 8 to 8B. It shares two choices with the tool: P is
rounded down to a cent before tax is worked out, and the R&D fraction is 0 when nothing was spent.
"""

from __future__ import annotations

from fractions import Fraction
from itertools import product
import json
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap112_rd_patent_box import (
    ENTITY_TYPES,
    IP_ASSET_TYPES,
    LEAN_THEOREMS,
    MAX_CENTS_BOUND,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOL = "hk_rd_patent_box_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_covered_until",
    "schedule_coverage_complete",
    "schedule_coverage_warning",
}
LAST_COVERED_YEAR = 2026
BAND = 200_000_000  # HK$2M: the Type B 300% tier and the two-tiered profits band

# CLI argument order, with the tool's own defaults (the year has none).
DEFAULTS: dict[str, Any] = {
    "year_of_assessment_start": 2025,
    "entity_type": "corporation",
    "type_b_hk_direct_or_dlri_rd_cents": 0,
    "type_a_other_qualifying_rd_cents": 0,
    "non_qualifying_or_subsidised_rd_cents": 0,
    "patent_box_elected": False,
    "ip_asset_type": "patent",
    "eligible_ip_assessable_profits_cents": 0,
    "nexus_eligible_rd_expenditure_cents": 0,
    "nexus_non_eligible_expenditure_cents": 0,
    "other_non_ip_assessable_profits_cents": 0,
    "two_tiered_otherwise_available": True,
}
AMOUNT_FIELDS = [k for k in DEFAULTS if k.endswith("_cents")]


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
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
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "rd-patent-box", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _cli_args(case: dict[str, Any]) -> list[str]:
    merged = {**DEFAULTS, **case}
    assert merged.keys() == DEFAULTS.keys(), f"unknown field in {case}"
    return [str(int(v)) if isinstance(v, bool) else str(v) for v in merged.values()]


def _statutory_figures(case: dict[str, Any]) -> dict[str, Any]:
    """Figures worked out from the statute, separately from both implementations."""
    c = {**DEFAULTS, **case}
    type_b = c["type_b_hk_direct_or_dlri_rd_cents"]
    deduction = type_b * 3 if type_b <= BAND else BAND * 3 + (type_b - BAND) * 2
    standard = Fraction(165, 1000) if c["entity_type"] == "corporation" else Fraction(15, 100)
    ip_profits, other = c["eligible_ip_assessable_profits_cents"], c["other_non_ip_assessable_profits_cents"]
    eligible, non_eligible = c["nexus_eligible_rd_expenditure_cents"], c["nexus_non_eligible_expenditure_cents"]
    fraction = Fraction(0)
    if eligible:
        fraction = min(Fraction(1), Fraction(13, 10) * eligible / (eligible + non_eligible))
    applies = (
        c["patent_box_elected"]
        and c["year_of_assessment_start"] >= 2023
        and c["ip_asset_type"] in ("patent", "plant_variety_right", "copyrighted_software")
    )
    total = ip_profits + other
    portion = int(ip_profits * fraction) if applies else 0
    # s.14(5) names only corporations; Schedule 8A keeps applying to anyone else's s.14 profits.
    excluded = applies and c["entity_type"] == "corporation"

    def section_14_tax(profits: int, two_tiered: bool) -> Fraction:
        return profits * standard - (min(profits, BAND) * standard / 2 if two_tiered else 0)

    two_tiered = c["two_tiered_otherwise_available"]
    without = section_14_tax(total, two_tiered)
    tax = portion * Fraction(5, 100) + section_14_tax(total - portion, two_tiered and not excluded)
    return {
        "total_sch45_rd_deduction_cents": deduction + c["type_a_other_qualifying_rd_cents"],
        "patent_box_active": applies,
        "two_tiered_disqualified_by_s14_5": excluded,
        "nexus_ratio_bps": int(fraction * 10_000),
        "concessionary_ip_profits_cents": portion,
        "baseline_no_patent_box_tax_cents": int(without),
        "effective_profits_tax_cents": int(tax),
        "patent_box_net_tax_saving_vs_baseline_cents": int(without) - int(tax),
    }


def _assert_parity(binary: Path, **case: Any) -> dict[str, Any]:
    py = execute_tool(TOOL, {**DEFAULTS, **case})
    code, lean = _run_lean(binary, _cli_args(case))
    assert code == 0, (case, lean)
    # Coverage is checked in the Python tool layer. Past it the tier drops, and nothing else may differ from Lean.
    covered = {**DEFAULTS, **case}["year_of_assessment_start"] <= LAST_COVERED_YEAR
    assert py["schedule_coverage_complete"] is covered
    if not covered:
        assert py["verification_tier"] == "tier1_official_vectors"
        lean["verification_tier"] = "tier1_official_vectors"
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, case
    expected = _statutory_figures(case)
    assert {k: py[k] for k in expected} == expected, case
    return py


def test_cap112_rd_patent_box_tier3_metadata() -> None:
    res = execute_tool(TOOL, DEFAULTS)
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert all(LEAN_THEOREM_KINDS[name] == GENERAL_PROPERTY for name in LEAN_THEOREMS)


def test_cap112_rd_patent_box_example_29_year_2_rounds_to_published_fraction() -> None:
    # IRD Example 29, Year 2: 600 x 1.3 / 900, published as 0.87.
    res = execute_tool(
        TOOL,
        {
            **DEFAULTS,
            "nexus_eligible_rd_expenditure_cents": 60_000,
            "nexus_non_eligible_expenditure_cents": 30_000,
        },
    )
    assert res["nexus_ratio_bps"] == 8_666
    assert (res["nexus_ratio_bps"] + 50) // 100 == 87


def test_cap112_rd_patent_box_parity_vectors_and_ird_examples(lean_bin: Path) -> None:
    vectors = REPO_ROOT / "vectors"
    cases = json.loads((vectors / "suites/cap112_rd_patent_box.json").read_text(encoding="utf-8"))["vectors"]
    oracle = vectors / "statute_oracle/ird_rd_patent_box_examples.json"
    cases += json.loads(oracle.read_text(encoding="utf-8"))["examples"]
    assert len(cases) >= 13
    for vec in cases:
        _assert_parity(lean_bin, **vec["input"])


def test_cap112_rd_patent_box_parity_deduction_tier_edges(lean_bin: Path) -> None:
    for spend in (0, 1, BAND - 1, BAND, BAND + 1, 5 * BAND, MAX_CENTS_BOUND):
        _assert_parity(
            lean_bin,
            type_b_hk_direct_or_dlri_rd_cents=spend,
            type_a_other_qualifying_rd_cents=7,
            non_qualifying_or_subsidised_rd_cents=spend,
        )


def test_cap112_rd_patent_box_parity_fraction_cap_edges(lean_bin: Path) -> None:
    # The cap binds exactly when NE is at most 30% of EE.
    for eligible in (0, 1, 3, 10, 100, 1_000_003, 10**15):
        limit = 3 * eligible // 10
        for non_eligible in sorted({0, 1, max(limit - 1, 0), limit, limit + 1, 9 * eligible + 1}):
            for profits in (0, 1, 99, 131_000_001, MAX_CENTS_BOUND):
                res = _assert_parity(
                    lean_bin,
                    patent_box_elected=True,
                    eligible_ip_assessable_profits_cents=profits,
                    nexus_eligible_rd_expenditure_cents=eligible,
                    nexus_non_eligible_expenditure_cents=non_eligible,
                )
                assert res["nexus_uplift_capped_at_100pct"] is (eligible > 0 and 10 * non_eligible <= 3 * eligible)


def test_cap112_rd_patent_box_parity_election_gates_and_two_tiered_band(lean_bin: Path) -> None:
    for elected, asset, year in product((False, True), IP_ASSET_TYPES, (2018, 2022, 2023, 2026)):
        _assert_parity(
            lean_bin,
            year_of_assessment_start=year,
            patent_box_elected=elected,
            ip_asset_type=asset,
            eligible_ip_assessable_profits_cents=300_000_000,
            nexus_eligible_rd_expenditure_cents=2,
            nexus_non_eligible_expenditure_cents=5,
        )
    for entity, two_tier, elected, other in product(
        ENTITY_TYPES, (False, True), (False, True), (0, 1, BAND - 1, BAND, BAND + 1, BAND + 607)
    ):
        _assert_parity(
            lean_bin,
            entity_type=entity,
            two_tiered_otherwise_available=two_tier,
            patent_box_elected=elected,
            other_non_ip_assessable_profits_cents=other,
        )


def test_cap112_rd_patent_box_election_cost_bound_is_reached(lean_bin: Path) -> None:
    # HK$2M of IP profits with no eligible R&D: a corporation gives up the 8.25% band and gains nothing.
    case = {
        "patent_box_elected": True,
        "eligible_ip_assessable_profits_cents": BAND,
        "nexus_non_eligible_expenditure_cents": 1,
    }
    corporation = _assert_parity(lean_bin, **case)
    assert corporation["patent_box_net_tax_saving_vs_baseline_cents"] == -16_500_000
    other = _assert_parity(lean_bin, entity_type="unincorporated", **case)
    assert other["patent_box_net_tax_saving_vs_baseline_cents"] == 0


def test_cap112_s14_5_excludes_only_corporations(lean_bin: Path) -> None:
    # HK$1M of fully qualifying IP profits and HK$2M of other profits.
    case = {
        "patent_box_elected": True,
        "eligible_ip_assessable_profits_cents": 100_000_000,
        "nexus_eligible_rd_expenditure_cents": 10_000,
        "other_non_ip_assessable_profits_cents": BAND,
    }
    for entity, two_tiered, excluded, baseline, tax in (
        ("corporation", True, True, 33_000_000, 38_000_000),
        ("corporation", False, True, 49_500_000, 38_000_000),
        ("unincorporated", True, False, 30_000_000, 20_000_000),
        ("unincorporated", False, False, 45_000_000, 35_000_000),
    ):
        res = _assert_parity(lean_bin, entity_type=entity, two_tiered_otherwise_available=two_tiered, **case)
        assert res["two_tiered_disqualified_by_s14_5"] is excluded
        assert res["baseline_no_patent_box_tax_cents"] == baseline
        assert res["effective_profits_tax_cents"] == tax


@pytest.mark.parametrize("year", [LAST_COVERED_YEAR, LAST_COVERED_YEAR + 1, 2099, 2100])
def test_cap112_rd_patent_box_receipt_steps_down_past_coverage(lean_bin: Path, year: int) -> None:
    res = _assert_parity(
        lean_bin,
        year_of_assessment_start=year,
        patent_box_elected=True,
        eligible_ip_assessable_profits_cents=1_000_000,
        nexus_eligible_rd_expenditure_cents=1,
    )
    covered = year <= LAST_COVERED_YEAR
    assert res["schedule_coverage_complete"] is covered
    assert res["verification_tier"] == ("tier3_lean4_proved" if covered else "tier1_official_vectors")
    assert ("schedule_coverage_warning" in res) is (not covered)


def test_cap112_rd_patent_box_parity_random_cases(lean_bin: Path) -> None:
    rng = random.Random(163)
    seen: set[tuple[bool, bool]] = set()
    for _ in range(500):
        case: dict[str, Any] = {
            "year_of_assessment_start": rng.choice((2018, 2022, 2023, 2024, 2025, 2026, 2027, 2100)),
            "entity_type": rng.choice(ENTITY_TYPES),
            "ip_asset_type": rng.choice((*IP_ASSET_TYPES[:3], *IP_ASSET_TYPES)),
            "patent_box_elected": rng.random() < 0.8,
            "two_tiered_otherwise_available": rng.random() < 0.5,
        }
        for field in AMOUNT_FIELDS:
            case[field] = rng.randint(0, rng.choice((0, 50, 10_000_000, 400_000_000, MAX_CENTS_BOUND)))
        res = _assert_parity(lean_bin, **case)
        seen.add((res["patent_box_active"], res["nexus_uplift_capped_at_100pct"]))
    assert len(seen) == 4


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("year_of_assessment_start", "2017"),
        ("year_of_assessment_start", "2101"),
        ("year_of_assessment_start", "2_025"),
        ("year_of_assessment_start", ""),
        ("entity_type", "partnership"),
        ("ip_asset_type", "trade_secret"),
        ("patent_box_elected", "true"),
        ("two_tiered_otherwise_available", "2"),
        *((field, bad) for field in AMOUNT_FIELDS for bad in ("-1", "1.5", str(MAX_CENTS_BOUND + 1))),
    ],
)
def test_cap112_rd_patent_box_lean_cli_fails_closed(lean_bin: Path, field: str, value: str) -> None:
    args = _cli_args({})
    args[list(DEFAULTS).index(field)] = value
    code, out = _run_lean(lean_bin, args)
    assert code == 1
    assert out["ok"] is False
    assert out["error"]
