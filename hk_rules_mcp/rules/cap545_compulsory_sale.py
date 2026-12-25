"""Cap. 545: the share of a lot needed to apply for its compulsory sale for redevelopment, and the time limits after an order."""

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
TOOL = "hk_compulsory_sale_eval"
FACT_FILE = "facts/cap545_compulsory_sale.json"
STATUTORY_CUTOFFS = {"cap545a_lower_percentage": "2010-04-01", "cap545_2024_amendment": "2024-12-06"}

APPLICATION_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap545.CompulsorySale.cap545_regime_cutoff_order",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_lot_percent_bounds",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_designated_area_le_elsewhere",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_pre_amendment_plan_irrelevant",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_more_shares_needed_exact",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_lot_enough_monotone",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_large_unit_uses_total_not_base",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_average_bounds_and_met_implies_le",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_average_met_monotone_owned",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_single_lot_met_iff",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_application_result_invariants",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_application_tier_stepdown_honesty",
)
AFTER_ORDER_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap545.CompulsorySale.cap545_redevelopment_years_exact",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_sale_in_time_partition",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_sale_late_suppresses_post_sale_dates",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_owner_occupier_can_stay_iff",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_notify_dates_equal_14_days",
    "HKRules.Rules.Cap545.CompulsorySale.cap545_after_order_tier_stepdown_honesty",
)
_MODE_LEAN_THEOREMS: dict[str, tuple[str, ...]] = {
    "application": APPLICATION_LEAN_THEOREMS,
    "after_order": AFTER_ORDER_LEAN_THEOREMS,
}

LAST_DATE = "2090-12-31"
MAX_LOTS = 16
MAX_PAIRS = MAX_LOTS * (MAX_LOTS - 1) // 2
MAX_BUILDINGS = 20
MAX_SHARES = 10**9
MAX_AREA = 10**10
MODES = ("application", "after_order")
PLANS = ("none", "S/H3/34", "S/H5/31", "S/K2/24", "S/K3/36", "S/K5/39", "S/K10/30", "S/TW/35")
INDUSTRIAL = ("not_industrial", "in_industrial_zone", "outside_industrial_zone")
ROUTES = {
    "single_lot": "3(1)", "majority_owned_lots": "3(2)(a)", "staircase_connected_lots": "3(2)(b)", "adjoining_lots": "3(2)(c)",
    "mixed_lots": "3(2)(d)", "additional_lots": "3(2A)",
}

SPECIAL = {
    "every_unit_over_10_percent": "a lot where every unit has more than 10% of the shares, irrespective of building age",
    "industrial_outside_industrial_zone": "an industrial lot outside an industrial zone aged 30 or more",
}

_DAY = {"type": "string", "format": "date"}
_SHARES = {"type": "integer", "minimum": 0, "maximum": MAX_SHARES}
_LOT: dict[str, dict[str, Any]] = {
    "owned_shares": {
        **_SHARES,
        "description": "Undivided shares the applicants own together, not as mortgagee. Count shares, not flats, and leave out shares "
                       "that belong only to common parts.",
    },
    "total_shares": {**_SHARES, "minimum": 1, "description": "All undivided shares in the lot, including any for common parts."},
    "common_part_shares": {**_SHARES, "description": "Undivided shares that belong only to common parts. 0 if none."},
    "smallest_unit_shares": {
        **_SHARES, "minimum": 1,
        "description": "Shares of the unit with the fewest. Treat a unit divided since 1 April 2010 as one unit, and units merged since "
                       "6 December 2024 as separate, if common areas and liabilities did not change.",
    },
    "occupation_permit_dates": {
        "type": "array", "maxItems": MAX_BUILDINGS, "items": _DAY,
        "description": "Date of the occupation permit of each building on the lot. From 6 December 2024 a temporary permit does not "
                       "count.",
    },
    "every_building_has_permit": {
        "type": "boolean",
        "description": "occupation_permit_dates covers every building on the lot. False if any building never had a permit, or if no "
                       "building stands there now.",
    },
    "designated_area_plan": {
        "type": "string", "enum": list(PLANS),
        "description": "The Outline Zoning Plan in the Schedule to Cap. 545A that covers the lot: S/H3/34 Sai Ying Pun and Sheung Wan, "
                       "S/H5/31 Wan Chai, S/K2/24 Yau Ma Tei, S/K3/36 Mong Kok, S/K5/39 Cheung Sha Wan (including Sham Shui Po), S/K10/30 "
                       "Ma Tau Kok (including Kowloon City and To Kwa Wan), S/TW/35 Tsuen Wan. Check the plan, not the name of the "
                       "district. These numbers still apply after a plan is replaced. none for anywhere else. No effect before 6 December "
                       "2024.",
    },
    "industrial_building": {
        "type": "string", "enum": list(INDUSTRIAL),
        "description": "Whether every building on the lot is industrial (approved for use as a godown or for manufacturing, in whole or "
                       "part), and if so its zoning. Business, Commercial and Comprehensive Development Area zones are outside.",
    },
    "area_sqm_x100": {
        "type": "integer", "minimum": 1, "maximum": MAX_AREA,
        "description": "Site area in hundredths of a square metre: 200 m2 is 20000. Used to average adjoining lots. Leave out if the "
                       "documents in s. 3(2C) cannot show it.",
    },
    "staircase_set": {
        "type": "integer", "minimum": 1, "maximum": MAX_LOTS,
        "description": "Only for lots whose buildings share a common staircase: the same number for each lot in the set. Enter lots under "
                       "one building as one lot.",
    },
}
_LOT_OPTIONAL = {"area_sqm_x100", "staircase_set"}

_FIELDS: dict[str, dict[str, Any]] = {
    "application": {
        "application_date": {**_DAY, "description": "The date of the application to the Lands Tribunal, from 1999-06-07."},
        "lots": {
            "type": "array", "minItems": 1, "maxItems": MAX_LOTS,
            "description": "Every lot the application would cover. They are numbered from 1 in this order.",
            "items": {
                "type": "object", "properties": _LOT, "required": [key for key in _LOT if key not in _LOT_OPTIONAL],
                "additionalProperties": False,
            },
        },
        "adjoining_lots": {
            "type": "array", "maxItems": MAX_PAIRS,
            "items": {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": MAX_LOTS}, "minItems": 2, "maxItems": 2},
            "description": "Pairs of lot numbers that share a boundary line, such as [[1, 2], [2, 3]]. Include lots that also share a "
                           "staircase. Lots with a street or Government land between them do not adjoin. No effect before 6 December 2024.",
        },
    },
    "after_order": {
        "order_date": {**_DAY, "description": "The date the Tribunal made the order for sale, from 1999-06-07."},
        "lots_in_order": {"type": "integer", "minimum": 1, "maximum": 1000, "description": "How many lots the order covers."},
        "owner_date": {
            **_DAY, "description": "Once the sale is completed: the date the purchaser became the owner. Not the date of the auction.",
        },
        "occupied_since": {
            **_DAY, "description": "Only for a minority owner who lives in or uses the property and wants to stay on: since when.",
        },
        "occupation_notice_date": {
            **_DAY, "description": "Required with occupied_since: when that owner filed the notice of occupation (Form 35A).",
        },
    },
}
_REQUIRED = {"application": ["application_date", "lots"], "after_order": ["order_date", "lots_in_order"]}

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong compulsory sale for redevelopment (Cap. 545): whether the undivided shares owned in one or more lots are "
                   "enough to apply to the Lands Tribunal, by building age, designated area and industrial zoning, with averaging for "
                   "lots that share a staircase or adjoin (application), and the time limits for the sale, the redevelopment and "
                   "occupiers after an order (after_order).",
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

_Lot = dict[str, Any]


def _date(raw: Any, field: str, first: str | None = None) -> date:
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


def _aged(permit: date, years: int, day: date) -> bool:
    """The permit was issued at least `years` before `day`. Counting back from `day`, 29 February comes before 1 March."""
    return _add_years(permit, years, leap_day=(3, 1)) <= day


def _names(numbers: Any) -> str:
    return ", ".join(str(n) for n in numbers)


def _classify(lot: _Lot, facts: dict[str, Any], regime: dict[str, Any], day: date, notes: list[str]) -> None:
    """Add the classes of Cap. 545A s. 4 that the lot belongs to, and the lowest percentage specified for them."""
    permits, number = lot["permits"], lot["number"]
    classes: list[tuple[str, int]] = []
    # The 10% test uses all the shares in the lot. s. 3(7)(a) leaves out common parts only when working out what a person owns.
    if regime["large_unit"] and lot["smallest"] * 100 > lot["total"] * facts["large_unit_percent"]:
        classes.append(("every_unit_over_10_percent", regime["large_unit"]))
    newest, oldest = (max(permits), min(permits)) if lot["dated"] else (None, None)
    if newest and regime["industrial"] and lot["industrial"] == "outside_industrial_zone":
        if _aged(newest, facts["industrial_min_years"], day):
            classes.append(("industrial_outside_industrial_zone", regime["industrial"]))
    special = list(classes)
    band_of_newest = None
    for low, below, designated, elsewhere in regime["age_bands"]:
        percent = designated if lot["plan"] != "none" else elsewhere
        if newest and _aged(newest, low, day) and not (below and _aged(newest, below, day)):
            band_of_newest = percent
            if not (below and _aged(oldest, below, day)):
                classes.append((f"age_{low}_to_{below - 1}" if below else f"age_{low}_or_more", percent))
    lot["classes"] = [name for name, _ in classes]
    lot["percent"] = min([percent for _, percent in classes], default=facts["general_percent"])
    lot["aged_for_waiver"] = bool(newest and _aged(newest, facts["age_ground_waiver_min_years"], day))
    higher = [f"{percent}% for {SPECIAL[name]}" for name, percent in special if percent > lot["percent"]]
    if higher:
        notes.append(f"Lot {number} is in more than one class, and Cap. 545A does not say which percentage then applies. The lowest is used. "
                     f"The table in the Government's guide gives {', and '.join(higher)}. Take legal advice.")
    if band_of_newest and band_of_newest < lot["percent"]:
        notes.append(f"Lot {number} has buildings in different age bands. Read literally, each age class needs every building on the lot to "
                     f"be in the same band, so no age class applies. By its newest building alone the figure would be {band_of_newest}%. "
                     "Take legal advice.")
    if not newest and regime["age_bands"]:
        notes.append(f"Lot {number} has a building without an occupation permit, or no building. The age and industrial classes depend on "
                     "the permit of each building, so they are not applied. Take legal advice.")


def _lot(row: Any, number: int, facts: dict[str, Any], regime: dict[str, Any], day: date, notes: list[str]) -> _Lot:
    if not isinstance(row, dict) or row.keys() - _LOT.keys() or _LOT.keys() - _LOT_OPTIONAL - row.keys():
        raise ValueError(f"Lot {number} needs {', '.join(k for k in _LOT if k not in _LOT_OPTIONAL)}. It may also have "
                         f"{' and '.join(k for k in _LOT if k in _LOT_OPTIONAL)}.")
    if any(value is None for value in row.values()):
        raise ValueError(f"Lot {number}: omit optional fields instead of passing null.")
    dates = row["occupation_permit_dates"]
    if not isinstance(dates, list) or len(dates) > MAX_BUILDINGS:
        raise ValueError(f"occupation_permit_dates must be a list of at most {MAX_BUILDINGS} dates.")
    total = req_int(row, "total_shares", min_val=1, max_val=MAX_SHARES)
    lot: _Lot = {
        "number": number,
        "owned": req_int(row, "owned_shares", max_val=MAX_SHARES),
        "total": total,
        "base": total - req_int(row, "common_part_shares", max_val=MAX_SHARES),
        "smallest": req_int(row, "smallest_unit_shares", min_val=1, max_val=MAX_SHARES),
        "permits": [_date(raw, "occupation_permit_dates") for raw in dates],
        "dated": req_bool(row, "every_building_has_permit", default=False),
        "plan": req_enum(row, "designated_area_plan", PLANS),
        "industrial": req_enum(row, "industrial_building", INDUSTRIAL),
        "area": req_int(row, "area_sqm_x100", min_val=1, max_val=MAX_AREA) if "area_sqm_x100" in row else None,
        "stairs": req_int(row, "staircase_set", min_val=1, max_val=MAX_LOTS) if "staircase_set" in row else None,
    }
    if max(lot["owned"], lot["smallest"]) > lot["base"]:
        raise ValueError(f"Lot {number}: owned_shares and smallest_unit_shares cannot exceed total_shares less common_part_shares.")
    if any(permit > day for permit in lot["permits"]):
        raise ValueError(f"Lot {number}: an occupation permit is dated after application_date.")
    if lot["dated"] and not dates:
        raise ValueError(f"Lot {number}: every_building_has_permit needs at least one date in occupation_permit_dates.")
    _classify(lot, facts, regime, day, notes)
    lot["enough"] = lot["owned"] * 100 >= lot["percent"] * lot["base"]
    lot["all_units"] = lot["owned"] == lot["base"]
    # Whoever holds shares for common parts is still a minority owner: s. 3(7)(a) leaves them out only of the percentage.
    lot["whole"] = lot["all_units"] and lot["base"] == lot["total"]
    return lot


def _average(lots: list[_Lot], weights: list[int], percents: list[int], method: str) -> dict[str, Any]:
    """Compare two weighted averages exactly. Each lot's share is a fraction, so all are put over one common denominator."""
    common = 1
    for lot in lots:
        common *= lot["base"]
    owned = sum(weight * lot["owned"] * (common // lot["base"]) for lot, weight in zip(lots, weights, strict=True))
    needed = sum(weight * percent for weight, percent in zip(weights, percents, strict=True))
    size = sum(weights)
    return {
        "lots": [lot["number"] for lot in lots], "method": method,
        "owned_bps": owned * 10000 // (common * size), "threshold_bps": needed * 100 // size, "met": owned * 100 >= needed * common,
    }


def _by_area(lots: list[_Lot]) -> dict[str, Any] | None:
    """s. 3(8)(c) and (9): lots in no specified class, and lots whose area cannot be ascertained, are left out."""
    counted = [lot for lot in lots if lot["classes"] and lot["area"]]
    if not counted:
        return None
    return _average(counted, [lot["area"] for lot in counted], [lot["percent"] for lot in counted], "weighted_by_area")


def _clusters(lots: list[_Lot], pairs: set[tuple[int, int]]) -> list[list[_Lot]]:
    """Split the lots into groups joined by shared boundaries."""
    left, groups = list(lots), []
    while left:
        group = [left.pop(0)]
        for lot in group:
            beside = [other for other in left if (lot["number"], other["number"]) in pairs]
            group += beside
            left = [other for other in left if other not in beside]
        groups.append(sorted(group, key=lambda lot: lot["number"]))
    return groups


def _below(average: dict[str, Any]) -> str:
    return (f"Lots {_names(average['lots'])} share a staircase, and the average owned in them is below "
            f"{average['threshold_bps'] // 100}%.")


def _staircase_sets(lots: list[_Lot], notes: list[str], problems: list[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The simple average of each set of lots that share a staircase. Sets that miss the highest percentage although each lot reaches
    its own come second: those lots count as majority-owned lots (s. 3(2)(a) and (d)(i)), so they need no average."""
    averages, separate = [], []
    for key in sorted({lot["stairs"] for lot in lots if lot["stairs"]}):
        members = [lot for lot in lots if lot["stairs"] == key]
        percents = {lot["percent"] for lot in members}
        average = _average(members, [1] * len(members), [max(percents)] * len(members), "simple")
        if not average["met"] and all(lot["enough"] for lot in members):
            separate.append(average)
            continue
        averages.append(average)
        if len(percents) > 1:
            notes.append(f"Lots {_names(average['lots'])} share a staircase but have different percentages. The Ordinance does not say "
                         "which one the average must reach. The highest is used.")
            if not average["met"] and len(members) > 2 and any(lot["enough"] for lot in members):
                notes.append("A lot that reaches its own percentage can instead be entered without staircase_set and area_sqm_x100, if the "
                             "other lots still share a staircase without it.")
        if not average["met"]:
            problems.append(_below(average))
    return averages, separate


def _combine(
    lots: list[_Lot], pairs: set[tuple[int, int]], facts: dict[str, Any], notes: list[str], problems: list[str],
) -> tuple[str, list[dict[str, Any]], list[int]]:
    """The combination in s. 3(2)(b) to (d) or (2A) that 2 or more lots could form, its averages and any additional lots."""
    averages, separate = _staircase_sets(lots, notes, problems)
    rest = [lot for lot in lots if not lot["stairs"]]
    stairs = [lot for lot in lots if any(lot["number"] in average["lots"] for average in averages)]
    if not rest and not separate and len(averages) == 1:
        return "staircase_connected_lots", averages, []
    if len(_clusters(lots, pairs)) > 1:
        problems.append("The lots do not all adjoin to form one cluster. Check adjoining_lots.")
    for lot in rest:
        floor = facts["minimum_percent_in_each_averaged_lot"] if lot["classes"] else facts["general_percent"]
        if lot["owned"] * 100 < floor * lot["base"]:
            problems.append(f"Lot {lot['number']}: at least {floor}% must be owned in this lot itself.")
        elif not lot["area"] and not lot["enough"]:
            problems.append(f"Lot {lot['number']}: with no area it is left out of the average, so it must reach its own {lot['percent']}%.")
            notes.append("s. 3(9) says only that a lot whose area cannot be ascertained is disregarded in the average. That it must then reach "
                         "its own percentage is the Government's view (guide, para. 3.3.2.3(C)).")
    groups, short = _clusters(rest, pairs), []
    for group in groups:
        average = _by_area(group)
        if average and len(average["lots"]) > 1:
            averages.append(average)
        if average and not average["met"]:
            short += group
    route = "mixed_lots" if stairs or separate else "adjoining_lots"
    unsettled = [
        f"Lots {_names(average['lots'])} share a staircase but have different percentages. The Ordinance does not say which one the average must "
        "reach. They miss the highest, so they are counted as lots that each reach their own percentage, and left out of the averages by area."
        for average in separate
    ]
    if not short:
        if separate and not stairs and all(len(group) == 1 for group in groups):
            # Only majority-owned lots are left, which is no combination under s. 3(2)(d).
            problems.extend(map(_below, separate))
            notes += unsettled
            return route, averages + separate, []
        return route, averages, []
    # s. 3(2A): with a staircase-connected set, lots that fall short can be additional lots if all lots outside the sets average out.
    overall = _by_area(rest) if stairs or not separate else None
    if overall and len(overall["lots"]) > 1 and overall not in averages:
        averages.append(overall)
    if not (overall and overall["met"]):
        notes += unsettled
        no_area = any(lot["classes"] and not lot["area"] for lot in rest)
        problems.append("Averaged by area, the percentage owned is below the average percentage needed."
                        + (" Lots given without an area were left out." if no_area else ""))
    if not stairs:
        return route, averages, []
    additional = [lot for lot in short if lot["classes"]]
    beside = [lot for lot in rest if lot["classes"] and any((lot["number"], other["number"]) in pairs for other in stairs)]
    if not beside:
        notes += unsettled
        problems.append("No additional lot adjoins a lot with a shared staircase.")
    elif not any(lot in beside for lot in additional):
        additional = [lot for lot in rest if lot["classes"]]
    return "additional_lots", averages, sorted(lot["number"] for lot in additional)


def _pairs(args: dict[str, Any], count: int) -> set[tuple[int, int]]:
    raw = args.get("adjoining_lots", [])
    if not isinstance(raw, list) or len(raw) > MAX_PAIRS:
        raise ValueError(f"adjoining_lots must be a list of at most {MAX_PAIRS} pairs.")
    pairs: set[tuple[int, int]] = set()
    for pair in raw:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("Each entry of adjoining_lots needs two lot numbers.")
        a, b = (req_int({"lot": number}, "lot", min_val=1, max_val=count) for number in pair)
        if a == b or (a, b) in pairs:
            raise ValueError("adjoining_lots repeats a pair, or pairs a lot with itself.")
        pairs |= {(a, b), (b, a)}
    return pairs


def _application(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    day = _date(args["application_date"], "application_date", facts["law_from"])
    regime = [row for row in facts["regimes"] if row["from"] <= day.isoformat()][-1]
    rows = args["lots"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_LOTS:
        raise ValueError(f"lots must be a list of 1 to {MAX_LOTS} lots.")
    notes: list[str] = []
    problems: list[str] = []
    lots = [_lot(row, number, facts, regime, day, notes) for number, row in enumerate(rows, 1)]
    pairs = _pairs(args, len(lots))
    for key in {lot["stairs"] for lot in lots if lot["stairs"]}:
        if sum(lot["stairs"] == key for lot in lots) < 2:
            raise ValueError("A staircase_set needs at least 2 lots.")
    whole = [lot["number"] for lot in lots if lot["whole"]]
    if len(whole) == len(lots):
        raise ValueError("The applicants already own every lot outright, so there is nothing to order.")

    averages: list[dict[str, Any]] = []
    additional: list[int] = []
    if len(lots) == 1:
        route = "single_lot"
        if not lots[0]["enough"]:
            problems.append(f"Less than {lots[0]['percent']}% is owned.")
    elif all(lot["enough"] for lot in lots) and not whole:
        route = "majority_owned_lots"
    elif regime["area_averaging"]:
        route, averages, additional = _combine(lots, pairs, facts, notes, problems)
        if problems and all(lot["enough"] for lot in lots):
            problems.append(f"Lot {_names(whole)} is wholly owned. s. 3(2B) allows that for lots that share a staircase or adjoin, and does "
                            "not mention separate lots.")
            notes.append("Whether separate lots, one of them wholly owned, can be covered together is not settled.")
        if problems and any(lot["stairs"] for lot in lots):
            otherwise: list[str] = []
            _combine([{**lot, "stairs": None} for lot in lots], pairs, facts, [], otherwise)
            if not otherwise:
                notes.append("Averaged by area as adjoining lots, all these lots would reach the threshold. The definition of adjoining lots does "
                             "not exclude lots that share a staircase, but the Government told the Legislative Council that area averaging was "
                             "not meant for them.")
    else:
        route = "staircase_connected_lots"
        averages, separate = _staircase_sets(lots, notes, problems)
        one_set = all(lot["stairs"] for lot in lots) and len(averages) + len(separate) == 1
        if not one_set and not all(lot["enough"] for lot in lots):
            problems.append("Before 6 December 2024 every lot had to reach its own percentage, unless all of them shared a staircase.")
        if whole:
            problems.append(f"Lot {_names(whole)} is wholly owned. Before 6 December 2024 the Ordinance did not provide for that.")
            notes.append("The Court of Appeal held that a wholly owned lot could not be included (Bond Star v Capital Well, 2003). The Court of "
                         "Final Appeal later left the question open, and it stayed in dispute until the amendment.")
    met = not problems
    unsure = [lot["number"] for lot in lots if lot["all_units"] and not lot["whole"]]
    if met and unsure and (
        all(lot["all_units"] for lot in lots) or not regime["area_averaging"] or route == "majority_owned_lots"
    ):
        notes.append(f"In lot {_names(unsure)} the applicants own every share except those for common parts, so whoever holds those is taken to "
                     "be a minority owner. If the applicants hold them too, the lot is wholly owned and this answer does not apply.")
    return {
        "rule_id": "cap545.application_threshold",
        "section": f"Cap. 545 s. {ROUTES[route]}" + (" and Cap. 545A ss. 3 and 4" if regime["age_bands"] else ""),
        "application_date": day.isoformat(),
        "rules_from": regime["from"],
        "threshold_met": met,
        "route": route if met else None,
        "problems": problems,
        "lots": [
            {
                "lot": lot["number"],
                "owned_bps": lot["owned"] * 10000 // lot["base"],
                "threshold_bps": lot["percent"] * 100,
                "enough_alone": lot["enough"],
                "more_shares_needed_alone": max(0, -(-lot["percent"] * lot["base"] // 100) - lot["owned"]),
                "classes": lot["classes"],
                "age_ground_can_be_waived": regime["area_averaging"] and lot["aged_for_waiver"],
            }
            for lot in lots
        ],
        "averages": averages,
        "additional_lots": additional if met else [],
        "must_redevelop_as_one_site": met and route in ("adjoining_lots", "mixed_lots", "additional_lots"),
        "bps_note": "10000 basis points is 100%. Shown rounded down. Compared exactly.",
        "next_step_note": "Reaching the threshold only allows an application. The Tribunal must also be satisfied that redevelopment is "
                          "justified by the age or state of repair of the buildings, and that reasonable steps were taken to buy the other "
                          "shares (s. 4(2)).",
        "age_ground_note": "From 6 December 2024 the first of those is waived for a lot whose buildings all got their permits at least 50 "
                           "years before the application, if every minority owner is found and files a notice of no objection (s. 4(2A)).",
        "scope_note": "Building age runs from the occupation permit to the date of the application. This does not check title or boundaries.",
    }, list(dict.fromkeys(notes))


def _after_order(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    ordered = _date(args["order_date"], "order_date", facts["law_from"])
    count = req_int(args, "lots_in_order", min_val=1, max_val=1000)
    amended = ordered.isoformat() >= facts["amended_from"]
    sell_by = _add_months(ordered, facts["sale_months"])
    extended = _add_months(ordered, facts["sale_months"] + facts["further_sale_months"])
    years = facts["redevelopment_years_more_lots" if amended and count > 1 else "redevelopment_years_one_lot"]
    result: dict[str, Any] = {
        "rule_id": "cap545.after_order",
        "section": "Cap. 545 ss. 4B, 5(4), 7(6), 8 and 9 and Sch. 3",
        "order_date": ordered.isoformat(),
        "complete_sale_by": sell_by.isoformat(),
        "complete_sale_by_if_extended": extended.isoformat(),
        "redevelopment_max_years": years,
        "sale_note": "The order lapses at once if the lot is not sold in time. The Tribunal may allow one further period of 3 months (s. 5(4)), "
                     "so apply before the first one ends. Its directions fix the exact dates. The Government's guide counts to completion "
                     "of the sale, not to the auction.",
        "date_note": "These dates are not moved for holidays. Only a limit of 14 days moves on from a holiday or severe weather day (Cap. 1 s. "
                     "71(1)(b)). Do not count on that for a limit in months or years: the Court of Appeal has said that s. 71(1)(b) extends "
                     "periods of days, not months (Li Tat Kong v Official Receiver, CACV 220/2000, para. 29).",
    }
    owner = _date(args["owner_date"], "owner_date") if "owner_date" in args else None
    if owner:
        if owner < ordered:
            raise ValueError("owner_date is before order_date.")
        in_time = "yes" if owner <= sell_by else "only_if_extended" if owner <= extended else "no"
        result["sale_in_time"] = in_time
        if in_time != "no":
            notify = (owner + timedelta(days=facts["notice_days"])).isoformat()
            result.update({
                "redevelop_by_at_latest": _add_years(owner, years, leap_day=(2, 28)).isoformat(),
                "tenants_must_leave_by": _add_months(owner, facts["occupation_months"]).isoformat(),
                "tell_director_of_lands_by": notify,
                "tell_tenants_by": notify,
                "redevelopment_note": "The latest date an order can set. The order may set an earlier one, and the Tribunal may allow longer (Sch. "
                                      "3). The new building must be complete and fit for occupation.",
                "tenant_note": "Tenancies made before the purchaser became the owner end on that day. The tenants must give up the property "
                               "when the 6 months end, subject to any conditions the Tribunal sets (s. 8(1)(b)). It is the purchaser who must "
                               "tell them and the Director of Lands (ss. 7(6) and 8(2)).",
            })
    if ("occupied_since" in args) != ("occupation_notice_date" in args):
        raise ValueError("Supply occupied_since and occupation_notice_date together.")
    if "occupied_since" in args:
        if not amended:
            raise ValueError("Staying on under s. 4B is possible only for orders made on or after 2024-12-06.")
        since = _date(args["occupied_since"], "occupied_since")
        filed = _date(args["occupation_notice_date"], "occupation_notice_date", facts["amended_from"])
        if since > filed:
            raise ValueError("occupied_since is after occupation_notice_date.")
        reasons = []
        if filed >= ordered:
            reasons.append("The notice of occupation must be filed before the date of the order (Cap. 17A r. 78FA).")
        # Counted back from the notice, so that it works at the end of a month: before 30 April, 3 months start on 30 January.
        if since > _add_months(filed, -facts["owner_occupier_min_months"]):
            reasons.append("The owner must have occupied the property for at least 3 months immediately before filing the notice (s. 4B(1)).")
        stays = not reasons
        result["owner_occupier"] = {
            "can_stay": stays,
            "reasons": reasons,
            "stay_until_at_latest": _add_months(owner, facts["occupation_months"]).isoformat()
            if stays and owner and result["sale_in_time"] != "no" else None,
            "payment_note": "The Tribunal may order payment to the purchaser for the period in the notice, based on the rateable value, or on the "
                            "market rent if the property was not in the valuation list on the date of the order (s. 4B(2) to (4)). It comes "
                            "out of the owner's share of the proceeds.",
        }
    return result, []


_EVALUATORS = {"application": _application, "after_order": _after_order}


def handle_hk_compulsory_sale_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, notes = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE))
    is_tier3 = not notes
    receipt = {
        "ok": True, "mode": mode,
        "verification_tier": "tier3_lean4_proved" if is_tier3 else "tier1_official_vectors",
        "lean_theorems": list(_MODE_LEAN_THEOREMS[mode]) if is_tier3 else [],
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if mode == "application":
        day, label = arguments["application_date"], "percentages and designated areas"
    else:
        day, label = max(arguments["order_date"], arguments.get("owner_date", "")), "time limits"
    guarded = apply_schedule_coverage_guard(receipt, fact_file=FACT_FILE, governing_date=day, schedule_label=label)
    if not guarded["schedule_coverage_complete"]:
        guarded["lean_theorems"] = []
    return guarded


HANDLERS = {TOOL: handle_hk_compulsory_sale_eval}
