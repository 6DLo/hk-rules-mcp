"""Unit, boundary-sweep, and direct HTTP 422 tests for Cap. 485 Part IVA MPF Intermediary Registration (#437)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap485_mpfa_intermediary_registration import (
    CPD_FACT_FILE,
    LEAN_THEOREMS,
    STATUTE_FACT_FILE,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap485_mpfa_intermediary_registration.json"


def test_worked_vectors_all_pass_and_carry_dual_provenance() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        prov = res["fact_provenance"]
        assert len(prov) == 2
        assert {p["file"] for p in prov} == {STATUTE_FACT_FILE, CPD_FACT_FILE}
        by_file = {p["file"]: p for p in prov}
        assert by_file[STATUTE_FACT_FILE]["authority_class"] == "hksar_statute"
        assert by_file[CPD_FACT_FILE]["authority_class"] == "hk_regulator_nonstatutory"
        for k, v in vec["expect"].items():
            assert res[k] == v, f"Vector {vec['id']} mismatch on {k}: got {res[k]!r}, expected {v!r}"


def test_effective_date_cutoff_boundary_sweeps() -> None:
    # 1. Part IVA commencement: 2012-10-31 vs 2012-11-01
    pre = execute_tool(TOOL, {"evaluation_date": "2012-10-31", "applicant_role": "principal_intermediary", "is_individual": False})
    on = execute_tool(TOOL, {"evaluation_date": "2012-11-01", "applicant_role": "principal_intermediary", "is_individual": False})
    assert pre["part_iva_active"] is False and pre["regime_phase"] == "pre_part_iva" and pre["registration_eligible"] is False
    assert on["part_iva_active"] is True and on["regime_phase"] == "part_iva_legacy_oci_sro"

    # 2. Guidelines VI.4 v1 commencement: 2012-12-31 vs 2013-01-01
    si_base = {
        "applicant_role": "subsidiary_intermediary",
        "is_individual": True,
        "type_b_hkma": True,
        "attached_to_active_pi": True,
        "pi_frontline_regulator": "hkma",
        "exam_passed_within_1y": True,
        "evaluate_cpd": True,
        "cpd_core_hours_tenths": 0,
        "cpd_non_core_hours_tenths": 0,
    }
    pre_v1 = execute_tool(TOOL, {**si_base, "evaluation_date": "2012-12-31"})
    on_v1 = execute_tool(TOOL, {**si_base, "evaluation_date": "2013-01-01"})
    assert pre_v1["cpd_applicable"] is False and pre_v1["cpd_regime"] == "pre_vi4_guidelines"
    assert on_v1["cpd_applicable"] is True and on_v1["cpd_regime"] == "vi4_v1_2013_to_2023"
    assert on_v1["cpd_required_total_tenths"] == 100 and on_v1["cpd_required_core_tenths"] == 20

    # 3. IA insurer takeover: 2017-06-25 vs 2017-06-26
    pre_ia1 = execute_tool(TOOL, {"evaluation_date": "2017-06-25", "applicant_role": "principal_intermediary", "is_individual": False, "type_a_ia": True, "approved_ro_count": 1})
    on_ia1 = execute_tool(TOOL, {"evaluation_date": "2017-06-26", "applicant_role": "principal_intermediary", "is_individual": False, "type_a_ia": True, "approved_ro_count": 1})
    assert pre_ia1["ia_regulatory_phase"] == "legacy_oci_sro"
    assert on_ia1["ia_regulatory_phase"] == "ia_insurer_sro_intermediary"

    # 4. Cap. 485C fees commencement: 2017-12-31 vs 2018-01-01
    pre_fee = execute_tool(TOOL, {"evaluation_date": "2017-12-31", "applicant_role": "principal_intermediary", "is_individual": False, "type_a_sfc": True, "approved_ro_count": 1})
    on_fee = execute_tool(TOOL, {"evaluation_date": "2018-01-01", "applicant_role": "principal_intermediary", "is_individual": False, "type_a_sfc": True, "approved_ro_count": 1})
    assert pre_fee["fees_regime_active"] is False and pre_fee["application_fee_cents"] == 0 and pre_fee["annual_fee_cents"] == 0
    assert on_fee["fees_regime_active"] is True and on_fee["application_fee_cents"] == 234_000 and on_fee["annual_fee_cents"] == 143_000

    # 5. IA intermediary direct takeover: 2019-09-22 vs 2019-09-23
    pre_ia2 = execute_tool(TOOL, {"evaluation_date": "2019-09-22", "applicant_role": "principal_intermediary", "is_individual": False, "type_a_ia": True, "approved_ro_count": 1})
    on_ia2 = execute_tool(TOOL, {"evaluation_date": "2019-09-23", "applicant_role": "principal_intermediary", "is_individual": False, "type_a_ia": True, "approved_ro_count": 1})
    assert pre_ia2["ia_regulatory_phase"] == "ia_insurer_sro_intermediary"
    assert on_ia2["ia_regulatory_phase"] == "ia_direct_licensing"

    # 6. Guidelines VI.4 v2 (15h/4h core) commencement: 2023-12-31 vs 2024-01-01
    pre_v2 = execute_tool(TOOL, {**si_base, "evaluation_date": "2023-12-31", "cpd_core_hours_tenths": 20, "cpd_non_core_hours_tenths": 80})
    on_v2 = execute_tool(TOOL, {**si_base, "evaluation_date": "2024-01-01", "cpd_core_hours_tenths": 20, "cpd_non_core_hours_tenths": 80})
    assert pre_v2["cpd_compliant"] is True and pre_v2["cpd_required_total_tenths"] == 100
    assert on_v2["cpd_compliant"] is False and on_v2["cpd_required_total_tenths"] == 150
    assert on_v2["cpd_total_shortfall_tenths"] == 50 and on_v2["cpd_core_shortfall_tenths"] == 20


def test_s34zw6_penalty_ceiling_crossover_and_monotonicity() -> None:
    # Exact crossover between 333,333,333 cents (3x = 999,999,999 < 10M) and 333,333,334 cents (3x = 1,000,000,002 > 10M)
    base = {
        "evaluation_date": "2026-06-01",
        "applicant_role": "principal_intermediary",
        "is_individual": False,
        "type_a_sfc": True,
        "approved_ro_count": 1,
        "disciplinary_basis": "performance_requirement_breach",
    }
    below = execute_tool(TOOL, {**base, "profit_gained_or_loss_avoided_cents": 333_333_333, "proposed_pecuniary_penalty_cents": 1_000_000_000})
    above = execute_tool(TOOL, {**base, "profit_gained_or_loss_avoided_cents": 333_333_334, "proposed_pecuniary_penalty_cents": 1_000_000_002})
    over = execute_tool(TOOL, {**base, "profit_gained_or_loss_avoided_cents": 333_333_334, "proposed_pecuniary_penalty_cents": 1_000_000_003})

    assert below["s34zw_penalty_ceiling_cents"] == 1_000_000_000
    assert below["s34zw_binding_limb"] == "fixed_10m_hkd"
    assert below["proposed_penalty_within_ceiling"] is True and below["proposed_penalty_excess_cents"] == 0

    assert above["s34zw_penalty_ceiling_cents"] == 1_000_000_002
    assert above["s34zw_binding_limb"] == "three_times_profit_or_loss_avoided"
    assert above["proposed_penalty_within_ceiling"] is True and above["proposed_penalty_excess_cents"] == 0

    assert over["proposed_penalty_within_ceiling"] is False and over["proposed_penalty_excess_cents"] == 1

    # Monotonicity sweep across wide range
    prev = 0
    for profit in (0, 1, 100_000_000, 333_333_333, 333_333_334, 500_000_000, 10_000_000_000):
        r = execute_tool(TOOL, {**base, "profit_gained_or_loss_avoided_cents": profit})
        assert r["s34zw_penalty_ceiling_cents"] >= prev
        prev = r["s34zw_penalty_ceiling_cents"]


def test_cpd_prorata_quarterly_boundaries_v1_and_v2() -> None:
    si_base = {
        "applicant_role": "subsidiary_intermediary",
        "is_individual": True,
        "type_b_ia": True,
        "attached_to_active_pi": True,
        "pi_frontline_regulator": "ia",
        "exam_passed_within_1y": True,
        "evaluate_cpd": True,
    }
    v1_expected = {
        "existing_or_q1": (100, 20),
        "new_q2_apr_jun": (80, 20),
        "new_q3_jul_sep": (60, 20),
        "new_q4_oct_dec": (0, 0),
    }
    v2_expected = {
        "existing_or_q1": (150, 40),
        "new_q2_apr_jun": (120, 40),
        "new_q3_jul_sep": (80, 40),
        "new_q4_oct_dec": (0, 0),
    }
    for qtr, (req_tot, req_core) in v1_expected.items():
        r_exact = execute_tool(TOOL, {**si_base, "evaluation_date": "2023-06-01", "cpd_registration_quarter": qtr, "cpd_core_hours_tenths": req_core, "cpd_non_core_hours_tenths": req_tot - req_core})
        assert r_exact["cpd_required_total_tenths"] == req_tot
        assert r_exact["cpd_required_core_tenths"] == req_core
        assert r_exact["cpd_compliant"] is True
        if req_tot > 0:
            r_short = execute_tool(TOOL, {**si_base, "evaluation_date": "2023-06-01", "cpd_registration_quarter": qtr, "cpd_core_hours_tenths": req_core, "cpd_non_core_hours_tenths": req_tot - req_core - 1})
            assert r_short["cpd_compliant"] is False and r_short["cpd_total_shortfall_tenths"] == 1
    for qtr, (req_tot, req_core) in v2_expected.items():
        r_exact = execute_tool(TOOL, {**si_base, "evaluation_date": "2025-06-01", "cpd_registration_quarter": qtr, "cpd_core_hours_tenths": req_core, "cpd_non_core_hours_tenths": req_tot - req_core})
        assert r_exact["cpd_required_total_tenths"] == req_tot
        assert r_exact["cpd_required_core_tenths"] == req_core
        assert r_exact["cpd_compliant"] is True
        if req_core > 0:
            r_core_short = execute_tool(TOOL, {**si_base, "evaluation_date": "2025-06-01", "cpd_registration_quarter": qtr, "cpd_core_hours_tenths": req_core - 1, "cpd_non_core_hours_tenths": req_tot - req_core + 1})
            assert r_core_short["cpd_compliant"] is False and r_core_short["cpd_core_shortfall_tenths"] == 1 and r_core_short["cpd_total_shortfall_tenths"] == 0


def test_s34l3_restricted_title_and_s34m_exemptions_matrix() -> None:
    # Unregistered person using restricted title -> s. 34N(4) Level 6 + HK$2k/d, 0 jail
    title_breach = execute_tool(
        TOOL,
        {
            "evaluation_date": "2026-06-01",
            "applicant_role": "unregistered_person",
            "activity_conduct": "restricted_title_only",
            "continuing_offence_days": 3,
        },
    )
    assert title_breach["s34l_breach"] is True
    assert title_breach["s34n_offence_provision"] == "s34n_4_restricted_title"
    assert title_breach["s34n_indictment_max_fine_cents"] == 0
    assert title_breach["s34n_summary_max_fine_cents"] == 10_000_000
    assert title_breach["s34n_summary_max_imprisonment_months"] == 0
    assert title_breach["s34n_summary_daily_fine_cents"] == 200_000
    assert title_breach["s34n_summary_total_monetary_cents"] == 10_600_000

    # Broad exemptions (s. 34M(3) & s. 34F(2)) exempt inducement & advice, NOT restricted title
    for ex in ("trustee_employer_service_provider_statutory_duty", "mpfa_statutory_function", "sfc_s105_authorized_ad"):
        ok_ind = execute_tool(
            TOOL,
            {
                "evaluation_date": "2026-06-01",
                "applicant_role": "unregistered_person",
                "activity_conduct": "regulated_activity_inducement",
                "statutory_exemption": ex,
            },
        )
        assert ok_ind["s34l_breach"] is False
        bad_title = execute_tool(
            TOOL,
            {
                "evaluation_date": "2026-06-01",
                "applicant_role": "unregistered_person",
                "activity_conduct": "restricted_title_only",
                "statutory_exemption": ex,
            },
        )
        assert bad_title["s34l_breach"] is True

    # Advice-only exemptions (s. 34M(4)-(6)) exempt regulated_advice_only, NOT inducement
    for ex in (
        "solicitor_counsel_cpa_trust_company_wholly_incidental",
        "public_media_or_broadcast",
        "intra_group_wholly_owned_company",
    ):
        ok_adv = execute_tool(
            TOOL,
            {
                "evaluation_date": "2026-06-01",
                "applicant_role": "unregistered_person",
                "activity_conduct": "regulated_advice_only",
                "statutory_exemption": ex,
            },
        )
        assert ok_adv["s34l_breach"] is False
        bad_ind = execute_tool(
            TOOL,
            {
                "evaluation_date": "2026-06-01",
                "applicant_role": "unregistered_person",
                "activity_conduct": "regulated_activity_inducement",
                "statutory_exemption": ex,
            },
        )
        assert bad_ind["s34l_breach"] is True


def test_s34zz_conviction_due_process_and_ro_authority_vs_s34m() -> None:
    # 1. s. 34ZW(2) conviction order: FR s. 34ZU investigation is NOT required, but s. 34ZZ notice IS required.
    conv_ok = execute_tool(
        TOOL,
        {
            "evaluation_date": "2026-06-15",
            "applicant_role": "principal_intermediary",
            "type_a_hkma": True,
            "approved_ro_count": 1,
            "disciplinary_basis": "criminal_conviction_under_cap485",
            "proposed_pecuniary_penalty_cents": 0,
            "frontline_regulator_investigated_s34zu": False,
            "s34zz_notice_and_representation_given": True,
        },
    )
    assert conv_ok["is_individual"] is False
    assert conv_ok["s34zw_procedural_prerequisites_met"] is True
    assert conv_ok["overall_compliant"] is True

    conv_no_notice = execute_tool(
        TOOL,
        {
            "evaluation_date": "2026-06-15",
            "applicant_role": "principal_intermediary",
            "type_a_hkma": True,
            "approved_ro_count": 1,
            "disciplinary_basis": "criminal_conviction_under_cap485",
            "proposed_pecuniary_penalty_cents": 0,
            "s34zz_notice_and_representation_given": False,
        },
    )
    assert conv_no_notice["s34zw_procedural_prerequisites_met"] is False
    assert conv_no_notice["overall_compliant"] is False
    assert "s34zz_missing_notice_and_representations" in conv_no_notice["non_compliance_reasons"]

    # 2. Active attached SI failing RO-only management authority stays exempt from s. 34L(1)-(3) under s. 34M(1)(b)/(2)(b).
    for conduct, expected_ex in (
        ("regulated_activity_inducement", "s34m_1_active_registered_intermediary"),
        ("restricted_title_only", "s34m_2_registered_intermediary_title"),
    ):
        ro_res = execute_tool(
            TOOL,
            {
                "evaluation_date": "2026-06-15",
                "applicant_role": "responsible_officer",
                "is_individual": True,
                "type_b_sfc": True,
                "attached_to_active_pi": True,
                "pi_frontline_regulator": "sfc",
                "ro_has_sufficient_authority_and_resources": False,
                "activity_conduct": conduct,
            },
        )
        assert ro_res["registration_eligible"] is False
        assert ro_res["s34l_breach"] is False
        assert ro_res["s34m_exemption_applied"] == expected_ex
        assert ro_res["s34n_offence_provision"] == "none"


def test_http_422_bad_inputs_and_200_smoke() -> None:
    bad_bodies: list[dict[str, Any]] = [
        # Missing required fields
        {},
        {"evaluation_date": "2026-06-01"},
        {"applicant_role": "principal_intermediary"},
        # Explicit null rejection across required & optional keys
        {"evaluation_date": None, "applicant_role": "principal_intermediary"},
        {"evaluation_date": "2026-06-01", "applicant_role": None},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "approved_ro_count": None},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "type_a_hkma": None},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "is_individual": None},
        {"evaluation_date": "2026-06-01", "applicant_role": "subsidiary_intermediary", "cpd_core_hours_tenths": None},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "majority_business_regulator": None},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "decision_notice_date": None},
        # Unknown extra key
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "unexpected_key": 1},
        # Non-canonical / whitespace / out-of-range ISO dates
        {"evaluation_date": " 2026-06-01", "applicant_role": "principal_intermediary"},
        {"evaluation_date": "2026-06-01 ", "applicant_role": "principal_intermediary"},
        {"evaluation_date": "2026-6-1", "applicant_role": "principal_intermediary"},
        {"evaluation_date": "2026-02-29", "applicant_role": "principal_intermediary"},
        {"evaluation_date": "1899-12-31", "applicant_role": "principal_intermediary"},
        {"evaluation_date": "2101-01-01", "applicant_role": "principal_intermediary"},
        # Whitespace, pre-Part IVA, or future decision_notice_date
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "decision_notice_date": " 2026-05-01"},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "decision_notice_date": "2012-10-31"},
        {"evaluation_date": "2026-06-15", "applicant_role": "principal_intermediary", "decision_notice_date": "2026-12-31"},
        # Natural person cannot be a principal_intermediary or hold Type A regulatee status (Cap. 485 s. 34E)
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "is_individual": True},
        {"evaluation_date": "2026-06-01", "applicant_role": "subsidiary_intermediary", "is_individual": True, "type_a_hkma": True},
        {"evaluation_date": "2026-06-01", "applicant_role": "unregistered_person", "is_individual": True, "type_a_sfc": True},
        # Invalid enums / whitespace enums
        {"evaluation_date": "2026-06-01", "applicant_role": " principal_intermediary"},
        {"evaluation_date": "2026-06-01", "applicant_role": "invalid_role"},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "activity_conduct": "unknown"},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "cpd_registration_quarter": "q5"},
        # Booleans disguised as ints or floats / negatives / overflow
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "approved_ro_count": True},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "approved_ro_count": -1},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "approved_ro_count": 501},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "profit_gained_or_loss_avoided_cents": -1},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "profit_gained_or_loss_avoided_cents": 10**14 + 1},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "continuing_offence_days": 3651},
        {"evaluation_date": "2026-06-01", "applicant_role": "subsidiary_intermediary", "cpd_core_hours_tenths": 10001},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "type_a_hkma": "true"},
        # Cross-field domain violations
        {
            "evaluation_date": "2026-06-01",
            "applicant_role": "principal_intermediary",
            "type_a_hkma": True,
            "majority_business_regulator": "sfc",
        },
        {
            "evaluation_date": "2026-06-01",
            "applicant_role": "subsidiary_intermediary",
            "is_individual": False,
            "type_a_hkma": True,
            "majority_business_regulator": "hkma",
        },
        {
            "evaluation_date": "2026-06-01",
            "applicant_role": "principal_intermediary",
            "pi_frontline_regulator": "hkma",
        },
        {
            "evaluation_date": "2026-06-01",
            "applicant_role": "subsidiary_intermediary",
            "prior_si_revoked_within_3y": False,
            "prior_revocation_under_s34zp_cpd": True,
        },
        {
            "evaluation_date": "2026-06-01",
            "applicant_role": "subsidiary_intermediary",
            "cpd_core_hours_tenths": 20,
            "cpd_prior_year_remedial_core_tenths": 25,
        },
        {
            "evaluation_date": "2026-06-01",
            "applicant_role": "subsidiary_intermediary",
            "cpd_non_core_hours_tenths": 30,
            "cpd_prior_year_remedial_non_core_tenths": 31,
        },
    ]

    try:
        RATE_LIMITER.configure(limit_rpm=500)
        with TestClient(app) as client:
            for body in bad_bodies:
                resp = client.post(f"/v1/eval/{TOOL}", json=body)
                assert resp.status_code == 422, f"Expected 422 for {body}, got {resp.status_code}: {resp.text}"
            ok_resp = client.post(
                f"/v1/eval/{TOOL}",
                json={
                    "evaluation_date": "2026-06-01",
                    "applicant_role": "principal_intermediary",
                    "is_individual": False,
                    "type_a_hkma": True,
                    "approved_ro_count": 1,
                },
            )
            assert ok_resp.status_code == 200
            data = ok_resp.json()
            assert data["assigned_frontline_regulator"] == "hkma"
            assert data["overall_compliant"] is True
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
