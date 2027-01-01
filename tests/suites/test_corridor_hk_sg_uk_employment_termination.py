"""Unit tests, boundary sweeps, and HTTP 422 validation for HK-SG-UK employment termination corridor."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.corridor_hk_sg_uk_employment_termination import FACT_FILE, TOOL

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "corridor_hk_sg_uk_employment_termination.json"


def _get_nested(obj: dict[str, Any], path: str) -> Any:
    cur: Any = obj
    for part in path.split("."):
        cur = cur[part]
    return cur


def _base_payload(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "commencement_date": "2025-05-01",
        "termination_date": "2026-06-30",
        "employee_dob": "1990-01-01",
        "terminating_party": "employer",
        "dismissal_reason": "redundancy",
        "hk_termination_monthly_wage_cents": 2250000,
        "uk_weekly_pay_pence": 90000,
    }
    data.update(overrides)
    return data


def test_suite_vectors_match_evaluator() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(TOOL, vec["input"])
        for key, val in vec["expect"].items():
            assert res[key] == val, f"{vec['id']}: mismatch on {key}: got {res[key]!r}, want {val!r}"
        for path, val in vec.get("expect_nested", {}).items():
            got = _get_nested(res, path)
            assert got == val, f"{vec['id']}: mismatch on {path}: got {got!r}, want {val!r}"
        assert res["fact_provenance"][0]["file"] == FACT_FILE


def test_zero_dead_keys_in_fact_file() -> None:
    facts = json.loads((REPO_ROOT / FACT_FILE).read_text(encoding="utf-8"))
    src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "corridor_hk_sg_uk_employment_termination.py").read_text(
        encoding="utf-8"
    )
    meta_keys = {
        "dataset_id",
        "source_provider",
        "upstream_url",
        "secondary_urls",
        "retrieved_date",
        "coverage_kind",
        "covered_from",
        "covered_until",
    }
    for key in facts:
        if key in meta_keys:
            continue
        assert f'"{key}"' in src, f"Dead facts/ key not referenced by Python evaluator: {key}"


def test_sg_notice_ladder_boundaries_and_monotonicity() -> None:
    cases = [
        ("2026-06-29", 180, 1),
        ("2026-06-30", 181, 1),
        ("2026-07-01", 182, 7),
    ]
    for term_dt, days, want in cases:
        res = execute_tool(TOOL, _base_payload(commencement_date="2026-01-01", termination_date=term_dt))
        assert res["continuous_service_days"] == days
        assert res["sg"]["required_notice_days"] == want

    ladder = []
    for comm_dt in ("2026-01-01", "2025-07-01", "2024-06-30", "2021-06-30", "2016-06-30"):
        res = execute_tool(
            TOOL,
            _base_payload(
                commencement_date=comm_dt,
                termination_date="2026-06-30",
                hk_pre_transition_monthly_wage_cents=2250000,
            ),
        )
        ladder.append(res["sg"]["required_notice_days"])
    assert ladder == sorted(ladder)
    assert ladder[-1] == 28


def test_uk_week_pay_cap_cutoff_sweeps() -> None:
    sweeps = [
        ("2023-04-05", 64300, "tier1_official_vectors", False),
        ("2023-04-06", 64300, "tier3_lean4_proved", True),
        ("2024-04-05", 64300, "tier3_lean4_proved", True),
        ("2024-04-06", 70000, "tier3_lean4_proved", True),
        ("2025-04-05", 70000, "tier3_lean4_proved", True),
        ("2025-04-06", 71900, "tier3_lean4_proved", True),
        ("2026-04-05", 71900, "tier3_lean4_proved", True),
        ("2026-04-06", 75100, "tier3_lean4_proved", True),
        ("2027-04-05", 75100, "tier3_lean4_proved", True),
        ("2027-04-06", 75100, "tier1_official_vectors", False),
    ]
    for term_dt, want_cap, want_tier, want_cov in sweeps:
        res = execute_tool(
            TOOL,
            _base_payload(
                commencement_date="2020-01-01",
                termination_date=term_dt,
                hk_pre_transition_monthly_wage_cents=2250000,
            ),
        )
        assert res["uk"]["week_pay_cap_pence"] == want_cap, term_dt
        assert res["verification_tier"] == want_tier, term_dt
        assert res["schedule_coverage_complete"] is want_cov, term_dt
        if want_tier != "tier3_lean4_proved":
            assert res["lean_theorems"] == []


def test_uk_notice_cap_and_floor_sweep() -> None:
    for years in range(1, 16):
        comm_year = 2026 - years
        res = execute_tool(
            TOOL,
            _base_payload(
                commencement_date=f"{comm_year}-06-01",
                termination_date="2026-05-31",
                employee_dob="1970-01-01",
                hk_pre_transition_monthly_wage_cents=2250000,
                uk_contractual_notice_weeks=0,
            ),
        )
        want = 1 if years < 2 else min(years, 12)
        assert res["uk"]["statutory_notice_weeks"] == want
        assert res["uk"]["effective_notice_weeks"] == want


def test_hk_no_scheme_contributions_steps_down_tier() -> None:
    res = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2022-01-01",
            termination_date="2026-06-30",
            hk_scheme_contributions_payable=False,
        ),
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert "pre_transition_cents" not in res["hk"]["severance_lsp"]
    assert "post_transition_cents" not in res["hk"]["severance_lsp"]
    assert "Schedule 11" in res["hk"]["severance_lsp"]["verification_scope_note"]
    assert "Schedule 11" in res["verification_scope_note"]

    # Fixed-term contract without agreed notice returns notice_basis="none_set".
    ft = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2025-05-01",
            termination_date="2026-06-30",
            has_continuous_contract=False,
            contract_term="fixed_term",
        ),
    )
    assert ft["hk"]["notice"]["notice_basis"] == "none_set"
    assert ft["hk"]["notice"]["required_notice_length"] is None
    assert ft["hk"]["notice"]["required_notice_unit"] is None


def test_hk_month_end_probation_sunday_multimonth_and_mpf_warning() -> None:
    jan31 = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2026-01-31",
            notice_date="2026-02-20",
            termination_date="2026-02-28",
            on_probation=True,
        ),
    )
    assert jan31["hk"]["notice"]["required_notice_length"] == 0
    assert jan31["verification_tier"] == "tier3_lean4_proved"

    sun = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2025-05-01",
            notice_date="2026-06-14",
            termination_date="2026-06-21",
            agreed_notice_length=7,
            agreed_notice_unit="days",
        ),
    )
    assert sun["hk"]["notice"]["last_day_if_extended"] == "2026-06-22"
    assert sun["verification_tier"] == "tier1_official_vectors"

    ext2028 = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2025-05-01",
            notice_date="2027-12-24",
            termination_date="2027-12-31",
            has_continuous_contract=False,
            contract_term="fixed_term",
            agreed_notice_length=6,
            agreed_notice_unit="days",
        ),
    )
    assert ext2028["hk"]["notice"]["last_day_if_extended"] == "2028-01-03"
    assert ext2028["holiday_coverage_complete"] is False
    assert ext2028["verification_tier"] == "tier1_official_vectors"

    multi_m = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2025-05-01",
            notice_date="2026-01-30",
            termination_date="2026-04-15",
            agreed_notice_length=2,
            agreed_notice_unit="months",
        ),
    )
    assert multi_m["hk"]["notice"]["required_notice_length"] == 2
    assert multi_m["hk"]["notice"]["required_notice_unit"] == "months"
    assert multi_m["verification_tier"] == "tier1_official_vectors"

    # UK s.86(1)(a) 1-month qualifying-service boundary.
    for term_dt, want_1m, want_wks in [
        ("2026-02-26", False, 0),
        ("2026-02-27", True, 1),
        ("2026-02-28", True, 1),
    ]:
        uk_1m = execute_tool(
            TOOL,
            _base_payload(commencement_date="2026-01-31", termination_date=term_dt),
        )
        assert uk_1m["uk"]["has_one_month_service"] is want_1m, term_dt
        assert uk_1m["uk"]["statutory_notice_weeks"] == want_wks, term_dt

    mpf_warn = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2024-07-01",
            termination_date="2026-06-30",
            hk_pre_transition_monthly_wage_cents=2250000,
            hk_employer_mandatory_mpf_cents=3000000,
        ),
    )
    assert "stale_weight_warning" in mpf_warn["hk"]["severance_lsp"]
    assert "stale_weight_warning" in mpf_warn
    assert mpf_warn["regime_applied"].startswith("corridor_hk_sg_uk_employment_termination")


def test_sg_2y_and_5y_threshold_sweeps() -> None:
    cases = [
        ("2024-07-01", "2026-06-29", 1, 7, False),
        ("2024-07-01", "2026-06-30", 2, 14, True),
        ("2021-07-01", "2026-06-29", 4, 14, True),
        ("2021-07-01", "2026-06-30", 5, 28, True),
    ]
    for comm_dt, term_dt, want_years, want_days, want_elig in cases:
        res = execute_tool(
            TOOL,
            _base_payload(
                commencement_date=comm_dt,
                termination_date=term_dt,
                hk_pre_transition_monthly_wage_cents=2250000,
            ),
        )
        assert res["complete_service_years"] == want_years
        assert res["sg"]["required_notice_days"] == want_days
        assert res["sg"]["retrenchment_eligible"] is want_elig


def test_uk_age_22_and_41_boundaries() -> None:
    # 2y service: [2024-06-01, 2026-06-01).
    # Year starts: 2025-06-01 and 2024-06-01.
    # DOB 2003-06-01 -> ages 21 (under 22) and 22 (22..40) => 1 + 2 = 3 half-weeks.
    # DOB 2003-06-02 -> ages 20 and 21 (both under 22) => 1 + 1 = 2 half-weeks.
    r22 = execute_tool(TOOL, _base_payload(commencement_date="2024-06-01", termination_date="2026-05-31", employee_dob="2003-06-01", hk_pre_transition_monthly_wage_cents=2250000))
    r21 = execute_tool(TOOL, _base_payload(commencement_date="2024-06-01", termination_date="2026-05-31", employee_dob="2003-06-02", hk_pre_transition_monthly_wage_cents=2250000))
    assert (r22["uk"]["years_under_22"], r22["uk"]["years_22_to_40"], r22["uk"]["total_half_weeks"]) == (1, 1, 3)
    assert (r21["uk"]["years_under_22"], r21["uk"]["years_22_to_40"], r21["uk"]["total_half_weeks"]) == (2, 0, 2)

    # DOB 1984-06-01 -> ages 40 (22..40) and 41 (41+) => 2 + 3 = 5 half-weeks.
    # DOB 1984-06-02 -> ages 39 and 40 (both 22..40) => 2 + 2 = 4 half-weeks.
    r41 = execute_tool(TOOL, _base_payload(commencement_date="2024-06-01", termination_date="2026-05-31", employee_dob="1984-06-01", hk_pre_transition_monthly_wage_cents=2250000))
    r40 = execute_tool(TOOL, _base_payload(commencement_date="2024-06-01", termination_date="2026-05-31", employee_dob="1984-06-02", hk_pre_transition_monthly_wage_cents=2250000))
    assert (r41["uk"]["years_22_to_40"], r41["uk"]["years_41_plus"], r41["uk"]["total_half_weeks"]) == (1, 1, 5)
    assert (r40["uk"]["years_22_to_40"], r40["uk"]["years_41_plus"], r40["uk"]["total_half_weeks"]) == (2, 0, 4)

    # Family Law Reform Act 1969 s. 9: Feb 29 DOB attains age 22 on Mar 1 in non-leap years (2022-02-28 is still age 21).
    feb29 = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2022-02-28",
            termination_date="2024-02-27",
            employee_dob="2000-02-29",
            hk_pre_transition_monthly_wage_cents=2250000,
        ),
    )
    assert (feb29["uk"]["years_under_22"], feb29["uk"]["years_22_to_40"], feb29["uk"]["total_half_weeks"]) == (1, 1, 3)

    # Leap-year Feb 28 termination (term_end_excl = 2024-02-29): backwards year starts must be Mar 1 in non-leap years.
    for dob, want_bands, want_pay in [
        ("1982-03-01", (0, 1, 1, 5), 150000),
        ("2001-03-01", (1, 1, 0, 3), 90000),
        ("2000-02-29", (0, 2, 0, 4), 120000),
    ]:
        ly = execute_tool(
            TOOL,
            _base_payload(
                commencement_date="2021-03-01",
                termination_date="2024-02-28",
                employee_dob=dob,
                uk_weekly_pay_pence=60000,
            ),
        )
        got = (ly["uk"]["years_under_22"], ly["uk"]["years_22_to_40"], ly["uk"]["years_41_plus"], ly["uk"]["total_half_weeks"])
        assert got == want_bands, (dob, got, want_bands)
        assert ly["uk"]["statutory_redundancy_pay_pence"] == want_pay, (dob, ly)

    # Non-leap Feb 28 termination (term_end_excl = 2026-03-01) preserves Mar 1 across leap year 2024.
    nly = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2023-03-01",
            termination_date="2026-02-28",
            employee_dob="1983-03-01",
            uk_weekly_pay_pence=60000,
            hk_pre_transition_monthly_wage_cents=2250000,
        ),
    )
    assert (nly["uk"]["years_22_to_40"], nly["uk"]["years_41_plus"], nly["uk"]["total_half_weeks"]) == (1, 2, 8)

    # MAX_AGE_YEARS=120 boundary: age exactly 120 on termination_date is accepted.
    age120 = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2018-01-01",
            termination_date="2020-12-31",
            employee_dob="1900-01-01",
        ),
    )
    assert age120["ok"] is True


def test_hk_agreed_zero_days_and_ineligibility_gating() -> None:
    res = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2020-01-01",
            termination_date="2026-06-30",
            dismissal_reason="dismissal_other",
            hk_payment_type="lsp",
            hk_pre_transition_monthly_wage_cents=2250000,
            agreed_notice_length=0,
            agreed_notice_unit="days",
        ),
    )
    assert res["hk"]["notice"]["required_notice_length"] == 7
    assert res["hk"]["notice"]["notice_basis"] == "statutory_minimum"
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert res["comparison"]["redundancy_eligibility"]["hk_redundancy_eligible"] is False
    assert res["comparison"]["redundancy_eligibility"]["hk_lsp_eligible"] is True

    inelig = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2024-01-01",
            termination_date="2025-04-01",
            dismissal_reason="redundancy",
            hk_payment_type="sp",
            hk_employer_mandatory_mpf_cents=3000000,
            hk_employer_voluntary_mpf_or_gratuity_cents=500000,
        ),
    )
    assert inelig["hk"]["severance_lsp"]["payment_eligible"] is False
    assert inelig["hk"]["severance_lsp"]["total_sp_lsp_cents"] == 0
    assert inelig["hk"]["severance_lsp"]["pre_transition_cents"] == 0
    assert inelig["hk"]["severance_lsp"]["post_transition_cents"] == 0
    assert inelig["hk"]["severance_lsp"]["ermc_offset_cents"] == 0
    assert inelig["hk"]["severance_lsp"]["ervc_offset_cents"] == 0
    assert inelig["hk"]["severance_lsp"]["ermc_retained_by_employee_cents"] == 3000000
    assert inelig["hk"]["severance_lsp"]["net_employer_cash_payable_cents"] == 0
    assert inelig["hk"]["severance_lsp"]["cap_390k_applied"] is False
    assert "stale_weight_warning" not in inelig["hk"]["severance_lsp"]
    assert inelig["hk"]["severance_lsp"]["formula_total_sp_lsp_cents"] > 0
    assert "qualifying_service_note" in inelig["hk"]["severance_lsp"]

    # Cap. 57 s. 31R(1)(a)(i): LSP is ineligible on redundancy, while comparison still reports HK redundancy eligibility.
    lsp_red = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2020-01-01",
            termination_date="2026-06-30",
            dismissal_reason="redundancy",
            hk_payment_type="lsp",
            hk_pre_transition_monthly_wage_cents=2250000,
            hk_employer_mandatory_mpf_cents=3000000,
        ),
    )
    assert lsp_red["comparison"]["redundancy_eligibility"]["hk_redundancy_eligible"] is True
    assert lsp_red["comparison"]["redundancy_eligibility"]["hk_lsp_eligible"] is False
    assert lsp_red["hk"]["severance_lsp"]["payment_eligible"] is False
    assert lsp_red["hk"]["severance_lsp"]["total_sp_lsp_cents"] == 0
    assert lsp_red["hk"]["severance_lsp"]["ermc_offset_cents"] == 0
    assert lsp_red["hk"]["severance_lsp"]["ermc_retained_by_employee_cents"] == 3000000
    assert lsp_red["hk"]["severance_lsp"]["net_employer_cash_payable_cents"] == 0
    assert "eligibility_note" in lsp_red["hk"]["severance_lsp"]

    # 3y dismissal_other with default hk_payment_type="sp" must NOT claim hk_lsp_eligible (requires >= 5y).
    d3y = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2023-01-01",
            termination_date="2026-06-30",
            dismissal_reason="dismissal_other",
            hk_payment_type="sp",
            hk_pre_transition_monthly_wage_cents=2250000,
        ),
    )
    assert d3y["comparison"]["redundancy_eligibility"]["hk_redundancy_eligible"] is False
    assert d3y["comparison"]["redundancy_eligibility"]["hk_lsp_eligible"] is False
    assert d3y["hk"]["severance_lsp"]["payment_eligible"] is False
    assert "eligibility_note" in d3y["hk"]["severance_lsp"]

    # Non-continuous contract is ineligible for HK SP/LSP under Cap. 57 ss. 31B(1)/31R(1).
    non_cont = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2020-01-01",
            termination_date="2026-06-30",
            has_continuous_contract=False,
            dismissal_reason="redundancy",
            hk_payment_type="sp",
            hk_pre_transition_monthly_wage_cents=2250000,
        ),
    )
    assert non_cont["comparison"]["redundancy_eligibility"]["hk_redundancy_eligible"] is False
    assert non_cont["comparison"]["redundancy_eligibility"]["hk_lsp_eligible"] is False
    assert non_cont["hk"]["severance_lsp"]["payment_eligible"] is False
    assert non_cont["hk"]["severance_lsp"]["total_sp_lsp_cents"] == 0
    assert "eligibility_note" in non_cont["hk"]["severance_lsp"]


def test_probation_cross_boundary_and_2024_holiday_coverage() -> None:
    prob = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2026-06-01",
            notice_date="2026-06-20",
            termination_date="2026-07-05",
            on_probation=True,
        ),
    )
    assert prob["verification_tier"] == "tier1_official_vectors"
    assert prob["lean_theorems"] == []
    assert prob["hk"]["notice"]["required_notice_length"] == 7
    assert prob["hk"]["notice"]["verification_tier"] == "tier1_official_vectors"

    hol = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2024-01-01",
            notice_date="2024-03-01",
            termination_date="2024-03-15",
            on_probation=True,
        ),
    )
    assert hol["verification_tier"] == "tier1_official_vectors"
    assert hol["lean_theorems"] == []
    assert hol["schedule_coverage_complete"] is True
    assert hol["holiday_coverage_complete"] is False
    assert "holiday_coverage_warning" in hol
    assert "stale_weight_warning" in hol
    assert hol["hk"]["notice"]["holiday_coverage_complete"] is False

    # UK ERA 1996 s. 145(5) immediate-dismissal notice-extension caveat.
    ext_s145 = execute_tool(
        TOOL,
        _base_payload(
            commencement_date="2024-04-05",
            termination_date="2026-04-01",
            hk_pre_transition_monthly_wage_cents=2250000,
        ),
    )
    assert ext_s145["uk"]["redundancy_eligible"] is False
    assert "s. 145(5)" in ext_s145["uk"]["relevant_date_note"]


def test_http_422_validation_errors() -> None:
    RATE_LIMITER.configure(limit_rpm=500)
    client = TestClient(app)
    try:
        ok_resp = client.post(f"/v1/eval/{TOOL}", json=_base_payload())
        assert ok_resp.status_code == 200, ok_resp.text
        bad_payloads = [
            (_base_payload(commencement_date=" 2025-05-01"), "commencement_date"),
            (_base_payload(termination_date="2026-6-30"), "2026-6-30"),
            (_base_payload(employee_dob="2026-01-01"), "employee_dob"),
            (_base_payload(notice_date="2027-01-01"), "commencement_date"),
            (_base_payload(notice_date="2007-07-12", commencement_date="2007-01-01"), "2007-07-13"),
            (_base_payload(sg_contractual_notice_days=30), "sg_contractual_notice_days"),
            (_base_payload(sg_has_contractual_notice=True), "sg_contractual_notice_days"),
            (_base_payload(agreed_notice_length=30), "agreed_notice"),
            (_base_payload(agreed_notice_length=0, agreed_notice_unit="weeks"), "agreed_notice_length"),
            (_base_payload(agreed_notice_length=0, agreed_notice_unit="months"), "agreed_notice_length"),
            (_base_payload(agreed_notice_length=105, agreed_notice_unit="weeks"), "agreed_notice_length"),
            (_base_payload(agreed_notice_length=25, agreed_notice_unit="months"), "agreed_notice_length"),
            (_base_payload(uk_weekly_pay_pence=-1), "uk_weekly_pay_pence"),
            (_base_payload(uk_weekly_pay_pence=True), "uk_weekly_pay_pence"),
            (_base_payload(uk_weekly_pay_pence=1.5), "uk_weekly_pay_pence"),
            (_base_payload(uk_weekly_pay_pence=None), "null"),
            (_base_payload(terminating_party="employee", dismissal_reason="redundancy"), "resignation"),
            (_base_payload(terminating_party="employer", dismissal_reason="resignation"), "resignation"),
            (_base_payload(employee_dob="1899-12-31"), "1900..2100"),
            (_base_payload(termination_date="9999-12-31"), "1900..2100"),
            (_base_payload(commencement_date="2022-01-01", hk_scheme_contributions_payable=False, hk_employer_mandatory_mpf_cents=100), "employer_mandatory_mpf_cents"),
            (_base_payload(commencement_date="2022-01-01", hk_scheme_contributions_payable=False, hk_pre_transition_monthly_wage_cents=1000000), "pre_transition_monthly_wage_cents"),
            (_base_payload(commencement_date="2018-01-01", termination_date="2021-01-01", employee_dob="1900-01-01"), "120"),
            (_base_payload(commencement_date="2025-04-30", termination_date="2025-05-01"), "pre_transition_monthly_wage_cents"),
            (_base_payload(unknown_field=123), "unknown_field"),
        ]
        for payload, substr in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload!r}, got {resp.status_code}: {resp.text}"
            detail = str(resp.json().get("detail", ""))
            assert substr in detail, (payload, substr, detail)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
