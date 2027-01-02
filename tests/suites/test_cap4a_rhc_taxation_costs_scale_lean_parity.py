"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap4a-taxation-costs` binary."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool, load_holidays

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap4a_rhc_taxation_costs_scale.json"
TOOL_NAME = "hk_cap4a_taxation_costs_eval"


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    if sys.platform == "win32":
        try:
            with p.open("rb") as fh:
                if fh.read(4) == b"\x7fELF":
                    return False
        except OSError:
            return False
    return True


def _find_lean_binary() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if _is_runnable_binary(p):
            return p
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules", "hk-rules.exe")
    for name in names:
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if _is_runnable_binary(candidate):
            return candidate
    return None


def _b(v: Any) -> str:
    if v is None:
        return ""
    if not isinstance(v, bool):
        raise TypeError(f"Expected bool or None, got {type(v).__name__}: {v!r}")
    return "true" if v else "false"


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    hol_list = sorted(load_holidays())
    hol_csv = ",".join(hol_list) if hol_list else "-"
    return [
        "cap4a-taxation-costs",
        _s(payload.get("mode")),
        _s(payload.get("governing_date")),
        _s(payload.get("deadline_action")),
        _s(payload.get("event_date")),
        _s(payload.get("filing_date")),
        _b(payload.get("court_leave_granted")),
        _s(payload.get("offeror")),
        _s(payload.get("offer_date")),
        _s(payload.get("acceptance_date")),
        _b(payload.get("other_party_agreed_costs")),
        _s(payload.get("offered_amount_cents")),
        _s(payload.get("taxed_allowed_cents")),
        _s(payload.get("judgment_rate_bps")),
        _s(payload.get("days_post_deadline")),
        _s(payload.get("review_stage")),
        _s(payload.get("trigger_date")),
        _b(payload.get("certificate_signed")),
        _b(payload.get("written_reasons_requested")),
        _s(payload.get("scale_check")),
        _s(payload.get("bill_amount_cents")),
        _s(payload.get("commenced_in_court")),
        _s(payload.get("judgment_amount_cents")),
        _b(payload.get("sufficient_reason_for_hc")),
        _s(payload.get("hc_equivalent_costs_cents")),
        _b(payload.get("pecuniary_loss_proved")),
        _s(payload.get("actual_loss_cents")),
        _s(payload.get("solicitor_equivalent_cents")),
        _s(payload.get("hours_tenths")),
        _s(payload.get("disbursements_cents")),
        _b(payload.get("legally_represented")),
        _s(payload.get("court_fees_cents")),
        hol_csv,
    ]


def _run_lean(binary: Path, payload: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *_to_cli_args(payload)],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary was not found under .lake/build/bin/")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def _strip_py_only(res: dict[str, Any]) -> dict[str, Any]:
    out = dict(res)
    for k in (
        "fact_provenance",
        "lean_theorem_kinds",
        "holiday_coverage_years",
        "holiday_coverage_complete",
        "stale_weight_warning",
    ):
        out.pop(k, None)
    return out


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            py_res = _strip_py_only(execute_tool(TOOL_NAME, vec["input"]))
            proc = _run_lean(binary, vec["input"])
            assert proc.returncode == 0, f"{vec['id']} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"{vec['id']} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_cliffs() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = [
        # Deadline info-only, late 3m non-barring, outer bar without leave
        {
            "mode": "taxation_deadlines",
            "governing_date": "2026-06-01",
            "deadline_action": "set_down_service",
        },
        {
            "mode": "taxation_deadlines",
            "governing_date": "2026-04-01",
            "deadline_action": "noct_commencement_3m",
            "event_date": "2025-11-30",
            "filing_date": "2026-03-03",
        },
        {
            "mode": "taxation_deadlines",
            "governing_date": "2026-06-01",
            "deadline_action": "noct_outer_bar_2y",
            "event_date": "2024-02-29",
            "filing_date": "2026-03-03",
            "court_leave_granted": False,
        },
        {
            "mode": "taxation_deadlines",
            "governing_date": "2026-06-01",
            "deadline_action": "oral_hearing_notice",
            "event_date": "2026-05-01",
            "filing_date": "2026-05-10",
        },
        # O. 62A rollover, strict > tie vs +1, agreed late acceptance
        {
            "mode": "costs_offer_o62a",
            "governing_date": "2026-06-01",
            "offeror": "paying_party_payment",
            "offer_date": "2026-05-10",
            "acceptance_date": "2026-05-26",
        },
        {
            "mode": "costs_offer_o62a",
            "governing_date": "2026-06-01",
            "offeror": "receiving_party_offer",
            "offer_date": "2026-05-01",
            "acceptance_date": "2026-05-20",
            "other_party_agreed_costs": True,
            "offered_amount_cents": 1000000,
            "taxed_allowed_cents": 1000000,
            "judgment_rate_bps": 800,
            "days_post_deadline": 120,
        },
        # r. 34 info-only & r. 35 timely with reasons after Buddha's Birthday rollover
        {
            "mode": "review_clocks",
            "governing_date": "2026-06-01",
            "review_stage": "r34_written_reasons",
            "trigger_date": "2026-05-10",
        },
        {
            "mode": "review_clocks",
            "governing_date": "2026-06-01",
            "review_stage": "r35_judge_review",
            "trigger_date": "2026-05-10",
            "filing_date": "2026-05-26",
            "written_reasons_requested": True,
        },
        # CJC HK$200k + 1 cent
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "chief_judicial_clerk_200k",
            "bill_amount_cents": 20000001,
        },
        # District Court action & HC with sufficient reason
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "hc_vs_dc_costs_penalty",
            "commenced_in_court": "district_court",
            "judgment_amount_cents": 10000000,
            "hc_equivalent_costs_cents": 30000001,
        },
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "hc_vs_dc_costs_penalty",
            "commenced_in_court": "high_court",
            "judgment_amount_cents": 10000000,
            "sufficient_reason_for_hc": True,
            "hc_equivalent_costs_cents": 30000001,
        },
        # LIP with loss, no-loss with binding 2/3 cap, no-loss omitted cap (tier1)
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "litigant_in_person_r28a",
            "pecuniary_loss_proved": True,
            "actual_loss_cents": 2500000,
            "solicitor_equivalent_cents": 3000001,
            "disbursements_cents": 12345,
        },
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "litigant_in_person_r28a",
            "pecuniary_loss_proved": False,
            "hours_tenths": 175,
            "solicitor_equivalent_cents": 300000,
        },
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "litigant_in_person_r28a",
            "pecuniary_loss_proved": False,
            "hours_tenths": 175,
        },
        # Sch. 2 represented omitted (tier1), represented low (tier1), LIP excluded (tier3)
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "default_judgment_sch2_fixed",
            "legally_represented": True,
            "court_fees_cents": 104500,
        },
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "default_judgment_sch2_fixed",
            "legally_represented": True,
            "judgment_amount_cents": 250000000,
        },
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "default_judgment_sch2_fixed",
            "legally_represented": False,
            "court_fees_cents": 104500,
        },
    ]
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            py_res = _strip_py_only(execute_tool(TOOL_NAME, payload))
            proc = _run_lean(binary, payload)
            assert proc.returncode == 0, f"case {idx} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"case {idx} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_bad_inputs() -> None:
    binary = _require_binary()
    bad_payloads: list[dict[str, Any]] = [
        {"mode": "taxation_deadlines", "governing_date": "2009-04-01", "deadline_action": "noct_service"},
        {
            "mode": "taxation_deadlines",
            "governing_date": "2026-06-01",
            "deadline_action": "noct_service",
            "event_date": "2009-04-01",
        },
        {
            "mode": "costs_offer_o62a",
            "governing_date": "2026-06-01",
            "offeror": "paying_party_payment",
            "offer_date": "2009-04-01",
        },
        {
            "mode": "review_clocks",
            "governing_date": "2026-06-01",
            "review_stage": "r33_master_review",
            "trigger_date": "2009-04-01",
        },
        {"mode": "taxation_deadlines", "governing_date": " 2026-06-01", "deadline_action": "noct_service"},
        {
            "mode": "taxation_deadlines",
            "governing_date": "2026-06-01",
            "deadline_action": "noct_service",
            "bill_amount_cents": 1000,
        },
        {
            "mode": "review_clocks",
            "governing_date": "2026-06-01",
            "review_stage": "r33_master_review",
            "trigger_date": "2026-05-10",
            "written_reasons_requested": True,
        },
        {
            "mode": "court_scale_and_thresholds",
            "governing_date": "2026-06-01",
            "scale_check": "chief_judicial_clerk_200k",
            "bill_amount_cents": -5,
        },
    ]
    for idx, payload in enumerate(bad_payloads):
        proc = _run_lean(binary, payload)
        assert proc.returncode != 0, f"bad case {idx} unexpectedly succeeded: {proc.stdout}"
