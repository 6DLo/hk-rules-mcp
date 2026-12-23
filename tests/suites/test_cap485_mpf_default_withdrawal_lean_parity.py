"""Python-vs-Lean 4.36.0 differential parity for Cap. 485 MPF Default & Withdrawal (#191)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.cap485_mpf_default_withdrawal import LEAN_THEOREMS, WITHDRAWAL_GROUNDS

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_mpf_default_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap485_mpf_default_withdrawal.json"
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


def _b(v: bool) -> str:
    return "true" if v else "false"


def _cli_args(args: dict[str, Any], hol_csv: str = HOLIDAY_CSV) -> list[str]:
    sw = args.get("severe_weather_days")
    sw_csv = ",".join(sw) if sw else "none"
    return [
        args["contribution_period_end_date"],
        _b(args.get("is_first_contribution", False)),
        args.get("employment_start_date") or "none",
        args.get("payment_date") or "none",
        sw_csv,
        str(args.get("arrears_cents", 0)),
        _b(args.get("deducted_employee_share", False)),
        _b(args.get("pay_record_issued_within_7_wd", True)),
        str(args.get("prior_pay_record_breaches", 0)),
        args.get("payment_notice_date") or "none",
        args.get("withdrawal_ground", "none"),
        str(args.get("member_age_years", 40)),
        _b(args.get("ceased_all_employment_declared", False)),
        _b(args.get("prior_permanent_departure_claimed", False)),
        _b(args.get("departure_statutory_declaration", False)),
        _b(args.get("non_hk_residency_proof", False)),
        _b(args.get("total_incapacity_medical_cert", False)),
        _b(args.get("terminal_illness_medical_cert", False)),
        str(args.get("terminal_illness_cert_age_months", 0)),
        str(args.get("account_balance_cents", 0)),
        str(args.get("other_schemes_balance_cents", 0)),
        str(args.get("months_since_last_contribution", 0)),
        _b(args.get("no_intent_to_work_declared", False)),
        _b(args.get("death_claim_by_personal_rep", False)),
        hol_csv or "none",
    ]


def _run_lean(binary: Path, args: dict[str, Any]) -> dict[str, Any]:
    proc = subprocess.run(
        [str(binary), "cap485-mpf-default", *_cli_args(args)],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 0, f"Lean CLI failed ({proc.returncode}): {proc.stdout} {proc.stderr}"
    return json.loads(proc.stdout)


def _assert_parity(py_res: dict[str, Any], lean_res: dict[str, Any], label: str) -> None:
    skip = set(PYTHON_ONLY_KEYS)
    if py_res.get("holiday_coverage_complete") is False:
        assert py_res["verification_tier"] == "tier1_official_vectors", label
        assert "stale_weight_warning" in py_res, label
        skip.add("verification_tier")
    else:
        assert py_res["verification_tier"] == "tier3_lean4_proved", label
    py_cmp = {k: v for k, v in py_res.items() if k not in skip}
    lean_cmp = {k: v for k, v in lean_res.items() if k not in skip}
    assert py_cmp == lean_cmp, f"Parity mismatch on {label}:\nPY:   {py_cmp}\nLEAN: {lean_cmp}"


def test_cap485_default_vector_lean_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        py_res = execute_tool(vec["tool"], vec["input"])
        lean_res = _run_lean(lean_bin, vec["input"])
        _assert_parity(py_res, lean_res, vec["id"])
        assert py_res["lean_theorems"] == list(LEAN_THEOREMS)


def test_cap485_default_randomized_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(485_191)
    for idx in range(40):
        year = rng.choice((2025, 2026, 2027))
        month = rng.randint(1, 12)
        day = 28 if month == 2 else 30
        is_first = rng.choice((False, True))
        payload: dict[str, Any] = {
            "contribution_period_end_date": f"{year:04d}-{month:02d}-{day:02d}",
            "is_first_contribution": is_first,
            "arrears_cents": rng.choice((0, 1, 50, 99, 100000, 4999999, 5000000, 12345678)),
            "deducted_employee_share": rng.choice((False, True)),
            "pay_record_issued_within_7_wd": rng.choice((False, True)),
            "prior_pay_record_breaches": rng.choice((0, 1, 2, 5)),
            "withdrawal_ground": rng.choice(WITHDRAWAL_GROUNDS),
            "member_age_years": rng.choice((25, 59, 60, 64, 65, 70)),
            "ceased_all_employment_declared": rng.choice((False, True)),
            "prior_permanent_departure_claimed": rng.choice((False, True)),
            "departure_statutory_declaration": rng.choice((False, True)),
            "non_hk_residency_proof": rng.choice((False, True)),
            "total_incapacity_medical_cert": rng.choice((False, True)),
            "terminal_illness_medical_cert": rng.choice((False, True)),
            "terminal_illness_cert_age_months": rng.choice((0, 12, 13)),
            "account_balance_cents": rng.choice((0, 400000, 500000, 500001)),
            "other_schemes_balance_cents": rng.choice((0, 1, 100)),
            "months_since_last_contribution": rng.choice((0, 11, 12, 24)),
            "no_intent_to_work_declared": rng.choice((False, True)),
            "death_claim_by_personal_rep": rng.choice((False, True)),
        }
        if is_first:
            payload["employment_start_date"] = f"{year:04d}-{rng.randint(1, 10):02d}-{rng.randint(1, 28):02d}"
        if rng.choice((False, True)):
            p_month = rng.randint(1, 12)
            p_day = rng.randint(1, 28)
            payload["payment_date"] = f"{year:04d}-{p_month:02d}-{p_day:02d}"
        if rng.choice((False, True)):
            payload["payment_notice_date"] = f"{year:04d}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
        py_res = execute_tool(TOOL, payload)
        lean_res = _run_lean(lean_bin, payload)
        _assert_parity(py_res, lean_res, f"rand_{idx}")
