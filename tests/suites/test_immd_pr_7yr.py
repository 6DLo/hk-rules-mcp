"""Tier 2 boundary sweeps, Para. 2(b)/2(d) streak semantics, extension windows, and HTTP 422 validation."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_cap115_7yr_anniversary_cliff_2555_trap_feb29_and_gap_reset() -> None:
    # 7-year Gregorian anniversary cliff sweep: arrival 2019-11-01 -> anniv 2026-11-01
    # Note 2019-11-01 + 2555 days = 2026-10-30 (2 days short because of 2020 & 2024 leap days)
    for eval_dt, expected_elapsed, expected_done in (
        ("2026-10-30", 2555, False),
        ("2026-10-31", 2556, False),
        ("2026-11-01", 2557, True),
        ("2026-11-02", 2558, True),
    ):
        res = execute_tool(
            "hk_visa_eval",
            {
                "scheme": "pr_7yr",
                "residence_periods": [
                    {"start_date": "2019-11-01", "end_date": eval_dt, "stay_category": "talent_or_employment"}
                ],
                "evaluation_date": eval_dt,
            },
        )
        assert res["seven_year_anniversary_date"] == "2026-11-01"
        assert res["qualifying_calendar_days_elapsed"] == expected_elapsed
        assert res["has_completed_7_years"] is expected_done
        if expected_elapsed == 2555:
            assert "stale_weight_warning" in res

    # Feb 29 leap-day arrival (2020-02-29 -> 7-year anniversary 2027-02-28)
    feb29 = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "residence_periods": [
                {"start_date": "2020-02-29", "end_date": "2027-02-28", "stay_category": "qmas"}
            ],
            "evaluation_date": "2027-02-28",
        },
    )
    assert feb29["seven_year_anniversary_date"] == "2027-02-28"
    assert feb29["has_completed_7_years"] is True

    # Contiguous visa renewals merge; >1-day gap resets streak
    merged = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "residence_periods": [
                {"start_date": "2019-06-01", "end_date": "2021-05-31", "stay_category": "ttps"},
                {"start_date": "2021-06-01", "end_date": "2026-06-01", "stay_category": "ttps"},
            ],
            "evaluation_date": "2026-06-01",
        },
    )
    assert merged["qualifying_streak_start_date"] == "2019-06-01"
    assert merged["has_completed_7_years"] is True

    gap_reset = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "residence_periods": [
                {"start_date": "2019-06-01", "end_date": "2021-05-31", "stay_category": "ttps"},
                {"start_date": "2021-06-02", "end_date": "2026-06-01", "stay_category": "ttps"},
            ],
            "evaluation_date": "2026-06-01",
        },
    )
    assert gap_reset["qualifying_streak_start_date"] == "2021-06-02"
    assert gap_reset["seven_year_anniversary_date"] == "2028-06-02"
    assert gap_reset["has_completed_7_years"] is False


def test_cap115_para_2b_vs_2d_streak_semantics_and_s2_4_dedup() -> None:
    # Historical 7-year streak (2015-01-01..2022-01-01) followed by excluded visitor stay (2022-01-02..2026-12-13)
    periods = [
        {"start_date": "2015-01-01", "end_date": "2022-01-01", "stay_category": "qmas"},
        {"start_date": "2022-01-02", "end_date": "2025-06-30", "stay_category": "visitor"},
        # Overlapping excluded s.2(4) period to verify deduplicated merging
        {"start_date": "2025-01-01", "end_date": "2026-12-13", "stay_category": "visitor"},
    ]

    # Para. 2(d) (default, non-Chinese): 7-yr streak must immediately precede evaluation_date
    para_2d = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "paragraph_mode": "para_2d_non_chinese",
            "residence_periods": periods,
            "evaluation_date": "2026-12-13",
        },
    )
    assert para_2d["paragraph_mode"] == "para_2d_non_chinese"
    assert para_2d["has_completed_7_years"] is False
    # Merged excluded span 2022-01-02..2026-12-13 = 1807 days (364 + 365 + 366 + 365 + 347)
    assert para_2d["excluded_s2_4_days"] == 1807

    # Para. 2(b) (Chinese citizen): any continuous 7-yr streak up to evaluation_date qualifies
    para_2b = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "paragraph_mode": "para_2b_chinese_citizen",
            "residence_periods": periods,
            "evaluation_date": "2026-12-13",
        },
    )
    assert para_2b["paragraph_mode"] == "para_2b_chinese_citizen"
    assert para_2b["qualifying_streak_start_date"] == "2015-01-01"
    assert para_2b["seven_year_anniversary_date"] == "2022-01-01"
    assert para_2b["has_completed_7_years"] is True
    assert para_2b["excluded_s2_4_days"] == 1807

    # Para. 2(b) picks an earlier qualifying 7-yr streak even when followed by a newer shorter streak
    para_2b_two_streaks = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "paragraph_mode": "para_2b_chinese_citizen",
            "residence_periods": [
                {"start_date": "2012-01-01", "end_date": "2019-06-01", "stay_category": "employment"},
                {"start_date": "2024-01-01", "end_date": "2026-12-13", "stay_category": "qmas"},
            ],
            "evaluation_date": "2026-12-13",
        },
    )
    assert para_2b_two_streaks["qualifying_streak_start_date"] == "2012-01-01"
    assert para_2b_two_streaks["has_completed_7_years"] is True

    # Under Para. 2(d), an intervening gap before evaluation_date fails even with a prior 7-yr streak
    para_2d_two_streaks = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "paragraph_mode": "para_2d_non_chinese",
            "residence_periods": [
                {"start_date": "2012-01-01", "end_date": "2019-06-01", "stay_category": "employment"},
                {"start_date": "2024-01-01", "end_date": "2026-12-13", "stay_category": "qmas"},
            ],
            "evaluation_date": "2026-12-13",
        },
    )
    assert para_2d_two_streaks["qualifying_streak_start_date"] == "2024-01-01"
    assert para_2d_two_streaks["has_completed_7_years"] is False


def test_cap115_rop145_180d_cliff_and_absence_clamping() -> None:
    # 180d vs 181d ROP145 cliff (2024 is leap year: Jan 1 -> Jun 29 = 180d, Jan 1 -> Jun 30 = 181d)
    ab_180 = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "residence_periods": [
                {"start_date": "2020-01-01", "end_date": "2026-12-13", "stay_category": "qmas"}
            ],
            "absence_periods": [{"departure_date": "2024-01-01", "return_date": "2024-06-29"}],
            "evaluation_date": "2026-12-13",
        },
    )
    assert ab_180["max_single_absence_days"] == 180
    assert ab_180["absences_over_180d_count"] == 0
    assert ab_180["requires_absence_explanation_rop145"] is False

    ab_181 = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "residence_periods": [
                {"start_date": "2020-01-01", "end_date": "2026-12-13", "stay_category": "qmas"}
            ],
            "absence_periods": [{"departure_date": "2024-01-01", "return_date": "2024-06-30"}],
            "evaluation_date": "2026-12-13",
        },
    )
    assert ab_181["max_single_absence_days"] == 181
    assert ab_181["absences_over_180d_count"] == 1
    assert ab_181["requires_absence_explanation_rop145"] is True

    # Absence partially outside [streak_start, eval_dt] is clamped; future absence is ignored
    clamped = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "residence_periods": [
                {"start_date": "2023-01-01", "end_date": "2026-12-13", "stay_category": "gep"}
            ],
            "absence_periods": [
                {"departure_date": "2022-01-01", "return_date": "2023-01-11"},
                {"departure_date": "2026-12-10", "return_date": "2027-08-01"},
                {"departure_date": "2027-01-01", "return_date": "2027-09-01"},
            ],
            "evaluation_date": "2026-12-13",
        },
    )
    # 2023-01-01..2023-01-11 = 10 days; 2026-12-10..2026-12-13 = 3 days; 2027 ignored
    assert clamped["max_single_absence_days"] == 10
    assert clamped["requires_absence_explanation_rop145"] is False

    # When streak_start is None (only excluded s.2(4) stays), absence days must be 0
    no_streak = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "residence_periods": [
                {"start_date": "2020-01-01", "end_date": "2026-12-13", "stay_category": "foreign_domestic_helper"}
            ],
            "absence_periods": [{"departure_date": "2024-01-01", "return_date": "2024-08-01"}],
            "evaluation_date": "2026-12-13",
        },
    )
    assert no_streak["qualifying_streak_start_date"] is None
    assert no_streak["max_single_absence_days"] == 0
    assert no_streak["absences_over_180d_count"] == 0


def test_cap115_extension_window_3m_talent_vs_28d_nontalent_sweeps() -> None:
    # TTPS (talent scheme) post-2024-11-01 with month-end clamping: 2026-05-31 - 3m = 2026-02-28
    for eval_dt, expected_within in (
        ("2026-02-27", False),
        ("2026-02-28", True),
        ("2026-05-31", True),
        ("2026-06-01", False),
    ):
        res = execute_tool(
            "hk_visa_eval",
            {
                "scheme": "pr_7yr",
                "residence_periods": [
                    {"start_date": "2024-06-01", "end_date": eval_dt, "stay_category": "ttps"}
                ],
                "evaluation_date": eval_dt,
                "current_limit_of_stay_expiry": "2026-05-31",
            },
        )
        assert res["extension_window_open_date"] == "2026-02-28"
        assert res["extension_window_rule"] == "3_months_talent_post_2024_11_01"
        assert res["is_within_extension_window"] is expected_within

    # Non-talent category (student) uses 28-day window even post-2024-11-01: 2027-01-05 - 28d = 2026-12-08
    for eval_dt, expected_within in (
        ("2026-12-07", False),
        ("2026-12-08", True),
        ("2027-01-05", True),
        ("2027-01-06", False),
    ):
        res = execute_tool(
            "hk_visa_eval",
            {
                "scheme": "pr_7yr",
                "residence_periods": [
                    {"start_date": "2023-09-01", "end_date": eval_dt, "stay_category": "student"}
                ],
                "evaluation_date": eval_dt,
                "current_limit_of_stay_expiry": "2027-01-05",
            },
        )
        assert res["extension_window_open_date"] == "2026-12-08"
        assert res["extension_window_rule"] == "28_days_standard"
        assert res["is_within_extension_window"] is expected_within

    # Pre-2024-11-01 effective date uses 28-day window even for TTPS
    pre_policy = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "pr_7yr",
            "residence_periods": [
                {"start_date": "2023-01-01", "end_date": "2024-10-15", "stay_category": "ttps"}
            ],
            "evaluation_date": "2024-10-15",
            "current_limit_of_stay_expiry": "2024-11-10",
        },
    )
    assert pre_policy["extension_window_open_date"] == "2024-10-13"
    assert pre_policy["extension_window_rule"] == "28_days_standard"
    assert pre_policy["is_within_extension_window"] is True


def test_cap115_pr7yr_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        too_many_res = [
            {"start_date": "2020-01-01", "end_date": "2020-01-02", "stay_category": "ttps"}
        ] * 65
        too_many_abs = [
            {"departure_date": "2024-01-01", "return_date": "2024-01-02"}
        ] * 129
        for bad_body in (
            {"scheme": "pr_7yr", "evaluation_date": "2026-12-01"},
            {"scheme": "pr_7yr", "residence_periods": [], "evaluation_date": "2026-12-01"},
            {"scheme": "pr_7yr", "residence_periods": too_many_res, "evaluation_date": "2026-12-01"},
            {
                "scheme": "pr_7yr",
                "residence_periods": [
                    {"start_date": "2025-05-01", "end_date": "2025-01-01", "stay_category": "ttps"}
                ],
                "evaluation_date": "2026-12-01",
            },
            {
                "scheme": "pr_7yr",
                "residence_periods": [
                    {"start_date": "2025-01-01", "end_date": "2025-05-01", "stay_category": "tourist_unknown"}
                ],
                "evaluation_date": "2026-12-01",
            },
            {
                "scheme": "pr_7yr",
                "residence_periods": [
                    {"start_date": "2020-01-01", "end_date": "2026-12-01", "stay_category": "ttps"}
                ],
                "absence_periods": [{"departure_date": "2024-05-10", "return_date": "2024-05-01"}],
                "evaluation_date": "2026-12-01",
            },
            {
                "scheme": "pr_7yr",
                "residence_periods": [
                    {"start_date": "2020-01-01", "end_date": "2026-12-01", "stay_category": "ttps"}
                ],
                "absence_periods": too_many_abs,
                "evaluation_date": "2026-12-01",
            },
            {
                "scheme": "pr_7yr",
                "residence_periods": [
                    {"start_date": "2020-01-01", "end_date": "2026-12-01", "stay_category": "ttps"}
                ],
                "paragraph_mode": "para_2a_birth",
                "evaluation_date": "2026-12-01",
            },
        ):
            resp = client.post("/v1/eval/hk_visa_eval", json=bad_body)
            assert resp.status_code == 422, f"Expected 422 for {bad_body}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
