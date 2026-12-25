"""Provisional tax and late tax (Cap. 112). Expected results come from the text of the Ordinance and the IRD's published examples, with a
calendar and a day-by-day ledger written out here rather than read from the rule or the fact files."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap112_provisional_surcharge import GROUNDS, STATUTORY_CUTOFFS, TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_provisional_tax_holdover_eval"
NAME = "cap112_provisional_surcharge.json"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
# General holidays gazetted for 2026 and early 2027, other than Sundays.
HOLIDAYS = {"2026-01-01", "2026-02-17", "2026-02-18", "2026-02-19", "2026-04-03", "2026-04-04", "2026-04-06", "2026-04-07", "2026-05-01",
            "2026-05-25", "2026-06-19", "2026-07-01", "2026-09-26", "2026-10-01", "2026-10-19", "2026-12-25", "2026-12-26", "2027-01-01"}

HOLD = dict(mode="holdover", tax_type="salaries", ground="reduced_income", notice_date="2026-08-05", due_date="2027-01-04",
            current_year_cents=33_000_000, prior_year_cents=38_600_000)
FACTS_ONLY = {k: v for k, v in HOLD.items() if not k.endswith("_cents")}
LATE = dict(mode="surcharge", due_date="2026-01-05", amount_due_cents=10_000_000, as_of_date="2026-07-06")
TWO = {**LATE, "amount_due_cents": 7_500_000, "second_due_date": "2026-04-08", "second_amount_cents": 2_500_000}
EXTRA = dict(mode="additional_tax", breach="incorrect_return_or_information", undercharged_tax_cents=5_000_000)
CASES = (HOLD, LATE, EXTRA)


def run(base: dict, tier: str = TIER3, **changes) -> dict:
    case = {**base, **changes}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
    if tier == TIER3:
        assert r["lean_theorems"], (case, r)
        assert r["lean_theorem_kinds"], (case, r)
        assert set(r["lean_theorem_kinds"]) == set(r["lean_theorems"]), (case, r)
    else:
        assert r["lean_theorems"] == [], (case, r)
        assert not r.get("lean_theorem_kinds"), (case, r)
    return r


def refuse(base: dict, match: str, drop: str | None = None, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if k != drop})


def shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def next_open(day: str, warned: tuple[str, ...] = ()) -> str:
    while date.fromisoformat(day).strftime("%a") == "Sun" or day in HOLIDAYS or day in warned:
        day = shift(day, 1)
    return day


def pay(*rows: tuple[str, int]) -> list[dict]:
    return [{"date": day, "amount_cents": cents} for day, cents in rows]


def post(case: dict):
    RATE_LIMITER.configure(limit_rpm=100_000)
    try:
        with TestClient(app) as client:
            return client.post(f"/v1/eval/{TOOL}", json=case)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
        TELEMETRY.reset()


def last_days(r: dict) -> list[str]:
    return [row["last_day_to_apply"] for row in r["instalments"]]


def said(r: dict, text: str) -> bool:
    return any(text in note for note in r["notes"])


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


# --- Holding over: time ----------------------------------------------------------------------------


def test_the_irds_two_dated_examples() -> None:
    # IRD FAQ on holdover, answers 7 and 8.
    assert last_days(run(HOLD, second_due_date="2027-04-01")) == ["2026-12-07", "2027-03-04"]
    r = run(HOLD, notice_date="2027-01-04", due_date="2027-02-15")
    assert (last_days(r), r["limit_from_notice_date"]) == (["2027-01-18"], "2027-01-18")


def test_last_day_for_every_notice_of_2026() -> None:
    for i in range(330):
        notice = shift("2026-01-05", i)
        fourteenth = next_open(shift(notice, 14))
        for gap in (0, 27, 28, 41, 42, 43, 44, 45, 46, 47, 60):
            due = shift(notice, gap)
            r = run(HOLD, notice_date=notice, due_date=due)
            assert r["limit_from_notice_date"] == fourteenth
            assert r["instalments"][0]["limit_from_due_date"] == shift(due, -28)
            assert last_days(r) == [max(shift(due, -28), fourteenth)], (notice, due)
            assert said(r, "The 14th day") == (fourteenth != shift(notice, 14))
            assert said(r, "counted back") == (last_days(r)[0] == shift(due, -28) != next_open(shift(due, -28)))


def test_a_late_notice_moves_both_instalments() -> None:
    # Day 14 is Christmas Day, so the 14 days run to Monday 28 December. Both 28-day limits are earlier.
    r = run(HOLD, notice_date="2026-12-11", due_date="2026-12-11", second_due_date="2027-01-04")
    assert last_days(r) == ["2026-12-28", "2026-12-28"]
    assert last_days(run(HOLD, notice_date="2026-12-11", due_date="2027-01-04", second_due_date="2027-01-26")) == ["2026-12-28", "2026-12-29"]


def test_weather_is_asked_about_only_when_it_can_matter() -> None:
    assert "severe_weather_note" not in run(HOLD)
    for gap, asked in ((42, True), (49, True), (50, False)):  # Notice of Monday 2 November 2026: day 14 is Monday 16 November.
        r = run(HOLD, notice_date="2026-11-02", due_date=shift("2026-11-02", gap))
        assert ("2026-11-16" in r.get("severe_weather_note", "")) == asked


def test_in_time_at_the_edges() -> None:
    for applied, first, second in (("2026-12-06", True, True), ("2026-12-07", True, True), ("2026-12-08", False, True),
                                   ("2027-03-04", False, True), ("2027-03-05", False, False)):
        r = run(HOLD, second_due_date="2027-04-01", application_date=applied)
        assert [row["in_time"] for row in r["instalments"]] == [first, second]
        assert said(r, "no power to extend") == (not first or not second)
    r = run(HOLD)
    assert r["instalments"][0]["in_time"] is None and not said(r, "no power to extend")


def test_a_saturday_and_a_severe_weather_day() -> None:
    # Notice of Friday 11 September 2026: day 14 is Friday 25 September. The 26th is a holiday and the 27th a Sunday.
    case = dict(notice_date="2026-09-11", due_date="2026-10-02")
    assert last_days(run(HOLD, **case)) == ["2026-09-25"]
    r = run(HOLD, **case, severe_weather_dates=["2026-09-25"])
    assert last_days(r) == ["2026-09-28"] and "severe_weather_note" not in r
    assert "severe_weather_note" in run(HOLD, **case)
    # Day 14 is Saturday 24 October 2026, which is an ordinary day.
    assert last_days(run(HOLD, notice_date="2026-10-10", due_date="2026-10-30")) == ["2026-10-24"]
    # A warning on the day counted back from the due date does not move it.
    r = run(HOLD, severe_weather_dates=["2026-12-07"])
    assert last_days(r) == ["2026-12-07"] and said(r, "counted back")
    r = run(HOLD, severe_weather_dates=["2026-12-07"], second_due_date="2027-04-01")
    assert last_days(r) == ["2026-12-07", "2027-03-04"] and said(r, "counted back")


def test_only_two_grounds_allow_more_time() -> None:
    for ground, sections in GROUNDS.items():
        for tax in sections:
            figures = ground == "reduced_income" or (ground == "ceased" and tax != "salaries")
            r = run(HOLD if figures else FACTS_ONLY, tax_type=tax, ground=ground, application_date="2026-12-08")
            assert r["time_may_be_extended"] == (ground == "higher_deductions")
            assert said(r, "may extend the time") == (ground == "higher_deductions")
            assert ("objection is decided" in r["effect_note"]) == (ground == "objection")
            assert said(r, "no 90% test") == (ground in ("new_allowance", "higher_deductions"))
            assert said(r, "ground_met is null") == (r["ground_met"] is None) == (not figures)


# --- Holding over: grounds -------------------------------------------------------------------------


@pytest.mark.parametrize(("current", "prior", "met"), [
    # IRD FAQ, answers 2, 5 and 6: whole dollars.
    (475_000, 518_000, False), (330_000, 386_000, True), (190_000, 256_000, True),
    (445_000, 517_800, True), (470_000, 518_000, False), (325_000, 386_000, True),
    # GovHK: assessable value of HK$300,000 must fall below HK$270,000.
    (270_000, 300_000, False), (269_999, 300_000, True),
])
def test_published_examples_of_the_90_percent_test(current: int, prior: int, met: bool) -> None:
    for tax in ("salaries", "profits", "property"):
        r = run(HOLD, tax_type=tax, current_year_cents=current * 100, prior_year_cents=prior * 100)
        assert r["ground_met"] is met


def test_90_percent_to_the_cent() -> None:
    for prior in (*range(1, 60), 38_600_000, 38_600_001, 38_600_007, 10**15 - 3):
        wall = Fraction(9, 10) * prior
        for current in {0, *(max(0, int(wall) + d) for d in (-1, 0, 1, 2))}:
            r = run(HOLD, current_year_cents=current, prior_year_cents=prior)
            limit = r["comparisons"][0]["must_be_below_cents"]
            assert r["ground_met"] == (current < wall) == (current < limit), (current, prior)


@pytest.mark.parametrize(("tax", "section"), [("profits", "63J(1) and (2)(c)"), ("property", "63O(1) and (2)(b)")])
def test_ceasing_needs_a_lower_figure_but_not_ten_percent(tax: str, section: str) -> None:
    for current, met in ((99, True), (100, False), (101, False)):
        r = run(HOLD, tax_type=tax, ground="ceased", current_year_cents=current, prior_year_cents=100)
        assert (r["ground_met"], r["section"]) == (met, section)
        assert r["comparisons"][0]["must_be_below_cents"] == 100 and said(r, "not 10% lower")


def test_ceasing_to_earn_a_salary_needs_no_figures() -> None:
    r = run(FACTS_ONLY, ground="ceased")
    assert (r["section"], r["ground_met"], r["comparisons"], r["figure_compared"]) == ("63E(1) and (2)(c)", None, [], None)
    assert not said(r, "not 10% lower")
    refuse(HOLD, "Omit current_year_cents, prior_year_cents", ground="ceased")


def test_either_base_is_enough() -> None:
    for prior, estimate, met in ((100, 200, True), (200, 100, True), (100, 100, False), (200, 200, True)):
        r = run(HOLD, current_year_cents=100, prior_year_cents=prior, estimated_sum_cents=estimate)
        assert r["ground_met"] is met and said(r, "either comparison") == (prior != estimate)
        assert [row["compared_with"] for row in r["comparisons"]] == ["preceding_year", "estimated_sum"]
    r = run(HOLD, prior_year_cents=1, current_year_cents=1)
    assert said(r, "63CA")
    only_estimate = {k: v for k, v in HOLD.items() if k != "prior_year_cents"}
    assert not said(run(only_estimate, estimated_sum_cents=100), "63CA")
    assert not said(run(HOLD, tax_type="profits"), "63CA")


@pytest.mark.parametrize(("ground", "taxes"), [
    ("reduced_income", {"salaries": "(b)", "profits": "(a)", "property": "(a)"}),
    ("new_allowance", {"salaries": "(a)"}),
    ("higher_deductions", {"salaries": "(ba)-(bh)", "profits": "(ab)"}),
    ("loss_brought_forward", {"profits": "(b)"}),
    ("ceased", {"salaries": "(c)", "profits": "(c)", "property": "(b)"}),
    ("personal_assessment", {"profits": "(d)", "property": "(c)"}),
    ("objection", {"salaries": "(d)", "profits": "(e)", "property": "(d)"}),
])
def test_grounds_by_tax(ground: str, taxes: dict[str, str]) -> None:
    for tax, number in (("salaries", "63E"), ("profits", "63J"), ("property", "63O")):
        figures = ground == "reduced_income" or (ground == "ceased" and tax != "salaries")
        base = HOLD if figures else FACTS_ONLY
        if tax in taxes:
            assert run(base, tax_type=tax, ground=ground)["section"] == f"{number}(1) and (2){taxes[tax]}"
        else:
            refuse(base, "is not a ground", tax_type=tax, ground=ground)


# --- Surcharges ------------------------------------------------------------------------------------


def ledger(case: dict) -> tuple[int, int, int]:
    """Walk through every day: put the tax into default, add 5%, and add 10% to whatever is unpaid once 6 months have passed."""
    dues = {case["due_date"]: case["amount_due_cents"]}
    if "second_due_date" in case:
        dues[case["second_due_date"]] = case["second_amount_cents"]
    owed, called, paid, five, ten = sum(dues.values()), 0, 0, 0, 0
    checks = {day: day for day in dues}
    ends = None
    day = "2025-12-01"
    while day <= case["as_of_date"]:
        got = sum(p["amount_cents"] for p in case.get("payments", []) if p["date"] == day)
        paid, owed = paid + got, owed - got
        if ends and day == shift(ends, 1):  # After the last day of the 6 months. Payments on that day itself came first.
            base = owed + got
            ten = max(0, base) // 10
            owed += ten
        yesterday = shift(day, -1)
        if yesterday in checks and ends is None:
            called += dues[checks[yesterday]]
            before = owed + got
            if paid - got < called:
                five = before // 20
                owed += five
                year, month, dom = (int(x) for x in checks[yesterday].split("-"))
                month += 6
                year, month = year + (month > 12), (month - 1) % 12 + 1
                last = (31, 29 if year % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month - 1]
                ends = f"{year}-{month:02d}-{min(dom, last):02d}"
        day = shift(day, 1)
    return five, ten, max(0, owed)


def test_against_a_day_by_day_ledger() -> None:
    checked = 0
    for base in (LATE, TWO):
        for rows in (
            (), (("2026-01-05", 10_000_000),), (("2026-01-06", 10_000_000),), (("2026-01-05", 7_500_000),), (("2026-01-05", 7_499_999),),
            (("2026-01-05", 7_500_000), ("2026-04-08", 2_500_000)), (("2026-01-05", 7_500_000), ("2026-04-09", 2_500_000)),
            (("2026-01-02", 3_333_333), ("2026-07-05", 4_444_441)), (("2026-01-02", 3_333_333), ("2026-07-06", 4_444_441)),
            (("2026-01-20", 10_000_000), ("2026-03-01", 500_000)), (("2026-01-20", 10_000_000),), (("2026-02-01", 20_000_000),),
        ):
            for as_of in ("2026-01-05", "2026-01-06", "2026-01-07", "2026-04-08", "2026-04-09", "2026-07-05", "2026-07-06", "2026-10-08",
                          "2026-10-09", "2026-12-31"):
                case = {**base, "as_of_date": as_of, "payments": pay(*(row for row in rows if row[0] <= as_of))}
                r = run(case)
                assert (r["first_surcharge_max_cents"], r["further_surcharge_max_cents"], r["balance_max_cents"]) == ledger(case), case
                assert r["total_surcharge_max_cents"] == r["first_surcharge_max_cents"] + r["further_surcharge_max_cents"]
                assert r["total_tax_cents"] == 10_000_000
                checked += 1
    assert checked == 240


def test_ledger_at_month_end() -> None:
    for as_of in ("2026-08-31", "2026-09-01", "2027-02-28", "2027-03-01"):
        case = {**LATE, "due_date": "2026-08-31", "as_of_date": as_of}
        r = run(case)
        assert (r["first_surcharge_max_cents"], r["further_surcharge_max_cents"], r["balance_max_cents"]) == ledger(case), case


def test_ten_percent_covers_the_first_surcharge() -> None:
    r = run(LATE)
    assert (r["first_surcharge_max_cents"], r["further_surcharge_max_cents"], r["balance_max_cents"]) == (500_000, 1_050_000, 11_550_000)
    before = run(LATE, as_of_date="2026-07-05")
    assert (before["further_surcharge_max_cents"], before["further_surcharge_if_still_unpaid_cents"]) == (0, 1_050_000)
    assert r["further_surcharge_if_still_unpaid_cents"] == 0


@pytest.mark.parametrize(("due", "ends"), [
    ("2025-08-29", "2026-02-28"), ("2025-08-30", "2026-02-28"), ("2026-08-31", "2027-02-28"), ("2025-11-14", "2026-05-14"),
    ("2026-04-30", "2026-10-30"), ("2026-01-31", "2026-07-31"),
])
def test_six_calendar_months(due: str, ends: str) -> None:
    for as_of, over in ((ends, False), (shift(ends, 1), True)):
        r = run(LATE, due_date=due, as_of_date=as_of)
        assert (r["six_months_end"], r["further_surcharge_max_cents"] > 0) == (ends, over)
        assert r["status"] == ("in_default_over_6_months" if over else "in_default")


def test_missing_the_first_instalment_brings_the_second_forward() -> None:
    r = run(TWO, as_of_date="2026-01-06", payments=pay(("2026-01-05", 7_499_999)))
    assert (r["tax_in_default_cents"], r["first_surcharge_max_cents"], r["status"]) == (2_500_001, 125_000, "in_default")
    assert said(r, "whole balance is in default") and (r["next_due_date"], r["next_due_cents"]) == (None, 0)
    assert not said(r, "tax itself has been paid")
    r = run(TWO, as_of_date="2026-01-06", payments=pay(("2026-01-05", 7_500_000)))
    assert (r["status"], r["tax_in_default_cents"], r["next_due_date"], r["next_due_cents"]) == ("up_to_date", 0, "2026-04-08", 2_500_000)
    r = run(TWO, as_of_date="2026-04-09", payments=pay(("2026-01-05", 7_500_000)))
    assert (r["in_default_from_due_date"], r["tax_in_default_cents"], r["six_months_end"]) == ("2026-04-08", 2_500_000, "2026-10-08")
    assert not said(r, "whole balance is in default")


def test_statuses() -> None:
    whole = 10_000_000
    assert run(LATE, as_of_date="2026-01-05")["status"] == "up_to_date"
    assert run(LATE, as_of_date="2026-01-05")["next_due_cents"] == whole
    assert run(LATE, payments=pay(("2025-12-01", whole)))["status"] == "paid_in_time"
    r = run(LATE, payments=pay(("2026-01-12", whole)))
    assert (r["status"], r["balance_max_cents"]) == ("paid_late", 550_000) and said(r, "tax itself has been paid")
    r = run(LATE, payments=pay(("2026-01-12", whole + 500_000)))
    assert (r["status"], r["balance_max_cents"], r["overpaid_cents"]) == ("paid_late", 0, 0) and not said(r, "tax itself has been paid")
    assert run(LATE, payments=pay(("2026-01-12", whole + 500_007)))["overpaid_cents"] == 7
    assert run(LATE, payments=pay(("2026-01-05", whole + 9)))["overpaid_cents"] == 9


def test_a_due_date_on_a_holiday_does_not_move() -> None:
    # HCMA 1019/2009, paras. 11 and 12: a fixed date involves no computing of time, so Cap. 1 s. 71(1) does not apply.
    for due in ("2026-01-04", "2026-04-07", "2026-02-17", "2026-01-05"):
        whole = 10_000_000
        assert run(LATE, due_date=due, payments=pay((due, whole)))["status"] == "paid_in_time"
        r = run(LATE, due_date=due, as_of_date="2026-06-30", payments=pay((shift(due, 1), whole)))
        assert (r["first_surcharge_max_cents"], r["in_default_from_due_date"]) == (500_000, due)
        assert "HCMA 1019/2009" in r["due_date_note"]


def test_the_irds_sample_notice() -> None:
    # IRC 6401: HK$36,820 due on 4 January 2027, payable as HK$32,395 then and HK$4,425 by 1 April 2027.
    notice = dict(mode="surcharge", due_date="2027-01-04", amount_due_cents=3_239_500, second_due_date="2027-04-01",
                  second_amount_cents=442_500, as_of_date="2027-01-05")
    assert run(notice)["first_surcharge_max_cents"] == 184_100
    r = run(notice, as_of_date="2027-04-02", payments=pay(("2027-01-04", 3_239_500)))
    assert (r["tax_in_default_cents"], r["first_surcharge_max_cents"]) == (442_500, 22_125)
    assert last_days(run(HOLD, notice_date="2026-07-02")) == ["2026-12-07"]


def test_holiday_coverage() -> None:
    assert run(HOLD, TIER1, notice_date="2027-12-20", due_date="2028-02-15")["holiday_coverage_complete"] is False
    assert run(HOLD, notice_date="2027-11-30", due_date="2028-01-04")["holiday_coverage_complete"] is True
    # A last day counted back from the due date can also fall in a year without pinned holidays.
    assert run(HOLD, TIER1, notice_date="2027-09-01", due_date="2028-02-23")["holiday_coverage_complete"] is False
    # An unlisted warning on Friday 31 December 2027 could move the last day into 2028, so say that 2028 is not covered.
    late = dict(notice_date="2027-12-17", due_date="2028-01-05")
    r = run(HOLD, TIER1, **late)
    assert r["holiday_coverage_complete"] is False and "would move that limit into 2028" in r["severe_weather_note"]
    assert run(HOLD, **late, severe_weather_dates=[])["holiday_coverage_complete"] is True
    r = run(HOLD, notice_date="2027-12-16", due_date="2028-01-05")
    assert r["holiday_coverage_complete"] is True and "A warning then" not in r["severe_weather_note"]
    assert "an empty list means there were none" in TOOLS[0]["inputSchema"]["properties"]["severe_weather_dates"]["description"]
    # The 14th day is in 2027, but a warning moves the last day into 2028.
    r = run(HOLD, TIER1, notice_date="2027-12-17", due_date="2028-01-05", severe_weather_dates=["2027-12-31"])
    assert r["limit_from_notice_date"][:4] == "2028" and r["holiday_coverage_complete"] is False
    for case in (LATE, EXTRA):
        assert "holiday_coverage_complete" not in run(case) and len(run(case)["fact_provenance"]) == 1


# --- Additional tax --------------------------------------------------------------------------------


@pytest.mark.parametrize(("breach", "section", "multiple"), [
    ("incorrect_return_or_information", "82A(1)(a)-(c)", 3), ("refund_not_notified", "82A(1)(ca)-(cd)", 3),
    ("return_not_filed_in_time", "82A(1)(d)", 3), ("chargeability_not_notified", "82A(1)(e)", 3),
    ("foreign_tax_change_not_notified", "82A(1A)", 1), ("mutual_agreement_information", "82A(1B)", 3),
    ("transfer_pricing_adjustment", "82A(1D) and (1F)", 1), ("corresponding_relief_or_advance_pricing", "82A(1H)", 1),
    ("section_15j_or_schedules_17fc_17fd", "82A(1I)-(1K)", 3), ("top_up_tax_return", "82A(1L)", 3),
])
def test_ceiling_for_each_breach(breach: str, section: str, multiple: int) -> None:
    for tax in (0, 1, 5_000_000, 10**15):
        r = run(EXTRA, breach=breach, undercharged_tax_cents=tax)
        assert (r["section"], r["max_multiple"], r["liable"]) == (section, multiple, True)
        assert (r["additional_tax_max_cents"], r["tax_and_additional_tax_max_cents"]) == (tax * multiple, tax * (multiple + 1))
    pricing = breach == "transfer_pricing_adjustment"
    assert ("1G" in run(EXTRA, breach=breach)["assumption_note"]) == pricing
    for key in ("reasonable_excuse", "prosecuted", "reasonable_efforts"):
        if pricing != (key == "reasonable_efforts"):
            refuse(EXTRA, f"{key} does not apply", breach=breach, **{key: False})
            continue
        r = run(EXTRA, breach=breach, **{key: True})
        assert (r["liable"], r["not_liable_because"], r["additional_tax_max_cents"]) == (False, key, 0)
        assert r["tax_and_additional_tax_max_cents"] == 5_000_000
        assert run(EXTRA, breach=breach, **{key: False})["liable"] is True


# The first day of each part of s. 82A, read from the past versions of the section on e-Legislation. The part for s. 50AAK is from
# Sch. 44 s. 4(4). The dates in (1)(a)-(e) are only the earliest version compared.
STARTS = {
    "incorrect_return_or_information": {"82A(1)(a)-(c)": "2010-03-12"},
    "refund_not_notified": {
        "82A(1)(ca) VHIS premiums": "2019-04-01", "82A(1)(cb) annuity premiums": "2019-04-01",
        "82A(1)(cc) rent for 2024/25 or later": "2024-05-31", "82A(1)(cd) assisted reproduction costs": "2025-02-28",
    },
    "return_not_filed_in_time": {"82A(1)(d)": "2010-03-12"},
    "chargeability_not_notified": {"82A(1)(e)": "2010-03-12"},
    "foreign_tax_change_not_notified": {"82A(1A)": "2018-07-13"},
    "mutual_agreement_information": {"82A(1B)": "2018-07-13"},
    "transfer_pricing_adjustment": {"82A(1D) and (1F) for s. 50AAF(5)": "2018-07-13", "82A(1D) and (1F) for s. 50AAK(9)": "2019-04-01"},
    "corresponding_relief_or_advance_pricing": {"82A(1H)": "2018-07-13"},
    "section_15j_or_schedules_17fc_17fd": {
        "82A(1I) s. 15J": "2023-01-01", "82A(1J) Sch. 17FC": "2023-01-01", "82A(1K) Sch. 17FD": "2024-07-05",
    },
    "top_up_tax_return": {"82A(1L)": "2025-06-06"},
}


def test_breach_date_selects_the_provisions_in_force() -> None:
    assert list(STARTS) == TOOLS[0]["inputSchema"]["properties"]["breach"]["enum"]
    for breach, starts in STARTS.items():
        plain = run(EXTRA, breach=breach)
        assert "breach_date" not in plain and "provisions_in_force" not in plain
        for start in set(starts.values()):
            for day in (start, shift(start, -1), shift(start, 1)):
                if day < min(starts.values()):
                    continue
                r = run(EXTRA, breach=breach, breach_date=day)
                late = [part for part, first in starts.items() if first > day]
                assert (r["breach_date"], r["provisions_in_force"]) == (day, [p for p in starts if p not in late]), (breach, day)
                # The tool does not ask which part it was, so it cannot say that the person is liable if some did not apply yet.
                assert r["liable"] is (None if late else True)
                assert all(part in r["breach_date_note"] for part in late) if late else r["breach_date_note"] is None
                assert not late or "this ceiling does not apply" in r["breach_date_note"]
                assert {k: v for k, v in r.items() if k in plain and k != "liable"} == {k: v for k, v in plain.items() if k != "liable"}
    barred = run(EXTRA, breach="refund_not_notified", breach_date="2020-01-01", prosecuted=True)
    assert (barred["liable"], barred["additional_tax_max_cents"]) == (False, 0) and "null" not in barred["breach_date_note"]
    assert "liable is null" in run(EXTRA, breach="refund_not_notified", breach_date="2020-01-01")["breach_date_note"]
    refuse(HOLD, "inapplicable", breach_date="2026-01-01")


def test_a_breach_before_the_provision_is_explained() -> None:
    for breach, starts in STARTS.items():
        first = min(starts.values())
        match = {
            "transfer_pricing_adjustment": f"for a transaction before {first}. An earlier agreement does not settle this",
            "mutual_agreement_information": f"for a breach before {first}. Another breach",
            # Advance pricing applications were already possible by practice, under the DIPN 48 of March 2012.
            "corresponding_relief_or_advance_pricing": f"for a breach before {first}. Another breach",
        }.get(breach, f"for a breach before {first}. The duty itself did not exist")
        if first == "2010-03-12":
            match = f"on or after {first}, the earliest version"
        refuse(EXTRA, match, breach=breach, breach_date=shift(first, -1))


def test_limits_that_a_date_cannot_check_are_stated() -> None:
    def law(breach: str) -> str:
        return run(EXTRA, breach=breach)["law_note"]

    # Sch. 59 s. 2: a refund of rent for 2022/23 or 2023/24 is outside (1)(cc), even if the breach was in 2025.
    for extra in ({}, {"breach_date": "2025-01-16"}, {"breach_date": "2026-01-01"}):
        r = run(EXTRA, breach="refund_not_notified", **extra)
        assert "rent only for the year of assessment 2024/25 or later (Sch. 59 s. 2)" in r["law_note"]
        assert "year of assessment 2024/25" in r["assumption_note"]
    # Sch. 44 s. 4(1) to (4).
    for breach, starts in STARTS.items():
        limited = min(starts.values()) == "2018-07-13"
        assert ("2018/19, and not to a transaction entered into or effected before 13 July 2018" in law(breach)) is limited
        assert ("For s. 50AAK, read 2019/20 and 1 April 2019" in law(breach)) is limited
        assert ("Sch. 59" in law(breach)) is ("2024/25" in run(EXTRA, breach=breach)["assumption_note"]) is (breach == "refund_not_notified")
        assert ("11 June 2021" in law(breach)) is (breach == "incorrect_return_or_information")
        assert ("Sch. 44 s. 3" in law(breach)) is (breach == "mutual_agreement_information")
    # IRD DIPN 59 para. 68: the test is the transaction, not the contract.
    text = TOOLS[0]["inputSchema"]["properties"]["breach_date"]["description"]
    for words in ("the adjusted transaction was itself entered into or effected", "whichever came first, not that of a master agreement", "the date it was drawn", "year of the loss",
                  "not the year of assessment", "day after the last day", "the sales it is for"):
        assert words in text


def test_cutoffs() -> None:
    assert STATUTORY_CUTOFFS == {
        "cap112_late_tax_surcharge": "2012-02-09", "cap112_s82a_2018_subsections": "2018-07-13",
        "cap112_s82a_foreign_sourced_income": "2023-01-01", "cap112_s82a_patent_box": "2024-07-05",
        "cap112_provisional_tax_holdover": "2025-02-28", "cap112_s82a_top_up_tax": "2025-06-06",
    }
    assert STATUTORY_CUTOFFS.items() <= execute_tool("hk_rules_manifest", {})["active_statutory_cutoffs"].items()


def test_the_note_on_a_day_counted_back_cites_the_case() -> None:
    r = run(FACTS_ONLY, ground="new_allowance", due_date="2027-01-29")  # 28 days before is New Year's Day.
    assert r["instalments"][0]["last_day_to_apply"] == "2027-01-01" and said(r, "CACV 26/2004")


def test_notes_that_depend_on_the_breach() -> None:
    for breach in TOOLS[0]["inputSchema"]["properties"]["breach"]["enum"]:
        r = run(EXTRA, breach=breach)
        assert ("s. 80(5)" in r["ceiling_note"]) == (breach in ("return_not_filed_in_time", "chargeability_not_notified"))
        assert "21 days" in r["procedure_note"]
    assert run(EXTRA, prosecuted=True)["procedure_note"] is None
    assert "final and conclusive" in run(EXTRA, breach="transfer_pricing_adjustment")["assumption_note"]


def test_inputs_that_are_easy_to_get_wrong() -> None:
    fields = TOOLS[0]["inputSchema"]["properties"]
    assert "Provisional column" in fields["prior_year_cents"]["description"]
    assert "before rates and the 20% allowance" in fields["current_year_cents"]["description"]
    # The IRD's sample notice shows HK$236,000 (Final) and HK$210,000 (Provisional). A fall to HK$200,000 passes only on the first.
    for prior, met in ((23_600_000, True), (21_000_000, False)):
        assert run(HOLD, current_year_cents=20_000_000, prior_year_cents=prior)["ground_met"] is met
    assert said(run(FACTS_ONLY, ground="higher_deductions"), "deductible this year")
    assert "Only provisional tax" in run(HOLD)["effect_note"]
    assert "s. 71(2)" in run(FACTS_ONLY, ground="objection")["effect_note"]


def test_every_breach_in_the_schema_is_pinned() -> None:
    pinned = json.loads((ROOT / "facts" / NAME).read_text())["additional_tax"]["breaches"]
    assert TOOLS[0]["inputSchema"]["properties"]["breach"]["enum"] == list(pinned)


# --- Input checks ----------------------------------------------------------------------------------


@pytest.mark.parametrize(("base", "match", "changes"), [
    (HOLD, "inapplicable", {"as_of_date": "2026-01-01"}), (LATE, "inapplicable", {"ground": "ceased"}),
    (EXTRA, "inapplicable", {"severe_weather_dates": []}), (LATE, "inapplicable", {"severe_weather_dates": []}), (HOLD, "null", {"second_due_date": None}),
    (HOLD, "on or after 2025-02-28", {"notice_date": "2025-02-27"}), (LATE, "on or after 2012-02-09", {"due_date": "2012-02-08"}),
    (HOLD, "before notice_date", {"due_date": "2026-08-04"}), (HOLD, "before notice_date", {"application_date": "2026-08-04"}),
    (HOLD, "after due_date", {"second_due_date": "2027-01-04"}), (TWO, "after due_date", {"second_due_date": "2026-01-05"}),
    (HOLD, "no later than", {"due_date": "2100-01-01"}), (HOLD, "YYYY-MM-DD", {"due_date": "20270104"}),
    (HOLD, "prior_year_cents", {"prior_year_cents": 0}), (HOLD, "current_year_cents", {"current_year_cents": -1}),
    (HOLD, "current_year_cents", {"current_year_cents": True}), (LATE, "together", {"second_due_date": "2026-04-08"}),
    (LATE, "together", {"second_amount_cents": 1}), (LATE, "amount_due_cents", {"amount_due_cents": 0}),
    (LATE, "after as_of_date", {"payments": pay(("2026-07-07", 1))}), (LATE, "amount_cents", {"payments": pay(("2026-07-06", 0))}),
    (LATE, "at most 60 payments", {"payments": pay(*[("2026-01-01", 1)] * 61)}), (LATE, "at most 60 payments", {"payments": "none"}),
    (LATE, "nothing else", {"payments": [{"date": "2026-01-01"}]}), (LATE, "nothing else", {"payments": ["2026-01-01"]}),
    (HOLD, "at most 60 dates", {"severe_weather_dates": ["2026-01-01"] * 61}), (EXTRA, "breach", {"breach": "late"}),
    (EXTRA, "undercharged_tax_cents", {"undercharged_tax_cents": 10**15 + 1}), (EXTRA, "prosecuted", {"prosecuted": "no"}),
])
def test_bad_input_is_refused_with_422(base: dict, match: str, changes: dict) -> None:
    refuse(base, match, **changes)
    assert post({**base, **changes}).status_code == 422


def test_missing_input() -> None:
    for base in CASES:
        for key in TOOLS[0]["inputSchema"]["properties"]["mode"]["description"].split(f"{base['mode']} requires ")[1].split(".")[0].split(", "):
            refuse(base, f"Missing for {base['mode']}: {key}", drop=key)
        refuse(base, "mode", drop="mode")
    refuse(HOLD, "needs current_year_cents", drop="current_year_cents")
    refuse(HOLD, "needs current_year_cents", drop="current_year_cents", estimated_sum_cents=1)
    refuse(HOLD, "needs current_year_cents", drop="prior_year_cents")
    refuse(HOLD, "needs current_year_cents", drop="prior_year_cents", tax_type="property", ground="ceased")


def test_boundary_sizes_are_accepted() -> None:
    run(LATE, payments=pay(*[("2026-01-01", 1)] * 60))
    run(HOLD, severe_weather_dates=["2026-05-04"] * 60)
    run(HOLD, notice_date="2025-02-28", due_date="2025-02-28")
    run(HOLD, application_date="2026-08-05")
    run(LATE, payments=pay(("2026-07-06", 1)))
    assert run(LATE, due_date="2012-02-09")["six_months_end"] == "2012-08-09"


def test_http() -> None:
    for case in CASES:
        r = post(case)
        assert r.status_code == 200 and r.json()["mode"] == case["mode"]
