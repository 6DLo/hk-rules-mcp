"""Python-vs-Lean 4.36.0 differential parity for Cap. 571 Part XV Disclosure of Interests (#180).

Compares the full `hk_cap571_doi_eval` receipt against `hk-rules cap571-doi ...`,
excluding only Python-layer metadata (`fact_provenance`, `lean_theorem_kinds`, and holiday coverage
guard fields) while verifying Tier 1 step-down when dates spill outside pinned holiday coverage.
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

from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.cap571_part_xv_doi import (
    HOLDER_CAPACITIES,
    HOLDER_ENTITY_TYPES,
    LEAN_THEOREMS,
    MAX_SHARE_COUNT,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap571_doi_eval"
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
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap571-doi", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _cli_args(args: dict[str, Any], hol_csv: str = HOLIDAY_CSV) -> list[str]:
    return [
        args["relevant_event_date"],
        args.get("holder_capacity", "substantial_shareholder"),
        args.get("holder_entity_type", "corporate"),
        "true" if args.get("is_initial_notification", False) else "false",
        str(args["issued_voting_shares"]),
        str(args["pre_long_shares"]),
        str(args["post_long_shares"]),
        str(args.get("pre_short_shares", 0)),
        str(args.get("post_short_shares", 0)),
        "true" if args.get("nature_of_long_interest_changed", False) else "false",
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


def test_cap571_doi_tier3_metadata() -> None:
    res = execute_tool(
        TOOL,
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": 1_000_000,
            "pre_long_shares": 49_999,
            "post_long_shares": 50_000,
        },
    )
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["holiday_coverage_complete"] is True
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert set(res["lean_theorem_kinds"].values()) == {"general_property"}


def test_cap571_doi_parity_vectors_and_boundary_cliffs(lean_bin: Path) -> None:
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap571_part_xv_doi.json").read_text("utf-8"))
    cases: list[dict[str, Any]] = [v["input"] for v in suite["vectors"]]

    den = 1_000_000
    long_pairs = [
        (0, 49_999),
        (49_999, 50_000),
        (50_000, 49_999),
        (51_200, 59_999),  # 5.12% -> 5.9999% silent intra-band
        (59_999, 60_000),  # 5.9999% -> 6.00% band crossing
        (60_000, 59_999),  # downward band crossing
        (50_000, 50_000),
        (0, 1),  # director sensitivity test
    ]
    short_pairs = [
        (0, 0),
        (0, 9_999),
        (9_999, 10_000),
        (10_000, 19_999),
        (19_999, 20_000),
        (15_000, 15_000),
    ]
    for cap, ent, is_init, nature, (pre_l, post_l), (pre_s, post_s) in itertools.product(
        HOLDER_CAPACITIES,
        HOLDER_ENTITY_TYPES,
        (False, True),
        (False, True),
        long_pairs,
        short_pairs,
    ):
        cases.append(
            {
                "relevant_event_date": "2026-04-02" if not is_init else "2026-12-24",
                "holder_capacity": cap,
                "holder_entity_type": ent,
                "is_initial_notification": is_init,
                "issued_voting_shares": den,
                "pre_long_shares": pre_l,
                "post_long_shares": post_l,
                "pre_short_shares": pre_s,
                "post_short_shares": post_s,
                "nature_of_long_interest_changed": nature,
            }
        )

    # Exact 5.12% -> 5.9999% on 100,000,000 shares (1-share precision) and max share count guard
    cases.extend(
        [
            {
                "relevant_event_date": "2026-06-15",
                "issued_voting_shares": 100_000_000,
                "pre_long_shares": 5_120_000,
                "post_long_shares": 5_999_999,
            },
            {
                "relevant_event_date": "2026-06-15",
                "issued_voting_shares": 100_000_000,
                "pre_long_shares": 5_999_999,
                "post_long_shares": 6_000_000,
                "pre_short_shares": 1_000_000,
                "post_short_shares": 1_999_999,
            },
            {
                "relevant_event_date": "2003-04-01",
                "issued_voting_shares": MAX_SHARE_COUNT,
                "pre_long_shares": 0,
                "post_long_shares": MAX_SHARE_COUNT,
            },
            {
                "relevant_event_date": "2027-12-30",
                "is_initial_notification": True,
                "issued_voting_shares": 1_000_000,
                "pre_long_shares": 0,
                "post_long_shares": 50_000,
            },
            {
                "relevant_event_date": "2099-06-10",
                "issued_voting_shares": 1_000_000,
                "pre_long_shares": 49_999,
                "post_long_shares": 50_000,
            },
        ]
    )
    _assert_all(lean_bin, cases)


def test_cap571_doi_parity_randomized(lean_bin: Path) -> None:
    rng = random.Random(571)
    cases: list[dict[str, Any]] = []
    dates = ("2025-01-28", "2025-04-17", "2026-02-16", "2026-04-02", "2026-06-17", "2026-10-16", "2026-12-24", "2027-02-05")
    for _ in range(150):
        issued = rng.choice([1, 7, 100, 999_999, 1_000_000, 10**12, MAX_SHARE_COUNT])
        cases.append(
            {
                "relevant_event_date": rng.choice(dates),
                "holder_capacity": rng.choice(HOLDER_CAPACITIES),
                "holder_entity_type": rng.choice(HOLDER_ENTITY_TYPES),
                "is_initial_notification": rng.choice([False, True]),
                "issued_voting_shares": issued,
                "pre_long_shares": rng.randint(0, issued),
                "post_long_shares": rng.randint(0, issued),
                "pre_short_shares": rng.randint(0, issued),
                "post_short_shares": rng.randint(0, issued),
                "nature_of_long_interest_changed": rng.choice([False, True]),
            }
        )
    _assert_all(lean_bin, cases)


VALID = [
    "2026-06-15",
    "substantial_shareholder",
    "corporate",
    "false",
    "1000000",
    "49999",
    "50000",
    "0",
    "0",
    "false",
    "none",
]


@pytest.mark.parametrize(
    ("position", "bad"),
    [
        (0, "2003-03-31"),
        (0, "2026-02-30"),
        (0, " 2026-06-15"),
        (0, "2026-06-15 "),
        (0, "2026-6-15"),
        (0, "2101-01-01"),
        (1, "trustee"),
        (2, "partnership"),
        (3, "yes"),
        (3, "1"),
        (4, "0"),
        (4, "-1"),
        (4, "1_000"),
        (4, str(MAX_SHARE_COUNT + 1)),
        (5, "1000001"),
        (6, "1000001"),
        (7, "1000001"),
        (8, "1000001"),
        (9, "0"),
        (10, "2026-02-30"),
        (10, " 2026-04-03"),
    ],
)
def test_cap571_doi_lean_cli_rejects_malformed_input(lean_bin: Path, position: int, bad: str) -> None:
    args = list(VALID)
    args[position] = bad
    code, out = _run_lean(lean_bin, args)
    assert code == 1 and out["ok"] is False and out["error"]
