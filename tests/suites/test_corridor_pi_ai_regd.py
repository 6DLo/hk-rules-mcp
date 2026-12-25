"""Boundary sweeps, ?packs=funds discovery, tier step-down honesty, and 422 validation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.corridor_pi_ai_regd import CORRIDOR_LEAN_THEOREMS


def test_corridors_pack_discovery_and_tier_stepdown_honesty() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post("/mcp?packs=funds", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert resp.status_code == 200
        names = {t["name"] for t in resp.json()["result"]["tools"]}
        assert "hk_corridor_private_placement_eval" in names
        assert "hk_stamp_duty_eval" not in names

        manifest = execute_tool("hk_rules_manifest", {"pack": "funds"})
        assert "hk_corridor_private_placement_eval" in manifest["packs"]["funds"]
        assert "hk_pi_private_placement_eval" in manifest["packs"]["funds"]
        assert "hk_corridor_private_placement_eval" in manifest["tools"]

        res = execute_tool(
            "hk_corridor_private_placement_eval",
            {
                "hk": {"assessment_date": "2026-09-01", "investor_type": "individual", "own_portfolio_cents": 800_000_000},
                "sg": {"assessment_date": "2026-09-01", "investor_type": "individual", "other_non_financial_net_assets_cents": 200_000_000, "opted_in": True},
                "us": {"investor_type": "individual", "non_residence_assets_cents": 100_000_000},
            },
        )
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(CORRIDOR_LEAN_THEOREMS)
        assert res["lean_theorem_kinds"]
        assert set(res["lean_theorem_kinds"]) == set(res["lean_theorems"])
        assert res["per_jurisdiction"]["HK"]["verification_tier"] == "tier3_lean4_proved"
        assert res["per_jurisdiction"]["SG"]["verification_tier"] == "tier3_lean4_proved"
        assert res["per_jurisdiction"]["US"]["verification_tier"] == "tier3_lean4_proved"
        direct_hk = execute_tool(
            "hk_pi_private_placement_eval",
            {"assessment_date": "2026-09-01", "investor_type": "individual", "own_portfolio_cents": 800_000_000},
        )
        assert res["per_jurisdiction"]["HK"]["lean_theorem_kinds"] == direct_hk["lean_theorem_kinds"]
        assert res["qualified_investor_jurisdictions"] == ["HK"]
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


@pytest.mark.parametrize(
    ("hk_cents", "sg_npa_cents", "us_nw_cents", "expected_inv"),
    [
        (799_999_999, 200_000_000, 100_000_000, []),
        (800_000_000, 200_000_000, 100_000_000, ["HK"]),
        (800_000_000, 200_000_001, 100_000_001, ["HK", "SG", "US"]),
    ],
)
def test_corridor_comparator_asymmetry_cliffs(
    hk_cents: int, sg_npa_cents: int, us_nw_cents: int, expected_inv: list[str]
) -> None:
    res = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": "2026-09-01", "investor_type": "individual", "own_portfolio_cents": hk_cents},
            "sg": {"assessment_date": "2026-09-01", "investor_type": "individual", "other_non_financial_net_assets_cents": sg_npa_cents, "opted_in": True},
            "us": {"investor_type": "individual", "non_residence_assets_cents": us_nw_cents},
        },
    )
    assert res["qualified_investor_jurisdictions"] == expected_inv


def test_corridor_fail_closed_defaults_and_506c_doc_method() -> None:
    # 1. Six qualification booleans default to False (fail closed)
    res_sg_joint = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "sg": {
                "assessment_date": "2026-09-01",
                "investor_type": "individual",
                "other_non_financial_net_assets_cents": 250_000_000,
                "opted_in": True,
                "is_joint_account": True,
                # all_joint_holders_opted_in omitted -> False
                # all_other_offerees_effective_ai omitted -> False
                "total_offerees_12m": 60,
                "total_purchasers_12m": 10,
            },
            "us": {
                "investor_type": "individual",
                "income_year1_cents": 25_000_000,
                "income_year2_cents": 25_000_000,
                # expects_current_year_income_threshold omitted -> False
                "credential": "series_7",
                # credential_in_good_standing omitted -> False
                "other_non_accredited_purchasers_90d": 5,
                # all_non_accredited_purchasers_sophisticated omitted -> False
            },
        },
    )
    assert res_sg_joint["per_jurisdiction"]["SG"]["is_effective_accredited_investor"] is False
    assert "sfa_s275_accredited_only" not in res_sg_joint["per_jurisdiction"]["SG"]["matched_sfa_exemptions"]
    assert res_sg_joint["per_jurisdiction"]["US"]["is_accredited_investor"] is False
    assert res_sg_joint["per_jurisdiction"]["US"]["reg_d_506_exempt"] is False

    res_us_trust = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "sg": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "us": {
                "investor_type": "trust",
                "entity_or_trust_assets_cents": 600_000_000,
                # trust_directed_by_sophisticated_person omitted -> False
            },
        },
    )
    assert res_us_trust["per_jurisdiction"]["US"]["is_accredited_investor"] is False

    # 2. Rule 506(c) tax/brokerage docs only valid for natural persons (individual)
    for inv_type, expect_exempt in (("individual", True), ("entity", False), ("trust", False)):
        us_args: dict[str, object] = {
            "investor_type": inv_type,
            "uses_general_solicitation": True,
            "verification_method": "rule506c_tax_or_brokerage_docs",
        }
        if inv_type == "individual":
            us_args["non_residence_assets_cents"] = 200_000_000
        elif inv_type == "entity":
            us_args["entity_or_trust_assets_cents"] = 600_000_000
        else:
            us_args["entity_or_trust_assets_cents"] = 600_000_000
            us_args["trust_directed_by_sophisticated_person"] = True
        r = execute_tool(
            "hk_corridor_private_placement_eval",
            {
                "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
                "sg": {"assessment_date": "2026-09-01", "investor_type": "individual"},
                "us": us_args,
            },
        )
        assert r["per_jurisdiction"]["US"]["is_accredited_investor"] is True
        assert r["per_jurisdiction"]["US"]["reg_d_506_exempt"] is expect_exempt


@pytest.mark.parametrize(
    ("eval_date", "expected_dpt"),
    [
        ("2024-10-03", 60_000_000),
        ("2024-10-04", 20_000_000),
    ],
)
def test_sg_dpt_haircut_cutoff_cliff(eval_date: str, expected_dpt: int) -> None:
    res = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": eval_date, "investor_type": "individual"},
            "sg": {"assessment_date": eval_date, "investor_type": "individual", "dpt_market_value_cents": 60_000_000},
            "us": {"investor_type": "individual"},
        },
    )
    assert res["per_jurisdiction"]["SG"]["counted_dpt_cents"] == expected_dpt


@pytest.mark.parametrize(
    ("nfa_cents", "income_cents", "expect_nfa", "expect_inc"),
    [
        (99_999_999, 29_999_999, False, False),
        (100_000_000, 30_000_000, False, True),
        (100_000_001, 30_000_001, True, True),
    ],
)
def test_sg_nfa_and_income_boundary_sweeps(
    nfa_cents: int, income_cents: int, expect_nfa: bool, expect_inc: bool
) -> None:
    r_nfa = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "sg": {
                "assessment_date": "2026-09-01",
                "investor_type": "individual",
                "net_financial_assets_cents": nfa_cents,
                "opted_in": True,
            },
            "us": {"investor_type": "individual"},
        },
    )
    assert ("sfa_s4a_nfa_gt_1m_sgd" in r_nfa["per_jurisdiction"]["SG"]["ai_qualifying_routes"]) is expect_nfa

    r_inc = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "sg": {
                "assessment_date": "2026-09-01",
                "investor_type": "individual",
                "annual_income_12m_cents": income_cents,
                "opted_in": True,
            },
            "us": {"investor_type": "individual"},
        },
    )
    assert ("sfa_s4a_income_gte_300k_sgd" in r_inc["per_jurisdiction"]["SG"]["ai_qualifying_routes"]) is expect_inc


@pytest.mark.parametrize(
    ("offerees", "purchasers", "expect_s272b"),
    [
        (50, 50, True),
        (51, 50, False),
    ],
)
def test_sg_s272b_50_offeree_cap_cliff(offerees: int, purchasers: int, expect_s272b: bool) -> None:
    res = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "sg": {
                "assessment_date": "2026-09-01",
                "investor_type": "individual",
                "total_offerees_12m": offerees,
                "total_purchasers_12m": purchasers,
            },
            "us": {"investor_type": "individual"},
        },
    )
    assert ("sfa_s272b_max_50_offerees" in res["per_jurisdiction"]["SG"]["matched_sfa_exemptions"]) is expect_s272b


def test_sg_s272b_fails_closed_when_offeree_counts_omitted() -> None:
    res = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "sg": {
                "assessment_date": "2026-09-01",
                "investor_type": "individual",
            },
            "us": {"investor_type": "individual"},
        },
    )
    sg = res["per_jurisdiction"]["SG"]
    assert "sfa_s272b_max_50_offerees" not in sg["matched_sfa_exemptions"]
    assert sg["prospectus_exempt"] is False
    assert sg["offerees_counted_not_purchasers"] is False


@pytest.mark.parametrize(
    ("assets", "liabs", "fmv", "mtg", "inc_60d", "expected_deduction", "expected_nw"),
    [
        # Underwater after 60d increase: F=1.5M, P=1.3M, inc=0.5M (D=1.8M) -> 0.3M + 0.2M = 0.5M
        (200_000_000, 0, 150_000_000, 180_000_000, 50_000_000, 50_000_000, 150_000_000),
        # Already underwater before 60d increase: F=1.5M, P=1.6M, inc=0.2M (D=1.8M) -> 0.3M + 0 = 0.3M
        (200_000_000, 0, 150_000_000, 180_000_000, 20_000_000, 30_000_000, 170_000_000),
        # Not underwater (matches benchmark pp_07): F=1.5M, P=0.6M, inc=0.3M (D=0.9M) -> 0 + 0.3M = 0.3M
        (135_000_000, 20_000_000, 150_000_000, 90_000_000, 30_000_000, 30_000_000, 85_000_000),
    ],
)
def test_us_primary_residence_liability_no_double_count(
    assets: int,
    liabs: int,
    fmv: int,
    mtg: int,
    inc_60d: int,
    expected_deduction: int,
    expected_nw: int,
) -> None:
    res = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "sg": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "us": {
                "investor_type": "individual",
                "non_residence_assets_cents": assets,
                "non_residence_liabilities_cents": liabs,
                "primary_residence_fmv_cents": fmv,
                "primary_residence_mortgage_cents": mtg,
                "mortgage_incurred_within_60d_non_acquisition_cents": inc_60d,
            },
        },
    )
    us = res["per_jurisdiction"]["US"]
    assert us["residence_debt_deduction_cents"] == expected_deduction
    assert us["counted_net_worth_cents"] == expected_nw


@pytest.mark.parametrize(
    ("other_non_acc", "expect_exempt"),
    [
        (33, True),   # +1 non-accredited subject = 34
        (34, True),   # +1 = 35 (cap)
        (35, False),  # +1 = 36 (over cap)
    ],
)
def test_us_rule506b_35_purchaser_cap_cliff(other_non_acc: int, expect_exempt: bool) -> None:
    res = execute_tool(
        "hk_corridor_private_placement_eval",
        {
            "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "sg": {"assessment_date": "2026-09-01", "investor_type": "individual"},
            "us": {
                "investor_type": "individual",
                "other_non_accredited_purchasers_90d": other_non_acc,
                "all_non_accredited_purchasers_sophisticated": True,
            },
        },
    )
    assert res["per_jurisdiction"]["US"]["reg_d_506_exempt"] is expect_exempt


def test_corridor_http_422_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        for bad in (
            {"hk": "not_an_object", "sg": {}, "us": {}},
            {
                "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
                "sg": {"assessment_date": "2026-09-01", "investor_type": "individual"},
                "us": {
                    "investor_type": "individual",
                    "primary_residence_mortgage_cents": 10_000_000,
                    "mortgage_incurred_within_60d_non_acquisition_cents": 20_000_000,
                },
            },
            # Missing pair partner: total_offerees_12m without total_purchasers_12m
            {
                "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
                "sg": {"assessment_date": "2026-09-01", "investor_type": "individual", "total_offerees_12m": 50},
                "us": {"investor_type": "individual"},
            },
            # Missing pair partner: total_purchasers_12m without total_offerees_12m
            {
                "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
                "sg": {"assessment_date": "2026-09-01", "investor_type": "individual", "total_purchasers_12m": 10},
                "us": {"investor_type": "individual"},
            },
            # purchasers > offerees
            {
                "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
                "sg": {
                    "assessment_date": "2026-09-01",
                    "investor_type": "individual",
                    "total_offerees_12m": 10,
                    "total_purchasers_12m": 11,
                },
                "us": {"investor_type": "individual"},
            },
            # Explicit null in pair (single and both)
            {
                "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
                "sg": {
                    "assessment_date": "2026-09-01",
                    "investor_type": "individual",
                    "total_offerees_12m": 10,
                    "total_purchasers_12m": None,
                },
                "us": {"investor_type": "individual"},
            },
            {
                "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
                "sg": {
                    "assessment_date": "2026-09-01",
                    "investor_type": "individual",
                    "total_offerees_12m": None,
                    "total_purchasers_12m": None,
                },
                "us": {"investor_type": "individual"},
            },
        ):
            r = client.post("/v1/eval/hk_corridor_private_placement_eval", json=bad)
            assert r.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
