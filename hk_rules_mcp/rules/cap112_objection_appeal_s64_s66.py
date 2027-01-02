"""Cap. 112 tax objection, Board of Review appeal, s. 70A error claim & s. 82B penalty appeal procedure.

For Cap. 112 s. 71(5)/(5A) late-tax surcharges and s. 82A additional-tax penalty ceilings and
statutory commencement dates, call `hk_provisional_tax_holdover_eval`.
"""

from __future__ import annotations

from calendar import monthrange
import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_iso_date

PACK = "accounting"
TOOL = "hk_cap112_objection_appeal_eval"
FACT_FILE = "facts/cap112_objection_appeal_s64_s66.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
STATUTORY_CUTOFFS = {
    "cap112_bor_costs_5k_floor_1994": "1994-01-01",
    "cap112_s68_s69_bor_reform_2016": "2016-04-01",
}

LAST_DATE = "2099-12-31"
MAX_WEATHER_DATES = 60
SUNDAY = 6

MODES = (
    "s64_objection",
    "s66_bor_appeal",
    "s70a_error_claim",
    "s82b_penalty_appeal",
)
ERROR_KINDS = (
    "return_error_or_omission",
    "arithmetical_error",
    "legal_interpretation_only",
)

S64_LEAN_THEOREMS = (
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s64_rollover_ge_raw_and_unblocked",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s64_valid_without_extension_iff",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s64_estimated_without_return_never_valid",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s64_missing_year_steps_down_tier1",
)
S66_LEAN_THEOREMS = (
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s66_appeal_on_or_after_2016_reform_gets_25k_leave",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s66_pre_2016_missing_decision_date_fails_closed",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s66_valid_in_time_iff",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s66_missing_enclosure_or_service_invalid",
)
S70A_LEAN_THEOREMS = (
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s70a_raw_deadline_is_max_of_limbs",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s70a_eligible_iff_all_gates",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s70a_arithmetical_error_ignores_prevailing_practice",
)
S82B_LEAN_THEOREMS = (
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s82b_under_21d_notice_defective_while_21d_valid",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s82b_missing_assessment_copy_or_enclosure_invalid",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s82b_imminent_departure_bypasses_s82a_4_notice",
    "HKRules.Rules.IRD.ObjectionAppealS64S66.s82b_valid_in_time_iff",
)

_LEAN_THEOREMS_BY_MODE = {
    "s64_objection": S64_LEAN_THEOREMS,
    "s66_bor_appeal": S66_LEAN_THEOREMS,
    "s70a_error_claim": S70A_LEAN_THEOREMS,
    "s82b_penalty_appeal": S82B_LEAN_THEOREMS,
}

_DAY = {"type": "string", "format": "date"}
_WEATHER = {
    "type": "array",
    "maxItems": MAX_WEATHER_DATES,
    "items": _DAY,
    "description": (
        "Dates with a gale (No. 8+) or black rainstorm warning under Cap. 1 s. 71(1)(b), "
        "each in canonical YYYY-MM-DD format."
    ),
}
_BOR_REFORM_FIELDS: dict[str, Any] = {
    "bor_decision_date": {
        **_DAY,
        "description": (
            "Optional date the Board of Review rendered its decision (YYYY-MM-DD, >= appeal_date). "
            "Required when appeal_date < 2016-04-01 to resolve Sch. 35 transitional rules and the costs cap."
        ),
    },
    "case_stated_applied_before_2016_04_01": {
        "type": "boolean",
        "description": (
            "Optional flag for bor_decision_date < 2016-04-01: True if a former-s. 69 case-stated "
            "application was made before 2016-04-01 (Cap. 112 Sch. 35 ss. 2-3)."
        ),
    },
}

_FIELDS: dict[str, dict[str, Any]] = {
    "s64_objection": {
        "notice_date": {**_DAY, "description": "Date printed on the IRD Notice of Assessment (YYYY-MM-DD)."},
        "filing_date": {**_DAY, "description": "Date written objection is lodged with the Commissioner (YYYY-MM-DD)."},
        "is_estimated_s59_3": {
            "type": "boolean",
            "description": "True if the assessment is an estimated assessment under Cap. 112 s. 59(3).",
        },
        "return_enclosed": {
            "type": "boolean",
            "description": "True if a properly completed tax return accompanies the objection.",
        },
        "grounds_stated_precisely": {
            "type": "boolean",
            "description": "True if the written notice states precisely the grounds of objection (s. 64(1)).",
        },
        "reasonable_cause": {
            "type": "boolean",
            "description": "True if prevented by absence from HK, sickness, or other reasonable cause (s. 64(1) proviso).",
        },
        "severe_weather_dates": _WEATHER,
    },
    "s66_bor_appeal": {
        "determination_date": {
            **_DAY,
            "description": "Transmission date of Commissioner's written determination under s. 64(4) (YYYY-MM-DD).",
        },
        "appeal_date": {
            **_DAY,
            "description": "Date written notice of appeal reaches the Clerk to the Board of Review (YYYY-MM-DD).",
        },
        "has_determination_copy": {
            "type": "boolean",
            "description": "True if a copy of the Commissioner's written determination is enclosed (s. 66(1)).",
        },
        "has_reasons_and_facts": {
            "type": "boolean",
            "description": "True if copies of the reasons and statement of facts are enclosed (s. 66(1)).",
        },
        "has_grounds_statement": {
            "type": "boolean",
            "description": "True if a statement of the grounds of appeal is enclosed (s. 66(1)).",
        },
        "served_on_commissioner": {
            "type": "boolean",
            "description": "True if copies of the notice and grounds are concurrently served on CIR (s. 66(2)).",
        },
        "reasonable_cause": {
            "type": "boolean",
            "description": "True if prevented by illness, absence from HK, or other reasonable cause (s. 66(1A)).",
        },
        **_BOR_REFORM_FIELDS,
        "severe_weather_dates": _WEATHER,
    },
    "s70a_error_claim": {
        "year_of_assessment": {
            "type": "string",
            "description": "Hong Kong Year of Assessment in exact 'YYYY/YY' format (1990/91 to 2090/91).",
        },
        "notice_served_date": {
            **_DAY,
            "description": "Date the relative Notice of Assessment was served (YYYY-MM-DD, on/after YYYY-04-01 of YoA).",
        },
        "claim_date": {
            **_DAY,
            "description": "Date the written s. 70A application is lodged with the assessor (YYYY-MM-DD).",
        },
        "error_kind": {
            "type": "string",
            "enum": list(ERROR_KINDS),
            "description": "Nature of the alleged error under s. 70A(1).",
        },
        "matches_prevailing_practice": {
            "type": "boolean",
            "description": (
                "True if the alleged return error or omission challenges a basis accepted under practice "
                "generally prevailing when made (s. 70A(1) proviso; never bars arithmetical_error)."
            ),
        },
        "severe_weather_dates": _WEATHER,
    },
    "s82b_penalty_appeal": {
        "imminent_departure_s82a_4a": {
            "type": "boolean",
            "description": "True if taxpayer was about to leave HK so no s. 82A(4) notice was required (s. 82A(4A)).",
        },
        "notice_of_intention_date": {
            **_DAY,
            "description": "Service date of s. 82A(4) notice of intention (required unless imminent_departure_s82a_4a).",
        },
        "representation_due_date": {
            **_DAY,
            "description": "Deadline given in the s. 82A(4) notice for written representations (required unless s. 82A(4A)).",
        },
        "has_intention_notice_copy": {
            "type": "boolean",
            "description": "True if copy of s. 82A(4) notice is enclosed (required unless s. 82A(4A)).",
        },
        "submitted_representations": {
            "type": "boolean",
            "description": "True if written representations were submitted to the Commissioner under s. 82A(4).",
        },
        "has_written_reps_copy": {
            "type": "boolean",
            "description": "True if copy of written representations is enclosed (required when submitted_representations).",
        },
        "additional_tax_notice_date": {
            **_DAY,
            "description": "Date the s. 82A additional-tax assessment notice was given (YYYY-MM-DD).",
        },
        "appeal_date": {
            **_DAY,
            "description": "Date direct s. 82B appeal reaches the Clerk to the Board of Review (YYYY-MM-DD).",
        },
        "has_assessment_notice_copy": {
            "type": "boolean",
            "description": "True if copy of the additional-tax notice of assessment is enclosed (s. 82B(1)(a)).",
        },
        "has_grounds_statement": {
            "type": "boolean",
            "description": "True if a statement of grounds of appeal is enclosed (s. 82B(1)).",
        },
        "served_on_commissioner": {
            "type": "boolean",
            "description": "True if copies of notice and grounds are concurrently served on CIR (s. 82B(2)).",
        },
        "reasonable_cause": {
            "type": "boolean",
            "description": "True if prevented by illness, absence from HK, or other reasonable cause (s. 82B(1A)).",
        },
        **_BOR_REFORM_FIELDS,
        "severe_weather_dates": _WEATHER,
    },
}

_REQUIRED: dict[str, tuple[str, ...]] = {
    "s64_objection": (
        "notice_date",
        "filing_date",
        "is_estimated_s59_3",
        "return_enclosed",
        "grounds_stated_precisely",
        "reasonable_cause",
    ),
    "s66_bor_appeal": (
        "determination_date",
        "appeal_date",
        "has_determination_copy",
        "has_reasons_and_facts",
        "has_grounds_statement",
        "served_on_commissioner",
        "reasonable_cause",
    ),
    "s70a_error_claim": (
        "year_of_assessment",
        "notice_served_date",
        "claim_date",
        "error_kind",
        "matches_prevailing_practice",
    ),
    "s82b_penalty_appeal": (
        "imminent_departure_s82a_4a",
        "submitted_representations",
        "additional_tax_notice_date",
        "appeal_date",
        "has_assessment_notice_copy",
        "has_grounds_statement",
        "served_on_commissioner",
        "reasonable_cause",
    ),
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Hong Kong Inland Revenue Ordinance (Cap. 112) dispute and appeal procedure router: "
            "s. 64(1) 1-month assessment objection (with s. 59(3) estimated-assessment return gate), "
            "s. 66(1)-(2) 1-month Board of Review appeal (plus s. 67 transfer, s. 68(9)/Sch. 5 costs cap "
            "and s. 69/Sch. 35 2016-04-01 leave-to-appeal transition), s. 70A(1)-(2) 6-year/6-month "
            "error-or-omission claim (arithmetical errors unaffected by prevailing-practice proviso), and "
            "s. 82A(4)/(4A) 21-calendar-day notice plus s. 82B(1)-(3) direct 1-month BoR penalty appeal. "
            "Uses Cap. 1 s. 71(1)(b) holiday rollover. For s. 71(5)/(5A) late-tax surcharges and s. 82A "
            "additional-tax penalty ceilings/commencements, call hk_provisional_tax_holdover_eval."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": (
                        "Evaluation mode: s64_objection, s66_bor_appeal, s70a_error_claim, or "
                        "s82b_penalty_appeal. Pass only the chosen mode's fields."
                    ),
                },
                **{key: schema for fields in _FIELDS.values() for key, schema in fields.items()},
            },
            "required": ["mode"],
            "additionalProperties": False,
        },
    }
]


def _iso_strict(raw: Any, field: str) -> dt.date:
    day = req_iso_date(raw, field)
    if day.isoformat() != raw or raw > LAST_DATE:
        raise ValueError(f"{field} must use canonical YYYY-MM-DD and be no later than {LAST_DATE}.")
    return day


def _parse_yoa_strict(raw: Any) -> tuple[int, str]:
    if not isinstance(raw, str) or len(raw) != 7 or raw[4] != "/":
        raise ValueError("year_of_assessment must use exact 'YYYY/YY' format.")
    p1, p2 = raw[:4], raw[5:]
    if not (p1.isascii() and p1.isdigit() and p2.isascii() and p2.isdigit()):
        raise ValueError("year_of_assessment must use ASCII digits in 'YYYY/YY' format.")
    start_year, end_two = int(p1), int(p2)
    if start_year < 1990 or start_year > 2090 or end_two != (start_year + 1) % 100:
        raise ValueError("year_of_assessment must span 1990/91..2090/91 with consistent YY suffix.")
    return start_year, raw


def _parse_weather_dates(args: dict[str, Any]) -> set[dt.date]:
    raw = args.get("severe_weather_dates", [])
    if not isinstance(raw, list) or len(raw) > MAX_WEATHER_DATES:
        raise ValueError(f"severe_weather_dates must be a list of at most {MAX_WEATHER_DATES} dates.")
    return {_iso_strict(item, "severe_weather_dates") for item in raw}


def _add_months(day: dt.date, months: int) -> dt.date:
    idx = day.year * 12 + (day.month - 1) + months
    year, month = idx // 12, idx % 12 + 1
    return dt.date(year, month, min(day.day, monthrange(year, month)[1]))


def _next_open_day(day: dt.date, warned: set[dt.date]) -> dt.date:
    from hk_rules_mcp import mcp_server

    holidays = mcp_server.load_holidays()
    cur = day
    while cur.weekday() == SUNDAY or cur.isoformat() in holidays or cur in warned:
        cur += dt.timedelta(days=1)
    return cur


def _span_years(raw: dt.date, effective: dt.date) -> set[int]:
    return set(range(raw.year, effective.year + 1))


def _resolve_bor_reform(
    args: dict[str, Any], appeal_dt: dt.date, rule: dict[str, Any]
) -> tuple[dict[str, Any], bool]:
    """Apply Cap. 112 Ord. No. 17 of 2015, L.N. 6 of 2016, Sch. 35 ss. 2-3 & 1994 HK$5k costs floor."""
    cutoff = rule["bor_reform_cutoff"]
    floor_dt = rule["costs_cap_5k_floor_date"]
    has_dec = "bor_decision_date" in args
    dec_dt = _iso_strict(args["bor_decision_date"], "bor_decision_date") if has_dec else None
    if dec_dt is not None and dec_dt < appeal_dt:
        raise ValueError("bor_decision_date must be on or after appeal_date.")
    has_cs = "case_stated_applied_before_2016_04_01" in args
    cs_pre = req_bool(args, "case_stated_applied_before_2016_04_01", default=False) if has_cs else False
    if has_cs and (dec_dt is None or dec_dt.isoformat() >= cutoff):
        raise ValueError(
            "case_stated_applied_before_2016_04_01 is only valid when bor_decision_date is provided and before 2016-04-01."
        )

    if appeal_dt.isoformat() >= cutoff or (dec_dt is not None and dec_dt.isoformat() >= cutoff):
        return {
            "post_2016_bor_reform": True,
            "bor_costs_cap_cents": rule["costs_cap_post_2016_cents"],
            "s69_appeal_regime": "leave_to_appeal_cfi_1m_ca_14d",
            "s69_ca_refusal_window_days": rule["s69_ca_refusal_window_days"],
        }, False

    if dec_dt is None:
        return {
            "post_2016_bor_reform": None,
            "bor_costs_cap_cents": None,
            "s69_appeal_regime": "indeterminate_missing_bor_decision_date",
            "s69_ca_refusal_window_days": None,
        }, True

    regime = "case_stated_pre_2016" if cs_pre else "leave_to_appeal_sch35_transitional"
    ca_win = None if cs_pre else rule["s69_ca_refusal_window_days"]
    if dec_dt.isoformat() >= floor_dt:
        return {
            "post_2016_bor_reform": False,
            "bor_costs_cap_cents": rule["costs_cap_pre_2016_cents"],
            "s69_appeal_regime": regime,
            "s69_ca_refusal_window_days": ca_win,
        }, False

    return {
        "post_2016_bor_reform": False,
        "bor_costs_cap_cents": None,
        "s69_appeal_regime": regime,
        "s69_ca_refusal_window_days": ca_win,
    }, True


def _eval_s64(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], set[int], bool]:
    rule = facts["s64_objection"]
    notice = _iso_strict(args["notice_date"], "notice_date")
    filing = _iso_strict(args["filing_date"], "filing_date")
    if filing < notice:
        raise ValueError("filing_date must be on or after notice_date.")
    is_est = req_bool(args, "is_estimated_s59_3", default=False)
    ret_enc = req_bool(args, "return_enclosed", default=False)
    grounds = req_bool(args, "grounds_stated_precisely", default=False)
    reason = req_bool(args, "reasonable_cause", default=False)
    warned = _parse_weather_dates(args)

    raw_due = _add_months(notice, rule["window_months"])
    eff_due = _next_open_day(raw_due, warned)
    in_time = filing <= eff_due
    est_ok = (not is_est) or ret_enc
    if not grounds:
        outcome = "invalid_missing_precise_grounds"
    elif not est_ok:
        outcome = "invalid_missing_return_s59_3"
    elif in_time:
        outcome = "valid_in_time"
    elif reason:
        outcome = "late_extension_discretionary"
    else:
        outcome = "out_of_time_final_s70"
    res = {
        "rule_id": "cap112.s64_objection",
        "section": "Cap. 112 s. 64(1)",
        "notice_date": notice.isoformat(),
        "filing_date": filing.isoformat(),
        "raw_deadline": raw_due.isoformat(),
        "effective_deadline": eff_due.isoformat(),
        "rollover_days": (eff_due - raw_due).days,
        "in_time": in_time,
        "estimated_return_ok": est_ok,
        "valid_without_extension": grounds and est_ok and in_time,
        "outcome": outcome,
        "tax_payable_despite_objection": True,
        "holdover_requires_s71_2_order": True,
        "s70_final_if_unaccepted": outcome == "out_of_time_final_s70",
        "related_tool": "hk_provisional_tax_holdover_eval",
    }
    return res, _span_years(raw_due, eff_due), False


def _eval_s66(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], set[int], bool]:
    rule = facts["s66_bor_appeal"]
    det = _iso_strict(args["determination_date"], "determination_date")
    app = _iso_strict(args["appeal_date"], "appeal_date")
    if app < det:
        raise ValueError("appeal_date must be on or after determination_date.")
    has_det = req_bool(args, "has_determination_copy", default=False)
    has_rf = req_bool(args, "has_reasons_and_facts", default=False)
    has_gr = req_bool(args, "has_grounds_statement", default=False)
    served = req_bool(args, "served_on_commissioner", default=False)
    reason = req_bool(args, "reasonable_cause", default=False)
    warned = _parse_weather_dates(args)
    reform, step_down = _resolve_bor_reform(args, app, rule)

    raw_due = _add_months(det, rule["window_months"])
    eff_due = _next_open_day(raw_due, warned)
    in_time = app <= eff_due
    enclosures_ok = has_det and has_rf and has_gr
    if not enclosures_ok:
        outcome = "invalid_missing_enclosures_s66_1"
    elif not served:
        outcome = "invalid_not_served_s66_2"
    elif in_time:
        outcome = "valid_in_time"
    elif reason:
        outcome = "late_extension_discretionary_s66_1a"
    else:
        outcome = "out_of_time_barred"

    res = {
        "rule_id": "cap112.s66_bor_appeal",
        "section": "Cap. 112 ss. 66(1)-(2), 67, 68(9), 69, Sch. 5 Pt. 1 & Sch. 35 ss. 2-3",
        "determination_date": det.isoformat(),
        "appeal_date": app.isoformat(),
        "raw_deadline": raw_due.isoformat(),
        "effective_deadline": eff_due.isoformat(),
        "rollover_days": (eff_due - raw_due).days,
        "in_time": in_time,
        "enclosures_complete": enclosures_ok,
        "outcome": outcome,
        "s67_transfer_notice_days": rule["s67_transfer_notice_days"],
        **reform,
    }
    return res, _span_years(raw_due, eff_due), step_down


def _eval_s70a(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], set[int], bool]:
    rule = facts["s70a_error_claim"]
    start_year, yoa = _parse_yoa_strict(args["year_of_assessment"])
    served = _iso_strict(args["notice_served_date"], "notice_served_date")
    yoa_start = dt.date(start_year, 4, 1)
    if served < yoa_start:
        raise ValueError(f"notice_served_date must be on or after {yoa_start.isoformat()} for YoA {yoa}.")
    claim = _iso_strict(args["claim_date"], "claim_date")
    if claim < served:
        raise ValueError("claim_date must be on or after notice_served_date.")
    err_kind = req_enum(args, "error_kind", ERROR_KINDS)
    prevailing = req_bool(args, "matches_prevailing_practice", default=False)
    warned = _parse_weather_dates(args)

    yoa_end = dt.date(start_year + 1, 3, 31)
    six_year_raw = dt.date(start_year + 1 + rule["after_yoa_years"], 3, 31)
    six_month_raw = _add_months(served, rule["after_notice_months"])
    if six_year_raw >= six_month_raw:
        raw_due = six_year_raw
        governing_limb = "six_years_after_yoa_end"
    else:
        raw_due = six_month_raw
        governing_limb = "six_months_after_notice_served"
    eff_due = _next_open_day(raw_due, warned)
    in_time = claim <= eff_due
    eligible_kind = err_kind != "legal_interpretation_only"
    prevailing_bars = (err_kind == "return_error_or_omission") and prevailing
    if not in_time:
        outcome = "out_of_time_s70a_barred"
    elif not eligible_kind:
        outcome = "ineligible_not_error_or_omission"
    elif prevailing_bars:
        outcome = "barred_prevailing_practice_proviso"
    else:
        outcome = "eligible_s70a_correction"
    res = {
        "rule_id": "cap112.s70a_error_claim",
        "section": "Cap. 112 s. 70A(1)-(2)",
        "year_of_assessment": yoa,
        "yoa_end_date": yoa_end.isoformat(),
        "six_year_raw_deadline": six_year_raw.isoformat(),
        "six_month_raw_deadline": six_month_raw.isoformat(),
        "governing_limb": governing_limb,
        "raw_deadline": raw_due.isoformat(),
        "effective_deadline": eff_due.isoformat(),
        "rollover_days": (eff_due - raw_due).days,
        "in_time": in_time,
        "error_kind": err_kind,
        "eligible_error_kind": eligible_kind,
        "prevailing_practice_bars": prevailing_bars,
        "outcome": outcome,
        "refusal_objection_window_months": rule["refusal_objection_months"],
    }
    return res, _span_years(raw_due, eff_due), False


def _eval_s82b(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], set[int], bool]:
    rule = facts["s82b_penalty_appeal"]
    imminent = req_bool(args, "imminent_departure_s82a_4a", default=False)
    submitted_reps = req_bool(args, "submitted_representations", default=False)
    at_dt = _iso_strict(args["additional_tax_notice_date"], "additional_tax_notice_date")
    app_dt = _iso_strict(args["appeal_date"], "appeal_date")
    if app_dt < at_dt:
        raise ValueError("appeal_date must be on or after additional_tax_notice_date.")
    has_assess_copy = req_bool(args, "has_assessment_notice_copy", default=False)
    has_grounds = req_bool(args, "has_grounds_statement", default=False)
    served = req_bool(args, "served_on_commissioner", default=False)
    reason = req_bool(args, "reasonable_cause", default=False)
    warned = _parse_weather_dates(args)
    reform, step_down = _resolve_bor_reform(args, app_dt, rule)

    notice_fields = ("notice_of_intention_date", "representation_due_date", "has_intention_notice_copy")
    years: set[int] = set()
    if imminent:
        bad = [k for k in notice_fields if k in args]
        if bad:
            raise ValueError(f"Omit {', '.join(bad)} when imminent_departure_s82a_4a is true.")
        min_rep_raw: str | None = None
        eff_rep_deadline: str | None = None
        rep_window_days: int | None = None
        rep_valid = True
        has_noi_copy = True
    else:
        missing_n = [k for k in notice_fields if k not in args]
        if missing_n:
            raise ValueError(f"Missing required s. 82A(4) field(s): {', '.join(missing_n)}.")
        noi_dt = _iso_strict(args["notice_of_intention_date"], "notice_of_intention_date")
        rep_due = _iso_strict(args["representation_due_date"], "representation_due_date")
        if rep_due < noi_dt:
            raise ValueError("representation_due_date must be on or after notice_of_intention_date.")
        if at_dt < noi_dt:
            raise ValueError("additional_tax_notice_date must be on or after notice_of_intention_date.")
        has_noi_copy = req_bool(args, "has_intention_notice_copy", default=False)
        raw_min = noi_dt + dt.timedelta(days=rule["min_representation_days"])
        rep_eff = _next_open_day(rep_due, warned)
        min_rep_raw = raw_min.isoformat()
        eff_rep_deadline = rep_eff.isoformat()
        rep_window_days = (rep_due - noi_dt).days
        # s. 82A(4)(a)(ii) tests >= 21 calendar days; Cap. 1 s. 71(1)(b) extends taxpayer's deadline separately.
        rep_valid = rep_window_days >= rule["min_representation_days"]
        years |= _span_years(rep_due, rep_eff)

    if submitted_reps:
        if "has_written_reps_copy" not in args:
            raise ValueError("Missing required field has_written_reps_copy when submitted_representations is true.")
        has_reps_copy = req_bool(args, "has_written_reps_copy", default=False)
    else:
        if "has_written_reps_copy" in args:
            raise ValueError("Omit has_written_reps_copy when submitted_representations is false.")
        has_reps_copy = True

    app_raw = _add_months(at_dt, rule["appeal_window_months"])
    app_eff = _next_open_day(app_raw, warned)
    app_in_time = app_dt <= app_eff
    years |= _span_years(app_raw, app_eff)
    enclosures_ok = has_assess_copy and has_grounds and has_noi_copy and has_reps_copy

    if not rep_valid:
        outcome = "procedural_defect_s82a_4_under_21d"
    elif not has_assess_copy:
        outcome = "appeal_invalid_missing_assessment_copy_s82b_1a"
    elif not enclosures_ok:
        outcome = "appeal_invalid_missing_enclosures_s82b_1"
    elif not served:
        outcome = "appeal_invalid_not_served_s82b_2"
    elif app_in_time:
        outcome = "appeal_valid_direct_bor_s82b"
    elif reason:
        outcome = "late_extension_discretionary_s82b_1a"
    else:
        outcome = "appeal_out_of_time_s82b_barred"

    res = {
        "rule_id": "cap112.s82b_penalty_appeal",
        "section": "Cap. 112 ss. 82A(4)-(4A), 82B(1)-(3), 68(9), 69, Sch. 5 Pt. 1 & Sch. 35 ss. 2-3",
        "imminent_departure_s82a_4a": imminent,
        "min_representation_raw_date": min_rep_raw,
        "taxpayer_effective_rep_deadline": eff_rep_deadline,
        "representation_window_days": rep_window_days,
        "representation_notice_valid": rep_valid,
        "appeal_raw_deadline": app_raw.isoformat(),
        "appeal_effective_deadline": app_eff.isoformat(),
        "appeal_rollover_days": (app_eff - app_raw).days,
        "appeal_in_time": app_in_time,
        "enclosures_complete": enclosures_ok,
        "outcome": outcome,
        "related_tool": "hk_provisional_tax_holdover_eval",
        **reform,
    }
    return res, years, step_down


_EVALUATORS = {
    "s64_objection": _eval_s64,
    "s66_bor_appeal": _eval_s66,
    "s70a_error_claim": _eval_s70a,
    "s82b_penalty_appeal": _eval_s82b,
}


def handle_hk_cap112_objection_appeal_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    mode = req_enum(arguments, "mode", MODES)
    allowed = {"mode", *_FIELDS[mode]}
    extra = sorted(arguments.keys() - allowed)
    if extra:
        raise ValueError(f"Unknown or cross-mode field(s) for {mode}: {', '.join(extra)}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Null values are rejected; omit optional fields instead.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing required field(s) for {mode}: {', '.join(missing)}.")
    facts = load_fact_json(FACT_FILE)
    result, years, step_down = _EVALUATORS[mode](arguments, facts)
    receipt: dict[str, Any] = {
        "ok": True,
        "mode": mode,
        "verification_tier": "tier1_official_vectors" if step_down else "tier3_lean4_proved",
        "lean_theorems": [] if step_down else list(_LEAN_THEOREMS_BY_MODE[mode]),
        **result,
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }
    mcp_server._apply_holiday_coverage_guard(
        receipt, tuple(sorted(years)), mcp_server.load_holiday_coverage_years()
    )
    if receipt.get("holiday_coverage_complete") is False or step_down:
        receipt["verification_tier"] = "tier1_official_vectors"
        receipt["lean_theorems"] = []
        receipt.pop("lean_theorem_kinds", None)
    return receipt


HANDLERS = {TOOL: handle_hk_cap112_objection_appeal_eval}
