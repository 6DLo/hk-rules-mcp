"""Tier 2 boundary sweeps and HTTP 422 validation tests for Cap. 112 YoA 2025/26 transitional claims."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_cap112_transition_cutoffs_s64_deadlines_and_ufe_deferral() -> None:
    # Exact 2025-03-31 vs 2025-04-01 accrual cutoff
    pre = execute_tool(
        "hk_fund_2526_transition_eval",
        {
            "regime": "carried_interest",
            "year_of_assessment": "2025/26",
            "accrual_date": "2025-03-31",
            "return_filed": False,
            "assessment_issued": False,
            "evaluation_date": "2026-12-20",
            "hk_qualified_employees": 2,
            "hk_annual_opex_cents": 200_000_000,
        },
    )
    assert pre["pre_commencement_excluded"] is True
    assert pre["recommended_action"] == "ineligible_pre_2025_04_01_accrual"

    post = execute_tool(
        "hk_fund_2526_transition_eval",
        {
            "regime": "carried_interest",
            "year_of_assessment": "2025/26",
            "accrual_date": "2025-04-01",
            "return_filed": True,
            "assessment_issued": False,
            "evaluation_date": "2026-12-20",
            "hk_qualified_employees": 2,
            "hk_annual_opex_cents": 200_000_000,
        },
    )
    assert post["pre_commencement_excluded"] is False
    assert post["recommended_action"] == "amend_unassessed_return"

    # Past 1-month s.64(1) window routes to s.64 late / s.70A revision; Jan 31 clamps to Feb 28
    late = execute_tool(
        "hk_fund_2526_transition_eval",
        {
            "regime": "ufe",
            "year_of_assessment": "2026/27",
            "accrual_date": "2026-12-31",
            "return_filed": True,
            "assessment_issued": True,
            "assessment_notice_date": "2027-01-31",
            "evaluation_date": "2027-03-01",
        },
    )
    assert late["s64_objection_deadline_date"] == "2027-02-28"
    assert late["within_s64_objection_window"] is False
    assert late["recommended_action"] == "evaluate_s64_late_or_s70a_revision"

    # FIHV requires substance in 2025/26 (unlike UFR which defers to 2027/28)
    fihv_short = execute_tool(
        "hk_fund_2526_transition_eval",
        {
            "regime": "fihv",
            "year_of_assessment": "2025/26",
            "accrual_date": "2025-12-31",
            "return_filed": False,
            "assessment_issued": False,
            "evaluation_date": "2026-12-20",
            "hk_qualified_employees": 2,
            "hk_annual_opex_cents": 199_999_999,
        },
    )
    assert fihv_short["substance_enforced_for_yoa"] is True
    assert fihv_short["substance_satisfied"] is False
    assert fihv_short["recommended_action"] == "ineligible_substance_shortfall"

    # YoA 2025/26 calendar-year UFE and FIHV profits accrued in Jan-Mar 2025 are NOT excluded
    for non_carry_regime in ("ufe", "fihv"):
        jan_mar = execute_tool(
            "hk_fund_2526_transition_eval",
            {
                "regime": non_carry_regime,
                "year_of_assessment": "2025/26",
                "accrual_date": "2025-02-15",
                "return_filed": False,
                "assessment_issued": False,
                "evaluation_date": "2026-12-20",
                "hk_qualified_employees": 2,
                "hk_annual_opex_cents": 200_000_000,
            },
        )
        assert jan_mar["pre_commencement_excluded"] is False
        assert jan_mar["recommended_action"] == "file_return_under_enhanced_regime"


def test_cap112_transition_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad_body in (
            {
                "regime": "ufe",
                "year_of_assessment": "2025-26",
                "accrual_date": "2025-12-31",
                "return_filed": False,
                "assessment_issued": False,
                "evaluation_date": "2026-12-20",
            },
            {
                "regime": "ufe",
                "year_of_assessment": "2025/27",
                "accrual_date": "2025-12-31",
                "return_filed": False,
                "assessment_issued": False,
                "evaluation_date": "2026-12-20",
            },
            {
                "regime": "ufe",
                "year_of_assessment": "2025/26",
                "accrual_date": "2025-12-31",
                "return_filed": True,
                "assessment_issued": True,
                "evaluation_date": "2026-12-20",
            },
            {
                "regime": "ufe",
                "year_of_assessment": "2025/26",
                "accrual_date": "2025-12-31",
                "return_filed": False,
                "assessment_issued": True,
                "assessment_notice_date": "2026-12-01",
                "evaluation_date": "2026-12-20",
            },
            {
                "regime": "ufe",
                "year_of_assessment": "2025/26",
                "accrual_date": "2025-12-31",
                "return_filed": False,
                "assessment_issued": False,
                "evaluation_date": "2026-12-20",
                "hk_annual_opex_cents": 2000000.5,
            },
            {
                "regime": "ufe",
                "year_of_assessment": "2025/26",
                "accrual_date": "2025-12-31",
                "return_filed": None,
                "assessment_issued": False,
                "evaluation_date": "2026-12-20",
            },
            {
                "regime": "ufe",
                "year_of_assessment": "2025/26",
                "accrual_date": "2025-12-31",
                "return_filed": False,
                "assessment_issued": None,
                "evaluation_date": "2026-12-20",
            },
        ):
            resp = client.post("/v1/eval/hk_fund_2526_transition_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
