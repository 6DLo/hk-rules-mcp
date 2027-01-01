"""Python-vs-Lean 4.36.0 differential parity for Cap. 615 Part 5A (TCSP) & Part 5C (DPMS) (#419)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap615_tcsp_dpms_licensing_gates import (
    MAX_AMOUNT_CENTS,
    MAX_DAYS,
    MAX_MONTHS,
    REGIMES,
    REGISTRATION_STATUSES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap615_tcsp_dpms_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        binary = Path(override)
    else:
        base = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        binary = base if base.is_file() else base.with_suffix(".exe")
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap615-tcsp-dpms", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    return [
        args["assessment_date"],
        args["regime"],
        args["registration_status"],
        args["payment_channel"],
        str(args["transaction_amount_cents"]),
        _b(args["existing_dealer_pre_commencement"]),
        _b(args.get("applied_during_transitional_pending", False)),
        str(args["licence_duration_months"]),
        _b(args["renewal_application_lodged"]),
        str(args["renewal_days_before_expiry"]),
        _b(args["change_occurred"]),
        args.get("change_date", "none"),
        args.get("notification_date", "none"),
        _b(args["disciplinary_breach"]),
        str(args["remedial_non_compliance_days"]),
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def test_cap615_tcsp_dpms_vectors_parity(lean_bin: Path) -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap615_tcsp_dpms_licensing_gates.json").read_text(encoding="utf-8")
    )
    cases = [v["input"] for v in vec_doc["vectors"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap615_tcsp_dpms_boundary_and_fuzz_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {
            "assessment_date": "1900-01-01",
            "regime": "tcsp",
            "registration_status": "none",
            "payment_channel": "not_applicable",
            "transaction_amount_cents": 0,
            "existing_dealer_pre_commencement": False,
            "licence_duration_months": 0,
            "renewal_application_lodged": False,
            "renewal_days_before_expiry": 0,
            "change_occurred": False,
            "disciplinary_breach": False,
            "remedial_non_compliance_days": 0,
        },
        {
            "assessment_date": "2100-12-31",
            "regime": "dpms",
            "registration_status": "dpms_cat_b",
            "payment_channel": "cash",
            "transaction_amount_cents": MAX_AMOUNT_CENTS,
            "existing_dealer_pre_commencement": True,
            "licence_duration_months": MAX_MONTHS,
            "renewal_application_lodged": True,
            "renewal_days_before_expiry": MAX_DAYS,
            "change_occurred": True,
            "change_date": "2024-01-31",
            "notification_date": "2024-02-29",
            "disciplinary_breach": True,
            "remedial_non_compliance_days": MAX_DAYS,
        },
        {
            "assessment_date": "2023-12-31",
            "regime": "dpms",
            "registration_status": "dpms_deemed_transitional",
            "payment_channel": "cash",
            "transaction_amount_cents": 12_000_000,
            "existing_dealer_pre_commencement": True,
            "licence_duration_months": 36,
            "renewal_application_lodged": False,
            "renewal_days_before_expiry": 0,
            "change_occurred": True,
            "change_date": "2023-11-30",
            "notification_date": "2023-12-31",
            "disciplinary_breach": False,
            "remedial_non_compliance_days": 0,
        },
    ]
    rng = random.Random(615419)
    sample_dates = [
        "2018-02-28",
        "2018-03-01",
        "2018-06-28",
        "2018-06-29",
        "2023-03-31",
        "2023-04-01",
        "2023-12-31",
        "2024-01-01",
        "2025-07-15",
    ]
    change_pairs = (
        ("2018-01-31", "2018-02-28"),
        ("2023-02-28", "2023-03-31"),
        ("2023-11-30", "2023-12-29"),
        ("2023-11-30", "2023-12-30"),
        ("2024-01-31", "2024-02-29"),
        ("2024-01-31", "2024-03-01"),
        ("2025-01-31", "2025-02-28"),
        ("2025-01-31", "2025-03-01"),
        ("2025-06-01", "2025-06-30"),
        ("2025-06-01", "2025-07-01"),
        ("2025-06-15", "2025-07-14"),
        ("2025-06-15", "2025-07-15"),
    )
    for _ in range(40):
        regime = rng.choice(REGIMES)
        payment = "not_applicable" if regime == "tcsp" else rng.choice(("cash", "non_cash"))
        assessment_date = rng.choice(sample_dates)
        pre_existing = rng.choice((True, False))
        applied_pending = rng.choice((True, False)) if pre_existing else False
        chg = rng.choice((True, False))
        disc = rng.choice((True, False))
        valid_pairs = [(cd, nd) for (cd, nd) in change_pairs if nd <= assessment_date]
        if chg and not valid_pairs:
            chg = False
        case: dict[str, Any] = {
            "assessment_date": assessment_date,
            "regime": regime,
            "registration_status": rng.choice(REGISTRATION_STATUSES),
            "payment_channel": payment,
            "transaction_amount_cents": rng.choice((0, 11_999_999, 12_000_000, 12_000_001, 50_000_000)),
            "existing_dealer_pre_commencement": pre_existing,
            "applied_during_transitional_pending": applied_pending,
            "licence_duration_months": rng.choice((0, 12, 36, 37, 60)),
            "renewal_application_lodged": rng.choice((True, False)),
            "renewal_days_before_expiry": rng.choice((0, 59, 60, 61, 180)),
            "change_occurred": chg,
            "disciplinary_breach": disc,
            "remedial_non_compliance_days": rng.choice((0, 1, 10, 30)) if disc else 0,
        }
        if chg:
            cd, nd = rng.choice(valid_pairs)
            case["change_date"] = cd
            case["notification_date"] = nd
        cases.append(case)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap615_tcsp_dpms_cli_strict_rejection(lean_bin: Path) -> None:
    base = [
        "2024-06-15",
        "dpms",
        "dpms_cat_b",
        "cash",
        "12000000",
        "false",
        "false",
        "36",
        "true",
        "60",
        "false",
        "none",
        "none",
        "false",
        "0",
    ]
    # Leading zero rejection
    bad_lz = list(base)
    bad_lz[4] = "012000000"
    code, body = _run_lean(lean_bin, bad_lz)
    assert code == 1 and body["ok"] is False and "Leading zeros" in body["error"]

    # Double zero rejection
    bad_zz = list(base)
    bad_zz[7] = "00"
    code, body = _run_lean(lean_bin, bad_zz)
    assert code == 1 and body["ok"] is False and "Leading zeros" in body["error"]

    # Leading whitespace on ISO date
    bad_ws = list(base)
    bad_ws[0] = " 2024-06-15"
    code, body = _run_lean(lean_bin, bad_ws)
    assert code == 1 and body["ok"] is False

    # Reverse change chronology
    bad_chron = list(base)
    bad_chron[10] = "true"
    bad_chron[11] = "2024-06-10"
    bad_chron[12] = "2024-06-09"
    code, body = _run_lean(lean_bin, bad_chron)
    assert code == 1 and body["ok"] is False

    # change_date after assessment_date
    bad_chg_future = list(base)
    bad_chg_future[10] = "true"
    bad_chg_future[11] = "2024-06-16"
    bad_chg_future[12] = "2024-06-16"
    code, body = _run_lean(lean_bin, bad_chg_future)
    assert code == 1 and body["ok"] is False and "change_date cannot be after assessment_date" in body["error"]

    # notification_date after assessment_date
    bad_notif_future = list(base)
    bad_notif_future[10] = "true"
    bad_notif_future[11] = "2024-06-15"
    bad_notif_future[12] = "2024-06-16"
    code, body = _run_lean(lean_bin, bad_notif_future)
    assert code == 1 and body["ok"] is False and "notification_date cannot be after assessment_date" in body["error"]
