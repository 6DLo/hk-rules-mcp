"""Cap. 128 and Cap. 128B (land registration). Expected results come from the text of the legislation, two Court of Appeal judgments and
the Land Registry's circulars, with a calendar and a fee table written out here rather than read from the rule or the fact files."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap128_land_registration import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_land_registration_eval"
NAME = "cap128_land_registration.json"
TIER1, TIER2 = "tier1_official_vectors", "tier2_boundary_swept"
DEED, JUDGMENT, CHARGE, LIS = "deed_or_other_instrument", "judgment_or_order", "charging_order", "lis_pendens"
ITEM_1, AGREEMENT, LEASE = "transfer_mortgage_or_release", "agreement_for_sale_or_mortgage", "lease"
COVENANT, OTHER, TRANSFER, RETURNED = ("deed_of_mutual_covenant", "court_probate_or_other", "transfer_of_mortgages",
                                       "withheld_document_returned")
# HK dollars: first day, item 1(a), 1(b), items 2, 3 and 5, item 6. From the Schedule and L.N. 79 of 2025.
FEES = [("1997-07-01", 230, 450, 210, 2000), ("2025-07-16", 265, 520, 280, 2660), ("2026-07-01", 305, 605, 375, 3540),
        ("2027-07-01", 355, 700, 510, 4750)]
# General holidays gazetted for 2026 that do not fall on a Sunday.
HOLIDAYS = {"2026-01-01", "2026-02-17", "2026-02-18", "2026-02-19", "2026-04-03", "2026-04-04", "2026-04-06", "2026-04-07", "2026-05-01",
            "2026-05-25", "2026-06-19", "2026-07-01", "2026-09-26", "2026-10-01", "2026-10-19", "2026-12-25", "2026-12-26"}


def doc(kind: str, made: str | None = None, registered: str | None = None, *again: str) -> dict:
    fields = {"type": kind, "document_date": made, "registration_date": registered, "re_registration_dates": list(again)}
    return {k: v for k, v in fields.items() if v}


def rank(*documents: dict, tier: str = TIER2, **changes) -> dict:
    r = execute_tool(TOOL, {"mode": "priority", "documents": list(documents), **changes})
    assert r["verification_tier"] == tier, r
    return r


def fee(kind: str, day: str, **changes) -> dict:
    r = execute_tool(TOOL, {"mode": "fee", "registration_type": kind, "received_date": day, **changes})
    assert r["verification_tier"] == TIER2
    return r


def refuse(case: dict, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, case)
    RATE_LIMITER.configure(limit_rpm=None)
    with TestClient(app) as client:
        assert client.post(f"/v1/eval/{TOOL}", json=case).status_code == 422


def shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def month_end(day: str) -> str:
    """Walk forward to the same day number in the next month, or stop at that month's last day."""
    start = now = date.fromisoformat(day)
    while now.month == start.month:
        now += timedelta(days=1)
    while now.day != start.day and (now + timedelta(days=1)).month == now.month:
        now += timedelta(days=1)
    return now.isoformat()


def is_closed(day: str) -> bool:
    return date.fromisoformat(day).strftime("%a") == "Sun" or day in HOLIDAYS


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 15
    for v in vectors:
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- Priority --------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", [DEED, JUDGMENT])
def test_the_month_for_every_day_of_2026(kind: str) -> None:
    for i in range(334):  # To 30 November, so that the month ends in a year whose holidays are listed above.
        made = shift("2026-01-01", i)
        last = month_end(made)
        row = rank(doc(kind, made))["documents"][0]
        assert row["last_day_to_relate_back"] == last, made
        open_days = [d for d in (shift(last, -n) for n in range(12)) if not is_closed(d) and date.fromisoformat(d).weekday() < 5]
        assert row["last_open_day_to_relate_back"] == open_days[0], made
        for registered, in_time in ((made, True), (shift(last, -1), True), (last, True), (shift(last, 1), False)):
            tier = TIER1 if not in_time and is_closed(last) else TIER2
            row = rank(doc(kind, made, registered), tier=tier)["documents"][0]
            assert row["registered_within_one_month"] is in_time
            assert row["priority_date"] == (made if in_time else registered)
            assert (row["priority_from"], row["section"]) == (("document_date", "5") if in_time else ("registration_date", "3(1)"))


@pytest.mark.parametrize(("made", "last"), [
    ("2026-01-28", "2026-02-28"), ("2026-01-29", "2026-02-28"), ("2026-01-31", "2026-02-28"), ("2026-02-28", "2026-03-28"),
    ("2028-01-30", "2028-02-29"), ("2028-02-29", "2028-03-29"), ("2026-03-31", "2026-04-30"), ("2026-12-15", "2027-01-15"),
])
def test_short_months_and_year_end(made: str, last: str) -> None:
    row = rank(doc(DEED, made))["documents"][0]
    assert row["last_day_to_relate_back"] == last == month_end(made)


def test_charging_orders_and_lis_pendens_start_the_next_day() -> None:
    for kind in (CHARGE, LIS):
        for made in (None, "2026-01-05"):  # The date of the order or writ makes no difference.
            r = rank(doc(kind, made, "2026-02-28"), doc(DEED, "2026-02-28", "2026-03-20"), doc(DEED, "2026-03-01", "2026-03-20"))
            row = r["documents"][0]
            assert (row["priority_date"], row["priority_from"], row["section"]) == ("2026-03-01", "day_after_registration", "5A")
            assert row["last_day_to_relate_back"] is None and row["registered_within_one_month"] is None
            assert r["priority_order"] == [[2], [1], [3]]


def test_dates_from_the_court_of_appeal() -> None:
    # [2022] HKCA 1146, para. 21.
    r = rank(doc(CHARGE, "2017-11-20", "2017-11-23"), doc(DEED, "2018-01-03", "2018-01-19"))
    assert r["priority_order"] == [[1], [2]]
    # The dates described in [2025] HKCA 675, para. 81: from 3 March for the charging order, and 13 March for both deeds.
    r = rank(doc(CHARGE, "1982-03-01", "1982-03-02"), doc(DEED, "1982-03-13", "1982-03-17"), doc(DEED, "1982-03-13", "1982-04-08"))
    assert [row["priority_date"] for row in r["documents"]] == ["1982-03-03", "1982-03-13", "1982-03-13"]
    assert r["priority_order"] == [[1], [2, 3]]
    assert [row["tied_with"] for row in r["documents"]] == [[], [3], [2]]
    assert any("same priority date" in note for note in r["notes"])


def test_random_sets_against_a_pairwise_check() -> None:
    """Compare every pair by the words of ss. 3, 5 and 5A, on a time line that has two moments in each day."""
    rng = random.Random(128)
    for _ in range(1500):
        documents, moments = [], []
        for _ in range(rng.randint(2, 6)):
            kind = rng.choice([DEED, JUDGMENT, CHARGE, LIS])
            made = shift("2026-03-01", rng.randint(0, 40))
            registered = shift(made, rng.choice([0, 1, 5, 27, 28, 29, 30, 31, 32, 33, 45]))
            documents.append(doc(kind, made, registered))
            if kind in (CHARGE, LIS):
                moments.append(shift(registered, 1) + " start")
            else:
                moments.append((made if registered <= month_end(made) else registered) + " ~day")  # "~" sorts after any letter.
        r = execute_tool(TOOL, {"mode": "priority", "documents": documents})
        ranks = [row["rank"] for row in r["documents"]]
        for i, first in enumerate(moments):
            for j, second in enumerate(moments):
                assert (ranks[i] < ranks[j]) == (first < second) and (ranks[i] == ranks[j]) == (first == second), documents
        assert [p for group in r["priority_order"] for p in group] == sorted(range(1, len(ranks) + 1), key=lambda p: (ranks[p - 1], p))
        assert sorted(set(ranks)) == list(range(1, len(r["priority_order"]) + 1))


def test_a_month_that_ends_on_a_holiday_is_not_extended_but_is_flagged() -> None:
    # 6 April 2026 is Easter Monday and 7 April is also a holiday, so an extended month would end on Wednesday 8 April.
    rival = doc(DEED, "2026-03-20", "2026-03-25")
    for day, flagged in (("2026-04-07", True), ("2026-04-08", True), ("2026-04-09", False)):
        r = rank(doc(DEED, "2026-03-06", day), rival, tier=TIER1 if flagged else TIER2)
        assert r["priority_order"] == [[2], [1]]
        assert r["priority_order_if_extended"] == ([[1], [2]] if flagged else None)
        assert any("CACV 220/2000" in note for note in r["notes"]) is flagged
    # A Saturday is not a public holiday.
    r = rank(doc(DEED, "2026-02-14", "2026-03-16"))
    assert r["documents"][0]["last_day_to_relate_back"] == "2026-03-14" and r["priority_order_if_extended"] is None
    assert r["documents"][0]["last_open_day_to_relate_back"] == "2026-03-13"


def test_years_without_holiday_data() -> None:
    row = rank(doc(DEED, "2030-05-07", "2030-06-07"))["documents"][0]
    assert row["last_open_day_to_relate_back"] is None and row["registered_within_one_month"]
    for days, tier in ((1, TIER1), (7, TIER1), (8, TIER2)):
        r = rank(doc(DEED, "2030-05-07", shift("2030-06-07", days)), tier=tier)
        assert any("not on file" in note for note in r["notes"] if "up to 7 days late" in note) is (tier == TIER1)


def test_the_last_open_day_needs_holidays_for_every_day_checked() -> None:
    # The holidays on file are for 2025 to 2027. These months end on 1 January 2028 and 1 January 2025.
    for made in ("2027-12-01", "2024-12-01"):
        assert rank(doc(DEED, made))["documents"][0]["last_open_day_to_relate_back"] is None
    files = [pin["file"] for pin in rank(doc(DEED, "2026-01-05"))["fact_provenance"]]
    assert files == ["facts/cap128_land_registration.json", "facts/hk_public_holidays.json"]
    assert len(rank(doc(CHARGE, None, "2026-01-05"))["fact_provenance"]) == len(fee(LEASE, "2026-01-05")["fact_provenance"]) == 1


def test_wording_of_the_legal_notes() -> None:
    late = " ".join(rank(doc(DEED, "2026-02-15", "2026-03-16"), tier=TIER1)["notes"])
    assert "Cap. 1 s. 71(1)(b) extends periods of days, not months" in late
    unregistered = " ".join(rank(doc(DEED, "2026-02-15"))["notes"])
    assert "genuine leases at full market rent for up to 3 years, and regulated tenancies" in unregistered


def test_unregistered_documents() -> None:
    r = rank(doc(DEED, "2026-01-05"), doc(DEED, "2026-01-20", "2026-01-30"), doc(LIS), tier=TIER2)
    first, _, action = r["documents"]
    assert (first["rank"], first["priority_date"], first["priority_from"], first["section"]) == (None, None, "not_registered", "3(2)")
    assert action["section"] == "16" and r["priority_order"] == [[2]]
    assert any("void against a later buyer or lender" in note for note in r["notes"])
    assert rank(doc(CHARGE))["priority_order"] == []
    assert not any("void" in note for note in rank(doc(DEED, "2026-01-05", "2026-01-06"))["notes"])


def test_an_earlier_deed_behind_a_court_document_is_flagged() -> None:
    order = doc(CHARGE, None, "2026-02-10")
    for deed, tier in (
        (doc(DEED, "2026-01-05", "2026-02-20"), TIER1), (doc(DEED, "2026-01-05"), TIER1), (doc(DEED, "2026-02-10"), TIER1),
        (doc(DEED, "2026-02-11", "2026-02-20"), TIER2), (doc(DEED, "2026-01-05", "2026-02-05"), TIER2),
    ):
        r = rank(deed, order, tier=tier)
        assert noted(r, "already parted with the property") is (tier == TIER1)
    assert rank(doc(DEED, "2026-01-05"), doc(CHARGE))["priority_order"] == []
    assert rank(doc(JUDGMENT, "2026-01-05", "2026-02-20"), order)["priority_order"] == [[2], [1]]  # A judgment is not a transfer.


def noted(r: dict, words: str) -> bool:
    return any(words in note for note in r["notes"])


def test_a_registration_ends_after_five_years() -> None:
    for kind in (JUDGMENT, CHARGE, LIS):
        order = doc(kind, "2020-03-02", "2020-03-02")
        r = rank(order, doc(DEED, "2025-03-02", "2025-03-02"))
        assert r["documents"][0]["registration_lapses_after"] == "2025-03-02" and r["priority_order"] == [[1], [2]]
        r = rank(order, doc(DEED, "2025-03-03", "2025-03-03"), tier=TIER1)
        row = r["documents"][0]
        assert (row["rank"], row["priority_date"], row["priority_from"], row["section"]) == (None, None, "registration_ended", "17")
        assert row["registration_date"] == "2020-03-02" and r["priority_order"] == [[2]]
        assert noted(r, "document 1 had ended by 2025-03-03")
        # The same with no later document, judged on a given date.
        assert rank(order, assessment_date="2025-03-02")["priority_order"] == [[1]]
        assert rank(order, tier=TIER1, assessment_date="2025-03-03")["priority_order"] == []
    # A deed made within the 5 years but registered after them.
    rank(doc(LIS, None, "2020-03-02"), doc(DEED, "2025-02-25", "2025-03-10"), tier=TIER1)
    assert rank(doc(CHARGE, None, "2024-02-29"))["documents"][0]["registration_lapses_after"] == "2029-02-28"
    assert rank(doc(DEED, "2020-03-02", "2020-03-02"))["documents"][0]["registration_lapses_after"] is None
    rank(doc(CHARGE, None, "2026-01-05"), assessment_date="2026-01-05")  # The same day is allowed.
    assert rank(doc(DEED, "2010-03-02", "2010-03-02"), assessment_date="2026-12-24")["priority_order"] == [[1]]  # A deed does not lapse.


def test_no_assessment_date_warns_about_an_old_registration() -> None:
    case = doc(JUDGMENT, "2010-03-10", "2010-03-15"), doc(DEED, "2012-01-05", "2012-01-10")
    r = rank(*case)
    assert r["priority_order"] == [[1], [2]] and r["assessment_date"] is None and noted(r, "No assessment_date was given")
    r = rank(*case, tier=TIER1, assessment_date="2026-12-24")
    assert r["priority_order"] == [[2]] and r["assessment_date"] == "2026-12-24" and not noted(r, "No assessment_date was given")


def test_last_open_day_to_register_again() -> None:
    # The 5 years end on Sunday 15 March 2026, Tuesday 7 April 2026 (the day after Easter Monday), and in a year with no holidays on file.
    for registered, last in (("2021-03-15", "2026-03-13"), ("2021-04-07", "2026-04-02"), ("2021-03-18", "2026-03-17"), ("2025-03-18", None)):
        r = rank(doc(CHARGE, None, registered))
        assert r["documents"][0]["last_open_day_to_re_register"] == last
        assert noted(r, "Do so well before registration_lapses_after")
    ended = rank(doc(CHARGE, None, "2021-03-15"), tier=TIER1, assessment_date="2026-03-16")
    assert ended["documents"][0]["last_open_day_to_re_register"] is None


def test_registered_again() -> None:
    deed = doc(DEED, "2020-01-06", "2020-01-10")
    # In time, on the last day: the order keeps its place, but the receipt says that this is assumed.
    r = rank(doc(CHARGE, None, "2018-03-10", "2023-03-10"), deed, tier=TIER1)
    row = r["documents"][0]
    assert (row["priority_date"], row["registration_date"], row["registration_lapses_after"]) == ("2018-03-11", "2018-03-10", "2028-03-10")
    assert r["priority_order"] == [[1], [2]] and noted(r, "Document 1 was registered again in time") and not noted(r, "only after")
    # One day late: it starts afresh, as in HCMP 1903/1998.
    for kind, starts in ((CHARGE, "2023-03-12"), (LIS, "2023-03-12"), (JUDGMENT, "2023-03-11")):
        r = rank(doc(kind, "2018-03-10", "2018-03-10", "2023-03-11"), deed, tier=TIER1)
        assert r["documents"][0]["priority_date"] == starts and r["priority_order"] == [[2], [1]]
        assert noted(r, "Document 1 was registered again only after") and not noted(r, "again in time")
    # A gap and then a registration in time, and the 5 years running from the latest one.
    r = rank(doc(CHARGE, None, "2010-01-04", "2016-01-04", "2020-12-30"), deed, tier=TIER1, assessment_date="2025-12-30")
    assert (r["documents"][0]["priority_date"], r["documents"][0]["registration_lapses_after"]) == ("2016-01-05", "2025-12-30")
    assert r["priority_order"] == [[1], [2]] and noted(r, "again in time") and noted(r, "only after")
    assert r["documents"][0]["registration_date"] == "2010-01-04"  # As given, not the one it counts from.
    r = rank(doc(CHARGE, None, "2010-01-04", "2016-01-04", "2020-12-30"), deed, tier=TIER1, assessment_date="2025-12-31")
    assert r["priority_order"] == [[2]] and not noted(r, "again in time") and not noted(r, "only after")


def test_notes_on_section_5_and_late_registration() -> None:
    first, second = doc(DEED, "2026-03-02", "2026-03-30"), doc(DEED, "2026-03-10", "2026-03-11")
    r = rank(first, second)
    assert r["priority_order"] == [[1], [2]] and noted(r, "as if Cap. 128 had not been passed (s. 5)")
    assert not noted(rank(first), "as if Cap. 128") and not noted(rank(first, doc(CHARGE, None, "2026-04-20")), "as if Cap. 128")
    # [2026] HKCFI 5926: legal charges of 5 November 2024 registered on 23 December 2025, and agreements of 4 December 2025.
    r = rank(doc(DEED, "2024-11-05", "2025-12-23"), doc(DEED, "2025-12-04", "2025-12-16"))
    assert r["priority_order"] == [[2], [1]] and noted(r, "Document 1 was registered late, behind a deed made after it")
    assert r["documents"][1]["priority_date"] == "2025-12-04"
    for others in ((), (doc(DEED, "2024-10-01", "2024-10-02"),), (doc(CHARGE, None, "2025-12-01"),), (doc(DEED, "2026-01-05", "2026-01-06"),)):
        r = execute_tool(TOOL, {"mode": "priority", "documents": [doc(DEED, "2024-11-05", "2025-12-23"), *others]})
        assert not noted(r, "was registered late, behind")


def test_title_registration_note() -> None:
    for r in (rank(doc(DEED, "2026-12-01", "2026-12-31")), fee(LEASE, "2026-12-31")):
        assert not noted(r, "Cap. 585")
    for r in (rank(doc(DEED, "2026-12-01", "2027-01-01")), rank(doc(DEED, "2027-01-01")), rank(doc(CHARGE, None, "2027-01-01")),
              rank(doc(DEED, "2026-01-05"), assessment_date="2027-01-01"), fee(LEASE, "2027-01-01"),
              rank(doc(CHARGE, None, "2022-06-01", "2027-01-01"), tier=TIER1)):
        assert noted(r, "Cap. 585")


# --- Fee -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("period", range(len(FEES)))
def test_fees_on_the_first_and_last_day_of_each_period(period: int) -> None:
    first, low, high, flat, lot = FEES[period]
    following = FEES[period + 1] if period + 1 < len(FEES) else None
    days = [first, shift(following[0], -1) if following else "2099-12-31"]
    for day in days:
        for amount, dollars, item in ((74_999_999, low, "1(a)"), (75_000_000, low, "1(a)"), (75_000_001, high, "1(b)"), (10_000, low, "1(a)")):
            r = fee(ITEM_1, day, consideration_cents=amount)
            assert (r["fee_cents"], r["schedule_item"], r["fee_period_from"]) == (dollars * 100, item, first)
            assert r["next_change_date"] == (following[0] if following else None)
            assert r["fee_after_next_change_cents"] == (following[1 if item == "1(a)" else 2] * 100 if following else None)
        for kind, item in ((AGREEMENT, "2"), (LEASE, "3"), (OTHER, "5")):
            r = fee(kind, day)
            assert (r["fee_cents"], r["schedule_item"]) == (flat * 100, item)
        for count, lots in ((1, 1), (99, 1), (100, 1), (101, 2), (200, 2), (201, 3)):
            assert fee(TRANSFER, day, mortgages_transferred=count)["fee_cents"] == lots * lot * 100
        for units, dollars in ((1, 1000), (10, 1000), (11, 2000)):
            r = fee(COVENANT, day, property_units=units)
            assert (r["fee_cents"], r["next_change_date"], r["fee_period_from"]) == (dollars * 100, None, None)


def test_half_past_one_on_the_day_before_a_rise() -> None:
    # Circular Memoranda Nos. 2/25 and 2/26. The same rule is assumed for 2027.
    for before, after in zip(FEES, FEES[1:]):
        eve = shift(after[0], -1)
        assert fee(LEASE, eve)["fee_cents"] == fee(LEASE, eve, received_after_1_30_pm=False)["fee_cents"] == before[3] * 100
        assert fee(LEASE, eve, received_after_1_30_pm=True)["fee_cents"] == after[3] * 100
        assert fee(LEASE, shift(eve, -1), received_after_1_30_pm=True)["fee_cents"] == before[3] * 100
    assert "had not yet announced" in fee(LEASE, "2027-07-01")["notes"][0]
    assert "had not yet announced" not in fee(LEASE, "2027-06-30")["notes"][0]


def test_no_or_nominal_consideration() -> None:
    for first, low, high, _, _ in FEES:
        for extra, refund in (({}, None), ({"property_value_cents": 75_000_000}, high - low), ({"property_value_cents": 75_000_001}, 0)):
            r = fee(ITEM_1, first, no_or_nominal_consideration=True, **extra)
            assert (r["fee_cents"], r["schedule_item"]) == (high * 100, "1(b)")
            assert r["possible_refund_cents"] == (None if refund is None else refund * 100)
            assert "refund" in r["notes"][0]
    for amount, warned in ((100_000, True), (75_000_000, True), (75_000_001, False)):
        assert noted(fee(ITEM_1, "2026-12-24", consideration_cents=amount), "only nominal (s. 27(3))") is warned
    assert fee(ITEM_1, "2026-12-24", consideration_cents=10_000, no_or_nominal_consideration=False)["possible_refund_cents"] is None


def test_every_day_a_withheld_document_is_out() -> None:
    for days in range(120):
        r = fee(RETURNED, shift("2025-06-20", days), collected_date="2025-06-20")
        started = len([d for d in range(0, days + 1) if d % 28 == 0])  # A new period starts on days 1, 29, 57 and so on.
        assert (r["periods_of_28_days"], r["fee_cents"]) == (started, started * 20_000)
        assert r["last_day_at_this_fee"] == shift("2025-06-20", started * 28 - 1)


# --- Bad input -------------------------------------------------------------------------------------


def _fee_case(**changes) -> dict:
    return {"mode": "fee", "registration_type": ITEM_1, "received_date": "2026-12-24", **changes}


def _rank_case(*documents) -> dict:
    return {"mode": "priority", "documents": list(documents)}


@pytest.mark.parametrize(("case", "match"), [
    ({}, "mode"), ({"mode": "fee"}, "Missing for fee: registration_type, received_date"), ({"mode": "priority"}, "Missing for priority"),
    (_fee_case(documents=[]), "inapplicable"), ({**_rank_case(doc(CHARGE)), "received_date": "2026-01-01"}, "inapplicable"),
    (_fee_case(consideration_cents=None), "null"), (_rank_case({"type": DEED, "document_date": None}), "null"),
    (_rank_case(), "1 to 20"), (_rank_case(*[doc(CHARGE)] * 21), "1 to 20"), ({"mode": "priority", "documents": "x"}, "1 to 20"),
    (_rank_case("x"), "may have only"), (_rank_case({"type": DEED, "name": "x"}), "may have only"),
    (_rank_case({"type": "will"}), "type"), (_rank_case(doc(DEED)), "needs document_date"), (_rank_case(doc(JUDGMENT)), "needs document_date"),
    (_rank_case(doc(DEED, "2026-02-02", "2026-02-01")), "before its document_date"),
    (_rank_case(doc(DEED, "1981-06-07")), "from 1981-06-08"), (_rank_case(doc(DEED, "2100-01-01")), "to 2099-12-31"),
    (_rank_case(doc(DEED, "20260101")), "YYYY-MM-DD"),
    (_rank_case(doc(DEED, "2020-01-06", "2020-01-10", "2024-01-10")), "does not apply to deed_or_other_instrument"),
    (_rank_case(doc(CHARGE, None, None, "2024-01-10")), "needs registration_date"),
    (_rank_case(doc(CHARGE, None, "2020-01-10", "2020-01-10")), "in order"),
    (_rank_case(doc(CHARGE, None, "2020-01-10", "2024-01-10", "2023-01-10")), "in order"),
    (_rank_case({**doc(CHARGE, None, "2020-01-10"), "re_registration_dates": "2024-01-10"}), "list of at most 20"),
    (_rank_case(doc(CHARGE, None, "2020-01-10", *["2024-01-10"] * 21)), "list of at most 20"),
    ({**_rank_case(doc(CHARGE, None, "2026-01-05")), "assessment_date": "2026-01-04"}, "assessment_date is before"),
    ({**_rank_case(doc(CHARGE, None, "2020-01-05", "2024-01-05")), "assessment_date": "2024-01-04"}, "assessment_date is before"),
    ({**_rank_case(doc(CHARGE)), "assessment_date": "1981-06-07"}, "from 1981-06-08"),
    (_fee_case(consideration_cents=10_000, assessment_date="2026-12-24"), "inapplicable"),
    (_fee_case(), "either consideration_cents"), (_fee_case(no_or_nominal_consideration=False), "either consideration_cents"),
    (_fee_case(consideration_cents=10_000, no_or_nominal_consideration=True), "either consideration_cents"),
    (_fee_case(consideration_cents=9_999), "below HK"), (_fee_case(consideration_cents=-1), "consideration_cents"),
    (_fee_case(consideration_cents=10**13 + 1), "consideration_cents"), (_fee_case(consideration_cents=True), "consideration_cents"),
    (_fee_case(consideration_cents=10_000, property_value_cents=1), "needs no_or_nominal"),
    (_fee_case(consideration_cents=10_000, received_after_1_30_pm="no"), "received_after_1_30_pm"),
    (_fee_case(consideration_cents=10_000, property_units=1), "property_units does not apply"),
    (_fee_case(consideration_cents=10_000, received_date="1997-06-30"), "from 1997-07-01"),
    (_fee_case(registration_type=LEASE, consideration_cents=10_000), "does not apply to lease"),
    (_fee_case(registration_type="gift"), "registration_type"),
    (_fee_case(registration_type=COVENANT), "needs property_units"), (_fee_case(registration_type=COVENANT, property_units=0), "property_units"),
    (_fee_case(registration_type=TRANSFER), "needs mortgages_transferred"),
    (_fee_case(registration_type=TRANSFER, mortgages_transferred=1_000_001), "mortgages_transferred"),
    (_fee_case(registration_type=RETURNED), "needs collected_date"),
    (_fee_case(registration_type=RETURNED, collected_date="2026-12-25"), "after received_date"),
    (_fee_case(registration_type=RETURNED, collected_date="2005-02-11"), "from 2005-02-12"),
    (_fee_case(registration_type=RETURNED, collected_date="2026-12-01", received_after_1_30_pm=True), "received_after_1_30_pm does not apply"),
])
def test_bad_input_is_refused_with_422(case: dict, match: str) -> None:
    refuse(case, match)


def test_limits_and_schema() -> None:
    assert len(rank(*[doc(CHARGE, None, "2026-01-05")] * 20)["priority_order"][0]) == 20
    rank(doc(DEED, "1981-06-08"))
    yearly = [f"{year}-01-05" for year in range(2001, 2021)]
    assert rank(doc(CHARGE, None, "2000-01-05", *yearly), tier=TIER1)["documents"][0]["registration_lapses_after"] == "2025-01-05"
    rank(doc(DEED, "2099-12-31", "2099-12-31"))
    fee(TRANSFER, "2026-01-05", mortgages_transferred=1_000_000)
    assert '"default"' not in json.dumps(TOOLS[0]["inputSchema"])
    assert TOOLS[0]["inputSchema"]["properties"]["documents"]["maxItems"] == 20


def test_http() -> None:
    with TestClient(app) as client:
        for case in (_rank_case(doc(DEED, "2026-01-05", "2026-01-06")), _fee_case(consideration_cents=10_000)):
            r = client.post(f"/v1/eval/{TOOL}", json=case)
            assert r.status_code == 200 and r.json()["mode"] == case["mode"]
