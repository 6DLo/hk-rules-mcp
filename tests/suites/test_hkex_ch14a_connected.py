"""Tier 2 prime-denominator boundary sweeps, cent cliffs, and HTTP 422 tests for HKEX MB Ch. 14A (?packs=securities)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool


def test_hkex_ch14a_securities_pack_discovery_and_prime_denominator_sweeps() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        # 1. Verify ?packs=securities exposes hk_hkex_ch14a_connected_eval
        sec_resp = client.post("/mcp?packs=securities", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert sec_resp.status_code == 200
        sec_names = {t["name"] for t in sec_resp.json()["result"]["tools"]}
        assert "hk_hkex_ch14a_connected_eval" in sec_names
        assert "hk_stamp_duty_eval" not in sec_names

        manifest_sec = execute_tool("hk_rules_manifest", {"pack": "securities"})
        assert "hk_hkex_ch14a_connected_eval" in manifest_sec["tools"]

        # 2. Prime-denominator (1,000,003) strict '<' boundary sweeps across 0.1%, 1%, 5%, 25%
        # For den = 1_000_003 (prime):
        # - 0.1% boundary: num * 1000 < 1_000_003 -> max passing num = 1_000 (1_000_000 < 1_000_003), 1_001 fails
        # - 1% boundary:   num * 100  < 1_000_003 -> max passing num = 10_000 (1_000_000 < 1_000_003), 10_001 fails
        # - 5% boundary:   num * 100  < 5_000_015 -> max passing num = 50_000 (5_000_000 < 5_000_015), 50_001 fails
        # - 25% boundary:  num * 100  < 25_000_075 -> max passing num = 250_000 (25_000_000 < 25_000_075), 250_001 fails
        prime_den = 1_000_003
        big_cap = 2_000_000_000_000  # HK$20B market cap so HK$5M consideration is 0.025% (< 0.1%)

        # Issuer-level with HK$5,000,000 consideration (>= HK$3M, < HK$10M):
        # < 0.1% -> lr_14a_76_1_a (fully_exempt)
        # 0.1% .. < 5% -> lr_14a_76_2_a (partially_exempt, since consideration >= HK$3M blocks 1(c))
        # 5% .. < 25% -> lr_14a_76_2_b (partially_exempt, since consideration < HK$10M)
        # >= 25% -> non_exempt
        issuer_5m_cases = [
            (1_000, "fully_exempt", "lr_14a_76_1_a", False, False),
            (1_001, "partially_exempt", "lr_14a_76_2_a", True, False),
            (50_000, "partially_exempt", "lr_14a_76_2_a", True, False),
            (50_001, "partially_exempt", "lr_14a_76_2_b", True, False),
            (250_000, "partially_exempt", "lr_14a_76_2_b", True, False),
            (250_001, "non_exempt", "none", True, True),
        ]
        for num, exp_status, exp_limb, exp_ann, exp_sh in issuer_5m_cases:
            res = execute_tool(
                "hk_hkex_ch14a_connected_eval",
                {
                    "transaction_date": "2026-10-15",
                    "connected_level": "issuer_level",
                    "is_normal_commercial_terms_or_better": True,
                    "consideration_cents": 500_000_000,
                    "issuer_market_cap_5d_avg_cents": big_cap,
                    "subject_assets_cents": num,
                    "issuer_total_assets_cents": prime_den,
                },
            )
            assert res["exemption_status"] == exp_status, f"num={num}: got {res['exemption_status']}"
            assert res["exemption_limb"] == exp_limb, f"num={num}: got {res['exemption_limb']}"
            assert res["reporting_and_announcement_required"] is exp_ann
            assert res["independent_shareholders_approval_required"] is exp_sh

        # Subsidiary-only with HK$5,000,000 consideration (board_and_ined_fairness_confirmed=False):
        # < 0.1% -> lr_14a_76_1_a (fully_exempt)
        # 0.1% .. < 1% -> lr_14a_76_1_b (fully_exempt)
        # >= 1% .. < 5% -> lr_14a_76_2_a (partially_exempt)
        sub_cases = [
            (1_000, "fully_exempt", "lr_14a_76_1_a"),
            (1_001, "fully_exempt", "lr_14a_76_1_b"),
            (10_000, "fully_exempt", "lr_14a_76_1_b"),
            (10_001, "partially_exempt", "lr_14a_76_2_a"),
        ]
        for num, exp_status, exp_limb in sub_cases:
            res = execute_tool(
                "hk_hkex_ch14a_connected_eval",
                {
                    "transaction_date": "2026-10-15",
                    "connected_level": "subsidiary_only",
                    "is_normal_commercial_terms_or_better": True,
                    "consideration_cents": 500_000_000,
                    "issuer_market_cap_5d_avg_cents": big_cap,
                    "subject_assets_cents": num,
                    "issuer_total_assets_cents": prime_den,
                },
            )
            assert res["exemption_status"] == exp_status
            assert res["exemption_limb"] == exp_limb

        # Prime-denominator sweeps driven by revenue_ratio and equity_capital_ratio
        for rev_num, exp_limb in ((50_000, "lr_14a_76_1_c"), (50_001, "lr_14a_76_2_b")):
            r_rev = execute_tool(
                "hk_hkex_ch14a_connected_eval",
                {
                    "transaction_date": "2026-10-15",
                    "connected_level": "issuer_level",
                    "is_normal_commercial_terms_or_better": True,
                    "consideration_cents": 200_000_000,
                    "issuer_market_cap_5d_avg_cents": big_cap,
                    "subject_assets_cents": 100,
                    "issuer_total_assets_cents": prime_den,
                    "subject_revenue_cents": rev_num,
                    "issuer_revenue_cents": prime_den,
                },
            )
            assert r_rev["highest_applicable_ratio"] == "revenue_ratio"
            assert r_rev["exemption_limb"] == exp_limb

        for eq_shares, exp_lt_5pct in ((50_000, True), (50_001, False)):
            r_eq = execute_tool(
                "hk_hkex_ch14a_connected_eval",
                {
                    "transaction_date": "2026-10-15",
                    "connected_level": "issuer_level",
                    "is_normal_commercial_terms_or_better": True,
                    "consideration_cents": 200_000_000,
                    "issuer_market_cap_5d_avg_cents": big_cap,
                    "subject_assets_cents": 100,
                    "issuer_total_assets_cents": prime_den,
                    "consideration_shares_acquired_or_referenced": eq_shares,
                    "issuer_issued_shares_excl_treasury": prime_den,
                },
            )
            assert r_eq["highest_applicable_ratio"] == "equity_capital_ratio"
            assert r_eq["ratios"]["equity_capital_ratio"]["lt_5pct"] is exp_lt_5pct
            assert r_eq["lr14a_76_de_minimis_eligible"] is False
            assert r_eq["ineligibility_reason"] == "issuer_new_securities_issue"
            assert r_eq["exemption_status"] == "non_exempt"
            assert r_eq["exemption_limb"] == "none"

        # Exact rational denominators (100,000,000) verifying strict '<' at 0.1%, 1%, 5%, 25%
        exact_den = 100_000_000
        exact_cliffs = [
            (99_999, "subsidiary_only", 500_000_000, "fully_exempt", "lr_14a_76_1_a"),
            (100_000, "subsidiary_only", 500_000_000, "fully_exempt", "lr_14a_76_1_b"),
            (999_999, "subsidiary_only", 500_000_000, "fully_exempt", "lr_14a_76_1_b"),
            (1_000_000, "subsidiary_only", 500_000_000, "partially_exempt", "lr_14a_76_2_a"),
            (4_999_999, "issuer_level", 1_500_000_000, "partially_exempt", "lr_14a_76_2_a"),
            (5_000_000, "issuer_level", 1_500_000_000, "non_exempt", "none"),
            (24_999_999, "issuer_level", 800_000_000, "partially_exempt", "lr_14a_76_2_b"),
            (25_000_000, "issuer_level", 800_000_000, "non_exempt", "none"),
        ]
        for num, lvl, cons, exp_status, exp_limb in exact_cliffs:
            res = execute_tool(
                "hk_hkex_ch14a_connected_eval",
                {
                    "transaction_date": "2026-10-15",
                    "connected_level": lvl,
                    "is_normal_commercial_terms_or_better": True,
                    "consideration_cents": cons,
                    "issuer_market_cap_5d_avg_cents": big_cap,
                    "subject_assets_cents": num,
                    "issuer_total_assets_cents": exact_den,
                },
            )
            assert res["exemption_status"] == exp_status
            assert res["exemption_limb"] == exp_limb
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_hkex_ch14a_3m_10m_cent_cliffs_continuing_review_and_carveouts() -> None:
    # 1. Exact HK$2,999,999.99 vs HK$3,000,000.00 cliff at 2.5% non-profit ratio
    for cons_cents, exp_status, exp_limb in (
        (299_999_999, "fully_exempt", "lr_14a_76_1_c"),
        (300_000_000, "partially_exempt", "lr_14a_76_2_a"),
        (300_000_001, "partially_exempt", "lr_14a_76_2_a"),
    ):
        res = execute_tool(
            "hk_hkex_ch14a_connected_eval",
            {
                "transaction_date": "2026-10-15",
                "connected_level": "issuer_level",
                "is_normal_commercial_terms_or_better": True,
                "consideration_cents": cons_cents,
                "issuer_market_cap_5d_avg_cents": 20_000_000_000,
                "subject_assets_cents": 250_000_000,
                "issuer_total_assets_cents": 10_000_000_000,
            },
        )
        assert res["exemption_status"] == exp_status
        assert res["exemption_limb"] == exp_limb

    # 2. Exact HK$9,999,999.99 vs HK$10,000,000.00 cliff at 10% non-profit ratio
    for cons_cents, exp_status, exp_limb, exp_sh in (
        (999_999_999, "partially_exempt", "lr_14a_76_2_b", False),
        (1_000_000_000, "non_exempt", "none", True),
        (1_000_000_001, "non_exempt", "none", True),
    ):
        res = execute_tool(
            "hk_hkex_ch14a_connected_eval",
            {
                "transaction_date": "2026-10-15",
                "connected_level": "issuer_level",
                "is_normal_commercial_terms_or_better": True,
                "consideration_cents": cons_cents,
                "issuer_market_cap_5d_avg_cents": 20_000_000_000,
                "subject_assets_cents": 1_000_000_000,
                "issuer_total_assets_cents": 10_000_000_000,
            },
        )
        assert res["exemption_status"] == exp_status
        assert res["exemption_limb"] == exp_limb
        assert res["independent_shareholders_approval_required"] is exp_sh

    # 3. Continuing vs one-off annual review requirement + signed negative/spiking profits exclusion
    cont_partial = execute_tool(
        "hk_hkex_ch14a_connected_eval",
        {
            "transaction_date": "2026-10-15",
            "connected_level": "issuer_level",
            "is_normal_commercial_terms_or_better": True,
            "is_continuing": True,
            "consideration_cents": 500_000_000,
            "issuer_market_cap_5d_avg_cents": 20_000_000_000,
            "subject_assets_cents": 300_000_000,
            "issuer_total_assets_cents": 10_000_000_000,
            "subject_profits_cents": -900_000_000,
            "issuer_profits_cents": 100_000_000,
        },
    )
    assert cont_partial["exemption_status"] == "partially_exempt"
    assert cont_partial["exemption_limb"] == "lr_14a_76_2_a"
    assert cont_partial["annual_review_required"] is True
    assert cont_partial["profits_ratio_excluded_under_14a76"] is True

    # 4. Carve-outs: non-normal commercial terms, new securities issue, pre-2024-06-11 regime, and LR 14A.101 rescue
    non_normal = execute_tool(
        "hk_hkex_ch14a_connected_eval",
        {
            "transaction_date": "2026-10-15",
            "connected_level": "subsidiary_only",
            "is_normal_commercial_terms_or_better": False,
            "board_and_ined_fairness_confirmed": True,
            "consideration_cents": 1_000,
            "issuer_market_cap_5d_avg_cents": 50_000_000_000,
            "subject_assets_cents": 1_000,
            "issuer_total_assets_cents": 50_000_000_000,
        },
    )
    assert non_normal["lr14a_76_de_minimis_eligible"] is False
    assert non_normal["ineligibility_reason"] == "not_normal_commercial_terms_or_better"
    assert non_normal["exemption_status"] == "non_exempt"

    pre_2024_new_issue = execute_tool(
        "hk_hkex_ch14a_connected_eval",
        {
            "transaction_date": "2024-06-10",
            "connected_level": "issuer_level",
            "is_normal_commercial_terms_or_better": True,
            "involves_issuer_new_securities_issue": True,
            "consideration_cents": 10_000_000,
            "issuer_market_cap_5d_avg_cents": 50_000_000_000,
            "subject_assets_cents": 10_000_000,
            "issuer_total_assets_cents": 50_000_000_000,
            "consideration_shares_acquired_or_referenced": 10_000,
            "issuer_issued_shares_excl_treasury": 100_000_000,
        },
    )
    assert pre_2024_new_issue["regime_applied"] == "pre_2024-06-11"
    assert pre_2024_new_issue["lr14a_76_de_minimis_eligible"] is False
    assert pre_2024_new_issue["ineligibility_reason"] == "issuer_new_securities_issue"
    assert pre_2024_new_issue["exemption_status"] == "non_exempt"

    consideration_share_carveout = execute_tool(
        "hk_hkex_ch14a_connected_eval",
        {
            "transaction_date": "2026-10-15",
            "connected_level": "issuer_level",
            "is_normal_commercial_terms_or_better": True,
            "involves_issuer_new_securities_issue": False,
            "consideration_cents": 10_000_000,
            "issuer_market_cap_5d_avg_cents": 50_000_000_000,
            "subject_assets_cents": 10_000_000,
            "issuer_total_assets_cents": 50_000_000_000,
            "consideration_shares_acquired_or_referenced": 10_000,
            "issuer_issued_shares_excl_treasury": 100_000_000,
        },
    )
    assert consideration_share_carveout["lr14a_76_de_minimis_eligible"] is False
    assert consideration_share_carveout["ineligibility_reason"] == "issuer_new_securities_issue"
    assert consideration_share_carveout["exemption_status"] == "non_exempt"

    post_2024_treasury = execute_tool(
        "hk_hkex_ch14a_connected_eval",
        {
            "transaction_date": "2024-06-11",
            "connected_level": "issuer_level",
            "is_normal_commercial_terms_or_better": True,
            "consideration_cents": 10_000_000,
            "issuer_market_cap_5d_avg_cents": 50_000_000_000,
            "subject_assets_cents": 10_000_000,
            "issuer_total_assets_cents": 50_000_000_000,
            "treasury_shares_transferred": 10_000,
            "issuer_issued_shares_excl_treasury": 100_000_000,
        },
    )
    assert post_2024_treasury["regime_applied"] == "2024-06-11_treasury_shares"
    assert post_2024_treasury["lr14a_76_de_minimis_eligible"] is False
    assert post_2024_treasury["ineligibility_reason"] == "post_2024_06_11_treasury_share_transfer"
    assert post_2024_treasury["exemption_status"] == "non_exempt"

    sub_101 = execute_tool(
        "hk_hkex_ch14a_connected_eval",
        {
            "transaction_date": "2026-12-01",
            "connected_level": "subsidiary_only",
            "is_normal_commercial_terms_or_better": True,
            "board_and_ined_fairness_confirmed": True,
            "is_continuing": True,
            "consideration_cents": 5_000_000_000,
            "issuer_market_cap_5d_avg_cents": 10_000_000_000,
            "subject_assets_cents": 4_000_000_000,
            "issuer_total_assets_cents": 10_000_000_000,
        },
    )
    assert sub_101["exemption_status"] == "partially_exempt"
    assert sub_101["exemption_limb"] == "lr_14a_101"
    assert sub_101["annual_review_required"] is True
    assert sub_101["circular_and_ifa_required"] is False
    assert sub_101["independent_shareholders_approval_required"] is False


def test_hkex_ch14a_http_422_bad_input_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        base = {
            "transaction_date": "2026-10-15",
            "connected_level": "issuer_level",
            "is_normal_commercial_terms_or_better": True,
            "consideration_cents": 100_000_000,
            "issuer_market_cap_5d_avg_cents": 10_000_000_000,
            "subject_assets_cents": 100_000_000,
            "issuer_total_assets_cents": 10_000_000_000,
        }
        bad_payloads = [
            {**base, "transaction_date": "2026-02-30"},
            {**base, "connected_level": "associate_only"},
            {k: v for k, v in base.items() if k != "is_normal_commercial_terms_or_better"},
            {**base, "is_normal_commercial_terms_or_better": "true"},
            {**base, "consideration_cents": -1},
            {**base, "consideration_cents": True},
            {**base, "consideration_cents": 123.45},
            {**base, "issuer_market_cap_5d_avg_cents": 0},
            {**base, "issuer_total_assets_cents": 0},
            {**base, "subject_revenue_cents": 5_000_000, "issuer_revenue_cents": 0, "revenue_not_applicable": False},
            {**base, "consideration_shares_acquired_or_referenced": 10_000, "issuer_issued_shares_excl_treasury": 0},
            {**base, "treasury_shares_transferred": 10_000, "issuer_issued_shares_excl_treasury": 0},
            {
                **base,
                "transaction_date": "2024-06-10",
                "treasury_shares_transferred": 10_000,
                "issuer_issued_shares_excl_treasury": 100_000_000,
            },
            {**base, "subject_profits_cents": True},
        ]
        for bad in bad_payloads:
            resp = client.post("/v1/eval/hk_hkex_ch14a_connected_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
