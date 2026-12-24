"""Land registration (Cap. 128 and Cap. 128B): which registered document comes first, and the registration fee."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_land_registration_eval"
FACT_FILE = "facts/cap128_land_registration.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
STATUTORY_CUTOFFS = {
    "cap128b_registration_fees_phase_1": "2025-07-16",
    "cap128b_registration_fees_phase_2": "2026-07-01",
    "cap128b_registration_fees_phase_3": "2027-07-01",
}

LAST_DATE = "2099-12-31"
MAX_CENTS = 10**13
MAX_DOCUMENTS = 20
SATURDAY, SUNDAY = 5, 6
NOMINAL_BELOW_CENTS = 10_000
TIER1, TIER2 = "tier1_official_vectors", "tier2_boundary_swept"
MODES = ("priority", "fee")

INSTRUMENT, JUDGMENT = "deed_or_other_instrument", "judgment_or_order"
NEXT_DAY = ("charging_order", "lis_pendens")  # s. 5A
DOCUMENT_TYPES = (INSTRUMENT, JUDGMENT, *NEXT_DAY)

# Each kind of registration: the item in the Schedule to Cap. 128B, and the fields that apply to it.
FEE_TYPES: dict[str, tuple[int, tuple[str, ...]]] = {
    "transfer_mortgage_or_release": (1, ("consideration_cents", "no_or_nominal_consideration", "property_value_cents")),
    "agreement_for_sale_or_mortgage": (2, ()),
    "lease": (3, ()),
    "deed_of_mutual_covenant": (4, ("property_units",)),
    "court_probate_or_other": (5, ()),
    "transfer_of_mortgages": (6, ("mortgages_transferred",)),
    "withheld_document_returned": (7, ("collected_date",)),
}

_DAY = {"type": "string", "format": "date"}
_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_COUNT = {"type": "integer", "minimum": 1, "maximum": 1_000_000}
_FIELDS: dict[str, dict[str, Any]] = {
    "priority": {
        "documents": {
            "type": "array", "minItems": 1, "maxItems": MAX_DOCUMENTS,
            "description": "The documents affecting the same property. The receipt refers to them by position, starting from 1.",
            "items": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string", "enum": list(DOCUMENT_TYPES),
                        "description": "deed_or_other_instrument: an agreement for sale and purchase, assignment, mortgage, lease or other "
                                       "written instrument. lis_pendens: a pending court action about the land, or a bankruptcy petition. "
                                       "judgment_or_order: any other judgment or court order affecting the land, but not a charging order.",
                    },
                    "document_date": {
                        **_DAY,
                        "description": "Required for the first two types. For an instrument, the date it was executed (for a floating "
                                       "charge, the date the certificate of crystallization was signed). For a judgment, the date it was "
                                       "entered up or recorded.",
                    },
                    "registration_date": {
                        **_DAY,
                        "description": "The registration date shown on the land register, which is the date of delivery and not the date "
                                       "the Land Registry finished its work. For a charging order made absolute, use the registration date "
                                       "of the order nisi if that was registered. Omit if not registered.",
                    },
                },
                "required": ["type"],
                "additionalProperties": False,
            },
        },
    },
    "fee": {
        "registration_type": {
            "type": "string", "enum": list(FEE_TYPES),
            "description": "transfer_mortgage_or_release: an assignment, mortgage, charge, reassignment, release, assent or deed of gift. "
                           "agreement_for_sale_or_mortgage: including a preliminary agreement. lease: also an agreement for a lease, a "
                           "renewal or a surrender. deed_of_mutual_covenant: also a sub-deed or supplemental deed. court_probate_or_other: "
                           "a judgment, charging order, lis pendens, probate, letters of administration or any document not listed here. "
                           "transfer_of_mortgages: a lender transfers existing mortgages to another. withheld_document_returned: the "
                           "extra fee for sending back a document that the Land Registry withheld.",
        },
        "received_date": {
            **_DAY,
            "description": "The date the Land Registry receives the document, from 1997-07-01. For withheld_document_returned, the date "
                           "it is sent back, from 2005-02-12.",
        },
        "received_after_1_30_pm": {
            "type": "boolean",
            "description": "True if it was received after 1.30 p.m. that day. It then counts as received on the next day the Land "
                           "Registry is open. Not for withheld_document_returned.",
        },
        "consideration_cents": {
            **_CENTS,
            "description": "For transfer_mortgage_or_release: the consideration stated in the document, in HK cents. For a mortgage, the "
                           "amount secured.",
        },
        "no_or_nominal_consideration": {
            "type": "boolean",
            "description": "For transfer_mortgage_or_release, in place of consideration_cents: true if the document states no amount, or "
                           "only a nominal one such as HK$1. Examples are a gift, an assent, and a mortgage for all moneys.",
        },
        "property_value_cents": {
            **_CENTS,
            "description": "Only with no_or_nominal_consideration: the value of the property, or of the share affected, in HK cents. Used "
                           "to test for a refund.",
        },
        "property_units": {**_COUNT, "description": "For deed_of_mutual_covenant: the number of property units under it."},
        "mortgages_transferred": {**_COUNT, "description": "For transfer_of_mortgages: how many mortgages or charges the document transfers."},
        "collected_date": {
            **_DAY,
            "description": "For withheld_document_returned: the date the document was collected from the Land Registry or, if it was sent "
                           "back by post, the postmark date or the date it was handed to the courier.",
        },
    },
}
_REQUIRED = {"priority": ["documents"], "fee": ["registration_type", "received_date"]}

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong Land Registry rules under Cap. 128 and Cap. 128B. priority: ranks deeds, judgments, charging orders and lis "
                   "pendens on the same property by date, with the one-month rule in s. 5 and the next-day rule for charging orders and "
                   "lis pendens in s. 5A. fee: the registration fee, including the rises on 16 July 2025, 1 July 2026 and 1 July 2027. "
                   "Amounts are in HK cents.",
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


def _date(raw: Any, field: str, first: str) -> date:
    day = req_iso_date(raw, field)
    if not first <= raw <= LAST_DATE:
        raise ValueError(f"{field} must use YYYY-MM-DD and be from {first} to {LAST_DATE}.")
    return day


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _add_months(day: date, months: int) -> date:
    """The same day of a later month, or the last day of that month if it is shorter."""
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


_SECTIONS = {"document_date": "5", "registration_date": "3(1)", "day_after_registration": "5A", "not_registered": "3(2)"}


# --- Priority --------------------------------------------------------------------------------------


def _read_documents(raw: Any, first: str) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_DOCUMENTS:
        raise ValueError(f"documents must be a list of 1 to {MAX_DOCUMENTS} documents.")
    found = []
    for number, item in enumerate(raw, start=1):
        if not isinstance(item, dict) or item.keys() - {"type", "document_date", "registration_date"}:
            raise ValueError(f"Document {number} may have only type, document_date and registration_date.")
        if any(value is None for value in item.values()):
            raise ValueError("Omit optional fields instead of passing null.")
        kind = req_enum(item, "type", DOCUMENT_TYPES)
        made = _date(item["document_date"], "document_date", first) if "document_date" in item else None
        registered = _date(item["registration_date"], "registration_date", first) if "registration_date" in item else None
        if not made and kind not in NEXT_DAY:
            raise ValueError(f"Document {number} needs document_date.")
        if made and registered and registered < made:
            raise ValueError(f"Document {number} has a registration_date before its document_date.")
        found.append({"position": number, "type": kind, "made": made, "registered": registered})
    return found


def _order(keys: dict[int, tuple[date, int]]) -> list[list[int]]:
    """Positions grouped by priority, first to last. Documents in one group have the same priority date."""
    return [[p for p, key in keys.items() if key == wanted] for wanted in sorted(set(keys.values()))]


def _priority(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    from hk_rules_mcp import mcp_server

    rule = facts["priority"]
    documents = _read_documents(args["documents"], rule["law_from"])
    holidays, covered = mcp_server.load_holidays(), mcp_server.load_holiday_coverage_years()

    def closed(day: date) -> bool:
        return day.weekday() == SUNDAY or day.isoformat() in holidays

    keys: dict[int, tuple[date, int]] = {}
    other_keys: dict[int, tuple[date, int]] = {}
    rows, doubtful, unchecked = [], [], []
    for doc in documents:
        position, made, registered = doc["position"], doc["made"], doc["registered"]
        next_day = doc["type"] in NEXT_DAY
        last = open_day = in_time = starts = lapses = None
        basis = "not_registered"
        if not next_day:
            last = _add_months(made, rule["relation_back_months"])
            open_day = last
            while closed(open_day) or open_day.weekday() == SATURDAY:
                open_day -= timedelta(days=1)
            if last.year not in covered or open_day.year not in covered:
                open_day = None
        if registered:
            if next_day:
                starts, basis = registered + timedelta(days=rule["court_document_days_after_registration"]), "day_after_registration"
            else:
                in_time = registered <= last
                starts, basis = (made, "document_date") if in_time else (registered, "registration_date")
            # A charging order or lis pendens has priority from the start of its day, so it comes before anything else dated that day.
            keys[position] = other_keys[position] = (starts, 0 if next_day else 1)
            if in_time is False:
                moved = last
                while closed(moved):
                    moved += timedelta(days=1)
                if registered <= moved:
                    doubtful.append(position)
                    other_keys[position] = (made, 1)
                elif {last.year, moved.year} - covered and (registered - last).days <= 7:
                    unchecked.append(position)
            if doc["type"] != INSTRUMENT:
                lapses = _add_months(registered, 12 * rule["registration_lasts_years"])
        rows.append({
            "position": position,
            "type": doc["type"],
            "document_date": _iso(made),
            "registration_date": _iso(registered),
            "last_day_to_relate_back": _iso(last),
            "last_open_day_to_relate_back": _iso(open_day),
            "registered_within_one_month": in_time,
            "priority_date": _iso(starts),
            "priority_from": basis,
            "section": "16" if doc["type"] == "lis_pendens" and not registered else _SECTIONS[basis],
            "rank": None,
            "tied_with": [],
            "registration_lapses_after": _iso(lapses),
        })
    order, other = _order(keys), _order(other_keys)
    for rank, group in enumerate(order, start=1):
        for position in group:
            rows[position - 1].update(rank=rank, tied_with=[p for p in group if p != position])

    latest = max((day for doc in documents for day in (doc["made"], doc["registered"]) if day), default=None)
    lapsed = [row["position"] for row in rows
              if latest and row["registration_lapses_after"] and row["registration_lapses_after"] < latest.isoformat()]
    # A deed made before a creditor's document but ranked after it: the owner may have had nothing left to charge.
    overtaken = sorted({
        row["position"] for row in rows for creditor in rows
        if row["type"] == INSTRUMENT and creditor["type"] != INSTRUMENT and creditor["rank"]
        and (row["rank"] is None or row["rank"] > creditor["rank"]) and row["document_date"] < creditor["priority_date"]
    })
    notes = [
        "This ranks by date only and assumes that each document is valid and affects the same land. A court first asks what interest each "
        "document gave, and only then who comes first. An interest that is not in writing cannot be registered and is not ranked here.",
    ]
    if overtaken:
        notes.append(
            f"Document {', '.join(map(str, overtaken))} was made before a court document that comes ahead of it by date, or it is not "
            "registered. The date order may not decide this. If the owner had already parted with the property, there may have been nothing "
            "left for the court document to affect.")
    if any(row["priority_from"] == "not_registered" for row in rows):
        notes.append(
            "A document that is not registered has no rank. It is void against a later buyer or lender who gave value in good faith "
            "(s. 3(2)), even one who knew of it (s. 4). The exceptions are genuine leases at full market rent for up to 3 years, and "
            "regulated tenancies. An instrument or judgment can still be registered. If that is done by last_day_to_relate_back, its "
            "priority goes back to its own date. An unregistered lis pendens does not bind a buyer or lender (s. 16).")
    if any(len(group) > 1 for group in order):
        notes.append("Documents with the same rank have the same priority date. Sections 3, 5 and 5A do not say which of them comes first.")
    if any(row["registration_lapses_after"] for row in rows):
        notes.append("Registration of a judgment, order or lis pendens ends 5 years after it was registered unless it is registered again "
                     "(s. 17). registration_lapses_after is the last day to do this.")
    if lapsed:
        notes.append(f"The 5 years for document {', '.join(map(str, lapsed))} ended before the latest date given. The ranking assumes that "
                     "it was registered again in time.")
    if doubtful:
        notes.append(
            f"Document {', '.join(map(str, doubtful))} was registered late, but the last day of its month was a Sunday or public holiday. "
            "The ranking does not extend the month, because the Court of Appeal has said that Cap. 1 s. 71(1)(b) extends periods of days, "
            "not months (CACV 220/2000, not needed for its decision). If the month were extended, priority_order_if_extended would apply.")
    if unchecked:
        notes.append(f"Document {', '.join(map(str, unchecked))} was registered up to 7 days late, in a year whose public holidays are not "
                     "on file. Check whether the last day of its month was a public holiday.")
    return {
        "rule_id": "cap128.priority",
        "documents": rows,
        "priority_order": order,
        "priority_order_if_extended": other if doubtful else None,
        "month_note": "last_day_to_relate_back is the same day of the next month, or the last day of that month if it is shorter. "
                      "last_open_day_to_relate_back is the last weekday in it that is not a public holiday, and is null if those holidays are "
                      "not on file. A document must reach the Land Registry by 1.30 p.m. to count for that day."
                      if any(row["last_day_to_relate_back"] for row in rows) else None,
        "notes": notes,
        "verification_tier": TIER1 if doubtful or unchecked or lapsed or overtaken else TIER2,
    }, any(row["last_day_to_relate_back"] for row in rows)


# --- Fee -------------------------------------------------------------------------------------------


def _fee(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    rule = facts["fees"]
    kind = req_enum(args, "registration_type", tuple(FEE_TYPES))
    item, own = FEE_TYPES[kind]
    returned = item == 7
    own = own if returned else (*own, "received_after_1_30_pm")
    wrong = args.keys() - {"mode", *_REQUIRED["fee"], *own}
    if wrong:
        raise ValueError(f"{', '.join(sorted(wrong))} does not apply to {kind}.")
    received = _date(args["received_date"], "received_date", rule["law_from"])
    # Only the fee period depends on this, and each one starts on or just after a working day, so the next calendar day will do.
    counted = received + timedelta(days=1) if req_bool(args, "received_after_1_30_pm", default=False) else received
    phases = rule["phases"]
    index = max(i for i, phase in enumerate(phases) if phase["from"] <= counted.isoformat())
    refund = None
    notes = []

    def sum_for(phase: dict[str, Any]) -> tuple[int, str]:
        """The fee under one set of rates, and the exact item."""
        if item == 1:
            low = not nominal and consideration <= rule["consideration_limit_cents"]
            return (phase["item_1a_cents"], "1(a)") if low else (phase["item_1b_cents"], "1(b)")
        if item == 4:
            small = req_int(args, "property_units", min_val=1, max_val=1_000_000) <= rule["item_4"]["unit_limit"]
            return (rule["item_4"]["up_to_limit_cents"], "4(a)") if small else (rule["item_4"]["above_limit_cents"], "4(b)")
        if item == 6:
            count, size = req_int(args, "mortgages_transferred", min_val=1, max_val=1_000_000), rule["item_6_mortgages_per_unit"]
            return (count + size - 1) // size * phase["item_6_cents"], "6"
        return phase["items_2_3_5_cents"], str(item)

    if returned:
        if "collected_date" not in args:
            raise ValueError("withheld_document_returned needs collected_date.")
        collected = _date(args["collected_date"], "collected_date", rule["item_7"]["law_from"])
        if collected > received:
            raise ValueError("collected_date is after received_date.")
        # The first period starts on the day of collection itself, and a part of a period counts in full.
        periods = (received - collected).days // rule["item_7"]["period_days"] + 1
        notes.append("This is on top of the fee already paid. It is HK$200 for each period of 28 days, or part of one, and the day of "
                     "collection is the first day. If the document is then accepted, its registration date is the day it was first "
                     "delivered.")
        return {
            "rule_id": "cap128b.fee", "registration_type": kind, "schedule_item": "7", "received_date": received.isoformat(),
            "periods_of_28_days": periods, "fee_cents": periods * rule["item_7"]["cents_per_period"],
            "last_day_at_this_fee": (collected + timedelta(days=periods * rule["item_7"]["period_days"] - 1)).isoformat(),
            "notes": notes, "verification_tier": TIER2,
        }, False

    nominal, consideration = False, 0
    if item == 1:
        nominal = req_bool(args, "no_or_nominal_consideration", default=False)
        if nominal == ("consideration_cents" in args):
            raise ValueError("Supply either consideration_cents or no_or_nominal_consideration: true.")
        if "property_value_cents" in args and not nominal:
            raise ValueError("property_value_cents needs no_or_nominal_consideration: true.")
        if not nominal:
            consideration = req_int(args, "consideration_cents", max_val=MAX_CENTS)
            if consideration < NOMINAL_BELOW_CENTS:
                raise ValueError("consideration_cents is below HK$100. For no or nominal consideration, use "
                                 "no_or_nominal_consideration: true instead, as the fee then differs.")
    elif own[:-1] and own[0] not in args:
        raise ValueError(f"{kind} needs {own[0]}.")
    now = phases[index]
    fee, exact_item = sum_for(now)
    upcoming = phases[index + 1] if index + 1 < len(phases) else None
    if nominal:
        notes.append("With no or nominal consideration, the Land Registry charges the higher fee. It will consider a refund of the "
                     "difference on proof that the property is worth HK$750,000 or less, such as a current valuation report from an "
                     "estate surveyor.")
        if "property_value_cents" in args:
            worth = req_int(args, "property_value_cents", max_val=MAX_CENTS)
            refund = fee - now["item_1a_cents"] if worth <= rule["consideration_limit_cents"] else 0
    if index and exact_item[0] != "4":
        notes.append(f"These fees apply to documents received from {now['from']}, and also to those received after 1.30 p.m. on the day "
                     "before." + ("" if upcoming else " The Land Registry had not yet announced the arrangements for 1 July 2027 in "
                                  "December 2026, so this assumes the same cut-off as in 2025 and 2026. The fees are already enacted "
                                  "(L.N. 79 of 2025), but could still be amended."))
    return {
        "rule_id": "cap128b.fee",
        "registration_type": kind,
        "schedule_item": exact_item,
        "received_date": received.isoformat(),
        "fee_cents": fee,
        "fee_period_from": None if item == 4 else now["from"],
        "possible_refund_cents": refund,
        "next_change_date": upcoming["from"] if upcoming and item != 4 else None,
        "fee_after_next_change_cents": sum_for(upcoming)[0] if upcoming and item != 4 else None,
        "scope_note": "This is the fee to register one document. It does not include stamp duty, legal costs or search fees.",
        "notes": notes,
        "verification_tier": TIER2,
    }, False


_EVALUATORS = {"priority": _priority, "fee": _fee}


def handle_hk_land_registration_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - {"mode", *_FIELDS[mode]}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    facts = load_fact_json(FACT_FILE)
    result, uses_holidays = _EVALUATORS[mode](arguments, facts)
    dates = [arguments.get("received_date", "")]
    for document in arguments.get("documents", []):
        dates += [document.get("document_date", ""), document.get("registration_date", "")]
    if max(dates) >= facts["title_registration_expected_from"]:
        result["notes"].append(
            "The Government plans to start title registration (Cap. 585) in the first half of 2027 for land first granted after it starts. "
            "Cap. 128 does not cover that land. Check whether it has started and applies to this property.")
    return {
        "ok": True, "mode": mode, **result,
        "fact_provenance": [fact_pin_for(FACT_FILE), *([fact_pin_for(HOLIDAY_FILE)] if uses_holidays else [])],
    }


HANDLERS = {TOOL: handle_hk_land_registration_eval}
