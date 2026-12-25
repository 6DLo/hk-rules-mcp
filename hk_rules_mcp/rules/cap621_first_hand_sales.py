"""First-hand home sales (Cap. 621): deposit and signing time limits, notice periods before a sale, and the Register of Transactions."""

from __future__ import annotations

import re
from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_first_hand_sales_eval"
FACT_FILE = "facts/cap621_first_hand_sales.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
STATUTORY_CUTOFFS = {"cap621_first_hand_sales_commencement": "2013-04-29"}

AGREEMENT_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap621.FirstHandSales.cap621_deposit_exact_5_percent",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_deposit_monotone",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_stated_deposit_iff_5_percent",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_in_time_exact",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_agreement_terminated_forfeiture_and_bar",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_agreement_signed_or_owner_late_no_forfeiture",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_agreement_exempt_not_covered",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_working_days_valid_and_strictly_increasing",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_buyer_last_lt_owner_last",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_sale_type_exclusions_monotone",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_holiday_stepdown_honesty",
)
DOCUMENTS_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap621.FirstHandSales.cap621_doc_min_days_exact",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_all_true_exact",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_usable_until_bounds",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_documents_ready_implies_needed_in_time",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_documents_exempt_no_requirements",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_sale_type_exclusions_monotone",
)
REGISTER_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap621.FirstHandSales.cap621_register_preliminary_two_entries",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_register_other_events_one_working_day",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_register_exempt_empty_entries",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_working_days_valid_and_strictly_increasing",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_sale_type_exclusions_monotone",
    "HKRules.Rules.Cap621.FirstHandSales.cap621_holiday_stepdown_honesty",
)
_MODE_LEAN_THEOREMS: dict[str, tuple[str, ...]] = {
    "agreement": AGREEMENT_LEAN_THEOREMS,
    "documents": DOCUMENTS_LEAN_THEOREMS,
    "register": REGISTER_LEAN_THEOREMS,
}

LAST_DATE = "2099-12-31"
MAX_CENTS = 10**13
MAX_WEATHER_DATES = 60
SATURDAY = 5
MODES = ("agreement", "documents", "register")
DOCUMENTS = ("sales_brochure", "price_list", "sales_arrangements")

# What each kind of sale leaves out of Part 2 (ss. 63 to 67), and why.
_ALL_BUT_REGISTER = frozenset({*DOCUMENTS, "agreement"})
SALE_TYPES: dict[str, tuple[frozenset[str], str]] = {
    "ordinary": (frozenset(), ""),
    "tender_or_auction": (frozenset({"price_list"}), "s. 67: no price list is needed for a sale by tender or auction."),
    "sitting_tenant": (
        frozenset({"price_list", "sales_arrangements"}),
        "s. 66: for a tenant of at least one year, no price list or sales arrangements are needed, nor a sales brochure if the tenant "
        "agrees in writing. The vendor must give the tenant a vendor's information form (s. 66(4)).",
    ),
    "whole_building": (_ALL_BUT_REGISTER, "s. 63: every flat in the building, or every house, goes to one buyer under one agreement."),
    "group_company_or_family": (_ALL_BUT_REGISTER, "s. 64: the buyer is a company in the same group, or an immediate family member."),
    "housing_authority": (_ALL_BUT_REGISTER | {"register"}, "s. 65: the Housing Authority constructed the development."),
}
# Event: the subsection of s. 59, and what the vendor must enter.
EVENTS = {
    "preliminary_agreement_signed": (
        "59(2)(a)", "The property, any parking space sold with it, date, price, payment terms and whether the buyer is a related party."),
    "agreement_signed": ("59(2)(b)", "The date of the agreement, and any change in whether the buyer is a related party."),
    "agreement_signed_without_preliminary": (
        "59(3)", "The property, any parking space sold with it, date, price, payment terms and whether the buyer is a related party."),
    "agreement_terminated": ("59(5)", "The date of termination."),
    "price_revised": ("59(4)", "The details and date of the revision."),
}

_DAY = {"type": "string", "format": "date"}
_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_WEATHER = {
    "type": "array", "maxItems": MAX_WEATHER_DATES, "items": _DAY,
    "description": "For agreement and register. Dates with a gale (No. 8 or above) or black rainstorm warning in force for any part of "
                   "the day, even at night. They are not working days. Saturdays, Sundays and public holidays are already left out.",
}

_FIELDS: dict[str, dict[str, Any]] = {
    "agreement": {
        "preliminary_agreement_date": {
            **_DAY, "description": "The date the buyer and the owner entered into the preliminary agreement, from 2013-04-29.",
        },
        "price_cents": {
            **_CENTS, "minimum": 100, "multipleOf": 100,
            "description": "The purchase price in the preliminary agreement, after any discount, in HK cents. Whole dollars only.",
        },
        "stated_deposit_cents": {
            **_CENTS, "description": "Only to test it: the preliminary deposit that the preliminary agreement asks for, in HK cents.",
        },
        "buyer_signed_date": {
            **_DAY, "description": "The date the buyer signed the formal agreement for sale and purchase. Omit if not signed.",
        },
        "owner_signed_date": {
            **_DAY, "description": "The date the owner signed the formal agreement. Omit if not signed. Needs buyer_signed_date.",
        },
        "assessment_date": {
            **_DAY,
            "description": "The date to judge a missing signature. Without it, a missing signature is taken as not yet late.",
        },
    },
    "documents": {
        "sale_date": {
            **_DAY,
            "description": "A date on which the property is sold or offered for sale, from 2013-04-29. Inviting offers counts. For a "
                           "tender, the first day on which tenders are accepted.",
        },
        "tenant_agreed_no_brochure": {
            "type": "boolean",
            "description": "Required for sitting_tenant, and only then: the tenant agreed in writing that the sales brochure rules do "
                           "not apply.",
        },
        "brochure_first_full_day": {
            **_DAY,
            "description": "The first day on which the sales brochure was available all day, from midnight, both as free hard copies "
                           "and on the website. If it came out during a day, give the next day. An updated brochure does not restart "
                           "the 7 days if an earlier version was available without a break until then.",
        },
        "brochure_checked_date": {
            **_DAY,
            "description": "The date the sales brochure used on sale_date was printed or, if later, last examined.",
        },
        "earlier_brochure_checked_date": {
            **_DAY,
            "description": "Only if that brochure replaced an earlier version during the 7 days before sale_date or on it: the date the "
                           "earlier version was printed or, if later, last examined. Needs updated_brochure_first_full_day. If the "
                           "update came out during sale_date itself, leave both out and give brochure_checked_date for the version "
                           "offered at the start of that day.",
        },
        "updated_brochure_first_full_day": {
            **_DAY,
            "description": "With earlier_brochure_checked_date: the first full day on which the brochure used on sale_date was offered in "
                           "place of the earlier version.",
        },
        "price_list_first_full_day": {
            **_DAY,
            "description": "As for the brochure: the first full day for the price list that sets this property's current price. A "
                           "revised price restarts the 3 days for that property only. Until they are over, it may still be sold at "
                           "the price in the earlier list.",
        },
        "sales_arrangements_first_full_day": {
            **_DAY,
            "description": "As for the brochure: the first full day for the sales arrangements covering this property on sale_date. A "
                           "change to its arrangements, such as a new place of sale, restarts the 3 days.",
        },
    },
    "register": {
        "event": {
            "type": "string", "enum": list(EVENTS),
            "description": "agreement means the formal agreement for sale and purchase. agreement_signed: one that follows a "
                           "preliminary agreement. price_revised: a change after the sale that s. 35(2) allows.",
        },
        "event_date": {
            **_DAY,
            "description": "The date of the event, from 2013-04-29. For a formal agreement, the date the owner entered into it, not an "
                           "earlier signature by the buyer.",
        },
        "event_time": {
            "type": "string", "pattern": "^([01][0-9]|2[0-3]):[0-5][0-9]$",
            "description": "Only for preliminary_agreement_signed: the time it was entered into, as HH:MM on a 24-hour clock.",
        },
    },
}
_REQUIRED = {
    "agreement": ["preliminary_agreement_date", "price_cents"],
    "documents": ["sale_date"],
    "register": ["event", "event_date"],
}
_WITH_WEATHER = ("agreement", "register")

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong first-hand (new) residential sales under Cap. 621, not resales: the 5% preliminary deposit, the 5 and 8 "
                   "working days to sign the formal agreement and what a buyer loses by not signing (agreement), how long the sales "
                   "brochure, price list and sales arrangements must be available before a sale (documents), and when the vendor must "
                   "update the Register of Transactions (register). Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES)
                               + " Fields of another mode are rejected.",
            },
            "sale_type": {
                "type": "string", "enum": list(SALE_TYPES),
                "description": "ordinary: none of the others applies. sitting_tenant: the buyer has rented that property for at least "
                               "one year without a break up to the sale. whole_building: one buyer takes every flat in a building, "
                               "or every house in the development or phase, under a single agreement. group_company_or_family: a company "
                               "sells to its subsidiary, its holding company or another subsidiary of that holding company, or a "
                               "person to a spouse, parent, child, sibling, grandparent or grandchild. A company that is only partly "
                               "owned and not a subsidiary, or a director or manager of the vendor, does not count. "
                               "housing_authority: only for developments built by the Housing Authority, not those of the Housing "
                               "Society or the Urban Renewal Authority. If more than one applies, use the first that fits of "
                               "housing_authority, whole_building or group_company_or_family, sitting_tenant, tender_or_auction.",
            },
            **{key: schema for fields in _FIELDS.values() for key, schema in fields.items()},
            "severe_weather_dates": _WEATHER,
        },
        "required": ["mode", "sale_type"],
        "additionalProperties": False,
    },
}]

SCOPE_NOTE = (
    "For first-hand homes only (s. 10): no preliminary agreement, agreement or assignment has been made before, apart from one that was "
    "terminated or is disregarded under s. 11. Also outside the Ordinance: a completed development or phase where at least 95% of the "
    "homes have been let for 36 months or more in total, and a single building with a Cap. 121 certificate of exemption."
)

_Result = tuple[dict[str, Any], "list[date]"]


def _date(raw: Any, field: str, facts: dict[str, Any] | None = None) -> date:
    """A date up to LAST_DATE and, if `facts` is given, from the day the Ordinance took effect."""
    day = req_iso_date(raw, field)
    if day.isoformat() != raw or raw > LAST_DATE:
        raise ValueError(f"{field} must use YYYY-MM-DD and be no later than {LAST_DATE}.")
    if facts and raw < facts["law_from"]:
        raise ValueError(f"{field} must be on or after {facts['law_from']}, when Cap. 621 took effect.")
    return day


def _optional(args: dict[str, Any], field: str, facts: dict[str, Any] | None = None) -> date | None:
    return _date(args[field], field, facts) if field in args else None


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _weather(args: dict[str, Any]) -> set[str]:
    raw = args.get("severe_weather_dates", [])
    if not isinstance(raw, list) or len(raw) > MAX_WEATHER_DATES:
        raise ValueError(f"severe_weather_dates must be a list of at most {MAX_WEATHER_DATES} dates.")
    return {_date(day, "severe_weather_dates").isoformat() for day in raw}


def _working_days(args: dict[str, Any], start: date, count: int) -> tuple[list[date], dict[str, Any]]:
    """The first `count` working days after `start` (s. 2(1)), and what the receipt says about the days left out."""
    from hk_rules_mcp import mcp_server

    warned, holidays = _weather(args), mcp_server.load_holidays()
    found: list[date] = []
    skipped, day = [], start
    while len(found) < count:
        day += timedelta(days=1)
        iso = day.isoformat()
        if day.weekday() >= SATURDAY:
            continue
        if iso in holidays or iso in warned:
            skipped.append({"date": iso, "reason": "public_holiday" if iso in holidays else "severe_weather_warning"})
        else:
            found.append(day)
    return found, {
        "weekdays_not_counted": skipped,
        "working_day_note": "Saturdays, Sundays, public holidays, and days with a gale (No. 8 or above) or black rainstorm warning for any "
                            "part of the day are not working days (s. 2(1)). " + (
                                "Only the warning dates supplied are left out." if "severe_weather_dates" in args else
                                f"This assumes no such warning from {(start + timedelta(days=1)).isoformat()} to "
                                f"{found[-1].isoformat()}. List any in severe_weather_dates."),
    }


def _in_time(done: date | None, last: date, today: date | None) -> bool | None:
    """Whether a step was done by `last`. None if it is not done and, as far as we are told, not yet late."""
    if done:
        return done <= last
    return False if today and today > last else None


def _agreement(args: dict[str, Any], facts: dict[str, Any], excluded: frozenset[str]) -> _Result:
    signed = _date(args["preliminary_agreement_date"], "preliminary_agreement_date", facts)
    price = req_int(args, "price_cents", min_val=100, max_val=MAX_CENTS)
    if price % 100:
        raise ValueError("price_cents must be a whole number of dollars, so a multiple of 100.")
    stated = req_int(args, "stated_deposit_cents", max_val=MAX_CENTS) if "stated_deposit_cents" in args else None
    buyer, owner = _optional(args, "buyer_signed_date"), _optional(args, "owner_signed_date")
    today = _optional(args, "assessment_date")
    if owner and not buyer:
        raise ValueError("owner_signed_date needs buyer_signed_date.")
    for field, day in (("buyer_signed_date", buyer), ("owner_signed_date", owner), ("assessment_date", today)):
        if day and day < signed:
            raise ValueError(f"{field} is before preliminary_agreement_date.")
        if day and today and day > today:
            raise ValueError(f"{field} is after assessment_date.")
    days, weather = _working_days(args, signed, facts["owner_signs_within_working_days"])
    buyer_last, owner_last = days[facts["buyer_signs_within_working_days"] - 1], days[-1]
    applies = "agreement" not in excluded
    result: dict[str, Any] = {
        "rule_id": "cap621.agreement",
        "section": "52 and 53",
        "applies": applies,
        "preliminary_agreement_date": signed.isoformat(),
        "price_cents": price,
        "preliminary_deposit_cents": None,
        "stated_deposit_is_5_percent": None,
        "buyer_last_day_to_sign": None,
        "owner_last_day_to_sign": None,
        "status": "not_covered",
        "status_note": None,
        "signing_order_note": None,
        "buyer_in_time": None,
        "owner_in_time": None,
        "deposit_forfeited_cents": None,
        "owner_further_claim_barred": None,
        "owner_late_max_fine_cents": None,
    }
    if not applies:
        return result, []

    deposit = price * facts["preliminary_deposit_percent"] // 100  # Exact, as the price is in whole dollars.
    buyer_in_time = _in_time(buyer, buyer_last, today)
    owner_in_time = _in_time(owner, owner_last, today) if buyer_in_time else None
    if buyer_in_time:
        status = {True: "signed_in_time", False: "owner_late", None: "awaiting_owner"}[owner_in_time]
    else:
        status = "awaiting_buyer" if buyer_in_time is None else "terminated"
    ended = status == "terminated"
    result.update({
        "preliminary_deposit_cents": deposit,
        "stated_deposit_is_5_percent": None if stated is None else stated == deposit,
        "buyer_last_day_to_sign": buyer_last.isoformat(),
        "owner_last_day_to_sign": owner_last.isoformat(),
        "status": status,
        "status_note": "No assessment_date was given, so a missing signature is treated as not yet late."
                       if today is None and status.startswith("awaiting") else None,
        # s. 53 does not say who signs first, so this is not an error.
        "signing_order_note": "The owner's signature is dated before the buyer's. Section 53 sets no order, so each date is tested as "
                              "given. Check that the two dates are not swapped."
                              if buyer and owner and owner < buyer else None,
        "buyer_in_time": buyer_in_time,
        "owner_in_time": owner_in_time,
        "deposit_forfeited_cents": deposit if ended else None if status == "awaiting_buyer" else 0,
        "owner_further_claim_barred": True if ended else None,
        "owner_late_max_fine_cents": facts["owner_late_max_fine_cents"],
        "deposit_note": "The deposit is 5% of the price whatever the preliminary agreement says (s. 52(2)). The amounts here are that 5%, "
                        "not what was actually paid.",
        "buyer_not_signing_note": "If the buyer does not sign in time, the preliminary agreement ends, the 5% deposit is forfeited and the "
                                  "owner cannot claim anything more for the failure to sign, such as a loss on resale (s. 53(3) and (4)). "
                                  "This happens by law: the section gives the owner no choice about it.",
        "after_signing_note": "This limit covers only a failure to sign. Once the formal agreement is signed, a later default falls under "
                              "that agreement and the general law, and the buyer can owe more.",
        "owner_not_signing_note": "If the buyer signs in time, the owner must sign too. The 8 working days run from the preliminary "
                                  "agreement, not from the buyer's signature (s. 53(2)). Missing them is an offence, but the section "
                                  "does not say that the sale then ends.",
        **weather,
    })
    return result, [signed, *days]


def _oldest_brochure(day: date, months: int) -> date:
    """The earliest print or examination date for a brochure used on `day`: `months` counted back from the day before."""
    before = day - timedelta(days=1)
    index = before.year * 12 + before.month - 1 - months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(before.day, monthrange(year, month)[1])) + timedelta(days=1)


def _usable_until(checked: date, months: int) -> date:
    """The last day on which a brochure printed or examined on `checked` may be offered."""
    day = checked
    while _oldest_brochure(day + timedelta(days=1), months) <= checked:
        day += timedelta(days=1)
    return day


def _all_true(tests: list[bool | None]) -> bool | None:
    """False if any test fails, None if any is unknown, and otherwise True."""
    return False if False in tests else None if None in tests else True


def _documents(args: dict[str, Any], facts: dict[str, Any], excluded: frozenset[str]) -> _Result:
    sale = _date(args["sale_date"], "sale_date", facts)
    tenant = args["sale_type"] == "sitting_tenant"
    if ("tenant_agreed_no_brochure" in args) != tenant:
        raise ValueError("Supply tenant_agreed_no_brochure for sitting_tenant, and only then.")
    if tenant and req_bool(args, "tenant_agreed_no_brochure", default=False):
        excluded = excluded | {"sales_brochure"}
    first_days = {
        "sales_brochure": _optional(args, "brochure_first_full_day"),
        "price_list": _optional(args, "price_list_first_full_day"),
        "sales_arrangements": _optional(args, "sales_arrangements_first_full_day"),
    }
    checked = _optional(args, "brochure_checked_date")
    if checked and checked > sale:
        raise ValueError("brochure_checked_date is after sale_date. Give the date for the brochure used on sale_date.")
    earlier, updated = _optional(args, "earlier_brochure_checked_date"), _optional(args, "updated_brochure_first_full_day")
    if (earlier is None) != (updated is None) or (earlier and not checked):
        raise ValueError(
            "Supply earlier_brochure_checked_date, updated_brochure_first_full_day and brochure_checked_date together.")
    if earlier and updated and checked:
        if not earlier < checked <= updated <= sale:
            raise ValueError("These dates must run in order: earlier_brochure_checked_date, brochure_checked_date, "
                             "updated_brochure_first_full_day, sale_date. Only the first two must differ. If the update came out during "
                             "sale_date itself, leave out the first and third, and give brochure_checked_date for the version offered "
                             "at the start of that day.")
        if first_days["sales_brochure"] and first_days["sales_brochure"] >= updated:
            raise ValueError("brochure_first_full_day must be before updated_brochure_first_full_day: count the earlier version too.")
    for name in DOCUMENTS:
        if name in excluded and (first_days[name] or (name == "sales_brochure" and checked)):
            raise ValueError(f"This sale does not need the {name.replace('_', ' ')}. Omit its dates.")
    rows, earliest = [], []
    for name in DOCUMENTS:
        rule, first, needed = facts["documents"][name], first_days[name], name not in excluded
        latest = sale - timedelta(days=rule["min_days"])
        if needed:
            earliest.append(first + timedelta(days=rule["min_days"]) if first else None)
        rows.append({
            "document": name,
            "needed": needed,
            "section": rule["section"],
            "min_full_days_before_sale": rule["min_days"] if needed else None,
            "latest_first_full_day": latest.isoformat() if needed else None,
            "first_full_day": _iso(first),
            "in_time": first <= latest if first else None,
            "max_fine_hard_copy_cents": rule["max_fine_hard_copy_cents"] if needed else None,
            "max_fine_website_cents": rule["max_fine_website_cents"] if needed else None,
        })
    months, brochure = facts["brochure_max_age_months"], "sales_brochure" not in excluded
    oldest = _oldest_brochure(sale, months) if brochure else None
    in_date = checked >= oldest if checked and oldest else None
    notice_days = facts["documents"]["sales_brochure"]["min_days"]

    def version_on(day: date) -> date | None:
        return earlier if updated and day < updated else checked

    def notice_in_date(day: date) -> bool | None:
        """Whether the version offered on each of the days before a sale on `day` was in date. None if a version is not described."""
        found: list[bool | None] = []
        for offered in (day - timedelta(days=back) for back in range(1, notice_days + 1)):
            version = version_on(offered)
            found.append(version >= _oldest_brochure(offered, months) if version and version <= offered else None)
        return _all_true(found)

    before_sale = notice_in_date(sale) if checked else None
    tests = [row["in_time"] for row in rows if row["needed"]] + ([in_date, before_sale] if brochure else [])
    ready = _all_true(tests) if tests else None
    # The first day that the notice given allows. If sale_date does not work, only later days are of use.
    known = [day for day in earliest if day]
    first_sale = max(known) if known and len(known) == len(earliest) else None
    brochure_from = first_days["sales_brochure"]
    described = earlier or checked  # The first version that the caller describes.
    # The brochure was out before that version, so it replaced one that is not described, on a day that is not given.
    undescribed = described is not None and brochure_from is not None and brochure_from < described
    replaced = undescribed and updated is None
    if first_sale and checked:
        # An undescribed version is taken to have been replaced by the first of the 7 days before sale_date, perhaps on that very day.
        # So no earlier sale can be confirmed.
        floor = first_sale if ready and not undescribed else max(first_sale, sale)
        # Only two days can be first: once the first version described has been out for 7 days, or once its replacement has.
        described_from = None if undescribed and before_sale is None else described
        starts = [max(floor, start + timedelta(days=notice_days)) for start in (described_from, updated) if start]
        first_sale = next(
            (day for day in starts if notice_in_date(day) and (version_on(day) or day) >= _oldest_brochure(day, months)), None)
    result = {
        "rule_id": "cap621.documents",
        "section": "25, 32 and 47",
        "applies": bool(tests),
        "sale_date": sale.isoformat(),
        "documents": rows,
        "brochure_oldest_allowed_date": _iso(oldest),
        "brochure_in_date": in_date,
        "brochure_usable_until": _iso(_usable_until(checked, months)) if checked else None,
        "earlier_brochure_usable_until": _iso(_usable_until(earlier, months)) if earlier else None,
        "brochure_in_date_for_7_days_before": before_sale,
        "ready_for_sale_date": ready,
        "earliest_sale_date": _iso(first_sale),
        "information_form_note": "The vendor must also give a vendor's information form, printed within the previous 3 months, as soon as "
                                 "practicable after offering a home to a sitting tenant (s. 66(4)) or offering any home in a completed "
                                 "development or phase (s. 68). Nothing in ss. 63 to 67 leaves s. 68 out. The maximum fine is HK$500,000.",
        "limits_note": "Not covered: what each document must say, how many homes a price list must cover, expressions of intent, show "
                       "flats, and the other plans and deeds to be shown.",
    }
    if tests:
        result.update({
            "counting_note": "Calendar days, not working days: full days ending with the day before the sale. Saturdays, Sundays and "
                             "holidays count, and the time limit is not moved for them (s. 2(2)). The day of the sale does not count.",
            "on_the_day_note": "On each day of sale, the documents needed must also be on the website and available as free hard copies, "
                               "the brochure and price list at the place of sale.",
            "earliest_date_note": (
                "earliest_sale_date is not given, because it turns on when the brochure used on sale_date was first offered. Supply "
                "earlier_brochure_checked_date and updated_brochure_first_full_day." if replaced and before_sale is None else
                "No day before sale_date was looked at, because the brochure was out before the first version described and the day of "
                "that change is unknown. If sale_date is not ready, earliest_sale_date is the first later day that can be confirmed."
                if undescribed else
                "earliest_sale_date is the first day that the dates given allow, taking the age of the brochure into account. If sale_date "
                "is not ready, it is the first later day that can be confirmed." if checked else
                "earliest_sale_date looks only at the days of notice. If a brochure is needed, give brochure_checked_date to take its age "
                "into account."),
        })
    if brochure:
        result["brochure_age_note"] = (
            "Every version offered must have been printed or examined within the previous 3 months (s. 25(9)), counted here as the Sales "
            "of First-hand Residential Properties Authority does in Practice Note PN01/13. " + (
                "The versions given were printed or examined after the 7 days began, so this cannot be confirmed for all 7 days. Give the "
                "version replaced in earlier_brochure_checked_date and updated_brochure_first_full_day. If more than one was replaced in "
                "that time, check each of them."
                if checked and before_sale is None else
                f"The brochure was out before the version of {_iso(checked)}, so an earlier version was replaced. This assumes that it was "
                f"replaced by {(sale - timedelta(days=notice_days)).isoformat()}. If not, supply earlier_brochure_checked_date and "
                "updated_brochure_first_full_day." if replaced else
                "This assumes that no version was offered in the 7 days other than those given."))
    if "price_list" not in excluded:
        result["revised_price_note"] = (
            "A revised price needs its own 3 days. Until then the home may still be sold at the price in the earlier list, if that list "
            "and the sales arrangements met the rules.")
    return result, []


def _register(args: dict[str, Any], facts: dict[str, Any], excluded: frozenset[str]) -> _Result:
    event = req_enum(args, "event", tuple(EVENTS))
    day = _date(args["event_date"], "event_date", facts)
    preliminary = event == "preliminary_agreement_signed"
    time = args.get("event_time")
    if "event_time" in args:
        if not preliminary:
            raise ValueError("event_time applies only to preliminary_agreement_signed.")
        if not isinstance(time, str) or not re.fullmatch(_FIELDS["register"]["event_time"]["pattern"], time):
            raise ValueError("event_time must use HH:MM on a 24-hour clock.")
    rule, applies = facts["register"], "register" not in excluded
    number = rule["no_agreement_entry_on_working_day"] if preliminary else rule["other_entries_within_working_days"]
    days, weather = _working_days(args, day, number)
    section, what = EVENTS[event]
    entries = [{
        "section": section, "what": what, "when": "within_1_working_day", "date": days[-1].isoformat(), "time": None, "only_if": None,
    }]
    if preliminary:
        entries = [
            {
                "section": section, "what": what, "when": "within_24_hours",
                "date": (day + timedelta(hours=rule["preliminary_agreement_hours"])).isoformat(), "time": time, "only_if": None,
            },
            {
                "section": "59(2)(c)", "what": "That no formal agreement was entered into.", "when": "on_this_day",
                "date": days[-1].isoformat(), "time": None,
                "only_if": f"The buyer has not entered into the formal agreement with the owner by {days[-2].isoformat()}, the 5th working "
                           "day. The section speaks of entering into the agreement, not of the buyer's signature alone.",
            },
        ]
    return {
        "rule_id": "cap621.register",
        "section": "59",
        "applies": applies,
        "event": event,
        "event_date": day.isoformat(),
        "entries": entries if applies else [],
        "max_fine_cents": rule["max_fine_cents"] if applies else None,
        **({} if not applies else {
            "hours_note": "The 24 hours run through weekends, holidays and severe weather, from the time the preliminary agreement was "
                          "entered into to the same time the next day. The other time limits are in working days, not counting the day of "
                          "the event.",
            "copy_note": "After each entry, a copy must go to the Authority's electronic platform as soon as practicable (s. 60(4)).",
            **weather,
        }),
    }, [day, *days] if applies else []


_EVALUATORS = {"agreement": _agreement, "documents": _documents, "register": _register}


def handle_hk_first_hand_sales_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    mode = req_enum(arguments, "mode", MODES)
    allowed = {"mode", "sale_type", *_FIELDS[mode], *(["severe_weather_dates"] if mode in _WITH_WEATHER else [])}
    if arguments.keys() - allowed:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in ("sale_type", *_REQUIRED[mode]) if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    excluded, reason = SALE_TYPES[req_enum(arguments, "sale_type", tuple(SALE_TYPES))]
    result, checked = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE), excluded)
    receipt = {
        "ok": True, "mode": mode, "sale_type": arguments["sale_type"],
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": list(_MODE_LEAN_THEOREMS[mode]),
        **result, "exception": reason or None, "scope_note": SCOPE_NOTE,
        "fact_provenance": [fact_pin_for(FACT_FILE), *([fact_pin_for(HOLIDAY_FILE)] if checked else [])],
    }
    if checked:
        mcp_server._apply_holiday_coverage_guard(
            receipt, tuple(sorted({day.year for day in checked})), mcp_server.load_holiday_coverage_years())
        if not receipt["holiday_coverage_complete"]:
            receipt["lean_theorems"] = []
    return receipt


HANDLERS = {TOOL: handle_hk_first_hand_sales_eval}
