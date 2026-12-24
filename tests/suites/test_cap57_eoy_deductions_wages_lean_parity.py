"""Python-vs-Lean 4.36.0 differential parity for all three modes of `hk_cap57_eoy_deductions_eval` (#289).

Compares the full evaluated receipt of `hk_cap57_eoy_deductions_eval` against the native Lean CLI
commands `hk-rules cap57-eoy`, `hk-rules cap57-deductions`, and `hk-rules cap57-late-wages`.
Only Python-layer metadata keys (`fact_provenance`, `holiday_coverage_years`,
`holiday_coverage_complete`, `stale_weight_warning`) are excluded; when holiday coverage steps
down a receipt to `tier1_official_vectors` in Python, that step-down is verified explicitly.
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
from hk_rules_mcp.rules.cap57_eoy_deductions_wages import (
    DEDUCTIONS_LEAN_THEOREMS,
    DISCRETION,
    EOY_LEAN_THEOREMS,
    LATE_WAGES_LEAN_THEOREMS,
    OTHER_HEADS,
    TERMINATIONS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap57_eoy_deductions_eval"
HOLIDAYS_PATH = REPO_ROOT / "facts" / "hk_public_holidays.json"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap57_eoy_deductions_wages.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
}

HOLIDAY_DATA = json.loads(HOLIDAYS_PATH.read_text(encoding="utf-8"))
PINNED_HOLIDAYS: list[str] = [h["date"] for h in HOLIDAY_DATA["holidays"]]
LUNAR_NEW_YEARS: dict[int, dt.date] = {
    int(h["date"][:4]): dt.date.fromisoformat(h["date"])
    for h in HOLIDAY_DATA["holidays"]
    if h["summary"].replace("\u2019", "'") == "Lunar New Year's Day"
}
HOLIDAYS_ARG = ",".join(PINNED_HOLIDAYS)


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
        return "none"
    if isinstance(val, bool):
        return "1" if val else "0"
    return str(val)


def _weather_arg(case: dict[str, Any]) -> str:
    if "severe_weather_dates" not in case:
        return "none"
    dates = case["severe_weather_dates"]
    return "empty" if not dates else ",".join(dates)


def _eoy_cli_args(case: dict[str, Any]) -> list[str]:
    if "lunar_year" in case:
        yr = case["lunar_year"]
        p_start = LUNAR_NEW_YEARS[yr].isoformat()
        p_end = (LUNAR_NEW_YEARS[yr + 1] - dt.timedelta(days=1)).isoformat()
    else:
        p_start = case["payment_period_start"]
        p_end = case["payment_period_end"]
    return [
        p_start,
        p_end,
        case["employment_start_date"],
        _opt(case.get("employment_end_date")),
        _opt(case.get("termination")),
        _opt(case.get("probation_end_date")),
        _opt(case["has_continuous_contract"]),
        _opt(case["annual_payment_agreed"]),
        case["discretion_term"],
        _opt(case.get("contract_date")),
        _opt(case.get("contract_amount_cents")),
        _opt(case.get("contract_pro_rata_cents")),
        _opt(case.get("full_month_wages_cents")),
        _opt(case.get("reference_wages_cents")),
        _opt(case.get("reference_period_start")),
        _opt(case.get("reference_period_end")),
        _opt(case.get("disregarded_days")),
        _opt(case.get("disregarded_wages_cents")),
        _opt(case.get("contract_due_date")),
        _opt(case.get("profits_ascertained_date")),
        _weather_arg(case),
        HOLIDAYS_ARG,
    ]


def _deductions_cli_args(case: dict[str, Any]) -> list[str]:
    raw_cases = case.get("damage_cases")
    if not raw_cases:
        cases_arg = "none"
    else:
        encoded = []
        for c in raw_cases:
            loss = c["loss_cents"]
            earlier = c.get("already_deducted_cents", 0)
            claim = "none" if "claimed_cents" not in c else str(c["claimed_cents"])
            encoded.append(f"{loss}:{earlier}:{claim}")
        cases_arg = ";".join(encoded)
    others = sum(case.get(k, 0) for k in OTHER_HEADS)
    return [
        str(case["wages_payable_cents"]),
        str(case.get("absence_cents", 0)),
        cases_arg,
        str(case.get("advance_recovery_cents", 0)),
        str(others),
        str(case.get("maintenance_order_cents", 0)),
        "1" if case.get("over_half_approved", False) else "0",
    ]


def _late_wages_cli_args(case: dict[str, Any]) -> list[str]:
    return [
        case["wages_basis"],
        case["due_date"],
        _opt(case.get("paid_date")),
        _opt(case.get("as_of_date")),
        _weather_arg(case),
        HOLIDAYS_ARG,
    ]


def _assert_parity(binary: Path, case: dict[str, Any]) -> dict[str, Any]:
    py_res = execute_tool(TOOL, case)
    mode = case["mode"]
    if mode == "end_of_year_payment":
        rc, lean_res = _run_lean(binary, "cap57-eoy", _eoy_cli_args(case))
    elif mode == "wage_deductions":
        rc, lean_res = _run_lean(binary, "cap57-deductions", _deductions_cli_args(case))
    else:
        rc, lean_res = _run_lean(binary, "cap57-late-wages", _late_wages_cli_args(case))
    assert rc == 0, (case, lean_res)

    py_core = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
    lean_core = dict(lean_res)

    # When holiday coverage is incomplete, Python steps tier3 -> tier1 and drops lean_theorems.
    if py_res.get("holiday_coverage_complete") is False:
        assert py_core["verification_tier"] == "tier1_official_vectors"
        assert "lean_theorems" not in py_core
        py_core.pop("verification_tier", None)
        lean_core.pop("verification_tier", None)
        lean_core.pop("lean_theorems", None)

    assert py_core == lean_core, f"Mismatch for {case!r}:\nPY  ={py_core}\nLEAN={lean_core}"
    return py_res


def test_cited_theorems_are_general_properties() -> None:
    for group in (EOY_LEAN_THEOREMS, DEDUCTIONS_LEAN_THEOREMS, LATE_WAGES_LEAN_THEOREMS):
        assert len(group) >= 6
        for fqname in group:
            assert LEAN_THEOREM_KINDS.get(fqname) == GENERAL_PROPERTY, fqname


def test_all_official_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 15
    for vec in vectors:
        _assert_parity(lean_bin, vec["input"])


def test_eoy_boundary_and_randomized_parity(lean_bin: Path) -> None:
    base = {
        "mode": "end_of_year_payment",
        "payment_period_start": "2026-01-01",
        "payment_period_end": "2026-12-31",
        "employment_start_date": "2026-03-01",
        "has_continuous_contract": True,
        "annual_payment_agreed": True,
        "discretion_term": "none",
        "full_month_wages_cents": 3_650_000,
    }
    cases: list[dict[str, Any]] = [
        # Whole period, contract amount, lunar year, coverage step-down
        {**base, "employment_start_date": "2020-01-01"},
        {**base, "employment_start_date": "2020-01-01", "contract_amount_cents": 5_000_000},
        {
            "mode": "end_of_year_payment",
            "lunar_year": 2026,
            "employment_start_date": "2026-02-17",
            "has_continuous_contract": True,
            "annual_payment_agreed": True,
            "discretion_term": "none",
            "full_month_wages_cents": 2_400_000,
        },
        # 3-month probation cliffs
        {**base, "employment_end_date": "2026-05-30", "termination": "employer"},
        {**base, "employment_end_date": "2026-05-31", "termination": "employer"},
        {**base, "employment_end_date": "2026-08-30", "termination": "employer", "probation_end_date": "2026-07-31"},
        {**base, "employment_end_date": "2026-08-31", "termination": "employer", "probation_end_date": "2026-07-31"},
        # Stricter-count month-end ambiguity + probation-before-period note
        {
            **base,
            "payment_period_start": "2025-07-01",
            "payment_period_end": "2026-06-30",
            "employment_start_date": "2025-11-30",
            "employment_end_date": "2026-02-27",
            "termination": "employer",
        },
        {
            **base,
            "employment_start_date": "2025-11-01",
            "probation_end_date": "2026-04-30",
            "employment_end_date": "2026-04-30",
            "termination": "employer",
        },
        # Discretion & 1997-06-27 cutoff
        {**base, "annual_payment_agreed": False},
        {**base, "has_continuous_contract": False},
        {**base, "discretion_term": "written", "contract_pro_rata_cents": 500},
        {**base, "discretion_term": "unclear"},
        {**base, "discretion_term": "unwritten", "employment_start_date": "1997-07-01", "contract_date": "1997-06-26"},
        {**base, "discretion_term": "unwritten", "employment_start_date": "1997-07-01", "contract_date": "1997-06-27"},
        # Contract whole amount present on part period (note path)
        {**base, "contract_amount_cents": 7_300_000},
        # Profits ascertained & severe_weather_dates=[] vs omitted vs populated
        {
            **base,
            "contract_pro_rata_cents": 123_456,
            "employment_end_date": "2026-09-30",
            "termination": "employer",
            "profits_ascertained_date": "2026-10-15",
            "severe_weather_dates": [],
        },
        {
            **base,
            "contract_due_date": "2026-04-03",
            "severe_weather_dates": ["2026-04-08"],
        },
        # Reference period with disregarded days/wages (Appendix 1 Example 4)
        {
            **base,
            "employment_start_date": "2020-01-01",
            "full_month_wages_cents": None,
            "reference_wages_cents": 60_000_000,
            "reference_period_start": "2025-12-01",
            "reference_period_end": "2026-11-30",
            "disregarded_days": 15,
            "disregarded_wages_cents": 150_000,
        },
        # 2007-07-13 cutoff (steps down for holiday coverage outside 2025-2027)
        {
            **base,
            "payment_period_start": "2006-07-01",
            "payment_period_end": "2007-06-30",
            "employment_start_date": "2006-01-01",
            "contract_due_date": "2007-07-13",
        },
    ]
    for case in cases:
        _assert_parity(lean_bin, {k: v for k, v in case.items() if v is not None})

    rng = random.Random(28901)
    for _ in range(100):
        begin = dt.date(2025, 1, 1) + dt.timedelta(days=rng.randrange(500))
        end = begin + dt.timedelta(days=rng.choice((353, 364, 365, 383)))
        hired = begin + dt.timedelta(days=rng.randint(-45, 300))
        if hired > end:
            continue
        left = hired + dt.timedelta(days=rng.randint(30, 300)) if rng.random() < 0.7 else None
        if left and left < begin:
            continue
        prob = hired + dt.timedelta(days=rng.randint(0, 150)) if rng.random() < 0.5 else None
        c: dict[str, Any] = {
            "mode": "end_of_year_payment",
            "payment_period_start": begin.isoformat(),
            "payment_period_end": end.isoformat(),
            "employment_start_date": hired.isoformat(),
            "has_continuous_contract": rng.random() > 0.1,
            "annual_payment_agreed": rng.random() > 0.1,
            "discretion_term": rng.choice(DISCRETION),
            "full_month_wages_cents": rng.randint(1, 10**8),
        }
        if left:
            c["employment_end_date"] = left.isoformat()
            c["termination"] = rng.choice(TERMINATIONS)
        if prob:
            c["probation_end_date"] = prob.isoformat()
        if rng.random() < 0.3:
            due_opt = end + dt.timedelta(days=rng.randint(-20, 45))
            if due_opt >= max(begin, hired):
                c["contract_due_date"] = due_opt.isoformat()
        if rng.random() < 0.3:
            c["severe_weather_dates"] = [] if rng.random() < 0.5 else [(end + dt.timedelta(days=7)).isoformat()]
        _assert_parity(lean_bin, c)


def test_deductions_boundary_and_randomized_parity(lean_bin: Path) -> None:
    base = {"mode": "wage_deductions", "wages_payable_cents": 2_000_000}
    cases: list[dict[str, Any]] = [
        base,
        {**base, "damage_cases": [{"loss_cents": 29_999}]},
        {**base, "damage_cases": [{"loss_cents": 30_000}]},
        {**base, "damage_cases": [{"loss_cents": 30_001}]},
        {**base, "damage_cases": [{"loss_cents": 500_000, "already_deducted_cents": 40_000}]},
        {
            **base,
            "damage_cases": [
                {"loss_cents": 90_000, "claimed_cents": 10_000},
                {"loss_cents": 90_000, "already_deducted_cents": 5_000, "claimed_cents": 50_000},
            ],
        },
        {**base, "advance_recovery_cents": 500_001, "over_half_approved": True, "loan_cents": 900_000},
        {**base, "absence_cents": 400_000, "loan_cents": 900_000},
        {**base, "absence_cents": 1_900_000, "advance_recovery_cents": 400_000},
        {**base, "loan_cents": 1_000_000, "maintenance_order_cents": 1_200_000},
        {**base, **{h: 100_000 for h in OTHER_HEADS}},
    ]
    for case in cases:
        _assert_parity(lean_bin, case)

    rng = random.Random(28902)
    for _ in range(100):
        wages = rng.randint(0, 5_000_000)
        absence = rng.randint(0, wages) if rng.random() < 0.5 else 0
        c: dict[str, Any] = {
            "mode": "wage_deductions",
            "wages_payable_cents": wages,
            "absence_cents": absence,
            "advance_recovery_cents": rng.randint(0, wages + 10_000),
            "maintenance_order_cents": rng.randint(0, wages + 10_000) if rng.random() < 0.6 else 0,
            "over_half_approved": rng.random() < 0.35,
        }
        for head in rng.sample(OTHER_HEADS, rng.randint(0, 3)):
            c[head] = rng.randint(0, wages // 2 + 50_000)
        n_cases = rng.randint(0, 5)
        if n_cases:
            c["damage_cases"] = []
            for _ in range(n_cases):
                item: dict[str, Any] = {"loss_cents": rng.randint(0, 100_000)}
                if rng.random() < 0.6:
                    item["already_deducted_cents"] = rng.randint(0, 50_000)
                if rng.random() < 0.6:
                    item["claimed_cents"] = rng.randint(0, 60_000)
                c["damage_cases"].append(item)
        _assert_parity(lean_bin, c)


def test_late_wages_boundary_and_randomized_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {"mode": "late_wages", "wages_basis": "wage_period_end", "due_date": "2026-01-31", "as_of_date": "2026-02-07"},
        {"mode": "late_wages", "wages_basis": "wage_period_end", "due_date": "2026-01-31", "as_of_date": "2026-02-08"},
        {"mode": "late_wages", "wages_basis": "wage_period_end", "due_date": "2026-12-31", "as_of_date": "2027-02-01"},
        {"mode": "late_wages", "wages_basis": "wage_period_end", "due_date": "2026-04-01", "paid_date": "2026-05-02"},
        {
            "mode": "late_wages",
            "wages_basis": "wage_period_end",
            "due_date": "2026-03-27",
            "as_of_date": "2026-04-20",
            "severe_weather_dates": ["2026-04-08", "2026-04-09"],
        },
        {
            "mode": "late_wages",
            "wages_basis": "contract_end",
            "due_date": "2026-03-27",
            "paid_date": "2026-04-08",
            "severe_weather_dates": [],
        },
        # 1997-06-27 cutoff (coverage incomplete outside 2025-2027)
        {"mode": "late_wages", "wages_basis": "contract_end", "due_date": "1997-06-27", "paid_date": "1997-07-05"},
        # 2027 -> 2028 boundary step-down
        {
            "mode": "late_wages",
            "wages_basis": "wage_period_end",
            "due_date": "2027-11-30",
            "as_of_date": "2027-12-20",
            "severe_weather_dates": ["2027-12-30", "2027-12-31"],
        },
    ]
    for case in cases:
        _assert_parity(lean_bin, case)

    rng = random.Random(28903)
    for _ in range(100):
        due = dt.date(2025, 1, 1) + dt.timedelta(days=rng.randrange(1000))
        test_day = due + dt.timedelta(days=rng.randint(0, 60))
        basis = rng.choice(("wage_period_end", "contract_end"))
        date_key = rng.choice(("paid_date", "as_of_date"))
        c: dict[str, Any] = {
            "mode": "late_wages",
            "wages_basis": basis,
            "due_date": due.isoformat(),
            date_key: test_day.isoformat(),
        }
        if rng.random() < 0.4:
            if rng.random() < 0.4:
                c["severe_weather_dates"] = []
            else:
                c["severe_weather_dates"] = [
                    (due + dt.timedelta(days=rng.randint(6, 35))).isoformat() for _ in range(rng.randint(1, 3))
                ]
        _assert_parity(lean_bin, c)


def _assert_both_reject(binary: Path, case: dict[str, Any], command: str, args: list[str]) -> None:
    with pytest.raises(ValueError):
        execute_tool(TOOL, case)
    rc, lean_res = _run_lean(binary, command, args)
    assert rc != 0 and lean_res.get("ok") is False, (case, rc, lean_res)


def test_invalid_cli_input_parity(lean_bin: Path) -> None:
    eoy_base: dict[str, Any] = {
        "mode": "end_of_year_payment",
        "payment_period_start": "2026-01-01",
        "payment_period_end": "2026-12-31",
        "employment_start_date": "2020-01-01",
        "has_continuous_contract": True,
        "annual_payment_agreed": True,
        "discretion_term": "none",
        "full_month_wages_cents": 2_000_000,
    }
    late_base: dict[str, Any] = {
        "mode": "late_wages",
        "wages_basis": "wage_period_end",
        "due_date": "2026-01-31",
        "as_of_date": "2026-02-28",
    }
    ded_base: dict[str, Any] = {
        "mode": "wage_deductions",
        "wages_payable_cents": 1_000_000,
    }
    too_many_weather = ["2026-01-01"] * 65

    # Boundary: 64 severe weather dates still accepted on both sides.
    _assert_parity(lean_bin, {**late_base, "severe_weather_dates": ["2026-01-01"] * 64})

    # contract_amount_cents = 0 and contract_pro_rata_cents = 0
    zero_amt = {**eoy_base, "contract_amount_cents": 0}
    _assert_both_reject(lean_bin, zero_amt, "cap57-eoy", _eoy_cli_args(zero_amt))

    zero_part = {**eoy_base, "employment_start_date": "2026-03-01", "contract_pro_rata_cents": 0}
    _assert_both_reject(lean_bin, zero_part, "cap57-eoy", _eoy_cli_args(zero_part))

    # > 64 severe_weather_dates on both EOY and late wages
    eoy_weather = {**eoy_base, "severe_weather_dates": too_many_weather}
    _assert_both_reject(lean_bin, eoy_weather, "cap57-eoy", _eoy_cli_args(eoy_weather))

    late_weather = {**late_base, "severe_weather_dates": too_many_weather}
    _assert_both_reject(lean_bin, late_weather, "cap57-late-wages", _late_wages_cli_args(late_weather))

    # absence_cents > wages_payable_cents
    bad_abs = {**ded_base, "absence_cents": 1_000_001}
    _assert_both_reject(lean_bin, bad_abs, "cap57-deductions", _deductions_cli_args(bad_abs))

    # due < 1997-06-27 (late wages) and due < 2007-07-13 (EOY)
    old_late = {**late_base, "due_date": "1997-06-26", "as_of_date": "1997-07-01"}
    _assert_both_reject(lean_bin, old_late, "cap57-late-wages", _late_wages_cli_args(old_late))

    old_eoy = {
        **eoy_base,
        "payment_period_start": "2006-07-01",
        "payment_period_end": "2007-06-30",
        "employment_start_date": "2006-01-01",
        "contract_due_date": "2007-07-12",
    }
    _assert_both_reject(lean_bin, old_eoy, "cap57-eoy", _eoy_cli_args(old_eoy))

    # Both paid_date and as_of_date supplied
    both_dates = {**late_base, "paid_date": "2026-02-05"}
    _assert_both_reject(lean_bin, both_dates, "cap57-late-wages", _late_wages_cli_args(both_dates))

    # Negative and non-integer args
    neg_ded = {**ded_base, "wages_payable_cents": -1}
    _assert_both_reject(lean_bin, neg_ded, "cap57-deductions", _deductions_cli_args(neg_ded))

    str_ded = {**ded_base, "wages_payable_cents": "abc"}
    _assert_both_reject(lean_bin, str_ded, "cap57-deductions", _deductions_cli_args(str_ded))

    neg_eoy = {**eoy_base, "full_month_wages_cents": -5}
    _assert_both_reject(lean_bin, neg_eoy, "cap57-eoy", _eoy_cli_args(neg_eoy))

    str_eoy = {**eoy_base, "contract_amount_cents": "12.5"}
    _assert_both_reject(lean_bin, str_eoy, "cap57-eoy", _eoy_cli_args(str_eoy))

