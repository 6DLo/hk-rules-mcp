"""Clean-room Cap. 123 Buildings Ordinance Minor Works Control System (Cap. 123N) & s. 40 / s. 47 evaluator.

Covers three disjoint statutory modes (distinct from Cap. 123 Part 2A MBIS/MWIS & Cap. 572 in
`hk_building_safety_eval`):
1. `minor_works_simplified` — Cap. 123 ss. 4A, 9AA, 14(1), 14AA & Cap. 123N Building (Minor Works)
   Regulation (L.N. 51 of 2009; commenced 2010-12-31 via Ord. No. 20 of 2008 / L.N. 118 of 2010 &
   L.N. 119 of 2010) ss. 27, 28, 30-36, 58:
   - Class I & Class II BOTH require not less than 7 calendar days' prior commencement notice
     (Forms MW01 / s. 30 and MW03 / s. 33; backward window does not extend forward under Cap. 1 s. 71);
     Class III requires no pre-commencement notice.
   - ALL three classes (I, II, III) require completion certification within 14 days after completion
     (MW02 ss. 31/32, MW04 ss. 34/35, MW05 s. 36; Cap. 1 s. 71(1)(b) holiday/Sunday/weather rollover).
   - Prescribed Building Professional (PBP) required for Class I only (s. 4A(2) / Cap. 123N s. 27);
     Prescribed Registered Contractor (PRC) required for all three classes (s. 9AA(2) / Cap. 123N s. 28).
   - Separate statutory contravention counts under Cap. 123 s. 40(1AB) (0, 1, or 2 counts x Level 6
     HK$100,000) and Cap. 123N s. 58 (0, 1, or 2 counts x Level 5 HK$50,000).
2. `s40_penalty_ceiling` — Cap. 123 s. 40 & Cap. 123N s. 58 statutory maximum fines, imprisonment,
   and continuing daily fines with effective-date routing (`2004-12-31` Ord. No. 15 of 2004;
   `2010-12-31` Ord. No. 20 of 2008 / L.N. 118 of 2010 & L.N. 119 of 2010):
   - `s. 40(1AA)` (s. 14(1) UBW without approval): HK$400,000 + 24m + HK$20,000/day (`knowingly`)
   - `s. 40(1BA)` (s. 24(1) UBW removal order): HK$200,000 + 12m + HK$20,000/day (reasonable excuse)
   - `s. 40(1B)` (s. 26(1)/26A/27A/27C/28 orders): Level 5 HK$50,000 + 12m + HK$5,000/day (reasonable excuse)
   - `s. 40(1BB)` (s. 24AA(1) minor works order): Level 5 HK$50,000 + 3m + HK$5,000/day (reasonable excuse)
   - `s. 40(1AB)` (failure to appoint PBP/PRC): Level 6 HK$100,000, 0m, HK$0/day (`knowingly`)
   - `s. 40(2E)` (RMWC/RSC outside registered class/type/item): Level 6 HK$100,000 + 6m + HK$5,000/day
   - `s. 40(2G)` (unregistered minor works execution): Level 6 HK$100,000 + 6m + HK$5,000/day (reasonable excuse)
   - `Cap. 123N s. 58` (ss. 30-36 submission default): Level 5 HK$50,000, 0m, HK$0/day (reasonable excuse)
   Pre-2004-12-31 dates on Ord. No. 15 of 2004 offences honestly step down to `tier1_official_vectors`.
3. `appeal_window_s47` — Cap. 123 ss. 44(1)-(4) & 47 strict non-extendable 21-day Notice of Appeal
   deadline after notification is sent (enforcement suspended pending appeal ONLY where the appealed
   decision requires the carrying out of works under s. 44(2)(a) AND no s. 44(3) emergency notice is
   served; s. 44(4) renders the emergency decision non-appealable), plus Cap. 123L Building (Appeal)
   Regulation ss. 4(1), 11 & 13 Statement of Particulars within 28 days beginning on the date Notice of
   Appeal is given (inclusive of day 1, extendable by Chairman/Tribunal), both with Cap. 1 s. 71(1)(b)
   Sunday/holiday/severe-weather rollover.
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
TOOL_NAME = "hk_cap123_minor_works_penalties_eval"
RULE_ID = "property.cap123.buildings_minor_works_penalties"
FACT_FILE = "facts/cap123_buildings_minor_works_penalties.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
VERIFICATION_TIER_PROVED = "tier3_lean4_proved"
VERIFICATION_TIER_STEP_DOWN = "tier1_official_vectors"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap123_s40_2004_penalties": "2004-12-31",
    "cap123n_mwcs_commencement": "2010-12-31",
}

MODES: tuple[str, ...] = (
    "minor_works_simplified",
    "s40_penalty_ceiling",
    "appeal_window_s47",
)

MINOR_WORKS_CLASSES: tuple[str, ...] = (
    "class_i",
    "class_ii",
    "class_iii",
)

OFFENCE_CATEGORIES: tuple[str, ...] = (
    "s40_1aa_ubw_no_approval",
    "s40_1ba_s24_removal_order",
    "s40_1b_s26_s27a_s28_order",
    "s40_1bb_s24aa_minor_works_order",
    "s40_1ab_mwcs_failure_to_appoint",
    "s40_2e_mwcs_outside_registration",
    "s40_2g_mwcs_unregistered_execution",
    "cap123n_s58_submission_default",
)

_ALLOWED_KEYS_BY_MODE: dict[str, frozenset[str]] = {
    "minor_works_simplified": frozenset(
        {
            "mode",
            "minor_works_class",
            "is_demolition",
            "commencement_date",
            "pbp_appointed",
            "prc_appointed",
            "commencement_notice_date",
            "completion_date",
            "completion_submission_date",
            "severe_weather_dates",
        }
    ),
    "s40_penalty_ceiling": frozenset(
        {
            "mode",
            "offence_category",
            "offence_date",
            "continuing_days",
            "has_reasonable_excuse",
        }
    ),
    "appeal_window_s47": frozenset(
        {
            "mode",
            "notification_sent_date",
            "notice_of_appeal_received_date",
            "decision_requires_works",
            "s44_3_emergency_notice_served",
            "statement_of_particulars_date",
            "chairman_sop_extension_days",
            "severe_weather_dates",
        }
    ),
}

_REQUIRED_KEYS_BY_MODE: dict[str, tuple[str, ...]] = {
    "minor_works_simplified": (
        "minor_works_class",
        "is_demolition",
        "commencement_date",
        "pbp_appointed",
        "prc_appointed",
    ),
    "s40_penalty_ceiling": (
        "offence_category",
        "offence_date",
        "continuing_days",
    ),
    "appeal_window_s47": (
        "notification_sent_date",
        "notice_of_appeal_received_date",
    ),
}

MODE1_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_pre_2010_requires_s14_approval",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_class1_and_class2_require_7d_prior_notice",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_class3_no_prior_notice_and_all_classes_14d_completion",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_class1_requires_pbp_and_all_classes_require_prc",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_commencement_notice_timely_iff_7d_lead",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_completion_days_remaining_overdue_partition",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.mwcs_contravention_count_fine_conservation",
)

MODE2_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_mwcs_offences_inactive_before_2010",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_pre_2004_legacy_steps_down_tier1",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_total_fine_conservation_and_monotone",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_reasonable_excuse_zeros_applicable_not_knowingly",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_1aa_and_1ba_strictly_dominate_1b_and_1bb",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s40_non_continuing_offences_ignore_continuing_days",
)

MODE3_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_appeal_window_never_extendable",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s44_2_3_suspension_requires_timely_works_and_no_emergency",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_appeal_timely_iff_le_effective_deadline",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_appeal_days_remaining_overdue_partition",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_late_appeal_bars_sop",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.cap123l_s4_sop_inclusive_28d_and_extension_monotone",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.s47_non_holiday_saturday_does_not_roll",
    "HKRules.Rules.Cap123.BuildingsMinorWorksPenalties.holiday_coverage_stepdown_honesty",
)

_ISO_STRICT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_ROLLOVER_FUEL = 366

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL_NAME,
        "description": (
            "Evaluate Hong Kong Buildings Ordinance (Cap. 123) Minor Works Control System Classes I-III "
            "(Cap. 123 s. 14AA & Cap. 123N ss. 27-36, 58: 7-day prior notice for both Class I and Class II, "
            "14-day post-completion certification for Classes I-III, PBP/PRC appointments, separate contravention "
            "counts under s. 40(1AB) and Cap. 123N s. 58), s. 40 & Cap. 123N s. 58 criminal penalty ceilings "
            "(s. 40(1AA) HK$400k/2y + HK$20k/d, s. 40(1BA) s. 24(1) HK$200k/1y + HK$20k/d, s. 40(1B) "
            "s. 26(1)/27A/28 Level 5/1y + HK$5k/d, s. 40(1BB) s. 24AA(1) Level 5/3m + HK$5k/d, "
            "s. 40(1AB)/(2E)/(2G), Cap. 123N s. 58), and s. 47 strict 21-day appeal window with s. 44(2)-(3) "
            "stay/emergency rules plus Cap. 123L ss. 4, 11 & 13 28-day Statement of Particulars with "
            "Cap. 1 s. 71(1)(b) rollover. Amounts in HK cents."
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
                        "Evaluation mode: minor_works_simplified (Cap. 123N Classes I-III appointments & deadlines), "
                        "s40_penalty_ceiling (Cap. 123 s. 40 & Cap. 123N s. 58 maximum fines/imprisonment), or "
                        "appeal_window_s47 (Cap. 123 ss. 44 & 47 21d appeal notice & Cap. 123L ss. 4/11/13 28d SoP). "
                        "Cross-mode fields are rejected."
                    ),
                },
                "minor_works_class": {
                    "type": "string",
                    "enum": list(MINOR_WORKS_CLASSES),
                    "description": "Minor works class under Cap. 123N (minor_works_simplified mode).",
                },
                "is_demolition": {
                    "type": "boolean",
                    "description": (
                        "True if the minor works are demolition works (routes Cap. 123N s. 32 vs s. 31 for Class I, "
                        "and s. 35 vs s. 34 for Class II; minor_works_simplified mode)."
                    ),
                },
                "commencement_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD actual or planned commencement date (1900..2100; minor_works_simplified).",
                },
                "pbp_appointed": {
                    "type": "boolean",
                    "description": "Whether a Prescribed Building Professional (AP/RSE/RGE) is appointed (minor_works_simplified).",
                },
                "prc_appointed": {
                    "type": "boolean",
                    "description": "Whether a Prescribed Registered Contractor (RGBC/RSC/RMWC) is appointed (minor_works_simplified).",
                },
                "commencement_notice_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": (
                        "Optional strict YYYY-MM-DD date Form MW01/MW03 notice was received by BD "
                        "(Class I and Class II only; rejected for Class III)."
                    ),
                },
                "completion_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional strict YYYY-MM-DD completion date (>= commencement_date; minor_works_simplified).",
                },
                "completion_submission_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": (
                        "Optional strict YYYY-MM-DD date completion certificate (MW02/MW04/MW05) was submitted "
                        "(requires completion_date; minor_works_simplified)."
                    ),
                },
                "offence_category": {
                    "type": "string",
                    "enum": list(OFFENCE_CATEGORIES),
                    "description": "Statutory offence category under Cap. 123 s. 40 or Cap. 123N s. 58 (s40_penalty_ceiling).",
                },
                "offence_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD offence or continuing-offence start date (1900..2100; s40_penalty_ceiling).",
                },
                "continuing_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 36500,
                    "description": "Number of days the offence is proved to have continued (0..36500; s40_penalty_ceiling).",
                },
                "has_reasonable_excuse": {
                    "type": "boolean",
                    "description": (
                        "Optional boolean (default false): whether statutory reasonable excuse is proved "
                        "(applies only to without-reasonable-excuse offences; s40_penalty_ceiling)."
                    ),
                },
                "notification_sent_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": (
                        "Strict YYYY-MM-DD date notification of the Building Authority decision/order was sent "
                        "(not received; appeal_window_s47)."
                    ),
                },
                "notice_of_appeal_received_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": (
                        "Strict YYYY-MM-DD date written Notice of Appeal was received by the Secretary to the "
                        "Appeal Tribunal (>= notification_sent_date; appeal_window_s47)."
                    ),
                },
                "decision_requires_works": {
                    "type": "boolean",
                    "description": (
                        "Optional boolean (default true): whether the appealed Building Authority decision requires "
                        "the carrying out of works under Cap. 123 s. 44(2)(a) (stay applies only if true; appeal_window_s47)."
                    ),
                },
                "s44_3_emergency_notice_served": {
                    "type": "boolean",
                    "description": (
                        "Optional boolean (default false): whether the Building Authority served an emergency "
                        "notice under Cap. 123 s. 44(3), overriding the s. 44(2) stay (non-appealable under s. 44(4); "
                        "appeal_window_s47)."
                    ),
                },
                "statement_of_particulars_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": (
                        "Optional strict YYYY-MM-DD date Statement of Particulars (Cap. 123L s. 4) was furnished "
                        "(>= notice_of_appeal_received_date; appeal_window_s47)."
                    ),
                },
                "chairman_sop_extension_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 3650,
                    "description": (
                        "Optional integer (default 0, 0..3650): additional days granted by the Tribunal/Chairman "
                        "for furnishing Statement of Particulars under Cap. 123L ss. 4(1) & 13 (appeal_window_s47)."
                    ),
                },
                "severe_weather_dates": {
                    "type": "array",
                    "maxItems": 62,
                    "items": {
                        "type": "string",
                        "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    },
                    "description": (
                        "Optional list (<= 62 items) of strict YYYY-MM-DD gale (T8+) or black rainstorm warning "
                        "dates for Cap. 1 s. 71(1)(b) forward deadline rollover (minor_works_simplified with "
                        "completion_date, or appeal_window_s47)."
                    ),
                },
            },
        },
    }
]


def _reject_explicit_nulls(arguments: dict[str, Any]) -> None:
    for key, val in arguments.items():
        if val is None:
            raise ValueError(f"Omit optional field {key!r} instead of passing null.")


def _req_canonical_iso_date(raw: Any, field: str, min_year: int, max_year: int) -> dt.date:
    if not isinstance(raw, str) or not _ISO_STRICT_RE.match(raw):
        raise ValueError(f"Field {field!r} must be a canonical ASCII YYYY-MM-DD string with no whitespace.")
    parsed = req_iso_date(raw, field)
    if parsed.isoformat() != raw:
        raise ValueError(f"Field {field!r} must be a canonical YYYY-MM-DD date.")
    if parsed.year < min_year or parsed.year > max_year:
        raise ValueError(f"Field {field!r} year must be between {min_year} and {max_year}.")
    return parsed


def _parse_weather_dates(
    arguments: dict[str, Any], max_weather: int, min_year: int, max_year: int
) -> frozenset[str]:
    if "severe_weather_dates" not in arguments:
        return frozenset()
    raw = arguments["severe_weather_dates"]
    if not isinstance(raw, list):
        raise ValueError("Field 'severe_weather_dates' must be a list of YYYY-MM-DD date strings.")
    if len(raw) > max_weather:
        raise ValueError(f"Field 'severe_weather_dates' cannot exceed {max_weather} items.")
    parsed: set[str] = set()
    for idx, item in enumerate(raw):
        day = _req_canonical_iso_date(item, f"severe_weather_dates[{idx}]", min_year, max_year)
        parsed.add(day.isoformat())
    return frozenset(parsed)


def _rollover_open_day(
    raw_day: dt.date, holidays: dict[str, str], weather: frozenset[str]
) -> dt.date:
    """Cap. 1 s. 71(1)(b): roll Sunday, gazetted public holiday, or severe weather day forward."""
    cur = raw_day
    for _ in range(_ROLLOVER_FUEL):
        iso = cur.isoformat()
        if cur.weekday() == 6 or iso in holidays or iso in weather:
            cur = cur + dt.timedelta(days=1)
        else:
            return cur
    raise ValueError("Deadline rollover exceeded maximum bound.")


def _eval_minor_works_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    limits = facts["limits"]
    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_weather: int = limits["max_weather_dates"]
    mwcs_cutoff = dt.date.fromisoformat(facts["cutoffs"]["mwcs_cap123n_commencement"])

    mw_class = req_enum(arguments, "minor_works_class", MINOR_WORKS_CLASSES)
    is_demolition = req_bool(arguments, "is_demolition", default=False)
    commencement_date = _req_canonical_iso_date(
        arguments.get("commencement_date"), "commencement_date", min_year, max_year
    )
    pbp_appointed = req_bool(arguments, "pbp_appointed", default=False)
    prc_appointed = req_bool(arguments, "prc_appointed", default=False)

    commencement_notice_date: dt.date | None = None
    if "commencement_notice_date" in arguments:
        if mw_class == "class_iii":
            raise ValueError(
                "commencement_notice_date is not applicable to class_iii minor works "
                "(Cap. 123N requires no pre-commencement notice for Class III)."
            )
        commencement_notice_date = _req_canonical_iso_date(
            arguments.get("commencement_notice_date"), "commencement_notice_date", min_year, max_year
        )

    completion_date: dt.date | None = None
    if "completion_date" in arguments:
        completion_date = _req_canonical_iso_date(
            arguments.get("completion_date"), "completion_date", min_year, max_year
        )
        if completion_date < commencement_date:
            raise ValueError("completion_date cannot precede commencement_date.")

    completion_submission_date: dt.date | None = None
    if "completion_submission_date" in arguments:
        if completion_date is None:
            raise ValueError("completion_submission_date requires completion_date.")
        completion_submission_date = _req_canonical_iso_date(
            arguments.get("completion_submission_date"), "completion_submission_date", min_year, max_year
        )
        if completion_submission_date < completion_date:
            raise ValueError("completion_submission_date cannot precede completion_date.")

    if "severe_weather_dates" in arguments and completion_date is None:
        raise ValueError("severe_weather_dates requires completion_date in minor_works_simplified mode.")
    weather = _parse_weather_dates(arguments, max_weather, min_year, max_year)

    cls_spec = facts["minor_works_classes"][mw_class]
    mwcs_in_force = commencement_date >= mwcs_cutoff

    if not mwcs_in_force:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "minor_works_simplified",
            "regime_applied": "pre_mwcs_before_2010_12_31",
            "minor_works_class": mw_class,
            "is_demolition": is_demolition,
            "commencement_date": commencement_date.isoformat(),
            "mwcs_in_force": False,
            "s14aa_simplified_route_available": False,
            "requires_s14_1_prior_approval_and_consent": True,
            "pbp_required": False,
            "prc_required": False,
            "pbp_roles_eligible": [],
            "prc_roles_eligible": [],
            "appointment_compliant": None,
            "commencement_notice_required": False,
            "prior_notice_min_days": 0,
            "commencement_form": None,
            "commencement_section": None,
            "latest_commencement_notice_date": None,
            "earliest_lawful_commencement_date": None,
            "commencement_notice_timely": None,
            "commencement_notice_days_before": 0,
            "commencement_notice_days_short": 0,
            "completion_submission_required": False,
            "completion_submission_window_days": 0,
            "completion_form": None,
            "completion_section": None,
            "raw_completion_deadline": None,
            "effective_completion_deadline": None,
            "completion_rollover_applied": False,
            "completion_submission_timely": None,
            "completion_days_remaining": 0,
            "completion_days_overdue": 0,
            "s40_1ab_contravention_count": 0,
            "s40_1ab_appointment_offence_risk": False,
            "s40_1ab_max_fine_cents": 0,
            "s58_contravention_count": 0,
            "s58_procedural_offence_risk": False,
            "s58_max_fine_cents": 0,
            "section_references": [
                "Cap. 123 s. 14(1)",
                "Cap. 123N (L.N. 51 of 2009; commenced 2010-12-31)",
                "Ord. No. 20 of 2008",
                "L.N. 118 of 2010; L.N. 119 of 2010",
            ],
            "verification_tier": VERIFICATION_TIER_PROVED,
            "lean_theorems": list(MODE1_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    pbp_required: bool = cls_spec["pbp_required"]
    prc_required: bool = cls_spec["prc_required"]
    s40_1ab_count = (1 if (pbp_required and not pbp_appointed) else 0) + (1 if not prc_appointed else 0)
    appointment_compliant = s40_1ab_count == 0

    s40_1ab_fine_base: int = facts["penalties"]["s40_1ab_mwcs_failure_to_appoint"]["max_principal_fine_cents"]
    s58_fine_base: int = facts["penalties"]["cap123n_s58_submission_default"]["max_principal_fine_cents"]
    s40_1ab_risk = s40_1ab_count > 0
    s40_1ab_fine = s40_1ab_count * s40_1ab_fine_base

    comm_notice_req: bool = cls_spec["commencement_notice_required"]
    prior_min_days: int = cls_spec["prior_notice_min_days"]
    comm_form: str | None = cls_spec["commencement_form"]
    comm_section: str | None = cls_spec["commencement_section"]

    latest_notice_date: dt.date | None = None
    earliest_lawful_comm: dt.date | None = None
    comm_timely: bool | None = None
    days_before = 0
    days_short = 0

    if comm_notice_req:
        latest_notice_date = commencement_date - dt.timedelta(days=prior_min_days)
        if commencement_notice_date is not None:
            earliest_lawful_comm = commencement_notice_date + dt.timedelta(days=prior_min_days)
            comm_timely = commencement_notice_date <= latest_notice_date
            diff_comm = (commencement_date - commencement_notice_date).days
            days_before = diff_comm if diff_comm > 0 else 0
            diff_short = (commencement_notice_date - latest_notice_date).days
            days_short = diff_short if diff_short > 0 else 0

    comp_window: int = cls_spec["completion_window_days"]
    comp_form: str = cls_spec["completion_form"]
    comp_section: str = (
        cls_spec["completion_section_demolition"] if is_demolition else cls_spec["completion_section_general"]
    )

    raw_comp_dl: dt.date | None = None
    eff_comp_dl: dt.date | None = None
    comp_rollover = False
    comp_timely: bool | None = None
    comp_rem = 0
    comp_over = 0

    holidays: dict[str, str] = {}
    if completion_date is not None:
        holidays = mcp_server.load_holidays()
        raw_comp_dl = completion_date + dt.timedelta(days=comp_window)
        eff_comp_dl = _rollover_open_day(raw_comp_dl, holidays, weather)
        comp_rollover = eff_comp_dl > raw_comp_dl
        if completion_submission_date is not None:
            comp_timely = completion_submission_date <= eff_comp_dl
            delta_comp = (eff_comp_dl - completion_submission_date).days
            comp_rem = delta_comp if delta_comp >= 0 else 0
            comp_over = (-delta_comp) if delta_comp < 0 else 0

    s58_count = (1 if comm_timely is False else 0) + (1 if comp_timely is False else 0)
    s58_risk = s58_count > 0
    s58_fine = s58_count * s58_fine_base

    refs: list[str] = ["Cap. 123 s. 14AA"]
    if pbp_required:
        refs.extend(["Cap. 123 s. 4A(2)", "Cap. 123N s. 27"])
    refs.extend(["Cap. 123 s. 9AA(2)", "Cap. 123N s. 28"])
    if comm_section is not None:
        refs.append(comm_section)
    refs.append(comp_section)
    refs.extend(["Cap. 123 s. 40(1AB)", "Cap. 123N s. 58", "Cap. 221 Sch. 8"])
    if completion_date is not None:
        refs.append("Cap. 1 s. 71(1)(b)")

    provenance = [fact_pin_for(FACT_FILE)]
    if completion_date is not None:
        provenance.append(fact_pin_for(HOLIDAY_FILE))

    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "minor_works_simplified",
        "regime_applied": "mwcs_cap123n_in_force",
        "minor_works_class": mw_class,
        "is_demolition": is_demolition,
        "commencement_date": commencement_date.isoformat(),
        "mwcs_in_force": True,
        "s14aa_simplified_route_available": True,
        "requires_s14_1_prior_approval_and_consent": False,
        "pbp_required": pbp_required,
        "prc_required": prc_required,
        "pbp_roles_eligible": list(cls_spec["pbp_roles"]),
        "prc_roles_eligible": list(cls_spec["prc_roles"]),
        "appointment_compliant": appointment_compliant,
        "commencement_notice_required": comm_notice_req,
        "prior_notice_min_days": prior_min_days,
        "commencement_form": comm_form,
        "commencement_section": comm_section,
        "latest_commencement_notice_date": latest_notice_date.isoformat() if latest_notice_date else None,
        "earliest_lawful_commencement_date": earliest_lawful_comm.isoformat() if earliest_lawful_comm else None,
        "commencement_notice_timely": comm_timely,
        "commencement_notice_days_before": days_before,
        "commencement_notice_days_short": days_short,
        "completion_submission_required": True,
        "completion_submission_window_days": comp_window,
        "completion_form": comp_form,
        "completion_section": comp_section,
        "raw_completion_deadline": raw_comp_dl.isoformat() if raw_comp_dl else None,
        "effective_completion_deadline": eff_comp_dl.isoformat() if eff_comp_dl else None,
        "completion_rollover_applied": comp_rollover,
        "completion_submission_timely": comp_timely,
        "completion_days_remaining": comp_rem,
        "completion_days_overdue": comp_over,
        "s40_1ab_contravention_count": s40_1ab_count,
        "s40_1ab_appointment_offence_risk": s40_1ab_risk,
        "s40_1ab_max_fine_cents": s40_1ab_fine,
        "s58_contravention_count": s58_count,
        "s58_procedural_offence_risk": s58_risk,
        "s58_max_fine_cents": s58_fine,
        "section_references": refs,
        "verification_tier": VERIFICATION_TIER_PROVED,
        "lean_theorems": list(MODE1_THEOREMS),
        "fact_provenance": provenance,
    }
    if comm_notice_req:
        receipt["prior_notice_rollover_note"] = (
            "The 7-day pre-commencement notice counts backwards before commencement (Cap. 123N ss. 30/33) "
            "and does not roll forward on holidays; submit earlier if the receipt counter is closed."
        )
    if raw_comp_dl is not None and eff_comp_dl is not None:
        checked_years = tuple(sorted({raw_comp_dl.year, eff_comp_dl.year}))
        mcp_server._apply_holiday_coverage_guard(
            receipt, checked_years, mcp_server.load_holiday_coverage_years()
        )
        if receipt.get("holiday_coverage_complete") is False:
            receipt["verification_tier"] = VERIFICATION_TIER_STEP_DOWN
            receipt["lean_theorems"] = []
    return receipt


def _eval_s40_penalty_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    limits = facts["limits"]
    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_days: int = limits["max_continuing_days"]

    category = req_enum(arguments, "offence_category", OFFENCE_CATEGORIES)
    offence_date = _req_canonical_iso_date(arguments.get("offence_date"), "offence_date", min_year, max_year)
    continuing_days = req_int(arguments, "continuing_days", min_val=0, max_val=max_days)
    has_excuse = req_bool(arguments, "has_reasonable_excuse", default=False)

    spec = facts["penalties"][category]
    eff_from = dt.date.fromisoformat(spec["effective_from"])
    regime_kind: str = spec["regime_kind"]
    ord15_cutoff = dt.date.fromisoformat(facts["cutoffs"]["ord15_2004_penalties_commencement"])
    mwcs_cutoff = dt.date.fromisoformat(facts["cutoffs"]["mwcs_cap123n_commencement"])
    statutory_section: str = spec["statutory_section"]
    re_defence: bool = spec["reasonable_excuse_defence"]

    if regime_kind == "mwcs_2010" and offence_date < mwcs_cutoff:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "s40_penalty_ceiling",
            "offence_category": category,
            "offence_date": offence_date.isoformat(),
            "continuing_days": continuing_days,
            "has_reasonable_excuse": has_excuse,
            "regime_applied": "pre_mwcs_offence_not_in_force",
            "offence_in_force": False,
            "effective_from": eff_from.isoformat(),
            "reasonable_excuse_statutory_defence": re_defence,
            "penalty_applicable": False,
            "max_principal_fine_cents": 0,
            "max_daily_fine_cents": 0,
            "max_continuing_fine_cents": 0,
            "max_total_fine_cents": 0,
            "max_imprisonment_months": 0,
            "statutory_section": statutory_section,
            "section_references": [
                statutory_section,
                "Ord. No. 20 of 2008",
                "L.N. 118 of 2010; L.N. 119 of 2010 (commenced 2010-12-31)",
            ],
            "verification_tier": VERIFICATION_TIER_PROVED,
            "lean_theorems": list(MODE2_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    if regime_kind == "ord15_2004" and offence_date < ord15_cutoff:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "s40_penalty_ceiling",
            "offence_category": category,
            "offence_date": offence_date.isoformat(),
            "continuing_days": continuing_days,
            "has_reasonable_excuse": has_excuse,
            "regime_applied": "pre_2004_12_31_historical_out_of_scope",
            "offence_in_force": None,
            "effective_from": eff_from.isoformat(),
            "reasonable_excuse_statutory_defence": re_defence,
            "penalty_applicable": None,
            "max_principal_fine_cents": None,
            "max_daily_fine_cents": None,
            "max_continuing_fine_cents": None,
            "max_total_fine_cents": None,
            "max_imprisonment_months": None,
            "statutory_section": statutory_section,
            "section_references": [
                statutory_section,
                "Ord. No. 15 of 2004",
                "L.N. 172 of 2004 (commenced 2004-12-31)",
            ],
            "historical_scope_note": (
                "Buildings (Amendment) Ordinance 2004 (Ord. No. 15 of 2004) commenced 2004-12-31, raising "
                "s. 40(1AA) to HK$400,000/2y + HK$20,000/day and enacting s. 40(1BA) for s. 24(1) orders at "
                "HK$200,000/1y + HK$20,000/day. Pre-2004-12-31 offences fall under earlier unamended text "
                "outside this Tier 3 verification horizon."
            ),
            "verification_tier": VERIFICATION_TIER_STEP_DOWN,
            "lean_theorems": [],
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    excused = re_defence and has_excuse
    if excused:
        principal = 0
        daily = 0
        continuing_fine = 0
        total_fine = 0
        imprisonment = 0
        penalty_applicable = False
    else:
        principal = spec["max_principal_fine_cents"]
        daily = spec["max_daily_fine_cents"]
        continuing_fine = daily * continuing_days
        total_fine = principal + continuing_fine
        imprisonment = spec["max_imprisonment_months"]
        penalty_applicable = True

    regime_applied = "post_2010_12_31_mwcs_cap123n" if regime_kind == "mwcs_2010" else "post_2004_12_31_ord15_2004"
    amendment_ref = (
        "Ord. No. 20 of 2008; L.N. 118 of 2010; L.N. 119 of 2010"
        if regime_kind == "mwcs_2010"
        else "Ord. No. 15 of 2004; L.N. 172 of 2004"
    )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "s40_penalty_ceiling",
        "offence_category": category,
        "offence_date": offence_date.isoformat(),
        "continuing_days": continuing_days,
        "has_reasonable_excuse": has_excuse,
        "regime_applied": regime_applied,
        "offence_in_force": True,
        "effective_from": eff_from.isoformat(),
        "reasonable_excuse_statutory_defence": re_defence,
        "penalty_applicable": penalty_applicable,
        "max_principal_fine_cents": principal,
        "max_daily_fine_cents": daily,
        "max_continuing_fine_cents": continuing_fine,
        "max_total_fine_cents": total_fine,
        "max_imprisonment_months": imprisonment,
        "statutory_section": statutory_section,
        "section_references": [statutory_section, amendment_ref],
        "legislative_status_note": (
            "Reflects enacted Cap. 123 / Cap. 123N statutory maximums; proposed Buildings (Amendment) Bill "
            "penalty increases submitted to LegCo Panel on Development (Nov 2026) are not yet in force."
        ),
        "verification_tier": VERIFICATION_TIER_PROVED,
        "lean_theorems": list(MODE2_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_appeal_window_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    limits = facts["limits"]
    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_ext: int = limits["max_sop_extension_days"]
    max_weather: int = limits["max_weather_dates"]
    s47_days: int = facts["appeal_windows"]["s47_notice_of_appeal_days_after_sent"]
    sop_days_inclusive: int = facts["appeal_windows"]["cap123l_s4_sop_days_inclusive"]

    sent_date = _req_canonical_iso_date(
        arguments.get("notification_sent_date"), "notification_sent_date", min_year, max_year
    )
    appeal_date = _req_canonical_iso_date(
        arguments.get("notice_of_appeal_received_date"), "notice_of_appeal_received_date", min_year, max_year
    )
    if appeal_date < sent_date:
        raise ValueError("notice_of_appeal_received_date cannot precede notification_sent_date.")

    decision_requires_works = req_bool(arguments, "decision_requires_works", default=True)
    emergency_notice_served = req_bool(arguments, "s44_3_emergency_notice_served", default=False)

    sop_date: dt.date | None = None
    if "statement_of_particulars_date" in arguments:
        sop_date = _req_canonical_iso_date(
            arguments.get("statement_of_particulars_date"), "statement_of_particulars_date", min_year, max_year
        )
        if sop_date < appeal_date:
            raise ValueError("statement_of_particulars_date cannot precede notice_of_appeal_received_date.")

    ext_days = req_int(arguments, "chairman_sop_extension_days", default=0, min_val=0, max_val=max_ext)
    weather = _parse_weather_dates(arguments, max_weather, min_year, max_year)
    holidays = mcp_server.load_holidays()

    raw_appeal_dl = sent_date + dt.timedelta(days=s47_days)
    eff_appeal_dl = _rollover_open_day(raw_appeal_dl, holidays, weather)
    appeal_rollover = eff_appeal_dl > raw_appeal_dl
    appeal_timely = appeal_date <= eff_appeal_dl
    delta_appeal = (eff_appeal_dl - appeal_date).days
    appeal_rem = delta_appeal if delta_appeal >= 0 else 0
    appeal_late = (-delta_appeal) if delta_appeal < 0 else 0

    # Cap. 123 s. 44(2)(a) & s. 44(3): stay applies only when appeal is timely, decision requires works,
    # and the Building Authority has not served a s. 44(3) emergency notice (non-appealable under s. 44(4)).
    enforcement_suspended = appeal_timely and decision_requires_works and (not emergency_notice_served)

    sop_required = appeal_timely
    raw_sop_dl: dt.date | None = None
    eff_sop_dl: dt.date | None = None
    sop_rollover = False
    sop_timely: bool | None = None
    sop_rem = 0
    sop_late = 0
    sop_dismissal_risk = False

    checked_years: set[int] = {raw_appeal_dl.year, eff_appeal_dl.year}

    if sop_required:
        # Cap. 123L s. 4(1): "within 28 days beginning on the date notice of appeal is given" (day 1 inclusive).
        raw_sop_dl = appeal_date + dt.timedelta(days=(sop_days_inclusive - 1) + ext_days)
        eff_sop_dl = _rollover_open_day(raw_sop_dl, holidays, weather)
        sop_rollover = eff_sop_dl > raw_sop_dl
        checked_years.update((raw_sop_dl.year, eff_sop_dl.year))
        if sop_date is not None:
            sop_timely = sop_date <= eff_sop_dl
            delta_sop = (eff_sop_dl - sop_date).days
            sop_rem = delta_sop if delta_sop >= 0 else 0
            sop_late = (-delta_sop) if delta_sop < 0 else 0
            sop_dismissal_risk = not sop_timely

    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "appeal_window_s47",
        "notification_sent_date": sent_date.isoformat(),
        "notice_of_appeal_received_date": appeal_date.isoformat(),
        "decision_requires_works": decision_requires_works,
        "s44_3_emergency_notice_served": emergency_notice_served,
        "s47_window_days": s47_days,
        "raw_appeal_deadline": raw_appeal_dl.isoformat(),
        "effective_appeal_deadline": eff_appeal_dl.isoformat(),
        "appeal_rollover_applied": appeal_rollover,
        "appeal_timely": appeal_timely,
        "appeal_days_remaining": appeal_rem,
        "appeal_days_late": appeal_late,
        "tribunal_can_extend_s47_window": False,
        "order_enforcement_suspended_pending_appeal": enforcement_suspended,
        "sop_required": sop_required,
        "sop_statutory_days_inclusive": sop_days_inclusive,
        "chairman_sop_extension_days": ext_days,
        "raw_sop_deadline": raw_sop_dl.isoformat() if raw_sop_dl else None,
        "effective_sop_deadline": eff_sop_dl.isoformat() if eff_sop_dl else None,
        "sop_rollover_applied": sop_rollover,
        "sop_extendable_by_chairman": True,
        "sop_timely": sop_timely,
        "sop_days_remaining": sop_rem,
        "sop_days_late": sop_late,
        "sop_dismissal_risk_s11": sop_dismissal_risk,
        "section_references": [
            "Cap. 123 s. 44(1)",
            "Cap. 123 s. 44(2)-(3)",
            "Cap. 123 s. 47",
            "Cap. 123L s. 4(1)",
            "Cap. 123L s. 11",
            "Cap. 123L s. 13",
            "Cap. 1 s. 71(1)(a)-(b)",
        ],
        "s47_strict_bar_note": (
            "Cap. 123 s. 47 counts 21 days from the date notification is sent (not received) and is mandatory; "
            "neither the Appeal Tribunal nor the Building Authority has power to extend it. Under s. 44(2)-(4), "
            "a timely appeal suspends enforcement only if the decision requires works and no s. 44(3) emergency "
            "notice is served (emergency notices are non-appealable under s. 44(4)). Cap. 123L s. 13 permits "
            "extensions of procedural deadlines such as the s. 4(1) Statement of Particulars."
        ),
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


def handle_hk_cap123_minor_works_penalties_eval(arguments: dict[str, Any]) -> dict[str, Any]:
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

    if mode == "minor_works_simplified":
        return _eval_minor_works_mode(arguments, facts)
    if mode == "s40_penalty_ceiling":
        return _eval_s40_penalty_mode(arguments, facts)
    return _eval_appeal_window_mode(arguments, facts)


HANDLERS = {TOOL_NAME: handle_hk_cap123_minor_works_penalties_eval}
