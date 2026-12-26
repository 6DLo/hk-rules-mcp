"""Cap. 347 (limitation), Cap. 336 and Cap. 338 (which court). Expected results come from the text of the Ordinances. The periods and limits
are written out here, and a day-by-day model answers "could the claim still be brought on this day?" without adding years to a date."""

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
from hk_rules_mcp.rules.cap347_cap336_limitation_forum import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_limitation_civil_forum_eval"
NAME = "cap347_cap336_limitation_forum.json"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
SMALL, DISTRICT, HIGH = "small_claims_tribunal", "district_court", "court_of_first_instance"
TODAY = "2026-12-25"
# Kind of claim: years, and years after a disability ends (s. 22).
PERIODS = {
    "contract": (6, 6), "tort": (6, 6), "sum_under_ordinance": (6, 6), "penalty_under_ordinance": (2, 6), "deed": (12, 6),
    "judgment": (12, 6), "contribution": (2, 2), "recover_land": (12, 6), "rent_arrears": (6, 6), "mortgage_principal": (12, 6),
    "mortgage_interest": (6, 6), "personal_injury": (3, 3),
}
CAN_ACKNOWLEDGE = ("contract", "deed", "judgment", "sum_under_ordinance", "recover_land", "rent_arrears", "mortgage_principal", "mortgage_interest")
AFTER_DEATH = ("estate_of_injured_person", "fatal_accident_dependant")
ON_LAND = ("recover_land", "mortgage_principal", "mortgage_interest")


def sue(kind: str, accrued: str, **changes) -> dict:
    return execute_tool(TOOL, {"mode": "limitation", "claim_type": kind, "accrual_date": accrued, **changes})


def court(kind: str, filed: str = TODAY, **changes) -> dict:
    return execute_tool(TOOL, {"mode": "forum", "proceeding_type": kind, "filing_date": filed, **changes})


def negligence(accrued: str, act: str, **changes) -> dict:
    return sue("negligence_no_injury", accrued, negligent_act_date=act, **changes)


def refuse(match: str, **case) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, case)


# --- How long, and from when -------------------------------------------------------------------------


@pytest.mark.parametrize("kind", PERIODS)
def test_each_period_and_the_day_after(kind: str) -> None:
    # Periods of 2, 6 and 12 years from 7 October 2014 end on a Friday, a Wednesday and a Wednesday. 3 years end on a Saturday.
    years = PERIODS[kind][0]
    accrued = date(2014, 10, 8 if years == 3 else 7)
    last = date(2014 + years, accrued.month, accrued.day)
    assert last.weekday() < 5 or years == 3
    status = {}
    for days in (-2, 0, 1, 7, 8):
        r = sue(kind, accrued.isoformat(), assessment_date=(last + timedelta(days=days)).isoformat())
        assert (r["period_ends"], r["years"], r["time_runs_from"]) == (last.isoformat(), years, accrued.isoformat())
        status[days] = r["status"]
    # 8 October 2017 is a Sunday, so the last safe day is the Friday before. The holidays for 2026 are on file, so there is no doubt then.
    after = "expired" if years == 12 else "unclear"
    assert status == {-2: "in_time", 0: "in_time" if years != 3 else "unclear", 1: after, 7: after, 8: "expired"}


@pytest.mark.parametrize("accrued, ends", [("2020-02-29", "2026-02-28"), ("2018-02-28", "2024-02-28"), ("2018-03-01", "2024-03-01")])
def test_leap_days(accrued: str, ends: str) -> None:
    assert sue("contract", accrued)["period_ends"] == ends


@pytest.mark.parametrize("accrued, ends, otherwise", [
    ("2021-03-11", "2027-03-10", "2027-03-11"), ("2020-02-29", "2026-02-28", None), ("2018-03-01", "2024-02-29", "2024-03-01")])
def test_a_right_that_arose_as_the_day_began(accrued: str, ends: str, otherwise: str | None) -> None:
    r = sue("contract", accrued, right_arose_at_start_of_day=True)
    assert r["period_ends"] == ends
    assert any(f"Otherwise it would end on {otherwise}" in note for note in r["notes"]) == (otherwise is not None)
    assert r["verification_tier"] == TIER1


def test_the_start_of_day_rule_applies_only_to_the_accrual_date() -> None:
    r = sue("contract", "2021-03-11", right_arose_at_start_of_day=True)
    assert (r["file_by"], r["last_day_if_extended"]) == ("2027-03-10", "2027-03-11")
    for later in ({"discovery_date": "2021-06-08"}, {"acknowledgment_dates": ["2021-06-08"]}):
        r = sue("contract", "2020-01-06", right_arose_at_start_of_day=True, **later)
        assert (r["period_ends"], r["verification_tier"]) == ("2027-06-08", TIER3)


@pytest.mark.parametrize("accrued, ends, file_by, extended", [
    ("2020-12-24", "2026-12-24", "2026-12-24", "2026-12-24"),  # A Thursday.
    ("2020-12-25", "2026-12-25", "2026-12-24", "2026-12-28"),  # Christmas Day, then a holiday on Saturday, then Sunday.
    ("2020-12-27", "2026-12-27", "2026-12-24", "2026-12-28"),
    ("2020-12-28", "2026-12-28", "2026-12-28", "2026-12-28"),
    ("2021-01-02", "2027-01-02", "2026-12-31", "2027-01-04"),  # The offices are also closed on Saturdays.
])
def test_days_when_the_court_offices_are_closed(accrued: str, ends: str, file_by: str, extended: str) -> None:
    r = sue("contract", accrued)
    assert (r["period_ends"], r["file_by"], r["last_day_if_extended"]) == (ends, file_by, extended)
    assert r["verification_tier"] == (TIER3 if file_by == extended else TIER1)
    status = {day: sue("contract", accrued, assessment_date=day)["status"] for day in (file_by, extended)}
    assert status[file_by] == "in_time" and status[extended] == ("in_time" if file_by == extended else "unclear")
    late = (date.fromisoformat(extended) + timedelta(days=1)).isoformat()
    assert sue("contract", accrued, assessment_date=late)["status"] == "expired"


def test_years_without_a_holiday_file() -> None:
    r = sue("contract", "2026-06-07")  # 7 June 2032 is a Monday.
    assert (r["period_ends"], r["file_by"], r["last_day_if_extended"], r["verification_tier"]) == ("2032-06-07", None, None, TIER1)
    assert any("Monday" in note for note in r["notes"])
    assert sue("contract", "2026-06-05")["verification_tier"] == TIER1  # A Saturday.
    # The end of 2027 is on file, but the next open day is not.
    assert sue("contract", "2021-12-31")["file_by"] == "2027-12-31"
    # 1 January 2025 is a holiday on file, but the day before is not on file.
    r = sue("contract", "2019-01-01")
    assert (r["period_ends"], r["file_by"], r["last_day_if_extended"]) == ("2025-01-01", None, None)
    late = [sue("contract", "2013-02-01", right_arose_at_start_of_day=True, assessment_date=day)["status"] for day in ("2019-02-08", "2019-02-09")]
    assert late == ["unclear", "expired"]
    status = [sue("contract", "2013-01-31", assessment_date=day)["status"] for day in ("2019-01-31", "2019-02-01", "2019-02-07", "2019-02-08")]
    assert status == ["in_time", "unclear", "unclear", "expired"]


# --- Later knowledge, hidden facts and disability ------------------------------------------------------


def test_personal_injury_runs_from_the_later_date() -> None:
    assert sue("personal_injury", "2022-05-04")["period_ends"] == "2025-05-04"
    assert sue("personal_injury", "2022-05-04", knowledge_date="2022-05-04")["period_ends"] == "2025-05-04"
    assert sue("personal_injury", "2022-05-04", knowledge_date="2022-05-05")["period_ends"] == "2025-05-05"
    assert sue("personal_injury", "2022-05-04", knowledge_date="2021-01-01")["period_ends"] == "2025-05-04"
    # A disease from decades ago (s. 38(1)).
    assert sue("personal_injury", "1970-01-01", knowledge_date="2024-03-05")["period_ends"] == "2027-03-05"


def test_negligence_without_injury() -> None:
    # The 3 years matter only if they end after the 6 years, that is, if knowledge came more than 3 years after the damage.
    assert negligence("2018-03-06", "2018-01-02", knowledge_date="2021-03-06")["sections"] == ["Cap. 347 s. 31(4)(a)"]
    r = negligence("2018-03-06", "2018-01-02", knowledge_date="2021-03-07")
    assert (r["period_ends"], r["sections"], r["time_runs_from_field"]) == ("2024-03-07", ["Cap. 347 s. 31(4)(b)"], "knowledge_date")
    assert negligence("2018-03-06", "2018-01-02", knowledge_date="2018-03-06")["sections"] == ["Cap. 347 s. 4(1)(a)"]
    # 15 years from the act: it can end the claim within 6 years of the damage, and before anyone knows of it.
    r = negligence("2022-05-05", "2012-04-07")
    assert (r["period_ends"], r["sections"]) == ("2027-04-07", ["Cap. 347 s. 32(1)"])
    assert negligence("2014-05-05", "2005-05-05", knowledge_date="2017-05-05")["sections"] == ["Cap. 347 s. 31(4)(a)"]
    # Neither rule applies if the defendant hid the facts (s. 26(6)).
    r = negligence("2005-05-05", "2005-05-05", knowledge_date="2024-04-06", discovery_date="2024-04-06")
    assert (r["period_ends"], r["sections"]) == ("2030-04-06", ["Cap. 347 s. 4(1)(a)", "Cap. 347 s. 26(1)", "Cap. 347 s. 26(6)"])


def test_section_22_against_the_15_years_whatever_the_ordinary_period() -> None:
    """s. 22(1) allows 6 years from the end of the disability "notwithstanding that the period of limitation had expired", so later knowledge, or an
    ordinary period that ends later, does not remove the doubt."""
    def doubt(r: dict) -> bool:
        return any("prevails" in note for note in r["notes"])

    ill = {"disability_from": "1991-08-21", "disability_until": "2002-09-17"}
    for knowledge in ({}, {"knowledge_date": "2005-06-01"}, {"knowledge_date": "2005-09-20"}, {"knowledge_date": "2006-01-03"}):
        # 15 years from the act end on 1 January 2003, and 6 years from the disability on 16 or 17 September 2008.
        got = [negligence("1999-04-05", "1988-01-01", **ill, **knowledge, assessment_date=day) for day in ("2007-06-01", "2008-09-24", "2008-09-25")]
        assert [(r["period_ends"], r["status"], r["verification_tier"]) for r in got] == [
            ("2003-01-01", "unclear", TIER1), ("2003-01-01", "unclear", TIER1), ("2003-01-01", "expired", TIER1)]
    # The disability ended the day after the damage, so s. 22 ends with the ordinary 6 years, but both are later than the 15 years.
    got = [negligence("2015-06-01", "2004-06-01", disability_from="2000-01-01", disability_until="2015-06-02", assessment_date=day)
           for day in ("2021-06-09", "2021-06-10")]
    assert [(r["period_ends"], r["status"], doubt(r)) for r in got] == [("2019-06-01", "unclear", True), ("2019-06-01", "expired", True)]
    # It had ended by the day of the damage.
    r = negligence("2015-06-01", "2004-06-01", disability_from="2000-01-01", disability_until="2015-06-01")
    assert r["period_ends"] == "2019-06-01" and not doubt(r)
    # s. 22 ends before the 15 years, so it cannot help. Only knowledge would allow longer, and s. 32(2)(b) rules that out.
    for until, unsettled in (("2014-05-05", False), ("2014-05-06", True)):
        r = negligence("2005-05-05", "2005-05-05", knowledge_date="2019-01-07", disability_from="2000-01-01", disability_until=until)
        assert (r["period_ends"], doubt(r)) == ("2020-05-05", unsettled)
    assert doubt(negligence("2005-05-05", "2005-05-05", knowledge_date="2019-01-07", disability_from="2000-01-01"))


def test_a_negligent_act_after_the_damage_began() -> None:
    # The 15 years run from the last of several acts (s. 32(1)), so this is allowed, but it can also be a mistake.
    first, last = "2010-05-04", "2012-05-04"
    r = negligence(first, last, knowledge_date="2025-01-06")
    assert (r["period_ends"], r["sections"], r["verification_tier"]) == ("2027-05-04", ["Cap. 347 s. 32(1)"], TIER1)
    warned = {act: any("check both dates" in note for note in negligence(first, act, knowledge_date="2025-01-06")["notes"])
              for act in ("2010-05-03", first, "2010-05-05", last)}
    assert warned == {"2010-05-03": False, first: False, "2010-05-05": True, last: True}
    # 4 June 2026 is an ordinary Thursday, so only the dates can put the answer in doubt.
    assert [negligence("2020-06-04", act)["verification_tier"] for act in ("2020-06-04", "2020-06-05")] == [TIER3, TIER1]
    # If the facts were still hidden, the 15 years do not apply (s. 26(6)), and the date of the act makes no difference.
    r = negligence("2020-06-04", "2020-06-05", discovery_date="2020-06-05")
    assert r["verification_tier"] == TIER3 and not any("check both dates" in note for note in r["notes"])


def test_a_date_after_the_claim_was_issued() -> None:
    """Following the message must give the right answer: a claimant who still did not know is in time."""
    issued, later = "2024-06-03", "2024-06-04"
    for kind, accrued, field, more in (
        ("personal_injury", "2015-01-05", "knowledge_date", {}), ("negligence_no_injury", "2015-01-05", "knowledge_date", {"negligent_act_date": "2015-01-05"}),
        ("contract", "2010-01-04", "discovery_date", {}), ("personal_injury", "2015-01-05", "discovery_date", {}),
        ("estate_of_injured_person", "2015-01-05", "claimant_knowledge_date", {"death_date": "2016-01-05"}),
        ("fatal_accident_dependant", "2015-01-05", "claimant_knowledge_date", {"death_date": "2016-01-05"}),
    ):
        case = {"mode": "limitation", "claim_type": kind, "accrual_date": accrued, **more}
        refuse(f"{field} must not be after assessment_date.*give the assessment_date as {field}. Do not leave it out", **case, assessment_date=issued,
               **{field: later})
        assert execute_tool(TOOL, {**case, "assessment_date": issued, field: issued})["status"] == "in_time"
        assert execute_tool(TOOL, {**case, "assessment_date": later, field: later})["status"] == "in_time"
        assert execute_tool(TOOL, {**case, "assessment_date": issued})["status"] == "expired"  # Why it must not be left out.
        assert execute_tool(TOOL, {**case, field: later})["status"] is None  # Nothing to compare it with.
    act = {"mode": "limitation", "claim_type": "negligence_no_injury", "accrual_date": "2015-01-05", "assessment_date": issued}
    refuse("negligent_act_date must not be after assessment_date.*the last one before the claim is issued", **act, negligent_act_date=later)
    assert execute_tool(TOOL, {**act, "negligent_act_date": issued})["ok"]
    # After a death the injured person's own knowledge is limited by the date of death, so the message is about that date.
    refuse("knowledge_date is about the injured person.*give the death_date as knowledge_date. Do not leave it out", **FATAL, knowledge_date=later,
           assessment_date=issued)
    died = {"death_date": "2020-01-06", "assessment_date": "2022-06-01"}
    r = sue("estate_of_injured_person", "2015-01-05", knowledge_date="2020-01-06", **died)
    assert (r["status"], r["period_ends"]) == ("in_time", "2023-01-06")
    assert sue("estate_of_injured_person", "2015-01-05", **died)["status"] == "expired"  # Why it must not be left out.


def test_fraud_concealment_or_mistake() -> None:
    r = sue("contract", "2010-01-04", discovery_date="2021-06-08")
    assert (r["period_ends"], r["time_runs_from_field"]) == ("2027-06-08", "discovery_date")
    assert sue("contract", "2010-01-04", discovery_date="2009-01-01")["period_ends"] == "2016-01-04"
    assert sue("personal_injury", "2020-01-06", knowledge_date="2021-01-06", discovery_date="2023-01-06")["period_ends"] == "2026-01-06"


def test_disability() -> None:
    child = {"disability_from": "2002-04-10", "disability_until": "2020-04-10"}
    assert sue("personal_injury", "2015-01-05", **child)["period_ends"] == "2023-04-09"
    assert sue("contract", "2015-01-05", **child)["period_ends"] == "2026-04-09"
    assert sue("contribution", "2015-01-05", **child)["period_ends"] == "2022-04-09"
    # A 12-year period that ends later is kept.
    assert sue("deed", "2019-01-07", **child)["period_ends"] == "2031-01-07"
    # It must exist when the right arises, and a person is an adult for the whole of the 18th birthday.
    for day, ends in (("2020-04-09", "2026-04-09"), ("2020-04-10", "2026-04-10")):
        r = sue("contract", day, **child)
        assert r["period_ends"] == ends
        assert any("did not exist" in note for note in r["notes"]) == (day == "2020-04-10")
    assert any("did not exist" in note for note in sue("contract", "2002-04-09", **child)["notes"])
    r = sue("personal_injury", "2000-01-03", disability_from="2000-01-03", assessment_date=TODAY)
    assert (r["period_ends"], r["status"], r["time_runs_from"]) == (None, "in_time", None)
    # A penalty: only an aggrieved party has the extension, so the ordinary period is given and the longer one is named.
    r = sue("penalty_under_ordinance", "2015-01-05", **child, assessment_date="2026-04-09")
    assert (r["period_ends"], r["status"], r["verification_tier"]) == ("2017-01-05", "unclear", TIER1)
    longer = "aggrieved party, the disability extends the period to 2026-04-09, or to 2026-04-10 if its first day does not count (s. 22(1)(d))"
    assert any(longer in note for note in r["notes"])
    assert sue("penalty_under_ordinance", "2015-01-05", **child, assessment_date="2026-04-13")["status"] == "expired"
    r = sue("penalty_under_ordinance", "2015-01-05", disability_from="2002-04-10", assessment_date=TODAY)
    assert (r["status"], any("until 6 years after it ends" in note for note in r["notes"])) == ("unclear", True)


def test_the_15_years_end_on_one_day() -> None:
    """The 15 years run from the act, so it makes no difference to them whether another period counts its first day."""
    act = "2010-06-10"  # 15 years end on Tuesday 10 June 2025.
    at_knowledge = {"knowledge_date": "2019-07-02", "disability_from": "2019-01-01"}
    # The other period ends on 10 or 11 June: 3 years from the end of a disability (s. 22A), or 6 years from the start of a day.
    for accrued, case in ((act, {**at_knowledge, "disability_until": "2022-06-11"}), ("2019-06-11", {"right_arose_at_start_of_day": True})):
        got = [negligence(accrued, act, **case, assessment_date=day) for day in ("2025-06-10", "2025-06-11")]
        assert [r["status"] for r in got] == ["in_time", "expired"]
        for r in got:
            assert (r["period_ends"], r["last_day_if_extended"], r["sections"], r["verification_tier"]) == (
                "2025-06-10", "2025-06-10", ["Cap. 347 s. 32(1)"], TIER3)
    # A day earlier, both possible days are within the 15 years.
    r = negligence(act, act, **at_knowledge, disability_until="2022-06-10")
    assert (r["period_ends"], r["last_day_if_extended"], r["sections"][-1]) == ("2025-06-09", "2025-06-10", "Cap. 347 s. 22A")
    # Whether the 15 years also cut s. 22(1) is not settled, so there 11 June can still be argued.
    got = [negligence("2015-06-10", act, disability_from="2000-01-01", disability_until="2019-06-11", assessment_date=day)
           for day in ("2025-06-10", "2025-06-11", "2025-06-12")]
    assert [r["status"] for r in got] == ["in_time", "unclear", "expired"]
    for r in got:
        assert (r["period_ends"], r["sections"], r["verification_tier"]) == ("2025-06-10", ["Cap. 347 s. 32(1)"], TIER1)
        assert any("prevails" in note for note in r["notes"])


@pytest.mark.parametrize("kind", ON_LAND)
def test_the_30_years_for_land_and_the_first_day(kind: str) -> None:
    """Section 22(1)(c) counts from the same event as the ordinary period, in the same words, so it counts the first day in the same way."""
    def answers(*days: str, **case) -> list[tuple]:
        got = [sue(kind, "1996-06-10", disability_from="1990-01-01", **case, assessment_date=day) for day in days]
        return [(r["period_ends"], r["last_day_if_extended"], r["status"], r["verification_tier"]) for r in got]

    start = {"right_arose_at_start_of_day": True}
    # 30 years end on Wednesday 10 June 2026. 6 years from the end of the disability end on the 10th or the 11th, which is too late.
    end = "2026-06-10"
    assert answers(end, "2026-06-11", disability_until="2020-06-11") == [(end, end, "in_time", TIER3), (end, end, "expired", TIER3)]
    # A day earlier, both possible days are within the 30 years.
    assert answers(end, "2026-06-11", disability_until="2020-06-10") == [("2026-06-09", end, status, TIER1) for status in ("unclear", "expired")]
    # If the right arose as 10 June 1996 began, the 30 years end on 9 June, or on the 10th if that day does not count.
    for more in ({}, {"disability_until": "2020-06-11"}, {"disability_until": "2020-06-10"}, {"disability_until": "2021-01-01"}):
        assert answers("2026-06-09", end, "2026-06-11", **start, **more) == [
            ("2026-06-09", end, status, TIER1) for status in ("in_time", "unclear", "expired")]


def test_a_hidden_fact_found_before_the_damage() -> None:
    """Section 26(6) takes away the 3 and 15 years in ss. 31 and 32 from an action "to which subsection (1)(b) applies". No decision was found on
    whether it does if the claimant had found the hidden fact by the day the right arose."""
    def answer(accrued: str, act: str, day: str, **case) -> tuple:
        r = negligence(accrued, act, assessment_date=day, **case)
        return r["period_ends"], r["status"], r["verification_tier"], any("No decision was found on whether s. 26(6)" in note for note in r["notes"])

    # 15 years from the act end on 2 January 2016, before the damage. Without them the 6 years end on 2 March 2027.
    for found in ("2010-05-04", "2020-05-04", "2021-03-01", "2021-03-02"):
        got = [answer("2021-03-02", "2001-01-02", day, discovery_date=found) for day in ("2026-12-24", "2027-03-02", "2027-03-10")]
        assert got == [("2016-01-02", status, TIER1, True) for status in ("unclear", "unclear", "expired")]
    # A day later the fact was still hidden when the right arose, so s. 26(6) applies.
    assert answer("2021-03-02", "2001-01-02", "2026-12-24", discovery_date="2021-03-03") == ("2027-03-03", "in_time", TIER3, False)
    # The other way round: only s. 31 gives 3 years from the day the claimant knew of the damage.
    late = {"discovery_date": "2014-05-05", "knowledge_date": "2024-02-05"}
    got = [answer("2015-03-02", "2013-01-02", day, **late) for day in ("2026-12-22", "2027-02-05", "2027-02-15")]
    assert got == [("2021-03-02", status, TIER1, True) for status in ("unclear", "unclear", "expired")]
    r = negligence("2015-03-02", "2013-01-02", **late)
    assert r["sections"] == ["Cap. 347 s. 4(1)(a)", "Cap. 347 s. 26(6)"] and any("ends on 2027-02-05" in note for note in r["notes"])
    # Only when the fact was still hidden does the receipt say that ss. 31 and 32 do not apply.
    for found, settled in (("2014-05-05", False), ("2015-03-02", False), ("2015-03-03", True)):
        notes = negligence("2015-03-02", "2013-01-02", discovery_date=found, knowledge_date="2024-02-05")["notes"]
        assert [any(text in note for note in notes) for text in ("ss. 31 and 32 do not apply", "No decision was found on whether")] == [settled, not settled]
    # Both give the same day, so the doubt makes no difference.
    assert answer("2019-03-04", "2018-01-02", "2025-03-04", discovery_date="2019-03-04") == ("2025-03-04", "in_time", TIER3, True)
    # Section 22 does not lose its later end: without the 15 years it gives 6 years from the end of the disability, or no end yet.
    ill = {"discovery_date": "2015-01-05", "disability_from": "2000-01-01"}
    got = [answer("2015-06-01", "2010-06-01", day, **ill, disability_until="2020-02-04") for day in ("2025-05-30", "2026-02-04", "2026-02-05")]
    assert got == [("2025-06-01", status, TIER1, True) for status in ("in_time", "unclear", "expired")]
    assert answer("2015-06-01", "2010-06-01", "2099-12-31", **ill) == ("2025-06-01", "unclear", TIER1, True)
    # The note names the other end. If that differs only because its first day may not count, it names that later day.
    def other_end(accrued: str, act: str, **case) -> tuple:
        r = negligence(accrued, act, right_arose_at_start_of_day=True, **case)
        return r["period_ends"], r["status"], [note.split("Otherwise the period ")[1] for note in r["notes"] if "Otherwise the period " in note]

    # 15 years from the act end on 10 June 2025, and the 6 years on 10 or 11 June 2025.
    for day, status in (("2025-06-10", "in_time"), ("2025-06-11", "unclear"), ("2025-06-12", "expired")):
        got = other_end("2019-06-11", "2010-06-10", discovery_date="2019-06-11", assessment_date=day)
        assert got == ("2025-06-10", status, ["ends on 2025-06-11, if its first day does not count."])
    assert other_end("2021-03-02", "2001-01-02", discovery_date="2021-03-01", assessment_date="2027-03-02") == (
        "2016-01-02", "unclear", ["ends on 2027-03-01, or on 2027-03-02 if its first day does not count."])
    # The date of the act matters again, so the warning about an act after the damage does too.
    for found, warned in (("2020-06-04", True), ("2020-06-05", False)):
        r = negligence("2020-06-04", "2020-06-05", discovery_date=found)
        assert (r["verification_tier"] == TIER1, any("check both dates" in note for note in r["notes"])) == (warned, warned)


def test_disability_limits() -> None:
    # 30 years for land (s. 22(1)(c)).
    assert sue("recover_land", "1995-08-01", disability_from="1990-01-01")["period_ends"] == "2025-08-01"
    assert sue("recover_land", "1995-08-01", disability_from="1990-01-01", disability_until="2024-01-02")["period_ends"] == "2025-08-01"
    assert sue("recover_land", "1995-08-01", disability_from="1990-01-01", disability_until="2016-01-05")["period_ends"] == "2022-01-04"
    # Disability at the date of knowledge only (s. 22A), and the 15-year limit on it.
    ill = {"disability_from": "2020-01-01", "disability_until": "2023-02-03"}
    r = negligence("2015-06-01", "2015-06-01", knowledge_date="2021-01-04", **ill)
    assert (r["period_ends"], r["sections"][-1]) == ("2026-02-02", "Cap. 347 s. 22A")
    assert negligence("2015-06-01", "2009-06-01", knowledge_date="2021-01-04", **ill)["period_ends"] == "2024-06-01"
    # A disability that had ended by the date of knowledge does not count.
    r = negligence("2015-06-01", "2015-06-01", knowledge_date="2021-01-04", disability_from="2020-01-01", disability_until="2021-01-04")
    assert r["period_ends"] == "2024-01-04" and any("did not exist" in note for note in r["notes"])
    # If the 6-year period applies, s. 22A does not.
    assert negligence("2015-06-01", "2015-06-01", knowledge_date="2016-01-04", **{**ill, "disability_from": "2016-01-01"})["period_ends"] == "2021-06-01"
    r = negligence("2015-06-01", "2010-06-01", disability_from="2000-01-01")
    assert (r["period_ends"], r["verification_tier"]) == ("2025-06-01", TIER1)
    assert any("prevails" in note for note in r["notes"])
    # Whether the 15-year limit prevails is not settled, so the claim is not called out of time while s. 22 might still allow it.
    assert negligence("2015-06-01", "2010-06-01", disability_from="2000-01-01", assessment_date=TODAY)["status"] == "unclear"
    # The doubt does not arise under s. 22A.
    r = negligence("2015-06-01", "2009-06-01", knowledge_date="2021-01-04", **ill)
    assert not any("prevails" in note for note in r["notes"]) and r["verification_tier"] == TIER1  # A Saturday, with no holiday file.
    ended = {"disability_from": "2000-01-01", "disability_until": "2020-02-04"}
    status = [negligence("2015-06-01", "2010-06-01", **ended, assessment_date=day)["status"] for day in ("2025-05-30", "2026-02-04", "2026-02-05")]
    assert status == ["in_time", "unclear", "expired"]
    # The later date is a Sunday, so the Monday is still arguable.
    ended = {"disability_from": "2001-12-28", "disability_until": "2019-12-28"}
    status = [negligence("2005-01-10", "2005-01-10", **ended, assessment_date=day)["status"] for day in ("2025-12-29", "2025-12-30")]
    assert status == ["unclear", "expired"]
    r = sue("recover_land", "1995-08-01", disability_from="1990-01-01")
    assert (r["time_runs_from"], r["time_runs_from_field"]) == ("1995-08-01", "accrual_date")


# --- Acknowledgment and death --------------------------------------------------------------------------


def test_acknowledgment() -> None:
    r = sue("contract", "2018-04-10", acknowledgment_dates=["2022-09-14"])
    assert (r["period_ends"], r["revived_by_acknowledgment"], r["time_runs_from_field"]) == ("2028-09-14", False, "acknowledgment_dates")
    for day, revived in (("2024-04-10", False), ("2024-04-11", True)):
        r = sue("contract", "2018-04-10", acknowledgment_dates=[day])
        assert (r["period_ends"], r["revived_by_acknowledgment"]) == (f"2030-04-{day[-2:]}", revived)
        assert any("revives a debt" in note for note in r["notes"]) == revived
    # An acknowledgment that makes no difference is not given as the reason.
    r = sue("contract", "2010-01-04", acknowledgment_dates=["2012-01-04"], disability_from="2002-04-10", disability_until="2020-04-10")
    assert (r["period_ends"], r["sections"]) == ("2026-04-09", ["Cap. 347 s. 4(1)(a)", "Cap. 347 s. 22(1)"])
    # Title to land ends with the period, so a later acknowledgment does nothing (s. 17).
    assert sue("recover_land", "2010-07-05", acknowledgment_dates=["2022-07-05"])["period_ends"] == "2034-07-05"
    r = sue("recover_land", "2010-07-05", acknowledgment_dates=["2022-07-06"])
    assert (r["period_ends"], r["revived_by_acknowledgment"]) == ("2022-07-05", False)
    # Within a week of the end, the last day could have been carried on, so the answer is not certain.
    for day, status, tier in (("2022-07-12", "unclear", TIER1), ("2022-07-13", "expired", TIER3)):
        r = sue("recover_land", "2010-07-05", acknowledgment_dates=[day], assessment_date=TODAY)
        assert (r["status"], r["verification_tier"]) == (status, tier)


def test_several_acknowledgments_are_taken_in_turn() -> None:
    # The owner's title was acknowledged in 2010 and 2018, each time before the 12 years ran out.
    r = sue("recover_land", "2000-03-01", acknowledgment_dates=["2010-03-01", "2018-03-01"], assessment_date=TODAY)
    assert (r["period_ends"], r["status"]) == ("2030-03-01", "in_time")
    assert sue("recover_land", "2000-03-01", acknowledgment_dates=["2018-03-01"])["period_ends"] == "2012-03-01"
    # Once the title has ended, later acknowledgments do not count either.
    assert sue("recover_land", "2000-03-01", acknowledgment_dates=["2010-03-01", "2022-03-20", "2023-03-01"])["period_ends"] == "2022-03-01"
    # A debt paid every year until 2020 was never out of time.
    yearly = [f"{year}-06-01" for year in range(2010, 2021)]
    r = sue("contract", "2010-01-04", acknowledgment_dates=yearly)
    assert (r["period_ends"], r["revived_by_acknowledgment"], r["notes"][:-1]) == ("2026-06-01", False, [])
    r = sue("contract", "2010-01-04", acknowledgment_dates=["2016-01-05", *yearly[7:]])
    assert (r["period_ends"], r["revived_by_acknowledgment"]) == ("2026-06-01", True)
    # The first acknowledgment came a day late, or in time if the title lasted until the offices opened. The second depends on it.
    r = sue("recover_land", "2013-11-01", acknowledgment_dates=["2025-11-03", "2026-05-04"], assessment_date=TODAY)
    assert (r["period_ends"], r["status"], r["verification_tier"]) == ("2025-11-01", "unclear", TIER1)
    assert sue("recover_land", "2013-11-01", acknowledgment_dates=["2025-11-04"], assessment_date=TODAY)["status"] == "expired"
    status = [sue("recover_land", "2013-11-01", acknowledgment_dates=["2025-11-03", "2026-05-04"], assessment_date=day)["status"]
              for day in ("2038-05-04", "2038-05-20")]
    assert status == ["unclear", "expired"]


def test_acknowledgment_of_a_judgment_debt() -> None:
    r = sue("judgment", "2014-07-08", acknowledgment_dates=["2020-07-08"])
    assert (r["period_ends"], r["verification_tier"]) == ("2032-07-08", TIER1)
    assert any("[2019] HKCFI 2888" in note for note in r["notes"])
    r = sue("judgment", "2014-07-08")
    assert r["period_ends"] == "2026-07-08" and r["verification_tier"] == TIER3 and not any("2888" in note for note in r["notes"])


def test_acknowledgment_while_an_adult() -> None:
    # The creditor was 10 when the debt arose and an adult when it was acknowledged. The receipt must not say there was no disability.
    r = sue("contract", "2010-01-04", acknowledgment_dates=["2020-06-01"], disability_from="2000-01-01", disability_until="2018-01-01")
    assert r["period_ends"] == "2026-06-01" and not any("disability" in note for note in r["notes"])


def test_an_injured_child_who_dies() -> None:
    child = {"injured_disability_from": "2005-01-01"}
    for kind in AFTER_DEATH:
        # Injured at 10 and died at 15, after the ordinary 3 years: s. 22 gives 3 years from the death.
        assert sue(kind, "2015-03-02", death_date="2020-03-02", **child)["period_ends"] == "2023-03-02"
        r = sue(kind, "2015-03-02", death_date="2020-03-02", assessment_date="2021-03-02")
        assert (r["status"], r["verification_tier"]) == ("expired", TIER1)
        assert any("give injured_disability_from" in note for note in r["notes"])
        # Came of age on 1 January 2023, so in time until 31 December 2025. 1 January 2026 was a holiday and the next day a Friday.
        adult = {**child, "injured_disability_until": "2023-01-01"}
        # If still in time on 2 January, a dependant has 3 years from the death, but the estate has only the injured person's own time.
        possible = "expired" if kind.startswith("estate") else "unclear"
        for died, status, tier in (("2026-01-02", possible, TIER1), ("2026-01-05", "expired", TIER3)):
            late = sue(kind, "2015-03-02", death_date=died, assessment_date="2026-02-02", **adult)
            assert (late["status"], late["period_ends"], late["verification_tier"]) == (status, "2025-12-31", tier)
        # The disability began after the injury, so it makes no difference.
        assert sue(kind, "2015-03-02", death_date="2020-03-02", injured_disability_from="2016-01-01")["period_ends"] == "2018-03-02"
    same_day = sue("estate_of_injured_person", "2015-03-02", death_date="2020-03-02", injured_disability_until="2020-03-02", **child)
    assert same_day["period_ends"] == "2023-03-01"
    adult = {**child, "injured_disability_until": "2023-01-01"}
    # The estate has only what was left of the injured person's own time. A dependant has 3 years from the death.
    r = sue("estate_of_injured_person", "2015-03-02", death_date="2024-05-06", claimant_knowledge_date="2025-01-06", **adult)
    assert (r["period_ends"], r["sections"]) == ("2025-12-31", ["Cap. 347 s. 27(4)", "Cap. 347 s. 22(1)"])
    assert any("claimant_knowledge_date makes no difference" in note for note in r["notes"])
    notes = sue("estate_of_injured_person", "2015-03-02", death_date="2024-05-06", **adult)["notes"]
    assert not any("claimant knew" in note for note in notes)
    assert any("claimant knew" in note for note in sue("estate_of_injured_person", "2022-01-20", death_date="2024-08-06")["notes"])
    assert sue("fatal_accident_dependant", "2015-03-02", death_date="2024-05-06", **adult)["period_ends"] == "2027-05-06"
    # A death within the ordinary 3 years: s. 27(5) applies and never ends before s. 22.
    ill = {"injured_disability_from": "2010-01-01", "injured_disability_until": "2016-12-01"}
    assert sue("estate_of_injured_person", "2015-03-02", death_date="2018-03-02", **ill)["period_ends"] == "2021-03-02"
    r = sue("estate_of_injured_person", "2015-03-02", death_date="2018-03-03", **ill)
    assert (r["period_ends"], r["time_runs_from_field"]) == ("2019-11-30", "injured_disability_until")
    r = sue("estate_of_injured_person", "2015-03-02", death_date="2017-03-01", claimant_knowledge_date="2018-03-01", **child)
    assert (r["period_ends"], r["sections"]) == ("2021-03-01", ["Cap. 347 s. 27(5)"])


def test_a_death_just_after_a_period_that_ended_on_a_closed_day() -> None:
    for kind in AFTER_DEATH:
        # The 3 years ended on Sunday 2 November 2025. The offices opened again on the Monday.
        status = [sue(kind, "2022-11-02", death_date=day, assessment_date=TODAY)["status"] for day in ("2025-11-03", "2025-11-04")]
        assert status == ["unclear", "expired"]
        # Even if they were still in time, 3 years from the death end on Friday 3 November 2028. The holidays for 2028 are not on file.
        status = [sue(kind, "2022-11-02", death_date="2025-11-03", assessment_date=day)["status"] for day in ("2028-11-10", "2028-11-11")]
        assert status == ["unclear", "expired"]
        assert sue(kind, "2022-11-02", death_date="2025-11-03")["status"] == "unclear"
    child = {"disability_from": "2015-01-01", "disability_until": "2033-01-01"}
    status = [sue("fatal_accident_dependant", "2022-11-02", death_date="2025-11-03", **child, assessment_date=day)["status"]
              for day in ("2036-01-08", "2036-01-09")]
    assert status == ["unclear", "expired"]


def test_when_the_registries_were_closed_for_weeks() -> None:
    # The registries reopened in stages. In 2022: the High Court on 12 April, the District Court on 14 April and the Lands Tribunal on 21 April
    # (www.info.gov.hk/gia/general/202203/31/P2022033000428.htm).
    for accrued, last_unclear in (("2016-03-21", "2022-04-27"), ("2016-03-05", "2022-04-27"), ("2014-02-06", "2020-03-25"), ("2014-04-15", "2020-05-29")):
        after = (date.fromisoformat(last_unclear) + timedelta(days=1)).isoformat()
        r = sue("contract", accrued, assessment_date=last_unclear)
        assert (r["status"], r["verification_tier"]) == ("unclear", TIER1)
        assert any("registries were closed for most business" in note for note in r["notes"])
        assert sue("contract", accrued, assessment_date=after)["status"] == "expired"
    for accrued, inside in (("2016-04-20", True), ("2016-04-21", False), ("2016-03-04", False)):
        assert any("registries were closed" in note for note in sue("contract", accrued)["notes"]) == inside
    assert sue("contract", "2016-03-04", assessment_date="2022-03-12")["status"] == "expired"
    assert sue("contract", "2016-04-21", assessment_date="2022-04-29")["status"] == "expired"
    # The Lands Tribunal, which can order the payment of rent, opened again that day.
    r = sue("rent_arrears", "2016-04-12", assessment_date="2022-04-21")
    assert (r["status"], r["verification_tier"]) == ("unclear", TIER1)


# The general holidays of 2020 and 2022 on weekdays and Saturdays, as gazetted. They are not in facts/hk_public_holidays.json.
MORE_HOLIDAYS = [
    *("2020-01-01", "2020-01-25", "2020-01-27", "2020-01-28", "2020-04-04", "2020-04-10", "2020-04-11", "2020-04-13", "2020-04-30", "2020-05-01"),
    *("2020-06-25", "2020-07-01", "2020-10-01", "2020-10-02", "2020-10-26", "2020-12-25", "2020-12-26"),
    *("2022-01-01", "2022-02-01", "2022-02-02", "2022-02-03", "2022-04-05", "2022-04-15", "2022-04-16", "2022-04-18", "2022-05-02", "2022-05-09"),
    *("2022-06-03", "2022-07-01", "2022-09-12", "2022-10-01", "2022-10-04", "2022-12-26", "2022-12-27"),
]


def _add_the_holidays_of_2020_and_2022(monkeypatch: pytest.MonkeyPatch) -> None:
    holidays, years = mcp_server.load_holidays(), mcp_server.load_holiday_coverage_years()
    assert not years & {2020, 2022}
    monkeypatch.setattr(mcp_server, "load_holidays", lambda: {**holidays, **dict.fromkeys(MORE_HOLIDAYS, "holiday")})
    monkeypatch.setattr(mcp_server, "load_holiday_coverage_years", lambda: years | {2020, 2022})


def test_adding_the_holidays_does_not_hide_the_long_closures(monkeypatch: pytest.MonkeyPatch) -> None:
    closed = [date(2020, 1, 25) + timedelta(days=n) for n in range(54)] + [date(2020, 3, 21) + timedelta(days=n) for n in range(65)]
    closed += [date(2022, 3, 5) + timedelta(days=n) for n in range(47)]
    assert [closed[i].isoformat() for i in (53, 118, 165)] == ["2020-03-18", "2020-05-24", "2022-04-20"]
    closed += [date(2020, *day) for day in ((7, 18), (7, 19), (7, 20), (7, 21), (10, 23), (10, 24), (10, 25), (10, 26), (12, 12), (12, 13),
                                             (12, 14), (12, 15))]
    closed.remove(date(2020, 2, 29))  # No period of 6 years ends on a leap day.

    def receipts() -> list[dict]:
        found = []
        for end in closed:
            accrued = end.replace(year=end.year - 6).isoformat()
            for later in (0, 1, 7, 20, 40, 70, 90):
                r = sue("contract", accrued, assessment_date=(end + timedelta(days=later)).isoformat())
                found.append({k: r[k] for k in r if k != "fact_provenance"})
        return found

    before = receipts()
    _add_the_holidays_of_2020_and_2022(monkeypatch)
    after = receipts()
    for old, new in zip(before, after, strict=True):
        assert new["file_by"] is None and new["verification_tier"] == TIER1
        assert any("registries were closed for most business" in note for note in new["notes"])
        # On a holiday that is now on file, a claim is no longer called certainly in time.
        if old["period_ends"] not in MORE_HOLIDAYS:
            assert new == old
        elif new != old:
            assert (old["status"], new["status"]) == ("in_time", "unclear")
    for accrued, last_unclear in (("2016-03-21", "2022-04-27"), ("2016-04-13", "2022-04-27"), ("2014-02-06", "2020-03-25"), ("2014-04-15", "2020-05-29"),
                                  ("2014-05-23", "2020-05-29"), ("2014-05-24", "2020-05-29"), ("2014-07-18", "2020-07-28"), ("2014-12-12", "2020-12-22"), ("2014-10-23", "2020-11-02"), ("2014-12-14", "2020-12-22")):
        next_day = (date.fromisoformat(last_unclear) + timedelta(days=1)).isoformat()
        assert [sue("contract", accrued, assessment_date=day)["status"] for day in (last_unclear, next_day)] == ["unclear", "expired"]
    # The offices opened again on Monday 25 May 2020, so a period that ended that day is not affected by the closure before it.
    r = sue("contract", "2014-05-25")
    assert (r["file_by"], r["verification_tier"]) == ("2020-05-25", TIER3)
    assert not any("registries were closed" in note for note in r["notes"])
    # The same allowance decides whether an acknowledgment of title, or a death, came in time.
    late = {"assessment_date": TODAY}
    for day, status in (("2020-05-29", "unclear"), ("2020-05-30", "expired")):
        for accrued in ("2008-04-15", "2008-05-23", "2008-05-24"):
            assert sue("recover_land", accrued, acknowledgment_dates=[day], **late)["status"] == status
    for day, status in (("2022-04-27", "unclear"), ("2022-04-28", "expired")):
        assert sue("fatal_accident_dependant", "2019-03-21", death_date=day, assessment_date="2023-01-03")["status"] == status


def test_a_period_that_may_end_just_inside_a_long_closure(monkeypatch: pytest.MonkeyPatch) -> None:
    """It is unclear whether the first day counts, so the period ends on one of two days. Only one of them is in the closure."""
    for add_holidays in (False, True):
        if add_holidays:
            _add_the_holidays_of_2020_and_2022(monkeypatch)
        for accrued, ends in (("2016-03-05", "2022-03-04"), ("2016-04-21", "2022-04-20")):
            r = sue("contract", accrued, right_arose_at_start_of_day=True)
            assert (r["period_ends"], r["file_by"], r["verification_tier"]) == (ends, None, TIER1)
            assert any("registries were closed for most business" in note for note in r["notes"])
        # The closure ended on about 20 April, so a claim a few days later is not certainly late.
        assert sue("contract", "2016-04-21", right_arose_at_start_of_day=True, assessment_date="2022-04-27")["status"] == "unclear"
        # The owner's title may have lasted as long (12 years to 20 or 21 April 2022).
        land = {"right_arose_at_start_of_day": True, "acknowledgment_dates": ["2022-04-27"], "assessment_date": TODAY}
        assert sue("recover_land", "2010-04-21", **land)["status"] == "unclear"
        injured = {"injured_disability_from": "2001-04-21", "injured_disability_until": "2019-04-21", "assessment_date": "2023-01-03"}
        assert sue("fatal_accident_dependant", "2010-01-04", death_date="2022-04-27", **injured)["status"] == "unclear"


def test_an_arguable_end_is_carried_on_like_any_other(monkeypatch: pytest.MonkeyPatch) -> None:
    """s. 22 gives 6 years from the end of the disability, which may end on either of two days. Both count when the law is not settled."""
    def last_unclear(ended: str, *days: str) -> list[list[str]]:
        disabled = {"disability_from": "2000-01-01", "disability_until": ended}
        return [[r["status"] for r in (sue("penalty_under_ordinance", "2014-01-06", **disabled, assessment_date=day),
                                       negligence("2014-01-06", "2003-01-06", **disabled, assessment_date=day))] for day in days]

    # 6 years to 20 or 21 April 2022. The closure ended on 20 April, and every registry was open on the 21st.
    # 6 years to 31 December 2024 or 1 January 2025. Only the holidays for 2025 are on file.
    for add_holidays in (False, True):
        if add_holidays:
            _add_the_holidays_of_2020_and_2022(monkeypatch)
        assert last_unclear("2016-04-21", "2022-04-22", "2022-04-27") == [["unclear"] * 2] * 2
        assert last_unclear("2016-04-21", "2022-04-29") == [["expired"] * 2]
        assert last_unclear("2019-01-01", "2025-01-07", "2025-01-08") == [["unclear"] * 2, ["expired"] * 2]


def test_the_registries_were_open_on_19_and_20_march_2020(monkeypatch: pytest.MonkeyPatch) -> None:
    # The last two, of the Labour Tribunal and the Small Claims Tribunal, opened on Thursday 19 March (Judiciary, 17 March 2020:
    # www.info.gov.hk/gia/general/202003/17/P2020031700381.htm). All closed again from Monday 23 March (22 March 2020: .../22/P2020032200348.htm).
    for day in ("19", "20"):
        assert not any("registries were closed" in note for note in sue("contract", f"2014-03-{day}")["notes"])
    _add_the_holidays_of_2020_and_2022(monkeypatch)
    for day, following in (("2020-03-19", "2020-03-20"), ("2020-03-20", "2020-03-21")):
        r = sue("contract", day.replace("2020", "2014"), assessment_date=following)
        assert (r["period_ends"], r["file_by"], r["status"], r["verification_tier"]) == (day, day, "expired", TIER3)
    for accrued in ("2014-03-18", "2014-03-21"):
        assert sue("contract", accrued)["file_by"] is None
    # Every registry was open again on 21 April 2022.
    r = sue("contract", "2016-04-21")
    assert (r["file_by"], r["verification_tier"]) == ("2022-04-21", TIER3)


def test_claims_after_a_death() -> None:
    estate = sue("estate_of_injured_person", "2022-01-20", death_date="2024-08-06")
    dependant = sue("fatal_accident_dependant", "2022-01-20", death_date="2024-08-06")
    assert estate["period_ends"] == dependant["period_ends"] == "2027-08-06"
    assert (estate["sections"], dependant["sections"]) == (["Cap. 347 s. 27(5)"], ["Cap. 347 s. 28(3)"])
    for kind in ("estate_of_injured_person", "fatal_accident_dependant"):
        # The injured person must have died within their own 3 years, counted from their own knowledge if later.
        assert sue(kind, "2022-01-20", death_date="2025-01-20")["period_ends"] == "2028-01-20"
        late = sue(kind, "2022-01-20", death_date="2025-01-21")
        assert (late["status"], late["period_ends"], late["court_may_allow_late_claim"]) == ("expired", "2025-01-20", True)
        assert late["verification_tier"] == TIER1  # Nothing was said about a disability of the injured person.
        assert late["sections"] == ["Cap. 347 s. 27(4)", f"Cap. 347 s. {'28(2)' if kind.startswith('fatal') else '27(5)'}"]
        assert sue(kind, "2022-01-20", death_date="2025-01-21", knowledge_date="2022-02-01")["period_ends"] == "2028-01-21"
        assert sue(kind, "2022-01-20", death_date="2024-08-06", claimant_knowledge_date="2025-02-03")["period_ends"] == "2028-02-03"
    young = {"death_date": "2022-01-20", "disability_from": "2012-03-01", "disability_until": "2030-03-01"}
    assert sue("fatal_accident_dependant", "2022-01-20", **young)["period_ends"] == "2033-02-28"
    assert sue("fatal_accident_dependant", "2022-01-20", claimant_knowledge_date="2023-01-20", **young)["period_ends"] == "2033-02-28"
    assert sue("fatal_accident_dependant", "2022-01-20", claimant_knowledge_date="2031-01-20", **young)["period_ends"] == "2034-01-20"


def _in_time(kind: str, day: date, d: dict[str, date], after: bool = False) -> bool:
    """Whether the period is still open on `day`, straight from the sections, comparing calendar dates and adding no years to a date."""

    def within(start: date, years: int, counts_first_day: bool = False) -> bool:
        a, b = (day.year - years, day.month, day.day), (start.year, start.month, start.day)
        return a < b if counts_first_day else a <= b

    def disabled(on: date) -> bool:
        return "from" in d and d["from"] <= on and ("until" not in d or on < d["until"])

    if kind == "negligence_no_injury" and d.get("found", date.max) <= d["accrued"]:
        # It is not settled whether ss. 31 and 32 apply, so the period must be open both with and without them.
        if not _in_time(kind, day, {k: v for k, v in d.items() if k != "found"}):
            return False
    start, years, extra = d["accrued"], *((6, 6) if kind == "negligence_no_injury" else PERIODS[kind])
    began = [start, *([d["found"]] if "found" in d else []), *([d["knew"]] if kind == "personal_injury" and "knew" in d else [])]
    open_ = day < max(began) or within(max(began), years, "at_start" in d and max(began) == start)
    special = kind == "negligence_no_injury" and "found" not in d
    three = False
    if special and "knew" in d and d["knew"] > start:
        six_end_passed_first = (d["knew"].year - 3, d["knew"].month, d["knew"].day) > (start.year, start.month, start.day)
        three = six_end_passed_first
        open_ = open_ or (three and (day < d["knew"] or within(d["knew"], 3)))
    if disabled(start) and kind != "penalty_under_ordinance":
        allowed = "until" not in d or day < d["until"] or within(d["until"], extra, True)
        open_ = open_ or (allowed and (kind not in ON_LAND or within(start, 30, "at_start" in d)))
    elif three and disabled(d["knew"]):
        open_ = open_ or "until" not in d or day < d["until"] or within(d["until"], 3, True)
    return open_ and (not special or day < d["act"] or within(d["act"], 15))


def _still_open(kind: str, day: date, d: dict, made: list[date]) -> bool:
    """As above, but each acknowledgment starts time again. One made too late does not help a claim to land."""
    if _in_time(kind, day, d):
        return True
    for number, again in enumerate(made):
        if again < day or again == day:
            if kind == "recover_land" and not _in_time(kind, again, d):
                return False
            fresh = {k: v for k, v in d.items() if k != "at_start"} | {"accrued": again}
            if _still_open(kind, day, fresh, made[number + 1:]):
                return True
            if kind == "recover_land":
                d = fresh
    return False


def test_against_a_day_by_day_model() -> None:
    rng, names = random.Random(347), {"found": "discovery_date", "knew": "knowledge_date", "act": "negligent_act_date",
                                      "from": "disability_from", "until": "disability_until", "accrued": "accrual_date"}
    seen: set[str] = set()
    for _ in range(5000):
        kind = rng.choice([*PERIODS, "negligence_no_injury", "negligence_no_injury", "personal_injury"])
        accrued = date(1992, 1, 1) + timedelta(days=rng.randrange(9000))
        if rng.random() < 0.1:
            accrued = date(rng.choice([1996, 2004, 2012]), 2, 29)
        near = lambda low, high: accrued + timedelta(days=rng.randrange(low, high))  # noqa: E731
        d = {"accrued": accrued}
        if kind == "negligence_no_injury":
            d["act"] = near(-4500, 30)
        if kind in ("negligence_no_injury", "personal_injury") and rng.random() < 0.7:
            d["knew"] = near(-30, 4500)
        if rng.random() < 0.25:
            d["found"] = near(-30, 4500)
        if rng.random() < 0.6:
            d["from"] = near(-5000, 1500)
            if rng.random() < 0.8:
                d["until"] = d["from"] + timedelta(days=rng.randrange(1, 13000))
        if kind == "negligence_no_injury" and rng.random() < 0.2:  # A disability that began after the damage (s. 22A).
            d = {"accrued": accrued, "act": near(-300, 30), "knew": near(1500, 3500), "from": near(10, 1400)}
            d["until"] = d["knew"] + timedelta(days=rng.randrange(1, 800))
        more: dict = {}
        if rng.random() < 0.2:
            more["right_arose_at_start_of_day"] = d["at_start"] = True
        made: list[date] = []
        if kind in CAN_ACKNOWLEDGE and rng.random() < 0.6:
            made = sorted({near(0, 7000) for _ in range(rng.randrange(1, 5))})
            more["acknowledgment_dates"] = [day.isoformat() for day in made]
        r = execute_tool(TOOL, {"mode": "limitation", "claim_type": kind, **more, **{names[k]: v.isoformat() for k, v in d.items() if k in names}})
        if r["period_ends"] is None:
            assert _still_open(kind, date(2095, 1, 1), d, made), (kind, d, made)
            seen.add("open")
            continue
        end = date.fromisoformat(r["period_ends"])
        assert _still_open(kind, end, d, made) and not _still_open(kind, end + timedelta(days=1), d, made), (kind, d, made, r["period_ends"])
        seen.add(r["sections"][-1])
    assert {"open", "Cap. 347 s. 22(1)", "Cap. 347 s. 22A", "Cap. 347 s. 32(1)", "Cap. 347 s. 31(4)(b)", "Cap. 347 s. 26(1)", "Cap. 347 s. 23(1)",
            "Cap. 347 s. 23(3)"} <= seen


@pytest.mark.parametrize("kind", CAN_ACKNOWLEDGE)
def test_acknowledgment_against_the_same_claim_made_later(kind: str) -> None:
    years = PERIODS[kind][0]
    for days in range(0, 365 * years + 40, 37):
        made = date(2005, 3, 9) + timedelta(days=days)
        in_time = (made.year - years, made.month, made.day) <= (2005, 3, 9)
        r = sue(kind, "2005-03-09", acknowledgment_dates=[made.isoformat()])
        fresh = sue(kind, made.isoformat() if in_time or kind != "recover_land" else "2005-03-09")
        assert r["period_ends"] == fresh["period_ends"]
        assert r["revived_by_acknowledgment"] == (not in_time and kind != "recover_land")


# --- Which court ---------------------------------------------------------------------------------------

HKD = 100


@pytest.mark.parametrize("filed, small, district", [("2003-12-01", 50_000, 1_000_000), ("2018-12-02", 50_000, 1_000_000),
                                                    ("2018-12-03", 75_000, 3_000_000), (TODAY, 75_000, 3_000_000)])
@pytest.mark.parametrize("kind", ["money", "sum_under_ordinance"])
def test_money_limits(kind: str, filed: str, small: int, district: int) -> None:
    for amount, expected in ((1, SMALL), (small * HKD - 1, SMALL), (small * HKD, SMALL), (small * HKD + 1, DISTRICT),
                             (district * HKD - 1, DISTRICT), (district * HKD, DISTRICT), (district * HKD + 1, HIGH)):
        r = court(kind, filed, claim_cents=amount)
        assert r["court"] == expected and r["verification_tier"] == TIER3
        # Giving up exactly the excess always brings the claim into the court named.
        for option in r["if_excess_given_up"]:
            assert court(kind, filed, claim_cents=amount - option["give_up_cents"])["court"] == option["court"]
            assert court(kind, filed, claim_cents=amount - option["give_up_cents"] + 1)["court"] == r["court"]
        assert [o["court"] for o in r["if_excess_given_up"]] == {SMALL: [], DISTRICT: [SMALL], HIGH: [DISTRICT]}[expected]


def test_what_keeps_a_small_claim_out_of_the_tribunal() -> None:
    for changes in ({"other_relief": True}, {"small_claims_excluded": True}):
        r = court("money", claim_cents=100_000, **changes)
        assert (r["court"], r["small_claims_limit_cents"], r["if_excess_given_up"]) == (DISTRICT, None, [])
    r = court("money", claim_cents=8_000_000, admitted_deductions_cents=500_000)
    assert r["court"] == SMALL and any("only the balance" in note for note in r["notes"])
    assert not any("only the balance" in note for note in court("money", claim_cents=7_500_000)["notes"])
    assert court("money", claim_cents=300_000_001, admitted_deductions_cents=1)["court"] == DISTRICT


@pytest.mark.parametrize("filed, land", [("2018-12-02", 24_000_000), ("2018-12-03", 32_000_000)])
@pytest.mark.parametrize("kind", ["money", "sum_under_ordinance"])
def test_a_small_claim_that_turns_on_who_owns_land(kind: str, filed: str, land: int) -> None:
    # The words of Cap. 338 cover it, but [2022] HKCFI 2305 para. 11 says that such a dispute is outside the tribunal's jurisdiction.
    small = 5_000_000 if filed < "2018-12-03" else 7_500_000
    over, title = land + 1, {"land_title_in_question": True}
    for values, elsewhere in (
        ({"rateable_value_cents": land}, "belongs in the District Court (Cap. 336 s. 36)"),
        ({"rateable_value_cents": over, "annual_value_cents": land}, "belongs in the District Court (Cap. 336 s. 36)"),
        ({"rateable_value_cents": over}, "belongs in the District Court if the annual value is within its limit for land, and otherwise"),
        ({"rateable_value_cents": over, "annual_value_cents": over}, "belongs in the Court of First Instance (Cap. 336 s. 36)"),
    ):
        r = court(kind, filed, claim_cents=small, **title, **values)
        assert (r["court"], r["verification_tier"], r["if_excess_given_up"]) == (SMALL, TIER1, [])
        assert sum("[2022] HKCFI 2305" in note and elsewhere in note for note in r["notes"]) == 1
        assert not any(note.startswith(("No other court", "Only the rent")) or "land values" in note for note in r["notes"])
    # The same doubt applies to giving up part of a claim to use the tribunal.
    r = court(kind, filed, claim_cents=small + 1, rateable_value_cents=land, **title)
    assert (r["court"], [o["court"] for o in r["if_excess_given_up"]], r["verification_tier"]) == (DISTRICT, [SMALL], TIER1)
    assert any("[2022] HKCFI 2305 (HCSA 18/2022, para. 11, in Chinese)" in note for note in r["notes"])
    # There is no doubt if nobody disputes the title, or if the tribunal is not an answer.
    r = court(kind, filed, claim_cents=small)
    assert r["verification_tier"] == TIER3 and any(note.startswith("No other court may hear this claim, except") for note in r["notes"])
    r = court(kind, filed, claim_cents=small, other_relief=True, rateable_value_cents=land, **title)
    assert r["court"] == DISTRICT and r["verification_tier"] == TIER3 and not any("2305" in note for note in r["notes"])


@pytest.mark.parametrize("filed, limit", [("2018-12-02", 24_000_000), ("2018-12-03", 32_000_000)])
def test_land_uses_the_lowest_value(filed: str, limit: int) -> None:
    over = limit + 1
    for rent, rateable, annual, expected in ((limit, over, over, DISTRICT), (over, limit, over, DISTRICT), (over, over, limit, DISTRICT),
                                             (over, over, over, HIGH)):
        r = court("recovery_of_land", filed, annual_rent_cents=rent, rateable_value_cents=rateable, annual_value_cents=annual)
        assert (r["court"], r["verification_tier"]) == (expected, TIER3)
    # The annual value could still be the lowest if it was not given. No rent means that the land is not let.
    r = court("recovery_of_land", filed, rateable_value_cents=over)
    assert (r["court"], r["verification_tier"]) == (HIGH, TIER1)
    assert court("recovery_of_land", filed, rateable_value_cents=over, annual_value_cents=over)["verification_tier"] == TIER3
    # A claim only about title: s. 36 alone gives jurisdiction (CACV 139/2016), whatever the value of the land.
    for rateable, annual, expected in ((limit, over, DISTRICT), (over, limit, DISTRICT), (over, over, HIGH)):
        r = court("land_title", filed, rateable_value_cents=rateable, annual_value_cents=annual)
        assert (r["court"], r["sections"], r["verification_tier"]) == (expected, ["Cap. 336 s. 36"], TIER3)
    assert court("recovery_of_land", filed, rateable_value_cents=limit)["verification_tier"] == TIER3
    # The rent does not count when title is in question (s. 36), so the case goes up.
    r = court("recovery_of_land", filed, annual_rent_cents=limit, rateable_value_cents=over, annual_value_cents=over, land_title_in_question=True)
    assert r["court"] == HIGH
    money = {"claim_cents": 50_000_000, "land_title_in_question": True}
    assert court("money", filed, rateable_value_cents=limit, **money)["court"] == DISTRICT
    assert court("money", filed, rateable_value_cents=over, annual_value_cents=over, **money)["court"] == HIGH
    # Giving up part of the money does not help if the land is worth too much.
    assert court("money", filed, claim_cents=400_000_000, rateable_value_cents=over, annual_value_cents=over,
                 land_title_in_question=True)["if_excess_given_up"] == []
    # In equity the rent does count (s. 37(4)).
    equity = {"claim_cents": 50_000_000, "land_involved": "wholly", "land_title_in_question": True}
    r = court("equity", filed, annual_rent_cents=limit, rateable_value_cents=over, annual_value_cents=over, **equity)
    assert (r["court"], r["verification_tier"]) == (DISTRICT, TIER1) and any("Only the rent" in note for note in r["notes"])
    r = court("equity", filed, annual_rent_cents=over, rateable_value_cents=limit, **equity)
    assert r["verification_tier"] == TIER3 and any("use land_title" in note for note in r["notes"])
    assert court("equity", filed, annual_rent_cents=over, rateable_value_cents=over, annual_value_cents=over, **equity)["court"] == HIGH


@pytest.mark.parametrize("filed, plain, land", [("2018-12-02", 100_000_000, 300_000_000), ("2018-12-03", 300_000_000, 700_000_000)])
def test_equity_limits(filed: str, plain: int, land: int) -> None:
    for involved, extra, limit in (("none", {}, plain), ("wholly", {}, land), ("partly", {"non_land_cents": plain}, land)):
        assert court("equity", filed, claim_cents=limit, land_involved=involved, **extra)["court"] == DISTRICT
        assert court("equity", filed, claim_cents=limit + 1, land_involved=involved, **extra)["court"] == HIGH
    r = court("equity", filed, claim_cents=plain + 1, land_involved="partly", non_land_cents=plain + 1)
    assert (r["court"], r["district_court_limit_cents"], r["if_excess_given_up"]) == (HIGH, plain, [])
    asked = [any("set land_title_in_question" in note for note in court("equity", filed, claim_cents=1, land_involved=involved)["notes"])
             for involved in ("none", "wholly")]
    assert asked == [False, True]


# --- Input checks, receipt and files ---------------------------------------------------------------------

LIMIT = {"mode": "limitation", "claim_type": "contract", "accrual_date": "2021-03-10"}
LAND = {**LIMIT, "claim_type": "recover_land"}
FATAL = {"mode": "limitation", "claim_type": "fatal_accident_dependant", "accrual_date": "2022-01-20", "death_date": "2022-03-01"}
MONEY = {"mode": "forum", "proceeding_type": "money", "filing_date": TODAY, "claim_cents": 100}
EQUITY = {**MONEY, "proceeding_type": "equity", "land_involved": "partly", "non_land_cents": 50}
BAD_INPUT = [
    ({}, "mode"), ({**LIMIT, "mode": "both"}, "mode"), ({**LIMIT, "claim_type": "libel"}, "claim_type"),
    ({"mode": "limitation", "claim_type": "contract"}, "Missing for limitation: accrual_date"),
    ({**LIMIT, "claim_cents": 1}, "Unknown or inapplicable"), ({**MONEY, "accrual_date": TODAY}, "Unknown or inapplicable"),
    ({**LIMIT, "assessment_date": None}, "Omit optional fields"), ({**LIMIT, "accrual_date": "10/03/2021"}, "YYYY-MM-DD"),
    ({**LIMIT, "accrual_date": "1991-06-30"}, "from 1991-07-01 for contract. .* Do not enter a later date"), ({**LIMIT, "accrual_date": "2100-01-01"}, "accrual_date"),
    ({**LIMIT, "claim_type": "personal_injury", "accrual_date": "1965-06-10"}, "from 1965-06-11"),
    ({**LIMIT, "right_arose_at_start_of_day": "yes"}, "right_arose_at_start_of_day"),
    ({**LIMIT, "knowledge_date": TODAY}, "does not take these fields for contract: knowledge_date"),
    ({**LIMIT, "claim_type": "tort", "acknowledgment_dates": [TODAY]}, "does not take these fields for tort: acknowledgment_dates"),
    ({**LIMIT, "claim_type": "negligence_no_injury"}, "Missing for negligence_no_injury: negligent_act_date"),
    ({k: v for k, v in FATAL.items() if k != "death_date"}, "Missing for fatal_accident_dependant: death_date"),
    ({**FATAL, "discovery_date": TODAY}, "for fatal_accident_dependant: discovery_date"),
    ({**FATAL, "claim_type": "estate_of_injured_person", "disability_from": TODAY}, "for estate_of_injured_person: disability_from"),
    ({**FATAL, "death_date": "2022-01-19"}, "death_date must not be before accrual_date"),
    ({**FATAL, "knowledge_date": "2022-03-02"}, "must not be after death_date"),
    ({**FATAL, "assessment_date": "2022-02-01"}, "death_date must not be after assessment_date"),
    ({**LIMIT, "assessment_date": "2021-03-09"}, "assessment_date must not be before accrual_date"),
    ({**LIMIT, "discovery_date": "2024-01-02", "assessment_date": "2024-01-01"}, "discovery_date must not be after assessment_date"),
    ({**FATAL, "claimant_knowledge_date": "2024-01-02", "assessment_date": "2024-01-01"}, "claimant_knowledge_date must not be after assessment_date"),
    ({**LIMIT, "claim_type": "personal_injury", "knowledge_date": "2024-01-02", "assessment_date": "2024-01-01"},
     "knowledge_date must not be after assessment_date"),
    ({**LIMIT, "claim_type": "negligence_no_injury", "negligent_act_date": "2024-01-02", "assessment_date": "2024-01-01"},
     "negligent_act_date must not be after assessment_date"),
    ({**LIMIT, "acknowledgment_dates": ["2021-03-09"]}, "Leave out acknowledgment_dates before accrual_date"),
    ({**LIMIT, "acknowledgment_dates": []}, "list of 1 to 200"), ({**LIMIT, "acknowledgment_dates": "2022-01-01"}, "list of 1 to 200"),
    ({**LIMIT, "acknowledgment_dates": ["2022-01-01"] * 201}, "list of 1 to 200"),
    ({**LIMIT, "acknowledgment_dates": ["2022-01-01", "2022-01-01"]}, "in order"), ({**LIMIT, "acknowledgment_dates": [None]}, "YYYY-MM-DD|date"),
    ({**LIMIT, "acknowledgment_dates": ["2023-01-01", "2022-01-01"]}, "in order"),
    ({**FATAL, "injured_disability_until": "2022-02-01"}, "injured_disability_until needs injured_disability_from"),
    ({**FATAL, "injured_disability_from": "2010-01-01", "injured_disability_until": "2022-03-02"}, "Omit injured_disability_until"),
    ({**MONEY, "proceeding_type": "land_title"}, "for land_title: claim_cents"),
    ({"mode": "forum", "proceeding_type": "land_title", "filing_date": TODAY}, "Missing for land_title: rateable_value_cents"),
    ({**LAND, "acknowledgment_dates": ["2025-01-02"], "assessment_date": "2025-01-01"}, "Leave out acknowledgment_dates after"),
    ({**LIMIT, "disability_until": TODAY}, "disability_until needs disability_from"),
    ({**LIMIT, "disability_from": TODAY, "disability_until": TODAY}, "disability_until must be after"),
    ({"mode": "forum", "proceeding_type": "money"}, "Missing for forum: filing_date"),
    ({"mode": "forum", "proceeding_type": "money", "filing_date": TODAY}, "Missing for money: claim_cents"),
    ({"mode": "forum", "proceeding_type": "recovery_of_land", "filing_date": TODAY}, "Missing for recovery_of_land: rateable_value_cents"),
    ({**MONEY, "filing_date": "2003-11-30"}, "from 2003-12-01"), ({**MONEY, "claim_cents": -1}, "claim_cents"),
    ({**MONEY, "claim_cents": 1.5}, "claim_cents"), ({**MONEY, "claim_cents": True}, "claim_cents"), ({**MONEY, "claim_cents": 10**15 + 1}, "claim_cents"),
    ({**MONEY, "claim_cents": 0}, "more than admitted"), ({**MONEY, "admitted_deductions_cents": 100}, "more than admitted"),
    ({**MONEY, "proceeding_type": "sum_under_ordinance", "admitted_deductions_cents": 1}, "for sum_under_ordinance"),
    ({**MONEY, "land_title_in_question": True}, "needs rateable_value_cents"),
    ({**MONEY, "rateable_value_cents": 5}, "only with land_title_in_question"),
    ({**EQUITY, "non_land_cents": 101}, "part of claim_cents"), ({**EQUITY, "land_involved": "wholly"}, "only if, land_involved is partly"),
    ({k: v for k, v in EQUITY.items() if k != "non_land_cents"}, "only if, land_involved is partly"),
    ({**MONEY, "proceeding_type": "equity", "land_involved": "none", "land_title_in_question": True, "rateable_value_cents": 1}, "does not fit"),
]


@pytest.mark.parametrize("case, match", BAD_INPUT)
def test_bad_input_is_refused(case: dict, match: str) -> None:
    refuse(match, **case)


def test_dates_on_the_same_day_are_accepted() -> None:
    for changes in ({}, {"acknowledgment_dates": ["2021-03-10"]}):
        assert sue("contract", "2021-03-10", assessment_date="2021-03-10", **changes)["status"] == "in_time"
    assert sue("estate_of_injured_person", "2025-03-10", death_date="2025-03-10", assessment_date="2025-03-10")["status"] == "in_time"


def test_bad_input_gives_422() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        with TestClient(app) as client:
            assert client.post(f"/v1/eval/{TOOL}", json=LIMIT).status_code == 200
            assert client.post(f"/v1/eval/{TOOL}", json=MONEY).status_code == 200
            assert [client.post(f"/v1/eval/{TOOL}", json=case).status_code for case, _ in BAD_INPUT] == [422] * len(BAD_INPUT)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_receipts_always_have_the_same_fields() -> None:
    for cases in (
        [sue("contract", "2021-03-10"), sue("personal_injury", "2020-01-01", disability_from="2019-01-01"), sue(
            "fatal_accident_dependant", "2020-01-01", death_date="2025-01-01"), sue("contract", "2030-01-01", assessment_date="2031-01-01")],
        [court("money", claim_cents=1), court("recovery_of_land", rateable_value_cents=1), court("equity", claim_cents=1, land_involved="none"),
         court("land_title", rateable_value_cents=1)],
    ):
        assert len({tuple(sorted(r.keys() - {"lean_theorem_kinds"})) for r in cases}) == 1  # That one is only on Tier 3 receipts.
    assert [len(r["fact_provenance"]) for r in (sue("contract", "2021-03-10"), court("money", claim_cents=1))] == [2, 1]


def test_notes_that_warn_the_reader() -> None:
    assert "defence" in sue("contract", "2015-01-05", assessment_date=TODAY)["expiry_note"]
    assert sue("contract", "2025-01-06", assessment_date=TODAY)["expiry_note"] is None
    assert "s. 30" in sue("personal_injury", "2025-01-06")["expiry_note"] and "s. 17" in sue("recover_land", "2025-01-06")["expiry_note"]
    assert any("innocent buyer" in note for note in sue("contract", "2015-01-05", discovery_date="2020-01-06")["notes"])
    assert any("Interest" in note for note in sue("judgment", "2015-01-05")["notes"])
    assert any("knew on the day" in note for note in sue("personal_injury", "2025-01-06")["notes"])
    assert not any("knew on the day" in note for note in sue("personal_injury", "2025-01-06", knowledge_date="2025-01-06")["notes"])


def test_no_filing_advice_once_it_is_too_late() -> None:
    for accrued in ("2020-12-26", "2016-12-26"):
        advice = [any("may be late" in n or "file before it" in n for n in sue("contract", accrued, assessment_date=day)["notes"])
                  for day in ("2020-12-28", "2027-02-01")]
        assert advice == [True, False]


def test_schema_and_files() -> None:
    schema = TOOLS[0]["inputSchema"]
    assert schema["additionalProperties"] is False and "default" not in json.dumps(schema)
    raw = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts" / "pins" / NAME).read_text(encoding="utf-8"))
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(raw).hexdigest(), len(raw))
    claims = json.loads(raw)["limitation"]["claims"]
    assert {k: (v["years"], v["after_disability_years"]) for k, v in claims.items() if k in PERIODS} == PERIODS


@pytest.mark.parametrize("vector", json.loads((ROOT / "vectors" / "suites" / NAME).read_text(encoding="utf-8"))["vectors"], ids=lambda v: v["id"])
def test_vectors(vector: dict) -> None:
    r = execute_tool(vector["tool"], vector["input"])
    assert {k: r[k] for k in vector["expect"]} == vector["expect"]
