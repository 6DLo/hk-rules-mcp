"""Clean-room Cap. 622 Part 8 Charge Registration & Part 16 Non-HK Company Deadlines Evaluator (?packs=statutes).

Covers:
- Part 8 charge registration (ss. 335, 337, 346; Form NM1; HK$340 Cap. 622K fee):
  exact 1-calendar-month deadline with month-end clamping (not +30 days) and Cap. 1 s. 71(1)(b)
  rollover across Sundays, gazetted public holidays, and severe-weather days (non-holiday Saturday
  does NOT extend). Late registration renders the security void against liquidator and creditors
  and requires a court order under s. 346.
- Part 16 non-Hong Kong company initial registration (s. 776; Form NN1):
  1 calendar month from place_of_business_established_date + Cap. 1 s. 71(1)(b) rollover
  (HK$1,545 electronic / HK$1,720 hard copy; Level 5 HK$50,000 + HK$1,000/day default fine).
- Part 16 non-Hong Kong company annual return (s. 788; Form NN3; Cap. 622K):
  42-day deadline rolled under Cap. 1 s. 71(1)(b) (non-holiday Saturday does NOT extend);
  unrolled 3/6/9-month late-fee cutoffs (HK$180 <=42d, HK$1,200 >42d..<=3m, HK$2,400 >3m..<=6m,
  HK$3,600 >6m..<=9m, HK$4,800 >9m); no Registrar waiver; Level 5 HK$50,000 + HK$1,000/day.
- Part 16 non-Hong Kong company change notices (s. 791; Forms NN6/NN7/NN8/NN9):
  1 calendar month from change_date + Cap. 1 s. 71(1)(b) rollover;
  NN6/NN7/NN8 (s. 791(6)): Level 4 HK$25,000 + HK$700/day default fine;
  NN9 (s. 791(7)): Level 5 HK$50,000 + HK$1,000/day default fine.
"""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_enum, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap622_nonhk_charges_deadlines.json"
HOLIDAYS_FACT_FILE = "facts/hk_public_holidays.json"
RULE_ID = "companies.cap622.nonhk_charges_deadlines"
VERIFICATION_TIER = "tier3_lean4_proved"

MODES = (
    "charge_registration_nm1",
    "nonhk_initial_registration_nn1",
    "nonhk_annual_return_nn3",
    "nonhk_change_notice",
)
DELIVERY_CHANNELS = ("electronic", "hard_copy")
CHANGE_FORMS = ("NN6", "NN7", "NN8", "NN9")

MAX_WEATHER_DATES = 64
MAX_ROLLOVER_DAYS = 90

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap622_part8_part16_commencement": "2014-03-03",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.nm1_on_time_iff_le_effective_deadline",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.nm1_late_triggers_void_and_s346",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.nm1_fee_constant_34000",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.one_month_deadline_eq_add_months_clamped",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.deadline_rollover_unblocked_and_monotone",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.saturday_deadline_does_not_extend",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.sunday_or_holiday_deadline_rolls_forward",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_band_index_monotone",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_fee_monotone",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_fee_bounds",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_on_time_iff_fee_18000",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn3_registrar_waiver_never_permitted",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.part16_default_fines_exact",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.days_late_zero_iff_on_time",
    "HKRules.Rules.Corporate.NonHkChargesDeadlines.nn1_electronic_cheaper_than_hard_copy",
)

_ALLOWED_KEYS = frozenset(
    {
        "mode",
        "creation_date",
        "place_of_business_established_date",
        "anniversary_date",
        "change_date",
        "filing_date",
        "delivery_channel",
        "change_form",
        "severe_weather_dates",
    }
)

_ANCHOR_KEY_BY_MODE: dict[str, str] = {
    "charge_registration_nm1": "creation_date",
    "nonhk_initial_registration_nn1": "place_of_business_established_date",
    "nonhk_annual_return_nn3": "anniversary_date",
    "nonhk_change_notice": "change_date",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap622_charges_nonhk_eval",
        "description": (
            "Evaluates Hong Kong Companies Ordinance (Cap. 622) Part 8 charge registration "
            "(ss. 335/337/346; Form NM1; exact 1-calendar-month deadline with month-end clamping "
            "and Cap. 1 s. 71(1)(b) rollover; HK$340 fee; late voidness & s. 346 court extension) "
            "and Part 16 registered non-Hong Kong company deadlines and Cap. 622K fees: Form NN1 "
            "initial registration (s. 776, 1 month, HK$1,545 e-filing / HK$1,720 hard copy, "
            "Level 5 HK$50,000 + HK$1,000/day), Form NN3 annual return (s. 788, <=42d HK$180, "
            ">42d-3m HK$1,200, >3m-6m HK$2,400, >6m-9m HK$3,600, >9m HK$4,800; no Registrar waiver; "
            "Level 5 HK$50,000 + HK$1,000/day; unrolled 3/6/9-month late cutoffs), and Forms "
            "NN6/NN7/NN8/NN9 change notices (s. 791, 1 calendar month; NN6/NN7/NN8 s. 791(6) Level 4 "
            "HK$25,000 + HK$700/day; NN9 s. 791(7) Level 5 HK$50,000 + HK$1,000/day)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": (
                        "Evaluation mode: 'charge_registration_nm1', 'nonhk_initial_registration_nn1', "
                        "'nonhk_annual_return_nn3', or 'nonhk_change_notice'."
                    ),
                },
                "creation_date": {
                    "type": "string",
                    "description": "Charge creation date (YYYY-MM-DD, >= 2014-03-03; required for charge_registration_nm1).",
                },
                "place_of_business_established_date": {
                    "type": "string",
                    "description": "Date place of business was established in HK (YYYY-MM-DD, >= 2014-03-03; required for nonhk_initial_registration_nn1).",
                },
                "anniversary_date": {
                    "type": "string",
                    "description": "Most recent anniversary of registration in HK (YYYY-MM-DD, >= 2014-03-03; required for nonhk_annual_return_nn3).",
                },
                "change_date": {
                    "type": "string",
                    "description": "Date of corporate change triggering NN6/NN7/NN8/NN9 (YYYY-MM-DD, >= 2014-03-03; required for nonhk_change_notice).",
                },
                "filing_date": {
                    "type": "string",
                    "description": "Actual or proposed delivery/filing date to the Companies Registry (YYYY-MM-DD, >= anchor date).",
                },
                "delivery_channel": {
                    "type": "string",
                    "enum": list(DELIVERY_CHANNELS),
                    "description": (
                        "Optional submission channel for nonhk_initial_registration_nn1 only "
                        "('electronic' HK$1,545 or 'hard_copy' HK$1,720; defaults to 'hard_copy' when omitted)."
                    ),
                },
                "change_form": {
                    "type": "string",
                    "enum": list(CHANGE_FORMS),
                    "description": (
                        "Optional specified Form for nonhk_change_notice only "
                        "('NN6', 'NN7', 'NN8', or 'NN9'; defaults to 'NN6' when omitted)."
                    ),
                },
                "severe_weather_dates": {
                    "type": "array",
                    "maxItems": MAX_WEATHER_DATES,
                    "items": {"type": "string"},
                    "description": (
                        "Optional list of YYYY-MM-DD dates with Gale Signal No. 8+ or Black Rainstorm "
                        "Warning closures for Cap. 1 s. 71(1)(b) deadline rollover."
                    ),
                },
            },
            "required": ["mode", "filing_date"],
            "additionalProperties": False,
        },
    }
]


def _add_calendar_months_clamped(d: dt.date, months: int) -> dt.date:
    month0 = (d.month - 1) + months
    year = d.year + (month0 // 12)
    month = (month0 % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(d.day, max_day))


def _iso_or_none(d: dt.date | None) -> str | None:
    return d.isoformat() if d is not None else None


def _req_strict_iso_date(raw: Any, key: str) -> dt.date:
    if not isinstance(raw, str):
        raise ValueError(f"Field {key!r} must be an ISO YYYY-MM-DD string.")
    if raw != raw.strip() or len(raw) != 10:
        raise ValueError(f"Field {key!r} must be a strict YYYY-MM-DD string without surrounding whitespace.")
    return req_iso_date(raw, key)


def _req_date_present(arguments: dict[str, Any], key: str) -> dt.date:
    if key not in arguments or arguments[key] is None:
        raise ValueError(f"Missing required ISO date field: {key!r}")
    return _req_strict_iso_date(arguments.get(key), key)


def _roll_deadline(
    raw_due: dt.date,
    holidays: dict[str, str],
    weather_set: set[str],
) -> tuple[dt.date, int, bool, list[str]]:
    eff_due = raw_due
    rollover_notes: list[str] = []
    raw_is_non_holiday_sat = (
        raw_due.weekday() == 5
        and raw_due.isoformat() not in holidays
        and raw_due.isoformat() not in weather_set
    )
    if raw_is_non_holiday_sat:
        rollover_notes.append(
            f"{raw_due.isoformat()} is a Saturday (non-holiday): per Companies Registry rule, "
            "Cap. 622 statutory deadlines do NOT extend on a Saturday."
        )
    steps = 0
    while (
        eff_due.weekday() == 6
        or eff_due.isoformat() in holidays
        or eff_due.isoformat() in weather_set
    ):
        if steps >= MAX_ROLLOVER_DAYS:
            raise ValueError(f"Deadline rollover exceeded {MAX_ROLLOVER_DAYS} days.")
        reason = holidays.get(eff_due.isoformat()) or (
            "Severe Weather Warning" if eff_due.isoformat() in weather_set else "Sunday"
        )
        rollover_notes.append(f"{eff_due.isoformat()} ({reason}) -> rolled forward")
        eff_due += dt.timedelta(days=1)
        steps += 1
    return eff_due, steps, raw_is_non_holiday_sat, rollover_notes


def handle_hk_cap622_charges_nonhk_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    if not isinstance(arguments, dict):
        raise ValueError("arguments must be a JSON object")
    unknown = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")

    facts = load_fact_json(FACT_FILE)
    holidays = mcp_server.load_holidays()
    coverage_years = mcp_server.load_holiday_coverage_years()
    commencement = dt.date.fromisoformat(str(facts["cutoffs"]["cap622_part8_part16_commencement"]))

    mode = req_enum(arguments, "mode", MODES)
    filing_date = _req_date_present(arguments, "filing_date")

    anchor_key = _ANCHOR_KEY_BY_MODE[mode]
    for other_mode, other_key in _ANCHOR_KEY_BY_MODE.items():
        if other_mode != mode and other_key in arguments and arguments[other_key] is not None:
            raise ValueError(f"Field {other_key!r} is not valid for mode {mode!r}; expected {anchor_key!r}")

    anchor_date = _req_date_present(arguments, anchor_key)
    if anchor_date < commencement:
        raise ValueError(
            f"{anchor_key} ({anchor_date.isoformat()}) precedes Cap. 622 commencement ({commencement.isoformat()})"
        )
    if filing_date < anchor_date:
        raise ValueError(
            f"filing_date ({filing_date.isoformat()}) cannot precede {anchor_key} ({anchor_date.isoformat()})"
        )

    delivery_channel = "hard_copy"
    if "delivery_channel" in arguments and arguments["delivery_channel"] is not None:
        if mode != "nonhk_initial_registration_nn1":
            raise ValueError(f"'delivery_channel' is only valid for mode 'nonhk_initial_registration_nn1', got {mode!r}")
        delivery_channel = req_enum(arguments, "delivery_channel", DELIVERY_CHANNELS)

    change_form = "NN6"
    if "change_form" in arguments and arguments["change_form"] is not None:
        if mode != "nonhk_change_notice":
            raise ValueError(f"'change_form' is only valid for mode 'nonhk_change_notice', got {mode!r}")
        change_form = req_enum(arguments, "change_form", CHANGE_FORMS)

    raw_weather = arguments.get("severe_weather_dates")
    if raw_weather is None:
        weather_set: set[str] = set()
    elif not isinstance(raw_weather, list) or len(raw_weather) > MAX_WEATHER_DATES:
        raise ValueError(f"severe_weather_dates must be a list of at most {MAX_WEATHER_DATES} dates.")
    else:
        weather_set = {_req_strict_iso_date(x, "severe_weather_dates").isoformat() for x in raw_weather}

    days_from_anchor = (filing_date - anchor_date).days
    m3_cutoff: dt.date | None = None
    m6_cutoff: dt.date | None = None
    m9_cutoff: dt.date | None = None
    delay_band_index: int | None = None
    max_fine_cents: int | None = None
    daily_default_fine_cents: int | None = None
    void_against_liq = False
    debt_accel = False
    court_ext_s346 = False
    warnings: list[str] = []

    if mode == "charge_registration_nm1":
        cfg = facts["charge_registration_nm1"]
        form = str(cfg["form"])
        statutory_section = "Cap. 622 ss. 335, 337, 346; Cap. 622K"
        raw_deadline = _add_calendar_months_clamped(anchor_date, int(cfg["deadline_calendar_months"]))
        deadline_date, rollover_days, raw_is_sat, rollover_notes = _roll_deadline(
            raw_deadline, holidays, weather_set
        )
        is_on_time = filing_date <= deadline_date
        days_late = max(0, (filing_date - deadline_date).days)
        fee_cents = int(cfg["fee_cents"])
        fee_band = "nm1_standard"
        registrar_waiver_permitted = bool(cfg["registrar_waiver_permitted"])
        if not is_on_time:
            void_against_liq = True
            debt_accel = True
            court_ext_s346 = True
            warnings.append(
                "Late Form NM1 under Cap. 622 ss. 335/337: security is void against liquidator and creditors, "
                "debt becomes immediately payable at lender's option (s. 337(6)), and a Court order under s. 346 is required."
            )

    elif mode == "nonhk_initial_registration_nn1":
        cfg = facts["nonhk_initial_registration_nn1"]
        form = str(cfg["form"])
        statutory_section = "Cap. 622 s. 776; Cap. 622K"
        raw_deadline = _add_calendar_months_clamped(anchor_date, int(cfg["deadline_calendar_months"]))
        deadline_date, rollover_days, raw_is_sat, rollover_notes = _roll_deadline(
            raw_deadline, holidays, weather_set
        )
        is_on_time = filing_date <= deadline_date
        days_late = max(0, (filing_date - deadline_date).days)
        if delivery_channel == "electronic":
            fee_cents = int(cfg["fee_electronic_cents"])
            fee_band = "nn1_electronic"
        else:
            fee_cents = int(cfg["fee_hard_copy_cents"])
            fee_band = "nn1_hard_copy"
        registrar_waiver_permitted = bool(cfg["registrar_waiver_permitted"])
        max_fine_cents = int(cfg["max_fine_cents"])
        daily_default_fine_cents = int(cfg["daily_default_fine_cents"])
        if not is_on_time:
            warnings.append(
                "Late Form NN1 under Cap. 622 s. 776: 1-calendar-month deadline from place of business "
                "establishment has passed; Level 5 maximum fine HK$50,000 plus HK$1,000/day default fine applies."
            )

    elif mode == "nonhk_annual_return_nn3":
        cfg = facts["nonhk_annual_return_nn3"]
        form = str(cfg["form"])
        statutory_section = "Cap. 622 s. 788; Cap. 622K"
        on_time_days = int(cfg["on_time_days"])
        raw_deadline = anchor_date + dt.timedelta(days=on_time_days)
        deadline_date, rollover_days, raw_is_sat, rollover_notes = _roll_deadline(
            raw_deadline, holidays, weather_set
        )
        # Unrolled 3 / 6 / 9 calendar-month cutoffs (matching Form NAR1 #143).
        m3_cutoff = _add_calendar_months_clamped(anchor_date, 3)
        m6_cutoff = _add_calendar_months_clamped(anchor_date, 6)
        m9_cutoff = _add_calendar_months_clamped(anchor_date, 9)
        tiers = {int(t["band_index"]): t for t in cfg["tiers"]}
        if filing_date <= deadline_date:
            delay_band_index = 0
        elif filing_date <= m3_cutoff:
            delay_band_index = 1
        elif filing_date <= m6_cutoff:
            delay_band_index = 2
        elif filing_date <= m9_cutoff:
            delay_band_index = 3
        else:
            delay_band_index = 4
        tier = tiers[delay_band_index]
        fee_cents = int(tier["fee_cents"])
        fee_band = str(tier["band"])
        is_on_time = delay_band_index == 0
        days_late = max(0, (filing_date - deadline_date).days)
        registrar_waiver_permitted = bool(cfg["registrar_waiver_permitted"])
        max_fine_cents = int(cfg["max_fine_cents"])
        daily_default_fine_cents = int(cfg["daily_default_fine_cents"])
        if not is_on_time:
            warnings.append(
                "Late Form NN3 under Cap. 622 s. 788 & Cap. 622K: escalated registration fee applies, "
                "Registrar waiver is not permitted, and Level 5 fine HK$50,000 plus HK$1,000/day default fine applies."
            )

    else:
        cfg = facts["nonhk_change_notice"]
        form = change_form
        pen = cfg["penalties_by_form"][change_form]
        fine_level = int(pen["fine_level"])
        max_fine_cents = int(pen["max_fine_cents"])
        daily_default_fine_cents = int(pen["daily_default_fine_cents"])
        statutory_section = f"Cap. 622 s. 791 ({pen['subsection']})"
        raw_deadline = _add_calendar_months_clamped(anchor_date, int(cfg["deadline_calendar_months"]))
        deadline_date, rollover_days, raw_is_sat, rollover_notes = _roll_deadline(
            raw_deadline, holidays, weather_set
        )
        is_on_time = filing_date <= deadline_date
        days_late = max(0, (filing_date - deadline_date).days)
        fee_cents = int(cfg["fee_cents"])
        fee_band = "statutory_notice_no_fee"
        registrar_waiver_permitted = bool(cfg["registrar_waiver_permitted"])
        if not is_on_time:
            warnings.append(
                f"Late {form} change notice under Cap. 622 {pen['subsection']}: 1-calendar-month deadline "
                f"from change_date has passed; Level {fine_level} maximum fine HK${max_fine_cents // 100:,} "
                f"plus HK${daily_default_fine_cents // 100:,}/day default fine applies."
            )

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "mode": mode,
        "form": form,
        "statutory_section": statutory_section,
        "anchor_date": anchor_date.isoformat(),
        "filing_date": filing_date.isoformat(),
        "raw_deadline_date": raw_deadline.isoformat(),
        "deadline_date": deadline_date.isoformat(),
        "rollover_days": rollover_days,
        "raw_due_is_non_holiday_saturday": raw_is_sat,
        "rollover_trace": rollover_notes,
        "month3_cutoff_date": _iso_or_none(m3_cutoff),
        "month6_cutoff_date": _iso_or_none(m6_cutoff),
        "month9_cutoff_date": _iso_or_none(m9_cutoff),
        "days_from_anchor": days_from_anchor,
        "days_late": days_late,
        "is_on_time": is_on_time,
        "delay_band_index": delay_band_index,
        "fee_band": fee_band,
        "fee_cents": fee_cents,
        "void_against_liquidator_and_creditors": void_against_liq,
        "debt_immediately_payable_lender_option": debt_accel,
        "court_extension_required_s346": court_ext_s346,
        "registrar_waiver_permitted": registrar_waiver_permitted,
        "max_fine_cents": max_fine_cents,
        "daily_default_fine_cents": daily_default_fine_cents,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAYS_FACT_FILE)],
    }
    if warnings:
        res["stale_weight_warning"] = " | ".join(warnings)
    mcp_server._note_unchecked_weather(res, raw_weather, deadline_date)
    prior_warning = res.get("stale_weight_warning")
    mcp_server._apply_holiday_coverage_guard(res, (raw_deadline.year, deadline_date.year), coverage_years)
    if prior_warning and res.get("holiday_coverage_complete") is False:
        res["stale_weight_warning"] = f"{prior_warning} | {res['stale_weight_warning']}"
    return res


HANDLERS = {"hk_cap622_charges_nonhk_eval": handle_hk_cap622_charges_nonhk_eval}
