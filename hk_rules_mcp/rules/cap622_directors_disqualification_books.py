"""Clean-room Cap. 32 Part IVA director disqualification & Cap. 622 Part 9 accounting records evaluator.

Covers:
- Cap. 32 Part IVA disqualification period ceilings (CWUMPO, retitled 2014-03-03):
  - s. 168E(3): indictable offence — CFI 15y (180m), District Court 10y (120m), Magistrate 5y (60m)
  - s. 168F: persistent default — 3+ defaults in 5-year lookback (s. 168F(2)), max 5y (60m)
  - s. 168G: fraud in winding up — max 15y (180m)
  - s. 168H(2): unfit directors of insolvent companies — min 1y (12m), max 15y (180m)
  - s. 168I(2)(a): s. 168H application deadline — 4y from winding-up commencement unless court grants leave
  - s. 168J: disqualification after investigation — max 15y (180m)
  - s. 168L: fraudulent trading (s. 275) — max 15y (180m)
  - s. 168K & Fifteenth Schedule: matters for determining unfitness (cited, not misattributed)
  - s. 168M & Twelfth Schedule: contravention offence — indictment level 6 (HK$100,000) + 24m /
    summary level 4 (HK$25,000) + 6m
  - s. 168O: personal liability for relevant company debts incurred while disqualified without leave
- Cap. 622 Part 9 accounting records (commenced 2014-03-03):
  - s. 373: keeping proper accounting records (s. 373(5) HK$300,000; s. 373(6) wilful + 12m; s. 373(7) defence)
  - s. 374: location & 6-month returns if outside HK (s. 374(4)/(5)/(6))
  - s. 377: 7-year preservation after FY end (s. 377(2) period; s. 377(3)/(4)/(5) offence & defence)
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap622_directors_disqualification_books.json"
RULE_ID = "companies.cap622.directors_disqualification_books"
VERIFICATION_TIER = "tier3_lean4_proved"

MODES = (
    "disqualification_ceiling",
    "persistent_default_trigger",
    "dq_contravention_penalty",
    "accounting_records",
)

DQ_GROUNDS = (
    "s168e_indictable_offence",
    "s168f_persistent_default",
    "s168g_fraud_winding_up",
    "s168h_unfit_insolvent",
    "s168j_investigation",
    "s168l_fraudulent_trading",
)

COURT_TIERS = (
    "court_of_first_instance",
    "district_court",
    "magistrate",
)

PROSECUTION_MODES = (
    "indictment",
    "summary",
)

RECORDS_OBLIGATIONS = (
    "s373_keep_records",
    "s374_location_overseas",
    "s377_preservation_7y",
)

MAX_PERIOD_MONTHS = 360
MAX_DEFAULT_DATES = 50
MAX_DEBTS_CENTS = 10**14
MAX_RETURN_MONTHS = 120

_CANONICAL_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap32_cwumpo_cap622_part9_commencement": "2014-03-03",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168e_court_tier_ceiling_order",
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168h_minimum_one_year_and_bounds",
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168i_four_year_application_gate",
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168f_persistent_default_threshold_and_monotone",
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168f_window_count_conservation",
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s168m_contravention_penalty_hierarchy",
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s374_overseas_six_month_boundary",
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.s377_retention_shortfall_zero_iff_after_end",
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.accounting_penalty_wilful_blocks_defence",
    "HKRules.Rules.Cap622.DirectorsDisqualificationBooks.accounting_penalty_non_wilful_defence_clears",
)

_ALLOWED_BY_MODE: dict[str, frozenset[str]] = {
    "disqualification_ceiling": frozenset(
        {
            "mode",
            "governing_date",
            "disqualification_ground",
            "court_tier",
            "proposed_period_months",
            "winding_up_commencement_date",
            "application_date",
            "court_leave_granted",
        }
    ),
    "persistent_default_trigger": frozenset(
        {
            "mode",
            "governing_date",
            "default_dates",
            "proposed_period_months",
        }
    ),
    "dq_contravention_penalty": frozenset(
        {
            "mode",
            "governing_date",
            "prosecution_mode",
            "acting_without_leave",
            "relevant_debts_cents",
        }
    ),
    "accounting_records": frozenset(
        {
            "mode",
            "governing_date",
            "records_obligation",
            "fy_end_date",
            "disposal_date",
            "months_between_hk_returns",
            "records_kept_compliant",
            "wilful_default",
            "competent_person_defence",
        }
    ),
}

_ALL_ALLOWED_KEYS = frozenset().union(*_ALLOWED_BY_MODE.values())

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap622_directors_dq_books_eval",
        "description": (
            "Evaluates Hong Kong Cap. 32 Part IVA director disqualification ceilings & offences "
            "(ss. 168E/168F/168G/168H/168I(2)/168J/168L/168M/168O & Schs. 12 & 15) and Cap. 622 Part 9 "
            "accounting records rules (ss. 373/374/377 7-year retention, 6-month overseas returns, "
            "HK$300,000 fine & 12-month wilful imprisonment ceiling, statutory defence exclusion on wilful "
            "default) using exact integer arithmetic (0 floats)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "governing_date"],
            "properties": {
                "mode": {"type": "string", "enum": list(MODES)},
                "governing_date": {
                    "type": "string",
                    "description": "Canonical ISO date YYYY-MM-DD (>= 2014-03-03).",
                },
                "disqualification_ground": {"type": "string", "enum": list(DQ_GROUNDS)},
                "court_tier": {"type": "string", "enum": list(COURT_TIERS)},
                "proposed_period_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_PERIOD_MONTHS,
                },
                "winding_up_commencement_date": {"type": "string"},
                "application_date": {"type": "string"},
                "court_leave_granted": {"type": "boolean"},
                "default_dates": {
                    "type": "array",
                    "maxItems": MAX_DEFAULT_DATES,
                    "items": {"type": "string"},
                    "description": "Canonical ISO dates (YYYY-MM-DD) of statutory default convictions/orders.",
                },
                "prosecution_mode": {"type": "string", "enum": list(PROSECUTION_MODES)},
                "acting_without_leave": {"type": "boolean"},
                "relevant_debts_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_DEBTS_CENTS,
                },
                "records_obligation": {"type": "string", "enum": list(RECORDS_OBLIGATIONS)},
                "fy_end_date": {"type": "string"},
                "disposal_date": {"type": "string"},
                "months_between_hk_returns": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_RETURN_MONTHS,
                },
                "records_kept_compliant": {"type": "boolean"},
                "wilful_default": {"type": "boolean"},
                "competent_person_defence": {"type": "boolean"},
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
    if isinstance(d, str):
        d = dt.date.fromisoformat(d)
    if not (1900 <= d.year <= 2100):
        raise ValueError(f"{field} year must be within 1900..2100")
    return d


def _parse_optional_iso(arguments: dict[str, Any], field: str) -> dt.date | None:
    if field not in arguments or arguments[field] is None:
        return None
    return _parse_strict_iso(arguments[field], field)


def _req_bounded_int(arguments: dict[str, Any], field: str, lo: int, hi: int) -> int:
    val = req_int(arguments, field)
    if val < lo or val > hi:
        raise ValueError(f"{field} must be between {lo} and {hi}")
    return val


def _opt_bounded_int(arguments: dict[str, Any], field: str, lo: int, hi: int) -> int | None:
    if field not in arguments or arguments[field] is None:
        return None
    return _req_bounded_int(arguments, field, lo, hi)


def _req_strict_bool(arguments: dict[str, Any], field: str) -> bool:
    if field not in arguments or arguments[field] is None:
        raise ValueError(f"{field} is required")
    return req_bool(arguments, field, default=False)


def _opt_strict_bool(arguments: dict[str, Any], field: str) -> bool | None:
    if field not in arguments or arguments[field] is None:
        return None
    raw = arguments[field]
    if not isinstance(raw, bool):
        raise ValueError(f"{field} must be a boolean")
    return raw


def _add_years_clamped(d: dt.date, delta_years: int) -> dt.date:
    target_year = d.year + delta_years
    last_day = calendar.monthrange(target_year, d.month)[1]
    return dt.date(target_year, d.month, min(d.day, last_day))


def _base_result(*, mode: str, regime_applied: str, governing_date: dt.date, statutory_citation: str) -> dict[str, Any]:
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime_applied": regime_applied,
        "mode": mode,
        "governing_date": governing_date.isoformat(),
        "statutory_citation": statutory_citation,
        "disqualification_ground": None,
        "court_tier": None,
        "min_period_months": None,
        "max_period_months": None,
        "max_period_years": None,
        "proposed_period_months": None,
        "period_within_statutory_range": None,
        "period_below_minimum": None,
        "period_exceeds_ceiling": None,
        "winding_up_commencement_date": None,
        "application_deadline_date": None,
        "application_date": None,
        "application_within_time": None,
        "court_leave_granted": None,
        "application_may_proceed": None,
        "lookback_window_years": None,
        "lookback_start_date": None,
        "default_trigger_threshold": None,
        "defaults_within_window": None,
        "defaults_outside_window": None,
        "persistent_default_triggered": None,
        "prosecution_mode": None,
        "acting_without_leave": None,
        "relevant_debts_cents": None,
        "personal_liability_triggered": None,
        "personal_debt_liability_cents": None,
        "records_obligation": None,
        "fy_end_date": None,
        "retention_years": None,
        "retention_end_date": None,
        "earliest_lawful_disposal_date": None,
        "disposal_date": None,
        "retention_shortfall_days": None,
        "months_between_hk_returns": None,
        "max_return_interval_months": None,
        "obligation_compliant": None,
        "wilful_default": None,
        "statutory_defence_available": None,
        "statutory_defence_applied": None,
        "offence_committed": None,
        "statutory_max_fine_cents": None,
        "statutory_max_imprisonment_months": None,
        "max_fine_cents": None,
        "max_imprisonment_months": None,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _check_allowed_keys(arguments: dict[str, Any], mode: str) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    unknown = sorted(set(arguments.keys()) - _ALL_ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(unknown)}")
    cross_mode = sorted(
        k for k in (set(arguments.keys()) - _ALLOWED_BY_MODE[mode]) if arguments[k] is not None
    )
    if cross_mode:
        raise ValueError(f"Field(s) not allowed for mode={mode!r}: {', '.join(cross_mode)}")


def _eval_disqualification_ceiling(
    arguments: dict[str, Any],
    governing_date: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    dq = facts["disqualification"]
    ground = req_enum(arguments, "disqualification_ground", DQ_GROUNDS)
    proposed = _opt_bounded_int(arguments, "proposed_period_months", 0, MAX_PERIOD_MONTHS)
    court_tier_present = "court_tier" in arguments and arguments["court_tier"] is not None
    wu_date = _parse_optional_iso(arguments, "winding_up_commencement_date")
    app_date = _parse_optional_iso(arguments, "application_date")
    leave_opt = _opt_strict_bool(arguments, "court_leave_granted")

    court_tier: str | None = None
    if ground == "s168e_indictable_offence":
        court_tier = req_enum(arguments, "court_tier", COURT_TIERS)
        if court_tier == "court_of_first_instance":
            min_m, max_m = 0, int(dq["s168e_cfi_max_months"])
            citation = "Cap. 32 s. 168E(3)(a)"
        elif court_tier == "district_court":
            min_m, max_m = 0, int(dq["s168e_dc_max_months"])
            citation = "Cap. 32 s. 168E(3)(b)"
        else:
            min_m, max_m = 0, int(dq["s168e_magistrate_max_months"])
            citation = "Cap. 32 s. 168E(3)(c)"
    else:
        if court_tier_present:
            raise ValueError("court_tier is only valid for disqualification_ground='s168e_indictable_offence'")
        if ground == "s168f_persistent_default":
            min_m, max_m = 0, int(dq["s168f_max_months"])
            citation = "Cap. 32 s. 168F"
        elif ground == "s168g_fraud_winding_up":
            min_m, max_m = 0, int(dq["s168g_max_months"])
            citation = "Cap. 32 s. 168G"
        elif ground == "s168h_unfit_insolvent":
            min_m, max_m = int(dq["s168h_min_months"]), int(dq["s168h_max_months"])
            citation = "Cap. 32 ss. 168H(2), 168I(2)(a), 168K & Sch. 15"
        elif ground == "s168j_investigation":
            min_m, max_m = 0, int(dq["s168j_max_months"])
            citation = "Cap. 32 s. 168J"
        else:
            min_m, max_m = 0, int(dq["s168l_max_months"])
            citation = "Cap. 32 s. 168L"

    if ground != "s168h_unfit_insolvent":
        if wu_date is not None or app_date is not None or leave_opt is not None:
            raise ValueError(
                "winding_up_commencement_date, application_date, and court_leave_granted are only valid "
                "for disqualification_ground='s168h_unfit_insolvent'"
            )

    if app_date is not None and wu_date is None:
        raise ValueError("application_date requires winding_up_commencement_date")
    if leave_opt is not None and app_date is None:
        raise ValueError("court_leave_granted requires application_date")

    deadline_date: dt.date | None = None
    within_time: bool | None = None
    leave_out: bool | None = None
    may_proceed: bool | None = None
    if wu_date is not None:
        if wu_date > governing_date:
            raise ValueError("winding_up_commencement_date cannot be after governing_date")
        limit_years = int(dq["s168i_application_limit_years"])
        # Cap. 32 s. 168I(2)(a): "4 years beginning ... with the day" is inclusive of the starting day.
        deadline_date = _add_years_clamped(wu_date, limit_years) - dt.timedelta(days=1)
        if app_date is not None:
            if app_date < wu_date:
                raise ValueError("application_date cannot precede winding_up_commencement_date")
            if app_date > governing_date:
                raise ValueError("application_date cannot be after governing_date")
            within_time = app_date <= deadline_date
            leave_out = False if leave_opt is None else leave_opt
            may_proceed = within_time or leave_out

    res = _base_result(
        mode="disqualification_ceiling",
        regime_applied="cwumpo_cap32_part_iva_post_2014",
        governing_date=governing_date,
        statutory_citation=citation,
    )
    res["disqualification_ground"] = ground
    res["court_tier"] = court_tier
    res["min_period_months"] = min_m
    res["max_period_months"] = max_m
    res["max_period_years"] = max_m // 12
    if proposed is not None:
        below = proposed < min_m
        exceeds = proposed > max_m
        res["proposed_period_months"] = proposed
        res["period_below_minimum"] = below
        res["period_exceeds_ceiling"] = exceeds
        res["period_within_statutory_range"] = (not below) and (not exceeds)
    if wu_date is not None and deadline_date is not None:
        res["winding_up_commencement_date"] = wu_date.isoformat()
        res["application_deadline_date"] = deadline_date.isoformat()
    if app_date is not None:
        res["application_date"] = app_date.isoformat()
        res["application_within_time"] = within_time
        res["court_leave_granted"] = leave_out
        res["application_may_proceed"] = may_proceed
    return res


def _eval_persistent_default_trigger(
    arguments: dict[str, Any],
    governing_date: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    dq = facts["disqualification"]
    if "default_dates" not in arguments or arguments["default_dates"] is None:
        raise ValueError("default_dates is required for mode='persistent_default_trigger'")
    raw_dates = arguments["default_dates"]
    if not isinstance(raw_dates, list):
        raise ValueError("default_dates must be a list of canonical YYYY-MM-DD strings")
    if len(raw_dates) > MAX_DEFAULT_DATES:
        raise ValueError(f"default_dates cannot exceed {MAX_DEFAULT_DATES} entries")
    parsed_dates: list[dt.date] = []
    for idx, item in enumerate(raw_dates):
        d = _parse_strict_iso(item, f"default_dates[{idx}]")
        if d > governing_date:
            raise ValueError(f"default_dates[{idx}] cannot be after governing_date")
        parsed_dates.append(d)

    lookback_years = int(dq["s168f_lookback_years"])
    threshold = int(dq["s168f_default_trigger_count"])
    max_m = int(dq["s168f_max_months"])
    # Cap. 32 s. 168F(2): "within the 5-year period ending with the date of the application"
    # (inclusive of governing_date -> starts on the day after the 5-year prior anniversary).
    lookback_start = _add_years_clamped(governing_date, -lookback_years) + dt.timedelta(days=1)

    within = sum(1 for d in parsed_dates if lookback_start <= d <= governing_date)
    outside = len(parsed_dates) - within
    triggered = within >= threshold

    proposed = _opt_bounded_int(arguments, "proposed_period_months", 0, MAX_PERIOD_MONTHS)

    res = _base_result(
        mode="persistent_default_trigger",
        regime_applied="cwumpo_cap32_part_iva_post_2014",
        governing_date=governing_date,
        statutory_citation="Cap. 32 s. 168F(1)-(2)",
    )
    res["disqualification_ground"] = "s168f_persistent_default"
    res["min_period_months"] = 0
    res["max_period_months"] = max_m
    res["max_period_years"] = max_m // 12
    res["lookback_window_years"] = lookback_years
    res["lookback_start_date"] = lookback_start.isoformat()
    res["default_trigger_threshold"] = threshold
    res["defaults_within_window"] = within
    res["defaults_outside_window"] = outside
    res["persistent_default_triggered"] = triggered
    if proposed is not None:
        exceeds = proposed > max_m
        res["proposed_period_months"] = proposed
        res["period_below_minimum"] = False
        res["period_exceeds_ceiling"] = exceeds
        res["period_within_statutory_range"] = not exceeds
    return res


def _eval_dq_contravention_penalty(
    arguments: dict[str, Any],
    governing_date: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    cv = facts["contravention"]
    pros_mode = req_enum(arguments, "prosecution_mode", PROSECUTION_MODES)
    without_leave = _req_strict_bool(arguments, "acting_without_leave")
    debts = _opt_bounded_int(arguments, "relevant_debts_cents", 0, MAX_DEBTS_CENTS)

    if pros_mode == "indictment":
        stat_fine = int(cv["indictment_level6_fine_cents"])
        stat_impr = int(cv["indictment_max_imprisonment_months"])
        citation = "Cap. 32 ss. 168M, 168O & Sch. 12 (indictment)"
    else:
        stat_fine = int(cv["summary_level4_fine_cents"])
        stat_impr = int(cv["summary_max_imprisonment_months"])
        citation = "Cap. 32 ss. 168M, 168O & Sch. 12 (summary)"

    res = _base_result(
        mode="dq_contravention_penalty",
        regime_applied="cwumpo_cap32_part_iva_post_2014",
        governing_date=governing_date,
        statutory_citation=citation,
    )
    res["prosecution_mode"] = pros_mode
    res["acting_without_leave"] = without_leave
    res["offence_committed"] = without_leave
    res["statutory_max_fine_cents"] = stat_fine
    res["statutory_max_imprisonment_months"] = stat_impr
    res["max_fine_cents"] = stat_fine if without_leave else 0
    res["max_imprisonment_months"] = stat_impr if without_leave else 0
    res["personal_liability_triggered"] = without_leave
    if debts is not None:
        res["relevant_debts_cents"] = debts
        res["personal_debt_liability_cents"] = debts if without_leave else 0
    return res


def _eval_accounting_records(
    arguments: dict[str, Any],
    governing_date: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    ar = facts["accounting_records"]
    oblig = req_enum(arguments, "records_obligation", RECORDS_OBLIGATIONS)
    wilful = _req_strict_bool(arguments, "wilful_default")
    defence_opt = _opt_strict_bool(arguments, "competent_person_defence")
    fy_end = _parse_optional_iso(arguments, "fy_end_date")
    disposal = _parse_optional_iso(arguments, "disposal_date")
    months_ret = _opt_bounded_int(arguments, "months_between_hk_returns", 0, MAX_RETURN_MONTHS)
    kept_ok = _opt_strict_bool(arguments, "records_kept_compliant")

    stat_fine = int(ar["max_fine_cents"])
    stat_impr = (
        int(ar["wilful_max_imprisonment_months"])
        if wilful
        else int(ar["non_wilful_max_imprisonment_months"])
    )
    retention_years = int(ar["s377_retention_years"])
    max_ret_months = int(ar["s374_overseas_max_return_months"])

    compliant: bool | None = None
    ret_end: dt.date | None = None
    earliest_disposal: dt.date | None = None
    shortfall_days: int | None = None

    if oblig == "s373_keep_records":
        if fy_end is not None or disposal is not None or months_ret is not None:
            raise ValueError(
                "fy_end_date, disposal_date, and months_between_hk_returns are not valid for s373_keep_records"
            )
        if kept_ok is None:
            raise ValueError("records_kept_compliant is required for records_obligation='s373_keep_records'")
        compliant = kept_ok
        citation = "Cap. 622 s. 373(5)-(7)"
    elif oblig == "s374_location_overseas":
        if fy_end is not None or disposal is not None or kept_ok is not None:
            raise ValueError(
                "fy_end_date, disposal_date, and records_kept_compliant are not valid for s374_location_overseas"
            )
        if months_ret is None:
            raise ValueError(
                "months_between_hk_returns is required for records_obligation='s374_location_overseas'"
            )
        compliant = months_ret <= max_ret_months
        citation = "Cap. 622 s. 374(2), (4)-(6)"
    else:
        if months_ret is not None or kept_ok is not None:
            raise ValueError(
                "months_between_hk_returns and records_kept_compliant are not valid for s377_preservation_7y"
            )
        if fy_end is None:
            raise ValueError("fy_end_date is required for records_obligation='s377_preservation_7y'")
        ret_end = _add_years_clamped(fy_end, retention_years)
        earliest_disposal = ret_end + dt.timedelta(days=1)
        if disposal is not None:
            if disposal < fy_end:
                raise ValueError("disposal_date cannot precede fy_end_date")
            if disposal >= earliest_disposal:
                compliant = True
                shortfall_days = 0
            else:
                compliant = False
                shortfall_days = (earliest_disposal - disposal).days
        citation = "Cap. 622 s. 377(2)-(5)"

    res = _base_result(
        mode="accounting_records",
        regime_applied="cap622_part9_accounting_records_post_2014",
        governing_date=governing_date,
        statutory_citation=citation,
    )
    res["records_obligation"] = oblig
    res["wilful_default"] = wilful
    res["statutory_max_fine_cents"] = stat_fine
    res["statutory_max_imprisonment_months"] = stat_impr

    if oblig == "s374_location_overseas":
        res["months_between_hk_returns"] = months_ret
        res["max_return_interval_months"] = max_ret_months
    elif oblig == "s377_preservation_7y":
        assert fy_end is not None and ret_end is not None and earliest_disposal is not None
        res["fy_end_date"] = fy_end.isoformat()
        res["retention_years"] = retention_years
        res["retention_end_date"] = ret_end.isoformat()
        res["earliest_lawful_disposal_date"] = earliest_disposal.isoformat()
        if disposal is not None:
            res["disposal_date"] = disposal.isoformat()
            res["retention_shortfall_days"] = shortfall_days

    if compliant is None:
        if defence_opt is not None:
            raise ValueError("competent_person_defence requires disposal_date when checking s377_preservation_7y")
        return res

    res["obligation_compliant"] = compliant
    if compliant:
        res["statutory_defence_available"] = False
        res["statutory_defence_applied"] = False
        res["offence_committed"] = False
        res["max_fine_cents"] = 0
        res["max_imprisonment_months"] = 0
    elif wilful:
        res["statutory_defence_available"] = False
        res["statutory_defence_applied"] = False
        res["offence_committed"] = True
        res["max_fine_cents"] = stat_fine
        res["max_imprisonment_months"] = stat_impr
    else:
        defence_used = False if defence_opt is None else defence_opt
        res["statutory_defence_available"] = True
        res["statutory_defence_applied"] = defence_used
        res["offence_committed"] = not defence_used
        res["max_fine_cents"] = 0 if defence_used else stat_fine
        res["max_imprisonment_months"] = 0
    return res


def eval_cap622_directors_dq_books(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    mode = req_enum(arguments, "mode", MODES)
    _check_allowed_keys(arguments, mode)
    governing_date = _parse_strict_iso(arguments.get("governing_date"), "governing_date")
    facts = load_fact_json(FACT_FILE)
    commencement = dt.date.fromisoformat(str(facts["cutoffs"]["cap32_cwumpo_cap622_part9_commencement"]))
    if governing_date < commencement:
        raise ValueError(
            f"governing_date {governing_date.isoformat()} precedes commencement {commencement.isoformat()}"
        )

    if mode == "disqualification_ceiling":
        return _eval_disqualification_ceiling(arguments, governing_date, facts)
    if mode == "persistent_default_trigger":
        return _eval_persistent_default_trigger(arguments, governing_date, facts)
    if mode == "dq_contravention_penalty":
        return _eval_dq_contravention_penalty(arguments, governing_date, facts)
    return _eval_accounting_records(arguments, governing_date, facts)


HANDLERS = {
    "hk_cap622_directors_dq_books_eval": eval_cap622_directors_dq_books,
}
