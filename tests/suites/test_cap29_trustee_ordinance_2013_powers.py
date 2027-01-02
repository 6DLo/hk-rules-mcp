"""Unit, boundary-sweep, monotonicity, vector, and HTTP 422 tests for Cap. 29 Trustee Ordinance & Cap. 257."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap29_trustee_ordinance_2013_powers.json"
FACT_FILE = REPO_ROOT / "facts" / "cap29_trustee_ordinance_2013_powers.json"
TOOL_NAME = "hk_cap29_trustee_ordinance_eval"


def _eval(payload: dict[str, Any]) -> dict[str, Any]:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        return dict(execute_tool(TOOL_NAME, payload))
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_all_vectors_pass() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["tool"] == TOOL_NAME
        assert vec["source_type"] == "clean_room_synthetic"
        out = _eval(vec["input"])
        assert out["ok"] is True
        for key, expected_val in vec["expect"].items():
            assert out[key] == expected_val, f"{vec['id']} field {key}: got {out[key]!r}, expected {expected_val!r}"
        assert isinstance(out["fact_provenance"], list)
        assert len(out["fact_provenance"]) == 1
        assert out["fact_provenance"][0]["file"] == "facts/cap29_trustee_ordinance_2013_powers.json"
        assert out["fact_provenance"][0]["sha256"]


def test_s41w_transitional_date_and_scope_boundary_sweeps() -> None:
    # Pre-2013 trust crossing 2013-12-01 (commencement) and 2014-12-01 (1y grace expiry)
    for action_date, exp_regime, exp_in_force, exp_invalid in (
        ("2013-11-30", "pre_2013_commencement", False, False),
        ("2013-12-01", "pre_2013_trust_one_year_grace_period", False, False),
        ("2014-11-30", "pre_2013_trust_one_year_grace_period", False, False),
        ("2014-12-01", "pre_2013_trust_post_grace_s41w_active", True, True),
        ("2014-12-02", "pre_2013_trust_post_grace_s41w_active", True, True),
    ):
        out = _eval(
            {
                "mode": "exemption_clause_s41w",
                "trust_created_date": "2013-11-30",
                "breach_or_action_date": action_date,
                "trustee_professional_capacity": True,
                "trustee_remunerated": True,
                "breach_fault_level": "gross_negligence",
                "clause_type": "exemption_exoneration",
            }
        )
        assert out["temporal_regime"] == exp_regime
        assert out["s41w_temporally_in_force"] is exp_in_force
        assert out["clause_invalid_under_s41w"] is exp_invalid
        assert out["s41w_effective_date_for_trust"] == "2014-12-01"

    # Trust created on 2013-11-30 vs 2013-12-01 vs 2013-12-02 with action on 2013-12-02
    for created, exp_eff, exp_invalid in (
        ("2013-11-30", "2014-12-01", False),
        ("2013-12-01", "2013-12-01", True),
        ("2013-12-02", "2013-12-01", True),
    ):
        out = _eval(
            {
                "mode": "exemption_clause_s41w",
                "trust_created_date": created,
                "breach_or_action_date": "2013-12-02",
                "trustee_professional_capacity": True,
                "trustee_remunerated": True,
                "breach_fault_level": "wilful_misconduct",
                "clause_type": "indemnity_out_of_trust_property",
            }
        )
        assert out["s41w_effective_date_for_trust"] == exp_eff
        assert out["clause_invalid_under_s41w"] is exp_invalid

    # Scope gate: must be BOTH professional AND remunerated (and not MPF)
    for prof, remun, mpf, exp_scope in (
        (False, False, False, False),
        (True, False, False, False),
        (False, True, False, False),
        (True, True, True, False),
        (True, True, False, True),
    ):
        out = _eval(
            {
                "mode": "exemption_clause_s41w",
                "trust_created_date": "2020-01-01",
                "breach_or_action_date": "2025-01-01",
                "trustee_professional_capacity": prof,
                "trustee_remunerated": remun,
                "is_mpf_registered_scheme": mpf,
                "breach_fault_level": "gross_negligence",
                "clause_type": "both_exemption_and_indemnity",
            }
        )
        assert out["trustee_in_s41w_scope"] is exp_scope
        assert out["clause_invalid_under_s41w"] is exp_scope

    # MPF Cap. 485 s. 26(a)-(b) matrix across all four fault levels
    for fault, exp_overall, exp_tier, exp_unparam, exp_code in (
        ("fraud", True, "tier3_lean4_proved", False, "excluded_s41w2_void_under_cap485_s26"),
        ("wilful_misconduct", True, "tier3_lean4_proved", False, "excluded_s41w2_void_under_cap485_s26"),
        (
            "gross_negligence",
            None,
            "tier1_official_vectors",
            True,
            "excluded_s41w2_cap485_s26b_recklessness_boundary_unparameterized",
        ),
        (
            "ordinary_negligence_or_innocent_breach",
            False,
            "tier3_lean4_proved",
            False,
            "excluded_s41w2_permitted_under_cap485_s26",
        ),
    ):
        mpf_out = _eval(
            {
                "mode": "exemption_clause_s41w",
                "trust_created_date": "2020-01-01",
                "breach_or_action_date": "2026-01-01",
                "trustee_professional_capacity": True,
                "trustee_remunerated": True,
                "is_mpf_registered_scheme": True,
                "breach_fault_level": fault,
                "clause_type": "both_exemption_and_indemnity",
            }
        )
        assert mpf_out["clause_invalid_under_s41w"] is False
        assert mpf_out["cap485_s26_separate_regime_flag"] is True
        assert mpf_out["clause_invalid_overall"] is exp_overall
        assert mpf_out["verification_tier"] == exp_tier
        assert mpf_out["mpf_s26b_recklessness_unparameterized"] is exp_unparam
        assert mpf_out["reason_code"] == exp_code
        if exp_unparam:
            assert mpf_out["lean_theorems"] == []
        else:
            assert len(mpf_out["lean_theorems"]) == 8


def test_s3a_duty_of_care_and_schedule2_equity_boundary_sweeps() -> None:
    # Post-2013 HK$5B market cap cliff: threshold - 1 / threshold / threshold + 1
    cap_5b = 500_000_000_000
    for mcap, exp_ok in ((cap_5b - 1, False), (cap_5b, True), (cap_5b + 1, True)):
        out = _eval(
            {
                "mode": "duty_of_care_s3a_sch2",
                "trust_created_date": "2015-01-01",
                "action_date": "2025-01-01",
                "power_category": "investment_s4_s5_s7_s11_s12_s41i",
                "acting_in_course_of_business_or_profession": True,
                "check_schedule2_listed_equity": True,
                "issuer_market_cap_cents": mcap,
                "dividend_years_in_last_5": 3,
                "dividends_all_cash": False,
                "listed_on_recognized_or_specified_exchange": True,
                "is_structured_product_cap571": False,
            }
        )
        assert out["sch2_listed_equity_authorized"] is exp_ok

    # Post-2013 dividend years cliff: 2 / 3 / 4 out of 5
    for dy, exp_ok in ((2, False), (3, True), (4, True)):
        out = _eval(
            {
                "mode": "duty_of_care_s3a_sch2",
                "trust_created_date": "2015-01-01",
                "action_date": "2025-01-01",
                "power_category": "investment_s4_s5_s7_s11_s12_s41i",
                "acting_in_course_of_business_or_profession": False,
                "check_schedule2_listed_equity": True,
                "issuer_market_cap_cents": cap_5b,
                "dividend_years_in_last_5": dy,
                "dividends_all_cash": False,
                "listed_on_recognized_or_specified_exchange": True,
                "is_structured_product_cap571": False,
            }
        )
        assert out["sch2_listed_equity_authorized"] is exp_ok

    # Pre-2013 HK$10B market cap cliff & cash-only 5/5 dividend check
    cap_10b = 1_000_000_000_000
    for mcap, dy, cash, exp_ok, exp_fail in (
        (cap_10b - 1, 5, True, False, "below_min_market_cap_threshold"),
        (cap_10b, 4, True, False, "insufficient_dividend_years_in_last_5"),
        (cap_10b, 5, False, False, "pre2013_cash_only_dividend_required"),
        (cap_10b, 5, True, True, None),
    ):
        out = _eval(
            {
                "mode": "duty_of_care_s3a_sch2",
                "trust_created_date": "2005-01-01",
                "action_date": "2013-11-30",
                "power_category": "investment_s4_s5_s7_s11_s12_s41i",
                "acting_in_course_of_business_or_profession": True,
                "check_schedule2_listed_equity": True,
                "issuer_market_cap_cents": mcap,
                "dividend_years_in_last_5": dy,
                "dividends_all_cash": cash,
                "listed_on_recognized_or_specified_exchange": True,
                "is_structured_product_cap571": False,
            }
        )
        assert out["sch2_listed_equity_authorized"] is exp_ok
        assert out["sch2_failure_reason"] == exp_fail

    # Non-Schedule 3 power never triggers statutory duty of care
    non_sch3 = _eval(
        {
            "mode": "duty_of_care_s3a_sch2",
            "trust_created_date": "2020-01-01",
            "action_date": "2026-01-01",
            "power_category": "other_non_schedule3_power",
            "acting_in_course_of_business_or_profession": True,
        }
    )
    assert non_sch3["power_in_schedule3"] is False
    assert non_sch3["statutory_duty_of_care_applies"] is False
    assert non_sch3["duty_of_care_status"] == "outside_schedule3_common_law_applies"


def test_part4d_s41x_s41y_boundaries() -> None:
    # Redomiciliation cutoff sweep: 2025-05-22 / 2025-05-23 / 2025-05-24
    for eval_d, exp_qual in (("2025-05-22", False), ("2025-05-23", True), ("2025-05-24", True)):
        out = _eval(
            {
                "mode": "reserved_powers_forced_heirship_s41x_s41y",
                "trust_created_date": "2020-01-01",
                "evaluation_date": eval_d,
                "settlor_reserved_power_scope": "investment_or_asset_management_only",
                "evaluate_s41y_forced_heirship": True,
                "expressly_governed_by_hk_law": True,
                "all_trustees_qualifying_status": "redomiciled_company_cap622_part17a",
                "transfer_timing": "lifetime_inter_vivos",
                "property_kind": "movable",
                "capacity_under_hk_law": False,
                "capacity_under_domicile_or_nationality_law": False,
                "capacity_under_proper_law_of_transfer": True,
            }
        )
        assert out["s41y_trustee_qualifies"] is exp_qual
        assert out["s41y_firewall_applies"] is exp_qual

    # Testamentary transfer excluded even when all other s. 41Y criteria pass
    testamentary = _eval(
        {
            "mode": "reserved_powers_forced_heirship_s41x_s41y",
            "trust_created_date": "2020-01-01",
            "evaluation_date": "2026-01-01",
            "settlor_reserved_power_scope": "beyond_investment_or_asset_management",
            "evaluate_s41y_forced_heirship": True,
            "expressly_governed_by_hk_law": True,
            "all_trustees_qualifying_status": "hk_ordinarily_resident_individual",
            "transfer_timing": "testamentary_on_death",
            "property_kind": "movable",
            "capacity_under_hk_law": True,
            "capacity_under_domicile_or_nationality_law": True,
            "capacity_under_proper_law_of_transfer": True,
        }
    )
    assert testamentary["s41x_safe_harbour_applies"] is False
    assert testamentary["s41y_firewall_applies"] is False
    assert testamentary["s41y_failure_reason"] == "testamentary_transfer_excluded_s41y2"


def test_cap257_perpetuities_and_accumulations_boundary_sweeps() -> None:
    # 1970-03-13 and 2013-12-01 cutoffs: day - 1 / day / day + 1
    for eff_d, exp_regime in (
        ("1970-03-12", "pre_1970_common_law"),
        ("1970-03-13", "part3_legacy_1970_to_2013"),
        ("2013-11-30", "part3_legacy_1970_to_2013"),
        ("2013-12-01", "part2_post_2013_reform"),
        ("2013-12-02", "part2_post_2013_reform"),
    ):
        out = _eval(
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": eff_d,
                "instrument_kind": "inter_vivos_trust_instrument",
                "trust_category": "non_charitable_beneficiary_trust",
            }
        )
        assert out["cap257_regime"] == exp_regime

    # Part 3 s. 6(1) 80-year cliff: 79 / 80 / 81
    for years, exp_valid in ((79, True), (80, True), (81, False)):
        out = _eval(
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": "2010-01-01",
                "instrument_kind": "inter_vivos_trust_instrument",
                "trust_category": "non_charitable_beneficiary_trust",
                "specified_perpetuity_years": years,
            }
        )
        assert out["specified_perpetuity_valid"] is exp_valid

    # Part 2 charitable s. 3B(2) 21-year cliff: 20 / 21 / 22 + leap-day clamp
    for years, exp_trunc in ((20, False), (21, False), (22, True)):
        out = _eval(
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": "2016-02-29",
                "instrument_kind": "inter_vivos_trust_instrument",
                "trust_category": "charitable_trust",
                "has_income_accumulation_clause": True,
                "accumulation_start_date": "2016-02-29",
                "proposed_accumulation_years": years,
            }
        )
        assert out["charitable_s3b_21y_cap_applies"] is True
        assert out["accumulation_truncated_at_21y_s3b"] is exp_trunc
        assert out["charitable_s3b_accumulation_end_date"] == "2037-02-28"

    # Special power appointment under Part 3 cannot specify fresh s. 6(1) period (s. 6(2))
    sp_fresh = _eval(
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "2020-01-01",
            "instrument_kind": "special_power_appointment",
            "power_creating_instrument_effective_date": "2005-01-01",
            "trust_category": "non_charitable_beneficiary_trust",
            "specified_perpetuity_years": 50,
        }
    )
    assert sp_fresh["specified_perpetuity_valid"] is False
    assert sp_fresh["perpetuity_period_status"] == "invalid_fresh_s6_period_on_special_power_s6_2"

    # Charitable trust court order exception under s. 3B(1)
    court_ord = _eval(
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "2024-01-01",
            "instrument_kind": "inter_vivos_trust_instrument",
            "trust_category": "charitable_trust",
            "has_income_accumulation_clause": True,
            "proposed_accumulation_years": 50,
            "accumulation_by_court_order": True,
        }
    )
    assert court_ord["charitable_s3b_21y_cap_applies"] is False
    assert court_ord["accumulation_status"] == "charitable_exempt_court_order_s3b_1"

    # Pre-2013 & pre-1970 charitable trusts ALWAYS retain unlimited perpetual duration
    for eff_d, years, exp_regime in (
        ("1968-01-01", 120, "pre_1970_common_law"),
        ("2005-01-01", 120, "part3_legacy_1970_to_2013"),
        ("2025-01-01", 120, "part2_post_2013_reform"),
    ):
        ch = _eval(
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": eff_d,
                "instrument_kind": "inter_vivos_trust_instrument",
                "trust_category": "charitable_trust",
                "specified_perpetuity_years": years,
            }
        )
        assert ch["cap257_regime"] == exp_regime
        assert ch["unlimited_duration_permitted"] is True
        assert ch["charitable_perpetual_duration_exempt"] is True
        assert ch["specified_perpetuity_valid"] is True

    # Pre-1970 Thellusson Act: inter vivos no 21y in gross vs settlor life permitted vs will 21y from death
    pre70_iv = _eval(
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "1968-01-01",
            "instrument_kind": "inter_vivos_trust_instrument",
            "trust_category": "non_charitable_beneficiary_trust",
            "has_income_accumulation_clause": True,
            "proposed_accumulation_years": 21,
        }
    )
    assert pre70_iv["effective_accumulation_cap_years"] is None
    assert pre70_iv["accumulation_status"] == "pre_1970_thellusson_no_21y_inter_vivos_in_gross"

    pre70_life = _eval(
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "1968-01-01",
            "instrument_kind": "inter_vivos_trust_instrument",
            "trust_category": "non_charitable_beneficiary_trust",
            "has_income_accumulation_clause": True,
            "accumulation_ceases_on_settlor_death": True,
        }
    )
    assert pre70_life["effective_accumulation_cap_years"] is None
    assert pre70_life["accumulation_status"] == "pre_1970_thellusson_settlor_life_permitted"

    pre70_will = _eval(
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "1969-01-01",
            "instrument_kind": "will",
            "will_execution_date": "1968-01-01",
            "trust_category": "non_charitable_beneficiary_trust",
            "has_income_accumulation_clause": True,
            "proposed_accumulation_years": 21,
        }
    )
    assert pre70_will["effective_accumulation_cap_years"] == 21
    assert pre70_will["accumulation_status"] == "pre_1970_thellusson_will_21y_from_death_or_minority"


def test_zero_dead_keys_in_facts_file() -> None:
    facts = json.loads(FACT_FILE.read_text(encoding="utf-8"))
    src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "cap29_trustee_ordinance_2013_powers.py").read_text(
        encoding="utf-8"
    )
    metadata_keys = {"dataset_id", "module", "ordinance", "source_provider", "upstream_url", "retrieved_date"}
    for top_k, top_v in facts.items():
        if top_k in metadata_keys:
            continue
        assert f'"{top_k}"' in src, f"Unused top-level facts key {top_k!r}"
        if isinstance(top_v, dict):
            for sub_k in top_v:
                assert f'"{sub_k}"' in src, f"Unused nested facts key {top_k}.{sub_k!r}"


def test_http_422_bad_inputs_and_chronological_guards() -> None:
    bad_payloads: list[dict[str, Any]] = [
        # Unknown mode
        {"mode": "invalid_mode"},
        # Explicit null
        {
            "mode": "exemption_clause_s41w",
            "trust_created_date": "2020-01-01",
            "breach_or_action_date": "2025-01-01",
            "trustee_professional_capacity": True,
            "trustee_remunerated": True,
            "is_mpf_registered_scheme": None,
            "breach_fault_level": "fraud",
            "clause_type": "exemption_exoneration",
        },
        # Cross-mode field rejected
        {
            "mode": "exemption_clause_s41w",
            "trust_created_date": "2020-01-01",
            "breach_or_action_date": "2025-01-01",
            "trustee_professional_capacity": True,
            "trustee_remunerated": True,
            "breach_fault_level": "fraud",
            "clause_type": "exemption_exoneration",
            "power_category": "insurance_s21",
        },
        # Chronological violation: breach_or_action_date < trust_created_date
        {
            "mode": "exemption_clause_s41w",
            "trust_created_date": "2020-01-02",
            "breach_or_action_date": "2020-01-01",
            "trustee_professional_capacity": True,
            "trustee_remunerated": True,
            "breach_fault_level": "gross_negligence",
            "clause_type": "exemption_exoneration",
        },
        # Whitespace in ISO date
        {
            "mode": "exemption_clause_s41w",
            "trust_created_date": " 2020-01-01",
            "breach_or_action_date": "2025-01-01",
            "trustee_professional_capacity": True,
            "trustee_remunerated": True,
            "breach_fault_level": "gross_negligence",
            "clause_type": "exemption_exoneration",
        },
        # Non-existent leap day
        {
            "mode": "duty_of_care_s3a_sch2",
            "trust_created_date": "2025-02-29",
            "action_date": "2025-03-01",
            "power_category": "insurance_s21",
            "acting_in_course_of_business_or_profession": True,
        },
        # Schedule 2 equity check with non-investment power
        {
            "mode": "duty_of_care_s3a_sch2",
            "trust_created_date": "2020-01-01",
            "action_date": "2025-01-01",
            "power_category": "insurance_s21",
            "acting_in_course_of_business_or_profession": True,
            "check_schedule2_listed_equity": True,
            "issuer_market_cap_cents": 500000000000,
            "dividend_years_in_last_5": 3,
            "dividends_all_cash": True,
            "listed_on_recognized_or_specified_exchange": True,
            "is_structured_product_cap571": False,
        },
        # Chronologically impossible pre-2013 court invalidity on post-2013 trust
        {
            "mode": "reserved_powers_forced_heirship_s41x_s41y",
            "trust_created_date": "2014-01-01",
            "evaluation_date": "2020-01-01",
            "settlor_reserved_power_scope": "investment_or_asset_management_only",
            "declared_invalid_by_court_pre_2013": True,
        },
        # Trustee acted in accordance with reserved power when scope is 'none'
        {
            "mode": "reserved_powers_forced_heirship_s41x_s41y",
            "trust_created_date": "2020-01-01",
            "evaluation_date": "2025-01-01",
            "settlor_reserved_power_scope": "none",
            "trustee_acted_in_accordance_with_reserved_power": True,
        },
        # Will executed after effective date
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "2020-01-01",
            "instrument_kind": "will",
            "will_execution_date": "2020-01-02",
            "trust_category": "non_charitable_beneficiary_trust",
        },
        # Special power missing power_creating_instrument_effective_date
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "2020-01-01",
            "instrument_kind": "special_power_appointment",
            "trust_category": "non_charitable_beneficiary_trust",
        },
        # Accumulation start date before instrument effective date
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "2020-05-01",
            "instrument_kind": "inter_vivos_trust_instrument",
            "trust_category": "charitable_trust",
            "has_income_accumulation_clause": True,
            "accumulation_start_date": "2020-04-30",
        },
        # Accumulation extra field passed when has_income_accumulation_clause=false
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "2020-05-01",
            "instrument_kind": "inter_vivos_trust_instrument",
            "trust_category": "charitable_trust",
            "has_income_accumulation_clause": False,
            "proposed_accumulation_years": 25,
        },
        # Incoherent testamentary will with accumulation_ceases_on_settlor_death=true (s. 3B(3) / s. 17(1)(a))
        {
            "mode": "perpetuities_accumulations_cap257",
            "instrument_effective_date": "2024-05-01",
            "instrument_kind": "will",
            "will_execution_date": "2020-01-01",
            "trust_category": "charitable_trust",
            "has_income_accumulation_clause": True,
            "accumulation_ceases_on_settlor_death": True,
        },
    ]

    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        for bad in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL_NAME}", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad!r}, got {resp.status_code}: {resp.text}"
            with pytest.raises(ValueError):
                execute_tool(TOOL_NAME, bad)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
