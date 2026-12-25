"""Python-vs-Lean 4.36.0 differential parity for Cap. 192 maintenance enforcement (#291)."""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap192_maintenance_enforcement import (
    ARREARS_LEAN_THEOREMS,
    ATTACHMENT_LEAN_THEOREMS,
    CHILD_ORDER_LEAN_THEOREMS,
    DEADLINE_LEAN_THEOREMS,
    DEADLINES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_maintenance_arrears_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap192_maintenance_enforcement.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "interest_note",
    "payment_note",
    "surcharge_note",
    "scope_note",
    "shortfall_note",
    "deadline_note",
    "payee_note",
    "term_note",
    "first_deduction",
    "schedule_coverage_warning",
}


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
    return "1" if v else "0"


def _fmt_instalments(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "-"
    return ",".join(f"{r['due_date']}:{r['amount_cents']}" for r in rows)


def _fmt_payments(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "-"
    return ",".join(f"{r['paid_date']}:{r['amount_cents']}" for r in rows)


def _fmt_orders(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "-"
    return ",".join(f"{r['kind']}:{r['payable_date']}:{r['amount_cents']}" for r in rows)


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    if mode == "arrears":
        rate = str(payload["court_rate_per_million"]) if "court_rate_per_million" in payload else "-"
        begun = payload.get("proceedings_begun_date", "-")
        leave = payload.get("leave_from_date", "-")
        return [
            "cap192-maintenance",
            "arrears",
            payload["calculation_date"],
            _fmt_instalments(payload["instalments"]),
            _fmt_payments(payload["payments"]),
            _fmt_orders(payload.get("court_orders", [])),
            rate,
            begun,
            leave,
        ]
    if mode == "attachment":
        start = payload.get("order_start_date", "-")
        s32 = str(payload["section_32_deductions_cents"]) if "section_32_deductions_cents" in payload else "-"
        charge = str(payload["administrative_charge_cents"]) if "administrative_charge_cents" in payload else "-"
        return [
            "cap192-maintenance",
            "attachment",
            payload["order_served_date"],
            start,
            str(payload["attached_amount_cents"]),
            str(payload["income_cents"]),
            _b(payload["income_is_wages"]),
            s32,
            charge,
        ]
    if mode == "deadline":
        return [
            "cap192-maintenance",
            "deadline",
            payload["event"],
            payload["event_date"],
        ]
    return [
        "cap192-maintenance",
        "child_order",
        payload["birth_date"],
        payload["order_date"],
        _b(payload["education_or_training"]),
        _b(payload["special_circumstances"]),
    ]


def _assert_parity(lean_bin: Path, payload: dict[str, Any]) -> dict[str, Any]:
    py_res = execute_tool(TOOL, payload)
    proc = subprocess.run(
        [str(lean_bin), *_payload_to_cli_args(payload)],
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=15,
    )
    assert proc.returncode == 0, f"Lean CLI failed for {payload}: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    py_clean = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
    assert lean_res == py_clean, f"Mismatch for {payload}\nLEAN={lean_res}\nPY={py_clean}"
    return py_res


def test_all_exported_theorems_are_general_property() -> None:
    all_theorems = (
        ARREARS_LEAN_THEOREMS
        + ATTACHMENT_LEAN_THEOREMS
        + DEADLINE_LEAN_THEOREMS
        + CHILD_ORDER_LEAN_THEOREMS
    )
    assert len(all_theorems) == 28
    for fqn in all_theorems:
        assert LEAN_THEOREM_KINDS.get(fqn) == GENERAL_PROPERTY, f"{fqn} not general_property"


def test_vectors_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_boundary_cliffs_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        # Arrears: pre-2005-05-01 cutoff vs on cutoff
        {
            "mode": "arrears",
            "calculation_date": "2005-05-01",
            "instalments": [{"due_date": "2005-04-30", "amount_cents": 36_500_000}],
            "payments": [],
        },
        {
            "mode": "arrears",
            "calculation_date": "2005-05-31",
            "instalments": [{"due_date": "2005-05-01", "amount_cents": 36_500_000}],
            "payments": [],
        },
        # DD v LKW multi-year rate resets
        {
            "mode": "arrears",
            "calculation_date": "2012-05-18",
            "instalments": [{"due_date": "2008-06-05", "amount_cents": 173_546_000}],
            "payments": [{"paid_date": "2012-05-18", "amount_cents": 55_369_478 + 173_546_000}],
            "proceedings_begun_date": "2008-06-05",
        },
        # Schedule coverage boundary: 2027-04-01 (covered -> Tier 3) vs 2027-04-02 (uncovered -> Tier 1, no theorems)
        {
            "mode": "arrears",
            "calculation_date": "2027-04-01",
            "instalments": [{"due_date": "2026-04-01", "amount_cents": 36_500_000}],
            "payments": [],
        },
        {
            "mode": "arrears",
            "calculation_date": "2027-04-02",
            "instalments": [{"due_date": "2026-04-01", "amount_cents": 36_500_000}],
            "payments": [],
            "proceedings_begun_date": "2027-04-01",
        },
        # Court rate bypasses schedule coverage
        {
            "mode": "arrears",
            "calculation_date": "2027-05-01",
            "instalments": [{"due_date": "2026-04-01", "amount_cents": 36_500_000}],
            "payments": [],
            "court_rate_per_million": 0,
            "proceedings_begun_date": "2026-05-01",
        },
        # s. 12 leap-year 12-month boundaries
        {
            "mode": "arrears",
            "calculation_date": "2025-02-28",
            "instalments": [{"due_date": "2024-02-29", "amount_cents": 10_000}],
            "payments": [],
        },
        {
            "mode": "arrears",
            "calculation_date": "2025-03-01",
            "instalments": [{"due_date": "2024-02-29", "amount_cents": 10_000}],
            "payments": [],
        },
        {
            "mode": "arrears",
            "calculation_date": "2024-02-28",
            "instalments": [{"due_date": "2023-02-28", "amount_cents": 10_000}],
            "payments": [],
        },
        {
            "mode": "arrears",
            "calculation_date": "2024-02-29",
            "instalments": [{"due_date": "2023-02-28", "amount_cents": 10_000}],
            "payments": [],
        },
        # Partial interest payment ambiguity note -> Tier 1 step-down
        {
            "mode": "arrears",
            "calculation_date": "2026-04-11",
            "instalments": [
                {"due_date": "2023-01-01", "amount_cents": 36_500_000},
                {"due_date": "2026-04-01", "amount_cents": 36_500_000},
            ],
            "payments": [{"paid_date": "2026-04-11", "amount_cents": 80_000}],
        },
        # Leave granted with early payment ambiguity note -> Tier 1 step-down
        {
            "mode": "arrears",
            "calculation_date": "2026-04-11",
            "instalments": [
                {"due_date": "2024-06-01", "amount_cents": 36_500_000},
                {"due_date": "2026-04-01", "amount_cents": 36_500_000},
            ],
            "payments": [{"paid_date": "2025-06-01", "amount_cents": 1_000_000}],
            "leave_from_date": "2026-04-06",
        },
        # Full s. 28AA(6) waterfall boundary
        {
            "mode": "arrears",
            "calculation_date": "2026-05-11",
            "instalments": [
                {"due_date": "2026-04-01", "amount_cents": 36_500_000},
                {"due_date": "2026-05-01", "amount_cents": 36_500_000},
            ],
            "payments": [{"paid_date": "2026-05-11", "amount_cents": 400_901}],
            "court_orders": [
                {"kind": "arrears", "payable_date": "2026-05-10", "amount_cents": 700},
                {"kind": "costs", "payable_date": "2026-05-10", "amount_cents": 500},
                {"kind": "surcharge", "payable_date": "2026-05-11", "amount_cents": 300},
                {"kind": "interest", "payable_date": "2026-05-11", "amount_cents": 100},
            ],
        },
        # Equal due dates preserve original order
        {
            "mode": "arrears",
            "calculation_date": "2026-04-01",
            "instalments": [
                {"due_date": "2026-04-01", "amount_cents": 300},
                {"due_date": "2026-04-01", "amount_cents": 200},
            ],
            "payments": [
                {"paid_date": "2026-04-01", "amount_cents": 100},
                {"paid_date": "2026-04-01", "amount_cents": 150},
            ],
            "court_orders": [
                {"kind": "costs", "payable_date": "2026-04-01", "amount_cents": 30},
                {"kind": "costs", "payable_date": "2026-04-01", "amount_cents": 40},
            ],
        },
        # Attachment cliffs
        {
            "mode": "attachment",
            "order_served_date": "2026-06-01",
            "order_start_date": "2026-06-16",
            "attached_amount_cents": 600_000,
            "income_cents": 720_000,
            "income_is_wages": True,
            "section_32_deductions_cents": 100_000,
            "administrative_charge_cents": 50_000,
        },
        {
            "mode": "attachment",
            "order_served_date": "2026-06-01",
            "order_start_date": "2026-06-14",
            "attached_amount_cents": 600_000,
            "income_cents": 599_999,
            "income_is_wages": False,
        },
        # All 8 deadlines
        *[
            {"mode": "deadline", "event": ev, "event_date": "2026-12-20"}
            for ev in DEADLINES
        ],
        # Child order cliffs incl. Feb 29 -> Mar 1
        {
            "mode": "child_order",
            "birth_date": "2008-02-29",
            "order_date": "2026-02-28",
            "education_or_training": False,
            "special_circumstances": False,
        },
        {
            "mode": "child_order",
            "birth_date": "2008-02-29",
            "order_date": "2026-03-01",
            "education_or_training": False,
            "special_circumstances": False,
        },
        {
            "mode": "child_order",
            "birth_date": "2008-06-15",
            "order_date": "2026-06-15",
            "education_or_training": True,
            "special_circumstances": True,
        },
    ]
    for case in cases:
        res = _assert_parity(lean_bin, case)
        if case["mode"] == "arrears" and case["calculation_date"] == "2027-04-02":
            assert res["verification_tier"] == "tier1_official_vectors"
            assert res["lean_theorems"] == []
        if case["mode"] == "arrears" and case["calculation_date"] == "2027-04-01":
            assert res["verification_tier"] == "tier3_lean4_proved"
            assert res["lean_theorems"] == list(ARREARS_LEAN_THEOREMS)
        if case["mode"] == "arrears" and case.get("leave_from_date") == "2026-04-06":
            assert res["verification_tier"] == "tier1_official_vectors"
            assert res["lean_theorems"] == []
            assert "verification_scope_note" in res
        if (
            case["mode"] == "arrears"
            and case["payments"] == [{"paid_date": "2026-04-11", "amount_cents": 80_000}]
        ):
            assert res["verification_tier"] == "tier1_official_vectors"
            assert res["lean_theorems"] == []
            assert "verification_scope_note" in res


def test_randomized_differential_parity(lean_bin: Path) -> None:
    rng = random.Random(291)
    leave_tested = 0
    for _ in range(30):
        start = dt.date(2005, 1, 1) + dt.timedelta(days=rng.randrange(7_600))
        end = max(start + dt.timedelta(days=rng.randrange(1, 900)), dt.date(2005, 5, 1))
        span = (end - start).days
        insts = [
            {
                "due_date": (start + dt.timedelta(days=rng.randrange(span + 1))).isoformat(),
                "amount_cents": rng.randrange(1, 2_000_000),
            }
            for _ in range(rng.randrange(1, 8))
        ]
        pays = [
            {
                "paid_date": (start + dt.timedelta(days=rng.randrange(span + 1))).isoformat(),
                "amount_cents": rng.randrange(1, 10 ** rng.randrange(2, 8)),
            }
            for _ in range(rng.randrange(6))
        ]
        ords = [
            {
                "kind": rng.choice(["interest", "surcharge", "costs", "arrears"]),
                "payable_date": (start + dt.timedelta(days=rng.randrange(span + 1))).isoformat(),
                "amount_cents": rng.randrange(1, 500_000),
            }
            for _ in range(rng.randrange(4))
        ]
        arr_case: dict[str, Any] = {
            "mode": "arrears",
            "calculation_date": end.isoformat(),
            "instalments": insts,
            "payments": pays,
            "court_orders": ords,
        }
        if rng.choice([True, False]):
            arr_case["court_rate_per_million"] = rng.randrange(200_000)
        if rng.choice([True, False]):
            arr_case["proceedings_begun_date"] = (
                start + dt.timedelta(days=rng.randrange(span + 1))
            ).isoformat()
        res = _assert_parity(lean_bin, arr_case)
        if res["leave"] == "needed":
            leave_case = {
                **arr_case,
                "leave_from_date": (
                    start + dt.timedelta(days=rng.randrange(span + 1))
                ).isoformat(),
            }
            _assert_parity(lean_bin, leave_case)
            leave_tested += 1
    assert leave_tested > 0

    for _ in range(15):
        is_wages = rng.choice([True, False])
        income = rng.randint(0, 5_000_000)
        served = dt.date(2020, 1, 1) + dt.timedelta(days=rng.randrange(3000))
        att_case: dict[str, Any] = {
            "mode": "attachment",
            "order_served_date": served.isoformat(),
            "attached_amount_cents": rng.randint(0, 5_000_000),
            "income_cents": income,
            "income_is_wages": is_wages,
        }
        if rng.choice([True, False]):
            att_case["order_start_date"] = (served + dt.timedelta(days=rng.randint(0, 45))).isoformat()
        if is_wages:
            att_case["section_32_deductions_cents"] = rng.randint(0, income)
        if rng.choice([True, False]):
            att_case["administrative_charge_cents"] = rng.randint(0, 50_000)
        _assert_parity(lean_bin, att_case)

        ev_date = dt.date(2020, 1, 1) + dt.timedelta(days=rng.randrange(3000))
        _assert_parity(
            lean_bin,
            {
                "mode": "deadline",
                "event": rng.choice(list(DEADLINES)),
                "event_date": ev_date.isoformat(),
            },
        )

        # Include month-end days 29..31 and Feb 29 leap years explicitly.
        if rng.choice([True, False]):
            leap_year = rng.choice([2000, 2004, 2008, 2012, 2016, 2020])
            bd = dt.date(leap_year, 2, 29)
        else:
            yr = rng.randint(1995, 2020)
            mo = rng.choice([1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
            max_day = 30 if mo in (4, 6, 9, 11) else 31
            bd = dt.date(yr, mo, rng.randint(29, max_day))
        od = bd + dt.timedelta(days=rng.randint(0, 10_000))
        _assert_parity(
            lean_bin,
            {
                "mode": "child_order",
                "birth_date": bd.isoformat(),
                "order_date": od.isoformat(),
                "education_or_training": rng.choice([True, False]),
                "special_circumstances": rng.choice([True, False]),
            },
        )


@pytest.mark.parametrize(
    ("cli_args", "py_payload"),
    [
        (
            ["cap192-maintenance", "bad_mode"],
            {"mode": "bad_mode"},
        ),
        (
            ["cap192-maintenance", "arrears", "2005-04-30", "2005-04-01:100", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2005-04-30", "instalments": [{"due_date": "2005-04-01", "amount_cents": 100}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "-", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-12:100", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-12", "amount_cents": 100}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:100", "2026-04-12:10", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": [{"paid_date": "2026-04-12", "amount_cents": 10}]},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:100", "-", "costs:2026-04-12:10", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": [], "court_orders": [{"kind": "costs", "payable_date": "2026-04-12", "amount_cents": 10}]},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:100", "-", "-", "-", "2026-04-12", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": [], "proceedings_begun_date": "2026-04-12"},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2024-04-01:100", "-", "-", "-", "-", "2026-04-12"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2024-04-01", "amount_cents": 100}], "payments": [], "leave_from_date": "2026-04-12"},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:100", "-", "-", "-", "-", "2026-04-05"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": [], "leave_from_date": "2026-04-05"},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:100", "-", "-", "1000001", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": [], "court_rate_per_million": 1_000_001},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:10000000000001", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 10**13 + 1}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", ",".join(["2026-04-01:1"] * 401), "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 1}] * 401, "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2100-01-01", "2026-04-01:100", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2100-01-01", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-02-30", "2026-04-01:100", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-02-30", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", " 2026-04-11", "2026-04-01:100", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": " 2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11 ", "2026-04-01:100", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11 ", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01: 100", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": " 100"}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:100", "-", " costs:2026-04-01:10", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": [], "court_orders": [{"kind": " costs", "payable_date": "2026-04-01", "amount_cents": 10}]},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:100", "-", "fine:2026-04-01:10", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": [], "court_orders": [{"kind": "fine", "payable_date": "2026-04-01", "amount_cents": 10}]},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:-1", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": -1}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:1.5", "-", "-", "-", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": "1.5"}], "payments": []},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11", "2026-04-01:100", "-", "-", " -", "-", "-"],
            {"mode": "arrears", "calculation_date": "2026-04-11", "instalments": [{"due_date": "2026-04-01", "amount_cents": 100}], "payments": [], "court_rate_per_million": " -"},
        ),
        (
            ["cap192-maintenance", "arrears", "2026-04-11"],
            {"mode": "arrears", "calculation_date": "2026-04-11"},
        ),
        (
            ["cap192-maintenance", "attachment", "2026-06-01", "-", "100", "100", "1", "-", "-"],
            {"mode": "attachment", "order_served_date": "2026-06-01", "attached_amount_cents": 100, "income_cents": 100, "income_is_wages": True},
        ),
        (
            ["cap192-maintenance", "attachment", "2026-06-01", "-", "100", "100", "0", "0", "-"],
            {"mode": "attachment", "order_served_date": "2026-06-01", "attached_amount_cents": 100, "income_cents": 100, "income_is_wages": False, "section_32_deductions_cents": 0},
        ),
        (
            ["cap192-maintenance", "attachment", "2026-06-01", "-", "100", "100", "1", "101", "-"],
            {"mode": "attachment", "order_served_date": "2026-06-01", "attached_amount_cents": 100, "income_cents": 100, "income_is_wages": True, "section_32_deductions_cents": 101},
        ),
        (
            ["cap192-maintenance", "attachment", "2026-06-01", "-", "100", "100", "0", "-", "50001"],
            {"mode": "attachment", "order_served_date": "2026-06-01", "attached_amount_cents": 100, "income_cents": 100, "income_is_wages": False, "administrative_charge_cents": 50_001},
        ),
        (
            ["cap192-maintenance", "attachment", "2026-06-01", "-", "100", "100", " 1", "0", "-"],
            {"mode": "attachment", "order_served_date": "2026-06-01", "attached_amount_cents": 100, "income_cents": 100, "income_is_wages": " 1", "section_32_deductions_cents": 0},
        ),
        (
            ["cap192-maintenance", "attachment", "2026-06-01", "-", "100", "100", "yes", "-", "-"],
            {"mode": "attachment", "order_served_date": "2026-06-01", "attached_amount_cents": 100, "income_cents": 100, "income_is_wages": "yes"},
        ),
        (
            ["cap192-maintenance", "attachment", "2026-06-01", " -", "100", "100", "0", "-", "-"],
            {"mode": "attachment", "order_served_date": "2026-06-01", "order_start_date": " -", "attached_amount_cents": 100, "income_cents": 100, "income_is_wages": False},
        ),
        (
            ["cap192-maintenance", "attachment", "2026-06-01", "-", "100", "100", "0"],
            {"mode": "attachment", "order_served_date": "2026-06-01", "attached_amount_cents": 100, "income_cents": 100},
        ),
        (
            ["cap192-maintenance", "deadline", "unknown_event", "2026-06-01"],
            {"mode": "deadline", "event": "unknown_event", "event_date": "2026-06-01"},
        ),
        (
            ["cap192-maintenance", "deadline", " verification_order_made", "2026-06-01"],
            {"mode": "deadline", "event": " verification_order_made", "event_date": "2026-06-01"},
        ),
        (
            ["cap192-maintenance", "deadline", "verification_order_made", "2026-06-01 "],
            {"mode": "deadline", "event": "verification_order_made", "event_date": "2026-06-01 "},
        ),
        (
            ["cap192-maintenance", "child_order", "2026-06-15", "2026-06-14", "0", "0"],
            {"mode": "child_order", "birth_date": "2026-06-15", "order_date": "2026-06-14", "education_or_training": False, "special_circumstances": False},
        ),
        (
            ["cap192-maintenance", "child_order", "2008-06-15", "2026-06-14", "2", "0"],
            {"mode": "child_order", "birth_date": "2008-06-15", "order_date": "2026-06-14", "education_or_training": 2, "special_circumstances": False},
        ),
        (
            ["cap192-maintenance", "child_order", "2008-06-15", "2026-06-14"],
            {"mode": "child_order", "birth_date": "2008-06-15", "order_date": "2026-06-14"},
        ),
    ],
)
def test_invalid_cli_inputs_rejected_parity(
    lean_bin: Path, cli_args: list[str], py_payload: dict[str, Any]
) -> None:
    with pytest.raises(ValueError):
        execute_tool(TOOL, py_payload)
    proc = subprocess.run([str(lean_bin), *cli_args], capture_output=True, encoding="utf-8", check=False, timeout=15)
    assert proc.returncode != 0
    err_doc = json.loads(proc.stdout)
    assert err_doc["ok"] is False
