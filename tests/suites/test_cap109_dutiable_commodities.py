"""Cap. 109 ss. 26A, 34A, 47A and Schs. 1 and 3, and Cap. 109G. Customs' own examples and hand-worked figures."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
from fractions import Fraction
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap109_dutiable_commodities import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_customs_duty_eval"
NAME = "cap109_dutiable_commodities"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
DAY = "2026-06-01"
VISITOR = dict(mode="passenger", duty_date=DAY, age_years=18, holds_hkid=False)
RESIDENT = dict(VISITOR, holds_hkid=True, hours_outside_hong_kong=24)


def receipt(tier: str = TIER3, **args) -> dict:
    r = execute_tool(TOOL, {"duty_date": DAY, **args})
    assert r["ok"] is True and r["mode"] == args["mode"]
    assert r["verification_tier"] == tier, r["notes"]
    if tier == TIER3:
        assert r["lean_theorems"], f"Expected non-empty lean_theorems for Tier 3 {args}"
    else:
        assert r["lean_theorems"] == [], f"Expected empty lean_theorems on Tier 1 step-down for {args}"
    return r


def bottle(volume_ml: int, value_cents: int, strength_bps: int = 4000, **more) -> dict:
    return dict(volume_ml=volume_ml, value_cents=value_cents, strength_bps=strength_bps, **more)


def liquor(*items: dict, tier: str = TIER3, **more) -> dict:
    return receipt(tier, mode="liquor", liquor_items=list(items), **more)


def half_up(x: Fraction) -> int:
    return math.floor(x + Fraction(1, 2))


def schedule_duty(volume_ml: int, value_cents: int) -> Fraction:
    """Paras. 1A to 1C as written, in dollars and litres, returned in cents."""
    def tiers(x: Fraction) -> Fraction:
        return min(x, Fraction(200)) + max(x - 200, Fraction(0)) / 10

    value, litres = Fraction(value_cents, 100), Fraction(volume_ml, 1000)
    return 100 * (tiers(value) if litres <= 1 else tiers(value / litres) * litres)


def test_pin_and_clean_room_vectors() -> None:
    data = (ROOT / f"facts/{NAME}.json").read_bytes()
    pin = json.loads((ROOT / f"facts/pins/{NAME}.json").read_text())
    assert pin["upstream_url"] == json.loads(data)["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap109"
    assert pin["sha256"] == hashlib.sha256(data).hexdigest() and pin["bytes"] == len(data)
    vectors = json.loads((ROOT / f"vectors/suites/{NAME}.json").read_text())["vectors"]
    assert len(vectors) >= 3
    for vector in vectors:
        r = execute_tool(TOOL, vector["input"])
        assert r["fact_provenance"] == [pin]
        assert {k: r[k] for k in vector["expect"]} == vector["expect"], vector["id"]


# Customs' two web examples, and the barrel in footnote 3 of the October 2024 LegCo brief.
@pytest.mark.parametrize("volume_ml,value_cents,duty", [
    (700, 30_600, 21_060), (1_500, 225_000, 49_500), (50_000, 500_000, 500_000),
])
def test_government_liquor_examples(volume_ml, value_cents, duty) -> None:
    assert liquor(bottle(volume_ml, value_cents))["duty_cents"] == duty


def test_liquor_formula_against_the_schedule_wording() -> None:
    volumes = (1, 50, 700, 999, 1_000, 1_001, 1_500, 3_000, 50_000)
    values = (0, 1, 5, 19_999, 20_000, 20_001, 20_005, 20_020, 30_000, 60_000, 999_995, 10_000_000)
    for volume, value in itertools.product(volumes, values):
        r = liquor(bottle(volume, value, quantity=3))
        assert r["items"][0]["duty_each_cents"] == half_up(schedule_duty(volume, value)), (volume, value)
        assert r["duty_cents"] == 3 * r["items"][0]["duty_each_cents"]


def test_one_litre_boundary_changes_the_method_not_the_duty() -> None:
    for volume, basis in ((999, "two_tier_by_bottle"), (1_000, "two_tier_by_bottle"),
                          (1_001, "two_tier_by_value_per_litre")):
        assert liquor(bottle(volume, 50_000))["items"][0]["basis"] == basis
    assert liquor(bottle(1_000, 50_000))["duty_cents"] == 23_000
    # P = 500 / 1.001, D = 200 + (P - 200) / 10, A = D x 1.001 = 50 + 180.18
    assert liquor(bottle(1_001, 50_000))["duty_cents"] == 23_018


def test_a_pack_sold_as_one_item_counts_as_one_bottle() -> None:
    # Two 0.7 L bottles worth HK$300 each: 2 x (200 + 10) apart. As a pack: 1.4 L, 180 x 1.4 + 60 = 312.
    assert liquor(bottle(700, 30_000, quantity=2))["duty_cents"] == 42_000
    assert liquor(bottle(1_400, 60_000))["duty_cents"] == 31_200


def test_strength_boundary() -> None:
    for strength, duty in ((2_999, 0), (3_000, 0), (3_001, 21_000), (10_000, 21_000)):
        r = liquor(bottle(700, 30_000, strength))
        assert r["duty_cents"] == duty
        assert (r["items"][0]["basis"] == "zero_rated") is (duty == 0)


@pytest.mark.parametrize("day,early,duty", [
    ("2014-02-27", None, 225_000), ("2024-10-15", None, 225_000), ("2024-10-16", True, 225_000),
    ("2024-10-16", False, 49_500), ("2024-10-17", None, 49_500), ("2024-10-17", True, 49_500),
])
def test_two_tier_liquor_duty_starts_at_11_am(day, early, duty) -> None:
    more = {} if early is None else {"before_11am": early}
    assert liquor(bottle(1_500, 225_000), duty_date=day, **more)["duty_cents"] == duty


def test_liquor_without_a_value() -> None:
    r = liquor({"volume_ml": 700, "strength_bps": 4_000}, tier=TIER1)
    assert r["duty_cents"] == 11_200 and any("HK$160 a litre" in n for n in r["notes"])
    assert liquor({"volume_ml": 11_999, "strength_bps": 4_000}, tier=TIER1)["duty_cents"] == 191_984
    for item in ({"volume_ml": 12_000, "strength_bps": 4_000}, {"volume_ml": 6_000, "strength_bps": 4_000, "quantity": 2}):
        with pytest.raises(ValueError, match="less than 12 litres"):
            liquor(item)
    # Zero-rated liquor and bottles with a value do not count towards the 12 litres.
    assert liquor({"volume_ml": 20_000, "strength_bps": 3_000}, bottle(20_000, 100),
                  {"volume_ml": 1_000, "strength_bps": 4_000}, tier=TIER1)["duty_cents"] == 16_100


@pytest.mark.parametrize("day,early,rates", [
    ("2014-02-27", None, (190_600, 245_500, 46_800, 230_900)),
    ("2023-02-21", None, (190_600, 245_500, 46_800, 230_900)),
    ("2023-02-22", True, (190_600, 245_500, 46_800, 230_900)),
    ("2023-02-22", False, (250_600, 322_800, 61_500, 303_600)),
    ("2024-02-27", None, (250_600, 322_800, 61_500, 303_600)),
    ("2024-02-28", True, (250_600, 322_800, 61_500, 303_600)),
    ("2024-02-28", False, (330_600, 425_800, 81_100, 400_500)),
    (DAY, None, (330_600, 425_800, 81_100, 400_500)),
])
def test_tobacco_rates(day, early, rates) -> None:
    more = {} if early is None else {"before_11am": early}
    r = receipt(mode="tobacco", duty_date=day, cigarettes=1_000, cigars_mg=10**6, chinese_prepared_tobacco_mg=10**6,
                other_tobacco_mg=10**6, **more)
    assert tuple(r["duty_by_goods_cents"].values()) == rates
    assert r["duty_cents"] == sum(rates)


def test_change_days_need_the_time_only_for_the_goods_affected() -> None:
    for day in ("2023-02-22", "2024-02-28"):
        with pytest.raises(ValueError, match="before_11am is required"):
            receipt(mode="tobacco", duty_date=day, cigarettes=1)
        assert liquor(bottle(700, 30_000), duty_date=day)["duty_cents"] == 30_000
    with pytest.raises(ValueError, match="before_11am is required"):
        liquor(bottle(700, 30_000), duty_date="2024-10-16")
    assert receipt(mode="tobacco", duty_date="2024-10-16", cigarettes=1_000)["duty_cents"] == 330_600


def test_cigarettes_longer_than_90_mm() -> None:
    for tenths, sticks in ((1, 1), (899, 1), (900, 1), (901, 2), (1_800, 2), (1_801, 3), (2_700, 3)):
        r = receipt(mode="tobacco", cigarettes=1_000, cigarette_length_tenths_mm=tenths)
        assert (r["sticks_charged_per_cigarette"], r["duty_cents"]) == (sticks, 330_600 * sticks)
    assert receipt(mode="tobacco", cigarettes=20)["duty_cents"] == 6_612


def test_oil_and_methyl_alcohol() -> None:
    rates = dict(aircraft_spirit=651, leaded_petrol=682, unleaded_petrol=606, light_diesel=289,
                 ultra_low_sulphur_diesel=289, euro_v_diesel=0)
    for oil, rate in rates.items():
        assert receipt(mode="oil", oil_type=oil, volume_ml=10_000)["duty_cents"] == 10 * rate
    for strength, duty in ((0, 84_000), (2_999, 84_000), (3_000, 84_000), (3_100, 86_810), (10_000, 280_700)):
        r = receipt(mode="methyl_alcohol", volume_ml=100_000, strength_bps=strength)
        assert r["duty_cents"] == duty
    for strength, points in ((3_001, 0), (3_099, 0), (9_985, 69)):
        r = receipt(TIER1, mode="methyl_alcohol", volume_ml=100_000, strength_bps=strength)
        assert (r["full_percent_above_30"], r["duty_cents"]) == (points, 84_000 + 2_810 * points)


def test_cigarette_allowance_is_19_sticks_whatever_their_length() -> None:
    for count, excess, duty in ((18, {}, 0), (19, {}, 0), (20, {"cigarettes": 1}, 331), (39, {"cigarettes": 20}, 6_612)):
        r = receipt(**VISITOR, cigarettes=count)
        assert (r["tobacco_excess"], r["duty_lowest_cents"], r["must_declare"]) == (excess, duty, bool(excess))
    r = receipt(**VISITOR, cigarettes=20, cigarette_length_tenths_mm=1_000)
    assert r["tobacco_excess"] == {"cigarettes": 1} and r["duty_lowest_cents"] == 661


def test_24_hours_matter_only_to_identity_card_holders_and_only_for_liquor() -> None:
    goods = dict(cigarettes=19, liquor_items=[bottle(1_000, 50_000)])
    for hours, duty in ((0, 23_000), (23, 23_000), (24, 0), (25, 0)):
        r = receipt(**{**RESIDENT, "hours_outside_hong_kong": hours}, **goods)
        assert r["liquor_refused_under_24_hours"] is (hours < 24)
        assert any("covers liquor only" in n for n in r["notes"]) is (hours < 24)
        assert (r["liquor_duty_lowest_cents"], r["liquor_duty_highest_cents"]) == (duty, duty)
        assert r["tobacco_duty_highest_cents"] == 0 and r["tobacco_allowance"] is True and r["tobacco_exempt_kind"] == "cigarettes"
    assert receipt(**VISITOR, hours_outside_hong_kong=1, **goods)["duty_highest_cents"] == 0


def test_people_without_any_allowance() -> None:
    goods = dict(cigarettes=19, liquor_items=[bottle(1_000, 50_000)])
    full = 23_000 + 6_281
    for change, reason in ((dict(age_years=17), "under_18"), (dict(cross_boundary_driver=True), "cross_boundary_driver"),
                           (dict(not_for_own_use=True), "not_for_own_use")):
        r = receipt(**{**VISITOR, **change}, **goods)
        assert r["no_allowance_reasons"] == [reason] and r["tobacco_exempt_kind"] is None
        assert r["liquor_allowance_ml"] == 0 and r["tobacco_allowance"] is False
        assert r["duty_lowest_cents"] == r["duty_highest_cents"] == full
        assert any("Goods for trade" in n for n in r["notes"]) is (reason == "not_for_own_use")
        assert not any("Assumes" in n for n in r["notes"])
    assert receipt(**VISITOR, **goods)["duty_highest_cents"] == 0


def test_cigar_allowance() -> None:
    # One cigar of any weight, or 25 g in total.
    assert receipt(**VISITOR, cigars_mg=40_000, heaviest_cigar_mg=40_000)["must_declare"] is False
    assert receipt(**VISITOR, cigars_mg=25_000)["must_declare"] is False
    r = receipt(**VISITOR, cigars_mg=50_000, heaviest_cigar_mg=40_000)
    assert r["tobacco_excess"] == {"cigars_mg": 10_000} and r["tobacco_duty_lowest_cents"] == 4_258
    r = receipt(TIER1, **VISITOR, cigars_mg=60_000, heaviest_cigar_mg=20_000)
    assert r["tobacco_excess"] == {"cigars_mg": 35_000} and any("Chinese text" in n for n in r["notes"])
    # Three 20 g cigars: 35 g are dutiable in the English text and two whole cigars in the Chinese text.
    assert (r["tobacco_duty_lowest_cents"], r["tobacco_duty_highest_cents"]) == (14_903, 17_032)
    assert (r["duty_lowest_cents"], r["duty_highest_cents"]) == (14_903, 17_032)
    assert r["undeclared_penalty_highest_cents"] == 5 * 17_032 + 500_000
    # A whole 25 g cigar is exempt in both texts.
    assert receipt(**VISITOR, cigars_mg=60_000, heaviest_cigar_mg=25_000)["tobacco_excess"] == {"cigars_mg": 35_000}
    with pytest.raises(ValueError, match="heaviest_cigar_mg is required"):
        receipt(**VISITOR, cigars_mg=25_001)
    # The 24-hour rule does not affect tobacco, so the weight is still needed.
    with pytest.raises(ValueError, match="heaviest_cigar_mg is required"):
        receipt(**dict(RESIDENT, hours_outside_hong_kong=1), cigars_mg=25_001)


def test_cigar_weight_is_not_needed_without_an_allowance() -> None:
    for change in (dict(age_years=17), dict(cross_boundary_driver=True), dict(not_for_own_use=True)):
        case = {**VISITOR, **change, "cigars_mg": 50_000}
        r = receipt(**case)
        assert r["tobacco_excess"] == {"cigars_mg": 50_000}
        assert r["duty_lowest_cents"] == r["duty_highest_cents"] == 21_290
        assert receipt(**case, heaviest_cigar_mg=40_000) == r
        # A weight that is given is still checked.
        for bad in (0, -1, 50_001, 1.5, True, "40000"):
            with pytest.raises(ValueError):
                receipt(**case, heaviest_cigar_mg=bad)


def best_whole_cigars(weights: list[int]) -> int:
    """Most weight exempt on the Chinese text: one cigar, or several that together weigh 25 g or less."""
    groups = (sum(c) for n in range(2, len(weights) + 1) for c in itertools.combinations(weights, n))
    return max([max(weights), *(g for g in groups if g <= 25_000)])


@pytest.mark.parametrize("weights", [
    [15_000, 15_000], [5_000] * 6, [12_500, 12_500, 1], [24_000, 2_000], [24_999, 2], [9_000, 9_000, 9_000], [40_000, 3_000],
    [13_000, 12_000, 11_000, 10_000], [1_000] * 8 + [18_000],
])
def test_highest_cigar_duty_covers_the_chinese_text(weights) -> None:
    r = execute_tool(TOOL, {**VISITOR, "cigars_mg": sum(weights), "heaviest_cigar_mg": max(weights)})
    due = half_up(Fraction((sum(weights) - best_whole_cigars(weights)) * 425_800, 10**6))
    assert r["tobacco_duty_lowest_cents"] <= due <= r["tobacco_duty_highest_cents"]
    if weights == [5_000] * 6:  # At least 20 g is exempt, because a further 5 g cigar would still fit under 25 g.
        assert r["tobacco_duty_highest_cents"] == 4_258


def test_only_one_kind_of_tobacco_is_exempt() -> None:
    # 19 cigarettes save HK$62.81, 25 g of rolling tobacco HK$100.13, 25 g of cigars HK$106.45.
    r = receipt(**VISITOR, cigarettes=19, other_tobacco_mg=25_000)
    assert r["tobacco_exempt_kind"] == "other_manufactured_tobacco"
    assert r["tobacco_excess"] == {"cigarettes": 19} and r["tobacco_duty_lowest_cents"] == 6_281
    assert any("Only one kind of tobacco" in n for n in r["notes"])
    r = receipt(**VISITOR, cigarettes=19, other_tobacco_mg=25_000, cigars_mg=25_000)
    assert r["tobacco_exempt_kind"] == "cigars" and r["tobacco_duty_lowest_cents"] == 6_281 + 10_013
    r = receipt(**VISITOR, cigarettes=19, chinese_prepared_tobacco_mg=25_000)
    assert r["tobacco_exempt_kind"] == "cigarettes" and r["tobacco_duty_lowest_cents"] == 2_028
    # The 25 g is shared, dearer tobacco first.
    r = receipt(**VISITOR, other_tobacco_mg=20_000, chinese_prepared_tobacco_mg=20_000)
    assert r["tobacco_excess"] == {"chinese_prepared_tobacco_mg": 15_000}


def test_liquor_over_one_litre_gives_a_range() -> None:
    r = receipt(TIER1, **VISITOR, liquor_items=[bottle(700, 30_000), bottle(700, 100_000)])
    # HK$210 and HK$280 of duty. 0.4 L is charged from the cheaper bottle at least and the dearer one at most.
    assert (r["liquor_excess_ml"], r["duty_lowest_cents"], r["duty_highest_cents"]) == (400, 12_000, 16_000)
    r = receipt(TIER1, **VISITOR, liquor_items=[bottle(1_000, 50_000, quantity=3)])
    assert r["duty_lowest_cents"] == r["duty_highest_cents"] == 46_000
    r = receipt(TIER1, **VISITOR, liquor_items=[bottle(1_500, 225_000)])
    assert r["duty_lowest_cents"] == r["duty_highest_cents"] == 16_500
    # Weaker drinks carry no duty and do not use up the litre.
    r = receipt(**VISITOR, liquor_items=[bottle(5_000, 90_000, 1_300), bottle(1_000, 50_000)])
    assert r["liquor_excess_ml"] == 0 and r["must_declare"] is False
    for volume, excess, tier in ((999, 0, TIER3), (1_000, 0, TIER3), (1_001, 1, TIER1)):
        assert receipt(tier, **VISITOR, liquor_items=[bottle(volume, 50_000)])["liquor_excess_ml"] == excess


def test_liquor_range_covers_every_way_to_use_the_litre() -> None:
    stock = [(350, 100_000), (700, 60_000), (750, 21_000), (1_750, 300_000)]
    r = receipt(TIER1, **VISITOR, liquor_items=[bottle(v, c) for v, c in stock])
    rates = [Fraction(half_up(schedule_duty(v, c)), v) for v, c in stock]
    totals = []
    for first in itertools.permutations(range(4)):
        left, duty = 1_000, Fraction(0)
        for i in first:
            used = min(left, stock[i][0])
            left -= used
            duty += rates[i] * (stock[i][0] - used)
        totals.append(duty)
    assert (r["duty_lowest_cents"], r["duty_highest_cents"]) == (half_up(min(totals)), half_up(max(totals)))


def test_undeclared_goods() -> None:
    # Customs' example of 2024-02-29: 200 cigarettes over the limit, HK$5,306.
    r = receipt(**{**VISITOR, "duty_date": "2024-02-29"}, cigarettes=219)
    assert r["undeclared_penalty_lowest_cents"] == r["undeclared_penalty_highest_cents"] == 530_600
    for day, fixed in (("2025-09-18", 200_000), ("2025-09-19", 500_000)):
        r = receipt(**{**VISITOR, "duty_date": day}, cigarettes=219)
        assert r["undeclared_penalty_lowest_cents"] == 5 * 66_120 + fixed
    r = receipt(**VISITOR, cigarettes=19)
    assert r["undeclared_penalty_lowest_cents"] == r["undeclared_penalty_highest_cents"] == 0
    assert not any("Red Channel" in n for n in r["notes"])


def test_no_penalty_is_shown_over_the_10_000_dollar_limit() -> None:
    # HK$3.306 a stick: 3,024 sticks over the limit carry HK$9,997.34 and 3,025 carry HK$10,000.65.
    for count, duty, penalty in ((3_043, 999_734, 5 * 999_734 + 500_000), (3_044, 1_000_065, None)):
        r = receipt(**VISITOR, cigarettes=count)
        assert r["duty_lowest_cents"] == duty
        assert r["undeclared_penalty_lowest_cents"] == r["undeclared_penalty_highest_cents"] == penalty
        assert any("accept the penalty shown" in n for n in r["notes"]) is (penalty is not None)
        assert any("No penalty is shown" in n for n in r["notes"]) is (penalty is None)
    # The litre may come from either bottle: HK$140 or HK$20,180 of duty.
    r = receipt(TIER1, **VISITOR, liquor_items=[bottle(700, 20_000_000), bottle(1_000, 20_000)])
    assert (r["duty_lowest_cents"], r["duty_highest_cents"]) == (14_000, 2_018_000)
    assert (r["undeclared_penalty_lowest_cents"], r["undeclared_penalty_highest_cents"]) == (570_000, None)
    assert any("accept the penalty shown" in n for n in r["notes"]) and any("No penalty is shown" in n for n in r["notes"])


def test_the_penalty_limit_goes_by_the_duty_and_not_the_value() -> None:
    # Audit Report No. 65 ch. 7 para. 3.6(a)(i): no penalty if the duty payable is over HK$10,000.
    driver = dict(VISITOR, cross_boundary_driver=True)
    for value, penalty in ((9_820_000, 5_500_000), (9_820_010, None)):
        r = receipt(**driver, liquor_items=[bottle(1_000, value)])
        assert r["duty_lowest_cents"] == 1_000_000 + (penalty is None)
        assert r["undeclared_penalty_lowest_cents"] == r["undeclared_penalty_highest_cents"] == penalty
    # The limit is explained whenever goods are over the allowance, whatever they are.
    for goods in (dict(cigarettes=20), dict(cigarettes=5_000), dict(liquor_items=[bottle(1_000, 900_000, quantity=2)])):
        r = execute_tool(TOOL, {**VISITOR, **goods})
        assert any("use the duty payable" in n for n in r["notes"])


def test_penalty_range_and_unknown_value() -> None:
    r = receipt(TIER1, **VISITOR, liquor_items=[bottle(700, 30_000), bottle(700, 100_000)])
    assert (r["undeclared_penalty_lowest_cents"], r["undeclared_penalty_highest_cents"]) == (560_000, 580_000)
    assert any("part-exempt bottle in full" in n for n in r["notes"])
    assert any("do not add the duty to the penalty" in n for n in r["notes"])
    r = receipt(TIER1, **dict(VISITOR, age_years=17), liquor_items=[{"volume_ml": 700, "strength_bps": 4_000}])
    assert r["duty_lowest_cents"] == r["duty_highest_cents"] == 11_200


def test_receipt_states_what_it_assumed() -> None:
    def assumed(**more) -> list[str]:
        return [n for n in receipt(**VISITOR, cigarettes=19, **more)["notes"] if n.startswith("Assumes")]

    assert "did not drive" in assumed()[0] and "own use" in assumed()[0]
    assert "own use" not in assumed(not_for_own_use=False)[0]
    assert "drive" not in assumed(cross_boundary_driver=False)[0]
    assert assumed(cross_boundary_driver=False, not_for_own_use=False) == []


def test_dates_covered() -> None:
    with pytest.raises(ValueError, match="covered from 2014-02-27"):
        receipt(mode="tobacco", duty_date="2014-02-26", cigarettes=1)
    assert receipt(mode="tobacco", duty_date="2027-01-31", cigarettes=1)["schedule_coverage_complete"] is True
    # The 2027-28 Budget may change the rates at 11 a.m. on Budget day.
    assert receipt(TIER1, mode="tobacco", duty_date="2027-02-01", cigarettes=1)["schedule_coverage_complete"] is False


BAD = [
    {}, {"mode": "wine"}, {"mode": "tobacco"}, {"mode": "tobacco", "duty_date": DAY},
    {"mode": "tobacco", "duty_date": "20260601", "cigarettes": 1},
    {"mode": "tobacco", "duty_date": DAY, "cigarettes": 1.5},
    {"mode": "tobacco", "duty_date": DAY, "cigarettes": True},
    {"mode": "tobacco", "duty_date": DAY, "cigarettes": -1},
    {"mode": "tobacco", "duty_date": DAY, "cigarettes": None},
    {"mode": "tobacco", "duty_date": DAY, "cigarettes": 1, "before_11am": "no"},
    {"mode": "tobacco", "duty_date": DAY, "cigars_mg": 1, "cigarette_length_tenths_mm": 900},
    {"mode": "tobacco", "duty_date": DAY, "cigarettes": 1, "cigarette_length_tenths_mm": 0},
    {"mode": "tobacco", "duty_date": DAY, "cigarettes": 1, "age_years": 30},
    {"mode": "liquor", "duty_date": DAY}, {"mode": "liquor", "duty_date": DAY, "liquor_items": []},
    {"mode": "liquor", "duty_date": DAY, "liquor_items": [bottle(1, 1)] * 51},
    {"mode": "liquor", "duty_date": DAY, "liquor_items": ["whisky"]},
    {"mode": "liquor", "duty_date": DAY, "liquor_items": [{"volume_ml": 700}]},
    {"mode": "liquor", "duty_date": DAY, "liquor_items": [bottle(0, 1)]},
    {"mode": "liquor", "duty_date": DAY, "liquor_items": [bottle(700, 1, 10_001)]},
    {"mode": "liquor", "duty_date": DAY, "liquor_items": [bottle(700, None)]},
    {"mode": "liquor", "duty_date": DAY, "liquor_items": [bottle(700, 1, name="gin")]},
    {"mode": "liquor", "duty_date": DAY, "liquor_items": [bottle(700, 1, quantity=0)]},
    {"mode": "oil", "duty_date": DAY, "volume_ml": 1}, {"mode": "oil", "duty_date": DAY, "volume_ml": 1, "oil_type": "kerosene"},
    {"mode": "methyl_alcohol", "duty_date": DAY, "volume_ml": 1},
    dict(VISITOR), {**VISITOR, "holds_hkid": True, "cigarettes": 1}, {**VISITOR, "holds_hkid": "yes", "cigarettes": 1},
    {**VISITOR, "cigarettes": 1, "heaviest_cigar_mg": 1}, {**VISITOR, "cigars_mg": 1, "heaviest_cigar_mg": 2},
    {**VISITOR, "cigars_mg": 30_000, "heaviest_cigar_mg": 0},
    {**VISITOR, "age_years": 17, "cigars_mg": 30_000, "heaviest_cigar_mg": 30_001},
    {k: v for k, v in VISITOR.items() if k != "age_years"} | {"cigarettes": 1},
]


@pytest.mark.parametrize("body", BAD)
def test_bad_input_is_422(body) -> None:
    RATE_LIMITER.configure(limit_rpm=10_000)
    try:
        assert TestClient(app).post(f"/v1/eval/{TOOL}", json=body).status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_schema_declares_no_defaults_and_bounds_every_list() -> None:
    schema = TOOLS[0]["inputSchema"]
    assert schema["additionalProperties"] is False and '"default"' not in json.dumps(schema)
    assert schema["properties"]["liquor_items"]["maxItems"] == 50
    assert schema["properties"]["liquor_items"]["items"]["additionalProperties"] is False
