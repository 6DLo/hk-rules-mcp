"""Differential Python <-> Lean 4.36.0 parity tests for Cap. 571I & Cap. 571H client assets."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from hk_rules_mcp.mcp_server import execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap571i_cap571h_client_money_securities.json"
TOOL_NAME = "hk_cap571i_cap571h_client_assets_eval"

SHARED_KEYS = (
    "ok",
    "rule_id",
    "evaluation_mode",
    "section_ref",
    "all_gates_passed",
    "deficiencies",
    "penalty_section",
    "penalty_indictable_fine_hkd",
    "penalty_indictable_imprisonment_months",
    "penalty_summary_fine_hkd",
    "penalty_summary_imprisonment_months",
)

MODE_KEYS: dict[str, tuple[str, ...]] = {
    "cap571i_client_money": (
        "deadline_business_days",
        "segregation_exempt",
        "sfc_notice_deadline_business_days",
    ),
    "cap571h_safe_custody": (
        "deposited_in_safe_custody",
        "promptness_review_required",
        "sfc_notice_deadline_business_days",
    ),
    "standing_authority": (
        "authority_regime",
        "is_professional_investor",
        "duration_calendar_days",
        "max_months_cap_applicable",
        "max_months_cap",
        "exceeds_12_month_cap",
        "is_deemed_renewal",
        "reminder_notice_days_before_expiry",
        "required_reminder_days",
        "client_objected_before_expiry",
        "confirmation_sent_days_after_expiry",
        "max_confirmation_days",
    ),
    "cap571h_repledging_limit": (
        "repledging_regime",
        "limit_applies",
        "repledging_cap_pct",
        "max_repledged_value_cents",
        "repledging_cap_exceeded",
        "excess_repledged_value_cents",
        "within_next_bd_cure_window",
        "uncured_s8a_breach",
        "sfc_notice_deadline_business_days",
        "reporting_breach_max_fine_hkd",
    ),
}


def _find_lean_bin() -> Path | None:
    candidates = [
        REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules.exe",
        REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules",
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def _lean_bin_or_skip() -> Path:
    bin_path = _find_lean_bin()
    if bin_path is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary not found in .lake/build/bin")
        pytest.skip("Lean binary not built")
    return bin_path


def _bool_str(val: bool) -> str:
    return "true" if val else "false"


def _to_cli_args(inp: dict[str, object]) -> list[str]:
    mode = str(inp["evaluation_mode"])
    fraud = _bool_str(bool(inp["intent_to_defraud"]))
    if mode == "cap571i_client_money":
        ev_type = str(inp["money_event_type"])
        due2 = (
            _bool_str(bool(inp["settlement_or_margin_due_within_2bd"]))
            if ev_type == "receipt_segregation"
            else "-"
        )
        return [
            "cap571i-cap571h",
            mode,
            ev_type,
            str(inp["event_date"]),
            str(inp["action_date"]),
            str(inp["business_days_elapsed"]),
            due2,
            fraud,
        ]
    if mode == "cap571h_safe_custody":
        return [
            "cap571i-cap571h",
            mode,
            str(inp["event_date"]),
            str(inp["action_date"]),
            _bool_str(bool(inp["deposited_in_safe_custody"])),
            str(inp["business_days_elapsed"]),
            fraud,
        ]
    if mode == "standing_authority":
        is_ren = bool(inp["is_deemed_renewal"])
        return [
            "cap571i-cap571h",
            mode,
            str(inp["authority_regime"]),
            _bool_str(bool(inp["is_professional_investor"])),
            str(inp["authority_start_date"]),
            str(inp["authority_expiry_date"]),
            _bool_str(is_ren),
            str(inp["reminder_notice_days_before_expiry"]) if is_ren else "-",
            _bool_str(bool(inp["client_objected_before_expiry"])) if is_ren else "-",
            str(inp["confirmation_sent_days_after_expiry"]) if is_ren else "-",
            fraud,
        ]
    return [
        "cap571i-cap571h",
        mode,
        str(inp["assessment_date"]),
        _bool_str(bool(inp["intermediary_licensed_before_2006_10_01"])),
        str(inp["aggregate_repledged_value_cents"]),
        str(inp["aggregate_margin_loans_cents"]),
        str(inp["cure_business_days_elapsed"]),
        fraud,
    ]


def test_cap571i_cap571h_lean_vector_parity() -> None:
    lean_bin = _lean_bin_or_skip()
    suite = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        py_res = execute_tool(TOOL_NAME, inp)
        proc = subprocess.run(
            [str(lean_bin), *_to_cli_args(inp)],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        assert proc.returncode == 0, f"{vec['id']}: rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}"
        lean_res = json.loads(proc.stdout)
        mode = str(inp["evaluation_mode"])
        for key in (*SHARED_KEYS, *MODE_KEYS[mode]):
            assert lean_res[key] == py_res[key], f"{vec['id']}: {key} lean={lean_res[key]!r} != py={py_res[key]!r}"


def test_cap571i_cap571h_lean_boundary_cliff_parity() -> None:
    lean_bin = _lean_bin_or_skip()
    cases: list[dict[str, object]] = [
        # due_2bd=True at bd=2 (pass) vs bd=3 (fail)
        {
            "evaluation_mode": "cap571i_client_money",
            "money_event_type": "receipt_segregation",
            "event_date": "2026-06-01",
            "action_date": "2026-06-04",
            "business_days_elapsed": 2,
            "settlement_or_margin_due_within_2bd": True,
            "intent_to_defraud": False,
        },
        {
            "evaluation_mode": "cap571i_client_money",
            "money_event_type": "receipt_segregation",
            "event_date": "2026-06-01",
            "action_date": "2026-06-04",
            "business_days_elapsed": 3,
            "settlement_or_margin_due_within_2bd": True,
            "intent_to_defraud": False,
        },
        # 2006-10-01 licensed_pre=False -> 140%
        {
            "evaluation_mode": "cap571h_repledging_limit",
            "assessment_date": "2006-10-01",
            "intermediary_licensed_before_2006_10_01": False,
            "aggregate_repledged_value_cents": 14000001,
            "aggregate_margin_loans_cents": 10000000,
            "cure_business_days_elapsed": 1,
            "intent_to_defraud": False,
        },
        # 140% - 1 / exact / + 1 cent
        {
            "evaluation_mode": "cap571h_repledging_limit",
            "assessment_date": "2026-06-01",
            "intermediary_licensed_before_2006_10_01": False,
            "aggregate_repledged_value_cents": 13999999,
            "aggregate_margin_loans_cents": 10000000,
            "cure_business_days_elapsed": 0,
            "intent_to_defraud": False,
        },
        {
            "evaluation_mode": "cap571h_repledging_limit",
            "assessment_date": "2026-06-01",
            "intermediary_licensed_before_2006_10_01": False,
            "aggregate_repledged_value_cents": 14000000,
            "aggregate_margin_loans_cents": 10000000,
            "cure_business_days_elapsed": 0,
            "intent_to_defraud": False,
        },
        # 180% - 1 / + 1 cent
        {
            "evaluation_mode": "cap571h_repledging_limit",
            "assessment_date": "2007-09-30",
            "intermediary_licensed_before_2006_10_01": True,
            "aggregate_repledged_value_cents": 17999999,
            "aggregate_margin_loans_cents": 10000000,
            "cure_business_days_elapsed": 0,
            "intent_to_defraud": False,
        },
        {
            "evaluation_mode": "cap571h_repledging_limit",
            "assessment_date": "2007-09-30",
            "intermediary_licensed_before_2006_10_01": True,
            "aggregate_repledged_value_cents": 18000001,
            "aggregate_margin_loans_cents": 10000000,
            "cure_business_days_elapsed": 1,
            "intent_to_defraud": False,
        },
        # Zero margin loan with positive repledged collateral (uncured + fraud)
        {
            "evaluation_mode": "cap571h_repledging_limit",
            "assessment_date": "2026-06-01",
            "intermediary_licensed_before_2006_10_01": False,
            "aggregate_repledged_value_cents": 500,
            "aggregate_margin_loans_cents": 0,
            "cure_business_days_elapsed": 2,
            "intent_to_defraud": True,
        },
        # PI deemed renewal still enforces 14d/7d gates
        {
            "evaluation_mode": "standing_authority",
            "authority_regime": "cap571i_client_money",
            "is_professional_investor": True,
            "authority_start_date": "2026-01-01",
            "authority_expiry_date": "2028-01-01",
            "is_deemed_renewal": True,
            "reminder_notice_days_before_expiry": 13,
            "client_objected_before_expiry": False,
            "confirmation_sent_days_after_expiry": 8,
            "intent_to_defraud": False,
        },
        # Leap-year clamp pass case (2024-02-29 -> 2025-02-28)
        {
            "evaluation_mode": "standing_authority",
            "authority_regime": "cap571h_client_securities",
            "is_professional_investor": False,
            "authority_start_date": "2024-02-29",
            "authority_expiry_date": "2025-02-28",
            "is_deemed_renewal": False,
            "intent_to_defraud": False,
        },
        # Cap. 571I confirmation overdue with fraud -> s. 12(4) summary-only Level 6
        {
            "evaluation_mode": "standing_authority",
            "authority_regime": "cap571i_client_money",
            "is_professional_investor": False,
            "authority_start_date": "2026-01-01",
            "authority_expiry_date": "2027-01-01",
            "is_deemed_renewal": True,
            "reminder_notice_days_before_expiry": 14,
            "client_objected_before_expiry": False,
            "confirmation_sent_days_after_expiry": 8,
            "intent_to_defraud": True,
        },
    ]
    for idx, inp in enumerate(cases):
        py_res = execute_tool(TOOL_NAME, inp)
        proc = subprocess.run(
            [str(lean_bin), *_to_cli_args(inp)],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        assert proc.returncode == 0, f"case {idx}: rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}"
        lean_res = json.loads(proc.stdout)
        mode = str(inp["evaluation_mode"])
        for key in (*SHARED_KEYS, *MODE_KEYS[mode]):
            assert lean_res[key] == py_res[key], f"case {idx}: {key} lean={lean_res[key]!r} != py={py_res[key]!r}"


def test_cap571i_cap571h_lean_strict_cli_rejects_bad_inputs() -> None:
    lean_bin = _lean_bin_or_skip()
    bad_args: list[list[str]] = [
        # Leading zero in Nat
        [
            "cap571i-cap571h",
            "cap571h_safe_custody",
            "2026-06-01",
            "2026-06-02",
            "true",
            "01",
            "false",
        ],
        # Whitespace around ISO date
        [
            "cap571i-cap571h",
            "cap571h_safe_custody",
            " 2026-06-01 ",
            "2026-06-02",
            "true",
            "1",
            "false",
        ],
        # Cross-mode renewal value when is_deemed_renewal=false
        [
            "cap571i-cap571h",
            "standing_authority",
            "cap571i_client_money",
            "false",
            "2026-01-01",
            "2027-01-01",
            "false",
            "14",
            "-",
            "-",
            "false",
        ],
        # Chronological inversion: action_date < event_date
        [
            "cap571i-cap571h",
            "cap571i_client_money",
            "receipt_segregation",
            "2026-06-05",
            "2026-06-04",
            "0",
            "false",
            "false",
        ],
        # Leading zero in repledged cents
        [
            "cap571i-cap571h",
            "cap571h_repledging_limit",
            "2026-06-01",
            "false",
            "0100",
            "1000",
            "0",
            "false",
        ],
        # business_days_elapsed > calendar days (cap571i_client_money)
        [
            "cap571i-cap571h",
            "cap571i_client_money",
            "receipt_segregation",
            "2026-06-01",
            "2026-06-02",
            "2",
            "false",
            "false",
        ],
        # business_days_elapsed > calendar days (cap571h_safe_custody)
        [
            "cap571i-cap571h",
            "cap571h_safe_custody",
            "2026-06-01",
            "2026-06-02",
            "true",
            "2",
            "false",
        ],
    ]
    for args in bad_args:
        proc = subprocess.run([str(lean_bin), *args], capture_output=True, text=True, check=False, timeout=10)
        assert proc.returncode != 0, f"Expected failure for {args}, got {proc.stdout!r}"
        payload = json.loads(proc.stdout)
        assert payload["ok"] is False
