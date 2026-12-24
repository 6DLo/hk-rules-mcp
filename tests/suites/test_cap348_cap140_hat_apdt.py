"""Cap. 348 ss. 3, 5, 6 and Schedule. Cap. 140 ss. 3, 12, 14 and Schs. 1 and 2. IRD and Government worked figures."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap348_cap140_hat_apdt import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_hat_apdt_eval"
NAME = "cap348_cap140_hat_apdt"
NIGHT = 100_000
STAY = dict(mode="hotel_stay", check_in_date="2026-02-01", nightly_charges_cents=[NIGHT], hotel_room_count=10)
RETURN = dict(mode="hotel_return", quarter_end_date="2026-03-31", taxable_charges_cents=30_000_000, hotel_room_count=10)
FLIGHT = dict(mode="departure", ticket_purchase_date="2026-03-01", departure_date="2026-04-05", age_years=40,
              arrival_route="none")
LAND = dict(FLIGHT, arrival_route="by_land_or_sea", left_by_land_or_sea=False)


def receipt(case: dict, tier: str = "tier2_boundary_swept", **changes) -> dict:
    r = execute_tool(TOOL, {**case, **changes})
    assert r["ok"] is True and r["mode"] == case["mode"]
    assert r["verification_tier"] == tier
    return r


def day(text: str, offset: int = 0) -> str:
    return (dt.date.fromisoformat(text) + dt.timedelta(days=offset)).isoformat()


def test_pins_and_clean_room_vectors() -> None:
    pins = {}
    for suffix, cap in (("", "cap348"), ("_departure", "cap140")):
        data = (ROOT / f"facts/{NAME}{suffix}.json").read_bytes()
        pin = json.loads((ROOT / f"facts/pins/{NAME}{suffix}.json").read_text())
        assert pin["upstream_url"] == json.loads(data)["upstream_url"] == f"https://www.elegislation.gov.hk/hk/{cap}"
        assert pin["sha256"] == hashlib.sha256(data).hexdigest() and pin["bytes"] == len(data)
        pins[cap] = pin
    vectors = json.loads((ROOT / f"vectors/suites/{NAME}.json").read_text())["vectors"]
    assert len(vectors) >= 3
    for vector in vectors:
        r = execute_tool(TOOL, vector["input"])
        assert r["fact_provenance"][0] == pins["cap140" if r["mode"] == "departure" else "cap348"]
        assert {k: r[k] for k in vector["expect"]} == vector["expect"], vector["id"]


# Figures published by the IRD (FAQ and industry briefing), all at HK$1,000 a night before service charge.
@pytest.mark.parametrize("check_in,nights,quarters", [
    ("2025-02-01", 1, {"2025-03-31": 3_000}),
    ("2024-12-31", 3, {"2024-12-31": 0, "2025-03-31": 6_000}),
    ("2025-02-01", 10, {"2025-03-31": 30_000}),
    ("2025-02-02", 9, {"2025-03-31": 27_000}),
    ("2025-02-01", 4, {"2025-03-31": 12_000}),
    ("2025-12-25", 23, {"2025-12-31": 21_000, "2026-03-31": 48_000}),
    ("2026-01-22", 10, {"2026-03-31": 30_000}),
    ("2026-01-22", 37, {"2026-03-31": 0}),
    ("2024-12-15", 28, {"2024-12-31": 0, "2025-03-31": 0}),
])
def test_ird_examples(check_in, nights, quarters) -> None:
    r = receipt(STAY, check_in_date=check_in, nightly_charges_cents=[NIGHT] * nights)
    assert {q["quarter_end_date"]: q["tax_cents"] for q in r["quarters"]} == quarters
    assert r["tax_cents"] == sum(quarters.values())
    assert r["check_out_date"] == day(check_in, nights)


def test_three_nights_plus_one_free_night() -> None:
    assert receipt(STAY, nightly_charges_cents=[NIGHT] * 3 + [0])["tax_cents"] == 9_000


def test_28_night_boundary_is_marked_as_ird_practice() -> None:
    for nights, tax in ((26, 78_000), (27, 81_000), (28, 0), (29, 0)):
        r = receipt(STAY, nightly_charges_cents=[NIGHT] * nights)
        assert r["tax_cents"] == tax
        assert r["exemptions"] == ([] if tax else ["long_term_stay"])
        assert any("published practice" in n for n in r["notes"]) is (tax == 0)


def test_section_6_boundaries() -> None:
    for charge, tax in ((1_499, 0), (1_500, 45), (1_501, 45)):
        r = receipt(STAY, nightly_charges_cents=[charge])
        assert r["tax_cents"] == tax and r["nights_under_minimum_charge"] == (charge < 1_500)
    # Each night is tested by itself, and the number of rooms does not raise the daily charge.
    r = receipt(STAY, nightly_charges_cents=[1_499, NIGHT], rooms_booked=20)
    assert r["taxable_charges_cents"] == 20 * NIGHT and r["tax_cents"] == 60_000
    for count, exempt in ((0, True), (9, True), (10, False), (11, False)):
        r = receipt(STAY, hotel_room_count=count)
        assert (r["tax_cents"] == 0) is exempt and (r["exemptions"] == ["fewer_than_10_rooms"]) is exempt
        assert receipt(RETURN, hotel_room_count=count)["return_required"] is not exempt
    assert receipt(STAY, non_profit_society=True)["exemptions"] == ["non_profit_society"]
    unknown = {k: v for k, v in STAY.items() if k != "hotel_room_count"}
    assert "Assumes the hotel has 10 or more rooms" in receipt(unknown)["notes"][0]


def test_rate_changes_with_the_night() -> None:
    for check_in, rate, tax in (("2008-07-01", 0, 0), ("2024-12-30", 0, 0), ("2024-12-31", 0, 0),
                                ("2025-01-01", 300, 3_000), ("2025-01-02", 300, 3_000)):
        r = receipt(STAY, check_in_date=check_in)
        assert (r["quarters"][0]["rate_bps"], r["tax_cents"]) == (rate, tax)


def test_stays_against_a_nightly_recount() -> None:
    ends = {1: "-03-31", 2: "-06-30", 3: "-09-30", 4: "-12-31"}
    for start in ("2024-12-10", "2025-03-20", "2025-06-15", "2026-09-29", "2028-02-20"):
        for nights in range(1, 28):
            for rooms in (1, 3):
                charges = [1_350 + 6_737 * ((i * 5) % 7) for i in range(nights)]
                expected: dict[str, int] = {}
                for i, charge in enumerate(charges):
                    night = dt.date.fromisoformat(start) + dt.timedelta(days=i)
                    end = f"{night.year}{ends[-(-night.month // 3)]}"
                    taxed = night.year >= 2025 and charge >= 1_500
                    due = math.floor(Fraction(charge * 3, 100) + Fraction(1, 2)) * rooms if taxed else 0
                    expected[end] = expected.get(end, 0) + due
                r = receipt(STAY, check_in_date=start, nightly_charges_cents=charges, rooms_booked=rooms)
                assert {q["quarter_end_date"]: q["tax_cents"] for q in r["quarters"]} == expected
                assert r["total_charges_cents"] == sum(charges) * rooms
                assert sum(q["nights"] for q in r["quarters"]) == nights


def test_tax_rises_with_the_charge_and_half_cents_go_up() -> None:
    previous = 0
    for charge in range(150_000, 150_200):
        tax = receipt(STAY, nightly_charges_cents=[charge])["tax_cents"]
        assert tax >= previous
        previous = tax
    assert receipt(STAY, nightly_charges_cents=[150_049])["tax_cents"] == 4_501
    assert receipt(STAY, nightly_charges_cents=[150_050])["tax_cents"] == 4_502
    assert receipt(RETURN, taxable_charges_cents=150_050)["tax_cents"] == 4_502


def test_each_room_night_is_rounded() -> None:
    # HK$1,000.50 a night is HK$30.015 of tax. The IRD return ends with the total per room per night.
    assert receipt(STAY, nightly_charges_cents=[100_050] * 3)["tax_cents"] == 3 * 3_002
    assert receipt(STAY, nightly_charges_cents=[100_050], rooms_booked=3)["tax_cents"] == 3 * 3_002
    r = receipt(RETURN, taxable_charges_cents=3 * 100_050)
    assert r["tax_cents"] == 9_005 and "adjustment line" in r["rounding"]


def test_note_on_a_long_booking_cut_short() -> None:
    for check_in, nights, noted in (("2025-12-25", 23, True), ("2025-12-25", 28, False), ("2024-12-25", 23, False),
                                    ("2026-02-01", 23, False)):
        r = receipt(STAY, check_in_date=check_in, nightly_charges_cents=[NIGHT] * nights)
        assert any("cut short" in n for n in r["notes"]) is noted


@pytest.mark.parametrize("quarter,due", [
    ("2025-03-31", "2025-04-14"), ("2025-06-30", "2025-07-14"), ("2025-09-30", "2025-10-14"),
    ("2025-12-31", "2026-01-14"), ("2026-03-31", "2026-04-14"), ("2026-12-31", "2027-01-14"),
])
def test_return_is_due_on_day_14(quarter, due) -> None:
    for offset in (-1, 0, 1):
        r = receipt(RETURN, quarter_end_date=quarter, paid_date=day(due, offset), return_sent_date=due)
        assert r["tax_cents"] == 900_000 and r["return_required"] is True
        assert r["due_date"] == r["day_14"] == due
        assert r["paid_on_time"] is (offset <= 0) and r["return_sent_on_time"] is True
        assert r.get("maximum_fine_cents") == (2_500_000 if offset > 0 else None)


def test_no_return_for_a_quarter_at_0_percent() -> None:
    for quarter, required in (("2008-09-30", False), ("2024-12-31", False), ("2025-03-31", True)):
        r = receipt(RETURN, quarter_end_date=quarter)
        assert r["return_required"] is required and ("due_date" in r) is required
        assert r["tax_cents"] == (900_000 if required else 0)


def test_due_date_moves_on_from_weather_days_and_sundays() -> None:
    step = "tier1_official_vectors"
    r = receipt(RETURN, step, severe_weather_dates=["2026-04-14"], paid_date="2026-04-15")
    assert (r["day_14"], r["due_date"], r["paid_on_time"]) == ("2026-04-14", "2026-04-15", True)
    r = receipt(RETURN, step, severe_weather_dates=["2026-04-14", "2026-04-15"], paid_date="2026-04-17")
    assert r["due_date"] == "2026-04-16" and r["paid_on_time"] is False
    # A warning on any other day changes nothing.
    assert receipt(RETURN, severe_weather_dates=["2026-04-13", "2026-04-15"])["due_date"] == "2026-04-14"
    # 14 October 2029 is a Sunday. The holiday table does not reach 2029.
    r = receipt(RETURN, step, quarter_end_date="2029-09-30")
    assert r["due_date"] == "2029-10-15" and r["holiday_coverage_complete"] is False
    assert receipt(RETURN)["holiday_coverage_complete"] is True
    # Warnings up to 17 April 2025 run into Good Friday, a Saturday holiday, Easter Sunday and Easter Monday.
    r = receipt(RETURN, step, quarter_end_date="2025-03-31", severe_weather_dates=[f"2025-04-{d}" for d in range(14, 18)])
    assert r["due_date"] == "2025-04-22"
    # An ordinary Saturday is not a public holiday.
    r = receipt(RETURN, step, quarter_end_date="2025-06-30", severe_weather_dates=[f"2025-07-{d}" for d in range(14, 19)])
    assert r["due_date"] == "2025-07-19" and dt.date(2025, 7, 19).weekday() == 5
    assert receipt(RETURN, step, quarter_end_date="2028-09-30")["due_date"] == "2028-10-14"


def test_departure_rate_follows_the_ticket() -> None:
    for bought, flown, tax, differs in (
        ("2025-09-29", "2025-09-30", 12_000, False),
        ("2025-09-30", "2025-09-30", 12_000, False),
        ("2025-09-30", "2025-10-01", 12_000, True),
        ("2025-09-30", "2026-06-01", 12_000, True),
        ("2025-10-01", "2025-10-01", 20_000, False),
        ("2025-10-02", "2026-06-01", 20_000, False),
    ):
        r = receipt(FLIGHT, "tier1_official_vectors" if differs else "tier2_boundary_swept",
                    ticket_purchase_date=bought, departure_date=flown)
        assert r["tax_cents"] == r["rate_cents"] == tax and r["refundable_if_paid_cents"] == 0
        assert r.get("schedule_1_amount_on_departure_cents") == (20_000 if differs else None)
        assert any("says which date fixes the rate" in n for n in r["notes"]) is differs


def test_age_12_boundary() -> None:
    for age, tax in ((0, 0), (10, 0), (11, 0), (12, 20_000), (13, 20_000)):
        assert receipt(FLIGHT, age_years=age)["tax_cents"] == tax


@pytest.mark.parametrize("arrival,stay,air,land", [
    # Sch. 2 para. 2A was same day only for arrivals before 2025-10-01. Para. 2B did not exist.
    ("2025-09-29", 0, True, False), ("2025-09-29", 1, False, False),
    ("2025-09-30", 0, True, False), ("2025-09-30", 1, False, False),
    ("2025-10-01", 0, True, True), ("2025-10-01", 1, True, True), ("2025-10-01", 2, False, False),
    ("2026-02-28", 1, True, True), ("2026-02-28", 2, False, False),
])
def test_transfer_windows(arrival, stay, air, land) -> None:
    dates = dict(ticket_purchase_date="2025-09-01", arrival_date=arrival, departure_date=day(arrival, stay))
    tier = "tier1_official_vectors" if dates["departure_date"] >= "2025-10-01" else "tier2_boundary_swept"
    for case, exempt, paragraph in ((dict(FLIGHT, arrival_route="by_air"), air, "2A"), (LAND, land, "2B")):
        r = receipt(case, tier, **dates)
        assert r["exempt"] is exempt and r["tax_cents"] == (0 if exempt else 12_000)
        assert r["exemption_paragraphs"] == ([f"Sch. 2 para. {paragraph}"] if exempt else [])
        assert (r["transfer_not_exempt_reason"] is None) is exempt
        assert r["refundable_if_paid_cents"] == (12_000 if exempt else 0)


def test_leaving_by_land_or_sea_blocks_only_the_land_transfer() -> None:
    for stay in (0, 1):
        dates = dict(arrival_date="2026-04-04", departure_date=day("2026-04-04", stay))
        assert receipt(LAND, **dates)["tax_cents"] == 0
        r = receipt(LAND, left_by_land_or_sea=True, **dates)
        assert r["tax_cents"] == 20_000
        assert r["transfer_not_exempt_reason"] == "left_by_land_or_sea_on_departure_day_or_day_before"
    # Flew in on 10 June, went to Shenzhen, came back by land on 11 June and flew out that day.
    trip = dict(ticket_purchase_date="2026-05-01", departure_date="2026-06-11")
    r = receipt(LAND, left_by_land_or_sea=True, arrival_date="2026-06-11", **trip)
    assert r["tax_cents"] == 20_000 and any("Use by_air instead" in n for n in r["notes"])
    assert receipt(FLIGHT, arrival_route="by_air", arrival_date="2026-06-10", **trip)["tax_cents"] == 0
    # Age still exempts a child whose transfer does not qualify.
    r = receipt(LAND, left_by_land_or_sea=True, arrival_date="2026-04-04", age_years=11)
    assert r["tax_cents"] == 0 and r["exemption_paragraphs"] == ["Sch. 2 para. 11"]


def test_other_classes_and_refunds() -> None:
    for route, paragraph in (("airside_transit", "1 or 2"), ("restricted_area_transfer", "12")):
        r = receipt(FLIGHT, arrival_route=route)
        assert r["tax_cents"] == 0 and r["exemption_paragraphs"] == [f"Sch. 2 para. {paragraph}"]
        assert r["refund_days_from_departure"] == 28
    r = receipt(FLIGHT, arrival_route="other_listed_class")
    assert r["tax_cents"] == 0 and any("The tool does not check it" in n for n in r["notes"])
    # The refund site took restricted area transfers only from 3 November 2026.
    before = "airport_authority_or_civil_aviation_department"
    for route, flown, source in (
        ("airside_transit", "2025-09-30", before), ("airside_transit", "2025-10-01", "airport_authority_platform"),
        ("restricted_area_transfer", "2025-09-30", before), ("restricted_area_transfer", "2025-10-01", "airport_authority"),
        ("restricted_area_transfer", "2026-11-02", "airport_authority"),
        ("restricted_area_transfer", "2026-11-03", "airport_authority_platform"),
    ):
        r = execute_tool(TOOL, dict(FLIGHT, ticket_purchase_date="2025-09-01", departure_date=flown, arrival_route=route))
        assert r["refund_from"] == source
        assert any("apdtrefund.hk" in n for n in r["notes"]) is (source == "airport_authority_platform")
    r = receipt(FLIGHT, did_not_depart=True)
    assert r["tax_cents"] == 0 and r["exempt"] is False
    assert r["refundable_if_paid_cents"] == 20_000 and r["refund_from"] == "airline_or_agent"
    assert "refund_from" not in receipt(FLIGHT)


@pytest.fixture
def client():
    RATE_LIMITER.configure(limit_rpm=10_000)
    try:
        yield TestClient(app)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_schema_and_omitted_flags(client) -> None:
    schema = TOOLS[0]["inputSchema"]
    assert schema["additionalProperties"] is False
    # Descriptions that decide which figure or date a caller enters.
    for field, words in (
        ("hotel_room_count", "same business registration"), ("non_profit_society", "neither set up nor run"),
        ("nightly_charges_cents", "the hotel's own rate to the agent"), ("nightly_charges_cents", "no-show"),
        ("taxable_charges_cents", "billed but not yet paid"), ("quarter_end_date", "closed"),
        ("departure_date", "the new ticket's day"), ("arrival_route", "Choose this over by_land_or_sea"),
        ("arrival_route", "by_air: arrived on a flight"), ("ticket_purchase_date", "use the new purchase"),
        ("arrival_route", "Vietnamese refugees"),
    ):
        assert words in schema["properties"][field]["description"], field
    for base, flags in ((STAY, ("non_profit_society",)), (RETURN, ("non_profit_society",)), (FLIGHT, ("did_not_depart",))):
        expected = receipt(base)
        for flag in flags:
            response = client.post(f"/v1/eval/{TOOL}", json={**base, flag: False})
            assert response.status_code == 200 and response.json() == expected


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    land = dict(LAND, arrival_date="2026-04-04")
    for base in (STAY, RETURN, FLIGHT, land):
        for key in base:
            reject({**base, key: None})
            if key != "hotel_room_count":
                reject({k: v for k, v in base.items() if k != key})
        reject(dict(base, unknown=1))
        reject(dict(base, mode="hotel"))
    for base, key in ((STAY, "rooms_booked"), (STAY, "hotel_room_count"), (RETURN, "taxable_charges_cents"),
                      (FLIGHT, "age_years")):
        for bad in (True, False, 1.0, 1.5, -1, "1", 10**16):
            reject({**base, key: bad})
    for bad in ([], NIGHT, "1", [True], [1.0], [-1], [None], ["1"], [10**12 + 1], [NIGHT] * 367):
        reject(dict(STAY, nightly_charges_cents=bad))
    for bad in ("2026-04-14", [20260414], ["2026-4-14"], [" 2026-04-14"], ["2026-04-14"] * 17):
        reject(dict(RETURN, severe_weather_dates=bad))
    for base, key in ((STAY, "check_in_date"), (RETURN, "quarter_end_date"), (RETURN, "paid_date"),
                      (RETURN, "return_sent_date"), (FLIGHT, "ticket_purchase_date"), (FLIGHT, "departure_date"),
                      (land, "arrival_date")):
        for bad in ("2026-02-30", "2026-3-31", "2026-03-31 ", 20260331, True, "2101-03-31"):
            reject({**base, key: bad})
    for base, key in ((STAY, "non_profit_society"), (FLIGHT, "did_not_depart"), (land, "left_by_land_or_sea")):
        for bad in (0, 1, "true"):
            reject({**base, key: bad})
    for bad in (
        dict(STAY, rooms_booked=0), dict(STAY, check_in_date="2008-06-30"), dict(STAY, age_years=40),
        dict(RETURN, quarter_end_date="2026-03-30"), dict(RETURN, quarter_end_date="2026-04-30"),
        dict(RETURN, quarter_end_date="2008-06-30"), dict(RETURN, paid_date="2026-03-31"),
        dict(FLIGHT, ticket_purchase_date="2026-04-06"), dict(FLIGHT, ticket_purchase_date="2004-01-08"),
        dict(FLIGHT, ticket_purchase_date="2022-07-01", departure_date="2022-07-21"),
        dict(FLIGHT, arrival_route="land"), dict(FLIGHT, arrival_route="by_air"),
        dict(FLIGHT, arrival_date="2026-04-05"), dict(FLIGHT, left_by_land_or_sea=False),
        dict(land, arrival_date="2026-04-06"), dict(land, arrival_route="by_air"),
        dict(FLIGHT, hotel_room_count=10),
    ):
        reject(bad)
