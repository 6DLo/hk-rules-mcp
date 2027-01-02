"""Enforcing a judgment (Cap. 4A O. 46, 49, 50 and 113, and Cap. 347 s. 4(4)). Expected results come from the text of the rules. The models below
look at one day at a time and compare calendar dates, so they do not add years or months as the tool does."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp import mcp_server
from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap4a_judgment_execution import LEAVE_GROUNDS, METHODS, NOT_WRITS, TOOLS, WRITS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_judgment_execution_eval"
NAME = "cap4a_judgment_execution.json"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
DAY = timedelta(days=1)
SIX_YEARS = ("money_writ", "delivery_writ", "possession_writ_mortgage")
ALWAYS = ("possession_writ_other", "sequestration_writ", "writ_in_aid")
SUMMARY = "possession_writ_order_113"


def enforce(by: str, judgment: str, step: str | None = None, **more) -> dict:
    return execute_tool(TOOL, {"mode": "enforce", "enforcement_by": by, "judgment_date": judgment, **({"step_date": step} if step else {}), **more})


def writ(issued: str, check: str | None = None, **more) -> dict:
    return execute_tool(TOOL, {"mode": "writ", "issue_date": issued, **({"check_date": check} if check else {}), **more})


def serve(process: str, hearing: str, **more) -> dict:
    return execute_tool(TOOL, {"mode": "service", "process": process, "hearing_date": hearing, **more})


def closed(day: date) -> bool:
    return day.weekday() >= 5 or day.isoformat() in mcp_server.load_holidays()


# --- Leave to issue a writ ----------------------------------------------------------------------------


@pytest.mark.parametrize("by", SIX_YEARS)
@pytest.mark.parametrize(("judgment", "free", "unsettled", "needed"), [
    ("2020-03-10", "2026-03-09", "2026-03-10", "2026-03-11"),
    ("2021-03-01", "2027-02-28", "2027-03-01", "2027-03-02"),
])
def test_leave_after_six_years(by: str, judgment: str, free: str, unsettled: str, needed: str) -> None:
    for step, answer, tier in ((unsettled, "unclear", TIER1), (needed, "yes", TIER3)):
        receipt = enforce(by, judgment, step)
        assert (receipt["leave_needed"], receipt["leave_rules"], receipt["verification_tier"]) == (answer, ["O. 46 r. 2(1)(a)"], tier)
        assert receipt["without_leave"]["ends"] == free
        assert receipt["without_leave"]["certainly_over_after"] == unsettled
    last_open = date.fromisoformat(free)
    while closed(last_open):
        last_open -= DAY
    receipt = enforce(by, judgment, last_open.isoformat())
    assert (receipt["leave_needed"], receipt["leave_rules"], receipt["verification_tier"]) == ("no", [], TIER3)
    assert receipt["without_leave"]["last_open_day"] == last_open.isoformat()


def test_a_judgment_of_29_february_has_no_unsettled_day() -> None:
    assert enforce("money_writ", "2024-02-29", "2030-02-28")["leave_needed"] == "no"
    assert enforce("money_writ", "2024-02-29", "2030-03-01")["leave_needed"] == "yes"
    assert enforce("money_writ", "2024-02-29")["without_leave"]["certainly_over_after"] == "2030-02-28"


def test_leave_is_not_carried_on_over_a_weekend() -> None:
    # 6 years from 2020-05-30 end on a Saturday. The next Monday is more than 6 years later, whatever the office hours.
    assert enforce("money_writ", "2020-05-30", "2026-06-01")["leave_needed"] == "yes"
    receipt = enforce("money_writ", "2020-05-31")["without_leave"]
    assert (receipt["ends"], receipt["last_open_day"], receipt["certainly_over_after"]) == ("2026-05-30", "2026-05-29", "2026-05-31")


def test_the_six_years_run_from_the_judgment_even_if_it_became_enforceable_later() -> None:
    receipt = enforce("money_writ", "2020-03-10", "2026-03-11", enforceable_from="2021-01-04")
    assert receipt["leave_needed"] == "yes"
    assert receipt["twelve_years"]["ends"] == "2033-01-03"
    assert enforce("money_writ", "2020-03-10", "2026-03-11")["twelve_years"]["ends"] == "2032-03-10"


@pytest.mark.parametrize("by", ALWAYS)
def test_writs_that_always_need_leave(by: str) -> None:
    for step in (None, "2026-03-11"):
        receipt = enforce(by, "2026-03-10", step)
        assert receipt["leave_needed"] == "yes" and len(receipt["leave_rules"]) == 1
        assert receipt["without_leave"] is None
        assert receipt["verification_tier"] == (TIER3 if step else TIER1)  # The holidays of 2032 and 2038 are not on file.


def test_possession_under_order_113() -> None:
    # 3 months from 2026-11-30 end on Sunday 2027-02-28. The Monday after is unsettled, and the Tuesday is too late.
    assert enforce(SUMMARY, "2026-11-30")["without_leave"] == {
        "ends": "2027-02-28", "last_open_day": "2027-02-26", "certainly_over_after": "2027-03-01", "status": None,
    }
    assert [enforce(SUMMARY, "2026-11-30", step)["leave_needed"] for step in ("2027-02-26", "2027-03-01", "2027-03-02")] == ["no", "unclear", "yes"]
    # The day of the order does not count here: 2026-06-10 is a Wednesday, and still within 3 months of 2026-03-10.
    assert [enforce(SUMMARY, "2026-03-10", step)["leave_needed"] for step in ("2026-06-10", "2026-06-11")] == ["no", "yes"]
    # The rule is named once leave may be needed, and when no day was given.
    assert [enforce(SUMMARY, *dates)["leave_rules"] for dates in (("2026-03-10", "2026-06-11"), ("2026-11-30", "2027-03-01"), ("2026-03-10",))] \
        == [["O. 113 r. 7(1)"]] * 3
    assert enforce("money_writ", "2026-03-10")["leave_rules"] == ["O. 46 r. 2(1)(a)"]


def test_other_reasons_for_leave() -> None:
    for ground, rule in LEAVE_GROUNDS.items():
        receipt = enforce("money_writ", "2026-03-10", "2026-03-11", leave_grounds=[ground])
        assert (receipt["leave_needed"], receipt["leave_rules"], receipt["without_leave"]) == ("yes", [rule], None)
    both = enforce("writ_in_aid", "2026-03-10", leave_grounds=["goods_with_receiver", "party_changed"])
    assert both["leave_rules"] == ["O. 46 r. 3", "O. 46 r. 2(1)(b)", "O. 46 r. 2(1)(e)"]


def test_the_six_year_rule_is_listed_beside_other_reasons() -> None:
    # The affidavit must then explain the delay (O. 46 r. 4(2)(b)), whatever else leave is needed for.
    for by, more, other in (
        ("money_writ", {"leave_grounds": ["party_changed"]}, "O. 46 r. 2(1)(b)"), ("possession_writ_other", {}, "O. 45 r. 3(2)"),
        ("sequestration_writ", {}, "O. 45 r. 5(1) and O. 46 r. 5"), ("writ_in_aid", {}, "O. 46 r. 3"), (SUMMARY, {}, "O. 113 r. 7(1)"),
    ):
        old = enforce(by, "2016-01-11", "2026-02-02", **more)
        assert (old["leave_needed"], old["leave_rules"], old["verification_tier"]) == ("yes", [other, "O. 46 r. 2(1)(a)"], TIER3)
        assert any("must explain the delay" in note for note in old["notes"])
        recent = enforce(by, "2023-01-11", "2026-02-02", **more)
        assert recent["leave_rules"] == [other] and not any("explain the delay" in note for note in recent["notes"])
        anniversary = enforce(by, "2020-02-03", "2026-02-03", **more)
        # The writ needs leave anyway, so there is no point in issuing it a day earlier.
        assert any("explain the delay in the application" in note for note in anniversary["notes"])
        assert not any("issue the writ before" in note for note in anniversary["notes"])
        assert (anniversary["leave_rules"], anniversary["verification_tier"]) == ([other, "O. 46 r. 2(1)(a)"], TIER1)


def insolvent(by: str, status: str, judgment: str = "2024-01-10", step: str = "2026-02-02", **more) -> dict:
    return enforce(by, judgment, step, debtor_status=status, **more)


@pytest.mark.parametrize("by", METHODS)
def test_a_company_in_winding_up_or_an_interim_order(by: str) -> None:
    # Cap. 32 s. 186(1) and Cap. 6 s. 20(2)(b) stop every proceeding without leave.
    for status, rule in (("company_winding_up", "Cap. 32 s. 186(1)"), ("interim_order", "Cap. 6 s. 20(2)(b)")):
        receipt = insolvent(by, status)
        assert (receipt["leave_needed"], receipt["leave_rules"][-1 if by != SUMMARY else -2], receipt["verification_tier"]) == ("yes", rule, TIER3)
        assert receipt["without_leave"] is None


def test_a_bankrupt() -> None:
    rule = "Cap. 6 s. 12(1)"
    for by in ("money_writ", *NOT_WRITS):
        receipt = insolvent(by, "bankrupt")
        assert (receipt["leave_needed"], receipt["leave_rules"], receipt["verification_tier"]) == ("yes", [rule], TIER3)
    # A mortgagee may enforce the security (s. 12(2)), so the other rules decide.
    mortgagee = insolvent("possession_writ_mortgage", "bankrupt")
    assert (mortgagee["leave_needed"], mortgagee["leave_rules"], mortgagee["verification_tier"]) == ("no", [], TIER3)
    assert any("s. 12(2)" in note and "[2025] HKDC 1863" in note for note in mortgagee["notes"])
    assert insolvent("possession_writ_mortgage", "bankrupt", "2018-01-10")["leave_rules"] == ["O. 46 r. 2(1)(a)"]
    # A writ for goods or land is not clearly within s. 12(1), so the answer is never a plain no.
    goods = insolvent("delivery_writ", "bankrupt")
    assert (goods["leave_needed"], goods["leave_rules"], goods["verification_tier"]) == ("unclear", [rule], TIER1)
    assert goods["without_leave"]["status"] == "in_time"
    assert insolvent("delivery_writ", "bankrupt", "2018-01-10")["leave_needed"] == "yes"
    assert enforce("delivery_writ", "2024-01-10", debtor_status="bankrupt")["leave_needed"] == "unclear"
    for by in (*ALWAYS, SUMMARY):
        receipt = insolvent(by, "bankrupt")
        assert receipt["leave_needed"] == "yes" and rule in receipt["leave_rules"] and receipt["verification_tier"] == TIER1


@pytest.mark.parametrize("by", METHODS)
def test_a_pending_petition_adds_only_a_warning(by: str) -> None:
    plain, pending = enforce(by, "2024-01-10", "2026-02-02"), insolvent(by, "petition_pending")
    changed = {key for key in plain if plain[key] != pending[key]}
    assert changed == {"notes", "sections"}
    assert any("since the petition is void" in note for note in pending["notes"])


def test_what_the_winding_up_note_says() -> None:
    # Section 183 is only about the company's own property ([2026] HKCFI 3873), and the winding up usually begins with the petition (s. 184(2)).
    note = next(note for note in insolvent("possession_writ_other", "company_winding_up")["notes"] if "s. 183" in note)
    assert "the company's own property" in note and "landlord" in note and "when the petition was presented" in note
    assert "debtor_status" in enforce("money_writ", "2024-01-10")["scope_note"]


def test_the_three_month_rule_is_listed_beside_other_reasons() -> None:
    three, party = "O. 113 r. 7(1)", {"leave_grounds": ["party_changed"]}
    assert enforce(SUMMARY, "2025-01-10", "2026-02-02", **party)["leave_rules"] == ["O. 46 r. 2(1)(b)", three]
    assert insolvent(SUMMARY, "company_winding_up", "2025-01-10")["leave_rules"] == ["Cap. 32 s. 186(1)", three]
    assert enforce(SUMMARY, "2026-01-12", "2026-02-02", **party)["leave_rules"] == ["O. 46 r. 2(1)(b)"]
    assert enforce(SUMMARY, "2018-01-10", "2026-02-02", **party)["leave_rules"] == ["O. 46 r. 2(1)(b)", three, "O. 46 r. 2(1)(a)"]


@pytest.mark.parametrize("by", NOT_WRITS)
def test_other_ways_to_enforce_need_no_leave_under_order_46(by: str) -> None:
    for step in (None, "2020-03-11", "2026-03-10", "2027-01-05"):
        receipt = enforce(by, "2020-03-10", step)
        assert (receipt["leave_needed"], receipt["leave_rules"], receipt["without_leave"]) == ("no", [], None)
        assert receipt["verification_tier"] == (TIER3 if step and step != "2020-03-11" else TIER1)  # The holidays of 2032 are not on file, and that day is in a long closure.


def test_a_leave_order_lasts_a_year() -> None:
    def status(step: str) -> str:
        receipt = enforce("money_writ", "2016-01-05", step, leave_order_date="2026-02-27")
        assert receipt["leave_needed"] == "yes"
        assert receipt["leave_order"]["ends"] == "2027-02-27"  # A Saturday.
        return receipt["leave_order"]["status"]

    assert [status(step) for step in ("2026-02-27", "2027-02-26", "2027-03-01", "2027-03-02")] == ["in_time", "in_time", "unclear", "over"]
    assert enforce("money_writ", "2016-01-05", "2027-03-01", leave_order_date="2026-02-27")["verification_tier"] == TIER1
    assert enforce("money_writ", "2016-01-05", "2027-02-26", leave_order_date="2026-02-27")["verification_tier"] == TIER3
    lapsed = enforce("money_writ", "2016-01-05", "2027-03-02", leave_order_date="2026-02-27")
    assert any("lapsed" in note for note in lapsed["notes"])
    # While the leave lasts, the receipt says that it covers the writ, and no longer how to apply for it.
    for day, covered in (("2026-05-04", True), ("2027-03-02", False)):
        notes = enforce("money_writ", "2016-01-05", day, leave_order_date="2026-02-27")["notes"]
        assert any("covers a writ issued on" in note for note in notes) is covered
        assert any("must explain the delay" in note for note in notes) is not covered


# --- The 12 years and interest ------------------------------------------------------------------------


def test_twelve_years() -> None:
    # 12 years from 2014-06-05 end on Friday 2026-06-05. From 2014-06-06 they end on a Saturday.
    for by in METHODS:
        assert [enforce(by, "2014-06-05", step)["twelve_years"]["status"] for step in ("2026-06-05", "2026-06-06")] == ["in_time", "over"]
        assert [enforce(by, "2014-06-06", step)["twelve_years"]["status"] for step in ("2026-06-05", "2026-06-08", "2026-06-09")] \
            == ["in_time", "unclear", "over"]
        assert enforce(by, "2014-06-06", "2026-06-08")["verification_tier"] == TIER1


def test_the_12_years_include_the_day_that_time_to_pay_ended() -> None:
    # The time to pay ended at midnight, so 2014-06-02 is a whole day on which the judgment could be enforced, and it counts ([2021] UKSC 19).
    given = {"judgment": "2014-05-05", "enforceable_from": "2014-06-02"}
    for by in METHODS:
        answers = [enforce(by, step=day, **given) for day in ("2026-06-01", "2026-06-02", "2026-06-03")]
        assert [answer["twelve_years"]["status"] for answer in answers] == ["in_time", "unclear", "over"]
        assert answers[1]["verification_tier"] == TIER1 and any("[2021] UKSC 19" in note for note in answers[1]["notes"])
    assert enforce("garnishee", **given)["twelve_years"]["certainly_over_after"] == "2026-06-02"
    # Enforceable at once: the day of the judgment does not count, whether or not enforceable_from repeats it.
    assert enforce("garnishee", "2014-06-02", enforceable_from="2014-06-02") == enforce("garnishee", "2014-06-02")


def test_leave_given_within_the_12_years() -> None:
    def warned(leave: str) -> bool:
        receipt = enforce("money_writ", "2014-02-10", "2026-03-11", leave_order_date=leave)
        assert (receipt["twelve_years"]["status"], receipt["verification_tier"]) == ("over", TIER1)
        return any("Leave was given within the 12 years" in note for note in receipt["notes"])

    assert [warned(leave) for leave in ("2025-12-01", "2026-02-10", "2026-02-11")] == [True, True, False]
    # The receipt must not say that the leave covers the writ and also that nothing can be started.
    for judgment, leave, step in (("2014-02-10", "2025-12-01", "2026-02-11"), ("2013-01-04", "2026-01-20", "2026-02-02")):
        notes = enforce("money_writ", judgment, step, leave_order_date=leave)["notes"]
        assert not any("covers a writ" in note for note in notes) and any("does not settle whether the 12 years" in note for note in notes)
    lapsed = enforce("money_writ", "2012-05-02", "2026-03-10", leave_order_date="2024-01-10")["notes"]
    assert any("has lapsed" in note for note in lapsed) and not any("Leave was given within" in note for note in lapsed)


def test_the_sections_name_every_source() -> None:
    assert enforce("garnishee", "2024-01-10")["sections"] == ["Cap. 347 s. 4(4)"]
    writ_sections = ["Cap. 347 s. 4(4)", "Cap. 4A and Cap. 336H O. 46 rr. 2 to 4"]
    assert enforce("money_writ", "2024-01-10")["sections"] == writ_sections
    assert enforce(SUMMARY, "2024-01-10", debtor_status="bankrupt")["sections"] == [*writ_sections, "O. 113 r. 7", "Cap. 6 s. 12"]
    assert enforce("possession_writ_other", "2024-01-10")["sections"][-1] == "O. 45 r. 3"
    assert enforce("sequestration_writ", "2024-01-10")["sections"][-1] == "O. 45 r. 5"


def test_a_long_closure_that_only_the_later_end_falls_in(monkeypatch: pytest.MonkeyPatch) -> None:
    # The registries closed from 2020-01-25. The 12 years end on the 24th, or on the 25th if the first day does not count.
    years = mcp_server.load_holiday_coverage_years()
    monkeypatch.setattr(mcp_server, "load_holiday_coverage_years", lambda: years | {2020})
    twelve = enforce("garnishee", "2008-01-02", "2020-02-03", enforceable_from="2008-01-25")["twelve_years"]
    assert (twelve["ends"], twelve["last_open_day"], twelve["status"]) == ("2020-01-24", None, "unclear")
    assert enforce("garnishee", "2008-01-24", "2020-01-23")["twelve_years"]["last_open_day"] == "2020-01-24"


def test_the_12_years_are_over() -> None:
    for by in METHODS:
        receipt = enforce(by, "2012-05-02", "2026-03-10")
        assert receipt["twelve_years"]["status"] == "over"
        assert receipt["interest_from"] is None
        assert any("Li Man Hoo" in note for note in receipt["notes"])
        assert any("CACV 238/2013" in note for note in receipt["notes"]) is (by in WRITS)
        # A District Court decision doubted, in passing, that the 12 years apply to writs.
        assert receipt["verification_tier"] == (TIER1 if by in WRITS else TIER3)


def test_the_12_years_match_the_limitation_tool() -> None:
    rng = random.Random(446)
    for number in range(600):
        accrued = date(2012, 1, 1) + rng.randrange(5000) * DAY
        step = max(accrued, date(accrued.year + 12, accrued.month, 28) + rng.randrange(-20, 25) * DAY)
        other = execute_tool("hk_limitation_civil_forum_eval", {
            "mode": "limitation", "claim_type": "judgment", "accrual_date": accrued.isoformat(), "assessment_date": step.isoformat(),
            "right_arose_at_start_of_day": number % 2 == 1,
        })
        later = {"enforceable_from": accrued.isoformat()} if number % 2 else {}
        mine = enforce("bankruptcy_or_winding_up", (accrued - number % 2 * 14 * DAY).isoformat(), step.isoformat(), **later)["twelve_years"]
        assert mine["ends"] == other["period_ends"]
        assert mine["last_open_day"] == other["file_by"]
        if mine["last_open_day"] is None and 0 <= (date.fromisoformat(mine["ends"]) - step).days < 7:
            assert (mine["status"], other["status"] in ("in_time", "unclear")) == ("unclear", True)  # Here the offices may be closed until the end.
        else:
            assert mine["status"] == {"expired": "over"}.get(other["status"], other["status"]), (accrued, step)


@pytest.mark.parametrize(("judgment", "step", "expected"), [
    ("2018-05-02", "2026-03-10", "2020-03-10"),
    ("2018-05-02", "2024-05-02", "2018-05-02"),
    ("2018-05-02", "2024-05-03", "2018-05-03"),
    ("2018-01-02", "2024-02-29", "2018-03-01"),
    ("2018-01-02", "2026-02-28", "2020-02-28"),
    ("2018-01-02", "2026-03-01", "2020-03-01"),
])
def test_interest(judgment: str, step: str, expected: str) -> None:
    for by in ("money_writ", *NOT_WRITS):
        assert enforce(by, judgment, step)["interest_from"] == expected
    assert enforce("delivery_writ", judgment, step)["interest_from"] is None
    assert enforce("money_writ", judgment)["interest_from"] is None


def test_a_judgment_registered_from_outside() -> None:
    receipt = enforce("charging_order", "2024-05-02", "2026-03-10", registered_from_outside=True)
    assert receipt["verification_tier"] == TIER1
    assert any("registered" in note for note in receipt["notes"])


def elapsed(start: date, day: date, years: int) -> bool:
    """Whether more than `years` years have passed on `day`, if `start` does not count. Compares calendar dates only."""
    return (day.year - years, day.month, day.day) > (start.year, start.month, start.day)


def test_enforce_against_a_day_by_day_model() -> None:
    rng = random.Random(4461)
    answers = set()
    for number in range(1500):
        judgment = rng.choice([date(2012, 1, 1) + rng.randrange(5200) * DAY, date(rng.choice([2012, 2016, 2020, 2024]), 2, 29)])
        years = rng.choice([1, 6, 6, 6, 12])
        step = max(judgment, date(min(judgment.year + years, 2099), judgment.month, 28) + rng.randrange(-5, 6) * DAY)
        receipt = enforce("money_writ", judgment.isoformat(), step.isoformat())
        surely, maybe = elapsed(judgment, step, 6), elapsed(judgment, step + DAY, 6)
        if (step.month, step.day) == (2, 28) and (judgment.month, judgment.day) == (2, 29):
            maybe = surely  # The last day of the 6 years on either view, because the year has no 29 February.
        expected = "yes" if surely else "unclear" if maybe else "no"
        assert receipt["leave_needed"] == expected, (number, judgment, step)
        answers.add(expected)
        if receipt["interest_from"]:
            first = date.fromisoformat(receipt["interest_from"])
            assert not elapsed(first, step, 6) or (first.month, first.day) == (2, 28)
            assert first == judgment or elapsed(first - DAY, step, 6)
    assert answers == {"yes", "no", "unclear"}


# --- How long a writ lasts ----------------------------------------------------------------------------


@pytest.mark.parametrize(("issued", "until"), [
    ("2026-03-10", "2027-03-09"), ("2026-01-01", "2026-12-31"), ("2024-02-29", "2025-02-28"), ("2027-03-01", "2028-02-29"),
    ("2023-03-01", "2024-02-29"),
])
def test_a_writ_lasts_12_months_including_its_own_day(issued: str, until: str) -> None:
    assert writ(issued)["valid_until"] == until
    after = (date.fromisoformat(until) + DAY).isoformat()
    assert [writ(issued, day)["writ_status"] for day in (issued, until, after)] == ["valid", "valid", "run_out"]


def test_when_to_apply_for_an_extension() -> None:
    # Valid until Tuesday 2027-03-09. The Chinese text asks for an application before that day.
    receipt = writ("2026-03-10", "2027-03-08")
    assert receipt["apply_to_extend"] == {
        "ends": "2027-03-08", "last_open_day": "2027-03-08", "certainly_over_after": "2027-03-09", "status": "in_time",
    }
    assert [(r["apply_to_extend"]["status"], r["verification_tier"]) for r in (writ("2026-03-10", d) for d in ("2027-03-08", "2027-03-09", "2027-03-10"))] \
        == [("in_time", TIER3), ("unclear", TIER1), ("over", TIER3)]
    # Valid until Saturday 2027-03-06: on one view the office's next open day is still in time.
    assert writ("2026-03-07")["apply_to_extend"] == {
        "ends": "2027-03-05", "last_open_day": "2027-03-05", "certainly_over_after": "2027-03-08", "status": None,
    }


def test_an_extension_runs_from_the_order() -> None:
    assert writ("2026-03-10", extension_order_dates=["2027-02-01"])["valid_until"] == "2028-01-31"
    assert writ("2025-03-10", extension_order_dates=["2026-02-02", "2026-12-15"])["valid_until"] == "2027-12-14"
    late = writ("2025-03-10", extension_order_dates=["2026-03-20"])
    assert late["valid_until"] == "2027-03-19"
    assert any("made after the writ had run out" in note for note in late["notes"])
    assert not any("made after" in note for note in writ("2025-03-10", extension_order_dates=["2026-03-09"])["notes"])
    # An order on the day of issue adds nothing.
    assert writ("2025-03-10", extension_order_dates=["2025-03-10"])["valid_until"] == "2026-03-09"


def test_interpleader_proceedings() -> None:
    going_on = writ("2025-03-10", "2027-06-01", interpleader_summons_date="2026-03-09")
    assert (going_on["valid_until"], going_on["writ_status"], going_on["apply_to_extend"]) == (None, "valid", None)
    ended = writ("2025-03-10", interpleader_summons_date="2026-03-09", interpleader_ended_date="2026-08-14")
    assert ended["valid_until"] == "2027-08-14"  # Here the day the proceedings ended does not count.
    # A later extension still counts, and so does an earlier one.
    assert writ("2025-03-10", interpleader_summons_date="2025-04-01", interpleader_ended_date="2025-05-02",
                extension_order_dates=["2026-04-20"])["valid_until"] == "2027-04-19"
    assert writ("2025-03-10", interpleader_summons_date="2026-06-01", interpleader_ended_date="2026-07-02",
                extension_order_dates=["2026-02-20"])["valid_until"] == "2027-07-02"
    # An end soon after the summons cannot shorten the writ.
    assert writ("2025-03-10", interpleader_summons_date="2026-06-01", interpleader_ended_date="2026-06-01",
                extension_order_dates=["2026-06-01"])["valid_until"] == "2027-06-01"
    for later_order in ({}, {"extension_order_dates": ["2026-06-01"]}):  # An order after the summons cannot save it.
        with pytest.raises(ValueError, match="had run out on 2026-03-09"):
            writ("2025-03-10", interpleader_summons_date="2026-03-10", **later_order)


def test_writ_against_a_day_by_day_model() -> None:
    rng = random.Random(4462)
    for _ in range(800):
        issued = date(2023, 1, 1) + rng.randrange(1000) * DAY
        orders = sorted({issued + rng.randrange(900) * DAY for _ in range(rng.randrange(3))})
        day = max([issued, *orders]) + rng.randrange(420) * DAY
        receipt = writ(issued.isoformat(), day.isoformat(), **({"extension_order_dates": [o.isoformat() for o in orders]} if orders else {}))
        valid = any((day.year - 1, day.month, day.day) < (start.year, start.month, start.day) for start in (issued, *orders))
        assert receipt["writ_status"] == ("valid" if valid else "run_out"), (issued, orders, day)


# --- Service before the hearing -----------------------------------------------------------------------


def days_counted(first: date, last: date) -> int:
    """The days from `first` to `last`, both included, without Saturdays and holidays."""
    return sum(not closed(first + n * DAY) for n in range((last - first).days + 1))


def test_garnishee_service_in_june_2026() -> None:
    # Tuesday 2026-06-30, with a holiday on Friday 2026-06-19. Counted by hand on a calendar.
    receipt = serve("garnishee", "2026-06-30")
    assert receipt["garnishee"] == {"serve_by": "2026-06-05", "serve_by_on_other_view": "2026-06-09", "fifteen_day_status": None}
    assert (receipt["debtor"]["serve_by"], receipt["debtor"]["serve_by_on_other_view"]) == ("2026-06-17", "2026-06-18")
    good = serve("garnishee", "2026-06-30", garnishee_served_date="2026-06-05", debtor_served_date="2026-06-17")
    assert (good["debtor"]["serve_from"], good["debtor"]["status"], good["verification_tier"]) == ("2026-06-17", "in_time", TIER3)
    other = serve("garnishee", "2026-06-30", garnishee_served_date="2026-06-09", debtor_served_date="2026-06-18")
    assert (other["debtor"]["status"], other["garnishee"]["fifteen_day_status"], other["verification_tier"]) == ("unclear", "in_time", TIER1)
    last_chance = serve("garnishee", "2026-06-30", garnishee_served_date="2026-06-09")
    assert last_chance["verification_tier"] == TIER1 and any("only if a day of service itself counts" in note for note in last_chance["notes"])
    too_late = serve("garnishee", "2026-06-30", garnishee_served_date="2026-06-10")
    assert any("too late for the judgment debtor" in note for note in too_late["notes"])
    assert serve("garnishee", "2026-06-30", garnishee_served_date="2026-06-03", debtor_served_date="2026-06-11")["debtor"]["status"] == "too_soon"
    assert serve("garnishee", "2026-06-30", garnishee_served_date="2026-06-03", debtor_served_date="2026-06-12")["debtor"]["status"] == "unclear"
    assert serve("garnishee", "2026-06-30", garnishee_served_date="2026-06-03", debtor_served_date="2026-06-15")["debtor"]["status"] == "in_time"
    assert serve("garnishee", "2026-06-30", garnishee_served_date="2026-06-03", debtor_served_date="2026-06-22")["debtor"]["status"] == "late"


def test_the_15_days() -> None:
    assert [serve("garnishee", "2026-06-30", garnishee_served_date=day)["garnishee"]["fifteen_day_status"]
            for day in ("2026-06-12", "2026-06-15", "2026-06-16")] == ["in_time", "unclear", "late"]


def test_service_on_a_saturday_counts_from_the_next_open_day() -> None:
    saturday, monday = (serve("garnishee", "2026-06-30", garnishee_served_date=day)["debtor"]["serve_from"] for day in ("2026-05-30", "2026-06-01"))
    assert saturday == monday == "2026-06-11"
    assert serve("garnishee", "2026-06-30", garnishee_served_date="2026-05-29")["debtor"]["serve_from"] == "2026-06-10"


def test_service_on_a_sunday() -> None:
    for case in ({"garnishee_served_date": "2026-05-31"}, {"garnishee_served_date": "2026-06-01", "debtor_served_date": "2026-06-14"}):
        receipt = serve("garnishee", "2026-06-30", **case)
        assert receipt["verification_tier"] == TIER1 and any("Sunday" in note for note in receipt["notes"])
    assert serve("charging_order", "2026-06-30", documents_served_date="2026-06-14")["verification_tier"] == TIER1
    assert serve("charging_order", "2026-06-30", documents_served_date="2026-06-13")["verification_tier"] == TIER3


def test_charging_order_service() -> None:
    assert [(r["documents"]["status"], r["verification_tier"]) for r in (
        serve("charging_order", "2026-06-30", documents_served_date=day) for day in ("2026-06-17", "2026-06-18", "2026-06-19", "2026-06-22")
    )] == [("in_time", TIER3), ("unclear", TIER1), ("late", TIER3), ("late", TIER3)]


def test_service_after_4_pm_on_a_saturday() -> None:
    # The field descriptions say to give the next day that is not a Saturday or holiday, so Monday 27 April for Saturday 25 April.
    fields = TOOLS[0]["inputSchema"]["properties"]
    for field in ("garnishee_served_date", "debtor_served_date", "documents_served_date"):
        assert "next day that is not a Saturday or holiday" in fields[field]["description"]
    receipt = serve("charging_order", "2026-05-15", documents_served_date="2026-04-27")
    assert (receipt["documents"]["status"], receipt["verification_tier"], receipt["notes"]) == ("in_time", TIER3, [])


def test_the_least_judgment_for_a_garnishee_order() -> None:
    assert [serve("garnishee", "2026-06-30", judgment_sum_cents=cents)["judgment_large_enough"] for cents in (99999, 100000, 100001)] \
        == [False, True, True]
    assert serve("garnishee", "2026-06-30")["judgment_large_enough"] is None


def test_every_hearing_day_on_file_against_a_search() -> None:
    day, checked = date(2025, 2, 10), 0
    while day.year < 2028:
        if not closed(day):
            receipt = serve("garnishee", day.isoformat())
            for view, name in ((0, "serve_by_on_other_view"), (1, "serve_by")):
                # view 1 leaves out the day of service. Search back from the hearing for the last day that works.
                debtor = next(d for d in (day - n * DAY for n in range(1, 60)) if not closed(d) and days_counted(d + view * DAY, day - DAY) >= 7)
                assert receipt["debtor"][name] == debtor.isoformat()
                first = next(g for g in (day - n * DAY for n in range(1, 60))
                             if not closed(g) and (day - g).days >= 15 + view and days_counted(g + DAY, debtor - view * DAY) >= 7)
                assert receipt["garnishee"][name] == first.isoformat(), day
            charge = serve("charging_order", day.isoformat())["documents"]
            assert (charge["serve_by"], charge["serve_by_on_other_view"]) \
                == (receipt["debtor"]["serve_by"], receipt["debtor"]["serve_by_on_other_view"])
            checked += 1
        day += DAY
    assert checked > 650


# --- Input and files ----------------------------------------------------------------------------------

E = {"mode": "enforce", "enforcement_by": "money_writ", "judgment_date": "2020-03-10"}
W = {"mode": "writ", "issue_date": "2026-03-10"}
S = {"mode": "service", "process": "garnishee", "hearing_date": "2026-06-30"}
C = {**S, "process": "charging_order"}
BAD = [
    ({}, "mode"),
    ({**E, "mode": "freeze"}, "mode"),
    ({"mode": "enforce", "enforcement_by": "money_writ"}, "Missing for enforce: judgment_date"),
    ({"mode": "writ"}, "Missing for writ: issue_date"),
    ({"mode": "service", "process": "garnishee"}, "Missing for service: hearing_date"),
    ({**E, "issue_date": "2026-03-10"}, "inapplicable fields for enforce"),
    ({**W, "step_date": "2026-03-10"}, "inapplicable fields for writ"),
    ({**E, "step_date": None}, "instead of passing null"),
    ({**E, "enforcement_by": "mareva"}, "enforcement_by"),
    ({**E, "judgment_date": "1991-06-30"}, "from 1991-07-01"),
    ({**E, "judgment_date": "2020-3-10"}, "judgment_date|ISO"),
    ({**E, "judgment_date": 20200310}, "judgment_date|ISO"),
    ({**E, "step_date": "2020-03-09"}, "step_date must not be before judgment_date"),
    ({**E, "enforceable_from": "2020-03-09"}, "enforceable_from must not be before judgment_date"),
    ({**E, "enforceable_from": "2020-05-01", "step_date": "2020-04-30"}, "step_date must not be before enforceable_from"),
    ({**E, "leave_order_date": "2020-03-09"}, "leave_order_date must not be before judgment_date"),
    ({**E, "leave_order_date": "2026-05-04", "step_date": "2026-05-01"}, "step_date must not be before leave_order_date"),
    ({**E, "registered_from_outside": "true"}, "registered_from_outside"),
    ({**E, "debtor_status": True}, "debtor_status"),
    ({**E, "debtor_status": "voluntary_winding_up"}, "debtor_status"),
    ({**E, "leave_grounds": []}, "leave_grounds must be a list"),
    ({**E, "leave_grounds": "party_changed"}, "leave_grounds must be a list"),
    ({**E, "leave_grounds": ["party_changed", "party_changed"]}, "leave_grounds must be a list"),
    ({**E, "leave_grounds": ["other"]}, "leave_grounds must be a list"),
    ({**E, "leave_grounds": [["party_changed"]]}, "leave_grounds must be a list"),
    ({**E, "enforcement_by": "garnishee", "leave_order_date": "2026-05-04"}, "Leave out for garnishee: leave_order_date"),
    ({**E, "enforcement_by": "charging_order", "leave_grounds": ["party_changed"]}, "Leave out for charging_order: leave_grounds"),
    ({**W, "check_date": "2026-03-09"}, "check_date must not be before issue_date"),
    ({**W, "extension_order_dates": []}, "list of 1 to 50"),
    ({**W, "extension_order_dates": ["2027-01-04"] * 51}, "list of 1 to 50"),
    ({**W, "extension_order_dates": ["2027-01-04", "2027-01-04"]}, "in order"),
    ({**W, "extension_order_dates": ["2026-03-09"]}, "extension_order_dates must not be before issue_date"),
    ({**W, "extension_order_dates": ["2027-01-04"], "check_date": "2027-01-03"}, "check_date must not be before extension_order_dates"),
    ({**W, "extension_order_dates": ["2026-08-03", "2027-01-04"], "check_date": "2026-09-01"}, "check_date must not be before extension_order_dates"),
    ({**W, "interpleader_ended_date": "2026-05-04"}, "needs interpleader_summons_date"),
    ({**W, "interpleader_summons_date": "2026-03-09"}, "interpleader_summons_date must not be before issue_date"),
    ({**W, "interpleader_summons_date": "2026-05-04", "interpleader_ended_date": "2026-05-03"}, "must not be before interpleader_summons_date"),
    ({**W, "interpleader_summons_date": "2026-05-04", "check_date": "2026-05-03"}, "check_date must not be before interpleader_summons_date"),
    ({**S, "hearing_date": "2026-06-28"}, "Saturday, Sunday or public holiday"),
    ({**S, "hearing_date": "2026-07-01"}, "Saturday, Sunday or public holiday"),
    ({**S, "hearing_date": "2028-06-30"}, "2028 are not on file"),
    # Here only the garnishee's last day falls in 2024. The debtor's is in 2025.
    ({**S, "hearing_date": "2025-01-20"}, "2024 are not on file"),
    *(({**process, "hearing_date": day}, "2024 are not on file") for process in (S, C)
      for day in ("2025-01-02", "2025-01-03", "2025-01-06", "2025-01-10", "2025-01-13")),
    ({**C, "hearing_date": "2025-01-06", "documents_served_date": "2025-01-03"}, "2024 are not on file"),
    ({**S, "hearing_date": "2027-12-31", "garnishee_served_date": "2027-12-28"}, "2028 are not on file"),
    ({**S, "debtor_served_date": "2026-06-17"}, "needs garnishee_served_date"),
    ({**S, "garnishee_served_date": "2026-06-10", "debtor_served_date": "2026-06-09"}, "must not be before garnishee_served_date"),
    ({**S, "garnishee_served_date": "2026-06-30"}, "garnishee_served_date must be before hearing_date"),
    ({**S, "documents_served_date": "2026-06-10"}, "Leave out for garnishee: documents_served_date"),
    ({**C, "judgment_sum_cents": 100000}, "Leave out for charging_order: judgment_sum_cents"),
    ({**C, "documents_served_date": "2026-06-30"}, "documents_served_date must be before hearing_date"),
    ({**S, "judgment_sum_cents": 0}, "judgment_sum_cents"),
    ({**S, "judgment_sum_cents": 100000.0}, "judgment_sum_cents"),
]


@pytest.mark.parametrize(("case", "match"), BAD)
def test_bad_input_is_refused(case: dict, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, case)


@pytest.mark.parametrize("raw", [" 2026-03-10", "2026-03-10 ", "\t2026-03-10", "2026-03-10\n", "\u00a02026-03-10", " 1899-01-01"])
def test_spaces_around_a_date_are_refused(raw: str) -> None:
    for case, field in ((W, "issue_date"), ({**W, "check_date": "2026-04-01"}, "check_date"), (E, "judgment_date"), (S, "hearing_date")):
        with pytest.raises(ValueError, match="Invalid ISO date"):
            execute_tool(TOOL, {**case, field: raw})
    with pytest.raises(ValueError, match="Invalid ISO date"):
        execute_tool(TOOL, {**W, "extension_order_dates": ["2026-04-01", raw]})


def test_the_first_judgment_date_is_accepted() -> None:
    assert execute_tool(TOOL, {**E, "judgment_date": "1991-07-01"})["ok"] is True  # BAD has the day before.


def test_service_near_the_first_year_on_file() -> None:
    """The first hearings whose whole count falls in 2025. Counting back from 14 January, 2 January is the 8th open day."""
    assert execute_tool(TOOL, {**C, "hearing_date": "2025-01-14"})["documents"]["serve_by"] == "2025-01-02"
    assert execute_tool(TOOL, {**S, "hearing_date": "2025-01-24"})["garnishee"]["serve_by"] == "2025-01-02"


def test_bad_input_gives_422() -> None:
    RATE_LIMITER.configure(limit_rpm=len(BAD) + 1)
    try:
        client = TestClient(app)
        for case, _ in BAD:
            assert client.post(f"/v1/eval/{TOOL}", json=case).status_code == 422, case
        assert client.post(f"/v1/eval/{TOOL}", json=E).status_code == 200
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_receipts_of_a_mode_always_have_the_same_fields() -> None:
    def fields(receipts: list[dict]) -> set[tuple[str, ...]]:
        return {tuple(key for key in receipt if key != "lean_theorem_kinds") for receipt in receipts}  # Added outside the rule, with theorems.

    assert len(fields([enforce(by, "2020-03-10", step) for by in METHODS for step in (None, "2026-03-10", "2033-01-04")])) == 1
    assert len(fields([writ("2026-03-10"), writ("2026-03-10", "2027-05-04"), writ("2026-03-10", interpleader_summons_date="2026-05-04")])) == 1
    assert len(fields([serve(process, "2026-06-30") for process in ("garnishee", "charging_order")])) == 1


def test_notes_about_closed_offices() -> None:
    assert "The court offices are closed on 2027-02-28, so act by 2027-02-26." in enforce(SUMMARY, "2026-11-30")["notes"]
    assert not any("closed on" in note for note in enforce(SUMMARY, "2026-03-10")["notes"])
    assert "It is not certain on which days the court offices are open around 2032-05-03. Act early enough to allow for that." in writ("2031-05-05")["notes"]
    # The 12 years from 2014-06-06 end on a Saturday, whether or not a day is given.
    for step in (None, "2026-06-05"):
        assert "The court offices are closed on 2026-06-06, so act by 2026-06-05." in enforce("garnishee", "2014-06-06", step)["notes"]
    # A day long before the end of the 12 years needs no such note about them. The shorter periods keep theirs, because the receipt says to act in time.
    assert not any("not certain" in note for note in enforce("garnishee", "2026-01-05", "2026-06-02")["notes"])
    # Within a year of the end, the 12 years have such a note too. 366 days before it they do not.
    for step, warned in (("2028-01-18", True), ("2027-01-26", True), ("2027-01-25", False)):
        notes = enforce("garnishee", "2016-01-26", step)["notes"]
        assert any("open around 2028-01-26. Act early enough" in note for note in notes) is warned
    assert any("closed for most business from 2020-01-25" in note for note in enforce("garnishee", "2008-03-10", "2020-01-24")["notes"])
    for receipt, end in ((writ("2027-01-28", "2027-06-01"), "2028-01-26"), (enforce(SUMMARY, "2027-10-26", "2028-01-19"), "2028-01-26"),
                         (enforce("money_writ", "2017-01-05", "2027-06-01", leave_order_date="2027-01-28"), "2028-01-28")):
        assert receipt["verification_tier"] == TIER3
        assert f"It is not certain on which days the court offices are open around {end}. Act early enough to allow for that." in receipt["notes"]
    # Once the answer is unclear, the notes say why, and no longer tell the reader to act by a day that has passed.
    for receipt in (enforce(SUMMARY, "2026-11-30", "2027-03-01"), enforce("garnishee", "2014-06-06", "2026-06-08"),
                    enforce("garnishee", "2016-07-04", "2028-07-05")):
        assert receipt["verification_tier"] == TIER1
        assert any("not settled here" in note or "so the status is unclear" in note for note in receipt["notes"])
        assert not any("act by" in note.lower() or "act early" in note.lower() for note in receipt["notes"])
    # The 6 years are not carried on, so closed offices are not the reason there.
    unsettled = enforce("money_writ", "2020-05-31", "2026-05-31")
    assert unsettled["leave_needed"] == "unclear" and not any("closed on" in note for note in unsettled["notes"])
    # On a Saturday before they end no leave is needed, but no writ can be issued. The holidays of 2031 are not on file.
    for judgment, saturday, tier in (("2020-02-29", "2026-02-28", TIER3), ("2020-10-04", "2026-10-03", TIER3), ("2025-04-14", "2031-04-12", TIER1)):
        receipt = enforce("money_writ", judgment, saturday)
        assert (receipt["leave_needed"], receipt["verification_tier"]) == ("no", tier)
        assert f"The court offices are closed on {saturday}, so nothing can be issued that day." in receipt["notes"]
        assert not any("last day" in note for note in receipt["notes"])


def test_days_when_the_holidays_are_not_on_file() -> None:
    """Christmas Day of 2026 is on file and that of 2028 is not. Both can be the last day, and neither may be called in time."""
    for judgment, step in (("2026-09-25", "2026-12-25"), ("2028-09-25", "2028-12-25")):
        receipt = enforce(SUMMARY, judgment, step)
        assert (receipt["leave_needed"], receipt["without_leave"]["status"], receipt["verification_tier"]) == ("unclear", "unclear", TIER1)
    # 7 days before the end is early enough in any year. From the next day until the end is sure, the receipt is Tier 1.
    for step, status, tier in (("2028-12-18", "in_time", TIER3), ("2028-12-19", "unclear", TIER1), ("2029-01-01", "unclear", TIER1), ("2029-01-02", "over", TIER3)):
        receipt = enforce(SUMMARY, "2028-09-25", step)
        assert (receipt["without_leave"]["status"], receipt["verification_tier"]) == (status, tier), step
    for step, status, tier in (("2028-12-18", "in_time", TIER3), ("2028-12-19", "unclear", TIER1), ("2029-01-02", "over", TIER3)):
        receipt = enforce("garnishee", "2016-12-25", step)
        assert (receipt["twelve_years"]["status"], receipt["verification_tier"]) == (status, tier), step
        receipt = enforce("money_writ", "2026-01-05", step, leave_order_date="2027-12-25")
        assert (receipt["leave_order"]["status"], receipt["verification_tier"]) == (status, tier), step
    # The 6 years are not carried on, so the answer stays no, but the offices may be closed until they end.
    for step, tier in (("2028-12-17", TIER3), ("2028-12-18", TIER1), ("2028-12-24", TIER1)):
        receipt = enforce("money_writ", "2022-12-25", step)
        assert (receipt["leave_needed"], receipt["verification_tier"]) == ("no", tier), step
    # A writ that always needs leave does not depend on when the 6 years end, unless that decides whether the rule is listed.
    for step, tier in (("2028-12-20", TIER3), ("2028-12-25", TIER1)):
        receipt = enforce("writ_in_aid", "2022-12-25", step)
        assert (receipt["leave_rules"][0], receipt["verification_tier"]) == ("O. 46 r. 3", tier), step
    # With no day to judge, the receipt is about the end of the period, and its open days are not known.
    for by in METHODS:
        receipt = enforce(by, "2026-01-05")
        assert (receipt["twelve_years"]["last_open_day"], receipt["verification_tier"]) == (None, TIER1)


@pytest.mark.parametrize(("judgment", "step", "status", "tier", "closure"), [
    ("2008-03-10", "2020-03-10", "unclear", TIER1, ("2020-01-25", "2020-03-18")),
    ("2008-03-10", "2020-01-24", "in_time", TIER3, ("2020-01-25", "2020-03-18")),
    ("2008-03-10", "2020-01-25", "unclear", TIER1, ("2020-01-25", "2020-03-18")),
    ("2008-03-10", "2020-03-26", "over", TIER3, None),
    ("2010-04-20", "2022-04-20", "unclear", TIER1, ("2022-03-05", "2022-04-20")),
    # The period ends 4 days after the second closure, so the last day that was surely open is the one between the two.
    ("2008-05-26", "2020-05-19", "unclear", TIER1, ("2020-03-21", "2020-05-22")),
    ("2008-05-26", "2020-03-20", "in_time", TIER3, ("2020-03-21", "2020-05-22")),
])
def test_the_epidemic_closures(judgment: str, step: str, status: str, tier: str, closure: tuple[str, str] | None) -> None:
    receipt = enforce("garnishee", judgment, step)
    assert (receipt["twelve_years"]["status"], receipt["verification_tier"]) == (status, tier)
    closed_notes = [note for note in receipt["notes"] if "registries were closed" in note]
    assert len(closed_notes) == (1 if closure else 0)
    if closure:
        assert all(day in closed_notes[0] for day in closure) and closed_notes[0].endswith("so the status is unclear." if status == "unclear" else "Allow for that.")
    assert any("registries were closed" in note and "unclear" not in note for note in enforce("garnishee", judgment)["notes"])


def test_a_day_in_a_long_closure_is_named() -> None:
    # The period ends in the second closure of 2020, or years later, but the day asked about is in the first one.
    first = "closed for most business from 2020-01-25 to about 2020-03-18, and step_date is in that time"
    for judgment in ("2008-03-25", "2008-08-05", "2015-06-01"):
        receipt = enforce("garnishee", judgment, "2020-03-02")
        assert (receipt["twelve_years"]["status"], receipt["verification_tier"]) == ("in_time", TIER1)
        assert sum(first in note for note in receipt["notes"]) == 1
    # Once the 12 years are over, it no longer matters.
    over = enforce("garnishee", "2006-06-01", "2020-03-02")
    assert over["verification_tier"] == TIER3 and not any("registries were closed" in note for note in over["notes"])
    checked = writ("2019-06-03", "2020-03-02")
    assert (checked["apply_to_extend"]["status"], checked["verification_tier"]) == ("in_time", TIER1)
    assert any("and check_date is in that time" in note for note in checked["notes"])
    # The closure is named once if the period itself ends in it.
    assert sum("registries were closed" in note for note in enforce("garnishee", "2008-03-10", "2020-03-02")["notes"]) == 1
    # On the sixth anniversary the 6 years have no note of their own.
    assert any(first in note for note in enforce("money_writ", "2014-03-02", "2020-03-02")["notes"])


def test_no_advice_to_act_during_a_closure() -> None:
    for day, late in (("2020-01-24", False), ("2020-02-10", True), ("2020-03-09", True)):
        notes = writ("2019-03-11", day)["notes"]  # Valid until 2020-03-10.
        assert any(note.startswith("Apply before 2020-03-10.") for note in notes) is not late
        assert any(note.startswith("An application made by 2020-01-24 was certainly in time. If none was made before 2020-03-10, also ask") for note in notes) is late
        notes = enforce("money_writ", "2014-03-11", day)["notes"]
        assert any("issue the writ before that day" in note for note in notes) is not late
        assert any("so ask for leave to be safe" in note for note in notes) is late
    # Between the closures the offices were open, so a writ that ends on 2020-03-25 could still be extended in time.
    assert any(note.startswith("Apply before 2020-03-25.") for note in writ("2019-03-26", "2020-03-02")["notes"])


def test_the_notes_agree_with_each_other() -> None:
    notes = writ("2026-12-28", "2027-12-25")["notes"]  # Valid until Monday 2027-12-27, a holiday.
    assert any("The last safe day was 2027-12-24." in note for note in notes) and any("The last safe day to apply was 2027-12-24." in note for note in notes)
    # Leave is needed anyway, and the receipt says why it is not certain that O. 113 r. 7(1) is another reason.
    for judgment, step, unclear in (("2028-09-25", "2028-12-25", True), ("2026-09-25", "2026-12-25", True), ("2026-09-25", "2026-12-24", False), ("2026-09-25", "2026-12-29", False)):
        receipt = enforce(SUMMARY, judgment, step, leave_grounds=["party_changed"])
        assert any("whether leave is also needed under O. 113 r. 7(1)" in note for note in receipt["notes"]) is unclear
        assert receipt["verification_tier"] == (TIER1 if unclear else TIER3)
    assert not any("is also needed under" in note for note in enforce(SUMMARY, "2026-09-25", "2026-12-25")["notes"])
    # The leave and the 12 years end on the same day.
    for receipt in (enforce("writ_in_aid", "2008-03-07", leave_order_date="2019-03-07"), enforce("writ_in_aid", "2014-06-06", leave_order_date="2025-06-06")):
        assert len(receipt["notes"]) == len(set(receipt["notes"]))


def test_a_writ_that_ends_as_the_first_year_not_on_file_begins() -> None:
    # Valid until 2028-01-01. The application should be made by Friday 2027-12-31, but the next open day is in 2028.
    ends = {"ends": "2027-12-31", "last_open_day": None, "certainly_over_after": "2028-01-08"}
    for check, status, tier, late in ((None, None, TIER1, False), ("2027-12-24", "in_time", TIER3, False), ("2027-12-31", "unclear", TIER1, False),
                                      ("2028-01-04", "unclear", TIER1, True)):
        receipt = writ("2027-01-02", check)
        assert (receipt["apply_to_extend"], receipt["verification_tier"]) == ({**ends, "status": status}, tier), check
        assert any(note.startswith("Apply before 2028-01-01.") for note in receipt["notes"]) is not late
        assert any(note.startswith("An application made by 2027-12-24 was certainly in time. If none was made before 2028-01-01, also ask") for note in receipt["notes"]) is late
        assert any("not certain" in note for note in receipt["notes"])


def test_every_day_on_which_a_period_may_end_must_be_on_file(monkeypatch: pytest.MonkeyPatch) -> None:
    # New Year's Day 2025 is on file, but the last open day before it is in 2024.
    first = enforce("garnishee", "2013-01-01", "2024-12-31")
    assert (first["twelve_years"]["last_open_day"], first["twelve_years"]["status"], first["verification_tier"]) == (None, "unclear", TIER1)
    # 2022-12-31 is a Saturday. If 2022 were the last year on file, the next open day would not be known.
    monkeypatch.setattr(mcp_server, "load_holiday_coverage_years", lambda: {2022})
    last = enforce("garnishee", "2010-12-31", "2022-12-30")
    assert (last["twelve_years"]["last_open_day"], last["twelve_years"]["status"], last["verification_tier"]) == (None, "unclear", TIER1)


def test_no_receipt_is_tier_3_without_the_holidays_it_needs() -> None:
    """Every day around the end of each kind of period, for ends from 2019 to 2031. A Tier 3 receipt must not depend on a day that may be closed."""
    for end in [date(year, month, day) for year in (*range(2019, 2023), 2024, 2025, 2027, 2028, 2031) for month, day in ((1, 1), (1, 3), (3, 12), (12, 25), (12, 31))]:
        start = date(end.year - 12, end.month, end.day)
        for offset in range(-10, 12):
            step = end + offset * DAY
            receipt = enforce("garnishee", start.isoformat(), step.isoformat())
            known = receipt["twelve_years"]["last_open_day"] is not None
            if receipt["verification_tier"] == TIER3 and not known:
                # Once the period is over, it is enough that the days after it are on file.
                assert offset <= -7 or offset > 7 or (offset > 0 and end.year in mcp_server.load_holiday_coverage_years()), (end, step)
                assert receipt["twelve_years"]["status"] == ("in_time" if offset < 0 else "over"), (end, step)


def test_no_advice_to_act_in_time_once_it_is_too_late() -> None:
    for receipt in (enforce("money_writ", "2010-03-10", "2026-03-10"), writ("2024-03-10", "2026-03-10")):
        assert not any(note.startswith(("The court offices are closed", "It is not certain", "Apply before")) for note in receipt["notes"])
    # On the closed days just before, or on the sixth anniversary itself, no open day is left before that day.
    for day, late in (("2026-12-31", False), ("2027-01-01", True), ("2027-01-03", True), ("2027-01-04", True)):
        notes = writ("2026-01-05", day)["notes"]  # Valid until Monday 2027-01-04.
        assert any(note.startswith("Apply before") for note in notes) is not late
    for judgment, step, late in (("2020-03-10", "2026-03-09", False), ("2020-03-10", "2026-03-10", True), ("2020-10-05", "2026-10-03", True)):
        notes = enforce("money_writ", judgment, step)["notes"]
        assert any("issue the writ before that day" in note for note in notes) is not late
        assert any("so ask for leave to be safe" in note for note in notes) is late


def test_schema_and_files() -> None:
    assert len(METHODS) == len(set(METHODS)) == 10
    schema = TOOLS[0]["inputSchema"]
    assert schema["additionalProperties"] is False
    assert all(field.get("description") and "default" not in field for field in schema["properties"].values())
    raw = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts" / "pins" / NAME).read_text(encoding="utf-8"))
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(raw).hexdigest(), len(raw))


VECTORS = json.loads((ROOT / "vectors" / "suites" / NAME).read_text(encoding="utf-8"))["vectors"]


@pytest.mark.parametrize("vector", VECTORS, ids=lambda vector: vector["id"])
def test_vectors(vector: dict) -> None:
    receipt = execute_tool(vector["tool"], vector["input"])
    assert {key: receipt[key] for key in vector["expect"]} == vector["expect"]
