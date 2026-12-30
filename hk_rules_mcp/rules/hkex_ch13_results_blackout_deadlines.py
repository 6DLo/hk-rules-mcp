"""Clean-room HKEX Main Board Ch. 13 results/report deadlines & App. C3 blackout periods."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_enum, req_iso_date

PACK = "securities"
TOOL = "hk_hkex_ch13_results_blackout_eval"
FACT_FILE = "facts/hkex_ch13_results_blackout_deadlines.json"
VERIFICATION_TIER = "tier3_lean4_proved"

MODES = ("reporting_deadline", "blackout_window", "results_calendar")
FILING_KINDS = ("annual_results", "annual_report", "interim_results", "interim_report")
ISSUER_DOMICILES = ("hong_kong", "overseas_or_prc")
RESULT_KINDS = ("annual", "half_year", "quarterly")
CYCLE_KINDS = ("annual", "interim")

STATUTORY_CUTOFFS: dict[str, str] = {
    "hkex_app_c3_renumbering": "2023-12-31",
}

REPORTING_DEADLINE_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.reportingDeadlineMonths_bounds",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.reportingDeadlineMonths_report_gt_results",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalReportingDeadline_status_partition",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalReportingDeadline_ruleRef_domicile",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.addMonthsEom_valid_and_preserves_eom",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.ch13_statutory_constants_verified",
)

BLACKOUT_WINDOW_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.blackoutWindowDays_annual_eq_double_interim",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_prePub_bounded",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_pub_day_prohibited",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_shorter_starts_day_after_period_end",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_same_day_clamped",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_period_end_outside_when_later_pub",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_regime_cutoff_routing",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalBlackoutWindow_dealing_permitted_iff",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.ch13_statutory_constants_verified",
)

RESULTS_CALENDAR_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalResultsCalendar_report_after_results_months",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.evalResultsCalendar_domicile_and_cutoff_routing",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.addMonthsEom_valid_and_preserves_eom",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.blackoutWindowDays_annual_eq_double_interim",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.reportingDeadlineMonths_report_gt_results",
    "HKRules.Rules.HKEX.Ch13ResultsBlackout.ch13_statutory_constants_verified",
)

_DAY = {"type": "string", "format": "date"}
_FIELDS: dict[str, dict[str, Any]] = {
    "reporting_deadline": {
        "filing_kind": {
            "type": "string",
            "enum": list(FILING_KINDS),
            "description": "annual_results (3m), annual_report (4m), interim_results (2m), or interim_report (3m).",
        },
        "issuer_domicile": {
            "type": "string",
            "enum": list(ISSUER_DOMICILES),
            "description": "hong_kong (MB LR 13.46(1)) or overseas_or_prc (MB LR 13.46(2)(a)).",
        },
        "period_end_date": {**_DAY, "description": "Financial year-end or 6-month interim period-end (YYYY-MM-DD)."},
        "action_date": {**_DAY, "description": "Actual or planned publication/despatch date (YYYY-MM-DD)."},
    },
    "blackout_window": {
        "result_kind": {
            "type": "string",
            "enum": list(RESULT_KINDS),
            "description": "annual (60 days), half_year (30 days), or quarterly (30 days).",
        },
        "period_end_date": {**_DAY, "description": "Relevant financial period-end date (YYYY-MM-DD)."},
        "publication_date": {**_DAY, "description": "Actual or planned results publication date (YYYY-MM-DD)."},
        "dealing_date": {**_DAY, "description": "Director dealing date to test against the blackout window (YYYY-MM-DD)."},
    },
    "results_calendar": {
        "cycle_kind": {
            "type": "string",
            "enum": list(CYCLE_KINDS),
            "description": "annual (3m results, 4m report, 60d blackout) or interim (2m results, 3m report, 30d blackout).",
        },
        "issuer_domicile": {
            "type": "string",
            "enum": list(ISSUER_DOMICILES),
            "description": "hong_kong (MB LR 13.46(1)) or overseas_or_prc (MB LR 13.46(2)(a)).",
        },
        "period_end_date": {**_DAY, "description": "Financial year-end or 6-month interim period-end (YYYY-MM-DD)."},
    },
}
_REQUIRED: dict[str, tuple[str, ...]] = {
    "reporting_deadline": ("filing_kind", "issuer_domicile", "period_end_date", "action_date"),
    "blackout_window": ("result_kind", "period_end_date", "publication_date", "dealing_date"),
    "results_calendar": ("cycle_kind", "issuer_domicile", "period_end_date"),
}

_ALL_PROPERTIES: dict[str, Any] = {
    "mode": {
        "type": "string",
        "enum": list(MODES),
        "description": "Evaluation mode: reporting_deadline, blackout_window, or results_calendar.",
    }
}
for _mode_props in _FIELDS.values():
    for _k, _v in _mode_props.items():
        _ALL_PROPERTIES.setdefault(_k, _v)

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Evaluates HKEX Main Board Listing Rules Ch. 13 periodic financial reporting deadlines "
            "(MB LR 13.49(1) 3m annual results, 13.46(1)/(2)(a) 4m annual report, 13.49(6) 2m interim results, "
            "13.48(1) 3m interim report; 13.50 suspension risk) with calendar month-end arithmetic, plus "
            "Appendix C3 (renumbered from Appendix 10 on 2023-12-31) Model Code r. A.3 director dealing "
            "blackout windows (60 days annual, 30 days half-year/quarterly, or shorter period from "
            "the day after period_end_date (clamped to publication_date if same-day) up to and including "
            "publication_date). Clean-room parameters, zero floats."
        ),
        "inputSchema": {
            "type": "object",
            "properties": _ALL_PROPERTIES,
            "required": ["mode"],
            "additionalProperties": False,
        },
    }
]


def _req_bounded_date(arguments: dict[str, Any], field: str, first_date: str, last_date: str) -> date:
    raw = arguments.get(field)
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a strict YYYY-MM-DD string.")
    day = req_iso_date(raw, field)
    if raw != day.isoformat():
        raise ValueError(f"{field} must use strict YYYY-MM-DD with no surrounding whitespace.")
    if not (first_date <= raw <= last_date):
        raise ValueError(f"{field} must use YYYY-MM-DD between {first_date} and {last_date}.")
    return day


def _validate_mode_keys(arguments: dict[str, Any], mode: str) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    allowed = {"mode"} | set(_FIELDS[mode].keys())
    unknown = sorted(set(arguments.keys()) - allowed)
    if unknown:
        raise ValueError(f"Unexpected field(s) for mode={mode!r}: {', '.join(unknown)}.")
    missing = [k for k in _REQUIRED[mode] if k not in arguments or arguments[k] is None]
    if missing:
        raise ValueError(f"Missing required field(s) for mode={mode!r}: {', '.join(missing)}.")


def _add_months_eom(day: date, months: int) -> date:
    if months < 0:
        raise ValueError("months must be non-negative")
    _, cur_last_day = monthrange(day.year, day.month)
    is_eom = day.day == cur_last_day
    index = day.year * 12 + (day.month - 1) + months
    year = index // 12
    month = index % 12 + 1
    _, target_last_day = monthrange(year, month)
    target_day = target_last_day if is_eom else min(day.day, target_last_day)
    return date(year, month, target_day)


def _eval_reporting_deadline(arguments: dict[str, Any], facts: dict[str, Any], pin: dict[str, Any]) -> dict[str, Any]:
    _validate_mode_keys(arguments, "reporting_deadline")
    bounds = facts["date_bounds"]
    first_date, last_date = str(bounds["first_date"]), str(bounds["last_date"])

    filing_kind = req_enum(arguments, "filing_kind", FILING_KINDS)
    issuer_domicile = req_enum(arguments, "issuer_domicile", ISSUER_DOMICILES)
    period_end = _req_bounded_date(arguments, "period_end_date", first_date, last_date)
    action_date = _req_bounded_date(arguments, "action_date", first_date, last_date)
    if action_date < period_end:
        raise ValueError("action_date must not precede period_end_date.")

    spec = facts["reporting_deadlines"][filing_kind]
    deadline_months = int(spec["months"])
    if filing_kind == "annual_report":
        rule_ref = str(spec["rule_ref_hk"] if issuer_domicile == "hong_kong" else spec["rule_ref_overseas_or_prc"])
    else:
        rule_ref = str(spec["rule_ref"])

    deadline = _add_months_eom(period_end, deadline_months)
    is_on_time = action_date <= deadline
    delta_days = (deadline - action_date).days
    days_until_deadline = delta_days if is_on_time else 0
    days_overdue = 0 if is_on_time else -delta_days

    return {
        "ok": True,
        "mode": "reporting_deadline",
        "rule_id": "hkex.mb_ch13_reporting_deadline",
        "regime_applied": "hkex_mb_ch13_periodic_reporting",
        "filing_kind": filing_kind,
        "issuer_domicile": issuer_domicile,
        "period_end_date": period_end.isoformat(),
        "action_date": action_date.isoformat(),
        "deadline_months": deadline_months,
        "deadline_date": deadline.isoformat(),
        "days_until_deadline": days_until_deadline,
        "days_overdue": days_overdue,
        "is_on_time": is_on_time,
        "status": "on_time" if is_on_time else "overdue",
        "trading_suspension_risk": not is_on_time,
        "rule_ref": rule_ref,
        "enforcement_ref": str(facts["enforcement_ref"]),
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(REPORTING_DEADLINE_THEOREMS),
        "fact_provenance": [pin],
    }


def _eval_blackout_window(arguments: dict[str, Any], facts: dict[str, Any], pin: dict[str, Any]) -> dict[str, Any]:
    _validate_mode_keys(arguments, "blackout_window")
    bounds = facts["date_bounds"]
    first_date, last_date = str(bounds["first_date"]), str(bounds["last_date"])

    result_kind = req_enum(arguments, "result_kind", RESULT_KINDS)
    period_end = _req_bounded_date(arguments, "period_end_date", first_date, last_date)
    publication = _req_bounded_date(arguments, "publication_date", first_date, last_date)
    dealing = _req_bounded_date(arguments, "dealing_date", first_date, last_date)
    if publication < period_end:
        raise ValueError("publication_date must not precede period_end_date.")

    cutoff_iso = str(facts["app_c3_renumbering_date"])
    use_app_c3 = publication.isoformat() >= cutoff_iso
    spec = facts["blackout_windows"][result_kind]
    notices = facts["blackout_notices"]

    standard_days = int(spec["days"])
    full_start = publication - timedelta(days=standard_days)
    period_span_days = (publication - period_end).days
    shorter_start = publication if publication == period_end else period_end + timedelta(days=1)
    shorter_pre_pub_days = (publication - shorter_start).days
    shorter_applied = shorter_pre_pub_days < standard_days
    blackout_start = shorter_start if shorter_applied else full_start
    blackout_end = publication
    pre_pub_days = (publication - blackout_start).days

    is_pub_day = dealing == publication
    in_blackout = blackout_start <= dealing <= blackout_end
    if is_pub_day:
        status = "prohibited_publication_day"
    elif in_blackout:
        status = "prohibited_blackout"
    else:
        status = "outside_blackout"

    return {
        "ok": True,
        "mode": "blackout_window",
        "rule_id": "hkex.app_c3_blackout_window",
        "regime_applied": "hkex_app_c3_model_code_r_a3" if use_app_c3 else "hkex_app10_model_code_r_a3",
        "result_kind": result_kind,
        "period_end_date": period_end.isoformat(),
        "publication_date": publication.isoformat(),
        "dealing_date": dealing.isoformat(),
        "standard_blackout_days": standard_days,
        "days_period_end_to_publication": period_span_days,
        "shorter_window_applied": shorter_applied,
        "blackout_start_date": blackout_start.isoformat(),
        "blackout_end_date": blackout_end.isoformat(),
        "pre_publication_blackout_days": pre_pub_days,
        "shorter_window_inclusive_anchor": str(notices["shorter_window_inclusive_anchor"]),
        "is_publication_day": is_pub_day,
        "in_blackout_period": in_blackout,
        "dealing_permitted": not in_blackout,
        "exchange_notice_required": True,
        "status": status,
        "rule_ref": str(spec["app_c3_rule_ref"] if use_app_c3 else spec["app10_rule_ref"]),
        "notice_ref": str(notices["app_c3_notice_ref"] if use_app_c3 else notices["app10_notice_ref"]),
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(BLACKOUT_WINDOW_THEOREMS),
        "fact_provenance": [pin],
    }


def _eval_results_calendar(arguments: dict[str, Any], facts: dict[str, Any], pin: dict[str, Any]) -> dict[str, Any]:
    _validate_mode_keys(arguments, "results_calendar")
    bounds = facts["date_bounds"]
    first_date, last_date = str(bounds["first_date"]), str(bounds["last_date"])

    cycle_kind = req_enum(arguments, "cycle_kind", CYCLE_KINDS)
    issuer_domicile = req_enum(arguments, "issuer_domicile", ISSUER_DOMICILES)
    period_end = _req_bounded_date(arguments, "period_end_date", first_date, last_date)

    deadlines = facts["reporting_deadlines"]
    windows = facts["blackout_windows"]
    notices = facts["blackout_notices"]
    cutoff_iso = str(facts["app_c3_renumbering_date"])

    if cycle_kind == "annual":
        res_spec = deadlines["annual_results"]
        rep_spec = deadlines["annual_report"]
        rep_ref = str(rep_spec["rule_ref_hk"] if issuer_domicile == "hong_kong" else rep_spec["rule_ref_overseas_or_prc"])
        blackout_days = int(windows["annual"]["days"])
    else:
        res_spec = deadlines["interim_results"]
        rep_spec = deadlines["interim_report"]
        rep_ref = str(rep_spec["rule_ref"])
        blackout_days = int(windows["half_year"]["days"])

    res_months = int(res_spec["months"])
    rep_months = int(rep_spec["months"])
    res_deadline = _add_months_eom(period_end, res_months)
    rep_deadline = _add_months_eom(period_end, rep_months)

    day_after_pe = period_end + timedelta(days=1)
    full_start = res_deadline - timedelta(days=blackout_days)
    blackout_start_on_deadline = day_after_pe if full_start < day_after_pe else full_start
    use_app_c3 = res_deadline.isoformat() >= cutoff_iso

    return {
        "ok": True,
        "mode": "results_calendar",
        "rule_id": "hkex.mb_ch13_results_calendar",
        "regime_applied": "hkex_mb_ch13_and_app_c3_calendar" if use_app_c3 else "hkex_mb_ch13_and_app10_calendar",
        "cycle_kind": cycle_kind,
        "issuer_domicile": issuer_domicile,
        "period_end_date": period_end.isoformat(),
        "results_deadline_months": res_months,
        "results_deadline_date": res_deadline.isoformat(),
        "results_rule_ref": str(res_spec["rule_ref"]),
        "report_deadline_months": rep_months,
        "report_deadline_date": rep_deadline.isoformat(),
        "report_rule_ref": rep_ref,
        "standard_blackout_days": blackout_days,
        "blackout_start_if_on_deadline": blackout_start_on_deadline.isoformat(),
        "blackout_regime_ref": str(notices["app_c3_calendar_ref"] if use_app_c3 else notices["app10_calendar_ref"]),
        "enforcement_ref": str(facts["enforcement_ref"]),
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(RESULTS_CALENDAR_THEOREMS),
        "fact_provenance": [pin],
    }


def _handle(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    mode = req_enum(arguments, "mode", MODES)
    facts = load_fact_json(FACT_FILE)
    pin = fact_pin_for(FACT_FILE)
    if mode == "reporting_deadline":
        return _eval_reporting_deadline(arguments, facts, pin)
    if mode == "blackout_window":
        return _eval_blackout_window(arguments, facts, pin)
    return _eval_results_calendar(arguments, facts, pin)


HANDLERS = {TOOL: _handle}
