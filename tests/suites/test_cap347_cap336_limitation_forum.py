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

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap347_cap336_limitation_forum import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_limitation_civil_forum_eval"
NAME = "cap347_cap336_limitation_forum.json"
TIER1, TIER2 = "tier1_official_vectors", "tier2_boundary_swept"
SMALL, DISTRICT, HIGH = "small_claims_tribunal", "district_court", "court_of_first_instance"
TODAY = "2026-12-25"
# Kind of claim: years, and years after a disability ends (s. 22).
PERIODS = {
    "contract": (6, 6), "tort": (6, 6), "sum_under_ordinance": (6, 6), "penalty_under_ordinance": (2, 6), "deed": (12, 6),
    "judgment": (12, 6), "contribution": (2, 2), "recover_land": (12, 6), "rent_arrears": (6, 6), "mortgage_principal": (12, 6),
    "mortgage_interest": (6, 6), "personal_injury": (3, 3),
}
CAN_ACKNOWLEDGE = ("contract", "deed", "sum_under_ordinance", "recover_land", "rent_arrears", "mortgage_principal", "mortgage_interest")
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
    years = PERIODS[kind][0]
    last = date(2014 + years, 5, 14)
    r = sue(kind, "2014-05-14", assessment_date=last.isoformat())
    assert (r["period_ends"], r["years"], r["time_runs_from"]) == (last.isoformat(), years, "2014-05-14")
    # 14 May 2016, 2017, 2020 and 2026 are weekdays or lie outside the holiday file, so the day itself is safe.
    assert r["status"] == "in_time" and r["days_left"] == 0
    after = sue(kind, "2014-05-14", assessment_date=(last + timedelta(days=1)).isoformat())
    assert after["status"] in ("unclear", "expired") and after["days_left"] is None
    assert sue(kind, "2014-05-14", assessment_date=(last + timedelta(days=8)).isoformat())["status"] == "expired"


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
    for later in ("discovery_date", "acknowledgment_date"):
        r = sue("contract", "2020-01-06", right_arose_at_start_of_day=True, **{later: "2021-06-08"})
        assert (r["period_ends"], r["verification_tier"]) == ("2027-06-08", TIER2)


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
    assert r["verification_tier"] == (TIER2 if file_by == extended else TIER1)
    status = {day: sue("contract", accrued, assessment_date=day)["status"] for day in (file_by, extended)}
    assert status[file_by] == "in_time" and status[extended] == ("in_time" if file_by == extended else "unclear")
    late = (date.fromisoformat(extended) + timedelta(days=1)).isoformat()
    assert sue("contract", accrued, assessment_date=late)["status"] == "expired"


def test_years_without_a_holiday_file() -> None:
    r = sue("contract", "2026-06-07")  # 7 June 2032 is a Monday.
    assert (r["period_ends"], r["file_by"], r["last_day_if_extended"], r["verification_tier"]) == ("2032-06-07", None, None, TIER2)
    assert any("Monday" in note for note in r["notes"])
    assert sue("contract", "2026-06-05")["verification_tier"] == TIER1  # A Saturday.
    # The end of 2027 is on file, but the next open day is not.
    assert sue("contract", "2021-12-31")["file_by"] == "2027-12-31"
    # 1 January 2025 is a holiday on file, but the day before is not on file.
    r = sue("contract", "2019-01-01")
    assert (r["period_ends"], r["file_by"], r["last_day_if_extended"]) == ("2025-01-01", None, None)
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
    # 15 years from the act: it can end the claim within 6 years of the damage, and before anyone knows of it.
    r = negligence("2022-05-05", "2012-04-07")
    assert (r["period_ends"], r["sections"]) == ("2027-04-07", ["Cap. 347 s. 32(1)"])
    assert negligence("2014-05-05", "2005-05-05", knowledge_date="2017-05-05")["sections"] == ["Cap. 347 s. 31(4)(a)"]
    # Neither rule applies if the defendant hid the facts (s. 26(6)).
    r = negligence("2005-05-05", "2005-05-05", knowledge_date="2024-04-06", discovery_date="2024-04-06")
    assert (r["period_ends"], r["sections"]) == ("2030-04-06", ["Cap. 347 s. 4(1)(a)", "Cap. 347 s. 26(1)", "Cap. 347 s. 26(6)"])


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
    assert any("aggrieved" in note for note in sue("penalty_under_ordinance", "2015-01-05", **child)["notes"])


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
    # If the 6-year period applies, s. 22A does not.
    assert negligence("2015-06-01", "2015-06-01", knowledge_date="2016-01-04", **{**ill, "disability_from": "2016-01-01"})["period_ends"] == "2021-06-01"
    r = negligence("2015-06-01", "2010-06-01", disability_from="2000-01-01")
    assert (r["period_ends"], r["verification_tier"]) == ("2025-06-01", TIER1)
    assert any("prevails" in note for note in r["notes"])
    # Whether the 15-year limit prevails is not settled, so the claim is not called out of time while s. 22 might still allow it.
    assert negligence("2015-06-01", "2010-06-01", disability_from="2000-01-01", assessment_date=TODAY)["status"] == "unclear"
    # The doubt does not arise under s. 22A, or if the disability makes no difference.
    r = negligence("2015-06-01", "2009-06-01", knowledge_date="2021-01-04", **ill)
    assert not any("prevails" in note for note in r["notes"]) and r["verification_tier"] == TIER1  # A Saturday, with no holiday file.
    r = negligence("2015-06-01", "2004-06-01", disability_from="2000-01-01", disability_until="2015-06-02")
    assert r["period_ends"] == "2019-06-01" and not any("prevails" in note for note in r["notes"])
    ended = {"disability_from": "2000-01-01", "disability_until": "2020-02-04"}
    status = [negligence("2015-06-01", "2010-06-01", **ended, assessment_date=day)["status"] for day in ("2025-05-30", "2026-02-04", "2026-02-05")]
    assert status == ["in_time", "unclear", "expired"]
    r = sue("recover_land", "1995-08-01", disability_from="1990-01-01")
    assert (r["time_runs_from"], r["time_runs_from_field"]) == ("1995-08-01", "accrual_date")


# --- Acknowledgment and death --------------------------------------------------------------------------


def test_acknowledgment() -> None:
    r = sue("contract", "2018-04-10", acknowledgment_date="2022-09-14")
    assert (r["period_ends"], r["revived_by_acknowledgment"], r["time_runs_from_field"]) == ("2028-09-14", False, "acknowledgment_date")
    for day, revived in (("2024-04-10", False), ("2024-04-11", True)):
        r = sue("contract", "2018-04-10", acknowledgment_date=day)
        assert (r["period_ends"], r["revived_by_acknowledgment"]) == (f"2030-04-{day[-2:]}", revived)
        assert any("revives a debt" in note for note in r["notes"]) == revived
    # An acknowledgment that makes no difference is not given as the reason.
    r = sue("contract", "2010-01-04", acknowledgment_date="2012-01-04", disability_from="2002-04-10", disability_until="2020-04-10")
    assert (r["period_ends"], r["sections"]) == ("2026-04-09", ["Cap. 347 s. 4(1)(a)", "Cap. 347 s. 22(1)"])
    # Title to land ends with the period, so a later acknowledgment does nothing (s. 17).
    assert sue("recover_land", "2010-07-05", acknowledgment_date="2022-07-05")["period_ends"] == "2034-07-05"
    r = sue("recover_land", "2010-07-05", acknowledgment_date="2022-07-06")
    assert (r["period_ends"], r["revived_by_acknowledgment"]) == ("2022-07-05", False)
    # Within a week of the end, the last day could have been carried on, so the answer is not certain.
    for day, status, tier in (("2022-07-12", "unclear", TIER1), ("2022-07-13", "expired", TIER2)):
        r = sue("recover_land", "2010-07-05", acknowledgment_date=day, assessment_date=TODAY)
        assert (r["status"], r["verification_tier"]) == (status, tier)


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

    start, years, extra = d["accrued"], *((6, 6) if kind == "negligence_no_injury" else PERIODS[kind])
    began = [start, *([d["found"]] if "found" in d else []), *([d["knew"]] if kind == "personal_injury" and "knew" in d else [])]
    open_ = day < max(began) or within(max(began), years)
    special = kind == "negligence_no_injury" and "found" not in d
    three = False
    if special and "knew" in d and d["knew"] > start:
        six_end_passed_first = (d["knew"].year - 3, d["knew"].month, d["knew"].day) > (start.year, start.month, start.day)
        three = six_end_passed_first
        open_ = open_ or (three and (day < d["knew"] or within(d["knew"], 3)))
    if disabled(start):
        allowed = "until" not in d or day < d["until"] or within(d["until"], extra, True)
        open_ = open_ or (allowed and (kind not in ON_LAND or within(start, 30)))
    elif three and disabled(d["knew"]):
        open_ = open_ or "until" not in d or day < d["until"] or within(d["until"], 3, True)
    return open_ and (not special or day < d["act"] or within(d["act"], 15))


def test_against_a_day_by_day_model() -> None:
    rng, names = random.Random(347), {"found": "discovery_date", "knew": "knowledge_date", "act": "negligent_act_date",
                                      "from": "disability_from", "until": "disability_until", "accrued": "accrual_date"}
    seen: set[str] = set()
    for _ in range(2500):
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
        r = execute_tool(TOOL, {"mode": "limitation", "claim_type": kind, **{names[k]: v.isoformat() for k, v in d.items()}})
        if r["period_ends"] is None:
            assert _in_time(kind, date(2095, 1, 1), d), (kind, d)
            seen.add("open")
            continue
        end = date.fromisoformat(r["period_ends"])
        assert _in_time(kind, end, d) and not _in_time(kind, end + timedelta(days=1), d), (kind, d, r["period_ends"])
        seen.add(r["sections"][-1])
    assert {"open", "Cap. 347 s. 22(1)", "Cap. 347 s. 22A", "Cap. 347 s. 32(1)", "Cap. 347 s. 31(4)(b)", "Cap. 347 s. 26(1)"} <= seen


@pytest.mark.parametrize("kind", CAN_ACKNOWLEDGE)
def test_acknowledgment_against_the_same_claim_made_later(kind: str) -> None:
    years = PERIODS[kind][0]
    for days in range(0, 365 * years + 40, 37):
        made = date(2005, 3, 9) + timedelta(days=days)
        in_time = (made.year - years, made.month, made.day) <= (2005, 3, 9)
        r = sue(kind, "2005-03-09", acknowledgment_date=made.isoformat())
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
        assert r["court"] == expected and r["verification_tier"] == TIER2
        # Giving up exactly the excess always brings the claim into the court named.
        for option in r["if_excess_given_up"]:
            assert court(kind, filed, claim_cents=amount - option["give_up_cents"])["court"] == option["court"]
            assert court(kind, filed, claim_cents=amount - option["give_up_cents"] + 1)["court"] == r["court"]
        assert [o["court"] for o in r["if_excess_given_up"]] == {SMALL: [], DISTRICT: [SMALL], HIGH: [DISTRICT]}[expected]


def test_what_keeps_a_small_claim_out_of_the_tribunal() -> None:
    for changes in ({"other_relief": True}, {"small_claims_excluded": True}):
        r = court("money", claim_cents=100_000, **changes)
        assert (r["court"], r["small_claims_limit_cents"], r["if_excess_given_up"]) == (DISTRICT, None, [])
    assert court("money", claim_cents=8_000_000, admitted_deductions_cents=500_000)["court"] == SMALL
    assert court("money", claim_cents=300_000_001, admitted_deductions_cents=1)["court"] == DISTRICT


@pytest.mark.parametrize("filed, limit", [("2018-12-02", 24_000_000), ("2018-12-03", 32_000_000)])
def test_land_uses_the_lowest_value(filed: str, limit: int) -> None:
    over = limit + 1
    for rent, rateable, annual, expected in ((limit, over, over, DISTRICT), (over, limit, over, DISTRICT), (over, over, limit, DISTRICT),
                                             (over, over, over, HIGH)):
        r = court("recovery_of_land", filed, annual_rent_cents=rent, rateable_value_cents=rateable, annual_value_cents=annual)
        assert (r["court"], r["verification_tier"]) == (expected, TIER2)
    # A value that was not given could still be the lowest.
    r = court("recovery_of_land", filed, rateable_value_cents=over)
    assert (r["court"], r["verification_tier"]) == (HIGH, TIER1)
    assert court("recovery_of_land", filed, rateable_value_cents=limit)["verification_tier"] == TIER2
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
    assert court("equity", filed, annual_rent_cents=limit, rateable_value_cents=over, annual_value_cents=over, **equity)["court"] == DISTRICT
    assert court("equity", filed, annual_rent_cents=over, rateable_value_cents=over, annual_value_cents=over, **equity)["court"] == HIGH


@pytest.mark.parametrize("filed, plain, land", [("2018-12-02", 100_000_000, 300_000_000), ("2018-12-03", 300_000_000, 700_000_000)])
def test_equity_limits(filed: str, plain: int, land: int) -> None:
    for involved, extra, limit in (("none", {}, plain), ("wholly", {}, land), ("partly", {"non_land_cents": plain}, land)):
        assert court("equity", filed, claim_cents=limit, land_involved=involved, **extra)["court"] == DISTRICT
        assert court("equity", filed, claim_cents=limit + 1, land_involved=involved, **extra)["court"] == HIGH
    r = court("equity", filed, claim_cents=plain + 1, land_involved="partly", non_land_cents=plain + 1)
    assert (r["court"], r["district_court_limit_cents"], r["if_excess_given_up"]) == (HIGH, plain, [])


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
    ({**LIMIT, "accrual_date": "1991-06-30"}, "accrual_date must .* from 1991-07-01"), ({**LIMIT, "accrual_date": "2100-01-01"}, "accrual_date"),
    ({**LIMIT, "claim_type": "personal_injury", "accrual_date": "1965-06-10"}, "from 1965-06-11"),
    ({**LIMIT, "right_arose_at_start_of_day": "yes"}, "right_arose_at_start_of_day"),
    ({**LIMIT, "knowledge_date": TODAY}, "do not apply to contract: knowledge_date"),
    ({**LIMIT, "claim_type": "judgment", "acknowledgment_date": TODAY}, "do not apply to judgment: acknowledgment_date"),
    ({**LIMIT, "claim_type": "negligence_no_injury"}, "Missing for negligence_no_injury: negligent_act_date"),
    ({k: v for k, v in FATAL.items() if k != "death_date"}, "Missing for fatal_accident_dependant: death_date"),
    ({**FATAL, "discovery_date": TODAY}, "do not apply to fatal_accident_dependant: discovery_date"),
    ({**FATAL, "claim_type": "estate_of_injured_person", "disability_from": TODAY}, "do not apply to estate_of_injured_person"),
    ({**FATAL, "death_date": "2022-01-19"}, "death_date must not be before accrual_date"),
    ({**FATAL, "knowledge_date": "2022-03-02"}, "must not be after death_date"),
    ({**FATAL, "assessment_date": "2022-02-01"}, "death_date must not be after assessment_date"),
    ({**LIMIT, "assessment_date": "2021-03-09"}, "assessment_date must not be before accrual_date"),
    ({**LIMIT, "acknowledgment_date": "2021-03-09"}, "acknowledgment_date must not be before"),
    ({**LAND, "acknowledgment_date": "2025-01-02", "assessment_date": "2025-01-01"}, "must not be after assessment_date"),
    ({**LIMIT, "disability_until": TODAY}, "disability_until needs disability_from"),
    ({**LIMIT, "disability_from": TODAY, "disability_until": TODAY}, "disability_until must be after"),
    ({"mode": "forum", "proceeding_type": "money"}, "Missing for forum: filing_date"),
    ({"mode": "forum", "proceeding_type": "money", "filing_date": TODAY}, "Missing for money: claim_cents"),
    ({"mode": "forum", "proceeding_type": "recovery_of_land", "filing_date": TODAY}, "Missing for recovery_of_land: rateable_value_cents"),
    ({**MONEY, "filing_date": "2003-11-30"}, "from 2003-12-01"), ({**MONEY, "claim_cents": -1}, "claim_cents"),
    ({**MONEY, "claim_cents": 1.5}, "claim_cents"), ({**MONEY, "claim_cents": True}, "claim_cents"), ({**MONEY, "claim_cents": 10**15 + 1}, "claim_cents"),
    ({**MONEY, "claim_cents": 0}, "more than admitted"), ({**MONEY, "admitted_deductions_cents": 100}, "more than admitted"),
    ({**MONEY, "proceeding_type": "sum_under_ordinance", "admitted_deductions_cents": 1}, "do not apply to sum_under_ordinance"),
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
    for changes in ({}, {"acknowledgment_date": "2021-03-10"}):
        assert sue("contract", "2021-03-10", assessment_date="2021-03-10", **changes)["status"] == "in_time"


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
        [court("money", claim_cents=1), court("recovery_of_land", rateable_value_cents=1), court("equity", claim_cents=1, land_involved="none")],
    ):
        assert len({tuple(sorted(r)) for r in cases}) == 1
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
