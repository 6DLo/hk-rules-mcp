"""Acknowledging service and pleadings (Cap. 4A and Cap. 336H O. 12 and 18). Expected dates were worked out by hand from the rules before the tool was
written. The model below asks of each day whether an act on it would still be in time, so it does not count forward as the tool does."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp import mcp_server
from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules import load_fact_json
from hk_rules_mcp.rules.cap4a_pleading_deadlines import COURTS, FACT_FILE, LEAN_THEOREMS, STEPS, TOOLS, _Calendar, _evaluate

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_pleading_deadline_eval"
NAME = "cap4a_pleading_deadlines.json"
HIGH, DISTRICT = COURTS
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
DAY = timedelta(days=1)
VECTORS = json.loads((ROOT / "vectors" / "suites" / NAME).read_text(encoding="utf-8"))["vectors"]


def run(step: str, court: str = HIGH, **more: Any) -> dict[str, Any]:
    return execute_tool(TOOL, {"step": step, "court": court, **more})


def writ(day: str, service: str = "direct", indorsed: bool = True) -> dict[str, Any]:
    return {"writ_date": day, "writ_service": service, "claim_indorsed_on_writ": indorsed}


def served(day: str, service: str = "by_hand", **more: Any) -> dict[str, Any]:
    return {"pleading_served_date": day, "pleading_service": service, **more}


def has(receipt: dict[str, Any], text: str) -> bool:
    return any(text in note for note in receipt["notes"])


# --- Worked examples and decided cases ----------------------------------------------------------------


@pytest.mark.parametrize("vector", VECTORS, ids=lambda vector: vector["id"])
def test_vectors(vector: dict[str, Any]) -> None:
    receipt = execute_tool(vector["tool"], vector["input"])
    assert {key: receipt[key] for key in vector["expect"]} == vector["expect"]


@pytest.mark.parametrize(("court", "fields", "acknowledge", "defence"), [
    (HIGH, writ("2017-03-28"), "2017-04-10", "2017-05-08"),  # HCA 731/2017
    (HIGH, writ("2021-11-12"), "2021-11-25", "2021-12-23"),  # [2022] HKCFI 1589
    (DISTRICT, writ("2023-03-31"), "2023-04-13", "2023-05-11"),  # [2023] HKDC 945
    (HIGH, {"acknowledgment_due_date": "2017-10-25", "claim_indorsed_on_writ": False, **served("2017-09-28")}, "2017-10-25", "2017-11-22"),  # [2018] HKCFI 347
])
def test_dates_that_the_courts_have_given(court: str, fields: dict[str, Any], acknowledge: str, defence: str) -> None:
    # The holidays of these years are not on file. None of the days that matter was a holiday.
    calendar = _Calendar(set(), {2017, 2021, 2023})
    receipt = _evaluate({"step": "defence", "court": court, **fields}, load_fact_json(FACT_FILE), calendar)
    assert (receipt["acknowledge_by"], receipt["period_ends"], receipt["file_by"], receipt["serve_by"]) == (acknowledge, defence, defence, defence)
    assert receipt["verification_tier"] == TIER3


def test_a_letter_box_case_that_ends_on_sundays() -> None:
    # [2026] HKDC 175 gives 27 July and 24 August 2025. Both are Sundays, and the judgment does not deal with that.
    receipt = run("defence", DISTRICT, **writ("2025-07-07", "post_or_letter_box"))
    assert (receipt["writ_served_on"], receipt["runs_from"], receipt["period_ends"]) == ("2025-07-14", "2025-07-27", "2025-08-24")
    assert (receipt["acknowledge_by"], receipt["file_by"], receipt["serve_by"]) == ("2025-07-28", "2025-08-25", "2025-08-25")


# --- A model that looks at one day at a time ----------------------------------------------------------


HOLIDAYS = {date.fromisoformat(day) for day in mcp_server.load_holidays()}


def holiday(day: date) -> bool:
    return day.weekday() == 6 or day in HOLIDAYS


def closed(day: date) -> bool:
    return day.weekday() == 5 or holiday(day)


def expected(start: date, days: int, left_out: bool) -> tuple[date, date, date]:
    """The last day of the period, and the last days on which filing and service are in time. A day is within the period if fewer than `days` days
    that count had passed when it began. After the period, filing and service stay in time for as long as every day has been closed or a holiday."""
    passed, end, file, serve = 0, start, None, None
    for day in (start + n * DAY for n in range(1, 130)):
        counts = not (left_out and day.month == 8)
        if counts and passed < days:
            end = day
        passed += counts
        if passed >= days and counts:
            file = file or (None if closed(day) else day)
            serve = serve or (None if holiday(day) else day)
            if file and serve:
                return end, file, serve
    raise AssertionError(start)


@pytest.mark.parametrize("court", COURTS)
@pytest.mark.parametrize("step", ["statement_of_claim", "reply", "defence"])
def test_every_start_day_of_two_years(court: str, step: str) -> None:
    for n in range(0, 700, 1 if step == "reply" else 3):
        day = date(2025, 1, 2) + n * DAY
        if step == "reply":
            fields, start, days = served(day.isoformat(), "post"), day, 28
        elif step == "statement_of_claim":
            fields, start, days = {"intention_to_defend_date": day.isoformat()}, day, 14
        else:
            fields, start, days = {"defence_order_date": day.isoformat()}, day, 28
        for directed in (False, True):
            receipt = run(step, court, **fields, time_runs_in_summer_vacation=directed)
            end, file, serve = expected(start, days, court == HIGH and not directed)
            assert (receipt["period_ends"], receipt["file_by"], receipt["serve_by"]) == (end.isoformat(), file.isoformat(), serve.isoformat()), (day, directed)
            later_end, later_file, _ = expected(start, days, not directed)
            later_serve = later_file if holiday(later_end) else later_end
            assert receipt["file_by_on_later_view"] == (None if later_file == file else later_file.isoformat()), (day, directed)
            assert receipt["serve_by_on_later_view"] == (None if later_serve == serve else later_serve.isoformat()), (day, directed)


@pytest.mark.parametrize("court", COURTS)
def test_every_writ_of_two_years(court: str) -> None:
    for n in range(700):
        day = date(2025, 1, 2) + n * DAY
        for indorsed in (True, False):
            receipt = run("acknowledgment", court, **writ(day.isoformat(), indorsed=indorsed))
            # The day of service is the first of the 14 days, so the period starts on the day before.
            end, file, _ = expected(day - DAY, 14, False)
            _, later, _ = expected(day - DAY, 14, not indorsed)
            assert (receipt["period_ends"], receipt["file_by"]) == (end.isoformat(), file.isoformat()), day
            assert receipt["file_by_on_later_view"] == (None if later == file else later.isoformat()), day
            assert receipt["serve_by"] is None
            assert (receipt["verification_tier"] == TIER3) is (later == file and day.weekday() != 6), day


def test_defence_after_a_separate_statement_of_claim() -> None:
    rng = random.Random(443)
    for _ in range(400):
        court, day = rng.choice(COURTS), date(2025, 1, 2) + rng.randrange(900) * DAY
        claim = day + rng.randrange(60) * DAY
        receipt = run("defence", court, **writ(day.isoformat(), indorsed=False), **served(claim.isoformat(), "post"))
        acknowledged, _, _ = expected(day - DAY, 14, False)
        _, later_acknowledged, _ = expected(day - DAY, 14, True)
        end, file, serve = expected(max(acknowledged, claim), 28, court == HIGH)
        later_end, later_file, _ = expected(max(later_acknowledged, claim), 28, True)
        later_serve = later_file if holiday(later_end) else later_end
        assert (receipt["period_ends"], receipt["file_by"], receipt["serve_by"]) == (end.isoformat(), file.isoformat(), serve.isoformat()), (day, claim)
        assert (receipt["file_by_on_later_view"] or file.isoformat(), receipt["serve_by_on_later_view"] or serve.isoformat()) \
            == (later_file.isoformat(), later_serve.isoformat()), (day, claim)


# --- Service ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("service", "day", "late", "counted"), [
    ("by_hand", "2026-03-27", False, "2026-03-27"), ("by_hand", "2026-03-27", True, "2026-03-30"), ("by_hand", "2026-03-26", True, "2026-03-27"),
    ("by_hand", "2026-03-28", False, "2026-03-30"), ("by_hand", "2026-04-02", True, "2026-04-08"), ("by_hand", "2026-04-03", False, "2026-04-08"),
    ("post", "2026-03-28", None, "2026-03-28"), ("post", "2026-04-03", None, "2026-04-03"),
    # A business day is any day that is not a general holiday, so a Saturday is one.
    ("document_exchange", "2026-03-27", None, "2026-03-28"), ("document_exchange", "2026-03-28", None, "2026-03-30"),
    ("electronic", "2026-04-02", None, "2026-04-08"), ("electronic", "2026-03-26", None, "2026-03-27"),
])
def test_the_day_from_which_time_counts_after_service(service: str, day: str, late: bool | None, counted: str) -> None:
    fields = served(day, service, **({} if late is None else {"served_after_4pm": late}))
    for court in COURTS:
        receipt = run("reply", court, **fields)
        assert (receipt["pleading_served_on"], receipt["runs_from"]) == (counted, counted)


@pytest.mark.parametrize("service", ["post_or_letter_box", "electronic"])
def test_a_writ_that_was_sent_counts_from_the_7th_day(service: str) -> None:
    # The 7th day counts weekends and holidays (O. 10 r. 1(3)(a)).
    receipt = run("acknowledgment", **writ("2026-04-01", service))
    assert (receipt["writ_served_on"], receipt["period_ends"]) == ("2026-04-08", "2026-04-21")
    assert has(receipt, "7th day") and receipt["verification_tier"] == TIER3
    assert not has(run("acknowledgment", **writ("2026-04-01")), "7th day")


def test_a_writ_may_not_be_served_on_a_sunday() -> None:
    for service, doubt in (("direct", True), ("post_or_letter_box", True), ("electronic", False)):
        for step in ("acknowledgment", "defence"):
            receipt = run(step, **writ("2026-03-01", service))
            assert has(receipt, "Sunday") is doubt
            assert not doubt or (receipt["verification_tier"], receipt["lean_theorems"]) == (TIER1, [])
    # A pleading handed over on a Sunday counts from the next open day, so no doubt is raised.
    assert run("reply", **served("2026-03-01"))["verification_tier"] == TIER3


def test_pleadings_served_in_august() -> None:
    for step, more in (("reply", {}), ("close_of_pleadings", {"last_pleading": "defence_only"}), ("defence", writ("2026-07-06", indorsed=False))):
        receipt = run(step, **served("2026-08-10"), **more)
        assert has(receipt, "pleading was served in August") and receipt["verification_tier"] == TIER1
        assert not has(run(step, DISTRICT, **served("2026-08-10"), **more), "pleading was served in August")
    # Handed over on 31 July after 4 p.m.: time counts from August, but the pleading was served in July.
    assert not has(run("reply", **served("2026-07-31", served_after_4pm=True)), "pleading was served in August")
    # Sent electronically on 31 July: it counts as served on Saturday 1 August.
    assert has(run("reply", **served("2026-07-31", "electronic")), "pleading was served in August")
    on_writ = run("defence", **writ("2026-08-05"))
    assert has(on_writ, "statement of claim on it") and on_writ["verification_tier"] == TIER1
    assert (on_writ["acknowledge_by"], on_writ["file_by"]) == ("2026-08-18", "2026-09-28")
    assert run("acknowledgment", **writ("2026-08-05"))["verification_tier"] == TIER3
    # No statement of claim was served in August: the writ had none on it, or the District Court rules apply.
    assert not has(run("defence", **writ("2026-08-05", indorsed=False), **served("2026-09-07")), "statement of claim on it")
    assert not has(run("defence", DISTRICT, **writ("2026-08-05")), "statement of claim on it")


def test_a_direction_settles_the_summer_vacation() -> None:
    for court in COURTS:
        for step, fields in (("acknowledgment", writ("2026-07-29", indorsed=False)), ("reply", served("2026-07-20")),
                             ("close_of_pleadings", {"last_pleading": "defence_only", **served("2026-07-20")})):
            receipt = run(step, court, **fields, time_runs_in_summer_vacation=True)
            assert receipt["verification_tier"] == TIER3 and not has(receipt, "not settled") and not has(receipt, "left out")
            later = [receipt[key] for key in receipt if key.endswith("_on_later_view")]
            assert later == [None, None, None, None]
    assert has(run("reply", **served("2026-07-20"), time_runs_in_summer_vacation=True), "direction covers it")
    assert not has(run("reply", **served("2026-03-16"), time_runs_in_summer_vacation=True), "direction covers it")
    assert not has(run("reply", DISTRICT, **served("2026-07-20"), time_runs_in_summer_vacation=True), "direction covers it")


def test_notes_follow_the_dates() -> None:
    plain = run("reply", **served("2026-03-16"))
    assert (plain["notes"], plain["file_by"]) == ([], "2026-04-13")
    vacation = run("reply", **served("2026-07-20"))
    assert vacation["notes"] == ["August is the Summer Vacation, so it is left out (O. 3 r. 3). Pleadings may not be served in August without the court's leave "
                                 "or the consent of every party (O. 18 r. 5)."]
    assert has(run("defence", DISTRICT, **writ("2026-07-10")), "[2026] HKDC 175")
    assert has(run("defence", **writ("2026-06-18")), "ends on 2026-07-01, when the court offices are closed")
    for court, doubt in ((HIGH, False), (DISTRICT, True)):
        general = run("acknowledgment", court, **writ("2026-07-29", indorsed=False))
        assert has(general, "14 days for acknowledging service") and has(general, "covers the District Court") is doubt
    # Both views give the same dates, so there is nothing to say about the unsettled point.
    assert not has(run("defence", **writ("2026-03-02")), "not settled")
    saturday = run("reply", **served("2026-03-27", "electronic"))
    same_day = run("defence", **writ("2026-07-10"))
    assert has(same_day, "runs on to 2026-09-21") and not has(same_day, "[2021] HKCA 604")
    assert has(saturday, "runs on to 2026-04-27") and has(saturday, "[2021] HKCA 604") and not has(saturday, "took the next Monday")
    assert has(run("reply", **served("2026-05-22")), "[2026] HKCA 2405 took the next Monday")


def test_how_to_serve_in_time() -> None:
    """Service has its own rules on the last day: by hand before 4 p.m., and by other means on the day before or earlier."""
    for step, fields in (("reply", served("2026-03-27")), ("statement_of_claim", {"intention_to_defend_date": "2026-03-10"}), ("defence", writ("2026-03-02"))):
        assert all(text in run(step, **fields)["scope_note"] for text in ("before 4 p.m.", "so send it earlier", "r. 9(3)", "Cap. 91 s. 15(4)", "two dates"))
    for step, fields in (("acknowledgment", writ("2026-03-02")), ("close_of_pleadings", {"last_pleading": "defence_only", **served("2026-03-16")})):
        assert "serve_by" not in run(step, **fields)["scope_note"] and "Cap. 91 s. 15(4)" in run(step, **fields)["scope_note"]
    # A reply due on Friday 24 April 2026 and sent electronically on that day counts as served on the Saturday, a day late.
    due = run("reply", **served("2026-03-27"))
    sent = run("close_of_pleadings", last_pleading="reply_or_defence_to_counterclaim", **served(due["serve_by"], "electronic"))
    assert (due["serve_by"], sent["pleading_served_on"]) == ("2026-04-24", "2026-04-25")
    for service, shown in (("by_hand", False), ("post", False), ("document_exchange", True), ("electronic", True)):
        assert has(run("reply", **served("2026-03-16", service)), "unless the contrary is shown") is shown


@pytest.mark.parametrize(("court", "fields", "saturday", "before"), [
    (HIGH, served("2026-03-28", "post"), "2026-04-25", "2026-04-24"),
    (DISTRICT, served("2026-05-22"), "2026-06-20", "2026-06-18"),  # Friday 19 June is a holiday.
])
def test_service_that_ends_on_a_saturday(court: str, fields: dict[str, Any], saturday: str, before: str) -> None:
    receipt = run("reply", court, **fields)
    assert (receipt["serve_by"], receipt["verification_tier"], receipt["lean_theorems"]) == (saturday, TIER1, [])
    assert has(receipt, f"{saturday} is a Saturday") and has(receipt, f"before 4 p.m. on {before}.")


def test_no_tier_3_receipt_ends_service_on_a_saturday() -> None:
    for n in range(700):
        receipt = run("reply", **served((date(2025, 1, 2) + n * DAY).isoformat(), "post"))
        saturday = date.fromisoformat(receipt["serve_by"]).weekday() == 5
        assert has(receipt, "is a Saturday. The Court of Appeal") is saturday
        assert not saturday or receipt["verification_tier"] == TIER1


@pytest.mark.parametrize("court", COURTS)
def test_every_close_of_pleadings_of_two_years(court: str) -> None:
    for n in range(700):
        day = date(2025, 1, 2) + n * DAY
        for last, days in (("defence_only", 28), ("reply_or_defence_to_counterclaim", 14)):
            receipt = run("close_of_pleadings", court, last_pleading=last, **served(day.isoformat(), "post"))
            (end, _, _), (later_end, _, later) = expected(day, days, False), expected(day, days, True)
            assert (receipt["period_ends"], receipt["period_ends_on_later_view"]) == (end.isoformat(), None if later == end else later.isoformat()), day
            named = [note[:10] for note in receipt["notes"] if "is a public holiday. Cap. 1 s. 71(1)(b)" in note]
            assert named == [one.isoformat() for one in sorted({end, later_end}) if holiday(one)], day
            assert has(receipt, "August counts for the close") is (end != later_end), day
            assert has(receipt, "[2024] HKDC 452") is (end != later_end and court == DISTRICT), day
            assert (receipt["verification_tier"] == TIER3) is (later == end and not (court == HIGH and day.month == 8)), day


def test_the_time_to_acknowledge_service_has_two_dates_in_a_defence_too() -> None:
    fields = {**writ("2026-07-20", indorsed=False), **served("2026-09-10")}
    receipt, alone = run("defence", **fields), run("acknowledgment", **writ("2026-07-20", indorsed=False))
    # The statement of claim came later, so the defence has one date, but the acknowledgment still has two.
    assert (receipt["file_by"], receipt["file_by_on_later_view"]) == ("2026-10-08", None)
    assert (receipt["acknowledge_by"], receipt["acknowledge_by_on_later_view"]) == ("2026-08-03", "2026-09-02") == (alone["file_by"], alone["file_by_on_later_view"])
    assert receipt["verification_tier"] == TIER1 and has(receipt, "14 days for acknowledging service")
    # That the offices are closed on the last day matters only if the defence runs from it.
    closed_day = {"acknowledgment_due_date": "2026-07-01", "claim_indorsed_on_writ": False}
    district = [run("defence", DISTRICT, **closed_day, **served(day)) for day in ("2026-06-29", "2026-07-06")]
    assert [has(receipt, "ends on 2026-07-01, when") for receipt in district] == [True, False] and has(district[1], "[2024] HKDC 452")
    assert all(has(receipt, "neither mentions Cap. 4 s. 31(1)") for receipt in (district[1], run("reply", DISTRICT, **served("2026-07-20"))))


def test_the_note_on_a_closed_office_names_the_day_it_means() -> None:
    # The statement of claim is served after the last day to acknowledge service, or on it, but before the offices open again.
    for day in ("2026-07-01", "2026-06-30"):
        receipt = run("defence", acknowledgment_due_date="2026-07-01", claim_indorsed_on_writ=False, **served(day, "post"))
        assert (receipt["serve_by"], receipt["serve_by_on_later_view"]) == ("2026-07-29", "2026-07-30")
        assert has(receipt, "The time to acknowledge service ends on 2026-07-01") and has(receipt, "next day they open, 2026-07-02. Only the later view")
    after = run("defence", acknowledgment_due_date="2026-04-03", claim_indorsed_on_writ=False, **served("2026-04-04", "post"))
    assert after["runs_from"] == "2026-04-04" and has(after, "next day they open, 2026-04-08")
    # Only the later view ends on a closed day: 5 August is the last day if August counts, and Saturday 5 September if it does not.
    later = run("defence", DISTRICT, **writ("2026-07-23", indorsed=False), **served("2026-07-24"))
    assert (later["acknowledge_by"], later["runs_from"], later["serve_by"]) == ("2026-08-05", "2026-08-05", "2026-09-02")
    assert has(later, "On the later view, the time to acknowledge service ends on 2026-09-05")


def test_close_of_pleadings_says_which_date_to_use() -> None:
    scope = run("close_of_pleadings", last_pleading="defence_only", **served("2026-03-16"))["scope_note"]
    assert all(text in scope for text in ("earlier one for your own steps", "O. 24 r. 2", "O. 25 r. 1", "42 days"))


def test_field_descriptions_say_what_to_enter() -> None:
    (tool,) = TOOLS
    fields = {name: schema["description"] for name, schema in tool["inputSchema"]["properties"].items()}
    assert "Cap. 622 s. 827" in fields["writ_service"] and "waiting to apply for judgment should use the later dates" in fields["writ_service"]
    assert all(text in fields["acknowledgment_due_date"] for text in ("count the day of service as the first day", "days in August too", "use the later date"))


# --- The receipt and its limits -----------------------------------------------------------------------


def test_receipts_have_the_same_fields() -> None:
    receipts = [execute_tool(vector["tool"], vector["input"]) for vector in VECTORS]
    assert {vector["input"]["step"] for vector in VECTORS} == set(STEPS)
    kinds = {frozenset(receipt) - {"lean_theorem_kinds"} for receipt in receipts}
    assert len(kinds) == 1
    for receipt in receipts:
        assert receipt["lean_theorems"] == (list(LEAN_THEOREMS[receipt["step"]]) if receipt["verification_tier"] == TIER3 else [])
        assert [pin["file"] for pin in receipt["fact_provenance"]] == [FACT_FILE, "facts/hk_public_holidays.json"]
        chapter = "Cap. 4A" if receipt["court"] == HIGH else "Cap. 336H"
        assert all(section.startswith((chapter, "Cap. 1 ", "Cap. 4 ")) for section in receipt["sections"])


def test_every_date_in_a_receipt_is_in_a_year_on_file() -> None:
    first, last = min(mcp_server.load_holiday_coverage_years()), max(mcp_server.load_holiday_coverage_years())
    refused = 0
    for n in range((date(last, 12, 31) - date(first, 1, 1)).days + 1):
        day = (date(first, 1, 1) + n * DAY).isoformat()
        for court in COURTS:
            for step, fields in (("defence", writ(day, "post_or_letter_box")), ("reply", served(day)), ("acknowledgment", writ(day, indorsed=False))):
                try:
                    receipt = run(step, court, **fields)
                except ValueError as error:
                    assert str(error) == f"The public holidays for {last + 1} are not on file, so the days cannot be counted."
                    refused += 1
                    continue
                dates = [value for key, value in receipt.items() if key.endswith(("_on", "_by", "_from", "_ends", "_view")) and value]
                assert all(str(first) <= value[:4] <= str(last) for value in dates), (day, receipt)
    assert 0 < refused < 400


def test_a_date_that_runs_on_into_a_year_not_on_file_is_refused() -> None:
    arguments = {"step": "reply", "court": HIGH, **served("2026-12-03", "post")}
    facts = load_fact_json(FACT_FILE)
    assert _evaluate(arguments, facts, _Calendar(set(), {2026}))["file_by"] == "2026-12-31"
    # If 31 December were a holiday, filing and service would run on into 2027.
    with pytest.raises(ValueError, match="holidays for 2027 are not on file"):
        _evaluate(arguments, facts, _Calendar({"2026-12-31"}, {2026}))


def test_fact_file_and_pin() -> None:
    raw = (ROOT / FACT_FILE).read_bytes()
    pin = json.loads((ROOT / "facts" / "pins" / NAME).read_text(encoding="utf-8"))
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(raw).hexdigest(), len(raw))
    facts = json.loads(raw)
    source = (ROOT / "hk_rules_mcp" / "rules" / "cap4a_pleading_deadlines.py").read_text(encoding="utf-8")
    described = {"dataset_id", "source_provider", "upstream_url", "secondary_urls", "references", "retrieved_date"}
    assert all(f'"{key}"' in source for key in facts.keys() - described)


def test_the_schema_declares_no_defaults() -> None:
    (tool,) = TOOLS
    properties = tool["inputSchema"]["properties"]
    assert not any("default" in schema for schema in properties.values())
    assert all(schema["description"] for schema in properties.values())


BAD = [
    {}, {"step": "reply"}, {"court": HIGH}, {"step": "appeal", "court": HIGH}, {"step": "reply", "court": "lands_tribunal", **served("2026-03-16")},
    {"step": "reply", "court": HIGH, **served("2026-03-16"), "writ_date": "2026-03-02"}, {"step": "reply", "court": HIGH, **served("2026-03-16", "fax")},
    {"step": "reply", "court": HIGH, **served("2026-02-30")}, {"step": "reply", "court": HIGH, **served("2024-12-31")}, {"step": "reply", "court": HIGH, **served("2028-01-03")},
    {"step": "reply", "court": HIGH, **served(" 2026-03-16")}, {"step": "reply", "court": HIGH, **served("2026-03-16"), "served_after_4pm": "yes"},
    {"step": "reply", "court": HIGH, **served("2026-03-16"), "served_after_4pm": None}, {"step": "reply", "court": HIGH, "pleading_served_date": 20260316, "pleading_service": "post"},
    {"step": "reply", "court": HIGH, **served("2026-03-16", "post"), "served_after_4pm": False}, {"step": "reply", "court": HIGH, **served("2027-12-20")},
    {"step": "reply", "court": HIGH, **served("2025-06-29", "electronic")}, {"step": "acknowledgment", "court": HIGH, **writ("2025-06-29", "electronic")},
    {"step": "acknowledgment", "court": HIGH, "writ_date": "2026-03-02", "writ_service": "direct"}, {"step": "acknowledgment", "court": HIGH, **writ("2026-03-02"), "claim_indorsed_on_writ": 1},
    {"step": "defence", "court": HIGH}, {"step": "defence", "court": HIGH, "claim_indorsed_on_writ": True}, {"step": "defence", "court": HIGH, **writ("2026-03-02", indorsed=False)},
    {"step": "defence", "court": HIGH, **writ("2026-03-02"), **served("2026-03-16")}, {"step": "defence", "court": HIGH, **writ("2026-03-02", indorsed=False), **served("2026-03-01")},
    {"step": "defence", "court": HIGH, **writ("2026-03-02"), "acknowledgment_due_date": "2026-03-16"}, {"step": "defence", "court": HIGH, "defence_order_date": "2026-03-06", "claim_indorsed_on_writ": True},
    {"step": "close_of_pleadings", "court": HIGH, **served("2026-03-16")}, {"step": "close_of_pleadings", "court": HIGH, **served("2026-03-16"), "last_pleading": "rejoinder"},
]


@pytest.mark.parametrize("arguments", BAD, ids=range(len(BAD)))
def test_bad_input_is_refused(arguments: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="."):
        execute_tool(TOOL, arguments)


def test_bad_input_over_http() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        with TestClient(app) as client:
            for arguments in BAD:
                assert client.post(f"/v1/eval/{TOOL}", json=arguments).status_code == 422, arguments
            good = client.post(f"/v1/eval/{TOOL}", json=VECTORS[0]["input"])
            assert good.status_code == 200
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_the_high_court_took_electronic_service_from_30_june_2025() -> None:
    for day, allowed in (("2025-06-29", False), ("2025-06-30", True), ("2025-07-01", True)):
        assert run("reply", DISTRICT, **served(day, "electronic"))["ok"]
        if allowed:
            assert run("reply", HIGH, **served(day, "electronic"))["ok"]
        else:
            with pytest.raises(ValueError, match="only since 2025-06-30"):
                run("reply", HIGH, **served(day, "electronic"))
