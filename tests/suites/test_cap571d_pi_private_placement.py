"""Tier 2 boundary sweeps, ?packs=funds discovery, and HTTP 422 tests for Cap. 571D & Cap. 32 Sch. 17."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool


def test_cap571d_funds_pack_discovery_and_pi_entity_cliffs() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        funds_resp = client.post(
            "/mcp?packs=funds",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert funds_resp.status_code == 200
        funds_names = {t["name"] for t in funds_resp.json()["result"]["tools"]}
        assert "hk_pi_private_placement_eval" in funds_names
        assert "hk_stamp_duty_eval" not in funds_names

        manifest_funds = execute_tool("hk_rules_manifest", {"pack": "funds"})
        assert "hk_pi_private_placement_eval" in manifest_funds["tools"]

        # Cutoff date exact boundary: 2018-07-13 passes
        cutoff_ok = execute_tool(
            "hk_pi_private_placement_eval",
            {
                "assessment_date": "2018-07-13",
                "investor_type": "individual",
                "own_portfolio_cents": 800_000_000,
            },
        )
        assert cutoff_ok["ok"] is True
        assert cutoff_ok["is_professional_investor"] is True
        assert cutoff_ok["pi_qualification_limb"] == "cap571d_s5_individual_8m"
        assert cutoff_ok["fact_provenance"][0]["file"] == "facts/cap571d_pi_private_placement.json"

        # Individual s.5 HK$8M boundary sweep (real estate strictly 0% excluded)
        for cents, expected_pi, expected_limb in (
            (799_999_999, False, "none"),
            (800_000_000, True, "cap571d_s5_individual_8m"),
            (800_000_001, True, "cap571d_s5_individual_8m"),
        ):
            r = execute_tool(
                "hk_pi_private_placement_eval",
                {
                    "assessment_date": "2026-10-01",
                    "investor_type": "individual",
                    "own_portfolio_cents": cents,
                    "real_estate_net_equity_cents": 10_000_000_000,
                },
            )
            assert r["real_estate_excluded_from_portfolio"] is True
            assert r["attributable_portfolio_cents"] == cents
            assert r["pi_portfolio_threshold_cents"] == 800_000_000
            assert r["pi_total_assets_threshold_cents"] is None
            assert r["is_professional_investor"] is expected_pi
            assert r["pi_qualification_limb"] == expected_limb

        # Trust corporation s.4: NO HK$8M portfolio limb, only HK$40M total assets
        for assets_cents, expected_pi, expected_limb in (
            (3_999_999_999, False, "none"),
            (4_000_000_000, True, "cap571d_s4_trust_40m"),
            (4_000_000_001, True, "cap571d_s4_trust_40m"),
        ):
            r = execute_tool(
                "hk_pi_private_placement_eval",
                {
                    "assessment_date": "2026-10-01",
                    "investor_type": "trust_corporation",
                    "own_portfolio_cents": 1_000_000_000,
                    "entity_total_assets_cents": assets_cents,
                },
            )
            assert r["pi_portfolio_threshold_cents"] is None
            assert r["pi_total_assets_threshold_cents"] == 4_000_000_000
            assert r["is_professional_investor"] is expected_pi
            assert r["pi_qualification_limb"] == expected_limb

        # Corporation s.6 portfolio, total assets, and IHC limbs
        for own_cents, assets_cents, expected_pi, expected_limb in (
            (799_999_999, 3_999_999_999, False, "none"),
            (800_000_000, 3_999_999_999, True, "cap571d_s6_corp_8m_portfolio"),
            (799_999_999, 4_000_000_000, True, "cap571d_s6_corp_40m_assets"),
            (800_000_000, 4_000_000_000, True, "cap571d_s6_corp_8m_portfolio"),
        ):
            r = execute_tool(
                "hk_pi_private_placement_eval",
                {
                    "assessment_date": "2026-10-01",
                    "investor_type": "corporation",
                    "own_portfolio_cents": own_cents,
                    "entity_total_assets_cents": assets_cents,
                },
            )
            assert r["pi_portfolio_threshold_cents"] == 800_000_000
            assert r["pi_total_assets_threshold_cents"] == 4_000_000_000
            assert r["is_professional_investor"] is expected_pi
            assert r["pi_qualification_limb"] == expected_limb

        ihc_partial = execute_tool(
            "hk_pi_private_placement_eval",
            {
                "assessment_date": "2026-10-01",
                "investor_type": "corporation",
                "is_principal_investment_holding_corp": True,
                "wholly_owned_by_qualified_pis": False,
            },
        )
        assert ihc_partial["is_professional_investor"] is False
        assert ihc_partial["pi_qualification_limb"] == "none"

        ihc_s6b = execute_tool(
            "hk_pi_private_placement_eval",
            {
                "assessment_date": "2026-10-01",
                "investor_type": "corporation",
                "is_principal_investment_holding_corp": True,
                "wholly_owned_by_qualified_pis": True,
            },
        )
        assert ihc_s6b["is_professional_investor"] is True
        assert ihc_s6b["pi_qualification_limb"] == "cap571d_s6_pi_owned_ihc"

        ihc_s6c = execute_tool(
            "hk_pi_private_placement_eval",
            {
                "assessment_date": "2026-10-01",
                "investor_type": "corporation",
                "wholly_owns_parent_or_sub_of_qualified_corp_pi": True,
            },
        )
        assert ihc_s6c["is_professional_investor"] is True
        assert ihc_s6c["pi_qualification_limb"] == "cap571d_s6_pi_owned_ihc"

        # Partnership s.7 portfolio & total assets limbs (and no individual joint-account aggregation)
        for own_cents, assets_cents, expected_pi, expected_limb in (
            (799_999_999, 3_999_999_999, False, "none"),
            (800_000_000, 3_999_999_999, True, "cap571d_s7_partnership_8m_portfolio"),
            (799_999_999, 4_000_000_000, True, "cap571d_s7_partnership_40m_assets"),
        ):
            r = execute_tool(
                "hk_pi_private_placement_eval",
                {
                    "assessment_date": "2026-10-01",
                    "investor_type": "partnership",
                    "own_portfolio_cents": own_cents,
                    "family_joint_account_portfolio_cents": 500_000_000,
                    "associate_joint_account_portfolio_cents": 500_000_000,
                    "entity_total_assets_cents": assets_cents,
                },
            )
            assert r["counted_associate_joint_cents"] == 0
            assert r["attributable_portfolio_cents"] == own_cents
            assert r["is_professional_investor"] is expected_pi
            assert r["pi_qualification_limb"] == expected_limb
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap571d_associate_joint_prime_division_and_bps_rounding() -> None:
    # Prime N=3 and N=7 integer floor division when no written share agreement
    r3 = execute_tool(
        "hk_pi_private_placement_eval",
        {
            "assessment_date": "2026-10-01",
            "investor_type": "individual",
            "associate_joint_account_portfolio_cents": 1_000_000_000,
            "associate_joint_holder_count": 3,
            "has_associate_written_share_agreement": False,
            "associate_written_share_bps": 9_000,
        },
    )
    assert r3["counted_associate_joint_cents"] == 333_333_333
    assert r3["attributable_portfolio_cents"] == 333_333_333

    r7 = execute_tool(
        "hk_pi_private_placement_eval",
        {
            "assessment_date": "2026-10-01",
            "investor_type": "individual",
            "own_portfolio_cents": 657_142_858,
            "associate_joint_account_portfolio_cents": 1_000_000_000,
            "associate_joint_holder_count": 7,
        },
    )
    assert r7["counted_associate_joint_cents"] == 142_857_142
    assert r7["attributable_portfolio_cents"] == 800_000_000
    assert r7["is_professional_investor"] is True

    # Written share agreement in bps uses exact floor division (// 10_000)
    r_bps = execute_tool(
        "hk_pi_private_placement_eval",
        {
            "assessment_date": "2026-10-01",
            "investor_type": "individual",
            "associate_joint_account_portfolio_cents": 10_001,
            "associate_joint_holder_count": 7,
            "has_associate_written_share_agreement": True,
            "associate_written_share_bps": 3_333,
        },
    )
    assert r_bps["counted_associate_joint_cents"] == 3_333


def test_cap32_sch17_safe_harbour_cliffs_and_toggle() -> None:
    # Offeree count cliffs: 0, 1, 50, 51 (with min_sub < 500k and offer = 0)
    for count, expected_harbours, expected_exempt in (
        (0, ["pi_only", "max_50_offerees"], True),
        (1, ["max_50_offerees"], True),
        (50, ["max_50_offerees"], True),
        (51, [], False),
    ):
        r = execute_tool(
            "hk_pi_private_placement_eval",
            {
                "assessment_date": "2026-10-01",
                "investor_type": "individual",
                "non_pi_offerees_12m_count": count,
                "min_subscription_per_investor_cents": 49_999_999,
                "total_offer_consideration_12m_cents": 0,
            },
        )
        assert r["matched_sch17_safe_harbours"] == expected_harbours
        assert r["prospectus_exempt"] is expected_exempt

    # Minimum denomination cliff: 49,999,999 vs 50,000,000
    for min_sub, expected_harbours, expected_exempt in (
        (49_999_999, [], False),
        (50_000_000, ["min_500k_denomination"], True),
    ):
        r = execute_tool(
            "hk_pi_private_placement_eval",
            {
                "assessment_date": "2026-10-01",
                "investor_type": "individual",
                "non_pi_offerees_12m_count": 51,
                "min_subscription_per_investor_cents": min_sub,
                "total_offer_consideration_12m_cents": 0,
            },
        )
        assert r["matched_sch17_safe_harbours"] == expected_harbours
        assert r["prospectus_exempt"] is expected_exempt

    # Small offer 12m total consideration cliff: 0 (no trigger), 1, 500_000_000, 500_000_001
    for total_offer, expected_harbours, expected_exempt in (
        (0, [], False),
        (1, ["max_5m_total_offer"], True),
        (500_000_000, ["max_5m_total_offer"], True),
        (500_000_001, [], False),
    ):
        r = execute_tool(
            "hk_pi_private_placement_eval",
            {
                "assessment_date": "2026-10-01",
                "investor_type": "individual",
                "non_pi_offerees_12m_count": 51,
                "min_subscription_per_investor_cents": 49_999_999,
                "total_offer_consideration_12m_cents": total_offer,
            },
        )
        assert r["matched_sch17_safe_harbours"] == expected_harbours
        assert r["prospectus_exempt"] is expected_exempt

    # evaluate_private_placement=False suppresses all Sch. 17 safe harbours
    disabled = execute_tool(
        "hk_pi_private_placement_eval",
        {
            "assessment_date": "2026-10-01",
            "investor_type": "individual",
            "own_portfolio_cents": 900_000_000,
            "evaluate_private_placement": False,
            "non_pi_offerees_12m_count": 0,
            "min_subscription_per_investor_cents": 50_000_000,
            "total_offer_consideration_12m_cents": 100_000_000,
        },
    )
    assert disabled["is_professional_investor"] is True
    assert disabled["matched_sch17_safe_harbours"] == []
    assert disabled["prospectus_exempt"] is False


def test_cap571d_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        base = {"assessment_date": "2026-10-01", "investor_type": "individual"}
        bad_bodies = [
            {"investor_type": "individual"},
            {"assessment_date": "2026-10-01"},
            {**base, "assessment_date": "2018-07-12"},
            {**base, "assessment_date": "2026-02-30"},
            {**base, "assessment_date": 20261001},
            {**base, "investor_type": "charity"},
            {**base, "own_portfolio_cents": -1},
            {**base, "own_portfolio_cents": 800000000.0},
            {**base, "own_portfolio_cents": True},
            {**base, "real_estate_net_equity_cents": -1},
            {**base, "family_joint_account_portfolio_cents": -1},
            {**base, "associate_joint_account_portfolio_cents": -1},
            {**base, "associate_joint_holder_count": 1},
            {**base, "has_associate_written_share_agreement": "yes"},
            {**base, "associate_written_share_bps": -1},
            {**base, "associate_written_share_bps": 10_001},
            {**base, "wholly_owned_ihc_portfolio_cents": -1},
            {**base, "entity_total_assets_cents": -1},
            {**base, "non_pi_offerees_12m_count": -1},
            {**base, "min_subscription_per_investor_cents": -1},
            {**base, "total_offer_consideration_12m_cents": -1},
        ]
        for bad_body in bad_bodies:
            resp = client.post("/v1/eval/hk_pi_private_placement_eval", json=bad_body)
            assert resp.status_code == 422, f"Expected 422 for {bad_body}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
