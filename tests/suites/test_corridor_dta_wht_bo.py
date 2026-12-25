"""Boundary sweeps, SAT PN 9 BO cliffs, HK-SG no-CDTA traps, FSIE/s.13(8) gates, and HTTP 422 validation for DTA corridor."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_dta_corridor_accounting_pack_discovery_and_tier3_hk_delegation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post("/mcp?packs=accounting", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert resp.status_code == 200
        names = {t["name"] for t in resp.json()["result"]["tools"]}
        assert "hk_corridor_dta_wht_eval" in names

        res = execute_tool(
            "hk_corridor_dta_wht_eval",
            {
                "payment_date": "2026-07-01",
                "source_jurisdiction": "HK",
                "income_type": "royalty",
                "gross_payment_cents": 1_000_000_000,
                "hk_non_resident_two_tier_elected": True,
            },
        )
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"]
        assert res["lean_theorem_kinds"]
        assert "HKRules.Rules.Corridor.DtaWhtBo.hk_sg_no_comprehensive_dta" in res["lean_theorems"]
        assert res["hk_sg_comprehensive_dta_in_force"] is False
        hk_dom = res["per_jurisdiction"]["HK_DOMESTIC_PROFITS_TAX"]
        assert hk_dom["verification_tier"] == "tier3_lean4_proved"
        assert "HKRules.Rules.IRD.Tax2026.corp_profits_two_tier_le_flat" in hk_dom["lean_theorems"]
        assert hk_dom["lean_theorem_kinds"]
        assert set(hk_dom["lean_theorem_kinds"].keys()) == set(hk_dom["lean_theorems"])
        # 30% of HK$10M = HK$3M deemed profits -> two-tier: 8.25% on HK$2M (HK$165k) + 16.5% on HK$1M (HK$165k) = HK$330k
        assert hk_dom["assessable_profits_cents"] == 300_000_000
        assert hk_dom["tax_payable_cents"] == 33_000_000
        assert res["per_jurisdiction"]["SG"]["comprehensive_dta_in_force"] is False
        assert res["per_jurisdiction"]["SG"]["effective_source_wht_cents"] == 33_000_000
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


@pytest.mark.parametrize(
    ("equity_bps", "months_prior", "app_type", "expected_wht_bps"),
    [
        (2499, 24, "unlisted_company", 1000),
        (2500, 11, "unlisted_company", 1000),
        (2500, 12, "individual", 1000),
        (2500, 12, "unlisted_company", 500),
    ],
)
def test_cn_dividend_25pct_12m_and_corporate_holder_cliffs(
    equity_bps: int, months_prior: int, app_type: str, expected_wht_bps: int
) -> None:
    res = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-06-01",
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
            "hk_route": {
                "applicant_type": app_type,
                "direct_equity_holding_bps": equity_bps,
                "continuous_holding_months_prior": months_prior,
            },
        },
    )
    assert res["per_jurisdiction"]["HK"]["effective_source_wht_floor_bps"] == expected_wht_bps


@pytest.mark.parametrize(
    ("income_type", "wholly_listed", "same_jur_bo", "conduit_50", "expected_bo", "expected_wht_bps"),
    [
        ("dividend", True, False, True, True, 500),
        ("royalty", True, False, False, False, 1000),
        ("dividend", False, True, True, True, 500),
        ("royalty", False, True, False, False, 1000),
    ],
)
def test_sat_pn9_safe_harbour_and_lookthrough_apply_strictly_to_dividends(
    income_type: str,
    wholly_listed: bool,
    same_jur_bo: bool,
    conduit_50: bool,
    expected_bo: bool,
    expected_wht_bps: int,
) -> None:
    res = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-08-01",
            "source_jurisdiction": "CN",
            "income_type": income_type,
            "gross_payment_cents": 100_000_000,
            "hk_route": {
                "has_substantive_operating_activities": False,
                "obligated_to_distribute_50pct_within_12m": conduit_50,
                "wholly_owned_by_same_jurisdiction_listed_or_gov": wholly_listed,
                "same_jurisdiction_100pct_bo_parent": same_jur_bo,
            },
        },
    )
    hk_leg = res["per_jurisdiction"]["HK"]
    assert hk_leg["beneficial_owner_qualified"] is expected_bo
    assert hk_leg["effective_source_wht_floor_bps"] == expected_wht_bps


@pytest.mark.parametrize(
    ("pay_date", "expected_hk_aircraft_bps"),
    [
        ("2015-12-28", 700),
        ("2015-12-29", 500),
    ],
)
def test_cn_hk_fourth_protocol_aircraft_ship_5pct_commencement_cliff(
    pay_date: str, expected_hk_aircraft_bps: int
) -> None:
    res = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": pay_date,
            "source_jurisdiction": "CN",
            "income_type": "royalty",
            "royalty_category": "aircraft_or_ship_leasing",
            "gross_payment_cents": 100_000_000,
        },
    )
    assert res["per_jurisdiction"]["HK"]["effective_source_wht_floor_bps"] == expected_hk_aircraft_bps
    assert res["per_jurisdiction"]["SG"]["effective_source_wht_floor_bps"] == 600


@pytest.mark.parametrize(
    ("pay_date", "headline_bps", "equity_bps", "expected_hk_exempt", "expected_sg_exempt"),
    [
        ("2022-12-31", 1000, 100, True, False),
        ("2023-01-01", 1499, 10000, False, False),
        ("2023-01-01", 1500, 500, True, True),
        ("2023-01-01", 1500, 499, False, True),
    ],
)
def test_hk_fsie_part4aa_and_sg_s13_8_headline_and_participation_cliffs(
    pay_date: str,
    headline_bps: int,
    equity_bps: int,
    expected_hk_exempt: bool,
    expected_sg_exempt: bool,
) -> None:
    res = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": pay_date,
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
            "source_headline_cit_rate_bps": headline_bps,
            "hk_route": {
                "is_mne_entity": True,
                "meets_fsie_economic_substance": False,
                "direct_equity_holding_bps": equity_bps,
                "continuous_holding_months_prior": 12,
            },
            "sg_route": {
                "remitted_or_received_in_destination": True,
            },
        },
    )
    assert res["per_jurisdiction"]["HK"]["destination_inbound_exempt"] is expected_hk_exempt
    assert res["per_jurisdiction"]["SG"]["destination_inbound_exempt"] is expected_sg_exempt


def test_dta_corridor_reconciles_through_tier3_claim_audit() -> None:
    args = {
        "payment_date": "2026-11-01",
        "source_jurisdiction": "HK",
        "income_type": "royalty",
        "gross_payment_cents": 1_000_000_000,
        "hk_payer_associated_with_recipient": True,
        "hk_ip_previously_owned_in_hk": True,
        "sg_route": {"remitted_or_received_in_destination": False},
    }
    audit = execute_tool(
        "hk_rules_audit_draft",
        {
            "claims": [
                {
                    "claim_id": "hk_to_sg_s21a_100pct_no_cdta_1650bps",
                    "rule_id": "hk_corridor_dta_wht_eval",
                    "arguments": args,
                    "asserted_field": "per_jurisdiction.SG.effective_source_wht_cents",
                    "claimed_value": 1_650_000,
                    "value_scale": 100,
                },
                {
                    "claim_id": "hk_to_cn_s21a_capped_at_700bps_by_cdta",
                    "rule_id": "hk_corridor_dta_wht_eval",
                    "arguments": args,
                    "asserted_field": "per_jurisdiction.CN.effective_source_wht_cents",
                    "claimed_value": 700_000,
                    "value_scale": 100,
                },
            ]
        },
    )
    assert audit["ok"] is True
    assert audit["all_passed"] is True
    assert audit["total_abs_drift_cents"] == 0
    assert "HKRules.Kernel.ClaimAudit.whole_hkd_scale100_exact_iff" in audit["lean_theorems"]


def test_dta_corridor_http_422_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        for bad in (
            {
                "payment_date": "2007-12-31",
                "source_jurisdiction": "CN",
                "income_type": "dividend",
                "gross_payment_cents": 100_000,
            },
            {
                "payment_date": "2026-06-01",
                "source_jurisdiction": "CN",
                "income_type": "dividend",
                "gross_payment_cents": -1,
            },
            {
                "payment_date": "2026-06-01",
                "source_jurisdiction": "CN",
                "income_type": "dividend",
                "gross_payment_cents": 100_000,
                "unknown_flag": True,
            },
            {
                "payment_date": "2026-06-01",
                "source_jurisdiction": "CN",
                "income_type": "dividend",
                "gross_payment_cents": 100_000,
                "hk_route": {"unknown_nested": 1},
            },
        ):
            r = client.post("/v1/eval/hk_corridor_dta_wht_eval", json=bad)
            assert r.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_corridor_dta_wht_horizon_and_null_guards() -> None:
    on_horizon = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2027-03-31",
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
        },
    )
    assert on_horizon["verification_tier"] == "tier3_lean4_proved"
    assert on_horizon["lean_theorems"]
    assert on_horizon["lean_theorem_kinds"]
    assert on_horizon["schedule_coverage_complete"] is True
    assert on_horizon["schedule_covered_until"] == "2027-03-31"
    assert "schedule_coverage_warning" not in on_horizon
    assert "stale_weight_warning" not in on_horizon

    past_horizon = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2027-04-01",
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
        },
    )
    assert past_horizon["verification_tier"] == "tier1_official_vectors"
    assert past_horizon["lean_theorems"] == []
    assert not past_horizon.get("lean_theorem_kinds")
    assert past_horizon["schedule_coverage_complete"] is False
    assert past_horizon["schedule_covered_until"] == "2027-03-31"
    assert "2027-03-31" in past_horizon["schedule_coverage_warning"]
    assert "stale_weight_warning" not in past_horizon
    for route in past_horizon["evaluated_recipient_routes"]:
        assert past_horizon["per_jurisdiction"][route]["verification_tier"] == "tier1_official_vectors"

    with pytest.raises(ValueError, match="cannot be null"):
        execute_tool(
            "hk_corridor_dta_wht_eval",
            {
                "payment_date": "2026-06-01",
                "source_jurisdiction": "CN",
                "income_type": "dividend",
                "gross_payment_cents": 100_000_000,
                "hk_route": None,
            },
        )


@pytest.mark.parametrize(
    ("app_type", "wholly_listed"),
    [
        ("listed_company", False),
        ("government_or_sovereign", False),
        ("individual", False),
        ("unlisted_company", True),
    ],
)
@pytest.mark.parametrize(
    ("pay_date", "expected_bo"),
    [
        ("2018-03-31", False),
        ("2018-04-01", True),
    ],
)
def test_sat_pn9_art4_commencement_date_cliff_all_applicant_types(
    app_type: str, wholly_listed: bool, pay_date: str, expected_bo: bool
) -> None:
    res = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": pay_date,
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
            "hk_route": {
                "applicant_type": app_type,
                "has_substantive_operating_activities": False,
                "obligated_to_distribute_50pct_within_12m": True,
                "wholly_owned_by_same_jurisdiction_listed_or_gov": wholly_listed,
            },
        },
    )
    assert res["per_jurisdiction"]["HK"]["beneficial_owner_qualified"] is expected_bo
    if expected_bo:
        assert res["per_jurisdiction"]["HK"]["beneficial_owner_basis"] == "pn9_art4_dividend_safe_harbour"


@pytest.mark.parametrize(
    ("equity_bps", "months_prior", "expected_wht_bps"),
    [
        (1000, 12, 1000),  # BO passes via look-through, rate gate fails -> 10% portfolio
        (2500, 11, 1000),  # BO passes via look-through, holding < 12m -> 10% portfolio
        (2500, 12, 500),   # BO passes via look-through, rate gate passes -> 5%
    ],
)
def test_sat_pn9_art3_lookthrough_decoupled_from_rate_gate(
    equity_bps: int, months_prior: int, expected_wht_bps: int
) -> None:
    res = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-06-01",
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
            "hk_route": {
                "has_substantive_operating_activities": False,
                "obligated_to_distribute_50pct_within_12m": True,
                "qualified_same_or_lower_treaty_100pct_bo_parent": True,
                "direct_equity_holding_bps": equity_bps,
                "continuous_holding_months_prior": months_prior,
            },
        },
    )
    hk = res["per_jurisdiction"]["HK"]
    assert hk["beneficial_owner_qualified"] is True
    assert hk["beneficial_owner_basis"] == "pn9_art3_same_or_lower_treaty_lookthrough"
    assert hk["effective_source_wht_floor_bps"] == expected_wht_bps


@pytest.mark.parametrize(
    ("months_prior", "expected_hk_exempt"),
    [
        (11, False),
        (12, True),
    ],
)
def test_hk_fsie_participation_holding_months_and_subject_to_tax_gates(
    months_prior: int, expected_hk_exempt: bool
) -> None:
    res = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-06-01",
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
            "source_headline_cit_rate_bps": 2500,
            "underlying_profits_subject_to_tax": True,
            "hk_route": {
                "is_mne_entity": True,
                "meets_fsie_economic_substance": False,
                "direct_equity_holding_bps": 500,
                "continuous_holding_months_prior": months_prior,
            },
        },
    )
    assert res["per_jurisdiction"]["HK"]["destination_inbound_exempt"] is expected_hk_exempt

    # subject_to_tax=False blocks both HK FSIE participation exemption and SG s. 13(8)
    res_no_stt = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-06-01",
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
            "source_headline_cit_rate_bps": 2500,
            "underlying_profits_subject_to_tax": False,
            "hk_route": {
                "is_mne_entity": True,
                "meets_fsie_economic_substance": False,
                "direct_equity_holding_bps": 10000,
                "continuous_holding_months_prior": 24,
            },
            "sg_route": {"remitted_or_received_in_destination": True},
        },
    )
    hk_no_stt = res_no_stt["per_jurisdiction"]["HK"]
    assert hk_no_stt["destination_inbound_exempt"] is False
    assert hk_no_stt["destination_exemption_basis"] == "fsie_s15o_subject_to_tax_failed_ftc"
    assert hk_no_stt["taxable_cents"] == 100_000_000
    assert hk_no_stt["credited_wht_cents"] == 5_000_000
    assert hk_no_stt["destination_residual_tax_cents"] == 11_500_000
    assert res_no_stt["per_jurisdiction"]["SG"]["destination_inbound_exempt"] is False


def test_non_ip_leasing_outside_fsie_scope_and_hk_sourced_override() -> None:
    base = {
        "payment_date": "2026-09-15",
        "source_jurisdiction": "CN",
        "income_type": "royalty",
        "royalty_category": "aircraft_or_ship_leasing",
        "gross_payment_cents": 100_000_000,
    }
    res_off = execute_tool(
        "hk_corridor_dta_wht_eval",
        {**base, "hk_route": {"meets_fsie_economic_substance": False}},
    )
    hk_off = res_off["per_jurisdiction"]["HK"]
    assert hk_off["destination_inbound_exempt"] is True
    assert hk_off["destination_exemption_basis"] == "outside_fsie_scope_source_rules"
    assert hk_off["taxable_cents"] == 0
    assert hk_off["credited_wht_cents"] == 0
    assert hk_off["destination_residual_tax_cents"] == 0
    assert res_off["per_jurisdiction"]["HK_DOMESTIC_PROFITS_TAX"]["assessable_profits_cents"] == 0

    # HK-sourced leasing is taxed under Cap. 112 s. 14 regardless of pre-2023 date, remittance, or MNE status
    for override_args in (
        {"payment_date": "2022-12-31", "hk_route": {"leasing_profits_hk_sourced": True}},
        {"hk_route": {"leasing_profits_hk_sourced": True, "remitted_or_received_in_destination": False}},
        {"hk_route": {"leasing_profits_hk_sourced": True, "is_mne_entity": False}},
    ):
        res_on = execute_tool("hk_corridor_dta_wht_eval", {**base, **override_args})
        hk_on = res_on["per_jurisdiction"]["HK"]
        assert hk_on["destination_inbound_exempt"] is False
        assert hk_on["destination_exemption_basis"] == "hk_sourced_leasing_profits_tax_with_ftc"
        assert hk_on["taxable_cents"] == 100_000_000
        assert hk_on["credited_wht_cents"] == 5_000_000
        assert hk_on["destination_residual_tax_cents"] == 11_500_000
        assert res_on["per_jurisdiction"]["HK_DOMESTIC_PROFITS_TAX"]["assessable_profits_cents"] == 100_000_000

    # SG -> HK has no CDTA, so HK-sourced leasing gets no FTC
    res_sg = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-09-15",
            "source_jurisdiction": "SG",
            "income_type": "royalty",
            "royalty_category": "aircraft_or_ship_leasing",
            "gross_payment_cents": 100_000_000,
            "hk_route": {"leasing_profits_hk_sourced": True},
        },
    )
    hk_sg = res_sg["per_jurisdiction"]["HK"]
    assert hk_sg["destination_inbound_exempt"] is False
    assert hk_sg["destination_exemption_basis"] == "hk_sourced_leasing_profits_tax_no_sg_ftc"
    assert hk_sg["taxable_cents"] == 100_000_000
    assert hk_sg["credited_wht_cents"] == 0
    assert hk_sg["destination_residual_tax_cents"] == 16_500_000


def test_hk_fsie_marketing_ip_partial_nexus_and_zero_gross_two_tier_rate() -> None:
    res_mkt = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-09-15",
            "source_jurisdiction": "CN",
            "income_type": "royalty",
            "royalty_category": "general_ip",
            "gross_payment_cents": 100_000_000,
            "hk_route": {"is_marketing_or_trademark_ip": True, "ip_nexus_qualified_ratio_bps": 10000},
        },
    )
    hk_mkt = res_mkt["per_jurisdiction"]["HK"]
    assert hk_mkt["destination_exemption_basis"] == "fsie_marketing_ip_excluded_from_nexus_ftc"
    assert hk_mkt["taxable_cents"] == 100_000_000
    assert hk_mkt["credited_wht_cents"] == 7_000_000
    assert hk_mkt["destination_residual_tax_cents"] == 9_500_000

    res_part = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-09-15",
            "source_jurisdiction": "CN",
            "income_type": "royalty",
            "royalty_category": "general_ip",
            "gross_payment_cents": 100_000_000,
            "hk_route": {"ip_nexus_qualified_ratio_bps": 6000},
        },
    )
    hk_part = res_part["per_jurisdiction"]["HK"]
    assert hk_part["destination_exemption_basis"] == "fsie_partial_or_zero_ip_nexus_ftc"
    assert hk_part["taxable_cents"] == 40_000_000
    assert hk_part["credited_wht_cents"] == 2_800_000
    # 16.5% * 40,000,000 = 6,600,000 - 2,800,000 = 3,800,000
    assert hk_part["destination_residual_tax_cents"] == 3_800_000
    assert res_part["per_jurisdiction"]["HK_DOMESTIC_PROFITS_TAX"]["assessable_profits_cents"] == 40_000_000

    # Credited WHT capped at HK tax under two-tier elected (SG -> HK general IP, 0% and 50% nexus)
    res_sg_0 = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-09-15",
            "source_jurisdiction": "SG",
            "income_type": "royalty",
            "royalty_category": "general_ip",
            "gross_payment_cents": 100_000_000,
            "hk_route": {"hk_two_tier_elected": True, "ip_nexus_qualified_ratio_bps": 0},
        },
    )
    hk_sg_0 = res_sg_0["per_jurisdiction"]["HK"]
    assert hk_sg_0["taxable_cents"] == 100_000_000
    assert hk_sg_0["credited_wht_cents"] == 8_250_000
    assert hk_sg_0["destination_residual_tax_cents"] == 0
    assert res_sg_0["per_jurisdiction"]["HK_DOMESTIC_PROFITS_TAX"]["tax_payable_cents"] == 8_250_000

    res_sg_50 = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-09-15",
            "source_jurisdiction": "SG",
            "income_type": "royalty",
            "royalty_category": "general_ip",
            "gross_payment_cents": 100_000_000,
            "hk_route": {"hk_two_tier_elected": True, "ip_nexus_qualified_ratio_bps": 5000},
        },
    )
    hk_sg_50 = res_sg_50["per_jurisdiction"]["HK"]
    assert hk_sg_50["taxable_cents"] == 50_000_000
    assert hk_sg_50["credited_wht_cents"] == 4_125_000
    assert hk_sg_50["destination_residual_tax_cents"] == 0
    assert res_sg_50["per_jurisdiction"]["HK_DOMESTIC_PROFITS_TAX"]["assessable_profits_cents"] == 50_000_000
    assert res_sg_50["per_jurisdiction"]["HK_DOMESTIC_PROFITS_TAX"]["tax_payable_cents"] == 4_125_000

    # Zero gross with two-tier elected uses initial 8.25% rate (247 bps standard, 825 bps s.21A 100%)
    zero_std = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-09-15",
            "source_jurisdiction": "HK",
            "income_type": "royalty",
            "gross_payment_cents": 0,
            "hk_non_resident_two_tier_elected": True,
        },
    )
    assert zero_std["per_jurisdiction"]["SG"]["domestic_source_wht_floor_bps"] == 247

    zero_100 = execute_tool(
        "hk_corridor_dta_wht_eval",
        {
            "payment_date": "2026-09-15",
            "source_jurisdiction": "HK",
            "income_type": "royalty",
            "gross_payment_cents": 0,
            "hk_payer_associated_with_recipient": True,
            "hk_ip_previously_owned_in_hk": True,
            "hk_non_resident_two_tier_elected": True,
        },
    )
    assert zero_100["per_jurisdiction"]["SG"]["domestic_source_wht_floor_bps"] == 825
