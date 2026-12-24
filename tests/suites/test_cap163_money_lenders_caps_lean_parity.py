"""Python-vs-Lean 4.36.0 differential parity for Cap. 163 Money Lenders (`hk_money_lenders_eval`, #174)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap163_money_lenders_caps import LEAN_THEOREMS

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_money_lenders_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap163_money_lenders_caps.json"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}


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


def _run_lean(binary: Path, case: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    complete = bool(case.get("interval_complete_period", True))
    periods = str(case.get("interval_periods", 1)) if complete else "-"
    days = "-" if complete else str(case["interval_days"])
    income = str(case["borrower_monthly_income_cents"]) if "borrower_monthly_income_cents" in case else "-"
    args = [
        case["agreement_date"],
        str(case["amount_borrowed_cents"]),
        str(case["amount_deducted_cents"]),
        str(case["instalment_amount_cents"]),
        str(case["instalment_count"]),
        case.get("instalment_unit", "month"),
        _b(complete),
        periods,
        days,
        _b(case.get("is_authorized_institution_or_exempt", False)),
        _b(case.get("memorandum_signed_within_7_days", True)),
        _b(case.get("has_compound_interest", False)),
        _b(case.get("prohibits_instalments", False)),
        _b(case.get("default_rate_exceeds_simple_contract_rate", False)),
        str(case.get("separate_arrangement_fee_cents", 0)),
        _b(case.get("is_unsecured_personal_loan", True)),
        income,
        str(case.get("existing_monthly_unsecured_repayment_cents", 0)),
    ]
    proc = subprocess.run([str(binary), "cap163-money-lenders", *args], capture_output=True, text=True, check=False)
    return proc.returncode, json.loads(proc.stdout)


def _strip(receipt: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in receipt.items() if k not in PYTHON_ONLY_KEYS}


def test_lean_theorem_kinds_classified() -> None:
    general = [t for t in LEAN_THEOREMS if LEAN_THEOREM_KINDS[t] == GENERAL_PROPERTY]
    assert len(general) == len(LEAN_THEOREMS) - 1
    assert LEAN_THEOREM_KINDS["HKRules.Rules.Cap163.MoneyLendersCaps.mr_a_cr_example_729_bps"] == "kernel_checked_example"


def test_vectors_full_receipt_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        py_res = execute_tool(TOOL, vec["input"])
        rc, lean_res = _run_lean(lean_bin, vec["input"])
        assert rc == 0, f"{vec['id']}: {lean_res}"
        assert _strip(py_res) == lean_res, f"{vec['id']} mismatch"


def test_boundary_cliffs_parity(lean_bin: Path) -> None:
    cases = [
        # Rate cap cutoffs
        {"agreement_date": "2022-12-29", "amount_borrowed_cents": 1_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 1_480_001, "instalment_count": 1, "interval_periods": 12},
        {"agreement_date": "2022-12-29", "amount_borrowed_cents": 1_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 1_600_001, "instalment_count": 1, "interval_periods": 12},
        {"agreement_date": "2022-12-30", "amount_borrowed_cents": 1_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 1_360_001, "instalment_count": 1, "interval_periods": 12},
        {"agreement_date": "2022-12-30", "amount_borrowed_cents": 1_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 1_480_001, "instalment_count": 1, "interval_periods": 12},
        # Weekly & incomplete day intervals
        {"agreement_date": "2025-06-01", "amount_borrowed_cents": 500_000, "amount_deducted_cents": 20_000, "instalment_amount_cents": 50_000, "instalment_count": 12, "instalment_unit": "week", "interval_complete_period": True, "interval_periods": 1},
        {"agreement_date": "2025-06-01", "amount_borrowed_cents": 500_000, "amount_deducted_cents": 10_000, "instalment_amount_cents": 50_000, "instalment_count": 12, "instalment_unit": "month", "interval_complete_period": False, "interval_days": 45},
        {"agreement_date": "2025-06-01", "amount_borrowed_cents": 500_000, "amount_deducted_cents": 10_000, "instalment_amount_cents": 50_000, "instalment_count": 12, "instalment_unit": "week", "interval_complete_period": False, "interval_days": 10},
        # DSR income & date cliffs
        {"agreement_date": "2026-07-31", "amount_borrowed_cents": 2_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 250_000, "instalment_count": 12, "borrower_monthly_income_cents": 600_000},
        {"agreement_date": "2026-08-01", "amount_borrowed_cents": 2_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 210_000, "instalment_count": 12, "borrower_monthly_income_cents": 600_000},
        {"agreement_date": "2026-08-01", "amount_borrowed_cents": 2_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 210_001, "instalment_count": 12, "borrower_monthly_income_cents": 600_000},
        {"agreement_date": "2026-08-01", "amount_borrowed_cents": 2_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 210_001, "instalment_count": 12, "borrower_monthly_income_cents": 600_001},
        {"agreement_date": "2026-08-01", "amount_borrowed_cents": 4_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 480_001, "instalment_count": 12, "borrower_monthly_income_cents": 1_200_000},
        {"agreement_date": "2026-08-01", "amount_borrowed_cents": 4_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 480_001, "instalment_count": 12, "borrower_monthly_income_cents": 1_200_001},
        {"agreement_date": "2026-08-01", "amount_borrowed_cents": 4_000_000, "amount_deducted_cents": 0, "instalment_amount_cents": 480_001, "instalment_count": 12},
        {"agreement_date": "2026-08-01", "amount_borrowed_cents": 100_000, "amount_deducted_cents": 0, "instalment_amount_cents": 10_000, "instalment_count": 12, "borrower_monthly_income_cents": 0},
    ]
    for case in cases:
        py_res = execute_tool(TOOL, case)
        rc, lean_res = _run_lean(lean_bin, case)
        assert rc == 0, f"{case}: {lean_res}"
        assert _strip(py_res) == lean_res, f"{case} mismatch"


def test_randomized_differential_parity(lean_bin: Path) -> None:
    rng = random.Random(163_2026)
    dates = ["1980-12-12", "2022-12-29", "2022-12-30", "2026-07-31", "2026-08-01", "2027-01-15"]
    for _ in range(120):
        borrowed = rng.randint(50_000, 10_000_000)
        deducted = rng.randint(0, borrowed // 2)
        net = borrowed - deducted
        count = rng.randint(1, 60)
        min_inst = (net + count - 1) // count
        inst = rng.randint(min_inst, min_inst * 2 + 1000)
        complete = rng.choice([True, False])
        case: dict[str, Any] = {
            "agreement_date": rng.choice(dates),
            "amount_borrowed_cents": borrowed,
            "amount_deducted_cents": deducted,
            "instalment_amount_cents": inst,
            "instalment_count": count,
            "instalment_unit": rng.choice(["month", "week"]),
            "interval_complete_period": complete,
            "is_authorized_institution_or_exempt": rng.random() < 0.15,
            "memorandum_signed_within_7_days": rng.random() > 0.15,
            "has_compound_interest": rng.random() < 0.1,
            "prohibits_instalments": rng.random() < 0.1,
            "default_rate_exceeds_simple_contract_rate": rng.random() < 0.1,
            "separate_arrangement_fee_cents": rng.choice([0, 0, 0, 5000, 25000]),
            "is_unsecured_personal_loan": rng.random() > 0.2,
            "existing_monthly_unsecured_repayment_cents": rng.choice([0, 50_000, 150_000]),
        }
        if complete:
            case["interval_periods"] = rng.randint(1, 12)
        else:
            case["interval_days"] = rng.randint(1, 90)
        if rng.random() > 0.2:
            case["borrower_monthly_income_cents"] = rng.choice([0, 400_000, 600_000, 600_001, 900_000, 1_200_000, 1_200_001, 2_500_000])
        py_res = execute_tool(TOOL, case)
        rc, lean_res = _run_lean(lean_bin, case)
        assert rc == 0, f"{case}: {lean_res}"
        assert _strip(py_res) == lean_res, f"{case} mismatch"


def test_invalid_cli_input_refusal_parity(lean_bin: Path) -> None:
    invalid_cases: list[tuple[list[str], dict[str, Any] | None]] = [
        # Pre-commencement date
        (
            ["1980-12-11", "100000", "0", "120000", "1", "month", "1", "12", "-", "0", "1", "0", "0", "0", "0", "1", "-", "0"],
            {"agreement_date": "1980-12-11", "amount_borrowed_cents": 100_000, "amount_deducted_cents": 0, "instalment_amount_cents": 120_000, "instalment_count": 1, "interval_periods": 12},
        ),
        # Deducted >= borrowed
        (
            ["2025-01-01", "100000", "100000", "120000", "1", "month", "1", "12", "-", "0", "1", "0", "0", "0", "0", "1", "-", "0"],
            {"agreement_date": "2025-01-01", "amount_borrowed_cents": 100_000, "amount_deducted_cents": 100_000, "instalment_amount_cents": 120_000, "instalment_count": 1, "interval_periods": 12},
        ),
        # Total payable < net principal
        (
            ["2025-01-01", "100000", "0", "50000", "1", "month", "1", "12", "-", "0", "1", "0", "0", "0", "0", "1", "-", "0"],
            {"agreement_date": "2025-01-01", "amount_borrowed_cents": 100_000, "amount_deducted_cents": 0, "instalment_amount_cents": 50_000, "instalment_count": 1, "interval_periods": 12},
        ),
        # Complete period with interval_days supplied
        (
            ["2025-01-01", "100000", "0", "120000", "1", "month", "1", "12", "30", "0", "1", "0", "0", "0", "0", "1", "-", "0"],
            {"agreement_date": "2025-01-01", "amount_borrowed_cents": 100_000, "amount_deducted_cents": 0, "instalment_amount_cents": 120_000, "instalment_count": 1, "interval_complete_period": True, "interval_periods": 12, "interval_days": 30},
        ),
        # Incomplete period with interval_periods supplied
        (
            ["2025-01-01", "100000", "0", "120000", "1", "month", "0", "1", "30", "0", "1", "0", "0", "0", "0", "1", "-", "0"],
            {"agreement_date": "2025-01-01", "amount_borrowed_cents": 100_000, "amount_deducted_cents": 0, "instalment_amount_cents": 120_000, "instalment_count": 1, "interval_complete_period": False, "interval_periods": 1, "interval_days": 30},
        ),
        # Out-of-range instalment_count
        (
            ["2025-01-01", "100000", "0", "120000", "601", "month", "1", "1", "-", "0", "1", "0", "0", "0", "0", "1", "-", "0"],
            {"agreement_date": "2025-01-01", "amount_borrowed_cents": 100_000, "amount_deducted_cents": 0, "instalment_amount_cents": 120_000, "instalment_count": 601, "interval_periods": 1},
        ),
        # Invalid unit
        (
            ["2025-01-01", "100000", "0", "120000", "1", "quarter", "1", "1", "-", "0", "1", "0", "0", "0", "0", "1", "-", "0"],
            {"agreement_date": "2025-01-01", "amount_borrowed_cents": 100_000, "amount_deducted_cents": 0, "instalment_amount_cents": 120_000, "instalment_count": 1, "instalment_unit": "quarter", "interval_periods": 1},
        ),
        # Wrong arity (CLI-only)
        (["2025-01-01", "100000"], None),
    ]
    for args, py_case in invalid_cases:
        proc = subprocess.run([str(lean_bin), "cap163-money-lenders", *args], capture_output=True, text=True, check=False)
        assert proc.returncode == 1, f"Expected exit 1 for {args}, got {proc.returncode}: {proc.stdout}"
        payload = json.loads(proc.stdout)
        assert payload["ok"] is False
        if py_case is not None:
            with pytest.raises(ValueError):
                execute_tool(TOOL, py_case)
