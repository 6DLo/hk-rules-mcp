"""Tier 2 boundary sweeps, date cliffs, and HTTP 422 validation for Cap. 622 Part 6 & s.379(3) (?packs=accounting)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap622_consolidation_distributable import eval_cap622_accounting_gates


def test_cap622_accounting_pack_discovery_and_compact_dispatch() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        acc_resp = client.post("/mcp?packs=accounting", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert acc_resp.status_code == 200
        acc_names = {t["name"] for t in acc_resp.json()["result"]["tools"]}
        assert "hk_cap622_accounting_gates_eval" in acc_names
        assert "hk_cap622_sch3_reporting_eval" in acc_names
        assert "hk_stamp_duty_eval" not in acc_names

        manifest_acc = execute_tool("hk_rules_manifest", {"pack": "accounting"})
        assert "hk_cap622_accounting_gates_eval" in manifest_acc["tools"]
        assert "hk_cap622_accounting_gates_eval" in manifest_acc["packs"]["accounting"]
        assert manifest_acc["active_statutory_cutoffs"]["cap622_commencement"] == "2014-03-03"
        assert (
            manifest_acc["active_statutory_cutoffs"]["cap622_s379_3c_unanimous_consolidation_exemption"]
            == "2019-02-01"
        )

        dispatched = execute_tool(
            "hk_rules_evaluate",
            {
                "rule_id": "hk_cap622_accounting_gates_eval",
                "arguments": {
                    "financial_year_end_date": "2026-12-31",
                    "is_listed_company": True,
                    "called_up_share_capital_cents": 1_000_000_000,
                    "accumulated_realized_profits_cents": 800_000_000,
                    "accumulated_realized_losses_cents": 0,
                    "accumulated_unrealized_losses_cents": 300_000_000,
                    "net_assets_cents": 1_500_000_000,
                    "proposed_dividend_cents": 600_000_000,
                },
            },
        )
        assert dispatched["dispatched_tool"] == "hk_cap622_accounting_gates_eval"
        assert dispatched["rule_id"] == "companies.cap622.distributable_and_consolidation_gates"
        assert dispatched["max_distributable_dividend_cents"] == 500_000_000
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap622_s297_s298_subcent_and_one_cent_cliffs() -> None:
    # 1. +/- 1-cent net-asset cliff around s.297 realized pool (HK$8M = 800,000,000 cents)
    # Share capital = HK$10M (1,000,000,000), undistributable reserves = 0 -> tie at net_assets = 1,800,000,000
    net_asset_cliffs = [
        (1_799_999_999, 799_999_999, 799_999_999, "s298_listed_net_assets"),
        (1_800_000_000, 800_000_000, 800_000_000, "s297_realized_profits"),
        (1_800_000_001, 800_000_001, 800_000_000, "s297_realized_profits"),
    ]
    for net_assets, exp_headroom, exp_cap, exp_constraint in net_asset_cliffs:
        r = execute_tool(
            "hk_cap622_accounting_gates_eval",
            {
                "financial_year_end_date": "2026-12-31",
                "is_listed_company": True,
                "called_up_share_capital_cents": 1_000_000_000,
                "accumulated_realized_profits_cents": 800_000_000,
                "accumulated_realized_losses_cents": 0,
                "net_assets_cents": net_assets,
            },
        )
        assert r["s298_net_asset_headroom_cents"] == exp_headroom
        assert r["max_distributable_dividend_cents"] == exp_cap
        assert r["governing_distribution_constraint"] == exp_constraint

    # 2. +/- 1-cent proposed dividend cliff around s.298 HK$5M cap (500,000,000 cents)
    for prop_div, exp_lawful, exp_excess in (
        (499_999_999, True, 0),
        (500_000_000, True, 0),
        (500_000_001, False, 1),
    ):
        r = execute_tool(
            "hk_cap622_accounting_gates_eval",
            {
                "financial_year_end_date": "2026-12-31",
                "is_listed_company": True,
                "called_up_share_capital_cents": 1_000_000_000,
                "accumulated_realized_profits_cents": 800_000_000,
                "accumulated_realized_losses_cents": 0,
                "accumulated_unrealized_losses_cents": 300_000_000,
                "net_assets_cents": 1_500_000_000,
                "proposed_dividend_cents": prop_div,
            },
        )
        assert r["proposed_dividend_lawful"] is exp_lawful
        assert r["dividend_excess_over_cap_cents"] == exp_excess

    # 3. +/- 1-cent unrealized gain vs unrealized loss cliff (with matching balance-sheet net_assets)
    # Capital = 1,000,000,000; realized pool = 400,000,000; baseline net_assets = 1,400,000,000
    # -1 cent net unrealized loss -> net_assets = 1,399,999_999 -> undist=0, headroom=399_999_999 (s.298 haircut by 1c!)
    #  0 net unrealized -> net_assets = 1,400_000_000 -> undist=0, headroom=400_000_000 (s.297)
    # +1 cent net unrealized gain -> net_assets = 1,400_000_001 -> undist=1, headroom=400_000_000 (gain does NOT inflate cap!)
    unreal_cliffs = [
        (100_000_000, 100_000_001, 1_399_999_999, 0, 399_999_999, 399_999_999, "s298_listed_net_assets"),
        (100_000_000, 100_000_000, 1_400_000_000, 0, 400_000_000, 400_000_000, "s297_realized_profits"),
        (100_000_001, 100_000_000, 1_400_000_001, 1, 400_000_000, 400_000_000, "s297_realized_profits"),
    ]
    for u_prof, u_loss, net_ast, exp_undist, exp_head, exp_max, exp_gov in unreal_cliffs:
        r = execute_tool(
            "hk_cap622_accounting_gates_eval",
            {
                "financial_year_end_date": "2026-12-31",
                "is_listed_company": True,
                "called_up_share_capital_cents": 1_000_000_000,
                "accumulated_realized_profits_cents": 400_000_000,
                "accumulated_realized_losses_cents": 0,
                "accumulated_unrealized_profits_cents": u_prof,
                "accumulated_unrealized_losses_cents": u_loss,
                "net_assets_cents": net_ast,
            },
        )
        assert r["undistributable_reserves_cents"] == exp_undist
        assert r["s298_net_asset_headroom_cents"] == exp_head
        assert r["max_distributable_dividend_cents"] == exp_max
        assert r["governing_distribution_constraint"] == exp_gov

    # 4. Signed negative net_assets_cents deficit & other_statutory_undistributable_reserves_cents haircut
    deficit = execute_tool(
        "hk_cap622_accounting_gates_eval",
        {
            "financial_year_end_date": "2026-12-31",
            "is_listed_company": True,
            "called_up_share_capital_cents": 500_000_000,
            "accumulated_realized_profits_cents": 200_000_000,
            "accumulated_realized_losses_cents": 250_000_000,
            "other_statutory_undistributable_reserves_cents": 50_000_000,
            "net_assets_cents": -100_000_000,
            "proposed_dividend_cents": 1,
        },
    )
    assert deficit["s297_realized_pool_cents"] == 0
    assert deficit["undistributable_reserves_cents"] == 50_000_000
    assert deficit["s298_net_asset_headroom_cents"] == 0
    assert deficit["max_distributable_dividend_cents"] == 0
    assert deficit["proposed_dividend_lawful"] is False
    assert deficit["dividend_excess_over_cap_cents"] == 1

    # 5. Solvency block overrides positive headroom even for proposed_dividend_cents == 0
    insolvent = execute_tool(
        "hk_cap622_accounting_gates_eval",
        {
            "financial_year_end_date": "2026-12-31",
            "is_listed_company": True,
            "called_up_share_capital_cents": 100_000_000,
            "accumulated_realized_profits_cents": 500_000_000,
            "accumulated_realized_losses_cents": 0,
            "net_assets_cents": 600_000_000,
            "proposed_dividend_cents": 0,
            "post_distribution_solvency_confirmed": False,
        },
    )
    assert insolvent["max_distributable_dividend_cents"] == 0
    assert insolvent["governing_distribution_constraint"] == "solvency_block"
    assert insolvent["proposed_dividend_lawful"] is False


def test_cap622_s379_3_date_cliffs_corporate_parent_and_s447_dormancy() -> None:
    # 1. Exact 2014-03-03 Cap. 622 commencement & 2019-01-31 vs 2019-02-01 s.379(3)(c) date cliff
    for fye, exp_c_in_force, exp_exempt, exp_req, exp_basis in (
        ("2014-03-03", False, False, True, "none"),
        ("2019-01-31", False, False, True, "none"),
        ("2019-02-01", True, True, False, "s379_3_c_unanimous_written_agreement"),
        ("2026-12-31", True, True, False, "s379_3_c_unanimous_written_agreement"),
    ):
        r = execute_tool(
            "hk_cap622_accounting_gates_eval",
            {
                "financial_year_end_date": fye,
                "is_listed_company": False,
                "called_up_share_capital_cents": 100_000,
                "accumulated_realized_profits_cents": 0,
                "accumulated_realized_losses_cents": 0,
                "net_assets_cents": 100_000,
                "has_subsidiaries": True,
                "parent_is_body_corporate": True,
                "all_members_agreed_in_writing_on_or_before_fye": True,
            },
        )
        assert r["s379_3_c_in_force"] is exp_c_in_force
        assert r["s379_3_consolidation_exempt"] is exp_exempt
        assert r["consolidation_required"] is exp_req
        assert r["s379_3_exemption_basis"] == exp_basis

    # 2. Non-corporate parent (e.g. individual/trust ultimate shareholder) blocks all s.379(3)(a)-(c) exemptions
    non_corp = execute_tool(
        "hk_cap622_accounting_gates_eval",
        {
            "financial_year_end_date": "2026-12-31",
            "is_listed_company": False,
            "called_up_share_capital_cents": 100_000,
            "accumulated_realized_profits_cents": 0,
            "accumulated_realized_losses_cents": 0,
            "net_assets_cents": 100_000,
            "has_subsidiaries": True,
            "parent_is_body_corporate": False,
            "is_wholly_owned_subsidiary": True,
            "written_notice_at_least_6m_before_fye": True,
            "member_consolidation_requests_at_3m_before_fye": 0,
            "all_members_agreed_in_writing_on_or_before_fye": True,
        },
    )
    assert non_corp["s379_3_consolidation_exempt"] is False
    assert non_corp["s379_3_exemption_basis"] == "none"
    assert non_corp["consolidation_required"] is True

    # 3. s.379(3)(b) 0 vs 1 member request cliff at 3 months before FYE
    for req_count, exp_exempt, exp_basis in (
        (0, True, "s379_3_b_6m_notice_zero_objection"),
        (1, False, "none"),
    ):
        r = execute_tool(
            "hk_cap622_accounting_gates_eval",
            {
                "financial_year_end_date": "2018-12-31",
                "is_listed_company": False,
                "called_up_share_capital_cents": 100_000,
                "accumulated_realized_profits_cents": 0,
                "accumulated_realized_losses_cents": 0,
                "net_assets_cents": 100_000,
                "has_subsidiaries": True,
                "parent_is_body_corporate": True,
                "written_notice_at_least_6m_before_fye": True,
                "member_consolidation_requests_at_3m_before_fye": req_count,
            },
        )
        assert r["s379_3_consolidation_exempt"] is exp_exempt
        assert r["consolidation_required"] is (not exp_exempt)
        assert r["s379_3_exemption_basis"] == exp_basis

    # 4. Standalone non-holding company (has_subsidiaries=False)
    standalone = execute_tool(
        "hk_cap622_accounting_gates_eval",
        {
            "financial_year_end_date": "2026-12-31",
            "is_listed_company": False,
            "called_up_share_capital_cents": 100_000,
            "accumulated_realized_profits_cents": 50_000,
            "accumulated_realized_losses_cents": 0,
            "net_assets_cents": 150_000,
            "has_subsidiaries": False,
        },
    )
    assert standalone["consolidation_required"] is False
    assert standalone["s379_3_consolidation_exempt"] is False
    assert standalone["s379_3_exemption_basis"] == "not_holding_company"

    # 5. s.5(7) financial institution, listed issuer, non-private-limited-by-shares, missing special resolution, and 0 vs 1 non-exempt tx dormancy blocks
    dormancy_cases = [
        # (is_listed, is_priv_ltd_shares, is_s5_7, sr_delivered, non_exempt_tx, expected_dormant_exempt)
        (False, True, False, True, 0, True),
        (False, False, False, True, 0, False),
        (False, True, True, True, 0, False),
        (True, True, False, True, 0, False),
        (False, True, False, False, 0, False),
        (False, True, False, True, 1, False),
    ]
    for is_listed, is_priv_ltd_shares, is_s5_7, sr_deliv, tx_cnt, exp_dorm in dormancy_cases:
        r = execute_tool(
            "hk_cap622_accounting_gates_eval",
            {
                "financial_year_end_date": "2026-12-31",
                "is_listed_company": is_listed,
                "is_private_company_limited_by_shares": is_priv_ltd_shares,
                "called_up_share_capital_cents": 10_000,
                "accumulated_realized_profits_cents": 0,
                "accumulated_realized_losses_cents": 0,
                "net_assets_cents": 10_000,
                "dormant_special_resolution_delivered_to_cr": sr_deliv,
                "non_exempt_accounting_transactions_count": tx_cnt,
                "is_s5_7_excluded_institution": is_s5_7,
            },
        )
        assert r["is_private_company_limited_by_shares"] is is_priv_ltd_shares
        assert r["s447_dormant_audit_exempt"] is exp_dorm


def test_cap622_pre_commencement_and_rest_422_validation() -> None:
    # Direct Python helper also fails closed on pre-2014-03-03 and bool-as-int
    with pytest.raises(ValueError, match="2014-03-03"):
        eval_cap622_accounting_gates(
            financial_year_end_date="2014-03-02",
            is_listed_company=False,
            accumulated_realized_profits_cents=0,
            accumulated_realized_losses_cents=0,
            called_up_share_capital_cents=10_000,
            net_assets_cents=10_000,
        )
    with pytest.raises(ValueError):
        eval_cap622_accounting_gates(
            financial_year_end_date="2026-12-31",
            is_listed_company=False,
            accumulated_realized_profits_cents=True,  # type: ignore[arg-type]
            accumulated_realized_losses_cents=0,
            called_up_share_capital_cents=10_000,
            net_assets_cents=10_000,
        )

    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    try:
        client = TestClient(app)
        base = {
            "financial_year_end_date": "2026-12-31",
            "is_listed_company": False,
            "accumulated_realized_profits_cents": 100_000_000,
            "accumulated_realized_losses_cents": 0,
            "called_up_share_capital_cents": 500_000_000,
            "net_assets_cents": 600_000_000,
        }
        bad_bodies = [
            {**base, "financial_year_end_date": "2014-03-02"},  # pre-Cap. 622 commencement cliff
            {**base, "financial_year_end_date": "2026-02-30"},
            {**base, "financial_year_end_date": "not-a-date"},
            {**base, "financial_year_end_date": 20261231},
            {k: v for k, v in base.items() if k != "financial_year_end_date"},
            {k: v for k, v in base.items() if k != "is_listed_company"},
            {**base, "is_listed_company": None},
            {**base, "is_listed_company": "false"},
            {**base, "is_listed_company": 1},
            {k: v for k, v in base.items() if k != "accumulated_realized_profits_cents"},
            {k: v for k, v in base.items() if k != "accumulated_realized_losses_cents"},
            {k: v for k, v in base.items() if k != "called_up_share_capital_cents"},
            {k: v for k, v in base.items() if k != "net_assets_cents"},
            {**base, "accumulated_realized_profits_cents": -1},
            {**base, "accumulated_realized_profits_cents": True},
            {**base, "accumulated_realized_profits_cents": 100.5},
            {**base, "accumulated_realized_losses_cents": -1},
            {**base, "accumulated_unrealized_profits_cents": -1},
            {**base, "accumulated_unrealized_losses_cents": False},
            {**base, "called_up_share_capital_cents": -1},
            {**base, "other_statutory_undistributable_reserves_cents": -1},
            {**base, "net_assets_cents": True},
            {**base, "net_assets_cents": 12.34},
            {**base, "net_assets_cents": 10**16 + 1},
            {**base, "net_assets_cents": -(10**16) - 1},
            {**base, "proposed_dividend_cents": -1},
            {**base, "post_distribution_solvency_confirmed": "true"},
            {**base, "has_subsidiaries": 0},
            {**base, "parent_is_body_corporate": "yes"},
            {**base, "member_consolidation_requests_at_3m_before_fye": -1},
            {**base, "member_consolidation_requests_at_3m_before_fye": True},
            {**base, "non_exempt_accounting_transactions_count": -1},
            {**base, "non_exempt_accounting_transactions_count": False},
            {**base, "is_s5_7_excluded_institution": 1},
            {**base, "is_private_company_limited_by_shares": "false"},
        ]
        for bad in bad_bodies:
            resp = client.post("/v1/eval/hk_cap622_accounting_gates_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}: {resp.text}"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)
