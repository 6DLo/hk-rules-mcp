"""Clean-room Cap. 227 Magistrates summary bars, Cap. 221 Sch. 8 fines & Cap. 570 fixed-penalty escalations.

Covers:
- Cap. 227 s. 26: default 6-calendar-month bar for summary (non-indictable) offences vs explicit ordinance
  overrides and indictable-offence exclusion (with Cap. 1 ss. 3 & 71 calendar-month & rollover rules).
- Cap. 221 ss. 113B, 113C & Sch. 8 (Ord. No. 58 of 1994, commenced 1994-07-08): Levels 1-6 standard fine
  schedule (HK$2,000 / $5,000 / $10,000 / $25,000 / $50,000 / $100,000) & s. 113C(2) legacy conversion.
- Cap. 227 ss. 104(1) (14 clear days review), 105 (14 clear days case stated), and 113 / 114(a) / 114A
  (14 days CFI appeal, s. 113(2) guilty-plea sentence-only gate, s. 114A extension power). Uses conservative
  +14d effective baseline for ss. 104(1)/105 matching Judiciary guidance (no extension jurisdiction).
- Cap. 570 Fixed Penalty (Public Cleanliness and Obstruction) Ordinance, routed strictly by contravention_date:
  - individual_cleanliness: HK$1,500 (from 2003-06-26) -> HK$3,000 (from 2023-10-22, Ord. No. 23 of 2023)
  - shopfront_obstruction (Cap. 228 s. 4A): entered 2016-09-24 (Ord. No. 4 of 2016) HK$1,500 -> HK$6,000
  - unlawful_waste_deposition (Cap. 354 s. 16A): entered ONLY 2023-10-22 (Ord. No. 23 of 2023) HK$6,000
  - Form 1 (s. 3, 21d), Form 2 (s. 6, 10d), magistrate order (s. 9: 1x additional penalty + HK$300 costs).
- Automatically merges locked 1823 Gazette public holidays (`facts/hk_public_holidays.json`) for Cap. 1 s. 71
  rollover and applies `_apply_holiday_coverage_guard` (step-down to `tier1_official_vectors` outside locked years).
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap227_magistrates_summary_bars.json"
RULE_ID = "statutes.cap227.magistrates_summary_bars"
VERIFICATION_TIER = "tier3_lean4_proved"

MODES = (
    "summary_prosecution_bar",
    "cap221_fine_level",
    "review_appeal_window",
    "fixed_penalty_escalation",
)

OFFENCE_CATEGORIES = ("summary", "indictable_or_either_way")
CHALLENGE_ROUTES = ("s104_review", "s105_case_stated", "s113_s114_appeal")
APPEAL_TARGETS = ("conviction", "sentence", "conviction_and_sentence")
CLEANLINESS_CLASSES = (
    "individual_cleanliness",
    "shopfront_obstruction",
    "unlawful_waste_deposition",
)
NOTICE_STAGES = ("form1_initial", "form2_demand", "magistrate_order")

MAX_OVERRIDE_MONTHS = 120
MAX_LEGACY_FINE_CENTS = 10000000
MAX_PROPOSED_FINE_CENTS = 100000000
MAX_HOLIDAY_DATES = 31
MAX_WEATHER_DATES = 31
MAX_ROLLOVER_FUEL = 366

_CANONICAL_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
_CLEAR_DAYS_NOTE = (
    "Conservative +14d deadline per Judiciary guidance "
    "(no extension jurisdiction under Cap. 227 ss. 104/105)."
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap221_sch8_fine_levels_commencement": "1994-07-08",
    "cap570_1500_commencement": "2003-06-26",
    "cap570_obstruction_commencement": "2016-09-24",
    "cap570_ord23_2023_commencement": "2023-10-22",
}

_THEOREMS_SUMMARY_BAR: tuple[str, ...] = (
    "HKRules.Rules.Cap227.MagistratesSummaryBars.s26_summary_bar_limit_and_override",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.s26_indictable_never_time_barred",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.add_months_clamped_valid_and_bounds",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.add_months_clamped_leap_anchors",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.rollover_non_regressing_and_unblocked",
)

_THEOREMS_FINE_LEVEL: tuple[str, ...] = (
    "HKRules.Rules.Cap227.MagistratesSummaryBars.cap221_sch8_strictly_increasing",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.cap221_s113c_level_bounds_exact",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.cap221_s113c_monotone",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.cap221_proposed_fine_excess_zero_iff",
)

_THEOREMS_REVIEW_APPEAL: tuple[str, ...] = (
    "HKRules.Rules.Cap227.MagistratesSummaryBars.cap227_s104_s105_no_extension_and_s114_exact",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.cap227_s113_guilty_plea_blocks_conviction",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.rollover_non_regressing_and_unblocked",
)

_THEOREMS_FIXED_PENALTY: tuple[str, ...] = (
    "HKRules.Rules.Cap227.MagistratesSummaryBars.cap570_escalation_doubles_plus_costs",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.cap570_2023_hike_monotone",
    "HKRules.Rules.Cap227.MagistratesSummaryBars.rollover_non_regressing_and_unblocked",
)

_THEOREMS_BY_MODE: dict[str, tuple[str, ...]] = {
    "summary_prosecution_bar": _THEOREMS_SUMMARY_BAR,
    "cap221_fine_level": _THEOREMS_FINE_LEVEL,
    "review_appeal_window": _THEOREMS_REVIEW_APPEAL,
    "fixed_penalty_escalation": _THEOREMS_FIXED_PENALTY,
}

_ALLOWED_BY_MODE: dict[str, frozenset[str]] = {
    "summary_prosecution_bar": frozenset(
        {
            "mode",
            "governing_date",
            "offence_category",
            "offence_date",
            "information_laid_date",
            "override_months",
            "holiday_dates",
            "severe_weather_dates",
        }
    ),
    "cap221_fine_level": frozenset(
        {
            "mode",
            "governing_date",
            "fine_level",
            "legacy_fine_cents",
            "proposed_fine_cents",
        }
    ),
    "review_appeal_window": frozenset(
        {
            "mode",
            "governing_date",
            "challenge_route",
            "determination_date",
            "filing_date",
            "pleaded_guilty",
            "appeal_target",
            "extension_granted",
            "holiday_dates",
            "severe_weather_dates",
        }
    ),
    "fixed_penalty_escalation": frozenset(
        {
            "mode",
            "governing_date",
            "contravention_date",
            "cleanliness_offence_class",
            "notice_stage",
            "notice_date",
            "payment_date",
            "holiday_dates",
            "severe_weather_dates",
        }
    ),
}

_ALL_ALLOWED_KEYS = frozenset().union(*_ALLOWED_BY_MODE.values())

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap227_magistrates_bars_eval",
        "description": (
            "Evaluates Hong Kong Cap. 227 s. 26 6-month summary prosecution bar (and explicit overrides / "
            "indictable exclusion), Cap. 221 ss. 113B-113C & Sch. 8 standard fine levels 1-6 "
            "(HK$2,000 to HK$100,000, from 1994-07-08), Cap. 227 ss. 104(1)/105/113/114/114A review, case-stated "
            "and CFI appeal windows (conservative +14d per Judiciary guidance, Cap. 1 s. 71 rollover with locked "
            "1823 Gazette holidays), and Cap. 570 public cleanliness, Cap. 228 s. 4A obstruction & Cap. 354 s. 16A "
            "waste fixed-penalty escalations routed by contravention_date (0 floats)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "governing_date"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode selector.",
                },
                "governing_date": {
                    "type": "string",
                    "description": (
                        "Canonical ISO date YYYY-MM-DD of assessment (must be >= 1994-07-08 only for "
                        "cap221_fine_level; Cap. 570 rate regime routes by contravention_date)."
                    ),
                },
                "offence_category": {
                    "type": "string",
                    "enum": list(OFFENCE_CATEGORIES),
                    "description": "Summary (s. 26 applies) vs indictable or either-way (no s. 26 bar).",
                },
                "offence_date": {
                    "type": "string",
                    "description": "Canonical ISO date YYYY-MM-DD when the offence matter arose.",
                },
                "information_laid_date": {
                    "type": "string",
                    "description": "Optional ISO date YYYY-MM-DD when complaint/information was laid (>= offence_date).",
                },
                "override_months": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_OVERRIDE_MONTHS,
                    "description": "Optional explicit ordinance override in calendar months for summary offences (1..120).",
                },
                "fine_level": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 6,
                    "description": "Cap. 221 Sch. 8 standard fine level (1..6); mutually exclusive with legacy_fine_cents.",
                },
                "legacy_fine_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_LEGACY_FINE_CENTS,
                    "description": "Pre-conversion fine amount in HK cents (1..10,000,000) for Cap. 221 s. 113C(2) mapping.",
                },
                "proposed_fine_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_PROPOSED_FINE_CENTS,
                    "description": "Optional proposed fine in HK cents checked against the resolved Sch. 8 ceiling.",
                },
                "challenge_route": {
                    "type": "string",
                    "enum": list(CHALLENGE_ROUTES),
                    "description": "Magistrates challenge route: s104_review, s105_case_stated, or s113_s114_appeal.",
                },
                "determination_date": {
                    "type": "string",
                    "description": "Canonical ISO date YYYY-MM-DD of the magistrate's determination.",
                },
                "filing_date": {
                    "type": "string",
                    "description": "Optional ISO date YYYY-MM-DD of review/case-stated/appeal filing (>= determination_date).",
                },
                "pleaded_guilty": {
                    "type": "boolean",
                    "description": "For s113_s114_appeal only: true if defendant pleaded guilty (must pair with appeal_target).",
                },
                "appeal_target": {
                    "type": "string",
                    "enum": list(APPEAL_TARGETS),
                    "description": "For s113_s114_appeal only: conviction, sentence, or conviction_and_sentence.",
                },
                "extension_granted": {
                    "type": "boolean",
                    "description": "For s113_s114_appeal with filing_date only: true if s. 114A extension was granted.",
                },
                "contravention_date": {
                    "type": "string",
                    "description": "Required for fixed_penalty_escalation: ISO date YYYY-MM-DD selecting Cap. 570 rate & eligibility.",
                },
                "cleanliness_offence_class": {
                    "type": "string",
                    "enum": list(CLEANLINESS_CLASSES),
                    "description": "Cap. 570 class: individual_cleanliness, shopfront_obstruction (Cap. 228 s. 4A), or unlawful_waste_deposition (Cap. 354 s. 16A).",
                },
                "notice_stage": {
                    "type": "string",
                    "enum": list(NOTICE_STAGES),
                    "description": "Cap. 570 stage: form1_initial (21d), form2_demand (10d), or magistrate_order.",
                },
                "notice_date": {
                    "type": "string",
                    "description": "Optional ISO date YYYY-MM-DD of Form 1/Form 2 notice (>= contravention_date).",
                },
                "payment_date": {
                    "type": "string",
                    "description": "Optional ISO date YYYY-MM-DD of payment (requires notice_date, >= notice_date).",
                },
                "holiday_dates": {
                    "type": "array",
                    "maxItems": MAX_HOLIDAY_DATES,
                    "items": {"type": "string"},
                    "description": "Optional extra canonical ISO holiday dates merged with locked 1823 Gazette holidays (date modes only).",
                },
                "severe_weather_dates": {
                    "type": "array",
                    "maxItems": MAX_WEATHER_DATES,
                    "items": {"type": "string"},
                    "description": "Optional canonical ISO dates of T8+ gale or black rainstorm warnings (date modes only).",
                },
            },
        },
    }
]


def _parse_strict_iso(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a canonical YYYY-MM-DD string")
    if len(raw) != 10 or not _CANONICAL_ISO_RE.fullmatch(raw):
        raise ValueError(f"{field} must match canonical YYYY-MM-DD without whitespace")
    d = req_iso_date(raw, field)
    if not (1900 <= d.year <= 2100):
        raise ValueError(f"{field} year must be within 1900..2100")
    return d


def _parse_opt_iso(arguments: dict[str, Any], field: str) -> dt.date | None:
    if field not in arguments:
        return None
    return _parse_strict_iso(arguments[field], field)


def _opt_bounded_int(arguments: dict[str, Any], field: str, lo: int, hi: int) -> int | None:
    if field not in arguments:
        return None
    return req_int(arguments, field, min_val=lo, max_val=hi)


def _parse_date_list(arguments: dict[str, Any], field: str, max_items: int) -> list[dt.date]:
    if field not in arguments:
        return []
    raw = arguments[field]
    if not isinstance(raw, list):
        raise ValueError(f"{field} must be a list of canonical YYYY-MM-DD strings")
    if len(raw) > max_items:
        raise ValueError(f"{field} cannot exceed {max_items} entries")
    return [_parse_strict_iso(item, f"{field}[{idx}]") for idx, item in enumerate(raw)]


def _add_months_clamped(d: dt.date, delta_months: int) -> dt.date:
    total = (d.month - 1) + delta_months
    target_year = d.year + (total // 12)
    target_month = (total % 12) + 1
    last_day = calendar.monthrange(target_year, target_month)[1]
    return dt.date(target_year, target_month, min(d.day, last_day))


def _rollover_deadline_with_holidays(
    raw_deadline: dt.date,
    caller_holidays: list[dt.date],
    weather: list[dt.date],
) -> tuple[dt.date, int, frozenset[int]]:
    """Merge locked 1823 Gazette holidays with caller extras and roll forward per Cap. 1 s. 71(1)(b)."""
    from hk_rules_mcp import mcp_server

    locked = mcp_server.load_holidays()
    coverage_years = mcp_server.load_holiday_coverage_years()
    blocked_iso = set(locked.keys()) | {d.isoformat() for d in caller_holidays} | {d.isoformat() for d in weather}
    cur = raw_deadline
    steps = 0
    while cur.weekday() == 6 or cur.isoformat() in blocked_iso:
        if steps >= MAX_ROLLOVER_FUEL:
            raise ValueError("rollover exceeded maximum 366-day bound")
        cur = cur + dt.timedelta(days=1)
        steps += 1
    return cur, steps, coverage_years


def _check_allowed_keys(arguments: dict[str, Any], mode: str) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    for k, v in arguments.items():
        if v is None:
            raise ValueError(f"Field {k!r} cannot be null")
    unknown = sorted(set(arguments.keys()) - _ALL_ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(unknown)}")
    cross_mode = sorted(set(arguments.keys()) - _ALLOWED_BY_MODE[mode])
    if cross_mode:
        raise ValueError(f"Field(s) not allowed for mode={mode!r}: {', '.join(cross_mode)}")


def _base_result(
    *,
    mode: str,
    regime_applied: str,
    governing_date: dt.date,
    statutory_citation: str,
) -> dict[str, Any]:
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime_applied": regime_applied,
        "mode": mode,
        "governing_date": governing_date.isoformat(),
        "statutory_citation": statutory_citation,
        "offence_category": None,
        "offence_date": None,
        "information_laid_date": None,
        "override_months": None,
        "override_applied": None,
        "bar_applicable": None,
        "applicable_limit_months": None,
        "fine_level": None,
        "legacy_fine_cents": None,
        "proposed_fine_cents": None,
        "max_fine_cents": None,
        "fine_within_ceiling": None,
        "fine_excess_cents": None,
        "challenge_route": None,
        "determination_date": None,
        "filing_date": None,
        "statutory_days": None,
        "clear_days_applied": None,
        "extension_permitted": None,
        "extension_granted": None,
        "pleaded_guilty": None,
        "appeal_target": None,
        "appeal_barred_by_guilty_plea": None,
        "deadline_note": None,
        "contravention_date": None,
        "cleanliness_offence_class": None,
        "notice_stage": None,
        "notice_date": None,
        "payment_date": None,
        "base_fixed_penalty_cents": None,
        "additional_penalty_cents": None,
        "court_costs_cents": None,
        "total_payable_cents": None,
        "raw_deadline_date": None,
        "effective_deadline_date": None,
        "rollover_days": None,
        "within_time": None,
        "time_barred": None,
        "days_remaining": None,
        "days_overdue": None,
        "may_proceed": None,
        "lean_theorems": list(_THEOREMS_BY_MODE[mode]),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_summary_prosecution_bar(
    arguments: dict[str, Any],
    governing_date: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    category = req_enum(arguments, "offence_category", OFFENCE_CATEGORIES)
    offence_date = _parse_strict_iso(arguments.get("offence_date"), "offence_date")
    laid_date = _parse_opt_iso(arguments, "information_laid_date")
    if laid_date is not None and laid_date < offence_date:
        raise ValueError("information_laid_date cannot precede offence_date")
    override_m = _opt_bounded_int(arguments, "override_months", 1, MAX_OVERRIDE_MONTHS)
    has_holidays = "holiday_dates" in arguments
    has_weather = "severe_weather_dates" in arguments

    if category == "indictable_or_either_way":
        if override_m is not None:
            raise ValueError("override_months is only valid for offence_category='summary'")
        if has_holidays or has_weather:
            raise ValueError("holiday_dates and severe_weather_dates are only valid for offence_category='summary'")
        res = _base_result(
            mode="summary_prosecution_bar",
            regime_applied="cap227_s26_indictable_no_bar",
            governing_date=governing_date,
            statutory_citation="Cap. 227 s. 26 (indictable exclusion)",
        )
        res["offence_category"] = category
        res["offence_date"] = offence_date.isoformat()
        res["bar_applicable"] = False
        if laid_date is not None:
            res["information_laid_date"] = laid_date.isoformat()
            res["within_time"] = True
            res["time_barred"] = False
            res["days_overdue"] = 0
            res["may_proceed"] = True
        return res

    holidays = _parse_date_list(arguments, "holiday_dates", MAX_HOLIDAY_DATES)
    weather = _parse_date_list(arguments, "severe_weather_dates", MAX_WEATHER_DATES)
    default_months = facts["cap227"]["s26_summary_default_bar_months"]
    limit_months = override_m if override_m is not None else default_months
    override_applied = override_m is not None
    raw_dl = _add_months_clamped(offence_date, limit_months)
    eff_dl, rollover_days, coverage_years = _rollover_deadline_with_holidays(raw_dl, holidays, weather)

    res = _base_result(
        mode="summary_prosecution_bar",
        regime_applied="cap227_s26_override" if override_applied else "cap227_s26_default_6m",
        governing_date=governing_date,
        statutory_citation=(
            "Cap. 227 s. 26 (statutory override) & Cap. 1 ss. 3, 71"
            if override_applied
            else "Cap. 227 s. 26 & Cap. 1 ss. 3, 71"
        ),
    )
    res["offence_category"] = category
    res["offence_date"] = offence_date.isoformat()
    res["override_months"] = override_m
    res["override_applied"] = override_applied
    res["bar_applicable"] = True
    res["applicable_limit_months"] = limit_months
    res["raw_deadline_date"] = raw_dl.isoformat()
    res["effective_deadline_date"] = eff_dl.isoformat()
    res["rollover_days"] = rollover_days
    if laid_date is not None:
        within = laid_date <= eff_dl
        res["information_laid_date"] = laid_date.isoformat()
        res["within_time"] = within
        res["time_barred"] = not within
        res["days_remaining"] = (eff_dl - laid_date).days if within else 0
        res["days_overdue"] = 0 if within else (laid_date - eff_dl).days
        res["may_proceed"] = within
    mcp_server._apply_holiday_coverage_guard(res, tuple(sorted({raw_dl.year, eff_dl.year})), coverage_years)
    return res


def _eval_cap221_fine_level(
    arguments: dict[str, Any],
    governing_date: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    cap221_start = dt.date.fromisoformat(facts["cutoffs"]["cap221_sch8_fine_levels_commencement"])
    if governing_date < cap221_start:
        raise ValueError(
            f"governing_date {governing_date.isoformat()} precedes Cap. 221 Sch. 8 commencement {cap221_start.isoformat()}"
        )
    sch8: dict[str, int] = facts["cap221_sch8_fine_cents"]
    fine_level = _opt_bounded_int(arguments, "fine_level", 1, 6)
    legacy_cents = _opt_bounded_int(arguments, "legacy_fine_cents", 1, MAX_LEGACY_FINE_CENTS)
    proposed = _opt_bounded_int(arguments, "proposed_fine_cents", 0, MAX_PROPOSED_FINE_CENTS)

    if (fine_level is None) == (legacy_cents is None):
        raise ValueError("Provide exactly one of fine_level or legacy_fine_cents")

    if legacy_cents is not None:
        resolved_level = 6
        for lvl in range(1, 7):
            if legacy_cents <= sch8[f"{lvl}"]:
                resolved_level = lvl
                break
        citation = "Cap. 221 ss. 113B, 113C & Sch. 8"
    else:
        assert fine_level is not None
        resolved_level = fine_level
        citation = "Cap. 221 s. 113B & Sch. 8"

    max_fine = sch8[f"{resolved_level}"]
    res = _base_result(
        mode="cap221_fine_level",
        regime_applied="cap221_sch8_post_1994_07_08",
        governing_date=governing_date,
        statutory_citation=citation,
    )
    res["fine_level"] = resolved_level
    res["legacy_fine_cents"] = legacy_cents
    res["max_fine_cents"] = max_fine
    if proposed is not None:
        within = proposed <= max_fine
        res["proposed_fine_cents"] = proposed
        res["fine_within_ceiling"] = within
        res["fine_excess_cents"] = 0 if within else (proposed - max_fine)
    return res


def _eval_review_appeal_window(
    arguments: dict[str, Any],
    governing_date: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    route = req_enum(arguments, "challenge_route", CHALLENGE_ROUTES)
    det_date = _parse_strict_iso(arguments.get("determination_date"), "determination_date")
    filing_date = _parse_opt_iso(arguments, "filing_date")
    if filing_date is not None and filing_date < det_date:
        raise ValueError("filing_date cannot precede determination_date")

    pleaded_guilty = req_bool(arguments, "pleaded_guilty", default=False) if "pleaded_guilty" in arguments else None
    appeal_target = req_enum(arguments, "appeal_target", APPEAL_TARGETS) if "appeal_target" in arguments else None
    ext_opt = req_bool(arguments, "extension_granted", default=False) if "extension_granted" in arguments else None
    holidays = _parse_date_list(arguments, "holiday_dates", MAX_HOLIDAY_DATES)
    weather = _parse_date_list(arguments, "severe_weather_dates", MAX_WEATHER_DATES)

    cap227 = facts["cap227"]
    deadline_note: str | None = None
    if route == "s104_review":
        if pleaded_guilty is not None or appeal_target is not None or ext_opt is not None:
            raise ValueError("pleaded_guilty, appeal_target, and extension_granted only apply to s113_s114_appeal")
        stat_days = cap227["s104_review_clear_days"]
        clear_days = True
        ext_permitted = False
        regime = "cap227_s104_review_14_clear_days"
        citation = "Cap. 227 s. 104(1) & Cap. 1 s. 71"
        deadline_note = _CLEAR_DAYS_NOTE
    elif route == "s105_case_stated":
        if pleaded_guilty is not None or appeal_target is not None or ext_opt is not None:
            raise ValueError("pleaded_guilty, appeal_target, and extension_granted only apply to s113_s114_appeal")
        stat_days = cap227["s105_case_stated_clear_days"]
        clear_days = True
        ext_permitted = False
        regime = "cap227_s105_case_stated_14_clear_days"
        citation = "Cap. 227 s. 105 & Cap. 1 s. 71"
        deadline_note = _CLEAR_DAYS_NOTE
    else:
        if (pleaded_guilty is None) != (appeal_target is None):
            raise ValueError("Provide pleaded_guilty and appeal_target together, or omit both")
        if ext_opt is not None and filing_date is None:
            raise ValueError("extension_granted requires filing_date")
        stat_days = cap227["s114_appeal_days"]
        clear_days = False
        ext_permitted = True
        regime = "cap227_s113_s114_appeal_14_days"
        citation = "Cap. 227 ss. 113, 114(a), 114A & Cap. 1 s. 71"

    # Conservative +14d baseline for ss. 104(1)/105 (matches Judiciary guidance; no extension power).
    raw_dl = det_date + dt.timedelta(days=stat_days)
    eff_dl, rollover_days, coverage_years = _rollover_deadline_with_holidays(raw_dl, holidays, weather)

    barred_by_plea: bool | None = None
    if route == "s113_s114_appeal" and pleaded_guilty is not None and appeal_target is not None:
        barred_by_plea = pleaded_guilty and appeal_target in ("conviction", "conviction_and_sentence")

    res = _base_result(
        mode="review_appeal_window",
        regime_applied=regime,
        governing_date=governing_date,
        statutory_citation=citation,
    )
    res["challenge_route"] = route
    res["determination_date"] = det_date.isoformat()
    res["statutory_days"] = stat_days
    res["clear_days_applied"] = clear_days
    res["extension_permitted"] = ext_permitted
    res["pleaded_guilty"] = pleaded_guilty
    res["appeal_target"] = appeal_target
    res["appeal_barred_by_guilty_plea"] = barred_by_plea
    res["deadline_note"] = deadline_note
    res["raw_deadline_date"] = raw_dl.isoformat()
    res["effective_deadline_date"] = eff_dl.isoformat()
    res["rollover_days"] = rollover_days

    if filing_date is not None:
        within = filing_date <= eff_dl
        ext_used = (False if ext_opt is None else ext_opt) if ext_permitted else None
        time_ok = within or (ext_permitted and (ext_used is True))
        may_proceed = time_ok and (barred_by_plea is not True)
        res["filing_date"] = filing_date.isoformat()
        res["extension_granted"] = ext_used
        res["within_time"] = within
        res["time_barred"] = not within
        res["days_remaining"] = (eff_dl - filing_date).days if within else 0
        res["days_overdue"] = 0 if within else (filing_date - eff_dl).days
        res["may_proceed"] = may_proceed
    mcp_server._apply_holiday_coverage_guard(res, tuple(sorted({raw_dl.year, eff_dl.year})), coverage_years)
    return res


def _eval_fixed_penalty_escalation(
    arguments: dict[str, Any],
    governing_date: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    cutoffs = facts["cutoffs"]
    cap570 = facts["cap570"]
    cap570_floor = dt.date.fromisoformat(cutoffs["cap570_1500_commencement"])
    obstruction_from = dt.date.fromisoformat(cutoffs["cap570_obstruction_commencement"])
    ord23_from = dt.date.fromisoformat(cutoffs["cap570_ord23_2023_commencement"])

    # Rate regime & scheduled-offence eligibility route strictly by contravention_date (not notice/payment/governing).
    contravention_date = _parse_strict_iso(arguments.get("contravention_date"), "contravention_date")
    if contravention_date < cap570_floor:
        raise ValueError(
            f"contravention_date {contravention_date.isoformat()} precedes supported Cap. 570 floor {cap570_floor.isoformat()}"
        )

    off_cls = req_enum(arguments, "cleanliness_offence_class", CLEANLINESS_CLASSES)
    if off_cls == "shopfront_obstruction" and contravention_date < obstruction_from:
        raise ValueError(
            f"shopfront_obstruction (Cap. 228 s. 4A) entered Cap. 570 on {obstruction_from.isoformat()} (Ord. No. 4 of 2016)"
        )
    if off_cls == "unlawful_waste_deposition" and contravention_date < ord23_from:
        raise ValueError(
            f"unlawful_waste_deposition (Cap. 354 s. 16A) entered Cap. 570 on {ord23_from.isoformat()} (Ord. No. 23 of 2023)"
        )

    stage = req_enum(arguments, "notice_stage", NOTICE_STAGES)
    notice_date = _parse_opt_iso(arguments, "notice_date")
    payment_date = _parse_opt_iso(arguments, "payment_date")
    has_holidays = "holiday_dates" in arguments
    has_weather = "severe_weather_dates" in arguments

    post_2023 = contravention_date >= ord23_from
    if post_2023:
        regime = "cap570_ord23_2023_regime"
        if off_cls == "individual_cleanliness":
            base_cents = cap570["post_2023_individual_cents"]
        elif off_cls == "shopfront_obstruction":
            base_cents = cap570["post_2023_shopfront_cents"]
        else:
            base_cents = cap570["post_2023_waste_16a_cents"]
    else:
        regime = "cap570_pre_2023_1500_regime"
        base_cents = cap570["pre_2023_fixed_penalty_cents"]

    cls_ref = ""
    if off_cls == "shopfront_obstruction":
        cls_ref = " [Cap. 228 s. 4A]"
    elif off_cls == "unlawful_waste_deposition":
        cls_ref = " [Cap. 354 s. 16A]"
    suffix = ", Ord. No. 23 of 2023" if post_2023 else ""

    holidays: list[dt.date] = []
    weather: list[dt.date] = []
    if stage == "magistrate_order":
        if notice_date is not None or payment_date is not None or has_holidays or has_weather:
            raise ValueError(
                "notice_date, payment_date, holiday_dates, and severe_weather_dates are not valid for magistrate_order"
            )
        stat_days: int | None = None
        add_penalty = base_cents
        costs = cap570["magistrate_order_costs_cents"]
        citation = f"Cap. 570 s. 9 (Magistrate order){cls_ref}{suffix}"
    else:
        holidays = _parse_date_list(arguments, "holiday_dates", MAX_HOLIDAY_DATES)
        weather = _parse_date_list(arguments, "severe_weather_dates", MAX_WEATHER_DATES)
        if payment_date is not None and notice_date is None:
            raise ValueError("payment_date requires notice_date")
        if notice_date is not None and notice_date < contravention_date:
            raise ValueError("notice_date cannot precede contravention_date")
        if payment_date is not None and notice_date is not None and payment_date < notice_date:
            raise ValueError("payment_date cannot precede notice_date")
        if stage == "form1_initial":
            stat_days = cap570["form1_payment_days"]
            citation = f"Cap. 570 s. 3 (Form 1){cls_ref}{suffix}"
        else:
            stat_days = cap570["form2_demand_days"]
            citation = f"Cap. 570 s. 6 (Form 2){cls_ref}{suffix}"
        add_penalty = 0
        costs = 0

    total_cents = base_cents + add_penalty + costs
    res = _base_result(
        mode="fixed_penalty_escalation",
        regime_applied=regime,
        governing_date=governing_date,
        statutory_citation=citation,
    )
    res["contravention_date"] = contravention_date.isoformat()
    res["cleanliness_offence_class"] = off_cls
    res["notice_stage"] = stage
    res["statutory_days"] = stat_days
    res["base_fixed_penalty_cents"] = base_cents
    res["additional_penalty_cents"] = add_penalty
    res["court_costs_cents"] = costs
    res["total_payable_cents"] = total_cents

    if stage != "magistrate_order" and notice_date is not None:
        assert stat_days is not None
        raw_dl = notice_date + dt.timedelta(days=stat_days)
        eff_dl, rollover_days, coverage_years = _rollover_deadline_with_holidays(raw_dl, holidays, weather)
        res["notice_date"] = notice_date.isoformat()
        res["raw_deadline_date"] = raw_dl.isoformat()
        res["effective_deadline_date"] = eff_dl.isoformat()
        res["rollover_days"] = rollover_days
        if payment_date is not None:
            within = payment_date <= eff_dl
            res["payment_date"] = payment_date.isoformat()
            res["within_time"] = within
            res["time_barred"] = not within
            res["days_remaining"] = (eff_dl - payment_date).days if within else 0
            res["days_overdue"] = 0 if within else (payment_date - eff_dl).days
        mcp_server._apply_holiday_coverage_guard(res, tuple(sorted({raw_dl.year, eff_dl.year})), coverage_years)
    return res


def eval_cap227_magistrates_bars(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    mode = req_enum(arguments, "mode", MODES)
    _check_allowed_keys(arguments, mode)
    governing_date = _parse_strict_iso(arguments.get("governing_date"), "governing_date")
    facts = load_fact_json(FACT_FILE)

    if mode == "summary_prosecution_bar":
        return _eval_summary_prosecution_bar(arguments, governing_date, facts)
    if mode == "cap221_fine_level":
        return _eval_cap221_fine_level(arguments, governing_date, facts)
    if mode == "review_appeal_window":
        return _eval_review_appeal_window(arguments, governing_date, facts)
    return _eval_fixed_penalty_escalation(arguments, governing_date, facts)


HANDLERS = {
    "hk_cap227_magistrates_bars_eval": eval_cap227_magistrates_bars,
}
