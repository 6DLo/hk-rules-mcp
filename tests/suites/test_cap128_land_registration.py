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
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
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


def doc(kind: str, made: str | None = None, registered: str | None = None, *later: str) -> dict:
    fields = {"type": kind, "document_date": made, "registration_date": registered, "later_registration_dates": list(later)}
    return {k: v for k, v in fields.items() if v}


def _assert_tier_honesty(r: dict, tier: str) -> None:
    assert r["verification_tier"] == tier, r
    if tier == TIER3:
        assert r["lean_theorems"], r
        assert r.get("lean_theorem_kinds"), r
    else:
        assert r["lean_theorems"] == [], r
        assert not r.get("lean_theorem_kinds"), r


def rank(*documents: dict, tier: str = TIER3, **changes) -> dict:
    r = execute_tool(TOOL, {"mode": "priority", "documents": list(documents), **changes})
    _assert_tier_honesty(r, tier)
    return r


def fee(kind: str, day: str, tier: str = TIER3, **changes) -> dict:
    r = execute_tool(TOOL, {"mode": "fee", "registration_type": kind, "received_date": day, **changes})
    _assert_tier_honesty(r, tier)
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
            tier = TIER1 if not in_time and is_closed(last) else TIER3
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
    # A charging order and a deed of the same day are not level.
    assert not noted(rank(doc(CHARGE, None, "2026-03-10"), doc(DEED, "2026-03-11", "2026-03-12")), "are level")
    assert noted(r, "level, with the same priority date")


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
        r = rank(doc(DEED, "2026-03-06", day), rival, tier=TIER1 if flagged else TIER3)
        assert r["priority_order"] == [[2], [1]]
        assert r["priority_order_if_extended"] == ([[1], [2]] if flagged else None)
        assert any("CACV 220/2000" in note for note in r["notes"]) is flagged
    r = rank(doc(JUDGMENT, "2026-03-06", "2026-04-08"), rival, tier=TIER1)
    assert (r["priority_order"], r["priority_order_if_extended"]) == ([[2], [1]], [[1], [2]])
    # A Saturday is not a public holiday.
    r = rank(doc(DEED, "2026-02-14", "2026-03-16"))
    assert r["documents"][0]["last_day_to_relate_back"] == "2026-03-14" and r["priority_order_if_extended"] is None
    assert r["documents"][0]["last_open_day_to_relate_back"] == "2026-03-13"


def test_years_without_holiday_data() -> None:
    row = rank(doc(DEED, "2030-05-07", "2030-06-07"))["documents"][0]
    assert row["last_open_day_to_relate_back"] is None and row["registered_within_one_month"]
    for days, tier in ((1, TIER1), (7, TIER1), (8, TIER3)):
        r = rank(doc(DEED, "2030-05-07", shift("2030-06-07", days)), tier=tier)
        assert any("not on file" in note for note in r["notes"] if "up to 7 days late" in note) is (tier == TIER1)


def test_the_last_open_day_needs_holidays_for_every_day_checked() -> None:
    # The holidays on file are for 2025 to 2027. These months end on 1 January 2028 and 1 January 2025.
    for made in ("2027-12-01", "2024-12-01"):
        assert rank(doc(DEED, made))["documents"][0]["last_open_day_to_relate_back"] is None
    files = [pin["file"] for pin in rank(doc(DEED, "2026-01-05"))["fact_provenance"]]
    assert files == ["facts/cap128_land_registration.json", "facts/hk_public_holidays.json"]
    assert len(rank(doc(CHARGE, None, "2026-01-05"))["fact_provenance"]) == 2
    assert len(rank(doc(CHARGE))["fact_provenance"]) == len(fee(LEASE, "2026-01-05")["fact_provenance"]) == 1


def test_wording_of_the_legal_notes() -> None:
    late = " ".join(rank(doc(DEED, "2026-02-15", "2026-03-16"), tier=TIER1)["notes"])
    assert "Cap. 1 s. 71(1)(b) extends periods of days, not months" in late
    unregistered = " ".join(rank(doc(DEED, "2026-02-15"))["notes"])
    assert "genuine leases at full market rent for up to 3 years, and regulated tenancies" in unregistered


def test_unregistered_documents() -> None:
    r = rank(doc(DEED, "2026-01-05"), doc(DEED, "2026-01-20", "2026-01-30"), doc(LIS), tier=TIER3)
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
        (doc(DEED, "2026-02-11", "2026-02-20"), TIER3), (doc(DEED, "2026-01-05", "2026-02-05"), TIER3),
    ):
        r = rank(deed, order, tier=tier)
        assert noted(r, "already parted with the property") is (tier == TIER1)
    assert rank(doc(DEED, "2026-01-05"), doc(CHARGE))["priority_order"] == []
    assert rank(doc(JUDGMENT, "2026-01-05", "2026-02-20"), order)["priority_order"] == [[2], [1]]  # A judgment is not a transfer.


def noted(r: dict, words: str) -> bool:
    return any(words in note for note in r["notes"])


def test_century_centre() -> None:
    """HCMP 166/2011, paras. 10-16 and 76: the bank that was registered first stays first, although it registered again late."""
    for boc, hsbc in (
        (doc(CHARGE, "2001-06-12", "2001-06-14", "2001-07-23", "2005-08-13", "2010-09-29"),
         doc(CHARGE, "2002-08-12", "2002-08-17", "2002-10-18", "2007-09-07")),
        (doc(CHARGE, None, "2001-07-23", "2005-08-13", "2010-09-29"), doc(CHARGE, None, "2002-10-18", "2007-09-07")),  # Orders absolute.
        (doc(CHARGE, None, "2001-07-23", "2005-08-13"), doc(CHARGE, None, "2002-10-18", "2007-09-07")),  # Before the late one.
        (doc(CHARGE, None, "2001-07-23"), doc(CHARGE, None, "2002-10-18")),  # Never registered again: paras. 52 and 61.
    ):
        r = rank(boc, hsbc, tier=TIER1, assessment_date="2011-06-27")
        assert r["priority_order"] == [[1], [2]] and noted(r, "HCMP 166/2011")
        assert rank(hsbc, boc, tier=TIER1, assessment_date="2011-06-27")["priority_order"] == [[2], [1]]
    # Para. 72: A in 2000, B in 2002 and C in 2004. A registers again in 2005. The answer does not depend on when it is asked.
    case = doc(CHARGE, None, "2000-06-01", "2005-05-31"), doc(CHARGE, None, "2002-06-03"), doc(CHARGE, None, "2004-06-01")
    assert rank(*case, tier=TIER1, assessment_date="2006-06-01")["priority_order"] == [[1], [2], [3]]
    case = case[0], doc(CHARGE, None, "2002-06-03", "2007-06-01"), case[2]
    assert rank(*case, tier=TIER1, assessment_date="2008-06-02")["priority_order"] == [[1], [2], [3]]


def test_beavan_v_earl_of_oxford() -> None:
    """The three judgments in HCMP 166/2011, para. 49, moved forward by 150 years. The first two were registered again late."""
    taylor = doc(CHARGE, None, "1999-01-27", "2004-01-26")
    brockell = doc(CHARGE, None, "1991-08-19", "1997-02-27", "2002-04-20")
    corfield = doc(CHARGE, None, "1998-09-05", "2004-11-28")
    r = rank(taylor, brockell, corfield, tier=TIER1)
    assert r["priority_order"] == [[2], [3], [1]]


def test_a_document_dated_in_a_gap_comes_first() -> None:
    for kind, back in ((JUDGMENT, "2023-06-01"), (CHARGE, "2023-06-02"), (LIS, "2023-06-02")):
        order = doc(kind, "2018-03-09", "2018-03-09", "2023-06-01")
        # The last day of the 5 years, the gap, and the day on which the next registration takes effect.
        for made, first in (("2023-03-09", 1), ("2023-03-10", 2), (shift(back, -1), 2), (back, 1)):
            r = rank(order, doc(DEED, made, made), tier=TIER1)
            assert r["priority_order"] == [[first], [3 - first]], (kind, made)
            assert noted(r, "Document 1 comes behind document 2") is (first == 2)
            assert r["documents"][0]["registered_within_one_month"] is (True if kind == JUDGMENT else None)
            assert not noted(r, "was registered late")
        # Never registered again: the gap does not close.
        r = rank(doc(kind, "2018-03-09", "2018-03-09"), doc(DEED, "2026-01-05", "2026-01-05"), tier=TIER1)
        assert r["priority_order"] == [[2], [1]] and noted(r, "[2018] HKCFI 2722")


def test_no_single_order() -> None:
    # 1 is before 2, 2 is before 3, and 3 was made in the gap of 1.
    first, second = doc(CHARGE, None, "2000-01-03", "2010-01-04"), doc(CHARGE, None, "2003-01-03", "2007-12-03")
    third = doc(DEED, "2007-01-05", "2007-01-10")
    r = rank(first, second, third, tier=TIER1)
    assert r["priority_order"] is None and noted(r, "There is no single order")
    assert r["order_between_pairs"] == [{"documents": [1, 2], "first": 1}, {"documents": [1, 3], "first": 3}, {"documents": [2, 3], "first": 2}]
    assert [(row["rank"], row["tied_with"]) for row in r["documents"]] == [(None, [])] * 3
    # Two orders of the same day, of which only one was in force when the deed was made.
    r = rank(doc(CHARGE, None, "2000-01-03"), doc(CHARGE, None, "2000-01-03", "2004-12-30"), third, tier=TIER1)
    assert r["priority_order"] is None
    assert [pair["first"] for pair in r["order_between_pairs"]] == [None, 3, 2]
    assert rank(first, tier=TIER1)["order_between_pairs"] is None


def test_made_on_one_side_of_a_gap_and_registered_on_the_other() -> None:
    """HCMP 166/2011, paras. 52-57: what matters is when someone became a buyer, so a deed goes by the date it was made."""
    order = doc(CHARGE, None, "2018-03-09", "2023-06-01")
    for made, registered, deed_first, judgment_first, unclear in (
        ("2023-03-01", "2023-05-02", False, True, True), ("2023-04-03", "2023-07-03", True, False, True),
        ("2023-04-03", "2023-05-04", True, True, False), ("2023-03-01", "2023-03-20", False, False, False),
        ("2017-01-05", "2023-05-02", False, True, True), ("2017-01-05", "2022-05-03", False, False, False),
    ):
        for kind, first in ((DEED, deed_first), (JUDGMENT, judgment_first)):
            r = rank(order, doc(kind, made, registered), tier=TIER1)
            assert r["priority_order"] == ([[2], [1]] if first else [[1], [2]]), (kind, made)
            assert noted(r, f"Document {2 if first else 1} is put before document {1 if first else 2}, but this is not settled") is unclear
            assert noted(r, "came in after a registration") is (first and not unclear)
    # The date of a second charging order does not matter, only its registration.
    r = rank(order, doc(CHARGE, "2023-03-01", "2023-05-02"), tier=TIER1)
    assert r["priority_order"] == [[2], [1]] and not noted(r, "not settled")


def test_a_late_document_that_was_not_registered_when_a_buyer_came_in() -> None:
    """Section 3(2) looks at the date of the purchase ([2026] HKCFI 5926, para. 29.2), so the date order is not the whole answer."""
    for kind in (DEED, JUDGMENT):
        late = doc(kind, "2026-01-05", "2026-02-20")
        for buyer, order, flagged in (
            (doc(DEED, "2026-02-02", "2026-03-20"), [[1], [2]], True), (doc(DEED, "2026-02-02"), [[1]], True),  # Late, or not registered.
            (doc(DEED, "2026-02-02", "2026-02-27"), [[2], [1]], False),  # In time, so already first.
            (doc(DEED, "2026-02-19", "2026-04-01"), [[1], [2]], True), (doc(DEED, "2026-02-20", "2026-04-01"), [[1], [2]], False),
            (doc(DEED, "2026-01-06", "2026-03-20"), [[1], [2]], True), (doc(DEED, "2026-01-05", "2026-03-20"), [[1], [2]], False),
            (doc(CHARGE, "2026-02-02", "2026-03-20"), [[1], [2]], False),  # A creditor is not a buyer.
        ):
            tier = TIER1 if flagged or (kind == JUDGMENT and buyer["type"] == DEED and order != [[2], [1]]
                                        and buyer["document_date"] < "2026-02-20") else TIER3
            r = rank(late, buyer, tier=tier)
            assert r["priority_order"] == order, (kind, buyer)
            assert noted(r, "Document 1 was not yet registered at the date of document 2") is flagged, (kind, buyer)
            assert noted(r, "was registered late, behind a deed") is (order == [[2], [1]])
    # The earlier document was registered in time, so it goes back to its own date.
    assert not noted(rank(doc(DEED, "2026-01-05", "2026-02-04"), doc(DEED, "2026-02-02", "2026-03-20")), "not yet registered")


def test_a_second_order_registered_on_the_last_day() -> None:
    for kind in (CHARGE, LIS):
        for later, order in (("2023-03-09", [[1], [2]]), ("2023-03-10", [[1], [2]]), ("2023-03-11", [[2], [1]])):
            r = rank(doc(kind, None, "2018-03-10"), doc(kind, None, later), tier=TIER3 if later == "2023-03-09" else TIER1)
            assert r["priority_order"] == order and noted(r, "HCMP 166/2011") is (later != "2023-03-09")
    # Registered again on the same day as the second order.
    r = rank(doc(CHARGE, None, "2018-03-10", "2023-06-01"), doc(CHARGE, None, "2023-06-01"), tier=TIER1)
    assert r["priority_order"] == [[1], [2]]


def test_losing_to_a_gap_is_not_late_registration() -> None:
    # Registered nearly 5 years before the deed was made, though not within a month of the judgment.
    r = rank(doc(JUDGMENT, "2018-01-02", "2018-06-01"), doc(DEED, "2023-08-01", "2023-08-10"), tier=TIER1)
    assert r["priority_order"] == [[2], [1]] and noted(r, "came in after a registration") and not noted(r, "was registered late")


def test_no_single_order_if_the_month_were_extended() -> None:
    # 1 was registered on Wednesday 8 April 2026, when its month had ended on Easter Monday. Extending the month closes a circle.
    r = rank(doc(JUDGMENT, "2026-03-06", "2026-04-08"), doc(JUDGMENT, "2021-03-10", "2021-03-10"), doc(DEED, "2026-04-04", "2026-04-09"),
             tier=TIER1)
    assert r["priority_order"] == [[3], [1], [2]] and r["priority_order_if_extended"] is None
    assert noted(r, "there would be no single order") and not noted(r, "priority_order_if_extended would apply")
    # The other way round: here the extension opens the circle.
    r = rank(doc(JUDGMENT, "2026-03-06", "2026-04-08"), doc(CHARGE, None, "2026-03-16"), doc(CHARGE, None, "2021-04-05"), tier=TIER1)
    assert r["priority_order"] is None and r["priority_order_if_extended"] == [[3], [1], [2]]
    assert noted(r, "priority_order_if_extended would apply") and not noted(r, "there would be no single order")


def test_whether_a_registration_is_in_force() -> None:
    for kind in (JUDGMENT, CHARGE, LIS):
        order = doc(kind, "2020-03-02", "2020-03-02")
        assert rank(order)["documents"][0]["registration_in_force"] is None
        assert noted(rank(order, assessment_date="2025-03-01"), "HCMP 166/2011") is False
        r = rank(order, tier=TIER1, assessment_date="2025-03-02")
        assert r["documents"][0]["registration_in_force"] is True and r["documents"][0]["registration_lapses_after"] == "2025-03-02"
        assert not noted(r, "had ended by")
        r = rank(order, tier=TIER1, assessment_date="2025-03-03")
        assert r["documents"][0]["registration_in_force"] is False and r["priority_order"] == [[1]]
        assert noted(r, "The registration of document 1 had ended by 2025-03-03")
    assert rank(doc(CHARGE, None, "2024-02-29"))["documents"][0]["registration_lapses_after"] == "2029-02-28"
    deed = rank(doc(DEED, "2010-03-02", "2010-03-02"), assessment_date="2026-12-24")["documents"][0]  # A deed does not lapse.
    assert deed["registration_lapses_after"] is None and deed["registration_in_force"] is None
    rank(doc(CHARGE, None, "2026-01-05"), assessment_date="2026-01-05")  # The same day is allowed.
    # An order absolute has its own 5 years.
    r = rank(doc(CHARGE, None, "2021-12-01", "2022-01-20"), tier=TIER1, assessment_date="2026-12-24")
    assert (r["documents"][0]["registration_lapses_after"], r["documents"][0]["registration_in_force"]) == ("2027-01-20", True)
    assert r["documents"][0]["registration_date"] == "2021-12-01" and not noted(r, "had ended by")


def test_the_assessment_date_does_not_change_the_order() -> None:
    case = doc(JUDGMENT, "2010-03-10", "2010-03-15"), doc(DEED, "2012-01-05", "2012-01-10")
    r = rank(*case)
    assert r["priority_order"] == [[1], [2]] and r["assessment_date"] is None and noted(r, "No assessment_date was given")
    r = rank(*case, tier=TIER1, assessment_date="2026-12-24")
    assert r["priority_order"] == [[1], [2]] and r["assessment_date"] == "2026-12-24" and not noted(r, "No assessment_date was given")
    assert noted(r, "had ended by 2026-12-24")


def test_last_open_day_to_register_again() -> None:
    # The 5 years end on Sunday 15 March 2026, Tuesday 7 April 2026 (the day after Easter Monday), and in a year with no holidays on file.
    for registered, last in (("2021-03-15", "2026-03-13"), ("2021-04-07", "2026-04-02"), ("2021-03-18", "2026-03-17"), ("2025-03-18", None)):
        r = rank(doc(CHARGE, None, registered))
        assert r["documents"][0]["last_open_day_to_re_register"] == last
        assert noted(r, "Do so well before registration_lapses_after")
    ended = rank(doc(CHARGE, None, "2021-03-15"), tier=TIER1, assessment_date="2026-03-16")
    assert ended["documents"][0]["last_open_day_to_re_register"] is None


def test_random_registrations_against_the_rule_in_shaw_v_neale() -> None:
    """Mark the days on which each document is protected one by one, then compare each pair on the day the later one arrives."""
    rng, day0 = random.Random(166), date(2005, 1, 3).toordinal()
    circles = 0
    for _ in range(400):
        documents, facts = [], []
        for _ in range(rng.randint(2, 5)):
            kind, start = rng.choice([DEED, CHARGE, CHARGE, LIS, JUDGMENT]), day0 + rng.randint(0, 5000)
            days = [start] if kind == DEED else sorted({start, *(start + rng.randint(1, 4500) for _ in range(rng.randint(0, 2)))})
            iso = [date.fromordinal(d).isoformat() for d in days]
            documents.append(doc(kind, iso[0], *iso))
            wait, safe, shown = (1 if kind in (CHARGE, LIS) else 0), set(), set()
            for d in days:
                end = date.fromordinal(d)
                end = date(end.year + 5, end.month, 28 if (end.month, end.day) == (2, 29) else end.day).toordinal()
                safe.update(range(d + wait, end + 1))
                shown.update(range(d, end + 1))
            facts.append((days[0] + wait, 1 - wait, None if kind == DEED else safe, shown, wait))
        r = execute_tool(TOOL, {"mode": "priority", "documents": documents})
        wins = {}
        for i, a in enumerate(facts, start=1):
            for j, b in enumerate(facts, start=1):
                if a[:2] < b[:2]:
                    held = a[2] is None or (b[0] - 1 in a[3] if b[4] else b[0] in a[2])
                    wins[min(i, j), max(i, j)] = i if held else j
                elif i < j and a[:2] == b[:2]:
                    wins[i, j] = None
        if r["priority_order"] is None:
            circles += 1
            assert {tuple(p["documents"]): p["first"] for p in r["order_between_pairs"]} == wins, documents
        else:
            ranks = {row["position"]: row["rank"] for row in r["documents"]}
            assert {(i, j): None if ranks[i] == ranks[j] else min((i, j), key=ranks.get) for i, j in wins} == wins, documents
    assert circles > 5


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
              rank(doc(CHARGE, None, "2022-06-01", "2027-01-01"))):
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


def test_electronic_fees_from_october_2027() -> None:
    # L.N. 130 of 2026, items 18 to 24.
    for day, given in (("2027-10-03", False), ("2027-10-04", True), ("2028-01-05", True)):
        for kind, extra, paper, online in (
            (ITEM_1, {"consideration_cents": 75_000_000}, 355, 300), (ITEM_1, {"consideration_cents": 75_000_001}, 700, 595),
            (ITEM_1, {"no_or_nominal_consideration": True}, 700, 595), (AGREEMENT, {}, 510, 435), (LEASE, {}, 510, 435), (OTHER, {}, 510, 435),
            (COVENANT, {"property_units": 10}, 1000, 850), (COVENANT, {"property_units": 11}, 2000, 1700),
            (TRANSFER, {"mortgages_transferred": 101}, 9500, 8080),
        ):
            r = fee(kind, day, **extra)
            assert (r["fee_cents"], r["e_lodgement_fee_cents"]) == (paper * 100, online * 100 if given else None)
            assert noted(r, "for e_lodgement_fee_cents") is given
        r = fee(RETURNED, day, collected_date=day)
        assert r["fee_cents"] == 20_000 and noted(r, "Only a document first submitted that way") is given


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
        first_day = days > 0 and days % 28 == 0
        r = fee(RETURNED, shift("2025-06-20", days), tier=TIER1 if first_day else TIER3, collected_date="2025-06-20")
        assert noted(r, "the fee is HK$200 less") is first_day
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
    (_rank_case({**doc(CHARGE, None, "2020-01-10"), "later_registration_dates": "2024-01-10"}), "list of at most 20"),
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
    assert rank(doc(CHARGE, None, "2000-01-05", *yearly), tier=TIER1, assessment_date="2020-01-06")["documents"][0]["registration_lapses_after"] == "2025-01-05"
    rank(doc(DEED, "2099-12-31", "2099-12-31"))
    fee(TRANSFER, "2026-01-05", mortgages_transferred=1_000_000)
    assert '"default"' not in json.dumps(TOOLS[0]["inputSchema"])
    assert TOOLS[0]["inputSchema"]["properties"]["documents"]["maxItems"] == 20


def test_http() -> None:
    with TestClient(app) as client:
        for case in (_rank_case(doc(DEED, "2026-01-05", "2026-01-06")), _fee_case(consideration_cents=10_000)):
            r = client.post(f"/v1/eval/{TOOL}", json=case)
            assert r.status_code == 200 and r.json()["mode"] == case["mode"]
