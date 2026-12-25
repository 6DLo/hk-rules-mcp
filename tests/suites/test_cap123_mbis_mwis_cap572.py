"""Cap. 123 Part 2A (building and window inspection) and Cap. 572 (fire safety directions). Expected results come from the text
of the Ordinances and the time limits on the Buildings Department's website, written out here rather than read from the fact file."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap123_mbis_mwis_cap572 import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_building_safety_eval"
NAME = "cap123_mbis_mwis_cap572.json"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"

BLOCK = dict(mode="inspection", assessment_date="2026-12-23", building_use="domestic", storeys=20, completed_date="1990-07-10",
             has_occupation_permit=True)
NOTICE = dict(mode="notice", notice_kind="building_common_parts", notice_date="2026-06-15")
WINDOW = dict(mode="notice", notice_kind="window_individual_premises", notice_date="2026-06-15")
SHOPS = dict(mode="fire_safety", building_use="composite", non_domestic_part_all_industrial=False, built_under_cap121=False,
             constructed_date="1970-01-01")
FLATS = dict(mode="fire_safety", building_use="domestic", domestic_storeys=4, built_under_cap121=False,
             constructed_date="1970-01-01")
BREACH = dict(breach="direction", failure_start_date="2026-06-01", failure_days=1)
CASES = (BLOCK, NOTICE, WINDOW, SHOPS, FLATS)


def run(base: dict, tier: str = TIER3, **changes) -> dict:
    case = {**base, **changes}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
    assert ("verification_scope_note" in r) == (tier == TIER1 and r.get("schedule_coverage_complete", True))
    if tier == TIER3:
        assert r["lean_theorems"], (case, r)
        assert r.get("lean_theorem_kinds"), (case, r)
    elif tier == TIER1:
        assert r["lean_theorems"] == [], (case, r)
        assert not r.get("lean_theorem_kinds"), (case, r)
    return r


def refuse(base: dict, match: str, drop: str | None = None, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if k != drop})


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


# --- Inspection notices ----------------------------------------------------------------------------


@pytest.mark.parametrize(("key", "years", "name"), [("building", 30, "MBIS"), ("window", 10, "MWIS")])
@pytest.mark.parametrize("completed", ["1983-01-01", "1985-12-31", "1990-07-10", "1991-02-28", "1993-03-01"])
def test_age(key, years, name, completed) -> None:
    turns = f"{int(completed[:4]) + years}{completed[4:]}"
    for shift in (-1, 0, 1):
        day = date.fromisoformat(turns) + timedelta(days=shift)
        if day < date(2012, 6, 30):
            continue
        r = run(BLOCK, completed_date=completed, assessment_date=day.isoformat())[f"{key}_inspection"]
        assert (r["scheme"], r["minimum_age_years"], r["previous_notice"]) == (name, years, "none")
        assert r["reaches_minimum_age_on"] == turns
        assert r["notice_possible_from"] == max(turns, "2012-06-30")  # The schemes began on that day.
        assert r["old_enough"] is r["notice_possible"] is (shift >= 0)


def test_no_notice_was_possible_before_the_schemes_began() -> None:
    for completed, building, window in (("1950-01-01", "2012-06-30", "2012-06-30"), ("1982-06-30", "2012-06-30", "2012-06-30"),
                                        ("1982-07-01", "2012-07-01", "2012-06-30"), ("2002-07-01", "2032-07-01", "2012-07-01")):
        r = run(BLOCK, completed_date=completed)
        assert [r[f"{key}_inspection"]["notice_possible_from"] for key in ("building", "window")] == [building, window]


def test_window_age_boundary() -> None:
    for day, old in (("2026-07-09", False), ("2026-07-10", True)):
        r = run(BLOCK, completed_date="2016-07-10", assessment_date=day)
        assert r["window_inspection"]["notice_possible"] is old
        assert r["building_inspection"]["notice_possible"] is False
        assert r["building_inspection"]["reaches_minimum_age_on"] == "2046-07-10"


def test_age_from_29_february() -> None:
    for day, old in (("2026-02-28", False), ("2026-03-01", True)):
        r = run(BLOCK, TIER1, completed_date="1996-02-29", assessment_date=day)
        assert r["building_inspection"]["reaches_minimum_age_on"] == "2026-03-01"
        assert r["building_inspection"]["old_enough"] is old
        assert "29 February" in r["verification_scope_note"]


def test_three_storey_exemption() -> None:
    for storeys, exempt in ((1, True), (2, True), (3, True), (4, False), (5, False)):
        r = run(BLOCK, storeys=storeys)
        assert r["exempt"] is exempt
        for key in ("building_inspection", "window_inspection"):
            assert r[key]["old_enough"] is True
            assert r[key]["notice_possible"] is not exempt
            assert (r[key]["notice_possible_from"] is None) is exempt
        assert ("s. 30A" in (r["exempt_reason"] or "")) is exempt
        # Only a domestic building is exempt by its height.
        offices = run(BLOCK, building_use="non_domestic", storeys=storeys)
        assert offices["exempt"] is False and "no_exemption_note" not in offices
        # s. 2(1) defines a composite building separately, so flats above a shop are never "a domestic building".
        mixed = run(BLOCK, building_use="composite", storeys=storeys)
        assert mixed["exempt"] is False and mixed["exempt_reason"] is None
        assert mixed["building_inspection"]["notice_possible"] is mixed["window_inspection"]["notice_possible"] is True
        assert ("composite building (s. 2(1))" in mixed.get("no_exemption_note", "")) is exempt
        assert "no_exemption_note" not in r
        assert "no_exemption_note" not in run(BLOCK, building_use="composite", storeys=storeys, exemption="government")


@pytest.mark.parametrize(("exemption", "law"), [
    ("nt_certificate_of_exemption", "Cap. 121 s. 7(1)(a)"), ("government", "s. 41(1)(a)"),
    ("housing_authority_unsold", "Cap. 283 s. 18(2)"), ("hong_kong_garrison", "s. 41(1)(b)"),
])
def test_other_exemptions(exemption, law) -> None:
    for use in ("domestic", "composite", "non_domestic"):
        r = run(BLOCK, exemption=exemption, building_use=use, storeys=3, has_occupation_permit=False)
        assert r["exempt"] is True and law in r["exempt_reason"]
        assert not r["building_inspection"]["notice_possible"] and not r["window_inspection"]["notice_possible"]


def test_a_certificate_of_exemption_stops_at_three_storeys() -> None:
    """Cap. 121 s. 7(2) and Sch. Part 1: not for a building of more than 3 storeys. The other exemptions have no such limit."""
    for use in ("domestic", "composite", "non_domestic"):
        for storeys in (4, 20):
            refuse(BLOCK, r"more than 3 storeys \(Cap. 121 s. 7\(2\)", exemption="nt_certificate_of_exemption", building_use=use,
                   storeys=storeys)
    for exemption in ("government", "housing_authority_unsold", "hong_kong_garrison"):
        assert run(BLOCK, exemption=exemption, storeys=20)["exempt"] is True


def test_no_occupation_permit() -> None:
    r = run(BLOCK, TIER1, has_occupation_permit=False)
    assert "30B(2)(b)" in r["verification_scope_note"] and r["building_inspection"]["notice_possible"] is True
    # The age is then for the Building Authority, so an earlier notice than completed_date suggests is accepted.
    run(BLOCK, TIER1, has_occupation_permit=False, last_building_notice_date="2015-01-01", last_building_notice_complied=True)
    # The gap ended in 2023, but the building only turns 30 in 2027.
    r = run(BLOCK, TIER1, has_occupation_permit=False, completed_date="1997-05-01", last_building_notice_date="2013-01-01",
            last_building_notice_complied=True)["building_inspection"]
    assert (r["notice_possible"], r["notice_possible_from"]) == (False, "2027-05-01")
    refuse(BLOCK, "before the building was 30", last_building_notice_date="2020-07-09", last_building_notice_complied=True)
    run(BLOCK, last_building_notice_date="2020-07-10", last_building_notice_complied=True)
    refuse(BLOCK, "before the building was 10", completed_date="2008-07-10", last_window_notice_date="2018-07-09",
           last_window_notice_complied=True)
    run(BLOCK, completed_date="2008-07-10", last_window_notice_date="2018-07-10", last_window_notice_complied=True)


@pytest.mark.parametrize(("key", "years", "section"), [("building", 10, "30B"), ("window", 5, "30C")])
@pytest.mark.parametrize("last", ["2013-01-01", "2014-12-31", "2016-02-29", "2015-02-28"])
def test_gap_after_a_notice(key, years, section, last) -> None:
    # The 10 or 5 years must expire first: a notice of 1 January 2013 bars another up to and including 1 January 2023.
    barred_until = {"2016-02-29": f"{2016 + years}-02-28"}.get(last, f"{int(last[:4]) + years}{last[4:]}")
    first = date.fromisoformat(barred_until) + timedelta(days=1)
    given = {"completed_date": "1970-01-01", f"last_{key}_notice_date": last}
    for shift in (-1, 0, 1):
        day = (first + timedelta(days=shift)).isoformat()
        r = run(BLOCK, assessment_date=day, **given, **{f"last_{key}_notice_complied": True})[f"{key}_inspection"]
        assert (r["notice_possible"], r["notice_possible_from"]) == (shift >= 0, first.isoformat())
        assert r["previous_notice"] == "complied" and r["section"].startswith(f"{section}(1") and r["section"] != f"{section}(1)"
        # No gap applies until the earlier notice has been complied with.
        r = run(BLOCK, assessment_date=day, **given, **{f"last_{key}_notice_complied": False})[f"{key}_inspection"]
        assert (r["notice_possible"], r["previous_notice"], r["section"]) == (True, "outstanding", f"{section}(1)")


def test_each_scheme_has_its_own_gap() -> None:
    r = run(BLOCK, completed_date="1970-01-01", last_building_notice_date="2020-01-01", last_building_notice_complied=True)
    assert r["building_inspection"]["notice_possible"] is False and r["window_inspection"]["notice_possible"] is True
    r = run(BLOCK, completed_date="1970-01-01", last_window_notice_date="2025-01-01", last_window_notice_complied=True)
    assert r["building_inspection"]["notice_possible"] is True and r["window_inspection"]["notice_possible"] is False


def test_age_alone_creates_no_duty() -> None:
    assert "only after the Building Authority serves a notice" in run(BLOCK)["duty_note"]


def test_inspection_input_errors() -> None:
    refuse(BLOCK, "on or after 2012-06-30", assessment_date="2012-06-29")
    run(BLOCK, assessment_date="2012-06-30")
    refuse(BLOCK, "after assessment_date", completed_date="2026-12-24")
    run(BLOCK, completed_date="2026-12-23")
    for key in ("building", "window"):
        day, done = f"last_{key}_notice_date", f"last_{key}_notice_complied"
        refuse(BLOCK, "together", **{day: "2022-01-01"})
        refuse(BLOCK, "together", **{done: True})
        refuse(BLOCK, "after assessment_date", **{day: "2026-12-24", done: True})
        refuse(BLOCK, "on or after 2012-06-30", completed_date="1970-01-01", **{day: "2012-06-29", done: True})
        run(BLOCK, completed_date="1970-01-01", **{day: "2012-06-30", done: True})
        refuse(BLOCK, "outside Part 2A", storeys=3, **{day: "2022-01-01", done: True})


# --- Served notices --------------------------------------------------------------------------------


@pytest.mark.parametrize(("kind", "limits"), [
    ("building_common_parts", {"appoint_inspector": (5, "2026-11-15"), "finish_inspection": (9, "2027-03-15"),
                               "finish_repair": (24, "2028-06-15")}),
    ("building_individual_premises", {"appoint_inspector": (3, "2026-09-15"), "finish_inspection": (6, "2026-12-15"),
                                      "finish_repair": (12, "2027-06-15")}),
    ("window_individual_premises", {"finish_inspection_and_repair": (6, "2026-12-15")}),
    ("window_common_parts", {"finish_inspection_and_repair": (9, "2027-03-15")}),
])
def test_time_limits_and_penalties(kind, limits) -> None:
    r = run(NOTICE, notice_kind=kind)
    assert {k: (v["months"], v["last_date"]) for k, v in r["usual_time_limits"].items()} == limits
    window = kind.startswith("window")
    # s. 40(1BC): level 5, 1 year, $5,000 a day. s. 40(1BD): level 4, 3 months, $2,000 a day.
    fine, months, daily = (2_500_000, 3, 200_000) if window else (5_000_000, 12, 500_000)
    assert (r["max_fine_cents"], r["max_imprisonment_months"], r["max_daily_fine_cents"]) == (fine, months, daily)
    assert r["who_inspects"] == ("qualified person" if window else "registered inspector")
    assert r.get("fixed_penalty_cents") == (150_000 if window else None)
    assert "max_total_fine_cents" not in r and "fixed_penalty_pay_or_dispute_by" not in r
    for days in (0, 1, 2, 100):
        r = run(NOTICE, notice_kind=kind, offence_start_date="2026-12-16", offence_days=days)
        assert r["max_total_fine_cents"] == fine + days * daily


def test_fines_are_checked_on_the_dates_of_the_offence() -> None:
    late = dict(NOTICE, notice_date="2027-03-01")
    assert run(late)["schedule_coverage_complete"] is True
    for start, days, known in (("2027-03-31", 0, True), ("2027-03-31", 1, True), ("2027-03-31", 2, False), ("2027-04-01", 0, False),
                               ("2027-08-02", 30, False)):
        r = run(late, TIER3 if known else TIER1, offence_start_date=start, offence_days=days)
        assert r["schedule_coverage_complete"] is known
    refuse(NOTICE, "together", offence_days=1)
    refuse(NOTICE, "together", offence_start_date="2026-12-16")
    refuse(NOTICE, "after notice_date", offence_start_date="2026-06-15", offence_days=1)
    run(NOTICE, offence_start_date="2026-06-16", offence_days=1)
    run(NOTICE, TIER1, offence_start_date="2099-12-31", offence_days=1)
    refuse(NOTICE, "end by 2099-12-31", offence_start_date="2099-12-31", offence_days=2)


def test_what_else_can_follow_a_notice() -> None:
    for base, power in ((NOTICE, "s. 30B(10) and (11)"), (WINDOW, "s. 30C(8) and (9)")):
        r = run(base)
        assert power in r["default_works_note"] and "20% (s. 33(1))" in r["default_works_note"]
        assert "39B(1A) and 40(4C)" in r["default_works_note"] and "at the time of the offence" in r["penalty_note"]
        assert "signboards (s. 30B(6))" in r["scope_note"]
    assert "signboards (s. 30B(6))" in run(BLOCK)["scope_note"]


def test_time_limits_at_month_ends() -> None:
    def last(day):
        return [v["last_date"] for v in run(NOTICE, notice_date=day)["usual_time_limits"].values()]

    assert last("2024-09-30") == ["2025-02-28", "2025-06-30", "2026-09-30"]
    assert last("2025-08-31") == ["2026-01-31", "2026-05-31", "2027-08-31"]
    assert last("2026-05-31") == ["2026-10-31", "2027-02-28", "2028-05-31"]
    assert last("2024-07-31") == ["2024-12-31", "2025-04-30", "2026-07-31"]


def test_older_and_later_notices() -> None:
    assert "1 June 2024" in run(NOTICE, TIER1, notice_date="2024-05-31")["verification_scope_note"]
    assert run(NOTICE, notice_date="2024-06-01")["schedule_coverage_complete"] is True
    assert run(NOTICE, notice_date="2027-03-31")["schedule_coverage_complete"] is True
    assert run(NOTICE, TIER1, notice_date="2027-04-01")["schedule_coverage_complete"] is False
    refuse(NOTICE, "on or after 2012-06-30", notice_date="2012-06-29")
    run(NOTICE, TIER1, notice_date="2012-06-30")


def test_fixed_penalty_date() -> None:
    # Past covered_until (2027-03-31), the date of the penalty notice also steps the receipt down.
    for served, last, tier in (("2026-12-01", "2026-12-22", TIER3), ("2026-06-16", "2026-07-07", TIER3),
                               ("2027-03-31", "2027-04-21", TIER3), ("2027-04-01", "2027-04-22", TIER1),
                               ("2028-02-10", "2028-03-02", TIER1)):
        r = run(WINDOW, tier, penalty_notice_date=served)
        assert (r["fixed_penalty_pay_or_dispute_by"], r["schedule_coverage_complete"]) == (last, tier == TIER3)
    # The later of the two dates decides, whichever it is.
    offence = {"offence_start_date": "2027-04-01", "offence_days": 1}
    assert run(WINDOW, TIER1, penalty_notice_date="2026-12-01", **offence)["schedule_coverage_complete"] is False
    offence["offence_start_date"] = "2026-12-01"
    assert run(WINDOW, TIER1, penalty_notice_date="2027-04-01", **offence)["schedule_coverage_complete"] is False
    refuse(WINDOW, "after notice_date", penalty_notice_date="2026-06-15")
    refuse(NOTICE, "only to a window notice", penalty_notice_date="2026-12-01")


# --- Fire safety -----------------------------------------------------------------------------------


@pytest.mark.parametrize("base", [SHOPS, FLATS])
@pytest.mark.parametrize(("plans", "built", "status"), [
    ("1987-02-28", None, "in_scope"), ("1987-03-01", None, "in_scope"), ("1987-03-01", "1990-01-01", "in_scope"),
    ("1987-03-02", "1990-01-01", "out_of_scope"), ("1987-03-02", "1987-03-02", "out_of_scope"),
    # Constructed by the cutoff, with no plans submitted by then: paragraph (b).
    ("1987-03-02", "1987-03-01", "in_scope"), (None, "1987-03-01", "in_scope"), (None, "1987-02-28", "in_scope"),
    # Built later, and nothing said about the plans: they may have been submitted by the cutoff.
    (None, "1987-03-02", "plans_date_needed"),
])
def test_cutoff(base, plans, built, status) -> None:
    case = {k: v for k, v in base.items() if k != "constructed_date"}
    case |= {k: v for k, v in (("plans_first_submitted_date", plans), ("constructed_date", built)) if v}
    r = run(case)
    assert r["status"] == status
    assert r["directions_possible"] is {"in_scope": True, "out_of_scope": False, "plans_date_needed": None}[status]
    assert bool(r["requirements"]) is (status == "in_scope")
    assert ("If no plans were submitted by then" in r["reason"]) is (status == "plans_date_needed")


def test_kind_of_building() -> None:
    for storeys, status in ((0, "out_of_scope"), (3, "out_of_scope"), (4, "in_scope"), (5, "in_scope")):
        assert run(FLATS, domestic_storeys=storeys)["status"] == status
    # A composite building has no minimum number of storeys.
    assert run(SHOPS)["status"] == "in_scope"
    assert run(SHOPS, non_domestic_part_all_industrial=True)["status"] == "out_of_scope"
    for base in (SHOPS, FLATS):
        assert "Cap. 121" in run(base, built_under_cap121=True)["reason"]
        assert run(base, built_under_cap121=True)["status"] == "out_of_scope"
    office = dict(mode="fire_safety", building_use="non_domestic", built_under_cap121=False)
    assert run(office)["status"] == "out_of_scope" and "Cap. 502" in run(office)["scope_note"]
    # Cap. 572 has no exemption like Cap. 123 s. 41, but an Ordinance binds the Government only if it says or implies so.
    assert "Housing Authority buildings are covered" in run(FLATS)["scope_note"]
    assert "Government owns (Cap. 1 s. 66(1))" in run(FLATS)["scope_note"]


def test_requirements() -> None:
    def rows(base):
        return [(row["part"], row["who"], row["schedule"]) for row in run(base)["requirements"]]

    assert rows(SHOPS) == [("non_domestic", "owner", "1"), ("non_domestic", "occupier", "3"), ("domestic", "owner", "2")]
    assert rows(FLATS) == [("domestic", "owner", "2")]


@pytest.mark.parametrize(("breach", "old", "new"), [
    # Dollars. Before 13 December 2024: level 4 and level 5. From then: level 6 and $200,000 (Ord. No. 32 of 2024).
    ("direction", (25_000, 2_500), (100_000, 10_000)), ("compliance_order", (50_000, 5_000), (200_000, 20_000)),
])
def test_fines(breach, old, new) -> None:
    def fine(start, days, tier=TIER3):
        r = run(SHOPS, tier, breach=breach, failure_start_date=start, failure_days=days)
        assert r["last_day_of_failure"] == (date.fromisoformat(start) + timedelta(days=days - 1)).isoformat()
        return [r[k] // 100 for k in ("max_fine_cents", "max_daily_fine_cents", "max_total_fine_cents")]

    for days in (1, 2, 30):
        assert fine("2024-12-13", days) == [*new, new[0] + days * new[1]]
        assert fine("2024-11-13", days) == [*old, old[0] + days * old[1]]
    assert fine("2024-12-12", 1) == [*old, old[0] + old[1]]
    # A failure that spans the change.
    assert fine("2024-12-12", 2, TIER1) == [old[0], new[1], old[0] + old[1] + new[1]]
    assert fine("2024-12-10", 10, TIER1) == [old[0], new[1], old[0] + 3 * old[1] + 7 * new[1]]


def test_fire_safety_coverage_and_errors() -> None:
    assert run(SHOPS, **{**BREACH, "failure_start_date": "2027-03-31"})["schedule_coverage_complete"] is True
    assert run(SHOPS, TIER1, **{**BREACH, "failure_start_date": "2027-03-31", "failure_days": 2})[
        "schedule_coverage_complete"] is False
    run(SHOPS, **{**BREACH, "failure_start_date": "2007-07-01"})
    refuse(SHOPS, "on or after 2007-07-01", **{**BREACH, "failure_start_date": "2007-06-30"})
    for key in BREACH:
        refuse(SHOPS, "together", drop=key, **BREACH)
    refuse(SHOPS, "within Cap. 572", built_under_cap121=True, **BREACH)
    refuse({k: v for k, v in SHOPS.items() if k != "constructed_date"} | {"plans_first_submitted_date": "1990-01-01"},
           "constructed_date is required")
    refuse(SHOPS, "constructed_date is required", drop="constructed_date")
    refuse(SHOPS, "domestic_storeys for a domestic", domestic_storeys=4)
    refuse(FLATS, "domestic_storeys for a domestic", drop="domestic_storeys")
    refuse(FLATS, "all_industrial for a composite", non_domestic_part_all_industrial=False)
    refuse(SHOPS, "all_industrial for a composite", drop="non_domestic_part_all_industrial")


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
    assert "location is not enough" in schema["properties"]["exemption"]["description"]
    assert "at most 3 storeys" in schema["properties"]["exemption"]["description"]
    assert "hotel" in schema["properties"]["building_use"]["description"]
    for case in (*CASES, {**SHOPS, **BREACH}):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    for base in CASES:
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
        for other in CASES:
            if other["mode"] != base["mode"]:
                reject({**other, **base})
    done = {"last_building_notice_complied": True, "last_window_notice_complied": True}
    for base, key in (
        (BLOCK, "assessment_date"), (BLOCK, "completed_date"), ({**BLOCK, **done}, "last_building_notice_date"),
        ({**BLOCK, **done}, "last_window_notice_date"), (NOTICE, "notice_date"), (WINDOW, "penalty_notice_date"),
        ({**NOTICE, "offence_days": 1}, "offence_start_date"),
        (SHOPS, "constructed_date"), (SHOPS, "plans_first_submitted_date"), ({**SHOPS, **BREACH}, "failure_start_date"),
        # Dates are checked even when they cannot change the answer.
        ({**SHOPS, "built_under_cap121": True}, "constructed_date"),
    ):
        for bad in ("2026-02-30", "2026-4-01", " 2026-04-01", 20260401, None, "2100-01-01"):
            reject({**base, key: bad})
    for base, key, low, high in (
        (BLOCK, "storeys", 1, 200), (FLATS, "domestic_storeys", 0, 200),
        ({**FLATS, "built_under_cap121": True}, "domestic_storeys", 0, 200),
        ({**NOTICE, "notice_date": "2012-06-30", "offence_start_date": "2012-07-01"}, "offence_days", 0, 31_960),
        ({**SHOPS, **BREACH, "failure_start_date": "2007-07-01"}, "failure_days", 1, 33_787),
    ):
        for good in (low, high):
            assert client.post(f"/v1/eval/{TOOL}", json={**base, key: good}).status_code == 200
        for bad in (True, low - 1, 1.0, "1", high + 1):
            reject({**base, key: bad})
    for base, key in (
        (BLOCK, "has_occupation_permit"), (SHOPS, "built_under_cap121"), (SHOPS, "non_domestic_part_all_industrial"),
        ({**SHOPS, "built_under_cap121": True}, "non_domestic_part_all_industrial"),
        ({**BLOCK, "last_window_notice_date": "2022-01-01"}, "last_window_notice_complied"),
        ({**BLOCK, "last_building_notice_date": "2022-01-01"}, "last_building_notice_complied"),
    ):
        for bad in (0, 1, "true"):
            reject({**base, key: bad})
    for base, key in ((BLOCK, "building_use"), (BLOCK, "exemption"), (NOTICE, "notice_kind"), (SHOPS, "building_use"),
                      ({**SHOPS, **BREACH}, "breach")):
        reject({**base, key: "other"})
