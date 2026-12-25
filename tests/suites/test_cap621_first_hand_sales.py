"""Cap. 621 (first-hand home sales). Expected results come from the text of the Ordinance and the Authority's practice notes, with a
calendar written out here rather than read from the fact files."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap621_first_hand_sales import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_first_hand_sales_eval"
NAME = "cap621_first_hand_sales.json"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
# General holidays gazetted for 2026 and early 2027 that fall on Monday to Friday.
HOLIDAYS = {"2026-01-01", "2026-02-17", "2026-02-18", "2026-02-19", "2026-04-03", "2026-04-06", "2026-04-07", "2026-05-01", "2026-05-25",
            "2026-06-19", "2026-07-01", "2026-10-01", "2026-10-19", "2026-12-25", "2027-01-01"}

SIGN = dict(mode="agreement", sale_type="ordinary", preliminary_agreement_date="2026-09-24", price_cents=800_000_000)
SALE = dict(mode="documents", sale_type="ordinary", sale_date="2026-04-15")
REGISTER = dict(mode="register", sale_type="ordinary", event="preliminary_agreement_signed", event_date="2026-09-24")
CASES = (SIGN, SALE, REGISTER)
READY = dict(brochure_first_full_day="2026-04-08", brochure_checked_date="2026-03-01", price_list_first_full_day="2026-04-12",
             sales_arrangements_first_full_day="2026-04-12")


def run(base: dict, tier: str = TIER3, **changes) -> dict:
    case = {**base, **changes}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
    if tier == TIER3:
        assert r["lean_theorems"] and r.get("lean_theorem_kinds"), (case, r)
    else:
        assert r["lean_theorems"] == [] and not r.get("lean_theorem_kinds"), (case, r)
    return r


def refuse(base: dict, match: str, drop: str | None = None, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if k != drop})


def shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def nth_working_day(start: str, number: int, warned: tuple[str, ...] = ()) -> str:
    """List the next 40 days, strike out those that are not working days, and take the one wanted."""
    days = [shift(start, i) for i in range(1, 41)]
    weekdays = [d for d in days if date.fromisoformat(d).strftime("%a") not in ("Sat", "Sun")]
    return [d for d in weekdays if d not in HOLIDAYS and d not in warned][number - 1]


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 12
    for v in vectors:
        assert v["tool"] == TOOL and v["source_type"] == "clean_room_synthetic"
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- Agreement -------------------------------------------------------------------------------------


def test_signing_dates_for_every_day_of_2026() -> None:
    for i in range(350):
        day = shift("2026-01-01", i)
        r = run(SIGN, preliminary_agreement_date=day)
        assert (r["buyer_last_day_to_sign"], r["owner_last_day_to_sign"]) == (nth_working_day(day, 5), nth_working_day(day, 8)), day
        entries = run(REGISTER, event_date=day)["entries"]
        assert [e["date"] for e in entries] == [shift(day, 1), nth_working_day(day, 6)]
        for event in ("agreement_signed", "agreement_signed_without_preliminary", "agreement_terminated", "price_revised"):
            assert [e["date"] for e in run(REGISTER, event=event, event_date=day)["entries"]] == [nth_working_day(day, 1)]


def test_a_saturday_is_never_a_working_day() -> None:
    # Monday 7 September 2026. Counting Saturday would end the 5 working days on Saturday 12 September, and calendar days would too.
    assert run(SIGN, preliminary_agreement_date="2026-09-07")["buyer_last_day_to_sign"] == "2026-09-14"


@pytest.mark.parametrize(("warned", "buyer", "owner"), [
    ((), "2026-09-14", "2026-09-17"),
    (("2026-09-07",), "2026-09-14", "2026-09-17"),  # The day of the preliminary agreement is not counted anyway.
    (("2026-09-08",), "2026-09-15", "2026-09-18"),
    (("2026-09-12", "2026-09-13"), "2026-09-14", "2026-09-17"),  # A weekend.
    (("2026-09-14",), "2026-09-15", "2026-09-18"),  # The last day itself.
    (("2026-09-15",), "2026-09-14", "2026-09-18"),  # Only the owner's time.
    (("2026-09-18",), "2026-09-14", "2026-09-17"),  # After both.
    (("2026-09-08", "2026-09-08", "2026-09-09"), "2026-09-16", "2026-09-21"),
])
def test_severe_weather_days(warned, buyer, owner) -> None:
    r = run(SIGN, preliminary_agreement_date="2026-09-07", severe_weather_dates=list(warned))
    assert (r["buyer_last_day_to_sign"], r["owner_last_day_to_sign"]) == (buyer, owner)
    assert buyer == nth_working_day("2026-09-07", 5, warned) and owner == nth_working_day("2026-09-07", 8, warned)
    assert "Only the warning dates supplied" in r["working_day_note"]
    assert "assumes no such warning from 2026-09-08 to 2026-09-17" in run(SIGN, preliminary_agreement_date="2026-09-07")["working_day_note"]


def test_severe_weather_moves_the_register_but_not_the_24_hours() -> None:
    warned = ["2026-09-25", "2026-09-28"]
    first, second = run(REGISTER, event_time="08:05", severe_weather_dates=warned)["entries"]
    assert (first["date"], first["time"], first["when"]) == ("2026-09-25", "08:05", "within_24_hours")
    assert second["date"] == nth_working_day("2026-09-24", 6, tuple(warned)) == "2026-10-07"
    assert "2026-10-06, the 5th working day" in second["only_if"]
    assert run(REGISTER)["entries"][0]["time"] is None


# 24 September 2026: the buyer has until 2 October and the owner until 7 October.
@pytest.mark.parametrize(("given", "status", "buyer", "owner"), [
    ({}, "awaiting_buyer", None, None),
    ({"assessment_date": "2026-09-24"}, "awaiting_buyer", None, None),
    ({"assessment_date": "2026-10-02"}, "awaiting_buyer", None, None),
    ({"assessment_date": "2026-10-03"}, "terminated", False, None),
    ({"buyer_signed_date": "2026-09-24"}, "awaiting_owner", True, None),
    ({"buyer_signed_date": "2026-10-02"}, "awaiting_owner", True, None),
    ({"buyer_signed_date": "2026-10-03"}, "terminated", False, None),
    ({"buyer_signed_date": "2026-10-05", "owner_signed_date": "2026-10-05"}, "terminated", False, None),
    ({"buyer_signed_date": "2026-10-02", "assessment_date": "2026-10-07"}, "awaiting_owner", True, None),
    ({"buyer_signed_date": "2026-10-02", "assessment_date": "2026-10-08"}, "owner_late", True, False),
    ({"buyer_signed_date": "2026-10-02", "owner_signed_date": "2026-10-07"}, "signed_in_time", True, True),
    ({"buyer_signed_date": "2026-10-02", "owner_signed_date": "2026-10-08"}, "owner_late", True, False),
    # The owner's time does not run from the buyer's signature.
    ({"buyer_signed_date": "2026-09-25", "owner_signed_date": "2026-10-07", "assessment_date": "2027-01-04"}, "signed_in_time", True, True),
])
def test_status(given, status, buyer, owner) -> None:
    r = run(SIGN, **given)
    assert (r["status"], r["buyer_in_time"], r["owner_in_time"]) == (status, buyer, owner)
    assert r["deposit_forfeited_cents"] == {"terminated": 40_000_000, "awaiting_buyer": None}.get(status, 0)
    assert r["owner_further_claim_barred"] is (True if status == "terminated" else None)
    assert "cannot claim anything more" in r["buyer_not_signing_note"] and "later default" in r["after_signing_note"]


def test_an_owner_who_signs_first() -> None:
    """s. 53(2) gives the owner a last day, not a first one, so an earlier signature is in time. The receipt says to check the dates."""
    for buyer, owner, status, noted in (
        ("2026-09-29", "2026-09-28", "signed_in_time", True), ("2026-09-29", "2026-09-29", "signed_in_time", False),
        ("2026-09-29", "2026-09-30", "signed_in_time", False), ("2026-10-05", "2026-09-28", "terminated", True),
    ):
        r = run(SIGN, buyer_signed_date=buyer, owner_signed_date=owner)
        assert r["status"] == status and (r["signing_order_note"] is not None) is noted
        assert not noted or "sets no order" in r["signing_order_note"] and "not swapped" in r["signing_order_note"]
    assert run(SIGN)["signing_order_note"] is run(SIGN, buyer_signed_date="2026-09-29")["signing_order_note"] is None
    exempt = run(SIGN, sale_type="whole_building", buyer_signed_date="2026-09-29", owner_signed_date="2026-09-28")
    assert exempt["signing_order_note"] is None


def test_deposit() -> None:
    for dollars in (1, 19, 20, 4_999_999, 5_000_000, 12_345_678):
        r = run(SIGN, price_cents=dollars * 100)
        assert r["preliminary_deposit_cents"] == dollars * 5  # 5 cents in the dollar.
        for change, same in ((-1, False), (0, True), (1, False)):
            assert run(SIGN, price_cents=dollars * 100, stated_deposit_cents=dollars * 5 + change)["stated_deposit_is_5_percent"] is same
    assert run(SIGN)["stated_deposit_is_5_percent"] is None


# --- Documents -------------------------------------------------------------------------------------


def test_documents_ready() -> None:
    r = run(SALE, **READY)
    assert (r["ready_for_sale_date"], r["earliest_sale_date"]) == (True, "2026-04-15")
    assert [(d["document"], d["min_full_days_before_sale"], d["latest_first_full_day"]) for d in r["documents"]] == [
        ("sales_brochure", 7, "2026-04-08"), ("price_list", 3, "2026-04-12"), ("sales_arrangements", 3, "2026-04-12")]
    assert [(d["max_fine_hard_copy_cents"], d["max_fine_website_cents"]) for d in r["documents"]] == [
        (100_000_000, 10_000_000), (100_000_000, 10_000_000), (50_000_000, 50_000_000)]
    assert [d["first_full_day"] for d in run(SALE, **READY)["documents"]] == ["2026-04-08", "2026-04-12", "2026-04-12"]
    for index, field in enumerate(("brochure_first_full_day", "price_list_first_full_day", "sales_arrangements_first_full_day")):
        for days, ready in ((-1, True), (0, True), (1, False), (30, False)):
            r = run(SALE, **{**READY, field: shift(READY[field], days)})
            assert r["ready_for_sale_date"] is r["documents"][index]["in_time"] is ready
            assert r["earliest_sale_date"] == shift("2026-04-15", max(days, 0))
        r = run(SALE, **{k: v for k, v in READY.items() if k != field})
        assert r["ready_for_sale_date"] is r["earliest_sale_date"] is r["documents"][index]["in_time"] is None


def test_documents_count_every_calendar_day() -> None:
    """Easter 2026 ran from Friday 3 to Tuesday 7 April. Neither the holidays nor Cap. 1 s. 71(1) move these time limits (s. 2(2))."""
    for i in range(365):
        sale = shift("2026-01-01", i)
        rows = run(SALE, sale_date=sale)["documents"]
        assert [d["latest_first_full_day"] for d in rows] == [shift(sale, -7), shift(sale, -3), shift(sale, -3)]
    assert "holiday_coverage_complete" not in run(SALE, sale_date="2035-01-01")


@pytest.mark.parametrize(("sale", "oldest"), [
    # The dates the Authority gives in Practice Note PN01/13, paragraphs 10 and 11.
    ("2026-04-15", "2026-01-15"), ("2026-05-01", "2026-01-31"), ("2026-07-01", "2026-03-31"), ("2026-12-01", "2026-08-31"),
    ("2026-02-28", "2025-11-28"), ("2028-02-28", "2027-11-28"), ("2028-02-29", "2027-11-29"), ("2026-03-01", "2025-11-29"),
    ("2028-03-01", "2027-11-30"),
])
def test_brochure_age(sale, oldest) -> None:
    given = {k: shift(v, (date.fromisoformat(sale) - date(2026, 4, 15)).days) for k, v in READY.items()}
    for days, good in ((-1, False), (0, True), (1, True)):
        r = run(SALE, **{**given, "sale_date": sale, "brochure_checked_date": shift(oldest, days)})
        assert r["brochure_oldest_allowed_date"] == oldest
        assert r["brochure_in_date"] is r["ready_for_sale_date"] is good
        assert (r["brochure_usable_until"] >= sale) is good
    assert run(SALE, sale_date=sale)["brochure_in_date"] is None


@lru_cache(maxsize=None)
def usable_until(checked: str) -> str:
    return run(SALE, sale_date=checked, brochure_checked_date=checked)["brochure_usable_until"]


def day_by_day(sale: str, checked: str, earlier: str | None = None, updated: str | None = None) -> bool | None:
    """Go through the 7 days and the sale date, and ask of each whether the version offered then was in date."""
    answers = []
    for back in range(8):
        day = shift(sale, -back)
        version = earlier if updated and day < updated else checked
        if version > day:
            answers.append(None)
        else:
            answers.append(day <= usable_until(version))
    return False if False in answers else None if None in answers else True


# Sale on 10 April 2026, so the 7 days are 3 to 9 April. A brochure printed on 1 January can be used until 1 April.
@pytest.mark.parametrize(("checked", "earlier", "updated", "before", "ready", "earliest"), [
    # Examined the day before the sale. The tool cannot know what was offered until then.
    # So it cannot give an earliest date either: the new version may have come out later than the day it was examined.
    ("2026-04-09", None, None, None, None, None),
    ("2026-04-04", None, None, None, None, None),
    ("2026-04-03", None, None, True, True, "2026-04-10"),
    # The version replaced had run out on 1 April.
    ("2026-04-09", "2026-01-01", "2026-04-09", False, False, "2026-04-16"),
    ("2026-04-02", "2026-01-01", "2026-04-04", False, False, "2026-04-11"),
    # It ran out before the 7 days began, and the new one was out in time.
    ("2026-04-02", "2026-01-01", "2026-04-03", True, True, "2026-04-10"),
    # It need only last until it is replaced: 8 January lasts until 8 April, 7 January until 7 April.
    ("2026-04-09", "2026-01-09", "2026-04-09", True, True, None),
    ("2026-04-08", "2026-01-08", "2026-04-09", True, True, None),
    ("2026-04-08", "2026-01-07", "2026-04-09", False, False, "2026-04-16"),
    ("2026-04-10", "2026-01-09", "2026-04-10", True, True, None),
    ("2026-04-10", "2026-01-08", "2026-04-10", False, False, "2026-04-17"),
    # A third version must have been offered on 3 April. Only the day the last one came out is known.
    ("2026-04-09", "2026-04-04", "2026-04-09", None, None, "2026-04-16"),
    ("2026-04-08", "2026-04-04", "2026-04-10", None, None, "2026-04-17"),
    # The version used on the sale date is itself too old.
    ("2026-01-09", None, None, True, False, None),
    ("2026-01-08", None, None, False, False, None),
])
def test_a_brochure_replaced_before_the_sale(checked, earlier, updated, before, ready, earliest) -> None:
    given = {"sale_date": "2026-04-10", "brochure_first_full_day": "2026-01-02", "price_list_first_full_day": "2026-04-07",
             "sales_arrangements_first_full_day": "2026-04-07", "brochure_checked_date": checked}
    if earlier:
        given |= {"earlier_brochure_checked_date": earlier, "updated_brochure_first_full_day": updated}
    r = run(SALE, **given)
    assert (r["brochure_in_date_for_7_days_before"], r["ready_for_sale_date"]) == (before, ready)
    assert r["ready_for_sale_date"] is day_by_day("2026-04-10", checked, earlier, updated)
    assert r["earliest_sale_date"] == (earliest or ("2026-04-10" if ready else None))
    assert ("cannot be confirmed" in r["brochure_age_note"]) is (before is None)
    assert (r["earlier_brochure_usable_until"] is None) is (earlier is None)


def test_what_is_said_about_a_replaced_brochure() -> None:
    given = {**READY, "sale_date": "2026-04-10", "brochure_first_full_day": "2026-01-02", "price_list_first_full_day": "2026-04-07",
             "sales_arrangements_first_full_day": "2026-04-07"}
    r = run(SALE, **{**given, "brochure_checked_date": "2026-04-09"})
    assert r["earliest_sale_date"] is None and "is not given, because" in r["earliest_date_note"]
    assert "Give the version replaced in earlier_brochure_checked_date" in r["brochure_age_note"]
    # Out later than the day it was examined, and the version replaced had run out: 11 April and 7 days.
    late = {**given, "brochure_checked_date": "2026-04-09", "earlier_brochure_checked_date": "2026-01-01",
            "updated_brochure_first_full_day": "2026-04-11"}
    r = run(SALE, **{**late, "sale_date": "2026-04-12"})
    assert (r["ready_for_sale_date"], r["earliest_sale_date"]) == (False, "2026-04-18")
    assert "first later day that can be confirmed" in r["earliest_date_note"]
    # Examined by the first of the 7 days: assumed to have been out by then, and the receipt says so.
    r = run(SALE, **{**given, "brochure_checked_date": "2026-04-02"})
    assert r["ready_for_sale_date"] is True
    assert "before the version of 2026-04-02, so an earlier version was replaced" in r["brochure_age_note"]
    assert "This assumes that it was replaced by 2026-04-03" in r["brochure_age_note"]
    assert r["earliest_sale_date"] == "2026-04-10" and "is not given" not in r["earliest_date_note"]
    r = run(SALE, **{**given, "brochure_checked_date": "2026-01-10", "brochure_first_full_day": "2026-01-10"})
    assert "no version was offered in the 7 days other than those given" in r["brochure_age_note"]
    # A new brochure with nothing before it: its first full day is known, so the earliest date is too.
    r = run(SALE, **{**given, "brochure_checked_date": "2026-04-07", "brochure_first_full_day": "2026-04-08"})
    assert (r["ready_for_sale_date"], r["earliest_sale_date"]) == (False, "2026-04-15")
    assert "is not given" not in r["earliest_date_note"]
    # Updated during the day of the sale: the error says how to enter it, and that way works.
    swap = {**given, "earlier_brochure_checked_date": "2026-02-01", "updated_brochure_first_full_day": "2026-04-11"}
    refuse(SALE, "came out during sale_date itself, leave out the first and third", **{**swap, "brochure_checked_date": "2026-04-10"})
    assert run(SALE, **{**given, "brochure_checked_date": "2026-02-01", "brochure_first_full_day": "2026-02-02"})["ready_for_sale_date"]
    fields = TOOLS[0]["inputSchema"]["properties"]
    assert "came out during sale_date itself, leave both out" in fields["earlier_brochure_checked_date"]["description"]
    assert "in place of the earlier version" in fields["updated_brochure_first_full_day"]["description"]
    assert "it may still be sold at the price in the earlier list" in fields["price_list_first_full_day"]["description"]
    assert "the home may still be sold at the price in the earlier list" in r["revised_price_note"]


@pytest.mark.parametrize("change", [
    {"brochure_checked_date": "2026-04-01"},
    {"brochure_checked_date": "2026-03-20"},
    # The version described as the earlier one had itself replaced another.
    {"brochure_checked_date": "2026-04-08", "earlier_brochure_checked_date": "2026-03-15", "updated_brochure_first_full_day": "2026-04-08"},
])
def test_no_day_before_the_sale_if_a_replaced_version_is_not_described(change) -> None:
    """The receipt takes the first version described to have been out by 3 April. If that was the day, and the version before it had run
    out, a sale on 9 April or earlier would break s. 25(1). So no day before sale_date can be given as the earliest."""
    given = {"sale_date": "2026-04-10", "price_list_first_full_day": "2026-01-02", "sales_arrangements_first_full_day": "2026-01-02",
             **change}
    r = run(SALE, **given, brochure_first_full_day="2026-01-02")
    assert (r["ready_for_sale_date"], r["earliest_sale_date"]) == (True, "2026-04-10")
    assert "No day before sale_date was looked at" in r["earliest_date_note"]
    assert ("so an earlier version was replaced" in r["brochure_age_note"]) is ("earlier_brochure_checked_date" not in change)
    # The same dates with nothing before the first version described: its first full day is known, and 7 days from it are enough.
    start = change.get("earlier_brochure_checked_date", change["brochure_checked_date"])
    r = run(SALE, **given, brochure_first_full_day=start)
    assert (r["ready_for_sale_date"], r["earliest_sale_date"]) == (True, shift(start, 7))
    assert "is the first day that the dates given allow" in r["earliest_date_note"]
    # A price list that is late moves the date on from sale_date as before.
    late = {**given, "price_list_first_full_day": "2026-04-09"}
    r = run(SALE, **late, brochure_first_full_day="2026-01-02")
    assert r["earliest_sale_date"] == "2026-04-12" and "first later day that can be confirmed" in r["earliest_date_note"]


def test_a_note_that_no_date_is_given_comes_without_a_date() -> None:
    """The day the version of 4 April came out is not known, so a late price list does not make 12 April certain."""
    r = run(SALE, sale_date="2026-04-10", brochure_first_full_day="2026-01-02", brochure_checked_date="2026-04-04",
            price_list_first_full_day="2026-04-09", sales_arrangements_first_full_day="2026-01-02")
    assert (r["ready_for_sale_date"], r["earliest_sale_date"]) == (False, None) and "is not given, because" in r["earliest_date_note"]


@pytest.mark.parametrize("described", [False, True])
def test_every_way_of_replacing_a_brochure(described) -> None:
    """Compare with the day-by-day search for many replacements, and look for the earliest sale date one day at a time. `described`: the
    brochure first came out with the first version given. If not, that version replaced one that nobody has described."""
    for age in (0, 3, 50, 84, 88, 89, 90, 91, 92, 95):
        for examined in range(-10, 1):
            for wait in (0, 1, 4):
                sale, checked = "2026-04-10", shift("2026-04-10", examined)
                updated, earlier = shift(checked, wait), shift(checked, -age)
                given = {"brochure_first_full_day": "2025-12-01", "price_list_first_full_day": "2026-04-05",
                         "sales_arrangements_first_full_day": "2026-04-05", "brochure_checked_date": checked, "sale_date": sale}
                if age and updated <= sale:
                    given |= {"earlier_brochure_checked_date": earlier, "updated_brochure_first_full_day": updated}
                    versions = (checked, earlier, updated)
                elif age or wait:
                    continue
                else:
                    versions = (checked,)
                if described:
                    given["brochure_first_full_day"] = versions[1] if len(versions) == 3 else checked
                r = run(SALE, **given)
                if described and given["brochure_first_full_day"] > "2026-04-03":  # Not out for 7 days before the sale.
                    assert r["ready_for_sale_date"] is False, given
                    days = [shift(sale, i) for i in range(20) if shift(sale, i - 7) >= given["brochure_first_full_day"]]
                    assert r["earliest_sale_date"] == next((d for d in days if day_by_day(d, *versions)), None), given
                    continue
                assert r["ready_for_sale_date"] is day_by_day(sale, *versions), given
                if r["ready_for_sale_date"] is None:
                    assert r["earliest_sale_date"] == (shift(updated, 7) if len(versions) == 3 else None), given
                    continue
                first = max("2026-04-08", shift(given["brochure_first_full_day"], 7)) if described and r["ready_for_sale_date"] else sale
                days = [shift(first, i) for i in range(20)]
                assert r["earliest_sale_date"] == next((d for d in days if day_by_day(d, *versions)), None), given


def test_brochure_usable_until_is_the_last_good_day() -> None:
    for i in range(0, 800, 3):
        checked = shift("2026-10-01", i)
        until = run(SALE, sale_date=checked, brochure_checked_date=checked)["brochure_usable_until"]
        for days, good in ((0, True), (1, False)):
            assert run(SALE, sale_date=shift(until, days), brochure_checked_date=checked)["brochure_in_date"] is good


# --- Kinds of sale ---------------------------------------------------------------------------------


@pytest.mark.parametrize(("sale_type", "needed", "agreement", "register", "law"), [
    ("ordinary", {"sales_brochure", "price_list", "sales_arrangements"}, True, True, None),
    ("tender_or_auction", {"sales_brochure", "sales_arrangements"}, True, True, "s. 67"),
    ("sitting_tenant", {"sales_brochure"}, True, True, "s. 66"),
    ("whole_building", set(), False, True, "s. 63"),
    ("group_company_or_family", set(), False, True, "s. 64"),
    ("housing_authority", set(), False, False, "s. 65"),
])
def test_exceptions(sale_type, needed, agreement, register, law) -> None:
    tenant = {"tenant_agreed_no_brochure": False} if sale_type == "sitting_tenant" else {}
    r = run(SALE, sale_type=sale_type, **tenant)
    assert {d["document"] for d in r["documents"] if d["needed"]} == needed and r["applies"] is bool(needed)
    for row in r["documents"]:
        assert (row["latest_first_full_day"] is None) is (row["max_fine_hard_copy_cents"] is None) is (row["document"] not in needed)
    assert (r["exception"] or "None").startswith(law or "None")
    assert (r["brochure_oldest_allowed_date"] is not None) is ("sales_brochure" in needed)
    good = {"brochure_first_full_day": "sales_brochure", "brochure_checked_date": "sales_brochure",
            "price_list_first_full_day": "price_list", "sales_arrangements_first_full_day": "sales_arrangements"}
    for field, document in good.items():
        if document not in needed:
            refuse(SALE, "does not need the", sale_type=sale_type, **tenant, **{field: READY[field]})
    r = run(SALE, sale_type=sale_type, **tenant, **{f: READY[f] for f, d in good.items() if d in needed})
    assert r["ready_for_sale_date"] is (True if needed else None)

    r = run(SIGN, sale_type=sale_type)
    assert r["applies"] is agreement and (r["preliminary_deposit_cents"] == 40_000_000) is agreement
    if not agreement:
        assert r["status"] == "not_covered" and r["buyer_last_day_to_sign"] is None and "deposit_note" not in r
        refuse(SIGN, "is before preliminary_agreement_date", sale_type=sale_type, buyer_signed_date="2026-09-23")
    r = run(REGISTER, sale_type=sale_type)
    assert r["applies"] is register and len(r["entries"]) == 2 * register


def test_what_the_notes_say() -> None:
    kinds = TOOLS[0]["inputSchema"]["properties"]["sale_type"]["description"]
    # s. 2(1): an associate corporation is a subsidiary, or a subsidiary of the same holding company. s. 59(7) persons are not exempt.
    assert "its subsidiary, its holding company or another subsidiary of that holding company" in kinds
    assert "only partly owned and not a subsidiary, or a director or manager of the vendor, does not count" in kinds
    # Each kind leaves out at least as much as those after it.
    order = "housing_authority, whole_building or group_company_or_family, sitting_tenant, tender_or_auction"
    assert f"use the first that fits of {order}" in kinds
    for sale_type in ("ordinary", "tender_or_auction", "whole_building", "group_company_or_family", "housing_authority"):
        r = run(SALE, sale_type=sale_type)
        # ss. 66(4) and 68 are in Division 9, which none of ss. 63 to 67 leaves out.
        for words in ("s. 66(4)", "s. 68", "within the previous 3 months", "HK$500,000", "Nothing in ss. 63 to 67 leaves s. 68 out"):
            assert words in r["information_form_note"]
        assert "at least 95%" in r["scope_note"] and "36 months" in r["scope_note"] and "s. 10" in r["scope_note"]
        for note in ("counting_note", "on_the_day_note", "earliest_date_note", "brochure_age_note"):
            assert (note in r) is r["applies"]
        assert ("revised_price_note" in r) is (sale_type == "ordinary")
        r = run(REGISTER, sale_type=sale_type)
        for note in ("hours_note", "copy_note", "working_day_note"):
            assert (note in r) is r["applies"]
    tenant = run(SALE, sale_type="sitting_tenant", tenant_agreed_no_brochure=True)
    assert "must give the tenant a vendor's information form (s. 66(4))" in tenant["exception"]
    assert "gives the owner no choice" in run(SIGN)["buyer_not_signing_note"] and "not what was actually paid" in run(SIGN)["deposit_note"]
    for given, noted in (({}, True), ({"buyer_signed_date": "2026-10-02"}, True), ({"assessment_date": "2026-10-02"}, False),
                         ({"buyer_signed_date": "2026-10-02", "owner_signed_date": "2026-10-07"}, False),
                         ({"buyer_signed_date": "2026-10-03"}, False)):
        assert (run(SIGN, **given)["status_note"] is not None) is noted
    sections = {"preliminary_agreement_signed": ["59(2)(a)", "59(2)(c)"], "agreement_signed": ["59(2)(b)"],
                "agreement_signed_without_preliminary": ["59(3)"], "price_revised": ["59(4)"], "agreement_terminated": ["59(5)"]}
    for event, expected in sections.items():
        assert [e["section"] for e in run(REGISTER, event=event)["entries"]] == expected


def test_tenant_who_waives_the_brochure() -> None:
    r = run(SALE, sale_type="sitting_tenant", tenant_agreed_no_brochure=True)
    assert r["applies"] is False and not any(d["needed"] for d in r["documents"]) and r["ready_for_sale_date"] is None
    refuse(SALE, "tenant_agreed_no_brochure for sitting_tenant", sale_type="sitting_tenant")
    refuse(SALE, "tenant_agreed_no_brochure for sitting_tenant", tenant_agreed_no_brochure=False)


# --- Input checks and coverage ---------------------------------------------------------------------


def test_input_errors() -> None:
    refuse(SIGN, "on or after 2013-04-29", preliminary_agreement_date="2013-04-28")
    refuse(SALE, "on or after 2013-04-29", sale_date="2013-04-28")
    refuse(REGISTER, "on or after 2013-04-29", event_date="2013-04-28")
    run(SALE, sale_date="2013-04-29", brochure_first_full_day="2013-04-22")
    refuse(SIGN, "needs buyer_signed_date", owner_signed_date="2026-10-02")
    for field in ("buyer_signed_date", "assessment_date"):
        refuse(SIGN, f"{field} is before", **{field: "2026-09-23"})
    refuse(SIGN, "owner_signed_date is before", buyer_signed_date="2026-09-24", owner_signed_date="2026-09-23")
    refuse(SIGN, "buyer_signed_date is after assessment_date", buyer_signed_date="2026-10-02", assessment_date="2026-10-01")
    for cents in (1, 20, 50, 99):
        refuse(SIGN, "whole number of dollars", price_cents=800_000_000 + cents)
    refuse(SALE, "after sale_date", brochure_checked_date="2026-04-16")
    swap = {"brochure_checked_date": "2026-04-10", "earlier_brochure_checked_date": "2026-02-01",
            "updated_brochure_first_full_day": "2026-04-11"}
    run(SALE, **swap)
    for field in swap:
        refuse(SALE, "together", drop=field, **swap)
    for field, bad in (("earlier_brochure_checked_date", "2026-04-10"), ("updated_brochure_first_full_day", "2026-04-09"),
                       ("updated_brochure_first_full_day", "2026-04-16")):
        refuse(SALE, "run in order", **{**swap, field: bad})
    for good in ("2026-04-10", "2026-04-15"):
        run(SALE, **{**swap, "updated_brochure_first_full_day": good})
    refuse(SALE, "count the earlier version too", **swap, brochure_first_full_day="2026-04-11")
    run(SALE, **swap, brochure_first_full_day="2026-04-10")
    refuse(SALE, "does not need the sales brochure", sale_type="whole_building", **swap)
    refuse(REGISTER, "only to preliminary_agreement_signed", event="agreement_signed", event_time="10:00")
    refuse(SALE, "inapplicable fields", severe_weather_dates=["2026-04-10"])


def test_holiday_coverage() -> None:
    """The gazetted holidays run from 2025 to 2027. The working-day dates step down outside them."""
    for day, tier in (("2024-12-31", TIER1), ("2025-01-02", TIER3), ("2027-12-01", TIER3), ("2027-12-29", TIER1), ("2099-12-31", TIER1)):
        for r in (run(SIGN, tier, preliminary_agreement_date=day), run(REGISTER, tier, event_date=day)):
            assert r["holiday_coverage_complete"] is (tier == TIER3) and ("stale_weight_warning" in r) is (tier == TIER1)
            if tier == TIER1:
                assert r["lean_theorems"] == [] and not r.get("lean_theorem_kinds")
            else:
                assert r["lean_theorems"] and r.get("lean_theorem_kinds")


@pytest.fixture(scope="module")
def client():
    RATE_LIMITER.configure(limit_rpm=100_000)
    try:
        with TestClient(app) as http:
            yield http
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
        TELEMETRY.reset()


def test_schema_and_transports(client) -> None:
    schema = TOOLS[0]["inputSchema"]
    assert '"default"' not in json.dumps(schema) and schema["additionalProperties"] is False
    assert TOOL in execute_tool("hk_rules_manifest", {"pack": "statutes"})["tools"]
    assert "not resales" in TOOLS[0]["description"]
    assert "the date the owner entered into it" in schema["properties"]["event_date"]["description"]
    for case in (*CASES, {**SALE, **READY}):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    signed = {**SIGN, "buyer_signed_date": "2026-10-02"}
    for base in CASES:
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
        reject({**base, "sale_type": "other"})
        for other in CASES:
            if other["mode"] != base["mode"]:
                reject({**other, **base})
    for base, key in (
        (SIGN, "preliminary_agreement_date"), (SIGN, "buyer_signed_date"), (signed, "owner_signed_date"), (SIGN, "assessment_date"),
        (REGISTER, "event_date"), (SALE, "sale_date"), *((SALE, field) for field in READY),
        ({**SALE, **READY, "updated_brochure_first_full_day": "2026-04-10"}, "earlier_brochure_checked_date"),
        ({**SALE, **READY, "earlier_brochure_checked_date": "2026-02-01"}, "updated_brochure_first_full_day"),
        # Dates are checked even when they cannot change the answer.
        ({**SIGN, "sale_type": "housing_authority"}, "assessment_date"),
    ):
        for bad in ("2026-02-30", "2026-4-01", " 2026-04-01", 20260401, None, "2100-01-01"):
            reject({**base, key: bad})
    for base in (SIGN, REGISTER, {**SIGN, "sale_type": "whole_building"}, {**REGISTER, "sale_type": "housing_authority"}):
        for bad in ("2026-10-01", ["2026-02-30"], [None], [1], ["2026-10-01"] * 61, {}, None):
            reject({**base, "severe_weather_dates": bad})
        assert client.post(f"/v1/eval/{TOOL}", json={**base, "severe_weather_dates": ["2026-10-01"] * 60}).status_code == 200
    for key, low, high, step in (("price_cents", 100, 10**13, 100), ("stated_deposit_cents", 0, 10**13, 1)):
        for good in (low, high):
            assert client.post(f"/v1/eval/{TOOL}", json={**SIGN, key: good}).status_code == 200
        for bad in (True, low - step, float(low), str(low), high + step):
            reject({**SIGN, key: bad})
    for good in ("00:00", "23:59"):
        assert client.post(f"/v1/eval/{TOOL}", json={**REGISTER, "event_time": good}).status_code == 200
    for bad in ("24:00", "9:30", "09:60", "09:30\n", "0930", 930, None, ""):
        reject({**REGISTER, "event_time": bad})
    for bad in (0, 1, "true", None):
        reject({**SALE, "sale_type": "sitting_tenant", "tenant_agreed_no_brochure": bad})
    reject({**REGISTER, "event": "other"})
