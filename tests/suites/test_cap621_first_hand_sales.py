"""Cap. 621 (first-hand home sales). Expected results come from the text of the Ordinance and the Authority's practice notes, with a
calendar written out here rather than read from the fact files."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap621_first_hand_sales import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_first_hand_sales_eval"
NAME = "cap621_first_hand_sales.json"
TIER1, TIER2 = "tier1_official_vectors", "tier2_boundary_swept"
# General holidays gazetted for 2026 and early 2027 that fall on Monday to Friday.
HOLIDAYS = {"2026-01-01", "2026-02-17", "2026-02-18", "2026-02-19", "2026-04-03", "2026-04-06", "2026-04-07", "2026-05-01", "2026-05-25",
            "2026-06-19", "2026-07-01", "2026-10-01", "2026-10-19", "2026-12-25", "2027-01-01"}

SIGN = dict(mode="agreement", sale_type="ordinary", preliminary_agreement_date="2026-09-24", price_cents=800_000_000)
SALE = dict(mode="documents", sale_type="ordinary", sale_date="2026-04-15")
REGISTER = dict(mode="register", sale_type="ordinary", event="preliminary_agreement_signed", event_date="2026-09-24")
CASES = (SIGN, SALE, REGISTER)
READY = dict(brochure_first_full_day="2026-04-08", brochure_checked_date="2026-03-01", price_list_first_full_day="2026-04-12",
             sales_arrangements_first_full_day="2026-04-12")


def run(base: dict, tier: str = TIER2, **changes) -> dict:
    case = {**base, **changes}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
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
    ("associate_or_family", set(), False, True, "s. 64"),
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
    refuse(REGISTER, "only to preliminary_agreement_signed", event="agreement_signed", event_time="10:00")
    refuse(SALE, "inapplicable fields", severe_weather_dates=["2026-04-10"])


def test_holiday_coverage() -> None:
    """The gazetted holidays run from 2025 to 2027. The working-day dates step down outside them."""
    for day, tier in (("2024-12-31", TIER1), ("2025-01-02", TIER2), ("2027-12-01", TIER2), ("2027-12-29", TIER1), ("2099-12-31", TIER1)):
        for r in (run(SIGN, tier, preliminary_agreement_date=day), run(REGISTER, tier, event_date=day)):
            assert r["holiday_coverage_complete"] is (tier == TIER2) and ("stale_weight_warning" in r) is (tier == TIER1)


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
