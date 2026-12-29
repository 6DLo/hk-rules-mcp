"""Cap. 629 CBNI HK$120,000 declaration & Cap. 60E 14-day trade declarations."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_cbni_trade_declaration_eval"
RULE_ID = "cap629_cap60e.cbni_trade_declarations"
FACT_FILE = "facts/cap629_cap60_cbni_trade_declarations.json"
STATUTORY_CUTOFFS = {
    "cap629_cbni_declaration_2018": "2018-07-16",
    "cap60e_tdec_200_cap_2018": "2018-08-01",
}

MODES = ("cbni_cap629", "trade_cap60e")
CROSSING_MODES = (
    "arrival_control_point",
    "departure_control_point",
    "cargo_import",
    "cargo_export",
    "transit_air_no_immigration",
)
DECLARATION_TYPES = (
    "non_food_import",
    "food_import",
    "export_general",
    "re_export",
    "domestic_export_non_clothing",
    "domestic_export_clothing_footwear",
)
TIER1 = "tier1_official_vectors"
TIER3 = "tier3_lean4_proved"
CAP60E_2012_CUTOFF = "2012-08-01"
MAX_LIST_DATES = 64
MAX_AMOUNT_CENTS = 100_000_000_000_000
MAX_AGE_YEARS = 150

CBNI_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_regime_routes_by_effective_date",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_threshold_strict_gt_120k",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_transit_exempt_from_declaration",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_young_person_accompanied_duty_on_adult",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_discharge_iff_eligible_traveller_breach",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_cargo_and_false_decl_ineligible_for_discharge",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.cbni_offence_max_ceiling_exact",
)

TRADE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_zero_value_zero_charges",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_food_import_flat_20_cents",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_ad_valorem_base_tier_exact",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_post_2018_charge_capped_at_200",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_pre_2018_charge_uncapped",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_ad_valorem_monotone",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_clothing_levy_uncapped_exact",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_deadline_rollover_ge_raw_and_unblocked",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_on_time_zero_penalty",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_late_penalty_doubles_above_20k",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_late_penalty_monotone_in_date_and_value",
    "HKRules.Rules.Cap629.CbniTradeDeclarations.trade_total_payable_conservation",
)

_DAY = {"type": "string", "format": "date"}
_CBNI_KEYS = frozenset({
    "mode",
    "crossing_date",
    "crossing_mode",
    "total_cbni_cents",
    "traveller_age_years",
    "accompanied_by_adult",
    "customs_officer_requested_disclosure",
    "declared_or_disclosed",
    "made_false_declaration",
    "is_first_time_cbni_breach",
    "no_prior_ml_tf_conviction",
    "suspected_crime_or_terrorist_property",
})
_TRADE_KEYS = frozenset({
    "mode",
    "movement_date",
    "lodgement_date",
    "declaration_type",
    "goods_value_cents",
    "holidays",
    "severe_weather_days",
})
_ALL_KEYS = _CBNI_KEYS | _TRADE_KEYS

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Hong Kong Cap. 629 Cross-boundary Movement of Physical Currency and Bearer Negotiable "
            "Instruments (CBNI) HK$120,000 declaration evaluator (eff. 2018-07-16; HK$2,000 first-time "
            "traveller fixed-penalty discharge vs. HK$500,000 / 24 months prosecution ceiling) and "
            "Cap. 60E 14-day Import/Export Trade Declaration evaluator (Cap. 1 s. 71(1)(b) Sunday, "
            "holiday, and severe-weather rollover; HK$0.20 + HK$0.125/HK$1,000 rounded up to HK$0.10; "
            "HK$200 cap eff. 2018-08-01; Form 1A food flat HK$0.20; Cap. 318 clothing levy; and reg. 7(2) "
            "tiered late-declaration penalty ladder). All amounts in integer HK cents."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode: cbni_cap629 or trade_cap60e.",
                },
                "crossing_date": {
                    **_DAY,
                    "description": "cbni_cap629: Date of crossing (YYYY-MM-DD). Cutoff 2018-07-16.",
                },
                "crossing_mode": {
                    "type": "string",
                    "enum": list(CROSSING_MODES),
                    "description": "cbni_cap629: Crossing channel/mode.",
                },
                "total_cbni_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "cbni_cap629: Total physical currency and bearer negotiable instruments in integer HK cents.",
                },
                "traveller_age_years": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AGE_YEARS,
                    "description": "cbni_cap629: Optional traveller age (default 18; < 16 is a young person).",
                },
                "accompanied_by_adult": {
                    "type": "boolean",
                    "description": "cbni_cap629: True if a young person (< 16) is accompanied by an adult who knows of the CBNIs.",
                },
                "customs_officer_requested_disclosure": {
                    "type": "boolean",
                    "description": "cbni_cap629: For departure_control_point only, whether a Customs officer requested disclosure (default true).",
                },
                "declared_or_disclosed": {
                    "type": "boolean",
                    "description": "cbni_cap629: True if the required declaration or disclosure was made (default true).",
                },
                "made_false_declaration": {
                    "type": "boolean",
                    "description": "cbni_cap629: True if a false declaration or false disclosure was made (default false).",
                },
                "is_first_time_cbni_breach": {
                    "type": "boolean",
                    "description": "cbni_cap629: True if first-time Cap. 629 breach (default true).",
                },
                "no_prior_ml_tf_conviction": {
                    "type": "boolean",
                    "description": "cbni_cap629: True if no prior money-laundering or terrorist-financing conviction (default true).",
                },
                "suspected_crime_or_terrorist_property": {
                    "type": "boolean",
                    "description": "cbni_cap629: True if CBNIs are reasonably suspected to be crime proceeds or terrorist property (default false).",
                },
                "movement_date": {
                    **_DAY,
                    "description": "trade_cap60e: Date of importation or exportation (YYYY-MM-DD).",
                },
                "lodgement_date": {
                    **_DAY,
                    "description": "trade_cap60e: Date the trade declaration is lodged (must be >= movement_date).",
                },
                "declaration_type": {
                    "type": "string",
                    "enum": list(DECLARATION_TYPES),
                    "description": "trade_cap60e: Import/export declaration category (Form 1, 1A, 2, or 2A).",
                },
                "goods_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "trade_cap60e: Total declared value of goods in integer HK cents.",
                },
                "holidays": {
                    "type": "array",
                    "maxItems": MAX_LIST_DATES,
                    "items": _DAY,
                    "description": "trade_cap60e: Optional gazetted general holiday dates (YYYY-MM-DD) for Cap. 1 s. 71(1)(b) rollover.",
                },
                "severe_weather_days": {
                    "type": "array",
                    "maxItems": MAX_LIST_DATES,
                    "items": _DAY,
                    "description": "trade_cap60e: Optional T8+ gale warning or black rainstorm dates (YYYY-MM-DD) for Cap. 1 s. 71(1)(b) rollover.",
                },
            },
            "required": ["mode"],
            "additionalProperties": False,
        },
    }
]


def _req_canonical_date(raw: Any, field: str, min_date: str, max_date: str) -> date:
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a strict YYYY-MM-DD string.")
    day = req_iso_date(raw, field)
    if raw != day.isoformat():
        raise ValueError(f"{field} must be a canonical YYYY-MM-DD string without whitespace.")
    if not (min_date <= raw <= max_date):
        raise ValueError(f"{field} must be between {min_date} and {max_date}.")
    return day


def _req_date_list(arguments: dict[str, Any], key: str, max_len: int, min_date: str, max_date: str) -> list[date]:
    if key not in arguments:
        return []
    raw = arguments[key]
    if not isinstance(raw, list):
        raise ValueError(f"{key} must be an array of YYYY-MM-DD strings.")
    if len(raw) > max_len:
        raise ValueError(f"{key} cannot contain more than {max_len} dates.")
    return [_req_canonical_date(item, f"{key}[{idx}]", min_date, max_date) for idx, item in enumerate(raw)]


def _add_months(day: date, months: int) -> date:
    total_months = (day.year * 12 + (day.month - 1)) + months
    year = total_months // 12
    month = (total_months % 12) + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def _rollover_deadline(raw_due: date, holidays: list[date], weather: list[date]) -> tuple[date, int]:
    blocked = set(holidays) | set(weather)
    cur = raw_due
    steps = 0
    while cur.weekday() == 6 or cur in blocked:
        cur += timedelta(days=1)
        steps += 1
        if steps > 366:
            raise ValueError("Holiday/severe-weather rollover exceeded 366 consecutive days.")
    return cur, steps


def _eval_cbni(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    extra = set(arguments.keys()) - _CBNI_KEYS
    if extra:
        raise ValueError(f"Unexpected fields for mode cbni_cap629: {', '.join(sorted(extra))}.")
    if "crossing_date" not in arguments or "crossing_mode" not in arguments or "total_cbni_cents" not in arguments:
        raise ValueError("mode cbni_cap629 requires crossing_date, crossing_mode, and total_cbni_cents.")

    min_date = str(facts["min_date"])
    max_date = str(facts["max_date"])
    cutoff = str(facts["cap629_effective_date"])
    threshold_cents = int(facts["cbni_large_quantity_threshold_cents"])
    young_cutoff = int(facts["cbni_young_person_age_cutoff"])
    discharge_cents = int(facts["cbni_first_time_discharge_cents"])
    max_fine_cfg = int(facts["cbni_max_fine_cents"])
    max_imp_cfg = int(facts["cbni_max_imprisonment_months"])
    max_cbni = int(facts["max_cbni_amount_cents"])

    crossing_date = _req_canonical_date(arguments["crossing_date"], "crossing_date", min_date, max_date)
    crossing_mode = req_enum(arguments, "crossing_mode", CROSSING_MODES)
    total_cbni_cents = req_int(arguments, "total_cbni_cents", min_val=0, max_val=max_cbni)
    age = req_int(arguments, "traveller_age_years", default=18, min_val=0, max_val=MAX_AGE_YEARS)
    accompanied = req_bool(arguments, "accompanied_by_adult", default=False)
    officer_requested = req_bool(arguments, "customs_officer_requested_disclosure", default=True)
    declared = req_bool(arguments, "declared_or_disclosed", default=True)
    false_decl = req_bool(arguments, "made_false_declaration", default=False)
    if crossing_mode == "departure_control_point" and not officer_requested and false_decl:
        raise ValueError(
            "made_false_declaration cannot be true on departure when customs_officer_requested_disclosure is false."
        )
    first_time = req_bool(arguments, "is_first_time_cbni_breach", default=True)
    no_ml_tf = req_bool(arguments, "no_prior_ml_tf_conviction", default=True)
    suspected_crime = req_bool(arguments, "suspected_crime_or_terrorist_property", default=False)

    is_post_cutoff = crossing_date.isoformat() >= cutoff
    regime = "post_2018_cap629" if is_post_cutoff else "pre_2018_no_cap629"
    exceeds_threshold = total_cbni_cents > threshold_cents
    is_traveller = crossing_mode in ("arrival_control_point", "departure_control_point")
    is_cargo = crossing_mode in ("cargo_import", "cargo_export")
    is_transit = crossing_mode == "transit_air_no_immigration"
    is_young_person = is_traveller and age < young_cutoff

    if not is_post_cutoff:
        declaration_required = False
        channel = "pre_cap629_no_duty"
    elif is_transit:
        declaration_required = False
        channel = "exempt_airside_transit"
    elif not exceeds_threshold:
        declaration_required = False
        channel = "green_channel_no_declaration" if crossing_mode == "arrival_control_point" else "below_threshold_no_duty"
    elif crossing_mode == "arrival_control_point":
        declaration_required = True
        channel = "red_channel_written_declaration"
    elif crossing_mode == "departure_control_point":
        declaration_required = officer_requested
        channel = "upon_request_disclosure"
    else:
        declaration_required = True
        channel = "cargo_advance_declaration"

    if is_transit or not is_post_cutoff:
        responsible_party = "none"
    elif is_cargo:
        responsible_party = "importer_or_exporter"
    elif is_young_person and accompanied:
        responsible_party = "accompanying_adult"
    elif is_young_person:
        responsible_party = "young_person_self"
    else:
        responsible_party = "traveller"

    obligation_active = is_post_cutoff and not is_transit
    offence_triggered = obligation_active and (false_decl or (declaration_required and not declared))

    s13_discharge_eligible = (
        offence_triggered
        and is_traveller
        and declaration_required
        and first_time
        and no_ml_tf
        and not suspected_crime
        and not false_decl
    )
    fixed_discharge_amount_cents = discharge_cents if s13_discharge_eligible else 0
    max_fine_cents = max_fine_cfg if offence_triggered else 0
    max_imprisonment_months = max_imp_cfg if offence_triggered else 0

    notes: list[str] = []
    if not is_post_cutoff:
        notes.append(f"crossing_date precedes Cap. 629 commencement ({cutoff}); no statutory CBNI obligation applies.")
    if is_transit:
        notes.append("Air passenger transiting airside without passing immigration control is exempt from arrival declaration.")
    if is_post_cutoff and total_cbni_cents == threshold_cents:
        notes.append("Cap. 629 Schedule 4 threshold is strictly > HK$120,000; exactly HK$120,000.00 does not trigger declaration.")
    if is_young_person and accompanied and declaration_required:
        notes.append(f"Traveller under age {young_cutoff} accompanied by a knowing adult: accompanying adult must declare/disclose.")
    if offence_triggered and not s13_discharge_eligible:
        notes.append("Not eligible for Cap. 629 s. 13 HK$2,000 fixed-penalty discharge; subject to prosecution ceiling.")

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "cbni_cap629",
        "regime_applied": regime,
        "crossing_date": crossing_date.isoformat(),
        "crossing_mode": crossing_mode,
        "total_cbni_cents": total_cbni_cents,
        "threshold_cents": threshold_cents,
        "exceeds_threshold": exceeds_threshold,
        "traveller_age_years": age,
        "is_young_person": is_young_person,
        "accompanied_by_adult": accompanied,
        "customs_officer_requested_disclosure": officer_requested,
        "declaration_required": declaration_required,
        "channel_required": channel,
        "responsible_party": responsible_party,
        "declared_or_disclosed": declared,
        "made_false_declaration": false_decl,
        "offence_triggered": offence_triggered,
        "s13_discharge_eligible": s13_discharge_eligible,
        "fixed_discharge_amount_cents": fixed_discharge_amount_cents,
        "max_fine_cents": max_fine_cents,
        "max_imprisonment_months": max_imprisonment_months,
        "scope_note": (
            "Clean-room evaluation of Cap. 629 CBNI declaration/disclosure threshold (> HK$120,000), "
            "effective 2018-07-16, young-person (< 16) accompanying-adult rule, s. 13 / Sch. 5 HK$2,000 "
            "first-time traveller discharge, and HK$500,000 / 24-month prosecution ceiling."
        ),
        "notes": notes,
        "verification_tier": TIER3,
        "lean_theorems": list(CBNI_LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_trade(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    extra = set(arguments.keys()) - _TRADE_KEYS
    if extra:
        raise ValueError(f"Unexpected fields for mode trade_cap60e: {', '.join(sorted(extra))}.")
    for required in ("movement_date", "lodgement_date", "declaration_type", "goods_value_cents"):
        if required not in arguments:
            raise ValueError(f"mode trade_cap60e requires {required}.")

    min_date = str(facts["min_date"])
    max_date = str(facts["max_date"])
    cap_cutoff = str(facts["cap60e_cap_effective_date"])
    deadline_days = int(facts["cap60e_deadline_days"])
    food_flat_cents = int(facts["cap60e_food_flat_charge_cents"])
    base_limit_cents = int(facts["cap60e_base_tier_limit_cents"])
    base_charge_mills = int(facts["cap60e_base_tier_charge_mills"])
    extra_step_cents = int(facts["cap60e_extra_step_cents"])
    extra_step_mills = int(facts["cap60e_extra_step_charge_mills"])
    rounding_mills = int(facts["cap60e_rounding_unit_mills"])
    ad_val_cap_cents = int(facts["cap60e_ad_valorem_cap_cents"])
    late_val_thresh = int(facts["cap60e_late_value_threshold_cents"])
    late_t1_low = int(facts["cap60e_late_tier1_low_cents"])
    late_t1_high = int(facts["cap60e_late_tier1_high_cents"])
    late_t2_low = int(facts["cap60e_late_tier2_low_cents"])
    late_t2_high = int(facts["cap60e_late_tier2_high_cents"])
    late_t3_low = int(facts["cap60e_late_tier3_low_cents"])
    late_t3_high = int(facts["cap60e_late_tier3_high_cents"])
    levy_step_cents = int(facts["cap318_clothing_levy_step_cents"])
    levy_per_step_cents = int(facts["cap318_clothing_levy_per_step_cents"])
    max_goods_val = int(facts["max_goods_value_cents"])
    max_list_len = int(facts["max_list_dates"])

    movement_date = _req_canonical_date(arguments["movement_date"], "movement_date", min_date, max_date)
    lodgement_date = _req_canonical_date(arguments["lodgement_date"], "lodgement_date", min_date, max_date)
    if lodgement_date < movement_date:
        raise ValueError("lodgement_date cannot precede movement_date.")
    decl_type = req_enum(arguments, "declaration_type", DECLARATION_TYPES)
    goods_value_cents = req_int(arguments, "goods_value_cents", min_val=0, max_val=max_goods_val)
    holidays = _req_date_list(arguments, "holidays", max_list_len, min_date, max_date)
    severe_weather = _req_date_list(arguments, "severe_weather_days", max_list_len, min_date, max_date)

    cap_in_force = movement_date.isoformat() >= cap_cutoff
    pre_2012_schedule = movement_date.isoformat() < CAP60E_2012_CUTOFF
    charge_regime = "post_2018_capped_200" if cap_in_force else "pre_2018_uncapped"

    if goods_value_cents == 0:
        uncapped_charge_cents = 0
        trade_charge_cents = 0
        cap_applied = False
        clothing_levy_cents = 0
    elif decl_type == "food_import":
        uncapped_charge_cents = food_flat_cents
        trade_charge_cents = food_flat_cents
        cap_applied = False
        clothing_levy_cents = 0
    else:
        if goods_value_cents <= base_limit_cents:
            raw_mills = base_charge_mills
        else:
            excess_cents = goods_value_cents - base_limit_cents
            extra_units = (excess_cents + extra_step_cents - 1) // extra_step_cents
            raw_mills = base_charge_mills + extra_units * extra_step_mills
        rounded_units = (raw_mills + rounding_mills - 1) // rounding_mills
        uncapped_charge_cents = rounded_units * (rounding_mills // 10)
        if cap_in_force and uncapped_charge_cents > ad_val_cap_cents:
            trade_charge_cents = ad_val_cap_cents
            cap_applied = True
        else:
            trade_charge_cents = uncapped_charge_cents
            cap_applied = False
        if decl_type == "domestic_export_clothing_footwear":
            levy_units = (goods_value_cents + levy_step_cents - 1) // levy_step_cents
            clothing_levy_cents = levy_units * levy_per_step_cents
        else:
            clothing_levy_cents = 0

    raw_deadline = movement_date + timedelta(days=deadline_days)
    effective_deadline, rollover_days = _rollover_deadline(raw_deadline, holidays, severe_weather)
    raw_one_month_14d = _add_months(movement_date, 1) + timedelta(days=deadline_days)
    raw_two_months_14d = _add_months(movement_date, 2) + timedelta(days=deadline_days)
    one_month_14d, _ = _rollover_deadline(raw_one_month_14d, holidays, severe_weather)
    two_months_14d, _ = _rollover_deadline(raw_two_months_14d, holidays, severe_weather)
    is_on_time = lodgement_date <= effective_deadline
    days_late = 0 if is_on_time else (lodgement_date - effective_deadline).days
    high_value_penalty_band = goods_value_cents > late_val_thresh

    if is_on_time:
        late_tier = "on_time"
        late_penalty_cents = 0
    elif lodgement_date <= one_month_14d:
        late_tier = "within_1m_14d"
        late_penalty_cents = late_t1_high if high_value_penalty_band else late_t1_low
    elif lodgement_date <= two_months_14d:
        late_tier = "within_2m_14d"
        late_penalty_cents = late_t2_high if high_value_penalty_band else late_t2_low
    else:
        late_tier = "over_2m_14d"
        late_penalty_cents = late_t3_high if high_value_penalty_band else late_t3_low

    total_payable_cents = trade_charge_cents + clothing_levy_cents + late_penalty_cents

    notes: list[str] = []
    if pre_2012_schedule:
        notes.append(
            f"movement_date precedes {CAP60E_2012_CUTOFF} (L.N. 92 of 2012 charge halving); "
            "post-2012-08-01 schedule applied at tier1_official_vectors."
        )
    if rollover_days > 0:
        notes.append(
            f"Cap. 1 s. 71(1)(b) extended the 14-day deadline by {rollover_days} day(s) "
            f"from {raw_deadline.isoformat()} to {effective_deadline.isoformat()}."
        )
    if cap_applied:
        notes.append(f"Cap. 60E reg. 8(1AA) (eff. {cap_cutoff}) capped the declaration charge at HK$200.00.")
    if clothing_levy_cents > 0:
        notes.append("Cap. 318 Clothing Industry Training Levy (HK$0.30 per HK$1,000 or part) is uncapped and separate.")
    if not is_on_time and goods_value_cents == late_val_thresh:
        notes.append("Cap. 60E reg. 7(2) doubles late penalties strictly above HK$20,000; exact HK$20,000.00 uses base tier.")

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "trade_cap60e",
        "charge_regime": charge_regime,
        "movement_date": movement_date.isoformat(),
        "lodgement_date": lodgement_date.isoformat(),
        "declaration_type": decl_type,
        "goods_value_cents": goods_value_cents,
        "raw_deadline": raw_deadline.isoformat(),
        "effective_deadline": effective_deadline.isoformat(),
        "rollover_days": rollover_days,
        "one_month_14d_boundary": one_month_14d.isoformat(),
        "two_months_14d_boundary": two_months_14d.isoformat(),
        "is_on_time": is_on_time,
        "days_late_past_effective_deadline": days_late,
        "high_value_penalty_band": high_value_penalty_band,
        "late_penalty_tier": late_tier,
        "uncapped_trade_charge_cents": uncapped_charge_cents,
        "trade_declaration_charge_cents": trade_charge_cents,
        "cap_200_applied": cap_applied,
        "clothing_levy_cents": clothing_levy_cents,
        "late_penalty_cents": late_penalty_cents,
        "total_payable_cents": total_payable_cents,
        "scope_note": (
            "Clean-room evaluation of Cap. 60E regs. 4-5 14-day deadline (with Cap. 1 s. 71(1)(b) rollover), "
            "reg. 8 ad valorem charge (HK$0.20 + HK$0.125/HK$1,000 rounded up to HK$0.10; HK$200 cap eff. "
            "2018-08-01; Form 1A food flat HK$0.20), Cap. 318 clothing levy, and reg. 7(2) late penalty ladder. "
            "Excludes electronic service-provider fees and reg. 10 short-payment assessments."
        ),
        "notes": notes,
        "verification_tier": TIER1 if pre_2012_schedule else TIER3,
        "lean_theorems": list(TRADE_LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_cbni_trade_declaration_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    extra = set(arguments.keys()) - _ALL_KEYS
    if extra:
        raise ValueError(f"Unknown arguments: {', '.join(sorted(extra))}.")
    if any(v is None for v in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    mode = req_enum(arguments, "mode", MODES)
    facts = load_fact_json(FACT_FILE)
    if mode == "cbni_cap629":
        return _eval_cbni(arguments, facts)
    return _eval_trade(arguments, facts)


HANDLERS = {TOOL: handle_hk_cbni_trade_declaration_eval}
