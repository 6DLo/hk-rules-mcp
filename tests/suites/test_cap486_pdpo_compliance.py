"""Cap. 486: access requests, fees, direct marketing, doxxing and the Commissioner's notices. Expected results come from the text of
Cap. 486 and Cap. 1 s. 71, with dates and amounts written out here rather than read from the fact file."""

from __future__ import annotations

import hashlib
import itertools
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap486_pdpo_compliance import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_pdpo_compliance_eval"
NAME = "cap486_pdpo_compliance.json"
TIER1, TIER2 = "tier1_official_vectors", "tier2_boundary_swept"

ACCESS = dict(mode="access_request", received_date="2026-06-01")
FEE = dict(mode="access_fee", fee_for="access_copy", fee_cents=10_000, cost_cents=10_000)
OWN = dict(mode="direct_marketing", activity="own_use", informed=True, consent="written", within_consent=True,
           told_of_right_to_stop=True, stop_request="none")
ORAL = {**OWN, "consent": "oral", "consent_date": "2026-06-05", "use_date": "2026-06-20", "confirmation_sent_date": "2026-06-20"}
GIVE = dict(mode="direct_marketing", activity="provide_to_others", for_gain=True, informed=True, consent="written",
            within_consent=True, stop_request="none")
DOX = dict(mode="doxxing", disclosure_date="2026-03-01", relevant_consent=False, state_of_mind="intent", harm_caused=False)
CEASE = dict(mode="notice", notice_kind="cessation_notice", served_date="2026-06-01")
ENFORCE = dict(mode="notice", notice_kind="enforcement_notice", served_date="2026-06-01", urgent=False)
CASES = (ACCESS, FEE, OWN, ORAL, GIVE, DOX, CEASE, ENFORCE)
STANDARD, FOR_GAIN = (500_000, 3), (1_000_000, 5)  # Dollars and years.


def run(base: dict, tier: str = TIER2, drop: tuple[str, ...] = (), **changes) -> dict:
    case = {k: v for k, v in {**base, **changes}.items() if k not in drop}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
    return r


def refuse(base: dict, match: str, drop: tuple[str, ...] = (), **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if k not in drop})


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 14
    for v in vectors:
        assert v["tool"] == TOOL and v["source_type"] == "clean_room_synthetic"
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- Access requests -------------------------------------------------------------------------------


@pytest.mark.parametrize(("received", "day_40", "last"), [
    ("2026-06-01", "2026-07-11", "2026-07-11"),  # A Saturday that is not a holiday counts.
    ("2026-05-11", "2026-06-20", "2026-06-20"),
    ("2026-05-12", "2026-06-21", "2026-06-22"),  # Sunday.
    ("2026-05-13", "2026-06-22", "2026-06-22"),
    ("2026-05-22", "2026-07-01", "2026-07-02"),  # Establishment Day, a Wednesday.
    ("2026-11-15", "2026-12-25", "2026-12-28"),  # Christmas Day, then Saturday 26 (a holiday) and Sunday 27.
    ("2026-01-08", "2026-02-17", "2026-02-20"),  # Three days of Lunar New Year.
    ("2026-02-22", "2026-04-03", "2026-04-08"),  # Good Friday to Tuesday 7 April are all holidays.
    ("2025-12-31", "2026-02-09", "2026-02-09"),
])
def test_forty_days(received, day_40, last) -> None:
    r = run(ACCESS, received_date=received)
    assert (r["day_40"], r["last_date"], r["status"]) == (day_40, last, "awaiting_response")
    assert r["on_time"] is r["days_late"] is r["refusal"] is None
    assert r["breach_max_fine_cents"] == 1_000_000
    end = date.fromisoformat(last)
    for shift in (-1, 0, 1, 2):
        given = (end + timedelta(days=shift)).isoformat()
        for response in ("complied", "told_unable", "refused"):
            ground = {"refusal_ground": "exemption"} if response == "refused" else {}
            r = run(ACCESS, received_date=received, response=response, response_date=given, **ground)
            assert (r["on_time"], r["days_late"]) == (shift <= 0, max(0, shift))


def test_severe_weather() -> None:
    assert "2026-07-11" in run(ACCESS)["severe_weather_note"]
    for days, last in (
        ([], "2026-07-11"), (["2026-07-10"], "2026-07-11"), (["2026-07-11"], "2026-07-13"), (["2026-07-12"], "2026-07-11"),
        (["2026-07-13", "2026-07-11"], "2026-07-14"),
    ):
        r = run(ACCESS, severe_weather_dates=days)
        assert r["last_date"] == last and "severe_weather_note" not in r
    assert run(CEASE, severe_weather_dates=["2026-06-15"])["appeal_by"] == "2026-06-16"
    assert run(ORAL, severe_weather_dates=["2026-06-20"])["confirm_consent_by"] == "2026-06-22"


def test_years_without_a_holiday_calendar() -> None:
    assert run(ACCESS, received_date="2027-11-21")["last_date"] == "2027-12-31"
    for received in ("2027-11-22", "2024-11-21"):
        r = run(ACCESS, TIER1, received_date=received)
        assert r["holiday_coverage_complete"] is False
    assert run(ACCESS, received_date="2024-11-22")["day_40"] == "2025-01-01"
    assert run(CEASE, TIER1, served_date="2028-01-03")["holiday_coverage_complete"] is False
    assert run(ORAL, TIER1, consent_date="2024-06-05")["holiday_coverage_complete"] is False
    for base in (FEE, OWN, GIVE, DOX):
        assert "holiday_coverage_complete" not in run(base) and len(run(base)["fact_provenance"]) == 1
    for base in (ACCESS, ORAL, CEASE):
        assert len(run(base)["fact_provenance"]) == 2


@pytest.mark.parametrize(("ground", "section", "duty"), [
    ("identity_not_shown", "20(1)(a)", "must"), ("names_another_person", "20(1)(b)", "must"), ("prohibited_by_law", "20(1)(c)", "must"),
    ("not_written_in_chinese_or_english", "20(3)(a)", "may"), ("cannot_locate_data", "20(3)(b)", "may"),
    ("repeated_request", "20(3)(c)", "may"), ("controlled_by_another_data_user", "20(3)(d)", "may"),
    ("not_on_specified_form", "20(3)(e)", "may"), ("entitled_by_law", "20(3)(ea)", "may"), ("exemption", "20(3)(f)", "may"),
    ("fee_unpaid", "20(3)(ea) and 28(5)", "may"),
])
def test_refusals(ground, section, duty) -> None:
    r = run(ACCESS, response="refused", response_date="2026-06-10", refusal_ground=ground)
    assert (r["refusal"]["section"], r["refusal"]["data_user"], r["status"]) == (section, f"{duty}_refuse", "refused")
    assert "4 years (s. 27)" in r["next_step"]
    conditional = {"names_another_person": "s. 20(2)(b)", "repeated_request": "2 or more", "controlled_by_another_data_user": "s. 21(1)(c)",
                   "exemption": "Part 8", "fee_unpaid": "until the fee is paid"}
    assert ("condition" in r["refusal"]) is (ground in conditional)
    assert conditional.get(ground, "") in r["refusal"].get("condition", "")


def test_other_responses() -> None:
    r = run(ACCESS, response="told_unable", response_date="2026-07-11")
    assert r["status"] == "must_still_comply" and "as soon as practicable" in r["next_step"] and r["refusal"] is None
    r = run(ACCESS, response="complied", response_date="2026-06-01")
    assert (r["status"], r["on_time"], r["days_late"]) == ("complied", True, 0) and "next_step" not in r
    refuse(ACCESS, "before received_date", response="complied", response_date="2026-05-31")
    refuse(ACCESS, "Supply response_date", response="complied")
    refuse(ACCESS, "Supply response_date", response_date="2026-06-10")
    refuse(ACCESS, "Supply refusal_ground", response="refused", response_date="2026-06-10")
    refuse(ACCESS, "Supply refusal_ground", response="complied", response_date="2026-06-10", refusal_ground="exemption")
    refuse(ACCESS, "Supply refusal_ground", refusal_ground="exemption")


# --- Fees ------------------------------------------------------------------------------------------


def test_fees() -> None:
    def fee(kind, charged, **more):
        r = run({"mode": "access_fee"}, fee_for=kind, fee_cents=charged, **more)
        assert r["breach_max_fine_cents"] == 1_000_000
        return [r[k] for k in ("fee_can_be_charged", "max_fee_cents", "within_limit", "excess_cents", "can_wait_for_payment")]

    for charged, ok, excess in ((0, True, 0), (9_999, True, 0), (10_000, True, 0), (10_001, False, 1)):
        assert fee("access_copy", charged, cost_cents=10_000) == [True, 10_000, ok, excess, ok]
        assert fee("further_copy", charged, cost_cents=10_000) == [True, 10_000, ok, excess, False]
        # s. 28(4): no more than the lowest fee for another form, and never more than the cost.
        assert fee("access_copy", charged, cost_cents=20_000, lowest_fee_in_other_form_cents=10_000) == [True, 10_000, ok, excess, ok]
        assert fee("access_copy", charged, cost_cents=10_000, lowest_fee_in_other_form_cents=20_000) == [True, 10_000, ok, excess, ok]
    for kind in ("refusal", "correction_request"):
        assert fee(kind, 0) == [False, 0, True, 0, False]
        assert fee(kind, 1) == [False, 0, False, 1, False]
        refuse({"mode": "access_fee"}, "Supply cost_cents", fee_for=kind, fee_cents=0, cost_cents=0)
    for kind in ("access_copy", "further_copy"):
        refuse({"mode": "access_fee"}, "Supply cost_cents", fee_for=kind, fee_cents=0)
    refuse(FEE, "only to access_copy", fee_for="further_copy", lowest_fee_in_other_form_cents=1)


# --- Direct marketing ------------------------------------------------------------------------------


def breaches(base: dict, drop: tuple[str, ...] = (), **changes) -> dict[str, tuple[int, int]]:
    r = run(base, drop=drop, **changes)
    assert r["allowed"] is (not r["breaches"])
    return {b["section"]: (b["max_fine_cents"] // 100, b["max_imprisonment_years"]) for b in r["breaches"]}


def test_own_use() -> None:
    assert breaches(OWN) == {}
    assert breaches(OWN, informed=False) == {"35C(5)": STANDARD}
    assert breaches(OWN, ("within_consent",), consent="none") == {"35E(4)": STANDARD}
    assert breaches(OWN, within_consent=False) == {"35E(4)": STANDARD}
    assert breaches(OWN, told_of_right_to_stop=False) == {"35F(3)": STANDARD}
    assert breaches(OWN, stop_request="data_subject") == {"35G(4)": STANDARD}
    assert breaches(OWN, stop_request="supplier") == {"35L(7)": STANDARD}
    # s. 35E applies only to a data user that complied with s. 35C. The right to stop does not depend on that (s. 35G(2)).
    assert breaches(OWN, ("within_consent",), informed=False, consent="none", told_of_right_to_stop=False,
                    stop_request="data_subject") == {"35C(5)": STANDARD, "35F(3)": STANDARD, "35G(4)": STANDARD}


def test_providing_data() -> None:
    for gain, limits in ((True, FOR_GAIN), (False, STANDARD)):
        assert breaches(GIVE, for_gain=gain) == {}
        assert breaches(GIVE, for_gain=gain, informed=False) == {"35J(5)": limits}
        assert breaches(GIVE, ("within_consent",), for_gain=gain, consent="none") == {"35K(4)": limits}
        assert breaches(GIVE, for_gain=gain, within_consent=False) == {"35K(4)": limits}
        assert breaches(GIVE, for_gain=gain, consent="oral") == {"35K(4)": limits}
        assert breaches(GIVE, for_gain=gain, stop_request="data_subject") == {"35L(6)": limits}
        # Only a person who was informed can ask under s. 35L(1).
        assert breaches(GIVE, for_gain=gain, informed=False, stop_request="data_subject") == {"35J(5)": limits}
        assert breaches(GIVE, for_gain=gain, consent="oral", stop_request="data_subject") == {"35K(4)": limits, "35L(6)": limits}
    assert run(GIVE, consent="oral", within_consent=False)["breaches"][0]["reason"] == (
        "Consent: outside what was consented to; the consent must be in writing.")
    for base in (OWN, GIVE):
        assert run(base, drop=("within_consent",), consent="none")["breaches"][0]["reason"] == "Consent: no consent."


def test_oral_consent() -> None:
    def problem(drop=(), **changes):
        r = run(ORAL, drop=drop, **changes)
        assert {b["section"] for b in r["breaches"]} <= {"35E(4)"}
        return r["breaches"][0]["reason"] if r["breaches"] else None

    # Consent on Friday 5 June 2026. Day 14 is Friday 19 June, Tuen Ng Festival, so the last day is Saturday 20 June.
    assert run(ORAL)["confirm_consent_by"] == "2026-06-20"
    assert problem() is None
    assert "too late" in problem(confirmation_sent_date="2026-06-21", use_date="2026-06-21")
    assert "used before" in problem(use_date="2026-06-19")
    assert problem(confirmation_sent_date="2026-06-05", use_date="2026-06-05") is None
    assert "not confirmed" in problem(("confirmation_sent_date",))
    assert "outside" in problem(within_consent=False)
    # An ordinary 14 days: 1 to 15 June.
    for sent, late in (("2026-06-14", False), ("2026-06-15", False), ("2026-06-16", True)):
        assert bool(problem(consent_date="2026-06-01", confirmation_sent_date=sent)) is late
    assert breaches(ORAL, informed=False) == {"35C(5)": STANDARD}
    refuse(ORAL, "use_date is before", use_date="2026-06-04")
    refuse(ORAL, "confirmation_sent_date is before", confirmation_sent_date="2026-06-04")
    for key in ("consent_date", "use_date"):
        refuse(ORAL, f"Supply {key}", (key,))
        refuse(OWN, f"Supply {key}", **{key: "2026-06-05"})
        refuse(GIVE, f"Supply {key}", consent="oral", **{key: "2026-06-05"})
    for extra in ({"confirmation_sent_date": "2026-06-05"}, {"severe_weather_dates": []}):
        refuse(OWN, "apply only to own_use with oral", **extra)
        refuse(GIVE, "apply only to own_use with oral", consent="oral", **extra)


def test_exemptions() -> None:
    gone = ("informed", "consent", "within_consent")
    # Division 2 does not apply at all (s. 35B).
    for told, stop in itertools.product((True, False), ("none", "data_subject")):
        r = run(OWN, drop=gone, exemption="social_or_health_services", told_of_right_to_stop=told, stop_request=stop)
        assert (r["allowed"], r["exempt_under"]) == (True, "35B")
    # s. 35L is in Division 3, which s. 35B does not switch off.
    assert breaches(OWN, gone, exemption="social_or_health_services", stop_request="supplier") == {"35L(7)": STANDARD}
    # s. 35D lifts s. 35C (and so s. 35E), but not ss. 35F and 35G.
    for exemption, section in (("used_before_april_2013", "35D(1)"), ("supplier_confirmed_consent", "35D(2)")):
        r = run(OWN, drop=gone, exemption=exemption)
        assert (r["allowed"], r["exempt_under"]) == (True, section)
        assert breaches(OWN, gone, exemption=exemption, told_of_right_to_stop=False) == {"35F(3)": STANDARD}
        assert breaches(OWN, gone, exemption=exemption, stop_request="data_subject") == {"35G(4)": STANDARD}
        refuse(GIVE, "does not apply to this activity", gone, exemption=exemption)
    for gain, stop in itertools.product((True, False), ("none", "data_subject")):
        r = run(GIVE, drop=gone, exemption="own_agent", for_gain=gain, stop_request=stop)
        assert (r["allowed"], r["exempt_under"]) == (True, "35I(2)")
        assert "Division 2 (ss. 35C and 35E to 35G) applies" in r["agent_note"]
    assert "agent_note" not in run(GIVE)
    assert run(GIVE, drop=gone, exemption="social_or_health_services", for_gain=False)["exempt_under"] == "35I(1)"
    refuse(GIVE, "not provided for gain", gone, exemption="social_or_health_services")
    refuse(OWN, "does not apply to this activity", gone, exemption="own_agent")
    refuse(OWN, "Supply informed", exemption="used_before_april_2013")
    refuse(OWN, "Supply consent", ("informed",), exemption="used_before_april_2013")


def test_marketing_input_errors() -> None:
    refuse(OWN, "Supply for_gain", for_gain=True)
    refuse(GIVE, "Supply for_gain", ("for_gain",))
    refuse(GIVE, "from the supplier", stop_request="supplier")
    refuse(OWN, "Supply told_of_right_to_stop", ("told_of_right_to_stop",))
    refuse(GIVE, "Supply told_of_right_to_stop", told_of_right_to_stop=True)
    for base in (OWN, GIVE):
        refuse(base, "Supply informed", ("informed",))
        refuse(base, "Supply consent", ("consent", "within_consent"))
        refuse(base, "Supply within_consent", ("within_consent",))
        refuse(base, "Supply within_consent", consent="none")


# --- Doxxing ---------------------------------------------------------------------------------------


def test_doxxing() -> None:
    for consent, mind, harm, sold in itertools.product((True, False), ("intent", "reckless", "neither"), (True, False), (None, True, False)):
        r = run(DOX, relevant_consent=consent, state_of_mind=mind, harm_caused=harm,
                **({} if sold is None else {"taken_from_data_user_for_gain_or_loss": sold}))
        expected = []
        if not consent and mind != "neither":
            # s. 64(3D): $1,000,000 and 5 years on indictment. s. 64(3B): level 6 ($100,000) and 2 years.
            expected.append(("64(3C)", 1_000_000, 5, "on indictment") if harm else ("64(3A)", 100_000, 2, "summary"))
        if sold:
            expected.append(("64(1)", 1_000_000, 5, None))
        assert [(o["section"], o["max_fine_cents"] // 100, o["max_imprisonment_years"], o.get("trial")) for o in r["offences"]] == expected


def test_law_starts_on_8_october_2021() -> None:
    run(DOX, disclosure_date="2021-10-08")
    run(CEASE, TIER1, served_date="2021-10-08")
    for base, key in ((DOX, "disclosure_date"), (CEASE, "served_date"), (ACCESS, "received_date"), (ORAL, "consent_date")):
        refuse(base, "on or after 2021-10-08", **{key: "2021-10-07"})


# --- Notices ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("base", "urgent", "suspends"), [(CEASE, None, False), (ENFORCE, False, True), (ENFORCE, True, False)])
def test_appeals(base, urgent, suspends) -> None:
    changes = {} if urgent is None else {"urgent": urgent}
    r = run(base, **changes)
    assert (r["appeal_by"], r["appeal_in_time"], r["appeal_suspends_notice"]) == ("2026-06-15", None, suspends)
    assert r["must_comply_by_date_in_notice"] is True
    for lodged, in_time in (("2026-06-01", True), ("2026-06-14", True), ("2026-06-15", True), ("2026-06-16", False)):
        r = run(base, appeal_date=lodged, **changes)
        assert (r["appeal_in_time"], r["must_comply_by_date_in_notice"]) == (in_time, not (suspends and in_time))
        # A late appeal suspends nothing, unless the time is extended (Cap. 442 s. 27).
        assert r["appeal_suspends_notice"] is (suspends and in_time) and "Cap. 442 s. 27" in r["late_appeal_note"]
    # Served on 11 December 2026: day 14 is Christmas Day, then a holiday and a Sunday.
    for lodged, in_time in (("2026-12-28", True), ("2026-12-29", False)):
        r = run(base, served_date="2026-12-11", appeal_date=lodged, **changes)
        assert (r["appeal_by"], r["appeal_in_time"]) == ("2026-12-28", in_time)
    refuse(base, "before served_date", appeal_date="2026-05-31", **changes)


def test_notice_penalties() -> None:
    for base in (CEASE, ENFORCE):
        r = run(base)
        assert r["penalties"] == {
            "first_conviction": {"max_fine_cents": 5_000_000, "max_imprisonment_years": 2, "daily_fine_cents": 100_000},
            "later_conviction": {"max_fine_cents": 10_000_000, "max_imprisonment_years": 2, "daily_fine_cents": 200_000},
        }
        for days in (0, 1, 30):
            p = run(base, offence_days=days)["penalties"]
            assert p["first_conviction"]["max_total_fine_cents"] == 5_000_000 + days * 100_000
            assert p["later_conviction"]["max_total_fine_cents"] == 10_000_000 + days * 200_000
        # The totals must not leak into later calls.
        assert run(base) == r
    # s. 66O(1): every day the offence continues. s. 50A(1): only after the conviction.
    assert "after the conviction" not in run(CEASE)["daily_fine_runs"] and "after the conviction" in run(ENFORCE)["daily_fine_runs"]
    assert "anyone else affected" in run(CEASE)["who_can_appeal"] and "anyone else" not in run(ENFORCE)["who_can_appeal"]
    assert (run(CEASE)["section"], run(ENFORCE)["section"]) == ("66M, 66N and 66O", "50 and 50A")
    refuse(CEASE, "Supply urgent", urgent=False)
    refuse(ENFORCE, "Supply urgent", ("urgent",))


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
    assert schema["properties"]["severe_weather_dates"]["maxItems"] == 30
    for field, words in (
        ("consent", "silence is none"), ("response_date", "was served"), ("exemption", "Check the marketing itself with own_use"),
        ("stop_request", "or its marketing agent"),
    ):
        assert words in schema["properties"][field]["description"], field
    assert TOOL in execute_tool("hk_rules_manifest", {"pack": "statutes"})["tools"]
    for case in CASES:
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    for base in CASES:
        for key in base:
            if key != "confirmation_sent_date":  # Omitting it means that no confirmation was sent.
                reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
        for other in CASES:
            if other["mode"] != base["mode"]:
                reject({**other, **base})
    answered = {**ACCESS, "response": "complied", "response_date": "2026-06-10"}
    for base, key in (
        (ACCESS, "received_date"), (answered, "response_date"), (ORAL, "consent_date"), (ORAL, "use_date"),
        (ORAL, "confirmation_sent_date"), (DOX, "disclosure_date"), (CEASE, "served_date"), (CEASE, "appeal_date"),
    ):
        for bad in ("2026-02-30", "2026-6-20", " 2026-06-20", 20260620, None, "2100-01-01", "2021-10-07"):
            reject({**base, key: bad})
    for base in (ACCESS, ORAL, CEASE):
        for bad in ("2026-06-20", {}, [None], [20260620], ["2026-6-20"], ["2026-06-20"] * 31, None):
            reject({**base, "severe_weather_dates": bad})
        assert client.post(f"/v1/eval/{TOOL}", json={**base, "severe_weather_dates": ["2026-06-20"] * 30}).status_code == 200
    for base, key, top in ((FEE, "fee_cents", 10**11), (FEE, "cost_cents", 10**11), (FEE, "lowest_fee_in_other_form_cents", 10**11),
                           (CEASE, "offence_days", 36_500)):
        for good in (0, top):
            assert client.post(f"/v1/eval/{TOOL}", json={**base, key: good}).status_code == 200
        for bad in (True, -1, 1.0, "1", top + 1):
            reject({**base, key: bad})
    for base, key in (
        (OWN, "informed"), (OWN, "within_consent"), (OWN, "told_of_right_to_stop"), (GIVE, "for_gain"), (DOX, "relevant_consent"),
        (DOX, "harm_caused"), (DOX, "taken_from_data_user_for_gain_or_loss"), (ENFORCE, "urgent"),
    ):
        for bad in (0, 1, "true"):
            reject({**base, key: bad})
    for base, key in ((answered, "response"), (FEE, "fee_for"), (OWN, "activity"), (OWN, "consent"), (OWN, "stop_request"),
                      (DOX, "state_of_mind"), (CEASE, "notice_kind")):
        reject({**base, key: "other"})
    reject({**{k: v for k, v in OWN.items() if k not in ("informed", "consent", "within_consent")}, "exemption": "other"})
    reject({**answered, "response": "refused", "refusal_ground": "other"})
