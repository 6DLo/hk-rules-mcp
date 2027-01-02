"""Clean-room Cap. 159 & Cap. 159AC Hong Kong barristers admission, pupillage, practising certificate & Senior Counsel gates.

Covers:
- Mode `admission_eligibility`: Cap. 159 s. 27(1)/(2)/(3)/(4)/(4A), ss. 27AA & 27B-27D (Ord. No. 7
  of 2023 effective 2023-05-12; old s. 27A repealed by Ord. No. 42 of 2000 s. 8), Cap. 159AA s. 2
  (s. 2(2)(a) general motion notice 30d pre-2005-12-09 vs 14d from 2005-12-09 per L.N. 168 of 2005;
  s. 2(2)(b) ad hoc 14d), and Cap. 159AC ss. 4-8 & 16 (PCLL, HK solicitor transfer >= 3y admitted &
  >= 3y active HK practice/Cap. 87 legal officer within <= 12m gap, overseas lawyer >= 3y + 5-paper
  BQE with common-law Paper I exemption, s. 4(4) full-exemption handling & s. 7 <= 2 failed papers /
  3-year resit window, s. 4(3) 6-month pre-admission pupillage subject to s. 16 3-month floor).
- Mode `pupillage_compliance`: Cap. 159AC ss. 9-18 (12m private chambers with >= 5y standing
  barrister vs DoJ combined route: >= 9m DoJ + Bar-approved judge's marshall [<= 1m, LAD secondment
  <= 3m] + >= 3m private chambers = 12m, supporting the 8m DoJ + 1m Marshal + 3m chambers DoJ Legal
  Trainee Scheme curriculum; s. 10(5)-(6) pre-certificate zero-credit bar; s. 11(1) >= 21d Form 5
  notice; s. 14 disqualifications; s. 16 Chief Judge reduction subject to 3m absolute floor)
  separated cleanly from non-statutory HKBA Code of Conduct Ch. 11 guidelines (para. 11.1(b)(ii)
  <= 3m Senior Counsel cap, para. 11.1(d) standard intake dates from 2018-11-15, para. 11.2(a) >= 3m
  single-master norm, para. 11.3 >= 3m civil & >= 3m criminal when required pupillage >= 6m,
  para. 11.8 zero pupillage fee, para. 11.9A minimum HK$6,000/month honorarium effective 2019-09-01
  excluding DoJ pupil masters), with honest Tier 1 step-down whenever discretionary Chief Judge s. 16
  reduction or Bar Council intake exemption is invoked.
- Mode `practising_certificate`: Cap. 159 ss. 30, 31(1)-(2), 31C, Cap. 159K rr. 2-3 (Forms 1/1A/1B/1C
  & 2/3/4/5), Cap. 159AB ss. 4, 7-8 (14 ALE points or Bar Council exemption): full practice,
  limited practice (after first 6m of approved pupillage & before completion), ad hoc case PC
  (incl. s. 31(1)(ba) CE Art. 47 certificate from 2023-05-12), and employed barrister's certificate
  (s. 31C(2) 12m pathway, s. 31C(3) PII carve-out, s. 31C(5) opinion-only direct brief).
- Mode `senior_counsel`: Cap. 159 s. 31A (Ord. No. 94 of 1997; amended by Ord. No. 24 of 2021
  effective 2021-09-03): >= 10 years (120 months) aggregate HK Bar + Cap. 87 legal officer advocacy
  standing, 2021-09-03 cutoff admitting non-barrister Cap. 87 legal officers with s. 31A(3A)
  office-bound title restriction, continuing exclusion of non-barrister private practitioners, and
  s. 31A(4)-(5) Honorary Senior Counsel (barrister-only, no right of audience or court precedence).
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
TOOL_NAME = "hk_cap159_barristers_pupillage_eval"
RULE_ID = "professions.cap159.barristers_pupillage_admission"
FACT_FILE_STATUTE = "facts/cap159_barristers_pupillage_admission.json"
FACT_FILE_HKBA = "facts/cap159_hkba_pupillage_guidance.json"

TIER1 = "tier1_official_vectors"
TIER3 = "tier3_lean4_proved"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap159ac_barristers_rules_effective": "2003-03-28",
    "cap159aa_s2_2a_14d_notice_effective": "2005-12-09",
    "cap159_hkba_intake_dates_effective": "2018-11-15",
    "cap159_hkba_honorarium_effective": "2019-09-01",
    "cap159_s31a_legal_officer_sc_effective": "2021-09-03",
    "cap159_s27b_ns_ad_hoc_effective": "2023-05-12",
}

MODES: tuple[str, ...] = (
    "admission_eligibility",
    "pupillage_compliance",
    "practising_certificate",
    "senior_counsel",
)

ADMISSION_ROUTES: tuple[str, ...] = (
    "pcll",
    "hk_solicitor_transfer",
    "overseas_lawyer",
    "ad_hoc_overseas",
)

PUPILLAGE_TRACKS: tuple[str, ...] = (
    "private_chambers",
    "doj_combined",
)

CERTIFICATE_TYPES: tuple[str, ...] = (
    "full_practice",
    "limited_practice",
    "ad_hoc_case",
    "employed_barrister",
)

SC_APPOINTMENT_KINDS: tuple[str, ...] = (
    "substantive_sc",
    "honorary_sc",
)

SC_APPLICANT_CATEGORIES: tuple[str, ...] = (
    "barrister",
    "non_barrister_cap87_legal_officer",
    "other_non_barrister",
)

HONORARY_SC_OFFICES: tuple[str, ...] = (
    "hk_university_law_faculty",
    "legal_aid_directorate",
    "official_receiver_cap6",
    "intellectual_property_cap412",
    "none",
)

_ISO_STRICT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

ADMISSION_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s16_reduced_pupillage_floor_3m",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s4_3_pre_admission_pupillage_bounds",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s27_2a_active_solicitor_blocks_all_admission_routes",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s27_2b_hk_connection_three_branches_iff",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s27b_ns_ad_hoc_cutoff_and_dual_ce_gate",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s2_2a_motion_notice_ln168_2005_cutoff",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s4_1b_solicitor_transfer_requires_36m_active_and_le12m_gap",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s7_bqe_resit_afresh_and_full_exemption",
)

PUPILLAGE_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s16_reduced_pupillage_floor_3m",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_5_pre_certificate_work_zero_credit",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_1b_lad_secondment_capped_at_3m",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_1b_2_doj_marshall_combined_iff",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_2_judges_marshall_capped_at_1m",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s11_1_three_week_lead_time_iff",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s10_1a_pupil_master_5y_standing_required",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.hkba_11_9a_honorarium_cutoff_and_doj_carveout",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.pupillage_discretionary_exception_steps_down_tier",
)

PC_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s16_reduced_pupillage_floor_3m",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31_2_limited_practice_window_6m_to_required",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31_1_full_practice_requires_pupillage_and_14_ale",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31_1_disqualifications_block_practice",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31_1ba_ad_hoc_ns_requires_ce_cert_from_2023_05_12",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31c_employed_barrister_12m_and_pii_carveout",
)

SENIOR_COUNSEL_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_3_ten_year_aggregate_floor_120m",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_1_ord24_2021_cutoff_routing_legal_officer",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_1_other_non_barrister_always_ineligible",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_3a_title_restricted_iff_eligible_non_barrister_lo",
    "HKRules.Rules.Cap159.BarristersPupillageAdmission.s31a_4_5_honorary_sc_barrister_only_no_precedence",
)

_DAY = {"type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"}

_ADMISSION_GENERAL_FIELDS = frozenset({
    "completed_approved_pupillage_months",
    "cj_pupillage_reduction_months",
    "hk_consecutive_residence_months",
    "hk_ordinary_residence_years",
    "hk_180d_presence_years_in_last_10",
    "hk_min_days_per_qualifying_year",
})

_ADMISSION_ROUTE_ALLOWED: dict[str, frozenset[str]] = {
    "pcll": frozenset({"mode", "admission_route", "application_date", "currently_practising_as_hk_solicitor", "holds_pcll"})
    | _ADMISSION_GENERAL_FIELDS,
    "hk_solicitor_transfer": frozenset({
        "mode",
        "admission_route",
        "application_date",
        "currently_practising_as_hk_solicitor",
        "hk_solicitor_admitted_months",
        "hk_solicitor_active_practice_or_doj_months",
        "months_since_last_solicitor_practice_or_doj",
    })
    | _ADMISSION_GENERAL_FIELDS,
    "overseas_lawyer": frozenset({
        "mode",
        "admission_route",
        "application_date",
        "currently_practising_as_hk_solicitor",
        "valid_overseas_admission_certificate",
        "overseas_practice_months",
        "overseas_good_standing",
        "is_common_law_jurisdiction",
        "bqe_exempt_papers",
        "bqe_passed_papers",
        "bqe_failed_papers_in_single_sitting",
        "bqe_elapsed_months_since_first_sitting",
    })
    | _ADMISSION_GENERAL_FIELDS,
    "ad_hoc_overseas": frozenset({
        "mode",
        "admission_route",
        "application_date",
        "currently_practising_as_hk_solicitor",
        "equivalent_overseas_advocacy_qualification",
        "substantial_court_advocacy_experience",
        "case_concerns_national_security",
        "ce_notice_of_permission_to_proceed",
        "ce_art47_certificate_granted",
    }),
}

_PUPILLAGE_COMMON_ALLOWED = frozenset({
    "mode",
    "pupillage_track",
    "application_date",
    "pupillage_start_date",
    "holds_valid_pupillage_eligibility_cert",
    "bar_council_approved_pupil_master",
    "pupil_master_standing_months",
    "chambers_months",
    "judges_marshall_months",
    "marshall_bar_council_approved",
    "cj_pupillage_reduction_months",
    "s14_disqualified",
    "pupil_master_certificates_obtained",
    "senior_counsel_pupillage_months",
    "min_single_master_months",
    "civil_work_months",
    "criminal_work_months",
    "pupillage_fee_charged_cents",
    "monthly_honorarium_cents",
    "bar_council_intake_exemption",
})

_PUPILLAGE_TRACK_ALLOWED: dict[str, frozenset[str]] = {
    "private_chambers": _PUPILLAGE_COMMON_ALLOWED,
    "doj_combined": _PUPILLAGE_COMMON_ALLOWED | frozenset({"doj_months", "lad_secondment_months"}),
}

_PC_COMMON_ALLOWED = frozenset({
    "mode",
    "certificate_type",
    "application_date",
    "admitted_as_barrister",
    "membership_subscription_paid_or_exempt",
    "suspended_under_s37",
    "on_roll_of_solicitors",
    "for_next_calendar_year",
})

_PC_TYPE_ALLOWED: dict[str, frozenset[str]] = {
    "full_practice": _PC_COMMON_ALLOWED
    | frozenset({
        "pii_master_policy_paid_or_exempt",
        "completed_approved_pupillage_months",
        "cj_pupillage_reduction_months",
        "ale_points_earned",
        "ale_exempted_by_bar_council",
        "is_employed_barrister",
    }),
    "limited_practice": _PC_COMMON_ALLOWED
    | frozenset({
        "pii_master_policy_paid_or_exempt",
        "completed_approved_pupillage_months",
        "cj_pupillage_reduction_months",
        "ale_points_earned",
        "ale_exempted_by_bar_council",
        "is_employed_barrister",
        "has_pupil_master_consent",
    }),
    "ad_hoc_case": _PC_COMMON_ALLOWED
    | frozenset({
        "pii_master_policy_paid_or_exempt",
        "case_concerns_national_security",
        "ce_art47_certificate_in_effect",
    }),
    "employed_barrister": _PC_COMMON_ALLOWED
    | frozenset({
        "previously_held_s30_pc",
        "completed_approved_pupillage",
        "employed_barrister_hk_months",
    }),
}

_SC_KIND_ALLOWED: dict[str, frozenset[str]] = {
    "substantive_sc": frozenset({
        "mode",
        "appointment_kind",
        "appointment_date",
        "applicant_category",
        "hk_bar_practice_months",
        "cap87_legal_officer_advocate_months",
        "currently_practising_hk_bar_or_legal_officer_advocate",
        "cj_ability_standing_knowledge_satisfied",
    }),
    "honorary_sc": frozenset({
        "mode",
        "appointment_kind",
        "appointment_date",
        "applicant_category",
        "honorary_qualifying_office",
        "distinguished_service_satisfied",
    }),
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL_NAME,
        "description": (
            "Evaluate Hong Kong Cap. 159 Legal Practitioners Ordinance, Cap. 159AC Barristers "
            "(Qualification for Admission and Pupillage) Rules, Cap. 159AA, Cap. 159AB, Cap. 159K, "
            "and non-statutory HKBA Code of Conduct Ch. 11 gates: "
            "(1) admission_eligibility (s. 27(1)/(2)/(3)/(4)/(4A), ss. 27B-27D 2023-05-12 national "
            "security ad hoc gate, Cap. 159AA s. 2(2)(a) 30d pre-2005-12-09 vs 14d notice, Cap. 159AC "
            "s. 4 PCLL / HK solicitor >= 3y active practice within <= 12m gap / overseas >= 3y + BQE, "
            "s. 4(3) 6m pre-admission pupillage & s. 16 3m floor); "
            "(2) pupillage_compliance (Cap. 159AC ss. 9-18 12m chambers with >= 5y master vs DoJ "
            "combined >= 9m DoJ+approved marshal [<= 1m, LAD <= 3m] + >= 3m chambers, >= 21d Form 5 "
            "notice, pre-certificate zero-credit bar, s. 16 3m floor, plus separate HKBA Code Ch. 11 "
            "intake dates from 2018-11-15 & para. 11.9A HK$6,000/m honorarium from 2019-09-01 excluding DoJ); "
            "(3) practising_certificate (ss. 30, 31(1)-(2), 31C, 6m limited practice vs full practice, "
            "14 ALE points Cap. 159AB, ad hoc s. 31(1)(ba) CE cert, employed barrister s. 31C 12m & "
            "PII carve-out); "
            "(4) senior_counsel (s. 31A >= 10y aggregate standing, 2021-09-03 Ord. 24 of 2021 Cap. 87 "
            "legal officer eligibility with s. 31A(3A) office-bound title, and s. 31A(4)-(5) Honorary SC)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": (
                        "Evaluation mode: admission_eligibility, pupillage_compliance, "
                        "practising_certificate, or senior_counsel. Inapplicable fields are rejected."
                    ),
                },
                "application_date": {**_DAY, "description": "Strict YYYY-MM-DD application date (>= 2003-03-28)."},
                "admission_route": {
                    "type": "string",
                    "enum": list(ADMISSION_ROUTES),
                    "description": "Admission pathway (admission_eligibility).",
                },
                "currently_practising_as_hk_solicitor": {
                    "type": "boolean",
                    "description": "True if currently practising as a HK solicitor (Cap. 159 s. 27(2)(a) bar).",
                },
                "holds_pcll": {"type": "boolean", "description": "Holds Postgraduate Certificate in Laws (Cap. 159AC s. 4(1)(a))."},
                "hk_solicitor_admitted_months": {"type": "integer", "minimum": 0, "maximum": 600},
                "hk_solicitor_active_practice_or_doj_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 600,
                    "description": "Months in active HK solicitor practice or Cap. 87 legal officer service (Cap. 159AC s. 4(1)(b); requires >= 36).",
                },
                "months_since_last_solicitor_practice_or_doj": {"type": "integer", "minimum": 0, "maximum": 120},
                "valid_overseas_admission_certificate": {"type": "boolean"},
                "overseas_practice_months": {"type": "integer", "minimum": 0, "maximum": 600},
                "overseas_good_standing": {"type": "boolean"},
                "is_common_law_jurisdiction": {"type": "boolean"},
                "bqe_exempt_papers": {"type": "integer", "minimum": 0, "maximum": 5},
                "bqe_passed_papers": {"type": "integer", "minimum": 0, "maximum": 5},
                "bqe_failed_papers_in_single_sitting": {"type": "integer", "minimum": 0, "maximum": 5},
                "bqe_elapsed_months_since_first_sitting": {"type": "integer", "minimum": 0, "maximum": 120},
                "completed_approved_pupillage_months": {"type": "integer", "minimum": 0, "maximum": 60},
                "cj_pupillage_reduction_months": {"type": "integer", "minimum": 0, "maximum": 12},
                "hk_consecutive_residence_months": {"type": "integer", "minimum": 0, "maximum": 600},
                "hk_ordinary_residence_years": {"type": "integer", "minimum": 0, "maximum": 100},
                "hk_180d_presence_years_in_last_10": {"type": "integer", "minimum": 0, "maximum": 10},
                "hk_min_days_per_qualifying_year": {"type": "integer", "minimum": 0, "maximum": 366},
                "equivalent_overseas_advocacy_qualification": {"type": "boolean"},
                "substantial_court_advocacy_experience": {"type": "boolean"},
                "case_concerns_national_security": {"type": "boolean"},
                "ce_notice_of_permission_to_proceed": {"type": "boolean"},
                "ce_art47_certificate_granted": {"type": "boolean"},
                "pupillage_track": {"type": "string", "enum": list(PUPILLAGE_TRACKS)},
                "pupillage_start_date": {**_DAY, "description": "Strict YYYY-MM-DD pupillage start date (>= application_date)."},
                "holds_valid_pupillage_eligibility_cert": {"type": "boolean"},
                "bar_council_approved_pupil_master": {"type": "boolean"},
                "pupil_master_standing_months": {"type": "integer", "minimum": 0, "maximum": 600},
                "chambers_months": {"type": "integer", "minimum": 0, "maximum": 60},
                "doj_months": {"type": "integer", "minimum": 0, "maximum": 60},
                "lad_secondment_months": {"type": "integer", "minimum": 0, "maximum": 60},
                "judges_marshall_months": {"type": "integer", "minimum": 0, "maximum": 12},
                "marshall_bar_council_approved": {"type": "boolean"},
                "s14_disqualified": {"type": "boolean"},
                "pupil_master_certificates_obtained": {"type": "boolean"},
                "senior_counsel_pupillage_months": {"type": "integer", "minimum": 0, "maximum": 12},
                "min_single_master_months": {"type": "integer", "minimum": 0, "maximum": 12},
                "civil_work_months": {"type": "integer", "minimum": 0, "maximum": 12},
                "criminal_work_months": {"type": "integer", "minimum": 0, "maximum": 12},
                "pupillage_fee_charged_cents": {"type": "integer", "minimum": 0, "maximum": 100_000_000},
                "monthly_honorarium_cents": {"type": "integer", "minimum": 0, "maximum": 100_000_000},
                "bar_council_intake_exemption": {
                    "type": "boolean",
                    "description": "True if Bar Council granted a discretionary exemption from HKBA Code para. 11.1(d) standard intake dates (steps down to tier1_official_vectors when relied upon).",
                },
                "certificate_type": {"type": "string", "enum": list(CERTIFICATE_TYPES)},
                "admitted_as_barrister": {"type": "boolean"},
                "membership_subscription_paid_or_exempt": {"type": "boolean"},
                "pii_master_policy_paid_or_exempt": {"type": "boolean"},
                "suspended_under_s37": {"type": "boolean"},
                "on_roll_of_solicitors": {"type": "boolean"},
                "for_next_calendar_year": {"type": "boolean"},
                "ale_points_earned": {"type": "integer", "minimum": 0, "maximum": 100},
                "ale_exempted_by_bar_council": {"type": "boolean"},
                "is_employed_barrister": {"type": "boolean"},
                "has_pupil_master_consent": {"type": "boolean"},
                "ce_art47_certificate_in_effect": {"type": "boolean"},
                "previously_held_s30_pc": {"type": "boolean"},
                "completed_approved_pupillage": {"type": "boolean"},
                "employed_barrister_hk_months": {"type": "integer", "minimum": 0, "maximum": 600},
                "appointment_kind": {"type": "string", "enum": list(SC_APPOINTMENT_KINDS)},
                "appointment_date": {**_DAY, "description": "Strict YYYY-MM-DD SC appointment date (>= 1997-07-01)."},
                "applicant_category": {"type": "string", "enum": list(SC_APPLICANT_CATEGORIES)},
                "hk_bar_practice_months": {"type": "integer", "minimum": 0, "maximum": 720},
                "cap87_legal_officer_advocate_months": {"type": "integer", "minimum": 0, "maximum": 720},
                "currently_practising_hk_bar_or_legal_officer_advocate": {"type": "boolean"},
                "cj_ability_standing_knowledge_satisfied": {"type": "boolean"},
                "honorary_qualifying_office": {"type": "string", "enum": list(HONORARY_SC_OFFICES)},
                "distinguished_service_satisfied": {"type": "boolean"},
            },
        },
    }
]


def _strict_date(raw: Any, field: str, min_iso: str, max_iso: str) -> dt.date:
    if not isinstance(raw, str) or not _ISO_STRICT_RE.match(raw):
        raise ValueError(f"{field} must use strict canonical YYYY-MM-DD without whitespace.")
    day = req_iso_date(raw, field)
    iso = day.isoformat()
    if iso != raw or not (min_iso <= iso <= max_iso):
        raise ValueError(f"{field} must be between {min_iso} and {max_iso}.")
    return day


def _require_bool_present(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required boolean field: {key}.")
    val = arguments[key]
    if not isinstance(val, bool):
        raise ValueError(f"{key} must be a boolean.")
    return val


def _check_allowed(arguments: dict[str, Any], allowed: frozenset[str], context: str) -> None:
    extra = sorted(arguments.keys() - allowed)
    if extra:
        raise ValueError(f"Unknown or inapplicable fields for {context}: {', '.join(extra)}.")


def _required_total_pupillage_months(reduction_months: int, pup: dict[str, Any]) -> tuple[int, int, bool]:
    std = int(pup["standard_chambers_months"])
    max_red = int(pup["s16_max_reduction_months"])
    min_floor = int(pup["s16_reduced_pupillage_min_months"])
    effective_red = min(reduction_months, max_red)
    required = max(min_floor, std - effective_red)
    capped = reduction_months > max_red
    return effective_red, required, capped


def _eval_admission_eligibility(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    adm = facts["admission"]
    pup = facts["pupillage"]

    route = req_enum(arguments, "admission_route", ADMISSION_ROUTES)
    _check_allowed(arguments, _ADMISSION_ROUTE_ALLOWED[route], f"admission_eligibility/{route}")

    app_date = _strict_date(
        arguments.get("application_date"),
        "application_date",
        str(cutoffs["cap159ac_rules_effective"]),
        str(cutoffs["last_allowed_date"]),
    )
    active_solicitor = req_bool(arguments, "currently_practising_as_hk_solicitor", default=False)
    ln168_cutoff = str(cutoffs["cap159aa_s2_2a_14d_notice_effective"])
    if route == "ad_hoc_overseas" or app_date.isoformat() >= ln168_cutoff:
        notice_days = int(adm["motion_hearing_min_notice_days"])
    else:
        notice_days = int(adm["general_motion_hearing_min_notice_days_pre_2005_12_09"])
    earliest_hearing = (app_date + dt.timedelta(days=notice_days)).isoformat()
    ns_cutoff = str(cutoffs["s27b_ns_ad_hoc_effective"])

    if route == "ad_hoc_overseas":
        equiv_qual = _require_bool_present(arguments, "equivalent_overseas_advocacy_qualification")
        subst_adv = _require_bool_present(arguments, "substantial_court_advocacy_experience")
        ns_case = req_bool(arguments, "case_concerns_national_security", default=False)
        ce_notice = req_bool(arguments, "ce_notice_of_permission_to_proceed", default=False)
        ce_cert = req_bool(arguments, "ce_art47_certificate_granted", default=False)

        ns_regime_in_force = app_date.isoformat() >= ns_cutoff
        ns_gate_applies = ns_regime_in_force and ns_case
        ns_gate_satisfied = (not ns_gate_applies) or (ce_notice and ce_cert)
        eligible = (not active_solicitor) and equiv_qual and subst_adv and ns_gate_satisfied
        regime = (
            "cap159_s27_4_ad_hoc_ns_s27b_post_2023_05_12"
            if ns_gate_applies
            else ("cap159_s27_4_ad_hoc_post_2023_05_12" if ns_regime_in_force else "cap159_s27_4_ad_hoc_pre_2023_05_12")
        )
        return {
            "rule_id": RULE_ID,
            "mode": "admission_eligibility",
            "admission_route": route,
            "regime_applied": regime,
            "application_date": app_date.isoformat(),
            "currently_practising_as_hk_solicitor": active_solicitor,
            "s27_2a_not_practising_solicitor_met": not active_solicitor,
            "s27_2b_hk_connection_required": False,
            "s27_2b_hk_connection_met": None,
            "effective_approved_pupillage_months": None,
            "required_pre_admission_pupillage_months": None,
            "pre_admission_pupillage_met": None,
            "route_qualification_met": equiv_qual and subst_adv,
            "roll_of_solicitors_removal_required_s27_3": False,
            "deemed_removed_from_roll_on_case_completion_s29_2b": True,
            "bqe_papers_required": None,
            "bqe_resit_all_afresh_required": None,
            "bqe_partial_resit_permitted": None,
            "ns_s27b_cutoff_date": ns_cutoff,
            "ns_s27b_regime_in_force": ns_regime_in_force,
            "ns_gate_applies": ns_gate_applies,
            "ns_gate_satisfied": ns_gate_satisfied,
            "cert_qualification_validity_months": None,
            "cert_extension_lead_months": None,
            "motion_hearing_min_notice_days": notice_days,
            "earliest_motion_hearing_date": earliest_hearing,
            "eligible": eligible,
            "verification_tier": TIER3,
            "lean_theorems": list(ADMISSION_THEOREMS),
            "statutory_citation": (
                "Cap. 159 ss. 27(2)(a), 27(4), 27(4A), 27AA, 27B-27D, 29(2B) (Ord. No. 7 of 2023 eff. "
                "2023-05-12; old s. 27A repealed by Ord. No. 42 of 2000 s. 8) & Cap. 159AA s. 2(2)(b),(4)"
            ),
        }

    # General admission under Cap. 159 s. 27(1)-(2) & Cap. 159AC s. 4
    completed_pup = req_int(arguments, "completed_approved_pupillage_months", default=0, min_val=0, max_val=60)
    cj_red_in = req_int(arguments, "cj_pupillage_reduction_months", default=0, min_val=0, max_val=12)
    _, eff_pup_months, _ = _required_total_pupillage_months(cj_red_in, pup)
    pre_adm_cap = int(adm["pre_admission_pupillage_min_months"])
    req_pre_adm = min(pre_adm_cap, eff_pup_months)
    pre_adm_met = completed_pup >= req_pre_adm

    consec_m = req_int(arguments, "hk_consecutive_residence_months", default=0, min_val=0, max_val=600)
    ord_y = req_int(arguments, "hk_ordinary_residence_years", default=0, min_val=0, max_val=100)
    pres_y = req_int(
        arguments,
        "hk_180d_presence_years_in_last_10",
        default=0,
        min_val=0,
        max_val=int(adm["hk_presence_window_years"]),
    )
    min_days = req_int(
        arguments,
        "hk_min_days_per_qualifying_year",
        default=int(adm["hk_presence_min_days_per_year"]),
        min_val=0,
        max_val=366,
    )

    hk_conn_met = (
        (consec_m >= int(adm["hk_consecutive_residence_min_months"]))
        or (ord_y >= int(adm["hk_ordinary_residence_min_years"]))
        or (
            pres_y >= int(adm["hk_presence_min_years_in_10"])
            and min_days >= int(adm["hk_presence_min_days_per_year"])
        )
    )

    bqe_papers_req: int | None = None
    bqe_afresh: bool | None = None
    bqe_partial: bool | None = None
    roll_removal = False

    if route == "pcll":
        route_qual_met = _require_bool_present(arguments, "holds_pcll")
        citation = "Cap. 159 s. 27(1)-(2), Cap. 159AC ss. 4(1)(a), 4(3), 8(4)-(6), 16(1) & Cap. 159AA s. 2(2)(a),(3) (L.N. 168 of 2005 eff. 2005-12-09)"
    elif route == "hk_solicitor_transfer":
        adm_months = req_int(arguments, "hk_solicitor_admitted_months", min_val=0, max_val=600)
        active_practice_m = req_int(arguments, "hk_solicitor_active_practice_or_doj_months", min_val=0, max_val=600)
        gap_months = req_int(arguments, "months_since_last_solicitor_practice_or_doj", default=0, min_val=0, max_val=120)
        if active_practice_m + gap_months > adm_months:
            raise ValueError(
                "hk_solicitor_active_practice_or_doj_months + months_since_last_solicitor_practice_or_doj "
                "cannot exceed hk_solicitor_admitted_months."
            )
        route_qual_met = (
            adm_months >= int(adm["solicitor_transfer_min_admitted_months"])
            and active_practice_m >= int(adm["solicitor_transfer_min_active_practice_months"])
            and gap_months <= int(adm["solicitor_transfer_max_gap_months"])
        )
        roll_removal = True
        citation = "Cap. 159 s. 27(1)-(3), Cap. 159AC ss. 4(1)(b), 4(3), 8(4)-(6), 16(1) & Cap. 159AA s. 2(2)(a),(3) (L.N. 168 of 2005 eff. 2005-12-09)"
    else:
        # overseas_lawyer
        valid_cert = _require_bool_present(arguments, "valid_overseas_admission_certificate")
        os_months = req_int(arguments, "overseas_practice_months", min_val=0, max_val=600)
        good_standing = _require_bool_present(arguments, "overseas_good_standing")
        common_law = req_bool(arguments, "is_common_law_jurisdiction", default=False)
        total_papers = int(adm["bqe_total_papers"])
        default_exempt = int(adm["bqe_common_law_default_exempt_papers"]) if common_law else 0
        exempt_papers = req_int(arguments, "bqe_exempt_papers", default=default_exempt, min_val=0, max_val=total_papers)
        passed_papers = req_int(arguments, "bqe_passed_papers", min_val=0, max_val=total_papers)
        if passed_papers + exempt_papers > total_papers:
            raise ValueError(f"bqe_passed_papers + bqe_exempt_papers cannot exceed {total_papers}.")
        bqe_papers_req = total_papers - exempt_papers
        failed_sitting = req_int(arguments, "bqe_failed_papers_in_single_sitting", default=0, min_val=0, max_val=total_papers)
        if failed_sitting > bqe_papers_req:
            raise ValueError(
                f"bqe_failed_papers_in_single_sitting ({failed_sitting}) cannot exceed non-exempt BQE papers required ({bqe_papers_req})."
            )
        elapsed_m = req_int(arguments, "bqe_elapsed_months_since_first_sitting", default=0, min_val=0, max_val=120)

        max_fail_partial = int(adm["bqe_max_partial_resit_failed_papers"])
        bqe_window_m = int(adm["bqe_completion_window_months"])
        if bqe_papers_req == 0:
            bqe_afresh = False
            bqe_partial = False
            bqe_sat = True
        else:
            all_passed = passed_papers == bqe_papers_req
            bqe_afresh = (failed_sitting > max_fail_partial) or (elapsed_m > bqe_window_m)
            bqe_partial = (not all_passed) and (not bqe_afresh)
            bqe_sat = all_passed and (not bqe_afresh)
        route_qual_met = (
            valid_cert
            and (os_months >= int(adm["overseas_min_practice_months"]))
            and good_standing
            and bqe_sat
        )
        citation = "Cap. 159 s. 27(1)-(2), Cap. 159AC ss. 4(1)(c), 4(2)-(5), 5, 7, 8(4)-(6), 16(1) & Cap. 159AA s. 2(2)(a),(3) (L.N. 168 of 2005 eff. 2005-12-09)"

    eligible = (not active_solicitor) and hk_conn_met and pre_adm_met and route_qual_met
    return {
        "rule_id": RULE_ID,
        "mode": "admission_eligibility",
        "admission_route": route,
        "regime_applied": f"cap159ac_general_admission_{route}",
        "application_date": app_date.isoformat(),
        "currently_practising_as_hk_solicitor": active_solicitor,
        "s27_2a_not_practising_solicitor_met": not active_solicitor,
        "s27_2b_hk_connection_required": True,
        "s27_2b_hk_connection_met": hk_conn_met,
        "effective_approved_pupillage_months": eff_pup_months,
        "required_pre_admission_pupillage_months": req_pre_adm,
        "pre_admission_pupillage_met": pre_adm_met,
        "route_qualification_met": route_qual_met,
        "roll_of_solicitors_removal_required_s27_3": roll_removal,
        "deemed_removed_from_roll_on_case_completion_s29_2b": False,
        "bqe_papers_required": bqe_papers_req,
        "bqe_resit_all_afresh_required": bqe_afresh,
        "bqe_partial_resit_permitted": bqe_partial,
        "ns_s27b_cutoff_date": ns_cutoff,
        "ns_s27b_regime_in_force": app_date.isoformat() >= ns_cutoff,
        "ns_gate_applies": False,
        "ns_gate_satisfied": True,
        "cert_qualification_validity_months": int(adm["cert_qualification_validity_months"]),
        "cert_extension_lead_months": int(adm["cert_extension_lead_months"]),
        "motion_hearing_min_notice_days": notice_days,
        "earliest_motion_hearing_date": earliest_hearing,
        "eligible": eligible,
        "verification_tier": TIER3,
        "lean_theorems": list(ADMISSION_THEOREMS),
        "statutory_citation": citation,
    }


def _eval_pupillage_compliance(
    arguments: dict[str, Any],
    facts: dict[str, Any],
    hkba: dict[str, Any],
) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    pup = facts["pupillage"]

    track = req_enum(arguments, "pupillage_track", PUPILLAGE_TRACKS)
    _check_allowed(arguments, _PUPILLAGE_TRACK_ALLOWED[track], f"pupillage_compliance/{track}")

    min_date = str(cutoffs["cap159ac_rules_effective"])
    max_date = str(cutoffs["last_allowed_date"])
    app_date = _strict_date(arguments.get("application_date"), "application_date", min_date, max_date)
    start_date = _strict_date(arguments.get("pupillage_start_date"), "pupillage_start_date", min_date, max_date)
    if start_date < app_date:
        raise ValueError("pupillage_start_date cannot precede application_date.")

    holds_cert = req_bool(arguments, "holds_valid_pupillage_eligibility_cert", default=True)
    pm_approved = req_bool(arguments, "bar_council_approved_pupil_master", default=True)
    pm_standing = req_int(arguments, "pupil_master_standing_months", min_val=0, max_val=600)
    chambers_m = req_int(arguments, "chambers_months", min_val=0, max_val=60)
    if track == "doj_combined":
        doj_m = req_int(arguments, "doj_months", min_val=0, max_val=60)
        lad_m = req_int(arguments, "lad_secondment_months", default=0, min_val=0, max_val=60)
        if lad_m > doj_m:
            raise ValueError("lad_secondment_months cannot exceed doj_months.")
    else:
        doj_m = 0
        lad_m = 0

    marshall_m = req_int(arguments, "judges_marshall_months", default=0, min_val=0, max_val=12)
    marshall_app = req_bool(arguments, "marshall_bar_council_approved", default=True)
    cj_red_in = req_int(arguments, "cj_pupillage_reduction_months", default=0, min_val=0, max_val=12)
    s14_disq = req_bool(arguments, "s14_disqualified", default=False)
    pm_certs = req_bool(arguments, "pupil_master_certificates_obtained", default=True)
    intake_exemption = req_bool(arguments, "bar_council_intake_exemption", default=False)

    # HKBA Code of Conduct Ch. 11 inputs (non-statutory) with physically valid defaults & bounds
    total_raw_m = chambers_m + doj_m + marshall_m
    min_single_norm = int(hkba["min_single_pupil_master_months"])
    min_civil_norm = int(hkba["min_civil_work_months"])
    min_crim_norm = int(hkba["min_criminal_work_months"])

    sc_months = req_int(arguments, "senior_counsel_pupillage_months", default=0, min_val=0, max_val=12)
    if sc_months > chambers_m:
        raise ValueError("senior_counsel_pupillage_months cannot exceed chambers_months.")

    default_single = min(min_single_norm, chambers_m)
    min_master_m = req_int(arguments, "min_single_master_months", default=default_single, min_val=0, max_val=12)
    if min_master_m > chambers_m:
        raise ValueError("min_single_master_months cannot exceed chambers_months.")

    default_civil = min(min_civil_norm, total_raw_m // 2)
    default_crim = min(min_crim_norm, total_raw_m - default_civil)
    civil_m = req_int(arguments, "civil_work_months", default=default_civil, min_val=0, max_val=12)
    crim_m = req_int(arguments, "criminal_work_months", default=default_crim, min_val=0, max_val=12)
    if civil_m + crim_m > total_raw_m:
        raise ValueError("civil_work_months + criminal_work_months cannot exceed total pupillage months.")

    fee_cents = req_int(arguments, "pupillage_fee_charged_cents", default=0, min_val=0, max_val=100_000_000)
    hon_cents = req_int(arguments, "monthly_honorarium_cents", default=int(hkba["min_monthly_honorarium_cents"]), min_val=0, max_val=100_000_000)

    # Statutory Cap. 159AC calculations
    lead_days = (start_date - app_date).days
    min_lead_days = int(pup["application_min_lead_days"])
    s11_notice_met = lead_days >= min_lead_days
    earliest_start = (app_date + dt.timedelta(days=min_lead_days)).isoformat()

    eff_red, req_total_m, red_capped = _required_total_pupillage_months(cj_red_in, pup)
    pm_min_standing = int(pup["pupil_master_min_standing_months"])
    pm_standing_met = pm_standing >= pm_min_standing

    max_marshall = int(pup["judges_marshall_max_months"])
    credited_marshall = min(marshall_m, max_marshall) if (holds_cert and marshall_app) else 0
    qual_chambers = chambers_m if (holds_cert and pm_approved and pm_standing_met) else 0

    max_lad = int(pup["doj_route_max_lad_secondment_months"])
    if track == "doj_combined":
        credited_lad = min(lad_m, max_lad) if holds_cert else 0
        non_lad_doj = (doj_m - lad_m) if holds_cert else 0
        credited_doj = non_lad_doj + credited_lad
        excess_lad = max(0, lad_m - max_lad)
        credited_total = qual_chambers + credited_doj + credited_marshall
        if eff_red > 0:
            track_structure_met = credited_total >= req_total_m
        else:
            # Cap. 159AC s. 10(1)(b) & s. 10(2): Bar-approved judge's marshall (<= 1m) may count toward
            # the 9m DoJ/non-chambers portion (e.g., 8m DoJ + 1m Marshal + 3m private chambers = 12m).
            track_structure_met = (
                (credited_doj + credited_marshall) >= int(pup["doj_route_min_doj_months"])
                and qual_chambers >= int(pup["doj_route_min_chambers_months"])
                and credited_total >= req_total_m
            )
    else:
        credited_doj = 0
        excess_lad = 0
        credited_total = qual_chambers + credited_marshall
        track_structure_met = credited_total >= req_total_m

    statutory_compliant = (
        holds_cert
        and pm_approved
        and pm_standing_met
        and s11_notice_met
        and (not s14_disq)
        and pm_certs
        and track_structure_met
    )

    # Non-statutory HKBA Code of Conduct Ch. 11 calculations
    intake_cutoff = str(hkba["intake_rule_effective_date"])
    intake_rule_applies = start_date.isoformat() >= intake_cutoff
    starts_on_intake = start_date.isoformat()[5:] in set(hkba["standard_intake_dates_mm_dd"])
    intake_compliant = (not intake_rule_applies) or starts_on_intake or intake_exemption
    intake_exemption_relied = intake_rule_applies and (not starts_on_intake) and intake_exemption

    hon_cutoff = str(hkba["honorarium_effective_date"])
    min_hon_cents = int(hkba["min_monthly_honorarium_cents"])
    doj_excluded = bool(hkba["doj_pupil_master_honorarium_excluded"])
    hon_mandate_applies = (start_date.isoformat() >= hon_cutoff) and (
        track == "private_chambers" or (not doj_excluded)
    )
    hon_shortfall = max(0, min_hon_cents - hon_cents) if hon_mandate_applies else 0
    hon_compliant = (not hon_mandate_applies) or (hon_cents >= min_hon_cents)
    sc_cap_ok = sc_months <= int(hkba["max_senior_counsel_pupillage_months"])
    single_master_ok = min_master_m >= min_single_norm
    civil_crim_ok = (
        True
        if req_total_m < (min_civil_norm + min_crim_norm)
        else ((civil_m >= min_civil_norm) and (crim_m >= min_crim_norm))
    )
    zero_fee_ok = fee_cents <= int(hkba["max_pupillage_fee_cents"])

    hkba_compliant = (
        sc_cap_ok
        and single_master_ok
        and civil_crim_ok
        and zero_fee_ok
        and hon_compliant
        and intake_compliant
    )
    discretionary_stepdown = (eff_red > 0) or intake_exemption_relied
    tier = TIER1 if discretionary_stepdown else TIER3
    theorems = [] if discretionary_stepdown else list(PUPILLAGE_THEOREMS)

    return {
        "rule_id": RULE_ID,
        "mode": "pupillage_compliance",
        "pupillage_track": track,
        "regime_applied": f"cap159ac_pupillage_{track}" + ("_discretionary_stepdown" if discretionary_stepdown else ""),
        "application_date": app_date.isoformat(),
        "pupillage_start_date": start_date.isoformat(),
        "application_lead_days": lead_days,
        "s11_min_lead_days": min_lead_days,
        "s11_three_week_notice_met": s11_notice_met,
        "earliest_compliant_start_date": earliest_start,
        "holds_valid_pupillage_eligibility_cert": holds_cert,
        "bar_council_approved_pupil_master": pm_approved,
        "pupil_master_min_standing_months": pm_min_standing,
        "pupil_master_standing_met": pm_standing_met,
        "effective_cj_reduction_months": eff_red,
        "reduction_capped_by_s16_3m_floor": red_capped,
        "required_total_pupillage_months": req_total_m,
        "qualifying_chambers_months": qual_chambers,
        "credited_doj_months": credited_doj,
        "excess_lad_secondment_months": excess_lad,
        "credited_marshall_months": credited_marshall,
        "credited_statutory_months": credited_total,
        "track_structure_met": track_structure_met,
        "s14_disqualified": s14_disq,
        "pupil_master_certificates_obtained": pm_certs,
        "s12_cert_validity_months": int(pup["cert_eligibility_validity_months"]),
        "s12_cert_extension_lead_months": int(pup["cert_eligibility_extension_lead_months"]),
        "s14_15_17_notification_days": int(pup["decision_notification_days"]),
        "s18_review_and_appeal_window_months": int(pup["review_and_appeal_window_months"]),
        "statutory_pupillage_compliant": statutory_compliant,
        "hkba_honorarium_effective_date": hon_cutoff,
        "hkba_honorarium_mandate_applies": hon_mandate_applies,
        "hkba_min_monthly_honorarium_cents": min_hon_cents,
        "hkba_honorarium_shortfall_cents": hon_shortfall,
        "hkba_honorarium_compliant": hon_compliant,
        "hkba_sc_cap_compliant": sc_cap_ok,
        "hkba_single_master_3m_compliant": single_master_ok,
        "hkba_civil_criminal_balance_compliant": civil_crim_ok,
        "hkba_zero_pupillage_fee_compliant": zero_fee_ok,
        "hkba_intake_rule_applies": intake_rule_applies,
        "starts_on_standard_hkba_intake_date": starts_on_intake,
        "bar_council_intake_exemption": intake_exemption,
        "hkba_intake_date_compliant": intake_compliant,
        "hkba_code_guidelines_compliant": hkba_compliant,
        "overall_compliant": statutory_compliant and hkba_compliant,
        "stepped_down_for_discretionary_exception": discretionary_stepdown,
        "verification_tier": tier,
        "lean_theorems": theorems,
        "statutory_citation": (
            "Cap. 159AC ss. 9-18 (L.N. 92 of 2003 eff. 2003-03-28); non-statutory guidance: "
            + str(hkba["guidance_note"])
        ),
    }


def _eval_practising_certificate(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    pup = facts["pupillage"]
    pc = facts["practising_certificate"]

    cert_type = req_enum(arguments, "certificate_type", CERTIFICATE_TYPES)
    _check_allowed(arguments, _PC_TYPE_ALLOWED[cert_type], f"practising_certificate/{cert_type}")

    app_date = _strict_date(
        arguments.get("application_date"),
        "application_date",
        str(cutoffs["cap159ac_rules_effective"]),
        str(cutoffs["last_allowed_date"]),
    )
    admitted = req_bool(arguments, "admitted_as_barrister", default=True)
    sub_paid = req_bool(arguments, "membership_subscription_paid_or_exempt", default=True)
    suspended = req_bool(arguments, "suspended_under_s37", default=False)
    on_sol_roll = req_bool(arguments, "on_roll_of_solicitors", default=False)
    next_cal_year = req_bool(arguments, "for_next_calendar_year", default=False)

    exp_year = app_date.year + (1 if next_cal_year else 0)
    exp_month = int(pc["calendar_year_expiry_month"])
    exp_day = int(pc["calendar_year_expiry_day"])
    expiry_date = f"{exp_year:04d}-{exp_month:02d}-{exp_day:02d}"

    forms = pc["forms"][cert_type]
    app_form = str(forms["application"])
    cert_form = str(forms["certificate"])
    ns_cutoff = str(cutoffs["s27b_ns_ad_hoc_effective"])

    if cert_type in ("full_practice", "limited_practice"):
        pii_paid = req_bool(arguments, "pii_master_policy_paid_or_exempt", default=True)
        completed_pup = req_int(arguments, "completed_approved_pupillage_months", min_val=0, max_val=60)
        cj_red_in = req_int(arguments, "cj_pupillage_reduction_months", default=0, min_val=0, max_val=12)
        ale_pts = req_int(arguments, "ale_points_earned", default=0, min_val=0, max_val=100)
        ale_exempt = req_bool(arguments, "ale_exempted_by_bar_council", default=False)
        is_emp = req_bool(arguments, "is_employed_barrister", default=False)

        _, req_full_pup, _ = _required_total_pupillage_months(cj_red_in, pup)
        lim_min = int(pc["limited_practice_min_pupillage_months"])
        ale_req = int(pc["ale_required_points"])
        ale_rem = 0 if ale_exempt else max(0, ale_req - ale_pts)
        ale_met = ale_exempt or (ale_pts >= ale_req)
        fin_ok = sub_paid and pii_paid
        no_disq = (not suspended) and (not on_sol_roll) and (not is_emp)

        if cert_type == "full_practice":
            pup_done = completed_pup >= req_full_pup
            eligible = admitted and pup_done and ale_met and fin_ok and no_disq
            return {
                "rule_id": RULE_ID,
                "mode": "practising_certificate",
                "certificate_type": cert_type,
                "regime_applied": "cap159_s30_s31_1_full_practice",
                "application_date": app_date.isoformat(),
                "certificate_expiry_date": expiry_date,
                "application_form": app_form,
                "certificate_form": cert_form,
                "required_full_pupillage_months": req_full_pup,
                "limited_practice_min_pupillage_months": lim_min,
                "limited_practice_window_active": False,
                "ready_for_full_practice_instead": False,
                "ale_required_points": ale_req,
                "ale_required_at_this_stage": True,
                "ale_points_remaining": ale_rem,
                "ale_satisfied": ale_met,
                "pii_exempt_under_s31c_3": False,
                "direct_brief_opinion_only_s31c_5": False,
                "ns_s31_1ba_applies": False,
                "ns_cert_satisfied": True,
                "eligible": eligible,
                "verification_tier": TIER3,
                "lean_theorems": list(PC_THEOREMS),
                "statutory_citation": "Cap. 159 ss. 30(1),(3), 31(1)(a),(b),(d)-(f), Cap. 159AB ss. 4, 7-8, Cap. 159AC ss. 9-10, 16 & Cap. 159K rr. 2(1)(a), 3(1)",
            }

        # limited_practice
        pm_consent = req_bool(arguments, "has_pupil_master_consent", default=True)
        window_active = (completed_pup >= lim_min) and (completed_pup < req_full_pup)
        ready_full = completed_pup >= req_full_pup
        eligible = admitted and window_active and pm_consent and fin_ok and no_disq
        return {
            "rule_id": RULE_ID,
            "mode": "practising_certificate",
            "certificate_type": cert_type,
            "regime_applied": "cap159_s30_s31_2_limited_practice",
            "application_date": app_date.isoformat(),
            "certificate_expiry_date": expiry_date,
            "application_form": app_form,
            "certificate_form": cert_form,
            "required_full_pupillage_months": req_full_pup,
            "limited_practice_min_pupillage_months": lim_min,
            "limited_practice_window_active": window_active,
            "ready_for_full_practice_instead": ready_full,
            "ale_required_points": ale_req,
            "ale_required_at_this_stage": False,
            "ale_points_remaining": ale_rem,
            "ale_satisfied": ale_met,
            "pii_exempt_under_s31c_3": False,
            "direct_brief_opinion_only_s31c_5": False,
            "ns_s31_1ba_applies": False,
            "ns_cert_satisfied": True,
            "eligible": eligible,
            "verification_tier": TIER3,
            "lean_theorems": list(PC_THEOREMS),
            "statutory_citation": "Cap. 159 ss. 30(1),(3), 31(1)(d)-(f), 31(2), Cap. 159AB ss. 4(2), 7(1), Cap. 159AC ss. 9-10, 16 & Cap. 159K rr. 2(1)(b), 3(2)",
        }

    if cert_type == "ad_hoc_case":
        pii_paid = req_bool(arguments, "pii_master_policy_paid_or_exempt", default=True)
        ns_case = req_bool(arguments, "case_concerns_national_security", default=False)
        ce_cert_eff = req_bool(arguments, "ce_art47_certificate_in_effect", default=False)
        ns_applies = (app_date.isoformat() >= ns_cutoff) and ns_case
        ns_ok = (not ns_applies) or ce_cert_eff
        eligible = admitted and sub_paid and pii_paid and (not suspended) and (not on_sol_roll) and ns_ok
        return {
            "rule_id": RULE_ID,
            "mode": "practising_certificate",
            "certificate_type": cert_type,
            "regime_applied": "cap159_s30_s31_1ba_ad_hoc_ns" if ns_applies else "cap159_s30_s27_4_ad_hoc",
            "application_date": app_date.isoformat(),
            "certificate_expiry_date": expiry_date,
            "application_form": app_form,
            "certificate_form": cert_form,
            "required_full_pupillage_months": None,
            "limited_practice_min_pupillage_months": None,
            "limited_practice_window_active": False,
            "ready_for_full_practice_instead": False,
            "ale_required_points": None,
            "ale_required_at_this_stage": False,
            "ale_points_remaining": None,
            "ale_satisfied": None,
            "pii_exempt_under_s31c_3": False,
            "direct_brief_opinion_only_s31c_5": False,
            "ns_s31_1ba_applies": ns_applies,
            "ns_cert_satisfied": ns_ok,
            "eligible": eligible,
            "verification_tier": TIER3,
            "lean_theorems": list(PC_THEOREMS),
            "statutory_citation": "Cap. 159 ss. 27(4), 30(1),(3),(3A), 31(1)(ba),(d)-(e) (Ord. No. 7 of 2023 eff. 2023-05-12) & Cap. 159K rr. 2(1)(c), 3(3)",
        }

    # employed_barrister (Cap. 159 s. 31C)
    prev_pc = req_bool(arguments, "previously_held_s30_pc", default=False)
    comp_pup = req_bool(arguments, "completed_approved_pupillage", default=False)
    emp_m = req_int(arguments, "employed_barrister_hk_months", default=0, min_val=0, max_val=600)
    min_emp_m = int(pc["employed_barrister_min_hk_months"])
    pathway_met = prev_pc or comp_pup or (emp_m >= min_emp_m)
    eligible = admitted and pathway_met and sub_paid and (not suspended) and (not on_sol_roll)
    return {
        "rule_id": RULE_ID,
        "mode": "practising_certificate",
        "certificate_type": cert_type,
        "regime_applied": "cap159_s31c_employed_barrister",
        "application_date": app_date.isoformat(),
        "certificate_expiry_date": expiry_date,
        "application_form": app_form,
        "certificate_form": cert_form,
        "required_full_pupillage_months": None,
        "limited_practice_min_pupillage_months": None,
        "limited_practice_window_active": False,
        "ready_for_full_practice_instead": False,
        "ale_required_points": None,
        "ale_required_at_this_stage": False,
        "ale_points_remaining": None,
        "ale_satisfied": None,
        "pii_exempt_under_s31c_3": True,
        "direct_brief_opinion_only_s31c_5": eligible,
        "ns_s31_1ba_applies": False,
        "ns_cert_satisfied": True,
        "eligible": eligible,
        "verification_tier": TIER3,
        "lean_theorems": list(PC_THEOREMS),
        "statutory_citation": "Cap. 159 ss. 30(1),(3)(a), 31C(1)-(5) (exempt from s. 30(3)(b) PII) & Cap. 159K rr. 2(1A), 3(4)",
    }


def _eval_senior_counsel(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    sc = facts["senior_counsel"]

    kind = req_enum(arguments, "appointment_kind", SC_APPOINTMENT_KINDS, default="substantive_sc")
    _check_allowed(arguments, _SC_KIND_ALLOWED[kind], f"senior_counsel/{kind}")

    app_date = _strict_date(
        arguments.get("appointment_date"),
        "appointment_date",
        str(cutoffs["s31a_baseline_from"]),
        str(cutoffs["last_allowed_date"]),
    )
    cat = req_enum(arguments, "applicant_category", SC_APPLICANT_CATEGORIES)
    ord24_cutoff = str(cutoffs["s31a_legal_officer_sc_effective"])
    ord24_in_force = app_date.isoformat() >= ord24_cutoff
    min_months = int(sc["min_aggregate_standing_months"])
    min_years = int(sc["min_aggregate_standing_years"])

    if kind == "honorary_sc":
        office = req_enum(arguments, "honorary_qualifying_office", HONORARY_SC_OFFICES)
        dist = req_bool(arguments, "distinguished_service_satisfied", default=True)
        cat_ok = cat == "barrister"
        eligible = cat_ok and (office != "none") and dist
        return {
            "rule_id": RULE_ID,
            "mode": "senior_counsel",
            "appointment_kind": kind,
            "regime_applied": "cap159_s31a_4_honorary_sc_barrister_only",
            "appointment_date": app_date.isoformat(),
            "applicant_category": cat,
            "ord24_2021_effective_date": ord24_cutoff,
            "ord24_2021_in_force": ord24_in_force,
            "category_eligible": cat_ok,
            "min_aggregate_standing_years": min_years,
            "min_aggregate_standing_months": min_months,
            "aggregate_qualifying_months": None,
            "ten_year_standing_met": None,
            "title_restricted_to_legal_officer_tenure_s31a_3a": False,
            "conveys_court_precedence_and_advocacy_status": False,
            "eligible": eligible,
            "verification_tier": TIER3,
            "lean_theorems": list(SENIOR_COUNSEL_THEOREMS),
            "statutory_citation": "Cap. 159 s. 31A(4)-(5) (Honorary SC restricted to barristers; confers no right of audience or court precedence)",
        }

    bar_m = req_int(arguments, "hk_bar_practice_months", default=0, min_val=0, max_val=720)
    lo_m = req_int(arguments, "cap87_legal_officer_advocate_months", default=0, min_val=0, max_val=720)
    active = _require_bool_present(arguments, "currently_practising_hk_bar_or_legal_officer_advocate")
    cj_ok = req_bool(arguments, "cj_ability_standing_knowledge_satisfied", default=True)

    if cat == "barrister":
        cat_ok = True
    elif cat == "non_barrister_cap87_legal_officer":
        cat_ok = ord24_in_force
    else:
        cat_ok = False

    agg_m = bar_m + lo_m
    ten_yr_met = agg_m >= min_months
    eligible = cat_ok and ten_yr_met and active and cj_ok
    title_restricted = eligible and (cat == "non_barrister_cap87_legal_officer")
    regime = (
        "cap159_s31a_post_2021_09_03_ord24"
        if ord24_in_force
        else "cap159_s31a_pre_2021_09_03_barrister_only"
    )
    return {
        "rule_id": RULE_ID,
        "mode": "senior_counsel",
        "appointment_kind": kind,
        "regime_applied": regime,
        "appointment_date": app_date.isoformat(),
        "applicant_category": cat,
        "ord24_2021_effective_date": ord24_cutoff,
        "ord24_2021_in_force": ord24_in_force,
        "category_eligible": cat_ok,
        "min_aggregate_standing_years": min_years,
        "min_aggregate_standing_months": min_months,
        "aggregate_qualifying_months": agg_m,
        "ten_year_standing_met": ten_yr_met,
        "title_restricted_to_legal_officer_tenure_s31a_3a": title_restricted,
        "conveys_court_precedence_and_advocacy_status": eligible,
        "eligible": eligible,
        "verification_tier": TIER3,
        "lean_theorems": list(SENIOR_COUNSEL_THEOREMS),
        "statutory_citation": (
            "Cap. 159 s. 31A(1)-(3A),(6) (as amended by Legal Practitioners (Amendment) Ordinance 2021, "
            "Ord. No. 24 of 2021 s. 3, eff. 2021-09-03) & Cap. 87 s. 2"
            if ord24_in_force
            else "Cap. 159 s. 31A(1)-(3) (pre-2021-09-03 barrister-only regime; Ord. No. 94 of 1997 s. 7)"
        ),
    }


def handle_hk_cap159_barristers_pupillage_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be an object.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    mode = req_enum(arguments, "mode", MODES)

    statute_facts = load_fact_json(FACT_FILE_STATUTE)
    if mode == "admission_eligibility":
        res = _eval_admission_eligibility(arguments, statute_facts)
        provenance = [fact_pin_for(FACT_FILE_STATUTE)]
    elif mode == "pupillage_compliance":
        hkba_facts = load_fact_json(FACT_FILE_HKBA)
        res = _eval_pupillage_compliance(arguments, statute_facts, hkba_facts)
        provenance = [fact_pin_for(FACT_FILE_STATUTE), fact_pin_for(FACT_FILE_HKBA)]
    elif mode == "practising_certificate":
        res = _eval_practising_certificate(arguments, statute_facts)
        provenance = [fact_pin_for(FACT_FILE_STATUTE)]
    else:
        res = _eval_senior_counsel(arguments, statute_facts)
        provenance = [fact_pin_for(FACT_FILE_STATUTE)]

    return {
        "ok": True,
        **res,
        "fact_provenance": provenance,
    }


HANDLERS = {TOOL_NAME: handle_hk_cap159_barristers_pupillage_eval}
