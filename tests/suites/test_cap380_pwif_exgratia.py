"""Tier 2 boundary sweeps, ?packs=statutes discovery, and HTTP 422 validation tests for Cap. 380 PWIF."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap380_pwif_exgratia import eval_pwif_insolvency

VECTORS_PATH = Path(__file__).resolve().parents[2] / "vectors" / "suites" / "cap380_pwif_exgratia.json"


def test_cap380_official_synthetic_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) == 5
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert len(vec["summary"]) <= 200
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap380_pwif_exgratia.json"
        for k, v in vec["expect"].items():
            assert res[k] == v, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {v!r}"


def test_cap380_statutes_pack_discovery() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        stat_resp = client.post(
            "/mcp?packs=statutes",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert stat_resp.status_code == 200
        stat_names = {t["name"] for t in stat_resp.json()["result"]["tools"]}
        assert "hk_pwif_insolvency_eval" in stat_names

        funds_resp = client.post(
            "/mcp?packs=funds",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert funds_resp.status_code == 200
        funds_names = {t["name"] for t in funds_resp.json()["result"]["tools"]}
        assert "hk_pwif_insolvency_eval" not in funds_names

        manifest = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert "hk_pwif_insolvency_eval" in manifest["tools"]
        assert manifest["active_statutory_cutoffs"]["cap380_pwif_severance_200k_cap"] == "2025-03-21"
        assert manifest["active_statutory_cutoffs"]["cap380_pwif_four_head_2022_caps"] == "2022-06-17"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap380_schedule_date_cutoff_cliffs() -> None:
    max_claims = {
        "one_month_wages_cents": 6_000_000,
        "arrears_within_4m_prior_last_day_cents": 10_000_000,
        "wilon_owed_cents": 6_000_000,
        "termination_entitlement_type": "severance_payment",
        "termination_entitlement_owed_cents": 39_000_000,
        "eligible_untaken_annual_leave_cents": 2_000_000,
        "untaken_statutory_holidays_within_4m_cents": 1_000_000,
    }

    # 1. 2022-06-16 vs 2022-06-17 cliff
    pre_2022 = execute_tool(
        "hk_pwif_insolvency_eval",
        {
            **max_claims,
            "last_day_of_service": "2022-06-16",
            "termination_date": "2022-06-16",
            "application_date": "2022-08-01",
        },
    )
    assert pre_2022["schedule_regime"] == "pre_2022-06-17"
    assert pre_2022["severance_base_cap_cents"] == 5_000_000
    assert pre_2022["pwif_arrears_of_wages_cents"] == 3_600_000
    assert pre_2022["pwif_wilon_cents"] == 2_250_000
    assert pre_2022["pwif_severance_payment_cents"] == 22_000_000  # 5M + (39M - 5M) // 2
    assert pre_2022["pwif_leave_and_holiday_cents"] == 1_050_000
    assert pre_2022["total_pwif_exgratia_cents"] == 28_900_000

    on_2022 = execute_tool(
        "hk_pwif_insolvency_eval",
        {
            **max_claims,
            "last_day_of_service": "2022-06-17",
            "termination_date": "2022-06-17",
            "application_date": "2022-08-01",
        },
    )
    assert on_2022["schedule_regime"] == "2022-06-17_to_2025-03-20"
    assert on_2022["severance_base_cap_cents"] == 10_000_000
    assert on_2022["pwif_arrears_of_wages_cents"] == 8_000_000
    assert on_2022["pwif_wilon_cents"] == 4_500_000
    assert on_2022["pwif_severance_payment_cents"] == 24_500_000  # 10M + (39M - 10M) // 2
    assert on_2022["pwif_leave_and_holiday_cents"] == 2_600_000
    assert on_2022["total_pwif_exgratia_cents"] == 39_600_000

    # 2. 2025-03-20 vs 2025-03-21 cliff (+HK$50,000 max SP jump)
    pre_2025 = execute_tool(
        "hk_pwif_insolvency_eval",
        {
            **max_claims,
            "last_day_of_service": "2025-03-20",
            "termination_date": "2025-03-20",
            "application_date": "2025-06-01",
        },
    )
    assert pre_2025["schedule_regime"] == "2022-06-17_to_2025-03-20"
    assert pre_2025["severance_base_cap_cents"] == 10_000_000
    assert pre_2025["pwif_severance_payment_cents"] == 24_500_000
    assert pre_2025["total_pwif_exgratia_cents"] == 39_600_000

    on_2025 = execute_tool(
        "hk_pwif_insolvency_eval",
        {
            **max_claims,
            "last_day_of_service": "2025-03-21",
            "termination_date": "2025-03-21",
            "application_date": "2025-06-01",
        },
    )
    assert on_2025["schedule_regime"] == "2025-03-21_current"
    assert on_2025["severance_base_cap_cents"] == 20_000_000
    assert on_2025["pwif_severance_payment_cents"] == 29_500_000
    assert on_2025["total_pwif_exgratia_cents"] == 44_600_000

    # 3. Straddle: last_day_of_service=2025-03-20, termination_date=2025-03-21 routes to 2025-03-21_current
    # On application_date=2025-09-21: arrears & statutory holidays (6m from last_day=2025-03-20 -> 2025-09-20)
    # are time-barred, while WILON / SP / annual leave (6m from termination_date=2025-03-21 -> 2025-09-21) remain payable!
    straddle = execute_tool(
        "hk_pwif_insolvency_eval",
        {
            **max_claims,
            "last_day_of_service": "2025-03-20",
            "termination_date": "2025-03-21",
            "application_date": "2025-09-21",
        },
    )
    assert straddle["schedule_regime"] == "2025-03-21_current"
    assert straddle["last_day_deadline_6m_date"] == "2025-09-20"
    assert straddle["termination_deadline_6m_date"] == "2025-09-21"
    assert straddle["application_deadline_6m_date"] == "2025-09-21"
    assert straddle["arrears_and_stat_holidays_time_barred"] is True
    assert straddle["termination_heads_time_barred"] is False
    assert straddle["s16_2_f_time_barred"] is False
    assert straddle["pwif_arrears_of_wages_cents"] == 0
    assert straddle["pwif_wilon_cents"] == 4_500_000
    assert straddle["pwif_severance_payment_cents"] == 29_500_000
    assert straddle["pwif_leave_and_holiday_cents"] == 2_000_000
    assert straddle["total_pwif_exgratia_cents"] == 36_000_000


def test_cap380_six_month_time_bar_and_leap_month_end_clamping() -> None:
    cliff_cases = [
        # Standard mid-month
        ("2026-01-15", "2026-07-15", "2026-07-16"),
        # Aug 31 -> non-leap Feb 28 clamping
        ("2025-08-31", "2026-02-28", "2026-03-01"),
        # Aug 31 -> leap-year Feb 29 clamping
        ("2023-08-31", "2024-02-29", "2024-03-01"),
        # Leap day Feb 29 -> Aug 29
        ("2024-02-29", "2024-08-29", "2024-08-30"),
        # Oct 31 -> 30-day Apr 30 clamping
        ("2025-10-31", "2026-04-30", "2026-05-01"),
    ]
    for last_day, exact_6m, day_after in cliff_cases:
        on_time = execute_tool(
            "hk_pwif_insolvency_eval",
            {
                "last_day_of_service": last_day,
                "application_date": exact_6m,
                "one_month_wages_cents": 3_000_000,
                "arrears_within_4m_prior_last_day_cents": 3_000_000,
            },
        )
        assert on_time["application_deadline_6m_date"] == exact_6m
        assert on_time["s16_2_f_time_barred"] is False
        assert on_time["total_pwif_exgratia_cents"] == 3_000_000
        assert on_time["residual_liquidation_claim_cents"] == 0

        late = execute_tool(
            "hk_pwif_insolvency_eval",
            {
                "last_day_of_service": last_day,
                "application_date": day_after,
                "one_month_wages_cents": 3_000_000,
                "arrears_within_4m_prior_last_day_cents": 3_000_000,
            },
        )
        assert late["application_deadline_6m_date"] == exact_6m
        assert late["s16_2_f_time_barred"] is True
        assert late["total_pwif_exgratia_cents"] == 0
        assert late["residual_liquidation_claim_cents"] == 3_000_000


def test_cap380_head_boundaries_odd_cent_truncation_and_lsp_exclusion() -> None:
    # 1. Odd-cent 50% excess floor truncation & Cap. 57 HK$390,000 SP ceiling
    sp_probes = [
        (0, 0),
        (19_999_999, 19_999_999),
        (20_000_000, 20_000_000),
        (20_000_001, 20_000_000),  # +1 cent excess -> 1 // 2 = 0
        (20_000_002, 20_000_001),  # +2 cents excess -> 2 // 2 = 1
        (20_000_003, 20_000_001),  # +3 cents excess -> 3 // 2 = 1
        (38_999_999, 29_499_999),  # +18,999,999 // 2 = 9,499,999
        (39_000_000, 29_500_000),
        (39_000_001, 29_500_000),  # clamped at Cap. 57 39,000,000 statutory SP ceiling
        (45_000_000, 29_500_000),
    ]
    for sp_owed, expected_pwif_sp in sp_probes:
        res = execute_tool(
            "hk_pwif_insolvency_eval",
            {
                "last_day_of_service": "2026-03-01",
                "application_date": "2026-04-01",
                "one_month_wages_cents": 5_000_000,
                "termination_entitlement_type": "severance_payment",
                "termination_entitlement_owed_cents": sp_owed,
            },
        )
        assert res["pwif_severance_payment_cents"] == expected_pwif_sp
        assert res["total_gross_owed_cents"] == sp_owed
        assert res["residual_liquidation_claim_cents"] == sp_owed - expected_pwif_sp

    # 2. Head 1 arrears +/- 1 cent around HK$80,000 & >4m exclusion
    for arr_4m, exp_arr in ((7_999_999, 7_999_999), (8_000_000, 8_000_000), (8_000_001, 8_000_000)):
        r_arr = execute_tool(
            "hk_pwif_insolvency_eval",
            {
                "last_day_of_service": "2026-03-01",
                "application_date": "2026-04-01",
                "one_month_wages_cents": 4_000_000,
                "arrears_within_4m_prior_last_day_cents": arr_4m,
                "arrears_older_than_4m_cents": 2_500_000,
            },
        )
        assert r_arr["pwif_arrears_of_wages_cents"] == exp_arr
        assert r_arr["total_gross_owed_cents"] == arr_4m + 2_500_000
        assert r_arr["residual_liquidation_claim_cents"] == (arr_4m - exp_arr) + 2_500_000

    # 3. Head 2 WILON double cap: min(wilon_owed, one_month_wages, 4_500_000)
    for monthly, owed, exp_wilon in (
        (2_800_000, 5_600_000, 2_800_000),  # 1-month sub-cap binds
        (5_000_000, 4_499_999, 4_499_999),
        (5_000_000, 4_500_000, 4_500_000),
        (5_000_000, 4_500_001, 4_500_000),  # HK$45,000 cap binds
    ):
        r_w = execute_tool(
            "hk_pwif_insolvency_eval",
            {
                "last_day_of_service": "2026-03-01",
                "application_date": "2026-04-01",
                "one_month_wages_cents": monthly,
                "wilon_owed_cents": owed,
            },
        )
        assert r_w["pwif_wilon_cents"] == exp_wilon

    # 4. Head 4 combined AL + SH HK$26,000 pool (+/- 1 cent)
    for al, sh, exp_lh in (
        (2_000_000, 599_999, 2_599_999),
        (2_000_000, 600_000, 2_600_000),
        (2_000_000, 600_001, 2_600_000),
    ):
        r_lh = execute_tool(
            "hk_pwif_insolvency_eval",
            {
                "last_day_of_service": "2026-03-01",
                "application_date": "2026-04-01",
                "one_month_wages_cents": 3_000_000,
                "eligible_untaken_annual_leave_cents": al,
                "untaken_statutory_holidays_within_4m_cents": sh,
            },
        )
        assert r_lh["pwif_leave_and_holiday_cents"] == exp_lh

    # 5. Direct Python bool rejection on int fields
    with pytest.raises(ValueError, match="no booleans"):
        eval_pwif_insolvency(
            last_day_of_service="2026-03-01",
            application_date="2026-04-01",
            one_month_wages_cents=True,  # type: ignore[arg-type]
        )


def test_cap380_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        valid_base = {
            "last_day_of_service": "2025-03-21",
            "termination_date": "2025-03-21",
            "application_date": "2025-05-15",
            "one_month_wages_cents": 3_000_000,
        }
        ok_resp = client.post("/v1/eval/hk_pwif_insolvency_eval", json=valid_base)
        assert ok_resp.status_code == 200

        bad_bodies = (
            {"application_date": "2025-05-15", "one_month_wages_cents": 3_000_000},
            {"last_day_of_service": "2025-03-21", "one_month_wages_cents": 3_000_000},
            {"last_day_of_service": "2025-03-21", "application_date": "2025-05-15"},
            {**valid_base, "last_day_of_service": "2025-02-29"},
            {**valid_base, "termination_date": "2025-03-20"},
            {**valid_base, "application_date": "2025-03-20"},
            {
                "last_day_of_service": "2025-03-20",
                "termination_date": "2025-03-25",
                "application_date": "2025-03-22",
                "one_month_wages_cents": 3_000_000,
            },
            {**valid_base, "one_month_wages_cents": -1},
            {**valid_base, "one_month_wages_cents": 3000000.5},
            {**valid_base, "one_month_wages_cents": True},
            {**valid_base, "arrears_within_4m_prior_last_day_cents": -1},
            {**valid_base, "arrears_within_4m_prior_last_day_cents": False},
            {**valid_base, "arrears_older_than_4m_cents": -1},
            {**valid_base, "wilon_owed_cents": -1},
            {**valid_base, "termination_entitlement_type": "gratuity"},
            {**valid_base, "termination_entitlement_type": "none", "termination_entitlement_owed_cents": 100},
            {**valid_base, "eligible_untaken_annual_leave_cents": -1},
            {**valid_base, "untaken_statutory_holidays_within_4m_cents": -1},
        )
        for bad_body in bad_bodies:
            resp = client.post("/v1/eval/hk_pwif_insolvency_eval", json=bad_body)
            assert resp.status_code == 422, f"Expected 422 for {bad_body}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
