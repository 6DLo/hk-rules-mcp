"""Clean-room Hong Kong Town Planning Ordinance (Cap. 131) 2023 reform evaluator.

Covers statutory plan-making, planning application/review/appeal clocks, and
unauthorized-development enforcement penalties under Cap. 131 as amended by the
Development (Town Planning, Lands and Works) (Miscellaneous Amendments) Ordinance
2023 (Ord. No. 25 of 2023, effective 2023-09-01) and Ord. No. 25 of 2004 (eff. 2005-06-10):
- OZP / DPA plan-making clocks (ss. 5, 6, 6A repealed, 6C-6D, 7, 8, 20(5), 29(1)-(12)):
  * 2-month exhibition under s. 5 or last s. 7(2) amendment; 3-week (21-day) s. 6D(1)
    further representations on s. 6C proposed amendments
  * Post-2023-09-01 s. 8(4)-(8): 5-month base submission clock (2 + 5 = 7 months from
    anchor exhibition start) + Secretary for Development (SDEV) extensions in up to
    three 2-month tranches (2m appropriate s. 8(7); +2m exceptional s. 8(8)(a);
    +2m exceptional s. 8(8)(b); max 11m post-exhibition / 13m total)
  * Pre-2023-09-01 s. 8 (submitted < 2023-09-01): 9m base + Chief Executive up to 6m;
    no s. 8(1)(b) partial submission; s. 6A comment stage applies
  * Transitional s. 29(1), (8)-(12) (first exhibited < 2023-09-01, unsubmitted before
    2023-09-01): preserves 9m base + SDEV 2m+2m+2m extensions (max 15m post-exhibition)
    and enables s. 8(1)(b) partial submission (subject to s. 8(2) Cap. 563 s. 25(7) URA bar)
  * DPA plan effective life (s. 20(5)): 3 years (36m) + up to 1 additional year (12m)
- Planning applications, reviews, and appeals (ss. 12A, 16, 16A, 17, 17B, 29(15)-(22)):
  * s. 12A rezoning: shortened from 3m to 2m (s. 12A(16)); post-2023 eligible-person
    gate (s. 12A(1), (25)), repeal of initial public comments (s. 12A(6)-(12)),
    s. 12A(2) draft-plan overlap bar, and s. 12A(13)-(15) FI clock reset / s. 12A(13A) bar
  * s. 16 planning permission (2m, s. 16(3); 3-week comments, s. 16(2F); FI reset)
  * s. 16A(5) Class B amendment (2m)
  * s. 17(1)-(2) review: 21d to apply (post-2023 s. 17(1A)-(1B) mandatory grounds refusal,
    subject to s. 29(19) pre-2023 underlying application saving), 3m review hearing clock,
    14-day hearing notice check, 3-week comments for s. 16 reviews only
  * s. 17B(1) appeal to Appeal Board: 60d from notification of s. 17(6) decision
  * Cap. 1 s. 71(1)(b) Sunday, 1823 Gazette public-holiday, and severe-weather rollover
- Unauthorized development & s. 23 enforcement fines (ss. 1A(1), 17C, 20(8), 21(2),
  21A-21F, 22(8), 23(1)-(6)/(9), 24(1)/(4)):
  * s. 23(6) notice non-compliance (EN/SN/RN): HK$500k + HK$50k/day (first),
    HK$1M + HK$100k/day (subsequent); s. 23(3) >= 30d reinstatement compliance minimum;
    s. 24(1)/(4) 30d SDEV review & notice suspension
  * Direct unauthorized development (s. 20(8), s. 21(2), post-2023 s. 21F(2) Regulated Area):
    HK$500k (first) / HK$1M (subsequent) with no daily continuing fine; s. 1A(1)
    material_date 2022-12-09 pre-material-date use defence; s. 21A(2)(a) urban exclusion
  * Ancillary fines: s. 22(8) Level 6 (HK$100k); s. 17C Level 5 (HK$50k)
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap131_town_planning_s12a_s16_s17.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
RULE_ID = "property.cap131.town_planning_reform_2023"
VERIFICATION_TIER_PROVED = "tier3_lean4_proved"
VERIFICATION_TIER_STEP_DOWN = "tier1_official_vectors"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap131_2004_amendment_commencement": "2005-06-10",
    "cap131_regulated_area_material_date": "2022-12-09",
    "cap131_2023_reform_commencement": "2023-09-01",
}

MODES: tuple[str, ...] = (
    "ozp_plan_making",
    "application_review_appeal",
    "enforcement_fines",
)

SUBMISSION_SCOPES: tuple[str, ...] = (
    "whole_plan",
    "partial_plan",
)

PROCEDURES: tuple[str, ...] = (
    "s12a_plan_amendment",
    "s16_planning_permission",
    "s16a_class_b_amendment",
    "s17_review_apply",
    "s17_review_hearing",
    "s17b_appeal",
)

S12A_APPLICANT_CATEGORIES: tuple[str, ...] = (
    "registered_non_gov_land_owner",
    "written_consent_from_non_gov_owner",
    "written_consent_from_director_of_lands",
    "public_officer",
    "public_body_cap201",
    "other_non_owner_without_consent",
)

UNDERLYING_APP_TYPES: tuple[str, ...] = (
    "s16",
    "s16a",
)

OFFENCE_KINDS: tuple[str, ...] = (
    "s23_enforcement_notice",
    "s23_stop_notice",
    "s23_reinstatement_notice",
    "s20_8_former_dpa_ozp_ud",
    "s21_2_dpa_ud",
    "s21f_2_regulated_area_ud",
    "s22_8_info_notice_offence",
    "s17c_appeal_board_contempt",
)

S23_OFFENCE_KINDS: frozenset[str] = frozenset(
    {
        "s23_enforcement_notice",
        "s23_stop_notice",
        "s23_reinstatement_notice",
    }
)

DIRECT_UD_OFFENCE_KINDS: frozenset[str] = frozenset(
    {
        "s20_8_former_dpa_ozp_ud",
        "s21_2_dpa_ud",
        "s21f_2_regulated_area_ud",
    }
)

AREA_KINDS: tuple[str, ...] = (
    "dpa_or_s20_7",
    "regulated_area_nt",
    "urban_hk_kln_new_kln",
)

CONVICTION_TIERS: tuple[str, ...] = (
    "first",
    "subsequent",
)

MAX_WEATHER_DATES = 64
MAX_CONTINUING_DAYS = 36500
SUNDAY = 6

_ISO_STRICT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

_ALLOWED_KEYS_BY_MODE: dict[str, frozenset[str]] = {
    "ozp_plan_making": frozenset(
        {
            "mode",
            "first_exhibition_date",
            "last_s7_amendment_exhibition_date",
            "submission_scope",
            "is_ura_cap563_s25_7_plan",
            "is_dpa_plan",
            "dpa_extension_months",
            "submitted_before_2023_reform",
            "sdev_extension_tranches",
            "ce_extension_months",
            "s6c_proposed_amendment_inspection_start_date",
            "actual_submission_date",
            "severe_weather_dates",
        }
    ),
    "application_review_appeal": frozenset(
        {
            "mode",
            "procedure",
            "anchor_date",
            "action_date",
            "applicant_category",
            "overlaps_relevant_draft_plan_amendment",
            "further_info_received_date",
            "further_info_exempted",
            "further_info_within_specified_period",
            "underlying_application_date",
            "underlying_application_type",
            "grounds_set_out",
            "hearing_notice_given_date",
            "severe_weather_dates",
        }
    ),
    "enforcement_fines": frozenset(
        {
            "mode",
            "offence_date",
            "offence_kind",
            "area_kind",
            "conviction_tier",
            "continuing_non_compliance_days",
            "notice_compliance_date",
            "compliance_or_charge_date",
            "notice_served_date",
            "s24_review_applied",
            "use_commenced_date",
            "severe_weather_dates",
        }
    ),
}

_ALL_KNOWN_KEYS = frozenset().union(*_ALLOWED_KEYS_BY_MODE.values())

_OZP_THEOREMS: list[str] = [
    "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_post_2023_base_is_5m_and_7m_total",
    "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_post_2023_strictly_shorter_than_pre_2023",
    "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_sdev_extensions_exact_and_bounded",
    "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_post_2023_max_window_11m_post_13m_total",
    "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_transitional_s29_preserves_9m_and_sdev_authority",
    "HKRules.Rules.Cap131.TownPlanningReform2023.ozp_ura_cap563_partial_submission_always_barred",
    "HKRules.Rules.Cap131.TownPlanningReform2023.cap131_holiday_tier_stepdown_honesty",
]

_APP_THEOREMS: list[str] = [
    "HKRules.Rules.Cap131.TownPlanningReform2023.s12a_post_2023_shortens_3m_to_2m",
    "HKRules.Rules.Cap131.TownPlanningReform2023.s12a_post_2023_ineligible_non_owner_barred",
    "HKRules.Rules.Cap131.TownPlanningReform2023.s12a_all_five_statutory_categories_eligible",
    "HKRules.Rules.Cap131.TownPlanningReform2023.s12a_pre_2023_any_person_eligible",
    "HKRules.Rules.Cap131.TownPlanningReform2023.s17_post_2023_no_grounds_mandatory_refusal",
    "HKRules.Rules.Cap131.TownPlanningReform2023.s17_21d_strictly_shorter_than_s17b_60d_and_rollover_non_regressing",
    "HKRules.Rules.Cap131.TownPlanningReform2023.cap131_holiday_tier_stepdown_honesty",
]

_ENF_THEOREMS: list[str] = [
    "HKRules.Rules.Cap131.TownPlanningReform2023.s23_subsequent_conviction_exactly_doubles_first",
    "HKRules.Rules.Cap131.TownPlanningReform2023.s23_max_fine_monotone_in_continuing_days",
    "HKRules.Rules.Cap131.TownPlanningReform2023.s23_zero_continuing_days_equals_base_fine",
    "HKRules.Rules.Cap131.TownPlanningReform2023.direct_ud_offences_never_add_daily_fine",
    "HKRules.Rules.Cap131.TownPlanningReform2023.regulated_area_pre_2023_offence_always_zero_fine",
    "HKRules.Rules.Cap131.TownPlanningReform2023.pre_material_date_use_defence_exact_cutoff",
    "HKRules.Rules.Cap131.TownPlanningReform2023.cap131_holiday_tier_stepdown_honesty",
]

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap131_town_planning_eval",
        "description": (
            "Evaluate Hong Kong Town Planning Ordinance (Cap. 131) 2023 reform clocks "
            "(Ord. No. 25 of 2023, eff. 2023-09-01) and enforcement penalties across three modes: "
            "(1) ozp_plan_making: ss. 5/7 2m exhibition, s. 6D 21d further reps, s. 8 5m base "
            "(7m total) + SDEV 2m+2m+2m extensions vs pre-2023 9m+CE 6m & s. 29 transitional 9m+SDEV 2+2+2m, "
            "s. 8(1)(b)/(2) partial submission & URA Cap. 563 s. 25(7) bar, and s. 20(5) DPA 3y+1y; "
            "(2) application_review_appeal: s. 12A (3m->2m & eligible-person gate), s. 16 (2m), "
            "s. 16A (2m), s. 17 review (21d apply w/ s. 17(1B) grounds gate & s. 29(19) saving; "
            "3m hearing & 14d notice), s. 17B appeal (60d), FI resets, and Cap. 1 s. 71(1)(b) rollover; "
            "(3) enforcement_fines: s. 23(6) HK$500k+$50k/d & HK$1M+$100k/d, s. 23(3) 30d reinstatement min, "
            "s. 24(1)/(4) review/suspension, direct UD ss. 20(8)/21(2)/21F(2) (material date 2022-12-09), "
            "s. 22(8) Level 6, and s. 17C Level 5."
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
                        "Evaluation mode: ozp_plan_making, application_review_appeal, or enforcement_fines."
                    ),
                },
                "first_exhibition_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD first day of s. 5 draft plan exhibition (ozp_plan_making).",
                },
                "last_s7_amendment_exhibition_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional strict YYYY-MM-DD first day of last s. 7(2) amendment exhibition (ozp_plan_making).",
                },
                "submission_scope": {
                    "type": "string",
                    "enum": list(SUBMISSION_SCOPES),
                    "description": "s. 8(1)(a) whole_plan or s. 8(1)(b) partial_plan (ozp_plan_making; default whole_plan).",
                },
                "is_ura_cap563_s25_7_plan": {
                    "type": "boolean",
                    "description": "True if plan applies via Cap. 563 s. 25(7), barring s. 8(1)(b) partial submission under s. 8(2).",
                },
                "is_dpa_plan": {
                    "type": "boolean",
                    "description": "True for a s. 20(1) Development Permission Area plan (s. 20(5) 3-year + 1-year life).",
                },
                "dpa_extension_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 12,
                    "description": "CE in Council DPA extension months under s. 20(5) (0..12; requires is_dpa_plan=true).",
                },
                "submitted_before_2023_reform": {
                    "type": "boolean",
                    "description": "True if pre-2023-09-01 exhibited plan was already submitted under pre-amended s. 8 before 2023-09-01 (s. 29(6)).",
                },
                "sdev_extension_tranches": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 3,
                    "description": "Number of 2-month SDEV extension tranches granted (0..3: 2m appropriate + 2m + 2m exceptional; s. 8(7)-(8) / s. 29(11)-(12)).",
                },
                "ce_extension_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 6,
                    "description": "Pre-2023 Chief Executive extension months (0..6; only when submitted_before_2023_reform=true).",
                },
                "s6c_proposed_amendment_inspection_start_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional strict YYYY-MM-DD start of s. 6C(1) public inspection for s. 6D(1) 3-week (21d) further representations.",
                },
                "actual_submission_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional strict YYYY-MM-DD actual submission date to CE in Council (ozp_plan_making).",
                },
                "procedure": {
                    "type": "string",
                    "enum": list(PROCEDURES),
                    "description": "Procedure for application_review_appeal.",
                },
                "anchor_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD receipt date (s12a/s16/s16a/s17_review_hearing) or decision notification date (s17_review_apply/s17b_appeal).",
                },
                "action_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional strict YYYY-MM-DD TPB meeting/hearing date or applicant filing/appeal date (>= anchor_date).",
                },
                "applicant_category": {
                    "type": "string",
                    "enum": list(S12A_APPLICANT_CATEGORIES),
                    "description": "Required for s12a_plan_amendment: standing category under s. 12A(25).",
                },
                "overlaps_relevant_draft_plan_amendment": {
                    "type": "boolean",
                    "description": "Optional for s12a_plan_amendment: true if proposal relates to area covered by a relevant draft plan amendment (s. 12A(2) bar).",
                },
                "further_info_received_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional strict YYYY-MM-DD further information receipt date (s12a/s16/s17_review_hearing).",
                },
                "further_info_exempted": {
                    "type": "boolean",
                    "description": "Optional (requires further_info_received_date): true if TPB exempted FI from resetting the clock (s. 12A(15)/16(2L)/17(2J)).",
                },
                "further_info_within_specified_period": {
                    "type": "boolean",
                    "description": "Optional (requires further_info_received_date; default true): whether FI was given within a gazetted specified period (s. 12A(13A)/16(2JA)/17(2HA)).",
                },
                "underlying_application_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional for s17_review_apply / s17_review_hearing: original s. 16 or s. 16A application date governing s. 29(19) saving.",
                },
                "underlying_application_type": {
                    "type": "string",
                    "enum": list(UNDERLYING_APP_TYPES),
                    "description": "Optional for s17_review_apply / s17_review_hearing (default s16): s16 or s16a.",
                },
                "grounds_set_out": {
                    "type": "boolean",
                    "description": "Optional for s17_review_apply / s17b_appeal (default true): whether application/notice sets out grounds (s. 17(1A)-(1B), s. 17B(1)).",
                },
                "hearing_notice_given_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional for s17_review_hearing (requires action_date): date TPB gave notice of review hearing for s. 17(2) 14-day check.",
                },
                "offence_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD offence / notice evaluation date (enforcement_fines).",
                },
                "offence_kind": {
                    "type": "string",
                    "enum": list(OFFENCE_KINDS),
                    "description": "Statutory offence kind for enforcement_fines.",
                },
                "area_kind": {
                    "type": "string",
                    "enum": list(AREA_KINDS),
                    "description": "Optional for s23_* notices (default dpa_or_s20_7): dpa_or_s20_7, regulated_area_nt, or urban_hk_kln_new_kln.",
                },
                "conviction_tier": {
                    "type": "string",
                    "enum": list(CONVICTION_TIERS),
                    "description": "Required for s23_*, s20_8, s21_2, s21f_2 (forbidden for s22_8/s17c): first or subsequent.",
                },
                "continuing_non_compliance_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CONTINUING_DAYS,
                    "description": "Optional for s23_* notices (mutually exclusive with notice_compliance_date/compliance_or_charge_date): days after notice date.",
                },
                "notice_compliance_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional for s23_* notices (pair with compliance_or_charge_date): compliance date specified in notice.",
                },
                "compliance_or_charge_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional for s23_* notices (pair with notice_compliance_date): actual compliance or charge cutoff date.",
                },
                "notice_served_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional for s23_reinstatement_notice: service date for s. 23(3) >= 30d validity and s. 24(1) 30d review clock.",
                },
                "s24_review_applied": {
                    "type": "boolean",
                    "description": "Optional for s23_reinstatement_notice (default false): true if s. 24(1) review applied, suspending notice under s. 24(4).",
                },
                "use_commenced_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional for regulated-area offences: date land/building use commenced to test s. 1A(1) pre-2022-12-09 defence.",
                },
                "severe_weather_dates": {
                    "type": "array",
                    "maxItems": MAX_WEATHER_DATES,
                    "items": {
                        "type": "string",
                        "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    },
                    "description": "Optional list (max 64) of strict YYYY-MM-DD Gale T8+ or Black Rainstorm warning days for Cap. 1 s. 71(1)(b) rollover.",
                },
            },
        },
    }
]


def _reject_nulls_and_unknown_keys(arguments: dict[str, Any], mode: str) -> None:
    for key, val in arguments.items():
        if key not in _ALL_KNOWN_KEYS:
            raise ValueError(f"Unknown field '{key}'.")
        if val is None:
            raise ValueError(f"Field '{key}' cannot be null.")
    allowed = _ALLOWED_KEYS_BY_MODE[mode]
    for key in arguments:
        if key not in allowed:
            raise ValueError(f"Field '{key}' is not allowed for mode='{mode}'.")


def _parse_strict_iso(raw: Any, field: str, min_year: int, max_year: int) -> dt.date:
    if not isinstance(raw, str) or not _ISO_STRICT_RE.match(raw):
        raise ValueError(f"Field '{field}' must be a strict ASCII YYYY-MM-DD string with no whitespace.")
    parsed = req_iso_date(raw, field)
    if parsed.year < min_year or parsed.year > max_year:
        raise ValueError(f"Field '{field}' year must be between {min_year} and {max_year}.")
    return parsed


def _parse_weather_dates(
    arguments: dict[str, Any],
    max_weather: int,
    min_year: int,
    max_year: int,
) -> set[dt.date]:
    if "severe_weather_dates" not in arguments:
        return set()
    raw_list = arguments["severe_weather_dates"]
    if not isinstance(raw_list, list):
        raise ValueError("Field 'severe_weather_dates' must be a JSON array of YYYY-MM-DD strings.")
    if len(raw_list) > max_weather:
        raise ValueError(f"Field 'severe_weather_dates' exceeds maximum length of {max_weather}.")
    out: set[dt.date] = set()
    for idx, item in enumerate(raw_list):
        out.add(_parse_strict_iso(item, f"severe_weather_dates[{idx}]", min_year, max_year))
    return out


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total_m = (d.year * 12 + (d.month - 1)) + months
    ny = total_m // 12
    nm = (total_m % 12) + 1
    nd = min(d.day, calendar.monthrange(ny, nm)[1])
    return dt.date(ny, nm, nd)


def _rollover_open_day(day: dt.date, holidays: dict[str, str], weather: set[dt.date]) -> dt.date:
    cur = day
    while cur.weekday() == SUNDAY or cur.isoformat() in holidays or cur in weather:
        cur = cur + dt.timedelta(days=1)
    return cur


def _eval_ozp_plan_making(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    pm = facts["plan_making"]
    cites = facts["citations"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_weather: int = limits["max_weather_dates"]
    ord25_2004 = dt.date.fromisoformat(cutoffs["ord25_2004_commencement"])
    reform_2023 = dt.date.fromisoformat(cutoffs["reform_2023_commencement"])

    exhibition_months: int = pm["exhibition_months"]
    s6d_days: int = pm["s6d_further_rep_days"]
    pre_base_m: int = pm["pre_2023_base_submission_months"]
    ce_max_m: int = pm["pre_2023_ce_max_extension_months"]
    post_base_m: int = pm["post_2023_base_submission_months"]
    sdev_tranche_m: int = pm["sdev_extension_tranche_months"]
    sdev_max_tranches: int = pm["sdev_max_extension_tranches"]
    dpa_base_m: int = pm["dpa_base_effective_months"]
    dpa_max_ext_m: int = pm["dpa_max_extension_months"]

    first_exh = _parse_strict_iso(arguments.get("first_exhibition_date"), "first_exhibition_date", min_year, max_year)
    last_s7: dt.date | None = None
    if "last_s7_amendment_exhibition_date" in arguments:
        last_s7 = _parse_strict_iso(
            arguments.get("last_s7_amendment_exhibition_date"),
            "last_s7_amendment_exhibition_date",
            min_year,
            max_year,
        )
        if last_s7 < first_exh:
            raise ValueError("last_s7_amendment_exhibition_date must be >= first_exhibition_date.")

    submission_scope = req_enum(arguments, "submission_scope", SUBMISSION_SCOPES, default="whole_plan")
    is_ura = req_bool(arguments, "is_ura_cap563_s25_7_plan", default=False)
    is_dpa = req_bool(arguments, "is_dpa_plan", default=False)
    dpa_ext_m = req_int(arguments, "dpa_extension_months", default=0, min_val=0, max_val=dpa_max_ext_m)
    if dpa_ext_m > 0 and not is_dpa:
        raise ValueError("dpa_extension_months requires is_dpa_plan=true.")

    anchor_exh = last_s7 if last_s7 is not None else first_exh
    submitted_pre_2023 = req_bool(arguments, "submitted_before_2023_reform", default=False)
    if submitted_pre_2023 and anchor_exh >= reform_2023:
        raise ValueError(
            "submitted_before_2023_reform cannot be true when first_exhibition_date or "
            "last_s7_amendment_exhibition_date >= 2023-09-01."
        )

    sdev_tranches = req_int(arguments, "sdev_extension_tranches", default=0, min_val=0, max_val=sdev_max_tranches)
    ce_ext_m = req_int(arguments, "ce_extension_months", default=0, min_val=0, max_val=ce_max_m)
    if submitted_pre_2023 and sdev_tranches > 0:
        raise ValueError("sdev_extension_tranches cannot be > 0 when submitted_before_2023_reform=true.")
    if (not submitted_pre_2023) and ce_ext_m > 0:
        raise ValueError("ce_extension_months is only allowed when submitted_before_2023_reform=true.")

    raw_exh_exp = _add_months_clamped(anchor_exh, exhibition_months)

    s6c_start: dt.date | None = None
    if "s6c_proposed_amendment_inspection_start_date" in arguments:
        s6c_start = _parse_strict_iso(
            arguments.get("s6c_proposed_amendment_inspection_start_date"),
            "s6c_proposed_amendment_inspection_start_date",
            min_year,
            max_year,
        )
        if s6c_start < raw_exh_exp:
            raise ValueError(
                "s6c_proposed_amendment_inspection_start_date must be >= raw exhibition expiry date."
            )
        if submitted_pre_2023 and s6c_start >= reform_2023:
            raise ValueError(
                "s6c_proposed_amendment_inspection_start_date must be < 2023-09-01 when submitted_before_2023_reform=true."
            )

    actual_sub: dt.date | None = None
    if "actual_submission_date" in arguments:
        actual_sub = _parse_strict_iso(
            arguments.get("actual_submission_date"), "actual_submission_date", min_year, max_year
        )
        if actual_sub < anchor_exh:
            raise ValueError("actual_submission_date must be >= anchor exhibition date.")
        if submitted_pre_2023 and actual_sub >= reform_2023:
            raise ValueError("actual_submission_date must be < 2023-09-01 when submitted_before_2023_reform=true.")
        if (not submitted_pre_2023) and actual_sub < reform_2023:
            raise ValueError(
                "actual_submission_date < 2023-09-01 requires submitted_before_2023_reform=true under Cap. 131 s. 29(6)."
            )

    weather = _parse_weather_dates(arguments, max_weather, min_year, max_year)

    if first_exh < ord25_2004:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "ozp_plan_making",
            "verification_tier": VERIFICATION_TIER_STEP_DOWN,
            "regime_applied": "pre_2005_ord25_2004_out_of_scope",
            "in_scope": False,
            "first_exhibition_date": first_exh.isoformat(),
            "last_s7_amendment_exhibition_date": last_s7.isoformat() if last_s7 is not None else None,
            "anchor_exhibition_date": anchor_exh.isoformat(),
            "exhibition_months": exhibition_months,
            "raw_exhibition_expiry_date": None,
            "effective_s6_representation_deadline": None,
            "s6_representation_rollover_applied": None,
            "s6a_comment_stage_applies": None,
            "s6_3a_compensation_filter_applies": None,
            "submission_scope": submission_scope,
            "is_ura_cap563_s25_7_plan": is_ura,
            "partial_submission_permitted": None,
            "partial_submission_valid": None,
            "scope_bar_reason": None,
            "base_submission_months": None,
            "extension_authority": None,
            "extension_months_applied": None,
            "max_extension_months": None,
            "total_post_exhibition_months": None,
            "total_plan_making_months_from_anchor": None,
            "raw_submission_deadline": None,
            "effective_submission_deadline": None,
            "submission_rollover_applied": None,
            "actual_submission_date": actual_sub.isoformat() if actual_sub is not None else None,
            "submission_timely": None,
            "days_remaining_to_submit": None,
            "days_overdue_to_submit": None,
            "s6c_proposed_amendment_inspection_start_date": s6c_start.isoformat() if s6c_start is not None else None,
            "raw_s6d_further_rep_deadline": None,
            "effective_s6d_further_rep_deadline": None,
            "s6d_rollover_applied": None,
            "is_dpa_plan": is_dpa,
            "dpa_extension_months": dpa_ext_m,
            "dpa_base_expiry_date": None,
            "dpa_effective_expiry_date": None,
            "statutory_citation": cites["pre_2005_out_of_scope"],
            "lean_theorems": [],
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    holidays = mcp_server.load_holidays()
    eff_s6_deadline = _rollover_open_day(raw_exh_exp, holidays, weather)

    if first_exh >= reform_2023:
        regime = "post_2023_reform_s8_5m_plus_sdev_2_2_2m"
        base_m = post_base_m
        ext_auth = "secretary_for_development"
        ext_m = sdev_tranches * sdev_tranche_m
        max_ext_m = sdev_max_tranches * sdev_tranche_m
        partial_permitted = not is_ura
        s6a_applies = False
        s6_3a_applies = True
        citation = cites["ozp_post_2023"]
    elif submitted_pre_2023:
        regime = "pre_2023_s8_ce_9m_plus_6m"
        base_m = pre_base_m
        ext_auth = "chief_executive"
        ext_m = ce_ext_m
        max_ext_m = ce_max_m
        partial_permitted = False
        s6a_applies = True
        s6_3a_applies = False
        citation = cites["ozp_pre_2023"]
    else:
        regime = "transitional_2023_s29_9m_plus_sdev_2_2_2m"
        base_m = pre_base_m
        ext_auth = "secretary_for_development"
        ext_m = sdev_tranches * sdev_tranche_m
        max_ext_m = sdev_max_tranches * sdev_tranche_m
        partial_permitted = not is_ura
        s6a_applies = True
        s6_3a_applies = False
        citation = cites["ozp_transitional_s29"]

    if submission_scope == "whole_plan":
        partial_valid = True
        scope_bar_reason: str | None = None
    elif partial_permitted:
        partial_valid = True
        scope_bar_reason = None
    elif submitted_pre_2023:
        partial_valid = False
        scope_bar_reason = "pre_2023_no_partial_submission"
    else:
        partial_valid = False
        scope_bar_reason = "cap563_s25_7_ura_plan_excluded_s8_2"

    total_post_m = base_m + ext_m
    total_from_anchor_m = exhibition_months + total_post_m
    raw_sub_deadline = _add_months_clamped(raw_exh_exp, total_post_m)
    eff_sub_deadline = _rollover_open_day(raw_sub_deadline, holidays, weather)

    sub_timely: bool | None = None
    days_rem: int | None = None
    days_over: int | None = None
    if actual_sub is not None:
        sub_timely = actual_sub <= eff_sub_deadline
        delta = (eff_sub_deadline - actual_sub).days
        days_rem = delta if delta >= 0 else 0
        days_over = (-delta) if delta < 0 else 0

    raw_s6d: dt.date | None = None
    eff_s6d: dt.date | None = None
    s6d_roll: bool | None = None
    if s6c_start is not None:
        raw_s6d = s6c_start + dt.timedelta(days=s6d_days)
        eff_s6d = _rollover_open_day(raw_s6d, holidays, weather)
        s6d_roll = eff_s6d > raw_s6d

    dpa_base_exp: dt.date | None = None
    dpa_eff_exp: dt.date | None = None
    if is_dpa:
        dpa_base_exp = _add_months_clamped(first_exh, dpa_base_m)
        dpa_eff_exp = _add_months_clamped(first_exh, dpa_base_m + dpa_ext_m)

    checked_years: set[int] = {
        raw_exh_exp.year,
        eff_s6_deadline.year,
        raw_sub_deadline.year,
        eff_sub_deadline.year,
    }
    if raw_s6d is not None and eff_s6d is not None:
        checked_years.update((raw_s6d.year, eff_s6d.year))

    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "ozp_plan_making",
        "verification_tier": VERIFICATION_TIER_PROVED,
        "regime_applied": regime,
        "in_scope": True,
        "first_exhibition_date": first_exh.isoformat(),
        "last_s7_amendment_exhibition_date": last_s7.isoformat() if last_s7 is not None else None,
        "anchor_exhibition_date": anchor_exh.isoformat(),
        "exhibition_months": exhibition_months,
        "raw_exhibition_expiry_date": raw_exh_exp.isoformat(),
        "effective_s6_representation_deadline": eff_s6_deadline.isoformat(),
        "s6_representation_rollover_applied": eff_s6_deadline > raw_exh_exp,
        "s6a_comment_stage_applies": s6a_applies,
        "s6_3a_compensation_filter_applies": s6_3a_applies,
        "submission_scope": submission_scope,
        "is_ura_cap563_s25_7_plan": is_ura,
        "partial_submission_permitted": partial_permitted,
        "partial_submission_valid": partial_valid,
        "scope_bar_reason": scope_bar_reason,
        "base_submission_months": base_m,
        "extension_authority": ext_auth,
        "extension_months_applied": ext_m,
        "max_extension_months": max_ext_m,
        "total_post_exhibition_months": total_post_m,
        "total_plan_making_months_from_anchor": total_from_anchor_m,
        "raw_submission_deadline": raw_sub_deadline.isoformat(),
        "effective_submission_deadline": eff_sub_deadline.isoformat(),
        "submission_rollover_applied": eff_sub_deadline > raw_sub_deadline,
        "actual_submission_date": actual_sub.isoformat() if actual_sub is not None else None,
        "submission_timely": sub_timely,
        "days_remaining_to_submit": days_rem,
        "days_overdue_to_submit": days_over,
        "s6c_proposed_amendment_inspection_start_date": s6c_start.isoformat() if s6c_start is not None else None,
        "raw_s6d_further_rep_deadline": raw_s6d.isoformat() if raw_s6d is not None else None,
        "effective_s6d_further_rep_deadline": eff_s6d.isoformat() if eff_s6d is not None else None,
        "s6d_rollover_applied": s6d_roll,
        "is_dpa_plan": is_dpa,
        "dpa_extension_months": dpa_ext_m,
        "dpa_base_expiry_date": dpa_base_exp.isoformat() if dpa_base_exp is not None else None,
        "dpa_effective_expiry_date": dpa_eff_exp.isoformat() if dpa_eff_exp is not None else None,
        "statutory_citation": citation,
        "lean_theorems": list(_OZP_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }
    mcp_server._apply_holiday_coverage_guard(
        receipt, tuple(sorted(checked_years)), mcp_server.load_holiday_coverage_years()
    )
    if receipt.get("holiday_coverage_complete") is False:
        receipt["lean_theorems"] = []
    return receipt


def _validate_app_procedure_keys(arguments: dict[str, Any], procedure: str) -> None:
    if procedure != "s12a_plan_amendment":
        for forbidden in ("applicant_category", "overlaps_relevant_draft_plan_amendment"):
            if forbidden in arguments:
                raise ValueError(f"Field '{forbidden}' is only allowed for procedure='s12a_plan_amendment'.")
    if procedure not in ("s12a_plan_amendment", "s16_planning_permission", "s17_review_hearing"):
        for forbidden in (
            "further_info_received_date",
            "further_info_exempted",
            "further_info_within_specified_period",
        ):
            if forbidden in arguments:
                raise ValueError(f"Field '{forbidden}' is not allowed for procedure='{procedure}'.")
    if "further_info_received_date" not in arguments:
        for forbidden in ("further_info_exempted", "further_info_within_specified_period"):
            if forbidden in arguments:
                raise ValueError(f"Field '{forbidden}' requires 'further_info_received_date'.")
    if procedure not in ("s17_review_apply", "s17_review_hearing"):
        for forbidden in ("underlying_application_date", "underlying_application_type"):
            if forbidden in arguments:
                raise ValueError(f"Field '{forbidden}' is not allowed for procedure='{procedure}'.")
    if procedure not in ("s17_review_apply", "s17b_appeal"):
        if "grounds_set_out" in arguments:
            raise ValueError(f"Field 'grounds_set_out' is not allowed for procedure='{procedure}'.")
    if procedure != "s17_review_hearing":
        if "hearing_notice_given_date" in arguments:
            raise ValueError("Field 'hearing_notice_given_date' is only allowed for procedure='s17_review_hearing'.")


def _eval_application_review_appeal(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    ara = facts["applications_reviews_appeals"]
    cites = facts["citations"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_weather: int = limits["max_weather_dates"]
    ord25_2004 = dt.date.fromisoformat(cutoffs["ord25_2004_commencement"])
    reform_2023 = dt.date.fromisoformat(cutoffs["reform_2023_commencement"])

    procedure = req_enum(arguments, "procedure", PROCEDURES)
    _validate_app_procedure_keys(arguments, procedure)

    anchor = _parse_strict_iso(arguments.get("anchor_date"), "anchor_date", min_year, max_year)
    action: dt.date | None = None
    if "action_date" in arguments:
        action = _parse_strict_iso(arguments.get("action_date"), "action_date", min_year, max_year)
        if action < anchor:
            raise ValueError("action_date must be >= anchor_date.")

    applicant_category: str | None = None
    overlaps_draft: bool | None = None
    if procedure == "s12a_plan_amendment":
        if "applicant_category" not in arguments:
            raise ValueError("Missing required field 'applicant_category' for procedure='s12a_plan_amendment'.")
        applicant_category = req_enum(arguments, "applicant_category", S12A_APPLICANT_CATEGORIES)
        overlaps_draft = req_bool(arguments, "overlaps_relevant_draft_plan_amendment", default=False)

    fi_date: dt.date | None = None
    fi_exempted = False
    fi_in_period = True
    if "further_info_received_date" in arguments:
        fi_date = _parse_strict_iso(
            arguments.get("further_info_received_date"), "further_info_received_date", min_year, max_year
        )
        if fi_date < anchor:
            raise ValueError("further_info_received_date must be >= anchor_date.")
        if action is not None and fi_date > action:
            raise ValueError("further_info_received_date must be <= action_date.")
        fi_exempted = req_bool(arguments, "further_info_exempted", default=False)
        fi_in_period = req_bool(arguments, "further_info_within_specified_period", default=True)

    underlying_date: dt.date | None = None
    underlying_type = "s16"
    if procedure in ("s17_review_apply", "s17_review_hearing"):
        if "underlying_application_date" in arguments:
            underlying_date = _parse_strict_iso(
                arguments.get("underlying_application_date"), "underlying_application_date", min_year, max_year
            )
            if underlying_date > anchor:
                raise ValueError("underlying_application_date must be <= anchor_date.")
        underlying_type = req_enum(arguments, "underlying_application_type", UNDERLYING_APP_TYPES, default="s16")

    grounds_set_out: bool | None = None
    if procedure in ("s17_review_apply", "s17b_appeal"):
        grounds_set_out = req_bool(arguments, "grounds_set_out", default=True)

    notice_given: dt.date | None = None
    if "hearing_notice_given_date" in arguments:
        if action is None:
            raise ValueError("hearing_notice_given_date requires action_date.")
        notice_given = _parse_strict_iso(
            arguments.get("hearing_notice_given_date"), "hearing_notice_given_date", min_year, max_year
        )
        if notice_given > action:
            raise ValueError("hearing_notice_given_date must be <= action_date.")

    weather = _parse_weather_dates(arguments, max_weather, min_year, max_year)
    governing = underlying_date if underlying_date is not None else anchor

    if anchor < ord25_2004 or governing < ord25_2004:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "application_review_appeal",
            "procedure": procedure,
            "verification_tier": VERIFICATION_TIER_STEP_DOWN,
            "regime_applied": "pre_2005_ord25_2004_out_of_scope",
            "in_scope": False,
            "anchor_date": anchor.isoformat(),
            "governing_cutoff_date": governing.isoformat(),
            "effective_clock_anchor_date": None,
            "further_info_received_date": fi_date.isoformat() if fi_date is not None else None,
            "further_info_accepted": None,
            "further_info_clock_reset_applied": False,
            "fi_specified_period_bar_applies": None,
            "statutory_period_unit": None,
            "statutory_period_value": None,
            "public_comment_days": None,
            "applicant_category": applicant_category,
            "eligible_person_restriction_applies": None,
            "applicant_eligible": None,
            "overlaps_relevant_draft_plan_amendment": overlaps_draft,
            "grounds_set_out": grounds_set_out,
            "mandatory_refusal_no_grounds": None,
            "application_admissible": None,
            "bar_reason": None,
            "raw_deadline_date": None,
            "effective_deadline_date": None,
            "rollover_applied": None,
            "action_date": action.isoformat() if action is not None else None,
            "action_timely": None,
            "days_remaining": None,
            "days_overdue": None,
            "hearing_notice_given_date": notice_given.isoformat() if notice_given is not None else None,
            "hearing_notice_days_given": None,
            "hearing_notice_14d_compliant": None,
            "statutory_citation": cites["pre_2005_out_of_scope"],
            "lean_theorems": [],
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    post_2023 = governing >= reform_2023
    regime = "post_2023_reform_cap131" if post_2023 else "pre_2023_pre_amended_cap131"
    holidays = mcp_server.load_holidays()

    fi_bar_applies: bool | None = None
    fi_accepted: bool | None = None
    fi_reset = False
    eff_anchor = anchor
    if procedure in ("s12a_plan_amendment", "s16_planning_permission", "s17_review_hearing"):
        fi_bar_applies = post_2023
        if fi_date is not None:
            fi_accepted = (not fi_bar_applies) or fi_in_period
            if fi_accepted and (not fi_exempted):
                eff_anchor = fi_date
                fi_reset = True

    pub_comment_days_cfg: int = ara["public_comment_days"]
    elig_restriction: bool | None = None
    applicant_eligible: bool | None = None
    mandatory_refusal: bool | None = None
    admissible = True
    bar_reason: str | None = None
    public_comment_days = 0
    period_unit = "months"
    period_val = 0
    citation = ""

    if procedure == "s12a_plan_amendment":
        period_unit = "months"
        period_val = (
            ara["s12a_post_2023_consideration_months"]
            if post_2023
            else ara["s12a_pre_2023_consideration_months"]
        )
        public_comment_days = 0 if post_2023 else pub_comment_days_cfg
        elig_restriction = post_2023
        applicant_eligible = (not post_2023) or (applicant_category != "other_non_owner_without_consent")
        if not applicant_eligible:
            admissible = False
            bar_reason = "ineligible_applicant_s12a_1_25"
        elif overlaps_draft is True:
            admissible = False
            bar_reason = "overlaps_relevant_draft_plan_s12a_2"
        raw_deadline = _add_months_clamped(eff_anchor, period_val)
        citation = cites["s12a_post_2023"] if post_2023 else cites["s12a_pre_2023"]
    elif procedure == "s16_planning_permission":
        period_unit = "months"
        period_val = ara["s16_consideration_months"]
        public_comment_days = pub_comment_days_cfg
        raw_deadline = _add_months_clamped(eff_anchor, period_val)
        citation = cites["s16"]
    elif procedure == "s16a_class_b_amendment":
        period_unit = "months"
        period_val = ara["s16a_consideration_months"]
        public_comment_days = 0
        raw_deadline = _add_months_clamped(eff_anchor, period_val)
        citation = cites["s16a"]
    elif procedure == "s17_review_apply":
        period_unit = "days"
        period_val = ara["s17_review_apply_days"]
        public_comment_days = 0
        mandatory_refusal = post_2023 and (grounds_set_out is False)
        if mandatory_refusal:
            admissible = False
            bar_reason = "missing_review_grounds_s17_1b"
        raw_deadline = eff_anchor + dt.timedelta(days=period_val)
        citation = cites["s17_review_apply"]
    elif procedure == "s17_review_hearing":
        period_unit = "months"
        period_val = ara["s17_review_hearing_months"]
        public_comment_days = pub_comment_days_cfg if underlying_type == "s16" else 0
        raw_deadline = _add_months_clamped(eff_anchor, period_val)
        citation = cites["s17_review_hearing"]
    else:
        period_unit = "days"
        period_val = ara["s17b_appeal_days"]
        public_comment_days = 0
        if grounds_set_out is False:
            admissible = False
            bar_reason = "missing_appeal_grounds_s17b_1"
        raw_deadline = eff_anchor + dt.timedelta(days=period_val)
        citation = cites["s17b_appeal"]

    eff_deadline = _rollover_open_day(raw_deadline, holidays, weather)

    action_timely: bool | None = None
    days_rem: int | None = None
    days_over: int | None = None
    if action is not None:
        action_timely = action <= eff_deadline
        delta = (eff_deadline - action).days
        days_rem = delta if delta >= 0 else 0
        days_over = (-delta) if delta < 0 else 0

    notice_days_given: int | None = None
    notice_14d_ok: bool | None = None
    if notice_given is not None and action is not None:
        notice_days_given = (action - notice_given).days
        notice_14d_ok = notice_days_given >= ara["s17_hearing_notice_days"]

    checked_years = (raw_deadline.year, eff_deadline.year)
    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "application_review_appeal",
        "procedure": procedure,
        "verification_tier": VERIFICATION_TIER_PROVED,
        "regime_applied": regime,
        "in_scope": True,
        "anchor_date": anchor.isoformat(),
        "governing_cutoff_date": governing.isoformat(),
        "effective_clock_anchor_date": eff_anchor.isoformat(),
        "further_info_received_date": fi_date.isoformat() if fi_date is not None else None,
        "further_info_accepted": fi_accepted,
        "further_info_clock_reset_applied": fi_reset,
        "fi_specified_period_bar_applies": fi_bar_applies,
        "statutory_period_unit": period_unit,
        "statutory_period_value": period_val,
        "public_comment_days": public_comment_days,
        "applicant_category": applicant_category,
        "eligible_person_restriction_applies": elig_restriction,
        "applicant_eligible": applicant_eligible,
        "overlaps_relevant_draft_plan_amendment": overlaps_draft,
        "grounds_set_out": grounds_set_out,
        "mandatory_refusal_no_grounds": mandatory_refusal,
        "application_admissible": admissible,
        "bar_reason": bar_reason,
        "raw_deadline_date": raw_deadline.isoformat(),
        "effective_deadline_date": eff_deadline.isoformat(),
        "rollover_applied": eff_deadline > raw_deadline,
        "action_date": action.isoformat() if action is not None else None,
        "action_timely": action_timely,
        "days_remaining": days_rem,
        "days_overdue": days_over,
        "hearing_notice_given_date": notice_given.isoformat() if notice_given is not None else None,
        "hearing_notice_days_given": notice_days_given,
        "hearing_notice_14d_compliant": notice_14d_ok,
        "statutory_citation": citation,
        "lean_theorems": list(_APP_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }
    mcp_server._apply_holiday_coverage_guard(
        receipt, tuple(sorted(set(checked_years))), mcp_server.load_holiday_coverage_years()
    )
    if receipt.get("holiday_coverage_complete") is False:
        receipt["lean_theorems"] = []
    return receipt


def _validate_enforcement_keys(arguments: dict[str, Any], offence_kind: str) -> None:
    is_s23 = offence_kind in S23_OFFENCE_KINDS
    is_flat_level = offence_kind in ("s22_8_info_notice_offence", "s17c_appeal_board_contempt")

    if not is_s23:
        for forbidden in (
            "area_kind",
            "continuing_non_compliance_days",
            "notice_compliance_date",
            "compliance_or_charge_date",
        ):
            if forbidden in arguments:
                raise ValueError(f"Field '{forbidden}' is only allowed for s23_* notice offences.")
    if is_flat_level:
        if "conviction_tier" in arguments:
            raise ValueError(f"Field 'conviction_tier' is not allowed for offence_kind='{offence_kind}'.")
    else:
        if "conviction_tier" not in arguments:
            raise ValueError(f"Missing required field 'conviction_tier' for offence_kind='{offence_kind}'.")

    if offence_kind != "s23_reinstatement_notice":
        for forbidden in ("notice_served_date", "s24_review_applied"):
            if forbidden in arguments:
                raise ValueError(f"Field '{forbidden}' is only allowed for offence_kind='s23_reinstatement_notice'.")

    if "notice_served_date" not in arguments and "severe_weather_dates" in arguments:
        raise ValueError("Field 'severe_weather_dates' in enforcement_fines requires 'notice_served_date'.")

    has_ncd = "notice_compliance_date" in arguments
    has_ccd = "compliance_or_charge_date" in arguments
    if has_ncd != has_ccd:
        raise ValueError("notice_compliance_date and compliance_or_charge_date must be supplied together.")
    if has_ncd and "continuing_non_compliance_days" in arguments:
        raise ValueError(
            "continuing_non_compliance_days cannot be combined with notice_compliance_date/compliance_or_charge_date."
        )


def _eval_enforcement_fines(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    enf = facts["enforcement"]
    cites = facts["citations"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_weather: int = limits["max_weather_dates"]
    max_days: int = limits["max_continuing_days"]

    ord25_2004 = dt.date.fromisoformat(cutoffs["ord25_2004_commencement"])
    material_date = dt.date.fromisoformat(cutoffs["regulated_area_material_date"])
    reform_2023 = dt.date.fromisoformat(cutoffs["reform_2023_commencement"])

    offence_kind = req_enum(arguments, "offence_kind", OFFENCE_KINDS)
    _validate_enforcement_keys(arguments, offence_kind)

    offence_date = _parse_strict_iso(arguments.get("offence_date"), "offence_date", min_year, max_year)
    is_s23 = offence_kind in S23_OFFENCE_KINDS
    area_kind: str | None = None
    if is_s23:
        area_kind = req_enum(arguments, "area_kind", AREA_KINDS, default="dpa_or_s20_7")

    is_regulated_context = (offence_kind == "s21f_2_regulated_area_ud") or (
        is_s23 and area_kind == "regulated_area_nt"
    )
    if "use_commenced_date" in arguments and not is_regulated_context:
        raise ValueError(
            "Field 'use_commenced_date' is only allowed for s21f_2_regulated_area_ud or s23_* in regulated_area_nt."
        )

    use_commenced: dt.date | None = None
    if "use_commenced_date" in arguments:
        use_commenced = _parse_strict_iso(
            arguments.get("use_commenced_date"), "use_commenced_date", min_year, max_year
        )
        if use_commenced > offence_date:
            raise ValueError("use_commenced_date must be <= offence_date.")

    conviction_tier: str | None = None
    if offence_kind not in ("s22_8_info_notice_offence", "s17c_appeal_board_contempt"):
        conviction_tier = req_enum(arguments, "conviction_tier", CONVICTION_TIERS)

    notice_served: dt.date | None = None
    s24_review_applied = False
    if offence_kind == "s23_reinstatement_notice":
        if "notice_served_date" in arguments:
            notice_served = _parse_strict_iso(
                arguments.get("notice_served_date"), "notice_served_date", min_year, max_year
            )
        s24_review_applied = req_bool(arguments, "s24_review_applied", default=False)

    notice_comp: dt.date | None = None
    comp_or_charge: dt.date | None = None
    cont_days = 0
    notice_breached: bool | None = None
    if is_s23:
        if "notice_compliance_date" in arguments:
            notice_comp = _parse_strict_iso(
                arguments.get("notice_compliance_date"), "notice_compliance_date", min_year, max_year
            )
            comp_or_charge = _parse_strict_iso(
                arguments.get("compliance_or_charge_date"), "compliance_or_charge_date", min_year, max_year
            )
            if notice_served is not None and notice_comp < notice_served:
                raise ValueError("notice_compliance_date must be >= notice_served_date.")
            if notice_served is not None and comp_or_charge < notice_served:
                raise ValueError("compliance_or_charge_date must be >= notice_served_date.")
            if comp_or_charge > notice_comp:
                notice_breached = True
                cont_days = (comp_or_charge - notice_comp).days
                if cont_days > max_days:
                    raise ValueError(f"Derived continuing non-compliance days exceeds maximum {max_days}.")
            else:
                notice_breached = False
                cont_days = 0
        else:
            cont_days = req_int(arguments, "continuing_non_compliance_days", default=0, min_val=0, max_val=max_days)
            notice_breached = True

    weather = _parse_weather_dates(arguments, max_weather, min_year, max_year)
    enf_dates = [offence_date]
    for d_opt in (notice_served, notice_comp, comp_or_charge):
        if d_opt is not None:
            enf_dates.append(d_opt)
    earliest_enf_date = min(enf_dates)
    reg_in_force = earliest_enf_date >= reform_2023

    if earliest_enf_date < ord25_2004:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "enforcement_fines",
            "offence_kind": offence_kind,
            "verification_tier": VERIFICATION_TIER_STEP_DOWN,
            "regime_applied": "pre_2005_ord25_2004_out_of_scope",
            "in_scope": False,
            "offence_date": offence_date.isoformat(),
            "area_kind": area_kind,
            "regulated_area_regime_in_force": False,
            "conviction_tier": conviction_tier,
            "enforcement_applicable": None,
            "inapplicability_reason": None,
            "use_commenced_date": use_commenced.isoformat() if use_commenced is not None else None,
            "pre_material_date_use_defence": None,
            "notice_served_date": notice_served.isoformat() if notice_served is not None else None,
            "s23_3_earliest_valid_compliance_date": None,
            "notice_compliance_date": notice_comp.isoformat() if notice_comp is not None else None,
            "compliance_or_charge_date": comp_or_charge.isoformat() if comp_or_charge is not None else None,
            "reinstatement_notice_period_valid": None,
            "s24_1_review_raw_deadline": None,
            "s24_1_review_effective_deadline": None,
            "s24_1_review_rollover_applied": None,
            "notice_suspended_under_s24_4": s24_review_applied,
            "notice_breached": notice_breached,
            "daily_fine_applicable": is_s23,
            "continuing_non_compliance_days": cont_days,
            "base_fine_cents": None,
            "daily_fine_rate_cents": None,
            "daily_fine_total_cents": None,
            "max_total_fine_cents": None,
            "statutory_citation": cites["pre_2005_out_of_scope"],
            "lean_theorems": [],
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    regime = (
        "post_2023_dpa_and_regulated_area_enforcement"
        if reg_in_force
        else "pre_2023_dpa_enforcement"
    )

    pre_mat_defence: bool | None = None
    if is_regulated_context and use_commenced is not None:
        pre_mat_defence = use_commenced < material_date

    s23_3_earliest: dt.date | None = None
    rein_valid: bool | None = None
    s24_raw: dt.date | None = None
    s24_eff: dt.date | None = None
    s24_roll: bool | None = None
    uses_holidays = False
    if notice_served is not None:
        uses_holidays = True
        holidays = mcp_server.load_holidays()
        s23_3_earliest = notice_served + dt.timedelta(days=enf["s23_3_reinstatement_min_days"])
        if notice_comp is not None:
            rein_valid = notice_comp >= s23_3_earliest
        s24_raw = notice_served + dt.timedelta(days=enf["s24_1_reinstatement_review_days"])
        s24_eff = _rollover_open_day(s24_raw, holidays, weather)
        s24_roll = s24_eff > s24_raw

    enforcement_applicable = True
    inapp_reason: str | None = None

    if is_s23 and area_kind == "urban_hk_kln_new_kln":
        enforcement_applicable = False
        inapp_reason = "urban_hk_kln_new_kln_excluded_s21a_2_a"
    elif is_regulated_context and (not reg_in_force):
        enforcement_applicable = False
        inapp_reason = "regulated_area_not_in_force_pre_2023_09_01"
    elif pre_mat_defence is True:
        enforcement_applicable = False
        inapp_reason = "pre_material_date_use_defence_s1a_s21f_s23_9_ba"
    elif rein_valid is False:
        enforcement_applicable = False
        inapp_reason = "invalid_reinstatement_notice_under_30_days_s23_3"
    elif s24_review_applied:
        enforcement_applicable = False
        inapp_reason = "reinstatement_notice_suspended_pending_s24_review"

    first_base: int = enf["first_conviction_fine_cents"]
    first_daily: int = enf["first_conviction_daily_fine_cents"]
    sub_base: int = enf["subsequent_conviction_fine_cents"]
    sub_daily: int = enf["subsequent_conviction_daily_fine_cents"]

    if not enforcement_applicable:
        base_fine = 0
        daily_rate = 0
        daily_total = 0
        max_total = 0
    elif offence_kind == "s22_8_info_notice_offence":
        base_fine = enf["s22_8_level6_fine_cents"]
        daily_rate = 0
        daily_total = 0
        max_total = base_fine
    elif offence_kind == "s17c_appeal_board_contempt":
        base_fine = enf["s17c_level5_fine_cents"]
        daily_rate = 0
        daily_total = 0
        max_total = base_fine
    elif offence_kind in DIRECT_UD_OFFENCE_KINDS:
        base_fine = first_base if conviction_tier == "first" else sub_base
        daily_rate = 0
        daily_total = 0
        max_total = base_fine
    elif notice_breached is False:
        base_fine = 0
        daily_rate = 0
        daily_total = 0
        max_total = 0
    else:
        base_fine = first_base if conviction_tier == "first" else sub_base
        daily_rate = first_daily if conviction_tier == "first" else sub_daily
        daily_total = daily_rate * cont_days
        max_total = base_fine + daily_total

    if is_s23:
        citation = cites["s23_enforcement"]
    elif offence_kind == "s20_8_former_dpa_ozp_ud":
        citation = cites["s20_8_ud"]
    elif offence_kind == "s21_2_dpa_ud":
        citation = cites["s21_2_ud"]
    elif offence_kind == "s21f_2_regulated_area_ud":
        citation = cites["s21f_2_ud"]
    elif offence_kind == "s22_8_info_notice_offence":
        citation = cites["s22_8_info"]
    else:
        citation = cites["s17c_contempt"]

    prov = [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)] if uses_holidays else [fact_pin_for(FACT_FILE)]
    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "enforcement_fines",
        "offence_kind": offence_kind,
        "verification_tier": VERIFICATION_TIER_PROVED,
        "regime_applied": regime,
        "in_scope": True,
        "offence_date": offence_date.isoformat(),
        "area_kind": area_kind,
        "regulated_area_regime_in_force": reg_in_force,
        "conviction_tier": conviction_tier,
        "enforcement_applicable": enforcement_applicable,
        "inapplicability_reason": inapp_reason,
        "use_commenced_date": use_commenced.isoformat() if use_commenced is not None else None,
        "pre_material_date_use_defence": pre_mat_defence,
        "notice_served_date": notice_served.isoformat() if notice_served is not None else None,
        "s23_3_earliest_valid_compliance_date": s23_3_earliest.isoformat() if s23_3_earliest is not None else None,
        "notice_compliance_date": notice_comp.isoformat() if notice_comp is not None else None,
        "compliance_or_charge_date": comp_or_charge.isoformat() if comp_or_charge is not None else None,
        "reinstatement_notice_period_valid": rein_valid,
        "s24_1_review_raw_deadline": s24_raw.isoformat() if s24_raw is not None else None,
        "s24_1_review_effective_deadline": s24_eff.isoformat() if s24_eff is not None else None,
        "s24_1_review_rollover_applied": s24_roll,
        "notice_suspended_under_s24_4": s24_review_applied,
        "notice_breached": notice_breached,
        "daily_fine_applicable": is_s23,
        "continuing_non_compliance_days": cont_days,
        "base_fine_cents": base_fine,
        "daily_fine_rate_cents": daily_rate,
        "daily_fine_total_cents": daily_total,
        "max_total_fine_cents": max_total,
        "statutory_citation": citation,
        "lean_theorems": list(_ENF_THEOREMS),
        "fact_provenance": prov,
    }
    if uses_holidays and s24_raw is not None and s24_eff is not None:
        mcp_server._apply_holiday_coverage_guard(
            receipt, tuple(sorted({s24_raw.year, s24_eff.year})), mcp_server.load_holiday_coverage_years()
        )
        if receipt.get("holiday_coverage_complete") is False:
            receipt["lean_theorems"] = []
    return receipt


def handle_cap131_town_planning(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    mode = req_enum(arguments, "mode", MODES)
    _reject_nulls_and_unknown_keys(arguments, mode)
    facts = load_fact_json(FACT_FILE)
    if mode == "ozp_plan_making":
        return _eval_ozp_plan_making(arguments, facts)
    if mode == "application_review_appeal":
        return _eval_application_review_appeal(arguments, facts)
    return _eval_enforcement_fines(arguments, facts)


HANDLERS = {
    "hk_cap131_town_planning_eval": handle_cap131_town_planning,
}
