"""Unit, boundary-sweep, monotonicity, and HTTP 422 tests for Cap. 112 Special Corporate Regimes (#189)."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap112_special_regimes import (
    LEAN_THEOREMS,
    PACK,
    STATUTORY_CUTOFFS,
    VERIFICATION_TIER,
)

TOOL = "hk_corporate_concession_eval"


def test_plugin_metadata_and_tier3() -> None:
    assert PACK == "accounting"
    assert VERIFICATION_TIER == "tier3_lean4_proved"
    assert len(LEAN_THEOREMS) == 13
    assert STATUTORY_CUTOFFS["cap112_qctc_2016_commencement"] == "2016-04-01"
    assert STATUTORY_CUTOFFS["cap112_aircraft_leasing_ord9_2017_commencement"] == "2017-04-01"
    assert STATUTORY_CUTOFFS["cap112_ship_leasing_ord5_2020_commencement"] == "2020-04-01"
    assert STATUTORY_CUTOFFS["cap112_aircraft_leasing_2024_reform"] == "2023-04-01"
    assert STATUTORY_CUTOFFS["cap112_ship_leasing_2026_reform"] == "2025-04-01"

    res = execute_tool(TOOL, {"regime": "qctc", "year_of_assessment_start": 2025})
    assert res["ok"] is True
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert len(res["fact_provenance"]) == 1
    assert res["fact_provenance"][0]["file"] == "facts/cap112_special_regimes.json"


def test_qctc_fi_cmc_and_75pct_boundary_sweep() -> None:
    fi = execute_tool(
        TOOL,
        {"regime": "qctc", "year_of_assessment_start": 2025, "is_financial_institution": True},
    )
    assert fi["qctc_gate_met"] is False
    assert fi["concession_eligible"] is False
    assert fi["applied_tax_rate_bps"] == 1650

    no_cmc = execute_tool(
        TOOL,
        {"regime": "qctc", "year_of_assessment_start": 2025, "central_mgmt_control_in_hk": False},
    )
    assert no_cmc["qctc_gate_met"] is False
    assert no_cmc["applied_tax_rate_bps"] == 1650

    # Safe harbour 75% threshold - 1 / threshold / threshold + 1 (on HK$4,000,000 = 400_000_000 cents)
    for delta, expected in ((-1, False), (0, True), (1, True)):
        ctp = 300_000_000 + delta
        res = execute_tool(
            TOOL,
            {
                "regime": "qctc",
                "year_of_assessment_start": 2025,
                "qctc_track": "safe_harbour_1yr",
                "qctc_ctp_cents": ctp,
                "qctc_total_profits_cents": 400_000_000,
                "qctc_cta_cents": 300_000_000,
                "qctc_total_assets_cents": 400_000_000,
            },
        )
        assert res["qctc_ctp_safe_harbour_met"] is expected
        assert res["concession_eligible"] is expected
        assert res["applied_tax_rate_bps"] == (825 if expected else 1650)

    # Zero denominator never qualifies
    zero_den = execute_tool(
        TOOL,
        {
            "regime": "qctc",
            "year_of_assessment_start": 2025,
            "qctc_track": "safe_harbour_3yr",
            "qctc_ctp_cents": 100,
            "qctc_total_profits_cents": 0,
            "qctc_cta_cents": 100,
            "qctc_total_assets_cents": 100,
        },
    )
    assert zero_den["qctc_ctp_safe_harbour_met"] is False
    assert zero_den["concession_eligible"] is False


def test_aircraft_leasing_substance_and_20pct_base_gates() -> None:
    # Aircraft lessor OPEX boundary sweep around HK$2M (200_000_000 cents)
    for opex, expected in ((199_999_999, False), (200_000_000, True), (200_000_001, True)):
        res = execute_tool(
            TOOL,
            {
                "regime": "aircraft_lessor",
                "year_of_assessment_start": 2024,
                "hk_fte_count": 1,
                "hk_opex_cents": opex,
            },
        )
        assert res["substance_met"] is expected
        assert res["concession_eligible"] is expected

    # Aircraft leasing manager FTE & OPEX sweep (2 FTE, HK$1M)
    for fte, opex, expected in (
        (1, 100_000_000, False),
        (2, 99_999_999, False),
        (2, 100_000_000, True),
        (3, 150_000_000, True),
    ):
        res = execute_tool(
            TOOL,
            {
                "regime": "aircraft_leasing_manager",
                "year_of_assessment_start": 2025,
                "hk_fte_count": fte,
                "hk_opex_cents": opex,
            },
        )
        assert res["substance_met"] is expected

    # Pre-YA 2023/24 wet lease rejected under pre-2024 regime, accepted from YA 2023/24
    wet_2022 = execute_tool(
        TOOL,
        {"regime": "aircraft_lessor", "year_of_assessment_start": 2022, "lease_type": "wet_lease"},
    )
    assert wet_2022["lease_type_eligible"] is False
    assert wet_2022["concession_eligible"] is False

    wet_2023 = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2023,
            "lease_type": "wet_lease",
            "hk_fte_count": 1,
            "hk_opex_cents": 200_000_000,
        },
    )
    assert wet_2023["lease_type_eligible"] is True
    assert wet_2023["eligible_for_20pct_tax_base"] is False
    assert wet_2023["concession_eligible"] is True

    # Connected person unclawedback foreign allowance blocks 20% tax base
    blocked = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2024,
            "hk_fte_count": 1,
            "hk_opex_cents": 200_000_000,
            "acquired_before_ya_2023_24": True,
            "used_in_qualifying_before_ya_2023_24": True,
            "connected_person_unclawedback_foreign_allowance": True,
        },
    )
    assert blocked["eligible_for_20pct_tax_base"] is False


def test_associated_interest_deduction_gates() -> None:
    base = {
        "regime": "aircraft_lessor",
        "year_of_assessment_start": 2025,
        "qualifying_profits_cents": 500_000_000,
        "hk_fte_count": 1,
        "hk_opex_cents": 200_000_000,
        "associated_interest_paid_cents": 100_000_000,
        "lender_is_non_hk_associate": True,
        "lender_is_beneficial_owner": True,
    }
    # Rate boundary around 825 bps
    low = execute_tool(TOOL, {**base, "lender_overseas_tax_rate_bps": 824, "lender_tax_actually_paid": True})
    assert low["interest_deduction_status"] == "disallowed_below_reference_tax_rate"
    assert low["deductible_interest_cents"] == 0

    exact = execute_tool(TOOL, {**base, "lender_overseas_tax_rate_bps": 825, "lender_tax_actually_paid": True})
    assert exact["interest_deduction_status"] == "allowed"
    assert exact["deductible_interest_cents"] == 100_000_000

    # Loss deferral vs plain unpaid tax
    deferred = execute_tool(
        TOOL,
        {**base, "lender_overseas_tax_rate_bps": 1000, "lender_tax_actually_paid": False, "lender_deferred_by_loss": True},
    )
    assert deferred["interest_deduction_status"] == "deferred_lender_loss"
    assert deferred["deductible_interest_cents"] == 0

    unpaid = execute_tool(
        TOOL,
        {**base, "lender_overseas_tax_rate_bps": 1000, "lender_tax_actually_paid": False, "lender_deferred_by_loss": False},
    )
    assert unpaid["interest_deduction_status"] == "disallowed_tax_not_paid"
    assert unpaid["deductible_interest_cents"] == 0


def test_ship_leasing_clawback_cap_and_manager_routing() -> None:
    # Disposal proceeds high enough to hit statutory cap
    capped = execute_tool(
        TOOL,
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2027,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "prior_da_granted_cents": 810_000_000,
            "disposal_consideration_cents": 1_200_000_000,
            "s14r2_completed_months": 14,
            "s14ra_completed_months": 32,
        },
    )
    assert capped["disposal_clawback_raw_cents"] == 834_782_608
    assert capped["disposal_clawback_cents"] == 810_000_000
    assert capped["disposal_clawback_capped"] is True

    # Ship lessor 0% substance boundary (HK$7.8M, 2 FTE)
    for opex, expected in ((779_999_999, False), (780_000_000, True)):
        res = execute_tool(
            TOOL,
            {
                "regime": "ship_lessor",
                "year_of_assessment_start": 2025,
                "hk_fte_count": 2,
                "hk_opex_cents": opex,
            },
        )
        assert res["substance_met"] is expected
        assert res["applied_tax_rate_bps"] == (0 if expected else 1650)

    # Ship manager associated 0% vs non-associated 8.25% vs pre-2025 15% ignored
    assoc = execute_tool(
        TOOL,
        {
            "regime": "ship_leasing_manager",
            "year_of_assessment_start": 2025,
            "hk_fte_count": 1,
            "hk_opex_cents": 100_000_000,
            "is_associated_management": True,
        },
    )
    assert assoc["applied_tax_rate_bps"] == 0

    non_assoc = execute_tool(
        TOOL,
        {
            "regime": "ship_leasing_manager",
            "year_of_assessment_start": 2025,
            "hk_fte_count": 1,
            "hk_opex_cents": 100_000_000,
            "is_associated_management": False,
        },
    )
    assert non_assoc["applied_tax_rate_bps"] == 825

    pre2025_e15 = execute_tool(
        TOOL,
        {
            "regime": "ship_leasing_manager",
            "year_of_assessment_start": 2024,
            "hk_fte_count": 1,
            "hk_opex_cents": 50_000_000,
            "elect_15pct_rate": True,
        },
    )
    assert pre2025_e15["elect_15pct_applied"] is False
    assert pre2025_e15["min_opex_cents_required"] == 100_000_000
    assert pre2025_e15["substance_met"] is False


def test_blind_review_regressions_lease_capex_pre2023_and_zero_ref_interest() -> None:
    # 1. Ship lessor s.14RA acquisition-cost deduction applies strictly to operating_lease
    for lease_type, expect_ded in (
        ("operating_lease", 1_000_000_000),
        ("wet_lease", 0),
        ("funding_lease", 0),
    ):
        ship = execute_tool(
            TOOL,
            {
                "regime": "ship_lessor",
                "year_of_assessment_start": 2025,
                "hk_fte_count": 2,
                "hk_opex_cents": 780_000_000,
                "lease_type": lease_type,
                "acquisition_cost_cents": 1_000_000_000,
            },
        )
        assert ship["capex_deduction_cents"] == expect_ded, lease_type

    # Aircraft funding_lease does not claim upfront aircraft acquisition-cost deduction
    air_funding = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2024,
            "hk_fte_count": 1,
            "hk_opex_cents": 200_000_000,
            "lease_type": "funding_lease",
            "acquisition_cost_cents": 600_000_000,
        },
    )
    assert air_funding["capex_deduction_cents"] == 0
    air_wet = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2024,
            "hk_fte_count": 1,
            "hk_opex_cents": 200_000_000,
            "lease_type": "wet_lease",
            "acquisition_cost_cents": 600_000_000,
        },
    )
    assert air_wet["capex_deduction_cents"] == 600_000_000

    # 2. Pre-YA 2023/24 aircraft operating lease gets 20% deemed tax base even with default False flags
    air_2022 = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2022,
            "qualifying_profits_cents": 1_000_000_000,
            "lease_type": "operating_lease",
        },
    )
    assert air_2022["concession_eligible"] is True
    assert air_2022["eligible_for_20pct_tax_base"] is True
    assert air_2022["assessable_profits_cents"] == 200_000_000
    assert air_2022["effective_rate_bps_on_base"] == 165
    assert air_2022["effective_tax_cents"] == 16_500_000

    # Still blocked when elected_actual_basis or connected_person_unclawedback_foreign_allowance is True
    air_2022_blocked = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2022,
            "qualifying_profits_cents": 1_000_000_000,
            "lease_type": "operating_lease",
            "connected_person_unclawedback_foreign_allowance": True,
        },
    )
    assert air_2022_blocked["eligible_for_20pct_tax_base"] is False

    # YA 2023/24+ still requires explicit acquired & used pre-2023/24 flags
    air_2023_default = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2023,
            "qualifying_profits_cents": 1_000_000_000,
            "hk_fte_count": 1,
            "hk_opex_cents": 200_000_000,
            "lease_type": "operating_lease",
        },
    )
    assert air_2023_default["eligible_for_20pct_tax_base"] is False

    # 3. 0% ship lessor skips lender_tax_actually_paid when interest_reference_rate_bps == 0,
    #    while still enforcing lender_is_beneficial_owner.
    ship_zero_int = execute_tool(
        TOOL,
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2025,
            "qualifying_profits_cents": 500_000_000,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "associated_interest_paid_cents": 100_000_000,
            "lender_is_non_hk_associate": True,
            "lender_overseas_tax_rate_bps": 0,
            "lender_tax_actually_paid": False,
            "lender_is_beneficial_owner": True,
        },
    )
    assert ship_zero_int["interest_reference_rate_bps"] == 0
    assert ship_zero_int["interest_deduction_status"] == "allowed"
    assert ship_zero_int["deductible_interest_cents"] == 100_000_000

    ship_zero_conduit = execute_tool(
        TOOL,
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2025,
            "qualifying_profits_cents": 500_000_000,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "associated_interest_paid_cents": 100_000_000,
            "lender_is_non_hk_associate": True,
            "lender_overseas_tax_rate_bps": 0,
            "lender_tax_actually_paid": False,
            "lender_is_beneficial_owner": False,
        },
    )
    assert ship_zero_conduit["interest_deduction_status"] == "disallowed_conduit_not_beneficial_owner"
    assert ship_zero_conduit["deductible_interest_cents"] == 0


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"regime": "unknown_regime", "year_of_assessment_start": 2025},
        {"regime": "qctc", "year_of_assessment_start": True},
        {"regime": "qctc", "year_of_assessment_start": 2025.0},
        {"regime": "qctc", "year_of_assessment_start": 2015},
        {"regime": "qctc", "year_of_assessment_start": 2025, "qualifying_profits_cents": -1},
        {"regime": "qctc", "year_of_assessment_start": 2025, "unexpected_key": 1},
        {"regime": "qctc", "year_of_assessment_start": 2025, "election_made": "yes"},
        {"regime": "qctc", "year_of_assessment_start": 2025, "governing_date": " 2025-06-01"},
        {"regime": "qctc", "year_of_assessment_start": 2025, "governing_date": "2025-02-30"},
        {"regime": "qctc", "year_of_assessment_start": 2025, "governing_date": None},
        {
            "regime": "aircraft_leasing_manager",
            "year_of_assessment_start": 2025,
            "years_in_hk_business": 1,
            "sh_qp_y0_cents": 101,
            "sh_tp_y0_cents": 100,
            "sh_qa_y0_cents": 50,
            "sh_ta_y0_cents": 100,
        },
        {
            "regime": "ship_leasing_manager",
            "year_of_assessment_start": 2025,
            "years_in_hk_business": 2,
            "sh_qp_y0_cents": 50,
            "sh_tp_y0_cents": 100,
            "sh_qa_y0_cents": 101,
            "sh_ta_y0_cents": 100,
        },
        # Default/explicit qctc_track="dedicated" rejected when safe harbour ratios < 100%
        {
            "regime": "qctc",
            "year_of_assessment_start": 2025,
            "years_in_hk_business": 1,
            "sh_qp_y0_cents": 70,
            "sh_tp_y0_cents": 100,
            "sh_qa_y0_cents": 100,
            "sh_ta_y0_cents": 100,
        },
        {
            "regime": "qctc",
            "year_of_assessment_start": 2025,
            "qctc_track": "dedicated",
            "years_in_hk_business": 2,
            "sh_qp_y0_cents": 100,
            "sh_tp_y0_cents": 100,
            "sh_qa_y0_cents": 100,
            "sh_ta_y0_cents": 100,
            "sh_qp_y1_cents": 99,
            "sh_tp_y1_cents": 100,
            "sh_qa_y1_cents": 100,
            "sh_ta_y1_cents": 100,
        },
    ],
)
def test_http_422_bad_inputs(bad_payload: dict) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, resp.text
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_issue450_safe_harbours_head_lease_clawback_and_baseline() -> None:
    # 2a/2b: Sub-lease exempt from pre-reform >12m operating head-lease gate,
    # BUT excluded from owner-only 20% deemed tax base and upfront capex deductions.
    sub = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2022,
            "qualifying_profits_cents": 100_000_000,
            "lease_type": "operating_lease",
            "lease_term_months": 6,
            "is_sublease": True,
        },
    )
    assert sub["head_lease_gt_months_required"] == 0
    assert sub["lease_term_eligible"] is True
    assert sub["concession_eligible"] is True
    assert sub["eligible_for_20pct_tax_base"] is False
    assert sub["capex_deduction_cents"] == 0
    assert sub["disposal_clawback_cap_cents"] == 0

    air_sub_2024 = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2024,
            "qualifying_profits_cents": 1_000_000_000,
            "hk_fte_count": 1,
            "hk_opex_cents": 200_000_000,
            "lease_type": "operating_lease",
            "is_sublease": True,
            "acquisition_cost_cents": 600_000_000,
            "prior_da_granted_cents": 50_000_000,
        },
    )
    assert air_sub_2024["eligible_for_20pct_tax_base"] is False
    assert air_sub_2024["capex_deduction_cents"] == 0
    assert air_sub_2024["disposal_clawback_cap_cents"] == 0

    ship_sub_2024 = execute_tool(
        TOOL,
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2024,
            "qualifying_profits_cents": 500_000_000,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "lease_type": "operating_lease",
            "lease_term_months": 6,
            "is_sublease": True,
        },
    )
    assert ship_sub_2024["lease_term_eligible"] is True
    assert ship_sub_2024["eligible_for_20pct_tax_base"] is False
    assert ship_sub_2024["capex_deduction_cents"] == 0

    ship_sub_2025 = execute_tool(
        TOOL,
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2025,
            "qualifying_profits_cents": 500_000_000,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "lease_type": "operating_lease",
            "is_sublease": True,
            "acquisition_cost_cents": 1_000_000_000,
        },
    )
    assert ship_sub_2025["capex_deduction_cents"] == 0

    # 2c: Pre-YA 2025/26 ship funding_lease sub-lease is NOT exempt from >12m term gate
    for term, expected in ((12, False), (13, True)):
        r_fund_sub = execute_tool(
            TOOL,
            {
                "regime": "ship_lessor",
                "year_of_assessment_start": 2024,
                "hk_fte_count": 2,
                "hk_opex_cents": 780_000_000,
                "lease_type": "funding_lease",
                "lease_term_months": term,
                "is_sublease": True,
            },
        )
        assert r_fund_sub["head_lease_gt_months_required"] == 12
        assert r_fund_sub["lease_term_eligible"] is expected

    # Aircraft governing_date boundary (Sch. 41 ss. 1-2: 2017-03-31 vs 2017-04-01)
    pre_air = execute_tool(
        TOOL, {"regime": "aircraft_lessor", "year_of_assessment_start": 2017, "governing_date": "2017-03-31"}
    )
    on_air = execute_tool(
        TOOL, {"regime": "aircraft_lessor", "year_of_assessment_start": 2017, "governing_date": "2017-04-01"}
    )
    assert pre_air["regime_in_force"] is False
    assert on_air["regime_in_force"] is True

    # QCTC years_in_hk_business >= 1: commissioner_determination overrides failed safe harbour,
    # while dedicated with 0/0 totals enforces safe harbour failure.
    q_cir = execute_tool(
        TOOL,
        {
            "regime": "qctc",
            "year_of_assessment_start": 2025,
            "qctc_track": "commissioner_determination",
            "years_in_hk_business": 1,
            "sh_qp_y0_cents": 50,
            "sh_tp_y0_cents": 100,
            "sh_qa_y0_cents": 50,
            "sh_ta_y0_cents": 100,
        },
    )
    assert q_cir["safe_harbour_passed"] is False
    assert q_cir["concession_eligible"] is True

    q_ded_zero = execute_tool(
        TOOL,
        {
            "regime": "qctc",
            "year_of_assessment_start": 2025,
            "years_in_hk_business": 1,
        },
    )
    assert q_ded_zero["safe_harbour_passed"] is False
    assert q_ded_zero["concession_eligible"] is False

    # Pre-reform ship head lease: 12 fails, 13 passes
    for term, expected in ((12, False), (13, True)):
        r = execute_tool(
            TOOL,
            {
                "regime": "ship_lessor",
                "year_of_assessment_start": 2024,
                "hk_fte_count": 2,
                "hk_opex_cents": 780_000_000,
                "lease_type": "operating_lease",
                "lease_term_months": term,
                "is_sublease": False,
            },
        )
        assert r["lease_term_eligible"] is expected

    # Governing date boundary for QCTC (2016-03-31 vs 2016-04-01)
    pre_q = execute_tool(
        TOOL, {"regime": "qctc", "year_of_assessment_start": 2016, "governing_date": "2016-03-31"}
    )
    on_q = execute_tool(
        TOOL, {"regime": "qctc", "year_of_assessment_start": 2016, "governing_date": "2016-04-01"}
    )
    assert pre_q["regime_in_force"] is False
    assert on_q["regime_in_force"] is True

    # Non-distorted standard baseline excludes concession-only 100% upfront capex
    air_new = execute_tool(
        TOOL,
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2024,
            "qualifying_profits_cents": 1_000_000_000,
            "hk_fte_count": 1,
            "hk_opex_cents": 200_000_000,
            "acquisition_cost_cents": 600_000_000,
        },
    )
    assert air_new["baseline_standard_corp_tax_cents"] == 66_000_000
    assert air_new["standard_corp_tax_excl_concession_capex_cents"] == 165_000_000

    # Zero dead keys in facts/cap112_special_regimes.json
    import json
    from pathlib import Path

    repo = Path(__file__).resolve().parents[2]
    facts = json.loads((repo / "facts" / "cap112_special_regimes.json").read_text(encoding="utf-8"))
    src = (repo / "hk_rules_mcp" / "rules" / "cap112_special_regimes.py").read_text(encoding="utf-8")
    meta = {"dataset_id", "ordinance", "source_provider", "upstream_url", "retrieved_date", "source_url"}
    for sect in (facts, facts["qctc"], facts["aircraft_leasing"], facts["ship_leasing"]):
        for k, v in sect.items():
            if isinstance(v, dict):
                continue
            if isinstance(v, str):
                assert len(v) <= 300, f"String fact {k!r} exceeds 300 chars"
            if k not in meta:
                assert f'"{k}"' in src or f"'{k}'" in src, f"Unused fact key {k!r}"
