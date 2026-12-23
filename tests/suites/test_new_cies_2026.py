"""Tier 2 boundary sweeps, ?packs=statutes discovery, and HTTP 422 tests for New CIES (2024-2026)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.new_cies_2026 import eval_new_cies


def test_new_cies_statutes_pack_discovery_and_five_regime_date_cliffs() -> None:
    RATE_LIMITER.configure(limit_rpm=500)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        statutes_resp = client.post(
            "/mcp?packs=statutes",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert statutes_resp.status_code == 200
        statutes_names = {t["name"] for t in statutes_resp.json()["result"]["tools"]}
        assert "hk_new_cies_eval" in statutes_names

        funds_resp = client.post(
            "/mcp?packs=funds",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert funds_resp.status_code == 200
        funds_names = {t["name"] for t in funds_resp.json()["result"]["tools"]}
        assert "hk_new_cies_eval" not in funds_names

        manifest_statutes = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert "hk_new_cies_eval" in manifest_statutes["tools"]
        assert manifest_statutes["active_statutory_cutoffs"]["new_cies_fihv_zero_age"] == "2026-03-01"

        # Exact 5-regime boundary dates from 2024-03-01 onward
        regime_cliffs = [
            ("2024-03-01", "2024-03-01_launch", 24, False, None, 0, 1_000_000_000),
            ("2024-10-15", "2024-03-01_launch", 24, False, None, 0, 1_000_000_000),
            ("2024-10-16", "2024-10-16_res_50m", 24, False, 5_000_000_000, 1_000_000_000, 1_000_000_000),
            ("2025-02-28", "2024-10-16_res_50m", 24, False, 5_000_000_000, 1_000_000_000, 1_000_000_000),
            ("2025-03-01", "2025-03-01_6m_fihv", 6, True, 5_000_000_000, 1_000_000_000, 1_000_000_000),
            ("2025-09-16", "2025-03-01_6m_fihv", 6, True, 5_000_000_000, 1_000_000_000, 1_000_000_000),
            ("2025-09-17", "2025-09-17_res_30m_re_15m", 6, True, 3_000_000_000, 1_000_000_000, 1_500_000_000),
            ("2026-02-28", "2025-09-17_res_30m_re_15m", 6, True, 3_000_000_000, 1_000_000_000, 1_500_000_000),
            ("2026-03-01", "2026-03-01_fihv_zero_age", 6, True, 3_000_000_000, 1_000_000_000, 1_500_000_000),
            ("2026-12-17", "2026-03-01_fihv_zero_age", 6, True, 3_000_000_000, 1_000_000_000, 1_500_000_000),
        ]
        for (
            app_date,
            exp_regime,
            exp_months,
            exp_joint_admitted,
            exp_res_floor,
            exp_res_counted,
            exp_agg_re,
        ) in regime_cliffs:
            r = execute_tool(
                "hk_new_cies_eval",
                {
                    "application_date": app_date,
                    "own_net_assets_cents": 2_500_000_000,
                    "family_joint_personal_share_net_assets_cents": 500_000_000,
                    "net_assets_holding_months": exp_months,
                    "permissible_financial_assets_excl_cies_portfolio_cents": 2_700_000_000,
                    "cies_portfolio_cents": 300_000_000,
                    "residential_property_price_cents": 5_000_000_000,
                    "residential_mortgage_debt_cents": 3_000_000_000,
                    "non_residential_net_equity_cents": 2_000_000_000,
                },
            )
            assert r["ok"] is True
            assert r["rule_id"] == "investhk.new_cies.portfolio_gates"
            assert r["verification_tier"] == "tier3_lean4_proved"
            assert r["regime_applied"] == exp_regime
            assert r["required_net_asset_months"] == exp_months
            assert r["counted_net_assets_cents"] == (
                3_000_000_000 if exp_joint_admitted else 2_500_000_000
            )
            assert r["net_asset_gate_pass"] is exp_joint_admitted
            assert r["residential_price_floor_cents"] == exp_res_floor
            assert r["counted_residential_equity_cents"] == exp_res_counted
            assert r["counted_total_real_estate_cents"] == exp_agg_re
            assert r["fact_provenance"][0]["file"] == "facts/new_cies_2026.json"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_new_cies_net_assets_holding_months_and_3m_cies_lock_cliffs() -> None:
    # 24m holding cliff pre-2025-03-01 vs 6m holding cliff from 2025-03-01
    for app_date, fail_m, pass_m in (
        ("2025-02-28", 23, 24),
        ("2025-03-01", 5, 6),
    ):
        r_fail_m = execute_tool(
            "hk_new_cies_eval",
            {
                "application_date": app_date,
                "own_net_assets_cents": 3_000_000_000,
                "net_assets_holding_months": fail_m,
                "permissible_financial_assets_excl_cies_portfolio_cents": 2_700_000_000,
                "cies_portfolio_cents": 300_000_000,
            },
        )
        assert r_fail_m["net_asset_gate_pass"] is False
        assert r_fail_m["eligible"] is False

        r_pass_m = execute_tool(
            "hk_new_cies_eval",
            {
                "application_date": app_date,
                "own_net_assets_cents": 3_000_000_000,
                "net_assets_holding_months": pass_m,
                "permissible_financial_assets_excl_cies_portfolio_cents": 2_700_000_000,
                "cies_portfolio_cents": 300_000_000,
            },
        )
        assert r_pass_m["net_asset_gate_pass"] is True
        assert r_pass_m["eligible"] is True

    # Net-asset HK$30M +/- 1 cent cliff with family joint personal share
    for joint_cents, exp_pass in (
        (999_999_999, False),
        (1_000_000_000, True),
        (1_000_000_001, True),
    ):
        r = execute_tool(
            "hk_new_cies_eval",
            {
                "application_date": "2026-06-01",
                "own_net_assets_cents": 2_000_000_000,
                "family_joint_personal_share_net_assets_cents": joint_cents,
                "net_assets_holding_months": 6,
                "permissible_financial_assets_excl_cies_portfolio_cents": 2_700_000_000,
                "cies_portfolio_cents": 300_000_000,
            },
        )
        assert r["net_asset_gate_pass"] is exp_pass
        assert r["eligible"] is exp_pass

    # HK$3M CIES Portfolio lock +/- 1 cent cliff and HK$30M total investment +/- 1 cent cliff
    for fin_cents, cies_cents, exp_lock, exp_inv, exp_elig in (
        (2_700_000_001, 299_999_999, False, True, False),
        (2_699_999_999, 300_000_000, True, False, False),
        (2_700_000_000, 300_000_000, True, True, True),
    ):
        r = execute_tool(
            "hk_new_cies_eval",
            {
                "application_date": "2026-06-01",
                "own_net_assets_cents": 3_000_000_000,
                "net_assets_holding_months": 6,
                "permissible_financial_assets_excl_cies_portfolio_cents": fin_cents,
                "cies_portfolio_cents": cies_cents,
            },
        )
        assert r["cies_portfolio_3m_lock_pass"] is exp_lock
        assert r["investment_30m_gate_pass"] is exp_inv
        assert r["eligible"] is exp_elig


def test_new_cies_residential_price_floors_and_10m_15m_real_estate_subcaps() -> None:
    # Launch regime (2024-03-01..2024-10-15): residential completely excluded even at HK$80M, non-res capped at HK$10M
    r_launch = execute_tool(
        "hk_new_cies_eval",
        {
            "application_date": "2024-10-15",
            "own_net_assets_cents": 3_000_000_000,
            "net_assets_holding_months": 24,
            "permissible_financial_assets_excl_cies_portfolio_cents": 1_700_000_000,
            "cies_portfolio_cents": 300_000_000,
            "residential_property_price_cents": 8_000_000_000,
            "residential_mortgage_debt_cents": 0,
            "non_residential_net_equity_cents": 1_400_000_000,
        },
    )
    assert r_launch["counted_residential_equity_cents"] == 0
    assert r_launch["counted_non_residential_equity_cents"] == 1_000_000_000
    assert r_launch["counted_total_real_estate_cents"] == 1_000_000_000
    assert r_launch["total_counted_investment_cents"] == 3_000_000_000
    assert r_launch["eligible"] is True

    # HK$50M price floor +/- 1 cent cliff on 2025-09-16 (last day before HK$30M reduction)
    for price_cents, exp_res in (
        (4_999_999_999, 0),
        (5_000_000_000, 1_000_000_000),
    ):
        r_50m = execute_tool(
            "hk_new_cies_eval",
            {
                "application_date": "2025-09-16",
                "own_net_assets_cents": 3_000_000_000,
                "net_assets_holding_months": 6,
                "permissible_financial_assets_excl_cies_portfolio_cents": 1_700_000_000,
                "cies_portfolio_cents": 300_000_000,
                "residential_property_price_cents": price_cents,
                "residential_mortgage_debt_cents": 3_500_000_000,
            },
        )
        assert r_50m["counted_residential_equity_cents"] == exp_res
        assert r_50m["eligible"] is (exp_res == 1_000_000_000)

    # HK$30M price floor +/- 1 cent cliff on 2025-09-17 + underwater mortgage clamping + HK$10M res / HK$15M agg caps
    for price_cents, mortgage_cents, non_res_cents, exp_res, exp_non_res, exp_tot_re in (
        (2_999_999_999, 0, 1_600_000_000, 0, 1_500_000_000, 1_500_000_000),
        (3_000_000_000, 3_200_000_000, 1_600_000_000, 0, 1_500_000_000, 1_500_000_000),
        (3_000_000_000, 2_300_000_000, 1_000_000_000, 700_000_000, 800_000_000, 1_500_000_000),
        (3_500_000_000, 2_000_000_000, 900_000_000, 1_000_000_000, 500_000_000, 1_500_000_000),
        (3_500_000_000, 2_000_000_000, 300_000_000, 1_000_000_000, 300_000_000, 1_300_000_000),
    ):
        r_re = execute_tool(
            "hk_new_cies_eval",
            {
                "application_date": "2025-09-17",
                "own_net_assets_cents": 3_500_000_000,
                "net_assets_holding_months": 6,
                "permissible_financial_assets_excl_cies_portfolio_cents": 1_500_000_000,
                "cies_portfolio_cents": 300_000_000,
                "residential_property_price_cents": price_cents,
                "residential_mortgage_debt_cents": mortgage_cents,
                "non_residential_net_equity_cents": non_res_cents,
            },
        )
        assert r_re["counted_residential_equity_cents"] == exp_res
        assert r_re["counted_non_residential_equity_cents"] == exp_non_res
        assert r_re["counted_total_real_estate_cents"] == exp_tot_re


def test_new_cies_fihv_holding_company_gates_and_2026_03_01_zero_age_cliff() -> None:
    base_fihv = {
        "own_net_assets_cents": 3_500_000_000,
        "net_assets_holding_months": 24,
        "permissible_financial_assets_excl_cies_portfolio_cents": 2_700_000_000,
        "cies_portfolio_cents": 300_000_000,
        "holding_mode": "fihv_holding_company",
        "fihv_wholly_owned_by_applicant": True,
        "fihv_incorporation_months": 12,
        "fihv_hk_full_time_employees": 2,
        "fihv_annual_hk_opex_cents": 200_000_000,
    }

    # Pre-2025-03-01: FIHV holding company route not permitted
    for pre_date in ("2024-06-01", "2025-02-28"):
        r_pre = execute_tool("hk_new_cies_eval", {**base_fihv, "application_date": pre_date})
        assert r_pre["holding_vehicle_pass"] is False
        assert r_pre["holding_vehicle_failure_reason"] == "fihv_not_permitted_before_2025_03_01"
        assert r_pre["eligible"] is False

    # 2026-02-28 vs 2026-03-01 FIHV incorporation-age cliff (0 and 5 months fail on 2026-02-28, pass on 2026-03-01)
    for inc_months in (0, 5):
        r_feb28 = execute_tool(
            "hk_new_cies_eval",
            {**base_fihv, "application_date": "2026-02-28", "fihv_incorporation_months": inc_months},
        )
        assert r_feb28["regime_applied"] == "2025-09-17_res_30m_re_15m"
        assert r_feb28["holding_vehicle_pass"] is False
        assert r_feb28["holding_vehicle_failure_reason"] == "fihv_incorporation_under_6_months"
        assert r_feb28["eligible"] is False

        r_mar01 = execute_tool(
            "hk_new_cies_eval",
            {**base_fihv, "application_date": "2026-03-01", "fihv_incorporation_months": inc_months},
        )
        assert r_mar01["regime_applied"] == "2026-03-01_fihv_zero_age"
        assert r_mar01["holding_vehicle_pass"] is True
        assert r_mar01["holding_vehicle_failure_reason"] is None
        assert r_mar01["eligible"] is True

    # Exact 6-month FIHV passes on 2026-02-28
    r_feb28_6m = execute_tool(
        "hk_new_cies_eval",
        {**base_fihv, "application_date": "2026-02-28", "fihv_incorporation_months": 6},
    )
    assert r_feb28_6m["holding_vehicle_pass"] is True
    assert r_feb28_6m["eligible"] is True

    # Ownership, HK FTE (< 2), and HK annual opex (< HK$2M) failure reasons
    for override, exp_reason in (
        ({"fihv_wholly_owned_by_applicant": False}, "fihv_not_wholly_owned"),
        ({"fihv_hk_full_time_employees": 1}, "fihv_insufficient_hk_full_time_employees"),
        ({"fihv_annual_hk_opex_cents": 199_999_999}, "fihv_insufficient_annual_hk_opex"),
    ):
        r_fail = execute_tool(
            "hk_new_cies_eval",
            {**base_fihv, "application_date": "2026-03-01", "fihv_incorporation_months": 0, **override},
        )
        assert r_fail["holding_vehicle_pass"] is False
        assert r_fail["holding_vehicle_failure_reason"] == exp_reason
        assert r_fail["eligible"] is False


def test_new_cies_rest_422_and_direct_eval_validation() -> None:
    # Direct Python call rejects bools, pre-launch date, and invalid types
    with pytest.raises(ValueError, match="2024-03-01"):
        eval_new_cies(
            application_date="2024-02-29",
            own_net_assets_cents=3_000_000_000,
            net_assets_holding_months=24,
            permissible_financial_assets_excl_cies_portfolio_cents=2_700_000_000,
            cies_portfolio_cents=300_000_000,
        )
    with pytest.raises(ValueError, match="integer"):
        eval_new_cies(
            application_date="2026-03-01",
            own_net_assets_cents=True,  # type: ignore[arg-type]
            net_assets_holding_months=6,
            permissible_financial_assets_excl_cies_portfolio_cents=2_700_000_000,
            cies_portfolio_cents=300_000_000,
        )

    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        base = {
            "application_date": "2026-03-15",
            "own_net_assets_cents": 3_000_000_000,
            "net_assets_holding_months": 6,
            "permissible_financial_assets_excl_cies_portfolio_cents": 2_700_000_000,
            "cies_portfolio_cents": 300_000_000,
        }
        ok_resp = client.post("/v1/eval/hk_new_cies_eval", json=base)
        assert ok_resp.status_code == 200
        assert ok_resp.json()["eligible"] is True

        bad_bodies = [
            {k: v for k, v in base.items() if k != "application_date"},
            {k: v for k, v in base.items() if k != "own_net_assets_cents"},
            {k: v for k, v in base.items() if k != "net_assets_holding_months"},
            {k: v for k, v in base.items() if k != "permissible_financial_assets_excl_cies_portfolio_cents"},
            {k: v for k, v in base.items() if k != "cies_portfolio_cents"},
            {**base, "application_date": "2024-02-29"},
            {**base, "application_date": "2026-02-29"},
            {**base, "application_date": 20260315},
            {**base, "own_net_assets_cents": -1},
            {**base, "own_net_assets_cents": 3000000000.0},
            {**base, "own_net_assets_cents": True},
            {**base, "family_joint_personal_share_net_assets_cents": -1},
            {**base, "family_joint_personal_share_net_assets_cents": False},
            {**base, "net_assets_holding_months": -1},
            {**base, "net_assets_holding_months": True},
            {**base, "permissible_financial_assets_excl_cies_portfolio_cents": -1},
            {**base, "cies_portfolio_cents": -1},
            {**base, "residential_property_price_cents": -1},
            {**base, "residential_mortgage_debt_cents": -1},
            {**base, "non_residential_net_equity_cents": -1},
            {**base, "holding_mode": "offshore_trust"},
            {**base, "fihv_wholly_owned_by_applicant": "true"},
            {**base, "fihv_incorporation_months": -1},
            {**base, "fihv_hk_full_time_employees": -1},
            {**base, "fihv_annual_hk_opex_cents": -1},
        ]
        for bad_body in bad_bodies:
            resp = client.post("/v1/eval/hk_new_cies_eval", json=bad_body)
            assert resp.status_code == 422, f"Expected 422 for {bad_body}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
