"""Python-vs-Lean 4.36.0 differential parity for all three modes of `hk_hat_apdt_eval` (#292)."""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.cap348_cap140_hat_apdt import (
    DEPARTURE_LEAN_THEOREMS,
    HOTEL_RETURN_LEAN_THEOREMS,
    HOTEL_STAY_LEAN_THEOREMS,
    ROUTES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_hat_apdt_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "notes",
    "rounding",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
}
HOLIDAYS_CSV = ",".join(sorted(load_holidays().keys()))


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        binary = Path(override)
    else:
        name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
        binary = REPO_ROOT / ".lake" / "build" / "bin" / name
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, command: str, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), command, *args],
        check=False,
        encoding="utf-8",
        capture_output=True,
        timeout=15,
    )
    return proc.returncode, json.loads(proc.stdout)


def _fmt_opt(val: Any) -> str:
    if val is None:
        return "none"
    if isinstance(val, bool):
        return "1" if val else "0"
    return str(val)


def _strip_py_only(receipt: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in receipt.items() if k not in PYTHON_ONLY_KEYS}


def _check_stay(binary: Path, payload: dict[str, Any]) -> dict[str, Any]:
    py = execute_tool(TOOL, {"mode": "hotel_stay", **payload})
    assert py["ok"] is True
    args = [
        payload["check_in_date"],
        ",".join(str(c) for c in payload["nightly_charges_cents"]),
        _fmt_opt(payload.get("rooms_booked")),
        _fmt_opt(payload.get("hotel_room_count")),
        _fmt_opt(payload.get("non_profit_society", False)),
    ]
    code, lean = _run_lean(binary, "hat-stay", args)
    assert code == 0, (payload, lean)
    assert _strip_py_only(py) == lean, (payload, py, lean)
    return py


def _check_return(binary: Path, payload: dict[str, Any], *, expect_cov_stepdown: bool = False) -> dict[str, Any]:
    py = execute_tool(TOOL, {"mode": "hotel_return", **payload})
    assert py["ok"] is True
    weather = payload.get("severe_weather_dates")
    args = [
        payload["quarter_end_date"],
        str(payload["taxable_charges_cents"]),
        _fmt_opt(payload.get("hotel_room_count")),
        _fmt_opt(payload.get("non_profit_society", False)),
        _fmt_opt(payload.get("paid_date")),
        _fmt_opt(payload.get("return_sent_date")),
        ",".join(weather) if weather else "none",
        HOLIDAYS_CSV,
    ]
    code, lean = _run_lean(binary, "hat-return", args)
    assert code == 0, (payload, lean)
    py_cmp = _strip_py_only(py)
    if expect_cov_stepdown:
        # Lean has no holiday coverage calendar table; Python steps tier down for uncovered years.
        assert py["holiday_coverage_complete"] is False
        assert py["verification_tier"] == "tier1_official_vectors"
        assert py["lean_theorems"] == []
        py_cmp.pop("verification_tier", None)
        py_cmp.pop("lean_theorems", None)
        lean.pop("verification_tier", None)
        lean.pop("lean_theorems", None)
    assert py_cmp == lean, (payload, py, lean)
    return py


def _check_departure(binary: Path, payload: dict[str, Any]) -> dict[str, Any]:
    py = execute_tool(TOOL, {"mode": "departure", **payload})
    assert py["ok"] is True
    args = [
        payload["ticket_purchase_date"],
        payload["departure_date"],
        str(payload["age_years"]),
        payload["arrival_route"],
        _fmt_opt(payload.get("arrival_date")),
        _fmt_opt(payload.get("left_by_land_or_sea")),
        _fmt_opt(payload.get("did_not_depart", False)),
    ]
    code, lean = _run_lean(binary, "apdt-departure", args)
    assert code == 0, (payload, lean)
    assert _strip_py_only(py) == lean, (payload, py, lean)
    return py


def test_all_exported_theorems_are_general_properties() -> None:
    all_theorems = set(HOTEL_STAY_LEAN_THEOREMS) | set(HOTEL_RETURN_LEAN_THEOREMS) | set(DEPARTURE_LEAN_THEOREMS)
    assert len(all_theorems) >= 15
    for name in sorted(all_theorems):
        assert LEAN_THEOREM_KINDS.get(name) == GENERAL_PROPERTY, name


def test_hotel_stay_parity_boundaries(lean_bin: Path) -> None:
    cases = [
        {"check_in_date": "2008-07-01", "nightly_charges_cents": [100_000], "hotel_room_count": 10},
        {"check_in_date": "2024-12-30", "nightly_charges_cents": [100_000] * 4, "hotel_room_count": 10},
        {"check_in_date": "2024-12-31", "nightly_charges_cents": [80_000, 80_000, 80_000], "hotel_room_count": 40},
        {"check_in_date": "2025-01-01", "nightly_charges_cents": [100_000], "hotel_room_count": 10},
        {"check_in_date": "2025-12-25", "nightly_charges_cents": [100_000] * 23, "hotel_room_count": 20},
        {"check_in_date": "2026-06-28", "nightly_charges_cents": [120_000] * 5, "rooms_booked": 2},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [0, 1_499, 1_500, 1_501, 100_050], "rooms_booked": 3},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [150_049, 150_050], "hotel_room_count": 10},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [50_000] * 26, "hotel_room_count": 10},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [50_000] * 27, "hotel_room_count": 10},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [50_000] * 28, "hotel_room_count": 10},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [50_000] * 29, "hotel_room_count": 10},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [100_000], "hotel_room_count": 0},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [100_000], "hotel_room_count": 9},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [100_000], "hotel_room_count": 11},
        {"check_in_date": "2026-02-01", "nightly_charges_cents": [100_000], "non_profit_society": True},
        {"check_in_date": "2028-02-27", "nightly_charges_cents": [100_000] * 5, "hotel_room_count": 15},
    ]
    for case in cases:
        res = _check_stay(lean_bin, case)
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(HOTEL_STAY_LEAN_THEOREMS)


def test_hotel_stay_parity_randomized(lean_bin: Path) -> None:
    rng = random.Random(292_348)
    base_starts = [
        dt.date(2024, 12, 15),
        dt.date(2025, 3, 25),
        dt.date(2025, 9, 28),
        dt.date(2026, 6, 20),
        dt.date(2028, 2, 20),
    ]
    for _ in range(30):
        start = rng.choice(base_starts) + dt.timedelta(days=rng.randint(0, 10))
        nights = rng.randint(1, 32)
        charges = [rng.choice([0, 1499, 1500, 1501, 100_050, rng.randint(500, 500_000)]) for _ in range(nights)]
        payload: dict[str, Any] = {
            "check_in_date": start.isoformat(),
            "nightly_charges_cents": charges,
            "rooms_booked": rng.randint(1, 10),
        }
        if rng.random() < 0.7:
            payload["hotel_room_count"] = rng.choice([0, 5, 9, 10, 11, 50, 200])
        if rng.random() < 0.2:
            payload["non_profit_society"] = True
        _check_stay(lean_bin, payload)


def test_hotel_return_parity_and_stepdowns(lean_bin: Path) -> None:
    proved_cases = [
        {"quarter_end_date": "2008-09-30", "taxable_charges_cents": 250_000_000, "hotel_room_count": 40},
        {"quarter_end_date": "2024-12-31", "taxable_charges_cents": 250_000_000, "hotel_room_count": 40},
        {"quarter_end_date": "2025-03-31", "taxable_charges_cents": 30_000_000, "hotel_room_count": 9},
        {"quarter_end_date": "2025-03-31", "taxable_charges_cents": 30_000_000, "non_profit_society": True},
        {
            "quarter_end_date": "2025-03-31", "taxable_charges_cents": 150_049,
            "hotel_room_count": 10, "paid_date": "2025-04-13", "return_sent_date": "2025-04-14",
        },
        {
            "quarter_end_date": "2025-03-31", "taxable_charges_cents": 150_050,
            "hotel_room_count": 10, "paid_date": "2025-04-14", "return_sent_date": "2025-04-15",
        },
        {
            "quarter_end_date": "2026-06-30", "taxable_charges_cents": 250_000_000,
            "hotel_room_count": 40, "paid_date": "2026-07-15", "return_sent_date": "2026-07-14",
        },
        {
            "quarter_end_date": "2026-03-31", "taxable_charges_cents": 30_000_000,
            "hotel_room_count": 10, "severe_weather_dates": ["2026-04-13", "2026-04-15"],
        },
        {
            "quarter_end_date": "2026-12-31", "taxable_charges_cents": 30_000_000,
            "hotel_room_count": 10, "paid_date": "2027-01-14",
        },
    ]
    for case in proved_cases:
        res = _check_return(lean_bin, case)
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(HOTEL_RETURN_LEAN_THEOREMS)

    rollover_cases = [
        {
            "quarter_end_date": "2026-03-31", "taxable_charges_cents": 30_000_000,
            "hotel_room_count": 10, "severe_weather_dates": ["2026-04-14"], "paid_date": "2026-04-15",
        },
        {
            "quarter_end_date": "2025-03-31", "taxable_charges_cents": 30_000_000,
            "hotel_room_count": 10, "severe_weather_dates": [f"2025-04-{d}" for d in range(14, 18)],
        },
        {
            "quarter_end_date": "2025-06-30", "taxable_charges_cents": 30_000_000,
            "hotel_room_count": 10, "severe_weather_dates": [f"2025-07-{d}" for d in range(14, 19)],
        },
    ]
    for case in rollover_cases:
        res = _check_return(lean_bin, case)
        assert res["verification_tier"] == "tier1_official_vectors"
        assert res["lean_theorems"] == []

    # Outside holiday coverage year (2029): Python must step down to tier1_official_vectors.
    _check_return(
        lean_bin,
        {"quarter_end_date": "2029-09-30", "taxable_charges_cents": 30_000_000, "hotel_room_count": 10},
        expect_cov_stepdown=True,
    )


def test_departure_parity_exhaustive_matrix(lean_bin: Path) -> None:
    bought_dates = ["2025-09-29", "2025-09-30", "2025-10-01", "2025-10-02"]
    dep_dates = ["2025-09-30", "2025-10-01", "2026-04-05", "2026-11-02", "2026-11-03"]
    for bought in bought_dates:
        for dep in dep_dates:
            if bought > dep:
                continue
            differs = bought < "2025-10-01" <= dep
            expected_tier = "tier1_official_vectors" if differs else "tier3_lean4_proved"
            for age in (11, 12):
                for route in ("none", "airside_transit", "restricted_area_transfer", "other_listed_class"):
                    for stayed in (False, True):
                        res = _check_departure(
                            lean_bin,
                            {
                                "ticket_purchase_date": bought,
                                "departure_date": dep,
                                "age_years": age,
                                "arrival_route": route,
                                "did_not_depart": stayed,
                            },
                        )
                        assert res["verification_tier"] == expected_tier
                        assert res["lean_theorems"] == ([] if differs else list(DEPARTURE_LEAN_THEOREMS))

    # Transfer windows before and after 2025-10-01
    for arr_s in ("2025-09-29", "2025-09-30", "2025-10-01", "2026-02-28"):
        arr = dt.date.fromisoformat(arr_s)
        for stay in (0, 1, 2):
            dep_s = (arr + dt.timedelta(days=stay)).isoformat()
            _check_departure(
                lean_bin,
                {
                    "ticket_purchase_date": "2025-09-01",
                    "departure_date": dep_s,
                    "age_years": 40,
                    "arrival_route": "by_air",
                    "arrival_date": arr_s,
                },
            )
            for left in (False, True):
                _check_departure(
                    lean_bin,
                    {
                        "ticket_purchase_date": "2025-09-01",
                        "departure_date": dep_s,
                        "age_years": 40,
                        "arrival_route": "by_land_or_sea",
                        "arrival_date": arr_s,
                        "left_by_land_or_sea": left,
                    },
                )


def test_departure_parity_randomized(lean_bin: Path) -> None:
    rng = random.Random(292_140)
    for _ in range(40):
        dep = dt.date(2022, 8, 1) + dt.timedelta(days=rng.randint(0, 1800))
        bought = dep - dt.timedelta(days=rng.randint(0, 365))
        if bought < dt.date(2004, 1, 9):
            bought = dt.date(2004, 1, 9)
        route = rng.choice(ROUTES)
        payload: dict[str, Any] = {
            "ticket_purchase_date": bought.isoformat(),
            "departure_date": dep.isoformat(),
            "age_years": rng.choice([0, 11, 12, rng.randint(1, 99)]),
            "arrival_route": route,
            "did_not_depart": rng.random() < 0.15,
        }
        if route in ("by_air", "by_land_or_sea"):
            arr = dep - dt.timedelta(days=rng.choice([0, 1, 2, 5]))
            payload["arrival_date"] = arr.isoformat()
        if route == "by_land_or_sea":
            payload["left_by_land_or_sea"] = rng.choice([False, True])
        _check_departure(lean_bin, payload)


def test_lean_cli_rejects_invalid_inputs(lean_bin: Path) -> None:
    bad_calls = [
        ("hat-stay", ["2008-06-30", "100000", "none", "10", "0"]),
        ("hat-stay", ["2026-02-01", "100000", "0", "10", "0"]),
        ("hat-return", ["2026-03-30", "100000", "10", "0", "none", "none", "none", "none"]),
        ("hat-return", ["2026-03-31", "100000", "10", "0", "2026-03-31", "none", "none", "none"]),
        ("apdt-departure", ["2026-04-06", "2026-04-05", "40", "none", "none", "none", "0"]),
        ("apdt-departure", ["2026-03-01", "2026-04-05", "40", "by_air", "none", "none", "0"]),
        ("apdt-departure", ["2026-03-01", "2026-04-05", "40", "by_land_or_sea", "2026-04-04", "none", "0"]),
    ]
    for cmd, args in bad_calls:
        code, data = _run_lean(lean_bin, cmd, args)
        assert code != 0 and data.get("ok") is False, (cmd, args, data)
