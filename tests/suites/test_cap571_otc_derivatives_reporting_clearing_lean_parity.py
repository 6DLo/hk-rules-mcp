"""Differential parity tests between Python hk_cap571_otc_derivatives_eval and Lean CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterator

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap571_otc_derivatives_reporting_clearing.json"
TOOL_NAME = "hk_cap571_otc_derivatives_eval"

PARITY_FIELDS: tuple[str, ...] = (
    "ok",
    "rule_id",
    "verification_tier",
    "regime_applied",
    "mode",
    "governing_date",
    "product_class",
    "event_type",
    "reporting_rewrite_regime",
    "reporting_threshold_scope",
    "reporting_threshold_usd_cents",
    "reporting_threshold_exceeded",
    "exempt_person_eligible",
    "exemption_permanently_lost",
    "grace_period_months",
    "grace_period_deadline",
    "reporting_deadline_business_days",
    "reporting_deadline_ok",
    "reporting_business_days_overdue",
    "rewrite_fields_required",
    "rewrite_fields_ok",
    "clearing_threshold_usd_cents",
    "clearing_exit_threshold_usd_cents",
    "calc_period_start_date",
    "calc_period_end_date",
    "prescribed_day",
    "clearing_threshold_reached",
    "exit_eligible",
    "exited_clearing",
    "prescribed_person_subject_to_clearing",
    "exemption_applied",
    "clearing_required",
    "clearing_deadline_business_days",
    "clearing_deadline_ok",
    "clearing_business_days_overdue",
    "record_retention_years",
    "record_retention_earliest_destruction_date",
    "tr_fee_regime_active",
    "fee_per_txn_month_hk_cents",
    "pre_commencement_months",
    "capped_months",
    "uncapped_months",
    "gross_fee_hk_cents",
    "annual_cap_applies",
    "annual_cap_hk_cents",
    "payable_fee_hk_cents",
    "all_gates_passed",
    "lean_theorems",
)


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    cand_name = "hk-rules.exe" if sys.platform == "win32" else "hk-rules"
    cand = REPO_ROOT / ".lake" / "build" / "bin" / cand_name
    if cand.is_file():
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {cand}")
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Iterator[Path]:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        yield binary
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def _opt_str(inp: dict[str, Any], key: str) -> str:
    return str(inp[key]) if key in inp and inp[key] is not None else "-"


def _bool_str(inp: dict[str, Any], key: str, default: bool = False) -> str:
    return "true" if inp.get(key, default) else "false"


def _to_cli_args(inp: dict[str, Any]) -> list[str]:
    return [
        "cap571-otc-derivatives",
        str(inp["mode"]),
        str(inp["governing_date"]),
        _opt_str(inp, "product_class"),
        str(inp.get("aggregate_outstanding_notional_usd_cents", 0)),
        _bool_str(inp, "ever_exceeded_threshold"),
        _bool_str(inp, "ever_previously_reported"),
        _bool_str(inp, "conducted_in_hk_non_exempt"),
        _opt_str(inp, "starting_date"),
        _opt_str(inp, "event_type"),
        _opt_str(inp, "event_date"),
        _opt_str(inp, "report_date"),
        str(inp.get("business_days_elapsed", 0)),
        _bool_str(inp, "has_uti"),
        _bool_str(inp, "has_upi"),
        _bool_str(inp, "has_cde"),
        _bool_str(inp, "is_iso20022_xml"),
        _opt_str(inp, "maturity_or_termination_date"),
        str(inp.get("calc_period_window", "sep_nov")),
        str(inp.get("calc_period_year", 2026)),
        str(inp.get("calc_period_avg_position_usd_cents", 0)),
        _bool_str(inp, "clearing_already_triggered"),
        str(inp.get("consecutive_months_below_exit_threshold", 0)),
        _bool_str(inp, "position_stayed_below_exit_since_period"),
        _bool_str(inp, "exit_notice_submitted"),
        str(inp.get("clearing_exemption", "none")),
        _bool_str(inp, "exemption_notice_filed"),
        str(inp.get("clearing_business_days_elapsed", 0)),
        str(inp.get("month_end_outstanding_transactions", 0)),
        str(inp.get("months_billed", 1)),
        _opt_str(inp, "exit_check_max_position_usd_cents"),
        str(inp.get("prior_ytd_fee_paid_hk_cents", 0)),
        _opt_str(inp, "r9_max_single_jurisdiction_share_bps"),
        _opt_str(inp, "r9_aggregate_jurisdictions_share_bps"),
        _opt_str(inp, "r10_compression_participants"),
        (
            ("true" if inp["r10_independent_operator"] else "false")
            if ("r10_independent_operator" in inp and inp["r10_independent_operator"] is not None)
            else "-"
        ),
    ]


def test_python_lean_vector_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        py_res = execute_tool(TOOL_NAME, vec["input"])
        proc = subprocess.run(
            [str(lean_bin), *_to_cli_args(vec["input"])],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        lean_res = json.loads(proc.stdout)
        for field in PARITY_FIELDS:
            assert py_res[field] == lean_res[field], (
                f"{vec['id']} parity mismatch on {field}: py={py_res[field]!r}, lean={lean_res[field]!r}"
            )


@pytest.mark.parametrize(
    ("inp", "label"),
    [
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": " 2026-01-01",
                "month_end_outstanding_transactions": 100,
                "months_billed": 1,
            },
            "leading-space ISO date",
        ),
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2026-01-01 ",
                "month_end_outstanding_transactions": 100,
                "months_billed": 1,
            },
            "trailing-space ISO date",
        ),
        (
            {
                "mode": "reporting_deadline",
                "governing_date": "2025-09-28",
                "event_type": "new_transaction",
                "event_date": "2025-09-26",
                "report_date": "2025-09-30",
                "business_days_elapsed": 2,
                "has_uti": False,
                "has_upi": False,
                "has_cde": False,
                "is_iso20022_xml": False,
            },
            "governing_date < report_date rewrite bypass",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-02-28",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            "governing_date < calc_period_start_date",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "designated_jurisdiction_r9",
                "exemption_notice_filed": True,
                "clearing_business_days_elapsed": 0,
            },
            "designated_jurisdiction_r9 with notice missing caps",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "designated_jurisdiction_r9",
                "exemption_notice_filed": True,
                "r9_max_single_jurisdiction_share_bps": 600,
                "r9_aggregate_jurisdictions_share_bps": 500,
                "clearing_business_days_elapsed": 0,
            },
            "designated_jurisdiction_r9 aggregate < single",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "portfolio_compression_r10",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            "portfolio_compression_r10 missing r10 fields",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "portfolio_compression_r10",
                "exemption_notice_filed": True,
                "r10_compression_participants": 3,
                "r10_independent_operator": True,
                "clearing_business_days_elapsed": 0,
            },
            "exemption_notice_filed with portfolio_compression_r10",
        ),
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2026-01-01",
                "month_end_outstanding_transactions": 10_000,
                "months_billed": 1,
                "prior_ytd_fee_paid_hk_cents": 150_000_000,
            },
            "prior_ytd_fee_paid_hk_cents > 0 on uncapped window",
        ),
        (
            {
                "mode": "reporting_deadline",
                "governing_date": "2025-09-28",
                "event_type": "new_transaction",
                "event_date": "2025-10-01",
                "report_date": "2025-10-02",
                "business_days_elapsed": 1,
                "has_uti": False,
                "has_upi": False,
                "has_cde": False,
                "is_iso20022_xml": False,
            },
            "governing_date < event_date rewrite bypass",
        ),
        (
            {
                "mode": "reporting_exemption",
                "governing_date": "2026-01-01",
                "product_class": "fx",
                "aggregate_outstanding_notional_usd_cents": 3_000_000_001,
                "ever_exceeded_threshold": False,
                "ever_previously_reported": False,
                "conducted_in_hk_non_exempt": False,
                "starting_date": "2030-01-01",
            },
            "starting_date > governing_date",
        ),
        (
            {
                "mode": "reporting_deadline",
                "governing_date": "2026-01-12",
                "event_type": "new_transaction",
                "event_date": "2026-01-10",
                "report_date": "2026-01-12",
                "business_days_elapsed": 2,
                "has_uti": True,
                "has_upi": True,
                "has_cde": True,
                "is_iso20022_xml": True,
            },
            "weekend span Sat-Mon bd_elapsed=2",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
                "maturity_or_termination_date": "2020-01-01",
            },
            "maturity < calc_period_start_date",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 12,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            "exit fields without clearing_already_triggered",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": True,
                "clearing_business_days_elapsed": 0,
            },
            "exemption_notice_filed with none",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2100-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2100,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            "calc_period_year=2100",
        ),
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "exit_check_max_position_usd_cents": 1_000_000,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            "exit_check_max_position_usd_cents without clearing_already_triggered",
        ),
    ],
)
def test_lean_cli_strict_input_rejection(lean_bin: Path, inp: dict[str, Any], label: str) -> None:
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(inp)],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert proc.returncode == 1, f"Expected exit 1 for {label}, got {proc.returncode}: {proc.stdout}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False


def test_lean_cli_rejects_leading_zeros_and_bad_mode(lean_bin: Path) -> None:
    base = _to_cli_args(
        {
            "mode": "hktr_reporting_fee",
            "governing_date": "2026-01-01",
            "month_end_outstanding_transactions": 100,
            "months_billed": 1,
        }
    )
    for idx, val, label in (
        (28, "0100", "leading zero txns"),
        (29, "01", "leading zero months"),
        (30, "0100", "leading zero exit_check_max_position_usd_cents"),
        (31, "0100", "leading zero prior_ytd_fee_paid_hk_cents"),
        (32, "0100", "leading zero r9_max_single_jurisdiction_share_bps"),
        (33, "0100", "leading zero r9_aggregate_jurisdictions_share_bps"),
        (34, "03", "leading zero r10_compression_participants"),
        (1, "bad_mode", "invalid mode"),
    ):
        args = list(base)
        args[idx] = val
        proc = subprocess.run(
            [str(lean_bin), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        assert proc.returncode == 1, f"Expected exit 1 for {label}, got {proc.returncode}: {proc.stdout}"
        assert json.loads(proc.stdout)["ok"] is False


def test_python_lean_leap_century_and_fee_sweep_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        # Leap & century date retention/weekday checks
        {
            "mode": "reporting_deadline",
            "governing_date": "1900-03-02",
            "event_type": "new_transaction",
            "event_date": "1900-02-28",
            "report_date": "1900-03-02",
            "business_days_elapsed": 2,
            "has_uti": False,
            "has_upi": False,
            "has_cde": False,
            "is_iso20022_xml": False,
            "maturity_or_termination_date": "1900-02-28",
        },
        {
            "mode": "reporting_deadline",
            "governing_date": "2000-03-01",
            "event_type": "new_transaction",
            "event_date": "2000-02-28",
            "report_date": "2000-03-01",
            "business_days_elapsed": 2,
            "has_uti": False,
            "has_upi": False,
            "has_cde": False,
            "is_iso20022_xml": False,
            "maturity_or_termination_date": "2000-02-29",
        },
        {
            "mode": "reporting_deadline",
            "governing_date": "2026-04-15",
            "event_type": "new_transaction",
            "event_date": "2024-02-28",
            "report_date": "2024-02-29",
            "business_days_elapsed": 1,
            "has_uti": False,
            "has_upi": False,
            "has_cde": False,
            "is_iso20022_xml": False,
            "maturity_or_termination_date": "2024-02-29",
        },
        {
            "mode": "reporting_exemption",
            "governing_date": "2095-03-01",
            "product_class": "fx",
            "aggregate_outstanding_notional_usd_cents": 3_000_000_001,
            "ever_exceeded_threshold": False,
            "ever_previously_reported": False,
            "conducted_in_hk_non_exempt": False,
            "starting_date": "2095-02-28",
        },
    ]
    for txns in (27_777, 27_778):
        for months in range(1, 13):
            for prior_ytd in ((0, 50_000_000) if months >= 2 else (0,)):
                cases.append(
                    {
                        "mode": "hktr_reporting_fee",
                        "governing_date": "2017-07-01",
                        "month_end_outstanding_transactions": txns,
                        "months_billed": months,
                        "prior_ytd_fee_paid_hk_cents": prior_ytd,
                    }
                )
    for idx, inp in enumerate(cases):
        py_res = execute_tool(TOOL_NAME, inp)
        proc = subprocess.run(
            [str(lean_bin), *_to_cli_args(inp)],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        lean_res = json.loads(proc.stdout)
        for field in PARITY_FIELDS:
            assert py_res[field] == lean_res[field], (
                f"sweep[{idx}] parity mismatch on {field}: py={py_res[field]!r}, lean={lean_res[field]!r}"
            )
