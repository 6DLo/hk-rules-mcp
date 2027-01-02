"""Issue #142: receipts flag dates past the pinned schedule (`covered_until`) and step the tier down.

Option A: past `covered_until` the tool still returns figures from the latest pinned schedule, adds
`schedule_coverage_complete: false` + `schedule_coverage_warning`, and steps `verification_tier` down to
`tier1_official_vectors` (like the public-holiday guard). Dates before a pinned `covered_from` get the same
treatment. `stale_weight_warning` is left alone.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import (
    RATE_LIMITER,
    SCHEDULE_COVERAGE_KINDS,
    _apply_schedule_coverage_guard,
    app,
    execute_tool,
    read_schedule_coverage,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
FACTS_DIR = REPO_ROOT / "facts"

# Every dated fact file, the date its pinned figures are known to cover, and why the coverage ends there.
# Fact files without `covered_until` are structural (no review calendar or verification horizon), keyed by an
# enumerated year of assessment that the tools already restrict, or (public holidays) guarded by `coverage_years`.
EXPECTED_COVERAGE: dict[str, tuple[str, str]] = {
    "cap109_dutiable_commodities.json": ("2027-01-31", "annual_review"),
    "cap112_ip_deductions_s16e_s21a.json": ("2027-03-31", "annual_review"),
    "cap112_rd_patent_box.json": ("2027-03-31", "annual_review"),
    "cap310_br.json": ("2027-03-31", "finite_published_table"),
    "cap116_rates.json": ("2027-03-31", "finite_published_table"),
    "cap117_s45_reit_relief_2026.json": ("2027-06-30", "annual_review"),
    "cap123_mbis_mwis_cap572.json": ("2027-03-31", "annual_review"),
    "cap161_mchk_cme_programme.json": ("2027-12-31", "annual_review"),
    "cap192_maintenance_enforcement.json": ("2027-03-31", "finite_published_table"),
    "cap330_frt_ev.json": ("2028-03-31", "finite_published_table"),
    "cap344_bmo_procurement.json": ("2027-03-31", "annual_review"),
    "cap545_compulsory_sale.json": ("2027-03-31", "annual_review"),
    "cap585_land_titles_new_land_2026.json": ("2027-06-30", "annual_review"),
    "cap57_sickness_maternity_paternity.json": ("2027-03-31", "annual_review"),
    "cap615_vatp_licensing_custody.json": ("2027-03-31", "annual_review"),
    "cap619_competition_sme_gates.json": ("2027-03-31", "annual_review"),
    "cap656_cap615_va_2026_updates.json": ("2027-12-31", "annual_review"),
    "corridor_dta_wht_bo.json": ("2027-03-31", "annual_review"),
    "corridor_hk_sg_uk_employment_termination.json": ("2027-04-05", "annual_review"),
    "fdh_id407_statutory_package.json": ("2027-09-27", "annual_review"),
    "ha_income_asset_limits.json": ("2027-03-31", "annual_review"),
    "hkex_ch18b_spac_de_spac_gates.json": ("2027-08-31", "finite_published_table"),
    "hkex_listing_eligibility_18c.json": ("2027-08-31", "finite_published_table"),
    "hkpc_bud_grant_sunset_gates.json": ("2027-03-31", "annual_review"),
    "cap57_leave_smw.json": ("2027-04-30", "annual_review"),
    "cap91_legal_aid_means.json": ("2027-12-03", "annual_review"),
    "immd_eligible_universities.json": ("2027-12-31", "annual_review"),
    "sfc_takeovers_r26.json": ("2027-03-31", "annual_review"),
    "welfare_oala_wfa_cliff_2026.json": ("2027-03-31", "annual_review"),
}

TIER1 = "tier1_official_vectors"


def _corridor_emp(date_iso: str) -> dict[str, Any]:
    return {
        "commencement_date": "2020-01-01",
        "termination_date": date_iso,
        "employee_dob": "1990-01-01",
        "terminating_party": "employer",
        "dismissal_reason": "redundancy",
        "hk_termination_monthly_wage_cents": 2250000,
        "hk_pre_transition_monthly_wage_cents": 2250000,
        "uk_weekly_pay_pence": 90000,
    }


def _oala_wfa(date_iso: str) -> dict[str, Any]:
    return {
        "scheme": "wfa",
        "assessment_date": date_iso,
        "household_size": 4,
        "eligible_children": 2,
        "working_hours_tenths": 1920,
        "monthly_income_cents": 2100000,
        "household_assets_cents": 30000000,
    }


def _br(date_iso: str) -> dict[str, Any]:
    return {"certificate_scope": "main", "validity_years": 1, "commencement_date": date_iso}


def _rates(date_iso: str) -> dict[str, Any]:
    return {"tenement_type": "domestic", "annual_rateable_value_cents": 30_000_000, "quarter_start_date": date_iso}


def _prh(date_iso: str) -> dict[str, Any]:
    return {
        "scheme": "prh",
        "household_size": 2,
        "monthly_gross_income_cents": 2_000_000,
        "net_asset_cents": 10_000_000,
        "application_date": date_iso,
    }


def _hos(date_iso: str) -> dict[str, Any]:
    return {
        "scheme": "hos_white_form",
        "household_size": 1,
        "monthly_gross_income_cents": 3_000_000,
        "net_asset_cents": 61_500_000,
        "application_date": date_iso,
    }


def _green(date_iso: str) -> dict[str, Any]:
    return {
        "scheme": "hos_green_form",
        "household_size": 2,
        "has_valid_green_form_or_prh_tenancy": True,
        "application_date": date_iso,
    }


def _smw(date_iso: str) -> dict[str, Any]:
    return {
        "mode": "leave_smw",
        "evaluation_date": date_iso,
        "completed_years_of_service": 3,
        "duty_hours_tenths": 1600,
        "wages_payable_for_period_cents": 680_000,
    }


def _ttps(date_iso: str) -> dict[str, Any]:
    return {
        "scheme": "ttps",
        "university_name": "Harvard University",
        "work_experience_years": 3,
        "application_date": date_iso,
    }


def _qmas(date_iso: str) -> dict[str, Any]:
    return {
        "scheme": "qmas",
        "university_name": "Harvard University",
        "qmas_criteria_flags": [True] * 6,
        "application_date": date_iso,
    }


def _stamp(consideration_cents: int) -> dict[str, Any]:
    return {
        "instrument_type": "residential",
        "consideration_cents": consideration_cents,
        "execution_date": "2026-06-01",
    }


def _cap112_rd(date_iso: str) -> dict[str, Any]:
    # Governing date for YoA starting in Y is (Y+1)-03-31.
    return {
        "year_of_assessment_start": int(date_iso[:4]) - 1,
        "type_b_hk_direct_or_dlri_rd_cents": 100_000_000,
    }


def _cap330(date_iso: str) -> dict[str, Any]:
    return {
        "application_date": date_iso,
        "vehicle_class": "non_van_goods_vehicle",
        "propulsion_type": "electric",
        "published_retail_price_cents": 50_000_000,
    }


def _cap344(date_iso: str) -> dict[str, Any]:
    return {
        "procurement_date": date_iso,
        "procurement_amount_cents": 25_000_000,
        "past_annual_expenditures_cents": [200_000_000],
        "eligible_flats_excl_carparks": 100,
        "total_owners": 100,
    }


def _cap57_leave(date_iso: str) -> dict[str, Any]:
    return {
        "leave_type": "sickness",
        "leave_commencement_date": date_iso,
        "total_wages_12m_cents": 36_500_000,
    }


def _cap619(date_iso: str) -> dict[str, Any]:
    return {
        "conduct_date": date_iso,
        "undertaking_global_turnovers_cents": [5_000_000_000],
    }


def _cap656_va_2026(date_iso: str) -> dict[str, Any]:
    return {
        "gate_mode": "va_exam_routing",
        "assessment_date": date_iso,
        "firm_status": "existing_approved",
        "va_activity_role": "responsible_officer",
        "exam_passed_ro_count": 2,
        "individual_exam_passed": True,
        "exam_pathway": "hksi_cvap_core",
        "months_since_approval": 0,
    }


def _corridor_dta(date_iso: str) -> dict[str, Any]:
    return {
        "payment_date": date_iso,
        "source_jurisdiction": "CN",
        "income_type": "dividend",
        "gross_payment_cents": 100_000_000,
    }


def _cap91(date_iso: str) -> dict[str, Any]:
    return {
        "application_date": date_iso,
        "applicant_age": 40,
        "forum": "district_court",
        "applicant_monthly_disposable_income_cents": 1_500_000,
        "applicant_disposable_capital_excl_primary_home_cents": 10_000_000,
    }


def _cap615_vatp(date_iso: str) -> dict[str, Any]:
    return {
        "assessment_date": date_iso,
        "carries_on_va_service_in_hk": True,
        "is_sfc_licensed_vatp": True,
        "paid_up_share_capital_cents": 500_000_000,
        "liquid_capital_cents": 300_000_000,
        "monthly_operating_expenses_cents": 10_000_000,
        "hk_liquid_assets_ex_va_cents": 120_000_000,
        "cold_storage_client_va_cents": 98_000_000,
        "hot_storage_client_va_cents": 2_000_000,
        "compensation_coverage_cents": 51_000_000,
        "token_investor_class": "retail",
        "token_is_security": False,
        "token_track_record_months": 12,
        "token_acceptable_indices_count": 2,
        "token_independent_index_providers_count": 2,
    }


def _sfc_r26(date_iso: str) -> dict[str, Any]:
    return {
        "transaction_date": date_iso,
        "total_voting_shares": 1_000_000,
        "pre_tx_acquirer_voting_shares": 290_000,
        "acquired_voting_shares": 20_000,
    }


def _cap117_s45_reit(date_iso: str) -> dict[str, Any]:
    return {
        "mode": "s45_intra_group",
        "execution_date": date_iso,
        "stamp_duty_payable_cents": 100_000_000,
        "has_issued_share_capital": True,
        "has_separate_legal_personality": True,
        "issued_share_capital_bps": 10000,
        "beneficial_interest_bps": 10000,
        "no_third_party_arrangement": True,
    }


def _hkpc_bud(date_iso: str) -> dict[str, Any]:
    return {
        "programme": "bud_general",
        "application_date": date_iso,
        "eligible_spend_cents": 40_000_000,
    }


def _hkex_ch18b_pipe(date_iso: str) -> dict[str, Any]:
    return {
        "mode": "de_spac_pipe",
        "evaluation_date": date_iso,
        "ipo_gross_proceeds_cents": 100_000_000_000,
        "target_fair_market_value_cents": 80_000_000_000,
        "target_negotiated_value_cents": 100_000_000_000,
        "independent_pipe_cents": 25_000_000_000,
        "sophisticated_pipe_cents": 12_500_000_000,
        "sophisticated_investors_count": 3,
    }


def _hkex_18c(date_iso: str) -> dict[str, Any]:
    return {
        "route": "ch18c_commercial",
        "application_date": date_iso,
        "market_cap_cents": 400_000_000_000,
        "recent_year_revenue_cents": 25_000_000_000,
        "rd_year1_cents": 1_500_000_000,
        "opex_year1_cents": 10_000_000_000,
        "rd_year2_cents": 1_500_000_000,
        "opex_year2_cents": 10_000_000_000,
        "rd_year3_cents": 1_500_000_000,
        "opex_year3_cents": 10_000_000_000,
    }


def _customs_duty(date_iso: str) -> dict[str, Any]:
    return {"mode": "tobacco", "duty_date": date_iso, "cigarettes": 1000}


def _compulsory_sale(date_iso: str) -> dict[str, Any]:
    lot = {
        "owned_shares": 70,
        "total_shares": 100,
        "common_part_shares": 0,
        "smallest_unit_shares": 5,
        "occupation_permit_dates": ["1961-06-01"],
        "every_building_has_permit": True,
        "designated_area_plan": "none",
        "industrial_building": "not_industrial",
    }
    return {"mode": "application", "application_date": date_iso, "lots": [lot]}


# (tool, argument builder, last covered date, first uncovered date, fields that must not change across the edge)
def _helper_contract(signed_date: str) -> dict[str, Any]:
    return {
        "mode": "contract_check",
        "signed_date": signed_date,
        "contract_wages_cents": 522_000,
        "food_provided": True,
        "lives_in_free_of_charge": True,
    }


def _maintenance(last_day_of_interest: str) -> dict[str, Any]:
    return {
        "mode": "arrears",
        "calculation_date": (dt.date.fromisoformat(last_day_of_interest) + dt.timedelta(days=1)).isoformat(),
        "instalments": [{"due_date": "2027-01-01", "amount_cents": 1_000_000}],
        "payments": [],
    }


def _cap585_land_titles(date_iso: str) -> dict[str, Any]:
    return {
        "mode": "regime_routing",
        "lease_grant_date": date_iso,
        "grant_kind": "new_government_lease_sale",
        "lease_term_years": 50,
        "gazetted_commencement_date": "2027-03-01",
    }


def _cap161_cme(date_iso: str) -> dict[str, Any]:
    return {
        "mode": "cme_cycle_compliance",
        "evaluation_date": date_iso,
        "cme_track": "non_specialist_mchk",
        "year1_active_points": 30,
        "year2_active_points": 30,
        "year3_active_points": 30,
    }


BOUNDARY_CASES: list[tuple[str, Any, str, str, tuple[str, ...]]] = [
    ("hk_customs_duty_eval", _customs_duty, "2027-01-31", "2027-02-01", ("duty_cents", "duty_by_goods_cents")),
    (
        "hk_cap161_medical_registration_eval",
        _cap161_cme,
        "2027-12-31",
        "2028-01-01",
        ("cycle_countable_points", "cycle_shortfall_points", "cycle_90_point_met", "self_study_points_counted"),
    ),
    (
        "hk_cap117_s45_reit_relief_eval",
        _cap117_s45_reit,
        "2027-06-30",
        "2027-07-01",
        ("statutory_duty_relieved_cents", "statutory_duty_due_cents", "projected_duty_relieved_cents", "projected_duty_due_cents"),
    ),
    (
        "hk_cap585_land_titles_eval",
        _cap585_land_titles,
        "2027-06-30",
        "2027-07-01",
        ("qualifies_as_new_land", "governing_system", "adverse_possession_cap347_applies"),
    ),
    (
        "hk_building_safety_eval",
        lambda notice_date: {"mode": "notice", "notice_kind": "building_common_parts", "notice_date": notice_date},
        "2027-03-31",
        "2027-04-01",
        ("max_fine_cents", "max_daily_fine_cents", "max_imprisonment_months"),
    ),
    (
        "hk_compulsory_sale_eval",
        _compulsory_sale,
        "2027-03-31",
        "2027-04-01",
        ("threshold_met", "route", "lots"),
    ),
    (
        "hk_fdh_contract_eval",
        _helper_contract,
        "2027-09-27",
        "2027-09-28",
        ("minimum_wage_cents", "wage_shortfall_cents", "meets_minimums"),
    ),
    (
        "hk_maintenance_arrears_eval",
        _maintenance,
        "2027-03-31",
        "2027-04-01",
        ("maintenance_unpaid_cents", "surcharge_ceiling_cents", "leave"),
    ),
    (
        "hk_business_reg_eval",
        _br,
        "2027-03-31",
        "2027-04-01",
        ("fee_cents", "pwif_levy_cents", "total_payable_cents", "regime_applied"),
    ),
    (
        "hk_property_rates_eval",
        _rates,
        "2027-03-31",
        "2027-04-01",
        ("gross_quarterly_rates_cents", "concession_applied_cents", "net_quarterly_rates_cents"),
    ),
    ("hk_housing_eval", _prh, "2027-03-31", "2027-04-01", ("income_limit_cents", "asset_limit_cents", "eligible")),
    ("hk_housing_eval", _hos, "2027-03-31", "2027-04-01", ("income_limit_cents", "asset_limit_cents", "eligible")),
    (
        "hk_employment_eval",
        _smw,
        "2027-04-30",
        "2027-05-01",
        ("smw_hourly_rate_cents", "hours_recording_monthly_cap_cents", "statutory_holiday_count", "annual_leave_days"),
    ),
    ("hk_visa_eval", _ttps, "2027-12-31", "2028-01-01", ("eligible", "category", "ttps_bachelor_institution_eligible")),
    ("hk_visa_eval", _qmas, "2027-12-31", "2028-01-01", ("eligible", "criteria_met", "qmas_postgrad_institution_eligible")),
    (
        "hk_rd_patent_box_eval",
        _cap112_rd,
        "2027-03-31",
        "2028-03-31",
        ("total_sch45_rd_deduction_cents", "effective_profits_tax_cents"),
    ),
    (
        "hk_vehicle_frt_eval",
        _cap330,
        "2028-03-31",
        "2028-04-01",
        ("gross_frt_cents", "ev_concession_applied_cents", "net_frt_cents", "regime_applied"),
    ),
    (
        "hk_cap344_bmo_procurement_eval",
        _cap344,
        "2027-03-31",
        "2027-04-01",
        ("min_tenders_required", "procurement_category", "mandatory_cpa_audit_required"),
    ),
    (
        "hk_sickness_parental_leave_eval",
        _cap57_leave,
        "2027-03-31",
        "2027-04-01",
        ("daily_four_fifths_adw_cents", "statutory_max_days", "total_statutory_pay_cents"),
    ),
    (
        "hk_cap615_vatp_eval",
        _cap615_vatp,
        "2027-03-31",
        "2027-04-01",
        ("required_paid_up_capital_cents", "required_compensation_cents", "token_admission_eligible"),
    ),
    (
        "hk_cap619_competition_eval",
        _cap619,
        "2027-03-31",
        "2027-04-01",
        ("fcr_excluded_by_sch1_s5", "scr_excluded_by_sch1_s6", "s93_max_pecuniary_penalty_cents"),
    ),
    (
        "hk_cap656_cap615_va_2026_eval",
        _cap656_va_2026,
        "2027-12-31",
        "2028-01-01",
        ("required_ro_count", "two_ro_requirement_met", "firm_ro_compliant_now"),
    ),
    (
        "hk_corridor_dta_wht_eval",
        _corridor_dta,
        "2027-03-31",
        "2027-04-01",
        ("lowest_total_corridor_tax_cents", "tax_advantage_between_routes_cents", "lowest_source_wht_routes"),
    ),
    (
        "hk_legal_aid_means_eval",
        _cap91,
        "2027-12-03",
        "2027-12-04",
        ("olas_limit_cents", "slas_limit_cents", "assessed_financial_resources_cents", "eligible_scheme"),
    ),
    (
        "hk_sfc_takeovers_r26_eval",
        _sfc_r26,
        "2027-03-31",
        "2027-04-01",
        ("raw_mgo_triggered", "mandatory_offer_required", "trigger_limb"),
    ),
    (
        "hk_hkex_ch18b_spac_eval",
        _hkex_ch18b_pipe,
        "2027-08-31",
        "2027-09-01",
        (
            "negotiated_value_tier",
            "required_pipe_bps",
            "pct_required_pipe_cents",
            "effective_required_pipe_cents",
            "meets_target_fmv_80pct",
            "meets_independent_pipe_min",
            "meets_sophisticated_share_50pct",
            "meets_sophisticated_count_3",
            "mode_compliant",
        ),
    ),
    (
        "hk_hkex_listing_eligibility_eval",
        _hkex_18c,
        "2027-08-31",
        "2027-09-01",
        ("eligible", "route_available", "checks", "thresholds"),
    ),
    (
        "hk_sme_grant_bud_eval",
        _hkpc_bud,
        "2027-03-31",
        "2027-04-01",
        ("eligible", "matching_ratio_bps", "initial_payment_pct", "approved_grant_cents"),
    ),
    (
        "hk_corridor_employment_termination_eval",
        _corridor_emp,
        "2027-04-05",
        "2027-04-06",
        ("uk", "comparison"),
    ),
    (
        "hk_oala_wfa_eval",
        _oala_wfa,
        "2027-03-31",
        "2027-04-01",
        ("eligible", "total_monthly_allowance_cents", "six_month_claim_total_cents"),
    ),
    (
        "hk_cap112_ip_deductions_eval",
        lambda gov_date: {
            "mode": "s21a_royalty_deeming",
            "governing_date": gov_date,
            "deeming_head": "s15_1_b_ip_used_in_hk",
            "gross_royalty_cents": 100_000_000,
            "entity_type": "corporation",
        },
        "2027-03-31",
        "2027-04-01",
        ("deemed_assessable_profits_cents", "standard_tax_rate_bps", "tax_payable_cents"),
    ),
]


def test_dated_fact_files_pin_valid_covered_until_and_coverage_kind() -> None:
    found: dict[str, tuple[str, str]] = {}
    for path in sorted(FACTS_DIR.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or ("covered_until" not in doc and "coverage_kind" not in doc):
            continue
        found[path.name] = read_schedule_coverage(doc, f"facts/{path.name}")
    assert found == EXPECTED_COVERAGE
    assert {kind for _, kind in found.values()} <= set(SCHEDULE_COVERAGE_KINDS)


# Where each dated file's latest schedule row lives: (list of rows or None for a top-level row, start-date key).
# The row's own `end_date` is its last date; an open-ended or annually reviewed row runs to the day before
# its first anniversary (IRD table "01.04.2026 - 31.03.2027", SMW review each 1 May, HA limits each 1 April,
# ImmD aggregate list each 1 January).
LAST_SCHEDULE_ROW: dict[str, tuple[str | None, str]] = {
    "cap310_br.json": ("periods", "start_date"),
    "cap116_rates.json": ("quarterly_concessions", "start_date"),
    "ha_income_asset_limits.json": (None, "effective_date"),
    "cap57_leave_smw.json": ("smw_and_recording_cap_periods", "start_date"),
    "cap91_legal_aid_means.json": ("schedules", "effective_from"),
    "corridor_hk_sg_uk_employment_termination.json": ("uk_week_pay_caps_gbp_pence", "effective_from"),
    "immd_eligible_universities.json": (None, "delisted_effective_date"),
}

# Dated fact files that pin a verification horizon without an embedded dated table row list.
HORIZON_ONLY_FACTS: frozenset[str] = frozenset(
    {
        "cap109_dutiable_commodities.json",
        "cap112_ip_deductions_s16e_s21a.json",
        "cap112_rd_patent_box.json",
        "cap117_s45_reit_relief_2026.json",
        "cap123_mbis_mwis_cap572.json",
        "cap161_mchk_cme_programme.json",
        "cap192_maintenance_enforcement.json",
        "cap330_frt_ev.json",
        "cap344_bmo_procurement.json",
        "cap545_compulsory_sale.json",
        "cap585_land_titles_new_land_2026.json",
        "cap57_sickness_maternity_paternity.json",
        "cap615_vatp_licensing_custody.json",
        "cap619_competition_sme_gates.json",
        "cap656_cap615_va_2026_updates.json",
        "corridor_dta_wht_bo.json",
        "fdh_id407_statutory_package.json",
        "hkex_ch18b_spac_de_spac_gates.json",
        "hkex_listing_eligibility_18c.json",
        "hkpc_bud_grant_sunset_gates.json",
        "sfc_takeovers_r26.json",
        "welfare_oala_wfa_cliff_2026.json",
    }
)


def test_dated_fact_files_partition_cleanly_between_schedule_rows_and_horizon_pins() -> None:
    assert not (set(LAST_SCHEDULE_ROW) & HORIZON_ONLY_FACTS)
    assert set(LAST_SCHEDULE_ROW) | HORIZON_ONLY_FACTS == set(EXPECTED_COVERAGE)


def _last_schedule_row_end(doc: dict[str, Any], rows_key: str | None, start_key: str) -> str:
    if rows_key is None:
        row = doc
    else:
        rows = doc[rows_key]
        if isinstance(rows, dict):
            row = max(rows.values(), key=lambda r: r[start_key])
        else:
            row = max(rows, key=lambda r: r[start_key])
            assert row is rows[-1], f"{rows_key} must list its latest row last"
    end = row.get("end_date")
    if end is not None:
        return dt.date.fromisoformat(end).isoformat()
    start = dt.date.fromisoformat(row[start_key])
    return (start.replace(year=start.year + 1) - dt.timedelta(days=1)).isoformat()


@pytest.mark.parametrize("fact_name", sorted(EXPECTED_COVERAGE))
def test_covered_until_matches_last_schedule_row_and_postdates_retrieval(fact_name: str) -> None:
    doc = json.loads((FACTS_DIR / fact_name).read_text(encoding="utf-8"))
    covered_until, _ = read_schedule_coverage(doc, f"facts/{fact_name}")
    # Horizon-only pins do not carry a dated table row list; they still must postdate retrieval.
    if fact_name in LAST_SCHEDULE_ROW:
        rows_key, start_key = LAST_SCHEDULE_ROW[fact_name]
        assert covered_until == _last_schedule_row_end(doc, rows_key, start_key)
    else:
        assert fact_name in HORIZON_ONLY_FACTS
    # A pin that had already lapsed when the figures were retrieved would warn on every current-date call.
    assert covered_until > dt.date.fromisoformat(doc["retrieved_date"]).isoformat()


def test_every_dated_fact_file_is_guarded_by_a_tool() -> None:
    guarded: set[str] = set()
    for tool, build, _, first_gap, _ in BOUNDARY_CASES:
        res = execute_tool(tool, build(first_gap))
        assert res["schedule_coverage_complete"] is False, tool
        guarded.add(res["fact_provenance"][0]["file"].removeprefix("facts/"))
    assert guarded == set(EXPECTED_COVERAGE)


@pytest.mark.parametrize(("tool", "build", "last_ok", "first_gap", "stable_keys"), BOUNDARY_CASES)
def test_receipts_flag_the_first_date_after_covered_until(
    tool: str, build: Any, last_ok: str, first_gap: str, stable_keys: tuple[str, ...]
) -> None:
    covered = execute_tool(tool, build(last_ok))
    assert covered["schedule_coverage_complete"] is True
    assert covered["schedule_covered_until"] == last_ok
    assert "schedule_coverage_warning" not in covered
    assert covered["verification_tier"] != TIER1

    gap = execute_tool(tool, build(first_gap))
    assert gap["schedule_coverage_complete"] is False
    assert gap["schedule_covered_until"] == last_ok
    assert gap["verification_tier"] == TIER1
    warning = gap["schedule_coverage_warning"]
    assert warning.startswith(f"{first_gap} is after {last_ok}")
    assert gap["fact_provenance"][0]["file"] in warning
    # Option A: the latest pinned schedule still answers, and existing domain warnings are untouched.
    for key in stable_keys:
        assert gap[key] == covered[key], key
    assert gap.get("stale_weight_warning") == covered.get("stale_weight_warning")


@pytest.mark.parametrize(
    ("tool", "args", "expected"),
    [
        # Issue #142 table: still a figure (not an error) years past the pinned schedule.
        ("hk_business_reg_eval", _br("2030-06-01"), {"total_payable_cents": 235_000}),
        ("hk_employment_eval", _smw("2030-06-01"), {"smw_hourly_rate_cents": 4310, "statutory_holiday_count": 17}),
        ("hk_housing_eval", _prh("2030-06-01"), {"income_limit_cents": 2_068_000, "asset_limit_cents": 40_000_000}),
        ("hk_property_rates_eval", _rates("2030-04-01"), {"concession_applied_cents": 0}),
    ],
)
def test_far_future_dates_still_return_the_latest_pinned_figures(
    tool: str, args: dict[str, Any], expected: dict[str, Any]
) -> None:
    res = execute_tool(tool, args)
    for key, val in expected.items():
        assert res[key] == val, key
    assert res["schedule_coverage_complete"] is False
    assert res["verification_tier"] == TIER1


# Tools that accept dates before the pinned figures start: (tool, argument builder, first covered date, day before).
EARLY_CASES: list[tuple[str, Any, str, str]] = [
    # HOS 2025 / WSM 2025 White Form limits, approved by the Subsidised Housing Committee on 2025-12-18.
    ("hk_housing_eval", _hos, "2025-12-18", "2025-12-17"),
    ("hk_housing_eval", lambda d: {**_hos(d), "scheme": "wsm_white_form"}, "2025-12-18", "2025-12-17"),
    # The Green Form property rule started when HOS 2023 opened for applications.
    ("hk_housing_eval", _green, "2023-07-31", "2023-07-30"),
    ("hk_housing_eval", lambda d: {**_green(d), "scheme": "gsh_green_form"}, "2023-07-31", "2023-07-30"),
    # The pinned 2026 list plus its additions and removals gives the 2025 list, but nothing earlier.
    ("hk_visa_eval", _ttps, "2025-01-01", "2024-12-31"),
    ("hk_visa_eval", _qmas, "2025-01-01", "2024-12-31"),
]


@pytest.mark.parametrize(("tool", "build", "first_ok", "day_before"), EARLY_CASES)
def test_receipts_flag_dates_before_covered_from(tool: str, build: Any, first_ok: str, day_before: str) -> None:
    covered = execute_tool(tool, build(first_ok))
    assert covered["schedule_coverage_complete"] is True
    assert covered["schedule_covered_from"] == first_ok
    assert "schedule_coverage_warning" not in covered
    assert covered["verification_tier"] == "tier3_lean4_proved"

    early = execute_tool(tool, build(day_before))
    assert early["schedule_coverage_complete"] is False
    assert early["schedule_covered_from"] == first_ok
    assert early["verification_tier"] == TIER1
    assert early["schedule_coverage_warning"].startswith(f"{day_before} is before {first_ok}")
    assert early["eligible"] == covered["eligible"]
    assert early.get("stale_weight_warning") == covered.get("stale_weight_warning")


def test_2023_white_form_applicant_is_not_reported_as_covered() -> None:
    # The HOS 2023 family limits were HK$62,000 / HK$1.47M, so this household qualified when it applied. Only the
    # 2025 limits are pinned: the answer is wrong for 2023 and the receipt must not claim to cover the date.
    res = execute_tool(
        "hk_housing_eval",
        {
            "scheme": "hos_white_form",
            "application_date": "2023-08-01",
            "household_size": 2,
            "monthly_gross_income_cents": 6_100_000,
            "net_asset_cents": 10_000_000,
        },
    )
    assert res["income_limit_cents"] == 6_000_000 and res["eligible"] is False
    assert res["schedule_coverage_complete"] is False
    assert res["verification_tier"] == TIER1
    assert "White Form limits are set per sale exercise" in res["schedule_coverage_warning"]


@pytest.mark.parametrize(("scheme", "date_iso"), [("hos_green_form", "2022-03-01"), ("gsh_green_form", "2022-10-01")])
def test_2022_green_form_owner_is_not_reported_as_covered(scheme: str, date_iso: str) -> None:
    # Owning Hong Kong property did not bar PRH tenants in the 2022 exercises, so this refusal is wrong for 2022.
    res = execute_tool("hk_housing_eval", {**_green(date_iso), "scheme": scheme, "owns_hk_domestic_property": True})
    assert res["disqualification_reasons"] == ["owns_hk_domestic_property"]
    assert res["schedule_coverage_complete"] is False
    assert res["verification_tier"] == TIER1
    assert "31 July 2023" in res["schedule_coverage_warning"]


def test_prh_rejects_dates_before_its_first_schedule() -> None:
    with pytest.raises(ValueError):
        execute_tool("hk_housing_eval", _prh("2026-03-31"))
    res = execute_tool("hk_housing_eval", _prh("2026-04-01"))
    assert res["schedule_coverage_complete"] is True
    assert "schedule_covered_from" not in res


def test_housing_warnings_describe_the_scheme_that_was_asked_about() -> None:
    warn = {b: execute_tool("hk_housing_eval", b("2027-04-01"))["schedule_coverage_warning"] for b in (_prh, _hos, _green)}
    assert "each 1 April" in warn[_prh]
    assert "per sale exercise" in warn[_hos] and "1 April" not in warn[_hos]
    assert "Green Form eligibility rules" in warn[_green] and "limits" not in warn[_green].split("(facts/")[0]


# Official names as printed on the ImmD PDFs; written out here so that a wrong pin cannot verify itself.
IMMD_LIST_CHANGES: dict[str, tuple[list[str], list[str]]] = {
    "2026-01-01": (
        [
            "Adelaide University",
            "University of Vienna",
            "Karlsruhe Institute of Technology (KIT)",
            "Politecnico di Milano",
            "King Fahd University of Petroleum & Minerals",
        ],
        [
            "Ecole Polytechnique",
            "Université Grenoble Alpes",
            "Universite Sorbonne Paris Cite-USPC",
            "University of Freiburg",
        ],
    ),
    "2027-01-01": (
        ["Xiamen University", "University College Dublin", "Pratt Institute"],
        [
            "University of Montreal",
            "Technical University of Denmark",
            "Nagoya University",
            "Hotelschool The Hague",
            "University of California, Santa Cruz",
            "Dartmouth College",
        ],
    ),
}


@pytest.mark.parametrize("effective", sorted(IMMD_LIST_CHANGES))
def test_university_list_changes_apply_from_their_own_effective_date(effective: str) -> None:
    doc = json.loads((FACTS_DIR / "immd_eligible_universities.json").read_text(encoding="utf-8"))
    added, removed = IMMD_LIST_CHANGES[effective]
    assert [u["name_en"] for u in doc["institutions"] if u.get("added_effective_date") == effective] == added
    assert [
        u["name_en"] for u in doc["delisted_institutions"] if u["delisted_effective_date"] == effective
    ] == removed
    slug = effective.replace("-", "_")
    day_before = (dt.date.fromisoformat(effective) - dt.timedelta(days=1)).isoformat()
    for name in [*added, *removed]:
        for date_iso in ("2025-01-01", day_before, effective, "2027-12-31"):
            listed = (date_iso >= effective) is (name in added)
            reason = f"added_effective_{slug}" if name in added else f"delisted_effective_{slug}"
            ttps = execute_tool("hk_visa_eval", {**_ttps(date_iso), "university_name": name})
            qmas = execute_tool("hk_visa_eval", {**_qmas(date_iso), "university_name": name})
            assert ttps["eligible"] is listed and ttps["category"] == ("Category B" if listed else "Ineligible")
            assert qmas["eligible"] is listed and qmas["criteria_met"] == (6 if listed else 4)
            for res in (ttps, qmas):
                assert res["matched_university_en"] == name
                assert res["university_exclusion_reason"] == (None if listed else reason)
                assert ("stale_weight_warning" in res) is (not listed)
                if not listed:
                    assert f"effective {effective}" in res["stale_weight_warning"]
                assert res["schedule_coverage_complete"] is True
                assert res["verification_tier"] == "tier3_lean4_proved"


def test_university_lists_have_the_sizes_the_government_published() -> None:
    # TTPS: https://www.info.gov.hk/gia/general/202412/27/P2024122700198.htm (199 from 2025-01-01),
    # https://www.info.gov.hk/gia/general/202512/28/P2025122400232.htm (199 to 200 from 2026-01-01) and
    # https://www.info.gov.hk/gia/general/202612/28/P2026122400237.htm (200 to 197 from 2027-01-01).
    # QMAS: entries counted on the ImmD PDFs for 2026 and 2027.
    doc = json.loads((FACTS_DIR / "immd_eligible_universities.json").read_text(encoding="utf-8"))
    names = [u["name_en"] for u in doc["institutions"] + doc["delisted_institutions"]]
    assert len(set(names)) == len(names)

    def count(case: dict[str, Any], key: str) -> int:
        return sum(execute_tool("hk_visa_eval", {**case, "university_name": n})[key] for n in names)

    for date_iso, n_ttps in (("2025-12-31", 199), ("2026-01-01", 200), ("2026-12-31", 200), ("2027-01-01", 197)):
        assert count(_ttps(date_iso), "ttps_bachelor_institution_eligible") == n_ttps, date_iso
    for date_iso, n_qmas in (("2026-01-01", 206), ("2026-12-31", 206), ("2027-01-01", 203)):
        assert count(_qmas(date_iso), "qmas_postgrad_institution_eligible") == n_qmas, date_iso


def test_visa_without_an_application_date_uses_the_latest_pinned_university_list() -> None:
    for name, listed in (("Nagoya University", False), ("Xiamen University", True)):
        case = {k: v for k, v in _ttps("2027-01-01").items() if k != "application_date"}
        res = execute_tool("hk_visa_eval", {**case, "university_name": name})
        assert res["application_date_used"] == "2027-01-01"
        assert res["eligible"] is listed


def test_annual_review_and_finite_table_warnings_use_different_wording() -> None:
    smw = execute_tool("hk_employment_eval", _smw("2027-05-01"))["schedule_coverage_warning"]
    assert "may have been updated since" in smw and "reviewed every year" in smw
    assert "Statutory holiday and annual leave counts" in smw
    rates = execute_tool("hk_property_rates_eval", _rates("2027-04-01"))["schedule_coverage_warning"]
    assert "last date in the pinned RVD rates concession schedule" in rates
    # The missing concession is reported as provisional, not as a fact (no Budget has said "HK$0").
    assert "HK$0 concession, which may not be final" in rates
    assert "concession is HK$0 until" not in rates


def test_br_simultaneous_incorporation_is_governed_by_the_cr_submission_date() -> None:
    def call(sub_iso: str, comm_iso: str) -> dict[str, Any]:
        return execute_tool(
            "hk_business_reg_eval",
            {
                "certificate_scope": "main",
                "validity_years": 3,
                "application_mode": "simultaneous_cr_incorporation",
                "cr_submission_date": sub_iso,
                "commencement_date": comm_iso,
            },
        )

    inside = call("2027-03-31", "2027-04-02")
    assert inside["governing_date_used"] == "2027-03-31"
    assert inside["schedule_coverage_complete"] is True
    assert inside["verification_tier"] == "tier3_lean4_proved"

    outside = call("2027-04-01", "2027-04-02")
    assert outside["schedule_coverage_complete"] is False
    assert outside["verification_tier"] == TIER1


def test_tools_and_modes_without_a_dated_schedule_carry_no_coverage_fields() -> None:
    no_catalog = execute_tool(
        "hk_visa_eval", {"scheme": "ttps", "annual_income_cents": 300_000_000, "has_eligible_uni_bachelor": False}
    )
    emp468 = execute_tool(
        "hk_employment_eval",
        {"mode": "continuous_468", "weekly_records": [{"week_end_date": "2027-06-05", "hours_tenths": 180}]},
    )
    stamp = execute_tool("hk_stamp_duty_eval", {**_stamp(600_000_000), "execution_date": "2030-06-01"})
    for res in (no_catalog, emp468, stamp):
        assert "schedule_coverage_complete" not in res
        assert "schedule_covered_until" not in res
        assert "schedule_coverage_warning" not in res


def test_compare_and_audit_draft_surface_nested_coverage_gaps() -> None:
    compare = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {"label": "covered", "rule_id": "hk_business_reg_eval", "arguments": _br("2027-03-31")},
                {"label": "gap", "rule_id": "hk_business_reg_eval", "arguments": _br("2027-04-01")},
                {"label": "smw gap", "rule_id": "hk_employment_eval", "arguments": _smw("2027-05-01")},
            ]
        },
    )
    assert compare["verification_tier"] == TIER1
    assert compare["schedule_coverage_complete"] is False
    assert len(compare["schedule_coverage_warnings"]) == 2
    assert compare["schedule_coverage_warning"] == " | ".join(compare["schedule_coverage_warnings"])
    # The domain warning aggregation is unchanged and kept separate.
    assert all("is after" not in w for w in compare["stale_weight_warnings"])

    all_covered = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {"label": "a", "rule_id": "hk_business_reg_eval", "arguments": _br("2026-04-01")},
                {"label": "b", "rule_id": "hk_business_reg_eval", "arguments": _br("2027-03-31")},
            ]
        },
    )
    assert all_covered["schedule_coverage_complete"] is True
    assert "schedule_coverage_warning" not in all_covered

    audit = execute_tool(
        "hk_rules_audit_draft",
        {
            "claims": [
                {
                    "claim_id": "br-2027",
                    "rule_id": "hk_business_reg_eval",
                    "arguments": _br("2027-04-01"),
                    "asserted_field": "total_payable_cents",
                    "claimed_value": 235_000,
                },
                {
                    "claim_id": "stamp",
                    "rule_id": "hk_stamp_duty_eval",
                    "arguments": _stamp(300_000_000),
                    "asserted_field": "duty_cents",
                    "claimed_value": 10_000,
                },
            ]
        },
    )
    assert audit["all_passed"] is True
    assert audit["verification_tier"] == TIER1
    assert audit["schedule_coverage_complete"] is False
    assert audit["schedule_coverage_warnings"][0].startswith("2027-04-01 is after 2027-03-31")

    no_dated = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {"label": "a", "rule_id": "hk_stamp_duty_eval", "arguments": _stamp(300_000_000)},
                {"label": "b", "rule_id": "hk_stamp_duty_eval", "arguments": _stamp(500_000_000)},
            ]
        },
    )
    assert "schedule_coverage_complete" not in no_dated


def test_compare_and_audit_draft_surface_cap91_coverage_gap() -> None:
    args = _cap91("2027-12-04")
    direct = execute_tool("hk_legal_aid_means_eval", args)
    compare = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {"label": "gap", "rule_id": "hk_legal_aid_means_eval", "arguments": args},
                {"label": "stamp", "rule_id": "hk_stamp_duty_eval", "arguments": _stamp(300_000_000)},
            ]
        },
    )
    assert compare["verification_tier"] == TIER1
    assert compare["schedule_coverage_complete"] is False
    assert compare["schedule_coverage_warning"].startswith("2027-12-04 is after 2027-12-03")

    audit = execute_tool(
        "hk_rules_audit_draft",
        {
            "claims": [
                {
                    "claim_id": "cap91-gap",
                    "rule_id": "hk_legal_aid_means_eval",
                    "arguments": args,
                    "asserted_field": "assessed_financial_resources_cents",
                    "claimed_value": direct["assessed_financial_resources_cents"],
                },
            ]
        },
    )
    assert audit["all_passed"] is True
    assert audit["verification_tier"] == TIER1
    assert audit["schedule_coverage_complete"] is False
    assert audit["schedule_coverage_warning"].startswith("2027-12-04 is after 2027-12-03")


@pytest.mark.parametrize(
    ("tool", "build", "first_gap", "asserted_field"),
    [
        ("hk_rd_patent_box_eval", _cap112_rd, "2028-03-31", "total_sch45_rd_deduction_cents"),
        ("hk_cap344_bmo_procurement_eval", _cap344, "2027-04-01", "min_tenders_required"),
        ("hk_sickness_parental_leave_eval", _cap57_leave, "2027-04-01", "daily_four_fifths_adw_cents"),
        ("hk_cap615_vatp_eval", _cap615_vatp, "2027-04-01", "required_compensation_cents"),
        ("hk_cap619_competition_eval", _cap619, "2027-04-01", "s93_max_pecuniary_penalty_cents"),
        ("hk_cap656_cap615_va_2026_eval", _cap656_va_2026, "2028-01-01", "required_ro_count"),
        ("hk_corridor_dta_wht_eval", _corridor_dta, "2027-04-01", "lowest_total_corridor_tax_cents"),
        ("hk_sfc_takeovers_r26_eval", _sfc_r26, "2027-04-01", "post_collective_voting_shares"),
    ],
)
def test_compare_and_audit_draft_surface_harmonized_tool_coverage_gaps(
    tool: str, build: Any, first_gap: str, asserted_field: str
) -> None:
    args = build(first_gap)
    direct = execute_tool(tool, args)
    compare = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {"label": "gap", "rule_id": tool, "arguments": args},
                {"label": "stamp", "rule_id": "hk_stamp_duty_eval", "arguments": _stamp(300_000_000)},
            ]
        },
    )
    assert compare["verification_tier"] == TIER1
    assert compare["schedule_coverage_complete"] is False
    assert compare["schedule_coverage_warning"].startswith(f"{first_gap} is after {direct['schedule_covered_until']}")

    audit = execute_tool(
        "hk_rules_audit_draft",
        {
            "claims": [
                {
                    "claim_id": f"{tool}-gap",
                    "rule_id": tool,
                    "arguments": args,
                    "asserted_field": asserted_field,
                    "claimed_value": direct[asserted_field],
                },
            ]
        },
    )
    assert audit["all_passed"] is True
    assert audit["verification_tier"] == TIER1
    assert audit["schedule_coverage_complete"] is False
    assert audit["schedule_coverage_warning"].startswith(f"{first_gap} is after {direct['schedule_covered_until']}")


def test_rest_receipt_carries_coverage_fields() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        resp = client.post("/v1/eval/hk_property_rates_eval", json=_rates("2027-04-01"))
        assert resp.status_code == 200
        body = resp.json()
        assert body["schedule_coverage_complete"] is False
        assert body["schedule_covered_until"] == "2027-03-31"
        assert body["verification_tier"] == TIER1
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_guard_steps_down_only_and_never_touches_stale_weight_warning() -> None:
    doc = {"covered_until": "2027-03-31", "coverage_kind": "annual_review"}
    for start_tier in ("tier3_lean4_proved", "tier2_boundary_swept", TIER1):
        res: dict[str, Any] = {"verification_tier": start_tier, "stale_weight_warning": "domain note"}
        _apply_schedule_coverage_guard(
            res, fact_file="facts/x.json", fact_doc=doc, governing_date="2027-04-01", schedule_label="limits"
        )
        assert res["verification_tier"] == TIER1
        assert res["stale_weight_warning"] == "domain note"

    kept: dict[str, Any] = {"verification_tier": "tier2_boundary_swept"}
    _apply_schedule_coverage_guard(
        kept, fact_file="facts/x.json", fact_doc=doc, governing_date="2027-03-31", schedule_label="limits"
    )
    assert kept == {
        "verification_tier": "tier2_boundary_swept",
        "schedule_covered_until": "2027-03-31",
        "schedule_coverage_complete": True,
    }


@pytest.mark.parametrize(
    "doc",
    [
        {},
        {"covered_until": None, "coverage_kind": "annual_review"},
        {"covered_until": 20270331, "coverage_kind": "annual_review"},
        {"covered_until": "20270331", "coverage_kind": "annual_review"},
        {"covered_until": "2027-3-31", "coverage_kind": "annual_review"},
        {"covered_until": "2027-02-30", "coverage_kind": "annual_review"},
        {"covered_until": "2027-03-31"},
        {"covered_until": "2027-03-31", "coverage_kind": "biennial"},
        ["2027-03-31"],
    ],
)
def test_malformed_coverage_pins_fail_closed(doc: Any) -> None:
    with pytest.raises(ValueError):
        read_schedule_coverage(doc, "facts/x.json")
    with pytest.raises(ValueError):
        _apply_schedule_coverage_guard(
            {}, fact_file="facts/x.json", fact_doc=doc, governing_date="2026-06-01", schedule_label="limits"
        )


@pytest.mark.parametrize("covered_from", [None, "", " 2026-04-01 ", "2026-4-01", "2026-02-30", 20260401, "2027-04-01"])
def test_malformed_covered_from_fails_closed(covered_from: Any) -> None:
    doc = {"covered_from": covered_from, "covered_until": "2027-03-31", "coverage_kind": "annual_review"}
    with pytest.raises(ValueError):
        _apply_schedule_coverage_guard(
            {}, fact_file="facts/x.json", fact_doc=doc, governing_date="2026-06-01", schedule_label="limits"
        )
    with pytest.raises(ValueError):
        _apply_schedule_coverage_guard(
            {},
            fact_file="facts/x.json",
            fact_doc={"covered_until": "2027-03-31", "coverage_kind": "annual_review"},
            governing_date="2026-06-01",
            schedule_label="limits",
            covered_from=covered_from,
        )


@pytest.mark.parametrize(
    ("leave_type", "commencement_date", "confinement_or_birth_date", "expect_complete"),
    [
        ("maternity", "2027-03-20", "2027-03-31", True),
        ("maternity", "2027-03-20", "2027-04-01", False),
        ("paternity", "2027-03-31", "2027-03-20", True),
        ("paternity", "2027-04-01", "2027-03-20", False),
    ],
)
def test_cap57_leave_coverage_guard_uses_later_of_commencement_and_confinement_date(
    leave_type: str,
    commencement_date: str,
    confinement_or_birth_date: str,
    expect_complete: bool,
) -> None:
    res = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": leave_type,
            "leave_commencement_date": commencement_date,
            "confinement_or_birth_date": confinement_or_birth_date,
            "total_wages_12m_cents": 36_500_000,
            "continuous_employment_weeks": 40,
        },
    )
    assert res["schedule_coverage_complete"] is expect_complete
    assert res["schedule_covered_until"] == "2027-03-31"
    if expect_complete:
        assert "schedule_coverage_warning" not in res
        assert res["verification_tier"] != TIER1
    else:
        assert res["verification_tier"] == TIER1
        assert res["schedule_coverage_warning"].startswith(
            f"{max(commencement_date, confinement_or_birth_date)} is after 2027-03-31"
        )


def test_cap57_sickness_coverage_guard_ignores_unused_confinement_date() -> None:
    covered = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "sickness",
            "is_pregnancy_related_sickness": True,
            "leave_commencement_date": "2026-08-15",
            "confinement_or_birth_date": "2027-04-15",
            "total_wages_12m_cents": 36_500_000,
            "leave_days_requested": 1,
        },
    )
    assert covered["schedule_coverage_complete"] is True
    assert covered["schedule_covered_until"] == "2027-03-31"
    assert "schedule_coverage_warning" not in covered
    assert covered["verification_tier"] != TIER1

    past_horizon = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "sickness",
            "leave_commencement_date": "2027-04-01",
            "total_wages_12m_cents": 36_500_000,
            "leave_days_requested": 4,
        },
    )
    assert past_horizon["schedule_coverage_complete"] is False
    assert past_horizon["schedule_covered_until"] == "2027-03-31"
    assert past_horizon["verification_tier"] == TIER1
    assert past_horizon["schedule_coverage_warning"].startswith("2027-04-01 is after 2027-03-31")


def test_welfare_oala_wfa_coverage_guard_clears_lean_theorems() -> None:
    before = execute_tool(
        "hk_oala_wfa_eval",
        {
            "scheme": "oala",
            "assessment_date": "2025-03-31",
            "applicant_age": 65,
            "marital_status": "single",
            "base_monthly_income_cents": 100000,
            "gross_assets_cents": 10000000,
        },
    )
    assert before["schedule_coverage_complete"] is False
    assert before["schedule_covered_from"] == "2025-04-01"
    assert before["schedule_covered_until"] == "2027-03-31"
    assert before["verification_tier"] == TIER1
    assert before["lean_theorems"] == []

    within = execute_tool("hk_oala_wfa_eval", _oala_wfa("2026-05-01"))
    assert within["schedule_coverage_complete"] is True
    assert within["verification_tier"] == "tier3_lean4_proved"
    assert len(within["lean_theorems"]) > 0

    after = execute_tool("hk_oala_wfa_eval", _oala_wfa("2027-04-01"))
    assert after["schedule_coverage_complete"] is False
    assert after["schedule_covered_until"] == "2027-03-31"
    assert after["verification_tier"] == TIER1
    assert after["lean_theorems"] == []

