"""Cap. 57 ss. 5-8A and 31E. Expected results are worked out separately from the text of the Ordinance."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap57_notice_layoff_eval"
NAME = "cap57_notice_layoff_gates.json"
DAY = timedelta(days=1)
MONTHLY = dict(mode="termination_notice", employment_start_date="2020-01-01", notice_date="2026-06-15", on_probation=False,
               has_continuous_contract=True)
PROBATION = dict(MONTHLY, employment_start_date="2026-05-16", on_probation=True)
LAY_OFF = dict(mode="lay_off", pay_depends_on_work=True, first_week_start="2026-06-07")


def run(base: dict, tier: str = "tier2_boundary_swept", **changes) -> dict:
    case = {k: v for k, v in {**base, **changes}.items() if v is not None}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
    assert ("verification_scope_note" in r) is (tier == "tier1_official_vectors")
    return r


def refuse(base: dict, match: str, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if v is not None})


def agreed(length: int, unit: str = "days") -> dict:
    return dict(agreed_notice_length=length, agreed_notice_unit=unit)


def length_of(r: dict) -> tuple:
    return r["required_notice_length"], r["required_notice_unit"], r["section"]


def month_end(start: date) -> date:
    """s. 6(4), found by walking day by day from the first day of the month of notice."""
    days = [start + n * DAY for n in range(63)]
    next_month = [d for d in days if (d.year * 12 + d.month) - (start.year * 12 + start.month) == 1]
    same = [d for d in next_month if d.day == start.day]
    starts_on_a_last_day = (start + DAY).day == 1
    return same[0] - DAY if same and not starts_on_a_last_day else next_month[-1]


def weeks(*days: tuple[int, ...]) -> list[dict]:
    keys = ("normal_working_days", "days_without_work", "days_without_work_paid_in_full")
    return [dict(zip(keys, row)) for row in days]


# --- Length of notice ------------------------------------------------------------------------------


def test_probation() -> None:
    # The first month from 16 May ends on 15 June. The contract's own length does not matter in it.
    for day in ("2026-05-16", "2026-06-14", "2026-06-15"):
        assert length_of(run(PROBATION, notice_date=day)) == (0, "days", "6(3)(a)")
        for term in (agreed(7), agreed(0), agreed(1, "months")):
            r = run(PROBATION, notice_date=day, **term)
            assert length_of(r) == (0, "days", "6(3A)(a)") and r["payment_instead_of_notice_cents"] == 0
            assert r["first_month_of_probation_ends"] == "2026-06-15"
    after = dict(PROBATION, notice_date="2026-06-16")
    for continuous in (True, False):  # s. 6(3) and (3A) do not ask for a continuous contract.
        after |= dict(has_continuous_contract=continuous)
        assert length_of(run(after)) == (7, "days", "6(3)(b)")
        for term, expected in ((agreed(0), (7, "days")), (agreed(6), (7, "days")), (agreed(7), (7, "days")), (agreed(8), (8, "days")),
                               (agreed(1, "weeks"), (1, "weeks")), (agreed(1, "months"), (1, "months"))):
            assert length_of(run(after, **term)) == (*expected, "6(3A)(b)")
    # Without probation, the first month gives no exception.
    r = run(PROBATION, on_probation=False)
    assert length_of(r) == (1, "months", "6(2)(a)") and "first_month_of_probation_ends" not in r


def test_first_month_of_probation_on_every_start_date() -> None:
    for n in range(730):  # 2027 and 2028, a leap year.
        hired = date(2027, 1, 1) + n * DAY
        last = month_end(hired)
        for day, expected in ((last, 0), (last + DAY, 7)):
            r = run(PROBATION, employment_start_date=hired.isoformat(), notice_date=day.isoformat())
            assert r["required_notice_length"] == expected, (hired, day)


def test_notice_that_crosses_the_first_month() -> None:
    # The contract must end in the first month for s. 6(3)(a) or (3A)(a).
    r = run(PROBATION, notice_date="2026-06-01", last_day="2026-06-15")
    assert (r["required_notice_length"], r["days_short"]) == (0, 0)
    r = run(PROBATION, "tier1_official_vectors", notice_date="2026-06-10", last_day="2026-06-16")
    assert (r["required_notice_length"], r["earliest_last_day_with_notice"], r["days_short"]) == (7, "2026-06-17", 1)
    assert "none is needed" in r["verification_scope_note"]
    assert run(PROBATION, notice_date="2026-06-16", last_day="2026-06-23")["notice_is_long_enough"] is True


def test_continuous_contract() -> None:
    assert length_of(run(MONTHLY)) == (1, "months", "6(2)(a)")
    assert "Assumes no fixed term" in run(MONTHLY)["term_note"]
    assert "term_note" not in run(MONTHLY, contract_term="open_ended")
    for term, expected in ((agreed(1), (7, "days")), (agreed(6), (7, "days")), (agreed(7), (7, "days")), (agreed(8), (8, "days")),
                           (agreed(1, "weeks"), (1, "weeks")), (agreed(3, "months"), (3, "months"))):
        for kind, section in ((None, "6(2)(b)"), ("open_ended", "6(2)(b)"), ("other_fixed_term", "6(2)(b)"),
                              ("signed_fixed_term", "6(2)(c)")):
            r = run(MONTHLY, **term, contract_term=kind)
            assert length_of(r) == (*expected, section) and "term_note" not in r
    r = run(MONTHLY, "tier1_official_vectors", **agreed(0))
    assert length_of(r) == (7, "days", "6(2)(b)") and "1 month" in r["verification_scope_note"]
    r = run(MONTHLY, "tier1_official_vectors", **agreed(0), contract_term="signed_fixed_term")
    assert length_of(r) == (7, "days", "6(2)(c)") and "does not set one" in r["verification_scope_note"]


def test_fixed_terms_without_a_signed_contract() -> None:
    # s. 5(2) and (3): from month to month, with or without a continuous contract. s. 6(2)(a) and (b) then apply.
    for continuous in (True, False):
        case = dict(MONTHLY, has_continuous_contract=continuous, contract_term="other_fixed_term")
        assert length_of(run(case)) == (1, "months", "6(2)(a)")
        for days in (1, 6, 7, 8):
            assert length_of(run(case, **agreed(days))) == (max(7, days), "days", "6(2)(b)")
        assert length_of(run(PROBATION, notice_date="2026-06-16", contract_term="other_fixed_term")) == (7, "days", "6(3)(b)")


def test_no_length_set_by_the_ordinance() -> None:
    part_time = dict(has_continuous_contract=False)
    for case, why in ((dict(contract_term="signed_fixed_term"), "A signed fixed term"), (part_time, "Without a continuous"),
                      (dict(part_time, contract_term="signed_fixed_term"), "A signed fixed term")):
        r = run(MONTHLY, "tier1_official_vectors", **case, average_monthly_wages_cents=5)
        assert length_of(r) == (None, None, "6(2)(c)") and why in r["verification_scope_note"]
        assert "payment_instead_of_notice_cents" not in r and "earliest_last_day_with_notice" not in r
    # No 7-day minimum without a continuous contract.
    for days in (0, 1, 6, 7, 8):
        for term in (None, "open_ended", "signed_fixed_term"):
            r = run(MONTHLY, **part_time, **agreed(days), contract_term=term)
            assert length_of(r) == (days, "days", "6(2)(c)") and ("term_note" in r) is (term is None and days < 7)


# --- End of the notice -----------------------------------------------------------------------------


def test_month_of_notice_on_every_day() -> None:
    for n in range(1461):
        given = date(2027, 1, 1) + n * DAY
        assert run(MONTHLY, notice_date=given.isoformat())["earliest_last_day_with_notice"] == month_end(given).isoformat()
    for given, ends in (("2026-01-15", "2026-02-14"), ("2026-01-28", "2026-02-27"), ("2026-01-29", "2026-02-28"),
                        ("2026-01-31", "2026-02-28"), ("2026-02-28", "2026-03-31"), ("2028-02-28", "2028-03-27"),
                        ("2028-02-29", "2028-03-31"), ("2026-04-30", "2026-05-31"), ("2026-12-31", "2027-01-31")):
        assert run(MONTHLY, notice_date=given)["earliest_last_day_with_notice"] == ends


def test_several_months_of_notice() -> None:
    for n in range(730):
        given = date(2027, 1, 1) + n * DAY
        for months in (2, 3, 6):
            end = given - DAY
            for _ in range(months):
                end = month_end(end + DAY)
            r = execute_tool(TOOL, {**MONTHLY, "notice_date": given.isoformat(), **agreed(months, "months")})
            assert r["earliest_last_day_with_notice"] == end.isoformat()
            # Counted in one go, the notice ends the day before the same day number, if that month has it.
            index = given.month - 1 + months
            try:
                other = given.replace(year=given.year + index // 12, month=index % 12 + 1) - DAY
            except ValueError:
                other = end
            if (given + DAY).day == 1:
                other = end
            assert other <= end and (r["verification_tier"] == "tier1_official_vectors") is (other != end), (given, months)
            if other != end:
                assert f"ends on {other.isoformat()}" in r["verification_scope_note"]
    # From 30 March: to 29 April, then from 30 April, the last day of that month, to 31 May. Together: to 29 May.
    for given, end, other in (("2026-03-30", "2026-05-31", "2026-05-29"), ("2026-01-29", "2026-03-31", "2026-03-28")):
        r = run(MONTHLY, "tier1_official_vectors", notice_date=given, **agreed(2, "months"))
        assert r["earliest_last_day_with_notice"] == end and other in r["verification_scope_note"]
    for given, end in (("2026-01-31", "2026-03-31"), ("2026-02-28", "2026-04-30"), ("2026-03-15", "2026-05-14")):
        assert run(MONTHLY, notice_date=given, **agreed(2, "months"))["earliest_last_day_with_notice"] == end


def test_days_and_weeks_of_notice() -> None:
    # Cap. 1 s. 71(1)(a) leaves out the day notice is given.
    for term, ends in ((agreed(7), "2026-06-22"), (agreed(1, "weeks"), "2026-06-22"), (agreed(10), "2026-06-25"),
                       (agreed(4, "weeks"), "2026-07-13"), (agreed(30), "2026-07-15")):
        for shift, short in ((-1, 1), (0, 0), (1, 0)):
            last_day = (date.fromisoformat(ends) + shift * DAY).isoformat()
            r = run(MONTHLY, **term, last_day=last_day)
            assert (r["earliest_last_day_with_notice"], r["days_short"]) == (ends, short)
            assert r["notice_is_long_enough"] is (short == 0)


# --- Payment ---------------------------------------------------------------------------------------


def test_payment_for_days() -> None:
    week = dict(**agreed(7), average_daily_wages_cents=50_001)
    for unpaid, expected in ((0, 350_007), (1, 300_006), (7, 0)):
        r = run(MONTHLY, **week, unpaid_days_in_notice=unpaid)
        assert (r["paid_days_in_notice"], r["payment_instead_of_notice_cents"]) == (7 - unpaid, expected)
        assert r["payment_section"] == "7(1A) and 8A(1)"
    refuse(MONTHLY, "out of range", **week, unpaid_days_in_notice=8)
    refuse(MONTHLY, "needs unpaid_days_in_notice", **week)
    # Two weeks with an unpaid rest day in each, and 4 of the 14 days not served.
    r = run(MONTHLY, **agreed(2, "weeks"), average_daily_wages_cents=70_000, unpaid_days_in_notice=2, last_day="2026-06-25")
    assert (r["days_short"], r["payment_instead_of_notice_cents"]) == (4, 240_000)


def test_payment_for_months() -> None:
    for months in (1, 2, 3):
        r = run(MONTHLY, **agreed(months, "months"), average_monthly_wages_cents=1_234_567)
        assert r["payment_instead_of_notice_cents"] == 1_234_567 * months
    # Leaving on the day notice is given leaves 29 of 30 days; no notice at all is the whole month.
    for last_day, short in (("2026-06-15", 29), ("2026-07-13", 1), ("2026-07-14", 0), ("2026-08-31", 0)):
        r = run(MONTHLY, average_monthly_wages_cents=3_000_000, last_day=last_day)
        assert (r["days_short"], r["payment_instead_of_notice_cents"]) == (short, short * 100_000)
        assert r["payment_section"] == "7(2) and 8A(2)"


def test_average_wages() -> None:
    # Concise Guide Appendix 1, Example 4: HK$600,000 less HK$1,500 over 350/365 x 12 months. The guide rounds that to 11.5
    # months and prints HK$52,043; without that step it is HK$52,012.50.
    year = dict(reference_wages_cents=60_000_000, reference_period_start="2025-06-15", reference_period_end="2026-06-14")
    off = dict(disregarded_days=15, disregarded_wages_cents=150_000)
    r = run(MONTHLY, **year, **off)
    assert r["average_monthly_wages_cents"] == r["payment_instead_of_notice_cents"] == 5_201_250
    assert "rounds them" in r["average_note"] and "average_note" not in run(MONTHLY, **year)
    assert run(MONTHLY, **year)["average_monthly_wages_cents"] == 5_000_000
    # Example 1: HK$154,500 with 56 unpaid days. Its average of HK$500 a day, here for 7 days with one unpaid.
    daily = dict(agreed(7), employment_start_date="2022-01-01", notice_date="2023-01-01", reference_wages_cents=15_450_000,
                 reference_period_start="2022-01-01", reference_period_end="2022-12-31", disregarded_days=56,
                 disregarded_wages_cents=0, unpaid_days_in_notice=1)
    r = run(MONTHLY, **daily)
    assert (r["average_daily_wages_cents"], r["payment_instead_of_notice_cents"]) == (50_000, 300_000)
    # The guide's Example 3: 98 days of maternity leave and the pay for them are both left out.
    off = dict(disregarded_days=98, disregarded_wages_cents=2_100_000)
    r = run(MONTHLY, **{**daily, **off, "reference_wages_cents": 15_450_000})
    assert r["payment_instead_of_notice_cents"] == int(Fraction(13_350_000, 267) * 6)
    # Rounded once: HK$1,000 over 3 days, for 7 days.
    short = dict(agreed(7), employment_start_date="2026-06-12", unpaid_days_in_notice=0, reference_wages_cents=100_000,
                 reference_period_start="2026-06-12", reference_period_end="2026-06-14")
    r = run(MONTHLY, **short)
    assert (r["average_daily_wages_cents"], r["payment_instead_of_notice_cents"]) == (33_333, 233_333)
    # A period that is not a whole number of months has a daily average, but no monthly one.
    refuse(MONTHLY, "whole number of calendar months", **{k: v for k, v in short.items() if k[:6] not in ("agreed", "unpaid")})
    for bad, match in ((dict(reference_period_end="2026-06-13"), "Expected: 2025-06-15 to 2026-06-14 or 2025-06-01 to 2026-05-31"),
                       (dict(reference_period_start=None), "needs reference_period_start"),
                       (dict(disregarded_days=None), "go together"), (dict(disregarded_wages_cents=None), "go together"),
                       (dict(disregarded_days=365), "must be part"), (dict(disregarded_days=0), "must be part"),
                       (dict(disregarded_wages_cents=60_000_001), "must be part"), (dict(reference_wages_cents=None), "need reference"),
                       (dict(average_monthly_wages_cents=1), "not both")):
        refuse(MONTHLY, match, **{**year, **off, **bad})
    refuse(MONTHLY, "none before notice_date", employment_start_date="2026-06-15", **year)


def test_wage_fields_must_match_the_notice() -> None:
    refuse(MONTHLY, "needs average_monthly_wages_cents", average_daily_wages_cents=5)
    refuse(MONTHLY, "needs average_daily_wages_cents", average_monthly_wages_cents=5, **agreed(7))
    refuse(MONTHLY, "not both", average_monthly_wages_cents=5, average_daily_wages_cents=5)
    refuse(MONTHLY, "only for notice in days", average_monthly_wages_cents=5, unpaid_days_in_notice=0)
    refuse(MONTHLY, "needs wages", unpaid_days_in_notice=0)
    assert "payment_instead_of_notice_cents" not in run(MONTHLY)
    # No notice is needed, so any wages give a payment of 0.
    for wages in (dict(average_daily_wages_cents=5), dict(average_monthly_wages_cents=5), {}):
        assert run(PROBATION, **wages)["payment_instead_of_notice_cents"] == 0


def test_payment_against_a_day_by_day_count() -> None:
    rng, seen = random.Random(278), set()
    for _ in range(3000):
        given = date(2025, 1, 1) + rng.randrange(1000) * DAY
        probation, continuous = rng.random() < 0.4, rng.random() < 0.7
        hired = given - rng.choice((0, 5, 27, 28, 29, 30, 31, 45, 80, 500)) * DAY
        term = rng.choice((None, (0, "days"), (3, "days"), (7, "days"), (14, "days"), (2, "weeks"), (1, "months"), (2, "months")))
        last_day = given + rng.randrange(75) * DAY if rng.random() < 0.6 else None
        unpaid, average = rng.randint(0, 3), rng.randrange(10**7)
        kind = rng.choice(("open_ended", "signed_fixed_term", "other_fixed_term"))

        # What the Ordinance asks for, read in the order of s. 6(3), (3A) and (2).
        if probation and (last_day or given) <= month_end(hired):
            need = (0, "days")
        elif probation or continuous:
            need = term or ((7, "days") if probation else (1, "months"))
            need = (7, "days") if need[1] == "days" and need[0] < 7 else need
        else:
            need = term
            if kind == "other_fixed_term":
                need = (7, "days") if term and term[1] == "days" and term[0] < 7 else term or (1, "months")
        if need == (1, "months") and not term and kind == "signed_fixed_term":
            need = None
        case = {**MONTHLY, "contract_term": kind, "employment_start_date": hired.isoformat(), "notice_date": given.isoformat(), "on_probation": probation,
                "has_continuous_contract": continuous, **(agreed(*term) if term else {}),
                **({"last_day": last_day.isoformat()} if last_day else {})}
        if need and need[1] == "months":
            case["average_monthly_wages_cents"] = average
        elif need:
            unpaid = min(unpaid, need[0])
            case |= dict(average_daily_wages_cents=average, unpaid_days_in_notice=unpaid)
        r = execute_tool(TOOL, case)
        if need is None:
            assert r["notice_basis"] == "none_set" and "payment_instead_of_notice_cents" not in r
            seen.add("none")
            continue
        assert (r["required_notice_length"], r["required_notice_unit"]) == need, case
        if need[1] == "months":
            days, first = [], given
            for _ in range(need[0]):
                days += [first + n * DAY for n in range((month_end(first) - first).days + 1)]
                first = days[-1] + DAY
            whole = Fraction(average * need[0])
        else:
            days = [given + (n + 1) * DAY for n in range(need[0] * (7 if need[1] == "weeks" else 1))]
            whole = Fraction(average * (len(days) - unpaid))
        missed = [d for d in days if last_day and d > last_day]
        share = Fraction(len(missed), len(days)) if last_day and days else Fraction(1)
        assert r["payment_instead_of_notice_cents"] == int(whole * share + Fraction(1, 2)), case
        if last_day:
            assert r["days_short"] == len(missed)
        seen.add((need[1], bool(missed)))
    assert seen == {"none", ("days", True), ("days", False), ("weeks", True), ("weeks", False), ("months", True), ("months", False)}


# --- Lay-off ---------------------------------------------------------------------------------------


def test_four_week_limit() -> None:
    for days, result in ((9, "not_laid_off"), (10, "not_laid_off"), (11, "laid_off")):
        r = run(LAY_OFF, weeks=weeks((5, 5), (5, days - 5 if days < 11 else 5), (5, 0), (5, max(0, days - 10))))
        assert (r["result"], r["tests"][0]["days_without_work"], r["tests"][0]["normal_working_days"]) == (result, days, 20)
    # An odd number of days: 9 of 17 is over half and 8 is not.
    assert run(LAY_OFF, weeks=weeks((5, 3), (5, 3), (4, 2), (3, 1)))["result"] == "laid_off"
    assert run(LAY_OFF, weeks=weeks((5, 3), (5, 3), (4, 2), (3, 0)))["result"] == "not_laid_off"
    r = run(LAY_OFF, weeks=weeks(*[(0, 0)] * 4))
    assert r["result"] == "not_laid_off" and "needs at least 26 weeks" in r["weeks_note"]


def test_twenty_six_week_limit() -> None:
    for days, result in ((51, "not_laid_off"), (52, "not_laid_off"), (53, "laid_off")):
        rows = [(6, 2)] * 25 + [(6, days - 50)]
        r = run(LAY_OFF, weeks=weeks(*rows))
        assert r["result"] == result and r["tests"][1]["days_without_work"] == days and "weeks_note" not in r
        assert r["tests"][0]["over_limit"] is False
        assert r["first_relevant_date"] == ("2026-12-05" if days == 53 else None)
    r = run(LAY_OFF, weeks=weeks(*[(6, 3)] * 25))
    assert (r["tests"][1]["periods_tested"], r["tests"][1]["over_limit"], r["result"]) == (0, None, "not_laid_off")


def test_every_period_is_tested() -> None:
    # The bad weeks are in the middle: only the period of weeks 3 to 6 is over half.
    rows = [(6, 0), (6, 0), (6, 3), (6, 4), (6, 3), (6, 3), (6, 0), (6, 0)]
    r = run(LAY_OFF, weeks=weeks(*rows))
    first = r["tests"][0]
    assert (first["period_start"], first["period_end"], first["periods_tested"]) == ("2026-06-21", "2026-07-18", 5)
    assert r["first_relevant_date"] == r["last_relevant_date"] == "2026-07-18"
    r = run(LAY_OFF, weeks=weeks(*[(6, 4)] * 6))
    assert (r["first_relevant_date"], r["last_relevant_date"]) == ("2026-07-04", "2026-07-18")
    assert r["tests"][0]["period_end"] == "2026-07-04"
    # 4 of 9 days is a higher share than 9 of 24.
    r = run(LAY_OFF, weeks=weeks((6, 3), (6, 2), (6, 2), (6, 2), (1, 0), (1, 1), (1, 1), (6, 2)))
    assert (r["tests"][0]["days_without_work"], r["tests"][0]["normal_working_days"]) == (4, 9)
    # If no period is over the limit, the one with the highest share is shown, even after one with no working days.
    r = run(LAY_OFF, weeks=weeks((0, 0), (0, 0), (0, 0), (0, 0), (6, 1), (6, 2)))
    assert (r["tests"][0]["period_end"], r["tests"][0]["days_without_work"]) == ("2026-07-18", 3)


def test_days_paid_in_full() -> None:
    # s. 31E(1): not laid off if he is paid for all the days. If only some are paid, the Guide and the words differ.
    assert run(LAY_OFF, weeks=weeks(*[(5, 0, 5)] * 4))["result"] == "not_laid_off"
    r = run(LAY_OFF, "tier1_official_vectors", weeks=weeks(*[(5, 0, 5)] * 3, (5, 1, 0)))
    assert r["result"] == "unclear" and r["first_relevant_date"] is None
    assert run(LAY_OFF, weeks=weeks(*[(5, 2, 0)] * 3, (5, 2, 2)))["result"] == "not_laid_off"  # 10 of 20 in all.
    assert run(LAY_OFF, "tier1_official_vectors", weeks=weeks(*[(5, 2, 0)] * 3, (5, 2, 3)))["result"] == "unclear"
    # Over half on both readings: certain. If only the dates differ, still laid off, but with a note.
    assert run(LAY_OFF, weeks=weeks(*[(5, 4, 1)] * 4))["result"] == "laid_off"
    r = run(LAY_OFF, "tier1_official_vectors", weeks=weeks((5, 1, 0), *[(5, 3, 0)] * 3, (5, 3, 0), (5, 1, 4)))
    assert r["result"] == "laid_off"


def test_lay_off_against_a_direct_count() -> None:
    rng, seen = random.Random(3105), set()
    for _ in range(1500):
        rate = rng.choice((0.2, 0.33, 0.35, 0.5, 0.55))
        rows = []
        for _ in range(rng.choice((4, 5, 12, 26, 27, 40))):
            normal = rng.randint(0, 7) if rng.random() < 0.3 else 6
            idle = sum(rng.random() < rate for _ in range(normal))
            paid = rng.randint(0, idle) if rng.random() < 0.15 else 0
            rows.append((normal, idle - paid, paid))
        guide, words = [], []
        for size, limit in ((4, Fraction(1, 2)), (26, Fraction(1, 3))):
            for start in range(len(rows)):
                window = rows[start:start + size]
                if len(window) < size:
                    continue
                saturday = date(2026, 6, 6) + 7 * (start + size) * DAY
                normal, unpaid, paid = (sum(row[i] for row in window) for i in range(3))
                if unpaid > limit * normal:
                    guide.append((size, saturday))
                if unpaid + paid > limit * normal and unpaid:
                    words.append((size, saturday))
        r = execute_tool(TOOL, {**LAY_OFF, "weeks": weeks(*rows)})
        expected = "laid_off" if guide else "unclear" if words else "not_laid_off"
        assert r["result"] == expected, rows
        assert (r["verification_tier"] == "tier1_official_vectors") is (guide != words), rows
        dates = sorted(day.isoformat() for _, day in guide) or [None]
        assert (r["first_relevant_date"], r["last_relevant_date"]) == (dates[0], dates[-1])
        assert ("weeks_note" in r) is (len(rows) < 26 and not guide)
        seen.add((expected, guide == words))
    assert seen == {("laid_off", True), ("laid_off", False), ("unclear", False), ("not_laid_off", True)}


def test_lay_off_does_not_cover_other_contracts() -> None:
    r = run(LAY_OFF, pay_depends_on_work=False, weeks=weeks(*[(5, 5)] * 4))
    assert r["result"] == "not_covered" and "tests" not in r
    # The other fields are still checked.
    refuse(LAY_OFF, "Sunday", pay_depends_on_work=False, first_week_start="2026-06-08", weeks=weeks(*[(5, 5)] * 4))
    refuse(LAY_OFF, "more days without work", pay_depends_on_work=False, weeks=weeks(*[(5, 6)] * 4))


# --- Inputs, facts and receipts --------------------------------------------------------------------


def test_supported_dates() -> None:
    refuse(MONTHLY, "2007-07-13", employment_start_date="2000-01-01", notice_date="2007-07-12")
    for day in ("2007-07-13", "2007-07-14"):
        assert run(MONTHLY, employment_start_date="2000-01-01", notice_date=day)["required_notice_length"] == 1
    refuse(MONTHLY, "in this order", employment_start_date="2026-06-16")
    refuse(MONTHLY, "in this order", last_day="2026-06-14")
    refuse(MONTHLY, "out of supported range", notice_date="2101-01-01")
    assert run(MONTHLY, notice_date="2100-12-31", **agreed(24, "months"))["earliest_last_day_with_notice"] == "2102-12-31"
    four = weeks(*[(5, 5)] * 4)
    refuse(LAY_OFF, "before July 1997", first_week_start="1997-06-29", weeks=four)
    assert run(LAY_OFF, first_week_start="1997-07-06", weeks=four)["result"] == "laid_off"
    for n in range(1, 7):
        refuse(LAY_OFF, "Sunday", first_week_start=(date(2026, 6, 7) + n * DAY).isoformat(), weeks=four)


@pytest.mark.parametrize("bad", [
    {"mode": "notice"}, {"mode": "lay_off"}, {"first_week_start": "2026-06-07"}, {"notice_date": "20260615"},
    {"notice_date": "2026-02-30"}, {"notice_date": None}, {"last_day": None}, {"on_probation": "true"}, {"on_probation": 0},
    {"has_continuous_contract": 1}, {"contract_term": "fixed"}, {"contract_term": True}, {"agreed_notice_length": 7}, {"agreed_notice_unit": "days"},
    {**agreed(-1)}, {**agreed(367)}, {**agreed(0, "weeks")}, {**agreed(0, "months")}, {**agreed(25, "months")},
    {**agreed(105, "weeks")}, {**agreed(7, "years")}, {**agreed(7), "agreed_notice_length": True},
    {**agreed(7), "agreed_notice_length": "7"}, {"average_monthly_wages_cents": -1}, {"average_monthly_wages_cents": "5"},
    {"average_monthly_wages_cents": 10**15 + 1}, {"unknown": 1},
])
def test_bad_notice_inputs_give_http_422(bad: dict) -> None:
    RATE_LIMITER.configure(limit_rpm=100_000)
    try:
        with TestClient(app) as client:
            assert client.post(f"/v1/eval/{TOOL}", json=MONTHLY).status_code == 200
            assert client.post(f"/v1/eval/{TOOL}", json={**MONTHLY, **bad}).status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_fields_are_checked_even_if_they_are_not_used() -> None:
    RATE_LIMITER.configure(limit_rpm=100_000)
    try:
        with TestClient(app) as client:
            for base in (PROBATION, dict(MONTHLY, contract_term="signed_fixed_term")):
                assert client.post(f"/v1/eval/{TOOL}", json=base).status_code == 200
                for key in ("average_daily_wages_cents", "average_monthly_wages_cents", "reference_wages_cents",
                            "disregarded_wages_cents", "disregarded_days", "unpaid_days_in_notice"):
                    for value in (-1, "5", True, 10**16):
                        assert client.post(f"/v1/eval/{TOOL}", json={**base, key: value}).status_code == 422, (key, value)
                for key in ("reference_period_start", "reference_period_end"):
                    assert client.post(f"/v1/eval/{TOOL}", json={**base, key: "June"}).status_code == 422, key
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


@pytest.mark.parametrize("bad", [
    {"weeks": weeks(*[(5, 5)] * 3)}, {"weeks": weeks(*[(5, 5)] * 105)}, {"weeks": {}}, {"weeks": [5] * 4},
    {"weeks": weeks(*[(8, 5)] * 4)}, {"weeks": weeks(*[(5, 3, 3)] * 4)}, {"weeks": weeks(*[(5, -1)] * 4)}, {"weeks": weeks(*[(5,)] * 4)},
    {"weeks": [dict(normal_working_days=5, days_without_work=5, extra=1)] * 4},
    {"weeks": [dict(normal_working_days=5, days_without_work=5, days_without_work_paid_in_full=None)] * 4},
    {"pay_depends_on_work": "yes"}, {"first_week_start": "2026-6-7"}, {"notice_date": "2026-06-15"}, {"pay_depends_on_work": None},
])
def test_bad_lay_off_inputs_give_http_422(bad: dict) -> None:
    RATE_LIMITER.configure(limit_rpm=100_000)
    try:
        with TestClient(app) as client:
            good = {**LAY_OFF, "weeks": weeks(*[(5, 5)] * 4)}
            assert client.post(f"/v1/eval/{TOOL}", json=good).status_code == 200
            assert client.post(f"/v1/eval/{TOOL}", json={**good, "weeks": weeks(*[(5, 5)] * 104)}).status_code == 200
            assert client.post(f"/v1/eval/{TOOL}", json={**good, **bad}).status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_facts_are_pinned() -> None:
    raw = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts" / "pins" / NAME).read_text(encoding="utf-8"))
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(raw).hexdigest(), len(raw))
    facts = json.loads(raw)
    assert (facts["minimum_notice_days"], facts["default_notice_months"], facts["probation_free_months"]) == (7, 1, 1)
    assert [tuple(test.values()) for test in facts["layoff_tests"]] == [(4, 1, 2), (26, 1, 3)]
    for case in (MONTHLY, dict(LAY_OFF, weeks=weeks(*[(5, 5)] * 4))):
        assert run(case)["fact_provenance"][0]["sha256"] == pin["sha256"]


def test_vectors() -> None:
    vectors = json.loads((ROOT / "vectors" / "suites" / NAME).read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 3
    for vector in vectors:
        r = execute_tool(vector["tool"], vector["input"])
        assert {key: r[key] for key in vector["expect"]} == vector["expect"], vector["id"]
