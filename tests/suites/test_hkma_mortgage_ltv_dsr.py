"""Tier 2 boundary sweeps, MIP notch cliffs, DSR cross-multiplication tests, and HTTP 422 checks for HKMA LTV/DSR (?packs=statutes)."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.hkma_mortgage_ltv_dsr import PROPERTY_TYPES, eval_hk_mortgage_ltv_dsr


def test_hkma_mortgage_statutes_pack_discovery() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        stat_resp = client.post(
            "/mcp?packs=statutes",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert stat_resp.status_code == 200
        stat_names = {t["name"] for t in stat_resp.json()["result"]["tools"]}
        assert "hk_mortgage_ltv_dsr_eval" in stat_names

        sec_resp = client.post(
            "/mcp?packs=securities",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert sec_resp.status_code == 200
        sec_names = {t["name"] for t in sec_resp.json()["result"]["tools"]}
        assert "hk_mortgage_ltv_dsr_eval" not in sec_names

        manifest_stat = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert "hk_mortgage_ltv_dsr_eval" in manifest_stat["tools"]
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_2024_10_15_vs_2024_10_16_date_cliff_and_2024_02_28_floor() -> None:
    # 1. Luxury non-self-use residential with 1 existing mortgage:
    #    2024-10-15 -> 50% LTV (60% non-self - 10% multi-mortgage), 40% DSR, haircut=True
    #    2024-10-16 -> 70% LTV, 50% DSR, haircut=False
    base_args = {
        "property_type": "residential_completed",
        "property_value_cents": 4_000_000_000,
        "requested_loan_cents": 2_800_000_000,
        "is_self_occupied": False,
        "existing_or_guaranteed_mortgages_count": 1,
        "gross_monthly_income_cents": 30_000_000,
        "new_mortgage_monthly_payment_cents": 12_000_000,
        "other_monthly_debt_service_cents": 3_000_000,
    }
    pre = execute_tool("hk_mortgage_ltv_dsr_eval", {**base_args, "application_date": "2024-10-15"})
    assert pre["regime_applied"] == "2024-02-28_to_2024-10-15_tiered"
    assert pre["stress_test_200bps_required"] is False
    assert pre["multiple_mortgage_haircut_applied"] is True
    assert pre["base_bank_max_ltv_bps"] == 5000
    assert pre["max_loan_cents"] == 2_000_000_000
    assert pre["ltv_pass"] is False
    assert pre["max_dsr_bps"] == 4000
    assert pre["actual_dsr_bps_floor"] == 5000
    assert pre["dsr_pass"] is False
    assert pre["eligible"] is False

    post = execute_tool("hk_mortgage_ltv_dsr_eval", {**base_args, "application_date": "2024-10-16"})
    assert post["regime_applied"] == "2024-10-16_uniform_70_50"
    assert post["stress_test_200bps_required"] is False
    assert post["multiple_mortgage_haircut_applied"] is False
    assert post["base_bank_max_ltv_bps"] == 7000
    assert post["max_loan_cents"] == 2_800_000_000
    assert post["ltv_pass"] is True
    assert post["max_dsr_bps"] == 5000
    assert post["dsr_pass"] is True
    assert post["eligible"] is True

    # 2. Pre-uniform self-occupied residential HK$30M / HK$35M transitionalHK$21M band & 2024-02-28 start
    feb28 = execute_tool(
        "hk_mortgage_ltv_dsr_eval",
        {
            "application_date": "2024-02-28",
            "property_type": "residential_uncompleted",
            "property_value_cents": 3_000_000_000,
            "requested_loan_cents": 2_100_000_000,
            "is_self_occupied": True,
            "gross_monthly_income_cents": 20_000_000,
            "new_mortgage_monthly_payment_cents": 10_000_000,
        },
    )
    assert feb28["max_loan_cents"] == 2_100_000_000
    assert feb28["base_bank_max_ltv_bps"] == 7000
    assert feb28["eligible"] is True

    for val_cents, expected_loan, expected_bps in (
        (3_000_000_000, 2_100_000_000, 7000),
        (3_000_000_001, 2_100_000_000, 6999),
        (3_500_000_000, 2_100_000_000, 6000),
        (3_500_000_001, 2_100_000_000, 6000),
        (3_500_000_100, 2_100_000_060, 6000),
    ):
        r = execute_tool(
            "hk_mortgage_ltv_dsr_eval",
            {
                "application_date": "2024-10-15",
                "property_type": "residential_completed",
                "property_value_cents": val_cents,
                "requested_loan_cents": expected_loan,
                "is_self_occupied": True,
                "gross_monthly_income_cents": 25_000_000,
                "new_mortgage_monthly_payment_cents": 10_000_000,
            },
        )
        assert r["max_loan_cents"] == expected_loan
        assert r["base_bank_max_ltv_bps"] == expected_bps
        assert r["eligible"] is True

    # 3. Net-worth assessment cliff across 2024-10-15 (60%, or 50% with multi-mortgage) -> 2024-10-16 (70%)
    nw_pre = execute_tool(
        "hk_mortgage_ltv_dsr_eval",
        {
            "application_date": "2024-10-15",
            "property_type": "industrial",
            "property_value_cents": 2_000_000_000,
            "requested_loan_cents": 1_200_000_000,
            "is_self_occupied": False,
            "assessment_basis": "net_worth",
        },
    )
    assert nw_pre["base_bank_max_ltv_bps"] == 6000
    assert nw_pre["max_loan_cents"] == 1_200_000_000
    assert nw_pre["max_dsr_bps"] is None
    assert nw_pre["actual_dsr_bps_floor"] is None
    assert nw_pre["dsr_pass"] is True
    assert nw_pre["eligible"] is True

    nw_post = execute_tool(
        "hk_mortgage_ltv_dsr_eval",
        {
            "application_date": "2024-10-16",
            "property_type": "industrial",
            "property_value_cents": 2_000_000_000,
            "requested_loan_cents": 1_400_000_000,
            "is_self_occupied": False,
            "assessment_basis": "net_worth",
            "existing_or_guaranteed_mortgages_count": 3,
        },
    )
    assert nw_post["base_bank_max_ltv_bps"] == 7000
    assert nw_post["max_loan_cents"] == 1_400_000_000
    assert nw_post["multiple_mortgage_haircut_applied"] is False
    assert nw_post["eligible"] is True


def test_hkmc_mip_cent_level_cliffs_and_monotonicity() -> None:
    # First-time salaried HK owner across HK$10M, HK$11.25M, HK$15M, HK$17.14285715M, HK$17.15M
    first_timer_cases = [
        # (property_value_cents, expected_tier, expected_notch, expected_max_loan)
        (999_999_999, "mip_90pct", False, 899_999_999),
        (1_000_000_000, "mip_90pct", False, 900_000_000),
        (1_000_000_001, "mip_9m_notch", True, 900_000_000),
        (1_124_999_999, "mip_9m_notch", True, 900_000_000),
        (1_125_000_000, "mip_9m_notch", True, 900_000_000),
        (1_125_000_001, "mip_80pct", False, 900_000_000),
        (1_499_999_999, "mip_80pct", False, 1_199_999_999),
        (1_500_000_000, "mip_80pct", False, 1_200_000_000),
        (1_500_000_001, "mip_12m_notch", True, 1_200_000_000),
        (1_714_285_714, "mip_12m_notch", True, 1_200_000_000),
        (1_714_285_715, "mip_12m_notch", True, 1_200_000_000),
        (1_714_285_716, "mip_12m_notch", True, 1_200_000_001),
        (1_714_999_999, "mip_12m_notch", True, 1_200_499_999),
        (1_715_000_000, "mip_12m_notch", True, 1_200_500_000),
        (1_715_000_001, "none", False, 1_200_500_000),
    ]
    prev_loan = 0
    for val_cents, exp_tier, exp_notch, exp_loan in first_timer_cases:
        res = execute_tool(
            "hk_mortgage_ltv_dsr_eval",
            {
                "application_date": "2026-12-17",
                "property_type": "residential_completed",
                "property_value_cents": val_cents,
                "requested_loan_cents": exp_loan,
                "is_self_occupied": True,
                "is_mip_requested": True,
                "is_first_time_hk_owner": True,
                "has_regular_salaried_income": True,
                "gross_monthly_income_cents": 20_000_000,
                "new_mortgage_monthly_payment_cents": 5_000_000,
            },
        )
        assert res["mip_tier_applied"] == exp_tier, f"val={val_cents}: {res}"
        assert res["mip_notch_cap_applied"] is exp_notch, f"val={val_cents}: {res}"
        assert res["max_loan_cents"] == exp_loan, f"val={val_cents}: {res}"
        assert res["ltv_pass"] is True
        assert res["max_loan_cents"] >= prev_loan
        prev_loan = res["max_loan_cents"]

        # +1 cent requested loan must fail LTV
        over = execute_tool(
            "hk_mortgage_ltv_dsr_eval",
            {
                "application_date": "2026-12-17",
                "property_type": "residential_completed",
                "property_value_cents": val_cents,
                "requested_loan_cents": exp_loan + 1,
                "is_self_occupied": True,
                "is_mip_requested": True,
                "is_first_time_hk_owner": True,
                "has_regular_salaried_income": True,
                "gross_monthly_income_cents": 20_000_000,
                "new_mortgage_monthly_payment_cents": 5_000_000,
            },
        )
        assert over["ltv_pass"] is False
        assert over["eligible"] is False

    # First-timer WITHOUT regular salaried income gets 80% MIP, not 90%
    non_salaried = execute_tool(
        "hk_mortgage_ltv_dsr_eval",
        {
            "application_date": "2026-12-17",
            "property_type": "residential_completed",
            "property_value_cents": 1_000_000_000,
            "requested_loan_cents": 850_000_000,
            "is_self_occupied": True,
            "is_mip_requested": True,
            "is_first_time_hk_owner": True,
            "has_regular_salaried_income": False,
            "gross_monthly_income_cents": 15_000_000,
            "new_mortgage_monthly_payment_cents": 4_000_000,
        },
    )
    assert non_salaried["mip_tier_applied"] == "mip_80pct"
    assert non_salaried["max_loan_cents"] == 800_000_000
    assert non_salaried["ltv_pass"] is False

    # Uncompleted residential, non-self-occupied, or net-worth cannot claim MIP high-LTV overlay
    for bad_mip_kwargs in (
        {"property_type": "residential_uncompleted", "is_self_occupied": True, "assessment_basis": "income_dsr"},
        {"property_type": "residential_completed", "is_self_occupied": False, "assessment_basis": "income_dsr"},
        {"property_type": "residential_completed", "is_self_occupied": True, "assessment_basis": "net_worth"},
    ):
        r_no_mip = execute_tool(
            "hk_mortgage_ltv_dsr_eval",
            {
                "application_date": "2026-12-17",
                "property_value_cents": 1_000_000_000,
                "requested_loan_cents": 700_000_000,
                "is_mip_requested": True,
                "is_first_time_hk_owner": True,
                "has_regular_salaried_income": True,
                "gross_monthly_income_cents": 15_000_000,
                "new_mortgage_monthly_payment_cents": 3_000_000,
                **bad_mip_kwargs,
            },
        )
        assert r_no_mip["mip_tier_applied"] == "none"
        assert r_no_mip["max_loan_cents"] == 700_000_000

    # Existing or guaranteed mortgage (>= 1) bars ALL high-LTV (>70%) MIP tiers (90%, 9M notch, 80%, 12M notch)
    for val_cents in (900_000_000, 1_080_000_000, 1_400_000_000, 1_600_000_000):
        r_multi_mort = execute_tool(
            "hk_mortgage_ltv_dsr_eval",
            {
                "application_date": "2026-12-17",
                "property_type": "residential_completed",
                "property_value_cents": val_cents,
                "requested_loan_cents": (val_cents * 7000) // 10_000,
                "is_self_occupied": True,
                "is_mip_requested": True,
                "is_first_time_hk_owner": False,
                "has_regular_salaried_income": True,
                "existing_or_guaranteed_mortgages_count": 1,
                "gross_monthly_income_cents": 20_000_000,
                "new_mortgage_monthly_payment_cents": 5_000_000,
            },
        )
        assert r_multi_mort["mip_tier_applied"] == "none"
        assert r_multi_mort["mip_notch_cap_applied"] is False
        assert r_multi_mort["max_loan_cents"] == (val_cents * 7000) // 10_000


def test_exact_dsr_cross_multiplication_and_tenor_cliffs() -> None:
    # Income = HK$100,000.00 (10_000_000 cents). Exact 50.00% = 5_000_000 cents.
    # At 5_000_001 cents (+1 cent), actual_dsr_bps_floor is STILL 5000, but cross-multiplied dsr_pass MUST be False!
    for debt_cents, exp_floor_bps, exp_pass in (
        (4_999_999, 4999, True),
        (5_000_000, 5000, True),
        (5_000_001, 5000, False),
    ):
        r = execute_tool(
            "hk_mortgage_ltv_dsr_eval",
            {
                "application_date": "2026-12-17",
                "property_type": "residential_completed",
                "property_value_cents": 1_000_000_000,
                "requested_loan_cents": 700_000_000,
                "is_self_occupied": True,
                "gross_monthly_income_cents": 10_000_000,
                "new_mortgage_monthly_payment_cents": debt_cents - 1_000_000,
                "other_monthly_debt_service_cents": 1_000_000,
            },
        )
        assert r["actual_dsr_bps_floor"] == exp_floor_bps
        assert r["dsr_pass"] is exp_pass
        assert r["eligible"] is exp_pass

    # Tenor caps: 180 months for standalone_car_park, 360 months for all other property types
    for ptype in PROPERTY_TYPES:
        cap = 180 if ptype == "standalone_car_park" else 360
        for tenor, exp_tenor_ok in ((cap - 1, True), (cap, True), (cap + 1, False)):
            r_ten = execute_tool(
                "hk_mortgage_ltv_dsr_eval",
                {
                    "application_date": "2026-12-17",
                    "property_type": ptype,
                    "property_value_cents": 500_000_000,
                    "requested_loan_cents": 350_000_000,
                    "requested_tenor_months": tenor,
                    "is_self_occupied": False,
                    "gross_monthly_income_cents": 10_000_000,
                    "new_mortgage_monthly_payment_cents": 2_000_000,
                },
            )
            assert r_ten["max_tenor_months"] == cap
            assert r_ten["tenor_pass"] is exp_tenor_ok
            assert r_ten["eligible"] is exp_tenor_ok


def test_hkma_mortgage_rest_422_and_direct_python_validation() -> None:
    # Direct Python call rejects bool for int and pre-2024-02-28 dates
    with pytest.raises(ValueError, match="2024-02-28"):
        eval_hk_mortgage_ltv_dsr(
            application_date="2024-02-27",
            property_type="residential_completed",
            property_value_cents=1_000_000_000,
            requested_loan_cents=700_000_000,
            is_self_occupied=True,
            gross_monthly_income_cents=10_000_000,
        )
    with pytest.raises(ValueError, match="integer"):
        eval_hk_mortgage_ltv_dsr(
            application_date="2026-12-17",
            property_type="residential_completed",
            property_value_cents=True,  # type: ignore[arg-type]
            requested_loan_cents=0,
            is_self_occupied=True,
            gross_monthly_income_cents=10_000_000,
        )
    with pytest.raises(ValueError):
        eval_hk_mortgage_ltv_dsr(
            application_date=dt.datetime(2026, 12, 17, 9, 30),
            property_type="residential_completed",
            property_value_cents=1_000_000_000,
            requested_loan_cents=700_000_000,
            is_self_occupied=True,
            gross_monthly_income_cents=10_000_000,
        )

    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        base = {
            "application_date": "2026-12-17",
            "property_type": "residential_completed",
            "property_value_cents": 1_000_000_000,
            "requested_loan_cents": 700_000_000,
            "requested_tenor_months": 360,
            "is_self_occupied": True,
            "assessment_basis": "income_dsr",
            "gross_monthly_income_cents": 10_000_000,
            "new_mortgage_monthly_payment_cents": 3_000_000,
        }
        bad_bodies = [
            {k: v for k, v in base.items() if k != "application_date"},
            {**base, "application_date": "2024-02-27"},
            {**base, "application_date": "not-a-date"},
            {**base, "property_type": "hotel"},
            {**base, "property_value_cents": 0},
            {**base, "property_value_cents": -100},
            {**base, "property_value_cents": True},
            {**base, "property_value_cents": 1000.5},
            {**base, "requested_loan_cents": -1},
            {**base, "requested_loan_cents": False},
            {**base, "requested_tenor_months": 0},
            {**base, "requested_tenor_months": True},
            {k: v for k, v in base.items() if k != "is_self_occupied"},
            {**base, "is_self_occupied": None},
            {**base, "is_self_occupied": "true"},
            {**base, "assessment_basis": "cash_only"},
            {**base, "assessment_basis": "income_dsr", "gross_monthly_income_cents": 0},
            {**base, "existing_or_guaranteed_mortgages_count": -1},
            {**base, "new_mortgage_monthly_payment_cents": -1},
            {**base, "other_monthly_debt_service_cents": -1},
        ]
        for bad in bad_bodies:
            resp = client.post("/v1/eval/hk_mortgage_ltv_dsr_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
