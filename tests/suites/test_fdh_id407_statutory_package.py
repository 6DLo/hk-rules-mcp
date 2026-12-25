"""Foreign domestic helpers: ID 407, Cap. 57 and Cap. 57A. Expected results are worked out from the announcements, the contract
and the text of the Ordinances, not from the module."""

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
from hk_rules_mcp.rules.fdh_id407_statutory_package import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_fdh_contract_eval"
NAME = "fdh_id407_statutory_package.json"
TIER1, TIER2, TIER3 = "tier1_official_vectors", "tier2_boundary_swept", "tier3_lean4_proved"
CONTRACT = dict(mode="contract_check", signed_date="2026-10-03", contract_wages_cents=522_000, food_provided=True,
                lives_in_free_of_charge=True)
END = dict(mode="end_of_contract", reason="ended_by_employer", redundancy=False, employed_since="2025-06-01",
           last_day="2026-06-30", last_month_wages_cents=522_000, travel_days=1)
FEE = dict(mode="agency_fee", first_month_wages_cents=522_000, charged_to_helper_cents=52_200)
# From five announcements: first signing date, wage, food allowance, and last arrival date for contracts signed before it.
ANNOUNCED = [
    ("2022-10-01", 473_000, 119_600, "2022-10-28"), ("2023-09-30", 487_000, 123_600, "2023-10-27"),
    ("2024-09-28", 499_000, 123_600, "2024-10-25"), ("2025-09-30", 510_000, 123_600, "2025-10-27"),
    ("2026-10-03", 522_000, 123_600, "2026-10-30"),
]


def shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def run(base: dict, tier: str = TIER3, drop: str = "", **changes) -> dict:
    case = {k: v for k, v in {**base, **changes}.items() if k not in drop.split()}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier and ("verification_scope_note" in r) is (
        tier == TIER1 and r.get("schedule_coverage_complete", True)), (case, r)
    if tier == TIER3:
        assert r["lean_theorems"], (case, r)
    else:
        assert r["lean_theorems"] == [], (case, r)
    return r


def refuse(base: dict, match: str, drop: str = "", **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if k not in drop.split()})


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


# --- The contract ----------------------------------------------------------------------------------


@pytest.mark.parametrize("i", range(5))
def test_minimums_on_each_signing_date(i) -> None:
    start, wage, food, _ = ANNOUNCED[i]
    last = shift(ANNOUNCED[i + 1][0], -1) if i < 4 else "2027-09-27"
    for day in (start, last):
        r = run(CONTRACT, signed_date=day, contract_wages_cents=wage, food_provided=False, food_allowance_cents=food)
        assert (r["minimum_wage_cents"], r["minimum_food_allowance_cents"], r["meets_minimums"]) == (wage, food, True)
        low = run(CONTRACT, signed_date=day, contract_wages_cents=wage - 1)
        assert (low["wage_shortfall_cents"], low["meets_minimums"]) == (1, False)
        hungry = run(CONTRACT, signed_date=day, contract_wages_cents=wage, food_provided=False, food_allowance_cents=food - 1)
        assert (hungry["food_allowance_shortfall_cents"], hungry["wage_shortfall_cents"]) == (1, 0)
        assert hungry["meets_minimums"] is False
    if i:
        # The day before an increase, the old wage is enough. On the day, it is not.
        old = ANNOUNCED[i - 1][1]
        assert run(CONTRACT, signed_date=shift(start, -1), contract_wages_cents=old)["meets_minimums"] is True
        assert run(CONTRACT, signed_date=start, contract_wages_cents=old)["wage_shortfall_cents"] == wage - old


def test_food() -> None:
    fed = run(CONTRACT)
    assert (fed["minimum_food_allowance_cents"], fed["food_allowance_shortfall_cents"]) == (123_600, 0)
    # An allowance that the contract states has to reach the minimum even if food is provided.
    assert run(CONTRACT, food_allowance_cents=123_600)["meets_minimums"] is True
    assert run(CONTRACT, food_allowance_cents=123_599)["food_allowance_shortfall_cents"] == 1
    # A generous wage does not make up for a missing food allowance.
    none = run(CONTRACT, contract_wages_cents=900_000, food_provided=False, food_allowance_cents=0)
    assert (none["food_allowance_shortfall_cents"], none["meets_minimums"]) == (123_600, False)
    # Nor does a generous allowance make up for a low wage.
    low = run(CONTRACT, contract_wages_cents=500_000, food_provided=False, food_allowance_cents=200_000)
    assert (low["wage_shortfall_cents"], low["meets_minimums"]) == (22_000, False)
    refuse(CONTRACT, "Supply food_allowance_cents if food_provided is false", food_provided=False)


@pytest.mark.parametrize("i", range(1, 5))
def test_arrival_at_immigration(i) -> None:
    start, _, _, deadline = ANNOUNCED[i]
    old = dict(CONTRACT, signed_date=shift(start, -1), contract_wages_cents=ANNOUNCED[i - 1][1])

    def status(tier=TIER3, **changes):
        r = run(old, tier, **changes)
        return r["submission_status"], r["submission_deadline"]

    assert status(immigration_received_date=shift(start, -1)) == ("no_deadline", None)
    assert status(immigration_received_date=start) == status(immigration_received_date=deadline) == ("in_time", deadline)
    assert status(TIER1, immigration_received_date=shift(deadline, 1)) == ("late", deadline)
    # The wage was right for the signing date either way (clause 5(a)).
    assert run(old, TIER1, immigration_received_date=shift(deadline, 1))["meets_minimums"] is True
    # A contract that already pays the new minimum has nothing to lose.
    assert status(immigration_received_date=shift(deadline, 1), contract_wages_cents=ANNOUNCED[i][1]) == (
        "late_but_meets_current_minimums", deadline)


def test_arrival_details() -> None:
    # The food allowance also rose in 2023, so the old one keeps a late contract below the current minimums.
    late = dict(CONTRACT, signed_date="2023-09-29", contract_wages_cents=487_000, food_provided=False,
                immigration_received_date="2023-10-28")
    assert run(late, TIER1, food_allowance_cents=119_600)["submission_status"] == "late"
    assert run(late, food_allowance_cents=123_600)["submission_status"] == "late_but_meets_current_minimums"
    # The first increase after signing sets the deadline, and the date of arrival sets the current minimum.
    r = run(CONTRACT, TIER1, signed_date="2024-01-02", contract_wages_cents=487_000, immigration_received_date="2025-10-01")
    assert (r["submission_deadline"], r["current_minimum_wage_cents"]) == ("2024-10-25", 510_000)
    assert run(CONTRACT, immigration_received_date="2026-12-01")["submission_status"] == "no_deadline"
    assert "submission_status" not in run(CONTRACT)
    refuse(CONTRACT, "before signed_date", immigration_received_date="2026-10-02")
    refuse(CONTRACT, "signed before 2022-10-01", signed_date="2022-09-30")


def test_living_in_and_exemptions() -> None:
    assert run(CONTRACT)["statutory_minimum_wage_applies"] is False
    out = run(CONTRACT, lives_in_free_of_charge=False)
    assert out["statutory_minimum_wage_applies"] is True and "hk_employment_eval" in out["minimum_wage_note"]
    # Sch. 1 Part 2 item 1 of Cap. 485 has no such condition.
    assert out["mpf_contributions_required"] is False and "Part 2 item 1" in out["mpf_note"]


def test_schedule_coverage() -> None:
    assert run(CONTRACT, signed_date="2027-09-27")["schedule_coverage_complete"] is True
    assert run(CONTRACT, TIER1, signed_date="2027-09-28")["schedule_coverage_complete"] is False
    assert run(CONTRACT, TIER1, immigration_received_date="2027-09-28")["schedule_coverage_complete"] is False


# --- Notice ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(("given", "ends"), [
    # s. 6(4): the day before the same date next month.
    ("2026-06-15", "2026-07-14"), ("2026-06-01", "2026-06-30"), ("2026-12-15", "2027-01-14"), ("2028-01-29", "2028-02-28"),
    # No such date next month, or given on the last day of a month: the last day of next month.
    ("2027-01-29", "2027-02-28"), ("2027-01-30", "2027-02-28"), ("2028-01-30", "2028-02-29"), ("2027-01-31", "2027-02-28"),
    ("2026-06-30", "2026-07-31"), ("2027-02-28", "2027-03-31"), ("2028-02-29", "2028-03-31"), ("2026-12-31", "2027-01-31"),
    ("2028-02-28", "2028-03-27"),
])
def test_a_month_of_notice(given, ends) -> None:
    full = run(END, notice_given_date=given, last_day=ends)
    assert (full["notice_ends"], full["pay_instead_of_notice_cents"], full["pay_instead_of_notice_from"]) == (ends, 0, None)
    assert run(END, TIER1, notice_given_date=given, last_day=shift(ends, 1))["pay_instead_of_notice_cents"] == 0
    short = run(END, TIER2, notice_given_date=given, notice_ends_on=ends, last_day=shift(ends, -1))
    days = (date.fromisoformat(ends) - date.fromisoformat(given)).days + 1
    assert abs(short["pay_instead_of_notice_cents"] - Fraction(522_000, days)) <= Fraction(1, 2)


def test_pay_instead_of_notice() -> None:
    def pay(**changes):
        r = run(END, TIER2 if "notice_ends_on" in changes else TIER3, **changes)
        return r["pay_instead_of_notice_cents"], r["pay_instead_of_notice_from"]

    assert pay() == (522_000, "employer")
    # s. 7(2): notice on 1 June runs to the 30th. Ending on the 20th leaves 10 of 30 days.
    june = dict(notice_given_date="2026-06-01", notice_ends_on="2026-06-30", last_day="2026-06-20")
    assert pay(**june) == (174_000, "employer")
    # s. 7(1A)(b): the average over 12 months.
    assert pay(average_monthly_wages_cents=510_000) == (510_000, "employer")
    assert pay(average_monthly_wages_cents=510_000, **june) == (170_000, "employer")
    helper = run(END, drop="redundancy", reason="ended_by_helper")
    assert (helper["pay_instead_of_notice_cents"], helper["pay_instead_of_notice_from"]) == (522_000, "helper")
    # What the helper owes is not part of what the employer pays.
    assert helper["employer_pays_cents"] == 10_000 and run(END)["employer_pays_cents"] == 532_000
    refuse(END, "within the employment", notice_given_date="2026-07-01")
    refuse(END, "within the employment", notice_given_date="2025-05-31")


def month_after(given: str) -> tuple[str, int]:
    """s. 6(4), one day at a time: the last day of a month of notice, and the days in it."""
    def month_end(d: date) -> bool:
        return (d + timedelta(days=1)).day == 1

    day = date.fromisoformat(given)
    walk, count = day, 1
    while True:
        after = walk + timedelta(days=1)
        in_next_month = (after.year, after.month) != (day.year, day.month)
        if in_next_month and after.day == day.day and not month_end(day):
            return walk.isoformat(), count
        walk, count = after, count + 1
        if in_next_month and month_end(walk):
            return walk.isoformat(), count


def test_notice_shorter_than_a_month() -> None:
    # Two weeks' notice on 1 June. s. 8A(1) gives the whole month, because s. 7(2) needs proper notice first.
    r = run(END, TIER1, notice_given_date="2026-06-01", notice_ends_on="2026-06-14", last_day="2026-06-14")
    assert (r["pay_instead_of_notice_cents"], r["payment_if_in_proportion_cents"]) == (522_000, 278_400)  # 16 of 30 days.
    assert (r["notice_is_long_enough"], r["notice_ends"], r["employer_pays_cents"]) == (False, "2026-06-30", 532_000)
    note = r["verification_scope_note"]
    for words in ("ended on 2026-06-14, but a month of notice ends on 2026-06-30", "a full month's wages (s. 8A(1))",
                  "may fit if the letter also offered pay for the rest of the month"):
        assert words in note
    # A helper who gives short notice owes it. It is not part of what the employer pays.
    helper = run(END, TIER1, drop="redundancy", reason="ended_by_helper", notice_given_date="2026-06-01",
                 notice_ends_on="2026-06-14", last_day="2026-06-14")
    assert (helper["pay_instead_of_notice_cents"], helper["pay_instead_of_notice_from"]) == (522_000, "helper")
    assert helper["employer_pays_cents"] == 10_000
    # One day short is still short. The amount in proportion is then one day's.
    r = run(END, TIER1, notice_given_date="2026-06-01", notice_ends_on="2026-06-29", last_day="2026-06-29")
    assert (r["pay_instead_of_notice_cents"], r["payment_if_in_proportion_cents"]) == (522_000, 17_400)
    # The average of 12 months is used, as it is without any notice (s. 7(1A)(b)).
    r = run(END, TIER1, average_monthly_wages_cents=510_000, notice_given_date="2026-06-01", notice_ends_on="2026-06-14",
            last_day="2026-06-14")
    assert (r["pay_instead_of_notice_cents"], r["payment_if_in_proportion_cents"]) == (510_000, 272_000)


def test_notice_whose_length_is_not_given() -> None:
    r = run(END, TIER1, notice_given_date="2026-06-01", last_day="2026-06-14")
    assert (r["pay_instead_of_notice_cents"], r["payment_if_notice_too_short_cents"]) == (278_400, 522_000)
    assert "notice_is_long_enough" not in r and "payment_if_in_proportion_cents" not in r
    assert "assumes that a full month of notice was given, to 2026-06-30" in r["verification_scope_note"]
    # Giving notice_ends_on, as the note says, settles it either way.
    assert run(END, TIER2, notice_given_date="2026-06-01", notice_ends_on="2026-06-30", last_day="2026-06-14")[
        "pay_instead_of_notice_cents"] == 278_400
    # Ending on the last day of the month fits a month of notice, worked in full.
    r = run(END, notice_given_date="2026-06-01", last_day="2026-06-30")
    assert r["pay_instead_of_notice_cents"] == 0 and "payment_if_notice_too_short_cents" not in r
    # Ending later does not: the notice may have been longer and cut short, or may have ended while the work went on.
    for last_day in ("2026-07-01", "2026-07-10"):
        r = run(END, TIER1, notice_given_date="2026-06-01", last_day=last_day)
        assert r["pay_instead_of_notice_cents"] == 0 and "payment_if_notice_too_short_cents" not in r
        for words in ("assumes that the notice ran to last_day", "sooner, on 2026-06-30", "a payment may be due: give notice_ends_on"):
            assert words in r["verification_scope_note"]
        # Giving the field settles it if the notice ended on last_day or later.
        assert run(END, TIER2, notice_given_date="2026-06-01", notice_ends_on=last_day, last_day=last_day)[
            "pay_instead_of_notice_cents"] == 0
        assert run(END, TIER1, notice_given_date="2026-06-01", notice_ends_on="2026-07-31", last_day=last_day)[
            "pay_instead_of_notice_cents"] is None


def test_notice_longer_than_a_month() -> None:
    long = dict(notice_given_date="2026-06-01", notice_ends_on="2026-07-31")
    done = run(END, TIER2, last_day="2026-07-31", **long)
    assert (done["pay_instead_of_notice_cents"], done["pay_instead_of_notice_from"], done["notice_is_long_enough"]) == (0, None, True)
    for last_day in ("2026-06-20", "2026-06-30", "2026-07-30"):
        r = run(END, TIER1, last_day=last_day, **long)
        assert (r["pay_instead_of_notice_cents"], r["pay_instead_of_notice_from"], r["employer_pays_cents"]) == (None, "employer", None)
        # Following the advice has to work: 30 June is refused if the last day is later.
        advice = {"2026-06-20": "use 2026-06-30 as notice_ends_on", "2026-06-30": "nothing is due"}.get(
            last_day, "it ended on 2026-06-30 and the work went on, so this tool cannot tell whether it still counts")
        assert "If the side that gave notice ended it early, a payment is due" in r["verification_scope_note"]
        assert f"If only a month of notice was meant, {advice}." in r["verification_scope_note"]
        assert "employer_pays_cents is null" in r["verification_scope_note"]
    helper = run(END, TIER1, drop="redundancy", reason="ended_by_helper", last_day="2026-06-20", **long)
    assert (helper["pay_instead_of_notice_cents"], helper["employer_pays_cents"]) == (None, 10_000)
    assert "employer_pays_cents" not in helper["verification_scope_note"]


def test_notice_dates_that_do_not_fit() -> None:
    refuse(END, "omit both", notice_ends_on="2026-06-30")
    refuse(END, "before last_day.*agreed to a later end.*simply went on", notice_given_date="2026-06-01", notice_ends_on="2026-06-29")
    for stated in ("2026-06-14", "2026-06-30", "2026-07-09"):  # Also after a month of notice would have ended.
        refuse(END, "before last_day", notice_given_date="2026-06-01", notice_ends_on=stated, last_day="2026-07-10")
    refuse(END, "before notice_given_date", notice_given_date="2026-06-01", notice_ends_on="2026-05-31")
    run(END, TIER1, notice_given_date="2026-06-01", notice_ends_on="2026-06-01", last_day="2026-06-01")
    for reason in ("dismissed_for_serious_misconduct", "helper_certified_permanently_unfit"):
        refuse(FIVE, f"notice_ends_on does not apply to {reason}", drop="redundancy", reason=reason, notice_ends_on="2026-05-31")
        refuse(FIVE, f"notice_given_date and notice_ends_on do not apply to {reason}", drop="redundancy", reason=reason,
               notice_given_date="2026-05-01", notice_ends_on="2026-05-31")
    text = TOOLS[0]["inputSchema"]["properties"]["notice_ends_on"]["description"]
    assert "as it was given, long enough or not, even if the letter also offered pay for the rest of the month" in text


def test_notice_against_a_separate_count() -> None:
    rng = random.Random(8)
    seen = {"short": 0, "in full": 0, "cut short": 0, "longer": 0, "longer, cut short": 0, "unknown": 0, "unknown, later": 0}
    for _ in range(2000):
        given = shift("2026-01-01", rng.randrange(1100))
        ends, days = month_after(given)
        stated = shift(given, rng.randrange(0, 45)) if rng.random() < 0.7 else ends
        length = (date.fromisoformat(stated) - date.fromisoformat(given)).days
        last_day = stated if rng.random() < 0.4 else shift(given, rng.randrange(length + 1))
        wages, told = rng.randrange(1, 900_000), rng.random() < 0.8
        left = max(0, (date.fromisoformat(ends) - date.fromisoformat(last_day)).days)
        part = Fraction(wages * left, days)
        if not told:
            kind = "unknown" if last_day < ends else "in full" if last_day == ends else "unknown, later"
        elif stated < ends:
            kind = "short"
        elif stated == ends:
            kind = "in full" if last_day == ends else "cut short"
        else:
            kind = "longer" if last_day == stated else "longer, cut short"
        seen[kind] += 1
        tier = TIER1 if kind in ("short", "longer, cut short", "unknown", "unknown, later") else TIER2 if told else TIER3
        r = run(END, tier, employed_since="2025-06-01",
                last_day=last_day, last_month_wages_cents=wages, notice_given_date=given, **({"notice_ends_on": stated} if told else {}))
        pay = r["pay_instead_of_notice_cents"]
        assert r["notice_ends"] == ends and r.get("notice_is_long_enough") == (stated >= ends if told else None)
        assert ("payment_if_in_proportion_cents" in r) is (kind == "short")
        assert ("payment_if_notice_too_short_cents" in r) is (kind == "unknown")
        if kind == "short":
            assert pay == wages and abs(r["payment_if_in_proportion_cents"] - part) <= Fraction(1, 2)
        elif kind in ("unknown", "cut short"):
            assert abs(pay - part) <= Fraction(1, 2) and r.get("payment_if_notice_too_short_cents", wages) == wages
        else:
            assert pay == (None if kind == "longer, cut short" else 0)
        assert r["pay_instead_of_notice_from"] == (None if pay == 0 else "employer")
    assert min(seen.values()) > 40, seen


# --- Severance and long service payment ------------------------------------------------------------


NO_NOTICE = ("expired_not_renewed", "renewal_offer_unreasonably_refused", "dismissed_for_serious_misconduct",
             "helper_left_over_employer_conduct", "helper_certified_permanently_unfit", "helper_died")
FIVE = dict(END, employed_since="2021-06-01", last_day="2026-05-31", last_month_wages_cents=499_000)
# ss. 31G(1)(a) and 31V(1)(a): two thirds of HK$4,990 for each of the 5 years.
FIVE_PAY = 1_663_333
REFUSED = "renewal_offer_unreasonably_refused"


def end(base: dict, reason: str, redundancy: bool | None = None, **changes) -> dict:
    drop = ("" if redundancy is not None else "redundancy") + (" travel_days" if reason == "helper_died" else "")
    more = {} if redundancy is None else {"redundancy": redundancy}
    if reason == REFUSED:
        more["aged_65_or_certified_unfit"] = False
    return run(base, drop=drop, reason=reason, **{**more, **changes})


@pytest.mark.parametrize(("reason", "redundancy", "payment"), [
    ("expired_not_renewed", False, "long_service_payment"), ("expired_not_renewed", True, "severance_payment"),
    ("ended_by_employer", False, "long_service_payment"), ("ended_by_employer", True, "severance_payment"),
    ("renewal_offer_unreasonably_refused", None, "none"), ("dismissed_for_serious_misconduct", None, "none"),
    ("ended_by_helper", None, "none"), ("ended_by_helper_aged_65", None, "long_service_payment"),
    ("helper_left_over_employer_conduct", False, "long_service_payment"),
    ("helper_left_over_employer_conduct", True, "severance_payment"),
    ("helper_certified_permanently_unfit", None, "long_service_payment"), ("helper_died", None, "long_service_payment"),
])
def test_five_years_of_service(reason, redundancy, payment) -> None:
    r = end(FIVE, reason, redundancy)
    amount = FIVE_PAY if payment != "none" else 0
    assert (r["cap57_payment"], r["cap57_payment_cents"], r["mpf_offset_cents"]) == (payment, amount, 0)
    # One day short of 5 years leaves only severance pay.
    if reason == "helper_certified_permanently_unfit":
        refuse({k: v for k, v in FIVE.items() if k != "redundancy"}, "needs 5 years", reason=reason, last_day="2026-05-30")
        return
    short = end(FIVE, reason, redundancy, last_day="2026-05-30")
    assert short["cap57_payment"] == ("severance_payment" if redundancy else "none")


def test_annual_leave_during_notice() -> None:
    # Kao, Lee & Yip v Lau Wing, FACV 7/2008, paras. 40 and 43: s. 6(2A) only protects the employee.
    for r in (run(END), run(END, drop="redundancy", reason="ended_by_helper")):
        assert "notice given by the employer (s. 6(2A)), but a helper who resigns may take statutory annual leave" in r["notice_note"]
        assert "FACV 7/2008" in r["notice_note"] and "Maternity leave does not count either (s. 6(2B))" in r["notice_note"]


def test_the_average_is_only_for_notice() -> None:
    r = end(FIVE, "ended_by_employer", False, average_monthly_wages_cents=400_000)
    assert r["pay_instead_of_notice_cents"] == 400_000
    assert r["cap57_payment_cents"] == FIVE_PAY


def test_severance_needs_24_months() -> None:
    base = dict(END, employed_since="2025-06-01", redundancy=True)
    r = run(base, last_day="2027-05-31")
    assert (r["cap57_payment"], r["cap57_payment_cents"]) == ("severance_payment", 2 * 348_000)
    assert run(base, last_day="2027-05-30")["cap57_payment"] == "none"
    assert run(base, last_day="2027-05-31", redundancy=False)["cap57_payment"] == "none"


def test_leaving_over_the_employers_conduct_counts_as_dismissal() -> None:
    # s. 31D(1)(c) with s. 31B(1)(a) and (2): severance pay from 24 months if redundancy is the main reason.
    base = dict(END, reason="helper_left_over_employer_conduct", redundancy=True, last_month_wages_cents=600_000)
    three = run(base, employed_since="2023-07-01")
    assert (three["cap57_payment"], three["cap57_payment_cents"], three["employer_pays_cents"]) == (
        "severance_payment", 1_200_000, 1_210_000)
    assert run(base, employed_since="2023-07-01", redundancy=False)["cap57_payment"] == "none"
    assert run(base, employed_since="2024-07-01")["cap57_payment_cents"] == 800_000
    assert run(base, employed_since="2024-07-02")["cap57_payment"] == "none"


def test_refusing_a_renewal_at_65_or_when_unfit() -> None:
    # s. 31S(6): the end of the contract then counts as the helper ending it under s. 31R(1)(a)(ii) or (b).
    r = end(FIVE, REFUSED, aged_65_or_certified_unfit=True)
    assert (r["cap57_payment"], r["cap57_payment_cents"], r["pay_instead_of_notice_cents"]) == (
        "long_service_payment", FIVE_PAY, 0)
    assert end(FIVE, REFUSED, aged_65_or_certified_unfit=True, last_day="2026-05-30")["cap57_payment"] == "none"


def test_no_split_at_may_2025() -> None:
    """s. 31ZEA(2)(c): the two portions in Sch. 11 need MPF or occupational retirement contributions, and helpers have none."""
    ten = dict(END, reason="expired_not_renewed", employed_since="2016-10-01", last_day="2026-09-30")
    for redundancy in (False, True):
        assert run(ten, redundancy=redundancy)["cap57_payment_cents"] == 3_480_000
        assert run(ten, redundancy=redundancy, last_month_wages_cents=600_000)["cap57_payment_cents"] == 4_000_000
    # The general tool is for employees with MPF. It uses the wages of April 2025 for the first part.
    general = execute_tool("hk_severance_lsp_eval", dict(
        payment_type="lsp", commencement_date="2016-10-01", termination_date="2026-09-30", termination_monthly_wage_cents=600_000,
        pre_transition_monthly_wage_cents=463_000))
    assert general["total_sp_lsp_cents"] == 3_216_285
    assert "s. 31ZEA(2)" in run(ten)["payment_note"]


def test_payment_against_a_separate_calculation() -> None:
    def birthday(day: date, years: int) -> date:
        try:
            return day.replace(year=day.year + years)
        except ValueError:
            return date(day.year + years, 2, 28)

    rng = random.Random(172)
    paid = spanning = 0
    for _ in range(600):
        since = date(2010, 1, 1) + timedelta(days=rng.randrange(5_500))
        after = since + timedelta(days=rng.randrange(1, 5_500))  # The day after the last day.
        wages, redundancy = rng.choice((rng.randrange(400_000, 700_000), rng.randrange(2_249_990, 2_250_010))), rng.random() < 0.5
        years = 0
        while birthday(since, years + 1) <= after:
            years += 1
        this, following = birthday(since, years), birthday(since, years + 1)
        due = Fraction(2, 3) * min(wages, 2_250_000) * (years + Fraction((after - this).days, (following - this).days))
        r = run(END, reason="expired_not_renewed", redundancy=redundancy, employed_since=since.isoformat(),
                last_day=(after - timedelta(days=1)).isoformat(), last_month_wages_cents=wages)
        if years < (2 if redundancy else 5):
            assert (r["cap57_payment"], r["cap57_payment_cents"]) == ("none", 0)
            continue
        paid += 1
        spanning += since < date(2025, 5, 1) < after
        assert r["cap57_payment"] == ("severance_payment" if redundancy else "long_service_payment")
        assert abs(r["cap57_payment_cents"] - due) <= Fraction(1, 2)
    assert paid > 300 and spanning > 100
    # Table A in the Seventh Schedule: HK$390,000 at most.
    top = run(END, reason="expired_not_renewed", employed_since="1990-01-01", last_month_wages_cents=2_250_000)
    assert top["cap57_payment_cents"] == 39_000_000


def test_which_fields_go_with_which_reason() -> None:
    for reason in NO_NOTICE:
        base = dict(FIVE, reason=reason)
        asks = reason in ("expired_not_renewed", "helper_left_over_employer_conduct")
        drop = ("" if asks else "redundancy ") + ("travel_days" if reason == "helper_died" else "")
        if reason == REFUSED:
            refuse(base, "Supply aged_65_or_certified_unfit exactly", drop=drop)
            base["aged_65_or_certified_unfit"] = False
        else:
            refuse(base, "Supply aged_65_or_certified_unfit exactly", drop=drop, aged_65_or_certified_unfit=False)
        r = run(base, drop=drop)
        assert (r["notice_required_from"], r["pay_instead_of_notice_cents"]) == (None, 0)
        refuse(base, "does not apply", drop=drop, notice_given_date="2026-05-01")
        if asks:
            refuse(base, "Supply redundancy exactly", drop="redundancy")
        else:
            refuse(base, "Supply redundancy exactly", drop="travel_days" if reason == "helper_died" else "")
    refuse(END, "Supply redundancy exactly", drop="redundancy")
    refuse(END, "Supply travel_days exactly", drop="travel_days")
    refuse(dict(FIVE, reason="helper_died"), "Supply travel_days exactly", drop="redundancy")
    run(END, employed_since="2026-06-30")
    refuse(END, "after last_day", employed_since="2026-07-01")


def test_journey_home_and_immigration() -> None:
    early = run(END, travel_days=2)
    assert (early["return_passage_due"], early["travel_allowance_cents"]) == (True, 20_000)
    assert (early["notify_immigration_by"], early["helper_may_stay_until"]) == ("2026-07-07", "2026-07-14")
    # Clause 7 also applies when the contract runs out, and after serious misconduct. Clause 12 is about ending it early.
    expired = end(END, "expired_not_renewed", False)
    assert expired["return_passage_due"] is True
    assert (expired["notify_immigration_by"], expired["helper_may_stay_until"]) == (None, None)
    assert end(END, "dismissed_for_serious_misconduct")["employer_pays_cents"] == 10_000
    # Clause 14 replaces the journey if the helper died.
    died = end(END, "helper_died")
    assert (died["return_passage_due"], died["travel_allowance_cents"], died["helper_may_stay_until"]) == (False, 0, None)
    assert "clause 14" in died["other_items_note"] and "clause 14" not in early["other_items_note"]
    assert "s. 31RA(2)" in died["payment_note"] and "s. 31RA(2)" not in early["payment_note"]


# --- Agency commission -----------------------------------------------------------------------------


@pytest.mark.parametrize(("wages", "charged", "limit", "excess"), [
    (522_000, 52_199, 52_200, 0), (522_000, 52_200, 52_200, 0), (522_000, 52_201, 52_200, 1), (510_000, 52_200, 51_000, 1_200),
    # Not more than 10%, so a part of a cent is dropped. Nothing may be charged before wages are received.
    (522_009, 52_200, 52_200, 0), (522_010, 52_201, 52_201, 0), (0, 1, 0, 1), (0, 0, 0, 0),
])
def test_agency_commission(wages, charged, limit, excess) -> None:
    r = run(FEE, first_month_wages_cents=wages, charged_to_helper_cents=charged)
    assert (r["maximum_commission_cents"], r["excess_cents"], r["within_limit"]) == (limit, excess, excess == 0)


# --- Interface -------------------------------------------------------------------------------------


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
    # The caller adds up the wages, so the description has to say what they include (Cap. 57 s. 2).
    assert "Add a food allowance paid in cash" in schema["properties"]["last_month_wages_cents"]["description"]
    assert "without any food allowance" in schema["properties"]["contract_wages_cents"]["description"]
    # The caller also picks the reason, so its conditions have to be there: ss. 10A, 31C(2) and (3), and 31S(3) and (4).
    reasons = schema["properties"]["reason"]["description"]
    for part in ("in writing, for suitable work, and no less favourable than before", "at least 7 days before the end",
                 "If these conditions are not met, use expired_not_renewed", "wages were over a month late, use ended_by_employer"):
        assert part in reasons
    asked = schema["properties"]["redundancy"]["description"]
    assert "helper_left_over_employer_conduct" in asked and "only or main reason" in asked
    # s. 31B(2)(a) with (3): the household itself ends, or ends in the place where the helper works.
    assert "breaks up or leaves Hong Kong, even if it will employ a helper elsewhere" in asked
    for case in (CONTRACT, END, FEE):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)
    assert len(execute_tool(TOOL, END)["fact_provenance"]) == 2 and len(execute_tool(TOOL, FEE)["fact_provenance"]) == 1


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    noticed = {**END, "notice_given_date": "2026-06-01"}
    assert client.post(f"/v1/eval/{TOOL}", json={**noticed, "notice_ends_on": "2026-06-30"}).status_code == 200
    for base in (CONTRACT, END, FEE):
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
        for other in (CONTRACT, END, FEE):
            if other is not base:
                reject({**other, **base})
    for base, key in ((CONTRACT, "signed_date"), (CONTRACT, "immigration_received_date"), (END, "employed_since"),
                      (END, "last_day"), (END, "notice_given_date"), (noticed, "notice_ends_on")):
        for bad in ("2026-02-30", "2026-6-01", " 2026-06-01", 20260601, None, "2100-01-01"):
            reject({**base, key: bad})
    for base, key, low, top in (
        (CONTRACT, "contract_wages_cents", 0, 10**9), ({**CONTRACT, "food_provided": False}, "food_allowance_cents", 0, 10**9),
        (END, "last_month_wages_cents", 0, 10**9), (END, "average_monthly_wages_cents", 0, 10**9),
        (END, "travel_days", 1, 30), (FEE, "first_month_wages_cents", 0, 10**9),
        (FEE, "charged_to_helper_cents", 0, 10**9),
    ):
        for bad in (True, low - 1, 1.0, "1", top + 1, None):
            reject({**base, key: bad})
        for good in (low, top):
            assert client.post(f"/v1/eval/{TOOL}", json={**base, key: good}).status_code == 200
    refused = {**{k: v for k, v in END.items() if k != "redundancy"}, "reason": REFUSED, "aged_65_or_certified_unfit": True}
    assert client.post(f"/v1/eval/{TOOL}", json=refused).status_code == 200
    for base, key in ((CONTRACT, "food_provided"), (CONTRACT, "lives_in_free_of_charge"), (END, "redundancy"),
                      (refused, "aged_65_or_certified_unfit")):
        for bad in (0, 1, "true"):
            reject({**base, key: bad})
    reject({**END, "reason": "other"})
    reject({**END, "notice_ends_on": "2026-06-30"})  # Without notice_given_date.
    reject({**noticed, "notice_ends_on": "2026-05-31"})  # Before notice_given_date.
    reject({**noticed, "notice_ends_on": "2026-06-29"})  # Before last_day.
    unfit = {**FIVE, "reason": "helper_certified_permanently_unfit"}  # No notice is needed.
    del unfit["redundancy"]
    assert client.post(f"/v1/eval/{TOOL}", json=unfit).status_code == 200
    reject({**unfit, "notice_given_date": "2026-05-01", "notice_ends_on": "2026-05-31"})
    reject({**END, "employed_since": "1969-12-31"})
