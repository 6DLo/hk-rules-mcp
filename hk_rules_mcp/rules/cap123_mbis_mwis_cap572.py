"""Building and window inspection notices (Cap. 123 Part 2A) and fire safety directions for older buildings (Cap. 572)."""

from __future__ import annotations

from calendar import isleap, monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
TOOL = "hk_building_safety_eval"
FACT_FILE = "facts/cap123_mbis_mwis_cap572.json"
STATUTORY_CUTOFFS = {"cap572_2024_amendment_penalties": "2024-12-13"}

INSPECTION_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap123.BuildingSafety.cap123_exempt_blocks_both_notices",
    "HKRules.Rules.Cap123.BuildingSafety.cap123_three_storey_domestic_exempt_not_composite",
    "HKRules.Rules.Cap123.BuildingSafety.cap123_notice_possible_from_floor",
    "HKRules.Rules.Cap123.BuildingSafety.cap123_complied_notice_extends_possible_from",
    "HKRules.Rules.Cap123.BuildingSafety.cap123_inspection_tier_stepdown_honesty",
)
NOTICE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap123.BuildingSafety.cap123_add_months_valid_and_clamped",
    "HKRules.Rules.Cap123.BuildingSafety.cap123_notice_total_fine_conservation_and_mono",
    "HKRules.Rules.Cap123.BuildingSafety.cap123_window_fixed_penalty_iff",
    "HKRules.Rules.Cap123.BuildingSafety.cap123_notice_time_limits_monotone",
    "HKRules.Rules.Cap123.BuildingSafety.cap123_notice_tier_stepdown_honesty",
)
FIRE_SAFETY_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap123.BuildingSafety.cap572_exclusions_out_of_scope",
    "HKRules.Rules.Cap123.BuildingSafety.cap572_cutoff_plans_or_built_in_scope",
    "HKRules.Rules.Cap123.BuildingSafety.cap572_cutoff_after_1987_03_01",
    "HKRules.Rules.Cap123.BuildingSafety.cap572_fire_penalty_regime_routing",
    "HKRules.Rules.Cap123.BuildingSafety.cap572_fire_total_fine_decomposition_and_order",
    "HKRules.Rules.Cap123.BuildingSafety.cap572_fire_tier_stepdown_honesty",
)
_MODE_LEAN_THEOREMS: dict[str, tuple[str, ...]] = {
    "inspection": INSPECTION_LEAN_THEOREMS,
    "notice": NOTICE_LEAN_THEOREMS,
    "fire_safety": FIRE_SAFETY_LEAN_THEOREMS,
}

LAST_DATE = "2099-12-31"
MAX_STOREYS = 200
MAX_DAYS = 36500  # About 100 years. Failures must also end by LAST_DATE.
MODES = ("inspection", "notice", "fire_safety")
USES = ("domestic", "composite", "non_domestic")
NOTICES = ("building_common_parts", "building_individual_premises", "window_individual_premises", "window_common_parts")
BREACHES = ("direction", "compliance_order")
EXEMPTIONS = {
    "nt_certificate_of_exemption": "Cap. 121 s. 7(1)(a): a certificate of exemption covers the building.",
    "government": "Cap. 123 s. 41(1)(a): the building belongs to the Government.",
    "housing_authority_unsold": "Cap. 283 s. 18(2) and Cap. 123 s. 41(1)(aa): a Housing Authority building, no part sold.",
    "hong_kong_garrison": "Cap. 123 s. 41(1)(b): the land is vested on behalf of the Hong Kong Garrison.",
}
SCHEMES = {"building": ("MBIS", "30B", "12"), "window": ("MWIS", "30C", "10")}

_DAY = {"type": "string", "format": "date"}
_USE = {
    "type": "string", "enum": list(USES),
    "description": "What the building was constructed or is intended to be used for. composite: partly domestic and "
                   "partly not, such as flats above a shop. In fire_safety mode, count a hotel, guesthouse, home for elderly "
                   "persons or persons with disabilities, child care centre or nursery as non-domestic.",
}

_FIELDS: dict[str, dict[str, Any]] = {
    "inspection": {
        "assessment_date": {**_DAY, "description": "The date to test, from 2012-06-30."},
        "building_use": _USE,
        "storeys": {"type": "integer", "minimum": 1, "maximum": MAX_STOREYS, "description": "Height of the building in storeys."},
        "completed_date": {
            **_DAY,
            "description": "The date the occupation permit was issued. If none was, the best evidence of when it was completed.",
        },
        "has_occupation_permit": {"type": "boolean", "description": "completed_date is the date of an occupation permit."},
        "exemption": {
            "type": "string", "enum": list(EXEMPTIONS),
            "description": "Only if one applies. A New Territories location is not enough: the building needs a certificate of "
                           "exemption, and it does not count if the building is larger than Cap. 121 allows: at most 3 storeys, "
                           "with limits on height and area, and less for farm buildings (s. 7(2)). housing_authority_unsold does not "
                           "cover estates or courts where any flat has been sold.",
        },
        "last_building_notice_date": {
            **_DAY, "description": "Only if there was one: date of the last MBIS notice for the same part of the building.",
        },
        "last_building_notice_complied": {
            "type": "boolean", "description": "Required with last_building_notice_date: that notice has been complied with.",
        },
        "last_window_notice_date": {
            **_DAY, "description": "Only if there was one: date of the last MWIS notice for the same window.",
        },
        "last_window_notice_complied": {
            "type": "boolean", "description": "Required with last_window_notice_date: that notice has been complied with.",
        },
    },
    "notice": {
        "notice_kind": {
            "type": "string", "enum": list(NOTICES),
            "description": "building: an MBIS notice. window: an MWIS notice. individual_premises: for one owner's own part, "
                           "such as a balcony or an external wall that is not common.",
        },
        "notice_date": {**_DAY, "description": "The date of the notice, from 2012-06-30."},
        "offence_days": {
            "type": "integer", "minimum": 0, "maximum": MAX_DAYS,
            "description": "Only to find the highest total fine, and with offence_start_date: days the offence is proved to have "
                           "continued.",
        },
        "offence_start_date": {
            **_DAY, "description": "With offence_days: the day after the time limit in the notice ended.",
        },
        "penalty_notice_date": {
            **_DAY, "description": "Only for a window notice, if a HK$1,500 penalty notice was served: the date of the penalty notice.",
        },
    },
    "fire_safety": {
        "building_use": _USE,
        "domestic_storeys": {
            "type": "integer", "minimum": 0, "maximum": MAX_STOREYS,
            "description": "Required for a domestic building, and only then: storeys used principally for domestic purposes.",
        },
        "non_domestic_part_all_industrial": {
            "type": "boolean",
            "description": "Required for a composite building, and only then: the non-domestic part is wholly a factory, industrial "
                           "undertaking, godown, warehouse or bulk storage.",
        },
        "built_under_cap121": {
            "type": "boolean",
            "description": "Constructed in accordance with Cap. 121, as New Territories exempted houses are.",
        },
        "plans_first_submitted_date": {
            **_DAY, "description": "When plans of the building works were first submitted to the Building Authority for approval.",
        },
        "constructed_date": {
            **_DAY, "description": "When the building was constructed. Needed unless plans were submitted by 1987-03-01.",
        },
        "breach": {
            "type": "string", "enum": list(BREACHES),
            "description": "Only to find the highest fine: what was not complied with. Requires failure_start_date and failure_days.",
        },
        "failure_start_date": {
            **_DAY, "description": "With breach: the day after the period in the direction or order ended, from 2007-07-01.",
        },
        "failure_days": {
            "type": "integer", "minimum": 1, "maximum": MAX_DAYS,
            "description": "With breach: days, or parts of a day, of failure, counting failure_start_date.",
        },
    },
}
_REQUIRED = {
    "inspection": ["assessment_date", "building_use", "storeys", "completed_date", "has_occupation_permit"],
    "notice": ["notice_kind", "notice_date"],
    "fire_safety": ["building_use", "built_under_cap121"],
}

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong building safety: whether a building can be given a mandatory building (MBIS, 30 years) or window "
                   "(MWIS, 10 years) inspection notice under Cap. 123 and from when (inspection), the usual time limits and "
                   "penalties once a notice is served (notice), and whether Cap. 572 fire safety directions can apply to a "
                   "pre-March 1987 building (fire_safety). Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES)
                               + " Fields of another mode are rejected.",
            },
            **{key: schema for fields in _FIELDS.values() for key, schema in fields.items()},
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]

_Result = tuple[dict[str, Any], list[str], "date | None"]


def _date(args: dict[str, Any], field: str, first: str | None = None) -> date:
    raw = args[field]
    day = req_iso_date(raw, field)
    if day.isoformat() != raw or raw > LAST_DATE:
        raise ValueError(f"{field} must use YYYY-MM-DD and be no later than {LAST_DATE}.")
    if first and raw < first:
        raise ValueError(f"{field} must be on or after {first}.")
    return day


def _add_years(day: date, years: int, leap_day: tuple[int, int]) -> date:
    """The same date `years` later. `leap_day` stands in for 29 February in a year without one."""
    month, number = day.month, day.day
    if (month, number) == (2, 29) and not isleap(day.year + years):
        month, number = leap_day
    return date(day.year + years, month, number)


def _add_months(day: date, months: int) -> date:
    """The same day of the month `months` later, or the last day of a shorter month."""
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def _scheme(args: dict[str, Any], facts: dict[str, Any], kind: str, today: date, exempt: str | None) -> dict[str, Any]:
    rule = facts[f"{kind}_inspection"]
    name, section, subsection = SCHEMES[kind]
    old_enough_on = _add_years(_date(args, "completed_date"), rule["min_age_years"], leap_day=(3, 1))
    day_key, complied_key = f"last_{kind}_notice_date", f"last_{kind}_notice_complied"
    if (day_key in args) != (complied_key in args):
        raise ValueError(f"Supply {day_key} and {complied_key} together.")
    # No notice could be served before the scheme began, however old the building was by then.
    possible_from, previous = max(old_enough_on, date.fromisoformat(facts["schemes_in_full_operation_from"])), "none"
    if day_key in args:
        last = _date(args, day_key, facts["schemes_in_full_operation_from"])
        if last > today:
            raise ValueError(f"{day_key} is after assessment_date.")
        if exempt:
            raise ValueError(f"{day_key} does not fit a building outside Part 2A. Check the exemption, use and storeys.")
        if args["has_occupation_permit"] and last < old_enough_on:
            raise ValueError(f"{day_key} is before the building was {rule['min_age_years']} years old.")
        previous = "complied" if req_bool(args, complied_key, default=False) else "outstanding"
        if previous == "complied":
            # The 10 or 5 years must have expired, so the first possible date is the day after.
            possible_from = max(possible_from, _add_years(last, rule["cycle_years"], leap_day=(2, 28)) + timedelta(days=1))
    return {
        "scheme": name,
        "section": f"{section}({subsection})" if previous == "complied" else f"{section}(1)",
        "minimum_age_years": rule["min_age_years"],
        "reaches_minimum_age_on": old_enough_on.isoformat(),
        "old_enough": today >= old_enough_on,
        "previous_notice": previous,
        "notice_possible": not exempt and today >= possible_from,
        "notice_possible_from": None if exempt else possible_from.isoformat(),
    }


def _inspection(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    today = _date(args, "assessment_date", facts["schemes_in_full_operation_from"])
    use = req_enum(args, "building_use", USES)
    storeys = req_int(args, "storeys", min_val=1, max_val=MAX_STOREYS)
    completed = _date(args, "completed_date")
    permit = req_bool(args, "has_occupation_permit", default=False)
    if completed > today:
        raise ValueError("completed_date is after assessment_date.")
    low = storeys <= facts["exempt_domestic_max_storeys"]
    exempt = None
    if "exemption" in args:
        exemption = req_enum(args, "exemption", tuple(EXEMPTIONS))
        if exemption == "nt_certificate_of_exemption" and storeys > facts["certificate_of_exemption_max_storeys"]:
            raise ValueError("A certificate of exemption does not count for a building of more than 3 storeys (Cap. 121 s. 7(2) "
                             "and Sch.). Omit exemption.")
        exempt = EXEMPTIONS[exemption]
    elif use == "domestic" and low:
        exempt = "Cap. 123 s. 30A: a domestic building not exceeding 3 storeys."
    notes = []
    if not exempt:
        if not permit:
            notes.append("Without an occupation permit, the Building Authority decides the age on the evidence it has "
                         "(ss. 30B(2)(b) and 30C(2)(b)). The dates here rest on completed_date.")
        if (completed.month, completed.day) == (2, 29):
            notes.append("A building completed on 29 February is taken to gain a year on 1 March in other years. The Ordinance does "
                         "not say.")
    return {
        "rule_id": "cap123.inspection_notice",
        "section": "30A, 30B and 30C",
        "assessment_date": today.isoformat(),
        "exempt": exempt is not None,
        "exempt_reason": exempt,
        **({"no_exemption_note": "s. 30A leaves out only a domestic building of up to 3 storeys. One that is partly domestic and "
                                 "partly non-domestic is a composite building (s. 2(1)), so its height does not exempt it."}
           if use == "composite" and low and not exempt else {}),
        "building_inspection": _scheme(args, facts, "building", today, exempt),
        "window_inspection": _scheme(args, facts, "window", today, exempt),
        "duty_note": "Age alone creates no duty. An owner must arrange an inspection only after the Building Authority serves a "
                     "notice, and it selects which buildings get one.",
        "previous_notice_note": "The 10-year and 5-year gaps run from the date of the earlier notice, for the same part or the same "
                                "window, and only once that notice has been complied with. An outstanding notice must still be "
                                "complied with.",
        "scope_note": "Not covered: notices about signboards (s. 30B(6)), and other orders under Cap. 123, such as those for "
                      "dangerous or defective buildings.",
    }, notes, None


def _notice(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    kind = req_enum(args, "notice_kind", NOTICES)
    family = kind.split("_")[0]
    day = _date(args, "notice_date", facts["schemes_in_full_operation_from"])
    penalty = facts["notice_penalties"][family]
    window = family == "window"
    result: dict[str, Any] = {
        "rule_id": f"cap123.{family}_notice",
        "section": "30C, 40(1BD)-(1BF) and Sch. 7" if window else "30B and 40(1BC)",
        "notice_kind": kind,
        "notice_date": day.isoformat(),
        "usual_time_limits": {
            step: {"months": months, "last_date": _add_months(day, months).isoformat()}
            for step, months in facts["time_limit_months"][kind].items()
        },
        "who_inspects": "qualified person" if window else "registered inspector",
        **penalty,
        "time_limit_note": "The Buildings Department's usual time limits, not figures in the Ordinance. The dates in the notice "
                           "itself always prevail. Repair is needed only if the inspection finds it necessary. The Department may "
                           "allow more time on a written application. Dates are not moved for holidays.",
        "penalty_note": "Current maximums on conviction for failing to comply without reasonable excuse. The law at the time of "
                        "the offence applies, and the Government proposed higher fines in December 2024. The daily fine is for "
                        "each day the offence is proved to have continued.",
        "default_works_note": "If the notice is not complied with, the Building Authority may do the inspection and repair itself "
                              f"and recover the cost (s. {'30C(8) and (9)' if window else '30B(10) and (11)'}), with a surcharge "
                              "of up to 20% (s. 33(1)). An owner whom the owners' corporation has told of a notice for the common "
                              "parts must not refuse to share the cost without reasonable excuse (ss. 39B(1A) and 40(4C)).",
        "scope_note": "Not covered: notices about signboards (s. 30B(6)).",
    }
    governing = day
    if ("offence_days" in args) != ("offence_start_date" in args):
        raise ValueError("Supply offence_days and offence_start_date together.")
    if "offence_days" in args:
        days = req_int(args, "offence_days", max_val=MAX_DAYS)
        start = _date(args, "offence_start_date")
        if start <= day:
            raise ValueError("offence_start_date must be after notice_date.")
        governing = start + timedelta(days=max(days, 1) - 1)
        if governing.isoformat() > LAST_DATE:
            raise ValueError(f"The offence must end by {LAST_DATE}.")
        result["max_total_fine_cents"] = penalty["max_fine_cents"] + days * penalty["max_daily_fine_cents"]
    if window:
        result["fixed_penalty_cents"] = facts["window_fixed_penalty_cents"]
        result["fixed_penalty_note"] = (
            "A penalty notice must be served before any prosecution (s. 40(1BE)). Paying it does not end the duty to comply: a "
            "further penalty notice or a prosecution can follow.")
    if "penalty_notice_date" in args:
        if not window:
            raise ValueError("penalty_notice_date applies only to a window notice.")
        served = _date(args, "penalty_notice_date")
        if served <= day:
            raise ValueError("penalty_notice_date must be after notice_date.")
        governing = max(governing, served)
        result["fixed_penalty_pay_or_dispute_by"] = (served + timedelta(days=facts["window_fixed_penalty_days"])).isoformat()
        result["fixed_penalty_date_note"] = (
            "21 days, not counting the date of the penalty notice. If the last day is a public holiday, gale or black rainstorm "
            "warning day, it moves to the next day that is not (Cap. 1 s. 71). This date is before any such move.")
    notes = []
    if day.isoformat() < facts["time_limits_checked_from"]:
        notes.append("The usual time limits are those published now. Notices dated before 1 June 2024 may have had others.")
    return result, notes, governing


def _in_fire_scope(args: dict[str, Any], facts: dict[str, Any], use: str) -> tuple[bool | None, str]:
    """Whether Cap. 572 applies, or None if the date of the plans is needed to tell."""
    plans = _date(args, "plans_first_submitted_date") if "plans_first_submitted_date" in args else None
    built = _date(args, "constructed_date") if "constructed_date" in args else None
    cap121 = req_bool(args, "built_under_cap121", default=False)
    # Every field is checked first, even if the answer does not turn on it.
    storeys = req_int(args, "domestic_storeys", max_val=MAX_STOREYS) if use == "domestic" else None
    all_industrial = use == "composite" and req_bool(args, "non_domestic_part_all_industrial", default=False)
    if use == "non_domestic":
        return False, "Cap. 572 covers only composite and domestic buildings (s. 4)."
    if cap121:
        return False, "The building was constructed in accordance with Cap. 121 (s. 4)."
    if storeys is not None and storeys <= facts["exempt_domestic_max_storeys"]:
        return False, "A domestic building needs more than 3 storeys used principally for domestic purposes (s. 3(1))."
    if all_industrial:
        return False, "The non-domestic part is wholly industrial or storage (s. 3(1), composite building)."
    cutoff = date.fromisoformat(facts["fire_safety_cutoff"])
    if plans and plans <= cutoff:
        return True, "Plans were first submitted on or before 1 March 1987 (s. 3(1), paragraph (a))."
    if built is None:
        raise ValueError("constructed_date is required unless plans were first submitted on or before 1987-03-01.")
    if built <= cutoff:
        return True, "Constructed on or before 1 March 1987, with no plans submitted by then (s. 3(1), paragraph (b))."
    if plans is None:
        return None, ("Constructed after 1 March 1987. Supply plans_first_submitted_date: plans submitted by then bring it in. "
                      "If no plans were submitted by then, the building is out of scope.")
    return False, "Plans were first submitted, and the building was constructed, after 1 March 1987 (s. 3(1))."


def _fire_safety(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    use = req_enum(args, "building_use", USES)
    for field, needed_for in (("domestic_storeys", "domestic"), ("non_domestic_part_all_industrial", "composite")):
        if (field in args) != (use == needed_for):
            raise ValueError(f"Supply {field} for a {needed_for} building, and only then.")
    applies, reason = _in_fire_scope(args, facts, use)
    result: dict[str, Any] = {
        "rule_id": "cap572.fire_safety_scope",
        "section": "3, 4, 5 and 6",
        "status": {True: "in_scope", False: "out_of_scope", None: "plans_date_needed"}[applies],
        "directions_possible": applies,
        "reason": reason,
        "requirements": [] if not applies else [
            *([{"part": "non_domestic", "who": "owner", "schedule": "1"}, {"part": "non_domestic", "who": "occupier", "schedule": "3"}]
              if use == "composite" else []),
            {"part": "domestic", "who": "owner", "schedule": "2"},
        ],
        "duty_note": "Being in scope creates no duty by itself. The Director of Buildings or the Director of Fire Services must first "
                     "serve a fire safety direction, which sets a reasonable period to comply (s. 5(4)).",
        "scope_note": "Commercial buildings can fall under Cap. 502 instead, which is not covered here. Housing Authority buildings "
                      "are covered by Cap. 572. It does not say that it binds the Government, so it may not apply to a building "
                      "that the Government owns (Cap. 1 s. 66(1)).",
    }
    if len({"breach", "failure_start_date", "failure_days"} & args.keys()) not in (0, 3):
        raise ValueError("Supply breach, failure_start_date and failure_days together.")
    if "breach" not in args:
        return result, [], None
    if not applies:
        raise ValueError("breach applies only to a building within Cap. 572.")
    breach = req_enum(args, "breach", BREACHES)
    start = _date(args, "failure_start_date", facts["fire_safety_in_operation_from"])
    days = req_int(args, "failure_days", min_val=1, max_val=MAX_DAYS)
    last = start + timedelta(days=days - 1)
    if last.isoformat() > LAST_DATE:
        raise ValueError(f"The failure must end by {LAST_DATE}.")
    (_, old_fine, old_daily), (changed, new_fine, new_daily) = facts["fire_safety_penalties"][breach]
    change = date.fromisoformat(changed)
    old_days = min(days, max(0, (change - start).days))
    result.update({
        "breach": breach,
        "last_day_of_failure": last.isoformat(),
        "max_fine_cents": old_fine if old_days else new_fine,
        "max_daily_fine_cents": new_daily if last >= change else old_daily,
        "max_total_fine_cents": (old_fine if old_days else new_fine) + old_days * old_daily + (days - old_days) * new_daily,
        "penalty_note": "Maximums on conviction (s. 5(8), or s. 6(8) for a compliance order). s. 5(8) allows a reasonable excuse. The "
                        "court can also bar occupation of the building (s. 7).",
    })
    notes = []
    if 0 < old_days < days:
        notes.append("The failure began before the higher fines of 13 December 2024. The total uses the old fine and old daily fine up to "
                     "then and the new daily fine from that day. The amendment has no transitional rule for this.")
    return result, notes, last


_EVALUATORS = {"inspection": _inspection, "notice": _notice, "fire_safety": _fire_safety}


def handle_hk_building_safety_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, notes, governing = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE))
    is_tier3 = not notes
    receipt = {
        "ok": True, "mode": mode,
        "verification_tier": "tier3_lean4_proved" if is_tier3 else "tier1_official_vectors",
        "lean_theorems": list(_MODE_LEAN_THEOREMS[mode]) if is_tier3 else [],
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if governing is None:
        return receipt
    guarded = apply_schedule_coverage_guard(
        receipt, fact_file=FACT_FILE, governing_date=governing.isoformat(), schedule_label="time limits and penalties",
    )
    if not guarded["schedule_coverage_complete"]:
        guarded["lean_theorems"] = []
    return guarded


HANDLERS = {TOOL: handle_hk_building_safety_eval}
