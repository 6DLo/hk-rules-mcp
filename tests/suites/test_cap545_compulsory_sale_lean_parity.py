"""Python-vs-Lean 4.36.0 differential parity for Cap. 545 compulsory sale (#300)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap545_compulsory_sale import (
    AFTER_ORDER_LEAN_THEOREMS,
    APPLICATION_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_compulsory_sale_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap545_compulsory_sale.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "verification_scope_note",
    "schedule_coverage_warning",
    "bps_note",
    "next_step_note",
    "age_ground_note",
    "scope_note",
    "sale_note",
    "date_note",
    "redevelopment_note",
    "tenant_note",
    "payment_note",
}
PLANS = ("none", "S/H3/34", "S/H5/31", "S/K2/24", "S/K3/36", "S/K5/39", "S/K10/30", "S/TW/35")
INDUSTRIAL = ("not_industrial", "in_industrial_zone", "outside_industrial_zone")


def _default_lean_bin() -> Path:
    name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
    if not candidate.is_file() and name.endswith(".exe"):
        alt = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        if alt.is_file():
            return alt
    return candidate


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else _default_lean_bin()
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(
                f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}"
            )
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "true" if v else "false"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    if mode == "application":
        lots = payload["lots"]
        pairs = payload.get("adjoining_lots", [])
        args = ["cap545-compulsory-sale", "application", payload["application_date"], str(len(lots))]
        for lot in lots:
            permits = ",".join(lot["occupation_permit_dates"]) if lot["occupation_permit_dates"] else "-"
            args.extend([
                str(lot["owned_shares"]),
                str(lot["total_shares"]),
                str(lot["common_part_shares"]),
                str(lot["smallest_unit_shares"]),
                permits,
                _b(lot["every_building_has_permit"]),
                lot["designated_area_plan"],
                lot["industrial_building"],
                str(lot["area_sqm_x100"]) if "area_sqm_x100" in lot else "-",
                str(lot["staircase_set"]) if "staircase_set" in lot else "-",
            ])
        args.append(str(len(pairs)))
        for a, b in pairs:
            args.extend([str(a), str(b)])
        return args
    if mode == "after_order":
        return [
            "cap545-compulsory-sale",
            "after_order",
            payload["order_date"],
            str(payload["lots_in_order"]),
            payload.get("owner_date", "-"),
            payload.get("occupied_since", "-"),
            payload.get("occupation_notice_date", "-"),
        ]
    raise ValueError(f"Unsupported mode: {mode}")


def _run_lean(lean_bin: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _strip_python_only(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_python_only(v) for k, v in obj.items() if k not in PYTHON_ONLY_KEYS}
    if isinstance(obj, list):
        return [_strip_python_only(x) for x in obj]
    return obj


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str) -> dict[str, Any]:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"{label}: Lean failed rc={proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    py_cmp = _strip_python_only(py_res)
    lean_cmp = _strip_python_only(lean_res)
    assert lean_cmp == py_cmp, f"{label}: mismatch\nLean:   {lean_cmp}\nPython: {py_cmp}"
    return py_res


def _lot(percent: int, age: int = 65, area: int | None = None, stairs: int | None = None, **changes: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "owned_shares": percent,
        "total_shares": 100,
        "common_part_shares": 0,
        "smallest_unit_shares": 5,
        "occupation_permit_dates": [f"{2026 - age}-06-01"],
        "every_building_has_permit": True,
        "designated_area_plan": "none",
        "industrial_building": "not_industrial",
    }
    if area is not None:
        row["area_sqm_x100"] = area * 100
    if stairs is not None:
        row["staircase_set"] = stairs
    return {**row, **changes}


def test_theorem_kinds_registered() -> None:
    all_theorems = (*APPLICATION_LEAN_THEOREMS, *AFTER_ORDER_LEAN_THEOREMS)
    assert len(all_theorems) == 18
    for fq in all_theorems:
        assert LEAN_THEOREM_KINDS.get(fq) == GENERAL_PROPERTY, f"Expected {GENERAL_PROPERTY} for {fq}"


def test_all_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 16
    for v in vectors:
        res = _assert_parity(lean_bin, v["input"], v["id"])
        if res["verification_tier"] == "tier3_lean4_proved":
            assert res["lean_theorems"]
        else:
            assert res["verification_tier"] == "tier1_official_vectors"
            assert res["lean_theorems"] == []


def test_boundary_and_cutoff_sweeps_parity(lean_bin: Path) -> None:
    # Regime cutoffs: 1999-06-07, 2010-04-01, 2024-12-06
    for day in ("1999-06-07", "2010-03-31", "2010-04-01", "2024-12-05", "2024-12-06", "2027-03-31", "2027-04-01"):
        for plan in ("none", "S/K3/36"):
            for ind in INDUSTRIAL:
                _assert_parity(
                    lean_bin,
                    {"mode": "application", "application_date": day, "lots": [_lot(70, 65, designated_area_plan=plan, industrial_building=ind)]},
                    f"cutoff-{day}-{plan}-{ind}",
                )

    # 50/60/70 age band cliffs across designated and non-designated areas
    for years in (50, 60, 70):
        permit = f"{2026 - years}-06-01"
        for shift in (-1, 0, 1):
            day = (date(2026, 6, 1) + timedelta(days=shift)).isoformat()
            for plan in PLANS:
                _assert_parity(
                    lean_bin,
                    {"mode": "application", "application_date": day, "lots": [_lot(65, designated_area_plan=plan, occupation_permit_dates=[permit])]},
                    f"age-{years}-{shift}-{plan}",
                )

    # Leap-day permit (1976-02-29 -> 2026-02-28 vs 2026-03-01)
    for day in ("2026-02-28", "2026-03-01"):
        _assert_parity(
            lean_bin,
            {"mode": "application", "application_date": day, "lots": [_lot(80, occupation_permit_dates=["1976-02-29"])]},
            f"leap-permit-{day}",
        )

    # Large shares (10^9 boundary) & common parts
    for owned in (7 * 10**8 - 1, 7 * 10**8, 7 * 10**8 + 1):
        _assert_parity(
            lean_bin,
            {
                "mode": "application",
                "application_date": "2026-06-01",
                "lots": [_lot(0, 65, owned_shares=owned, total_shares=10**9, smallest_unit_shares=1)],
            },
            f"big-shares-{owned}",
        )

    # After-order cliffs (sale, extended, redevelopment 6 vs 7 yr, leap day 2028-02-29, owner occupier)
    for order_day in ("1999-06-07", "2024-12-05", "2024-12-06", "2025-11-30", "2026-03-10", "2027-03-31", "2027-04-01"):
        for lots_n in (1, 2, 1000):
            _assert_parity(
                lean_bin,
                {"mode": "after_order", "order_date": order_day, "lots_in_order": lots_n},
                f"order-{order_day}-{lots_n}",
            )
    for owner_day in ("2026-03-10", "2026-06-10", "2026-06-11", "2026-09-10", "2026-09-11", "2027-03-31", "2027-04-01"):
        _assert_parity(
            lean_bin,
            {
                "mode": "after_order",
                "order_date": "2026-03-10",
                "lots_in_order": 2,
                "owner_date": owner_day,
                "occupied_since": "2025-12-09",
                "occupation_notice_date": "2026-03-09",
            },
            f"order-owner-{owner_day}",
        )
    _assert_parity(
        lean_bin,
        {"mode": "after_order", "order_date": "2028-01-10", "lots_in_order": 1, "owner_date": "2028-02-29"},
        "order-leap-owner",
    )
    for since, filed, ordered in (
        ("2026-01-30", "2026-04-30", "2026-05-01"),
        ("2026-01-31", "2026-04-30", "2026-05-01"),
        ("2025-11-28", "2026-02-28", "2026-03-10"),
        ("2025-11-29", "2026-02-28", "2026-03-10"),
        ("2026-02-01", "2026-03-11", "2026-03-10"),
    ):
        _assert_parity(
            lean_bin,
            {
                "mode": "after_order",
                "order_date": ordered,
                "lots_in_order": 1,
                "owner_date": ordered,
                "occupied_since": since,
                "occupation_notice_date": filed,
            },
            f"occ-{since}-{filed}-{ordered}",
        )


def test_step_down_modes_explicitly(lean_bin: Path) -> None:
    # 1. Schedule coverage past covered_until (application)
    res = _assert_parity(
        lean_bin,
        {"mode": "application", "application_date": "2027-04-01", "lots": [_lot(70, 65)]},
        "stepdown-coverage-app",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert res["schedule_coverage_complete"] is False
    assert "schedule_coverage_warning" in res

    # 2. Schedule coverage past covered_until (after_order via owner_date)
    res = _assert_parity(
        lean_bin,
        {"mode": "after_order", "order_date": "2027-01-10", "lots_in_order": 1, "owner_date": "2027-04-01"},
        "stepdown-coverage-order",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert res["schedule_coverage_complete"] is False
    assert "schedule_coverage_warning" in res

    # 3. Multiple classes scope note
    res = _assert_parity(
        lean_bin,
        {"mode": "application", "application_date": "2026-06-01", "lots": [_lot(70, 65, smallest_unit_shares=11)]},
        "stepdown-multi-class",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "verification_scope_note" in res

    # 4. Mixed age bands scope note
    res = _assert_parity(
        lean_bin,
        {"mode": "application", "application_date": "2026-06-01", "lots": [_lot(80, occupation_permit_dates=["1971-06-01", "1961-06-01"])]},
        "stepdown-mixed-age-bands",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "verification_scope_note" in res

    # 5. Missing permit scope note
    res = _assert_parity(
        lean_bin,
        {"mode": "application", "application_date": "2026-06-01", "lots": [_lot(50, occupation_permit_dates=[], every_building_has_permit=False)]},
        "stepdown-no-permit",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "verification_scope_note" in res

    # 6. Staircase mixed percents scope note
    res = _assert_parity(
        lean_bin,
        {
            "mode": "application",
            "application_date": "2026-06-01",
            "lots": [_lot(93, 55, stairs=1), _lot(66, 65, stairs=1)],
            "adjoining_lots": [[1, 2]],
        },
        "stepdown-staircase-mixed-pct",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "verification_scope_note" in res

    # 7. Missing area below own threshold scope note
    res = _assert_parity(
        lean_bin,
        {
            "mode": "application",
            "application_date": "2026-06-01",
            "lots": [_lot(66, 65), _lot(90, 65, area=900)],
            "adjoining_lots": [[1, 2]],
        },
        "stepdown-no-area",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "verification_scope_note" in res

    # 8. Wholly owned pre-2024 scope note (Bond Star)
    res = _assert_parity(
        lean_bin,
        {
            "mode": "application",
            "application_date": "2024-12-05",
            "lots": [_lot(100, 65), _lot(85, 65)],
            "adjoining_lots": [[1, 2]],
        },
        "stepdown-bond-star",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "verification_scope_note" in res

    # 9. Wholly owned separate lots post-2024 scope note
    res = _assert_parity(
        lean_bin,
        {
            "mode": "application",
            "application_date": "2026-06-01",
            "lots": [_lot(100, 65), _lot(85, 65)],
            "adjoining_lots": [],
        },
        "stepdown-whole-separate",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "verification_scope_note" in res

    # 10. Common parts held by someone else scope note
    res = _assert_parity(
        lean_bin,
        {
            "mode": "application",
            "application_date": "2026-06-01",
            "lots": [_lot(95, 65, common_part_shares=5)],
        },
        "stepdown-common-parts",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "verification_scope_note" in res

    # 11. LegCo staircase-as-adjoining scope note
    res = _assert_parity(
        lean_bin,
        {
            "mode": "application",
            "application_date": "2026-06-01",
            "lots": [_lot(66, 65, area=100, stairs=1), _lot(72, 65, area=900, stairs=1)],
            "adjoining_lots": [[1, 2]],
        },
        "stepdown-legco-note",
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "verification_scope_note" in res


def test_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(545300)
    routes_seen: set[str | None] = set()
    tiers_seen: set[str] = set()

    for trial in range(220):
        day = rng.choice(["2005-01-01", "2015-06-01", "2024-12-05", "2024-12-06", "2026-06-01", "2027-06-01"])
        bucket = trial % 5
        if bucket == 0:
            # Targeted adjoining / additional / mixed cases under 2024 regime
            day = rng.choice(["2024-12-06", "2026-06-01"])
            count = rng.randint(2, 5)
            pairs = [[a, a + 1] for a in range(1, count)]
            keys = [None] * count
            lots = []
            for idx in range(count):
                short = idx == 0 or (count >= 3 and idx == count - 1 and rng.random() < 0.5)
                owned = rng.choice((65, 66)) if short else rng.choice((76, 80, 90))
                lots.append(_lot(owned, 65, area=rng.randint(100, 300) if short else rng.randint(400, 900)))
        elif bucket == 1:
            # Targeted staircase_connected_lots cases (all lots share staircase_set=1)
            count = rng.randint(2, 4)
            pairs = [[a, a + 1] for a in range(1, count)] if rng.random() < 0.5 else []
            lots = [_lot(rng.choice((60, 66, 75, 85, 92)), 65, stairs=1) for _ in range(count)]
        elif bucket == 2:
            # Targeted additional_lots / mixed_lots cases
            day = "2026-06-01"
            lots = [
                _lot(65, 65, area=100),
                _lot(60, 65, stairs=1),
                _lot(80, 65, stairs=1),
                _lot(65, 65, area=300),
                _lot(rng.choice((73, 75, 80)), 65, area=700),
            ]
            pairs = [[1, 2], [2, 3], [3, 4], [4, 5]]
        else:
            count = rng.randint(1, 6)
            pairs = (
                [[a, b] for a, b in combinations(range(1, count + 1), 2) if (b == a + 1 and rng.random() < 0.9) or rng.random() < 0.2]
                if count > 1
                else []
            )
            keys = [None] * count
            if count >= 2 and rng.random() < 0.55:
                start = rng.randint(0, count - 2)
                keys[start] = keys[start + 1] = 1
                if count >= 4 and start + 3 < count and rng.random() < 0.5:
                    keys[start + 2] = keys[start + 3] = 2

            lots = []
            for key in keys:
                total = rng.choice([40, 45, 100, 120, 1000])
                common = rng.choice([0, 0, 0, 5])
                base = total - common
                smallest = rng.randint(1, max(1, min(15, base)))
                owned = rng.randint(max(smallest, int(base * 0.55)), base)
                has_permit = rng.random() < 0.92
                n_bldg = rng.randint(1, 3) if has_permit else rng.randint(0, 1)
                base_year = int(day[:4])
                permits = [
                    f"{base_year - rng.choice([10, 30, 45, 50, 55, 60, 65, 70, 75])}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
                    for _ in range(n_bldg)
                ]
                row: dict[str, Any] = {
                    "owned_shares": owned,
                    "total_shares": total,
                    "common_part_shares": common,
                    "smallest_unit_shares": smallest,
                    "occupation_permit_dates": permits,
                    "every_building_has_permit": has_permit,
                    "designated_area_plan": rng.choice(PLANS),
                    "industrial_building": rng.choice(INDUSTRIAL),
                }
                if rng.random() < 0.85:
                    row["area_sqm_x100"] = rng.randint(1, 100000)
                if key is not None:
                    row["staircase_set"] = key
                lots.append(row)

        if all(l["owned_shares"] == l["total_shares"] for l in lots):
            lots[0]["owned_shares"] -= 1

        res = _assert_parity(
            lean_bin,
            {"mode": "application", "application_date": day, "lots": lots, "adjoining_lots": pairs},
            f"fuzz-app-{trial}",
        )
        routes_seen.add(res["route"])
        tiers_seen.add(res["verification_tier"])

    assert routes_seen == {
        None,
        "single_lot",
        "majority_owned_lots",
        "staircase_connected_lots",
        "adjoining_lots",
        "mixed_lots",
        "additional_lots",
    }
    assert tiers_seen == {"tier1_official_vectors", "tier3_lean4_proved"}

    # Largest allowed case: 16 lots, 120 pairs
    big = [_lot(0, 65, owned_shares=700_000_001 + n, total_shares=10**9 - n, smallest_unit_shares=1, area=1 + n) for n in range(16)]
    big[0]["owned_shares"] = 650_000_000
    _assert_parity(
        lean_bin,
        {"mode": "application", "application_date": "2026-06-01", "lots": big, "adjoining_lots": [[a, b] for a, b in combinations(range(1, 17), 2)]},
        "fuzz-largest-16-lots",
    )

    # Randomized after_order fuzz
    for trial in range(60):
        ord_d = date(1999, 6, 7) + timedelta(days=rng.randint(0, 11000))
        payload: dict[str, Any] = {
            "mode": "after_order",
            "order_date": ord_d.isoformat(),
            "lots_in_order": rng.choice([1, 2, 5, 1000]),
        }
        if rng.random() < 0.75:
            own_d = ord_d + timedelta(days=rng.randint(0, 260))
            payload["owner_date"] = own_d.isoformat()
        if ord_d.isoformat() >= "2024-12-06" and rng.random() < 0.6:
            filed_d = date(2024, 12, 6) + timedelta(days=rng.randint(0, 900))
            since_d = filed_d - timedelta(days=rng.randint(0, 200))
            payload["occupation_notice_date"] = filed_d.isoformat()
            payload["occupied_since"] = since_d.isoformat()
        _assert_parity(lean_bin, payload, f"fuzz-order-{trial}")


def test_strict_negative_parity(lean_bin: Path) -> None:
    def assert_lean_rejects(args: list[str], label: str) -> None:
        proc = _run_lean(lean_bin, args)
        assert proc.returncode == 1, f"{label}: expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
        parsed = json.loads(proc.stdout)
        assert parsed["ok"] is False, f"{label}: expected ok=false, got {parsed}"

    # Wrong mode & arity
    assert_lean_rejects(["cap545-compulsory-sale"], "no-mode")
    assert_lean_rejects(["cap545-compulsory-sale", "unknown"], "bad-mode")
    assert_lean_rejects(["cap545-compulsory-sale", "application"], "app-no-args")
    assert_lean_rejects(["cap545-compulsory-sale", "after_order", "2026-03-10"], "order-short-args")
    assert_lean_rejects(["cap545-compulsory-sale", "after_order", "2026-03-10", "1", "-", "-", "-", "extra"], "order-extra-args")

    # Whitespace-padded & malformed required/optional dates
    for bad_date in (" 2026-06-01", "2026-06-01 ", "2026-6-1", "2026-02-30", "1999-06-06", "2091-01-01", "none", ""):
        assert_lean_rejects(
            ["cap545-compulsory-sale", "after_order", bad_date, "1", "-", "-", "-"],
            f"bad-order-date-{bad_date!r}",
        )
        assert_lean_rejects(
            ["cap545-compulsory-sale", "after_order", "2026-03-10", "1", bad_date, "-", "-"],
            f"bad-owner-date-{bad_date!r}",
        )
        assert_lean_rejects(
            ["cap545-compulsory-sale", "application", bad_date, "1", "70", "100", "0", "5", "1961-06-01", "true", "none", "not_industrial", "-", "-", "0"],
            f"bad-app-date-{bad_date!r}",
        )

    # Whitespace-padded ints, bools, enums, and "none" sentinel for optional args
    for bad_int in (" 1", "1 ", "+1", "-1", "0", "1001", "1.0", "none", ""):
        assert_lean_rejects(
            ["cap545-compulsory-sale", "after_order", "2026-03-10", bad_int, "-", "-", "-"],
            f"bad-lots-in-order-{bad_int!r}",
        )
    for bad_opt_num in ("none", " 100", "100 ", "0", "10000000001"):
        assert_lean_rejects(
            ["cap545-compulsory-sale", "application", "2026-06-01", "1", "70", "100", "0", "5", "1961-06-01", "true", "none", "not_industrial", bad_opt_num, "-", "0"],
            f"bad-area-{bad_opt_num!r}",
        )
    for bad_bool in (" true", "true ", "True", "1", "0", "yes", "none", ""):
        assert_lean_rejects(
            ["cap545-compulsory-sale", "application", "2026-06-01", "1", "70", "100", "0", "5", "1961-06-01", bad_bool, "none", "not_industrial", "-", "-", "0"],
            f"bad-bool-{bad_bool!r}",
        )
    for bad_plan in (" none", "S/K3/36 ", "S/K3/37", "Mong Kok", "-"):
        assert_lean_rejects(
            ["cap545-compulsory-sale", "application", "2026-06-01", "1", "70", "100", "0", "5", "1961-06-01", "true", bad_plan, "not_industrial", "-", "-", "0"],
            f"bad-plan-{bad_plan!r}",
        )
    for bad_ind in (" not_industrial", "not_industrial ", "other", "none"):
        assert_lean_rejects(
            ["cap545-compulsory-sale", "application", "2026-06-01", "1", "70", "100", "0", "5", "1961-06-01", "true", "none", bad_ind, "-", "-", "0"],
            f"bad-ind-{bad_ind!r}",
        )
    for bad_permits in ("none", " 1961-06-01", "1961-06-01,", ",".join(["1961-06-01"] * 21), "2026-06-02"):
        assert_lean_rejects(
            ["cap545-compulsory-sale", "application", "2026-06-01", "1", "70", "100", "0", "5", bad_permits, "false", "none", "not_industrial", "-", "-", "0"],
            f"bad-permits-{bad_permits[:20]!r}",
        )

    # Matching Python ValueError on domain constraints
    domain_cases: list[dict[str, Any]] = [
        {"mode": "application", "application_date": "1999-06-06", "lots": [_lot(70)]},
        {"mode": "application", "application_date": "2026-06-01", "lots": [_lot(100)]},
        {"mode": "application", "application_date": "2026-06-01", "lots": [_lot(50, owned_shares=96, common_part_shares=5)]},
        {"mode": "application", "application_date": "2026-06-01", "lots": [_lot(50, occupation_permit_dates=[], every_building_has_permit=True)]},
        {"mode": "application", "application_date": "2026-06-01", "lots": [_lot(50, stairs=1)]},
        {"mode": "application", "application_date": "2026-06-01", "lots": [_lot(66, area=1), _lot(80, area=1)], "adjoining_lots": [[1, 1]]},
        {"mode": "application", "application_date": "2026-06-01", "lots": [_lot(66, area=1), _lot(80, area=1)], "adjoining_lots": [[1, 2], [2, 1]]},
        {"mode": "after_order", "order_date": "2026-03-10", "lots_in_order": 1, "owner_date": "2026-03-09"},
        {"mode": "after_order", "order_date": "2026-03-10", "lots_in_order": 1, "occupied_since": "2020-01-01"},
        {"mode": "after_order", "order_date": "2024-12-05", "lots_in_order": 1, "occupied_since": "2020-01-01", "occupation_notice_date": "2024-12-06"},
        {"mode": "after_order", "order_date": "2026-03-10", "lots_in_order": 1, "occupied_since": "2026-03-02", "occupation_notice_date": "2026-03-01"},
    ]
    for i, case in enumerate(domain_cases):
        with pytest.raises(ValueError):
            execute_tool(TOOL, case)
        assert_lean_rejects(_payload_to_cli_args(case), f"domain-{i}")

    # List maxItems + 1 (17 lots, 121 pairs)
    assert_lean_rejects(["cap545-compulsory-sale", "application", "2026-06-01", "17"], "max-lots-17")
    assert_lean_rejects(
        ["cap545-compulsory-sale", "application", "2026-06-01", "1", "70", "100", "0", "5", "1961-06-01", "true", "none", "not_industrial", "-", "-", "121"],
        "max-pairs-121",
    )
    # Pair count mismatch
    assert_lean_rejects(
        ["cap545-compulsory-sale", "application", "2026-06-01", "2",
         "70", "100", "0", "5", "1961-06-01", "true", "none", "not_industrial", "-", "-",
         "70", "100", "0", "5", "1961-06-01", "true", "none", "not_industrial", "-", "-",
         "1", "1"],
        "pair-count-mismatch",
    )
