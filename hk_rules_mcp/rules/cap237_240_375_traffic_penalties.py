"""Traffic fixed penalties (Cap. 237 and Cap. 240), driving-offence points (Cap. 375) and probationary licences (Cap. 374B)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.engine import _add_calendar_months_clamped
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_traffic_penalty_eval"
FACT_FILE = "facts/cap237_240_375_traffic_penalties.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
STATUTORY_CUTOFFS = {"cap237_cap240_fixed_penalties_2026": "2026-01-01"}

FIXED_PENALTY_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap237.TrafficPenalties.amended_cap240_items_exact_50pct_hike",
    "HKRules.Rules.Cap237.TrafficPenalties.parking_penalty_25pct_hike_and_monotone",
    "HKRules.Rules.Cap237.TrafficPenalties.cap240_fixed_penalty_monotone_in_date",
    "HKRules.Rules.Cap237.TrafficPenalties.speeding_item_partition_and_points_monotone",
    "HKRules.Rules.Cap237.TrafficPenalties.fixed_penalty_unpaid_order_doubles_and_costs",
    "HKRules.Rules.Cap237.TrafficPenalties.probationary_class_consistent_with_points",
    "HKRules.Rules.Cap237.TrafficPenalties.last_day_to_pay_ge_21_and_unblocked_fixed",
    "HKRules.Rules.Cap237.TrafficPenalties.last_day_to_pay_rollover_non_regressing_and_unblocked",
)
DRIVING_POINTS_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap237.TrafficPenalties.mergeSameAct_preserves_length_le",
    "HKRules.Rules.Cap237.TrafficPenalties.driving_points_same_act_max_and_count_le",
    "HKRules.Rules.Cap237.TrafficPenalties.driving_points_disqualification_and_duration",
    "HKRules.Rules.Cap237.TrafficPenalties.driving_points_deduction_bounded_by_3",
    "HKRules.Rules.Cap237.TrafficPenalties.driving_points_course_after_disqualification",
    "HKRules.Rules.Cap237.TrafficPenalties.last_day_of_period_24m_valid",
)
PROBATIONARY_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap237.TrafficPenalties.probation_result_monotone_in_convictions",
    "HKRules.Rules.Cap237.TrafficPenalties.probation_fixed_penalty_exclusion_conservative",
    "HKRules.Rules.Cap237.TrafficPenalties.probation_months_exact_values",
)
_LEAN_THEOREMS = {
    "fixed_penalty": FIXED_PENALTY_LEAN_THEOREMS,
    "driving_points": DRIVING_POINTS_LEAN_THEOREMS,
    "probationary_licence": PROBATIONARY_LEAN_THEOREMS,
}

MAX_OFFENCES = 100
MAX_WEATHER_DATES = 31
MODES = ("fixed_penalty", "driving_points", "probationary_licence")
PARKING = ("parking", "housing_estate_parking")
CAP240_ITEMS = (
    "1", "2", "2A", "2B", "3", "4", "5", "6", "7", "8", "9", "9A", "10", "11", "12", "13", "14", "15", "16", "17", "18", "18A",
    "19", "20", "21", "22", "22A", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "33A", "33B", "34", "35",
    "36", "37", "38", "39", "40", "41", "42", "43", "44", "45", "45A", "46", "47", "48", "49", "50", "51", "52", "53", "54",
    "55", "55A", "55B", "56", "58", "59", "60", "61", "62",
)
POINTS = (3, 5, 10)

_DAY = {"type": "string", "format": "date"}
_COUNT = {"type": "integer", "minimum": 0, "maximum": MAX_OFFENCES}
_FIXED = {
    "contravention_date": {
        **_DAY, "description": "Date of the contravention, from 2018-06-01. It decides the amount, not the date of payment.",
    },
    "item": {
        "type": "string", "enum": [*PARKING, *CAP240_ITEMS],
        "description": "parking (Cap. 237), housing_estate_parking (Cap. 283C), or the item number in the Schedule to Cap. 240: "
                       "6 unlicensed vehicle, 9 box junction, 9A yellow striped light signal crossing, 10 double white line, "
                       "12 passengers or 13 goods in a restricted zone, 14 traffic lights, 16 zebra crossing, 17 school crossing "
                       "patrol, 18 U-turn, 18A phone, 20 stopping at a bus, minibus or taxi stop, 26 traffic sign, 27 road "
                       "marking, 33A no P plates, 33B probationary motor cyclist with a passenger, 48 bus, minibus or taxi "
                       "stopping too long, 56 right-most expressway lane. The result repeats what the item is. For speeding, give "
                       "speed_over_limit_kmh instead, or 1, 2, 2A or 2B.",
    },
    "speed_over_limit_kmh": {
        "type": "integer", "minimum": 1, "maximum": 400, "description": "Speeding: whole km/h above the limit. Instead of item.",
    },
    "notice_date": {
        **_DAY,
        "description": "Cap. 240 only. Date of the fixed penalty notice or demand notice (the later date if it was also sent "
                       "electronically). Gives the last day to pay. For parking, the time runs from the contravention.",
    },
    "severe_weather_dates": {
        "type": "array", "maxItems": MAX_WEATHER_DATES, "items": _DAY,
        "description": "Days with a gale (No. 8 or above) or black rainstorm warning. Pass [] if there were none.",
    },
}
_POINTS = {
    "offences": {
        "type": "array", "minItems": 1, "maxItems": MAX_OFFENCES,
        "description": "Offences that carry points, once convicted or once the fixed penalty was paid or ordered. Leave out "
                       "points that were cancelled by an earlier disqualification, and an offence for which the court itself "
                       "disqualified the driver (Cap. 375 s. 6).",
        "items": {
            "type": "object",
            "properties": {
                "date": {**_DAY, "description": "Date of the offence, not of the conviction or payment."},
                "points": {
                    "type": "integer", "enum": list(POINTS),
                    "description": "From the Schedule to Cap. 375. Speeding by more than 15, 30 or 45 km/h: 3, 5 or 10. Double white "
                                   "line, zebra crossing, school crossing patrol: 3. Traffic lights, careless driving: 5. "
                                   "Dangerous driving, drink or drug driving: 10.",
                },
                "act": {
                    "type": "integer", "minimum": 1, "maximum": MAX_OFFENCES,
                    "description": "Your own number, the same for offences that are substantially the same act. Only the highest "
                                   "of them counts (s. 8A).",
                },
                "court_ordered_course": {
                    "type": "boolean",
                    "description": "true if the court ordered a driving improvement course on convicting the driver of this offence, "
                                   "or of another one in the same proceedings. It then does not count towards the 10 points for a "
                                   "compulsory course (s. 8A(2)).",
                },
            },
            "required": ["date", "points"],
            "additionalProperties": False,
        },
    },
    "previously_disqualified_under_cap375": {
        "type": "boolean",
        "description": "true if the driver has been disqualified under Cap. 375 before, either for 15 points or for not completing a "
                       "compulsory course (s. 8AA(8)). A disqualification under Cap. 374 does not count.",
    },
    "points_deducted_on": {
        **_DAY,
        "description": "Completion date of a driving improvement course for which 3 points were deducted (s. 6A). Omit if none. "
                       "No points are deducted if the driver had 15 or more that day, or had a deduction in the 2 years before.",
    },
    "course_completed_on": {
        **_DAY,
        "description": "Completion date of the latest driving improvement course without a deduction, for example because 3 points were "
                       "already deducted in the past 2 years (s. 6A(2)). Earlier points then no longer lead to a compulsory course "
                       "(s. 8A(4)). Leave out a course ordered by a court.",
    },
}
_PROBATION = {
    "minor_convictions": {
        **_COUNT,
        "description": "Convictions for minor offences committed during the probationary driving period of this licence, in a vehicle "
                       "of its class or of another class still in its own probationary driving period (reg. 2). Minor offences: 3 "
                       "or 5 points, no P plates, a passenger on a motor cycle, over the 70 km/h limit for probationary drivers, "
                       "or misuse of the right-most expressway lane.",
    },
    "serious_convictions": {**_COUNT, "description": "The same for offences with 10 points."},
    "minor_fixed_penalties_paid": {**_COUNT, "description": "Minor offences settled by a fixed penalty, without a conviction."},
    "serious_fixed_penalties_paid": {**_COUNT, "description": "The same for offences with 10 points."},
    "full_licence_issued": {
        "type": "boolean", "description": "true if the driver already held the full licence when convicted (reg. 12L).",
    },
    "licence_issue_date": {**_DAY, "description": "Issue date of the probationary licence, from 2009-02-09, to work out its end."},
}
_FIELDS: dict[str, dict[str, Any]] = {
    "fixed_penalty": _FIXED, "driving_points": _POINTS, "probationary_licence": _PROBATION,
}
_REQUIRED = {
    "fixed_penalty": ["contravention_date"],
    "driving_points": ["offences", "previously_disqualified_under_cap375"],
    "probationary_licence": ["minor_convictions", "serious_convictions", "full_licence_issued"],
}

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong traffic penalties: the fixed penalty and driving-offence points for a contravention (fixed_penalty), "
                   "disqualification for 15 points within 2 years (driving_points), and what offences do to a probationary "
                   "licence (probationary_licence). Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES)
                               + " fixed_penalty also needs item or speed_over_limit_kmh. Fields of another mode are rejected.",
            },
            **_FIXED, **_POINTS, **_PROBATION,
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]

_NOTE_DEDUCTION = (
    "The result depends on the 3 points deducted after a driving improvement course. Cap. 375 deducts them from the total and "
    "does not say from which offence. This takes them off the period with the most points if an offence in it was committed on or "
    "before the day the course was completed."
)
_NOTE_NO_DEDUCTION = (
    "The offences up to the day the course was completed already come to 15 or more points within 2 years. If those points had all "
    "been incurred by then, on conviction or payment, no points could be deducted (s. 6A(2)(a)(ii)) and the driver is liable. "
    "Check that the Transport Department did deduct them."
)
_NOTE_COURSE = (
    "Points incurred before the day a course was completed no longer count towards a compulsory one (s. 8A(4)). This goes by the "
    "date of each offence. Earlier offences may still count if their points were incurred later, on conviction or payment, if the "
    "driver took the course after a notice that did not list them, or if a court ordered the course."
)
_NOTE_FIXED_PENALTY = (
    "Cap. 374B refers to offences of which the driver is convicted. Someone who pays a fixed penalty is not liable to be convicted "
    "(Cap. 240 s. 3AAC), and Cap. 374B does not say whether payment counts. The result counts convictions only. Ask the Transport "
    "Department."
)


def _date(value: Any, field: str, earliest: str) -> date:
    day = req_iso_date(value, field)
    if day.isoformat() != value:
        raise ValueError(f"{field} must use YYYY-MM-DD.")
    if value < earliest:
        raise ValueError(f"{field} must not be before {earliest}.")
    return day


def _last_day_of_period(first: date, months: int) -> date:
    """Last day of a period of months that counts `first` as its first day."""
    end = _add_calendar_months_clamped(first, months)
    return end - timedelta(days=1) if end.day == first.day else end


def _last_day_to_pay(args: dict[str, Any], start: date, days: int) -> dict[str, Any]:
    """Leaves out the first day, and moves on from a holiday or severe weather day (Cap. 1 s. 71(1)(a) and (b))."""
    from hk_rules_mcp import mcp_server

    raw = args.get("severe_weather_dates", [])
    if not isinstance(raw, list) or len(raw) > MAX_WEATHER_DATES:
        raise ValueError(f"severe_weather_dates must be a list of at most {MAX_WEATHER_DATES} dates.")
    closed = {_date(day, "severe_weather_dates", "2018-06-01").isoformat() for day in raw} | mcp_server.load_holidays().keys()
    day = start + timedelta(days=days)
    while day.weekday() == 6 or day.isoformat() in closed:
        day += timedelta(days=1)
    return {
        "last_day_to_pay": day.isoformat(),
        **({} if "severe_weather_dates" in args else {
            "severe_weather_note": f"Assumes no gale (No. 8 or above) or black rainstorm warning on {day.isoformat()}. A warning on "
                                   "any part of that day extends the time (Cap. 1 s. 71(1)(b)).",
        }),
    }


def _fixed_penalty(args: dict[str, Any], facts: dict[str, Any], notes: list[str]) -> dict[str, Any]:
    day = _date(args["contravention_date"], "contravention_date", facts["verified_from"])
    if ("item" in args) == ("speed_over_limit_kmh" in args):
        raise ValueError("Give item or speed_over_limit_kmh, not both.")
    if "item" in args:
        item = req_enum(args, "item", (*PARKING, *CAP240_ITEMS))
    else:
        over = req_int(args, "speed_over_limit_kmh", min_val=1, max_val=400)
        item = "2B" if over > 45 else "2A" if over > 30 else "2" if over > 15 else "1"
    new = day.isoformat() >= facts["new_penalties_from"]
    parking = item in PARKING
    if parking:
        if "notice_date" in args:
            raise ValueError("notice_date does not apply to parking. The 21 days run from the contravention.")
        amount = facts["parking_cents_from" if new else "parking_cents_before"]
        label, points = "Illegal parking" + ("" if item == "parking" else " on a housing estate road"), 0
        section = "Cap. 237 s. 13" if item == "parking" else "Cap. 283C s. 6 and Cap. 237 s. 13"
    else:
        row = facts["cap240_items"][item]
        amount, label, points = row["cents_from" if new else "cents_before"], row["label"], row.get("points", 0)
        section = f"Cap. 240 Sch. item {item}"
    start = day if parking else None
    if "notice_date" in args:
        start = _date(args["notice_date"], "notice_date", facts["verified_from"])
        if start < day:
            raise ValueError("notice_date must not be before contravention_date.")
    elif "severe_weather_dates" in args and not parking:
        raise ValueError("severe_weather_dates needs notice_date.")
    serious = points >= facts["serious_offence_points"]
    minor = not serious and (points > 0 or item in facts["scheduled_minor_items_without_points"])
    out: dict[str, Any] = {
        "rule_id": "cap240.fixed_penalty" if not parking else "cap237.fixed_penalty",
        "section": section, "contravention_date": day.isoformat(), "item": item, "offence": label,
        "fixed_penalty_cents": amount, "driving_offence_points": points,
        "probationary_offence": "serious" if serious else "minor" if minor else "none",
        **(_last_day_to_pay(args, start, facts["payment_days"]) if start else {}),
        "payment_note": (
            "Within 21 days after the contravention. After that a demand notice gives 10 more days from its date (Cap. 237 s. 15AA)."
            if item == "parking" else
            "Within 21 days after the contravention. After that a demand notice follows (Cap. 283C s. 8)." if parking else
            "Within 21 days after the date of the notice (Cap. 240 ss. 3 and 3AA). Payment in time ends the matter: no prosecution "
            "or conviction (s. 3AAC)."
        ),
        "if_ordered_after_no_reply": {
            "section": {"parking": "Cap. 237 ss. 16(2) and 22(2)(a)", "housing_estate_parking": "Cap. 283C ss. 11(2) and 20(2)(a)"}
            .get(item, "Cap. 240 s. 3A(1)"),
            "fixed_plus_additional_penalty_cents": 2 * amount,
            # For parking the magistrate may add costs. For Cap. 240 they are part of the order.
            "costs_compulsory": not parking,
            "costs_min_cents": facts["unpaid_min_costs_cents"], "costs_max_cents": facts["unpaid_max_costs_cents"],
        },
    }
    if item == "1":
        out["probationary_note"] = (
            "It is a minor offence for a probationary driver if the limit broken was the 70 km/h limit for them (Cap. 374 s. 40(5))."
        )
    if item == "2B":
        out["court_note"] = (
            "If the driver is convicted by a court instead, it must disqualify for at least "
            f"{facts['court_disqualification_min_months_over_45']} months unless there are special reasons (Cap. 374 s. 41(3) and "
            "(4)). The 10 points are then not incurred (Cap. 375 s. 6(2)(a)). Paying the fixed penalty brings the 10 points and "
            "no disqualification under s. 41."
        )
    return out


def _most_points(offences: list[tuple[date, int]], months: int, *, course: date | None = None,
                 deduction: int = 0) -> tuple[int, date, date]:
    """Most points in one period, with its first and last offence. The earliest such period if there are several.

    A period starts on the day of an offence, so 2 years from 1 August 2020 end on 31 July 2022 (Transport Department).
    """
    best: tuple[int, date, date] | None = None
    for first, _ in offences:
        end = _last_day_of_period(first, months)
        inside = [(day, points) for day, points in offences if first <= day <= end]
        total = sum(points for _, points in inside)
        if course is not None and first <= course:
            total -= deduction
        if best is None or total > best[0]:
            best = (total, first, inside[-1][0])
    assert best is not None
    return best


def _driving_points(args: dict[str, Any], facts: dict[str, Any], notes: list[str]) -> dict[str, Any]:
    raw = args["offences"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_OFFENCES:
        raise ValueError(f"offences must list 1 to {MAX_OFFENCES} offences.")
    rows: list[tuple[date, int, bool]] = []  # Date, points, and whether the court ordered a course.
    acts: dict[int, tuple[date, int, bool]] = {}
    for row in raw:
        if not isinstance(row, dict) or not {"date", "points"} <= row.keys() <= {"date", "points", "act", "court_ordered_course"}:
            raise ValueError("Each offence needs date and points, and may have act and court_ordered_course.")
        day = _date(row["date"], "date", facts["verified_from"])
        points = req_int(row, "points")
        if points not in POINTS:
            raise ValueError("points must be 3, 5 or 10. Offences without points do not count.")
        if "court_ordered_course" in row and row["court_ordered_course"] is None:
            raise ValueError("Omit court_ordered_course instead of passing null.")
        offence = (day, points, req_bool(row, "court_ordered_course", default=False))
        if "act" not in row:
            rows.append(offence)
            continue
        act = req_int(row, "act", min_val=1, max_val=MAX_OFFENCES)
        if act in acts and acts[act][::2] != offence[::2]:
            raise ValueError("Offences with the same act number must have the same date and court_ordered_course.")
        acts[act] = max(offence, acts.get(act, offence))
    rows = sorted(rows + list(acts.values()))
    counted = [(day, points) for day, points, _ in rows]
    previous = req_bool(args, "previously_disqualified_under_cap375", default=False)
    course = None
    if "points_deducted_on" in args:
        course = _date(args["points_deducted_on"], "points_deducted_on", facts["verified_from"])
        if course < counted[0][0]:
            raise ValueError("points_deducted_on is before every listed offence. List the earlier offences too, or omit it if they were "
                             "all more than 2 years before the others.")
    completed = _date(args["course_completed_on"], "course_completed_on", facts["verified_from"]) if "course_completed_on" in args else None

    months, limit = facts["points_window_months"], facts["disqualification_points"]
    cut = facts["course_deduction_points"]
    total, first, last = _most_points(counted, months, course=course, deduction=cut)
    liable = total >= limit
    if (_most_points(counted, months)[0] >= limit) != liable:
        notes.append(_NOTE_DEDUCTION)
        if _most_points([row for row in counted if row[0] <= course], months)[0] >= limit:
            notes.append(_NOTE_NO_DEDUCTION)

    def course_needed(offences: list[tuple[date, int]]) -> bool:
        return bool(offences) and _most_points(offences, months)[0] >= facts["compulsory_course_points"]

    countable = [(day, points) for day, points, ordered in rows if not ordered]
    last_course = max((day for day in (course, completed) if day is not None), default=None)
    # Points of an offence on the day the course was completed were not incurred before that day, so they count.
    later = [row for row in countable if last_course is None or row[0] >= last_course]
    must_attend = course_needed(later)
    if course_needed(countable) != must_attend:
        notes.append(_NOTE_COURSE)
    return {
        "rule_id": "cap375.driving_offence_points", "section": "Cap. 375 s. 8",
        "most_points_within_2_years": total,
        "period_first_offence": first.isoformat(), "period_last_offence": last.isoformat(),
        "offences_counted": len(counted),
        "liable_to_disqualification": liable,
        **({"disqualification_months": facts["repeat_disqualification_months" if previous else "first_disqualification_months"],
            "disqualification_note": "By order of a magistrate, from the date of the order. The magistrate may order less or none, but "
                                     "hardship counts only if it is exceptional (s. 8(3) and (4)). The points are then cancelled (s. 6)."}
           if liable else {"points_left_before_disqualification": limit - total}),
        "compulsory_course": must_attend,
        "compulsory_course_note": "10 or more points within 2 years: a driving improvement course at the driver's own cost, within 3 "
                                  "months after the date of the notice (s. 8AA).",
        "scope_note": "Counts by the date of each offence. The 2 years include the day of the first one, so an offence on the same "
                      "date 2 years later is outside them. The Commissioner also sends a warning notice at 8 to 14 points (s. 7). "
                      "Points under appeal have no effect until the appeal is decided (s. 5).",
    }


def _probation_result(minor: int, serious: int, full: bool) -> str:
    if serious or minor > 1:
        return "full_licence_cancelled" if full else "probationary_licence_cancelled"
    if minor:
        return "full_licence_cancelled_reissue_possible" if full else "extended_6_months"
    return "no_change"


def _probationary_licence(args: dict[str, Any], facts: dict[str, Any], notes: list[str]) -> dict[str, Any]:
    minor, serious, minor_paid, serious_paid = (
        req_int(args, key, default=0, max_val=MAX_OFFENCES)
        for key in ("minor_convictions", "serious_convictions", "minor_fixed_penalties_paid", "serious_fixed_penalties_paid")
    )
    full = req_bool(args, "full_licence_issued", default=False)
    result = _probation_result(minor, serious, full)
    if_counted = _probation_result(minor + minor_paid, serious + serious_paid, full)
    if if_counted != result:
        notes.append(_NOTE_FIXED_PENALTY)
    months = facts["probationary_months"]
    extended = result in ("extended_6_months", "full_licence_cancelled_reissue_possible")
    if extended:
        months += facts["probationary_extension_months"]
    out: dict[str, Any] = {
        "rule_id": "cap374b.probationary_licence",
        "section": {
            "no_change": "Cap. 374B reg. 12F", "extended_6_months": "Cap. 374B reg. 12F(2)(b)",
            "probationary_licence_cancelled": "Cap. 374B reg. 12I", "full_licence_cancelled": "Cap. 374B reg. 12L",
            "full_licence_cancelled_reissue_possible": "Cap. 374B regs. 12L and 12M",
        }[result],
        "result": result,
        **({"result_if_fixed_penalties_count": if_counted} if if_counted != result else {}),
        "result_note": {
            "no_change": "12 months.",
            "extended_6_months": "12 months and 6 more. Another such offence cancels the licence.",
            "probationary_licence_cancelled": "The driver has to pass the driving test again and start a new 12 months.",
            "full_licence_cancelled": "The driver has to pass the driving test again and start a new 12 months.",
            "full_licence_cancelled_reissue_possible": "The driver can apply within 3 years for the probationary licence to be "
                                                       "reissued, to complete the 6 more months.",
        }[result],
        "scope_note": "For motor cycles, motor tricycles, private cars and light goods vehicles. Work out each class separately: one "
                      "offence can affect two probationary licences. Time without a valid probationary licence does not count. A "
                      "cancellation waits for any appeal. Points under Cap. 375 count separately.",
    }
    if "cancelled" not in result or extended:
        out["probationary_months"] = months
    if "licence_issue_date" in args:
        start = _date(args["licence_issue_date"], "licence_issue_date", "2009-02-09")
        if "cancelled" not in result:
            out["earliest_last_day"] = _last_day_of_period(start, months).isoformat()
    return out


_EVALUATORS = {"fixed_penalty": _fixed_penalty, "driving_points": _driving_points, "probationary_licence": _probationary_licence}


def handle_hk_traffic_penalty_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    notes: list[str] = []
    result = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE), notes)
    notes = list(dict.fromkeys(notes))
    dated = "last_day_to_pay" in result
    receipt = {
        "ok": True, "mode": mode,
        "verification_tier": "tier1_official_vectors" if notes else "tier3_lean4_proved",
        **({"lean_theorems": list(_LEAN_THEOREMS[mode])} if not notes else {}),
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": [fact_pin_for(FACT_FILE), *([fact_pin_for(HOLIDAY_FILE)] if dated else [])],
    }
    if dated:
        mcp_server._apply_holiday_coverage_guard(
            receipt, (int(result["last_day_to_pay"][:4]),), mcp_server.load_holiday_coverage_years())
        if receipt["verification_tier"] != "tier3_lean4_proved":
            receipt.pop("lean_theorems", None)
    return receipt


HANDLERS = {TOOL: handle_hk_traffic_penalty_eval}
