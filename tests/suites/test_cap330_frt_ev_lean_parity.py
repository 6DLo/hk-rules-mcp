"""Python-vs-Lean 4.36.0 differential parity for Cap. 330 FRT & EV concessions (#186).

Compares the full `hk_vehicle_frt_eval` receipt against `hk-rules cap330-vehicle-frt`,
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
from hk_rules_mcp.rules.cap330_frt_ev import (
    LEAN_THEOREMS,
    MAX_COMPONENT_CENTS,
    MAX_LICENSED_12M,
    MAX_LICENSED_24M,
    MAX_OWNERSHIP_MONTHS_BOUND,
    MAX_YEARS_BOUND,
    PROPULSION_TYPES,
    VEHICLE_CLASSES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_vehicle_frt_eval"
COVERED_UNTIL = "2028-03-31"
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
        [str(binary), "cap330-vehicle-frt", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    order_dt = payload.get("order_or_shipment_date")
    order_arg = "none" if order_dt is None else str(order_dt)
    return [
        str(payload["application_date"]),
        str(payload["vehicle_class"]),
        str(payload.get("propulsion_type", "ice_or_hybrid")),
        str(payload["published_retail_price_cents"]),
        str(payload.get("optional_accessories_cents", 0)),
        str(payload.get("extended_warranty_cents", 0)),
        str(payload.get("td469_post_reg_accessories_cents", 0)),
        order_arg,
        "1" if payload.get("ofo_replacement_elected", False) else "0",
        str(payload.get("old_pc_hk_reg_years", 0)),
        str(payload.get("old_pc_continuous_ownership_months", 0)),
        str(payload.get("old_pc_licensed_months_in_12m", 0)),
        str(payload.get("old_pc_licensed_months_in_24m", 0)),
        "1" if payload.get("disabled_driver_exemption_elected", False) else "0",
        "1" if payload.get("disabled_driver_used_within_5_years", False) else "0",
    ]


def _assert_parity(binary: Path, payload: dict[str, Any]) -> dict[str, Any]:
    code, lean = _run_lean(binary, _to_cli_args(payload))
    assert code == 0, (payload, lean)
    py = execute_tool(TOOL, payload)
    covered = payload["application_date"] <= COVERED_UNTIL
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


def test_cap330_tier3_metadata() -> None:
    res = execute_tool(
        TOOL,
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "published_retail_price_cents": 20_000_000,
        },
    )
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert all(LEAN_THEOREM_KINDS[name] == GENERAL_PROPERTY for name in LEAN_THEOREMS)


@pytest.mark.parametrize(
    ("date", "tier", "covered"),
    [(COVERED_UNTIL, "tier3_lean4_proved", True), ("2028-04-01", "tier1_official_vectors", False)],
)
def test_cap330_receipt_steps_down_past_coverage(lean_bin: Path, date: str, tier: str, covered: bool) -> None:
    payload = {
        "application_date": date,
        "vehicle_class": "non_van_goods_vehicle",
        "propulsion_type": "electric",
        "published_retail_price_cents": 50_000_000,
    }
    res = _assert_parity(lean_bin, payload)
    assert res["verification_tier"] == tier
    assert res["schedule_coverage_complete"] is covered
    assert ("schedule_coverage_warning" in res) is (not covered)


def test_cap330_parity_vectors(lean_bin: Path) -> None:
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap330_frt_ev.json").read_text("utf-8"))
    _assert_all(lean_bin, [v["input"] for v in suite["vectors"]])


def test_cap330_parity_boundaries_and_cliff(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = []
    # 1. All vehicle classes x propulsion types across key brackets & cutoffs
    for vc, pt in itertools.product(VEHICLE_CLASSES, PROPULSION_TYPES):
        for tv in (0, 1, 14_999_999, 15_000_000, 15_000_001, 30_000_000, 50_000_000, 50_000_100):
            cases.append(
                {
                    "application_date": "2026-06-01",
                    "vehicle_class": vc,
                    "propulsion_type": pt,
                    "published_retail_price_cents": tv,
                    "order_or_shipment_date": "2026-02-25",
                }
            )

    # 2. Pre/post 2026-04-01, 2026-02-25, and 2027-02-24 cutoffs with OfO & disabled combinations
    for app_dt in ("2024-04-01", "2026-03-31", "2026-04-01", "2027-02-24", "2027-02-25", "2028-03-31", "2028-04-01"):
        for order_dt in (None, "2026-02-25", "2026-02-26"):
            for ofo, dis, dis_used in itertools.product((False, True), (False, True), (False, True)):
                p: dict[str, Any] = {
                    "application_date": app_dt,
                    "vehicle_class": "private_car",
                    "propulsion_type": "electric",
                    "published_retail_price_cents": 49_999_900,
                    "td469_post_reg_accessories_cents": 200,
                    "ofo_replacement_elected": ofo,
                    "old_pc_hk_reg_years": 6,
                    "old_pc_continuous_ownership_months": 18,
                    "old_pc_licensed_months_in_12m": 10,
                    "disabled_driver_exemption_elected": dis,
                    "disabled_driver_used_within_5_years": dis_used,
                }
                if order_dt is not None:
                    p["order_or_shipment_date"] = order_dt
                cases.append(p)

    # 3. Upper component bounds
    cases.append(
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "propulsion_type": "electric",
            "published_retail_price_cents": MAX_COMPONENT_CENTS,
            "optional_accessories_cents": MAX_COMPONENT_CENTS,
            "extended_warranty_cents": MAX_COMPONENT_CENTS,
            "td469_post_reg_accessories_cents": MAX_COMPONENT_CENTS,
            "old_pc_hk_reg_years": MAX_YEARS_BOUND,
            "old_pc_continuous_ownership_months": MAX_OWNERSHIP_MONTHS_BOUND,
            "old_pc_licensed_months_in_12m": MAX_LICENSED_12M,
            "old_pc_licensed_months_in_24m": MAX_LICENSED_24M,
            "disabled_driver_exemption_elected": True,
        }
    )
    _assert_all(lean_bin, cases)


def test_cap330_parity_random_fuzz(lean_bin: Path) -> None:
    rng = random.Random(330)
    cases: list[dict[str, Any]] = []
    dates = ("2024-04-01", "2026-03-31", "2026-04-01", "2026-09-15", "2027-02-24", "2027-02-25", "2028-03-31", "2028-04-01")
    orders = (None, "2026-02-24", "2026-02-25", "2026-02-26")
    for _ in range(180):
        vc = rng.choice(VEHICLE_CLASSES)
        pt = rng.choice(PROPULSION_TYPES)
        p: dict[str, Any] = {
            "application_date": rng.choice(dates),
            "vehicle_class": vc,
            "propulsion_type": pt,
            "published_retail_price_cents": rng.choice(
                (0, 14_999_999, 15_000_000, 30_000_000, 50_000_000, 50_000_100, rng.randint(0, 120_000_000))
            ),
            "optional_accessories_cents": rng.randint(0, 2_000_000),
            "extended_warranty_cents": rng.randint(0, 1_000_000),
            "td469_post_reg_accessories_cents": rng.randint(0, 500_000),
            "ofo_replacement_elected": rng.choice((False, True)),
            "old_pc_hk_reg_years": rng.choice((0, 5, 6, 10)),
            "old_pc_continuous_ownership_months": rng.choice((0, 17, 18, 36)),
            "old_pc_licensed_months_in_12m": rng.choice((0, 9, 10, 12)),
            "old_pc_licensed_months_in_24m": rng.choice((0, 19, 20, 24)),
            "disabled_driver_exemption_elected": rng.choice((False, True)),
            "disabled_driver_used_within_5_years": rng.choice((False, True)),
        }
        odt = rng.choice(orders)
        if odt is not None:
            p["order_or_shipment_date"] = odt
        cases.append(p)
    _assert_all(lean_bin, cases)


VALID_CLI = [
    "2026-06-01",
    "private_car",
    "electric",
    "50000000",
    "0",
    "0",
    "0",
    "2026-02-25",
    "1",
    "6",
    "18",
    "10",
    "20",
    "0",
    "0",
]


@pytest.mark.parametrize(
    ("position", "bad"),
    [
        (0, "2026-02-29"),
        (0, "2026-6-01"),
        (0, "2024-03-31"),
        (1, "spaceship"),
        (2, "hydrogen"),
        (3, "-1"),
        (3, "1_000"),
        (3, str(MAX_COMPONENT_CENTS + 1)),
        (4, str(MAX_COMPONENT_CENTS + 1)),
        (5, "10.5"),
        (6, str(MAX_COMPONENT_CENTS + 1)),
        (7, "2026-2-25"),
        (8, "2"),
        (9, str(MAX_YEARS_BOUND + 1)),
        (10, str(MAX_OWNERSHIP_MONTHS_BOUND + 1)),
        (11, str(MAX_LICENSED_12M + 1)),
        (12, str(MAX_LICENSED_24M + 1)),
        (13, "yes"),
        (14, "true"),
    ],
)
def test_cap330_lean_cli_rejects_malformed_input(lean_bin: Path, position: int, bad: str) -> None:
    args = list(VALID_CLI)
    args[position] = bad
    code, out = _run_lean(lean_bin, args)
    assert code == 1 and out["ok"] is False and out["error"]
