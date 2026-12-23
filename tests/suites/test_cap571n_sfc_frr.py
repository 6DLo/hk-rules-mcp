"""Tier 2 boundary sweeps, RA combination tests, and HTTP 422 validation for Cap. 571N SFC FRR (?packs=securities)."""

from __future__ import annotations

from itertools import combinations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool


def test_cap571n_securities_pack_discovery_and_ra_combinations() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        sec_resp = client.post("/mcp?packs=securities", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert sec_resp.status_code == 200
        sec_names = {t["name"] for t in sec_resp.json()["result"]["tools"]}
        assert "hk_sfc_frr_capital_eval" in sec_names
        assert "hk_stamp_duty_eval" not in sec_names

        manifest_sec = execute_tool("hk_rules_manifest", {"pack": "securities"})
        assert "hk_sfc_frr_capital_eval" in manifest_sec["tools"]

        # Sweep all non-empty subsets of [1, 4, 9] across client-asset & Type 1 modes
        all_ras = (1, 4, 9)
        for size in (1, 2, 3):
            for combo in combinations(all_ras, size):
                # Unsorted + duplicated inputs normalize cleanly to sorted unique
                raw_ras = list(reversed(combo)) + [combo[0]]
                for holds_assets in (False, True):
                    modes = (
                        ("standard", "margin_financing_or_private_ofc_custodian")
                        if holds_assets
                        else ("standard", "introducing_agent_or_trader_no_client_assets", "margin_financing_or_private_ofc_custodian")
                    )
                    for mode in modes:
                        res = execute_tool(
                            "hk_sfc_frr_capital_eval",
                            {
                                "regulated_activities": raw_ras,
                                "holds_client_assets": holds_assets,
                                "type1_mode": mode,
                                "paid_up_share_capital_cents": 1_000_000_000,
                                "liquid_capital_cents": 500_000_000,
                                "adjusted_liabilities_cents": 0,
                            },
                        )
                        assert res["ok"] is True
                        assert res["regulated_activities"] == sorted(combo)
                        assert set(res["per_ra_floors"].keys()) == {str(r) for r in combo}

                        # Verify MAX aggregation (never sum)
                        expected_paid_up = max(res["per_ra_floors"][str(r)]["paid_up_capital_cents"] for r in combo)
                        expected_fixed = max(
                            res["per_ra_floors"][str(r)]["fixed_liquid_capital_floor_cents"] for r in combo
                        )
                        assert res["required_paid_up_capital_cents"] == expected_paid_up
                        assert res["fixed_liquid_capital_floor_cents"] == expected_fixed
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap571n_100pct_and_120pct_cliffs_subcent_ceil_and_negative_deficit() -> None:
    # 1. Sub-cent 5% variable RLC ceiling: (5 * adj + 99) // 100
    # 5% of 200_000_000 = 10_000_000 (exact tie with 100k floor -> fixed_schedule1_floor)
    tie_res = execute_tool(
        "hk_sfc_frr_capital_eval",
        {
            "regulated_activities": [4],
            "holds_client_assets": False,
            "paid_up_share_capital_cents": 0,
            "liquid_capital_cents": 12_000_000,
            "adjusted_liabilities_cents": 200_000_000,
        },
    )
    assert tie_res["variable_required_liquid_capital_cents"] == 10_000_000
    assert tie_res["required_liquid_capital_cents"] == 10_000_000
    assert tie_res["governing_liquid_capital_basis"] == "fixed_schedule1_floor"

    # +1 cent adjusted liabilities -> 5% = 10_000_000.05 -> ceil = 10_000_001 -> variable wins
    ceil_res = execute_tool(
        "hk_sfc_frr_capital_eval",
        {
            "regulated_activities": [4],
            "holds_client_assets": False,
            "paid_up_share_capital_cents": 0,
            "liquid_capital_cents": 12_000_002,
            "adjusted_liabilities_cents": 200_000_001,
        },
    )
    assert ceil_res["variable_required_liquid_capital_cents"] == 10_000_001
    assert ceil_res["required_liquid_capital_cents"] == 10_000_001
    assert ceil_res["governing_liquid_capital_basis"] == "variable_5pct_adjusted_liabilities"
    # 120% of 10_000_001 is 12_000_001.2 -> threshold = (6 * 10_000_001 + 4) // 5 = 12_000_002
    assert ceil_res["notification_threshold_120pct_cents"] == 12_000_002
    assert ceil_res["sfc_120pct_notification_triggered"] is False

    # 12_000_001 cents -> 5 * 12_000_001 = 60_000_005 < 6 * 10_000_001 = 60_000_006 -> triggered!
    ceil_alert = execute_tool(
        "hk_sfc_frr_capital_eval",
        {
            "regulated_activities": [4],
            "holds_client_assets": False,
            "paid_up_share_capital_cents": 0,
            "liquid_capital_cents": 12_000_001,
            "adjusted_liabilities_cents": 200_000_001,
        },
    )
    assert ceil_alert["sfc_120pct_notification_triggered"] is True
    assert ceil_alert["liquid_capital_compliant"] is True

    # 2. +/- 1-cent cliffs around 100% RLC (300_000_000) and 120% buffer (360_000_000)
    cliffs = [
        # (liquid_capital_cents, liquid_ok, overall_ok, notify_120, breach_notice, excess)
        (299_999_999, False, False, True, True, -1),
        (300_000_000, True, True, True, False, 0),
        (300_000_001, True, True, True, False, 1),
        (359_999_999, True, True, True, False, 59_999_999),
        (360_000_000, True, True, False, False, 60_000_000),
        (360_000_001, True, True, False, False, 60_000_001),
    ]
    for lc, liq_ok, all_ok, notif, breach, excess in cliffs:
        r = execute_tool(
            "hk_sfc_frr_capital_eval",
            {
                "regulated_activities": [1, 9],
                "holds_client_assets": True,
                "type1_mode": "standard",
                "paid_up_share_capital_cents": 500_000_000,
                "liquid_capital_cents": lc,
                "adjusted_liabilities_cents": 0,
            },
        )
        assert r["liquid_capital_compliant"] is liq_ok
        assert r["overall_frr_compliant"] is all_ok
        assert r["sfc_120pct_notification_triggered"] is notif
        assert r["sfc_breach_cessation_or_notice_required"] is breach
        assert r["excess_liquid_capital_cents"] == excess

    # 3. Signed negative liquid capital deficit
    deficit = execute_tool(
        "hk_sfc_frr_capital_eval",
        {
            "regulated_activities": [9],
            "holds_client_assets": False,
            "paid_up_share_capital_cents": 0,
            "liquid_capital_cents": -5_000_000,
            "adjusted_liabilities_cents": 100_000_000,
        },
    )
    assert deficit["required_liquid_capital_cents"] == 10_000_000
    assert deficit["excess_liquid_capital_cents"] == -15_000_000
    assert deficit["liquid_capital_compliant"] is False
    assert deficit["overall_frr_compliant"] is False
    assert deficit["sfc_120pct_notification_triggered"] is True
    assert deficit["sfc_breach_cessation_or_notice_required"] is True

    # 4. Paid-up capital -1/+0/+1 cent cliff around HK$10M margin financing tier
    for paid_up, expected_ok in ((999_999_999, False), (1_000_000_000, True), (1_000_000_001, True)):
        r = execute_tool(
            "hk_sfc_frr_capital_eval",
            {
                "regulated_activities": [1],
                "holds_client_assets": True,
                "type1_mode": "margin_financing_or_private_ofc_custodian",
                "paid_up_share_capital_cents": paid_up,
                "liquid_capital_cents": 400_000_000,
                "adjusted_liabilities_cents": 0,
            },
        )
        assert r["paid_up_capital_compliant"] is expected_ok
        assert r["overall_frr_compliant"] is expected_ok
        assert r["sfc_breach_cessation_or_notice_required"] is (not expected_ok)


def test_cap571n_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        base = {
            "regulated_activities": [1],
            "holds_client_assets": False,
            "type1_mode": "standard",
            "paid_up_share_capital_cents": 500_000_000,
            "liquid_capital_cents": 400_000_000,
            "adjusted_liabilities_cents": 0,
        }
        bad_bodies = [
            {**base, "regulated_activities": []},
            {**base, "regulated_activities": [2]},
            {**base, "regulated_activities": [True]},
            {**base, "regulated_activities": [1] * 10},
            {k: v for k, v in base.items() if k != "holds_client_assets"},
            {**base, "holds_client_assets": None},
            {**base, "holds_client_assets": "false"},
            {**base, "type1_mode": "introducing_agent_or_trader_no_client_assets", "holds_client_assets": True},
            {**base, "type1_mode": "unknown_mode"},
            {**base, "paid_up_share_capital_cents": -1},
            {**base, "liquid_capital_cents": 100.5},
            {**base, "adjusted_liabilities_cents": -1},
            {**base, "evaluation_date": "not-a-date"},
        ]
        for bad in bad_bodies:
            resp = client.post("/v1/eval/hk_sfc_frr_capital_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
