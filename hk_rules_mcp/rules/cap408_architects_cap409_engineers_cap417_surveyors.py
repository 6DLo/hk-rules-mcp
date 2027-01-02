"""Clean-room Cap. 408 (ARB), Cap. 409 (ERB) & Cap. 417 (SRB) built-environment professions evaluator.

Covers four disjoint statutory modes across Hong Kong's three built-environment registration ordinances:
- Architects Registration Ordinance (Cap. 408; commenced 1990-05-04; +1 section shift from s. 3 Application)
- Engineers Registration Ordinance (Cap. 409; commenced 1990-05-04; discipline-specific registration)
- Surveyors Registration Ordinance (Cap. 417; commenced 1991-07-19; division-specific registration)

Modes:
1. `registration_eligibility` — Cap. 408 s. 13 / Cap. 409 s. 12 / Cap. 417 s. 12 six cumulative
   statutory criteria, 12m relevant Hong Kong experience, 2-year absence bar overriding ordinary
   residence (408 s. 20(2) / 409,417 s. 19(2)), non-binding Registration Committee review for
   non-Institute pathways (408 s. 17 / 409,417 s. 16), branch gate for Cap. 409/417 only, and
   disclosure shield (408 s. 21(2) / 409,417 s. 20(2)).
2. `renewal_lapse_and_removal` — 12m registration validity, [expiry - 3m, expiry - 28d] renewal
   window, automatic deemed removal from register on expiry, non-curative extension under 408 s. 16(7)
   / 409,417 s. 15(7), > 6m leaving-HK notice, 28d particulars change notice (zero fee), and 28d
   prepaid registered-post pre-removal notice with remedy bar and zero fee refund (Cap. 1 s. 71(1)(b)).
3. `disciplinary_inquiry_and_appeal` — >= 3 inquiry committee members, >= 28d hearing notice,
   independent review committee, zero statutory monetary fine ceiling, <= 24m suspended order cap,
   Ord. No. 33 of 1997 (eff. 1997-05-02) costs order on unjust-and-inequitable finding (civil debt;
   Ord. No. 25 of 2008 eff. 2008-07-11 District Court O. 62 taxation scale), mandatory newspaper
   publication for (a)-(e) only (excluding oral admonition (f) and costs (g)), 3-month Court of Appeal
   appeal window and removal stay, and post-2005-07-08 (Ord. No. 10 of 2005) 28-day CFA leave finality.
4. `title_and_criminal_offence` — Cap. 408 ss. 3, 30, 31 vs Cap. 409/417 ss. 20(1)(e), 29, 30
   protected-title asymmetries, corporate supervision gates, and Level 5 (HK$50,000) fine + 12m
   imprisonment criminal maximums (Cap. 221 Sch. 8).
"""

from __future__ import annotations

import calendar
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
TOOL_NAME = "hk_cap408_built_env_professions_eval"
RULE_ID = "public_gates.cap408.built_env_professions"
FACT_FILE = "facts/cap408_architects_cap409_engineers_cap417_surveyors.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
VERIFICATION_TIER_PROVED = "tier3_lean4_proved"
VERIFICATION_TIER_STEP_DOWN = "tier1_official_vectors"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap408_cap409_commencement": "1990-05-04",
    "cap417_commencement": "1991-07-19",
    "cap408_409_417_ord33_1997_costs_appeal": "1997-05-02",
    "cap408_409_417_ord10_2005_cfa_finality": "2005-07-08",
    "cap408_409_417_ord25_2008_costs_scale": "2008-07-11",
    "cap408_409_417_ord18_2016_judiciary_5day": "2017-01-03",
}

MODES: tuple[str, ...] = (
    "registration_eligibility",
    "renewal_lapse_and_removal",
    "disciplinary_inquiry_and_appeal",
    "title_and_criminal_offence",
)

ORDINANCES: tuple[str, ...] = (
    "cap408_arb",
    "cap409_erb",
    "cap417_srb",
)

QUALIFICATION_PATHWAYS: tuple[str, ...] = (
    "hk_institute_member",
    "accepted_equivalent_body",
    "accepted_exam_training_experience",
    "unqualified",
)

ACTION_KINDS: tuple[str, ...] = (
    "disciplinary_order",
    "refusal_of_registration",
    "refusal_of_renewal",
)

DISCIPLINARY_ORDER_TYPES: tuple[str, ...] = (
    "remove_permanent",
    "remove_fixed_period",
    "written_reprimand",
    "suspended_order",
    "reapplication_bar",
    "oral_admonition",
    "costs_order",
    "monetary_fine",
)

PUBLISHABLE_ORDER_TYPES: frozenset[str] = frozenset(
    {
        "remove_permanent",
        "remove_fixed_period",
        "written_reprimand",
        "suspended_order",
        "reapplication_bar",
    }
)

OFFENCE_CONDUCTS: tuple[str, ...] = (
    "use_bare_generic_title",
    "use_registered_title_or_initials",
    "use_registered_title_missing_or_wrong_branch",
    "firm_or_company_title_use",
    "advertising_as_registered",
    "fraudulent_or_false_registration",
    "falsification_or_impersonation",
    "false_hk_ordinary_residence_claim",
    "inquiry_witness_default_or_refusal",
)

_ALLOWED_KEYS_BY_MODE: dict[str, frozenset[str]] = {
    "registration_eligibility": frozenset(
        {
            "mode",
            "ordinance",
            "application_date",
            "qualification_pathway",
            "hk_relevant_experience_months",
            "ordinarily_resident_hk",
            "continuous_absence_from_hk_months",
            "precluded_by_inquiry_or_disciplinary_order",
            "written_competence_declaration_signed",
            "fit_and_proper",
            "disrepute_conviction_with_imprisonment",
            "prior_professional_misconduct_or_neglect",
            "disclosed_adverse_history_in_application",
            "discipline_or_division_specified",
        }
    ),
    "renewal_lapse_and_removal": frozenset(
        {
            "mode",
            "ordinance",
            "registration_start_date",
            "evaluation_date",
            "renewal_application_date",
            "renewal_fee_paid",
            "extension_granted_by_board",
            "continuous_absence_from_hk_months",
            "particulars_change_date",
            "particulars_notified_date",
            "removal_notice_posted_date",
            "defect_remedied_before_removal",
            "severe_weather_dates",
        }
    ),
    "disciplinary_inquiry_and_appeal": frozenset(
        {
            "mode",
            "ordinance",
            "action_kind",
            "order_type",
            "notice_or_service_date",
            "hearing_notice_date",
            "hearing_date",
            "inquiry_committee_size",
            "review_committee_overlaps_inquiry",
            "suspension_period_months",
            "unjust_and_inequitable_finding",
            "appeal_notice_date",
            "ca_judgment_date",
            "cfa_leave_application_date",
            "cfa_leave_extension_days",
            "severe_weather_dates",
        }
    ),
    "title_and_criminal_offence": frozenset(
        {
            "mode",
            "ordinance",
            "conduct_date",
            "offence_conduct",
            "currently_on_register",
            "registered_in_claimed_branch",
            "qualifying_branch_included_in_title",
            "related_to_buildings_design_construction_fitting_out",
            "overseas_institute_member_non_misleading",
            "is_multidisciplinary_practice",
            "supervised_at_each_place_of_business",
            "full_time_control_and_management",
            "supervisor_acts_concurrently_unrelated_entity",
            "has_reasonable_or_lawful_excuse",
        }
    ),
}

_REQUIRED_KEYS_BY_MODE: dict[str, tuple[str, ...]] = {
    "registration_eligibility": (
        "ordinance",
        "application_date",
        "qualification_pathway",
        "hk_relevant_experience_months",
        "ordinarily_resident_hk",
        "written_competence_declaration_signed",
        "fit_and_proper",
    ),
    "renewal_lapse_and_removal": (
        "ordinance",
        "registration_start_date",
        "evaluation_date",
    ),
    "disciplinary_inquiry_and_appeal": (
        "ordinance",
        "action_kind",
        "notice_or_service_date",
    ),
    "title_and_criminal_offence": (
        "ordinance",
        "conduct_date",
        "offence_conduct",
        "currently_on_register",
    ),
}

MODE1_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap408.BuiltEnvProfessions.cap408_sections_shift_plus_one_over_409_and_417",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_pre_commencement_always_ineligible",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_hk_experience_below_12m_ineligible",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_two_year_absence_overrides_ordinary_residence",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_committee_required_iff_non_institute_pathway_and_nonbinding",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.reg_cap409_cap417_require_branch_cap408_does_not",
)

MODE2_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_expiry_is_12m_and_latest_is_28d_before",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_no_pre_expiry_application_deemed_off_register",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_late_pre_expiry_lapses_unless_extended_and_paid",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_extension_never_cures_other_ordinance_offence",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.leaving_hk_notice_strictly_over_6m_and_removal_bar_at_24m",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.removal_remedy_always_blocks_and_no_fee_refund",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.renewal_holiday_coverage_stepdown_honesty",
)

MODE3_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap408.BuiltEnvProfessions.disciplinary_zero_statutory_fine_always",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.disciplinary_inquiry_requires_28d_notice_3_members_and_independent_review",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.disciplinary_suspension_capped_at_24m_and_costs_requires_1997_and_unjust_finding",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.disciplinary_publication_excludes_oral_admonition_and_costs",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.appeal_window_is_3_months_and_jurisdiction_bar_iff_timely",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.cfa_further_appeal_available_iff_post_2005_and_28d_specified_period",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.appeal_post_2017_saturday_rolls_court_office_and_coverage_stepdown",
)

MODE4_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap408.BuiltEnvProfessions.offence_pre_commencement_zero_penalty",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.offence_criminal_penalty_always_level5_and_12m",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.cap408_bare_architect_protected_cap409_417_bare_generic_not_restricted",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.cap408_non_building_and_overseas_exemptions_prevent_title_offence",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.cap408_carveouts_never_exempt_registered_titles_or_advertising",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.corporate_supervision_conjunctive_and_multidisciplinary_requires_full_time_control",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.cap409_417_wrong_or_missing_branch_triggers_restraint_and_disciplinary_risk",
    "HKRules.Rules.Cap408.BuiltEnvProfessions.witness_reasonable_excuse_defeats_criminal_liability_only",
)

_ISO_STRICT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_ROLLOVER_FUEL = 366

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL_NAME,
        "description": (
            "Evaluates Hong Kong Cap. 408 (Architects Registration Board), Cap. 409 (Engineers Registration "
            "Board), and Cap. 417 (Surveyors Registration Board) registration eligibility (12m HK experience, "
            "2-year absence bar, branch gate), 12m validity / [expiry-3m, expiry-28d] renewal / lapse / "
            "28d particulars & pre-removal notices, disciplinary inquiries (28d hearing notice, zero statutory "
            "monetary fine, <=24m suspension, 1997 costs gate, 3-month Court of Appeal window & 2005 28d CFA "
            "leave finality), and protected-title / Level 5 HK$50k + 1y criminal offences."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "ordinance"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Disjoint statutory evaluation mode.",
                },
                "ordinance": {
                    "type": "string",
                    "enum": list(ORDINANCES),
                    "description": "cap408_arb (Cap. 408, +1 section shift), cap409_erb (Cap. 409), or cap417_srb (Cap. 417).",
                },
                # Mode 1
                "application_date": {"type": "string", "description": "ISO date YYYY-MM-DD (Mode 1)."},
                "qualification_pathway": {
                    "type": "string",
                    "enum": list(QUALIFICATION_PATHWAYS),
                    "description": "Qualification pathway under Cap. 408 s. 13(1)(a) / Cap. 409,417 s. 12(1)(a).",
                },
                "hk_relevant_experience_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 1200,
                    "description": "Relevant professional experience in Hong Kong before application (months; min 12).",
                },
                "ordinarily_resident_hk": {"type": "boolean", "description": "Applicant ordinarily resident in HK."},
                "continuous_absence_from_hk_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 1200,
                    "description": "Continuous absence from HK in months (>6m notice; >=24m non-ordinary-residence bar).",
                },
                "precluded_by_inquiry_or_disciplinary_order": {
                    "type": "boolean",
                    "description": "Subject of inquiry committee or Part IV disciplinary order precluding registration.",
                },
                "written_competence_declaration_signed": {
                    "type": "boolean",
                    "description": "Signed written declaration of competence to practise.",
                },
                "fit_and_proper": {"type": "boolean", "description": "Fit and proper person to be registered."},
                "disrepute_conviction_with_imprisonment": {
                    "type": "boolean",
                    "description": "Convicted anywhere of offence bringing profession into disrepute and sentenced to imprisonment.",
                },
                "prior_professional_misconduct_or_neglect": {
                    "type": "boolean",
                    "description": "Committed misconduct or neglect in a professional respect.",
                },
                "disclosed_adverse_history_in_application": {
                    "type": "boolean",
                    "description": "Disclosed adverse history on application (Cap. 408 s. 21(2) / Cap. 409,417 s. 20(2)).",
                },
                "discipline_or_division_specified": {
                    "type": "boolean",
                    "description": "Recognized engineering discipline (Cap. 409) or surveying division (Cap. 417) specified.",
                },
                # Mode 2
                "registration_start_date": {"type": "string", "description": "ISO date YYYY-MM-DD (Mode 2)."},
                "evaluation_date": {"type": "string", "description": "ISO date YYYY-MM-DD (Mode 2)."},
                "renewal_application_date": {"type": "string", "description": "Optional ISO date YYYY-MM-DD (Mode 2)."},
                "renewal_fee_paid": {"type": "boolean", "description": "Renewal fee paid on application (default true)."},
                "extension_granted_by_board": {
                    "type": "boolean",
                    "description": "Whether Board granted extension of time with fee (default false).",
                },
                "particulars_change_date": {
                    "type": "string",
                    "description": "Optional ISO date of change in registered particulars (28d notice under 408 s. 12(3) / 409,417 s. 11(3)).",
                },
                "particulars_notified_date": {
                    "type": "string",
                    "description": "Optional ISO date change of particulars was notified to Registrar.",
                },
                "removal_notice_posted_date": {
                    "type": "string",
                    "description": "Optional ISO date prepaid registered-post intention-to-remove notice was posted (28d wait).",
                },
                "defect_remedied_before_removal": {
                    "type": "boolean",
                    "description": "Whether registrant remedied the removal ground before Registrar acts (default false).",
                },
                # Mode 3
                "action_kind": {
                    "type": "string",
                    "enum": list(ACTION_KINDS),
                    "description": "Disciplinary order or registration/renewal refusal subject to Court of Appeal appeal.",
                },
                "order_type": {
                    "type": "string",
                    "enum": list(DISCIPLINARY_ORDER_TYPES),
                    "description": "Required for disciplinary_order; monetary_fine is statutorily unauthorized (ceiling 0).",
                },
                "notice_or_service_date": {
                    "type": "string",
                    "description": "ISO date of written refusal notice or service of disciplinary order (starts 3-month appeal clock).",
                },
                "hearing_notice_date": {"type": "string", "description": "Optional ISO date hearing notice was given (Mode 3)."},
                "hearing_date": {"type": "string", "description": "Optional ISO date inquiry hearing commenced (>=28d after notice)."},
                "inquiry_committee_size": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 50,
                    "description": "Number of inquiry committee members (min 3; default 3).",
                },
                "review_committee_overlaps_inquiry": {
                    "type": "boolean",
                    "description": "Whether any inquiry committee member sits on the review committee (prohibited; default false).",
                },
                "suspension_period_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 120,
                    "description": "Suspension period in months for suspended_order (must be 1..24).",
                },
                "unjust_and_inequitable_finding": {
                    "type": "boolean",
                    "description": "Mandatory statutory finding for (1)(g) costs order (default false).",
                },
                "appeal_notice_date": {"type": "string", "description": "Optional ISO date notice of appeal given to Court of Appeal."},
                "ca_judgment_date": {"type": "string", "description": "Optional ISO date of Court of Appeal judgment (starts 28d CFA leave clock post-2005-07-08)."},
                "cfa_leave_application_date": {"type": "string", "description": "Optional ISO date of CFA leave application."},
                "cfa_leave_extension_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 3650,
                    "description": "Court-granted extension days on 28-day CFA leave specified period (default 0).",
                },
                # Mode 4
                "conduct_date": {"type": "string", "description": "ISO date YYYY-MM-DD of alleged conduct (Mode 4)."},
                "offence_conduct": {
                    "type": "string",
                    "enum": list(OFFENCE_CONDUCTS),
                    "description": "Title use or statutory offence category under Cap. 408 ss. 30-31 / Cap. 409,417 ss. 29-30.",
                },
                "currently_on_register": {"type": "boolean", "description": "Whether person's name is currently on the register."},
                "registered_in_claimed_branch": {
                    "type": "boolean",
                    "description": "Registered in the claimed engineering discipline (Cap. 409) or surveying division (Cap. 417).",
                },
                "qualifying_branch_included_in_title": {
                    "type": "boolean",
                    "description": "Qualifying discipline/division included in R.P.E./R.P.S. description (s. 29(2)).",
                },
                "related_to_buildings_design_construction_fitting_out": {
                    "type": "boolean",
                    "description": "Cap. 408 s. 3 & s. 30(3)(a): whether architectural activity relates to buildings (default true).",
                },
                "overseas_institute_member_non_misleading": {
                    "type": "boolean",
                    "description": "Cap. 408 s. 30(3)(b) & s. 31(2): overseas body description without implying HK registration (default false).",
                },
                "is_multidisciplinary_practice": {
                    "type": "boolean",
                    "description": "Multidisciplinary practice under Cap. 408 s. 30(4)(b) / Cap. 409,417 s. 29(4)(b) (requires full_time_control_and_management).",
                },
                "supervised_at_each_place_of_business": {
                    "type": "boolean",
                    "description": "Cap. 408 s. 30(4)(a) / Cap. 409,417 s. 29(4)(a): supervised at each place of business by a registered professional.",
                },
                "full_time_control_and_management": {
                    "type": "boolean",
                    "description": "Cap. 408 s. 30(4)(b) / Cap. 409,417 s. 29(4)(b): relevant practice under full-time control and management of a registered professional (required when is_multidisciplinary_practice is true).",
                },
                "supervisor_acts_concurrently_unrelated_entity": {
                    "type": "boolean",
                    "description": "Whether supervising registrant acts concurrently for an unrelated firm/company.",
                },
                "has_reasonable_or_lawful_excuse": {
                    "type": "boolean",
                    "description": "Statutory defence applicable only to inquiry witness default/refusal (a)-(b).",
                },
                # Shared rollover
                "severe_weather_dates": {
                    "type": "array",
                    "maxItems": 62,
                    "items": {"type": "string"},
                    "description": "Optional list of HK gale (T8+) or black rainstorm ISO dates for Cap. 1 s. 71(1)(b) rollover.",
                },
            },
        },
    }
]


def _reject_explicit_nulls(arguments: dict[str, Any]) -> None:
    null_keys = [k for k, v in arguments.items() if v is None]
    if null_keys:
        raise ValueError(f"Explicit null value(s) not allowed for: {', '.join(sorted(null_keys))}.")


def _req_canonical_iso_date(raw: Any, field: str, min_year: int, max_year: int) -> dt.date:
    if not isinstance(raw, str) or not _ISO_STRICT_RE.match(raw):
        raise ValueError(f"{field} must be a strict YYYY-MM-DD ISO date without surrounding whitespace.")
    d = req_iso_date(raw, field)
    if d.year < min_year or d.year > max_year:
        raise ValueError(f"{field} year must be between {min_year} and {max_year}.")
    return d


def _parse_weather_dates(arguments: dict[str, Any], max_items: int, min_year: int, max_year: int) -> set[str]:
    if "severe_weather_dates" not in arguments:
        return set()
    raw = arguments["severe_weather_dates"]
    if not isinstance(raw, list):
        raise ValueError("severe_weather_dates must be a list of ISO dates.")
    if len(raw) > max_items:
        raise ValueError(f"severe_weather_dates cannot exceed {max_items} items.")
    out: set[str] = set()
    for idx, item in enumerate(raw):
        d = _req_canonical_iso_date(item, f"severe_weather_dates[{idx}]", min_year, max_year)
        out.add(d.isoformat())
    return out


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total_m = d.year * 12 + (d.month - 1) + months
    ny = total_m // 12
    nm = total_m % 12 + 1
    max_day = calendar.monthrange(ny, nm)[1]
    return dt.date(ny, nm, min(d.day, max_day))


def _sub_months_clamped(d: dt.date, months: int) -> dt.date:
    total_m = d.year * 12 + (d.month - 1) - months
    ny = total_m // 12
    nm = total_m % 12 + 1
    max_day = calendar.monthrange(ny, nm)[1]
    return dt.date(ny, nm, min(d.day, max_day))


def _rollover_open_day(raw_date: dt.date, holidays: dict[str, str], weather: set[str]) -> dt.date:
    cur = raw_date
    for _ in range(_ROLLOVER_FUEL):
        iso = cur.isoformat()
        if cur.weekday() == 6 or iso in holidays or iso in weather:
            cur = cur + dt.timedelta(days=1)
        else:
            return cur
    return raw_date


def _rollover_court_open_day(
    raw_date: dt.date,
    holidays: dict[str, str],
    weather: set[str],
    judiciary_5day_cutoff: dt.date,
) -> dt.date:
    """High Court / CFA Registry rollover (Cap. 4A O. 3 r. 4; Cap. 1 s. 71(1A) & (2); Ord. No. 18 of 2016)."""
    cur = raw_date
    for _ in range(_ROLLOVER_FUEL):
        iso = cur.isoformat()
        sat_closed = (cur >= judiciary_5day_cutoff) and (cur.weekday() == 5)
        if sat_closed or cur.weekday() == 6 or iso in holidays or iso in weather:
            cur = cur + dt.timedelta(days=1)
        else:
            return cur
    return raw_date


def _commencement_date_for(ordinance: str, cutoffs: dict[str, str]) -> dt.date:
    if ordinance == "cap417_srb":
        return dt.date.fromisoformat(cutoffs["cap417_commencement"])
    return dt.date.fromisoformat(cutoffs["cap408_cap409_commencement"])


def _offence_sub(ordinance: str, para: str) -> str:
    if ordinance == "cap408_arb":
        return f"Cap. 408 s. 31(1)({para})"
    if ordinance == "cap409_erb":
        return f"Cap. 409 s. 30({para})"
    return f"Cap. 417 s. 30({para})"


def _eval_mode1(arguments: dict[str, Any], facts: dict[str, Any], ordinance: str) -> dict[str, Any]:
    limits = facts["limits"]
    thr = facts["shared_thresholds"]
    ord_cfg = facts["ordinances"][ordinance]
    secs = ord_cfg["sections"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    app_date = _req_canonical_iso_date(arguments.get("application_date"), "application_date", min_year, max_year)
    pathway = req_enum(arguments, "qualification_pathway", QUALIFICATION_PATHWAYS)
    hk_exp = req_int(arguments, "hk_relevant_experience_months", min_val=0, max_val=limits["max_experience_months"])
    ord_res = req_bool(arguments, "ordinarily_resident_hk", default=False)
    abs_m = req_int(arguments, "continuous_absence_from_hk_months", default=0, min_val=0, max_val=limits["max_absence_months"])
    precluded = req_bool(arguments, "precluded_by_inquiry_or_disciplinary_order", default=False)
    comp_decl = req_bool(arguments, "written_competence_declaration_signed", default=False)
    fit_proper = req_bool(arguments, "fit_and_proper", default=False)
    conv_impr = req_bool(arguments, "disrepute_conviction_with_imprisonment", default=False)
    prior_misc = req_bool(arguments, "prior_professional_misconduct_or_neglect", default=False)
    disclosed = req_bool(arguments, "disclosed_adverse_history_in_application", default=False)
    branch_spec = req_bool(arguments, "discipline_or_division_specified", default=True)

    comm_date = _commencement_date_for(ordinance, facts["cutoffs"])
    in_force = app_date >= comm_date
    qual_met = pathway != "unqualified"
    comm_req = pathway in ("accepted_equivalent_body", "accepted_exam_training_experience")
    exp_min: int = thr["hk_experience_min_months"]
    exp_met = hk_exp >= exp_min
    exp_short = (exp_min - hk_exp) if hk_exp < exp_min else 0
    two_yr_bar = abs_m >= thr["non_ordinary_residence_absence_months"]
    eff_res = ord_res and (not two_yr_bar)
    branch_app: bool = ord_cfg["requires_branch"]
    branch_met = branch_spec if branch_app else True
    min_criteria = (
        in_force
        and qual_met
        and exp_met
        and eff_res
        and (not precluded)
        and comp_decl
        and fit_proper
        and branch_met
    )
    disc_ground = conv_impr or prior_misc
    shield = in_force and disc_ground and disclosed
    appeal_months = thr["appeal_window_months"] if in_force else 0

    refs = [
        secs["qualifications"],
        secs["acceptance_refusal"],
        secs["registration_committee"],
        f"{secs['removal']}(2)",
        f"{secs['disciplinary_offences']}(2)",
        f"{secs['appeal']}(7)(a)",
    ]

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "registration_eligibility",
        "ordinance": ordinance,
        "cap": ord_cfg["cap"],
        "application_date": app_date.isoformat(),
        "ordinance_in_force": in_force,
        "section_shift_over_cap409_cap417": ord_cfg["section_shift"],
        "registration_section": secs["qualifications"],
        "acceptance_refusal_section": secs["acceptance_refusal"],
        "registration_committee_section": secs["registration_committee"],
        "qualification_pathway": pathway,
        "qualification_met": qual_met,
        "registration_committee_review_required": comm_req,
        "board_bound_by_committee_recommendation": False,
        "hk_experience_min_months": exp_min,
        "hk_relevant_experience_months": hk_exp,
        "hk_experience_met": exp_met,
        "hk_experience_months_short": exp_short,
        "ordinarily_resident_hk": ord_res,
        "continuous_absence_from_hk_months": abs_m,
        "two_year_absence_bar_triggered": two_yr_bar,
        "ordinary_residence_effective": eff_res,
        "precluded_by_inquiry_or_disciplinary_order": precluded,
        "written_competence_declaration_signed": comp_decl,
        "fit_and_proper": fit_proper,
        "discipline_or_division_requirement_applicable": branch_app,
        "discipline_or_division_met": branch_met,
        "statutory_minimum_criteria_met": min_criteria,
        "discretionary_refusal_ground_present": disc_ground,
        "disclosure_shield_available": shield,
        "eligible_for_registration": min_criteria,
        "reasons_required_if_rejected": in_force,
        "refusal_appeal_window_months": appeal_months,
        "section_references": refs,
        "verification_tier": VERIFICATION_TIER_PROVED,
        "lean_theorems": list(MODE1_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_mode2(arguments: dict[str, Any], facts: dict[str, Any], ordinance: str) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    limits = facts["limits"]
    thr = facts["shared_thresholds"]
    ord_cfg = facts["ordinances"][ordinance]
    secs = ord_cfg["sections"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    reg_start = _req_canonical_iso_date(arguments.get("registration_start_date"), "registration_start_date", min_year, max_year)
    eval_date = _req_canonical_iso_date(arguments.get("evaluation_date"), "evaluation_date", min_year, max_year)
    if eval_date < reg_start:
        raise ValueError("evaluation_date cannot precede registration_start_date.")

    app_date: dt.date | None = None
    if "renewal_application_date" in arguments:
        app_date = _req_canonical_iso_date(arguments.get("renewal_application_date"), "renewal_application_date", min_year, max_year)
        if app_date < reg_start:
            raise ValueError("renewal_application_date cannot precede registration_start_date.")

    fee_paid = req_bool(arguments, "renewal_fee_paid", default=True)
    ext_granted = req_bool(arguments, "extension_granted_by_board", default=False)
    abs_m = req_int(arguments, "continuous_absence_from_hk_months", default=0, min_val=0, max_val=limits["max_absence_months"])

    part_chg: dt.date | None = None
    if "particulars_change_date" in arguments:
        part_chg = _req_canonical_iso_date(arguments.get("particulars_change_date"), "particulars_change_date", min_year, max_year)
        if part_chg < reg_start:
            raise ValueError("particulars_change_date cannot precede registration_start_date.")
        if part_chg > eval_date:
            raise ValueError("particulars_change_date cannot exceed evaluation_date.")

    part_not: dt.date | None = None
    if "particulars_notified_date" in arguments:
        if part_chg is None:
            raise ValueError("particulars_notified_date requires particulars_change_date.")
        part_not = _req_canonical_iso_date(arguments.get("particulars_notified_date"), "particulars_notified_date", min_year, max_year)
        if part_not < part_chg:
            raise ValueError("particulars_notified_date cannot precede particulars_change_date.")

    rem_post: dt.date | None = None
    if "removal_notice_posted_date" in arguments:
        rem_post = _req_canonical_iso_date(arguments.get("removal_notice_posted_date"), "removal_notice_posted_date", min_year, max_year)
        if rem_post < reg_start:
            raise ValueError("removal_notice_posted_date cannot precede registration_start_date.")
        if rem_post > eval_date:
            raise ValueError("removal_notice_posted_date cannot exceed evaluation_date.")

    defect_remedied = req_bool(arguments, "defect_remedied_before_removal", default=False)
    weather = _parse_weather_dates(arguments, limits["max_weather_dates"], min_year, max_year)

    comm_date = _commencement_date_for(ordinance, facts["cutoffs"])
    in_force = reg_start >= comm_date
    validity_m: int = thr["registration_validity_months"]
    refs = [
        f"{secs['register']}(3)-(4)",
        secs["expiry_renewal"],
        secs["leaving_hk"],
        secs["removal"],
        "Cap. 1 s. 71(1)(a)-(b)",
    ]

    if not in_force:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "renewal_lapse_and_removal",
            "ordinance": ordinance,
            "cap": ord_cfg["cap"],
            "registration_start_date": reg_start.isoformat(),
            "evaluation_date": eval_date.isoformat(),
            "ordinance_in_force": False,
            "expiry_renewal_section": secs["expiry_renewal"],
            "leaving_hk_section": secs["leaving_hk"],
            "removal_section": secs["removal"],
            "register_section": secs["register"],
            "registration_validity_months": validity_m,
            "expiry_date": None,
            "renewal_window_earliest_date": None,
            "renewal_window_latest_date": None,
            "renewal_status": "ordinance_not_in_force",
            "renewal_timely": None,
            "deemed_not_on_register_from_expiry": False,
            "board_may_extend_time_with_fee": False,
            "other_ordinance_offence_cured_by_extension": False,
            "board_may_require_reapplication": False,
            "leaving_hk_notice_required": False,
            "two_year_absence_removal_ground": False,
            "amendment_fee_prohibited": False,
            "raw_particulars_deadline": None,
            "effective_particulars_deadline": None,
            "particulars_rollover_applied": False,
            "particulars_notified_timely": None,
            "particulars_days_remaining": 0,
            "particulars_days_late": 0,
            "raw_removal_notice_expiry": None,
            "effective_removal_notice_expiry": None,
            "removal_notice_rollover_applied": False,
            "earliest_lawful_removal_date": None,
            "removal_blocked_by_remedy": False,
            "removal_permitted_on_evaluation_date": False,
            "fee_refund_entitled": False,
            "section_references": refs,
            "verification_tier": VERIFICATION_TIER_PROVED,
            "lean_theorems": list(MODE2_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    exp_date = _add_months_clamped(reg_start, validity_m)
    earliest_date = _sub_months_clamped(exp_date, thr["renewal_window_earliest_months_prior"])
    latest_date = exp_date - dt.timedelta(days=thr["renewal_window_latest_days_prior"])

    if app_date is not None:
        if app_date < earliest_date:
            status = "too_early"
            timely: bool | None = False
            deemed_off = eval_date >= exp_date
            may_extend = False
        elif app_date <= latest_date:
            if fee_paid:
                status = "timely_in_window"
                timely = True
                deemed_off = False
                may_extend = False
            else:
                status = "fee_unpaid_incomplete"
                timely = False
                deemed_off = eval_date >= exp_date
                may_extend = eval_date > latest_date
        elif app_date < exp_date:
            if ext_granted and fee_paid:
                status = "late_before_expiry_extended_by_board"
                timely = False
                deemed_off = False
                may_extend = True
            else:
                status = "late_before_expiry_needs_extension"
                timely = False
                deemed_off = eval_date >= exp_date
                may_extend = True
        else:
            status = "post_expiry_lapsed"
            timely = False
            deemed_off = eval_date >= exp_date
            may_extend = True
    else:
        timely = None
        if eval_date >= exp_date:
            status = "lapsed_not_on_register"
            deemed_off = True
            may_extend = True
        elif eval_date > latest_date:
            status = "missed_28d_cutoff_pre_expiry"
            deemed_off = False
            may_extend = True
        elif eval_date >= earliest_date:
            status = "window_open"
            deemed_off = False
            may_extend = False
        else:
            status = "active_pre_window"
            deemed_off = False
            may_extend = False

    leaving_req = abs_m > thr["leaving_hk_notice_over_months"]
    two_yr_rem = abs_m >= thr["non_ordinary_residence_absence_months"]

    holidays = mcp_server.load_holidays()
    checked_years: set[int] = set()

    raw_part: dt.date | None = None
    eff_part: dt.date | None = None
    part_roll = False
    part_timely: bool | None = None
    part_rem = 0
    part_late = 0
    if part_chg is not None:
        raw_part = part_chg + dt.timedelta(days=thr["particulars_change_notice_days"])
        eff_part = _rollover_open_day(raw_part, holidays, weather)
        part_roll = eff_part > raw_part
        checked_years.update((raw_part.year, eff_part.year))
        if part_not is not None:
            delta_p = (eff_part - part_not).days
            part_timely = delta_p >= 0
            part_rem = delta_p if delta_p >= 0 else 0
            part_late = (-delta_p) if delta_p < 0 else 0

    raw_rem: dt.date | None = None
    eff_rem: dt.date | None = None
    rem_roll = False
    earliest_rem: dt.date | None = None
    rem_blocked = False
    rem_permitted = False
    if rem_post is not None:
        raw_rem = rem_post + dt.timedelta(days=thr["pre_removal_notice_days"])
        eff_rem = _rollover_open_day(raw_rem, holidays, weather)
        rem_roll = eff_rem > raw_rem
        earliest_rem = eff_rem + dt.timedelta(days=1)
        rem_blocked = defect_remedied
        rem_permitted = (eval_date >= earliest_rem) and (not defect_remedied)
        checked_years.update((raw_rem.year, eff_rem.year))

    provenance = [fact_pin_for(FACT_FILE)]
    if checked_years:
        provenance.append(fact_pin_for(HOLIDAY_FILE))

    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "renewal_lapse_and_removal",
        "ordinance": ordinance,
        "cap": ord_cfg["cap"],
        "registration_start_date": reg_start.isoformat(),
        "evaluation_date": eval_date.isoformat(),
        "ordinance_in_force": True,
        "expiry_renewal_section": secs["expiry_renewal"],
        "leaving_hk_section": secs["leaving_hk"],
        "removal_section": secs["removal"],
        "register_section": secs["register"],
        "registration_validity_months": validity_m,
        "expiry_date": exp_date.isoformat(),
        "renewal_window_earliest_date": earliest_date.isoformat(),
        "renewal_window_latest_date": latest_date.isoformat(),
        "renewal_status": status,
        "renewal_timely": timely,
        "deemed_not_on_register_from_expiry": deemed_off,
        "board_may_extend_time_with_fee": may_extend,
        "other_ordinance_offence_cured_by_extension": False,
        "board_may_require_reapplication": deemed_off,
        "leaving_hk_notice_required": leaving_req,
        "two_year_absence_removal_ground": two_yr_rem,
        "amendment_fee_prohibited": True,
        "raw_particulars_deadline": raw_part.isoformat() if raw_part else None,
        "effective_particulars_deadline": eff_part.isoformat() if eff_part else None,
        "particulars_rollover_applied": part_roll,
        "particulars_notified_timely": part_timely,
        "particulars_days_remaining": part_rem,
        "particulars_days_late": part_late,
        "raw_removal_notice_expiry": raw_rem.isoformat() if raw_rem else None,
        "effective_removal_notice_expiry": eff_rem.isoformat() if eff_rem else None,
        "removal_notice_rollover_applied": rem_roll,
        "earliest_lawful_removal_date": earliest_rem.isoformat() if earliest_rem else None,
        "removal_blocked_by_remedy": rem_blocked,
        "removal_permitted_on_evaluation_date": rem_permitted,
        "fee_refund_entitled": False,
        "section_references": refs,
        "verification_tier": VERIFICATION_TIER_PROVED,
        "lean_theorems": list(MODE2_THEOREMS),
        "fact_provenance": provenance,
    }
    if checked_years:
        mcp_server._apply_holiday_coverage_guard(
            receipt, tuple(sorted(checked_years)), mcp_server.load_holiday_coverage_years()
        )
        if receipt.get("holiday_coverage_complete") is False:
            receipt["verification_tier"] = VERIFICATION_TIER_STEP_DOWN
            receipt["lean_theorems"] = []
    return receipt


def _eval_mode3(arguments: dict[str, Any], facts: dict[str, Any], ordinance: str) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    limits = facts["limits"]
    thr = facts["shared_thresholds"]
    cutoffs = facts["cutoffs"]
    ord_cfg = facts["ordinances"][ordinance]
    secs = ord_cfg["sections"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    action_kind = req_enum(arguments, "action_kind", ACTION_KINDS)
    is_disc = action_kind == "disciplinary_order"

    order_type: str | None = None
    if "order_type" in arguments:
        order_type = req_enum(arguments, "order_type", DISCIPLINARY_ORDER_TYPES)
    if is_disc and order_type is None:
        raise ValueError("order_type is required when action_kind is disciplinary_order.")
    if (not is_disc) and order_type is not None:
        raise ValueError("order_type is only permitted when action_kind is disciplinary_order.")

    srv_date = _req_canonical_iso_date(arguments.get("notice_or_service_date"), "notice_or_service_date", min_year, max_year)

    h_not: dt.date | None = None
    if "hearing_notice_date" in arguments:
        h_not = _req_canonical_iso_date(arguments.get("hearing_notice_date"), "hearing_notice_date", min_year, max_year)
    h_date: dt.date | None = None
    if "hearing_date" in arguments:
        if h_not is None:
            raise ValueError("hearing_date requires hearing_notice_date.")
        h_date = _req_canonical_iso_date(arguments.get("hearing_date"), "hearing_date", min_year, max_year)
        if h_date < h_not:
            raise ValueError("hearing_date cannot precede hearing_notice_date.")

    inq_size = req_int(arguments, "inquiry_committee_size", default=3, min_val=0, max_val=limits["max_inquiry_committee_size"])
    rev_ov = req_bool(arguments, "review_committee_overlaps_inquiry", default=False)
    susp_m = req_int(arguments, "suspension_period_months", default=0, min_val=0, max_val=limits["max_suspension_months"])
    unjust = req_bool(arguments, "unjust_and_inequitable_finding", default=False)

    app_date: dt.date | None = None
    if "appeal_notice_date" in arguments:
        app_date = _req_canonical_iso_date(arguments.get("appeal_notice_date"), "appeal_notice_date", min_year, max_year)
        if app_date < srv_date:
            raise ValueError("appeal_notice_date cannot precede notice_or_service_date.")

    ca_j_date: dt.date | None = None
    if "ca_judgment_date" in arguments:
        if app_date is None:
            raise ValueError("ca_judgment_date requires appeal_notice_date.")
        ca_j_date = _req_canonical_iso_date(arguments.get("ca_judgment_date"), "ca_judgment_date", min_year, max_year)
        if ca_j_date < app_date:
            raise ValueError("ca_judgment_date cannot precede appeal_notice_date.")

    cfa_app_date: dt.date | None = None
    if "cfa_leave_application_date" in arguments:
        if ca_j_date is None:
            raise ValueError("cfa_leave_application_date requires ca_judgment_date.")
        cfa_app_date = _req_canonical_iso_date(
            arguments.get("cfa_leave_application_date"), "cfa_leave_application_date", min_year, max_year
        )
        if cfa_app_date < ca_j_date:
            raise ValueError("cfa_leave_application_date cannot precede ca_judgment_date.")

    cfa_ext = req_int(arguments, "cfa_leave_extension_days", default=0, min_val=0, max_val=limits["max_cfa_leave_extension_days"])
    weather = _parse_weather_dates(arguments, limits["max_weather_dates"], min_year, max_year)

    comm_date = _commencement_date_for(ordinance, cutoffs)
    ord33_1997 = dt.date.fromisoformat(cutoffs["ord33_1997_costs_appeal"])
    ord10_2005 = dt.date.fromisoformat(cutoffs["ord10_2005_cfa_finality"])
    ord25_2008 = dt.date.fromisoformat(cutoffs["ord25_2008_costs_scale"])
    ord18_2016 = dt.date.fromisoformat(cutoffs["ord18_2016_judiciary_five_day_week"])

    in_force = srv_date >= comm_date
    inq_min: int = thr["inquiry_committee_min_members"]
    h_min_days: int = thr["inquiry_hearing_notice_min_days"]
    susp_max: int = thr["suspended_order_max_months"]
    disc_fine_max: int = thr["disciplinary_max_fine_cents"]
    app_months: int = thr["appeal_window_months"]
    cfa_days: int = thr["cfa_leave_specified_period_days"]

    inq_size_valid: bool | None = (inq_size >= inq_min) if is_disc else None
    rev_indep: bool | None = (not rev_ov) if is_disc else None
    h_days_given: int | None = None
    h_valid: bool | None = None
    if is_disc and h_not is not None and h_date is not None:
        h_days_given = (h_date - h_not).days
        h_valid = h_days_given >= h_min_days

    if action_kind == "disciplinary_order":
        refs = [
            f"{ord_cfg['cap']} s. 2(2)-(3)",
            secs["disciplinary_offences"],
            secs["inquiry_committee"],
            secs["disciplinary_orders"],
            secs["review_committee"],
            secs["service_of_orders"],
            secs["publication"],
            secs["appeal"],
            "Ord. No. 33 of 1997",
            "Ord. No. 10 of 2005",
            "Ord. No. 25 of 2008",
            "Ord. No. 18 of 2016",
            "Cap. 484 s. 24",
            "Cap. 4A O. 3 r. 4",
            "Cap. 1 s. 71(1A) & (2)",
        ]
    elif action_kind == "refusal_of_registration":
        refs = [
            f"{ord_cfg['cap']} s. 2(2)-(3)",
            secs["acceptance_refusal"],
            secs["appeal"],
            "Ord. No. 33 of 1997",
            "Ord. No. 10 of 2005",
            "Ord. No. 18 of 2016",
            "Cap. 484 s. 24",
            "Cap. 4A O. 3 r. 4",
            "Cap. 1 s. 71(1A) & (2)",
        ]
    else:
        refs = [
            f"{ord_cfg['cap']} s. 2(2)-(3)",
            f"{secs['expiry_renewal']}(5)",
            secs["appeal"],
            "Ord. No. 33 of 1997",
            "Ord. No. 10 of 2005",
            "Ord. No. 18 of 2016",
            "Cap. 484 s. 24",
            "Cap. 4A O. 3 r. 4",
            "Cap. 1 s. 71(1A) & (2)",
        ]

    if not in_force:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "disciplinary_inquiry_and_appeal",
            "ordinance": ordinance,
            "cap": ord_cfg["cap"],
            "action_kind": action_kind,
            "order_type": order_type,
            "notice_or_service_date": srv_date.isoformat(),
            "ordinance_in_force": False,
            "inquiry_section": secs["inquiry_committee"],
            "disciplinary_order_section": secs["disciplinary_orders"],
            "review_section": secs["review_committee"],
            "service_section": secs["service_of_orders"],
            "publication_section": secs["publication"],
            "appeal_section": secs["appeal"],
            "disciplinary_max_fine_cents": disc_fine_max,
            "inquiry_committee_min_members": inq_min,
            "inquiry_committee_size_valid": inq_size_valid,
            "review_committee_independent": rev_indep,
            "hearing_notice_min_days": h_min_days,
            "hearing_notice_days_given": h_days_given,
            "hearing_notice_valid": h_valid,
            "suspended_order_max_months": susp_max,
            "order_statutorily_authorized": False if is_disc else None,
            "costs_recoverable_as_civil_debt": False,
            "costs_taxation_scale_regime": None,
            "mandatory_newspaper_publication": False,
            "appeal_forum": "Court of Appeal",
            "appeal_window_months": app_months,
            "raw_appeal_deadline": None,
            "effective_appeal_deadline": None,
            "appeal_rollover_applied": False,
            "appeal_timely": None,
            "appeal_days_remaining": 0,
            "appeal_days_late": 0,
            "court_of_appeal_has_power_to_hear": None,
            "removal_stay_end_date_no_appeal": None,
            "cfa_further_appeal_available": False,
            "cfa_leave_specified_period_days": None,
            "raw_cfa_leave_deadline": None,
            "effective_cfa_leave_deadline": None,
            "cfa_leave_rollover_applied": False,
            "cfa_leave_timely": None,
            "cfa_leave_days_remaining": 0,
            "cfa_leave_days_late": 0,
            "section_references": refs,
            "verification_tier": VERIFICATION_TIER_PROVED,
            "lean_theorems": list(MODE3_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    order_auth: bool | None = None
    costs_debt = False
    costs_scale: str | None = None
    mand_pub = False
    if is_disc and order_type is not None:
        if order_type == "monetary_fine":
            order_auth = False
        elif order_type == "suspended_order":
            order_auth = 1 <= susp_m <= susp_max
            mand_pub = order_auth
        elif order_type == "costs_order":
            order_auth = (srv_date >= ord33_1997) and unjust
            costs_debt = order_auth
            if order_auth:
                costs_scale = "cap336h_o62_sch1_pt1" if srv_date >= ord25_2008 else "cap336b_legacy_costs_rules"
        elif order_type == "oral_admonition":
            order_auth = True
            mand_pub = False
        else:
            order_auth = True
            mand_pub = order_type in PUBLISHABLE_ORDER_TYPES

    holidays = mcp_server.load_holidays()
    raw_app = _add_months_clamped(srv_date, app_months)
    eff_app = _rollover_court_open_day(raw_app, holidays, weather, ord18_2016)
    app_roll = eff_app > raw_app
    checked_years: set[int] = {raw_app.year, eff_app.year}

    app_timely: bool | None = None
    app_rem = 0
    app_late = 0
    if app_date is not None:
        delta_a = (eff_app - app_date).days
        app_timely = delta_a >= 0
        app_rem = delta_a if delta_a >= 0 else 0
        app_late = (-delta_a) if delta_a < 0 else 0

    rem_stay = eff_app.isoformat() if is_disc else None
    cfa_anchor = ca_j_date if ca_j_date is not None else srv_date
    cfa_avail = cfa_anchor >= ord10_2005
    cfa_period: int | None = cfa_days if cfa_avail else None

    raw_cfa: dt.date | None = None
    eff_cfa: dt.date | None = None
    cfa_roll = False
    cfa_timely: bool | None = None
    cfa_rem = 0
    cfa_late = 0
    if cfa_avail and app_timely is True and ca_j_date is not None:
        raw_cfa = ca_j_date + dt.timedelta(days=cfa_days + cfa_ext)
        eff_cfa = _rollover_court_open_day(raw_cfa, holidays, weather, ord18_2016)
        cfa_roll = eff_cfa > raw_cfa
        checked_years.update((raw_cfa.year, eff_cfa.year))
        if cfa_app_date is not None:
            delta_c = (eff_cfa - cfa_app_date).days
            cfa_timely = delta_c >= 0
            cfa_rem = delta_c if delta_c >= 0 else 0
            cfa_late = (-delta_c) if delta_c < 0 else 0

    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "disciplinary_inquiry_and_appeal",
        "ordinance": ordinance,
        "cap": ord_cfg["cap"],
        "action_kind": action_kind,
        "order_type": order_type,
        "notice_or_service_date": srv_date.isoformat(),
        "ordinance_in_force": True,
        "inquiry_section": secs["inquiry_committee"],
        "disciplinary_order_section": secs["disciplinary_orders"],
        "review_section": secs["review_committee"],
        "service_section": secs["service_of_orders"],
        "publication_section": secs["publication"],
        "appeal_section": secs["appeal"],
        "disciplinary_max_fine_cents": disc_fine_max,
        "inquiry_committee_min_members": inq_min,
        "inquiry_committee_size_valid": inq_size_valid,
        "review_committee_independent": rev_indep,
        "hearing_notice_min_days": h_min_days,
        "hearing_notice_days_given": h_days_given,
        "hearing_notice_valid": h_valid,
        "suspended_order_max_months": susp_max,
        "order_statutorily_authorized": order_auth,
        "costs_recoverable_as_civil_debt": costs_debt,
        "costs_taxation_scale_regime": costs_scale,
        "mandatory_newspaper_publication": mand_pub,
        "appeal_forum": "Court of Appeal",
        "appeal_window_months": app_months,
        "raw_appeal_deadline": raw_app.isoformat(),
        "effective_appeal_deadline": eff_app.isoformat(),
        "appeal_rollover_applied": app_roll,
        "appeal_timely": app_timely,
        "appeal_days_remaining": app_rem,
        "appeal_days_late": app_late,
        "court_of_appeal_has_power_to_hear": app_timely,
        "removal_stay_end_date_no_appeal": rem_stay,
        "cfa_further_appeal_available": cfa_avail,
        "cfa_leave_specified_period_days": cfa_period,
        "raw_cfa_leave_deadline": raw_cfa.isoformat() if raw_cfa else None,
        "effective_cfa_leave_deadline": eff_cfa.isoformat() if eff_cfa else None,
        "cfa_leave_rollover_applied": cfa_roll,
        "cfa_leave_timely": cfa_timely,
        "cfa_leave_days_remaining": cfa_rem,
        "cfa_leave_days_late": cfa_late,
        "section_references": refs,
        "verification_tier": VERIFICATION_TIER_PROVED,
        "lean_theorems": list(MODE3_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }
    mcp_server._apply_holiday_coverage_guard(
        receipt, tuple(sorted(checked_years)), mcp_server.load_holiday_coverage_years()
    )
    if receipt.get("holiday_coverage_complete") is False:
        receipt["verification_tier"] = VERIFICATION_TIER_STEP_DOWN
        receipt["lean_theorems"] = []
    return receipt


def _eval_mode4(arguments: dict[str, Any], facts: dict[str, Any], ordinance: str) -> dict[str, Any]:
    limits = facts["limits"]
    thr = facts["shared_thresholds"]
    ord_cfg = facts["ordinances"][ordinance]
    secs = ord_cfg["sections"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    conduct_date = _req_canonical_iso_date(arguments.get("conduct_date"), "conduct_date", min_year, max_year)
    conduct = req_enum(arguments, "offence_conduct", OFFENCE_CONDUCTS)
    on_reg = req_bool(arguments, "currently_on_register", default=False)
    reg_branch = req_bool(arguments, "registered_in_claimed_branch", default=True)
    inc_branch = req_bool(arguments, "qualifying_branch_included_in_title", default=True)
    bldg = req_bool(arguments, "related_to_buildings_design_construction_fitting_out", default=True)
    overseas = req_bool(arguments, "overseas_institute_member_non_misleading", default=False)
    is_multi = req_bool(arguments, "is_multidisciplinary_practice", default=False)
    sup_each_place = req_bool(arguments, "supervised_at_each_place_of_business", default=False)
    full_time_ctrl = req_bool(arguments, "full_time_control_and_management", default=False)
    conc_unrel = req_bool(arguments, "supervisor_acts_concurrently_unrelated_entity", default=False)
    has_excuse = req_bool(arguments, "has_reasonable_or_lawful_excuse", default=False)

    comm_date = _commencement_date_for(ordinance, facts["cutoffs"])
    in_force = conduct_date >= comm_date
    requires_branch: bool = ord_cfg["requires_branch"]
    bare_protected: bool = ord_cfg["bare_generic_title_protected"]
    protected_titles: list[str] = list(ord_cfg["protected_titles"])

    if ordinance == "cap408_arb":
        refs = ["Cap. 408 s. 3", secs["use_of_title"], secs["offences"], "Cap. 221 Sch. 8"]
    else:
        refs = [f"{secs['disciplinary_offences']}(1)(e)", secs["use_of_title"], secs["offences"], "Cap. 221 Sch. 8"]

    if not in_force:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "title_and_criminal_offence",
            "ordinance": ordinance,
            "cap": ord_cfg["cap"],
            "conduct_date": conduct_date.isoformat(),
            "offence_conduct": conduct,
            "ordinance_in_force": False,
            "title_section": secs["use_of_title"],
            "offence_section": secs["offences"],
            "protected_titles": protected_titles,
            "bare_generic_title_protected": bare_protected,
            "cap408_non_building_exemption_applied": False,
            "cap408_overseas_member_exemption_applied": False,
            "title_use_lawful": True,
            "civil_restraint_order_available": False,
            "disciplinary_offence_wrong_branch_risk": False,
            "criminal_offence_committed": False,
            "criminal_offence_paragraph": None,
            "fine_level": None,
            "max_fine_cents": 0,
            "max_imprisonment_months": 0,
            "section_references": refs,
            "verification_tier": VERIFICATION_TIER_PROVED,
            "lean_theorems": list(MODE4_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    non_bldg_ex = (ordinance == "cap408_arb") and (not bldg)
    overseas_ex = (ordinance == "cap408_arb") and overseas

    lawful = True
    restraint = False
    disc_wrong_branch = False
    crim = False
    para: str | None = None
    used_non_bldg = False
    used_overseas = False

    if conduct == "use_bare_generic_title":
        if bare_protected:
            if on_reg:
                lawful = True
            elif non_bldg_ex:
                lawful = True
                used_non_bldg = True
            elif overseas_ex:
                lawful = True
                used_overseas = True
            else:
                lawful = False
                restraint = True
                crim = True
                para = _offence_sub(ordinance, "h)(i")
        else:
            lawful = True
    elif conduct == "use_registered_title_or_initials":
        if on_reg:
            if requires_branch:
                branch_ok = reg_branch and inc_branch
                lawful = branch_ok
                restraint = not branch_ok
                disc_wrong_branch = not reg_branch
            else:
                lawful = True
        else:
            lawful = False
            restraint = True
            crim = True
            para = (
                "Cap. 408 s. 31(1)(h)(ii)-(iii)"
                if ordinance == "cap408_arb"
                else (
                    "Cap. 409 s. 30(h)(i)-(iv)" if ordinance == "cap409_erb" else "Cap. 417 s. 30(h)(i)-(iv)"
                )
            )
    elif conduct == "use_registered_title_missing_or_wrong_branch":
        if on_reg:
            if requires_branch:
                branch_ok = reg_branch and inc_branch
                lawful = branch_ok
                restraint = not branch_ok
                disc_wrong_branch = not reg_branch
            else:
                lawful = True
        else:
            lawful = False
            restraint = True
            crim = True
            para = (
                "Cap. 408 s. 31(1)(h)(ii)-(iii)"
                if ordinance == "cap408_arb"
                else (
                    "Cap. 409 s. 30(h)(ii)-(iv)" if ordinance == "cap409_erb" else "Cap. 417 s. 30(h)(ii)-(iv)"
                )
            )
    elif conduct == "firm_or_company_title_use":
        branch_ok = (reg_branch and inc_branch) if requires_branch else True
        multi_ok = (not is_multi) or full_time_ctrl
        sup_ok = sup_each_place and multi_ok and (not conc_unrel) and branch_ok
        if sup_ok:
            lawful = True
        else:
            lawful = False
            restraint = True
            crim = True
            para = _offence_sub(ordinance, "h")
    elif conduct == "advertising_as_registered":
        if on_reg:
            lawful = True
        else:
            lawful = False
            restraint = True
            crim = True
            para = _offence_sub(ordinance, "i")
    elif conduct == "fraudulent_or_false_registration":
        lawful = False
        crim = True
        para = (
            "Cap. 408 s. 31(1)(c)-(d)"
            if ordinance == "cap408_arb"
            else ("Cap. 409 s. 30(c)-(d)" if ordinance == "cap409_erb" else "Cap. 417 s. 30(c)-(d)")
        )
    elif conduct == "falsification_or_impersonation":
        lawful = False
        crim = True
        para = (
            "Cap. 408 s. 31(1)(e)-(f)"
            if ordinance == "cap408_arb"
            else ("Cap. 409 s. 30(e)-(f)" if ordinance == "cap409_erb" else "Cap. 417 s. 30(e)-(f)")
        )
    elif conduct == "false_hk_ordinary_residence_claim":
        lawful = False
        crim = True
        para = _offence_sub(ordinance, "j")
    else:  # inquiry_witness_default_or_refusal
        if has_excuse:
            lawful = True
        else:
            lawful = False
            crim = True
            para = (
                "Cap. 408 s. 31(1)(a)-(b)"
                if ordinance == "cap408_arb"
                else ("Cap. 409 s. 30(a)-(b)" if ordinance == "cap409_erb" else "Cap. 417 s. 30(a)-(b)")
            )

    max_fine = thr["criminal_max_fine_cents"] if crim else 0
    max_impr = thr["criminal_max_imprisonment_months"] if crim else 0

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "title_and_criminal_offence",
        "ordinance": ordinance,
        "cap": ord_cfg["cap"],
        "conduct_date": conduct_date.isoformat(),
        "offence_conduct": conduct,
        "ordinance_in_force": True,
        "title_section": secs["use_of_title"],
        "offence_section": secs["offences"],
        "protected_titles": protected_titles,
        "bare_generic_title_protected": bare_protected,
        "cap408_non_building_exemption_applied": used_non_bldg,
        "cap408_overseas_member_exemption_applied": used_overseas,
        "title_use_lawful": lawful,
        "civil_restraint_order_available": restraint,
        "disciplinary_offence_wrong_branch_risk": disc_wrong_branch,
        "criminal_offence_committed": crim,
        "criminal_offence_paragraph": para,
        "fine_level": "level_5" if crim else None,
        "max_fine_cents": max_fine,
        "max_imprisonment_months": max_impr,
        "section_references": refs,
        "verification_tier": VERIFICATION_TIER_PROVED,
        "lean_theorems": list(MODE4_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_cap408_built_env_professions_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    _reject_explicit_nulls(arguments)
    facts = load_fact_json(FACT_FILE)
    mode = req_enum(arguments, "mode", MODES)

    unexpected = sorted(arguments.keys() - _ALLOWED_KEYS_BY_MODE[mode])
    if unexpected:
        raise ValueError(f"Unknown or cross-mode field(s) for {mode}: {', '.join(unexpected)}.")

    missing = [key for key in _REQUIRED_KEYS_BY_MODE[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing required field(s) for {mode}: {', '.join(missing)}.")

    ordinance = req_enum(arguments, "ordinance", ORDINANCES)

    if mode == "registration_eligibility":
        return _eval_mode1(arguments, facts, ordinance)
    if mode == "renewal_lapse_and_removal":
        return _eval_mode2(arguments, facts, ordinance)
    if mode == "disciplinary_inquiry_and_appeal":
        return _eval_mode3(arguments, facts, ordinance)
    return _eval_mode4(arguments, facts, ordinance)


HANDLERS = {TOOL_NAME: handle_hk_cap408_built_env_professions_eval}
