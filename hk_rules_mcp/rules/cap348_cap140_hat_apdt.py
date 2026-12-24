"""Hotel accommodation tax (Cap. 348) and air passenger departure tax (Cap. 140). Each has its own facts and pin."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_hat_apdt_eval"
HOTEL_FILE = "facts/cap348_cap140_hat_apdt.json"
DEPARTURE_FILE = "facts/cap348_cap140_hat_apdt_departure.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
STATUTORY_CUTOFFS = {
    "hotel_accommodation_tax_3_percent": "2025-01-01",
    "air_passenger_departure_tax_200": "2025-10-01",
}
HOTEL_STAY_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.IRD.HatApdt.nearestCent_within_half",
    "HKRules.Rules.IRD.HatApdt.nearestCent_monotone",
    "HKRules.Rules.IRD.HatApdt.hotelRateBps_cutoff_routing",
    "HKRules.Rules.IRD.HatApdt.hotelStay_exempt_tax_zero",
    "HKRules.Rules.IRD.HatApdt.nightTaxCents_below_min_is_zero",
    "HKRules.Rules.IRD.HatApdt.nightTaxCents_monotone_in_charge",
    "HKRules.Rules.IRD.HatApdt.nightTaxCents_linear_in_rooms",
    "HKRules.Rules.IRD.HatApdt.hotelStay_quarter_totals_conservation",
)
HOTEL_RETURN_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.IRD.HatApdt.nearestCent_within_half",
    "HKRules.Rules.IRD.HatApdt.nearestCent_monotone",
    "HKRules.Rules.IRD.HatApdt.hotelRateBps_cutoff_routing",
    "HKRules.Rules.IRD.HatApdt.hotelReturn_zero_when_exempt_or_zero_rate",
    "HKRules.Rules.IRD.HatApdt.hotelReturn_tax_monotone",
    "HKRules.Rules.IRD.HatApdt.hotelReturn_due_date_ge_day14_and_unblocked",
    "HKRules.Rules.IRD.HatApdt.hotelReturn_late_flag_agrees_with_due_date",
)
DEPARTURE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.IRD.HatApdt.departureRateCents_cutoff_routing",
    "HKRules.Rules.IRD.HatApdt.departure_under_12_always_exempt",
    "HKRules.Rules.IRD.HatApdt.departure_by_air_transfer_equivalence",
    "HKRules.Rules.IRD.HatApdt.departure_by_land_or_sea_transfer_equivalence",
    "HKRules.Rules.IRD.HatApdt.departure_did_not_depart_refund",
    "HKRules.Rules.IRD.HatApdt.departure_tax_plus_refund_equals_rate",
    "HKRules.Rules.IRD.HatApdt.departure_tax_zero_iff_exempt_or_stayed",
    "HKRules.Rules.IRD.HatApdt.departure_refund_platform_routing",
    "HKRules.Rules.IRD.HatApdt.departure_schedule_1_mismatch_iff_straddles_cutoff",
)

MODES = ("hotel_stay", "hotel_return", "departure")
ROUTES = ("none", "airside_transit", "by_air", "by_land_or_sea", "restricted_area_transfer", "other_listed_class")
ROUTES_WITH_DATE = ("by_air", "by_land_or_sea")
MAX_NIGHTS = 366
MAX_ROOMS = 1_000
MAX_CENTS = 10**12
MAX_WEATHER_DATES = 16

_DATE = {"type": "string", "format": "date"}
# No "default" here: clients that fill in declared defaults would send fields of another mode.
_FLAG = {"type": "boolean"}
_HOTEL = {
    "hotel_room_count": {
        "type": "integer", "minimum": 0, "maximum": 100_000,
        "description": "Rooms normally available for guests. Add up all premises under the same business registration, "
                       "not each licence. If omitted, 10 or more are assumed.",
    },
    "non_profit_society": {
        **_FLAG, "description": "Accommodation provided by a society neither set up nor run for profit.",
    },
}
_STAY = {
    "check_in_date": {**_DATE, "description": "First night, from 2008-07-01."},
    "nightly_charges_cents": {
        "type": "array", "minItems": 1, "maxItems": MAX_NIGHTS,
        "items": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
        "description": "Room charge in HK cents for each consecutive night, in order, for one room. Include extra beds, "
                       "late check-out and the value of points, coupons, goods or services given for the room. Leave out "
                       "the service charge, meals, this tax, no-show charges and bad debts. For a room sold through "
                       "an agent or website, use the hotel's own rate to the agent after the hotel's discount, not the "
                       "price the guest paid. List only nights stayed, or all nights paid for if that makes 28 or more.",
    },
    "rooms_booked": {
        "type": "integer", "minimum": 1, "maximum": MAX_ROOMS,
        "description": "Rooms with the same dates and charges. 1 if omitted.",
    },
}
_RETURN = {
    "quarter_end_date": {
        **_DATE,
        "description": "31 March, 30 June, 30 September or 31 December, from 2008-09-30. Full quarters only: not for a "
                       "hotel that closed or was given a shorter period.",
    },
    "taxable_charges_cents": {
        "type": "integer", "minimum": 0, "maximum": 10**15,
        "description": "Room charges for the quarter in HK cents, counted as in nightly_charges_cents. Include "
                       "charges billed but not yet paid. Leave out service charges, no-show charges, bad debts, stays of "
                       "28 nights or more, and nights under HK$15.",
    },
    "paid_date": {**_DATE, "description": "Day the tax was paid."},
    "return_sent_date": {**_DATE, "description": "Day the signed return was sent."},
    "severe_weather_dates": {
        "type": "array", "maxItems": MAX_WEATHER_DATES, "items": _DATE,
        "description": "Days with a No. 8 or higher gale warning or a black rainstorm warning.",
    },
}
_DEPARTURE = {
    "ticket_purchase_date": {
        **_DATE,
        "description": "Day the ticket out of Hong Kong was bought. Sets the rate. For a changed ticket use the first "
                       "purchase. If it was refunded and a new one bought, use the new purchase.",
    },
    "departure_date": {
        **_DATE,
        "description": "From 2022-07-22. Departure day of the flight actually taken, as scheduled when the ticket for that "
                       "flight was issued. After a change of flight use the new ticket's day. Ignore later delays. If no "
                       "flight was taken, use the one booked.",
    },
    "age_years": {"type": "integer", "minimum": 0, "maximum": 130, "description": "Age at departure."},
    "arrival_route": {
        "type": "string", "enum": list(ROUTES),
        "description": "none: no transfer. airside_transit: arrived by air and did not pass arrival immigration. "
                       "by_air: arrived on a flight scheduled to land on the departure day or the day before, on any "
                       "ticket. Choose this over by_land_or_sea, even if the passenger then left and came back by land or "
                       "sea. by_land_or_sea: otherwise, entered through immigration other than by air. "
                       "restricted_area_transfer: came from the Mainland or Macao by an approved ferry or vehicle and "
                       "stayed in the restricted area. other_listed_class: only if a class in Cap. 140 Sch. 2 "
                       "paras 3 to 8 or 10 has been checked and fits: emergency landing, government, military or UN "
                       "aircraft, certified garrison members, Vietnamese refugees leaving for resettlement, or persons "
                       "with diplomatic or consular exemption (not consular staff who are Chinese citizens or Hong Kong "
                       "permanent residents).",
    },
    "arrival_date": {
        **_DATE,
        "description": "by_air: scheduled landing day when the inbound ticket was issued. "
                       "by_land_or_sea: day of entry. Not used for other routes.",
    },
    "left_by_land_or_sea": {
        "type": "boolean",
        "description": "Required for by_land_or_sea. Did the passenger leave Hong Kong by land or sea at any time on the "
                       "scheduled departure day or the day before it, even before the entry in arrival_date?",
    },
    "did_not_depart": {**_FLAG, "description": "The passenger paid the tax but did not leave by air."},
}
_FIELDS = {
    "hotel_stay": ({**_STAY, **_HOTEL}, ("check_in_date", "nightly_charges_cents")),
    "hotel_return": ({**_RETURN, **_HOTEL}, ("quarter_end_date", "taxable_charges_cents")),
    "departure": (_DEPARTURE, ("ticket_purchase_date", "departure_date", "age_years", "arrival_route")),
}

TOOLS: list[dict[str, Any]] = [{
    "name": TOOL,
    "description": "Hong Kong hotel accommodation tax on one stay (hotel_stay) or one quarterly return (hotel_return), "
                   "Cap. 348, and air passenger departure tax for one passenger (departure), Cap. 140. "
                   "Hotel tax is 3% from 2025-01-01 and was 0% before. Departure tax is HK$200 for tickets bought from "
                   "2025-10-01 and HK$120 before. Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_FIELDS[m][1])}." for m in MODES)
                               + " Omitted flags count as false. Fields of another mode are rejected.",
            },
            **_STAY, **_RETURN, **_HOTEL, **_DEPARTURE,
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]


def _date(args: dict[str, Any], key: str) -> dt.date:
    return _strict_date(args.get(key), key)


def _strict_date(raw: Any, field: str) -> dt.date:
    day = req_iso_date(raw, field)
    if day.isoformat() != raw:
        raise ValueError(f"{field} must use YYYY-MM-DD.")
    return day


def _nearest_cent(numerator: int, denominator: int) -> int:
    return (2 * numerator + denominator) // (2 * denominator)


def _rate_bps(facts: dict[str, Any], day: dt.date) -> int:
    """s. 3(1) and the Schedule. The rate goes by the night, as the IRD applies it to stays over the change."""
    row = next((r for r in reversed(facts["rates"]) if day.isoformat() >= r["from"]), None)
    if row is None:
        raise ValueError(f"Hotel tax rates are covered from {facts['rates'][0]['from']}.")
    return int(row["rate_bps"])


def _hotel_exemptions(args: dict[str, Any], facts: dict[str, Any], notes: list[str]) -> list[str]:
    """s. 6(1)(b) and (c), which exempt every charge of the hotel."""
    found = []
    if "hotel_room_count" in args:
        if req_int(args, "hotel_room_count", max_val=100_000) < facts["minimum_rooms"]:
            found.append("fewer_than_10_rooms")
    else:
        notes.append("Assumes the hotel has 10 or more rooms for guests. A smaller hotel is exempt (s. 6(1)(c)).")
    if req_bool(args, "non_profit_society", default=False):
        found.append("non_profit_society")
    if found:
        notes.append("The exemption applies where the Collector of Stamp Revenue is satisfied of the facts (s. 6(1)).")
    return found


def _quarter_end(day: dt.date) -> dt.date:
    last_month = (day.month + 2) // 3 * 3
    return dt.date(day.year, last_month, 31 if last_month in (3, 12) else 30)


def _hotel_stay(args: dict[str, Any]) -> dict[str, Any]:
    facts = load_fact_json(HOTEL_FILE)
    check_in = _date(args, "check_in_date")
    raw = args["nightly_charges_cents"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_NIGHTS:
        raise ValueError(f"nightly_charges_cents must list 1 to {MAX_NIGHTS} nights.")
    charges = [req_int({"nightly_charges_cents": c}, "nightly_charges_cents", max_val=MAX_CENTS) for c in raw]
    rooms = req_int(args, "rooms_booked", default=1, min_val=1, max_val=MAX_ROOMS)
    notes: list[str] = []
    exemptions = _hotel_exemptions(args, facts, notes)
    long_term = len(charges) >= facts["long_term_nights"]
    if long_term:
        exemptions.append("long_term_stay")
        notes.append("The IRD does not charge the tax on 28 or more consecutive nights in the same hotel, even with a "
                     "change of room. This is its published practice. The Ordinance does not state the 28 nights.")

    quarters: dict[str, dict[str, Any]] = {}
    low_nights = 0
    for offset, charge in enumerate(charges):
        night = check_in + dt.timedelta(days=offset)
        rate = _rate_bps(facts, night)
        row = quarters.setdefault(_quarter_end(night).isoformat(), {
            "nights": 0, "rate_bps": rate, "taxable_charges_cents": 0, "tax_cents": 0,
        })
        row["nights"] += 1
        low = charge < facts["minimum_daily_charge_cents"]
        low_nights += low
        if not low and not exemptions and rate:
            row["taxable_charges_cents"] += charge * rooms
            row["tax_cents"] += _nearest_cent(charge * rate, 10_000) * rooms
    if low_nights:
        notes.append("Nights charged at less than HK$15 are exempt (s. 6(1)(a)).")
    if sum(q["tax_cents"] > 0 for q in quarters.values()) > 1:
        notes.append("If the stay was first booked for 28 nights or more and then cut short, the IRD has the hotel include "
                     "the earlier quarter's nights and charges in the return for the quarter of the change.")
    return {
        "rule_id": "cap348.hotel_accommodation_tax",
        "check_in_date": check_in.isoformat(),
        "check_out_date": (check_in + dt.timedelta(days=len(charges))).isoformat(),
        "nights": len(charges),
        "rooms_booked": rooms,
        "exemptions": exemptions,
        "nights_under_minimum_charge": low_nights,
        "total_charges_cents": sum(charges) * rooms,
        "taxable_charges_cents": sum(q["taxable_charges_cents"] for q in quarters.values()),
        "tax_cents": sum(q["tax_cents"] for q in quarters.values()),
        "quarters": [{"quarter_end_date": end, **row} for end, row in quarters.items()],
        "rounding": "Each room night to the nearest cent, half a cent up, because the IRD return ends with the tax per room "
                    "per night. The Ordinance gives no rounding rule.",
        "notes": notes,
        "lean_theorems": list(HOTEL_STAY_LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(HOTEL_FILE)],
    }


def _hotel_return(args: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    facts = load_fact_json(HOTEL_FILE)
    end = _date(args, "quarter_end_date")
    if end != _quarter_end(end):
        raise ValueError("quarter_end_date must be 31 March, 30 June, 30 September or 31 December.")
    rate = _rate_bps(facts, end)
    charges = req_int(args, "taxable_charges_cents", max_val=10**15)
    notes: list[str] = []
    exemptions = _hotel_exemptions(args, facts, notes)
    sent = {key: _date(args, key) for key in ("paid_date", "return_sent_date") if key in args}
    if any(day <= end for day in sent.values()):
        raise ValueError("paid_date and return_sent_date must be after the quarter ends.")
    raw_weather = args.get("severe_weather_dates", [])
    if not isinstance(raw_weather, list) or len(raw_weather) > MAX_WEATHER_DATES:
        raise ValueError(f"severe_weather_dates must list at most {MAX_WEATHER_DATES} dates.")
    weather = {_strict_date(day, "severe_weather_dates") for day in raw_weather}
    required = rate > 0 and not exemptions
    receipt: dict[str, Any] = {
        "rule_id": "cap348.quarterly_return",
        "quarter_end_date": end.isoformat(),
        "rate_bps": rate,
        "exemptions": exemptions,
        "return_required": required,
        "tax_cents": _nearest_cent(charges * rate, 10_000) if required else 0,
        "rounding": "Nearest cent on the total, half a cent up. The Ordinance gives no rounding rule. The return has an "
                    "adjustment line for any difference from the tax worked out for each room night.",
        "notes": notes,
        "fact_provenance": [fact_pin_for(HOTEL_FILE)],
    }
    if not required:
        if not rate:
            notes.append("No payment or return is due for a period with a 0% rate (s. 5(4)).")
        receipt["lean_theorems"] = list(HOTEL_RETURN_LEAN_THEOREMS)
        return receipt

    # s. 5(1): within 14 days after the quarter ends. Cap. 1 s. 71(1)(a) leaves out the quarter's last day.
    nominal = due = end + dt.timedelta(days=facts["return_days"])
    holidays = mcp_server.load_holidays()
    while due.weekday() == 6 or due.isoformat() in holidays or due in weather:
        due += dt.timedelta(days=1)
    receipt.update(day_14=nominal.isoformat(), due_date=due.isoformat())
    if due != nominal:
        receipt["verification_tier"] = "tier1_official_vectors"
        notes.append("Day 14 is a public holiday, Sunday or severe weather day, so the period runs to the next other day "
                     "(Cap. 1 s. 71(1)(b)). The IRD states only 14 calendar days and says it has no power to extend "
                     "the time for the return.")
    late = []
    for key, day in sent.items():
        receipt[key.replace("_date", "_on_time")] = day <= due
        if day > due:
            late.append(key)
    if late:
        receipt["maximum_fine_cents"] = facts["maximum_fine_cents"]
        notes.append("Late payment is an offence by the proprietor and a late return one by the manager, each with a fine "
                     "up to level 4 (s. 5(2) and (3)). A severe weather warning on the last day moves it on, and the "
                     "Collector may agree to defer payment (s. 8(6)).")
    receipt["fact_provenance"].append(fact_pin_for(HOLIDAY_FILE))
    receipt.setdefault("verification_tier", "tier3_lean4_proved")
    mcp_server._apply_holiday_coverage_guard(receipt, (nominal.year, due.year), mcp_server.load_holiday_coverage_years())
    receipt["lean_theorems"] = (
        list(HOTEL_RETURN_LEAN_THEOREMS) if receipt["verification_tier"] == "tier3_lean4_proved" else []
    )
    return receipt


def _departure_exemptions(
    args: dict[str, Any], facts: dict[str, Any], age: int, route: str, departure: dt.date,
) -> tuple[list[str], str | None]:
    """Cap. 140 Sch. 2. Returns the paragraphs that apply and why a transfer paragraph does not."""
    found = ["Sch. 2 para. 11"] if age < facts["taxable_age_years"] else []
    why = None
    if route in ROUTES_WITH_DATE:
        if "arrival_date" not in args:
            raise ValueError(f"arrival_date is required for {route}.")
        arrival = _date(args, "arrival_date")
        if arrival > departure:
            raise ValueError("arrival_date cannot be after departure_date.")
        days = (departure - arrival).days
        wider = arrival.isoformat() >= facts["wider_transfer_from"]
        if route == "by_air":
            if days <= (facts["transfer_days"] if wider else 0):
                found.append("Sch. 2 para. 2A")
            else:
                why = "departs_too_long_after_arrival" if wider else "arrived_before_2025_10_01_and_left_on_another_day"
        else:
            if "left_by_land_or_sea" not in args:
                raise ValueError("left_by_land_or_sea is required for by_land_or_sea.")
            left = req_bool(args, "left_by_land_or_sea", default=False)
            if not wider:
                why = "entered_before_2025_10_01"
            elif days > facts["transfer_days"]:
                why = "departs_too_long_after_arrival"
            elif left:
                why = "left_by_land_or_sea_on_departure_day_or_day_before"
            else:
                found.append("Sch. 2 para. 2B")
    elif "arrival_date" in args:
        raise ValueError("arrival_date is only for by_air and by_land_or_sea.")
    if route != "by_land_or_sea" and "left_by_land_or_sea" in args:
        raise ValueError("left_by_land_or_sea is only for by_land_or_sea.")
    paragraph = {"airside_transit": "Sch. 2 para. 1 or 2", "restricted_area_transfer": "Sch. 2 para. 12",
                 "other_listed_class": "Sch. 2 paras. 3-8 or 10"}.get(route)
    if paragraph:
        found.append(paragraph)
    return found, why


def _departure(args: dict[str, Any]) -> dict[str, Any]:
    facts = load_fact_json(DEPARTURE_FILE)
    bought = _date(args, "ticket_purchase_date")
    departure = _date(args, "departure_date")
    if bought.isoformat() < facts["rates"][0]["from"] or departure.isoformat() < facts["schedule_2_from"]:
        raise ValueError(f"Covers tickets bought from {facts['rates'][0]['from']} for departures from "
                         f"{facts['schedule_2_from']}.")
    if bought > departure:
        raise ValueError("ticket_purchase_date cannot be after departure_date.")
    age = req_int(args, "age_years", max_val=130)
    route = req_enum(args, "arrival_route", ROUTES)
    stayed = req_bool(args, "did_not_depart", default=False)
    exemptions, why = _departure_exemptions(args, facts, age, route, departure)

    def amount_on(day: dt.date) -> int:
        return int(next(r for r in reversed(facts["rates"]) if day.isoformat() >= r["from"])["amount_cents"])

    amount, on_departure = amount_on(bought), amount_on(departure)
    payable = 0 if exemptions or stayed else amount
    notes: list[str] = []
    receipt: dict[str, Any] = {
        "rule_id": "cap140.air_passenger_departure_tax",
        "ticket_purchase_date": bought.isoformat(),
        "departure_date": departure.isoformat(),
        "rate_cents": amount,
        "exempt": bool(exemptions),
        "exemption_paragraphs": exemptions,
        "transfer_not_exempt_reason": why,
        "tax_cents": payable,
        "refundable_if_paid_cents": amount - payable,
        "notes": notes,
        "fact_provenance": [fact_pin_for(DEPARTURE_FILE)],
    }
    if stayed:
        receipt["refund_from"] = "airline_or_agent"
        notes.append("Tax paid for a flight the passenger did not take is refunded in full by the operator (s. 14(1)).")
    elif exemptions:
        transfer = route == "restricted_area_transfer"
        opened = facts["refund_platform_restricted_area_from" if transfer else "refund_platform_from"]
        platform = departure.isoformat() >= opened
        receipt["refund_from"] = (
            "airport_authority_platform" if platform
            else "airport_authority" if departure.isoformat() >= facts["refund_platform_from"]
            else "airport_authority_or_civil_aviation_department"
        )
        receipt["refund_days_from_departure"] = facts["refund_days"]
        notes.append("If the tax was paid with the ticket, apply within 28 calendar days from the departure flight"
                     + (" at www.apdtrefund.hk" if platform else "") + ". This limit is administrative. Airlines may leave "
                     "the tax off connecting tickets.")
    if route == "other_listed_class" and exemptions:
        notes.append("Exempt only if a class in Sch. 2 paras. 3 to 8 or 10 fits in full. The tool does not check it. "
                     "Paras. 5, 8 and 10 need a certificate or evidence of status.")
    if route == "by_land_or_sea" and why:
        notes.append("Use by_air instead if the passenger also arrived in Hong Kong on a flight scheduled to land on the "
                     "departure day or the day before. Land or sea trips in between do not affect "
                     "that exemption (Sch. 2 para. 2A).")
    if amount != on_departure:
        receipt["schedule_1_amount_on_departure_cents"] = on_departure
        receipt["verification_tier"] = "tier1_official_vectors"
        receipt["lean_theorems"] = []
        notes.append("The Government applies HK$120 to tickets bought before 2025-10-01 whatever the flight date. "
                     "Neither Cap. 140 nor Ord. No. 22 of 2025 says which date fixes the rate, and Schedule 1 has said "
                     "HK$200 since 2025-10-01. No published rule was found on the rate for tickets changed after "
                     "2025-09-30.")
    else:
        receipt["lean_theorems"] = list(DEPARTURE_LEAN_THEOREMS)
    return receipt


def handle_hk_hat_apdt_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    fields, required = _FIELDS[mode]
    if arguments.keys() - fields.keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode} mode.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in required if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode} mode: {', '.join(missing)}.")
    evaluate = {"hotel_stay": _hotel_stay, "hotel_return": _hotel_return, "departure": _departure}[mode]
    return {"ok": True, "mode": mode, "verification_tier": "tier3_lean4_proved", **evaluate(arguments)}


HANDLERS = {TOOL: handle_hk_hat_apdt_eval}
