"""Unit, boundary-sweep, monotonicity, zero-dead-key, vector, and HTTP 422 tests for Cap. 131 Town Planning."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
FACT_FILE = REPO_ROOT / "facts" / "cap131_town_planning_s12a_s16_s17.json"
PIN_FILE = REPO_ROOT / "facts" / "pins" / "cap131_town_planning_s12a_s16_s17.json"
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap131_town_planning_s12a_s16_s17.json"
TOOL_NAME = "hk_cap131_town_planning_eval"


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
        prov = out["fact_provenance"]
        assert isinstance(prov, list) and len(prov) >= 1
        assert prov[0]["file"] == "facts/cap131_town_planning_s12a_s16_s17.json"
        assert prov[0]["sha256"]


def test_pin_integrity_clean_room_and_zero_dead_keys() -> None:
    raw_bytes = FACT_FILE.read_bytes()
    assert b"\r\n" not in raw_bytes
    pin_bytes = PIN_FILE.read_bytes()
    assert b"\r\n" not in pin_bytes
    pin = json.loads(pin_bytes.decode("utf-8"))
    assert pin["file"] == "facts/cap131_town_planning_s12a_s16_s17.json"
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap131"
    assert pin["sha256"] == hashlib.sha256(raw_bytes).hexdigest()
    assert pin["bytes"] == len(raw_bytes)

    facts = json.loads(raw_bytes.decode("utf-8"))
    assert "covered_until" not in facts
    assert "coverage_kind" not in facts

    # Verify every non-metadata parameter section and leaf key is referenced in the rule module.
    mod_src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "cap131_town_planning_s12a_s16_s17.py").read_text(
        encoding="utf-8"
    )
    metadata_keys = {"dataset_id", "module", "ordinance", "source_provider", "upstream_url", "retrieved_date"}
    for top_key, section in facts.items():
        if top_key in metadata_keys:
            continue
        assert f'"{top_key}"' in mod_src, f"Dead top-level fact key: {top_key}"
        assert isinstance(section, dict)
        for leaf_key in section:
            assert f'"{leaf_key}"' in mod_src, f"Dead leaf fact key: {top_key}.{leaf_key}"


def test_ozp_plan_making_boundary_sweeps() -> None:
    # 1. Pre-2005-06-10 cutoff cliff
    pre_2005 = _eval({"mode": "ozp_plan_making", "first_exhibition_date": "2005-06-09"})
    on_2005 = _eval({"mode": "ozp_plan_making", "first_exhibition_date": "2005-06-10"})
    assert pre_2005["in_scope"] is False
    assert pre_2005["verification_tier"] == "tier1_official_vectors"
    assert pre_2005["lean_theorems"] == []
    assert on_2005["in_scope"] is True
    assert on_2005["base_submission_months"] == 9

    # 2. 2023-09-01 reform cutoff cliff (pre-2023 submitted vs transitional s. 29 vs post-2023 reform)
    pre_sub = _eval(
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2023-06-01",
            "submitted_before_2023_reform": True,
            "ce_extension_months": 3,
        }
    )
    trans = _eval(
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2023-08-31",
            "submitted_before_2023_reform": False,
            "sdev_extension_tranches": 1,
        }
    )
    post = _eval(
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2023-09-01",
            "sdev_extension_tranches": 1,
        }
    )
    assert pre_sub["regime_applied"] == "pre_2023_s8_ce_9m_plus_6m"
    assert pre_sub["extension_authority"] == "chief_executive"
    assert pre_sub["total_post_exhibition_months"] == 12
    assert trans["regime_applied"] == "transitional_2023_s29_9m_plus_sdev_2_2_2m"
    assert trans["extension_authority"] == "secretary_for_development"
    assert trans["base_submission_months"] == 9
    assert trans["total_post_exhibition_months"] == 11
    assert post["regime_applied"] == "post_2023_reform_s8_5m_plus_sdev_2_2_2m"
    assert post["base_submission_months"] == 5
    assert post["total_post_exhibition_months"] == 7
    assert post["total_plan_making_months_from_anchor"] == 9

    # 3. Monotonicity across SDEV tranches 0..3 (5m, 7m, 9m, 11m post-exhibition / 7m, 9m, 11m, 13m total)
    totals = []
    for t in range(4):
        r = _eval(
            {
                "mode": "ozp_plan_making",
                "first_exhibition_date": "2026-01-09",
                "sdev_extension_tranches": t,
            }
        )
        assert r["extension_months_applied"] == 2 * t
        assert r["total_post_exhibition_months"] == 5 + 2 * t
        assert r["total_plan_making_months_from_anchor"] == 7 + 2 * t
        totals.append(r["total_post_exhibition_months"])
    assert totals == [5, 7, 9, 11]

    # 4. Submission deadline - 1 / deadline / deadline + 1 cliff (2026-08-09 Sun rolls to 2026-08-10 Mon)
    for sub_date, timely, rem, over in (
        ("2026-08-09", True, 1, 0),
        ("2026-08-10", True, 0, 0),
        ("2026-08-11", False, 0, 1),
    ):
        r = _eval(
            {
                "mode": "ozp_plan_making",
                "first_exhibition_date": "2026-01-09",
                "actual_submission_date": sub_date,
            }
        )
        assert r["submission_timely"] is timely
        assert r["days_remaining_to_submit"] == rem
        assert r["days_overdue_to_submit"] == over

    # 5. DPA s. 20(5) 36m + 0..12m sweep & URA Cap. 563 s. 25(7) partial bar
    dpa_0 = _eval({"mode": "ozp_plan_making", "first_exhibition_date": "2026-02-28", "is_dpa_plan": True})
    dpa_12 = _eval(
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2026-02-28",
            "is_dpa_plan": True,
            "dpa_extension_months": 12,
        }
    )
    assert dpa_0["dpa_base_expiry_date"] == "2029-02-28"
    assert dpa_0["dpa_effective_expiry_date"] == "2029-02-28"
    assert dpa_12["dpa_effective_expiry_date"] == "2030-02-28"

    ura_whole = _eval(
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2026-02-06",
            "submission_scope": "whole_plan",
            "is_ura_cap563_s25_7_plan": True,
        }
    )
    assert ura_whole["partial_submission_permitted"] is False
    assert ura_whole["partial_submission_valid"] is True


def test_application_review_appeal_boundary_sweeps() -> None:
    # 1. s. 12A 2023-08-31 vs 2023-09-01 cliff + all 6 applicant categories + s. 12A(2) overlap bar
    pre_12a = _eval(
        {
            "mode": "application_review_appeal",
            "procedure": "s12a_plan_amendment",
            "anchor_date": "2023-08-31",
            "applicant_category": "other_non_owner_without_consent",
        }
    )
    post_12a_inelig = _eval(
        {
            "mode": "application_review_appeal",
            "procedure": "s12a_plan_amendment",
            "anchor_date": "2023-09-01",
            "applicant_category": "other_non_owner_without_consent",
        }
    )
    assert pre_12a["statutory_period_value"] == 3
    assert pre_12a["public_comment_days"] == 21
    assert pre_12a["applicant_eligible"] is True
    assert post_12a_inelig["statutory_period_value"] == 2
    assert post_12a_inelig["public_comment_days"] == 0
    assert post_12a_inelig["applicant_eligible"] is False
    assert post_12a_inelig["bar_reason"] == "ineligible_applicant_s12a_1_25"

    for cat in (
        "registered_non_gov_land_owner",
        "written_consent_from_non_gov_owner",
        "written_consent_from_director_of_lands",
        "public_officer",
        "public_body_cap201",
    ):
        r = _eval(
            {
                "mode": "application_review_appeal",
                "procedure": "s12a_plan_amendment",
                "anchor_date": "2026-03-02",
                "applicant_category": cat,
            }
        )
        assert r["applicant_eligible"] is True
        assert r["application_admissible"] is True

    overlap = _eval(
        {
            "mode": "application_review_appeal",
            "procedure": "s12a_plan_amendment",
            "anchor_date": "2026-03-02",
            "applicant_category": "public_officer",
            "overlaps_relevant_draft_plan_amendment": True,
        }
    )
    assert overlap["applicant_eligible"] is True
    assert overlap["application_admissible"] is False
    assert overlap["bar_reason"] == "overlaps_relevant_draft_plan_s12a_2"

    # 2. Further info exempted vs rejected outside specified period (s. 16(2JA)/(2L))
    fi_exempt = _eval(
        {
            "mode": "application_review_appeal",
            "procedure": "s16_planning_permission",
            "anchor_date": "2026-01-15",
            "further_info_received_date": "2026-02-03",
            "further_info_exempted": True,
            "further_info_within_specified_period": True,
        }
    )
    fi_rejected = _eval(
        {
            "mode": "application_review_appeal",
            "procedure": "s16_planning_permission",
            "anchor_date": "2026-01-15",
            "further_info_received_date": "2026-02-03",
            "further_info_within_specified_period": False,
        }
    )
    assert fi_exempt["further_info_accepted"] is True
    assert fi_exempt["further_info_clock_reset_applied"] is False
    assert fi_exempt["effective_clock_anchor_date"] == "2026-01-15"
    assert fi_rejected["further_info_accepted"] is False
    assert fi_rejected["further_info_clock_reset_applied"] is False
    assert fi_rejected["effective_clock_anchor_date"] == "2026-01-15"

    # 3. s. 16A Class B amendment (2m, 0 comment days)
    s16a = _eval(
        {
            "mode": "application_review_appeal",
            "procedure": "s16a_class_b_amendment",
            "anchor_date": "2026-05-04",
        }
    )
    assert s16a["statutory_period_value"] == 2
    assert s16a["public_comment_days"] == 0
    assert s16a["raw_deadline_date"] == "2026-07-04"
    assert s16a["effective_deadline_date"] == "2026-07-04"  # Non-holiday Saturday does not roll

    # 4. s. 17(1) 21-day cliff (20, 21, 22 days) & s. 17(2) 14-day hearing notice cliff (13, 14, 15 days)
    for act, timely, rem, over in (
        ("2026-05-21", True, 1, 0),
        ("2026-05-22", True, 0, 0),
        ("2026-05-23", False, 0, 1),
    ):
        r = _eval(
            {
                "mode": "application_review_appeal",
                "procedure": "s17_review_apply",
                "anchor_date": "2026-05-01",
                "action_date": act,
            }
        )
        assert r["action_timely"] is timely
        assert r["days_remaining"] == rem
        assert r["days_overdue"] == over

    for ng, ok_14 in (("2026-06-17", False), ("2026-06-16", True), ("2026-06-15", True)):
        r = _eval(
            {
                "mode": "application_review_appeal",
                "procedure": "s17_review_hearing",
                "anchor_date": "2026-03-31",
                "action_date": "2026-06-30",
                "hearing_notice_given_date": ng,
            }
        )
        assert r["public_comment_days"] == 21
        assert r["hearing_notice_14d_compliant"] is ok_14

    # 5. s. 17B(1) 60-day cliff (59, 60, 61 days) & missing grounds bar & holiday coverage step-down (2028)
    for act, timely in (("2026-08-13", True), ("2026-08-14", True), ("2026-08-15", False)):
        r = _eval(
            {
                "mode": "application_review_appeal",
                "procedure": "s17b_appeal",
                "anchor_date": "2026-06-15",
                "action_date": act,
            }
        )
        assert r["action_timely"] is timely

    no_grounds = _eval(
        {
            "mode": "application_review_appeal",
            "procedure": "s17b_appeal",
            "anchor_date": "2026-06-15",
            "grounds_set_out": False,
        }
    )
    assert no_grounds["application_admissible"] is False
    assert no_grounds["bar_reason"] == "missing_appeal_grounds_s17b_1"

    out_of_cov = _eval(
        {
            "mode": "application_review_appeal",
            "procedure": "s17b_appeal",
            "anchor_date": "2028-06-15",
        }
    )
    assert out_of_cov["holiday_coverage_complete"] is False
    assert out_of_cov["verification_tier"] == "tier1_official_vectors"
    assert out_of_cov["lean_theorems"] == []
    assert "stale_weight_warning" in out_of_cov


def test_enforcement_fines_boundary_sweeps_and_monotonicity() -> None:
    # 1. s. 23(6) continuing-day monotonicity and exact 2x ratio between subsequent & first conviction
    prev_first = -1
    prev_sub = -1
    for days in (0, 1, 2, 7, 30, 100, 365):
        r1 = _eval(
            {
                "mode": "enforcement_fines",
                "offence_date": "2026-06-01",
                "offence_kind": "s23_enforcement_notice",
                "conviction_tier": "first",
                "continuing_non_compliance_days": days,
            }
        )
        r2 = _eval(
            {
                "mode": "enforcement_fines",
                "offence_date": "2026-06-01",
                "offence_kind": "s23_enforcement_notice",
                "conviction_tier": "subsequent",
                "continuing_non_compliance_days": days,
            }
        )
        assert r1["max_total_fine_cents"] == 50_000_000 + 5_000_000 * days
        assert r2["max_total_fine_cents"] == 2 * r1["max_total_fine_cents"]
        assert r1["max_total_fine_cents"] > prev_first
        assert r2["max_total_fine_cents"] > prev_sub
        prev_first = r1["max_total_fine_cents"]
        prev_sub = r2["max_total_fine_cents"]
        assert len(r1["fact_provenance"]) == 1  # No holiday pin when no notice_served_date

    # 2. Compliance date cliff: D_due - 1, D_due (compliant -> $0), D_due + 1 (1 continuing day)
    for ccd, breached, days, fine in (
        ("2026-05-19", False, 0, 0),
        ("2026-05-20", False, 0, 0),
        ("2026-05-21", True, 1, 55_000_000),
    ):
        r = _eval(
            {
                "mode": "enforcement_fines",
                "offence_date": "2026-06-01",
                "offence_kind": "s23_enforcement_notice",
                "conviction_tier": "first",
                "notice_compliance_date": "2026-05-20",
                "compliance_or_charge_date": ccd,
            }
        )
        assert r["notice_breached"] is breached
        assert r["continuing_non_compliance_days"] == days
        assert r["max_total_fine_cents"] == fine

    # 3. Reinstatement notice s. 23(3) 29d vs 30d vs 31d cliff & s. 24(4) suspension
    for comp_date, valid, fine in (
        ("2026-04-30", False, 0),
        ("2026-05-01", True, 55_000_000),
        ("2026-05-02", True, 50_000_000 + 0),
    ):
        r = _eval(
            {
                "mode": "enforcement_fines",
                "offence_date": "2026-05-15",
                "offence_kind": "s23_reinstatement_notice",
                "conviction_tier": "first",
                "notice_served_date": "2026-04-01",
                "notice_compliance_date": comp_date,
                "compliance_or_charge_date": "2026-05-02",
            }
        )
        assert r["reinstatement_notice_period_valid"] is valid
        if comp_date == "2026-05-02":
            assert r["notice_breached"] is False
            assert r["max_total_fine_cents"] == 0
        else:
            assert r["max_total_fine_cents"] == fine

    suspended = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-05-15",
            "offence_kind": "s23_reinstatement_notice",
            "conviction_tier": "first",
            "notice_served_date": "2026-04-01",
            "notice_compliance_date": "2026-05-01",
            "compliance_or_charge_date": "2026-05-10",
            "s24_review_applied": True,
        }
    )
    assert suspended["notice_suspended_under_s24_4"] is True
    assert suspended["enforcement_applicable"] is False
    assert suspended["max_total_fine_cents"] == 0

    # 4. Regulated Area 2023-08-31 vs 2023-09-01 cliff, material_date 2022-12-08 vs 2022-12-09 cliff, urban exclusion
    reg_pre = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2023-08-31",
            "offence_kind": "s21f_2_regulated_area_ud",
            "conviction_tier": "first",
        }
    )
    reg_on = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2023-09-01",
            "offence_kind": "s21f_2_regulated_area_ud",
            "conviction_tier": "first",
        }
    )
    assert reg_pre["regulated_area_regime_in_force"] is False
    assert reg_pre["enforcement_applicable"] is False
    assert reg_pre["max_total_fine_cents"] == 0
    assert reg_on["regulated_area_regime_in_force"] is True
    assert reg_on["enforcement_applicable"] is True
    assert reg_on["max_total_fine_cents"] == 50_000_000

    urban = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s23_enforcement_notice",
            "area_kind": "urban_hk_kln_new_kln",
            "conviction_tier": "first",
            "continuing_non_compliance_days": 5,
        }
    )
    assert urban["enforcement_applicable"] is False
    assert urban["inapplicability_reason"] == "urban_hk_kln_new_kln_excluded_s21a_2_a"
    assert urban["max_total_fine_cents"] == 0

    # 5. Direct UD ss. 20(8)/21(2) & ancillary s. 17C Level 5
    s20 = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s20_8_former_dpa_ozp_ud",
            "conviction_tier": "first",
        }
    )
    s21 = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s21_2_dpa_ud",
            "conviction_tier": "subsequent",
        }
    )
    s17c = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s17c_appeal_board_contempt",
        }
    )
    assert s20["max_total_fine_cents"] == 50_000_000
    assert s20["daily_fine_applicable"] is False
    assert s21["max_total_fine_cents"] == 100_000_000
    assert s17c["max_total_fine_cents"] == 5_000_000

    # 6. Earliest-date gating: pre-2023-09-01 regulated-area notice served & pre-2005-06-10 notice/compliance dates
    reg_early_notice = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2023-10-01",
            "offence_kind": "s23_reinstatement_notice",
            "area_kind": "regulated_area_nt",
            "conviction_tier": "first",
            "notice_served_date": "2023-04-01",
            "notice_compliance_date": "2023-05-05",
            "compliance_or_charge_date": "2023-06-05",
        }
    )
    assert reg_early_notice["regulated_area_regime_in_force"] is False
    assert reg_early_notice["enforcement_applicable"] is False
    assert reg_early_notice["inapplicability_reason"] == "regulated_area_not_in_force_pre_2023_09_01"
    assert reg_early_notice["max_total_fine_cents"] == 0

    reg_early_comp = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2023-10-01",
            "offence_kind": "s23_enforcement_notice",
            "area_kind": "regulated_area_nt",
            "conviction_tier": "subsequent",
            "notice_compliance_date": "2023-08-31",
            "compliance_or_charge_date": "2023-09-10",
        }
    )
    assert reg_early_comp["regulated_area_regime_in_force"] is False
    assert reg_early_comp["enforcement_applicable"] is False
    assert reg_early_comp["max_total_fine_cents"] == 0

    pre2005_notice = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2005-07-01",
            "offence_kind": "s23_reinstatement_notice",
            "conviction_tier": "first",
            "notice_served_date": "2004-12-01",
            "notice_compliance_date": "2005-01-15",
            "compliance_or_charge_date": "2005-06-20",
        }
    )
    assert pre2005_notice["in_scope"] is False
    assert pre2005_notice["regime_applied"] == "pre_2005_ord25_2004_out_of_scope"
    assert pre2005_notice["verification_tier"] == "tier1_official_vectors"
    assert pre2005_notice["lean_theorems"] == []
    assert pre2005_notice["max_total_fine_cents"] is None

    pre2005_comp = _eval(
        {
            "mode": "enforcement_fines",
            "offence_date": "2005-07-01",
            "offence_kind": "s23_enforcement_notice",
            "conviction_tier": "first",
            "notice_compliance_date": "2005-06-09",
            "compliance_or_charge_date": "2005-06-15",
        }
    )
    assert pre2005_comp["in_scope"] is False
    assert pre2005_comp["verification_tier"] == "tier1_official_vectors"
    assert pre2005_comp["max_total_fine_cents"] is None


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"mode": "bogus"},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-01-09", "unknown_field": 1},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-01-09", "actual_submission_date": None},
        {"mode": "ozp_plan_making", "first_exhibition_date": " 2026-01-09"},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-01-09 "},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-1-9"},
        {"mode": "ozp_plan_making", "first_exhibition_date": "\u0662\u0660\u0662\u0666-01-09"},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-02-30"},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-01-09", "offence_kind": "s21_2_dpa_ud"},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-01-09", "submitted_before_2023_reform": True},
        # Pre-2023 actual_submission_date requires submitted_before_2023_reform=True (s. 29(6))
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2022-06-01",
            "submission_scope": "partial_plan",
            "actual_submission_date": "2023-05-01",
        },
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2022-06-01",
            "submitted_before_2023_reform": False,
            "actual_submission_date": "2023-08-31",
        },
        # submitted_before_2023_reform=True incompatible with post-reform s. 7 amendment or s. 6C inspection
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2023-06-01",
            "last_s7_amendment_exhibition_date": "2023-09-01",
            "submitted_before_2023_reform": True,
        },
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2023-06-01",
            "s6c_proposed_amendment_inspection_start_date": "2023-09-01",
            "submitted_before_2023_reform": True,
        },
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-01-09", "ce_extension_months": 1},
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2022-06-01",
            "submitted_before_2023_reform": True,
            "sdev_extension_tranches": 1,
        },
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-01-09", "sdev_extension_tranches": 4},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-01-09", "sdev_extension_tranches": True},
        {"mode": "ozp_plan_making", "first_exhibition_date": "2026-01-09", "dpa_extension_months": 6},
        {
            "mode": "ozp_plan_making",
            "first_exhibition_date": "2026-01-09",
            "severe_weather_dates": ["2026-08-10"] * 65,
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s12a_plan_amendment",
            "anchor_date": "2026-03-02",
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s16_planning_permission",
            "anchor_date": "2026-03-02",
            "applicant_category": "public_officer",
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s16_planning_permission",
            "anchor_date": "2026-03-02",
            "further_info_exempted": True,
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s17_review_hearing",
            "anchor_date": "2026-03-02",
            "hearing_notice_given_date": "2026-05-01",
        },
        # Post-decision further information (further_info_received_date > action_date) rejected
        {
            "mode": "application_review_appeal",
            "procedure": "s16_planning_permission",
            "anchor_date": "2026-01-15",
            "action_date": "2026-04-01",
            "further_info_received_date": "2026-04-02",
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s12a_plan_amendment",
            "anchor_date": "2026-01-15",
            "applicant_category": "public_officer",
            "action_date": "2026-03-10",
            "further_info_received_date": "2026-03-11",
        },
        {
            "mode": "application_review_appeal",
            "procedure": "s17_review_hearing",
            "anchor_date": "2026-01-15",
            "action_date": "2026-04-10",
            "further_info_received_date": "2026-04-11",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s22_8_info_notice_offence",
            "conviction_tier": "first",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s21_2_dpa_ud",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s23_enforcement_notice",
            "conviction_tier": "first",
            "continuing_non_compliance_days": 3,
            "notice_compliance_date": "2026-05-20",
            "compliance_or_charge_date": "2026-05-25",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s23_enforcement_notice",
            "conviction_tier": "first",
            "notice_compliance_date": "2026-05-20",
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s23_enforcement_notice",
            "conviction_tier": "first",
            "continuing_non_compliance_days": -1,
        },
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s23_enforcement_notice",
            "conviction_tier": "first",
            "severe_weather_dates": ["2026-05-01"],
        },
        # compliance_or_charge_date < notice_served_date rejected
        {
            "mode": "enforcement_fines",
            "offence_date": "2026-06-01",
            "offence_kind": "s23_reinstatement_notice",
            "conviction_tier": "first",
            "notice_served_date": "2026-04-01",
            "notice_compliance_date": "2026-05-01",
            "compliance_or_charge_date": "2026-03-31",
        },
    ],
)
def test_http_422_strict_validation(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL_NAME}", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
