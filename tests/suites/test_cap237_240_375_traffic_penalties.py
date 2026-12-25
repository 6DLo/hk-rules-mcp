"""Traffic fixed penalties, driving-offence points and probationary licences. Expected results are worked out separately."""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap237_240_375_traffic_penalties import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_traffic_penalty_eval"
NAME = "cap237_240_375_traffic_penalties.json"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
TICKET = dict(mode="fixed_penalty", contravention_date="2026-03-02", item="14")
PARKED = dict(mode="fixed_penalty", contravention_date="2026-03-02", item="parking")
POINTS = dict(mode="driving_points", offences=[dict(date="2026-01-10", points=5)], previously_disqualified_under_cap375=False)
LICENCE = dict(mode="probationary_licence", minor_convictions=0, serious_convictions=0, full_licence_issued=False)

# Schedule to Cap. 240 in HK dollars. The 19 items amended by L.N. 187 of 2025: before and from 1 January 2026.
AMENDED = {
    "1": (320, 480), "2": (450, 675), "2A": (600, 900), "2B": (1000, 1500), "6": (450, 675), "9": (400, 600), "9A": (320, 480),
    "10": (450, 675), "12": (560, 840), "13": (450, 675), "14": (600, 900), "16": (450, 675), "17": (450, 675), "18": (400, 600),
    "18A": (450, 675), "20": (400, 600), "26": (450, 675), "27": (450, 675), "48": (400, 600),
}
UNCHANGED = {
    230: "39 53 54 55 55A 55B", 1000: "24 29", 450: "8 11 23 25 33A 33B 35 36 56 58 59 60 61 62",
    320: "3 4 5 7 15 19 21 22 22A 28 30 31 32 33 34 37 38 40 41 42 43 44 45 45A 46 47 49 50 51 52",
}
# Schedule to Cap. 375, for the same offences.
CARRY_POINTS = {"2": 3, "2A": 5, "2B": 10, "10": 3, "14": 5, "16": 3, "17": 3}


def run(base: dict, tier: str = TIER3, **changes) -> dict:
    case = {**base, **changes}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier and ("verification_scope_note" in r) is (tier == TIER1), (case, r)
    return r


def refuse(base: dict, match: str, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {**base, **changes})


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 17
    for v in vectors:
        assert v["tool"] == TOOL and v["source_type"] == "clean_room_synthetic"
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- Fixed penalties -------------------------------------------------------------------------------


def test_every_item_before_and_after_2026() -> None:
    table = {**AMENDED, **{item: (dollars, dollars) for dollars, items in UNCHANGED.items() for item in items.split()}}
    listed = set(TOOLS[0]["inputSchema"]["properties"]["item"]["enum"])
    assert listed == set(table) | {"parking", "housing_estate_parking"} and len(table) == 71 and len(AMENDED) == 19
    for item, (before, after) in table.items():
        assert after * 2 == before * (3 if item in AMENDED else 2)
        for day, dollars in (("2018-06-01", before), ("2025-12-31", before), ("2026-01-01", after), ("2026-12-01", after)):
            r = run(TICKET, item=item, contravention_date=day)
            assert (r["fixed_penalty_cents"], r["section"]) == (dollars * 100, f"Cap. 240 Sch. item {item}"), (item, day)
            assert r["driving_offence_points"] == CARRY_POINTS.get(item, 0)
            # Twelfth Schedule: fewer than 10 points, or regs. 12K(1), 12K(2) and Expressway reg. 11(2), which carry none.
            kind = "serious" if item == "2B" else "minor" if item in CARRY_POINTS or item in ("33A", "33B", "56") else "none"
            assert r["probationary_offence"] == kind and "last_day_to_pay" not in r
            assert r["if_ordered_after_no_reply"] == {
                "section": "Cap. 240 s. 3A(1)", "fixed_plus_additional_penalty_cents": dollars * 200,
                "costs_compulsory": True, "costs_min_cents": 8_000, "costs_max_cents": 150_000}
            assert ("court_note" in r) is (item == "2B") and ("probationary_note" in r) is (item == "1")


def test_parking() -> None:
    for day, dollars in (("2024-12-31", 320), ("2025-12-31", 320), ("2026-01-01", 400)):
        for item in ("parking", "housing_estate_parking"):
            r = run(PARKED, item=item, contravention_date=day)
            assert (r["fixed_penalty_cents"], r["driving_offence_points"], r["probationary_offence"]) == (dollars * 100, 0, "none")
            assert ("Cap. 283C" in r["section"]) is (item != "parking")
            # Double, and the magistrate may add costs. Cap. 283C s. 20(9) uses the amounts in Cap. 237.
            assert r["if_ordered_after_no_reply"] == {
                "section": "Cap. 237 ss. 16(2) and 22(2)(a)" if item == "parking" else "Cap. 283C ss. 11(2) and 20(2)(a)",
                "fixed_plus_additional_penalty_cents": dollars * 200,
                "costs_compulsory": False, "costs_min_cents": 8_000, "costs_max_cents": 150_000}
    # Holidays before 2025 are not pinned, so the last day to pay is less certain.
    r = execute_tool(TOOL, {**PARKED, "contravention_date": "2020-05-04"})
    assert r["verification_tier"] == TIER1 and r["holiday_coverage_complete"] is False and "lean_theorems" not in r


@pytest.mark.parametrize(("over", "item"), [
    (1, "1"), (14, "1"), (15, "1"), (16, "2"), (29, "2"), (30, "2"), (31, "2A"), (44, "2A"), (45, "2A"), (46, "2B"), (400, "2B"),
])
def test_speeding(over, item) -> None:
    case = {k: v for k, v in TICKET.items() if k != "item"}
    r = run(case, speed_over_limit_kmh=over)
    assert r == run(TICKET, item=item) and r["item"] == item
    refuse(TICKET, "not both", speed_over_limit_kmh=over)
    refuse(case, "not both")


def test_last_day_to_pay() -> None:
    # 21 days without the day of the notice. 25 October 2026 is a Sunday. 18 and 19 October are a Sunday and Chung Yeung.
    for notice, last in (("2026-06-01", "2026-06-22"), ("2026-10-03", "2026-10-24"), ("2026-10-04", "2026-10-26"),
                         ("2026-09-26", "2026-10-17"), ("2026-09-27", "2026-10-20"), ("2026-12-10", "2026-12-31"),
                         ("2026-12-11", "2027-01-02")):
        r = run(TICKET, contravention_date="2026-05-31", notice_date=notice)
        assert r["last_day_to_pay"] == last and last in r["severe_weather_note"]
        assert len(r["fact_provenance"]) == 2 and r["holiday_coverage_complete"] is True
        assert run(PARKED, contravention_date=notice)["last_day_to_pay"] == last
        clear = run(TICKET, contravention_date="2026-05-31", notice_date=notice, severe_weather_dates=[])
        assert clear["last_day_to_pay"] == last and "severe_weather_note" not in clear
    r = run(TICKET, notice_date="2026-06-01", severe_weather_dates=["2026-06-22", "2026-06-23", "2026-06-25"])
    assert r["last_day_to_pay"] == "2026-06-24"
    refuse(TICKET, "before contravention_date", notice_date="2026-03-01")
    assert run(TICKET, notice_date="2026-03-02")["last_day_to_pay"] == "2026-03-23"
    refuse(PARKED, "does not apply to parking", notice_date="2026-03-03")
    refuse(TICKET, "needs notice_date", severe_weather_dates=[])
    r = execute_tool(TOOL, {**TICKET, "contravention_date": "2027-12-20", "notice_date": "2027-12-20"})
    assert r["verification_tier"] == TIER1 and r["last_day_to_pay"] == "2028-01-10" and "lean_theorems" not in r


# --- Points ----------------------------------------------------------------------------------------


def offences(*rows) -> list[dict]:
    return [dict(zip(("date", "points", "act"), row)) for row in rows]


def test_fifteen_points() -> None:
    for points, total in (((10, 3), 13), ((5, 5, 3), 13), ((5, 5, 5), 15), ((10, 5), 15), ((3, 3, 3, 5), 14), ((3,) * 5, 15), ((10, 10), 20)):
        rows = offences(*((f"2026-0{i}-01", p) for i, p in enumerate(points, 1)))
        for previous, months in ((False, 3), (True, 6)):
            r = run(POINTS, offences=rows[::-1], previously_disqualified_under_cap375=previous)
            assert (r["most_points_within_2_years"], r["liable_to_disqualification"]) == (total, total >= 15)
            assert r.get("disqualification_months") == (months if total >= 15 else None)
            assert r.get("points_left_before_disqualification") == (None if total >= 15 else 15 - total)
            assert (r["period_first_offence"], r["period_last_offence"]) == (rows[0]["date"], rows[-1]["date"])
            assert ("disqualification_note" in r) is (total >= 15)


def test_ten_points_need_a_course() -> None:
    for points, needed in (((5, 3), False), ((3, 3, 3), False), ((5, 5), True), ((10,), True), ((3, 3, 3, 3), True)):
        assert run(POINTS, offences=offences(*(("2026-01-01", p) for p in points)))["compulsory_course"] is needed


def test_two_years() -> None:
    # The first day counts. After 29 February the 2 years end on 28 February, as there is no 29th.
    for first, last_day in (("2020-08-01", "2022-07-31"), ("2023-03-10", "2025-03-09"), ("2024-02-29", "2026-02-28"),
                            ("2022-02-28", "2024-02-27"), ("2022-03-01", "2024-02-29")):
        for shift, inside in ((-1, True), (0, True), (1, False), (2, False)):
            last = str(date.fromisoformat(last_day) + timedelta(days=shift))
            r = run(POINTS, offences=offences((first, 10), (last, 5)))
            assert (r["most_points_within_2_years"], r["liable_to_disqualification"]) == ((15, True) if inside else (10, False))
            assert run(POINTS, offences=offences((first, 5), (last, 5)))["compulsory_course"] is inside
    # The period with the most points does not have to start with the first offence.
    r = run(POINTS, offences=offences(("2020-01-01", 5), ("2021-12-01", 5), ("2022-06-01", 5), ("2023-11-30", 5)))
    assert (r["most_points_within_2_years"], r["period_first_offence"], r["period_last_offence"]) == (15, "2021-12-01", "2023-11-30")
    # Two periods with the same points: the earlier one is shown.
    r = run(POINTS, offences=offences(("2020-01-01", 5), ("2023-01-01", 5)))
    assert (r["most_points_within_2_years"], r["period_first_offence"], r["period_last_offence"]) == (5, "2020-01-01", "2020-01-01")


def test_transport_department_example() -> None:
    """The worked example on the Transport Department's page on the points system, offence by offence."""
    rows = offences(("2020-08-01", 5), ("2020-11-01", 3), ("2021-02-01", 5), ("2022-08-05", 5), ("2022-10-31", 5))
    for count, course, total in ((1, None, 5), (2, None, 8), (3, None, 13), (3, "2021-05-01", 10), (4, "2021-05-01", 10),
                                 (5, "2021-05-01", 15)):
        r = execute_tool(TOOL, {**POINTS, "offences": rows[:count], **({"points_deducted_on": course} if course else {})})
        assert (r["most_points_within_2_years"], r["liable_to_disqualification"]) == (total, total == 15)
    assert (r["period_first_offence"], r["period_last_offence"]) == ("2020-11-01", "2022-10-31")


def test_the_same_act_counts_once() -> None:
    r = run(POINTS, offences=offences(("2026-01-01", 5, 1), ("2026-01-01", 10, 1), ("2026-01-01", 3, 1), ("2026-02-01", 3, 2)))
    assert (r["most_points_within_2_years"], r["offences_counted"]) == (13, 2)
    assert run(POINTS, offences=offences(("2026-01-01", 10), ("2026-01-01", 5)))["most_points_within_2_years"] == 15
    refuse(POINTS, "same date", offences=offences(("2026-01-01", 5, 1), ("2026-01-02", 5, 1)))


def test_points_deducted_after_a_course() -> None:
    rows = offences(("2025-01-01", 5), ("2025-06-01", 5), ("2026-01-01", 5))
    r = run(POINTS, TIER1, offences=rows, points_deducted_on="2025-08-01")
    assert (r["most_points_within_2_years"], r["liable_to_disqualification"], r["compulsory_course"]) == (12, False, False)
    assert "s. 8A(4)" in r["verification_scope_note"] and "does not say from which offence" in r["verification_scope_note"]
    # Still 15 after the deduction, so only the course is in doubt.
    r = run(POINTS, offences=[*rows, *offences(("2026-02-01", 5))], points_deducted_on="2025-08-01")
    assert (r["most_points_within_2_years"], r["liable_to_disqualification"], r["compulsory_course"]) == (17, True, True)
    # 5 - 3 before the course and 5 after it: no threshold is near, except the one for a course.
    r = run(POINTS, TIER1, offences=rows[:2], points_deducted_on="2025-01-02")
    assert (r["most_points_within_2_years"], r["compulsory_course"]) == (7, False)
    assert "does not say from which offence" not in r["verification_scope_note"]
    # Points of an offence on the day of the course were not incurred before that day, so both offences count (s. 8A(4)(b)).
    r = run(POINTS, offences=rows[:2], points_deducted_on="2025-01-01")
    assert (r["most_points_within_2_years"], r["compulsory_course"]) == (7, True)
    assert run(POINTS, offences=rows[:1], points_deducted_on="2025-01-01")["most_points_within_2_years"] == 2
    # Nothing is taken off a period that lies wholly after the course.
    r = run(POINTS, offences=offences(("2020-01-01", 3), ("2025-01-01", 10), ("2025-02-01", 5)), points_deducted_on="2020-06-01")
    assert (r["most_points_within_2_years"], r["liable_to_disqualification"]) == (15, True)
    refuse(POINTS, "before every listed offence", offences=rows, points_deducted_on="2024-12-31")


def test_course_without_a_deduction() -> None:
    rows = offences(("2026-01-10", 5), ("2026-03-10", 5))
    assert run(POINTS, offences=rows)["compulsory_course"] is True
    for completed, tier, needed in (("2025-12-31", TIER3, True), ("2026-01-10", TIER3, True), ("2026-01-11", TIER1, False),
                                    ("2026-03-10", TIER1, False), ("2026-06-15", TIER1, False)):
        r = run(POINTS, tier, offences=rows, course_completed_on=completed)
        # Nothing is taken off the 15 points for a disqualification.
        assert (r["most_points_within_2_years"], r["points_left_before_disqualification"], r["compulsory_course"]) == (10, 5, needed)
        if tier == TIER1:
            assert "s. 8A(4)" in r["verification_scope_note"] and "a notice that did not list them" in r["verification_scope_note"]
    # 10 more points after it: a new course.
    more = [*rows, *offences(("2026-07-01", 5), ("2026-08-01", 5))]
    assert run(POINTS, offences=more, course_completed_on="2026-06-15")["compulsory_course"] is True
    # Two courses, one of them with a deduction. The later one counts, with 10 points between them.
    rows = offences(("2026-01-10", 3), ("2026-03-10", 5), ("2026-04-10", 5))
    for deducted, completed in (("2026-02-01", "2026-06-15"), ("2026-06-15", "2026-02-01")):
        r = run(POINTS, TIER1, offences=rows, points_deducted_on=deducted, course_completed_on=completed)
        assert (r["most_points_within_2_years"], r["compulsory_course"]) == (10, False)


def test_court_ordered_course() -> None:
    def case(*flags, act=None):
        extra = {} if act is None else {"act": act}
        return [{"date": f"2026-0{1 if act else i}-10", "points": 5, **({} if flag is None else {"court_ordered_course": flag}), **extra}
                for i, flag in enumerate(flags, 1)]

    # The offence still counts towards 15, but not towards the 10 points for a compulsory course (s. 8A(2)).
    for flags, total, needed in (((None, None), 10, True), ((False, False), 10, True), ((True, None), 10, False),
                                 ((None, True), 10, False), ((True, True, True), 15, False), ((True, None, None), 15, True)):
        r = run(POINTS, offences=case(*flags))
        assert (r["most_points_within_2_years"], r["liable_to_disqualification"], r["compulsory_course"]) == (total, total == 15, needed)
    assert run(POINTS, offences=case(True, True, act=1))["offences_counted"] == 1
    refuse(POINTS, "same date and court_ordered_course", offences=case(True, None, act=1))
    # The highest number in one act is kept, whatever the order.
    for points in ((3, 10), (10, 3)):
        rows = [{"date": "2026-01-10", "points": p, "act": 1} for p in points]
        assert run(POINTS, offences=rows)["most_points_within_2_years"] == 10


def test_random_records() -> None:
    def close(a: date, b: date) -> bool:
        """a <= b, and less than 2 years apart, comparing the calendar dates."""
        return ((b.year - a.year) * 12 + b.month - a.month, b.day) < (24, a.day)

    rng, seen = random.Random(183), Counter()
    for _ in range(3000):
        start = date(2019, 1, 1) + timedelta(days=rng.randint(0, 1500))
        rows = [(start + timedelta(days=rng.choice((0, 730, 731, rng.randint(0, 1400)))), rng.choice((3, 3, 5, 5, 10)))
                for _ in range(rng.randint(1, 6))]
        # Every group of offences in which the first and last are close enough, by its last offence.
        most = max(sum(p for d, p in rows if d <= end and close(d, end)) for end, _ in rows)
        r = run(POINTS, offences=offences(*((str(d), p) for d, p in rows)))
        assert r["most_points_within_2_years"] == most, (rows, r)
        assert (r["liable_to_disqualification"], r["compulsory_course"]) == (most >= 15, most >= 10)
        seen[r["liable_to_disqualification"], r["compulsory_course"]] += 1
    assert len(seen) == 3 and min(seen.values()) >= 50, seen

    seen.clear()
    for _ in range(3000):
        start = date(2019, 1, 1) + timedelta(days=rng.randint(0, 1500))
        rows = [(start + timedelta(days=rng.randint(0, 700)), rng.choice((3, 3, 5)), rng.random() < 0.25) for _ in range(rng.randint(1, 6))]
        course = start + timedelta(days=rng.randint(-50, 750))
        if rng.random() < 0.3:
            course = rng.choice(rows)[0]
        r = execute_tool(TOOL, {**POINTS, "course_completed_on": str(course), "offences": [
            {"date": str(d), "points": p, **({"court_ordered_course": True} if ordered else {})} for d, p, ordered in rows]})
        # All offences are less than 2 years apart, so the periods do not matter here.
        everything, countable = sum(p for _, p, _ in rows), sum(p for _, p, ordered in rows if not ordered)
        left = countable - sum(p for d, p, ordered in rows if not ordered and d < course)
        assert (r["most_points_within_2_years"], r["liable_to_disqualification"]) == (everything, everything >= 15)
        assert r["compulsory_course"] is (left >= 10), (rows, course, r)
        assert r["verification_tier"] == (TIER1 if countable >= 10 > left else TIER3), (rows, course, r)
        seen[everything >= 10, countable >= 10, left >= 10] += 1
    assert len(seen) == 4 and min(seen.values()) >= 50, seen


# --- Probationary licences -------------------------------------------------------------------------


def test_convictions() -> None:
    lost, lost_full = "probationary_licence_cancelled", "full_licence_cancelled"
    for minor, serious, held, full in (
        (0, 0, "no_change", "no_change"), (1, 0, "extended_6_months", "full_licence_cancelled_reissue_possible"),
        (2, 0, lost, lost_full), (3, 0, lost, lost_full), (0, 1, lost, lost_full), (1, 1, lost, lost_full), (0, 2, lost, lost_full),
    ):
        for issued, result in ((False, held), (True, full)):
            r = run(LICENCE, minor_convictions=minor, serious_convictions=serious, full_licence_issued=issued)
            assert r["result"] == result and "result_if_fixed_penalties_count" not in r
            assert r.get("probationary_months") == {(0, 0): 12, (1, 0): 18}.get((minor, serious))
            assert ("reg. 12L" in r["section"] or "regs. 12L" in r["section"]) is (issued and result != "no_change")


def test_two_classes_of_vehicle() -> None:
    """Question 4 in the Transport Department's booklet on probationary licences (June 2025)."""
    # Private car licence from 2 November 2009, motor cycle licence from 4 January 2010. Minor offences in the private car on
    # 16 November 2009 (A) and 18 February 2010 (B). A affects only the first licence. B affects both.
    car, cycle = dict(licence_issue_date="2009-11-02"), dict(licence_issue_date="2010-01-04")
    assert run(LICENCE, minor_convictions=1, **car)["result"] == "extended_6_months"
    assert run(LICENCE, minor_convictions=2, **car)["result"] == "probationary_licence_cancelled"
    r = run(LICENCE, minor_convictions=1, **cycle)
    assert (r["result"], r["probationary_months"], r["earliest_last_day"]) == ("extended_6_months", 18, "2011-07-03")
    assert "each class separately" in r["scope_note"]
    assert "another class" in TOOLS[0]["inputSchema"]["properties"]["minor_convictions"]["description"]


def test_fixed_penalties_are_not_convictions() -> None:
    for counts, result, other in (
        (dict(minor_fixed_penalties_paid=1), "no_change", "extended_6_months"),
        (dict(minor_fixed_penalties_paid=2), "no_change", "probationary_licence_cancelled"),
        (dict(serious_fixed_penalties_paid=1), "no_change", "probationary_licence_cancelled"),
        (dict(minor_convictions=1, minor_fixed_penalties_paid=1), "extended_6_months", "probationary_licence_cancelled"),
        (dict(minor_convictions=2, serious_fixed_penalties_paid=1), "probationary_licence_cancelled", None),
        (dict(minor_fixed_penalties_paid=0, serious_fixed_penalties_paid=0), "no_change", None),
    ):
        r = run(LICENCE, TIER1 if other else TIER3, **counts)
        assert (r["result"], r.get("result_if_fixed_penalties_count")) == (result, other)


def test_end_of_the_period() -> None:
    # The issue date is the first day.
    for issued, twelve, eighteen in (("2026-01-01", "2026-12-31", "2027-06-30"), ("2024-02-29", "2025-02-28", "2025-08-28"),
                                     ("2024-08-31", "2025-08-30", "2026-02-28"), ("2009-02-09", "2010-02-08", "2010-08-08")):
        assert run(LICENCE, licence_issue_date=issued)["earliest_last_day"] == twelve
        assert run(LICENCE, licence_issue_date=issued, minor_convictions=1)["earliest_last_day"] == eighteen
        for changes in (dict(minor_convictions=2), dict(minor_convictions=1, full_licence_issued=True)):
            assert "earliest_last_day" not in run(LICENCE, licence_issue_date=issued, **changes)


# --- Transport and input checks --------------------------------------------------------------------


@pytest.fixture
def client():
    RATE_LIMITER.configure(limit_rpm=100_000)
    TELEMETRY.reset()
    try:
        with TestClient(app) as http:
            yield http
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
        TELEMETRY.reset()


def test_schema_and_transports(client) -> None:
    schema = TOOLS[0]["inputSchema"]
    assert '"default"' not in json.dumps(schema) and schema["additionalProperties"] is False
    assert schema["properties"]["offences"]["maxItems"] == 100 and schema["properties"]["severe_weather_dates"]["maxItems"] == 31
    assert TOOL in execute_tool("hk_rules_manifest", {"pack": "statutes"})["tools"]
    for case in (TICKET, PARKED, POINTS, LICENCE):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    for base in (TICKET, PARKED, POINTS, LICENCE):
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
    for base, other in ((TICKET, POINTS), (POINTS, LICENCE), (LICENCE, TICKET)):
        for key in other.keys() - {"mode"}:
            reject({**base, key: other[key]})
    for bad in ("2018-05-31", "2026-02-30", "2026-3-02", 20260302, True):
        reject({**TICKET, "contravention_date": bad})
        reject({**TICKET, "notice_date": bad})
        reject({**POINTS, "points_deducted_on": bad})
        reject({**POINTS, "course_completed_on": bad})
        reject({**POINTS, "offences": [{"date": bad, "points": 5}]})
        reject({**PARKED, "severe_weather_dates": [bad]})
    for bad in ("2009-02-08", "2026-02-30", 20260302, None):
        reject({**LICENCE, "licence_issue_date": bad})
    for bad in ("57", "2C", "a", 14, None):
        reject({**TICKET, "item": bad})
    for bad in (0, -1, 401, 1.0, "16", True, None):
        reject({**{k: v for k, v in TICKET.items() if k != "item"}, "speed_over_limit_kmh": bad})
    for bad in (None, "2026-03-05", {}, ["2026-03-05"] * 32):
        reject({**PARKED, "severe_weather_dates": bad})
    row = {"date": "2026-01-10", "points": 5}
    for bad in ([], [1], [None], [{}], [{"date": "2026-01-10"}], [{"points": 5}], [{**row, "name": "x"}], [row] * 101, "x", {},
                *([{**row, "points": p}] for p in (0, 1, 4, 15, -3, 5.0, "5", True, None)),
                *([{**row, "act": a}] for a in (0, 101, 1.0, "1", True, None)),
                *([{**row, "court_ordered_course": c}] for c in (0, 1, "true", None))):
        reject({**POINTS, "offences": bad})
    assert client.post(f"/v1/eval/{TOOL}", json={**POINTS, "offences": [row] * 100}).status_code == 200
    for key in ("minor_convictions", "serious_convictions", "minor_fixed_penalties_paid", "serious_fixed_penalties_paid"):
        for bad in (-1, 101, 1.0, "1", True, None):
            reject({**LICENCE, key: bad})
    for base, key in ((POINTS, "previously_disqualified_under_cap375"), (LICENCE, "full_licence_issued")):
        for bad in (0, 1, "true"):
            reject({**base, key: bad})


def test_no_deduction_once_the_driver_had_15_points() -> None:
    # Cap. 375 s. 6A(2)(a)(ii): no deduction for a course completed with 15 or more points incurred.
    case = {"mode": "driving_points", "previously_disqualified_under_cap375": False, "points_deducted_on": "2026-06-01"}
    for last, warned in (("2026-05-31", True), ("2026-06-01", True), ("2026-06-02", False)):
        offences = [{"date": day, "points": 5} for day in ("2026-01-05", "2026-02-05", last)]
        r = execute_tool("hk_traffic_penalty_eval", {**case, "offences": offences})
        assert r["most_points_within_2_years"] == 12 and r["liable_to_disqualification"] is False
        assert r["verification_tier"] == "tier1_official_vectors"
        assert ("s. 6A(2)(a)(ii)" in r["verification_scope_note"]) is warned
