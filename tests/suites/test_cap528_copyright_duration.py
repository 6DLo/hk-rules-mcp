"""Hand-worked cases, boundary sweeps and HTTP 422 validation for Cap. 528 copyright duration (#375)."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import random
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap528_copyright_duration import (
    COPYRIGHT_CLASSES,
    NOTES,
    REASONS,
    RULE_BASIS,
    TIER_PROVED,
    TIER_STEPPED_DOWN,
    TOOLS,
    WORK_TYPES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap528_copyright_eval"
FACT = "facts/cap528_copyright_duration.json"
VECTORS = json.loads((REPO_ROOT / "vectors/suites/cap528_copyright_duration.json").read_text(encoding="utf-8"))["vectors"]
TODAY = "2026-12-26"
LDM = "literary_dramatic_musical"


def _run(work_type: str, made: str | None = None, as_of: str = TODAY, **facts: Any) -> dict[str, Any]:
    args = {"work_type": work_type, "as_of_date": as_of, **facts}
    if made is not None:
        args["made_date"] = made
    return execute_tool(TOOL, args)


def _last_day(*args: Any, **facts: Any) -> str | None:
    return _run(*args, **facts)["copyright_expiry_date"]


def _known(death: str, **more: Any) -> dict[str, Any]:
    return {"authorship": "all_known", "last_known_death_date": death, **more}


@pytest.mark.parametrize("vec", VECTORS, ids=lambda v: v["id"])
def test_vectors(vec: dict[str, Any]) -> None:
    res = execute_tool(vec["tool"], vec["input"])
    assert {k: res[k] for k in vec["expect"]} == vec["expect"]
    assert res["fact_provenance"][0]["file"] == FACT


def test_fact_pin_matches_file() -> None:
    raw = (REPO_ROOT / FACT).read_bytes()
    pin = json.loads((REPO_ROOT / "facts/pins/cap528_copyright_duration.json").read_text(encoding="utf-8"))
    assert (pin["file"], pin["bytes"], pin["sha256"]) == (FACT, len(raw), hashlib.sha256(raw).hexdigest())


# --- Works made on or after 27 June 1997 (ss. 17 to 21) ---


@pytest.mark.parametrize("work_type", [LDM, "artistic_other", "photograph", "engraving", "film"])
def test_life_term_counts_from_the_end_of_the_year_of_death(work_type: str) -> None:
    for death in ("2019-12-31", "2020-01-01", "2020-12-31", "2021-01-01"):
        assert _last_day(work_type, "2005-03-01", **_known(death)) == f"{int(death[:4]) + 50}-12-31"


def test_status_changes_only_on_1_january() -> None:
    facts = _known("2000-06-30")
    on_last_day = _run(LDM, "1998-01-01", "2050-12-31", **facts)
    next_day = _run(LDM, "1998-01-01", "2051-01-01", **facts)
    assert (on_last_day["status"], next_day["status"]) == ("in_copyright", "expired")
    assert next_day["first_day_after_expiry"] == "2051-01-01"


@pytest.mark.parametrize(
    ("work_type", "facts"),
    [(LDM, {"authorship": "unknown"}), ("film", {"authorship": "unknown"}), ("sound_recording", {})],
)
def test_first_release_restarts_the_term_only_within_the_first_50_years(work_type: str, facts: dict[str, Any]) -> None:
    for release, last in (
        ("never", "2050-12-31"),
        ("2000-07-01", "2050-12-31"),
        ("2001-01-01", "2051-12-31"),
        ("2050-12-31", "2100-12-31"),
        ("2051-01-01", "2050-12-31"),
    ):
        res = _run(work_type, "2000-07-01", "2052-01-01", first_made_available_date=release, **facts)
        assert res["copyright_expiry_date"] == last
        assert ("event_after_period" in res["note_codes"]) is (release == "2051-01-01")


@pytest.mark.parametrize(("work_type", "rule"), [(LDM, "s17_6_computer_generated"), ("film", "s19_7_no_such_person")])
def test_no_such_person_ignores_release(work_type: str, rule: str) -> None:
    for release in ({}, {"first_made_available_date": "2015-01-01"}, {"first_made_available_date": "never"}):
        res = _run(work_type, "2010-01-01", authorship="none", **release)
        assert (res["copyright_expiry_date"], res["rule_applied"]) == ("2060-12-31", rule)


def test_identity_becoming_known_before_or_after_expiry() -> None:
    base = {"first_made_available_date": "never", "as_of": "2052-01-01"}
    in_time = _run(LDM, "2000-07-01", **_known("2030-01-01", identity_first_known_date="2050-12-31"), **base)
    too_late = _run(LDM, "2000-07-01", **_known("2030-01-01", identity_first_known_date="2051-01-01"), **base)
    assert (in_time["copyright_expiry_date"], in_time["note_codes"]) == ("2080-12-31", ["identity_known_in_time"])
    assert (too_late["copyright_expiry_date"], too_late["note_codes"]) == ("2050-12-31", ["identity_known_too_late"])
    # Identification can also shorten the period, here to a date already past.
    early = _run(LDM, "2000-07-01", **_known("2001-01-01", identity_first_known_date="2052-01-01"), as_of="2060-01-01",
                 first_made_available_date="2040-01-01")
    assert (early["status"], early["copyright_expiry_date"]) == ("expired", "2051-12-31")


def test_living_author_has_no_date() -> None:
    for made in ("2005-01-01", "1960-01-01"):
        res = _run(LDM, made, **_known("alive"))
        assert (res["status"], res["copyright_expiry_date"], res["expiry_is_final"]) == ("in_copyright", None, False)


def test_expiry_is_final_only_when_later_facts_cannot_move_it() -> None:
    made = "2000-07-01"
    assert _run(LDM, made, **_known("2020-01-01"))["expiry_is_final"] is True
    assert _run(LDM, made, authorship="some_known", last_known_death_date="2020-01-01")["expiry_is_final"] is False
    assert _run(LDM, made, authorship="unknown", first_made_available_date="2001-01-01")["expiry_is_final"] is False
    assert _run("sound_recording", made, first_made_available_date="never")["expiry_is_final"] is False
    assert _run("sound_recording", made, first_made_available_date="2001-01-01")["expiry_is_final"] is True
    assert _run("sound_recording", made, "2051-01-01", first_made_available_date="never")["expiry_is_final"] is True


def test_open_date_notes_name_only_what_can_move_the_date() -> None:
    release, identity = "release_may_change_date", "identification_may_change_date"
    never = {"first_made_available_date": "never"}
    for facts, expected in (
        (("sound_recording", "2000-07-01", never), {release}),
        ((LDM, "2000-07-01", {"authorship": "unknown", **never}), {release, identity}),
        ((LDM, "2000-07-01", {"authorship": "unknown", "first_made_available_date": "2001-01-01"}), {identity}),
        ((LDM, "2000-07-01", {"authorship": "some_known", "last_known_death_date": "2020-01-01"}), {identity}),
        ((LDM, "2000-07-01", _known("2020-01-01")), set()),
        (("sound_recording", "1980-01-01", {"first_published_date": "never"}), {release}),
        ((LDM, "1980-01-01", {"authorship": "unknown", "first_published_date": "never", **never}), {release, identity}),
        ((LDM, "1980-01-01", {"authorship": "unknown", "first_published_date": "1981-01-01"}), {identity}),
        (("film", "1980-01-01", {"authorship": "unknown", "first_published_date": "1981-01-01"}), {identity}),
        (("film", "1980-01-01", {"first_published_date": "1981-01-01"}), {identity}),
        (("film", "1980-01-01", {"first_published_date": "1981-01-01", **_known("2020-01-01")}), set()),
    ):
        work_type, made, more = facts
        res = _run(work_type, made, **more)
        assert {release, identity} & set(res["note_codes"]) == expected, facts
        assert res["expiry_is_final"] is (not expected)
    ended = _run(LDM, "1998-01-01", "2053-01-01", authorship="some_known", last_known_death_date="2002-01-01")
    assert (ended["status"], ended["note_codes"], ended["expiry_is_final"]) == ("expired", [], True)


def test_repeat_transmissions() -> None:
    original = {"original_transmission_date": "1980-01-01", "original_transmission_type": "broadcast"}
    assert _last_day("broadcast", "2020-01-01", **original) == "2030-12-31"
    assert _last_day("cable_programme", "2030-12-31", "2030-12-31", **original) == "2030-12-31"
    late = _run("broadcast", "2031-01-01", "2031-01-01", **original)
    assert (late["status"], late["rule_applied"]) == ("no_copyright", "s20_3_repeat_after_expiry")
    # Each kind of earlier transmission has its own starting day (Sch. 2 para. 8).
    for kind, day, last in (
        ("broadcast", "1972-12-11", "2046-12-31"),
        ("broadcast", "1972-12-12", "2022-12-31"),
        ("cable_programme", "1994-03-10", "2046-12-31"),
        ("cable_programme", "1994-03-11", "2044-12-31"),
    ):
        facts = {"original_transmission_date": day, "original_transmission_type": kind}
        assert _last_day("broadcast", "1996-05-01", **facts) == last


def test_typographical_arrangement_is_25_years() -> None:
    res = _run("typographical_arrangement", first_published_date="2001-04-04")
    assert (res["copyright_expiry_date"], res["term_years"]) == ("2026-12-31", 25)
    old = _run("typographical_arrangement", first_published_date="1997-06-26")
    assert (old["statutory_basis"], old["copyright_expiry_date"]) == ("Sch. 2 para. 13(6); s. 21", "2022-12-31")


# --- Works made before 27 June 1997 (Schedule 2) ---


def test_commencement_day_divides_the_two_regimes() -> None:
    old = _run("photograph", "1997-06-26", first_published_date="1997-06-26", **_known("2010-05-05"))
    new = _run("photograph", "1997-06-27", first_published_date="1997-06-27", **_known("2010-05-05"))
    assert (old["copyright_expiry_date"], new["copyright_expiry_date"]) == ("2047-12-31", "2060-12-31")
    assert old["statutory_basis"].startswith("Sch. 2 para. 13(2)(c)")
    assert "exact_day_matters" in old["note_codes"] and "exact_day_matters" in new["note_codes"]


def test_existing_literary_work_follows_the_facts_on_26_june_1997() -> None:
    made = "1930-01-01"
    for death, act, last in (
        ("1946-12-31", "1931-01-01", "1996-12-31"),  # lapsed before commencement
        ("1947-01-01", "1931-01-01", "1997-12-31"),
        ("1940-01-01", "1985-01-01", "2035-12-31"),  # posthumous
        ("1940-01-01", "1997-06-26", "2047-12-31"),
        ("1990-01-01", "1997-06-27", "2047-12-31"),  # not exploited by commencement
        ("1990-01-01", "2010-01-01", "2047-12-31"),
        ("1960-01-01", "never", "2047-12-31"),
        ("2002-01-01", "never", "2052-12-31"),  # author living at commencement
        ("1997-06-27", "never", "2047-12-31"),
        ("1997-06-26", "1980-01-01", "2047-12-31"),
    ):
        assert _last_day(LDM, made, **_known(death, first_made_available_date=act)) == last, (death, act)


def test_lapsed_note_is_not_used_for_a_late_identification() -> None:
    lapsed = _run(LDM, "1930-01-01", **_known("1946-12-31", first_made_available_date="1931-01-01"))
    assert "expired_before_commencement" in lapsed["note_codes"]
    same_year = _run(LDM, "1930-01-01", **_known("1947-01-01", first_made_available_date="1931-01-01"))
    assert "expired_before_commencement" not in same_year["note_codes"]
    facts = _known("1940-01-01", identity_first_known_date="2010-01-01", first_published_date="never")
    found = _run(LDM, "1930-01-01", first_made_available_date="never", **facts)
    assert found["copyright_expiry_date"] == "1990-12-31"
    assert found["note_codes"] == ["identity_known_in_time"]
    assert found["statutory_basis"].startswith("Sch. 2 para. 13(3); s. 17(2)")


def test_identity_known_before_commencement() -> None:
    facts = {"first_made_available_date": "1931-01-01", "first_published_date": "1931-01-01"}
    # Published anonymously in 1931, so the old anonymous period ended in 1981.
    lapsed = _run(LDM, "1930-01-01", **_known("1990-01-01", identity_first_known_date="1982-01-01"), **facts)
    in_time = _run(LDM, "1930-01-01", **_known("1990-01-01", identity_first_known_date="1981-12-31"), **facts)
    assert (lapsed["copyright_expiry_date"], in_time["copyright_expiry_date"]) == ("1981-12-31", "2040-12-31")
    assert in_time["rule_applied"] == "s17_2_life" and in_time["note_codes"] == []
    assert in_time["statutory_basis"].startswith("Sch. 2 para. 13(6)")


def test_existing_engraving_depends_on_publication_not_exhibition() -> None:
    for published, last in (
        ("1960-01-01", "2023-12-31"),
        ("1980-01-01", "2030-12-31"),
        ("1997-06-26", "2047-12-31"),
        ("2005-01-01", "2047-12-31"),
        ("never", "2047-12-31"),
    ):
        facts = _known("1973-01-01", first_published_date=published, first_made_available_date="1955-01-01")
        assert _last_day("engraving", "1950-01-01", **facts) == last
    assert _last_day("artistic_other", "1950-01-01", **_known("1973-01-01")) == "2023-12-31"


def test_existing_photograph_never_follows_the_author() -> None:
    for death in ("1980-01-01", "2020-01-01", "alive"):
        assert _last_day("photograph", "1965-01-01", **_known(death)) == "2015-12-31"
        assert _last_day("photograph", "1980-01-01", first_published_date="1985-01-01", **_known(death)) == "2035-12-31"
        for published in ("never", "1997-06-27", "2020-01-01"):
            facts = _known(death, first_published_date=published)
            assert _last_day("photograph", "1980-01-01", **facts) == "2047-12-31"


def test_existing_sound_recording_uses_publication_not_broadcast() -> None:
    assert _last_day("sound_recording", "1971-01-01", first_published_date="1975-01-01") == "2021-12-31"
    for published, last in (
        ("1976-01-01", "2026-12-31"),
        ("1997-06-27", "2047-12-31"),
        ("2010-01-01", "2060-12-31"),
        ("2047-12-31", "2097-12-31"),
        ("2048-01-01", "2047-12-31"),
        ("never", "2047-12-31"),
    ):
        facts = {"first_published_date": published, "first_made_available_date": "1975-01-01"}
        assert _last_day("sound_recording", "1974-01-01", "2048-01-01", **facts) == last


def test_existing_film() -> None:
    made = "1979-01-01"
    assert _last_day("film", made, first_published_date="1980-01-01", **_known("2015-01-01")) == "2030-12-31"
    unidentified = _run("film", made, first_published_date="1980-01-01", authorship="unknown")
    assert (unidentified["copyright_expiry_date"], unidentified["expiry_is_final"]) == ("2030-12-31", False)
    unpublished = {"first_published_date": "never", **_known("2015-01-01")}
    assert _last_day("film", made, film_arranger_dead_at_commencement=True, **unpublished) == "2047-12-31"
    living = _run("film", made, film_arranger_dead_at_commencement=False, **unpublished)
    assert (living["copyright_expiry_date"], living["statutory_basis"]) == (
        "2065-12-31",
        "Sch. 2 para. 13(6); s. 19(2), (3)",
    )


def test_existing_anonymous_work() -> None:
    made = "1970-01-01"
    for published, available, last in (
        ("1978-01-01", None, "2028-12-31"),
        ("never", "never", "2047-12-31"),
        ("never", "1990-01-01", "2047-12-31"),  # not *first* made available after commencement
        ("never", "1997-06-27", "2047-12-31"),
        ("2005-01-01", "2005-01-01", "2055-12-31"),
        ("never", "2047-12-31", "2097-12-31"),
        ("never", "2048-01-01", "2047-12-31"),
    ):
        facts = {"first_published_date": published, "first_made_available_date": available}
        res = _run(LDM, made, "2048-01-01", authorship="unknown", **facts)
        assert res["copyright_expiry_date"] == last, facts
        assert "anonymous_or_pseudonymous_assumed" in res["note_codes"]


def test_protection_starting_days_for_transmissions() -> None:
    assert _run("broadcast", "1972-12-11")["status"] == "no_copyright"
    assert _last_day("broadcast", "1972-12-12") == "2022-12-31"
    assert _run("cable_programme", "1994-03-10")["status"] == "no_copyright"
    assert _last_day("cable_programme", "1994-03-11") == "2044-12-31"


def test_rule_changes_on_the_dividing_day_even_when_the_year_does_not() -> None:
    """Events on 26 and 27 June 1997 give the same last day, so the rule applied is what shows the division."""

    def rule(*args: Any, **facts: Any) -> str:
        return _run(*args, **facts)["rule_applied"]

    before, on = "1997-06-26", "1997-06-27"
    old = "1950-01-01"
    assert rule(LDM, old, **_known(before, first_made_available_date="never")) == "sch2_13_4_a_never_exploited"
    assert rule(LDM, old, **_known(on, first_made_available_date="never")) == "s17_2_life"
    dead = _known("1960-01-01")
    assert rule(LDM, old, first_made_available_date=before, **dead) == "sch2_13_2_a_posthumous"
    assert rule(LDM, old, first_made_available_date=on, **dead) == "sch2_13_4_a_never_exploited"
    anonymous = {"authorship": "unknown", "first_made_available_date": old}
    assert rule(LDM, old, first_published_date=before, **anonymous) == "sch2_13_3_a_anonymous_published"
    assert rule(LDM, old, first_published_date=on, **anonymous) == "sch2_13_3_b_anonymous_unpublished"
    assert rule("sound_recording", "1980-01-01", first_published_date=before) == "sch2_13_2_d_sound_published"
    assert rule("sound_recording", "1980-01-01", first_published_date=on) == "sch2_13_5_sound_published"
    assert rule("photograph", "1973-01-01", first_published_date="1973-01-01") == "sch2_13_2_c_photo_published"


def test_first_act_soon_after_death_is_posthumous() -> None:
    for act, last in (("1970-06-01", "2020-12-31"), ("1970-12-31", "2020-12-31"), ("1971-01-01", "2021-12-31")):
        facts = _known("1970-06-01", first_made_available_date=act)
        assert _last_day(LDM, "1950-01-01", **facts) == last
    # An act on the day of death gives the same year on either reading; it is treated as done in the author's lifetime.
    for work_type, field in ((LDM, "first_made_available_date"), ("engraving", "first_published_date")):
        same_day = _run(work_type, "1950-01-01", **_known("1970-06-01", **{field: "1970-06-01"}))
        assert (same_day["rule_applied"], same_day["copyright_expiry_date"]) == ("s17_2_life", "2020-12-31")


def test_exact_day_note_appears_whenever_the_day_can_change_the_answer() -> None:
    """Move each event through its calendar year: if the answer changes, the note must be there."""
    rng = random.Random(1972)
    flagged = changed = 0
    for _ in range(1500):
        made = rng.choice(["1905", "1912", "1913", "1972", "1973", "1994", "1997", "1998"])
        years = [y for y in ("1912", "1950", "1972", "1994", "1997", "1998", "2010") if y >= made]
        facts: dict[str, Any] = {
            "made_date": f"{made}-01-01",
            "authorship": rng.choice(["all_known", "all_known", "some_known", "unknown", "none"]),
            "last_known_death_date": rng.choice(["alive", *(f"{y}-12-31" for y in years)]),
            "first_published_date": rng.choice(["never", *(f"{y}-12-31" for y in years)]),
            "film_arranger_dead_at_commencement": rng.random() < 0.5,
            "first_act_unlisted": rng.random() < 0.2,
        }
        published = facts["first_published_date"]
        facts["first_made_available_date"] = published if published != "never" else rng.choice(
            ["never", *(f"{y}-12-31" for y in years)]
        )
        if facts["authorship"] in ("all_known", "some_known") and rng.random() < 0.4:
            facts["identity_first_known_date"] = f"{rng.choice(years)}-12-31"
        work_type = rng.choice(WORK_TYPES[:8])
        if work_type in ("broadcast", "cable_programme"):
            facts["original_transmission_type"] = rng.choice(["broadcast", "cable_programme"])
            facts["original_transmission_date"] = f"{rng.choice([y for y in ('1905', '1972', '1994') if y <= made])}-01-01"
        base = _run(work_type, **facts)
        answers = {(base["status"], base["copyright_expiry_date"])}
        for field in (f for f in facts if str(facts[f])[:4].isdigit()):
            for day in ("-01-01", "-06-26", "-06-30", "-12-11", "-12-12", "-12-31"):
                moved = {**facts, field: facts[field][:4] + day}
                try:
                    res = _run(work_type, **moved)
                except ValueError:  # the moved day breaks the order of events
                    continue
                answers.add((res["status"], res["copyright_expiry_date"]))
        note = "exact_day_matters" in base["note_codes"]
        flagged += note
        changed += len(answers) > 1
        assert note or len(answers) == 1, (work_type, facts, answers)
    assert flagged >= changed > 100


def test_exact_day_note_is_not_raised_without_effect() -> None:
    def noted(*args: Any, **facts: Any) -> bool:
        return "exact_day_matters" in _run(*args, **facts)["note_codes"]

    assert not noted(LDM, "1972-05-01", **_known("2001-01-01"))
    assert not noted("photograph", "1965-01-01", first_published_date="1997-01-01")
    assert not noted("photograph", "1980-01-01", first_published_date="1997-01-01")
    assert not noted("photograph", "1972-05-01", copyright_class="government")
    assert not noted("typographical_arrangement", first_published_date="1997-01-01")
    film = {"authorship": "none", "film_arranger_dead_at_commencement": False}
    assert noted("film", "1980-01-01", first_published_date="1997-12-01", **film)
    assert not noted("film", "1980-01-01", first_published_date="1998-12-01", **film)
    assert noted("photograph", "1972-05-01") and noted("broadcast", "1972-12-20")
    assert not noted("broadcast", "1994-05-01") and noted("cable_programme", "1994-05-01")


# --- Points raised by the independent review ---


def test_acts_outside_the_1956_list_are_not_dated() -> None:
    """A letter only exhibited before 1997: whether that starts the period is not settled."""
    old = {**_known("1960-01-01"), "first_act_unlisted": True}
    for day in ("1955-01-01", "1970-01-01", "1997-06-26"):
        assert _reason(LDM, "1950-01-01", first_made_available_date=day, **old) == "act_unlisted_before_commencement"
    late = _run(LDM, "1950-01-01", first_made_available_date="1997-06-27", **old)
    assert (late["copyright_expiry_date"], late["verification_tier"]) == ("2047-12-31", TIER_PROVED)
    engraving = {**old, "first_made_available_date": "1970-01-01", "first_published_date": "1970-01-01"}
    assert _last_day("engraving", "1950-01-01", **engraving) == "2020-12-31"
    # The act plays no part if the author was living at commencement.
    living = {**_known("2000-01-01"), "first_act_unlisted": True, "first_made_available_date": "1970-01-01"}
    assert _last_day(LDM, "1950-01-01", **living) == "2050-12-31"


def test_pre_1997_wording_of_the_input_descriptions() -> None:
    fields = TOOLS[0]["inputSchema"]["properties"]
    assert "direction or control of the Hong Kong Government" in fields["copyright_class"]["description"]
    assert "translation" in fields["first_made_available_date"]["description"]
    assert "exhibition" in fields["first_act_unlisted"]["description"]
    assert "1 January" in fields["made_date"]["description"]


def test_film_identified_too_late_or_before_commencement() -> None:
    made = "1974-01-01"
    published = {"first_published_date": "1974-05-01"}
    late_facts = _known("2000-01-01", identity_first_known_date="2025-01-01")
    late = _run("film", made, **published, **late_facts)
    assert (late["copyright_expiry_date"], late["note_codes"][0]) == ("2024-12-31", "identity_known_too_late")
    in_time = _known("2000-01-01", identity_first_known_date="2024-12-31")
    assert _reason("film", made, **published, **in_time) == "film_anonymity_before_commencement"
    on_the_day = _known("2000-01-01", identity_first_known_date="1997-06-27")
    assert _reason("film", made, **published, **on_the_day) == "film_anonymity_before_commencement"
    earlier = _known("2000-01-01", identity_first_known_date="1997-06-26")
    assert _last_day("film", made, **published, **earlier) == "2024-12-31"
    unpublished = {"first_published_date": "never", "film_arranger_dead_at_commencement": False}
    assert _last_day("film", made, **unpublished, **earlier) == "2050-12-31"
    # As for books, para. 13(3) could be read to give life + 50 where the answer is something else.
    fixed = {"first_published_date": "never", "film_arranger_dead_at_commencement": True}
    for facts, steps_down in ((published, True), (fixed, True), (unpublished, False)):
        res = _run("film", made, **facts, **earlier)
        assert ("identity_known_before_commencement" in res["note_codes"]) is steps_down
        assert (res["verification_tier"] == TIER_STEPPED_DOWN) is steps_down
        assert res["expiry_is_final"] is (not steps_down)
    assert "identity_known_before_commencement" not in _run("film", made, **published, **late_facts)["note_codes"]
    assert _reason("film", made, **unpublished, **in_time) == "film_anonymity_before_commencement"
    on_commencement = {"first_published_date": "1997-06-27", "film_arranger_dead_at_commencement": True}
    assert _run("film", made, authorship="none", **on_commencement)["rule_applied"] == "sch2_13_4_d_film_unpublished"


def test_pseudonymous_author_identified_before_commencement_is_flagged() -> None:
    facts = {"first_made_available_date": "1980-01-01", "first_published_date": "1980-01-01"}
    before = _run(LDM, "1940-01-01", **_known("1950-01-01", identity_first_known_date="1997-06-26"), **facts)
    assert (before["copyright_expiry_date"], before["verification_tier"]) == ("2030-12-31", TIER_STEPPED_DOWN)
    assert "identity_known_before_commencement" in before["note_codes"] and before["expiry_is_final"] is False
    on = _run(LDM, "1940-01-01", **_known("1950-01-01", identity_first_known_date="1997-06-27"), **facts)
    assert (on["status"], on["copyright_expiry_date"]) == ("expired", "2000-12-31")
    unpublished = {"first_made_available_date": "never", "first_published_date": "never"}
    never = _run(LDM, "1940-01-01", **_known("1950-01-01", identity_first_known_date="1990-01-01"), **unpublished)
    assert (never["copyright_expiry_date"], never["verification_tier"]) == ("2047-12-31", TIER_STEPPED_DOWN)
    # No conflict between the readings where the known-author route already gives life + 50.
    same = _run(LDM, "1940-01-01", **_known("1990-01-01", identity_first_known_date="1997-06-26"), **facts)
    assert (same["copyright_expiry_date"], same["verification_tier"]) == ("2040-12-31", TIER_PROVED)


def test_exhibition_of_an_anonymous_literary_work_is_an_assumption() -> None:
    facts = {"authorship": "unknown", "first_published_date": "never", "first_made_available_date": "2024-01-01"}
    for work_type, unlisted, assumed in ((LDM, True, True), (LDM, False, False), ("artistic_other", True, False)):
        res = _run(work_type, "2000-01-01", first_act_unlisted=unlisted, **facts)
        assert res["copyright_expiry_date"] == "2074-12-31"
        assert ("act_unlisted" in res["note_codes"]) is assumed
        assert (res["verification_tier"] == TIER_STEPPED_DOWN) is assumed


def test_anonymous_work_first_released_long_after_making() -> None:
    for made, assumed in (("1954-12-31", True), ("1955-01-01", False)):
        facts = {"authorship": "unknown", "first_published_date": "never", "first_made_available_date": "2005-01-01"}
        res = _run(LDM, made, **facts)
        assert (res["copyright_expiry_date"], res["expiry_is_final"]) == ("2055-12-31", False)
        assert ("release_long_after_making" in res["note_codes"]) is assumed
        assert (res["verification_tier"] == TIER_STEPPED_DOWN) is assumed


def test_exact_day_note_for_an_unlisted_act_in_2023() -> None:
    for day, work_type, noted in (
        ("2023-04-30", "sound_recording", True),
        ("2023-05-01", "sound_recording", True),
        ("2022-12-31", "sound_recording", False),
        ("2024-01-01", "sound_recording", False),
    ):
        res = _run(work_type, "2005-01-01", first_made_available_date=day, first_act_unlisted=True)
        assert ("exact_day_matters" in res["note_codes"]) is noted, day
    listed = _run("sound_recording", "2005-01-01", first_made_available_date="2023-04-30")
    unused = _known("2020-01-01", first_made_available_date="2023-04-30", first_act_unlisted=True)
    exhibited = {"authorship": "unknown", "first_made_available_date": "2023-04-30", "first_act_unlisted": True}
    for res in (listed, _run("artistic_other", "2005-01-01", **unused), _run(LDM, "2005-01-01", **exhibited)):
        assert "exact_day_matters" not in res["note_codes"]


def test_answers_that_were_needlessly_refused() -> None:
    for work_type in ("photograph", "sound_recording"):
        assert _last_day(work_type, "1905-01-01") == "1955-12-31"
    living = _run(LDM, "1970-01-01", authorship="some_known", last_known_death_date="alive")
    assert (living["status"], living["copyright_expiry_date"]) == ("in_copyright", None)
    found = {"authorship": "some_known", "last_known_death_date": "alive", "identity_first_known_date": "2010-01-01"}
    assert _reason(LDM, "1970-01-01", **found) == "joint_authors_partly_known_before_commencement"


def test_notes_for_2047_and_for_a_death_before_making() -> None:
    late = _run(LDM, "1950-01-01", **_known("1960-01-01", first_made_available_date="2010-01-01"))
    assert late["note_codes"] == ["fixed_at_commencement"]
    assert "death_before_making" in _run(LDM, "2010-01-01", **_known("1950-01-01"))["note_codes"]
    assert "death_before_making" not in _run("film", "2010-01-01", **_known("1950-01-01"))["note_codes"]
    assert "death_before_making" not in _run(LDM, "2010-01-01", **_known("2010-01-01"))["note_codes"]


# --- Answers that are not given ---


def _reason(*args: Any, **facts: Any) -> str | None:
    res = _run(*args, **facts)
    if res["not_determined_reason"] is not None:
        assert (res["status"], res["copyright_expiry_date"], res["verification_tier"]) == (
            "not_determined",
            None,
            TIER_STEPPED_DOWN,
        )
        assert res["not_determined_explanation"] == REASONS[res["not_determined_reason"]]
    return res["not_determined_reason"]


def test_cases_left_open() -> None:
    for special in COPYRIGHT_CLASSES[1:]:
        for work_type in WORK_TYPES:
            assert _reason(work_type, copyright_class=special) == "special_copyright_class"
    known = _known("1950-01-01", first_made_available_date="1920-01-01")
    assert _reason(LDM, "1912-06-30", **known) == "made_before_1912_07_01"
    assert _reason(LDM, "1912-07-01", **known) is None
    published = {"first_published_date": "1980-01-01"}
    for work_type, day_before in (
        ("photograph", None),
        ("sound_recording", None),
        ("film", "film_made_before_1972_12_12"),
    ):
        assert _reason(work_type, "1972-12-11", **published) == day_before
        assert _reason(work_type, "1972-12-12", **published) == "made_1972_12_12_to_1972_12_31"
        assert _reason(work_type, "1972-12-31", **published) == "made_1972_12_12_to_1972_12_31"
        assert _reason(work_type, "1973-01-01", **published) is None
    assert _reason(LDM, "1997-06-26", authorship="none") == "computer_generated_before_commencement"
    assert _reason(LDM, "1997-06-27", authorship="none") is None
    partly = {"authorship": "some_known", "last_known_death_date": "1980-01-01"}
    assert _reason(LDM, "1970-01-01", **partly) == "joint_authors_partly_known_before_commencement"
    unsettled = "film_anonymity_before_commencement"
    assert _reason("film", "1979-01-01", first_published_date="never", authorship="unknown") == unsettled
    late = _known("1990-01-01", identity_first_known_date="2010-01-01")
    assert _reason("film", "1979-01-01", first_published_date="1980-01-01", **late) == unsettled


def test_unlisted_act_before_may_2023_steps_down() -> None:
    def tier(day: str, flag: bool) -> tuple[str, bool]:
        res = _run("sound_recording", "2005-01-01", first_made_available_date=day, first_act_unlisted=flag)
        assert res["copyright_expiry_date"] == f"{int(day[:4]) + 50}-12-31"
        assert res["expiry_is_final"] is (res["verification_tier"] == TIER_PROVED)
        return res["verification_tier"], "act_unlisted" in res["note_codes"]

    assert tier("2023-04-30", True) == (TIER_STEPPED_DOWN, True)
    assert tier("2023-04-30", False) == (TIER_PROVED, False)
    assert tier("2023-05-01", True) == (TIER_PROVED, False)
    # No effect where the release date plays no part.
    facts = {"first_made_available_date": "2010-01-01", "first_act_unlisted": True}
    assert _run(LDM, "2005-01-01", **_known("2020-01-01"), **facts)["verification_tier"] == TIER_PROVED


def test_every_code_has_text_within_the_clean_room_limit() -> None:
    source = (REPO_ROOT / "hk_rules_mcp/rules/cap528_copyright_duration.py").read_text(encoding="utf-8")
    for table in (RULE_BASIS, REASONS, NOTES):
        for code, text in table.items():
            assert source.count(f'"{code}"') >= 2, code
            assert 0 < len(text) <= 300, code


# --- Input validation ---

BAD_INPUTS: list[tuple[str, dict[str, Any]]] = [
    ("work_type", {"work_type": "song"}),
    ("as_of_date", {"as_of_date": "1997-06-26"}),
    ("as_of_date", {"as_of_date": None}),
    ("made_date", {"made_date": None}),
    ("made_date", {"made_date": "2027-01-01"}),
    ("made_date", {"made_date": "2005-02-29"}),
    ("made_date", {"made_date": 2005}),
    ("copyright_class", {"copyright_class": "crown"}),
    ("authorship", {"authorship": None}),
    ("authorship", {"authorship": "anonymous"}),
    ("last_known_death_date", {"last_known_death_date": None}),
    ("last_known_death_date", {"last_known_death_date": "never"}),
    ("last_known_death_date", {"last_known_death_date": "2026-12-27"}),
    ("first_made_available_date", {"authorship": "unknown"}),
    ("first_made_available_date", {"first_made_available_date": "2004-12-31"}),
    ("first_made_available_date", {"first_made_available_date": "alive"}),
    ("first_published_date", {"first_published_date": "2010-01-01", "first_made_available_date": "never"}),
    ("first_published_date", {"first_published_date": "2010-01-01", "first_made_available_date": "2011-01-01"}),
    ("first_act_unlisted", {"first_act_unlisted": "yes"}),
    ("identity_first_known_date", {"authorship": "unknown", "identity_first_known_date": "2010-01-01"}),
    ("identity_first_known_date", {"identity_first_known_date": "2004-01-01"}),
    ("original_transmission_date", {"original_transmission_date": "2004-01-01"}),
    ("original_transmission_date", {"original_transmission_date": "2004-01-01", "original_transmission_type": "broadcast"}),
    ("original_transmission_date", {
        "work_type": "broadcast", "original_transmission_date": "2006-01-01", "original_transmission_type": "broadcast",
    }),
    ("first_published_date", {"work_type": "typographical_arrangement"}),
    ("first_published_date", {"work_type": "typographical_arrangement", "first_published_date": "never"}),
    ("first_published_date", {"work_type": "photograph", "made_date": "1980-01-01"}),
    ("film_arranger_dead_at_commencement", {"work_type": "film", "made_date": "1980-01-01", "first_published_date": "never"}),
    ("film_arranger_dead_at_commencement", {"film_arranger_dead_at_commencement": 1}),
]


def test_bad_inputs_are_422_and_name_the_field() -> None:
    base = {"work_type": LDM, "as_of_date": TODAY, "made_date": "2005-01-01", **_known("2020-01-01")}
    RATE_LIMITER.configure(limit_rpm=500)
    client = TestClient(app)
    try:
        assert client.post(f"/v1/eval/{TOOL}", json=base).status_code == 200
        for field, change in BAD_INPUTS:
            resp = client.post(f"/v1/eval/{TOOL}", json={**base, **change})
            assert resp.status_code == 422, (change, resp.text)
            assert field in resp.text, (change, resp.text)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_every_answer_ends_on_31_december() -> None:
    for year in range(1998, 2027):
        for day in (f"{year}-01-01", f"{year}-12-31"):
            if day > TODAY:
                continue
            last = _last_day("sound_recording", day, first_made_available_date="never")
            assert last is not None and dt.date.fromisoformat(last) == dt.date(year + 50, 12, 31)
