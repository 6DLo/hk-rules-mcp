"""Cap. 545 and Cap. 545A: percentages, averaging and time limits. Expected results come from the text of the law, from the worked
examples in the Development Bureau's guide (December 2024), and from a separate search through every combination that s. 3 allows."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from fractions import Fraction
from itertools import combinations
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap545_compulsory_sale import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_compulsory_sale_eval"
NAME = "cap545_compulsory_sale.json"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
DAY = "2026-06-01"
PLANS = ["S/H3/34", "S/H5/31", "S/K2/24", "S/K3/36", "S/K5/39", "S/K10/30", "S/TW/35"]


def lot(percent: int, age: int = 65, area: int | None = None, stairs: int | None = None, **changes) -> dict:
    """A lot with 100 shares and small units, whose only building got its permit `age` years before DAY. Area in square metres."""
    row = {
        "owned_shares": percent, "total_shares": 100, "common_part_shares": 0, "smallest_unit_shares": 5,
        "occupation_permit_dates": [f"{2026 - age}-06-01"], "every_building_has_permit": True, "designated_area_plan": "none",
        "industrial_building": "not_industrial",
    }
    if area:
        row["area_sqm_x100"] = area * 100
    if stairs:
        row["staircase_set"] = stairs
    return {**row, **changes}


def chain(count: int) -> list[list[int]]:
    return [[n, n + 1] for n in range(1, count)]


def apply(lots: list[dict], tier: str = TIER3, day: str = DAY, pairs: list[list[int]] | None = None) -> dict:
    case = {"mode": "application", "application_date": day, "lots": lots, "adjoining_lots": chain(len(lots)) if pairs is None else pairs}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
    if tier == TIER3:
        assert r["lean_theorems"], (case, r)
    else:
        assert r["lean_theorems"] == [], (case, r)
    assert [row["lot"] for row in r["lots"]] == list(range(1, len(lots) + 1))
    consistent(r)
    return r


def consistent(r: dict) -> None:
    """What must hold in every answer, whatever the lots."""
    assert r["threshold_met"] is (not r["problems"]) is (r["route"] is not None)
    if not r["threshold_met"]:
        assert (r["must_redevelop_as_one_site"], r["additional_lots"]) == (False, [])
    assert bool(r["additional_lots"]) is (r["route"] == "additional_lots")
    # Each average is listed once, and compares at least two lots.
    assert len({(a["method"], *a["lots"]) for a in r["averages"]}) == len(r["averages"])
    assert all(len(a["lots"]) > 1 for a in r["averages"])
    assert len(set(r["problems"])) == len(r["problems"])


def one(tier: str = TIER3, day: str = DAY, **changes) -> dict:
    """The row for a single lot of which exactly the needed percentage is not assumed: only its class and percentage matter."""
    return apply([lot(50, **changes)], tier, day)["lots"][0]


def order(tier: str = TIER3, **changes) -> dict:
    r = execute_tool(TOOL, {"mode": "after_order", "order_date": "2026-03-10", "lots_in_order": 1, **changes})
    assert r["verification_tier"] == tier
    if tier == TIER3:
        assert r["lean_theorems"], changes
    else:
        assert r["lean_theorems"] == [], changes
    return r


def refuse(case: dict, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, case)


def refuse_lots(lots: list[dict], match: str, day: str = DAY, pairs: object = None) -> None:
    refuse({"mode": "application", "application_date": day, "lots": lots, **({} if pairs is None else {"adjoining_lots": pairs})}, match)


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 16
    for v in vectors:
        assert v["tool"] == TOOL and v["source_type"] in ("devb_guide_example", "clean_room_synthetic")
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- One lot ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("plan", ["none", *PLANS])
def test_age_bands(plan) -> None:
    # Cap. 545A ss. 3 and 4. Years: (just before the birthday, from the birthday), in a designated area or not.
    steps = {50: (90, 70), 60: (70, 65), 70: (65, 65)} if plan != "none" else {50: (90, 80), 60: (80, 70), 70: (70, 65)}
    names = {90: [], "50": ["age_50_to_59"], "60": ["age_60_to_69"], "70": ["age_70_or_more"]}
    for years, (before, after) in steps.items():
        for shift, percent in ((-1, before), (0, after), (1, after)):
            permit = f"{2026 - years}-06-01"
            day = (date(2026, 6, 1) + timedelta(days=shift)).isoformat()
            row = one(day=day, designated_area_plan=plan, occupation_permit_dates=[permit])
            assert row["threshold_bps"] == percent * 100, (plan, years, shift)
            band = years if shift >= 0 else years - 10
            assert row["classes"] == (names[str(band)] if band >= 50 else [])
            assert row["age_ground_can_be_waived"] is (band >= 50)
    assert one(age=1, designated_area_plan=plan)["threshold_bps"] == 9000
    assert one(age=100, designated_area_plan=plan)["threshold_bps"] == 6500


def test_permit_of_29_february() -> None:
    # Counting back 50 years from 28 February 2026 gives 28 February 1976, before the permit of 29 February.
    for day, percent in (("2026-02-28", 90), ("2026-03-01", 80)):
        assert one(day=day, occupation_permit_dates=["1976-02-29"])["threshold_bps"] == percent * 100


def test_every_date_of_the_law() -> None:
    def percent(day, **changes):
        return one(day=day, **changes)["threshold_bps"] // 100

    old = {"occupation_permit_dates": ["1940-01-01"]}
    large = {"occupation_permit_dates": ["1998-01-01"], "smallest_unit_shares": 11}
    works = {"occupation_permit_dates": ["1965-01-01"], "industrial_building": "outside_industrial_zone"}
    for day, expected in (
        # 90% for all from 7 June 1999, 80% for three classes from 1 April 2010, and today's table from 6 December 2024.
        ("1999-06-07", (90, 90, 90)), ("2010-03-31", (90, 90, 90)), ("2010-04-01", (80, 80, 80)), ("2024-12-05", (80, 80, 80)),
        ("2024-12-06", (65, 80, 70)),
    ):
        assert (percent(day, **old), percent(day, **large)) == expected[:2], day
        assert percent(day, **works) == expected[2], day
    # The designated areas made no difference before the amendment.
    assert percent("2024-12-05", designated_area_plan="S/K3/36", occupation_permit_dates=["1960-01-01"]) == 80
    assert percent("2024-12-06", designated_area_plan="S/K3/36", occupation_permit_dates=["1960-01-01"]) == 65
    assert one(day="2024-12-05")["age_ground_can_be_waived"] is False and one(day="2024-12-06")["age_ground_can_be_waived"] is True
    refuse_lots([lot(50)], "on or after 1999-06-07", day="1999-06-06")


def test_large_units() -> None:
    def row(smallest, total=100, common=0, **changes):
        return one(age=30, smallest_unit_shares=smallest, total_shares=total, common_part_shares=common, **changes)

    assert (row(10)["classes"], row(10)["threshold_bps"]) == ([], 9000)
    assert (row(11)["classes"], row(11)["threshold_bps"]) == (["every_unit_over_10_percent"], 8000)
    # "All the undivided shares in the lot" include those for common parts: 10 of 100 is not more than 10%, though it is 11% of the rest.
    assert row(10, 100, 10)["classes"] == [] and row(10, 99, 9)["classes"] == ["every_unit_over_10_percent"]


def test_industrial_lots() -> None:
    outside = {"industrial_building": "outside_industrial_zone"}
    for age, percent, classes, tier in (
        (29, 90, [], TIER3), (30, 70, ["industrial_outside_industrial_zone"], TIER3),
        # The guide's table gives 70% here, although the age class says 80%.
        (55, 70, ["industrial_outside_industrial_zone", "age_50_to_59"], TIER3),
        (65, 70, ["industrial_outside_industrial_zone", "age_60_to_69"], TIER3),
        (75, 65, ["industrial_outside_industrial_zone", "age_70_or_more"], TIER1),
    ):
        row = one(tier, age=age, **outside)
        assert (row["threshold_bps"], row["classes"]) == (percent * 100, classes), age
    assert one(TIER1, age=65, designated_area_plan="S/TW/35", **outside)["threshold_bps"] == 6500
    assert one(age=55, designated_area_plan="S/TW/35", **outside)["threshold_bps"] == 7000
    assert one(age=30, industrial_building="in_industrial_zone")["threshold_bps"] == 9000
    assert one(age=55, industrial_building="in_industrial_zone")["threshold_bps"] == 8000
    # Every building must be old enough.
    assert one(occupation_permit_dates=["1980-01-01", "1996-06-01"], **outside)["threshold_bps"] == 7000
    assert one(occupation_permit_dates=["1980-01-01", "1996-06-02"], **outside)["threshold_bps"] == 9000


def test_more_than_one_class() -> None:
    r = apply([lot(70, 65, smallest_unit_shares=11)], TIER1)
    assert r["threshold_met"] is True and r["lots"][0]["classes"] == ["every_unit_over_10_percent", "age_60_to_69"]
    assert "80% for a lot where every unit" in r["verification_scope_note"] and "industrial" not in r["verification_scope_note"]
    # The same percentage in both classes leaves no doubt.
    assert one(age=55, smallest_unit_shares=11)["threshold_bps"] == 8000
    both = apply([lot(70, 40, smallest_unit_shares=11, industrial_building="outside_industrial_zone")], TIER1)
    assert both["lots"][0]["threshold_bps"] == 7000
    assert one(TIER3, day="2024-12-05", age=65, smallest_unit_shares=11)["threshold_bps"] == 8000


def test_buildings_in_different_age_bands() -> None:
    def percent(tier, *ages, **changes):
        r = apply([lot(50, occupation_permit_dates=[f"{2026 - age}-06-01" for age in ages], **changes)], tier)
        return r["lots"][0]["threshold_bps"] // 100, r.get("verification_scope_note", "")

    assert percent(TIER3, 61, 69)[0] == 70 and percent(TIER3, 70, 99)[0] == 65 and percent(TIER3, 50, 59)[0] == 80
    for ages, newest in (((55, 65), 80), ((65, 55), 80), ((69, 70), 70), ((59, 60, 61), 80), ((55, 75), 80)):
        figure, note = percent(TIER1, *ages)
        assert figure == 90 and f"would be {newest}%" in note
    figure, note = percent(TIER1, 55, 65, designated_area_plan="S/K3/36")
    assert figure == 90 and "would be 70%" in note
    # Another class still applies, and one building under 50 simply means no age class.
    assert percent(TIER3, 49, 65)[0] == 90
    # The newest building alone would not need less, so the doubt about the age bands changes nothing.
    assert percent(TIER3, 55, 65, smallest_unit_shares=11)[0] == 80
    assert percent(TIER3, 55, 65, industrial_building="outside_industrial_zone")[0] == 70
    figure, note = percent(TIER1, 65, 75, smallest_unit_shares=11)
    assert figure == 80 and "would be 70%" in note
    r = apply([lot(50, occupation_permit_dates=["1971-06-01", "1961-06-01"])], TIER3, day="2024-12-05")
    assert r["lots"][0]["threshold_bps"] == 8000
    r = apply([lot(50, occupation_permit_dates=["1971-06-01", "1961-06-01"])], TIER1)
    assert r["lots"][0]["age_ground_can_be_waived"] is True
    # Every building must be 50 or more, not only the oldest.
    assert one(occupation_permit_dates=["1961-06-01", "1976-06-02"])["age_ground_can_be_waived"] is False
    assert one(occupation_permit_dates=["1961-06-01", "1976-06-01"], tier=TIER1)["age_ground_can_be_waived"] is True


def test_section_names_only_law_in_force() -> None:
    for day, notice in (("1999-06-07", False), ("2010-03-31", False), ("2010-04-01", True), ("2024-12-06", True)):
        assert ("Cap. 545A" in apply([lot(95)], day=day)["section"]) is notice


def test_buildings_without_a_permit() -> None:
    for dates in ([], ["1950-01-01"]):
        r = apply([lot(50, occupation_permit_dates=dates, every_building_has_permit=False)], TIER1)
        assert (r["lots"][0]["threshold_bps"], r["lots"][0]["classes"]) == (9000, [])
        assert "without an occupation permit" in r["verification_scope_note"]
        assert r["lots"][0]["age_ground_can_be_waived"] is False
    large = lot(50, occupation_permit_dates=[], every_building_has_permit=False, smallest_unit_shares=11,
                industrial_building="outside_industrial_zone")
    assert apply([large], TIER1)["lots"][0]["classes"] == ["every_unit_over_10_percent"]
    assert one(TIER3, day="2010-03-31", occupation_permit_dates=[], every_building_has_permit=False)["threshold_bps"] == 9000


def test_shares_are_compared_exactly() -> None:
    huge = {"total_shares": 10**9, "smallest_unit_shares": 1}
    for owned, met in ((7 * 10**8 - 1, False), (7 * 10**8, True)):
        r = apply([lot(0, **{**huge, "owned_shares": owned})])
        assert (r["threshold_met"], r["route"]) == (met, "single_lot" if met else None)
        assert r["lots"][0]["owned_bps"] == (7000 if met else 6999)
        assert r["lots"][0]["more_shares_needed_alone"] == (0 if met else 1)
    # Example 28 of the guide: 30 of 45 shares, 5 of them for common parts, is 75%.
    row = apply([lot(30, total_shares=45, common_part_shares=5, smallest_unit_shares=10)], TIER1)["lots"][0]
    assert row["owned_bps"] == 7500
    # 7 flats of 10 can hold less than 70% of the shares.
    assert apply([lot(65)])["threshold_met"] is False
    for total in range(1, 41):
        for age, percent in ((65, 70), (75, 65), (55, 80), (40, 90)):
            needed = next(n for n in range(total + 1) if Fraction(n, total) >= Fraction(percent, 100))
            for owned in range(total):
                r = execute_tool(TOOL, {"mode": "application", "application_date": DAY, "lots": [
                    lot(0, age, owned_shares=owned, total_shares=total, smallest_unit_shares=1)]})
                expected = percent if total >= 10 else min(percent, 80)  # With under 10 shares, one share is more than 10%.
                if expected == percent:
                    assert r["lots"][0]["more_shares_needed_alone"] == max(0, needed - owned)
                    assert r["threshold_met"] is (owned >= needed)


# --- Several lots ----------------------------------------------------------------------------------


def averages(r: dict) -> list[tuple]:
    return [(a["lots"], a["method"], a["owned_bps"], a["threshold_bps"], a["met"]) for a in r["averages"]]


def test_guide_examples_1_to_6() -> None:
    # 1 to 3: each lot reaches 70% by itself, whether or not the lots adjoin.
    for pairs in ([[1, 2]], []):
        r = apply([lot(70), lot(92)], pairs=pairs)
        assert (r["route"], r["must_redevelop_as_one_site"], r["averages"]) == ("majority_owned_lots", False, [])
        assert "3(2)(a)" in r["section"]
    # 4 to 6: a shared staircase, simple averages of 80%, 75% and 77%.
    for owned, average in (((68, 92), 8000), ((68, 85, 72), 7500), ((68, 74, 92, 80, 82, 78, 66, 76), 7700)):
        r = apply([lot(p, stairs=1) for p in owned], pairs=[])
        assert (r["route"], r["must_redevelop_as_one_site"]) == ("staircase_connected_lots", False)
        assert averages(r) == [(list(range(1, len(owned) + 1)), "simple", average, 7000, True)]


def test_guide_examples_7_to_10() -> None:
    lots = [lot(65, area=100), lot(80, area=100)]
    assert apply(lots)["route"] == "adjoining_lots"
    assert apply([*lots, lot(75, area=100)], pairs=[[1, 2], [2, 3]])["route"] == "adjoining_lots"
    # Two separate pairs, and two lots with Government land between them, are not one cluster.
    r = apply([*lots, *lots], pairs=[[1, 2], [3, 4]])
    assert r["threshold_met"] is False and "one cluster" in r["problems"][0]
    r = apply(lots, pairs=[])
    assert r["threshold_met"] is False and "one cluster" in r["problems"][0]


def test_guide_examples_11_to_14() -> None:
    r = apply([lot(85, 72, 200), lot(65, 56, 600), lot(100, 61, 200)])
    assert (r["route"], averages(r)) == ("adjoining_lots", [([1, 2, 3], "weighted_by_area", 7600, 7500, True)])
    assert r["must_redevelop_as_one_site"] is True
    # 12: 60% is under the 65% floor, and 80% under the 90% needed in a lot of no specified class.
    r = apply([lot(60, 55, 200), lot(80, 45, 200), lot(80, 60, 700)])
    assert r["threshold_met"] is False and [p[:5] for p in r["problems"]] == ["Lot 1", "Lot 2"]
    assert "65%" in r["problems"][0] and "90%" in r["problems"][1]
    # 13: lot 2 joins the others but is left out of the average. The guide prints 76.7% and 72.2%.
    r = apply([lot(65, 55, 200), lot(95, 45, 200), lot(80, 60, 700)])
    assert (r["route"], averages(r)) == ("adjoining_lots", [([1, 3], "weighted_by_area", 7666, 7222, True)])
    # 14: the area of lot 3 cannot be ascertained. The guide prints 72.9%.
    lots = [lot(65, 64, 100), lot(75, 65, 350), lot(70, 66), lot(73, 62, 700)]
    r = apply(lots)
    assert (r["route"], averages(r)) == ("adjoining_lots", [([1, 2, 4], "weighted_by_area", 7291, 7000, True)])
    r = apply([*lots[:2], lot(69, 66), lots[3]], TIER1)
    assert r["threshold_met"] is False and r["problems"][0].startswith("Lot 3: with no area")


SET = [lot(60, stairs=1), lot(80, stairs=1)]
SET2 = [lot(60, stairs=2), lot(80, stairs=2)]


@pytest.mark.parametrize(("lots", "route", "extra", "weighted"), [
    ([lot(80, stairs=1), lot(60, stairs=1), lot(55, stairs=2), lot(85, stairs=2)], "mixed_lots", [], []),  # 15
    ([lot(75), lot(55, stairs=1), lot(85, stairs=1)], "mixed_lots", [], []),  # 16
    ([lot(75), lot(55, stairs=1), lot(85, stairs=1), lot(70)], "mixed_lots", [], []),  # 17
    ([lot(80, stairs=1), lot(60, stairs=1), lot(65, area=300), lot(73, area=700)], "mixed_lots", [], [([3, 4], 7060)]),  # 18
    ([lot(85), *SET, lot(65, area=300), lot(73, area=700)], "mixed_lots", [], [([4, 5], 7060)]),  # 20
    ([lot(65, area=100), *SET, lot(65, area=300), lot(73, area=700)], "additional_lots", [1], [([4, 5], 7060), ([1, 4, 5], 7009)]),  # 21
    ([lot(65, area=300), *SET, lot(73, area=700)], "additional_lots", [1], [([1, 4], 7060)]),  # 22
    ([lot(65, area=200), *SET, lot(65, area=200), *SET2, lot(73, area=700)], "additional_lots", [1, 4], [([1, 4, 7], 7009)]),  # 23
    ([lot(65, area=200), *SET, lot(73, area=700), *SET2, lot(65, area=200)], "additional_lots", [1, 7], [([1, 4, 7], 7009)]),  # 24
    ([lot(65, area=50), lot(65, area=50), *SET, lot(65, area=300), lot(73, area=700)], "additional_lots", [1, 2],
     [([1, 2], 6500), ([5, 6], 7060), ([1, 2, 5, 6], 7009)]),  # 25
])
def test_guide_examples_15_to_25(lots, route, extra, weighted) -> None:
    r = apply(lots)
    assert (r["route"], r["additional_lots"], r["must_redevelop_as_one_site"]) == (route, extra, True)
    assert [(a["lots"], a["owned_bps"]) for a in r["averages"] if a["method"] == "weighted_by_area"] == weighted
    assert all((a["owned_bps"], a["met"]) == (7000, True) for a in r["averages"] if a["method"] == "simple")
    assert all(a["met"] is (a["owned_bps"] >= 7000) for a in r["averages"])


def test_guide_examples_19_26_and_27() -> None:
    # 19: a majority-owned lot next to a set of adjoining lots can be tested as one larger set.
    assert apply([lot(80), lot(65, area=300), lot(73, area=700)])["route"] == "adjoining_lots"
    r = apply([lot(60, stairs=1), lot(100, stairs=1)])
    assert (r["route"], averages(r)) == ("staircase_connected_lots", [([1, 2], "simple", 8000, 7000, True)])
    r = apply([lot(65, area=200), lot(100, area=200), lot(70, area=400)])
    assert (r["route"], averages(r)) == ("adjoining_lots", [([1, 2, 3], "weighted_by_area", 7625, 7000, True)])


def test_problems_name_what_is_wrong() -> None:
    r = apply([lot(60, stairs=1), lot(70, stairs=1), lot(80)])
    assert r["problems"] == ["Lots 1, 2 share a staircase, and the average owned in them is below 70%."]
    r = apply([lot(65, area=500), *SET, lot(73, area=500)])
    assert len(r["problems"]) == 1 and r["problems"][0].startswith("Averaged by area")
    r = apply([*SET, lot(66, area=100)])
    assert len(r["problems"]) == 1 and r["problems"][0].startswith("Averaged by area")


def test_area_counts_for_adjoining_lots_and_not_for_staircases() -> None:
    small, large = lot(100, area=100), lot(65, area=900)
    assert apply([small, large])["threshold_met"] is False  # 68.5% by area, although the plain average is 82.5%.
    assert apply([lot(100, area=600), lot(65, area=900)])["threshold_met"] is True
    assert apply([{**small, "staircase_set": 1}, {**large, "staircase_set": 1}])["threshold_met"] is True
    # There is no 65% floor in lots that share a staircase.
    assert apply([lot(41, stairs=1), lot(99, stairs=1)])["threshold_met"] is True
    assert apply([lot(41, area=1), lot(99, area=99)])["threshold_met"] is False
    # Exactly the average needed is enough.
    for owned, met in ((74, False), (75, True)):
        assert apply([lot(65, area=100), lot(owned, area=100)])["threshold_met"] is met
    # Different percentages are averaged by area too: 80% and 65% over 100 and 200 square metres is exactly 70%.
    for owned, met in ((67, False), (68, True)):
        assert apply([lot(75, 55, 100), lot(owned, 75, 200)])["threshold_met"] is met


def test_lots_that_share_a_staircase_and_might_adjoin() -> None:
    lots = [lot(66, area=100, stairs=1), lot(72, area=900, stairs=1)]
    r = apply(lots, TIER1)
    assert r["threshold_met"] is False and "not meant for them" in r["verification_scope_note"]
    assert apply([{k: v for k, v in row.items() if k != "staircase_set"} for row in lots])["route"] == "adjoining_lots"
    assert apply(lots, pairs=[])["threshold_met"] is False
    assert apply([lot(66, area=100, stairs=1), lot(69, area=900, stairs=1)])["threshold_met"] is False
    # Different percentages in one set: the higher one is used.
    for owned, met in ((93, False), (94, True)):
        r = apply([lot(owned, 55, stairs=1), lot(66, 65, stairs=1)], TIER1)
        assert r["threshold_met"] is met and averages(r)[0][3] == 8000 and "The highest is used" in r["verification_scope_note"]


def test_staircase_lots_that_each_reach_their_own_percentage() -> None:
    # 70% of a lot that needs 70% and 80% of one that needs 80% average 75%. Both are majority-owned lots, so they need no average.
    own = [lot(70, 65, stairs=1), lot(80, 55, stairs=1)]
    pair = [lot(65, area=100), lot(80, area=100)]
    r = apply([*own, *pair])
    assert (r["route"], averages(r), r["must_redevelop_as_one_site"]) == (
        "mixed_lots", [([3, 4], "weighted_by_area", 7250, 7000, True)], True)
    # With another shared staircase, and with an additional lot.
    assert apply([*own, *SET2])["route"] == "mixed_lots"
    r = apply([*own, *SET2, lot(65, area=100)], TIER1)
    assert r["threshold_met"] is False and r["problems"][0].startswith("Averaged by area")
    r = apply([lot(75, area=900), *own, *SET2, lot(65, area=100)])
    assert (r["route"], r["additional_lots"]) == ("additional_lots", [6])
    # Additional lots need a set of staircase-connected lots, and these two are none.
    r = apply([lot(75, area=900), *own, lot(66, area=100)], TIER1)
    assert (r["threshold_met"], r["averages"]) == (False, []) and "counted as lots that each reach their own" in r["verification_scope_note"]
    # They must still adjoin the others, and one point less in either lot is too little.
    assert apply([*own, *pair], pairs=[[1, 2], [3, 4]])["threshold_met"] is False
    for changed in ([lot(69, 65, stairs=1), own[1]], [own[0], lot(79, 55, stairs=1)]):
        r = apply([*changed, *pair], TIER1)
        assert r["threshold_met"] is False and r["problems"] == ["Lots 1, 2 share a staircase, and the average owned in them is below 80%."]
    # A wholly owned lot (s. 3(2B)): enough with a set of adjoining lots, but not with majority-owned lots alone.
    whole = [lot(100, 40, stairs=1), lot(75, 65, stairs=1)]
    assert apply([*whole, *pair])["route"] == "mixed_lots"
    r = apply([*whole, lot(90)], TIER1)
    assert r["threshold_met"] is False and [p.split(" ", 2)[1] for p in r["problems"]] == ["1,", "1"]
    assert "counted as lots that each reach their own" in r["verification_scope_note"]
    # Lots 5 and 6 average out, but they adjoin only the two lots whose status is in doubt.
    r = apply([*SET2, *own, lot(65, area=100), lot(75, area=900)], TIER1, pairs=[[1, 2], [2, 3], [3, 4], [4, 5], [3, 6]])
    assert r["problems"] == ["No additional lot adjoins a lot with a shared staircase."]
    assert "counted as lots that each reach their own" in r["verification_scope_note"]
    # Three lots: the first reaches its own percentage and can be entered by itself.
    three = [lot(66, 75, stairs=1), lot(85, 55, stairs=1), lot(76, 55, stairs=1)]
    r = apply(three, TIER1)
    assert r["threshold_met"] is False and "without staircase_set" in r["verification_scope_note"]
    assert apply([lot(66, 75), *three[1:]])["route"] == "mixed_lots"
    r = apply([lot(60, stairs=1), lot(70, 55, stairs=1), lot(60, stairs=1)], TIER1)
    assert "without staircase_set" not in r["verification_scope_note"]
    assert "without staircase_set" not in apply(three[:1] + three[2:], TIER1)["verification_scope_note"]
    # Before the amendment every lot had to reach its own percentage, whatever the average.
    assert apply([lot(80, stairs=1), lot(90, 40, stairs=1)], day="2024-12-05")["route"] == "majority_owned_lots"
    r = apply([lot(80, stairs=1), lot(90, 40, stairs=1), lot(70)], day="2024-12-05")
    assert len(r["problems"]) == 1 and "every lot had to reach" in r["problems"][0]


def test_additional_lots() -> None:
    # Lot 4 falls short and adjoins only lot 3, which is in no class. Lot 5 adjoins the staircase lots, so with it both can be additional.
    lots = [*SET, lot(95, 40, 100), lot(65, area=100), lot(73, area=900)]
    r = apply(lots, pairs=[[1, 2], [2, 3], [3, 4], [1, 5]])
    assert (r["route"], r["additional_lots"]) == ("additional_lots", [4, 5])
    # A lot in no class is never an additional lot, even in a group that falls short.
    r = apply(lots, pairs=[[1, 2], [2, 3], [3, 4], [1, 4], [1, 5]])
    assert (r["route"], r["additional_lots"]) == ("additional_lots", [4])
    # If no lot in a class adjoins the staircase lots, there can be no additional lot.
    r = apply([*SET, lot(95, 40, 100), lot(65, area=100), lot(95, 40, 100), lot(73, area=900)],
              pairs=[[1, 2], [2, 3], [3, 4], [1, 5], [5, 6]])
    assert r["threshold_met"] is False and "No additional lot adjoins" in r["problems"][0]
    # The floor of 65%, the average and the cluster all still matter.
    for changed, problem in ((lot(64, area=100), "65%"), (lot(65, area=2000), "Averaged by area")):
        r = apply([changed, *SET, lot(73, area=700)])
        assert r["threshold_met"] is False and any(problem in p for p in r["problems"]), changed
    assert apply([lot(65, area=100), *SET, lot(73, area=700)], pairs=[[2, 3], [3, 4]])["threshold_met"] is False
    # Without a shared staircase the lots must form one set. The average is not the problem here, only the gap between the lots.
    r = apply([lot(65, area=100), lot(73, area=700)], pairs=[])
    assert len(r["problems"]) == 1 and "one cluster" in r["problems"][0] and averages(r) == [([1, 2], "weighted_by_area", 7200, 7000, True)]
    r = apply([lot(65, area=100), lot(73, area=100)])
    assert len(r["problems"]) == 1 and averages(r) == [([1, 2], "weighted_by_area", 6900, 7000, False)]


def test_lots_without_an_area() -> None:
    r = apply([lot(100), lot(66, area=100)])
    assert r["threshold_met"] is False and r["problems"][-1].endswith("left out.")
    assert "3.3.2.3" in apply([lot(66), lot(90, area=900)], TIER1)["verification_scope_note"]
    assert apply([lot(70), lot(100)])["route"] == "adjoining_lots"


def test_wholly_owned_lots() -> None:
    refuse_lots([lot(100)], "already own every lot")
    refuse_lots([lot(100), lot(100)], "already own every lot")
    # From 6 December 2024 s. 3(2B) covers lots that share a staircase or adjoin. It leaves out s. 3(2)(a).
    r = apply([lot(100), lot(85)], TIER1, pairs=[])
    assert r["threshold_met"] is False and "Lot 1 is wholly owned" in r["problems"][-1] and "not settled" in r["verification_scope_note"]
    assert apply([lot(100, area=1), lot(85, area=1)])["route"] == "adjoining_lots"
    assert apply([lot(99), lot(85)], pairs=[])["route"] == "majority_owned_lots"
    # Before that date the courts had excluded them.
    for lots in ([lot(100), lot(85)], [lot(100, stairs=1), lot(75, stairs=1)]):
        r = apply(lots, TIER1, day="2024-12-05")
        assert r["threshold_met"] is False and len(r["problems"]) == 1 and "Bond Star" in r["verification_scope_note"]
    assert apply([lot(100, stairs=1), lot(75, stairs=1)], day="2024-12-06")["route"] == "staircase_connected_lots"


def test_common_part_shares_held_by_someone_else() -> None:
    # s. 3(7)(a) leaves them out of the percentage only. Whoever holds them is still a minority owner, so an order is needed.
    units = lot(95, common_part_shares=5)
    r = apply([units], TIER1)
    assert (r["route"], r["lots"][0]["owned_bps"]) == ("single_lot", 10000)
    assert "In lot 1 " in r["verification_scope_note"] and "this answer does not apply" in r["verification_scope_note"]
    assert apply([units, units], TIER1)["route"] == "majority_owned_lots"
    assert apply([units, lot(85)], TIER1, pairs=[])["route"] == "majority_owned_lots"
    assert apply([units, lot(85)], TIER1, pairs=[], day="2024-12-05")["route"] == "majority_owned_lots"
    r = apply([{**units, "staircase_set": 1}, lot(75, stairs=1)], TIER1, day="2024-12-05")
    assert (r["route"], averages(r)) == ("staircase_connected_lots", [([1, 2], "simple", 8750, 8000, True)])
    assert "Bond Star" not in r["verification_scope_note"]
    # With a wholly owned lot beside it, the answer again depends on who holds them.
    assert apply([units, lot(100)], TIER1)["route"] == "adjoining_lots"
    # It makes no difference where s. 3(2B) allows a wholly owned lot, or where the percentage is not reached anyway.
    assert apply([{**units, "area_sqm_x100": 100_00}, lot(65, area=100)])["route"] == "adjoining_lots"
    assert apply([units, lot(75)], pairs=[], day="2024-12-05")["threshold_met"] is False
    assert apply([lot(94, common_part_shares=5)])["route"] == "single_lot"


def test_combinations_before_december_2024() -> None:
    day = "2024-12-05"
    assert apply([lot(80), lot(92)], day=day, pairs=[])["route"] == "majority_owned_lots"
    assert apply([lot(68, stairs=1), lot(92, stairs=1)], day=day)["route"] == "staircase_connected_lots"
    assert apply([lot(67, stairs=1), lot(92, stairs=1)], day=day)["threshold_met"] is False
    for lots in (
        [lot(65, area=100), lot(99, area=900)],  # Adjoining lots.
        [lot(85), lot(65, stairs=1), lot(99, stairs=1)],  # Mixed lots.
        [lot(65, stairs=1), lot(99, stairs=1), lot(65, stairs=2), lot(99, stairs=2)],
    ):
        assert apply(lots, day="2024-12-06")["threshold_met"] is True
        r = apply(lots, day=day)
        assert r["threshold_met"] is False and "Before 6 December 2024" in r["problems"][0]


# A search through every combination that s. 3(2) and (2A) allow, written from the text and independent of the tool.
Row = tuple[Fraction, int, "int | None", "int | None"]  # Percentage owned, percentage needed, area, staircase set.


def _joined(members: tuple[int, ...], beside: set[tuple[int, int]]) -> bool:
    seen, queue = {members[0]}, [members[0]]
    while queue:
        here = queue.pop()
        for other in members:
            if other not in seen and (here, other) in beside:
                seen.add(other)
                queue.append(other)
    return len(seen) == len(members)


def _splits(items: tuple[int, ...]):
    if not items:
        yield []
        return
    first, rest = items[0], items[1:]
    for size in range(len(rest) + 1):
        for others in combinations(rest, size):
            left = tuple(i for i in rest if i not in others)
            for tail in _splits(left):
                yield [(first, *others), *tail]


def allowed(lots: list[Row], beside: set[tuple[int, int]], additional: bool = True) -> bool:
    everyone = tuple(range(len(lots)))
    reaches = [owned >= needed for owned, needed, _, _ in lots]
    classed = [needed < 90 for _, needed, _, _ in lots]

    def averages_out(members) -> bool:  # s. 3(8)(c) and (9)
        counted = [lots[i] for i in members if classed[i] and lots[i][2]]
        return sum(area * owned for owned, _, area, _ in counted) >= sum(area * needed for _, needed, area, _ in counted)

    def fit(i) -> bool:  # s. 3(8)(b)(iii), and the guide on lots without an area
        return lots[i][0] >= (65 if classed[i] else 90) and (lots[i][2] is not None or reaches[i])

    def adjoining(members) -> bool:
        return len(members) > 1 and _joined(members, beside) and all(map(fit, members)) and averages_out(members)

    if all(reaches) and not any(owned == 100 for owned, *_ in lots):
        return True
    sets = [tuple(i for i in everyone if lots[i][3] == key) for key in {row[3] for row in lots if row[3]}]
    stairs = [s for s in sets if sum(lots[i][0] for i in s) >= len(s) * max(lots[i][1] for i in s)]
    # Lots of any other set must each be a majority-owned lot. The average by area was not meant for them, so they do not count in it.
    separate = [i for s in sets if s not in stairs for i in s]
    if not all(reaches[i] for i in separate):
        return False
    rest = tuple(i for i in everyone if not lots[i][3])
    if len(stairs) == 1 and not rest and not separate:
        return True
    if not _joined(everyone, beside):
        return False
    if not stairs and not separate and adjoining(rest):
        return True
    for size in range(len(rest) + 1 if additional else 1):
        for extra in combinations(rest, size):
            if extra and not (
                stairs and all(classed[i] and fit(i) for i in extra) and averages_out(rest)
                and any((i, j) in beside for i in extra for s in stairs for j in s)
            ):
                continue
            base = tuple(i for i in rest if i not in extra)
            for blocks in _splits(base):
                if all(reaches[b[0]] if len(b) == 1 else adjoining(b) for b in blocks):
                    kinds = ({"stairs"} if stairs else set()) | ({"one"} if separate else set())
                    kinds |= {"one" if len(b) == 1 else "set" for b in blocks}
                    if (len(stairs) > 1 or len(kinds) > 1) and len(everyone) - len(extra) >= 3:
                        return True
    return False


def test_random_cases_against_the_full_search() -> None:
    rng = random.Random(545)
    ages = {65: 75, 70: 65, 80: 55, 90: 40}
    seen: dict[str | None, int] = {}
    own = 0  # Answers that rest on staircase lots that each reach their own percentage.
    for trial in range(5000):
        count = rng.randint(2, 6)
        beside = [[a, b] for a, b in combinations(range(1, count + 1), 2) if b == a + 1 and rng.random() < 0.93 or rng.random() < 0.15]
        keys: list[int | None] = [None] * count
        start = rng.randint(0, count - 1)
        if rng.random() < 0.6 and start + 1 < count:
            keys[start] = keys[start + 1] = 1
            if start + 3 < count and rng.random() < 0.5:
                keys[start + 2] = keys[start + 3] = 2
        rows: list[Row] = [
            (Fraction(rng.choice((60, 65, 66, 68, 70, 72, 75, 80, 85, 90, 95, 100))), rng.choice((65, 70, 70, 70, 80, 90)),
             None if rng.random() < 0.08 else rng.randint(1, 9), key) for key in keys
        ]
        if trial % 3 == 0:  # Small lots that fall short beside large ones that do not, so that additional lots come up more often.
            rows = []
            for key in keys:
                short = not key and rng.random() < 0.5
                rows.append((Fraction(rng.choice((66, 74, 80) if key else (65, 66) if short else (72, 76, 95))),
                             90 if rng.random() < 0.05 else 70, rng.randint(1, 3) if short else rng.randint(4, 9), key))
        if trial % 10 == 1 and 1 in keys:  # Two lots that share a staircase, each just at its own percentage.
            n = keys.index(1)
            rows[n:n + 2] = [(Fraction(needed), needed, rows[n][2], 1) for needed in rng.sample((65, 70, 80, 90), 2)]
        if all(owned == 100 for owned, *_ in rows):
            continue
        both = {(a - 1, b - 1) for a, b in beside} | {(b - 1, a - 1) for a, b in beside}
        case = {"mode": "application", "application_date": DAY, "adjoining_lots": beside, "lots": [
            lot(int(owned), ages[needed], area, key) for owned, needed, area, key in rows]}
        r = execute_tool(TOOL, case)
        assert [row["threshold_bps"] for row in r["lots"]] == [needed * 100 for _, needed, _, _ in rows]
        consistent(r)
        assert r["threshold_met"] is allowed(rows, both), case
        # Additional lots are named only if no other combination works.
        assert (r["route"] == "additional_lots") is (r["threshold_met"] and not allowed(rows, both, additional=False)), case
        seen[r["route"]] = seen.get(r["route"], 0) + 1
        in_sets = {number for average in r["averages"] if average["method"] == "simple" for number in average["lots"]}
        own += r["route"] in ("mixed_lots", "additional_lots") and any(key and n not in in_sets for n, key in enumerate(keys, 1))
    # Every kind of result has to come up often enough for the comparison to mean something.
    assert set(seen) == {None, "majority_owned_lots", "staircase_connected_lots", "adjoining_lots", "mixed_lots", "additional_lots"}
    assert min(seen.values()) >= 40 and own >= 10, (seen, own)


# --- After an order --------------------------------------------------------------------------------


def test_sale_and_redevelopment_dates() -> None:
    r = order()
    assert (r["complete_sale_by"], r["complete_sale_by_if_extended"], r["redevelopment_max_years"]) == ("2026-06-10", "2026-09-10", 6)
    assert "sale_in_time" not in r and "redevelop_by_at_latest" not in r
    for owner, in_time in (("2026-03-10", "yes"), ("2026-06-10", "yes"), ("2026-06-11", "only_if_extended"),
                           ("2026-09-10", "only_if_extended"), ("2026-09-11", "no")):
        r = order(owner_date=owner)
        assert r["sale_in_time"] == in_time and ("redevelop_by_at_latest" in r) is (in_time != "no")
    r = order(owner_date="2026-05-20")
    assert (r["redevelop_by_at_latest"], r["tenants_must_leave_by"]) == ("2032-05-20", "2026-11-20")
    assert r["tell_director_of_lands_by"] == r["tell_tenants_by"] == "2026-06-03"
    assert order(owner_date="2026-05-20", lots_in_order=2)["redevelop_by_at_latest"] == "2033-05-20"
    # Seven years depends on the date of the order (s. 9(2)), not of the application.
    for day, years in (("2024-12-05", 6), ("2024-12-06", 7)):
        assert order(order_date=day, lots_in_order=2)["redevelopment_max_years"] == years
        assert order(order_date=day)["redevelopment_max_years"] == 6
    # Short months and leap years.
    r = order(order_date="2025-11-30", owner_date="2025-12-31")
    assert (r["complete_sale_by"], r["complete_sale_by_if_extended"], r["tenants_must_leave_by"]) == ("2026-02-28", "2026-05-30", "2026-06-30")
    assert order(TIER1, order_date="2028-01-10", owner_date="2028-02-29")["redevelop_by_at_latest"] == "2034-02-28"
    # Only the two limits of 14 days move for holidays (Cap. 1 s. 71(1)(b); CACV 220/2000, para. 29).
    assert "Only a limit of 14 days moves on" in r["date_note"] and "days, not months" in r["date_note"]
    refuse({"mode": "after_order", "order_date": "2026-03-10", "lots_in_order": 1, "owner_date": "2026-03-09"}, "before order_date")
    refuse({"mode": "after_order", "order_date": "1999-06-06", "lots_in_order": 1}, "on or after 1999-06-07")


def test_owner_occupiers() -> None:
    def stay(since, filed, **changes):
        return order(occupied_since=since, occupation_notice_date=filed, **changes)["owner_occupier"]

    assert stay("2025-12-09", "2026-03-09")["can_stay"] is True
    late = stay("2025-12-10", "2026-03-10")
    assert late["can_stay"] is False and "before the date of the order" in late["reasons"][0] and len(late["reasons"]) == 1
    short = stay("2025-12-10", "2026-03-09")
    assert short["can_stay"] is False and "3 months" in short["reasons"][0] and len(short["reasons"]) == 1
    assert len(stay("2026-02-01", "2026-03-11")["reasons"]) == 2
    assert stay("2026-03-01", "2026-03-01")["can_stay"] is False
    refuse({"mode": "after_order", "order_date": "2026-03-10", "lots_in_order": 1, "occupied_since": "2026-03-02",
            "occupation_notice_date": "2026-03-01"}, "occupied_since is after")
    # The 3 months end on the day before the notice. Before 30 April they start on 30 January, and before 28 February on 28 November.
    for since, filed, ordered, enough in (
        ("2026-01-30", "2026-04-30", "2026-05-01", True), ("2026-01-31", "2026-04-30", "2026-05-01", False),
        ("2025-11-28", "2026-02-28", "2026-03-10", True), ("2025-11-29", "2026-02-28", "2026-03-10", False),
        ("2026-02-28", "2026-05-31", "2026-06-01", True), ("2026-03-01", "2026-05-31", "2026-06-01", False),
    ):
        assert stay(since, filed, order_date=ordered)["can_stay"] is enough, (since, filed)
    assert stay("2020-01-01", "2026-03-09")["stay_until_at_latest"] is None
    assert stay("2020-01-01", "2026-03-09", owner_date="2026-05-31")["stay_until_at_latest"] == "2026-11-30"
    assert stay("2020-01-01", "2026-03-10", owner_date="2026-05-31")["stay_until_at_latest"] is None
    assert stay("2020-01-01", "2026-03-09", owner_date="2026-09-11")["stay_until_at_latest"] is None
    base = {"mode": "after_order", "order_date": "2026-03-10", "lots_in_order": 1}
    refuse({**base, "occupied_since": "2020-01-01"}, "together")
    refuse({**base, "occupation_notice_date": "2026-03-01"}, "together")
    early = {**base, "occupied_since": "2020-01-01", "occupation_notice_date": "2024-12-06"}
    refuse({**early, "order_date": "2024-12-05"}, "on or after 2024-12-06")
    refuse({**early, "occupation_notice_date": "2024-12-05"}, "on or after 2024-12-06")
    execute_tool(TOOL, early)


# --- Interface -------------------------------------------------------------------------------------


def test_input_errors() -> None:
    refuse_lots([lot(50, owned_shares=96, common_part_shares=5)], "cannot exceed")
    refuse_lots([lot(50, smallest_unit_shares=96, common_part_shares=5)], "cannot exceed")
    refuse_lots([lot(50, common_part_shares=100)], "cannot exceed")
    refuse_lots([lot(50, occupation_permit_dates=["2026-06-02"])], "after application_date")
    apply([lot(50, occupation_permit_dates=["2026-06-01"])])
    refuse_lots([lot(50, occupation_permit_dates=[])], "needs at least one date")
    refuse_lots([lot(50, stairs=1)], "at least 2 lots")
    refuse_lots([lot(50, stairs=1), lot(50, stairs=2)], "at least 2 lots")
    two = [lot(66, area=1), lot(80, area=1)]
    for pairs, match in (([[1, 1]], "itself"), ([[1, 2], [2, 1]], "repeats"), ([[1, 2], [1, 2]], "repeats"), ([[1]], "two lot numbers"),
                         ([[1, 2, 2]], "two lot numbers"), ([12], "two lot numbers"), ([[1, 3]], "lot"), ([[0, 1]], "lot"), ("12", "list of")):
        refuse_lots(two, match, pairs=pairs)


@pytest.fixture(scope="module")
def client():
    RATE_LIMITER.configure(limit_rpm=100_000)
    try:
        with TestClient(app) as http:
            yield http
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
        TELEMETRY.reset()


SINGLE = {"mode": "application", "application_date": DAY, "lots": [lot(70)]}
PAIR = {"mode": "application", "application_date": DAY, "adjoining_lots": [[1, 2]], "lots": [lot(66, area=1), lot(80, area=1)]}
AFTER = {"mode": "after_order", "order_date": "2026-03-10", "lots_in_order": 2, "owner_date": "2026-05-20", "occupied_since": "2020-01-01",
         "occupation_notice_date": "2026-03-01"}


def test_schema_and_transports(client) -> None:
    schema = TOOLS[0]["inputSchema"]
    assert '"default"' not in json.dumps(schema) and schema["additionalProperties"] is False
    fields = schema["properties"]["lots"]["items"]
    assert fields["additionalProperties"] is False and set(fields["properties"]) - set(fields["required"]) == {"area_sqm_x100", "staircase_set"}
    assert schema["properties"]["lots"]["maxItems"] == 16 and schema["properties"]["adjoining_lots"]["maxItems"] == 120
    assert fields["properties"]["designated_area_plan"]["enum"] == ["none", *PLANS]
    assert all(plan in fields["properties"]["designated_area_plan"]["description"] for plan in PLANS)
    facts = json.loads((ROOT / "facts" / NAME).read_text())
    assert list(facts["designated_area_plans"]) == PLANS
    assert TOOL in execute_tool("hk_rules_manifest", {"pack": "statutes"})["tools"]
    for case in (SINGLE, PAIR, AFTER):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_coverage_and_largest_case() -> None:
    assert apply([lot(70)], day="2027-03-31")["schedule_coverage_complete"] is True
    assert apply([lot(70)], TIER1, day="2027-04-01")["schedule_coverage_complete"] is False
    # After an order, the later of the two dates decides.
    assert order()["schedule_coverage_complete"] is True
    assert order(order_date="2027-03-31")["schedule_coverage_complete"] is True
    assert order(TIER1, order_date="2027-04-01")["schedule_coverage_complete"] is False
    assert order(order_date="2027-01-10", owner_date="2027-03-31")["schedule_coverage_complete"] is True
    assert "time limits" in order(TIER1, order_date="2027-01-10", owner_date="2027-04-01")["schedule_coverage_warning"]
    big = [lot(0, 65, owned_shares=700_000_001 + n, total_shares=10**9 - n, smallest_unit_shares=1, area=1 + n) for n in range(16)]
    big[0]["owned_shares"] = 650_000_000
    everything = [[a, b] for a, b in combinations(range(1, 17), 2)]
    assert apply(big, pairs=everything)["route"] in ("adjoining_lots", None)


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    for base in (SINGLE, AFTER):
        for key in base:
            if key != "owner_date":
                reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
    reject({**AFTER, **SINGLE})
    reject({**SINGLE, **AFTER})
    for bad in ([], "x", {}, [1], [None], [{}], [lot(66, area=1)] * 17):
        reject({**PAIR, "lots": bad})
    assert client.post(f"/v1/eval/{TOOL}", json={**SINGLE, "lots": [lot(70)] * 16}).status_code == 200
    good = {**lot(70), "area_sqm_x100": 1}
    for key in good:
        reject({**SINGLE, "lots": [{**good, key: None}]})
        if key != "area_sqm_x100":
            reject({**SINGLE, "lots": [{k: v for k, v in good.items() if k != key}]})
    reject({**SINGLE, "lots": [{**good, "unknown": 1}]})
    for key, low, high in (
        ("owned_shares", 0, 10**9), ("total_shares", 1, 10**9), ("common_part_shares", 0, 10**9), ("smallest_unit_shares", 1, 10**9),
        ("area_sqm_x100", 1, 10**10), ("staircase_set", 1, 16),
    ):
        for bad in (True, low - 1, 1.0, "1", high + 1):
            reject({**SINGLE, "lots": [{**good, key: bad}]})
    for key, bad in (("every_building_has_permit", 1), ("every_building_has_permit", "true"), ("designated_area_plan", "Mong Kok"),
                     ("designated_area_plan", "S/K3/37"), ("industrial_building", "other"), ("occupation_permit_dates", "1961-06-01"),
                     ("occupation_permit_dates", ["1961-06-01"] * 21), ("occupation_permit_dates", [None])):
        reject({**SINGLE, "lots": [{**good, key: bad}]})
    ok = {**SINGLE, "lots": [{**good, "occupation_permit_dates": ["1961-06-01"] * 20}]}
    assert client.post(f"/v1/eval/{TOOL}", json=ok).status_code == 200
    for bad in ("2026-02-30", "2026-6-01", " 2026-06-01", 20260601, None, "2091-01-01"):
        reject({**SINGLE, "application_date": bad})
        reject({**SINGLE, "lots": [{**good, "occupation_permit_dates": [bad]}]})
        for key in ("order_date", "owner_date", "occupied_since", "occupation_notice_date"):
            reject({**AFTER, key: bad})
    for bad in (True, 0, 1.0, "1", 1001):
        reject({**AFTER, "lots_in_order": bad})
    for bad in ({}, "x", [[1, 2]] * 121, [[1, True]], [[1, "2"]], [[1, 2.0]], [[1, None]]):
        reject({**PAIR, "adjoining_lots": bad})
