"""Differential parity tests between Python hk_share_capital_part5_eval and Lean CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap622_part5_share_capital.json"

PARITY_FIELDS: tuple[str, ...] = (
    "ok",
    "rule_id",
    "verification_tier",
    "transaction_type",
    "solvency_statement_date",
    "solvency_statement_form",
    "required_return_form",
    "signer_rule",
    "total_directors",
    "directors_voting_in_favour",
    "signed_directors",
    "solvency_test_12m_cashflow_passed",
    "solvency_signature_ok",
    "same_day_board_solvency_ok",
    "sr_deadline_date",
    "sr_within_15_days",
    "sr_registration_deadline_date",
    "sr_registration_ok",
    "nsc17_filing_ok",
    "creditor_objection_end_date",
    "completion_window_earliest_date",
    "completion_window_latest_date",
    "completion_days_from_resolution",
    "completion_window_status",
    "completion_window_ok",
    "nsc2_deadline_date",
    "nsc2_filing_ok",
    "solvency_12m_expiry_date",
    "solvency_within_12m",
    "aggregate_s283_assistance_cents",
    "s283_5pct_cap_ok",
    "s283_member_notice_ok",
    "s284_unanimous_ok",
    "s285_prior_info_notice_ok",
    "s285_waiting_28d_ok",
    "s286_minority_restraint_standing",
    "s286_nsc9_filing_ok",
    "s289_court_order_filing_ok",
    "all_gates_passed",
    "effective_upon",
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
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    RATE_LIMITER.configure(limit_rpm=None)
    return binary


def _opt_str(inp: dict[str, Any], key: str) -> str:
    return str(inp[key]) if key in inp else "-"


def _bool_str(inp: dict[str, Any], key: str, default: bool = False) -> str:
    return "true" if inp.get(key, default) else "false"


def _to_cli_args(inp: dict[str, Any]) -> list[str]:
    tot_dir = int(inp["total_directors"])
    return [
        "cap622-part5-share-capital",
        str(inp["transaction_type"]),
        str(inp["solvency_statement_date"]),
        str(tot_dir),
        str(inp["signed_directors"]),
        str(inp.get("directors_voting_in_favour", tot_dir)),
        _bool_str(inp, "solvency_test_12m_cashflow_passed", True),
        _opt_str(inp, "board_resolution_date"),
        _opt_str(inp, "resolution_date"),
        _opt_str(inp, "sr_registration_date"),
        _opt_str(inp, "earliest_notice_date"),
        _opt_str(inp, "nsc17_filing_date"),
        str(inp["completion_date"]),
        _bool_str(inp, "court_objection_filed", False),
        _opt_str(inp, "court_order_date"),
        _opt_str(inp, "share_delivery_date"),
        _opt_str(inp, "nsc2_filing_date"),
        str(inp.get("shareholders_funds_cents", 0)),
        str(inp.get("new_assistance_cents", 0)),
        str(inp.get("prior_unrepaid_s283_cents", 0)),
        _opt_str(inp, "member_notice_date"),
        _bool_str(inp, "unanimous_written_approval", False),
        _bool_str(inp, "limited_by_shares", True),
        str(inp.get("total_voting_rights", 0)),
        str(inp.get("dissenting_voting_rights", 0)),
        str(inp.get("total_members", 0)),
        str(inp.get("dissenting_members", 0)),
        _opt_str(inp, "court_application_served_date"),
        _opt_str(inp, "nsc9_filing_date"),
        _opt_str(inp, "court_order_filing_date"),
    ]


def _assert_parity(lean_bin: Path, inp: dict[str, Any]) -> None:
    py = execute_tool("hk_share_capital_part5_eval", inp)
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(inp)],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 0, f"Lean failed for {inp!r}: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    ln = json.loads(proc.stdout)
    for field in PARITY_FIELDS:
        assert ln[field] == py[field], f"Mismatch on {field!r} for {inp!r}: lean={ln[field]!r} vs py={py[field]!r}"
    assert ln.get("stale_weight_warning") == py.get("stale_weight_warning")


def test_lean_parity_all_vectors(lean_bin: Path) -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_lean_parity_edge_cases(lean_bin: Path) -> None:
    cases = [
        {
            "transaction_type": "buyback_out_of_capital",
            "solvency_statement_date": "2026-03-01",
            "total_directors": 2,
            "signed_directors": 2,
            "resolution_date": "2026-03-10",
            "court_objection_filed": True,
            "court_order_date": "2026-06-01",
            "completion_date": "2026-06-10",
        },
        {
            "transaction_type": "fa_s283_5pct",
            "solvency_statement_date": "2026-03-01",
            "board_resolution_date": "2026-03-02",
            "total_directors": 3,
            "directors_voting_in_favour": 2,
            "signed_directors": 1,
            "completion_date": "2026-03-10",
            "shareholders_funds_cents": 1000000000,
            "new_assistance_cents": 10000000,
        },
        {
            "transaction_type": "fa_s285_ordinary",
            "solvency_statement_date": "2026-01-15",
            "board_resolution_date": "2026-01-15",
            "total_directors": 2,
            "signed_directors": 2,
            "resolution_date": "2026-02-15",
            "completion_date": "2026-03-15",
            "limited_by_shares": True,
            "total_voting_rights": 100,
            "dissenting_voting_rights": 2,
            "total_members": 10,
            "dissenting_members": 1,
            "court_application_served_date": "2026-03-01",
            "nsc9_filing_date": "2026-03-09",
            "court_order_date": "2026-04-01",
            "court_order_filing_date": "2026-04-17",
        },
        {
            "transaction_type": "fa_s284_unanimous",
            "solvency_statement_date": "2026-02-10",
            "board_resolution_date": "2026-02-10",
            "total_directors": 2,
            "signed_directors": 2,
            "resolution_date": "2026-02-05",
            "completion_date": "2026-03-10",
            "unanimous_written_approval": True,
        },
        {
            "transaction_type": "capital_reduction",
            "solvency_statement_date": "2026-03-01",
            "total_directors": 2,
            "signed_directors": 2,
            "resolution_date": "2026-03-10",
            "court_objection_filed": True,
            "completion_date": "2026-05-01",
        },
    ]
    for case in cases:
        _assert_parity(lean_bin, case)
