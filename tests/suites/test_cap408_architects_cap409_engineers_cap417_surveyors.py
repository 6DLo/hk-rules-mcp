"""Unit, boundary-sweep, monotonicity, vector, zero-dead-key, and HTTP 422 tests for Cap. 408/409/417."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap408_architects_cap409_engineers_cap417_surveyors.json"
FACT_FILE = REPO_ROOT / "facts" / "cap408_architects_cap409_engineers_cap417_surveyors.json"
TOOL_NAME = "hk_cap408_built_env_professions_eval"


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
        assert isinstance(out["fact_provenance"], list) and len(out["fact_provenance"]) >= 1
        assert out["fact_provenance"][0]["file"] == "facts/cap408_architects_cap409_engineers_cap417_surveyors.json"
        assert out["fact_provenance"][0]["sha256"]


def test_cap408_plus_one_section_shift_and_commencement_boundaries() -> None:
    # Verify Cap. 408 +1 section shift across all modes vs Cap. 409 and Cap. 417
    for ord_slug, comm_prev, comm_on, shift, reg_s, ren_s, disc_s, app_s, off_s in (
        ("cap408_arb", "1990-05-03", "1990-05-04", 1, "Cap. 408 s. 13", "Cap. 408 s. 16", "Cap. 408 s. 24", "Cap. 408 s. 29", "Cap. 408 s. 31"),
        ("cap409_erb", "1990-05-03", "1990-05-04", 0, "Cap. 409 s. 12", "Cap. 409 s. 15", "Cap. 409 s. 23", "Cap. 409 s. 28", "Cap. 409 s. 30"),
        ("cap417_srb", "1991-07-18", "1991-07-19", 0, "Cap. 417 s. 12", "Cap. 417 s. 15", "Cap. 417 s. 23", "Cap. 417 s. 28", "Cap. 417 s. 30"),
    ):
        r_pre = _eval(
            {
                "mode": "registration_eligibility",
                "ordinance": ord_slug,
                "application_date": comm_prev,
                "qualification_pathway": "hk_institute_member",
                "hk_relevant_experience_months": 12,
                "ordinarily_resident_hk": True,
                "written_competence_declaration_signed": True,
                "fit_and_proper": True,
            }
        )
        assert r_pre["ordinance_in_force"] is False
        assert r_pre["eligible_for_registration"] is False
        assert r_pre["section_shift_over_cap409_cap417"] == shift
        assert r_pre["registration_section"] == reg_s

        r_on = _eval(
            {
                "mode": "registration_eligibility",
                "ordinance": ord_slug,
                "application_date": comm_on,
                "qualification_pathway": "hk_institute_member",
                "hk_relevant_experience_months": 12,
                "ordinarily_resident_hk": True,
                "written_competence_declaration_signed": True,
                "fit_and_proper": True,
            }
        )
        assert r_on["ordinance_in_force"] is True
        assert r_on["eligible_for_registration"] is True

        r_ren = _eval(
            {
                "mode": "renewal_lapse_and_removal",
                "ordinance": ord_slug,
                "registration_start_date": "2025-06-01",
                "evaluation_date": "2026-03-01",
            }
        )
        assert r_ren["expiry_renewal_section"] == ren_s

        r_disc = _eval(
            {
                "mode": "disciplinary_inquiry_and_appeal",
                "ordinance": ord_slug,
                "action_kind": "disciplinary_order",
                "order_type": "written_reprimand",
                "notice_or_service_date": "2026-01-10",
            }
        )
        assert r_disc["disciplinary_order_section"] == disc_s
        assert r_disc["appeal_section"] == app_s

        r_off_pre = _eval(
            {
                "mode": "title_and_criminal_offence",
                "ordinance": ord_slug,
                "conduct_date": comm_prev,
                "offence_conduct": "use_registered_title_or_initials",
                "currently_on_register": False,
            }
        )
        assert r_off_pre["ordinance_in_force"] is False
        assert r_off_pre["criminal_offence_committed"] is False
        assert r_off_pre["max_fine_cents"] == 0
        assert r_off_pre["offence_section"] == off_s

        r_off_on = _eval(
            {
                "mode": "title_and_criminal_offence",
                "ordinance": ord_slug,
                "conduct_date": comm_on,
                "offence_conduct": "use_registered_title_or_initials",
                "currently_on_register": False,
            }
        )
        assert r_off_on["ordinance_in_force"] is True
        assert r_off_on["criminal_offence_committed"] is True
        assert r_off_on["max_fine_cents"] == 5_000_000
        assert r_off_on["max_imprisonment_months"] == 12


def test_registration_experience_12m_and_absence_24m_boundary_sweeps() -> None:
    # Experience threshold -1 / 0 / +1 around 12 months
    for exp_m, expected_met, expected_short in ((11, False, 1), (12, True, 0), (13, True, 0)):
        res = _eval(
            {
                "mode": "registration_eligibility",
                "ordinance": "cap408_arb",
                "application_date": "2026-06-01",
                "qualification_pathway": "hk_institute_member",
                "hk_relevant_experience_months": exp_m,
                "ordinarily_resident_hk": True,
                "written_competence_declaration_signed": True,
                "fit_and_proper": True,
            }
        )
        assert res["hk_experience_met"] is expected_met
        assert res["hk_experience_months_short"] == expected_short
        assert res["eligible_for_registration"] is expected_met

    # Continuous absence threshold -1 / 0 / +1 around 24 months
    for abs_m, expected_bar in ((23, False), (24, True), (25, True)):
        res = _eval(
            {
                "mode": "registration_eligibility",
                "ordinance": "cap409_erb",
                "application_date": "2026-06-01",
                "qualification_pathway": "hk_institute_member",
                "hk_relevant_experience_months": 24,
                "ordinarily_resident_hk": True,
                "continuous_absence_from_hk_months": abs_m,
                "written_competence_declaration_signed": True,
                "fit_and_proper": True,
                "discipline_or_division_specified": True,
            }
        )
        assert res["two_year_absence_bar_triggered"] is expected_bar
        assert res["ordinary_residence_effective"] is (not expected_bar)
        assert res["eligible_for_registration"] is (not expected_bar)


def test_renewal_window_leaving_hk_6m_and_removal_notice_28d_sweeps() -> None:
    # Renewal window [2026-03-15, 2026-05-18] for start 2025-06-15 -> expiry 2026-06-15
    for app_d, exp_status, exp_timely in (
        ("2026-03-14", "too_early", False),
        ("2026-03-15", "timely_in_window", True),
        ("2026-05-18", "timely_in_window", True),
        ("2026-05-19", "late_before_expiry_needs_extension", False),
        ("2026-06-14", "late_before_expiry_needs_extension", False),
        ("2026-06-15", "post_expiry_lapsed", False),
    ):
        res = _eval(
            {
                "mode": "renewal_lapse_and_removal",
                "ordinance": "cap408_arb",
                "registration_start_date": "2025-06-15",
                "evaluation_date": "2026-06-15" if app_d == "2026-06-15" else app_d,
                "renewal_application_date": app_d,
                "renewal_fee_paid": True,
            }
        )
        assert res["renewal_status"] == exp_status
        assert res["renewal_timely"] is exp_timely
        assert res["other_ordinance_offence_cured_by_extension"] is False

    # Late pre-expiry renewal monotonicity: unextended or unpaid lapses once eval_date >= expiry_date;
    # Board extension + paid fee prevents lapse while never curing offences under other Ordinances.
    for ext, fee, exp_status, exp_deemed in (
        (False, True, "late_before_expiry_needs_extension", True),
        (True, False, "late_before_expiry_needs_extension", True),
        (False, False, "late_before_expiry_needs_extension", True),
        (True, True, "late_before_expiry_extended_by_board", False),
    ):
        res = _eval(
            {
                "mode": "renewal_lapse_and_removal",
                "ordinance": "cap408_arb",
                "registration_start_date": "2025-06-15",
                "evaluation_date": "2026-06-20",
                "renewal_application_date": "2026-06-01",
                "renewal_fee_paid": fee,
                "extension_granted_by_board": ext,
            }
        )
        assert res["renewal_status"] == exp_status
        assert res["deemed_not_on_register_from_expiry"] is exp_deemed
        assert res["board_may_require_reapplication"] is exp_deemed
        assert res["other_ordinance_offence_cured_by_extension"] is False

    # Leaving HK notice strict > 6 months (5/6/7) and removal bar >= 24 months (23/24/25)
    for abs_m, exp_leave, exp_bar in ((5, False, False), (6, False, False), (7, True, False), (23, True, False), (24, True, True), (25, True, True)):
        res = _eval(
            {
                "mode": "renewal_lapse_and_removal",
                "ordinance": "cap417_srb",
                "registration_start_date": "2025-06-15",
                "evaluation_date": "2026-01-15",
                "continuous_absence_from_hk_months": abs_m,
            }
        )
        assert res["leaving_hk_notice_required"] is exp_leave
        assert res["two_year_absence_removal_ground"] is exp_bar

    # Pre-removal notice 28d wait boundary: posted 2026-05-01 -> raw expiry 2026-05-29 -> earliest lawful removal 2026-05-30
    for eval_d, exp_permitted in (("2026-05-28", False), ("2026-05-29", False), ("2026-05-30", True)):
        res = _eval(
            {
                "mode": "renewal_lapse_and_removal",
                "ordinance": "cap409_erb",
                "registration_start_date": "2025-07-01",
                "evaluation_date": eval_d,
                "removal_notice_posted_date": "2026-05-01",
                "defect_remedied_before_removal": False,
            }
        )
        assert res["earliest_lawful_removal_date"] == "2026-05-30"
        assert res["removal_permitted_on_evaluation_date"] is exp_permitted


def test_disciplinary_hearing_28d_suspension_24m_costs_cutoffs_and_3m_appeal_sweeps() -> None:
    # Inquiry committee size 2 / 3 / 4 & hearing notice 27 / 28 / 29 days
    for sz, ok_sz in ((2, False), (3, True), (4, True)):
        for h_date, ok_h, days_g in (("2026-01-28", False, 27), ("2026-01-29", True, 28), ("2026-01-30", True, 29)):
            res = _eval(
                {
                    "mode": "disciplinary_inquiry_and_appeal",
                    "ordinance": "cap408_arb",
                    "action_kind": "disciplinary_order",
                    "order_type": "written_reprimand",
                    "notice_or_service_date": "2026-02-01",
                    "hearing_notice_date": "2026-01-01",
                    "hearing_date": h_date,
                    "inquiry_committee_size": sz,
                }
            )
            assert res["inquiry_committee_size_valid"] is ok_sz
            assert res["hearing_notice_valid"] is ok_h
            assert res["hearing_notice_days_given"] == days_g
            assert res["disciplinary_max_fine_cents"] == 0

    # Suspension period boundary: 0 / 1 / 24 / 25 months
    for susp_m, exp_ok in ((0, False), (1, True), (24, True), (25, False)):
        res = _eval(
            {
                "mode": "disciplinary_inquiry_and_appeal",
                "ordinance": "cap409_erb",
                "action_kind": "disciplinary_order",
                "order_type": "suspended_order",
                "notice_or_service_date": "2026-02-01",
                "suspension_period_months": susp_m,
            }
        )
        assert res["order_statutorily_authorized"] is exp_ok
        assert res["mandatory_newspaper_publication"] is exp_ok

    # Ord. No. 33 of 1997 (1997-05-02), Ord. No. 10 of 2005 (2005-07-08), Ord. No. 25 of 2008 (2008-07-11) cutoffs
    for srv_d, exp_auth, exp_scale, exp_cfa in (
        ("1997-05-01", False, None, False),
        ("1997-05-02", True, "cap336b_legacy_costs_rules", False),
        ("2005-07-07", True, "cap336b_legacy_costs_rules", False),
        ("2005-07-08", True, "cap336b_legacy_costs_rules", True),
        ("2008-07-10", True, "cap336b_legacy_costs_rules", True),
        ("2008-07-11", True, "cap336h_o62_sch1_pt1", True),
    ):
        res = _eval(
            {
                "mode": "disciplinary_inquiry_and_appeal",
                "ordinance": "cap408_arb",
                "action_kind": "disciplinary_order",
                "order_type": "costs_order",
                "notice_or_service_date": srv_d,
                "unjust_and_inequitable_finding": True,
            }
        )
        assert res["order_statutorily_authorized"] is exp_auth
        assert res["costs_taxation_scale_regime"] == exp_scale
        assert res["cfa_further_appeal_available"] is exp_cfa
        assert res["mandatory_newspaper_publication"] is False

    # 3-month Court of Appeal boundary under Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1A) (Ord. No. 18 of 2016):
    # service 2026-02-01 -> raw 2026-05-01 (Labour Day Fri) -> Sat 2026-05-02 -> Sun 2026-05-03 -> Mon 2026-05-04
    for app_d, exp_timely, exp_rem, exp_late in (
        ("2026-05-03", True, 1, 0),
        ("2026-05-04", True, 0, 0),
        ("2026-05-05", False, 0, 1),
    ):
        res = _eval(
            {
                "mode": "disciplinary_inquiry_and_appeal",
                "ordinance": "cap417_srb",
                "action_kind": "disciplinary_order",
                "order_type": "oral_admonition",
                "notice_or_service_date": "2026-02-01",
                "appeal_notice_date": app_d,
            }
        )
        assert res["raw_appeal_deadline"] == "2026-05-01"
        assert res["effective_appeal_deadline"] == "2026-05-04"
        assert res["appeal_timely"] is exp_timely
        assert res["court_of_appeal_has_power_to_hear"] is exp_timely
        assert res["appeal_days_remaining"] == exp_rem
        assert res["appeal_days_late"] == exp_late
        assert res["mandatory_newspaper_publication"] is False
        assert "Cap. 4A O. 3 r. 4" in res["section_references"]
        assert "Cap. 1 s. 71(1A) & (2)" in res["section_references"]
        assert "Cap. 1 s. 71(1)(a)-(b)" not in res["section_references"]

    # Pre-2017-01-03 court Saturday non-rollover (2016-12-31 Sat < 2017-01-03 -> stays 2016-12-31)
    # vs post-2017-01-03 court Saturday rollover (2026-06-06 Sat -> 2026-06-08 Mon)
    r_pre2017 = _eval(
        {
            "mode": "disciplinary_inquiry_and_appeal",
            "ordinance": "cap408_arb",
            "action_kind": "refusal_of_registration",
            "notice_or_service_date": "2016-09-30",
        }
    )
    assert r_pre2017["raw_appeal_deadline"] == "2016-12-30"
    r_pre2017_sat = _eval(
        {
            "mode": "disciplinary_inquiry_and_appeal",
            "ordinance": "cap408_arb",
            "action_kind": "refusal_of_registration",
            "notice_or_service_date": "2016-10-01",
            "appeal_notice_date": "2016-12-31",
            "ca_judgment_date": "2016-12-31",
        }
    )
    # Raw appeal deadline is 2017-01-01 (Sun, < 2017-01-03) -> rolls to 2017-01-02 (Mon)
    assert r_pre2017_sat["raw_appeal_deadline"] == "2017-01-01"
    # Pre-2017 Saturday raw deadline: service 2016-09-10 -> raw 2016-12-10 (Sat) -> does NOT roll before 2017-01-03
    r_2016_sat = _eval(
        {
            "mode": "disciplinary_inquiry_and_appeal",
            "ordinance": "cap408_arb",
            "action_kind": "refusal_of_registration",
            "notice_or_service_date": "2016-09-10",
        }
    )
    assert r_2016_sat["raw_appeal_deadline"] == "2016-12-10"
    assert r_2016_sat["effective_appeal_deadline"] == "2016-12-10"
    assert r_2016_sat["appeal_rollover_applied"] is False

    # Ord. No. 10 of 2005 straddle boundary on ca_judgment_date: 2005-07-07 (false) vs 2005-07-08 (true)
    for ca_j, exp_cfa in (("2005-07-07", False), ("2005-07-08", True)):
        r_straddle = _eval(
            {
                "mode": "disciplinary_inquiry_and_appeal",
                "ordinance": "cap409_erb",
                "action_kind": "disciplinary_order",
                "order_type": "written_reprimand",
                "notice_or_service_date": "2005-04-20",
                "appeal_notice_date": "2005-06-01",
                "ca_judgment_date": ca_j,
            }
        )
        assert r_straddle["cfa_further_appeal_available"] is exp_cfa
        assert r_straddle["cfa_leave_specified_period_days"] == (28 if exp_cfa else None)


def test_cap408_carveouts_and_conjunctive_corporate_supervision() -> None:
    # Cap. 408 s. 30(3)(a)-(b) & s. 31(2) NEVER exempt registered titles or advertising as registered
    for cond in (
        "use_registered_title_or_initials",
        "use_registered_title_missing_or_wrong_branch",
        "advertising_as_registered",
    ):
        res = _eval(
            {
                "mode": "title_and_criminal_offence",
                "ordinance": "cap408_arb",
                "conduct_date": "2026-06-01",
                "offence_conduct": cond,
                "currently_on_register": False,
                "related_to_buildings_design_construction_fitting_out": False,
                "overseas_institute_member_non_misleading": True,
            }
        )
        assert res["cap408_non_building_exemption_applied"] is False
        assert res["cap408_overseas_member_exemption_applied"] is False
        assert res["criminal_offence_committed"] is True
        assert res["civil_restraint_order_available"] is True
        assert res["max_fine_cents"] == 5_000_000
        assert res["max_imprisonment_months"] == 12

    # Conjunctive corporate supervision (4)(a) & (4)(b): multidisciplinary requires full_time_control_and_management
    for is_multi, sup_place, full_ctrl, conc, exp_lawful in (
        (False, True, False, False, True),
        (False, False, True, False, False),
        (True, True, False, False, False),
        (True, False, True, False, False),
        (True, True, True, False, True),
        (True, True, True, True, False),
    ):
        res = _eval(
            {
                "mode": "title_and_criminal_offence",
                "ordinance": "cap408_arb",
                "conduct_date": "2026-06-01",
                "offence_conduct": "firm_or_company_title_use",
                "currently_on_register": False,
                "is_multidisciplinary_practice": is_multi,
                "supervised_at_each_place_of_business": sup_place,
                "full_time_control_and_management": full_ctrl,
                "supervisor_acts_concurrently_unrelated_entity": conc,
            }
        )
        assert res["title_use_lawful"] is exp_lawful
        assert res["criminal_offence_committed"] is (not exp_lawful)


def test_http_422_bad_inputs_and_strict_validation() -> None:
    client = TestClient(app)
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        bad_payloads: list[dict[str, Any]] = [
            # Missing mode / ordinance
            {},
            {"mode": "registration_eligibility"},
            # Unknown mode / whitespace enum
            {"mode": "unknown_mode", "ordinance": "cap408_arb"},
            {"mode": "registration_eligibility", "ordinance": " cap408_arb ", "application_date": "2026-06-01", "qualification_pathway": "hk_institute_member", "hk_relevant_experience_months": 12, "ordinarily_resident_hk": True, "written_competence_declaration_signed": True, "fit_and_proper": True},
            # Whitespace-padded ISO date & non-existent calendar date
            {"mode": "registration_eligibility", "ordinance": "cap408_arb", "application_date": " 2026-06-01", "qualification_pathway": "hk_institute_member", "hk_relevant_experience_months": 12, "ordinarily_resident_hk": True, "written_competence_declaration_signed": True, "fit_and_proper": True},
            {"mode": "registration_eligibility", "ordinance": "cap408_arb", "application_date": "2026-02-29", "qualification_pathway": "hk_institute_member", "hk_relevant_experience_months": 12, "ordinarily_resident_hk": True, "written_competence_declaration_signed": True, "fit_and_proper": True},
            # Negative / bool-as-int / explicit null
            {"mode": "registration_eligibility", "ordinance": "cap408_arb", "application_date": "2026-06-01", "qualification_pathway": "hk_institute_member", "hk_relevant_experience_months": -1, "ordinarily_resident_hk": True, "written_competence_declaration_signed": True, "fit_and_proper": True},
            {"mode": "registration_eligibility", "ordinance": "cap408_arb", "application_date": "2026-06-01", "qualification_pathway": "hk_institute_member", "hk_relevant_experience_months": True, "ordinarily_resident_hk": True, "written_competence_declaration_signed": True, "fit_and_proper": True},
            {"mode": "registration_eligibility", "ordinance": "cap408_arb", "application_date": "2026-06-01", "qualification_pathway": "hk_institute_member", "hk_relevant_experience_months": 12, "ordinarily_resident_hk": True, "written_competence_declaration_signed": True, "fit_and_proper": True, "continuous_absence_from_hk_months": None},
            # Cross-mode field rejected
            {"mode": "registration_eligibility", "ordinance": "cap408_arb", "application_date": "2026-06-01", "qualification_pathway": "hk_institute_member", "hk_relevant_experience_months": 12, "ordinarily_resident_hk": True, "written_competence_declaration_signed": True, "fit_and_proper": True, "action_kind": "disciplinary_order"},
            # Mode 2 date ordering violations
            {"mode": "renewal_lapse_and_removal", "ordinance": "cap408_arb", "registration_start_date": "2026-06-01", "evaluation_date": "2026-05-31"},
            {"mode": "renewal_lapse_and_removal", "ordinance": "cap408_arb", "registration_start_date": "2025-06-01", "evaluation_date": "2026-01-01", "particulars_notified_date": "2026-01-02"},
            {"mode": "renewal_lapse_and_removal", "ordinance": "cap408_arb", "registration_start_date": "2025-06-01", "evaluation_date": "2026-01-01", "particulars_change_date": "2025-05-31"},
            {"mode": "renewal_lapse_and_removal", "ordinance": "cap408_arb", "registration_start_date": "2025-06-01", "evaluation_date": "2026-01-01", "particulars_change_date": "2026-01-02"},
            {"mode": "renewal_lapse_and_removal", "ordinance": "cap408_arb", "registration_start_date": "2025-06-01", "evaluation_date": "2026-01-01", "removal_notice_posted_date": "2025-05-31"},
            {"mode": "renewal_lapse_and_removal", "ordinance": "cap408_arb", "registration_start_date": "2025-06-01", "evaluation_date": "2026-01-01", "removal_notice_posted_date": "2026-01-02"},
            # Mode 3 missing/forbidden order_type & date ordering
            {"mode": "disciplinary_inquiry_and_appeal", "ordinance": "cap408_arb", "action_kind": "disciplinary_order", "notice_or_service_date": "2026-01-10"},
            {"mode": "disciplinary_inquiry_and_appeal", "ordinance": "cap408_arb", "action_kind": "refusal_of_registration", "order_type": "written_reprimand", "notice_or_service_date": "2026-01-10"},
            {"mode": "disciplinary_inquiry_and_appeal", "ordinance": "cap408_arb", "action_kind": "refusal_of_registration", "notice_or_service_date": "2026-01-10", "appeal_notice_date": "2026-01-09"},
            {"mode": "disciplinary_inquiry_and_appeal", "ordinance": "cap408_arb", "action_kind": "refusal_of_registration", "notice_or_service_date": "2026-01-10", "ca_judgment_date": "2026-05-01"},
            # Severe weather dates maxItems > 62
            {"mode": "disciplinary_inquiry_and_appeal", "ordinance": "cap408_arb", "action_kind": "refusal_of_registration", "notice_or_service_date": "2026-01-10", "severe_weather_dates": ["2026-02-01"] * 63},
            # Mode 4 invalid offence_conduct
            {"mode": "title_and_criminal_offence", "ordinance": "cap408_arb", "conduct_date": "2026-06-01", "offence_conduct": "bogus", "currently_on_register": False},
        ]
        for payload in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL_NAME}", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_zero_dead_keys_in_fact_file() -> None:
    facts = json.loads(FACT_FILE.read_text(encoding="utf-8"))
    plugin_src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "cap408_architects_cap409_engineers_cap417_surveyors.py").read_text(encoding="utf-8")
    for group in ("cutoffs", "limits", "shared_thresholds"):
        for key in facts[group]:
            assert f'"{key}"' in plugin_src or f"'{key}'" in plugin_src, f"Dead fact key {group}.{key}"
    for ord_key, ord_doc in facts["ordinances"].items():
        assert ord_key in plugin_src
        for field in ord_doc:
            if field == "sections":
                for sec_key in ord_doc["sections"]:
                    assert f'"{sec_key}"' in plugin_src or f"'{sec_key}'" in plugin_src, f"Dead section key {sec_key}"
            else:
                assert f'"{field}"' in plugin_src or f"'{field}'" in plugin_src, f"Dead ordinance key {field}"
