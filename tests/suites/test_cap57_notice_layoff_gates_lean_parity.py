"""Python-vs-Lean 4.36.0 differential parity for `hk_cap57_notice_layoff_eval` (#318).

Compares full evaluated receipts against native Lean CLI commands `hk-rules cap57-notice`
and `hk-rules cap57-layoff`. Only Python-layer metadata keys (`fact_provenance`,
`lean_theorem_kinds`, `holiday_coverage_years`, `holiday_coverage_complete`,
`stale_weight_warning`) are excluded; when holiday coverage steps down a receipt to
`tier1_official_vectors` in Python, that step-down is asserted explicitly.
"""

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
from hk_rules_mcp.rules.cap57_notice_layoff_gates import (
    LAYOFF_LEAN_THEOREMS,
    NOTICE_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap57_notice_layoff_eval"
HOLIDAYS_PATH = REPO_ROOT / "facts" / "hk_public_holidays.json"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap57_notice_layoff_gates.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
}

HOLIDAY_DATA = json.loads(HOLIDAYS_PATH.read_text(encoding="utf-8"))
PINNED_HOLIDAYS: list[str] = [h["date"] for h in HOLIDAY_DATA["holidays"]]
HOLIDAYS_ARG = ",".join(PINNED_HOLIDAYS) if PINNED_HOLIDAYS else "-"
DAY = dt.timedelta(days=1)


def _default_lean_bin() -> Path:
    name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
    return REPO_ROOT / ".lake" / "build" / "bin" / name


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else _default_lean_bin()
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, command: str, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), command, *args],
        check=False,
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=15,
    )
    assert proc.stdout.strip(), f"Empty stdout from {command}; stderr={proc.stderr!r}"
    return proc.returncode, json.loads(proc.stdout)


def _opt(val: Any) -> str:
    if val is None:
        return "-"
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val)


def _notice_args(case: dict[str, Any], holidays: str = HOLIDAYS_ARG) -> list[str]:
    return [
        case["employment_start_date"],
        case["notice_date"],
        _opt(case.get("notice_ends_on")),
        _opt(case.get("last_day")),
        _opt(case["on_probation"]),
        _opt(case["has_continuous_contract"]),
        _opt(case.get("agreed_notice_length")),
        _opt(case.get("agreed_notice_unit")),
        _opt(case.get("contract_term")),
        _opt(case.get("average_daily_wages_cents")),
        _opt(case.get("average_monthly_wages_cents")),
        _opt(case.get("reference_wages_cents")),
        _opt(case.get("reference_period_start")),
        _opt(case.get("reference_period_end")),
        _opt(case.get("disregarded_days")),
        _opt(case.get("disregarded_wages_cents")),
        _opt(case.get("unpaid_days_in_notice")),
        holidays,
    ]


def _layoff_args(case: dict[str, Any]) -> list[str]:
    weeks = [
        f"{w['normal_working_days']},{w['days_without_work']},{w.get('days_paid_in_full', 0)},{w.get('days_paid_in_part', 0)}"
        for w in case["weeks"]
    ]
    return [
        _opt(case["pay_depends_on_work"]),
        case["first_week_start"],
        ";".join(weeks),
    ]


def _strip_py_only(receipt: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in receipt.items() if k not in PYTHON_ONLY_KEYS}


def _assert_parity(binary: Path, case: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    py = execute_tool(TOOL, case)
    if case["mode"] == "termination_notice":
        code, lean = _run_lean(binary, "cap57-notice", _notice_args(case))
    else:
        code, lean = _run_lean(binary, "cap57-layoff", _layoff_args(case))
    assert code == 0, (case, lean)
    py_cmp = _strip_py_only(py)
    if py.get("holiday_coverage_complete") is False:
        assert py["verification_tier"] == "tier1_official_vectors", (case, py)
        assert py.get("lean_theorems") == [] and not py.get("lean_theorem_kinds"), (case, py)
        assert "stale_weight_warning" in py, (case, py)
        py_cmp = {k: v for k, v in py_cmp.items() if k not in ("verification_tier", "lean_theorems")}
        lean_cmp = {k: v for k, v in lean.items() if k not in ("verification_tier", "lean_theorems")}
        assert py_cmp == lean_cmp, (case, py_cmp, lean_cmp)
    else:
        assert py_cmp == lean, (case, py_cmp, lean)
        if py["verification_tier"] == "tier3_lean4_proved":
            assert py["lean_theorems"] and py.get("lean_theorem_kinds"), (case, py)
        else:
            assert py["verification_tier"] == "tier1_official_vectors"
            assert py["lean_theorems"] == [] and not py.get("lean_theorem_kinds"), (case, py)
    return py, lean


def _assert_cli_reject(binary: Path, command: str, args: list[str]) -> dict[str, Any]:
    code, lean = _run_lean(binary, command, args)
    assert code == 1, (command, args, lean)
    assert lean.get("ok") is False, (command, args, lean)
    return lean


def test_theorem_lists_registered_and_general_property() -> None:
    all_theorems = set(NOTICE_LEAN_THEOREMS) | set(LAYOFF_LEAN_THEOREMS)
    assert len(all_theorems) >= 15
    for name in all_theorems:
        assert LEAN_THEOREM_KINDS.get(name) == GENERAL_PROPERTY, name


def test_all_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 19
    for vec in vectors:
        _assert_parity(lean_bin, vec["input"])


def test_step_down_honesty_every_mode(lean_bin: Path) -> None:
    monthly = {
        "mode": "termination_notice",
        "employment_start_date": "2020-01-01",
        "notice_date": "2026-06-15",
        "on_probation": False,
        "has_continuous_contract": True,
    }
    cases = [
        # none_set (fixed term, no agreed notice)
        {**monthly, "contract_term": "fixed_term"},
        # 0 days agreed under continuous contract (non-probation)
        {**monthly, "agreed_notice_length": 0, "agreed_notice_unit": "days"},
        # Probation notice crossing first month end
        {
            **monthly,
            "employment_start_date": "2026-05-16",
            "notice_date": "2026-06-10",
            "notice_ends_on": "2026-06-17",
            "on_probation": True,
        },
        # Multi-month sequential vs together divergence (2026-03-30 + 2 months)
        {**monthly, "notice_date": "2026-03-30", "agreed_notice_length": 2, "agreed_notice_unit": "months"},
        # Short notice (<=6 days) extended by Cap. 1 s. 71(1)(d) and (b)
        {
            **monthly,
            "has_continuous_contract": False,
            "notice_date": "2026-12-24",
            "agreed_notice_length": 3,
            "agreed_notice_unit": "days",
        },
        # 7-day notice ending on Sunday extended by Cap. 1 s. 71(1)(b)
        {**monthly, "notice_date": "2026-06-14", "agreed_notice_length": 7, "agreed_notice_unit": "days"},
        # Notice shorter than required with wages
        {**monthly, "notice_ends_on": "2026-06-30", "average_monthly_wages_cents": 2_000_000},
        # Notice longer than required, cut short with wages
        {
            **monthly,
            "notice_ends_on": "2026-09-14",
            "last_day": "2026-06-30",
            "average_monthly_wages_cents": 2_000_000,
        },
        # Lay-off Concise Guide divergence (days_paid_in_part)
        {
            "mode": "lay_off",
            "pay_depends_on_work": True,
            "first_week_start": "2026-06-07",
            "weeks": [
                {"normal_working_days": 5, "days_without_work": 3, "days_paid_in_part": 3},
                {"normal_working_days": 5, "days_without_work": 3, "days_paid_in_part": 3},
                {"normal_working_days": 5, "days_without_work": 3, "days_paid_in_part": 3},
                {"normal_working_days": 5, "days_without_work": 2, "days_paid_in_part": 2},
            ],
        },
    ]
    for case in cases:
        py, lean = _assert_parity(lean_bin, case)
        assert py["verification_tier"] == "tier1_official_vectors", case
        assert lean["verification_tier"] == "tier1_official_vectors", case
        assert py["lean_theorems"] == [] and lean["lean_theorems"] == []
        assert not py.get("lean_theorem_kinds")
        assert "verification_scope_note" in py and "verification_scope_note" in lean

    # Holiday coverage incomplete (2024 and 2028)
    for out_of_cov in ("2024-06-03", "2027-12-28"):
        py, _ = _assert_parity(
            lean_bin,
            {**monthly, "notice_date": out_of_cov, "agreed_notice_length": 7, "agreed_notice_unit": "days"},
        )
        assert py["holiday_coverage_complete"] is False
        assert py["verification_tier"] == "tier1_official_vectors"
        assert py["lean_theorems"] == [] and not py.get("lean_theorem_kinds")
        assert "stale_weight_warning" in py


def test_boundary_and_cliff_sweeps(lean_bin: Path) -> None:
    monthly = {
        "mode": "termination_notice",
        "employment_start_date": "2020-01-01",
        "notice_date": "2026-06-15",
        "on_probation": False,
        "has_continuous_contract": True,
    }
    # Probation first-month cliff
    for nd in ("2026-06-14", "2026-06-15", "2026-06-16"):
        _assert_parity(lean_bin, {**monthly, "employment_start_date": "2026-05-16", "notice_date": nd, "on_probation": True})
    # Agreed notice day cliff (0, 6, 7, 8)
    for d in (0, 6, 7, 8):
        for cont in (True, False):
            _assert_parity(
                lean_bin,
                {**monthly, "has_continuous_contract": cont, "agreed_notice_length": d, "agreed_notice_unit": "days"},
            )
    # Short period 6 vs 7 day boundary around Easter 2026
    for d in (5, 6, 7):
        _assert_parity(
            lean_bin,
            {
                **monthly,
                "has_continuous_contract": False,
                "notice_date": "2026-04-02",
                "agreed_notice_length": d,
                "agreed_notice_unit": "days",
            },
        )
    # notice_ends_on cliff: ends - 1, ends, ends + 1
    for stated in ("2026-07-13", "2026-07-14", "2026-07-15"):
        _assert_parity(lean_bin, {**monthly, "notice_ends_on": stated, "average_monthly_wages_cents": 2_000_000})
    # 2007-07-13 cutoff
    _assert_parity(lean_bin, {**monthly, "employment_start_date": "2000-01-01", "notice_date": "2007-07-13"})
    # Lay-off 4-week cliff (9, 10, 11 of 20)
    for idle_total in (9, 10, 11):
        rows = [
            {"normal_working_days": 5, "days_without_work": 5},
            {"normal_working_days": 5, "days_without_work": idle_total - 5 if idle_total < 11 else 5},
            {"normal_working_days": 5, "days_without_work": 0},
            {"normal_working_days": 5, "days_without_work": max(0, idle_total - 10)},
        ]
        _assert_parity(lean_bin, {"mode": "lay_off", "pay_depends_on_work": True, "first_week_start": "2026-06-07", "weeks": rows})
    # Lay-off 26-week cliff (51, 52, 53 of 156)
    for last_idle in (1, 2, 3):
        rows = [{"normal_working_days": 6, "days_without_work": 2}] * 25 + [
            {"normal_working_days": 6, "days_without_work": last_idle}
        ]
        _assert_parity(lean_bin, {"mode": "lay_off", "pay_depends_on_work": True, "first_week_start": "2026-06-07", "weeks": rows})
    # 1997-07-06 earliest valid Sunday
    _assert_parity(
        lean_bin,
        {
            "mode": "lay_off",
            "pay_depends_on_work": True,
            "first_week_start": "1997-07-06",
            "weeks": [{"normal_working_days": 5, "days_without_work": 5}] * 4,
        },
    )


def test_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(3182026)
    for _ in range(120):
        given = dt.date(2025, 1, 1) + rng.randrange(700) * DAY
        hired = given - rng.choice((0, 5, 27, 29, 30, 31, 45, 400)) * DAY
        probation = rng.random() < 0.4
        continuous = rng.random() < 0.7
        term = rng.choice((None, "open_ended", "fixed_term", "fixed_term_treated_as_monthly"))
        agreed = rng.choice((None, (0, "days"), (3, "days"), (6, "days"), (7, "days"), (14, "days"), (2, "weeks"), (1, "months"), (2, "months")))
        case: dict[str, Any] = {
            "mode": "termination_notice",
            "employment_start_date": hired.isoformat(),
            "notice_date": given.isoformat(),
            "on_probation": probation,
            "has_continuous_contract": continuous,
        }
        if term is not None:
            case["contract_term"] = term
        if agreed is not None:
            case["agreed_notice_length"], case["agreed_notice_unit"] = agreed
        if rng.random() < 0.7:
            stated = given + rng.choice((0, 5, 7, 14, 28, 30, 45, 70)) * DAY
            case["notice_ends_on"] = stated.isoformat()
            if rng.random() < 0.5:
                case["last_day"] = (given + rng.randint(0, (stated - given).days) * DAY).isoformat()
        # Probe required unit first so valid wage fields match Python rules
        probe = execute_tool(TOOL, case)
        unit = probe["required_notice_unit"]
        if unit is not None and probe["required_notice_length"]:
            if rng.random() < 0.6:
                if unit == "months":
                    if rng.random() < 0.5:
                        case["average_monthly_wages_cents"] = rng.randrange(1, 5_000_000)
                    else:
                        prev_month_end = given.replace(day=1) - DAY
                        ref_start = dt.date(prev_month_end.year - 1, prev_month_end.month + 1, 1) if prev_month_end.month < 12 else dt.date(prev_month_end.year, 1, 1)
                        if hired <= ref_start:
                            case["reference_wages_cents"] = rng.randrange(100_000, 60_000_000)
                            case["reference_period_start"] = ref_start.isoformat()
                            case["reference_period_end"] = prev_month_end.isoformat()
                            if rng.random() < 0.5:
                                case["disregarded_days"] = rng.randint(1, 30)
                                case["disregarded_wages_cents"] = rng.randint(0, case["reference_wages_cents"] // 10)
                else:
                    whole = probe["required_notice_length"] * (7 if unit == "weeks" else 1)
                    case["average_daily_wages_cents"] = rng.randrange(1, 500_000)
                    case["unpaid_days_in_notice"] = rng.randint(0, whole)
        _assert_parity(lean_bin, case)

    # Randomized lay-off fuzz
    for _ in range(80):
        n_weeks = rng.choice((4, 5, 10, 25, 26, 30, 40))
        rows = []
        for _ in range(n_weeks):
            normal = rng.randint(0, 7)
            idle = rng.randint(0, normal)
            in_full = rng.randint(0, idle) if rng.random() < 0.4 else 0
            in_part = rng.randint(0, idle - in_full) if rng.random() < 0.3 else 0
            rows.append({
                "normal_working_days": normal,
                "days_without_work": idle,
                "days_paid_in_full": in_full,
                "days_paid_in_part": in_part,
            })
        case = {
            "mode": "lay_off",
            "pay_depends_on_work": rng.random() < 0.85,
            "first_week_start": (dt.date(2026, 6, 7) + 7 * rng.randint(0, 10) * DAY).isoformat(),
            "weeks": rows,
        }
        _assert_parity(lean_bin, case)


def test_strict_negative_parity(lean_bin: Path) -> None:
    base_notice = {
        "mode": "termination_notice",
        "employment_start_date": "2020-01-01",
        "notice_date": "2026-06-15",
        "on_probation": False,
        "has_continuous_contract": True,
    }
    base_args = _notice_args(base_notice)

    def mut(idx: int, val: str) -> list[str]:
        out = list(base_args)
        out[idx] = val
        return out

    # Wrong arity
    _assert_cli_reject(lean_bin, "cap57-notice", base_args[:-1])
    _assert_cli_reject(lean_bin, "cap57-notice", [*base_args, "extra"])
    _assert_cli_reject(lean_bin, "cap57-layoff", ["true", "2026-06-07"])
    _assert_cli_reject(lean_bin, "cap57-layoff", ["true", "2026-06-07", "5,5,0,0;5,5,0,0;5,5,0,0;5,5,0,0", "extra"])

    # Whitespace-padded & malformed required/optional dates
    for bad_date in (" 2026-06-15", "2026-06-15 ", "2026-6-15", "2026-02-30", "20260615", "2026/06/15"):
        _assert_cli_reject(lean_bin, "cap57-notice", mut(0, bad_date))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(1, bad_date))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(2, bad_date))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(3, bad_date))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(12, bad_date))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(13, bad_date))
        _assert_cli_reject(lean_bin, "cap57-layoff", ["true", bad_date, "5,5,0,0;5,5,0,0;5,5,0,0;5,5,0,0"])

    # Padded "-" sentinels and "none" sentinel
    for bad_opt in (" -", "- ", "none", "NONE", ""):
        _assert_cli_reject(lean_bin, "cap57-notice", mut(2, bad_opt))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(6, bad_opt))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(7, bad_opt))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(8, bad_opt))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(17, bad_opt))

    # Whitespace-padded bools, ints, enums
    for bad_bool in (" true", "false ", "1", "0", "True"):
        _assert_cli_reject(lean_bin, "cap57-notice", mut(4, bad_bool))
        _assert_cli_reject(lean_bin, "cap57-notice", mut(5, bad_bool))
        _assert_cli_reject(lean_bin, "cap57-layoff", [bad_bool, "2026-06-07", "5,5,0,0;5,5,0,0;5,5,0,0;5,5,0,0"])
    for bad_int in (" 7", "7 ", "-1", "7.0", "+7"):
        args = mut(7, "days")
        args[6] = bad_int
        _assert_cli_reject(lean_bin, "cap57-notice", args)
    for bad_enum in (" days", "months ", "years"):
        args = mut(6, "7")
        args[7] = bad_enum
        _assert_cli_reject(lean_bin, "cap57-notice", args)
    for bad_term in (" open_ended", "fixed_term ", "fixed"):
        _assert_cli_reject(lean_bin, "cap57-notice", mut(8, bad_term))

    # Domain & bound rejections (both Python ValueError and Lean ok=false)
    bad_py_notice = [
        {**base_notice, "notice_date": "2007-07-12"},
        {**base_notice, "agreed_notice_length": 7},
        {**base_notice, "agreed_notice_unit": "days"},
        {**base_notice, "agreed_notice_length": 367, "agreed_notice_unit": "days"},
        {**base_notice, "agreed_notice_length": 0, "agreed_notice_unit": "months"},
        {**base_notice, "agreed_notice_length": 25, "agreed_notice_unit": "months"},
        {**base_notice, "agreed_notice_length": 105, "agreed_notice_unit": "weeks"},
        {**base_notice, "last_day": "2026-06-20"},
        {**base_notice, "average_monthly_wages_cents": 10**15 + 1},
        {**base_notice, "disregarded_days": 366, "disregarded_wages_cents": 0},
        {
            **base_notice,
            "agreed_notice_length": 7,
            "agreed_notice_unit": "days",
            "average_daily_wages_cents": 50_000,
            "unpaid_days_in_notice": 8,
        },
    ]
    for case in bad_py_notice:
        with pytest.raises(ValueError):
            execute_tool(TOOL, case)
        _assert_cli_reject(lean_bin, "cap57-notice", _notice_args(case))

    # Lay-off domain & list-bound rejections (minItems - 1, maxItems + 1, non-Sunday, < 1997-07-01, bad week counts)
    bad_py_layoff = [
        {
            "mode": "lay_off",
            "pay_depends_on_work": True,
            "first_week_start": "2026-06-08",  # Monday
            "weeks": [{"normal_working_days": 5, "days_without_work": 5}] * 4,
        },
        {
            "mode": "lay_off",
            "pay_depends_on_work": True,
            "first_week_start": "1997-06-29",
            "weeks": [{"normal_working_days": 5, "days_without_work": 5}] * 4,
        },
        {
            "mode": "lay_off",
            "pay_depends_on_work": True,
            "first_week_start": "2026-06-07",
            "weeks": [{"normal_working_days": 5, "days_without_work": 5}] * 3,
        },
        {
            "mode": "lay_off",
            "pay_depends_on_work": True,
            "first_week_start": "2026-06-07",
            "weeks": [{"normal_working_days": 5, "days_without_work": 5}] * 105,
        },
        {
            "mode": "lay_off",
            "pay_depends_on_work": True,
            "first_week_start": "2026-06-07",
            "weeks": [{"normal_working_days": 5, "days_without_work": 6}] * 4,
        },
        {
            "mode": "lay_off",
            "pay_depends_on_work": True,
            "first_week_start": "2026-06-07",
            "weeks": [{"normal_working_days": 5, "days_without_work": 3, "days_paid_in_full": 2, "days_paid_in_part": 2}] * 4,
        },
    ]
    for case in bad_py_layoff:
        with pytest.raises(ValueError):
            execute_tool(TOOL, case)
        _assert_cli_reject(lean_bin, "cap57-layoff", _layoff_args(case))

    # Whitespace-padded week cell values
    _assert_cli_reject(lean_bin, "cap57-layoff", ["true", "2026-06-07", " 5,5,0,0;5,5,0,0;5,5,0,0;5,5,0,0"])
    _assert_cli_reject(lean_bin, "cap57-layoff", ["true", "2026-06-07", "5,5,0,0;5,5,0,0;5,5,0,0;5,5,0, 0"])
