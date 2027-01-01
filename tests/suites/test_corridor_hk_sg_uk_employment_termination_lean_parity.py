"""Differential parity tests between Python and Lean 4.36.0 for `hk_corridor_employment_termination_eval`."""

from __future__ import annotations

import json
import os
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp import mcp_server
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.corridor_hk_sg_uk_employment_termination import TOOL

REPO_ROOT = Path(__file__).resolve().parents[2]
BIN = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
if not BIN.exists() and BIN.with_suffix(".exe").exists():
    BIN = BIN.with_suffix(".exe")
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "corridor_hk_sg_uk_employment_termination.json"
REQUIRE_LEAN = os.environ.get("HK_RULES_REQUIRE_LEAN") == "1"


def _holidays_csv() -> str:
    keys = sorted(mcp_server.load_holidays().keys())
    return ",".join(keys) if keys else "-"


def _holiday_covered_years_csv() -> str:
    years = sorted(mcp_server.load_holiday_coverage_years())
    return ",".join(str(y) for y in years) if years else "-"


def _cli_args(inp: dict[str, Any]) -> list[str]:
    return [
        "corridor-hk-sg-uk-employment-termination",
        inp["commencement_date"],
        inp.get("notice_date", "-"),
        inp["termination_date"],
        inp["employee_dob"],
        inp["terminating_party"],
        "true" if inp.get("on_probation", False) else "false",
        "true" if inp.get("has_continuous_contract", True) else "false",
        inp.get("contract_term", "open_ended"),
        str(inp["agreed_notice_length"]) if "agreed_notice_length" in inp else "-",
        inp.get("agreed_notice_unit", "-"),
        inp.get("dismissal_reason", "redundancy"),
        inp.get("hk_payment_type", "sp"),
        str(inp["hk_termination_monthly_wage_cents"]),
        str(inp["hk_pre_transition_monthly_wage_cents"]) if "hk_pre_transition_monthly_wage_cents" in inp else "-",
        str(inp.get("hk_employer_mandatory_mpf_cents", 0)),
        str(inp.get("hk_employer_voluntary_mpf_or_gratuity_cents", 0)),
        str(inp["sg_contractual_notice_days"]) if inp.get("sg_has_contractual_notice", False) else "-",
        str(inp["uk_weekly_pay_pence"]),
        str(inp["uk_contractual_notice_weeks"]) if "uk_contractual_notice_weeks" in inp else "-",
        _holidays_csv(),
        _holiday_covered_years_csv(),
    ]


def _assert_parity(inp: dict[str, Any], label: str) -> None:
    py = execute_tool(TOOL, inp)
    proc = subprocess.run([str(BIN), *_cli_args(inp)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"{label}: Lean exited {proc.returncode}: {proc.stdout} {proc.stderr}"
    lean = json.loads(proc.stdout)

    for key in (
        "ok",
        "rule_id",
        "verification_tier",
        "lean_theorems",
        "schedule_covered_from",
        "schedule_covered_until",
        "schedule_coverage_complete",
        "commencement_date",
        "notice_date",
        "termination_date",
        "continuous_service_days",
        "complete_service_years",
    ):
        assert py[key] == lean[key], f"{label}: mismatch on {key}: py={py[key]!r} lean={lean[key]!r}"

    assert py.get("schedule_coverage_warning") == lean.get("schedule_coverage_warning"), f"{label}: schedule_coverage_warning"
    assert py.get("holiday_coverage_complete") == lean.get("holiday_coverage_complete"), f"{label}: holiday_coverage_complete"

    for key in ("currency", "minor_unit"):
        assert py["hk"][key] == lean["hk"][key], f"{label}: hk.{key}"
    for key in (
        "section",
        "notice_basis",
        "required_notice_length",
        "required_notice_unit",
        "earliest_last_day_with_notice",
        "verification_tier",
    ):
        assert py["hk"]["notice"][key] == lean["hk"]["notice"][key], f"{label}: hk.notice.{key}"
    assert py["hk"]["notice"].get("last_day_if_extended") == lean["hk"]["notice"].get("last_day_if_extended"), f"{label}: hk.notice.last_day_if_extended"
    assert py["hk"]["notice"].get("holiday_coverage_complete") == lean["hk"]["notice"].get("holiday_coverage_complete"), f"{label}: hk.notice.holiday_coverage_complete"
    for key in (
        "payment_type",
        "qualifying_service_met",
        "payment_eligible",
        "total_sp_lsp_cents",
        "formula_total_sp_lsp_cents",
        "pre_transition_cents",
        "post_transition_cents",
        "ermc_offset_cents",
        "ervc_offset_cents",
        "net_employer_cash_payable_cents",
        "formula_net_employer_cash_payable_cents",
        "ermc_retained_by_employee_cents",
        "cap_390k_applied",
    ):
        assert py["hk"]["severance_lsp"][key] == lean["hk"]["severance_lsp"][key], f"{label}: hk.severance_lsp.{key}"

    for key in (
        "currency",
        "minor_unit",
        "continuous_service_days",
        "complete_service_years",
        "required_notice_days",
        "notice_basis",
        "notice_section",
        "retrenchment_qualifying_service_met",
        "retrenchment_eligible",
        "retrenchment_statute_prescribes_amount",
    ):
        assert py["sg"][key] == lean["sg"][key], f"{label}: sg.{key}"

    for key in (
        "currency",
        "minor_unit",
        "complete_service_years",
        "has_one_month_service",
        "statutory_notice_weeks",
        "effective_notice_weeks",
        "notice_basis",
        "notice_section",
        "redundancy_qualifying_service_met",
        "redundancy_eligible",
        "reckonable_years",
        "years_under_22",
        "years_22_to_40",
        "years_41_plus",
        "total_half_weeks",
        "week_pay_cap_si_ref",
        "week_pay_cap_effective_from",
        "week_pay_cap_pence",
        "capped_weekly_pay_pence",
        "statutory_redundancy_pay_pence",
        "formula_redundancy_pay_pence",
    ):
        assert py["uk"][key] == lean["uk"][key], f"{label}: uk.{key}"

    assert py["comparison"]["redundancy_eligibility"]["hk_redundancy_eligible"] == lean["hk_redundancy_eligible"]
    assert py["comparison"]["redundancy_eligibility"]["hk_lsp_eligible"] == lean["hk_lsp_eligible"]


def _require_bin() -> None:
    if not BIN.exists():
        if REQUIRE_LEAN:
            pytest.fail(f"HK_RULES_REQUIRE_LEAN=1 but Lean binary missing: {BIN}")
        pytest.skip(f"Lean binary not built: {BIN}")


def test_lean_parity_all_suite_vectors() -> None:
    _require_bin()
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(vec["input"], vec["id"])


def test_lean_parity_randomized_sweep() -> None:
    _require_bin()
    rng = random.Random(417)
    for idx in range(40):
        comm_year = rng.randint(2000, 2025)
        comm_month = rng.randint(1, 12)
        comm_day = rng.randint(1, 28)
        term_year = rng.randint(max(comm_year, 2023), 2027)
        term_month = rng.randint(1, 12)
        term_day = rng.randint(1, 28)
        if (term_year, term_month, term_day) < (comm_year, comm_month, comm_day):
            term_year = comm_year + 1
        dob_year = comm_year - rng.randint(18, 55)
        straddles = (comm_year, comm_month, comm_day) < (2025, 5, 1) <= (term_year, term_month, term_day)
        term_wage = rng.randint(1000000, 5000000)
        party = rng.choice(("employer", "employee"))
        reason = "resignation" if party == "employee" else rng.choice(("redundancy", "dismissal_other"))
        payload: dict[str, Any] = {
            "commencement_date": f"{comm_year:04d}-{comm_month:02d}-{comm_day:02d}",
            "termination_date": f"{term_year:04d}-{term_month:02d}-{term_day:02d}",
            "employee_dob": f"{dob_year:04d}-03-15",
            "terminating_party": party,
            "dismissal_reason": reason,
            "hk_payment_type": rng.choice(("sp", "lsp")),
            "hk_termination_monthly_wage_cents": term_wage,
            "hk_employer_mandatory_mpf_cents": rng.randint(0, 4000000),
            "hk_employer_voluntary_mpf_or_gratuity_cents": rng.randint(0, 1000000),
            "uk_weekly_pay_pence": rng.randint(30000, 120000),
        }
        if straddles:
            payload["hk_pre_transition_monthly_wage_cents"] = rng.randint(1000000, 5000000)
        if rng.random() < 0.3:
            payload["sg_has_contractual_notice"] = True
            payload["sg_contractual_notice_days"] = rng.randint(0, 90)
        if rng.random() < 0.3:
            payload["uk_contractual_notice_weeks"] = rng.randint(0, 16)
        if rng.random() < 0.3:
            payload["on_probation"] = True
        if rng.random() < 0.35:
            unit = rng.choice(("days", "weeks", "months"))
            payload["agreed_notice_unit"] = unit
            payload["agreed_notice_length"] = (
                rng.randint(0, 30) if unit == "days" else rng.randint(1, 4)
            )
        _assert_parity(payload, f"rand_{idx}")


def test_lean_parity_rejects_noncanonical_dates() -> None:
    _require_bin()
    inp = {
        "commencement_date": " 2025-05-01",
        "termination_date": "2026-06-30",
        "employee_dob": "1990-01-01",
        "terminating_party": "employer",
        "hk_termination_monthly_wage_cents": 2250000,
        "uk_weekly_pay_pence": 90000,
    }
    proc = subprocess.run([str(BIN), *_cli_args(inp)], capture_output=True, text=True, check=False)
    assert proc.returncode != 0


def test_lean_parity_rejects_invalid_agreed_notice_bounds() -> None:
    _require_bin()
    for length, unit in ((0, "weeks"), (0, "months"), (105, "weeks"), (25, "months"), (367, "days")):
        inp = {
            "commencement_date": "2025-05-01",
            "termination_date": "2026-06-30",
            "employee_dob": "1990-01-01",
            "terminating_party": "employer",
            "hk_termination_monthly_wage_cents": 2250000,
            "uk_weekly_pay_pence": 90000,
            "agreed_notice_length": length,
            "agreed_notice_unit": unit,
        }
        proc = subprocess.run([str(BIN), *_cli_args(inp)], capture_output=True, text=True, check=False)
        assert proc.returncode != 0, f"Lean should reject {length} {unit}"


def test_lean_parity_probation_cross_boundary_and_2024_holidays() -> None:
    _require_bin()
    _assert_parity(
        {
            "commencement_date": "2026-06-01",
            "notice_date": "2026-06-20",
            "termination_date": "2026-07-05",
            "employee_dob": "1995-03-10",
            "terminating_party": "employer",
            "on_probation": True,
            "has_continuous_contract": True,
            "dismissal_reason": "redundancy",
            "hk_termination_monthly_wage_cents": 2000000,
            "uk_weekly_pay_pence": 60000,
        },
        "probation_cross_boundary",
    )
    _assert_parity(
        {
            "commencement_date": "2024-01-01",
            "notice_date": "2024-03-01",
            "termination_date": "2024-03-15",
            "employee_dob": "1994-05-01",
            "terminating_party": "employer",
            "on_probation": True,
            "has_continuous_contract": True,
            "dismissal_reason": "redundancy",
            "hk_termination_monthly_wage_cents": 2000000,
            "uk_weekly_pay_pence": 60000,
        },
        "holiday_cov_2024",
    )


def test_lean_parity_month_ends_sundays_multimonth_and_ext_2028() -> None:
    _require_bin()
    edge_cases = [
        ("prob_jan31_inside", {"commencement_date": "2026-01-31", "notice_date": "2026-02-20", "termination_date": "2026-02-28", "on_probation": True}),
        ("prob_jan31_cross", {"commencement_date": "2026-01-31", "notice_date": "2026-02-20", "termination_date": "2026-03-01", "on_probation": True}),
        ("prob_feb28_inside", {"commencement_date": "2026-02-28", "notice_date": "2026-03-15", "termination_date": "2026-03-31", "on_probation": True}),
        ("prob_feb28_cross", {"commencement_date": "2026-02-28", "notice_date": "2026-03-15", "termination_date": "2026-04-01", "on_probation": True}),
        ("prob_apr30_inside", {"commencement_date": "2026-04-30", "notice_date": "2026-05-15", "termination_date": "2026-05-31", "on_probation": True}),
        ("sunday_2026_06_21", {"commencement_date": "2025-05-01", "notice_date": "2026-06-14", "termination_date": "2026-06-21", "agreed_notice_length": 7, "agreed_notice_unit": "days"}),
        ("multimonth_2026_01_30", {"commencement_date": "2025-05-01", "notice_date": "2026-01-30", "termination_date": "2026-04-15", "agreed_notice_length": 2, "agreed_notice_unit": "months"}),
        ("short_ext_into_2028", {"commencement_date": "2025-05-01", "notice_date": "2027-12-24", "termination_date": "2027-12-31", "has_continuous_contract": False, "contract_term": "fixed_term", "agreed_notice_length": 6, "agreed_notice_unit": "days"}),
        ("uk_feb29_flra1969", {"commencement_date": "2022-02-28", "termination_date": "2024-02-27", "employee_dob": "2000-02-29", "hk_pre_transition_monthly_wage_cents": 2250000}),
        ("uk_leap_feb28_41", {"commencement_date": "2021-03-01", "termination_date": "2024-02-28", "employee_dob": "1982-03-01", "uk_weekly_pay_pence": 60000}),
        ("uk_leap_feb28_feb29dob", {"commencement_date": "2021-03-01", "termination_date": "2024-02-28", "employee_dob": "2000-02-29", "uk_weekly_pay_pence": 60000}),
        ("uk_nonleap_feb28", {"commencement_date": "2023-03-01", "termination_date": "2026-02-28", "employee_dob": "1983-03-01", "uk_weekly_pay_pence": 60000, "hk_pre_transition_monthly_wage_cents": 2250000}),
        ("fixed_term_none_set", {"commencement_date": "2025-05-01", "termination_date": "2026-06-30", "has_continuous_contract": False, "contract_term": "fixed_term"}),
    ]
    for label, overrides in edge_cases:
        payload: dict[str, Any] = {
            "employee_dob": "1992-01-01",
            "terminating_party": "employer",
            "dismissal_reason": "redundancy",
            "hk_termination_monthly_wage_cents": 2250000,
            "uk_weekly_pay_pence": 70000,
        }
        payload.update(overrides)
        _assert_parity(payload, label)
