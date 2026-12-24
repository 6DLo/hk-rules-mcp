"""Cap. 57 ss. 10A, 11A-11F, 23-25A and 32. Expected results are worked out separately from the text of the Ordinance."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap57_eoy_deductions_wages import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap57_eoy_deductions_eval"
NAME = "cap57_eoy_deductions_wages.json"
EOY = dict(mode="end_of_year_payment", payment_period_start="2026-01-01", payment_period_end="2026-12-31",
           employment_start_date="2026-03-01", has_continuous_contract=True, annual_payment_agreed=True,
           discretion_term="none", full_month_wages_cents=3_650_000)
WHOLE = dict(employment_start_date="2020-01-01")
WAGES = dict(mode="wage_deductions", wages_payable_cents=2_000_000)
LATE = dict(mode="late_wages", wages_basis="wage_period_end", due_date="2026-01-31", as_of_date="2026-02-28")
# Each head in s. 32(2)(c), (d) and (f)-(i). Listed here so that a head dropped from the tool is noticed.
HEADS = ("meals_cents", "accommodation_cents", "loan_cents", "scheme_contributions_cents", "paternity_pay_cents",
         "statutory_deductions_cents", "commissioner_approved_cents")
TERMINATIONS = ("employer", "employee", "employee_s10", "employee_s10a", "employer_summary_s9")
# General holidays for 2026 as gazetted, other than Sundays.
HOLIDAYS_2026 = {"01-01", "02-17", "02-18", "02-19", "04-03", "04-04", "04-06", "04-07", "05-01", "05-25", "06-19", "07-01",
                 "09-26", "10-01", "10-19", "12-25", "12-26"}


def run(base: dict, tier: str = "tier3_lean4_proved", **changes) -> dict:
    case = {k: v for k, v in {**base, **changes}.items() if v is not None}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
    assert ("verification_scope_note" in r or "stale_weight_warning" in r) is (tier == "tier1_official_vectors")
    assert ("lean_theorems" in r) is (tier == "tier3_lean4_proved")
    return r


def moved_on(day: date, closed: frozenset[str] = frozenset()) -> date:
    """The first day from `day` on, in 2026 or early January 2027, that is not a Sunday, a holiday or in `closed`."""
    while day.isoweekday() == 7 or (day.year == 2026 and day.isoformat()[5:] in HOLIDAYS_2026) or day.isoformat() in closed \
            or day == date(2027, 1, 1):
        day += timedelta(days=1)
    return day


def one_month(due: date) -> date:
    """The same day number of the next month, or the last day of that month if it has no such day."""
    first = (due.replace(day=1) + timedelta(days=31)).replace(day=1)
    days = [day for day in (first + timedelta(days=n) for n in range(31)) if day.month == first.month]
    return days[min(due.day, len(days)) - 1]


def refuse(base: dict, match: str, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if v is not None})


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 15
    for v in vectors:
        assert v["tool"] == TOOL and v["source_type"] == "clean_room_synthetic"
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- End of year payment ---------------------------------------------------------------------------


@pytest.mark.parametrize(("ends", "probation", "met"), [
    ("2026-05-30", None, False), ("2026-05-31", None, True), ("2026-06-01", None, True),
    # One month of probation moves the count by one month; five months count as three.
    ("2026-06-29", "2026-03-31", False), ("2026-06-30", "2026-03-31", True),
    ("2026-08-30", "2026-05-31", False), ("2026-08-31", "2026-05-31", True),
    ("2026-08-30", "2026-07-31", False), ("2026-08-31", "2026-07-31", True),
])
def test_three_month_gate_leaves_out_probation_but_the_payment_does_not(ends, probation, met) -> None:
    r = run(EOY, employment_end_date=ends, termination="employer", probation_end_date=probation)
    assert r["three_month_gate_met"] is met
    if met:
        days = (date.fromisoformat(ends) - date(2026, 3, 1)).days + 1
        assert r["end_of_year_payment_cents"] == 10_000 * days
        assert (r["due_date"], r["due_section"]) == (ends, "11F(3)(a)")
    else:
        assert r["result"] == "not_payable" and "end_of_year_payment_cents" not in r


def test_probation_before_the_payment_period_takes_nothing_from_it() -> None:
    period = dict(payment_period_start="2026-04-01", payment_period_end="2027-03-31")
    r = run(EOY, **period, employment_start_date="2026-01-15", probation_end_date="2026-04-14")
    assert r["result"] == "full" and "three_month_gate_met" not in r
    for end, met in (("2026-07-13", False), ("2026-07-14", True)):
        # Tier 1 once met: leaving out April to June instead would need service to 30 September.
        r = run(EOY, "tier1_official_vectors" if met else "tier3_lean4_proved", **period, employment_start_date="2026-01-15",
                probation_end_date="2026-06-30", employment_end_date=end, termination="employer")
        assert r["qualifying_service_from"] == "2026-04-15" and r["three_month_gate_met"] is met


@pytest.mark.parametrize(("kind", "paid"), [
    ("employer", True), ("employee_s10", True), ("employee_s10a", True), ("employee", False), ("employer_summary_s9", False),
])
def test_how_the_contract_ended(kind, paid) -> None:
    for ends in ("2026-10-31", "2026-12-31"):  # During the period, or on its expiry (s. 11F(1)(a)).
        r = run(EOY, employment_end_date=ends, termination=kind)
        assert (r["result"] == "pro_rata") is paid
        assert paid or r["section"] == "11F(1B)"
    # Still employed after the period (s. 11F(1)(b)), or employed for all of it (s. 11D): the reason does not matter.
    assert run(EOY, employment_end_date="2027-01-01", termination=kind)["result"] == "pro_rata"
    assert run(EOY, employment_start_date="2025-01-01", employment_end_date="2026-12-31", termination=kind)["result"] == "full"


def test_amounts() -> None:
    whole = WHOLE
    assert run(EOY, **whole)["end_of_year_payment_cents"] == 3_650_000
    r = run(EOY, **whole, contract_amount_cents=5_000_000)
    assert (r["end_of_year_payment_cents"], r["payment_basis"]) == (5_000_000, "contract_amount")
    r = run(EOY, contract_pro_rata_cents=123)
    assert (r["end_of_year_payment_cents"], r["payment_basis"]) == (123, "contract_proportion")
    # Contract states the whole but not the part: s. 11F(2)(b) falls back on a full month's wages.
    r = run(EOY, "tier1_official_vectors", contract_amount_cents=7_300_000)
    assert (r["end_of_year_payment_cents"], r["contract_amount_pro_rata_cents"]) == (3_060_000, 6_120_000)
    refuse(EOY, "s. 11D", **whole, full_month_wages_cents=None)
    refuse(EOY, r"11F\(2\)\(b\)", full_month_wages_cents=None, contract_amount_cents=5)
    refuse(EOY, "only for part", **whole, contract_pro_rata_cents=5)


def test_monthly_average_follows_the_concise_guide() -> None:
    # Appendix 1, Example 4: HK$600,000 less HK$1,500 over 350/365 x 12 months. The guide rounds that to 11.5 months and
    # prints HK$52,043; without that step it is HK$52,012.50.
    wages = dict(full_month_wages_cents=None, **WHOLE, reference_wages_cents=60_000_000, reference_period_start="2025-12-01",
                 reference_period_end="2026-11-30", disregarded_days=15, disregarded_wages_cents=150_000)
    assert run(EOY, **wages)["full_month_wages_cents"] == int(Fraction(59_850_000) / (Fraction(350, 365) * 12)) == 5_201_250
    assert run(EOY, **wages | dict(disregarded_days=None, disregarded_wages_cents=None))["full_month_wages_cents"] == 5_000_000
    assert run(EOY, **wages | dict(disregarded_wages_cents=0))["full_month_wages_cents"] == 5_214_285  # Unpaid leave.
    # Rounded once, at the end: 6 months less one unpaid day, for 184 of 365 days.
    half = dict(full_month_wages_cents=None, employment_start_date="2026-07-01", contract_due_date="2027-01-01",
                reference_wages_cents=12_000_001, reference_period_start="2026-07-01", reference_period_end="2026-12-31")
    r = run(EOY, **half, disregarded_days=1, disregarded_wages_cents=0)
    assert r["end_of_year_payment_cents"] == int(Fraction(12_000_001) / (Fraction(183, 184) * 6) * Fraction(184, 365))
    for bad in (dict(reference_period_end=None), dict(reference_period_start=None), dict(disregarded_days=365),
                dict(disregarded_days=0), dict(disregarded_days=None), dict(disregarded_wages_cents=None),
                dict(disregarded_wages_cents=60_000_001), dict(full_month_wages_cents=1), dict(reference_wages_cents=None)):
        with pytest.raises(ValueError):
            execute_tool(TOOL, {k: v for k, v in {**EOY, **wages, **bad}.items() if v is not None})


@pytest.mark.parametrize(("hired", "due", "start", "end", "months"), [
    # Concise Guide Appendix 1, page 4: specified dates 22 June and 18 October 2023.
    ("2020-01-01", "2023-06-22", "2022-06-01", "2023-05-31", 12), ("2020-01-01", "2023-10-18", "2022-10-01", "2023-09-30", 12),
    # The same dates on the words of s. 11A(3).
    ("2020-01-01", "2023-06-22", "2022-06-22", "2023-06-21", 12), ("2022-06-22", "2023-06-22", "2022-06-22", "2023-06-21", 12),
    ("2020-01-01", "2024-02-29", "2023-03-01", "2024-02-28", 12),
    # Employed for less than 12 months: the shorter period, if it is a whole number of months.
    ("2022-06-23", "2023-05-23", "2022-06-23", "2023-05-22", 11), ("2022-07-01", "2023-06-22", "2022-07-01", "2023-05-31", 11),
    ("2023-03-01", "2023-06-01", "2023-03-01", "2023-05-31", 3),
    # 29 October to 28 February is 4 months from the 29th, but also November to February and 3 days. Neither count is taken.
    ("2025-10-28", "2026-02-28", "2025-10-28", "2026-02-27", 4), ("2025-10-29", "2026-03-01", "2025-10-29", "2026-02-28", None),
    ("2025-10-30", "2026-03-01", "2025-10-30", "2026-02-28", None), ("2025-10-31", "2026-03-01", "2025-10-31", "2026-02-28", None),
    ("2025-11-01", "2026-03-01", "2025-11-01", "2026-02-28", 4), ("2023-03-31", "2023-07-01", "2023-03-31", "2023-06-30", None),
    ("2023-10-29", "2024-02-29", "2023-10-29", "2024-02-28", 4), ("2023-10-30", "2024-03-01", "2023-10-30", "2024-02-29", None),
    # Page 2, note 7: hired on 5 July 2007, specified date 4 April 2008. The last part month cannot be counted.
    ("2007-07-05", "2008-04-04", "2007-07-05", "2008-03-31", None), ("2007-07-05", "2008-04-05", "2007-07-05", "2008-04-04", 9),
    ("2022-07-20", "2023-01-01", "2022-07-20", "2022-12-31", None),
    ("2022-02-25", "2023-01-01", "2022-02-25", "2022-12-31", None),
])
def test_reference_period(hired, due, start, end, months) -> None:
    first, last = (date.fromisoformat(due) - timedelta(days=days) for days in (365, 1))
    case = dict(payment_period_start=first.isoformat(), payment_period_end=last.isoformat(), contract_due_date=due,
                employment_start_date=hired, full_month_wages_cents=None, reference_wages_cents=700_001)
    dates = dict(reference_period_start=start, reference_period_end=end)
    if months is None:
        refuse(EOY, "whole number of calendar months", **case, **dates)
        return
    r = execute_tool(TOOL, {k: v for k, v in {**EOY, **case, **dates}.items() if v is not None})
    assert r["full_month_wages_cents"] == 700_001 // months
    for key in dates:
        for move in (-1, 1):
            other = (date.fromisoformat(dates[key]) + timedelta(days=move)).isoformat()
            refuse(EOY, "does not fit the due day", **case, **{**dates, key: other})


def test_reference_period_on_every_hiring_day() -> None:
    def later(day: date, months: int) -> date | None:
        """The same day number that many months later, if that month has it."""
        month = day.month - 1 + months
        try:
            return day.replace(year=day.year + month // 12, month=month % 12 + 1)
        except ValueError:
            return None

    counted = 0
    for due in (date(2026, 3, 1), date(2026, 2, 28), date(2025, 12, 31), date(2026, 4, 30), date(2026, 5, 15)):
        for days in range(1, 365):
            hired = due - timedelta(days=days)
            case = dict(payment_period_start=(due - timedelta(days=365)).isoformat(), employment_start_date=hired.isoformat(),
                        payment_period_end=(due - timedelta(days=1)).isoformat(), contract_due_date=due.isoformat(),
                        full_month_wages_cents=None, reference_wages_cents=12_300_000,
                        reference_period_start=hired.isoformat(), reference_period_end=(due - timedelta(days=1)).isoformat(),
                        contract_pro_rata_cents=1)
            months = [m for m in range(1, 12) if later(hired, m) == due]
            if not months:
                refuse(EOY, "not clearly a whole number", **case)
                continue
            r = run(EOY, **case)
            assert r["three_month_gate_met"] is (months[0] >= 3)
            if months[0] >= 3:
                assert r["full_month_wages_cents"] == 12_300_000 // months[0]
            counted += 1
    assert counted == 11 + 11 + 6 + 10 + 11  # Six other months have a 31st, and February has no 30th.


def test_reference_period_must_be_before_the_due_day() -> None:
    wages = dict(full_month_wages_cents=None, reference_wages_cents=12_000_000)
    refuse(EOY, "2025-12-31 to 2026-12-30 or 2025-12-01 to 2026-11-30", **WHOLE, **wages,
           reference_period_start="2026-01-01", reference_period_end="2026-12-31")
    # Hired on 1 July: a year of wages does not exist.
    refuse(EOY, "Expected: 2026-07-01 to 2026-12-31", **wages, employment_start_date="2026-07-01",
           contract_due_date="2027-01-01", reference_period_start="2026-01-01", reference_period_end="2026-12-31")
    refuse(EOY, "none before the due day", **wages, contract_due_date="2026-03-01",
           reference_period_start="2026-02-01", reference_period_end="2026-02-28")


def test_due_dates() -> None:
    for base, amount in ((WHOLE, dict(contract_amount_cents=700)), ({}, dict(contract_pro_rata_cents=700))):
        section = "11E" if base else "11F"
        usual = "11E(1)" if base else "11F(3)(b)"
        r = run(EOY, **base)
        assert (r["due_date"], r["due_section"], r["pay_by_date"]) == ("2026-12-31", usual, "2027-01-07")
        assert "employment_note" not in r
        for day in ("2026-12-20", "2027-01-31"):
            r = run(EOY, **base, contract_due_date=day)
            assert (r["due_date"], r["due_section"]) == (day, usual)
            assert ("employment_note" in r) is (day > "2026-12-31")
        left = dict(contract_due_date="2027-01-31", termination="employee")
        for day, due, part in (("2027-01-01", "2027-01-01", True), ("2027-01-15", "2027-01-15", True),
                               ("2027-01-30", "2027-01-30", True), ("2027-01-31", "2027-01-31", False)):
            r = run(EOY, **base, **left, employment_end_date=day)
            assert (r["due_date"], r["due_section"]) == (due, section + ("(2)" if base else "(4)") if part else usual)
        r = run(EOY, **base, **left, **amount, employment_end_date="2027-01-15", profits_ascertained_date="2027-04-30")
        assert (r["due_date"], r["pay_by_date"], r["end_of_year_payment_cents"]) == ("2027-04-30", "2027-05-07", 700)
        # A full month's wages is not worked out from profits.
        refuse(EOY, "A full month's wages is not one", **base, **left, employment_end_date="2027-01-15",
               profits_ascertained_date="2027-04-30")
        refuse(EOY, "before the contract ended", **base, **left, **amount, employment_end_date="2027-01-15",
               profits_ascertained_date="2027-01-14")
        refuse(EOY, "only matters if", **base, **amount, profits_ascertained_date="2027-04-30")
    refuse(EOY, "contract_due_date is before", **WHOLE, contract_due_date="2025-12-31")
    refuse(EOY, "contract_due_date is before", contract_due_date="2026-02-28")
    assert run(EOY, contract_due_date="2026-03-01")["due_date"] == "2026-03-01"


def test_contract_that_ends_with_the_period() -> None:
    # s. 11E(2) needs a termination after the period, so the contract's date stands. s. 11F(3)(a) covers its last day.
    ends = dict(employment_end_date="2026-12-31", termination="employer", contract_due_date="2027-01-15")
    r = run(EOY, **WHOLE, **ends)
    assert (r["due_date"], r["due_section"], r["pay_by_date"]) == ("2027-01-15", "11E(1)", "2027-01-22")
    refuse(EOY, "only matters if", **WHOLE, **ends, contract_amount_cents=1, profits_ascertained_date="2027-02-15")
    r = run(EOY, **ends)
    assert (r["due_date"], r["due_section"], r["pay_by_date"]) == ("2026-12-31", "11F(3)(a)", "2027-01-07")
    r = run(EOY, contract_pro_rata_cents=5, termination="employer", employment_end_date="2026-09-30",
            profits_ascertained_date="2026-10-15")
    assert (r["due_date"], r["due_section"], r["pay_by_date"]) == ("2026-10-15", "11F(3)(a)", "2026-10-22")
    # The whole year's amount does not set the part payment (s. 11F(2)), so it is not one worked out from profits here.
    refuse(EOY, "A full month's wages is not one", contract_amount_cents=5, termination="employer",
           employment_end_date="2026-09-30", profits_ascertained_date="2026-10-15")


def test_supported_period_limits() -> None:
    for days, ok in ((399, True), (400, True), (401, False)):
        end = (date(2026, 1, 1) + timedelta(days=days - 1)).isoformat()
        if ok:
            assert run(EOY, payment_period_end=end)["payment_period_days"] == days
        else:
            refuse(EOY, "1 to 400 days", payment_period_end=end)
    old = dict(payment_period_start="2006-07-01", payment_period_end="2007-06-30", employment_start_date="2006-01-01")
    refuse(EOY, "2007-07-13", **old, contract_due_date="2007-07-12")
    for day in ("2007-07-13", "2007-07-14"):
        assert run(EOY, "tier1_official_vectors", **old, contract_due_date=day)["due_date"] == day
    # A result of no payment is held to the same limit: s. 11F(1B) dates from 2001.
    refuse(EOY, "2007-07-13", payment_period_start="2000-01-01", payment_period_end="2000-12-31",
           employment_start_date="1999-01-01", employment_end_date="2000-09-30", termination="employee")


def test_lunar_year_is_the_default_period() -> None:
    no_dates = dict(payment_period_start=None, payment_period_end=None)
    r = run(EOY, **no_dates, lunar_year=2026)
    assert (r["payment_period_start"], r["payment_period_end"], r["payment_period_days"]) == ("2026-02-17", "2027-02-05", 354)
    assert len(r["fact_provenance"]) == 2
    r = run(EOY, **no_dates, lunar_year=2025, employment_start_date="2025-06-01")
    assert (r["payment_period_start"], r["payment_period_end"], r["payment_period_days"]) == ("2025-01-29", "2026-02-16", 384)
    assert "2025 and 2026 are available" in TOOLS[0]["inputSchema"]["properties"]["lunar_year"]["description"]
    for year in (2024, 2027):
        refuse(EOY, "outside the pinned", **no_dates, lunar_year=year)
    refuse(EOY, "or lunar_year alone", lunar_year=2026)
    refuse(EOY, "or lunar_year alone", **no_dates)
    refuse(EOY, "or lunar_year alone", payment_period_end=None)


def test_payments_outside_part_iia() -> None:
    assert run(EOY, has_continuous_contract=False)["section"] == "11B(1)"
    assert run(EOY, discretion_term="written")["result"] == "not_covered"
    # s. 11AA: what the employer says does not displace the presumption, except for contracts made before 27 June 1997.
    assert run(EOY, discretion_term="unwritten")["result"] == "pro_rata"
    old = dict(discretion_term="unwritten", employment_start_date="1997-07-01")
    assert run(EOY, **old, contract_date="1997-06-27")["result"] == "full"
    assert run(EOY, "tier1_official_vectors", **old, contract_date="1997-06-26")["result"] == "undetermined"
    assert run(EOY, "tier1_official_vectors", discretion_term="unclear")["result"] == "undetermined"
    r = run(EOY, annual_payment_agreed=False)
    assert (r["result"], r["section"]) == ("not_covered", "11A(1)")


def test_no_statutory_payment_still_points_to_the_contract() -> None:
    for case in (dict(employment_end_date="2026-10-31", termination="employee"), dict(discretion_term="written"),
                 dict(employment_start_date="2026-11-01")):
        r = run(EOY, **case, contract_pro_rata_cents=1_000_000)
        assert r["contract_amounts_not_used"] == ["contract_pro_rata_cents"] and "end_of_year_payment_cents" not in r
        assert "may give more" in r["contract_note"] and "contract_amounts_not_used" not in run(EOY, **case)
    # Contradictory fields are rejected even if nothing would be payable.
    refuse(EOY, "only for part", **WHOLE, contract_pro_rata_cents=5, has_continuous_contract=False)
    refuse(EOY, "does not fit", full_month_wages_cents=None, reference_wages_cents=5, discretion_term="written",
           reference_period_start="2026-01-01", reference_period_end="2026-12-31")


def test_months_from_a_day_the_last_month_lacks() -> None:
    # 30 November plus 3 months ends on 28 February on the stricter count and 27 February on the other.
    period = dict(payment_period_start="2025-07-01", payment_period_end="2026-06-30", employment_start_date="2025-11-30",
                  termination="employer")
    assert run(EOY, **period, employment_end_date="2026-02-26")["three_month_gate_met"] is False
    assert run(EOY, "tier1_official_vectors", **period, employment_end_date="2026-02-27")["three_month_gate_met"] is False
    assert run(EOY, **period, employment_end_date="2026-02-28")["three_month_gate_met"] is True
    # The same with probation to 30 April: 1 March to 31 May, or 28 February to 27 May.
    trial = dict(probation_end_date="2026-04-30")
    assert run(EOY, "tier1_official_vectors", **period, **trial, employment_end_date="2026-05-28")["result"] == "not_payable"
    # A resignation is not payable on either count, so there is nothing to warn about.
    r = run(EOY, **period | dict(termination="employee"), employment_end_date="2026-02-27")
    assert r["section"] == "11F(1B)"


def test_probation_that_runs_into_the_payment_period() -> None:
    # Hired on 1 November with 6 months of probation. Leaving out the first 3 months of the employment leaves February to
    # April. Leaving out the first 3 months of probation in 2026 would leave April only.
    case = dict(employment_start_date="2025-11-01", probation_end_date="2026-04-30", termination="employer")
    r = run(EOY, "tier1_official_vectors", **case, employment_end_date="2026-04-30")
    assert (r["qualifying_service_from"], r["end_of_year_payment_cents"]) == ("2026-02-01", 1_200_000)
    assert run(EOY, "tier1_official_vectors", **case, employment_end_date="2026-06-29")["result"] == "pro_rata"
    assert run(EOY, **case, employment_end_date="2026-06-30")["result"] == "pro_rata"
    assert run(EOY, **case, employment_end_date="2026-04-29")["result"] == "not_payable"


def _three_months_end(first: date) -> date:
    """Last day of 3 whole calendar months from `first`, that day included, found by walking day by day."""
    count, day = 0, first
    while True:
        tomorrow = day + timedelta(days=1)
        month_length = (date(day.year + day.month // 12, day.month % 12 + 1, 1) - timedelta(days=1)).day
        in_later_month = (day.year, day.month) != (first.year, first.month)
        if tomorrow.day == first.day or (in_later_month and day.day == month_length < first.day):
            count += 1
        if count == 3:
            return day
        day = tomorrow


def _due(case: dict, end: date, left: date | None) -> str:
    """Due day of someone employed until the period ends: the contract's day, or an earlier end after the period."""
    term = case["contract_due_date"]
    if term and left and left > end:
        return min(term, left.isoformat())
    return term or end.isoformat()


def test_pro_rata_against_a_day_by_day_count() -> None:
    rng = random.Random(171)
    seen = set()
    for _ in range(1500):
        begin = date(2024, 1, 1) + timedelta(days=rng.randrange(700))
        end = begin + timedelta(days=rng.choice((353, 364, 365, 383)))
        hired = begin + timedelta(days=rng.randint(-60, 330))
        if hired > end:
            continue
        probation = hired + timedelta(days=rng.randint(0, 150)) if rng.random() < 0.6 else None
        left = hired + timedelta(days=rng.randint(60, 260)) if rng.random() < 0.7 else None
        if left and left < begin:
            continue
        case = dict(payment_period_start=begin.isoformat(), payment_period_end=end.isoformat(),
                    employment_start_date=hired.isoformat(), full_month_wages_cents=rng.randint(1, 10**8),
                    probation_end_date=probation and probation.isoformat(), employment_end_date=left and left.isoformat(),
                    termination=left and rng.choice(TERMINATIONS),
                    contract_due_date=rng.choice((None, (end + timedelta(days=rng.randint(-20, 60))).isoformat())))
        if case["contract_due_date"] and case["contract_due_date"] < hired.isoformat():
            continue
        r = execute_tool(TOOL, {k: v for k, v in {**EOY, **case}.items() if v is not None})
        days = [begin + timedelta(days=i) for i in range((end - begin).days + 1)]
        worked = [d for d in days if d >= hired and (left is None or d <= left)]
        if len(worked) == len(days):
            assert r["result"] == "full" and r["end_of_year_payment_cents"] == case["full_month_wages_cents"]
            assert r["due_date"] == _due(case, end, left), case
            seen.add("full")
            continue
        # A day of probation is left out if it is in the first 3 whole months of the employment.
        cap = _three_months_end(hired)
        counted = [d for d in worked if not (probation and d <= probation and d <= cap)]
        met = bool(counted) and _three_months_end(counted[0]) <= counted[-1]
        assert r["three_month_gate_met"] is met, case
        if left and left <= end and case["termination"] in ("employee", "employer_summary_s9"):
            assert (r["result"], r["section"]) == ("not_payable", "11F(1B)"), case
            seen.add("1B")
            continue
        # The other reading of s. 11F(1A): up to 3 months of the probation that falls in the payment period.
        cap = _three_months_end(worked[0])
        other = [d for d in worked if not (probation and d <= probation and d <= cap)]
        if met != (bool(other) and _three_months_end(other[0]) <= other[-1]):
            assert r["verification_tier"] == "tier1_official_vectors", case
            seen.add("probation")
        seen.add(met)
        if met:
            assert r["due_date"] == (left.isoformat() if left and left <= end else _due(case, end, left)), case
            share = Fraction(len(worked), len(days))
            assert r["end_of_year_payment_cents"] == int(case["full_month_wages_cents"] * share), case
    assert seen == {"full", "1B", "probation", True, False}


# --- Deductions ------------------------------------------------------------------------------------


def test_damage_limits() -> None:
    def permitted(*cases, wages=2_000_000):
        return run(WAGES, wages_payable_cents=wages, damage_cases=list(cases))["damage_permitted_cents"]

    for loss, expected in ((29_999, 29_999), (30_000, 30_000), (30_001, 30_000), (5_000_000, 30_000)):
        assert permitted(dict(loss_cents=loss)) == expected
    # HK$300 is for the case, not for each wage period.
    for earlier, expected in ((10_000, 20_000), (30_000, 0), (40_000, 0)):
        assert permitted(dict(loss_cents=5_000_000, already_deducted_cents=earlier)) == expected
    assert permitted(dict(loss_cents=20_000, already_deducted_cents=15_000)) == 5_000
    for cases, over in (([(20_000, 40_000)], 20_000), ([(20_000, 20_000), (90_000, 30_001)], 1), ([(90_000, 30_000)], 0)):
        r = run(WAGES, damage_cases=[dict(loss_cents=a, already_deducted_cents=b) for a, b in cases])
        assert (r["damage_over_deducted_earlier_cents"], r["damage_permitted_cents"]) == (over, 0)
    # A proposed deduction: within the limit if it is no more than HK$300 and the rest of the loss.
    for loss, earlier, claim, expected in ((90_000, 0, 30_000, 30_000), (90_000, 0, 30_001, 30_000), (90_000, 0, 0, 0),
                                           (90_000, 10_000, 20_000, 20_000), (90_000, 10_000, 20_001, 20_000),
                                           (20_000, 5_000, 15_000, 15_000), (20_000, 5_000, 15_001, 15_000)):
        r = run(WAGES, damage_cases=[dict(loss_cents=loss, already_deducted_cents=earlier, claimed_cents=claim)])
        assert (r["damage_permitted_cents"], r["excess_deductions_cents"]) == (expected, claim - expected)
        assert r["within_limits"] is (claim == expected)
        assert r["damage_per_case_limits_cents"] == [min(loss, 30_000) - earlier]
    # Room left in one case cannot be used for another.
    assert permitted(dict(loss_cents=90_000, claimed_cents=10_000), dict(loss_cents=90_000, claimed_cents=50_000)) == 40_000
    twenty = [dict(loss_cents=30_000)] * 20
    assert permitted(*twenty) == 500_000
    assert permitted(*twenty[:16]) == 480_000
    assert permitted(*twenty[:4], wages=400_003) == 100_000


def test_advance_and_half_wages_limits() -> None:
    for asked, ok in ((499_999, 499_999), (500_000, 500_000), (500_001, 500_000)):
        r = run(WAGES, advance_recovery_cents=asked)
        assert r["advance_recovery_permitted_cents"] == ok and r["within_limits"] is (asked == ok)
    for head in HEADS:
        r = run(WAGES, **{head: 50_000})
        assert (r["permitted_deductions_cents"], r["wages_after_deductions_cents"]) == (50_000, 1_950_000)
        for asked in (999_999, 1_000_000, 1_000_001):
            r = run(WAGES, **{head: asked})
            assert r["permitted_deductions_cents"] == min(asked, 1_000_000)
            assert r["excess_deductions_cents"] == max(0, asked - 1_000_000)
        assert run(WAGES, **{head: 1_500_000}, over_half_approved=True)["permitted_deductions_cents"] == 1_500_000
    # Approval lifts only the one-half limit.
    r = run(WAGES, advance_recovery_cents=900_000, loan_cents=900_000, over_half_approved=True)
    assert r["permitted_deductions_cents"] == 1_400_000


def test_absence_and_maintenance_are_outside_the_half_limit() -> None:
    r = run(WAGES, loan_cents=1_000_000, maintenance_order_cents=900_000)
    assert r["within_limits"] and r["maintenance_order_payable_cents"] == 900_000 and r["wages_after_deductions_cents"] == 100_000
    r = run(WAGES, loan_cents=1_000_000, maintenance_order_cents=1_200_000)
    assert (r["maintenance_order_payable_cents"], r["maintenance_order_shortfall_cents"]) == (1_000_000, 200_000)
    # HK$4,000 of absence: the loan is within half of the wages on either reading, then only before the absence.
    assert run(WAGES, absence_cents=400_000, loan_cents=800_000)["within_limits"]
    r = run(WAGES, "tier1_official_vectors", absence_cents=400_000, loan_cents=900_000)
    assert r["permitted_deductions_cents"] == 900_000
    assert r["limits_after_absence"]["permitted_deductions_cents"] == 800_000
    # An advance on wages that absence has nearly used up: no head can take more than what is left.
    r = run(WAGES, "tier1_official_vectors", absence_cents=1_900_000, advance_recovery_cents=400_000)
    assert r["advance_recovery_permitted_cents"] == r["permitted_deductions_cents"] == 100_000
    assert r["limits_after_absence"]["advance_recovery_permitted_cents"] == 25_000
    refuse(WAGES, "cannot exceed", absence_cents=2_000_001)


def test_deductions_against_a_search_for_the_largest_lawful_total() -> None:
    # In steps of HK$10. Wages and absence are multiples of HK$40, so a quarter is a whole number of steps.
    rng, seen = random.Random(32), set()
    for _ in range(600):
        wages = 4 * rng.randint(0, 25)
        absence = min(wages, 4 * rng.choice((0, 0, rng.randint(0, 25))))
        cases = [(rng.randint(0, 40), rng.randint(0, 40)) for _ in range(rng.randint(0, 2))]
        advance, order, approved = rng.randint(0, 30), rng.randint(0, 60), rng.random() < 0.3
        heads = {head: rng.randint(0, 20) for head in rng.sample(HEADS, rng.randint(0, 2))}
        case = {**WAGES, "wages_payable_cents": wages * 1000, "absence_cents": absence * 1000, "over_half_approved": approved,
                "advance_recovery_cents": advance * 1000, "maintenance_order_cents": order * 1000,
                **{head: value * 1000 for head, value in heads.items()}}
        claims = [rng.choice((None, rng.randint(0, 40))) for _ in cases]  # None: the rest of the loss.
        if cases:
            case["damage_cases"] = [
                dict(loss_cents=a * 1000, already_deducted_cents=b * 1000, **({} if c is None else dict(claimed_cents=c * 1000)))
                for (a, b), c in zip(cases, claims, strict=True)
            ]
        claims = [max(0, a - b) if c is None else c for (a, b), c in zip(cases, claims, strict=True)]
        damage = sum(len([x for x in range(1, c + 1) if x + b <= min(a, 30)]) for (a, b), c in zip(cases, claims, strict=True))
        others, claimed = sum(heads.values()), sum(claims)
        r = execute_tool(TOOL, case)
        for base, got in ((wages, r), (wages - absence, r.get("limits_after_absence", r))):
            lawful = [(d, a, o) for d in range(damage + 1) for a in range(advance + 1) for o in range(others + 1)
                      if 4 * d <= base and 4 * a <= base and d + a + o + absence <= wages
                      and (approved or 2 * (d + a + o) <= base)]
            total = max(map(sum, lawful))
            paid = max(x for x in range(order + 1) if x + total + absence <= wages)
            assert [got[key] for key in (
                "damage_permitted_cents", "advance_recovery_permitted_cents", "permitted_deductions_cents",
                "excess_deductions_cents", "maintenance_order_payable_cents", "maintenance_order_shortfall_cents",
                "wages_after_deductions_cents",
            )] == [1000 * x for x in (
                max(d for d, _, _ in lawful), max(a for _, a, _ in lawful), total, claimed + advance + others - total,
                paid, order - paid, wages - absence - total - paid,
            )], case
            assert got["within_limits"] is (total == claimed + advance + others)
        seen.add((approved, "limits_after_absence" in r))
        assert (r["verification_tier"] == "tier1_official_vectors") is ("limits_after_absence" in r)
    assert len(seen) == 4


# --- Late wages ------------------------------------------------------------------------------------


@pytest.mark.parametrize(("due", "within", "extended"), [
    ("2026-01-31", "2026-02-28", None), ("2024-01-31", "2024-02-29", None),
    ("2026-02-28", "2026-03-28", None),  # A Saturday that is not a holiday.
    ("2026-12-31", "2027-01-31", "2027-02-01"),  # Sunday.
    ("2026-04-01", "2026-05-01", "2026-05-02"),  # Labour Day.
])
def test_late_wage_days(due, within, extended) -> None:
    start = date.fromisoformat(due)  # The 7th day after each of these is a working day.
    # The pinned holidays start in 2025.
    tier = "tier1_official_vectors" if due < "2025" or extended else "tier3_lean4_proved"
    for days in range(0, 45):
        day = start + timedelta(days=days)
        for key in ("as_of_date", "paid_date"):
            r = run(LATE, tier, **{"due_date": due, "as_of_date": None, key: day.isoformat()})
            assert r["interest_payable"] is (days > 7)
            assert r["interest_days_so_far"] == (days if days > 7 else 0)
            assert r["interest_from"] == (due if days > 7 else None)
            assert (r["last_day_within_one_month"], r.get("last_day_if_month_is_extended")) == (within, extended)
            assert r["unpaid_after_one_month"] is (day.isoformat() > within)


def test_seventh_day_on_a_holiday_or_severe_weather_day() -> None:
    moved = 0
    for i in range(365):
        seventh = date(2026, 1, 1) + timedelta(days=i)
        due, last = (seventh - timedelta(days=7)).isoformat(), moved_on(seventh)
        moved += last != seventh
        month = one_month(date.fromisoformat(due))
        for basis in ("wage_period_end", "contract_end"):
            tier = "tier1_official_vectors" if basis == "wage_period_end" and moved_on(month) != month else "tier3_lean4_proved"
            for days in (0, 1):  # In time on the last day, late on the next.
                paid = last + timedelta(days=days)
                r = run(LATE, tier, wages_basis=basis, due_date=due, as_of_date=None, paid_date=paid.isoformat())
                assert (r["seventh_day"], r["pay_by_date"]) == (seventh.isoformat(), last.isoformat())
                assert r["interest_payable"] is bool(days) and ("severe_weather_note" in r) is bool(days)
                assert r["interest_days_so_far"] == (days and (paid - date.fromisoformat(due)).days)
        if due >= "2026-03-01":
            r = run(EOY, contract_due_date=due)
            assert (r["due_date"], r["pay_by_date"]) == (due, last.isoformat())
            assert "severe_weather_note" in r
            assert "severe_weather_note" not in run(EOY, contract_due_date=due, severe_weather_dates=[])
    assert moved == 69  # 52 Sundays and 17 other holidays.
    # Good Friday to the day after Easter Monday, then two days of warnings.
    for closed, last in (([], "2026-04-08"), (["2026-04-08"], "2026-04-09"), (["2026-04-09", "2026-04-08"], "2026-04-10"),
                         (["2026-04-09"], "2026-04-08"), (["2026-04-02"], "2026-04-08")):
        assert moved_on(date(2026, 4, 3), frozenset(closed)).isoformat() == last
        r = run(LATE, due_date="2026-03-27", as_of_date="2026-04-20", severe_weather_dates=closed)
        assert r["pay_by_date"] == last and r["interest_days_so_far"] == 24 and "severe_weather_note" not in r


def test_one_month_that_ends_on_a_holiday_or_severe_weather_day() -> None:
    # Li Tat Kong v Official Receiver, CACV 220/2000, para. 29: Cap. 1 s. 71(1)(b) extends periods of days, not months.
    moved = 0
    for i in range(335):  # Due on 31 December 2025 to 30 November 2026: every month that ends in 2026.
        due = date(2025, 12, 31) + timedelta(days=i)
        month = one_month(due)
        extended = moved_on(month)
        moved += extended != month
        for days in (0, 1):
            r = run(LATE, "tier1_official_vectors" if extended != month else "tier3_lean4_proved", due_date=due.isoformat(),
                    as_of_date=(month + timedelta(days=days)).isoformat())
            assert r["last_day_within_one_month"] == month.isoformat() and r["unpaid_after_one_month"] is bool(days)
            assert r.get("last_day_if_month_is_extended") == (extended.isoformat() if extended != month else None)
    assert moved > 60
    # Saturday 28 February 2026, then Sunday; and Sunday 31 January 2027.
    for due, closed, extended in (("2026-01-31", [], None), ("2026-01-31", ["2026-02-27"], None),
                                  ("2026-01-31", ["2026-02-28"], "2026-03-02"), ("2026-12-31", [], "2027-02-01"),
                                  ("2026-12-31", ["2027-02-01"], "2027-02-02")):
        r = run(LATE, "tier1_official_vectors" if extended else "tier3_lean4_proved", due_date=due, as_of_date="2027-02-01",
                severe_weather_dates=closed)
        assert r.get("last_day_if_month_is_extended") == extended and r["unpaid_after_one_month"]


def test_dates_outside_the_pinned_holidays_step_down() -> None:
    for basis, due, tier in (
        ("contract_end", "2024-12-24", "tier1_official_vectors"), ("contract_end", "2024-12-25", "tier3_lean4_proved"),
        ("contract_end", "2027-12-24", "tier3_lean4_proved"), ("contract_end", "2027-12-25", "tier1_official_vectors"),
        # The month in s. 10A ends later than the 7 days.
        ("wage_period_end", "2024-12-24", "tier1_official_vectors"), ("wage_period_end", "2024-12-25", "tier3_lean4_proved"),
        ("wage_period_end", "2027-11-30", "tier3_lean4_proved"), ("wage_period_end", "2027-12-01", "tier1_official_vectors"),
    ):
        r = run(LATE, tier, wages_basis=basis, due_date=due, as_of_date=due)
        assert r["holiday_coverage_complete"] is (tier == "tier3_lean4_proved")
    # The month ends on Thursday 30 December 2027. With warnings that day and the next, the later date would be in 2028.
    for closed, extended, covered in ((["2027-12-30"], "2027-12-31", True),
                                      (["2027-12-30", "2027-12-31"], "2028-01-01", False)):
        r = run(LATE, "tier1_official_vectors", due_date="2027-11-30", as_of_date="2027-12-20", severe_weather_dates=closed)
        assert (r["last_day_if_month_is_extended"], r["holiday_coverage_complete"]) == (extended, covered)
    assert run(LATE, "tier1_official_vectors", due_date="2030-02-03", as_of_date="2030-02-11")["pay_by_date"] == "2030-02-11"


def test_wages_at_the_end_of_the_contract() -> None:
    r = run(LATE, wages_basis="contract_end", as_of_date="2026-06-30")
    assert r["interest_payable"] and "unpaid_after_one_month" not in r
    for paid, days in (("2026-02-07", 0), ("2026-02-08", 8)):
        assert run(LATE, wages_basis="contract_end", as_of_date=None, paid_date=paid)["interest_days_so_far"] == days
    refuse(LATE, "1997-06-27", due_date="1997-06-26")
    for due, days in (("1997-06-27", 8), ("1997-06-28", 7)):
        r = run(LATE, "tier1_official_vectors", due_date=due, as_of_date=None, paid_date="1997-07-05")
        assert r["interest_days_so_far"] == (days if days > 7 else 0)
    refuse(LATE, "either paid_date or as_of_date", paid_date="2026-02-01")
    refuse(LATE, "either paid_date or as_of_date", as_of_date=None)
    assert run(LATE, paid_date="2026-01-25", as_of_date=None)["interest_payable"] is False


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
    assert not [k for k, spec in schema["properties"].items() if "default" in spec]
    assert schema["additionalProperties"] is False and schema["properties"]["damage_cases"]["maxItems"] == 200
    assert TOOL in execute_tool("hk_rules_manifest", {"pack": "statutes"})["tools"]
    for case in (EOY, WAGES, LATE):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        assert set(schema["required"]) <= case.keys()
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    properties = TOOLS[0]["inputSchema"]["properties"]
    whole = {**EOY, "employment_start_date": "2020-01-01"}
    for base in (EOY, WAGES, LATE):
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
        for other in (EOY, WAGES, LATE):
            if other is not base:
                reject({**other, **base})
    for key, spec in properties.items():
        base = next((b for b in (EOY, WAGES, LATE) if key in b), None) or (
            WAGES if key in {*HEADS, "absence_cents", "damage_cases", "advance_recovery_cents",
                             "maintenance_order_cents", "over_half_approved"} else LATE if key == "paid_date" else whole)
        bad = {"integer": (True, -1, 1.0, "1", None, 10**15 + 1), "boolean": (0, 1, "true", None),
               "array": ([], {}, [1], [{}], [{"loss_cents": -1}], [{"loss_cents": 1, "x": 1}], [{"loss_cents": 1}] * 201, None),
               "string": ("", 1, True, None, "2026-02-30", "2026-1-01", " 2026-01-01")}[spec["type"]]
        if key == "severe_weather_dates":
            base = LATE
            bad = ({}, "2026-01-01", [1], [None], ["2026-02-30"], ["2026-1-01"], ["2026-01-01"] * 65, None)
            assert client.post(f"/v1/eval/{TOOL}", json={**base, key: ["2026-01-01"] * 64}).status_code == 200
            reject({**WAGES, key: []})
        for value in bad:
            reject({**base, key: value})
    reject({**WAGES, "damage_cases": [{"loss_cents": 30_000, "already_deducted_cents": None}]})
    reject({**WAGES, "damage_cases": [{"loss_cents": None}]})
    for claim in (None, -1, 1.0, "1", True, 10**15 + 1):
        reject({**WAGES, "damage_cases": [{"loss_cents": 30_000, "claimed_cents": claim}]})
    for bad in (
        dict(termination="employer"), dict(employment_end_date="2026-12-01"), dict(employment_start_date="2027-01-01"),
        dict(employment_end_date="2026-02-28", termination="employer"), dict(probation_end_date="2026-02-28"),
        dict(contract_date="2026-03-02"), dict(payment_period_end="2025-12-31"), dict(payment_period_end="2027-02-05"),
        dict(reference_period_start="2025-12-01"), dict(contract_amount_cents=0), dict(contract_pro_rata_cents=0),
        dict(payment_period_start="2006-01-01", payment_period_end="2006-12-31", employment_start_date="2006-01-01"),
    ):
        reject({**EOY, **bad})
