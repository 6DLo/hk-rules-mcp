"""Python-vs-Lean 4.36.0 differential parity for Cap. 652 CISPO (#205).

Compares the full `hk_cap652_cispo_eval` receipt against `hk-rules cap652-cispo ...`,
excluding only Python-layer metadata (`fact_provenance`, `lean_theorem_kinds`, and holiday
coverage guard fields) while verifying Tier 1 step-down when working-day walks spill outside
pinned 2025-2027 holiday coverage.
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
from hk_rules_mcp.rules.cap652_cispo_payment_security import (
    LEAN_THEOREMS,
    MAIN_CONTRACT_CATEGORIES,
    MAX_AMOUNT_CENTS,
    MAX_CONTRACT_DAYS,
    MAX_EXTENSION_WORKING_DAYS,
    OWNER_TYPES,
    SITE_WORK_EXCLUSIONS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap652_cispo_eval"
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
            raise FileNotFoundError(
                f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}"
            )
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap652-cispo", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _cli_args(args: dict[str, Any], hol_csv: str = HOLIDAY_CSV) -> list[str]:
    return [
        args["main_contract_date"],
        args["main_contract_category"],
        str(args["main_contract_value_cents"]),
        _b(args.get("is_subcontract", False)),
        str(args.get("subcontract_value_cents", 0)),
        args.get("owner_type", "public_or_sch3_specified"),
        args.get("site_work_exclusion", "none"),
        _b(args.get("is_employment_contract", False)),
        _b(args.get("is_non_value_referenced_consideration", False)),
        _b(args.get("has_conditional_payment_clause", False)),
        _b(args.get("upstream_party_insolvent", False)),
        args["payment_claim_date"],
        str(args.get("contract_payment_days", 60)),
        str(args.get("contract_response_days", 30)),
        _b(args.get("payment_response_served", True)),
        args.get("payment_response_date") or "none",
        args.get("adjudication_notice_date") or "none",
        str(args.get("agreed_extension_working_days", 0)),
        args.get("adjudication_determination_date") or "none",
        args.get("suspension_notice_date") or "none",
        _b(args.get("suspension_notice_to_paying_party", True)),
        _b(args.get("suspension_notice_to_site_owner", True)),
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


def test_cap652_cispo_tier3_metadata() -> None:
    res = execute_tool(
        TOOL,
        {
            "main_contract_date": "2025-08-28",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": 500_000_000,
            "payment_claim_date": "2026-06-15",
        },
    )
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["holiday_coverage_complete"] is True
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert set(res["lean_theorem_kinds"].values()) == {"general_property"}


def test_cap652_cispo_parity_vectors_and_boundaries(lean_bin: Path) -> None:
    suite = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap652_cispo_payment_security.json").read_text("utf-8")
    )
    cases: list[dict[str, Any]] = [v["input"] for v in suite["vectors"]]

    for cat, val in (
        ("construction_works", 499_999_999),
        ("construction_works", 500_000_000),
        ("construction_works", 500_000_001),
        ("supply_related_goods_or_services", 49_999_999),
        ("supply_related_goods_or_services", 50_000_000),
        ("supply_related_goods_or_services", 50_000_001),
    ):
        for owner, excl in itertools.product(OWNER_TYPES, ("none", "existing_residential_unit")):
            cases.append(
                {
                    "main_contract_date": "2025-08-28",
                    "main_contract_category": cat,
                    "main_contract_value_cents": val,
                    "is_subcontract": True,
                    "subcontract_value_cents": 1,
                    "owner_type": owner,
                    "site_work_exclusion": excl,
                    "has_conditional_payment_clause": True,
                    "upstream_party_insolvent": True,
                    "payment_claim_date": "2026-04-02",
                }
            )

    cases.extend(
        [
            {
                "main_contract_date": "2025-08-27",
                "main_contract_category": "construction_works",
                "main_contract_value_cents": MAX_AMOUNT_CENTS,
                "subcontract_value_cents": MAX_AMOUNT_CENTS,
                "payment_claim_date": "2026-06-15",
                "contract_payment_days": MAX_CONTRACT_DAYS,
                "contract_response_days": MAX_CONTRACT_DAYS,
                "agreed_extension_working_days": MAX_EXTENSION_WORKING_DAYS,
            },
            {
                "main_contract_date": "2026-01-01",
                "main_contract_category": "construction_works",
                "main_contract_value_cents": 500_000_000,
                "payment_claim_date": "2027-11-01",
                "adjudication_notice_date": "2027-12-20",
                "suspension_notice_date": "2027-12-29",
            },
            {
                "main_contract_date": "2026-01-01",
                "main_contract_category": "construction_works",
                "main_contract_value_cents": 500_000_000,
                "payment_claim_date": "2099-06-15",
            },
            {
                "main_contract_date": "2026-01-01",
                "main_contract_category": "construction_works",
                "main_contract_value_cents": 500_000_000,
                "payment_claim_date": "2026-06-15",
                "is_employment_contract": True,
                "is_non_value_referenced_consideration": True,
                "suspension_notice_to_paying_party": False,
                "suspension_notice_to_site_owner": False,
            },
        ]
    )
    _assert_all(lean_bin, cases)


def test_cap652_cispo_parity_randomized(lean_bin: Path) -> None:
    rng = random.Random(652)
    cases: list[dict[str, Any]] = []
    main_dates = ("2025-08-26", "2025-08-27", "2025-08-28", "2026-01-15", "2026-12-01")
    claim_dates = ("2025-09-01", "2026-02-16", "2026-04-02", "2026-06-17", "2026-12-24", "2027-02-05")
    for _ in range(100):
        cat = rng.choice(MAIN_CONTRACT_CATEGORIES)
        val = rng.choice([0, 49_999_999, 50_000_000, 499_999_999, 500_000_000, 10**12, MAX_AMOUNT_CENTS])
        cases.append(
            {
                "main_contract_date": rng.choice(main_dates),
                "main_contract_category": cat,
                "main_contract_value_cents": val,
                "is_subcontract": rng.choice([False, True]),
                "subcontract_value_cents": rng.randint(0, MAX_AMOUNT_CENTS),
                "owner_type": rng.choice(OWNER_TYPES),
                "site_work_exclusion": rng.choice(SITE_WORK_EXCLUSIONS),
                "is_employment_contract": rng.choice([False, True]),
                "is_non_value_referenced_consideration": rng.choice([False, True]),
                "has_conditional_payment_clause": rng.choice([False, True]),
                "upstream_party_insolvent": rng.choice([False, True]),
                "payment_claim_date": rng.choice(claim_dates),
                "contract_payment_days": rng.randint(1, MAX_CONTRACT_DAYS),
                "contract_response_days": rng.randint(1, MAX_CONTRACT_DAYS),
                "payment_response_served": rng.choice([False, True]),
                "agreed_extension_working_days": rng.randint(0, MAX_EXTENSION_WORKING_DAYS),
                "suspension_notice_to_paying_party": rng.choice([False, True]),
                "suspension_notice_to_site_owner": rng.choice([False, True]),
            }
        )
    _assert_all(lean_bin, cases)


VALID = [
    "2025-08-28",
    "construction_works",
    "500000000",
    "false",
    "0",
    "public_or_sch3_specified",
    "none",
    "false",
    "false",
    "false",
    "false",
    "2026-06-15",
    "60",
    "30",
    "true",
    "none",
    "none",
    "0",
    "none",
    "none",
    "true",
    "true",
    "none",
]


@pytest.mark.parametrize(
    ("position", "bad"),
    [
        (0, "1899-12-31"),
        (0, "2026-02-30"),
        (0, " 2026-06-15"),
        (1, "consulting"),
        (2, "-1"),
        (2, str(MAX_AMOUNT_CENTS + 1)),
        (3, "yes"),
        (4, "-1"),
        (4, str(MAX_AMOUNT_CENTS + 1)),
        (5, "charity"),
        (6, "commercial_fitout"),
        (7, "1"),
        (8, "0"),
        (9, "maybe"),
        (10, "true "),
        (11, "2101-01-01"),
        (12, "0"),
        (12, "366"),
        (13, "0"),
        (13, "366"),
        (14, "yes"),
        (15, "2026-06-14"),
        (15, "2026-02-30"),
        (16, "2026-6-15"),
        (17, "181"),
        (18, "bad-date"),
        (19, "2026-02-29"),
        (20, "1"),
        (21, "0"),
        (22, "2026-02-30"),
    ],
)
def test_cap652_cispo_lean_cli_rejects_malformed_input(lean_bin: Path, position: int, bad: str) -> None:
    args = list(VALID)
    args[position] = bad
    code, out = _run_lean(lean_bin, args)
    assert code == 1 and out["ok"] is False and out["error"]
